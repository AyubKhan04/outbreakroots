"""The numbers shown on the website, all worked out from the files in data/."""

import re
from collections import Counter, defaultdict

FAMILIES = ("Food and water", "Mosquitoes", "Person to person", "Everything else")
FAMILY_WORDS = (  # The first match decides, so mixed names go to the first one that fits.
    ("Food and water", r"diarrh|food poison|cholera|hepatitis (?:a|e)\b|acute hepatitis|typhoid|gastr|jaundice|"
                       r"shigell|dysentery|mushroom"),
    ("Mosquitoes", r"dengue|malaria|chikungunya|japanese|zika|west nile"),
    ("Person to person", r"measles|mumps|chickenpox|fever with rash|rubella|diphtheria|pertussis|influenza|"
                         r"hand foot|hmpv|meningitis$"),
)
EVENTS = (  # A comment joins the first one it matches.
    ("Funeral", r"funeral|death ceremony|last rites|shradh|terahvi|obsequial"),
    ("Jail", r"\bjail|prison"),
    ("Wedding", r"wedding|marriage"),
    ("Religious event", r"\btemple|\bprasa[dh]|religious|pilgrim|\bpooja\b|\bpuja\b|mosque|\bchurch\b|festival|bhandara|\byatra\b|madrasa"),
    ("Hostel", r"hostel|residential school"),
    ("College", r"\b(?:a|an|the|nursing|engineering|polytechnic) (?:\w+ )?(?:college|university)\b(?! hospital)"),
    ("School", r"\bschool|vidyalaya|anganwadi|mid[- ]?day meal"),
    ("Feast or function", r"feast|\bfunction\b|ceremony|\bparty|birthday|social gathering"),
)
MONTHS = "January February March April May June July August September October November December".split()
YEAR = "2024"  # The only year with nearly every weekly report.


def family_of(disease):
    return next((name for name, words in FAMILY_WORDS if re.search(words, disease, re.IGNORECASE)), FAMILIES[-1])


def event_of(comment):
    return next((name for name, words in EVENTS if re.search(words, comment, re.IGNORECASE)), None)


def number(text):
    return int(text) if text else 0


def build(rows, facts, reports):
    """Return everything the page needs. rows and facts must be in the same order."""
    states = [name for name, _ in Counter(row["state"] for row in rows).most_common()]
    names = [name for name, _ in EVENTS]
    dots, events, by_state = [], defaultdict(list), defaultdict(list)
    season = defaultdict(lambda: [0] * 12)
    for row in rows:
        year, month = row["start_date"][:4], number(row["start_date"][5:7])
        event = event_of(row["comment"])
        in_year = year == YEAR
        dots.append([month - 1 if in_year else -1, states.index(row["state"]),
                     FAMILIES.index(family_of(row["disease"])), names.index(event) if event else -1])
        by_state[row["state"]].append(row)
        if event:
            events[event].append(row)
        if in_year:
            season[row["disease"]][month - 1] += 1
    months = [sum(1 for dot in dots if dot[0] == month) for month in range(12)]
    top = Counter({name: sum(counts) for name, counts in season.items()}).most_common(10)
    germ = sum(bool(fact["pathogens"]) for fact in facts)
    sampled = sum(fact["patient_samples"] == "True" and not fact["pathogens"] for fact in facts)
    return {
        "dots": dots,
        "families": FAMILIES,
        "year": YEAR,
        "months": months,
        "states": [summary(name, by_state[name]) for name in states],
        "events": [summary(name, events[name]) for name in names],
        "season": [{"disease": name, "months": season[name]} for name, _ in top],
        "proof": {"germ": germ, "sampled": sampled, "none": len(rows) - germ - sampled},
        "totals": {
            "outbreaks": len(rows),
            "cases": sum(number(row["cases"]) for row in rows),
            "deaths": sum(number(row["deaths"]) for row in rows),
            "districts": len({(row["state"], row["district"]) for row in rows}),
            "reports": len({(r["report_year"], r["report_week"]) for r in rows}),
            "named_event": sum(len(found) for found in events.values()),
        },
        "coverage": coverage(rows),
        "collected": len(reports),
    }


def summary(name, rows):
    diseases = Counter(row["disease"] for row in rows)
    disease, count = diseases.most_common(1)[0] if rows else ("", 0)
    return {"name": name, "outbreaks": len(rows), "cases": sum(number(row["cases"]) for row in rows),
            "deaths": sum(number(row["deaths"]) for row in rows), "disease": disease, "disease_count": count}


def coverage(rows):
    weeks = defaultdict(set)
    for row in rows:
        weeks[row["report_year"]].add(int(row["report_week"]))
    return [{"year": year, "weeks": sorted(found)} for year, found in sorted(weeks.items())]


def result(match):
    """One search result, with only what the page shows."""
    row = match.row
    return {name: row[name] for name in ("outbreak_id", "disease", "state", "district", "start_date", "cases",
                                         "deaths", "source_url", "source_page")} | {"sentence": match.sentence}
