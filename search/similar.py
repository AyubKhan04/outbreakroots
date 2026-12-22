"""Find outbreaks that are similar in meaning to a description.

    python -m search "illness after wedding food in Tamil Nadu"

A state named in the search limits the results to that state. Sentences that use
the same words as the search, or a listed synonym, get a higher score.
"""

import argparse
import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np

from pipeline.extract import STATES
from search.index import Index
from search.model import Embedder


WORD_WEIGHT = 0.3  # How much shared words can add to a similarity of at most 1.
FILLER = set(
    "a after all among an and at because by case cases caused for from had having ill illness in is of on or "
    "outbreak people sick that the to was were with".split()
)
SYNONYMS = {
    word: group
    for group in (
        {"wedding", "marriage"},
        {"prison", "jail", "inmate"},
        {"funeral", "cremation", "shradh"},
        {"labourer", "laborer", "labour"},
        {"temple", "religious", "prasad", "puja", "pooja"},
        {"lunch", "meal"},
        {"farm", "paddy", "agricultural"},
    )
    for word in group
}


@dataclass(frozen=True)
class Match:
    row: dict
    score: float  # Similarity in meaning, plus the bonus for shared words.
    sentence: str  # The part of the comment that matched best.


def split_state(query):
    """Return (query without the state, state name or None)."""
    for name in sorted(STATES, key=len, reverse=True):
        found = re.search(rf"\s*(?:\b(?:in|from|at)\s+)?\b{re.escape(name)}\b", query, re.IGNORECASE)
        if found:
            rest = (query[:found.start()] + query[found.end():]).strip()
            return rest or query, STATES[name]
    return query, None


def words(text):
    """Return the text's words without plural endings or filler words."""
    found = re.findall(r"[a-z]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found} - FILLER


def word_scores(query, texts):
    """Score each text from 0 to 1 by the query words it shares. Rare words count more."""
    groups = [SYNONYMS.get(word, {word}) for word in words(query)]
    if not groups:
        return np.zeros(len(texts))
    shared = [[i for i, group in enumerate(groups) if group & words(text)] for text in texts]
    counts = Counter(i for hits in shared for i in hits)
    weights = [math.log((1 + len(texts)) / (1 + counts[i])) for i in range(len(groups))]
    return np.array([sum(weights[i] for i in hits) for hits in shared]) / (sum(weights) or 1)


def search(query, index, embed, limit=10, state=None, word_weight=WORD_WEIGHT):
    text, named = split_state(query)
    state = state or named
    scores = index.vectors @ embed([text])[0] + word_weight * word_scores(text, index.texts)
    matches, seen = [], set()
    for position in np.argsort(-scores):
        owner = int(index.owner[position])
        if owner in seen or (state and index.rows[owner]["state"] != state):
            continue
        seen.add(owner)
        matches.append(Match(index.rows[owner], float(scores[position]), index.texts[position]))
        if len(matches) == limit:
            break
    return matches


def main(argv=None):
    parser = argparse.ArgumentParser(description="Find similar outbreaks by meaning.")
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)
    for number, match in enumerate(search(args.query, Index.load(), Embedder(), args.limit), start=1):
        row = match.row
        print(f"{number}. {row['disease']} in {row['district']}, {row['state']}, started {row['start_date']}"
              f" ({row['cases']} cases, {row['deaths']} deaths)")
        print(f"   {match.sentence}")
        print(f"   {row['outbreak_id']}, score {match.score:.2f}, page {row['source_page']} of {row['source_url']}")
