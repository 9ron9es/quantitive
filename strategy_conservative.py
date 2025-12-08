
import pandas as pd
import numpy as np

def generate_signals(df, fast=12, slow=26, atr_period=14, atr_threshold=1.5):
    """Return list of signals: {'signal':'BUY'/'SELL', 'price':...} """
    if df is None or df.empty:
        return []
    df = df.copy()
    if 'close' not in df.columns:
        if 'price' in df.columns:
            df['close'] = df['price']
        else:
            return []
    df['fast_ma'] = df['close'].ewm(span=fast, adjust=False).mean()
    df['slow_ma'] = df['close'].ewm(span=slow, adjust=False).mean()

    high = df['high'] if 'high' in df.columns else df['close']
    low = df['low'] if 'low' in df.columns else df['close']
    prev_close = df['close'].shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    df['atr'] = tr.rolling(atr_period, min_periods=1).mean()

    signals = []
    if len(df) < max(fast, slow, atr_period) + 1:
        return []

    last = df.iloc[-1]
    prev = df.iloc[-2]

    atr_mean = df['atr'].tail(50).mean() if len(df) >= 50 else df['atr'].mean()
    if atr_mean == 0 or np.isnan(atr_mean):
        atr_mean = last['atr'] if not np.isnan(last['atr']) else 1.0

    if last['fast_ma'] > last['slow_ma'] and prev['fast_ma'] <= prev['slow_ma']:
        if last['atr'] <= atr_threshold * atr_mean:
            signals.append({'signal': 'BUY', 'price': float(last['close'])})
    elif last['fast_ma'] < last['slow_ma'] and prev['fast_ma'] >= prev['slow_ma']:
        if last['atr'] <= atr_threshold * atr_mean:
            signals.append({'signal': 'SELL', 'price': float(last['close'])})

    return signals
