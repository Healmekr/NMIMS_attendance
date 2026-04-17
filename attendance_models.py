import csv
import io
from datetime import datetime

from database import get_db
from settings_models import get_setting


ATTENDANCE_STATUSES = ['Present', 'Late', 'Absent', 'Excused']


def create_academic_session(class_name, section, subject, period_name, semester, session_date, start_time, created_by, notes=''):
    conn = get_db()
    cursor = conn.execute(
        '''
        INSERT INTO academic_sessions(
            class_name, section, subject, period_name, semester,
            session_date, start_time, notes, created_by, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''',
        (class_name, section, subject, period_name, semester, session_date, start_time, notes, created_by, 'Live'),
    )
    conn.commit()
    session_id = cursor.lastrowid
    conn.close()
    return session_id


def close_academic_session(session_id):
    conn = get_db()
    conn.execute(
        '''
        UPDATE academic_sessions
        SET status = 'Completed',
            end_time = ?
        WHERE id = ?
        ''',
        (datetime.now().strftime('%H:%M:%S'), session_id),
    )
    conn.commit()
    conn.close()


def get_session_by_id(session_id):
    conn = get_db()
    row = conn.execute(
        '''
        SELECT
            ac.*,
            t.full_name AS created_by_name
        FROM academic_sessions ac
        LEFT JOIN teachers t ON t.id = ac.created_by
        WHERE ac.id = ?
        ''',
        (session_id,),
    ).fetchone()
    conn.close()
    return row


def get_recent_sessions(limit=12):
    conn = get_db()
    rows = conn.execute(
        '''
        SELECT
            ac.*,
            t.full_name AS created_by_name,
            COUNT(a.id) AS attendance_count
        FROM academic_sessions ac
        LEFT JOIN teachers t ON t.id = ac.created_by
        LEFT JOIN attendance a ON a.session_id = ac.id
        GROUP BY ac.id
        ORDER BY ac.session_date DESC, ac.start_time DESC
        LIMIT ?
        ''',
        (limit,),
    ).fetchall()
    conn.close()
    return rows


def _create_audit_log(conn, attendance_id, teacher_id, action, old_status, new_status, notes=''):
    conn.execute(
        '''
        INSERT INTO attendance_audit_logs(attendance_id, teacher_id, action, old_status, new_status, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        ''',
        (attendance_id, teacher_id, action, old_status, new_status, notes),
    )


def mark_attendance(student_id, teacher_id, session_id=None, status='Present', method='Face Scan', notes=''):
    conn = get_db()
    now = datetime.now()
    date = now.strftime('%Y-%m-%d')
    time = now.strftime('%H:%M:%S')

    if session_id:
        existing = conn.execute(
            '''
            SELECT id FROM attendance
            WHERE student_id = ? AND session_id = ?
            ''',
            (student_id, session_id),
        ).fetchone()
    else:
        existing = conn.execute(
            '''
            SELECT id FROM attendance
            WHERE student_id = ? AND date = ? AND session_id IS NULL
            ''',
            (student_id, date),
        ).fetchone()

    if existing:
        conn.close()
        return False

    cursor = conn.execute(
        '''
        INSERT INTO attendance(student_id, teacher_id, session_id, date, time, status, method, notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''',
        (student_id, teacher_id, session_id, date, time, status, method, notes),
    )
    attendance_id = cursor.lastrowid
    _create_audit_log(conn, attendance_id, teacher_id, 'created', '', status, notes)
    conn.commit()
    conn.close()
    return attendance_id


