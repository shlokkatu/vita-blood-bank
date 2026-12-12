# VITA BLOOD BANK
### Online Blood Availability, Reservation & Management System
> *"Every Drop Counts, Every Life Matters."*

---

## 1. Project Introduction & Abstract

**Vita Blood Bank** is a complete, full-stack digital web platform engineered to modernize blood bank operations and streamline emergency blood reservation for citizens, patients, attendants, and hospital staff.

### Abstract
In emergency clinical scenarios, families often lose precious hours desperately traveling between distant hospital blood banks attempting to locate compatible blood units. The lack of transparent, real-time blood inventory visibility leads to black-marketing, panic, and clinical complications. 

Vita Blood Bank solves this by providing:
1. **Real-time visibility** into all eight human blood groups (`A+`, `A-`, `B+`, `B-`, `AB+`, `AB-`, `O+`, `O-`).
2. **Transparent stock mathematics**: Clearly distinguishing physical cold storage from active reservations and net available stock.
3. **Online reservation requests**: Eliminating physical queuing during medical crises.
4. **Cryptographic one-time tokens** (e.g., `VB-8K92-741X`): Preventing identity spoofing, duplicate bookings, and illegal hoarding.
5. **Two-phase issuance verification**: Requiring original doctor's prescription inspection and cross-matching before physical blood units are dispensed.
6. **Complete database audit trails**: Logging every single unit received, reserved, or issued.

---

## 2. Important Real-World Limitation & Regulatory Statement

> [!IMPORTANT]
> **Academic Prototype & Transfusion Medicine Regulations:**
> - Vita Blood Bank is developed as a computer engineering college software prototype and academic demonstration platform.
> - A reservation token represents an **inventory reference**, not clinical clearance or an unconditional guarantee that blood will be issued.
> - Under medical regulations, blood transfusion is a restricted clinical procedure. Blood grouping, Rh typing, infectious disease serology, and laboratory cross-matching must be performed by appropriately authorized and licensed blood-center personnel.
> - An ordinary software administrator cannot independently make medical compatibility decisions or authorize transfusion without physical verification of an original signed doctor's prescription.

---

## 3. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Programming Language** | Python 3.12 / 3.14 | Core backend logic & business algorithms |
| **Web Framework** | Django 5.x / 6.x | Secure MVC/MVT framework, ORM, Auth & Admin |
| **Database (Local)** | SQLite 3 | Zero-configuration local database on Windows |
| **Database (Production)** | PostgreSQL | ACID-compliant production database with row-level locks |
| **Frontend** | HTML5, CSS3, JavaScript | Responsive White & Red themed UI, zero external broken CDNs |
| **Static File Serving** | WhiteNoise | Efficient static asset compression and caching |
| **Production Server** | Gunicorn | Production WSGI HTTP server |
| **Source Control & Hosting** | Git, GitHub & Render | Automated CI/CD deployment on Render |

---

## 4. System Architecture

The following diagram illustrates the complete architectural workflow:

```mermaid
flowchart TD
    subgraph Users["Users & Requesters"]
        Public["Public Visitor"]
        Citizen["Registered Requester"]
    end

    subgraph Presentation["Frontend & Views"]
        Home["Home & Availability Page"]
        UserDash["User Dashboard"]
        ReqForm["Blood Request Form"]
        TrackUI["Visual Tracking Timeline"]
        TokenUI["Token & Collection Pass"]
    end

    subgraph CoreBackend["Django Application Layer"]
        AuthApp["accounts (User & Roles)"]
        BloodBankApp["blood_bank (Inventory & Requests)"]
        ServiceLayer["InventoryReservationService (Atomic Transactions)"]
        NotifApp["notifications (In-App & SMS Gateway)"]
        SupportApp["support (Helpdesk Tickets)"]
    end

    subgraph DataStorage["Data Persistence"]
        DB[(SQLite / PostgreSQL)]
        Audit[(StockAuditLog)]
    end

    subgraph AdminDesk["Blood Bank Counter Staff"]
        AdminDash["Admin Portal"]
        VerifyCounter["Token Verification Counter"]
        IssueChecklist["Clinical Cross-Match & Issue"]
    end

    Public --> Home
    Citizen --> UserDash
    UserDash --> ReqForm
    ReqForm --> ServiceLayer
    ServiceLayer --> DB
    ServiceLayer --> Audit
    ServiceLayer --> NotifApp
    NotifApp --> TokenUI
    Citizen --> TrackUI

    AdminDash --> VerifyCounter
    VerifyCounter --> IssueChecklist
    IssueChecklist --> ServiceLayer
```

