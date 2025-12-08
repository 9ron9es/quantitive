from datetime import datetime
from decimal import Decimal
from .base import db
from .user import User
from .market_data import Asset

class Portfolio(db.Model):
    """Portfolio model to hold user's investment portfolio"""
    __tablename__ = 'portfolio'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    is_default = db.Column(db.Boolean, default=False)
    risk_level = db.Column(db.String(20), default='medium')  # low, medium, high
    
    # Relationships
    assets = db.relationship('PortfolioAsset', backref='portfolio', lazy=True, cascade='all, delete-orphan')
    transactions = db.relationship('Transaction', backref='portfolio', lazy=True)
    
    # Performance metrics
    initial_balance = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    current_balance = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    profit_loss = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    profit_loss_percent = db.Column(db.Numeric(10, 4), default=Decimal('0.0'))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def update_balance(self):
        """Update portfolio balance based on current assets"""
        from decimal import Decimal
        
        total_value = Decimal('0.0')
        
        # Calculate total value of all assets in the portfolio
        for asset in self.assets:
            total_value += asset.current_value
        
        # Update portfolio metrics
        self.current_balance = total_value
        
        if self.initial_balance > 0:
            self.profit_loss = self.current_balance - self.initial_balance
            self.profit_loss_percent = (self.profit_loss / self.initial_balance) * 100
        
        db.session.commit()
    
    def get_asset_allocations(self):
        """Get asset allocation as a percentage of the total portfolio"""
        allocations = {}
        total_value = float(self.current_balance)
        
        for asset in self.assets:
            if total_value > 0:
                allocation = (float(asset.current_value) / total_value) * 100
            else:
                allocation = 0.0
                
            allocations[asset.asset.symbol] = {
                'allocation': round(allocation, 2),
                'value': float(asset.current_value),
                'quantity': float(asset.quantity)
            }
        
        return allocations


