import sqlite3
from database import get_db
from werkzeug.security import check_password_hash, generate_password_hash

def get_teacher_by_username(username):
    """Get teacher by username"""
    conn = get_db()
    teacher = conn.execute(
        'SELECT * FROM teachers WHERE username = ?', (username,)
    ).fetchone()
    conn.close()
    return teacher

def verify_teacher_password(teacher, password):
    """Verify teacher password"""
    return check_password_hash(teacher['password'], password)

def create_teacher(username, password, full_name, email):
    """Create a new teacher"""
    conn = get_db()
    try:
        hashed_password = generate_password_hash(password)
        conn.execute('''
            INSERT INTO teachers (username, password, full_name, email, role)
            VALUES (?, ?, ?, ?, ?)
        ''', (username, hashed_password, full_name, email, 'teacher'))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_teacher_by_email(email):
    conn = get_db()
    teacher = conn.execute(
        'SELECT * FROM teachers WHERE lower(email) = lower(?)', (email,)
    ).fetchone()
    conn.close()
    return teacher

def get_teacher_by_id(teacher_id):
    conn = get_db()
    teacher = conn.execute(
        'SELECT * FROM teachers WHERE id = ?', (teacher_id,)
    ).fetchone()
    conn.close()
    return teacher

def update_teacher_password(teacher_id, password):
    conn = get_db()
    conn.execute(
        'UPDATE teachers SET password = ? WHERE id = ?',
        (generate_password_hash(password), teacher_id)
    )
    conn.commit()
    conn.close()


def get_all_teachers():
    conn = get_db()
    teachers = conn.execute(
        'SELECT * FROM teachers ORDER BY role DESC, full_name ASC'
    ).fetchall()
    conn.close()
    return teachers


def update_teacher_role(teacher_id, role):
    conn = get_db()
    conn.execute(
        'UPDATE teachers SET role = ? WHERE id = ?',
        (role, teacher_id),
    )
    conn.commit()
    conn.close()


def toggle_teacher_status(teacher_id):
    conn = get_db()
    conn.execute(
        '''
        UPDATE teachers
        SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END
        WHERE id = ?
        ''',
        (teacher_id,),
    )
    conn.commit()
    conn.close()
