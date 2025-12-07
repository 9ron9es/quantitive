import os
import time
from datetime import datetime
from dotenv import load_dotenv
from database import Database, AssetType

try:
    from binance import ThreadedWebsocketManager
except ImportError:
    try:
        from binance.websocket.manager import ThreadedWebsocketManager
    except ImportError:
        print("Warning: python-binance not installed. Install with: pip install python-binance")
        ThreadedWebsocketManager = None

load_dotenv()
api = os.getenv("binance_api")
secret = os.getenv("binance_secret")


binance_running = False
twm = None
# REMOVED: columns and file_path for CSV

major_cryptos = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "LTCUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT"]
db = Database()

def _valid_price(v):
    try:
        return float(v) > 0.0
    except Exception:
        return False

def handle_msg(msg):
    try:
        o = msg.get('o') or msg.get('O') or msg.get('open')
        h = msg.get('h') or msg.get('H') or msg.get('high')
        l = msg.get('l') or msg.get('L') or msg.get('low')
        c = msg.get('c') or msg.get('C') or msg.get('close')
        v = msg.get('v') or msg.get('V') or msg.get('volume')
        # q = msg.get('q') or msg.get('Q') or msg.get('quoteVolume') # Not used in DB schema

        if not (_valid_price(o) and _valid_price(h) and _valid_price(l) and _valid_price(c)):
            return

        event_ts = datetime.fromtimestamp(msg['E'] / 1000)
        symbol = msg.get('s')

        db.save_market_data(
            asset_type=AssetType.CRYPTO.value,
            symbol=symbol,
            timestamp=event_ts,
            open_price=float(o),
            high=float(h),
            low=float(l),
            close=float(c),
            volume=float(v) if v is not None else 0.0
        )
        
        print(f" {symbol} - ${float(c):.2f}")

    except Exception as e:
        print(f" Binance error: {e}")

def start_binance_stream():
    global binance_running, twm
    
    if binance_running:
        print("Binance already running!")
        return
    
    if ThreadedWebsocketManager is None:
        print("Error: ThreadedWebsocketManager not available. Install binance-connector package.")
        return
    
    binance_running = True
    
    try:
        twm = ThreadedWebsocketManager(api_key=api, api_secret=secret)
        twm.start()
        
        for symbol in major_cryptos:
            twm.start_symbol_ticker_socket(callback=handle_msg, symbol=symbol)
            print(f"Subscribed to {symbol}")
        
        print("BINANCE STREAM STARTED - Continuous crypto data flowing...")
        
        while binance_running:
            time.sleep(1)
            
    except Exception as e:
        print(f"Binance stream error: {e}")
    finally:
        if twm:
            twm.stop()

def stop_binance_stream():
    global binance_running, twm
    binance_running = False
    if twm:
        twm.stop()
        twm = None
    print(" Binance stream STOPPED")

if __name__ == "__main__":
    start_binance_stream()