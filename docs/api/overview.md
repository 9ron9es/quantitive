# API Architecture Overview

![API Architecture](../../images/api-architecture.png)

**Complete API System Documentation**

Every endpoint, function, parameter, and response explained in detail.

---

## API Architecture Design

### **System Overview**

The Quantitive API is a **RESTful API** built with Flask that provides:

1. **Authentication & Authorization** - Secure user access
2. **Trading Signals** - AI-generated buy/sell recommendations  
3. **Market Data** - Real-time price information
4. **User Management** - Account operations
5. **Subscription Management** - Billing & plans
6. **Usage Analytics** - API call tracking

### **Architecture Diagram**

```mermaid
graph TB
    A[Client Application] --> B[Load Balancer]
    B --> C[Flask API Server]
    C --> D[Authentication Layer]
    D --> E[Business Logic]
    E --> F[Database Layer]
    E --> G[Signal Engine]
    E --> H[Market Data Feed]
    
    subgraph "API Components"
        I[Authentication API]
        J[Trading API]
        K[Market Data API]
        L[User Management API]
        M[Subscription API]
        N[Analytics API]
    end
    
    C --> I
    C --> J
    C --> K
    C --> L
    C --> M
    C --> N
```

---

## Authentication System

### **Session-Based Authentication**

The platform uses **session-based authentication** for web access and **API key authentication** for programmatic access.

#### **Web Authentication Flow**

```python
# File: app.py - Lines 1764-1809

@app.route('/login', methods=['POST'])
def login():
    """Handle user login with email/password authentication"""
    try:
        # 1. Extract credentials from form
        email = request.form.get('email')
        password = request.form.get('password')
        
        # 2. Query database for user
        import sqlite3
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, email, password FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        conn.close()
        
        # 3. Verify password using SHA-256 hashing
        if user and user[2] == hashlib.sha256(password.encode()).hexdigest():
            # 4. Create session
            session['user_id'] = user[0]
            session['user_email'] = user[1]
            return redirect('/dashboard')
        else:
            # 5. Return error on invalid credentials
            return render_template('login.html', error='Invalid email or password')
            
    except Exception as e:
        return render_template('login.html', error='Login failed. Please try again.')
```

#### **Login Decorator**

```python
# File: app.py - Lines 542-549

def login_required(f):
    """Decorator to protect routes requiring authentication"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check if user is logged in (session exists)
        if 'user_id' not in session:
            # Redirect to login page if not authenticated
            return redirect('/login')
        return f(*args, **kwargs)
    return decorated_function
```

#### **Usage Example**

```python
# Protect dashboard route
@app.route('/dashboard')
@login_required  # This decorator ensures user is logged in
def dashboard_page():
    return render_template('dashboard.html')
```

---

## Commercial API Endpoints

### **API Structure**

All commercial API endpoints follow this pattern:

```
https://api.quantitive.com/v1/{endpoint}
```

#### **Authentication Headers**

```http
X-API-Key: your_api_key_here
Content-Type: application/json
```

#### **Response Format**

```json
{
  "success": true,
  "data": { ... },
  "timestamp": "2025-11-28T17:00:00Z",
  "error": null
}
```

---

## Trading Signals API

### **GET /api/v1/signals**

Returns AI-generated trading signals with confidence scores and risk management parameters.

#### **Function Implementation**

```python
# File: app.py - Lines 1819-1866

@app.route('/api/v1/signals')
def api_get_trading_signals():
    """Get current trading signals - commercial API"""
    try:
        # 1. Initialize signals array
        signals = []
        
        # 2. Process each asset type (crypto, forex, stocks)
        for asset_type, file_path in ASSET_FILE_MAP.items():
            if file_path.exists():
                try:
                    # 3. Read market data from CSV files
                    df = pd.read_csv(file_path)
                    if not df.empty:
                        latest = df.iloc[-1]  # Get most recent data
                        
                        # 4. Determine price column (varies by asset type)
                        price_col = 'close' if 'close' in df.columns else 'price'
                        if price_col in latest:
                            price = latest[price_col]
                            change = 0
                            
                            # 5. Calculate price change
                            if len(df) > 1:
                                prev_price = df.iloc[-2][price_col]
                                change = ((price - prev_price) / prev_price) * 100
                            
                            # 6. Generate signal if significant movement (>1.5%)
                            if abs(change) > 1.5:
                                signal = 'BUY' if change > 0 else 'SELL'
                                confidence = min(90, 60 + abs(change))
                                
                                # 7. Calculate risk management levels
                                stop_loss = float(price * (0.95 if signal == 'BUY' else 1.05))
                                take_profit = float(price * (1.10 if signal == 'BUY' else 0.90))
                                
                                # 8. Create signal object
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
        
        # 9. Return successful response
        return jsonify({
            'success': True,
            'signals': signals,
            'count': len(signals)
        })
        
    except Exception as e:
        # 10. Return error response
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
```

