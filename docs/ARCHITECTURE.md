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

### Why these weights? A transparent baseline decision policy

**Decision objective:** prioritize fictional accounts for human-reviewed discovery outreach for a hypothetical sales-operations automation product sold to industrial technology vendors. The score reflects relative fit for that action, not purchase probability, revenue, or expected ROI.

The original 35/25/25/15 weights were illustrative design assumptions, not estimated from historical outcomes or elicited from a documented expert panel. The following **swing-weighting rationale** makes the baseline explicit: rate the relative value of moving one criterion from confirmed absent to confirmed present, holding the others constant. Use a simple 20-point allocation, with solution relevance highest, business-model alignment and workflow need equally important, and scale a secondary modifier.

| Criterion | Swing points | Normalized weight | Decision rationale |
|---|---:|---:|---|
| Solution fit | 7 | 35% | Largest swing: the product is specifically intended for teams selling industrial AI, robotics or automation solutions. Sector membership alone is not enough. |
| B2B model | 5 | 25% | A relevant business-to-business selling motion is central to the proposed product's use case. |
| Growth-operations need | 5 | 25% | A suitable vendor still needs a concrete sales-operations problem to make discovery worthwhile. Equal importance to business-model alignment is a baseline policy assumption. |
| Company scale | 3 | 15% | Larger teams may have more repeatable workflows and capacity to adopt the product, but size alone does not establish a need or buying intent. |

Normalize each allocation as `weight = 100 × swing_points / sum(swing_points)`. Here the denominator is 20, giving 35, 25, 25 and 15. The allocation expresses a transparent trade-off (solution fit is valued at 1.4 times either of the middle criteria; scale at 0.6 times either), not observed effect sizes. This rationale is an AI-assisted formalization of the existing baseline and does not claim that a real stakeholder weighting exercise was conducted.

### Operational definition of each signal (proposed research rubric)

The engine currently accepts manually supplied/synthetic `true`, `false` and `null` values; it does not automatically verify evidence or enforce the example size threshold. Use the consistent rubric below when constructing future synthetic scenarios or reviewing publicly sourced evidence in an authorized private workflow.

| Signal | Confirmed (`true`) | Not present (`false`) | Unknown (`null`) |
|---|---|---|---|
| `solution_fit` | Product-level evidence that the firm sells robotics, industrial AI or industrial automation solutions to industrial customers. | Evidence establishes that it only uses these technologies internally or sells unrelated products/services. | Only a sector tag, vague marketing claim, or no adequate product-level evidence. |
| `b2b` | Evidence that the relevant product line sells to business customers (including enterprise or industrial buyers). | Evidence establishes a consumer-only selling model for the relevant line. | Buyer type is unclear; mixed B2B/B2C with no evidence about the relevant line. |
| `growth_need` | Concrete evidence of a sales-operations pain or initiative, e.g. manual account qualification, fragmented lead management, or an explicit sales-process improvement objective. | Credible evidence that the relevant pain is absent or not applicable. | No direct evidence of need; funding, hiring or company size alone are not sufficient. |
| `scale` | An initial illustrative threshold of at least 50 employees, supported by a current credible headcount estimate. | Credible headcount below 50. | Missing, stale, conflicting or too imprecise headcount evidence to resolve the threshold. |

The scale threshold is a proposed design assumption for a hypothetical vendor, not a measured break-even point. It must be validated or revised before using the rubric for real decisions. For each signal, record the evidence type, observation date, source reference, short rationale and reviewer decision in a private research record; publish only synthetic examples. Contradictions or lack of evidence remain unknown rather than being treated as negative. No person/contact data is required.

### Check the trade-offs before changing the model

Under the current rule, Tier A needs lower fit >= 70 and coverage >= 75; Tier B needs upper fit >= 70 if A is not reached; otherwise C.

| Fictional case | Lower–upper | Coverage | Tier | Interpretation |
|---|---:|---:|---|---|
| All four signals confirmed | 100–100 | 100% | A | Eligible for draft review, not a confirmed buyer. |
| Solution fit unknown, other three confirmed | 65–100 | 65% | B | Research solution fit before outreach. |
| Solution fit absent, other three confirmed | 65–65 | 100% | C | Cannot meet the score threshold. |
| B2B model absent, other three confirmed | 75–75 | 100% | A | Existing additive rule permits this; an explicit B2B eligibility gate may be preferable. |

The last case is a known conceptual limitation, not a claim that the engine already has a hard B2B gate. A future policy may require confirmed relevant B2B selling and solution fit before outreach; such a change must update the engine, browser sandbox, fixtures and tests together.

### Validation plan (not yet executed)

1. Review the rubric and relative swing priorities with the intended sales operator; document disagreements and reassess the 50-employee threshold.
2. Enumerate the 81 ternary signal combinations and compare the baseline against plausible alternative allocations (e.g. fit-first 45/20/25/10 and need-first 30/25/35/10), holding tier thresholds constant. Report tier changes and concrete boundary cases rather than only aggregate totals.
3. On an authorized prospective sample, label signals consistently, measure reviewer agreement and compare ranks with independently reviewed qualification/discovery outcomes. Do not equate outreach replies with product fit. If sufficient outcome data becomes available, calibrate weights on training data and evaluate on held-out accounts; report uncertainty, false positives and false negatives.
4. Version any change and preserve the original baseline for reproducibility. No real outreach or CRM writes are required for the synthetic validation.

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
