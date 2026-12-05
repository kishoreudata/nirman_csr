# Nirmaan CSR Connect — Hackathon Starter Application

A beginner-friendly Flask + MySQL application for CSR donor/project management, activity and milestone tracking, progress history, expenditure tracking and PDF/Excel reporting.

## Included modules

- Login with three roles: Admin, Partnerships and Operations
- Dashboard with project and financial overview
- Donor directory
- Admin-only CSR project creation
- Activity creation and assignment
- Milestone creation
- Progress updates with historical records
- Project expenditure register and budget utilization
- PDF, Excel (.xlsx) and CSV report exports
- Notification inbox (ready for workflow notifications)
- Responsive Bootstrap interface

## Requirements

- Python 3.10 or newer
- MySQL Server 8.x (or compatible MySQL version)
- Internet connection for Bootstrap assets loaded from CDN (the backend itself runs locally)

## 1. Create the MySQL database

Start MySQL, then run:

```sql
CREATE DATABASE nirmaan_csr CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

You do not need to manually create the tables. The application creates them on first run.

## 2. Create a virtual environment

Windows PowerShell:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

Windows Command Prompt:

```cmd
py -m venv venv
venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

## 4. Configure database credentials

Copy `.env.example` to `.env` and update the MySQL password and connection details.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS/Linux:

```bash
cp .env.example .env
```

Edit `.env`:

```env
SECRET_KEY=use-a-long-random-secret
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=nirmaan_csr
FLASK_DEBUG=1
PORT=5000
```

The app reads environment variables directly. If you use a `.env` file, install `python-dotenv` (included) and add these two lines near the imports in `app.py`:

```python
from dotenv import load_dotenv
load_dotenv()
```

## 5. Run the application

```bash
python app.py
```

Open:

http://127.0.0.1:5000

On first startup, the app creates the tables and seeds one demo Admin account if the users table is empty.

### Demo login

- Email: `admin@nirmaan.local`
- Password: `Admin@123`

Immediately change this demo password / replace the demo account before using real information or deploying publicly.

## 6. Create additional users

After running the application once (so the tables and roles exist), open another terminal in the project folder and run:

```bash
python create_user.py
```

Follow the prompts to create an Admin, Partnerships or Operations account. Use a unique email and a strong temporary password. The helper hashes the password before saving it.

## Important prototype notes

This is a runnable hackathon starter, not a production-certified system. Before real organizational use:

1. Add CSRF protection to all forms (for example Flask-WTF).
2. Add user administration screens, password reset and password change.
3. Enforce project-level access checks for every record, not just role-level page access.
4. Add attachment upload handling and Azure Blob Storage integration. The schema includes attachment metadata, but upload UI/storage is not wired yet.
5. Add automatic email/in-app notification creation for events; the notification inbox is present but event triggers are not yet wired.
6. Add approval workflows if Nirmaan requires Partnerships to review updates.
7. Add edit/archive flows, validation, pagination and comprehensive tests.
8. Set `FLASK_DEBUG=0`, use a strong secret, HTTPS, a production WSGI server such as Gunicorn, and secure database credentials for deployment.
9. Do not expose MySQL to the public internet. Restrict network access to the application host.
10. Confirm the organization's exact reporting, financial approval and data retention rules before importing real data.

## Current MVP workflow

1. Sign in as Admin.
2. Add a donor.
3. Create a project and set budget/dates.
4. Add activities and assign Operations users.
5. Add milestones to activities.
6. Submit progress updates whenever activity status changes.
7. Record project expenditure.
8. View dashboards and export PDF/Excel reports.

## Project structure

```text
nirmaan_csr_app/
├── app.py
├── requirements.txt
├── .env.example
├── schema.sql
├── create_user.py
├── README.md
├── templates/
└── static/
    └── css/
```
