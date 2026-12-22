"""List pairs of outbreaks that may be the same event reported twice.

    python -m search.duplicates

A pair is listed when the disease and district match, the start dates are close,
the comments are similar in meaning and they name the same place. Meaning alone
is not enough, because reports from neighbouring villages often use the same words.
Nothing is removed from the dataset. A person has to check each pair.
"""

import csv
import re
from collections import defaultdict
from datetime import date

from pipeline.collect import DATA
from search.index import Index

DUPLICATES_PATH = DATA / "possible_duplicates.csv"
MAX_DAYS = 14
MIN_SIMILARITY = 0.85
MIN_SAME_PLACE = 0.8
NAMES = ("first_id", "second_id", "state", "district", "disease", "first_cases", "second_cases",
         "days_apart", "similarity")
COMMON_WORDS = set(
    "a and block case cases chc district from health facility in name of phc reported sc sub the under "
    "uphc village villages ward was were hsc taluk taluka tehsil sub-district".split()
)


def place_words(row):
    first = re.split(r"\.\s", row["comment"], maxsplit=1)[0].lower()
    words = set(re.findall(r"[a-z]+|\d+", first)) - COMMON_WORDS
    return words - set(re.findall(r"[a-z]+", row["district"].lower()))


def overlap(first, second):
    return len(first & second) / len(first | second) if first and second else 0


def find(index):
    vectors = index.outbreak_vectors()
    groups = defaultdict(list)
    for i, row in enumerate(index.rows):
        groups[row["state"], row["district"].lower(), row["disease"]].append(i)
    pairs = []
    for members in groups.values():
        for position, i in enumerate(members):
            for j in members[position + 1:]:
                a, b = index.rows[i], index.rows[j]
                days = abs((date.fromisoformat(a["start_date"]) - date.fromisoformat(b["start_date"])).days)
                similarity = float(vectors[i] @ vectors[j])
                if days > MAX_DAYS or similarity < MIN_SIMILARITY:
                    continue
                if overlap(place_words(a), place_words(b)) < MIN_SAME_PLACE:
                    continue
                pairs.append(dict(zip(NAMES, (
                    a["outbreak_id"], b["outbreak_id"], a["state"], a["district"], a["disease"],
                    a["cases"], b["cases"], days, f"{similarity:.2f}",
                ))))
    return sorted(pairs, key=lambda p: (-float(p["similarity"]), p["first_id"]))


def main():
    pairs = find(Index.load())
    with DUPLICATES_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, NAMES, lineterminator="\n")
        writer.writeheader()
        writer.writerows(pairs)
    print(f"Listed {len(pairs)} possible duplicates")


if __name__ == "__main__":
    main()
