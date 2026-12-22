from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash

from app import db


class Employee(UserMixin, db.Model):
    __tablename__ = "employees"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    department = db.Column(db.String(100), nullable=False, default="General")
    title = db.Column(db.String(100), nullable=False, default="Employee")
    profile_picture = db.Column(db.String(500))
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    attendance = db.relationship("Attendance", back_populates="employee")

    @property
    def role(self):
        return "employee"

    def get_id(self):
        return f"e:{self.id}"

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Admin(UserMixin, db.Model):
    __tablename__ = "admins"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    @property
    def role(self):
        return "admin"

    def get_id(self):
        return f"a:{self.id}"

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (db.UniqueConstraint("employee_id", "work_date", name="uq_attendance_employee_date"),)

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(
        db.Integer, db.ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    work_date = db.Column(db.Date, nullable=False, index=True, default=date.today)
    check_in = db.Column(db.DateTime, nullable=False)
    check_out = db.Column(db.DateTime)
    status = db.Column(db.String(16), nullable=False, default="Present")
    employee = db.relationship("Employee", back_populates="attendance")
    breaks = db.relationship("BreakEntry", back_populates="attendance", cascade="all, delete-orphan")

    @property
    def break_seconds(self):
        now = datetime.now()
        return sum(
            max(0, int(((entry.ended_at or now) - entry.started_at).total_seconds()))
            for entry in self.breaks
        )

    @property
    def worked_seconds(self):
        end = self.check_out or datetime.now()
        return max(0, int((end - self.check_in).total_seconds()) - self.break_seconds)

    @property
    def worked_hours(self):
        return self.worked_seconds / 3600

    @property
    def open_break(self):
        return next((entry for entry in self.breaks if entry.ended_at is None), None)


class BreakEntry(db.Model):
    __tablename__ = "break_entries"

    id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(
        db.Integer, db.ForeignKey("attendance.id", ondelete="CASCADE"), nullable=False, index=True
    )
    started_at = db.Column(db.DateTime, nullable=False)
    ended_at = db.Column(db.DateTime)
    attendance = db.relationship("Attendance", back_populates="breaks")


class LeaveRequest(db.Model):
    __tablename__ = "leave_requests"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(
        db.Integer, db.ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="Pending")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    employee = db.relationship("Employee")
