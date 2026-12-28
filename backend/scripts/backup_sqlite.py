"""Create a verified SQLite backup of the local ShulePulse database.

Run from the repository root:
    python backend/scripts/backup_sqlite.py

This script intentionally refuses DATABASE_URL (PostgreSQL); use pg_dump for that.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    raise SystemExit(
        "DATABASE_URL is set. This is not a SQLite database; use pg_dump "
        "as described in docs/DATA_BACKUP_AND_MIGRATIONS.md."
    )

source = ROOT / "backend" / "db.sqlite3"
if not source.exists():
    raise SystemExit(f"Database not found: {source}")

backup_dir = ROOT / "backups"
backup_dir.mkdir(parents=True, exist_ok=True)
timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
destination = backup_dir / f"shulepulse-{timestamp}.sqlite3"

try:
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as src:
        with sqlite3.connect(destination) as dst:
            src.backup(dst)
            result = dst.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise RuntimeError(f"Backup integrity check failed: {result}")
except Exception:
    destination.unlink(missing_ok=True)
    raise

print(f"Backup verified: {destination}")
print(f"Size: {destination.stat().st_size:,} bytes")
