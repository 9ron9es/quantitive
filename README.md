# Quantitive Trading Platform

## 🚀 Quick Start

```bash
# Setup
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python simple_commercial_setup.py
python fix_admin_login.py

# Run
python run.py all
```

**Access:** http://localhost:5000  
**Login:** admin@quantitive.com / admin123

---

## 📚 Documentation

**All documentation is organized in the `docs/` folder!**

### 🎯 Start Here:
- **[docs/SYSTEM_MAP.md](docs/SYSTEM_MAP.md)** - Complete system architecture and file map
- **[docs/PIPELINES.md](docs/PIPELINES.md)** - How each file works and connects
- **[docs/QUICK_REFERENCE.md](docs/QUICK_REFERENCE.md)** - Quick file reference
- **[docs/MASTER_INDEX.md](docs/MASTER_INDEX.md)** - Complete documentation index

### 📖 Full Documentation:
- **[docs/README.md](docs/README.md)** - Documentation index
- **[docs/QUICK_SETUP.md](docs/QUICK_SETUP.md)** - Setup guide
- **[docs/MODELS_LOCATION.md](docs/MODELS_LOCATION.md)** - Model management
- **[docs/GPU_SETUP_GUIDE.md](docs/GPU_SETUP_GUIDE.md)** - GPU setup

---

## 🎯 What This System Does

Automated trading platform that:
- Analyzes crypto, forex, and stocks
- Generates trading signals using multiple methods
- Executes trades (simulated or real)
- Provides web dashboard for monitoring
- Uses scout trades to verify signals before full execution

---

## 2. How It Works: The Active Components

The system that currently runs is a combination of a single-file web server and a complex trading script that communicate by reading and writing to `.json` files.

- **`run.py`**: This is the main entry point for the entire system. It can start the web server and the trading engine as separate processes.
- **`app.py`**: This is a large Flask web application that serves the dashboard UI. It contains all the API routes needed for the frontend to fetch data and send commands (like "start trading"). It works by reading directly from files like `trades.json` and `account_state.json`.
- **`main_scout.py`**: This is the heart of the trading logic. When started (via a command from the web UI), it runs in a continuous loop, fetching market data, applying technical analysis, managing scout trades, and executing main trades.
- **Data Files (`.json`, `.csv`):** The project root is cluttered with data files. This is how the different parts of the system share information.
    - `crypto.csv`, `forex.csv`, `stocks.csv`: Store incoming raw market data.
    - `trades.json`: A list of currently open trades.
    - `trade_history.json`: A history of all closed trades.
    - `account_state.json`: The current account balance and performance statistics.
    - `scout_trades.json`: A file to track the status of small "scout" trades used to verify a signal.
    - `trading_settings.json`: User-configurable settings for the trading engine.

---

## 3. Setup and Installation

Follow these steps to set up your environment and run the project.

### Prerequisites
- Python 3.10+
- A virtual environment tool (`venv` is recommended)

### Step 1: Set up the Virtual Environment
First, you need to set up and activate a Python virtual environment. This keeps the project's dependencies isolated.

```bash
# Create the virtual environment (if you haven't already)
python3 -m venv venv

# Activate it
source venv/bin/activate
```

### Step 2: Install Dependencies
Install all the required Python packages using the `requirements.txt` file.

```bash
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables
The application requires API keys and other secrets.
1.  Copy the example environment file:
    ```bash
    cp .env.example .env
    ```
2.  Open the `.env` file in a text editor and add your actual API keys (e.g., for Binance, NewsAPI).

### Step 4: Configure Trading Settings
The core trading logic is controlled by `trading_settings.json`. You can open this file and modify parameters like:
- `tradingMode`: Set to `true` for live/simulated trading, `false` for "signal-only" mode.
- `scoutSizeUsd`: The dollar amount to use for small scout trades.
- `rewardRiskRatio`: The desired reward-to-risk ratio for trades.
- And many other parameters that control the strategy's behavior.

---

## 4. How to Run the Application

Use the `run.py` script to manage the different parts of the system. You must have your virtual environment activated.

### Run Everything at Once (Recommended)
This command starts the web server, trading engine, and data collectors all at once as background processes.

```bash
python run.py all
```
- **Web Dashboard:** Access it at `http://127.0.0.1:5000`
- You can now visit the dashboard and use the UI to start/stop the data streams and the main trading loop.

### Run Individual Components
You can also run each part of the system separately for debugging.

- **To run only the web server:**
  ```bash
  python run.py web
  ```

- **To run only the trading engine:**
  ```bash
  python run.py trading
  ```

---

## 5. Project Structure and How to Modify

This is the most complex part. The codebase contains an active, working application and an inactive, aspirational one.

### The ACTIVE Structure (What to Modify Now)

- **Web Interface (Frontend & Backend):**
    - **UI / HTML:** All frontend pages are in the `templates/` directory. You can edit files like `dashboard.html` to change the layout.
    - **UI Logic / JavaScript:** The JavaScript for the dashboard is in `static/js/`.
    - **Web API / Routes:** All the backend routes are inside `app.py`. If you want to add a new button or data display to the UI, you will need to add a new route here (e.g., `@app.route('/api/my-new-data')`).

- **Core Trading Logic:**
    - The **entire trading strategy** is in `main_scout.py`.
    - **Signal Generation:** Look inside the `generate_signal()` function in `main_scout.py`. This is where the machine learning model is used and where technical analysis indicators are considered.
    - **Trade Execution:** Look inside `execute_trade()` and `check_trade_exits()` in `main_scout.py` to see how trades are opened, closed, and recorded.
    - **Technical Indicators:** The `apply_ta()` function in `main_scout.py` is where indicators like RSI, MACD, and ATR are calculated. You can add new ones here.

- **Data Collection:**
    - Each data source has its own file (e.g., `Binance.py`, `yahoo_finance.py`). These scripts are started as threads by `app.py` when you use the UI. To add a new data source, you can create a new script following this pattern.

### The INACTIVE Structure (Future Plan / Ignore for Now)

The following directories represent a much better, more organized application structure that is **currently not used**.

- `application.py`: A proper Flask app factory.
- `models/`: Contains SQLAlchemy database models (e.g., `User`, `Portfolio`). **The system does not use a database right now.**
- `routes/`: Contains Flask Blueprints for organizing routes.
- `services/`: Intended for business logic like the `payment_processor.py`.
- `config.py`: A robust class-based configuration system.
- `init_db.py`: A script to initialize the SQLAlchemy database.

**Why does this exist?** The AI likely attempted to build a scalable application but then defaulted to a simpler, single-file approach to make it "work," leaving the better structure behind.

---

## 6. Recommended Next Steps (How to Fix This)

The current file-based system is fragile and prone to errors. To make the project stable and easier to modify, you should clean up the structure.

1.  **Migrate to the Modern Structure:** The best long-term solution is to move the logic from `app.py` and `main_scout.py` into the inactive structure.
    *   **Step 1:** Replace the file-based state management (`trades.json`, `account_state.json`) with the SQLAlchemy database defined in `models/`.
    *   **Step 2:** Move the API routes from `app.py` into the Blueprints in the `routes/` directory.
    *   **Step 3:** Encapsulate the trading logic from `main_scout.py` into a "service" that can be called from the main application.
2.  **Clean Up the Root Directory:** Once the logic is migrated, you can safely delete the redundant files and move all `.json` and `.csv` data files into the `data/` directory.

This process will transform the project from a confusing prototype into a stable and professional-grade application that you can confidently build upon.