---

## 5. Critical Inventory & Reservation Mathematics

Vita Blood Bank implements mathematically sound, race-condition-safe inventory logic using Django's `transaction.atomic()` and PostgreSQL `select_for_update()`.

### The Three Stock Concepts

$$\text{Available Units} = \text{Physical Units on Hand} - \text{Active Reserved Units}$$

$$\text{Stock Percentage} = \left( \frac{\text{Available Units}}{\text{Configured Capacity}} \right) \times 100$$

1. **Physical Units on Hand ($P$):** The actual quantity physically held in blood bank cold-storage refrigerators.
2. **Active Reserved Units ($R$):** The quantity temporarily locked for accepted, uncollected reservation tokens.
3. **Available Units ($A$):** The actual quantity that can safely be allocated to incoming requests.
4. **Cumulative Issued Units ($I$):** The historical record of blood dispensed to patients.

### Lifecycle of a Unit

```
[Initial Inventory]
Physical = 10, Reserved = 0, Available = 10, Cumulative Issued = 0

1. Requester submits request for 2 units of B+.
2. Admin reviews and approves request:
   -> Token 'VB-8K92-741X' is generated.
   -> Physical = 10 (DOES NOT DECREASE YET!)
   -> Reserved = 2
   -> Available = 8 (10 - 2)

3. If Attendant Cancels or 48-Hour Deadline Expires:
   -> Physical = 10 (Unchanged)
   -> Reserved = 0
   -> Available = 10 (Units immediately released back to pool)

4. If Attendant Visits Counter with Doctor Prescription & ID:
   -> Staff checks in token at counter.
   -> Prescription, Photo ID, and cross-match verified.
   -> Physical Blood Issued:
      * Physical = 8  (Decrements exactly once!)
      * Reserved = 0  (Released from reservation)
      * Available = 8
      * Cumulative Issued = 2
      * Token consumed (cannot be reused)
      * StockAuditLog entry created
```

---

## 6. Token Generation & Two-Phase Verification Flow

Tokens are generated cryptographically using Python's `secrets` module:

```
Format: VB-XXXX-XXXX (e.g., VB-8K92-741X)
```

- **Unpredictable:** Generated with cryptographic entropy (never sequential IDs).
- **Time-Limited:** Default 48-hour deadline (customizable).
- **Single-Use:** Once marked `CONSUMED_ISSUED`, the token cannot be reused.
- **Verification States:**
  - `Valid Reservation`: Attendant checked-in.
  - `Invalid Token`: Token does not exist.
  - `Expired Token`: Token past collection deadline.
  - `Already Issued`: Blood already handed over.
  - `Cancelled`: User or admin cancelled request.

---

## 7. Windows 10/11 Local Setup Guide

Follow these exact steps to run Vita Blood Bank on your Windows laptop using Command Prompt (`cmd.exe`) or PowerShell:

### Step 1: Open Command Prompt
1. Press `Windows Key + R` on your keyboard.
2. Type `cmd` and press `Enter`.

### Step 2: Navigate to the Project Folder
```cmd
cd "c:\Users\shlok_\Desktop\Vita Blood Bank"
```

### Step 3: Verify Python Installation
```cmd
python --version
```
*(Ensure Python 3.10, 3.11, 3.12, 3.13, or 3.14 is displayed).*

### Step 4: Create a Virtual Environment
```cmd
python -m venv venv
```

### Step 5: Activate the Virtual Environment
```cmd
venv\Scripts\activate
```
*(Your prompt will now show `(venv)` at the beginning).*

