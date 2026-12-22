import pytest

from pipeline.facts import pathogens, read_facts


@pytest.mark.parametrize("comment, expected", [
    ("4 blood samples were sent, out of which 2 were positive for Dengue IgM & 1 for Chikungunya IgM by ELISA.",
     ["Chikungunya virus", "Dengue virus"]),
    ("One stool sample was collected, in which E.coli was isolated.", ["Escherichia coli"]),
    ("06 cases were found to be Chikungunya positive.", ["Chikungunya virus"]),
    ("Two water samples were positive for E.coli.", []),
    ("All water samples were positive for E.coli & stool sample was positive for Vibrio cholera.", ["Vibrio cholerae"]),
    ("CSF was Negative for JE & Serum was Positive for Dengue by ELISA.", ["Dengue virus"]),
    ("3 stool samples were tested and found negative for Vibrio cholera.", []),
])
def test_only_germs_found_in_patients_count(comment, expected):
    assert pathogens(comment) == expected


@pytest.mark.parametrize("comment, expected", [
    ("Age group of the affected cases were 1-5 years.", (1, 5)),
    ("The most affected age group was 7 to 40 years.", (7, 40)),
    ("Affected cases were 3-12 years of age group.", (3, 12)),
    ("The affected age group was 7 to 18 months.", ("", "")),
    ("Cases ate food 2-3 hours earlier.", ("", "")),
])
def test_ages(comment, expected):
    facts = read_facts(comment)
    assert (facts["age_from"], facts["age_to"]) == expected


def test_samples_and_actions():
    facts = read_facts("3 water samples were sent to the lab. Chlorination was done. Health camp was organised.")
    assert facts["water_samples"] and facts["chlorination"] and facts["health_camp"]
    assert not facts["patient_samples"] and not facts["food_samples"]
    assert not read_facts("Villagers drank unchlorinated water.")["chlorination"]
