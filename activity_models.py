from database import get_db


def log_activity(teacher_id, action, entity_type='', entity_id=None, details=''):
    conn = get_db()
    conn.execute(
        '''
        INSERT INTO activity_logs(teacher_id, action, entity_type, entity_id, details)
        VALUES (?, ?, ?, ?, ?)
        ''',
        (teacher_id, action, entity_type, entity_id, details),
    )
    conn.commit()
    conn.close()


def get_recent_activity(limit=25):
    conn = get_db()
    rows = conn.execute(
        '''
        SELECT
            al.*,
            t.full_name AS teacher_name
        FROM activity_logs al
        LEFT JOIN teachers t ON t.id = al.teacher_id
        ORDER BY al.created_at DESC
        LIMIT ?
        ''',
        (limit,),
    ).fetchall()
    conn.close()
    return rows
