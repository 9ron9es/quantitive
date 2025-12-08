# routes/trading_api.py
from flask import Blueprint, jsonify, request, current_app
from routes.api_access import track_api_usage
from data_aggregator import get_latest_prices as get_market_data
import json
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

trading_api_bp = Blueprint('trading_api', __name__)

@trading_api_bp.route('/signals', methods=['GET'])
@track_api_usage
def get_trading_signals():
    """Get current trading signals based on market analysis"""
    try:
        signals = []
        
        # Try to use unified signal generator if available
        unified_generator = None
        try:
            from unified_signal_generator import UnifiedSignalGenerator
            unified_generator = UnifiedSignalGenerator()
        except Exception as e:
            logger.warning(f"Unified signal generator not available: {e}")
        
        # Get latest market data
        market_data = get_market_data()
        
        # Generate signals
        for asset_type in ['crypto', 'forex', 'stocks']:
            if asset_type not in market_data or not market_data[asset_type]:
                continue
            
            for price_data in market_data[asset_type]:
                symbol = (price_data.get('symbol') or 
                         price_data.get('ticker') or 
                         price_data.get('pair'))
                
                if not symbol:
                    continue
                
                current_price = (price_data.get('price') or 
                               price_data.get('rate') or 
                               price_data.get('close'))
                
                if not current_price or current_price <= 0:
                    continue
                
                # Try unified signal generator first
                if unified_generator:
                    try:
                        signal = unified_generator.generate_unified_signal(
                            asset_type=asset_type,
                            symbol=symbol,
                            current_price=float(current_price)
                        )
                        
                        if signal:
                            signals.append({
                                'asset_type': asset_type,
                                'symbol': symbol,
                                'signal': signal.get('signal'),
                                'confidence': round(signal.get('combined_score', 0) * 100, 2),
                                'entry_price': signal.get('entry_price'),
                                'stop_loss': signal.get('sl_price'),
                                'take_profit': signal.get('tp_price'),
                                'combined_score': signal.get('combined_score'),
                                'component_scores': signal.get('component_scores', {}),
                                'reason': f"Unified signal: Score {signal.get('combined_score', 0):.2f}",
                                'timestamp': signal.get('timestamp', datetime.utcnow().isoformat()),
                                'is_confirmed': signal.get('is_confirmed', False)
                            })
                            continue
                    except Exception as e:
                        logger.warning(f"Error generating unified signal for {symbol}: {e}")
                
                # Fallback to simple signal generation
                signal = generate_signal(asset_type, price_data)
                if signal:
                    signals.append(signal)
        
        return jsonify({
            'success': True,
            'timestamp': datetime.utcnow().isoformat(),
            'signals': signals,
            'count': len(signals),
            'source': 'unified_generator' if unified_generator else 'simple'
        })
        
    except Exception as e:
        logger.error(f"Error generating signals: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': 'Failed to generate signals'
        }), 500

@trading_api_bp.route('/account', methods=['GET'])
@track_api_usage
def get_account_info():
    """Get account information and performance"""
    try:
        # Try to load account state from main_scout if available
        try:
            from main_scout import load_account_state
            balance, trades, wins, pnl = load_account_state()
        except ImportError:
            # Fallback: try to load from JSON file
            from pathlib import Path
            import json
            account_file = Path('account_state.json')
            if account_file.exists():
                with open(account_file, 'r') as f:
                    account_data = json.load(f)
                    balance = account_data.get('balance', 10000.0)
                    trades = account_data.get('total_trades', 0)
                    wins = account_data.get('winning_trades', 0)
                    pnl = account_data.get('total_pnl', 0.0)
            else:
                # Default values
                balance = 10000.0
                trades = 0
                wins = 0
                pnl = 0.0
        
        return jsonify({
            'success': True,
            'account': {
                'balance': balance,
                'total_trades': trades,
                'winning_trades': wins,
                'win_rate': (wins / trades * 100) if trades > 0 else 0,
                'total_pnl': pnl,
                'last_updated': datetime.utcnow().isoformat()
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting account info: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get account information'
        }), 500

@trading_api_bp.route('/market-data', methods=['GET'])
@track_api_usage
def get_market_data_api():
    """Get latest market data"""
    try:
        market_data = get_market_data()
        
        # Format data for API response
        formatted_data = {}
        for asset_type, data in market_data.items():
            if isinstance(data, list) and len(data) > 0:
                latest = data[-1]
                formatted_data[asset_type] = {
                    'symbol': latest.get('symbol', 'UNKNOWN'),
                    'price': latest.get('price', 0),
                    'change': latest.get('change', 0),
                    'change_percent': latest.get('change_percent', 0),
                    'volume': latest.get('volume', 0),
                    'timestamp': latest.get('timestamp', datetime.utcnow().isoformat())
                }
        
        return jsonify({
            'success': True,
            'timestamp': datetime.utcnow().isoformat(),
            'data': formatted_data
        })
        
    except Exception as e:
        logger.error(f"Error getting market data: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get market data'
        }), 500

