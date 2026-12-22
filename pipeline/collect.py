"""Find new weekly outbreak reports on the IDSP site and download them.

Run from the repository root:

    python -m pipeline.collect --list          # show new reports, download nothing
    python -m pipeline.collect --limit 5       # download the 5 newest new reports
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
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

SITE = "https://idsp.mohfw.gov.in"
LISTING_URL = f"{SITE}/index4.php?lang=1&level=0&linkid=406&lid=3689"
USER_AGENT = "WeeklyReportCollector/0.1"
DELAY_SECONDS = 5
TIMEOUT_SECONDS = 60
MAX_PDF_BYTES = 50 * 1000 * 1000

DATA = Path(__file__).resolve().parent.parent / "data"
INDEX_PATH = DATA / "report_index.csv"
RAW_DIR = DATA / "raw"

YEAR = re.compile(r"\b(20[0-3]\d)\b")
WEEK = re.compile(r"\b(\d{1,2})\s*(?:st|nd|rd|th)\b", re.IGNORECASE)


class CollectError(Exception):
    """The site's answer cannot be used safely."""


@dataclass(frozen=True)
class Report:
    year: int
    week: int
    url: str

    @property
    def filename(self):
        return f"{self.year}-W{self.week:02d}-{Path(urlsplit(self.url).path).name}"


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


def parse_listing(html):
    """Return (reports, unreadable links), newest report first.

    Each year is a table row and each week in it is a link such as "13th".
    """
    reports = {}
    unreadable = []
    for link in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        url = urljoin(LISTING_URL, link["href"].strip())
        if not urlsplit(url).path.lower().endswith(".pdf"):
            continue
        row = link.find_parent("tr")
        week = WEEK.search(link.get_text(" ", strip=True))
        if row is None or week is None:
            continue
        year = YEAR.search(row.get_text(" ", strip=True))
        if year is None or not 1 <= int(week[1]) <= 53 or not is_site_url(url):
            unreadable.append(url)
            continue
        reports.setdefault(url, Report(int(year[1]), int(week[1]), url))
    ordered = sorted(reports.values(), key=lambda r: (r.year, r.week), reverse=True)
    return ordered, unreadable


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


def download(client, report, raw_dir=RAW_DIR):
    content = client.get(report.url).content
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


def find_new(client, index):
    reports, unreadable = parse_listing(client.get(LISTING_URL).text)
    if not reports:
        raise CollectError("No reports found. The listing page may have changed.")
    done = {row.url for row in index}
    return [report for report in reports if report.url not in done], unreadable


def collect(client, limit=None, year=None, index_path=INDEX_PATH, raw_dir=RAW_DIR):
    """Download new reports, saving the index after each one. Returns failures."""
    index = read_index(index_path)
    new, unreadable = find_new(client, index)
    failures = [f"Could not read year or week for {url}" for url in unreadable]
    for report in [r for r in new if year in (None, r.year)][:limit]:
        try:
            row = download(client, report, raw_dir)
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
    args = parser.parse_args(argv)
    client = PoliteClient()
    try:
        if args.list:
            new, unreadable = find_new(client, read_index())
            for report in new:
                if args.year in (None, report.year):
                    print(report.year, report.week, report.url)
            failures = [f"Could not read year or week for {url}" for url in unreadable]
        else:
            failures = collect(client, args.limit, args.year)
    except (CollectError, requests.RequestException) as error:
        failures = [str(error)]
    for failure in failures:
        print(failure, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
