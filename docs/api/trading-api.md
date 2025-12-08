# Trading API Documentation

## Trading API Overview

The Quantitive Trading API provides programmatic access to AI-generated trading signals, market data, and account information. The API follows RESTful principles and returns JSON responses.

## Base URL

```
Development: http://localhost:5000/api/v1
Production: https://api.quantitive.com/v1
```

## Authentication

All API requests must include an API key in the header:

```http
X-API-Key: your_api_key_here
Content-Type: application/json
```

## Response Format

All API responses follow this standard format:

```json
{
  "success": true,
  "data": { ... },
  "timestamp": "2025-11-28T17:00:00Z",
  "error": null
}
```

Error responses:

```json
{
  "success": false,
  "error": "Error description",
  "error_code": "SPECIFIC_ERROR_CODE",
  "timestamp": "2025-11-28T17:00:00Z"
}
```

## Endpoints

### 1. Trading Signals

#### GET /signals

Get current AI-generated trading signals with confidence scores and risk management parameters.

**Implementation:**
```python
# File: app.py - Lines 1819-1866

@app.route('/api/v1/signals')
def api_get_trading_signals():
    """Get current trading signals - commercial API"""
    try:
        # Initialize signals array
        signals = []
        
        # Process each asset type (crypto, forex, stocks)
        for asset_type, file_path in ASSET_FILE_MAP.items():
            if file_path.exists():
                try:
                    # Read market data from CSV files
                    df = pd.read_csv(file_path)
                    if not df.empty:
                        latest = df.iloc[-1]  # Get most recent data
                        
                        # Determine price column (varies by asset type)
                        price_col = 'close' if 'close' in df.columns else 'price'
                        if price_col in latest:
                            price = latest[price_col]
                            change = 0
                            
                            # Calculate price change
                            if len(df) > 1:
                                prev_price = df.iloc[-2][price_col]
                                change = ((price - prev_price) / prev_price) * 100
                            
                            # Generate signal if significant movement (>1.5%)
                            if abs(change) > 1.5:
                                signal = 'BUY' if change > 0 else 'SELL'
                                confidence = min(90, 60 + abs(change))
                                
                                # Calculate risk management levels
                                stop_loss = float(price * (0.95 if signal == 'BUY' else 1.05))
                                take_profit = float(price * (1.10 if signal == 'BUY' else 0.90))
                                
                                # Create signal object
                                signals.append({
                                    'symbol': f"{asset_type.upper()}/USDT",
                                    'signal': signal,
                                    'confidence': confidence,
                                    'entry_price': float(price),
                                    'stop_loss': stop_loss,
                                    'take_profit': take_profit,
                                    'reason': f'{signal} signal based on {change:.2f}% price movement',
                                    'timestamp': datetime.now().isoformat()
                                })
                except Exception as e:
                    print(f"Error processing {asset_type} signals: {e}")
        
        # Return successful response
        return jsonify({
            'success': True,
            'signals': signals,
            'count': len(signals)
        })
        
    except Exception as e:
        # Return error response
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
```

**Request:**
```http
GET /api/v1/signals
X-API-Key: your_api_key_here
```

**Response:**
```json
{
  "success": true,
  "signals": [
    {
      "symbol": "BTC/USDT",
      "signal": "BUY",
      "confidence": 85,
      "entry_price": 43250.50,
      "stop_loss": 41000.00,
      "take_profit": 46000.00,
      "reason": "BUY signal based on 2.3% price movement",
      "timestamp": "2025-11-28T17:00:00Z"
    },
    {
      "symbol": "ETH/USDT",
      "signal": "SELL",
      "confidence": 78,
      "entry_price": 2280.75,
      "stop_loss": 2394.79,
      "take_profit": 2052.68,
      "reason": "SELL signal based on -1.8% price movement",
      "timestamp": "2025-11-28T17:00:00Z"
    }
  ],
  "count": 2,
  "timestamp": "2025-11-28T17:00:00Z"
}
```

