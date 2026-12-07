# Bluebird Bikes — order pipeline

A small batch data pipeline built as a learning project:

```
storefront CSVs ─► lake (dt= partitions) ─► raw ─► staging ─► marts ─► docs/data.json ─► GitHub Pages
```

* **Sources**: 30 days of order exports (CSV) plus a product catalog (JSON)
* **Warehouse**: DuckDB (a single file, no server)
* **Transformations**: plain SQL models in `src/models/`
* **Orchestration**: `src/pipeline.py`, with a run log in `meta.pipeline_runs`
* **Quality**: 8 checks in `src/quality.py`, error-severity failures stop the run
* **Serving**: `src/export.py` writes `docs/data.json` for the static dashboard

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m src.generate_sources   # create 30 days of (deliberately messy) source data
python -m src.pipeline run       # ingest -> enrich -> load -> transform -> quality
python -m src.pipeline status    # what ran, when, and whether it worked
python -m src.export             # refresh docs/data.json
```

Open `docs/index.html` (or serve it with `python -m http.server -d docs`) to see the dashboard.

## Test

```bash
python -m pytest -q
```

## Publish the dashboard (GitHub Pages)

1. Push this repo to GitHub.
2. Settings → Pages → Source: **Deploy from a branch**, branch `main`, folder **/docs**.
3. The `nightly-pipeline` workflow rebuilds and commits `docs/data.json` every day.

## Layout

```
src/config.py            every path and constant
src/db.py                opens DuckDB, creates schemas and bookkeeping tables
src/generate_sources.py  stands in for the storefront's nightly export
src/ingest.py            copies new files into the lake, exactly once
src/load.py              loads the lake into the raw schema
src/transform.py         runs the SQL models in dependency order
src/enrich.py            fetches FX rates, with retries and a cache fallback
src/quality.py           data quality gates
src/pipeline.py          orchestration + run log
src/export.py            writes the dashboard JSON
src/models/*.sql         staging, dimensions, facts and marts
tests/test_pipeline.py   tests for the cleaning rules and the FX maths
versions/                earlier versions of files shown in the guide
```
