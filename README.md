# ShulePulse

**Smart School Management & Learner Analytics Platform**

ShulePulse is an open-source school management platform being developed with Kenyan schools in mind. Its first release focuses on learner records, assessment results, configurable grading, class ranking and learner performance insights.

## Technology

- **Frontend:** React, TypeScript, Vite, Tailwind CSS and Recharts
- **Backend:** Python and Django REST Framework
- **Database:** SQLite for local development; PostgreSQL-ready configuration
- **Charts:** Recharts

## Current development status

The initial dashboard and Django data foundation are in place. The dashboard currently displays fictional sample data. Backend modules include classes, learners, subjects, grading scales, grade bands, assessments and assessment results.

### Configurable grading

Schools can maintain multiple grading scales rather than being forced to use one national or institutional scheme. The initial scale types are:

- **CBE eight-level:** EE1, EE2, ME1, ME2, AE1, AE2, BE1 and BE2.
- **Traditional A–E:** A, B, C, D and E.
- **Custom:** any school-defined labels and score intervals.

Score boundaries are configured by the school in Django Admin. We have deliberately not assumed universal A–E boundaries, or silently assigned the CBE boundary for a score of zero. Each school should confirm its approved grading policy before entering grade bands.

Grade bands are checked for invalid ranges and overlapping intervals. Assessment results are stored as raw scores; percentage and grade are calculated against the assessment's maximum score and selected grading scale.

### API

- `GET /api/health/` — service health check
- `GET /api/grading-scales/` — active grading scales and their configured bands

### Planned modules

1. Learner, class, stream and subject management
2. Assessment setup and marks entry
3. Configurable grading scales and automatic grading
4. Ranking and subject performance analysis
5. CBE learner insights and intervention tracking
6. Academic reports and data exports
7. Role-based access for administrators and teachers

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

Open `http://127.0.0.1:8000/admin/` to create grading scales and configure their grade bands. The API is available at `http://127.0.0.1:8000/api/`.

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
