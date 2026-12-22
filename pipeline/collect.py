"""Find new weekly outbreak reports on the IDSP site and download them.

Run from the repository root:

    python -m pipeline.collect --list          # show new reports, download nothing
    python -m pipeline.collect --limit 5       # download the 5 newest new reports

The site links some reports (all of 2024 and early 2025) to Google Drive. Those
are not downloaded automatically. Save the file in a browser, then add it:

    python -m pipeline.collect --add report.pdf --year 2025 --week 10 --url LINK
"""

import argparse
import csv
import hashlib
import re
import sys
import time
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

SITE = "https://idsp.mohfw.gov.in"
LISTING_URL = f"{SITE}/index4.php?lang=1&level=0&linkid=406&lid=3689"
# Older links on the listing page use these addresses for the same files.
SITE_ALIASES = {"idsp.mohfw.gov.in", "www.idsp.mohfw.gov.in", "idsp.nic.in", "164.100.54.41"}
DRIVE_HOST = "drive.google.com"
USER_AGENT = "WeeklyReportCollector/0.1"
DELAY_SECONDS = 5
TIMEOUT_SECONDS = 60
MAX_PDF_BYTES = 50 * 1000 * 1000

DATA = Path(__file__).resolve().parent.parent / "data"
INDEX_PATH = DATA / "report_index.csv"
RAW_DIR = DATA / "raw"

YEAR = re.compile(r"(20[0-3]\d)")
WEEK = re.compile(r"(\d{1,2})\s*(?:st|nd|rd|th)", re.IGNORECASE)


class CollectError(Exception):
    """The site's answer cannot be used safely."""


@dataclass(frozen=True)
class Report:
    year: int
    week: int
    url: str

    @property
    def filename(self):
        return f"{self.year}-W{self.week:02d}.pdf"

    @property
    def on_drive(self):
        return urlsplit(self.url).hostname == DRIVE_HOST


@dataclass(frozen=True)
class IndexRow:
    year: int
    week: int
    url: str
    filename: str
    sha256: str
    size_bytes: int
    downloaded_at: str