class PortfolioAsset(db.Model):
    """Assets held within a portfolio"""
    __tablename__ = 'portfolio_asset'
    
    id = db.Column(db.Integer, primary_key=True)
    portfolio_id = db.Column(db.Integer, db.ForeignKey('portfolio.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    quantity = db.Column(db.Numeric(30, 8), default=Decimal('0.0'))
    average_buy_price = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    current_price = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    current_value = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    
    # Performance metrics
    profit_loss = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    profit_loss_percent = db.Column(db.Numeric(10, 4), default=Decimal('0.0'))
    
    # Relationships
    asset = db.relationship('Asset')
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def update_value(self, new_price=None):
        """Update the current value and P/L of the asset"""
        from decimal import Decimal
        
        if new_price is not None:
            self.current_price = Decimal(str(new_price))
        
        if self.quantity > 0 and self.current_price is not None:
            self.current_value = self.quantity * self.current_price
            
            if self.average_buy_price > 0:
                self.profit_loss = self.current_value - (self.quantity * self.average_buy_price)
                self.profit_loss_percent = (
                    (self.current_price - self.average_buy_price) / self.average_buy_price * 100
                    if self.average_buy_price > 0 else Decimal('0.0')
                )
        
        db.session.commit()


class Transaction(db.Model):
    """Record of all financial transactions"""
    __tablename__ = 'transaction'
    
    id = db.Column(db.Integer, primary_key=True)
    portfolio_id = db.Column(db.Integer, db.ForeignKey('portfolio.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    trade_id = db.Column(db.Integer, db.ForeignKey('trade.id'), nullable=True)
    
    # Transaction details
    type = db.Column(db.String(20), nullable=False)  # buy, sell, deposit, withdrawal, dividend, fee
    quantity = db.Column(db.Numeric(30, 8), default=Decimal('0.0'))
    price_per_unit = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    fee = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    total_amount = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    
    # Status
    status = db.Column(db.String(20), default='completed')  # pending, completed, cancelled, failed
    notes = db.Column(db.Text)
    
    # Relationships
    asset = db.relationship('Asset')
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def execute(self):
        """Execute the transaction and update portfolio"""
        from decimal import Decimal
        
        if self.status != 'pending':
            raise ValueError("Transaction is not in pending state")
        
        portfolio = self.portfolio
        asset = self.asset
        portfolio_asset = PortfolioAsset.query.filter_by(
            portfolio_id=self.portfolio_id,
            asset_id=self.asset_id
        ).first()
        
        if self.type in ['buy', 'sell'] and not portfolio_asset:
            portfolio_asset = PortfolioAsset(
                portfolio_id=self.portfolio_id,
                asset_id=self.asset_id,
                quantity=Decimal('0.0'),
                average_buy_price=Decimal('0.0'),
                current_price=self.price_per_unit
            )
            db.session.add(portfolio_asset)
        
        # Update portfolio asset
        if self.type == 'buy':
            if portfolio_asset.quantity == 0:
                portfolio_asset.average_buy_price = self.price_per_unit
            else:
                total_cost = (portfolio_asset.quantity * portfolio_asset.average_buy_price) + \
                            (self.quantity * self.price_per_unit)
                total_quantity = portfolio_asset.quantity + self.quantity
                portfolio_asset.average_buy_price = total_cost / total_quantity
            
            portfolio_asset.quantity += self.quantity
            portfolio_asset.update_value(self.price_per_unit)
            
            # Update portfolio balance
            portfolio.current_balance -= self.total_amount + self.fee
            
        elif self.type == 'sell':
            if portfolio_asset.quantity < self.quantity:
                raise ValueError("Insufficient quantity to sell")
            
            portfolio_asset.quantity -= self.quantity
            portfolio_asset.update_value(self.price_per_unit)
            
            # Update portfolio balance
            portfolio.current_balance += (self.quantity * self.price_per_unit) - self.fee
        
        elif self.type == 'deposit':
            portfolio.current_balance += self.total_amount
            if portfolio.initial_balance == 0:
                portfolio.initial_balance = self.total_amount
        
        elif self.type == 'withdrawal':
            if portfolio.current_balance < self.total_amount:
                raise ValueError("Insufficient balance for withdrawal")
            portfolio.current_balance -= self.total_amount
        
        # Update portfolio metrics
        portfolio.update_balance()
        self.status = 'completed'
        db.session.commit()


class Trade(db.Model):
    """Trading activity"""
    __tablename__ = 'trade'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    portfolio_id = db.Column(db.Integer, db.ForeignKey('portfolio.id'), nullable=False)
    
    # Trade details
    type = db.Column(db.String(10), nullable=False)  # buy, sell
    status = db.Column(db.String(20), default='open')  # open, filled, cancelled, rejected
    
    # Order details
    order_type = db.Column(db.String(20), default='market')  # market, limit, stop, stop_limit
    quantity = db.Column(db.Numeric(30, 8), nullable=False)
    price = db.Column(db.Numeric(20, 8))
    stop_price = db.Column(db.Numeric(20, 8))
    time_in_force = db.Column(db.String(10), default='GTC')  # GTC, IOC, FOK
    
    # Execution details
    filled_quantity = db.Column(db.Numeric(30, 8), default=Decimal('0.0'))
    average_fill_price = db.Column(db.Numeric(20, 8))
    fee = db.Column(db.Numeric(20, 8), default=Decimal('0.0'))
    
    # Relationships
    user = db.relationship('User', backref=db.backref('trades', lazy=True))
    portfolio = db.relationship('Portfolio', backref=db.backref('trades', lazy=True))
    transactions = db.relationship('Transaction', backref='trade', lazy=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    closed_at = db.Column(db.DateTime)
    
    def execute(self, fill_price=None, fill_quantity=None):
        """Execute the trade"""
        from decimal import Decimal
        
        if self.status != 'open':
            raise ValueError("Trade is not in open state")
        
        if fill_quantity is None:
            fill_quantity = self.quantity - self.filled_quantity
        
        if fill_price is None:
            if self.order_type == 'market':
                # Get current market price (simplified)
                fill_price = self.asset.current_price
            else:
                fill_price = self.price
        
        # Create transaction
        transaction = Transaction(
            portfolio_id=self.portfolio_id,
            asset_id=self.asset_id,
            trade_id=self.id,
            type=self.type,
            quantity=fill_quantity,
            price_per_unit=fill_price,
            fee=self.fee * (Decimal(fill_quantity) / Decimal(self.quantity)),
            total_amount=Decimal(fill_quantity) * Decimal(fill_price),
            status='pending'
        )
        
        try:
            transaction.execute()
            
            # Update trade status
            self.filled_quantity += fill_quantity
            
            # Calculate average fill price
            if self.average_fill_price is None:
                self.average_fill_price = fill_price
            else:
                total_value = (self.filled_quantity * self.average_fill_price) + \
                             (fill_quantity * fill_price)
                self.average_fill_price = total_value / (self.filled_quantity + fill_quantity)
            
            # Update status if fully filled
            if self.filled_quantity >= self.quantity:
                self.status = 'filled'
                self.closed_at = datetime.utcnow()
            
            db.session.commit()
            return True
            
        except Exception as e:
            db.session.rollback()
            self.status = 'rejected'
            self.notes = str(e)
            db.session.commit()
            return False


class BalanceUpdate(db.Model):
    """Track balance updates and portfolio value over time"""
    __tablename__ = 'balance_update'
    
    id = db.Column(db.Integer, primary_key=True)
    portfolio_id = db.Column(db.Integer, db.ForeignKey('portfolio.id'), nullable=False)
    
    # Balance details
    balance = db.Column(db.Numeric(20, 8), nullable=False)
    cash_balance = db.Column(db.Numeric(20, 8), nullable=False)
    invested_balance = db.Column(db.Numeric(20, 8), nullable=False)
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def __init__(self, portfolio):
        self.portfolio_id = portfolio.id
        self.balance = portfolio.current_balance
        self.cash_balance = portfolio.current_balance - sum(
            asset.current_value for asset in portfolio.assets
        )
        self.invested_balance = sum(asset.current_value for asset in portfolio.assets)

    @classmethod
    def record_balance_update(cls, portfolio):
        """Record a new balance update for the portfolio"""
        update = cls(portfolio)
        db.session.add(update)
        db.session.commit()
        return update
