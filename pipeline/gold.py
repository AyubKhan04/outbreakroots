"""Choose the 200 test comments, and make a sheet for a person to check some of them.

    python -m pipeline.gold --make sheet.xlsx      # choose 200 comments, write a blank sheet
    python -m pipeline.gold --read sheet.xlsx      # check a filled sheet, save it as CSV
    python -m pipeline.gold --check sheet.xlsx     # write a blank sheet with 30 of the comments
    python -m pipeline.gold --compare sheet.xlsx   # how often a filled sheet agrees with the CSV

Claude labelled the 200 comments in data/gold_labels.csv, following GUIDE. No
person did, which is why --check and --compare exist.

Most comments name no setting, so a plain random sample would hold very few
weddings or funerals. Comments are therefore drawn from groups found by keyword,
plus a random share of the rest. data/gold_sample.csv records each group and its
size, so that accuracy can be weighted back to the whole dataset. The sheet does
not show the group, so that it cannot influence the labels.
"""

import argparse
import csv
import random
import re
import sys
from collections import Counter

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

from pipeline.collect import DATA
from pipeline.extract import OUTBREAKS_PATH, read_rows
from pipeline.labels import LAB_CONFIRMED, SETTINGS, SOURCES

SAMPLE_PATH = DATA / "gold_sample.csv"
LABELS_PATH = DATA / "gold_labels.csv"
LABEL_FIELDS = ("outbreak_id", "setting", "source", "source_detail", "lab_confirmed", "notes")
SEED = 2026
CHECKED = 30

# Name, keywords, how many to draw. A comment joins the first group it matches.
GROUPS = (
    ("mid-day meal", r"mid[- ]?day|\bMDM\b", 8),
    ("funeral", r"funeral|death ceremony|last rites|shradh|terahvi", 8),
    ("jail", r"\bjail|prison", 5),
    ("care home", r"orphan|old age home|shelter home", 3),
    ("wedding", r"wedding|marriage", 16),
    ("religious", r"temple|prasad|religious|pilgrim|pooja|puja|mosque|church|festival|bhandara|yatra|madrasa", 20),
    ("hostel", r"hostel|residential school", 13),
    ("hotel", r"hotel|restaurant|dhaba|eatery|canteen", 8),
    ("workplace", r"\bfactory|\blabou?rers?\b|labou?r camp|brick kiln|construction site|(?:migrant|company|garden|construction|mine|plantation) workers?", 7),
    ("college", r"\b(?:a|an|the|nursing|engineering|polytechnic) (?:\w+ )?(?:college|university)\b(?! hospital)", 8),
    ("school", r"\bschool|vidyalaya|anganwadi", 14),
    ("function", r"feast|\bfunction\b|ceremony|\bparty|birthday|gathering", 20),
    ("household", r"same family|family members|household members|single family", 10),
    ("no keyword", r"", 60),
)
SAMPLE_FIELDS = ("number", "outbreak_id", "report_year", "report_week", "sample_group", "group_size")
SHEET = "Label here"
HEADINGS = ("No.", "Comment", "Setting", "Suspected source", "Source in words (optional)",
            "Lab confirmed", "Notes (optional)", "Disease", "State", "Outbreak ID")
FIRST_ROW = 4


def group_of(comment):
    return next(name for name, words, _ in GROUPS if re.search(words, comment, re.IGNORECASE))


def choose(outbreaks):
    """Return the sample as dicts, in random order. The same data gives the same sample."""
    rng = random.Random(SEED)
    members = {name: [] for name, _, _ in GROUPS}
    seen = set()
    for row in outbreaks:
        if row["follow_up"] == "True" or row["comment"] in seen:
            continue
        seen.add(row["comment"])
        members[group_of(row["comment"])].append(row)
    chosen = []
    for name, _, count in GROUPS:
        if len(members[name]) < count:
            raise ValueError(f"only {len(members[name])} comments in group {name!r}, need {count}")
        chosen += [
            {**row, "sample_group": name, "group_size": len(members[name])}
            for row in rng.sample(members[name], count)
        ]
    rng.shuffle(chosen)
    return [{**row, "number": number} for number, row in enumerate(chosen, start=1)]


