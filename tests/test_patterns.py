import pytest

from pipeline.extract import read_rows
from search import index, patterns
from tests.test_search import fake_embed, row


@pytest.mark.parametrize("sentence, words", [
    ("The outbreak might be caused by consumption of wild mushrooms.", "wild mushrooms"),
    ("Pipeline leakages found, which were repaired.", "pipeline leakages"),
    ("The outbreak might be caused by consumption of contaminated food.", ""),
    ("Cases ate pork at a wedding.", ""),
    ("He died after eating wild mushrooms.", ""),
    ("Four stool samples were negative.", ""),
])
def test_cause_words(sentence, words):
    assert patterns.cause_words(sentence) == words


def candidates(tmp_path, rows):
    index.build(rows, tmp_path, fake_embed)
    return patterns.find(index.Index.load(rows, tmp_path), fake_embed)


def outbreaks(places):
    causes = ("Illness was caused by eating pork.", "People consumed water from a hand pump.")
    return [row(f"{n}{c}", cause, district=place, report_week=str(n + 1))
            for c, cause in enumerate(causes) for n, place in enumerate(places)]


def test_a_cause_seen_in_several_districts_is_listed(tmp_path):
    found = candidates(tmp_path, outbreaks("ABCDE"))
    assert {c["pattern"] for c in found} == {"pork", "hand pump"}
    assert all((c["outbreaks"], c["districts"], c["first_week"], c["last_week"]) == (5, 5, "2024-W01", "2024-W05") for c in found)


def test_a_local_cause_is_not_listed(tmp_path):
    assert candidates(tmp_path, outbreaks("AABBA")) == []


def test_nothing_to_group(tmp_path):
    assert candidates(tmp_path, [row(1, "Fever at a jail.", report_week="1")]) == []


def test_saved_candidates_point_to_known_outbreaks():
    known = {r["outbreak_id"] for r in index.outbreaks_to_index()}
    for candidate in read_rows(patterns.PATTERNS_PATH):
        ids = candidate["outbreak_ids"].split()
        assert len(ids) == int(candidate["outbreaks"]) and set(ids) <= known
