from flask import Blueprint, render_template, request, redirect, url_for, flash
from database.db import get_db_connection
from routes.auth import login_required, roles_required

rooms_bp = Blueprint('rooms', __name__, url_prefix='/rooms')

@rooms_bp.route('/')
@login_required
def index():
    status_filter = request.args.get('status', '').strip()
    type_filter = request.args.get('type', '').strip()
    search = request.args.get('search', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('rooms/index.html', rooms=[], room_types=[])

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name FROM room_types ORDER BY base_price ASC")
        room_types = cursor.fetchall()

        sql = """
            SELECT r.*, rt.name AS room_type_name, rt.base_price AS default_rate
            FROM rooms r
            JOIN room_types rt ON r.room_type_id = rt.id
            WHERE r.is_active = TRUE
        """
        params = []

        if status_filter:
            sql += " AND r.status = %s"
            params.append(status_filter)

        if type_filter:
            sql += " AND r.room_type_id = %s"
            params.append(type_filter)

        if search:
            sql += " AND r.room_number LIKE %s"
            params.append(f"%{search}%")

        sql += " ORDER BY r.floor ASC, r.room_number ASC"
        cursor.execute(sql, tuple(params))
        rooms = cursor.fetchall()

        return render_template('rooms/index.html', rooms=rooms, room_types=room_types,
                               status_filter=status_filter, type_filter=type_filter, search=search)
    finally:
        cursor.close()
        conn.close()

@rooms_bp.route('/add', methods=['GET', 'POST'])
@login_required
@roles_required('Admin', 'Manager')
def add():
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('rooms.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, base_price, capacity FROM room_types ORDER BY name ASC")
        room_types = cursor.fetchall()

        if request.method == 'POST':
            room_number = request.form.get('room_number', '').strip()
            room_type_id = request.form.get('room_type_id')
            floor = request.form.get('floor', 1)
            capacity = request.form.get('capacity', 2)
            price = request.form.get('price_per_night')
            amenities = request.form.get('amenities', '').strip()
            description = request.form.get('description', '').strip()
            status = request.form.get('status', 'Available')

            if not room_number or not room_type_id or not price:
                flash("Room number, room type, and nightly rate are required.", "danger")
                return render_template('rooms/add.html', room_types=room_types, form=request.form)

            # Check duplicate room number
            cursor.execute("SELECT id FROM rooms WHERE room_number = %s", (room_number,))
            if cursor.fetchone():
                flash(f"Room number '{room_number}' already exists.", "danger")
                return render_template('rooms/add.html', room_types=room_types, form=request.form)

            cursor.execute("""
                INSERT INTO rooms (room_number, room_type_id, floor, capacity, price_per_night, amenities, description, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (room_number, room_type_id, floor, capacity, price, amenities, description, status))
            conn.commit()
            flash(f"Room {room_number} added successfully.", "success")
            return redirect(url_for('rooms.index'))

        return render_template('rooms/add.html', room_types=room_types, form={})
    finally:
        cursor.close()
        conn.close()

@rooms_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@roles_required('Admin', 'Manager')
def edit(id):
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('rooms.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM rooms WHERE id = %s", (id,))
        room = cursor.fetchone()
        if not room:
            flash("Room not found.", "danger")
            return redirect(url_for('rooms.index'))

        cursor.execute("SELECT id, name, base_price, capacity FROM room_types ORDER BY name ASC")
        room_types = cursor.fetchall()

        if request.method == 'POST':
            room_number = request.form.get('room_number', '').strip()
            room_type_id = request.form.get('room_type_id')
            floor = request.form.get('floor', room['floor'])
            capacity = request.form.get('capacity', room['capacity'])
            price = request.form.get('price_per_night', room['price_per_night'])
            amenities = request.form.get('amenities', '').strip()
            description = request.form.get('description', '').strip()
            status = request.form.get('status', room['status'])

            # Check room number uniqueness
            cursor.execute("SELECT id FROM rooms WHERE room_number = %s AND id != %s", (room_number, id))
            if cursor.fetchone():
                flash(f"Room number '{room_number}' is used by another room.", "danger")
                return render_template('rooms/edit.html', room=room, room_types=room_types)

            cursor.execute("""
                UPDATE rooms
                SET room_number = %s, room_type_id = %s, floor = %s, capacity = %s,
                    price_per_night = %s, amenities = %s, description = %s, status = %s
                WHERE id = %s
            """, (room_number, room_type_id, floor, capacity, price, amenities, description, status, id))
            conn.commit()
            flash(f"Room {room_number} updated successfully.", "success")
            return redirect(url_for('rooms.index'))

        return render_template('rooms/edit.html', room=room, room_types=room_types)
    finally:
        cursor.close()
        conn.close()

@rooms_bp.route('/types', methods=['GET', 'POST'])
@login_required
@roles_required('Admin', 'Manager')
def types():
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('rooms.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            price = request.form.get('base_price', '')
            cap = request.form.get('capacity', 2)
            desc = request.form.get('description', '').strip()

            if not name or not price:
                flash("Name and base price are required.", "danger")
            else:
                cursor.execute("SELECT id FROM room_types WHERE name = %s", (name,))
                if cursor.fetchone():
                    flash(f"Room type '{name}' already exists.", "danger")
                else:
                    cursor.execute("""
                        INSERT INTO room_types (name, base_price, capacity, description)
                        VALUES (%s, %s, %s, %s)
                    """, (name, price, cap, desc))
                    conn.commit()
                    flash(f"Room type '{name}' added successfully.", "success")
            return redirect(url_for('rooms.types'))

        cursor.execute("""
            SELECT rt.*, COUNT(r.id) AS total_rooms
            FROM room_types rt
            LEFT JOIN rooms r ON rt.id = r.room_type_id
            GROUP BY rt.id
            ORDER BY rt.base_price ASC
        """)
        types_list = cursor.fetchall()
        return render_template('rooms/types.html', types_list=types_list)
    finally:
        cursor.close()
        conn.close()

