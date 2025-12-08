"""
Nautilus Trader strategy integrating the logic from the main_scout.py script.
"""
import sys
from pathlib import Path

# Add project root to Python path to allow importing main_scout
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

import main_scout
from nautilus_trader.core.datetime import dt_to_unix_nanos
from nautilus_trader.model.data import Bar
from nautilus_trader.model.enums import OrderSide, TimeInForce
from nautilus_trader.model.events import OrderFilled
from nautilus_trader.model.orders import MarketOrder
from nautilus_trader.trading.strategy import Strategy, StrategyConfig


from pydantic import Field
from nautilus_trader.trading.strategy import Strategy, StrategyConfig


class ScoutStrategyConfig(StrategyConfig):
    """
    Configuration for the ScoutStrategy.
    """
    risk_per_trade_usd: float = 100.0
    asset_class_map: dict = Field(default_factory=lambda: {
        "BTC-USDT.BINANCE": "crypto", 
        "EUR-USD.FXCM": "forex", 
        "AAPL.NASDAQ": "stock"
    })
    symbol_map: dict = Field(default_factory=lambda: {
        "BTC-USDT.BINANCE": "BTCUSDT", 
        "EUR-USD.FXCM": "EUR/USD", 
        "AAPL.NASDAQ": "AAPL"
    })


class ScoutStrategy(Strategy):
    """
    A strategy that wraps the signal generation and trading logic from main_scout.py.
    """
    def __init__(self, config: ScoutStrategyConfig):
        super().__init__(config=config)
        self.config = config
        self.models = {}
        self.feature_columns = {}
        self.sentiment_df = None

    def on_start(self):
        """
        Called once at the start of the backtest.
        Used to load models and other necessary data.
        """
        self.log.info("Starting ScoutStrategy and loading resources...")

        # Load sentiment data
        self.sentiment_df = main_scout.load_sentiment_data()
        if self.sentiment_df.empty:
            self.log.warn("Sentiment data is empty.")

        # Load models for each asset class
        for asset_class in set(self.config.asset_class_map.values()):
            self.log.info(f"Loading model for asset class: {asset_class}")
            model, cols = main_scout.load_model(asset_class)
            if model and cols:
                self.models[asset_class] = model
                self.feature_columns[asset_class] = cols
                self.log.info(f"Successfully loaded model for {asset_class}.")
            else:
                self.log.error(f"Failed to load model for {asset_class}. Strategy may not produce signals.")
        
        # Register instruments to receive bar data
        for instrument_id in self.config.asset_class_map.keys():
            self.subscribe_bars(self.cache.instrument(instrument_id))

    def on_bar(self, bar: Bar):
        """
        Called on each bar of data for the subscribed instruments.
        This is the main entry point for the strategy's logic.
        """
        instrument_id_str = bar.instrument_id.value
        asset_class = self.config.asset_class_map.get(instrument_id_str)
        symbol = self.config.symbol_map.get(instrument_id_str)

        if not asset_class or not symbol:
            self.log.warn(f"No asset class or symbol mapping for {instrument_id_str}, skipping bar.")
            return

        model = self.models.get(asset_class)
        feature_cols = self.feature_columns.get(asset_class)

        if not model or not feature_cols:
            # self.log.debug(f"No model for {asset_class}, cannot generate signal.")
            return

        # 1. Generate Signal using main_scout logic
        signal, prob_up, prob_down, tp_pips, sl_pips, _, atr = main_scout.generate_signal(
            model=model,
            feature_columns=feature_cols,
            sentiment_df=self.sentiment_df,
            asset_type=asset_class,
            current_price=bar.close,
            symbol=symbol,
        )

        if signal == "HOLD" or sl_pips is None:
            return

        # 2. Check if we already have a position for this instrument
        position = self.cache.position(bar.instrument_id)
        if position and not position.is_closed:
            # self.log.debug(f"Already have an open position for {instrument_id_str}, skipping new signal.")
            return

        self.log.info(
            f"Signal generated for {instrument_id_str}: {signal} "
            f"(Prob Up: {prob_up:.2f}, Prob Down: {prob_down:.2f})"
        )

        # 3. Calculate Position Size
        volume = main_scout.calculate_position_size_fixed_risk(
            asset_type=asset_class,
            signal=signal,
            current_price=bar.close,
            sl_pips=sl_pips,
            risk_dollars=self.config.risk_per_trade_usd,
            symbol=symbol,
        )

        if volume <= 0:
            self.log.warn(f"Calculated volume is zero or negative for {instrument_id_str}, cannot place trade.")
            return

        # 4. Create and Submit Order
        order_side = OrderSide.BUY if signal == "BUY" else OrderSide.SELL
        
        order = self.order_factory.market(
            instrument_id=bar.instrument_id,
            order_side=order_side,
            quantity=self.cache.instrument(bar.instrument_id).make_qty(volume),
            time_in_force=TimeInForce.GTC, # Good 'til Canceled
        )

        self.submit_order(order)
        self.log.info(f"Submitted {order_side.value} order for {volume} of {instrument_id_str}.")

    def on_order_filled(self, event: OrderFilled):
        """
        Called when an order is filled.
        """
        self.log.info(
            f"{event.order.side.value} order filled for {event.order.instrument_id.value} "
            f"at price {event.fill_price} for quantity {event.fill_qty}."
        )

    def on_stop(self):
        """
        Called once at the end of the backtest.
        """
        self.log.info("ScoutStrategy finished.")

