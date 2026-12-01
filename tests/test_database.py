from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from better_breeding.database import CreatureDatabase


class FakeCreature:
    def __init__(self, name, identity, raw_text):
        self.name = name
        self.identity = identity
        self.raw_text = raw_text
        self.species = "Rex"
        self.level = 100
        self.sex = "Male"
        self.imprint = None
        self.mutations_male = 0
        self.mutations_female = 0

    def to_dict(self):
        return {"colors": {}, "stats": {}, "ancestry": {}}


def test_export_placeholders_get_unique_stable_two_part_names(tmp_path):
    db = CreatureDatabase(tmp_path / "library.db")
    for index in range(24):
        db.upsert(FakeCreature(f"DinoExport_{index}", f"id-{index}", f"raw-{index}"))

    rows = db.list()
    names = [row["display_name"] for row in rows]
    assert len(names) == 24
    assert len({name.casefold() for name in names}) == 24
    assert all(len(name.split()) == 2 for name in names)

    first = rows[0]
    alias = first["display_name"]
    db.upsert(FakeCreature(first["name"], first["identity"], "changed raw export"))
    assert db.get(first["id"])["display_name"] == alias


def test_existing_database_is_migrated_and_real_tamed_names_are_preserved(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as con:
        con.execute("""CREATE TABLE creatures (
            id INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE, species TEXT NOT NULL,
            name TEXT, level INTEGER, sex TEXT, imprint REAL, mutations_male INTEGER DEFAULT 0,
            mutations_female INTEGER DEFAULT 0, colors_json TEXT NOT NULL, stats_json TEXT NOT NULL,
            ancestry_json TEXT NOT NULL, payload_json TEXT NOT NULL, source_file TEXT,
            imported_at TEXT NOT NULL, export_hash TEXT NOT NULL)""")
        con.execute("""INSERT INTO creatures(identity,species,name,colors_json,stats_json,ancestry_json,
            payload_json,imported_at,export_hash) VALUES(?,?,?,?,?,?,?,?,?)""",
            ("old-id", "Rex", "DinoExport_12345", "{}", "{}", "{}", "{}", "now", "hash"))
        con.execute("""INSERT INTO creatures(identity,species,name,colors_json,stats_json,ancestry_json,
            payload_json,imported_at,export_hash) VALUES(?,?,?,?,?,?,?,?,?)""",
            ("tamed-id", "Rex", "Big Boy", "{}", "{}", "{}", "{}", "now", "hash2"))

    db = CreatureDatabase(path)
    rows = {row["identity"]: row for row in db.list()}
    assert rows["old-id"]["display_name"]
    assert len(rows["old-id"]["display_name"].split()) == 2
    assert rows["tamed-id"]["display_name"] is None
    assert rows["tamed-id"]["name"] == "Big Boy"



def test_list_limit_is_applied_without_changing_unlimited_library_reads(tmp_path):
    db = CreatureDatabase(tmp_path / "limited.db")
    for index in range(12):
        db.upsert(FakeCreature(f"DinoExport_{index}", f"id-{index}", f"raw-{index}"))
    assert len(db.list(limit=4)) == 4
    assert len(db.list()) == 12
    assert len(db.list(query="Rex", limit=3)) == 3
