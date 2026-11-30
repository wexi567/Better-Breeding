from pathlib import Path


def test_ark_smart_breeding_extraction_sources_are_vendored_with_license():
    root = Path(__file__).resolve().parents[1] / "third_party" / "ark_smart_breeding"
    required = (
        "Extraction.cs",
        "Stats.cs",
        "StatResult.cs",
        "ValueMinMax.cs",
        "SpeciesStat.cs",
        "Troodonism.cs",
        "LICENSE",
        "README.md",
    )
    for filename in required:
        assert (root / filename).is_file(), f"Missing vendored ASB file: {filename}"

    license_text = (root / "LICENSE").read_text(encoding="utf-8-sig")
    assert "The MIT License" in license_text
    assert "Copyright (c) 2015 cadon" in license_text
