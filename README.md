# Olmike Trade Verdict — Standalone (Open Source)

Replica of the **Trade Verdict** decision engine that runs **without MetaTrader or TradingView**.

## What it does
- Pulls **public OHLC** from Yahoo Finance (`yfinance`) — forex, metals, indices, crypto, stocks (as available)
- Detects **demand/supply-style zones** (sweep / displacement tags)
- Scores **GO / WAIT / NO** and grades **A+ / A / B / C**
- Computes **Retail stretch (OB/OS)**, **Valuation z-score**, **Fib pocket**, **HTF structure**
- Applies **4-way rule** (Standard / Strict): D&S + HTF + Commercial + Retail
- Shows a **scanner table** + **candlestick chart** with zone highlight

## Requirements
- Python 3.10+
- Internet access for Yahoo data

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Browser opens at `http://localhost:8501`.

## Commercial / COT
Broker economic calendar and CFTC COT are **not** bundled (licensing / feed limits).  
Set **Commercial bias** manually in the sidebar (NEUTRAL / BULL / BEAR) from your own COT or FEP view.  
Weights match the MT5 Trade Verdict commercial core.

## Honesty limits
- Yahoo data can be **delayed** and symbols differ by region
- Zone logic is a **faithful open port** of the stack geometry, not a byte-for-byte MT5 object copy
- Not a broker, not auto-trading, not financial advice

## License
Use freely in your research stack. Keep Olmike naming if you redistribute.

## Phone / Web access
See **DEPLOY_PHONE_WEB.md** for:
- Free **Streamlit Cloud** (best for phone anywhere)
- Local Wi‑Fi access from PC
- Temporary **ngrok** public link
