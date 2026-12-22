# OutbreakRoots

[![Tests](https://github.com/AyubKhan04/outbreakroots/actions/workflows/tests.yml/badge.svg)](https://github.com/AyubKhan04/outbreakroots/actions/workflows/tests.yml)

Turns India's weekly IDSP outbreak reports into a clean, searchable dataset of
where and why disease outbreaks happen: weddings, religious gatherings, mid-day
meals, water sources and more.

> **Status: early build.** The dataset holds three sample reports so far (weeks
> 1 and 10 of 2024, and week 10 of 2025).

## Latest week

This section will show the latest summary, key charts, dataset size, label
accuracy and update time once the pipeline is running.

## Build status

- [x] 1. Setup
- [ ] 2. Collect the report links and PDFs (written, not yet run on the live site)
- [ ] 3. Extract outbreak rows (works on 2024 and 2025 reports, other years untested)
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

## Collect and extract

The IDSP site refuses requests from GitHub's servers, so these run on your own
computer. Needs Python 3.13.

```
pip install -r requirements.txt
python -m pipeline.collect --limit 5
python -m pipeline.extract
```

Reports that IDSP keeps on Google Drive are added by hand. See the notes at the
top of `pipeline/collect.py`.

## Run the tests

```
pip install -r requirements-dev.txt
pytest
```

## Source and disclaimer

Data source: Integrated Disease Surveillance Programme (IDSP), Ministry of
Health & Family Welfare, Government of India.

This is a research project, not official health guidance. It is not affiliated
with IDSP or the Government of India.
