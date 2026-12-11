from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from datetime import datetime
from database.db import get_db_connection
from routes.auth import login_required

housekeeping_bp = Blueprint('housekeeping', __name__, url_prefix='/housekeeping')

@housekeeping_bp.route('/')
@login_required
def index():
    status_filter = request.args.get('status', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template('housekeeping/index.html', tasks=[], rooms=[], staff_members=[], stats={})

    cursor = conn.cursor(dictionary=True)
    try:
        # Fetch rooms and staff for task creation modal
        cursor.execute("SELECT id, room_number, status FROM rooms WHERE is_active = TRUE ORDER BY room_number ASC")
        rooms = cursor.fetchall()

        cursor.execute("SELECT id, full_name, role FROM users WHERE status = 'Active' ORDER BY full_name ASC")
        staff_members = cursor.fetchall()

        sql = """
            SELECT h.*, r.room_number, r.status AS room_current_status,
                   u.full_name AS staff_name
            FROM housekeeping_tasks h
            JOIN rooms r ON h.room_id = r.id
            LEFT JOIN users u ON h.assigned_staff_id = u.id
            WHERE 1=1
        """
        params = []
        if status_filter:
            sql += " AND h.status = %s"
            params.append(status_filter)

        sql += " ORDER BY CASE h.status WHEN 'Pending' THEN 1 WHEN 'In Progress' THEN 2 WHEN 'Maintenance Required' THEN 3 ELSE 4 END, h.created_at DESC"
        cursor.execute(sql, tuple(params))
        tasks = cursor.fetchall()

        # Stats
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_tasks,
                SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending_count,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress_count,
                SUM(CASE WHEN status = 'Maintenance Required' THEN 1 ELSE 0 END) AS maintenance_count,
                SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_count
            FROM housekeeping_tasks
        """)
        stats = cursor.fetchone() or {}

        return render_template('housekeeping/index.html', tasks=tasks, rooms=rooms,
                               staff_members=staff_members, stats=stats, status_filter=status_filter)
    finally:
        cursor.close()
        conn.close()

@housekeeping_bp.route('/new', methods=['POST'])
@login_required
def new_task():
    room_id = request.form.get('room_id')
    staff_id = request.form.get('assigned_staff_id') or None
    task_type = request.form.get('task_type', 'Cleaning')
    priority = request.form.get('priority', 'Medium')
    desc = request.form.get('task_description', '').strip()

    if not room_id or not desc:
        flash("Room and description are required.", "danger")
        return redirect(url_for('housekeeping.index'))

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('housekeeping.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO housekeeping_tasks (room_id, assigned_staff_id, task_type, task_description, priority, status)
            VALUES (%s, %s, %s, %s, %s, 'Pending')
        """, (room_id, staff_id, task_type, desc, priority))

        # If maintenance check, mark room as Maintenance
        if task_type in ('Maintenance Check', 'Deep Clean'):
            cursor.execute("UPDATE rooms SET status = 'Maintenance' WHERE id = %s AND status != 'Occupied'", (room_id,))

        conn.commit()
        flash("Housekeeping task created successfully.", "success")
        return redirect(url_for('housekeeping.index'))
    finally:
        cursor.close()
        conn.close()

@housekeeping_bp.route('/update/<int:id>', methods=['POST'])
@login_required
def update_task(id):
    new_status = request.form.get('status')
    staff_id = request.form.get('assigned_staff_id') or None
    notes = request.form.get('notes', '').strip()

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for('housekeeping.index'))

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT h.*, r.room_number FROM housekeeping_tasks h JOIN rooms r ON h.room_id = r.id WHERE h.id = %s", (id,))
        task = cursor.fetchone()
        if not task:
            flash("Task not found.", "danger")
            return redirect(url_for('housekeeping.index'))

        completed_at = datetime.now() if new_status == 'Completed' else None

        cursor.execute("""
            UPDATE housekeeping_tasks
            SET status = %s, assigned_staff_id = COALESCE(%s, assigned_staff_id),
                completed_at = COALESCE(%s, completed_at), notes = %s
            WHERE id = %s
        """, (new_status, staff_id, completed_at, notes, id))

        # If completed, and the room was under Maintenance/Cleaning, check if no more pending tasks
        if new_status == 'Completed':
            cursor.execute("""
                SELECT COUNT(*) AS pending_count
                FROM housekeeping_tasks
                WHERE room_id = %s AND status IN ('Pending', 'In Progress', 'Maintenance Required') AND id != %s
            """, (task['room_id'], id))
            p_res = cursor.fetchone()
            if p_res['pending_count'] == 0:
                # Room can now be marked Available if it's currently Maintenance
                cursor.execute("UPDATE rooms SET status = 'Available' WHERE id = %s AND status = 'Maintenance'", (task['room_id'],))
                flash(f"Task completed! Room {task['room_number']} has been restored to 'Available' status.", "success")
            else:
                flash(f"Task completed. Room {task['room_number']} still has other pending tasks.", "info")
        else:
            flash(f"Task #{id} updated to '{new_status}'.", "info")

        conn.commit()
        return redirect(url_for('housekeeping.index'))
    finally:
        cursor.close()
        conn.close()

