import os
import pandas as pd
import numpy as np
import time
import json
from datetime import datetime, timedelta
import config as _config
from logger import get_logger

from river import linear_model, preprocessing
import pandas_ta as pta
from dotenv import load_dotenv
# Fix Binance import - try different import methods
try:
    from binance.websocket.manager import ThreadedWebsocketManager
except ImportError:
    try:
        from binance import ThreadedWebsocketManager
    except ImportError:
        try:
            from binance.websocket import ThreadedWebsocketManager
        except ImportError:
            ThreadedWebsocketManager = None
            print("Warning: ThreadedWebsocketManager not available. Install python-binance package.")
import yfinance as yf
import requests
import re
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from textblob import TextBlob
import threading
import sys
from econ_calendar import is_major_event_ongoing
from alerts import send_console_alert
import warnings
import pickle
import joblib
from collections import deque
TRADE_RATE_STATE = {'timestamps': []}

warnings.filterwarnings('ignore', category=FutureWarning, message='.*Downcasting object dtype arrays.*')

# Load trading settings
TRADING_SETTINGS = {
    'tradingMode': True,
    'timeframe': '5m'
}
if os.path.exists('trading_settings.json'):
    with open('trading_settings.json', 'r') as f:
        try:
            settings_from_file = json.load(f)
            TRADING_SETTINGS.update(settings_from_file)
        except json.JSONDecodeError:
            print("Warning: Could not decode trading_settings.json. Using default settings.")

warnings.filterwarnings('ignore', category=FutureWarning, message='.*Downcasting object dtype arrays.*')
TRADING_HOURS = {
    'stocks': {'start': '09:30', 'end': '16:00'},  
    'forex': {'start': '00:00', 'end': '23:59'},   
    'crypto': {'start': '00:00', 'end': '23:59'}   
}

RISK_PARAMS = {
    'max_daily_loss_percent': 2.0,
    'max_total_drawdown_percent': 15.0,
    'max_consecutive_losses': 3,
    'max_daily_trades': 20,
    'position_size_percent': 10.0,
    'volatility_adjustment': True
}



load_dotenv()


BINANCE_API = os.getenv("binance_api")
BINANCE_SECRET = os.getenv("binance_secret")
NEWS_API = os.getenv("news_api")
HF_TOKEN = os.getenv("hf_token")
ACCOUNT_BALANCE_START = 10000.0  
TARGET_PROFIT_PERCENT = 1.0  # 1% of account per confirmed trade
TARGET_PROFIT_DOLLARS = ACCOUNT_BALANCE_START * (TARGET_PROFIT_PERCENT / 100)  # $100
RISK_PER_TRADE = 0.1  
SENTIMENT_REFRESH_INTERVAL = 14400  
TRADE_FILE = "trades.json"
TRADE_HISTORY_FILE = "trade_history.json"

_logger = get_logger()
ACCOUNT_STATE_FILE = "account_state.json"
UPDATE_INTERVAL = 60  
STOCK_UPDATE_DELAY = 5  
FOREX_UPDATE_INTERVAL = 20  
VOLUME_AGG_MINUTES = 15  
PIP_VALUE_DEFAULT = 0.0001  
REWARD_RISK_RATIO = TRADING_SETTINGS.get('rewardRiskRatio', 3.0)
ATR_MULTIPLIER_SL = TRADING_SETTINGS.get('atrMultiplier', 1.5)
MIN_SL_PIPS = 10  
CSV_FILES = {'crypto': 'crypto.csv', 'stocks': 'stocks.csv', 'forex': 'forex.csv'}
SENTIMENT_FILE = 'sentiment.csv'
AUTO_RESET_TRADES = False
AUTO_RESET_INTERVAL = 60
QUERIES = ["forex", "stock market", "gold", "oil", "currency", "dow jones", "nasdaq", "s&p 500"]
ASSETS = ["Apple", "Google", "Microsoft", "Amazon", "Tesla", "Gold", "Oil", "Dow Jones", "NASDAQ", "S&P 500"]
STOCK_TICKERS = ["AAPL", "MSFT", "GOOG", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "BRK-B", "JPM", "JNJ", "V", "WMT"]
CRYPTO_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "LTCUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT"]
running = True
major_forex_pairs = {
    "EUR/USD": {"name": "Euro / US Dollar", "pip_value": 0.0001},
    "GBP/USD": {"name": "British Pound / US Dollar", "pip_value": 0.0001},
    "USD/JPY": {"name": "US Dollar / Japanese Yen", "pip_value": 0.01},
    "USD/CHF": {"name": "US Dollar / Swiss Franc", "pip_value": 0.0001},
    "AUD/USD": {"name": "Australian Dollar / US Dollar", "pip_value": 0.0001},
    "USD/CAD": {"name": "US Dollar / Canadian Dollar", "pip_value": 0.0001},
    "NZD/USD": {"name": "New Zealand Dollar / US Dollar", "pip_value": 0.0001},
    "EUR/GBP": {"name": "Euro / British Pound", "pip_value": 0.0001},
    "EUR/JPY": {"name": "Euro / Japanese Yen", "pip_value": 0.01},
    "GBP/JPY": {"name": "British Pound / Japanese Yen", "pip_value": 0.01}
    
}
MAX_TRADE_DURATION_HOURS = 4
FOREX_ATR_MULTIPLIER = 1.0    
TRADE_COOLDOWN_MINUTES = 30  # Minimum time between trades on same asset
MIN_PROFIT_PIPS = 50  # Minimum TP distance to be considered a real trade
MAX_TRADES_PER_HOUR = 10  # Overall trade rate limiting
# New constants for scout system
global risk_manager 
SCOUT_TRADE_SIZE_PERCENT = 2  # 10% of normal position size for scout is 0.1
SCOUT_PROFIT_THRESHOLD = 0.5  # Scout must achieve at least 50% of TP to be considered successful
SCOUT_MONITOR_TIME_MINUTES = TRADING_SETTINGS.get('scoutMonitoringTime', 30)
SCOUT_FILE = "scout_trades.json"
BYPASS_USER_SETUP = True  # Set to False if you want to see the setup questions
DEFAULT_BALANCE = 10000.0
if not os.path.exists('models'):
    os.makedirs('models')
    print("Created models directory")
def is_market_open_for_asset(asset_type):
    """Check if the market is open for the given asset type. Skips if closed."""
    try:
        if asset_type == 'stocks':
            # Import and use the existing check (assuming from yahoo_finance)
            from yahoo_finance import is_market_open  # Adjust import if needed
            return is_market_open()
        elif asset_type in ['forex', 'crypto']:
            # 24/7 markets
            return True
        else:
            return False  # Unknown asset type, skip
    except Exception as e:
        print(f"Warning: Could not check market status for {asset_type} ({e}). Assuming open.")
        return True  # Default to open to avoid blocking

class AdvancedRiskManager:
    def __init__(self):
        self.daily_pnl = 0
        self.max_daily_loss = ACCOUNT_BALANCE_START * 0.02  
        self.max_total_drawdown = ACCOUNT_BALANCE_START * 0.15  
        self.consecutive_losses = 0
        self.max_consecutive_losses = 3
        self.positions = {}
        self.daily_trade_count = 0
        self.max_daily_trades = 10
        
    def pre_trade_checks(self, asset_type, symbol, signal, entry_price, sl_pips, volume):
        """Comprehensive pre-trade risk validation"""
        checks = []
        
        
        if self.daily_pnl <= -self.max_daily_loss:
            return False, "Daily loss limit reached"
            
        
        current_balance, total_trades, wins, total_pnl = load_account_state()
        if current_balance <= ACCOUNT_BALANCE_START * 0.85:
            return False, "Maximum account drawdown reached"
            
        
        if self.consecutive_losses >= self.max_consecutive_losses:
            return False, f"Too many consecutive losses ({self.consecutive_losses})"
            
        if self.daily_trade_count >= self.max_daily_trades:
            return False, "Daily trade limit reached"
        risk_amount = current_balance * RISK_PER_TRADE
        if volume <= 0:
            return False, "Invalid position size"
            
        
        if sl_pips < MIN_SL_PIPS:
            return False, f"Stop loss too small ({sl_pips:.1f} pips)"
            
        return True, "All checks passed"
    
    def update_trade_result(self, pnl_usd):
        """Update risk metrics after trade closure"""
        self.daily_pnl += pnl_usd
        self.daily_trade_count += 1
        
        if pnl_usd < 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0
            
    def reset_daily(self):
        """Reset daily counters (call at market open)"""
        self.daily_pnl = 0
        self.daily_trade_count = 0
        self.consecutive_losses = 0
