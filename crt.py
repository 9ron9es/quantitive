import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import json
from pathlib import Path
from tjr_liquidity import build_tjr_context, LiquidityPool, OrderBlock, LiquiditySweep

class CRTTradingSystem:
    """
    CRT (Candle Range Trading) System using high timeframes and liquidity analysis
    Combines multi-timeframe analysis with liquidity sweep detection for optimal entries
    """
    
    def __init__(self, config_file: Optional[str] = None):
        self.config = self._load_config(config_file)
        self.positions = []
        self.trade_history = []
        self.base_dir = Path(__file__).parent
        
    def _load_config(self, config_file: Optional[str]) -> Dict:
        """Load CRT configuration or use defaults"""
        default_config = {
            "timeframes": {
                "htf": "4H",  # High timeframe for structure
                "mtf": "1H",  # Medium timeframe for entries  
                "ltf": "15m"  # Low timeframe for precision
            },
            "risk_management": {
                "max_risk_per_trade": 0.02,  # 2% risk
                "max_daily_risk": 0.05,       # 5% daily max
                "rr_ratio": 1.5,              # Risk:Reward ratio
                "max_positions": 3
            },
            "crt_parameters": {
                "min_candle_range_pct": 0.5,   # Minimum candle range as % of ATR
                "breakout_confirmation": True,  # Require breakout confirmation
                "volume_threshold": 1.2,       # Volume must be 1.2x average
                "sweep_threshold": 0.3         # Liquidity sweep threshold
            },
            "liquidity_filters": {
                "min_pool_touches": 3,
                "pool_distance_pct": 0.5,     # Max distance from liquidity pools
                "order_block_min_displacement": 1.5
            }
        }
        
        if config_file and Path(config_file).exists():
            try:
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
            except Exception as e:
                print(f"Error loading config file: {e}")
        
        return default_config
    
    def analyze_market_structure(self, df: pd.DataFrame, timeframe: str = "4H") -> Dict:
        """Analyze market structure on high timeframe"""
        if len(df) < 100:
            return {"status": "insufficient_data"}
        
        # Calculate key levels
        high = df['high'].rolling(20).max()
        low = df['low'].rolling(20).min()
        
        # Identify market phases
        sma_50 = df['close'].rolling(50).mean()
        sma_200 = df['close'].rolling(200).mean()
        
        current_price = df['close'].iloc[-1]
        
        # Determine trend
        if sma_50.iloc[-1] > sma_200.iloc[-1] and current_price > sma_50.iloc[-1]:
            trend = "bullish"
        elif sma_50.iloc[-1] < sma_200.iloc[-1] and current_price < sma_50.iloc[-1]:
            trend = "bearish"
        else:
            trend = "sideways"
        
        # Find key support/resistance levels
        resistance_levels = []
        support_levels = []
        
        for i in range(20, len(df) - 20):
            # Resistance: local high with touches
            if df['high'].iloc[i] == df['high'].iloc[i-10:i+10].max():
                touches = sum(1 for j in range(max(0, i-50), min(len(df), i+50)) 
                            if abs(df['high'].iloc[j] - df['high'].iloc[i]) / df['high'].iloc[i] < 0.01)
                if touches >= 2:
                    resistance_levels.append(df['high'].iloc[i])
            
            # Support: local low with touches  
            if df['low'].iloc[i] == df['low'].iloc[i-10:i+10].min():
                touches = sum(1 for j in range(max(0, i-50), min(len(df), i+50))
                            if abs(df['low'].iloc[j] - df['low'].iloc[i]) / df['low'].iloc[i] < 0.01)
                if touches >= 2:
                    support_levels.append(df['low'].iloc[i])
        
        return {
            "status": "success",
            "trend": trend,
            "current_price": current_price,
            "resistance_levels": sorted(resistance_levels, reverse=True)[:5],
            "support_levels": sorted(support_levels)[:5],
            "sma_50": sma_50.iloc[-1],
            "sma_200": sma_200.iloc[-1],
            "timeframe": timeframe
        }
    
    def identify_crt_setups(self, df_htf: pd.DataFrame, df_mtf: pd.DataFrame, 
                           liquidity_context: Dict) -> List[Dict]:
        """Identify CRT setups using multi-timeframe analysis"""
        setups = []
        
        if len(df_mtf) < 50:
            return setups
        
        # Get HTF structure
        htf_structure = self.analyze_market_structure(df_htf)
        if htf_structure["status"] != "success":
            return setups
        
        current_price = df_mtf['close'].iloc[-1]
        
        # Analyze recent candles for CRT patterns
        for i in range(10, len(df_mtf)):
            candle = df_mtf.iloc[i]
            prev_candle = df_mtf.iloc[i-1]
            
            # Calculate candle range
            candle_range = (candle['high'] - candle['low']) / candle['close'] * 100
            body_size = abs(candle['close'] - candle['open']) / candle['close'] * 100
            
            # Volume analysis
            avg_volume = df_mtf['volume'].rolling(20).mean().iloc[i]
            current_volume = candle['volume']
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1
            
            # CRT criteria
            min_range = self.config["crt_parameters"]["min_candle_range_pct"]
            vol_threshold = self.config["crt_parameters"]["volume_threshold"]
            
            if (candle_range >= min_range and 
                volume_ratio >= vol_threshold and
                body_size >= candle_range * 0.3):  # Body must be 30%+ of range
                
                # Determine setup direction based on HTF trend and liquidity
                setup_direction = self._determine_setup_direction(
                    htf_structure, liquidity_context, candle, current_price
                )
                
                if setup_direction:
                    setup = {
                        "type": f"CRT_{setup_direction.upper()}",
                        "timeframe": self.config["timeframes"]["mtf"],
                        "entry_price": current_price,
                        "candle_high": candle['high'],
                        "candle_low": candle['low'],
                        "candle_range_pct": candle_range,
                        "volume_ratio": volume_ratio,
                        "body_size_pct": body_size,
                        "htf_trend": htf_structure["trend"],
                        "confidence": self._calculate_setup_confidence(
                            htf_structure, liquidity_context, candle, setup_direction
                        ),
                        "timestamp": df_mtf.index[i] if hasattr(df_mtf.index[i], 'isoformat') 
                                   else str(df_mtf.index[i])
                    }
                    
                    # Add liquidity context
                    setup.update(self._add_liquidity_context(liquidity_context, setup_direction))
                    
                    # Add risk levels
                    setup.update(self._calculate_risk_levels(setup, htf_structure))
                    
                    setups.append(setup)
        
        # Filter and rank setups
        setups = [s for s in setups if s["confidence"] >= 0.6]
        setups.sort(key=lambda x: x["confidence"], reverse=True)
        
        return setups[:3]  # Return top 3 setups
    
    def _determine_setup_direction(self, htf_structure: Dict, liquidity_context: Dict, 
                                  candle: pd.Series, current_price: float) -> Optional[str]:
        """Determine CRT setup direction based on HTF trend and liquidity"""
        
        # Get liquidity bias from TJR analysis
        liquidity_bias = liquidity_context.get("bias", "neutral")
        confidence = liquidity_context.get("confidence", 0.0)
        
        # Check for recent liquidity sweeps
        recent_sweeps = liquidity_context.get("recent_sweeps", [])
        bullish_sweep = any(s.get("direction") == "bullish" for s in recent_sweeps[-3:])
        bearish_sweep = any(s.get("direction") == "bearish" for s in recent_sweeps[-3:])
        
        # HTF trend alignment
        htf_trend = htf_structure.get("trend", "sideways")
        
        # Decision logic
        if htf_trend == "bullish" and liquidity_bias == "bullish" and confidence > 0.6:
            return "long"
        elif htf_trend == "bearish" and liquidity_bias == "bearish" and confidence > 0.6:
            return "short"
        elif bullish_sweep and htf_trend in ["bullish", "sideways"]:
            return "long"
        elif bearish_sweep and htf_trend in ["bearish", "sideways"]:
            return "short"
        
        return None
    
    def _calculate_setup_confidence(self, htf_structure: Dict, liquidity_context: Dict,
                                   candle: pd.Series, direction: str) -> float:
        """Calculate confidence score for CRT setup"""
        confidence = 0.0
        
        # HTF trend alignment (40% weight)
        htf_trend = htf_structure.get("trend", "sideways")
        if (direction == "long" and htf_trend == "bullish") or \
           (direction == "short" and htf_trend == "bearish"):
            confidence += 0.4
        elif htf_trend == "sideways":
            confidence += 0.2
        
        # Liquidity confirmation (30% weight)
        liquidity_bias = liquidity_context.get("bias", "neutral")
        liquidity_confidence = liquidity_context.get("confidence", 0.0)
        if liquidity_bias == direction:
            confidence += 0.3 * liquidity_confidence
        
        # Recent sweeps (20% weight)
        recent_sweeps = liquidity_context.get("recent_sweeps", [])
        directional_sweeps = [s for s in recent_sweeps[-3:] if s.get("direction") == direction]
        if directional_sweeps:
            confidence += 0.2
        
        # Candle strength (10% weight)
        body_ratio = abs(candle['close'] - candle['open']) / (candle['high'] - candle['low'])
        if body_ratio > 0.6:  # Strong candle
            confidence += 0.1
        elif body_ratio > 0.4:
            confidence += 0.05
        
        return min(confidence, 1.0)
    
    def _add_liquidity_context(self, liquidity_context: Dict, direction: str) -> Dict:
        """Add relevant liquidity context to setup"""
        pools = liquidity_context.get("liquidity_pools", [])
        order_blocks = liquidity_context.get("order_blocks", [])
        
        # Find nearest liquidity in the direction of trade
        relevant_pools = []
        for pool in pools:
            if direction == "long" and pool.get("pool_type") == "buy-side":
                relevant_pools.append(pool)
            elif direction == "short" and pool.get("pool_type") == "sell-side":
                relevant_pools.append(pool)
        
        # Find relevant order blocks
        relevant_blocks = [ob for ob in order_blocks if ob.get("block_type") == direction]
        
        return {
            "liquidity_pools": relevant_pools[:3],
            "order_blocks": relevant_blocks[:2],
            "liquidity_bias": liquidity_context.get("bias", "neutral"),
            "liquidity_confidence": liquidity_context.get("confidence", 0.0)
        }
    
    def _calculate_risk_levels(self, setup: Dict, htf_structure: Dict) -> Dict:
        """Calculate entry, stop loss, and take profit levels"""
        direction = setup["type"].split("_")[1].lower()
        entry_price = setup["entry_price"]
        candle_high = setup["candle_high"]
        candle_low = setup["candle_low"]
        
        # Risk:Reward ratio
        rr_ratio = self.config["risk_management"]["rr_ratio"]
        
        if direction == "long":
            # Stop below candle low or nearest support
            support_levels = htf_structure.get("support_levels", [])
            nearest_support = min([s for s in support_levels if s < entry_price], 
                                default=candle_low)
            stop_loss = max(candle_low * 0.98, nearest_support)  # 2% below candle low min
            
            # Calculate position size based on risk
            risk_per_share = entry_price - stop_loss
            take_profit = entry_price + (risk_per_share * rr_ratio)
            
        else:  # short
            # Stop above candle high or nearest resistance
            resistance_levels = htf_structure.get("resistance_levels", [])
            nearest_resistance = min([r for r in resistance_levels if r > entry_price],
                                   default=candle_high)
            stop_loss = min(candle_high * 1.02, nearest_resistance)  # 2% above candle high max
            
            # Calculate position size based on risk
            risk_per_share = stop_loss - entry_price
            take_profit = entry_price - (risk_per_share * rr_ratio)
        
        return {
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "risk_per_share": abs(risk_per_share),
            "risk_pct": abs(risk_per_share / entry_price * 100),
            "reward_pct": abs((take_profit - entry_price) / entry_price * 100)
        }
    
    def execute_trade(self, setup: Dict, account_balance: float) -> Dict:
        """Execute CRT trade with proper risk management"""
        direction = setup["type"].split("_")[1].lower()
        entry_price = setup["entry_price"]
        stop_loss = setup["stop_loss"]
        take_profit = setup["take_profit"]
        risk_pct = setup["risk_pct"]
        
        # Position sizing based on risk
        max_risk_pct = self.config["risk_management"]["max_risk_per_trade"]
        actual_risk_pct = min(risk_pct, max_risk_pct)
        
        # Calculate position size
        risk_amount = account_balance * actual_risk_pct / 100
        position_size = risk_amount / setup["risk_per_share"]
        
        # Create trade record
        trade = {
            "id": len(self.positions) + 1,
            "type": setup["type"],
            "direction": direction,
            "entry_price": entry_price,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "position_size": position_size,
            "risk_amount": risk_amount,
            "risk_pct": actual_risk_pct,
            "confidence": setup["confidence"],
            "status": "open",
            "entry_time": datetime.now().isoformat(),
            "setup_details": setup
        }
        
        self.positions.append(trade)
        
        return trade
    
    def monitor_positions(self, current_data: pd.Series) -> List[Dict]:
        """Monitor open positions and update status"""
        closed_trades = []
        
        for position in self.positions:
            if position["status"] != "open":
                continue
            
            current_price = current_data['close']
            
            # Check if stop loss or take profit hit
            if position["direction"] == "long":
                if current_price <= position["stop_loss"]:
                    position["status"] = "stopped"
                    position["exit_price"] = position["stop_loss"]
                    position["pnl"] = -position["risk_amount"]
                elif current_price >= position["take_profit"]:
                    position["status"] = "profit_target"
                    position["exit_price"] = position["take_profit"]
                    position["pnl"] = position["risk_amount"] * self.config["risk_management"]["rr_ratio"]
            else:  # short
                if current_price >= position["stop_loss"]:
                    position["status"] = "stopped"
                    position["exit_price"] = position["stop_loss"]
                    position["pnl"] = -position["risk_amount"]
                elif current_price <= position["take_profit"]:
                    position["status"] = "profit_target"
                    position["exit_price"] = position["take_profit"]
                    position["pnl"] = position["risk_amount"] * self.config["risk_management"]["rr_ratio"]
            
            # Update position if closed
            if position["status"] != "open":
                position["exit_time"] = datetime.now().isoformat()
                position["pnl_pct"] = (position["pnl"] / (position["position_size"] * position["entry_price"])) * 100
                closed_trades.append(position)
                self.trade_history.append(position)
        
        return closed_trades
    
    def get_performance_metrics(self) -> Dict:
        """Calculate trading performance metrics"""
        if not self.trade_history:
            return {"status": "no_trades"}
        
        total_trades = len(self.trade_history)
        winning_trades = [t for t in self.trade_history if t.get("pnl", 0) > 0]
        losing_trades = [t for t in self.trade_history if t.get("pnl", 0) < 0]
        
        win_rate = len(winning_trades) / total_trades * 100 if total_trades > 0 else 0
        total_pnl = sum(t.get("pnl", 0) for t in self.trade_history)
        avg_win = np.mean([t["pnl"] for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t["pnl"] for t in losing_trades]) if losing_trades else 0
        
        profit_factor = abs(avg_win / avg_loss) if avg_loss != 0 else 0
        
        return {
            "total_trades": total_trades,
            "win_rate": round(win_rate, 2),
            "total_pnl": round(total_pnl, 2),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "profit_factor": round(profit_factor, 2),
            "open_positions": len([p for p in self.positions if p["status"] == "open"]),
            "recent_trades": self.trade_history[-10:]  # Last 10 trades
        }
    
    def run_crt_analysis(self, df_htf: pd.DataFrame, df_mtf: pd.DataFrame, 
                         account_balance: float = 10000) -> Dict:
        """Main CRT analysis function"""
        try:
            # Get liquidity context using TJR analysis
            liquidity_context = build_tjr_context(df_mtf, asset_type="crypto")
            
            # Identify CRT setups
            setups = self.identify_crt_setups(df_htf, df_mtf, liquidity_context)
            
            # Execute trades for high-confidence setups
            new_trades = []
            for setup in setups:
                if (setup["confidence"] >= 0.7 and 
                    len([p for p in self.positions if p["status"] == "open"]) < 
                    self.config["risk_management"]["max_positions"]):
                    
                    trade = self.execute_trade(setup, account_balance)
                    new_trades.append(trade)
            
            # Get performance metrics
            performance = self.get_performance_metrics()
            
            return {
                "status": "success",
                "setups_found": len(setups),
                "crt_setups": setups,
                "new_trades": new_trades,
                "open_positions": [p for p in self.positions if p["status"] == "open"],
                "liquidity_context": liquidity_context,
                "performance": performance,
                "analysis_time": datetime.now().isoformat()
            }
            
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "analysis_time": datetime.now().isoformat()
            }
    
    def save_state(self, filename: str = "crt_state.json"):
        """Save CRT system state"""
        state = {
            "positions": self.positions,
            "trade_history": self.trade_history,
            "config": self.config,
            "timestamp": datetime.now().isoformat()
        }
        
        with open(self.base_dir / filename, 'w') as f:
            json.dump(state, f, indent=2, default=str)
    
    def load_state(self, filename: str = "crt_state.json"):
        """Load CRT system state"""
        state_file = self.base_dir / filename
        if state_file.exists():
            try:
                with open(state_file, 'r') as f:
                    state = json.load(f)
                self.positions = state.get("positions", [])
                self.trade_history = state.get("trade_history", [])
                self.config.update(state.get("config", {}))
                return True
            except Exception as e:
                print(f"Error loading state: {e}")
        return False


# Example usage and testing
if __name__ == "__main__":
    # Initialize CRT system
    crt = CRTTradingSystem()
    
    # Example: Load data (replace with your data loading logic)
    # df_htf = pd.read_csv('BTC_4H.csv')  # 4-hour data
    # df_mtf = pd.read_csv('BTC_1H.csv')  # 1-hour data
    
    print("CRT Trading System initialized")
    print(f"Configuration: {crt.config}")
    
    # Run analysis
    # results = crt.run_crt_analysis(df_htf, df_mtf)
    # print(f"Analysis results: {results}")
