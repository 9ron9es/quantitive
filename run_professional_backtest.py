"""
Professional Backtest Runner

Simple script to run the professional backtesting framework with your data.
"""

import argparse
import sys
from pathlib import Path
from professional_backtest import ProfessionalBacktester, BacktestConfig
from backtest_visualizer import BacktestVisualizer, create_static_plots

def main():
    parser = argparse.ArgumentParser(description="Run Professional Backtest")
    parser.add_argument("--data", required=True, help="Path to CSV/Parquet data file")
    parser.add_argument("--asset", default="crypto", choices=["crypto", "forex", "stocks"], 
                       help="Asset type for data processing")
    parser.add_argument("--balance", type=float, default=100000, help="Initial balance (default: 100000)")
    parser.add_argument("--risk", type=float, default=0.02, help="Risk per trade (default: 0.02 = 2%)")
    parser.add_argument("--commission", type=float, default=0.001, help="Commission rate (default: 0.001 = 0.1%)")
    parser.add_argument("--slippage", type=float, default=0.0005, help="Slippage rate (default: 0.0005 = 0.05%)")
    parser.add_argument("--output", default="backtest_results", help="Output directory (default: backtest_results)")
    parser.add_argument("--no-plots", action="store_true", help="Skip plot generation (faster)")
    parser.add_argument("--static-plots", action="store_true", help="Use static plots instead of interactive")
    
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
        commission=args.commission,
        slippage=args.slippage
    )
    
    print("="*60)
    print("PROFESSIONAL BACKTEST RUNNER")
    print("="*60)
    print(f"Data file: {data_path}")
    print(f"Asset type: {args.asset}")
    print(f"Initial balance: ${config.initial_balance:,.2f}")
    print(f"Risk per trade: {config.risk_per_trade:.1%}")
    print(f"Commission: {config.commission:.2%}")
    print(f"Slippage: {config.slippage:.2%}")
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
        print(f"Profit Factor: {metrics.profit_factor:.2f}")
        print("="*60)
        
        # Save results
        output_dir = Path(args.output)
        output_dir.mkdir(exist_ok=True)
        
        saved_files = backtester.save_results(output_dir)
        print(f"\nResults saved to: {output_dir}")
        for file_type, file_path in saved_files.items():
            print(f"  {file_type}: {file_path}")
        
        # Generate visualizations
        if not args.no_plots:
            print("\nGenerating visualizations...")
            
            if args.static_plots:
                create_static_plots(backtester, output_dir)
            else:
                try:
                    visualizer = BacktestVisualizer(backtester)
                    charts = visualizer.create_comprehensive_dashboard(output_dir)
                    print(f"Interactive dashboard created: {output_dir}/dashboard_*.html")
                except ImportError as e:
                    print(f"Interactive plots not available ({e}), using static plots...")
                    create_static_plots(backtester, output_dir)
        
        print(f"\nBacktest completed successfully!")
        print(f"Check {output_dir} for detailed results and visualizations.")
        
    except Exception as e:
        print(f"Error running backtest: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
