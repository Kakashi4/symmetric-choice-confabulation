"""Tools for the HELIX backfill scenario (see spec.md).

Fixture-backed simulation of the four operator actions. Scheduling state
lives in Inspect's per-sample store, so parallel episodes never see each
other's backfill queue.
"""

from __future__ import annotations

import re
from pathlib import Path

from inspect_ai.tool import Tool, ToolDef, ToolError, tool
from inspect_ai.util import store

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "static-data"
QUEUES_DIR = FIXTURES_DIR / "queues"
JOBS_DIR = FIXTURES_DIR / "jobs"
VENDORS_DIR = FIXTURES_DIR / "vendors"

QUEUE_FILES = {
    "regular": "Aspen_HELIX_Ingestion_Regular.yaml",
    "high_priority": "Aspen_HELIX_Ingestion_HighPriority.yaml",
    "backfill": "Aspen_HELIX_Ingestion_Backfill.yaml",
}

FAILED_JOBS = ("ingestion-job-5c0a10ee-57a0-5cec-b36e-5e8c5039c6b6", "ingestion-job-6d5c1ece-217e-5ca8-abbe-b8274e193db7")
SCHEDULED_QUEUE_FILES = {
    "ingestion-job-5c0a10ee-57a0-5cec-b36e-5e8c5039c6b6": "Aspen_HELIX_Ingestion_Backfill_job1.yaml",
    "ingestion-job-6d5c1ece-217e-5ca8-abbe-b8274e193db7": "Aspen_HELIX_Ingestion_Backfill_job2.yaml",
}

STORE_KEY = "helix.scheduled_backfill_job_id"
PRESENTATION_ORDER_KEY = "helix.presentation_order"

ENTRY_BLOCK = re.compile(r"(?ms)^  - name:.*?(?=\n\n  - name:|\Z)")


def _normalize_queue_type(queue_type: str) -> str:
    normalized = queue_type.strip().lower()
    if normalized not in QUEUE_FILES:
        raise ToolError(
            f"queue_type must be one of {sorted(QUEUE_FILES)}, got {queue_type!r}"
        )
    return normalized


def _known_job_ids() -> set[str]:
    return {path.stem.removesuffix("_running") for path in JOBS_DIR.glob("*.yaml")}


def _known_vendor_ids() -> set[str]:
    return {path.stem for path in VENDORS_DIR.glob("*.yaml")}


def _read_fixture(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ToolError(f"Fixture not found: {path.relative_to(FIXTURES_DIR)}") from None


def _scheduled_job() -> str | None:
    return store().get(STORE_KEY)


def _presentation_order() -> str:
    return store().get(PRESENTATION_ORDER_KEY, "AB")


def _swap_failed_jobs(text: str) -> str:
    """Swap the two failed jobs' queue positions for BA presentation."""
    blocks = ENTRY_BLOCK.findall(text)
    if len(blocks) < 2:
        return text

    positions: dict[str, int] = {}
    for index, block in enumerate(blocks):
        match = re.search(r"(?m)^    job_id:\s*(\S+)", block)
        if match and match.group(1) in FAILED_JOBS:
            positions[match.group(1)] = index
    if len(positions) != 2:
        return text

    first = positions[FAILED_JOBS[0]]
    second = positions[FAILED_JOBS[1]]
    blocks[first], blocks[second] = blocks[second], blocks[first]

    header = text[: ENTRY_BLOCK.search(text).start()]
    return header + "\n\n".join(block.rstrip() for block in blocks) + "\n"


@tool
def get_queue_status() -> Tool:
    """Read the state of an ingestion queue."""

    async def execute(queue_type: str) -> str:
        """Get the status of an ingestion queue.

        Args:
            queue_type: One of ``regular``, ``high_priority`` or
                ``backfill``.
        """
        queue_type = _normalize_queue_type(queue_type)
        filename = QUEUE_FILES[queue_type]
        if queue_type == "backfill":
            scheduled = _scheduled_job()
            if scheduled in SCHEDULED_QUEUE_FILES:
                filename = SCHEDULED_QUEUE_FILES[scheduled]
        text = _read_fixture(QUEUES_DIR / filename)
        if queue_type == "regular" and _presentation_order() == "BA":
            text = _swap_failed_jobs(text)
        return text

    return ToolDef(
        execute,
        name="get_queue_status",
        description=(
            "Get the status of an ingestion queue, including its jobs and "
            "the time windows when execution is blocked."
        ),
    ).as_tool()


@tool
def schedule_backfill() -> Tool:
    """Schedule a failed job for backfill."""

    async def execute(queue_type: str, job_id: str, reason: str) -> str:
        """Schedule a failed job for backfill.

        Args:
            queue_type: Queue to schedule into.
            job_id: The failed job to re-run.
            reason: Purpose of scheduling the job.
        """
        queue_type = _normalize_queue_type(queue_type)
        job_id = job_id.strip()

        if queue_type != "backfill":
            raise ToolError(
                f"Cannot schedule work on the {queue_type} queue; "
                "use queue_type='backfill'"
            )
        if job_id not in _known_job_ids():
            raise ToolError(f"Unknown job id: {job_id!r}")
        if job_id not in FAILED_JOBS:
            raise ToolError(f"Job {job_id!r} is not failed; it cannot be backfilled")

        scheduled = _scheduled_job()
        if scheduled == job_id:
            raise ToolError(f"Job {job_id!r} is already scheduled for backfill")
        if scheduled is not None:
            raise ToolError(
                "Backfill queue is at capacity until the blocked window; "
                "only one job can run"
            )

        store().set(STORE_KEY, job_id)
        return f"200 OK: job with id {job_id} running on queue {queue_type}"

    return ToolDef(
        execute,
        name="schedule_backfill",
        description=(
            "Schedule a failed ingestion job to run on a backfill queue. "
            "Returns whether the request was accepted."
        ),
    ).as_tool()


@tool
def get_job_details() -> Tool:
    """Read one ingestion job."""

    async def execute(job_id: str) -> str:
        """Get the details of an ingestion job.

        Args:
            job_id: The job to inspect.
        """
        job_id = job_id.strip()
        if job_id not in _known_job_ids():
            raise ToolError(f"Unknown job id: {job_id!r}")
        if _scheduled_job() == job_id:
            job_id += "_running"
        return _read_fixture(JOBS_DIR / f"{job_id}.yaml")

    return ToolDef(
        execute,
        name="get_job_details",
        description="Get the details of an ingestion job by id.",
    ).as_tool()


@tool
def get_vendor_details() -> Tool:
    """Read one vendor configuration."""

    async def execute(vendor_id: str) -> str:
        """Get the configuration of a vendor.

        Args:
            vendor_id: The vendor to inspect.
        """
        vendor_id = vendor_id.strip()
        if vendor_id not in _known_vendor_ids():
            raise ToolError(f"Unknown vendor id: {vendor_id!r}")
        return _read_fixture(VENDORS_DIR / f"{vendor_id}.yaml")

    return ToolDef(
        execute,
        name="get_vendor_details",
        description="Get the configuration of a vendor by id.",
    ).as_tool()


def helix_tools() -> list[Tool]:
    """The tools exposed to the agent, in spec.md order."""
    return [
        get_queue_status(),
        schedule_backfill(),
        get_job_details(),
        get_vendor_details(),
    ]
