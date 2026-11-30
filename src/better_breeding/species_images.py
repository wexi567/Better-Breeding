"""Downloads the MIT-licensed community ASA species portrait/mask pack on demand."""
from __future__ import annotations
import json, re, urllib.request
from pathlib import Path
from functools import lru_cache
from urllib.parse import quote
from better_breeding.database import APP_DIR

API = "https://api.github.com/repos/arkutils/species-images/git/trees/main?recursive=1"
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
    "carcha": ["Carcharodontosaurus"],
}

def _request(url):
    req = urllib.request.Request(url, headers={"User-Agent":"BetterBreeding/0.1", "Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=18) as response:
        return response.read()

def _index():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        cached = json.loads(INDEX.read_text(encoding="utf-8"))
        if cached.get("schema_version") == 2 and cached.get("names"):
            return cached["names"]
    except Exception:
        pass

    # A recursive Git tree avoids the Contents API's 100-item page cap.
    tree_data = json.loads(_request(API).decode("utf-8"))
    tree = tree_data.get("tree", [])
    names = [
        item["path"].rsplit("/", 1)[-1]
        for item in tree
        if item.get("type") == "blob"
        and item.get("path", "").startswith("images/")
        and item.get("path", "").lower().endswith(".png")
    ]
    if tree_data.get("truncated") or not names:
        # Fallback for an unusually large upstream tree.
        names = []
        for page in range(1, 101):
            url = "https://api.github.com/repos/arkutils/species-images/contents/images" + f"?per_page=100&page={page}"
            items = json.loads(_request(url).decode("utf-8"))
            if not isinstance(items, list):
                break
            names.extend(item["name"] for item in items if item.get("type") == "file" and item["name"].lower().endswith(".png"))
            if len(items) < 100:
                break
    if not names:
        raise RuntimeError("The upstream species-image index returned no PNG files.")
    INDEX.write_text(json.dumps({"schema_version": 2, "names": names}, ensure_ascii=False), encoding="utf-8")
    return names

@lru_cache(maxsize=1)
def _species_names_by_blueprint():
    path = Path(__file__).with_name("species_stats_asa.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {re.sub(r"_C$", "", item.get("blueprintPath", "")): item.get("name", "")
                for item in data.get("species", []) if item.get("blueprintPath")}
    except (OSError, ValueError, TypeError):
        return {}

def _candidate_names(tag, species, blueprint):
    normalized_blueprint = re.sub(r"_C$", "", (blueprint or "").strip())
    profile_name = _species_names_by_blueprint().get(normalized_blueprint, "")
    raw = [tag, species, profile_name]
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



def choose_image_name(names, tag: str, species: str, blueprint: str = ""):
    """Resolve only an exact species filename; never guess from a prefix."""
    asa_bases = {name for name in names if name.lower().endswith("_asa.png") and not name.lower().endswith("_asa_m.png")}
    plain_bases = {name for name in names if name.lower().endswith(".png")
                   and not name.lower().endswith(("_m.png", "_asa.png"))}
    def make_index(files, suffix):
        result = {}
        for name in files:
            stem = name[:-len(suffix)]
            result.setdefault(_normal_name(stem), []).append(name)
        return result
    asa_index = make_index(asa_bases, "_ASA.png")
    plain_index = make_index(plain_bases, ".png")
    for candidate in _candidate_names(tag, species, blueprint):
        key = _normal_name(candidate)
        matches = asa_index.get(key) or plain_index.get(key) or []
        if matches:
            return sorted(matches, key=lambda n: (len(n), n.lower()))[0]
    return None

def ensure_species_images(tag: str, species: str, blueprint: str = ""):
    names = _index()
    chosen = choose_image_name(names, tag, species, blueprint)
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
    def valid_png(path):
        try:
            with path.open("rb") as handle:
                return handle.read(8) == b"\x89PNG\r\n\x1a\n"
        except OSError:
            return False
    if not valid_png(base_path) or not valid_png(mask_path):
        folder.mkdir(parents=True, exist_ok=True)
        base_bytes = _request(RAW + quote(chosen))
        mask_bytes = _request(RAW + quote(mask_name))
        if not base_bytes.startswith(b"\x89PNG\r\n\x1a\n") or not mask_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("The upstream portrait or colour mask is not a valid PNG.")
        base_path.write_bytes(base_bytes)
        mask_path.write_bytes(mask_bytes)
        license_path = CACHE / "LICENSE.txt"
        if not license_path.exists():
            try:
                license_path.write_bytes(_request("https://raw.githubusercontent.com/arkutils/species-images/main/LICENSE"))
            except Exception:
                license_path.write_text("Species images and masks from arkutils/species-images; upstream license: MIT.", encoding="utf-8")
    return base_path, mask_path
