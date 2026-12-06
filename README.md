# US Economic Well-Being Dashboard

An independent, automated dashboard measuring real US economic well-being beyond headline unemployment (U-3)—keeping definitions, revisions, and coverage gaps visible.

**Live site:** https://davidschraedel.github.io/unemployment-dashboard/

## Stack & Structure

- `pipeline/` — Python ingestion, validation, and DuckDB → JSON export (`uv`, `duckdb`, `httpx`, `pytest`)
- `data/` — Archived raw API responses, repo-committed `well_being.duckdb`, and exported JSON
- `web/` — Static editorial frontend (`Astro` + `Chart.js`)
- `.github/workflows/deploy.yml` — GitHub Actions build and deploy to GitHub Pages

## Local Setup

1. **Environment variables:**
   ```sh
   cp .env.example .env
   ```
2. **Run pipeline & tests:**
   ```sh
   cd pipeline
   uv venv && uv pip install -e ".[dev]"
   uv run pytest -v
   uv run ewb-pipeline
   ```
3. **Run frontend:**
   ```sh
   cd web
   npm install
   npm run dev
   ```
   Build static output with `npm run build`.

## Deployment

Deployed to GitHub Pages via `.github/workflows/deploy.yml` (add `BLS_API_KEY` and `FRED_API_KEY` to repository **Settings → Secrets and variables → Actions**).
