CREATE DATABASE IF NOT EXISTS office_attendance
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE office_attendance;

CREATE TABLE IF NOT EXISTS employees (
  id INT AUTO_INCREMENT PRIMARY KEY,
  employee_id VARCHAR(32) NOT NULL UNIQUE,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(254) NOT NULL UNIQUE,
  department VARCHAR(100) NOT NULL DEFAULT 'General',
  title VARCHAR(100) NOT NULL DEFAULT 'Employee',
  profile_picture VARCHAR(500),
  password_hash VARCHAR(255) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_employees_employee_id (employee_id),
  INDEX ix_employees_email (email)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS admins (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(254) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_admins_email (email)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS attendance (
  id INT AUTO_INCREMENT PRIMARY KEY,
  employee_id INT NOT NULL,
  work_date DATE NOT NULL,
  check_in DATETIME NOT NULL,
  check_out DATETIME,
  status VARCHAR(16) NOT NULL DEFAULT 'Present',
  CONSTRAINT fk_attendance_employee FOREIGN KEY (employee_id)
    REFERENCES employees(id) ON DELETE RESTRICT,
  CONSTRAINT uq_attendance_employee_date UNIQUE (employee_id, work_date),
  INDEX ix_attendance_employee_id (employee_id),
  INDEX ix_attendance_work_date (work_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS break_entries (
  id INT AUTO_INCREMENT PRIMARY KEY,
  attendance_id INT NOT NULL,
  started_at DATETIME NOT NULL,
  ended_at DATETIME,
  CONSTRAINT fk_break_attendance FOREIGN KEY (attendance_id)
    REFERENCES attendance(id) ON DELETE CASCADE,
  INDEX ix_break_entries_attendance_id (attendance_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS leave_requests (
  id INT AUTO_INCREMENT PRIMARY KEY,
  employee_id INT NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  reason VARCHAR(500) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'Pending',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_leave_employee FOREIGN KEY (employee_id)
    REFERENCES employees(id) ON DELETE RESTRICT,
  INDEX ix_leave_requests_employee_id (employee_id)
) ENGINE=InnoDB;
