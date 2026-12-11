from flask import Blueprint, render_template, request, redirect, url_for, flash
from database.db import get_db_connection
from routes.auth import login_required, roles_required

customers_bp = Blueprint('customers', __name__, url_prefix='/customers')

@customers_bp.route('/')
@login_required
def index():
    search = request.args.get('search', '').strip()
    status_filter = request.args.get('status', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('customers/index.html', customers=[])

    cursor = conn.cursor(dictionary=True)
    try:
        sql = "SELECT * FROM customers WHERE 1=1"
        params = []

        if search:
            sql += " AND (full_name LIKE %s OR email LIKE %s OR phone LIKE %s)"
            wildcard = f"%{search}%"
            params.extend([wildcard, wildcard, wildcard])

        if status_filter:
            sql += " AND status = %s"
            params.append(status_filter)

        sql += " ORDER BY full_name ASC"
        cursor.execute(sql, tuple(params))
        customers = cursor.fetchall()
        return render_template('customers/index.html', customers=customers, search=search, status_filter=status_filter)
    finally:
        cursor.close()
        conn.close()

@customers_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        id_type = request.form.get('id_type', 'Aadhaar Card')
        id_number = request.form.get('id_number', '').strip()
        notes = request.form.get('notes', '').strip()

        if not full_name or not email or not phone:
            flash("Full name, email address, and phone number are required.", "danger")
            return render_template('customers/add.html', form=request.form)

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template('customers/add.html', form=request.form)

        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM customers WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("A customer with this email address is already registered.", "danger")
                return render_template('customers/add.html', form=request.form)

            cursor.execute("""
                INSERT INTO customers (full_name, email, phone, address, id_type, id_number, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, 'Active', %s)
            """, (full_name, email, phone, address, id_type, id_number, notes))
            conn.commit()
            flash(f"Customer '{full_name}' registered successfully.", "success")
            return redirect(url_for('customers.index'))
        finally:
            cursor.close()
            conn.close()

    return render_template('customers/add.html', form={})

@customers_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('customers.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM customers WHERE id = %s", (id,))
        customer = cursor.fetchone()
        if not customer:
            flash("Customer not found.", "danger")
            return redirect(url_for('customers.index'))

        if request.method == 'POST':
            full_name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            address = request.form.get('address', '').strip()
            id_type = request.form.get('id_type', customer['id_type'])
            id_number = request.form.get('id_number', '').strip()
            status = request.form.get('status', customer['status'])
            notes = request.form.get('notes', '').strip()

            if not full_name or not email or not phone:
                flash("Full name, email, and phone are required.", "danger")
                return render_template('customers/edit.html', customer=customer)

            # Check email duplication
            cursor.execute("SELECT id FROM customers WHERE email = %s AND id != %s", (email, id))
            if cursor.fetchone():
                flash("Another customer already has this email address.", "danger")
                return render_template('customers/edit.html', customer=customer)

            cursor.execute("""
                UPDATE customers
                SET full_name = %s, email = %s, phone = %s, address = %s,
                    id_type = %s, id_number = %s, status = %s, notes = %s
                WHERE id = %s
            """, (full_name, email, phone, address, id_type, id_number, status, notes, id))
            conn.commit()
            flash("Customer details updated successfully.", "success")
            return redirect(url_for('customers.view', id=id))

        return render_template('customers/edit.html', customer=customer)
    finally:
        cursor.close()
        conn.close()

@customers_bp.route('/view/<int:id>')
@login_required
def view(id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('customers.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM customers WHERE id = %s", (id,))
        customer = cursor.fetchone()
        if not customer:
            flash("Customer not found.", "danger")
            return redirect(url_for('customers.index'))

        # Fetch bookings history
        cursor.execute("""
            SELECT b.*, r.room_number, rt.name AS room_type_name
            FROM bookings b
            JOIN rooms r ON b.room_id = r.id
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE b.customer_id = %s
            ORDER BY b.created_at DESC
        """, (id,))
        bookings = cursor.fetchall()

        # Fetch payment history
        cursor.execute("""
            SELECT p.*, b.booking_reference
            FROM payments p
            JOIN bookings b ON p.booking_id = b.id
            WHERE p.customer_id = %s
            ORDER BY p.payment_date DESC
        """, (id,))
        payments = cursor.fetchall()

        return render_template('customers/view.html', customer=customer, bookings=bookings, payments=payments)
    finally:
        cursor.close()
        conn.close()

