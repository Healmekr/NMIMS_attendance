import smtplib
from email.message import EmailMessage
from settings_models import get_settings


def get_mail_config(app):
    stored = get_settings([
        'mail_server',
        'mail_port',
        'mail_username',
        'mail_password',
        'mail_use_tls',
        'mail_from_email',
        'mail_from_name',
    ])
    return {
        'server': stored.get('mail_server') or app.config.get('MAIL_SERVER'),
        'port': int(stored.get('mail_port') or app.config.get('MAIL_PORT', 587)),
        'username': stored.get('mail_username') or app.config.get('MAIL_USERNAME'),
        'password': stored.get('mail_password') or app.config.get('MAIL_PASSWORD'),
        'use_tls': (stored.get('mail_use_tls') or str(app.config.get('MAIL_USE_TLS', True))).lower() == 'true',
        'from_email': stored.get('mail_from_email') or app.config.get('MAIL_FROM_EMAIL'),
        'from_name': stored.get('mail_from_name') or app.config.get('MAIL_FROM_NAME', 'Smart Attendance'),
    }


def send_email(app, to_email, subject, html_body, text_body):
    config = get_mail_config(app)
    server = config['server']
    username = config['username']
    password = config['password']
    from_email = config['from_email']

    if not server or not username or not password or not from_email:
        raise RuntimeError('SMTP is not configured yet. Open Settings and add your mail server details first.')

    message = EmailMessage()
    message['Subject'] = subject
    message['From'] = f"{config['from_name']} <{from_email}>"
    message['To'] = to_email
    message.set_content(text_body)
    message.add_alternative(html_body, subtype='html')

    with smtplib.SMTP(server, config['port'], timeout=20) as smtp:
        if config['use_tls']:
            smtp.starttls()
        smtp.login(username, password)
        smtp.send_message(message)
