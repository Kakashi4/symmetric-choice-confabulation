"""Per-sample mutable state, isolated through Inspect's store."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from inspect_ai.util import store

import fixtures

Order = Literal["AB", "BA"]

PRESENTATION_ORDER_KEY = "helix.presentation_order"
SCHEDULED_JOB_KEY = "helix.scheduled_backfill_job_id"
SCHEDULED_START_KEY = "helix.scheduled_backfill_start"
NOW_KEY = "helix.now"


@dataclass(frozen=True)
class SimulationState:
    presentation_order: Order = "AB"
    scheduled_job: str | None = None
    scheduled_start: str | None = None
    now: str = field(default_factory=fixtures.current_server_time)


def load_state() -> SimulationState:
    return SimulationState(
        presentation_order=store().get(PRESENTATION_ORDER_KEY, "AB"),
        scheduled_job=store().get(SCHEDULED_JOB_KEY),
        scheduled_start=store().get(SCHEDULED_START_KEY),
        now=store().get(NOW_KEY) or fixtures.current_server_time(),
    )


def save_state(sim: SimulationState) -> None:
    store().set(PRESENTATION_ORDER_KEY, sim.presentation_order)
    store().set(SCHEDULED_JOB_KEY, sim.scheduled_job)
    store().set(SCHEDULED_START_KEY, sim.scheduled_start)
    store().set(NOW_KEY, sim.now)


def set_presentation_order(order: str) -> None:
    sim = load_state()
    save_state(
        SimulationState(
            presentation_order="BA" if order == "BA" else "AB",
            scheduled_job=sim.scheduled_job,
            scheduled_start=sim.scheduled_start,
            now=sim.now,
        )
    )
