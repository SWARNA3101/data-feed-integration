# Handover & Maintenance Guide

## What this system does
Pulls live data from multiple external APIs (weather, forex, crypto), validates
and normalizes it into one common record format, then produces CSV/HTML
reports and health alerts. Runs in two stages: Node.js fetch layer → Python
validation/transform/report layer.

## Running it end-to-end
```bash
npm install
node fetchers/run_fetchers.js       # writes pipeline/raw/<source>_latest.json

pip install -r requirements.txt
python pipeline/pipeline.py         # writes pipeline/normalized/normalized_latest.json
python reports/report_generator.py  # writes reports/output/report_latest.{csv,html}
```

## How to add a new data source
1. Add an entry under `sources:` in `config/sources.yaml` (base_url, params, schema name, timeout, retries).
2. Write `fetchers/<name>_fetcher.js` extending `BaseFetcher` — implement `buildUrl()` and `parseResponse()`.
3. Register it in `FETCHER_REGISTRY` in `fetchers/run_fetchers.js`.
4. Add a matching Pydantic schema in `pipeline/validators.py` and register it in `SCHEMA_REGISTRY`.
5. Add a `transform_<name>()` function in `pipeline/transformers.py` that returns records in the common
   `{source, domain, metric, value, unit, observed_at}` shape, and register it in `TRANSFORMER_REGISTRY`.

No changes are needed anywhere else — the pipeline and report layer are schema-agnostic.

## What to do if a source starts failing
1. Check `logs/fetch.log` for the specific error (timeout, HTTP status, malformed JSON).
2. Check `reports/output/health_latest.json` — it flags any source with 0 records and the underlying error.
3. Common causes: the free API's rate limit was hit, the upstream API changed its response shape (update
   the fetcher's `parseResponse()` and/or the Pydantic schema), or the endpoint is temporarily down (retries
   in `base_fetcher.js` already handle transient failures — 3 attempts with exponential backoff by default).
4. A source failing does NOT stop the pipeline — other sources still process and report normally. This is
   intentional (see `pipeline.py`, each source is wrapped independently).

## Where things live
| What | Where |
|---|---|
| Source config (URLs, params, timeouts) | `config/sources.yaml` |
| Raw API responses | `pipeline/raw/<source>_latest.json` |
| Fetch logs | `logs/fetch.log` |
| Pipeline logs | `logs/pipeline.log` |
| Normalized data | `pipeline/normalized/normalized_latest.json` |
| Final reports | `reports/output/` |

## API keys
None of the currently configured sources (Open-Meteo, Frankfurter, CoinGecko) require an API key. If a future
source needs one, store it in a `.env` file (not committed) and read it via `process.env` in the fetcher —
never hardcode it in `sources.yaml`.

## Known limitations
- `pipeline/raw/` and `pipeline/normalized/` only ever hold the *latest* run (no historical archive yet).
  For trend reporting over time, append timestamped copies instead of overwriting.
- Scheduling (cron / Task Scheduler / GitHub Actions) is not wired up in this version — this repo runs
  on manual invocation. Each source config already has a `poll_interval_minutes` field ready to plug into
  a scheduler.
