"""Unit tests for the iRacing CSV and JSON parser."""

from pathlib import Path

from app.parser import (
    detect_and_parse_content,
    detect_and_parse_file,
    format_lap_time,
    parse_lap_time,
)

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def test_parse_lap_time_formats():
    assert parse_lap_time("1:43.820") == 103.82
    assert parse_lap_time("01:43.820") == 103.82
    assert parse_lap_time("1:02:15.500") == 3735.5
    assert parse_lap_time("45.123") == 45.123
    assert parse_lap_time(1364200, iracing_ten_thousandths=True) == 136.42
    assert parse_lap_time(1364200) == 136.42
    assert parse_lap_time("") is None
    assert parse_lap_time("-") is None
    assert parse_lap_time(0) is None
    assert parse_lap_time(-1) is None
    assert format_lap_time(103.82) == "1:43.820"


def test_parse_iracing_csv_with_metadata_and_class_filter():
    raw_all = detect_and_parse_file(SAMPLE_DIR / "round1_watkins_glen.csv")
    assert raw_all.source_format == "csv"
    assert raw_all.track_name == "Watkins Glen International - Boot"
    assert raw_all.event_date == "2026-10-05"
    assert raw_all.subsession_id == "71042188"
    assert set(raw_all.available_classes) == {"GT3 Class", "LMP2 Class"}
    assert len(raw_all.entries) == 22

    gt3 = detect_and_parse_file(
        SAMPLE_DIR / "round1_watkins_glen.csv", car_class_filter="GT3 Class"
    )
    assert len(gt3.entries) == 20
    # Re-ranked 1..20 inside GT3 Class
    assert gt3.entries[0].driver_name == "Marcus Vance"
    assert gt3.entries[0].finish_pos == 1
    assert gt3.entries[0].start_pos == 1
    assert gt3.entries[0].qualify_time == 103.82

    # Derek Zimmerman had no qualifying time in Round 1
    derek = next(e for e in gt3.entries if e.driver_name == "Derek Zimmerman")
    assert derek.qualify_time is None
    assert derek.avg_lap_time == 106.84


def test_parse_iracing_json_with_separate_quali_simsession():
    parsed = detect_and_parse_file(SAMPLE_DIR / "round2_spa.json")
    assert parsed.source_format == "json"
    assert parsed.subsession_id == "71298412"
    assert "Spa-Francorchamps" in parsed.track_name
    assert len(parsed.entries) == 20

    # 0-based JSON positions converted to 1-based
    elena = next(e for e in parsed.entries if e.driver_name == "Elena Rostova")
    assert elena.finish_pos == 1
    assert elena.start_pos == 2
    assert elena.qualify_time == 136.59
    assert elena.avg_lap_time == 137.72
    assert elena.incidents == 1


def test_parse_qualifying_only_csv():
    quali_csv = """Cust ID,Name,Qualify Time
401001,Marcus Vance,1:43.500
401002,Elena Rostova,1:43.750
"""
    parsed = detect_and_parse_content(quali_csv, filename="quali_only.csv")
    assert parsed.is_qualifying_only is True
    assert len(parsed.entries) == 2
    assert parsed.entries[0].qualify_time == 103.5