class TradingCircuitBreaker:
    def __init__(self):
        self.trading_enabled = True
        self.emergency_stop = False
        self.last_health_check = time.time()
        
    def market_condition_check(self, asset_type=None):
        """Check if market conditions are safe for trading"""
        try:
            
            if self._detect_volatility_spike():
                return False, "High volatility period detected"
                
            
            if self._major_news_ongoing():
                return False, "Major economic news event"
                
            
            if not self._sufficient_liquidity():
                return False, "Insufficient market liquidity"
                
            
            if not self._validate_data_quality():
                return False, "Data quality issues detected"
                
            return True, "Market conditions OK"
            
        except Exception as e:
            return False, f"Circuit breaker error: {e}"
    
    def _detect_volatility_spike(self):
        """Detect unusual volatility spikes using ATR"""
        try:
            
            volatility_checks = []
            for asset_type in ['crypto', 'stocks', 'forex']:
                df = load_data(asset_type, 24)  
                if not df.empty:
                    df = apply_ta(df, asset_type)
                    current_atr = df['ATR'].iloc[-1] if 'ATR' in df.columns else 0
                    avg_atr = df['ATR'].mean() if 'ATR' in df.columns else current_atr
                    
                    if avg_atr > 0 and current_atr > (avg_atr * 2.0):
                        volatility_checks.append(True)
            
            return len(volatility_checks) > 1  
        except:
            return False
    
    def _major_news_ongoing(self):
        """Use econ_calendar fallback to detect high-impact events."""
        try:
            if is_major_event_ongoing(window_hours=2):
                try:
                    send_console_alert("Major economic event detected by calendar/fallback", level='warn')
                except Exception:
                    pass
                return True
            return False
        except Exception:
            return False
    def _sufficient_liquidity(self):
        """Basic liquidity check"""
        
        prices = get_latest_prices()
        return len(prices.get('crypto', [])) > 0 and len(prices.get('stocks', [])) > 0
    
    def _validate_data_quality(self):
        """Validate data feed quality"""
        try:
            prices = get_latest_prices()
            for asset_type, data in prices.items():
                if data:
                    for item in data:
                        price = item.get('price') or item.get('rate', 0)
                        if price <= 0 or price > 1000000:  
                            return False
            return True
        except:
            return False
    
    def emergency_stop_trading(self):
            """Immediately halt all trading and attempt an emergency close."""
            try:
                self.emergency_stop = True
                self.trading_enabled = False
                try:
                    self._close_all_positions()
                except Exception as e:
                    print(f" Emergency close failed: {e}")
                try:
                    send_console_alert("EMERGENCY STOP ACTIVATED - ALL TRADING HALTED", level='critical')
                except Exception:
                    print("Emergency alert failed")
            except Exception as ex:
                print(f"emergency_stop_trading error: {ex}")
    def _close_all_positions(self):
        """Emergency close all open positions - FIXED VERSION"""
        try:
            
            try:
                if os.path.exists(TRADE_FILE) and os.path.getsize(TRADE_FILE) > 0:
                    with open(TRADE_FILE, 'r') as f:
                        content = f.read().strip()
                        if content:
                            open_trades = json.loads(content)
                        else:
                            open_trades = []
                else:
                    open_trades = []
            except (json.JSONDecodeError, Exception) as e:
                print(f" Error loading trades for emergency close: {e}")
                open_trades = []
            
            if not open_trades:
                print(" No open trades to close")
                return
                
            prices = get_latest_prices()
            closed_count = 0
            
            for trade in open_trades:
                try:
                    if trade.get('status') != 'open':
                        continue
                        
                    asset_type = trade['asset_type']
                    symbol = trade['symbol']
                    current_price = None
                    
                    
                    price_data = prices.get(asset_type, [])
                    for item in price_data:
                        if (asset_type == 'crypto' and item.get('symbol') == symbol) or \
                        (asset_type == 'stocks' and item.get('ticker') == symbol) or \
                        (asset_type == 'forex' and item.get('pair') == symbol):
                            current_price = item.get('price') or item.get('rate')
                            break
                    
                    if not current_price:
                        print(f" No current price for {symbol}, using entry price")
                        current_price = trade['entry']
                    
                    
                    entry = trade['entry']
                    volume = trade.get('volume', 1)
                    
                    if trade['signal'] == "BUY":
                        pnl = (current_price - entry) * volume
                    else:
                        pnl = (entry - current_price) * volume
                    
                    print(f" EMERGENCY CLOSE: {trade['signal']} {symbol} @ {current_price:.5f}, P&L: ${pnl:.2f}")
                    closed_count += 1
                    
                except Exception as trade_error:
                    print(f" Error closing trade {trade.get('id', 'unknown')}: {trade_error}")
                    continue
            
            
            try:
                save_open_trades([])
                print(f" Emergency close completed: {closed_count} trades closed")
            except Exception as save_error:
                print(f" Error saving empty trades: {save_error}")
                
        except Exception as e:
            print(f" Critical error in emergency close: {e}")
class TradingCircuitBreaker:
    def __init__(self):
        self.trading_enabled = True
        self.emergency_stop = False
        self.last_health_check = time.time()
        
    def market_condition_check(self, asset_type=None):
        """Check if market conditions are safe for trading"""
        try:
            
            if self._detect_volatility_spike():
                return False, "High volatility period detected"
                
            
            if self._major_news_ongoing():
                return False, "Major economic news event"
                
            
            if not self._sufficient_liquidity():
                return False, "Insufficient market liquidity"
                
            
            if not self._validate_data_quality():
                return False, "Data quality issues detected"
                
            return True, "Market conditions OK"
            
        except Exception as e:
            return False, f"Circuit breaker error: {e}"
    
    def _detect_volatility_spike(self):
        """Detect unusual volatility spikes using ATR"""
        try:
            
            volatility_checks = []
            for asset_type in ['crypto', 'stocks', 'forex']:
                df = load_data(asset_type, 24)  
                if not df.empty:
                    df = apply_ta(df, asset_type)
                    current_atr = df['ATR'].iloc[-1] if 'ATR' in df.columns else 0
                    avg_atr = df['ATR'].mean() if 'ATR' in df.columns else current_atr
                    
                    if avg_atr > 0 and current_atr > (avg_atr * 2.0):
                        volatility_checks.append(True)
            
            return len(volatility_checks) > 1  
        except:
            return False
    
    def _major_news_ongoing(self):
        """Use econ_calendar fallback to detect high-impact events."""
        try:
            if is_major_event_ongoing(window_hours=2):
                try:
                    send_console_alert("Major economic event detected by calendar/fallback", level='warn')
                except Exception:
                    pass
                return True
            return False
        except Exception:
            return False
    def _sufficient_liquidity(self):
        """Basic liquidity check - now skips closed markets"""
        prices = get_latest_prices()
        
        # Check each asset type individually, skipping if market is closed
        liquid_assets = 0
        for asset_type in ['crypto', 'stocks', 'forex']:
            if not is_market_open_for_asset(asset_type):  # NEW: Skip if closed
                print(f"Liquidity check: Skipping {asset_type} (market closed)")
                continue
            if len(prices.get(asset_type, [])) > 0:
                liquid_assets += 1
        
        # Require at least 1 liquid market (instead of hardcoding crypto + stocks)
        return liquid_assets >= 1
    def _validate_data_quality(self):
        """Validate data feed quality"""
        try:
            prices = get_latest_prices()
            for asset_type, data in prices.items():
                if data:
                    for item in data:
                        price = item.get('price') or item.get('rate', 0)
                        if price <= 0 or price > 1000000:  
                            return False
            return True
        except:
            return False
    
    def emergency_stop_trading(self):
            """Immediately halt all trading and attempt an emergency close."""
            try:
                self.emergency_stop = True
                self.trading_enabled = False
                try:
                    self._close_all_positions()
                except Exception as e:
                    print(f" Emergency close failed: {e}")
                try:
                    send_console_alert("EMERGENCY STOP ACTIVATED - ALL TRADING HALTED", level='critical')
                except Exception:
                    print("Emergency alert failed")
            except Exception as ex:
                print(f"emergency_stop_trading error: {ex}")
    def _close_all_positions(self):
        """Emergency close all open positions - FIXED VERSION"""
        try:
            
            try:
                if os.path.exists(TRADE_FILE) and os.path.getsize(TRADE_FILE) > 0:
                    with open(TRADE_FILE, 'r') as f:
                        content = f.read().strip()
                        if content:
                            open_trades = json.loads(content)
                        else:
                            open_trades = []
                else:
                    open_trades = []
            except (json.JSONDecodeError, Exception) as e:
                print(f" Error loading trades for emergency close: {e}")
                open_trades = []
            
            if not open_trades:
                print(" No open trades to close")
                return
                
            prices = get_latest_prices()
            closed_count = 0
            
            for trade in open_trades:
                try:
                    if trade.get('status') != 'open':
                        continue
                        
                    asset_type = trade['asset_type']
                    symbol = trade['symbol']
                    current_price = None
                    
                    
                    price_data = prices.get(asset_type, [])
                    for item in price_data:
                        if (asset_type == 'crypto' and item.get('symbol') == symbol) or \
                        (asset_type == 'stocks' and item.get('ticker') == symbol) or \
                        (asset_type == 'forex' and item.get('pair') == symbol):
                            current_price = item.get('price') or item.get('rate')
                            break
                    
                    if not current_price:
                        print(f" No current price for {symbol}, using entry price")
                        current_price = trade['entry']
                    
                    
                    entry = trade['entry']
                    volume = trade.get('volume', 1)
                    
                    if trade['signal'] == "BUY":
                        pnl = (current_price - entry) * volume
                    else:
                        pnl = (entry - current_price) * volume
                    
                    print(f" EMERGENCY CLOSE: {trade['signal']} {symbol} @ {current_price:.5f}, P&L: ${pnl:.2f}")
                    closed_count += 1
                    
                except Exception as trade_error:
                    print(f" Error closing trade {trade.get('id', 'unknown')}: {trade_error}")
                    continue
            
            
            try:
                save_open_trades([])
                print(f" Emergency close completed: {closed_count} trades closed")
            except Exception as save_error:
                print(f" Error saving empty trades: {save_error}")
                
        except Exception as e:
            print(f" Critical error in emergency close: {e}")
class UserTradingProfile:
    def __init__(self):
        self.balance = ACCOUNT_BALANCE_START
        self.profit_target_percent = 5.0
        self.loss_target_percent = 2.0
        self.risk_per_trade_dollar = 100.0

        self.risk_level = "medium"  # low, medium, high
        self.trading_style = "standard"  # standard, scalping
        self.manual_approval = True
        self.approved_trades = []
        self.delete_history = False
        self.scalping_duration = 5
        self.daily_trade_limit = 10  
        self.position_sizes = {
            "low": 0.5,    # 0.5% risk per trade
            "medium": 1.0, # 1.0% risk per trade  
            "high": 2.0    # 2.0% risk per trade
        }
    def validate_risk_amount(self):
        min_reasonable = self.balance * 0.001
        max_reasonable = self.balance * 0.05
        
        if self.risk_per_trade_dollar < min_reasonable:
            print(f"Warning: Risk per trade (${self.risk_per_trade_dollar}) is very small for your account size")
            print(f"Minimum recommended: ${min_reasonable:.2f}")
        
        if self.risk_per_trade_dollar > max_reasonable:
            print(f"DANGER: Risk per trade (${self.risk_per_trade_dollar}) is too high for your account!")
            print(f"Maximum recommended: ${max_reasonable:.2f}")
            return False
            
        return True

    def calculate_dynamic_risk(self):
        """Calculate risk parameters based on user profile"""
        risk_multiplier = {
            "low": 0.5,
            "medium": 1.0,
            "high": 1.5
        }
        return risk_multiplier.get(self.risk_level, 1.0)

