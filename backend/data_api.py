"""Data API: read-only REST endpoints over the SQLite database.

  GET /api/species                 list, filter with ?teeth=baleen&status=EN&month=3&zone=sunlight
  GET /api/species/{id}            one species with sources, sound and watching spots (months grouped)
  GET /api/regions                 watching spots, filter with ?rating=good&month=8
  GET /api/regions/{id}            one spot with its ethics sources and the species seen there
  GET /api/zones                   the three depth zones and how many species live in each
  GET /api/months/{month}          everything that can be seen in one month, spot by spot

The page itself still reads js/data.js (so it also works without a server); this API is for other agent
sites, tools and anyone who wants the data as JSON.
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Path, Query

from .db import session

router = APIRouter(prefix="/api", tags=["data"])

Teeth = Literal["baleen", "toothed"]
Status = Literal["CR", "EN", "VU", "NT", "LC", "DD"]
Zone = Literal["sunlight", "twilight", "midnight"]
Rating = Literal["good", "caution", "concern"]
Month = Query(None, ge=1, le=12, description="1 = January")


def species_row(r) -> dict:
    return {
        "id": r["id"], "name": r["name"], "scientificName": r["scientific_name"],
        "length": {"min": r["length_min_m"], "max": r["length_max_m"], "unit": "m"},
        "weight": {"min": r["weight_min_t"], "max": r["weight_max_t"], "unit": "t"},
        "teeth": r["teeth"], "status": r["status"], "statusName": r["status_name"],
        "dive": {"typicalMeters": r["dive_typical_m"], "recordMeters": r["dive_record_m"]},
        "depthZone": r["depth_zone"], "image": r["image"],
    }


@router.get("/species")
def list_species(teeth: Teeth | None = None, status: Status | None = None, zone: Zone | None = None, month: int | None = Month):
    # Filters are added as SQL conditions with ? placeholders, never pasted into the query text.
    where, args = [], []
    if teeth:
        where.append("s.teeth = ?"); args.append(teeth)
    if status:
        where.append("s.status = ?"); args.append(status)
    if zone:
        where.append("s.depth_zone = ?"); args.append(zone)
    if month:
        where.append("EXISTS (SELECT 1 FROM sightings g WHERE g.species_id = s.id AND g.month = ?)"); args.append(month)
    sql = ("SELECT s.*, c.name AS status_name FROM species s JOIN conservation_codes c ON c.code = s.status"
           + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY s.length_max_m DESC")
    with session() as con:
        rows = con.execute(sql, args).fetchall()
    return {"count": len(rows), "species": [species_row(r) for r in rows]}


@router.get("/species/{species_id}")
def get_species(species_id: str = Path(..., max_length=40)):
    with session() as con:
        r = con.execute("SELECT s.*, c.name AS status_name FROM species s JOIN conservation_codes c ON c.code = s.status WHERE s.id = ?", (species_id,)).fetchone()
        if not r:
            raise HTTPException(404, f"No species with id '{species_id}'")
        sources = con.execute("SELECT name, url FROM species_sources WHERE species_id = ? ORDER BY id", (species_id,)).fetchall()
        sound = con.execute("SELECT url, original, label, note, credit, source FROM sounds WHERE species_id = ?", (species_id,)).fetchone()
        spots = con.execute(
            """SELECT r.id, r.name, r.country, r.ethics_rating, g.month
               FROM sightings g JOIN regions r ON r.id = g.region_id
               WHERE g.species_id = ? ORDER BY r.name, g.month""", (species_id,)).fetchall()
    grouped: dict[str, dict] = {}
    for x in spots:
        spot = grouped.setdefault(x["id"], {"id": x["id"], "name": x["name"], "country": x["country"], "ethicsRating": x["ethics_rating"], "months": []})
        spot["months"].append(x["month"])
    return {
        **species_row(r), "diet": r["diet"], "summary": r["summary"], "funFact": r["fun_fact"],
        "sources": [dict(x) for x in sources],
        "sound": dict(sound) if sound else None,
        "spots": list(grouped.values()),
    }


@router.get("/regions")
def list_regions(rating: Rating | None = None, month: int | None = Month):
    where, args = [], []
    if rating:
        where.append("r.ethics_rating = ?"); args.append(rating)
    if month:
        where.append("EXISTS (SELECT 1 FROM sightings g WHERE g.region_id = r.id AND g.month = ?)"); args.append(month)
    sql = ("""SELECT r.id, r.name, r.country, r.lat, r.lng, r.ethics_rating,
                     (SELECT COUNT(DISTINCT g.species_id) FROM sightings g WHERE g.region_id = r.id) AS species_count
              FROM regions r""" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY r.name")
    with session() as con:
        rows = con.execute(sql, args).fetchall()
    return {"count": len(rows), "regions": [
        {"id": x["id"], "name": x["name"], "country": x["country"], "location": {"lat": x["lat"], "lng": x["lng"]},
         "ethicsRating": x["ethics_rating"], "speciesCount": x["species_count"]} for x in rows]}


@router.get("/regions/{region_id}")
def get_region(region_id: str = Path(..., max_length=40)):
    with session() as con:
        r = con.execute(
            "SELECT r.*, e.meaning FROM regions r JOIN ethics_ratings e ON e.rating = r.ethics_rating WHERE r.id = ?",
            (region_id,)).fetchone()
        if not r:
            raise HTTPException(404, f"No watching spot with id '{region_id}'")
        sources = con.execute("SELECT label, url FROM region_sources WHERE region_id = ? ORDER BY id", (region_id,)).fetchall()
        seen = con.execute(
            """SELECT s.id, s.name, group_concat(g.month) AS months
               FROM sightings g JOIN species s ON s.id = g.species_id
               WHERE g.region_id = ? GROUP BY s.id ORDER BY s.name""", (region_id,)).fetchall()
    return {
        "id": r["id"], "name": r["name"], "country": r["country"], "location": {"lat": r["lat"], "lng": r["lng"]},
        "ethics": {"rating": r["ethics_rating"], "meaning": r["meaning"], "reason": r["ethics_reason"],
                   "tip": r["ethics_tip"], "checked": r["ethics_checked"], "sources": [dict(x) for x in sources]},
        "species": [{"id": x["id"], "name": x["name"], "months": sorted(int(m) for m in x["months"].split(","))} for x in seen],
    }


@router.get("/zones")
def list_zones():
    with session() as con:
        rows = con.execute(
            """SELECT z.*, COUNT(s.id) AS species_count
               FROM depth_zones z LEFT JOIN species s ON s.depth_zone = z.id
               GROUP BY z.id ORDER BY z.top_m""").fetchall()
    return {"zones": [{"id": z["id"], "name": z["name"], "top": z["top_m"], "bottom": z["bottom_m"],
                       "description": z["description"], "speciesCount": z["species_count"]} for z in rows]}


@router.get("/months/{month}")
def by_month(month: int = Path(..., ge=1, le=12)):
    with session() as con:
        rows = con.execute(
            """SELECT r.id AS region_id, r.name AS region, r.country, r.ethics_rating, s.id AS species_id, s.name AS species
               FROM sightings g
               JOIN regions r ON r.id = g.region_id
               JOIN species s ON s.id = g.species_id
               WHERE g.month = ? ORDER BY r.name, s.name""", (month,)).fetchall()
    spots: dict[str, dict] = {}
    for x in rows:
        spot = spots.setdefault(x["region_id"], {"id": x["region_id"], "name": x["region"], "country": x["country"],
                                                 "ethicsRating": x["ethics_rating"], "species": []})
        spot["species"].append({"id": x["species_id"], "name": x["species"]})
    return {"month": month, "spots": list(spots.values())}
