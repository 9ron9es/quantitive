# System Map - Complete Architecture

## 🗺️ System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    QUANTITIVE TRADING PLATFORM                   │
└─────────────────────────────────────────────────────────────────┘

┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│   RUN.PY     │────────►│   APP.PY     │────────►│  DATABASE    │
│  Entry Point│         │  Web Server  │         │  SQLite/Post │
└──────────────┘         └──────────────┘         └──────────────┘
      │                        │                        │
      │                        │                        │
      ├────────────────────────┼────────────────────────┤
      │                        │                        │
      ▼                        ▼                        ▼
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│ MAIN_SCOUT   │         │ DATA STREAMS │         │   MODELS     │
│ Trading Loop │         │  Collectors  │         │  ML Models   │
└──────────────┘         └──────────────┘         └──────────────┘
      │                        │                        │
      │                        │                        │
      └────────────────────────┴────────────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │ UNIFIED SIGNALS  │
                    │    GENERATOR     │
                    └──────────────────┘
```

---

## 📁 File Structure & Pipeline Map

### **Entry Point Layer**

#### `run.py` - Main Entry Point
**What it does:**
- Starts all system components
- Manages processes (web, trading, data)
- Handles graceful shutdown
- GPU configuration

**How it works:**
```
run.py all
  ├─► start_web_server() → app.py
  ├─► start_trading_engine() → main_scout.py
  └─► start_data_worker() → data_aggregator.py
```

**Commands:**
- `python run.py all` - Start everything
- `python run.py all --gpu` - Enable GPU
- `python run.py web` - Just web server
- `python run.py trading` - Just trading engine

---

### **Web Application Layer**

#### `app.py` - Flask Web Application (2600+ lines)
**What it does:**
- Serves web dashboard
- Provides REST API endpoints
- Manages user sessions
- Displays trading data
- Controls trading system

**Key Components:**
- **Routes**: 50+ API endpoints
- **Dashboard**: Real-time trading interface
- **Authentication**: Login/logout system
- **Data Display**: Trades, signals, account info

**How it works:**
```
User Request → Flask Route → Business Logic → Database/JSON → JSON Response
```

**Main Endpoints:**
- `/` - Landing page
- `/dashboard` - Main trading dashboard
- `/api/v1/signals` - Get trading signals
- `/api/scout-data` - Scout trade data
- `/api/tjr-liquidity` - Liquidity analysis
- `/login` - User authentication

**Data Sources:**
- Reads from: `trades.json`, `account_state.json`, `scout_trades.json`
- Reads from: Database (`data/trading.db`)
- Reads from: CSV files (`crypto.csv`, `forex.csv`, `stocks.csv`)

---

### **Trading Engine Layer**

#### `main_scout.py` - Main Trading Loop
**What it does:**
- Runs continuous trading cycle
- Generates trading signals
- Manages scout trades
- Executes full trades
- Trains ML models

**How it works:**
```
1. Initialize UnifiedSignalGenerator
2. Load trading settings
3. Loop forever:
   ├─► Get latest prices
   ├─► Monitor existing scout trades
   ├─► Generate new signals
   ├─► Execute scout trades
   ├─► Train ML models (hourly)
   └─► Wait for next cycle
```

**Dependencies:**
- `unified_signal_generator.py` - Signal generation
- `data_aggregator.py` - Market data
- `scout_backtest.py` - ML model training

**Output:**
- Writes to: `scout_trades.json`
- Writes to: `trades.json`
- Writes to: `account_state.json`

---

### **Signal Generation Layer**

#### `unified_signal_generator.py` - Unified Signal Generator
**What it does:**
- Combines multiple analysis methods
- Generates buy/sell signals
- Manages scout trades
- Confirms signals via scout mode

**Signal Components:**
1. **CRT Analysis** (25% weight) - Context, Range, Trend
2. **Liquidity Analysis** (25% weight) - Liquidity pools
3. **Order Blocks** (20% weight) - Institutional orders
4. **ML Predictions** (30% weight) - Machine learning
5. **Liquidity Sweeps** (bonus) - Sweep detection

**How it works:**
```
Market Data → Multi-Factor Analysis → Combined Score → Signal Decision
                                                          │
                                                          ▼
                                              Scout Trade (if score > threshold)
                                                          │
                                                          ▼
                                              Monitor → Confirm → Full Trade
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

### **Data Collection Layer**

#### `data_aggregator.py` - Data Aggregator
**What it does:**
- Gets latest prices from database
- Gets historical data for analysis
- Falls back to CSV files if database empty
- Organizes data by asset type

**Functions:**
- `get_latest_prices()` - Current prices (crypto, forex, stocks)
- `get_historical_data()` - Historical data for analysis
- `run_data_collector()` - Data collection worker

**How it works:**
```
Database Query → Format Data → Return Dict
     │
     └─► Fallback to CSV if DB empty
```

**Dependencies:**
- `database.py` - Database access

---

#### `Binance.py` - Crypto Data Collector
**What it does:**
- Connects to Binance WebSocket
- Streams real-time crypto prices
- Saves to database and CSV