# New ScoutTradeManager class
class ScoutTradeManager:
    def __init__(self):
        self.active_scouts = {}
        self.confirmed_signals = {}  # Store confirmed profitable signals
    
    def cleanup_corrupted_scouts(self):
        """Remove scout trades that are missing required fields"""
        scouts = self.load_scout_trades()
        corrupted_scouts = []
        
        # Handle both dict and list formats
        if isinstance(scouts, dict):
            items = scouts.items()
        elif isinstance(scouts, list):
            items = [(i, scout) for i, scout in enumerate(scouts)]
        else:
            print("Warning: Invalid scouts format")
            return 0
        
        for scout_id, scout in items:
            required_fields = ['asset_type', 'symbol', 'signal', 'entry', 'tp', 'sl']
            if not all(field in scout for field in required_fields):
                corrupted_scouts.append(scout_id)
                print(f"Removing corrupted scout: {scout_id}")
        
        for scout_id in corrupted_scouts:
            if isinstance(scouts, dict) and scout_id in scouts:
                del scouts[scout_id]
            elif isinstance(scouts, list):
                # Remove by index (if we used enumerate) or by value
                if isinstance(scout_id, int) and scout_id < len(scouts):
                    scouts.pop(scout_id)
        
        self.save_scout_trades(scouts)
        return len(corrupted_scouts)
    
    def load_scout_trades(self):
        if os.path.exists(SCOUT_FILE):
            with open(SCOUT_FILE, 'r') as f:
                data = json.load(f)
                # Handle both list and dict formats
                if isinstance(data, list):
                    # Convert list to dict using scout_id as key
                    dict_data = {}
                    for scout in data:
                        if 'scout_id' in scout:
                            dict_data[scout['scout_id']] = scout
                        else:
                            # Create scout_id if missing
                            scout_id = f"scout_{scout.get('asset_type', 'unknown')}_{scout.get('symbol', 'unknown')}_{int(time.time())}"
                            scout['scout_id'] = scout_id
                            dict_data[scout_id] = scout
                    # Save back as dict format
                    self.save_scout_trades(dict_data)
                    return dict_data
                elif isinstance(data, dict):
                    return data
                else:
                    print(f"Warning: Unexpected data format in {SCOUT_FILE}")
                    return {}
        return {}
    
    def save_scout_trades(self, scouts):
        with open(SCOUT_FILE, 'w') as f:
            json.dump(scouts, f, indent=2)
    
    def save_scout_trades(self, scouts):
        # Ensure we're always saving a dictionary
        if isinstance(scouts, list):
            # Convert list to dict
            dict_scouts = {}
            for scout in scouts:
                if 'scout_id' in scout:
                    dict_scouts[scout['scout_id']] = scout
                else:
                    scout_id = f"scout_{scout.get('asset_type', 'unknown')}_{scout.get('symbol', 'unknown')}_{int(time.time())}"
                    scout['scout_id'] = scout_id
                    dict_scouts[scout_id] = scout
            scouts = dict_scouts
        
        with open(SCOUT_FILE, 'w') as f:
            json.dump(scouts, f, indent=2)
    def monitor_scout_trades(self, prices):
        """Monitor active scout trades and determine success - FIXED VERSION"""
        scouts = self.load_scout_trades()
        completed_scouts = []
        
        for scout_id, scout in scouts.items():
            # Skip if not monitoring
            if scout.get('status') != 'monitoring':
                continue
                
            # VALIDATE ALL REQUIRED FIELDS EXIST AND ARE NOT NONE
            required_fields = ['asset_type', 'symbol', 'signal', 'entry', 'tp', 'sl']
            if not all(field in scout for field in required_fields):
                print(f"Removing scout {scout_id}: missing required fields")
                completed_scouts.append(scout_id)
                continue
                
            if any(scout[field] is None for field in ['entry', 'tp', 'sl']):
                print(f"Removing scout {scout_id}: has None values in price fields")
                completed_scouts.append(scout_id)
                continue
                
            asset_type = scout['asset_type']
            symbol = scout['symbol']
            signal = scout['signal']
            entry_price = scout['entry']
            tp_price = scout['tp']
            sl_price = scout['sl']
            
            # Find current price
            current_price = None
            if asset_type == 'crypto' and prices.get('crypto'):
                for p in prices['crypto']:
                    if p['symbol'] == symbol:
                        current_price = p['price']
                        break
            elif asset_type == 'stocks' and prices.get('stocks'):
                for p in prices['stocks']:
                    if p['ticker'] == symbol:
                        current_price = p['price']
                        break
            elif asset_type == 'forex' and prices.get('forex'):
                for p in prices['forex']:
                    if p['pair'] == symbol:
                        current_price = p['rate']
                        break
            
            if not current_price:
                continue

            # PURE SIGNAL MODE LOGIC
            if not TRADING_SETTINGS.get('tradingMode', True):
                profit_percent = 0
                if scout.get('entry', 0) > 0:
                    if signal == "BUY":
                        profit_percent = ((current_price - entry_price) / entry_price) * 100
                    else:
                        profit_percent = ((entry_price - current_price) / entry_price) * 100
                
                if profit_percent >= TRADING_SETTINGS.get('signalConfirmationProfit', 1):
                    signal_key = f"{asset_type}_{symbol}_{signal}"
                    self.confirmed_signals[signal_key] = {
                        'timestamp': time.time(),
                        'entry_price': entry_price,
                        'tp_price': tp_price,
                        'sl_price': sl_price,
                        'profit_ratio': profit_percent / 100,
                        'scout_id': scout_id
                    }
                    print(f"PURE SIGNAL CONFIRMED: {signal} {symbol} at {current_price} ({profit_percent:.2f}%)")
                    self._close_scout_trade(scout, current_price, 'pure_signal_confirmed')
                    completed_scouts.append(scout_id)
                    continue # Move to next scout
                
            # REGULAR TRADING MODE LOGIC
            hit_tp = False
            hit_sl = False
            
            if signal == "BUY":
                if current_price >= tp_price:
                    hit_tp = True
                elif current_price <= sl_price:
                    hit_sl = True
            else:
                if current_price <= tp_price:
                    hit_tp = True
                elif current_price >= sl_price:
                    hit_sl = True
                    
            # Check time limit
            elapsed_time = time.time() - scout.get('start_time', time.time())
            time_expired = elapsed_time > (SCOUT_MONITOR_TIME_MINUTES * 60)
            
            if hit_tp:
                # NEW: ONLY CONFIRM IF PROFIT IS MEANINGFUL
                if self.meaningful_scout_confirmation(scout, current_price):
                    # Scout hit TP - calculate actual profit achieved vs target
                    # Calculate target profit distance
                    if signal == "BUY":
                        target_profit = tp_price - entry_price
                        actual_profit = current_price - entry_price
                    else:  # SELL
                        target_profit = entry_price - tp_price
                        actual_profit = entry_price - current_price
                    
                    # Calculate profit ratio (actual vs target)
                    if target_profit > 0:
                        profit_ratio = min(actual_profit / target_profit, 1.0)  # Cap at 1.0 (100%)
                    else:
                        profit_ratio = 0.0
                    
                    # If we hit TP, we achieved at least 100% of target
                    if profit_ratio >= SCOUT_PROFIT_THRESHOLD:
                        # Confirm signal as profitable
                        signal_key = f"{asset_type}_{symbol}_{signal}"
                        self.confirmed_signals[signal_key] = {
                            'timestamp': time.time(),
                            'entry_price': entry_price,
                            'tp_price': tp_price,
                            'sl_price': sl_price,
                            'profit_ratio': profit_ratio,
                            'scout_id': scout_id
                        }
                        
                        print(f"SCOUT SUCCESSFUL: {signal} {symbol} achieved {profit_ratio:.1%} of target!")
                        print(f"Signal confirmed as profitable - ready for larger trade")
                        
                        # Close scout trade
                        self._close_scout_trade(scout, current_price, 'successful')
                        completed_scouts.append(scout_id)
                        
                    else:
                        print(f"SCOUT PARTIAL: {signal} {symbol} only {profit_ratio:.1%} - not confirmed")
                        self._close_scout_trade(scout, current_price, 'partial')
                        completed_scouts.append(scout_id)
                else:
                    print(f"SCOUT REJECTED: {signal} {symbol} profit too small")
                    self._close_scout_trade(scout, current_price, 'small_profit')
                    completed_scouts.append(scout_id)
                
            elif not hit_sl and not time_expired:
                # Check for partial profit before TP/SL hit (for early confirmation)
                if signal == "BUY":
                    target_profit = tp_price - entry_price
                    current_profit = current_price - entry_price
                else:  # SELL
                    target_profit = entry_price - tp_price
                    current_profit = entry_price - current_price
                
                if target_profit > 0:
                    profit_ratio = current_profit / target_profit
                    
                    # If scout is showing strong profit (e.g., 70%+ of target), confirm early
                    if profit_ratio >= 0.7 and profit_ratio >= SCOUT_PROFIT_THRESHOLD:
                        # NEW: Check if profit is meaningful before confirming
                        if self.meaningful_scout_confirmation(scout, current_price):
                            signal_key = f"{asset_type}_{symbol}_{signal}"
                            if signal_key not in self.confirmed_signals:
                                self.confirmed_signals[signal_key] = {
                                    'timestamp': time.time(),
                                    'entry_price': entry_price,
                                    'tp_price': tp_price,
                                    'sl_price': sl_price,
                                    'profit_ratio': profit_ratio,
                                    'scout_id': scout_id
                                }
                                print(f"SCOUT EARLY CONFIRMATION: {signal} {symbol} showing {profit_ratio:.1%} profit - confirming signal")
                        
            elif hit_sl:
                print(f"SCOUT FAILED: {signal} {symbol} hit stop loss")
                self._close_scout_trade(scout, current_price, 'failed')
                completed_scouts.append(scout_id)
                
            elif time_expired:
                print(f"SCOUT TIMEOUT: {signal} {symbol} after {SCOUT_MONITOR_TIME_MINUTES} minutes")
                self._close_scout_trade(scout, current_price, 'timeout')
                completed_scouts.append(scout_id)
        
        completed_scouts_to_remove = []
        for scout_id in completed_scouts:
            if scout_id in scouts:
                scout = scouts[scout_id]
                # Only remove failed/timeout scouts, keep successful ones
                if scout.get('status') != 'successful':
                    del scouts[scout_id]
                    completed_scouts_to_remove.append(scout_id)

        self.save_scout_trades(scouts)
    def _close_scout_trade(self, scout, exit_price, reason):
        """Close a scout trade and update records - FIXED VERSION"""
        # Calculate P&L
        entry = scout.get('entry', 0)
        volume = scout.get('volume', 0)
        signal = scout.get('signal', 'BUY')
        
        if entry <= 0 or volume <= 0:
            print(f"Warning: Invalid scout data for closing - entry: {entry}, volume: {volume}")
            return
        
        if signal == "BUY":
            pnl = (exit_price - entry) * volume
        else:
            pnl = (entry - exit_price) * volume
        
        scout['exit_price'] = exit_price
        scout['pnl'] = round(pnl, 2)
        scout['exit_time'] = datetime.now().isoformat()
        scout['reason'] = reason
        
        # FIX: DON'T set status to 'closed' - set to 'successful' or 'failed'
        if reason == 'successful':
            scout['status'] = 'successful'
            scout['profit_ratio'] = 1.0  # 100% profit achieved
        else:
            scout['status'] = 'failed'
        
        print(f"Scout closed: P&L ${pnl:.2f} ({reason})")
        
        # FIX: Save the updated scout back to file instead of deleting it
        scouts = self.load_scout_trades()
        scout_id = scout.get('scout_id')
        if scout_id and scout_id in scouts:
            scouts[scout_id] = scout
            self.save_scout_trades(scouts)
    def is_signal_confirmed(self, asset_type, symbol, signal):
        """Check if a signal has been confirmed by a successful scout trade"""
        signal_key = f"{asset_type}_{symbol}_{signal}"
        
        if signal_key in self.confirmed_signals:
            confirmed_time = self.confirmed_signals[signal_key]['timestamp']
            # Signal valid for 2 hours after confirmation
            if time.time() - confirmed_time < (2 * 3600):
                return True, self.confirmed_signals[signal_key]
        
        return False, None
    
    def get_confirmed_signals_summary(self):
        """Get summary of all confirmed profitable signals"""
        active_confirmations = {}
        
        for signal_key, data in self.confirmed_signals.items():
            if time.time() - data['timestamp'] < (2 * 3600):  # Still valid
                asset_type, symbol, signal = signal_key.split('_', 2)
                if asset_type not in active_confirmations:
                    active_confirmations[asset_type] = []
                
                active_confirmations[asset_type].append({
                    'symbol': symbol,
                    'signal': signal,
                    'confirmed_at': datetime.fromtimestamp(data['timestamp']).strftime('%H:%M:%S'),
                    'profit_ratio': data['profit_ratio']
                })
        
        return active_confirmations
    def meaningful_scout_confirmation(self, scout, current_price):
        """Only confirm scouts with substantial profit potential"""
        entry = scout['entry']
        tp_price = scout['tp']
        
        # Calculate actual profit percentage
        if scout['signal'] == "BUY":
            profit_pct = ((tp_price - entry) / entry) * 100
        else:
            profit_pct = ((entry - tp_price) / entry) * 100
        
        # Require minimum profit
        min_profit = {
            'crypto': 0.5,  # 0.5% minimum for crypto
            'stocks': 0.3,  # 0.3% minimum for stocks  
            'forex': 0.2    # 0.2% minimum for forex
        }.get(scout['asset_type'], 0.3)
        
        return profit_pct >= min_profit
    def execute_scout_trade(self, asset_type, symbol, signal, entry_price, tp_pips, sl_pips, normal_volume, atr):
        scout_volume = max(0.01, normal_volume * SCOUT_TRADE_SIZE_PERCENT)
        
        if scout_volume <= 0:
            return None
            
        scout_id = f"scout_{asset_type}_{symbol}_{int(time.time())}"
        
        # Execute the scout trade
        scout_trade = execute_trade(asset_type, symbol, signal, entry_price, tp_pips, sl_pips, scout_volume, atr, is_scout=True)
        
        if scout_trade:
            # ENSURE ALL REQUIRED FIELDS ARE PRESENT
            required_fields = {
                'scout_id': scout_id,
                'normal_volume': normal_volume,
                'start_time': time.time(),
                'status': 'monitoring',
                'asset_type': asset_type,
                'symbol': symbol,
                'signal': signal,
                'entry': entry_price,
                'tp': scout_trade.get('tp', entry_price),  # Fallback to entry_price if missing
                'sl': scout_trade.get('sl', entry_price),  # Fallback to entry_price if missing
                'volume': scout_volume,
                'atr': atr
            }
            
            scout_trade.update(required_fields)
            
            # FIX: Actually save to file
            scouts = self.load_scout_trades()
            if isinstance(scouts, dict):
                scouts[scout_id] = scout_trade
            else:
                # Convert to dict if it's a list
                scouts = {scout_id: scout_trade}
                
            self.save_scout_trades(scouts)
            
            print(f"SCOUT TRADE EXECUTED: {signal} {symbol} @ {entry_price:.5f}, Volume: {scout_volume}")
            
        return scout_trade

