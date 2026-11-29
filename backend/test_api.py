"""Tests for the backend. Run from the project folder:  .venv\\Scripts\\python -m pytest backend -q

Groq and GBIF are replaced by fake servers (httpx.MockTransport), so the tests need no key and no internet.
Each test run uses its own temporary database.
"""
import json
import os
import tempfile

os.environ["DEEPWATCH_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.pop("GROQ_API_KEY", None)

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import app as app_module, gbif, llm_proxy  # noqa: E402

app_module.load_dotenv = lambda *a, **k: None   # never read a real backend/.env in tests
os.environ.pop("GROQ_API_KEY", None)


@pytest.fixture
def client():
    with TestClient(app_module.app) as c:
        yield c


def fake_client(monkeypatch, module, handler):
    """Make module's httpx.AsyncClient talk to `handler` instead of the internet."""
    real = httpx.AsyncClient

    def make(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real(*args, **kwargs)
    monkeypatch.setattr(module.httpx, "AsyncClient", make)


# ---------- Data API ----------

def test_species_list_and_filters(client):
    all_ = client.get("/api/species").json()
    assert all_["count"] == 12
    assert all_["species"][0]["id"] == "blue"            # sorted by length, longest first
    baleen = client.get("/api/species", params={"teeth": "baleen"}).json()
    assert baleen["count"] == 7 and all(s["teeth"] == "baleen" for s in baleen["species"])
    cr = client.get("/api/species", params={"status": "CR"}).json()
    assert [s["id"] for s in cr["species"]] == ["right"]
    assert client.get("/api/species", params={"month": 13}).status_code == 422


def test_species_detail(client):
    blue = client.get("/api/species/blue").json()
    assert blue["statusName"] == "Endangered"
    assert {s["id"] for s in blue["spots"]} == {"mirissa", "monterey", "azores", "loreto"}
    assert blue["sound"]["url"] == "audio/blue.mp3"
    assert client.get("/api/species/dolphin").status_code == 404


def test_regions_zones_months(client):
    regions = client.get("/api/regions").json()
    assert regions["count"] == 26
    cape = client.get("/api/regions/cape-cod").json()
    assert cape["ethics"]["rating"] == "good" and cape["species"][0]["id"] == "right"
    zones = client.get("/api/zones").json()["zones"]
    assert [z["id"] for z in zones] == ["sunlight", "twilight", "midnight"]
    assert sum(z["speciesCount"] for z in zones) == 12
    march = client.get("/api/months/3").json()
    assert any(sp["id"] == "right" for spot in march["spots"] for sp in spot["species"])


# ---------- Static site ----------

def test_static_files_and_private_paths(client):
    assert "Deepwatch" in client.get("/").text
    assert client.get("/runtime/generated/graph.gen.mjs").headers["content-type"].startswith("text/javascript")
    assert client.get("/deepwatch.network.json").headers["access-control-allow-origin"] == "*"
    for private in ["/backend/app.py", "/backend/.env", "/backend/deepwatch.db", "/.git/config", "/tools/serve.py",
                    "/.venv/pyvenv.cfg", "/runtime/%2e%2e/backend/app.py", "/%2e%2e/%2e%2e/Windows/win.ini", "/start.bat"]:
        assert client.get(private).status_code == 404, private


def test_manifest_points_at_proxy_only_with_a_key(client, monkeypatch):
    plain = client.get("/agent-manifest.json").json()
    assert plain["llm_router"].get("publisher_funded") is not True
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    funded = client.get("/agent-manifest.json").json()["llm_router"]
    assert funded["publisher_funded"] is True
    assert funded["base_url"].endswith("/api/llm")
    assert "googleapis" in funded["byok_router"]          # a visitor's own key still goes straight to their provider


# ---------- LLM proxy ----------

SSE = 'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'


def test_llm_proxy_retries_streams_and_caches(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODELS", "model-a,model-b")
    seen = []

    def groq(request: httpx.Request):
        body = json.loads(request.content)
        seen.append(body["model"])
        assert request.headers["authorization"] == "Bearer test-key"   # the site's key, added by the server
        if body["model"] == "model-a":
            return httpx.Response(429, headers={"retry-after": "0"}, json={"error": {"message": "rate limit"}})
        assert body["stream"] is True
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=SSE)
    fake_client(monkeypatch, llm_proxy, groq)

    ask = {"model": "anything-the-browser-says", "messages": [{"role": "user", "content": "Hi"}], "stream": True}
    first = client.post("/api/llm/chat/completions", json=ask)
    assert first.status_code == 200 and first.text == SSE
    assert first.headers["x-cache"] == "MISS" and first.headers["x-model"] == "model-b"
    assert seen == ["model-a", "model-a", "model-b"]        # busy model tried twice, then the next one

    again = client.post("/api/llm/chat/completions", json=ask)
    assert again.headers["x-cache"] == "HIT" and again.text == SSE
    assert len(seen) == 3                                    # answered from the cache, Groq not called


def test_llm_proxy_limits_and_errors(client, monkeypatch):
    assert client.post("/api/llm/chat/completions", json={"messages": [{"role": "user", "content": "x"}]}).status_code == 503
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODELS", "model-a")
    fake_client(monkeypatch, llm_proxy, lambda r: httpx.Response(200, text=SSE))
    monkeypatch.setattr(llm_proxy, "PER_VISITOR", 2)
    llm_proxy._visitor_calls.clear()
    codes = [client.post("/api/llm/chat/completions", json={"messages": [{"role": "user", "content": f"q{i}"}]}).status_code
             for i in range(3)]
    assert codes == [200, 200, 429]
    refused = client.post("/api/llm/chat/completions", json={"messages": [{"role": "user", "content": "q9"}]})
    assert refused.headers["content-type"].startswith("text/plain")   # the runtime shows this sentence as it is
    assert client.post("/api/llm/chat/completions", content=b"not json").status_code == 400


# ---------- GBIF cache ----------

def test_gbif_cache(client, monkeypatch):
    calls = []

    def gbif_api(request: httpx.Request):
        calls.append(str(request.url))
        assert "evil" not in str(request.url)               # unknown parameters are dropped
        return httpx.Response(200, json={"usageKey": 2440735})
    fake_client(monkeypatch, gbif, gbif_api)

    url = "/api/gbif/species/match?name=Balaenoptera%20musculus&rank=SPECIES&strict=true&evil=1"
    first = client.get(url)
    assert first.json()["usageKey"] == 2440735 and first.headers["x-cache"] == "MISS"
    second = client.get(url)
    assert second.headers["x-cache"] == "HIT" and len(calls) == 1
    assert client.get("/api/gbif/occurrence/download").status_code == 404   # only the two paths the map uses
