"""Species-aware inverse stat allocation for ARK: Survival Ascended exports.

Uses the MIT-licensed species values bundled in species_stats_asa.json.
The extractor only reports exact allocations when the exported values and
creature level produce a consistent, unique solution.
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

STAT_KEYS = [
    "Health", "Stamina", "Torpidity", "Oxygen", "Food", "Water",
    "Temperature", "Weight", "Melee Damage", "Movement Speed",
    "Fortitude", "Crafting Skill",
]
IMPRINT_DEFAULT = [0.2, 0.0, 0.2, 0.0, 0.2, 0.2, 0.0, 0.2, 0.2, 0.2, 0.0, 0.0]


@lru_cache(maxsize=1)
def _species_by_blueprint():
    path = Path(__file__).with_name("species_stats_asa.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {entry["blueprintPath"].casefold(): entry for entry in data.get("species", []) if entry.get("blueprintPath")}


def _normal_blueprint(value: str) -> str:
    value = (value or "").strip()
    return re.sub(r"_C$", "", value)


def _float_tolerance(value: float) -> float:
    """Tolerance matching ASB's high-precision export handling."""
    try:
        packed = struct.pack("<f", float(value))
        single = struct.unpack("<f", packed)[0]
        bits = struct.unpack("<I", packed)[0]
        next_single = struct.unpack("<f", struct.pack("<I", bits + 1))[0]
        ulp = abs(next_single - single)
        return max(0.001, ulp * 20.0)
    except (OverflowError, ValueError, struct.error):
        return max(0.001, abs(value) * 1e-6)


def _profile(creature):
    blueprint = _normal_blueprint(getattr(creature, "species_path", ""))
    return _species_by_blueprint().get(blueprint.casefold())


def _stat_value(creature, index):
    value = creature.stats.get(STAT_KEYS[index])
    if value is None:
        return None
    # Export files store percentage stats as the bonus (e.g. 4.31 for 431%).
    # Melee and movement are exported as bonuses; crafting skill is not a percentage stat.
    return float(value) + (1.0 if index in (8, 9) else 0.0)


def _multipliers(index, profile=None):
    # Official/default ASA server settings used by ARK Smart Breeding.
    idm = 0.2 if index == 0 else 0.17 if index == 8 else 1.0
    tam = 0.14 if index in (0, 8) else 1.0
    tmm = 0.44 if index in (0, 8) else 1.0
    overrides = (profile or {}).get("statTamedAddMultiplier") or {}
    tam = float(overrides.get(str(index), overrides.get(index, tam)))
    return idm, tam, tmm


def _calculate(profile, index, wild, domestic, imprint, te=1.0):
    raw_stats = profile.get("fullStatsRaw") or []
    if index >= len(raw_stats) or raw_stats[index] is None:
        return None
    raw = raw_stats[index]
    raw = list(raw) + [0.0] * (5 - len(raw))
    base, inc_wild, inc_dom, add_raw, mult_raw = map(float, raw[:5])
    idm, tam, tmm = _multipliers(index, profile)
    additive_levels = profile.get("statLevelUpsAdditive") or {}
    additive = bool(additive_levels.get(str(index), additive_levels.get(index, False)))
    imprint_values = profile.get("statImprintMult") or IMPRINT_DEFAULT
    imprint_stat = float(imprint_values[index]) if index < len(imprint_values) else 0.0
    # ASB's default extraction profile disables the imprint speed multiplier
    # unless the server's speed-leveling option is explicitly enabled.
    if index == 9:
        imprint_stat = 0.0
    imprint_multiplier = 1.0 + imprint_stat * float(imprint)
    tbhm = float(profile.get("TamedBaseHealthMultiplier") or 1.0) if index == 0 else 1.0
    add_when_tamed = add_raw * tam
    affinity = mult_raw * tmm
    affinity_factor = 1.0 + (affinity * te if affinity >= 0 else affinity)
    wild_increase = wild * inc_wild
    domestic_increase = domestic * inc_dom * idm

    if additive:
        result = ((base + wild_increase) * tbhm * imprint_multiplier + add_when_tamed) * affinity_factor
        result += domestic_increase
    else:
        result = (base * (1.0 + wild_increase) * tbhm * imprint_multiplier + add_when_tamed)
        result *= affinity_factor * (1.0 + domestic_increase)

    caps = profile.get("statCaps") or {}
    cap = caps.get(str(index), caps.get(index))
    if cap is not None:
        result = min(result, float(cap))
    return result