class PositionTracker:
    def __init__(self):
        self.last_trade_time = {}
        self.open_positions = set()
    
    def can_trade(self, asset_type, symbol):
        key = f"{asset_type}_{symbol}"
        
        # Check if we already have an open position
        if key in self.open_positions:
            return False, "Position already open"
        
        # Check cooldown
        if key in self.last_trade_time:
            time_since_last = time.time() - self.last_trade_time[key]
            if time_since_last < (TRADE_COOLDOWN_MINUTES * 60):
                return False, f"Cooldown active ({int((TRADE_COOLDOWN_MINUTES * 60 - time_since_last)/60)}m remaining)"
        
        return True, "OK"
    
    def record_trade(self, asset_type, symbol):
        key = f"{asset_type}_{symbol}"
        self.last_trade_time[key] = time.time()
        self.open_positions.add(key)
    
    def remove_position(self, asset_type, symbol):
        key = f"{asset_type}_{symbol}"
        if key in self.open_positions:
            self.open_positions.remove(key)

# Initialize tracker (add this line right after the class)
position_tracker = PositionTracker()
class PerformanceMonitor:
    def __init__(self):
        self.start_time = time.time()
        self.daily_stats = {
            'trades': 0,
            'wins': 0,
            'losses': 0,
            'pnl': 0.0
        }
    
    def generate_daily_report(self):
        """Generate comprehensive daily performance report"""
        balance, total_trades, wins, total_pnl = load_account_state()
        open_trades = load_open_trades()
        history = load_trade_history()
        
        
        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
        avg_win = self._calculate_avg_win(history)
        avg_loss = self._calculate_avg_loss(history)
        profit_factor = self._calculate_profit_factor(history)
        max_drawdown = self._calculate_max_drawdown(history)
        
        report = f"""
         DAILY PERFORMANCE REPORT
        ===========================
        Date: {datetime.now().strftime('%Y-%m-%d')}
        
         ACCOUNT METRICS:
        Balance: ${balance:.2f}
        Total P&L: ${total_pnl:.2f}
        Open Trades: {len(open_trades)}
        
         TRADING METRICS:
        Total Trades: {total_trades}
        Win Rate: {win_rate:.1f}%
        Profit Factor: {profit_factor:.2f}
        Max Drawdown: {max_drawdown:.2f}%
        
         DAILY SUMMARY:
        Trades Today: {risk_manager.daily_trade_count}
        Daily P&L: ${risk_manager.daily_pnl:.2f}
        Consecutive Losses: {risk_manager.consecutive_losses}
        
         RISK METRICS:
        Daily Loss Limit: ${risk_manager.max_daily_loss:.2f}
        Account Drawdown Limit: {((ACCOUNT_BALANCE_START - balance) / ACCOUNT_BALANCE_START * 100):.1f}%
        """
        
        print(report)
        return report
    
    def _calculate_avg_win(self, history):
        wins = [t for t in history if t.get('pnl_usd', 0) > 0]
        return np.mean([t['pnl_usd'] for t in wins]) if wins else 0
    
    def _calculate_avg_loss(self, history):
        losses = [t for t in history if t.get('pnl_usd', 0) < 0]
        return np.mean([t['pnl_usd'] for t in losses]) if losses else 0
    
    def _calculate_profit_factor(self, history):
        gross_profit = sum(t['pnl_usd'] for t in history if t.get('pnl_usd', 0) > 0)
        gross_loss = abs(sum(t['pnl_usd'] for t in history if t.get('pnl_usd', 0) < 0))
        return gross_profit / gross_loss if gross_loss > 0 else float('inf')
    
    def _calculate_max_drawdown(self, history):
        if not history:
            return 0.0
        balances = [ACCOUNT_BALANCE_START]
        for trade in history:
            balances.append(balances[-1] + trade.get('pnl_usd', 0))
        
        peak = ACCOUNT_BALANCE_START
        max_dd = 0.0
        for balance in balances:
            if balance > peak:
                peak = balance
            dd = (peak - balance) / peak * 100
            if dd > max_dd:
                max_dd = dd
                
        return max_dd

# Initialize instances (copy from main_enhanced_3.py)
risk_manager = AdvancedRiskManager()
circuit_breaker = TradingCircuitBreaker()
scout_manager = ScoutTradeManager()
performance_monitor = PerformanceMonitor()

# Copy all functions from main_enhanced_3.py that are needed
# [PASTE THE FOLLOWING FUNCTIONS HERE FROM main_enhanced_3.py:
def load_account_state():
    """Load or initialize account state (balance, stats)."""
    if os.path.exists(ACCOUNT_STATE_FILE):
        with open(ACCOUNT_STATE_FILE, 'r') as f:
            state = json.load(f)
            return state.get('balance', ACCOUNT_BALANCE_START), state.get('total_trades', 0), state.get('wins', 0), state.get('total_pnl', 0.0)
    
    """
    state = {'balance': ACCOUNT_BALANCE_START, 'total_trades': 0, 'wins': 0, 'total_pnl': 0.0}
    save_account_state(state)
    return ACCOUNT_BALANCE_START, 0, 0, 0.0
    """
    save_account_state(balance=ACCOUNT_BALANCE_START , total_trades=0 , wins=0 , total_pnl=0)
    return ACCOUNT_BALANCE_START, 0, 0, 0.0
def save_account_state(balance, total_trades, wins, total_pnl):
    """Save account state after updates (safe against zero trades)."""
    state = {'balance': balance, 'total_trades': total_trades, 'wins': wins, 'total_pnl': total_pnl}
    with open(ACCOUNT_STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)
    
    if total_trades and total_trades > 0:
        win_rate_str = f"{(wins / total_trades * 100.0):.1f}%"
    else:
        win_rate_str = "N/A"
    print(f"Account updated: Balance ${balance:.2f}, Total Trades: {total_trades}, Win Rate: {win_rate_str}")
def load_open_trades():
    """Load open trades from trades.json."""
    if os.path.exists(TRADE_FILE):
        with open(TRADE_FILE, 'r') as f:
            return json.load(f)
    return []
def save_open_trades(trades):
    """Save open trades."""
    with open(TRADE_FILE, 'w') as f:
        json.dump(trades, f, indent=2)
def save_trade_history(history):
    """Append to and save trade history."""
    with open(TRADE_HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)
