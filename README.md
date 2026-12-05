# Deepwatch

An interactive guide to twelve whale species, built for the **Open Agentic Web Challenge**.
Dive from the surface to 3,000 metres, meet the whales that live at each depth, compare their sizes,
listen to their real underwater sounds, and find the place and month to see them in the wild.

> The site publishes its agent network (`deepwatch.network.json`) and runs it in the browser with the
> challenge's runtime (`runtime/`). The live agents need an AI key; without one, the chat falls back to a scripted demo.

## Quick start

No build step. The site runs on any static server; the optional Python backend adds the free Guide, a GBIF cache
and a data API. Pick one:

| Way | How |
|---|---|
| **Windows** | Double-click `start.bat`. It serves the site on <http://localhost:5520> and opens it, with the backend if it is installed. |
| **With the backend** | Once: `python -m venv .venv` and `.venv\Scripts\python -m pip install -r requirements.txt`, then copy `backend/.env.example` to `backend/.env` and add a free Groq key. Run `start.bat`, or `.venv\Scripts\python -m uvicorn backend.app:app --port 5520`. |
| **Any OS** | `python tools/serve.py 5520` (Python 3.8+), or `npm start` (Node.js), then open <http://localhost:5520>. |
| **Double-click** | Open `index.html` in your browser. The page works, but the live agents and GBIF sightings do not. |

The live agents (ES modules) need a local server, not a double-click. Use `tools/serve.py`, not `python -m http.server`
or VS Code's Live Server: on Windows those can send `.mjs` files with the wrong type, and the agent runtime then fails
to load. `tools/serve.py` also sends the CORS headers that let other agent sites call this one.