GUIDE = (
    ("What to do", None),
    ("Fill the yellow columns", "Setting, Suspected source and Lab confirmed need a choice in every row. The other two are optional."),
    ("Use only the comment", "Label what the comment says, not what you think happened. If it does not say, choose Unknown or Not stated."),
    ("Stop whenever you like", "Save the file and carry on later. The counter at the top shows how many rows are complete."),
    ("Setting: where or at what event people fell ill", None),
    ("Wedding", "Any marriage event, including a pre-wedding meal."),
    ("Religious gathering", "Prasad, temple, festival, pilgrimage or any religious function."),
    ("Funeral", "Funeral or death ceremony meals."),
    ("Community feast or function", "Birthday, party, village feast, or a function whose type is not given."),
    ("Mid-day meal", "The school meal is named as the cause. Otherwise use School or anganwadi."),
    ("School or anganwadi", "Cases are linked to a school or anganwadi, for any disease."),
    ("College or university", "Cases are linked to a college. A medical college that only tested samples does not count."),
    ("Hostel", "Hostel or residential school. Choose this over School or College."),
    ("Workplace or labour camp", "Factory, construction site, brick kiln or labour camp."),
    ("Hotel or restaurant", "Hotel, restaurant, canteen, dhaba or food stall."),
    ("Jail", "Jail or prison."),
    ("Care home or shelter", "Old age home, orphanage or shelter."),
    ("Household", "Cases are in one family or home, with no event named."),
    ("Other", "A clear setting that is not in this list. Write it in Notes."),
    ("Unknown", "Only a village, ward or health centre is named."),
    ("Suspected source", None),
    ("Food", "The comment links the illness to food or a meal."),
    ("Water", "The comment blames water, a leaking pipe or a well, or says water samples were contaminated or unfit."),
    ("Food and water", "Both of the above."),
    ("Other", "Another source is named, such as a dog bite or mosquito breeding."),
    ("Not stated", "No source is given. Water samples that were only collected do not count."),
    ("Lab confirmed: did samples from patients test positive?", None),
    ("Yes", "At least one patient sample was positive. Water or food samples do not count."),
    ("No", "Patient samples were tested and none was positive."),
    ("Not stated", "No patient samples, or the result is awaited or not given."),
)
EXAMPLE = (
    "Cases were reported from Village Rampur. All the cases developed vomiting after eating food at a "
    "marriage ceremony. 3 stool samples were tested and no organism was found.",
    "Wedding", "Food", "", "No", "",
)


