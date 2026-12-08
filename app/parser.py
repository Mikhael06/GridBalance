"""Robust iRacing CSV and JSON result importer for GridBalance."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app.models import RaceEntry

# Column name alias map (normalized lowercase, stripped of punctuation)
COLUMN_ALIASES: dict[str, set[str]] = {
    "finish_pos": {
        "finpos",
        "finishposition",
        "finishpos",
        "pos",
        "position",
        "classpos",
        "finposinclass",
        "finishpositioninclass",
        "fin",
    },
    "start_pos": {
        "startpos",
        "startingposition",
        "startposition",
        "grid",
        "gridpos",
        "startposinclass",
        "startingpositioninclass",
        "start",
    },
    "cust_id": {
        "custid",
        "customerid",
        "iracingid",
        "driverid",
        "memberid",
    },
    "driver_name": {
        "name",
        "driver",
        "drivername",
        "displayname",
        "competitor",
        "teamname",
    },
    "car_name": {
        "car",
        "carname",
        "vehicle",
        "chassis",
    },
    "car_class": {
        "carclass",
        "carclassname",
        "class",
        "classname",
        "category",
    },
    "car_number": {
        "car",
        "carnum",
        "carnumber",
        "number",
        "liverynum",
    },
    "qualify_time": {
        "qualifytime",
        "qualifyingtime",
        "qualtime",
        "qualitime",
        "bestquallaptime",
        "quallap",
        "qualilap",
        "quali",
        "qtime",
    },
    "avg_lap_time": {
        "averagelaptime",
        "avglaptime",
        "averagelap",
        "avglap",
        "racepace",
        "meanlaptime",
    },
    "best_lap_time": {
        "fastestlaptime",
        "bestlaptime",
        "fastestlap",
        "bestlap",
        "laptime",
        "time",
        "fl",
    },
    "laps_completed": {
        "lapscomp",
        "lapscompleted",
        "laps",
        "lapscomplete",
        "completedlaps",
    },
    "incidents": {
        "inc",
        "incidents",
        "incidentpoints",
        "incpts",
        "x",
    },
    "irating": {
        "newirating",
        "irating",
        "oldirating",
        "ir",
        "newir",
        "oldir",
    },
    "out_status": {
        "out",
        "status",
        "reasonout",
        "finishstatus",
    },
}


@dataclass
class ParseResult:
    """Preview and parsed entries produced from an imported file."""

    source_format: str  # "csv" | "json"
    is_qualifying_only: bool = False
    event_name: str = ""
    track_name: str = ""
    event_date: str = ""
    subsession_id: Optional[str] = None
    available_classes: list[str] = field(default_factory=list)
    detected_imsa_classes: dict[str, int] = field(default_factory=dict)
    entries: list[RaceEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_format": self.source_format,
            "is_qualifying_only": self.is_qualifying_only,
            "event_name": self.event_name,
            "track_name": self.track_name,
            "event_date": self.event_date,
            "subsession_id": self.subsession_id,
            "available_classes": self.available_classes,
            "detected_imsa_classes": self.detected_imsa_classes,
            "entry_count": len(self.entries),
            "entries": [e.to_dict() for e in self.entries],
            "warnings": self.warnings,
        }


def classify_imsa_entry(
    car_class: str = "",
    car_name: str = "",
    fallback_class: Optional[str] = "GT3",
) -> str:
    """Classify an iRacing entry into 'GTP', 'LMP2', 'GT3', or 'OTHER' from car class and car name."""
    cc = (car_class or "").strip().lower()
    cn = (car_name or "").strip().lower()
    combined = f"{cc} {cn}".strip()

    # 0. Explicitly non-GTP/LMP2/GT3 classes must NEVER fall back into GT3
    if (
        re.search(r"\b(lmp3|lmp\s*3|gt4|gte|gtlm|tcr|mx-?5|f4|f3|sf23|indy|nascar|cup)\b", cc)
        or any(
            kw in cn
            for kw in (
                "js p320",
                "ligier js p3",
                "gt4",
                "gte",
                "rsr",
                "488 gte",
                "c8.r",
                "m8 gte",
                "911 rsr",
                "porsche cup",
                "992 cup",
                "mx-5",
                "safety car",
                "pace car",
            )
        )
    ):
        return "OTHER"

    # 1. GTP / LMDh / Hypercar / LMP1 (check before GT3 since 'gtp' starts with 'gt')
    if (
        re.search(r"\b(gtp|lmdh|lmh|hypercar|lmp1|lmp\s*1)\b", cc)
        or "gtp" in cc
        or any(
            kw in cn
            for kw in (
                "gtp",
                "hybrid v8",
                "m hybrid",
                "v-series",
                "cadillac",
                "963",
                "arx-06",
                "arx06",
                "499p",
                "valkyrie",
                "sc63",
                "lmdh",
                "lmh",
                "hypercar",
                "9x8",
                "gr010",
                "a424",
                "919",
                "r18",
            )
        )
    ):
        return "GTP"

    # 2. LMP2
    if (
        re.search(r"\b(lmp2|lmp\s*2|p217|p2)\b", cc)
        or "lmp2" in cc
        or any(kw in cn for kw in ("p217", "dallara", "lmp2", "oreca", "ligier js p2", "hpd arx-01"))
    ):
        return "LMP2"

    # 3. GT3 / GTD / LMGT3
    if (
        re.search(r"\b(gt3|gtd|lmgt3)\b", combined)
        or "gt3" in combined
        or "gtd" in combined
        or "lmgt3" in combined
        or any(
            kw in cn
            for kw in (
                "z06 gt3",
                "corvette z06",
                "mustang gt3",
                "296 gt3",
                "720s",
                "r8 lms",
                "huracan",
                "huracán",
                "amg gt3",
                "mercedes-amg",
                "vantage",
                "m4 gt3",
                "911 gt3",
                "nsx gt3",
                "488 gt3",
                "rc f",
                "lexus",
                "mp4-12c",
                "z4 gt3",
                "ford gt",
            )
        )
    ):
        return "GT3"

    # If the file provided an explicit unrecognized car class or car name, do NOT dump it into GT3
    if fallback_class is None or (cc and not any(tok in cc for tok in ("gt3", "gtd"))):
        return "OTHER"

    fb = (fallback_class or "GT3").strip().upper()
    return fb if fb in ("GT3", "LMP2", "GTP") else "OTHER"


def detect_imsa_class_counts(
    entries: list[RaceEntry], fallback_class: Optional[str] = "GT3"
) -> dict[str, int]:
    """Count entries per IMSA class ('GTP', 'LMP2', 'GT3'), excluding 'OTHER'."""
    has_any_class_info = any((e.car_class or "").strip() or (e.car_name or "").strip() for e in entries)
    eff_fallback = None if has_any_class_info else fallback_class
    counts: dict[str, int] = {"GTP": 0, "LMP2": 0, "GT3": 0}
    for e in entries:
        cls = classify_imsa_entry(e.car_class, e.car_name, fallback_class=eff_fallback)
        if cls in counts:
            counts[cls] += 1
    return {k: v for k, v in counts.items() if v > 0}


def split_entries_by_imsa_class(
    entries: list[RaceEntry],
    fallback_class: Optional[str] = "GT3",
    allowed_classes: Optional[tuple[str, ...]] = None,
) -> dict[str, list[RaceEntry]]:
    """Split entries into class buckets (excluding OTHER / disallowed classes) and densely re-rank Start/Finish within each class."""
    from dataclasses import replace as dc_replace

    target_order = tuple(allowed_classes) if allowed_classes else ("GTP", "LMP2", "GT3")
    has_any_class_info = any((e.car_class or "").strip() or (e.car_name or "").strip() for e in entries)
    eff_fallback = None if has_any_class_info else fallback_class
    buckets: dict[str, list[RaceEntry]] = {cls: [] for cls in target_order}
    for e in entries:
        cls = classify_imsa_entry(e.car_class, e.car_name, fallback_class=eff_fallback)
        if cls in buckets:
            buckets[cls].append(dc_replace(e))

    result: dict[str, list[RaceEntry]] = {}
    for cls in target_order:
        grp = buckets[cls]
        if not grp:
            continue
        with_fin = sorted(
            [e for e in grp if e.finish_pos is not None],
            key=lambda e: e.finish_pos or 9999,
        )
        for new_pos, e in enumerate(with_fin, start=1):
            e.finish_pos = new_pos
        with_start = sorted(
            [e for e in grp if e.start_pos is not None],
            key=lambda e: e.start_pos or 9999,
        )
        for new_pos, e in enumerate(with_start, start=1):
            e.start_pos = new_pos
        result[cls] = grp
    return result


def _norm_header(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.strip().lower())


def make_driver_key(cust_id: Optional[str], driver_name: str) -> str:
    """Generate a stable unique driver key (preferring iRacing Cust ID)."""
    if cust_id is not None:
        cleaned = str(cust_id).strip()
        if cleaned and cleaned not in ("0", "-1", "None", "null"):
            return f"id:{cleaned}"
    clean_name = re.sub(r"\s+", " ", (driver_name or "").strip()).lower()
    return f"name:{clean_name}"


def parse_lap_time(
    raw: Any, *, iracing_ten_thousandths: bool = False
) -> Optional[float]:
    """Parse a lap time from iRacing strings (MM:SS.mmm, HH:MM:SS.mmm, SS.mmm) or numeric values."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        if val <= 0:
            return None
        if iracing_ten_thousandths or val > 10000:
            val = val / 10000.0
        # Sanity bounds: lap/race time between 10s and 24h
        if val < 10.0 or val > 86400.0:
            return None
        return round(val, 4)

    text = str(raw).strip()
    if not text or text in ("-", "--", "0", "0.0", "0:00.000", "00:00.000", "-1", "N/A", "n/a", "None", "DNF", "DQ"):
        return None

    # Handle HH:MM:SS.mmm or MM:SS.mmm
    if ":" in text:
        parts = text.split(":")
        try:
            if len(parts) == 2:
                minutes = int(parts[0])
                seconds = float(parts[1])
                total = minutes * 60.0 + seconds
            elif len(parts) == 3:
                hours = int(parts[0])
                minutes = int(parts[1])
                seconds = float(parts[2])
                total = hours * 3600.0 + minutes * 60.0 + seconds
            else:
                return None
        except ValueError:
            return None
        if total <= 10.0 or total > 86400.0:
            return None
        return round(total, 4)

    # Plain numeric string
    try:
        val = float(text)
    except ValueError:
        return None
    if val <= 0:
        return None
    if iracing_ten_thousandths or val > 10000:
        val = val / 10000.0
    if val < 10.0 or val > 86400.0:
        return None
    return round(val, 4)


