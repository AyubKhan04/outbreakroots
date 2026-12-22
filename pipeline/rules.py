"""Label a comment with fixed rules, as a second opinion on the language model.

The rules know the usual wordings of these reports and nothing else. They cannot
be talked into anything and give the same answer every time, but they miss unusual
wordings. docs/accuracy.md shows how they compare with the model.
"""

import re

from pipeline.facts import pathogens

# The first setting that matches wins, so the more particular ones come first.
SETTING_WORDS = tuple((name, re.compile(words, re.IGNORECASE)) for name, words in (
    ("Funeral", r"funeral|death ceremony|last rites?|shradh|terahvi|obsequial|death feast"),
    ("Mid-day meal", r"mid[- ]?day[- ]?meal|\bmdm\b"),
    ("Jail", r"\bjail|\bprison"),
    ("Care home or shelter", r"orphan|old[- ]age home|shelter home|child ?care (?:home|institut)"),
    ("Wedding", r"wedding|marr(?:iage|aige)|\bhaldi\b"),
    ("Religious gathering", r"\bprasa[dh]a?m?\b|religious|pilgrim|\bpooja\b|\bpuja\b|festival|(?-i:\bbhandara\b)|\byatra\b|"
                            r"\b(?:at|in|near|from) (?:a |the )?(?:\w+ )?(?:temple|mosque|church)"),
    ("Hostel", r"hostel|residential (?:\w+ )?school|ashram [^.,]{0,25}school|ashram shala|ashramshala|nivas(?:h)?i sch|k[au]st?urba gandhi|gurukul|navodaya|eklavya"),
    ("Workplace or labour camp", r"\bfactory|\blabou?r(?:ers?)?\b(?! room)|brick kiln|construction (?:site|company)|"
                                 r"(?:migrant|company|garden|construction|mine|plantation) workers?"),
    ("Community feast or function", r"\bfeast|\bfunction\b|ceremony|\bparty\b|birthday|gathering|social event|house ?warming|community (?:meal|lunch|dinner)"),
    ("Hotel or restaurant", r"\b(?:a|the|same|nearby|local|hotel) (?:hotel|restaurant)|restaurant|dhaba|eatery|canteen(?! area)|street food|food stall|bakery"),
    ("College or university", r"\b(?:a|an|the|nursing|engineering|polytechnic) (?:\w+ )?(?:college|university)\b(?! hospital)|"
                              r"(?:reported|cases) from (?:(?!medical)[^.,])*(?:college|university|institute of technology)\b"),
    ("School or anganwadi", r"\bschools?\b|vidyalaya|anganwadi"),
    ("Household", r"(?:same|single|one|a) family|family members (?:\w+ )?(?:ate|consumed|developed|affected)|household members"),
))
WATER = re.compile(r"\bwater\b|\bwell\b|pipe ?line|\bpond\b|bore ?well", re.IGNORECASE)
WATER_BAD = re.compile(
    r"unfit|unsatisf|unsafe|non[- ]?potable|not (?:\w+ ){0,3}(?:suitable|fit|potable|safe)|(?<!for )contaminat|colif|coli\b|klebsiella"
    r"|h2s[^.]{0,15}positive|positive (?:for|in|of)|leak|(?:consum\w+|drinking|drank) (?:of )?(?:\w+ )?water from", re.IGNORECASE)
BLAMED = re.compile(r"leak|(?<!for )contaminat|(?:consum\w+|drinking|drank) (?:of )?(?:\w+ )?water from", re.IGNORECASE)
FOOD = re.compile(
    r"\b(?:consum\w*|eating|ate|eaten|having|had|taking|intake|after the|after)\b[^.;]{0,60}\b(?:food|meals?|lunch|dinner|breakfast|"
    r"prasa[dh]a?m?|feast|mushrooms?|pork|meat|fish|chicken|mutton|seeds?|welcome drink|juice|sweets?|rice|curd|milk|ice ?cream|snacks?|street)\b"
    r"|contaminated[^.;]{0,20}\bfood|mid[- ]?day[- ]?meal", re.IGNORECASE)
