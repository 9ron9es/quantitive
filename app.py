from flask import Flask, render_template, jsonify, request, session, redirect, url_for
import json
import os
import time
from datetime import datetime
import threading
import traceback
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import hashlib
from logging_config import setup_logging
from flask_compress import Compress

# Import unified signal generator
try:
    from unified_signal_generator import UnifiedSignalGenerator
    unified_generator = UnifiedSignalGenerator()
    unified_generator.load_scout_trades()
    UNIFIED_SIGNALS_AVAILABLE = True
except Exception as e:
    print(f"Warning: Unified signal generator not available: {e}")
    unified_generator = None
    UNIFIED_SIGNALS_AVAILABLE = False

# Initialize logging
logger = setup_logging()

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Performance optimizations
Compress(app)

BASE_DIR = Path(__file__).parent
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 31536000  # 1 year for static files

# Add performance headers
@app.after_request
def add_performance_headers(response):
    # Add caching headers for static assets
    if request.endpoint and request.endpoint.startswith('static'):
        response.cache_control.max_age = 31536000  # 1 year
        response.cache_control.public = True
        response.headers['Vary'] = 'Accept-Encoding'
    
    # Add compression hint
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    
    return response



trading_active = False
trading_thread = None
main_scout_available = False

# Thread management for proper cleanup
active_threads = {}  # Track all active threads
thread_lock = threading.Lock()  # Thread-safe operations

data_streams = {
    'binance': {'running': False, 'thread': None},
    'forex': {'running': False, 'thread': None}, 
    'stocks': {'running': False, 'thread': None},
    'sentiment': {'running': False, 'thread': None}
}

# Import database instead of CSV files
try:
    from database import Database, AssetType
    db_manager = Database()
    DATABASE_AVAILABLE = True
except ImportError:
    print("Warning: Database not available, falling back to CSV")
    DATABASE_AVAILABLE = False
    db_manager = None

ASSET_TIME_COLS = {
    'crypto': 'event_time',
    'forex': 'timestamp',
    'stocks': 'timestamp'
}

ASSET_PRICE_COLS = {
    'crypto': 'close',
    'forex': 'rate',
    'stocks': 'close'
}

ASSET_SYMBOL_COLS = {
    'crypto': 'symbol',
    'forex': 'pair',
    'stocks': 'ticker'
}
def handle_nan(obj):
    """Enhanced JSON serializer that handles various data types including circular references"""
    try:
        if obj is None:
            return None
        elif isinstance(obj, float) and np.isnan(obj):
            return None
        elif isinstance(obj, (np.integer, np.int64)):
            return int(obj)
        elif isinstance(obj, (np.floating, np.float64)):
            return float(obj)
        elif isinstance(obj, (np.bool_)):
            return bool(obj)
        elif isinstance(obj, (pd.Timestamp, datetime)):
            return obj.isoformat()
        elif isinstance(obj, pd.DataFrame):
            return obj.to_dict('records')
        elif isinstance(obj, pd.Series):
            return obj.tolist()
        elif hasattr(obj, '__dict__'):
            # Handle objects by converting to dict, but avoid circular references
            try:
                obj_dict = obj.__dict__.copy()
                # Remove potentially circular references
                if '_data_lock' in obj_dict:
                    obj_dict['_data_lock'] = '<lock>'
                if 'cached_data' in obj_dict:
                    obj_dict['cached_data'] = '<cached>'
                return obj_dict
            except Exception:
                return f'<{type(obj).__name__} object>'
        elif isinstance(obj, (list, tuple)):
            return [handle_nan(item) for item in obj]
        elif isinstance(obj, dict):
            cleaned_dict = {}
            for key, value in obj.items():
                try:
                    cleaned_dict[key] = handle_nan(value)
                except Exception:
                    cleaned_dict[key] = f'<{type(value).__name__} object>'
            return cleaned_dict
        else:
            # Handle other types that might not be JSON serializable
            if hasattr(obj, '__str__'):
                return str(obj)
            return f'<{type(obj).__name__} object>'
    except Exception as e:
        return f'<serialization_error: {type(obj).__name__}>'

def safe_start_thread(name, target_func, *args, **kwargs):
    """Safely start and track a thread with proper cleanup"""
    def wrapped_target():
        try:
            target_func(*args, **kwargs)
        except Exception as e:
            print(f"Thread {name} error: {e}")
        finally:
            # Clean up thread reference when done
            with thread_lock:
                if name in active_threads:
                    del active_threads[name]
    
    with thread_lock:
        if name in active_threads and active_threads[name].is_alive():
            print(f"Thread {name} already running")
            return None
        
        thread = threading.Thread(target=wrapped_target, daemon=True, name=name)
        active_threads[name] = thread
        thread.start()
        return thread

def safe_stop_thread(name):
    """Safely stop and clean up a thread"""
    with thread_lock:
        if name in active_threads:
            thread = active_threads[name]
            # Note: We can't force stop threads, but we can clean up references
            if not thread.is_alive():
                del active_threads[name]
                return True
        return False

def cleanup_all_threads():
    """Clean up all dead threads"""
    with thread_lock:
        dead_threads = [name for name, thread in active_threads.items() 
                       if not thread.is_alive()]
        for name in dead_threads:
            del active_threads[name]
    return len(dead_threads)
def check_main_scout_available():
    """Check if main_scout.py is available and update global state"""
    global main_scout_available
    try:
        if 'main_scout' in sys.modules:
            del sys.modules['main_scout']
        
        from main_scout import enhanced_main_loop_with_scout
        
        if callable(enhanced_main_loop_with_scout):
            main_scout_available = True
            return True
        else:
            main_scout_available = False
            return False
            
    except Exception as e:
        print(f"Warning: main_scout not available - {e}")
        main_scout_available = False
        return False
def run_binance_continuous():
    try:
        
        sys.path.append(str(BASE_DIR))
        import Binance
        Binance.start_binance_stream()
    except Exception as e:
        print(f"Binance thread error: {e}")

def run_forex_continuous():
    try:
        sys.path.append(str(BASE_DIR))
        import forex_data
        forex_data.run_forex_stream()
    except Exception as e:
        print(f"Forex thread error: {e}")

def run_stocks_continuous():
    try:
        sys.path.append(str(BASE_DIR))
        import yahoo_finance
        yahoo_finance.run_stocks_stream()
    except Exception as e:
        print(f"Stocks thread error: {e}")

def run_sentiment_continuous():
    try:
        sys.path.append(str(BASE_DIR))
        import sentiment_analysis
        sentiment_analysis.run_sentiment_stream()
    except Exception as e:
        print(f"Sentiment thread error: {e}")

import atexit

class ScoutHistoryTracker:
    def __init__(self):
        self.history_file = BASE_DIR / 'scout_history.json'
        self.load_history()
        atexit.register(self.save_history)
    
    def load_history(self):
        if self.history_file.exists():
            with open(self.history_file, 'r') as f:
                self.history = json.load(f)
        else:
            self.history = []
    
    def save_history(self):
        with open(self.history_file, 'w') as f:
            json.dump(self.history, f, indent=2)
    
    def add_scout_result(self, scout_data):
        """Add a scout result to history"""
        scout_data['recorded_at'] = datetime.now().isoformat()
        self.history.append(scout_data)
        
        # Keep only last 100 records to avoid file getting too big
        if len(self.history) > 100:
            self.history = self.history[-100:]
        
        self.save_history()

# Global instance
scout_tracker = ScoutHistoryTracker()


