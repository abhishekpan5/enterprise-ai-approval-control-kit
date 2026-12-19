# The Approval Was Valid. Then the Facts Changed.
Enterprise acceptance kit | Synthetic teaching model | v1

**Run:** Python 3.10+; no packages or credentials. Extract the archive, then run:

```sh
python acceptance.py
```

Observed locally: 16 tests, all passed. Two intentionally pass by reproducing a bypass and a check/use race. This is not a production implementation or a claim that those gaps are solved. `test-results.txt` is the captured local run. The sample never contacts a provider.

## Architecture contract

```mermaid
flowchart TD
    A[Agent proposes exact reply] --> B[Human approves evidence and payload]
    B --> Q[Durable job queue]
    Q --> G[Service-owned execution guard]
    D[Domain-owned entitlement and policy] --> G
    G -->|Allow attempt| S[Restricted sending adapter]
    G -->|Hold| H[Support lead: fresh decision or escalation]
    H --> B
    G --> L[Decision log]
    S --> P[External provider]
    S --> L
```

The provider credential belongs only to the guarded sending service. A real deployment must prevent agent/UI/replay/worker identities from bypassing it. The check/use interval between the authoritative read and provider acceptance still exists. The model uses in-memory jobs, fixture-supplied freshness and a fake adapter. It assumes approvals and inputs are authentic; `approved()` stands in for authenticated, durable approval creation, not a security check. No provider delivery, idempotency, retries, concurrency or exactly-once guarantee is implemented. Evidence equality is deliberately conservative; production must define which fields are material. The sample clock is integer minutes, not wall-clock time. `after_check` injects a deterministic change after the read, not a timing benchmark. The durable grant test uses a distinct approved message; it is not a claim that a mutable plan promise survives a downgrade.

## Staging acceptance checklist

Replace the fixture read with the authoritative business source and fake adapter with a staging capture endpoint. Run the unchanged and changed cases on the exact same approved bytes. Record approval ID, case, payload hash, original and current material evidence, deadline, guard version, reason, owner, adapter count. Inject timeout/staleness; verify the case survives restart and restoring a dependency does not release it without a fresh support decision. Exercise replay/resume and attempt direct dispatch with each real application identity. The direct path must be denied; all legitimate paths must enforce the same rule. Verify that provider evidence is recorded separately. Test policy changes, expiry, and the residual race. For a promise requiring no residual race, agree a committed case entitlement or redesign the promise. This kit does not substitute for those tests.

## Ownership and release gate

Service owner: enforcement, coverage and incident response. Data domain: current-evidence contract and dependency recovery. Policy owner: material facts, exceptions and accepted residual risk. Support lead: held cases, reapproval and escalation. Platform: reusable guard infrastructure and telemetry. Governance: independent verification. Release only when intended paths permit the positive case and stop changed or unverifiable evidence before the adapter, direct bypass is denied by deployment identity, held work is durable, and the business accepts or redesigns remaining risks.

## Sources
- https://cwe.mitre.org/data/definitions/367.html
- https://www.postgresql.org/docs/current/transaction-iso.html
- https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html
- https://docs.aws.amazon.com/ses/latest/dg/troubleshoot-error-messages.html
