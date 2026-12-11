from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime, date
from database.db import get_db_connection
from routes.auth import login_required
from services.payment_service import get_booking_financial_summary, record_payment

checkin_checkout_bp = Blueprint('checkin_checkout', __name__, url_prefix='/checkin-checkout')

@checkin_checkout_bp.route('/')
@login_required
def index():
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('checkin_checkout/index.html', arrivals=[], checked_in=[])

    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Expected Arrivals (Confirmed bookings scheduled for today or earlier)
        cursor.execute("""
            SELECT b.id, b.booking_reference, b.check_in_date, b.check_out_date,
                   b.guests_count, b.num_nights, b.final_total, b.booking_status,
                   c.id AS customer_id, c.full_name AS customer_name, c.phone AS customer_phone,
                   r.id AS room_id, r.room_number, r.status AS room_status, rt.name AS room_type_name
            FROM bookings b
            JOIN customers c ON b.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE b.booking_status = 'Confirmed'
              AND b.check_in_date <= CURRENT_DATE()
            ORDER BY b.check_in_date ASC, b.id ASC
        """)
        arrivals = cursor.fetchall()

        # 2. Currently Checked-in Guests
        cursor.execute("""
            SELECT s.id AS stay_id, s.actual_check_in, s.total_billed_amount,
                   s.total_paid_amount, s.outstanding_balance,
                   b.id AS booking_id, b.booking_reference, b.check_in_date, b.check_out_date,
                   c.full_name AS customer_name, c.phone AS customer_phone,
                   r.id AS room_id, r.room_number, rt.name AS room_type_name
            FROM checkin_checkout_records s
            JOIN bookings b ON s.booking_id = b.id
            JOIN customers c ON s.customer_id = c.id
            JOIN rooms r ON s.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE s.status = 'Active'
            ORDER BY b.check_out_date ASC, r.room_number ASC
        """)
        checked_in = cursor.fetchall()

        return render_template('checkin_checkout/index.html', arrivals=arrivals, checked_in=checked_in)
    finally:
        cursor.close()
        conn.close()

@checkin_checkout_bp.route('/checkin/<int:booking_id>', methods=['POST'])
@login_required
def perform_checkin(booking_id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('checkin_checkout.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        # Lock booking and room
        cursor.execute("""
            SELECT b.*, r.id AS room_id, r.room_number, r.status AS room_status
            FROM bookings b
            JOIN rooms r ON b.room_id = r.id
            WHERE b.id = %s FOR UPDATE
        """, (booking_id,))
        b = cursor.fetchone()

        if not b:
            conn.rollback()
            flash("Booking not found.", "danger")
            return redirect(url_for('checkin_checkout.index'))

        if b['booking_status'] != 'Confirmed':
            conn.rollback()
            flash(f"Cannot check in booking with status '{b['booking_status']}'.", "danger")
            return redirect(url_for('checkin_checkout.index'))

        # Check if stay record already exists
        cursor.execute("SELECT id FROM checkin_checkout_records WHERE booking_id = %s", (booking_id,))
        if cursor.fetchone():
            conn.rollback()
            flash("Stay record already exists for this booking.", "warning")
            return redirect(url_for('checkin_checkout.index'))

        # Calculate already paid amount on booking
        cursor.execute("SELECT COALESCE(SUM(amount), 0.0) AS paid FROM payments WHERE booking_id = %s AND payment_status = 'Success'", (booking_id,))
        paid_res = cursor.fetchone()
        already_paid = float(paid_res['paid'] or 0.0)
        total_billed = float(b['final_total'])
        balance = max(0.0, total_billed - already_paid)

        # Create Stay Record
        now = datetime.now()
        staff_id = session.get('user_id')
        cursor.execute("""
            INSERT INTO checkin_checkout_records (
                booking_id, room_id, customer_id, actual_check_in,
                checked_in_by_user_id, total_billed_amount, total_paid_amount,
                outstanding_balance, status, notes
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Active', %s)
        """, (booking_id, b['room_id'], b['customer_id'], now, staff_id, total_billed, already_paid, balance, "Check-in completed."))

        # Update booking status to Checked In
        cursor.execute("UPDATE bookings SET booking_status = 'Checked In' WHERE id = %s", (booking_id,))

        # Update room status to Occupied
        cursor.execute("UPDATE rooms SET status = 'Occupied' WHERE id = %s", (b['room_id'],))

        conn.commit()
        flash(f"Guest checked in successfully to Room {b['room_number']}!", "success")
        return redirect(url_for('checkin_checkout.index'))

    except Exception as e:
        conn.rollback()
        flash(f"Check-in error: {e}", "danger")
        return redirect(url_for('checkin_checkout.index'))
    finally:
        cursor.close()
        conn.close()

@checkin_checkout_bp.route('/checkout/<int:booking_id>', methods=['GET', 'POST'])
@login_required
def perform_checkout(booking_id):
    fin = get_booking_financial_summary(booking_id)
    if not fin or not fin.get('stay') or fin['stay']['status'] != 'Active':
        flash("Active stay record not found for check-out.", "danger")
        return redirect(url_for('checkin_checkout.index'))

    if request.method == 'POST':
        settle_payment = request.form.get('settle_payment')
        payment_method = request.form.get('payment_method', 'Cash')
        payment_amount = float(request.form.get('payment_amount', 0.0) or 0.0)
        txn_ref = request.form.get('transaction_reference', '').strip()
        staff_id = session.get('user_id')

        # If outstanding balance exists, process payment if provided
        if fin['outstanding_balance'] > 0 and payment_amount > 0:
            pay_success, pay_res = record_payment(
                booking_id=booking_id,
                amount=payment_amount,
                payment_method=payment_method,
                transaction_reference=txn_ref,
                notes="Check-out balance settlement",
                user_id=staff_id
            )
            if not pay_success:
                flash(f"Payment error during settlement: {pay_res}", "danger")
                return render_template('checkin_checkout/checkout_bill.html', fin=fin)

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return redirect(url_for('checkin_checkout.index'))

        cursor = conn.cursor(dictionary=True)
        try:
            # Finalize stay record
            now = datetime.now()
            cursor.execute("""
                UPDATE checkin_checkout_records
                SET actual_check_out = %s, checked_out_by_user_id = %s, status = 'Completed'
                WHERE booking_id = %s
            """, (now, staff_id, booking_id))

            # Update booking to Checked Out
            cursor.execute("UPDATE bookings SET booking_status = 'Checked Out' WHERE id = %s", (booking_id,))

            # Update room status to Maintenance / cleaning required
            room_id = fin['booking']['room_id']
            cursor.execute("UPDATE rooms SET status = 'Maintenance' WHERE id = %s", (room_id,))

            # Create Housekeeping Cleaning Task for the vacated room!
            cursor.execute("""
                INSERT INTO housekeeping_tasks (room_id, assigned_staff_id, task_type, task_description, priority, status)
                VALUES (%s, %s, 'Cleaning', %s, 'High', 'Pending')
            """, (room_id, staff_id, f"Turnover sanitization and cleaning after check-out for Room {fin['booking']['room_number']}."))

            conn.commit()
            flash(f"Check-out finalized for Room {fin['booking']['room_number']}. Housekeeping cleaning task created.", "success")
            return redirect(url_for('checkin_checkout.index'))
        except Exception as e:
            conn.rollback()
            flash(f"Error finalizing check-out: {e}", "danger")
            return redirect(url_for('checkin_checkout.index'))
        finally:
            cursor.close()
            conn.close()

    return render_template('checkin_checkout/checkout_bill.html', fin=fin)

