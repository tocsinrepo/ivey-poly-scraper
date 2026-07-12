# ivey-poly-scraper

Ivey's data + dashboard for the prediction-market / sports-betting operation.

Two pieces:
1. **`dashboard/`** — a Streamlit dashboard: bankroll curve, betting record & ROI, verified source scorecards, and (v2) a Polymarket wallet leaderboard.
2. **`engine/`** — `poly_scraper.py`, which pulls Polymarket data to rank wallets by sport (MLB / WNBA) using verified holdings — the reliable alternative to scraping the sticky "Top Holders" web UI.

> Not financial advice. Record-keeping + research only. Ivey advises and pre-fills bet slips; a human places every bet.

---

## 🟢 Run it (kid-simple, on your Mac)

Open **Terminal** and paste these, one at a time:

**1) Install (once):**
```
cd ~/Downloads && git clone https://github.com/tocsinrepo/ivey-poly-scraper.git && cd ivey-poly-scraper && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
```

**2) Start the dashboard:**
```
cd ~/Downloads/ivey-poly-scraper && ./venv/bin/streamlit run dashboard/app.py
```
Your browser opens to the dashboard automatically.

**3) (Optional) Refresh Polymarket wallet rankings:**
```
cd ~/Downloads/ivey-poly-scraper && ./venv/bin/python engine/poly_scraper.py --sport mlb --sport wnba
```
This writes `data/wallets.csv`, which the dashboard's **Wallets** tab reads. By default it ranks
wallets by **estimated profit** (a "best wallet" signal), not raw position size. Add
`--rank-by holdings` for a faster run that only ranks by position size.

> ⚠️ This step **must run on your Mac**, not from Cowork — Polymarket's wallet/holder API is
> blocked from Anthropic's cloud sandbox. `est_pl_usd` is an *estimate* from open positions and
> the API is unofficial; treat every wallet as a lead to **vet**, never a blind copy target.

---

## 📁 Layout
```
dashboard/app.py        Streamlit dashboard
engine/poly_scraper.py  Polymarket wallet ranker (public API)
data/                   seed data the dashboard reads (bankroll, results, sources, wallets)
requirements.txt
```

## 🔄 Keeping data current
The `data/*.csv` files are the source of truth for the dashboard. Ivey (in Cowork) updates them from the daily grading, or you edit them by hand. The Karpathy knowledge base (`17 GG Ivey/wiki/`) remains the human-readable log; this repo is the machine/dashboard layer.

## Status
- **v1:** dashboard on real data we already have (bankroll, results, source scorecards). Runs locally.
- **v2 (this):** `poly_scraper.py` ranks MLB/WNBA wallets by **estimated profit**, and the Wallets
  tab reads its output. Seeded with the one researched wallet (@themsnw, LOW-CAUTION). Run step 3
  on your Mac to populate the full leaderboard.
