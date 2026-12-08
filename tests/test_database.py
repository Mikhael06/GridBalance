"""Unit tests for SQLite persistence, API workflows, and exporters."""

import sqlite3
from pathlib import Path

from app.api import DesktopAPI
from app.database import Database
from app.exporters import (
    export_discord_roster,
    export_standings_csv,
    export_standings_json,
)
from app.models import RaceEntry, RaceSession, ScoringConfig


def test_database_and_api_end_to_end(tmp_path: Path):
    db = Database(tmp_path / "test.db")
    api = DesktopAPI(db)

    # Load 3-round sample season
    state = api.load_sample_season("EOR Test")
    assert state["active_season"] == "EOR Test"
    assert len(state["sessions"]) == 3
    assert state["evaluation"]["summary"]["total_drivers"] == 20

    # Save custom config & preset
    cfg = ScoringConfig(
        weight_qualifying=35,
        weight_finishing=35,
        weight_racecraft=20,
        weight_irating=10,
    )
    state = api.save_config("EOR Test", cfg.to_dict())
    assert state["evaluation"]["effective_weights"]["qualifying_pct"] == 35.0
    assert state["evaluation"]["effective_weights"]["irating_pct"] == 10.0

    state = api.save_preset("EOR Test", "My League", cfg.to_dict())
    assert "My League" in state["presets"]

    # Merge qualifying into an existing session
    sess_id = state["sessions"][0]["id"]
    updated = db.merge_qualifying_into_session(
        sess_id,
        [
            RaceEntry(
                driver_key="id:401015",
                driver_name="Derek Zimmerman",
                cust_id="401015",
                qualify_time=105.5,
            )
        ],
    )
    assert updated == 1
    refreshed = db.get_session(sess_id)
    derek = next(e for e in refreshed.entries if e.driver_key == "id:401015")
    assert derek.qualify_time == 105.5

    # Exporters produce valid non-empty content
    csv_out = export_standings_csv(state["evaluation"])
    assert "Current League Class" in csv_out
    assert "Projected Class" in csv_out
    assert "Marcus Vance" in csv_out

    json_out = export_standings_json(state["evaluation"])
    assert '"goalpost"' in json_out

    discord_out = export_discord_roster("EOR Test", state["evaluation"])
    assert "GTD PRO" in discord_out
    assert "GTD (" in discord_out


def test_league_roster_auto_populate_manual_placement_and_sync(tmp_path: Path):
    db = Database(tmp_path / "roster.db")
    api = DesktopAPI(db)

    # Importing automatically populates the League Roster
    state = api.load_sample_season("EOR Roster")
    roster = state["roster"]
    assert len(roster) == 20
    assert all(r["current_league_class"] is None for r in roster)
    assert all(r["placement_status"] == "unassigned" for r in roster)

    # Manually place Marcus Vance (Pro pace) in GTD -> should flag suggested promotion
    state = api.set_driver_league_class("EOR Roster", "id:401001", "GTD")
    marcus = next(r for r in state["roster"] if r["driver_key"] == "id:401001")
    assert marcus["current_league_class"] == "GTD"
    assert marcus["goalpost_class"] == "GTD Pro"
    assert marcus["placement_status"] == "promote"

    # Manually place Brett Harrison (GTD pace) in GTD Pro -> should flag suggested relegation
    state = api.set_driver_league_class("EOR Roster", "id:401020", "GTD Pro")
    brett = next(r for r in state["roster"] if r["driver_key"] == "id:401020")
    assert brett["current_league_class"] == "GTD Pro"
    assert brett["goalpost_class"] == "GTD"
    assert brett["placement_status"] == "relegate"

    # Sync only unassigned drivers -> Marcus & Brett keep their manual placements, others match goalpost
    state = api.sync_roster_from_goalpost("EOR Roster", only_unassigned=True)
    by_key = {r["driver_key"]: r for r in state["roster"]}
    assert by_key["id:401001"]["current_league_class"] == "GTD"
    assert by_key["id:401020"]["current_league_class"] == "GTD Pro"
    assert by_key["id:401002"]["current_league_class"] == "GTD Pro"
    assert by_key["id:401002"]["placement_status"] == "match"

    # Add a driver manually before they race, then remove them
    state = api.add_roster_driver("EOR Roster", "Alex Rivera", "555123", "GTD", "Reserve")
    alex = next(r for r in state["roster"] if r["driver_key"] == "id:555123")
    assert alex["current_league_class"] == "GTD"
    assert alex["placement_status"] == "no_races"

    state = api.delete_roster_driver("EOR Roster", "id:555123")
    assert all(r["driver_key"] != "id:555123" for r in state["roster"])


