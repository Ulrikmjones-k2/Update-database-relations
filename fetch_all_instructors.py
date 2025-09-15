import os
import requests
import json
from typing import List, Dict, Any
from dotenv import load_dotenv
from connection import DatabaseConnection

load_dotenv()

class InstructorFetcher:
    def __init__(self, base_url=None, api_key=None, verbose=False):
        self.base_url = base_url or os.getenv("FRONTCORE_BASE_URL", "https://api.frontcore.com/v2").rstrip('/')
        self.headers = {
            'X-API-Key': api_key or os.getenv("FRONTCORE_API_KEY"),
            'Accept': 'application/json'
        }
        self.verbose = verbose
        self.db = DatabaseConnection(verbose=verbose)
    
    def fetch_all_instructors(self) -> List[Dict[str, Any]]:
        """Fetch all instructors from Frontcore API with pagination"""
        all_instructors = []
        page = 1
        limit = 250  # Maximum allowed by API
        
        while True:
            if self.verbose:
                print(f"Fetching page {page} with limit {limit}...")
            
            endpoint = f"{self.base_url}/instructors"
            params = {
                'limit': limit,
                'page': page
            }
            
            try:
                response = requests.get(endpoint, headers=self.headers, params=params)
                
                if not response.ok:
                    print(f"Error fetching instructors: {response.status_code} - {response.text}")
                    break
                
                data = response.json()
                
                # Handle both list and dict response formats
                if isinstance(data, list):
                    instructors = data
                else:
                    instructors = data.get('items', [])
                
                if self.verbose:
                    print(f"Retrieved {len(instructors)} instructors from page {page}")
                
                if not instructors:
                    break
                
                all_instructors.extend(instructors)
                
                # If we got less than the limit, we've reached the end
                if len(instructors) < limit:
                    break
                
                page += 1
                
            except Exception as e:
                print(f"Error fetching instructors from page {page}: {e}")
                break
        
        if self.verbose:
            print(f"Total instructors fetched: {len(all_instructors)}")
        
        return all_instructors
    
    def update_instructors_in_database(self, instructors: List[Dict[str, Any]]) -> None:
        """Update the instructors table with fetched data using batch operations"""
        if not instructors:
            print("No instructors to update")
            return
        
        # First, get all existing instructors from database
        existing_instructors = self._get_existing_instructors()
        
        # Separate instructors into updates and inserts
        to_update = []
        to_insert = []
        
        for instructor in instructors:
            try:
                frontcore_id = instructor.get('id')
                full_name = instructor.get('name') or instructor.get('title', 'Unknown')
                email = instructor.get('email', '').strip()
                phone_number = instructor.get('phone')
                phone_number = phone_number.strip() if phone_number else None
                
                if not email or not frontcore_id:
                    if self.verbose:
                        print(f"Skipping instructor with missing email or ID: {full_name}")
                    continue
                
                instructor_data = (frontcore_id, full_name, email, phone_number)
                
                # Check if exists by frontcore_id or email
                exists = any(
                    existing[0] == frontcore_id or existing[2] == email 
                    for existing in existing_instructors
                )
                
                if exists:
                    to_update.append(instructor_data)
                else:
                    to_insert.append(instructor_data)
                        
            except Exception as e:
                print(f"Error processing instructor {instructor.get('name', 'Unknown')}: {e}")
        
        # Perform batch operations
        inserted_count = self._batch_insert_instructors(to_insert)
        updated_count = self._batch_update_instructors(to_update)
        
        print(f"Database update complete: {inserted_count} inserted, {updated_count} updated")
    
    def _get_existing_instructors(self) -> List[tuple]:
        """Get all existing instructors from database"""
        sql = "SELECT frontcore_id, full_name, email, phone_number FROM instructors"
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(sql)
                results = cursor.fetchall()
                if self.verbose:
                    print(f"Found {len(results)} existing instructors in database")
                if results is not None:
                    return results
                else:
                    return []
        except Exception as e:
            print(f"Error fetching existing instructors: {e}")
            return []
    
    def _batch_insert_instructors(self, instructors: List[tuple]) -> int:
        """Batch insert new instructors"""
        if not instructors:
            return 0
        
        sql = """
            INSERT INTO instructors (frontcore_id, full_name, email, phone_number)
            VALUES (?, ?, ?, ?)
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.executemany(sql, instructors)
                conn.commit()
                if self.verbose:
                    print(f"Batch inserted {len(instructors)} new instructors")
                return len(instructors)
        except Exception as e:
            print(f"Error batch inserting instructors: {e}")
            return 0
    
    def _batch_update_instructors(self, instructors: List[tuple]) -> int:
        """Batch update existing instructors"""
        if not instructors:
            return 0
        
        sql = """
            UPDATE instructors 
            SET full_name = ?, phone_number = ?, updated_at = GETDATE(),
                frontcore_id = CASE 
                    WHEN frontcore_id IS NULL THEN ? 
                    ELSE frontcore_id 
                END
            WHERE frontcore_id = ? OR email = ?
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                # Transform data for update query: (full_name, phone_number, frontcore_id, frontcore_id, email)
                update_data = [(inst[1], inst[3], inst[0], inst[0], inst[2]) for inst in instructors]
                cursor.executemany(sql, update_data)
                conn.commit()
                if self.verbose:
                    print(f"Batch updated {len(instructors)} existing instructors")
                return len(instructors)
        except Exception as e:
            print(f"Error batch updating instructors: {e}")
            return 0

def main():
    """Main function to fetch and update all instructors"""
    fetcher = InstructorFetcher(verbose=True)
    
    print("Starting instructor fetch and update process...")
    
    # Fetch all instructors from API
    instructors = fetcher.fetch_all_instructors()
    
    if instructors:
        print(f"Fetched {len(instructors)} instructors from Frontcore API")
        
        # Update database
        fetcher.update_instructors_in_database(instructors)
    else:
        print("No instructors fetched from API")

if __name__ == "__main__":
    main()