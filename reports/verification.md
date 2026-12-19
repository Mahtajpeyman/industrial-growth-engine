# Repository restructure verification

The reorganized Python source and test suite were run locally before publication.

| Check | Result |
|---|---|
| Unit and local HTTP integration tests | 15 passed |
| Synthetic demo build | Passed (100 fictional accounts) |
| Live CRM writes and outbound emails | 0 / 0 |

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python -m src.growth_engine demo --db ci-demo.db --out ci-output
```

Use a new database path on repeat runs. Historical n8n runtime results are in [history/](history/); the optional n8n runtime suite was not rerun as part of this directory-only migration. Current remote CI results are available under Actions.
