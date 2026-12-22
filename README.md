# OutbreakRoots

[![Tests](https://github.com/AyubKhan04/outbreakroots/actions/workflows/tests.yml/badge.svg)](https://github.com/AyubKhan04/outbreakroots/actions/workflows/tests.yml)

Turns India's weekly IDSP outbreak reports into a clean, searchable dataset of
where and why disease outbreaks happen: weddings, religious gatherings, mid-day
meals, water sources and more.

> **Status: early build.** The dataset holds 4,313 outbreaks from 82 weekly
> reports: all of 2024 except week 4, weeks 1 to 13 of 2025, 17 weeks of 2023
> and one week of 2020.

## Latest week

<!-- latest:start -->
**Week 13 of 2025** is the newest report collected.

**40 outbreaks** in 15 states and territories, with 763 cases and 1 death. That is fewer than the average of 48 in the 4 reports before.

| Disease | Outbreaks | Cases | Deaths |
|---|---:|---:|---:|
| Chickenpox | 12 | 105 | 0 |
| Acute Diarrheal Disease | 7 | 170 | 0 |
| Hepatitis A | 6 | 136 | 0 |
| Food Poisoning | 4 | 151 | 0 |
| Measles | 4 | 110 | 0 |
| 6 more | 7 | 91 | 1 |

![Outbreaks in each weekly report](reports/charts/weekly.svg)

[Full weekly report](reports/weekly/2025-W13.md) · [March 2025](reports/monthly/2025-03.md) · [Overview](reports/overview.md) · [Settings and sources](reports/settings.md)

Dataset: 4,313 outbreaks from 82 weekly reports.
<!-- latest:end -->

## Build status

- [x] 1. Setup
- [ ] 2. Collect the report links and PDFs (written, not yet run on the live site)
- [ ] 3. Extract outbreak rows (works on reports that number each outbreak, not yet on older ones such as 2011 and 2013)
- [ ] 4. Backfill past years (82 reports done)
- [x] 5. Label 200 test comments (by Claude, not by a person)
- [x] 6. Vector search
- [ ] 7. Label with a local model (written, accuracy being measured)
- [ ] 8. Validation (rows checked, second pass on uncertain labels to come)
- [x] 9. Clustering for new patterns
- [x] 10. Agent workflow
- [ ] 11. Analysis and reports (done with labels from fixed rules, to be updated with the AI labels)
- [ ] 12. Weekly update (starts when a PDF is uploaded to [`inbox/`](inbox/README.md), not yet tried on GitHub)
- [ ] 13. Final polish

## Folders

| Folder | Contents |
|---|---|
| `pipeline/` | Collect, extract, embed, label and validate |
| `search/` | Vector index, similar-outbreak search and clustering |
| `agents/` | [LangGraph workflow](docs/agents.md) that runs every step, and the report reviewer |
| `analysis/` | Statistics and charts |
| `data/` | Dataset, labels, review queue and vector index |
| `reports/` | [Overview](reports/overview.md), [settings and sources](reports/settings.md), weekly and monthly reports |
| `web/` | The [Streamlit website](web/README.md) |
| `notebooks/` | Analysis and search notebooks |
| `tests/` | Automated checks |
| `docs/` | [Method](docs/method.md), [labels](docs/labels.md), [labelling](docs/labelling.md), [search](docs/search.md), [limitations](docs/limitations.md), [free limits](docs/free-limits.md) |

## Search for similar outbreaks

Needs Python 3.13. The first search downloads a small open model (83 MB).

```
pip install -r requirements.txt
python -m search "illness after wedding food in Tamil Nadu"
```

[How the search works](docs/search.md)

## Website

```
pip install -r web/requirements.txt
streamlit run web/app.py
```

[How to publish it for free](web/README.md#publish-it-for-free)

## Add a new week

Upload the PDF to [`inbox/`](inbox/README.md). GitHub does the rest.

## Collect and extract

The IDSP site refuses requests from GitHub's servers, so these run on your own
computer. Needs Python 3.13.

```
pip install -r requirements.txt
python -m agents.workflow
```

Or one step at a time:

```
python -m pipeline.collect --limit 5
python -m pipeline.extract
python -m search.index
python -m search.duplicates
python -m search.patterns
python -m pipeline.facts
python -m pipeline.settle
python -m pipeline.validate
python -m analysis.report
python -m agents.reviewer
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
