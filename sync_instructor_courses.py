
from connection import DatabaseConnection
from frontcore_client import MinimalFrontcoreClient
from instructor_utils import extract_instructors, batch_process_instructors
import concurrent.futures
import time

def fetch_coursedate_data(coursedate_row, client):
    """Fetch data for a single coursedate - designed for concurrent execution"""
    db_id, frontcore_id, title = coursedate_row
    try:
        # Small delay to avoid overwhelming the API
        time.sleep(0.1)
        coursedate_data = client.get_coursedate(frontcore_id)
        
        if coursedate_data:
            instructors = extract_instructors(coursedate_data, db_id)
            return {
                'success': True,
                'coursedate': (db_id, frontcore_id, title),
                'instructors': instructors
            }
        else:
            return {
                'success': False,
                'coursedate': (db_id, frontcore_id, title),
                'error': 'Failed to retrieve from Frontcore'
            }
                
    except Exception as e:
        return {
            'success': False,
            'coursedate': (db_id, frontcore_id, title),
            'error': str(e)
        }

def process_all_coursedates(max_workers=5):
    print("🔗 Connecting to database...")
    try:
        db = DatabaseConnection()
        coursedates = db.get_all_coursedate_ids()
        print(f"✅ Found {len(coursedates)} coursedates in database")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return

    print("🔗 Connecting to Frontcore...")
    client = MinimalFrontcoreClient()

    all_instructors = []
    processed_count = 0
    error_count = 0
    
    print("-" * 60)
    print(f"📥 Fetching coursedate data from Frontcore (using {max_workers} concurrent workers)...")
    
    start_time = time.time()
    
    # Process coursedates concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_coursedate = {
            executor.submit(fetch_coursedate_data, coursedate_row, client): coursedate_row 
            for coursedate_row in coursedates
        }
        
        # Process completed tasks
        for future in concurrent.futures.as_completed(future_to_coursedate):
            result = future.result()
            
            if result['success']:
                db_id, frontcore_id, title = result['coursedate']
                instructors = result['instructors']
                
                print(f"📚 ✅ {title} (DB ID: {db_id}, Frontcore ID: {frontcore_id})")
                
                if instructors:
                    print(f"   ✅ Found {len(instructors)} instructor(s):")
                    for instructor in instructors:
                        print(f"      📧 {instructor['instructor_email']} ({instructor['instructor_name']})")
                    all_instructors.extend(instructors)
                else:
                    print(f"   ⚠️  No instructors found")
                processed_count += 1
            else:
                db_id, frontcore_id, title = result['coursedate']
                print(f"📚 ❌ {title} (DB ID: {db_id}): {result['error']}")
                error_count += 1
            
            # Progress indicator
            total_processed = processed_count + error_count
            if total_processed % 10 == 0 or total_processed == len(coursedates):
                elapsed = time.time() - start_time
                print(f"   📊 Progress: {total_processed}/{len(coursedates)} ({elapsed:.1f}s elapsed)")
    
    print("-" * 60)
    print("💾 Processing instructor database operations...")
    
    # Process all instructors in batches for better performance
    if all_instructors:
        batch_process_instructors(all_instructors, db)
    
    elapsed_total = time.time() - start_time
    print("\n📊 SUMMARY:")
    print(f"   Total coursedates in DB: {len(coursedates)}")
    print(f"   Successfully processed: {processed_count}")
    print(f"   Errors: {error_count}")
    print(f"   Total instructors found: {len(all_instructors)}")
    print(f"   Total processing time: {elapsed_total:.1f} seconds")

def main():
    print("🚀 PROCESSING ALL COURSEDATES")
    print("=" * 50)
    process_all_coursedates()

if __name__ == "__main__":
    main()