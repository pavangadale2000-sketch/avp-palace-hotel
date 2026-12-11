# AVP PALACE - HOTEL MANAGEMENT SYSTEM
**BCA Final-Year Comprehensive Capstone Project**  
*A complete, production-grade, database-connected hotel management web application.*

---

## 1. Project Overview & Architecture
The **AVP Palace Hotel Management System** is an enterprise-grade full-stack web application designed for luxury hospitality management. It manages administrative operations, room reservations, front desk arrivals and departures, accounting folios, point-of-sale kitchen orders (KOT), housekeeping sanitization workflows, customer relationships, and guest-facing digital room bookings.

### Key Highlights
- **Real Backend & MySQL Relational Database**: Built with Python 3, Flask, and MySQL 8.0 with InnoDB foreign key constraints, parameterized SQL queries, row locking (`FOR UPDATE`), and ACID transactions.
- **Server-Side Security**: Werkzeug `scrypt` cryptographic password hashing, role-based access control (Admin, Manager, Staff), session security (`HttpOnly`, `SameSite=Lax`), and rate-limited login attempt protection.
- **Brand Theme & Modern UI**: Built with Bootstrap 5.3, Bootstrap Icons, Chart.js 4.4, and a tailored luxury palette:
  - Deep Navy Blue (`#101D36`, `#14213D`)
  - Warm Gold Accents (`#C49A45`)
  - Soft Workspace Neutral (`#F4F6FA`)
- **Responsive Layout**: Seamlessly accessible on mobile smartphones, tablets, laptops, and desktop workstations.

---

## 2. Technology Stack
| Layer | Technologies |
|---|---|
| **Backend Framework** | Python 3, Flask 3.1, Werkzeug |
| **Database** | MySQL 8.0 Server (InnoDB, utf8mb4), `mysql-connector-python` |
| **Frontend** | HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons 1.11 |
| **Data Visualizations** | Chart.js 4.4 (Interactive Doughnut & Bar charts) |
| **Form Handling & Security** | Flask-WTF, WTForms, `python-dotenv` |
| **Testing** | Python `unittest` suite (18 test cases) |

---

## 3. Project Directory Structure
```text
AVP_Palace/
│
├── app.py                      # Main Flask application entry point & factory
├── config.py                   # Centralized configuration & environment loader
├── requirements.txt            # Python dependencies
├── .env                        # Local database credentials & secret keys
├── .env.example                # Example environment template
├── .gitignore                  # Git ignore rules
├── README.md                   # Complete installation and user guide
│
├── database/
│   ├── db.py                   # MySQL connection pooling & transaction helpers
│   ├── schema.sql              # MySQL DDL (13 normalized relational tables)
│   └── seed_data.py            # Idempotent database initializer & baseline data
│
├── routes/
│   ├── __init__.py
│   ├── auth.py                 # Admin & staff login, logout, password change
│   ├── dashboard.py            # Executive KPI metrics, occupancy & revenue charts
│   ├── users.py                # Staff CRUD, roles, account activation/deactivation
│   ├── customers.py            # Guest directory, contact verification & histories
│   ├── rooms.py                # Room inventory, floor, pricing & categories
│   ├── bookings.py             # Availability search, conflict check, reservations
│   ├── checkin_checkout.py     # Front desk arrival & departure billing settlement
│   ├── payments.py             # Payment recording, ledger, printable receipts
│   ├── dining.py               # Restaurant & room service orders, KOT slips
│   ├── housekeeping.py         # Room cleaning tasks & automated readiness sync
│   ├── guest_portal.py         # Customer-facing booking portal & my bookings
│   └── reports.py              # 9 analytical reports with live CSV export
│
├── services/
│   ├── __init__.py
│   ├── booking_service.py      # Room availability engine & concurrency locking
│   ├── payment_service.py      # Financial ledger reconciliation & receipt tokens
│   └── reporting_service.py    # Multi-dimensional reporting & CSV serialization
│
├── templates/
│   ├── base.html               # Master layout with responsive sidebar & topbar
│   ├── login.html              # Standalone luxury login template
│   ├── dashboard.html          # Executive dashboard with Chart.js analytics
│   ├── users/                  # User management templates (index, add, edit, change_password)
│   ├── customers/              # Customer templates (index, add, edit, view)
│   ├── rooms/                  # Room inventory templates (index, add, edit, types)
│   ├── bookings/               # Reservation templates (index, new, view)
│   ├── checkin_checkout/       # Front desk templates (index, checkout_bill)
│   ├── payments/               # Payment ledger templates (index, record, receipt)
│   ├── dining/                 # KOT & dining templates (index, order, kot, menu)
│   ├── housekeeping/           # Housekeeping templates (index, work orders)
│   ├── guest_portal/           # Customer portal templates (home, login, register, book, my_bookings, profile)
│   ├── reports/                # Management report index & filtering
│   └── errors/                 # 403 Forbidden, 404 Not Found, 500 Server Error
│
├── static/
│   ├── css/
│   │   ├── style.css           # Brand palette, cards, badges, print styles
│   │   ├── login.css           # Full-screen glassmorphism login styling
│   │   └── responsive.css      # Mobile breakpoints & sidebar drawers
│   ├── js/
│   │   ├── main.js             # Mobile toggles, flash dismissers, confirmations
│   │   ├── dashboard.js        # Chart.js initialization & dynamic data bindings
│   │   └── validation.js       # Client date range & double-submit validation
│   └── images/
│       ├── avp-palace.png      # AVP Palace luxury reception & lobby photo
│       ├── deluxe.png          # Room photo - Standard
│       ├── deluxe2.png         # Room photo - Deluxe
│       ├── deluxe3.png         # Room photo - Super Deluxe
│       ├── deluxe4.png         # Room photo - Presidential Suite
│       └── hotel/              # Room image assets
│
└── tests/
    ├── __init__.py
    ├── test_auth.py            # Authentication, sessions, and RBAC tests
    ├── test_rooms.py           # Inventory, duplicate checks, maintenance tests
    ├── test_customers.py       # Customer CRUD and profile history tests
    └── test_bookings.py        # Booking conflicts, stays, and payment tests
```