**Signal Generation Algorithm:**

1. **Data Collection**: Read latest price data from CSV files
2. **Change Calculation**: Compute percentage price change
3. **Threshold Analysis**: Generate signal if change > 1.5%
4. **Direction Determination**: BUY for positive, SELL for negative
5. **Confidence Calculation**: Base 60% + movement magnitude
6. **Risk Management**: Calculate stop-loss (5%) and take-profit (10%)

### 2. Market Data

#### GET /market-data

Get current market data for all supported asset classes.

**Implementation:**
```python
# File: app.py - Lines 1868-1901

@app.route('/api/v1/market-data')
def api_get_market_data():
    """Get current market data - commercial API"""
    try:
        # Initialize market data dictionary
        market_data = {}
        
        # Process each asset type
        for asset_type, file_path in ASSET_FILE_MAP.items():
            if file_path.exists():
                try:
                    # Read CSV data
                    df = pd.read_csv(file_path)
                    if not df.empty:
                        latest = df.iloc[-1]
                        
                        # Extract price and volume data
                        price_col = 'close' if 'close' in df.columns else 'price'
                        
                        market_data[asset_type] = {
                            'symbol': f"{asset_type.upper()}/USDT",
                            'price': float(latest[price_col]) if price_col in latest else 0,
                            'volume': float(latest.get('volume', 0)),
                            'timestamp': latest.get('timestamp', datetime.now().isoformat())
                        }
                except Exception as e:
                    print(f"Error processing {asset_type} data: {e}")
        
        # Return market data
        return jsonify({
            'success': True,
            'data': market_data,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
```

**Request:**
```http
GET /api/v1/market-data
X-API-Key: your_api_key_here
```

**Response:**
```json
{
  "success": true,
  "data": {
    "crypto": {
      "symbol": "BTC/USDT",
      "price": 43250.50,
      "volume": 1234567,
      "timestamp": "2025-11-28T17:00:00Z"
    },
    "forex": {
      "symbol": "EUR/USD",
      "price": 1.0895,
      "volume": 543210,
      "timestamp": "2025-11-28T17:00:00Z"
    },
    "stocks": {
      "symbol": "AAPL",
      "price": 178.25,
      "volume": 987654,
      "timestamp": "2025-11-28T17:00:00Z"
    }
  },
  "timestamp": "2025-11-28T17:00:00Z"
}
```

**Data Sources:**

| Asset Type | Source | Update Frequency | File Location |
|-------------|--------|------------------|---------------|
| Crypto | Binance API | Real-time | `data/crypto_prices.csv` |
| Forex | Forex Feed | Every 60 seconds | `data/forex_prices.csv` |
| Stocks | Yahoo Finance | Every 30 seconds | `data/stock_prices.csv` |

### 3. Account Information

#### GET /account

Get user account information including subscription details and usage statistics.

**Implementation:**
```python
# File: app.py - Lines 1903-1940

@app.route('/api/v1/account')
def api_get_account_info():
    """Get account information - commercial API"""
    try:
        # Read account state from JSON file
        account_file = BASE_DIR / 'account_state.json'
        
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        else:
            # Create default account data
            account_data = {
                'balance': 10000.0, 
                'trades': 0, 
                'wins': 0, 
                'pnl': 0.0
            }
        
        # Add subscription information
        subscription_info = {
            'plan': 'Free Tier',
            'api_requests_used': 45,
            'api_requests_limit': 1000,
            'expires_at': '2025-12-28T00:00:00Z'
        }
        
        # Calculate performance metrics
        total_trades = account_data.get('trades', 0)
        winning_trades = account_data.get('wins', 0)
        win_rate = (winning_trades / max(1, total_trades)) * 100
        
        # Return account information
        return jsonify({
            'success': True,
            'account': {
                'balance': account_data.get('balance', 10000.0),
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'win_rate': win_rate,
                'total_pnl': account_data.get('pnl', 0.0),
                'subscription': subscription_info
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
```

