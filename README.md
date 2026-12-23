# Northstar Office Attendance

A responsive employee attendance and admin portal built with Flask and MySQL. Employee and admin passwords are stored as Werkzeug password hashes. Employees can record daily check-in/out and breaks; administrators can manage employee accounts, review daily and monthly attendance, approve or decline leave requests, and export reports as CSV.

## Requirements

- Python 3.10 or newer
- MySQL 8.0 or newer
- VS Code with the Python extension

## Setup in VS Code

1. Open this project folder in VS Code and create/activate a virtual environment in the integrated terminal:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install the packages:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Create the database and a restricted MySQL account. Replace the password with a strong, unique value:

   ```sql
   CREATE DATABASE office_attendance CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'attendance_user'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
   GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
     ON office_attendance.* TO 'attendance_user'@'localhost';
   FLUSH PRIVILEGES;
   ```

   Alternatively, run `database/schema.sql` in MySQL Workbench (then create the application user and grant access as above).

4. Copy `.env.example` to `.env` in PowerShell and set a private Flask secret and your MySQL credentials:

   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Use the generated value for `FLASK_SECRET_KEY` and set `DATABASE_URL`, for example:

   ```text
   DATABASE_URL=mysql+pymysql://attendance_user:your-password@localhost:3306/office_attendance?charset=utf8mb4
   ```

   URL-encode special characters in the database password. Keep `.env` private and do not commit it.

5. Create the tables. Either execute `database/schema.sql` in MySQL Workbench or run:

   ```powershell
   flask --app run.py init-db
   ```

6. Create the first administrator interactively (the password is entered without echo and must be at least 12 characters):

   ```powershell
   flask --app run.py create-admin
   ```

7. Start the development server:

   ```powershell
   flask --app run.py run --debug
   ```

   Open `http://127.0.0.1:5000/login` for employees or `http://127.0.0.1:5000/admin/login` for administrators. Add employee accounts from the admin dashboard; there is no public sign-up.

## Attendance rules and safeguards

- One attendance record per employee per local calendar day; a database uniqueness constraint also prevents duplicate check-ins.
- Check-in after `OFFICE_CHECK_IN_DEADLINE` (default `09:15`) is marked **Late**. A completed shift with less than `HALF_DAY_HOURS` (default `4`) of net work time is **Half-Day**. Otherwise it is **Present**.
- Work time excludes recorded breaks. Check-out is blocked while a break is open.
- Employees may only access their own attendance routes. Admin and employee routes require separate authenticated roles. All form posts use CSRF protection.
- Deleting an employee in the admin UI deactivates their account, preserving historical attendance and leave data.
- Password-help requests direct employees to their administrator; automatic email delivery/reset is not configured.
- The admin dashboard's "not checked in" count is a live count, not an end-of-day Absent verdict. Monthly **Absent** is estimated from weekdays through today for active employees, after stored attendance and approved leave are subtracted; company holidays and employee start/end dates beyond account creation are not configured.

## Production notes

Set `FLASK_DEBUG=false` and `SESSION_COOKIE_SECURE=true`, use HTTPS, keep a strong secret in the host's environment, and configure the database account with least privilege. The app stores local naive datetimes; run the application and MySQL using the company's chosen office timezone. Configure backups and a production WSGI server before deployment. Do not expose Flask's development server to the public internet.