---

## 4. Step-by-Step Installation Guide (Windows PowerShell)

### Step 1: Install Prerequisites
Before running the application, make sure you have installed:
1. **Python 3.10+** (Ensure "Add Python to PATH" was selected during install).
2. **MySQL Server 8.0** (Verify that the `MySQL80` service is running).
3. **Visual Studio Code** or **Antigravity**.
4. **Google Chrome** or any modern web browser.

### Step 2: Open Project in Terminal
Open **Windows PowerShell** and navigate to your project directory:
```powershell
cd "b:\antigravity hotel"
```

### Step 3: Create & Activate Virtual Environment
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```
*(If PowerShell restricts script execution, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once).*

### Step 4: Install Dependencies
```powershell
pip install -r requirements.txt
```

### Step 5: Configure MySQL Database
1. Ensure the MySQL server service is running:
   ```powershell
   Get-Service -Name MySQL80
   ```
2. Configure `.env` in the project root:
   ```ini
   FLASK_ENV=development
   FLASK_DEBUG=1
   SECRET_KEY=avp_palace_hotel_master_key_secret_bca_2026_xyz
   DB_HOST=localhost
   DB_PORT=3306
   DB_NAME=avp_palace_hotel
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   PORT=5000
   ```
3. Run the database seed and initialization script:
   ```powershell
   python database/seed_data.py
   ```
   *This script automatically creates the `avp_palace_hotel` database, executes the complete schema, seeds room types, initial hotel rooms, restaurant menus, sample customers, and creates the initial default Administrator account (`admin` / `Admin@123`) idempotently without creating duplicates.*

### Step 6: Run Unit Tests
Verify that all system modules and database constraints are healthy:
```powershell
python -m unittest discover tests
```
*Expected result: `Ran 18 tests ... OK`.*

### Step 7: Launch the Application
```powershell
python app.py
```
Output:
```text
✓ Connected to MySQL database: avp_palace_hotel
★ AVP PALACE HOTEL MANAGEMENT SYSTEM running at http://127.0.0.1:5000
```

### Step 8: Open in Browser & Sign In
Navigate to:
```
http://127.0.0.1:5000
```
Sign in with the initial developer administrator credentials:
- **Username**: `admin`
- **Password**: `Admin@123`

---

## 5. Default User Accounts & Roles
| Role | Username | Password | Access Scope |
|---|---|---|---|
| **Administrator** | `admin` | `Admin@123` | Full access: staff accounts, room inventory, reports, financial folios |
| **Manager** | `manager1` | `Manager@123` | Operational access: bookings, rooms, guests, reports, dining, housekeeping |
| **Front Desk Staff** | `staff1` | `Staff@123` | Front desk access: check-in, check-out, bookings, KOT orders, housekeeping |
| **Sample Guest** | `amit.verma@example.com` | `Guest@123` | Guest portal access: view personal reservations & request bookings |

> [!IMPORTANT]
> Change the default administrator password in a production environment via **Account Profile &rarr; Change Password**.

---

## 6. Hotel Management Workflow Walkthrough

### 1. Room Reservation Workflow
1. Navigate to **Bookings &rarr; New Reservation**.
2. Select your planned arrival date and departure date.
3. Choose the guest count and optional room category, then click **Check Available Inventory**.
4. Select the registered customer from the dropdown (or click *Register New*).
5. Pick an available room. The system snapshots the current nightly rate.
6. Click **Confirm & Book Reservation**. A unique reference (e.g. `AVP-2026-XXXX`) is generated and the room is reserved.

### 2. Front Desk Check-In
1. Navigate to **Check-In / Out**.
2. Under **Expected Arrivals**, locate the confirmed booking.
3. Click **Check In**. The system records the actual arrival timestamp, logs the front desk staff member, creates the stay record, and updates the room status to **Occupied**.

### 3. Room Service & Kitchen Orders (KOT)
1. Navigate to **KOT & Dining &rarr; Create Dining Order**.
2. Select the guest's room number and choose whether to bill the order directly to the room folio.
3. Select delicious dishes and beverages with quantities.
4. Click **Generate KOT & Send to Kitchen**. A printable KOT ticket is created and the kitchen status board updates from *New* &rarr; *Preparing* &rarr; *Ready* &rarr; *Served*.

### 4. Folio Settlement & Check-Out
1. Navigate to **Check-In / Out &rarr; Currently Checked-In Guests**.
2. Click **Check Out** on the departing guest's folio.
3. The system generates an itemized bill detailing:
   - Billable room nights
   - Room service dining orders transferred to the room
   - Previous advance deposits paid
   - Net outstanding balance
4. Collect the remaining balance (via Cash, Card, UPI, or Bank Transfer).
5. Click **Settle Bill & Complete Check-Out**.
6. The room status automatically switches to **Maintenance** and a **Housekeeping Work Order** is automatically generated.

### 5. Housekeeping & Turnover
1. Navigate to **Housekeeping**.
2. The cleaning crew marks the room turnover task as *In Progress* and then *Completed*.
3. Once completed with no other pending maintenance issues, the room automatically returns to **Available** status, ready for the next guest!

### 6. Analytical Reports & CSV Export
1. Navigate to **Reports & Analytics**.
2. Select from 9 live MySQL-backed reports (Occupancy, Revenue, Payments, Cancellations, Dining Sales, etc.).
3. Apply date filters or search parameters.
4. Click **Export to CSV** for instant spreadsheet download, or **Print** for a clean, formal document.

### 7. Guest Self-Service Portal
1. Open `http://127.0.0.1:5000/guest/`.
2. Prospective guests can browse rooms, inspect amenities, filter by dates, register an account, make bookings, and inspect their personal reservation history in isolation.

