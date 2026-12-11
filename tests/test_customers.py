import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app
from database.db import get_db_connection

class TestCustomerManagement(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'admin'
            sess['user_name'] = 'System Administrator'
            sess['user_role'] = 'Admin'

    def test_customer_list_renders(self):
        """Customer directory page must list seeded guests."""
        response = self.client.get('/customers/')
        self.assertEqual(response.status_code, 200)
        content = response.data.decode('utf-8')
        self.assertIn('Registered Hotel Guests', content)
        self.assertIn('Amit Verma', content)

    def test_customer_search(self):
        """Search query must filter customer list properly."""
        response = self.client.get('/customers/?search=Sunita')
        self.assertEqual(response.status_code, 200)
        content = response.data.decode('utf-8')
        self.assertIn('Sunita Rao', content)
        self.assertNotIn('Amit Verma', content)

    def test_add_duplicate_email_customer_fails(self):
        """Creating customer with already registered email must fail."""
        response = self.client.post('/customers/add', data={
            'full_name': 'Duplicate User',
            'email': 'amit.verma@example.com', # Seeded email
            'phone': '+91 99999 88888',
            'id_type': 'Passport',
            'id_number': 'P1234567'
        }, follow_redirects=True)
        self.assertIn('already registered', response.data.decode('utf-8'))

    def test_customer_profile_view(self):
        """Customer details page must show personal info and booking history."""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM customers WHERE email = 'amit.verma@example.com'")
        cust = cursor.fetchone()
        cursor.close()
        conn.close()

        response = self.client.get(f"/customers/view/{cust['id']}")
        self.assertEqual(response.status_code, 200)
        content = response.data.decode('utf-8')
        self.assertIn('Amit Verma', content)
        self.assertIn('Reservation & Stay History', content)
        self.assertIn('AVP-2026-1001', content)

if __name__ == '__main__':
    unittest.main()

