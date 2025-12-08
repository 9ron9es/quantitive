"""
Performance optimization utilities for trading system
"""
import time
import functools
import threading
from typing import Any, Callable, Dict, List, Optional
from collections import deque
import pandas as pd
import numpy as np


class PerformanceMonitor:
    """Monitor and optimize performance bottlenecks"""
    
    def __init__(self, max_samples: int = 1000):
        self.max_samples = max_samples
        self._lock = threading.RLock()
        self._timings = {}
        self._call_counts = {}
    
    def record_timing(self, operation: str, duration: float) -> None:
        """Record timing for an operation"""
        with self._lock:
            if operation not in self._timings:
                self._timings[operation] = deque(maxlen=self.max_samples)
                self._call_counts[operation] = 0
            
            self._timings[operation].append(duration)
            self._call_counts[operation] += 1
    
    def get_stats(self, operation: str) -> Dict[str, float]:
        """Get performance stats for an operation"""
        with self._lock:
            if operation not in self._timings or not self._timings[operation]:
                return {}
            
            timings = list(self._timings[operation])
            return {
                'avg': np.mean(timings),
                'min': np.min(timings),
                'max': np.max(timings),
                'std': np.std(timings),
                'count': self._call_counts[operation],
                'total': np.sum(timings)
            }
    
    def get_slow_operations(self, threshold_ms: float = 100.0) -> List[Dict[str, Any]]:
        """Get operations slower than threshold"""
        slow_ops = []
        with self._lock:
            for operation in self._timings:
                if self._timings[operation]:
                    avg_ms = np.mean(list(self._timings[operation])) * 1000
                    if avg_ms > threshold_ms:
                        stats = self.get_stats(operation)
                        slow_ops.append({
                            'operation': operation,
                            'avg_ms': avg_ms,
                            'stats': stats
                        })
        return sorted(slow_ops, key=lambda x: x['avg_ms'], reverse=True)


# Global performance monitor
perf_monitor = PerformanceMonitor()


def timed(operation_name: str = None):
    """Decorator to time function execution"""
    def decorator(func: Callable) -> Callable:
        name = operation_name or f"{func.__module__}.{func.__name__}"
        
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration = time.time() - start_time
                perf_monitor.record_timing(name, duration)
        return wrapper
    return decorator


class SmartCache:
    """Intelligent caching with size limits and TTL"""
    
    def __init__(self, max_size: int = 1000, ttl_seconds: int = 300):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._cache = {}
        self._timestamps = {}
        self._access_counts = {}
        self._lock = threading.RLock()
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        with self._lock:
            if key not in self._cache:
                return None
            
            # Check TTL
            if time.time() - self._timestamps[key] > self.ttl_seconds:
                self._remove_key(key)
                return None
            
            # Update access count
            self._access_counts[key] = self._access_counts.get(key, 0) + 1
            return self._cache[key]
    
    def set(self, key: str, value: Any) -> None:
        """Set value in cache with eviction if needed"""
        with self._lock:
            current_time = time.time()
            
            # Evict if at capacity
            if len(self._cache) >= self.max_size:
                self._evict_lru()
            
            self._cache[key] = value
            self._timestamps[key] = current_time
            self._access_counts[key] = 1
    
    def _evict_lru(self) -> None:
        """Evict least recently used item"""
        if not self._cache:
            return
        
        # Find item with lowest access count
        lru_key = min(self._access_counts.keys(), key=lambda k: self._access_counts[k])
        self._remove_key(lru_key)
    
    def _remove_key(self, key: str) -> None:
        """Remove key from all tracking dicts"""
        self._cache.pop(key, None)
        self._timestamps.pop(key, None)
        self._access_counts.pop(key, None)
    
    def clear_expired(self) -> int:
        """Clear expired entries, return count cleared"""
        with self._lock:
            current_time = time.time()
            expired_keys = [
                key for key, timestamp in self._timestamps.items()
                if current_time - timestamp > self.ttl_seconds
            ]
            
            for key in expired_keys:
                self._remove_key(key)
            
            return len(expired_keys)
    
    def size(self) -> int:
        """Get current cache size"""
        with self._lock:
            return len(self._cache)


# Specialized caches for different data types
price_cache = SmartCache(max_size=500, ttl_seconds=30)
signal_cache = SmartCache(max_size=200, ttl_seconds=60)
ta_cache = SmartCache(max_size=1000, ttl_seconds=300)
sentiment_cache = SmartCache(max_size=100, ttl_seconds=3600)


