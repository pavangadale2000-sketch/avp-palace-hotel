"""
Payment Service for AVP PALACE HOTEL MANAGEMENT SYSTEM.
Handles transactional payment recording, receipt generation,
and outstanding balance reconciliation.
"""

from datetime import datetime
import random
import string
from database.db import get_db_connection

def generate_payment_reference():
    """Generates unique payment receipt reference like PAY-2026-8712"""
    year = datetime.now().year
    digits = ''.join(random.choices(string.digits, k=4))
    return f"PAY-{year}-{digits}"

def get_booking_financial_summary(booking_id):
    """
    Returns the comprehensive financial summary for a booking:
    - Billed room charges
    - Dining charges billed to room
    - Additional charges / discounts
    - Total amount billed
    - Total payments received
    - Current outstanding balance
    """
    conn = get_db_connection()
    if not conn:
        return None

    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Booking details
        cursor.execute("""
            SELECT b.*, c.full_name AS customer_name, c.email AS customer_email,
                   c.phone AS customer_phone, r.room_number, rt.name AS room_type_name
            FROM bookings b
            JOIN customers c ON b.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE b.id = %s
        """, (booking_id,))
        booking = cursor.fetchone()
        if not booking:
            return None

        # 2. Stay record if checked in / out
        cursor.execute("SELECT * FROM checkin_checkout_records WHERE booking_id = %s", (booking_id,))
        stay = cursor.fetchone()

        # 3. Dining charges billed to this room / booking
        cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0.0) AS total_dining
            FROM dining_orders
            WHERE (booking_id = %s OR room_id = %s)
              AND is_billed_to_room = TRUE
              AND order_status != 'Cancelled'
        """, (booking_id, booking['room_id']))
        dining_res = cursor.fetchone()
        total_dining = float(dining_res['total_dining'] or 0.0)

        # 4. Total payments received
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0.0) AS total_paid
            FROM payments
            WHERE booking_id = %s AND payment_status = 'Success'
        """, (booking_id,))
        paid_res = cursor.fetchone()
        total_paid = float(paid_res['total_paid'] or 0.0)

        # Calculations
        base_room_charge = float(booking['room_subtotal'])
        discount = float(booking['discount'] or 0.0)
        extra_charges = float(booking['additional_charges'] or 0.0)
        
        total_billed = round(base_room_charge + extra_charges + total_dining - discount, 2)
        outstanding = max(0.0, round(total_billed - total_paid, 2))

        return {
            "booking": booking,
            "stay": stay,
            "base_room_charge": base_room_charge,
            "extra_charges": extra_charges,
            "total_dining": total_dining,
            "discount": discount,
            "total_billed": total_billed,
            "total_paid": total_paid,
            "outstanding_balance": outstanding
        }
    finally:
        cursor.close()
        conn.close()

def record_payment(booking_id, amount, payment_method, transaction_reference=None,
                   notes=None, user_id=None):
    """
    Atomically records a payment and updates the stay ledger if applicable.
    Returns: (success: bool, data_or_error)
    """
    if float(amount) <= 0:
        return False, "Payment amount must be greater than zero."

    conn = get_db_connection()
    if not conn:
        return False, "Database connection error."

    cursor = conn.cursor(dictionary=True)
    try:
        # Verify booking
        cursor.execute("SELECT id, customer_id, final_total, booking_status FROM bookings WHERE id = %s FOR UPDATE", (booking_id,))
        b = cursor.fetchone()
        if not b:
            conn.rollback()
            return False, "Booking not found."

        if b['booking_status'] == 'Cancelled':
            conn.rollback()
            return False, "Cannot record payment on a cancelled reservation."

        # Unique payment reference
        pref = None
        for _ in range(5):
            candidate = generate_payment_reference()
            cursor.execute("SELECT id FROM payments WHERE payment_reference = %s", (candidate,))
            if not cursor.fetchone():
                pref = candidate
                break
        if not pref:
            pref = f"PAY-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        # Insert payment record
        cursor.execute("""
            INSERT INTO payments (
                payment_reference, booking_id, customer_id, amount, payment_method,
                transaction_reference, payment_status, received_by_user_id, notes
            ) VALUES (%s, %s, %s, %s, %s, %s, 'Success', %s, %s)
        """, (pref, booking_id, b['customer_id'], amount, payment_method, transaction_reference, user_id, notes))
        payment_id = cursor.lastrowid

        # Update stay record if active
        cursor.execute("SELECT id, total_billed_amount, total_paid_amount FROM checkin_checkout_records WHERE booking_id = %s FOR UPDATE", (booking_id,))
        stay = cursor.fetchone()
        if stay:
            new_paid = float(stay['total_paid_amount']) + float(amount)
            new_balance = max(0.0, float(stay['total_billed_amount']) - new_paid)
            cursor.execute("""
                UPDATE checkin_checkout_records
                SET total_paid_amount = %s, outstanding_balance = %s
                WHERE id = %s
            """, (new_paid, new_balance, stay['id']))

        conn.commit()
        return True, {"payment_id": payment_id, "payment_reference": pref, "amount": float(amount)}

    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        cursor.close()
        conn.close()

