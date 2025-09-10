
from connection import DatabaseConnection
from frontcore_client import MinimalFrontcoreClient
from instructor_utils import extract_instructors, find_instructor_in_database

def process_all_coursedates():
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

    total_instructors = 0
    processed_count = 0
    error_count = 0
    print("-" * 60)
    for coursedate_row in coursedates:
        db_id, frontcore_id, title = coursedate_row
        try:
            print(f"📚 Processing: {title} (DB ID: {db_id}, Frontcore ID: {frontcore_id})")
            coursedate_data = client.get_coursedate(frontcore_id)
            if coursedate_data:
                instructors = extract_instructors(coursedate_data, db_id)
                if instructors:
                    print(f"   ✅ Found {len(instructors)} instructor(s):")
                    for instructor in instructors:
                        print(f"      📧 {instructor['instructor_email']} ({instructor['instructor_name']})")
                        find_instructor_in_database(instructor, db)
                    total_instructors += len(instructors)
                else:
                    print(f"   ⚠️  No instructors found")
                processed_count += 1
            else:
                print(f"   ❌ Failed to retrieve from Frontcore")
                error_count += 1
        except Exception as e:
            print(f"   ❌ Error: {e}")
            error_count += 1
        print("-" * 40)
    print("\n📊 SUMMARY:")
    print(f"   Total coursedates in DB: {len(coursedates)}")
    print(f"   Successfully processed: {processed_count}")
    print(f"   Errors: {error_count}")
    print(f"   Total instructors found: {total_instructors}")

def main():
    print("🚀 PROCESSING ALL COURSEDATES")
    print("=" * 50)
    process_all_coursedates()

if __name__ == "__main__":
    main()