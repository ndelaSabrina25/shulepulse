# ShulePulse

**CBE-first school management and learner assessment platform for Kenyan schools.**

ShulePulse is being built for schools offering Primary, Junior Secondary and Senior Secondary education (Grades 1–12). A school can enable one or more sections and manage its records in one school workspace.

## Current scope

- School self-registration with a separate school workspace and owner account.
- School classes, streams, learner records and learning areas.
- Teacher accounts and class/learning-area assignments.
- Assessment setup by school administrators.
- Marks entry by assigned teachers, with submission, administrator approval and reopening for corrections.
- CBE eight-level performance scale: EE1, EE2, ME1, ME2, AE1, AE2, BE1 and BE2.
- Learner reports and PDF transcript downloads.
- School-specific access controls and workspace data separation.
- Registration notifications, administrator welcome emails and password-reset emails through Gmail SMTP.

ShulePulse is free in the current release. Subscription billing and payment processing are not part of the current product. The active grading workflow is CBE-only; legacy grading records are disabled and are not offered as active grading scales.

## CBE performance levels

| Level | Score range |
|---|---:|
| EE1 | 90–100 |
| EE2 | 75–89 |
| ME1 | 58–74 |
| ME2 | 41–57 |
| AE1 | 31–40 |
| AE2 | 21–30 |
| BE1 | 11–20 |
| BE2 | 0–10 |

## Technology

- **Frontend:** React, TypeScript, Vite, Tailwind CSS and Recharts
- **Backend:** Python, Django and Django REST Framework
- **Local database:** SQLite
- **Deployment database:** PostgreSQL-ready configuration

## Run locally on Windows

Requirements: Python 3.11+ (Python 3.13 is supported) and Node.js 20+.

### 1. Configure the backend

From the repository root, create a virtual environment and install dependencies:

```powershell
py -3.13 -m venv backend/venv
.\backend\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` in the repository root. Keep `.env` private; it must never be committed to Git.

For local development, the default email backend prints messages in the backend terminal. To test real Gmail delivery, configure the Gmail App Password in the private `.env` file.

### 2. Initialize and run the backend

```powershell
cd backend
python manage.py migrate
python manage.py runserver
```

The backend runs at `http://127.0.0.1:8000/` and its API is at `http://127.0.0.1:8000/api/`.

### 3. Run the frontend

Open a second terminal at the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite address shown in the terminal, normally `http://localhost:5173/`.

### 4. Create a school account

Use the school's registration option in the ShulePulse web application to create the school workspace and its owner account. A Django technical superuser is for backend administration only; it is not the normal school-owner registration process.

## Email configuration

The platform owner receives new-school registration alerts at the address configured by `SHULEPULSE_OWNER_EMAIL`. School administrators receive their registration confirmation. Password-reset links are sent to the email address associated with the account requesting the reset and expire after the configured `PASSWORD_RESET_TIMEOUT` (one hour by default).

Configure these variables privately in `.env` or the hosting provider's environment settings:

- `DJANGO_EMAIL_BACKEND`
- `EMAIL_HOST`
- `EMAIL_PORT`
- `EMAIL_USE_TLS`
- `EMAIL_HOST_USER`
- `EMAIL_HOST_PASSWORD`
- `DEFAULT_FROM_EMAIL`
- `SHULEPULSE_OWNER_EMAIL`
- `FRONTEND_URL`

For Gmail, use a Google App Password, not the normal Gmail account password. Never paste credentials into source code, commit them to GitHub, or share them in chat.

## Tests and build

Backend tests:

```powershell
cd backend
python manage.py test
```

Frontend production build:

```powershell
cd frontend
npm install
npm run build
```

GitHub Actions runs the backend test suite and frontend production build on changes to the main branch. A separate manually triggered workflow tests school registration and password-reset email delivery using the configured Gmail SMTP secret.

## Data protection and backups

- Local SQLite data is stored in `backend/db.sqlite3` and persists across application restarts.
- Back up the database before replacing project files or applying migrations.
- Follow [the database backup, migration and recovery guide](docs/DATA_BACKUP_AND_MIGRATIONS.md).
- The SQLite backup script is `backend/scripts/backup_sqlite.py`; run it from the repository root.
- Do not commit `.env`, database files, real learner information, passwords or backup files.
- Production deployment still requires a secure hosting environment, HTTPS, a strong secret key, restricted allowed hosts, managed PostgreSQL, automated backups and tested recovery procedures.

## Release status

The current repository is a tested development release, not yet a deployed public production service. Confirm hosting, production environment variables, database persistence, backups and a production smoke test before onboarding schools with real learner data.
