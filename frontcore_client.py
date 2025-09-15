import os
import requests
import json
from types import SimpleNamespace
from dotenv import load_dotenv

load_dotenv()

class MinimalFrontcoreClient:
    def __init__(self, base_url=None, api_key=None):
        self.base_url = base_url or os.getenv("FRONTCORE_BASE_URL", "https://api.frontcore.com/v2").rstrip('/')
        self.headers = {
            'X-API-Key': api_key or os.getenv("FRONTCORE_API_KEY"),
            'Accept': 'application/json'
        }
    
    def get_coursedate(self, coursedate_id):
        endpoint = f"{self.base_url}/coursedates"
        params = {
            'coursedate_id': coursedate_id,
            'include[]': ['instructors']
        }
        response = requests.get(endpoint, headers=self.headers, params=params)
        if response.ok:
            return json.loads(response.text, object_hook=lambda d: SimpleNamespace(**d))
        else:
            print(f"Error: {response.status_code} - {response.text}")
            return None
