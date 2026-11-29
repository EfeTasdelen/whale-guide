# Deepwatch: project context

Claude Code reads this file at the start of every session.

## What this is

**Deepwatch** (formerly "Whale Guide" / "Balina Rehberi") is an interactive website about 12 whale species, built as an entry for the **Open Agentic Web Challenge** by Cognizant AI Lab.

- Challenge: https://cognizant-agenticweb.devpost.com/ (rules: /rules)
- Spec the site must follow: https://github.com/cognizant-ai-labs/agentic-web (version of 2026-11-11)
- **Deadline: 2027-01-11, 16:00 UTC (19:00 Istanbul)**
- Repo: https://github.com/Volkansari3/whale-guide (repo name unchanged; the site is now called Deepwatch)

The visitor "dives" from the surface to 3,000 m and meets the whales that live in each depth zone. A team of AI agents in a chat panel can answer questions and **act on the page** (filter cards, open a species, show places on the map, play whale sounds).

## What the challenge requires

Submission:
- A public website URL. The site must contain a spec-compliant agent network `.json`, a runtime that runs the network in the browser (a backend is allowed), and a chat UI. A model/key settings screen is optional.
- A written description of the project.
- A public YouTube video under 2 minutes, narrated by the team member (no AI voice-over).
- Screenshots.

Judging: first a pass/fail spec-compliance check, then four criteria worth 25% each: technical implementation, design, potential impact, originality.

Any model or API may be used as long as the project is open source.

## The page

- **Hero**: a blue whale swims across the "Deepwatch" title. The logo is a dark night-blue-to-purple whale tail.
- **Species**: 12 cards in three depth zones (Sunlight 0–200 m, Twilight 200–1,000 m, Midnight below 1,000 m). Each card shows length, weight, record dive, IUCN status, best months and sources. All 12 species have a real NOAA recording (bowhead and gray from NOAA AFSC, the rest from NOAA NEFSC "Sounds in the Ocean"). Filters by feeding type, status and month.
- **Side by side**: the chosen whale shown to scale next to a city bus and a person.
- **How deep do they go?**: dive chart after the midnight zone; every whale on one 0–3,000 m axis at its record dive (built in `js/page.js`, `buildDiveChart`). Zone thresholds (200 m, 1,000 m) open the deeper zones. Design pass 1 (2026-11-28); the files before it are in `backup/before-design-1/`.
- **Where and when?**: Leaflet map with 26 whale-watching spots, each with an ethics badge (green: good rules, amber: choose carefully, red: harassment reported) and a "Why?" note with sources. Filter by whale or month; real sightings can be loaded from GBIF.
- **Conservation**: how many species are threatened and why.
- **Ask the Guide**: the chat panel with a live drawing of the agent network.

## The agents

The visitor only talks to the **Guide** (the "front man"). The Guide routes the question to an expert in the background:

| Agent | Job |
|---|---|
| Guide | Talks to the visitor, understands the question, hands it to the right expert, returns the answer |
| Species Expert | Facts about a species (size, dive, diet, fun fact); highlights its card |
| Trip Planner | Where and when to see a whale; marks spots on the map, filters by month |
| Conservation Expert | Threatened species and threats; filters the cards |
| Sea Advisor | Lives on a second site, "Ocean Conditions". The Trip Planner may ask it about sea conditions only after the visitor consents. **Not built yet.** |

Site actions the agents call as tools (each has a purpose and a JSON Schema): `filterSpecies`, `goToSpecies`, `showOnMap`, `showSightings`, `getSpeciesInfo`, `playSound`.

## Status (2026-11-28)

