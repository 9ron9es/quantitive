import math
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from pandas.api.types import is_datetime64_any_dtype


@dataclass
class LiquidityPool:
    level: float
    pool_type: str  # 'buy-side' (below price) or 'sell-side' (above price)
    touches: int
    last_seen: Optional[str]
    # Extra fields for frontend/safety metrics
    quality: float = 0.0   # 0-1 scale based on relative touches/importance
    strength: str = "weak"  # 'strong', 'medium', 'weak'


@dataclass
class OrderBlock:
    block_type: str  # 'bullish' or 'bearish'
    upper: float
    lower: float
    displacement: float
    timestamp: Optional[str]


@dataclass
class LiquiditySweep:
    direction: str  # 'bullish' = sweep low, 'bearish' = sweep high
    level: float
    timestamp: Optional[str]


TIME_COLUMNS = ["event_time", "timestamp", "time", "datetime"]
PRICE_COLUMNS = ["close", "rate", "price"]
HIGH_COLUMNS = ["high", "max", "High"]
LOW_COLUMNS = ["low", "min", "Low"]
SYMBOL_COLUMNS = ["symbol", "pair", "ticker"]


def _get_column(df: pd.DataFrame, candidates: List[str], fallback: Optional[str] = None) -> Optional[str]:
    for col in candidates:
        if col in df.columns:
            return col
    return fallback



def _detect_liquidity_pools(df: pd.DataFrame, window: int = 20, min_touches: int = 2) -> List[LiquidityPool]:
    if len(df) < window + 2:
        return []

    pools: Dict[float, LiquidityPool] = {}
    time_col = _get_column(df, TIME_COLUMNS)
    price = df["close"]

    highs = df["high"]
    lows = df["low"]

    # Debug: Count potential pools before filtering
    potential_pools = 0

    for idx in range(1, len(df) - 1):
        is_local_high = highs.iloc[idx] > highs.iloc[idx - 1] and highs.iloc[idx] > highs.iloc[idx + 1]
        is_local_low = lows.iloc[idx] < lows.iloc[idx - 1] and lows.iloc[idx] < lows.iloc[idx + 1]

        if is_local_high:
            potential_pools += 1
            level = float(highs.iloc[idx])
            key = round(level, 5)
            pool = pools.get(key, LiquidityPool(level=level, pool_type="sell-side", touches=0, last_seen=None))
            pool.touches += 1
            pool.last_seen = df[time_col].iloc[idx].isoformat() if time_col else None
            pools[key] = pool

        if is_local_low:
            potential_pools += 1
            level = float(lows.iloc[idx])
            key = round(level, 5)
            pool = pools.get(key, LiquidityPool(level=level, pool_type="buy-side", touches=0, last_seen=None))
            pool.touches += 1
            pool.last_seen = df[time_col].iloc[idx].isoformat() if time_col else None
            pools[key] = pool

    print(f"DEBUG: Found {potential_pools} potential pools, {len(pools)} unique levels")
    
    # Reduce minimum touches to 1 for more results
    filtered = [pool for pool in pools.values() if pool.touches >= max(1, min_touches)]
    print(f"DEBUG: After filtering with min_touches={max(1, min_touches)}: {len(filtered)} pools")
    
    # If still no pools, try with even more relaxed criteria
    if len(filtered) == 0 and min_touches > 1:
        print("DEBUG: Trying with min_touches=1")
        filtered = [pool for pool in pools.values() if pool.touches >= 1]
        print(f"DEBUG: With min_touches=1: {len(filtered)} pools")

    # Derive quality/strength metrics so the frontend and safety engine can use them
    if filtered:
        max_touches = max(p.touches for p in filtered) or 1
        for pool in filtered:
            pool.quality = min(1.0, pool.touches / max_touches)
            if pool.quality >= 0.8:
                pool.strength = "strong"
            elif pool.quality >= 0.5:
                pool.strength = "medium"
            else:
                pool.strength = "weak"

    filtered.sort(key=lambda p: (p.pool_type, -p.touches))
    return filtered[:6]


