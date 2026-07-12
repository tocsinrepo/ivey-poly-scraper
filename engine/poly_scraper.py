"""
poly_scraper.py — rank Polymarket wallets by sport (MLB / WNBA) from the public API.

Why this exists: Polymarket has no per-sport leaderboard, and the web "Top Holders"
panel is painful to scrape. This queries the public data/gamma APIs directly, aggregates
holdings per wallet across a sport's markets, and writes data/wallets.csv for the dashboard.

Run (on a machine with internet):
    python engine/poly_scraper.py --sport mlb --sport wnba
    python engine/poly_scraper.py --sport mlb --limit-markets 25 --top 20

NOTE: Polymarket's API is unofficial and endpoint shapes change. If a request 404s,
check the two BASE_* constants below and the field names in `iter_markets`/`fetch_holders`.
"Top holder" = biggest position, NOT best record — treat output as a lead list to VET,
never as blind copy targets. Not financial advice.
"""
from __future__ import annotations
import argparse
import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

import requests

BASE_GAMMA = "https://gamma-api.polymarket.com"   # markets / events metadata
BASE_DATA = "https://data-api.polymarket.com"     # holders / positions
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

SPORT_TAGS = {"mlb": "mlb", "wnba": "wnba", "nba": "nba", "nfl": "nfl",
              "soccer": "soccer", "tennis": "tennis"}

session = requests.Session()
session.headers.update({"User-Agent": "ivey-poly-scraper/1.0"})


def get(url, params=None, tries=3):
    for i in range(tries):
        try:
            r = session.get(url, params=params, timeout=25)
            if r.status_code == 200:
                return r.json()
            time.sleep(1.0 + i)
        except requests.RequestException:
            time.sleep(1.0 + i)
    return None


def iter_markets(sport: str, limit_markets: int):
    """Yield (condition_id, question) for active markets tagged with the sport."""
    tag = SPORT_TAGS.get(sport, sport)
    # Gamma: closed=false, tag filter; paginate a bit.
    out, offset = [], 0
    while len(out) < limit_markets:
        js = get(f"{BASE_GAMMA}/markets",
                 {"closed": "false", "active": "true", "limit": 100,
                  "offset": offset, "tag": tag})
        if not js:
            break
        rows = js if isinstance(js, list) else js.get("data", [])
        if not rows:
            break
        for m in rows:
            cid = m.get("conditionId") or m.get("condition_id") or m.get("id")
            q = m.get("question") or m.get("title") or ""
            if cid:
                out.append((cid, q))
        offset += 100
        if len(rows) < 100:
            break
    return out[:limit_markets]


def fetch_holders(condition_id: str, top: int = 25):
    """Return list of (wallet, handle, amount_usd) for a market's top holders."""
    js = get(f"{BASE_DATA}/holders", {"market": condition_id, "limit": top})
    if not js:
        return []
    # response may be {"holders": [...]} or a list, and may split by token/outcome
    buckets = js.get("holders", js) if isinstance(js, dict) else js
    rows = []
    for grp in (buckets if isinstance(buckets, list) else [buckets]):
        items = grp.get("holders", [grp]) if isinstance(grp, dict) and "holders" in grp else \
                (grp if isinstance(grp, list) else [grp])
        for h in items:
            if not isinstance(h, dict):
                continue
            wallet = h.get("proxyWallet") or h.get("wallet") or h.get("address")
            handle = h.get("name") or h.get("pseudonym") or ""
            amt = h.get("amount") or h.get("value") or h.get("shares") or 0
            try:
                amt = float(amt)
            except (TypeError, ValueError):
                amt = 0.0
            if wallet:
                rows.append((wallet, handle, amt))
    return rows


def rank_sport(sport: str, limit_markets: int, top: int):
    markets = iter_markets(sport, limit_markets)
    print(f"[{sport}] {len(markets)} markets", file=sys.stderr)
    holdings = defaultdict(float)
    handles = {}
    mkt_count = defaultdict(int)
    for cid, q in markets:
        for wallet, handle, amt in fetch_holders(cid, top):
            holdings[wallet] += amt
            mkt_count[wallet] += 1
            if handle:
                handles[wallet] = handle
        time.sleep(0.25)
    ranked = sorted(holdings.items(), key=lambda kv: kv[1], reverse=True)
    return [
        {"wallet": w, "handle": handles.get(w, ""), "sport": sport,
         "markets": mkt_count[w], "total_holdings_usd": round(v, 2),
         "est_pl_usd": "", "verified_record": "", "weight": "UNVETTED"}
        for w, v in ranked[:top]
    ]


def main():
    ap = argparse.ArgumentParser(description="Rank Polymarket wallets by sport.")
    ap.add_argument("--sport", action="append", default=[], help="mlb, wnba, nba, nfl ...")
    ap.add_argument("--limit-markets", type=int, default=20)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--out", default=str(DATA_DIR / "wallets.csv"))
    args = ap.parse_args()
    sports = args.sport or ["mlb", "wnba"]

    all_rows = []
    for sp in sports:
        all_rows.extend(rank_sport(sp, args.limit_markets, args.top))

    cols = ["wallet", "handle", "sport", "markets",
            "total_holdings_usd", "est_pl_usd", "verified_record", "weight"]
    with open(args.out, "w", newline="") as f:
        wtr = csv.DictWriter(f, fieldnames=cols)
        wtr.writeheader()
        wtr.writerows(all_rows)
    print(f"Wrote {len(all_rows)} rows -> {args.out}")
    if not all_rows:
        print("No rows. The unofficial API may have changed — check BASE_* + field names "
              "in fetch_holders(). See module docstring.", file=sys.stderr)


if __name__ == "__main__":
    main()
