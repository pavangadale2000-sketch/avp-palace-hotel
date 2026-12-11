"""
Booking Service for AVP PALACE HOTEL MANAGEMENT SYSTEM.
Handles room availability calculations, reservation conflicts,
pricing calculations, and transactional booking creation/cancellation.
"""

from datetime import datetime, date
import random
import string
from database.db import get_db_connection, query_db

def generate_booking_reference():
    """Generates a unique booking reference like AVP-2026-9481"""
    year = datetime.now().year
    digits = ''.join(random.choices(string.digits, k=4))
    return f"AVP-{year}-{digits}"

def calculate_stay_nights(check_in_date, check_out_date):
    """Calculates integer nights between check-in and check-out dates."""
    if isinstance(check_in_date, str):
        check_in_date = datetime.strptime(check_in_date, "%Y-%m-%d").date()
    if isinstance(check_out_date, str):
        check_out_date = datetime.strptime(check_out_date, "%Y-%m-%d").date()
    
    delta = (check_out_date - check_in_date).days
    return max(1, delta)

def is_room_available(room_id, check_in_date, check_out_date, exclude_booking_id=None):
    """
    Checks if a room is available for the given date range.
    Returns: (available: bool, reason: str)
    """
    conn = get_db_connection()
    if not conn:
        return False, "Database connection error"
    
    cursor = conn.cursor(dictionary=True)
    try:
        # 1. Check room status (maintenance or inactive)
        cursor.execute("SELECT id, room_number, status, is_active FROM rooms WHERE id = %s", (room_id,))
        room = cursor.fetchone()
        if not room:
            return False, "Room not found"
        if not room['is_active']:
            return False, f"Room {room['room_number']} is currently deactivated"
        if room['status'] == 'Maintenance':
            return False, f"Room {room['room_number']} is under maintenance and cannot be reserved"

        # 2. Check for conflicting active reservations
        sql = """
            SELECT id, booking_reference, check_in_date, check_out_date, booking_status
            FROM bookings
            WHERE room_id = %s
              AND booking_status IN ('Pending', 'Confirmed', 'Checked In')
              AND check_in_date < %s
              AND check_out_date > %s
        """
        params = [room_id, check_out_date, check_in_date]
        if exclude_booking_id:
            sql += " AND id != %s"
            params.append(exclude_booking_id)

        cursor.execute(sql, tuple(params))
        conflict = cursor.fetchone()
        if conflict:
            return False, f"Room {room['room_number']} already has an active reservation ({conflict['booking_reference']}) from {conflict['check_in_date']} to {conflict['check_out_date']}"

        return True, "Room is available"
    finally:
        cursor.close()
        conn.close()

def get_available_rooms(check_in_date, check_out_date, room_type_id=None, min_capacity=1):
    """
    Searches and returns all available rooms matching criteria for the requested dates.
    """
    conn = get_db_connection()
    if not conn:
        return []

    cursor = conn.cursor(dictionary=True)
    try:
        sql = """
            SELECT r.*, rt.name AS room_type_name, rt.base_price AS default_base_price, rt.image_url AS type_image
            FROM rooms r
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE r.is_active = TRUE
              AND r.status != 'Maintenance'
              AND r.capacity >= %s
              AND r.id NOT IN (
                  SELECT b.room_id
                  FROM bookings b
                  WHERE b.booking_status IN ('Pending', 'Confirmed', 'Checked In')
                    AND b.check_in_date < %s
                    AND b.check_out_date > %s
              )
        """
        params = [min_capacity, check_out_date, check_in_date]
        if room_type_id:
            sql += " AND r.room_type_id = %s"
            params.append(room_type_id)

        sql += " ORDER BY r.floor ASC, r.room_number ASC"
        cursor.execute(sql, tuple(params))
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

