"""
Reporting & Analytics Service for AVP PALACE HOTEL MANAGEMENT SYSTEM.
Generates comprehensive operational and financial metrics, tables, and CSV exports.
"""

import io
import csv
from datetime import datetime, date
from database.db import get_db_connection

def get_report_data(report_type, start_date=None, end_date=None, filter_param=None):
    """
    Executes real database queries corresponding to the selected report type.
    Returns: dict with summary, headers, rows, and accounting notes.
    """
    conn = get_db_connection()
    if not conn:
        return {"headers": [], "rows": [], "summary": {}, "notes": "Database connection unavailable."}

    cursor = conn.cursor(dictionary=True)
    try:
        # 1. ROOM INVENTORY REPORT
        if report_type == 'room_inventory':
            sql = """
                SELECT r.room_number, rt.name AS room_type, r.floor, r.capacity,
                       r.price_per_night, r.status, r.amenities
                FROM rooms r
                JOIN room_types rt ON r.room_type_id = rt.id
                ORDER BY r.floor ASC, r.room_number ASC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            headers = ["Room No", "Room Type", "Floor", "Capacity", "Nightly Rate (₹)", "Status", "Amenities"]
            summary = {
                "Total Rooms": len(rows),
                "Available": sum(1 for r in rows if r['status'] == 'Available'),
                "Occupied": sum(1 for r in rows if r['status'] == 'Occupied'),
                "Maintenance": sum(1 for r in rows if r['status'] == 'Maintenance')
            }
            notes = "Inventory list of all hotel rooms, current operational statuses, and rack prices."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 2. ROOM AVAILABILITY REPORT
        elif report_type == 'room_availability':
            sql = """
                SELECT r.room_number, rt.name AS room_type, r.floor, r.capacity,
                       r.price_per_night, r.status
                FROM rooms r
                JOIN room_types rt ON r.room_type_id = rt.id
                WHERE r.status = 'Available' AND r.is_active = TRUE
                ORDER BY r.floor ASC, r.room_number ASC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            headers = ["Room No", "Type", "Floor", "Capacity", "Rate (₹)", "Status"]
            summary = {"Available Rooms Ready For Booking": len(rows)}
            notes = "Currently clean, unassigned, operational rooms available for instant guest check-in."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 3. ROOM OCCUPANCY REPORT
        elif report_type == 'room_occupancy':
            sql = """
                SELECT r.room_number, rt.name AS room_type, b.booking_reference,
                       c.full_name AS guest_name, s.actual_check_in, b.check_out_date AS expected_checkout
                FROM rooms r
                JOIN room_types rt ON r.room_type_id = rt.id
                JOIN checkin_checkout_records s ON r.id = s.room_id AND s.status = 'Active'
                JOIN bookings b ON s.booking_id = b.id
                JOIN customers c ON s.customer_id = c.id
                ORDER BY r.room_number ASC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            cursor.execute("SELECT COUNT(*) AS total FROM rooms WHERE is_active = TRUE")
            total_rooms = cursor.fetchone()['total'] or 1
            occ_rate = round((len(rows) / total_rooms) * 100, 1)

            headers = ["Room No", "Room Type", "Booking Ref", "Guest Name", "Checked In", "Expected Departure"]
            summary = {
                "Total Rooms": total_rooms,
                "Currently Occupied": len(rows),
                "Occupancy Rate": f"{occ_rate}%"
            }
            notes = "Real-time list of in-house guests and occupied hotel inventory."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 4. BOOKINGS REPORT
        elif report_type == 'bookings':
            sql = """
                SELECT b.booking_reference, c.full_name AS customer_name, r.room_number,
                       b.check_in_date, b.check_out_date, b.num_nights, b.final_total, b.booking_status
                FROM bookings b
                JOIN customers c ON b.customer_id = c.id
                JOIN rooms r ON b.room_id = r.id
                WHERE 1=1
            """
            params = []
            if start_date:
                sql += " AND b.check_in_date >= %s"
                params.append(start_date)
            if end_date:
                sql += " AND b.check_in_date <= %s"
                params.append(end_date)
            if filter_param:
                sql += " AND b.booking_status = %s"
                params.append(filter_param)

            sql += " ORDER BY b.created_at DESC"
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
            total_val = sum(float(r['final_total']) for r in rows)

            headers = ["Booking Ref", "Customer Name", "Room", "Arrival", "Departure", "Nights", "Total (₹)", "Status"]
            summary = {
                "Total Bookings": len(rows),
                "Total Value": f"₹ {total_val:,.2f}"
            }
            notes = "Comprehensive record of all guest bookings within selected arrival dates."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 5. CANCELLATIONS REPORT
        elif report_type == 'cancellations':
            sql = """
                SELECT b.booking_reference, c.full_name AS customer_name, r.room_number,
                       b.check_in_date, b.check_out_date, b.final_total, b.updated_at AS cancelled_at
                FROM bookings b
                JOIN customers c ON b.customer_id = c.id
                JOIN rooms r ON b.room_id = r.id
                WHERE b.booking_status = 'Cancelled'
                ORDER BY b.updated_at DESC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            loss_val = sum(float(r['final_total']) for r in rows)
            headers = ["Booking Ref", "Customer Name", "Room", "Planned In", "Planned Out", "Amount (₹)", "Cancelled At"]
            summary = {"Cancelled Bookings": len(rows), "Cancelled Value": f"₹ {loss_val:,.2f}"}
            notes = "Cancelled reservations released back to room availability."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 6. PAYMENT COLLECTION REPORT
        elif report_type == 'payments':
            sql = """
                SELECT p.payment_reference, b.booking_reference, c.full_name AS customer_name,
                       p.amount, p.payment_method, p.transaction_reference, p.payment_date, p.payment_status
                FROM payments p
                JOIN bookings b ON p.booking_id = b.id
                JOIN customers c ON p.customer_id = c.id
                WHERE p.payment_status = 'Success'
            """
            params = []
            if start_date:
                sql += " AND DATE(p.payment_date) >= %s"
                params.append(start_date)
            if end_date:
                sql += " AND DATE(p.payment_date) <= %s"
                params.append(end_date)
            if filter_param:
                sql += " AND p.payment_method = %s"
                params.append(filter_param)

            sql += " ORDER BY p.payment_date DESC"
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
            total_cash = sum(float(r['amount']) for r in rows if r['payment_method'] == 'Cash')
            total_digital = sum(float(r['amount']) for r in rows if r['payment_method'] != 'Cash')
            total_collected = total_cash + total_digital

            headers = ["Receipt Ref", "Booking Ref", "Customer", "Amount (₹)", "Method", "Txn Ref", "Date & Time", "Status"]
            summary = {
                "Total Collections": f"₹ {total_collected:,.2f}",
                "Cash Collected": f"₹ {total_cash:,.2f}",
                "Digital / Cards / UPI": f"₹ {total_digital:,.2f}",
                "Transaction Count": len(rows)
            }
            notes = "Cash Accounting: Represents actual liquidity / monetary receipts collected during the period."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 7. OUTSTANDING BALANCE REPORT
        elif report_type == 'outstanding':
            sql = """
                SELECT b.booking_reference, c.full_name AS customer_name, c.phone, r.room_number,
                       s.total_billed_amount, s.total_paid_amount, s.outstanding_balance, s.status AS stay_status
                FROM checkin_checkout_records s
                JOIN bookings b ON s.booking_id = b.id
                JOIN customers c ON s.customer_id = c.id
                JOIN rooms r ON s.room_id = r.id
                WHERE s.outstanding_balance > 0
                ORDER BY s.outstanding_balance DESC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            total_due = sum(float(r['outstanding_balance']) for r in rows)

            headers = ["Booking Ref", "Guest Name", "Phone", "Room", "Total Billed (₹)", "Paid (₹)", "Due Balance (₹)", "Stay Status"]
            summary = {
                "Accounts Receivable Pending": f"₹ {total_due:,.2f}",
                "Pending Folios": len(rows)
            }
            notes = "Unsettled guest folio balances awaiting settlement at check-out or post-stay."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 8. DINING SALES REPORT
        elif report_type == 'dining_sales':
            sql = """
                SELECT d.kot_reference, r.room_number, d.order_type, d.total_amount,
                       d.order_status, d.is_billed_to_room, d.created_at
                FROM dining_orders d
                LEFT JOIN rooms r ON d.room_id = r.id
                WHERE d.order_status != 'Cancelled'
                ORDER BY d.created_at DESC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            total_sales = sum(float(r['total_amount']) for r in rows)
            billed_to_room = sum(float(r['total_amount']) for r in rows if r['is_billed_to_room'])

            headers = ["KOT Ref", "Room", "Type", "Total (₹)", "Status", "Billed to Room", "Order Timestamp"]
            summary = {
                "Total Dining Sales": f"₹ {total_sales:,.2f}",
                "Billed to Room Folio": f"₹ {billed_to_room:,.2f}",
                "Total Orders": len(rows)
            }
            notes = "F&B Kitchen and Restaurant sales summary."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # 9. HOUSEKEEPING REPORT
        elif report_type == 'housekeeping':
            sql = """
                SELECT h.id, r.room_number, h.task_type, h.priority, h.status,
                       u.full_name AS assigned_staff, h.created_at, h.completed_at
                FROM housekeeping_tasks h
                JOIN rooms r ON h.room_id = r.id
                LEFT JOIN users u ON h.assigned_staff_id = u.id
                ORDER BY h.created_at DESC
            """
            cursor.execute(sql)
            rows = cursor.fetchall()
            headers = ["Task ID", "Room No", "Task Type", "Priority", "Status", "Assigned Staff", "Created", "Completed"]
            summary = {
                "Total Tasks": len(rows),
                "Pending / In Progress": sum(1 for r in rows if r['status'] in ('Pending', 'In Progress')),
                "Completed": sum(1 for r in rows if r['status'] == 'Completed')
            }
            notes = "Housekeeping and facility cleanliness maintenance log."
            return {"headers": headers, "rows": rows, "summary": summary, "notes": notes}

        # Default fallback
        return {"headers": [], "rows": [], "summary": {}, "notes": "Select a valid report type."}

    finally:
        cursor.close()
        conn.close()

def export_to_csv(headers, rows):
    """Generates CSV string output from tabular data."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        if isinstance(row, dict):
            writer.writerow(list(row.values()))
        else:
            writer.writerow(row)
    return output.getvalue()

