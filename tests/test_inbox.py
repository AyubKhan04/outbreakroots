from types import SimpleNamespace

import pytest

from pipeline import inbox
from pipeline.collect import LISTING_URL, read_index

IDS = "KL/THI/2024/1\n6/812 KL/IDK/2024/16/813"
DATES = "(15th April 2024 to 21sth April 2024)"


@pytest.mark.parametrize("text, week", [
    (f"16th week {DATES} {IDS}", (2024, 16)),
    (f"17th week {DATES} {IDS}", (2024, 16)),
    (f"16th week (15th April 2023 to 28th April 2024) {IDS}", (2024, 16)),
    (f"17th week {DATES}", None),
    (IDS, None),
    ("Monthly newsletter", None),
])
def test_two_signs_must_agree(text, week):
    assert inbox.week_covered(text) == week


def test_uploaded_files_are_added_and_removed(tmp_path):
    folder = tmp_path / "inbox"
    folder.mkdir()
    (folder / "README.md").write_text("keep")
    (folder / "2025-W14.pdf").write_bytes(b"%PDF-1.7 week 14")
    (folder / "broken.PDF").write_bytes(b"not a pdf")
    problems = inbox.take_in(folder, tmp_path / "index.csv", tmp_path / "raw")
    assert len(problems) == 1 and problems[0].startswith("broken.PDF")
    [row] = read_index(tmp_path / "index.csv")
    assert (row.year, row.week, row.url) == (2025, 14, LISTING_URL)
    assert sorted(p.name for p in folder.iterdir()) == ["README.md", "broken.PDF"]
    assert (tmp_path / "raw" / "2025-W14.pdf").exists()


def test_a_week_can_be_named_by_the_file(tmp_path):
    assert inbox.read_week(SimpleNamespace(stem="2023-W51")) == (2023, 51)
