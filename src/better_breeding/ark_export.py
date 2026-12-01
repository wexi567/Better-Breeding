"""Parser for ARK Export Dino INI files."""
from __future__ import annotations
import configparser
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

STAT_KEYS = ["Health", "Stamina", "Torpidity", "Oxygen", "Food", "Water", "Temperature", "Weight", "Melee Damage", "Movement Speed", "Fortitude", "Crafting Skill"]
COLOR_RE = re.compile(r"\(\s*R\s*=\s*([\d.]+)\s*,\s*G\s*=\s*([\d.]+)\s*,\s*B\s*=\s*([\d.]+)\s*,\s*A\s*=\s*([\d.]+)\s*\)", re.I)

def number(value):
    try:
        return float(value.strip()) if value is not None else None
    except (ValueError, AttributeError):
        return None

def boolean(value):
    return None if value is None else value.strip().lower() in {"true", "1", "yes"}

@lru_cache(maxsize=1)
def _ark_color_definitions():
    # In a PyInstaller one-file build, data files live under _MEIPASS.
    # Resolve relative to the package first, then use the explicit bundle path.
    candidates = [Path(__file__).resolve().parent / "ark_colors_asa.json"]
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        candidates.append(Path(bundle_root) / "better_breeding" / "ark_colors_asa.json")
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            colors = data.get("colors", [])
            if colors:
                return colors
        except (OSError, ValueError, TypeError):
            continue
    return []



@lru_cache(maxsize=1)
def _ark_color_region_definitions():
    """Load species color-region metadata derived from upstream ARK Smart Breeding."""
    candidates = [Path(__file__).resolve().parent / "color_regions_asa.json"]
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        candidates.append(Path(bundle_root) / "better_breeding" / "color_regions_asa.json")
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("blueprints"):
                return data
        except (OSError, ValueError, TypeError):
            continue
    return {}


def _normalize_species_path(value: str) -> str:
    return re.sub(r"_C$", "", (value or "").strip(), flags=re.I).lower()


def _normalize_species_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def get_active_color_regions(
    species_path: str = "", species_tag: str = "", species_name: str = ""
) -> list[int] | None:
    """Return known visible color-region indexes; None means species metadata is unknown."""
    definitions = _ark_color_region_definitions()
    blueprints = definitions.get("blueprints", {})
    names = definitions.get("names", {})
    path_key = _normalize_species_path(species_path)
    if path_key and path_key in blueprints:
        return list(blueprints[path_key])
    for candidate in (species_tag, species_name):
        name_key = _normalize_species_name(candidate)
        if name_key and name_key in names:
            return list(names[name_key])
    return None


def parse_color(value):
    match = COLOR_RE.search(value)
    if not match:
        return None
    raw = [float(v) for v in match.groups()]
    # ColorSet stores linear RGBA, not just RGB. Alpha distinguishes several
    # ASA dye IDs that share the same visible RGB (for example 1 vs 131).
    # Keep HDR values such as Dino Albino (ID 36) intact for ID matching;
    # clamp only the display conversion to sRGB.
    linear_rgb = [max(0.0, min(1.0, v)) for v in raw[:3]]
    srgb = [12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055 for c in linear_rgb]
    alpha = max(0.0, min(1.0, raw[3]))
    rgba = [*srgb, alpha]
    rgb = [round(c * 255) for c in srgb]
    definitions = _ark_color_definitions()
    nearest = min(
        definitions,
        key=lambda item: sum((raw[i] - float(item["linear_rgba"][i])) ** 2 for i in range(4)),
        default=None,
    )
    result = {"rgba": rgba, "linear_rgba": raw, "hex": "#{:02X}{:02X}{:02X}".format(*rgb), "alpha": alpha}
    if nearest:
        distance = sum((raw[i] - float(nearest["linear_rgba"][i])) ** 2 for i in range(4)) ** 0.5
        result.update({
            "ark_color_id": int(nearest["id"]),
            "ark_color_name": nearest["name"],
            "ark_color_distance": distance,
            "ark_color_exact": distance <= 0.00001,
        })
    return result


@lru_cache(maxsize=1)
def get_ark_color_palette():
    """Return the complete ASA color palette as picker-ready color records."""
    palette = {}
    for definition in _ark_color_definitions():
        linear = definition.get("linear_rgba", [])
        if len(linear) < 3:
            continue
        rgb = []
        for channel in linear[:3]:
            value = max(0.0, min(1.0, float(channel)))
            srgb = 12.92 * value if value <= 0.0031308 else 1.055 * (value ** (1 / 2.4)) - 0.055
            rgb.append(round(srgb * 255))
        color_id = int(definition["id"])
        palette[color_id] = {
            "ark_color_id": color_id,
            "ark_color_name": str(definition.get("name") or f"Color {color_id}"),
            "hex": "#{:02X}{:02X}{:02X}".format(*rgb),
        }
    return palette

def parse_color_regions(text: str) -> dict[int, dict[str, Any]]:
    """Read only Colorization values without running the stat-allocation solver."""
    if not text or not text.strip():
        return {}
    ini = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=",), comment_prefixes=(";",))
    ini.optionxform = str
    try:
        ini.read_string(text.lstrip("\ufeff"))
    except configparser.Error:
        return {}
    section = next((name for name in ini.sections() if name.lower() == "colorization"), None)
    if section is None:
        return {}
    result = {}
    for key, value in ini.items(section):
        match = re.fullmatch(r"ColorSet\[(\d+)\]", key, re.I)
        if match:
            color = parse_color(value)
            if color:
                result[int(match.group(1))] = color
    return result


