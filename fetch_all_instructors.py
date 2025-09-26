import os
import requests
import json
import logging
from typing import List, Dict, Any
from dotenv import load_dotenv
from connection import DatabaseConnection

load_dotenv()
logging.basicConfig(level=logging.INFO)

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
                logging.info(f"Fetching page {page} with limit {limit}...")
            
            endpoint = f"{self.base_url}/instructors"
            params = {
                'limit': limit,
                'page': page
            }
            
            try:
                response = requests.get(endpoint, headers=self.headers, params=params)
                
                if not response.ok:
                    print(f"Error fetching instructors: {response.status_code} - {response.text}")
                    logging.error(f"Error fetching instructors: {response.status_code} - {response.text}")
                    break
                
                data = response.json()
                
                # Handle both list and dict response formats
                if isinstance(data, list):
                    instructors = data
                else:
                    instructors = data.get('items', [])
                
                if self.verbose:
                    print(f"Retrieved {len(instructors)} instructors from page {page}")
                    logging.info(f"Retrieved {len(instructors)} instructors from page {page}")
                
                if not instructors:
                    break
                
                all_instructors.extend(instructors)
                
                # If we got less than the limit, we've reached the end
                if len(instructors) < limit:
                    break
                
                page += 1
                
            except Exception as e:
                print(f"Error fetching instructors from page {page}: {e}")
                logging.error(f"Error fetching instructors from page {page}: {e}")
                break
        
        if self.verbose:
            print(f"Total instructors fetched: {len(all_instructors)}")
            logging.info(f"Total instructors fetched: {len(all_instructors)}")
        
        return all_instructors
    
    def update_instructors_in_database(self, instructors: List[Dict[str, Any]]) -> None:
        """Update the instructors table with fetched data using batch operations"""
        if not instructors:
            print("No instructors to update")
            logging.info("No instructors to update")
            return
        
        # First, get all existing instructors from database
        existing_instructors = self._get_existing_instructors()
        
        # Separate instructors into updates and inserts
        to_update = []
        to_insert = []
        skipped_count = 0
        truncated_phone_count = 0

        for instructor in instructors:
            try:
                frontcore_id = instructor.get('id')
                full_name = instructor.get('name') or instructor.get('title', 'Unknown')

                # Handle email with null safety
                email = instructor.get('email', '')
                if email:
                    email = email.strip()

                # Handle phone number with null safety and length limit
                phone_number = instructor.get('phone')
                if phone_number:
                    phone_number = str(phone_number).strip()
                    # Truncate phone number to database limit (assuming 20-50 chars max)
                    if len(phone_number) > 20:
                        phone_number = phone_number[:20]
                        truncated_phone_count += 1
                else:
                    phone_number = None

                if not email or not frontcore_id:
                    skipped_count += 1
                    continue

                instructor_data = (frontcore_id, full_name, email, phone_number)
                
                # Check if exists by frontcore_id or email (case-insensitive for email)
                exists = any(
                    existing[0] == frontcore_id or existing[2].lower() == email.lower()
                    for existing in existing_instructors
                )
                
                if exists:
                    to_update.append(instructor_data)
                else:
                    to_insert.append(instructor_data)

            except Exception as e:
                skipped_count += 1
                print(f"Error processing instructor {instructor.get('name', 'Unknown')}: {e}")
                logging.error(f"Error processing instructor {instructor.get('name', 'Unknown')}: {e}")

        # Print processing summary
        print(f"Processing summary:")
        print(f"   Instructors to insert: {len(to_insert)}")
        print(f"   Instructors to update: {len(to_update)}")
        print(f"   Instructors skipped (missing data): {skipped_count}")
        if truncated_phone_count > 0:
            print(f"   Phone numbers truncated: {truncated_phone_count}")
        logging.info(f"Processing summary: {len(to_insert)} to insert, {len(to_update)} to update, {skipped_count} skipped")
        if truncated_phone_count > 0:
            logging.info(f"Phone numbers truncated: {truncated_phone_count}")

        # Perform batch operations
        inserted_count = self._batch_insert_instructors(to_insert)
        updated_count = self._batch_update_instructors(to_update)

        print(f"Database update complete: {inserted_count} inserted, {updated_count} updated")
        logging.info(f"Database update complete: {inserted_count} inserted, {updated_count} updated")
    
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
                    logging.info(f"Found {len(results)} existing instructors in database")
                if results is not None:
                    return results
                else:
                    return []
        except Exception as e:
            print(f"Error fetching existing instructors: {e}")
            logging.error(f"Error fetching existing instructors: {e}")
            return []
    
    def _batch_insert_instructors(self, instructors: List[tuple]) -> int:
        """Batch insert new instructors"""
        if not instructors:
            print("[DB INSERT] No instructors to insert - returning 0")
            return 0

        print(f"[DB INSERT] Starting batch insert of {len(instructors)} instructors")
        print(f"[DB INSERT] Sample instructor data: {instructors[0] if instructors else 'None'}")

        sql = """
            INSERT INTO instructors (frontcore_id, full_name, email, phone_number)
            VALUES (?, ?, ?, ?)
        """
        try:
            print(f"[DB INSERT] Executing SQL: {sql.strip()}")
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                print(f"[DB INSERT] Database connection established, executing batch insert...")
                cursor.executemany(sql, instructors)
                print(f"[DB INSERT] Batch executemany completed, committing transaction...")
                conn.commit()
                print(f"[DB INSERT] Transaction committed successfully - {len(instructors)} instructors inserted")
                if self.verbose:
                    print(f"Batch inserted {len(instructors)} new instructors")
                    logging.info(f"Batch inserted {len(instructors)} new instructors")
                return len(instructors)
        except Exception as e:
            print(f"[DB INSERT ERROR] Failed to insert instructors: {e}")
            print(f"[DB INSERT ERROR] Error type: {type(e).__name__}")
            logging.error(f"Error batch inserting instructors: {e}")
            return 0
    
    def _batch_update_instructors(self, instructors: List[tuple]) -> int:
        """Batch update existing instructors"""
        if not instructors:
            print("[DB UPDATE] No instructors to update - returning 0")
            return 0

        print(f"[DB UPDATE] Starting batch update of {len(instructors)} instructors")
        print(f"[DB UPDATE] Sample instructor data: {instructors[0] if instructors else 'None'}")

        sql = """
            UPDATE instructors
            SET full_name = ?, phone_number = ?, updated_at = GETDATE(),
                frontcore_id = CASE
                    WHEN frontcore_id IS NULL THEN ?
                    ELSE frontcore_id
                END
            WHERE frontcore_id = ? OR LOWER(email) = LOWER(?)
        """
        try:
            print(f"[DB UPDATE] Executing SQL: {sql.strip()}")
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                # Transform data for update query: (full_name, phone_number, frontcore_id, frontcore_id, email)
                update_data = [(inst[1], inst[3], inst[0], inst[0], inst[2]) for inst in instructors]
                print(f"[DB UPDATE] Database connection established, executing batch update...")
                print(f"[DB UPDATE] Sample update data: {update_data[0] if update_data else 'None'}")
                cursor.executemany(sql, update_data)
                print(f"[DB UPDATE] Batch executemany completed, committing transaction...")
                conn.commit()
                print(f"[DB UPDATE] Transaction committed successfully - {len(instructors)} instructors updated")
                if self.verbose:
                    print(f"Batch updated {len(instructors)} existing instructors")
                    logging.info(f"Batch updated {len(instructors)} existing instructors")
                return len(instructors)
        except Exception as e:
            print(f"[DB UPDATE ERROR] Failed to update instructors: {e}")
            print(f"[DB UPDATE ERROR] Error type: {type(e).__name__}")
            logging.error(f"Error batch updating instructors: {e}")
            return 0

def main():
    """Main function to fetch and update all instructors"""
    fetcher = InstructorFetcher(verbose=True)
    
    print("Starting instructor fetch and update process...")
    logging.info("Starting instructor fetch and update process...")
    
    # Fetch all instructors from API
    instructors = fetcher.fetch_all_instructors()
    
    if instructors:
        print(f"Fetched {len(instructors)} instructors from Frontcore API")
        logging.info(f"Fetched {len(instructors)} instructors from Frontcore API")
        
        # Update database
        fetcher.update_instructors_in_database(instructors)
    else:
        print("No instructors fetched from API")
        logging.info("No instructors fetched from API")

if __name__ == "__main__":
    main()