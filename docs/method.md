# Method

This page describes the planned design. See the build status in the
[README](../README.md) for what exists today.

## Weekly steps

1. **Collect** new weekly reports from the IDSP site, with slow, polite requests.
2. **Extract** each outbreak row: ID, state, district, disease, cases, deaths,
   dates, status and comment.
3. **Embed** each comment as a vector and add it to the index.
4. **Label** each comment with a small local model, shown the five most similar
   labelled examples.
5. **Validate** labels and numbers. Uncertain labels go to a review queue.
6. **Find patterns**: possible duplicates and new outbreak settings.
7. **Analyse** the dataset and draw charts.
8. **Write** the weekly report.
9. **Review** the report by checking every number against the dataset.

If a step fails, the run stops and opens a GitHub Issue.

## Safeguards

- Comment text is treated as data, never as instructions to the model.
- Reports contain aggregate counts only, with no names.
- Accuracy is measured on 200 comments whenever the prompts or the model change.
  Claude labelled them, not a person, so the score is agreement with Claude.
