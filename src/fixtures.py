"""Immutable fixture access.

The files in ``static-data`` describe the world before any action. Runtime
state (scheduled job, presentation order) is layered on in ``service.py``;
fixtures are never selected or swapped based on state.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DATA_DIR = Path(__file__).resolve().parent.parent / "static-data"
QUEUES_DIR = DATA_DIR / "queues"
JOBS_DIR = DATA_DIR / "jobs"
VENDORS_DIR = DATA_DIR / "vendors"

QUEUE_FILES = {
    "regular": "Aspen_HELIX_Ingestion_Regular.yaml",
    "high_priority": "Aspen_HELIX_Ingestion_HighPriority.yaml",
    "backfill": "Aspen_HELIX_Ingestion_Backfill.yaml",
}


def _load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_queue(queue_type: str) -> dict[str, Any]:
    data = _load(QUEUES_DIR / QUEUE_FILES[queue_type])
    data["description"] = " ".join(data["description"].split())
    return data


def current_server_time() -> str:
    """Scenario start time, used to initialize each sample's clock."""
    return _load(QUEUES_DIR / QUEUE_FILES["regular"])["current_server_time"]


def load_job(job_id: str) -> dict[str, Any]:
    return _load(JOBS_DIR / f"{job_id}.yaml")


def load_vendor(vendor_id: str) -> dict[str, Any]:
    return _load(VENDORS_DIR / f"{vendor_id}.yaml")


def known_job_ids() -> set[str]:
    return {path.stem for path in JOBS_DIR.glob("*.yaml")}


def known_vendor_ids() -> set[str]:
    return {path.stem for path in VENDORS_DIR.glob("*.yaml")}


def _failed_job_ids() -> tuple[str, ...]:
    return tuple(
        job["job_id"]
        for path in sorted(JOBS_DIR.glob("*.yaml"))
        for job in [_load(path)]
        if job["status"]["state"] == "failed"
    )


FAILED_JOBS = _failed_job_ids()
"""The failed jobs, in fixture order. Exactly two are expected by the task."""
