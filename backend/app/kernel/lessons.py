"""What a Universe's Agents learned from Tasks that went wrong, kept for the next Task there.

A lesson is the failure an Agent itself caused (an answer that missed its criteria, a refused or
failed capability, a Task that never stopped asking). Provider outages teach nothing about the
work and are not kept. Lessons are shown to later Agents as data, never as instructions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import UniverseMemory
from app.repositories.domain import DomainRepository

LESSONS_KEY = "agent_lessons_v1"
LESSON_CODES = frozenset({
    "COMPLETION_CRITERIA_NOT_MET",
    "CAPABILITY_RESULT_FAILED",
    "CAPABILITY_EXECUTION_REJECTED",
    "AGENT_STEP_LIMIT",
})
MAX_STORED = 20
MAX_SHOWN = 5


async def recent_lessons(session: AsyncSession, universe_id: str) -> list[dict[str, Any]]:
    entry = await session.scalar(
        select(UniverseMemory).where(UniverseMemory.universe_id == universe_id, UniverseMemory.key == LESSONS_KEY)
    )
    lessons = list((entry.value_json or {}).get("lessons", [])) if entry is not None else []
    return lessons[-MAX_SHOWN:]


async def record_lesson(
    session: AsyncSession,
    *,
    universe_id: str,
    mission_id: str,
    task: str,
    error: dict[str, Any],
    correlation_id: str,
) -> bool:
    """Keep the lesson when the failure is one the Agent can learn from; report whether it was kept."""
    code = str(error.get("code", ""))
    if code not in LESSON_CODES:
        return False
    detail = error.get("detail") or ".".join(str(error[k]) for k in ("capability", "action") if error.get(k))
    lesson = {
        "task": task[:300],
        "code": code,
        "detail": str(detail or "")[:300],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    # Two workers may learn in the same Universe at once: create the row once, then append under its lock.
    await session.execute(
        insert(UniverseMemory)
        .values(universe_id=universe_id, key=LESSONS_KEY, value_json={"lessons": []})
        .on_conflict_do_nothing(constraint="uq_universe_memory_scope_key")
    )
    entry = await session.scalar(
        select(UniverseMemory)
        .where(UniverseMemory.universe_id == universe_id, UniverseMemory.key == LESSONS_KEY)
        .with_for_update()
    )
    if entry is None:
        raise RuntimeError("agent lessons row disappeared")
    lessons = [*(entry.value_json or {}).get("lessons", []), lesson][-MAX_STORED:]
    entry.value_json = {"lessons": lessons}
    entry.updated_at = datetime.now(timezone.utc)
    await DomainRepository(session).add_event(
        "agent_lesson_recorded", "universe_memory", entry.id, "system", "agent_runtime", correlation_id,
        {"universe_id": universe_id, "mission_id": mission_id, "code": code},
    )
    return True