def test_legacy_db_schema_migration(tmp_path: Path):
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE driver_profiles (
            driver_key TEXT PRIMARY KEY,
            driver_name TEXT NOT NULL,
            cust_id TEXT,
            locked_class TEXT,
            steward_adjustment REAL NOT NULL DEFAULT 0.0,
            steward_notes TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.execute(
        "INSERT INTO driver_profiles (driver_key, driver_name, cust_id) VALUES ('id:1', 'Legacy Driver', '1')"
    )
    conn.commit()
    conn.close()

    # Opening with Database must automatically migrate and preserve existing rows
    db = Database(db_file)
    profiles = db.get_driver_profiles()
    assert "id:1" in profiles
    assert profiles["id:1"].current_league_class is None
    assert profiles["id:1"].active is True

    db.set_driver_league_class("id:1", "GTD Pro")
    db.set_driver_active("id:1", False)
    prof = db.get_driver_profiles()["id:1"]
    assert prof.current_league_class == "GTD Pro"
    assert prof.active is False


def test_inactive_driver_excluded_from_distribution_and_reversible(tmp_path: Path):
    db = Database(tmp_path / "inactive.db")
    api = DesktopAPI(db)
    state = api.load_sample_season("EOR Active Test")
    assert state["evaluation"]["summary"]["total_drivers"] == 20
    assert state["evaluation"]["drivers"][0]["driver_key"] == "id:401001"  # Marcus Vance

    # Mark Marcus Vance inactive -> excluded from standings, goalpost, and pace reference
    state = api.set_driver_active("EOR Active Test", "id:401001", False)
    ev = state["evaluation"]
    assert ev["summary"]["total_drivers"] == 19
    assert ev["summary"]["inactive_count"] == 1
    assert all(d["driver_key"] != "id:401001" for d in ev["drivers"])
    assert ev["drivers"][0]["driver_key"] == "id:401002"  # Elena Rostova is now #1

    # Roster still shows Marcus Vance marked inactive
    marcus_roster = next(r for r in state["roster"] if r["driver_key"] == "id:401001")
    assert marcus_roster["active"] is False
    assert marcus_roster["placement_status"] == "inactive"
    assert marcus_roster["final_score"] is None

    # Re-activating Marcus restores all 3 rounds immediately
    state = api.set_driver_active("EOR Active Test", "id:401001", True)
    assert state["evaluation"]["summary"]["total_drivers"] == 20
    assert state["evaluation"]["drivers"][0]["driver_key"] == "id:401001"
    assert state["evaluation"]["drivers"][0]["races_count"] == 3


def test_season_over_season_movement_via_api(tmp_path: Path):
    from app.parser import detect_and_parse_file

    sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
    db = Database(tmp_path / "seasons.db")
    api = DesktopAPI(db)

    # Season 1 has Watkins Glen & Spa
    p1 = detect_and_parse_file(sample_dir / "round1_watkins_glen.csv", "GT3 Class")
    p2 = detect_and_parse_file(sample_dir / "round2_spa.json", "GT3 Class")
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 1",
            round_number=1,
            event_name="Watkins Glen",
            track_name=p1.track_name,
            event_date="2026-10-05",
            entries=p1.entries,
        )
    )
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 1",
            round_number=2,
            event_name="Spa",
            track_name=p2.track_name,
            event_date="2026-10-19",
            entries=p2.entries,
        )
    )

    # Season 1 has no prior season -> zero promoted/relegated badges
    s1_state = api.get_state("Season 1")
    assert s1_state["evaluation"]["summary"]["prev_season_name"] is None
    assert s1_state["evaluation"]["summary"]["promoted_count"] == 0
    assert s1_state["evaluation"]["summary"]["relegated_count"] == 0

    # Create Season 2 and import Road Atlanta -> compares automatically against Season 1
    api.create_season("Season 2")
    p3 = detect_and_parse_file(sample_dir / "round3_road_atlanta.csv", "GT3 Class")
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 2",
            round_number=1,
            event_name="Road Atlanta",
            track_name=p3.track_name,
            event_date="2026-11-02",
            entries=p3.entries,
        )
    )

    s2_state = api.get_state("Season 2")
    ev2 = s2_state["evaluation"]
    assert ev2["summary"]["prev_season_name"] == "Season 1"
    owen = next(d for d in ev2["drivers"] if d["driver_key"] == "id:401011")
    sophia = next(d for d in ev2["drivers"] if d["driver_key"] == "id:401006")
    assert owen["movement"] == "promoted"
    assert sophia["movement"] == "relegated"


def test_preseason_testing_isolation_weights_and_roster_seeding(tmp_path: Path):
    db = Database(tmp_path / "preseason.db")
    api = DesktopAPI(db)

    # Load sample Pre-Season Test into Season 1
    state = api.load_sample_preseason("Season 1")
    assert len(state["preseason_sessions"]) == 1
    assert len(state["sessions"]) == 0  # Does NOT pollute regular race rounds!
    assert state["evaluation"]["summary"]["total_drivers"] == 0

    ps_ev = state["preseason_evaluation"]
    assert ps_ev["summary"]["total_drivers"] == 20
    assert ps_ev["summary"]["pro_count"] == 8
    assert ps_ev["summary"]["gtd_count"] == 12

    # Adjusting Pre-Season weights (Pace vs iRating) recalculates cleanly
    ps_cfg = ps_ev["config"]
    ps_cfg["weight_pace"] = 20.0
    ps_cfg["weight_irating"] = 80.0
    state = api.save_preseason_config("Season 1", ps_cfg)
    assert state["preseason_evaluation"]["effective_weights"]["irating_pct"] == 80.0

    # Inactive driver is excluded from Pre-Season distribution too
    state = api.set_driver_active("Season 1", "id:401001", False)
    assert state["preseason_evaluation"]["summary"]["total_drivers"] == 19
    assert all(
        d["driver_key"] != "id:401001"
        for d in state["preseason_evaluation"]["drivers"]
    )

    # Seed League Roster from Pre-Season Testing ballpark results
    state = api.sync_roster_from_preseason("Season 1", only_unassigned=True)
    elena = next(r for r in state["roster"] if r["driver_key"] == "id:401002")
    assert elena["current_league_class"] == "GTD Pro"

    # Pre-Season exporters work
    exp_csv = api.export_standings("Season 1", fmt="csv", mode="preseason")
    assert exp_csv["ok"] is True
    assert "Projected Class" in exp_csv["content"]

    exp_disc = api.export_standings("Season 1", fmt="discord", mode="preseason")
    assert exp_disc["ok"] is True
    assert "PROJECTED GTD PRO" in exp_disc["text"]


def test_rename_and_delete_season_preserves_sessions_configs_and_order(tmp_path: Path):
    import pytest

    db = Database(tmp_path / "season_edit.db")
    api = DesktopAPI(db)

    api.load_sample_season("Winter 2026")
    api.load_sample_preseason("Winter 2026")
    api.save_config(
        "Winter 2026",
        ScoringConfig(weight_qualifying=50, weight_finishing=30, weight_racecraft=10, weight_irating=10).to_dict(),
    )
    api.create_season("Spring 2027")

    # Duplicate rename should raise
    with pytest.raises(ValueError):
        api.rename_season("Winter 2026", "Spring 2027")

    # Rename Winter 2026 -> EOR Winter 2026
    state = api.rename_season("Winter 2026", "EOR Winter 2026")
    assert state["active_season"] == "EOR Winter 2026"
    # Preserved chronological order before Spring 2027
    assert state["seasons"].index("EOR Winter 2026") < state["seasons"].index("Spring 2027")
    assert len(state["sessions"]) == 3
    assert len(state["preseason_sessions"]) == 1
    assert state["evaluation"]["effective_weights"]["qualifying_pct"] == 50.0

    # Delete EOR Winter 2026 -> cascades sessions cleanly and switches to another season
    state = api.delete_season("EOR Winter 2026")
    assert "EOR Winter 2026" not in state["seasons"]
    assert db.list_sessions("EOR Winter 2026", session_type=None) == []


