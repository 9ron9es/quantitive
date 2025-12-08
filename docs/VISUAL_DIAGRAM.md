# Visual System Diagram

## 🎨 Complete System Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER INTERFACE                               │
│                    (Browser → http://localhost:5000)                 │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          RUN.PY                                     │
│                    (Entry Point - Starts Everything)                │
│                                                                      │
│  python run.py all                                                  │
│    ├─► --gpu (optional GPU acceleration)                            │
│    └─► --cpu (force CPU mode)                                        │
└─────────────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   APP.PY     │    │ MAIN_SCOUT   │    │ DATA WORKER  │
│  Web Server  │    │ Trading Loop │    │  (Optional)   │
│  Port 5000   │    │              │    │              │
└──────────────┘    └──────────────┘    └──────────────┘
         │                    │                    │
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      DATA COLLECTION LAYER                          │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  BINANCE.PY  │  │FOREX_DATA.PY │  │YAHOO_FINANCE │              │
│  │  Crypto WS   │  │  Forex API   │  │  Stock API   │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│         │                │                │                       │
│         └────────────────┴────────────────┘                       │
│                            │                                        │
│                            ▼                                        │
│              ┌──────────────────────────┐                         │
│              │   DATA_AGGREGATOR.PY      │                         │
│              │  (Gets Latest Prices)      │                         │
│              └──────────────────────────┘                         │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SIGNAL GENERATION LAYER                          │
│                                                                      │
│              ┌──────────────────────────────┐                      │
│              │ UNIFIED_SIGNAL_GENERATOR.PY   │                      │
│              │  (Combines All Signals)       │                      │
│              └──────────────────────────────┘                      │
│                            │                                        │
│         ┌──────────────────┼──────────────────┐                    │
│         │                  │                  │                    │
│         ▼                  ▼                  ▼                    │
│  ┌──────────┐      ┌──────────┐      ┌──────────┐                 │
│  │ CRT.PY   │      │TJR_LIQUID │      │SCOUT_BT  │                 │
│  │ Analysis │      │ Analysis  │      │ ML Model │                 │
│  └──────────┘      └──────────┘      └──────────┘                 │
│         │                  │                  │                    │
│         └──────────────────┴──────────────────┘                    │
│                            │                                        │
│                            ▼                                        │
│                    Combined Score → Signal                           │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      TRADING EXECUTION LAYER                         │
│                                                                      │
│  1. Generate Signal                                                 │
│     └─► Score > Threshold?                                          │
│         │                                                            │
│         ├─► YES → Execute Scout Trade ($10 test)                    │
│         │     │                                                      │
│         │     └─► Monitor → Profit Reached?                         │
│         │           │                                                │
│         │           ├─► YES → Confirm Signal                         │
│         │           │     └─► Execute Full Trade                    │
│         │           │                                                │
│         │           └─► NO → Wait or Remove if Failed               │
│         │                                                            │
│         └─► NO → Skip (score too low)                                │
│                                                                      │
│  2. Update Files                                                     │
│     ├─► scout_trades.json (active scouts)                           │
│     ├─► trades.json (full trades)                                   │
│     └─► account_state.json (balance, P&L)                            │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         DATA STORAGE                                 │
│                                                                      │
│  JSON Files (Root):              Database (data/):                   │
│  ├─► trades.json                ├─► trading.db                     │
│  ├─► trade_history.json          │   ├─► trades table                │
│  ├─► account_state.json          │   ├─► crypto_data table          │
│  ├─► scout_trades.json           │   ├─► forex_data table           │
│  └─► trading_settings.json       │   ├─► stocks_data table            │
│                                   │   └─► settings table              │
│  CSV Files (Root):               │                                    │
│  ├─► crypto.csv                  │  Models (models/):               │
│  ├─► forex.csv                   │  ├─► crypto_model.pkl             │
│  └─► stocks.csv                  │  ├─► forex_model.pkl              │
│                                   │  └─► stocks_model.pkl             │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Signal Generation Flow (Detailed)

```
Market Data Input
    │
    ├─► Get Historical Data (96 hours)
    │   └─► data_aggregator.get_historical_data()
    │
    ├─► CRT Analysis (25% weight)
    │   └─► crt.py
    │       ├─► Multi-timeframe resampling
    │       ├─► Context analysis
    │       ├─► Range identification
    │       └─► Trend detection
    │
    ├─► Liquidity Analysis (25% weight)
    │   └─► tjr_liquidity.py
    │       ├─► Detect liquidity pools
    │       ├─► Find order blocks
    │       ├─► Detect sweeps
    │       └─► Calculate bias
    │
    ├─► ML Prediction (30% weight)
    │   └─► scout_backtest.py
    │       ├─► Load model from models/*.pkl
    │       ├─► Extract features (RSI, MACD, etc.)
    │       └─► Predict + confidence
    │
    └─► Combine Scores
        └─► Weighted average
            │
            ▼
    Combined Score
        │
        ├─► Score >= Threshold?
        │   │
        │   ├─► YES → Generate Signal
        │   │   ├─► Calculate Entry, TP, SL
        │   │   └─► Execute Scout Trade
        │   │
        │   └─► NO → Skip
        │
        └─► Return Signal Dict or None
```

---

## 📊 Component Interaction Map

```
┌──────────────────────────────────────────────────────────────┐
│                    EXTERNAL DATA SOURCES                     │
│  Binance API │ Forex API │ Yahoo Finance │ Sentiment API     │
└──────────────────────────────────────────────────────────────┘
         │              │              │              │
         ▼              ▼              ▼              ▼
┌──────────────────────────────────────────────────────────────┐
│                    DATA COLLECTORS                           │
│  Binance.py │ forex_data.py │ yahoo_finance.py │ sentiment   │
└──────────────────────────────────────────────────────────────┘
         │              │              │              │
         └──────────────┴──────────────┴──────────────┘
                        │
                        ▼
         ┌─────────────────────────┐
         │   DATA_AGGREGATOR.PY    │
         │  (Unified Data Access)   │
         └─────────────────────────┘
                        │
         ┌──────────────┼──────────────┐
         │              │              │
         ▼              ▼              ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│  DATABASE    │ │  CSV FILES   │ │   MODELS     │
│  trading.db  │ │ crypto.csv   │ │ *.pkl files  │
│              │ │ forex.csv    │ │              │
│              │ │ stocks.csv  │ │              │
└──────────────┘ └──────────────┘ └──────────────┘
         │              │              │
         └──────────────┴──────────────┘
                        │
                        ▼
         ┌─────────────────────────┐
         │ UNIFIED_SIGNAL_GENERATOR│
         │   (Signal Generation)    │
         └─────────────────────────┘
                        │
         ┌──────────────┼──────────────┐
         │              │              │
         ▼              ▼              ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   CRT.PY     │ │TJR_LIQUIDITY │ │SCOUT_BACKTEST│
│   Analysis   │ │   Analysis   │ │  ML Models   │
└──────────────┘ └──────────────┘ └──────────────┘
         │              │              │
         └──────────────┴──────────────┘
                        │
                        ▼
         ┌─────────────────────────┐
         │    MAIN_SCOUT.PY        │
         │  (Trading Execution)    │
         └─────────────────────────┘
                        │
         ┌──────────────┼──────────────┐
         │              │              │
         ▼              ▼              ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│  SCOUT       │ │   FULL      │ │   ACCOUNT    │
│  TRADES      │ │   TRADES    │ │   STATE      │
│  scout.json  │ │ trades.json │ │ account.json │
└──────────────┘ └──────────────┘ └──────────────┘
         │              │              │
         └──────────────┴──────────────┘
                        │
                        ▼
         ┌─────────────────────────┐
         │      APP.PY             │
         │  (Web Display & API)    │
         └─────────────────────────┘
                        │
                        ▼
         ┌─────────────────────────┐
         │      USER BROWSER       │
         │  (Dashboard Display)    │
         └─────────────────────────┘
```

---

## 🎯 File Dependency Graph

```
run.py
  │
  ├─► app.py
  │   ├─► database.py
  │   ├─► unified_signal_generator.py
  │   ├─► Binance.py (thread)
  │   ├─► forex_data.py (thread)
  │   └─► yahoo_finance.py (thread)
  │
  ├─► main_scout.py
  │   ├─► unified_signal_generator.py
  │   │   ├─► crt.py
  │   │   ├─► tjr_liquidity.py
  │   │   ├─► data_aggregator.py
  │   │   │   └─► database.py
  │   │   └─► scout_backtest.py
  │   └─► data_aggregator.py
  │
  └─► data_aggregator.py
      └─► database.py
```

---

## 📁 Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    DATA COLLECTION                           │
│                                                              │
│  External APIs → Collectors → CSV + Database                 │
│                                                              │
│  Binance → Binance.py → crypto.csv + crypto_data table       │
│  Forex API → forex_data.py → forex.csv + forex_data table    │
│  Yahoo → yahoo_finance.py → stocks.csv + stocks_data table   │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    DATA ACCESS                               │
│                                                              │
│  data_aggregator.py                                         │
│    ├─► get_latest_prices() → Current prices                 │
│    └─► get_historical_data() → Historical data              │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    SIGNAL GENERATION                         │
│                                                              │
│  unified_signal_generator.py                                │
│    ├─► CRT score (25%)                                      │
│    ├─► Liquidity score (25%)                                │
│    ├─► Order blocks (20%)                                    │
│    ├─► ML score (30%)                                       │
│    └─► Combined → Signal Decision                            │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    TRADE EXECUTION                           │
│                                                              │
│  main_scout.py                                               │
│    ├─► Execute scout trade ($10)                             │
│    ├─► Monitor profit/loss                                   │
│    ├─► Confirm if profit reached                             │
│    └─► Execute full trade if confirmed                        │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    DATA STORAGE                              │
│                                                              │
│  JSON Files:              Database:                          │
│  ├─► scout_trades.json    ├─► trades                        │
│  ├─► trades.json          ├─► market data                   │
│  └─► account_state.json   └─► settings                      │
└─────────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    WEB DISPLAY                               │
│                                                              │
│  app.py → Reads data → Formats → JSON → Frontend → Display   │
└─────────────────────────────────────────────────────────────┘
```

---

**See [SYSTEM_MAP.md](SYSTEM_MAP.md) and [PIPELINES.md](PIPELINES.md) for complete details!**

