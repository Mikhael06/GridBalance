"""SQLite persistence layer for GridBalance (per-series isolated tables)."""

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
)
from app.series import (
    DEFAULT_SERIES_ID,
    SERIES_ORDER,
    default_goalpost_overrides,
    get_class_def,
    get_series,
    normalize_class_for_series,
    normalize_series_id,
    validate_tier_value,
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
    """Thread-safe SQLite database manager with separate tables for every racing series."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @staticmethod
    def _tables(series_id: Optional[str]) -> dict[str, str]:
        """Resolve validated SQLite table names for one series."""
        sdef = get_series(series_id)
        p = sdef.table_prefix
        return {
            "seasons": f"{p}_seasons",
            "sessions": f"{p}_sessions",
            "entries": f"{p}_entries",
            "driver_profiles": f"{p}_driver_profiles",
            "season_driver_profiles": f"{p}_season_driver_profiles",
            "settings": f"{p}_settings",
        }

    @classmethod
    def series_table_names(cls, series_id: str) -> dict[str, str]:
        return cls._tables(series_id)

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

    def _init_series_tables(self, conn: sqlite3.Connection, series_id: str) -> None:
        sdef = get_series(series_id)
        t = self._tables(series_id)
        def_cls = sdef.default_class
        p = sdef.table_prefix
        conn.executescript(
            f"""
            CREATE TABLE IF NOT EXISTS {t['seasons']} (
                name TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS {t['sessions']} (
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
                series_class TEXT NOT NULL DEFAULT '{def_cls}',
                FOREIGN KEY (season_name) REFERENCES {t['seasons']}(name) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS {t['entries']} (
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
                FOREIGN KEY (session_id) REFERENCES {t['sessions']}(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_{p}_entries_session ON {t['entries']}(session_id);
            CREATE INDEX IF NOT EXISTS idx_{p}_entries_driver ON {t['entries']}(driver_key);

            CREATE TABLE IF NOT EXISTS {t['driver_profiles']} (
                driver_key TEXT PRIMARY KEY,
                driver_name TEXT NOT NULL,
                cust_id TEXT,
                current_league_class TEXT,
                locked_class TEXT,
                steward_adjustment REAL NOT NULL DEFAULT 0.0,
                steward_notes TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS {t['season_driver_profiles']} (
                season_name TEXT NOT NULL,
                series_class TEXT NOT NULL DEFAULT '{def_cls}',
                driver_key TEXT NOT NULL,
                current_league_class TEXT,
                locked_class TEXT,
                steward_adjustment REAL NOT NULL DEFAULT 0.0,
                steward_notes TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (season_name, series_class, driver_key),
                FOREIGN KEY (season_name) REFERENCES {t['seasons']}(name) ON DELETE CASCADE,
                FOREIGN KEY (driver_key) REFERENCES {t['driver_profiles']}(driver_key) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_{p}_sdp_season_class
                ON {t['season_driver_profiles']}(season_name, series_class);

            CREATE TABLE IF NOT EXISTS {t['settings']} (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL
            );
            """
        )

    def _migrate_legacy_imsa_if_needed(self, conn: sqlite3.Connection) -> None:
        """Seamlessly migrate legacy unprefixed single-series tables into imsa_* tables."""
        already = conn.execute(
            "SELECT 1 FROM app_meta WHERE key = 'legacy_imsa_migrated_v2'"
        ).fetchone()
        if already:
            return

        existing_tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        legacy_present = bool(
            existing_tables
            & {"seasons", "sessions", "entries", "driver_profiles", "settings"}
        )
        if not legacy_present:
            conn.execute(
                "INSERT OR REPLACE INTO app_meta(key, value_json) VALUES ('legacy_imsa_migrated_v2', '1')"
            )
            return

        t = self._tables("imsa")

        # 1. Seasons
        if "seasons" in existing_tables:
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['seasons']} (name, created_at)
                SELECT name, created_at FROM seasons
                """
            )

        # Ensure at least one season exists if legacy had driver_profiles without seasons table
        if conn.execute(f"SELECT COUNT(*) FROM {t['seasons']}").fetchone()[0] == 0:
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                f"INSERT INTO {t['seasons']}(name, created_at) VALUES (?, ?)",
                ("Season 1", now),
            )

        # 2. Sessions
        if "sessions" in existing_tables:
            scols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(sessions)").fetchall()
            }
            stype_expr = "COALESCE(session_type, 'race')" if "session_type" in scols else "'race'"
            sclass_expr = "COALESCE(series_class, 'GT3')" if "series_class" in scols else "'GT3'"
            # Ensure referenced seasons exist
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['seasons']} (name, created_at)
                SELECT DISTINCT season_name, ? FROM sessions
                """,
                (datetime.now(timezone.utc).isoformat(),),
            )
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['sessions']} (
                    id, season_name, round_number, event_name, track_name,
                    event_date, subsession_id, source_format, notes,
                    included, session_type, series_class
                )
                SELECT
                    id, season_name, round_number, event_name, track_name,
                    event_date, subsession_id, source_format, notes,
                    included, {stype_expr}, {sclass_expr}
                FROM sessions
                """
            )

        # 3. Entries
        if "entries" in existing_tables:
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['entries']} (
                    id, session_id, driver_key, driver_name, cust_id, car_name,
                    car_class, car_number, start_pos, finish_pos, qualify_time,
                    avg_lap_time, best_lap_time, laps_completed, incidents,
                    irating, out_status
                )
                SELECT
                    id, session_id, driver_key, driver_name, cust_id, car_name,
                    car_class, car_number, start_pos, finish_pos, qualify_time,
                    avg_lap_time, best_lap_time, laps_completed, incidents,
                    irating, out_status
                FROM entries
                WHERE session_id IN (SELECT id FROM {t['sessions']})
                """
            )

        # 4. Driver profiles
        if "driver_profiles" in existing_tables:
            dp_cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(driver_profiles)").fetchall()
            }
            cur_cls_expr = (
                "current_league_class" if "current_league_class" in dp_cols else "NULL"
            )
            active_expr = "COALESCE(active, 1)" if "active" in dp_cols else "1"
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['driver_profiles']} (
                    driver_key, driver_name, cust_id, current_league_class,
                    locked_class, steward_adjustment, steward_notes, active
                )
                SELECT
                    driver_key, driver_name, cust_id, {cur_cls_expr},
                    locked_class, COALESCE(steward_adjustment, 0.0),
                    COALESCE(steward_notes, ''), {active_expr}
                FROM driver_profiles
                """
            )

        # 5. Season driver profiles (v1 without series_class OR v2 with series_class)
        had_sdp_rows = False
        if "season_driver_profiles" in existing_tables:
            sdp_cols = {
                r["name"]
                for r in conn.execute(
                    "PRAGMA table_info(season_driver_profiles)"
                ).fetchall()
            }
            sclass_expr = (
                "COALESCE(series_class, 'GT3')"
                if "series_class" in sdp_cols
                else "'GT3'"
            )
            cnt = conn.execute("SELECT COUNT(*) FROM season_driver_profiles").fetchone()[0]
            if cnt > 0:
                had_sdp_rows = True
                conn.execute(
                    f"""
                    INSERT OR IGNORE INTO {t['season_driver_profiles']} (
                        season_name, series_class, driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    )
                    SELECT
                        season_name, {sclass_expr}, driver_key, current_league_class,
                        locked_class, COALESCE(steward_adjustment, 0.0),
                        COALESCE(steward_notes, ''), COALESCE(active, 1)
                    FROM season_driver_profiles
                    WHERE season_name IN (SELECT name FROM {t['seasons']})
                      AND driver_key IN (SELECT driver_key FROM {t['driver_profiles']})
                    """
                )

        # If legacy had global driver_profiles but no season_driver_profiles rows, backfill per-season GT3
        if not had_sdp_rows and "driver_profiles" in existing_tables:
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['season_driver_profiles']} (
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
                FROM {t['seasons']} s
                CROSS JOIN {t['driver_profiles']} dp
                WHERE dp.current_league_class IS NOT NULL
                   OR dp.locked_class IS NOT NULL
                   OR dp.steward_adjustment != 0.0
                   OR dp.steward_notes != ''
                   OR dp.active = 0
                """
            )

        # 6. Settings
        if "settings" in existing_tables:
            conn.execute(
                f"""
                INSERT OR IGNORE INTO {t['settings']} (key, value_json)
                SELECT key, value_json FROM settings
                """
            )

        conn.execute(
            "INSERT OR REPLACE INTO app_meta(key, value_json) VALUES ('legacy_imsa_migrated_v2', '1')"
        )

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS app_meta (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL
                )
                """
            )
            for sid in SERIES_ORDER:
                self._init_series_tables(conn, sid)

            self._migrate_legacy_imsa_if_needed(conn)

            # Ensure every series has at least one default season
            now = datetime.now(timezone.utc).isoformat()
            for sid in SERIES_ORDER:
                t = self._tables(sid)
                cur = conn.execute(f"SELECT COUNT(*) FROM {t['seasons']}")
                if cur.fetchone()[0] == 0:
                    conn.execute(
                        f"INSERT INTO {t['seasons']}(name, created_at) VALUES (?, ?)",
                        ("Season 1", now),
                    )

    # ── App Meta (Active Series) ──────────────────────────────────────────────

    def get_active_series(self) -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM app_meta WHERE key = 'active_series'"
            ).fetchone()
            if not row:
                return DEFAULT_SERIES_ID
            try:
                val = json.loads(row["value_json"])
            except Exception:
                val = row["value_json"]
            return normalize_series_id(str(val))

    def set_active_series(self, series_id: str) -> str:
        sid = normalize_series_id(series_id)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO app_meta(key, value_json) VALUES ('active_series', ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (json.dumps(sid),),
            )
        return sid

    # ── Seasons ───────────────────────────────────────────────────────────────

    def list_seasons(self, series_id: str = DEFAULT_SERIES_ID) -> list[str]:
        t = self._tables(series_id)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT name FROM {t['seasons']} ORDER BY created_at ASC, name ASC"
            ).fetchall()
            return [r["name"] for r in rows]

    def create_season(
        self, name: str, series_id: str = DEFAULT_SERIES_ID
    ) -> str:
        clean = name.strip()
        if not clean:
            raise ValueError("Season name cannot be empty.")
        t = self._tables(series_id)
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                f"SELECT 1 FROM {t['seasons']} WHERE name = ?", (clean,)
            ).fetchone()
            if existing:
                return clean
            prev_row = conn.execute(
                f"SELECT name FROM {t['seasons']} ORDER BY created_at DESC, name DESC LIMIT 1"
            ).fetchone()
            conn.execute(
                f"INSERT INTO {t['seasons']}(name, created_at) VALUES (?, ?)",
                (clean, now),
            )
            # Carry forward league placements & active flags from the most recent prior season
            # within THIS series only.
            if prev_row:
                conn.execute(
                    f"""
                    INSERT OR IGNORE INTO {t['season_driver_profiles']} (
                        season_name, series_class, driver_key, current_league_class,
                        locked_class, steward_adjustment, steward_notes, active
                    )
                    SELECT
                        ?, series_class, driver_key, current_league_class,
                        NULL, 0.0, '', active
                    FROM {t['season_driver_profiles']}
                    WHERE season_name = ?
                      AND (current_league_class IS NOT NULL OR active = 0)
                    """,
                    (clean, prev_row["name"]),
                )
        return clean

    def rename_season(
        self,
        old_name: str,
        new_name: str,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> str:
        """Atomically rename a season while preserving order, sessions, and saved configs."""
        clean_old = old_name.strip()
        clean_new = new_name.strip()
        if not clean_new:
            raise ValueError("Season name cannot be empty.")
        if clean_old == clean_new:
            return clean_new

        sdef = get_series(series_id)
        t = self._tables(series_id)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT created_at FROM {t['seasons']} WHERE name = ?", (clean_old,)
            ).fetchone()
            if not row:
                raise ValueError(f"Season '{clean_old}' does not exist.")
            dup = conn.execute(
                f"SELECT 1 FROM {t['seasons']} WHERE name = ?", (clean_new,)
            ).fetchone()
            if dup:
                raise ValueError(f"A season named '{clean_new}' already exists.")

            conn.execute(
                f"INSERT INTO {t['seasons']}(name, created_at) VALUES (?, ?)",
                (clean_new, row["created_at"]),
            )
            conn.execute(
                f"UPDATE {t['sessions']} SET season_name = ? WHERE season_name = ?",
                (clean_new, clean_old),
            )
            conn.execute(
                f"UPDATE {t['season_driver_profiles']} SET season_name = ? WHERE season_name = ?",
                (clean_new, clean_old),
            )
            prefixes = ["config:", "preseason_config:"] + [
                f"config:{cls}:" for cls in sdef.class_ids() if cls != "GT3"
            ]
            for prefix in prefixes:
                cfg_row = conn.execute(
                    f"SELECT value_json FROM {t['settings']} WHERE key = ?",
                    (f"{prefix}{clean_old}",),
                ).fetchone()
                if cfg_row:
                    conn.execute(
                        f"""
                        INSERT INTO {t['settings']}(key, value_json) VALUES (?, ?)
                        ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                        """,
                        (f"{prefix}{clean_new}", cfg_row["value_json"]),
                    )
                    conn.execute(
                        f"DELETE FROM {t['settings']} WHERE key = ?",
                        (f"{prefix}{clean_old}",),
                    )
            conn.execute(
                f"DELETE FROM {t['seasons']} WHERE name = ?", (clean_old,)
            )
        return clean_new

    def delete_season(
        self, name: str, series_id: str = DEFAULT_SERIES_ID
    ) -> None:
        sdef = get_series(series_id)
        t = self._tables(series_id)
        keys = [f"config:{name}", f"preseason_config:{name}"] + [
            f"config:{cls}:{name}" for cls in sdef.class_ids() if cls != "GT3"
        ]
        placeholders = ", ".join("?" for _ in keys)
        with self._connect() as conn:
            conn.execute(f"DELETE FROM {t['seasons']} WHERE name = ?", (name,))
            conn.execute(
                f"DELETE FROM {t['settings']} WHERE key IN ({placeholders})",
                keys,
            )
            cur = conn.execute(f"SELECT COUNT(*) FROM {t['seasons']}")
            if cur.fetchone()[0] == 0:
                now = datetime.now(timezone.utc).isoformat()
                conn.execute(
                    f"INSERT INTO {t['seasons']}(name, created_at) VALUES (?, ?)",
                    ("Season 1", now),
                )

    # ── Sessions & Entries ────────────────────────────────────────────────────

    def add_session(
        self, session: RaceSession, series_id: str = DEFAULT_SERIES_ID
    ) -> int:
        self.create_season(session.season_name, series_id=series_id)
        stype = (
            session.session_type
            if session.session_type in ("race", "preseason")
            else "race"
        )
        sclass = normalize_class_for_series(series_id, session.series_class)
        t = self._tables(series_id)
        with self._connect() as conn:
            cur = conn.execute(
                f"""
                INSERT INTO {t['sessions']} (
                    season_name, round_number, event_name, track_name,
                    event_date, subsession_id, source_format, notes,
                    included, session_type, series_class
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.season_name,
                    int(session.round_number),
                    session.event_name.strip()
                    or (
                        f"Test {session.round_number}"
                        if stype == "preseason"
                        else f"Round {session.round_number}"
                    ),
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
                self._insert_entry(conn, t, session_id, entry)
                self._upsert_driver_profile_basic(conn, t, entry)
            return session_id

    def _insert_entry(
        self,
        conn: sqlite3.Connection,
        t: dict[str, str],
        session_id: int,
        entry: RaceEntry,
    ) -> None:
        conn.execute(
            f"""
            INSERT INTO {t['entries']} (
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
        self,
        conn: sqlite3.Connection,
        t: dict[str, str],
        entry: RaceEntry,
    ) -> None:
        conn.execute(
            f"""
            INSERT INTO {t['driver_profiles']} (driver_key, driver_name, cust_id)
            VALUES (?, ?, ?)
            ON CONFLICT(driver_key) DO UPDATE SET
                driver_name = excluded.driver_name,
                cust_id = COALESCE(excluded.cust_id, {t['driver_profiles']}.cust_id)
            """,
            (entry.driver_key, entry.driver_name, entry.cust_id),
        )

    def merge_qualifying_into_session(
        self,
        session_id: int,
        quali_entries: list[RaceEntry],
        series_id: str = DEFAULT_SERIES_ID,
    ) -> int:
        """Merge qualifying times from a separate Quali export into an existing race session."""
        t = self._tables(series_id)
        updated = 0
        by_key = {e.driver_key: e for e in quali_entries if e.qualify_time is not None}
        by_name = {
            e.driver_name.strip().lower(): e
            for e in quali_entries
            if e.qualify_time is not None
        }
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT id, driver_key, driver_name FROM {t['entries']} WHERE session_id = ?",
                (session_id,),
            ).fetchall()
            for row in rows:
                match = by_key.get(row["driver_key"]) or by_name.get(
                    row["driver_name"].strip().lower()
                )
                if match and match.qualify_time is not None:
                    conn.execute(
                        f"UPDATE {t['entries']} SET qualify_time = ? WHERE id = ?",
                        (match.qualify_time, row["id"]),
                    )
                    updated += 1
        return updated

    def list_sessions(
        self,
        season_name: Optional[str] = None,
        include_entries: bool = True,
        session_type: Optional[str] = "race",
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> list[RaceSession]:
        t = self._tables(series_id)
        sdef = get_series(series_id)
        eff_class = series_class if series_class is not None else sdef.default_class
        with self._connect() as conn:
            clauses: list[str] = []
            params: list[Any] = []
            if season_name:
                clauses.append("season_name = ?")
                params.append(season_name)
            if session_type in ("race", "preseason"):
                clauses.append("session_type = ?")
                params.append(session_type)
            if eff_class and eff_class != "__all__":
                clauses.append("series_class = ?")
                params.append(normalize_class_for_series(series_id, eff_class))
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(
                f"""
                SELECT * FROM {t['sessions']}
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
                        f"""
                        SELECT * FROM {t['entries']}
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
                        series_class=normalize_class_for_series(
                            series_id, r["series_class"]
                        ),
                        entries=entries,
                    )
                )
            return sessions

    def get_session(
        self, session_id: int, series_id: str = DEFAULT_SERIES_ID
    ) -> Optional[RaceSession]:
        t = self._tables(series_id)
        with self._connect() as conn:
            r = conn.execute(
                f"SELECT * FROM {t['sessions']} WHERE id = ?", (session_id,)
            ).fetchone()
            if not r:
                return None
            erows = conn.execute(
                f"""
                SELECT * FROM {t['entries']}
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
                series_class=normalize_class_for_series(
                    series_id, r["series_class"]
                ),
                entries=[self._row_to_entry(er) for er in erows],
            )

    def get_class_session_counts(
        self,
        season_name: str,
        session_type: str = "race",
        series_id: str = DEFAULT_SERIES_ID,
    ) -> dict[str, int]:
        sdef = get_series(series_id)
        t = self._tables(series_id)
        counts = {cls: 0 for cls in sdef.class_ids()}
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT series_class, COUNT(*) AS cnt
                FROM {t['sessions']}
                WHERE season_name = ? AND session_type = ?
                GROUP BY series_class
                """,
                (season_name, session_type),
            ).fetchall()
            for r in rows:
                cls = normalize_class_for_series(series_id, r["series_class"])
                if cls in counts:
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
        series_id: str = DEFAULT_SERIES_ID,
    ) -> None:
        t = self._tables(series_id)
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
                f"UPDATE {t['sessions']} SET {', '.join(fields)} WHERE id = ?",
                values,
            )

    def delete_session(
        self, session_id: int, series_id: str = DEFAULT_SERIES_ID
    ) -> None:
        t = self._tables(series_id)
        with self._connect() as conn:
            conn.execute(
                f"DELETE FROM {t['sessions']} WHERE id = ?", (session_id,)
            )

    def update_entry(
        self,
        entry_id: int,
        updates: dict[str, Any],
        series_id: str = DEFAULT_SERIES_ID,
    ) -> None:
        t = self._tables(series_id)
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
                f"UPDATE {t['entries']} SET {', '.join(fields)} WHERE id = ?",
                values,
            )

    def delete_entry(
        self, entry_id: int, series_id: str = DEFAULT_SERIES_ID
    ) -> None:
        t = self._tables(series_id)
        with self._connect() as conn:
            conn.execute(f"DELETE FROM {t['entries']} WHERE id = ?", (entry_id,))

    def next_round_number(
        self,
        season_name: str,
        session_type: str = "race",
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> int:
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        with self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT COALESCE(MAX(round_number), 0) AS m
                FROM {t['sessions']}
                WHERE season_name = ? AND session_type = ? AND series_class = ?
                """,
                (season_name, session_type, sclass),
            ).fetchone()
            return int(row["m"]) + 1

    # ── Driver Profiles & Steward Overrides ───────────────────────────────────

    def _ensure_season_row(
        self, conn: sqlite3.Connection, t: dict[str, str], season_name: str
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            f"INSERT OR IGNORE INTO {t['seasons']}(name, created_at) VALUES (?, ?)",
            (season_name, now),
        )

    def _ensure_driver_row(
        self,
        conn: sqlite3.Connection,
        t: dict[str, str],
        driver_key: str,
        driver_name: Optional[str] = None,
        cust_id: Optional[str] = None,
    ) -> None:
        existing = conn.execute(
            f"SELECT driver_name, cust_id FROM {t['driver_profiles']} WHERE driver_key = ?",
            (driver_key,),
        ).fetchone()
        if existing:
            if driver_name or cust_id:
                conn.execute(
                    f"""
                    UPDATE {t['driver_profiles']}
                    SET driver_name = COALESCE(?, driver_name),
                        cust_id = COALESCE(?, cust_id)
                    WHERE driver_key = ?
                    """,
                    (driver_name or None, cust_id or None, driver_key),
                )
        else:
            conn.execute(
                f"""
                INSERT INTO {t['driver_profiles']} (driver_key, driver_name, cust_id)
                VALUES (?, ?, ?)
                """,
                (driver_key, driver_name or driver_key, cust_id),
            )

    def _fetch_profile_row(
        self,
        conn: sqlite3.Connection,
        t: dict[str, str],
        driver_key: str,
        season_name: Optional[str] = None,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> sqlite3.Row:
        if season_name is not None:
            sclass = normalize_class_for_series(series_id, series_class)
            return conn.execute(
                f"""
                SELECT
                    dp.driver_key,
                    dp.driver_name,
                    dp.cust_id,
                    sdp.current_league_class AS current_league_class,
                    sdp.locked_class AS locked_class,
                    COALESCE(sdp.steward_adjustment, 0.0) AS steward_adjustment,
                    COALESCE(sdp.steward_notes, '') AS steward_notes,
                    COALESCE(sdp.active, 1) AS active
                FROM {t['driver_profiles']} dp
                LEFT JOIN {t['season_driver_profiles']} sdp
                  ON sdp.driver_key = dp.driver_key
                 AND sdp.season_name = ?
                 AND sdp.series_class = ?
                WHERE dp.driver_key = ?
                """,
                (season_name, sclass, driver_key),
            ).fetchone()
        return conn.execute(
            f"SELECT * FROM {t['driver_profiles']} WHERE driver_key = ?",
            (driver_key,),
        ).fetchone()

    def get_driver_profiles(
        self,
        season_name: Optional[str] = None,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> dict[str, DriverProfile]:
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        with self._connect() as conn:
            if season_name is not None:
                rows = conn.execute(
                    f"""
                    SELECT
                        dp.driver_key,
                        dp.driver_name,
                        dp.cust_id,
                        sdp.current_league_class AS current_league_class,
                        sdp.locked_class AS locked_class,
                        COALESCE(sdp.steward_adjustment, 0.0) AS steward_adjustment,
                        COALESCE(sdp.steward_notes, '') AS steward_notes,
                        COALESCE(sdp.active, 1) AS active
                    FROM {t['driver_profiles']} dp
                    LEFT JOIN {t['season_driver_profiles']} sdp
                      ON sdp.driver_key = dp.driver_key
                     AND sdp.season_name = ?
                     AND sdp.series_class = ?
                    ORDER BY dp.driver_name COLLATE NOCASE ASC
                    """,
                    (season_name, sclass),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT * FROM {t['driver_profiles']} ORDER BY driver_name COLLATE NOCASE ASC"
                ).fetchall()
            return {r["driver_key"]: self._row_to_profile(r) for r in rows}

    def set_driver_active(
        self,
        driver_key: str,
        active: bool,
        driver_name: Optional[str] = None,
        season_name: Optional[str] = None,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> DriverProfile:
        val = 1 if active else 0
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, t, season_name)
                self._ensure_driver_row(conn, t, driver_key, driver_name)
                conn.execute(
                    f"""
                    INSERT INTO {t['season_driver_profiles']} (season_name, series_class, driver_key, active)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        active = excluded.active
                    """,
                    (season_name, sclass, driver_key, val),
                )
            else:
                existing = conn.execute(
                    f"SELECT * FROM {t['driver_profiles']} WHERE driver_key = ?",
                    (driver_key,),
                ).fetchone()
                if existing:
                    conn.execute(
                        f"UPDATE {t['driver_profiles']} SET active = ? WHERE driver_key = ?",
                        (val, driver_key),
                    )
                else:
                    conn.execute(
                        f"""
                        INSERT INTO {t['driver_profiles']} (driver_key, driver_name, active)
                        VALUES (?, ?, ?)
                        """,
                        (driver_key, driver_name or driver_key, val),
                    )
            row = self._fetch_profile_row(
                conn, t, driver_key, season_name, sclass, series_id=series_id
            )
            return self._row_to_profile(row)

    def set_driver_league_class(
        self,
        driver_key: str,
        current_league_class: Optional[str],
        driver_name: Optional[str] = None,
        season_name: Optional[str] = None,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> DriverProfile:
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        clean_cls = validate_tier_value(current_league_class, series_id, sclass)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, t, season_name)
                self._ensure_driver_row(conn, t, driver_key, driver_name)
                conn.execute(
                    f"""
                    INSERT INTO {t['season_driver_profiles']} (season_name, series_class, driver_key, current_league_class)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        current_league_class = excluded.current_league_class
                    """,
                    (season_name, sclass, driver_key, clean_cls),
                )
            else:
                existing = conn.execute(
                    f"SELECT * FROM {t['driver_profiles']} WHERE driver_key = ?",
                    (driver_key,),
                ).fetchone()
                if existing:
                    conn.execute(
                        f"UPDATE {t['driver_profiles']} SET current_league_class = ? WHERE driver_key = ?",
                        (clean_cls, driver_key),
                    )
                else:
                    conn.execute(
                        f"""
                        INSERT INTO {t['driver_profiles']} (driver_key, driver_name, current_league_class)
                        VALUES (?, ?, ?)
                        """,
                        (driver_key, driver_name or driver_key, clean_cls),
                    )
            row = self._fetch_profile_row(
                conn, t, driver_key, season_name, sclass, series_id=series_id
            )
            return self._row_to_profile(row)

    def bulk_set_driver_league_classes(
        self,
        updates: dict[str, Optional[str]],
        season_name: Optional[str] = None,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> int:
        count = 0
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, t, season_name)
            for dkey, cls_val in updates.items():
                clean_cls = validate_tier_value(cls_val, series_id, sclass)
                if season_name is not None:
                    exists = conn.execute(
                        f"SELECT 1 FROM {t['driver_profiles']} WHERE driver_key = ?",
                        (dkey,),
                    ).fetchone()
                    if not exists:
                        continue
                    conn.execute(
                        f"""
                        INSERT INTO {t['season_driver_profiles']} (season_name, series_class, driver_key, current_league_class)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                            current_league_class = excluded.current_league_class
                        """,
                        (season_name, sclass, dkey, clean_cls),
                    )
                    count += 1
                else:
                    cur = conn.execute(
                        f"UPDATE {t['driver_profiles']} SET current_league_class = ? WHERE driver_key = ?",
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
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> DriverProfile:
        clean_name = driver_name.strip()
        if not clean_name:
            raise ValueError("Driver name cannot be empty.")
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        clean_cls = validate_tier_value(current_league_class, series_id, sclass)
        clean_cid = str(cust_id).strip() if cust_id and str(cust_id).strip() else None
        clean_notes = steward_notes.strip()
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, t, season_name)
                conn.execute(
                    f"""
                    INSERT INTO {t['driver_profiles']} (driver_key, driver_name, cust_id)
                    VALUES (?, ?, ?)
                    ON CONFLICT(driver_key) DO UPDATE SET
                        driver_name = excluded.driver_name,
                        cust_id = COALESCE(excluded.cust_id, {t['driver_profiles']}.cust_id)
                    """,
                    (driver_key, clean_name, clean_cid),
                )
                conn.execute(
                    f"""
                    INSERT INTO {t['season_driver_profiles']} (
                        season_name, series_class, driver_key, current_league_class, steward_notes
                    ) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(season_name, series_class, driver_key) DO UPDATE SET
                        current_league_class = excluded.current_league_class,
                        steward_notes = CASE
                            WHEN excluded.steward_notes != '' THEN excluded.steward_notes
                            ELSE {t['season_driver_profiles']}.steward_notes
                        END
                    """,
                    (season_name, sclass, driver_key, clean_cls, clean_notes),
                )
            else:
                conn.execute(
                    f"""
                    INSERT INTO {t['driver_profiles']} (
                        driver_key, driver_name, cust_id,
                        current_league_class, steward_notes
                    ) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(driver_key) DO UPDATE SET
                        driver_name = excluded.driver_name,
                        cust_id = COALESCE(excluded.cust_id, {t['driver_profiles']}.cust_id),
                        current_league_class = excluded.current_league_class,
                        steward_notes = CASE
                            WHEN excluded.steward_notes != '' THEN excluded.steward_notes
                            ELSE {t['driver_profiles']}.steward_notes
                        END
                    """,
                    (driver_key, clean_name, clean_cid, clean_cls, clean_notes),
                )
            row = self._fetch_profile_row(
                conn, t, driver_key, season_name, sclass, series_id=series_id
            )
            return self._row_to_profile(row)

    def delete_driver_profile(
        self, driver_key: str, series_id: str = DEFAULT_SERIES_ID
    ) -> None:
        t = self._tables(series_id)
        with self._connect() as conn:
            conn.execute(
                f"DELETE FROM {t['driver_profiles']} WHERE driver_key = ?",
                (driver_key,),
            )

    def get_driver_class_membership(
        self, series_id: str = DEFAULT_SERIES_ID
    ) -> dict[str, set[str]]:
        t = self._tables(series_id)
        membership: dict[str, set[str]] = {}
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT DISTINCT e.driver_key, s.series_class
                FROM {t['entries']} e
                JOIN {t['sessions']} s ON s.id = e.session_id
                """
            ).fetchall()
            for r in rows:
                membership.setdefault(r["driver_key"], set()).add(
                    normalize_class_for_series(series_id, r["series_class"])
                )
        return membership

    def get_driver_latest_telemetry(
        self,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> dict[str, dict[str, Any]]:
        t = self._tables(series_id)
        with self._connect() as conn:
            if series_class and series_class != "__all__":
                sclass = normalize_class_for_series(series_id, series_class)
                rows = conn.execute(
                    f"""
                    SELECT
                        e.driver_key,
                        COUNT(DISTINCT e.session_id) AS total_races,
                        (
                            SELECT e2.car_name FROM {t['entries']} e2
                            JOIN {t['sessions']} s2 ON s2.id = e2.session_id
                            WHERE e2.driver_key = e.driver_key AND e2.car_name != '' AND s2.series_class = ?
                            ORDER BY e2.id DESC LIMIT 1
                        ) AS latest_car,
                        (
                            SELECT e3.irating FROM {t['entries']} e3
                            JOIN {t['sessions']} s3 ON s3.id = e3.session_id
                            WHERE e3.driver_key = e.driver_key AND e3.irating IS NOT NULL AND s3.series_class = ?
                            ORDER BY e3.id DESC LIMIT 1
                        ) AS latest_irating
                    FROM {t['entries']} e
                    JOIN {t['sessions']} s ON s.id = e.session_id
                    WHERE s.series_class = ?
                    GROUP BY e.driver_key
                    """,
                    (sclass, sclass, sclass),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""
                    SELECT
                        e.driver_key,
                        COUNT(DISTINCT e.session_id) AS total_races,
                        (
                            SELECT e2.car_name FROM {t['entries']} e2
                            WHERE e2.driver_key = e.driver_key AND e2.car_name != ''
                            ORDER BY e2.id DESC LIMIT 1
                        ) AS latest_car,
                        (
                            SELECT e3.irating FROM {t['entries']} e3
                            WHERE e3.driver_key = e.driver_key AND e3.irating IS NOT NULL
                            ORDER BY e3.id DESC LIMIT 1
                        ) AS latest_irating
                    FROM {t['entries']} e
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
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> DriverProfile:
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        clean_lock = validate_tier_value(locked_class, series_id, sclass)
        with self._connect() as conn:
            if season_name is not None:
                self._ensure_season_row(conn, t, season_name)
                self._ensure_driver_row(conn, t, driver_key, driver_name)
                existing_s = conn.execute(
                    f"SELECT * FROM {t['season_driver_profiles']} WHERE season_name = ? AND series_class = ? AND driver_key = ?",
                    (season_name, sclass, driver_key),
                ).fetchone()
                if current_league_class is ...:
                    clean_current = (
                        existing_s["current_league_class"] if existing_s else None
                    )
                else:
                    clean_current = validate_tier_value(
                        current_league_class, series_id, sclass
                    )
                if active is ...:
                    clean_active = int(existing_s["active"]) if existing_s else 1
                else:
                    clean_active = 1 if active else 0
                conn.execute(
                    f"""
                    INSERT INTO {t['season_driver_profiles']} (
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
                row = self._fetch_profile_row(
                    conn, t, driver_key, season_name, sclass, series_id=series_id
                )
                return self._row_to_profile(row)

            existing = conn.execute(
                f"SELECT * FROM {t['driver_profiles']} WHERE driver_key = ?",
                (driver_key,),
            ).fetchone()
            if current_league_class is ...:
                clean_current = (
                    existing["current_league_class"] if existing else None
                )
            else:
                clean_current = validate_tier_value(
                    current_league_class, series_id, sclass
                )
            if active is ...:
                clean_active = int(existing["active"]) if existing else 1
            else:
                clean_active = 1 if active else 0

            if existing:
                name = driver_name or existing["driver_name"]
                conn.execute(
                    f"""
                    UPDATE {t['driver_profiles']}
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
                    f"""
                    INSERT INTO {t['driver_profiles']} (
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
                f"SELECT * FROM {t['driver_profiles']} WHERE driver_key = ?",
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

    def _config_key(
        self,
        season_name: str,
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> str:
        sclass = normalize_class_for_series(series_id, series_class)
        if sclass == "GT3":
            return f"config:{season_name}"
        return f"config:{sclass}:{season_name}"

    def _default_scoring_config(
        self, series_id: str, series_class: Optional[str]
    ) -> ScoringConfig:
        cdef = get_class_def(series_id, series_class)
        overrides = default_goalpost_overrides(cdef.tiers)
        return ScoringConfig.from_dict(overrides)

    def _default_preseason_config(self, series_id: str) -> PreseasonConfig:
        ps_cls = get_series(series_id).preseason_class()
        overrides = default_goalpost_overrides(ps_cls.tiers)
        return PreseasonConfig.from_dict(overrides)

    def get_config(
        self,
        season_name: str = "__default__",
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> ScoringConfig:
        t = self._tables(series_id)
        sclass = normalize_class_for_series(series_id, series_class)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT value_json FROM {t['settings']} WHERE key = ?",
                (self._config_key(season_name, sclass, series_id),),
            ).fetchone()
            if not row and sclass != "GT3":
                row = conn.execute(
                    f"SELECT value_json FROM {t['settings']} WHERE key = ?",
                    (f"config:{season_name}",),
                ).fetchone()
            if not row and season_name != "__default__":
                row = conn.execute(
                    f"SELECT value_json FROM {t['settings']} WHERE key = ?",
                    ("config:__default__",),
                ).fetchone()
            if not row:
                return self._default_scoring_config(series_id, sclass)
            return ScoringConfig.from_dict(json.loads(row["value_json"]))

    def save_config(
        self,
        config: ScoringConfig,
        season_name: str = "__default__",
        series_class: Optional[str] = None,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> None:
        t = self._tables(series_id)
        payload = json.dumps(config.to_dict())
        key = self._config_key(season_name, series_class, series_id)
        with self._connect() as conn:
            conn.execute(
                f"""
                INSERT INTO {t['settings']}(key, value_json) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (key, payload),
            )

    def get_preseason_config(
        self,
        season_name: str = "__default__",
        series_id: str = DEFAULT_SERIES_ID,
    ) -> PreseasonConfig:
        t = self._tables(series_id)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT value_json FROM {t['settings']} WHERE key = ?",
                (f"preseason_config:{season_name}",),
            ).fetchone()
            if not row and season_name != "__default__":
                row = conn.execute(
                    f"SELECT value_json FROM {t['settings']} WHERE key = ?",
                    ("preseason_config:__default__",),
                ).fetchone()
            if not row:
                return self._default_preseason_config(series_id)
            return PreseasonConfig.from_dict(json.loads(row["value_json"]))

    def save_preseason_config(
        self,
        config: PreseasonConfig,
        season_name: str = "__default__",
        series_id: str = DEFAULT_SERIES_ID,
    ) -> None:
        t = self._tables(series_id)
        payload = json.dumps(config.to_dict())
        with self._connect() as conn:
            conn.execute(
                f"""
                INSERT INTO {t['settings']}(key, value_json) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (f"preseason_config:{season_name}", payload),
            )

    def get_presets(
        self, series_id: str = DEFAULT_SERIES_ID
    ) -> dict[str, dict[str, Any]]:
        t = self._tables(series_id)
        presets = dict(DEFAULT_PRESETS)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT value_json FROM {t['settings']} WHERE key = 'custom_presets'"
            ).fetchone()
            if row:
                custom = json.loads(row["value_json"])
                if isinstance(custom, dict):
                    presets.update(custom)
        return presets

    def save_custom_preset(
        self,
        name: str,
        config: ScoringConfig,
        series_id: str = DEFAULT_SERIES_ID,
    ) -> dict[str, dict[str, Any]]:
        clean = name.strip()
        if not clean:
            raise ValueError("Preset name cannot be empty.")
        t = self._tables(series_id)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT value_json FROM {t['settings']} WHERE key = 'custom_presets'"
            ).fetchone()
            custom: dict[str, Any] = json.loads(row["value_json"]) if row else {}
            custom[clean] = config.to_dict()
            conn.execute(
                f"""
                INSERT INTO {t['settings']}(key, value_json) VALUES ('custom_presets', ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (json.dumps(custom),),
            )
        return self.get_presets(series_id=series_id)

    def delete_custom_preset(
        self, name: str, series_id: str = DEFAULT_SERIES_ID
    ) -> dict[str, dict[str, Any]]:
        t = self._tables(series_id)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT value_json FROM {t['settings']} WHERE key = 'custom_presets'"
            ).fetchone()
            if row:
                custom: dict[str, Any] = json.loads(row["value_json"])
                custom.pop(name, None)
                conn.execute(
                    f"UPDATE {t['settings']} SET value_json = ? WHERE key = 'custom_presets'",
                    (json.dumps(custom),),
                )
        return self.get_presets(series_id=series_id)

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
