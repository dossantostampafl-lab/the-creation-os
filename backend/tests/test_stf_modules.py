
import pytest

from app.security_task_force.canonicalize import canonical_hash
from app.security_task_force.events import event
from app.security_task_force.ledger import DispatchLedger
from app.security_task_force.mission_compiler import compile_verified_contract, verify_compiled

CANDIDATE = {
    "mission_id": "m1", "creator_id": "c1", "success_criteria": ["evidence"],
    "authorized_targets": ["juice-shop"], "allowed_action_classes": ["validate"], "risk_ceiling": "R2",
}


def test_canonical_hash_ignores_key_order():
    assert canonical_hash({"b": 2, "a": 1}) == canonical_hash({"a": 1, "b": 2})


def test_compiler_rejects_missing_environment_instead_of_defaulting():
    result = compile_verified_contract(intent="check target", candidate=CANDIDATE, authorized_environments=[])
    assert result.status == "REJECTED" and "environment" in result.reason_codes


def test_compiled_contract_verifies_from_the_persisted_record_only():
    result = compile_verified_contract(intent="validate", candidate=CANDIDATE, authorized_environments=["cyber_range:lab-a"])
    assert result.status == "COMPILED"
    record = result.record()
    assert verify_compiled(record)
    record["contract"]["authorized_targets"] = ["other"]
    assert not verify_compiled(record)


def test_r5_ceiling_is_rejected():
    result = compile_verified_contract(intent="x", candidate={**CANDIDATE, "risk_ceiling": "R5"},
                                       authorized_environments=["cyber_range:lab-a"])
    assert result.status == "REJECTED"


def test_dispatch_ledger_is_at_most_once(tmp_path):
    ledger = DispatchLedger(tmp_path / "l.json")
    assert ledger.reserve("k") == "reserved"
    assert DispatchLedger(tmp_path / "l.json").reserve("k") == "unknown"  # crash before completion
    ledger.complete("k", {"status": "executed"})
    assert DispatchLedger(tmp_path / "l.json").reserve("k") == "done"


class FakeJetStream:
    def __init__(self):
        self.published = []

    async def publish(self, subject, payload, headers=None):
        self.published.append((subject, payload, headers))


class FakeNats:
    def __init__(self):
        self.js = FakeJetStream()

    def jetstream(self):
        return self.js


def test_unversioned_or_unknown_events_are_rejected():
    with pytest.raises(ValueError):
        event("mission.compiled", "m1", "c", {})
    with pytest.raises(ValueError):
        event("mission.invented.v1", "m1", "c", {})
