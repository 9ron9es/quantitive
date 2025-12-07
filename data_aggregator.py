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
                asset_type_value = AssetType.STOCK.value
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

def get_latest_prices(asset_type: AssetType = AssetType.CRYPTO) -> dict:
    """
    Gets the latest prices for all symbols of a given asset type.
    This function would typically be used by the 'scout' to get a quick market overview.
    """
    prices = {}
    
    # In a real system, you'd have a way to get all tracked symbols.
    # For now, we'll hardcode the major cryptos as an example.
    if asset_type == AssetType.CRYPTO:
        symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "LTCUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT"]
        
        for symbol in symbols:
            latest_data = db.get_latest_price(asset_type.value, symbol)
            if latest_data:
                prices[symbol] = {
                    'price': latest_data.get('close', 0),
                    'volume': latest_data.get('volume', 0),
                    'timestamp': latest_data.get('timestamp')
                }
                
    # Placeholder for other asset types
    # if asset_type == AssetType.FOREX:
    #     ...
        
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