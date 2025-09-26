
import logging

logging.basicConfig(level=logging.INFO)

def _validate_email(email):
    """Basic email validation"""
    return email and '@' in email and '.' in email.split('@')[-1]

def _validate_instructor_data(instructor_data):
    """Validate instructor data dictionary"""
    required_fields = ['coursedate_db_id', 'instructor_email']
    return all(field in instructor_data and instructor_data[field] for field in required_fields)

def extract_instructors_from_course(coursedate_data, db_id, legacy_format=False):
    """
    Extract instructor emails from coursedate data with validation.

    Args:
        coursedate_data: Course data object or data with items
        db_id: Database ID for the course (must be positive integer)
        legacy_format: If True, expects data.items[0] format, else direct object

    Returns:
        List of validated instructor dictionaries

    Raises:
        ValueError: If db_id is invalid
    """
    if not isinstance(db_id, int) or db_id <= 0:
        raise ValueError(f"Invalid db_id: {db_id}. Must be a positive integer.")

    instructors = []

    # Handle legacy format with items wrapper
    if legacy_format:
        if not coursedate_data or not hasattr(coursedate_data, 'items'):
            return instructors
        coursedate = coursedate_data.items[0] if coursedate_data.items else None
    else:
        coursedate = coursedate_data

    if not coursedate:
        return instructors

    if hasattr(coursedate, 'instructors') and coursedate.instructors:
        for instructor in coursedate.instructors:
            if hasattr(instructor, 'email') and instructor.email:
                email = str(instructor.email).strip().lower()

                # Validate email format
                if not _validate_email(email):
                    print(f"Warning: Invalid email format: {email}")
                    logging.info(f"Warning: Invalid email format: {email}")
                    continue

                instructor_data = {
                    'coursedate_db_id': db_id,
                    'coursedate_id': getattr(coursedate, 'coursedate_id', None),
                    'instructor_email': email,
                    'instructor_name': getattr(instructor, 'name', getattr(instructor, 'title', 'Unknown')),
                    'instructor_id': getattr(instructor, 'instructor_id', getattr(instructor, 'id', None)),
                    'instructor_phone': getattr(instructor, 'phone', None),
                    'instructor_position': getattr(instructor, 'position', None)
                }

                # Validate complete instructor data
                if _validate_instructor_data(instructor_data):
                    instructors.append(instructor_data)
                else:
                    print(f"Warning: Invalid instructor data for {email}")
                    logging.info(f"Warning: Invalid instructor data for {email}")

    return instructors

def extract_instructors(coursedate_data, db_id):
    """Extract instructor emails from coursedate data (legacy format with items)"""
    return extract_instructors_from_course(coursedate_data, db_id, legacy_format=True)

def extract_instructors_from_single_course(coursedate, db_id):
    """Extract instructor emails from a single coursedate object"""
    return extract_instructors_from_course(coursedate, db_id, legacy_format=False)

def batch_process_instructors(instructors_list, db):
    """Process multiple instructors in batches to minimize database calls"""
    if not instructors_list:
        return
    
    # Get all unique emails
    emails = list(set(instructor['instructor_email'] for instructor in instructors_list))
    
    try:
        with db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Bulk lookup all instructors (case-insensitive email matching)
            placeholders = ','.join('?' * len(emails))
            cursor.execute(f"SELECT id, email FROM instructors WHERE LOWER(email) IN ({placeholders})", [email.lower() for email in emails])
            # Create case-insensitive mapping
            email_to_id = {row[1].lower(): row[0] for row in cursor.fetchall()}

            # Prepare batch inserts and check for existing relationships
            potential_relations = []
            found_count = 0
            not_found_count = 0
            not_found_instructors = []

            for instructor in instructors_list:
                email = instructor['instructor_email']
                email_lower = email.lower()
                if email_lower in email_to_id:
                    potential_relations.append((email_to_id[email_lower], instructor['coursedate_db_id']))
                    found_count += 1
                else:
                    not_found_count += 1
                    not_found_instructors.append(instructor['instructor_name'] + f" ({email})")
                    

                    
            print(f"   Instructors found in database: {found_count}")
            print(f"   Instructors not found in database: {not_found_count}")
            if not_found_instructors:
                print(f"   Instructors not found: {', '.join(not_found_instructors)}")
            logging.info(f"   Instructors found in database: {found_count}")
            logging.info(f"   Instructors not found in database: {not_found_count}")
            if not_found_instructors:
                logging.info(f"   Instructors not found: {', '.join(not_found_instructors)}")

            # Check for existing relationships to avoid duplicates
            relations_to_insert = []
            if potential_relations:
                # Build query to check existing relationships
                existing_check_values = []
                for instructor_id, coursedate_id in potential_relations:
                    existing_check_values.extend([instructor_id, coursedate_id])

                # Create placeholders for the IN clause (pairs of instructor_id, coursedate_id)
                pair_conditions = []
                for i in range(0, len(existing_check_values), 2):
                    pair_conditions.append("(instructor_id = ? AND coursedate_id = ?)")

                existing_query = f"SELECT instructor_id, coursedate_id FROM instructors_coursedates WHERE {' OR '.join(pair_conditions)}"
                cursor.execute(existing_query, existing_check_values)
                existing_relations = set((row[0], row[1]) for row in cursor.fetchall())

                # Filter out existing relationships
                skipped_duplicates = 0
                for relation in potential_relations:
                    if relation not in existing_relations:
                        relations_to_insert.append(relation)
                    else:
                        skipped_duplicates += 1

                if skipped_duplicates > 0:
                    print(f"   Skipped {skipped_duplicates} duplicate relationships")
                    logging.info(f"   Skipped {skipped_duplicates} duplicate relationships")

            # Batch insert only new relations
            if relations_to_insert:
                print(f"[DB INSERT RELATIONS] Starting insert of {len(relations_to_insert)} instructor-course relations")
                print(f"[DB INSERT RELATIONS] Sample relation data: {relations_to_insert[0] if relations_to_insert else 'None'}")
                print(f"[DB INSERT RELATIONS] Executing SQL: INSERT INTO instructors_coursedates (instructor_id, coursedate_id) VALUES (?, ?)")
                cursor.executemany(
                    "INSERT INTO instructors_coursedates (instructor_id, coursedate_id) VALUES (?, ?)",
                    relations_to_insert
                )
                print(f"[DB INSERT RELATIONS] Batch executemany completed successfully")
                print(f"   Added {len(relations_to_insert)} new instructor-course relations")
                logging.info(f"   Added {len(relations_to_insert)} new instructor-course relations")
            else:
                print(f"[DB INSERT RELATIONS] No new relations to add (all already exist)")
                print(f"   No new relations to add (all already exist)")
                logging.info(f"   No new relations to add (all already exist)")

            print(f"   Processed {len(instructors_list)} instructors, found {found_count} in database")
            logging.info(f"   Processed {len(instructors_list)} instructors, found {found_count} in database")

    except Exception as e:
        print(f"[DB BATCH PROCESSING ERROR] Failed during batch processing: {e}")
        print(f"[DB BATCH PROCESSING ERROR] Error type: {type(e).__name__}")
        print(f"   Error in batch processing: {e}")
        logging.error(f"   Error in batch processing: {e}")
