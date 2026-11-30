# AttendEase — Student Attendance System

**Academic Project Synopsis & Codebase**  
- **Degree / Course:** Master of Computer Applications (MCA – Semester I, Div-A)  
- **Student Name:** Rachin Manoj Singh  
- **Roll Number:** 26158  
- **Project Guide:** Prof. Balchandra Doddi  
- **Institution:** Sinhgad Institute of Management, Pune – 411 041  
- **Affiliated University:** Savitribai Phule Pune University (2026–2027)  

---

## 1. Project Overview

AttendEase is a web-based Student Attendance System developed in **Python, Django, SQLite, and HTML5/CSS3**.  
It directly implements the role hierarchy and workflows specified in the Project Synopsis:

$$\text{University Admin} \longrightarrow \text{Staff / Teachers} \longrightarrow \text{Students}$$

| Actor / Role | Permissions & Core Functionalities |
| :--- | :--- |
| **Admin (Main University)** | Creates and manages student and staff accounts; configures academic terms, departments, classes/divisions, subjects, and teacher assignments; views institution-wide reports and visual matplotlib charts; imports/exports CSV; inspects audit logs. |
| **Staff (Teachers)** | Views assigned classes and subjects; records/marks attendance; corrects previously saved attendance without creating duplicates; views class reports; exports permitted CSV records. |
| **Students** | Views their own profile; checks personal attendance history filtered by subject and date range; views overall attendance percentage and present/absent counts; exports own summary CSV. Strictly prohibited from editing or viewing others' records. |

---

## 2. Key Modules & Technical Implementation

1. **Role-Based Server-Side Protection (`attendance/decorators.py`)**
   - Every protected view is checked on the server side using decorators (`@login_required`, `@admin_required`, `@admin_or_staff_required`, `@student_required`).
2. **Custom Secure Authentication (`attendance/views_auth.py`, `attendance/security.py`)**
   - Salted password hashes using PBKDF2-HMAC-SHA256 (no plaintext passwords).
   - Session cycling on login to prevent session fixation attacks.
3. **Attendance Register & Duplicate Prevention (`attendance/views_attendance.py`, `attendance/models.py`)**
   - Enforces unique constraint on `(student, subject, date)`.
   - Editing an attendance record updates its status rather than duplicating rows.
   - Restricts teachers strictly to class and subject combinations assigned by the Admin.
   - Future date attendance is prevented.
4. **Reports & Python-Based Chart Generation (`attendance/views_reports.py`)**
   - Filterable reports: Student-wise, Subject-wise, Class-wise, Staff-wise summaries.
   - Dynamic PNG bar chart generated in-memory using `matplotlib`, highlighting low attendance (< 75%) in red.
5. **Validated CSV Import / Export (`attendance/views_csv.py`)**
   - Validates roll numbers, subject codes, date format (`YYYY-MM-DD`), and status codes.
   - Atomic transaction: if any row fails validation, nothing is saved.
6. **Audit Trail Logging (`attendance/models.py`, `attendance/helpers.py`)**
   - Automatically tracks logins, logouts, failed login attempts, attendance edits, CSV imports, and setup changes.

---

## 3. How to Setup and Run the Project

### Prerequisites
- Python 3.12 or newer installed on your computer.
- Modern Web Browser (Google Chrome, Microsoft Edge, Mozilla Firefox).

### Step-by-Step Execution Commands (Windows PowerShell / VS Code Terminal)

```powershell
# Step 1: Open the AttendEase folder
cd AttendEase

# Step 2: Create a Python virtual environment (optional but recommended)
py -m venv .venv
.venv\Scripts\activate

# Step 3: Install required dependencies (Django and matplotlib)
py -m pip install -r requirements.txt

# Step 4: Create database tables in SQLite
py manage.py makemigrations attendance
py manage.py migrate

# Step 5: (Option A) Load sample university demo data
py manage.py load_demo_data

# Step 5: (Option B) Or create your own custom administrator account
py manage.py create_admin

# Step 6: Start the development server
py manage.py runserver
```

Open your browser and navigate to:  
👉 **http://127.0.0.1:8000/**

---

## 4. Demo Login Credentials

If you ran `python manage.py load_demo_data`, you can sign in with:

| Role | Username | Password | Notes |
| :--- | :--- | :--- | :--- |
| **University Admin** | `admin` | `Admin@1234` | Full institution oversight |
| **Teacher 1** | `teacher1` | `Teacher@123` | Teaches Python Programming (Div A & B) |
| **Teacher 2** | `teacher2` | `Teacher@123` | Teaches DBMS (Div A) & Web Tech (Div B) |
| **Student 1** | `student1` | `Student@123` | Student Asha Patil (MCA-I Div A) |
| **Student 2** | `student2` | `Student@123` | Student Bhavesh Shah (MCA-I Div A) |

---

## 5. Automated Tests

AttendEase comes with a test suite of 22 unit tests covering authentication, role boundaries, attendance marking, CSV validation, and reports.

To run all automated tests:
```powershell
py manage.py test attendance
```

---

## 6. Codebase File Structure

```
AttendEase/
├── manage.py                          # Django command-line execution script
├── requirements.txt                   # Project dependencies (Django, matplotlib)
├── README.md                          # Project documentation and guide
├── db.sqlite3                         # SQLite relational database
│
├── attendance_project/                # Project Configuration
│   ├── settings.py                    # Global configuration & feature switches
│   ├── urls.py                        # Project-level URL routing (/login, /logout)
│   └── wsgi.py                        # WSGI deployment gateway
│
├── attendance/                        # Main Attendance Application
│   ├── models.py                      # 10 Database tables (UserAccount, Student, etc.)
│   ├── forms.py                       # Input forms & validation logic
│   ├── urls.py                        # App URL routes
│   ├── security.py                    # PBKDF2 password hashing & verification
│   ├── decorators.py                  # Role-based access control decorators
│   ├── helpers.py                     # Calculations, audit log, permission checks
│   ├── views_auth.py                  # Login and logout views
│   ├── views_profile.py               # Dashboards & Student/Staff directories
│   ├── views_attendance.py            # Mark attendance register
│   ├── views_reports.py               # Filtered reports & matplotlib PNG charts
│   ├── views_csv.py                   # Validated CSV import & export
│   ├── views_setup.py                 # Academic setup (departments, terms, classes)
│   ├── views_student.py               # Student self-attendance view
│   ├── tests.py                       # 22 automated test cases
│   ├── context_processors.py          # Injects user account into templates
│   ├── templatetags/                  # Custom template tags (dict lookup)
│   └── management/commands/           # CLI commands (create_admin, load_demo_data)
│
├── templates/                         # HTML5 Django Templates
│   ├── base.html                      # Main layout, sidebar, and navbar
│   ├── registration/login.html        # Login page
│   └── attendance/                    # Feature templates
│
└── static/                            # Static assets
    ├── css/style.css                  # Responsive styling
    └── js/app.js                      # Client-side helper (Mark All Present/Absent)
```
