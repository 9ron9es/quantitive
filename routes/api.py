# routes/api.py
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Trade, Portfolio, Asset, MarketData, PriceHistory
from datetime import datetime, timedelta
from decimal import Decimal
import pandas as pd
import numpy as np
import pandas_ta as ta
import logging
import json

api_bp = Blueprint('api', __name__)

# Technical indicator parameters
INDICATOR_PARAMS = {
    'rsi': {'length': 14, 'overbought': 70, 'oversold': 30},
    'macd': {'fast': 12, 'slow': 26, 'signal': 9},
    'bollinger': {'length': 20, 'std': 2},
    'atr': {'length': 14},
    'ema': {'fast': 9, 'medium': 21, 'slow': 50}
}

@api_bp.route('/market/analyze/<symbol>', methods=['GET'])
@jwt_required()
def analyze_market(symbol):
    """Get technical analysis for a symbol"""
    try:
        # Get time range (default 30 days)
        days = int(request.args.get('days', 30))
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Get price history
        history = PriceHistory.query.filter(
            PriceHistory.asset.has(symbol=symbol),
            PriceHistory.timestamp.between(start_date, end_date)
        ).order_by(PriceHistory.timestamp).all()
        
        if not history:
            return jsonify({"error": "No price data available"}), 404
        
        # Convert to DataFrame
        df = pd.DataFrame([{
            'timestamp': h.timestamp,
            'open': float(h.open),
            'high': float(h.high),
            'low': float(h.low),
            'close': float(h.close),
            'volume': float(h.volume) if h.volume else 0
        } for h in history])
        
        # Calculate indicators
        # RSI
        df['rsi'] = ta.rsi(df['close'], length=INDICATOR_PARAMS['rsi']['length'])
        
        # MACD
        macd = ta.macd(df['close'], 
                      fast=INDICATOR_PARAMS['macd']['fast'],
                      slow=INDICATOR_PARAMS['macd']['slow'],
                      signal=INDICATOR_PARAMS['macd']['signal'])
        df = pd.concat([df, macd], axis=1)
        
        # Bollinger Bands
        bollinger = ta.bbands(df['close'], 
                             length=INDICATOR_PARAMS['bollinger']['length'],
                             std=INDICATOR_PARAMS['bollinger']['std'])
        df = pd.concat([df, bollinger], axis=1)
        
        # ATR
        df['atr'] = ta.atr(df['high'], df['low'], df['close'], 
                          length=INDICATOR_PARAMS['atr']['length'])
        
        # Moving Averages
        df['ema_fast'] = ta.ema(df['close'], length=INDICATOR_PARAMS['ema']['fast'])
        df['ema_medium'] = ta.ema(df['close'], length=INDICATOR_PARAMS['ema']['medium'])
        df['ema_slow'] = ta.ema(df['close'], length=INDICATOR_PARAMS['ema']['slow'])
        
        # Get the latest values
        latest = df.iloc[-1].to_dict()
        
        # Generate signals
        signals = {
            'rsi': {
                'value': latest.get('rsi'),
                'signal': 'overbought' if latest.get('rsi') > INDICATOR_PARAMS['rsi']['overbought'] 
                         else 'oversold' if latest.get('rsi') < INDICATOR_PARAMS['rsi']['oversold'] 
                         else 'neutral'
            },
            'macd': {
                'value': latest.get('MACD_12_26_9'),
                'signal': latest.get('MACDs_12_26_9'),
                'histogram': latest.get('MACDh_12_26_9'),
                'signal_cross': 'bullish' if latest.get('MACD_12_26_9') > latest.get('MACDs_12_26_9') 
                               and df.iloc[-2]['MACD_12_26_9'] <= df.iloc[-2]['MACDs_12_26_9']
                               else 'bearish' if latest.get('MACD_12_26_9') < latest.get('MACDs_12_26_9') 
                               and df.iloc[-2]['MACD_12_26_9'] >= df.iloc[-2]['MACDs_12_26_9']
                               else 'none'
            },
            'bollinger': {
                'upper': latest.get(f'BBU_{INDICATOR_PARAMS["bollinger"]["length"]}_2.0'),
                'middle': latest.get(f'BBM_{INDICATOR_PARAMS["bollinger"]["length"]}_2.0'),
                'lower': latest.get(f'BBL_{INDICATOR_PARAMS["bollinger"]["length"]}_2.0'),
                'signal': 'oversold' if latest['close'] < latest.get(f'BBL_{INDICATOR_PARAMS["bollinger"]["length"]}_2.0')
                          else 'overbought' if latest['close'] > latest.get(f'BBU_{INDICATOR_PARAMS["bollinger"]["length"]}_2.0')
                          else 'neutral'
            },
            'ema': {
                'trend': 'uptrend' if latest['ema_fast'] > latest['ema_medium'] > latest['ema_slow']
                         else 'downtrend' if latest['ema_fast'] < latest['ema_medium'] < latest['ema_slow']
                         else 'sideways'
            }
        }
        
        # Generate trade recommendation
        recommendation = generate_trade_recommendation(signals, latest)
        
        return jsonify({
            'symbol': symbol,
            'price': latest['close'],
            'signals': signals,
            'recommendation': recommendation,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        current_app.logger.error(f"Error analyzing market: {str(e)}")
        return jsonify({"error": "Failed to analyze market"}), 500

def generate_trade_recommendation(signals, latest_price):
    """Generate trade recommendation based on multiple indicators"""
    score = 0
    reasons = []
    
    # RSI
    if signals['rsi']['signal'] == 'oversold':
        score += 1
        reasons.append("RSI indicates oversold condition")
    elif signals['rsi']['signal'] == 'overbought':
        score -= 1
        reasons.append("RSI indicates overbought condition")
    
    # MACD
    if signals['macd']['signal_cross'] == 'bullish':
        score += 1.5
        reasons.append("MACD shows bullish crossover")
    elif signals['macd']['signal_cross'] == 'bearish':
        score -= 1.5
        reasons.append("MACD shows bearish crossover")
    
    # Bollinger Bands
    if signals['bollinger']['signal'] == 'oversold':
        score += 1.2
        reasons.append("Price near lower Bollinger Band")
    elif signals['bollinger']['signal'] == 'overbought':
        score -= 1.2
        reasons.append("Price near upper Bollinger Band")
    
    # EMA Trend
    if signals['ema']['trend'] == 'uptrend':
        score += 1
        reasons.append("EMA shows uptrend")
    elif signals['ema']['trend'] == 'downtrend':
        score -= 1
        reasons.append("EMA shows downtrend")
    
    # Generate recommendation
    if score >= 2:
        return {
            'action': 'BUY',
            'confidence': min(score / 5 * 100, 100),
            'reasons': reasons,
            'entry': latest_price['close'],
            'stop_loss': latest_price['close'] * 0.98,  # 2% stop loss
            'take_profit': latest_price['close'] * 1.04  # 4% take profit
        }
    elif score <= -2:
        return {
            'action': 'SELL',
            'confidence': min(abs(score) / 5 * 100, 100),
            'reasons': reasons,
            'entry': latest_price['close'],
            'stop_loss': latest_price['close'] * 1.02,  # 2% stop loss
            'take_profit': latest_price['close'] * 0.96  # 4% take profit
        }
    else:
        return {
            'action': 'HOLD',
            'confidence': 100 - (abs(score) / 2 * 100),
            'reasons': ['No clear trading signal'] if not reasons else reasons
        }

@api_bp.route('/trading/execute', methods=['POST'])
@jwt_required()
def execute_trade():
    """Execute a trade based on strategy"""
    user_id = get_jwt_identity()
    data = request.get_json()
    
    # Validate input
    required_fields = ['symbol', 'action', 'amount']
    if not all(field in data for field in required_fields):
        return jsonify({"error": "Missing required fields"}), 400
    
    try:
        # Get user's portfolio
        portfolio = Portfolio.query.filter_by(user_id=user_id).first()
        if not portfolio:
            return jsonify({"error": "Portfolio not found"}), 404
        
        # Get current price
        asset = Asset.query.filter_by(symbol=data['symbol']).first()
        if not asset:
            return jsonify({"error": "Asset not found"}), 404
        
        current_price = asset.current_price
        if not current_price:
            return jsonify({"error": "Could not get current price"}), 400
        
        # Calculate position size based on risk management
        position_size = calculate_position_size(
            portfolio.current_balance,
            float(data.get('risk_percent', 1)),  # Default 1% risk
            current_price,
            float(data.get('stop_loss_pct', 0.02))  # Default 2% stop loss
        )
        
        # Ensure we don't exceed available balance
        max_affordable = float(portfolio.current_balance) * 0.99 / current_price  # Leave 1% buffer
        position_size = min(position_size, max_affordable)
        
        if position_size <= 0:
            return jsonify({"error": "Insufficient balance"}), 400
        
        # Create trade
        trade = Trade(
            user_id=user_id,
            portfolio_id=portfolio.id,
            symbol=data['symbol'],
            action=data['action'].upper(),
            amount=position_size,
            entry_price=current_price,
            stop_loss=current_price * (1 - float(data.get('stop_loss_pct', 0.02))),
            take_profit=current_price * (1 + float(data.get('take_profit_pct', 0.04))),
            status='OPEN'
        )
        
        # Update portfolio
        portfolio.current_balance -= position_size * current_price  # Reserve funds
        portfolio.open_trades_count += 1
        
        db.session.add(trade)
        db.session.commit()
        
        # Log the trade
        current_app.logger.info(
            f"Trade executed - User: {user_id}, Symbol: {data['symbol']}, "
            f"Action: {data['action']}, Amount: {position_size}, "
            f"Price: {current_price}"
        )
        
        return jsonify({
            "message": "Trade executed successfully",
            "trade_id": trade.id,
            "symbol": data['symbol'],
            "action": data['action'],
            "amount": position_size,
            "price": current_price,
            "value": position_size * current_price
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error executing trade: {str(e)}")
        return jsonify({"error": "Failed to execute trade"}), 500

def calculate_position_size(balance, risk_percent, entry_price, stop_loss_pct):
    """Calculate position size based on risk management"""
    risk_amount = float(balance) * (risk_percent / 100)
    risk_per_share = entry_price * stop_loss_pct
    position_size = risk_amount / risk_per_share
    return round(position_size, 8)  # Round to 8 decimal places

@api_bp.route('/trading/close/<int:trade_id>', methods=['POST'])
@jwt_required()
def close_trade(trade_id):
    """Close an open trade"""
    user_id = get_jwt_identity()
    
    try:
        # Get the trade
        trade = Trade.query.filter_by(
            id=trade_id,
            user_id=user_id,
            status='OPEN'
        ).first()
        
        if not trade:
            return jsonify({"error": "Trade not found or already closed"}), 404
        
        # Get current price
        asset = Asset.query.filter_by(symbol=trade.symbol).first()
        if not asset:
            return jsonify({"error": "Asset not found"}), 404
        
        exit_price = asset.current_price
        if not exit_price:
            return jsonify({"error": "Could not get current price"}), 400
        
        # Calculate P&L
        if trade.action == 'BUY':
            pnl = (exit_price - trade.entry_price) * trade.amount
        else:  # SELL
            pnl = (trade.entry_price - exit_price) * trade.amount
        
        pnl_percent = (pnl / (trade.entry_price * trade.amount)) * 100
        
        # Update trade
        trade.exit_price = exit_price
        trade.pnl = pnl
        trade.pnl_percent = pnl_percent
        trade.status = 'CLOSED'
        trade.closed_at = datetime.utcnow()
        
        # Update portfolio
        portfolio = Portfolio.query.get(trade.portfolio_id)
        portfolio.current_balance += (trade.amount * exit_price) + pnl
        portfolio.open_trades_count -= 1
        portfolio.total_trades += 1
        portfolio.total_pnl += pnl
        
        if pnl > 0:
            portfolio.winning_trades += 1
        else:
            portfolio.losing_trades += 1
        
        # Update win rate
        if portfolio.total_trades > 0:
            portfolio.win_rate = (portfolio.winning_trades / portfolio.total_trades) * 100
        
        db.session.commit()
        
        # Log the trade closure
        current_app.logger.info(
            f"Trade closed - ID: {trade.id}, Symbol: {trade.symbol}, "
            f"P&L: {pnl} ({pnl_percent:.2f}%)"
        )
        
        return jsonify({
            "message": "Trade closed successfully",
            "trade_id": trade.id,
            "symbol": trade.symbol,
            "action": trade.action,
            "amount": float(trade.amount),
            "entry_price": float(trade.entry_price),
            "exit_price": float(exit_price),
            "pnl": float(pnl),
            "pnl_percent": float(pnl_percent)
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error closing trade: {str(e)}")
        return jsonify({"error": "Failed to close trade"}), 500

@api_bp.route('/portfolio/performance', methods=['GET'])
@jwt_required()
def get_portfolio_performance():
    """Get portfolio performance metrics"""
    user_id = get_jwt_identity()
    
    try:
        portfolio = Portfolio.query.filter_by(user_id=user_id).first()
        if not portfolio:
            return jsonify({"error": "Portfolio not found"}), 404
        
        # Calculate additional metrics
        total_invested = portfolio.current_balance
        for trade in Trade.query.filter_by(portfolio_id=portfolio.id, status='OPEN').all():
            total_invested += trade.amount * trade.entry_price
        
        return jsonify({
            "balance": float(portfolio.current_balance),
            "total_invested": float(total_invested),
            "total_pnl": float(portfolio.total_pnl),
            "total_trades": portfolio.total_trades,
            "win_rate": float(portfolio.win_rate) if hasattr(portfolio, 'win_rate') else 0,
            "open_trades": portfolio.open_trades_count,
            "winning_trades": portfolio.winning_trades,
            "losing_trades": portfolio.losing_trades,
            "avg_win": float(portfolio.avg_win) if hasattr(portfolio, 'avg_win') else 0,
            "avg_loss": float(portfolio.avg_loss) if hasattr(portfolio, 'avg_loss') else 0,
            "max_drawdown": float(portfolio.max_drawdown) if hasattr(portfolio, 'max_drawdown') else 0,
            "sharpe_ratio": float(portfolio.sharpe_ratio) if hasattr(portfolio, 'sharpe_ratio') else 0
        })
        
    except Exception as e:
        current_app.logger.error(f"Error fetching portfolio performance: {str(e)}")
        return jsonify({"error": "Failed to fetch portfolio performance"}), 500

@api_bp.route('/market/watchlist', methods=['GET'])
@jwt_required()
def get_watchlist():
    """Get watchlist with technical analysis"""
    try:
        # Get list of assets to analyze
        watchlist = [
            'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'SOLUSDT', 'XRPUSDT',
            'EURUSD=X', 'GBPUSD=X', 'USDJPY=X', 'AUDUSD=X',
            'SPY', 'QQQ', 'AAPL', 'MSFT', 'GOOGL'
        ]
        
        analysis = []
        for symbol in watchlist:
            try:
                # Get asset data
                asset = Asset.query.filter_by(symbol=symbol).first()
                if not asset:
                    continue
                
                # Get latest price
                latest_price = asset.current_price or 0
                price_change = asset.price_change_24h or 0
                price_change_percent = asset.price_change_percent_24h or 0
                
                # Get technical analysis
                analysis_url = f"http://localhost:5000/api/market/analyze/{symbol}?days=30"
                # In a real app, you would make an HTTP request to your own endpoint
                # For now, we'll just include basic data
                analysis.append({
                    'symbol': symbol,
                    'name': asset.name,
                    'price': float(latest_price),
                    'price_change_24h': float(price_change),
                    'price_change_24h_percent': float(price_change_percent),
                    'volume_24h': float(asset.volume_24h) if asset.volume_24h else 0,
                    'market_cap': float(asset.market_cap) if asset.market_cap else 0,
                    'analysis': {
                        'rsi': None,
                        'macd': None,
                        'bollinger': None,
                        'recommendation': 'N/A'
                    }
                })
            except Exception as e:
                current_app.logger.error(f"Error analyzing {symbol}: {str(e)}")
                continue
        
        return jsonify(analysis)
        
    except Exception as e:
        current_app.logger.error(f"Error fetching watchlist: {str(e)}")
        return jsonify({"error": "Failed to fetch watchlist"}), 500