**How it works:**
```
Binance WebSocket → Price Updates → Database + crypto.csv
```

---

#### `forex_data.py` - Forex Data Collector
**What it does:**
- Fetches forex rates from API
- Saves to database and CSV
- Updates every 15 seconds

**How it works:**
```
Forex API → Rate Updates → Database + forex.csv
```

---

#### `yahoo_finance.py` - Stock Data Collector
**What it does:**
- Fetches stock prices from Yahoo Finance
- Saves to database and CSV
- Respects market hours

**How it works:**
```
Yahoo Finance API → Stock Prices → Database + stocks.csv
```

---

### **Analysis Layer**

#### `crt.py` - CRT Trading System
**What it does:**
- Analyzes Context, Range, Trend
- Multi-timeframe analysis
- Identifies market structure

**How it works:**
```
Price Data → Multi-Timeframe Analysis → Context/Range/Trend → Score
```

---

#### `tjr_liquidity.py` - TJR Liquidity Analysis
**What it does:**
- Detects liquidity pools
- Identifies liquidity sweeps
- Analyzes order blocks

**How it works:**
```
Price Data → Liquidity Detection → Pool Analysis → Sweep Detection → Score
```

---

### **Machine Learning Layer**

#### `scout_backtest.py` - ML Model Training
**What it does:**
- Trains River ML models
- Saves models to `models/` directory
- Loads models for predictions

**How it works:**
```
Historical Data → Feature Engineering → Train Model → Save to models/*.pkl
```

**Model Files:**
- `models/crypto_model.pkl`
- `models/forex_model.pkl`
- `models/stocks_model.pkl`

**Dependencies:**
- `river` - Online learning library
- Historical data from CSV/database

---

### **Database Layer**

#### `database.py` - Database Manager
**What it does:**
- Manages SQLite database
- Stores trades, market data, settings
- Provides thread-safe access

**Tables:**
- `trades` - Trade records
- `crypto_data`, `forex_data`, `stocks_data` - Market data
- `settings` - System settings

**How it works:**
```
SQLite Connection → Query/Insert → Commit → Close
```

---

### **Configuration Layer**

#### `config.py` - Configuration
**What it does:**
- Loads environment variables
- Sets up Flask configuration
- Manages secrets and keys

#### `trading_settings.json` - Trading Settings
**What it does:**
- Configures trading parameters
- Risk management settings
- Signal thresholds

---

## 🔄 Complete Data Flow

### Signal Generation Pipeline

```
1. DATA COLLECTION
   ├─► Binance.py → crypto.csv + database
   ├─► forex_data.py → forex.csv + database
   └─► yahoo_finance.py → stocks.csv + database

2. DATA AGGREGATION
   └─► data_aggregator.py → get_latest_prices() → Unified format

3. SIGNAL GENERATION
   └─► unified_signal_generator.py
       ├─► CRT Analysis (crt.py)
       ├─► Liquidity Analysis (tjr_liquidity.py)
       ├─► Order Blocks (tjr_liquidity.py)
       ├─► ML Predictions (scout_backtest.py)
       └─► Combine Scores → Signal

4. SCOUT TRADE
   └─► Execute small test trade → Monitor → Confirm/Reject

5. FULL TRADE
   └─► Execute full trade if confirmed → Update account_state.json
```

### Web Dashboard Pipeline

```
1. USER REQUEST
   └─► Browser → app.py route

2. DATA FETCHING
   ├─► Read from database (database.py)
   ├─► Read from JSON files (trades.json, etc.)
   └─► Read from CSV files (crypto.csv, etc.)

3. PROCESSING
   └─► Format data → JSON response

4. DISPLAY
   └─► Frontend JavaScript → Update UI
```

---

## 📊 Component Interaction Map

```
┌─────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                        │
│  (Browser) → app.py → Templates → JavaScript → Display     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      WEB SERVER (app.py)                    │
│  Routes → Business Logic → Data Access → JSON Response     │
└─────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│  DATABASE    │    │  JSON FILES  │    │  CSV FILES   │
│  trading.db  │    │ trades.json  │    │ crypto.csv   │
└──────────────┘    │ account.json │    │ forex.csv    │
                     │ scout.json   │    │ stocks.csv   │
                     └──────────────┘    └──────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   TRADING ENGINE (main_scout.py)            │
│  Loop → Get Prices → Generate Signals → Execute Trades      │
└─────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   UNIFIED    │    │   DATA       │    │     ML       │
│   SIGNALS    │    │ AGGREGATOR   │    │   MODELS     │
└──────────────┘    └──────────────┘    └──────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│     CRT      │    │   LIQUIDITY  │    │   SCOUT      │
│   ANALYSIS   │    │   ANALYSIS   │    │  BACKTEST    │
└──────────────┘    └──────────────┘    └──────────────┘
```

---

## 🔗 Key File Relationships

### Core Pipeline Files