class BatchProcessor:
    """Process operations in batches for efficiency"""
    
    def __init__(self, batch_size: int = 10, max_wait_seconds: float = 1.0):
        self.batch_size = batch_size
        self.max_wait_seconds = max_wait_seconds
        self._queue = []
        self._lock = threading.RLock()
        self._last_process = time.time()
    
    def add(self, item: Any) -> None:
        """Add item to batch queue"""
        with self._lock:
            self._queue.append(item)
            
            # Process if batch is full or timeout reached
            if (len(self._queue) >= self.batch_size or 
                time.time() - self._last_process > self.max_wait_seconds):
                self._process_batch()
    
    def _process_batch(self) -> List[Any]:
        """Process current batch"""
        if not self._queue:
            return []
        
        batch = self._queue.copy()
        self._queue.clear()
        self._last_process = time.time()
        
        return batch
    
    def flush(self) -> List[Any]:
        """Force process remaining items"""
        with self._lock:
            return self._process_batch()


class OptimizedDataLoader:
    """Optimized data loading with caching and batching"""
    
    def __init__(self):
        self._cache = SmartCache(max_size=100, ttl_seconds=60)
        self._batch_processor = BatchProcessor(batch_size=5, max_wait_seconds=0.5)
    
    @timed("load_data")
    def load_data_optimized(self, asset_type: str, hours: int = 24) -> pd.DataFrame:
        """Load data with caching and optimization"""
        cache_key = f"{asset_type}_{hours}h"
        
        # Try cache first
        cached_data = self._cache.get(cache_key)
        if cached_data is not None:
            return cached_data
        
        # Load fresh data (implementation-specific)
        # This would integrate with your existing load_data function
        try:
            from data_aggregator import load_data
            df = load_data(asset_type, hours)
            
            # Optimize DataFrame
            df = self._optimize_dataframe(df)
            
            # Cache the result
            self._cache.set(cache_key, df)
            
            return df
        except ImportError:
            print("Warning: data_aggregator not available")
            return pd.DataFrame()
    
    def _optimize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Optimize DataFrame for memory and performance"""
        if df.empty:
            return df
        
        # Convert to appropriate dtypes
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    df[col] = pd.to_numeric(df[col], errors='ignore')
                except:
                    pass
            elif df[col].dtype == 'float64':
                df[col] = df[col].astype('float32')
        
        # Set index if time column exists
        time_cols = ['time', 'timestamp', 'datetime']
        for col in time_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')
                df.set_index(col, inplace=True)
                break
        
        return df


class AdaptiveRateLimiter:
    """Adaptive rate limiting based on system performance"""
    
    def __init__(self, initial_delay: float = 1.0, max_delay: float = 60.0):
        self.current_delay = initial_delay
        self.max_delay = max_delay
        self.min_delay = 0.1
        self._error_count = 0
        self._success_count = 0
        self._last_adjustment = time.time()
        self._lock = threading.RLock()
    
    def wait(self) -> None:
        """Wait based on current rate limit"""
        time.sleep(self.current_delay)
    
    def record_success(self) -> None:
        """Record successful operation"""
        with self._lock:
            self._success_count += 1
            self._adjust_rate()
    
    def record_error(self) -> None:
        """Record failed operation"""
        with self._lock:
            self._error_count += 1
            self._adjust_rate()
    
    def _adjust_rate(self) -> None:
        """Adjust rate based on success/error ratio"""
        current_time = time.time()
        
        # Only adjust every 10 operations or every 30 seconds
        if (current_time - self._last_adjustment < 30 and 
            self._success_count + self._error_count < 10):
            return
        
        total_ops = self._success_count + self._error_count
        if total_ops == 0:
            return
        
        error_rate = self._error_count / total_ops
        
        # Adjust delay based on error rate
        if error_rate > 0.3:  # High error rate
            self.current_delay = min(self.current_delay * 1.5, self.max_delay)
        elif error_rate < 0.1:  # Low error rate
            self.current_delay = max(self.current_delay * 0.8, self.min_delay)
        
        # Reset counters
        self._success_count = 0
        self._error_count = 0
        self._last_adjustment = current_time


# Global rate limiter for API calls
api_rate_limiter = AdaptiveRateLimiter(initial_delay=0.5, max_delay=10.0)


def get_performance_report() -> Dict[str, Any]:
    """Get comprehensive performance report"""
    slow_ops = perf_monitor.get_slow_operations(threshold_ms=50.0)
    
    return {
        'slow_operations': slow_ops,
        'cache_stats': {
            'price_cache': price_cache.size(),
            'signal_cache': signal_cache.size(),
            'ta_cache': ta_cache.size(),
            'sentiment_cache': sentiment_cache.size()
        },
        'rate_limiter_delay': api_rate_limiter.current_delay
    }


def cleanup_caches() -> None:
    """Clean up expired cache entries"""
    total_cleared = 0
    total_cleared += price_cache.clear_expired()
    total_cleared += signal_cache.clear_expired()
    total_cleared += ta_cache.clear_expired()
    total_cleared += sentiment_cache.clear_expired()
    
    if total_cleared > 0:
        print(f"Cleaned {total_cleared} expired cache entries")