---

## 7. Troubleshooting & Common Setup Issues

| Problem | Cause | Solution |
|---|---|---|
| **Can't connect to MySQL server** | `MySQL80` service is stopped | Open PowerShell as Admin and run: `Start-Service MySQL80` |
| **Access denied for user 'root'** | Incorrect database password in `.env` | Update `DB_PASSWORD` in `.env` with your actual MySQL root password |
| **Port 5000 already in use** | Another service or previous Flask instance is bound to 5000 | Change `PORT=5001` in `.env` or terminate the existing process |
| **ModuleNotFoundError** | Virtual environment not active | Activate virtual environment: `.venv\Scripts\Activate.ps1` and run `pip install -r requirements.txt` |
| **403 Forbidden Error** | Logged-in user lacks role permissions | Sign in with an account having `Admin` privileges to manage staff |

---

## 8. Academic Project Deliverables Checklist
- [x] Flask MVC architecture with clean Blueprint routing.
- [x] MySQL database with 13 relational tables, PKs, FKs, indexes, and transactions.
- [x] Werkzeug scrypt cryptographic password hashing.
- [x] Role-Based Access Control (Admin, Manager, Staff).
- [x] Live executive dashboard with Chart.js analytics.
- [x] Complete Room, Customer, and Staff CRUD management.
- [x] Concurrency-safe room booking availability engine with conflict prevention.
- [x] Front Desk arrival check-in and departure billing settlement.
- [x] Kitchen Order Ticket (KOT) dining module with room-folio transfer.
- [x] Housekeeping workflow with automated cleaning tasks on checkout.
- [x] Independent customer-facing Guest Portal.
- [x] 9 operational & financial reports with real-time CSV export.
- [x] Comprehensive test suite with 18 automated unit tests.

