"""
Professional Backtesting Framework

A comprehensive, production-ready backtesting system that combines:
- Unified signal generation (CRT + Liquidity + ML + Scout mode)
- Advanced risk management
- Detailed performance analytics
- Portfolio-level metrics
- Visualization and reporting
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union
import json
from pathlib import Path
import dataclasses
from dataclasses import dataclass, field
import warnings
from enum import Enum

from unified_signal_generator import UnifiedSignalGenerator
from tjr_liquidity import build_tjr_context
from crt import CRTTradingSystem

warnings.filterwarnings('ignore')


class SignalType(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class BacktestConfig:
    """Configuration for backtesting parameters"""
    initial_balance: float = 100_000.0
    risk_per_trade: float = 0.02  # 2% risk per trade
    max_portfolio_risk: float = 0.10  # 10% max portfolio risk
    commission: float = 0.001  # 0.1% commission
    slippage: float = 0.0005  # 0.05% slippage
    benchmark_return: float = 0.05  # Annual benchmark return (5%)
    lookback_period: int = 100  # Days for indicator calculations
    min_trade_size: float = 100.0  # Minimum trade size in USD


@dataclass
class Trade:
    """Trade record with complete details"""
    id: str
    symbol: str
    signal_type: SignalType
    entry_price: float
    exit_price: Optional[float] = None
    entry_time: datetime = field(default_factory=datetime.now)
    exit_time: Optional[datetime] = None
    size: float = 0.0
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    commission_paid: float = 0.0
    pnl: float = 0.0
    pnl_pct: float = 0.0
    status: str = "OPEN"  # OPEN, CLOSED, CANCELLED
    exit_reason: Optional[str] = None  # STOP, TARGET, SIGNAL, TIMEOUT
    metadata: Dict = field(default_factory=dict)


@dataclass
class PortfolioMetrics:
    """Portfolio-level performance metrics"""
    total_return: float = 0.0
    annualized_return: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_duration: int = 0
    volatility: float = 0.0
    beta: float = 0.0
    alpha: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0


class ProfessionalBacktester:
    """
    Professional backtesting engine with comprehensive features
    """
    
    def __init__(self, config: Optional[BacktestConfig] = None):
        self.config = config or BacktestConfig()
        self.signal_generator = UnifiedSignalGenerator()
        self.crt_system = CRTTradingSystem()
        
        # Portfolio state
        self.balance = self.config.initial_balance
        self.equity_curve: List[float] = []
        self.returns: List[float] = []
        self.active_trades: List[Trade] = []
        self.completed_trades: List[Trade] = []
        self.trade_counter = 0
        
        # Performance tracking
        self.daily_returns: List[float] = []
        self.drawdown_values: List[float] = []
        self.running_max_balance = self.config.initial_balance
        
        # Data storage
        self.price_data: pd.DataFrame = pd.DataFrame()
        self.signals: List[Dict] = []
        
    def load_data(self, data_path: Union[str, Path], asset_type: str = "crypto") -> pd.DataFrame:
        """Load and prepare price data for backtesting"""
        data_path = Path(data_path)
        
        if not data_path.exists():
            raise FileNotFoundError(f"Data file not found: {data_path}")
        
        # Load data based on file type
        if data_path.suffix == '.csv':
            df = pd.read_csv(data_path)
        elif data_path.suffix == '.parquet':
            df = pd.read_parquet(data_path)
        else:
            raise ValueError(f"Unsupported file format: {data_path.suffix}")
        
        # Standardize column names
        col_mapping = {
            'timestamp': 'timestamp',
            'event_time': 'timestamp', 
            'time': 'timestamp',
            'date': 'timestamp',
            'close': 'close',
            'rate': 'close',
            'price': 'close',
            'open': 'open',
            'high': 'high', 
            'low': 'low',
            'volume': 'volume'
        }
        
        # Rename columns to standard names
        df = df.rename(columns={k: v for k, v in col_mapping.items() if k in df.columns})
        
        # Ensure required columns exist
        required_cols = ['timestamp', 'close']
        for col in required_cols:
            if col not in df.columns:
                raise ValueError(f"Required column '{col}' not found in data")
        # Fill missing OHLC data if needed
        if 'open' not in df.columns:
            df['open'] = df['close']
        if 'high' not in df.columns:
            df['high'] = df['close']
        if 'low' not in df.columns:
            df['low'] = df['close']
        if 'volume' not in df.columns:
            df['volume'] = 1.0
        # Convert timestamp
        df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
        df = df.dropna(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
        
        # Add technical indicators
        df = self._add_technical_indicators(df)
        
        self.price_data = df
        return df
    
    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add common technical indicators for analysis"""
        try:
            import pandas_ta as ta
            
            # Moving averages
            df['sma_20'] = ta.sma(df['close'], length=20)
            df['sma_50'] = ta.sma(df['close'], length=50)
            df['ema_12'] = ta.ema(df['close'], length=12)
            df['ema_26'] = ta.ema(df['close'], length=26)
            
            # MACD
            macd = ta.macd(df['close'])
            if macd is not None and not macd.empty:
                # Check available columns and use them
                macd_cols = [col for col in macd.columns if 'MACD' in col and 'signal' not in col.lower() and 'hist' not in col.lower()]
                if macd_cols:
                    df['macd'] = macd[macd_cols[0]]
                else:
                    df['macd'] = 0  # Fallback
                
                signal_cols = [col for col in macd.columns if 'signal' in col.lower() or 'MACDs' in col]
                if signal_cols:
                    df['macd_signal'] = macd[signal_cols[0]]
                else:
                    df['macd_signal'] = 0  # Fallback
                
                hist_cols = [col for col in macd.columns if 'hist' in col.lower() or 'MACDh' in col]
                if hist_cols:
                    df['macd_histogram'] = macd[hist_cols[0]]
                else:
                    df['macd_histogram'] = 0  # Fallback
            
            # RSI
            df['rsi'] = ta.rsi(df['close'], length=14)
            
            # Bollinger Bands
            bb = ta.bbands(df['close'], length=20, std=2)
            if bb is not None and not bb.empty:
                # Check available columns and use them
                bb_cols = [col for col in bb.columns if 'BBU' in col or 'upper' in col.lower()]
                if bb_cols:
                    df['bb_upper'] = bb[bb_cols[0]]
                else:
                    df['bb_upper'] = df['close'] * 1.02  # Fallback
                
                bb_middle_cols = [col for col in bb.columns if 'BBM' in col or 'middle' in col.lower()]
                if bb_middle_cols:
                    df['bb_middle'] = bb[bb_middle_cols[0]]
                else:
                    df['bb_middle'] = df['close']  # Fallback
                
                bb_lower_cols = [col for col in bb.columns if 'BBL' in col or 'lower' in col.lower()]
                if bb_lower_cols:
                    df['bb_lower'] = bb[bb_lower_cols[0]]
                else:
                    df['bb_lower'] = df['close'] * 0.98  # Fallback
            
            # ATR
            df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)
            
            # Volume indicators
            df['volume_sma'] = ta.sma(df['volume'], length=20)
            
        except ImportError:
            print("Warning: pandas_ta not available. Technical indicators will be limited.")
            # Basic calculations without pandas_ta
            df['sma_20'] = df['close'].rolling(20).mean()
            df['sma_50'] = df['close'].rolling(50).mean()
            df['rsi'] = self._calculate_rsi(df['close'])
            df['atr'] = self._calculate_atr(df)
        
        return df
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI manually"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate ATR manually"""
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        return true_range.rolling(period).mean()
    
    def generate_signals(self, df: pd.DataFrame) -> List[Dict]:
        """Generate trading signals using unified signal generator"""
        signals = []
        
        for i in range(self.config.lookback_period, len(df)):
            window = df.iloc[:i+1]
            current_row = df.iloc[i]
            
            try:
                # Get unified signal
                signal_data = self.signal_generator.generate_signal(
                    data=window,
                    timestamp=current_row['timestamp'],
                    symbol=self._extract_symbol(current_row)
                )
                
                if signal_data and signal_data.get('signal') != 'HOLD':
                    signals.append({
                        'timestamp': current_row['timestamp'],
                        'signal': signal_data['signal'],
                        'confidence': signal_data.get('confidence', 0.5),
                        'price': current_row['close'],
                        'metadata': signal_data
                    })
                    
            except Exception as e:
                print(f"Error generating signal at {current_row['timestamp']}: {e}")
                continue
        
        self.signals = signals
        return signals
    
    def _extract_symbol(self, row: pd.Series) -> str:
        """Extract symbol from data row"""
        for col in ['symbol', 'pair', 'ticker']:
            if col in row.index and pd.notna(row[col]):
                return str(row[col])
        return 'UNKNOWN'
    
    def run_backtest(self, data_path: Union[str, Path], asset_type: str = "crypto") -> PortfolioMetrics:
        """Run complete backtest simulation"""
        print("Starting professional backtest...")
        
        # Load and prepare data
        df = self.load_data(data_path, asset_type)
        print(f"Loaded {len(df)} data points from {df['timestamp'].min()} to {df['timestamp'].max()}")
        
        # Generate signals
        signals = self.generate_signals(df)
        print(f"Generated {len(signals)} trading signals")
        
        # Run simulation
        signal_idx = 0
        for i in range(self.config.lookback_period, len(df)):
            current_row = df.iloc[i]
            current_time = current_row['timestamp']
            current_price = current_row['close']
            
            # Update equity curve
            current_equity = self.balance + self._calculate_open_trade_pnl(current_price)
            self.equity_curve.append(current_equity)
            
            # Track drawdown
            self.running_max_balance = max(self.running_max_balance, current_equity)
            drawdown = (current_equity - self.running_max_balance) / self.running_max_balance
            self.drawdown_values.append(drawdown)
            
            # Manage existing trades
            self._manage_open_trades(current_row)
            
            # Check for new signals
            while (signal_idx < len(signals) and 
                   signals[signal_idx]['timestamp'] <= current_time):
                
                signal = signals[signal_idx]
                self._process_signal(signal, current_row)
                signal_idx += 1
        
        # Close any remaining open trades
        self._close_all_trades(df.iloc[-1])
        
        # Calculate final metrics
        metrics = self._calculate_portfolio_metrics()
        
        print(f"Backtest completed. Final balance: ${self.balance:,.2f}")
        return metrics
    
    def _process_signal(self, signal: Dict, current_row: pd.Series):
        """Process a trading signal"""
        signal_type = SignalType(signal['signal'])
        confidence = signal.get('confidence', 0.5)
        price = current_row['close']
        
        # Skip if confidence is too low
        if confidence < 0.3:
            return
        
        # Skip if we already have an open trade in the opposite direction
        for trade in self.active_trades:
            if (trade.signal_type == SignalType.BUY and signal_type == SignalType.SELL) or \
               (trade.signal_type == SignalType.SELL and signal_type == SignalType.BUY):
                return  # Close existing trade first
        
        # Calculate position size
        risk_amount = self.balance * self.config.risk_per_trade
        
        # Get stop loss and take profit levels
        stop_loss, take_profit = self._calculate_risk_levels(
            signal_type, price, current_row
        )
        
        if stop_loss is None:
            return
        
        # Calculate position size based on risk
        price_diff = abs(price - stop_loss)
        if price_diff <= 0:
            return
        
        size = risk_amount / price_diff
        
        # Apply commission and slippage
        entry_price = price * (1 + self.config.slippage if signal_type == SignalType.BUY else 1 - self.config.slippage)
        commission = size * entry_price * self.config.commission
        
        # Create trade
        trade = Trade(
            id=f"trade_{self.trade_counter}",
            symbol=self._extract_symbol(current_row),
            signal_type=signal_type,
            entry_price=entry_price,
            entry_time=current_row['timestamp'],
            size=size,
            stop_loss=stop_loss,
            take_profit=take_profit,
            commission_paid=commission,
            metadata=signal.get('metadata', {})
        )
        
        # Update balance (deduct commission)
        self.balance -= commission
        
        self.active_trades.append(trade)
        self.trade_counter += 1
        
        print(f"Opened {signal_type.value} trade at {entry_price:.4f}, size: {size:.2f}")
    
    def _calculate_risk_levels(self, signal_type: SignalType, price: float, row: pd.Series) -> Tuple[Optional[float], Optional[float]]:
        """Calculate stop loss and take profit levels"""
        try:
            atr = row.get('atr', price * 0.02)  # Default 2% ATR if not available
            
            if signal_type == SignalType.BUY:
                stop_loss = price - (atr * 1.5)  # 1.5x ATR stop
                take_profit = price + (atr * 3.0)  # 3x ATR target
            else:  # SELL
                stop_loss = price + (atr * 1.5)
                take_profit = price - (atr * 3.0)
            
            return stop_loss, take_profit
            
        except Exception:
            # Fallback to percentage-based levels
            if signal_type == SignalType.BUY:
                stop_loss = price * 0.98  # 2% stop
                take_profit = price * 1.06  # 6% target
            else:
                stop_loss = price * 1.02
                take_profit = price * 0.94
            
            return stop_loss, take_profit
    
    def _manage_open_trades(self, current_row: pd.Series):
        """Manage and potentially close existing trades"""
        high = current_row['high']
        low = current_row['low']
        close = current_row['close']
        timestamp = current_row['timestamp']
        
        trades_to_close = []
        
        for trade in self.active_trades:
            should_close = False
            exit_price = None
            exit_reason = None
            
            if trade.signal_type == SignalType.BUY:
                if low <= trade.stop_loss:
                    exit_price = trade.stop_loss
                    exit_reason = "STOP"
                    should_close = True
                elif high >= trade.take_profit:
                    exit_price = trade.take_profit
                    exit_reason = "TARGET"
                    should_close = True
            else:  # SELL
                if high >= trade.stop_loss:
                    exit_price = trade.stop_loss
                    exit_reason = "STOP"
                    should_close = True
                elif low <= trade.take_profit:
                    exit_price = trade.take_profit
                    exit_reason = "TARGET"
                    should_close = True
            
            # Time-based exit (optional)
            days_open = (timestamp - trade.entry_time).days
            if days_open > 30:  # Close after 30 days
                exit_price = close
                exit_reason = "TIMEOUT"
                should_close = True
            
            if should_close and exit_price:
                trades_to_close.append((trade, exit_price, exit_reason, timestamp))
        
        # Close marked trades
        for trade, exit_price, exit_reason, timestamp in trades_to_close:
            self._close_trade(trade, exit_price, exit_reason, timestamp)
    
    def _close_trade(self, trade: Trade, exit_price: float, exit_reason: str, timestamp: datetime):
        """Close a trade and update portfolio"""
        # Apply slippage to exit
        if trade.signal_type == SignalType.BUY:
            actual_exit_price = exit_price * (1 - self.config.slippage)
        else:
            actual_exit_price = exit_price * (1 + self.config.slippage)
        
        # Calculate PnL
        if trade.signal_type == SignalType.BUY:
            pnl_per_unit = actual_exit_price - trade.entry_price
        else:
            pnl_per_unit = trade.entry_price - actual_exit_price
        
        pnl = pnl_per_unit * trade.size
        commission = trade.size * actual_exit_price * self.config.commission
        net_pnl = pnl - commission
        
        # Update trade
        trade.exit_price = actual_exit_price
        trade.exit_time = timestamp
        trade.exit_reason = exit_reason
        trade.pnl = net_pnl
        trade.pnl_pct = (net_pnl / (trade.entry_price * trade.size)) * 100
        trade.status = "CLOSED"
        
        # Update portfolio
        self.balance += (trade.size * actual_exit_price) - commission
        self.completed_trades.append(trade)
        self.active_trades.remove(trade)
        
        print(f"Closed {trade.signal_type.value} trade at {actual_exit_price:.4f}, PnL: ${net_pnl:.2f} ({exit_reason})")
    
    def _close_all_trades(self, final_row: pd.Series):
        """Close all remaining open trades at the end of backtest"""
        for trade in self.active_trades[:]:
            self._close_trade(trade, final_row['close'], "END_OF_DATA", final_row['timestamp'])
    
    def _calculate_open_trade_pnl(self, current_price: float) -> float:
        """Calculate unrealized PnL for all open trades"""
        total_pnl = 0.0
        for trade in self.active_trades:
            if trade.signal_type == SignalType.BUY:
                pnl_per_unit = current_price - trade.entry_price
            else:
                pnl_per_unit = trade.entry_price - current_price
            total_pnl += pnl_per_unit * trade.size
        return total_pnl
    
    def _calculate_portfolio_metrics(self) -> PortfolioMetrics:
        """Calculate comprehensive portfolio metrics"""
        if not self.completed_trades:
            return PortfolioMetrics()
        
        # Basic trade statistics
        total_trades = len(self.completed_trades)
        winning_trades = sum(1 for t in self.completed_trades if t.pnl > 0)
        losing_trades = total_trades - winning_trades
        win_rate = winning_trades / total_trades if total_trades > 0 else 0
        
        # PnL statistics
        total_pnl = sum(t.pnl for t in self.completed_trades)
        wins = [t.pnl for t in self.completed_trades if t.pnl > 0]
        losses = [t.pnl for t in self.completed_trades if t.pnl < 0]
        
        avg_win = np.mean(wins) if wins else 0
        avg_loss = np.mean(losses) if losses else 0
        largest_win = max(wins) if wins else 0
        largest_loss = min(losses) if losses else 0
        
        profit_factor = sum(wins) / abs(sum(losses)) if losses else float('inf')
        
        # Portfolio returns
        final_balance = self.balance
        total_return = (final_balance - self.config.initial_balance) / self.config.initial_balance
        
        # Calculate daily returns from equity curve
        if len(self.equity_curve) > 1:
            daily_returns = pd.Series(self.equity_curve).pct_change().dropna()
            self.daily_returns = daily_returns.tolist()
            
            # Annualized metrics (assuming daily data)
            trading_days = len(self.equity_curve)
            years = trading_days / 252  # Approximate trading days per year
            
            annualized_return = (final_balance / self.config.initial_balance) ** (1/years) - 1 if years > 0 else 0
            volatility = daily_returns.std() * np.sqrt(252) if len(daily_returns) > 1 else 0
            
            # Sharpe ratio
            excess_returns = daily_returns - (self.config.benchmark_return / 252)
            sharpe_ratio = excess_returns.mean() / excess_returns.std() * np.sqrt(252) if excess_returns.std() > 0 else 0
            
            # Sortino ratio (downside deviation)
            downside_returns = daily_returns[daily_returns < 0]
            downside_deviation = downside_returns.std() * np.sqrt(252) if len(downside_returns) > 0 else 0
            sortino_ratio = excess_returns.mean() / downside_deviation if downside_deviation > 0 else 0
            
            # Drawdown metrics
            max_drawdown = min(self.drawdown_values) if self.drawdown_values else 0
            
            # Calculate max drawdown duration
            max_duration = 0
            current_duration = 0
            for dd in self.drawdown_values:
                if dd < 0:
                    current_duration += 1
                    max_duration = max(max_duration, current_duration)
                else:
                    current_duration = 0
            
            # Beta and Alpha (simplified - would need benchmark data for accurate calculation)
            beta = 1.0  # Default
            alpha = annualized_return - self.config.benchmark_return
            
        else:
            annualized_return = 0
            volatility = 0
            sharpe_ratio = 0
            sortino_ratio = 0
            max_drawdown = 0
            max_duration = 0
            beta = 1.0
            alpha = 0
        
        return PortfolioMetrics(
            total_return=total_return,
            annualized_return=annualized_return,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            max_drawdown=abs(max_drawdown),
            max_drawdown_duration=max_duration,
            volatility=volatility,
            beta=beta,
            alpha=alpha,
            win_rate=win_rate,
            profit_factor=profit_factor,
            avg_win=avg_win,
            avg_loss=avg_loss,
            largest_win=largest_win,
            largest_loss=largest_loss,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades
        )
    
    def generate_report(self, metrics: PortfolioMetrics, output_path: Optional[str] = None) -> str:
        """Generate comprehensive backtest report"""
        report = f"""
{'='*60}
PROFESSIONAL BACKTEST REPORT
{'='*60}

INITIAL CONFIGURATION:
- Initial Balance: ${self.config.initial_balance:,.2f}
- Risk per Trade: {self.config.risk_per_trade:.1%}
- Commission: {self.config.commission:.2%}
- Slippage: {self.config.slippage:.2%}

FINAL RESULTS:
- Final Balance: ${self.balance:,.2f}
- Total Return: {metrics.total_return:.2%}
- Annualized Return: {metrics.annualized_return:.2%}
- Total Trades: {metrics.total_trades}

RISK & PERFORMANCE METRICS:
- Sharpe Ratio: {metrics.sharpe_ratio:.2f}
- Sortino Ratio: {metrics.sortino_ratio:.2f}
- Max Drawdown: {metrics.max_drawdown:.2%}
- Max Drawdown Duration: {metrics.max_drawdown_duration} days
- Volatility: {metrics.volatility:.2%}
- Alpha: {metrics.alpha:.2%}
- Beta: {metrics.beta:.2f}

TRADING STATISTICS:
- Win Rate: {metrics.win_rate:.1%}
- Profit Factor: {metrics.profit_factor:.2f}
- Average Win: ${metrics.avg_win:.2f}
- Average Loss: ${metrics.avg_loss:.2f}
- Largest Win: ${metrics.largest_win:.2f}
- Largest Loss: ${metrics.largest_loss:.2f}
- Winning Trades: {metrics.winning_trades}
- Losing Trades: {metrics.losing_trades}

TRADE BREAKDOWN:
"""
        
        # Add detailed trade breakdown
        if self.completed_trades:
            trade_details = []
            for trade in self.completed_trades[-10:]:  # Last 10 trades
                trade_details.append(
                    f"{trade.entry_time.strftime('%Y-%m-%d')} | "
                    f"{trade.signal_type.value} | "
                    f"Entry: ${trade.entry_price:.4f} | "
                    f"Exit: ${trade.exit_price:.4f} | "
                    f"PnL: ${trade.pnl:.2f} | "
                    f"Reason: {trade.exit_reason}"
                )
            
            report += "\nLAST 10 TRADES:\n" + "\n".join(trade_details)
        
        if output_path:
            with open(output_path, 'w') as f:
                f.write(report)
            print(f"Report saved to {output_path}")
        
        return report
    
    def save_results(self, output_dir: Union[str, Path]) -> Dict[str, str]:
        """Save backtest results to files"""
        output_dir = Path(output_dir)
        output_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save trade history
        trades_data = []
        for trade in self.completed_trades:
            trades_data.append({
                'id': trade.id,
                'symbol': trade.symbol,
                'signal_type': trade.signal_type.value,
                'entry_price': trade.entry_price,
                'exit_price': trade.exit_price,
                'entry_time': trade.entry_time.isoformat(),
                'exit_time': trade.exit_time.isoformat() if trade.exit_time else None,
                'size': trade.size,
                'stop_loss': trade.stop_loss,
                'take_profit': trade.take_profit,
                'pnl': trade.pnl,
                'pnl_pct': trade.pnl_pct,
                'exit_reason': trade.exit_reason
            })
        
        trades_df = pd.DataFrame(trades_data)
        trades_path = output_dir / f"trades_{timestamp}.csv"
        trades_df.to_csv(trades_path, index=False)
        
        # Save equity curve
        equity_df = pd.DataFrame({
            'equity': self.equity_curve,
            'drawdown': self.drawdown_values
        })
        equity_path = output_dir / f"equity_curve_{timestamp}.csv"
        equity_df.to_csv(equity_path, index=False)
        
        # Save metrics
        metrics = self._calculate_portfolio_metrics()
        metrics_dict = dataclasses.asdict(metrics)
        metrics_path = output_dir / f"metrics_{timestamp}.json"
        with open(metrics_path, 'w') as f:
            json.dump(metrics_dict, f, indent=2)
        
        # Generate and save report
        report_path = output_dir / f"report_{timestamp}.txt"
        self.generate_report(metrics, report_path)
        
        return {
            'trades': str(trades_path),
            'equity_curve': str(equity_path),
            'metrics': str(metrics_path),
            'report': str(report_path)
        }


def main():
    """Example usage of the professional backtester"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Professional Backtesting Framework")
    parser.add_argument("--data", required=True, help="Path to price data file")
    parser.add_argument("--asset", default="crypto", choices=["crypto", "forex", "stocks"], 
                       help="Asset type")
    parser.add_argument("--balance", type=float, default=100000, help="Initial balance")
    parser.add_argument("--risk", type=float, default=0.02, help="Risk per trade (0.02 = 2%)")
    parser.add_argument("--output", default="backtest_results", help="Output directory")
    
    args = parser.parse_args()
    
    # Configure backtest
    config = BacktestConfig(
        initial_balance=args.balance,
        risk_per_trade=args.risk
    )
    
    # Run backtest
    backtester = ProfessionalBacktester(config)
    metrics = backtester.run_backtest(args.data, args.asset)
    
    # Generate report
    print(backtester.generate_report(metrics))
    
    # Save results
    results = backtester.save_results(args.output)
    print(f"\nResults saved to: {results}")


if __name__ == "__main__":
    main()
