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


def rank_breeding_pairs(creatures, targets, limit=10, allow_sexless=False):
    """Rank parent pairs; sexless species may use any two distinct individuals."""
    if allow_sexless:
        parents = list(creatures)
        pairs = ((parents[i], parents[j]) for i in range(len(parents)) for j in range(i + 1, len(parents)))
    else:
        males = [c for c in creatures if str(c.get("sex", "")).strip().lower() == "male"]
        females = [c for c in creatures if str(c.get("sex", "")).strip().lower() == "female"]
        pairs = ((male, female) for male in males for female in females)
    ranked = []
    for parent1, parent2 in pairs:
        total, chances = color_combination_probability(parent1, parent2, targets)
        ranked.append({"male": parent1, "female": parent2, "probability": total, "regions": chances})
    ranked.sort(key=lambda item: (-item["probability"], -sum(v == 1.0 for v in item["regions"].values()),
                                  str(item["male"].get("name", "")), str(item["female"].get("name", ""))))
    return ranked[:max(1, int(limit))]



def rank_quick_color_pairs(creatures, regions, prefer_uniform=False, limit=5, allow_sexless=False):
    """Rank pairs by the chance of producing a previously unseen color combination."""
    regions = tuple(sorted(int(region) for region in regions))
    if not regions:
        return []

    def combo_for(creature):
        values = []
        for region in regions:
            color_id = _region_color(creature, region).get("ark_color_id")
            if color_id is None:
                return None
            values.append(int(color_id))
        return tuple(values)

    existing = {combo for creature in creatures if (combo := combo_for(creature)) is not None}
    if allow_sexless:
        parents = list(creatures)
        parent_pairs = ((parents[i], parents[j]) for i in range(len(parents)) for j in range(i + 1, len(parents)))
    else:
        males = [c for c in creatures if str(c.get("sex", "")).strip().lower() == "male"]
        females = [c for c in creatures if str(c.get("sex", "")).strip().lower() == "female"]
        parent_pairs = ((male, female) for male in males for female in females)

    ranked = []
    for male, female in parent_pairs:
        male_combo, female_combo = combo_for(male), combo_for(female)
        if male_combo is None or female_combo is None:
            continue
        outcomes = [((), 1.0)]
        for male_id, female_id in zip(male_combo, female_combo):
            choices = ((male_id, 1.0),) if male_id == female_id else ((male_id, 0.5), (female_id, 0.5))
            outcomes = [(prefix + (color_id,), probability * chance)
                        for prefix, probability in outcomes for color_id, chance in choices]
        novel = [(combo, probability) for combo, probability in outcomes if combo not in existing]
        new_probability = sum(probability for _, probability in novel)
        if not novel or new_probability <= 0.0:
            continue

        def uniformity(combo):
            return max(combo.count(color_id) for color_id in set(combo))

        if prefer_uniform:
            novel.sort(key=lambda item: (-uniformity(item[0]), -item[1], item[0]))
        else:
            novel.sort(key=lambda item: (-item[1], -uniformity(item[0]), item[0]))
        best_combo, best_probability = novel[0]
        ranked.append({
            "male": male, "female": female,
            "combo": dict(zip(regions, best_combo)),
            "combo_probability": best_probability,
            "new_probability": new_probability,
            "uniformity": uniformity(best_combo),
            "region_count": len(regions),
        })

    if prefer_uniform:
        ranked.sort(key=lambda item: (-item["uniformity"], -item["combo_probability"],
                                      -item["new_probability"], str(item["male"].get("name", "")),
                                      str(item["female"].get("name", ""))))
    else:
        ranked.sort(key=lambda item: (-item["new_probability"], -item["combo_probability"],
                                      str(item["male"].get("name", "")),
                                      str(item["female"].get("name", ""))))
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


def _target_mask(creature, regions, target_ids):
    mask = 0
    for index, region in enumerate(regions):
        color_id = _region_color(creature, region).get("ark_color_id")
        if color_id is not None and int(color_id) == int(target_ids[region]):
            mask |= 1 << index
    return mask


