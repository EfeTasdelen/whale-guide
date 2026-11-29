-- Deepwatch database (SQLite).
-- The content tables are filled from data/whales.json by backend/db.py (seed). data/whales.json stays the
-- source you edit; the database is rebuilt from it whenever the JSON changes.
-- The two cache tables keep answers from GBIF and the AI model, so repeated questions are fast and cheap.

PRAGMA foreign_keys = ON;

-- ---------- Look-up tables ----------
CREATE TABLE IF NOT EXISTS conservation_codes (
  code TEXT PRIMARY KEY,                 -- CR, EN, VU, NT, LC, DD
  name TEXT NOT NULL                     -- "Critically endangered"
);

CREATE TABLE IF NOT EXISTS depth_zones (
  id          TEXT PRIMARY KEY,          -- sunlight, twilight, midnight
  name        TEXT NOT NULL,
  top_m       INTEGER NOT NULL,
  bottom_m    INTEGER NOT NULL,
  description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ethics_ratings (
  rating  TEXT PRIMARY KEY,              -- good, caution, concern
  meaning TEXT NOT NULL
);

-- ---------- Species ----------
CREATE TABLE IF NOT EXISTS species (
  id              TEXT PRIMARY KEY,      -- "blue"
  name            TEXT NOT NULL,
  scientific_name TEXT NOT NULL,
  length_min_m    REAL NOT NULL,
  length_max_m    REAL NOT NULL,
  weight_min_t    REAL NOT NULL,
  weight_max_t    REAL NOT NULL,
  teeth           TEXT NOT NULL CHECK (teeth IN ('baleen', 'toothed')),
  diet            TEXT NOT NULL,
  status          TEXT NOT NULL REFERENCES conservation_codes(code),
  dive_typical_m  INTEGER NOT NULL,
  dive_record_m   INTEGER NOT NULL,
  depth_zone      TEXT NOT NULL REFERENCES depth_zones(id),
  summary         TEXT NOT NULL,
  fun_fact        TEXT NOT NULL,
  image           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS species_sources (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  species_id TEXT NOT NULL REFERENCES species(id) ON DELETE CASCADE,
  name       TEXT NOT NULL,
  url        TEXT NOT NULL
);

-- One recording per species (1:1 with species)
CREATE TABLE IF NOT EXISTS sounds (
  species_id TEXT PRIMARY KEY REFERENCES species(id) ON DELETE CASCADE,
  url        TEXT NOT NULL,              -- local file in audio/
  original   TEXT,                       -- where NOAA publishes it
  label      TEXT NOT NULL,
  note       TEXT NOT NULL,
  credit     TEXT NOT NULL,
  source     TEXT NOT NULL
);

-- ---------- Watching spots ----------
CREATE TABLE IF NOT EXISTS regions (
  id                       TEXT PRIMARY KEY,   -- "azores"
  name                     TEXT NOT NULL,
  country                  TEXT NOT NULL,
  lat                      REAL NOT NULL,
  lng                      REAL NOT NULL,
  ocean_conditions_region  TEXT,
  ethics_rating            TEXT NOT NULL REFERENCES ethics_ratings(rating),
  ethics_reason            TEXT NOT NULL,
  ethics_tip               TEXT NOT NULL,
  ethics_checked           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS region_sources (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  region_id TEXT NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
  label     TEXT NOT NULL,
  url       TEXT NOT NULL
);

-- ---------- Sightings: which species at which spot in which month ----------
-- The many-to-many link between species and regions. Each month is its own row,
-- so "who can I see in March?" is a plain WHERE month = 3.
CREATE TABLE IF NOT EXISTS sightings (
  species_id TEXT    NOT NULL REFERENCES species(id) ON DELETE CASCADE,
  region_id  TEXT    NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
  month      INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
  PRIMARY KEY (species_id, region_id, month)
);
CREATE INDEX IF NOT EXISTS sightings_by_month  ON sightings(month);
CREATE INDEX IF NOT EXISTS sightings_by_region ON sightings(region_id);

-- ---------- Caches ----------
CREATE TABLE IF NOT EXISTS gbif_cache (
  key        TEXT PRIMARY KEY,           -- GBIF path + query
  body       TEXT NOT NULL,              -- the JSON answer
  fetched_at INTEGER NOT NULL            -- unix seconds
);

CREATE TABLE IF NOT EXISTS llm_cache (
  key        TEXT PRIMARY KEY,           -- hash of the conversation and tools
  model      TEXT NOT NULL,
  body       TEXT NOT NULL,              -- the streamed answer, replayed as it came
  created_at INTEGER NOT NULL
);

-- Bookkeeping: which version of whales.json the content tables were built from
CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