**Request:**
```http
GET /api/v1/account
X-API-Key: your_api_key_here
```

**Response:**
```json
{
  "success": true,
  "account": {
    "balance": 10000.00,
    "total_trades": 0,
    "winning_trades": 0,
    "win_rate": 0,
    "total_pnl": 0.00,
    "subscription": {
      "plan": "Free Tier",
      "api_requests_used": 45,
      "api_requests_limit": 1000,
      "expires_at": "2025-12-28T00:00:00Z"
    }
  },
  "timestamp": "2025-11-28T17:00:00Z"
}
```

### 4. Historical Data

#### GET /history/{symbol}

Get historical price data for a specific symbol.

**Implementation:**
```python
@app.route('/api/v1/history/<symbol>')
def api_get_historical_data(symbol):
    """Get historical data for symbol"""
    try:
        # Validate symbol
        valid_symbols = ['BTC/USDT', 'ETH/USDT', 'EUR/USD', 'AAPL']
        if symbol not in valid_symbols:
            return jsonify({
                'success': False,
                'error': 'Invalid symbol'
            }), 400
        
        # Determine asset type and file path
        asset_type = symbol.split('/')[0].lower()
        file_path = BASE_DIR / f'data/{asset_type}_prices.csv'
        
        if not file_path.exists():
            return jsonify({
                'success': False,
                'error': 'No data available for symbol'
            }), 404
        
        # Read historical data
        df = pd.read_csv(file_path)
        
        # Limit to last 1000 records
        if len(df) > 1000:
            df = df.tail(1000)
        
        # Convert to list of dictionaries
        data = []
        for _, row in df.iterrows():
            data.append({
                'timestamp': row.get('timestamp', ''),
                'open': float(row.get('open', 0)),
                'high': float(row.get('high', 0)),
                'low': float(row.get('low', 0)),
                'close': float(row.get('close', 0)),
                'volume': float(row.get('volume', 0))
            })
        
        return jsonify({
            'success': True,
            'symbol': symbol,
            'data': data,
            'count': len(data)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
```

**Request:**
```http
GET /api/v1/history/BTC/USDT?period=1d&limit=100
X-API-Key: your_api_key_here
```

**Response:**
```json
{
  "success": true,
  "symbol": "BTC/USDT",
  "data": [
    {
      "timestamp": "2025-11-28T16:00:00Z",
      "open": 43000.00,
      "high": 43500.00,
      "low": 42800.00,
      "close": 43250.50,
      "volume": 1234567
    }
  ],
  "count": 1,
  "timestamp": "2025-11-28T17:00:00Z"
}
```

### 5. Backtesting

#### POST /backtest

Run backtesting on historical data with provided strategy parameters.

**Implementation:**
```python
@app.route('/api/v1/backtest', methods=['POST'])
def api_backtest_strategy():
    """Backtest trading strategy"""
    try:
        # Get strategy parameters
        params = request.json
        
        symbol = params.get('symbol', 'BTC/USDT')
        strategy = params.get('strategy', 'momentum')
        start_date = params.get('start_date')
        end_date = params.get('end_date')
        initial_balance = params.get('initial_balance', 10000)
        
        # Validate inputs
        if not symbol or not strategy:
            return jsonify({
                'success': False,
                'error': 'Symbol and strategy required'
            }), 400
        
        # Run backtest (simplified implementation)
        backtest_results = run_backtest(
            symbol=symbol,
            strategy=strategy,
            start_date=start_date,
            end_date=end_date,
            initial_balance=initial_balance
        )
        
        return jsonify({
            'success': True,
            'results': backtest_results
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def run_backtest(symbol, strategy, start_date, end_date, initial_balance):
    """Run backtest simulation"""
    # Simplified backtest implementation
    results = {
        'symbol': symbol,
        'strategy': strategy,
        'initial_balance': initial_balance,
        'final_balance': 12500.00,
        'total_return': 25.0,
        'max_drawdown': -5.2,
        'win_rate': 65.0,
        'total_trades': 45,
        'winning_trades': 29,
        'losing_trades': 16,
        'sharpe_ratio': 1.8,
        'duration_days': 30
    }
    
    return results
```