def _wild_level_pool(creature, profile, imprint):
    torpor_index = 2
    raw_stats = profile.get("fullStatsRaw") or []
    if len(raw_stats) <= torpor_index or raw_stats[torpor_index] is None:
        return None, "Species profile has no torpor formula."
    raw = list(raw_stats[torpor_index]) + [0.0] * 5
    base, inc_wild, _, add_raw, mult_raw = map(float, raw[:5])
    if base <= 0 or inc_wild <= 0:
        return None, "Torpor cannot be used to determine the creature's wild-level pool."
    value = _stat_value(creature, torpor_index)
    if value is None or value <= 0:
        return None, "The export does not contain a usable torpor value."

    _, tam, tmm = _multipliers(torpor_index, profile)
    imprint_values = profile.get("statImprintMult") or IMPRINT_DEFAULT
    imprint_stat = float(imprint_values[torpor_index]) if torpor_index < len(imprint_values) else 0.0
    imprint_multiplier = 1.0 + imprint_stat * imprint
    add_when_tamed = add_raw * tam
    affinity_factor = 1.0 + mult_raw * tmm
    tbhm = 1.0
    unscaled = (value / affinity_factor - add_when_tamed) / (tbhm * imprint_multiplier * base)
    estimate = (unscaled - 1.0) / inc_wild
    candidates = []
    for total in range(max(0, round(estimate) - 2), max(0, round(estimate) + 3)):
        calculated = _calculate(profile, torpor_index, total, 0, imprint, 1.0)
        if calculated is not None and abs(calculated - value) <= _float_tolerance(value):
            candidates.append(total)
    if len(set(candidates)) != 1:
        return None, "Torpor does not resolve to one whole-number wild-level pool."
    return candidates[0], ""


def _reachable(candidates, target_wild, target_domestic):
    """Find exact allocations, or the fullest consistent partial allocation."""
    prefix = [{(0, 0)}]
    for choices in candidates:
        next_states = set()
        for wild_sum, dom_sum in prefix[-1]:
            for wild, dom in choices:
                w, d = wild_sum + wild, dom_sum + dom
                if w <= target_wild and d <= target_domestic:
                    next_states.add((w, d))
        prefix.append(next_states)

    final_states = prefix[-1]
    if (target_wild, target_domestic) in final_states:
        target_states = {(target_wild, target_domestic)}
    elif final_states:
        best_total = max(w + d for w, d in final_states)
        target_states = {(w, d) for w, d in final_states if w + d == best_total}
    else:
        return None

    suffix = [set() for _ in range(len(candidates) + 1)]
    suffix[-1] = {(0, 0)}
    for index in range(len(candidates) - 1, -1, -1):
        states = set()
        for wild_sum, dom_sum in suffix[index + 1]:
            for wild, dom in candidates[index]:
                w, d = wild_sum + wild, dom_sum + dom
                if w <= target_wild and d <= target_domestic:
                    states.add((w, d))
        suffix[index] = states

    possible = []
    for index, choices in enumerate(candidates):
        valid = set()
        for target_wild_used, target_dom_used in target_states:
            for prefix_wild, prefix_dom in prefix[index]:
                for wild, dom in choices:
                    remainder = (target_wild_used - prefix_wild - wild,
                                 target_dom_used - prefix_dom - dom)
                    if remainder in suffix[index + 1]:
                        valid.add((wild, dom))
        possible.append(valid)

    counts = {(0, 0): 1}
    for choices in candidates:
        updated = {}
        for (wild_sum, dom_sum), count in counts.items():
            for wild, dom in choices:
                key = (wild_sum + wild, dom_sum + dom)
                if key[0] <= target_wild and key[1] <= target_domestic:
                    updated[key] = min(2, updated.get(key, 0) + count)
        counts = updated
    solution_count = min(2, sum(counts.get(state, 0) for state in target_states))
    used_wild = [state[0] for state in target_states]
    used_domestic = [state[1] for state in target_states]
    return possible, solution_count, (min(used_wild), max(used_wild)), (min(used_domestic), max(used_domestic))


