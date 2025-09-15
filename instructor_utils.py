def extract_instructors(coursedate_data, db_id):
    """Extract instructor emails from coursedate data"""
    instructors = []
    if not coursedate_data or not hasattr(coursedate_data, 'items'):
        return instructors
    coursedate = coursedate_data.items[0] if coursedate_data.items else None
    if not coursedate:
        return instructors
    if hasattr(coursedate, 'instructors') and coursedate.instructors:
        for instructor in coursedate.instructors:
            if hasattr(instructor, 'email') and instructor.email:
                instructors.append({
                    'coursedate_db_id': db_id,
                    'coursedate_id': getattr(coursedate, 'coursedate_id', None),
                    'instructor_email': instructor.email,
                    'instructor_name': getattr(instructor, 'name', getattr(instructor, 'title', 'Unknown')),
                    'instructor_id': getattr(instructor, 'instructor_id', None),
                    'instructor_phone': getattr(instructor, 'phone', None),
                    'instructor_position': getattr(instructor, 'position', None)
                })
    return instructors

def batch_process_instructors(instructors_list, db):
    """Process multiple instructors in batches to minimize database calls"""
    if not instructors_list:
        return
    
    # Get all unique emails
    emails = list(set(instructor['instructor_email'] for instructor in instructors_list))
    
    try:
        with db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Bulk lookup all instructors
            placeholders = ','.join('?' * len(emails))
            cursor.execute(f"SELECT instructor_id, email FROM instructors WHERE email IN ({placeholders})", emails)
            email_to_id = {row[1]: row[0] for row in cursor.fetchall()}
            
            # Prepare batch inserts
            relations_to_insert = []
            found_count = 0
            
            for instructor in instructors_list:
                email = instructor['instructor_email']
                if email in email_to_id:
                    relations_to_insert.append((email_to_id[email], instructor['coursedate_db_id']))
                    found_count += 1
                    print(f"   ✅ Found instructor: {email}")
                else:
                    print(f"   ⚠️  Instructor not found: {email}")
            
            # Batch insert relations
            if relations_to_insert:
                cursor.executemany(
                    "INSERT INTO instructor_coursedates (instructor_id, coursedate_id) VALUES (?, ?)",
                    relations_to_insert
                )
                print(f"   ✅ Added {len(relations_to_insert)} instructor-course relations")
            
            print(f"   📊 Processed {len(instructors_list)} instructors, found {found_count} in database")
            
    except Exception as e:
        print(f"   ❌ Error in batch processing: {e}")
