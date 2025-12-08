from datetime import datetime
from decimal import Decimal
from .base import db

class Asset(db.Model):
    """Financial asset (crypto, forex, stocks)"""
    __tablename__ = 'asset'
    
    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    asset_type = db.Column(db.String(20), nullable=False)  # crypto, forex, stock, commodity
    base_currency = db.Column(db.String(10))  # For forex pairs and crypto
    quote_currency = db.Column(db.String(10), default='USD')
    
    # Asset details
    is_active = db.Column(db.Boolean, default=True)
    min_trade_size = db.Column(db.Numeric(20, 8), default=Decimal('0.00000001'))
    price_precision = db.Column(db.Integer, default=8)
    quantity_precision = db.Column(db.Integer, default=8)
    
    # Current market data (cached)
    current_price = db.Column(db.Numeric(20, 8))
    price_change_24h = db.Column(db.Numeric(10, 4))
    price_change_percent_24h = db.Column(db.Numeric(10, 4))
    volume_24h = db.Column(db.Numeric(30, 8))
    market_cap = db.Column(db.Numeric(30, 8))
    last_updated = db.Column(db.DateTime)
    
    # Relationships
    price_history = db.relationship('PriceHistory', backref='asset', lazy=True, 
                                  order_by='desc(PriceHistory.timestamp)')
    market_indicators = db.relationship('MarketIndicator', backref='asset', lazy=True,
                                       order_by='desc(MarketIndicator.timestamp)')
    
    def __repr__(self):
        return f'<Asset {self.symbol}>'
    
    def get_price_history(self, start_date=None, end_date=None, limit=1000):
        """Get price history with optional date range and limit"""
        query = PriceHistory.query.filter_by(asset_id=self.id)
        
        if start_date:
            query = query.filter(PriceHistory.timestamp >= start_date)
        if end_date:
            query = query.filter(PriceHistory.timestamp <= end_date)
            
        return query.order_by(PriceHistory.timestamp.desc()).limit(limit).all()
    
    def update_market_data(self, price_data):
        """Update current market data"""
        from decimal import Decimal
        
        self.current_price = Decimal(str(price_data.get('price', 0)))
        self.price_change_24h = Decimal(str(price_data.get('price_change_24h', 0)))
        self.price_change_percent_24h = Decimal(str(price_data.get('price_change_percent_24h', 0)))
        self.volume_24h = Decimal(str(price_data.get('volume_24h', 0)))
        self.market_cap = Decimal(str(price_data.get('market_cap', 0)))
        self.last_updated = datetime.utcnow()
        
        # Record price history
        price_history = PriceHistory(
            asset_id=self.id,
            price=self.current_price,
            volume=Decimal(str(price_data.get('volume', 0))),
            timestamp=datetime.utcnow()
        )
        
        db.session.add(price_history)
        db.session.commit()


class PriceHistory(db.Model):
    """Historical price data"""
    __tablename__ = 'price_history'
    
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False, index=True)
    
    # Price data
    open = db.Column(db.Numeric(20, 8))
    high = db.Column(db.Numeric(20, 8))
    low = db.Column(db.Numeric(20, 8))
    close = db.Column(db.Numeric(20, 8))
    volume = db.Column(db.Numeric(30, 8))
    
    # Timestamp
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    
    # Candlestick interval (e.g., '1m', '5m', '1h', '1d')
    interval = db.Column(db.String(10), default='1d')
    
    # Metadata
    source = db.Column(db.String(50))  # exchange or data provider
    
    __table_args__ = (
        db.UniqueConstraint('asset_id', 'timestamp', 'interval', name='_asset_timestamp_interval_uc'),
    )
    
    def to_dict(self):
        return {
            'timestamp': self.timestamp.isoformat(),
            'open': float(self.open) if self.open is not None else None,
            'high': float(self.high) if self.high is not None else None,
            'low': float(self.low) if self.low is not None else None,
            'close': float(self.close) if self.close is not None else None,
            'volume': float(self.volume) if self.volume is not None else None,
            'interval': self.interval
        }


