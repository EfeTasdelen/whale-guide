"""GBIF cache: the map's sightings go through here instead of straight to api.gbif.org.

  GET /api/gbif/species/match?name=...         which GBIF taxon a scientific name is (cached 30 days)
  GET /api/gbif/occurrence/search?taxonKey=... recent sightings with coordinates (cached 24 hours)

Same answers as GBIF, but repeated requests come from SQLite in a few milliseconds, and if GBIF is down an
older copy is served rather than an error. Only these two GBIF paths and their known parameters are passed on,
so the server cannot be used as an open proxy to anywhere else.
"""
from __future__ import annotations

from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request, Response

from .db import cache_get, cache_put

router = APIRouter(prefix="/api/gbif", tags=["gbif"])

GBIF = "https://api.gbif.org/v1"
ALLOWED = {
    "species/match": ({"name", "rank", "strict"}, 30 * 24 * 3600),
    "occurrence/search": ({"taxonKey", "hasCoordinate", "hasGeospatialIssue", "occurrenceStatus", "year", "limit"}, 24 * 3600),
}
STALE_OK = 365 * 24 * 3600  # when GBIF is down, an answer up to a year old is better than none


@router.get("/{path:path}")
async def gbif(path: str, request: Request) -> Response:
    if path not in ALLOWED:
        raise HTTPException(404, "Only species/match and occurrence/search are available")
    allowed_params, max_age = ALLOWED[path]
    params = sorted((k, v) for k, v in request.query_params.multi_items() if k in allowed_params)
    if path == "occurrence/search":
        params = [(k, str(min(int(v), 300)) if k == "limit" and v.isdigit() else v) for k, v in params]
    key = f"{path}?{urlencode(params)}"

    hit = cache_get("gbif_cache", key, max_age)
    if hit:
        return Response(hit["body"], media_type="application/json", headers={"X-Cache": "HIT"})

    try:
        async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "Deepwatch/1.0 (whale guide)"}) as client:
            r = await client.get(f"{GBIF}/{path}", params=params)
        r.raise_for_status()
    except httpx.HTTPError as e:
        stale = cache_get("gbif_cache", key, STALE_OK)
        if stale:
            return Response(stale["body"], media_type="application/json", headers={"X-Cache": "STALE"})
        raise HTTPException(502, f"GBIF did not answer: {e.__class__.__name__}") from e

    cache_put("gbif_cache", key, r.text)
    return Response(r.text, media_type="application/json", headers={"X-Cache": "MISS"})
