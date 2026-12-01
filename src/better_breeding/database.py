"""Persistent local SQLite creature library."""
import hashlib
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "BetterBreeding"
DB_PATH = APP_DIR / "better_breeding.db"

_NAME_ADJECTIVES = (
    "Amber", "Ancient", "Arctic", "Ashen", "Azure", "Brave", "Bright", "Calm",
    "Cinder", "Crimson", "Daring", "Dawn", "Deep", "Dusky", "Elder", "Ember",
    "Feral", "Fierce", "Frost", "Golden", "Hidden", "Ivory", "Jade", "Keen",
    "Lunar", "Misty", "Noble", "Obsidian", "Quiet", "Rapid", "Rugged", "Rusty",
    "Savage", "Scarlet", "Shadow", "Silent", "Silver", "Solar", "Storm", "Swift",
    "Thorny", "Thunder", "Velvet", "Violet", "Wild", "Winter", "Wise", "Zephyr",
    "Sable", "Sapphire", "Duskworn", "Starborn", "Iron", "Mighty", "Phantom",
    "Runic", "Tidal", "Verdant", "Wandering", "Wicked", "Clouded", "Glacial",
    "Blazing", "Moonlit", "Ravenous", "Starlit", "Twilight", "Unbroken",
)
_NAME_NOUNS = (
    "Aegis", "Arrow", "Basilisk", "Beacon", "Boulder", "Comet", "Crown", "Dagger",
    "Drake", "Echo", "Ember", "Fang", "Fathom", "Feather", "Flame", "Gale",
    "Golem", "Harbor", "Hawk", "Horizon", "Howl", "Javelin", "Kestrel", "Lantern",
    "Lynx", "Meteor", "Monolith", "Morrow", "Nova", "Omen", "Onyx", "Orbit",
    "Phoenix", "Pinnacle", "Quarry", "Raptor", "Raven", "Reef", "Relic", "Ridge",
    "Rune", "Saber", "Sentinel", "Shard", "Sparrow", "Specter", "Spire", "Talon",
    "Tempest", "Thistle", "Titan", "Vanguard", "Vortex", "Warden", "Whisper",
    "Willow", "Wyrm", "Zealot", "Zenith", "Abyss", "Aurora", "Canyon", "Cinder",
    "Dusk", "Everest", "Glacier", "Mariner", "Mirage", "Ranger", "Riptide",
)
_EXPORT_NAME_RE = re.compile(r"^DinoExport(?:_\d+)?$", re.IGNORECASE)

