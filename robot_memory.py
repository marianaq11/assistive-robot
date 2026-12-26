"""Offline, hardware-independent observation and last-confirmed-location storage."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
import sqlite3
from typing import Protocol

MIN_CONFIDENCE = 0.70
DEFAULT_DB = Path(__file__).with_name("demo_items.db")
MAX_TEXT = 120


def field_text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Enter a {field}.")
    value = value.strip()
    if len(value) > MAX_TEXT or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"{field.capitalize()} must be at most {MAX_TEXT} characters, with no control characters.")
    return value


@dataclass(frozen=True)
class Observation:
    label: str
    location: str
    confidence: float | None
    observed_at: datetime
    source: str

    def __post_init__(self):
        object.__setattr__(self, "label", field_text(self.label, "item name"))
        object.__setattr__(self, "location", field_text(self.location, "location"))
        if not isinstance(self.observed_at, datetime) or self.observed_at.utcoffset() is None:
            raise ValueError("Observation time must include a time zone.")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(timezone.utc))
        if self.source not in {"simulated", "manual", "corrected simulation"}:
            raise ValueError("Unknown observation source.")
        if self.source == "manual":
            if self.confidence is not None:
                raise ValueError("Manual records don't have a detector score.")
        elif (isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float))
              or not isfinite(self.confidence) or not 0 <= self.confidence <= 1):
            raise ValueError("Confidence must be a finite number between 0 and 1.")

    @classmethod
    def manual(cls, label: str, location: str):
        return cls(label, location, None, datetime.now(timezone.utc), "manual")


class Detector(Protocol):
    """Future camera integration supplies an adapter; no camera packages here."""
    def detect(self, frame: object, location: str) -> list[Observation]: ...


# Fixed fake classifier responses: no frame, classifier, camera, or ML involved.
SCENARIOS = {
    "keys": ("house keys", "kitchen table", 0.95, "House keys on kitchen table"),
    "wallet": ("wallet", "entryway shelf", 0.89, "Wallet on entryway shelf"),
    "glasses": ("glasses", "bedside table", 0.91, "Glasses on bedside table"),
    "uncertain": ("house keys", "living room sofa", 0.38, "Low-confidence keys suggestion"),
    "none": (None, None, None, "No object detected"),
}


class SimulatedDetector:
    def detect(self, frame: object, location: str = "") -> list[Observation]:
        if not isinstance(frame, str) or frame not in SCENARIOS:
            raise ValueError("Unknown simulated scene.")
        label, preset_location, score, _ = SCENARIOS[frame]
        if label is None:
            return []
        return [Observation(label, location or preset_location, score,
                            datetime.now(timezone.utc), "simulated")]


@dataclass(frozen=True)
class Record:
    observation: Observation
    confirmed_at: datetime


class ItemMemory:
    """A bounded, local SQLite store: only a last confirmed observation per name."""
    def __init__(self, path: Path | str = DEFAULT_DB):
        self.path = Path(path)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS confirmed_items (
                    name_key TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    location TEXT NOT NULL,
                    confidence REAL,
                    observed_at TEXT NOT NULL,
                    source TEXT NOT NULL,
                    confirmed_at TEXT NOT NULL
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.path)

    @staticmethod
    def _record(row) -> Record | None:
        if row is None:
            return None
        label, location, confidence, observed_at, source, confirmed_at = row
        return Record(
            Observation(label, location, confidence, datetime.fromisoformat(observed_at), source),
            datetime.fromisoformat(confirmed_at),
        )

    def lookup(self, label: str) -> Record | None:
        key = field_text(label, "item name").casefold()
        with self._connect() as db:
            row = db.execute("""
                SELECT label, location, confidence, observed_at, source, confirmed_at
                FROM confirmed_items WHERE name_key = ?
            """, (key,)).fetchone()
        return self._record(row)

    def recent(self) -> list[Record]:
        with self._connect() as db:
            rows = db.execute("""
                SELECT label, location, confidence, observed_at, source, confirmed_at
                FROM confirmed_items ORDER BY confirmed_at DESC, name_key LIMIT 100
            """).fetchall()
        return [self._record(row) for row in rows]

    def confirm(self, candidate: Observation, *, label: str | None = None,
                location: str | None = None) -> Record:
        """Save only an explicitly accepted candidate. Older candidates cannot overwrite."""
        if candidate.source != "manual" and candidate.confidence < MIN_CONFIDENCE:
            raise ValueError("This suggestion is too uncertain to save. Reject it and enter a manual record.")
        if candidate.source != "manual" and (label is not None or location is not None):
            new_label = field_text(label if label is not None else candidate.label, "item name")
            new_location = field_text(location if location is not None else candidate.location, "location")
            edited = (new_label, new_location) != (candidate.label, candidate.location)
            candidate = replace(candidate, label=new_label, location=new_location,
                                source="corrected simulation" if edited else candidate.source)
        observed = candidate.observed_at.isoformat(timespec="microseconds")
        now = datetime.now(timezone.utc)
        with self._connect() as db:
            # Transaction locks the read/write pair against concurrent requests.
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT observed_at FROM confirmed_items WHERE name_key = ?",
                                 (candidate.label.casefold(),)).fetchone()
            if current and datetime.fromisoformat(current[0]) > candidate.observed_at:
                raise ValueError("A newer confirmed record already exists. This older observation wasn't saved.")
            db.execute("""
                INSERT INTO confirmed_items VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name_key) DO UPDATE SET
                    label=excluded.label, location=excluded.location,
                    confidence=excluded.confidence, observed_at=excluded.observed_at,
                    source=excluded.source, confirmed_at=excluded.confirmed_at
            """, (candidate.label.casefold(), candidate.label, candidate.location,
                  candidate.confidence, observed, candidate.source,
                  now.isoformat(timespec="microseconds")))
        return Record(candidate, now)

    def record_manual(self, label: str, location: str) -> Record:
        return self.confirm(Observation.manual(label, location))

    def forget(self, label: str) -> bool:
        key = field_text(label, "item name").casefold()
        with self._connect() as db:
            return db.execute("DELETE FROM confirmed_items WHERE name_key = ?", (key,)).rowcount > 0
