from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from auth import login_required, login_teacher, logout_teacher
from teacher_models import create_teacher, get_teacher_by_email, get_teacher_by_id, update_teacher_password
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
import camera_shared
from mail_utils import send_email
from settings_models import get_setting

auth_bp = Blueprint('auth', __name__)


def _reset_serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='teacher-password-reset')

@auth_bp.route('/')
def index():
    return redirect(url_for('auth.login'))

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if login_teacher(username, password):
            flash('Login successful!', 'success')
            return redirect(url_for('student.dashboard'))
        else:
            flash('Invalid username or password!', 'danger')
    
    return render_template('login.html')

@auth_bp.route('/register_teacher', methods=['GET', 'POST'])
def register_teacher():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        email = request.form['email']
        
        if create_teacher(username, password, full_name, email):
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('auth.login'))
        else:
            flash('Username already exists!', 'danger')
    
    return render_template('register_teacher.html')

@auth_bp.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email'].strip()
        teacher = get_teacher_by_email(email)

        if teacher:
            token = _reset_serializer().dumps({'teacher_id': teacher['id'], 'email': teacher['email']})
            app_base_url = get_setting('app_base_url', current_app.config['APP_BASE_URL']) or current_app.config['APP_BASE_URL']
            reset_link = f"{app_base_url.rstrip('/')}{url_for('auth.reset_password', token=token)}"
            html_body = render_template(
                'emails/reset_password.html',
                teacher=teacher,
                reset_link=reset_link,
            )
            text_body = (
                f"Hello {teacher['full_name']},\n\n"
                f"Use this link to reset your Smart Attendance password:\n{reset_link}\n\n"
                "This link expires in 30 minutes."
            )
            try:
                send_email(
                    current_app,
                    teacher['email'],
                    'Reset your Smart Attendance password',
                    html_body,
                    text_body,
                )
                flash('Password reset email sent. Please check your inbox.', 'success')
            except Exception as exc:
                flash(f'Could not send reset email: {exc}', 'danger')
        else:
            flash('No teacher account was found for that email address.', 'warning')

    return render_template('forgot_password.html')

@auth_bp.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        data = _reset_serializer().loads(token, max_age=1800)
    except SignatureExpired:
        flash('This reset link has expired. Please request a new one.', 'warning')
        return redirect(url_for('auth.forgot_password'))
    except BadSignature:
        flash('This reset link is invalid.', 'danger')
        return redirect(url_for('auth.forgot_password'))

    teacher = get_teacher_by_id(data['teacher_id'])
    if not teacher or teacher['email'] != data['email']:
        flash('This reset link is no longer valid.', 'danger')
        return redirect(url_for('auth.forgot_password'))

    if request.method == 'POST':
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'warning')
        elif password != confirm_password:
            flash('Passwords do not match.', 'warning')
        else:
            update_teacher_password(teacher['id'], password)
            flash('Password reset successful. Please sign in.', 'success')
            return redirect(url_for('auth.login'))

    return render_template('reset_password.html', teacher=teacher)

@auth_bp.route('/logout')
@login_required
def logout():
    camera_shared.release_camera()
    logout_teacher()
    flash('Logged out successfully!', 'info')
    return redirect(url_for('auth.login'))
