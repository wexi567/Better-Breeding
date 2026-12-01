from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from better_breeding.breeding import (
    color_inheritance_probability, color_combination_probability,
    rank_breeding_pairs, rank_quick_color_pairs, stat_inheritance_preview,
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


def test_multi_generation_route_uses_opposite_sex_intermediate():
    from better_breeding.breeding import plan_color_breeding
    # M1 and F2 are both male, so they cannot mate. M1 x F1 creates a
    # guaranteed region-0 carrier; a female X1 can then mate with male F2.
    m1 = creature("Male", "M1", {"0": {"ark_color_id": 79}, "1": {"ark_color_id": 1}})
    f1 = creature("Female", "F1", {"0": {"ark_color_id": 1}, "1": {"ark_color_id": 1}})
    f2 = creature("Male", "F2", {"0": {"ark_color_id": 1}, "1": {"ark_color_id": 79}})
    for index, item in enumerate((m1, f1, f2), 1):
        item["id"] = index
    plan = plan_color_breeding([m1, f1, f2], {0: 79, 1: 79}, max_generations=3)
    assert plan is not None
    assert plan["generations"] == 2
    assert len(plan["steps"]) == 2
    first, second = plan["steps"]
    first_library_parents = {first["male"]["name"], first["female"]["name"]}
    assert first_library_parents in ({"M1", "F1"}, {"F1", "F2"})
    second_library_parent = second["male"] if second["male"]["generation"] == 0 else second["female"]
    second_intermediate_parent = second["female"] if second["female"]["generation"] > 0 else second["male"]
    assert second_library_parent["name"] in {"M1", "F2"}
    assert second_intermediate_parent["generation"] == 1
    assert second["offspring"]["mask"] == 3
    assert abs(plan["probability"] - 0.125) < 1e-9


def test_planner_does_not_use_same_sex_parents():
    from better_breeding.breeding import plan_color_breeding
    creatures = [
        creature("Male", "M1", {0: {"ark_color_id": 79}}),
        creature("Male", "M2", {0: {"ark_color_id": 79}}),
    ]
    assert plan_color_breeding(creatures, {0: 79}) is None


def test_quick_color_ranking_sums_probability_of_unseen_combinations():
    male = creature("Male", "M", {0: {"ark_color_id": 1}, 1: {"ark_color_id": 1}})
    female = creature("Female", "F", {0: {"ark_color_id": 2}, 1: {"ark_color_id": 2}})
    proposals = rank_quick_color_pairs([male, female], [0, 1])
    assert len(proposals) == 1
    assert abs(proposals[0]["new_probability"] - 0.5) < 1e-9
    assert abs(proposals[0]["combo_probability"] - 0.25) < 1e-9
    assert proposals[0]["combo"] in ({0: 1, 1: 2}, {0: 2, 1: 1})


def test_quick_color_uniform_preference_selects_the_most_repeated_color():
    male = creature("Male", "M", {i: {"ark_color_id": 1} for i in range(4)})
    female = creature("Female", "F", {i: {"ark_color_id": 2} for i in range(4)})
    proposals = rank_quick_color_pairs([male, female], [0, 1, 2, 3], prefer_uniform=True)
    assert proposals
    assert proposals[0]["uniformity"] == 3
    assert proposals[0]["region_count"] == 4
    assert sum(value == 1 for value in proposals[0]["combo"].values()) == 3 or sum(value == 2 for value in proposals[0]["combo"].values()) == 3


def test_quick_color_ignores_pairs_that_cannot_produce_a_new_combination():
    male = creature("Male", "M", {0: {"ark_color_id": 5}})
    female = creature("Female", "F", {0: {"ark_color_id": 5}})
    assert rank_quick_color_pairs([male, female], [0]) == []



def test_sexless_species_can_breed_without_sex_labels():
    from better_breeding.breeding import plan_color_breeding
    first = creature("Unknown", "Maeguana A", {0: {"ark_color_id": 1}})
    second = creature("Unknown", "Maeguana B", {0: {"ark_color_id": 79}})
    pairs = rank_breeding_pairs([first, second], {0: 79}, allow_sexless=True)
    assert len(pairs) == 1
    assert {pairs[0]["male"]["name"], pairs[0]["female"]["name"]} == {"Maeguana A", "Maeguana B"}
    plan = plan_color_breeding([first, second], {0: 79}, max_generations=2, allow_sexless=True)
    assert plan is not None and plan["generations"] == 1
    assert plan["steps"][0]["offspring"]["sex"] == "unknown"


def test_sexless_quick_color_uses_distinct_unknown_sex_parents():
    first = creature("Unknown", "A", {0: {"ark_color_id": 1}, 1: {"ark_color_id": 1}})
    second = creature("Unknown", "B", {0: {"ark_color_id": 2}, 1: {"ark_color_id": 2}})
    proposals = rank_quick_color_pairs([first, second], [0, 1], allow_sexless=True)
    assert len(proposals) == 1
    assert {proposals[0]["male"]["name"], proposals[0]["female"]["name"]} == {"A", "B"}


def test_solid_color_lines_prioritize_creatures_with_most_matching_regions():
    from better_breeding.breeding import rank_solid_color_lines
    creatures = [
        {"name": "Mixed", "colors": {"0": {"ark_color_id": 1}, "1": {"ark_color_id": 2},
                                      "2": {"ark_color_id": 3}, "3": {"ark_color_id": 4}}},
        {"name": "Solid", "colors": {"0": {"ark_color_id": 8}, "1": {"ark_color_id": 8},
                                      "2": {"ark_color_id": 8}, "3": {"ark_color_id": 9}}},
        {"name": "Mostly solid", "colors": {"0": {"ark_color_id": 5}, "1": {"ark_color_id": 5},
                                              "2": {"ark_color_id": 5}, "3": {"ark_color_id": 5}}},
    ]
    ranked = rank_solid_color_lines(creatures, [0, 1, 2, 3])
    assert [item["creature"]["name"] for item in ranked] == ["Mostly solid", "Solid", "Mixed"]
    assert ranked[0]["dominant_count"] == 4
    assert ranked[1]["dominant_color_id"] == 8
    assert ranked[1]["dominant_count"] == 3


def test_solid_color_lines_ignore_missing_regions():
    from better_breeding.breeding import rank_solid_color_lines
    creatures = [{"name": "Partial", "colors": {"0": {"ark_color_id": 7}, "2": {"ark_color_id": 7}}}]
    ranked = rank_solid_color_lines(creatures, [0, 1, 2, 3])
    assert len(ranked) == 1
    assert ranked[0]["region_count"] == 2
    assert ranked[0]["dominant_count"] == 2


def test_quick_color_variants_enumerate_offspring_and_prioritize_solid_colors():
    from better_breeding.breeding import rank_quick_color_variants
    male = {"name": "Male", "sex": "male", "colors": {
        "0": {"ark_color_id": 8, "hex": "#111111"},
        "1": {"ark_color_id": 8, "hex": "#111111"},
        "2": {"ark_color_id": 8, "hex": "#111111"}}}
    female = {"name": "Female", "sex": "female", "colors": {
        "0": {"ark_color_id": 8, "hex": "#111111"},
        "1": {"ark_color_id": 9, "hex": "#222222"},
        "2": {"ark_color_id": 9, "hex": "#222222"}}}
    variants = rank_quick_color_variants([male, female], [0, 1, 2])
    assert variants
    assert all(len(item["combo"]) == 3 for item in variants)
    assert variants[0]["dominant_count"] >= variants[-1]["dominant_count"]
    assert any(item["combo"] == {0: 8, 1: 8, 2: 9} for item in variants)
    assert all(item["probability"] > 0 for item in variants)


def test_quick_color_variants_exclude_combinations_already_in_library():
    from better_breeding.breeding import rank_quick_color_variants
    male = {"sex": "male", "colors": {"0": {"ark_color_id": 1}}}
    female = {"sex": "female", "colors": {"0": {"ark_color_id": 2}}}
    child_existing = {"sex": "female", "colors": {"0": {"ark_color_id": 1}}}
    variants = rank_quick_color_variants([male, female, child_existing], [0])
    assert all(item["combo"][0] != 1 for item in variants)



def test_quick_color_variants_can_require_multi_generation_breeding_from_full_library():
    from better_breeding.breeding import rank_quick_color_variants
    m1 = creature("Male", "Founder M1", {"0": {"ark_color_id": 79}, "1": {"ark_color_id": 1}})
    f1 = creature("Female", "Founder F1", {"0": {"ark_color_id": 1}, "1": {"ark_color_id": 1}})
    m2 = creature("Male", "Founder M2", {"0": {"ark_color_id": 1}, "1": {"ark_color_id": 79}})
    variants = rank_quick_color_variants([m1, f1, m2], [0, 1], max_generations=4)
    target = next(item for item in variants if item["combo"] == {0: 79, 1: 79})
    assert target["generations"] == 2
    assert len(target["steps"]) == 2
    founders = {
        parent["name"]
        for step in target["steps"]
        for parent in (step["male"], step["female"])
        if parent["generation"] == 0
    }
    assert founders == {"Founder M1", "Founder F1", "Founder M2"}
    assert target["probability"] > 0
