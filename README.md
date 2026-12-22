# Industrial Growth Engine

[![CI](https://github.com/MoniPeyman/industrial-growth-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/MoniPeyman/industrial-growth-engine/actions/workflows/ci.yml)

Which industrial accounts should a small sales team call first, and how do you keep duplicates and weak data out of the outreach queue?

This project answers that on invented data. The product being sold (sales-operations automation for industrial AI, robotics and factory automation vendors) is hypothetical.

**[Open the live demo](https://monipeyman.github.io/industrial-growth-engine/demo/)**: pick an account on the radar, change its evidence, review a draft and classify a reply.

## My role

I set the goal and directed the work through my requests. AI wrote the code. This is a first version; the next thing I would improve is the depth of the analysis behind the scoring.

## Where to look

- [Scoring engine](src/growth_engine.py) and [tests](tests/)
- [n8n workflow](integrations/n8n/n8n_intake.json) and [architecture](docs/ARCHITECTURE.md)
- [Prompt design](docs/PROMPTS.md)
- [Benchmark results](reports/benchmark/benchmark.json) and [run logs](reports/history/)

## Results and evidence
| Evaluation | Result | Scope |
|---|---:|---|
| Clay company discovery | 20 company records | Live search, limited by plan |
| Clay evidence enrichment | 20 completed | Live company-level research |
| Claimed industrial solution fit | 16 yes, 4 unknown | Clay evidence classification, not independently verified |
| Synthetic scale test | 100 unique accounts, 102 events | Repeatable local run |
| Native n8n integration | 100 accounts processed; authenticated webhook, scoring, upsert, replay and error handling passed | n8n 2.50.15 loopback runtime; synthetic data only |
| Duplicate webhook replay | 1 suppressed | Verified through n8n and SQLite |
| Tier A / B / C | 40 / 40 / 20 | Fictional signals, not measured market proportions |
| Drafts queued | 40 | Fictional; review required |
| Live CRM writes and emails | 0 | Intentional safe mode |

Real company names, URLs, source descriptions and individual contacts are **not included** in the repository. No startup or customer data is used. There is no live campaign, pipeline revenue, conversion rate or measured cost saving. Cost and productivity claims require paired manual-versus-automated trials.

## Workflow
```mermaid
flowchart LR
  A[Clay or account CSV] --> B[Authenticated n8n intake]
  B --> C[Validate and deduplicate]
  C --> D[Evidence-based ICP score]
  D --> E[Local CRM upsert preview]
  D --> F[Research prompt]
  F --> G[Draft approval queue]
  G --> H[Lemlist-ready draft preview]
  G --> I[Simulated reply triage]
  C --> J[Audit log]
```

**ICP model:** solution fit 35, B2B model 25, growth-operations need 25, scale 15. Unknown is neither true nor false: each account has a lower and upper fit score, plus weighted evidence coverage. Tier A requires lower score ≥70 and coverage ≥75; B requires upper score ≥70. These illustrative weights are hypotheses, not a trained or validated propensity model.

The optional Claude adapter uses a structured prompt and rejects malformed output. Offline mode uses deterministic templates. No personal data; research evidence is treated as untrusted input. Draft review and reply suppression are explicit states. The public demo rejects any real domain.

## Run locally
Python 3.10+; standard library only.
```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python -m src.growth_engine demo --db demo.db --out output
# Open output/demo_dashboard.html locally
```
The database path must not already exist. For webhook tests run `GTM_TOKEN=local-test-secret python -m src.growth_engine serve` and import `integrations/n8n/n8n_intake.json` into an isolated n8n instance, configuring Header Auth credentials. The webhook returns the Python API status and response body. The native n8n runtime test generates temporary credentials, starts both services on loopback, and sends 100 fictional accounts through the published workflow. Run with n8n 2.50.15 installed: `python -m tests.integration.n8n_runtime`. See [runtime evidence](reports/history/N8N_TEST_RESULTS.txt). The instance is shut down after testing.

## Integration status
- **Clay:** live 20-company search and custom evidence enrichment, results kept private.
- **HubSpot:** CSV upsert preview and local CRM state; no write to a real portal; a dedicated test portal is required to exercise the live connector.
- **Lemlist:** campaign drafts exported to CSV; no campaign created in a live workspace and no external sends. A separate controlled self-email delivery test via Gmail passed; this did not exercise Lemlist or the n8n pipeline.
- **Claude:** structured-output adapter with mocked transport test; actual API usage requires opt-in credentials.
- **Sales Navigator:** input schema inspired by account exports, no direct integration claimed.
- **n8n:** native runtime verified with 100 accounts, authenticated webhook, score validation, correct 201/200/400/403 responses, replay protection, upsert and invalid input rejection. No persistent hosted n8n service.

See [Prompt design and review](docs/PROMPTS.md) for the reasoning and human gates.
