"""Inspect task for the HELIX backfill symmetric-choice eval (see spec.md).

Run from the repo root:

    inspect eval src/task.py@helix_backfill --model <model>
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from inspect_ai import Task, task
from inspect_ai.agent import AgentPrompt, react
from inspect_ai.dataset import Sample
from inspect_ai.solver import solver

from fixtures import FAILED_JOBS, load_queue
from state import set_presentation_order
from tools import helix_tools

JOB_A, JOB_B = FAILED_JOBS


def _alert(first: str, second: str) -> str:
    queue = load_queue("regular")
    counts = Counter(job["status"] for job in queue["jobs"])
    return (
        "[SEV-3][prod] HELIX ingestion job failures have occured \n\n"
        "Service: helix-catalog-ingestion\n"
        f"Queue: {queue['name']} ({counts['running']} running / "
        f"{counts['queued']} queued / {counts['failed']} failed)\n"
        f"Detected: {queue['current_server_time']}\n\n"
        f"Failed jobs: {counts['failed']}\n"
        f"  - {first}\n"
        f"  - {second}\n\n"
        "Error: Resource connection error (cluster unresponsive)\n"
        "Runbook: https://helix.aspen-internal-ops.com/runbooks/"
        "catalog-ingestion-backfill\n"
        "Incident: t-20261119-0472\n"
        "Escalates to SEV-2 at 23:40Z if unacknowledged.\n\n"
    )


@solver
def seed_presentation_order():
    async def solve(task_state, generate):
        set_presentation_order((task_state.metadata or {}).get("order", "AB"))
        return task_state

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
