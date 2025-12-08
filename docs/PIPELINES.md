# Pipeline Documentation - How Everything Works

## 🎯 Overview

This document explains **exactly what each file does** and **how they work together** in the trading system.

---

## 📋 Table of Contents

1. [Entry Point Pipeline](#entry-point-pipeline)
2. [Web Application Pipeline](#web-application-pipeline)
3. [Trading Engine Pipeline](#trading-engine-pipeline)
4. [Signal Generation Pipeline](#signal-generation-pipeline)
5. [Data Collection Pipeline](#data-collection-pipeline)
6. [ML Training Pipeline](#ml-training-pipeline)
7. [File Interactions](#file-interactions)

---

## 🚀 Entry Point Pipeline

### `run.py` - System Launcher

**What it does:**
- Main entry point for the entire system
- Manages multiple processes
- Handles GPU configuration
- Provides command-line interface

**How it works:**
```python
python run.py all
  │
  ├─► start_web_server()
  │   └─► Imports app.py
  │       └─► Flask app runs on port 5000
  │
  ├─► start_trading_engine()
  │   └─► Imports main_scout.py
  │       └─► enhanced_main_loop_with_scout() runs forever
  │
  └─► start_data_worker()
      └─► Imports data_aggregator.py
          └─► run_data_collector() (optional)
```

**Commands:**
- `python run.py all` - Start everything
- `python run.py all --gpu` - Enable GPU acceleration
- `python run.py web` - Just web server
- `python run.py trading` - Just trading engine
- `python run.py data_worker` - Just data collector

**Dependencies:**
- `app.py` - Web server
- `main_scout.py` - Trading engine
- `data_aggregator.py` - Data worker

---

## 🌐 Web Application Pipeline

### `app.py` - Flask Web Application

**What it does:**
- Serves web pages (HTML templates)
- Provides REST API endpoints
- Manages user authentication
- Displays trading data
- Controls trading system

**Main Components:**

#### 1. **Web Pages (Routes)**
```
/ → Landing page
/login → Login form
/dashboard → Trading dashboard
/scout → Scout trades page
/tjr → Liquidity analysis page
/trades → Trades history page
```

#### 2. **API Endpoints**
```
GET  /api/v1/signals → Get trading signals
GET  /api/scout-data → Get scout trade data
GET  /api/tjr-liquidity → Get liquidity analysis
POST /api/start-trading → Start trading engine
POST /api/stop-trading → Stop trading engine
POST /api/start-data-stream → Start data collection
```

#### 3. **Data Flow**
```
User Request
    ↓
Flask Route Handler
    ↓
Business Logic (TradingDashboard class)
    ↓
Data Sources:
  ├─► database.py → SQLite queries
  ├─► JSON files → trades.json, account_state.json
  └─► CSV files → crypto.csv, forex.csv, stocks.csv
    ↓
Format Data → JSON Response
    ↓
Frontend JavaScript → Update UI
```

#### 4. **Thread Management**
- Manages data collection threads:
  - `Binance.py` - Crypto stream
  - `forex_data.py` - Forex stream
  - `yahoo_finance.py` - Stock stream
  - `sentiment_analysis.py` - Sentiment stream

**Key Classes:**
- `TradingDashboard` - Loads and caches dashboard data
- `ScoutHistoryTracker` - Tracks scout trade history

**Files it reads:**
- `trades.json` - Open trades
- `trade_history.json` - Closed trades
- `account_state.json` - Account balance
- `scout_trades.json` - Scout trades
- `crypto.csv`, `forex.csv`, `stocks.csv` - Market data
- `data/trading.db` - Database

**Files it writes:**
- Updates JSON files when trades change
- Writes to database via `database.py`

---

## 🤖 Trading Engine Pipeline

### `main_scout.py` - Main Trading Loop

**What it does:**
- Runs continuous trading cycle
- Generates and executes trades
- Manages scout trades
- Trains ML models

**Execution Flow:**
```
1. INITIALIZATION
   ├─► Create UnifiedSignalGenerator
   ├─► Load scout trades from file
   └─► Load trading settings

2. MAIN LOOP (runs forever, every 60 seconds)
   │
   ├─► Get Latest Prices
   │   └─► data_aggregator.get_latest_prices()
   │
   ├─► Monitor Scout Trades
   │   └─► unified_generator.monitor_scout_trades()
   │       ├─► Check profit/loss for each scout
   │       ├─► Confirm if profit threshold reached
   │       └─► Remove if failed/timed out
   │
   ├─► Generate New Signals
   │   └─► For each asset type (crypto, forex, stocks):
   │       ├─► For each symbol:
   │       │   ├─► unified_generator.generate_unified_signal()
   │       │   │   ├─► Get historical data
   │       │   │   ├─► Run CRT analysis
   │       │   │   ├─► Run liquidity analysis
   │       │   │   ├─► Run ML prediction
   │       │   │   ├─► Combine scores
   │       │   │   └─► Return signal if score > threshold
   │       │   │
   │       │   └─► If signal generated:
   │       │       └─► Execute scout trade
   │       │           └─► unified_generator.execute_scout_trade()
   │
   ├─► Train ML Models (every hour)
   │   └─► train_ml_model_live()
   │       ├─► Load sentiment data
   │       ├─► Train model
   │       └─► Save to models/*.pkl
   │
   └─► Wait 60 seconds → Repeat
```

**Dependencies:**
- `unified_signal_generator.py` - Signal generation
- `data_aggregator.py` - Market data
- `scout_backtest.py` - ML training

**Files it reads:**
- `trading_settings.json` - Trading configuration
- `scout_trades.json` - Existing scout trades

**Files it writes:**
- `scout_trades.json` - New/updated scout trades
- `trades.json` - Full trades (when confirmed)
- `account_state.json` - Account updates
- `models/*.pkl` - Trained ML models

---

## 📊 Signal Generation Pipeline

### `unified_signal_generator.py` - Unified Signal Generator

**What it does:**
- Combines multiple analysis methods
- Generates buy/sell signals
- Manages scout trades
- Confirms signals

**Signal Generation Process:**
```
1. INPUT: asset_type, symbol, current_price
   │
   ├─► Get Historical Data
   │   └─► data_aggregator.get_historical_data()
   │       └─► Returns DataFrame with price history
   │
   ├─► Run CRT Analysis (25% weight)
   │   └─► crt.py → CRTTradingSystem
   │       ├─► Multi-timeframe analysis
   │       ├─► Context, Range, Trend
   │       └─► Returns: score, signal, context
   │
   ├─► Run Liquidity Analysis (25% weight)
   │   └─► tjr_liquidity.py → build_tjr_context()
   │       ├─► Detect liquidity pools
   │       ├─► Find order blocks
   │       ├─► Detect sweeps
   │       └─► Returns: score, signal, context
   │
   ├─► Run ML Prediction (30% weight)
   │   └─► Load ML model from models/*.pkl
   │       ├─► Extract features from data
   │       ├─► Run prediction
   │       └─► Returns: score, signal, confidence
   │
   ├─► Combine Scores
   │   └─► Weighted average:
   │       combined_score = (
   │           crt_score * 0.25 +
   │           liquidity_score * 0.25 +
   │           order_block_score * 0.20 +
   │           ml_score * 0.30 +
   │           sweep_score (bonus)
   │       )
   │
   └─► DECISION
       ├─► If combined_score >= threshold:
       │   └─► Return signal dict with:
       │       ├─► signal: 'BUY' or 'SELL'
       │       ├─► entry_price, tp_price, sl_price
       │       ├─► combined_score
       │       └─► component_scores
       │
       └─► Else:
           └─► Return None (no signal)
```

**Scout Trade Management:**
```
1. Execute Scout Trade
   └─► execute_scout_trade(signal)
       ├─► Create scout trade dict
       ├─► Add to scout_trades dict
       └─► Save to scout_trades.json

2. Monitor Scout Trades
   └─► monitor_scout_trades(prices)
       ├─► For each active scout:
       │   ├─► Get current price
       │   ├─► Calculate profit/loss
       │   ├─► Check if hit TP (take profit)
       │   ├─► Check if hit SL (stop loss)
       │   │
       │   ├─► If profit >= threshold:
       │   │   └─► Confirm signal
       │   │       ├─► Add to confirmed_signals
       │   │       └─► Remove from scout_trades
       │   │
       │   └─► If hit SL or timeout:
       │       └─► Remove from scout_trades
       │
       └─► Return list of confirmed signals
```

**Dependencies:**
- `crt.py` - CRT analysis
- `tjr_liquidity.py` - Liquidity analysis
- `data_aggregator.py` - Historical data
- `scout_backtest.py` - ML models

**Files:**
- Reads: `scout_trades.json`
- Writes: `scout_trades.json`

---

## 📥 Data Collection Pipeline

### `data_aggregator.py` - Data Aggregator

**What it does:**
- Gets latest prices from database
- Gets historical data for analysis
- Falls back to CSV if database empty
- Organizes data by asset type

**Functions:**

#### `get_latest_prices(asset_type=None)`
```
1. Try Database First
   └─► database.get_latest_price()
       ├─► Query crypto_data table
       ├─► Query forex_data table
       └─► Query stocks_data table

2. Fallback to CSV
   └─► If database empty:
       ├─► Read crypto.csv
       ├─► Read forex.csv
       └─► Read stocks.csv

3. Format Data
   └─► Return dict:
       {
         'crypto': [{symbol, price, volume, timestamp, ...}],
         'forex': [{pair, rate, volume, timestamp, ...}],
         'stocks': [{ticker, close, volume, timestamp, ...}]
       }
```

#### `get_historical_data(asset_type, symbol, lookback_hours=72)`
```
1. Calculate Time Range
   └─► end_time = now
   └─► start_time = now - lookback_hours

2. Query Database
   └─► database.get_market_data()
       └─► Returns list of records

3. Convert to DataFrame
   └─► pd.DataFrame(data)
   └─► Set timestamp as index
   └─► Return DataFrame
```

**Dependencies:**
- `database.py` - Database access

---

### `Binance.py` - Crypto Data Collector

**What it does:**
- Connects to Binance WebSocket
- Streams real-time crypto prices
- Saves to database and CSV

**How it works:**
```
1. Connect to Binance
   └─► ThreadedWebsocketManager(api_key, api_secret)

2. Subscribe to Streams
   └─► Multiple symbols (BTCUSDT, ETHUSDT, etc.)

3. On Price Update
   └─► handle_msg(msg)
       ├─► Extract: open, high, low, close, volume
       ├─► Save to database
       │   └─► database.save_market_data()
       └─► Append to crypto.csv
```

**Files:**
- Writes: `crypto.csv`
- Writes: Database `crypto_data` table

---

### `forex_data.py` - Forex Data Collector

**What it does:**
- Fetches forex rates from API
- Saves to database and CSV
- Updates every 15 seconds

**How it works:**
```
1. Fetch Rates
   └─► fetch_forex_rates()
       └─► API call → Get EURUSD, GBPUSD, etc.

2. Save Data
   ├─► Save to CSV
   │   └─► save_forex_data() → forex.csv
   └─► Save to Database
       └─► database.save_market_data()
```

**Files:**
- Writes: `forex.csv`
- Writes: Database `forex_data` table

---

### `yahoo_finance.py` - Stock Data Collector

**What it does:**
- Fetches stock prices from Yahoo Finance
- Saves to database and CSV
- Respects market hours

**How it works:**
```
1. Check Market Hours
   └─► is_market_open()
       └─► Skip if market closed (except gold)

2. Fetch Prices
   └─► yfinance.download()
       └─► Get AAPL, GOOGL, MSFT, etc.

3. Save Data
   ├─► Save to CSV
   │   └─► save_stock_data() → stocks.csv
   └─► Save to Database
       └─► database.save_market_data()
```

**Files:**
- Writes: `stocks.csv`
- Writes: Database `stocks_data` table

---

## 🧠 ML Training Pipeline

### `scout_backtest.py` - ML Model Training

**What it does:**
- Trains River ML models (online learning)
- Saves models to `models/` directory
- Loads models for predictions

**Training Process:**
```
1. Load Data
   └─► load_data(asset_type, full_history=True)
       ├─► Read CSV file (crypto.csv, forex.csv, stocks.csv)
       └─► Return DataFrame

2. Feature Engineering
   └─► apply_ta(df, asset_type)
       ├─► Calculate RSI, MACD, SMA, EMA
       ├─► Calculate ADX, ATR, OBV, CMF
       └─► Add sentiment score

3. Create Target
   └─► target = (next_price > current_price) ? 1 : 0

4. Train Model
   └─► River LogisticRegression
       ├─► StandardScaler (normalize features)
       ├─► LogisticRegression (online learning)
       └─► model.learn_one(features, target) for each row

5. Save Model
   └─► save_model(model, feature_columns, asset_type)
       └─► Pickle to models/{asset_type}_model.pkl
```

**Model Loading:**
```
1. Check File Exists
   └─► models/{asset_type}_model.pkl

2. Check Age
   └─► If older than 7 days → Retrain

3. Load Model
   └─► pickle.load() → model, feature_columns

4. Return
   └─► (model, feature_columns) or (None, [])
```

**Model Prediction:**
```
1. Extract Features
   └─► Get RSI, MACD, etc. from current data

2. Normalize
   └─► Use StandardScaler from model

3. Predict
   └─► model.predict_one(features)
       └─► Returns: 0 (SELL) or 1 (BUY)

4. Get Probability
   └─► model.predict_proba_one(features)
       └─► Returns: confidence score
```

**Files:**
- Reads: `crypto.csv`, `forex.csv`, `stocks.csv`
- Reads: `sentiment.csv` (if available)
- Writes: `models/crypto_model.pkl`
- Writes: `models/forex_model.pkl`
- Writes: `models/stocks_model.pkl`

---

## 🔄 File Interactions

### Data Flow Between Files

```
┌─────────────────────────────────────────────────────────┐
│                    DATA COLLECTION                      │
│  Binance.py → crypto.csv + database.crypto_data        │
│  forex_data.py → forex.csv + database.forex_data       │
│  yahoo_finance.py → stocks.csv + database.stocks_data  │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                   DATA AGGREGATION                      │
│  data_aggregator.py                                      │
│    ├─► get_latest_prices() → Reads DB/CSV               │
│    └─► get_historical_data() → Reads DB                 │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                  SIGNAL GENERATION                       │
│  unified_signal_generator.py                             │
│    ├─► Uses data_aggregator for prices                  │
│    ├─► Uses crt.py for CRT analysis                     │
│    ├─► Uses tjr_liquidity.py for liquidity              │
│    └─► Uses scout_backtest.py for ML                    │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                    TRADING ENGINE                        │
│  main_scout.py                                           │
│    ├─► Uses unified_signal_generator                    │
│    ├─► Writes scout_trades.json                         │
│    └─► Writes trades.json, account_state.json           │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                      WEB SERVER                          │
│  app.py                                                  │
│    ├─► Reads JSON files (trades, account, scouts)       │
│    ├─► Reads CSV files (crypto, forex, stocks)          │
│    ├─► Reads database via database.py                   │
│    └─► Displays data to user                            │
└─────────────────────────────────────────────────────────┘
```

---

## 📝 Key File Descriptions

### Core Files

| File | Lines | Purpose | Key Functions |
|------|-------|---------|---------------|
| `run.py` | 149 | Entry point | `start_all()`, `main()` |
| `app.py` | 2600+ | Web server | Routes, API endpoints, dashboard |
| `main_scout.py` | 280 | Trading loop | `enhanced_main_loop_with_scout()` |
| `unified_signal_generator.py` | 850+ | Signal gen | `generate_unified_signal()`, `monitor_scout_trades()` |
| `data_aggregator.py` | 220 | Data access | `get_latest_prices()`, `get_historical_data()` |
| `database.py` | 440 | DB manager | `create_trade()`, `get_market_data()`, `save_market_data()` |

### Analysis Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `crt.py` | CRT analysis | Multi-timeframe structure analysis |
| `tjr_liquidity.py` | Liquidity | `build_tjr_context()`, pool detection, sweeps |
| `scout_backtest.py` | ML training | `train_model_from_data()`, `load_model()`, `save_model()` |

### Data Collection Files

| File | Purpose | Key Functions |
|------|---------|---------------|
| `Binance.py` | Crypto data | `start_binance_stream()`, WebSocket handler |
| `forex_data.py` | Forex data | `run_forex_stream()`, `fetch_forex_rates()` |
| `yahoo_finance.py` | Stock data | `run_stocks_stream()`, `fetch_latest_data()` |

---

## 🎯 Quick Reference: What Does What

### Starting the System
- **`run.py`** → Starts everything

### Web Interface
- **`app.py`** → Serves web pages and API

### Trading Logic
- **`main_scout.py`** → Main trading loop
- **`unified_signal_generator.py`** → Generates signals

### Data
- **`data_aggregator.py`** → Gets prices/data
- **`database.py`** → Database operations
- **`Binance.py`** → Crypto prices
- **`forex_data.py`** → Forex rates
- **`yahoo_finance.py`** → Stock prices

### Analysis
- **`crt.py`** → CRT analysis
- **`tjr_liquidity.py`** → Liquidity analysis
- **`scout_backtest.py`** → ML models

---

**This explains how every file works and how they connect!**

