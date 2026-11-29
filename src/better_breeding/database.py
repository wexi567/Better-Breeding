"""Persistent local SQLite creature library."""
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "BetterBreeding"
DB_PATH = APP_DIR / "better_breeding.db"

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
            con.execute("CREATE INDEX IF NOT EXISTS idx_species ON creatures(species)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_name ON creatures(name)")
    def connect(self):
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con
    def upsert(self, creature, source_file=""):
        data = creature.to_dict()
        digest = hashlib.sha256(creature.raw_text.encode("utf-8")).hexdigest()
        identity = creature.identity or f"export:{digest}"
        with self.connect() as con:
            old = con.execute("SELECT id,export_hash FROM creatures WHERE identity=?", (identity,)).fetchone()
            if old and old["export_hash"] == digest:
                return int(old["id"]), False
            values = (
                identity, creature.species, creature.name, creature.level, creature.sex,
                creature.imprint, creature.mutations_male, creature.mutations_female,
                json.dumps(data["colors"]), json.dumps(data["stats"]),
                json.dumps(data["ancestry"]), json.dumps(data, ensure_ascii=False),
                source_file, datetime.now(timezone.utc).isoformat(), digest,
            )
            con.execute("""INSERT INTO creatures(
                identity,species,name,level,sex,imprint,mutations_male,mutations_female,
                colors_json,stats_json,ancestry_json,payload_json,source_file,imported_at,export_hash
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(identity) DO UPDATE SET
                species=excluded.species,name=excluded.name,level=excluded.level,sex=excluded.sex,
                imprint=excluded.imprint,mutations_male=excluded.mutations_male,
                mutations_female=excluded.mutations_female,colors_json=excluded.colors_json,
                stats_json=excluded.stats_json,ancestry_json=excluded.ancestry_json,
                payload_json=excluded.payload_json,source_file=excluded.source_file,
                imported_at=excluded.imported_at,export_hash=excluded.export_hash""", values)
            row = con.execute("SELECT id FROM creatures WHERE identity=?", (identity,)).fetchone()
            return int(row["id"]), True
    def list(self, query=""):
        with self.connect() as con:
            if query:
                q = f"%{query}%"
                rows = con.execute("""SELECT * FROM creatures
                    WHERE species LIKE ? OR name LIKE ? OR identity LIKE ?
                    ORDER BY imported_at DESC""", (q, q, q)).fetchall()
            else:
                rows = con.execute("SELECT * FROM creatures ORDER BY imported_at DESC").fetchall()
            return [dict(row) for row in rows]
    def get(self, creature_id):
        with self.connect() as con:
            row = con.execute("SELECT * FROM creatures WHERE id=?", (creature_id,)).fetchone()
            return dict(row) if row else None
    def count(self):
        with self.connect() as con:
            return con.execute("SELECT COUNT(*) FROM creatures").fetchone()[0]
