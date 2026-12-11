import os
import logging
from flask import Flask, render_template, session, redirect, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config
from database.db import test_connection

csrf = CSRFProtect()

_INSECURE_SECRET_KEYS = {
    "",
    "avp_palace_hotel_default_secret_key_change_me",
    "avp_palace_hotel_super_secure_secret_key_2026",
    "changeme",
    "secret",
}

def _validate_production_secret(app):
    """Fail fast in production if SECRET_KEY is missing, weak, or a known placeholder."""
    if not app.config.get("IS_PRODUCTION"):
        return
    secret = (app.config.get("SECRET_KEY") or "").strip()
    if secret in _INSECURE_SECRET_KEYS or len(secret) < 32:
        raise RuntimeError(
            "Production startup blocked: a strong random SECRET_KEY (>= 32 characters) must be configured via environment variables."
        )

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
)
logger = logging.getLogger("avp_palace")

def create_app():
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    _validate_production_secret(app)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    csrf.init_app(app)

    # Context processor fo                  1r global brand variables in all Jinja templates
    @app.context_processor
    def inject_brand():
        return {
            "config": Config,
            "current_user_name": session.get("user_name"),
            "current_user_role": session.get("user_role")
        }

    # Register Route Blueprints
    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.users import users_bp
    from routes.customers import customers_bp
    from routes.rooms import rooms_bp
    from routes.bookings import bookings_bp
    from routes.checkin_checkout import checkin_checkout_bp
    from routes.payments import payments_bp
    from routes.dining import dining_bp
    from routes.housekeeping import housekeeping_bp
    from routes.guest_portal import guest_bp
    from routes.reports import reports_bp
    from routes.concierge import concierge_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(rooms_bp)
    app.register_blueprint(bookings_bp)
    app.register_blueprint(checkin_checkout_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(dining_bp)
    app.register_blueprint(housekeeping_bp)
    app.register_blueprint(guest_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(concierge_bp)

    # Error Handlers
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal 500 error encountered: {error}")
        return render_template("errors/500.html"), 500

    @app.route("/health")
    def health():
        db_ok, msg = test_connection()
        return {
            "status": "healthy" if db_ok else "unhealthy",
            "database_connected": db_ok,
            "database_message": msg,
            "hotel": Config.HOTEL_NAME
        }, (200 if db_ok else 503)

    return app

app = create_app()

if __name__ == "__main__":
    db_connected, db_message = test_connection()
    if db_connected:
        print("✓ Connected to MySQL database:", Config.DB_NAME)
    else:
        print("⚠ MySQL connection warning:", db_message)
        print("  Ensure MySQL is running and check your .env configuration.")

    port = int(os.getenv("PORT", 5000))
    debug_mode = (not Config.IS_PRODUCTION) and (os.getenv("FLASK_DEBUG", "1") == "1")
    print(f"★ AVP PALACE HOTEL MANAGEMENT SYSTEM running at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=debug_mode)