def _detect_order_blocks(df: pd.DataFrame, min_displacement: float = 1.5, lookback: int = 60) -> List[OrderBlock]:
    if len(df) < 5:
        return []

    time_col = _get_column(df, TIME_COLUMNS)
    blocks: List[OrderBlock] = []

    recent_df = df.tail(lookback).reset_index(drop=True)

    for idx in range(1, len(recent_df) - 2):
        candle = recent_df.iloc[idx]
        next_candle = recent_df.iloc[idx + 1]
        prior_high = recent_df["high"].iloc[:idx].max()
        prior_low = recent_df["low"].iloc[:idx].min()

        body = abs(candle["close"] - candle["open"])
        range_size = candle["high"] - candle["low"] if candle["high"] != candle["low"] else 1e-9
        body_ratio = body / range_size

        displacement = 0.0
        block_type = None
        if candle["close"] < candle["open"]:
            # Potential bullish order block (last down candle before move up)
            if next_candle["close"] > prior_high:
                displacement = (next_candle["close"] - prior_high) / max(prior_high, 1e-9)
                block_type = "bullish"
        elif candle["close"] > candle["open"]:
            # Potential bearish order block
            if next_candle["close"] < prior_low:
                displacement = (prior_low - next_candle["close"]) / max(prior_low, 1e-9)
                block_type = "bearish"

        if block_type and displacement >= min_displacement and body_ratio > 0.4:
            block = OrderBlock(
                block_type=block_type,
                upper=float(max(candle["open"], candle["close"])),
                lower=float(min(candle["open"], candle["close"])),
                displacement=float(displacement),
                timestamp=recent_df[time_col].iloc[idx].isoformat() if time_col else None,
            )
            blocks.append(block)

    # Keep strongest blocks near current price
    blocks.sort(key=lambda b: b.displacement, reverse=True)
    return blocks[:5]