def execute_trade(asset_type, symbol, signal, entry_price, tp_pips, sl_pips, volume, atr, is_scout=False):
    # --- Trade Rate Limiting ---
    now = time.time()
    while TRADE_RATE_STATE['timestamps'] and now - TRADE_RATE_STATE['timestamps'][0] > 3600:
        TRADE_RATE_STATE['timestamps'].pop(0)
    
    if len(TRADE_RATE_STATE['timestamps']) >= MAX_TRADES_PER_HOUR:
        _logger.warning(f"Trade rate limit reached ({MAX_TRADES_PER_HOUR}/hr). Skipping trade for {symbol}.")
        return None
    
    TRADE_RATE_STATE['timestamps'].append(now)
    # --- End of Rate Limiting ---

    if not TRADING_SETTINGS.get('tradingMode', True):
        print(f"SIGNAL MODE: Would execute {signal} {symbol} @ {entry_price}. No trade placed.")
        return None

    import time as _time
    try:
        if os.path.exists(_config.EMERGENCY_STOP_FILE):
            _logger.error('Emergency stop file present - aborting trade')
            return None
    except Exception:
        pass
    
    # Check DRY_RUN setting - default to False for live trading
    dry_run = getattr(_config, 'DRY_RUN', False)
    if dry_run:
        _logger.info(f'DRY_RUN active - simulating trade: {asset_type} {symbol} {signal} at {entry_price}')
        try:
            th = []
            if os.path.exists(_config.TRADE_HISTORY_FILE):
                import json as _json
                with open(_config.TRADE_HISTORY_FILE, 'r') as _f:
                    th = _json.load(_f)
            rec = dict(asset_type=asset_type, symbol=symbol, signal=signal, entry_price=entry_price, tp_pips=tp_pips, sl_pips=sl_pips, volume=volume, atr=atr, simulated=True, ts=_time.time())
            th.append(rec)
            import json as _json
            with open(_config.TRADE_HISTORY_FILE, 'w') as _f:
                _json.dump(th, _f, indent=2)
        except Exception as _e:
            _logger.exception('Failed to write simulated trade: %s', _e)
            return {'simulated': True}

    if circuit_breaker.emergency_stop:
        print(f" Trade blocked: Emergency stop active")
        return None
        
    market_ok, market_reason = circuit_breaker.market_condition_check(asset_type)
    if not market_ok:
        print(f" Trade blocked: {market_reason}")
        return None
    
    # FIX: Skip daily trade limit check for scout trades
    if not is_scout:
        risk_ok, risk_reason = risk_manager.pre_trade_checks(
            asset_type, symbol, signal, entry_price, sl_pips, volume
        )
        if not risk_ok:
            print(f" Trade blocked: {risk_reason}")
            return None
    else:
        # For scout trades, only check critical risk limits (not daily count)
        if volume <= 0:
            return None
    
    
    # --- Commission Fee Logic ---
    commission_fee = TRADING_SETTINGS.get('commission_fee', 0.001) # Default to 0.1%
    if signal == "BUY":
        entry_price *= (1 + commission_fee)
    else: # SELL
        entry_price *= (1 - commission_fee)
    # --- End of Commission Fee Logic ---

    trades = load_open_trades()
    trade_id = len(trades) + 1
    pair_info = get_pair_info(symbol) if asset_type == 'forex' else {"pip_value": PIP_VALUE_DEFAULT}
    pip_value = pair_info['pip_value']
    
    sl_distance = sl_pips * pip_value
    tp_distance = tp_pips * pip_value
    
    if signal == "BUY":
        sl_price = entry_price - sl_distance
        tp_price = entry_price + tp_distance
    else:  
        sl_price = entry_price + sl_distance
        tp_price = entry_price - tp_distance
    
    trade = {
        'id': trade_id,
        'asset_type': asset_type,
        'symbol': symbol,
        'signal': signal,
        'entry': entry_price,
        'tp': tp_price,
        'sl': sl_price,
        'volume': volume,
        'atr': atr,
        'risk_usd': volume * sl_distance,
        'open_time': datetime.now().isoformat(),
        'status': 'open'
    }
    
    trades.append(trade)
    save_open_trades(trades)
    
    # FIX: Don't count scout trades toward daily limit
    if not is_scout:
        risk_manager.daily_trade_count += 1
    
    print(f" Executed {signal} {symbol}: Entry {entry_price}, TP {tp_price:.5f}, SL {sl_price:.5f}, Volume {volume}")
    
    send_trade_alert(trade, "OPEN")
    
    return trade
def send_trade_alert(trade, action):
    """Send trade alerts (integrate with your preferred notification service)"""
    message = f"""
     {action} TRADE
    Symbol: {trade['symbol']}
    Signal: {trade['signal']}
    Entry: {trade['entry']:.5f}
    TP: {trade['tp']:.5f}
    SL: {trade['sl']:.5f}
    Volume: {trade['volume']}
    Risk: ${trade['risk_usd']:.2f}
    Time: {datetime.now().strftime('%H:%M:%S')}
    """
    print(message)
def trade_verdict_text(pnl_usd):
    """Return an experienced-trader style short verdict for a closed trade.
    - Good real: clear positive and sizable win
    - Bad real: clear negative and sizable loss
    - Neutral: small win/loss or break-even
    Uses absolute thresholds relative to account starting balance.
    """
    pct = (pnl_usd / ACCOUNT_BALANCE_START) * 100.0
    if pnl_usd >= ACCOUNT_BALANCE_START * 0.01:  
        return "Good (real good)"
    if pnl_usd <= -ACCOUNT_BALANCE_START * 0.01:
        return "Bad (real bad)"
    if abs(pnl_usd) < ACCOUNT_BALANCE_START * 0.001:  
        return "Neutral"
    return "Mixed"
    
def check_trade_exits(prices):
    """Check all open trades for TP/SL hits using live prices. Update balance/P&L."""
    trades = load_open_trades()
    if not trades:
        return
    history = load_trade_history()
    balance, total_trades, wins, total_pnl = load_account_state()
    closed_any = False
    for trade in trades[:]:  
        if trade['status'] != 'open':
            continue
        asset_type = trade['asset_type']
        symbol = trade['symbol']
        current_price = None
        
        if asset_type == 'crypto' and prices.get('crypto'):
            for p in prices['crypto']:
                if p['symbol'] == symbol:
                    current_price = p['price']
                    break
        elif asset_type == 'stocks' and prices.get('stocks'):
            for p in prices['stocks']:
                if p['ticker'] == symbol:
                    current_price = p['price']
                    break
        elif asset_type == 'forex' and prices.get('forex'):
            for p in prices['forex']:
                if p['pair'] == symbol:
                    current_price = p['rate']
                    break
        if current_price is None:
            continue  
        signal = trade['signal']
        tp_price = trade['tp']
        sl_price = trade['sl']
        volume = trade['volume']
        hit_tp = False
        hit_sl = False
        if signal == "BUY":
            if current_price >= tp_price:
                hit_tp = True
            elif current_price <= sl_price:
                hit_sl = True
        else:  
            if current_price <= tp_price:
                hit_tp = True
            elif current_price >= sl_price:
                hit_sl = True
        if hit_tp or hit_sl:
            
            entry = trade['entry']
            exit_price = tp_price if hit_tp else sl_price
            
            # --- Commission Fee on Exit ---
            commission_fee = TRADING_SETTINGS.get('commission_fee', 0.001)
            if signal == "BUY":
                # Selling to close the position
                exit_price *= (1 - commission_fee)
            else: # SELL
                # Buying to close the position
                exit_price *= (1 + commission_fee)
            # --- End of Commission Fee on Exit ---

            # FIX: Use correct pip/point values for P&L calculation
            if asset_type == 'forex':
                pair_info = get_pair_info(symbol)
                pip_value = pair_info['pip_value']
                pips_hit = abs(exit_price - entry) / pip_value
                if signal == "SELL":
                    pips_hit = -pips_hit
                usd_per_pip_per_lot = 10.0
                pnl_usd = pips_hit * volume * usd_per_pip_per_lot
            elif asset_type == 'crypto':
                # Crypto: calculate P&L directly from price difference
                pnl_usd = (exit_price - entry) * volume if signal == "BUY" else (entry - exit_price) * volume
                # Calculate pips for display (1 point = 1% of price)
                point_value = entry * 0.01
                pips_hit = abs(exit_price - entry) / point_value if point_value > 0 else 0
                if signal == "SELL":
                    pips_hit = -pips_hit
            else:  # stocks
                # Stocks: calculate P&L directly from price difference
                pnl_usd = (exit_price - entry) * volume if signal == "BUY" else (entry - exit_price) * volume
                # Calculate points for display (1 point = $0.01)
                point_value = 0.01
                pips_hit = abs(exit_price - entry) / point_value
                if signal == "SELL":
                    pips_hit = -pips_hit
            balance += pnl_usd
            total_trades += 1
            if pnl_usd > 0:
                wins += 1
            total_pnl += pnl_usd
            
            trade['status'] = 'closed'
            trade['exit_price'] = exit_price
            trade['pips'] = pips_hit
            trade['pnl_usd'] = round(pnl_usd, 2)
            trade['exit_time'] = datetime.now().isoformat()
            trade['hit_tp'] = hit_tp
            
            try:
                trade['verdict'] = trade_verdict_text(pnl_usd)
            except Exception:
                trade['verdict'] = 'Unknown'
            history.append(trade)
            trades.remove(trade)  
            closed_any = True
            print(f"Closed {signal} {symbol}: P&L ${pnl_usd:.2f}, New Balance ${balance:.2f}")
    if closed_any:
        save_open_trades(trades)
        save_trade_history(history)
        save_account_state(balance, total_trades, wins, total_pnl)
def check_trade_exits_with_tracking(prices):
    """Update position tracker when trades close"""
    # Store current open trades before checking exits
    open_before = load_open_trades()
    open_symbols_before = set(f"{t['asset_type']}_{t['symbol']}" for t in open_before)
    
    # Run original exit checks
    check_trade_exits(prices)
    
    # Check which trades closed
    open_after = load_open_trades() 
    open_symbols_after = set(f"{t['asset_type']}_{t['symbol']}" for t in open_after)
    
    # Remove positions that are no longer open
    for symbol_key in open_symbols_before:
        if symbol_key not in open_symbols_after:
            asset_type, symbol = symbol_key.split('_', 1)
            position_tracker.remove_position(asset_type, symbol)
def load_trade_history():
    """Load closed trade history."""
    if os.path.exists(TRADE_HISTORY_FILE):
        with open(TRADE_HISTORY_FILE, 'r') as f:
            return json.load(f)
    return []