class TradingDashboard:
    def __init__(self):
        self.last_update = None
        self.cache_duration = 60  # Increased cache to 60 seconds for better performance
        self.cached_data = None
        self._data_lock = threading.Lock()  # Thread-safe data access

    def read_csv_data(self, file_path, sort_column, limit):
        """Optimized CSV data reading with chunking and better caching"""
        try:
            if not file_path.exists():
                return []
                
            # Use chunking for large files and only read needed columns
            if file_path.stat().st_size > 10_000_000:  # 10MB threshold
                # For large files, read only last N rows efficiently
                df = pd.read_csv(file_path, engine='c', nrows=limit*2)
            else:
                df = pd.read_csv(file_path, engine='c')
            
            if df.empty:
                return []
            
            # Optimize data types to reduce memory usage
            for col in df.select_dtypes(include=['float64']).columns:
                df[col] = pd.to_numeric(df[col], downcast='float')
            for col in df.select_dtypes(include=['int64']).columns:
                df[col] = pd.to_numeric(df[col], downcast='integer')
            
            # Sort and limit efficiently
            if sort_column in df.columns:
                if sort_column in ['event_time', 'timestamp']:
                    df[sort_column] = pd.to_datetime(df[sort_column], errors='coerce')
                    df = df.dropna(subset=[sort_column]).sort_values(sort_column).tail(limit)
                else:
                    df = df.sort_values(sort_column).tail(limit)
            else:
                df = df.tail(limit)
            
            # Convert to records more efficiently
            return df.where(pd.notnull(df), None).to_dict('records')
            
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            return []

    def load_recent_dataframe(self, asset_type, limit=500):
        """Load recent data from database for an asset type"""
        if not DATABASE_AVAILABLE:
            print("Database not available, returning empty DataFrame")
            return pd.DataFrame()
        
        try:
            from datetime import datetime, timedelta
            
            # Get recent data from database
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=24)  # Last 24 hours
            
            # Get symbols for this asset type
            symbols = self._get_symbols_for_asset_type(asset_type)
            all_data = []
            
            for symbol in symbols[:5]:  # Limit to 5 symbols to avoid too much data
                try:
                    market_data = db_manager.get_market_data(
                        asset_type=asset_type, 
                        symbol=symbol, 
                        start_time=start_time, 
                        end_time=end_time
                    )
                    
                    if market_data:
                        df_symbol = pd.DataFrame(market_data)
                        all_data.append(df_symbol)
                        
                except Exception as e:
                    print(f"Error loading data for {symbol}: {e}")
                    continue
            
            if not all_data:
                print(f"No data found for {asset_type}")
                return pd.DataFrame()
            
            # Combine all data
            df = pd.concat(all_data, ignore_index=True)
            
            # Sort by timestamp and limit
            if 'timestamp' in df.columns:
                df = df.sort_values('timestamp').tail(limit)
            
            # Ensure required OHLC columns exist
            if 'close' not in df.columns and 'price' in df.columns:
                df['close'] = df['price']
            
            # Create missing OHLC columns if needed
            if 'close' in df.columns:
                for col in ['open', 'high', 'low']:
                    if col not in df.columns:
                        df[col] = df['close']
            
            print(f"Loaded {len(df)} rows from database for {asset_type}")
            print(f"Columns: {list(df.columns)}")
            
            return df
            
        except Exception as e:
            print(f"Error loading {asset_type} data from database: {e}")
            return pd.DataFrame()
    
    def _get_symbols_for_asset_type(self, asset_type):
        """Get sample symbols for an asset type"""
        if asset_type == 'crypto':
            return ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'DOGEUSDT']
        elif asset_type == 'forex':
            return ['EUR/USD', 'GBP/USD', 'USD/JPY', 'USD/CHF', 'AUD/USD']
        elif asset_type == 'stocks':
            return ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
        else:
            return []

    def build_tjr_snapshot(self):
        snapshot = {}
        # Use asset types from database instead of CSV file map
        asset_types = ['crypto', 'forex', 'stocks']
        
        for asset_type in asset_types:
            df = self.load_recent_dataframe(asset_type)
            if df.empty:
                print(f"No data available for {asset_type}")
                continue
            
            # Use 'close' consistently since we normalize it in load_recent_dataframe
            price_col = 'close'
            symbol_col = ASSET_SYMBOL_COLS.get(asset_type)
            current_price = df[price_col].iloc[-1] if price_col in df.columns and not df.empty else None
            symbol = df[symbol_col].iloc[-1] if symbol_col and symbol_col in df.columns and not df.empty else asset_type.upper()
            
            print(f"Building TJR context for {asset_type}: price={current_price}, symbol={symbol}")
            
            from tjr_liquidity import build_tjr_context
            context = build_tjr_context(df, current_price=current_price, asset_type=asset_type, symbol=symbol)
            snapshot[asset_type] = context
        return snapshot

    def _load_trades_file(self, file_path):
        """Helper method to load trades files with error handling"""
        if not file_path.exists():
            return []
        try:
            with open(file_path, 'r') as f:
                trades = json.load(f)
                # Ensure each trade has a status
                for trade in trades:
                    if 'status' not in trade:
                        trade['status'] = 'open' if 'exit_time' not in trade else 'closed'
                return trades
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            return []

    def _load_scout_trades(self, file_path):
        """Helper method to load scout trades with error handling"""
        if not file_path.exists():
            return []
        try:
            with open(file_path, 'r') as f:
                all_scouts = json.load(f)
                return [
                    scout for scout in all_scouts.values() 
                    if scout.get('status') == 'monitoring'
                ]
        except Exception as e:
            print(f"Error reading scout trades: {e}")
            return []

    def _load_confirmed_signals(self, file_path):
        """Helper method to load confirmed signals with error handling"""
        if not file_path.exists():
            return {}
        try:
            with open(file_path, 'r') as f:
                all_scouts = json.load(f)
                signals = {}
                for scout_id, scout in all_scouts.items():
                    if scout.get('reason') == 'successful':
                        signal_key = f"{scout.get('asset_type')}_{scout.get('symbol')}_{scout.get('signal')}"
                        signals[signal_key] = {
                            'profit_ratio': float(scout.get('profit_ratio', 0)),
                            'timestamp': scout.get('exit_time', '')
                        }
                return signals
        except Exception as e:
            print(f"Error processing confirmed signals: {e}")
            return {}

    def get_dashboard_data(self):
        """ENHANCED - Read ALL the same data sources as main_scout.py with caching"""
        try:
            current_time = datetime.now()
            
            # Check if we can use cached data (atomic check)
            with self._data_lock:
                cache_age = (current_time - self.last_update).total_seconds() if self.last_update else float('inf')
                
                if (self.cached_data and self.last_update and 
                    cache_age < self.cache_duration):
                    # Update timestamp for cache hit to maintain freshness
                    cached_copy = self.cached_data.copy()
                    cached_copy['timestamp'] = current_time.isoformat()
                    return cached_copy
            
            # Load account data
            balance = 10000.0
            total_trades = 0
            wins = 0
            total_pnl = 0.0
            account_file = BASE_DIR / 'account_state.json'
            if account_file.exists():
                try:
                    with open(account_file, 'r') as f:
                        account_data = json.load(f)
                        balance = float(account_data.get('balance', 10000.0))
                        total_trades = int(account_data.get('total_trades', 0))
                        wins = int(account_data.get('wins', 0))
                        total_pnl = float(account_data.get('total_pnl', 0.0))
                except Exception as e:
                    pass

            win_rate = (wins / total_trades * 100) if total_trades > 0 else 0

            # Load trades data with error handling
            open_trades = self._load_trades_file(BASE_DIR / 'trades.json')
            recent_history = self._load_trades_file(BASE_DIR / 'trade_history.json') 
            recent_history = recent_history[-5:] if len(recent_history) > 5 else recent_history
            
            active_scouts = self._load_scout_trades(BASE_DIR / 'scout_trades.json')
            confirmed_signals = self._load_confirmed_signals(BASE_DIR / 'scout_trades.json')

            # Load market data
            crypto_data = self.read_csv_data(BASE_DIR / 'crypto.csv', 'event_time', 8)
            forex_data = self.read_csv_data(BASE_DIR / 'forex.csv', 'timestamp', 5)
            stocks_data = self.read_csv_data(BASE_DIR / 'stocks.csv', 'timestamp', 10)
            sentiment_summary = self.get_sentiment_summary()

            # Build response with proper type conversion
            data = {
                'system_info': {
                    'main_scout_available': bool(main_scout_available),
                    'trading_mode': 'LIVE' if main_scout_available else 'DEMO',
                    'version': '2.0'
                },
                'account': {
                    'balance': float(balance),
                    'total_trades': int(total_trades),
                    'wins': int(wins),
                    'win_rate': float(round(win_rate, 1)),
                    'open_count': len(open_trades),
                    'total_pnl': float(total_pnl)
                },
                'prices': {
                    'crypto': crypto_data,
                    'forex': forex_data,
                    'stocks': stocks_data
                },
                'sentiment': sentiment_summary,
                'open_trades': open_trades,
                'recent_history': recent_history,
                'confirmed_signals': confirmed_signals,
                'active_scouts': active_scouts,
                'unified_signals': {
                    'enabled': UNIFIED_SIGNALS_AVAILABLE,
                    'active_scouts_count': len(unified_generator.scout_trades) if unified_generator else 0,
                    'confirmed_count': len(unified_generator.confirmed_signals) if unified_generator else 0
                },
                'risk_metrics': {
                    'daily_pnl': 0.0,
                    'daily_trade_count': 0,
                    'consecutive_losses': 0,
                    'max_daily_loss': 200.0,
                    'max_daily_trades': 10,
                    'max_consecutive_losses': 3
                },
                'circuit_status': {
                    'trading_enabled': bool(trading_active),
                    'emergency_stop': False
                },
                'stream_status': {
                    'binance': {'running': False, 'name': 'Binance'},
                    'forex': {'running': False, 'name': 'Forex'},
                    'stocks': {'running': False, 'name': 'Stocks'},
                    'sentiment': {'running': False, 'name': 'Sentiment'}
                },
                'tjr': self.clean_for_json(self.build_tjr_snapshot()),
                'success': True,
                'timestamp': current_time.isoformat()
            }

            # Cache the results (atomic update)
            with self._data_lock:
                self.cached_data = data
                self.last_update = current_time
            
            return data
            
        except Exception as e:
            error_msg = f"Error in enhanced dashboard data: {e}"
            print(error_msg)
            print(traceback.format_exc())
            return {
                'success': False,
                'error': error_msg,
                'timestamp': datetime.now().isoformat()
            }
    
    def get_sentiment_summary(self):
        """Get sentiment summary from sentiment.csv"""
        try:
            sentiment_file = BASE_DIR / 'sentiment.csv'
            if not sentiment_file.exists():
                return {
                    'overall_sentiment': 'neutral',
                    'positive': 0,
                    'negative': 0,
                    'neutral': 0,
                    'total': 0,
                    'last_updated': datetime.now().isoformat()
                }

            df = pd.read_csv(sentiment_file)
            if df.empty:
                return {
                    'overall_sentiment': 'neutral',
                    'positive': 0,
                    'negative': 0,
                    'neutral': 0,
                    'total': 0,
                    'last_updated': datetime.now().isoformat()
                }

            # Ensure we have the required columns
            if 'sentiment_score' not in df.columns:
                return {
                    'overall_sentiment': 'neutral',
                    'positive': 0,
                    'negative': 0,
                    'neutral': 0,
                    'total': 0,
                    'last_updated': datetime.now().isoformat()
                }

            # Calculate sentiment counts
            total = len(df)
            positive = len(df[df['sentiment_score'] > 0.1])
            negative = len(df[df['sentiment_score'] < -0.1])
            neutral = total - positive - negative

            # Determine overall sentiment
            if positive > negative and positive > neutral:
                overall = 'positive'
            elif negative > positive and negative > neutral:
                overall = 'negative'
            else:
                overall = 'neutral'

            return {
                'overall_sentiment': overall,
                'positive': positive,
                'negative': negative,
                'neutral': neutral,
                'total': total,
                'last_updated': datetime.now().isoformat()
            }

        except Exception as e:
            print(f"Error in get_sentiment_summary: {e}")
            return {
                'overall_sentiment': 'neutral',
                'positive': 0,
                'negative': 0,
                'neutral': 0,
                'total': 0,
                'last_updated': datetime.now().isoformat(),
                'error': str(e)
            }
    def clean_for_json(self, obj):
        """Recursively clean object for JSON serialization"""
        if isinstance(obj, dict):
            return {k: self.clean_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self.clean_for_json(item) for item in obj]
        elif isinstance(obj, (np.integer, np.int64)):
            return int(obj)
        elif isinstance(obj, (np.floating, np.float64)):
            return float(obj)
        elif isinstance(obj, (np.bool_)):
            return bool(obj)
        elif isinstance(obj, (pd.Timestamp, datetime)):
            return obj.isoformat()
        elif pd.isna(obj):
            return None
        else:
            return obj


dashboard = TradingDashboard()
@app.route('/api/refresh-main-scout-status', methods=['POST'])
def api_refresh_main_scout_status():
    """Force refresh main_scout status"""
    global main_scout_available
    main_scout_available = check_main_scout_available()
    
    return jsonify({
        'status': 'success',
        'main_scout_available': main_scout_available,
        'message': 'LIVE MODE' if main_scout_available else 'DEMO MODE'
    })

# Session check decorator
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    """Main landing page - commercial"""
    return render_template('commercial_index.html')

