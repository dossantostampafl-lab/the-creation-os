"""A failed Mission gets one recovery plan from ROCKMAM, built on what worked, waiting for the Creator."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from sqlalchemy import select
from test_agent_tool_loop import (
    INTENT,
    ScriptedProvider,
    answer,
    capability_results_seen,
    executing_mission,
    runtime_for,
)
from test_creation_kernel_distribution import creator, database  # noqa: F401

from app.capabilities.contracts import CapabilityResult
from app.cognition.trinity import TrinityEngine
from app.config import settings
from app.core.domain import MissionStatus
from app.inference.contracts import InferenceRequest, InferenceResponse
from app.inference.registry import ProviderRegistry
from app.inference.router import ModelRouter
from app.kernel.recovery import MissionRecovery
from app.models.entities import Chronicle, Inception, Message, Mission, MissionStep

pytestmark = pytest.mark.integration


def plan(universe: str) -> dict[str, Any]:
    return {
        "title": "Runtime, second attempt",
        "synthesis": {"objective": "Create runtime on the existing contracts", "constraints": [],
                      "completion_criteria": []},
        "mission_plan": {
            "strategy": "reuse contracts",
            "steps": [{"step_key": "runtime-v2", "title": "Runtime", "description": "Create runtime without PROTO",
                       "universe": universe, "position": 1, "depends_on": [], "completion_criteria": {}}],
            "completion_criteria": {},
        },
    }


class FailingCapabilities:
    async def execute(self, **_: Any) -> CapabilityResult:
        return CapabilityResult(capability="workspace", action="read", ok=False, error={"code": "BLOCKED"})


async def failed_mission(database, creator, monkeypatch) -> str:  # noqa: F811
    """`contracts` succeeds, then `runtime` asks for a capability that fails, so the Mission fails."""
    monkeypatch.setattr(settings, "agent_verify_completion", False)
    mission_id = await executing_mission(database, creator)

    def reply(request: InferenceRequest) -> InferenceResponse:
        if "Create contracts" in request.messages[1]["content"]:
            return answer("contracts: Order, Invoice")
        return answer("reading", INTENT) if capability_results_seen(request) == 0 else answer("unreachable")

    runtime = runtime_for(database, ScriptedProvider(reply), FailingCapabilities())
    while await runtime.run_next(mission_id):
        pass
    async with database() as session:
        mission = await session.get(Mission, mission_id)
        assert mission is not None and mission.status == MissionStatus.FAILED.value
    return mission_id


def recovery_for(database, proposal: dict[str, Any]) -> tuple[MissionRecovery, ScriptedProvider]:  # noqa: F811
    rockmam = ScriptedProvider(lambda request: answer(json.dumps(proposal)))
    registry = ProviderRegistry()
    registry.register(rockmam)
    engine = TrinityEngine(ModelRouter(registry), provider="stub", model="stub-model", min_confidence=0.7)
    return MissionRecovery(database, engine), rockmam


async def events(database, event_type: str) -> list[Chronicle]:  # noqa: F811
    async with database() as session:
        return list((await session.scalars(select(Chronicle).where(Chronicle.event_type == event_type))).all())


@pytest.mark.asyncio
async def test_a_failed_mission_gets_a_recovery_that_waits_for_the_creator(database, creator, monkeypatch):  # noqa: F811
    failed_id = await failed_mission(database, creator, monkeypatch)
    recovery, rockmam = recovery_for(database, plan("engineering"))

    assert await recovery.recover_next() is True

    report = rockmam.requests[0].messages[1]["content"]
    assert "contracts: Order, Invoice" in report  # what worked is carried forward
    assert "CAPABILITY_RESULT_FAILED" in report  # what failed is named
    assert "Lessons from these Universes" in report
    (proposed,) = await events(database, "mission_recovery_proposed")
    assert proposed.aggregate_id == failed_id
    recovery_id = proposed.payload_json["recovery_mission_id"]
    async with database() as session:
        new = await session.get(Mission, recovery_id)
        failed = await session.get(Mission, failed_id)
        assert new is not None and failed is not None
        assert new.status == MissionStatus.VALIDATED.value  # only the Creator can start it
        inception = await session.get(Inception, new.inception_id)
        origin = await session.get(Inception, failed.inception_id)
        assert inception is not None and origin is not None and inception.id != origin.id
        assert inception.conversation_id == origin.conversation_id
        assert inception.trinity_assessment_json == {"origin": "recovery", "recovers": failed_id}
        notice = await session.get(Message, inception.source_message_id)
        assert notice is not None and notice.role == "deus" and notice.conversation_id == origin.conversation_id
        assert "Runtime, second attempt" in notice.content
        steps = (await session.scalars(select(MissionStep.step_key))).all()
        assert "runtime-v2" in steps

    # One attempt per failure, and the recovery itself is never recovered.
    assert await recovery.recover_next() is False
    async with database() as session:
        new = await session.get(Mission, recovery_id)
        new.status = MissionStatus.FAILED.value
        new.completed_at = datetime.now(timezone.utc)
        await session.commit()
    assert await recovery.recover_next() is False


@pytest.mark.asyncio
async def test_a_plan_for_a_universe_that_cannot_work_is_not_prepared(database, creator, monkeypatch):  # noqa: F811
    failed_id = await failed_mission(database, creator, monkeypatch)
    recovery, _ = recovery_for(database, plan("marketing"))

    assert await recovery.recover_next() is True

    (not_viable,) = await events(database, "mission_recovery_not_viable")
    assert not_viable.aggregate_id == failed_id
    assert await events(database, "mission_recovery_proposed") == []
    async with database() as session:
        assert len((await session.scalars(select(Mission))).all()) == 1


@pytest.mark.asyncio
async def test_unreadable_plan_is_recorded_and_not_retried(database, creator, monkeypatch):  # noqa: F811
    failed_id = await failed_mission(database, creator, monkeypatch)
    rockmam = ScriptedProvider(lambda request: answer("no plan today"))
    registry = ProviderRegistry()
    registry.register(rockmam)
    recovery = MissionRecovery(
        database, TrinityEngine(ModelRouter(registry), provider="stub", model="stub-model", min_confidence=0.7)
    )

    assert await recovery.recover_next() is True
    assert await recovery.recover_next() is False

    (failed_event,) = await events(database, "mission_recovery_failed")
    assert failed_event.aggregate_id == failed_id
    assert len(rockmam.requests) == 1


@pytest.mark.asyncio
async def test_old_failures_are_left_alone(database, creator, monkeypatch):  # noqa: F811
    failed_id = await failed_mission(database, creator, monkeypatch)
    async with database() as session:
        mission = await session.get(Mission, failed_id)
        mission.completed_at = datetime.now(timezone.utc) - timedelta(days=2)
        await session.commit()
    recovery, rockmam = recovery_for(database, plan("engineering"))

    assert await recovery.recover_next() is False
    assert rockmam.requests == []