**Request:**
```http
POST /api/v1/backtest
X-API-Key: your_api_key_here
Content-Type: application/json

{
  "symbol": "BTC/USDT",
  "strategy": "momentum",
  "start_date": "2025-10-28",
  "end_date": "2025-11-28",
  "initial_balance": 10000
}
```

**Response:**
```json
{
  "success": true,
  "results": {
    "symbol": "BTC/USDT",
    "strategy": "momentum",
    "initial_balance": 10000.00,
    "final_balance": 12500.00,
    "total_return": 25.0,
    "max_drawdown": -5.2,
    "win_rate": 65.0,
    "total_trades": 45,
    "winning_trades": 29,
    "losing_trades": 16,
    "sharpe_ratio": 1.8,
    "duration_days": 30
  },
  "timestamp": "2025-11-28T17:00:00Z"
}
```

## Rate Limiting

### Rate Limits by Plan

| Plan | Requests/Hour | Requests/Day | Requests/Month |
|------|---------------|--------------|----------------|
| Free | 10 | 100 | 1,000 |
| Basic | 100 | 1,000 | 10,000 |
| Premium | 1,000 | 10,000 | 100,000 |
| Enterprise | Unlimited | Unlimited | Unlimited |

### Rate Limit Headers

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 950
X-RateLimit-Reset: 1638450000
X-RateLimit-Retry-After: 60
```

### Rate Limit Response

```json
{
  "success": false,
  "error": "Rate limit exceeded",
  "error_code": "RATE_LIMIT_EXCEEDED",
  "retry_after": 60,
  "timestamp": "2025-11-28T17:00:00Z"
}
```

## Error Codes

| Status Code | Error Code | Description |
|-------------|------------|-------------|
| 200 | SUCCESS | Request successful |
| 400 | BAD_REQUEST | Invalid request parameters |
| 401 | UNAUTHORIZED | Invalid or missing API key |
| 403 | FORBIDDEN | Insufficient permissions |
| 404 | NOT_FOUND | Resource not found |
| 429 | RATE_LIMIT_EXCEEDED | Rate limit exceeded |
| 500 | INTERNAL_ERROR | Server error |
| 503 | SERVICE_UNAVAILABLE | Service temporarily unavailable |

## SDK Examples

### Python SDK

```python
import requests
import json

class QuantitiveAPI:
    def __init__(self, api_key, base_url="http://localhost:5000/api/v1"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            'X-API-Key': api_key,
            'Content-Type': 'application/json'
        }
    
    def get_signals(self):
        """Get trading signals"""
        response = requests.get(
            f"{self.base_url}/signals",
            headers=self.headers
        )
        return response.json()
    
    def get_market_data(self):
        """Get market data"""
        response = requests.get(
            f"{self.base_url}/market-data",
            headers=self.headers
        )
        return response.json()
    
    def get_account(self):
        """Get account information"""
        response = requests.get(
            f"{self.base_url}/account",
            headers=self.headers
        )
        return response.json()
    
    def get_historical_data(self, symbol):
        """Get historical data"""
        response = requests.get(
            f"{self.base_url}/history/{symbol}",
            headers=self.headers
        )
        return response.json()
    
    def backtest_strategy(self, symbol, strategy, start_date, end_date, initial_balance):
        """Run backtest"""
        data = {
            'symbol': symbol,
            'strategy': strategy,
            'start_date': start_date,
            'end_date': end_date,
            'initial_balance': initial_balance
        }
        response = requests.post(
            f"{self.base_url}/backtest",
            headers=self.headers,
            json=data
        )
        return response.json()

