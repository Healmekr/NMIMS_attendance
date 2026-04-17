from datetime import datetime
from flask import Blueprint, render_template, jsonify, Response, session, request, redirect, url_for, flash, make_response, current_app
from auth import login_required, get_current_teacher
from student_models import get_student_by_roll, get_face_encodings
from attendance_models import (
    ATTENDANCE_STATUSES,
    close_academic_session,
    create_academic_session,
    export_attendance_csv,
    get_attendance_audit_history,
    get_attendance_by_id,
    get_attendance_filter_options,
    get_attendance_records,
    get_recent_sessions,
    get_report_data,
    get_session_by_id,
    mark_attendance,
    summarize_attendance,
    update_attendance_record,
)
from activity_models import log_activity
from face_recognition import FaceRecognition
from mail_utils import send_email
import cv2
import camera_shared

attendance_bp = Blueprint('attendance', __name__)

face_rec = FaceRecognition()
capture_mode = None
detected_students = set()
current_session_id = None


@attendance_bp.route('/attendance')
@login_required
def attendance():
    encodings, labels = get_face_encodings()
    training_ready = len(encodings) > 0
    if encodings:
        face_rec.train_model(encodings, labels)
    else:
        face_rec.reset_model()
    user = get_current_teacher()
    return render_template(
        'attendance_live.html',
        user=user,
        training_ready=training_ready,
        recent_sessions=get_recent_sessions(8),
        today=datetime.now().strftime('%Y-%m-%d'),
        now_time=datetime.now().strftime('%H:%M'),
    )


@attendance_bp.route('/start_attendance', methods=['POST'])
@login_required
def start_attendance():
    global capture_mode, detected_students, current_session_id
    teacher = get_current_teacher()
    data = request.get_json(silent=True) or request.form

    if not face_rec.is_trained:
        encodings, labels = get_face_encodings()
        if not encodings:
            return jsonify({'success': False, 'error': 'No face data found. Capture student face samples first.'})
        face_rec.train_model(encodings, labels)

    session_id = (data.get('session_id') or '').strip() if hasattr(data, 'get') else ''
    if session_id:
        session_id = int(session_id)
    else:
        class_name = (data.get('class_name') or '').strip()
        subject = (data.get('subject') or '').strip()
        period_name = (data.get('period_name') or '').strip()
        if not class_name or not subject or not period_name:
            return jsonify({'success': False, 'error': 'Choose an existing session or fill class, subject, and period.'})
        session_id = create_academic_session(
            class_name,
            (data.get('section') or '').strip(),
            subject,
            period_name,
            (data.get('semester') or '').strip(),
            (data.get('session_date') or datetime.now().strftime('%Y-%m-%d')).strip(),
            (data.get('start_time') or datetime.now().strftime('%H:%M:%S')).strip() + (':00' if len((data.get('start_time') or '').strip()) == 5 else ''),
            teacher['id'],
            (data.get('notes') or '').strip(),
        )
        log_activity(teacher['id'], 'Created academic session', 'session', session_id, f"{class_name} {subject} {period_name}")

    capture_mode = 'attendance'
    current_session_id = session_id
    detected_students.clear()
    session_row = get_session_by_id(session_id)
    return jsonify({
        'success': True,
        'session': {
            'id': session_row['id'],
            'class_name': session_row['class_name'],
            'section': session_row['section'],
            'subject': session_row['subject'],
            'period_name': session_row['period_name'],
            'session_date': session_row['session_date'],
        }
    })


@attendance_bp.route('/stop_attendance', methods=['POST'])
@login_required
def stop_attendance():
    global capture_mode, detected_students, current_session_id
    names_rolls = []
    for roll_no in sorted(detected_students):
        st = get_student_by_roll(roll_no)
        if st:
            names_rolls.append({'name': st['name'], 'roll': st['roll_number']})

    if current_session_id:
        close_academic_session(current_session_id)
        log_activity(get_current_teacher()['id'], 'Closed academic session', 'session', current_session_id, f'{len(names_rolls)} students recognized')

    capture_mode = None
    detected_students.clear()
    camera_shared.release_camera()
    finished_session_id = current_session_id
    current_session_id = None
    return jsonify({'success': True, 'students': names_rolls, 'session_id': finished_session_id})


def generate_attendance_frames(teacher_id):
    global face_rec, capture_mode, detected_students, current_session_id

    while True:
        ret, frame = camera_shared.read_frame()
        if not ret:
            break

        frame_resized = cv2.resize(frame, (640, 480))

        if capture_mode == 'attendance' and face_rec.is_trained:
            faces, _gray = face_rec.detect_face(frame_resized)
            for (x, y, w, h) in faces:
                cv2.rectangle(frame_resized, (x, y), (x + w, y + h), (0, 255, 0), 2)
                face_roi = frame_resized[y:y + h, x:x + w]
                roll_no = face_rec.recognize_face(face_roi)
                if not roll_no:
                    continue
                student = get_student_by_roll(str(roll_no))
                if not student:
                    continue
                saved = mark_attendance(student['id'], teacher_id, current_session_id, 'Present', 'Face Scan', '')
                detected_students.add(str(roll_no))
                label = f"{student['name']}" if saved else f"{student['name']} (already saved)"
                cv2.putText(
                    frame_resized,
                    label,
                    (x, max(y - 8, 15)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 255, 0) if saved else (0, 200, 255),
                    2,
                    cv2.LINE_AA,
                )
        else:
            cv2.putText(
                frame_resized,
                'Create or select a session, then start attendance',
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 0),
                2,
                cv2.LINE_AA,
            )

        ok, buffer = cv2.imencode('.jpg', frame_resized)
        if not ok:
            continue
        yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n'


