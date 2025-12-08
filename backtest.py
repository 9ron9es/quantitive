"""
Structure-aware backtester that replays TJR liquidity signals.

Usage:
    python backtest.py --csv crypto.csv --asset crypto
"""
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from tjr_liquidity import build_tjr_context


ASSET_TIME_COLS = {
    "crypto": "event_time",
    "forex": "timestamp",
    "stocks": "timestamp",
}

ASSET_PRICE_COLS = {
    "crypto": "close",
    "forex": "rate",
    "stocks": "close",
}


@dataclass
class Trade:
    direction: str
    entry: float
    stop: float
    target: float
    size: float
    opened_at: pd.Timestamp
    closed_at: Optional[pd.Timestamp] = None
    exit_price: Optional[float] = None
    result: Optional[str] = None  # 'target', 'stop', 'flip'


class TJRLiquidityBacktester:
    def __init__(self, csv_path: Path, asset_type: str = "crypto"):
        self.csv_path = Path(csv_path)
        self.asset_type = asset_type
        self.df = self._load_data()
        self.balance = 10_000.0
        self.risk_per_trade = 0.01
        self.active_trade: Optional[Trade] = None
        self.completed_trades: List[Trade] = []
        self.max_drawdown = 0.0
        self.equity_curve: List[float] = []

    def _load_data(self) -> pd.DataFrame:
        if not self.csv_path.exists():
            raise FileNotFoundError(f"{self.csv_path} not found")

        df = pd.read_csv(self.csv_path)
        if df.empty:
            raise ValueError("CSV file is empty")

        time_col = ASSET_TIME_COLS.get(self.asset_type)
        if time_col not in df.columns:
            raise ValueError(f"{self.asset_type} data must include '{time_col}' column")

        df[time_col] = pd.to_datetime(df[time_col], errors="coerce", utc=True)
        df = df.dropna(subset=[time_col])
        df = df.sort_values(time_col).reset_index(drop=True)

        # Ensure OHLC columns
        price_col = ASSET_PRICE_COLS.get(self.asset_type, "close")
        for col in ["open", "high", "low", "close"]:
            if col not in df.columns:
                df[col] = df.get(price_col)

        return df

    def run(self) -> Dict[str, float]:
        warmup = 80  # need structure history
        time_col = ASSET_TIME_COLS[self.asset_type]
        price_col = ASSET_PRICE_COLS[self.asset_type]

        total = len(self.df)
        for idx in range(warmup, total):
            if idx % 5000 == 0:
                progress = (idx / total) * 100
                print(f"[Backtest] Progress {idx}/{total} ({progress:.1f}%)", flush=True)
            window = self.df.iloc[: idx + 1]
            latest_row = self.df.iloc[idx]
            context = build_tjr_context(
                window,
                current_price=float(latest_row[price_col]),
                asset_type=self.asset_type,
                symbol=self._extract_symbol(latest_row),
            )

            self._manage_trade(latest_row)
            self._maybe_open_trade(latest_row, context)
            self.equity_curve.append(self.balance)

        # Close any open trade at last price
        if self.active_trade:
            final_price = float(self.df.iloc[-1][price_col])
            final_time = self.df.iloc[-1][time_col]
            self._close_trade(final_price, final_time, result="closeout")

        return self._summary()

    def _extract_symbol(self, row: pd.Series) -> str:
        for col in ("symbol", "pair", "ticker"):
            if col in row.index and isinstance(row[col], str):
                return row[col]
        return self.asset_type.upper()

    def _manage_trade(self, row: pd.Series):
        if not self.active_trade:
            return

        high = float(row["high"])
        low = float(row["low"])
        time_col = ASSET_TIME_COLS[self.asset_type]
        timestamp = row[time_col]

        if self.active_trade.direction == "long":
            if low <= self.active_trade.stop:
                self._close_trade(self.active_trade.stop, timestamp, result="stop")
            elif high >= self.active_trade.target:
                self._close_trade(self.active_trade.target, timestamp, result="target")
        else:
            if high >= self.active_trade.stop:
                self._close_trade(self.active_trade.stop, timestamp, result="stop")
            elif low <= self.active_trade.target:
                self._close_trade(self.active_trade.target, timestamp, result="target")

    def _maybe_open_trade(self, row: pd.Series, context: Dict):
        if self.active_trade:
            return

        action = context.get("recommended_action")
        if action not in ("long", "short"):
            return

        structure = context.get("structure") or {}
        price_col = ASSET_PRICE_COLS[self.asset_type]
        entry_price = float(row[price_col])

        if action == "long" and not structure.get("in_discount_zone"):
            return

        if action == "short" and not structure.get("in_premium_zone"):
            return

        stop = self._resolve_stop(entry_price, action, structure, context.get("active_order_block"))
        target = self._resolve_target(entry_price, action, structure)
        if stop is None or target is None or abs(entry_price - stop) < 1e-6:
            return

        risk_amount = self.balance * self.risk_per_trade
        size = risk_amount / abs(entry_price - stop)

        time_col = ASSET_TIME_COLS[self.asset_type]
        self.active_trade = Trade(
            direction=action,
            entry=entry_price,
            stop=stop,
            target=target,
            size=size,
            opened_at=row[time_col],
        )

    def _resolve_stop(self, entry: float, action: str, structure: Dict, block: Optional[Dict]) -> Optional[float]:
        if block:
            level = block.get("lower") if action == "long" else block.get("upper")
            if level:
                return float(level)

        if action == "long":
            return float(structure.get("range_low", entry * 0.99))
        else:
            return float(structure.get("range_high", entry * 1.01))

    def _resolve_target(self, entry: float, action: str, structure: Dict) -> Optional[float]:
        if action == "long":
            range_high = structure.get("range_high")
            if range_high:
                return float(range_high)
            return entry + abs(entry - structure.get("range_low", entry * 0.99)) * 2.0
        else:
            range_low = structure.get("range_low")
            if range_low:
                return float(range_low)
            return entry - abs(structure.get("range_high", entry * 1.01) - entry) * 2.0

    def _close_trade(self, price: float, timestamp: pd.Timestamp, result: str):
        trade = self.active_trade
        if not trade:
            return

        trade.closed_at = timestamp
        trade.exit_price = price
        trade.result = result

        pnl_per_unit = price - trade.entry if trade.direction == "long" else trade.entry - price
        pnl = pnl_per_unit * trade.size
        self.balance += pnl
        self.completed_trades.append(trade)
        self.active_trade = None

        peak = max(self.equity_curve) if self.equity_curve else self.balance
        drawdown = (self.balance - peak) / peak if peak else 0
        self.max_drawdown = min(self.max_drawdown, drawdown)

    def _summary(self) -> Dict[str, float]:
        total_trades = len(self.completed_trades)
        wins = sum(1 for t in self.completed_trades if (t.result == "target" and t.exit_price))
        pnl = sum(
            (t.exit_price - t.entry) * t.size if t.direction == "long" else (t.entry - t.exit_price) * t.size
            for t in self.completed_trades
        )

        avg_trade = pnl / total_trades if total_trades else 0
        win_rate = wins / total_trades if total_trades else 0

        summary = {
            "trades": total_trades,
            "win_rate": round(win_rate * 100, 2),
            "net_pnl": round(pnl, 2),
            "ending_balance": round(self.balance, 2),
            "avg_trade": round(avg_trade, 2),
            "max_drawdown_pct": round(abs(self.max_drawdown) * 100, 2),
        }

        self._print_summary(summary)
        return summary

    def _print_summary(self, summary: Dict[str, float]):
        print("\n--- TJR Liquidity Backtest ---")
        print(f"File: {self.csv_path.name}")
        print(f"Asset Type: {self.asset_type}")
        for key, value in summary.items():
            print(f"{key.replace('_', ' ').title()}: {value}")


def parse_args():
    parser = argparse.ArgumentParser(description="Run TJR liquidity backtest.")
    parser.add_argument("--csv", required=True, help="Path to CSV data file")
    parser.add_argument(
        "--asset",
        default="crypto",
        choices=["crypto", "forex", "stocks"],
        help="Asset type to control column handling",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    backtester = TJRLiquidityBacktester(csv_path=args.csv, asset_type=args.asset)
    backtester.run()