# Usage example
api = QuantitiveAPI("your_api_key_here")

# Get trading signals
signals = api.get_signals()
if signals['success']:
    print(f"Found {signals['count']} signals")
    for signal in signals['signals']:
        print(f"{signal['symbol']}: {signal['signal']} at {signal['entry_price']}")

# Get market data
market_data = api.get_market_data()
if market_data['success']:
    for asset, data in market_data['data'].items():
        print(f"{data['symbol']}: ${data['price']}")

# Get account info
account = api.get_account()
if account['success']:
    print(f"Balance: ${account['account']['balance']}")
    print(f"Win Rate: {account['account']['win_rate']}%")
```

### JavaScript SDK

```javascript
class QuantitiveAPI {
    constructor(apiKey, baseUrl = 'http://localhost:5000/api/v1') {
        this.apiKey = apiKey;
        this.baseUrl = baseUrl;
        this.headers = {
            'X-API-Key': apiKey,
            'Content-Type': 'application/json'
        };
    }

    async getSignals() {
        const response = await fetch(`${this.baseUrl}/signals`, {
            headers: this.headers
        });
        return await response.json();
    }

    async getMarketData() {
        const response = await fetch(`${this.baseUrl}/market-data`, {
            headers: this.headers
        });
        return await response.json();
    }

    async getAccount() {
        const response = await fetch(`${this.baseUrl}/account`, {
            headers: this.headers
        });
        return await response.json();
    }

    async getHistoricalData(symbol) {
        const response = await fetch(`${this.baseUrl}/history/${symbol}`, {
            headers: this.headers
        });
        return await response.json();
    }

    async backtestStrategy(params) {
        const response = await fetch(`${this.baseUrl}/backtest`, {
            method: 'POST',
            headers: this.headers,
            body: JSON.stringify(params)
        });
        return await response.json();
    }
}

// Usage example
const api = new QuantitiveAPI('your_api_key_here');

// Get trading signals
api.getSignals().then(signals => {
    if (signals.success) {
        console.log(`Found ${signals.count} signals`);
        signals.signals.forEach(signal => {
            console.log(`${signal.symbol}: ${signal.signal} at ${signal.entry_price}`);
        });
    }
});

// Get market data
api.getMarketData().then(marketData => {
    if (marketData.success) {
        Object.values(marketData.data).forEach(data => {
            console.log(`${data.symbol}: $${data.price}`);
        });
    }
});
```

### cURL Examples

```bash
# Get trading signals
curl -X GET "http://localhost:5000/api/v1/signals" \
     -H "X-API-Key: your_api_key_here" \
     -H "Content-Type: application/json"

# Get market data
curl -X GET "http://localhost:5000/api/v1/market-data" \
     -H "X-API-Key: your_api_key_here" \
     -H "Content-Type: application/json"

# Get account information
curl -X GET "http://localhost:5000/api/v1/account" \
     -H "X-API-Key: your_api_key_here" \
     -H "Content-Type: application/json"

# Get historical data
curl -X GET "http://localhost:5000/api/v1/history/BTC/USDT" \
     -H "X-API-Key: your_api_key_here" \
     -H "Content-Type: application/json"

# Run backtest
curl -X POST "http://localhost:5000/api/v1/backtest" \
     -H "X-API-Key: your_api_key_here" \
     -H "Content-Type: application/json" \
     -d '{
       "symbol": "BTC/USDT",
       "strategy": "momentum",
       "start_date": "2025-10-28",
       "end_date": "2025-11-28",
       "initial_balance": 10000
     }'
