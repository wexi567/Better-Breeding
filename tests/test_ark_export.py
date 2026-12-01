import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from better_breeding.ark_export import parse_export, get_active_color_regions
from better_breeding import stat_extractor
from better_breeding.database import CreatureDatabase
from better_breeding.portraits import render_portrait
from better_breeding.species_images import choose_image_name
from better_breeding.watcher import ExportWatcher
from PySide6.QtCore import QCoreApplication
from PIL import Image

SAMPLE = """[Dino Data]
DinoID1=102969132
DinoID2=223517667
DinoClass=/Game/PrimalEarth/Dinos/Ptero/Ptero_Character_BP.Ptero_Character_BP_C
DinoNameTag=Ptera
bIsFemale=True
bNeutered=False
TamerString=Human
TamedName=Test Ptera
ImprinterName=Breeder
RandomMutationsMale=1
RandomMutationsFemale=2
BabyAge=1.000000
CharacterLevel=45
DinoImprintingQuality=0.75
NumberOfLevelUpPoints[0]=12
NumberOfLevelUpPoints[1]=8
NumberOfLevelUpPoints[8]=34

[Colorization]
ColorSet[0]=(R=0.040000,G=0.040000,B=0.040000,A=0.000000)
ColorSet[1]=(R=1.000000,G=0.475000,B=0.300000,A=0.000000)

[Max Character Status Values]
Health=416.049988
Stamina=195.000000
Torpidity=437.299988
Oxygen=360.000000
food=2484.000000
Water=100.000000
Temperature=0.000000
Weight=122.400002
Melee Damage=1.485000
Movement Speed=0.350000
Fortitude=0.000000
Crafting Skill=0.000000

[Dino Ancestry]
DinoAncestorsCount=2
DinoAncestorsMale=0
"""

REX_EXPORT = """;METADATA=(Diff=true, UseCommands=true)

[Dino Data]
DinoID1=336448009
DinoID2=57348529
DinoClass=/Game/PrimalEarth/Dinos/Rex/Rex_Character_BP.Rex_Character_BP_C
DinoNameTag=Rex
bIsFemale=False
bNeutered=False
TamerString=GTX 1050 4GB enjoyers
TamedName=
ImprinterName=Eric Extintion
RandomMutationsMale=0
RandomMutationsFemale=0
BabyAge=1
CharacterLevel=204
DinoImprintingQuality=1

[Colorization]
ColorSet[0]=(R=0.005000,G=0.005000,B=0.005000,A=0.000000)

[Max Character Status Values]
Health=45604.6523
Stamina=1428
Torpidity=17484.502
Oxygen=150
Food=3600.00024
Water=120.000008
Temperature=0
Weight=1008.00006
Melee Damage=4.31058121
Movement Speed=0
Fortitude=0
Crafting Skill=0

[Dino Ancestry]
DinoAncestorsCount=0
DinoAncestorsMale=0
"""

def test_parse_export():
    dino = parse_export(SAMPLE, "ptera.ini")
    assert dino.species == "Ptera"
    assert dino.name == "Test Ptera"
    assert dino.level == 45
    assert dino.sex == "Female"
    assert dino.neutered is False
    assert dino.stats["Health"] > 416
    assert dino.stats["Food"] == 2484
    assert dino.stat_points["Health"] == 12
    assert dino.stat_points["Stamina"] == 8
    assert dino.stat_points["Melee Damage"] == 34
    assert dino.colors[1]["hex"] == "#FFB795"
    assert dino.colors[1]["linear_rgba"][:3] == [1.0, 0.475, 0.3]
    assert dino.colors[1]["ark_color_id"] == 21
    assert dino.colors[1]["ark_color_name"] == "Dino Light Orange"
    assert dino.colors[1]["ark_color_exact"] is True
    assert dino.mutations_male == 1
    assert dino.ancestry["DinoAncestorsCount"] == "2"

def test_bred_rex_allocation_is_inferred_from_real_export():
    dino = parse_export(REX_EXPORT, "rex.ini")
    assert dino.stat_point_status == "exact"
    assert dino.stat_point_pool == 140
    assert dino.stat_points == {
        "Health": 47,
        "Stamina": 24,
        "Oxygen": 0,
        "Food": 0,
        "Weight": 34,
        "Melee Damage": 35,
        "Movement Speed": 0,
    }
    assert dino.domestic_points == {
        "Health": 43,
        "Stamina": 0,
        "Oxygen": 0,
        "Food": 0,
        "Weight": 0,
        "Melee Damage": 20,
        "Movement Speed": 0,
    }