def get_attendance_records(filters=None):
    filters = filters or {}
    conn = get_db()
    query = '''
        SELECT
            a.id,
            s.id AS student_id,
            s.name,
            s.roll_number,
            s.class,
            s.section,
            s.guardian_email,
            a.date,
            a.time,
            a.status,
            a.method,
            a.notes,
            a.updated_at,
            t.full_name AS teacher_name,
            ac.subject,
            ac.period_name,
            ac.semester,
            ac.id AS session_id
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        JOIN teachers t ON a.teacher_id = t.id
        LEFT JOIN academic_sessions ac ON ac.id = a.session_id
        WHERE 1 = 1
    '''
    params = []

    if filters.get('date'):
        query += ' AND a.date = ?'
        params.append(filters['date'])
    if filters.get('class'):
        query += ' AND s.class = ?'
        params.append(filters['class'])
    if filters.get('section'):
        query += ' AND s.section = ?'
        params.append(filters['section'])
    if filters.get('status'):
        query += ' AND a.status = ?'
        params.append(filters['status'])
    if filters.get('subject'):
        query += ' AND ac.subject = ?'
        params.append(filters['subject'])
    if filters.get('period'):
        query += ' AND ac.period_name = ?'
        params.append(filters['period'])
    if filters.get('session_id'):
        query += ' AND a.session_id = ?'
        params.append(filters['session_id'])
    if filters.get('search'):
        query += ' AND (LOWER(s.name) LIKE ? OR LOWER(s.roll_number) LIKE ?)'
        pattern = f"%{filters['search'].lower()}%"
        params.extend([pattern, pattern])

    query += ' ORDER BY a.date DESC, a.time DESC, s.roll_number ASC'
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return rows


def get_attendance_filter_options():
    conn = get_db()
    out = {
        'dates': [row['date'] for row in conn.execute('SELECT DISTINCT date FROM attendance ORDER BY date DESC').fetchall()],
        'classes': [row['class'] for row in conn.execute("SELECT DISTINCT class FROM students WHERE class IS NOT NULL AND class != '' ORDER BY class").fetchall()],
        'sections': [row['section'] for row in conn.execute("SELECT DISTINCT section FROM students WHERE section IS NOT NULL AND section != '' ORDER BY section").fetchall()],
        'statuses': ATTENDANCE_STATUSES,
        'subjects': [row['subject'] for row in conn.execute("SELECT DISTINCT subject FROM academic_sessions WHERE subject IS NOT NULL AND subject != '' ORDER BY subject").fetchall()],
        'periods': [row['period_name'] for row in conn.execute("SELECT DISTINCT period_name FROM academic_sessions WHERE period_name IS NOT NULL AND period_name != '' ORDER BY period_name").fetchall()],
    }
    conn.close()
    return out


def get_attendance_by_id(attendance_id):
    conn = get_db()
    row = conn.execute(
        '''
        SELECT
            a.*,
            s.name,
            s.roll_number,
            s.class,
            s.section,
            t.full_name AS teacher_name,
            ac.subject,
            ac.period_name,
            ac.semester
        FROM attendance a
        JOIN students s ON s.id = a.student_id
        JOIN teachers t ON t.id = a.teacher_id
        LEFT JOIN academic_sessions ac ON ac.id = a.session_id
        WHERE a.id = ?
        ''',
        (attendance_id,),
    ).fetchone()
    conn.close()
    return row


def update_attendance_record(attendance_id, teacher_id, status, notes, method):
    conn = get_db()
    existing = conn.execute(
        'SELECT status FROM attendance WHERE id = ?',
        (attendance_id,),
    ).fetchone()
    conn.execute(
        '''
        UPDATE attendance
        SET status = ?, notes = ?, method = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        ''',
        (status, notes, method, attendance_id),
    )
    _create_audit_log(conn, attendance_id, teacher_id, 'updated', existing['status'], status, notes)
    conn.commit()
    conn.close()


def get_attendance_audit_history(attendance_id):
    conn = get_db()
    rows = conn.execute(
        '''
        SELECT
            aal.*,
            t.full_name AS teacher_name
        FROM attendance_audit_logs aal
        JOIN teachers t ON t.id = aal.teacher_id
        WHERE attendance_id = ?
        ORDER BY aal.created_at DESC
        ''',
        (attendance_id,),
    ).fetchall()
    conn.close()
    return rows


