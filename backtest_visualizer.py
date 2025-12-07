"""
Backtest Visualization Module

Provides comprehensive visualization capabilities for backtest results including:
- Equity curves and drawdown charts
- Trade distribution analysis
- Performance metrics dashboards
- Monthly/weekly returns heatmaps
- Trade entry/exit markers on price charts
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path

# Try to import plotting libraries
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    PLOTTING_AVAILABLE = True
except ImportError:
    PLOTTING_AVAILABLE = False
    print("Warning: matplotlib/seaborn not available. Static plots disabled.")

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    import plotly.express as px
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False
    print("Warning: plotly not available. Interactive charts disabled.")

if PLOTTING_AVAILABLE:
    plt.style.use('default')
    if 'seaborn' in plt.style.available:
        plt.style.use('seaborn-v0_8')
    sns.set_palette("husl")


class BacktestVisualizer:
    """Comprehensive visualization for backtest results"""
    
    def __init__(self, backtester):
        self.backtester = backtester
        self.metrics = backtester._calculate_portfolio_metrics()
        
    def create_equity_curve_plot(self, save_path: Optional[str] = None):
        """Create interactive equity curve with drawdown"""
        if not PLOTLY_AVAILABLE:
            print("Plotly not available for interactive charts")
            return None
        """Create interactive equity curve with drawdown"""
        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Portfolio Equity Curve', 'Drawdown'),
            vertical_spacing=0.1,
            row_heights=[0.7, 0.3]
        )
        
        # Equity curve
        fig.add_trace(
            go.Scatter(
                y=self.backtester.equity_curve,
                mode='lines',
                name='Portfolio Value',
                line=dict(color='#2E86AB', width=2)
            ),
            row=1, col=1
        )
        
        # Add initial balance line
        fig.add_hline(
            y=self.backtester.config.initial_balance,
            line_dash="dash",
            line_color="gray",
            annotation_text="Initial Balance",
            row=1, col=1
        )
        
        # Drawdown
        drawdown_pct = [dd * 100 for dd in self.backtester.drawdown_values]
        fig.add_trace(
            go.Scatter(
                y=drawdown_pct,
                mode='lines',
                name='Drawdown %',
                fill='tonexty',
                line=dict(color='#E63946', width=1),
                fillcolor='rgba(230, 57, 70, 0.3)'
            ),
            row=2, col=1
        )
        
        fig.update_layout(
            title='Portfolio Performance',
            height=600,
            showlegend=True
        )
        
        fig.update_yaxes(title_text="Portfolio Value ($)", row=1, col=1)
        fig.update_yaxes(title_text="Drawdown (%)", row=2, col=1)
        fig.update_xaxes(title_text="Time Period", row=2, col=1)
        
        if save_path:
            fig.write_html(save_path)
        
        return fig
    
    def create_trade_analysis_plot(self, save_path: Optional[str] = None) -> go.Figure:
        """Create comprehensive trade analysis dashboard"""
        if not self.backtester.completed_trades:
            return go.Figure()
        
        # Prepare trade data
        trades_df = pd.DataFrame([
            {
                'pnl': trade.pnl,
                'pnl_pct': trade.pnl_pct,
                'entry_time': trade.entry_time,
                'exit_time': trade.exit_time,
                'signal_type': trade.signal_type.value,
                'exit_reason': trade.exit_reason,
                'duration_days': (trade.exit_time - trade.entry_time).days if trade.exit_time else 0
            }
            for trade in self.backtester.completed_trades
        ])
        
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=(
                'PnL Distribution',
                'Trade Duration vs PnL',
                'Exit Reasons',
                'Win/Loss by Signal Type'
            ),
            specs=[
                [{"type": "histogram"}, {"type": "scatter"}],
                [{"type": "bar"}, {"type": "bar"}]
            ]
        )
        
        # PnL Distribution
        fig.add_trace(
            go.Histogram(
                x=trades_df['pnl'],
                nbinsx=30,
                name='PnL Distribution',
                marker_color='#2E86AB'
            ),
            row=1, col=1
        )
        
        # Duration vs PnL
        colors = ['green' if pnl > 0 else 'red' for pnl in trades_df['pnl']]
        fig.add_trace(
            go.Scatter(
                x=trades_df['duration_days'],
                y=trades_df['pnl'],
                mode='markers',
                name='Trades',
                marker=dict(color=colors, size=8, opacity=0.7)
            ),
            row=1, col=2
        )
        
        # Exit Reasons
        exit_counts = trades_df['exit_reason'].value_counts()
        fig.add_trace(
            go.Bar(
                x=exit_counts.index,
                y=exit_counts.values,
                name='Exit Reasons',
                marker_color='#F77F00'
            ),
            row=2, col=1
        )
        
        # Win/Loss by Signal Type
        signal_performance = trades_df.groupby('signal_type')['pnl'].agg(['count', 'sum']).reset_index()
        fig.add_trace(
            go.Bar(
                x=signal_performance['signal_type'],
                y=signal_performance['sum'],
                name='Total PnL by Signal',
                marker_color='#06FFA5'
            ),
            row=2, col=2
        )
        
        fig.update_layout(
            title='Trade Analysis Dashboard',
            height=800,
            showlegend=False
        )
        
        if save_path:
            fig.write_html(save_path)
        
        return fig
    
    def create_monthly_returns_heatmap(self, save_path: Optional[str] = None) -> go.Figure:
        """Create monthly returns heatmap"""
        if len(self.backtester.equity_curve) < 30:
            return go.Figure()
        
        # Calculate daily returns
        equity_series = pd.Series(self.backtester.equity_curve)
        daily_returns = equity_series.pct_change().dropna()
        
        # Create date range (assuming daily data)
        start_date = datetime.now() - pd.Timedelta(days=len(daily_returns))
        dates = pd.date_range(start=start_date, periods=len(daily_returns), freq='D')
        
        returns_df = pd.DataFrame({
            'date': dates,
            'returns': daily_returns
        })
        
        # Add year and month columns
        returns_df['year'] = returns_df['date'].dt.year
        returns_df['month'] = returns_df['date'].dt.month
        returns_df['month_name'] = returns_df['date'].dt.strftime('%b')
        
        # Calculate monthly returns
        monthly_returns = returns_df.groupby(['year', 'month_name'])['returns'].sum().reset_index()
        monthly_returns_pivot = monthly_returns.pivot(index='year', columns='month_name', values='returns')
        
        # Ensure all months are present
        all_months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                     'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        for month in all_months:
            if month not in monthly_returns_pivot.columns:
                monthly_returns_pivot[month] = np.nan
        
        monthly_returns_pivot = monthly_returns_pivot[all_months]
        
        # Create heatmap
        fig = go.Figure(data=go.Heatmap(
            z=monthly_returns_pivot.values,
            x=monthly_returns_pivot.columns,
            y=monthly_returns_pivot.index,
            colorscale='RdYlGn',
            zmid=0,
            text=np.round(monthly_returns_pivot.values * 100, 2),
            texttemplate="%{text}%",
            textfont={"size": 10},
            hoverongaps=False
        ))
        
        fig.update_layout(
            title='Monthly Returns Heatmap (%)',
            xaxis_title='Month',
            yaxis_title='Year'
        )
        
        if save_path:
            fig.write_html(save_path)
        
        return fig
    
    def create_risk_metrics_chart(self, save_path: Optional[str] = None) -> go.Figure:
        """Create risk metrics visualization"""
        metrics = self.metrics
        
        # Prepare metrics data
        metric_names = [
            'Sharpe Ratio',
            'Sortino Ratio', 
            'Max Drawdown %',
            'Volatility %',
            'Win Rate %',
            'Profit Factor'
        ]
        
        metric_values = [
            metrics.sharpe_ratio,
            metrics.sortino_ratio,
            metrics.max_drawdown * 100,
            metrics.volatility * 100,
            metrics.win_rate * 100,
            metrics.profit_factor
        ]
        
        # Normalize values for better visualization
        normalized_values = []
        for i, (name, value) in enumerate(zip(metric_names, metric_values)):
            if name in ['Sharpe Ratio', 'Sortino Ratio']:
                # Good if > 1
                normalized_values.append(min(value / 2, 1) if value > 0 else 0)
            elif name in ['Max Drawdown %', 'Volatility %']:
                # Lower is better, normalize inversely
                normalized_values.append(max(0, 1 - value / 20))
            elif name == 'Win Rate %':
                normalized_values.append(value / 100)
            elif name == 'Profit Factor':
                normalized_values.append(min(value / 3, 1) if value > 0 else 0)
        
        # Create radar chart
        fig = go.Figure()
        
        fig.add_trace(go.Scatterpolar(
            r=normalized_values,
            theta=metric_names,
            fill='toself',
            name='Risk Metrics',
            line_color='#2E86AB',
            fillcolor='rgba(46, 134, 171, 0.25)'
        ))
        
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 1]
                )
            ),
            title='Risk Metrics Radar Chart',
            height=600
        )
        
        if save_path:
            fig.write_html(save_path)
        
        return fig
    
    def create_price_chart_with_trades(self, save_path: Optional[str] = None) -> go.Figure:
        """Create price chart with trade entry/exit markers"""
        if self.backtester.price_data.empty:
            return go.Figure()
        
        df = self.backtester.price_data.copy()
        
        # Create subplots
        fig = make_subplots(
            rows=3, cols=1,
            subplot_titles=('Price with Trades', 'Volume', 'RSI'),
            vertical_spacing=0.05,
            row_heights=[0.6, 0.2, 0.2]
        )
        
        # Price chart
        fig.add_trace(
            go.Candlestick(
                x=df['timestamp'],
                open=df['open'],
                high=df['high'],
                low=df['low'],
                close=df['close'],
                name='Price'
            ),
            row=1, col=1
        )
        
        # Add moving averages
        if 'sma_20' in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df['timestamp'],
                    y=df['sma_20'],
                    mode='lines',
                    name='SMA 20',
                    line=dict(color='orange', width=1)
                ),
                row=1, col=1
            )
        
        if 'sma_50' in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df['timestamp'],
                    y=df['sma_50'],
                    mode='lines',
                    name='SMA 50',
                    line=dict(color='purple', width=1)
                ),
                row=1, col=1
            )
        
        # Add trade markers
        for trade in self.backtester.completed_trades:
            # Entry marker
            fig.add_trace(
                go.Scatter(
                    x=[trade.entry_time],
                    y=[trade.entry_price],
                    mode='markers',
                    marker=dict(
                        symbol='triangle-up' if trade.signal_type.value == 'BUY' else 'triangle-down',
                        size=12,
                        color='green' if trade.signal_type.value == 'BUY' else 'red'
                    ),
                    name=f"{trade.signal_type.value} Entry",
                    showlegend=False
                ),
                row=1, col=1
            )
            
            # Exit marker
            if trade.exit_time and trade.exit_price:
                fig.add_trace(
                    go.Scatter(
                        x=[trade.exit_time],
                        y=[trade.exit_price],
                        mode='markers',
                        marker=dict(
                            symbol='x',
                            size=10,
                            color='blue' if trade.pnl > 0 else 'red'
                        ),
                        name="Exit",
                        showlegend=False
                    ),
                    row=1, col=1
                )
        
        # Volume chart
        if 'volume' in df.columns:
            fig.add_trace(
                go.Bar(
                    x=df['timestamp'],
                    y=df['volume'],
                    name='Volume',
                    marker_color='lightblue'
                ),
                row=2, col=1
            )
        
        # RSI chart
        if 'rsi' in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df['timestamp'],
                    y=df['rsi'],
                    mode='lines',
                    name='RSI',
                    line=dict(color='purple', width=1)
                ),
                row=3, col=1
            )
            
            # RSI levels
            fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)
        
        fig.update_layout(
            title='Price Chart with Trade Markers',
            height=1000,
            xaxis_rangeslider_visible=False
        )
        
        if save_path:
            fig.write_html(save_path)
        
        return fig
    
    def create_comprehensive_dashboard(self, output_dir: str) -> Dict[str, str]:
        """Create all visualization charts and save them"""
        output_dir = Path(output_dir)
        output_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        saved_files = {}
        
        # Create all charts
        charts = [
            ("equity_curve", self.create_equity_curve_plot),
            ("trade_analysis", self.create_trade_analysis_plot),
            ("monthly_returns", self.create_monthly_returns_heatmap),
            ("risk_metrics", self.create_risk_metrics_chart),
            ("price_chart", self.create_price_chart_with_trades)
        ]
        
        for chart_name, chart_func in charts:
            try:
                file_path = output_dir / f"{chart_name}_{timestamp}.html"
                fig = chart_func(str(file_path))
                saved_files[chart_name] = str(file_path)
                print(f"Created {chart_name} chart: {file_path}")
            except Exception as e:
                print(f"Error creating {chart_name} chart: {e}")
        
        # Create summary dashboard
        self._create_summary_dashboard(saved_files, output_dir, timestamp)
        
        return saved_files
    
    def _create_summary_dashboard(self, charts: Dict[str, str], output_dir: Path, timestamp: str):
        """Create an HTML dashboard combining all charts"""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Backtest Results Dashboard</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
                .header {{ text-align: center; margin-bottom: 30px; }}
                .metrics-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }}
                .metric-card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
                .metric-value {{ font-size: 24px; font-weight: bold; color: #2E86AB; }}
                .metric-label {{ font-size: 14px; color: #666; margin-top: 5px; }}
                .chart-container {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }}
                .chart-title {{ font-size: 18px; font-weight: bold; margin-bottom: 15px; }}
                iframe {{ width: 100%; height: 600px; border: none; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Backtest Results Dashboard</h1>
                <p>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
            
            <div class="metrics-grid">
                <div class="metric-card">
                    <div class="metric-value">{self.metrics.total_return:.2%}</div>
                    <div class="metric-label">Total Return</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{self.metrics.sharpe_ratio:.2f}</div>
                    <div class="metric-label">Sharpe Ratio</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{self.metrics.max_drawdown:.2%}</div>
                    <div class="metric-label">Max Drawdown</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{self.metrics.win_rate:.1%}</div>
                    <div class="metric-label">Win Rate</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">{self.metrics.total_trades}</div>
                    <div class="metric-label">Total Trades</div>
                </div>
                <div class="metric-card">
                    <div class="metric-value">${self.backtester.balance:,.2f}</div>
                    <div class="metric-label">Final Balance</div>
                </div>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">Portfolio Performance</div>
                <iframe src="{Path(charts.get('equity_curve', '')).name if charts.get('equity_curve') else ''}"></iframe>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">Trade Analysis</div>
                <iframe src="{Path(charts.get('trade_analysis', '')).name if charts.get('trade_analysis') else ''}"></iframe>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">Price Chart with Trades</div>
                <iframe src="{Path(charts.get('price_chart', '')).name if charts.get('price_chart') else ''}"></iframe>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">Monthly Returns</div>
                <iframe src="{Path(charts.get('monthly_returns', '')).name if charts.get('monthly_returns') else ''}"></iframe>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">Risk Metrics</div>
                <iframe src="{Path(charts.get('risk_metrics', '')).name if charts.get('risk_metrics') else ''}"></iframe>
            </div>
        </body>
        </html>
        """
        
        dashboard_path = output_dir / f"dashboard_{timestamp}.html"
        with open(dashboard_path, 'w') as f:
            f.write(html_content)
        
        print(f"Created comprehensive dashboard: {dashboard_path}")


