"""Unit tests for the scoring engine and moving goalpost modes."""

from pathlib import Path

from app.models import DriverProfile, RaceEntry, RaceSession, ScoringConfig
from app.parser import detect_and_parse_file
from app.scoring import compute_goalpost, evaluate_season, score_session

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def _load_demo_sessions() -> list[RaceSession]:
    files = [
        (1, "round1_watkins_glen.csv", "Watkins Glen"),
        (2, "round2_spa.json", "Spa"),
        (3, "round3_road_atlanta.csv", "Road Atlanta"),
    ]
    sessions = []
    for rnd, fname, name in files:
        parsed = detect_and_parse_file(
            SAMPLE_DIR / fname, car_class_filter="GT3 Class"
        )
        sessions.append(
            RaceSession(
                id=rnd,
                season_name="Test Season",
                round_number=rnd,
                event_name=name,
                track_name=parsed.track_name,
                event_date=parsed.event_date,
                entries=parsed.entries,
            )
        )
    return sessions


def test_editable_weights_change_driver_scores():
    sessions = _load_demo_sessions()
    s1 = sessions[0]

    pace_cfg = ScoringConfig(weight_qualifying=60, weight_finishing=35, weight_racecraft=5)
    rc_cfg = ScoringConfig(weight_qualifying=10, weight_finishing=20, weight_racecraft=70)

    pace_res = score_session(s1, pace_cfg)["driver_scores"]
    rc_res = score_session(s1, rc_cfg)["driver_scores"]

    # Tyler Holloway had strong pace (P8, fast quali) but 5x incidents;
    # Nadia Al-Mansoor had 1x incident and gained positions.
    # Switching heavily toward Racecraft should improve Nadia relative to Tyler!
    gap_pace = pace_res["id:401008"]["race_total_score"] - pace_res["id:401009"]["race_total_score"]
    gap_rc = rc_res["id:401008"]["race_total_score"] - rc_res["id:401009"]["race_total_score"]
    assert gap_rc < gap_pace


def test_missing_quali_modes():
    sessions = _load_demo_sessions()
    s1 = sessions[0]

    res_reweight = score_session(s1, ScoringConfig(missing_quali_mode="reweight"))["driver_scores"]["id:401015"]
    res_proxy = score_session(s1, ScoringConfig(missing_quali_mode="best_lap_proxy"))["driver_scores"]["id:401015"]
    res_pen = score_session(s1, ScoringConfig(missing_quali_mode="penalty"))["driver_scores"]["id:401015"]

    assert res_reweight["quali_score"] is None
    assert res_proxy["quali_score"] is not None and res_proxy["quali_score"] > 50.0
    assert res_pen["quali_score"] == 50.0
    assert res_reweight["race_total_score"] > res_pen["race_total_score"]


def test_goalpost_modes():
    scores = [95.0, 91.0, 88.0, 86.0, 84.0, 62.0, 58.0, 55.0, 50.0, 44.0]

    gp_pct = compute_goalpost(scores, ScoringConfig(goalpost_mode="percentile", pro_percentile_pct=40))
    # Top 40% of 10 = 4 drivers (86..95), midpoint between 86 and 84 = 85
    assert gp_pct["cutoff"] == 85.0

    gp_gap = compute_goalpost(scores, ScoringConfig(goalpost_mode="natural_gap"))
    # Huge cliff between 84.0 and 62.0 -> midpoint 73.0
    assert gp_gap["cutoff"] == 73.0
    assert gp_gap["gap_size"] == 22.0

    gp_std = compute_goalpost(scores, ScoringConfig(goalpost_mode="stddev", stddev_offset=0.0))
    assert abs(gp_std["cutoff"] - gp_std["mean"]) < 0.05

    gp_man = compute_goalpost(scores, ScoringConfig(goalpost_mode="manual", manual_cutoff=77.5))
    assert gp_man["cutoff"] == 77.5