def test_standalone_html_and_web_snapshot_export(tmp_path: Path):
    import json

    db = Database(tmp_path / "web_export.db")
    api = DesktopAPI(db)
    api.load_sample_season("Season Web")
    api.load_sample_preseason("Season Web")

    # Enriched JSON snapshot includes season metadata + mode + per-race evaluations
    res_json = api.export_standings("Season Web", fmt="json", mode="season")
    assert res_json["ok"] is True
    snap = json.loads(res_json["content"])
    assert snap["season_name"] == "Season Web"
    assert snap["mode"] == "season"
    assert snap["exported_at"]
    assert len(snap["drivers"]) == 20
    assert len(snap["session_evaluations"]) == 3
    first_sess_eval = next(iter(snap["session_evaluations"].values()))
    assert first_sess_eval["session_meta"]["round_number"] == 1
    assert len(first_sess_eval["drivers"]) == 20

    # Standalone HTML embeds both the snapshot AND the Power Ranking PNG engine
    res_html = api.export_standings("Season Web", fmt="html", mode="season")
    assert res_html["ok"] is True
    html = res_html["content"]
    assert "__EMBEDDED_SNAPSHOT_JSON__" not in html
    assert "__POWER_RANKING_JS__" not in html
    assert "EORPowerRanking" in html
    assert '"season_name": "Season Web"' in html
    assert "Marcus Vance" in html

    # Pre-Season standalone HTML works too
    res_ps_html = api.export_standings("Season Web", fmt="html", mode="preseason")
    assert res_ps_html["ok"] is True
    assert '"mode": "preseason"' in res_ps_html["content"]

    # Base64 PNG save endpoint validates & decodes PNG data URLs cleanly
    tiny_png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    png_res = api.save_png_base64("test_power_ranking", tiny_png)
    assert png_res["ok"] is True
    assert png_res["filename"] == "test_power_ranking.png"
    assert png_res["size"] > 20


def test_multiclass_imsa_json_auto_classification_and_rack_and_stack(tmp_path: Path):
    import json

    imsa_json = json.dumps(
        {
            "subsession_id": 998877,
            "session_name": "EOR IMSA Round 1 — Daytona",
            "track": {"track_name": "Daytona International Speedway", "config_name": "Road Course"},
            "start_time": "2026-11-20T01:00:00Z",
            "session_results": [
                {
                    "simsession_number": 0,
                    "simsession_type_name": "Race",
                    "results": [
                        {"cust_id": 101, "display_name": "GTP Driver A", "car_name": "Cadillac V-Series.R GTP", "car_class_name": "GTP", "starting_position": 0, "finish_position": 0, "best_qual_lap_time": 950000, "average_lap": 960000, "best_lap_time": 955000, "laps_complete": 30, "incidents": 1, "newi_rating": 4200},
                        {"cust_id": 102, "display_name": "GTP Driver B", "car_name": "Porsche 963 GTP", "car_class_name": "GTP", "starting_position": 1, "finish_position": 1, "best_qual_lap_time": 955000, "average_lap": 966000, "best_lap_time": 958000, "laps_complete": 30, "incidents": 2, "newi_rating": 3800},
                        {"cust_id": 201, "display_name": "LMP2 Driver A", "car_name": "Dallara P217", "car_class_name": "LMP2", "starting_position": 2, "finish_position": 2, "best_qual_lap_time": 990000, "average_lap": 1002000, "best_lap_time": 995000, "laps_complete": 29, "incidents": 0, "newi_rating": 3400},
                        {"cust_id": 202, "display_name": "LMP2 Driver B", "car_name": "Dallara P217", "car_class_name": "LMP2", "starting_position": 3, "finish_position": 3, "best_qual_lap_time": 1001000, "average_lap": 1014000, "best_lap_time": 1005000, "laps_complete": 29, "incidents": 4, "newi_rating": 2600},
                        {"cust_id": 301, "display_name": "GT3 Driver A", "car_name": "BMW M4 GT3", "car_class_name": "GT3 Class", "starting_position": 4, "finish_position": 4, "best_qual_lap_time": 1050000, "average_lap": 1062000, "best_lap_time": 1054000, "laps_complete": 27, "incidents": 1, "newi_rating": 3100},
                        {"cust_id": 302, "display_name": "GT3 Driver B", "car_name": "Ferrari 296 GT3", "car_class_name": "GT3 Class", "starting_position": 5, "finish_position": 5, "best_qual_lap_time": 1062000, "average_lap": 1075000, "best_lap_time": 1065000, "laps_complete": 27, "incidents": 3, "newi_rating": 2200},
                        {"cust_id": 401, "display_name": "LMP3 Driver X", "car_name": "Ligier JS P320", "car_class_name": "LMP3", "starting_position": 6, "finish_position": 6, "best_qual_lap_time": 1030000, "average_lap": 1040000, "best_lap_time": 1035000, "laps_complete": 28, "incidents": 0, "newi_rating": 2900},
                    ],
                }
            ],
        }
    )

    db = Database(tmp_path / "imsa_multiclass.db")
    api = DesktopAPI(db)

    preview = api.preview_dropped_file("IMSA 2026", "daytona.json", imsa_json, None, "race", "GT3")
    assert preview["preview"]["detected_imsa_classes"] == {"GTP": 2, "LMP2": 2, "GT3": 2}

    # Commit with auto-classify routes drivers cleanly into all 3 classes at once
    st_gt3 = api.commit_import(
        "IMSA 2026",
        {
            "file_path": None,
            "car_class_filter": "__auto_imsa__",
            "session_type": "race",
            "series_class": "GT3",
            "round_number": 1,
            "event_name": "Daytona 24",
            "track_name": "Daytona",
            "event_date": "2026-11-20",
        },
    )
    assert st_gt3["class_counts"] == {"GT3": 1, "LMP2": 1, "GTP": 1}
    assert len(st_gt3["evaluation"]["drivers"]) == 2
    assert {d["driver_name"] for d in st_gt3["evaluation"]["drivers"]} == {"GT3 Driver A", "GT3 Driver B"}
    # Crucially: GTP, LMP2, and LMP3 drivers must NOT appear in GT3's League Roster either!
    assert {r["driver_name"] for r in st_gt3["roster"]} == {"GT3 Driver A", "GT3 Driver B"}

    st_lmp2 = api.get_state("IMSA 2026", series_class="LMP2")
    assert st_lmp2["active_class"] == "LMP2"
    assert len(st_lmp2["evaluation"]["drivers"]) == 2
    # Finish positions were densely re-ranked 1..2 inside LMP2!
    lmp2_a = next(d for d in st_lmp2["evaluation"]["drivers"] if d["driver_name"] == "LMP2 Driver A")
    assert lmp2_a["history"][0]["finish_pos"] == 1
    assert lmp2_a["final_score"] >= 50.0

    st_gtp = api.get_state("IMSA 2026", series_class="GTP")
    assert st_gtp["active_class"] == "GTP"
    assert len(st_gtp["evaluation"]["drivers"]) == 2
    assert {d["driver_name"] for d in st_gtp["evaluation"]["drivers"]} == {"GTP Driver A", "GTP Driver B"}

    # Rack-and-stack CSV & Discord exports for LMP2 omit Pro/Am split columns
    csv_lmp2 = api.export_standings("IMSA 2026", fmt="csv", mode="season", series_class="LMP2")
    assert "Gap to #1" in csv_lmp2["content"]
    assert "Projected Class" not in csv_lmp2["content"]

    disc_gtp = api.export_standings("IMSA 2026", fmt="discord", mode="season", series_class="GTP")
    assert "GTP RACK & STACK" in disc_gtp["text"]

    # Standalone JSON / HTML bundle all 3 classes so web viewers can switch tabs
    snap_json = api.export_standings("IMSA 2026", fmt="json", mode="season", series_class="GT3")
    snap = json.loads(snap_json["content"])
    assert set(snap["classes"].keys()) == {"GT3", "LMP2", "GTP"}


