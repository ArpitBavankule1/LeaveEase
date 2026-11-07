# LeaveEase – College Leave Application Management System

[![Python](https://img.shields.io/badge/Python-3.14-blue.svg)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-6.1-green.svg)](https://www.djangoproject.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0%20%7C%208.4-orange.svg)](https://www.mysql.com/)
[![Tests](https://img.shields.io/badge/Tests-38%20Passed-brightgreen.svg)]()

**LeaveEase** is a production-grade, secure College Leave Application Management System built with Python, Django, MySQL, and server-side rendered HTML5 & CSS3.

It implements a strict, sequential 3-tier approval hierarchy:
$$\text{Student} \longrightarrow \text{Mentor} \longrightarrow \text{Class Teacher} \longrightarrow \text{Head of Department (HOD)}$$

---

## 🚀 Key Features

### 1. Mandatory Sequential Approval Workflow
- **Stage 1 (Mentor):** Assigned Mentor reviews the student's academic profile, leave duration, and supporting documents. If approved, advances to Stage 2. If rejected, halts and notifies the student with remarks.
- **Stage 2 (Class Teacher):** Assigned Class Teacher reviews the Mentor's remarks and original documentation. If approved, advances to Stage 3. If rejected, halts with remarks.
- **Stage 3 (HOD):** Head of Department performs the final review and grants final approval or rejection.
- **Audit Trail & Concurrency Control:** Every stage records reviewer identity, decision, timestamp, and remarks. All state changes are secured via database row-level locking (`select_for_update()`) inside atomic transactions to eliminate out-of-order bypasses or duplicate approvals.

### 2. Role-Based Dashboards
- **Student Dashboard:** Apply for leave, view status queues (All, Pending, Approved, Rejected), track real-time visual progress timeline, and upload multiple supporting proof files.
- **Mentor Dashboard:** Dedicated queue of pending leave requests exclusively for assigned mentees, with student profile inspection and document review.
- **Class Teacher Dashboard:** Dedicated queue for mentor-approved applications from assigned students.
- **HOD Dashboard:** Final pending reviews, department-wide leave overview, academic calendar management, student attendance monitoring with low-attendance alerts (< 75%), and leave analytics reports.

### 3. Security & Architecture
- Custom user model (`accounts.User`) with strict role-based access control (RBAC).
- Object-level access verification: students only see their own applications; faculty only view assigned students.
- Protected document serving: uploaded files are never exposed publicly and require authenticated, permission-checked access.
- Upload validation: whitelist file types (`.pdf`, `.jpg`, `.jpeg`, `.png`) with a 5MB size limit.
- CSRF protection across all forms and pure Django ORM queries (zero raw SQL injection risks).
- Zero external frontend frameworks: pure semantic HTML5 and responsive CSS3.

---

## 🛠️ Technology Stack

- **Backend:** Python 3.14+, Django 6.1
- **Database:** MySQL 8.0+ / 8.4+ (utf8mb4 encoding) via `mysqlclient`
- **Frontend:** HTML5, CSS3, Django Template Language (no JavaScript or CSS frameworks)
- **Configuration:** `python-dotenv` for environment variable isolation

---

## 📂 Project Directory Structure

```
LeaveEase/
├── LeaveEase/                 # Project configuration
│   ├── settings.py           # Core settings, MySQL config, security flags
│   ├── test_settings.py      # Isolated test runner settings (SQLite in-memory)
│   ├── urls.py               # Top-level routing
│   └── wsgi.py / asgi.py
├── accounts/                  # User authentication & profiles app
│   ├── models.py             # User (Custom), Department, StudentProfile, StaffProfile
│   ├── forms.py              # Login, StudentRegistration, StaffRegistration, Profile forms
│   ├── views.py              # Auth, registration, profile views
│   ├── decorators.py         # @role_required RBAC decorators
│   ├── tests.py              # 22 automated tests for accounts
│   └── templates/accounts/   # Login, registration, profile templates
├── leaves/                    # Core leave application & workflow app
│   ├── models.py             # LeaveApplication, LeaveDocument, ApprovalStep
│   ├── forms.py              # LeaveApplicationForm, ApprovalActionForm
│   ├── views.py              # Application submission, tracking, 3-tier review engine
│   ├── tests.py              # 11 automated workflow & security tests
│   └── templates/leaves/     # Apply leave, application tracking, reviewer queues
├── core/                      # Academic tools & department administration app
│   ├── models.py             # AcademicEvent, AttendanceRecord
│   ├── views.py              # Calendar, Attendance tracking, HOD reports, Staff directory
│   ├── management/commands/  # seed_data command for instant demo population
│   ├── tests.py              # 5 automated administration tests
│   └── templates/core/       # Calendar, attendance, reports, directory templates
├── templates/                 # Base layout, dashboard wrapper, error pages (403, 404, 500)
├── static/css/                # Pure CSS3 stylesheet
├── .env.example               # Template for environment configuration
└── manage.py
```

---

## ⚙️ Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/ArpitBavankule1/LeaveEase.git
cd LeaveEase
```

### 2. Set Up Virtual Environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install django mysqlclient pillow python-dotenv
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your MySQL credentials:
```bash
cp .env.example .env
```
Edit `.env`:
```env
SECRET_KEY=your-secure-secret-key
DEBUG=True
DB_NAME=leaveease_db
DB_USER=leaveease_user
DB_PASSWORD=your_mysql_password
DB_HOST=localhost
DB_PORT=3306
```

### 5. Create the MySQL Database
Log in to MySQL and create the database with `utf8mb4` encoding:
```sql
CREATE DATABASE leaveease_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 6. Apply Migrations
```bash
python manage.py migrate
```

### 7. Seed Initial Demo Data (Optional but Recommended)
Populate the database with sample departments, faculty accounts, students, academic events, and attendance records:
```bash
python manage.py seed_data
```

**Seeded Credentials (Password: `LeaveEase@123` for all):**
| Role | Username | Department | Notes |
|---|---|---|---|
| **Superuser** | `admin` | CSE | System Administrator |
| **HOD** | `hod_cse` | CSE | Department Head |
| **Mentor** | `mentor_cse` | CSE | Assigned to student1 & student2 |
| **Class Teacher** | `ct_cse` | CSE | Assigned to student1 & student2 |
| **Student 1** | `student1` | CSE | 88% Attendance |
| **Student 2** | `student2` | CSE | 72% Attendance (Low attendance alert) |

### 8. Run the Development Server
```bash
python manage.py runserver
```
Visit `http://127.0.0.1:8000/` in your browser.

---

## 🧪 Running Automated Tests

LeaveEase includes a full automated test suite with **38 test cases** covering data models, stage progression, permission boundaries, and document validation:

```bash
python manage.py test --settings=LeaveEase.test_settings
```

**Test Output:**
```
Ran 38 tests in 30.5s
OK
System check identified no issues (0 silenced).
```

---

## 🔒 Security Best Practices Implemented

- **No Secrets in Source:** All sensitive credentials loaded from `.env` (git-ignored).
- **Zero Raw SQL:** Full protection against SQL injection using Django ORM.
- **CSRF Protection:** Enabled on all POST requests.
- **Role & Object Access Control:** Reviewers cannot inspect or act on leaves outside their assigned purview.
- **Strict Concurrency:** `select_for_update()` eliminates race conditions in concurrent review approvals.
- **Private Storage:** Proof attachments are gated behind authenticated Django streaming responses.