def test_asb_result_takes_precedence_over_raw_dino_level_point_array(monkeypatch):
    dino = parse_export(REAL_REX_262, "wyvern-asb-precedence.ini")
    # Simulate NumberOfLevelUpPoints being populated in the export. It must not
    # short-circuit the canonical ASB wild/domestic solver.
    dino.stat_points = {"Health": 999, "Melee Damage": 999}
    asb_result = {
        "status": "exact",
        "wild_points": {"Health": 2, "Stamina": 40, "Weight": 20, "Melee Damage": 256},
        "domestic_points": {"Health": 3, "Stamina": 4, "Weight": 1, "Melee Damage": 50},
        "ranges": {},
        "pool": 318,
        "message": "Unique allocation calculated by ARK Smart Breeding.",
        "engine": "ARK Smart Breeding",
    }
    monkeypatch.setattr(stat_extractor, "_infer_with_asb_bridge", lambda creature: asb_result)
    result = stat_extractor.infer_stat_points(dino)
    assert result is asb_result
    assert sum(result["wild_points"].values()) == 318
    assert sum(result["domestic_points"].values()) == 58


def test_valid_asb_partial_result_is_not_replaced_by_incomplete_local_result(monkeypatch):
    dino = parse_export(REX_EXPORT, "rex-asb-precedence.ini")
    dino.stat_points = {}
    asb_result = {
        "status": "partial",
        "wild_points": {"Health": 47, "Oxygen": 0},
        "domestic_points": {"Health": 43, "Oxygen": 0},
        "ranges": {"Melee Damage": {"wild": [35, 36], "domestic": [20, 21]}},
        "pool": 140,
        "message": "Possible allocations calculated by ARK Smart Breeding.",
        "engine": "ARK Smart Breeding",
    }
    local_result = {
        "status": "partial",
        "wild_points": {"Health": 47},
        "domestic_points": {"Health": 43},
        "ranges": {},
        "pool": 140,
        "message": "Some local formulas could not be matched.",
    }
    monkeypatch.setattr(stat_extractor, "_infer_with_asb_bridge", lambda creature: asb_result)
    monkeypatch.setattr(stat_extractor, "_infer_stat_points_internal", lambda creature: local_result)
    result = stat_extractor.infer_stat_points(dino)
    assert result is asb_result
    assert result["ranges"]["Melee Damage"] == {"wild": [35, 36], "domestic": [20, 21]}


def test_valid_non_unique_asb_result_is_reported_as_ambiguous(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace

    bridge = tmp_path / "AsbBridge.exe"
    bridge.write_bytes(b"test")
    payload = {
        "ok": True,
        "validResults": True,
        "uniqueResults": False,
        "wildLevelSum": 100,
        "stats": [{
            "name": "Health",
            "value": 1000,
            "candidates": [
                {"wild": 20, "domestic": 2},
                {"wild": 21, "domestic": 1},
            ],
        }],
    }
    monkeypatch.setattr(stat_extractor, "_asb_bridge_path", lambda: bridge)
    monkeypatch.setattr(
        stat_extractor.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout=json.dumps(payload), returncode=0
        ),
    )
    creature = SimpleNamespace(raw_text="[Dino Data]\nCharacterLevel=103")
    result = stat_extractor._infer_with_asb_bridge(creature)
    assert result["status"] == "ambiguous"
    assert result["ranges"]["Health"] == {
        "wild": [20, 21], "domestic": [1, 2]
    }


def test_non_bred_export_does_not_guess_without_taming_effectiveness():
    raw = REX_EXPORT.replace("ImprinterName=Eric Extintion", "ImprinterName=").replace(
        "DinoImprintingQuality=1", "DinoImprintingQuality=0"
    ).replace("BabyAge=1", "BabyAge=0")
    dino = parse_export(raw, "wild-tamed-rex.ini")
    assert dino.stat_point_status == "unavailable"
    assert not dino.stat_points
    assert "Taming effectiveness" in dino.stat_point_message


def test_species_image_lookup_is_exact_and_does_not_confuse_prefixes():
    names = [
        "Rex_ASA.png", "Rex_ASA_m.png",
        "Raptor_ASA.png", "Raptor_ASA_m.png",
        "Megaraptor_ASA.png", "Megaraptor_ASA_m.png",
    ]
    assert choose_image_name(names, "Raptor", "Raptor", "/Game/Dinos/Raptor_Character_BP.Raptor_Character_BP_C") == "Raptor_ASA.png"
    assert choose_image_name(names, "Rex", "Rex", "/Game/Dinos/Rex_Character_BP.Rex_Character_BP_C") == "Rex_ASA.png"
    assert choose_image_name(names, "Megalosaurus", "Megalosaurus", "/Game/Dinos/Megalosaurus_Character_BP.Megalosaurus_Character_BP_C") is None


