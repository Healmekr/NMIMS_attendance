from flask import Blueprint, render_template, request, redirect, url_for, flash
from auth import login_required, get_current_teacher
import csv
import io
from student_models import (
    create_student,
    get_all_students,
    delete_student,
    get_student_by_roll,
    get_student_by_id,
    update_student,
    clear_face_encodings,
    get_student_face_sample_count,
)
from attendance_models import get_stats, get_student_attendance_history, get_recent_sessions
from activity_models import log_activity

student_bp = Blueprint('student', __name__)

@student_bp.route('/dashboard')
@login_required
def dashboard():
    user = get_current_teacher()
    total_students, today_attendance, total_teachers, recent, active_sessions, low_attendance = get_stats()
    sessions = get_recent_sessions(5)
    
    return render_template('dashboard.html',
                         user=user,
                         total_students=total_students,
                         today_attendance=today_attendance,
                          total_teachers=total_teachers,
                         recent=recent,
                         active_sessions=active_sessions,
                         low_attendance=low_attendance,
                         sessions=sessions)

@student_bp.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if request.method == 'POST':
        roll_number = request.form['roll']
        name = request.form['name']
        class_name = request.form.get('class', '')
        section = request.form.get('section', '')
        email = request.form.get('email', '')
        phone = request.form.get('phone', '')
        guardian_email = request.form.get('guardian_email', '')
        
        student_id = create_student(roll_number, name, class_name, section, email, phone, guardian_email)
        if student_id:
            log_activity(get_current_teacher()['id'], 'Created student', 'student', student_id, f'{name} ({roll_number})')
            flash('Student registered! Now capture face images.', 'success')
            return redirect(url_for('capture.capture_images', roll_no=roll_number))
        else:
            flash('Roll number already exists!', 'danger')
    
    user = get_current_teacher()
    return render_template('register.html', user=user, student=None, form_mode='create')

@student_bp.route('/students/<int:student_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_student(student_id):
    student = get_student_by_id(student_id)
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('student.students_list'))

    if request.method == 'POST':
        roll_number = request.form['roll']
        name = request.form['name']
        class_name = request.form.get('class', '')
        section = request.form.get('section', '')
        email = request.form.get('email', '')
        phone = request.form.get('phone', '')
        guardian_email = request.form.get('guardian_email', '')

        if update_student(student_id, roll_number, name, class_name, section, email, phone, guardian_email):
            log_activity(get_current_teacher()['id'], 'Updated student', 'student', student_id, f'{name} ({roll_number})')
            flash('Student details updated successfully.', 'success')
            return redirect(url_for('student.students_list'))
        flash('Another student already uses that roll number.', 'danger')

    user = get_current_teacher()
    return render_template('register.html', user=user, student=student, form_mode='edit')

@student_bp.route('/students')
@login_required
def students_list():
    students = get_all_students()
    user = get_current_teacher()
    return render_template('students.html', students=students, user=user)

@student_bp.route('/students/import', methods=['GET', 'POST'])
@login_required
def import_students():
    user = get_current_teacher()
    if request.method == 'POST':
        upload = request.files.get('csv_file')
        if not upload or not upload.filename:
            flash('Choose a CSV file to import.', 'warning')
            return render_template('student_import.html', user=user)

        content = upload.read().decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(content))
        created = 0
        skipped = 0
        for row in reader:
            roll_number = (row.get('roll_number') or row.get('roll') or '').strip()
            name = (row.get('name') or '').strip()
            if not roll_number or not name:
                skipped += 1
                continue
            student_id = create_student(
                roll_number,
                name,
                (row.get('class') or '').strip(),
                (row.get('section') or '').strip(),
                (row.get('email') or '').strip(),
                (row.get('phone') or '').strip(),
                (row.get('guardian_email') or '').strip(),
            )
            if student_id:
                created += 1
            else:
                skipped += 1
        log_activity(user['id'], 'Imported students', 'student_import', None, f'Created {created}, skipped {skipped}')
        flash(f'Import complete. Added {created} student(s), skipped {skipped}.', 'success')
        return redirect(url_for('student.students_list'))

    return render_template('student_import.html', user=user)


@student_bp.route('/students/<int:student_id>')
@login_required
def student_profile(student_id):
    student = get_student_by_id(student_id)
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('student.students_list'))
    history, stats = get_student_attendance_history(student_id)
    sample_count = get_student_face_sample_count(student_id)
    user = get_current_teacher()
    return render_template(
        'student_profile.html',
        user=user,
        student=student,
        history=history,
        history_stats=stats,
        sample_count=sample_count,
    )

@student_bp.route('/students/<int:student_id>/delete', methods=['POST'])
@login_required
def delete_student_route(student_id):
    log_activity(get_current_teacher()['id'], 'Deleted student', 'student', student_id, 'Student and related records removed')
    delete_student(student_id)
    flash('Student deleted successfully!', 'success')
    return redirect(url_for('student.students_list'))

@student_bp.route('/students/<int:student_id>/recapture', methods=['POST'])
@login_required
def recapture_student(student_id):
    student = get_student_by_id(student_id)
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('student.students_list'))

    clear_face_encodings(student_id)
    log_activity(get_current_teacher()['id'], 'Reset face samples', 'student', student_id, 'Cleared stored face data')
    flash('Existing face data cleared. Capture fresh samples now.', 'info')
    return redirect(url_for('capture.capture_images', roll_no=student['roll_number']))
