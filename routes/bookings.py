from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime, date, timedelta
from database.db import get_db_connection
from routes.auth import login_required
from services.booking_service import get_available_rooms, create_booking, cancel_booking, calculate_stay_nights
from services.payment_service import get_booking_financial_summary

bookings_bp = Blueprint('bookings', __name__, url_prefix='/bookings')

@bookings_bp.route('/')
@login_required
def index():
    status_filter = request.args.get('status', '').strip()
    search = request.args.get('search', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('bookings/index.html', bookings=[])

    cursor = conn.cursor(dictionary=True)
    try:
        sql = """
            SELECT b.*, c.full_name AS customer_name, c.phone AS customer_phone,
                   r.room_number, rt.name AS room_type_name
            FROM bookings b
            JOIN customers c ON b.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE 1=1
        """
        params = []

        if status_filter:
            sql += " AND b.booking_status = %s"
            params.append(status_filter)

        if search:
            sql += " AND (b.booking_reference LIKE %s OR c.full_name LIKE %s OR r.room_number LIKE %s)"
            wildcard = f"%{search}%"
            params.extend([wildcard, wildcard, wildcard])

        sql += " ORDER BY b.created_at DESC"
        cursor.execute(sql, tuple(params))
        bookings = cursor.fetchall()

        return render_template('bookings/index.html', bookings=bookings,
                               status_filter=status_filter, search=search)
    finally:
        cursor.close()
        conn.close()

@bookings_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('bookings.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        # Fetch customers and room types
        cursor.execute("SELECT id, full_name, email, phone FROM customers WHERE status = 'Active' ORDER BY full_name ASC")
        customers = cursor.fetchall()

        cursor.execute("SELECT id, name, base_price, capacity FROM room_types ORDER BY base_price ASC")
        room_types = cursor.fetchall()

        # Defaults for dates
        today_str = date.today().strftime('%Y-%m-%d')
        tomorrow_str = (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')

        check_in = request.args.get('check_in', today_str)
        check_out = request.args.get('check_out', tomorrow_str)
        guests_count = int(request.args.get('guests_count', 1))
        room_type_id = request.args.get('room_type_id', '')

        # Query available rooms for dates
        available_rooms = []
        if check_in and check_out:
            if check_out <= check_in:
                flash("Check-out date must be after check-in date.", "warning")
            else:
                available_rooms = get_available_rooms(check_in, check_out, room_type_id or None, guests_count)

        if request.method == 'POST':
            customer_id = request.form.get('customer_id')
            room_id = request.form.get('room_id')
            c_in = request.form.get('check_in_date')
            c_out = request.form.get('check_out_date')
            g_count = request.form.get('guests_count', 1)
            discount = request.form.get('discount', 0.00)
            notes = request.form.get('special_requests', '').strip()

            if not customer_id or not room_id or not c_in or not c_out:
                flash("Please complete all required fields including customer, room, and stay dates.", "danger")
                return render_template('bookings/new.html', customers=customers, room_types=room_types,
                                       available_rooms=available_rooms, check_in=c_in, check_out=c_out,
                                       guests_count=g_count, selected_customer_id=customer_id)

            if c_out <= c_in:
                flash("Check-out date must be after check-in date.", "danger")
                return render_template('bookings/new.html', customers=customers, room_types=room_types,
                                       available_rooms=available_rooms, check_in=c_in, check_out=c_out,
                                       guests_count=g_count, selected_customer_id=customer_id)

            success, result = create_booking(
                customer_id=customer_id,
                room_id=room_id,
                check_in_date=c_in,
                check_out_date=c_out,
                guests_count=g_count,
                discount=discount,
                special_requests=notes,
                user_id=session.get('user_id')
            )

            if success:
                flash(f"Booking confirmed successfully! Reference: {result['booking_reference']}", "success")
                return redirect(url_for('bookings.view', id=result['booking_id']))
            else:
                flash(f"Booking creation failed: {result}", "danger")

        return render_template(
            'bookings/new.html',
            customers=customers,
            room_types=room_types,
            available_rooms=available_rooms,
            check_in=check_in,
            check_out=check_out,
            guests_count=guests_count,
            selected_type=room_type_id
        )
    finally:
        cursor.close()
        conn.close()

@bookings_bp.route('/view/<int:id>')
@login_required
def view(id):
    fin = get_booking_financial_summary(id)
    if not fin:
        flash("Booking record not found.", "danger")
        return redirect(url_for('bookings.index'))

    # Fetch payments
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM payments WHERE booking_id = %s ORDER BY payment_date DESC", (id,))
        payments = cursor.fetchall()
        return render_template('bookings/view.html', fin=fin, payments=payments)
    finally:
        cursor.close()
        conn.close()

@bookings_bp.route('/cancel/<int:id>', methods=['POST'])
@login_required
def cancel(id):
    success, message = cancel_booking(id, user_id=session.get('user_id'))
    if success:
        flash(message, "success")
    else:
        flash(f"Cancellation error: {message}", "danger")
    return redirect(url_for('bookings.view', id=id))

