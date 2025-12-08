"""
Backtest runner for the ScoutStrategy using NautilusTrader.

This script loads configuration and data, sets up the backtest engine,
runs the strategy, and prints the results.
"""
import sys
import yaml
from pathlib import Path

# Add project root to the Python path to allow imports from other directories
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
from nautilus_trader.model.identifiers import Venue
from nautilus_trader.persistence.catalog import ParquetDataCatalog

from strategies.scout_strategy import ScoutStrategy, ScoutStrategyConfig
from data_loaders.csv_loader import load_csv_as_bars

def main():
    """
    Main function to configure and run the backtest.
    """
    # --- Load Configuration ---
    config_path = Path(__file__).parent / "config.yaml"
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # --- Set up Backtest Engine ---
    catalog_path = project_root / "catalog" # Directory to store processed data
    
    engine_config = BacktestEngineConfig(
        trader_id="scout-backtester-001",
    )
    engine = BacktestEngine(
        config=engine_config,
        catalog=ParquetDataCatalog(str(catalog_path)),
    )

    # --- Register Venues and Instruments ---
    venues = {
        "BINANCE": Venue("BINANCE"),
        "FXCM": Venue("FXCM"),
        "NASDAQ": Venue("NASDAQ"),
    }
    for venue in venues.values():
        engine.add_venue(venue)

    for instrument_config in config["data"]:
        instrument_id_str = instrument_config["instrument_id"]
        
        instrument = engine.add_instrument_from_str(instrument_id_str)
        
        bars = list(load_csv_as_bars(
            filepath=str(project_root / instrument_config["filepath"]),
            instrument_id=instrument.id,
            asset_class=instrument_config["asset_class"],
        ))
        
        if bars:
            engine.add_data(bars)
        else:
            print(f"Warning: No bars loaded for {instrument_id_str}. It will be skipped.")

    # --- Set up Strategy ---
    strategy_params = config["strategy"]
    asset_class_map = {item["instrument_id"]: item["asset_class"] for item in config["data"]}
    symbol_map = {item["instrument_id"]: item["symbol"] for item in config["data"]}

    scout_config = ScoutStrategyConfig(
        instrument_ids=[item["instrument_id"] for item in config["data"]],
        risk_per_trade_usd=strategy_params["risk_per_trade_usd"],
        asset_class_map=asset_class_map,
        symbol_map=symbol_map,
    )
    engine.add_strategy(ScoutStrategy(config=scout_config))

    # --- Run Backtest ---
    print("Starting backtest run...")
    results = engine.run()
    print("Backtest finished.")

    # --- Print Results ---
    print("\n--- Backtest Results ---")
    for strategy_result in results:
        print(f"Strategy: {strategy_result.config.strategy_id}")
        
        metrics = strategy_result.metrics
        print(f"  - Start Time: {metrics.start_time}")
        print(f"  - End Time: {metrics.end_time}")
        print(f"  - Total PnL: {metrics.total_pnl:.2f}")
        print(f"  - Sharpe Ratio: {metrics.sharpe_ratio:.2f}")
        print(f"  - Max Drawdown: {metrics.max_drawdown:.2%}")
        print(f"  - Total Trades: {metrics.total_trades}")
        print(f"  - Winning Trades: {metrics.winning_trades}")
        print(f"  - Losing Trades: {metrics.losing_trades}")
        
        if metrics.total_trades > 0:
            print(f"  - Win Rate: {(metrics.winning_trades / metrics.total_trades):.2%}")


if __name__ == "__main__":
    main()