@app.route('/dashboard')
@login_required
def dashboard_page():
    """Dashboard page - requires login"""
    try:
        initial_payload = dashboard.get_dashboard_data()
        
        # Use the enhanced handle_nan function
        initial_json = json.dumps(initial_payload, default=handle_nan, indent=2)
        
    except Exception as e:
        print(f"Error in dashboard_page: {e}")
        
        # Fallback: create minimal payload
        initial_payload = {
            'success': False,
            'error': str(e),
            'system_info': {'main_scout_available': False, 'trading_mode': 'DEMO'},
            'account': {'balance': 10000.0, 'total_trades': 0, 'wins': 0, 'win_rate': 0},
            'prices': {'crypto': [], 'forex': [], 'stocks': []},
            'open_trades': [],
            'recent_history': []
        }
        initial_json = json.dumps(initial_payload, default=handle_nan)
    
    # Ensure we always return a valid JSON string
    if not initial_json or initial_json.strip() == '':
        initial_json = json.dumps({
            'success': False, 
            'error': 'Failed to load dashboard data',
            'system_info': {'main_scout_available': False, 'trading_mode': 'DEMO'},
            'account': {'balance': 10000.0, 'total_trades': 0, 'wins': 0, 'win_rate': 0},
            'prices': {'crypto': [], 'forex': [], 'stocks': []},
            'open_trades': [],
            'recent_history': []
        })
    
    return render_template('dashboard.html', initial_data=initial_json)
@app.route('/trades')
def trades_page():
    return render_template('trades.html')

@app.route('/data-streams')
def data_streams_page():
    return render_template('data_streams.html')

@app.route('/scout')
def scout_page():
    return render_template('scout.html')

@app.route('/risk')
def risk_page():
    return render_template('risk.html')

@app.route('/settings')
def settings_page():
    return render_template('settings.html')

@app.route('/tjr')
def tjr_page():
    """TJR Liquidity Analysis page"""
    return render_template('tjr.html')


@app.route('/api/dashboard-data')
def api_dashboard_data():
    try:
        data = dashboard.get_dashboard_data() 
        return jsonify(data)
            
    except Exception as e:
        print(f"API Error: {e}")
        print(f"Traceback: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': f"API Error: {str(e)}",
            'timestamp': datetime.now().isoformat()
        })


@app.route('/api/live-trading-data')
def api_live_trading_data():
    """Get real trading data that matches main_scout.py"""
    try:
        
        data = {}
        
        
        account_file = BASE_DIR / 'account_state.json'
        if account_file.exists():
            with open(account_file, 'r') as f:
                data['account'] = json.load(f)
        
        
        trades_file = BASE_DIR / 'trades.json'
        if trades_file.exists():
            with open(trades_file, 'r') as f:
                data['open_trades'] = json.load(f)
        
        
        history_file = BASE_DIR / 'trade_history.json'
        if history_file.exists():
            with open(history_file, 'r') as f:
                data['trade_history'] = json.load(f)
        
        
        scout_file = BASE_DIR / 'scout_trades.json'
        if scout_file.exists():
            with open(scout_file, 'r') as f:
                data['scout_trades'] = json.load(f)
        
        return jsonify({
            'success': True,
            'data': data,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })
@app.route('/api/debug/dashboard-raw')
def api_debug_dashboard_raw():
    """Debug endpoint to see raw dashboard data"""
    try:
        data = dashboard.get_dashboard_data()
        print(f"Type: {type(data)}")
        print(f"Content: {data}")
        
        
        json_str = json.dumps(data, default=handle_nan)
        print(f"JSON serialization successful: {len(json_str)} chars")
        
        return jsonify({
            'raw_data': data,
            'data_type': str(type(data)),
            'serialization_test': 'passed',
            'json_length': len(json_str)
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        })
@app.route('/api/trading-status')
def api_trading_status():
    status = {
        'active': trading_active,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'success': True
    }
    return jsonify(status)

@app.route('/api/scout-status')
def api_scout_status():
    status_file = BASE_DIR / 'scout_status.json'
    if status_file.exists():
        with open(status_file, 'r') as f:
            try:
                status_data = json.load(f)
                return jsonify(status_data)
            except json.JSONDecodeError:
                return jsonify({'status': 'error', 'message': 'Invalid status file format'})
    return jsonify({'status': 'stopped'})

@app.route('/api/start-trading', methods=['POST'])
def api_start_trading():
    global trading_active, trading_thread, main_scout_available
    
    if trading_active:
        return jsonify({'status': 'error', 'message': 'Trading already active'})

    status_file = BASE_DIR / 'scout_status.json'
    with open(status_file, 'w') as f:
        json.dump({'status': 'initializing'}, f)
    
    try:
        
        try:
            from main_scout import enhanced_main_loop_with_scout
            
            # Use safe thread management
            trading_thread = safe_start_thread('trading', enhanced_main_loop_with_scout)
            if trading_thread:
                trading_active = True
                main_scout_available = True  
                
                return jsonify({
                    'status': 'success', 
                    'message': 'Trading system started with unified signals',
                    'mode': 'LIVE'
                })
            else:
                return jsonify({
                    'status': 'error', 
                    'message': 'Trading thread failed to start - already running'
                })
                
        except Exception as e:
            print(f"Error starting trading: {e}")
            trading_active = True
            main_scout_available = False  
            return jsonify({
                'status': 'success', 
                'message': f'Trading enabled (demo mode - error: {str(e)})',
                'mode': 'DEMO'
            })
            
    except Exception as e:
        print(f"Error starting trading: {e}")
        return jsonify({'status': 'error', 'message': str(e)})
    



@app.route('/api/stop-trading', methods=['POST'])
def api_stop_trading():
    global trading_active
    trading_active = False
    return jsonify({'status': 'success', 'message': 'Trading system stopping'})

@app.route('/api/emergency-stop', methods=['POST'])
def api_emergency_stop():
    global trading_active
    trading_active = False
    return jsonify({'status': 'success', 'message': 'Emergency stop activated'})


@app.route('/api/stream-status')
def api_stream_status():
    status = {}
    for stream_name, stream_data in data_streams.items():
        status[stream_name] = {
            'running': stream_data['running'],
            'name': stream_name.capitalize()
        }
    return jsonify(status)

