import unittest
import sys
import os

# Put root directory in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app

class TestAuthentication(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def test_unauthenticated_access_redirects_to_login(self):
        """Unauthenticated requests to protected management routes must redirect to login."""
        response = self.client.get('/dashboard', follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.headers['Location'])

    def test_login_page_renders_with_branding(self):
        """Login page must contain AVP Palace branding and login form elements."""
        response = self.client.get('/login')
        self.assertEqual(response.status_code, 200)
        content = response.data.decode('utf-8')
        self.assertIn('AVP Palace', content)
        self.assertIn('Hotel Management System', content)
        self.assertIn('Welcome Back', content)
        self.assertIn('name="username"', content)
        self.assertIn('name="password"', content)

    def test_login_with_incorrect_password(self):
        """Invalid password must return to login page with an error message."""
        response = self.client.post('/login', data={
            'username': 'admin',
            'password': 'WrongPassword999'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('Invalid username or password', response.data.decode('utf-8'))

    def test_login_with_unknown_username(self):
        """Unknown username must fail authentication gracefully."""
        response = self.client.post('/login', data={
            'username': 'non_existent_user_xyz',
            'password': 'SomePassword123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('Invalid username or password', response.data.decode('utf-8'))

    def test_correct_admin_login(self):
        """Default admin account (admin / Admin@123) must authenticate and redirect to dashboard."""
        response = self.client.post('/login', data={
            'username': 'admin',
            'password': 'Admin@123'
        }, follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/dashboard', response.headers['Location'])

    def test_logout_clears_session(self):
        """Logout must invalidate user session and prevent re-accessing dashboard."""
        # 1. Login
        self.client.post('/login', data={'username': 'admin', 'password': 'Admin@123'})
        
        # 2. Perform logout
        logout_res = self.client.get('/logout', follow_redirects=True)
        self.assertEqual(logout_res.status_code, 200)
        self.assertIn('signed out successfully', logout_res.data.decode('utf-8'))

        # 3. Re-access dashboard
        dash_res = self.client.get('/dashboard', follow_redirects=False)
        self.assertEqual(dash_res.status_code, 302)
        self.assertIn('/login', dash_res.headers['Location'])

    def test_role_based_access_control(self):
        """Staff user should receive 403 Forbidden when attempting to access Admin staff-management routes."""
        with self.client.session_transaction() as sess:
            sess['user_id'] = 9999
            sess['username'] = 'test_staff'
            sess['user_name'] = 'Test Staff'
            sess['user_role'] = 'Staff'

        # Attempt to access /users/ (Admin only)
        response = self.client.get('/users/')
        self.assertEqual(response.status_code, 403)

if __name__ == '__main__':
    unittest.main()

