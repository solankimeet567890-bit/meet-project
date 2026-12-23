# BloodLink — Blood Bank Management System (Donor Dashboard)

A full-stack, responsive **Blood Bank Management System – Donor Portal** built with **Python Django**, **MySQL** (via `PyMySQL`), **Bootstrap 5**, **HTML5/CSS3**, and **JavaScript**.

---

## Project Structure

```text
bloodbank_system/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── sql/
│   └── mysql_setup.sql
├── bloodbank_project/
│   ├── __init__.py                  # Registers PyMySQL as MySQLdb
│   ├── settings.py                  # MySQL & security configuration
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── donors/
│   ├── admin.py                     # Admin management & blood group verification actions
│   ├── apps.py
│   ├── forms.py                     # Login, Registration, Profile Update, Password Change forms
│   ├── middleware.py                # Prevents caching of authenticated pages
│   ├── models.py                    # Donor, DonorProfile, BloodDonationRecord, VerificationRequest
│   ├── tests.py                     # Comprehensive automated test suite
│   ├── urls.py
│   ├── views.py
│   ├── migrations/
│   │   └── 0001_initial.py
│   └── management/
│       └── commands/
│           └── seed_sample_data.py  # Creates sample donors and donation history
├── templates/
│   ├── base_auth.html
│   ├── base_dashboard.html
│   ├── partials/
│   │   ├── _messages.html
│   │   └── _sidebar.html
│   └── donors/
│       ├── login.html
│       ├── register.html
│       ├── dashboard.html
│       ├── profile.html
│       ├── donations.html
│       └── change_password.html
├── static/
│   ├── css/
│   │   └── styles.css
│   └── js/
│       └── main.js
└── media/
    └── profile_pics/
```

---

## Key Features

1. **Donor Dashboard**
   - Personalized welcome banner with Donor ID and 56-day eligibility indicator
   - Blood group card with verification status (`Verified`, `Pending Verification`, `Unverified`)
   - Total donation history count, units, and volume (`mL`)
   - Last blood donation date & next eligible date
   - Dynamic profile completion percentage with checklist
   - Quick navigation menu and recent blood donation table

2. **My Profile**
   - Read-only **Username** and **Email Address** (locked in UI and enforced server-side)
   - Editable personal info, phone number, date of birth (18–80 age validation), gender, address/location, emergency contact, medical notes, and profile picture (live JS preview + Pillow validation)
   - Blood group update workflow subject to clinical verification (`BloodGroupVerificationRequest`)

3. **Change Password**
   - Current password verification, new password + confirmation
   - Show/Hide password eye toggles on all password inputs
   - Real-time password strength meter and 5-rule checklist
   - Secure PBKDF2 SHA-256 hashing (`update_session_auth_hash` keeps session safe)

4. **Secure Logout & Session Protection**
   - POST-only CSRF-protected logout button
   - Destroys session, redirects to Login page with confirmation message
   - `NoCacheAuthenticatedMiddleware` blocks stale browser Back-button views after logout

---

## Installation & MySQL Setup Instructions

### 1. Prerequisites
- Python 3.10+
- MySQL Server 8.0+ (or MariaDB 10.6+)

### 2. Create Virtual Environment & Install Dependencies
```bash
cd bloodbank_system
python -m venv .venv
```

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure MySQL Database
Run the SQL setup script using your MySQL root account:
```bash
mysql -u root -p < sql/mysql_setup.sql
```
This creates the `bloodbank_db` database (`utf8mb4`) and grants privileges to `bloodbank_user`.

### 4. Configure Environment Variables
Copy `.env.example` to `.env` and adjust credentials if needed:
```bash
cp .env.example .env
```

Default `.env` values for MySQL:
```env
DB_ENGINE=mysql
DB_NAME=bloodbank_db
DB_USER=bloodbank_user
DB_PASSWORD=StrongPassword@2026
DB_HOST=127.0.0.1
DB_PORT=3306
```

*(Note: For quick local evaluation without a running MySQL server, you can temporarily set `DB_ENGINE=sqlite` in `.env`.)*

### 5. Apply Migrations & Seed Sample Data
```bash
python manage.py migrate
python manage.py seed_sample_data
```

*(Optional)* Create a Django superuser to verify blood group requests in `/admin/`:
```bash
python manage.py createsuperuser
```

---

## Running & Testing the Application

### Start the Development Server
```bash
python manage.py runserver
```
Open your browser at: `http://127.0.0.1:8000/`

### Sample Donor Account for Testing
- **Username:** `john_donor`
- **Password:** `Donor@2026!`
- *(Secondary test account: `sarah_donor` / `Donor@2026!`)*

### Run Automated Test Suite
```bash
python manage.py test
```
