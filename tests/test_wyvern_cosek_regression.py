from better_breeding.ark_export import parse_export, _ark_color_definitions


WYVERN_EXPORT = """[Dino Data]
DinoID1=126101747
DinoID2=475849398
DinoClass=/Game/ScorchedEarth/Dinos/Wyvern/Wyvern_Character_BP_Fire.Wyvern_Character_BP_Fire_C
DinoNameTag=Wyvern
bIsFemale=False
bNeutered=False
TamerString=GTX 1050 4GB enjoyers
TamedName=cosek
ImprinterName=Giesela
RandomMutationsMale=0
RandomMutationsFemale=0
BabyAge=1
CharacterLevel=377
DinoImprintingQuality=1

[Colorization]
ColorSet[0]=(R=0.033105,G=0.132868,B=0.000000,A=1.000000)
ColorSet[1]=(R=0.035601,G=0.814847,B=0.238398,A=0.000000)
ColorSet[2]=(R=0.035601,G=0.814847,B=0.238398,A=0.000000)
ColorSet[3]=(R=0.035601,G=0.814847,B=0.238398,A=0.000000)
ColorSet[4]=(R=0.002428,G=0.088656,B=0.124772,A=0.000000)
ColorSet[5]=(R=1.000000,G=0.462179,B=0.150000,A=0.000000)

[Max Character Status Values]
Health=1355.2616
Stamina=1134
Torpidity=17470.0996
Oxygen=150
Food=2160
Water=120.000008
Temperature=0
Weight=698.880005
Melee Damage=34.484005
Movement Speed=0
Fortitude=0
Crafting Skill=0

[Dino Ancestry]
DinoAncestorsCount=0
DinoAncestorsMale=0
"""


def test_cosek_wyvern_keeps_other_points_when_health_formula_mismatches():
    creature = parse_export(WYVERN_EXPORT)
    assert creature.stat_point_pool == 318
    assert creature.stat_point_status == "partial"
    assert "Health" in creature.stat_point_message
    assert "Health" not in creature.stat_points
    assert "Health" not in creature.domestic_points
    assert creature.stat_points or creature.stat_point_ranges
    assert "Stamina" in creature.stat_point_ranges
    assert "Melee Damage" in creature.stat_point_ranges


def test_asa_color_names_are_loaded_and_resolved_for_cosek_export():
    assert len(_ark_color_definitions()) == 227
    creature = parse_export(WYVERN_EXPORT)
    assert creature.colors[1]["ark_color_id"] == 84
    assert creature.colors[1]["ark_color_name"] == "Mint"
    assert creature.colors[4]["ark_color_id"] == 93
    assert creature.colors[4]["ark_color_name"] == "MediumTeal"
    assert creature.colors[5]["ark_color_id"] == 10
    assert creature.colors[5]["ark_color_name"] == "Light Orange"
