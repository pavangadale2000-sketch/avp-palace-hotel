from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime
from database.db import get_db_connection
from routes.auth import login_required
from services.payment_service import record_payment, get_booking_financial_summary
from config import Config

payments_bp = Blueprint('payments', __name__, url_prefix='/payments')

@payments_bp.route('/')
@login_required
def index():
    method_filter = request.args.get('method', '').strip()
    search = request.args.get('search', '').strip()
    start_date = request.args.get('start_date', '').strip()
    end_date = request.args.get('end_date', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('payments/index.html', payments=[])

    cursor = conn.cursor(dictionary=True)
    try:
        sql = """
            SELECT p.*, b.booking_reference, c.full_name AS customer_name,
                   r.room_number, u.full_name AS received_by_name
            FROM payments p
            JOIN bookings b ON p.booking_id = b.id
            JOIN customers c ON p.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            LEFT JOIN users u ON p.received_by_user_id = u.id
            WHERE 1=1
        """
        params = []

        if method_filter:
            sql += " AND p.payment_method = %s"
            params.append(method_filter)

        if search:
            sql += " AND (p.payment_reference LIKE %s OR b.booking_reference LIKE %s OR c.full_name LIKE %s)"
            wildcard = f"%{search}%"
            params.extend([wildcard, wildcard, wildcard])

        if start_date:
            sql += " AND DATE(p.payment_date) >= %s"
            params.append(start_date)

        if end_date:
            sql += " AND DATE(p.payment_date) <= %s"
            params.append(end_date)

        sql += " ORDER BY p.payment_date DESC"
        cursor.execute(sql, tuple(params))
        payments = cursor.fetchall()

        # Summary figures
        total_collected = sum(float(p['amount']) for p in payments if p['payment_status'] == 'Success')

        return render_template('payments/index.html', payments=payments, total_collected=total_collected,
                               method_filter=method_filter, search=search, start_date=start_date, end_date=end_date)
    finally:
        cursor.close()
        conn.close()

@payments_bp.route('/record', methods=['GET', 'POST'])
@login_required
def record():
    booking_id = request.args.get('booking_id')
    fin = None
    if booking_id:
        fin = get_booking_financial_summary(booking_id)

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Fetch active or confirmed bookings for dropdown
        cursor.execute("""
            SELECT b.id, b.booking_reference, c.full_name AS customer_name, r.room_number
            FROM bookings b
            JOIN customers c ON b.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            WHERE b.booking_status IN ('Confirmed', 'Checked In')
            ORDER BY b.created_at DESC
        """)
        active_bookings = cursor.fetchall()

        if request.method == 'POST':
            b_id = request.form.get('booking_id')
            amount = request.form.get('amount')
            method = request.form.get('payment_method', 'Cash')
            txn_ref = request.form.get('transaction_reference', '').strip()
            notes = request.form.get('notes', '').strip()

            if not b_id or not amount:
                flash("Please select a booking and enter a valid payment amount.", "danger")
                return render_template('payments/record.html', active_bookings=active_bookings, fin=fin)

            success, result = record_payment(
                booking_id=b_id,
                amount=amount,
                payment_method=method,
                transaction_reference=txn_ref,
                notes=notes,
                user_id=session.get('user_id')
            )

            if success:
                flash(f"Payment of ₹{float(amount):,.2f} recorded successfully. Receipt Ref: {result['payment_reference']}", "success")
                return redirect(url_for('payments.receipt', id=result['payment_id']))
            else:
                flash(f"Payment failed: {result}", "danger")

        return render_template('payments/record.html', active_bookings=active_bookings, fin=fin, selected_booking_id=booking_id)
    finally:
        cursor.close()
        conn.close()

@payments_bp.route('/receipt/<int:id>')
@login_required
def receipt(id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('payments.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT p.*, b.booking_reference, b.check_in_date, b.check_out_date,
                   c.full_name AS customer_name, c.email AS customer_email, c.phone AS customer_phone,
                   r.room_number, rt.name AS room_type_name,
                   u.full_name AS received_by_name
            FROM payments p
            JOIN bookings b ON p.booking_id = b.id
            JOIN customers c ON p.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            LEFT JOIN users u ON p.received_by_user_id = u.id
            WHERE p.id = %s
        """, (id,))
        payment = cursor.fetchone()

        if not payment:
            flash("Receipt not found.", "danger")
            return redirect(url_for('payments.index'))

        return render_template('payments/receipt.html', payment=payment, config=Config)
    finally:
        cursor.close()
        conn.close()

