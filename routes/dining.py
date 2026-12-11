from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime
import random
import string
from database.db import get_db_connection
from routes.auth import login_required
from config import Config

dining_bp = Blueprint('dining', __name__, url_prefix='/dining')

def generate_kot_reference():
    year = datetime.now().year
    digits = ''.join(random.choices(string.digits, k=4))
    return f"KOT-{year}-{digits}"

@dining_bp.route('/')
@login_required
def index():
    status_filter = request.args.get('status', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('dining/index.html', orders=[], stats={})

    cursor = conn.cursor(dictionary=True)
    try:
        # Active orders / KOT
        sql = """
            SELECT d.*, r.room_number, c.full_name AS customer_name, u.full_name AS created_by_name
            FROM dining_orders d
            LEFT JOIN rooms r ON d.room_id = r.id
            LEFT JOIN customers c ON d.customer_id = c.id
            LEFT JOIN users u ON d.created_by_user_id = u.id
            WHERE 1=1
        """
        params = []
        if status_filter:
            sql += " AND d.order_status = %s"
            params.append(status_filter)

        sql += " ORDER BY d.created_at DESC"
        cursor.execute(sql, tuple(params))
        orders = cursor.fetchall()

        # For each order, fetch items summary
        for o in orders:
            cursor.execute("SELECT item_name_snapshot, quantity, unit_price_snapshot, item_total FROM dining_order_items WHERE order_id = %s", (o['id'],))
            order_items = cursor.fetchall()
            o['order_items'] = order_items
            o['items'] = order_items

        # Summary counts
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_orders,
                COALESCE(SUM(CASE WHEN order_status = 'New' THEN 1 ELSE 0 END), 0) AS new_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Preparing' THEN 1 ELSE 0 END), 0) AS preparing_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Ready' THEN 1 ELSE 0 END), 0) AS ready_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Served' THEN 1 ELSE 0 END), 0) AS served_orders
            FROM dining_orders
        """)
        stats = cursor.fetchone() or {}

        return render_template('dining/index.html', orders=orders, stats=stats, status_filter=status_filter)
    finally:
        cursor.close()
        conn.close()

@dining_bp.route('/order/new', methods=['GET', 'POST'])
@login_required
def new_order():
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('dining.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        # Fetch active occupied rooms with customer
        cursor.execute("""
            SELECT s.room_id, r.room_number, s.booking_id, s.customer_id, c.full_name AS customer_name
            FROM checkin_checkout_records s
            JOIN rooms r ON s.room_id = r.id
            JOIN customers c ON s.customer_id = c.id
            WHERE s.status = 'Active'
            ORDER BY r.room_number ASC
        """)
        active_rooms = cursor.fetchall()

        # Fetch menu items grouped by category
        cursor.execute("""
            SELECT m.*, c.name AS category_name
            FROM menu_items m
            JOIN menu_categories c ON m.category_id = c.id
            WHERE m.is_available = TRUE
            ORDER BY c.name ASC, m.item_name ASC
        """)
        menu_items = cursor.fetchall()

        if request.method == 'POST':
            room_stay_id = request.form.get('room_stay_id')
            order_type = request.form.get('order_type', 'Room Service')
            bill_to_room = bool(request.form.get('is_billed_to_room'))
            staff_id = session.get('user_id')

            # Parse selected items and quantities
            # Form fields: item_qty_<id>
            selected_items = []
            order_total = 0.0

            for m in menu_items:
                qty_val = request.form.get(f"item_qty_{m['id']}", '0').strip()
                if qty_val.isdigit() and int(qty_val) > 0:
                    qty = int(qty_val)
                    item_total = round(float(m['price']) * qty, 2)
                    order_total += item_total
                    selected_items.append({
                        "menu_item_id": m['id'],
                        "name": m['item_name'],
                        "price": float(m['price']),
                        "quantity": qty,
                        "total": item_total
                    })

            if not selected_items:
                flash("Please select at least one menu item with quantity greater than zero.", "danger")
                return render_template('dining/order.html', active_rooms=active_rooms, menu_items=menu_items)

            # Determine room and customer
            room_id = None
            booking_id = None
            customer_id = None

            if room_stay_id:
                for ar in active_rooms:
                    if str(ar['room_id']) == str(room_stay_id):
                        room_id = ar['room_id']
                        booking_id = ar['booking_id']
                        customer_id = ar['customer_id']
                        break

            kot_ref = generate_kot_reference()

            # Insert order
            cursor.execute("""
                INSERT INTO dining_orders (
                    kot_reference, room_id, booking_id, customer_id, order_type,
                    total_amount, order_status, is_billed_to_room, created_by_user_id
                ) VALUES (%s, %s, %s, %s, %s, %s, 'New', %s, %s)
            """, (kot_ref, room_id, booking_id, customer_id, order_type, order_total, bill_to_room, staff_id))
            order_id = cursor.lastrowid

            # Insert order items
            for itm in selected_items:
                cursor.execute("""
                    INSERT INTO dining_order_items (
                        order_id, menu_item_id, item_name_snapshot, unit_price_snapshot, quantity, item_total
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                """, (order_id, itm['menu_item_id'], itm['name'], itm['price'], itm['quantity'], itm['total']))

            # If billed to room, update stay total_billed_amount
            if bill_to_room and booking_id:
                cursor.execute("""
                    UPDATE checkin_checkout_records
                    SET total_billed_amount = total_billed_amount + %s,
                        outstanding_balance = outstanding_balance + %s
                    WHERE booking_id = %s AND status = 'Active'
                """, (order_total, order_total, booking_id))

            conn.commit()
            flash(f"Order created successfully! KOT Reference: {kot_ref}", "success")
            return redirect(url_for('dining.kot_view', id=order_id))

        return render_template('dining/order.html', active_rooms=active_rooms, menu_items=menu_items)
    finally:
        cursor.close()
        conn.close()

@dining_bp.route('/kot/<int:id>')
@login_required
def kot_view(id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('dining.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT d.*, r.room_number, c.full_name AS customer_name, u.full_name AS server_name
            FROM dining_orders d
            LEFT JOIN rooms r ON d.room_id = r.id
            LEFT JOIN customers c ON d.customer_id = c.id
            LEFT JOIN users u ON d.created_by_user_id = u.id
            WHERE d.id = %s
        """, (id,))
        order = cursor.fetchone()

        if not order:
            flash("KOT order not found.", "danger")
            return redirect(url_for('dining.index'))

        cursor.execute("SELECT * FROM dining_order_items WHERE order_id = %s", (id,))
        items = cursor.fetchall()

        return render_template('dining/kot.html', order=order, items=items, config=Config)
    finally:
        cursor.close()
        conn.close()

