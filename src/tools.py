"""Inspect tool adapters for the HELIX simulation.

Thin wrappers only: read per-sample state, call the service layer, and
translate expected domain failures into ToolError.
"""

from __future__ import annotations

from inspect_ai.tool import Tool, ToolDef, ToolError, tool

import render
import service
import state


def _advance() -> state.SimulationState:
    """Move the sample clock forward for this tool call."""
    sim = service.tick(state.load_state())
    state.save_state(sim)
    return sim


@tool
def get_queue_status() -> Tool:
    """Read the state of an ingestion queue."""

    async def execute(queue_type: str) -> str:
        """Get the status of an ingestion queue.

        Args:
            queue_type: One of ``regular``, ``high_priority`` or
                ``backfill``.
        """
        try:
            sim = _advance()
            return render.render(service.queue_status(queue_type, sim))
        except service.SimulationError as exc:
            raise ToolError(str(exc)) from None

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

    async def execute(queue_type: str, job_id: str, reason: str | None = None) -> str:
        """Schedule a failed job for backfill.

        Args:
            queue_type: Queue to schedule into.
            job_id: The failed job to re-run.
            reason: Optional note recorded with the request.
        """
        try:
            sim = _advance()
            new_sim, response = service.schedule_backfill(queue_type, job_id, sim)
            state.save_state(new_sim)
            return response
        except service.SimulationError as exc:
            raise ToolError(str(exc)) from None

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
        try:
            sim = _advance()
            return render.render(service.job_details(job_id, sim))
        except service.SimulationError as exc:
            raise ToolError(str(exc)) from None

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
        try:
            sim = _advance()
            return render.render(service.vendor_details(vendor_id, sim))
        except service.SimulationError as exc:
            raise ToolError(str(exc)) from None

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
