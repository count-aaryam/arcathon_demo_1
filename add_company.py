"""Add a company to the local SQLite CMDB.

This is a local utility script and is intentionally left untracked.
Run from the repository root, for example:
    python add_company.py "Contoso Ltd" --country US --vendor
"""
from __future__ import annotations

import argparse
import sqlite3
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Insert a company into database/cmdb.db")
    parser.add_argument("name", help="Company name")
    parser.add_argument("--country", default=None, help="Country code or name")
    parser.add_argument("--vendor", action="store_true")
    parser.add_argument("--manufacturer", action="store_true")
    parser.add_argument("--customer", action="store_true")
    parser.add_argument("--db", default=str(ROOT / "database" / "cmdb.db"))
    args = parser.parse_args()

    sys_id = uuid.uuid4().hex
    sql = """
        INSERT INTO core_company
            (sys_id, name, country, vendor, manufacturer, customer,
             sys_created_on, sys_updated_on)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
    """

    with sqlite3.connect(args.db) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute(
            sql,
            (
                sys_id,
                args.name,
                args.country,
                int(args.vendor),
                int(args.manufacturer),
                int(args.customer),
            ),
        )

    print(f"Added company: {args.name}")
    print(f"sys_id: {sys_id}")


if __name__ == "__main__":
    main()