| File | Purpose | Reads From | Writes To | Used By |
|------|---------|------------|-----------|---------|
| `run.py` | Entry point | - | - | User |
| `app.py` | Web server | DB, JSON, CSV | JSON | Browser |
| `main_scout.py` | Trading loop | unified_signal_generator | JSON | run.py |
| `unified_signal_generator.py` | Signal gen | crt, tjr, data_aggregator | scout_trades.json | main_scout.py |
| `data_aggregator.py` | Data access | database.py, CSV | - | unified_signal_generator |
| `database.py` | DB manager | SQLite file | SQLite file | data_aggregator, app.py |
| `crt.py` | CRT analysis | Price data | - | unified_signal_generator |
| `tjr_liquidity.py` | Liquidity | Price data | - | unified_signal_generator |
| `scout_backtest.py` | ML training | CSV, sentiment | models/*.pkl | unified_signal_generator |
| `Binance.py` | Crypto data | Binance API | crypto.csv, DB | app.py (thread) |
| `forex_data.py` | Forex data | Forex API | forex.csv, DB | app.py (thread) |
| `yahoo_finance.py` | Stock data | Yahoo API | stocks.csv, DB | app.py (thread) |

---

## 🚀 Execution Flow

### Starting the System

```
1. User runs: python run.py all
   │
   ├─► Process 1: start_web_server()
   │   └─► app.py runs on port 5000
   │       ├─► Serves web pages
   │       ├─► Handles API requests
   │       └─► Manages data streams (threads)
   │
   ├─► Process 2: start_trading_engine()
   │   └─► main_scout.py runs
   │       └─► enhanced_main_loop_with_scout()
   │           ├─► Initialize UnifiedSignalGenerator
   │           ├─► Load ML models
   │           └─► Start trading cycle loop
   │
   └─► Process 3: start_data_worker()
       └─► data_aggregator.py (optional)
```

### Trading Cycle (Every 60 seconds)

```
1. Get Latest Prices
   └─► data_aggregator.get_latest_prices()
       └─► Query database or read CSV

2. Monitor Scout Trades
   └─► unified_generator.monitor_scout_trades()
       ├─► Check profit/loss
       ├─► Confirm if profit reached
       └─► Remove if failed/timed out

3. Generate New Signals
   └─► For each symbol:
       ├─► Get historical data
       ├─► Run CRT analysis
       ├─► Run liquidity analysis
       ├─► Run ML prediction
       ├─► Combine scores
       └─► Execute scout if score > threshold

4. Train ML Models (Hourly)
   └─► scout_backtest.train_model_from_data()
       └─► Save to models/*.pkl
```

### Web Request Flow

```
1. User visits /dashboard
   └─► app.py: dashboard_page()
       └─► TradingDashboard.get_dashboard_data()
           ├─► Read account_state.json
           ├─► Read trades.json
           ├─► Read scout_trades.json
           ├─► Read CSV files
           └─► Return JSON to template

2. JavaScript polls /api/scout-data
   └─► app.py: api_scout_data()
       └─► unified_generator.scout_trades
           └─► Return active scouts + confirmed signals

3. User starts data stream
   └─► app.py: api_start_data_stream()
       └─► Start thread: Binance.py / forex_data.py / yahoo_finance.py
```

---

## 📦 Data Storage Map

### File-Based Storage (Legacy)

```
Root Directory:
├─► trades.json - Open trades
├─► trade_history.json - Closed trades
├─► account_state.json - Account balance, P&L
├─► scout_trades.json - Active scout trades
├─► trading_settings.json - Trading configuration
├─► crypto.csv - Crypto price data
├─► forex.csv - Forex rate data
└─► stocks.csv - Stock price data
```

### Database Storage (Current)

```
data/trading.db:
├─► trades table - All trades
├─► crypto_data table - Crypto market data
├─► forex_data table - Forex market data
├─► stocks_data table - Stock market data
└─► settings table - System settings
```

### Model Storage

```
models/:
├─► crypto_model.pkl - Trained crypto ML model
├─► forex_model.pkl - Trained forex ML model
└─► stocks_model.pkl - Trained stocks ML model
```

---

## 🔧 Configuration Files

| File | Purpose | Location |
|------|---------|----------|
| `config.py` | Flask configuration | Root |
| `trading_settings.json` | Trading parameters | Root |
| `.env` | Environment variables | Root (create) |
| `requirements.txt` | Python dependencies | Root |
| `alembic.ini` | Database migrations | Root |

---

## 🎯 Quick Reference

### Main Entry Points
- **`run.py`** - Start the system
- **`app.py`** - Web interface
- **`main_scout.py`** - Trading engine

### Core Logic
- **`unified_signal_generator.py`** - Signal generation
- **`data_aggregator.py`** - Data access
- **`database.py`** - Database operations

### Analysis
- **`crt.py`** - CRT analysis
- **`tjr_liquidity.py`** - Liquidity analysis
- **`scout_backtest.py`** - ML models

### Data Collection
- **`Binance.py`** - Crypto data
- **`forex_data.py`** - Forex data
- **`yahoo_finance.py`** - Stock data

---

**This map shows how all components work together in the trading system!**

