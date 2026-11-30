"""Downloads the MIT-licensed community ASA species portrait/mask pack on demand."""
from __future__ import annotations
import json, re, urllib.request
from pathlib import Path
from urllib.parse import quote
from better_breeding.database import APP_DIR

API = "https://api.github.com/repos/arkutils/species-images/contents/images"
RAW = "https://raw.githubusercontent.com/arkutils/species-images/main/images/"
CACHE = APP_DIR / "species_images"
INDEX = APP_DIR / "species_image_index.json"
ALIASES = {
    "ptera": ["Pteranodon"], "ptero": ["Pteranodon"],
    "rex": ["Rex"], "giga": ["Giganotosaurus"], "gigant": ["Giganotosaurus"],
    "anky": ["Ankylosaurus"], "ankylo": ["Ankylosaurus"],
    "argy": ["Argentavis"], "argent": ["Argentavis"],
    "stego": ["Stegosaurus"], "trike": ["Triceratops"],
    "theri": ["Therizinosaurus"], "spino": ["Spino", "Spinosaurus"],
    "mosa": ["Mosasaurus"], "tuso": ["Tusoteuthis"], "yuty": ["Yutyrannus"],
    "dedi": ["Doedicurus"], "doo": ["Dodo"], "maewing": ["Maewing"],
    "gacha": ["Gacha"], "owl": ["Snow Owl"], "snowowl": ["Snow Owl"],
}

def _request(url):
    req = urllib.request.Request(url, headers={"User-Agent":"BetterBreeding/0.1", "Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=18) as response:
        return response.read()

def _index():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        cached = json.loads(INDEX.read_text(encoding="utf-8"))
        if cached.get("names"):
            return cached["names"]
    except Exception:
        pass
    names = []
    for page in range(1, 5):
        url = API + f"?per_page=1000&page={page}"
        items = json.loads(_request(url).decode("utf-8"))
        if not isinstance(items, list):
            break
        names.extend(item["name"] for item in items if item.get("type") == "file")
        if len(items) < 1000:
            break
    INDEX.write_text(json.dumps({"names": names}, ensure_ascii=False), encoding="utf-8")
    return names

def _candidate_names(tag, species, blueprint):
    raw = [tag, species]
    class_name = blueprint.rsplit("/", 1)[-1].split(".", 1)[0].replace("_Character_BP", "")
    raw.append(class_name)
    for value in list(raw):
        key = re.sub(r"[^a-z0-9]", "", value.lower())
        raw.extend(ALIASES.get(key, []))
    result = []
    for value in raw:
        value = re.sub(r"[^A-Za-z0-9 ]", "", value).strip()
        if value and value not in result:
            result.append(value)
    return result

def _normal_name(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def ensure_species_images(tag: str, species: str, blueprint: str = ""):
    names = _index()
    bases = {name for name in names if name.lower().endswith("_asa.png") and not name.lower().endswith("_asa_m.png")}
    # GitHub filenames are case-sensitive; build a normalized index so exports
    # with different capitalization, spaces or punctuation still resolve.
    normalized = {}
    for name in bases:
        stem = name[:-8]  # remove "_ASA.png"
        normalized.setdefault(_normal_name(stem), []).append(name)
    chosen = None
    for candidate in _candidate_names(tag, species, blueprint):
        exact = candidate + "_ASA.png"
        if exact in bases:
            chosen = exact
            break
        matches = normalized.get(_normal_name(candidate), [])
        if matches:
            chosen = sorted(matches, key=lambda n: (n.lower().startswith("aberrant "), len(n), n.lower()))[0]
            break
        # Some ASA exports use a blueprint-derived name with an extra suffix.
        key = _normal_name(candidate)
        matches = sorted(
            n for n in bases
            if _normal_name(n[:-8]).startswith(key) or key.startswith(_normal_name(n[:-8]))
        )
        if matches:
            chosen = matches[0]
            break
    if not chosen:
        return None
    mask_name = chosen[:-4] + "_m.png"
    if mask_name not in names:
        by_lower = {name.lower(): name for name in names}
        mask_name = by_lower.get(mask_name.lower())
    if not mask_name:
        return None
    folder = CACHE / re.sub(r"[^A-Za-z0-9_-]", "_", chosen[:-4])
    base_path, mask_path = folder / "base.png", folder / "mask.png"
    if not base_path.exists() or not mask_path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        base_bytes = _request(RAW + quote(chosen))
        mask_bytes = _request(RAW + quote(mask_name))
        base_path.write_bytes(base_bytes)
        mask_path.write_bytes(mask_bytes)
        license_path = CACHE / "LICENSE.txt"
        if not license_path.exists():
            try:
                license_path.write_bytes(_request("https://raw.githubusercontent.com/arkutils/species-images/main/LICENSE"))
            except Exception:
                license_path.write_text("Species images and masks from arkutils/species-images; upstream license: MIT.", encoding="utf-8")
    return base_path, mask_path
