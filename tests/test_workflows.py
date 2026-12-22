import unittest
from datetime import date

from werkzeug.security import generate_password_hash

from app import create_app, db
from app.models import Admin, Attendance, Employee


class TestConfig:
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False
    OFFICE_CHECK_IN_DEADLINE = "23:59"
    HALF_DAY_HOURS = 4
    TESTING = True


class AttendanceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            self.employee = Employee(
                employee_id="NS-1042",
                name="Riley Morgan",
                email="riley@example.test",
                department="Design",
                title="Product Designer",
                password_hash=generate_password_hash("employee-test-password"),
            )
            self.admin = Admin(
                name="Alex Admin",
                email="admin@example.test",
                password_hash=generate_password_hash("admin-test-password"),
            )
            db.session.add_all([self.employee, self.admin])
            db.session.commit()
            self.employee_pk = self.employee.id
        self.addCleanup(self._drop_database)

    def _drop_database(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def test_employee_check_in_break_check_out_and_history(self):
        response = self.client.post(
            "/login",
            data={"identity": "NS-1042", "password": "employee-test-password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/", response.location)

        self.assertEqual(self.client.post("/attendance/check-in").status_code, 302)
        self.assertEqual(self.client.post("/attendance/check-in").status_code, 302)
        self.assertEqual(self.client.post("/attendance/break/start").status_code, 302)
        self.assertEqual(self.client.post("/attendance/check-out").status_code, 302)
        self.assertEqual(self.client.post("/attendance/break/end").status_code, 302)
        self.assertEqual(self.client.post("/attendance/check-out").status_code, 302)

        with self.app.app_context():
            records = Attendance.query.filter_by(employee_id=self.employee_pk, work_date=date.today()).all()
            self.assertEqual(len(records), 1)
            self.assertIsNotNone(records[0].check_out)
            self.assertIsNotNone(records[0].breaks[0].ended_at)
        dashboard = self.client.get("/")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Attendance history", dashboard.data)
        self.assertIn(b"Workday complete", dashboard.data)

    def test_admin_dashboard_search_and_csv_export(self):
        self.client.post(
            "/login",
            data={"identity": "NS-1042", "password": "employee-test-password"},
        )
        self.client.post("/attendance/check-in")
        self.client.post("/attendance/check-out")
        self.client.post("/logout")

        response = self.client.post(
            "/admin/login",
            data={"email": "admin@example.test", "password": "admin-test-password"},
        )
        self.assertEqual(response.status_code, 302)
        dashboard = self.client.get("/admin/?q=NS-1042")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Riley Morgan", dashboard.data)
        self.assertIn(b"Monthly report", dashboard.data)

        report = self.client.get(f"/admin/reports.csv?year={date.today().year}&month={date.today().month}")
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"Employee ID,Employee name", report.data)
        self.assertIn(b"NS-1042", report.data)

    def test_admin_role_is_required_for_employee_management(self):
        response = self.client.get("/admin/employees/new")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login", response.location)

    def test_admin_creates_employee_with_hashed_password(self):
        self.client.post(
            "/admin/login",
            data={"email": "admin@example.test", "password": "admin-test-password"},
        )
        response = self.client.post(
            "/admin/employees/new",
            data={
                "employee_id": "NS-2048",
                "name": "Jordan Lee",
                "email": "jordan@example.test",
                "department": "Engineering",
                "title": "Developer",
                "profile_picture": "",
                "password": "new-employee-password",
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            employee = Employee.query.filter_by(employee_id="NS-2048").one()
            self.assertNotEqual(employee.password_hash, "new-employee-password")
            self.assertTrue(employee.check_password("new-employee-password"))

    def test_deactivated_employee_session_is_revoked(self):
        employee_client = self.app.test_client()
        employee_client.post(
            "/login",
            data={"identity": "riley@example.test", "password": "employee-test-password"},
        )
        self.client.post(
            "/admin/login",
            data={"email": "admin@example.test", "password": "admin-test-password"},
        )
        self.client.post(f"/admin/employees/{self.employee_pk}/delete")
        response = employee_client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)


if __name__ == "__main__":
    unittest.main()