def check_trade_timeouts(prices):
    """Close trades that have been open too long"""
    trades = load_open_trades()
    if not trades:
        return
        
    history = load_trade_history()
    balance, total_trades, wins, total_pnl = load_account_state()
    closed_any = False
    
    for trade in trades[:]:
        if trade['status'] != 'open':
            continue
            
        open_time = datetime.fromisoformat(trade['open_time'])
        hours_open = (datetime.now() - open_time).total_seconds() / 3600
        
        if hours_open > MAX_TRADE_DURATION_HOURS:
            # Force close at current price
            asset_type = trade['asset_type']
            symbol = trade['symbol']
            current_price = None
            
            # Find current price
            if asset_type == 'forex' and prices.get('forex'):
                for p in prices['forex']:
                    if p['pair'] == symbol:
                        current_price = p['rate']
                        break
            elif asset_type == 'crypto' and prices.get('crypto'):
                for p in prices['crypto']:
                    if p['symbol'] == symbol:
                        current_price = p['price']
                        break
            elif asset_type == 'stocks' and prices.get('stocks'):
                for p in prices['stocks']:
                    if p['ticker'] == symbol:
                        current_price = p['price']
                        break
            
            if current_price:
                # Calculate P&L for timeout close
                entry = trade['entry']
                volume = trade['volume']
                signal = trade['signal']
                
                if signal == "BUY":
                    pnl_usd = (current_price - entry) * volume
                else:
                    pnl_usd = (entry - current_price) * volume
                
                # Forex-specific P&L calculation
                if asset_type == 'forex':
                    pair_info = get_pair_info(symbol)
                    pip_value = pair_info['pip_value']
                    pips = abs(current_price - entry) / pip_value
                    usd_per_pip_per_lot = 10.0
                    pnl_usd = pips * volume * usd_per_pip_per_lot
                    if signal == "SELL":
                        pnl_usd = -pnl_usd
                
                # Update account
                balance += pnl_usd
                total_trades += 1
                if pnl_usd > 0:
                    wins += 1
                total_pnl += pnl_usd
                
                # Close trade
                trade['status'] = 'closed'
                trade['exit_price'] = current_price
                trade['pips'] = abs(current_price - entry) / pip_value if asset_type == 'forex' else 0
                trade['pnl_usd'] = round(pnl_usd, 2)
                trade['exit_time'] = datetime.now().isoformat()
                trade['hit_tp'] = False
                trade['timeout'] = True
                trade['verdict'] = trade_verdict_text(pnl_usd)
                
                history.append(trade)
                trades.remove(trade)
                closed_any = True
                
                print(f" TIMEOUT CLOSE: {signal} {symbol} after {hours_open:.1f}h, P&L: ${pnl_usd:.2f}")
    
    if closed_any:
        save_open_trades(trades)
        save_trade_history(history)
        save_account_state(balance, total_trades, wins, total_pnl)

def auto_reset_open_trades(prices):
    """Force-close or reset open trades every AUTO_RESET_INTERVAL seconds.
    This will close open trades at current market price and mark them with reason 'reset'.
    It uses the same P&L calculation as check_trade_exits but always forces an exit.
    """
    trades = load_open_trades()
    if not trades:
        return
    history = load_trade_history()
    balance, total_trades, wins, total_pnl = load_account_state()
    closed_count = 0

    for trade in trades[:]:
        try:
            if trade.get('status') != 'open':
                continue
            asset_type = trade['asset_type']
            symbol = trade['symbol']
            current_price = None

            if asset_type == 'crypto' and prices.get('crypto'):
                for p in prices['crypto']:
                    if p['symbol'] == symbol:
                        current_price = p['price']
                        break
            elif asset_type == 'stocks' and prices.get('stocks'):
                for p in prices['stocks']:
                    if p['ticker'] == symbol:
                        current_price = p['price']
                        break
            elif asset_type == 'forex' and prices.get('forex'):
                for p in prices['forex']:
                    if p['pair'] == symbol:
                        current_price = p['rate']
                        break

            if current_price is None:
                
                continue

            entry = trade['entry']
            volume = trade.get('volume', 1)
            signal = trade['signal']

            pair_info = get_pair_info(symbol) if asset_type == 'forex' else { 'pip_value': PIP_VALUE_DEFAULT }
            pip_value = pair_info['pip_value']

            if signal == 'BUY':
                pnl_usd = (current_price - entry) * volume
            else:
                pnl_usd = (entry - current_price) * volume

            
            if asset_type == 'forex':
                usd_per_pip_per_lot = 10.0
                
                pips = abs(current_price - entry) / (pip_value if pip_value > 0 else PIP_VALUE_DEFAULT)
                if signal == 'SELL':
                    pips = -pips
                pnl_usd = pips * volume * usd_per_pip_per_lot

            balance += pnl_usd
            total_trades += 1
            if pnl_usd > 0:
                wins += 1
            total_pnl += pnl_usd

            trade['status'] = 'closed'
            trade['exit_price'] = current_price
            trade['pips'] = abs(current_price - entry) / (pip_value if pip_value > 0 else PIP_VALUE_DEFAULT)
            trade['pnl_usd'] = round(pnl_usd, 2)
            trade['exit_time'] = datetime.now().isoformat()
            trade['hit_tp'] = False
            trade['reset_reason'] = 'auto_reset_interval'
            try:
                trade['verdict'] = trade_verdict_text(pnl_usd)
            except Exception:
                trade['verdict'] = 'Unknown'

            history.append(trade)
            trades.remove(trade)
            closed_count += 1
            print(f"Auto-reset closed {signal} {symbol} @ {current_price:.5f}, P&L: ${pnl_usd:.2f}")

        except Exception as e:
            print(f"Error auto-resetting trade {trade.get('id', 'unknown')}: {e}")
            continue

    if closed_count > 0:
        save_open_trades(trades)
        save_trade_history(history)
        save_account_state(balance, total_trades, wins, total_pnl)
        print(f"Auto-reset completed: {closed_count} trades closed")

def enhanced_main_loop_with_scout(prices):
    """
    Enhanced main trading loop with the Scout System, adapted for backtesting.
    """
    try:
        # Check for trade exits
        check_trade_exits_with_tracking(prices)
        
        # Monitor scout trades
        scout_manager.monitor_scout_trades(prices)
        
        # Generate signals and execute trades
        sentiment_df = load_data('sentiment', 24)
        
        for asset_type in ['crypto', 'stocks', 'forex']:
            if not TRADING_SETTINGS.get(f'trade{asset_type.capitalize()}', True):
                continue

            model, feature_columns = load_model(asset_type)
            if not model:
                continue
                
            if asset_type in prices:
                for price_data in prices[asset_type]:
                    symbol = price_data.get('symbol') or price_data.get('ticker') or price_data.get('pair')
                    
                    features, _ = get_latest_features(asset_type, sentiment_df, symbol)
                    if not features:
                        continue

                    # Make prediction
                    prediction = model.predict_one(features)
                    confidence = model.predict_proba_one(features).get(1, 0.0)

                    if confidence > 0.65: # Example threshold
                        signal = "BUY" if prediction == 1 else "SELL"
                        entry_price = price_data['price'] if asset_type != 'forex' else price_data['rate']
                        
                        # ATR for SL/TP
                        df = load_data(asset_type, 24) # In a real backtest, this should use the historical data up to the current point
                        df = apply_ta(df, asset_type)
                        atr = df['ATR'].iloc[-1] if 'ATR' in df.columns and not df.empty else 0.01
                        
                        if atr > 0:
                            sl_pips = (atr * ATR_MULTIPLIER_SL) / (0.0001 if asset_type == 'forex' else 1)
                            tp_pips = sl_pips * REWARD_RISK_RATIO
                            
                            # Execute scout trade
                            scout_manager.execute_scout_trade(asset_type, symbol, signal, entry_price, tp_pips, sl_pips, 1, atr)

    except Exception as e:
        _logger.exception("Error in main loop: %s", e)

def convert_timeframe_to_hours(timeframe_str):
    """Converts a timeframe string like '5m', '1h', '4h', '1d' to hours."""
    if not isinstance(timeframe_str, str):
        return 24  # Default
    
    timeframe_str = timeframe_str.lower()
    if 'm' in timeframe_str:
        return int(timeframe_str.replace('m', '')) / 60
    elif 'h' in timeframe_str:
        return int(timeframe_str.replace('h', ''))
    elif 'd' in timeframe_str:
        return int(timeframe_str.replace('d', '')) * 24
    else:
        return 24 # Default to 24 hours if format is unknown

def load_data(asset_type, lookback_hours=None, full_history=False, start_date=None, end_date=None):
    """
    Load data from CSV with robust datetime parsing for all formats.
    Now supports date range filtering for backtesting.
    """
    if lookback_hours is None and not full_history:
        lookback_hours = convert_timeframe_to_hours(TRADING_SETTINGS.get('timeframe', '1d'))

    file = CSV_FILES.get(asset_type)
    if not file or not os.path.exists(file):
        print(f"No {asset_type} data file found.")
        return pd.DataFrame()
    
    try:
        df = pd.read_csv(file)
        
        time_col = 'event_time' if asset_type == 'crypto' else 'timestamp'
        
        if time_col in df.columns:
            df[time_col] = pd.to_datetime(df[time_col], format='mixed', errors='coerce', utc=True)
            df = df.dropna(subset=[time_col])
            
            if start_date and end_date:
                start_date = pd.to_datetime(start_date, utc=True)
                end_date = pd.to_datetime(end_date, utc=True)
                df = df[(df[time_col] >= start_date) & (df[time_col] <= end_date)]
            elif not full_history:
                from datetime import timezone
                cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
                df = df[df[time_col] > cutoff]
                
        return df
        
    except Exception as e:
        print(f" Error loading {asset_type} data: {e}")
        return pd.DataFrame()
def get_latest_prices(data):
    """
    Get latest prices for the current backtesting timestamp.
    """
    prices = {}
    for asset_type, df in data.items():
        if not df.empty:
            prices[asset_type] = []
            # In a backtest, the 'latest' is the current row of the dataframe
            # This function will need to be called within a loop that iterates over the dataframe
            # For simplicity, we'll take the last row of the provided dataframe slice
            for symbol in df['symbol' if asset_type == 'crypto' else 'ticker' if asset_type == 'stocks' else 'pair'].unique():
                sym_data = df[df['symbol' if asset_type == 'crypto' else 'ticker' if asset_type == 'stocks' else 'pair'] == symbol].iloc[-1]
                if asset_type == 'crypto':
                    prices[asset_type].append({
                        'symbol': symbol, 'price': sym_data['close'], 'volume_base': sym_data['volume_base'],
                        'timestamp': sym_data['event_time']
                    })
                elif asset_type == 'stocks':
                    prices[asset_type].append({
                        'ticker': symbol, 'price': sym_data['close'], 'volume': sym_data['volume'],
                        'timestamp': sym_data['timestamp']
                    })
                elif asset_type == 'forex':
                    prices[asset_type].append({
                        'pair': symbol, 'rate': sym_data['rate'], 'pip_value': sym_data['pip_value'],
                        'timestamp': sym_data['timestamp']
                    })
    return prices