def test_league_roster_placements_are_saved_per_season(tmp_path: Path):
    """Updating a driver's placement, active state, or steward override in Season 2 must never retroactively alter Season 1."""
    import sqlite3

    db = Database(tmp_path / "season_roster.db")
    api = DesktopAPI(db)

    # Load Season 1 and set Marcus Vance -> GTD Pro, Elena Rostova -> GTD Pro, leave Noah Brooks unassigned
    api.load_sample_season("Season 1")
    api.set_driver_league_class("Season 1", "id:401001", "GTD Pro")
    api.set_driver_league_class("Season 1", "id:401002", "GTD Pro")

    # Create Season 2 -> carries forward Season 1's placements as an independent starting snapshot
    s2 = api.create_season("Season 2")
    s2_marcus = next(r for r in s2["roster"] if r["driver_key"] == "id:401001")
    assert s2_marcus["current_league_class"] == "GTD Pro"

    # Now update Season 2:
    # - Move Marcus Vance from GTD Pro -> GTD
    # - Assign previously unassigned Noah Brooks (id:401015) -> GTD
    # - Mark Elena Rostova Inactive in Season 2
    # - Apply a steward lock + adjustment to Liam Chen (id:401003) in Season 2
    api.set_driver_league_class("Season 2", "id:401001", "GTD")
    api.set_driver_league_class("Season 2", "id:401015", "GTD")
    api.set_driver_active("Season 2", "id:401002", False)
    api.update_driver_profile(
        season_name="Season 2",
        driver_key="id:401003",
        locked_class="GTD",
        steward_adjustment=-5.0,
        steward_notes="Season 2 adjustment",
    )

    # Verify Season 2 saved every change
    s2_after = api.get_state("Season 2")
    s2_by_key = {r["driver_key"]: r for r in s2_after["roster"]}
    assert s2_by_key["id:401001"]["current_league_class"] == "GTD"
    assert s2_by_key["id:401015"]["current_league_class"] == "GTD"
    assert s2_by_key["id:401002"]["active"] is False
    assert s2_by_key["id:401003"]["locked_class"] == "GTD"
    assert s2_by_key["id:401003"]["steward_adjustment"] == -5.0

    # Crucially: Season 1 MUST remain completely unchanged!
    s1_after = api.get_state("Season 1")
    s1_by_key = {r["driver_key"]: r for r in s1_after["roster"]}
    assert s1_by_key["id:401001"]["current_league_class"] == "GTD Pro"
    assert s1_by_key["id:401015"]["current_league_class"] is None
    assert s1_by_key["id:401002"]["active"] is True
    assert s1_by_key["id:401003"]["locked_class"] is None
    assert s1_by_key["id:401003"]["steward_adjustment"] == 0.0

    # Renaming Season 2 preserves Season 2's roster state while still isolating Season 1
    s2_renamed = api.rename_season("Season 2", "Season 2 (2026)")
    s2r_by_key = {r["driver_key"]: r for r in s2_renamed["roster"]}
    assert s2r_by_key["id:401001"]["current_league_class"] == "GTD"
    assert s2r_by_key["id:401002"]["active"] is False

    # Legacy DB migration: existing global driver_profiles placements backfill existing seasons cleanly
    legacy_path = tmp_path / "legacy_global_roster.db"
    with sqlite3.connect(legacy_path) as conn:
        conn.executescript(
            """
            CREATE TABLE seasons (name TEXT PRIMARY KEY, created_at TEXT NOT NULL);
            INSERT INTO seasons VALUES ('Season 1', '2026-01-01T00:00:00Z');
            INSERT INTO seasons VALUES ('Season 2', '2026-06-01T00:00:00Z');
            CREATE TABLE sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                season_name TEXT NOT NULL,
                round_number INTEGER NOT NULL,
                event_name TEXT NOT NULL,
                track_name TEXT NOT NULL DEFAULT '',
                event_date TEXT NOT NULL DEFAULT '',
                subsession_id TEXT,
                source_format TEXT NOT NULL DEFAULT 'csv',
                notes TEXT NOT NULL DEFAULT '',
                included INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE entries (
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
                out_status TEXT NOT NULL DEFAULT 'Running'
            );
            CREATE TABLE driver_profiles (
                driver_key TEXT PRIMARY KEY,
                driver_name TEXT NOT NULL,
                cust_id TEXT,
                current_league_class TEXT,
                locked_class TEXT,
                steward_adjustment REAL NOT NULL DEFAULT 0.0,
                steward_notes TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1
            );
            INSERT INTO driver_profiles VALUES ('id:555', 'Legacy Driver', '555', 'GTD Pro', NULL, 0.0, '', 1);
            CREATE TABLE settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL);
            """
        )

    migrated_db = Database(legacy_path)
    migrated_api = DesktopAPI(migrated_db)
    assert migrated_db.get_driver_profiles("Season 1")["id:555"].current_league_class == "GTD Pro"
    assert migrated_db.get_driver_profiles("Season 2")["id:555"].current_league_class == "GTD Pro"

    # After migration, changing Season 2 no longer affects Season 1
    migrated_api.set_driver_league_class("Season 2", "id:555", "GTD")
    assert migrated_db.get_driver_profiles("Season 2")["id:555"].current_league_class == "GTD"
    assert migrated_db.get_driver_profiles("Season 1")["id:555"].current_league_class == "GTD Pro"


