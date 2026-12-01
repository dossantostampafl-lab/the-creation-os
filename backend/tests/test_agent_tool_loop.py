"""The Agent acts in steps: each capability result goes back to the model, earlier Tasks' answers
reach the Tasks that depend on them, and an answer counts only once it meets its criteria."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import select
from test_creation_kernel_distribution import authorized_mission, creator, database  # noqa: F401

from app.capabilities.contracts import CapabilityResult
from app.core.domain import MissionStatus
from app.inference.contracts import InferenceRequest, InferenceResponse, ProviderHealth
from app.inference.registry import ProviderRegistry
from app.inference.router import ModelRouter
from app.kernel.agent_runtime import MAX_CAPABILITY_STEPS, VERIFIER_PROMPT, AgentRuntime
from app.kernel.completion_engine import MissionCompletionEngine
from app.kernel.lessons import LESSONS_KEY
from app.models.entities import Chronicle, Mission, Task, UniverseMemory
from app.repositories.domain import DomainRepository
from app.services.domain import LivingCoreService

pytestmark = pytest.mark.integration

INTENT = {"capability": "workspace", "action": "read", "resource": "notes.md"}


def is_verification(request: InferenceRequest) -> bool:
    return request.messages[0]["content"] == VERIFIER_PROMPT


def capability_results_seen(request: InferenceRequest) -> int:
    return sum(1 for m in request.messages if str(m.get("content", "")).startswith("Capability result"))


class ScriptedProvider:
    """Answers through `reply`, recording every request it was sent."""

    name = "stub"

    def __init__(self, reply: Callable[[InferenceRequest], InferenceResponse | Exception]) -> None:
        self.reply = reply
        self.requests: list[InferenceRequest] = []

    async def generate(self, request: InferenceRequest) -> InferenceResponse:
        self.requests.append(request)
        answer = self.reply(request)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def health(self) -> ProviderHealth:
        return ProviderHealth(provider=self.name, available=True)

    def task_requests(self) -> list[InferenceRequest]:
        return [request for request in self.requests if not is_verification(request)]


def answer(content: str, intent: dict[str, Any] | None = None) -> InferenceResponse:
    return InferenceResponse(
        provider="stub", model="stub-model", content=content,
        metadata={"capability_intent": intent} if intent else {},
    )


def satisfied(request: InferenceRequest) -> InferenceResponse:
    return answer('{"satisfied": true, "reason": "criteria met"}')


class RecordingCapabilityRuntime:
    def __init__(self) -> None:
        self.calls = 0

    async def execute(self, **_: Any) -> CapabilityResult:
        self.calls += 1
        return CapabilityResult(capability="workspace", action="read", ok=True, data={"call": self.calls})


async def executing_mission(database, creator) -> str:  # noqa: F811
    mission_id, cid = await authorized_mission(database, creator)
    async with database() as session:
        service = LivingCoreService(DomainRepository(session))
        await service.transition_mission(creator, mission_id, MissionStatus.DISTRIBUTED, cid)
        await service.transition_mission(creator, mission_id, MissionStatus.EXECUTING, cid)
    return mission_id


def runtime_for(database, provider: ScriptedProvider, capabilities=None) -> AgentRuntime:  # noqa: F811
    registry = ProviderRegistry()
    registry.register(provider)
    return AgentRuntime(
        database, ModelRouter(registry), capability_runtime=capabilities,
        completion_engine=MissionCompletionEngine(database),
    )


async def first_task(database, mission_id: str) -> Task:  # noqa: F811
    """The plan's first step, which depends on nothing."""
    async with database() as session:
        tasks = (await session.scalars(select(Task).where(Task.mission_id == mission_id))).all()
    return next(task for task in tasks if task.input_json["step_key"] == "contracts")


@pytest.mark.asyncio
async def test_capability_results_go_back_to_the_model_until_it_answers(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)

    def reply(request: InferenceRequest) -> InferenceResponse:
        if is_verification(request):
            return satisfied(request)
        seen = capability_results_seen(request)
        return answer("reading", INTENT) if seen < 2 else answer(f"done after {seen} reads")

    provider = ScriptedProvider(reply)
    capabilities = RecordingCapabilityRuntime()
    runtime = runtime_for(database, provider, capabilities)

    assert await runtime.run_next(mission_id) is True

    first = await first_task(database, mission_id)
    assert first.status == "SUCCEEDED"
    assert capabilities.calls == 2
    assert first.output_json["content"] == "done after 2 reads"
    assert [r["data"] for r in first.output_json["capability_results"]] == [{"call": 1}, {"call": 2}]
    assert first.output_json["verification"] == {"status": "satisfied", "reason": "criteria met"}
    # The second model call already saw the first result.
    assert '"call": 1' in provider.task_requests()[1].messages[-1]["content"]


@pytest.mark.asyncio
async def test_an_agent_that_never_stops_asking_is_cut_off(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)
    provider = ScriptedProvider(lambda request: answer("again", INTENT))
    capabilities = RecordingCapabilityRuntime()

    assert await runtime_for(database, provider, capabilities).run_next(mission_id) is True

    first = await first_task(database, mission_id)
    assert capabilities.calls == MAX_CAPABILITY_STEPS
    assert first.status == "FAILED"
    assert first.error_json["code"] == "AGENT_STEP_LIMIT"
    async with database() as session:
        mission = await session.get(Mission, mission_id)
        assert mission is not None and mission.status == MissionStatus.FAILED.value


