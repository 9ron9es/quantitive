# Quick Reference Guide

## 🎯 What Each File Does (One-Liner)

### Entry Points
- **`run.py`** - Starts everything (web + trading + data)
- **`app.py`** - Web server and API (2600+ lines)
- **`main_scout.py`** - Trading engine main loop

### Signal Generation
- **`unified_signal_generator.py`** - Combines all signals (CRT + Liquidity + ML)
- **`crt.py`** - Context, Range, Trend analysis
- **`tjr_liquidity.py`** - Liquidity pools and sweeps
- **`scout_backtest.py`** - ML model training and prediction

### Data
- **`data_aggregator.py`** - Gets prices from DB/CSV
- **`database.py`** - SQLite database manager
- **`Binance.py`** - Crypto price stream
- **`forex_data.py`** - Forex rate stream
- **`yahoo_finance.py`** - Stock price stream

### Configuration
- **`config.py`** - Flask configuration
- **`trading_settings.json`** - Trading parameters

---

## 🔄 How They Connect

```
run.py
  ├─► app.py (web server)
  │   ├─► Reads: trades.json, account_state.json, CSV files
  │   ├─► Starts threads: Binance.py, forex_data.py, yahoo_finance.py
  │   └─► Uses: database.py, unified_signal_generator.py
  │
  ├─► main_scout.py (trading engine)
  │   ├─► Uses: unified_signal_generator.py
  │   ├─► Uses: data_aggregator.py
  │   └─► Writes: scout_trades.json, trades.json, account_state.json
  │
  └─► data_aggregator.py (data worker)
      └─► Uses: database.py
```

---

## 📁 Data Files

### JSON Files (Root)
- `trades.json` - Open trades
- `trade_history.json` - Closed trades
- `account_state.json` - Account balance, P&L
- `scout_trades.json` - Active scout trades
- `trading_settings.json` - Trading config

### CSV Files (Root)
- `crypto.csv` - Crypto price data
- `forex.csv` - Forex rate data
- `stocks.csv` - Stock price data

### Database
- `data/trading.db` - SQLite database
  - `trades` table
  - `crypto_data`, `forex_data`, `stocks_data` tables
  - `settings` table

### Models
- `models/crypto_model.pkl` - Crypto ML model
- `models/forex_model.pkl` - Forex ML model
- `models/stocks_model.pkl` - Stocks ML model

---

## 🚀 Common Commands

```bash
# Start everything
python run.py all

# Start with GPU
python run.py all --gpu

# Just web server
python run.py web

# Just trading engine
python run.py trading

# Check models and GPU
python check_models.py

# Setup database
python simple_commercial_setup.py

# Fix admin login
python fix_admin_login.py
```

---

## 🔗 Key Endpoints

- `/` - Landing page
- `/dashboard` - Trading dashboard
- `/api/v1/signals` - Get trading signals
- `/api/scout-data` - Get scout trades
- `/api/tjr-liquidity` - Get liquidity analysis

---

**See [PIPELINES.md](PIPELINES.md) for detailed explanations!**

