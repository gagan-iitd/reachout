from __future__ import annotations

import argparse
from pathlib import Path

from reachout.contacts import load_contacts
from reachout.generator import generate_draft
from reachout.mailer import send_email
from reachout.research import fetch_url_context
from reachout.storage import OutreachStore


def _edit_text_multiline(label: str, current: str) -> str:
    print(f"\n--- Editing {label} (finish with a single '.' line, empty to keep current) ---")
    lines: list[str] = []
    while True:
        line = input()
        if line == ".":
            break
        lines.append(line)
    updated = "\n".join(lines).strip()
    return updated if updated else current


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Grounded email outreach CLI with human review.")
    parser.add_argument("--csv", required=True, help="Path to input contacts CSV.")
    parser.add_argument("--db", default="reachout.db", help="Path to SQLite state DB.")
    parser.add_argument("--sender", required=True, help="Sender display name.")
    parser.add_argument("--purpose", default="Research / Sponsorship Inquiry", help="Outreach purpose.")
    parser.add_argument("--attach", default=None, help="Optional attachment path (e.g., resume.pdf).")
    parser.add_argument("--dry-run", action="store_true", help="Print emails instead of sending via SMTP.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    contacts = load_contacts(args.csv)
    store = OutreachStore(args.db)
    attachment = Path(args.attach) if args.attach else None

    for contact in contacts:
        if store.was_sent(contact.email):
            print(f"[SKIP-DUP] Already sent to {contact.email}")
            continue

        url_context = fetch_url_context(contact.url)
        draft = generate_draft(contact, url_context, sender_name=args.sender, purpose=args.purpose)

        while True:
            print("\n" + "=" * 64)
            print(f"To:       {contact.name} <{contact.email}> ({contact.organization})")
            print(f"Provider: {draft.provider} | Context fetched: {len(url_context)} chars")
            print(f"Subject:  {draft.subject}")
            print("-" * 64)
            print(draft.body)
            print("=" * 64)

            choice = input("[a]pprove / [e]dit / [s]kip / [q]uit: ").strip().lower()
            if choice == "e":
                new_subject = input(f"New subject [{draft.subject}]: ").strip()
                if new_subject:
                    draft.subject = new_subject
                draft.body = _edit_text_multiline("body", draft.body)
                continue

            if choice == "s":
                store.record(contact.email, contact.organization, "skipped", draft.subject)
                print(f"[SKIPPED] {contact.email}")
                break

            if choice == "q":
                print("Exiting review loop.")
                return 0

            if choice == "a":
                try:
                    send_email(
                        to_email=contact.email,
                        subject=draft.subject,
                        body=draft.body,
                        attachment_path=attachment,
                        dry_run=args.dry_run,
                    )
                    status = "dry_run" if args.dry_run else "sent"
                    store.record(contact.email, contact.organization, status, draft.subject)
                except Exception as exc:
                    store.record(contact.email, contact.organization, "failed", draft.subject, str(exc))
                    print(f"[FAILED] {contact.email}: {exc}")
                break

            print("Invalid choice. Enter a, e, s, or q.")

    return 0