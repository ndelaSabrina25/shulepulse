# ShulePulse

**Smart School Management & Learner Analytics Platform**

ShulePulse is a school management and learner analytics platform being developed with Kenyan schools in mind. The first release focuses on the web and Android applications for school administrators and teachers, including learner records, assessment results, configurable grading, class ranking and learner performance insights. Subscription and payment features are deferred until a later release.

## Current grading direction

ShulePulse is CBE-first for Kenyan Grades 1–12. The active school workflow uses the eight CBE performance levels (EE1, EE2, ME1, ME2, AE1, AE2, BE1 and BE2); traditional A–E grading is disabled in the current product. Older sections below describing selectable A–E grading are historical documentation and should not be used to configure a current school.

## Technology

- **Frontend:** React, TypeScript, Vite, Tailwind CSS and Recharts
- **Backend:** Python and Django REST Framework
- **Database:** SQLite for local development; PostgreSQL-ready configuration
- **Charts:** Recharts

## Current development status

The dashboard is connected to the authenticated Django API for live class, learner and subject records. Assessment creation, marks entry and automatic grading are also connected. Backend modules include classes, learners, subjects, grading scales, grade bands, assessments and assessment results.

### Configurable grading

Schools can maintain multiple grading scales rather than being forced to use one national or institutional scheme. The available scale types are:

- **CBE eight-level:** EE1, EE2, ME1, ME2, AE1, AE2, BE1 and BE2.
- **Traditional A–E:** A, A-, B+, B, B-, C+, C, C-, D+, D, D- and E.
- **Custom:** any school-defined labels and score intervals.

The confirmed CBE eight-level boundaries are:

| Level | Score |
|---|---:|
| EE1 | 90–100 |
| EE2 | 75–89 |
| ME1 | 58–74 |
| ME2 | 41–57 |
| AE1 | 31–40 |
| AE2 | 21–30 |
| BE1 | 11–20 |
| BE2 | 0–10 |


Two A–E scales supplied for this project are automatically created when migrations are run:

**Science and Mathematics**

| Grade | Score |
|---|---:|
| A | 75–100 |
| A- | 70–74 |
| B+ | 65–69 |
| B | 60–64 |
| B- | 55–59 |
| C+ | 50–54 |
| C | 45–49 |
| C- | 40–44 |
| D+ | 35–39 |
| D | 30–34 |
| D- | 25–29 |
| E | 0–24 |

**Languages**

| Grade | Score |
|---|---:|
| A | 80–100 |
| A- | 75–79 |
| B+ | 70–74 |
| B | 65–69 |
| B- | 60–64 |
| C+ | 55–59 |
| C | 50–54 |
| C- | 45–49 |
| D+ | 40–44 |
| D | 35–39 |
| D- | 30–34 |
| E | 0–29 |

When creating an assessment, select the grading scale that applies to that subject. Grade boundaries remain editable in Django Admin. The CBE bands are seeded, with BE2 covering scores from 0–10 inclusive.

Grade bands are checked for invalid ranges and overlapping intervals. Assessment results are stored as raw scores; percentage and grade are calculated against the assessment's maximum score and selected grading scale.

### API

- `GET /api/health/` — service health check
- `GET /api/grading-scales/` — active grading scales and their configured bands
- `/api/classes/` — list, create, update and delete classes/streams
- `/api/learners/` — list, register, update and delete learner records
- `/api/subjects/` — list, create, update and delete subjects

Learner, class, subject, grading-scale and assessment API endpoints require an authenticated user. Learner records are not exposed publicly. The frontend signs in using a Django staff account and uses the authenticated API for these modules.

### First-release development priorities

1. Learner, class, stream and subject management — connected in the web prototype
2. Assessment setup and marks entry — connected in the web prototype
3. Configurable grading scales and automatic grading — connected in the backend and web prototype
4. Complete workspace isolation and role-based access for administrators and teachers
5. Ranking, subject performance analysis and CBE learner insights
6. Downloadable academic reports and data exports
7. Android application for administrators and teachers using the same backend API

Subscriptions, M-Pesa checkout and payment processing are intentionally out of scope for the first release.

## Run locally

Requirements: Python 3.11+ and Node.js 20+.

### Backend

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/admin/` to manage learners, assessments and grading scales. The API is available at `http://127.0.0.1:8000/api/`.

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local Vite address shown in the terminal (normally `http://localhost:5173`).

## Data protection

- Use fictional learner data in demos and tests.
- Never commit real student personal data, passwords, API keys or database credentials.
- Before production use, configure a strong secret key, HTTPS, restricted allowed hosts, authentication, backups and school-specific access controls.
- Confirm each school's grading policy before configuring live grade bands.

## License

MIT license to be added with the first public release.


### Connecting the dashboard to the backend

The Learners, Classes & streams, Subjects and Overview screens now use the Django REST API. The dashboard uses HTTP Basic Authentication and does not save the password in browser storage.

1. Start the backend and apply migrations:
   ```bash
   cd backend
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```
2. Start the frontend in another terminal:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. Open the Vite address and sign in with the Django username and password created above.
4. Create classes/streams first, then register learners and add subjects.

By default the frontend connects to `http://127.0.0.1:8000/api`. To use another backend URL, create `frontend/.env.local` with:
```env
VITE_API_BASE_URL=https://your-backend-domain.example/api
```

The backend must allow the frontend's origin in `CORS_ALLOWED_ORIGINS`. Use HTTPS in deployed environments. Do not use a shared administrator account for normal staff access; create individual Django users with appropriate permissions before production deployment.


## Assessments and marks entry

The authenticated API and dashboard include assessment creation and learner marks entry.

- Create an assessment for a class, subject, term and academic year.
- Select a configured grading scale (CBE Eight-Level, Science and Mathematics A–E, Languages A–E, or another active scale).
- Set the assessment maximum score; marks are converted to percentages before grade-band matching.
- Enter marks for active learners in the selected class. Saving again updates existing marks rather than creating duplicate results.
- The API rejects duplicate learners in one submission, learners from another class, negative scores and scores above the assessment maximum.
- Assessment result responses include learner name, admission number, score, percentage, grade and grade description.

API routes (staff authentication required):

- `GET/POST /api/assessments/`
- `GET/PATCH/DELETE /api/assessments/{id}/`
- `GET/POST /api/assessments/{id}/results/`
- `GET /api/grading-scales/`

The assessment and result database models were included in the initial school migration, so this module adds API and frontend code without a new database migration. Run the normal migration command after pulling the latest repository to ensure the local database is current.


## Database backup and migration safety

Before applying migrations to a database containing school records, create and verify a backup. Follow [the database backup, migration and recovery guide](docs/DATA_BACKUP_AND_MIGRATIONS.md). For local SQLite development, run `python backend/scripts/backup_sqlite.py` from the repository root. PostgreSQL deployments must use `pg_dump` and test restores separately.