def _asb_bridge_path():
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "engine" / "AsbBridge.exe")
    root = Path(__file__).resolve().parents[2]
    candidates.append(root / "dist" / "app" / "engine" / "AsbBridge.exe")
    return next((path for path in candidates if path.is_file()), None)


def _infer_with_asb_bridge(creature):
    bridge = _asb_bridge_path()
    if bridge is None or not getattr(creature, "raw_text", ""):
        return None
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".ini", encoding="utf-8", delete=False) as handle:
            handle.write(creature.raw_text)
            temp_path = handle.name
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        completed = subprocess.run(
            [str(bridge), temp_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            creationflags=flags,
            check=False,
        )
        payload = json.loads(completed.stdout.strip().splitlines()[-1])
        if not payload.get("ok"):
            return {
                "status": "unavailable", "wild_points": {}, "domestic_points": {},
                "ranges": {}, "pool": None,
                "message": "ARK Smart Breeding engine: " + str(payload.get("error", "Unknown error")),
            }
        if not payload.get("validResults"):
            return {
                "status": "unavailable", "wild_points": {}, "domestic_points": {},
                "ranges": {}, "pool": None,
                "message": "ARK Smart Breeding found no valid level allocation for this export.",
                "engine": "ARK Smart Breeding",
            }
        wild_points, domestic_points, ranges, mutation_points = {}, {}, {}, {}
        unresolved = []
        for stat in payload.get("stats", []):
            name = stat.get("name", "Unknown")
            if name == "Torpidity":
                continue
            selected = stat.get("selected")
            candidates = {
                (int(item["wild"]), int(item["domestic"]))
                for item in stat.get("candidates", [])
            }
            if selected is not None:
                # The desktop ASB extractor displays its chosen candidate (the
                # possibility nearest the mean wild level), even when alternatives
                # remain. Preserve the alternatives only as diagnostic metadata.
                mutation_points[name] = int(selected.get("mutation", 0))
                wild_points[name] = int(selected["wild"]) + mutation_points[name]
                domestic_points[name] = int(selected["domestic"])
            elif len(candidates) == 1:
                wild, domestic = next(iter(candidates))
                wild_points[name] = wild
                domestic_points[name] = domestic
            elif len(candidates) > 1:
                wild_values = [item[0] for item in candidates]
                domestic_values = [item[1] for item in candidates]
                ranges[name] = {
                    "wild": [min(wild_values), max(wild_values)],
                    "domestic": [min(domestic_values), max(domestic_values)],
                }
            elif stat.get("value", 0) > 0 and name not in ("Torpidity", "Temperature", "Water", "Fortitude", "Crafting Skill"):
                unresolved.append(name)
        if unresolved:
            message = "ARK Smart Breeding could not resolve: " + ", ".join(unresolved) + "."
        elif payload.get("uniqueResults"):
            message = "Unique allocation calculated by ARK Smart Breeding."
        elif payload.get("validResults"):
            message = "Possible allocations calculated by ARK Smart Breeding."
        else:
            message = "ARK Smart Breeding found no fully valid allocation."
        if payload.get("inferredRemainder"):
            message += " One unresolved stat was recovered from the remaining wild/domestic level pools."
        return {
            "status": "exact" if payload.get("uniqueResults") else "ambiguous" if payload.get("validResults") else "unavailable",
            "wild_points": wild_points, "domestic_points": domestic_points,
            "mutation_points": mutation_points, "ranges": ranges, "pool": payload.get("wildLevelSum"),
            "message": message,
            "engine": "ARK Smart Breeding",
        }
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, IndexError) as exc:
        return {
            "status": "unavailable", "wild_points": {}, "domestic_points": {},
            "ranges": {}, "pool": None,
            "message": "ARK Smart Breeding engine failed: " + str(exc),
        }
    finally:
        if temp_path:
            try:
                Path(temp_path).unlink(missing_ok=True)
            except OSError:
                pass


