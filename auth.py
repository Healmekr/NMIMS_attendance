from functools import wraps
from flask import session, redirect, url_for, flash
from teacher_models import get_teacher_by_username, verify_teacher_password

def login_required(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'teacher_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('Admin access is required for this page.', 'warning')
            return redirect(url_for('student.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def get_current_teacher():
    """Get current logged in teacher"""
    if 'teacher_id' not in session:
        return None
    
    from database import get_db
    conn = get_db()
    teacher = conn.execute(
        'SELECT * FROM teachers WHERE id = ?', (session['teacher_id'],)
    ).fetchone()
    conn.close()
    return teacher

def login_teacher(username, password):
    """Login a teacher"""
    teacher = get_teacher_by_username(username)
    if not teacher:
        return False
    
    if not verify_teacher_password(teacher, password):
        return False

    if teacher['is_active'] == 0:
        return False
    
    session['teacher_id'] = teacher['id']
    session['username'] = teacher['username']
    session['full_name'] = teacher['full_name']
    session['role'] = teacher['role']
    return True

def logout_teacher():
    """Logout current teacher"""
    session.clear()
