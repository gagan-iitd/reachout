# Reachout

A lightweight, stdlib-first Python CLI for grounded cold email outreach with human-in-the-loop review and SQLite deduplication.

## Features
- **CSV Contact Loader & Validation** (`reachout/contacts.py`): Validates required columns, email format, and `http(s)` URLs.
- **SQLite Deduplication** (`reachout/storage.py`): Tracks `sent`, `skipped`, `dry_run`, and `failed` attempts so contacts aren't emailed twice.
- **URL Context Fetcher** (`reachout/research.py`): Extracts plain text from target URLs using `urllib` + `html.parser` with safe fallbacks.
- **Grounded LLM Drafts** (`reachout/generator.py`): Supports Groq and Gemini via raw HTTP with a zero-crash template fallback.
- **Gmail SMTP Mailer** (`reachout/mailer.py`): Supports optional attachments and `--dry-run` mode.
- **Interactive Review CLI** (`reachout/cli.py`): Approve (`a`), Edit (`e`), Skip (`s`), or Quit (`q`) before any email is sent.

## Usage
```cmd
python -m reachout --csv data\contacts.csv --sender "Your Name" --dry-run