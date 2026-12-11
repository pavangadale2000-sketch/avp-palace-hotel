import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app
from database.db import get_db_connection
from services.booking_service import is_room_available

class TestRoomManagement(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'admin'
            sess['user_name'] = 'System Administrator'
            sess['user_role'] = 'Admin'

    def test_rooms_index_page(self):
        """Room inventory list must render with status badges and rooms."""
        response = self.client.get('/rooms/')
        self.assertEqual(response.status_code, 200)
        content = response.data.decode('utf-8')
        self.assertIn('Hotel Rooms Directory', content)
        self.assertIn('Room 101', content)

    def test_add_room_duplicate_validation(self):
        """Attempting to add an already existing room number must fail validation."""
        # Get a valid room_type_id
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM room_types LIMIT 1")
        rt = cursor.fetchone()
        cursor.close()
        conn.close()

        response = self.client.post('/rooms/add', data={
            'room_number': '101', # Already exists in seed data
            'room_type_id': rt['id'],
            'floor': 1,
            'capacity': 2,
            'price_per_night': 2500.00,
            'status': 'Available'
        }, follow_redirects=True)
        self.assertIn('already exists', response.data.decode('utf-8'))

    def test_maintenance_room_not_available_for_booking(self):
        """Room marked as Maintenance must be reported unavailable by booking service."""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM rooms WHERE room_number = '303'")
        room_303 = cursor.fetchone()
        cursor.close()
        conn.close()

        available, reason = is_room_available(room_303['id'], '2026-11-01', '2026-11-03')
        self.assertFalse(available)
        self.assertIn('maintenance', reason.lower())

if __name__ == '__main__':
    unittest.main()

