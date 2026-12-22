from urllib.parse import urljoin, urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from app.models import Admin, Employee

bp = Blueprint("auth", __name__)


def _safe_next_url(target):
    if not target:
        return None
    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))
    if redirect_url.scheme in ("http", "https") and host_url.netloc == redirect_url.netloc:
        return target
    return None


@bp.route("/login", methods=["GET", "POST"])
def employee_login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.role == "admin" else "employee.dashboard"))
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        user = Employee.query.filter(
            db_or(
                Employee.employee_id == identity,
                Employee.email == identity.lower(),
            )
        ).first()
        if user and user.is_active and user.check_password(password):
            login_user(user, remember=request.form.get("remember") == "on")
            return redirect(_safe_next_url(request.args.get("next")) or url_for("employee.dashboard"))
        flash("The employee ID/email or password is incorrect.", "error")
    return render_template("login.html", admin=False)


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.role == "admin" else "employee.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = Admin.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=request.form.get("remember") == "on")
            return redirect(_safe_next_url(request.args.get("next")) or url_for("admin.dashboard"))
        flash("The admin email or password is incorrect.", "error")
    return render_template("login.html", admin=True)


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        flash(
            "For account security, password resets are handled by your company administrator. "
            "Please contact your administrator to reset your password.",
            "info",
        )
        return redirect(url_for("auth.forgot_password"))
    return render_template("forgot_password.html")


@bp.post("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.employee_login"))


def db_or(*conditions):
    from sqlalchemy import or_

    return or_(*conditions)
