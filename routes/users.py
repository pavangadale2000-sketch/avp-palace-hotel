from flask import Blueprint, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash
from database.db import get_db_connection
from routes.auth import login_required, admin_required

users_bp = Blueprint('users', __name__, url_prefix='/users')

@users_bp.route('/')
@login_required
@admin_required
def index():
    search = request.args.get('search', '').strip()
    role_filter = request.args.get('role', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('users/index.html', users=[])

    cursor = conn.cursor(dictionary=True)
    try:
        sql = "SELECT id, full_name, username, email, contact_number, role, status, last_login, created_at FROM users WHERE 1=1"
        params = []

        if search:
            sql += " AND (full_name LIKE %s OR username LIKE %s OR email LIKE %s)"
            wildcard = f"%{search}%"
            params.extend([wildcard, wildcard, wildcard])

        if role_filter:
            sql += " AND role = %s"
            params.append(role_filter)

        sql += " ORDER BY role ASC, full_name ASC"
        cursor.execute(sql, tuple(params))
        users = cursor.fetchall()
        return render_template('users/index.html', users=users, search=search, role_filter=role_filter)
    finally:
        cursor.close()
        conn.close()

@users_bp.route('/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add():
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        contact = request.form.get('contact_number', '').strip()
        role = request.form.get('role', 'Staff')
        password = request.form.get('password', '')

        if not full_name or not username or not email or not password:
            flash("Full name, username, email, and password are required.", "danger")
            return render_template('users/add.html', form=request.form)

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template('users/add.html', form=request.form)

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template('users/add.html', form=request.form)

        cursor = conn.cursor(dictionary=True)
        try:
            # Check unique constraints
            cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
            if cursor.fetchone():
                flash("Username is already taken.", "danger")
                return render_template('users/add.html', form=request.form)

            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("Email address is already registered.", "danger")
                return render_template('users/add.html', form=request.form)

            pwd_hash = generate_password_hash(password, method='scrypt')
            cursor.execute("""
                INSERT INTO users (full_name, username, email, contact_number, password_hash, role, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'Active')
            """, (full_name, username, email, contact, pwd_hash, role))
            conn.commit()
            flash(f"User account '{username}' created successfully.", "success")
            return redirect(url_for('users.index'))
        finally:
            cursor.close()
            conn.close()

    return render_template('users/add.html', form={})

@users_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit(id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('users.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, full_name, username, email, contact_number, role, status FROM users WHERE id = %s", (id,))
        user = cursor.fetchone()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('users.index'))

        if request.method == 'POST':
            full_name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip()
            contact = request.form.get('contact_number', '').strip()
            role = request.form.get('role', user['role'])
            status = request.form.get('status', user['status'])

            if not full_name or not email:
                flash("Full name and email are required.", "danger")
                return render_template('users/edit.html', user=user)

            # Check email collision
            cursor.execute("SELECT id FROM users WHERE email = %s AND id != %s", (email, id))
            if cursor.fetchone():
                flash("Another user is already using this email address.", "danger")
                return render_template('users/edit.html', user=user)

            # Prevent admin self-deactivation or self-demoting
            if id == session['user_id'] and status == 'Inactive':
                flash("You cannot deactivate your own active session account.", "danger")
                return render_template('users/edit.html', user=user)

            cursor.execute("""
                UPDATE users
                SET full_name = %s, email = %s, contact_number = %s, role = %s, status = %s
                WHERE id = %s
            """, (full_name, email, contact, role, status, id))
            conn.commit()
            flash("User information updated successfully.", "success")
            return redirect(url_for('users.index'))

        return render_template('users/edit.html', user=user)
    finally:
        cursor.close()
        conn.close()

@users_bp.route('/toggle-status/<int:id>', methods=['POST'])
@login_required
@admin_required
def toggle_status(id):
    if id == session['user_id']:
        flash("You cannot change the status of your currently logged-in account.", "danger")
        return redirect(url_for('users.index'))

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('users.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, username, status FROM users WHERE id = %s", (id,))
        user = cursor.fetchone()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('users.index'))

        new_status = 'Inactive' if user['status'] == 'Active' else 'Active'
        cursor.execute("UPDATE users SET status = %s WHERE id = %s", (new_status, id))
        conn.commit()
        flash(f"User '{user['username']}' account is now {new_status}.", "info")
        return redirect(url_for('users.index'))
    finally:
        cursor.close()
        conn.close()

@users_bp.route('/reset-password/<int:id>', methods=['POST'])
@login_required
@admin_required
def reset_password(id):
    new_pwd = request.form.get('new_password', '').strip()
    if not new_pwd or len(new_pwd) < 6:
        flash("New password must be at least 6 characters.", "danger")
        return redirect(url_for('users.index'))

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('users.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, username FROM users WHERE id = %s", (id,))
        user = cursor.fetchone()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('users.index'))

        new_hash = generate_password_hash(new_pwd, method='scrypt')
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, id))
        conn.commit()
        flash(f"Password reset for '{user['username']}' successfully.", "success")
        return redirect(url_for('users.index'))
    finally:
        cursor.close()
        conn.close()

