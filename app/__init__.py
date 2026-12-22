from flask import Flask
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_sqlalchemy import SQLAlchemy

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set FLASK_SECRET_KEY in your environment before starting the app.")
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault("SESSION_COOKIE_SECURE", False)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = "auth.employee_login"
    login_manager.login_message_category = "info"

    from app import admin, auth, employee
    from app.models import Admin, Employee

    app.register_blueprint(auth.bp)
    app.register_blueprint(employee.bp)
    app.register_blueprint(admin.bp)

    @login_manager.user_loader
    def load_user(user_id):
        try:
            kind, raw_id = user_id.split(":", 1)
            if kind == "e":
                return db.session.get(Employee, int(raw_id))
            if kind == "a":
                return db.session.get(Admin, int(raw_id))
        except (ValueError, TypeError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        from flask import redirect, request, url_for

        endpoint = "auth.admin_login" if request.path.startswith("/admin") else "auth.employee_login"
        return redirect(url_for(endpoint, next=request.url))

    @app.before_request
    def reject_deactivated_employee():
        from flask import redirect, url_for
        from flask_login import current_user, logout_user

        if (
            current_user.is_authenticated
            and getattr(current_user, "role", None) == "employee"
            and not current_user.is_active
        ):
            logout_user()
            return redirect(url_for("auth.employee_login"))

    @app.cli.command("init-db")
    def init_db():
        """Create tables from the application models."""
        db.create_all()
        print("Database tables are ready.")

    @app.cli.command("create-admin")
    def create_admin():
        """Create the first administrator interactively."""
        import getpass

        from werkzeug.security import generate_password_hash

        email = input("Admin email: ").strip().lower()
        name = input("Admin name: ").strip()
        password = getpass.getpass("Password (12+ characters): ")
        if len(password) < 12:
            raise SystemExit("Password must contain at least 12 characters.")
        if Admin.query.filter_by(email=email).first():
            raise SystemExit("An administrator with that email already exists.")
        db.session.add(
            Admin(name=name, email=email, password_hash=generate_password_hash(password))
        )
        db.session.commit()
        print("Administrator created.")

    return app