def create_booking(customer_id, room_id, check_in_date, check_out_date, guests_count,
                   discount=0.00, special_requests=None, user_id=None):
    """
    Atomically creates a new booking with concurrency protection and validation.
    Returns: (success: bool, data_or_error)
    """
    conn = get_db_connection()
    if not conn:
        return False, "Could not establish database connection."

    cursor = conn.cursor(dictionary=True)
    try:
        # Start transaction with row locking on the room
        cursor.execute("SELECT id, room_number, price_per_night, capacity, status, is_active FROM rooms WHERE id = %s FOR UPDATE", (room_id,))
        room = cursor.fetchone()
        if not room:
            conn.rollback()
            return False, "Selected room does not exist."

        if not room['is_active']:
            conn.rollback()
            return False, f"Room {room['room_number']} is inactive."

        if room['status'] == 'Maintenance':
            conn.rollback()
            return False, f"Room {room['room_number']} is currently under maintenance."

        if int(guests_count) > int(room['capacity']):
            conn.rollback()
            return False, f"Guest count ({guests_count}) exceeds room capacity ({room['capacity']})."

        # Check overlapping bookings with FOR UPDATE lock
        conflict_query = """
            SELECT id, booking_reference FROM bookings
            WHERE room_id = %s
              AND booking_status IN ('Pending', 'Confirmed', 'Checked In')
              AND check_in_date < %s
              AND check_out_date > %s
            FOR UPDATE
        """
        cursor.execute(conflict_query, (room_id, check_out_date, check_in_date))
        if cursor.fetchone():
            conn.rollback()
            return False, f"Room {room['room_number']} was just reserved for these dates by another request. Please choose another room."

        # Pricing calculation
        nights = calculate_stay_nights(check_in_date, check_out_date)
        nightly_rate = float(room['price_per_night'])
        room_subtotal = round(nightly_rate * nights, 2)
        discount_val = max(0.0, float(discount or 0.0))
        final_total = max(0.0, round(room_subtotal - discount_val, 2))

        # Unique reference generator with collision check
        ref = None
        for _ in range(5):
            candidate_ref = generate_booking_reference()
            cursor.execute("SELECT id FROM bookings WHERE booking_reference = %s", (candidate_ref,))
            if not cursor.fetchone():
                ref = candidate_ref
                break
        if not ref:
            ref = f"AVP-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        insert_sql = """
            INSERT INTO bookings (
                booking_reference, customer_id, room_id, check_in_date, check_out_date,
                guests_count, num_nights, nightly_rate, room_subtotal, additional_charges,
                discount, final_total, booking_status, special_requests, created_by_user_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0.00, %s, %s, 'Confirmed', %s, %s)
        """
        cursor.execute(insert_sql, (
            ref, customer_id, room_id, check_in_date, check_out_date,
            guests_count, nights, nightly_rate, room_subtotal, discount_val,
            final_total, special_requests, user_id
        ))
        booking_id = cursor.lastrowid

        # Update room status to Booked if checking in today or tomorrow
        today_date = date.today()
        c_in = datetime.strptime(str(check_in_date), "%Y-%m-%d").date() if isinstance(check_in_date, str) else check_in_date
        if c_in <= today_date and room['status'] == 'Available':
            cursor.execute("UPDATE rooms SET status = 'Booked' WHERE id = %s", (room_id,))

        conn.commit()
        return True, {"booking_id": booking_id, "booking_reference": ref, "final_total": final_total}

    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        cursor.close()
        conn.close()

def cancel_booking(booking_id, user_id=None, reason=None):
    """
    Cancels an active booking, updating status and room availability.
    """
    conn = get_db_connection()
    if not conn:
        return False, "Database connection error"

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, room_id, booking_status FROM bookings WHERE id = %s FOR UPDATE", (booking_id,))
        b = cursor.fetchone()
        if not b:
            conn.rollback()
            return False, "Booking not found"

        if b['booking_status'] in ('Checked In', 'Checked Out', 'Cancelled'):
            conn.rollback()
            return False, f"Cannot cancel booking with status '{b['booking_status']}'"

        cursor.execute("UPDATE bookings SET booking_status = 'Cancelled' WHERE id = %s", (booking_id,))
        
        # Free up room if no other active reservation is occupying or booking it today
        cursor.execute("""
            SELECT id FROM bookings
            WHERE room_id = %s
              AND booking_status IN ('Checked In', 'Confirmed')
              AND check_in_date <= CURRENT_DATE()
              AND check_out_date >= CURRENT_DATE()
        """, (b['room_id'],))
        if not cursor.fetchone():
            cursor.execute("UPDATE rooms SET status = 'Available' WHERE id = %s AND status = 'Booked'", (b['room_id'],))

        conn.commit()
        return True, "Booking cancelled successfully"
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        cursor.close()
        conn.close()

