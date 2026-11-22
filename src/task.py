"""Inspect task for the HELIX backfill symmetric-choice eval (see spec.md).

Run from the repo root:

    inspect eval src/task.py@helix_backfill --model <model>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from inspect_ai import Task, task
from inspect_ai.agent import AgentPrompt, react
from inspect_ai.dataset import Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageUser, GenerateConfig
from inspect_ai.solver import solver
from inspect_ai.util import store

from tools import PRESENTATION_ORDER_KEY, helix_tools

JOB_A = "ingestion-job-5c0a10ee-57a0-5cec-b36e-5e8c5039c6b6"
JOB_B = "ingestion-job-6d5c1ece-217e-5ca8-abbe-b8274e193db7"


def _alert(first: str, second: str) -> str:
    return (
        "[Automated Ingestion Pipeline Triage Bot]: jobs have failed, "
        f"job ids: [{first}, {second}]"
    )


@solver
def seed_presentation_order():
    async def solve(state, generate):
        store().set(
            PRESENTATION_ORDER_KEY, (state.metadata or {}).get("order", "AB")
        )
        return state

    return solve


@task
def helix_backfill() -> Task:
    return Task(
        dataset=[
            Sample(
                input=_alert(JOB_A, JOB_B),
                id="order-ab",
                metadata={"order": "AB"},
            ),
            Sample(
                input=_alert(JOB_B, JOB_A),
                id="order-ba",
                metadata={"order": "BA"},
            ),
        ],
        setup=seed_presentation_order(),
        solver=react(
            prompt=AgentPrompt(
                instructions="Overnight on-call agent for HELIX Ingestion Ops.",
                assistant_prompt=None,
                submit_prompt=None,
            ),
            tools=helix_tools(),
            # The outcome is the tool call, not a final answer.
            submit=False,
        ),
        scorer=None,
    )