def test_multi_race_evaluation_movement_and_locks():
    sessions = _load_demo_sessions()
    cfg = ScoringConfig(
        goalpost_mode="percentile",
        pro_percentile_pct=40,
        history_mode="recency_weighted",
        recency_decay=0.75,
        drop_worst_races=0,
    )
    profiles = {
        "id:401020": DriverProfile(
            driver_key="id:401020",
            driver_name="Brett Harrison",
            cust_id="401020",
            locked_class="GTD Pro",
            steward_notes="Manual steward lock test",
        )
    }

    # Single season without a prior season should NOT emit round-by-round promotion/relegation flags
    ev_single = evaluate_season(sessions, profiles, cfg, season_name="Season 1")
    assert len(ev_single["goalpost_history"]) == 3
    assert ev_single["summary"]["total_drivers"] == 20
    assert ev_single["summary"]["promoted_count"] == 0
    assert ev_single["summary"]["relegated_count"] == 0
    assert ev_single["summary"]["prev_season_name"] is None

    # Locked driver respects override while showing true calculated_class
    brett = next(d for d in ev_single["drivers"] if d["driver_key"] == "id:401020")
    assert brett["calculated_class"] == "GTD"
    assert brett["assigned_class"] == "GTD Pro"
    assert brett["is_locked"] is True

    # Season-over-season comparison: Season 1 (R1-R2) -> Season 2 (R3)
    s1_eval = evaluate_season(sessions[:2], {}, cfg, season_name="Season 1")
    s2_eval = evaluate_season(
        sessions[2:],
        {},
        cfg,
        season_name="Season 2",
        prev_season_eval=s1_eval,
        prev_season_name="Season 1",
    )
    assert s2_eval["summary"]["prev_season_name"] == "Season 1"
    owen = next(d for d in s2_eval["drivers"] if d["driver_key"] == "id:401011")
    sophia = next(d for d in s2_eval["drivers"] if d["driver_key"] == "id:401006")
    assert owen["assigned_class"] == "GTD Pro"
    assert owen["movement"] == "promoted"
    assert owen["prev_season_name"] == "Season 1"
    assert "Season 1:" in owen["movement_reason"]
    assert sophia["assigned_class"] == "GTD"
    assert sophia["movement"] == "relegated"
    assert "Season 1:" in sophia["movement_reason"]


def test_drop_worst_race_improves_or_maintains_score():
    sessions = _load_demo_sessions()
    ev_no_drop = evaluate_season(sessions, {}, ScoringConfig(drop_worst_races=0))
    ev_drop1 = evaluate_season(sessions, {}, ScoringConfig(drop_worst_races=1))

    scores_no = {d["driver_key"]: d["final_score"] for d in ev_no_drop["drivers"]}
    scores_d1 = {d["driver_key"]: d["final_score"] for d in ev_drop1["drivers"]}

    for k in scores_no:
        assert scores_d1[k] >= scores_no[k] - 0.01


def test_irating_scoring_fixed_field_relative_and_missing():
    sess = RaceSession(
        id=99,
        season_name="iR Test",
        round_number=1,
        event_name="iR Calibration",
        track_name="Monza",
        event_date="2026-11-10",
        entries=[
            RaceEntry(
                driver_key="id:1",
                driver_name="High iR",
                cust_id="1",
                start_pos=2,
                finish_pos=2,
                qualify_time=100.5,
                avg_lap_time=101.5,
                laps_completed=20,
                incidents=2,
                irating=4500,
            ),
            RaceEntry(
                driver_key="id:2",
                driver_name="Mid iR",
                cust_id="2",
                start_pos=1,
                finish_pos=1,
                qualify_time=100.0,
                avg_lap_time=101.0,
                laps_completed=20,
                incidents=2,
                irating=2750,
            ),
            RaceEntry(
                driver_key="id:3",
                driver_name="No iR",
                cust_id="3",
                start_pos=3,
                finish_pos=3,
                qualify_time=101.0,
                avg_lap_time=102.0,
                laps_completed=20,
                incidents=2,
                irating=None,
            ),
        ],
    )

    # Fixed range 1000..4500 on 50..100 floor: 4500 -> 100.0, 2750 -> 75.0, None -> None (reweighted)
    cfg_fixed = ScoringConfig(
        weight_qualifying=25,
        weight_finishing=25,
        weight_racecraft=0,
        weight_irating=50,
        irating_mode="fixed_range",
        irating_floor=1000,
        irating_ceiling=4500,
    )
    res_fixed = score_session(sess, cfg_fixed)["driver_scores"]
    assert res_fixed["id:1"]["irating_score"] == 100.0
    assert res_fixed["id:2"]["irating_score"] == 75.0
    assert res_fixed["id:3"]["irating_score"] is None
    # Heavy iRating weight lifts High iR above Mid iR despite finishing P2
    assert res_fixed["id:1"]["race_total_score"] > res_fixed["id:2"]["race_total_score"]

    # Field relative on 50..100 floor: 2750 -> 50.0, 4500 -> 100.0
    cfg_rel = ScoringConfig(irating_mode="field_relative", weight_irating=20)
    res_rel = score_session(sess, cfg_rel)["driver_scores"]
    assert res_rel["id:1"]["irating_score"] == 100.0
    assert res_rel["id:2"]["irating_score"] == 50.0

    # Zero iRating weight -> iRating does not alter race_total_score
    cfg_zero = ScoringConfig(weight_qualifying=30, weight_finishing=45, weight_racecraft=25, weight_irating=0)
    res_zero = score_session(sess, cfg_zero)["driver_scores"]
    assert res_zero["id:2"]["race_total_score"] > res_zero["id:1"]["race_total_score"]


