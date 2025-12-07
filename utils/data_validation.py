"""
Data validation utilities for trading system
"""
import pandas as pd
import numpy as np
from typing import Tuple, Optional, Dict, Any


def validate_dataframe_quality(df: pd.DataFrame, min_points: int = 100) -> Tuple[bool, str]:
    """
    Comprehensive data quality validation
    
    Args:
        df: DataFrame to validate
        min_points: Minimum required data points
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if df is None or df.empty:
        return False, "DataFrame is empty or None"
    
    if len(df) < min_points:
        return False, f"Insufficient data: {len(df)} points (minimum {min_points} required)"
    
    # Check for required columns
    required_cols = ['open', 'high', 'low', 'close']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        return False, f"Missing required columns: {missing_cols}"
    
    # Check for NaN values in critical columns
    critical_cols = ['close', 'high', 'low']
    for col in critical_cols:
        if col in df.columns:
            nan_count = df[col].isna().sum()
            if nan_count > len(df) * 0.05:  # Allow up to 5% NaN
                return False, f"Too many NaN values in {col}: {nan_count} ({nan_count/len(df)*100:.1f}%)"
    
    # Check for data consistency
    if 'high' in df.columns and 'low' in df.columns:
        invalid_prices = (df['high'] < df['low']).sum()
        if invalid_prices > 0:
            return False, f"Invalid price data: high < low in {invalid_prices} rows"
    
    # Check for reasonable price ranges (no extreme outliers)
    if 'close' in df.columns:
        close_series = df['close'].dropna()
        if len(close_series) > 0:
            q1, q3 = close_series.quantile([0.25, 0.75])
            iqr = q3 - q1
            lower_bound = q1 - 3 * iqr
            upper_bound = q3 + 3 * iqr
            
            outliers = ((close_series < lower_bound) | (close_series > upper_bound)).sum()
            if outliers > len(close_series) * 0.01:  # Allow up to 1% outliers
                return False, f"Too many price outliers: {outliers} ({outliers/len(close_series)*100:.1f}%)"
    
    return True, "Data validation passed"


def validate_latest_data_point(df: pd.DataFrame) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """
    Validate the latest data point for signal generation
    
    Returns:
        Tuple of (is_valid, error_message, latest_data)
    """
    if df is None or df.empty:
        return False, "No data available", {}
    
    try:
        latest = df.iloc[-1]
        
        # Check for NaN in critical fields
        critical_fields = ['close', 'high', 'low']
        for field in critical_fields:
            if field in latest and pd.isna(latest[field]):
                return False, f"NaN value in critical field: {field}", {}
        
        # Validate price relationships
        if 'high' in latest and 'low' in latest:
            if latest['high'] < latest['low']:
                return False, "Invalid price: high < low", {}
        
        # Check for reasonable values (not zero, not extreme)
        if 'close' in latest:
            close_price = latest['close']
            if close_price <= 0 or close_price > 1e9:  # Reasonable price range
                return False, f"Unreasonable close price: {close_price}", {}
        
        return True, None, latest.to_dict()
        
    except Exception as e:
        return False, f"Error validating latest data: {e}", {}


def safe_get_latest_value(df: pd.DataFrame, column: str, default: float = 0.0) -> float:
    """
    Safely get the latest value from a DataFrame column
    
    Args:
        df: DataFrame to get value from
        column: Column name
        default: Default value if column doesn't exist or is NaN
        
    Returns:
        Latest value or default
    """
    if df is None or df.empty or column not in df.columns:
        return default
    
    try:
        value = df[column].iloc[-1]
        if pd.isna(value) or not np.isfinite(value):
            return default
        return float(value)
    except (IndexError, KeyError, ValueError):
        return default


def calculate_atr_safety_check(df: pd.DataFrame, period: int = 14) -> Tuple[bool, Optional[float]]:
    """
    Calculate ATR with safety checks
    
    Returns:
        Tuple of (is_valid, atr_value)
    """
    if df is None or df.empty or len(df) < period + 1:
        return False, None
    
    try:
        high = df['high'].rolling(window=period).max()
        low = df['low'].rolling(window=period).min()
        tr = high - low
        atr = tr.rolling(window=period).mean()
        
        latest_atr = atr.iloc[-1]
        if pd.isna(latest_atr) or latest_atr <= 0:
            return False, None
        
        # Sanity check: ATR shouldn't be more than 50% of price
        if 'close' in df.columns:
            close_price = df['close'].iloc[-1]
            if latest_atr > close_price * 0.5:
                return False, None
        
        return True, float(latest_atr)
        
    except Exception:
        return False, None


def validate_signal_inputs(
    model: Any, 
    feature_columns: list, 
    latest_features: dict, 
    current_price: float
) -> Tuple[bool, str]:
    """
    Validate inputs for signal generation
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if model is None:
        return False, "Model is None"
    
    if not feature_columns:
        return False, "No feature columns provided"
    
    if not latest_features:
        return False, "No latest features available"
    
    if current_price <= 0 or current_price > 1e9:
        return False, f"Invalid current price: {current_price}"
    
    # Check if we have enough valid features
    valid_features = [col for col in feature_columns if col in latest_features and not pd.isna(latest_features[col])]
    if len(valid_features) < len(feature_columns) * 0.8:  # Need at least 80% of features
        return False, f"Insufficient valid features: {len(valid_features)}/{len(feature_columns)}"
    
    return True, "Signal inputs validated"
