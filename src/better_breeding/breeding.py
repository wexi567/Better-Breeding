"""Pure ASA breeding calculations for inherited colors and wild stat values."""
from __future__ import annotations


def _region_color(creature, region):
    colors = creature.get("colors") or {}
    return colors.get(str(region), colors.get(region)) or {}


def color_inheritance_probability(male, female, region, target_color_id):
    """Probability that one offspring inherits the target ID in this region."""
    if target_color_id is None:
        return 1.0
    male_id = _region_color(male, region).get("ark_color_id")
    female_id = _region_color(female, region).get("ark_color_id")
    male_match = male_id is not None and int(male_id) == int(target_color_id)
    female_match = female_id is not None and int(female_id) == int(target_color_id)
    return (0.5 if male_match else 0.0) + (0.5 if female_match else 0.0)


def color_combination_probability(male, female, targets):
    """Independent per-region inheritance; returns overall and region chances."""
    chances = {int(region): color_inheritance_probability(male, female, int(region), color_id)
               for region, color_id in targets.items() if color_id is not None}
    total = 1.0
    for chance in chances.values():
        total *= chance
    return total, chances


def rank_breeding_pairs(creatures, targets, limit=10):
    """Rank all known-sex male/female pairs for the selected target colors."""
    males = [c for c in creatures if str(c.get("sex", "")).lower() == "male"]
    females = [c for c in creatures if str(c.get("sex", "")).lower() == "female"]
    ranked = []
    for male in males:
        for female in females:
            total, chances = color_combination_probability(male, female, targets)
            ranked.append({"male": male, "female": female, "probability": total, "regions": chances})
    ranked.sort(key=lambda item: (-item["probability"], -sum(v == 1.0 for v in item["regions"].values()),
                                  str(item["male"].get("name", "")), str(item["female"].get("name", ""))))
    return ranked[:max(1, int(limit))]


def stat_inheritance_preview(male, female):
    """Return the ASA 55/45 higher/lower wild-stat inheritance preview."""
    male_stats = male.get("stat_points") or {}
    female_stats = female.get("stat_points") or {}
    keys = list(dict.fromkeys([*male_stats.keys(), *female_stats.keys()]))
    result = []
    for key in keys:
        if key not in male_stats or key not in female_stats:
            continue
        try:
            m, f = float(male_stats.get(key, 0) or 0), float(female_stats.get(key, 0) or 0)
        except (TypeError, ValueError):
            continue
        if m == f:
            result.append((key, m, f, m, "100% (equal)"))
        elif m > f:
            result.append((key, m, f, m, "55%"))
        else:
            result.append((key, m, f, f, "55%"))
    return result
