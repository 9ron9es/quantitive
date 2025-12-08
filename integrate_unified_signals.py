"""
Integration example: How to use UnifiedSignalGenerator in your main trading loop
This replaces the old signal generation with the new unified system
"""
import time
from datetime import datetime
from unified_signal_generator import UnifiedSignalGenerator
from data_aggregator import get_latest_prices, get_historical_data
import json
from pathlib import Path


def enhanced_main_loop_with_unified_signals():
    """
    Main trading loop using the unified signal generator
    Combines: CRT + Liquidity + Order Blocks + Sweeps + ML + Scout Mode
    """
    print("Starting Unified Signal Trading System...")
    print("   Combining: CRT + Liquidity + Order Blocks + Sweeps + ML + Scout Mode")
    
    # Initialize unified signal generator
    generator = UnifiedSignalGenerator()
    generator.load_scout_trades()  # Load existing scout trades
    
    # Load trading settings
    settings_file = Path("trading_settings.json")
    if settings_file.exists():
        with open(settings_file, 'r') as f:
            trading_settings = json.load(f)
    else:
        trading_settings = {}
    
    cycle_count = 0
    
    while True:
        try:
            cycle_count += 1
            print(f"\n{'='*60}")
            print(f"Cycle #{cycle_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"{'='*60}")
            
            # 1. Get latest prices
            print("\nFetching market data...")
            prices = get_latest_prices()
            
            if not prices:
                print("No price data available, waiting...")
                time.sleep(30)
                continue
            
            # 2. Monitor existing scout trades
            print("\nMonitoring scout trades...")
            confirmed_signals = generator.monitor_scout_trades(prices)
            
            if confirmed_signals:
                print(f"\n{len(confirmed_signals)} signal(s) confirmed!")
                for signal in confirmed_signals:
                    print(f"   - {signal.get('asset_type')} {signal.get('symbol')} "
                          f"reached {signal.get('profit_pct', 0)*100:.2f}% profit")
                    # Here you would execute full trade based on confirmed signal
                    execute_full_trade_from_confirmed_signal(signal, trading_settings)
            
            # 3. Generate new signals for each asset
            print("\nGenerating new signals...")
            new_signals = []
            
            for asset_type in ['crypto', 'forex', 'stocks']:
                if asset_type not in prices:
                    continue
                
                for price_data in prices[asset_type]:
                    symbol = (price_data.get('symbol') or 
                             price_data.get('ticker') or 
                             price_data.get('pair'))
                    
                    if not symbol:
                        continue
                    
                    current_price = (price_data.get('price') or 
                                   price_data.get('rate') or 
                                   price_data.get('close'))
                    
                    if not current_price:
                        continue
                    
                    # Check if we already have a scout for this signal
                    # (Skip if we already have an active scout or confirmed signal)
                    signal_key_base = f"{asset_type}_{symbol}_"
                    has_active_scout = any(
                        k.startswith(signal_key_base) 
                        for k in generator.scout_trades.keys()
                    )
                    has_confirmed = any(
                        k.startswith(signal_key_base) 
                        for k in generator.confirmed_signals.keys()
                    )
                    
                    if has_active_scout or has_confirmed:
                        continue  # Skip if already processing
                    
                    # Generate unified signal
                    try:
                        signal = generator.generate_unified_signal(
                            asset_type=asset_type,
                            symbol=symbol,
                            current_price=current_price
                        )
                        
                        if signal:
                            print(f"\n   Signal for {symbol} ({asset_type}):")
                            print(f"      Signal: {signal['signal']}")
                            print(f"      Combined Score: {signal['combined_score']:.2f}")
                            print(f"      Component Scores:")
                            for comp, score in signal['component_scores'].items():
                                print(f"        - {comp}: {score:.2f}")
                            print(f"      Entry: {signal['entry_price']:.4f}")
                            print(f"      TP: {signal['tp_price']:.4f} | SL: {signal['sl_price']:.4f}")
                            
                            # Execute scout trade
                            scout_id = generator.execute_scout_trade(signal)
                            if scout_id:
                                print(f"      Scout trade started: {scout_id}")
                                new_signals.append(signal)
                    
                    except Exception as e:
                        print(f"      Error generating signal for {symbol}: {e}")
                        continue
            
            print(f"\nSummary:")
            print(f"   Active Scouts: {len(generator.scout_trades)}")
            print(f"   Confirmed Signals: {len(generator.confirmed_signals)}")
            print(f"   New Signals This Cycle: {len(new_signals)}")
            
            # Wait before next cycle
            wait_time = trading_settings.get('signalCheckInterval', 60)
            print(f"\nWaiting {wait_time} seconds until next cycle...")
            time.sleep(wait_time)
            
        except KeyboardInterrupt:
            print("\n\nShutdown requested by user")
            generator._save_scout_trades()
            break
        except Exception as e:
            print(f"\nError in main loop: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(30)  # Wait before retrying


def execute_full_trade_from_confirmed_signal(confirmed_signal: dict, trading_settings: dict):
    """
    Execute a full trade based on a confirmed scout signal
    
    This is where you would:
    1. Calculate proper position size
    2. Execute the trade via your broker API
    3. Set TP/SL orders
    4. Track the trade
    """
    print(f"\nEXECUTING FULL TRADE from confirmed signal:")
    print(f"   Asset: {confirmed_signal.get('asset_type')}")
    print(f"   Symbol: {confirmed_signal.get('symbol', 'N/A')}")
    print(f"   Entry: {confirmed_signal.get('entry_price', 0):.4f}")
    print(f"   TP: {confirmed_signal.get('tp_price', 0):.4f}")
    print(f"   SL: {confirmed_signal.get('sl_price', 0):.4f}")
    print(f"   Scout Profit: {confirmed_signal.get('profit_pct', 0)*100:.2f}%")
    
    # TODO: Implement actual trade execution
    # This would integrate with your existing execute_trade() function
    # from main_scout import execute_trade
    
    # Example:
    # execute_trade(
    #     asset_type=confirmed_signal['asset_type'],
    #     symbol=confirmed_signal['symbol'],
    #     signal=confirmed_signal['signal'],
    #     entry_price=confirmed_signal['entry_price'],
    #     tp_pips=calculate_tp_pips(...),
    #     sl_pips=calculate_sl_pips(...),
    #     volume=calculate_position_size(...),
    #     atr=confirmed_signal.get('atr', 0),
    #     is_scout=False  # This is a full trade
    # )


if __name__ == "__main__":
    enhanced_main_loop_with_unified_signals()

