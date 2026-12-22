# Reports

- [Overview](overview.md): all outbreaks so far, with charts
- [Settings and sources](settings.md): weddings, schools, hostels and more, and suspected water
- `weekly/`: one report for each weekly IDSP report collected
- `monthly/`: one report for each month, naming any week that is missing

`python -m analysis.report` writes them all from the files in `data/`, and the
"Latest week" part of the main README. They hold counts only and never quote a
comment. A week belongs to the month that holds its Thursday.