def create_static_plots(backtester, output_dir: str):
    """Create static matplotlib plots for environments without plotly"""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Equity curve plot
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), gridspec_kw={'height_ratios': [3, 1]})
    
    # Equity curve
    ax1.plot(backtester.equity_curve, color='#2E86AB', linewidth=2)
    ax1.axhline(y=backtester.config.initial_balance, color='gray', linestyle='--', alpha=0.7)
    ax1.set_title('Portfolio Equity Curve')
    ax1.set_ylabel('Portfolio Value ($)')
    ax1.grid(True, alpha=0.3)
    
    # Drawdown
    drawdown_pct = [dd * 100 for dd in backtester.drawdown_values]
    ax2.fill_between(range(len(drawdown_pct)), drawdown_pct, 0, color='#E63946', alpha=0.3)
    ax2.plot(drawdown_pct, color='#E63946', linewidth=1)
    ax2.set_title('Drawdown')
    ax2.set_ylabel('Drawdown (%)')
    ax2.set_xlabel('Time Period')
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'equity_curve_static.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Trade distribution
    if backtester.completed_trades:
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 10))
        
        trade_pnls = [trade.pnl for trade in backtester.completed_trades]
        trade_pcts = [trade.pnl_pct for trade in backtester.completed_trades]
        
        # PnL histogram
        ax1.hist(trade_pnls, bins=30, color='#2E86AB', alpha=0.7, edgecolor='black')
        ax1.set_title('PnL Distribution')
        ax1.set_xlabel('PnL ($)')
        ax1.set_ylabel('Frequency')
        ax1.axvline(x=0, color='red', linestyle='--', alpha=0.7)
        ax1.grid(True, alpha=0.3)
        
        # PnL percentage histogram
        ax2.hist(trade_pcts, bins=30, color='#F77F00', alpha=0.7, edgecolor='black')
        ax2.set_title('PnL Percentage Distribution')
        ax2.set_xlabel('PnL (%)')
        ax2.set_ylabel('Frequency')
        ax2.axvline(x=0, color='red', linestyle='--', alpha=0.7)
        ax2.grid(True, alpha=0.3)
        
        # Cumulative PnL
        cumulative_pnl = np.cumsum(trade_pnls)
        ax3.plot(cumulative_pnl, color='#06FFA5', linewidth=2)
        ax3.set_title('Cumulative PnL')
        ax3.set_xlabel('Trade Number')
        ax3.set_ylabel('Cumulative PnL ($)')
        ax3.grid(True, alpha=0.3)
        ax3.axhline(y=0, color='black', linestyle='-', alpha=0.3)
        
        # Win/Loss pie chart
        wins = sum(1 for pnl in trade_pnls if pnl > 0)
        losses = len(trade_pnls) - wins
        ax4.pie([wins, losses], labels=['Wins', 'Losses'], colors=['green', 'red'], autopct='%1.1f%%')
        ax4.set_title('Win/Loss Ratio')
        
        plt.tight_layout()
        plt.savefig(output_dir / 'trade_analysis_static.png', dpi=300, bbox_inches='tight')
        plt.close()
    
    print(f"Static plots saved to {output_dir}")
