# Similar-outbreak search

```
python -m search "illness after wedding food in Tamil Nadu"
```

The search finds outbreaks by meaning, so "stomach upset at a housewarming" also
finds "vomiting after attending a housewarming ceremony". Naming a state limits
the results to it. Each result shows the sentence that matched and a link to the
source report.

## How it works

- Each sentence of a comment becomes a vector, using all-MiniLM-L6-v2, a small
  open model (Apache 2.0) that runs on an ordinary CPU. The first run downloads
  it (83 MB). It works in English, the language of the reports.
- Routine sentences found in most reports are left out.
- Sentences that share words with the search, or a listed synonym such as jail
  for prison, get a higher score.
- The vectors are saved in `data/vectors/`, one file per year, about 4 MB in all.
  At this size a plain NumPy comparison is fast enough, so no separate vector
  database is used.

## How well it works

`python -m search.evaluate` runs 14 everyday searches and checks the top 10
results for telltale words. By meaning alone, 106 of 140 results were right. With
the word bonus it was 118. The synonyms were chosen after seeing these searches,
so expect somewhat less on new ones. "Rat fever from paddy fields" still does badly, with
1 right result.

## New pattern candidates

`python -m search.patterns` looks for causes that the settings list does not cover:

1. It takes the sentences that explain a cause and name none of the known settings.
2. It keeps the words that name the cause, such as "wild mushrooms".
3. It groups those words by meaning with HDBSCAN, and lists each group found in at
   least 4 outbreaks and 3 districts.

`data/pattern_candidates.csv` shows those seen in the last 8 report weeks first. They
are suggestions, and a person decides whether one becomes a label. Counts are too
low, because an outbreak is missed when its cause is worded in an unusual way.

## Possible duplicates

`python -m search.duplicates` lists pairs with the same disease, district and
place, similar comments and start dates at most 14 days apart. They are saved in
`data/possible_duplicates.csv` for a person to check. Nothing is removed.