### Step 6: Install Required Packages
```cmd
pip install -r requirements.txt
```

### Step 7: Apply Database Migrations
```cmd
python manage.py migrate
```

### Step 8: Initialize Demo Data (Optional for Quick Presentation)
To automatically configure all 8 blood groups and create test accounts:
```cmd
python manage.py setup_demo_data
```
This sets up:
- **Demo Administrator:** `vita_admin` / Password: `VitaAdmin@123`
- **Demo Citizen Requester:** `rahul_user` / Password: `VitaUser@123`

*(To clear demo data at any time, run: `python manage.py clear_demo_data`)*

### Step 9: Create Your Own Superuser (Alternative to Demo)
```cmd
python manage.py createsuperuser
```
Follow the prompts to enter your username, email, and password.

### Step 10: Start the Local Development Server
```cmd
python manage.py runserver
```

### Step 11: Open the Application in Chrome
- **Public Website & Citizen Portal:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Administrator Portal:** [http://127.0.0.1:8000/blood-bank/admin/dashboard/](http://127.0.0.1:8000/blood-bank/admin/dashboard/)
- **Django Built-in Admin:** [http://127.0.0.1:8000/django-admin/](http://127.0.0.1:8000/django-admin/)

### Step 12: Stopping and Restarting the Server
- To stop the server: Press `Ctrl + C` in Command Prompt.
- To start it again later:
  ```cmd
  cd "c:\Users\shlok_\Desktop\Vita Blood Bank"
  venv\Scripts\activate
  python manage.py runserver
  ```

---

## 8. Automated Testing

Run the automated test suite covering all 27 unit and integration tests:

```cmd
python manage.py test tests
```

### Test Coverage Highlights
- `test_accounts.py`: User registration, email uniqueness, login, logout, profile updates, and role-based access control.
- `test_inventory_stock.py`: All 8 groups, percentage calculations, "Not Updated" state, capacity validation.
- `test_requests_reservations.py`: Request submission, patient data isolation, atomic reservation locking, cancellation releases, and expiry mechanisms.
- `test_tokens_and_issue.py`: Cryptographic token format, check-in, prescription verification checklist, physical inventory decrement, and duplicate issue prevention.
- `test_support_notifications.py`: Support tickets, admin responses, user isolation, and simulated SMS gateway status.

---

## 9. Deployment to Render (Production Setup)

Vita Blood Bank includes full deployment configuration (`render.yaml`, `build.sh`, `Procfile`, `requirements.txt`).

### Steps to Deploy:
1. **Push Code to GitHub:**
   ```cmd
   git init
   git add .
   git commit -m "Initial commit of Vita Blood Bank"
   git remote add origin https://github.com/your-username/vita-blood-bank.git
   git push -u origin main
   ```
2. **Create PostgreSQL Database on Render:**
   - Log in to [dashboard.render.com](https://dashboard.render.com/).
   - Click **New +** &rarr; **PostgreSQL**.
   - Name: `vitabank-db`, Plan: **Free**, Region: **Singapore / Oregon**.
   - Click **Create Database**.
3. **Deploy Web Service on Render:**
   - Click **New +** &rarr; **Web Service**.
   - Connect your GitHub repository.
   - Runtime: **Python 3**.
   - Build Command: `./build.sh`
   - Start Command: `gunicorn vitabank.wsgi:application --bind 0.0.0.0:$PORT`
4. **Configure Environment Variables on Render:**
   - `DJANGO_SECRET_KEY`: *(Generate a secure random string)*
   - `DJANGO_DEBUG`: `False`
   - `ALLOWED_HOSTS`: `.onrender.com`
   - `DATABASE_URL`: *(Copy Internal Database URL from your Render PostgreSQL instance)*
   - `SMS_GATEWAY_ENABLED`: `False` *(or `True` if using a live Fast2SMS key)*
5. **Verify Deployment:**
   - Render automatically runs `build.sh` (collects static files via WhiteNoise and migrates the PostgreSQL database).
   - Once deployment succeeds, open the `.onrender.com` URL.
   - Access the health-check endpoint: `https://your-app.onrender.com/health/`

---

## 10. Common Errors & Troubleshooting

| Error | Root Cause | Solution |
|---|---|---|
| `'python' is not recognized` | Python is not added to Windows PATH | Re-run Python installer, check **"Add Python to PATH"** |
| `UserWarning: No directory at staticfiles` | Static directory missing before collectstatic | Run `python manage.py collectstatic --no-input` |
| `OperationalError: no such table` | Migrations have not been applied | Run `python manage.py migrate` |
| `Cannot set physical units to X` | New physical stock is less than active reserved units | Resolve or cancel active reservations before reducing stock |
| `Permission Denied / 403 on Admin` | Logged-in user has `role='USER'` | Log in with an admin account (`vita_admin`) |

---

## 11. Project Folder Structure

```
Vita Blood Bank/
│
├── manage.py                          # Django administrative entrypoint
├── requirements.txt                   # Production Python package manifest
├── build.sh                           # Production build script for Render
├── render.yaml                        # Infrastructure-as-code for Render
├── Procfile                           # Gunicorn entrypoint for production
├── .gitignore                         # Git exclusion rules
├── .env.example                       # Environment variables template
├── README.md                          # Comprehensive documentation & presentation guide
│
├── vitabank/                          # Core Project Configuration
│   ├── __init__.py
│   ├── settings.py                    # Multi-environment settings (SQLite/PostgreSQL)
│   ├── urls.py                        # Root URL routing table
│   ├── wsgi.py                        # WSGI entrypoint
│   └── asgi.py                        # ASGI entrypoint
│
├── apps/                              # Feature Applications Directory
│   ├── accounts/                      # User authentication, custom model, profile
│   ├── blood_bank/                    # Inventory, requests, reservations, issue, audit
│   │   ├── services.py                # Core atomic transaction & inventory service
│   │   └── management/commands/       # setup_demo_data & clear_demo_data
│   ├── notifications/                 # In-app alerts & SMS gateway adapter
│   ├── support/                       # Customer care ticketing system
│   └── core/                          # Public pages (Home, About, Services, FAQ)
│
├── static/                            # CSS, JS, and SVG assets
│   ├── css/style.css                  # Modern white & red custom responsive stylesheet
│   ├── js/main.js                     # Interactive UI scripts & clipboard copy
│   └── images/logo.svg                # Scalable blood-drop brand icon
│
├── templates/                         # HTML5 Django Templates
│   ├── base.html                      # Global layout, header, messages, footer
│   ├── core/                          # Home, about, services, faq, privacy, disclaimer
│   ├── accounts/                      # Login, register, profile, change password
│   ├── blood_bank/                    # Availability, request form, track, tokens
│   ├── dashboard/                     # User & Admin full dashboards
│   ├── notifications/                 # Notification inbox
│   └── support/                       # Support ticket list, create, and detail
│
└── tests/                             # Comprehensive Automated Test Suite
    ├── test_accounts.py
    ├── test_inventory_stock.py
    ├── test_requests_reservations.py
    ├── test_tokens_and_issue.py
    └── test_support_notifications.py
```

---

## 12. College Presentation & Viva Guide

When presenting this project to your college professors or examiners:
1. **Explain the Motivation:** Emphasize how traditional hospital blood searching is manual and error-prone.
2. **Demonstrate the Three Stock Types:** Show that when a request is accepted, Physical stock does not drop; Reserved stock increases. Show that Physical stock decrements strictly upon physical collection.
3. **Showcase the Security Token:** Explain how unpredictable cryptographic tokens (`VB-XXXX-XXXX`) eliminate duplicate bookings.
4. **Highlight the Safety Disclaimer:** Emphasize your ethical understanding of transfusion medicine—that software coordinates logistics, while doctors and pathology labs authorize clinical cross-matching.
5. **Show Database Audit Trails:** Walk through the `StockAuditLog` table showing exact timestamps, deltas, and staff usernames for every stock change.

---
&copy; 2026 Vita Blood Bank. All rights reserved.