def test_rejects_non_ark_ini():
    try:
        parse_export("[Other]\nName=Not a dino")
    except ValueError as exc:
        assert "Not an ARK export" in str(exc)
    else:
        raise AssertionError("Non-ARK INI should be rejected")

def test_database_persists_and_deduplicates(tmp_path):
    creature = parse_export(SAMPLE, "ptera.ini")
    db_path = tmp_path / "creatures.db"
    db = CreatureDatabase(db_path)
    creature_id, changed = db.upsert(creature, "ptera.ini")
    assert changed is True
    second = CreatureDatabase(db_path)
    assert second.count() == 1
    assert second.get(creature_id)["species"] == "Ptera"
    _, changed_again = second.upsert(creature, "ptera.ini")
    assert changed_again is False

def test_database_updates_same_identity(tmp_path):
    db = CreatureDatabase(tmp_path / "creatures.db")
    first = parse_export(SAMPLE, "ptera.ini")
    db.upsert(first, "ptera.ini")
    updated = parse_export(SAMPLE.replace("CharacterLevel=45", "CharacterLevel=46"), "ptera.ini")
    creature_id, changed = db.upsert(updated, "ptera.ini")
    assert changed is True
    assert db.count() == 1
    assert db.get(creature_id)["level"] == 46

def test_missing_ids_do_not_collide(tmp_path):
    db = CreatureDatabase(tmp_path / "creatures.db")
    no_ids = SAMPLE.replace("DinoID1=102969132\n", "").replace("DinoID2=223517667\n", "")
    first = parse_export(no_ids, "first.ini")
    second = parse_export(no_ids.replace("TamedName=Test Ptera", "TamedName=Other Ptera"), "second.ini")
    db.upsert(first, "first.ini")
    db.upsert(second, "second.ini")
    assert db.count() == 2

def test_watcher_waits_for_stable_file_and_set_folder_does_not_scan(tmp_path):
    app = QCoreApplication.instance() or QCoreApplication([])
    folder = tmp_path / "exports"
    folder.mkdir()
    export = folder / "creature.ini"
    export.write_text(SAMPLE, encoding="utf-8")
    watcher = ExportWatcher(folder, interval_ms=100000)
    found = []
    watcher.discovered.connect(found.append)
    watcher.scan()  # Existing files form the initial baseline.
    assert found == []
    watcher.scan()
    assert found == []
    new_export = folder / "new-creature.ini"
    new_export.write_text(SAMPLE, encoding="utf-8")
    watcher.scan()
    assert found == []
    watcher.scan()
    assert found == [str(new_export.resolve())]
    watcher.scan()
    assert len(found) == 1
    new_folder = tmp_path / "other"
    new_folder.mkdir()
    (new_folder / "existing.ini").write_text(SAMPLE, encoding="utf-8")
    watcher.set_folder(new_folder)
    assert len(found) == 1
    watcher.scan()  # Baseline the newly selected folder.
    assert len(found) == 1
    another = new_folder / "new.ini"
    another.write_text(SAMPLE, encoding="utf-8")
    watcher.scan()
    assert len(found) == 1
    watcher.scan()
    assert len(found) == 2
    watcher.stop()
    del app

def test_portrait_renderer_applies_region_zero_mask(tmp_path):
    base = Image.new("RGBA", (4, 2), (128, 128, 128, 255))
    mask = Image.new("RGB", (4, 2), (0, 0, 0))
    for x in range(2):
        for y in range(2):
            mask.putpixel((x, y), (255, 0, 0))
    base_path, mask_path = tmp_path / "base.png", tmp_path / "mask.png"
    base.save(base_path)
    mask.save(mask_path)
    result = render_portrait(base_path, mask_path, {0: {"rgba": [1.0, 0.0, 0.0, 1.0]}})
    assert result.getpixel((0, 0)) == (128, 0, 0, 255)
    assert result.getpixel((3, 0)) == (128, 128, 128, 255)


