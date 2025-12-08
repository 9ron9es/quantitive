import pandas as pd
from datetime import datetime, timedelta
from database import Database, AssetType

db = Database()

def get_historical_data(asset_type, symbol: str, lookback_hours: int = 72) -> pd.DataFrame:
    """
    Fetches historical market data from the database for a given asset.
    """
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=lookback_hours)
    
    # Allow both AssetType enums and plain strings (e.g. 'crypto')
    if isinstance(asset_type, AssetType):
        asset_type_value = asset_type.value
    else:
        # Normalize common string inputs
        if isinstance(asset_type, str):
            at_lower = asset_type.lower()
            if at_lower == "crypto":
                asset_type_value = AssetType.CRYPTO.value
            elif at_lower == "forex":
                asset_type_value = AssetType.FOREX.value
            elif at_lower == "stocks" or at_lower == "equity":
                asset_type_value = AssetType.STOCKS.value
            else:
                # Fallback: pass through raw string
                asset_type_value = asset_type
        else:
            asset_type_value = str(asset_type)

    data = db.get_market_data(
        asset_type=asset_type_value,
        symbol=symbol,
        start_time=start_time,
        end_time=end_time
    )
    
    if not data:
        return pd.DataFrame()
        
    df = pd.DataFrame(data)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.set_index('timestamp')
    
    return df

def get_latest_prices(asset_type: AssetType = None) -> dict:
    """
    Gets the latest prices for all symbols.
    Returns data organized by asset type: {'crypto': [...], 'forex': [...], 'stocks': [...]}
    Each item in the list contains: symbol, price, volume, timestamp
    """
    from pathlib import Path
    import pandas as pd
    
    prices = {
        'crypto': [],
        'forex': [],
        'stocks': []
    }
    
    # Try database first
    try:
        # Crypto symbols
        crypto_symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "LTCUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT"]
        for symbol in crypto_symbols:
            latest_data = db.get_latest_price(AssetType.CRYPTO.value, symbol)
            if latest_data:
                prices['crypto'].append({
                    'symbol': symbol,
                    'price': latest_data.get('close', 0),
                    'rate': latest_data.get('close', 0),  # Alias for compatibility
                    'close': latest_data.get('close', 0),
                    'volume': latest_data.get('volume', 0),
                    'timestamp': latest_data.get('timestamp'),
                    'event_time': latest_data.get('timestamp')  # Alias for compatibility
                })
        
        # Forex pairs (if available)
        forex_pairs = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD"]
        for pair in forex_pairs:
            latest_data = db.get_latest_price(AssetType.FOREX.value, pair)
            if latest_data:
                prices['forex'].append({
                    'pair': pair,
                    'symbol': pair,  # Alias
                    'rate': latest_data.get('close', 0),
                    'price': latest_data.get('close', 0),  # Alias
                    'close': latest_data.get('close', 0),
                    'volume': latest_data.get('volume', 0),
                    'timestamp': latest_data.get('timestamp')
                })
        
        # Stocks (if available)
        stock_tickers = ["AAPL", "GOOGL", "MSFT", "TSLA", "AMZN"]
        for ticker in stock_tickers:
            latest_data = db.get_latest_price(AssetType.STOCKS.value, ticker)
            if latest_data:
                prices['stocks'].append({
                    'ticker': ticker,
                    'symbol': ticker,  # Alias
                    'close': latest_data.get('close', 0),
                    'price': latest_data.get('close', 0),  # Alias
                    'volume': latest_data.get('volume', 0),
                    'timestamp': latest_data.get('timestamp')
                })
    except Exception as e:
        print(f"Warning: Could not get prices from database: {e}")
    
    # Fallback to CSV files if database is empty
    base_dir = Path(__file__).parent
    
    # Load from crypto.csv if no crypto data
    if not prices['crypto']:
        try:
            crypto_file = base_dir / 'crypto.csv'
            if crypto_file.exists():
                df = pd.read_csv(crypto_file)
                if not df.empty:
                    latest = df.iloc[-1]
                    symbol = latest.get('symbol', 'BTCUSDT')
                    prices['crypto'].append({
                        'symbol': symbol,
                        'price': float(latest.get('close', 0)),
                        'rate': float(latest.get('close', 0)),
                        'close': float(latest.get('close', 0)),
                        'volume': float(latest.get('volume', 0)),
                        'timestamp': latest.get('event_time', pd.Timestamp.now().isoformat()),
                        'event_time': latest.get('event_time', pd.Timestamp.now().isoformat())
                    })
        except Exception as e:
            print(f"Warning: Could not load crypto.csv: {e}")
    
    # Load from forex.csv if no forex data
    if not prices['forex']:
        try:
            forex_file = base_dir / 'forex.csv'
            if forex_file.exists():
                df = pd.read_csv(forex_file)
                if not df.empty:
                    latest = df.iloc[-1]
                    pair = latest.get('pair', 'EURUSD')
                    prices['forex'].append({
                        'pair': pair,
                        'symbol': pair,
                        'rate': float(latest.get('rate', 0)),
                        'price': float(latest.get('rate', 0)),
                        'close': float(latest.get('rate', 0)),
                        'volume': float(latest.get('volume', 0)),
                        'timestamp': latest.get('timestamp', pd.Timestamp.now().isoformat())
                    })
        except Exception as e:
            print(f"Warning: Could not load forex.csv: {e}")
    
    # Load from stocks.csv if no stocks data
    if not prices['stocks']:
        try:
            stocks_file = base_dir / 'stocks.csv'
            if stocks_file.exists():
                df = pd.read_csv(stocks_file)
                if not df.empty:
                    latest = df.iloc[-1]
                    ticker = latest.get('ticker', 'AAPL')
                    prices['stocks'].append({
                        'ticker': ticker,
                        'symbol': ticker,
                        'close': float(latest.get('close', 0)),
                        'price': float(latest.get('close', 0)),
                        'volume': float(latest.get('volume', 0)),
                        'timestamp': latest.get('timestamp', pd.Timestamp.now().isoformat())
                    })
        except Exception as e:
            print(f"Warning: Could not load stocks.csv: {e}")
    
    # If asset_type is specified, return only that type
    if asset_type:
        if asset_type == AssetType.CRYPTO:
            return {'crypto': prices['crypto']}
        elif asset_type == AssetType.FOREX:
            return {'forex': prices['forex']}
        elif asset_type == AssetType.STOCKS:
            return {'stocks': prices['stocks']}
    
    return prices