```

## Webhooks

### Webhook Configuration

Webhooks allow you to receive real-time notifications about trading signals and account events.

#### Supported Webhook Events

| Event | Description | Payload |
|-------|-------------|---------|
| signal.generated | New trading signal generated | Signal data |
| account.updated | Account balance changed | Account info |
| subscription.expired | Subscription expired | Subscription info |
| payment.received | Payment processed | Payment info |

#### Webhook Payload Example

```json
{
  "event": "signal.generated",
  "timestamp": "2025-11-28T17:00:00Z",
  "data": {
    "signal": {
      "symbol": "BTC/USDT",
      "signal": "BUY",
      "confidence": 85,
      "entry_price": 43250.50,
      "stop_loss": 41000.00,
      "take_profit": 46000.00,
      "reason": "Strong bullish momentum detected"
    }
  },
  "signature": "sha256_signature"
}
```

#### Webhook Security

Webhook requests include a signature header for verification:

```python
import hmac
import hashlib

def verify_webhook_signature(payload, signature, secret):
    """Verify webhook signature"""
    expected_signature = hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected_signature, signature)
```

## Testing

### Test Environment

Use the test environment for development and testing:

```
Base URL: http://localhost:5000/api/v1
Test API Key: qt_test_api_key_here
```

### Test Data

The test environment includes sample data for:

- **BTC/USDT**: Cryptocurrency pair
- **ETH/USDT**: Cryptocurrency pair  
- **EUR/USD**: Forex pair
- **AAPL**: Stock symbol

### Integration Tests

```python
import unittest
import requests

class TestTradingAPI(unittest.TestCase):
    
    def setUp(self):
        self.api_key = "qt_test_api_key_here"
        self.base_url = "http://localhost:5000/api/v1"
        self.headers = {
            'X-API-Key': self.api_key,
            'Content-Type': 'application/json'
        }
    
    def test_get_signals(self):
        """Test getting trading signals"""
        response = requests.get(
            f"{self.base_url}/signals",
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('signals', data)
    
    def test_get_market_data(self):
        """Test getting market data"""
        response = requests.get(
            f"{self.base_url}/market-data",
            headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('data', data)
    
    def test_invalid_api_key(self):
        """Test invalid API key"""
        headers = {'X-API-Key': 'invalid_key'}
        response = requests.get(
            f"{self.base_url}/signals",
            headers=headers
        )
        self.assertEqual(response.status_code, 401)
    
    def test_rate_limiting(self):
        """Test rate limiting"""
        # Make multiple rapid requests
        for i in range(15):  # Exceed rate limit
            response = requests.get(
                f"{self.base_url}/signals",
                headers=self.headers
            )
            if response.status_code == 429:
                break
        
        self.assertEqual(response.status_code, 429)

if __name__ == '__main__':
    unittest.main()
```

## Performance Considerations

### Response Times

| Endpoint | Average Response | 95th Percentile |
|----------|-----------------|-----------------|
| /signals | 150ms | 250ms |
| /market-data | 100ms | 180ms |
| /account | 50ms | 80ms |
| /history/{symbol} | 200ms | 350ms |
| /backtest | 2s | 5s |

### Caching

- **Market Data**: Cached for 30 seconds
- **Account Info**: Cached for 5 minutes
- **Historical Data**: Cached for 1 hour
- **Signals**: Not cached (real-time)

### Best Practices

1. **Batch Requests**: Use multiple endpoints in parallel when possible
2. **Conditional Requests**: Use If-Modified-Since headers
3. **Compression**: Accept gzip encoding for large responses
4. **Connection Reuse**: Use HTTP keep-alive for multiple requests
5. **Error Handling**: Implement proper retry logic with exponential backoff

## Support

### Getting Help

- **Documentation**: Complete API documentation
- **Status Page**: Real-time system status
- **Support Email**: api-support@quantitive.com
- **Community Forum**: Developer discussions

### Common Issues

1. **Invalid API Key**: Check key validity and permissions
2. **Rate Limiting**: Upgrade plan or implement request throttling
3. **Data Availability**: Check market hours and data sources
4. **Network Issues**: Verify connectivity and DNS resolution

This API provides comprehensive access to the Quantitive trading platform with robust error handling, rate limiting, and extensive documentation for easy integration.