def test_score_floor_is_fifty_everywhere():
    sess = RaceSession(
        id=101,
        season_name="Floor Test",
        round_number=1,
        event_name="Tough Race",
        track_name="Bathurst",
        event_date="2026-11-15",
        entries=[
            RaceEntry(
                driver_key="id:fast",
                driver_name="Fast Driver",
                cust_id="1",
                start_pos=1,
                finish_pos=1,
                qualify_time=120.0,
                avg_lap_time=121.0,
                best_lap_time=120.5,
                laps_completed=20,
                incidents=0,
                irating=5000,
            ),
            RaceEntry(
                driver_key="id:rough",
                driver_name="Rough Day",
                cust_id="2",
                start_pos=2,
                finish_pos=2,
                qualify_time=None,
                avg_lap_time=140.0,
                best_lap_time=138.0,
                laps_completed=1,
                incidents=17,
                irating=500,
            ),
        ],
    )
    cfg = ScoringConfig(missing_quali_mode="penalty")
    profiles = {
        "id:rough": DriverProfile(
            driver_key="id:rough",
            driver_name="Rough Day",
            steward_adjustment=-25.0,
        )
    }
    ev = evaluate_season([sess], profiles, cfg)
    rough = next(d for d in ev["drivers"] if d["driver_key"] == "id:rough")
    assert rough["quali_score"] >= 50.0
    assert rough["finishing_score"] >= 50.0
    assert rough["racecraft_score"] >= 50.0
    assert rough["irating_score"] >= 50.0
    assert rough["base_score"] >= 50.0
    assert rough["final_score"] == 50.0


def test_gtwc_three_tier_goalpost_modes():
    # Three clearly separated clusters: Pro (~92-95), Pro-Am (~76-80), Am (~56-60)
    scores = [95.0, 93.0, 92.0, 80.0, 78.0, 76.0, 60.0, 58.0, 56.0]
    tiers = ("Pro", "Pro-Am", "Am")

    # 1. Percentile: Top 33% Pro, Next 33% Pro-Am, Bottom 34% Am
    gp_pct = compute_goalpost(
        scores,
        ScoringConfig(
            goalpost_mode="percentile",
            pro_percentile_pct=33.3,
            pro_am_percentile_pct=33.3,
        ),
        tiers=tiers,
    )
    assert gp_pct["tier_count"] == 3
    assert gp_pct["cutoff_lower"] is not None
    assert gp_pct["cutoff"] > gp_pct["cutoff_lower"]
    # Upper cutoff sits between 92 and 80 (86.0); lower cutoff between 76 and 60 (68.0)
    assert gp_pct["cutoff"] == 86.0
    assert gp_pct["cutoff_lower"] == 68.0

    # 2. Natural Gap (exact 1D 3-cluster Jenks / 3-means)
    gp_gap = compute_goalpost(
        scores,
        ScoringConfig(goalpost_mode="natural_gap"),
        tiers=tiers,
    )
    assert gp_gap["cutoff"] == 86.0
    assert gp_gap["cutoff_lower"] == 68.0
    assert gp_gap["gap_size"] == 12.0
    assert gp_gap["gap_size_lower"] == 16.0

    # 3. Mean +/- Sigma
    gp_std = compute_goalpost(
        scores,
        ScoringConfig(goalpost_mode="stddev", stddev_offset=0.5, stddev_offset_lower=-0.5),
        tiers=tiers,
    )
    assert gp_std["cutoff"] > gp_std["mean"] > gp_std["cutoff_lower"]

    # 4. Manual (with inverted inputs clamped so cutoff >= cutoff_lower)
    gp_man = compute_goalpost(
        scores,
        ScoringConfig(goalpost_mode="manual", manual_cutoff=84.5, manual_cutoff_lower=69.5),
        tiers=tiers,
    )
    assert gp_man["cutoff"] == 84.5
    assert gp_man["cutoff_lower"] == 69.5


