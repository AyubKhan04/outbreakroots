# Data

Source: Integrated Disease Surveillance Programme (IDSP), Ministry of Health &
Family Welfare, Government of India, [weekly outbreak reports](https://idsp.mohfw.gov.in/index4.php?lang=1&level=0&linkid=406&lid=3689).

| File | Contents |
|---|---|
| `report_index.csv` | Reports collected so far, with source link and checksum |
| `outbreaks.csv` | One row per outbreak, with source link and page |
| `gold_sample.csv` | The 200 comments chosen for testing |
| `gold_labels.csv` | Labels for those 200 comments, written by Claude, not by a person |
| `gold_extra_labels.csv` | 60 more comments labelled by Claude, used to test the fixed rules |
| `outbreak_labels.csv` | Setting, suspected source and lab result for each outbreak, and what each label rests on |
| `facts.csv` | Samples, health camps, chlorination, ages and germs found, one row per outbreak |
| `possible_duplicates.csv` | Pairs that may be one outbreak reported twice |
| `pattern_candidates.csv` | Groups of outbreaks that may deserve a new label |
| `districts.csv` | District names seen so far, used to spot new or misspelt ones |
| `review_queue.csv` | Doubtful rows, with the reason, for a person to look at |
| `vectors/` | Vector index for the similar-outbreak search |
| `extract_issues.csv` | Rows that could not be read and need a check by hand |

The PDFs are not stored in the repository. More than 800 of them would make it
too large, so each row links to its source instead. IDSP's
[copyright policy](https://idsp.mohfw.gov.in/index1.php?lang=1&level=0&linkid=50&lid=629)
allows its material to be reproduced if the source is credited prominently and
the material is not used in a misleading or derogatory way.

## Counting outbreaks

- Leave out rows where `follow_up` is `True`. They update an outbreak that is
  already in the dataset.
- `reported_late` marks outbreaks from earlier weeks. They have a start date but
  no reporting date.
- `disease` is tidied so that spelling variants match. `disease_as_printed` keeps
  the wording in the report.

- `district` uses one spelling for each district. `district_as_printed` keeps the
  wording in the report. A row that lists many districts says "Several districts".

## Review queue

`python -m pipeline.validate` checks every row for deaths above cases, zero or very
large counts, dates that do not fit the report week, repeated IDs, IDs that belong
to another state, and district names not seen before. Doubtful rows stay in the
dataset unchanged. The few dates compared with the PDFs so far were misprints in
the report itself, not reading errors.

The setting, source and lab labels in `outbreak_labels.csv` are never final facts.
Each has a `_basis` column that says whether the model and the rules agree.
