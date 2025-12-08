"""
Thread-safe utilities for trading system
"""
import threading
import json
import time
from pathlib import Path
from typing import Any, Dict, Optional
from contextlib import contextmanager


class ThreadSafeState:
    """Thread-safe state management for global variables"""
    
    def __init__(self):
        self._lock = threading.RLock()
        self._state = {}
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get value safely"""
        with self._lock:
            return self._state.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set value safely"""
        with self._lock:
            self._state[key] = value
    
    def update(self, updates: Dict[str, Any]) -> None:
        """Update multiple values safely"""
        with self._lock:
            self._state.update(updates)
    
    def increment(self, key: str, amount: int = 1) -> int:
        """Increment counter safely"""
        with self._lock:
            self._state[key] = self._state.get(key, 0) + amount
            return self._state[key]


# Global thread-safe state instance
thread_state = ThreadSafeState()


class ThreadSafeFileAccess:
    """Thread-safe file operations for JSON files"""
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self._lock = threading.RLock()
    
    @contextmanager
    def read_lock(self):
        """Context manager for safe reading"""
        self._lock.acquire()
        try:
            yield
        finally:
            self._lock.release()
    
    @contextmanager
    def write_lock(self):
        """Context manager for safe writing"""
        self._lock.acquire()
        try:
            yield
        finally:
            self._lock.release()
    
    def read_json(self) -> Dict[str, Any]:
        """Read JSON file safely"""
        with self.write_lock():  # Use write lock to prevent read/write conflicts
            if not self.file_path.exists() or self.file_path.stat().st_size == 0:
                return {}
            
            try:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                print(f"Error reading {self.file_path}: {e}")
                return {}
    
    def write_json(self, data: Dict[str, Any], backup: bool = True) -> bool:
        """Write JSON file safely with backup"""
        with self.write_lock():
            try:
                # Create backup if file exists
                if backup and self.file_path.exists():
                    backup_path = self.file_path.with_suffix('.json.bak')
                    backup_path.write_text(self.file_path.read_text(encoding='utf-8'), encoding='utf-8')
                
                # Write new data
                with open(self.file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, default=str)
                
                return True
            except IOError as e:
                print(f"Error writing {self.file_path}: {e}")
                return False
    
    def append_json_entry(self, entry: Dict[str, Any]) -> bool:
        """Append entry to JSON array file safely"""
        with self.write_lock():
            try:
                data = self.read_json()
                if not isinstance(data, list):
                    data = []
                
                data.append(entry)
                return self.write_json(data, backup=False)
            except Exception as e:
                print(f"Error appending to {self.file_path}: {e}")
                return False


# Thread-safe file handlers for critical files
trade_files = {
    'trades': ThreadSafeFileAccess('trades.json'),
    'trade_history': ThreadSafeFileAccess('trade_history.json'),
    'account_state': ThreadSafeFileAccess('account_state.json'),
    'scout_trades': ThreadSafeFileAccess('scout_trades.json'),
    'scout_history': ThreadSafeFileAccess('scout_history.json'),
    'scout_status': ThreadSafeFileAccess('scout_status.json')
}


class ThreadSafeCounter:
    """Thread-safe counter with rate limiting"""
    
    def __init__(self, window_seconds: int = 60, max_calls: int = 10):
        self.window_seconds = window_seconds
        self.max_calls = max_calls
        self._lock = threading.RLock()
        self._calls = []
    
    def can_proceed(self) -> bool:
        """Check if operation can proceed within rate limits"""
        with self._lock:
            current_time = time.time()
            
            # Remove old calls outside window
            self._calls = [call_time for call_time in self._calls 
                          if current_time - call_time < self.window_seconds]
            
            # Check if under limit
            return len(self._calls) < self.max_calls
    
    def record_call(self) -> None:
        """Record a call"""
        with self._lock:
            self._calls.append(time.time())
    
    def wait_if_needed(self) -> None:
        """Wait if rate limit exceeded"""
        while not self.can_proceed():
            time.sleep(0.1)
        self.record_call()


class ThreadSafeCache:
    """Thread-safe cache with TTL"""
    
    def __init__(self, ttl_seconds: int = 300):
        self.ttl_seconds = ttl_seconds
        self._lock = threading.RLock()
        self._cache = {}
    
    def get(self, key: str) -> Optional[Any]:
        """Get value if not expired"""
        with self._lock:
            if key in self._cache:
                value, timestamp = self._cache[key]
                if time.time() - timestamp < self.ttl_seconds:
                    return value
                else:
                    del self._cache[key]
            return None
    
    def set(self, key: str, value: Any) -> None:
        """Set value with timestamp"""
        with self._lock:
            self._cache[key] = (value, time.time())
    
    def clear_expired(self) -> None:
        """Clear expired entries"""
        with self._lock:
            current_time = time.time()
            expired_keys = [key for key, (_, timestamp) in self._cache.items()
                          if current_time - timestamp >= self.ttl_seconds]
            for key in expired_keys:
                del self._cache[key]
    
    def size(self) -> int:
        """Get cache size"""
        with self._lock:
            return len(self._cache)


# Global cache instances
price_cache = ThreadSafeCache(ttl_seconds=30)
signal_cache = ThreadSafeCache(ttl_seconds=60)
sentiment_cache = ThreadSafeCache(ttl_seconds=3600)


def safe_running_state(initial_value: bool = True) -> threading.Event:
    """Create thread-safe running state using Event"""
    running_event = threading.Event()
    if initial_value:
        running_event.set()
    return running_event


def with_thread_lock(lock_func):
    """Decorator to ensure function runs with thread lock"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            with lock_func():
                return func(*args, **kwargs)
        return wrapper
    return decorator


# Global thread-safe running state
running_states = {
    'main': safe_running_state(),
    'binance': safe_running_state(False),
    'forex': safe_running_state(False),
    'stocks': safe_running_state(False),
    'sentiment': safe_running_state(False)
}


def get_running_state(name: str) -> threading.Event:
    """Get running state by name"""
    return running_states.get(name, running_states['main'])


def set_running_state(name: str, value: bool) -> None:
    """Set running state by name"""
    event = running_states.get(name)
    if event:
        if value:
            event.set()
        else:
            event.clear()