def run_backtest(start_date, end_date):
    """
    Main backtesting function.
    """
    print(f"Starting backtest from {start_date} to {end_date}...")

    # 1. Load all data for the period
    all_data = {}
    for asset_type in ['crypto', 'stocks', 'forex']:
        all_data[asset_type] = load_data(asset_type, full_history=True, start_date=start_date, end_date=end_date)
        if not all_data[asset_type].empty:
            # Ensure the data is sorted by time
            time_col = 'event_time' if asset_type == 'crypto' else 'timestamp'
            all_data[asset_type] = all_data[asset_type].sort_values(by=time_col)

    # For simplicity, we'll iterate through the days of the backtest period.
    # A more granular approach would be to merge all data and iterate tick-by-tick or minute-by-minute.
    current_date = start_date
    while current_date <= end_date:
        print(f"--- Backtesting for day: {current_date.strftime('%Y-%m-%d')} ---")
        
        # Get data for the current day
        daily_data = {}
        for asset_type, df in all_data.items():
            if not df.empty:
                time_col = 'event_time' if asset_type == 'crypto' else 'timestamp'
                daily_data[asset_type] = df[df[time_col].dt.date == current_date.date()]

        # Simulate the main loop for this day
        if any(not df.empty for df in daily_data.values()):
            # This is a simplified loop. A real backtest would iterate through each timestamp in the day.
            # For this example, we'll just use the data for the whole day.
            prices = get_latest_prices(daily_data)
            
            # We need to adapt the main loop to work with this daily data
            # For now, let's just call a modified version of the main loop
            enhanced_main_loop_with_scout(prices)

        current_date += timedelta(days=1)

    # 5. Print summary
    print("\n--- Backtest Finished ---")
    performance_monitor.generate_daily_report()


if __name__ == "__main__":
    # Define the backtesting period
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    # Run the backtest
    run_backtest(start_date, end_date)


def apply_ta(df, asset_type, volume_col=None):
    """
    Apply technical indicators using pandas_ta with proper column handling
    and ASSET-SPECIFIC ATR sanity checks.
    """
    if df.empty:
        return df
    
    df = df.copy()
    
    # Handle different asset types
    if asset_type == 'forex':
        df['open'] = df['high'] = df['low'] = df['close'] = df['rate']
        volume_col = None  
    
    # Ensure we have a close column
    if 'close' not in df.columns:
        df['close'] = df.get('rate', df.get('price', 0))
        print(f"Warning: No 'close' column in {asset_type} data; using fallback.")
    
    # RSI
    df['RSI'] = pta.rsi(df['close'], length=14)
    
    # MACD
    try:
        macd_data = pta.macd(df['close'], fast=12, slow=26, signal=9)
        if macd_data is not None and not macd_data.empty:
            macd_data = macd_data.rename(columns={
                'MACD_12_26_9': 'MACD',
                'MACDs_12_26_9': 'MACD_signal', 
                'MACDh_12_26_9': 'MACD_histogram'
            })
            df = pd.concat([df, macd_data], axis=1)
    except Exception as e:
        print(f"MACD calculation error: {e}")
        df['MACD'] = 0.0
        df['MACD_signal'] = 0.0
        df['MACD_histogram'] = 0.0
    
    # Moving averages
    df['SMA50'] = pta.sma(df['close'], length=50)
    df['EMA20'] = pta.ema(df['close'], length=20)
    
    # ADX
    try:
        adx_data = pta.adx(df['high'], df['low'], df['close'], length=14)
        if adx_data is not None and not adx_data.empty:
            adx_data = adx_data.rename(columns={
                'ADX_14': 'ADX',
                'DMP_14': 'DMP',
                'DMN_14': 'DMN'
            })
            df = pd.concat([df, adx_data], axis=1)
    except Exception as e:
        print(f"ADX calculation error: {e}")
        df['ADX'] = 0.0
        df['DMP'] = 0.0
        df['DMN'] = 0.0
    
    # ATR
    df['ATR'] = pta.atr(df['high'], df['low'], df['close'], length=14)
    
    # FIXED: ASSET-SPECIFIC ATR SANITY CHECKS
    if 'ATR' in df.columns:
        if asset_type == 'forex':
            # Forex: typically 0.0005-0.015 (5-150 pips)
            max_reasonable_atr = 0.020  # 200 pips maximum
            df['ATR'] = df['ATR'].clip(upper=max_reasonable_atr)
            
        elif asset_type == 'crypto':
            # Crypto: can be more volatile, but cap at 20% of price
            # FIX: Create a temporary column for the comparison
            max_reasonable_atr = df['close'] * 0.20
            df['ATR'] = np.where(df['ATR'] > max_reasonable_atr, max_reasonable_atr, df['ATR'])
            
        else:  # stocks
            # Stocks: cap at 15% of price
            max_reasonable_atr = df['close'] * 0.15
            df['ATR'] = np.where(df['ATR'] > max_reasonable_atr, max_reasonable_atr, df['ATR'])
    
    # Volume indicators (if volume data available)
    if volume_col and volume_col in df.columns and not df[volume_col].isna().all():
        try:
            df['OBV'] = pta.obv(df['close'], df[volume_col])
            df['CMF'] = pta.cmf(df['high'], df['low'], df['close'], df[volume_col])
        except Exception as e:
            print(f"Volume indicator error: {e}")
            df['OBV'] = 0.0
            df['CMF'] = 0.0
    else:
        df['OBV'] = 0.0
        df['CMF'] = 0.0
    
    # Fill NaN values for all TA columns
    ta_columns = [
        'RSI', 'MACD', 'MACD_signal', 'MACD_histogram', 'SMA50', 'EMA20', 
        'ADX', 'DMP', 'DMN', 'ATR', 'OBV', 'CMF'
    ]
    
    for col in ta_columns:
        if col in df.columns:
            df[col] = df[col].fillna(0.0)
        else:
            df[col] = 0.0
    
    return df
def save_model(model, feature_columns, asset_type):
    """Save trained model to file"""
    try:
        model_data = {
            'model': model,
            'feature_columns': feature_columns,
            'timestamp': time.time()
        }
        with open(f'models/{asset_type}_model.pkl', 'wb') as f:
            pickle.dump(model_data, f)
        print(f"Saved {asset_type} model")
    except Exception as e:
        print(f" Error saving {asset_type} model: {e}")
def load_model(asset_type):
    """Load trained model from file"""
    try:
        model_path = f'models/{asset_type}_model.pkl'
        if os.path.exists(model_path):
            with open(model_path, 'rb') as f:
                model_data = pickle.load(f)
            
            # Check if model isn't too old (e.g., 7 days)
            if time.time() - model_data['timestamp'] < 604800:  # 7 days
                print(f" Loaded existing {asset_type} model")
                return model_data['model'], model_data['feature_columns']
            else:
                print(f" {asset_type} model too old, retraining...")
        else:
            print(f"No existing {asset_type} model found")
    except Exception as e:
        print(f" Error loading {asset_type} model: {e}")
    
    return None, []
def train_model_from_data(asset_type, sentiment_df):
    """
    Train River LogisticRegression on full historical data and update model with live data.
    Returns (model, feature_columns) or (None, []) on failure.
    """
    try:
        cfg = {
            'crypto': {'file': CSV_FILES['crypto'], 'time_col': 'event_time', 'volume_col': 'volume_base', 'symbol_col': 'symbol', 'price_col': 'close'},
            'stocks': {'file': CSV_FILES['stocks'], 'time_col': 'timestamp', 'volume_col': 'volume', 'symbol_col': 'ticker', 'price_col': 'close'},
            'forex': {'file': CSV_FILES['forex'], 'time_col': 'timestamp', 'volume_col': None, 'symbol_col': 'pair', 'price_col': 'rate'}
        }
        
        if asset_type not in cfg:
            print(f" No configuration for {asset_type}")
            return None, []
        
        cfg = cfg[asset_type]
        df = load_data(asset_type, full_history=True)
        
        if df.empty:
            print(f" No data available for {asset_type}")
            return None, []
        
        df = apply_ta(df, asset_type, cfg['volume_col'])
        
        # Check if we have enough data after TA
        if df.empty:
            print(f" No data after TA for {asset_type}")
            return None, []
        
        df['date'] = pd.to_datetime(df[cfg['time_col']]).dt.date
        
        if not sentiment_df.empty:
            sentiment_df['date'] = pd.to_datetime(sentiment_df['publishedAt']).dt.date
            daily_sent = sentiment_df.groupby('date')['sentiment_score'].mean().reset_index()
            df = pd.merge(df, daily_sent, on='date', how='left')
            df['sentiment_score'] = df['sentiment_score'].fillna(0)
        else:
            df['sentiment_score'] = 0
        
        # Create target variable
        df['target'] = (df[cfg['price_col']].shift(-1) > df[cfg['price_col']]).astype(int)
        df = df.dropna(subset=['target'])
        
        if df.empty:
            print(f" No valid targets for {asset_type}")
            return None, []
        
        excluded = [
            cfg['time_col'], cfg['symbol_col'], 'open', 'high', 'low', cfg['price_col'], 
            'volume', 'volume_base', 'volume_quote', 'date', 'target', 'pip_value', 
            'name', 'base', 'quote'
        ]
        
        expected_ta_columns = [
            'RSI', 'MACD', 'MACD_signal', 'MACD_histogram', 'SMA50', 'EMA20', 
            'ADX', 'DMP', 'DMN', 'ATR', 'OBV', 'CMF', 'sentiment_score'
        ]
        
        feature_columns = []
        for col in expected_ta_columns:
            if col in df.columns:
                feature_columns.append(col)
        
        if not feature_columns:
            print(f" No feature columns available for {asset_type}")
            return None, []
        
        df[feature_columns] = df[feature_columns].apply(pd.to_numeric, errors='coerce').fillna(0)
        
        model = preprocessing.StandardScaler() | linear_model.LogisticRegression()
        
        # Continuous learning from live data
        training_samples = 0
        for _, row in df.iterrows():
            try:
                features = {}
                for col in feature_columns:
                    if col in row and pd.notna(row[col]):
                        features[col] = float(row[col])
                    else:
                        features[col] = 0.0
                
                if features:  # Only learn if we have valid features
                    model.learn_one(features, row['target'])
                    training_samples += 1
            except Exception as e:
                continue  # Skip problematic rows
        
        if training_samples == 0:
            print(f" No successful training samples for {asset_type}")
            return None, []
        if model and feature_columns:
            save_model(model, feature_columns, asset_type)
        print(f" Initial training completed for {asset_type}: {training_samples} samples, {len(feature_columns)} features")            
        return model, feature_columns
        
    except Exception as e:
        print(f" Error training model for {asset_type}: {e}")
        return None, []

def save_model(model, feature_columns, asset_type):
    """Save trained model to file"""
    try:
        model_data = {
            'model': model,
            'feature_columns': feature_columns,
            'timestamp': time.time()
        }
        with open(f'models/{asset_type}_model.pkl', 'wb') as f:
            pickle.dump(model_data, f)
        print(f"Saved {asset_type} model")
    except Exception as e:
        print(f" Error saving {asset_type} model: {e}")