def write_sheet(sample, path):
    font, bold = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    heading_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    heading_fill = PatternFill("solid", fgColor="1F4E5F")
    input_fill = PatternFill("solid", fgColor="FFF9D6")
    top = Alignment(vertical="top", wrap_text=True)
    line = Border(bottom=Side(style="thin", color="D0D0D0"))

    book = Workbook()
    sheet = book.active
    sheet.title = SHEET
    last = FIRST_ROW + len(sample) - 1
    sheet["B1"] = "Label the yellow columns. The Guide tab explains every choice."
    sheet["B1"].font = Font(name="Arial", size=12, bold=True)
    sheet["B2"] = (
        f'=SUMPRODUCT((C{FIRST_ROW}:C{last}<>"")*(D{FIRST_ROW}:D{last}<>"")*(F{FIRST_ROW}:F{last}<>""))'
        f'&" of {len(sample)} rows complete"'
    )
    sheet["B2"].font = font
    for column, (name, width) in enumerate(zip(HEADINGS, (6, 85, 27, 18, 24, 15, 26, 22, 18, 24)), start=1):
        cell = sheet.cell(FIRST_ROW - 1, column, name)
        cell.font, cell.fill = heading_font, heading_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = width
    sheet.row_dimensions[FIRST_ROW - 1].height = 30
    for number, row in enumerate(sample, start=FIRST_ROW):
        values = (row["number"], row["comment"], None, None, None, None, None,
                  row["disease"], row["state"], row["outbreak_id"])
        for column, value in enumerate(values, start=1):
            cell = sheet.cell(number, column, value)
            cell.font, cell.alignment, cell.border = font, top, line
            if 3 <= column <= 7:
                cell.fill = input_fill
        if row["comment"].startswith("="):
            sheet.cell(number, 2).data_type = "s"
        sheet.row_dimensions[number].height = min(400, 14 * (len(row["comment"]) // 95 + 2))
    for column, choices in (("D", SOURCES), ("F", LAB_CONFIRMED)):
        rule = DataValidation(type="list", formula1=f'"{",".join(choices)}"', allow_blank=True)
        rule.error, rule.showErrorMessage = "Choose a value from the list.", True
        rule.add(f"{column}{FIRST_ROW}:{column}{last}")
        sheet.add_data_validation(rule)
    sheet.freeze_panes = f"C{FIRST_ROW}"
    sheet.page_setup.orientation = "landscape"

    guide = book.create_sheet("Guide")
    guide.column_dimensions["A"].width, guide.column_dimensions["B"].width = 34, 100
    for row, (name, text) in enumerate(GUIDE, start=1):
        guide.cell(row, 1, name).font = heading_font if text is None else bold
        guide.cell(row, 2, text).font = font
        for column in (1, 2):
            guide.cell(row, column).alignment = top
            if text is None:
                guide.cell(row, column).fill = heading_fill
    start = len(GUIDE) + 2
    guide.cell(start, 1, "Example").font = bold
    for offset, (name, value) in enumerate(zip(HEADINGS[1:7], EXAMPLE)):
        guide.cell(start + 1 + offset, 1, name).font = font
        cell = guide.cell(start + 1 + offset, 2, value or "(left empty)")
        cell.font, cell.alignment = font, top

    lists = book.create_sheet("Lists")  # The setting list is too long for a rule to hold.
    for row, name in enumerate(SETTINGS, start=1):
        lists.cell(row, 1, name).font = font
    lists.sheet_state = "hidden"
    rule = DataValidation(type="list", formula1=f"Lists!$A$1:$A${len(SETTINGS)}", allow_blank=True)
    rule.error, rule.showErrorMessage = "Choose a value from the list.", True
    rule.add(f"C{FIRST_ROW}:C{last}")
    sheet.add_data_validation(rule)
    book.save(path)


def read_sheet(path, sample):
    """Return (complete label rows, problems). Rows with nothing filled in are skipped."""
    expected = {row["outbreak_id"] for row in sample}
    labels, problems = [], []
    for cells in load_workbook(path, read_only=True)[SHEET].iter_rows(min_row=FIRST_ROW, values_only=True):
        number, _, setting, source, detail, lab, notes, _, _, outbreak_id = [
            str(cell).strip() if cell is not None else "" for cell in cells[:10]
        ]
        if not (setting or source or lab):
            continue
        if outbreak_id not in expected:
            problems.append(f"Row {number}: {outbreak_id!r} is not in the sample")
        elif setting not in SETTINGS or source not in SOURCES or lab not in LAB_CONFIRMED:
            problems.append(f"Row {number}: incomplete, or a choice that is not in the list")
        else:
            labels.append({"outbreak_id": outbreak_id, "setting": setting, "source": source,
                           "source_detail": detail, "lab_confirmed": lab, "notes": notes})
    return labels, problems


def saved_sample():
    """Return the comments already chosen, with their outbreak rows."""
    by_id = {(r["outbreak_id"], r["report_year"], r["report_week"]): r for r in read_rows(OUTBREAKS_PATH)}
    return [{**by_id[s["outbreak_id"], s["report_year"], s["report_week"]], **s} for s in read_rows(SAMPLE_PATH)]


def compare(checked, labels):
    """Say how often a person's labels match the saved ones, and list each difference."""
    saved = {row["outbreak_id"]: row for row in labels}
    names = ("setting", "source", "lab_confirmed")
    same = Counter(name for row in checked for name in names if row[name] == saved[row["outbreak_id"]][name])
    return [f"{name}: {same[name]} of {len(checked)} agree" for name in names] + [
        f"{row['outbreak_id']} {name}: person {row[name]!r}, Claude {saved[row['outbreak_id']][name]!r}"
        for row in checked for name in names if row[name] != saved[row["outbreak_id"]][name]
    ]


def write_csv(path, names, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, names, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Make, read or compare the labelling sheet.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--make", metavar="FILE")
    action.add_argument("--read", metavar="FILE")
    action.add_argument("--check", metavar="FILE")
    action.add_argument("--compare", metavar="FILE")
    args = parser.parse_args(argv)
    if args.make:
        if SAMPLE_PATH.exists():
            # Keep the comments already chosen, so that finished labels still match.
            sample = saved_sample()
        else:
            sample = choose(read_rows(OUTBREAKS_PATH))
            write_csv(SAMPLE_PATH, SAMPLE_FIELDS, sample)
        write_sheet(sample, args.make)
        print(f"Wrote {len(sample)} comments to {args.make}")
        return 0
    if args.check:
        # A plain random choice, so that the agreement is a fair picture of all 200.
        sample = random.Random(SEED).sample(saved_sample(), CHECKED)
        write_sheet([{**row, "number": number} for number, row in enumerate(sample, start=1)], args.check)
        print(f"Wrote {CHECKED} comments to {args.check}")
        return 0
    labels, problems = read_sheet(args.read or args.compare, read_rows(SAMPLE_PATH))
    for problem in problems:
        print(problem, file=sys.stderr)
    if args.compare:
        for line in compare(labels, read_rows(LABELS_PATH)):
            print(line)
        return 1 if problems else 0
    write_csv(LABELS_PATH, LABEL_FIELDS, labels)
    print(f"Saved {len(labels)} labelled comments")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
