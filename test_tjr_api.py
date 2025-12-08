"""
Test script to check if the TJR liquidity API endpoint is working correctly
"""
import requests
import json

# Test the TJR liquidity endpoint
def test_tjr_liquidity():
    try:
        response = requests.get('http://localhost:5000/api/tjr-liquidity')
        print(f"TJR liquidity endpoint response: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"TJR data: {json.dumps(data, indent=2)}")
            return data
        else:
            print(f"Error: {response.text}")
            return None
    except Exception as e:
        print(f"Error testing TJR endpoint: {e}")
        return None

if __name__ == "__main__":
    print("Testing TJR liquidity API endpoint...")
    tjr_data = test_tjr_liquidity()
    
    if tjr_data and tjr_data.get('success'):
        print("\n[SUCCESS] TJR API endpoint is working!")
    else:
        print("\n[FAILED] TJR API endpoint is not working properly")
