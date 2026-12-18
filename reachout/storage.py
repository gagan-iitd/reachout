from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class OutreachStore:
    def __init__(self, db_path: str | Path = "reachout.db") -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS outreach_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    organization TEXT NOT NULL,
                    status TEXT NOT NULL,
                    subject TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_outreach_email_status
                ON outreach_log (email, status)
                """
            )

    def was_sent(self, email: str) -> bool:
        normalized = email.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM outreach_log WHERE lower(email) = ? AND status = 'sent' LIMIT 1",
                (normalized,),
            ).fetchone()
        return row is not None

    def record(
        self,
        email: str,
        organization: str,
        status: str,
        subject: str = "",
        error: str = "",
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO outreach_log (email, organization, status, subject, error, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (email.strip().lower(), organization.strip(), status, subject, error, now),
            )