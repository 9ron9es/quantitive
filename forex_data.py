import os
import pandas as pd
import requests
import time
from datetime import datetime
from dotenv import load_dotenv
from database import Database, AssetType

load_dotenv()

# Simple forex pairs
forex_pairs = {
    'EUR/USD': {'pip_value': 0.0001, 'name': 'Euro/US Dollar'},
    'GBP/USD': {'pip_value': 0.0001, 'name': 'British Pound/US Dollar'},
    'USD/JPY': {'pip_value': 0.01, 'name': 'US Dollar/Japanese Yen'},
    'USD/CHF': {'pip_value': 0.0001, 'name': 'US Dollar/Swiss Franc'},
    'AUD/USD': {'pip_value': 0.0001, 'name': 'Australian Dollar/US Dollar'},
    'USD/CAD': {'pip_value': 0.0001, 'name': 'US Dollar/Canadian Dollar'}
}

forex_running = False

def fetch_forex_rates():
    forex_data = []
    
    for pair, info in forex_pairs.items():
        base = pair.split('/')[0]
        quote = pair.split('/')[1]
        
        try:
            # Use Frankfurter.app - FREE, NO API KEY
            url = f"https://api.frankfurter.app/latest?from={base}&to={quote}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                rate = data['rates'].get(quote, None)
                
                if rate is not None:
                    rate_f = float(rate)
                    if rate_f > 0:
                        forex_data.append({
                            'timestamp': datetime.utcnow().isoformat(),
                            'pair': pair,
                            'base': base,
                            'quote': quote,
                            'rate': rate_f,
                            'pip_value': info.get('pip_value'),
                            'name': info.get('name')
                        })
                        print(f" {pair}: {rate_f:.4f}")
            
            time.sleep(0.1)  # Be nice to the API
            
        except Exception as e:
            print(f" Error fetching {pair}: {e}")
    
    return forex_data

def save_forex_data(forex_data, filename='forex.csv'):
    if not forex_data:
        print(" No forex data to save!")
        return None
        
    df = pd.DataFrame(forex_data)
    
    if os.path.exists(filename):
        existing_df = pd.read_csv(filename)
        df = pd.concat([existing_df, df], ignore_index=True)
    
    df.to_csv(filename, index=False)
    print(f" Forex data saved - {len(forex_data)} pairs")
    return df

def run_forex_stream():
    """Run this continuously from Flask"""
    global forex_running
    forex_running = True
    
    print(" Starting CONTINUOUS Forex data collection...")
    
    while forex_running:
        try:
            print(f"\n [{datetime.now().strftime('%H:%M:%S')}] Fetching forex rates...")
            forex_data = fetch_forex_rates()

            if forex_data:
                # Save to CSV (legacy)
                save_forex_data(forex_data)

                # Also persist into main trading database
                db = Database()
                for row in forex_data:
                    try:
                        ts = datetime.fromisoformat(row["timestamp"])
                        pair = row["pair"]
                        rate = float(row["rate"])
                        db.save_market_data(
                            asset_type=AssetType.FOREX.value,
                            symbol=pair,
                            timestamp=ts,
                            open_price=rate,
                            high=rate,
                            low=rate,
                            close=rate,
                            volume=0.0,
                            indicators=None,
                        )
                    except Exception as e:
                        print(f" Error saving forex {row.get('pair')}: {e}")
                print(" Forex data updated (CSV + DB)!")
            else:
                print(" No forex data fetched")
            
            # FIX: Reduced delay from 60s to 15s for faster forex updates
            for i in range(15):
                if not forex_running:
                    break
                time.sleep(1)
                
        except Exception as e:
            print(f" Forex stream error: {e}")
            time.sleep(60)

def stop_forex_stream():
    global forex_running
    forex_running = False
    print(" Forex stream STOPPED")

if __name__ == "__main__":
    run_forex_stream()