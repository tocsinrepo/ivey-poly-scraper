# ivey-poly-scraper

Ivey's data + dashboard for the prediction-market / sports-betting operation.

Two pieces:
1. **`dashboard/`** — a Streamlit dashboard: bankroll curve, betting record & ROI, verified source scorecards, and (v2) a Polymarket wallet leaderboard.
2. **`engine/`** — `poly_scraper.py`, which pulls Polymarket data to rank wallets by sport (MLB / WNBA) using verified holdings — the reliable alternative to scraping the sticky "Top Holders" web UI.

> Not financial advice. Record-keeping + research only. Ivey advises and pre-fills bet slips; a human places every bet.

## Run it (on your Mac)
```
cd ~/Downloads && git clone https://github.com/tocsinrepo/ivey-poly-scraper.git && cd ivey-poly-scraper && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
./venv/bin/streamlit run dashboard/app.py
```
Optional wallet refresh:
```
./venv/bin/python engine/poly_scraper.py --sport mlb --sport wnba
```

## Layout
- `dashboard/app.py` — Streamlit dashboard
- `engine/poly_scraper.py` — Polymarket wallet ranker (public API)
- `data/` — seed data the dashboard reads (bankroll, results, sources, wallets)

## Status
- v1: dashboard on real data (bankroll, results, source scorecards), runs locally.
- v2: wire scraper output into the Wallets tab for a live MLB/WNBA wallet leaderboard.
