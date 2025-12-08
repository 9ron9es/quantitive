# Unified Signal Generator - Complete Guide

## Overview

The **Unified Signal Generator** combines multiple trading analysis methods into a single, powerful signal system:

1. **CRT (Context, Range, Trend)** - Multi-timeframe market structure analysis
2. **Liquidity Analysis** - Liquidity pools detection
3. **Order Blocks** - Institutional order block identification
4. **Liquidity Sweeps** - Sweep detection for entry timing
5. **ML Signals** - Machine learning model predictions
6. **Scout Mode** - Small test trades that confirm signals when they reach profit threshold

## How It Works

### Signal Generation Flow

```
1. Market Data Input
   ↓
2. Multi-Factor Analysis
   ├─ CRT Analysis (25% weight)
   ├─ Liquidity Analysis (25% weight)
   ├─ Order Blocks (20% weight)
   ├─ ML Predictions (30% weight)
   └─ Liquidity Sweeps (bonus)
   ↓
3. Signal Scoring & Combination
   ↓
4. Scout Trade Execution (if score > threshold)
   ↓
5. Monitor Scout Trade
   ↓
6. Signal Confirmation (when profit % reached)
   ↓
7. Full Trade Execution
```

### Scout Mode Confirmation

**Scout trades** are small test trades ($10 by default) that verify signals before committing full capital:

- ✅ **Signal Confirmed**: When scout reaches `confirmation_profit_pct` (default 1%)
- ❌ **Signal Rejected**: If scout hits stop loss or times out
- ⏱️ **Time Limit**: Max monitoring time (default 30 minutes)

Only **confirmed signals** trigger full trades with normal position sizing.

## Configuration

Edit `unified_signal_config.json` to customize:

### Signal Weights
```json
"signal_weights": {
  "crt": 0.25,           // CRT analysis importance
  "liquidity": 0.25,     // Liquidity pools/sweeps
  "order_blocks": 0.20,  // Order block strength
  "ml": 0.30             // ML model confidence
}
```
**Note**: Weights should add up to ~1.0

### Scout Mode Settings
```json
"scout_mode": {
  "enabled": true,
  "scout_size_usd": 10,              // Test trade size
  "confirmation_profit_pct": 1.0,    // Confirm at 1% profit
  "max_scout_time_minutes": 30,      // Max monitoring time
  "min_ml_confidence": 0.65          // Min ML score to enter scout
}
```

### Signal Thresholds
```json
"signal_thresholds": {
  "min_combined_score": 0.70,         // Minimum total score
  "min_crt_confidence": 0.60,         // Min CRT confidence
  "min_liquidity_confidence": 0.55,   // Min liquidity confidence
  "require_order_block": false,       // Force order block requirement
  "require_sweep": false              // Force sweep requirement
}
```

## Usage

### Basic Usage

```python
from unified_signal_generator import UnifiedSignalGenerator
from data_aggregator import get_latest_prices

# Initialize
generator = UnifiedSignalGenerator()

# Get prices
prices = get_latest_prices()

# Generate signal for a symbol
signal = generator.generate_unified_signal(
    asset_type="crypto",
    symbol="BTCUSDT",
    current_price=50000
)

if signal:
    print(f"Signal: {signal['signal']}")
    print(f"Score: {signal['combined_score']:.2f}")
    print(f"Entry: {signal['entry_price']}")
    print(f"TP: {signal['tp_price']} | SL: {signal['sl_price']}")
    
    # Execute scout trade
    scout_id = generator.execute_scout_trade(signal)
```

### Full Integration

Use the provided integration script:

```bash
python integrate_unified_signals.py
```

This runs a complete trading loop that:
1. Monitors existing scout trades
2. Confirms signals that reach profit threshold
3. Generates new signals
4. Executes scout trades for new signals
5. Executes full trades for confirmed signals

## Signal Components Explained

### 1. CRT (Context, Range, Trend)
- **What**: Multi-timeframe market structure analysis
- **Looks for**: Trend alignment, support/resistance, candle patterns
- **Weight**: 25%

### 2. Liquidity Analysis
- **What**: Detects liquidity pools (areas where orders cluster)
- **Looks for**: Buy-side and sell-side liquidity zones
- **Weight**: 25%

