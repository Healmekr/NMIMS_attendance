from database import get_db


def get_setting(key, default=None):
    conn = get_db()
    row = conn.execute(
        'SELECT setting_value FROM system_settings WHERE setting_key = ?',
        (key,),
    ).fetchone()
    conn.close()
    return row['setting_value'] if row else default


def get_settings(keys):
    conn = get_db()
    placeholders = ','.join(['?'] * len(keys))
    rows = conn.execute(
        f'SELECT setting_key, setting_value FROM system_settings WHERE setting_key IN ({placeholders})',
        keys,
    ).fetchall()
    conn.close()
    data = {row['setting_key']: row['setting_value'] for row in rows}
    return {key: data.get(key, '') for key in keys}


def get_all_settings():
    conn = get_db()
    rows = conn.execute(
        'SELECT setting_key, setting_value, updated_at FROM system_settings ORDER BY setting_key'
    ).fetchall()
    conn.close()
    return rows


def set_setting(key, value):
    conn = get_db()
    conn.execute(
        '''
        INSERT INTO system_settings(setting_key, setting_value, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(setting_key) DO UPDATE SET
            setting_value = excluded.setting_value,
            updated_at = CURRENT_TIMESTAMP
        ''',
        (key, value),
    )
    conn.commit()
    conn.close()


def update_settings(values):
    conn = get_db()
    for key, value in values.items():
        conn.execute(
            '''
            INSERT INTO system_settings(setting_key, setting_value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(setting_key) DO UPDATE SET
                setting_value = excluded.setting_value,
                updated_at = CURRENT_TIMESTAMP
            ''',
            (key, value),
        )
    conn.commit()
    conn.close()
