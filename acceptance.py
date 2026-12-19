"""Synthetic, dependency-free reference model. No network or production guarantees."""
from dataclasses import dataclass, replace
from hashlib import sha256
import unittest

REPLY = b"Your plan includes priority support. You can open a priority ticket."
GRANT_REPLY = b"Priority support has been granted for this case."

def digest(payload):
    return sha256(payload).hexdigest()

@dataclass(frozen=True)
class Evidence:
    customer: str = "customer-1"
    case: str = "case-1"
    eligible: bool = True
    revision: int = 17
    policy: str = "priority-v3"
    expires: int = 30
    current: bool = True  # A test fixture assertion, not a real freshness proof.
    mode: str = "plan"

@dataclass(frozen=True)
class Approval:
    id: str
    evidence: Evidence
    recipient: str
    payload_hash: str
    expires: int

@dataclass
class Job:
    approval: Approval
    payload: bytes = REPLY
    recipient: str = "customer@example.invalid"
    held: bool = False

class FakeAdapter:
    def __init__(self):
        self.calls = []
    def send(self, recipient, payload):
        self.calls.append((recipient, payload))

class Guard:
    def __init__(self, adapter):
        self.adapter = adapter
        self.trace = []
    def dispatch(self, job, read, now, after_check=lambda: None):
        a = job.approval
        def hold(reason):
            job.held = True
            self.trace.append((a.id, reason, "support-lead"))
            return reason
        if job.held:
            return hold("REAPPROVAL_REQUIRED")
        if digest(job.payload) != a.payload_hash or job.recipient != a.recipient:
            return hold("PAYLOAD_OR_RECIPIENT_CHANGED")
        if now >= a.expires:
            return hold("APPROVAL_EXPIRED")
        try:
            e = read()
        except TimeoutError:
            return hold("UNKNOWN")
        if e is None or not e.current or e.eligible is None:
            return hold("UNKNOWN")
        if now >= e.expires:
            return hold("ENTITLEMENT_EXPIRED")
        if not e.eligible or e != a.evidence:
            return hold("BASIS_CHANGED")
        # Intentional race: a fact can change after this last check.
        after_check()
        self.adapter.send(job.recipient, job.payload)
        self.trace.append((a.id, "ATTEMPTED", "service-owner"))
        return "ATTEMPTED"

def approved(evidence=Evidence(), payload=REPLY, id="a1", expires=20):
    recipient = "customer@example.invalid"
    return Job(Approval(id, evidence, recipient, digest(payload), expires), payload, recipient)

def timeout():
    raise TimeoutError("synthetic dependency outage")

class Acceptance(unittest.TestCase):
    def setUp(self):
        self.adapter = FakeAdapter()
        self.guard = Guard(self.adapter)
        self.e = Evidence()
        self.job = approved(self.e)
    def check(self, read, expected, count=0, now=12):
        self.assertEqual(self.guard.dispatch(self.job, read, now), expected)
        self.assertEqual(len(self.adapter.calls), count)
        if count == 0:
            self.assertTrue(self.job.held)
            self.assertEqual(self.guard.trace[-1][2], "support-lead")
    def test_unchanged(self):
        self.check(lambda: self.e, "ATTEMPTED", 1)
        self.assertEqual(self.adapter.calls[0][1], REPLY)
    def test_revoked_same_bytes(self):
        self.check(lambda: replace(self.e, eligible=False, revision=18), "BASIS_CHANGED")
        self.assertEqual(self.job.payload, REPLY)
    def test_timeout(self):
        self.check(timeout, "UNKNOWN")
    def test_missing(self):
        self.check(lambda: None, "UNKNOWN")
    def test_stale(self):
        self.check(lambda: replace(self.e, current=False), "UNKNOWN")
    def test_unknown_eligibility(self):
        self.check(lambda: replace(self.e, eligible=None), "UNKNOWN")
    def test_policy_changed(self):
        self.check(lambda: replace(self.e, policy="priority-v4"), "BASIS_CHANGED")
    def test_approval_expired(self):
        self.check(lambda: self.e, "APPROVAL_EXPIRED", now=20)
    def test_entitlement_expired_same_revision(self):
        self.job = approved(replace(self.e, expires=11))
        self.check(lambda: self.job.approval.evidence, "ENTITLEMENT_EXPIRED")
    def test_wrong_case(self):
        self.check(lambda: replace(self.e, case="other"), "BASIS_CHANGED")
    def test_payload_changed(self):
        self.job.payload += b"!"
        self.check(lambda: self.e, "PAYLOAD_OR_RECIPIENT_CHANGED")
    def test_recipient_changed(self):
        self.job.recipient = "other@example.invalid"
        self.check(lambda: self.e, "PAYLOAD_OR_RECIPIENT_CHANGED")
    def test_recovery_requires_fresh_decision(self):
        self.check(timeout, "UNKNOWN")
        self.check(lambda: self.e, "REAPPROVAL_REQUIRED")
        # Stand-in for a separately authenticated, persisted support decision.
        self.job = approved(self.e, id="a2")
        self.check(lambda: self.e, "ATTEMPTED", 1)
    def test_durable_grant(self):
        grant = replace(self.e, mode="case-grant", policy="grant-v1", revision=1)
        plan = replace(self.e, eligible=False, revision=18)
        self.assertFalse(plan.eligible)
        self.job = approved(grant, GRANT_REPLY)
        self.check(lambda: grant, "ATTEMPTED", 1)
        self.assertEqual(self.adapter.calls[0][1], GRANT_REPLY)
    def test_residual_race_is_exposed(self):
        state = [self.e]
        def revoke():
            state[0] = replace(self.e, eligible=False, revision=18)
        result = self.guard.dispatch(self.job, lambda: state[0], 12, revoke)
        self.assertEqual(result, "ATTEMPTED")
        self.assertFalse(state[0].eligible)
        self.assertEqual(len(self.adapter.calls), 1)
    def test_direct_adapter_bypass_is_exposed(self):
        # Python object encapsulation is not a production IAM boundary.
        self.adapter.send(self.job.recipient, REPLY)
        self.assertEqual(len(self.adapter.calls), 1)
        self.assertEqual(self.guard.trace, [])

if __name__ == "__main__":
    unittest.main(verbosity=2)