def test_inactive_status_is_isolated_per_series_class(tmp_path: Path):
    """Marking a driver Inactive in GT3 must NOT make them inactive in GTP or LMP2 (and vice versa)."""
    import json
    import sqlite3

    db = Database(tmp_path / "class_isolation.db")
    api = DesktopAPI(db)

    # Same driver (cust_id 777, "Alex Mercer") races in both GT3 and GTP in Season 1
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 1",
            round_number=1,
            event_name="Daytona GT3",
            track_name="Daytona",
            event_date="2026-10-05",
            series_class="GT3",
            entries=[
                RaceEntry(driver_key="id:777", driver_name="Alex Mercer", cust_id="777", car_name="BMW M4 GT3", car_class="GT3 Class", start_pos=1, finish_pos=1, qualify_time=105.0, avg_lap_time=106.0, best_lap_time=105.2, laps_completed=20, incidents=0, irating=3200),
                RaceEntry(driver_key="id:778", driver_name="Jamie Cole", cust_id="778", car_name="Ferrari 296 GT3", car_class="GT3 Class", start_pos=2, finish_pos=2, qualify_time=106.0, avg_lap_time=107.0, best_lap_time=106.2, laps_completed=20, incidents=1, irating=2800),
            ],
        )
    )
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 1",
            round_number=1,
            event_name="Daytona GTP",
            track_name="Daytona",
            event_date="2026-10-05",
            series_class="GTP",
            entries=[
                RaceEntry(driver_key="id:777", driver_name="Alex Mercer", cust_id="777", car_name="Cadillac V-Series.R GTP", car_class="GTP", start_pos=1, finish_pos=1, qualify_time=95.0, avg_lap_time=96.0, best_lap_time=95.2, laps_completed=25, incidents=0, irating=3200),
                RaceEntry(driver_key="id:779", driver_name="Samira Patel", cust_id="779", car_name="Porsche 963 GTP", car_class="GTP", start_pos=2, finish_pos=2, qualify_time=96.0, avg_lap_time=97.0, best_lap_time=96.2, laps_completed=25, incidents=2, irating=3000),
            ],
        )
    )

    # Mark Alex Mercer INACTIVE in GT3
    st_gt3 = api.set_driver_active("Season 1", "id:777", False, series_class="GT3")
    assert st_gt3["evaluation"]["summary"]["total_drivers"] == 1
    assert st_gt3["evaluation"]["summary"]["inactive_count"] == 1
    assert all(d["driver_key"] != "id:777" for d in st_gt3["evaluation"]["drivers"])
    alex_gt3_roster = next(r for r in st_gt3["roster"] if r["driver_key"] == "id:777")
    assert alex_gt3_roster["active"] is False

    # Alex Mercer MUST STILL BE ACTIVE and scored in GTP!
    st_gtp = api.get_state("Season 1", series_class="GTP")
    assert st_gtp["evaluation"]["summary"]["total_drivers"] == 2
    assert st_gtp["evaluation"]["summary"]["inactive_count"] == 0
    assert any(d["driver_key"] == "id:777" for d in st_gtp["evaluation"]["drivers"])
    alex_gtp_roster = next(r for r in st_gtp["roster"] if r["driver_key"] == "id:777")
    assert alex_gtp_roster["active"] is True

    # Multi-class JSON export reflects per-class active state accurately
    exp = api.export_standings("Season 1", fmt="json", mode="season", series_class="GT3")
    snap = json.loads(exp["content"])
    assert len(snap["classes"]["GT3"]["evaluation"]["drivers"]) == 1
    assert len(snap["classes"]["GTP"]["evaluation"]["drivers"]) == 2

    # Creating Season 2 preserves GT3=Inactive and GTP=Active independently
    api.create_season("Season 2")
    assert db.get_driver_profiles("Season 2", series_class="GT3")["id:777"].active is False
    assert db.get_driver_profiles("Season 2", series_class="GTP")["id:777"].active is True

    # v1 season_driver_profiles (without series_class column) migrates existing inactive rows to GT3 only
    v1_path = tmp_path / "v1_season_profiles.db"
    with sqlite3.connect(v1_path) as conn:
        conn.executescript(
            """
            CREATE TABLE seasons (name TEXT PRIMARY KEY, created_at TEXT NOT NULL);
            INSERT INTO seasons VALUES ('Season 1', '2026-01-01T00:00:00Z');
            CREATE TABLE sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                season_name TEXT NOT NULL,
                round_number INTEGER NOT NULL,
                event_name TEXT NOT NULL,
                track_name TEXT NOT NULL DEFAULT '',
                event_date TEXT NOT NULL DEFAULT '',
                subsession_id TEXT,
                source_format TEXT NOT NULL DEFAULT 'csv',
                notes TEXT NOT NULL DEFAULT '',
                included INTEGER NOT NULL DEFAULT 1,
                session_type TEXT NOT NULL DEFAULT 'race',
                series_class TEXT NOT NULL DEFAULT 'GT3'
            );
            CREATE TABLE entries (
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
                out_status TEXT NOT NULL DEFAULT 'Running'
            );
            CREATE TABLE driver_profiles (
                driver_key TEXT PRIMARY KEY,
                driver_name TEXT NOT NULL,
                cust_id TEXT,
                current_league_class TEXT,
                locked_class TEXT,
                steward_adjustment REAL NOT NULL DEFAULT 0.0,
                steward_notes TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1
            );
            INSERT INTO driver_profiles VALUES ('id:777', 'Alex Mercer', '777', 'GTD Pro', NULL, 0.0, '', 0);
            CREATE TABLE season_driver_profiles (
                season_name TEXT NOT NULL,
                driver_key TEXT NOT NULL,
                current_league_class TEXT,
                locked_class TEXT,
                steward_adjustment REAL NOT NULL DEFAULT 0.0,
                steward_notes TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (season_name, driver_key)
            );
            INSERT INTO season_driver_profiles VALUES ('Season 1', 'id:777', 'GTD Pro', NULL, 0.0, '', 0);
            CREATE TABLE settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL);
            INSERT INTO settings VALUES ('season_profiles_migrated_v1', '1');
            """
        )

    upgraded_db = Database(v1_path)
    assert upgraded_db.get_driver_profiles("Season 1", series_class="GT3")["id:777"].active is False
    assert upgraded_db.get_driver_profiles("Season 1", series_class="GT3")["id:777"].current_league_class == "GTD Pro"
    assert upgraded_db.get_driver_profiles("Season 1", series_class="GTP")["id:777"].active is True
    assert upgraded_db.get_driver_profiles("Season 1", series_class="LMP2")["id:777"].active is True


