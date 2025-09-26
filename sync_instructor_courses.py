
from connection import DatabaseConnection
from frontcore_client import MinimalFrontcoreClient
from instructor_utils import extract_instructors_from_single_course, batch_process_instructors
import time
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)

def process_all_coursedates():
    print("Connecting to database...")
    logging.info("Connecting to database...")
    try:
        db = DatabaseConnection()
        db_coursedates = db.get_all_coursedate_ids()
        print(f"Found {len(db_coursedates)} coursedates in database")
        logging.info(f"Found {len(db_coursedates)} coursedates in database")
    except Exception as e:
        print(f"Database connection failed: {e}")
        logging.error(f"Database connection failed: {e}")
        return

    # Create mapping of frontcore_id to database info
    frontcore_to_db = {str(row[1]): {'db_id': row[0], 'title': row[2]} for row in db_coursedates}
    print(f"Created mapping for {len(frontcore_to_db)} frontcore IDs")
    logging.info(f"Created mapping for {len(frontcore_to_db)} frontcore IDs")

    print("Fetching all future coursedates from Frontcore...")
    logging.info("Fetching all future coursedates from Frontcore...")
    client = MinimalFrontcoreClient()

    start_time = time.time()

    # Fetch ALL future coursedates from Frontcore (much fewer API calls)
    all_future_courses = client.get_all_future_coursedates(end_date_at_min=datetime.now())

    if all_future_courses is None:
        print("Failed to fetch coursedates from Frontcore")
        logging.error("Failed to fetch coursedates from Frontcore")
        return

    fetch_time = time.time() - start_time
    print(f"Fetched {len(all_future_courses)} future coursedates in {fetch_time:.1f} seconds")
    logging.info(f"Fetched {len(all_future_courses)} future coursedates in {fetch_time:.1f} seconds")

    print("-" * 60)
    print("Processing matching coursedates...")
    logging.info("Processing matching coursedates...")

    all_instructors = []
    processed_count = 0
    not_in_db_count = 0
    courses_with_instructors = 0
    courses_without_instructors = 0

    for course in all_future_courses:
        course_id = str(getattr(course, 'coursedate_id', ''))

        if course_id in frontcore_to_db:
            # This course exists in our database
            db_info = frontcore_to_db[course_id]
            db_id = db_info['db_id']
            title = db_info['title']

            # Extract instructors from this course
            instructors = extract_instructors_from_single_course(course, db_id)

            if instructors:
                courses_with_instructors += 1
                all_instructors.extend(instructors)
            else:
                courses_without_instructors += 1

            processed_count += 1
        else:
            # Course from Frontcore is not in our database
            not_in_db_count += 1


    # Print processing summary
    print(f"   Courses with instructors: {courses_with_instructors}")
    print(f"   Courses without instructors: {courses_without_instructors}")
    logging.info(f"   Courses with instructors: {courses_with_instructors}")
    logging.info(f"   Courses without instructors: {courses_without_instructors}")

    print("-" * 60)
    print("Processing instructor database operations...")
    logging.info("Processing instructor database operations...")

    # Process all instructors in batches for better performance
    if all_instructors:
        batch_process_instructors(all_instructors, db)

    elapsed_total = time.time() - start_time
    print("\nSUMMARY:")
    print(f"   Total coursedates in DB: {len(db_coursedates)}")
    print(f"   Future coursedates from Frontcore: {len(all_future_courses)}")
    print(f"   Matching coursedates processed: {processed_count}")
    print(f"   Frontcore courses not in DB: {not_in_db_count}")
    print(f"   Total instructors found: {len(all_instructors)}")
    print(f"   Total processing time: {elapsed_total:.1f} seconds")
    print(f"   API fetch time: {fetch_time:.1f} seconds")
    logging.info("\nSUMMARY:")
    logging.info(f"   Total coursedates in DB: {len(db_coursedates)}")
    logging.info(f"   Future coursedates from Frontcore: {len(all_future_courses)}")
    logging.info(f"   Matching coursedates processed: {processed_count}")
    logging.info(f"   Frontcore courses not in DB: {not_in_db_count}")
    logging.info(f"   Total instructors found: {len(all_instructors)}")
    logging.info(f"   Total processing time: {elapsed_total:.1f} seconds")
    logging.info(f"   API fetch time: {fetch_time:.1f} seconds")

def main():
    print("PROCESSING ALL COURSEDATES")
    print("=" * 50)
    logging.info("PROCESSING ALL COURSEDATES")
    process_all_coursedates()

if __name__ == "__main__":
    main()