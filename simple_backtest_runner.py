"""
Simple Backtest Runner - No external dependencies

A streamlined version that works with basic Python libraries only.
"""

import argparse
import sys
import json
from pathlib import Path
from datetime import datetime
from professional_backtest import ProfessionalBacktester, BacktestConfig

def main():
    parser = argparse.ArgumentParser(description="Run Simple Backtest")
    parser.add_argument("--data", required=True, help="Path to CSV/Parquet data file")
    parser.add_argument("--asset", default="crypto", choices=["crypto", "forex", "stocks"], 
                       help="Asset type for data processing")
    parser.add_argument("--balance", type=float, default=10000, help="Initial balance (default: 10000)")
    parser.add_argument("--risk", type=float, default=0.02, help="Risk per trade (default: 0.02 = 2%)")
    parser.add_argument("--output", default="backtest_results", help="Output directory (default: backtest_results)")
    
    args = parser.parse_args()
    
    # Validate data file
    data_path = Path(args.data)
    if not data_path.exists():
        print(f"Error: Data file not found: {data_path}")
        sys.exit(1)
    
    # Configure backtest
    config = BacktestConfig(
        initial_balance=args.balance,
        risk_per_trade=args.risk,
        commission=0.001,
        slippage=0.0005
    )
    
    print("="*60)
    print("SIMPLE BACKTEST RUNNER")
    print("="*60)
    print(f"Data file: {data_path}")
    print(f"Asset type: {args.asset}")
    print(f"Initial balance: ${config.initial_balance:,.2f}")
    print(f"Risk per trade: {config.risk_per_trade:.1%}")
    print("="*60)
    
    # Run backtest
    try:
        backtester = ProfessionalBacktester(config)
        metrics = backtester.run_backtest(data_path, args.asset)
        
        # Print results
        print("\n" + "="*60)
        print("BACKTEST RESULTS")
        print("="*60)
        print(f"Final Balance: ${backtester.balance:,.2f}")
        print(f"Total Return: {metrics.total_return:.2%}")
        print(f"Annualized Return: {metrics.annualized_return:.2%}")
        print(f"Sharpe Ratio: {metrics.sharpe_ratio:.2f}")
        print(f"Max Drawdown: {metrics.max_drawdown:.2%}")
        print(f"Win Rate: {metrics.win_rate:.1%}")
        print(f"Total Trades: {metrics.total_trades}")
        print(f"Winning Trades: {metrics.winning_trades}")
        print(f"Losing Trades: {metrics.losing_trades}")
        print(f"Profit Factor: {metrics.profit_factor:.2f}")
        print(f"Average Win: ${metrics.avg_win:.2f}")
        print(f"Average Loss: ${metrics.avg_loss:.2f}")
        
        # Trade details
        if backtester.completed_trades:
            print("\n" + "="*60)
            print("RECENT TRADES")
            print("="*60)
            for trade in backtester.completed_trades[-10:]:
                print(f"{trade.entry_time.strftime('%Y-%m-%d')} | "
                      f"{trade.signal_type.value} | "
                      f"Entry: ${trade.entry_price:.4f} | "
                      f"Exit: ${trade.exit_price:.4f} | "
                      f"PnL: ${trade.pnl:.2f} | "
                      f"Reason: {trade.exit_reason}")
        
        print("="*60)
        
        # Save results
        output_dir = Path(args.output)
        output_dir.mkdir(exist_ok=True)
        
        # Save simple text report
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = output_dir / f"backtest_report_{timestamp}.txt"
        
        with open(report_path, 'w') as f:
            f.write("PROFESSIONAL BACKTEST REPORT\n")
            f.write("="*60 + "\n\n")
            f.write(f"Data file: {data_path}\n")
            f.write(f"Asset type: {args.asset}\n")
            f.write(f"Initial balance: ${config.initial_balance:,.2f}\n")
            f.write(f"Risk per trade: {config.risk_per_trade:.1%}\n\n")
            
            f.write("RESULTS:\n")
            f.write(f"Final Balance: ${backtester.balance:,.2f}\n")
            f.write(f"Total Return: {metrics.total_return:.2%}\n")
            f.write(f"Annualized Return: {metrics.annualized_return:.2%}\n")
            f.write(f"Sharpe Ratio: {metrics.sharpe_ratio:.2f}\n")
            f.write(f"Max Drawdown: {metrics.max_drawdown:.2%}\n")
            f.write(f"Win Rate: {metrics.win_rate:.1%}\n")
            f.write(f"Total Trades: {metrics.total_trades}\n")
            f.write(f"Profit Factor: {metrics.profit_factor:.2f}\n\n")
            
            if backtester.completed_trades:
                f.write("TRADE DETAILS:\n")
                for trade in backtester.completed_trades:
                    f.write(f"{trade.entry_time.isoformat()}, {trade.signal_type.value}, "
                           f"${trade.entry_price:.4f}, ${trade.exit_price:.4f}, "
                           f"${trade.pnl:.2f}, {trade.exit_reason}\n")
        
        # Save CSV data
        if backtester.completed_trades:
            trades_data = []
            for trade in backtester.completed_trades:
                trades_data.append({
                    'timestamp': trade.entry_time.isoformat(),
                    'signal': trade.signal_type.value,
                    'entry_price': trade.entry_price,
                    'exit_price': trade.exit_price,
                    'pnl': trade.pnl,
                    'pnl_pct': trade.pnl_pct,
                    'exit_reason': trade.exit_reason
                })
            
            trades_df = pd.DataFrame(trades_data)
            trades_path = output_dir / f"trades_{timestamp}.csv"
            trades_df.to_csv(trades_path, index=False)
            
            # Save equity curve
            equity_df = pd.DataFrame({
                'equity': backtester.equity_curve,
                'drawdown': backtester.drawdown_values
            })
            equity_path = output_dir / f"equity_{timestamp}.csv"
            equity_df.to_csv(equity_path, index=False)
            
            print(f"\nResults saved to:")
            print(f"  Report: {report_path}")
            print(f"  Trades: {trades_path}")
            print(f"  Equity: {equity_path}")
        
        print(f"\nBacktest completed successfully!")
        
    except Exception as e:
        print(f"Error running backtest: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
