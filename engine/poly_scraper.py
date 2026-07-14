"""
poly_scraper.py — rank Polymarket wallets by sport (MLB / WNBA) from the public API.

Why this exists: Polymarket has no per-sport leaderboard, and the web "Top Holders"
panel is painful to scrape. This queries the public data/gamma APIs directly, aggregates
holdings per wallet across a sport's markets, and writes data/wallets.csv for the dashboard.

Run (on a machine with internet):
    python engine/poly_scraper.py --sport mlb --sport wnba        # ranks by est. profit
    python engine/poly_scraper.py --sport mlb --rank-by holdings  # faster: position size only
    python engine/poly_scraper.py --sport mlb --limit-markets 25 --top 20

NOTE: Polymarket's API is unofficial and endpoint shapes change. If a request 404s,
check the two BASE_* constants below and the field names in `iter_markets`/`fetch_holders`.
"Top holder" = biggest position, NOT best record — treat output as a lead list to VET,
never as blind copy targets. Not financial advice.

VETTING CAVEAT (learned the hard way): a wallet is tagged with a sport if it HOLDS that
sport's markets, but its profit may come from elsewhere. Our top "MLB" wallet (mooseborzoi)
turned out to be a World Cup soccer sharp who only dabbles in MLB. Always check WHAT a
wallet's P&L actually came from (via /positions) before trusting the sport label.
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
    """Yield (condition_id, question) for active markets under a sport.

    Two bugs fixed here, both learned live:
    1. gamma /markets?tag=<sport> silently IGNORES the tag and returns the default
       (non-sport) market list — that made every sport look identical. Use
       /events?tag_slug=<sport>, which really filters; each event carries a nested
       `markets` array with conditionId values.
    2. Order by volume24hr, NOT startDate. Ordering by date surfaces upcoming games
       that have ZERO holders (nobody's bet yet) — the scraper wrote 0 rows. The
       liquid markets (futures + active games) are where the holders are.
    """
    tag = SPORT_TAGS.get(sport, sport)
    out, offset, seen = [], 0, set()
    while len(out) < limit_markets:
        js = get(f"{BASE_GAMMA}/events",
                 {"closed": "false", "active": "true", "limit": 50,
                  "offset": offset, "tag_slug": tag,
                  "order": "volume24hr", "ascending": "false"})  # liquid markets actually have holders
        if not js:
            break
        events = js if isinstance(js, list) else js.get("data", [])
        if not events:
            break
        for ev in events:
            for m in (ev.get("markets") or []):
                cid = m.get("conditionId") or m.get("condition_id")
                q = m.get("question") or ev.get("title") or ""
                if cid and cid not in seen:
                    seen.add(cid)
                    out.append((cid, q))
        offset += 50
        if len(events) < 50:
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


def fetch_wallet_pnl(wallet: str):
    """Estimate a wallet's realized+unrealized P&L (USD) from its open positions.

    Uses data-api /positions?user=<wallet> and sums the per-position cashPnl.
    Note: cashPnl includes UNREALIZED gains on open positions; check realizedPnl
    separately when vetting (see the module-level VETTING CAVEAT).
    """
    js = get(f"{BASE_DATA}/positions", {"user": wallet, "limit": 500})
    if not js:
        return None
    items = js.get("positions", js) if isinstance(js, dict) else js
    if not isinstance(items, list):
        return None
    total = 0.0
    seen = False
    for p in items:
        if not isinstance(p, dict):
            continue
        val = p.get("cashPnl", p.get("realizedPnl", p.get("pnl")))
        if val is None:
            continue
        try:
            total += float(val)
            seen = True
        except (TypeError, ValueError):
            continue
    return round(total, 2) if seen else None


def is_sane(row):
    """Reject artifact wallets (AMM/system/units-bug). Open-position paper P&L
    cannot realistically dwarf current holdings, and nobody is +$20M unrealized
    on a sports market. This is what kept an impossible $11B row off the board."""
    pl = row["est_pl_usd"]
    if pl == "":
        return True
    try:
        pl = float(pl)
    except (TypeError, ValueError):
        return True
    h = row["total_holdings_usd"] or 0
    if abs(pl) > 20_000_000:
        return False
    if h and abs(pl) > 5 * h:
        return False
    return True


def rank_sport(sport: str, limit_markets: int, top: int, rank_by: str = "pl", min_markets: int = 1):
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

    candidates = sorted(holdings.items(), key=lambda kv: kv[1], reverse=True)[: max(top * 3, top)]
    rows = []
    for w, held in candidates:
        if mkt_count[w] < min_markets:      # one-position wallets aren't a track record
            continue
        pnl = fetch_wallet_pnl(w) if rank_by == "pl" else None
        rows.append({
            "wallet": w, "handle": handles.get(w, ""), "sport": sport,
            "markets": mkt_count[w], "total_holdings_usd": round(held, 2),
            "est_pl_usd": ("" if pnl is None else pnl),
            "verified_record": "", "weight": "UNVETTED",
        })
        if rank_by == "pl":
            time.sleep(0.25)

    rows = [r for r in rows if is_sane(r)]      # drop artifact/system wallets
    if rank_by == "pl" and any(r["est_pl_usd"] != "" for r in rows):
        rows.sort(key=lambda r: (r["est_pl_usd"] if r["est_pl_usd"] != "" else -1e18), reverse=True)
    else:
        rows.sort(key=lambda r: r["total_holdings_usd"], reverse=True)
    return rows[:top]


def main():
    ap = argparse.ArgumentParser(description="Rank Polymarket wallets by sport.")
    ap.add_argument("--sport", action="append", default=[], help="mlb, wnba, nba, nfl ...")
    ap.add_argument("--limit-markets", type=int, default=20)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--rank-by", choices=["pl", "holdings"], default="pl",
                    help="pl = rank by estimated profit (best-wallet signal); "
                         "holdings = rank by raw position size (fast, but not skill)")
    ap.add_argument("--min-markets", type=int, default=1,
                    help="require a wallet to hold in >= N of the sport's markets "
                         "(1 = keep all; raise to 2+ to require multi-market wallets)")
    ap.add_argument("--out", default=str(DATA_DIR / "wallets.csv"))
    args = ap.parse_args()
    sports = args.sport or ["mlb", "wnba"]

    all_rows = []
    for sp in sports:
        all_rows.extend(rank_sport(sp, args.limit_markets, args.top, args.rank_by, args.min_markets))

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