def get_stats():
    conn = get_db()
    total_students = conn.execute('SELECT COUNT(*) FROM students').fetchone()[0]
    total_teachers = conn.execute('SELECT COUNT(*) FROM teachers WHERE is_active = 1').fetchone()[0]
    today = datetime.now().strftime('%Y-%m-%d')
    today_attendance = conn.execute(
        "SELECT COUNT(*) FROM attendance WHERE date = ? AND status IN ('Present', 'Late')",
        (today,),
    ).fetchone()[0]
    active_sessions = conn.execute(
        "SELECT COUNT(*) FROM academic_sessions WHERE session_date = ? AND status = 'Live'",
        (today,),
    ).fetchone()[0]
    recent = conn.execute(
        '''
        SELECT s.name, s.roll_number, a.date, a.time, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        ORDER BY a.created_at DESC LIMIT 6
        '''
    ).fetchall()
    low_attendance = conn.execute(
        '''
        SELECT
            s.id,
            s.name,
            s.roll_number,
            ROUND(
                100.0 * SUM(CASE WHEN a.status IN ('Present', 'Late') THEN 1 ELSE 0 END) / COUNT(a.id),
                1
            ) AS attendance_percent
        FROM students s
        JOIN attendance a ON a.student_id = s.id
        GROUP BY s.id
        HAVING attendance_percent < ?
        ORDER BY attendance_percent ASC
        LIMIT 5
        ''',
        (float(get_setting('attendance_threshold', '75') or 75),),
    ).fetchall()
    conn.close()
    return total_students, today_attendance, total_teachers, recent, active_sessions, low_attendance


def summarize_attendance(records):
    summary = {
        'total_records': len(records),
        'unique_students': len({row['roll_number'] for row in records}),
        'dates': len({row['date'] for row in records}),
        'present': len([row for row in records if row['status'] == 'Present']),
        'late': len([row for row in records if row['status'] == 'Late']),
        'absent': len([row for row in records if row['status'] == 'Absent']),
    }
    return summary


def get_student_attendance_history(student_id):
    conn = get_db()
    records = conn.execute(
        '''
        SELECT
            a.*,
            ac.subject,
            ac.period_name,
            ac.semester,
            t.full_name AS teacher_name
        FROM attendance a
        LEFT JOIN academic_sessions ac ON ac.id = a.session_id
        JOIN teachers t ON t.id = a.teacher_id
        WHERE a.student_id = ?
        ORDER BY a.date DESC, a.time DESC
        ''',
        (student_id,),
    ).fetchall()
    stats = conn.execute(
        '''
        SELECT
            COUNT(*) AS total_records,
            SUM(CASE WHEN status IN ('Present', 'Late') THEN 1 ELSE 0 END) AS attended_records,
            SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END) AS absent_records
        FROM attendance
        WHERE student_id = ?
        ''',
        (student_id,),
    ).fetchone()
    conn.close()
    return records, stats


def get_report_data():
    conn = get_db()
    daily = conn.execute(
        '''
        SELECT
            date,
            COUNT(*) AS total_records,
            SUM(CASE WHEN status IN ('Present', 'Late') THEN 1 ELSE 0 END) AS attended
        FROM attendance
        GROUP BY date
        ORDER BY date DESC
        LIMIT 14
        '''
    ).fetchall()
    class_summary = conn.execute(
        '''
        SELECT
            s.class,
            COUNT(*) AS total_records,
            ROUND(100.0 * SUM(CASE WHEN a.status IN ('Present', 'Late') THEN 1 ELSE 0 END) / COUNT(*), 1) AS attendance_percent
        FROM attendance a
        JOIN students s ON s.id = a.student_id
        WHERE s.class IS NOT NULL AND s.class != ''
        GROUP BY s.class
        ORDER BY attendance_percent DESC
        '''
    ).fetchall()
    low_attendance = conn.execute(
        '''
        SELECT
            s.id,
            s.name,
            s.roll_number,
            s.email,
            s.guardian_email,
            ROUND(100.0 * SUM(CASE WHEN a.status IN ('Present', 'Late') THEN 1 ELSE 0 END) / COUNT(*), 1) AS attendance_percent
        FROM students s
        JOIN attendance a ON a.student_id = s.id
        GROUP BY s.id
        HAVING attendance_percent < ?
        ORDER BY attendance_percent ASC
        ''',
        (float(get_setting('attendance_threshold', '75') or 75),),
    ).fetchall()
    conn.close()
    return daily, class_summary, low_attendance


def export_attendance_csv(filters=None):
    records = get_attendance_records(filters)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['Date', 'Student', 'Roll Number', 'Class', 'Section', 'Subject', 'Period', 'Status', 'Method', 'Teacher', 'Notes'])
    for row in records:
        writer.writerow([
            row['date'],
            row['name'],
            row['roll_number'],
            row['class'],
            row['section'],
            row['subject'] or '',
            row['period_name'] or '',
            row['status'],
            row['method'],
            row['teacher_name'],
            row['notes'] or '',
        ])
    return buffer.getvalue()
