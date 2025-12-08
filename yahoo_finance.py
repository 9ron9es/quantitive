import yfinance as yf
import pandas as pd
import datetime as dt
import os
import time
from datetime import timezone
from database import Database, AssetType

TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "JPM", "JNJ", "V", "GC=F"]
INTERVAL = "1m"
stocks_running = False


def is_market_open(now_utc=None):
    """Return True if NYSE/NASDAQ open. Robust timezone handling and basic holiday checks.
    If now_utc is provided, it should be a datetime in UTC.
    """
    import datetime as _dt
    try:
        # get utc now if not provided
        if now_utc is None:
            now_utc = _dt.datetime.now(_dt.timezone.utc)
        # convert to US/Eastern using zoneinfo if available
        try:
            from zoneinfo import ZoneInfo
            eastern = ZoneInfo("US/Eastern")
            now_eastern = now_utc.astimezone(eastern)
        except Exception:
            try:
                import pytz
                eastern = pytz.timezone("US/Eastern")
                now_eastern = now_utc.astimezone(eastern)
            except Exception:
                # fallback naive conversion using offset estimation (not DST-perfect)
                offset = -5
                now_eastern = now_utc + _dt.timedelta(hours=offset)

        # Weekend check
        if now_eastern.weekday() >= 5:
            return False

        # Market hours
        market_open = now_eastern.replace(hour=9, minute=30, second=0, microsecond=0)
        market_close = now_eastern.replace(hour=16, minute=0, second=0, microsecond=0)
        if not (market_open <= now_eastern <= market_close):
            return False

        # Basic holiday checks (fixed-date & common movable holidays)
        y = now_eastern.year
        def nth_weekday_of_month(n, weekday, month, year):
            d = _dt.date(year, month, 1)
            count = 0
            while True:
                if d.weekday() == weekday:
                    count += 1
                    if count == n:
                        return d
                d += _dt.timedelta(days=1)

        def last_weekday_of_month(weekday, month, year):
            d = _dt.date(year, month, 1)
            # go to next month, step back
            if month == 12:
                d2 = _dt.date(year+1, 1, 1)
            else:
                d2 = _dt.date(year, month+1, 1)
            d = d2 - _dt.timedelta(days=1)
            while d.weekday() != weekday:
                d -= _dt.timedelta(days=1)
            return d

        # Fixed holidays
        fixed = [
            _dt.date(y, 1, 1),   # New Year's Day
            _dt.date(y, 6, 19),  # Juneteenth
            _dt.date(y, 7, 4),   # Independence Day
            _dt.date(y, 12, 25)  # Christmas
        ]
        # Movable: MLK (3rd Mon Jan), Presidents Day (3rd Mon Feb), Memorial Day (last Mon May),
        # Labor Day (1st Mon Sep), Thanksgiving (4th Thu Nov)
        try:
            mlk = nth_weekday_of_month(3, 0, 1, y)
            pres = nth_weekday_of_month(3, 0, 2, y)
            memorial = last_weekday_of_month(0, 5, y)
            labor = nth_weekday_of_month(1, 0, 9, y)
            thanksgiving = nth_weekday_of_month(4, 3, 11, y)
        except Exception:
            mlk = pres = memorial = labor = thanksgiving = None

        hols = set([d for d in fixed if d is not None])
        for d in (mlk, pres, memorial, labor, thanksgiving):
            if d:
                hols.add(d)

        # Good Friday approx: compute Easter and subtract 2 days
        try:
            # Anonymous Gregorian algorithm
            a = y % 19
            b = y // 100
            c = y % 100
            d = b // 4
            e = b % 4
            f = (b + 8) // 25
            g = (b - f + 1) // 3
            h = (19 * a + b - d - g + 15) % 30
            i = c // 4
            k = c % 4
            l = (32 + 2*e + 2*i - h - k) % 7
            m = (a + 11*h + 22*l) // 451
            month = (h + l - 7*m + 114) // 31
            day = ((h + l - 7*m + 114) % 31) + 1
            easter = _dt.date(y, month, day)
            good_friday = easter - _dt.timedelta(days=2)
            hols.add(good_friday)
        except Exception:
            pass

        today = now_eastern.date()
        if today in hols:
            return False

        return True
    except Exception as e:
        # On any unexpected error, conservatively return False (do not trade)
        print("is_market_open error:", e)
        return False

def fetch_latest_data():
    """Fetch stock data with better error handling"""
    try:
        # Use a wider date range to ensure we get data
        start_date = (dt.date.today() - dt.timedelta(days=7)).isoformat()
        
        data = yf.download(
            TICKERS, 
            start=start_date, 
            interval=INTERVAL, 
            group_by="ticker", 
            progress=False, 
            timeout=15
        )
        return data
    except Exception as e:
        print(f" Error fetching stock data: {e}")
        return None