@dataclass
class CreatureExport:
    dino_id: str = ""
    dino_id_2: str = ""
    species_path: str = ""
    species_tag: str = ""
    name: str = ""
    female: bool | None = None
    neutered: bool | None = None
    tamer: str = ""
    imprinter: str = ""
    level: int | None = None
    imprint: float | None = None
    baby_age: float | None = None
    mutations_male: int = 0
    mutations_female: int = 0
    stats: dict[str, float] = field(default_factory=dict)
    stat_points: dict[str, int] = field(default_factory=dict)
    stat_mutations: dict[str, int] = field(default_factory=dict)
    domestic_points: dict[str, int] = field(default_factory=dict)
    stat_point_ranges: dict[str, dict[str, list[int]]] = field(default_factory=dict)
    stat_point_status: str = "unavailable"
    stat_point_message: str = ""
    stat_point_pool: int | None = None
    stat_point_unallocated: dict[str, list[int]] = field(default_factory=dict)
    colors: dict[int, dict[str, Any]] = field(default_factory=dict)
    ancestry: dict[str, Any] = field(default_factory=dict)
    extra: dict[str, dict[str, str]] = field(default_factory=dict)
    raw_text: str = ""

    @property
    def species(self):
        tag = self.species_tag or self.species_path.rsplit("/", 1)[-1]
        tag = tag.replace("_Character_BP_C", "").replace("_Character_BP", "")
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tag).strip() or "Unknown species"

    @property
    def sex(self):
        return "Female" if self.female else "Male" if self.female is False else "Unknown"

    @property
    def identity(self):
        return self.dino_id + "-" + self.dino_id_2 if self.dino_id or self.dino_id_2 else ""

    def to_dict(self):
        result = asdict(self)
        result["species"] = self.species
        result["sex"] = self.sex
        return result

def parse_export(text: str, source_name: str = "") -> CreatureExport:
    if not text or not text.strip():
        raise ValueError("The export file is empty.")
    ini = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=",), comment_prefixes=(";",))
    ini.optionxform = str
    try:
        ini.read_string(text.lstrip("\ufeff"))
    except configparser.Error as exc:
        raise ValueError(f"Could not parse ARK export INI: {exc}") from exc
    sections = {name.lower(): dict(ini.items(name)) for name in ini.sections()}
    def get(section, *keys, default=""):
        values = {k.lower(): v for k, v in sections.get(section, {}).items()}
        for key in keys:
            if key.lower() in values:
                return values[key.lower()]
        return default
    species_path = get("dino data", "DinoClass")
    species_tag = get("dino data", "DinoNameTag")
    if not species_path and not species_tag:
        raise ValueError("Not an ARK export: DinoClass/DinoNameTag is missing.")
    result = CreatureExport(
        dino_id=get("dino data", "DinoID1"), dino_id_2=get("dino data", "DinoID2"),
        species_path=species_path, species_tag=species_tag,
        name=get("dino data", "TamedName") or Path(source_name).stem,
        female=boolean(get("dino data", "bIsFemale", default=None)),
        neutered=boolean(get("dino data", "bNeutered", default=None)),
        tamer=get("dino data", "TamerString"), imprinter=get("dino data", "ImprinterName"),
        level=int(number(get("dino data", "CharacterLevel")) or 0) or None,
        imprint=number(get("dino data", "DinoImprintingQuality")),
        baby_age=number(get("dino data", "BabyAge")),
        mutations_male=int(number(get("dino data", "RandomMutationsMale")) or 0),
        mutations_female=int(number(get("dino data", "RandomMutationsFemale")) or 0),
        raw_text=text)
    stats = sections.get("max character status values", {})
    # ARK stores wild/earned level allocations as indexed values in Dino Data.
    # The indexes follow the same order as STAT_KEYS.
    dino_data = sections.get("dino data", {})
    for key, value in dino_data.items():
        match = re.fullmatch(r"NumberOfLevelUpPoints\[(\d+)\]", key, re.I)
        if match:
            index = int(match.group(1))
            points = number(value)
            if 0 <= index < len(STAT_KEYS) and points is not None:
                result.stat_points[STAT_KEYS[index]] = max(0, int(points))
    # Some export versions serialize the array as a comma-separated value.
    packed_points = next((v for k, v in dino_data.items() if k.lower() == "numberofleveluppoints"), None)
    if packed_points and not result.stat_points:
        packed = re.findall(r"-?\d+", packed_points)
        for index, value in enumerate(packed[:len(STAT_KEYS)]):
            result.stat_points[STAT_KEYS[index]] = max(0, int(value))
    stat_map = {k.lower(): v for k, v in stats.items()}
    for label in STAT_KEYS:
        value = number(stat_map.get(label.lower()))
        if value is not None:
            result.stats[label] = value
    result.colors = parse_color_regions(text)
    result.ancestry = sections.get("dino ancestry", {})
    result.extra = sections
    from better_breeding.stat_extractor import infer_stat_points
    allocation = infer_stat_points(result)
    result.stat_points = allocation["wild_points"]
    result.stat_mutations = allocation.get("mutation_points", {})
    result.domestic_points = allocation["domestic_points"]
    result.stat_point_ranges = allocation["ranges"]
    result.stat_point_status = allocation["status"]
    result.stat_point_message = allocation["message"]
    result.stat_point_pool = allocation["pool"]
    result.stat_point_unallocated = allocation.get("unallocated_points", {})
    return result
