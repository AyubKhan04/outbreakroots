"""Measure how often the small model agrees with the 200 comments that Claude labelled.

    python -m pipeline.accuracy            # needs the model
    python -m pipeline.accuracy --report   # write the report again from saved answers

Each comment is labelled twice, with and without the nearest labelled
examples. A comment is never shown its own labels. The result goes to
docs/accuracy.md, and every answer to data/accuracy.csv.

Claude labelled the comments, not a person, so the score is agreement with Claude.
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from pipeline import rules
from pipeline.collect import DATA
from pipeline.extract import read_rows
from pipeline.gold import SAMPLE_PATH
from pipeline.label import EXAMPLES, LABELS, MODEL, PROMPT_VERSION, Gold, ask
from search.index import Index

ANSWERS_PATH = DATA / "accuracy.csv"
REPORT_PATH = Path(__file__).resolve().parent.parent / "docs" / "accuracy.md"
NAMES = {"setting": "Setting", "source": "Suspected source", "lab_confirmed": "Lab confirmed"}
FIELDS = ("outbreak_id", "examples", "label", "by_claude", "by_model", "confidence", "correct", "weight")


def weights(rows, sample):
    """How many comments in the whole dataset each labelled comment stands for."""
    group = {row["outbreak_id"]: (row["sample_group"], int(row["group_size"])) for row in sample}
    labelled = Counter(group[row["outbreak_id"]][0] for row in rows)
    return {row["outbreak_id"]: group[row["outbreak_id"]][1] / labelled[group[row["outbreak_id"]][0]] for row in rows}


def measure(gold, sample, model=MODEL):
    """Label every test comment. A reply that cannot be read counts as wrong."""
    weight = weights(gold.rows, sample)
    answers = []
    for position, row in zip(gold.positions, gold.rows):
        for count in (0, EXAMPLES):
            try:
                result = ask(row["comment"], gold.nearest(position, count) if count else (), model)
            except ValueError as error:
                print(f"{row['outbreak_id']}: {error}", file=sys.stderr)
                result = {}
            answers += [{
                "outbreak_id": row["outbreak_id"], "examples": count, "label": name,
                "by_claude": row[name], "by_model": result.get(name, ""),
                "confidence": result.get(f"{name}_confidence", 0),
                "correct": result.get(name) == row[name], "weight": weight[row["outbreak_id"]],
            } for name in LABELS]
    return answers


def add_rules(answers, comments):
    """Give each answer the label from the fixed rules, for comparison."""
    ruled = {name: rules.label(comment) for name, comment in comments.items()}
    return [{**answer, "by_rules": ruled[answer["outbreak_id"]][answer["label"]]} for answer in answers]


def share(answers, weighted=False):
    total = sum(a["weight"] if weighted else 1 for a in answers)
    return sum((a["weight"] if weighted else 1) for a in answers if a["correct"]) / total if total else 0.0


def report(answers, model=MODEL):
    comments = len({a["outbreak_id"] for a in answers})
    lines = [
        "# Label accuracy", "",
        f"Model `{model}`, prompt version {PROMPT_VERSION}, measured on {comments} test comments.", "",
        "**Claude labelled the test comments, not a person.** The scores show how often the small model",
        "agrees with Claude. They do not show how often it is right.", "",
        f"| Label | Without examples | With {EXAMPLES} examples | With examples, whole dataset (estimate) | Always the commonest label |",
        "|---|---|---|---|---|",
    ]
    for name in LABELS:
        without, with_ = ([a for a in answers if a["label"] == name and a["examples"] == n] for n in (0, EXAMPLES))
        commonest = Counter(a["by_claude"] for a in with_).most_common(1)[0][1] / len(with_)
        lines.append(f"| {NAMES[name]} | {share(without):.0%} | {share(with_):.0%} | {share(with_, True):.0%} | {commonest:.0%} |")
    lines += [
        "", "The test comments hold more weddings, schools and similar settings than the dataset",
        "does. The estimate for the whole dataset corrects for that. The last column is what a",
        "labeller would score on these comments without reading them.", "",
        "## Does confidence mean anything?", "",
        "Share of labels that agree with Claude, by the confidence given (with examples).", "",
        "| Confidence | Labels | Agree |", "|---|---|---|",
    ]
    used = [a for a in answers if a["examples"] == EXAMPLES]
    for low, high in ((0, 0.5), (0.5, 0.8), (0.8, 0.95), (0.95, 1.01)):
        band = [a for a in used if low <= a["confidence"] < high]
        if band:
            lines.append(f"| {low} to {min(high, 1)} | {len(band)} | {share(band):.0%} |")
    lines += [
        "", "## A second opinion from fixed rules", "",
        "The [fixed rules](labelling.md#labels-read-by-fixed-rules) label the same comments. They were written while",
        "looking at these comments, so their own score here is too kind.", "",
        "| Label | Model | Rules | Both give the same label | Agree with Claude when they do |", "|---|---|---|---|---|",
    ]
    for name in LABELS:
        these = [a for a in used if a["label"] == name]
        same = [a for a in these if a["by_model"] == a["by_rules"]]
        ruled = sum(a["by_rules"] == a["by_claude"] for a in these) / len(these)
        lines.append(f"| {NAMES[name]} | {share(these):.0%} | {ruled:.0%} | {len(same) / len(these):.0%} | {share(same):.0%} |")
    lines += ["", "## Settings most often confused", "", "| By Claude | By small model | Comments |", "|---|---|---|"]
    wrong = Counter((a["by_claude"], a["by_model"] or "(no answer)") for a in used if a["label"] == "setting" and not a["correct"])
    lines += [f"| {claude} | {machine} | {count} |" for (claude, machine), count in wrong.most_common(10)]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure agreement with Claude's labels.")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--report", action="store_true", help="only write the report again from data/accuracy.csv")
    args = parser.parse_args(argv)
    gold = Gold.load(Index.load())
    if len(gold.rows) <= EXAMPLES:
        print("There are too few labels in data/gold_labels.csv.", file=sys.stderr)
        return 1
    if args.report:
        answers = [{**row, "examples": int(row["examples"]), "confidence": float(row["confidence"]),
                    "correct": row["correct"] == "True", "weight": float(row["weight"])} for row in read_rows(ANSWERS_PATH)]
    else:
        answers = measure(gold, read_rows(SAMPLE_PATH), args.model)
        with ANSWERS_PATH.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(answers)
    answers = add_rules(answers, {row["outbreak_id"]: row["comment"] for row in gold.rows})
    REPORT_PATH.write_text(report(answers, args.model), encoding="utf-8")
    print(REPORT_PATH.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