CARCHA_EXPORT = """[Dino Data]
DinoClass=/Game/PrimalEarth/Dinos/Carcharodontosaurus/Carcha_Character_BP.Carcha_Character_BP_C
DinoNameTag=Carcha
ImprinterName=wanglin
BabyAge=1
CharacterLevel=434
DinoImprintingQuality=0
[Max Character Status Values]
Health=16000
Stamina=552
Torpidity=135960
Oxygen=150
Food=4000
Water=100
Temperature=0
Weight=1222
Melee Damage=24.0540504
Movement Speed=0
Fortitude=0
Crafting Skill=0
[Dino Ancestry]
DinoAncestorsCount=0
DinoAncestorsMale=0
"""

def test_carcha_export_uses_species_health_taming_additive_and_recovers_partial_points():
    dino = parse_export(CARCHA_EXPORT, "carcha.ini")
    assert dino.stat_point_pool == 361
    assert dino.stat_point_status == "partial"
    assert dino.stat_points.get("Health") == 0
    assert dino.domestic_points.get("Health") == 0
    assert "Health does not match" not in dino.stat_point_message
    assert dino.stats["Melee Damage"] + 1 == 25.0540504
    assert dino.stat_point_unallocated["wild"][0] >= 0
    assert dino.stat_point_unallocated["domestic"][0] >= 0

def test_carcha_image_uses_blueprint_profile_display_name():
    names = ["Carcharodontosaurus_ASA.png", "Carcharodontosaurus_ASA_m.png"]
    assert choose_image_name(names, "Carcha", "Carcha", "/Game/PrimalEarth/Dinos/Carcharodontosaurus/Carcha_Character_BP.Carcha_Character_BP_C") == "Carcharodontosaurus_ASA.png"

def test_percentage_stat_conversion_does_not_change_fortitude():
    from better_breeding.stat_extractor import _stat_value
    dino = parse_export(CARCHA_EXPORT, "carcha.ini")
    assert _stat_value(dino, 8) == 25.0540504
    assert _stat_value(dino, 10) == 0.0



REAL_REX_262 = """[Dino Data]
DinoID1=373477418
DinoID2=395597215
DinoClass=/Game/PrimalEarth/Dinos/Rex/Rex_Character_BP.Rex_Character_BP_C
DinoNameTag=Rex
bIsFemale=False
bNeutered=False
TamerString=GTX 1050 4GB enjoyers
TamedName=
ImprinterName=Humano
RandomMutationsMale=0
RandomMutationsFemale=0
BabyAge=1
CharacterLevel=262
DinoImprintingQuality=1
[Max Character Status Values]
Health=44122.0234
Stamina=1428
Torpidity=23957.3008
Oxygen=570
Food=14400.001
Water=120.000008
Temperature=0
Weight=1008.00006
Melee Damage=4.44532728
Movement Speed=0
Fortitude=0
Crafting Skill=0
[Dino Ancestry]
DinoAncestorsCount=0
DinoAncestorsMale=0
"""

def test_pyromane_blueprint_is_present_in_current_asa_species_profiles():
    from types import SimpleNamespace
    creature = SimpleNamespace(
        species_path="/Game/ASA/Dinos/FireLion/FireLion_Character_BP.FireLion_Character_BP"
    )
    profile = stat_extractor._profile(creature)
    assert profile is not None
    assert profile["name"] == "Pyromane"


def test_real_rex_262_recovers_unique_allocation_and_does_not_assign_wild_speed():
    dino = parse_export(REAL_REX_262, "rex-262.ini")
    assert dino.stat_point_pool == 198
    assert dino.stat_point_status == "exact"
    assert dino.stat_points == {
        "Health": 47,
        "Stamina": 24,
        "Oxygen": 28,
        "Food": 30,
        "Weight": 34,
        "Melee Damage": 35,
        "Movement Speed": 0,
    }
    assert dino.domestic_points == {
        "Health": 41,
        "Stamina": 0,
        "Oxygen": 0,
        "Food": 0,
        "Weight": 0,
        "Melee Damage": 22,
        "Movement Speed": 0,
    }

def test_species_image_lookup_falls_back_to_exact_plain_pair():
    names = ["Direwolf.png", "Direwolf_m.png", "Direwolf_ASA.png", "Direwolf_ASA_m.png"]
    assert choose_image_name(names, "Direwolf", "Direwolf", "/Game/Dinos/Direwolf_Character_BP.Direwolf_Character_BP_C") == "Direwolf_ASA.png"
    names = ["Direwolf.png", "Direwolf_m.png"]
    assert choose_image_name(names, "Direwolf", "Direwolf", "/Game/Dinos/Direwolf_Character_BP.Direwolf_Character_BP_C") == "Direwolf.png"