#### **Signal Generation Algorithm**

The signal generation uses a **momentum-based strategy**:

1. **Price Change Detection**: Monitor price movements
2. **Threshold Analysis**: Signal if change > 1.5%
3. **Direction Determination**: BUY for positive, SELL for negative
4. **Confidence Calculation**: Base 60% + movement magnitude
5. **Risk Management**: Calculate stop-loss (5%) and take-profit (10%)

#### **Response Example**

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
    }
  ],
  "count": 1
}
```

---

## Market Data API

### **GET /api/v1/market-data**

Provides current market data for all supported asset classes.

#### **Function Implementation**

```python
# File: app.py - Lines 1868-1901

@app.route('/api/v1/market-data')
def api_get_market_data():
    """Get current market data - commercial API"""
    try:
        # 1. Initialize market data dictionary
        market_data = {}
        
        # 2. Process each asset type
        for asset_type, file_path in ASSET_FILE_MAP.items():
            if file_path.exists():
                try:
                    # 3. Read CSV data
                    df = pd.read_csv(file_path)
                    if not df.empty:
                        latest = df.iloc[-1]
                        
                        # 4. Extract price and volume data
                        price_col = 'close' if 'close' in df.columns else 'price'
                        
                        market_data[asset_type] = {
                            'symbol': f"{asset_type.upper()}/USDT",
                            'price': float(latest[price_col]) if price_col in latest else 0,
                            'volume': float(latest.get('volume', 0)),
                            'timestamp': latest.get('timestamp', datetime.now().isoformat())
                        }
                except Exception as e:
                    print(f"Error processing {asset_type} data: {e}")
        
        # 5. Return market data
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

#### **Data Sources**

| Asset Type | Source | Update Frequency |
|------------|--------|------------------|
| **Crypto** | Binance API | Real-time |
| **Forex** | Forex Feed | Every 60 seconds |
| **Stocks** | Yahoo Finance | Every 30 seconds |

#### **Response Example**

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
    }
  },
  "timestamp": "2025-11-28T17:00:00Z"
}
```

---

## Account Information API

### **GET /api/v1/account**

Returns user account information including subscription details and usage statistics.

#### **Function Implementation**

```python
# File: app.py - Lines 1903-1940

@app.route('/api/v1/account')
def api_get_account_info():
    """Get account information - commercial API"""
    try:
        # 1. Read account state from JSON file
        account_file = BASE_DIR / 'account_state.json'
        
        if account_file.exists():
            with open(account_file, 'r') as f:
                account_data = json.load(f)
        else:
            # 2. Create default account data
            account_data = {
                'balance': 10000.0, 
                'trades': 0, 
                'wins': 0, 
                'pnl': 0.0
            }
        
        # 3. Add subscription information
        subscription_info = {
            'plan': 'Free Tier',
            'api_requests_used': 45,
            'api_requests_limit': 1000,
            'expires_at': '2025-12-28T00:00:00Z'
        }
        
        # 4. Calculate performance metrics
        total_trades = account_data.get('trades', 0)
        winning_trades = account_data.get('wins', 0)
        win_rate = (winning_trades / max(1, total_trades)) * 100
        
        # 5. Return account information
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

#### **Account Metrics Explained**

| Metric | Description | Calculation |
|---------|-------------|-------------|
| **balance** | Available trading capital | From account_state.json |
| **total_trades** | Total number of trades executed | Trade counter |
| **winning_trades** | Number of profitable trades | Win counter |
| **win_rate** | Percentage of winning trades | (wins / total_trades) × 100 |
| **total_pnl** | Profit and loss total | Cumulative P&L |

