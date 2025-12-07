"""
Main Trading Loop with Unified Signal Generator
Integrates CRT + Liquidity + Order Blocks + ML + Scout Mode
"""
import time
from datetime import datetime
from pathlib import Path
import json
import sys

from unified_signal_generator import UnifiedSignalGenerator
from data_aggregator import get_latest_prices
from logger import get_logger

logger = get_logger(__name__)

# Global state
running = True
generator = None

def enhanced_main_loop_with_scout():
    """
    Enhanced main trading loop with unified signal generator
    Combines: CRT + Liquidity + Order Blocks + Sweeps + ML + Scout Mode
    """
    global running, generator
    
    logger.info("Starting Unified Signal Trading System")
    logger.info("Combining: CRT + Liquidity + Order Blocks + Sweeps + ML + Scout Mode")
    
    # Initialize unified signal generator
    try:
        generator = UnifiedSignalGenerator()
        generator.load_scout_trades()
        logger.info("Unified signal generator initialized")
    except Exception as e:
        logger.error(f"Failed to initialize unified signal generator: {e}")
        return
    
    # Load trading settings
    settings_file = Path("trading_settings.json")
    trading_settings = {}
    if settings_file.exists():
        try:
            with open(settings_file, 'r') as f:
                trading_settings = json.load(f)
        except Exception as e:
            logger.warning(f"Could not load trading settings: {e}")
    
    cycle_count = 0
    last_ml_training = {}
    ml_training_interval = 3600  # Train ML every hour
    
    while running:
        try:
            cycle_count += 1
            current_time = time.time()
            
            logger.info(f"Cycle #{cycle_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            
            # Get latest prices
            prices = get_latest_prices()
            if not prices:
                logger.warning("No price data available, waiting...")
                time.sleep(30)
                continue
            
            # Monitor existing scout trades
            confirmed_signals = generator.monitor_scout_trades(prices)
            
            if confirmed_signals:
                logger.info(f"{len(confirmed_signals)} signal(s) confirmed")
                for signal in confirmed_signals:
                    logger.info(f"Confirmed: {signal.get('asset_type')} {signal.get('symbol')} "
                              f"reached {signal.get('profit_pct', 0)*100:.2f}% profit")
                    execute_full_trade_from_confirmed_signal(signal, trading_settings)
            
            # Periodic ML training with live data
            for asset_type in ['crypto', 'forex', 'stocks']:
                if asset_type not in last_ml_training:
                    last_ml_training[asset_type] = 0
                
                if current_time - last_ml_training[asset_type] > ml_training_interval:
                    try:
                        logger.info(f"Training {asset_type} ML model with live data...")
                        train_ml_model_live(asset_type)
                        last_ml_training[asset_type] = current_time
                        # Reload model after training
                        generator._load_ml_models()
                    except Exception as e:
                        logger.error(f"Error training {asset_type} model: {e}")
            
            # Generate new signals
            new_signals = []
            
            for asset_type in ['crypto', 'forex', 'stocks']:
                if asset_type not in prices:
                    continue
                
                if not trading_settings.get(f'trade{asset_type.capitalize()}', True):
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
                        continue
                    
                    # Generate unified signal
                    try:
                        signal = generator.generate_unified_signal(
                            asset_type=asset_type,
                            symbol=symbol,
                            current_price=current_price
                        )
                        
                        if signal:
                            logger.info(f"Signal for {symbol} ({asset_type}): {signal['signal']} "
                                      f"Score: {signal['combined_score']:.2f}")
                            
                            # Execute scout trade
                            scout_id = generator.execute_scout_trade(signal)
                            if scout_id:
                                logger.info(f"Scout trade started: {scout_id}")
                                new_signals.append(signal)
                    
                    except Exception as e:
                        logger.error(f"Error generating signal for {symbol}: {e}")
                        continue
            
            logger.info(f"Active Scouts: {len(generator.scout_trades)}, "
                       f"Confirmed: {len(generator.confirmed_signals)}, "
                       f"New Signals: {len(new_signals)}")
            
            # Wait before next cycle
            wait_time = trading_settings.get('signalCheckInterval', 60)
            time.sleep(wait_time)
            
        except KeyboardInterrupt:
            logger.info("Shutdown requested by user")
            running = False
            break
        except Exception as e:
            logger.error(f"Error in main loop: {e}", exc_info=True)
            time.sleep(30)


def train_ml_model_live(asset_type: str):
    """
    Train ML model using live data from CSV files
    """
    try:
        import scout_backtest
        
        # Load sentiment data - try different function names
        if hasattr(scout_backtest, 'load_data'):
            sentiment_df = scout_backtest.load_data('sentiment', 168)  # Last 7 days
        elif hasattr(scout_backtest, 'load_sentiment_data'):
            sentiment_df = scout_backtest.load_sentiment_data()
        else:
            logger.warning(f"Could not find sentiment data loader for {asset_type}")
            return False
        
        if sentiment_df is None or (hasattr(sentiment_df, 'empty') and sentiment_df.empty):
            logger.warning(f"No sentiment data available for {asset_type} training")
            return False
        
        # Train model
        if hasattr(scout_backtest, 'train_model_from_data'):
            model, feature_cols = scout_backtest.train_model_from_data(asset_type, sentiment_df)
            
            if model and feature_cols:
                # Save model
                if hasattr(scout_backtest, 'save_model'):
                    scout_backtest.save_model(model, feature_cols, asset_type)
                    logger.info(f"Successfully trained and saved {asset_type} model with live data")
                    return True
                else:
                    logger.warning(f"save_model function not found")
        else:
            logger.warning(f"train_model_from_data function not found")
            
    except Exception as e:
        logger.error(f"Error in live ML training for {asset_type}: {e}", exc_info=True)
    
    return False


def execute_full_trade_from_confirmed_signal(confirmed_signal: dict, trading_settings: dict):
    """
    Execute a full trade based on a confirmed scout signal
    """
    try:
        logger.info(f"Executing full trade from confirmed signal:")
        logger.info(f"  Asset: {confirmed_signal.get('asset_type')}")
        logger.info(f"  Symbol: {confirmed_signal.get('symbol', 'N/A')}")
        logger.info(f"  Entry: {confirmed_signal.get('entry_price', 0):.4f}")
        logger.info(f"  TP: {confirmed_signal.get('tp_price', 0):.4f}")
        logger.info(f"  SL: {confirmed_signal.get('sl_price', 0):.4f}")
        logger.info(f"  Scout Profit: {confirmed_signal.get('profit_pct', 0)*100:.2f}%")
        
        # Import execute_trade function
        try:
            import scout_backtest
            if hasattr(scout_backtest, 'execute_trade'):
                # Calculate position size and execute
                asset_type = confirmed_signal.get('asset_type')
                symbol = confirmed_signal.get('symbol')
                signal = confirmed_signal.get('signal')
                entry_price = confirmed_signal.get('entry_price')
                tp_price = confirmed_signal.get('tp_price')
                sl_price = confirmed_signal.get('sl_price')
                
                # Calculate TP/SL in pips
                if asset_type == 'forex':
                    try:
                        from scout_backtest import get_pair_info, PIP_VALUE_DEFAULT
                        pair_info = get_pair_info(symbol)
                        pip_value = pair_info.get('pip_value', PIP_VALUE_DEFAULT)
                        sl_pips = abs(entry_price - sl_price) / pip_value
                        tp_pips = abs(tp_price - entry_price) / pip_value
                    except:
                        sl_pips = abs(entry_price - sl_price) * 10000
                        tp_pips = abs(tp_price - entry_price) * 10000
                else:
                    sl_pips = abs(entry_price - sl_price) / entry_price * 100
                    tp_pips = abs(tp_price - entry_price) / entry_price * 100
                
                # Calculate volume based on risk
                risk_per_trade = trading_settings.get('riskPerTrade', 100)
                volume = risk_per_trade / abs(entry_price - sl_price) if abs(entry_price - sl_price) > 0 else 1
                
                # Execute trade
                result = scout_backtest.execute_trade(
                    asset_type=asset_type,
                    symbol=symbol,
                    signal=signal,
                    entry_price=entry_price,
                    tp_pips=tp_pips,
                    sl_pips=sl_pips,
                    volume=volume,
                    atr=abs(entry_price - sl_price),
                    is_scout=False
                )
                
                if result:
                    logger.info(f"Full trade executed successfully")
        except Exception as e:
            logger.error(f"Error executing full trade: {e}")
    
    except Exception as e:
        logger.error(f"Error in execute_full_trade_from_confirmed_signal: {e}")


if __name__ == "__main__":
    enhanced_main_loop_with_scout()
