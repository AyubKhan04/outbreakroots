"""One spelling for each district.

Reports spell some districts in several ways, and narrow columns split long names
in two ("Thiruvananth apuram"). Without this, one district counts as many.
"""

import re

SEVERAL = "Several districts"

# State, name to use, other spellings found in the reports. Spaces, capitals and
# punctuation are ignored, so those variants need no entry.
SPELLINGS = (
    ("Andhra Pradesh", "NTR", "Nandamuri Taraka Rama Rao", "Nandamuri Taraka Rama Rao (NTR)", "Nandamuri Taraka Rama Rao Garu"),
    ("Andhra Pradesh", "Sri Potti Sriramulu Nellore", "Nellore", "SPSR Nellore"),
    ("Andhra Pradesh", "Visakhapatnam", "Visakhapatanam"),
    ("Andhra Pradesh", "YSR Kadapa", "Y.S.R.", "Y. S. Rajasekhara Reddy", "Y.S.R. (Yeduguri Sandinti Rajasekhara Reddy)"),
    ("Arunachal Pradesh", "Papum Pare"),
    ("Chhattisgarh", "Janjgir-Champa"),
    ("Chhattisgarh", "Rajnandgaon", "Rajnadgaon"),
    ("Dadra and Nagar Haveli and Daman and Diu", "Dadra and Nagar Haveli"),
    ("Gujarat", "Ahmedabad", "Ahmadabad"),
    ("Gujarat", "Sabarkantha"),
    ("Jammu and Kashmir", "Rajouri", "Rajauri"),
    ("Jharkhand", "East Singhbhum", "East Singhbum"),
    ("Karnataka", "Chikkaballapura", "Chikballapur"),
    ("Karnataka", "Davanagere", "Davangere"),
    ("Karnataka", "Tumakuru", "Tumkur"),
    ("Kerala", "Thiruvananthapuram", "Trivandrum"),
    ("Maharashtra", "Palghar", "Palaghar"),
    ("Odisha", "Balangir", "Bolangir"),
    ("Odisha", "Balasore", "Baleshwar"),
    ("Odisha", "Jajpur", "Jajapur"),
    ("Sikkim", "Gyalshing", "West District"),
    ("Uttar Pradesh", "Kushinagar"),
    ("West Bengal", "North 24 Parganas", "24 Paraganas North"),
    ("West Bengal", "South 24 Parganas", "24 Paraganas South", "24 Parganas South"),
)


def key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


NAMES = {(state, key(spelling)): name for state, name, *others in SPELLINGS for spelling in (name, *others)}


def tidy(state, printed):
    """Return the district's usual name, or the printed one if it has no other spelling."""
    if "," in printed:
        return SEVERAL
    return NAMES.get((state, key(printed)), printed)
