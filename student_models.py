import sqlite3
import pickle
from database import get_db

def create_student(roll_number, name, class_name, section, email, phone, guardian_email=''):
    """Create a new student"""
    conn = get_db()
    try:
        cursor = conn.execute('''
            INSERT INTO students (roll_number, name, class, section, email, phone)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (roll_number, name, class_name, section, email, phone))
        conn.execute(
            'UPDATE students SET guardian_email = ? WHERE id = ?',
            (guardian_email, cursor.lastrowid),
        )
        student_id = cursor.lastrowid
        conn.commit()
        return student_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def get_student_by_roll(roll_number):
    """Get student by roll number"""
    conn = get_db()
    student = conn.execute(
        'SELECT * FROM students WHERE roll_number = ?', (roll_number,)
    ).fetchone()
    conn.close()
    return student

def get_all_students():
    """Get all students"""
    conn = get_db()
    students = conn.execute(
        '''
        SELECT
            s.*,
            COUNT(fd.id) AS face_samples
        FROM students s
        LEFT JOIN face_data fd ON fd.student_id = s.id
        GROUP BY s.id
        ORDER BY s.roll_number
        '''
    ).fetchall()
    conn.close()
    return students

def get_student_by_id(student_id):
    conn = get_db()
    student = conn.execute(
        '''
        SELECT
            s.*,
            COUNT(fd.id) AS face_samples
        FROM students s
        LEFT JOIN face_data fd ON fd.student_id = s.id
        WHERE s.id = ?
        GROUP BY s.id
        ''',
        (student_id,)
    ).fetchone()
    conn.close()
    return student

def update_student(student_id, roll_number, name, class_name, section, email, phone, guardian_email=''):
    conn = get_db()
    try:
        conn.execute(
            '''
            UPDATE students
            SET roll_number = ?, name = ?, class = ?, section = ?, email = ?, phone = ?, guardian_email = ?
            WHERE id = ?
            ''',
            (roll_number, name, class_name, section, email, phone, guardian_email, student_id)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def delete_student(student_id):
    """Delete a student and related data"""
    conn = get_db()
    conn.execute('DELETE FROM face_data WHERE student_id = ?', (student_id,))
    conn.execute('DELETE FROM attendance WHERE student_id = ?', (student_id,))
    conn.execute('DELETE FROM students WHERE id = ?', (student_id,))
    conn.commit()
    conn.close()

def save_face_encoding(student_id, face_encoding):
    """Save face encoding for a student"""
    conn = get_db()
    conn.execute('''
        INSERT INTO face_data (student_id, face_encoding)
        VALUES (?, ?)
    ''', (student_id, pickle.dumps(face_encoding)))
    conn.commit()
    conn.close()

def clear_face_encodings(student_id):
    conn = get_db()
    conn.execute('DELETE FROM face_data WHERE student_id = ?', (student_id,))
    conn.commit()
    conn.close()

def get_face_encodings():
    """Get all face encodings with student info"""
    conn = get_db()
    rows = conn.execute('''
        SELECT s.id, s.roll_number, s.name, fd.face_encoding
        FROM students s
        JOIN face_data fd ON s.id = fd.student_id
    ''').fetchall()
    conn.close()
    
    encodings = []
    labels = []
    for row in rows:
        encodings.append(pickle.loads(row['face_encoding']))
        labels.append(row['roll_number'])
    return encodings, labels


def get_student_face_sample_count(student_id):
    conn = get_db()
    count = conn.execute(
        'SELECT COUNT(*) FROM face_data WHERE student_id = ?',
        (student_id,),
    ).fetchone()[0]
    conn.close()
    return count
