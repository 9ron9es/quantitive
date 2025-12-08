
import pandas as pd
from strategy_conservative import generate_signals
import json, sys

def backtest(csv_path, initial_balance=10000, risk_per_trade=0.01):
    df = pd.read_csv(csv_path)
    trades = []
    balance = initial_balance
    for i in range(len(df)):
        sub = df.iloc[:i+1]
        sigs = generate_signals(sub)
        if sigs:
            s = sigs[-1]
            price = s['price']
            risk = balance * risk_per_trade
            atr = sub['high'].rolling(14).max().iloc[-1] - sub['low'].rolling(14).min().iloc[-1] if 'high' in sub.columns and 'low' in sub.columns else 0.01
            if atr <= 0:
                continue
            size = max(1, int(risk / (atr if atr>0 else 1)))
            if i+1 < len(df):
                exit_price = df.iloc[i+1]['close']
                pnl = (exit_price - price) * size if s['signal']=='BUY' else (price - exit_price) * size
                balance += pnl
                trades.append({'signal': s['signal'], 'entry': price, 'exit': exit_price, 'size': size, 'pnl': pnl, 'balance': balance})
    print('Final balance', balance)
    print('Trades:', len(trades))
    print('Winrate:', sum(1 for t in trades if t['pnl']>0)/len(trades) if trades else 0)
    with open('backtest_summary.json','w') as f:
        json.dump({'final': balance, 'trades': len(trades)}, f)
    return trades

if __name__ == '__main__':
    if len(sys.argv)<2:
        print('usage: python simple_backtest.py data.csv')
    else:
        backtest(sys.argv[1])
