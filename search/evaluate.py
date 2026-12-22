"""Measure the search with everyday descriptions that avoid the reports' own wording.

    python -m search.evaluate

A result counts as right if its comment contains one of the listed words. This is
a rough check: it can miss a right answer that is worded differently.
The synonyms in search/similar.py were chosen after seeing these searches, so the
second column is likely to look better here than on new searches.
"""

import re

from search.index import Index
from search.model import Embedder
from search.similar import WORD_WEIGHT, search

QUERIES = (
    ("food poisoning after a temple feast", r"temple|prasad|religious|puja|pooja|bhandara|festival"),
    ("illness after wedding food", r"wedding|marriage"),
    ("people sick after eating at a funeral", r"funeral|death ceremony|shradh|last rites"),
    ("children ill after school lunch", r"mid[- ]?day|\bMDM\b|school"),
    ("outbreak in a prison", r"\bjail|prison|inmate"),
    ("contaminated well water", r"\bwells?\b"),
    ("broken water pipe mixed with sewage", r"pipe|leak|sewage|sewer"),
    ("students in a hostel fell sick", r"hostel|residential"),
    ("poisonous mushrooms eaten", r"mushroom"),
    ("dog bite", r"\bdog"),
    ("migrant labourers at a building site", r"\blabou?r(?:er|ers| camp)?\b|construction|migrant"),
    ("birthday party food", r"birthday|\bparty"),
    ("people bathing in a pond", r"\bpond"),
    ("rat fever from paddy fields", r"paddy|\bfarm|\bfields?\b|\brats?\b|rodent"),
)
TOP = 10


def main():
    index, embed = Index.load(), Embedder()
    totals = [0, 0]
    print("| Search | Meaning only | Meaning and words | Matching outbreaks |\n|---|---|---|---|")
    for query, words in QUERIES:
        pattern = re.compile(words, re.IGNORECASE)
        right = [
            sum(bool(pattern.search(m.row["comment"])) for m in search(query, index, embed, TOP, word_weight=weight))
            for weight in (0, WORD_WEIGHT)
        ]
        totals = [total + count for total, count in zip(totals, right)]
        exist = sum(bool(pattern.search(row["comment"])) for row in index.rows)
        print(f"| {query} | {right[0]} | {right[1]} | {exist} |")
    possible = TOP * len(QUERIES)
    print(f"\nRight in the top {TOP}: {totals[0]} of {possible} by meaning only, {totals[1]} of {possible} with words")


if __name__ == "__main__":
    main()
