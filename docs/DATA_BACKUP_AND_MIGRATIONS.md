# ShulePulse database backups, migrations and recovery

This guide protects learner, guardian, staff, assessment and finance records. **Never run migrations against a database containing real school records until a verified backup exists.**

## Where data is stored

- Local development defaults to SQLite at `backend/db.sqlite3`. It persists across application restarts because it is a disk database, not browser or in-memory storage.
- If `DATABASE_URL` is configured, Django uses the database identified by that URL (intended for PostgreSQL deployment).
- The SQLite backup script refuses to run when `DATABASE_URL` is set, so it cannot accidentally be mistaken for a PostgreSQL backup.
- The Git repository deliberately ignores database files and the `backups/` folder. Keep backups outside GitHub and preferably copy a second encrypted copy to a separate secure drive or approved storage.

## Before updating code or applying migrations (Windows PowerShell)

Open PowerShell in the repository root (the folder containing `backend` and `frontend`).

1. Stop the Django server with `Ctrl+C` in its terminal. This is an extra precaution before a schema update.
2. Create and verify a SQLite backup:

   ```powershell
   python backend/scripts/backup_sqlite.py
   ```

   The script creates `backups/shulepulse-YYYYMMDD-HHMMSS.sqlite3` and checks SQLite integrity. Confirm the printed path and copy that file to a separate safe location before proceeding.
3. Check migration state without changing the database:

   ```powershell
   cd backend
   python manage.py showmigrations school
   python manage.py migrate --plan
   ```

4. Only after confirming the backup is safe, apply migrations:

   ```powershell
   python manage.py migrate
   python manage.py check
   python manage.py showmigrations school
   ```

5. Run backend tests:

   ```powershell
   python manage.py test
   ```

Do not delete `db.sqlite3` to fix a migration error. Stop and investigate the error with the backup intact.

## PostgreSQL backup and restore

For a deployed PostgreSQL database, use PostgreSQL's `pg_dump` and `pg_restore` tools. Run these in a secure terminal where the database connection is configured. Do not paste credentials into chat or commit them to Git.

Create a custom-format backup:

```bash
pg_dump --format=custom --no-owner --file="shulepulse-YYYYMMDD-HHMMSS.dump" "$DATABASE_URL"
```

Verify the archive can be read:

```bash
pg_restore --list "shulepulse-YYYYMMDD-HHMMSS.dump"
```

Restore to a separate, empty recovery database first (replace the destination connection string):

```bash
pg_restore --clean --if-exists --no-owner --dbname="$RECOVERY_DATABASE_URL" "shulepulse-YYYYMMDD-HHMMSS.dump"
```

Check the restored application against that recovery database before considering a production restore. Never test restore commands against the live production database.

## Migration safety notes

The workspace migration `0008_workspace_scope_academic_records` assigns legacy unscoped classes, learners and subjects to a workspace. It intentionally stops if it detects multiple workspaces alongside unassigned academic records, because automatically choosing a school could expose or misassign learner data. Resolve that situation manually from a verified backup before retrying.

Migration `0009_extended_school_modules` adds school-management records; `0010_mark_submission_workflow` adds mark-submission status records. The migration files are versioned in Git. Do not edit an already-applied migration to repair a live database; create a new forward migration after reviewing the data impact.

## Recovery checklist

1. Stop the application.
2. Preserve a copy of the current database and logs for investigation.
3. Restore the verified backup to a separate database/file first.
4. Confirm learner counts, classes, assessment records and mark results.
5. Point a test copy of ShulePulse at the restored database and run the checks above.
6. Only then plan a controlled production recovery.

## Production readiness still required

- Configure a strong unique `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, HTTPS, restricted `DJANGO_ALLOWED_HOSTS`, and exact `CORS_ALLOWED_ORIGINS`.
- Use managed PostgreSQL with persistent storage and automated backups.
- Set a backup retention schedule and periodically test restoration.
- Restrict database and backup access to authorized operators.
- Agree on a school-data retention policy before importing real learner data.