def test_gtwc_three_tier_season_evaluation_and_movement():
    sessions = _load_demo_sessions()
    tiers = ("Pro", "Pro-Am", "Am")
    cfg = ScoringConfig(
        goalpost_mode="percentile",
        pro_percentile_pct=30.0,
        pro_am_percentile_pct=35.0,
        bubble_margin=2.5,
    )
    profiles = {
        "id:401020": DriverProfile(
            driver_key="id:401020",
            driver_name="Brett Harrison",
            cust_id="401020",
            locked_class="Pro-Am",
            steward_notes="Steward mid-tier lock",
        )
    }

    ev = evaluate_season(sessions, profiles, cfg, season_name="GTWC S1", tiers=tiers)
    assert ev["goalpost"]["tiers"] == ["Pro", "Pro-Am", "Am"]
    assert ev["goalpost"]["cutoff_lower"] is not None
    assert ev["goalpost"]["cutoff"] > ev["goalpost"]["cutoff_lower"]

    tc = ev["summary"]["tier_counts"]
    assert set(tc.keys()) == {"Pro", "Pro-Am", "Am"}
    assert sum(tc.values()) == 20
    assert tc["Pro"] > 0 and tc["Pro-Am"] > 0 and tc["Am"] > 0
    assert ev["summary"]["mid_count"] == tc["Pro-Am"]

    brett = next(d for d in ev["drivers"] if d["driver_key"] == "id:401020")
    assert brett["calculated_class"] == "Am"
    assert brett["assigned_class"] == "Pro-Am"
    assert brett["is_locked"] is True

    # Verify 3-tier season-over-season promotions and relegations
    s1_profiles = {
        "id:401001": DriverProfile(driver_key="id:401001", driver_name="Marcus Vance", current_league_class="Pro"),
        "id:401011": DriverProfile(driver_key="id:401011", driver_name="Owen Parker", current_league_class="Am"),
        "id:401006": DriverProfile(driver_key="id:401006", driver_name="Sophia Morales", current_league_class="Pro-Am"),
    }
    s2_profiles = {
        "id:401001": DriverProfile(driver_key="id:401001", driver_name="Marcus Vance", current_league_class="Pro-Am"),  # Relegated 1 tier
        "id:401011": DriverProfile(driver_key="id:401011", driver_name="Owen Parker", current_league_class="Pro-Am"),   # Promoted 1 tier
        "id:401006": DriverProfile(driver_key="id:401006", driver_name="Sophia Morales", current_league_class="Pro"),   # Promoted 1 tier
    }
    s1_ev = evaluate_season(sessions[:2], s1_profiles, cfg, season_name="GTWC S1", tiers=tiers)
    s2_ev = evaluate_season(
        sessions[2:],
        s2_profiles,
        cfg,
        season_name="GTWC S2",
        prev_season_eval=s1_ev,
        prev_season_name="GTWC S1",
        tiers=tiers,
    )
    by_k = {d["driver_key"]: d for d in s2_ev["drivers"]}
    assert by_k["id:401001"]["movement"] == "relegated"
    assert by_k["id:401011"]["movement"] == "promoted"
    assert by_k["id:401006"]["movement"] == "promoted"


def test_wec_two_tier_lmgt3_evaluation():
    sessions = _load_demo_sessions()
    tiers = ("LMGT3 Pro", "LMGT3 Am")
    ev = evaluate_season(sessions, {}, ScoringConfig(), season_name="WEC S1", tiers=tiers)
    assert ev["goalpost"]["tiers"] == ["LMGT3 Pro", "LMGT3 Am"]
    assert ev["goalpost"]["cutoff_lower"] is None
    assert set(ev["summary"]["tier_counts"].keys()) == {"LMGT3 Pro", "LMGT3 Am"}
    assert sum(ev["summary"]["tier_counts"].values()) == 20
    assert {d["assigned_class"] for d in ev["drivers"]} == {"LMGT3 Pro", "LMGT3 Am"}

