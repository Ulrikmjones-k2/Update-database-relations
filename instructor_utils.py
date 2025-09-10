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
                    'instructor_id': getattr(instructor, 'id', None),
                    'instructor_phone': getattr(instructor, 'phone', None),
                    'instructor_position': getattr(instructor, 'position', None)
                })
    return instructors

def find_instructor_in_database(instructor, db):
    """Find instructor in database and add relation"""
    email = instructor['instructor_email']
    sql = """
        SELECT id FROM instructors
        WHERE email = ?
    """
    try:
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, (email,))
            result = cursor.fetchone()
            if result:
                print(f"   ✅ Found instructor in database: {result[0]}")
                print(f"      Adding instructor and course relation into instructor_coursedates...")
                sql = """
                    INSERT INTO instructor_coursedates (instructor_id, coursedate_id)
                    VALUES (?, ?)
                """
                with db.get_connection() as conn2:
                    cursor2 = conn2.cursor()
                    cursor2.execute(sql, (result[0], instructor['coursedate_db_id']))
                    print(f"      ✅ Instructor and course relation added")
            else:
                print(f"   ⚠️  Instructor not found in database")
    except Exception as e:
        print(f"   ❌ Error finding instructor in database: {e}")
