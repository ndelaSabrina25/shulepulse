# ShulePulse platform implementation roadmap

ShulePulse is a multi-school Kenyan CBE school-management platform for primary (Grades 1–6), junior school (Grades 7–9), and senior school (Grades 10–12). A school can enable one, two, or all three sections in a single workspace.

## Implemented in this development branch

- Tenant-scoped school workspaces and workspace membership roles.
- CBE-only active grading scale; historical A–E records are retained but deactivated.
- Grade 1–12 class setup constrained by the sections enabled by the school.
- Learner register using assessment numbers.
- Teacher account creation and class/learning-area assignments.
- Teacher access to assigned classes, learners, assessments and marks.
- CBE strand and sub-strand data structures, with learner progress evidence levels (EE, ME, AE, BE).
- Assessment analytics grouped by class and learning area, including assessment-level ranking.
- Attendance recording and register.
- Guardian records and parent portal account invitation.
- Parent portal learner assessment, attendance, fee balance and published-announcement views.
- Fee accounts, charges, payments, credits and balance calculations (manual records; no payment gateway).
- School announcements and communication queue records.
- CSV learner and class report exports.
- Installable responsive web app manifest and app-shell service worker for Android/desktop installation.

## External integrations still required

- SMS and email providers: communication records can be queued, but no provider credentials or delivery adapter are configured, so external messages are not sent yet.
- Online fee collection: finance records are available, but M-Pesa/card payment processing and reconciliation are not connected.
- Native Android app: the current frontend is a responsive installable PWA. A signed native Android package, Play Store release and native push integration are a separate release task.
- PDF and Excel report templates: current report endpoints export CSV, which opens in Excel. Branded PDF/XLSX exports remain a reporting enhancement.
- Guardian onboarding: administrators can create portal credentials and share a one-time temporary password; automated email/SMS delivery and forced password change need to be added.

## Deployment and data safety

- All new academic, attendance, finance, guardian and communication records are associated with a school workspace.
- The new schema is introduced through forward migration 0009; do not run migrations on an existing local database until the full updated source is copied and a database backup has been made.
- Keep this branch as a review branch until deployment configuration, provider integrations and local migration checks are completed.
- Subscription checkout and subscription pricing are not part of the first release.
