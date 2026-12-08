"""Data models and default configuration for GridBalance."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


@dataclass
class ScoringConfig:
    """Editable weights, scoring parameters, history rules, and moving goalpost settings."""

    # Main category weights (normalized automatically if they don't sum to 100)
    weight_qualifying: float = 25.0
    weight_finishing: float = 40.0
    weight_racecraft: float = 25.0
    weight_irating: float = 10.0

    # Finishing sub-weights (sum normalized internally)
    subweight_race_pace: float = 65.0
    subweight_finish_pos: float = 35.0

    # Racecraft sub-weights (sum normalized internally)
    subweight_incidents: float = 55.0
    subweight_pos_delta: float = 30.0
    subweight_completion: float = 15.0

    # Normalization & pace ceilings (% off reference time that yields floor 50 points)
    quali_pace_ceiling_pct: float = 4.0
    race_pace_ceiling_pct: float = 4.5
    pace_reference_mode: str = "pole"  # "pole" | "top3_avg"

    # Missing qualifying time strategy:
    # "reweight" (redistribute quali weight to finishing & racecraft),
    # "best_lap_proxy" (use fastest race lap),
    # "penalty" (assign floor 50 pts)
    missing_quali_mode: str = "reweight"

    # Incident rate ceiling (incidents per lap that yields floor 50 cleanliness pts)
    # Default 0.50 = 10x in a 20-lap race -> 50 pts
    max_incidents_per_lap: float = 0.50

    # iRating normalization settings
    # "fixed_range" scales linearly from irating_floor (50 pts) to irating_ceiling (100 pts)
    # "field_relative" scales linearly from session min iRating (50 pts) to session max/top3 iRating (100 pts)
    irating_mode: str = "fixed_range"  # "fixed_range" | "field_relative"
    irating_floor: int = 1000
    irating_ceiling: int = 4500

    # Minimum completion ratio for a driver's avg lap to set the session's pace reference
    min_completion_for_pace_ref: float = 0.75

    # Multi-race history aggregation
    history_mode: str = "all"  # "all" | "rolling" | "recency_weighted"
    rolling_window: int = 5
    recency_decay: float = 0.85  # weight multiplier per older race (0.5..1.0)
    drop_worst_races: int = 0  # 0, 1, or 2
    min_races_for_goalpost: int = 1

    # Moving Goalpost configuration
    goalpost_mode: str = "percentile"  # "percentile" | "stddev" | "natural_gap" | "manual"
    pro_percentile_pct: float = 40.0  # Top X% of eligible drivers -> Top Tier (e.g. GTD Pro / LMGT3 Pro / Pro)
    pro_am_percentile_pct: float = 35.0  # Next Y% -> Middle Tier (Pro-Am) when using 3-tier split
    stddev_offset: float = 0.15  # Mean + k * StdDev -> Upper Tier threshold
    stddev_offset_lower: float = -0.50  # Mean + k_low * StdDev -> Lower Tier threshold (3-tier)
    manual_cutoff: float = 80.0  # Fixed upper score cutoff when mode == "manual"
    manual_cutoff_lower: float = 70.0  # Fixed lower score cutoff when mode == "manual" (3-tier)
    bubble_margin: float = 2.5  # ±points around goalpost flagged as "On Bubble"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScoringConfig":
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)


@dataclass
class PreseasonConfig:
    """Editable Pace + iRating weights and Moving Goalpost settings for Pre-Season Testing."""

    # Main category weights (auto-normalized to 100%)
    weight_pace: float = 70.0
    weight_irating: float = 30.0

    # Pace calculation settings
    pace_metric: str = "best_lap"  # "best_lap" | "avg_lap" | "blended"
    pace_ceiling_pct: float = 4.0
    pace_reference_mode: str = "pole"  # "pole" | "top3_avg"

    # iRating normalization
    irating_mode: str = "fixed_range"  # "fixed_range" | "field_relative"
    irating_floor: int = 1000
    irating_ceiling: int = 4500

    # Multi-session testing history
    history_mode: str = "all"  # "all" | "rolling" | "best_session"
    rolling_window: int = 5
    drop_worst_sessions: int = 0
    min_sessions_for_goalpost: int = 1

    # Moving Goalpost configuration
    goalpost_mode: str = "percentile"  # "percentile" | "stddev" | "natural_gap" | "manual"
    pro_percentile_pct: float = 40.0
    pro_am_percentile_pct: float = 35.0
    stddev_offset: float = 0.15
    stddev_offset_lower: float = -0.50
    manual_cutoff: float = 80.0
    manual_cutoff_lower: float = 70.0
    bubble_margin: float = 2.5

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PreseasonConfig":
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)


@dataclass
class RaceEntry:
    """Single driver's telemetry & result row in one race session."""

    driver_key: str  # Stable key: str(cust_id) if available else normalized lowercase name
    driver_name: str
    cust_id: Optional[str] = None
    car_name: str = ""
    car_class: str = ""
    car_number: str = ""
    start_pos: Optional[int] = None
    finish_pos: Optional[int] = None
    qualify_time: Optional[float] = None  # seconds
    avg_lap_time: Optional[float] = None  # seconds
    best_lap_time: Optional[float] = None  # seconds
    laps_completed: int = 0
    incidents: int = 0
    irating: Optional[int] = None
    out_status: str = "Running"
    id: Optional[int] = None
    session_id: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SERIES_CLASSES: tuple[str, ...] = ("GT3", "LMP2", "GTP")


def normalize_series_class(value: Optional[str]) -> str:
    val = (value or "GT3").strip().upper()
    return val if val in SERIES_CLASSES else "GT3"


@dataclass
class RaceSession:
    """One imported race event inside a season."""

    id: Optional[int]
    season_name: str
    round_number: int
    event_name: str
    track_name: str
    event_date: str
    subsession_id: Optional[str] = None
    source_format: str = "csv"
    notes: str = ""
    included: bool = True
    session_type: str = "race"  # "race" | "preseason"
    series_class: str = "GT3"  # "GT3" | "LMP2" | "GTP"
    entries: list[RaceEntry] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["entry_count"] = len(self.entries)
        return d


@dataclass
class DriverProfile:
    """Persistent driver metadata, manual league placement, active status, and optional steward override."""

    driver_key: str
    driver_name: str
    cust_id: Optional[str] = None
    current_league_class: Optional[str] = None  # None (Unassigned) | series tier name (e.g. "GTD Pro", "Pro-Am", "LMGT3 Am")
    locked_class: Optional[str] = None  # None | series tier name
    steward_adjustment: float = 0.0  # Optional +/- point tweak by stewards
    steward_notes: str = ""
    active: bool = True  # Inactive drivers are excluded from scoring & goalpost distribution

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
