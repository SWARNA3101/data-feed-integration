# Real-Time Data Feed Integration & Reporting

A modular pipeline that integrates multiple live data APIs, validates and
normalizes their responses, and produces clean CSV/HTML reports with
automated health alerts.

**Stack:** Node.js (fetch layer) · Python + Pydantic (validation/transform) · Pandas (reporting)

## Architecture

```
Live APIs (weather, forex, crypto)
        │
        ▼
Node.js fetchers  ──►  retry + timeout + structured error logging
        │  (raw JSON)
        ▼
Python validators ──►  Pydantic schema check per source
        │  (validated data)
        ▼
Python transformers ──►  normalize into one common record shape
        │  (normalized JSON)
        ▼
Report generator  ──►  CSV (Power BI/Tableau-ready) + HTML summary + health alerts
```

## Why it's built this way

- **Modular / reusable across domains** — adding a new data source (a 4th
  business domain, say) means writing one small fetcher file, one Pydantic
  schema, and one transform function. The report layer never changes because
  everything funnels into a single normalized record shape:
  `{source, domain, metric, value, unit, observed_at}`.
- **Response validation** — every payload is checked against a Pydantic
  schema before it's trusted. Bad data gets logged and skipped, not
  silently propagated into a report.
- **Error handling** — the fetch layer retries with exponential backoff,
  respects timeouts, and returns a structured failure object instead of
  throwing — so one dead API never takes down the whole run. Health checks
  in the report flag exactly which source failed and why.

## Currently configured sources
| Source | Domain | API |
|---|---|---|
| Weather | Operations / Environmental | Open-Meteo |
| Forex | Finance | Frankfurter (ECB rates) |
| Crypto | Markets | CoinGecko |

None require an API key, so it runs out of the box.

## Quickstart
```bash
npm install
node fetchers/run_fetchers.js

pip install -r requirements.txt
python pipeline/pipeline.py
python reports/report_generator.py
```
Outputs land in `reports/output/`.

See `docs/HANDOVER.md` for maintenance instructions and how to add a new source.

## Note on this sandbox build
This version was validated end-to-end using synthetic raw payloads (including
a deliberately simulated fetch failure) because the build environment's
network is restricted to package registries only. The Node.js fetch layer is
untested against live endpoints in *this* environment — run it on a machine
with normal internet access to pull real data. The validation → transform →
report chain downstream of that is fully tested and working.