# The functions below are now obsolete with the database-driven approach
# and can be removed or refactored if other parts of the system still use them.

def load_crypto_data(lookback_hours=24):
    print("DEPRECATED: load_crypto_data is obsolete. Use get_historical_data instead.")
    return pd.DataFrame()

def load_stock_data(lookback_hours=8):
    print("DEPRECATED: load_stock_data is obsolete.")
    return pd.DataFrame()

def load_forex_data(lookback_hours=24):
    print("DEPRECATED: load_forex_data is obsolete.")
    return pd.DataFrame()

def load_sentiment_data():
    print("DEPRECATED: load_sentiment_data is obsolete.")
    return pd.DataFrame()

def get_data_summary():
    print("DEPRECATED: get_data_summary is obsolete.")
    return {}

def run_data_collector():
    """
    Data collection worker - collects market data from various sources.
    Note: Data collection is primarily managed through the web interface,
    but this function can be used as a standalone worker.
    """
    import time
    import logging
    
    logger = logging.getLogger(__name__)
    logger.info("Data collector started (data collection is managed through web interface)")
    
    # Data collection is handled by the web interface threads
    # This worker just keeps the process alive
    # In the future, this could coordinate data collection
    try:
        while True:
            time.sleep(60)  # Sleep and check every minute
    except KeyboardInterrupt:
        logger.info("Data collector stopped")