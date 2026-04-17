import os
import shutil
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash

DB_NAME = 'attendance.db'


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_column(cursor, table_name, column_name, definition):
    columns = [row[1] for row in cursor.execute(f'PRAGMA table_info({table_name})').fetchall()]
    if column_name not in columns:
        cursor.execute(f'ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}')


def ensure_default_setting(cursor, key, value):
    cursor.execute(
        '''
        INSERT INTO system_settings(setting_key, setting_value)
        SELECT ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM system_settings WHERE setting_key = ?
        )
        ''',
        (key, value, key),
    )


def _initialize_schema():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    ensure_column(cursor, 'teachers', 'role', "TEXT NOT NULL DEFAULT 'teacher'")
    ensure_column(cursor, 'teachers', 'is_active', 'INTEGER NOT NULL DEFAULT 1')

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_number TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            class TEXT,
            section TEXT,
            email TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    ensure_column(cursor, 'students', 'guardian_email', 'TEXT')

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            teacher_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (teacher_id) REFERENCES teachers(id)
        )
        '''
    )
    ensure_column(cursor, 'attendance', 'session_id', 'INTEGER')
    ensure_column(cursor, 'attendance', 'status', "TEXT NOT NULL DEFAULT 'Present'")
    ensure_column(cursor, 'attendance', 'method', "TEXT NOT NULL DEFAULT 'Face Scan'")
    ensure_column(cursor, 'attendance', 'notes', 'TEXT')
    ensure_column(cursor, 'attendance', 'updated_at', 'TIMESTAMP')

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS academic_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_name TEXT NOT NULL,
            section TEXT,
            subject TEXT NOT NULL,
            period_name TEXT NOT NULL,
            semester TEXT,
            session_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT,
            status TEXT NOT NULL DEFAULT 'Scheduled',
            notes TEXT,
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES teachers(id)
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS attendance_audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attendance_id INTEGER NOT NULL,
            teacher_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            old_status TEXT,
            new_status TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (attendance_id) REFERENCES attendance(id),
            FOREIGN KEY (teacher_id) REFERENCES teachers(id)
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS system_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            setting_key TEXT UNIQUE NOT NULL,
            setting_value TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER,
            action TEXT NOT NULL,
            entity_type TEXT,
            entity_id INTEGER,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (teacher_id) REFERENCES teachers(id)
        )
        '''
    )

    cursor.execute('DROP INDEX IF EXISTS idx_attendance_student_date')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_attendance_student_date ON attendance(student_id, date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(date)')
    cursor.execute(
        '''
        CREATE UNIQUE INDEX IF NOT EXISTS idx_attendance_student_session
        ON attendance(student_id, session_id)
        WHERE session_id IS NOT NULL
        '''
    )
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_date ON academic_sessions(session_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_attendance ON attendance_audit_logs(attendance_id)')

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS face_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            face_encoding BLOB NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        '''
    )
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_face_data_student ON face_data(student_id)')

    cursor.execute('SELECT COUNT(*) FROM teachers WHERE username = ?', ('admin',))
    if cursor.fetchone()[0] == 0:
        default_password = generate_password_hash('admin123')
        cursor.execute(
            '''
            INSERT INTO teachers (username, password, full_name, email, role)
            VALUES (?, ?, ?, ?, ?)
            ''',
            ('admin', default_password, 'Admin Teacher', 'admin@school.com', 'admin'),
        )
    cursor.execute("UPDATE teachers SET role = 'admin' WHERE username = 'admin'")

    ensure_default_setting(cursor, 'camera_index', '0')
    ensure_default_setting(cursor, 'target_face_samples', '50')
    ensure_default_setting(cursor, 'attendance_threshold', '75')
    ensure_default_setting(cursor, 'mail_server', '')
    ensure_default_setting(cursor, 'mail_port', '587')
    ensure_default_setting(cursor, 'mail_username', '')
    ensure_default_setting(cursor, 'mail_password', '')
    ensure_default_setting(cursor, 'mail_use_tls', 'true')
    ensure_default_setting(cursor, 'mail_from_email', '')
    ensure_default_setting(cursor, 'mail_from_name', 'Smart Attendance')
    ensure_default_setting(cursor, 'app_base_url', 'http://127.0.0.1:5001')

    conn.commit()
    conn.close()
    print('Database initialized successfully!')


def init_db():
    global DB_NAME
    try:
        _initialize_schema()
    except sqlite3.OperationalError as exc:
        message = str(exc).lower()
        if 'disk i/o error' in message or 'malformed' in message:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_name = f'attendance_corrupt_{timestamp}.db'
            if os.path.exists(DB_NAME):
                try:
                    shutil.move(DB_NAME, backup_name)
                except PermissionError:
                    DB_NAME = f'attendance_recovered_{timestamp}.db'
            _initialize_schema()
        else:
            raise
