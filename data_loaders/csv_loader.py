"""
Data loader for converting existing project CSV files into Nautilus `Bar` objects.
"""
import pandas as pd
from nautilus_trader.model.data import Bar, BarType
from nautilus_trader.model.enums import PriceType
from nautilus_trader.model.identifiers import InstrumentId

def load_csv_as_bars(filepath: str, instrument_id: InstrumentId, asset_class: str):
    """
    Loads a CSV file and yields Bar objects for the Nautilus backtester.

    :param filepath: Path to the CSV file.
    :param instrument_id: The InstrumentId for the data.
    :param asset_class: The type of asset ('crypto', 'forex', 'stock') to handle column differences.
    """
    try:
        df = pd.read_csv(filepath)
    except FileNotFoundError:
        print(f"Error: Data file not found at {filepath}")
        return

    print(f"Loading {len(df)} rows from {filepath} for instrument {instrument_id}...")

    # Define column mappings based on asset class
    if asset_class == 'crypto':
        column_map = {
            "ts_event": "event_time",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "volume": "volume_base",
        }
    elif asset_class == 'forex':
        # Forex data might not have OHL, so we create it from the rate
        column_map = {
            "ts_event": "timestamp",
            "open": "rate",
            "high": "rate",
            "low": "rate",
            "close": "rate",
            "volume": None, # No volume in forex CSV
        }
    elif asset_class == 'stock':
        column_map = {
            "ts_event": "timestamp",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "volume": "volume",
        }
    else:
        raise ValueError(f"Unknown asset_class: {asset_class}")

    # Filter for the specific symbol if a 'symbol' or 'ticker' column exists
    if 'symbol' in df.columns and asset_class == 'crypto':
        df = df[df['symbol'] == instrument_id.symbol.split('-')[0]]
    elif 'ticker' in df.columns and asset_class == 'stock':
        df = df[df['ticker'] == instrument_id.symbol]
    elif 'pair' in df.columns and asset_class == 'forex':
        df = df[df['pair'] == f"{instrument_id.symbol.split('-')[0]}/{instrument_id.symbol.split('-')[1]}"]


    if df.empty:
        print(f"Warning: No data found for symbol corresponding to {instrument_id} in {filepath}")
        return

    df[column_map["ts_event"]] = pd.to_datetime(df[column_map["ts_event"]])
    df = df.sort_values(by=column_map["ts_event"])

    bar_type = BarType(instrument_id, PriceType.LAST, "1-MINUTE") # Assume 1-minute bars, can be configured

    for _, row in df.iterrows():
        ts_event = int(row[column_map["ts_event"]].timestamp() * 1_000_000_000) # To nanoseconds
        
        volume = row[column_map["volume"]] if column_map["volume"] and column_map["volume"] in row else 0.0

        yield Bar(
            bar_type=bar_type,
            ts_event=ts_event,
            ts_init=ts_event,
            open=row[column_map["open"]],
            high=row[column_map["high"]],
            low=row[column_map["low"]],
            close=row[column_map["close"]],
            volume=volume,
        )

    print(f"Finished loading data for {instrument_id}.")
