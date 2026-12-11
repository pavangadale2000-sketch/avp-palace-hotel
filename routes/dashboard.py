from flask import Blueprint, render_template, redirect, url_for, session
from datetime import datetime, date, timedelta
import json
from database.db import get_db_connection
from routes.auth import login_required

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
def root():
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))
    return redirect(url_for('auth.login'))

@dashboard_bp.route('/dashboard')
@login_required
def index():
    conn = get_db_connection()
    if not conn:
        stats = {
            "total_rooms": 0, "available_rooms": 0, "booked_rooms": 0,
            "occupied_rooms": 0, "maintenance_rooms": 0, "total_customers": 0,
            "total_bookings": 0, "active_bookings": 0, "today_checkins": 0,
            "today_checkouts": 0, "today_revenue": 0.0, "month_revenue": 0.0
        }
        return render_template('dashboard.html', stats=stats, recent_bookings=[],
                               today_arrivals=[], today_departures=[], recent_payments=[],
                               chart_months="[]", chart_revenue="[]")

    cursor = conn.cursor(dictionary=True)
    today = date.today()

    try:
        # 1. Room Status Counts
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_rooms,
                SUM(CASE WHEN status = 'Available' THEN 1 ELSE 0 END) AS available_rooms,
                SUM(CASE WHEN status = 'Booked' THEN 1 ELSE 0 END) AS booked_rooms,
                SUM(CASE WHEN status = 'Occupied' THEN 1 ELSE 0 END) AS occupied_rooms,
                SUM(CASE WHEN status = 'Maintenance' THEN 1 ELSE 0 END) AS maintenance_rooms
            FROM rooms WHERE is_active = TRUE
        """)
        room_counts = cursor.fetchone() or {}

        # 2. Customer Count
        cursor.execute("SELECT COUNT(*) AS total_customers FROM customers WHERE status = 'Active'")
        cust_row = cursor.fetchone() or {}

        # 3. Booking Counts
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_bookings,
                SUM(CASE WHEN booking_status IN ('Confirmed', 'Checked In') THEN 1 ELSE 0 END) AS active_bookings,
                SUM(CASE WHEN check_in_date = CURRENT_DATE() AND booking_status = 'Confirmed' THEN 1 ELSE 0 END) AS today_checkins,
                SUM(CASE WHEN check_out_date = CURRENT_DATE() AND booking_status = 'Checked In' THEN 1 ELSE 0 END) AS today_checkouts
            FROM bookings
        """)
        booking_counts = cursor.fetchone() or {}

        # 4. Revenue Today & This Month
        cursor.execute("""
            SELECT 
                COALESCE(SUM(CASE WHEN DATE(payment_date) = CURRENT_DATE() THEN amount ELSE 0 END), 0.0) AS today_revenue,
                COALESCE(SUM(CASE WHEN MONTH(payment_date) = MONTH(CURRENT_DATE()) AND YEAR(payment_date) = YEAR(CURRENT_DATE()) THEN amount ELSE 0 END), 0.0) AS month_revenue
            FROM payments WHERE payment_status = 'Success'
        """)
        rev_counts = cursor.fetchone() or {}

        stats = {
            "total_rooms": room_counts.get('total_rooms', 0) or 0,
            "available_rooms": room_counts.get('available_rooms', 0) or 0,
            "booked_rooms": room_counts.get('booked_rooms', 0) or 0,
            "occupied_rooms": room_counts.get('occupied_rooms', 0) or 0,
            "maintenance_rooms": room_counts.get('maintenance_rooms', 0) or 0,
            "total_customers": cust_row.get('total_customers', 0) or 0,
            "total_bookings": booking_counts.get('total_bookings', 0) or 0,
            "active_bookings": booking_counts.get('active_bookings', 0) or 0,
            "today_checkins": booking_counts.get('today_checkins', 0) or 0,
            "today_checkouts": booking_counts.get('today_checkouts', 0) or 0,
            "today_revenue": float(rev_counts.get('today_revenue', 0.0) or 0.0),
            "month_revenue": float(rev_counts.get('month_revenue', 0.0) or 0.0)
        }

        # 5. Recent Bookings (Limit 6)
        cursor.execute("""
            SELECT b.id, b.booking_reference, b.check_in_date, b.check_out_date,
                   b.final_total, b.booking_status, c.full_name AS customer_name,
                   r.room_number, rt.name AS room_type_name
            FROM bookings b
            JOIN customers c ON b.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            ORDER BY b.created_at DESC LIMIT 6
        """)
        recent_bookings = cursor.fetchall()

        # 6. Today's Arrivals
        cursor.execute("""
            SELECT b.id, b.booking_reference, b.guests_count, b.final_total,
                   c.full_name AS customer_name, c.phone AS customer_phone,
                   r.room_number, rt.name AS room_type_name
            FROM bookings b
            JOIN customers c ON b.customer_id = c.id
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE b.check_in_date = CURRENT_DATE() AND b.booking_status = 'Confirmed'
            ORDER BY b.id ASC LIMIT 5
        """)
        today_arrivals = cursor.fetchall()

        # 7. Today's Departures
        cursor.execute("""
            SELECT b.id, b.booking_reference, s.actual_check_in, s.outstanding_balance,
                   c.full_name AS customer_name, r.room_number
            FROM checkin_checkout_records s
            JOIN bookings b ON s.booking_id = b.id
            JOIN customers c ON s.customer_id = c.id
            JOIN rooms r ON s.room_id = r.id
            WHERE s.status = 'Active' AND b.check_out_date <= CURRENT_DATE()
            ORDER BY r.room_number ASC LIMIT 5
        """)
        today_departures = cursor.fetchall()

        # 8. Recent Payments
        cursor.execute("""
            SELECT p.payment_reference, p.amount, p.payment_method, p.payment_date,
                   b.booking_reference, c.full_name AS customer_name
            FROM payments p
            JOIN bookings b ON p.booking_id = b.id
            JOIN customers c ON p.customer_id = c.id
            WHERE p.payment_status = 'Success'
            ORDER BY p.payment_date DESC LIMIT 5
        """)
        recent_payments = cursor.fetchall()

        # 9. Past 6 Months Revenue Data for Chart
        cursor.execute("""
            SELECT 
                DATE_FORMAT(payment_date, '%b %Y') AS month_label,
                SUM(amount) AS monthly_sum,
                YEAR(payment_date) AS yr,
                MONTH(payment_date) AS mo
            FROM payments
            WHERE payment_status = 'Success'
              AND payment_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 6 MONTH)
            GROUP BY yr, mo, month_label
            ORDER BY yr ASC, mo ASC
        """)
        chart_rows = cursor.fetchall()

        chart_months = [r['month_label'] for r in chart_rows]
        chart_revenue = [float(r['monthly_sum']) for r in chart_rows]

        # If empty, supply placeholder months with 0
        if not chart_months:
            curr = datetime.now()
            for i in range(5, -1, -1):
                past_mo = curr - timedelta(days=i*30)
                chart_months.append(past_mo.strftime('%b %Y'))
                chart_revenue.append(0.0)

        return render_template(
            'dashboard.html',
            stats=stats,
            recent_bookings=recent_bookings,
            today_arrivals=today_arrivals,
            today_departures=today_departures,
            recent_payments=recent_payments,
            chart_months=json.dumps(chart_months),
            chart_revenue=json.dumps(chart_revenue)
        )
    finally:
        cursor.close()
        conn.close()