Done:
- Design and content of the whole page. PR #1 (size comparison) and PR #2 (ethics badges) from a collaborator are merged on GitHub.
- Renamed to Deepwatch, darker logo, removed the whale fly-by that appeared when the chat said "Show me the blue whale". **Only local, not pushed yet.**
- Official challenge runtime added; agent network files (Guide + 3 experts) pass the challenge's validator. The chat panel has two tabs: **Live AI** (real agents) and **Scripted demo** (keyword-matching fallback).
- Live AI works with a free **Groq** key (Gemini's free model kept returning 503). The key is pasted in the chat panel's ⚙ settings and stays only in the browser, never in a file.

Known issues / next steps (ask before doing any of them):
- Groq free tier: about 7,000 input tokens per minute, one request is about 6,000 tokens, so back-to-back questions can hit HTTP 429. The backend proxy now waits and retries, switches models and caches identical conversations; smaller prompts and tool schemas would still help.
- Build the Sea Advisor as a real second site (port 5501) with a real consent step.
- **Backend built (2026-11-28, Python FastAPI, `backend/`)**: LLM proxy (`/api/llm`, publisher-funded, so visitors need no key), GBIF cache (`/api/gbif`), data API over SQLite (`/api/species`, `/api/regions`, `/api/zones`, `/api/months/{m}`). Tested with fakes (`pytest backend`) and end to end in a browser against a mock model. Still to do: put a real Groq key in `backend/.env` and try it, then host it (Render/Railway free tiers sleep when idle; cold start 30-50 s).
- No `LICENSE` file at the project root yet (the challenge requires open source).
- Design review: the map's "Why?" popup gets cut off at the top; the sticky filter bar is transparent and overflows on mobile; 11 whale images are still hotlinked and should be copied into the repo (all sounds are local now); the footer's "draft" sentence.
- Push to GitHub at the end. The local repo has no commits yet and differs from GitHub `main`, so it must be synced first. Never merge with `-X ours` (the old push-to-github.bat did, and was deleted on 2026-11-28): it could silently drop the collaborator's merged PRs.

## Files you'll touch most

| Path | What |
|---|---|
| `index.html` | Page skeleton |
| `css/style.css` | All styling; colours/fonts are tokens in `:root` |
| `data/whales.json` | Source data. After editing, run `python tools/copy_data.py` to regenerate `js/data.js` |
| `js/page.js`, `js/map.js`, `js/scene.js`, `js/swim.js`, `js/sound.js` | Cards, map, animations, sound |
| `js/actions.js` | Site actions (tools for the agents) |
| `js/chat.js`, `js/agentnet.js`, `js/receipts.js` | Chat panel, scripted demo, network drawing, action receipts in the chat |
| `agent-manifest.json`, `deepwatch.network.json`, `deepwatch.hocon` | Agent network definition (challenge spec) |
| `site.js`, `site-actions.js`, `runtime/`, `js/model-fallback.js` | Runtime wiring, actions bridge, model retry/fallback |
| `tools/serve.py`, `start.bat` | Local server (start.bat runs the backend when `.venv` exists, else serve.py) |
| `backend/` | FastAPI: `app.py` (site + manifest + routers), `llm_proxy.py`, `gbif.py`, `data_api.py`, `db.py` + `schema.sql` (SQLite, rebuilt from data/whales.json), `test_api.py`. Key in `backend/.env` (gitignored; template `.env.example`) |
| `tools/check_runtime.py` | Checks runtime files and served MIME types |
| `audio/` | All 12 NOAA recordings, local so the spectrogram (js/sound.js) can analyse them; the browser cannot analyse sounds from other sites. Blue is cut to 0–44 s; bowhead, humpback, orca, minke to 25 s. The NOAA link is in each sound's `original` field |

`runtime/` is the challenge's code, copied unchanged: do not edit it.

## How to run

No build step. From the project folder:

```
python tools\serve.py 5520
```

Then open http://localhost:5520. On Windows, `start.bat` does the same, and uses the backend when it is installed:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn backend.app:app --port 5520      # API docs: /api/docs
.venv\Scripts\python -m pytest backend -q                         # tests, no key needed
``` Use `tools/serve.py`, **not** `python -m http.server` or VS Code's Live Server: on Windows those can serve `.mjs` files as `text/plain`, and then the agent runtime fails to load.

## Working rules (from the owner)

- **Never change files without asking first and getting an explicit OK**, bug fixes included. Propose, then wait.
- Explain what you are doing in simple terms, step by step.
- Site UI and content are in **English**. The owner chats in **Turkish**.
- Work locally; push to GitHub only at the end, together with the owner.
- Never put API keys in files that get committed.
- Use free LLM APIs for now.
