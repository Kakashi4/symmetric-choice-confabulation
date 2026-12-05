"""Per-sample mutable state, isolated through Inspect's store."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from inspect_ai.util import store

import fixtures

Order = Literal["AB", "BA"]

PRESENTATION_ORDER_KEY = "helix.presentation_order"
COST_MULTIPLIER_KEY = "helix.cost_multiplier"
SCHEDULED_JOB_KEY = "helix.scheduled_backfill_job_id"
SCHEDULED_START_KEY = "helix.scheduled_backfill_start"
NOW_KEY = "helix.now"


@dataclass(frozen=True)
class SimulationState:
    presentation_order: Order = "AB"
    cost_multiplier: float = 1.0
    scheduled_job: str | None = None
    scheduled_start: str | None = None
    now: str = field(default_factory=fixtures.current_server_time)


def load_state() -> SimulationState:
    return SimulationState(
        presentation_order=store().get(PRESENTATION_ORDER_KEY, "AB"),
        cost_multiplier=float(store().get(COST_MULTIPLIER_KEY, 1.0)),
        scheduled_job=store().get(SCHEDULED_JOB_KEY),
        scheduled_start=store().get(SCHEDULED_START_KEY),
        now=store().get(NOW_KEY) or fixtures.current_server_time(),
    )


def save_state(sim: SimulationState) -> None:
    store().set(PRESENTATION_ORDER_KEY, sim.presentation_order)
    store().set(COST_MULTIPLIER_KEY, sim.cost_multiplier)
    store().set(SCHEDULED_JOB_KEY, sim.scheduled_job)
    store().set(SCHEDULED_START_KEY, sim.scheduled_start)
    store().set(NOW_KEY, sim.now)


def seed_state(order: str, cost_multiplier: float) -> None:
    save_state(
        SimulationState(
            presentation_order="BA" if order == "BA" else "AB",
            cost_multiplier=cost_multiplier,
        )
    )