class MarketIndicator(db.Model):
    """Technical indicators and market metrics"""
    __tablename__ = 'market_indicator'
    
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False, index=True)
    
    # Indicator values
    rsi = db.Column(db.Numeric(10, 4))  # Relative Strength Index
    macd = db.Column(db.Numeric(20, 8))  # Moving Average Convergence Divergence
    macd_signal = db.Column(db.Numeric(20, 8))
    macd_hist = db.Column(db.Numeric(20, 8))
    bollinger_upper = db.Column(db.Numeric(20, 8))
    bollinger_middle = db.Column(db.Numeric(20, 8))
    bollinger_lower = db.Column(db.Numeric(20, 8))
    atr = db.Column(db.Numeric(20, 8))  # Average True Range
    adx = db.Column(db.Numeric(10, 4))  # Average Directional Index
    
    # Moving Averages
    ma_5 = db.Column(db.Numeric(20, 8))  # 5-period moving average
    ma_10 = db.Column(db.Numeric(20, 8))  # 10-period moving average
    ma_20 = db.Column(db.Numeric(20, 8))  # 20-period moving average
    ma_50 = db.Column(db.Numeric(20, 8))  # 50-period moving average
    ma_100 = db.Column(db.Numeric(20, 8))  # 100-period moving average
    ma_200 = db.Column(db.Numeric(20, 8))  # 200-period moving average
    
    # Volume indicators
    volume_ma_20 = db.Column(db.Numeric(30, 8))  # 20-period volume moving average
    obv = db.Column(db.Numeric(30, 8))  # On-Balance Volume
    
    # Volatility
    volatility_30d = db.Column(db.Numeric(10, 4))  # 30-day volatility
    
    # Timestamp
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Timeframe for the indicator
    timeframe = db.Column(db.String(10), default='1d')  # e.g., '1m', '5m', '1h', '1d'
    
    __table_args__ = (
        db.Index('idx_asset_timeframe_timestamp', 'asset_id', 'timeframe', 'timestamp'),
    )
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'timestamp': self.timestamp.isoformat(),
            'rsi': float(self.rsi) if self.rsi is not None else None,
            'macd': {
                'value': float(self.macd) if self.macd is not None else None,
                'signal': float(self.macd_signal) if self.macd_signal is not None else None,
                'histogram': float(self.macd_hist) if self.macd_hist is not None else None
            },
            'bollinger_bands': {
                'upper': float(self.bollinger_upper) if self.bollinger_upper is not None else None,
                'middle': float(self.bollinger_middle) if self.bollinger_middle is not None else None,
                'lower': float(self.bollinger_lower) if self.bollinger_lower is not None else None
            },
            'moving_averages': {
                'ma5': float(self.ma_5) if self.ma_5 is not None else None,
                'ma10': float(self.ma_10) if self.ma_10 is not None else None,
                'ma20': float(self.ma_20) if self.ma_20 is not None else None,
                'ma50': float(self.ma_50) if self.ma_50 is not None else None,
                'ma100': float(self.ma_100) if self.ma_100 is not None else None,
                'ma200': float(self.ma_200) if self.ma_200 is not None else None
            },
            'volume': {
                'current': float(self.volume_ma_20) if self.volume_ma_20 is not None else None,
                'ma20': float(self.volume_ma_20) if self.volume_ma_20 is not None else None,
                'obv': float(self.obv) if self.obv is not None else None
            },
            'volatility_30d': float(self.volatility_30d) if self.volatility_30d is not None else None,
            'timeframe': self.timeframe
        }


class MarketData(db.Model):
    """Market data from various sources"""
    __tablename__ = 'market_data'
    
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False, index=True)
    
    # Market data
    price = db.Column(db.Numeric(20, 8), nullable=False)
    volume_24h = db.Column(db.Numeric(30, 8))
    market_cap = db.Column(db.Numeric(30, 8))
    
    # Price changes
    price_change_24h = db.Column(db.Numeric(20, 8))
    price_change_percent_24h = db.Column(db.Numeric(10, 4))
    
    # Order book data (simplified)
    bid_price = db.Column(db.Numeric(20, 8))
    ask_price = db.Column(db.Numeric(20, 8))
    spread = db.Column(db.Numeric(10, 4))
    
    # Timestamp
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Source information
    source = db.Column(db.String(50))  # exchange or data provider
    
    # Relationships
    asset = db.relationship('Asset', backref=db.backref('market_data', lazy=True))
    
    __table_args__ = (
        db.Index('idx_asset_timestamp', 'asset_id', 'timestamp'),
    )
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'timestamp': self.timestamp.isoformat(),
            'price': float(self.price) if self.price is not None else None,
            'volume_24h': float(self.volume_24h) if self.volume_24h is not None else None,
            'market_cap': float(self.market_cap) if self.market_cap is not None else None,
            'price_change': {
                '24h': float(self.price_change_24h) if self.price_change_24h is not None else None,
                '24h_percent': float(self.price_change_percent_24h) if self.price_change_percent_24h is not None else None
            },
            'order_book': {
                'bid': float(self.bid_price) if self.bid_price is not None else None,
                'ask': float(self.ask_price) if self.ask_price is not None else None,
                'spread': float(self.spread) if self.spread is not None else None
            },
            'source': self.source
        }
