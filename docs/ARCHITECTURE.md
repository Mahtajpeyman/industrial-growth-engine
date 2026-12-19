# Architecture and product direction

## Product boundary

Industrial Growth Engine is a sales-operations workbench for a hypothetical industrial technology vendor. The operator's job is to move evidence-backed accounts into a human-approved outreach queue, not to maximize email volume. The primary outcome is a traceable prioritization and safe next action for each fictional account.

## Implemented architecture

```mermaid
flowchart LR
  S[Synthetic account fixture] --> N[Normalize and validate]
  W[Optional authenticated n8n intake] --> H[Loopback HTTP handler]
  H --> N
  N --> I[Event digest and replay gate]
  I --> R[Offline research or opt-in LLM adapter]
  I --> Q[Weighted evidence scoring]
  R --> U[(SQLite account upsert)]
  Q --> U
  U --> D[Eligible draft]
  D --> V[Human review]
  V --> T[Simulated reply and next action]
  U --> A[Audit and report exports]
  T --> A
  A -. Recorded snapshot .-> P[Static browser demo]
```

The Python service and the published browser demo are separate execution surfaces. The browser sandbox runs in memory using fictional fixtures; it does not call the Python service, n8n, a live CRM or an LLM. The report snapshot comes from a repeatable synthetic Python run. An approved draft is not a sent email.

| Boundary | Implementation | Evidence |
|---|---|---|
| Input and identity | `normalize()`, fictional `.invalid` domain, exact Boolean-or-null evidence fields | [Regression suite](../tests/test_growth_engine.py) |
| State and idempotency | `ingest()`: SHA-256 event digest, replay check before research and again inside transaction; domain-keyed upsert | [Core engine](../src/growth_engine.py) |
| Research | Offline template by default; optional validated Claude JSON response | [Prompt contract](PROMPTS.md) |
| Human gate | Tier A only; pending review → approved/rejected → simulated reply or suppression. Account updates invalidate unsent drafts, preserve suppression and simulated replies | [Regression suite](../tests/test_growth_engine.py) |
| HTTP intake | Loopback only; bearer authentication, JSON and body-size checks; 201 created, 200 updated/replayed, 400 invalid/conflict | [n8n template](../integrations/n8n/n8n_intake.json) |
| Reporting | `snapshot()`, `export_report()` → metrics, CRM preview, draft CSV and HTML | [Benchmark](../reports/benchmark/benchmark.json) |

## Evidence model

Solution fit (35), B2B model (25), growth need (25), scale (15). A confirmed signal adds its weight to the lower and upper score. Unknown adds to the upper score only; absent adds to neither. Coverage is the sum of known weights. A: lower ≥70 and coverage ≥75; B: upper ≥70, otherwise C. This is a fixed, illustrative prioritization rule, not a probability of purchase.

## Design decision: prioritize reviewability over delivery volume

Keep the existing deterministic reference engine as a testable baseline. Extend the operator-facing demo around qualification, evidence gaps, review decisions and reply routing. Do not expose private enrichment data or add real sending. The public UI and backend must have explicit labels wherever behavior is simulated or independent rather than integrated.

## Next demo iteration (planned, not implemented)

| Work package | Acceptance criterion |
|---|---|
| Account workspace | A reviewer can filter by segment/tier, explain an account's score and find missing evidence without scrolling the entire dataset. |
| Outreach queue | The status/next action is explicit; a low-fit or suppressed account cannot create a draft; approve/reject does not send mail. |
| Traceability | A reviewer can inspect why an account moved state and export a fictional CRM preview; distinguish static benchmark from browser sandbox. |
| Verification | Existing Python regressions stay green; verify qualification, approval, simulated opt-out and reset in the live demo, including narrow-screen usability. |

No claimed revenue, conversion rate, production throughput or live delivery is implied. Development and review are AI-assisted; actual evidence is linked above.
