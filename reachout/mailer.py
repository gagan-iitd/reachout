from __future__ import annotations

import mimetypes
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path


def send_email(
    to_email: str,
    subject: str,
    body: str,
    attachment_path: str | Path | None = None,
    dry_run: bool = False,
) -> None:
    sender_email = os.getenv("GMAIL_ADDRESS", "").strip()
    app_password = os.getenv("GMAIL_APP_PASSWORD", "").strip()

    if dry_run:
        attach_info = str(attachment_path) if attachment_path else "none"
        print(f"[DRY-RUN] To: {to_email} | Subject: {subject} | Attachment: {attach_info}")
        return

    if not sender_email or not app_password:
        raise RuntimeError("Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD environment variables first.")

    msg = EmailMessage()
    msg["From"] = sender_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    if attachment_path is not None:
        path = Path(attachment_path)
        if not path.is_file():
            raise FileNotFoundError(f"Attachment not found: {path}")
        mime_type, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
        msg.add_attachment(
            path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=path.name,
        )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
        server.starttls()
        server.login(sender_email, app_password)
        server.send_message(msg)