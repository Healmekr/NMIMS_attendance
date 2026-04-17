from flask import Flask
from database import init_db
from auth_routes import auth_bp
from student_routes import student_bp
from capture_routes import capture_bp
from attendance_routes import attendance_bp
from admin_routes import admin_bp
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-smart-attendance-secret-key')
app.secret_key = app.config['SECRET_KEY']
app.config['APP_BASE_URL'] = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5001')
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', '')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', '587'))
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', '')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', '')
app.config['MAIL_USE_TLS'] = os.environ.get('MAIL_USE_TLS', 'true').lower() == 'true'
app.config['MAIL_FROM_EMAIL'] = os.environ.get('MAIL_FROM_EMAIL', app.config['MAIL_USERNAME'])
app.config['MAIL_FROM_NAME'] = os.environ.get('MAIL_FROM_NAME', 'Smart Attendance')

# Register blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(student_bp)
app.register_blueprint(capture_bp)
app.register_blueprint(attendance_bp)
app.register_blueprint(admin_bp)

# Initialize database on startup
if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5001)
