# Master Documentation Index

## 🎯 Start Here

### Essential Reading (Read First!)
1. **[SYSTEM_MAP.md](SYSTEM_MAP.md)** - Complete system architecture, file map, and component relationships
2. **[PIPELINES.md](PIPELINES.md)** - Detailed explanation of what each file does and how they work together
3. **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** - Quick one-liners for each file

---

## 📚 Documentation Categories

### 🗺️ System Understanding
- **[SYSTEM_MAP.md](SYSTEM_MAP.md)** - Visual system map and architecture
- **[PIPELINES.md](PIPELINES.md)** - How each pipeline works
- **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** - Quick file reference
- **[architecture/overview.md](architecture/overview.md)** - Technical architecture

### 🚀 Getting Started
- **[QUICK_SETUP.md](QUICK_SETUP.md)** - Quick setup for new PC
- **[deployment/setup.md](deployment/setup.md)** - Complete deployment guide
- **[README.md](README.md)** - Main documentation index

### 🔧 Configuration & Setup
- **[MODELS_LOCATION.md](MODELS_LOCATION.md)** - Where models are stored
- **[GPU_SETUP_GUIDE.md](GPU_SETUP_GUIDE.md)** - GPU acceleration
- **[RUN_DATA_STREAMS.md](RUN_DATA_STREAMS.md)** - Data stream management

### 📊 API Documentation
- **[api/overview.md](api/overview.md)** - Complete API reference
- **[api/trading-api.md](api/trading-api.md)** - Trading API endpoints
- **[api/authentication.md](api/authentication.md)** - Authentication

### 🏗️ Architecture Details
- **[architecture/overview.md](architecture/overview.md)** - System architecture
- **[frontend/architecture.md](frontend/architecture.md)** - Frontend structure
- **[database/schema.md](database/schema.md)** - Database schema

### 🐛 Troubleshooting & Fixes
- **[FIXES_APPLIED.md](FIXES_APPLIED.md)** - All fixes applied
- **[FIX_BINANCE_IMPORT.md](FIX_BINANCE_IMPORT.md)** - Binance fixes
- **[FIX_WEB_APP_ZEROS.md](FIX_WEB_APP_ZEROS.md)** - Web app fixes
- **[SIGNALS_FIX_SUMMARY.md](SIGNALS_FIX_SUMMARY.md)** - Signal fixes

### 📖 Feature Documentation
- **[UNIFIED_SIGNALS_README.md](UNIFIED_SIGNALS_README.md)** - Unified signals guide
- **[WEB_APP_INTEGRATION.md](WEB_APP_INTEGRATION.md)** - Web app integration
- **[PERFORMANCE_EXPECTATIONS.md](PERFORMANCE_EXPECTATIONS.md)** - Performance info

### 🔍 Analysis & Reports
- **[CODE_ANALYSIS_REPORT.md](CODE_ANALYSIS_REPORT.md)** - Complete code analysis
- **[CRITICAL_ISSUES_SUMMARY.md](CRITICAL_ISSUES_SUMMARY.md)** - Critical issues
- **[CODE_ANALYSIS.md](CODE_ANALYSIS.md)** - Code analysis
- **[CHANGELOG.md](CHANGELOG.md)** - Change log
- **[CHANGES_SUMMARY.md](CHANGES_SUMMARY.md)** - Changes summary

---

## 🗺️ System Map Quick View

```
┌─────────────────────────────────────────────────────────┐
│                    QUANTITIVE PLATFORM                   │
└─────────────────────────────────────────────────────────┘

Entry Point: run.py
  │
  ├─► Web Server: app.py
  │   └─► Serves dashboard, API, controls system
  │
  ├─► Trading Engine: main_scout.py
  │   └─► Generates signals, executes trades
  │
  └─► Data Worker: data_aggregator.py
      └─► Collects market data

Signal Generation: unified_signal_generator.py
  ├─► CRT Analysis: crt.py
  ├─► Liquidity: tjr_liquidity.py
  └─► ML Models: scout_backtest.py

Data Collection:
  ├─► Crypto: Binance.py
  ├─► Forex: forex_data.py
  └─► Stocks: yahoo_finance.py
```

**See [SYSTEM_MAP.md](SYSTEM_MAP.md) for complete map!**

---

## 📋 File Purpose Quick Reference

| File | Purpose | Key Function |
|------|---------|--------------|
| `run.py` | Entry point | Starts all components |
| `app.py` | Web server | Flask app, API, dashboard |
| `main_scout.py` | Trading loop | Continuous trading cycle |
| `unified_signal_generator.py` | Signal gen | Combines all signals |
| `data_aggregator.py` | Data access | Gets prices/data |
| `database.py` | DB manager | Database operations |
| `crt.py` | CRT analysis | Market structure |
| `tjr_liquidity.py` | Liquidity | Pools, sweeps, blocks |
| `scout_backtest.py` | ML training | Train/load models |
| `Binance.py` | Crypto data | Stream crypto prices |
| `forex_data.py` | Forex data | Stream forex rates |
| `yahoo_finance.py` | Stock data | Stream stock prices |

**See [PIPELINES.md](PIPELINES.md) for detailed explanations!**

---

## 🔄 Data Flow Summary

```
1. DATA COLLECTION
   Binance.py, forex_data.py, yahoo_finance.py
   → Write to CSV + Database

2. DATA AGGREGATION
   data_aggregator.py
   → Reads from Database/CSV
   → Returns formatted data

3. SIGNAL GENERATION
   unified_signal_generator.py
   → Uses: crt.py, tjr_liquidity.py, scout_backtest.py
   → Generates buy/sell signals

4. TRADING EXECUTION
   main_scout.py
   → Executes scout trades
   → Confirms signals
   → Executes full trades

5. WEB DISPLAY
   app.py
   → Reads data
   → Displays to user
```

**See [PIPELINES.md](PIPELINES.md) for complete flow!**

---

## 🎯 Common Tasks

### Setup
1. Read: [QUICK_SETUP.md](QUICK_SETUP.md)
2. Run: `python simple_commercial_setup.py`
3. Run: `python fix_admin_login.py`

### Understanding System
1. Read: [SYSTEM_MAP.md](SYSTEM_MAP.md)
2. Read: [PIPELINES.md](PIPELINES.md)
3. Read: [QUICK_REFERENCE.md](QUICK_REFERENCE.md)

### Configuration
1. Models: [MODELS_LOCATION.md](MODELS_LOCATION.md)
2. GPU: [GPU_SETUP_GUIDE.md](GPU_SETUP_GUIDE.md)
3. Settings: Edit `trading_settings.json`

### Troubleshooting
1. Check: [FIXES_APPLIED.md](FIXES_APPLIED.md)
2. Check: [FIX_WEB_APP_ZEROS.md](FIX_WEB_APP_ZEROS.md)
3. Check: [FIX_BINANCE_IMPORT.md](FIX_BINANCE_IMPORT.md)

---

**All documentation is organized in `docs/` folder!**

