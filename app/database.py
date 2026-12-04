"""SQLite persistence layer for EOR GTD Distribution."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.models import (
    DriverProfile,
    PreseasonConfig,
    RaceEntry,
    RaceSession,
    ScoringConfig,
    normalize_series_class,
)

DEFAULT_PRESETS: dict[str, dict[str, Any]] = {
    "Balanced League + iR (25/40/25/10)": {
        "weight_qualifying": 25.0,
        "weight_finishing": 40.0,
        "weight_racecraft": 25.0,
        "weight_irating": 10.0,
        "subweight_race_pace": 65.0,
        "subweight_finish_pos": 35.0,
        "subweight_incidents": 55.0,
        "subweight_pos_delta": 30.0,
        "subweight_completion": 15.0,
    },
    "On-Track Only / No iR (30/45/25/0)": {
        "weight_qualifying": 30.0,
        "weight_finishing": 45.0,
        "weight_racecraft": 25.0,
        "weight_irating": 0.0,
        "subweight_race_pace": 65.0,
        "subweight_finish_pos": 35.0,
        "subweight_incidents": 55.0,
        "subweight_pos_delta": 30.0,
        "subweight_completion": 15.0,
    },
    "Pure Pace Focus (35/40/15/10)": {
        "weight_qualifying": 35.0,
        "weight_finishing": 40.0,
        "weight_racecraft": 15.0,
        "weight_irating": 10.0,
        "subweight_race_pace": 80.0,
        "subweight_finish_pos": 20.0,
        "subweight_incidents": 50.0,
        "subweight_pos_delta": 30.0,
        "subweight_completion": 20.0,
    },
    "Endurance & Racecraft (20/35/35/10)": {
        "weight_qualifying": 20.0,
        "weight_finishing": 35.0,
        "weight_racecraft": 35.0,
        "weight_irating": 10.0,
        "subweight_race_pace": 60.0,
        "subweight_finish_pos": 40.0,
        "subweight_incidents": 60.0,
        "subweight_pos_delta": 20.0,
        "subweight_completion": 20.0,
    },
    "iRating + Pace Hybrid (25/35/15/25)": {
        "weight_qualifying": 25.0,
        "weight_finishing": 35.0,
        "weight_racecraft": 15.0,
        "weight_irating": 25.0,
        "subweight_race_pace": 70.0,
        "subweight_finish_pos": 30.0,
        "subweight_incidents": 60.0,
        "subweight_pos_delta": 25.0,
        "subweight_completion": 15.0,
    },
}


class Database:
    """Thread-safe SQLite database manager for seasons, sessions, drivers, and configs."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS seasons (
                    name TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    season_name TEXT NOT NULL,
                    round_number INTEGER NOT NULL DEFAULT 1,
                    event_name TEXT NOT NULL,
                    track_name TEXT NOT NULL DEFAULT '',
                    event_date TEXT NOT NULL DEFAULT '',
                    subsession_id TEXT,
                    source_format TEXT NOT NULL DEFAULT 'csv',
                    notes TEXT NOT NULL DEFAULT '',
                    included INTEGER NOT NULL DEFAULT 1,
                    session_type TEXT NOT NULL DEFAULT 'race',
                    series_class TEXT NOT NULL DEFAULT 'GT3',
                    FOREIGN KEY (season_name) REFERENCES seasons(name) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    driver_key TEXT NOT NULL,
                    driver_name TEXT NOT NULL,
                    cust_id TEXT,
                    car_name TEXT NOT NULL DEFAULT '',
                    car_class TEXT NOT NULL DEFAULT '',
                    car_number TEXT NOT NULL DEFAULT '',
                    start_pos INTEGER,
                    finish_pos INTEGER,
                    qualify_time REAL,
                    avg_lap_time REAL,
                    best_lap_time REAL,
                    laps_completed INTEGER NOT NULL DEFAULT 0,
                    incidents INTEGER NOT NULL DEFAULT 0,
                    irating INTEGER,
                    out_status TEXT NOT NULL DEFAULT 'Running',
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_entries_session ON entries(session_id);
                CREATE INDEX IF NOT EXISTS idx_entries_driver ON entries(driver_key);

                CREATE TABLE IF NOT EXISTS driver_profiles (
                    driver_key TEXT PRIMARY KEY,
                    driver_name TEXT NOT NULL,
                    cust_id TEXT,
                    current_league_class TEXT,
                    locked_class TEXT,
                    steward_adjustment REAL NOT NULL DEFAULT 0.0,
                    steward_notes TEXT NOT NULL DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS season_driver_profiles (
                    season_name TEXT NOT NULL,
                    series_class TEXT NOT NULL DEFAULT 'GT3',
                    driver_key TEXT NOT NULL,
                    current_league_class TEXT,
                    locked_class TEXT,
                    steward_adjustment REAL NOT NULL DEFAULT 0.0,
                    steward_notes TEXT NOT NULL DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY (season_name, series_class, driver_key),
                    FOREIGN KEY (season_name) REFERENCES seasons(name) ON DELETE CASCADE,
                    FOREIGN KEY (driver_key) REFERENCES driver_profiles(driver_key) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL
                );
                """
            )
            # Seamless schema migration for existing databases
            sess_cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "session_type" not in sess_cols:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN session_type TEXT NOT NULL DEFAULT 'race'"
                )
            if "series_class" not in sess_cols:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN series_class TEXT NOT NULL DEFAULT 'GT3'"
                )
            cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(driver_profiles)").fetchall()
            }
            if "current_league_class" not in cols:
                conn.execute(
                    "ALTER TABLE driver_profiles ADD COLUMN current_league_class TEXT"
                )
            if "active" not in cols:
                conn.execute(
                    "ALTER TABLE driver_profiles ADD COLUMN active INTEGER NOT NULL DEFAULT 1"
                )
            # Seamless migration: upgrade v1 season_driver_profiles (without series_class) to per-(season, class)
            sdp_cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(season_driver_profiles)").fetchall()
            }
            if "series_class" not in sdp_cols:
                conn.executescript(
                    """
                    ALTER TABLE season_driver_profiles RENAME TO season_driver_profiles_v1;
                    CREATE TABLE season_driver_profiles (
                        season_name TEXT NOT NULL,
                        series_class TEXT NOT NULL DEFAULT 'GT3',
                        driver_key TEXT NOT NULL,
                        current_league_class TEXT,
                        locked_class TEXT,
                        steward_adjustment REAL NOT NULL DEFAULT 0.0,
                        steward_notes TEXT NOT NULL DEFAULT '',
                        active INTEGER NOT NULL DEFAULT 1,
                        PRIMARY KEY (season_name, series_class, driver_key),
                        FOREIGN KEY (season_name) REFERENCES seasons(name) ON DELETE CASCADE,
                        FOREIGN KEY (driver_key) REFERENCES driver_profiles(driver_key) ON DELETE CASCADE
                    );
                    INSERT OR IGNORE INTO season_driver_profiles (
                        season_name, series_class, driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    )
                    SELECT
                        season_name, 'GT3', driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    FROM season_driver_profiles_v1;
                    DROP TABLE season_driver_profiles_v1;
                    """
                )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_sdp_season_class ON season_driver_profiles(season_name, series_class)"
            )
            # Ensure at least one default season exists
            cur = conn.execute("SELECT COUNT(*) FROM seasons")
            if cur.fetchone()[0] == 0:
                now = datetime.now(timezone.utc).isoformat()
                conn.execute(
                    "INSERT INTO seasons(name, created_at) VALUES (?, ?)",
                    ("Season 1", now),
                )
            # One-time migration: backfill per-season GT3 roster state from legacy global driver_profiles
            # (scoped to GT3 so inactive GT3 drivers remain active in LMP2/GTP).
            migrated = conn.execute(
                "SELECT 1 FROM settings WHERE key = 'season_profiles_migrated_v1'"
            ).fetchone()
            if not migrated:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO season_driver_profiles (
                        season_name, series_class, driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    )
                    SELECT
                        s.name,
                        'GT3',
                        dp.driver_key,
                        dp.current_league_class,
                        dp.locked_class,
                        dp.steward_adjustment,
                        dp.steward_notes,
                        dp.active
                    FROM seasons s
                    CROSS JOIN driver_profiles dp
                    WHERE dp.current_league_class IS NOT NULL
                       OR dp.locked_class IS NOT NULL
                       OR dp.steward_adjustment != 0.0
                       OR dp.steward_notes != ''
                       OR dp.active = 0
                    """
                )
                conn.execute(
                    "INSERT OR REPLACE INTO settings(key, value_json) VALUES ('season_profiles_migrated_v1', '1')"
                )

    # ── Seasons ───────────────────────────────────────────────────────────────

    def list_seasons(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT name FROM seasons ORDER BY created_at ASC, name ASC"
            ).fetchall()
            return [r["name"] for r in rows]

    def create_season(self, name: str) -> str:
        clean = name.strip()
        if not clean:
            raise ValueError("Season name cannot be empty.")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM seasons WHERE name = ?", (clean,)
            ).fetchone()
            if existing:
                return clean
            prev_row = conn.execute(
                "SELECT name FROM seasons ORDER BY created_at DESC, name DESC LIMIT 1"
            ).fetchone()
            conn.execute(
                "INSERT INTO seasons(name, created_at) VALUES (?, ?)",
                (clean, now),
            )
            # Carry forward league placements & active flags from the most recent prior season
            # as an independent snapshot so editing the new season never alters prior seasons.
            if prev_row:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO season_driver_profiles (
                        season_name, series_class, driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    )
                    SELECT
                        ?, series_class, driver_key, current_league_class,
                        NULL, 0.0, '', active
                    FROM season_driver_profiles
                    WHERE season_name = ?
                      AND (current_league_class IS NOT NULL OR active = 0)
                    """,
                    (clean, prev_row["name"]),
                )
        return clean

    def rename_season(self, old_name: str, new_name: str) -> str:
        """Atomically rename a season while preserving chronological order, sessions, and saved configs."""
        clean_old = old_name.strip()
        clean_new = new_name.strip()
        if not clean_new:
            raise ValueError("Season name cannot be empty.")
        if clean_old == clean_new:
            return clean_new

        with self._connect() as conn:
            row = conn.execute(
                "SELECT created_at FROM seasons WHERE name = ?", (clean_old,)
            ).fetchone()
            if not row:
                raise ValueError(f"Season '{clean_old}' does not exist.")
            dup = conn.execute(
                "SELECT 1 FROM seasons WHERE name = ?", (clean_new,)
            ).fetchone()
            if dup:
                raise ValueError(f"A season named '{clean_new}' already exists.")

            # Insert new season with original created_at so season ordering is preserved
            conn.execute(
                "INSERT INTO seasons(name, created_at) VALUES (?, ?)",
                (clean_new, row["created_at"]),
            )
            conn.execute(
                "UPDATE sessions SET season_name = ? WHERE season_name = ?",
                (clean_new, clean_old),
            )
            conn.execute(
                "UPDATE season_driver_profiles SET season_name = ? WHERE season_name = ?",
                (clean_new, clean_old),
            )
            for prefix in ("config:", "config:LMP2:", "config:GTP:", "preseason_config:"):
                cfg_row = conn.execute(
                    "SELECT value_json FROM settings WHERE key = ?",
                    (f"{prefix}{clean_old}",),
                ).fetchone()
                if cfg_row:
                    conn.execute(
                        """
                        INSERT INTO settings(key, value_json) VALUES (?, ?)
                        ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                        """,
                        (f"{prefix}{clean_new}", cfg_row["value_json"]),
                    )
                    conn.execute(
                        "DELETE FROM settings WHERE key = ?",
                        (f"{prefix}{clean_old}",),
                    )
            conn.execute("DELETE FROM seasons WHERE name = ?", (clean_old,))
        return clean_new

    def delete_season(self, name: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM seasons WHERE name = ?", (name,))
            conn.execute(
                "DELETE FROM settings WHERE key IN (?, ?, ?, ?)",
                (
                    f"config:{name}",
                    f"config:LMP2:{name}",
                    f"config:GTP:{name}",
                    f"preseason_config:{name}",
                ),
            )
            cur = conn.execute("SELECT COUNT(*) FROM seasons")
            if cur.fetchone()[0] == 0:
                now = datetime.now(timezone.utc).isoformat()
                conn.execute(
                    "INSERT INTO seasons(name, created_at) VALUES (?, ?)",
                    ("Season 1", now),
                )

    # ── Sessions & Entries ────────────────────────────────────────────────────

    def add_session(self, session: RaceSession) -> int:
        self.create_season(session.season_name)
        stype = session.session_type if session.session_type in ("race", "preseason") else "race"
        sclass = normalize_series_class(session.series_class)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO sessions (
                    season_name, round_number, event_name, track_name,
                    event_date, subsession_id, source_format, notes,
                    included, session_type, series_class
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.season_name,
                    int(session.round_number),
                    session.event_name.strip() or (f"Test {session.round_number}" if stype == "preseason" else f"Round {session.round_number}"),
                    session.track_name.strip(),
                    session.event_date.strip(),
                    session.subsession_id,
                    session.source_format,
                    session.notes,
                    1 if session.included else 0,
                    stype,
                    sclass,
                ),
            )
            session_id = int(cur.lastrowid)
            for entry in session.entries:
                self._insert_entry(conn, session_id, entry)
                self._upsert_driver_profile_basic(conn, entry)
            return session_id

    def _insert_entry(
        self, conn: sqlite3.Connection, session_id: int, entry: RaceEntry
    ) -> None:
        conn.execute(
            """
            INSERT INTO entries (
                session_id, driver_key, driver_name, cust_id, car_name,
                car_class, car_number, start_pos, finish_pos, qualify_time,
                avg_lap_time, best_lap_time, laps_completed, incidents,
                irating, out_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                entry.driver_key,
                entry.driver_name,
                entry.cust_id,
                entry.car_name,
                entry.car_class,
                entry.car_number,
                entry.start_pos,
                entry.finish_pos,
                entry.qualify_time,
                entry.avg_lap_time,
                entry.best_lap_time,
                int(entry.laps_completed or 0),
                int(entry.incidents or 0),
                entry.irating,
                entry.out_status or "Running",
            ),
        )

    def _upsert_driver_profile_basic(
        self, conn: sqlite3.Connection, entry: RaceEntry
    ) -> None:
        conn.execute(
            """
            INSERT INTO driver_profiles (driver_key, driver_name, cust_id)
            VALUES (?, ?, ?)
            ON CONFLICT(driver_key) DO UPDATE SET
                driver_name = excluded.driver_name,
                cust_id = COALESCE(excluded.cust_id, driver_profiles.cust_id)
            """,
            (entry.driver_key, entry.driver_name, entry.cust_id),
        )

    def merge_qualifying_into_session(
        self, session_id: int, quali_entries: list[RaceEntry]
    ) -> int:
        """Merge qualifying times from a separate Quali export into an existing race session."""
        updated = 0
        by_key = {e.driver_key: e for e in quali_entries if e.qualify_time is not None}
        by_name = {
            e.driver_name.strip().lower(): e
            for e in quali_entries
            if e.qualify_time is not None
        }
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, driver_key, driver_name FROM entries WHERE session_id = ?",
                (session_id,),
            ).fetchall()
            for row in rows:
                match = by_key.get(row["driver_key"]) or by_name.get(
                    row["driver_name"].strip().lower()
                )
                if match and match.qualify_time is not None:
                    conn.execute(
                        "UPDATE entries SET qualify_time = ? WHERE id = ?",
                        (match.qualify_time, row["id"]),
                    )
                    updated += 1
        return updated

    def list_sessions(
        self,
        season_name: Optional[str] = None,
        include_entries: bool = True,
        session_type: Optional[str] = "race",
        series_class: Optional[str] = "GT3",
    ) -> list[RaceSession]:
        with self._connect() as conn:
            clauses: list[str] = []
            params: list[Any] = []
            if season_name:
                clauses.append("season_name = ?")
                params.append(season_name)
            if session_type in ("race", "preseason"):
                clauses.append("session_type = ?")
                params.append(session_type)
            if series_class and series_class != "__all__":
                clauses.append("series_class = ?")
                params.append(normalize_series_class(series_class))
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(
                f"""
                SELECT * FROM sessions
                {where}
                ORDER BY season_name ASC, round_number ASC, event_date ASC, id ASC
                """,
                params,
            ).fetchall()

            sessions: list[RaceSession] = []
            for r in rows:
                entries: list[RaceEntry] = []
                if include_entries:
                    erows = conn.execute(
                        """
                        SELECT * FROM entries
                        WHERE session_id = ?
                        ORDER BY COALESCE(finish_pos, 9999) ASC, COALESCE(best_lap_time, 999999) ASC, driver_name ASC
                        """,
                        (r["id"],),
                    ).fetchall()
                    entries = [self._row_to_entry(er) for er in erows]
                sessions.append(
                    RaceSession(
                        id=r["id"],
                        season_name=r["season_name"],
                        round_number=r["round_number"],
                        event_name=r["event_name"],
                        track_name=r["track_name"],
                        event_date=r["event_date"],
                        subsession_id=r["subsession_id"],
                        source_format=r["source_format"],
                        notes=r["notes"],
                        included=bool(r["included"]),
                        session_type=r["session_type"] or "race",
                        series_class=normalize_series_class(r["series_class"]),
                        entries=entries,
                    )
                )
            return sessions

    def get_session(self, session_id: int) -> Optional[RaceSession]:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not r:
                return None
            erows = conn.execute(
                """
                SELECT * FROM entries
                WHERE session_id = ?
                ORDER BY COALESCE(finish_pos, 9999) ASC, COALESCE(best_lap_time, 999999) ASC, driver_name ASC
                """,
                (session_id,),
            ).fetchall()
            return RaceSession(
                id=r["id"],
                season_name=r["season_name"],
                round_number=r["round_number"],
                event_name=r["event_name"],
                track_name=r["track_name"],
                event_date=r["event_date"],
                subsession_id=r["subsession_id"],
                source_format=r["source_format"],
                notes=r["notes"],
                included=bool(r["included"]),
                session_type=r["session_type"] or "race",
                series_class=normalize_series_class(r["series_class"]),
                entries=[self._row_to_entry(er) for er in erows],
            )

    def get_class_session_counts(
        self, season_name: str, session_type: str = "race"
    ) -> dict[str, int]:
        counts = {"GT3": 0, "LMP2": 0, "GTP": 0}
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT series_class, COUNT(*) AS cnt
                FROM sessions
                WHERE season_name = ? AND session_type = ?
                GROUP BY series_class
                """,
                (season_name, session_type),
            ).fetchall()
            for r in rows:
                cls = normalize_series_class(r["series_class"])
                counts[cls] = int(r["cnt"] or 0)
        return counts

    def update_session_meta(
        self,
        session_id: int,
        round_number: Optional[int] = None,
        event_name: Optional[str] = None,
        track_name: Optional[str] = None,
        event_date: Optional[str] = None,
        included: Optional[bool] = None,
        notes: Optional[str] = None,
    ) -> None:
        fields: list[str] = []
        values: list[Any] = []
        if round_number is not None:
            fields.append("round_number = ?")
            values.append(int(round_number))
        if event_name is not None:
            fields.append("event_name = ?")
            values.append(event_name.strip())
        if track_name is not None:
            fields.append("track_name = ?")
            values.append(track_name.strip())
        if event_date is not None:
            fields.append("event_date = ?")
            values.append(event_date.strip())
        if included is not None:
            fields.append("included = ?")
            values.append(1 if included else 0)
        if notes is not None:
            fields.append("notes = ?")
            values.append(notes)
        if not fields:
            return
        values.append(session_id)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?", values
            )

    def delete_session(self, session_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def update_entry(self, entry_id: int, updates: dict[str, Any]) -> None:
        allowed = {
            "driver_name",
            "car_name",
            "car_class",
            "start_pos",
            "finish_pos",
            "qualify_time",
            "avg_lap_time",
            "best_lap_time",
            "laps_completed",
            "incidents",
            "irating",
            "out_status",
        }
        fields: list[str] = []
        values: list[Any] = []
        for k, v in updates.items():
            if k in allowed:
                fields.append(f"{k} = ?")
                values.append(v)
        if not fields:
            return
        values.append(entry_id)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE entries SET {', '.join(fields)} WHERE id = ?", values
            )

    def delete_entry(self, entry_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))

    def next_round_number(
        self,
        season_name: str,
        session_type: str = "race",
        series_class: str = "GT3",
    ) -> int:
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(MAX(round_number), 0) AS m
                FROM sessions
                WHERE season_name = ? AND session_type = ? AND series_class = ?
                """,
                (season_name, session_type, sclass),
            ).fetchone()
            return int(row["m"]) + 1

    # ── Driver Profiles & Steward Overrides ───────────────────────────────────

    def _ensure_season_row(self, conn: sqlite3.Connection, season_name: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT OR IGNORE INTO seasons(name, created_at) VALUES (?, ?)",
            (season_name, now),
        )

    def _ensure_driver_row(
        self,
        conn: sqlite3.Connection,
        driver_key: str,
        driver_name: Optional[str] = None,
        cust_id: Optional[str] = None,
    ) -> None:
        existing = conn.execute(
            "SELECT driver_name, cust_id FROM driver_profiles WHERE driver_key = ?",
            (driver_key,),
        ).fetchone()
        if existing:
            if driver_name or cust_id:
                conn.execute(
                    """
                    UPDATE driver_profiles
                    SET driver_name = COALESCE(?, driver_name),
                        cust_id = COALESCE(?, cust_id)
                    WHERE driver_key = ?
                    """,
                    (driver_name or None, cust_id or None, driver_key),
                )
        else:
            conn.execute(
                """
                INSERT INTO driver_profiles (driver_key, driver_name, cust_id)
                VALUES (?, ?, ?)
                """,
                (driver_key, driver_name or driver_key, cust_id),
            )

    def _fetch_profile_row(
        self,
        conn: sqlite3.Connection,
        driver_key: str,
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> sqlite3.Row:
        if season_name is not None:
            sclass = normalize_series_class(series_class)
            return conn.execute(
                """
                SELECT
                    dp.driver_key,
                    dp.driver_name,
                    dp.cust_id,
                    sdp.current_league_class AS current_league_class,
                    sdp.locked_class AS locked_class,
                    COALESCE(sdp.steward_adjustment, 0.0) AS steward_adjustment,
                    COALESCE(sdp.steward_notes, '') AS steward_notes,
                    COALESCE(sdp.active, 1) AS active
                FROM driver_profiles dp
                LEFT JOIN season_driver_profiles sdp
                  ON sdp.driver_key = dp.driver_key
                 AND sdp.season_name = ?
                 AND sdp.series_class = ?
                WHERE dp.driver_key = ?
                """,
                (season_name, sclass, driver_key),
            ).fetchone()
        return conn.execute(
            "SELECT * FROM driver_profiles WHERE driver_key = ?",
            (driver_key,),
        ).fetchone()

    def get_driver_profiles(
        self,
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> dict[str, DriverProfile]:
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            if season_name is not None:
                rows = conn.execute(
                    """
                    SELECT
                        dp.driver_key,
                        dp.driver_name,
                        dp.cust_id,
                        sdp.current_league_class AS current_league_class,
                        sdp.locked_class AS locked_class,
                        COALESCE(sdp.steward_adjustment, 0.0) AS steward_adjustment,
                        COALESCE(sdp.steward_notes, '') AS steward_notes,
                        COALESCE(sdp.active, 1) AS active
                    FROM driver_profiles dp
                    LEFT JOIN season_driver_profiles sdp
                      ON sdp.driver_key = dp.driver_key
                     AND sdp.season_name = ?
                     AND sdp.series_class = ?
                    ORDER BY dp.driver_name COLLATE NOCASE ASC
                    """,
                    (season_name, sclass),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM driver_profiles ORDER BY driver_name COLLATE NOCASE ASC"
                ).fetchall()
            return {r["driver_key"]: self._row_to_profile(r) for r in rows}

    def set_driver_active(
        self,
        driver_key: str,
        active: bool,
        driver_name: Optional[str] = None,
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> DriverProfile:
        """Mark a driver Active or Inactive (scoped per season & series class when season_name is given)."""
        val = 1 if active else 0
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, season_name)
                self._ensure_driver_row(conn, driver_key, driver_name)
                conn.execute(
                    """
                    INSERT INTO season_driver_profiles (season_name, series_class, driver_key, active)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        active = excluded.active
                    """,
                    (season_name, sclass, driver_key, val),
                )
            else:
                existing = conn.execute(
                    "SELECT * FROM driver_profiles WHERE driver_key = ?",
                    (driver_key,),
                ).fetchone()
                if existing:
                    conn.execute(
                        "UPDATE driver_profiles SET active = ? WHERE driver_key = ?",
                        (val, driver_key),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO driver_profiles (driver_key, driver_name, active)
                        VALUES (?, ?, ?)
                        """,
                        (driver_key, driver_name or driver_key, val),
                    )
            row = self._fetch_profile_row(conn, driver_key, season_name, sclass)
            return self._row_to_profile(row)

    def set_driver_league_class(
        self,
        driver_key: str,
        current_league_class: Optional[str],
        driver_name: Optional[str] = None,
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> DriverProfile:
        """Assign or clear a driver's league placement (GTD Pro / GTD / None), scoped per season & class when season_name is given."""
        clean_cls = (
            current_league_class
            if current_league_class in ("GTD Pro", "GTD")
            else None
        )
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, season_name)
                self._ensure_driver_row(conn, driver_key, driver_name)
                conn.execute(
                    """
                    INSERT INTO season_driver_profiles (season_name, series_class, driver_key, current_league_class)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        current_league_class = excluded.current_league_class
                    """,
                    (season_name, sclass, driver_key, clean_cls),
                )
            else:
                existing = conn.execute(
                    "SELECT * FROM driver_profiles WHERE driver_key = ?",
                    (driver_key,),
                ).fetchone()
                if existing:
                    conn.execute(
                        "UPDATE driver_profiles SET current_league_class = ? WHERE driver_key = ?",
                        (clean_cls, driver_key),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO driver_profiles (driver_key, driver_name, current_league_class)
                        VALUES (?, ?, ?)
                        """,
                        (driver_key, driver_name or driver_key, clean_cls),
                    )
            row = self._fetch_profile_row(conn, driver_key, season_name, sclass)
            return self._row_to_profile(row)

    def bulk_set_driver_league_classes(
        self,
        updates: dict[str, Optional[str]],
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> int:
        """Atomically update current_league_class for multiple drivers (scoped per season & class when season_name is given)."""
        count = 0
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, season_name)
            for dkey, cls_val in updates.items():
                clean_cls = cls_val if cls_val in ("GTD Pro", "GTD") else None
                if season_name is not None:
                    exists = conn.execute(
                        "SELECT 1 FROM driver_profiles WHERE driver_key = ?",
                        (dkey,),
                    ).fetchone()
                    if not exists:
                        continue
                    conn.execute(
                        """
                        INSERT INTO season_driver_profiles (season_name, series_class, driver_key, current_league_class)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                            current_league_class = excluded.current_league_class
                        """,
                        (season_name, sclass, dkey, clean_cls),
                    )
                    count += 1
                else:
                    cur = conn.execute(
                        "UPDATE driver_profiles SET current_league_class = ? WHERE driver_key = ?",
                        (clean_cls, dkey),
                    )
                    count += cur.rowcount
        return count

    def add_roster_driver(
        self,
        driver_key: str,
        driver_name: str,
        cust_id: Optional[str] = None,
        current_league_class: Optional[str] = None,
        steward_notes: str = "",
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> DriverProfile:
        """Manually add or update a driver in the league roster (scoped per season & class when season_name is given)."""
        clean_name = driver_name.strip()
        if not clean_name:
            raise ValueError("Driver name cannot be empty.")
        clean_cls = (
            current_league_class
            if current_league_class in ("GTD Pro", "GTD")
            else None
        )
        clean_cid = str(cust_id).strip() if cust_id and str(cust_id).strip() else None
        clean_notes = steward_notes.strip()
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, season_name)
                conn.execute(
                    """
                    INSERT INTO driver_profiles (driver_key, driver_name, cust_id)
                    VALUES (?, ?, ?)
                    ON CONFLICT(driver_key) DO UPDATE SET
                        driver_name = excluded.driver_name,
                        cust_id = COALESCE(excluded.cust_id, driver_profiles.cust_id)
                    """,
                    (driver_key, clean_name, clean_cid),
                )
                conn.execute(
                    """
                    INSERT INTO season_driver_profiles (
                        season_name, series_class, driver_key, current_league_class, steward_notes
                    ) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        current_league_class = excluded.current_league_class,
                        steward_notes = CASE
                            WHEN excluded.steward_notes != '' THEN excluded.steward_notes
                            ELSE season_driver_profiles.steward_notes
                        END
                    """,
                    (season_name, sclass, driver_key, clean_cls, clean_notes),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO driver_profiles (
                        driver_key, driver_name, cust_id,
                        current_league_class, steward_notes
                    ) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(driver_key) DO UPDATE SET
                        driver_name = excluded.driver_name,
                        cust_id = COALESCE(excluded.cust_id, driver_profiles.cust_id),
                        current_league_class = excluded.current_league_class,
                        steward_notes = CASE
                            WHEN excluded.steward_notes != '' THEN excluded.steward_notes
                            ELSE driver_profiles.steward_notes
                        END
                    """,
                    (driver_key, clean_name, clean_cid, clean_cls, clean_notes),
                )
            row = self._fetch_profile_row(conn, driver_key, season_name, sclass)
            return self._row_to_profile(row)

    def delete_driver_profile(self, driver_key: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM driver_profiles WHERE driver_key = ?", (driver_key,)
            )

    def get_driver_class_membership(self) -> dict[str, set[str]]:
        """Map each driver_key to the set of series_class values ('GT3', 'LMP2', 'GTP') they have entries in."""
        membership: dict[str, set[str]] = {}
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT e.driver_key, s.series_class
                FROM entries e
                JOIN sessions s ON s.id = e.session_id
                """
            ).fetchall()
            for r in rows:
                membership.setdefault(r["driver_key"], set()).add(
                    normalize_series_class(r["series_class"])
                )
        return membership

    def get_driver_latest_telemetry(
        self, series_class: Optional[str] = None
    ) -> dict[str, dict[str, Any]]:
        """Fetch latest car, iRating, and total imported races per driver (optionally scoped to one class)."""
        with self._connect() as conn:
            if series_class and series_class != "__all__":
                sclass = normalize_series_class(series_class)
                rows = conn.execute(
                    """
                    SELECT
                        e.driver_key,
                        COUNT(DISTINCT e.session_id) AS total_races,
                        (
                            SELECT e2.car_name FROM entries e2
                            JOIN sessions s2 ON s2.id = e2.session_id
                            WHERE e2.driver_key = e.driver_key AND e2.car_name != '' AND s2.series_class = ?
                            ORDER BY e2.id DESC LIMIT 1
                        ) AS latest_car,
                        (
                            SELECT e3.irating FROM entries e3
                            JOIN sessions s3 ON s3.id = e3.session_id
                            WHERE e3.driver_key = e.driver_key AND e3.irating IS NOT NULL AND s3.series_class = ?
                            ORDER BY e3.id DESC LIMIT 1
                        ) AS latest_irating
                    FROM entries e
                    JOIN sessions s ON s.id = e.session_id
                    WHERE s.series_class = ?
                    GROUP BY e.driver_key
                    """,
                    (sclass, sclass, sclass),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        e.driver_key,
                        COUNT(DISTINCT e.session_id) AS total_races,
                        (
                            SELECT e2.car_name FROM entries e2
                            WHERE e2.driver_key = e.driver_key AND e2.car_name != ''
                            ORDER BY e2.id DESC LIMIT 1
                        ) AS latest_car,
                        (
                            SELECT e3.irating FROM entries e3
                            WHERE e3.driver_key = e.driver_key AND e3.irating IS NOT NULL
                            ORDER BY e3.id DESC LIMIT 1
                        ) AS latest_irating
                    FROM entries e
                    GROUP BY e.driver_key
                    """
                ).fetchall()
            return {
                r["driver_key"]: {
                    "total_races": int(r["total_races"] or 0),
                    "latest_car": r["latest_car"] or "",
                    "latest_irating": r["latest_irating"],
                }
                for r in rows
            }

    def update_driver_profile(
        self,
        driver_key: str,
        locked_class: Optional[str] = None,
        steward_adjustment: float = 0.0,
        steward_notes: str = "",
        driver_name: Optional[str] = None,
        current_league_class: Any = ...,
        active: Any = ...,
        season_name: Optional[str] = None,
        series_class: str = "GT3",
    ) -> DriverProfile:
        clean_lock = locked_class if locked_class in ("GTD Pro", "GTD") else None
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, season_name)
                self._ensure_driver_row(conn, driver_key, driver_name)
                existing_s = conn.execute(
                    "SELECT * FROM season_driver_profiles WHERE season_name = ? AND series_class = ? AND driver_key = ?",
                    (season_name, sclass, driver_key),
                ).fetchone()
                if current_league_class is ...:
                    clean_current = (
                        existing_s["current_league_class"] if existing_s else None
                    )
                else:
                    clean_current = (
                        current_league_class
                        if current_league_class in ("GTD Pro", "GTD")
                        else None
                    )
                if active is ...:
                    clean_active = int(existing_s["active"]) if existing_s else 1
                else:
                    clean_active = 1 if active else 0
                conn.execute(
                    """
                    INSERT INTO season_driver_profiles (
                        season_name, series_class, driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        current_league_class = excluded.current_league_class,
                        locked_class = excluded.locked_class,
                        steward_adjustment = excluded.steward_adjustment,
                        steward_notes = excluded.steward_notes,
                        active = excluded.active
                    """,
                    (
                        season_name,
                        sclass,
                        driver_key,
                        clean_current,
                        clean_lock,
                        float(steward_adjustment),
                        steward_notes or "",
                        clean_active,
                    ),
                )
                row = self._fetch_profile_row(conn, driver_key, season_name, sclass)
                return self._row_to_profile(row)

            existing = conn.execute(
                "SELECT * FROM driver_profiles WHERE driver_key = ?",
                (driver_key,),
            ).fetchone()
            if current_league_class is ...:
                clean_current = (
                    existing["current_league_class"] if existing else None
                )
            else:
                clean_current = (
                    current_league_class
                    if current_league_class in ("GTD Pro", "GTD")
                    else None
                )
            if active is ...:
                clean_active = int(existing["active"]) if existing else 1
            else:
                clean_active = 1 if active else 0

            if existing:
                name = driver_name or existing["driver_name"]
                conn.execute(
                    """
                    UPDATE driver_profiles
                    SET driver_name = ?, current_league_class = ?,
                        locked_class = ?, steward_adjustment = ?,
                        steward_notes = ?, active = ?
                    WHERE driver_key = ?
                    """,
                    (
                        name,
                        clean_current,
                        clean_lock,
                        float(steward_adjustment),
                        steward_notes or "",
                        clean_active,
                        driver_key,
                    ),
                )
            else:
                name = driver_name or driver_key
                conn.execute(
                    """
                    INSERT INTO driver_profiles (
                        driver_key, driver_name, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        driver_key,
                        name,
                        clean_current,
                        clean_lock,
                        float(steward_adjustment),
                        steward_notes or "",
                        clean_active,
                    ),
                )
            row = conn.execute(
                "SELECT * FROM driver_profiles WHERE driver_key = ?",
                (driver_key,),
            ).fetchone()
            return self._row_to_profile(row)

    @staticmethod
    def _row_to_profile(row: sqlite3.Row) -> DriverProfile:
        return DriverProfile(
            driver_key=row["driver_key"],
            driver_name=row["driver_name"],
            cust_id=row["cust_id"],
            current_league_class=row["current_league_class"],
            locked_class=row["locked_class"],
            steward_adjustment=float(row["steward_adjustment"] or 0.0),
            steward_notes=row["steward_notes"] or "",
            active=bool(row["active"]) if row["active"] is not None else True,
        )

    # ── Config & Presets ──────────────────────────────────────────────────────

    def _config_key(self, season_name: str, series_class: str = "GT3") -> str:
        sclass = normalize_series_class(series_class)
        if sclass == "GT3":
            return f"config:{season_name}"
        return f"config:{sclass}:{season_name}"

    def get_config(
        self, season_name: str = "__default__", series_class: str = "GT3"
    ) -> ScoringConfig:
        sclass = normalize_series_class(series_class)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM settings WHERE key = ?",
                (self._config_key(season_name, sclass),),
            ).fetchone()
            if not row and sclass != "GT3":
                row = conn.execute(
                    "SELECT value_json FROM settings WHERE key = ?",
                    (f"config:{season_name}",),
                ).fetchone()
            if not row and season_name != "__default__":
                row = conn.execute(
                    "SELECT value_json FROM settings WHERE key = ?",
                    ("config:__default__",),
                ).fetchone()
            if not row:
                return ScoringConfig()
            return ScoringConfig.from_dict(json.loads(row["value_json"]))

    def save_config(
        self,
        config: ScoringConfig,
        season_name: str = "__default__",
        series_class: str = "GT3",
    ) -> None:
        payload = json.dumps(config.to_dict())
        key = self._config_key(season_name, series_class)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings(key, value_json) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (key, payload),
            )

    def get_preseason_config(self, season_name: str = "__default__") -> PreseasonConfig:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM settings WHERE key = ?",
                (f"preseason_config:{season_name}",),
            ).fetchone()
            if not row and season_name != "__default__":
                row = conn.execute(
                    "SELECT value_json FROM settings WHERE key = ?",
                    ("preseason_config:__default__",),
                ).fetchone()
            if not row:
                return PreseasonConfig()
            return PreseasonConfig.from_dict(json.loads(row["value_json"]))

    def save_preseason_config(
        self, config: PreseasonConfig, season_name: str = "__default__"
    ) -> None:
        payload = json.dumps(config.to_dict())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings(key, value_json) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (f"preseason_config:{season_name}", payload),
            )

    def get_presets(self) -> dict[str, dict[str, Any]]:
        presets = dict(DEFAULT_PRESETS)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM settings WHERE key = 'custom_presets'"
            ).fetchone()
            if row:
                custom = json.loads(row["value_json"])
                if isinstance(custom, dict):
                    presets.update(custom)
        return presets

    def save_custom_preset(self, name: str, config: ScoringConfig) -> dict[str, dict[str, Any]]:
        clean = name.strip()
        if not clean:
            raise ValueError("Preset name cannot be empty.")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM settings WHERE key = 'custom_presets'"
            ).fetchone()
            custom: dict[str, Any] = json.loads(row["value_json"]) if row else {}
            custom[clean] = config.to_dict()
            conn.execute(
                """
                INSERT INTO settings(key, value_json) VALUES ('custom_presets', ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (json.dumps(custom),),
            )
        return self.get_presets()

    def delete_custom_preset(self, name: str) -> dict[str, dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM settings WHERE key = 'custom_presets'"
            ).fetchone()
            if row:
                custom: dict[str, Any] = json.loads(row["value_json"])
                custom.pop(name, None)
                conn.execute(
                    "UPDATE settings SET value_json = ? WHERE key = 'custom_presets'",
                    (json.dumps(custom),),
                )
        return self.get_presets()

    @staticmethod
    def _row_to_entry(r: sqlite3.Row) -> RaceEntry:
        return RaceEntry(
            id=r["id"],
            session_id=r["session_id"],
            driver_key=r["driver_key"],
            driver_name=r["driver_name"],
            cust_id=r["cust_id"],
            car_name=r["car_name"] or "",
            car_class=r["car_class"] or "",
            car_number=r["car_number"] or "",
            start_pos=r["start_pos"],
            finish_pos=r["finish_pos"],
            qualify_time=r["qualify_time"],
            avg_lap_time=r["avg_lap_time"],
            best_lap_time=r["best_lap_time"],
            laps_completed=int(r["laps_completed"] or 0),
            incidents=int(r["incidents"] or 0),
            irating=r["irating"],
            out_status=r["out_status"] or "Running",
        )