def _possible_offspring_masks(male, female, regions, target_ids):
    """Yield (target-region bitmask, conditional probability) for one mating."""
    probabilities = [color_inheritance_probability(male, female, region, target_ids[region])
                     for region in regions]
    fixed_mask = 0
    uncertain = []
    for index, chance in enumerate(probabilities):
        if chance >= 1.0:
            fixed_mask |= 1 << index
        elif 0.0 < chance < 1.0:
            uncertain.append((index, chance))
    outcomes = [(fixed_mask, 1.0)]
    for index, chance in uncertain:
        expanded = []
        for mask, probability in outcomes:
            expanded.append((mask, probability * (1.0 - chance)))
            expanded.append((mask | (1 << index), probability * chance))
        outcomes = expanded
    return [(mask, probability) for mask, probability in outcomes if probability > 0.0]


def plan_color_breeding(creatures, targets, max_generations=4, states_per_mask=2, allow_sexless=False):
    """Find the strongest feasible breeding route to all requested region colors.

    Sex of offspring is selectable as a planning requirement; sex odds are not
    multiplied into color odds. Mutations and all non-inheritance modifiers are
    excluded. Each generated offspring's exact target-region subset is modeled.
    """
    if not targets:
        return None
    regions = sorted(int(region) for region in targets)
    target_ids = {int(region): int(targets[region] if region in targets else targets[str(region)])
                  for region in regions}
    full_mask = (1 << len(regions)) - 1
    base = []
    for index, creature in enumerate(creatures):
        sex = str(creature.get("sex", "")).strip().lower()
        if allow_sexless:
            sex = "unknown"
        elif sex not in ("male", "female"):
            continue
        base.append({"node_id": f"base:{creature.get('id', index)}", "name": creature.get("name") or "Unnamed",
                     "species": creature.get("species") or "Creature", "sex": sex, "generation": 0,
                     "mask": _target_mask(creature, regions, target_ids),
                     "probability": 1.0, "creature": creature, "parents": None, "conditional": 1.0})
    if allow_sexless:
        if len(base) < 2:
            return None
    elif not any(node["sex"] == "male" for node in base) or not any(node["sex"] == "female" for node in base):
        return None
    best_by_state = {}
    complete = []
    generated_by_id = {node["node_id"]: node for node in base}
    next_id = 0
    def lineage_probability(*parents_and_child):
        visited = set()
        probability = 1.0
        def visit(node):
            nonlocal probability
            if node["generation"] == 0 or node["node_id"] in visited:
                return
            visited.add(node["node_id"])
            if node.get("parents"):
                visit(node["parents"][0])
                visit(node["parents"][1])
            probability *= node.get("conditional", 1.0)
        for item in parents_and_child:
            visit(item)
        return probability
    for generation in range(1, max(1, int(max_generations)) + 1):
        pool = list(generated_by_id.values())
        if allow_sexless:
            parent_pairs = ((pool[i], pool[j]) for i in range(len(pool)) for j in range(i + 1, len(pool))
                            if max(pool[i]["generation"], pool[j]["generation"]) == generation - 1)
        else:
            males = [node for node in pool if node["sex"] == "male"]
            females = [node for node in pool if node["sex"] == "female"]
            parent_pairs = ((male, female) for male in males for female in females
                            if max(male["generation"], female["generation"]) == generation - 1)
        new_nodes = []
        for male, female in parent_pairs:
            if male["node_id"] == female["node_id"]:
                continue
            # Avoid re-breeding the exact same pair when it cannot advance the search.
            for mask, conditional in _possible_offspring_masks(male["creature"] if male["generation"] == 0 else {
                        "colors": {str(r): {"ark_color_id": target_ids[r]} for i, r in enumerate(regions) if male["mask"] & (1 << i)}
                    }, female["creature"] if female["generation"] == 0 else {
                        "colors": {str(r): {"ark_color_id": target_ids[r]} for i, r in enumerate(regions) if female["mask"] & (1 << i)}
                    }, regions, target_ids):
                    if conditional <= 0.0:
                        continue
                    for offspring_sex in (("unknown",) if allow_sexless else ("male", "female")):
                        next_id += 1
                        male_stats = (male.get("creature") or {}).get("stat_points") or {}
                        female_stats = (female.get("creature") or {}).get("stat_points") or {}
                        stat_preview = {}
                        for stat in dict.fromkeys([*male_stats.keys(), *female_stats.keys()]):
                            if stat not in male_stats or stat not in female_stats:
                                continue
                            try:
                                male_value, female_value = float(male_stats[stat]), float(female_stats[stat])
                            except (TypeError, ValueError):
                                continue
                            high, low = max(male_value, female_value), min(male_value, female_value)
                            stat_preview[stat] = {
                                "high": int(high) if high.is_integer() else round(high, 2),
                                "low": int(low) if low.is_integer() else round(low, 2),
                                "high_chance": 1.0 if high == low else 0.55,
                            }
                        child = {"node_id": f"g{generation}:{next_id}", "name": f"X{generation}-{next_id}",
                                 "species": male.get("species") or female.get("species") or "Creature",
                                 "sex": offspring_sex, "generation": generation, "mask": mask,
                                 "probability": 0.0, "stat_preview": stat_preview,
                                 "creature": {
                                     "colors": {str(region): {"ark_color_id": target_ids[region]}
                                                for i, region in enumerate(regions) if mask & (1 << i)},
                                     "stat_points": {}},
                                 "parents": (male, female), "conditional": conditional}
                        child["probability"] = lineage_probability(child)
                        if child["probability"] <= 0.0:
                            continue
                        new_nodes.append(child)
                        if mask == full_mask:
                            complete.append(child)
        if not new_nodes:
            break
        # Keep the strongest few routes for each exact color subset and offspring sex.
        grouped = {}
        for node in new_nodes:
            key = (node["mask"], node["sex"])
            grouped.setdefault(key, []).append(node)
        kept = []
        for nodes in grouped.values():
            nodes.sort(key=lambda item: (-item["probability"], item["generation"], item["node_id"]))
            kept.extend(nodes[:max(1, int(states_per_mask))])
        for node in kept:
            generated_by_id[node["node_id"]] = node
        # Bound the search pool while retaining the best routes for every mask/sex.
        virtual = [node for node in generated_by_id.values() if node["generation"] > 0]
        if len(virtual) > 2 * (1 << len(regions)) * max(1, int(states_per_mask)):
            virtual.sort(key=lambda item: (-item["probability"], item["generation"]))
            keep_ids = {node["node_id"] for node in virtual[:2 * (1 << len(regions)) * max(1, int(states_per_mask))]}
            generated_by_id = {node["node_id"]: node for node in base}
            generated_by_id.update({node["node_id"]: node for node in virtual if node["node_id"] in keep_ids})
    if not complete:
        return None
    complete.sort(key=lambda item: (-item["probability"], item["generation"], item["node_id"]))
    best = complete[0]
    ordered_steps = []
    seen = set()
    def collect(node):
        if node["generation"] == 0 or node["node_id"] in seen:
            return
        male, female = node["parents"]
        collect(male)
        collect(female)
        seen.add(node["node_id"])
        ordered_steps.append({"generation": node["generation"], "male": male, "female": female,
                              "offspring": node, "conditional_probability": node["conditional"],
                              "cumulative_probability": node["probability"]})
    collect(best)
    return {"probability": best["probability"], "generations": best["generation"],
            "target_regions": regions, "steps": ordered_steps, "offspring": best}


