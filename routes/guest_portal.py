from flask import Blueprint, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime, date, timedelta
from database.db import get_db_connection
from routes.auth import is_safe_redirect_url
from services.booking_service import get_available_rooms, create_booking, cancel_booking
from config import Config

guest_bp = Blueprint('guest_portal', __name__, url_prefix='/guest')

def guest_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'guest_customer_id' not in session:
            flash("Please sign in to your guest account or register to manage your bookings.", "info")
            return redirect(url_for('guest_portal.login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function

@guest_bp.route('/')
def home():
    today_str = date.today().strftime('%Y-%m-%d')
    tomorrow_str = (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')

    check_in = request.args.get('check_in', today_str)
    check_out = request.args.get('check_out', tomorrow_str)
    guests_count = int(request.args.get('guests_count', 1))
    room_type_id = request.args.get('room_type_id', '')

    conn = get_db_connection()
    if not conn:
        return render_template('guest_portal/home.html', rooms=[], room_types=[], config=Config)

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM room_types ORDER BY base_price ASC")
        room_types = cursor.fetchall()

        available_rooms = []
        if check_in and check_out and check_out > check_in:
            available_rooms = get_available_rooms(check_in, check_out, room_type_id or None, guests_count)
        else:
            # Show default preview of available rooms
            cursor.execute("""
                SELECT r.*, rt.name AS room_type_name, rt.description AS type_desc, rt.image_url AS type_image
                FROM rooms r
                JOIN room_types rt ON r.room_type_id = rt.id
                WHERE r.is_active = TRUE AND r.status = 'Available'
                ORDER BY r.price_per_night ASC
            """)
            available_rooms = cursor.fetchall()

        return render_template(
            'guest_portal/home.html',
            rooms=available_rooms,
            room_types=room_types,
            check_in=check_in,
            check_out=check_out,
            guests_count=guests_count,
            selected_type=room_type_id,
            config=Config
        )
    finally:
        cursor.close()
        conn.close()

@guest_bp.route('/register', methods=['GET', 'POST'])
def register():
    if 'guest_customer_id' in session:
        return redirect(url_for('guest_portal.home'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        confirm_pwd = request.form.get('confirm_password', '')
        address = request.form.get('address', '').strip()
        id_type = request.form.get('id_type', 'Aadhaar Card')
        id_number = request.form.get('id_number', '').strip()

        if not full_name or not email or not phone or not password:
            flash("Name, email, phone, and password are required.", "danger")
            return render_template('guest_portal/register.html', form=request.form)

        if password != confirm_pwd:
            flash("Passwords do not match.", "danger")
            return render_template('guest_portal/register.html', form=request.form)

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template('guest_portal/register.html', form=request.form)

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template('guest_portal/register.html', form=request.form)

        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM customers WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("An account with this email address already exists. Please log in.", "warning")
                return redirect(url_for('guest_portal.login'))

            pwd_hash = generate_password_hash(password, method='scrypt')
            cursor.execute("""
                INSERT INTO customers (full_name, email, phone, password_hash, address, id_type, id_number, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'Active')
            """, (full_name, email, phone, pwd_hash, address, id_type, id_number))
            conn.commit()
            cust_id = cursor.lastrowid

            # Establish guest session
            session['guest_customer_id'] = cust_id
            session['guest_name'] = full_name
            session['guest_email'] = email

            flash(f"Welcome to AVP Palace, {full_name}! Your account has been registered.", "success")
            return redirect(url_for('guest_portal.home'))
        finally:
            cursor.close()
            conn.close()

    return render_template('guest_portal/register.html', form={})

@guest_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'guest_customer_id' in session:
        return redirect(url_for('guest_portal.home'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return render_template('guest_portal/login.html')

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template('guest_portal/login.html')

        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, full_name, email, password_hash, status FROM customers WHERE email = %s", (email,))
            cust = cursor.fetchone()

            if cust and cust['password_hash'] and check_password_hash(cust['password_hash'], password):
                if cust['status'] != 'Active':
                    flash("Account is inactive. Please contact front desk.", "danger")
                    return render_template('guest_portal/login.html')

                session['guest_customer_id'] = cust['id']
                session['guest_name'] = cust['full_name']
                session['guest_email'] = cust['email']

                flash(f"Welcome back, {cust['full_name']}!", "success")
                next_url = request.args.get('next')
                if is_safe_redirect_url(next_url) and next_url.startswith('/guest'):
                    return redirect(next_url)
                return redirect(url_for('guest_portal.my_bookings'))
            else:
                flash("Invalid email or password. Please try again or create an account.", "danger")
                return render_template('guest_portal/login.html')
        finally:
            cursor.close()
            conn.close()

    return render_template('guest_portal/login.html')

@guest_bp.route('/logout')
def logout():
    session.pop('guest_customer_id', None)
    session.pop('guest_name', None)
    session.pop('guest_email', None)
    flash("You have been signed out of the guest portal.", "info")
    return redirect(url_for('guest_portal.home'))

@guest_bp.route('/book/<int:room_id>', methods=['GET', 'POST'])
@guest_login_required
def book_room(room_id):
    check_in = request.args.get('check_in', (date.today()).strftime('%Y-%m-%d'))
    check_out = request.args.get('check_out', (date.today() + timedelta(days=1)).strftime('%Y-%m-%d'))
    guests_count = int(request.args.get('guests_count', 1))

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('guest_portal.home'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT r.*, rt.name AS room_type_name, rt.description AS type_desc
            FROM rooms r
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE r.id = %s AND r.is_active = TRUE
        """, (room_id,))
        room = cursor.fetchone()
        if not room:
            flash("Selected room not found.", "danger")
            return redirect(url_for('guest_portal.home'))

        if request.method == 'POST':
            c_in = request.form.get('check_in_date')
            c_out = request.form.get('check_out_date')
            g_cnt = int(request.form.get('guests_count', 1))
            requests_note = request.form.get('special_requests', '').strip()

            success, result = create_booking(
                customer_id=session['guest_customer_id'],
                room_id=room_id,
                check_in_date=c_in,
                check_out_date=c_out,
                guests_count=g_cnt,
                discount=0.00,
                special_requests=requests_note,
                user_id=None
            )

            if success:
                flash(f"Congratulations! Your reservation has been placed successfully. Reference: {result['booking_reference']}", "success")
                return redirect(url_for('guest_portal.my_bookings'))
            else:
                flash(f"Unable to complete reservation: {result}", "danger")

        return render_template('guest_portal/book.html', room=room, check_in=check_in,
                               check_out=check_out, guests_count=guests_count, config=Config)
    finally:
        cursor.close()
        conn.close()

@guest_bp.route('/my-bookings')
@guest_login_required
def my_bookings():
    cust_id = session['guest_customer_id']
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('guest_portal/my_bookings.html', bookings=[])

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT b.*, r.room_number, rt.name AS room_type_name
            FROM bookings b
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE b.customer_id = %s
            ORDER BY b.created_at DESC
        """, (cust_id,))
        bookings = cursor.fetchall()

        return render_template('guest_portal/my_bookings.html', bookings=bookings, config=Config)
    finally:
        cursor.close()
        conn.close()

@guest_bp.route('/cancel-booking/<int:booking_id>', methods=['POST'])
@guest_login_required
def cancel_guest_booking(booking_id):
    cust_id = session['guest_customer_id']
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('guest_portal.my_bookings'))

    cursor = conn.cursor(dictionary=True)
    try:
        # Strictly verify customer ownership!
        cursor.execute("SELECT id FROM bookings WHERE id = %s AND customer_id = %s", (booking_id, cust_id))
        if not cursor.fetchone():
            abort(403) # Unauthorized access attempt to someone else's booking

        success, msg = cancel_booking(booking_id)
        if success:
            flash("Your reservation has been cancelled.", "success")
        else:
            flash(f"Could not cancel booking: {msg}", "danger")
        return redirect(url_for('guest_portal.my_bookings'))
    finally:
        cursor.close()
        conn.close()

@guest_bp.route('/profile', methods=['GET', 'POST'])
@guest_login_required
def profile():
    cust_id = session['guest_customer_id']
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('guest_portal.home'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM customers WHERE id = %s", (cust_id,))
        customer = cursor.fetchone()

        if request.method == 'POST':
            full_name = request.form.get('full_name', '').strip()
            phone = request.form.get('phone', '').strip()
            address = request.form.get('address', '').strip()
            id_type = request.form.get('id_type', customer['id_type'])
            id_number = request.form.get('id_number', '').strip()

            cursor.execute("""
                UPDATE customers
                SET full_name = %s, phone = %s, address = %s, id_type = %s, id_number = %s
                WHERE id = %s
            """, (full_name, phone, address, id_type, id_number, cust_id))
            conn.commit()
            session['guest_name'] = full_name
            flash("Profile updated successfully.", "success")
            return redirect(url_for('guest_portal.profile'))

        return render_template('guest_portal/profile.html', customer=customer, config=Config)
    finally:
        cursor.close()
        conn.close()

