# Web App Integration - Unified Signal Generator

## ✅ What's Been Integrated

The unified signal generator is now fully integrated into your web app! Here's what's been added:

### 1. **Backend API Endpoints** (`app.py`)

#### New Endpoints:
- `POST /api/unified-signals/generate` - Generate a unified signal for a symbol
- `POST /api/unified-signals/scout/<scout_id>` - Execute a scout trade
- `POST /api/unified-signals/monitor` - Monitor scout trades and get confirmed signals
- `GET /api/unified-signals/status` - Get status of unified signal generator
- `GET /api/unified-signals/component-scores/<asset_type>/<symbol>` - Get detailed component scores

#### Updated Endpoints:
- `GET /api/scout-data` - Now uses unified signal generator if available (with fallback)

### 2. **Frontend JavaScript** (`static/js/unified_signals.js`)

New `UnifiedSignalsManager` class that:
- Automatically updates every 10 seconds
- Displays active scout trades with component scores
- Shows confirmed signals
- Provides modal to view detailed component scores
- Handles all unified signal interactions

### 3. **Updated Scout Page** (`templates/scout.html`)

Added new section showing:
- Unified Signal Generator status
- Active scout trades with combined scores
- Component score breakdown (CRT, Liquidity, Order Blocks, ML)
- Confirmed signals ready for full trade execution

## 🚀 How to Use

### 1. Start the Web App

```bash
python app.py
```

The app will automatically:
- Try to load the unified signal generator
- Fall back gracefully if it's not available
- Show status in the UI

### 2. View Unified Signals

Navigate to `/scout` page to see:
- **Unified Signal Generator** section at the top
- Active scout trades with scores
- Confirmed signals ready for execution

### 3. View Component Scores

Click "View Scores" button on any scout trade to see:
- Combined score breakdown
- Individual component scores (CRT, Liquidity, Order Blocks, ML)
- Signal confirmation status

### 4. Monitor Scout Trades

The system automatically:
- Monitors scout trades every 10 seconds
- Confirms signals when profit threshold is reached
- Updates the UI in real-time

## 📊 API Usage Examples

### Generate a Signal

```javascript
fetch('/api/unified-signals/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
        asset_type: 'crypto',
        symbol: 'BTCUSDT',
        current_price: 50000
    })
})
.then(r => r.json())
.then(data => {
    if (data.success) {
        console.log('Signal:', data.signal);
        console.log('Score:', data.signal.combined_score);
    }
});
```

### Get Component Scores

```javascript
fetch('/api/unified-signals/component-scores/crypto/BTCUSDT')
.then(r => r.json())
.then(data => {
    console.log('Component Scores:', data.component_scores);
    // { crt: 0.65, liquidity: 0.70, order_blocks: 0.80, ml: 0.75 }
});
```

### Monitor Scout Trades

```javascript
fetch('/api/unified-signals/monitor', { method: 'POST' })
.then(r => r.json())
.then(data => {
    console.log('Confirmed signals:', data.confirmed_signals);
    console.log('Active scouts:', data.active_scouts);
});
```

## 🎨 UI Features

### Scout Page (`/scout`)

1. **Unified Signal Generator Card**
   - Status badge (Active/Unavailable)
   - Active scouts count
   - Confirmed signals count
   - Active scout trades with:
     - Signal direction (BUY/SELL)
     - Combined score
     - Entry, TP, SL levels
     - "View Scores" button

2. **Component Scores Modal**
   - Opens when clicking "View Scores"
   - Shows breakdown of:
     - CRT Score (25% weight)
     - Liquidity Score (25% weight)
     - Order Blocks (20% weight)
     - ML Score (30% weight)
   - Visual progress bars
   - Confirmation status

3. **Confirmed Signals**
   - Shows signals that passed scout test
   - Profit percentage achieved
   - Ready for full trade execution

## 🔧 Configuration

The unified signal generator uses `unified_signal_config.json`:

```json
{
  "signal_weights": {
    "crt": 0.25,
    "liquidity": 0.25,
    "order_blocks": 0.20,
    "ml": 0.30
  },
  "scout_mode": {
    "enabled": true,
    "scout_size_usd": 10,
    "confirmation_profit_pct": 1.0
  }
}
```

Edit this file to adjust:
- Signal weights
- Scout trade size
- Confirmation threshold
- Score thresholds

## 🐛 Troubleshooting

### Unified Signals Not Showing

1. **Check if generator is loaded:**
   ```python
   # In Python console
   from unified_signal_generator import UnifiedSignalGenerator
   generator = UnifiedSignalGenerator()
   ```

2. **Check browser console:**
   - Open DevTools (F12)
   - Look for errors in Console tab
   - Check Network tab for failed API calls

3. **Check server logs:**
   - Look for "Warning: Unified signal generator not available"
   - Check for import errors

### Scout Trades Not Confirming

1. **Check confirmation threshold:**
   - Default is 1% profit
   - Lower in config if needed

2. **Check scout monitoring:**
   - Ensure `/api/unified-signals/monitor` is being called
   - Check that prices are updating

3. **Check scout file:**
   - Verify `scout_trades.json` exists
   - Check file permissions

## 📝 Next Steps

1. **Test the Integration:**
   - Start the web app
   - Navigate to `/scout` page
   - Verify unified signals are showing

2. **Generate Test Signals:**
   - Use the API to generate signals
   - Watch scout trades execute
   - Monitor for confirmations

3. **Customize Display:**
   - Modify `unified_signals.js` for custom UI
   - Adjust update intervals
   - Add custom metrics

4. **Integrate with Trading:**
   - Connect confirmed signals to trade execution
   - Add alerts for confirmed signals
   - Track performance metrics

## 🎯 Key Features

✅ **Automatic Updates** - Refreshes every 10 seconds  
✅ **Component Scores** - See breakdown of signal factors  
✅ **Scout Monitoring** - Real-time scout trade tracking  
✅ **Signal Confirmation** - Automatic confirmation when profit reached  
✅ **Graceful Fallback** - Works even if unified generator unavailable  
✅ **Visual Feedback** - Progress bars, badges, and status indicators  

---

**The web app is now fully integrated with the unified signal generator!** 🎉

Navigate to `/scout` to see it in action.