@attendance_bp.route('/video_feed')
@login_required
def video_feed():
    tid = session['teacher_id']
    return Response(
        generate_attendance_frames(tid),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={
            'Cache-Control': 'no-cache, no-store, must-revalidate',
            'Pragma': 'no-cache',
            'X-Accel-Buffering': 'no',
        },
    )


@attendance_bp.route('/get_detected_students')
@login_required
def get_detected_students():
    out = []
    for roll_no in sorted(detected_students):
        st = get_student_by_roll(roll_no)
        if st:
            out.append({'name': st['name'], 'roll': st['roll_number']})
    return jsonify({'students': out, 'count': len(out), 'session_id': current_session_id})


@attendance_bp.route('/view_attendance')
@login_required
def view_attendance():
    filters = {
        'date': request.args.get('date', '').strip(),
        'class': request.args.get('class', '').strip(),
        'section': request.args.get('section', '').strip(),
        'status': request.args.get('status', '').strip(),
        'subject': request.args.get('subject', '').strip(),
        'period': request.args.get('period', '').strip(),
        'search': request.args.get('search', '').strip(),
        'session_id': request.args.get('session_id', '').strip(),
    }
    if filters['session_id']:
        filters['session_id'] = int(filters['session_id'])
    else:
        filters.pop('session_id')

    records = get_attendance_records(filters)
    filters_meta = get_attendance_filter_options()
    summary = summarize_attendance(records)
    user = get_current_teacher()
    return render_template(
        'attendance_view.html',
        records=records,
        user=user,
        filter_options=filters_meta,
        selected_filters={
            'date': filters.get('date', ''),
            'class': filters.get('class', ''),
            'section': filters.get('section', ''),
            'status': filters.get('status', ''),
            'subject': filters.get('subject', ''),
            'period': filters.get('period', ''),
            'search': filters.get('search', ''),
            'session_id': str(filters.get('session_id', '')),
        },
        summary=summary,
        recent_sessions=get_recent_sessions(8),
    )


@attendance_bp.route('/attendance/<int:attendance_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_attendance(attendance_id):
    record = get_attendance_by_id(attendance_id)
    if not record:
        flash('Attendance record not found.', 'danger')
        return redirect(url_for('attendance.view_attendance'))

    if request.method == 'POST':
        status = request.form.get('status', 'Present')
        notes = request.form.get('notes', '').strip()
        method = request.form.get('method', 'Manual Update').strip() or 'Manual Update'
        update_attendance_record(attendance_id, get_current_teacher()['id'], status, notes, method)
        log_activity(get_current_teacher()['id'], 'Updated attendance record', 'attendance', attendance_id, f'Status changed to {status}')
        flash('Attendance record updated successfully.', 'success')
        return redirect(url_for('attendance.view_attendance'))

    user = get_current_teacher()
    history = get_attendance_audit_history(attendance_id)
    return render_template('attendance_edit.html', user=user, record=record, statuses=ATTENDANCE_STATUSES, history=history)


@attendance_bp.route('/attendance/export')
@login_required
def export_attendance():
    filters = {
        'date': request.args.get('date', '').strip(),
        'class': request.args.get('class', '').strip(),
        'section': request.args.get('section', '').strip(),
        'status': request.args.get('status', '').strip(),
        'subject': request.args.get('subject', '').strip(),
        'period': request.args.get('period', '').strip(),
        'search': request.args.get('search', '').strip(),
    }
    csv_data = export_attendance_csv(filters)
    response = make_response(csv_data)
    response.headers['Content-Type'] = 'text/csv'
    response.headers['Content-Disposition'] = 'attachment; filename=attendance-records.csv'
    return response


@attendance_bp.route('/reports')
@login_required
def reports():
    daily, class_summary, low_attendance = get_report_data()
    user = get_current_teacher()
    return render_template('reports.html', user=user, daily=daily, class_summary=class_summary, low_attendance=low_attendance)


@attendance_bp.route('/reports/send_low_attendance_alerts', methods=['POST'])
@login_required
def send_low_attendance_alerts():
    teacher = get_current_teacher()
    daily, class_summary, low_attendance = get_report_data()
    sent = 0
    skipped = 0
    for student in low_attendance:
        recipients = [email for email in [student['email'], student['guardian_email']] if email]
        if not recipients:
            skipped += 1
            continue
        html_body = render_template('emails/low_attendance_alert.html', student=student, threshold='configured threshold')
        text_body = (
            f"Attendance alert for {student['name']} ({student['roll_number']}).\n"
            f"Current attendance percentage: {student['attendance_percent']}%."
        )
        try:
            send_email(current_app, ', '.join(recipients), 'Low attendance alert', html_body, text_body)
            sent += 1
        except Exception as exc:
            flash(f'Could not send alert emails: {exc}', 'danger')
            return redirect(url_for('attendance.reports'))
    log_activity(teacher['id'], 'Sent low attendance alerts', 'report', None, f'Sent {sent}, skipped {skipped}')
    flash(f'Low attendance alerts sent to {sent} student(s). Skipped {skipped} without email addresses.', 'success')
    return redirect(url_for('attendance.reports'))