You need a modern browser (Chrome, Edge, Firefox, Safari) and an internet connection for the map imagery, the fonts,
the whale images, GBIF sightings and the AI model. The libraries are stored in `vendor/`, so nothing is downloaded at
build time: GSAP + ScrollTrigger 3.12.5 (animations) and Leaflet 1.9.4 (map). The second site, Flukeline Whale Tours
(tour booking), lives in its own repository,
[EfeTasdelen/flukeline-whale-tours](https://github.com/EfeTasdelen/flukeline-whale-tours), and runs on <http://127.0.0.1:5530>.

## The backend (backend/, optional)

A small FastAPI app that serves the site and adds three things. API docs: <http://localhost:5520/api/docs>.

| Part | Endpoints | What it does |
|---|---|---|
| LLM proxy | `POST /api/llm/chat/completions` | Lets visitors use the live agents with no key of their own. The manifest served at `/agent-manifest.json` marks `/api/llm` as the site-paid router (`llm_router.publisher_funded`), so the runtime sends no visitor key. The proxy adds the site's Groq key (kept in `backend/.env`), picks the model itself, waits and retries when a free model is busy, limits calls per visitor and per day, and replays identical conversations from a cache. |
| GBIF cache | `GET /api/gbif/species/match`, `GET /api/gbif/occurrence/search` | The map's sightings, kept for a day in SQLite (older copies are served if GBIF is down). Without the backend the map calls GBIF directly. |
| Data API | `GET /api/species`, `/api/species/{id}`, `/api/regions`, `/api/regions/{id}`, `/api/zones`, `/api/months/{month}` | The whale data from SQLite, with filters (`?teeth=baleen&status=EN&month=3`). The database (`backend/schema.sql`) is rebuilt from `data/whales.json` whenever the JSON changes. |

Tests (no key or internet needed): `.venv\Scripts\python -m pytest backend -q`

## What is on the page

- **Hero**: a blue whale swims across the title.
- **Species**: 12 cards in three depth zones (Sunlight 0–200 m, Twilight 200–1,000 m, Midnight below 1,000 m).
  Each card has length, weight, record dive, IUCN status, best months, sources and a real NOAA recording.
  The filters at the top narrow them down by feeding type, status or month.
- **Side by side**: pick a whale and see it to scale next to a city bus and a person, who stay in place on a metre ruler.
- **How deep do they go?**: all twelve whales on one depth axis from the surface to 3,000 m, each at its deepest recorded dive.
- **Where and when?**: 26 whale-watching spots on a map. Pick a whale or a month; load real sightings from GBIF.
- **Ocean giants, still fragile**: how many species are threatened and why.
- **Ask the Guide**: the chat panel, with a live drawing of the four agents (Guide, Species Expert, Trip Planner,
  Conservation Expert) and the consent step before talking to the second site (Flukeline Whale Tours).

## The agent network

Built with the challenge's [agentify-website skill](https://github.com/cognizant-ai-labs/agentic-web/tree/main/skills/agentify-website).

| Agent | Job |
|---|---|
| `guide` (front man) | Talks to the visitor and runs the page: filters the cards, goes to a species, shows spots and sightings on the map, plays sounds. Delegates to the three experts |
| `species_expert` | Size, diet, diving and comparisons, read from the site's data |
| `trip_planner` | Where and when to watch a species, preferring spots with good ethics ratings |
| `conservation_expert` | IUCN status and how ethical whale watching is at each spot |

- Network URL: `<site>/deepwatch` (the folder that holds `agent-manifest.json`, then the network name).
- Site actions (`site-actions.js`, wrapping `js/actions.js`), offered to the agents as `website_*` tools:
  reads `listSpecies`, `getSpeciesInfo`, `getSpotEthics`; page changes `filterSpecies`, `goToSpecies`, `playSound`,
  `showOnMap`, `showSightings`. None is irreversible, so none needs a confirmation dialog.
- Model: the visitor chooses it in ⚙ AI model settings. The default is Google AI Studio (`models/gemini-3.8-flash`,
  free tier); Groq and OpenRouter free models also work. The visitor's messages, and the page data the agents read,
  go to that provider. The key stays in the visitor's browser. To stop using a key, select **Delete setup** under
  Advanced settings and close the tab.
- Other agent sites that call this network get no site tools: the Guide answers from its instructions and points to this page.
- The drawing at the top of the chat follows the runtime's trace, so it shows the agents and actions that really run.

Edit `deepwatch.hocon` or `agent-manifest.json`, never the generated files, then rebuild and check:

```shell
node skills/agentify-website/scripts/build_network.mjs <this folder>/deepwatch.hocon --manifest <this folder>/agent-manifest.json
node skills/agentify-website/scripts/build_network.mjs <this folder>/deepwatch.hocon --manifest <this folder>/agent-manifest.json --check
```

When hosted, serve `agent-manifest.json`, `deepwatch.network.json`, `links.json`, `agent-mcp.json` and the two
`.well-known/nsdeploy*.json` files with `Access-Control-Allow-Origin: *`.

## Things to try

- In the chat: "Show me the blue whale", "When can I see humpbacks?", "What can I see in August?", "beluga".
- With Flukeline running (its own `start.bat`): "Find me an ethical humpback tour at Cape Cod Bay on 10 July 2027 for
  2 adults", then "Book the 9 am one". A consent card appears before each contact, and the booking opens Flukeline's
  own window for your details.
- In the browser console (F12), call the site actions directly:
  `filterSpecies({ status: ['EN'] })`, `showOnMap({ month: 1 })`, `goToSpecies({ speciesId: 'cuvier' })`,
  `playSound({ speciesId: 'humpback' })`, and a rejected input: `goToSpecies({ speciesId: 'narwhal' })`.

## Project layout

| Path | What it is |
|---|---|
| `index.html` | Page skeleton |
| `css/style.css` | All styling. Colours and fonts are tokens in `:root` |
| `data/whales.json` | **Source data**: species, watching spots, depth zones, sounds, sources |
| `js/data.js` | Copy of `whales.json` so the site works by double-click. Regenerate it after editing the JSON |
| `js/page.js` | Builds the cards, filters, size line-up and depth gauge |
| `js/map.js` | Leaflet map, month filter, GBIF sightings |
| `js/actions.js` | **Site actions** the agents use: `filterSpecies`, `goToSpecies`, `showOnMap`, `showSightings`, `getSpeciesInfo`, `playSound`. Each has a purpose, a JSON Schema input and an effect type |
| `js/scene.js` | Hero whale animation and marine snow |
| `js/swim.js` | The card and line-up whales swimming in place |
| `js/sound.js` | Whale sound player, with a live spectrogram under the card while a sound plays |
| `js/agentnet.js` | The live agent network drawing in the chat panel |
| `js/chat.js` | Scripted demo chat (no key needed) and its consent dialog |
| `js/receipts.js` | Action receipts: a small line in the chat for each change an agent makes to the page ("Map · 4 spots for Blue whale") |
| `site.js` | Boots the agent runtime in the chat panel and drives the network drawing from its trace |
| `site-actions.js` | Registers the site actions with the runtime as `website_*` tools |
| `js/model-fallback.js` | Retries the AI model and falls back to another one when the provider is busy |
| `deepwatch.hocon` | **Source** of the agent network |
| `deepwatch.network.json` | The published agent network (generated from the `.hocon`) |
| `agent-manifest.json`, `links.json` | Public manifest: network, front agent, default model router, peer policy |
| `agent-mcp.json`, `.well-known/`, `bridge/` | Discovery files and the page other agent sites load (generated) |
| `runtime/` | The challenge's browser runtime, copied unchanged (Apache 2.0) |
| `js/ranges.js`, `tools/build_ranges.js` | Approximate species ranges (built from Natural Earth coastlines) |
| `vendor/` | GSAP 3.12.5 and Leaflet 1.9.4, stored locally |
| `img/` | Logo and the right whale image (the other whale images are still hotlinked) |
| `audio/` | All twelve NOAA recordings, stored here so the spectrogram can read them; the five longest are shortened to 25–44 s. The original link is in each sound's `original` field |
| `tools/serve.py`, `start.bat` | Local server with the right file types and CORS headers (start.bat uses the backend when it is installed) |
| `backend/app.py` | FastAPI app: serves the site, the manifest with the LLM proxy, and the API routers below |
| `backend/llm_proxy.py`, `backend/gbif.py`, `backend/data_api.py` | LLM proxy to Groq, GBIF cache, whale data API |
| `backend/db.py`, `backend/schema.sql` | SQLite database: tables, loading `data/whales.json`, cache helpers |
| `backend/test_api.py`, `backend/.env.example` | Tests, and where the Groq key goes (`backend/.env`, never committed) |
| `tools/copy_data.py` | Copies `data/whales.json` into `js/data.js` |
| `tools/check_runtime.py` | Checks that the runtime files are unchanged and that the server sends them with the right types |

## Editing the data

1. Change `data/whales.json`.
2. Run `python tools/copy_data.py` (or `npm run data`) to update `js/data.js`. The backend's database reloads itself.
3. Reload the page.

To rebuild the range shapes on the map (Node.js): `npm install`, then `npm run ranges` (`tools/build_ranges.js`).

## Working together

1. Clone: `git clone https://github.com/Volkansari3/whale-guide.git`
2. Make a branch for your change: `git checkout -b my-change`
3. Commit and push it: `git push -u origin my-change`
4. Open a Pull Request on GitHub. Keep `main` working: merge only after the page has been checked in a browser.

## Credits

- Whale sounds: NOAA Fisheries, "Sounds in the Ocean" (Northeast Fisheries Science Center, Passive Acoustics Branch) and its partners;
  bowhead and gray whale from the NOAA Alaska Fisheries Science Center, Marine Mammal Laboratory.
- Facts: NOAA Fisheries and the IUCN Red List, plus the papers listed on each card.
- Live sightings: GBIF.org. Map imagery: Esri, Maxar, Earthstar Geographics. Coastlines: Natural Earth.
- Whale images were generated with AI for this site.

## Known gaps

- Eleven whale images still load from an external server; they should be copied into the project before launch.
- The second site, Flukeline Whale Tours (own repository), is a first trial with sample tours. The third site (sighting
  reports) is not built yet. The scripted demo chat (no key) still shows the old Ocean Conditions example.