def test_asb_single_missing_stat_uses_reported_remaining_pool_allocation(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace

    bridge = tmp_path / "AsbBridge.exe"
    bridge.write_bytes(b"test")
    payload = {
        "ok": True,
        "validResults": True,
        "uniqueResults": True,
        "inferredRemainder": True,
        "wildLevelSum": 100,
        "stats": [
            {
                "name": "Health",
                "value": 1000,
                "selected": {"wild": 70, "mutation": 0, "domestic": 3},
                "candidates": [{"wild": 70, "mutation": 0, "domestic": 3}],
            },
            {
                "name": "Food",
                "value": 0,
                "selected": {"wild": 28, "mutation": 2, "domestic": 7},
                "candidates": [{"wild": -1, "mutation": 0, "domestic": 0}],
            },
        ],
    }
    monkeypatch.setattr(stat_extractor, "_asb_bridge_path", lambda: bridge)
    monkeypatch.setattr(
        stat_extractor.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout=json.dumps(payload), returncode=0
        ),
    )
    result = stat_extractor._infer_with_asb_bridge(
        SimpleNamespace(raw_text="[Dino Data]\nCharacterLevel=101")
    )
    assert result["status"] == "exact"
    assert result["wild_points"] == {"Health": 70, "Food": 30}
    assert result["mutation_points"] == {"Health": 0, "Food": 2}
    assert result["domestic_points"] == {"Health": 3, "Food": 7}
    assert "remaining wild/domestic level pools" in result["message"]


def test_color_id_matching_uses_alpha_to_distinguish_duplicate_rgb_ids():
    from better_breeding.ark_export import parse_color
    classic = parse_color("(R=1.000000,G=0.000000,B=0.000000,A=0.000000)")
    dye = parse_color("(R=1.000000,G=0.000000,B=0.000000,A=1.000000)")
    albino = parse_color("(R=1.750000,G=1.750000,B=1.750000,A=0.000000)")
    assert classic["ark_color_id"] == 1
    assert dye["ark_color_id"] == 131
    assert albino["ark_color_id"] == 36
    assert classic["ark_color_exact"] is True
    assert dye["ark_color_exact"] is True
    assert albino["ark_color_exact"] is True


def test_color_region_parser_reads_ids_without_stat_solver():
    from better_breeding.ark_export import parse_color_regions
    colors = parse_color_regions(
        "[Colorization]\n"
        "ColorSet[0]=(R=1.000000,G=0.000000,B=0.000000,A=0.000000)\n"
        "ColorSet[1]=(R=1.000000,G=0.000000,B=0.000000,A=1.000000)"
    )
    assert colors[0]["ark_color_id"] == 1
    assert colors[1]["ark_color_id"] == 131



def test_species_color_regions_follow_upstream_asa_metadata():
    assert get_active_color_regions(
        "/Game/PrimalEarth/Dinos/Griffin/Griffin_Character_BP.Griffin_Character_BP_C",
        "Griffin",
    ) == [0, 4, 5]
    assert get_active_color_regions(
        "/Game/PrimalEarth/Dinos/Rex/Rex_Character_BP.Rex_Character_BP_C",
        "Rex",
    ) == [0, 1, 4, 5]
    assert get_active_color_regions(
        "/Game/ASA/Dinos/Maelizard/Maelizard_Character_BP.Maelizard_Character_BP_C",
        "Maelizard",
    ) == [0, 2, 3, 4, 5]


def test_unknown_species_keeps_all_color_regions_available():
    assert get_active_color_regions(
        "/Game/Mods/Unknown/Dino_Character_BP.Dino_Character_BP_C",
        "UnknownDino",
    ) is None


def test_parser_persists_per_stat_mutation_points(monkeypatch):
    allocation = {
        "status": "exact",
        "wild_points": {"Health": 72},
        "domestic_points": {"Health": 3},
        "mutation_points": {"Health": 2},
        "ranges": {},
        "pool": 72,
        "message": "Synthetic allocation with a mutation.",
        "engine": "ARK Smart Breeding",
    }
    monkeypatch.setattr(stat_extractor, "infer_stat_points", lambda creature: allocation)
    dino = parse_export(SAMPLE, "mutation-points.ini")
    assert dino.stat_points["Health"] == 72  # Legacy combined wild + mutation total.
    assert dino.stat_mutations == {"Health": 2}
    assert dino.to_dict()["stat_mutations"] == {"Health": 2}
