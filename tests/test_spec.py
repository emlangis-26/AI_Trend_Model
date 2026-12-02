from aibarra.spec import basket_exclusions, family, load_spec


def test_spec_loads_and_validates():
    load_spec()


def test_headline_family_is_22_groups():
    spec = load_spec()
    fam = family(spec, "H")
    assert len(fam) == 22
    assert "Software & Services" not in fam


def test_semis_family_is_24_groups():
    assert len(family(load_spec(), "S")) == 24


def test_combined_family_is_21_groups():
    assert len(family(load_spec(), "C")) == 21


def test_alphabet_both_classes_excluded_for_h():
    ex = basket_exclusions(load_spec(), "H")
    assert {"GOOGL", "GOOG"} <= ex


def test_three_reported_factors():
    spec = load_spec()
    assert spec["reported_factors"] == ["H", "S", "C"]
    assert all(spec["factors"][k]["role"] != "fallback_only" for k in spec["reported_factors"])


def test_alphabet_not_excluded_for_s():
    ex = basket_exclusions(load_spec(), "S")
    assert "GOOG" not in ex and "GOOGL" not in ex
