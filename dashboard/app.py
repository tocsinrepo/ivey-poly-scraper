"""
Ivey dashboard — Streamlit.
Run:  streamlit run dashboard/app.py
Reads the CSVs in ../data/. Not financial advice; record-keeping + research only.
"""
from pathlib import Path
import pandas as pd
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data"
NAVY, GOLD, GREEN, RED = "#1F2A44", "#B8860B", "#1E8E5A", "#C0392B"

st.set_page_config(page_title="Ivey", page_icon="🕊️", layout="wide")

st.markdown(
    f"""<style>
    .stApp {{ background:#0f1420; }}
    h1,h2,h3,h4,p,span,div,label {{ color:#E6E9EF; }}
    [data-testid="stMetricValue"] {{ color:#FFFFFF; }}
    [data-testid="stMetricLabel"] {{ color:#9AA4B2; }}
    </style>""",
    unsafe_allow_html=True,
)


def load(name, empty_cols):
    f = DATA / name
    try:
        df = pd.read_csv(f)
        return df if len(df.columns) else pd.DataFrame(columns=empty_cols)
    except Exception:
        return pd.DataFrame(columns=empty_cols)


bankroll = load("bankroll.csv", ["date", "start", "staked", "pl", "end", "notes"])
results = load("results.csv", ["date", "sport", "market", "side", "price", "stake", "result", "pl"])
sources = load("sources.csv", ["source", "type", "wins", "losses", "weight", "notes"])
wallets = load("wallets.csv", ["wallet", "handle", "sport", "markets",
                               "total_holdings_usd", "est_pl_usd", "verified_record", "weight"])

st.title("🕊️ Ivey — capital agent")
st.caption("Protect the bankroll first; profit follows. Advise + pre-fill only — a human places every bet.")

# ---------- KPI row ----------
cur_bankroll = float(bankroll["end"].iloc[-1]) if len(bankroll) else float("nan")
graded = results[results["result"].isin(["W", "L", "P"])] if len(results) else results
wins = int((graded["result"] == "W").sum()) if len(graded) else 0
losses = int((graded["result"] == "L").sum()) if len(graded) else 0
hit = wins / (wins + losses) if (wins + losses) else float("nan")
net_pl = float(results["pl"].sum()) if len(results) else 0.0
staked = float(results["stake"].sum()) if len(results) else 0.0
roi = net_pl / staked if staked else float("nan")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Bankroll", f"${cur_bankroll:,.2f}" if cur_bankroll == cur_bankroll else "—")
c2.metric("Record", f"{wins}-{losses}", f"{hit*100:.0f}% hit" if hit == hit else None)
c3.metric("Net P/L", f"${net_pl:,.2f}")
c4.metric("ROI", f"{roi*100:.1f}%" if roi == roi else "—")

tab_bank, tab_res, tab_src, tab_wal = st.tabs(
    ["📈 Bankroll", "🧾 Results", "📊 Source scorecards", "🏆 Wallets"])

with tab_bank:
    st.subheader("Bankroll over time")
    if len(bankroll):
        b = bankroll.copy()
        b["date"] = pd.to_datetime(b["date"])
        st.line_chart(b.set_index("date")["end"], height=280)
        st.dataframe(bankroll, use_container_width=True, hide_index=True)
    else:
        st.info("No bankroll history yet.")

with tab_res:
    st.subheader("Settled bets")
    if len(results):
        st.dataframe(results, use_container_width=True, hide_index=True)
        st.caption(f"{wins}-{losses}  ·  net ${net_pl:,.2f}  ·  staked ${staked:,.2f}  ·  ROI "
                   f"{roi*100:.1f}%" if roi == roi else "")
    else:
        st.info("No settled bets yet.")

with tab_src:
    st.subheader("Verified source scorecards")
    if len(sources):
        s = sources.copy()
        s["wins"] = pd.to_numeric(s["wins"], errors="coerce").fillna(0)
        s["losses"] = pd.to_numeric(s["losses"], errors="coerce").fillna(0)
        s["graded"] = s["wins"] + s["losses"]
        # graded==0 -> NaN (float) so untested sources show blank, not a crash
        s["hit_rate"] = s["wins"] / s["graded"].where(s["graded"] > 0)
        st.dataframe(
            s[["source", "type", "wins", "losses", "hit_rate", "weight", "notes"]],
            use_container_width=True, hide_index=True,
            column_config={"hit_rate": st.column_config.NumberColumn("hit rate", format="percent")},
        )
        chart = s[s["graded"] > 0].set_index("source")["hit_rate"] * 100
        if len(chart):
            st.bar_chart(chart, height=240)
        st.caption("Weights are earned by VERIFIED, independently-graded records — not by a source's own claims.")
    else:
        st.info("No sources tracked yet.")

with tab_wal:
    st.subheader("Polymarket wallet leaderboard (by sport)")
    if len(wallets):
        for sport in sorted(wallets["sport"].dropna().unique()):
            st.markdown(f"**{sport.upper()}**")
            w = wallets[wallets["sport"] == sport].sort_values("est_pl_usd", ascending=False)
            st.dataframe(w, use_container_width=True, hide_index=True)
    else:
        st.info("No wallet data yet. Run:  `python engine/poly_scraper.py --sport mlb --sport wnba`  "
                "to populate data/wallets.csv, then reload.")
        st.caption("Reminder: 'top holder' = biggest position, not best record. Size by verified edge, never blind-copy.")

st.divider()
st.caption("For entertainment/informational purposes only. Ivey is a decision-support tool; Jon owns every decision.")
