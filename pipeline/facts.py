"""Read the plainly worded facts out of each comment with fixed rules.

    python -m pipeline.facts

Samples, health camps, chlorination, ages and the germ found are written in
nearly the same words every time, so rules read them faster and more reliably
than a language model. An empty value means that the comment does not say.
"""

import csv
import re
import sys

from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH, read_rows

FACTS_PATH = DATA / "facts.csv"
FIELDS = ("outbreak_id", "report_year", "report_week", "patient_samples", "water_samples", "food_samples",
          "health_camp", "chlorination", "age_from", "age_to", "pathogens")

SAMPLE = r"(?:samples?|swabs?|specimens?)\b"
PATIENT_SAMPLES = re.compile(
    rf"\b(?:blood|stool|serum|sera|urine|throat|nasal|nasopharyngeal|rectal|csf|sputum|vomitus|skin|clinical|human)s?\b"
    rf"[^.]{{0,40}}?\b{SAMPLE}|\brectal swabs?\b", re.IGNORECASE)
WATER_SAMPLES = re.compile(rf"\bwater\b[^.]{{0,30}}?\b{SAMPLE}|\b{SAMPLE} of [^.]{{0,20}}\bwater\b", re.IGNORECASE)
FOOD_SAMPLES = re.compile(rf"\bfood\b[^.]{{0,20}}?\b{SAMPLE}|\b{SAMPLE} of [^.]{{0,20}}\bfood\b", re.IGNORECASE)
HEALTH_CAMP = re.compile(r"\b(?:health|medical)(?: check[- ]?up)? camps?\b", re.IGNORECASE)
CHLORINATION = re.compile(r"(?<!un)chlorin|bleaching powder|halogen tablet", re.IGNORECASE)

RANGE = r"(\d{1,3})\s*(?:years?|yrs?)?\s*(?:-|–|to|and)\s*(\d{1,3})\s*(?:years?|yrs?)"
AGES = re.compile(rf"\bage(?:d|s)?\b[^.;\d]{{0,60}}{RANGE}|\b{RANGE} (?:of )?age\b", re.IGNORECASE)

# What the comment calls it, and the name to record.
PATHOGENS = (
    (r"vibrio|choler", "Vibrio cholerae"),
    (r"salmonella|\bs\. ?typhi|typhoid|widal", "Salmonella"),
    (r"shigella", "Shigella"),
    (r"e\. ?coli|escherichia", "Escherichia coli"),
    (r"hepatitis[- ]?a\b|\bhav\b", "Hepatitis A virus"),
    (r"hepatitis[- ]?e\b|\bhev\b", "Hepatitis E virus"),
    (r"measles", "Measles virus"),
    (r"rubella", "Rubella virus"),
    (r"mumps", "Mumps virus"),
    (r"varicella|\bvzv\b|chicken ?pox", "Varicella zoster virus"),
    (r"dengue|\bns1\b", "Dengue virus"),
    (r"chikungunya", "Chikungunya virus"),
    (r"zika", "Zika virus"),
    (r"\bje\b|japanese encephalitis", "Japanese encephalitis virus"),
    (r"nipah", "Nipah virus"),
    (r"kyasanur|\bkfd", "Kyasanur Forest disease virus"),
    (r"influenza|h1n1|h3n2", "Influenza virus"),
    (r"noro ?virus", "Norovirus"),
    (r"rota ?virus", "Rotavirus"),
    (r"leptospir", "Leptospira"),
    (r"scrub typhus|orientia", "Orientia tsutsugamushi"),
    (r"malaria|plasmodium|\bp\. ?(?:vivax|falciparum)", "Plasmodium"),
    (r"diphtheria", "Corynebacterium diphtheriae"),
    (r"pertussis", "Bordetella pertussis"),
    (r"anthrax|anthracis", "Bacillus anthracis"),
    (r"bacillus cereus", "Bacillus cereus"),
    (r"west nile|\bwnf\b", "West Nile virus"),
    (r"mpox|monkey ?pox", "Mpox virus"),
    (r"adeno ?virus", "Adenovirus"),
    (r"sapo ?virus", "Sapovirus"),
    (r"metapneumovirus|hmpv", "Human metapneumovirus"),
    (r"cchf|crimean", "Crimean-Congo haemorrhagic fever virus"),
    (r"leishmania", "Leishmania"),
    (r"staphylococc", "Staphylococcus"),
    (r"klebsiella", "Klebsiella"),
)
# The germ follows "positive", or comes just before "positive", "isolated" or "detected".
AFTER = re.compile(
    r"\bpositive\b((?: for| of)? (?:(?!negative|positive|\bwater\b|\bfood\b)[^.;]|(?<=\b\w)\.){3,90})", re.IGNORECASE)
BEFORE = re.compile(
    r"((?:[^,.;&]|(?<=\b\w)\.){3,40}?) (?:positive(?! for| of)|(?:was|were) (?:isolated|detected))\b", re.IGNORECASE)
NOT_PATIENTS = re.compile(r"\b(?:water|food)\b", re.IGNORECASE)
PATIENT_TEST = re.compile(r"\bigm\b|\bns1|elisa|widal", re.IGNORECASE)
PATIENTS = re.compile(r"\b(?:blood|stool|serum|sera|urine|throat|rectal|csf|patients?|cases?)s?\b", re.IGNORECASE)


def pathogens(comment):
    """Return the germs found in samples from patients. Water and food results do not count."""
    found = set()
    for match in (*AFTER.finditer(comment), *BEFORE.finditer(comment)):
        text = match[1]
        if re.search(r"\b(?:no|not|none|negative)\b", text, re.IGNORECASE):
            continue
        # The last kind of sample named before the result is the one it belongs to.
        earlier = comment[:match.end() if match.re is BEFORE else match.start()]
        last = [max((m.start() for m in kind.finditer(earlier)), default=-1) for kind in (NOT_PATIENTS, PATIENTS)]
        if last[0] > last[1] and not PATIENT_TEST.search(text):
            continue
        found.update(name for words, name in PATHOGENS if re.search(words, text, re.IGNORECASE))
    return sorted(found)


def ages(comment):
    match = AGES.search(comment)
    if not match:
        return "", ""
    low, high = (int(number) for number in match.groups() if number)
    return (low, high) if low < high <= 110 else ("", "")


def read_facts(comment):
    low, high = ages(comment)
    germs = pathogens(comment)
    return {
        "patient_samples": bool(germs or PATIENT_SAMPLES.search(comment)),
        "water_samples": bool(WATER_SAMPLES.search(comment)),
        "food_samples": bool(FOOD_SAMPLES.search(comment)),
        "health_camp": bool(HEALTH_CAMP.search(comment)),
        "chlorination": bool(CHLORINATION.search(comment)),
        "age_from": low,
        "age_to": high,
        "pathogens": "; ".join(germs),
    }


def main():
    rows = [{**row, **read_facts(row["comment"])} for row in read_rows(OUTBREAKS_PATH) if row["follow_up"] == "False"]
    with FACTS_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote facts for {len(rows)} outbreaks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
