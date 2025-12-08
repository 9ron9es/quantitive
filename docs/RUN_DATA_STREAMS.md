# How to Run Data Streams

## Direct Execution (Standalone)

You can run each data stream directly via Python:

### 1. Binance Crypto Stream

```bash
python Binance.py
```

**Requirements:**
- Binance API keys in `.env` file:
  - `binance_api=your_api_key`
  - `binance_secret=your_secret_key`
- Package: `binance-connector` (install with `pip install binance-connector`)

**What it does:**
- Connects to Binance WebSocket
- Streams real-time data for: BTCUSDT, ETHUSDT, BNBUSDT, XRPUSDT, LTCUSDT, ADAUSDT, SOLUSDT, DOGEUSDT
- Saves data to database (via `database.py`)
- Runs continuously until stopped (Ctrl+C)

### 2. Forex Data Stream

```bash
python forex_data.py
```

**Requirements:**
- No API keys needed (uses free Frankfurter.app API)
- Package: `requests`, `pandas`

**What it does:**
- Fetches forex rates every 15 seconds
- Pairs: EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, USD/CAD
- Saves to `forex.csv`
- Runs continuously until stopped (Ctrl+C)

### 3. Yahoo Finance Stock Stream

```bash
python yahoo_finance.py
```

**Requirements:**
- Package: `yfinance`, `pandas`
- Market hours check (only fetches during NYSE/NASDAQ hours)

**What it does:**
- Fetches stock data every 15 seconds (when market is open)
- Tickers: AAPL, MSFT, GOOGL, AMZN, META, TSLA, NVDA, JPM, JNJ, V, GC=F (gold)
- Saves to `stocks.csv`
- Automatically skips when market is closed
- Runs continuously until stopped (Ctrl+C)

## Running from Web App

You can also start/stop streams from the web app:

1. Start web app: `python app.py`
2. Navigate to: `http://localhost:5000/data-streams`
3. Click "Start" buttons for each stream
4. Or use API endpoints:
   - `POST /api/start-stream/binance`
   - `POST /api/start-stream/forex`
   - `POST /api/start-stream/stocks`

## Running All Streams Together

### Option 1: Run in separate terminals

```bash
# Terminal 1
python Binance.py

# Terminal 2
python forex_data.py

# Terminal 3
python yahoo_finance.py

# Terminal 4
python app.py
```

### Option 2: Use run.py

```bash
python run.py all
```

This starts all services (web server, trading engine, data workers) in separate processes.

### Option 3: Start from web app

Start the web app, then use the web interface to start each stream individually.

## Stopping Streams

**Direct execution:**
- Press `Ctrl+C` in the terminal

**From web app:**
- Click "Stop" buttons on `/data-streams` page
- Or use API: `POST /api/stop-stream/<stream_name>`

## Which Method to Use?

**Direct execution (`python Binance.py`):**
- Pros: Simple, see output directly, easy to debug
- Cons: Need separate terminal for each stream

**Web app:**
- Pros: Centralized control, can start/stop from one place
- Cons: Less direct visibility of output

**Recommendation:**
- For development/testing: Use direct execution
- For production: Use web app or `run.py all`

## Troubleshooting

### Binance stream not starting
- Check API keys in `.env` file
- Verify `binance-connector` is installed: `pip install binance-connector`
- Check internet connection

### Forex stream not working
- Check internet connection
- Frankfurter.app is free but has rate limits
- Wait a few seconds and try again

### Stocks stream not fetching
- Check if market is open (NYSE/NASDAQ hours)
- Verify `yfinance` is installed: `pip install yfinance`
- Some tickers may not be available

## Data Output

All streams save data to:
- **Binance**: Database (`data/trading.db`) via `database.save_market_data()`
- **Forex**: `forex.csv` file
- **Stocks**: `stocks.csv` file

The unified signal generator reads from these sources automatically.

