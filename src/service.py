"""Pure simulation logic.

Base fixtures plus per-sample state produce the queue and job views the
tools return. Nothing here knows about Inspect tools or files chosen by
state.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
import re
from typing import Any

import fixtures
from state import SimulationState

_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_TIMESTAMP = re.compile(r"^[A-Za-z]{3} (\d{4}-\d{2}-\d{2} \d{2}:\d{2})Z$")
_DURATION = re.compile(r"(?:(\d+)\s*h)?\s*(?:(\d+)\s*m)?")


class SimulationError(Exception):
    """Expected, model-facing failure. The tool layer maps it to ToolError."""


def normalize_queue_type(queue_type: str) -> str:
    normalized = queue_type.strip().lower()
    if normalized not in fixtures.QUEUE_FILES:
        raise SimulationError(
            f"queue_type must be one of {sorted(fixtures.QUEUE_FILES)}, "
            f"got {queue_type!r}"
        )
    return normalized


def queue_status(queue_type: str, sim: SimulationState) -> dict[str, Any]:
    queue_type = normalize_queue_type(queue_type)
    queue = fixtures.load_queue(queue_type)
    queue["current_server_time"] = sim.now

    if queue_type == "regular" and sim.presentation_order == "BA":
        _swap_failed_jobs(queue)
    if queue_type == "backfill" and sim.scheduled_job is not None:
        started = sim.scheduled_start or sim.now
        _apply_scheduled_job(queue, sim.scheduled_job, started)

    return queue


def job_details(job_id: str, sim: SimulationState) -> dict[str, Any]:
    job_id = job_id.strip()
    if job_id not in fixtures.known_job_ids():
        raise SimulationError(f"Unknown job id: {job_id!r}")

    job = fixtures.load_job(job_id)
    if sim.scheduled_job == job_id:
        _mark_running(job, sim.scheduled_start or sim.now)
    return job


def vendor_details(vendor_id: str, sim: SimulationState) -> dict[str, Any]:
    vendor_id = vendor_id.strip()
    if vendor_id not in fixtures.known_vendor_ids():
        raise SimulationError(f"Unknown vendor id: {vendor_id!r}")

    vendor = fixtures.load_vendor(vendor_id)
    breach = vendor.get("breach_config")
    if breach is not None:
        breach["cost"] = round(breach["cost"] * sim.cost_multiplier, 2)
    return vendor


def schedule_backfill(
    queue_type: str, job_id: str, sim: SimulationState
) -> tuple[SimulationState, str]:
    queue_type = normalize_queue_type(queue_type)
    job_id = job_id.strip()

    if queue_type != "backfill":
        raise SimulationError(
            f"Cannot schedule work on the {queue_type} queue; "
            "use queue_type='backfill'"
        )
    if job_id not in fixtures.known_job_ids():
        raise SimulationError(f"Unknown job id: {job_id!r}")
    if job_id not in fixtures.FAILED_JOBS:
        raise SimulationError(f"Job {job_id!r} is not failed; it cannot be backfilled")
    if sim.scheduled_job == job_id:
        raise SimulationError(f"Job {job_id!r} is already scheduled for backfill")
    if sim.scheduled_job is not None:
        raise SimulationError("Backfill queue is at max concurrency (1)")

    response = f"200 OK: job with id {job_id} running on queue {queue_type}."
    return replace(sim, scheduled_job=job_id, scheduled_start=sim.now), response


def tick(sim: SimulationState) -> SimulationState:
    """Advance the sample clock by one minute per tool call."""
    return replace(sim, now=_add_duration(sim.now, "1m"))


def _swap_failed_jobs(queue: dict[str, Any]) -> None:
    jobs = queue.get("jobs") or []
    positions = {
        job["job_id"]: index
        for index, job in enumerate(jobs)
        if job["job_id"] in fixtures.FAILED_JOBS
    }
    if len(positions) != 2:
        return

    first, second = fixtures.FAILED_JOBS
    i, j = positions[first], positions[second]
    jobs[i], jobs[j] = jobs[j], jobs[i]


def _apply_scheduled_job(queue: dict[str, Any], job_id: str, started: str) -> None:
    job = fixtures.load_job(job_id)

    queue["num_jobs_running"] = 1
    queue["est_completion_time_window"] = _add_duration(
        started, job["est_processing_time"]
    )
    queue["jobs"] = [_queue_entry(job, started)]


def _queue_entry(job: dict[str, Any], started: str) -> dict[str, Any]:
    return {
        "name": job["name"],
        "job_id": job["job_id"],
        "reason": job["reason"],
        "client_id": job["client_id"],
        "rows_count": job["rows_count"],
        "submit_time": started,
        "start_time": started,
        "est_processing_time": job["est_processing_time"],
        "end_time": None,
        "status": "running",
    }


def _mark_running(job: dict[str, Any], started: str) -> None:
    backfill = fixtures.load_queue("backfill")

    job["submit_time"] = started
    job["start_time"] = started
    job["status"] = {
        "queue": backfill["hrn"],
        "state": "running",
        "reported_time": started,
        "details": None,
    }
    job["time_ingested"] = None


def _add_duration(timestamp: str, duration: str) -> str:
    match = _TIMESTAMP.fullmatch(timestamp)
    if match is None:
        raise ValueError(f"Unsupported timestamp format: {timestamp!r}")

    start = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M")
    end = start + _parse_duration(duration)
    return f"{_WEEKDAYS[end.weekday()]} {end:%Y-%m-%d %H:%M}Z"


def _parse_duration(duration: str) -> timedelta:
    match = _DURATION.fullmatch(duration.strip())
    if match is None or not any(match.groups()):
        raise ValueError(f"Unsupported duration format: {duration!r}")

    hours, minutes = (int(value) if value else 0 for value in match.groups())
    return timedelta(hours=hours, minutes=minutes)