def _infer_stat_points_internal(creature):
    """Infer allocations from the bundled ASA species formulas."""
    if creature.stat_points:
        return {
            "status": "direct", "wild_points": dict(creature.stat_points),
            "domestic_points": {}, "ranges": {}, "pool": None, "message": "Read directly from export.",
        }
    profile = _profile(creature)
    if not profile:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": None, "message": "No matching ASA species stat profile for this blueprint."}

    ancestry = getattr(creature, "ancestry", {}) or {}
    try:
        has_ancestor_count = int(float(ancestry.get("DinoAncestorsCount", 0) or 0)) > 0
    except (TypeError, ValueError):
        has_ancestor_count = False
    parent_data = (ancestry.get("DinoAncestorsMale", "") or "").strip() not in ("", "0")
    is_bred = bool((getattr(creature, "imprinter", "") or "").strip()
                   or (creature.imprint is not None and creature.imprint > 0)
                   or (creature.baby_age is not None and float(creature.baby_age) > 0)
                   or has_ancestor_count or parent_data)
    if not is_bred:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": None, "message": "Taming effectiveness is not present in this export; exact points cannot be inferred safely."}
    if creature.level is None or creature.level < 2:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": None, "message": "Creature level is missing or invalid."}

    mutation_mult = profile.get("mutationMult") or [1.0] * 12
    if any(abs(float(value) - 1.0) > 1e-9 for value in mutation_mult):
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": None, "message": "This species has non-standard mutation scaling; a dedicated mutation solver is required."}

    imprint = max(0.0, float(creature.imprint or 0.0))
    wild_pool, error = _wild_level_pool(creature, profile, imprint)
    if wild_pool is None:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": None, "message": error}
    domestic_pool = int(creature.level) - 1 - wild_pool
    if domestic_pool < 0:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": wild_pool, "message": "The inferred wild-level pool exceeds the creature's total level."}

    skip_wild = int(profile.get("skipWildLevelStats", 512) or 0)
    displayed = int(profile.get("displayedStats", 927) or 0)
    raw_stats = profile.get("fullStatsRaw") or []
    names, candidates, unresolved = [], [], []
    for index, name in enumerate(STAT_KEYS):
        if index == 2:
            continue  # Torpidity determines the total wild pool; it is not an allocated stat.
        raw = raw_stats[index] if index < len(raw_stats) else None
        value = _stat_value(creature, index)
        if raw is None or not (displayed & (1 << index)):
            continue
        if value is None:
            return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                    "pool": wild_pool, "message": f"The export is missing the active {name} stat value."}
        if value <= 0:
            return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                    "pool": wild_pool, "message": f"The exported {name} value is missing or invalid."}

        raw = list(raw) + [0.0] * 5
        inc_wild, inc_dom = float(raw[1]), float(raw[2])
        # skipWildLevelStats is a bitmask of stats that cannot receive wild levels.
        can_wild = not bool(skip_wild & (1 << index)) and inc_wild > 0
        idm, _, _ = _multipliers(index)
        can_dom = inc_dom > 0
        wild_options = range(wild_pool + 1) if can_wild else (0,)
        domestic_options = range(domestic_pool + 1) if can_dom else (0,)
        tolerance = _float_tolerance(value)
        choices = []
        # First use the exact exported imprint value. Only fall back to ASB's
        # rounded-imprint interval when that stat has no exact candidate; this
        # avoids making otherwise unique exports ambiguous unnecessarily.
        for wild in wild_options:
            for domestic in domestic_options:
                calculated = _calculate(profile, index, wild, domestic, imprint, 1.0)
                if calculated is not None and abs(calculated - value) <= tolerance:
                    choices.append((wild, domestic))
        if not choices and imprint > 0:
            imprint_low = max(0.0, imprint - 0.005)
            imprint_high = imprint + 0.005
            for wild in wild_options:
                for domestic in domestic_options:
                    low_value = _calculate(profile, index, wild, domestic, imprint_low, 1.0)
                    high_value = _calculate(profile, index, wild, domestic, imprint_high, 1.0)
                    if low_value is None or high_value is None:
                        continue
                    calculated_low, calculated_high = sorted((low_value, high_value))
                    if calculated_low - tolerance <= value <= calculated_high + tolerance:
                        choices.append((wild, domestic))
        if not choices:
            unresolved.append(name)
            continue
        names.append(name)
        candidates.append(choices)

    if not candidates:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": wild_pool,
                "message": "No exported stat matches the active ASA species formulas. Unresolved: " + ", ".join(unresolved)}

    # If any formula is unresolved, do not force the remaining stats to consume
    # the entire level pool. That would silently assign the missing stat's levels
    # to other stats. Report only per-stat possibilities and keep pool totals open.
    if unresolved:
        wild_points, domestic_points, ranges = {}, {}, {}
        for name, options in zip(names, candidates):
            unique = set(options)
            if len(unique) == 1:
                wild, domestic = next(iter(unique))
                wild_points[name] = wild
                domestic_points[name] = domestic
            else:
                wild_values = [option[0] for option in unique]
                domestic_values = [option[1] for option in unique]
                ranges[name] = {
                    "wild": [min(wild_values), max(wild_values)],
                    "domestic": [min(domestic_values), max(domestic_values)],
                }
        return {
            "status": "partial", "wild_points": wild_points, "domestic_points": domestic_points,
            "ranges": ranges, "pool": wild_pool,
            "unallocated_points": {
                "wild": [0, wild_pool], "domestic": [0, domestic_pool],
            },
            "message": ("Some stat formulas could not be matched (" + ", ".join(unresolved) +
                        "). Other stats show independent possibilities; total allocation is not constrained."),
        }

    solved = _reachable(candidates, wild_pool, domestic_pool)
    if solved is None:
        return {"status": "unavailable", "wild_points": {}, "domestic_points": {}, "ranges": {},
                "pool": wild_pool,
                "message": "No consistent stat-point allocation could be recovered from the exported values."}
    possible, solution_count, used_wild, used_domestic = solved
    wild_points, domestic_points, ranges = {}, {}, {}
    ambiguous = False
    for name, options in zip(names, possible):
        wild_values = [value[0] for value in options]
        domestic_values = [value[1] for value in options]
        if len(options) == 1:
            wild_points[name] = next(iter(options))[0]
            domestic_points[name] = next(iter(options))[1]
        else:
            ambiguous = True
            ranges[name] = {
                "wild": [min(wild_values), max(wild_values)],
                "domestic": [min(domestic_values), max(domestic_values)],
            }
    partial = used_wild != (wild_pool, wild_pool) or used_domestic != (domestic_pool, domestic_pool)
    status = "partial" if partial else "ambiguous" if ambiguous or solution_count != 1 else "exact"
    unallocated = {
        "wild": [wild_pool - used_wild[1], wild_pool - used_wild[0]],
        "domestic": [domestic_pool - used_domestic[1], domestic_pool - used_domestic[0]],
    }
    if status == "exact":
        message = "Unique allocation found."
    elif status == "partial":
        message = (f"Partial allocation: {unallocated['wild'][0]}–{unallocated['wild'][1]} wild and "
                   f"{unallocated['domestic'][0]}–{unallocated['domestic'][1]} domestic levels remain unassigned.")
    else:
        message = "More than one allocation matches the exported values."
    if unresolved:
        message += " Unresolved formula(s): " + ", ".join(unresolved) + "."
    return {
        "status": status, "wild_points": wild_points, "domestic_points": domestic_points,
        "ranges": ranges, "pool": wild_pool, "unallocated_points": unallocated,
        "message": message,
    }



def infer_stat_points(creature):
    """Prefer the bundled ARK Smart Breeding solver over raw allocation arrays.

    NumberOfLevelUpPoints in Dino Data is not a complete wild/domestic solution
    for every export. Run ASB first so it can resolve both pools and preserve
    multiple valid candidates. Raw export values remain a fallback only when
    ASB is unavailable and the local solver cannot infer the allocation.
    """
    asb_result = _infer_with_asb_bridge(creature)
    if asb_result is not None:
        # A valid upstream result, including a non-unique one, is authoritative.
        if asb_result.get("status") in ("exact", "partial", "ambiguous"):
            return asb_result
        # If ASB recognized the species but rejected every allocation, do not
        # silently contradict it with the secondary solver.
        if asb_result.get("engine") == "ARK Smart Breeding":
            return asb_result

    return _infer_stat_points_internal(creature)
