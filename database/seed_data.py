"""
Seed data script for AVP PALACE HOTEL MANAGEMENT SYSTEM.
Idempotent script: ensures initial administrator and essential baseline data exist
without creating duplicates or corrupting existing data.
"""

import sys
import os
from datetime import datetime, date, timedelta
from werkzeug.security import generate_password_hash

# Ensure project root is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from database.db import get_db_connection, execute_script, Config

def seed_database():
    print(f"Connecting to database '{Config.DB_NAME}' on {Config.DB_HOST}...")
    conn = get_db_connection()
    if conn is None:
        print("Database does not exist or connection failed. Attempting schema initialization...")
        schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
        execute_script(schema_path)
        conn = get_db_connection()
        if conn is None:
            print("Failed to connect after schema creation. Aborting seed.")
            return False

    cursor = conn.cursor(dictionary=True)

    try:
        # =====================================================================
        # 1. SEED USERS (Idempotent admin creation)
        # =====================================================================
        print("Checking default administrator account...")
        cursor.execute("SELECT id, username, role FROM users WHERE username = %s", ('admin',))
        admin_user = cursor.fetchone()

        if not admin_user:
            admin_hash = generate_password_hash('Admin@123', method='scrypt')
            cursor.execute("""
                INSERT INTO users (full_name, username, email, contact_number, password_hash, role, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, ('System Administrator', 'admin', 'admin@avppalace.com', '+91 98765 00001', admin_hash, 'Admin', 'Active'))
            print(" -> Created initial administrator account (Username: admin, Password: Admin@123)")
        else:
            print(" -> Initial administrator 'admin' already exists. Skipping duplicate insert.")

        # Seed sample Manager and Staff if not existing
        cursor.execute("SELECT id FROM users WHERE username = %s", ('manager1',))
        if not cursor.fetchone():
            mgr_hash = generate_password_hash('Manager@123', method='scrypt')
            cursor.execute("""
                INSERT INTO users (full_name, username, email, contact_number, password_hash, role, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, ('Rajesh Sharma', 'manager1', 'rajesh.sharma@avppalace.com', '+91 98765 00002', mgr_hash, 'Manager', 'Active'))
            print(" -> Created sample manager account: manager1 / Manager@123")

        cursor.execute("SELECT id FROM users WHERE username = %s", ('staff1',))
        if not cursor.fetchone():
            staff_hash = generate_password_hash('Staff@123', method='scrypt')
            cursor.execute("""
                INSERT INTO users (full_name, username, email, contact_number, password_hash, role, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, ('Priya Patel', 'staff1', 'priya.patel@avppalace.com', '+91 98765 00003', staff_hash, 'Staff', 'Active'))
            print(" -> Created sample staff account: staff1 / Staff@123")

        # =====================================================================
        # 2. SEED ROOM TYPES
        # =====================================================================
        print("Seeding room types...")
        room_types = [
            ('Standard', 2500.00, 2, 'Comfortable and cozy room with essential amenities, Queen bed, AC, and high-speed Wi-Fi.', 'deluxe.png'),
            ('Deluxe', 4000.00, 2, 'Spacious room featuring King bed, balcony view, 50-inch smart TV, luxury bathroom, and work desk.', 'deluxe2.png'),
            ('Super Deluxe', 5500.00, 3, 'Premium room with panoramic city view, living lounge, mini-bar, 24/7 room service, and bathtub.', 'deluxe3.png'),
            ('Suite', 8500.00, 4, 'Luxurious presidential suite with separate master bedroom, private dining, jacuzzi, and dedicated concierge.', 'deluxe4.png'),
            ('Family Room', 6000.00, 5, 'Expansive family suite with two double beds, interconnected play area, and twin en-suite bathrooms.', 'deluxe.png'),
        ]

        for name, price, cap, desc, img in room_types:
            cursor.execute("SELECT id FROM room_types WHERE name = %s", (name,))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO room_types (name, base_price, capacity, description, image_url)
                    VALUES (%s, %s, %s, %s, %s)
                """, (name, price, cap, desc, img))

        # Get room type IDs map
        cursor.execute("SELECT id, name FROM room_types")
        rt_map = {row['name']: row['id'] for row in cursor.fetchall()}

        # =====================================================================
        # 3. SEED ROOMS
        # =====================================================================
        print("Seeding hotel rooms...")
        rooms_data = [
            # Floor 1
            ('101', rt_map['Standard'], 1, 2, 2500.00, 'AC, Free Wi-Fi, Smart TV, Electric Kettle, Attached Bath', 'Available'),
            ('102', rt_map['Standard'], 1, 2, 2500.00, 'AC, Free Wi-Fi, Smart TV, Electric Kettle, Attached Bath', 'Available'),
            ('103', rt_map['Deluxe'], 1, 2, 4000.00, 'King Bed, AC, Wi-Fi, Balcony, Minibar, Smart TV, Luxury Bath', 'Available'),
            ('104', rt_map['Deluxe'], 1, 2, 4000.00, 'King Bed, AC, Wi-Fi, Balcony, Minibar, Smart TV, Luxury Bath', 'Booked'),
            # Floor 2
            ('201', rt_map['Deluxe'], 2, 2, 4000.00, 'King Bed, AC, Wi-Fi, Balcony, Minibar, Smart TV, Luxury Bath', 'Occupied'),
            ('202', rt_map['Super Deluxe'], 2, 3, 5500.00, 'City View, Living Lounge, Minibar, Jacuzzi, Smart TV, 24/7 Service', 'Occupied'),
            ('203', rt_map['Super Deluxe'], 2, 3, 5500.00, 'City View, Living Lounge, Minibar, Jacuzzi, Smart TV, 24/7 Service', 'Available'),
            ('204', rt_map['Family Room'], 2, 5, 6000.00, '2 Double Beds, Living Area, 2 Bathrooms, Wi-Fi, Smart TV, Fridge', 'Available'),
            # Floor 3
            ('301', rt_map['Suite'], 3, 4, 8500.00, 'Presidential Suite, Separate Living, Jacuzzi, Dining, Butler Service', 'Available'),
            ('302', rt_map['Suite'], 3, 4, 8500.00, 'Presidential Suite, Separate Living, Jacuzzi, Dining, Butler Service', 'Occupied'),
            ('303', rt_map['Standard'], 3, 2, 2500.00, 'AC, Free Wi-Fi, Smart TV, Attached Bath', 'Maintenance'),
            ('304', rt_map['Family Room'], 3, 5, 6000.00, '2 Double Beds, Living Area, 2 Bathrooms, Wi-Fi, Smart TV, Fridge', 'Available'),
        ]

        for rnum, rtype_id, floor, cap, price, amen, stat in rooms_data:
            cursor.execute("SELECT id FROM rooms WHERE room_number = %s", (rnum,))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO rooms (room_number, room_type_id, floor, capacity, price_per_night, amenities, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (rnum, rtype_id, floor, cap, price, amen, stat))

        # =====================================================================
        # 4. SEED CUSTOMERS
        # =====================================================================
        print("Seeding customer directory...")
        customers_data = [
            ('Amit Verma', 'amit.verma@example.com', '+91 98234 56789', '42 MG Road, Bengaluru, Karnataka', 'Aadhaar Card', '4589 1234 5678', 'Guest@123', 'VIP guest, prefers high floor'),
            ('Sunita Rao', 'sunita.rao@example.com', '+91 97123 45678', '12 Brigade Road, Pune, Maharashtra', 'Passport', 'Z8942154', 'Guest@123', 'Corporate traveler'),
            ('Vikram Malhotra', 'vikram.m@example.com', '+91 99887 76655', '88 Marine Drive, Mumbai, Maharashtra', 'Driving License', 'DL-042018001234', 'Guest@123', 'Regular vacation guest'),
            ('Sneha Kapoor', 'sneha.kapoor@example.com', '+91 96543 21876', '23 Park Street, Kolkata, West Bengal', 'Aadhaar Card', '7890 4321 8765', 'Guest@123', 'Requires extra pillows'),
            ('Rohan Deshmukh', 'rohan.d@example.com', '+91 95432 10987', '76 Banjara Hills, Hyderabad, Telangana', 'Voter ID', 'HYD-9812450', 'Guest@123', 'Late check-in expected'),
        ]

        for name, email, phone, addr, id_type, id_num, pwd, notes in customers_data:
            cursor.execute("SELECT id FROM customers WHERE email = %s", (email,))
            if not cursor.fetchone():
                pwd_hash = generate_password_hash(pwd, method='scrypt')
                cursor.execute("""
                    INSERT INTO customers (full_name, email, phone, address, id_type, id_number, password_hash, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (name, email, phone, addr, id_type, id_num, pwd_hash, notes))

        # =====================================================================
        # 5. SEED DINING MENU CATEGORIES & ITEMS
        # =====================================================================
        print("Seeding restaurant & dining menu...")
        categories = [
            ('Beverages', 'Refreshing hot and cold beverages crafted by our baristas'),
            ('Breakfast', 'Nutritious morning breakfast and traditional specialties'),
            ('Starters & Snacks', 'Appetizing quick bites and savory snacks'),
            ('Main Course', 'Rich North Indian, South Indian, and Continental delicacies'),
            ('Desserts', 'Decadent sweet endings and house-special desserts')
        ]

        for cat_name, cat_desc in categories:
            cursor.execute("SELECT id FROM menu_categories WHERE name = %s", (cat_name,))
            if not cursor.fetchone():
                cursor.execute("INSERT INTO menu_categories (name, description) VALUES (%s, %s)", (cat_name, cat_desc))

        cursor.execute("SELECT id, name FROM menu_categories")
        cat_map = {row['name']: row['id'] for row in cursor.fetchall()}

        menu_items = [
            (cat_map['Beverages'], 'Special Masala Chai', 80.00, 'Slow-brewed Indian tea with aromatic spices and fresh milk'),
            (cat_map['Beverages'], 'South Indian Filter Coffee', 110.00, 'Freshly roasted chicory blend served with frothy milk'),
            (cat_map['Beverages'], 'Fresh Mint Lime Soda', 120.00, 'Zesty lime, fresh crushed mint, rock salt and sparkling soda'),
            (cat_map['Breakfast'], 'Palace Idli & Medu Vada Combo', 180.00, 'Steamed rice cakes, crispy lentil fritters, sambar and coconut chutney'),
            (cat_map['Breakfast'], 'Masala Dosa with Chutneys', 210.00, 'Golden crisp crepe stuffed with spiced potato mash'),
            (cat_map['Starters & Snacks'], 'Paneer Tikka Angara', 320.00, 'Charcoal-grilled cottage cheese cubes marinated in fiery tandoori spices'),
            (cat_map['Starters & Snacks'], 'Crispy Corn & Waterchestnut', 260.00, 'Golden fried sweet corn tossed with bell peppers and black pepper'),
            (cat_map['Main Course'], 'Paneer Butter Masala', 380.00, 'Succulent paneer in a silky, rich tomato-cashew gravy with butter'),
            (cat_map['Main Course'], 'Dal Makhani Heritage', 310.00, 'Black lentils simmered overnight with cream and churned butter'),
            (cat_map['Main Course'], 'Hyderabadi Dum Biryani', 420.00, 'Fragrant basmati rice layered with herbs, saffron, and spiced curry'),
            (cat_map['Main Course'], 'Butter Naan Basket (2 pcs)', 140.00, 'Soft, clay-oven baked flatbread brushed with fresh butter'),
            (cat_map['Desserts'], 'Warm Shahi Gulab Jamun (2 pcs)', 160.00, 'Golden milk dumplings steeped in cardamom-saffron syrup'),
            (cat_map['Desserts'], 'Sizzling Chocolate Brownie', 220.00, 'Fudgy walnut brownie topped with vanilla bean ice cream and hot fudge')
        ]

        for cid, item_name, price, idesc in menu_items:
            cursor.execute("SELECT id FROM menu_items WHERE item_name = %s", (item_name,))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO menu_items (category_id, item_name, price, description, is_available)
                    VALUES (%s, %s, %s, %s, TRUE)
                """, (cid, item_name, price, idesc))

        # =====================================================================
        # 6. SEED BOOKINGS, CHECK-IN STAYS & PAYMENTS
        # =====================================================================
        print("Seeding bookings and stay records...")
        today = date.today()

        # Get customer IDs
        cursor.execute("SELECT id, email FROM customers")
        cust_map = {r['email']: r['id'] for r in cursor.fetchall()}

        # Get room IDs
        cursor.execute("SELECT id, room_number FROM rooms")
        room_map = {r['room_number']: r['id'] for r in cursor.fetchall()}

        cursor.execute("SELECT id FROM users WHERE username = 'admin'")
        admin_id = cursor.fetchone()['id']

        # Sample 1: Amit Verma - Checked In (Room 201)
        cursor.execute("SELECT id FROM bookings WHERE booking_reference = %s", ('AVP-2026-1001',))
        if not cursor.fetchone() and '201' in room_map:
            check_in = today - timedelta(days=1)
            check_out = today + timedelta(days=2)
            nights = 3
            rate = 4000.00
            subtotal = rate * nights
            total = subtotal
            cursor.execute("""
                INSERT INTO bookings (booking_reference, customer_id, room_id, check_in_date, check_out_date,
                                     guests_count, num_nights, nightly_rate, room_subtotal, additional_charges,
                                     discount, final_total, booking_status, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Checked In', %s)
            """, ('AVP-2026-1001', cust_map['amit.verma@example.com'], room_map['201'], check_in, check_out,
                  2, nights, rate, subtotal, 0.00, 0.00, total, admin_id))
            b1_id = cursor.lastrowid

            # Stay record
            actual_in = datetime.combine(check_in, datetime.min.time()) + timedelta(hours=14)
            cursor.execute("""
                INSERT INTO checkin_checkout_records (booking_id, room_id, customer_id, actual_check_in,
                                                     checked_in_by_user_id, total_billed_amount, total_paid_amount,
                                                     outstanding_balance, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Active', 'Guest requested extra water bottles.')
            """, (b1_id, room_map['201'], cust_map['amit.verma@example.com'], actual_in, admin_id, total, 4000.00, total - 4000.00))

            # Partial Advance Payment
            cursor.execute("""
                INSERT INTO payments (payment_reference, booking_id, customer_id, amount, payment_method,
                                     transaction_reference, payment_status, received_by_user_id, notes)
                VALUES (%s, %s, %s, %s, 'UPI', 'UPI-TXN-9018241', 'Success', %s, 'Advance deposit at check-in')
            """, ('PAY-2026-0001', b1_id, cust_map['amit.verma@example.com'], 4000.00, admin_id))

        # Sample 2: Sunita Rao - Checked In (Room 202)
        cursor.execute("SELECT id FROM bookings WHERE booking_reference = %s", ('AVP-2026-1002',))
        if not cursor.fetchone() and '202' in room_map:
            check_in = today
            check_out = today + timedelta(days=1)
            nights = 1
            rate = 5500.00
            total = rate * nights
            cursor.execute("""
                INSERT INTO bookings (booking_reference, customer_id, room_id, check_in_date, check_out_date,
                                     guests_count, num_nights, nightly_rate, room_subtotal, additional_charges,
                                     discount, final_total, booking_status, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Checked In', %s)
            """, ('AVP-2026-1002', cust_map['sunita.rao@example.com'], room_map['202'], check_in, check_out,
                  2, nights, rate, total, 0.00, 0.00, total, admin_id))
            b2_id = cursor.lastrowid

            actual_in = datetime.combine(check_in, datetime.min.time()) + timedelta(hours=12, minutes=30)
            cursor.execute("""
                INSERT INTO checkin_checkout_records (booking_id, room_id, customer_id, actual_check_in,
                                                     checked_in_by_user_id, total_billed_amount, total_paid_amount,
                                                     outstanding_balance, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Active', 'Checked in on schedule.')
            """, (b2_id, room_map['202'], cust_map['sunita.rao@example.com'], actual_in, admin_id, total, 5500.00, 0.00))

            cursor.execute("""
                INSERT INTO payments (payment_reference, booking_id, customer_id, amount, payment_method,
                                     transaction_reference, payment_status, received_by_user_id, notes)
                VALUES (%s, %s, %s, %s, 'Card', 'POS-CARD-55214', 'Success', %s, 'Full payment via credit card')
            """, ('PAY-2026-0002', b2_id, cust_map['sunita.rao@example.com'], 5500.00, admin_id))

        # Sample 3: Vikram Malhotra - Confirmed Future Booking (Room 104)
        cursor.execute("SELECT id FROM bookings WHERE booking_reference = %s", ('AVP-2026-1003',))
        if not cursor.fetchone() and '104' in room_map:
            check_in = today + timedelta(days=2)
            check_out = today + timedelta(days=5)
            nights = 3
            rate = 4000.00
            total = rate * nights
            cursor.execute("""
                INSERT INTO bookings (booking_reference, customer_id, room_id, check_in_date, check_out_date,
                                     guests_count, num_nights, nightly_rate, room_subtotal, additional_charges,
                                     discount, final_total, booking_status, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', %s)
            """, ('AVP-2026-1003', cust_map['vikram.m@example.com'], room_map['104'], check_in, check_out,
                  2, nights, rate, total, 0.00, 0.00, total, admin_id))

        # Sample 4: Sneha Kapoor - Past Stay Checked Out
        cursor.execute("SELECT id FROM bookings WHERE booking_reference = %s", ('AVP-2026-1004',))
        if not cursor.fetchone() and '101' in room_map:
            check_in = today - timedelta(days=5)
            check_out = today - timedelta(days=3)
            nights = 2
            rate = 2500.00
            total = rate * nights
            cursor.execute("""
                INSERT INTO bookings (booking_reference, customer_id, room_id, check_in_date, check_out_date,
                                     guests_count, num_nights, nightly_rate, room_subtotal, additional_charges,
                                     discount, final_total, booking_status, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Checked Out', %s)
            """, ('AVP-2026-1004', cust_map['sneha.kapoor@example.com'], room_map['101'], check_in, check_out,
                  1, nights, rate, total, 0.00, 0.00, total, admin_id))
            b4_id = cursor.lastrowid

            actual_in = datetime.combine(check_in, datetime.min.time()) + timedelta(hours=14)
            actual_out = datetime.combine(check_out, datetime.min.time()) + timedelta(hours=11)
            cursor.execute("""
                INSERT INTO checkin_checkout_records (booking_id, room_id, customer_id, actual_check_in,
                                                     checked_in_by_user_id, actual_check_out, checked_out_by_user_id,
                                                     total_billed_amount, total_paid_amount, outstanding_balance, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0.00, 'Completed')
            """, (b4_id, room_map['101'], cust_map['sneha.kapoor@example.com'], actual_in, admin_id, actual_out, admin_id, total, total))

            cursor.execute("""
                INSERT INTO payments (payment_reference, booking_id, customer_id, amount, payment_method,
                                     transaction_reference, payment_status, received_by_user_id, notes)
                VALUES (%s, %s, %s, %s, 'Cash', 'CASH-REC-10492', 'Success', %s, 'Full cash settlement at checkout')
            """, ('PAY-2026-0003', b4_id, cust_map['sneha.kapoor@example.com'], total, admin_id))

        # =====================================================================
        # 7. SEED HOUSEKEEPING TASKS
        # =====================================================================
        print("Seeding housekeeping tasks...")
        cursor.execute("SELECT id FROM users WHERE role = 'Staff' LIMIT 1")
        staff_row = cursor.fetchone()
        staff_id = staff_row['id'] if staff_row else admin_id

        hk_tasks = [
            (room_map['303'], staff_id, 'Maintenance Check', 'AC compressor servicing and electrical audit', 'High', 'Maintenance Required'),
            (room_map['101'], staff_id, 'Cleaning', 'Standard room cleaning and sanitization post checkout', 'Medium', 'Completed'),
            (room_map['102'], staff_id, 'Deep Clean', 'Periodic deep clean and curtain steaming', 'Low', 'Pending'),
            (room_map['201'], staff_id, 'Linen Change', 'Daily guest linen change and amenity restock', 'Medium', 'In Progress')
        ]

        for rid, as_id, ttype, tdesc, prio, stat in hk_tasks:
            cursor.execute("SELECT id FROM housekeeping_tasks WHERE room_id = %s AND task_type = %s", (rid, ttype))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO housekeeping_tasks (room_id, assigned_staff_id, task_type, task_description, priority, status)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (rid, as_id, ttype, tdesc, prio, stat))

        # =====================================================================
        # 8. SEED DINING ORDERS & KOT
        # =====================================================================
        print("Seeding dining orders & KOT...")
        cursor.execute("SELECT id FROM dining_orders WHERE kot_reference = %s", ('KOT-2026-001',))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO dining_orders (kot_reference, room_id, customer_id, order_type, total_amount, order_status, is_billed_to_room, created_by_user_id)
                VALUES (%s, %s, %s, 'Room Service', 560.00, 'Served', TRUE, %s)
            """, ('KOT-2026-001', room_map['201'], cust_map['amit.verma@example.com'], admin_id))
            kot1_id = cursor.lastrowid

            cursor.execute("SELECT id, item_name, price FROM menu_items WHERE item_name = 'Paneer Butter Masala'")
            pbm = cursor.fetchone()
            cursor.execute("SELECT id, item_name, price FROM menu_items WHERE item_name = 'Special Masala Chai'")
            chai = cursor.fetchone()

            if pbm and chai:
                cursor.execute("""
                    INSERT INTO dining_order_items (order_id, menu_item_id, item_name_snapshot, unit_price_snapshot, quantity, item_total)
                    VALUES (%s, %s, %s, %s, 1, %s)
                """, (kot1_id, pbm['id'], pbm['item_name'], pbm['price'], pbm['price']))
                cursor.execute("""
                    INSERT INTO dining_order_items (order_id, menu_item_id, item_name_snapshot, unit_price_snapshot, quantity, item_total)
                    VALUES (%s, %s, %s, %s, 2, %s)
                """, (kot1_id, chai['id'], chai['item_name'], chai['price'], chai['price'] * 2))

        # Commit all changes
        conn.commit()
        print("Database seeding completed successfully!")
        return True

    except Exception as e:
        conn.rollback()
        print(f"Error during database seed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    seed_database()