def load_model(asset_type):
    """Load trained model from file"""
    try:
        model_path = f'models/{asset_type}_model.pkl'
        if os.path.exists(model_path):
            with open(model_path, 'rb') as f:
                model_data = pickle.load(f)
            
            # Check if model isn't too old (e.g., 7 days)
            if time.time() - model_data['timestamp'] < 604800:  # 7 days
                print(f" Loaded existing {asset_type} model")
                return model_data['model'], model_data['feature_columns']
            else:
                print(f" {asset_type} model too old, retraining...")
        else:
            print(f"No existing {asset_type} model found")
    except Exception as e:
        print(f" Error loading {asset_type} model: {e}")
    
    return None, []
def train_model_from_data(asset_type, sentiment_df):
    """
    Train River LogisticRegression on full historical data and update model with live data.
    Returns (model, feature_columns) or (None, []) on failure.
    """
    try:
        cfg = {
            'crypto': {'file': CSV_FILES['crypto'], 'time_col': 'event_time', 'volume_col': 'volume_base', 'symbol_col': 'symbol', 'price_col': 'close'},
            'stocks': {'file': CSV_FILES['stocks'], 'time_col': 'timestamp', 'volume_col': 'volume', 'symbol_col': 'ticker', 'price_col': 'close'},
            'forex': {'file': CSV_FILES['forex'], 'time_col': 'timestamp', 'volume_col': None, 'symbol_col': 'pair', 'price_col': 'rate'}
        }
        
        if asset_type not in cfg:
            print(f" No configuration for {asset_type}")
            return None, []
        
        cfg = cfg[asset_type]
        df = load_data(asset_type, full_history=True)
        
        if df.empty:
            print(f" No data available for {asset_type}")
            return None, []
        
        df = apply_ta(df, asset_type, cfg['volume_col'])
        
        # Check if we have enough data after TA
        if df.empty:
            print(f" No data after TA for {asset_type}")
            return None, []
        
        df['date'] = pd.to_datetime(df[cfg['time_col']]).dt.date
        
        if not sentiment_df.empty:
            sentiment_df['date'] = pd.to_datetime(sentiment_df['publishedAt']).dt.date
            daily_sent = sentiment_df.groupby('date')['sentiment_score'].mean().reset_index()
            df = pd.merge(df, daily_sent, on='date', how='left')
            df['sentiment_score'] = df['sentiment_score'].fillna(0)
        else:
            df['sentiment_score'] = 0
        
        # Create target variable
        df['target'] = (df[cfg['price_col']].shift(-1) > df[cfg['price_col']]).astype(int)
        df = df.dropna(subset=['target'])
        
        if df.empty:
            print(f" No valid targets for {asset_type}")
            return None, []
        
        excluded = [
            cfg['time_col'], cfg['symbol_col'], 'open', 'high', 'low', cfg['price_col'], 
            'volume', 'volume_base', 'volume_quote', 'date', 'target', 'pip_value', 
            'name', 'base', 'quote'
        ]
        
        expected_ta_columns = [
            'RSI', 'MACD', 'MACD_signal', 'MACD_histogram', 'SMA50', 'EMA20', 
            'ADX', 'DMP', 'DMN', 'ATR', 'OBV', 'CMF', 'sentiment_score'
        ]
        
        feature_columns = []
        for col in expected_ta_columns:
            if col in df.columns:
                feature_columns.append(col)
        
        if not feature_columns:
            print(f" No feature columns available for {asset_type}")
            return None, []
        
        df[feature_columns] = df[feature_columns].apply(pd.to_numeric, errors='coerce').fillna(0)
        
        model = preprocessing.StandardScaler() | linear_model.LogisticRegression()
        
        # Continuous learning from live data
        training_samples = 0
        for _, row in df.iterrows():
            try:
                features = {}
                for col in feature_columns:
                    if col in row and pd.notna(row[col]):
                        features[col] = float(row[col])
                    else:
                        features[col] = 0.0
                
                if features:  # Only learn if we have valid features
                    model.learn_one(features, row['target'])
                    training_samples += 1
            except Exception as e:
                continue  # Skip problematic rows
        
        if training_samples == 0:
            print(f" No successful training samples for {asset_type}")
            return None, []
        if model and feature_columns:
            save_model(model, feature_columns, asset_type)
        print(f" Initial training completed for {asset_type}: {training_samples} samples, {len(feature_columns)} features")            
        return model, feature_columns
        
    except Exception as e:
        print(f" Error training model for {asset_type}: {e}")
        return None, []

def get_latest_features(asset_type, sentiment_df, symbol=None):
    """
    Get latest row with TA and sentiment for prediction - FIXED to use specific symbol.
    """
    cfg = {
        'crypto': {'time_col': 'event_time', 'volume_col': 'volume_base', 'symbol_col': 'symbol', 'price_col': 'close'},
        'stocks': {'time_col': 'timestamp', 'volume_col': 'volume', 'symbol_col': 'ticker', 'price_col': 'close'},
        'forex': {'time_col': 'timestamp', 'volume_col': None, 'symbol_col': 'pair', 'price_col': 'rate'}
    }
    
    if asset_type not in cfg:
        return {}, []
        
    cfg = cfg[asset_type]
    df = load_data(asset_type, 24)  
    
    if df.empty:
        return {}, []
    
    # FIX: Filter by specific symbol if provided, otherwise use latest
    if asset_type in ['crypto', 'stocks']:
        if symbol and symbol in df[cfg['symbol_col']].values:
            df = df[df[cfg['symbol_col']] == symbol]
        else:
            # Fallback to latest symbol if specific symbol not found
            latest_symbol = df[cfg['symbol_col']].iloc[-1]
            df = df[df[cfg['symbol_col']] == latest_symbol]
    elif asset_type == 'forex' and symbol:
        # Filter forex by specific pair if provided
        if symbol in df[cfg['symbol_col']].values:
            df = df[df[cfg['symbol_col']] == symbol]
    
    
    df = apply_ta(df, asset_type, cfg['volume_col'])
    
    
    try:
        df['date'] = df[cfg['time_col']].dt.date
        
        if not sentiment_df.empty:
            
            if 'publishedAt' in sentiment_df.columns:
                sentiment_df = sentiment_df.copy()
                sentiment_df['publishedAt'] = pd.to_datetime(sentiment_df['publishedAt'], errors='coerce', utc=True)
                sentiment_df['date'] = sentiment_df['publishedAt'].dt.date
                
                daily_sent = sentiment_df.groupby('date')['sentiment_score'].mean().reset_index()
                df = pd.merge(df, daily_sent, on='date', how='left')
                df['sentiment_score'] = df['sentiment_score'].fillna(0)
            else:
                df['sentiment_score'] = 0
        else:
            df['sentiment_score'] = 0
            
    except Exception as e:
        print(f" Error merging sentiment for {asset_type}: {e}")
        df['sentiment_score'] = 0
    
    
    if len(df) == 0:
        return {}, []
        
    latest_row = df.iloc[-1]
    
    
    excluded = [cfg['time_col'], cfg['symbol_col'], 'open', 'high', 'low', cfg['price_col'], 
                'volume', 'volume_base', 'volume_quote', 'date', 'target', 'pip_value', 
                'name', 'base', 'quote']
    
    valid_features = [col for col in latest_row.index if col not in excluded and pd.notna(latest_row[col])]
    
    features = {col: latest_row[col] for col in valid_features}
    
    return features, feature_columns
def get_pair_info(pair_symbol):
    """Get pip value for a given forex pair."""
    return major_forex_pairs.get(pair_symbol, {"pip_value": PIP_VALUE_DEFAULT, "name": "Unknown Pair"})
def enhanced_main_loop_with_scout():
    """
    Enhanced main trading loop with the Scout System.
    This is the primary loop for continuous, automated trading.
    """
    global running
    
    _logger.info("Enhanced main loop with Scout System started.")
    
    while running:
        try:
            # Get latest prices
            prices = get_latest_prices()
            
            # Check for trade exits
            check_trade_exits_with_tracking(prices)
            
            # Monitor scout trades
            scout_manager.monitor_scout_trades(prices)
            
            # Generate signals and execute trades
            sentiment_df = load_data('sentiment', 24)
            
            for asset_type in ['crypto', 'stocks', 'forex']:
                if not TRADING_SETTINGS.get(f'trade{asset_type.capitalize()}', True):
                    continue

                model, feature_columns = load_model(asset_type)
                if not model:
                    continue
                    
                # In a real backtest, you would iterate over each symbol and each timestamp.
                # For this example, we'll just check the latest data in the provided price slice.
                if asset_type in prices:
                    for price_data in prices[asset_type]:
                        symbol = price_data.get('symbol') or price_data.get('ticker') or price_data.get('pair')
                        
                        features, _ = get_latest_features(asset_type, sentiment_df, symbol)
                        if not features:
                            continue

                        # Make prediction
                        prediction = model.predict_one(features)
                        confidence = model.predict_proba_one(features).get(1, 0.0)

                        if confidence > 0.65: # Example threshold
                            signal = "BUY" if prediction == 1 else "SELL"
                            entry_price = price_data['price'] if asset_type != 'forex' else price_data['rate']
                            
                            # ATR for SL/TP
                            df = load_data(asset_type, 24)
                            df = apply_ta(df, asset_type)
                            atr = df['ATR'].iloc[-1] if 'ATR' in df.columns and not df.empty else 0.01
                            
                            if atr > 0:
                                sl_pips = (atr * ATR_MULTIPLIER_SL) / (0.0001 if asset_type == 'forex' else 1)
                                tp_pips = sl_pips * REWARD_RISK_RATIO
                                
                                # Execute scout trade
                                scout_manager.execute_scout_trade(asset_type, symbol, signal, entry_price, tp_pips, sl_pips, 1, atr)

            time.sleep(10) # Pause for 10 seconds
            
        except Exception as e:
            _logger.exception("Error in main loop: %s", e)
            time.sleep(30) # Longer pause on error
def get_trade_history_summary():
    """Get dynamic summary for dashboard: total, win rate, open count, last 3 open, last 5 closed."""
    open_trades = load_open_trades()
    history = load_trade_history()
    balance, total_trades, wins, total_pnl = load_account_state()
    
    win_rate = (wins / total_trades * 100.0) if total_trades and total_trades > 0 else 0.0
    summary = {
        'balance': round(balance, 2),
        'total_trades': total_trades,
        'wins': wins,
        'win_rate': round(win_rate, 1),
        'open_count': len(open_trades),
        'total_pnl': round(total_pnl, 2),
        'last_open': open_trades[-3:] if len(open_trades) >= 3 else open_trades,
        'recent_closed': history[-5:] if len(history) >= 5 else history
    }
    return summary