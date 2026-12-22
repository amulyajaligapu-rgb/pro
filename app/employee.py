from datetime import date, datetime, time

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import extract
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import Attendance, BreakEntry, LeaveRequest

bp = Blueprint("employee", __name__)


def employee_required(view):
    from functools import wraps

    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "employee":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _refresh_status(attendance):
    deadline = time.fromisoformat(current_app.config["OFFICE_CHECK_IN_DEADLINE"])
    attendance.status = "Late" if attendance.check_in.time() > deadline else "Present"
    if attendance.check_out and attendance.worked_hours < current_app.config["HALF_DAY_HOURS"]:
        attendance.status = "Half-Day"


@bp.get("/")
@employee_required
def dashboard():
    today = date.today()
    attendance = Attendance.query.filter_by(employee_id=current_user.id, work_date=today).first()
    month_records = (
        Attendance.query.filter(
            Attendance.employee_id == current_user.id,
            extract("year", Attendance.work_date) == today.year,
            extract("month", Attendance.work_date) == today.month,
        )
        .order_by(Attendance.work_date.desc())
        .all()
    )
    summary = {
        status: sum(record.status == status for record in month_records)
        for status in ("Present", "Late", "Half-Day")
    }
    leave_requests = (
        LeaveRequest.query.filter_by(employee_id=current_user.id)
        .order_by(LeaveRequest.created_at.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "employee_dashboard.html",
        attendance=attendance,
        history=month_records,
        summary=summary,
        leave_requests=leave_requests,
        now=datetime.now(),
    )


@bp.post("/attendance/check-in")
@employee_required
def check_in():
    today = date.today()
    exists = Attendance.query.filter_by(employee_id=current_user.id, work_date=today).first()
    if exists:
        flash("You already checked in today.", "info")
    else:
        attendance = Attendance(employee_id=current_user.id, work_date=today, check_in=datetime.now())
        _refresh_status(attendance)
        db.session.add(attendance)
        try:
            db.session.commit()
            flash("Check-in recorded. Have a productive day!", "success")
        except IntegrityError:
            db.session.rollback()
            flash("You already checked in today.", "info")
    return redirect(url_for("employee.dashboard"))


@bp.post("/attendance/check-out")
@employee_required
def check_out():
    attendance = Attendance.query.filter_by(
        employee_id=current_user.id, work_date=date.today()
    ).first()
    if not attendance:
        flash("Check in before checking out.", "error")
    elif attendance.check_out:
        flash("You have already checked out today.", "info")
    elif attendance.open_break:
        flash("End your active break before checking out.", "error")
    else:
        attendance.check_out = datetime.now()
        _refresh_status(attendance)
        db.session.commit()
        flash("Check-out recorded. Your attendance has been updated.", "success")
    return redirect(url_for("employee.dashboard"))


@bp.post("/attendance/break/start")
@employee_required
def start_break():
    attendance = Attendance.query.filter_by(
        employee_id=current_user.id, work_date=date.today()
    ).first()
    if not attendance or attendance.check_out:
        flash("You need an active check-in to start a break.", "error")
    elif attendance.open_break:
        flash("A break is already in progress.", "info")
    else:
        attendance.breaks.append(BreakEntry(started_at=datetime.now()))
        db.session.commit()
        flash("Break started.", "success")
    return redirect(url_for("employee.dashboard"))


@bp.post("/attendance/break/end")
@employee_required
def end_break():
    attendance = Attendance.query.filter_by(
        employee_id=current_user.id, work_date=date.today()
    ).first()
    if not attendance or not attendance.open_break:
        flash("There is no active break to end.", "error")
    else:
        attendance.open_break.ended_at = datetime.now()
        db.session.commit()
        flash("Break ended.", "success")
    return redirect(url_for("employee.dashboard"))


@bp.post("/leave/request")
@employee_required
def request_leave():
    try:
        start_date = date.fromisoformat(request.form.get("start_date", ""))
        end_date = date.fromisoformat(request.form.get("end_date", ""))
    except ValueError:
        flash("Choose valid start and end dates.", "error")
        return redirect(url_for("employee.dashboard") + "#leave")
    reason = request.form.get("reason", "").strip()
    if start_date < date.today() or end_date < start_date:
        flash("Leave dates must be valid and cannot start in the past.", "error")
    elif not reason or len(reason) > 500:
        flash("Add a reason of up to 500 characters.", "error")
    else:
        db.session.add(
            LeaveRequest(
                employee_id=current_user.id,
                start_date=start_date,
                end_date=end_date,
                reason=reason,
            )
        )
        db.session.commit()
        flash("Your leave request was submitted for review.", "success")
    return redirect(url_for("employee.dashboard") + "#leave")


@bp.get("/api/clock")
@employee_required
def clock():
    return jsonify({"now": datetime.now().strftime("%H:%M:%S"), "date": date.today().isoformat()})
