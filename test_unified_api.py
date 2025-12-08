"""
Test script to check if the unified signals API endpoints are working correctly
"""
import requests
import json

# Test the unified signals status endpoint
def test_unified_status():
    try:
        response = requests.get('http://localhost:5000/api/unified-signals/status')
        print(f"Status endpoint response: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Status data: {json.dumps(data, indent=2)}")
            return data
        else:
            print(f"Error: {response.text}")
            return None
    except Exception as e:
        print(f"Error testing status endpoint: {e}")
        return None

# Test the scout data endpoint
def test_scout_data():
    try:
        response = requests.get('http://localhost:5000/api/scout-data')
        print(f"\nScout data endpoint response: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Scout data: {json.dumps(data, indent=2)}")
            return data
        else:
            print(f"Error: {response.text}")
            return None
    except Exception as e:
        print(f"Error testing scout data endpoint: {e}")
        return None

if __name__ == "__main__":
    print("Testing unified signals API endpoints...")
    status_data = test_unified_status()
    scout_data = test_scout_data()
    
    if status_data and scout_data:
        print("\n[SUCCESS] API endpoints are working!")
    else:
        print("\n[FAILED] API endpoints are not working properly")
