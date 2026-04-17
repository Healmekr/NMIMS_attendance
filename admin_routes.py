from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, send_file

from activity_models import get_recent_activity, log_activity
from auth import admin_required, get_current_teacher
from mail_utils import send_email
from settings_models import get_settings, update_settings
from teacher_models import get_all_teachers, toggle_teacher_status, update_teacher_role


admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/admin/settings', methods=['GET', 'POST'])
@admin_required
def settings():
    user = get_current_teacher()
    keys = [
        'camera_index',
        'target_face_samples',
        'attendance_threshold',
        'mail_server',
        'mail_port',
        'mail_username',
        'mail_password',
        'mail_use_tls',
        'mail_from_email',
        'mail_from_name',
        'app_base_url',
    ]
    if request.method == 'POST':
        payload = {key: request.form.get(key, '').strip() for key in keys}
        update_settings(payload)
        log_activity(user['id'], 'Updated system settings', 'settings', None, 'Updated platform configuration')
        flash('Settings updated successfully.', 'success')
        return redirect(url_for('admin.settings'))

    return render_template('settings.html', user=user, settings=get_settings(keys))


@admin_bp.route('/admin/settings/test-email', methods=['POST'])
@admin_required
def test_email():
    teacher = get_current_teacher()
    email = request.form.get('test_email', '').strip() or teacher['email']
    if not email:
        flash('Enter a test email address first.', 'warning')
        return redirect(url_for('admin.settings'))
    try:
        send_email(
            current_app,
            email,
            'Smart Attendance SMTP Test',
            '<p>Your Smart Attendance email settings are working correctly.</p>',
            'Your Smart Attendance email settings are working correctly.',
        )
        flash(f'Test email sent to {email}.', 'success')
    except Exception as exc:
        flash(f'Test email failed: {exc}', 'danger')
    return redirect(url_for('admin.settings'))


@admin_bp.route('/admin/teachers')
@admin_required
def teachers():
    user = get_current_teacher()
    return render_template('teachers.html', user=user, teachers=get_all_teachers())


@admin_bp.route('/admin/teachers/<int:teacher_id>/role', methods=['POST'])
@admin_required
def change_teacher_role(teacher_id):
    role = request.form.get('role', 'teacher')
    update_teacher_role(teacher_id, role)
    log_activity(get_current_teacher()['id'], 'Updated teacher role', 'teacher', teacher_id, f'Role set to {role}')
    flash('Teacher role updated.', 'success')
    return redirect(url_for('admin.teachers'))


@admin_bp.route('/admin/teachers/<int:teacher_id>/toggle-status', methods=['POST'])
@admin_required
def change_teacher_status(teacher_id):
    if teacher_id == get_current_teacher()['id']:
        flash('You cannot disable your own account here.', 'warning')
        return redirect(url_for('admin.teachers'))
    toggle_teacher_status(teacher_id)
    log_activity(get_current_teacher()['id'], 'Toggled teacher status', 'teacher', teacher_id, 'Active state changed')
    flash('Teacher status updated.', 'success')
    return redirect(url_for('admin.teachers'))


@admin_bp.route('/admin/activity')
@admin_required
def activity():
    user = get_current_teacher()
    return render_template('activity_logs.html', user=user, activities=get_recent_activity(60))


@admin_bp.route('/admin/backup')
@admin_required
def backup():
    log_activity(get_current_teacher()['id'], 'Downloaded backup', 'database', None, 'Attendance database backup downloaded')
    return send_file('attendance.db', as_attachment=True, download_name='attendance-backup.db')
