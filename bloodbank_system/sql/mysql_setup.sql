-- MySQL Database Setup Script for Blood Bank Management System
-- Run as MySQL root/admin user:
--   mysql -u root -p < sql/mysql_setup.sql

CREATE DATABASE IF NOT EXISTS bloodbank_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'bloodbank_user'@'localhost' IDENTIFIED BY 'StrongPassword@2026';
CREATE USER IF NOT EXISTS 'bloodbank_user'@'127.0.0.1' IDENTIFIED BY 'StrongPassword@2026';

GRANT ALL PRIVILEGES ON bloodbank_db.* TO 'bloodbank_user'@'localhost';
GRANT ALL PRIVILEGES ON bloodbank_db.* TO 'bloodbank_user'@'127.0.0.1';

FLUSH PRIVILEGES;
