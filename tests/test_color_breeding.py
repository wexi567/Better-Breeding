from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from better_breeding.breeding import (
    color_inheritance_probability, color_combination_probability,
    rank_breeding_pairs, stat_inheritance_preview,
)


def creature(sex, name, colors, stats=None):
    return {"sex": sex, "name": name, "colors": colors, "stat_points": stats or {}}


def test_two_regions_each_inherited_from_one_parent_is_25_percent():
    male = creature("Male", "Red male", {"0": {"ark_color_id": 1}, "1": {"ark_color_id": 1}})
    female = creature("Female", "Blue female", {"0": {"ark_color_id": 79}, "1": {"ark_color_id": 79}})
    chance, regions = color_combination_probability(male, female, {0: 79, 1: 79})
    assert regions == {0: 0.5, 1: 0.5}
    assert chance == 0.25


def test_same_target_on_both_parents_is_certain_for_that_region():
    male = creature("Male", "M", {0: {"ark_color_id": 79}})
    female = creature("Female", "F", {0: {"ark_color_id": 79}})
    assert color_inheritance_probability(male, female, 0, 79) == 1.0


def test_color_never_moves_between_regions():
    male = creature("Male", "M", {0: {"ark_color_id": 79}})
    female = creature("Female", "F", {1: {"ark_color_id": 79}})
    assert color_inheritance_probability(male, female, 0, 79) == 0.5
    assert color_inheritance_probability(male, female, 1, 79) == 0.5
    assert color_inheritance_probability(male, female, 2, 79) == 0.0


def test_pair_ranking_ignores_unknown_sex_and_prefers_best_pair():
    creatures = [
        creature("Male", "M1", {0: {"ark_color_id": 79}}),
        creature("Male", "M2", {0: {"ark_color_id": 1}}),
        creature("Female", "F1", {0: {"ark_color_id": 79}}),
        creature("Unknown", "U", {0: {"ark_color_id": 79}}),
    ]
    pairs = rank_breeding_pairs(creatures, {0: 79})
    assert len(pairs) == 2
    assert pairs[0]["male"]["name"] == "M1"
    assert pairs[0]["probability"] == 1.0


def test_stat_preview_uses_higher_stat_55_percent_and_equal_100_percent():
    male = creature("Male", "M", {}, {"Health": 40, "Stamina": 20})
    female = creature("Female", "F", {}, {"Health": 30, "Stamina": 20})
    preview = stat_inheritance_preview(male, female)
    assert preview == [("Health", 40, 30, 40, "55%"), ("Stamina", 20, 20, 20, "100% (equal)")]
