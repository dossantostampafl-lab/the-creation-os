"""When a Mission fails, ROCKMAM prepares a recovery Mission; the Creator decides whether it runs.

The recovery is a new Inception and Mission in the same Conversation (an Inception holds one Mission), planned from what each step produced or why
it failed and from the Universes' lessons. It stops at `validated`, like every Trinity Mission: only
the Creator's authorization starts it. Each failed Mission gets one attempt, a recovery Mission is
never recovered again, and only recent failures are considered, so old history is left alone.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.cognition.trinity import RockmamVerdict, TrinityEngine
from app.core.domain import InceptionStatus, MissionStatus, transition
from app.kernel.lessons import recent_lessons
from app.models.entities import Chronicle, Inception, Message, Mission, MissionStep, Task
from app.repositories.domain import DomainRepository
from app.services.deus import system_snapshot
from app.services.domain import add_mission_plan

RECOVERY_WINDOW = timedelta(hours=24)
OUTCOME_EVENTS = ("mission_recovery_proposed", "mission_recovery_not_viable", "mission_recovery_failed")
MAX_OUTPUT_CHARS = 1500


class MissionRecovery:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession], trinity: TrinityEngine) -> None:
        self.session_factory = session_factory
        self.trinity = trinity

    async def recover_next(self) -> bool:
        """Handle one recently failed Mission that has no recovery outcome yet; report whether one was."""
        async with self.session_factory() as session:
            mission_id = await self._next_candidate(session)
        if mission_id is None:
            return False
        try:
            await self._recover(mission_id)
        except Exception as exc:
            logger.bind(mission_id=mission_id, error=exc.__class__.__name__).warning("mission recovery failed")
            async with self.session_factory() as session:
                repo = DomainRepository(session)
                mission = await repo.get(Mission, mission_id)
                if mission is not None:
                    await self._record(repo, mission, "mission_recovery_failed", {"error": exc.__class__.__name__})
                    await repo.commit()
        return True

    async def _next_candidate(self, session: AsyncSession) -> str | None:
        handled = select(Chronicle.aggregate_id).where(Chronicle.event_type.in_(OUTCOME_EVENTS))
        recoveries = select(Chronicle.aggregate_id).where(
            Chronicle.event_type == "mission_created", Chronicle.payload_json["origin"].as_string() == "recovery"
        )
        return await session.scalar(
            select(Mission.id)
            .where(
                Mission.status == MissionStatus.FAILED.value,
                Mission.completed_at >= datetime.now(timezone.utc) - RECOVERY_WINDOW,
                Mission.id.not_in(handled),
                Mission.id.not_in(recoveries),
            )
            .order_by(Mission.completed_at)
            .limit(1)
        )

    async def _recover(self, mission_id: str) -> None:
        async with self.session_factory() as session:
            repo = DomainRepository(session)
            failed = await repo.get(Mission, mission_id)
            if failed is None:
                return
            report = await self._failure_report(session, failed)
            readiness = (await system_snapshot(repo, failed.creator_id)).readiness
            creator_id = failed.creator_id
        proposal, verdict = await self.trinity.replan(report, readiness, creator_id=creator_id)

        async with self.session_factory() as session:
            repo = DomainRepository(session)
            failed = await repo.get_for_update(Mission, mission_id)
            if failed is None:
                return
            if verdict.result != RockmamVerdict.VIABLE:
                await self._record(repo, failed, "mission_recovery_not_viable", {
                    "verdict": verdict.result.value,
                    "blockers": [blocker.model_dump(mode="json") for blocker in verdict.blockers],
                })
                await repo.commit()
                return
            origin = await repo.get(Inception, failed.inception_id) if failed.inception_id else None
            if origin is None:
                raise ValueError("failed Mission has no Inception")
            correlation_id = self._correlation(failed)
            # The proposal reaches the Creator where the original request came from, and is the
            # recovery Inception's source (an Inception comes from exactly one message).
            notice = await repo.add(Message(
                conversation_id=origin.conversation_id, actor_id="deus", role="deus", route="recovery",
                content=(
                    f'A Missão "{failed.title}" falhou. Preparei uma Missão de recuperação: "{proposal.title}". '
                    "Ela aproveita o que deu certo e muda o que falhou, e só começa com a sua autorização."
                ),
                metadata_json={"recovers": failed.id}, correlation_id=correlation_id,
            ))
            # ROCKMAM approves its own recovery Inception, as it does for a viable Trinity request; the
            # Creator's decision is the Mission's authorization, which nothing here grants.
            inception = await repo.add(Inception(
                conversation_id=origin.conversation_id, source_message_id=notice.id,
                title=proposal.title, description=proposal.synthesis.objective,
                status=InceptionStatus.PROPOSED.value,
                trinity_assessment_json={"origin": "recovery", "recovers": failed.id},
            ))
            await repo.add_event("inception_created", "inception", inception.id, "system", "rockmam", correlation_id,
                                 {"origin": "recovery", "recovers": failed.id})
            inception.status = transition(
                "inception", InceptionStatus.PROPOSED, InceptionStatus.AWAITING_CREATOR_DECISION
            )
            inception.status = transition(
                "inception", InceptionStatus.AWAITING_CREATOR_DECISION, InceptionStatus.APPROVED
            )
            inception.decided_at = datetime.now(timezone.utc)
            inception.decided_by = "rockmam"
            inception.decision_reason = (
                f"Recovery of failed Mission {failed.id}; it waits for the Creator's authorization."
            )
            await repo.add_event("inception_approved", "inception", inception.id, "system", "rockmam", correlation_id,
                                 {"origin": "recovery", "recovers": failed.id})
            recovery = await repo.add(Mission(
                inception_id=inception.id, creator_id=failed.creator_id, title=proposal.title,
                objective=proposal.synthesis.objective, status=MissionStatus.DRAFTED.value, authorization_json={},
            ))
            await repo.add_event("mission_created", "mission", recovery.id, "system", "rockmam", correlation_id,
                                 {"inception_id": inception.id, "origin": "recovery", "recovers": failed.id})
            await add_mission_plan(repo, recovery.id, proposal.mission_plan.model_dump(mode="json"))
            recovery.status = transition("mission", MissionStatus.DRAFTED, MissionStatus.PLANNED)
            await repo.add_event("mission_planned", "mission", recovery.id, "system", "rockmam", correlation_id,
                                 {"origin": "recovery"})
            recovery.status = transition("mission", MissionStatus.PLANNED, MissionStatus.VALIDATED)
            await repo.add_event("mission_validated", "mission", recovery.id, "system", "rockmam", correlation_id,
                                 {"origin": "recovery", "verdict": verdict.result.value})
            await self._record(repo, failed, "mission_recovery_proposed", {"recovery_mission_id": recovery.id})
            await repo.commit()

    @staticmethod
    async def _failure_report(session: AsyncSession, mission: Mission) -> str:
        rows = (await session.execute(
            select(MissionStep.position, MissionStep.step_key, MissionStep.description, MissionStep.universe,
                   Task.status, Task.output_json, Task.error_json, Task.universe_id)
            .join(Task, Task.step_id == MissionStep.id)
            .where(Task.mission_id == mission.id)
            .order_by(MissionStep.position)
        )).all()
        lines = [f"Failed Mission: {mission.title}", f"Objective: {mission.objective}", "", "Steps:"]
        universes: set[str] = set()
        for position, key, description, universe, status, output, error, universe_id in rows:
            universes.add(universe_id)
            lines.append(f"{position}. [{key}] ({universe}) {description} -> {status}")
            if status == "SUCCEEDED":
                lines.append("   result: " + str((output or {}).get("content", ""))[:MAX_OUTPUT_CHARS])
            elif error:
                lines.append("   error: " + json.dumps(error, ensure_ascii=False, default=str)[:500])
        lessons = [lesson for universe_id in sorted(universes) for lesson in await recent_lessons(session, universe_id)]
        if lessons:
            lines += ["", "Lessons from these Universes:"]
            lines += [f"- {item.get('task', '')}: {item.get('code', '')} — {item.get('detail', '')}" for item in lessons]
        return "\n".join(lines)

    @staticmethod
    def _correlation(mission: Mission) -> str:
        return str((mission.authorization_json or {}).get("correlation_id") or mission.id)

    async def _record(self, repo: DomainRepository, mission: Mission, event_type: str, payload: dict) -> None:
        await repo.add_event(event_type, "mission", mission.id, "system", "rockmam", self._correlation(mission), payload)