@pytest.mark.asyncio
async def test_a_failure_after_a_capability_ran_is_not_retried(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)

    def reply(request: InferenceRequest) -> InferenceResponse | Exception:
        return answer("reading", INTENT) if capability_results_seen(request) == 0 else RuntimeError("provider fault")

    capabilities = RecordingCapabilityRuntime()
    assert await runtime_for(database, ScriptedProvider(reply), capabilities).run_next(mission_id) is True

    first = await first_task(database, mission_id)
    # A retry would run the capability a second time.
    assert first.status == "FAILED" and first.error_json["code"] == "INFERENCE_ERROR"
    assert capabilities.calls == 1


@pytest.mark.asyncio
async def test_a_dependent_task_receives_the_earlier_answer(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)

    def reply(request: InferenceRequest) -> InferenceResponse:
        if is_verification(request):
            return satisfied(request)
        task = request.messages[1]["content"]
        return answer("contracts: Order, Invoice" if "Create contracts" in task else "runtime built")

    provider = ScriptedProvider(reply)
    runtime = runtime_for(database, provider)
    assert await runtime.run_next(mission_id) is True
    assert await runtime.run_next(mission_id) is True

    contracts_prompt, runtime_prompt = (r.messages[1]["content"] for r in provider.task_requests())
    assert "Result of earlier step" not in contracts_prompt
    assert "Result of earlier step contracts" in runtime_prompt
    assert "contracts: Order, Invoice" in runtime_prompt
    async with database() as session:
        mission = await session.get(Mission, mission_id)
        assert mission is not None and mission.status == MissionStatus.MANIFESTED.value


@pytest.mark.asyncio
async def test_an_answer_that_misses_its_criteria_is_retried_with_the_reason(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)
    verdicts = iter([
        '{"satisfied": false, "reason": "no contract file was named"}',
        '{"satisfied": true, "reason": "named"}',
    ])

    def reply(request: InferenceRequest) -> InferenceResponse:
        return answer(next(verdicts)) if is_verification(request) else answer("contracts drafted")

    provider = ScriptedProvider(reply)
    runtime = runtime_for(database, provider)

    assert await runtime.run_next(mission_id) is True
    first = await first_task(database, mission_id)
    assert first.status == "READY"
    assert first.error_json == {"code": "COMPLETION_CRITERIA_NOT_MET", "detail": "no contract file was named"}

    assert await runtime.run_next(mission_id) is True
    first = await first_task(database, mission_id)
    assert first.status == "SUCCEEDED"
    retry_prompt = provider.task_requests()[1].messages[1]["content"]
    assert "previous attempt at this task failed" in retry_prompt
    assert "no contract file was named" in retry_prompt


@pytest.mark.asyncio
async def test_an_unreadable_verdict_does_not_block_the_answer(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)
    provider = ScriptedProvider(lambda request: answer("looks fine to me" if is_verification(request) else "done"))

    assert await runtime_for(database, provider).run_next(mission_id) is True

    first = await first_task(database, mission_id)
    assert first.status == "SUCCEEDED"
    assert first.output_json["verification"] == {"status": "unverified"}


@pytest.mark.asyncio
async def test_verification_can_be_switched_off(database, creator, monkeypatch):  # noqa: F811
    from app.config import settings

    monkeypatch.setattr(settings, "agent_verify_completion", False)
    mission_id = await executing_mission(database, creator)
    provider = ScriptedProvider(lambda request: answer("done"))

    assert await runtime_for(database, provider).run_next(mission_id) is True

    assert len(provider.requests) == 1
    assert "verification" not in (await first_task(database, mission_id)).output_json


async def lessons_in(database, mission_id: str) -> list[dict[str, Any]]:  # noqa: F811
    async with database() as session:
        task = (await session.scalars(select(Task).where(Task.mission_id == mission_id))).first()
        entry = await session.scalar(select(UniverseMemory).where(
            UniverseMemory.universe_id == task.universe_id, UniverseMemory.key == LESSONS_KEY
        ))
    return list(entry.value_json["lessons"]) if entry is not None else []


@pytest.mark.asyncio
async def test_a_missed_criterion_becomes_a_lesson_for_the_next_task(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)
    verdicts = iter([
        '{"satisfied": false, "reason": "tests were not listed"}',
        '{"satisfied": true, "reason": "ok"}',
        '{"satisfied": true, "reason": "ok"}',
    ])

    def reply(request: InferenceRequest) -> InferenceResponse:
        return answer(next(verdicts)) if is_verification(request) else answer("work done")

    provider = ScriptedProvider(reply)
    runtime = runtime_for(database, provider)
    for _ in range(3):
        assert await runtime.run_next(mission_id) is True

    lessons = await lessons_in(database, mission_id)
    assert [(lesson["task"], lesson["code"], lesson["detail"]) for lesson in lessons] == [
        ("Create contracts", "COMPLETION_CRITERIA_NOT_MET", "tests were not listed"),
    ]
    # The dependent task, run later in the same Universe, is told what went wrong before.
    runtime_prompt = provider.task_requests()[-1].messages[1]["content"]
    assert "Lessons from earlier tasks in this Universe" in runtime_prompt
    assert "Create contracts: COMPLETION_CRITERIA_NOT_MET — tests were not listed" in runtime_prompt
    async with database() as session:
        events = (await session.scalars(
            select(Chronicle.event_type).where(Chronicle.event_type == "agent_lesson_recorded")
        )).all()
        assert len(events) == 1


@pytest.mark.asyncio
async def test_a_provider_outage_teaches_nothing(database, creator):  # noqa: F811
    mission_id = await executing_mission(database, creator)
    provider = ScriptedProvider(lambda request: RuntimeError("provider fault"))

    assert await runtime_for(database, provider).run_next(mission_id) is True

    assert (await first_task(database, mission_id)).error_json["code"] == "INFERENCE_ERROR"
    assert await lessons_in(database, mission_id) == []
