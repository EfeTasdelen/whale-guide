"""SQLite database: schema, seeding from data/whales.json, and small cache helpers.

data/whales.json stays the file you edit. On start-up the content tables are rebuilt from it whenever it has
changed (its SHA-256 is stored in the meta table), so the database never drifts from the JSON.
Plain sqlite3 from the standard library, no ORM, so every query is visible as SQL.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "whales.json"
SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
DB_FILE = Path(os.environ.get("DEEPWATCH_DB", Path(__file__).resolve().parent / "deepwatch.db"))

CONTENT_TABLES = [  # children first, so deleting never breaks a foreign key
    "sightings", "region_sources", "regions", "sounds", "species_sources", "species",
    "ethics_ratings", "depth_zones", "conservation_codes",
]


def connect() -> sqlite3.Connection:
    """A new connection per call: cheap for SQLite, and safe across FastAPI's worker threads."""
    con = sqlite3.connect(DB_FILE, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")   # readers do not wait for the cache writers
    return con


@contextmanager
def session():
    """One transaction on one connection: commits on success, rolls back on error, always closes."""
    con = connect()
    try:
        with con:
            yield con
    finally:
        con.close()


def init_db() -> None:
    """Create the tables, then (re)load the content if data/whales.json changed since the last load."""
    with session() as con:
        con.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        raw = DATA_FILE.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        row = con.execute("SELECT value FROM meta WHERE key = 'whales_sha256'").fetchone()
        if row and row["value"] == digest:
            return
        seed(con, json.loads(raw))
        con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('whales_sha256', ?)", (digest,))


def seed(con: sqlite3.Connection, d: dict) -> None:
    """Replace the content tables with what is in whales.json (one transaction: all or nothing)."""
    for table in CONTENT_TABLES:
        con.execute(f"DELETE FROM {table}")

    con.executemany("INSERT INTO conservation_codes(code, name) VALUES (?, ?)", d["conservationCodes"].items())
    con.executemany("INSERT INTO ethics_ratings(rating, meaning) VALUES (?, ?)", d["ethicsRatings"].items())
    con.executemany(
        "INSERT INTO depth_zones(id, name, top_m, bottom_m, description) VALUES (?, ?, ?, ?, ?)",
        [(z["id"], z["name"], z["top"], z["bottom"], z["description"]) for z in d["depthZones"]],
    )

    for r in d["regions"]:
        e = r["ethics"]
        con.execute(
            """INSERT INTO regions(id, name, country, lat, lng, ocean_conditions_region,
                                   ethics_rating, ethics_reason, ethics_tip, ethics_checked)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (r["id"], r["name"], r["country"], r["location"]["lat"], r["location"]["lng"],
             r.get("oceanConditionsRegion"), e["rating"], e["reason"], e["tip"], e["checked"]),
        )
        con.executemany(
            "INSERT INTO region_sources(region_id, label, url) VALUES (?, ?, ?)",
            [(r["id"], x["label"], x["url"]) for x in e.get("sources", [])],
        )

    for s in d["species"]:
        con.execute(
            """INSERT INTO species(id, name, scientific_name, length_min_m, length_max_m, weight_min_t, weight_max_t,
                                   teeth, diet, status, dive_typical_m, dive_record_m, depth_zone, summary, fun_fact, image)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (s["id"], s["name"], s["scientificName"], s["length"]["min"], s["length"]["max"],
             s["weight"]["min"], s["weight"]["max"], s["teeth"], s["diet"], s["status"],
             s["dive"]["typicalMeters"], s["dive"]["recordMeters"], s["depthZone"],
             s["summary"], s["funFact"], s["image"]),
        )
        con.executemany(
            "INSERT INTO species_sources(species_id, name, url) VALUES (?, ?, ?)",
            [(s["id"], x["name"], x["url"]) for x in s.get("sources", [])],
        )
        if s.get("sound"):
            x = s["sound"]
            con.execute(
                "INSERT INTO sounds(species_id, url, original, label, note, credit, source) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (s["id"], x["url"], x.get("original"), x["label"], x["note"], x["credit"], x["source"]),
            )
        con.executemany(
            "INSERT INTO sightings(species_id, region_id, month) VALUES (?, ?, ?)",
            [(s["id"], g["region"], m) for g in s["sightings"] for m in g["months"]],
        )


# ---------- Cache helpers (used by gbif.py and llm_proxy.py) ----------

def cache_get(table: str, key: str, max_age_s: int) -> sqlite3.Row | None:
    """A cached row younger than max_age_s, or None."""
    column = {"gbif_cache": "fetched_at", "llm_cache": "created_at"}[table]   # whitelist: never format user input into SQL
    with session() as con:
        return con.execute(
            f"SELECT * FROM {table} WHERE key = ? AND {column} >= ?", (key, int(time.time()) - max_age_s)
        ).fetchone()


def cache_put(table: str, key: str, body: str, model: str | None = None) -> None:
    now = int(time.time())
    with session() as con:
        if table == "gbif_cache":
            con.execute("INSERT OR REPLACE INTO gbif_cache(key, body, fetched_at) VALUES (?, ?, ?)", (key, body, now))
        elif table == "llm_cache":
            con.execute("INSERT OR REPLACE INTO llm_cache(key, model, body, created_at) VALUES (?, ?, ?, ?)", (key, model or "", body, now))
        else:
            raise ValueError(table)
