# Reports

- [Overview](overview.md): all outbreaks so far, with charts
- `weekly/`: one report for each weekly IDSP report collected
- `monthly/`: one report for each month, naming any week that is missing

`python -m analysis.report` writes them all from the files in `data/`, and the
"Latest week" part of the main README. They hold counts only and never quote a
comment. A week belongs to the month that holds its Thursday.

Outbreaks by setting and source, such as weddings or school meals, will be added
once the AI labels are measured and complete.
