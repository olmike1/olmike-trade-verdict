"""
Olmike Trade Verdict Standalone — Streamlit UI (mobile + web friendly)
No MT5 / TradingView required.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from verdict_engine import (
    DEFAULT_WATCHLIST,
    compute_verdict,
    find_zone,
    load_history,
)

st.set_page_config(
    page_title="Olmike Trade Verdict",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Mobile-friendly CSS
st.markdown(
    """
<style>
  .block-container { padding-top: 1rem; padding-bottom: 2rem; max-width: 1100px; }
  div[data-testid="stMetricValue"] { font-size: 1.1rem; }
  .stDataFrame { font-size: 0.85rem; }
  @media (max-width: 768px) {
    .block-container { padding-left: 0.6rem; padding-right: 0.6rem; }
    h1 { font-size: 1.4rem !important; }
  }
</style>
""",
    unsafe_allow_html=True,
)

st.title("Olmike Trade Verdict")
st.caption("Standalone · public Yahoo OHLC · phone & web · no MT5 / TradingView")

with st.sidebar:
    st.header("Settings")
    symbols_text = st.text_area(
        "Symbols (Yahoo tickers)",
        value="\n".join(DEFAULT_WATCHLIST[:8]),
        height=160,
        help="One per line. Examples: GC=F, EURUSD=X, ^IXIC, BTC-USD, AAPL",
    )
    entry_tf = st.selectbox("Entry TF", ["H4", "D1"], index=1)
    min_score = st.slider("Min GO score", 50, 90, 74)
    commercial = st.selectbox(
        "Commercial bias (manual)",
        ["NEUTRAL", "BULL", "BEAR"],
        index=0,
        help="Set from your COT/FEP view. No broker calendar bundled.",
    )
    align_mode = st.radio("4-way filter", ["Off", "Standard", "Strict"], index=1)
    only_abc = st.checkbox("Only A+/A/B/C", value=True)
    prefer_go = st.checkbox("Prefer GO first", value=True)
    run = st.button("Scan markets", type="primary", use_container_width=True)

with st.expander("About / limits", expanded=False):
    st.markdown(
        """
- **Data:** Yahoo Finance (can be delayed; coverage varies)
- **Commercial:** manual (sidebar) — same weight idea as MT5 verdict
- Research tool only — not a broker, not financial advice
"""
    )

symbols = [s.strip() for s in symbols_text.splitlines() if s.strip()]


def analyze_one(sym: str):
    df_e = load_history(sym, entry_tf)
    df_d = load_history(sym, "D1")
    df_w = load_history(sym, "W1")
    if df_e is None or len(df_e) < 60:
        return None, None
    htf = df_d if entry_tf != "D1" else df_w
    v = compute_verdict(
        sym, df_e, df_htf=htf, df_w1=df_w, min_score=min_score, commercial=commercial
    )
    return v, df_e


if run or "results" not in st.session_state:
    rows, charts = [], {}
    bar = st.progress(0, text="Scanning…")
    for i, sym in enumerate(symbols):
        try:
            v, df = analyze_one(sym)
            if v is None:
                continue
            if only_abc and v.grade == "F":
                continue
            if align_mode == "Standard" and not v.four_way_standard:
                continue
            if align_mode == "Strict" and not v.four_way_strict:
                continue
            rows.append(v)
            charts[sym] = (v, df)
        except Exception as e:
            st.warning(f"{sym}: {e}")
        bar.progress((i + 1) / max(1, len(symbols)), text=f"{sym}")
    bar.empty()
    order = {"GO": 0, "WAIT": 1, "NO": 2}
    if prefer_go:
        rows.sort(key=lambda x: (order.get(x.action, 9), -x.score))
    else:
        rows.sort(key=lambda x: -x.score)
    st.session_state["results"] = rows
    st.session_state["charts"] = charts

results = st.session_state.get("results", [])
charts = st.session_state.get("charts", {})

if not results:
    st.info("Tap **Scan markets** in the sidebar (☰ on phone).")
else:
    # Compact cards for phone
    st.subheader(f"Results ({len(results)})")
    for r in results[:20]:
        color = {"GO": "🟢", "WAIT": "🟡", "NO": "🔴"}.get(r.action, "⚪")
        with st.container():
            st.markdown(
                f"**{color} {r.symbol}** · `{r.action}` **{r.grade}** · {r.side} · "
                f"sc={r.score} · {r.zone}/{r.zq} · VAL {r.valuation} · HTF {r.htf}"
            )

    data = pd.DataFrame(
        [
            {
                "V": r.action,
                "GRD": r.grade,
                "SC": r.score,
                "SYMBOL": r.symbol,
                "SIDE": r.side,
                "ZONE": r.zone,
                "ZQ": r.zq,
                "DIST": None if r.dist_atr != r.dist_atr else round(r.dist_atr, 2),
                "HTF": r.htf,
                "COMM": r.commercial,
                "RET": r.retail,
                "VAL": r.valuation,
                "Z": round(r.val_z, 2),
                "4W": "Y" if r.four_way_standard else "N",
            }
            for r in results
        ]
    )
    st.dataframe(data, use_container_width=True, height=320)

    st.subheader("Chart")
    pick = st.selectbox("Symbol", [r.symbol for r in results])
    if pick in charts:
        v, df = charts[pick]
        zone = find_zone(df)
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=df.index,
                    open=df["Open"],
                    high=df["High"],
                    low=df["Low"],
                    close=df["Close"],
                    name=pick,
                )
            ]
        )
        if zone:
            fig.add_hrect(
                y0=zone.z_low,
                y1=zone.z_high,
                fillcolor=("rgba(0,180,0,0.18)" if zone.is_demand else "rgba(200,0,0,0.18)"),
                line_width=0,
            )
        fig.update_layout(
            template="plotly_dark",
            height=420,
            margin=dict(l=10, r=10, t=40, b=10),
            xaxis_rangeslider_visible=False,
            title=f"{pick} · {v.action} {v.grade} {v.side} · {v.score}",
        )
        st.plotly_chart(fig, use_container_width=True)
        c1, c2, c3 = st.columns(3)
        c1.metric("Verdict", f"{v.action} {v.grade}")
        c2.metric("Val Z", f"{v.val_z:.2f}")
        c3.metric("4-way STD", "PASS" if v.four_way_standard else "FAIL")