def format_lap_time(seconds: Optional[float]) -> str:
    """Format seconds as M:SS.mmm (or '--' if None)."""
    if seconds is None or seconds <= 0:
        return "--"
    mins = int(seconds // 60)
    rem = seconds - mins * 60
    if mins > 0:
        return f"{mins}:{rem:06.3f}"
    return f"{rem:.3f}s"


def _parse_int(raw: Any, default: Optional[int] = None) -> Optional[int]:
    if raw is None:
        return default
    if isinstance(raw, bool):
        return default
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        return int(raw)
    text = str(raw).strip()
    if not text or text in ("-", "--", "N/A", "None"):
        return default
    try:
        return int(float(text))
    except ValueError:
        return default


def _match_columns(headers: list[str]) -> dict[str, int]:
    """Map semantic field names to CSV column indices."""
    col_map: dict[str, int] = {}
    normed = [_norm_header(h) for h in headers]

    # Exact special-case for "Car #" vs "Car"
    for idx, raw_h in enumerate(headers):
        clean_raw = raw_h.strip().lower()
        if clean_raw in ("car #", "car#", "#", "car num", "car number"):
            col_map["car_number"] = idx
        elif clean_raw == "car":
            col_map["car_name"] = idx

    # Prefer "New iRating" over "Old iRating" if both exist
    for idx, nh in enumerate(normed):
        if nh == "newirating":
            col_map["irating"] = idx

    # Prefer class-relative positions if present alongside overall positions?
    # Keep overall Fin Pos / Start Pos first, and re-rank if class filter is applied.
    for field_name, aliases in COLUMN_ALIASES.items():
        if field_name in col_map:
            continue
        for idx, nh in enumerate(normed):
            if field_name == "car_number" and nh == "car":
                continue
            if nh in aliases:
                col_map[field_name] = idx
                break
    return col_map


def _find_csv_header_row(rows: list[list[str]]) -> tuple[int, dict[str, str]]:
    """Locate the driver-results header row in an iRacing CSV, extracting any metadata rows above it."""
    metadata: dict[str, str] = {}
    best_idx = 0
    best_score = -1

    for idx, row in enumerate(rows[:25]):
        non_empty = [c.strip() for c in row if c.strip()]
        if len(non_empty) < 3:
            continue
        col_map = _match_columns(row)
        score = len(col_map)
        # Strong bonus if it contains driver_name AND (finish_pos or qualify_time or avg_lap_time)
        if "driver_name" in col_map and (
            "finish_pos" in col_map
            or "avg_lap_time" in col_map
            or "qualify_time" in col_map
        ):
            score += 5
        if score > best_score:
            best_score = score
            best_idx = idx

    # Parse metadata rows above best_idx (iRacing puts paired header/value rows at top)
    if best_idx >= 2:
        for i in range(0, best_idx - 1):
            keys_row = rows[i]
            vals_row = rows[i + 1]
            # Check if keys_row looks like metadata labels ("Start Time", "Track", "Series", "Subsession ID")
            lower_keys = [k.strip().lower() for k in keys_row]
            if any(
                k in lower_keys
                for k in ("track", "start time", "series", "hosted session name", "subsession id")
            ):
                for k, v in zip(keys_row, vals_row):
                    if k.strip() and v.strip():
                        metadata[k.strip().lower()] = v.strip()
                break

    return best_idx, metadata


def parse_iracing_csv(
    content: str,
    filename: str = "",
    car_class_filter: Optional[str] = None,
) -> ParseResult:
    """Parse an iRacing CSV export (standard UI export, legacy export, or custom CSV)."""
    text = content.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if any(cell.strip() for cell in r)]
    if not rows:
        raise ValueError("CSV file is empty.")

    header_idx, metadata = _find_csv_header_row(rows)
    headers = rows[header_idx]
    col_map = _match_columns(headers)

    if "driver_name" not in col_map:
        raise ValueError(
            "Could not detect a driver name column (expected 'Name' or 'Driver')."
        )

    warnings: list[str] = []
    raw_entries: list[RaceEntry] = []

    for row_num, row in enumerate(rows[header_idx + 1 :], start=header_idx + 2):
        # Skip repeated header rows or footer notes
        if len(row) <= col_map["driver_name"]:
            continue
        driver_name = row[col_map["driver_name"]].strip()
        if not driver_name or _norm_header(driver_name) in ("name", "driver", "drivername"):
            continue

        def get_cell(field_name: str) -> str:
            idx = col_map.get(field_name)
            if idx is None or idx >= len(row):
                return ""
            return row[idx].strip()

        cust_id_raw = get_cell("cust_id")
        cust_id = cust_id_raw if cust_id_raw and cust_id_raw not in ("0", "-1") else None
        driver_key = make_driver_key(cust_id, driver_name)

        finish_pos = _parse_int(get_cell("finish_pos"))
        start_pos = _parse_int(get_cell("start_pos"))
        quali_time = parse_lap_time(get_cell("qualify_time"))
        avg_lap = parse_lap_time(get_cell("avg_lap_time"))
        best_lap = parse_lap_time(get_cell("best_lap_time"))
        laps_comp = _parse_int(get_cell("laps_completed"), 0) or 0
        incidents = _parse_int(get_cell("incidents"), 0) or 0
        irating = _parse_int(get_cell("irating"))
        car_name = get_cell("car_name")
        car_class = get_cell("car_class")
        car_number = get_cell("car_number")
        out_status = get_cell("out_status") or "Running"

        raw_entries.append(
            RaceEntry(
                driver_key=driver_key,
                driver_name=driver_name,
                cust_id=cust_id,
                car_name=car_name,
                car_class=car_class,
                car_number=car_number,
                start_pos=start_pos,
                finish_pos=finish_pos,
                qualify_time=quali_time,
                avg_lap_time=avg_lap,
                best_lap_time=best_lap,
                laps_completed=laps_comp,
                incidents=incidents,
                irating=irating,
                out_status=out_status,
            )
        )

    if not raw_entries:
        raise ValueError("No driver rows were found in the CSV file.")

    # Detect if this is a Qualifying-only export (no avg_lap_time and no laps/race positions, or only quali/best lap)
    has_avg = any(e.avg_lap_time is not None for e in raw_entries)
    has_quali = any(e.qualify_time is not None for e in raw_entries)
    has_best = any(e.best_lap_time is not None for e in raw_entries)
    is_quali_only = (not has_avg) and (has_quali or has_best) and (
        "avg_lap_time" not in col_map
    )
    if is_quali_only and not has_quali and has_best:
        for e in raw_entries:
            e.qualify_time = e.best_lap_time

    classes = sorted({e.car_class for e in raw_entries if e.car_class})
    detected_imsa = detect_imsa_class_counts(raw_entries)
    entries = _filter_and_rerank_class(raw_entries, car_class_filter)

    if not any(e.qualify_time is not None for e in entries) and not is_quali_only:
        warnings.append(
            "No qualifying times detected in this file. You can merge a separate Qualifying CSV later or rely on your Missing Qualifying setting."
        )

    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip() if filename else ""
    track_name = metadata.get("track", "")
    event_date = _normalize_date(metadata.get("start time", ""))
    event_name = (
        track_name
        or metadata.get("hosted session name")
        or metadata.get("series")
        or stem
        or "Imported Race"
    )
    subsession_id = metadata.get("subsession id")

    return ParseResult(
        source_format="csv",
        is_qualifying_only=is_quali_only,
        event_name=event_name,
        track_name=track_name,
        event_date=event_date,
        subsession_id=subsession_id,
        available_classes=classes,
        detected_imsa_classes=detected_imsa,
        entries=entries,
        warnings=warnings,
    )


