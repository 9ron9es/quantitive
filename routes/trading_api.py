# routes/trading_api.py
from flask import Blueprint, jsonify, request
from routes.api_access import track_api_usage
from main_scout import load_account_state, get_latest_prices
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
        # Get latest market data
        market_data = get_market_data()
        
        # Generate signals (simplified version - you'd integrate with your actual signal logic)
        signals = []
        
        for asset_type, data in market_data.items():
            if isinstance(data, list) and len(data) > 0:
                latest = data[-1]  # Get latest data point
                
                # Generate signal based on your trading logic
                signal = generate_signal(asset_type, latest)
                if signal:
                    signals.append(signal)
        
        return jsonify({
            'success': True,
            'timestamp': datetime.utcnow().isoformat(),
            'signals': signals
        })
        
    except Exception as e:
        logger.error(f"Error generating signals: {e}")
        return jsonify({
            'success': False,
            'error': 'Failed to generate signals'
        }), 500

@trading_api_bp.route('/account', methods=['GET'])
@track_api_usage
def get_account_info():
    """Get account information and performance"""
    try:
        balance, trades, wins, pnl = load_account_state()
        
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
    """Generate trading signal based on market data"""
    # This is a simplified signal generation
    # You'd integrate with your actual trading signal logic here
    
    price = market_data.get('price', 0)
    change = market_data.get('change', 0)
    
    # Simple signal logic (replace with your actual algorithm)
    if change > 2.0:  # Price up more than 2%
        return {
            'asset_type': asset_type,
            'symbol': market_data.get('symbol', 'UNKNOWN'),
            'signal': 'BUY',
            'confidence': min(85, 50 + abs(change) * 10),
            'entry_price': price,
            'stop_loss': price * 0.95,  # 5% stop loss
            'take_profit': price * 1.10,  # 10% take profit
            'reason': f'Positive momentum: {change:.2f}% change',
            'timestamp': datetime.utcnow().isoformat()
        }
    elif change < -2.0:  # Price down more than 2%
        return {
            'asset_type': asset_type,
            'symbol': market_data.get('symbol', 'UNKNOWN'),
            'signal': 'SELL',
            'confidence': min(85, 50 + abs(change) * 10),
            'entry_price': price,
            'stop_loss': price * 1.05,  # 5% stop loss
            'take_profit': price * 0.90,  # 10% take profit
            'reason': f'Negative momentum: {change:.2f}% change',
            'timestamp': datetime.utcnow().isoformat()
        }
    
    return None  # No signal