class CreatureDatabase:
    def __init__(self, path=None):
        self.path = Path(path or DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS creatures (
                id INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE,
                species TEXT NOT NULL, name TEXT, level INTEGER, sex TEXT, imprint REAL,
                mutations_male INTEGER DEFAULT 0, mutations_female INTEGER DEFAULT 0,
                colors_json TEXT NOT NULL, stats_json TEXT NOT NULL, ancestry_json TEXT NOT NULL,
                payload_json TEXT NOT NULL, source_file TEXT, imported_at TEXT NOT NULL, export_hash TEXT NOT NULL)""")
            columns = {row["name"] for row in con.execute("PRAGMA table_info(creatures)").fetchall()}
            if "display_name" not in columns:
                con.execute("ALTER TABLE creatures ADD COLUMN display_name TEXT")
            self._backfill_display_names(con)
            con.execute("CREATE INDEX IF NOT EXISTS idx_species ON creatures(species)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_name ON creatures(name)")
    def connect(self):
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    @staticmethod
    def _is_export_filename(name):
        return bool(_EXPORT_NAME_RE.fullmatch(str(name or "").strip()))

    @classmethod
    def _generate_display_name(cls, used):
        # Sample candidates directly instead of rebuilding every possible name
        # for each migrated row; startup cost stays effectively constant per row.
        for _ in range(256):
            first = secrets.choice(_NAME_ADJECTIVES)
            second = secrets.choice(_NAME_NOUNS)
            candidate = f"{first} {second}"
            if candidate.casefold() not in used:
                return candidate
        # Preserve the two-part format even for unusually large libraries.
        while True:
            first = secrets.choice(_NAME_ADJECTIVES)
            second = secrets.choice(_NAME_NOUNS)
            candidate = f"{first}{secrets.randbelow(9999) + 1} {second}"
            if candidate.casefold() not in used:
                return candidate

    def _backfill_display_names(self, con):
        rows = con.execute("SELECT id,name,display_name FROM creatures ORDER BY id").fetchall()
        used = {str(row["display_name"]).casefold() for row in rows if row["display_name"]}
        used.update(str(row["name"]).casefold() for row in rows
                    if row["name"] and not self._is_export_filename(row["name"]))
        for row in rows:
            if not row["display_name"] and self._is_export_filename(row["name"]):
                display_name = self._generate_display_name(used)
                con.execute("UPDATE creatures SET display_name=? WHERE id=?", (display_name, row["id"]))
                used.add(display_name.casefold())

    def upsert(self, creature, source_file=""):
        data = creature.to_dict()
        digest = hashlib.sha256(creature.raw_text.encode("utf-8")).hexdigest()
        identity = creature.identity or f"export:{digest}"
        with self.connect() as con:
            old = con.execute("SELECT id,export_hash,display_name FROM creatures WHERE identity=?", (identity,)).fetchone()
            if old and old["export_hash"] == digest:
                return int(old["id"]), False
            display_name = old["display_name"] if old else None
            if not display_name and self._is_export_filename(creature.name):
                rows = con.execute("SELECT name,display_name FROM creatures").fetchall()
                used = {str(row["display_name"]).casefold() for row in rows if row["display_name"]}
                used.update(str(row["name"]).casefold() for row in rows
                            if row["name"] and not self._is_export_filename(row["name"]))
                display_name = self._generate_display_name(used)
            values = (
                identity, creature.species, creature.name, creature.level, creature.sex,
                creature.imprint, creature.mutations_male, creature.mutations_female,
                json.dumps(data["colors"]), json.dumps(data["stats"]),
                json.dumps(data["ancestry"]), json.dumps(data, ensure_ascii=False),
                source_file, datetime.now(timezone.utc).isoformat(), digest, display_name,
            )
            con.execute("""INSERT INTO creatures(
                identity,species,name,level,sex,imprint,mutations_male,mutations_female,
                colors_json,stats_json,ancestry_json,payload_json,source_file,imported_at,export_hash,display_name
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(identity) DO UPDATE SET
                species=excluded.species,name=excluded.name,level=excluded.level,sex=excluded.sex,
                imprint=excluded.imprint,mutations_male=excluded.mutations_male,
                mutations_female=excluded.mutations_female,colors_json=excluded.colors_json,
                stats_json=excluded.stats_json,ancestry_json=excluded.ancestry_json,
                payload_json=excluded.payload_json,source_file=excluded.source_file,
                imported_at=excluded.imported_at,export_hash=excluded.export_hash,
                display_name=COALESCE(creatures.display_name,excluded.display_name)""", values)
            row = con.execute("SELECT id FROM creatures WHERE identity=?", (identity,)).fetchone()
            return int(row["id"]), True
    def list(self, query="", limit=None):
        """Return creatures newest-first; apply an optional SQL-side limit."""
        with self.connect() as con:
            if query:
                q = f"%{query}%"
                sql = """SELECT * FROM creatures
                    WHERE species LIKE ? OR name LIKE ? OR display_name LIKE ? OR identity LIKE ?
                    ORDER BY imported_at DESC"""
                params = (q, q, q, q)
            else:
                sql = "SELECT * FROM creatures ORDER BY imported_at DESC"
                params = ()
            if limit is not None:
                limit = max(0, int(limit))
                if limit == 0:
                    return []
                sql += " LIMIT ?"
                params += (limit,)
            rows = con.execute(sql, params).fetchall()
            return [dict(row) for row in rows]
    def get(self, creature_id):
        with self.connect() as con:
            row = con.execute("SELECT * FROM creatures WHERE id=?", (creature_id,)).fetchone()
            return dict(row) if row else None
    def count(self):
        with self.connect() as con:
            return con.execute("SELECT COUNT(*) FROM creatures").fetchone()[0]

    def breeding_cache_signature(self):
        """Stable signature for parsed Color Breeding data; changes on imports, edits or deletes."""
        with self.connect() as con:
            rows = con.execute(
                "SELECT id,export_hash,species,sex,level,name,display_name FROM creatures ORDER BY id"
            ).fetchall()
        payload = [tuple(row) for row in rows]
        return hashlib.sha256(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()

    def delete(self, creature_id):
        with self.connect() as con:
            cursor = con.execute("DELETE FROM creatures WHERE id=?", (int(creature_id),))
            return cursor.rowcount > 0
