# Smart Attendance Platform

Teacher-focused face-recognition attendance with academic sessions, date-wise records, reports, alerts, and admin controls.

## Run

```bash
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5001`.

Default admin login:
- Username: `admin`
- Password: `admin123`

## Main Features

- Teacher login with forgot-password email reset flow.
- Student registration, editing, profile history, and face-sample readiness.
- Bulk student import from CSV.
- Academic attendance sessions with class, section, subject, period, and semester.
- Live face-recognition attendance capture.
- Manual attendance review with status updates and audit trail.
- Date-wise filtered attendance records and CSV export.
- Reports dashboard with class summaries and low-attendance tracking.
- Low-attendance email alerts.
- Admin settings for SMTP, camera index, thresholds, teachers, activity log, and database backup.

## Email Setup

Forgot-password and low-attendance emails use the SMTP settings in the admin Settings page.

Required values:
- SMTP server
- SMTP port
- SMTP username
- SMTP password
- From email
- From name

After saving settings, use the built-in test email action to confirm delivery.

## Suggested CSV Columns

Use a header row like:

```csv
roll_number,name,class,section,email,phone,guardian_email
```

## Core Files

- `app.py`: Flask app setup and blueprint registration.
- `auth_routes.py`: login, logout, forgot-password, and reset-password flows.
- `student_routes.py`: dashboard, student CRUD, import, and profile views.
- `attendance_routes.py`: live sessions, records, reporting, export, and alerts.
- `admin_routes.py`: settings, teacher management, activity log, and backup.
- `database.py`: SQLite schema creation and recovery-aware initialization.
- `templates/`: modern teacher-facing UI.
- `static/css/app.css`: design system and page styling.
