from types import SimpleNamespace

import pytest

from app.generator import core
from app.generator.tags import (
    TagError,
    TagState,
    difficulty,
    load_tags,
    normalize,
    tag_states,
    valid_combinations,
)

# id -> (skills, requires, conflicts as listed in the catalog, weight)
CATALOG = {
    "neg": (["sp.integers.signs"], [], [], 1),
    "frac": (["sp.fractions.operations"], [], ["dec"], 1),
    "dec": (["sp.decimals.operations"], [], ["frac", "roots"], 1),
    "common_denom": (["sp.fractions.common_denominator"], [], [], 1),
    "pow_neg": (["real.powers.integer_exponent"], [], [], 1),
    "pow_frac": (["real.powers.rational_exponent"], ["roots"], [], 2),
    "roots": (["real.roots.operations", "real.roots.extract_factor"], [], ["dec"], 1),
    "rationalize": (["real.roots.rationalize"], ["roots"], [], 2),
    "conjugate": (["real.roots.rationalize_conjugate"], ["rationalize"], [], 2),
    "factor_out": (["expr.factor.common_factor"], [], [], 1),
    "brackets": (["expr.expand.brackets"], [], [], 1),
    "short_mult": (["expr.short_mult.square"], [], [], 2),
    "sci": (["real.notation.scientific"], [], [], 1),
    "percent": (["sp.percent.basics"], [], [], 1),
    "abs": (["real.abs.definition"], [], [], 1),
    "log": (["real.log.definition"], [], [], 2),
}


def make_template(tags, implied=(), conflicts=(), base=1):
    return SimpleNamespace(tags=tuple(tags), implied_tags=tuple(implied), conflicts=conflicts, base_difficulty=base)


def test_catalog():
    catalog = load_tags()
    assert list(catalog) == list(CATALOG)
    for tag_id, (skills, requires, conflicts, weight) in CATALOG.items():
        tag = catalog[tag_id]
        assert (list(tag.skills), list(tag.requires), tag.conflicts, tag.weight) == (
            skills, requires, frozenset(conflicts), weight
        ), tag_id
        assert tag.label and tag.description.endswith(".")
    assert load_tags() is catalog


def test_states_without_a_selection():
    states = tag_states(make_template(["frac", "dec"]), [])
    assert states == {"frac": TagState(True, False, False), "dec": TagState(True, False, False)}


def test_required_tags_are_added_automatically():
    states = tag_states(make_template(["roots", "pow_frac", "neg"]), ["pow_frac"])
    assert states["pow_frac"] == TagState(True, True, False)
    assert states["roots"] == TagState(False, True, True, "wymagany przez: potęgi o wykładniku wymiernym")
    assert states["neg"] == TagState(True, False, False)


def test_conflicting_tags_are_disabled_with_a_reason():
    template = make_template(["frac", "dec", "roots", "pow_frac"])
    states = tag_states(template, ["dec"])
    assert states["frac"] == TagState(False, False, False, "nie łączy się z: ułamki dziesiętne")
    assert states["roots"].reason_pl == "nie łączy się z: ułamki dziesiętne"
    # pow_frac needs roots, so it is blocked as well
    assert not states["pow_frac"].enabled


def test_conflict_through_an_automatically_required_tag():
    states = tag_states(make_template(["dec", "roots", "pow_frac"]), ["pow_frac"])
    assert not states["dec"].enabled
    assert states["dec"].reason_pl == "nie łączy się z: pierwiastki"


def test_a_conflicting_later_selection_is_ignored():
    states = tag_states(make_template(["frac", "dec"]), ["dec", "frac"])
    assert states["dec"].selected
    assert not states["frac"].selected and not states["frac"].enabled


def test_extra_template_conflicts():
    template = make_template(["frac", "neg"], conflicts=(("neg", "frac"),))
    assert tag_states(template, ["frac"])["neg"].reason_pl == "nie łączy się z: ułamki zwykłe"
    assert tag_states(template, ["neg"])["frac"].reason_pl == "nie łączy się z: liczby ujemne"
    assert ("neg", "frac") not in valid_combinations(template)
    with pytest.raises(TagError):
        normalize(template, ["neg", "frac"])


def test_implied_tags_satisfy_requirements():
    template = core.get_template("real.roots.rationalize_denominator")
    states = tag_states(template, ["conjugate"])
    assert set(states) == {"frac", "conjugate", "short_mult"}
    assert not any(state.auto_required for state in states.values())
    assert normalize(template, ["conjugate", "roots"]) == ("conjugate",)


def test_normalize_orders_and_validates():
    template = make_template(["neg", "frac", "dec", "roots", "pow_frac"])
    assert normalize(template, ["pow_frac", "neg", "roots"]) == ("neg", "roots", "pow_frac")
    with pytest.raises(TagError, match="wymaga: pierwiastki"):
        normalize(template, ["pow_frac"])
    with pytest.raises(TagError, match="nie łączy się"):
        normalize(template, ["frac", "dec"])
    with pytest.raises(TagError, match="nie obsługuje"):
        normalize(template, ["log"])
    with pytest.raises(TagError):
        normalize(template, ["no_such_tag"])


def test_valid_combinations():
    template = make_template(["neg", "roots", "pow_frac"])
    assert valid_combinations(template) == [
        (), ("neg",), ("roots",), ("neg", "roots"), ("roots", "pow_frac"), ("neg", "roots", "pow_frac"),
    ]
    assert max(len(c) for c in valid_combinations(template, max_size=1)) == 1
    assert len(valid_combinations(core.get_template("real.powers.evaluate"))) == 31


def test_difficulty():
    template = make_template(["neg", "roots", "pow_frac"], implied=("rationalize",), base=1)
    assert difficulty(template, []) == 1
    assert difficulty(template, ["rationalize"]) == 1  # implied tags add no weight
    assert difficulty(template, ["neg"]) == 2
    assert difficulty(template, ["roots", "pow_frac"]) == 4
    assert difficulty(template, ["neg", "roots", "pow_frac"]) == 5
    assert difficulty(make_template([], base=0), []) == 1