@trading_api_bp.route('/backtest', methods=['POST'])
@track_api_usage
def run_backtest():
    """Run backtest on a strategy"""
    try:
        data = request.get_json()
        
        # Validate required parameters
        required_params = ['strategy', 'start_date', 'end_date', 'initial_capital']
        for param in required_params:
            if param not in data:
                return jsonify({
                    'success': False,
                    'error': f'Missing required parameter: {param}'
                }), 400
        
        # Run backtest (you'd integrate with your actual backtest logic)
        # For now, return mock results
        results = {
            'strategy': data['strategy'],
            'period': f"{data['start_date']} to {data['end_date']}",
            'initial_capital': data['initial_capital'],
            'final_capital': data['initial_capital'] * 1.15,  # Mock 15% return
            'total_return': 15.0,
            'max_drawdown': -5.2,
            'win_rate': 68.5,
            'total_trades': 142,
            'profitable_trades': 97,
            'sharpe_ratio': 1.45,
            'results_generated_at': datetime.utcnow().isoformat()
        }
        
        return jsonify({
            'success': True,
            'results': results
        })
        
    except Exception as e:
        logger.error(f"Error running backtest: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to run backtest'
        }), 500

@trading_api_bp.route('/strategies', methods=['GET'])
@track_api_usage
def get_available_strategies():
    """Get list of available trading strategies"""
    try:
        strategies = [
            {
                'id': 'conservative',
                'name': 'Conservative Strategy',
                'description': 'Low-risk strategy focusing on steady returns',
                'risk_level': 'Low',
                'expected_return': '8-12% annually',
                'max_drawdown': '5%',
                'assets': ['stocks', 'forex'],
                'timeframe': 'daily'
            },
            {
                'id': 'balanced',
                'name': 'Balanced Strategy',
                'description': 'Medium-risk strategy with balanced growth',
                'risk_level': 'Medium',
                'expected_return': '15-25% annually',
                'max_drawdown': '10%',
                'assets': ['stocks', 'forex', 'crypto'],
                'timeframe': '4-hourly'
            },
            {
                'id': 'aggressive',
                'name': 'Aggressive Strategy',
                'description': 'High-risk strategy for maximum returns',
                'risk_level': 'High',
                'expected_return': '30-50% annually',
                'max_drawdown': '20%',
                'assets': ['crypto', 'forex'],
                'timeframe': 'hourly'
            }
        ]
        
        return jsonify({
            'success': True,
            'strategies': strategies
        })
        
    except Exception as e:
        logger.error(f"Error getting strategies: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to get strategies'
        }), 500

def generate_signal(asset_type, market_data):
    """Generate simple trading signal based on market data (fallback)"""
    # This is a simplified signal generation used as fallback
    # The unified signal generator should be used when available
    
    price = (market_data.get('price') or 
             market_data.get('rate') or 
             market_data.get('close') or 0)
    
    if price <= 0:
        return None
    
    # Calculate price change if we have historical data
    # For now, use a simple threshold-based approach
    # In a real scenario, you'd calculate change from historical data
    
    # Simple momentum-based signal (very basic fallback)
    # This is just a placeholder - unified generator should handle real signals
    symbol = (market_data.get('symbol') or 
              market_data.get('ticker') or 
              market_data.get('pair') or 'UNKNOWN')
    
    # Return None for now - let unified generator handle signals
    # This function is kept for compatibility but should rarely be used
    return None
