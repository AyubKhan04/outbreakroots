"""List groups of outbreaks that share a cause the settings list does not cover.

    python -m search.patterns

Takes the sentences that explain a cause but name none of the known settings, keeps
the words that name the cause, and groups those by meaning (HDBSCAN). A group seen in
several districts may deserve its own label, such as wild mushrooms or hand pumps. These are suggestions:
a person decides whether a group becomes a label.
"""

import csv
import re
import sys
from collections import Counter

import numpy as np
from sklearn.cluster import HDBSCAN

from pipeline.collect import DATA
from pipeline.gold import GROUPS
from search.index import Index
from search.model import Embedder

PATTERNS_PATH = DATA / "pattern_candidates.csv"
FIELDS = ("pattern", "example", "outbreaks", "districts", "states", "recent", "first_week", "last_week", "diseases", "outbreak_ids")
MIN_OUTBREAKS = 4
MIN_DISTRICTS = 3
SAME_PATTERN = 0.75  # Groups whose average meaning is at least this close are joined.
SHARED_WORD = 0.4  # Share of a group's sentences that must have a word in common.
RECENT_WEEKS = 8  # Report weeks, counted back from the newest one in the dataset.

KNOWN = re.compile("|".join(words for _, words, _ in GROUPS if words), re.IGNORECASE)
CAUSE = re.compile(
    r"consum|\beat|\bate\b|\bafter (?:having|taking|drinking|inhal|exposure|contact|playing|bath|swim)|\bdr[aiu]nk"
    r"|\bcaused?\b|due to|source of|\bleak|sewage|drainage|\bworkers?\b|contact with|exposure"
    r"|migrant|\bgas\b|inhal|\bmess\b|\bpond|\bwell\b|bore ?well|hand ?pump|\bwork(?:ing|ed)? (?:in|at)", re.IGNORECASE)
# Results, treatment and single patients say nothing about a shared cause.
UNRELATED = re.compile(
    r"expired|\bdeaths?\b|died|succumbed|\bdead\b|awareness|educat|instruct|disinfect|vector|advis|sensiti|\biec\b|alternat|house to house|chlorinat"
    r"|health camp|positive|negative|\bigm\b|samples?\b|swabs?\b|elisa|immuni|vaccin|prophylaxis|\barv\b|surveillance"
    r"|survey|potable|travel|symptomatic|treated|dog bite|\b(?:he|she|his|her|patient)\b|^cases (?:were )?reported from", re.IGNORECASE)
# Words that say nothing about the particular cause. What is left of a sentence, such as
# "wild mushrooms" or "pipeline leakage", is what gets grouped.
VAGUE = set(
    "the a an of and or in to by from after with was were is are be been have has had all most majority cases case people "
    "person individual individuals villagers community family families members children students labors workers worker "
    "their they this that who which as per for no not do did done during before since about around between into through "
    "other others same different some any one two three four five day night today afternoon morning evening occasion "
    "suspected possible probable might may could outbreak cause caused causing due reason source history found identified "
    "consumption consumed consuming eating ate eat having taken taking used purpose food foods meal item items cooked "
    "contaminated contamination water drinking drank drink supply supplied unsafe stale infected infection presented "
    "present complaints symptom symptoms developed illness reported loose motion motions stool stools vomiting nausea "
    "abdominal stomach pain abdomen cramps fever chills diarrhea diarrhoea dysentery headache giddiness dizziness "
    "drowsiness weakness dehydration body ache multiple episodes repeated watery mild severe common place kitchen area "
    "village district sub block town ward house home households local locality near nearby situated dinner lunch "
    "breakfast on at social event poor hygiene affected repaired seen etc".split())
MAX_WORDS = 8  # A longer remainder is a story, not a cause.


def cause_words(sentence):
    """Return the words that name a particular cause outside the known settings, or an empty string."""
    if not CAUSE.search(sentence) or UNRELATED.search(sentence) or KNOWN.search(sentence):
        return ""
    words = [word for word in re.findall(r"[a-z]{2,}", sentence.lower()) if word not in VAGUE]
    return " ".join(words) if len(words) <= MAX_WORDS else ""


def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


def group(vectors):
    """Return lists of positions whose vectors are close in meaning."""
    found = HDBSCAN(min_cluster_size=MIN_OUTBREAKS, min_samples=2, cluster_selection_method="leaf", copy=True).fit_predict(vectors)
    groups = [np.flatnonzero(found == number).tolist() for number in range(found.max() + 1)]
    while len(groups) > 1:
        centres = unit(np.array([vectors[members].mean(axis=0) for members in groups]))
        closeness = np.triu(centres @ centres.T, k=1)
        first, second = np.unravel_index(closeness.argmax(), closeness.shape)
        if closeness[first, second] < SAME_PATTERN:
            break
        groups[first] += groups.pop(second)
    return groups


def week(row):
    return int(row["report_year"]), int(row["report_week"])


def find(index, embed=None):
    """Return the candidates, those seen most in recent weeks first."""
    causes = [(i, words) for i, words in enumerate(map(cause_words, index.texts)) if words]
    if len(causes) < MIN_OUTBREAKS:
        return []
    positions, phrases = zip(*causes)
    vectors = unit(np.asarray((embed or Embedder())(list(phrases))))
    recent = set(sorted({week(row) for row in index.rows})[-RECENT_WEEKS:])
    candidates = []
    for members in group(vectors):
        rows = [index.rows[i] for i in sorted({int(index.owner[positions[m]]) for m in members})]
        districts = {(row["state"], row["district"]) for row in rows}
        if len(rows) < MIN_OUTBREAKS or len(districts) < MIN_DISTRICTS:
            continue
        word, times = Counter(word for m in members for word in set(phrases[m].split())).most_common(1)[0]
        if times < SHARED_WORD * len(members):  # Loosely alike, with nothing in common to name.
            continue
        pattern = Counter(phrases[m] for m in members if word in phrases[m].split()).most_common(1)[0][0]
        example = next(index.texts[positions[m]] for m in members if phrases[m] == pattern)
        weeks = sorted(week(row) for row in rows)
        candidates.append({
            "pattern": pattern, "example": example,
            "outbreaks": len(rows), "districts": len(districts), "states": len({row["state"] for row in rows}),
            "recent": sum(week(row) in recent for row in rows),
            "first_week": "{}-W{:02}".format(*weeks[0]), "last_week": "{}-W{:02}".format(*weeks[-1]),
            "diseases": "; ".join(name for name, _ in Counter(row["disease"] for row in rows).most_common(3)),
            "outbreak_ids": " ".join(row["outbreak_id"] for row in rows),
        })
    return sorted(candidates, key=lambda c: (-c["recent"], -c["outbreaks"], c["pattern"]))


def main():
    candidates = find(Index.load())
    with PATTERNS_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(candidates)
    print(f"Listed {len(candidates)} pattern candidates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
