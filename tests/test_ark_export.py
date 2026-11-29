import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from better_breeding.ark_export import parse_export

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
CharacterLevel=45
DinoImprintingQuality=0.75

[Colorization]
ColorSet[0]=(R=0.040000,G=0.040000,B=0.040000,A=0.000000)
ColorSet[1]=(R=1.000000,G=0.475000,B=0.300000,A=0.000000)

[Max Character Status Values]
Health=416.049988
Stamina=195.000000
Melee Damage=1.485000

[Dino Ancestry]
DinoAncestorsCount=2
"""

def test_parse_export():
    dino = parse_export(SAMPLE, "ptera.ini")
    assert dino.species == "Ptera"
    assert dino.name == "Test Ptera"
    assert dino.level == 45
    assert dino.sex == "Female"
    assert dino.stats["Health"] > 416
    assert dino.colors[1]["hex"] == "#FF794C"
    assert dino.mutations_male == 1