def test_season_movement_uses_league_roster_placements_across_seasons(tmp_path: Path):
    """Promoted/Relegated badges compare Prior Season League Roster -> Current Season League Roster."""
    from app.parser import detect_and_parse_file

    sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
    db = Database(tmp_path / "roster_movement.db")
    api = DesktopAPI(db)

    p1 = detect_and_parse_file(sample_dir / "round1_watkins_glen.csv", "GT3 Class")
    p3 = detect_and_parse_file(sample_dir / "round3_road_atlanta.csv", "GT3 Class")

    # Season 1 race
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 1",
            round_number=1,
            event_name="Watkins Glen",
            track_name=p1.track_name,
            event_date="2026-10-05",
            entries=p1.entries,
        )
    )
    # Assign Season 1 League Roster classes:
    # - Marcus Vance (id:401001): GTD Pro -> will be relegated to GTD in Season 2
    # - Elena Rostova (id:401002): GTD Pro -> stays GTD Pro in Season 2
    # - Owen Parker (id:401011): GTD -> will be promoted to GTD Pro in Season 2
    # - Noah Brooks (id:401015): GTD -> stays GTD in Season 2
    api.set_driver_league_class("Season 1", "id:401001", "GTD Pro")
    api.set_driver_league_class("Season 1", "id:401002", "GTD Pro")
    api.set_driver_league_class("Season 1", "id:401011", "GTD")
    api.set_driver_league_class("Season 1", "id:401015", "GTD")

    # Create Season 2 and import a race
    api.create_season("Season 2")
    db.add_session(
        RaceSession(
            id=None,
            season_name="Season 2",
            round_number=1,
            event_name="Road Atlanta",
            track_name=p3.track_name,
            event_date="2026-11-02",
            entries=p3.entries,
        )
    )

    # Update Season 2 League Roster placements
    api.set_driver_league_class("Season 2", "id:401001", "GTD")      # Pro -> GTD = relegated
    api.set_driver_league_class("Season 2", "id:401011", "GTD Pro")  # GTD -> Pro = promoted

    s2 = api.get_state("Season 2")
    by_key = {d["driver_key"]: d for d in s2["evaluation"]["drivers"]}

    assert by_key["id:401001"]["movement"] == "relegated"
    assert by_key["id:401001"]["prev_class"] == "GTD Pro"
    assert by_key["id:401011"]["movement"] == "promoted"
    assert by_key["id:401011"]["prev_class"] == "GTD"
    assert by_key["id:401002"]["movement"] == "stable"
    assert by_key["id:401015"]["movement"] == "stable"

    # Per-round evaluation in Season 2 also preserves the exact same movement badges
    first_round_eval = next(iter(s2["session_evaluations"].values()))
    round_by_key = {d["driver_key"]: d for d in first_round_eval["drivers"]}
    assert round_by_key["id:401001"]["movement"] == "relegated"
    assert round_by_key["id:401011"]["movement"] == "promoted"


