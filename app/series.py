"""Series and class definitions for GridBalance."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

DEFAULT_SERIES_ID: str = "imsa"


def _tier_style(idx: int, total: int, series_id: str = "imsa") -> dict[str, str]:
    """Return consistent visual styling metadata for a tier index (0 = highest) per series."""
    sid = (series_id or "imsa").lower()
    if sid == "gtwc" and total == 3:
        if idx == 0:  # Pro -> Gold
            return {
                "role": "top",
                "css_key": "pro",
                "color": "#eab308",
                "text_color": "#fde047",
                "soft_bg": "rgba(234, 179, 8, 0.18)",
                "border": "rgba(234, 179, 8, 0.52)",
            }
        if idx == 1:  # Pro-Am -> Silver
            return {
                "role": "mid",
                "css_key": "mid",
                "color": "#cbd5e1",
                "text_color": "#f1f5f9",
                "soft_bg": "rgba(203, 213, 225, 0.16)",
                "border": "rgba(203, 213, 225, 0.48)",
            }
        return {  # Am -> Bronze
            "role": "bottom",
            "css_key": "gtd",
            "color": "#cd7f32",
            "text_color": "#f0b37e",
            "soft_bg": "rgba(205, 127, 50, 0.20)",
            "border": "rgba(205, 127, 50, 0.52)",
        }
    if sid == "wec":
        if idx == 0:  # LMGT3 Pro -> Orange
            return {
                "role": "top",
                "css_key": "pro",
                "color": "#f97316",
                "text_color": "#fdba74",
                "soft_bg": "rgba(249, 115, 22, 0.18)",
                "border": "rgba(249, 115, 22, 0.50)",
            }
        return {  # LMGT3 Am -> Green
            "role": "bottom",
            "css_key": "gtd",
            "color": "#10b981",
            "text_color": "#6ee7b7",
            "soft_bg": "rgba(16, 185, 129, 0.16)",
            "border": "rgba(16, 185, 129, 0.45)",
        }
    # Default / IMSA: Top (Red), Mid (Blue), Bottom (Green)
    if total == 3:
        if idx == 0:
            return {
                "role": "top",
                "css_key": "pro",
                "color": "#ef4444",
                "text_color": "#f87171",
                "soft_bg": "rgba(239, 68, 68, 0.16)",
                "border": "rgba(239, 68, 68, 0.45)",
            }
        if idx == 1:
            return {
                "role": "mid",
                "css_key": "mid",
                "color": "#3b82f6",
                "text_color": "#60a5fa",
                "soft_bg": "rgba(59, 130, 246, 0.16)",
                "border": "rgba(59, 130, 246, 0.45)",
            }
        return {
            "role": "bottom",
            "css_key": "gtd",
            "color": "#10b981",
            "text_color": "#34d399",
            "soft_bg": "rgba(16, 185, 129, 0.15)",
            "border": "rgba(16, 185, 129, 0.42)",
        }
    if idx == 0:
        return {
            "role": "top",
            "css_key": "pro",
            "color": "#ef4444",
            "text_color": "#f87171",
            "soft_bg": "rgba(239, 68, 68, 0.16)",
            "border": "rgba(239, 68, 68, 0.45)",
        }
    return {
        "role": "bottom",
        "css_key": "gtd",
        "color": "#10b981",
        "text_color": "#34d399",
        "soft_bg": "rgba(16, 185, 129, 0.15)",
        "border": "rgba(16, 185, 129, 0.42)",
    }


@dataclass(frozen=True)
class SeriesClassDef:
    """Configuration of one car class inside a racing series."""

    id: str  # Canonical DB/class key: "GT3", "LMP2", "GTP"
    display_name: str  # Tab label: "GT3", "LMP2", "GTP"
    short_label: str  # Subtitle: "GTD Pro / GTD", "LMGT3 Pro / Am", "Pro / Pro-Am / Am", etc.
    tiers: tuple[str, ...] = ()  # Ordered highest -> lowest; empty means Rack & Stack
    accent: str = "#10b981"
    has_preseason: bool = False

    @property
    def has_benchmark(self) -> bool:
        return len(self.tiers) >= 2

    @property
    def tier_count(self) -> int:
        return len(self.tiers)

    def tier_meta(self, series_id: str = "imsa") -> list[dict[str, Any]]:
        total = len(self.tiers)
        out: list[dict[str, Any]] = []
        for idx, name in enumerate(self.tiers):
            style = _tier_style(idx, total, series_id=series_id)
            out.append(
                {
                    "index": idx,
                    "name": name,
                    "short_name": name,
                    **style,
                }
            )
        return out

    def to_dict(self, series_id: str = "imsa") -> dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "short_label": self.short_label,
            "tiers": list(self.tiers),
            "tier_count": self.tier_count,
            "has_benchmark": self.has_benchmark,
            "tier_meta": self.tier_meta(series_id=series_id),
            "accent": self.accent,
            "has_preseason": self.has_preseason,
        }


@dataclass(frozen=True)
class SeriesDef:
    """Configuration of one selectable racing series with isolated database tables."""

    id: str
    name: str
    short_name: str
    full_title: str
    table_prefix: str
    accent: str
    default_class: str
    classes: tuple[SeriesClassDef, ...]
    allowed_import_classes: tuple[str, ...]

    def class_ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.classes)

    def get_class(self, class_id: Optional[str]) -> SeriesClassDef:
        key = (class_id or self.default_class).strip().upper()
        for c in self.classes:
            if c.id == key:
                return c
        return self.classes[0]

    def preseason_class(self) -> SeriesClassDef:
        for c in self.classes:
            if c.has_preseason:
                return c
        return self.classes[0]

    def to_dict(self) -> dict[str, Any]:
        ps_cls = self.preseason_class()
        return {
            "id": self.id,
            "name": self.name,
            "short_name": self.short_name,
            "full_title": self.full_title,
            "table_prefix": self.table_prefix,
            "accent": self.accent,
            "default_class": self.default_class,
            "classes": [c.to_dict(series_id=self.id) for c in self.classes],
            "class_ids": list(self.class_ids()),
            "allowed_import_classes": list(self.allowed_import_classes),
            "preseason_class_id": ps_cls.id,
            "preseason_tiers": list(ps_cls.tiers),
            "preseason_tier_meta": ps_cls.tier_meta(series_id=self.id),
        }


SERIES_ORDER: tuple[str, ...] = ("imsa", "wec", "gtwc")

SERIES_REGISTRY: dict[str, SeriesDef] = {
    "imsa": SeriesDef(
        id="imsa",
        name="IMSA",
        short_name="IMSA",
        full_title="IMSA SportsCar",
        table_prefix="imsa",
        accent="#f59e0b",
        default_class="GT3",
        classes=(
            SeriesClassDef(
                id="GT3",
                display_name="GTD / GTD Pro",
                short_label="GTD Pro / GTD",
                tiers=("GTD Pro", "GTD"),
                accent="#10b981",
                has_preseason=True,
            ),
            SeriesClassDef(
                id="LMP2",
                display_name="LMP2",
                short_label="LMP2",
                tiers=(),
                accent="#3b82f6",
                has_preseason=False,
            ),
            SeriesClassDef(
                id="GTP",
                display_name="GTP",
                short_label="GTP",
                tiers=(),
                accent="#f8fafc",
                has_preseason=False,
            ),
        ),
        allowed_import_classes=("GTP", "LMP2", "GT3"),
    ),
    "wec": SeriesDef(
        id="wec",
        name="WEC",
        short_name="WEC",
        full_title="World Endurance Championship",
        table_prefix="wec",
        accent="#f97316",
        default_class="GT3",
        classes=(
            SeriesClassDef(
                id="GT3",
                display_name="GT3",
                short_label="LMGT3 Pro / LMGT3 Am",
                tiers=("LMGT3 Pro", "LMGT3 Am"),
                accent="#f97316",
                has_preseason=True,
            ),
            SeriesClassDef(
                id="GTP",
                display_name="GTP",
                short_label="GTP / Hypercar",
                tiers=(),
                accent="#ef4444",
                has_preseason=False,
            ),
        ),
        allowed_import_classes=("GTP", "GT3"),
    ),
    "gtwc": SeriesDef(
        id="gtwc",
        name="GT World Challenge",
        short_name="GTWC",
        full_title="GT World Challenge",
        table_prefix="gtwc",
        accent="#eab308",
        default_class="GT3",
        classes=(
            SeriesClassDef(
                id="GT3",
                display_name="GT3",
                short_label="Pro / Pro-Am / Am",
                tiers=("Pro", "Pro-Am", "Am"),
                accent="#eab308",
                has_preseason=True,
            ),
        ),
        allowed_import_classes=("GT3",),
    ),
}


def normalize_series_id(series_id: Optional[str]) -> str:
    key = (series_id or DEFAULT_SERIES_ID).strip().lower()
    return key if key in SERIES_REGISTRY else DEFAULT_SERIES_ID


def get_series(series_id: Optional[str]) -> SeriesDef:
    return SERIES_REGISTRY[normalize_series_id(series_id)]


def list_series_defs() -> list[SeriesDef]:
    return [SERIES_REGISTRY[sid] for sid in SERIES_ORDER]


def normalize_class_for_series(
    series_id: Optional[str], series_class: Optional[str]
) -> str:
    sdef = get_series(series_id)
    return sdef.get_class(series_class).id


def get_class_def(
    series_id: Optional[str], series_class: Optional[str]
) -> SeriesClassDef:
    return get_series(series_id).get_class(series_class)


def get_tiers_for(
    series_id: Optional[str], series_class: Optional[str]
) -> tuple[str, ...]:
    return get_class_def(series_id, series_class).tiers


def validate_tier_value(
    value: Optional[str],
    series_id: Optional[str] = DEFAULT_SERIES_ID,
    series_class: Optional[str] = None,
) -> Optional[str]:
    """Validate a league/locked tier string against the active series & class."""
    if not value:
        return None
    clean = str(value).strip()
    tiers = get_tiers_for(series_id, series_class)
    if not tiers:
        return None
    for t in tiers:
        if clean.lower() == t.lower():
            return t
    return None


def tier_rank_index(tier: Optional[str], tiers: tuple[str, ...]) -> Optional[int]:
    """Return 0 for top tier, 1 for next, etc. Lower index = higher tier."""
    if not tier or not tiers:
        return None
    low = tier.strip().lower()
    for idx, t in enumerate(tiers):
        if low == t.lower():
            return idx
    return None


def compare_tiers(
    old_tier: Optional[str],
    new_tier: Optional[str],
    tiers: tuple[str, ...],
) -> str:
    """Compare two tiers within an ordered tier tuple -> 'promoted', 'relegated', 'stable', or 'unknown'."""
    oi = tier_rank_index(old_tier, tiers)
    ni = tier_rank_index(new_tier, tiers)
    if oi is None or ni is None:
        return "unknown"
    if ni < oi:
        return "promoted"
    if ni > oi:
        return "relegated"
    return "stable"


def default_goalpost_overrides(tiers: tuple[str, ...]) -> dict[str, Any]:
    """Sensible default goalpost settings depending on 2-tier vs 3-tier benchmark split."""
    if len(tiers) == 3:
        return {
            "pro_percentile_pct": 33.0,
            "pro_am_percentile_pct": 34.0,
            "stddev_offset": 0.50,
            "stddev_offset_lower": -0.50,
            "manual_cutoff": 84.0,
            "manual_cutoff_lower": 72.0,
        }
    return {
        "pro_percentile_pct": 40.0,
        "pro_am_percentile_pct": 35.0,
        "stddev_offset": 0.15,
        "stddev_offset_lower": -0.50,
        "manual_cutoff": 80.0,
        "manual_cutoff_lower": 70.0,
    }
