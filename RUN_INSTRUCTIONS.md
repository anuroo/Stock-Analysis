# Run Instructions

## Setup
This project uses a local Python virtual environment and auto-installs missing dependencies on run.

## One-command run
From the project root:
```bash
./run_app.sh
```

What it does:
- Creates `.venv` if missing
- Installs dependencies from `requirements.txt`
- Starts FastAPI on port `8000`

## Access
Open:
- `http://localhost:8000/signup.html`
- `http://localhost:8000/login.html`
- `http://localhost:8000/dashboard.html`

## Notes
- If `python3` is missing, install Python 3.x first.
- To stop the server, press `Ctrl+C`.
- Update dependencies in `requirements.txt` as needed.

## Sector Mapping (to avoid \"Unmapped\")
By default, sector mapping is built from the sector stock files in:\n
`/Users/anuroop/Downloads/Relative Performance 2/Sectors/*/*Stocks*.xlsx`

If a stock is not present in those files, it will show as `Unmapped`.
To make sector details accurate for all stocks, add a mapping file in the project root:
- `sector_mapping.csv` or `sector_mapping.xlsx` or `sector_mapping.json`

Expected columns (case-insensitive):
- `Symbol` (or `Stock`/`Name`)
- `Sector`
- Optional: `YahooTicker`

These mappings override folder-derived mappings.

## Backend Data Access
Data sources:
- Users DB: `/Users/anuroop/Downloads/Relative Performance 2/app.db`
- Sector data: `/Users/anuroop/Downloads/Relative Performance 2/Sectors/`
- Nifty 500 data: `/Users/anuroop/Downloads/Relative Performance 2/Nifty 500/`
- Metadata: `/Users/anuroop/Downloads/Relative Performance 2/metadata.json`

APIs:
- `GET /api/stocks` (JWT required)
- `GET /api/sectors` (JWT required)
- `GET /api/metadata`
