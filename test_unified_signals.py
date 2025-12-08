"""
Test script to debug unified signal generation and check why all signals have the same score
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from unified_signal_generator import UnifiedSignalGenerator
from data_aggregator import get_latest_prices

# Initialize the generator
generator = UnifiedSignalGenerator()

# Test a few symbols
test_symbols = [
    ("crypto", "BTCUSDT"),
    ("crypto", "ETHUSDT"),
    ("forex", "EUR/USD"),
    ("stocks", "AAPL")
]

print("Testing unified signal generation...")
print("=" * 60)

# Get latest prices
prices = get_latest_prices()

for asset_type, symbol in test_symbols:
    print(f"\nTesting {asset_type} {symbol}...")
    
    # Get current price
    current_price = None
    if asset_type in prices and symbol in prices[asset_type]:
        current_price = prices[asset_type][symbol]
        print(f"  Current price: {current_price}")
    else:
        print(f"  No price data available")
        continue
    
    # Generate signal
    signal = generator.generate_unified_signal(asset_type, symbol, current_price)
    
    if signal:
        print(f"  Signal: {signal.get('signal')} with score {signal.get('combined_score', 0):.3f}")
        print(f"  Component scores:")
        print(f"    CRT: {signal.get('crt_score', 0):.3f}")
        print(f"    Liquidity: {signal.get('liquidity_score', 0):.3f}")
        print(f"    Order Blocks: {signal.get('order_block_score', 0):.3f}")
        print(f"    ML: {signal.get('ml_score', 0):.3f}")
        print(f"    Sweep: {signal.get('sweep_score', 0):.3f}")
    else:
        print("  No signal generated")

# Check ML models status
print("\n" + "=" * 60)
print("ML Models Status:")
for asset_type in ["crypto", "forex", "stocks"]:
    model_exists = asset_type in generator.ml_models and generator.ml_models[asset_type] is not None
    features_exist = asset_type in generator.feature_columns and generator.feature_columns[asset_type]
    print(f"  {asset_type}: Model={model_exists}, Features={features_exist}")

# Check configuration
print("\nConfiguration:")
print(f"  Signal weights: {generator.config['signal_weights']}")
print(f"  Min combined score: {generator.config['signal_thresholds']['min_combined_score']}")
