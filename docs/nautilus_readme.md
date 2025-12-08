# NautilusTrader Backtesting Integration

This document explains how to run backtests for the trading strategies using the NautilusTrader framework.

## Overview

The integration is designed to be modular and not interfere with the existing trading system. The new components are organized as follows:

- `strategies/`: Contains the strategy logic wrapped for Nautilus.
  - `scout_strategy.py`: Wraps the signal generation from `main_scout.py` into a Nautilus-compatible `Strategy` class.
- `data_loaders/`: Contains scripts for loading and formatting data for the backtester.
  - `csv_loader.py`: Reads the project's `crypto.csv`, `forex.csv`, and `stocks.csv` files and converts them into `Bar` objects that Nautilus can use.
- `backtests/`: Contains the backtest runner and its configuration.
  - `run_backtest.py`: The main script to execute a backtest run.
  - `config.yaml`: A configuration file to define which instruments to test, data file locations, and strategy parameters.
- `catalog/`: This directory will be created automatically by NautilusTrader to store processed, high-performance data for faster subsequent backtests. You can safely delete it to rebuild the data from the CSVs.

## Setup and Installation

1.  **Ensure you are in a Python virtual environment.**

2.  **Install all required dependencies:**
    The project's dependencies, including `nautilus-trader`, have been consolidated in the main `requirements.txt` file.

    ```bash
    pip install -r requirements.txt
    ```

## Configuring a Backtest

The backtest is configured using the `backtests/config.yaml` file.

```yaml
# A list of instruments to load data for.
data:
  - symbol: "BTCUSDT"
    filepath: "crypto.csv"
    instrument_id: "BTC-USDT.BINANCE"
    asset_class: "crypto"
  - symbol: "EUR/USD"
    filepath: "forex.csv"
    instrument_id: "EUR-USD.FXCM"
    asset_class: "forex"
  - symbol: "AAPL"
    filepath: "stocks.csv"
    instrument_id: "AAPL.NASDAQ"
    asset_class: "stock"

# Strategy-specific parameters.
strategy:
  name: "ScoutStrategy"
  risk_per_trade_usd: 100.0

# Backtest engine settings.
backtest:
  starting_equity_usd: 10000.0
```

- **`data`**: A list of the instruments you want to include in the backtest. You must specify the `symbol` as it appears in the CSV, the `filepath` to the CSV, a unique `instrument_id` for Nautilus, and the `asset_class`.
- **`strategy`**: Parameters to pass to the strategy, such as the `risk_per_trade_usd`.
- **`backtest`**: General settings for the backtest engine, like `starting_equity_usd`.

## Running a Backtest

To run a backtest, simply execute the `run_backtest.py` script from your terminal:

```bash
python backtests/run_backtest.py
```

The script will load the configuration, set up the Nautilus engine, run the `ScoutStrategy` against the specified historical data, and print a summary of the performance metrics (PnL, Sharpe Ratio, Max Drawdown, etc.) to the console.
