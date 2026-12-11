import os
import re
import sys
import unittest
from unittest.mock import MagicMock, patch
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app, create_app
from config import Config
from database import db as db_module
from routes import auth as auth_module


def _extract_csrf_token(html_text):
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    if match:
        return match.group(1)
    meta = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', html_text)
    return meta.group(1) if meta else None


class TestSecurityAndDeployment(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = True
        self.client = app.test_client()
        with auth_module._login_lock:
            auth_module._account_failures.clear()
            auth_module._ip_failures.clear()

    def tearDown(self):
        with auth_module._login_lock:
            auth_module._account_failures.clear()
            auth_module._ip_failures.clear()

    def test_csrf_rejects_post_without_token_and_accepts_valid_token(self):
        """CSRFProtect must reject POST without token (400) and accept valid form/header tokens."""
        res_missing = self.client.post('/login', data={'username': 'admin', 'password': 'x'})
        self.assertEqual(res_missing.status_code, 400)

        page = self.client.get('/login')
        self.assertEqual(page.status_code, 200)
        token = _extract_csrf_token(page.data.decode('utf-8'))
        self.assertIsNotNone(token)

        with patch('routes.auth.get_db_connection', return_value=None):
            res_valid = self.client.post(
                '/login',
                data={'csrf_token': token, 'username': 'admin', 'password': 'x'},
            )
        self.assertEqual(res_valid.status_code, 200)
        self.assertIn('Unable to connect to the database server', res_valid.data.decode('utf-8'))

    def test_concierge_fetch_csrf_header(self):
        """JSON POST to /guest/concierge/chat must require X-CSRFToken when CSRF is enabled."""
        res_no_csrf = self.client.post('/guest/concierge/chat', json={'message': 'Hello'})
        self.assertEqual(res_no_csrf.status_code, 400)

        guest_page = self.client.get('/guest/')
        token = _extract_csrf_token(guest_page.data.decode('utf-8'))
        self.assertIsNotNone(token)

        res_with_csrf = self.client.post(
            '/guest/concierge/chat',
            json={'message': '   '},
            headers={'X-CSRFToken': token},
        )
        # Reaches route validation (empty message -> JSON 400 with ok=False)
        self.assertEqual(res_with_csrf.status_code, 400)
        self.assertEqual(res_with_csrf.get_json().get('ok'), False)

    def test_demo_credentials_hidden_in_production_and_shown_in_dev(self):
        """Login page must hide demo credentials when IS_PRODUCTION is True."""
        with patch.object(Config, 'IS_PRODUCTION', False):
            dev_html = self.client.get('/login').data.decode('utf-8')
            self.assertIn('Default System Administrator', dev_html)

        with patch.object(Config, 'IS_PRODUCTION', True):
            prod_html = self.client.get('/login').data.decode('utf-8')
            self.assertNotIn('Default System Administrator', prod_html)
            self.assertNotIn('Admin@123', prod_html)

    def test_open_redirect_validation_and_login_redirect(self):
        """Open redirect helper and login flow must reject external and protocol-relative URLs."""
        with app.test_request_context('/', base_url='https://avp-palace.onrender.com'):
            self.assertTrue(auth_module.is_safe_redirect_url('/bookings/'))
            self.assertTrue(auth_module.is_safe_redirect_url('/rooms/?status=Available'))
            self.assertFalse(auth_module.is_safe_redirect_url('https://evil.com'))
            self.assertFalse(auth_module.is_safe_redirect_url('//evil.com'))
            self.assertFalse(auth_module.is_safe_redirect_url('/\\evil.com'))
            self.assertFalse(auth_module.is_safe_redirect_url('javascript:alert(1)'))

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchone.return_value = {
            'id': 1,
            'full_name': 'System Administrator',
            'username': 'admin',
            'email': 'admin@avppalace.com',
            'password_hash': generate_password_hash('ValidPass!99', method='scrypt'),
            'role': 'Admin',
            'status': 'Active',
        }

        token = _extract_csrf_token(self.client.get('/login').data.decode('utf-8'))
        with patch('routes.auth.get_db_connection', return_value=mock_conn):
            res_evil = self.client.post(
                '/login?next=//evil.com',
                data={'csrf_token': token, 'username': 'admin', 'password': 'ValidPass!99'},
                follow_redirects=False,
            )
            self.assertEqual(res_evil.status_code, 302)
            self.assertTrue(res_evil.headers['Location'].endswith('/dashboard'))

            self.client.get('/logout')
            token2 = _extract_csrf_token(self.client.get('/login').data.decode('utf-8'))
            res_safe = self.client.post(
                '/login?next=/rooms/',
                data={'csrf_token': token2, 'username': 'admin', 'password': 'ValidPass!99'},
                follow_redirects=False,
            )
            self.assertEqual(res_safe.status_code, 302)
            self.assertTrue(res_safe.headers['Location'].endswith('/rooms/'))

    def test_production_requires_strong_secret_key(self):
        """Production startup must refuse missing, default, or short SECRET_KEY."""
        with patch.object(Config, 'IS_PRODUCTION', True), patch.object(Config, 'SECRET_KEY', ''):
            with self.assertRaises(RuntimeError):
                create_app()

        with patch.object(Config, 'IS_PRODUCTION', True), patch.object(Config, 'SECRET_KEY', 'short-key'):
            with self.assertRaises(RuntimeError):
                create_app()

        with patch.object(Config, 'IS_PRODUCTION', True), patch.object(Config, 'SECRET_KEY', 'A' * 40):
            prod_app = create_app()
            self.assertTrue(prod_app.config['IS_PRODUCTION'])

    def test_server_side_login_rate_limiting_across_fresh_cookies(self):
        """Repeated failed logins from fresh clients (no cookies) must trigger 429 without locking other users."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchone.return_value = None

        with patch('routes.auth.get_db_connection', return_value=mock_conn):
            for _ in range(5):
                fresh_client = app.test_client()
                tok = _extract_csrf_token(fresh_client.get('/login').data.decode('utf-8'))
                res = fresh_client.post(
                    '/login',
                    data={'csrf_token': tok, 'username': 'target_user', 'password': 'bad'},
                    environ_base={'REMOTE_ADDR': '198.51.100.42'},
                )
                self.assertEqual(res.status_code, 200)

            # 6th attempt from a brand-new cookie jar must still be blocked (429)
            attacker_client = app.test_client()
            tok6 = _extract_csrf_token(attacker_client.get('/login').data.decode('utf-8'))
            blocked = attacker_client.post(
                '/login',
                data={'csrf_token': tok6, 'username': 'target_user', 'password': 'bad'},
                environ_base={'REMOTE_ADDR': '198.51.100.42'},
            )
            self.assertEqual(blocked.status_code, 429)

            # Different username on same IP is not locked out by target_user's typos
            other_client = app.test_client()
            tok_other = _extract_csrf_token(other_client.get('/login').data.decode('utf-8'))
            other_res = other_client.post(
                '/login',
                data={'csrf_token': tok_other, 'username': 'other_staff', 'password': 'bad'},
                environ_base={'REMOTE_ADDR': '198.51.100.42'},
            )
            self.assertEqual(other_res.status_code, 200)

    def test_tidb_ssl_configuration(self):
        """SSL helper and execute_script must configure TLS when DB_SSL_MODE is enabled."""
        with patch.object(Config, 'DB_SSL_MODE', ''), patch.object(Config, 'DB_SSL_CA', ''):
            self.assertEqual(db_module._build_ssl_kwargs(), {})

        with patch.object(Config, 'DB_SSL_MODE', 'VERIFY_IDENTITY'), patch.object(Config, 'DB_SSL_CA', ''):
            ssl_kw = db_module._build_ssl_kwargs()
            self.assertTrue(ssl_kw.get('ssl_verify_cert'))
            self.assertTrue(ssl_kw.get('ssl_verify_identity'))
            self.assertTrue(ssl_kw.get('ssl_ca'))

            mock_conn = MagicMock()
            with patch('database.db.mysql.connector.connect', return_value=mock_conn) as mock_connect, \
                 patch('database.db.get_db_connection', return_value=mock_conn):
                schema_path = os.path.join(os.path.dirname(__file__), '..', 'database', 'schema.sql')
                self.assertTrue(db_module.execute_script(os.path.abspath(schema_path)))
                self.assertTrue(mock_connect.call_args.kwargs.get('ssl_verify_identity'))


if __name__ == '__main__':
    unittest.main()
