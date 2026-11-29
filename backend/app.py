"""Deepwatch backend (FastAPI): serves the site and its API from one address.

Run from the project folder:
    .venv\\Scripts\\python -m uvicorn backend.app:app --port 5520        (start.bat does this)
Then open http://localhost:5520 and the API docs at http://localhost:5520/api/docs

  /api/llm/...      LLM proxy to Groq with the site's key (llm_proxy.py)
  /api/gbif/...     cached GBIF sightings for the map (gbif.py)
  /api/species ...  the whale data from SQLite (data_api.py, db.py, schema.sql)
  /agent-manifest.json   the manifest, pointing the runtime at /api/llm when a key is set
  everything else   the static site, with the same file types and headers as tools/serve.py
"""
from __future__ import annotations

import json
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parent
ROOT = BACKEND.parent
load_dotenv(BACKEND / ".env")   # GROQ_API_KEY and the optional limits; must run before the modules read them

from fastapi import FastAPI, HTTPException, Request                     # noqa: E402
from fastapi.responses import FileResponse, JSONResponse                # noqa: E402

from . import data_api, gbif, llm_proxy                                 # noqa: E402
from .db import init_db                                                 # noqa: E402

# The Windows registry often maps .mjs to text/plain, and browsers refuse a module sent as text/plain
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".css": "text/css",
         ".html": "text/html", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp",
         ".mp3": "audio/mpeg", ".woff2": "font/woff2", ".txt": "text/plain", ".md": "text/markdown"}

# Read by other agent sites, so they get Access-Control-Allow-Origin: * (as the challenge asks)
PUBLIC_AGENT_FILES = {"agent-manifest.json", "deepwatch.network.json", "links.json", "agent-mcp.json",
                      ".well-known/nsdeploy.json", ".well-known/nsdeploy-agent.json"}

# Never served: secrets, the database, code that is not part of the site, local tooling
PRIVATE_TOP = {"backend", ".venv", ".git", "node_modules", "backup", "tools", ".claude", ".vscode", "__pycache__"}
PRIVATE_NAMES = {".env", ".gitignore", "requirements.txt", "package.json", "package-lock.json", "start.bat"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()   # create the tables, reload them if data/whales.json changed
    yield


app = FastAPI(title="Deepwatch API", version="1.0", lifespan=lifespan,
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
app.include_router(llm_proxy.router)
app.include_router(gbif.router)
app.include_router(data_api.router)


def site_headers(rel: str) -> dict:
    headers = {"Cache-Control": "no-cache"}
    if rel in PUBLIC_AGENT_FILES:
        headers["Access-Control-Allow-Origin"] = "*"
    if rel == "runtime/sandbox-worker.js":
        headers["Content-Security-Policy"] = "default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'"
    return headers


@app.get("/agent-manifest.json")
def manifest(request: Request):
    """The manifest on disk, plus this server's LLM proxy as the site-paid default when a key is set.
    The runtime then needs no visitor key (spec section 4, llm_router.publisher_funded). A visitor who adds
    their own key still goes to byok_router directly, and that key never reaches this server."""
    data = json.loads((ROOT / "agent-manifest.json").read_text(encoding="utf-8"))
    if llm_proxy.enabled():
        origin = str(request.base_url).rstrip("/")
        data["llm_router"] = {**data.get("llm_router", {}), "base_url": f"{origin}/api/llm",
                              "publisher_funded": True, "mock": False}
        data.setdefault("deployment", {}).update(mode="server", publisher_funded_proxy=True)
    return JSONResponse(data, headers=site_headers("agent-manifest.json"))


@app.get("/{path:path}")
def static(path: str):
    rel = path.strip("/")
    parts = Path(rel).parts
    if any(p.startswith("..") for p in parts) or (parts and (parts[0] in PRIVATE_TOP or parts[-1] in PRIVATE_NAMES)) \
            or rel.endswith((".py", ".db", ".db-wal", ".db-shm", ".env")):
        raise HTTPException(404)
    file = (ROOT / rel).resolve()
    if ROOT not in file.parents and file != ROOT:
        raise HTTPException(404)
    if file.is_dir():
        file = file / "index.html"
        rel = (rel + "/index.html").lstrip("/")
    if not file.is_file():
        raise HTTPException(404)
    media = TYPES.get(file.suffix.lower()) or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    return FileResponse(file, media_type=media, headers=site_headers(rel))
