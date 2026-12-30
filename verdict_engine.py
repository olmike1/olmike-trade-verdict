"""
Olmike Trade Verdict Engine (standalone)
Open-source replication of stack Trade Verdict logic.
No MetaTrader / TradingView dependency.
Data: Yahoo Finance via yfinance (OHLC).
Commercial pulse: optional lightweight placeholder (no broker calendar).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List, Optional, Tuple
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"]
    prev_c = c.shift(1)
    tr = pd.concat([(h - l), (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=max(3, period // 2)).mean()


def swings(high: np.ndarray, low: np.ndarray, strength: int = 3):
    n = len(high)
    sh, sl = [], []
    s = max(1, strength)
    for i in range(s, n - s):
        if high[i] == high[i - s : i + s + 1].max() and np.sum(high[i - s : i + s + 1] == high[i]) == 1:
            sh.append(i)
        if low[i] == low[i - s : i + s + 1].min() and np.sum(low[i - s : i + s + 1] == low[i]) == 1:
            sl.append(i)
    return sh, sl


def struct_bias(df: pd.DataFrame, strength: int = 3) -> str:
    if len(df) < 40:
        return "RANGE"
    h = df["High"].values
    l = df["Low"].values
    sh, sl = swings(h, l, strength)
    if len(sh) < 2 or len(sl) < 2:
        return "RANGE"
    # most recent two (end of array = newest if chronological)
    sh1, sh2 = sh[-1], sh[-2]
    sl1, sl2 = sl[-1], sl[-2]
    hh = h[sh1] > h[sh2]
    hl = l[sl1] > l[sl2]
    lh = h[sh1] < h[sh2]
    ll = l[sl1] < l[sl2]
    if hh and hl:
        return "BULL"
    if lh and ll:
        return "BEAR"
    if hl and not ll:
        return "BULL"
    if lh and not hh:
        return "BEAR"
    return "RANGE"


def retail_stretch(df: pd.DataFrame, period: int = 14) -> float:
    if len(df) < period + 1:
        return 0.0
    window = df.iloc[-period:]
    hi, lo = window["High"].max(), window["Low"].min()
    rng = hi - lo
    if rng <= 0:
        return 0.0
    return float(((df["Close"].iloc[-1] - lo) / rng - 0.5) * 200.0)


def valuation_z(df: pd.DataFrame, lookback: int = 80) -> Tuple[float, str]:
    if len(df) < max(20, lookback // 2):
        return 0.0, "FAIR"
    window = df["Close"].iloc[-lookback:]
    mean = window.mean()
    sd = window.std(ddof=0)
    if sd <= 0 or np.isnan(sd):
        return 0.0, "FAIR"
    z = float((df["Close"].iloc[-1] - mean) / sd)
    if z <= -1.10:
        return z, "UNDER"
    if z >= 1.10:
        return z, "OVER"
    return z, "FAIR"


def fib_tag(df: pd.DataFrame, strength: int = 3, near_atr: float = 0.40) -> str:
    if len(df) < 40:
        return "NONE"
    a = atr(df).iloc[-1]
    if not np.isfinite(a) or a <= 0:
        return "NONE"
    h = df["High"].values
    l = df["Low"].values
    sh, sl = swings(h, l, strength)
    if not sh or not sl:
        return "NONE"
    iH, iL = sh[-1], sl[-1]
    hi, lo = h[iH], l[iL]
    rng = hi - lo
    if rng < a * 0.3:
        return "NONE"
    if iL < iH:
        levels = [lo + rng * x for x in (0.618, 0.705, 0.786)]
        names = ["F618", "F705", "F786"]
    else:
        levels = [hi - rng * x for x in (0.618, 0.705, 0.786)]
        names = ["F618", "F705", "F786"]
    px = float(df["Close"].iloc[-1])
    best_i, best_d = None, 1e18
    for i, lv in enumerate(levels):
        d = abs(px - lv) / a
        if d < best_d:
            best_d, best_i = d, i
    if best_d <= near_atr:
        return names[best_i]
    return "FAR"


@dataclass
class Zone:
    is_demand: bool
    z_high: float
    z_low: float
    quality: float
    tags: str
    dist_atr: float
    zq: str  # SWEEP+DISP / SWEEP / DISP / WEAK


def find_zone(
    df: pd.DataFrame,
    strength: int = 3,
    disp_atr: float = 0.50,
    sweep_atr: float = 0.12,
    near_atr: float = 0.95,
    max_dist_atr: float = 1.20,
) -> Optional[Zone]:
    if len(df) < 50:
        return None
    a = float(atr(df).iloc[-1])
    if not np.isfinite(a) or a <= 0:
        return None
    h = df["High"].values
    l = df["Low"].values
    o = df["Open"].values
    c = df["Close"].values
    n = len(df)
    s = max(1, strength)
    price = float(c[-1])
    best = None
    best_sc = -1.0

    def consider(i: int, demand: bool, has_disp: bool, sweep: bool):
        nonlocal best, best_sc
        mid = 0.5 * (h[i] + l[i])
        dist = abs(price - mid) / a
        if dist > max_dist_atr:
            return
        if demand:
            if price < l[i] - a * near_atr or price > h[i] + a * near_atr * 1.5:
                return
        else:
            if price > h[i] + a * near_atr or price < l[i] - a * near_atr * 1.5:
                return
        sc = 30 + (25 if has_disp else 0) + (20 if sweep else 0) + max(0, 12 - (n - 1 - i) * 0.05)
        if sc > best_sc:
            best_sc = sc
            tags = []
            if sweep:
                tags.append("SWP+")
            if has_disp:
                tags.append("DISP")
            if sweep and has_disp:
                zq = "SWEEP+DISP"
            elif sweep:
                zq = "SWEEP"
            elif has_disp:
                zq = "DISP"
            else:
                zq = "WEAK"
            best = Zone(
                is_demand=demand,
                z_high=float(h[i]),
                z_low=float(l[i]),
                quality=float(sc),
                tags=" ".join(tags),
                dist_atr=float(dist),
                zq=zq,
            )

    for i in range(s + 3, n - s - 2):
        # swing low = demand candidate
        if l[i] == l[i - s : i + s + 1].min():
            disp = 0.0
            for j in range(1, 5):
                if i - j >= 0:
                    disp += c[i - j] - o[i - j]
            has_disp = disp > a * disp_atr
            sweep = False
            for j in range(i + 1, min(i + 8, n - 1)):
                if l[j] < l[i] - a * sweep_atr and c[j] > l[i]:
                    sweep = True
                    break
            consider(i, True, has_disp, sweep)
        # swing high = supply
        if h[i] == h[i - s : i + s + 1].max():
            disp = 0.0
            for j in range(1, 5):
                if i - j >= 0:
                    disp += o[i - j] - c[i - j]
            has_disp = disp > a * disp_atr
            sweep = False
            for j in range(i + 1, min(i + 8, n - 1)):
                if h[j] > h[i] + a * sweep_atr and c[j] < h[i]:
                    sweep = True
                    break
            consider(i, False, has_disp, sweep)

    return best


@dataclass
class Verdict:
    symbol: str
    action: str
    grade: str
    score: int
    conf: int
    side: str
    zone: str
    zq: str
    dist_atr: float
    quality: float
    htf: str
    retail: str
    valuation: str
    val_z: float
    fib: str
    commercial: str
    note: str
    four_way_standard: bool
    four_way_strict: bool
    four_way_fail: str


def compute_verdict(
    symbol: str,
    df_entry: pd.DataFrame,
    df_htf: Optional[pd.DataFrame] = None,
    df_w1: Optional[pd.DataFrame] = None,
    min_score: int = 74,
    commercial: str = "NEUTRAL",  # BULL/BEAR/NEUTRAL — user/manual or future feed
) -> Verdict:
    zone = find_zone(df_entry)
    se = struct_bias(df_entry)
    h1 = struct_bias(df_htf) if df_htf is not None and len(df_htf) > 40 else "RANGE"
    h2 = struct_bias(df_w1) if df_w1 is not None and len(df_w1) > 40 else "—"
    rv = retail_stretch(df_entry)
    retail = "OB" if rv >= 55 else ("OS" if rv <= -55 else "MID")
    vz, val = valuation_z(df_entry)
    fib = fib_tag(df_entry)

    zname, zq, dist, q = "NONE", "—", 999.0, 0.0
    if zone:
        zname = "DEMAND" if zone.is_demand else "SUPPLY"
        zq, dist, q = zone.zq, zone.dist_atr, zone.quality

    L = S = 0
    if zname == "DEMAND":
        zz = 28 if zq == "SWEEP+DISP" else (22 if zq in ("SWEEP", "DISP") else 18)
        L += zz
    if zname == "SUPPLY":
        zz = 28 if zq == "SWEEP+DISP" else (22 if zq in ("SWEEP", "DISP") else 18)
        S += zz
    if commercial == "BULL":
        L += 16
        S -= 7
    if commercial == "BEAR":
        S += 16
        L -= 7
    if retail == "OS":
        L += 11
        S -= 5
    if retail == "OB":
        S += 11
        L -= 5
    if val == "UNDER":
        L += 11
        S -= 4
    if val == "OVER":
        S += 11
        L -= 4
    if fib in ("F618", "F705", "F786"):
        if zname == "DEMAND" or retail == "OS" or val == "UNDER":
            L += 9
        if zname == "SUPPLY" or retail == "OB" or val == "OVER":
            S += 9
    if h1 == "BULL":
        L += 12
        S -= 14
    if h1 == "BEAR":
        S += 12
        L -= 14
    if h2 == "BULL":
        L += 5
        S -= 6
    if h2 == "BEAR":
        S += 5
        L -= 6
    if se == "BULL":
        L += 6
    if se == "BEAR":
        S += 6

    L = int(max(0, min(100, L)))
    S = int(max(0, min(100, S)))
    want_long = L >= S
    side = "LONG" if want_long else "SHORT"
    score = L if want_long else S

    agree = 0
    if want_long:
        agree += int(zname == "DEMAND" and zq != "WEAK")
        agree += int(commercial == "BULL")
        agree += int(retail == "OS")
        agree += int(val == "UNDER")
        agree += int(fib in ("F618", "F705", "F786"))
    else:
        agree += int(zname == "SUPPLY" and zq != "WEAK")
        agree += int(commercial == "BEAR")
        agree += int(retail == "OB")
        agree += int(val == "OVER")
        agree += int(fib in ("F618", "F705", "F786"))
    conf = int(round(100 * agree / 5))

    zone_ok = (want_long and zname == "DEMAND" and zq != "WEAK") or (
        not want_long and zname == "SUPPLY" and zq != "WEAK"
    )
    htf_ok = not (want_long and h1 == "BEAR") and not (not want_long and h1 == "BULL")

    if score >= min_score and zone_ok and htf_ok:
        action = "GO"
    elif score >= 48:
        action = "WAIT"
    else:
        action = "NO"

    if score >= 86 and action == "GO" and zq == "SWEEP+DISP" and conf >= 60:
        grade = "A+"
    elif score >= 74 and action == "GO":
        grade = "A"
    elif score >= 62:
        grade = "B"
    elif score >= 48:
        grade = "C"
    else:
        grade = "F"

    # 4-way
    fail = ""
    std_ok = True
    if want_long and zname != "DEMAND":
        std_ok, fail = False, "D&S not DEMAND"
    if not want_long and zname != "SUPPLY":
        std_ok, fail = False, "D&S not SUPPLY"
    if zq == "WEAK":
        std_ok, fail = False, "Zone WEAK"
    if want_long and h1 == "BEAR":
        std_ok, fail = False, "HTF BEAR vs LONG"
    if not want_long and h1 == "BULL":
        std_ok, fail = False, "HTF BULL vs SHORT"
    if want_long and commercial == "BEAR":
        std_ok, fail = False, "Commercial BEAR"
    if not want_long and commercial == "BULL":
        std_ok, fail = False, "Commercial BULL"
    if want_long and retail == "OB":
        std_ok, fail = False, "Retail OB"
    if not want_long and retail == "OS":
        std_ok, fail = False, "Retail OS"

    strict_ok = std_ok
    if strict_ok:
        if want_long and (h1 != "BULL" or commercial != "BULL" or retail != "OS"):
            strict_ok = False
            fail = fail or "Strict not fully aligned"
        if not want_long and (h1 != "BEAR" or commercial != "BEAR" or retail != "OB"):
            strict_ok = False
            fail = fail or "Strict not fully aligned"

    note = f"{zname}[{zq}] q={q:.0f} dist={dist:.2f}"
    return Verdict(
        symbol=symbol,
        action=action,
        grade=grade,
        score=score,
        conf=conf,
        side=side,
        zone=zname,
        zq=zq,
        dist_atr=dist if dist < 900 else float("nan"),
        quality=q,
        htf=f"{h1}/{h2}",
        retail=retail,
        valuation=val,
        val_z=vz,
        fib=fib,
        commercial=commercial,
        note=note,
        four_way_standard=std_ok,
        four_way_strict=strict_ok,
        four_way_fail=fail,
    )


# Yahoo symbol helpers (unfiltered public data)
DEFAULT_WATCHLIST = [
    "GC=F",      # Gold continuous
    "SI=F",      # Silver
    "EURUSD=X",
    "GBPUSD=X",
    "USDJPY=X",
    "^GSPC",     # S&P 500
    "^IXIC",     # Nasdaq
    "^DJI",      # Dow
    "BTC-USD",
    "ETH-USD",
    "CL=F",      # Crude
    "AAPL",
    "MSFT",
    "NVDA",
]


def interval_for_tf(tf: str) -> str:
    m = {
        "H1": "60m",
        "H4": "60m",  # resample
        "D1": "1d",
        "W1": "1wk",
    }
    return m.get(tf, "1d")


def load_history(symbol: str, tf: str = "D1", lookback_days: int = 400) -> pd.DataFrame:
    import yfinance as yf

    interval = interval_for_tf(tf)
    period = "2y" if tf in ("D1", "W1") else "60d"
    if tf == "W1":
        period = "5y"
    data = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=True)
    if data is None or len(data) == 0:
        return pd.DataFrame()
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = [c[0] for c in data.columns]
    data = data.rename(columns=str.title)
    need = ["Open", "High", "Low", "Close"]
    for col in need:
        if col not in data.columns:
            return pd.DataFrame()
    data = data.dropna(subset=need)
    if tf == "H4" and interval == "60m":
        # resample 1h → 4h
        ohlc = {
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
        }
        if "Volume" in data.columns:
            ohlc["Volume"] = "sum"
        data = data.resample("4h").agg(ohlc).dropna()
    return data