def test_web_export_bundles_all_seasons_and_classes_for_historical_trends(tmp_path: Path):
    """Exporting to JSON or standalone HTML includes every season with race data in chronological order."""
    import json
    from app.parser import detect_and_parse_file

    sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
    db = Database(tmp_path / "all_seasons_export.db")
    api = DesktopAPI(db)

    p1 = detect_and_parse_file(sample_dir / "round1_watkins_glen.csv", "GT3 Class")
    p2 = detect_and_parse_file(sample_dir / "round2_spa.json", "GT3 Class")
    p3 = detect_and_parse_file(sample_dir / "round3_road_atlanta.csv", "GT3 Class")

    db.add_session(
        RaceSession(
            id=None,
            season_name="2026 Season 1",
            round_number=1,
            event_name="Watkins Glen",
            track_name=p1.track_name,
            event_date="2026-03-01",
            series_class="GT3",
            entries=p1.entries,
        )
    )
    api.create_season("2026 Season 2")
    db.add_session(
        RaceSession(
            id=None,
            season_name="2026 Season 2",
            round_number=1,
            event_name="Spa",
            track_name=p2.track_name,
            event_date="2026-06-01",
            series_class="GT3",
            entries=p2.entries,
        )
    )
    api.create_season("2026 Season 3")
    db.add_session(
        RaceSession(
            id=None,
            season_name="2026 Season 3",
            round_number=1,
            event_name="Road Atlanta",
            track_name=p3.track_name,
            event_date="2026-09-01",
            series_class="GT3",
            entries=p3.entries,
        )
    )
    # Also create an empty future season -> should NOT clutter the exported season list
    api.create_season("2027 Season 1")

    res_json = api.export_standings("2026 Season 3", fmt="json", mode="season", series_class="GT3")
    assert res_json["ok"] is True
    snap = json.loads(res_json["content"])
    assert snap["seasons_order"] == ["2026 Season 1", "2026 Season 2", "2026 Season 3"]
    assert set(snap["seasons"].keys()) == {"2026 Season 1", "2026 Season 2", "2026 Season 3"}
    assert "2027 Season 1" not in snap["seasons"]
    assert "GT3" in snap["seasons"]["2026 Season 1"]["classes"]
    assert "GT3" in snap["seasons"]["2026 Season 2"]["classes"]
    assert "GT3" in snap["seasons"]["2026 Season 3"]["classes"]

    res_html = api.export_standings("2026 Season 3", fmt="html", mode="season", series_class="GT3")
    assert res_html["ok"] is True
    html = res_html["content"]
    assert '"seasons_order"' in html
    assert '"2026 Season 1"' in html
    assert '"2026 Season 2"' in html
    assert '"2026 Season 3"' in html
    assert "historicalTrendsPanel" in html
    assert "CONSECUTIVE_MISS_PENALTY" in html


def test_separate_database_tables_per_series_and_full_isolation(tmp_path: Path):
    """IMSA, WEC, and GT World Challenge must live in separate SQLite tables with zero cross-leakage."""
    db_file = tmp_path / "multi_series.db"
    db = Database(db_file)
    api = DesktopAPI(db)

    # Verify all 18 prefixed series tables + app_meta exist in SQLite
    with sqlite3.connect(str(db_file)) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
    assert "app_meta" in tables
    for prefix in ("imsa", "wec", "gtwc"):
        for suffix in (
            "seasons",
            "sessions",
            "entries",
            "driver_profiles",
            "season_driver_profiles",
            "settings",
        ):
            assert f"{prefix}_{suffix}" in tables

    # Populate distinct data into each series (same season name "2026 S1" to prove full table isolation)
    imsa_state = api.load_sample_season("2026 S1", series_id="imsa")
    assert imsa_state["active_series"] == "imsa"
    assert imsa_state["evaluation"]["summary"]["total_drivers"] == 20

    # WEC starts completely empty despite IMSA having "2026 S1"
    wec_empty = api.switch_series("wec")
    assert wec_empty["active_series"] == "wec"
    assert wec_empty["sessions"] == []
    assert wec_empty["evaluation"]["summary"]["total_drivers"] == 0
    assert "2026 S1" not in wec_empty["seasons"]

    # Load WEC sample season & customize WEC config and roster
    wec_state = api.load_sample_season("2026 S1", series_id="wec")
    assert wec_state["active_series"] == "wec"
    assert wec_state["evaluation"]["goalpost"]["tiers"] == ["LMGT3 Pro", "LMGT3 Am"]
    api.set_driver_league_class("2026 S1", "id:401001", "LMGT3 Pro", series_id="wec")
    api.set_driver_active("2026 S1", "id:401002", False, series_id="wec")

    # GTWC starts completely empty as well
    gtwc_empty = api.switch_series("gtwc")
    assert gtwc_empty["active_series"] == "gtwc"
    assert gtwc_empty["sessions"] == []
    assert gtwc_empty["evaluation"]["summary"]["total_drivers"] == 0

    # Active series persists across fresh Database / DesktopAPI re-open
    db2 = Database(db_file)
    api2 = DesktopAPI(db2)
    persisted = api2.get_state()
    assert persisted["active_series"] == "gtwc"

    # Switching back to IMSA confirms Elena Rostova is still active & Marcus has no WEC class in IMSA
    imsa_check = api2.get_state("2026 S1", series_id="imsa")
    assert imsa_check["evaluation"]["summary"]["total_drivers"] == 20
    marcus_imsa = next(r for r in imsa_check["roster"] if r["driver_key"] == "id:401001")
    elena_imsa = next(r for r in imsa_check["roster"] if r["driver_key"] == "id:401002")
    assert marcus_imsa["current_league_class"] is None
    assert elena_imsa["active"] is True

    # Switching back to WEC confirms WEC's roster & inactive state stayed intact
    wec_check = api2.get_state("2026 S1", series_id="wec")
    assert wec_check["evaluation"]["summary"]["total_drivers"] == 19
    marcus_wec = next(r for r in wec_check["roster"] if r["driver_key"] == "id:401001")
    assert marcus_wec["current_league_class"] == "LMGT3 Pro"


