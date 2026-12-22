import csv

import numpy as np
import pytest

from search import duplicates, index, similar
from search.model import DIMENSIONS


def fake_embed(texts):
    """Give each text a vector from its letters, so equal texts get equal vectors."""
    vectors = np.zeros((len(texts), DIMENSIONS), dtype=np.float32)
    for i, text in enumerate(texts):
        for letter in text.lower():
            vectors[i, ord(letter) % DIMENSIONS] += 1
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def row(number, comment, **changes):
    return {
        "outbreak_id": f"ID{number}", "report_year": "2024", "state": "Goa", "district": "North Goa",
        "disease": "Cholera", "start_date": "2024-05-01", "cases": "5", "comment": comment,
        "follow_up": "False", **changes,
    }


def make_index(rows, folder):
    index.build(rows, folder, fake_embed)
    return index.Index.load(rows, folder)


def test_routine_sentences_are_left_out():
    comment = "Cases ate at a wedding. District RRT investigated the outbreak. Cases treated symptomatically."
    assert index.sentences(comment) == ["Cases ate at a wedding."]
    assert index.sentences("Cases treated symptomatically.") == ["Cases treated symptomatically."]


def test_build_embeds_only_new_sentences_and_keeps_old_years(tmp_path):
    rows = [row(1, "Fever at a jail."), row(2, "Food at a mela.", report_year="2025")]
    assert index.build(rows, tmp_path, fake_embed) == 2
    before = (tmp_path / "2024.npz").read_bytes()
    rows.append(row(3, "Water from a pond. Fever at a jail.", report_year="2025"))
    assert index.build(rows, tmp_path, fake_embed) == 1
    assert (tmp_path / "2024.npz").read_bytes() == before
    assert len(index.Index.load(rows, tmp_path).texts) == 4


def test_out_of_date_index_is_an_error(tmp_path):
    index.build([row(1, "Fever at a jail.")], tmp_path, fake_embed)
    with pytest.raises(RuntimeError, match="out of date"):
        index.Index.load([row(1, "Something new.")], tmp_path)


def test_search_limits_to_the_named_state(tmp_path):
    rows = [row(1, "Food at a marriage."), row(2, "Food at a marriage.", state="Tamil Nadu"), row(3, "Dog bite.")]
    found = make_index(rows, tmp_path)
    assert [m.row["outbreak_id"] for m in similar.search("food at a wedding in Tamil Nadu", found, fake_embed)] == ["ID2"]
    assert similar.search("food at a wedding", found, fake_embed)[0].row["outbreak_id"] in {"ID1", "ID2"}


@pytest.mark.parametrize("query, expected", [
    ("illness after wedding food in Tamil Nadu", ("illness after wedding food", "Tamil Nadu")),
    ("Goa food poisoning", ("food poisoning", "Goa")),
    ("dog bite", ("dog bite", None)),
])
def test_split_state(query, expected):
    assert similar.split_state(query) == expected


def test_rare_and_synonym_words_score_higher():
    scores = similar.word_scores("food in a prison", ["Food was eaten", "Jail inmates ate food", "Food again", "Fever"])
    assert scores[1] == 1
    assert scores[1] > scores[0] == scores[2] > scores[3] == 0


def test_duplicates_need_the_same_place_and_close_dates(tmp_path):
    here = "Cases were reported from Village Kirari, Sub-District Akaltara. Loose motion after a meal."
    rows = [
        row(1, here),
        row(2, here, start_date="2024-05-08"),
        row(3, here, start_date="2024-07-01"),
        row(4, here, disease="Mumps"),
        row(5, here.replace("Kirari", "Belkera")),
    ]
    pairs = duplicates.find(make_index(rows, tmp_path))
    assert [(p["first_id"], p["second_id"], p["days_apart"]) for p in pairs] == [("ID1", "ID2", 7)]


def test_saved_index_and_duplicates_match_the_dataset():
    found = index.Index.load()
    assert set(found.owner.tolist()) == set(range(len(found.rows)))
    with duplicates.DUPLICATES_PATH.open(encoding="utf-8") as file:
        assert list(csv.DictReader(file)) == [{k: str(v) for k, v in p.items()} for p in duplicates.find(found)]
