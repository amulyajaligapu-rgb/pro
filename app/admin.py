import csv
import io
from datetime import date, timedelta
from functools import wraps

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import extract, or_
from werkzeug.security import generate_password_hash

from app import db
from app.models import Attendance, Employee, LeaveRequest

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _parse_report_period():
    try:
        period = request.args.get("period", "")
        if period:
            year, month = (int(value) for value in period.split("-", 1))
        else:
            year = int(request.args.get("year", date.today().year))
            month = int(request.args.get("month", date.today().month))
        if not 2000 <= year <= 2100 or not 1 <= month <= 12:
            raise ValueError
        return year, month
    except (TypeError, ValueError):
        return date.today().year, date.today().month


@bp.get("")
@bp.get("/")
@admin_required
def dashboard():
    today = date.today()
    year, month = _parse_report_period()
    search = request.args.get("q", "").strip()
    employee_query = Employee.query
    if search:
        like = f"%{search}%"
        employee_query = employee_query.filter(
            or_(Employee.name.ilike(like), Employee.employee_id.ilike(like))
        )
    employees = employee_query.order_by(Employee.name).all()
    records = (
        Attendance.query.filter_by(work_date=today)
        .join(Employee)
        .order_by(Employee.name)
        .all()
    )
    monthly = (
        Attendance.query.filter(
            extract("year", Attendance.work_date) == year,
            extract("month", Attendance.work_date) == month,
        )
        .join(Employee)
        .order_by(Attendance.work_date.desc(), Employee.name)
        .all()
    )
    summary = {
        status: sum(record.status == status for record in monthly)
        for status in ("Present", "Late", "Half-Day")
    }
    month_start = date(year, month, 1)
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    report_end = min(today, next_month - timedelta(days=1))
    expected_days = []
    day = month_start
    while day <= report_end:
        if day.weekday() < 5:
            expected_days.append(day)
        day += timedelta(days=1)
    active_employees = Employee.query.filter_by(is_active=True).all()
    recorded_pairs = {(record.employee_id, record.work_date) for record in monthly}
    approved_leaves = LeaveRequest.query.filter_by(status="Approved").filter(
        LeaveRequest.start_date < next_month,
        LeaveRequest.end_date >= month_start,
    ).all()
    leave_pairs = set()
    for leave in approved_leaves:
        leave_day = max(leave.start_date, month_start)
        leave_end = min(leave.end_date, report_end)
        while leave_day <= leave_end:
            leave_pairs.add((leave.employee_id, leave_day))
            leave_day += timedelta(days=1)
    absent = 0
    for person in active_employees:
        employment_start = person.created_at.date()
        absent += sum(
            (person.id, workday) not in recorded_pairs
            and (person.id, workday) not in leave_pairs
            and workday >= employment_start
            for workday in expected_days
        )
    summary["Absent"] = absent
    leave_requests = LeaveRequest.query.filter_by(status="Pending").order_by(LeaveRequest.created_at).all()
    return render_template(
        "admin_dashboard.html",
        employees=employees,
        records=records,
        monthly=monthly,
        summary=summary,
        year=year,
        month=month,
        search=search,
        active_count=Employee.query.filter_by(is_active=True).count(),
        present_count=len(records),
        leave_requests=leave_requests,
    )