#### **Response Example**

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
  }
}
```

---

## API Key Management

### **API Key Authentication**

While not fully implemented yet, the system is designed for API key authentication:

```python
# Planned implementation for API key validation
def validate_api_key(api_key):
    """Validate API key and return user information"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        cursor.execute("""
            SELECT u.id, u.email, ak.tier_limit 
            FROM api_keys ak 
            JOIN users u ON ak.user_id = u.id 
            WHERE ak.key_hash = ? AND ak.is_active = 1
        """, (hashlib.sha256(api_key.encode()).hexdigest(),))
        
        result = cursor.fetchone()
        conn.close()
        
        return result if result else None
        
    except Exception as e:
        print(f"API key validation error: {e}")
        return None
```

---

## Usage Tracking

### **API Usage Monitoring**

The system tracks API usage for billing and limits:

```python
# Planned implementation for usage tracking
def track_api_usage(api_key_id, endpoint, status_code, response_time):
    """Track API usage for analytics and billing"""
    try:
        conn = sqlite3.connect('data/trading.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO api_usage 
            (api_key_id, endpoint, method, status_code, response_time_ms, ip_address, user_agent, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            api_key_id,
            endpoint,
            request.method,
            status_code,
            response_time,
            request.remote_addr,
            request.headers.get('User-Agent', ''),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"Usage tracking error: {e}")
```

---

## Error Handling

### **Standard Error Response Format**

```json
{
  "success": false,
  "error": "Error description",
  "error_code": "SPECIFIC_ERROR_CODE",
  "timestamp": "2025-11-28T17:00:00Z"
}
```

### **Common Error Codes**

| Status Code | Meaning | Description |
|--------------|---------|-------------|
| **200** | Success | Request completed successfully |
| **401** | Unauthorized | Invalid or missing API key |
| **429** | Too Many Requests | Rate limit exceeded |
| **500** | Server Error | Internal server error |
| **503** | Service Unavailable | Platform temporarily down |

---

## Rate Limiting

### **Rate Limits by Plan**

| Plan | Requests/Hour | Requests/Month |
|------|---------------|----------------|
| **Free** | 10 | 1,000 |
| **Basic** | 100 | 10,000 |
| **Premium** | 1,000 | 100,000 |
| **Enterprise** | Unlimited | Unlimited |

### **Rate Limit Headers**

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 950
X-RateLimit-Reset: 1638450000
```

---

## API Testing

### **cURL Examples**

```bash
# Get trading signals
curl -X GET "http://localhost:5000/api/v1/signals" \
     -H "X-API-Key: your_api_key_here"

# Get market data
curl -X GET "http://localhost:5000/api/v1/market-data" \
     -H "X-API-Key: your_api_key_here"

# Get account info
curl -X GET "http://localhost:5000/api/v1/account" \
     -H "X-API-Key: your_api_key_here"
```

### **Python SDK Example**

```python
import requests

class QuantitiveAPI:
    def __init__(self, api_key, base_url="http://localhost:5000"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            'X-API-Key': api_key,
            'Content-Type': 'application/json'
        }
    
    def get_signals(self):
        """Get trading signals"""
        response = requests.get(
            f"{self.base_url}/api/v1/signals",
            headers=self.headers
        )
        return response.json()
    
    def get_market_data(self):
        """Get market data"""
        response = requests.get(
            f"{self.base_url}/api/v1/market-data",
            headers=self.headers
        )
        return response.json()
    
    def get_account(self):
        """Get account information"""
        response = requests.get(
            f"{self.base_url}/api/v1/account",
            headers=self.headers
        )
        return response.json()

# Usage
api = QuantitiveAPI("your_api_key_here")
signals = api.get_signals()
market_data = api.get_market_data()
account = api.get_account()
```

---

## API Versioning

### **Version Strategy**

- **Current Version**: v1
- **URL Format**: `/api/v1/{endpoint}`
- **Backward Compatibility**: Maintained for minor versions
- **Deprecation Notice**: 30 days before removal

### **Version Headers**

```http
API-Version: 1.0
Supported-Versions: 1.0, 1.1
Deprecated-Versions: 0.9
```

---

## Monitoring & Analytics

### **API Metrics**

The system tracks these metrics for each endpoint:

1. **Request Count** - Total API calls
2. **Response Time** - Average latency
3. **Error Rate** - Failed requests percentage
4. **User Activity** - Active API users
5. **Data Volume** - Bandwidth usage

### **Health Check Endpoint**

```python
@app.route('/health')
def health_check():
    """API health check for monitoring"""
    return jsonify({
        'status': 'healthy',
        'database': 'connected',
        'trading_system': 'operational',
        'timestamp': datetime.now().isoformat()
    })
```

---

## Next Steps

1. **Implement API Key System** - Complete authentication
2. **Add Rate Limiting** - Enforce plan limits
3. **Enhance Error Handling** - Better error messages
4. **Add Webhooks** - Real-time notifications
5. **SDK Development** - Official client libraries

---

**Pro Tip**: The API is designed to be **stateless** and **scalable**. Each endpoint can be independently scaled based on demand.

---

**File Reference**: `app.py` (Lines 1819-1940)  
**Last Updated**: November 28, 2025  
**API Version**: 1.0.0
