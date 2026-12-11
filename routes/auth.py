from flask import Blueprint, render_template, request, redirect, url_for, session, flash, abort
from functools import wraps
from collections import defaultdict, deque
import threading
import time
from urllib.parse import urlparse, urljoin
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime
from database.db import get_db_connection

auth_bp = Blueprint('auth', __name__)

# Server-side sliding-window login rate limiter (thread-safe for Gunicorn workers)
_LOGIN_WINDOW_SECONDS = 300
_MAX_ACCOUNT_ATTEMPTS = 5
_MAX_IP_ATTEMPTS = 20
_login_lock = threading.Lock()
_account_failures = defaultdict(deque)
_ip_failures = defaultdict(deque)


def _prune_window(bucket, now):
    cutoff = now - _LOGIN_WINDOW_SECONDS
    while bucket and bucket[0] < cutoff:
        bucket.popleft()


def _get_client_ip():
    return (request.remote_addr or "unknown").strip()


def _is_login_rate_limited(client_ip, username_key):
    now = time.monotonic()
    with _login_lock:
        acct_bucket = _account_failures[(client_ip, username_key)]
        ip_bucket = _ip_failures[client_ip]
        _prune_window(acct_bucket, now)
        _prune_window(ip_bucket, now)
        return len(acct_bucket) >= _MAX_ACCOUNT_ATTEMPTS or len(ip_bucket) >= _MAX_IP_ATTEMPTS


def _record_login_failure(client_ip, username_key):
    now = time.monotonic()
    with _login_lock:
        acct_bucket = _account_failures[(client_ip, username_key)]
        ip_bucket = _ip_failures[client_ip]
        _prune_window(acct_bucket, now)
        _prune_window(ip_bucket, now)
        acct_bucket.append(now)
        ip_bucket.append(now)


def _clear_login_failures(client_ip, username_key):
    with _login_lock:
        _account_failures.pop((client_ip, username_key), None)


def is_safe_redirect_url(target):
    """Allow only relative internal application paths; reject external or protocol-relative URLs."""
    if not target or not isinstance(target, str):
        return False
    cleaned = target.strip()
    if not cleaned.startswith('/') or cleaned.startswith('//') or '\\' in cleaned:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, cleaned))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please sign in to access the management portal.", "warning")
            return redirect(url_for('auth.login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function

def roles_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('auth.login', next=request.path))
            user_role = session.get('user_role')
            if user_role not in allowed_roles:
                abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def admin_required(f):
    return roles_required('Admin')(f)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # If already logged in, redirect to dashboard
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username_or_email = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))
        client_ip = _get_client_ip()
        username_key = username_or_email.lower()

        if _is_login_rate_limited(client_ip, username_key):
            flash("Too many failed login attempts. Please wait 5 minutes before trying again.", "danger")
            return render_template('login.html', username=username_or_email), 429

        if not username_or_email or not password:
            flash("Please enter both username and password.", "danger")
            return render_template('login.html', username=username_or_email)

        conn = get_db_connection()
        if not conn:
            flash("Unable to connect to the database server. Please verify MySQL service.", "danger")
            return render_template('login.html', username=username_or_email)

        cursor = conn.cursor(dictionary=True)
        try:
            # Look up by username or email
            cursor.execute("""
                SELECT id, full_name, username, email, password_hash, role, status
                FROM users
                WHERE username = %s OR email = %s
            """, (username_or_email, username_or_email))
            user = cursor.fetchone()

            if user and check_password_hash(user['password_hash'], password):
                if user['status'] != 'Active':
                    flash("Your account has been deactivated. Please contact an Administrator.", "danger")
                    return render_template('login.html', username=username_or_email)

                # Clear server-side failure tracking on valid login
                _clear_login_failures(client_ip, username_key)

                # Secure session regeneration
                session.clear()
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['user_name'] = user['full_name']
                session['user_role'] = user['role']
                session.permanent = remember

                # Record last login timestamp
                cursor.execute("UPDATE users SET last_login = %s WHERE id = %s", (datetime.now(), user['id']))
                conn.commit()

                flash(f"Welcome back, {user['full_name']}!", "success")
                next_url = request.args.get('next')
                if is_safe_redirect_url(next_url):
                    return redirect(next_url)
                return redirect(url_for('dashboard.index'))
            else:
                _record_login_failure(client_ip, username_key)
                flash("Invalid username or password. Please try again.", "danger")
                return render_template('login.html', username=username_or_email)
        finally:
            cursor.close()
            conn.close()

    return render_template('login.html')

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for('auth.login'))

@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_pwd = request.form.get('current_password', '')
        new_pwd = request.form.get('new_password', '')
        confirm_pwd = request.form.get('confirm_password', '')

        if not current_pwd or not new_pwd or not confirm_pwd:
            flash("All fields are required.", "danger")
            return render_template('users/change_password.html')

        if new_pwd != confirm_pwd:
            flash("New passwords do not match.", "danger")
            return render_template('users/change_password.html')

        if len(new_pwd) < 6:
            flash("New password must be at least 6 characters.", "danger")
            return render_template('users/change_password.html')

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template('users/change_password.html')

        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT password_hash FROM users WHERE id = %s", (session['user_id'],))
            user = cursor.fetchone()
            if not user or not check_password_hash(user['password_hash'], current_pwd):
                flash("Incorrect current password.", "danger")
                return render_template('users/change_password.html')

            new_hash = generate_password_hash(new_pwd, method='scrypt')
            cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, session['user_id']))
            conn.commit()
            flash("Your password has been changed successfully.", "success")
            return redirect(url_for('dashboard.index'))
        finally:
            cursor.close()
            conn.close()

    return render_template('users/change_password.html')