def test_wec_series_multiclass_import_and_exports(tmp_path: Path):
    """WEC auto-classifies GTP (Hypercar) + GT3 (LMGT3), ignores LMP2, and exports WEC tier labels."""
    import json

    wec_json = json.dumps(
        {
            "subsession_id": 884422,
            "session_name": "WEC 6 Hours of Spa",
            "track": {"track_name": "Circuit de Spa-Francorchamps", "config_name": "Grand Prix Pits"},
            "start_time": "2026-05-10T12:00:00Z",
            "session_results": [
                {
                    "simsession_number": 0,
                    "simsession_type_name": "Race",
                    "results": [
                        {"cust_id": 501, "display_name": "Hypercar A", "car_name": "Toyota GR010 Hybrid Hypercar", "car_class_name": "Hypercar", "starting_position": 0, "finish_position": 0, "best_qual_lap_time": 1220000, "average_lap": 1235000, "best_lap_time": 1225000, "laps_complete": 30, "incidents": 1, "newi_rating": 4100},
                        {"cust_id": 502, "display_name": "Hypercar B", "car_name": "Peugeot 9X8 LMH", "car_class_name": "Hypercar", "starting_position": 1, "finish_position": 1, "best_qual_lap_time": 1230000, "average_lap": 1245000, "best_lap_time": 1234000, "laps_complete": 30, "incidents": 2, "newi_rating": 3600},
                        {"cust_id": 601, "display_name": "Stray LMP2", "car_name": "Dallara P217", "car_class_name": "LMP2", "starting_position": 2, "finish_position": 2, "best_qual_lap_time": 1280000, "average_lap": 1295000, "best_lap_time": 1285000, "laps_complete": 28, "incidents": 0, "newi_rating": 3200},
                        {"cust_id": 701, "display_name": "LMGT3 Fast", "car_name": "Lexus RC F LMGT3", "car_class_name": "LMGT3", "starting_position": 3, "finish_position": 3, "best_qual_lap_time": 1360000, "average_lap": 1372000, "best_lap_time": 1363000, "laps_complete": 26, "incidents": 0, "newi_rating": 3300},
                        {"cust_id": 702, "display_name": "LMGT3 Mid", "car_name": "Ferrari 296 GT3", "car_class_name": "LMGT3", "starting_position": 4, "finish_position": 4, "best_qual_lap_time": 1385000, "average_lap": 1398000, "best_lap_time": 1388000, "laps_complete": 26, "incidents": 3, "newi_rating": 2100},
                    ],
                }
            ],
        }
    )

    db = Database(tmp_path / "wec.db")
    api = DesktopAPI(db)
    api.switch_series("wec")

    preview = api.preview_dropped_file("WEC 2026", "spa_wec.json", wec_json, None, "race", "GT3", series_id="wec")
    assert preview["preview"]["detected_imsa_classes"] == {"GTP": 2, "GT3": 2}
    assert "LMP2" not in preview["preview"]["detected_imsa_classes"]

    st_gt3 = api.commit_import(
        "WEC 2026",
        {
            "file_path": None,
            "car_class_filter": "__auto_imsa__",
            "session_type": "race",
            "series_class": "GT3",
            "round_number": 1,
            "event_name": "6h of Spa",
            "track_name": "Spa",
            "event_date": "2026-05-10",
        },
        series_id="wec",
    )
    assert st_gt3["class_counts"] == {"GT3": 1, "GTP": 1}
    assert {d["driver_name"] for d in st_gt3["evaluation"]["drivers"]} == {"LMGT3 Fast", "LMGT3 Mid"}
    assert set(st_gt3["evaluation"]["summary"]["tier_counts"].keys()) == {"LMGT3 Pro", "LMGT3 Am"}

    st_gtp = api.get_state("WEC 2026", series_class="GTP", series_id="wec")
    assert {d["driver_name"] for d in st_gtp["evaluation"]["drivers"]} == {"Hypercar A", "Hypercar B"}
    assert st_gtp["evaluation"]["goalpost"]["tiers"] == []

    disc = api.export_standings("WEC 2026", fmt="discord", mode="season", series_class="GT3", series_id="wec")
    assert "LMGT3 PRO" in disc["text"]
    assert "LMGT3 AM" in disc["text"]

    snap_res = api.export_standings("WEC 2026", fmt="json", mode="season", series_class="GT3", series_id="wec")
    snap = json.loads(snap_res["content"])
    assert snap["series_id"] == "wec"
    assert set(snap["classes"].keys()) == {"GT3", "GTP"}


def test_gtwc_three_tier_workflow_and_exports(tmp_path: Path):
    """GT World Challenge splits GT3 into Pro / Pro-Am / Am on one page with dual cutoffs and exports."""
    import json

    db = Database(tmp_path / "gtwc.db")
    api = DesktopAPI(db)
    api.switch_series("gtwc")

    st = api.load_sample_season("GTWC 2026", series_id="gtwc")
    assert st["active_series"] == "gtwc"
    assert st["series_meta"]["class_ids"] == ["GT3"]
    gp = st["evaluation"]["goalpost"]
    assert gp["tiers"] == ["Pro", "Pro-Am", "Am"]
    assert gp["cutoff_lower"] is not None
    assert gp["cutoff"] > gp["cutoff_lower"]
    assert sum(st["evaluation"]["summary"]["tier_counts"].values()) == 20
    assert st["evaluation"]["summary"]["tier_counts"]["Pro-Am"] > 0

    # Manual roster placement into middle tier "Pro-Am" + sync unassigned
    st = api.set_driver_league_class("GTWC 2026", "id:401001", "Pro-Am", series_id="gtwc")
    marcus = next(r for r in st["roster"] if r["driver_key"] == "id:401001")
    assert marcus["current_league_class"] == "Pro-Am"
    assert marcus["placement_status"] == "promote"

    st = api.sync_roster_from_goalpost("GTWC 2026", only_unassigned=True, series_id="gtwc")
    classes_assigned = {r["current_league_class"] for r in st["roster"]}
    assert classes_assigned == {"Pro", "Pro-Am", "Am"}

    # Pre-Season Testing in GTWC also produces 3 tiers
    st_pre = api.load_sample_preseason("GTWC 2026", series_id="gtwc")
    ps_gp = st_pre["preseason_evaluation"]["goalpost"]
    assert ps_gp["tiers"] == ["Pro", "Pro-Am", "Am"]
    assert ps_gp["cutoff_lower"] is not None

    # CSV, Discord, JSON, and Standalone HTML exports reflect 3-tier GTWC data
    csv_res = api.export_standings("GTWC 2026", fmt="csv", mode="season", series_class="GT3", series_id="gtwc")
    assert "Pro-Am" in csv_res["content"]
    assert "Delta to Benchmark" in csv_res["content"]

    disc_res = api.export_standings("GTWC 2026", fmt="discord", mode="season", series_class="GT3", series_id="gtwc")
    assert "PRO (" in disc_res["text"]
    assert "PRO-AM (" in disc_res["text"]
    assert "AM (" in disc_res["text"]

    json_res = api.export_standings("GTWC 2026", fmt="json", mode="season", series_class="GT3", series_id="gtwc")
    snap = json.loads(json_res["content"])
    assert snap["series_id"] == "gtwc"
    assert snap["goalpost"]["cutoff_lower"] is not None

    html_res = api.export_standings("GTWC 2026", fmt="html", mode="season", series_class="GT3", series_id="gtwc")
    assert '"series_id": "gtwc"' in html_res["content"]
    assert "webKpiMid" in html_res["content"]





