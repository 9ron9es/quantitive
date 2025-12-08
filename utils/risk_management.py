"""
Advanced risk management utilities for trading system
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import threading
from dataclasses import dataclass


@dataclass
class RiskMetrics:
    """Risk metrics for a position"""
    position_size: float
    stop_loss_distance: float
    take_profit_distance: float
    risk_amount: float
    reward_amount: float
    risk_reward_ratio: float
    volatility_adjustment: float
    liquidity_score: float
    correlation_risk: float


class AdaptiveRiskManager:
    """Dynamic risk management that adapts to market conditions"""
    
    def __init__(self, initial_config: Dict[str, Any] = None):
        self.config = initial_config or self._default_config()
        self._lock = threading.RLock()
        self._market_volatility = {}
        self._position_correlations = {}
        self._daily_pnl = 0.0
        self._consecutive_losses = 0
        self._total_exposure = 0.0
        
    def _default_config(self) -> Dict[str, Any]:
        """Default risk management configuration"""
        return {
            'max_risk_per_trade': 0.02,  # 2% per trade
            'max_daily_risk': 0.05,      # 5% daily max
            'max_total_exposure': 0.20,  # 20% total exposure
            'max_correlated_positions': 3,
            'volatility_threshold': 0.03,  # 3% volatility threshold
            'min_risk_reward': 1.5,
            'max_consecutive_losses': 3,
            'position_size_method': 'volatility_adjusted'
        }
    
    def calculate_position_size(
        self, 
        account_balance: float,
        asset_type: str,
        current_price: float,
        stop_loss_distance: float,
        volatility: float = None,
        symbol: str = None
    ) -> Tuple[float, RiskMetrics]:
        """
        Calculate optimal position size with multiple risk factors
        
        Returns:
            Tuple of (position_size, risk_metrics)
        """
        with self._lock:
            # Base position size calculation
            base_risk_amount = account_balance * self.config['max_risk_per_trade']
            
            # Volatility adjustment
            if volatility is None:
                volatility = self._estimate_volatility(asset_type, current_price)
            
            volatility_factor = self._calculate_volatility_factor(volatility)
            adjusted_risk_amount = base_risk_amount * volatility_factor
            
            # Calculate position size
            if stop_loss_distance > 0:
                position_size = adjusted_risk_amount / stop_loss_distance
            else:
                position_size = 0
            
            # Apply additional constraints
            position_size = self._apply_position_constraints(
                position_size, account_balance, asset_type, current_price
            )
            
            # Calculate comprehensive risk metrics
            risk_metrics = RiskMetrics(
                position_size=position_size,
                stop_loss_distance=stop_loss_distance,
                take_profit_distance=stop_loss_distance * self.config['min_risk_reward'],
                risk_amount=position_size * stop_loss_distance,
                reward_amount=position_size * stop_loss_distance * self.config['min_risk_reward'],
                risk_reward_ratio=self.config['min_risk_reward'],
                volatility_adjustment=volatility_factor,
                liquidity_score=self._assess_liquidity(asset_type, symbol),
                correlation_risk=self._calculate_correlation_risk(asset_type, symbol)
            )
            
            return position_size, risk_metrics
    
    def _estimate_volatility(self, asset_type: str, current_price: float) -> float:
        """Estimate current market volatility"""
        # Use cached volatility or calculate default
        if asset_type in self._market_volatility:
            return self._market_volatility[asset_type]
        
        # Default volatility estimates by asset type
        default_volatilities = {
            'crypto': 0.04,   # 4% daily volatility
            'forex': 0.01,    # 1% daily volatility
            'stocks': 0.02    # 2% daily volatility
        }
        
        return default_volatilities.get(asset_type, 0.02)
    
    def _calculate_volatility_factor(self, volatility: float) -> float:
        """Calculate position size adjustment based on volatility"""
        threshold = self.config['volatility_threshold']
        
        if volatility > threshold * 2:  # Very high volatility
            return 0.5  # Reduce position by 50%
        elif volatility > threshold:  # High volatility
            return 0.7  # Reduce position by 30%
        elif volatility < threshold * 0.5:  # Low volatility
            return 1.2  # Increase position by 20%
        else:  # Normal volatility
            return 1.0
    
    def _apply_position_constraints(
        self, 
        position_size: float, 
        account_balance: float,
        asset_type: str, 
        current_price: float
    ) -> float:
        """Apply various position size constraints"""
        
        # Maximum position size constraints by asset type
        max_position_ratios = {
            'crypto': 0.10,   # Max 10% of account in one crypto position
            'forex': 0.05,    # Max 5% of account in one forex position
            'stocks': 0.08    # Max 8% of account in one stock position
        }
        
        max_ratio = max_position_ratios.get(asset_type, 0.05)
        max_position_value = account_balance * max_ratio
        
        # Convert position size to monetary value and constrain
        position_value = position_size * current_price
        if position_value > max_position_value:
            position_size = max_position_value / current_price
        
        # Minimum position size (avoid tiny positions)
        min_position_value = account_balance * 0.001  # 0.1% minimum
        if position_value < min_position_value:
            position_size = 0  # Don't take position if too small
        
        return position_size
    
    def _assess_liquidity(self, asset_type: str, symbol: str = None) -> float:
        """Assess liquidity score (0-1, higher is better)"""
        # Simplified liquidity assessment
        liquidity_scores = {
            'crypto': 0.8,   # Generally good liquidity for major pairs
            'forex': 0.9,    # Excellent liquidity for major pairs
            'stocks': 0.7    # Good liquidity for major stocks
        }
        
        base_score = liquidity_scores.get(asset_type, 0.5)
        
        # Adjust for specific symbols if needed
        if symbol:
            # Could add symbol-specific liquidity adjustments here
            pass
        
        return base_score
    
    def _calculate_correlation_risk(self, asset_type: str, symbol: str = None) -> float:
        """Calculate correlation risk with existing positions"""
        # Simplified correlation assessment
        # In a real implementation, this would check against existing positions
        return 0.3  # Default moderate correlation risk
    
    def validate_trade_risk(
        self, 
        account_balance: float,
        trade_metrics: RiskMetrics,
        existing_positions: List[Dict] = None
    ) -> Tuple[bool, str]:
        """
        Validate if trade meets all risk criteria
        
        Returns:
            Tuple of (is_valid, reason)
        """
        with self._lock:
            # Check daily loss limit
            if self._daily_pnl < -account_balance * self.config['max_daily_risk']:
                return False, "Daily loss limit reached"
            
            # Check consecutive losses
            if self._consecutive_losses >= self.config['max_consecutive_losses']:
                return False, f"Too many consecutive losses: {self._consecutive_losses}"
            
            # Check risk amount
            if trade_metrics.risk_amount > account_balance * self.config['max_risk_per_trade']:
                return False, f"Risk too high: {trade_metrics.risk_amount:.2f}"
            
            # Check risk/reward ratio
            if trade_metrics.risk_reward_ratio < self.config['min_risk_reward']:
                return False, f"Risk/reward too low: {trade_metrics.risk_reward_ratio:.2f}"
            
            # Check total exposure
            new_exposure = self._total_exposure + trade_metrics.position_size * trade_metrics.stop_loss_distance
            if new_exposure > account_balance * self.config['max_total_exposure']:
                return False, f"Total exposure too high: {new_exposure:.2f}"
            
            # Check liquidity
            if trade_metrics.liquidity_score < 0.5:
                return False, f"Insufficient liquidity: {trade_metrics.liquidity_score:.2f}"
            
            return True, "Trade approved"
    
    def update_market_volatility(self, asset_type: str, volatility: float) -> None:
        """Update market volatility for adaptive risk management"""
        with self._lock:
            self._market_volatility[asset_type] = volatility
    
    def record_trade_result(self, pnl: float) -> None:
        """Record trade result for adaptive risk management"""
        with self._lock:
            self._daily_pnl += pnl
            
            if pnl < 0:
                self._consecutive_losses += 1
            else:
                self._consecutive_losses = 0
    
    def reset_daily_counters(self) -> None:
        """Reset daily risk counters"""
        with self._lock:
            self._daily_pnl = 0.0
            self._consecutive_losses = 0
    
    def get_risk_summary(self) -> Dict[str, Any]:
        """Get current risk management summary"""
        with self._lock:
            return {
                'daily_pnl': self._daily_pnl,
                'consecutive_losses': self._consecutive_losses,
                'total_exposure': self._total_exposure,
                'market_volatility': self._market_volatility.copy(),
                'config': self.config.copy()
            }


class DynamicStopLossManager:
    """Dynamic stop-loss management based on market conditions"""
    
    def __init__(self):
        self._lock = threading.RLock()
    
    def calculate_dynamic_stop_loss(
        self,
        entry_price: float,
        signal_direction: str,  # 'BUY' or 'SELL'
        atr: float,
        volatility: float = None,
        support_resistance_levels: List[float] = None,
        current_price: float = None
    ) -> Tuple[float, str]:
        """
        Calculate dynamic stop-loss with multiple factors
        
        Returns:
            Tuple of (stop_loss_price, method_used)
        """
        with self._lock:
            if volatility is None:
                volatility = atr / entry_price  # Estimate volatility from ATR
            
            # Method 1: ATR-based stop loss
            atr_stop = self._calculate_atr_stop(entry_price, signal_direction, atr)
            
            # Method 2: Volatility-based stop loss
            vol_stop = self._calculate_volatility_stop(entry_price, signal_direction, volatility)
            
            # Method 3: Support/Resistance based stop loss
            sr_stop = self._calculate_support_resistance_stop(
                entry_price, signal_direction, support_resistance_levels
            )
            
            # Method 4: Trailing stop (if current price provided)
            trailing_stop = None
            if current_price is not None:
                trailing_stop = self._calculate_trailing_stop(
                    current_price, signal_direction, atr
                )
            
            # Choose the best stop loss (most conservative)
            stops = [atr_stop, vol_stop, sr_stop]
            if trailing_stop is not None:
                stops.append(trailing_stop)
            
            # Filter out None values
            valid_stops = [s for s in stops if s is not None]
            
            if not valid_stops:
                # Fallback to ATR stop
                return atr_stop, "atr_fallback"
            
            # For BUY orders, choose the highest stop (closest to entry)
            # For SELL orders, choose the lowest stop (closest to entry)
            if signal_direction == 'BUY':
                best_stop = max(valid_stops)
                method = "max_conservative"
            else:
                best_stop = min(valid_stops)
                method = "min_conservative"
            
            return best_stop, method
    
    def _calculate_atr_stop(self, entry_price: float, direction: str, atr: float) -> float:
        """Calculate ATR-based stop loss"""
        multiplier = 1.5  # Standard ATR multiplier
        
        if direction == 'BUY':
            return entry_price - (atr * multiplier)
        else:
            return entry_price + (atr * multiplier)
    
    def _calculate_volatility_stop(self, entry_price: float, direction: str, volatility: float) -> float:
        """Calculate volatility-based stop loss"""
        # Use 2x volatility as stop distance
        stop_distance = entry_price * volatility * 2
        
        if direction == 'BUY':
            return entry_price - stop_distance
        else:
            return entry_price + stop_distance
    
    def _calculate_support_resistance_stop(
        self, 
        entry_price: float, 
        direction: str, 
        levels: List[float]
    ) -> Optional[float]:
        """Calculate stop loss based on support/resistance levels"""
        if not levels:
            return None
        
        if direction == 'BUY':
            # Find nearest support below entry
            support_levels = [level for level in levels if level < entry_price]
            if support_levels:
                return max(support_levels)
        else:
            # Find nearest resistance above entry
            resistance_levels = [level for level in levels if level > entry_price]
            if resistance_levels:
                return min(resistance_levels)
        
        return None
    
    def _calculate_trailing_stop(self, current_price: float, direction: str, atr: float) -> float:
        """Calculate trailing stop loss"""
        multiplier = 2.0  # Trailing stop multiplier
        
        if direction == 'BUY':
            return current_price - (atr * multiplier)
        else:
            return current_price + (atr * multiplier)


class PortfolioRiskAnalyzer:
    """Analyze portfolio-level risk"""
    
    def __init__(self):
        self._lock = threading.RLock()
    
    def calculate_portfolio_risk(
        self, 
        positions: List[Dict[str, Any]], 
        account_balance: float
    ) -> Dict[str, Any]:
        """Calculate comprehensive portfolio risk metrics"""
        with self._lock:
            if not positions:
                return {
                    'total_exposure': 0.0,
                    'total_risk': 0.0,
                    'diversification_score': 1.0,
                    'correlation_risk': 0.0,
                    'leverage_ratio': 0.0
                }
            
            # Calculate total exposure and risk
            total_exposure = sum(pos.get('value', 0) for pos in positions)
            total_risk = sum(pos.get('risk_amount', 0) for pos in positions)
            
            # Calculate diversification score
            asset_types = set(pos.get('asset_type', 'unknown') for pos in positions)
            diversification_score = min(len(asset_types) / 3.0, 1.0)  # Normalize to 0-1
            
            # Simplified correlation risk (would need actual correlation matrix in production)
            correlation_risk = max(0, 1.0 - diversification_score)
            
            # Calculate leverage ratio
            leverage_ratio = total_exposure / account_balance if account_balance > 0 else 0
            
            return {
                'total_exposure': total_exposure,
                'total_risk': total_risk,
                'diversification_score': diversification_score,
                'correlation_risk': correlation_risk,
                'leverage_ratio': leverage_ratio,
                'position_count': len(positions),
                'asset_types': list(asset_types)
            }


# Global risk management instances
adaptive_risk_manager = AdaptiveRiskManager()
dynamic_stop_manager = DynamicStopLossManager()
portfolio_analyzer = PortfolioRiskAnalyzer()
