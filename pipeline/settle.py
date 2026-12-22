"""Decide the final labels from the model's labels and the fixed rules.

    python -m pipeline.settle

This is the second pass. Where the model and the rules give the same label, it is
settled. Where they differ, or the model has not read the comment yet, the rules'
label is used and data/outbreak_labels.csv says so. docs/accuracy.md shows how
often each of them agrees with the test labels.
"""

import csv
import sys
from collections import Counter

from pipeline import rules
from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH, read_rows
from pipeline.label import LABELS, LABELS_PATH, identity
from search.index import key

SETTLED_PATH = DATA / "outbreak_labels.csv"
FIELDS = ("outbreak_id", "report_year", "report_week", *(name for label in LABELS for name in (label, f"{label}_basis")))
BOTH, DIFFER, RULES = "model and rules agree", "model and rules differ", "rules only"


def settle(row, answer=None):
    """Return the three labels for an outbreak, each with what it rests on."""
    result = {}
    for name, label in rules.label(row["comment"]).items():
        basis = RULES if answer is None else BOTH if answer[name] == label else DIFFER
        result.update({name: label, f"{name}_basis": basis})
    return result


def main():
    # An answer counts only for the comment it was given for.
    answers = {(*identity(row), row["comment_key"]): row for row in read_rows(LABELS_PATH)} if LABELS_PATH.exists() else {}
    rows = [row for row in read_rows(OUTBREAKS_PATH) if row["follow_up"] != "True"]
    settled = [{**row, **settle(row, answers.get((*identity(row), key(row["comment"]))))} for row in rows]
    with SETTLED_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(settled)
    counts = Counter(row[f"{name}_basis"] for row in settled for name in LABELS)
    print(f"Settled {len(settled)} outbreaks: " + ", ".join(f"{times} labels where {basis}" for basis, times in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
