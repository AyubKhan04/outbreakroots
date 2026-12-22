# OutbreakRoots

[![Tests](https://github.com/AyubKhan04/outbreakroots/actions/workflows/tests.yml/badge.svg)](https://github.com/AyubKhan04/outbreakroots/actions/workflows/tests.yml)

Turns India's weekly IDSP outbreak reports into a clean, searchable dataset of
where and why disease outbreaks happen: weddings, religious gatherings, mid-day
meals, water sources and more.

> **Status: setup.** No data has been collected yet.

## Latest week

This section will show the latest summary, key charts, dataset size, label
accuracy and update time once the pipeline is running.

## Build status

- [x] 1. Setup
- [ ] 2. Collect the report links and PDFs
- [ ] 3. Extract outbreak rows
- [ ] 4. Backfill past years
- [ ] 5. Hand-label 200 test comments
- [ ] 6. Vector search
- [ ] 7. Label with a local model
- [ ] 8. Validation
- [ ] 9. Clustering for new patterns
- [ ] 10. Agent workflow
- [ ] 11. Analysis and reports
- [ ] 12. Weekly schedule
- [ ] 13. Final polish

## Folders

| Folder | Contents |
|---|---|
| `pipeline/` | Collect, extract, embed, label and validate |
| `search/` | Vector index, similar-outbreak search and clustering |
| `agents/` | LangGraph workflow |
| `analysis/` | Statistics and charts |
| `data/` | Dataset, labels, review queue and vector index |
| `reports/` | Weekly and monthly reports |
| `notebooks/` | Analysis and search notebooks |
| `tests/` | Automated checks |
| `docs/` | [Method](docs/method.md), [labels](docs/labels.md), [limitations](docs/limitations.md), [free limits](docs/free-limits.md) |

## Run the tests

Needs Python 3.13.

```
pip install -r requirements-dev.txt
pytest
```

## Disclaimer

This is a research project, not official health guidance. It is not affiliated
with IDSP or the Government of India.
