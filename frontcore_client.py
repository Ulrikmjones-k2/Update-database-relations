import os
import requests
import json
import time
import logging
from types import SimpleNamespace
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)

class MinimalFrontcoreClient:
    def __init__(self, base_url=None, api_key=None, max_retries=3, retry_delay=1):
        self.base_url = base_url or os.getenv("FRONTCORE_BASE_URL", "https://api.frontcore.com/v2").rstrip('/')
        self.headers = {
            'X-API-Key': api_key or os.getenv("FRONTCORE_API_KEY"),
            'Accept': 'application/json'
        }
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        # Validate API key
        if not self.headers['X-API-Key']:
            raise ValueError("FRONTCORE_API_KEY environment variable is required")

    def _make_request_with_retry(self, method, endpoint, params=None):
        """
        Make HTTP request with exponential backoff retry mechanism.

        Args:
            method: HTTP method ('GET', 'POST', etc.)
            endpoint: API endpoint URL
            params: Request parameters

        Returns:
            Response object or None if all retries failed
        """
        for attempt in range(self.max_retries + 1):
            try:

                response = requests.request(
                    method=method,
                    url=endpoint,
                    headers=self.headers,
                    params=params,
                    timeout=30
                )

                if response.ok:
                    return response
                elif response.status_code in [429, 502, 503, 504]:  # Retriable errors
                    if attempt < self.max_retries:
                        delay = self.retry_delay * (2 ** attempt)
                        print(f"Retriable error {response.status_code}, retrying in {delay}s")
                        logging.info(f"Retriable error {response.status_code}, retrying in {delay}s")
                        time.sleep(delay)
                        continue
                else:
                    print(f"Non-retriable error {response.status_code}: {response.text}")
                    logging.error(f"Non-retriable error {response.status_code}: {response.text}")
                    return response

            except requests.exceptions.RequestException as e:
                if attempt < self.max_retries:
                    delay = self.retry_delay * (2 ** attempt)
                    print(f"Request exception: {e}, retrying in {delay}s")
                    logging.info(f"Request exception: {e}, retrying in {delay}s")
                    time.sleep(delay)
                else:
                    print(f"Final request attempt failed: {e}")
                    logging.error(f"Final request attempt failed: {e}")
                    raise

        print(f"All retry attempts failed for {endpoint}")
        logging.error(f"All retry attempts failed for {endpoint}")
        return None
    
    def get_coursedate(self, coursedate_id, end_date_at_min=None):
        """
        Get a single coursedate by ID with validation.

        Args:
            coursedate_id: The ID of the coursedate (required)
            end_date_at_min: Optional datetime filter

        Returns:
            Coursedate data or None if error/not found

        Raises:
            ValueError: If coursedate_id is invalid
        """
        if not coursedate_id:
            raise ValueError("coursedate_id is required and cannot be empty")

        endpoint = f"{self.base_url}/coursedates"
        params = {
            'coursedate_id': str(coursedate_id),
            'include[]': ['instructors']
        }

        # Add date filter if specified
        if end_date_at_min is not None:
            if isinstance(end_date_at_min, datetime):
                params['end_date_at_min'] = end_date_at_min.isoformat()
            else:
                params['end_date_at_min'] = str(end_date_at_min)

        response = self._make_request_with_retry('GET', endpoint, params)
        if response and response.ok:
            try:
                data = json.loads(response.text, object_hook=lambda d: SimpleNamespace(**d))
                return data
            except json.JSONDecodeError as e:
                print(f"JSON decode error for coursedate {coursedate_id}: {e}")
                logging.error(f"JSON decode error for coursedate {coursedate_id}: {e}")
                return None
        elif response:
            print(f"API Error {response.status_code} for coursedate {coursedate_id}: {response.text}")
            logging.error(f"API Error {response.status_code} for coursedate {coursedate_id}: {response.text}")
            return None
        else:
            print(f"Failed to retrieve coursedate {coursedate_id} after all retries")
            logging.error(f"Failed to retrieve coursedate {coursedate_id} after all retries")
            return None

    def get_all_future_coursedates(self, end_date_at_min=None, limit=1000):
        """
        Fetch all coursedates that haven't ended yet with pagination

        Args:
            end_date_at_min: Optional datetime to filter courses (default: now)
            limit: Maximum number of courses per page (default: 1000)

        Returns:
            List of all future coursedate data or None if error
        """
        endpoint = f"{self.base_url}/coursedates"

        # Set default date filter to now
        if end_date_at_min is None:
            end_date_at_min = datetime.now()

        all_coursedates = []
        page = 1

        while True:
            params = {
                'include[]': ['instructors'],
                'limit': limit,
                'page': page
            }

            # Add date filter
            if isinstance(end_date_at_min, datetime):
                params['end_date_at_min'] = end_date_at_min.isoformat()
            else:
                params['end_date_at_min'] = end_date_at_min

            try:
                response = self._make_request_with_retry('GET', endpoint, params)
                if response and response.ok:
                    try:
                        data = response.json()

                        # Handle both list and dict response formats
                        if isinstance(data, list):
                            coursedates = data
                        else:
                            coursedates = data.get('items', [])

                        if not coursedates:
                            break  # No more data

                        # Convert to namespace objects
                        coursedates_ns = [json.loads(json.dumps(item), object_hook=lambda d: SimpleNamespace(**d)) for item in coursedates]
                        all_coursedates.extend(coursedates_ns)


                        # If we got less than the limit, we've reached the end
                        if len(coursedates) < limit:
                            break

                        page += 1
                    except json.JSONDecodeError as e:
                        print(f"JSON decode error on page {page}: {e}")
                        logging.error(f"JSON decode error on page {page}: {e}")
                        return None
                elif response:
                    print(f"API Error on page {page}: {response.status_code} - {response.text}")
                    logging.error(f"API Error on page {page}: {response.status_code} - {response.text}")
                    return None
                else:
                    print(f"Failed to fetch page {page} after all retries")
                    logging.error(f"Failed to fetch page {page} after all retries")
                    return None

            except Exception as e:
                print(f"Unexpected error fetching coursedates page {page}: {e}")
                logging.error(f"Unexpected error fetching coursedates page {page}: {e}")
                return None

        return all_coursedates
