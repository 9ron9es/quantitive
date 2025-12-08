import sqlite3
import os
import json
import time
import uuid
from contextlib import contextmanager
from typing import Dict, Any, Optional, List, Union, Tuple, Iterator
from datetime import datetime
import logging
from dataclasses import dataclass, asdict
from enum import Enum

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TradeStatus(str, Enum):
    OPEN = 'open'
    CLOSED = 'closed'
    CANCELLED = 'cancelled'

class TradeDirection(str, Enum):
    LONG = 'long'
    SHORT = 'short'

class AssetType(str, Enum):
    CRYPTO = 'crypto'
    FOREX = 'forex'
    STOCKS = 'stocks'

@dataclass
class Trade:
    id: str
    symbol: str
    asset_type: str
    direction: str
    entry_price: float
    size: float
    status: str
    entry_time: datetime
    tp_price: Optional[float] = None
    sl_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    pnl: Optional[float] = None
    pnl_percent: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        # Convert datetime objects to ISO format strings
        for field in ['entry_time', 'exit_time', 'created_at']:
            if field in result and result[field] is not None:
                if isinstance(result[field], datetime):
                    result[field] = result[field].isoformat()
        return result

class DatabaseError(Exception):
    """Base database error class."""
    pass

class TradeNotFoundError(DatabaseError):
    """Raised when a trade is not found."""
    pass

class InvalidDataError(DatabaseError):
    """Raised when invalid data is provided."""
    pass