OTHER = re.compile(r"\b(?:dog|cat|monkey|animal|snake|bat)s? (?:bite|scratch)|\bbitten\b|larva|breeding (?:sites?|places?) (?:were |was )?(?:found|identified)", re.IGNORECASE)
ADVICE = re.compile(r"education|awareness|\badvi[sc]|sensiti[sz]|\biec\b|hygiene|boiled|instruct", re.IGNORECASE)
CLEAN = re.compile(r"\b(?:no|nil|not|negative|free)\b[^.;]{0,30}(?:contamin|colif|coli\b)|negative for", re.IGNORECASE)

PATIENT = re.compile(r"\b(?:blood|stool|sera|serum|throat|rectal|swabs?|vomitus|csf|urine|widal)s?\b", re.IGNORECASE)
NOT_PATIENT = re.compile(r"\b(?:water|food)\b", re.IGNORECASE)
GREW = re.compile(r"(?<!not )(?<!no )(?:\bshow(?:ed|s)?\b|\bfound\b)?[^.;]{0,40}(?:growth of|growth on)|\bpositive\b|isolated|\bdetected\b", re.IGNORECASE)
NONE = re.compile(r"negative|sterile|normal (?:gut )?flora|\b(?:no|not|none|nil|any)\b[^.;]{0,40}(?:growth|organisms?|pathogen|isolated|positive|bacteria|detected)|did not", re.IGNORECASE)
SHORT = re.compile(r"\b([A-Z]|Dr|No|Govt|St)\. ?(?=\w)")


def sentences(comment):
    return re.split(r"(?<=[.;])\s+", SHORT.sub(r"\1 ", comment))


def setting(comment):
    return next((name for name, words in SETTING_WORDS if words.search(comment)), "Unknown")


def source(comment):
    water = food = about_water = False
    for sentence in sentences(comment):
        if ADVICE.search(sentence):
            continue
        food = food or bool(FOOD.search(sentence))
        # "3 water samples were sent. All were unfit." The second sentence is still about water.
        carried = about_water and not PATIENT.search(sentence) and re.search(r"samples?\b|\ball\b|\bboth\b", sentence, re.IGNORECASE)
        named = bool(WATER.search(sentence))
        about_water = named or bool(carried)
        if (named or carried) and WATER_BAD.search(sentence) and not (CLEAN.search(sentence) and not re.search(r"unfit|unsatisf", sentence, re.IGNORECASE)):
            # "Stool samples were positive; water was clean" says nothing bad about the water.
            part = sentence[WATER.search(sentence).start():] if named else sentence
            water = water or bool(WATER_BAD.search(part) or BLAMED.search(sentence))
        # After "2 stool and 3 water samples were sent", "all were positive" could mean either.
        about_water = about_water and not PATIENT.search(sentence)
    if water or food:
        return "Food and water" if water and food else "Water" if water else "Food"
    return "Other" if OTHER.search(comment) else "Not stated"


def lab_confirmed(comment):
    if pathogens(comment):
        return "Yes"
    none = False
    patient = False
    clauses = [clause for sentence in sentences(comment)
               for clause in re.split(r",? (?:while|whereas|but|and)(?= [^.;]*(?:samples?|swabs?)\b)|, (?=\d+ \w+ samples?)", sentence)]
    for sentence in clauses:
        named = [max((m.start() for m in kind.finditer(sentence)), default=-1) for kind in (PATIENT, NOT_PATIENT)]
        if max(named) >= 0:
            patient = named[0] >= 0
        elif not re.search(r"samples?\b|\ball\b|\bboth\b|\bresults?\b|\bit\b", sentence, re.IGNORECASE):
            patient = False
        if not patient:
            continue
        if NONE.search(sentence):
            none = True
        elif GREW.search(sentence) and named[1] < 0:
            return "Yes"
    return "No" if none else "Not stated"


def label(comment):
    return {"setting": setting(comment), "source": source(comment), "lab_confirmed": lab_confirmed(comment)}