def parse_iracing_json(
    content: str,
    filename: str = "",
    car_class_filter: Optional[str] = None,
) -> ParseResult:
    """Parse an iRacing Data API / UI JSON result export."""
    data = json.loads(content)
    # Some wrappers nest the payload under {"data": {...}}
    if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict):
        if "session_results" in data["data"]:
            data = data["data"]

    warnings: list[str] = []
    track_name = ""
    event_date = ""
    event_name = ""
    subsession_id: Optional[str] = None

    quali_times_by_key: dict[str, float] = {}
    quali_times_by_name: dict[str, float] = {}
    race_rows: list[dict[str, Any]] = []
    quali_rows: list[dict[str, Any]] = []

    if isinstance(data, dict):
        sub_id = data.get("subsession_id")
        if sub_id is not None:
            subsession_id = str(sub_id)

        track_obj = data.get("track")
        if isinstance(track_obj, dict):
            tname = track_obj.get("track_name", "")
            cfg = track_obj.get("config_name", "")
            track_name = f"{tname} - {cfg}" if (tname and cfg and cfg.lower() not in tname.lower()) else (tname or cfg)
        elif isinstance(track_obj, str):
            track_name = track_obj

        event_date = _normalize_date(
            str(data.get("start_time") or data.get("end_time") or "")
        )
        event_name = (
            track_name
            or data.get("session_name")
            or data.get("league_name")
            or data.get("series_name")
            or ""
        )

        if "session_results" in data and isinstance(data["session_results"], list):
            for simsession in data["session_results"]:
                stype = str(
                    simsession.get("simsession_type_name")
                    or simsession.get("simsession_name")
                    or ""
                ).lower()
                sresults = simsession.get("results") or []
                if "qual" in stype:
                    quali_rows.extend(_flatten_team_results(sresults))
                elif "race" in stype or simsession.get("simsession_number") == 0:
                    race_rows.extend(_flatten_team_results(sresults))
            # If no explicit race simsession found, fall back to last session_results entry
            if not race_rows and data["session_results"]:
                last_res = data["session_results"][-1].get("results") or []
                race_rows = _flatten_team_results(last_res)
        elif "results" in data and isinstance(data["results"], list):
            race_rows = _flatten_team_results(data["results"])
    elif isinstance(data, list):
        race_rows = _flatten_team_results(data)
    else:
        raise ValueError("Unsupported JSON structure for iRacing results.")

    # Extract qualifying times from separate Qualifying simsession if present
    for qr in quali_rows:
        cid = _extract_cust_id(qr)
        dname = str(qr.get("display_name") or qr.get("name") or "").strip()
        if not dname:
            continue
        qraw = qr.get("best_qual_lap_time")
        if qraw is None or (isinstance(qraw, (int, float)) and qraw <= 0):
            qraw = qr.get("best_lap_time")
        qtime = parse_lap_time(qraw, iracing_ten_thousandths=_looks_like_ten_thousandths(qraw))
        if qtime is not None:
            dkey = make_driver_key(cid, dname)
            if dkey not in quali_times_by_key or qtime < quali_times_by_key[dkey]:
                quali_times_by_key[dkey] = qtime
            nkey = dname.lower()
            if nkey not in quali_times_by_name or qtime < quali_times_by_name[nkey]:
                quali_times_by_name[nkey] = qtime

    is_quali_only = False
    target_rows = race_rows
    if not target_rows and quali_rows:
        target_rows = quali_rows
        is_quali_only = True

    if not target_rows:
        raise ValueError("No driver result entries found in the JSON file.")

    # Detect 0-indexed positions in iRacing JSON
    fin_vals = [
        _parse_int(r.get("finish_position"))
        for r in target_rows
        if r.get("finish_position") is not None
    ]
    start_vals = [
        _parse_int(r.get("starting_position"))
        for r in target_rows
        if r.get("starting_position") is not None
    ]
    fin_zero_based = bool(fin_vals) and min(v for v in fin_vals if v is not None) == 0
    start_zero_based = bool(start_vals) and min(v for v in start_vals if v is not None) == 0

    raw_entries: list[RaceEntry] = []
    for r in target_rows:
        dname = str(r.get("display_name") or r.get("name") or r.get("driver_name") or "").strip()
        if not dname:
            continue
        cid = _extract_cust_id(r)
        dkey = make_driver_key(cid, dname)

        fin_pos = _parse_int(r.get("finish_position"))
        if fin_pos is not None and fin_zero_based:
            fin_pos += 1
        start_pos = _parse_int(r.get("starting_position"))
        if start_pos is not None and start_zero_based:
            start_pos += 1

        qraw = r.get("best_qual_lap_time") or r.get("qualify_time")
        qtime = parse_lap_time(qraw, iracing_ten_thousandths=_looks_like_ten_thousandths(qraw))
        if qtime is None:
            qtime = quali_times_by_key.get(dkey) or quali_times_by_name.get(dname.lower())

        avg_raw = r.get("average_lap") if r.get("average_lap") is not None else r.get("avg_lap_time")
        avg_lap = parse_lap_time(avg_raw, iracing_ten_thousandths=_looks_like_ten_thousandths(avg_raw))

        best_raw = r.get("best_lap_time")
        best_lap = parse_lap_time(best_raw, iracing_ten_thousandths=_looks_like_ten_thousandths(best_raw))

        if is_quali_only and qtime is None and best_lap is not None:
            qtime = best_lap

        laps_comp = _parse_int(
            r.get("laps_complete") if r.get("laps_complete") is not None else r.get("laps_completed"),
            0,
        ) or 0
        incidents = _parse_int(r.get("incidents"), 0) or 0
        irating = _parse_int(
            r.get("newi_rating")
            if r.get("newi_rating") not in (None, -1)
            else r.get("oldi_rating")
        )
        if irating is not None and irating <= 0:
            irating = None

        car_name = str(r.get("car_name") or "")
        car_class = str(r.get("car_class_name") or r.get("car_class_short_name") or r.get("car_class") or "")
        car_number = str(r.get("livery", {}).get("car_number", "") if isinstance(r.get("livery"), dict) else r.get("car_number") or "")
        out_status = str(r.get("reason_out") or "Running")

        raw_entries.append(
            RaceEntry(
                driver_key=dkey,
                driver_name=dname,
                cust_id=cid,
                car_name=car_name,
                car_class=car_class,
                car_number=car_number,
                start_pos=start_pos,
                finish_pos=fin_pos,
                qualify_time=qtime,
                avg_lap_time=avg_lap,
                best_lap_time=best_lap,
                laps_completed=laps_comp,
                incidents=incidents,
                irating=irating,
                out_status=out_status,
            )
        )

    classes = sorted({e.car_class for e in raw_entries if e.car_class})
    detected_imsa = detect_imsa_class_counts(raw_entries)
    entries = _filter_and_rerank_class(raw_entries, car_class_filter)

    if not event_name:
        stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip() if filename else ""
        event_name = track_name or stem or "Imported JSON Race"

    if not any(e.qualify_time is not None for e in entries) and not is_quali_only:
        warnings.append(
            "No qualifying times found in this JSON export. You can merge a Qualifying file later or adjust the Missing Qualifying strategy."
        )

    return ParseResult(
        source_format="json",
        is_qualifying_only=is_quali_only,
        event_name=event_name,
        track_name=track_name,
        event_date=event_date,
        subsession_id=subsession_id,
        available_classes=classes,
        detected_imsa_classes=detected_imsa,
        entries=entries,
        warnings=warnings,
    )