def is_site_url(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.hostname == urlsplit(SITE).hostname


def report_url(href):
    """Return the address to use for a week's link, or None if it is not a report."""
    parts = urlsplit(urljoin(LISTING_URL, href.strip()))
    if parts.hostname in SITE_ALIASES and parts.path.lower().endswith(".pdf"):
        return urlunsplit(("https", urlsplit(SITE).hostname, parts.path, "", ""))
    if parts.hostname == DRIVE_HOST and parts.path.startswith("/file/d/"):
        return urlunsplit(("https", DRIVE_HOST, parts.path, "", ""))
    return None


def parse_listing(html):
    """Return (reports, unreadable week links), newest report first.

    The page has one table row per year: the year in the first cell, then a
    link for each week, such as "13th".
    """
    reports = {}
    unreadable = []
    for row in BeautifulSoup(html, "html.parser").find_all("tr"):
        cells = row.find_all("td", recursive=False)
        year = YEAR.fullmatch(cells[0].get_text(strip=True)) if cells else None
        if year is None:
            continue
        for link in row.find_all("a", href=True):
            text = link.get_text(" ", strip=True)
            week = WEEK.fullmatch(text)
            url = report_url(link["href"])
            key = (int(year[1]), int(week[1])) if week else None
            if key is None or url is None or not 1 <= key[1] <= 53 or key in reports:
                unreadable.append(f"{year[1]} {text!r}: {link['href']}")
                continue
            reports[key] = Report(*key, url)
    return [reports[key] for key in sorted(reports, reverse=True)], unreadable


class PoliteClient:
    """Fetches from the IDSP site one request at a time, obeying robots.txt."""

    def __init__(self, session=None, delay=DELAY_SECONDS, sleep=time.sleep):
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.delay = delay
        self.sleep = sleep
        self.started = False
        self.robots = None

    def _request(self, url):
        if self.started:
            self.sleep(self.delay)
        self.started = True
        response = self.session.get(url, timeout=TIMEOUT_SECONDS, allow_redirects=False)
        if response.is_redirect:
            raise CollectError(f"{url} redirects to {response.headers.get('Location')}")
        return response

    def _load_robots(self):
        response = self._request(f"{SITE}/robots.txt")
        robots = RobotFileParser()
        if response.status_code in (404, 410):
            robots.parse([])
        else:
            response.raise_for_status()
            robots.parse(response.text.splitlines())
        self.delay = max(self.delay, robots.crawl_delay(USER_AGENT) or 0)
        self.robots = robots

    def get(self, url):
        if not is_site_url(url):
            raise CollectError(f"{url} is not on {SITE}")
        if self.robots is None:
            self._load_robots()
        if not self.robots.can_fetch(USER_AGENT, url):
            raise CollectError(f"robots.txt does not allow {url}")
        response = self._request(url)
        response.raise_for_status()
        return response


def read_index(path=INDEX_PATH):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return [
            IndexRow(**{**row, "year": int(row["year"]), "week": int(row["week"]),
                        "size_bytes": int(row["size_bytes"])})
            for row in csv.DictReader(file)
        ]


def write_index(rows, path=INDEX_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, [f.name for f in fields(IndexRow)], lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(r) for r in sorted(rows, key=lambda r: (r.year, r.week, r.url)))
    temporary.replace(path)


def save(content, report, raw_dir=RAW_DIR):
    if not content.startswith(b"%PDF-"):
        raise CollectError(f"{report.url} is not a PDF")
    if len(content) > MAX_PDF_BYTES:
        raise CollectError(f"{report.url} is {len(content)} bytes, over the limit")
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / report.filename).write_bytes(content)
    return IndexRow(
        year=report.year,
        week=report.week,
        url=report.url,
        filename=report.filename,
        sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        downloaded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def add_file(path, report, index_path=INDEX_PATH, raw_dir=RAW_DIR):
    """Add a report that was saved by hand, replacing any earlier entry for its week."""
    row = save(Path(path).read_bytes(), report, raw_dir)
    others = [r for r in read_index(index_path) if (r.year, r.week) != (row.year, row.week)]
    write_index([*others, row], index_path)
    return row


def find_new(client, index):
    reports, unreadable = parse_listing(client.get(LISTING_URL).text)
    if not reports:
        raise CollectError("No reports found. The listing page may have changed.")
    done = {(row.year, row.week) for row in index}
    new = [report for report in reports if (report.year, report.week) not in done]
    return new, [f"Could not read a link: {item}" for item in unreadable]


def collect(client, limit=None, year=None, index_path=INDEX_PATH, raw_dir=RAW_DIR):
    """Download new reports, saving the index after each one. Returns failures."""
    index = read_index(index_path)
    new, failures = find_new(client, index)
    new = [report for report in new if year in (None, report.year)]
    by_hand = [report for report in new if report.on_drive]
    if by_hand:
        print(f"{len(by_hand)} reports are on Google Drive and must be added by hand.")
    for report in [report for report in new if not report.on_drive][:limit]:
        try:
            row = save(client.get(report.url).content, report, raw_dir)
        except (CollectError, requests.RequestException) as error:
            failures.append(f"{report.year} week {report.week}: {error}")
            continue
        index.append(row)
        write_index(index, index_path)
        print(f"Saved {row.filename}")
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect weekly IDSP outbreak reports.")
    parser.add_argument("--list", action="store_true", help="show new reports without downloading")
    parser.add_argument("--limit", type=int, help="download at most this many reports")
    parser.add_argument("--year", type=int, help="only reports from this year")
    parser.add_argument("--add", metavar="FILE", help="add a PDF saved by hand (needs --year, --week, --url)")
    parser.add_argument("--week", type=int, choices=range(1, 54), metavar="1-53")
    parser.add_argument("--url", help="where the added PDF came from")
    args = parser.parse_args(argv)
    if args.add and None in (args.year, args.week, args.url):
        parser.error("--add needs --year, --week and --url")
    client = PoliteClient()
    try:
        if args.add:
            print(f"Added {add_file(args.add, Report(args.year, args.week, args.url)).filename}")
            failures = []
        elif args.list:
            new, failures = find_new(client, read_index())
            for report in new:
                if args.year in (None, report.year):
                    print(report.year, report.week, report.url)
        else:
            failures = collect(client, args.limit, args.year)
    except (CollectError, requests.RequestException) as error:
        failures = [str(error)]
    for failure in failures:
        print(failure, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
