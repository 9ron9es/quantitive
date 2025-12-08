"""
Quick check: does the unified pipeline actually produce signals?
Runs a few cycles using latest prices.
"""

from unified_signal_generator import UnifiedSignalGenerator
from data_aggregator import get_latest_prices
from datetime import datetime
import time

def main():
    print("=== SIGNAL PIPELINE TEST ===")
    print(f"Start: {datetime.now().isoformat()}")

    # 1) Init generator
    gen = UnifiedSignalGenerator()
    gen.load_scout_trades()
    print("UnifiedSignalGenerator initialized.")

    # Test-mode scout settings (do NOT change live defaults)
    gen.config["scout_mode"]["confirmation_profit_pct"] = 0.1   # 0.1% profit
    gen.config["scout_mode"]["max_scout_time_minutes"] = 0.02   # ~1.2 seconds

    # Tracking stats
    total_signals = 0
    total_scouts = 0
    total_confirmed = 0
    total_profit_pct = 0.0

    # 2) Run more cycles like a mini live loop
    for i in range(10):
        print(f"\n--- Cycle {i+1} ---")
        prices = get_latest_prices()
        print("Got latest prices keys:", list(prices.keys()))

        cycle_signals = []

        # prices is a dict keyed by symbol
        for symbol, row in list(prices.items())[:8]:  # limit to first N symbols
            current_price = row.get("price") or row.get("rate")
            asset_type = row.get("asset_type", "crypto")  # fallback if not present

            if not symbol or not current_price:
                continue

            sig = gen.generate_unified_signal(
                asset_type=asset_type,
                symbol=symbol,
                current_price=float(current_price),
            )
            if sig:
                cycle_signals.append(sig)
                total_signals += 1
                print(
                    "SIGNAL:",
                    sig["asset_type"],
                    sig["symbol"],
                    sig["signal"],
                    "score",
                    sig["combined_score"],
                    "components",
                    sig.get("component_scores"),
                )

                # Execute scout trade for this signal (if allowed)
                scout_id = gen.execute_scout_trade(sig)
                if scout_id:
                    total_scouts += 1

        if not cycle_signals:
            print("No signals this cycle.")

        # 3) Let scout system update / confirm
        confirmed = gen.monitor_scout_trades(prices)
        if confirmed:
            print("CONFIRMED SCOUT SIGNALS:")
            for c in confirmed:
                total_confirmed += 1
                profit_pct = float(c.get("profit_pct", 0.0))
                total_profit_pct += profit_pct
                print(
                    " ",
                    c.get("asset_type"),
                    c.get("symbol"),
                    c.get("signal"),
                    f"{profit_pct:.3f}",
                )

        time.sleep(3)

    # Final summary
    print("\n=== TEST FINISHED ===")
    print(f"Total unified signals: {total_signals}")
    print(f"Total scout trades opened: {total_scouts}")
    print(f"Total confirmed scouts: {total_confirmed}")
    print(f"Total PnL (sum of scout profit_pct): {total_profit_pct:.4f}")

if __name__ == "__main__":
    main()