@dining_bp.route('/status/<int:id>', methods=['POST'])
@login_required
def update_status(id):
    new_status = request.form.get('status')
    valid_statuses = ('New', 'Preparing', 'Ready', 'Served', 'Cancelled')

    if new_status not in valid_statuses:
        flash("Invalid order status.", "danger")
        return redirect(url_for('dining.index'))

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('dining.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("UPDATE dining_orders SET order_status = %s WHERE id = %s", (new_status, id))
        conn.commit()
        flash(f"Order #{id} status updated to '{new_status}'.", "info")
        return redirect(url_for('dining.index'))
    finally:
        cursor.close()
        conn.close()

@dining_bp.route('/menu', methods=['GET', 'POST'])
@login_required
def menu():
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('dining.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM menu_categories ORDER BY name ASC")
        categories = cursor.fetchall()

        if request.method == 'POST':
            item_name = request.form.get('item_name', '').strip()
            category_id = request.form.get('category_id')
            price = request.form.get('price')
            desc = request.form.get('description', '').strip()

            if not item_name or not category_id or not price:
                flash("Item name, category, and price are required.", "danger")
            else:
                cursor.execute("""
                    INSERT INTO menu_items (category_id, item_name, price, description, is_available)
                    VALUES (%s, %s, %s, %s, TRUE)
                """, (category_id, item_name, price, desc))
                conn.commit()
                flash(f"Menu item '{item_name}' added successfully.", "success")
            return redirect(url_for('dining.menu'))

        cursor.execute("""
            SELECT m.*, c.name AS category_name
            FROM menu_items m
            JOIN menu_categories c ON m.category_id = c.id
            ORDER BY c.name ASC, m.item_name ASC
        """)
        items = cursor.fetchall()

        return render_template('dining/menu.html', items=items, categories=categories)
    finally:
        cursor.close()
        conn.close()