def save_stock_data(data, filename='stocks.csv'):
    """Save stock data to CSV with proper timestamp handling"""
    if data is None or data.empty:
        print("️ No data to save")
        return None
        
    stock_records = []
    # Use timezone-aware timestamp
    timestamp = dt.datetime.now(timezone.utc).isoformat()
    
    valid_tickers = 0
    for ticker in TICKERS:
        try:
            if ticker in data and not data[ticker].empty:
                ticker_data = data[ticker]
                
                # Get the latest non-NaN entry
                latest_valid_index = ticker_data.last_valid_index()
                if latest_valid_index is None:
                    continue
                    
                latest = ticker_data.loc[latest_valid_index]
                
                open_price = latest.get('Open', 0)
                high_price = latest.get('High', 0)
                low_price = latest.get('Low', 0)
                close_price = latest.get('Close', 0)
                volume = latest.get('Volume', 0)
                
                # Check if we have valid price data
                if pd.notna(close_price) and close_price > 0:
                    stock_records.append({
                        'timestamp': timestamp,
                        'ticker': ticker,
                        'open': float(open_price),
                        'high': float(high_price),
                        'low': float(low_price),
                        'close': float(close_price),
                        'volume': int(volume) if pd.notna(volume) else 0
                    })
                    valid_tickers += 1
                    print(f" {ticker}: ${close_price:.2f}")
                else:
                    print(f"️ {ticker}: No valid price data")
            else:
                print(f" {ticker}: Not found in data")
                
        except Exception as e:
            print(f" Error processing {ticker}: {e}")
    
    if not stock_records:
        print("️ No valid stock records to save")
        return None
    
    # Create and save DataFrame
    df = pd.DataFrame(stock_records)

    try:
        if os.path.exists(filename):
            existing_df = pd.read_csv(filename)
            df = pd.concat([existing_df, df], ignore_index=True)

        df.to_csv(filename, index=False)
        print(f" Stock data saved - {valid_tickers}/{len(TICKERS)} tickers")

        # Also persist latest snapshot into main trading database
        db = Database()
        for rec in stock_records:
            try:
                ts = dt.datetime.fromisoformat(rec["timestamp"]).replace(tzinfo=None)
                db.save_market_data(
                    asset_type=AssetType.STOCKS.value,
                    symbol=rec["ticker"],
                    timestamp=ts,
                    open_price=float(rec["open"]),
                    high=float(rec["high"]),
                    low=float(rec["low"]),
                    close=float(rec["close"]),
                    volume=float(rec["volume"]),
                    indicators=None,
                )
            except Exception as e:
                print(f" Error saving {rec.get('ticker')} to DB: {e}")

        return df
    except Exception as e:
        print(f" Error saving to CSV/DB: {e}")
        return None

def run_stocks_stream():
    """Run continuous stock data stream with market hours check"""
    global stocks_running
    stocks_running = True
    
    print(" Starting CONTINUOUS stock data stream...")
    print(" Monitoring:", ", ".join(TICKERS))
    
    while stocks_running:
        try:
            current_time = dt.datetime.now().strftime('%H:%M:%S')
            
            # If market is closed, SKIP stocks but STILL fetch XAU (gold)
            if not is_market_open():
                if "GC=F" in TICKERS:
                    print(f" [{current_time}] Market closed - fetching gold only...")
                    data = fetch_latest_data()
                    if data is not None and not data.empty:
                        save_stock_data(data)
                    time.sleep(60)
                    continue
                else:
                    print(f" [{current_time}] Market closed - waiting...")
                    time.sleep(60)
                    continue

            print(f"\n [{current_time}] Fetching stock data...")
            data = fetch_latest_data()
            
            if data is not None and not data.empty:
                save_stock_data(data)
                print(" Stock data updated!")
            else:
                print(" No stock data fetched - market may be closed")
            
            # FIX: Reduced delay from 30s to 15s for faster stock updates
            for i in range(15):
                if not stocks_running:
                    break
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\n Stream interrupted by user")
            break
        except Exception as e:
            print(f" Stock stream error: {e}")
            time.sleep(30)

def stop_stocks_stream():
    """Stop the stock data stream"""
    global stocks_running
    stocks_running = False
    print(" Stock stream STOPPED")

def get_last_stock_data(filename='stocks.csv'):
    """Get the most recent stock data from CSV"""
    try:
        if os.path.exists(filename):
            df = pd.read_csv(filename)
            if not df.empty:
                # Get latest timestamp group
                latest_timestamp = df['timestamp'].max()
                latest_data = df[df['timestamp'] == latest_timestamp]
                return latest_data.to_dict('records')
        return None
    except Exception as e:
        print(f" Error reading stock data: {e}")
        return None

if __name__ == "__main__":
    try:
        run_stocks_stream()
    except KeyboardInterrupt:
        stop_stocks_stream()