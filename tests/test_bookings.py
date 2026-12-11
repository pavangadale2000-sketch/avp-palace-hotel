import unittest
from datetime import date, timedelta
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app
from database.db import get_db_connection
from services.booking_service import create_booking, is_room_available, cancel_booking, calculate_stay_nights
from services.payment_service import record_payment, get_booking_financial_summary

class TestBookingAndPayments(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'admin'
            sess['user_name'] = 'System Administrator'
            sess['user_role'] = 'Admin'

    def test_stay_nights_calculation(self):
        """calculate_stay_nights must return correct count of nights."""
        d1 = date(2026, 11, 10)
        d2 = date(2026, 11, 15)
        self.assertEqual(calculate_stay_nights(d1, d2), 5)
        # Same day defaults to 1 minimum night
        self.assertEqual(calculate_stay_nights(d1, d1), 1)

    def test_create_booking_with_capacity_validation(self):
        """Guest count exceeding room capacity must be rejected."""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM customers LIMIT 1")
        cust = cursor.fetchone()
        cursor.execute("SELECT id, capacity FROM rooms WHERE room_number = '101'")
        room = cursor.fetchone()
        cursor.close()
        conn.close()

        # Try booking 10 guests in Room 101 (capacity 2)
        c_in = date.today() + timedelta(days=20)
        c_out = date.today() + timedelta(days=22)
        success, error = create_booking(
            customer_id=cust['id'],
            room_id=room['id'],
            check_in_date=c_in,
            check_out_date=c_out,
            guests_count=10
        )
        self.assertFalse(success)
        self.assertIn('exceeds room capacity', error.lower())

    def test_conflicting_booking_prevention(self):
        """The same room cannot have overlapping active reservations."""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM customers LIMIT 1")
        cust = cursor.fetchone()
        cursor.execute("SELECT id FROM rooms WHERE room_number = '102'")
        room = cursor.fetchone()
        cursor.close()
        conn.close()

        c_in = date.today() + timedelta(days=30)
        c_out = date.today() + timedelta(days=34)

        # 1. Create first valid booking
        ok1, res1 = create_booking(
            customer_id=cust['id'],
            room_id=room['id'],
            check_in_date=c_in,
            check_out_date=c_out,
            guests_count=2
        )
        self.assertTrue(ok1)

        # 2. Try creating overlapping booking (e.g. days 32-35)
        conflict_in = date.today() + timedelta(days=32)
        conflict_out = date.today() + timedelta(days=35)
        ok2, res2 = create_booking(
            customer_id=cust['id'],
            room_id=room['id'],
            check_in_date=conflict_in,
            check_out_date=conflict_out,
            guests_count=2
        )
        self.assertFalse(ok2)
        self.assertIn('reserved for these dates', res2.lower())

        # 3. Clean up by cancelling first booking
        cancel_booking(res1['booking_id'])

        # 4. Now the second booking range should be available
        avail, reason = is_room_available(room['id'], conflict_in, conflict_out)
        self.assertTrue(avail)

    def test_payment_recording_and_outstanding_balance(self):
        """Payments must update outstanding balance accurately."""
        # Find booking 1 (Amit Verma)
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM bookings WHERE booking_reference = 'AVP-2026-1001'")
        b = cursor.fetchone()
        cursor.close()
        conn.close()

        fin_before = get_booking_financial_summary(b['id'])
        initial_balance = fin_before['outstanding_balance']

        if initial_balance > 0:
            # Pay 500
            pay_ok, pay_res = record_payment(
                booking_id=b['id'],
                amount=500.00,
                payment_method='Cash',
                notes='Test cash payment'
            )
            self.assertTrue(pay_ok)

            fin_after = get_booking_financial_summary(b['id'])
            self.assertEqual(fin_after['outstanding_balance'], initial_balance - 500.00)

if __name__ == '__main__':
    unittest.main()

