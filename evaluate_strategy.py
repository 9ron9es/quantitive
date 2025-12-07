# evaluate_strategy.py
from backtest import BacktestEngine
from main_enhaced_3 import load_data, apply_ta, train_model_from_data, calculate_position_size, get_pair_info
from main_enhaced_3 import ATR_MULTIPLIER_SL, REWARD_RISK_RATIO
import pandas as pd
from datetime import datetime

def quick_evaluation():
    """Run this to see if your strategy is worth real money"""
    
    print(" STRATEGY EVALUATION - SHOULD YOU RISK REAL MONEY?")
    print("=" * 60)
    
    # Initialize backtester
    backtester = BacktestEngine(initial_balance=10000.0)
    
    # Load sentiment data for model training
    from sentiment_analysis import load_sentiment_data
    sentiment_df = load_sentiment_data()
    
    # Train models
    print(" Training models...")
    models = {}
    feature_columns = {}
    
    for asset_type in ['crypto', 'stocks', 'forex']:
        try:
            model, cols = train_model_from_data(asset_type, sentiment_df)
            if model:
                models[asset_type] = model
                feature_columns[asset_type] = cols
                print(f" {asset_type} model trained")
            else:
                print(f" {asset_type} model failed")
        except Exception as e:
            print(f" {asset_type} model error: {e}")
    
    # Test periods (use whatever data you have)
    test_periods = [
        ('2024-06-01', '2024-08-31'),  # Recent 3 months
    ]
    
    all_metrics = []
    
    for start_date, end_date in test_periods:
        print(f"\n Testing period: {start_date} to {end_date}")
        
        for asset_type in ['crypto', 'stocks', 'forex']:
            if asset_type in models:
                try:
                    result = backtester.run_backtest(
                        asset_type, start_date, end_date, models, feature_columns
                    )
                    
                    if result and 'metrics' in result:
                        metrics = result['metrics']
                        metrics['asset_type'] = asset_type
                        metrics['period'] = f"{start_date} to {end_date}"
                        all_metrics.append(metrics)
                        
                        # Quick verdict
                        pf = metrics.get('profit_factor', 0)
                        dd = metrics.get('max_drawdown', 100)
                        wr = metrics.get('win_rate', 0)
                        
                        print(f"\n{asset_type.upper()} RESULTS:")
                        print(f"Profit Factor: {pf:.2f}")
                        print(f"Max Drawdown: {dd:.1f}%")
                        print(f"Win Rate: {wr:.1%}")
                        print(f"Total P&L: ${metrics.get('total_pnl', 0):.2f}")
                        
                        # Immediate verdict
                        if pf > 1.5 and dd < 15 and wr > 0.5:
                            print(" VERDICT: GREEN LIGHT - Good potential")
                        elif pf > 1.2 and dd < 25 and wr > 0.45:
                            print("️ VERDICT: YELLOW LIGHT - Needs improvement") 
                        else:
                            print(" VERDICT: RED LIGHT - Don't trade real money")
                            
                except Exception as e:
                    print(f" Backtest failed for {asset_type}: {e}")
    
    # Overall assessment
    if all_metrics:
        print("\n" + "=" * 60)
        print(" OVERALL STRATEGY ASSESSMENT")
        print("=" * 60)
        
        avg_profit_factor = np.mean([m.get('profit_factor', 0) for m in all_metrics])
        avg_drawdown = np.mean([m.get('max_drawdown', 100) for m in all_metrics])
        avg_win_rate = np.mean([m.get('win_rate', 0) for m in all_metrics])
        
        print(f"Average Profit Factor: {avg_profit_factor:.2f}")
        print(f"Average Max Drawdown: {avg_drawdown:.1f}%") 
        print(f"Average Win Rate: {avg_win_rate:.1%}")
        
        # FINAL DECISION
        print("\n" + "=" * 60)
        print(" FINAL DECISION - SHOULD YOU RISK REAL MONEY?")
        print("=" * 60)
        
        if avg_profit_factor > 1.5 and avg_drawdown < 15 and avg_win_rate > 0.5:
            print(" GO LIVE! Strategy shows good potential")
            print("Start with SMALL size (10-20% of intended capital)")
        elif avg_profit_factor > 1.2 and avg_drawdown < 25 and avg_win_rate > 0.45:
            print("🟡 PAPER TRADE MORE - Strategy needs refinement")
            print("Fix issues before risking real money")
        else:
            print(" DON'T TRADE - Strategy needs major work")
            print("Backtest results not satisfactory for real money")
    
    return all_metrics

if __name__ == "__main__":
    results = quick_evaluation()