@app.route('/api/start-stream/<stream_name>', methods=['POST'])
def api_start_stream(stream_name):
    try:
        if stream_name not in data_streams:
            return jsonify({'status': 'error', 'message': 'Invalid stream'})
        
        # Check if already running with thread-safe check
        with thread_lock:
            if data_streams[stream_name]['running']:
                return jsonify({'status': 'error', 'message': f'{stream_name} already running'})
        
        # Set running flag before starting thread
        data_streams[stream_name]['running'] = True
        
        if stream_name == 'binance':
            thread = safe_start_thread(f'stream_{stream_name}', run_binance_continuous)
            if thread:
                data_streams[stream_name]['thread'] = thread
                message = "Binance stream STARTED - Continuous crypto data flowing!"
            else:
                data_streams[stream_name]['running'] = False
                return jsonify({'status': 'error', 'message': 'Binance stream failed to start'})
            
        elif stream_name == 'forex':
            thread = safe_start_thread(f'stream_{stream_name}', run_forex_continuous)
            if thread:
                data_streams[stream_name]['thread'] = thread
                message = "Forex stream STARTED - Updating every 60 seconds!"
            else:
                data_streams[stream_name]['running'] = False
                return jsonify({'status': 'error', 'message': 'Forex stream failed to start'})
            
        elif stream_name == 'stocks':
            thread = safe_start_thread(f'stream_{stream_name}', run_stocks_continuous)
            if thread:
                data_streams[stream_name]['thread'] = thread
                message = "Stocks stream STARTED - Updating every 30 seconds!"
            else:
                data_streams[stream_name]['running'] = False
                return jsonify({'status': 'error', 'message': 'Stocks stream failed to start'})
            
        elif stream_name == 'sentiment':
            thread = safe_start_thread(f'stream_{stream_name}', run_sentiment_continuous)
            if thread:
                data_streams[stream_name]['thread'] = thread
                message = "Sentiment stream STARTED - Analyzing every 5 minutes!"
            else:
                data_streams[stream_name]['running'] = False
                return jsonify({'status': 'error', 'message': 'Sentiment stream failed to start'})
        
        return jsonify({'status': 'success', 'message': message})
        
    except Exception as e:
        # Ensure running flag is reset on error
        data_streams[stream_name]['running'] = False
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/stop-stream/<stream_name>', methods=['POST'])
def api_stop_stream(stream_name):
    try:
        if stream_name not in data_streams:
            return jsonify({'status': 'error', 'message': 'Invalid stream'})
        
        data_streams[stream_name]['running'] = False
        
        if stream_name == 'binance':
            try:
                import Binance
                Binance.stop_binance_stream()
            except ImportError as e:
                print(f"Failed to import Binance module: {e}")
            except Exception as e:
                print(f"Failed to stop Binance stream: {e}")
        elif stream_name == 'forex':
            try:
                import forex_data
                forex_data.stop_forex_stream()
            except ImportError as e:
                print(f"Failed to import forex_data module: {e}")
            except Exception as e:
                print(f"Failed to stop forex stream: {e}")
        elif stream_name == 'stocks':
            try:
                import yahoo_finance
                yahoo_finance.stop_stocks_stream()
            except ImportError as e:
                print(f"Failed to import yahoo_finance module: {e}")
            except Exception as e:
                print(f"Failed to stop stocks stream: {e}")
        elif stream_name == 'sentiment':
            try:
                import sentiment_analysis
                sentiment_analysis.stop_sentiment_stream()
            except ImportError as e:
                print(f"Failed to import sentiment_analysis module: {e}")
            except Exception as e:
                print(f"Failed to stop sentiment stream: {e}")
        
        return jsonify({'status': 'success', 'message': f'{stream_name} stopped'})
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/stop-all-streams', methods=['POST'])
def api_stop_all_streams():
    try:
        for stream_name in data_streams:
            data_streams[stream_name]['running'] = False
            
            if stream_name == 'binance':
                try:
                    import Binance
                    Binance.stop_binance_stream()
                except ImportError as e:
                    print(f"Failed to import Binance module: {e}")
                except Exception as e:
                    print(f"Failed to stop Binance stream: {e}")
            elif stream_name == 'forex':
                try:
                    import forex_data
                    forex_data.stop_forex_stream()
                except ImportError as e:
                    print(f"Failed to import forex_data module: {e}")
                except Exception as e:
                    print(f"Failed to stop forex stream: {e}")
            elif stream_name == 'stocks':
                try:
                    import yahoo_finance
                    yahoo_finance.stop_stocks_stream()
                except ImportError as e:
                    print(f"Failed to import yahoo_finance module: {e}")
                except Exception as e:
                    print(f"Failed to stop stocks stream: {e}")
            elif stream_name == 'sentiment':
                try:
                    import sentiment_analysis
                    sentiment_analysis.stop_sentiment_stream()
                except ImportError as e:
                    print(f"Failed to import sentiment_analysis module: {e}")
                except Exception as e:
                    print(f"Failed to stop sentiment stream: {e}")
        
        return jsonify({'status': 'success', 'message': 'All streams stopped'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/invalidate-cache', methods=['POST'])
def api_invalidate_cache():
    """Invalidate dashboard cache manually"""
    try:
        with dashboard._data_lock:
            dashboard.cached_data = None
            dashboard.last_update = None
        return jsonify({'status': 'success', 'message': 'Cache invalidated'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})


@app.route('/api/latest-data/<data_type>')
def api_latest_data(data_type):
    try:
        file_map = {
            'crypto': ('crypto.csv', 'event_time'),
            'forex': ('forex.csv', 'timestamp'),
            'stocks': ('stocks.csv', 'timestamp'),
            'sentiment': ('sentiment.csv', 'publishedAt')
        }
        
        if data_type not in file_map:
            return jsonify([])
            
        filename, time_col = file_map[data_type]
        if not os.path.exists(filename):
            return jsonify([])
            
        # Read only what we need
        df = pd.read_csv(filename, engine='c', nrows=20)
        if df.empty or time_col not in df.columns:
            return jsonify([])
            
        # Sort and get latest 5 records
        if time_col in ['event_time', 'timestamp', 'publishedAt']:
            df[time_col] = pd.to_datetime(df[time_col], errors='coerce')
            df = df.dropna(subset=[time_col])
        
        latest = df.sort_values(time_col).tail(5)
        return jsonify(latest.where(pd.notnull(latest), None).to_dict('records'))
        
    except Exception as e:
        print(f"Error reading {data_type}: {e}")
        return jsonify([])


@app.route('/api/debug/files')
def api_debug_files():
    files = ['crypto.csv', 'forex.csv', 'stocks.csv', 'sentiment.csv']
    results = {}
    
    for file in files:
        if os.path.exists(file):
            try:
                df = pd.read_csv(file)
                results[file] = {
                    'exists': True,
                    'rows': len(df),
                    'columns': list(df.columns),
                    'latest': df.tail(1).to_dict('records') if not df.empty else []
                }
            except Exception as e:
                results[file] = {'exists': True, 'error': str(e)}
        else:
            results[file] = {'exists': False}
    
    return jsonify(results)

@app.route('/api/debug/create-test')
def api_debug_create_test():
    try:
        test_crypto = pd.DataFrame([{
            'event_time': datetime.now().isoformat(),
            'symbol': 'BTCUSDT',
            'open': 50000,
            'high': 51000,
            'low': 49000,
            'close': 50500,
            'volume_base': 1000,
            'volume_quote': 50000000
        }])
        test_crypto.to_csv('crypto.csv', index=False)
        
        test_forex = pd.DataFrame([{
            'timestamp': datetime.now().isoformat(),
            'pair': 'EUR/USD',
            'rate': 1.0850
        }])
        test_forex.to_csv('forex.csv', index=False)
        
        return jsonify({'status': 'success', 'message': 'Test data created'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})
@app.route('/api/account-balance')
def api_account_balance():
    """Get current account balance with ABSOLUTE PATH"""
    try:
        account_file = BASE_DIR / 'account_state.json'
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
                balance = account_data.get('balance', 10000.0)
        else:
            balance = 10000.0
            
        return jsonify({'success': True, 'balance': balance})
    except Exception as e:
        print(f"Account balance error: {e}")
        return jsonify({'success': False, 'error': str(e)})
@app.route('/api/update-balance', methods=['POST'])
def api_update_balance():
    """Update account balance with ABSOLUTE PATH"""
    try:
        data = request.json
        new_balance = float(data.get('balance', 10000.0))
        
        
        account_file = BASE_DIR / 'account_state.json'
        account_data = {}
        
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        
        account_data['balance'] = new_balance
        
        with open(account_file, 'w') as f:
            json.dump(account_data, f, indent=2)
            
        return jsonify({'status': 'success', 'message': f'Balance updated to ${new_balance:,.2f}'})
    except Exception as e:
        print(f"Balance update error: {e}")
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/save-settings', methods=['POST'])
def api_save_settings():
    """Save trading settings"""
    try:
        settings_data = request.json
        
        
        with open('trading_settings.json', 'w') as f:
            json.dump(settings_data, f, indent=2)
            
        return jsonify({'status': 'success', 'message': 'Settings saved'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/load-settings')
def api_load_settings():
    """Load trading settings"""
    try:
        settings_file = Path('trading_settings.json')
        if settings_file.exists():
            with open(settings_file, 'r') as f:
                settings_data = json.load(f)
            return jsonify({'success': True, 'settings': settings_data})
        else:
            
            default_settings = {
                'targetProfitPerTrade': 100,
                'dailyProfitTarget': 500,
                'scoutSizeUsd': 10,
                'scoutMinProfit': 5,
                'tradeCrypto': True,
                'tradeStocks': True,
                'tradeForex': True,
                'maxDailyLoss': 2,
                'maxConsecutiveLosses': 3,
                'tradingMode': True,
                'timeframe': '5m',
                'signalConfirmationProfit': 1,
                'scoutMonitoringTime': 30,
                'rewardRiskRatio': 3.0,
                'atrMultiplier': 1.5
            }
            return jsonify({'success': True, 'settings': default_settings})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/debug/paths')
def api_debug_paths():
    """Debug file paths"""
    files_to_check = [
        'account_state.json', 'crypto.csv', 'forex.csv', 
        'stocks.csv', 'sentiment.csv'
    ]
    
    results = {}
    for filename in files_to_check:
        file_path = BASE_DIR / filename
        results[filename] = {
            'absolute_path': str(file_path),
            'exists': file_path.exists(),
            'parent_exists': file_path.parent.exists(),
            'base_dir': str(BASE_DIR)
        }
        
        if file_path.exists():
            try:
                if filename.endswith('.json'):
                    with open(file_path, 'r') as f:
                        content = json.load(f)
                        results[filename]['content_sample'] = str(content)[:100]
                elif filename.endswith('.csv'):
                    df = pd.read_csv(file_path)
                    results[filename]['rows'] = len(df)
                    results[filename]['columns'] = list(df.columns)
            except Exception as e:
                results[filename]['error'] = str(e)
    
    return jsonify(results)

@app.route('/api/debug/create-test-data')
def api_debug_create_test_data():
    """Create test data files"""
    try:
        
        test_crypto = pd.DataFrame([{
            'event_time': datetime.now().isoformat(),
            'symbol': 'BTCUSDT',
            'open': 50000,
            'high': 51000,
            'low': 49000,
            'close': 50500,
            'volume_base': 1000,
            'volume_quote': 50000000
        }])
        test_crypto.to_csv(BASE_DIR / 'crypto.csv', index=False)
        
        
        test_forex = pd.DataFrame([{
            'timestamp': datetime.now().isoformat(),
            'pair': 'EUR/USD',
            'rate': 1.0850
        }])
        test_forex.to_csv(BASE_DIR / 'forex.csv', index=False)
        
        
        with open(BASE_DIR / 'account_state.json', 'w') as f:
            json.dump({'balance': 15000.0}, f, indent=2)
        
        return jsonify({
            'status': 'success', 
            'message': 'Test data created in correct directory',
            'directory': str(BASE_DIR)
        })
    except Exception as e:  
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/close-trade/<int:trade_id>', methods=['POST'])
def api_close_trade(trade_id):
    """Close a specific trade manually"""
    try:
        trades_file = BASE_DIR / 'trades.json'
        if not trades_file.exists():
            return jsonify({'status': 'error', 'message': 'No trades file found'})
        
        with open(trades_file, 'r') as f:
            trades = json.load(f)
        
        # Find the trade
        trade = None
        for t in trades:
            if t.get('id') == trade_id and t.get('status') == 'open':
                trade = t
                break
        
        if not trade:
            return jsonify({'status': 'error', 'message': 'Trade not found or already closed'})
        
        # Get current price for the trade
        from data_aggregator import get_latest_prices
        prices = get_latest_prices()
        
        current_price = None
        asset_type = trade['asset_type']
        symbol = trade['symbol']
        
        if asset_type == 'crypto' and prices.get('crypto'):
            for p in prices['crypto']:
                if p.get('symbol') == symbol:
                    current_price = p.get('price')
                    break
        elif asset_type == 'stocks' and prices.get('stocks'):
            for p in prices['stocks']:
                if p.get('ticker') == symbol:
                    current_price = p.get('price')
                    break
        elif asset_type == 'forex' and prices.get('forex'):
            for p in prices['forex']:
                if p.get('pair') == symbol:
                    current_price = p.get('rate')
                    break
        
        if not current_price:
            return jsonify({'status': 'error', 'message': 'Could not get current price for this symbol'})
        
        # Calculate P&L
        entry = trade['entry']
        exit_price = current_price
        volume = trade.get('volume', 1)
        signal = trade['signal']
        
        # Import calculation function from main_scout
        try:
            sys.path.append(str(BASE_DIR))
            from main_scout import get_pair_info, PIP_VALUE_DEFAULT
            
            if asset_type == 'forex':
                pair_info = get_pair_info(symbol)
                pip_value = pair_info.get('pip_value', PIP_VALUE_DEFAULT)
                pips_hit = abs(exit_price - entry) / pip_value
                if signal == "SELL":
                    pips_hit = -pips_hit
                usd_per_pip_per_lot = 10.0
                pnl_usd = pips_hit * volume * usd_per_pip_per_lot
            elif asset_type == 'crypto':
                pnl_usd = (exit_price - entry) * volume if signal == "BUY" else (entry - exit_price) * volume
                point_value = entry * 0.01
                pips_hit = abs(exit_price - entry) / point_value if point_value > 0 else 0
                if signal == "SELL":
                    pips_hit = -pips_hit
            else:  # stocks
                pnl_usd = (exit_price - entry) * volume if signal == "BUY" else (entry - exit_price) * volume
                point_value = 0.01
                pips_hit = abs(exit_price - entry) / point_value
                if signal == "SELL":
                    pips_hit = -pips_hit
        except Exception as e:
            # Fallback calculation
            pnl_usd = (exit_price - entry) * volume if signal == "BUY" else (entry - exit_price) * volume
            pips_hit = 0
        
        # Update account state
        account_file = BASE_DIR / 'account_state.json'
        account_data = {'balance': 10000.0, 'total_trades': 0, 'wins': 0, 'total_pnl': 0.0}
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        
        account_data['balance'] = float(account_data.get('balance', 10000.0)) + pnl_usd
        account_data['total_trades'] = int(account_data.get('total_trades', 0)) + 1
        if pnl_usd > 0:
            account_data['wins'] = int(account_data.get('wins', 0)) + 1
        account_data['total_pnl'] = float(account_data.get('total_pnl', 0.0)) + pnl_usd
        
        with open(account_file, 'w') as f:
            json.dump(account_data, f, indent=2)
        
        # Update trade
        trade['status'] = 'closed'
        trade['exit_price'] = exit_price
        trade['pips'] = round(pips_hit, 2)
        trade['pnl_usd'] = round(pnl_usd, 2)
        trade['exit_time'] = datetime.now().isoformat()
        trade['hit_tp'] = False
        trade['hit_sl'] = False
        trade['reason'] = 'manual_close'
        
        # Move to history
        history_file = BASE_DIR / 'trade_history.json'
        history = []
        if history_file.exists():
            with open(history_file, 'r') as f:
                history = json.load(f)
        
        history.append(trade)
        with open(history_file, 'w') as f:
            json.dump(history, f, indent=2)
        
        # Remove from open trades
        trades = [t for t in trades if t.get('id') != trade_id]
        with open(trades_file, 'w') as f:
            json.dump(trades, f, indent=2)
        
        return jsonify({
            'status': 'success',
            'message': f'Trade closed. P&L: ${pnl_usd:.2f}',
            'pnl': round(pnl_usd, 2),
            'new_balance': account_data['balance']
        })
        
    except Exception as e:
        print(f"Error closing trade: {e}")
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/generate-report', methods=['POST'])
def api_generate_report():
    """Generate comprehensive trading performance report"""
    try:
        account_file = BASE_DIR / 'account_state.json'
        history_file = BASE_DIR / 'trade_history.json'
        trades_file = BASE_DIR / 'trades.json'
        
        account_data = {'balance': 10000.0, 'total_trades': 0, 'wins': 0, 'total_pnl': 0.0}
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        
        history = []
        if history_file.exists():
            with open(history_file, 'r') as f:
                history = json.load(f)
        
        open_trades = []
        if trades_file.exists():
            with open(trades_file, 'r') as f:
                open_trades = json.load(f)
        
        # Calculate metrics
        total_trades = len(history)
        wins = len([t for t in history if t.get('pnl_usd', 0) > 0])
        losses = len([t for t in history if t.get('pnl_usd', 0) < 0])
        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
        
        total_pnl = sum(t.get('pnl_usd', 0) for t in history)
        avg_win = np.mean([t.get('pnl_usd', 0) for t in history if t.get('pnl_usd', 0) > 0]) if wins > 0 else 0
        avg_loss = np.mean([t.get('pnl_usd', 0) for t in history if t.get('pnl_usd', 0) < 0]) if losses > 0 else 0
        
        profit_factor = abs(sum(t.get('pnl_usd', 0) for t in history if t.get('pnl_usd', 0) > 0) / 
                           sum(t.get('pnl_usd', 0) for t in history if t.get('pnl_usd', 0) < 0)) if losses > 0 else float('inf')
        
        # Calculate max drawdown
        balances = [10000.0]  # Starting balance
        for trade in history:
            balances.append(balances[-1] + trade.get('pnl_usd', 0))
        
        peak = 10000.0
        max_dd = 0.0
        for balance in balances:
            if balance > peak:
                peak = balance
            dd = (peak - balance) / peak * 100 if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'account': {
                'current_balance': account_data.get('balance', 10000.0),
                'starting_balance': 10000.0,
                'total_pnl': total_pnl,
                'return_percent': ((account_data.get('balance', 10000.0) - 10000.0) / 10000.0) * 100
            },
            'performance': {
                'total_trades': total_trades,
                'wins': wins,
                'losses': losses,
                'win_rate': round(win_rate, 2),
                'profit_factor': round(profit_factor, 2),
                'avg_win': round(avg_win, 2),
                'avg_loss': round(avg_loss, 2),
                'max_drawdown': round(max_dd, 2)
            },
            'current_status': {
                'open_trades': len(open_trades),
                'account_balance': account_data.get('balance', 10000.0)
            },
            'recent_trades': history[-10:] if len(history) > 10 else history
        }
        
        return jsonify({
            'status': 'success',
            'report': report,
            'message': 'Report generated successfully'
        })
        
    except Exception as e:
        print(f"Error generating report: {e}")
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/apply-settings', methods=['POST'])
def api_apply_settings():
    """Apply settings to the running trading system"""
    try:
        settings_data = request.json
        
        # Save settings to file
        with open(BASE_DIR / 'trading_settings.json', 'w') as f:
            json.dump(settings_data, f, indent=2)
        
        # FIX: Actually apply settings to main_scout if it's running
        # This would require modifying main_scout.py to read from trading_settings.json
        # For now, we'll save it and the next restart will use it
        
        return jsonify({
            'status': 'success',
            'message': 'Settings saved and will be applied on next system restart'
        })
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})
@app.route('/api/add-scout-result', methods=['POST'])
def api_add_scout_result():
    """Manually add a scout result for testing"""
    try:
        data = request.json
        scout_tracker.add_scout_result(data)
        return jsonify({'status': 'success', 'message': 'Scout result recorded'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})
@app.route('/api/scout-data')
def api_scout_data():
    """Enhanced API endpoint specifically for scout data - now uses unified signal generator"""
    try:
        # Use unified generator if available
        if UNIFIED_SIGNALS_AVAILABLE and unified_generator:
            # Monitor scout trades with latest prices
            try:
                from data_aggregator import get_latest_prices
                prices = get_latest_prices()
                confirmed = unified_generator.monitor_scout_trades(prices)
            except Exception as e:
                logger.warning(f"Could not monitor scout trades: {e}")
            
            # Get active scouts and confirmed signals from generator
            active_scouts = []
            confirmed_signals = []
            
            # Debug: Log scout trades count
            logger.debug(f"Total scout trades in generator: {len(unified_generator.scout_trades)}")
            
            for signal_key, scout in unified_generator.scout_trades.items():
                # Include all active scouts (not just 'monitoring' status)
                scout_status = scout.get('status', '').lower()
                if scout_status in ['monitoring', 'active', 'open', ''] or scout_status not in ['failed', 'closed', 'cancelled']:
                    active_scouts.append({
                        'scout_id': scout.get('scout_id'),
                        'symbol': scout.get('symbol'),
                        'signal': scout.get('signal'),
                        'entry': scout.get('entry') or scout.get('entry_price'),
                        'tp': scout.get('tp') or scout.get('tp_price'),
                        'sl': scout.get('sl') or scout.get('sl_price'),
                        'volume': scout.get('volume'),
                        'asset_type': scout.get('asset_type'),
                        'start_time': scout.get('start_time'),
                        'combined_score': scout.get('combined_score', 0),
                        'status': scout.get('status', 'monitoring')
                    })
            
            logger.debug(f"Active scouts found: {len(active_scouts)}")
            
            for signal_key, confirmed in unified_generator.confirmed_signals.items():
                confirmed_signals.append({
                    'symbol': confirmed.get('symbol') or signal_key.split('_')[1],
                    'signal': confirmed.get('signal') or signal_key.split('_')[2],
                    'profit_ratio': confirmed.get('profit_pct', confirmed.get('profit_ratio', 0)),
                    'entry': confirmed.get('entry_price'),
                    'tp': confirmed.get('tp_price'),
                    'sl': confirmed.get('sl_price'),
                    'asset_type': signal_key.split('_')[0],
                    'confirmed_at': confirmed.get('timestamp'),
                    'scout_id': confirmed.get('scout_id'),
                    'combined_score': confirmed.get('combined_score', 0),
                    'reason': 'unified_signal_confirmed'
                })
        else:
            # Fallback to old method
            active_scouts = []
            confirmed_signals = []
            scout_file = BASE_DIR / 'scout_trades.json'
            
            if scout_file.exists():
                try:
                    with open(scout_file, 'r') as f:
                        scout_data = json.load(f)
                        
                        if isinstance(scout_data, dict):
                            scouts_list = list(scout_data.values())
                        else:
                            scouts_list = scout_data
                        
                        for scout in scouts_list:
                            scout_status = scout.get('status', '').lower()
                            
                            if scout_status in ['monitoring', 'active', 'open']:
                                active_scouts.append(scout)
                            elif (scout_status in ['successful', 'confirmed', 'closed'] or 
                                  scout.get('profit_ratio', 0) > 0 or
                                  scout.get('reason') == 'successful' or
                                  scout.get('exit_time') is not None):
                                confirmed_signals.append({
                                    'symbol': scout.get('symbol'),
                                    'signal': scout.get('signal'),
                                    'profit_ratio': scout.get('profit_ratio', 0),
                                    'entry': scout.get('entry'),
                                    'tp': scout.get('tp'),
                                    'sl': scout.get('sl'),
                                    'asset_type': scout.get('asset_type', 'crypto'),
                                    'confirmed_at': scout.get('exit_time', scout.get('open_time', 'Recently')),
                                    'scout_id': scout.get('scout_id', scout.get('id')),
                                    'volume': scout.get('volume'),
                                    'reason': scout.get('reason', 'scout_success')
                                })
                except Exception as e:
                    pass
        
        # Calculate metrics
        total_scouts = len(active_scouts) + len(confirmed_signals)
        successful_scouts = len(confirmed_signals)
        success_rate = (successful_scouts / total_scouts * 100) if total_scouts > 0 else 0
        
        # Calculate average profit from confirmed signals
        total_profit = sum(s.get('profit_ratio', 0) for s in confirmed_signals)
        avg_profit = (total_profit / len(confirmed_signals)) if confirmed_signals else 0
        
        # Prepare response data
        response_data = {
            'status': 'success',
            'active_scouts': active_scouts,
            'confirmed_signals': confirmed_signals,
            'total_scouts': total_scouts,
            'successful_scouts': successful_scouts,
            'success_rate': round(success_rate, 2),
            'avg_profit': f"{avg_profit:.2f}%",
            'avg_duration': '5min',  # Placeholder, update with real calculation if available
            'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Error in api_scout_data: {str(e)}", exc_info=True)
        return jsonify({
            'status': 'error',
            'message': f'Failed to load scout data: {str(e)}',
            'active_scouts': [],
            'confirmed_signals': [],
            'total_scouts': 0,
            'successful_scouts': 0,
            'success_rate': 0,
            'avg_profit': '0%',
            'avg_duration': '0min',
            'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
        success_rate = (successful_scouts / total_scouts * 100) if total_scouts > 0 else 0
        
        avg_profit = 0
        if confirmed_signals:
            profits = [sig.get('profit_ratio', 0) * 100 if isinstance(sig.get('profit_ratio'), (int, float)) else 0 
                      for sig in confirmed_signals]
            avg_profit = sum(profits) / len(profits) if profits else 0
        
        data = {
            'success': True,
            'active_scouts': active_scouts,
            'confirmed_signals': confirmed_signals,
            'total_scouts': total_scouts,
            'successful_scouts': successful_scouts,
            'success_rate': round(success_rate, 1),
            'avg_profit': f"{avg_profit:.1f}%",
            'avg_duration': '18min',
            'unified_signals_enabled': UNIFIED_SIGNALS_AVAILABLE,
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify(data)
        
    except Exception as e:
        print(f"Error in scout data API: {e}")
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e),
            'active_scouts': [],
            'confirmed_signals': [],
            'timestamp': datetime.now().isoformat()
        })

@app.route('/api/live-pnl', methods=['GET'])
def api_live_pnl():
    """Calculate live P&L for all open trades"""
    try:
        from data_aggregator import get_latest_prices
        prices = get_latest_prices()
        
        trades_file = BASE_DIR / 'trades.json'
        if not trades_file.exists():
            return jsonify({'success': True, 'open_trades': [], 'total_unrealized_pnl': 0.0})
        
        with open(trades_file, 'r') as f:
            open_trades = json.load(f)
        
        total_unrealized_pnl = 0.0
        trades_with_pnl = []
        
        for trade in open_trades:
            if trade.get('status') != 'open':
                continue
            
            asset_type = trade['asset_type']
            symbol = trade['symbol']
            entry = trade['entry']
            volume = trade.get('volume', 1)
            signal = trade['signal']
            
            current_price = None
            if asset_type == 'crypto' and prices.get('crypto'):
                for p in prices['crypto']:
                    if p.get('symbol') == symbol:
                        current_price = p.get('price')
                        break
            elif asset_type == 'stocks' and prices.get('stocks'):
                for p in prices['stocks']:
                    if p.get('ticker') == symbol:
                        current_price = p.get('price')
                        break
            elif asset_type == 'forex' and prices.get('forex'):
                for p in prices['forex']:
                    if p.get('pair') == symbol:
                        current_price = p.get('rate')
                        break
            
            if current_price:
                # Calculate unrealized P&L
                if asset_type == 'forex':
                    try:
                        sys.path.append(str(BASE_DIR))
                        from main_scout import get_pair_info, PIP_VALUE_DEFAULT
                        pair_info = get_pair_info(symbol)
                        pip_value = pair_info.get('pip_value', PIP_VALUE_DEFAULT)
                        pips = (current_price - entry) / pip_value if signal == "BUY" else (entry - current_price) / pip_value
                        usd_per_pip_per_lot = 10.0
                        unrealized_pnl = pips * volume * usd_per_pip_per_lot
                    except ImportError as e:
                        print(f"Failed to import forex utilities: {e}")
                        unrealized_pnl = (current_price - entry) * volume if signal == "BUY" else (entry - current_price) * volume
                    except Exception as e:
                        print(f"Error in forex P&L calculation: {e}")
                        unrealized_pnl = (current_price - entry) * volume if signal == "BUY" else (entry - current_price) * volume
                else:
                    unrealized_pnl = (current_price - entry) * volume if signal == "BUY" else (entry - current_price) * volume
                
                total_unrealized_pnl += unrealized_pnl
                trades_with_pnl.append({
                    'id': trade.get('id'),
                    'symbol': symbol,
                    'signal': signal,
                    'entry': entry,
                    'current_price': current_price,
                    'unrealized_pnl': round(unrealized_pnl, 2),
                    'pnl_percent': round((unrealized_pnl / (entry * volume)) * 100, 2) if entry * volume > 0 else 0
                })
        
        return jsonify({
            'success': True,
            'open_trades': trades_with_pnl,
            'total_unrealized_pnl': round(total_unrealized_pnl, 2),
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        print(f"Error calculating live P&L: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/risk-metrics-detailed')
def api_risk_metrics_detailed():
    """Get detailed risk metrics for the risk page"""
    try:
        account_file = BASE_DIR / 'account_state.json'
        history_file = BASE_DIR / 'trade_history.json'
        trades_file = BASE_DIR / 'trades.json'
        
        account_data = {'balance': 10000.0, 'total_trades': 0, 'wins': 0, 'total_pnl': 0.0}
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        
        history = []
        if history_file.exists():
            with open(history_file, 'r') as f:
                history = json.load(f)
        
        open_trades = []
        if trades_file.exists():
            with open(trades_file, 'r') as f:
                open_trades = json.load(f)
        
        # Calculate daily metrics
        today = datetime.now().date()
        today_trades = [t for t in history if datetime.fromisoformat(t.get('exit_time', '2000-01-01')).date() == today]
        daily_pnl = sum(t.get('pnl_usd', 0) for t in today_trades)
        daily_trade_count = len(today_trades)
        
        # Calculate consecutive losses
        consecutive_losses = 0
        for trade in reversed(history):
            if trade.get('pnl_usd', 0) < 0:
                consecutive_losses += 1
            else:
                break
        
        # Calculate exposure
        total_exposure = 0.0
        for trade in open_trades:
            if trade.get('status') == 'open':
                entry = trade.get('entry', 0)
                volume = trade.get('volume', 0)
                total_exposure += entry * volume
        
        return jsonify({
            'success': True,
            'risk_metrics': {
                'daily_pnl': round(daily_pnl, 2),
                'daily_trade_count': daily_trade_count,
                'max_daily_loss': 200.0,  # From config
                'max_daily_trades': 10,  # From config
                'consecutive_losses': consecutive_losses,
                'max_consecutive_losses': 3,
                'total_exposure': round(total_exposure, 2),
                'account_balance': account_data.get('balance', 10000.0),
                'exposure_percent': round((total_exposure / account_data.get('balance', 10000.0)) * 100, 2) if account_data.get('balance', 10000.0) > 0 else 0
            },
            'circuit_status': {
                'trading_enabled': trading_active,
                'emergency_stop': False
            }
        })
        
    except Exception as e:
        print(f"Error getting risk metrics: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/close-scout-trade/<scout_id>', methods=['POST'])
def api_close_scout_trade(scout_id):
    """Close a specific scout trade manually"""
    try:
        scout_file = BASE_DIR / 'scout_trades.json'
        if not scout_file.exists():
            return jsonify({'status': 'error', 'message': 'No scout trades file found'})

        with open(scout_file, 'r') as f:
            scouts = json.load(f)

        scout_to_close = None
        if isinstance(scouts, dict):
            if scout_id in scouts and scouts[scout_id].get('status') == 'monitoring':
                scout_to_close = scouts[scout_id]
        else: # It's a list
            for scout in scouts:
                if scout.get('scout_id') == scout_id and scout.get('status') == 'monitoring':
                    scout_to_close = scout
                    break
        
        if not scout_to_close:
            return jsonify({'status': 'error', 'message': 'Scout trade not found or not active'})

        # For simplicity, we'll just mark it as closed without P&L calculation for now.
        scout_to_close['status'] = 'closed_manual'
        scout_to_close['reason'] = 'manual_close'
        scout_to_close['exit_time'] = datetime.now().isoformat()

        # Move to history
        history_file = BASE_DIR / 'trade_history.json'
        history = []
        if history_file.exists():
            with open(history_file, 'r') as f:
                history = json.load(f)
        
        history.append(scout_to_close)
        with open(history_file, 'w') as f:
            json.dump(history, f, indent=2)

        # Remove from scout trades
        if isinstance(scouts, dict):
            del scouts[scout_id]
        else:
            scouts = [s for s in scouts if s.get('scout_id') != scout_id]
        
        with open(scout_file, 'w') as f:
            json.dump(scouts, f, indent=2)

        return jsonify({'status': 'success', 'message': f'Scout trade {scout_id} closed.'})

    except Exception as e:
        print(f"Error closing scout trade: {e}")
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/scout_trades/<scout_id>', methods=['DELETE'])
def api_delete_scout_trade(scout_id):
    """Delete a specific scout trade"""
    try:
        scout_file = BASE_DIR / 'scout_trades.json'
        if not scout_file.exists():
            return jsonify({'status': 'error', 'message': 'Scout trades file not found'}), 404

        with open(scout_file, 'r') as f:
            scouts = json.load(f)

        if isinstance(scouts, dict):
            if scout_id in scouts:
                del scouts[scout_id]
            else:
                return jsonify({'status': 'error', 'message': 'Scout trade not found'}), 404
        else: # It's a list
            initial_len = len(scouts)
            scouts = [s for s in scouts if s.get('scout_id') != scout_id]
            if len(scouts) == initial_len:
                return jsonify({'status': 'error', 'message': 'Scout trade not found'}), 404

        with open(scout_file, 'w') as f:
            json.dump(scouts, f, indent=2)

        return jsonify({'status': 'success', 'message': f'Scout trade {scout_id} deleted.'})

    except Exception as e:
        print(f"Error deleting scout trade: {e}")
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ===== AUTHENTICATION =====

@app.route('/login')
def login_page():
    """Login page"""
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    """Handle login - supports both SHA-256 and bcrypt passwords"""
    try:
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            return render_template('login.html', error='Email and password are required')
        
        # Simple authentication (you can enhance this)
        import sqlite3
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, email, password FROM users WHERE email = ? AND active = 1", (email,))
        user = cursor.fetchone()
        conn.close()
        
        if not user:
            return render_template('login.html', error='Invalid email or password')
        
        stored_password = user[2]
        password_valid = False
        
        # Try bcrypt first (newer, more secure)
        try:
            from flask_bcrypt import Bcrypt
            bcrypt = Bcrypt()
            # Check if password looks like bcrypt hash (starts with $2a$, $2b$, or $2y$)
            if stored_password.startswith('$2'):
                password_valid = bcrypt.check_password_hash(stored_password, password)
            else:
                # Not bcrypt, try SHA-256 (legacy)
                password_valid = stored_password == hashlib.sha256(password.encode()).hexdigest()
        except ImportError:
            # Flask-Bcrypt not available, fall back to SHA-256
            password_valid = stored_password == hashlib.sha256(password.encode()).hexdigest()
        except Exception as e:
            # Bcrypt check failed, try SHA-256 as fallback
            password_valid = stored_password == hashlib.sha256(password.encode()).hexdigest()
        
        if password_valid:
            # Set session (simplified - use Flask-Login in production)
            session['user_id'] = user[0]
            session['user_email'] = user[1]
            return redirect('/dashboard')
        else:
            return render_template('login.html', error='Invalid email or password')
            
    except Exception as e:
        logger.error(f"Login error: {e}", exc_info=True)
        return render_template('login.html', error='Login failed. Please try again.')

@app.route('/logout')
def logout():
    """Handle logout"""
    session.clear()
    return redirect('/')

# ===== COMMERCIAL FEATURES =====

# Commercial API endpoints for customers
@app.route('/api/v1/signals')
def api_get_trading_signals():
    """Get current trading signals - commercial API"""
    try:
        signals = []
        
        # Try to use unified signal generator if available
        if UNIFIED_SIGNALS_AVAILABLE and unified_generator:
            try:
                from data_aggregator import get_latest_prices
                prices = get_latest_prices()
                
                # Generate signals for each asset type
                for asset_type in ['crypto', 'forex', 'stocks']:
                    if asset_type not in prices or not prices[asset_type]:
                        continue
                    
                    for price_data in prices[asset_type]:
                        symbol = (price_data.get('symbol') or 
                                 price_data.get('ticker') or 
                                 price_data.get('pair'))
                        
                        if not symbol:
                            continue
                        
                        current_price = (price_data.get('price') or 
                                       price_data.get('rate') or 
                                       price_data.get('close'))
                        
                        if not current_price or current_price <= 0:
                            continue
                        
                        # Generate unified signal
                        try:
                            signal = unified_generator.generate_unified_signal(
                                asset_type=asset_type,
                                symbol=symbol,
                                current_price=float(current_price)
                            )
                            
                            if signal:
                                # Format signal for API response
                                signals.append({
                                    'symbol': symbol,
                                    'asset_type': asset_type,
                                    'signal': signal.get('signal'),
                                    'confidence': round(signal.get('combined_score', 0) * 100, 2),
                                    'entry_price': signal.get('entry_price'),
                                    'stop_loss': signal.get('sl_price'),
                                    'take_profit': signal.get('tp_price'),
                                    'combined_score': signal.get('combined_score'),
                                    'component_scores': signal.get('component_scores', {}),
                                    'reason': f"Unified signal: CRT={signal.get('component_scores', {}).get('crt', 0):.2f}, "
                                             f"Liquidity={signal.get('component_scores', {}).get('liquidity', 0):.2f}, "
                                             f"ML={signal.get('component_scores', {}).get('ml', 0):.2f}",
                                    'timestamp': signal.get('timestamp', datetime.now().isoformat()),
                                    'is_confirmed': signal.get('is_confirmed', False)
                                })
                        except Exception as e:
                            logger.warning(f"Error generating signal for {symbol} ({asset_type}): {e}")
                            continue
                
            except Exception as e:
                logger.error(f"Error using unified signal generator: {e}")
                # Fall through to CSV-based fallback
        
        # Fallback to CSV-based simple signals if unified generator not available or failed
        if not signals:
            try:
                from pathlib import Path
                ASSET_FILE_MAP = {
                    'crypto': BASE_DIR / 'crypto.csv',
                    'forex': BASE_DIR / 'forex.csv',
                    'stocks': BASE_DIR / 'stocks.csv'
                }
                
                for asset_type, file_path in ASSET_FILE_MAP.items():
                    if file_path.exists():
                        try:
                            df = pd.read_csv(file_path)
                            if not df.empty:
                                latest = df.iloc[-1]
                                
                                # Simple signal logic (fallback)
                                price_col = 'close' if 'close' in df.columns else 'price'
                                if price_col in latest:
                                    price = latest[price_col]
                                    change = 0
                                    
                                    # Calculate change if we have previous data
                                    if len(df) > 1:
                                        prev_price = df.iloc[-2][price_col]
                                        change = ((price - prev_price) / prev_price) * 100
                                    
                                    if abs(change) > 1.5:  # Significant movement
                                        signal = 'BUY' if change > 0 else 'SELL'
                                        symbol = latest.get('symbol') or latest.get('ticker') or latest.get('pair') or f"{asset_type.upper()}/USDT"
                                        signals.append({
                                            'symbol': symbol,
                                            'asset_type': asset_type,
                                            'signal': signal,
                                            'confidence': min(90, 60 + abs(change)),
                                            'entry_price': float(price),
                                            'stop_loss': float(price * (0.95 if signal == 'BUY' else 1.05)),
                                            'take_profit': float(price * (1.10 if signal == 'BUY' else 0.90)),
                                            'reason': f'{signal} signal based on {change:.2f}% price movement',
                                            'timestamp': datetime.now().isoformat(),
                                            'is_confirmed': False
                                        })
                        except Exception as e:
                            logger.warning(f"Error processing {asset_type} signals from CSV: {e}")
            except Exception as e:
                logger.error(f"Error in CSV fallback: {e}")
        
        return jsonify({
            'success': True,
            'signals': signals,
            'count': len(signals),
            'source': 'unified_generator' if (UNIFIED_SIGNALS_AVAILABLE and unified_generator and signals) else 'csv_fallback',
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in api_get_trading_signals: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/v1/market-data')
def api_get_market_data():
    """Get current market data - commercial API"""
    try:
        market_data = {}
        
        for asset_type, file_path in ASSET_FILE_MAP.items():
            if file_path.exists():
                try:
                    df = pd.read_csv(file_path)
                    if not df.empty:
                        latest = df.iloc[-1]
                        price_col = 'close' if 'close' in df.columns else 'price'
                        
                        market_data[asset_type] = {
                            'symbol': f"{asset_type.upper()}/USDT",
                            'price': float(latest[price_col]) if price_col in latest else 0,
                            'volume': float(latest.get('volume', 0)),
                            'timestamp': latest.get('timestamp', datetime.now().isoformat())
                        }
                except Exception as e:
                    print(f"Error processing {asset_type} data: {e}")
        
        return jsonify({
            'success': True,
            'data': market_data,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/v1/account')
def api_get_account_info():
    """Get account information - commercial API"""
    try:
        # Use your existing account state
        account_file = BASE_DIR / 'account_state.json'
        
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        else:
            account_data = {'balance': 10000.0, 'trades': 0, 'wins': 0, 'pnl': 0.0}
        
        # Add subscription info
        subscription_info = {
            'plan': 'Free Tier',
            'api_requests_used': 45,
            'api_requests_limit': 1000,
            'expires_at': '2025-12-28T00:00:00Z'
        }
        
        return jsonify({
            'success': True,
            'account': {
                'balance': account_data.get('balance', 10000.0),
                'total_trades': account_data.get('trades', 0),
                'winning_trades': account_data.get('wins', 0),
                'win_rate': (account_data.get('wins', 0) / max(1, account_data.get('trades', 1))) * 100,
                'total_pnl': account_data.get('pnl', 0.0),
                'subscription': subscription_info
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/pricing')
def pricing_page():
    """Pricing page for subscription plans"""
    try:
        import sqlite3
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("SELECT name, tier, price, description, features FROM subscription_plans WHERE is_active = 1 ORDER BY price")
        plans = cursor.fetchall()
        conn.close()
        
        formatted_plans = []
        for plan in plans:
            import json
            features = json.loads(plan[4]) if plan[4] else {}
            formatted_plans.append({
                'name': plan[0],
                'tier': plan[1],
                'price': plan[2],
                'description': plan[3],
                'features': features
            })
    except:
        # Fallback plans
        formatted_plans = [
            {
                'name': 'Free Tier',
                'tier': 'free',
                'price': 0,
                'description': 'Perfect for getting started with our trading signals',
                'features': {'api_requests': 1000, 'signals': 'basic', 'api_keys': 1}
            },
            {
                'name': 'Basic Plan',
                'tier': 'basic',
                'price': 29.99,
                'description': 'Great for casual traders',
                'features': {'api_requests': 10000, 'signals': 'advanced', 'api_keys': 3}
            },
            {
                'name': 'Premium Plan',
                'tier': 'premium',
                'price': 99.99,
                'description': 'Professional trading tools',
                'features': {'api_requests': 100000, 'signals': 'premium', 'api_keys': 10}
            },
            {
                'name': 'Enterprise',
                'tier': 'enterprise',
                'price': 499.99,
                'description': 'Institutional grade platform',
                'features': {'api_requests': 'unlimited', 'signals': 'institutional', 'api_keys': 'unlimited'}
            }
        ]
    
    return render_template('pricing.html', plans=formatted_plans)

@app.route('/api-docs')
def api_docs_page():
    """API documentation page"""
    return render_template('api_docs.html')

@app.route('/admin')
def admin_dashboard():
    """Admin dashboard - enhanced with commercial features"""
    try:
        import sqlite3
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        # Get commercial metrics
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM user_subscriptions WHERE status = 'active'")
        active_subscriptions = cursor.fetchone()[0]
        
        cursor.execute("SELECT SUM(price) FROM payments WHERE status = 'succeeded'")
        total_revenue = cursor.fetchone()[0] or 0
        
        conn.close()
        
        commercial_metrics = {
            'total_users': total_users,
            'active_subscriptions': active_subscriptions,
            'total_revenue': total_revenue
        }
    except:
        commercial_metrics = {
            'total_users': 2,  # admin and demo
            'active_subscriptions': 1,  # demo user
            'total_revenue': 0
        }
    
    return render_template('admin/dashboard.html', metrics=commercial_metrics)

@app.route('/api/tjr-liquidity', methods=['GET'])
def api_tjr_liquidity():
    """Get TJR liquidity analysis for all pairs with enhanced risk management"""
    try:
        from data_aggregator import get_latest_prices
        from database import AssetType
        from tjr_liquidity import build_tjr_context
        
        # Get latest prices for all asset types
        all_prices = get_latest_prices()  # Returns dict with 'crypto', 'forex', 'stocks' keys
        
        all_analysis = []
        
        # Enhanced validation parameters
        MIN_CONFIDENCE_THRESHOLD = 0.65  # Higher threshold for life savings
        MAX_RISK_SCORE = 7.0  # Scale 1-10, lower is safer
        MIN_POOL_TOUCHES = 3  # Require more liquidity touches
        MIN_SWEEP_CONFIRMATION = 2  # Multiple sweep confirmations
        
        def validate_signal_safety(analysis, symbol):
            """Enhanced safety validation for signals"""
            safety_score = 10.0
            warnings = []
            
            # Check confidence level
            if analysis.get('confidence', 0) < MIN_CONFIDENCE_THRESHOLD:
                safety_score -= 2
                warnings.append(f"Low confidence: {analysis.get('confidence', 0):.2f}")
            
            # Check liquidity pool quality
            pools = analysis.get('liquidity_pools', [])
            if not pools:
                safety_score -= 3
                warnings.append("No liquidity pools detected")
            else:
                best_pool = pools[0]
                if best_pool.get('touches', 0) < MIN_POOL_TOUCHES:
                    safety_score -= 1
                    warnings.append(f"Insufficient pool touches: {best_pool.get('touches', 0)}")
                
                if best_pool.get('quality', 0) < 0.7:
                    safety_score -= 1
                    warnings.append(f"Low pool quality: {best_pool.get('quality', 0):.2f}")
            
            # Check for recent sweeps (confirmation)
            sweeps = analysis.get('recent_sweeps', [])
            if len(sweeps) < MIN_SWEEP_CONFIRMATION:
                safety_score -= 1
                warnings.append(f"Insufficient sweep confirmations: {len(sweeps)}")
            
            # Check market structure
            structure = analysis.get('structure', {})
            if structure.get('range_position', 0.5) > 0.8 and analysis.get('bias') == 'bullish':
                safety_score -= 1  # Buying at highs
                warnings.append("Buying near range highs")
            elif structure.get('range_position', 0.5) < 0.2 and analysis.get('bias') == 'bearish':
                safety_score -= 1  # Selling at lows
                warnings.append("Selling near range lows")
            
            # Volatility check (if available)
            if analysis.get('current_price'):
                # Add volatility-based risk assessment
                price = analysis['current_price']
                if price < 0.01:  # Very low price stocks/crypto
                    safety_score -= 1
                    warnings.append("Very low price asset")
            
            return {
                'safety_score': max(0, safety_score),
                'warnings': warnings,
                'is_safe': safety_score >= MAX_RISK_SCORE,
                'risk_level': 'LOW' if safety_score >= 8 else 'MEDIUM' if safety_score >= 6 else 'HIGH'
            }
        
        # Get historical data function
        from data_aggregator import get_historical_data
        
        # Analyze all asset types
        for asset_type in ['crypto', 'forex', 'stocks']:
            if asset_type not in all_prices or not all_prices[asset_type]:
                continue
                
            for price_data in all_prices[asset_type]:
                try:
                    symbol = (price_data.get('symbol') or 
                             price_data.get('ticker') or 
                             price_data.get('pair') or '').replace('/', '')
                    
                    if not symbol:
                        continue
                    
                    current_price = (price_data.get('price') or 
                                   price_data.get('rate') or 
                                   price_data.get('close') or 0)
                    
                    if current_price <= 0:
                        continue
                    
                    # Get real historical data from database
                    try:
                        df = get_historical_data(asset_type, symbol, lookback_hours=168)  # Last 7 days
                        
                        # Check if we have enough data (need at least 20 points for TJR)
                        if df.empty or len(df) < 20:
                            # Skip if insufficient data
                            continue
                        
                        # Ensure proper column names for TJR
                        if 'timestamp' in df.columns:
                            df = df.set_index('timestamp')
                        
                        # Build TJR context with real data
                        analysis = build_tjr_context(df, current_price, asset_type, symbol)
                        
                        if analysis and not analysis.get('error'):
                            # Add safety validation
                            safety = validate_signal_safety(analysis, symbol)
                            analysis['safety'] = safety
                            
                            all_analysis.append({
                                'symbol': symbol,
                                'asset_type': asset_type,
                                'current_price': current_price,
                                'analysis': analysis
                            })
                    except Exception as e:
                        logger.warning(f"Error analyzing {asset_type} {symbol}: {e}")
                        continue
                except Exception as e:
                    logger.warning(f"Error processing {asset_type} price data: {e}")
                    continue
        
        # Sort by safety score and confidence (only if we have analysis with safety data)
        if all_analysis:
            try:
                all_analysis.sort(key=lambda x: (
                    x.get('analysis', {}).get('safety', {}).get('safety_score', 0),
                    x.get('analysis', {}).get('confidence', 0)
                ), reverse=True)
            except (KeyError, TypeError) as e:
                logger.warning(f"Error sorting analysis: {e}")
                # Sort by confidence only as fallback
                all_analysis.sort(key=lambda x: x.get('analysis', {}).get('confidence', 0), reverse=True)
        
        return jsonify({
            'success': True,
            'data': all_analysis,
            'total_pairs': len(all_analysis),
            'safe_signals': len([x for x in all_analysis if x['analysis']['safety']['is_safe']]),
            'avg_confidence': sum(x['analysis']['confidence'] for x in all_analysis) / len(all_analysis) if all_analysis else 0,
            'risk_metrics': {
                'high_risk_count': len([x for x in all_analysis if x['analysis']['safety']['risk_level'] == 'HIGH']),
                'medium_risk_count': len([x for x in all_analysis if x['analysis']['safety']['risk_level'] == 'MEDIUM']),
                'low_risk_count': len([x for x in all_analysis if x['analysis']['safety']['risk_level'] == 'LOW']),
            },
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        print(f"Error in TJR liquidity API: {e}")
        return jsonify({
            'success': False,
            'error': str(e),
            'data': [],
            'timestamp': datetime.now().isoformat()
        })

@app.route('/api/dashboard-data-enhanced')
def api_dashboard_data_enhanced():
    """Enhanced dashboard data with commercial features"""
    try:
        # Get your existing dashboard data
        dashboard_data = api_dashboard_data()
        dashboard_data_json = dashboard_data.get_json()
        
        # Add commercial info
        commercial_info = {
            'subscription_status': 'Free Tier',
            'api_usage': {
                'used': 45,
                'limit': 1000,
                'percentage': 4.5
            },
            'available_features': {
                'advanced_signals': False,
                'real_time_alerts': False,
                'custom_strategies': False
            }
        }
        
        dashboard_data_json['commercial'] = commercial_info
        
        return jsonify(dashboard_data_json)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ===== UNIFIED SIGNAL GENERATOR API ENDPOINTS =====

@app.route('/api/unified-signals/generate', methods=['POST'])
def api_generate_unified_signal():
    """Generate a unified signal for a symbol"""
    try:
        if not UNIFIED_SIGNALS_AVAILABLE:
            return jsonify({
                'success': False,
                'error': 'Unified signal generator not available'
            }), 503
        
        data = request.json
        asset_type = data.get('asset_type', 'crypto')
        symbol = data.get('symbol')
        current_price = data.get('current_price')
        
        if not symbol or not current_price:
            return jsonify({
                'success': False,
                'error': 'Missing required fields: symbol, current_price'
            }), 400
        
        # Generate signal
        signal = unified_generator.generate_unified_signal(
            asset_type=asset_type,
            symbol=symbol,
            current_price=float(current_price)
        )
        
        if signal:
            return jsonify({
                'success': True,
                'signal': signal
            })
        else:
            return jsonify({
                'success': False,
                'message': 'No signal generated (score below threshold)'
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/unified-signals/scout/<scout_id>', methods=['POST'])
def api_execute_scout_trade(scout_id):
    """Execute a scout trade from a signal"""
    try:
        if not UNIFIED_SIGNALS_AVAILABLE:
            return jsonify({
                'success': False,
                'error': 'Unified signal generator not available'
            }), 503
        
        data = request.json
        signal_dict = data.get('signal')
        
        if not signal_dict:
            return jsonify({
                'success': False,
                'error': 'Signal data required'
            }), 400
        
        scout_id = unified_generator.execute_scout_trade(signal_dict)
        
        if scout_id:
            return jsonify({
                'success': True,
                'scout_id': scout_id,
                'message': 'Scout trade executed'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Scout trade not executed (may not meet requirements)'
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/unified-signals/monitor', methods=['POST'])
def api_monitor_scout_trades():
    """Monitor scout trades and return confirmed signals"""
    try:
        if not UNIFIED_SIGNALS_AVAILABLE:
            return jsonify({
                'success': False,
                'error': 'Unified signal generator not available'
            }), 503
        
        from data_aggregator import get_latest_prices
        prices = get_latest_prices()
        
        confirmed = unified_generator.monitor_scout_trades(prices)
        
        return jsonify({
            'success': True,
            'confirmed_signals': confirmed,
            'active_scouts': len(unified_generator.scout_trades),
            'total_confirmed': len(unified_generator.confirmed_signals)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/unified-signals/status')
def api_unified_signals_status():
    """Get status of unified signal generator"""
    try:
        return jsonify({
            'success': True,
            'available': UNIFIED_SIGNALS_AVAILABLE,
            'active_scouts': len(unified_generator.scout_trades) if unified_generator else 0,
            'confirmed_signals': len(unified_generator.confirmed_signals) if unified_generator else 0,
            'config': unified_generator.config if unified_generator else None
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/unified-signals/component-scores/<asset_type>/<symbol>')
def api_get_component_scores(asset_type, symbol):
    """Get detailed component scores for a symbol"""
    try:
        if not UNIFIED_SIGNALS_AVAILABLE:
            return jsonify({
                'success': False,
                'error': 'Unified signal generator not available'
            }), 503
        
        from data_aggregator import get_latest_prices
        prices = get_latest_prices()
        
        current_price = None
        if asset_type in prices:
            for price_data in prices[asset_type]:
                if (price_data.get('symbol') == symbol or 
                    price_data.get('ticker') == symbol or 
                    price_data.get('pair') == symbol):
                    current_price = price_data.get('price') or price_data.get('rate')
                    break
        
        if not current_price:
            return jsonify({
                'success': False,
                'error': 'Could not get current price for symbol'
            }), 404
        
        signal = unified_generator.generate_unified_signal(
            asset_type=asset_type,
            symbol=symbol,
            current_price=current_price
        )
        
        if signal:
            return jsonify({
                'success': True,
                'signal': signal['signal'],
                'combined_score': signal['combined_score'],
                'component_scores': signal['component_scores'],
                'context': signal['context'],
                'is_confirmed': signal['is_confirmed']
            })
        else:
            # Return component scores even if no signal
            return jsonify({
                'success': True,
                'signal': None,
                'message': 'No signal generated (below threshold)',
                'component_scores': {}
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    import logging
    logger = logging.getLogger('waitress')
    logger.setLevel(logging.WARNING)
    from waitress import serve
    # Configure waitress for trading dashboard with higher connection limits
    serve(app, host='0.0.0.0', port=5000,
          connection_limit=500,  # Increase from default 100
          cleanup_interval=10,   # More frequent cleanup
          channel_timeout=60,    # Shorter timeout for inactive connections
          max_request_header_size=262144,  # 256KB header limit
          max_request_body_size=10485760,   # 10MB body limit
          threads=4)             # Use multiple worker threads