def rank_solid_color_lines(creatures, regions):
    """Rank Library creatures by how many active regions share one ARK color."""
    regions = tuple(sorted(int(region) for region in regions))
    ranked = []
    for creature in creatures:
        colors, counts = {}, {}
        for region in regions:
            color = _region_color(creature, region)
            color_id = color.get("ark_color_id")
            if color_id is None:
                continue
            color_id = int(color_id)
            colors[region] = color
            counts[color_id] = counts.get(color_id, 0) + 1
        if not counts:
            continue
        dominant_id, dominant_count = min(counts.items(), key=lambda item: (-item[1], item[0]))
        ranked.append({
            "creature": creature, "colors": colors, "dominant_color_id": dominant_id,
            "dominant_count": dominant_count, "region_count": len(colors),
            "solid_ratio": dominant_count / max(1, len(colors)),
        })
    ranked.sort(key=lambda item: (
        -item["dominant_count"], -item["solid_ratio"], -item["region_count"],
        str(item["creature"].get("name", "")).casefold()
    ))
    return ranked


def rank_quick_color_variants(creatures, regions, allow_sexless=False, limit=300, max_generations=4):
    """Rank target color combinations with a multi-generation route using the full Library pool.

    Candidate colors come from all Library creatures. A route may combine colors
    from different founders through intermediate offspring, rather than requiring
    one original pair to produce the complete combination.
    """
    from itertools import product

    regions = tuple(sorted(int(region) for region in regions))
    if not regions or len(creatures) < 2:
        return []

    existing = set()
    color_options = {region: {} for region in regions}
    for creature in creatures:
        values = []
        complete = True
        for region in regions:
            color = _region_color(creature, region)
            color_id = color.get("ark_color_id")
            if color_id is None:
                complete = False
                continue
            color_id = int(color_id)
            option = color_options[region].setdefault(color_id, {"color": dict(color), "count": 0})
            option["count"] += 1
            values.append(color_id)
        if complete and len(values) == len(regions):
            existing.add(tuple(values))

    if any(not color_options[region] for region in regions):
        return []

    # Seed with direct offspring combinations, then add combinations assembled
    # from the complete set of founder colors across multiple generations.
    candidates = set()
    if allow_sexless:
        pool = list(creatures)
        pairs = ((pool[i], pool[j]) for i in range(len(pool)) for j in range(i + 1, len(pool)))
    else:
        males = [c for c in creatures if str(c.get("sex", "")).strip().lower() == "male"]
        females = [c for c in creatures if str(c.get("sex", "")).strip().lower() == "female"]
        pairs = ((male, female) for male in males for female in females)

    for first, second in pairs:
        choices = []
        for region in regions:
            a = _region_color(first, region).get("ark_color_id")
            b = _region_color(second, region).get("ark_color_id")
            if a is None or b is None:
                choices = []
                break
            choices.append((int(a),) if int(a) == int(b) else (int(a), int(b)))
        if not choices:
            continue
        for combo in product(*choices):
            if combo not in existing:
                candidates.add(combo)

    def combo_score(combo):
        counts = {}
        frequency = 0
        for region, color_id in zip(regions, combo):
            counts[color_id] = counts.get(color_id, 0) + 1
            frequency += color_options[region][color_id]["count"]
        return (-max(counts.values()), -frequency, combo)

    # Keep a diverse direct-offspring seed set, then add recombined targets
    # that may only become achievable after intermediate generations.
    candidates = set(sorted(candidates, key=combo_score)[:1200])
    ordered_options = []
    for region in regions:
        ranked = sorted(color_options[region].items(),
                        key=lambda item: (-item[1]["count"], item[0]))
        ordered_options.append([color_id for color_id, _ in ranked[:8]])
    product_limit = max(3000, int(limit) * 24)
    for combo in product(*ordered_options):
        if combo not in existing:
            candidates.add(tuple(combo))
        if len(candidates) >= product_limit:
            break

    candidate_list = sorted(candidates, key=combo_score)
    # Bound full planner searches tightly. Candidate generation is cheap after
    # the UI worker limits the founder pool; planner expansion is the expensive part.
    search_limit = min(len(candidate_list), max(24, int(limit)))
    ranked = []
    for combo in candidate_list[:search_limit]:
        targets = dict(zip(regions, combo))
        plan = plan_color_breeding(
            creatures, targets, max_generations=max_generations,
            states_per_mask=2, allow_sexless=allow_sexless
        )
        if plan is None:
            continue
        colors = {
            str(region): dict(color_options[region][color_id]["color"])
            for region, color_id in zip(regions, combo)
        }
        counts = {}
        for color_id in combo:
            counts[color_id] = counts.get(color_id, 0) + 1
        dominant_id, dominant_count = min(counts.items(), key=lambda item: (-item[1], item[0]))
        final_step = plan["steps"][-1]
        ranked.append({
            "combo": targets, "colors": colors,
            "male": final_step["male"], "female": final_step["female"],
            "probability": plan["probability"], "generations": plan["generations"],
            "plan": plan, "steps": plan["steps"],
            "dominant_color_id": dominant_id, "dominant_count": dominant_count,
            "region_count": len(regions), "solid_ratio": dominant_count / len(regions),
        })

    ranked.sort(key=lambda item: (
        -item["dominant_count"], -item["solid_ratio"], -item["probability"],
        item["generations"], tuple(item["combo"][region] for region in regions)
    ))
    return ranked[:max(1, int(limit))]