### 3. Order Blocks
- **What**: Institutional order zones (where big players placed orders)
- **Looks for**: Price zones with strong displacement after order execution
- **Weight**: 20%

### 4. ML Signals
- **What**: Machine learning model predictions
- **Looks for**: Pattern recognition from historical data
- **Weight**: 30% (highest - most important)

### 5. Liquidity Sweeps
- **What**: When price briefly breaks a level then reverses
- **Looks for**: Sweeps of liquidity pools followed by reversal
- **Weight**: Bonus (adds to score but not required)

## Signal Confirmation Process

### Step 1: Signal Generation
- All factors analyzed
- Combined score calculated
- If score > threshold → Signal generated

### Step 2: Scout Trade
- Small test trade executed ($10 default)
- Monitors for profit or stop loss
- Time limit: 30 minutes default

### Step 3: Confirmation
- **Confirmed** if scout reaches `confirmation_profit_pct` (1% default)
- **Rejected** if scout hits SL or times out
- Confirmed signals stored for full trade execution

### Step 4: Full Trade
- Only confirmed signals trigger full trades
- Normal position sizing applied
- Full risk management active

## Example Output

```
🚀 Starting Unified Signal Trading System...
   Combining: CRT + Liquidity + Order Blocks + Sweeps + ML + Scout Mode

============================================================
Cycle #1 - 2025-01-15 10:30:00
============================================================

📊 Fetching market data...

🔍 Monitoring scout trades...

🎯 Generating new signals...

   📈 Signal for BTCUSDT (crypto):
      Signal: BUY
      Combined Score: 0.78
      Component Scores:
        - crt: 0.65
        - liquidity: 0.70
        - order_blocks: 0.80
        - ml: 0.75
        - sweeps: 0.60
      Entry: 50000.0000
      TP: 51500.0000 | SL: 49250.0000
      ✅ Scout trade started: scout_1705312200

⏳ Waiting 60 seconds until next cycle...

============================================================
Cycle #2 - 2025-01-15 10:31:00
============================================================

🔍 Monitoring scout trades...
✅ SIGNAL CONFIRMED: BUY BTCUSDT reached 1.25% profit!
   Ready for full trade execution

💰 EXECUTING FULL TRADE from confirmed signal:
   Asset: crypto
   Symbol: BTCUSDT
   Entry: 50000.0000
   TP: 51500.0000
   SL: 49250.0000
   Scout Profit: 1.25%
```

## Customization Tips

### More Conservative Signals
- Increase `min_combined_score` to 0.75+
- Set `require_order_block: true`
- Set `require_sweep: true`
- Increase `min_ml_confidence` to 0.70+

### More Aggressive Signals
- Decrease `min_combined_score` to 0.65
- Set `require_order_block: false`
- Decrease confirmation threshold to 0.5%

### Focus on Specific Factors
- Increase weight of your preferred factor (e.g., ML to 0.40)
- Decrease others proportionally

## Integration with Existing Code

The unified generator is designed to work alongside your existing code:

1. **Replace** old signal generation with `generate_unified_signal()`
2. **Keep** your existing `execute_trade()` function
3. **Call** `execute_full_trade_from_confirmed_signal()` when signals confirm
4. **Monitor** scout trades in your main loop

## Files

- `unified_signal_generator.py` - Main signal generator class
- `integrate_unified_signals.py` - Integration example
- `unified_signal_config.json` - Configuration file
- `UNIFIED_SIGNALS_README.md` - This file

## Troubleshooting

### No Signals Generated
- Check that ML models are loaded
- Verify data is available for symbols
- Lower `min_combined_score` threshold
- Check component scores in output

### Scouts Not Confirming
- Lower `confirmation_profit_pct` (try 0.5%)
- Increase `max_scout_time_minutes`
- Check if TP/SL levels are too wide

### Import Errors
- Ensure `crt.py` and `tjr_liquidity.py` are in same directory
- Check that `main_scout.py` is accessible for ML models
- Verify all dependencies are installed

## Next Steps

1. **Test** with paper trading first
2. **Monitor** scout success rate
3. **Adjust** weights based on performance
4. **Tune** thresholds for your risk tolerance
5. **Scale up** once confident

---

**Remember**: Scout mode protects your capital by testing signals before committing full position size. Only trade confirmed signals!