class Database:
    _instance = None
    
    def __new__(cls, db_path: str = 'data/trading.db'):
        if cls._instance is None:
            cls._instance = super(Database, cls).__new__(cls)
            cls._instance.db_path = db_path
            cls._instance._init_db()
        return cls._instance
    
    def _init_db(self):
        """Initialize the database with required tables."""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with self._get_connection() as conn:
            # Trades table
            conn.execute('''
                CREATE TABLE IF NOT EXISTS trades (
                    id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    asset_type TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    entry_price REAL NOT NULL,
                    tp_price REAL,
                    sl_price REAL,
                    size REAL NOT NULL,
                    status TEXT NOT NULL,
                    entry_time TIMESTAMP,
                    exit_time TIMESTAMP,
                    exit_price REAL,
                    pnl REAL,
                    pnl_percent REAL,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Market data tables
            for asset in [t.value for t in AssetType]:
                conn.execute(f'''
                    CREATE TABLE IF NOT EXISTS {asset}_data (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TIMESTAMP NOT NULL,
                        symbol TEXT NOT NULL,
                        open REAL,
                        high REAL,
                        low REAL,
                        close REAL,
                        volume REAL,
                        indicators TEXT,
                        UNIQUE(timestamp, symbol)
                    )
                ''')
            
            # System settings
            conn.execute('''
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create indexes
            conn.execute('CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_trades_asset_type ON trades(asset_type)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades(entry_time)')
            
            for asset in [t.value for t in AssetType]:
                conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{asset}_data_timestamp ON {asset}_data(timestamp)')
                conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{asset}_data_symbol ON {asset}_data(symbol)')
            
            # Initialize default settings if not exists
            default_settings = [
                ('risk_per_trade', '1.0'),
                ('max_daily_loss', '2.0'),
                ('max_drawdown', '15.0'),
                ('trading_enabled', 'false'),
                ('paper_trading', 'true'),
                ('last_data_update', '')
            ]
            
            for key, value in default_settings:
                conn.execute('''
                    INSERT OR IGNORE INTO settings (key, value) 
                    VALUES (?, ?)
                ''', (key, value))
            
            conn.commit()
            logger.info("Database initialized successfully")
    
    @contextmanager
    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with automatic commit/rollback."""
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Database error: {str(e)}")
            raise DatabaseError(f"Database operation failed: {str(e)}")
        finally:
            conn.close()
    
    def _execute(self, query: str, params: tuple = ()) -> Tuple[List[sqlite3.Row], int]:
        """Execute a query, fetch results, and return rows and rowcount."""
        max_retries = 3
        retry_delay = 1
        for attempt in range(max_retries):
            try:
                with self._get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(query, params)
                    rows = cursor.fetchall() if cursor.description else []
                    rowcount = cursor.rowcount
                    return rows, rowcount
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                raise
        # This part should not be reachable if max_retries > 0
        raise DatabaseError("Exceeded max retries for a locked database.")
    
    # Trade Management Methods
    def create_trade(self, trade: Trade) -> str:
        """Create a new trade."""
        if not trade.id:
            trade.id = str(uuid.uuid4())
        if not trade.entry_time:
            trade.entry_time = datetime.utcnow()
        if not trade.created_at:
            trade.created_at = datetime.utcnow()
        
        metadata_str = json.dumps(trade.metadata) if trade.metadata else None
        
        self._execute('''
            INSERT INTO trades (
                id, symbol, asset_type, direction, entry_price, tp_price, sl_price,
                size, status, entry_time, exit_time, exit_price, pnl, pnl_percent,
                metadata, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            trade.id, trade.symbol, trade.asset_type, trade.direction, trade.entry_price,
            trade.tp_price, trade.sl_price, trade.size, trade.status, trade.entry_time,
            trade.exit_time, trade.exit_price, trade.pnl, trade.pnl_percent,
            metadata_str, trade.created_at
        ))
        
        logger.info(f"Created trade {trade.id} for {trade.symbol}")
        return trade.id
    
    def get_trade(self, trade_id: str) -> Optional[Trade]:
        """Get a trade by ID."""
        rows, _ = self._execute('SELECT * FROM trades WHERE id = ?', (trade_id,))
        
        if not rows:
            return None
            
        return self._row_to_trade(dict(rows[0]))
    
    def update_trade(self, trade_id: str, **updates) -> bool:
        """Update trade fields."""
        if not updates:
            return False
            
        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values())
        values.append(trade_id)
        
        if 'metadata' in updates and isinstance(updates['metadata'], dict):
            values[list(updates.keys()).index('metadata')] = json.dumps(updates['metadata'])
        
        query = f"""
            UPDATE trades 
            SET {set_clause}, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """
        
        _, rowcount = self._execute(query, tuple(values))
        updated = rowcount > 0
        
        if updated:
            logger.info(f"Updated trade {trade_id} with {updates}")
        else:
            logger.warning(f"No trade found with id {trade_id} to update")
            
        return updated
    
    def delete_trade(self, trade_id: str) -> bool:
        """Delete a trade by ID."""
        _, rowcount = self._execute('DELETE FROM trades WHERE id = ?', (trade_id,))
        deleted = rowcount > 0
        
        if deleted:
            logger.info(f"Deleted trade {trade_id}")
        else:
            logger.warning(f"No trade found with id {trade_id} to delete")
            
        return deleted
    
    def get_open_trades(self, symbol: Optional[str] = None) -> List[Trade]:
        """Get all open trades, optionally filtered by symbol."""
        query = 'SELECT * FROM trades WHERE status = ?'
        params = [TradeStatus.OPEN.value]
        
        if symbol:
            query += ' AND symbol = ?'
            params.append(symbol)
            
        query += ' ORDER BY entry_time DESC'
        
        rows, _ = self._execute(query, tuple(params))
        return [self._row_to_trade(dict(row)) for row in rows]
    
    def get_closed_trades(self, limit: int = 100, offset: int = 0) -> List[Trade]:
        """Get recently closed trades."""
        rows, _ = self._execute('''
            SELECT * FROM trades 
            WHERE status = ?
            ORDER BY exit_time DESC
            LIMIT ? OFFSET ?
        ''', (TradeStatus.CLOSED.value, limit, offset))
        
        return [self._row_to_trade(dict(row)) for row in rows]
    
    def _row_to_trade(self, row: Dict[str, Any]) -> Trade:
        """Convert a database row to a Trade object."""
        metadata = {}
        if row.get('metadata'):
            try:
                metadata = json.loads(row['metadata'])
            except (json.JSONDecodeError, TypeError):
                logger.warning(f"Failed to parse metadata for trade {row.get('id')}")
        
        return Trade(
            id=row['id'],
            symbol=row['symbol'],
            asset_type=row['asset_type'],
            direction=row['direction'],
            entry_price=row['entry_price'],
            tp_price=row.get('tp_price'),
            sl_price=row.get('sl_price'),
            size=row['size'],
            status=row['status'],
            entry_time=datetime.fromisoformat(row['entry_time']),
            exit_time=datetime.fromisoformat(row['exit_time']) if row.get('exit_time') else None,
            exit_price=row.get('exit_price'),
            pnl=row.get('pnl'),
            pnl_percent=row.get('pnl_percent'),
            metadata=metadata,
            created_at=datetime.fromisoformat(row['created_at'])
        )
    
    # Market Data Methods
    def save_market_data(self, asset_type: str, symbol: str, timestamp: datetime,
                        open_price: float, high: float, low: float, 
                        close: float, volume: float, indicators: Optional[Dict] = None) -> bool:
        """Save market data for a symbol."""
        if asset_type not in [t.value for t in AssetType]:
            raise ValueError(f"Invalid asset type: {asset_type}")
            
        indicators_str = json.dumps(indicators) if indicators else None
        
        self._execute(f'''
            INSERT OR REPLACE INTO {asset_type}_data 
            (timestamp, symbol, open, high, low, close, volume, indicators)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (timestamp, symbol, open_price, high, low, close, volume, indicators_str))
        
        # Update last data update time
        self.update_setting('last_data_update', timestamp.isoformat())
        
        return True
    
    def get_market_data(self, asset_type: str, symbol: str, start_time: datetime,
                       end_time: datetime) -> List[Dict[str, Any]]:
        """Get market data for a symbol within a time range."""
        if asset_type not in [t.value for t in AssetType]:
            raise ValueError(f"Invalid asset type: {asset_type}")
            
        rows, _ = self._execute(f'''
            SELECT * FROM {asset_type}_data
            WHERE symbol = ? AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp ASC
        ''', (symbol, start_time, end_time))
        
        return [dict(row) for row in rows]
    
    def get_latest_price(self, asset_type: str, symbol: str) -> Optional[Dict[str, Any]]:
        """Get the latest price data for a symbol."""
        if asset_type not in [t.value for t in AssetType]:
            raise ValueError(f"Invalid asset type: {asset_type}")
            
        rows, _ = self._execute(f'''
            SELECT * FROM {asset_type}_data
            WHERE symbol = ?
            ORDER BY timestamp DESC
            LIMIT 1
        ''', (symbol,))
        
        row = rows[0] if rows else None
        return dict(row) if row else None
    
    # Settings Management
    def get_setting(self, key: str, default: Any = None) -> Any:
        """Get a setting value by key."""
        rows, _ = self._execute('SELECT value FROM settings WHERE key = ?', (key,))
        row = rows[0] if rows else None
        return row[0] if row else default
    
    def update_setting(self, key: str, value: Any) -> bool:
        """Update or create a setting."""
        if not isinstance(value, str):
            value = str(value)
            
        _, rowcount = self._execute('''
            INSERT OR REPLACE INTO settings (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
        ''', (key, value))
        
        return rowcount > 0
    
    def get_all_settings(self) -> Dict[str, str]:
        """Get all settings as a dictionary."""
        rows, _ = self._execute('SELECT key, value FROM settings')
        return {row[0]: row[1] for row in rows}
    
    # Database Maintenance
    def backup(self, backup_path: str) -> bool:
        """Create a backup of the database."""
        try:
            import shutil
            os.makedirs(os.path.dirname(backup_path), exist_ok=True)
            shutil.copy2(self.db_path, backup_path)
            logger.info(f"Database backed up to {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Backup failed: {str(e)}")
            return False
    
    def vacuum(self) -> bool:
        """Run VACUUM to optimize the database."""
        try:
            self._execute('VACUUM')
            logger.info("Database vacuum completed")
            return True
        except Exception as e:
            logger.error(f"Vacuum failed: {str(e)}")
            return False

def init_database():
    """Initialize the database (creates it if it doesn't exist)."""

if __name__ == "__main__":
    # Initialize database when run directly
    db = init_database()
    print("Database initialized successfully")
    print(f"Database path: {db.db_path}")
    
    # Test connection
    try:
        settings = db.get_all_settings()
        print("\nCurrent settings:")
        for key, value in settings.items():
            print(f"- {key}: {value}")
    except Exception as e:
        print(f"Error accessing database: {str(e)}")
