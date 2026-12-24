"""Offline item reminders. For now, a person enters each observation."""

import argparse
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).with_name("items.db")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("item", help='Item name, e.g. "house keys"')
    parser.add_argument("--seen", help="Record the last known location")
    args = parser.parse_args()

    item = args.item.strip()
    if not item or (args.seen is not None and not args.seen.strip()):
        parser.error("Enter a non-empty item and location.")

    with sqlite3.connect(DATABASE) as db:
        db.execute("CREATE TABLE IF NOT EXISTS items (name TEXT PRIMARY KEY, location TEXT)")
        if args.seen is not None:
            db.execute("INSERT OR REPLACE INTO items VALUES (?, ?)",
                       (item.casefold(), args.seen.strip()))

        row = db.execute("SELECT location FROM items WHERE name = ?", (item.casefold(),)).fetchone()
        if row:
            print(f"{item} — last seen: {row[0]}")
        else:
            print(f"No location recorded for {item} yet.")


if __name__ == "__main__":
    main()