@bp.route("/employees/new", methods=["GET", "POST"])
@admin_required
def add_employee():
    if request.method == "POST":
        values = _employee_form_values()
        errors = _validate_employee(values, creating=True)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("employee_form.html", employee=None, values=values)
        employee = Employee(
            employee_id=values["employee_id"],
            name=values["name"],
            email=values["email"],
            department=values["department"],
            title=values["title"],
            profile_picture=values["profile_picture"] or None,
            password_hash=generate_password_hash(values["password"]),
        )
        db.session.add(employee)
        db.session.commit()
        flash(f"Employee {employee.name} was added.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("employee_form.html", employee=None, values={})


@bp.route("/employees/<int:employee_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_employee(employee_id):
    employee = db.get_or_404(Employee, employee_id)
    if request.method == "POST":
        values = _employee_form_values()
        errors = _validate_employee(values, creating=False, employee=employee)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("employee_form.html", employee=employee, values=values)
        employee.employee_id = values["employee_id"]
        employee.name = values["name"]
        employee.email = values["email"]
        employee.department = values["department"]
        employee.title = values["title"]
        employee.profile_picture = values["profile_picture"] or None
        if values["password"]:
            employee.password_hash = generate_password_hash(values["password"])
        employee.is_active = values.get("is_active") == "on"
        db.session.commit()
        flash(f"Employee {employee.name} was updated.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("employee_form.html", employee=employee, values={})


@bp.post("/employees/<int:employee_id>/delete")
@admin_required
def deactivate_employee(employee_id):
    employee = db.get_or_404(Employee, employee_id)
    employee.is_active = False
    db.session.commit()
    flash(f"{employee.name}'s account was deactivated; historical records are retained.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/leave/<int:request_id>/status")
@admin_required
def update_leave(request_id):
    leave = db.get_or_404(LeaveRequest, request_id)
    status = request.form.get("status")
    if status not in ("Approved", "Declined"):
        abort(400)
    leave.status = status
    db.session.commit()
    flash(f"Leave request {status.lower()}.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.get("/reports.csv")
@admin_required
def export_csv():
    year, month = _parse_report_period()
    records = (
        Attendance.query.filter(
            extract("year", Attendance.work_date) == year,
            extract("month", Attendance.work_date) == month,
        )
        .join(Employee)
        .order_by(Attendance.work_date, Employee.name)
        .all()
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Employee ID", "Employee name", "Department", "Date", "Check-in", "Check-out", "Break (hours)", "Work (hours)", "Status"]
    )
    for record in records:
        writer.writerow(
            [
                _csv_safe(record.employee.employee_id),
                _csv_safe(record.employee.name),
                _csv_safe(record.employee.department),
                record.work_date.isoformat(),
                record.check_in.strftime("%H:%M:%S"),
                record.check_out.strftime("%H:%M:%S") if record.check_out else "",
                f"{record.break_seconds / 3600:.2f}",
                f"{record.worked_hours:.2f}",
                record.status,
            ]
        )
    filename = f"attendance-{year}-{month:02d}.csv"
    return Response(
        "\ufeff" + output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def _csv_safe(value):
    value = str(value)
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _employee_form_values():
    return {
        "employee_id": request.form.get("employee_id", "").strip(),
        "name": request.form.get("name", "").strip(),
        "email": request.form.get("email", "").strip().lower(),
        "department": request.form.get("department", "").strip(),
        "title": request.form.get("title", "").strip(),
        "profile_picture": request.form.get("profile_picture", "").strip(),
        "password": request.form.get("password", ""),
        "is_active": request.form.get("is_active"),
    }


def _validate_employee(values, creating, employee=None):
    errors = []
    for field, label, maximum in (
        ("employee_id", "Employee ID", 32),
        ("name", "Name", 120),
        ("email", "Email", 254),
        ("department", "Department", 100),
        ("title", "Job title", 100),
    ):
        value = values[field]
        if not value or len(value) > maximum:
            errors.append(f"{label} is required and must be at most {maximum} characters.")
    if values["email"] and ("@" not in values["email"] or "." not in values["email"].rsplit("@", 1)[-1]):
        errors.append("Enter a valid email address.")
    if values["password"] and len(values["password"]) < 12:
        errors.append("Passwords must contain at least 12 characters.")
    if creating and not values["password"]:
        errors.append("An initial password is required.")
    duplicate_id = Employee.query.filter_by(employee_id=values["employee_id"]).first()
    duplicate_email = Employee.query.filter_by(email=values["email"]).first()
    if duplicate_id and (employee is None or duplicate_id.id != employee.id):
        errors.append("That employee ID is already in use.")
    if duplicate_email and (employee is None or duplicate_email.id != employee.id):
        errors.append("That email address is already in use.")
    return errors
