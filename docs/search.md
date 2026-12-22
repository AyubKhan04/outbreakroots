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

## Possible duplicates

`python -m search.duplicates` lists pairs with the same disease, district and
place, similar comments and start dates at most 14 days apart. They are saved in
`data/possible_duplicates.csv` for a person to check. Nothing is removed.
