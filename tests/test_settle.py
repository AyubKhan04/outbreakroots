from pipeline import settle


def test_the_basis_says_whether_the_model_agrees():
    row = {"comment": "Cases ate food at a wedding."}
    answer = {"setting": "Wedding", "source": "Not stated", "lab_confirmed": "Not stated"}
    assert settle.settle(row)["setting_basis"] == settle.RULES
    result = settle.settle(row, answer)
    assert (result["setting"], result["setting_basis"]) == ("Wedding", settle.BOTH)
    assert (result["source"], result["source_basis"]) == ("Food", settle.DIFFER)
