from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

REQUIRED_COLUMNS = ("name", "organization", "email", "context", "url")


@dataclass(frozen=True)
class Contact:
    name: str
    organization: str
    email: str
    context: str
    url: str


def _is_valid_email(value: str) -> bool:
    if "@" not in value:
        return False
    local, _, domain = value.partition("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


def _is_valid_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def load_contacts(csv_path: str | Path) -> list[Contact]:
    path = Path(csv_path)
    contacts: list[Contact] = []

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"CSV file is empty or missing a header: {path}")

        missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
        if missing:
            raise ValueError(f"Missing columns: {', '.join(missing)}")

        for row_num, row in enumerate(reader, start=2):
            cleaned = {col: (row.get(col) or "").strip() for col in REQUIRED_COLUMNS}
            if not any(cleaned.values()):
                continue

            if not all(cleaned[col] for col in ("name", "organization", "context")):
                raise ValueError(f"Row {row_num}: missing required text field")
            if not _is_valid_email(cleaned["email"]):
                raise ValueError(f"Row {row_num}: invalid email '{cleaned['email']}'")
            if not _is_valid_url(cleaned["url"]):
                raise ValueError(f"Row {row_num}: invalid url '{cleaned['url']}'")

            contacts.append(Contact(**cleaned))

    return contacts