def _get_column_case_insensitive(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    # prefer exact matches first
    for c in candidates:
        if c in df.columns:
            return c
    # case-insensitive search
    cols_lower = {col.lower(): col for col in df.columns}
    for cand in candidates:
        if cand.lower() in cols_lower:
            return cols_lower[cand.lower()]
    # prefix/suffix fuzzy matches (last_price, lastPrice, close_price)
    for col in df.columns:
        low = col.lower()
        for cand in candidates:
            if cand.lower() in low:
                return col
    return None

def _clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    df = df.copy()

    # time column
    time_col = _get_column_case_insensitive(df, TIME_COLUMNS)
    if time_col:
        try:
            df[time_col] = pd.to_datetime(df[time_col], errors="coerce", utc=True)
        except Exception:
            df[time_col] = pd.to_datetime(df[time_col], errors="coerce", utc=True)
        df = df.dropna(subset=[time_col])

    # detect price/close column robustly
    price_col = _get_column_case_insensitive(df, PRICE_COLUMNS)
    # also try common variants
    if price_col is None:
        for alt in ["last_price", "lastPrice", "close_price", "closePrice", "last"]:
            if alt in df.columns:
                price_col = alt
                break

    if price_col is None:
        # if there are numeric columns, pick the most plausible by inspecting variance
        numeric = df.select_dtypes(include=[np.number]).columns.tolist()
        if numeric:
            # prefer columns that look like prices (not tiny ints, not volumes)
            def score_col(c):
                rng = df[c].max() - df[c].min()
                return rng
            best = max(numeric, key=score_col)
            price_col = best
            # but warn
            print(f"[warn] No explicit price column found. Guessing '{price_col}' from numeric columns.")
        else:
            raise ValueError("Dataframe is missing a price column (close/rate/price) and has no numeric columns.")

    # Ensure price column is numeric and not datetime
    if np.issubdtype(df[price_col].dtype, np.datetime64):
        raise ValueError(f"Detected price_col '{price_col}' has datetime dtype — likely wrong column.")

    # normalize OHLC names: prefer explicit columns, else use close/price
    # try case-insensitive matches for high/low/open/close
    def find_or_fallback(candidates, fallback):
        col = _get_column_case_insensitive(df, candidates)
        return col if col in df.columns else fallback

    close_col = find_or_fallback(PRICE_COLUMNS, price_col)
    high_col = _get_column_case_insensitive(df, HIGH_COLUMNS) or close_col
    low_col = _get_column_case_insensitive(df, LOW_COLUMNS) or close_col
    open_col = _get_column_case_insensitive(df, ["open", "Open"]) or close_col

    df = df.rename(columns={close_col: "close", high_col: "high", low_col: "low", open_col: "open"}, copy=False)

    # convert to numeric (coerce), drop inf/nan
    for col in ["open", "high", "low", "close"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=["open", "high", "low", "close"])
    
    # sanity checks
    if (df["high"] < df["low"]).any():
        raise ValueError("Sanity check failed: some rows have high < low — incoming columns are probably wrong.")
    if (df[["open","close","high","low"]].abs() > 1e8).any().any():
        # ridiculously large values
        print("[warn] Some price values are very large — check that you didn't load volume/timestamps as price.")
    return df

def _detect_liquidity_sweeps(df: pd.DataFrame, lookback: int = 10) -> List[LiquiditySweep]:
    if len(df) < lookback + 3:
        return []

    time_col = _get_column(df, TIME_COLUMNS)
    sweeps: List[LiquiditySweep] = []
    recent = df.tail(lookback + 3).reset_index(drop=True)

    for idx in range(1, len(recent) - 1):
        prev_high = recent["high"].iloc[idx - 1]
        prev_low = recent["low"].iloc[idx - 1]
        current = recent.iloc[idx]
        next_close = recent["close"].iloc[idx + 1]

        # Sweep above and close below = bearish
        if current["high"] > prev_high and next_close < current["close"]:
            sweeps.append(
                LiquiditySweep(
                    direction="bearish",
                    level=float(current["high"]),
                    timestamp=recent[time_col].iloc[idx].isoformat() if time_col else None,
                )
            )

        # Sweep below and close back up = bullish
        if current["low"] < prev_low and next_close > current["close"]:
            sweeps.append(
                LiquiditySweep(
                    direction="bullish",
                    level=float(current["low"]),
                    timestamp=recent[time_col].iloc[idx].isoformat() if time_col else None,
                )
            )

    return sweeps[-3:]


def _infer_session_label(timestamp: Optional[pd.Timestamp]) -> str:
    if not isinstance(timestamp, pd.Timestamp):
        return "Unknown session"

    hour = timestamp.tz_convert("UTC").hour if timestamp.tzinfo else timestamp.hour
    if 0 <= hour < 7:
        return "Asia accumulation"
    if 7 <= hour < 12:
        return "London kill zone"
    if 12 <= hour < 17:
        return "New York kill zone"
    if 17 <= hour < 22:
        return "NY close / Asia handoff"
    return "After-hours / rollover"


def _structure_map(df: pd.DataFrame, current_price: float) -> Dict[str, float]:
    window = df.tail(120)
    high = float(window["high"].max())
    low = float(window["low"].min())
    mid = (high + low) / 2
    range_size = max(high - low, 1e-9)
    discount = low + range_size * 0.35
    premium = low + range_size * 0.65

    return {
        "range_high": high,
        "range_low": low,
        "mid": mid,
        "discount": discount,
        "premium": premium,
        "range_position": (current_price - low) / range_size,
        "in_discount_zone": current_price <= discount,
        "in_premium_zone": current_price >= premium,
    }


def _bias_from_context(
    structure: Dict[str, float],
    sweeps: List[LiquiditySweep],
    pools: List[LiquidityPool],
    blocks: List[OrderBlock],
    current_price: float,
) -> Tuple[str, float]:
    score = 0.0
    bias = "neutral"

    if structure["in_discount_zone"]:
        score += 0.15
    if structure["in_premium_zone"]:
        score -= 0.15

    if sweeps:
        last = sweeps[-1]
        score += 0.2 if last.direction == "bullish" else -0.2

    if blocks:
        block_score = np.mean([b.displacement if b.block_type == "bullish" else -b.displacement for b in blocks])
        score += block_score * 0.1

    for pool in pools:
        if pool.pool_type == "sell-side" and pool.level > current_price:
            score += 0.05
        elif pool.pool_type == "buy-side" and pool.level < current_price:
            score -= 0.05

    if score > 0.05:
        bias = "bullish"
    elif score < -0.05:
        bias = "bearish"

    confidence = min(1.0, max(0.0, 0.5 + abs(score)))
    return bias, round(confidence, 2)


def _active_block(blocks: List[OrderBlock], price: float) -> Optional[Dict[str, float]]:
    for block in blocks:
        if block.lower <= price <= block.upper:
            return asdict(block)
    return None


def _recommended_action(
    bias: str, structure: Dict[str, float], sweeps: List[LiquiditySweep], active_block: Optional[Dict[str, float]]
) -> Optional[str]:
    last_sweep = sweeps[-1] if sweeps else None
    if bias == "bullish" and structure["in_discount_zone"]:
        if last_sweep and last_sweep.direction == "bullish":
            return "long"
        if active_block and active_block.get("block_type") == "bullish":
            return "long"
    if bias == "bearish" and structure["in_premium_zone"]:
        if last_sweep and last_sweep.direction == "bearish":
            return "short"
        if active_block and active_block.get("block_type") == "bearish":
            return "short"
    return None


def _narrative(bias: str, session: str, action: Optional[str], pools: List[LiquidityPool]) -> str:
    direction = {"bullish": "looking for buy-side imbalances", "bearish": "looking for short setups", "neutral": "waiting for displacement"}[
        bias
    ]
    action_text = {
        "long": "Focus on executing from discount order blocks.",
        "short": "Fade premium liquidity back into sell-side pools.",
        None: "No actionable setup confirmed yet.",
    }[action]

    liquidity_hint = ""
    if pools:
        top_pool = pools[0]
        liquidity_hint = f"Closest liquidity is {top_pool.pool_type} near {top_pool.level:.4f}."

    return f"{session}: {direction}. {action_text} {liquidity_hint}".strip()


def _serialize_list(items: List) -> List[Dict]:
    serialized = []
    for item in items:
        if hasattr(item, "__dict__"):
            d = asdict(item)
            # For LiquidityPool, expose level as price for the frontend
            if isinstance(item, LiquidityPool):
                d.setdefault("price", d.get("level"))
            serialized.append(d)
        else:
            serialized.append(item)
    return serialized


def build_tjr_context(
    df: pd.DataFrame,
    current_price: Optional[float] = None,
    asset_type: str = "crypto",
    symbol: Optional[str] = None,
) -> Dict:
    try:
        df = _clean_dataframe(df).tail(400)
        if df.empty:
            return _empty_context(asset_type, symbol)

        if current_price is None or not np.isfinite(current_price):
            current_price = float(df["close"].iloc[-1])

        pools = _detect_liquidity_pools(df)
        blocks = _detect_order_blocks(df)
        sweeps = _detect_liquidity_sweeps(df)
        structure = _structure_map(df, current_price)

        time_col = _get_column(df, TIME_COLUMNS)
        session = _infer_session_label(df[time_col].iloc[-1] if time_col else None)

        bias, confidence = _bias_from_context(structure, sweeps, pools, blocks, current_price)
        active_block = _active_block(blocks, current_price)
        action = _recommended_action(bias, structure, sweeps, active_block)
        narrative = _narrative(bias, session, action, pools)

        liquidity_pressure = "buy-side" if structure["range_position"] < 0.5 else "sell-side"
        if bias == "neutral":
            liquidity_pressure = "balanced"

        return {
            "asset_type": asset_type,
            "symbol": symbol,
            "bias": bias,
            "confidence": confidence,
            "session": session,
            "current_price": float(current_price),
            "structure": structure,
            "liquidity_pressure": liquidity_pressure,
            "recommended_action": action,
            "narrative": narrative,
            "order_blocks": _serialize_list(blocks),
            "active_order_block": active_block,
            "liquidity_pools": _serialize_list(pools),
            "recent_sweeps": _serialize_list(sweeps),
        }
    except Exception as exc:
        return _empty_context(asset_type, symbol, error=str(exc))


def _empty_context(asset_type: str, symbol: Optional[str], error: Optional[str] = None) -> Dict:
    base = {
            "asset_type": asset_type,
            "symbol": symbol,
            "bias": "neutral",
            "confidence": 0.0,
            "session": "Unknown",
            "current_price": None,
            "structure": {
                "range_high": None,
                "range_low": None,
                "mid": None,
                "discount": None,
                "premium": None,
                "range_position": None,
                "in_discount_zone": False,
                "in_premium_zone": False,
            },
            "liquidity_pressure": "unknown",
            "recommended_action": None,
            "narrative": "Insufficient data for liquidity read.",
            "order_blocks": [],
            "active_order_block": None,
            "liquidity_pools": [],
            "recent_sweeps": [],
        }
    if error:
        base["narrative"] = f"Liquidity engine error: {error}"
    return base