def detect_and_parse_file(
    file_path: str | Path, car_class_filter: Optional[str] = None
) -> ParseResult:
    """Read a CSV or JSON file from disk and parse it."""
    path = Path(file_path)
    content = path.read_text(encoding="utf-8-sig", errors="replace")
    return detect_and_parse_content(content, path.name, car_class_filter)


def detect_and_parse_content(
    content: str,
    filename: str = "",
    car_class_filter: Optional[str] = None,
) -> ParseResult:
    """Auto-detect CSV vs JSON from filename or content and parse it."""
    stripped = content.lstrip("\ufeff").strip()
    is_json = filename.lower().endswith(".json") or stripped.startswith("{") or stripped.startswith("[")
    if is_json:
        return parse_iracing_json(content, filename=filename, car_class_filter=car_class_filter)
    return parse_iracing_csv(content, filename=filename, car_class_filter=car_class_filter)


def _extract_cust_id(row: dict[str, Any]) -> Optional[str]:
    cid = row.get("cust_id")
    if cid is None:
        return None
    s = str(cid).strip()
    if not s or s in ("0", "-1"):
        return None
    return s


def _looks_like_ten_thousandths(raw: Any) -> bool:
    if isinstance(raw, int) and raw > 10000:
        return True
    return False


def _flatten_team_results(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expand team-event JSON entries that embed individual `driver_results`."""
    flattened: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("driver_results"), list) and row["driver_results"]:
            for drv in row["driver_results"]:
                merged = dict(row)
                merged.update(drv)
                merged.pop("driver_results", None)
                flattened.append(merged)
        elif isinstance(row, dict):
            flattened.append(row)
    return flattened


def _filter_and_rerank_class(
    entries: list[RaceEntry], car_class_filter: Optional[str]
) -> list[RaceEntry]:
    """Filter entries to one car class (if requested) and re-rank Start/Finish positions within class."""
    if not car_class_filter or car_class_filter in ("__all__", "__auto_imsa__"):
        return entries

    if car_class_filter in ("__imsa_GT3__", "__imsa_LMP2__", "__imsa_GTP__"):
        target = car_class_filter.replace("__imsa_", "").replace("__", "")
        filtered = [e for e in entries if classify_imsa_entry(e.car_class, e.car_name) == target]
    else:
        filtered = [e for e in entries if e.car_class == car_class_filter]
    if not filtered:
        return entries

    # Re-rank finish_pos and start_pos densely 1..N within the filtered class
    with_fin = sorted(
        [e for e in filtered if e.finish_pos is not None],
        key=lambda e: e.finish_pos or 9999,
    )
    for new_pos, e in enumerate(with_fin, start=1):
        e.finish_pos = new_pos

    with_start = sorted(
        [e for e in filtered if e.start_pos is not None],
        key=lambda e: e.start_pos or 9999,
    )
    for new_pos, e in enumerate(with_start, start=1):
        e.start_pos = new_pos

    return filtered


def _normalize_date(raw: str) -> str:
    text = raw.strip()
    if not text:
        return ""
    # Extract YYYY-MM-DD if ISO timestamp
    m = re.match(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        return m.group(1)
    return text[:16]
