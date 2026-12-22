"""Take in the report PDFs that someone put in the inbox folder.

    python -m pipeline.inbox

IDSP's site refuses GitHub's servers, so a person saves the weekly PDF in a browser
and uploads it to inbox/ on GitHub. The year and week are read from the report
itself, so the file can usually have any name. Each PDF is removed from the inbox once
it is added, because the repository links to reports and does not store them.
"""

import contextlib
import re
import sys
from collections import Counter
from datetime import datetime

import pdfplumber

from pipeline.collect import DATA, INDEX_PATH, LISTING_URL, RAW_DIR, CollectError, Report, add_file, read_index

INBOX = DATA.parent / "inbox"
# Reports misprint each of these now and then, so two of the three have to agree.
ID_WEEK = re.compile(r"[A-Z]{2}/[A-Z]{3}/(20\d\d)/(\d\d)/")  # As in KL/THI/2024/16/812.
LAST_DAY = re.compile(r"\bto\s+(\d{1,2})[a-z]*\s+([A-Za-z]{3})[a-z]*,?\s*(20\d\d)\s*\)")
NAMED_WEEK = re.compile(r"\b(\d{1,2})\s*(?:st|nd|rd|th)\s+week\b", re.IGNORECASE)
PAGES = 6


def week_covered(text):
    """Return the (year, week) that at least two of the report's own signs agree on, or None."""
    signs = []
    ids = Counter(ID_WEEK.findall(re.sub(r"\s", "", text)))
    if ids:
        signs.append(tuple(int(part) for part in ids.most_common(1)[0][0]))
    for day, month, year in LAST_DAY.findall(text)[:1]:
        with contextlib.suppress(ValueError):
            signs.append(tuple(datetime.strptime(f"{day} {month} {year}", "%d %b %Y").isocalendar()[:2]))
    named = NAMED_WEEK.search(text)
    signs += {(year, int(named[1])) for year, _ in signs} if named else ()
    best = Counter(signs).most_common(1)
    return best[0][0] if best and best[0][1] >= 2 else None


def read_week(path):
    if named := re.fullmatch(r"(20\d\d)-W(\d\d)", path.stem):  # The person has said which week it is.
        return int(named[1]), int(named[2])
    with pdfplumber.open(path) as pdf:
        return week_covered(" ".join(page.extract_text() or "" for page in pdf.pages[:PAGES]))


def take_in(folder=INBOX, index_path=INDEX_PATH, raw_dir=RAW_DIR):
    """Add every PDF in the folder. Return the problems."""
    problems = []
    for path in sorted(p for p in folder.glob("*") if p.suffix.lower() == ".pdf"):
        try:
            week = read_week(path)
            if not week:
                raise CollectError("cannot tell which week it covers. Name the file like 2025-W14.pdf and upload it again")
            known = {(row.year, row.week): row.url for row in read_index(index_path)}
            add_file(path, Report(*week, known.get(tuple(week), LISTING_URL)), index_path, raw_dir)
        except Exception as error:  # A damaged PDF must not hide the others.
            problems.append(f"{path.name}: {error}")
            continue
        path.unlink()
        print(f"Added week {week[1]} of {week[0]}")
    return problems


def main():
    problems = take_in()
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
