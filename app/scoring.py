"""Scoring engine and Moving Goalpost calculator for GridBalance."""

from __future__ import annotations

import math
import statistics
from typing import Any, Optional, Sequence

from app.models import (
    DriverProfile,
    PreseasonConfig,
    RaceEntry,
    RaceSession,
    ScoringConfig,
)
from app.series import compare_tiers

DEFAULT_TIERS: tuple[str, ...] = ("GTD Pro", "GTD")


SCORE_FLOOR: float = 50.0
SCORE_CEILING: float = 100.0


def _clamp(val: float, low: float = SCORE_FLOOR, high: float = SCORE_CEILING) -> float:
    return max(low, min(high, val))


def _clamp_raw(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, val))


def _scale_score(raw_0_to_100: float) -> float:
    """Map a normalized 0..100 performance score linearly onto [SCORE_FLOOR, SCORE_CEILING] (50..100)."""
    clamped = _clamp_raw(raw_0_to_100, 0.0, 100.0)
    return SCORE_FLOOR + (SCORE_CEILING - SCORE_FLOOR) * (clamped / 100.0)


def _reference_time(times: list[float], mode: str) -> Optional[float]:
    valid = sorted(t for t in times if t is not None and t > 0)
    if not valid:
        return None
    if mode == "top3_avg" and len(valid) >= 3:
        return sum(valid[:3]) / 3.0
    return valid[0]


def score_session(
    session: RaceSession,
    config: ScoringConfig,
    inactive_keys: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Compute per-driver Qualifying, Finishing, Racecraft, iRating, and Total scores for one race session."""
    excluded = inactive_keys or set()
    entries = [e for e in session.entries if e.driver_key not in excluded]
    if not entries:
        return {
            "session_id": session.id,
            "round_number": session.round_number,
            "event_name": session.event_name,
            "track_name": session.track_name,
            "event_date": session.event_date,
            "quali_ref_time": None,
            "race_pace_ref_time": None,
            "max_laps": 0,
            "field_size": 0,
            "driver_scores": {},
        }

    # If inactive drivers were filtered out, densely re-rank active drivers' start & finish positions
    # without mutating the underlying RaceEntry objects.
    eff_fin_pos: dict[str, int] = {}
    eff_start_pos: dict[str, int] = {}
    if excluded and len(entries) != len(session.entries):
        with_fin = sorted(
            [e for e in entries if e.finish_pos is not None],
            key=lambda e: e.finish_pos or 9999,
        )
        for new_p, e in enumerate(with_fin, start=1):
            eff_fin_pos[e.driver_key] = new_p
        with_start = sorted(
            [e for e in entries if e.start_pos is not None],
            key=lambda e: e.start_pos or 9999,
        )
        for new_p, e in enumerate(with_start, start=1):
            eff_start_pos[e.driver_key] = new_p

    field_size = len(entries)
    max_laps = max((e.laps_completed for e in entries), default=0)

    # Qualifying reference time
    quali_times = [e.qualify_time for e in entries if e.qualify_time is not None]
    quali_ref = _reference_time(quali_times, config.pace_reference_mode)

    # Best-lap fallback reference (used if missing_quali_mode == "best_lap_proxy" and no quali_ref)
    best_laps = [e.best_lap_time for e in entries if e.best_lap_time is not None]
    best_lap_ref = _reference_time(best_laps, config.pace_reference_mode)

    # Race pace reference time (prefer drivers who completed >= min_completion_for_pace_ref of leader laps)
    min_ref_laps = max(1, int(math.floor(max_laps * config.min_completion_for_pace_ref))) if max_laps > 0 else 0
    eligible_avg_laps = [
        e.avg_lap_time
        for e in entries
        if e.avg_lap_time is not None and e.laps_completed >= min_ref_laps
    ]
    if not eligible_avg_laps:
        eligible_avg_laps = [e.avg_lap_time for e in entries if e.avg_lap_time is not None]
    race_pace_ref = _reference_time(eligible_avg_laps, config.pace_reference_mode)
    if race_pace_ref is None:
        race_pace_ref = best_lap_ref

    # Field iRating bounds (used when irating_mode == "field_relative")
    valid_iratings = sorted(
        e.irating for e in entries if e.irating is not None and e.irating > 0
    )
    field_ir_min = float(valid_iratings[0]) if valid_iratings else float(config.irating_floor)
    if len(valid_iratings) >= 3 and config.pace_reference_mode == "top3_avg":
        field_ir_max = sum(valid_iratings[-3:]) / 3.0
    elif valid_iratings:
        field_ir_max = float(valid_iratings[-1])
    else:
        field_ir_max = float(config.irating_ceiling)

    # Normalize sub-weights
    fin_sub_total = max(config.subweight_race_pace + config.subweight_finish_pos, 1e-6)
    sw_pace = config.subweight_race_pace / fin_sub_total
    sw_pos = config.subweight_finish_pos / fin_sub_total

    rc_sub_total = max(
        config.subweight_incidents + config.subweight_pos_delta + config.subweight_completion,
        1e-6,
    )
    sw_inc = config.subweight_incidents / rc_sub_total
    sw_delta = config.subweight_pos_delta / rc_sub_total
    sw_comp = config.subweight_completion / rc_sub_total

    driver_scores: dict[str, dict[str, Any]] = {}

    for idx, entry in enumerate(entries):
        # ── 1. Qualifying Score ───────────────────────────────────────────────
        quali_deficit_pct: Optional[float] = None
        quali_score: Optional[float] = None
        quali_note = "recorded"

        if entry.qualify_time is not None and quali_ref is not None:
            quali_deficit_pct = ((entry.qualify_time - quali_ref) / quali_ref) * 100.0
            eff_deficit = max(0.0, quali_deficit_pct)
            quali_score = _scale_score(
                100.0 * (1.0 - eff_deficit / max(config.quali_pace_ceiling_pct, 0.1))
            )
        else:
            if config.missing_quali_mode == "best_lap_proxy" and entry.best_lap_time is not None:
                ref = quali_ref or best_lap_ref
                if ref is not None:
                    quali_deficit_pct = ((entry.best_lap_time - ref) / ref) * 100.0
                    eff_deficit = max(0.0, quali_deficit_pct)
                    quali_score = _scale_score(
                        100.0 * (1.0 - eff_deficit / max(config.quali_pace_ceiling_pct, 0.1))
                    )
                    quali_note = "best_lap_proxy"
            elif config.missing_quali_mode == "penalty":
                quali_score = SCORE_FLOOR
                quali_note = "missing_penalty"
            else:
                quali_score = None
                quali_note = "reweighted"

        # ── 2. Finishing Score (Race Pace + Finishing Position) ───────────────
        pace_time = entry.avg_lap_time if entry.avg_lap_time is not None else entry.best_lap_time
        race_pace_deficit_pct: Optional[float] = None
        race_pace_score: Optional[float] = None

        completion_ratio = (
            min(1.0, entry.laps_completed / max_laps) if max_laps > 0 else 1.0
        )

        if pace_time is not None and race_pace_ref is not None:
            race_pace_deficit_pct = ((pace_time - race_pace_ref) / race_pace_ref) * 100.0
            eff_rdef = max(0.0, race_pace_deficit_pct)
            raw_pace = _clamp_raw(
                100.0 * (1.0 - eff_rdef / max(config.race_pace_ceiling_pct, 0.1))
            )
            # Guard against early DNF with 1-2 clean laps getting an inflated pace score
            if max_laps > 0 and completion_ratio < 0.50:
                dnf_scale = 0.50 + 0.50 * (completion_ratio / 0.50)
                raw_pace *= dnf_scale
            race_pace_score = _scale_score(raw_pace)

        fin_pos = eff_fin_pos.get(
            entry.driver_key,
            entry.finish_pos if entry.finish_pos is not None else (idx + 1),
        )
        if field_size > 1:
            finish_pos_score = _scale_score(
                ((field_size - fin_pos) / (field_size - 1)) * 100.0
            )
        else:
            finish_pos_score = SCORE_CEILING

        if race_pace_score is not None:
            finishing_score = _clamp(sw_pace * race_pace_score + sw_pos * finish_pos_score)
        else:
            finishing_score = finish_pos_score

        # ── 3. Racecraft Score (Incidents + Positions Gained + Completion) ────
        eff_laps = max(entry.laps_completed, 1)
        inc_per_lap = entry.incidents / eff_laps
        incidents_score = _scale_score(
            100.0 * (1.0 - inc_per_lap / max(config.max_incidents_per_lap, 0.01))
        )

        start_pos = eff_start_pos.get(
            entry.driver_key,
            entry.start_pos if entry.start_pos is not None else fin_pos,
        )
        pos_delta = start_pos - fin_pos  # Positive = gained positions
        delta_scale = max(field_size * 0.45, 4.0)
        raw_delta_score = 65.0 + (pos_delta / delta_scale) * 35.0
        # Front-runner fairness: starting & finishing in Top 3 without losing spots
        if start_pos <= 3 and fin_pos <= 3 and pos_delta >= 0:
            leader_bonus = (4 - fin_pos) * 7.0  # P1: +21, P2: +14, P3: +7
            raw_delta_score += leader_bonus
        pos_delta_score = _scale_score(raw_delta_score)

        # Completion + lap-to-lap pace consistency
        base_completion = completion_ratio * 100.0
        if (
            entry.avg_lap_time is not None
            and entry.best_lap_time is not None
            and entry.best_lap_time > 0
            and completion_ratio >= 0.75
        ):
            spread_pct = max(
                0.0,
                ((entry.avg_lap_time - entry.best_lap_time) / entry.best_lap_time) * 100.0,
            )
            consistency_score = _clamp_raw(100.0 * (1.0 - spread_pct / 5.0))
            raw_completion = _clamp_raw(0.70 * base_completion + 0.30 * consistency_score)
        else:
            raw_completion = _clamp_raw(base_completion)
        completion_score = _scale_score(raw_completion)

        racecraft_score = _clamp(
            sw_inc * incidents_score
            + sw_delta * pos_delta_score
            + sw_comp * completion_score
        )

        # ── 4. iRating Score (50–100) ─────────────────────────────────────────
        irating_score: Optional[float] = None
        if entry.irating is not None and entry.irating > 0:
            if config.irating_mode == "field_relative":
                span = field_ir_max - field_ir_min
                if span > 0:
                    irating_score = _scale_score(((entry.irating - field_ir_min) / span) * 100.0)
                else:
                    irating_score = SCORE_CEILING
            else:
                ir_floor = float(config.irating_floor)
                ir_ceil = max(float(config.irating_ceiling), ir_floor + 100.0)
                irating_score = _scale_score(
                    ((entry.irating - ir_floor) / (ir_ceil - ir_floor)) * 100.0
                )

        # ── 5. Combined Race Score ────────────────────────────────────────────
        weighted_parts: list[tuple[float, float]] = []
        if quali_score is not None and config.weight_qualifying > 0:
            weighted_parts.append((config.weight_qualifying, quali_score))
        if config.weight_finishing > 0:
            weighted_parts.append((config.weight_finishing, finishing_score))
        if config.weight_racecraft > 0:
            weighted_parts.append((config.weight_racecraft, racecraft_score))
        if irating_score is not None and config.weight_irating > 0:
            weighted_parts.append((config.weight_irating, irating_score))

        total_weight = sum(w for w, _ in weighted_parts)
        if total_weight > 0:
            race_total = sum(w * s for w, s in weighted_parts) / total_weight
        else:
            race_total = finishing_score

        driver_scores[entry.driver_key] = {
            "entry_id": entry.id,
            "session_id": session.id,
            "round_number": session.round_number,
            "event_name": session.event_name,
            "track_name": session.track_name,
            "event_date": session.event_date,
            "driver_key": entry.driver_key,
            "driver_name": entry.driver_name,
            "cust_id": entry.cust_id,
            "car_name": entry.car_name,
            "car_class": entry.car_class,
            "start_pos": start_pos,
            "finish_pos": fin_pos,
            "pos_delta": pos_delta,
            "qualify_time": entry.qualify_time,
            "avg_lap_time": entry.avg_lap_time,
            "best_lap_time": entry.best_lap_time,
            "laps_completed": entry.laps_completed,
            "max_laps": max_laps,
            "incidents": entry.incidents,
            "inc_per_lap": round(inc_per_lap, 4),
            "irating": entry.irating,
            "quali_deficit_pct": round(quali_deficit_pct, 3) if quali_deficit_pct is not None else None,
            "race_pace_deficit_pct": round(race_pace_deficit_pct, 3) if race_pace_deficit_pct is not None else None,
            "quali_score": round(quali_score, 2) if quali_score is not None else None,
            "quali_note": quali_note,
            "race_pace_score": round(race_pace_score, 2) if race_pace_score is not None else None,
            "finish_pos_score": round(finish_pos_score, 2),
            "finishing_score": round(finishing_score, 2),
            "incidents_score": round(incidents_score, 2),
            "pos_delta_score": round(pos_delta_score, 2),
            "completion_score": round(completion_score, 2),
            "racecraft_score": round(racecraft_score, 2),
            "irating_score": round(irating_score, 2) if irating_score is not None else None,
            "race_total_score": round(_clamp(race_total), 2),
        }

    return {
        "session_id": session.id,
        "round_number": session.round_number,
        "event_name": session.event_name,
        "track_name": session.track_name,
        "event_date": session.event_date,
        "quali_ref_time": round(quali_ref, 4) if quali_ref is not None else None,
        "race_pace_ref_time": round(race_pace_ref, 4) if race_pace_ref is not None else None,
        "max_laps": max_laps,
        "field_size": field_size,
        "driver_scores": driver_scores,
    }


def _segment_sse(prefix1: list[float], prefix2: list[float], lo: int, hi: int) -> float:
    """O(1) sum of squared deviations from the mean for slice [lo, hi)."""
    length = hi - lo
    if length <= 1:
        return 0.0
    s1 = prefix1[hi] - prefix1[lo]
    s2 = prefix2[hi] - prefix2[lo]
    return max(0.0, s2 - (s1 * s1) / length)


def _classify_score(
    score: float, goalpost: dict[str, Any], tiers: tuple[str, ...]
) -> str:
    """Assign a driver's calculated tier name from the computed goalpost cutoffs."""
    if len(tiers) == 0:
        return ""
    if len(tiers) == 1:
        return tiers[0]
    cutoff = float(goalpost["cutoff"])
    if len(tiers) == 2:
        return tiers[0] if score >= cutoff else tiers[1]
    cutoff_lo = goalpost.get("cutoff_lower")
    c_lo = float(cutoff_lo) if cutoff_lo is not None else cutoff
    if score >= cutoff:
        return tiers[0]
    if score >= c_lo:
        return tiers[1]
    return tiers[2]


def _delta_and_bubble(
    score: float,
    goalpost: dict[str, Any],
    tiers: tuple[str, ...],
    bubble_margin: float,
) -> tuple[float, Optional[float], Optional[float], str, bool]:
    """Compute delta to nearest benchmark boundary and bubble status."""
    cutoff = float(goalpost["cutoff"])
    d_hi = round(score - cutoff, 2)
    if len(tiers) < 3 or goalpost.get("cutoff_lower") is None:
        lbl = tiers[0] if tiers else ""
        return d_hi, d_hi, None, lbl, abs(d_hi) <= bubble_margin

    c_lo = float(goalpost["cutoff_lower"])
    d_lo = round(score - c_lo, 2)
    if abs(d_hi) <= abs(d_lo):
        nearest_delta = d_hi
        nearest_lbl = f"{tiers[0]}/{tiers[1]}"
    else:
        nearest_delta = d_lo
        nearest_lbl = f"{tiers[1]}/{tiers[2]}"
    on_bubble = (abs(d_hi) <= bubble_margin) or (abs(d_lo) <= bubble_margin)
    return nearest_delta, d_hi, d_lo, nearest_lbl, on_bubble


def compute_goalpost(
    eligible_scores: list[float],
    config: ScoringConfig,
    tiers: Sequence[str] = DEFAULT_TIERS,
) -> dict[str, Any]:
    """Calculate the moving goalpost cutoff score(s) and field distribution stats (2-tier or 3-tier)."""
    tier_tuple = tuple(tiers)
    is_three_tier = len(tier_tuple) == 3

    if not eligible_scores:
        c_hi = round(_clamp(config.manual_cutoff, SCORE_FLOOR, SCORE_CEILING), 2)
        c_lo = (
            round(
                min(c_hi, _clamp(config.manual_cutoff_lower, SCORE_FLOOR, SCORE_CEILING)),
                2,
            )
            if is_three_tier
            else None
        )
        return {
            "cutoff": c_hi,
            "cutoff_lower": c_lo,
            "cutoffs": [c_hi, c_lo] if c_lo is not None else [c_hi],
            "tiers": list(tier_tuple),
            "tier_count": len(tier_tuple),
            "mode": config.goalpost_mode,
            "mean": 0.0,
            "median": 0.0,
            "stdev": 0.0,
            "min": 0.0,
            "max": 0.0,
            "gap_size": 0.0,
            "gap_size_lower": 0.0,
            "explanation": "No eligible drivers yet.",
        }

    sorted_desc = sorted(eligible_scores, reverse=True)
    n = len(sorted_desc)
    mean_val = statistics.fmean(sorted_desc)
    median_val = statistics.median(sorted_desc)
    stdev_val = statistics.pstdev(sorted_desc) if n > 1 else 0.0

    mode = config.goalpost_mode
    cutoff = config.manual_cutoff
    cutoff_lower: Optional[float] = None
    gap_size = 0.0
    gap_size_lower = 0.0
    explanation = ""

    if is_three_tier:
        t_top, t_mid, t_bot = tier_tuple
        if mode == "manual":
            c_hi = _clamp(config.manual_cutoff, SCORE_FLOOR, SCORE_CEILING)
            c_lo = _clamp(config.manual_cutoff_lower, SCORE_FLOOR, SCORE_CEILING)
            if c_lo > c_hi:
                c_hi, c_lo = c_lo, c_hi
            cutoff, cutoff_lower = c_hi, c_lo
            explanation = (
                f"Manual thresholds: {t_top} ≥ {cutoff:.1f} pts · "
                f"{t_mid} ≥ {cutoff_lower:.1f} pts · {t_bot} < {cutoff_lower:.1f}."
            )

        elif mode == "stddev":
            c_hi = _clamp(
                mean_val + config.stddev_offset * stdev_val, SCORE_FLOOR, SCORE_CEILING
            )
            c_lo = _clamp(
                mean_val + config.stddev_offset_lower * stdev_val,
                SCORE_FLOOR,
                SCORE_CEILING,
            )
            if c_lo > c_hi:
                c_hi, c_lo = c_lo, c_hi
            cutoff, cutoff_lower = c_hi, c_lo
            s_hi = "+" if config.stddev_offset >= 0 else ""
            s_lo = "+" if config.stddev_offset_lower >= 0 else ""
            explanation = (
                f"Mean ({mean_val:.1f}, σ={stdev_val:.1f}): "
                f"{t_top} ({s_hi}{config.stddev_offset:.2f}σ) = {cutoff:.2f} · "
                f"{t_mid} ({s_lo}{config.stddev_offset_lower:.2f}σ) = {cutoff_lower:.2f}."
            )

        elif mode == "natural_gap":
            if n <= 1:
                cutoff = sorted_desc[0]
                cutoff_lower = sorted_desc[0]
                explanation = "Single driver in pool."
            elif n == 2:
                cutoff = (sorted_desc[0] + sorted_desc[1]) / 2.0
                cutoff_lower = sorted_desc[1]
                gap_size = sorted_desc[0] - sorted_desc[1]
                explanation = f"2 drivers in pool -> upper break at {cutoff:.2f}."
            else:
                # Exact 1D 3-cluster (Jenks / 3-Means) optimal variance-minimizing splits
                sorted_asc = sorted(eligible_scores)
                p1 = [0.0]
                p2 = [0.0]
                for v in sorted_asc:
                    p1.append(p1[-1] + v)
                    p2.append(p2[-1] + v * v)

                min_grp = max(1, int(math.floor(n * 0.12)))
                if min_grp * 3 > n:
                    min_grp = 1

                best_sse = float("inf")
                best_k1 = max(1, n // 3)
                best_k2 = max(best_k1 + 1, (2 * n) // 3)
                for k1 in range(min_grp, n - 2 * min_grp + 1):
                    sse_bot = _segment_sse(p1, p2, 0, k1)
                    for k2 in range(k1 + min_grp, n - min_grp + 1):
                        sse = (
                            sse_bot
                            + _segment_sse(p1, p2, k1, k2)
                            + _segment_sse(p1, p2, k2, n)
                        )
                        if sse < best_sse:
                            best_sse = sse
                            best_k1 = k1
                            best_k2 = k2

                lo_left = sorted_asc[best_k1 - 1]
                lo_right = sorted_asc[best_k1]
                hi_left = sorted_asc[best_k2 - 1]
                hi_right = sorted_asc[best_k2]
                cutoff_lower = (lo_left + lo_right) / 2.0
                cutoff = (hi_left + hi_right) / 2.0
                gap_size_lower = lo_right - lo_left
                gap_size = hi_right - hi_left
                explanation = (
                    f"Optimal 3-cluster breaks: {t_top}/{t_mid} at {cutoff:.2f} "
                    f"(gap {gap_size:.2f}) · {t_mid}/{t_bot} at {cutoff_lower:.2f} "
                    f"(gap {gap_size_lower:.2f})."
                )

        else:  # "percentile" (default 3-tier)
            top_pct = _clamp_raw(config.pro_percentile_pct, 5.0, 85.0)
            mid_pct = _clamp_raw(config.pro_am_percentile_pct, 5.0, max(5.0, 95.0 - top_pct))
            if n == 1:
                cutoff = sorted_desc[0]
                cutoff_lower = sorted_desc[0]
                explanation = f"3-tier split (1 eligible driver)."
            elif n == 2:
                cutoff = (sorted_desc[0] + sorted_desc[1]) / 2.0
                cutoff_lower = sorted_desc[1]
                gap_size = sorted_desc[0] - sorted_desc[1]
                explanation = f"2 eligible drivers -> {t_top} ≥ {cutoff:.2f}."
            else:
                top_cnt = max(1, min(n - 2, int(round(n * (top_pct / 100.0)))))
                mid_cnt = max(1, min(n - top_cnt - 1, int(round(n * (mid_pct / 100.0)))))
                bot_cnt = n - top_cnt - mid_cnt
                top_floor = sorted_desc[top_cnt - 1]
                mid_ceil = sorted_desc[top_cnt]
                mid_floor = sorted_desc[top_cnt + mid_cnt - 1]
                bot_ceil = sorted_desc[top_cnt + mid_cnt]
                cutoff = (top_floor + mid_ceil) / 2.0
                cutoff_lower = (mid_floor + bot_ceil) / 2.0
                gap_size = top_floor - mid_ceil
                gap_size_lower = mid_floor - bot_ceil
                explanation = (
                    f"Top {top_pct:.0f}% ({top_cnt}/{n}) {t_top} ≥ {cutoff:.2f} · "
                    f"Next {mid_pct:.0f}% ({mid_cnt}/{n}) {t_mid} ≥ {cutoff_lower:.2f} · "
                    f"{bot_cnt}/{n} {t_bot}."
                )
    else:
        t_top = tier_tuple[0] if len(tier_tuple) >= 1 else "Pro"
        t_bot = tier_tuple[1] if len(tier_tuple) >= 2 else "Am"
        if mode == "manual":
            cutoff = _clamp(config.manual_cutoff, SCORE_FLOOR, SCORE_CEILING)
            explanation = f"Manual threshold fixed at {cutoff:.1f} pts."

        elif mode == "stddev":
            cutoff = _clamp(
                mean_val + config.stddev_offset * stdev_val, SCORE_FLOOR, SCORE_CEILING
            )
            sign = "+" if config.stddev_offset >= 0 else ""
            explanation = (
                f"Field mean ({mean_val:.1f}) {sign}{config.stddev_offset:.2f}σ "
                f"(σ={stdev_val:.1f}) = {cutoff:.2f} pts."
            )

        elif mode == "natural_gap":
            if n <= 1:
                cutoff = sorted_desc[0]
                explanation = "Single driver in pool."
            else:
                # 1D 2-Means / Jenks optimal variance-minimizing break
                sorted_asc = sorted(eligible_scores)
                min_side = max(1, int(math.floor(n * 0.15)))
                if min_side * 2 > n:
                    min_side = 1
                best_sse = float("inf")
                best_split = n // 2
                for k in range(min_side, n - min_side + 1):
                    low_grp = sorted_asc[:k]
                    high_grp = sorted_asc[k:]
                    m_low = sum(low_grp) / len(low_grp)
                    m_high = sum(high_grp) / len(high_grp)
                    sse = sum((x - m_low) ** 2 for x in low_grp) + sum(
                        (x - m_high) ** 2 for x in high_grp
                    )
                    if sse < best_sse:
                        best_sse = sse
                        best_split = k
                low_edge = sorted_asc[best_split - 1]
                high_edge = sorted_asc[best_split]
                cutoff = (low_edge + high_edge) / 2.0
                gap_size = high_edge - low_edge
                explanation = (
                    f"Optimal 2-cluster break between {low_edge:.2f} and {high_edge:.2f} "
                    f"(gap: {gap_size:.2f} pts)."
                )

        else:  # "percentile" (default)
            pro_pct = _clamp_raw(config.pro_percentile_pct, 5.0, 95.0)
            pro_count = (
                max(1, min(n - 1, int(round(n * (pro_pct / 100.0)))))
                if n > 1
                else 1
            )
            if n == 1:
                cutoff = sorted_desc[0]
                explanation = f"Top {pro_pct:.0f}% split (1 eligible driver)."
            else:
                pro_floor = sorted_desc[pro_count - 1]
                gtd_ceil = sorted_desc[pro_count]
                cutoff = (pro_floor + gtd_ceil) / 2.0
                gap_size = pro_floor - gtd_ceil
                explanation = (
                    f"Top {pro_pct:.0f}% ({pro_count}/{n} eligible) -> {t_top}/{t_bot} midpoint "
                    f"between {pro_floor:.2f} and {gtd_ceil:.2f}."
                )

    c_hi_r = round(cutoff, 2)
    c_lo_r = round(cutoff_lower, 2) if cutoff_lower is not None else None
    return {
        "cutoff": c_hi_r,
        "cutoff_lower": c_lo_r,
        "cutoffs": [c_hi_r, c_lo_r] if c_lo_r is not None else [c_hi_r],
        "tiers": list(tier_tuple),
        "tier_count": len(tier_tuple),
        "mode": mode,
        "mean": round(mean_val, 2),
        "median": round(median_val, 2),
        "stdev": round(stdev_val, 2),
        "min": round(min(sorted_desc), 2),
        "max": round(max(sorted_desc), 2),
        "gap_size": round(gap_size, 2),
        "gap_size_lower": round(gap_size_lower, 2),
        "explanation": explanation,
    }


def _aggregate_drivers(
    scored_sessions: list[dict[str, Any]],
    profiles: dict[str, DriverProfile],
    config: ScoringConfig,
) -> list[dict[str, Any]]:
    """Aggregate per-session driver scores across the active session window."""
    active_sessions = scored_sessions
    if config.history_mode == "rolling" and config.rolling_window > 0:
        active_sessions = scored_sessions[-int(config.rolling_window) :]

    # Group race records by driver_key in chronological order
    driver_races: dict[str, list[dict[str, Any]]] = {}
    for s_idx, sess in enumerate(active_sessions):
        for dkey, dscore in sess["driver_scores"].items():
            rec = dict(dscore)
            rec["_session_order"] = s_idx
            driver_races.setdefault(dkey, []).append(rec)

    latest_order = max(len(active_sessions) - 1, 0)
    results: list[dict[str, Any]] = []

    for dkey, races in driver_races.items():
        # Determine dropped worst race(s)
        drop_n = max(0, int(config.drop_worst_races))
        dropped_indices: set[int] = set()
        if drop_n > 0 and len(races) > drop_n:
            indexed = sorted(
                enumerate(races), key=lambda pair: pair[1]["race_total_score"]
            )
            for idx, _ in indexed[:drop_n]:
                dropped_indices.add(idx)

        kept_pairs: list[tuple[float, dict[str, Any]]] = []
        history_rows: list[dict[str, Any]] = []
        for idx, r in enumerate(races):
            is_dropped = idx in dropped_indices
            if config.history_mode == "recency_weighted":
                age = latest_order - r["_session_order"]
                w = float(config.recency_decay) ** max(age, 0)
            else:
                w = 1.0
            row_copy = {k: v for k, v in r.items() if not k.startswith("_")}
            row_copy["dropped"] = is_dropped
            row_copy["history_weight"] = round(w, 3)
            history_rows.append(row_copy)
            if not is_dropped:
                kept_pairs.append((w, r))

        if not kept_pairs:
            kept_pairs = [(1.0, races[-1])]

        def wavg(field_name: str) -> Optional[float]:
            vals = [(w, r[field_name]) for w, r in kept_pairs if r[field_name] is not None]
            if not vals:
                return None
            wsum = sum(w for w, _ in vals)
            return round(sum(w * v for w, v in vals) / wsum, 2) if wsum > 0 else None

        base_score = wavg("race_total_score") or SCORE_FLOOR
        profile = profiles.get(dkey)
        adjustment = float(profile.steward_adjustment) if profile else 0.0
        final_score = round(_clamp(base_score + adjustment, SCORE_FLOOR, SCORE_CEILING), 2)

        latest = races[-1]
        quali_deficits = [r["quali_deficit_pct"] for _, r in kept_pairs if r["quali_deficit_pct"] is not None]
        pace_deficits = [r["race_pace_deficit_pct"] for _, r in kept_pairs if r["race_pace_deficit_pct"] is not None]
        total_inc = sum(r["incidents"] for r in races)
        total_laps = sum(r["laps_completed"] for r in races)
        avg_inc_per_lap = round(total_inc / max(total_laps, 1), 3)
        avg_fin = round(statistics.fmean(r["finish_pos"] for r in races), 2)
        total_pos_delta = sum(r["pos_delta"] for r in races)
        iratings = [r["irating"] for r in races if r["irating"] is not None]

        results.append(
            {
                "driver_key": dkey,
                "driver_name": profile.driver_name if profile else latest["driver_name"],
                "cust_id": (profile.cust_id if profile and profile.cust_id else latest["cust_id"]),
                "car_name": latest["car_name"],
                "car_class": latest["car_class"],
                "races_count": len(races),
                "counted_races": len(kept_pairs),
                "dropped_races": len(dropped_indices),
                "provisional": len(races) < max(1, int(config.min_races_for_goalpost)),
                "quali_score": wavg("quali_score"),
                "finishing_score": wavg("finishing_score") or 0.0,
                "racecraft_score": wavg("racecraft_score") or 0.0,
                "irating_score": wavg("irating_score"),
                "base_score": round(base_score, 2),
                "steward_adjustment": round(adjustment, 2),
                "final_score": final_score,
                "avg_quali_deficit_pct": round(statistics.fmean(quali_deficits), 3) if quali_deficits else None,
                "avg_race_pace_deficit_pct": round(statistics.fmean(pace_deficits), 3) if pace_deficits else None,
                "avg_finish_pos": avg_fin,
                "total_pos_delta": total_pos_delta,
                "total_incidents": total_inc,
                "total_laps": total_laps,
                "avg_inc_per_lap": avg_inc_per_lap,
                "latest_irating": iratings[-1] if iratings else None,
                "current_league_class": profile.current_league_class if profile else None,
                "locked_class": profile.locked_class if profile else None,
                "steward_notes": profile.steward_notes if profile else "",
                "history": history_rows,
            }
        )

    results.sort(key=lambda d: (-d["final_score"], d["driver_name"].lower()))
    return results


def evaluate_season(
    sessions: list[RaceSession],
    profiles: dict[str, DriverProfile],
    config: ScoringConfig,
    *,
    season_name: str = "",
    prev_season_eval: Optional[dict[str, Any]] = None,
    prev_season_name: Optional[str] = None,
    prev_season_profiles: Optional[dict[str, DriverProfile]] = None,
    tiers: Sequence[str] = DEFAULT_TIERS,
) -> dict[str, Any]:
    """Run full multi-race scoring, moving goalpost calculation, and season-over-season movement."""
    tier_tuple = tuple(tiers)
    has_tiers = len(tier_tuple) >= 2

    included_sessions = [s for s in sessions if s.included and s.entries]
    included_sessions.sort(key=lambda s: (s.round_number, s.event_date, s.id or 0))

    inactive_keys = {k for k, p in profiles.items() if not p.active}
    scored_sessions = [
        score_session(s, config, inactive_keys=inactive_keys)
        for s in included_sessions
    ]

    # Count inactive drivers who have at least one entry in this season's included sessions
    season_driver_keys = {
        e.driver_key for s in included_sessions for e in s.entries
    }
    inactive_in_season_count = len(season_driver_keys & inactive_keys)

    # Round-by-round moving goalpost progression (for the Goalpost Trend chart)
    goalpost_history: list[dict[str, Any]] = []

    for i in range(len(scored_sessions)):
        prefix = scored_sessions[: i + 1]
        agg = _aggregate_drivers(prefix, profiles, config)
        eligible = [d["final_score"] for d in agg if not d["provisional"]]
        if not eligible:
            eligible = [d["final_score"] for d in agg]
        gp = compute_goalpost(eligible, config, tiers=tier_tuple)

        t_counts = {t: 0 for t in tier_tuple}
        for d in agg:
            if not has_tiers:
                continue
            calc_cls = _classify_score(d["final_score"], gp, tier_tuple)
            eff_cls = d["locked_class"] if d["locked_class"] in tier_tuple else calc_cls
            if eff_cls in t_counts:
                t_counts[eff_cls] += 1

        pro_cnt = t_counts[tier_tuple[0]] if has_tiers else 0
        mid_cnt = t_counts[tier_tuple[1]] if len(tier_tuple) == 3 else 0
        gtd_cnt = t_counts[tier_tuple[-1]] if has_tiers else 0

        sess_meta = scored_sessions[i]
        goalpost_history.append(
            {
                "round_number": sess_meta["round_number"],
                "event_name": sess_meta["event_name"],
                "track_name": sess_meta["track_name"],
                "cutoff": gp["cutoff"],
                "cutoff_lower": gp["cutoff_lower"],
                "mean": gp["mean"],
                "median": gp["median"],
                "tier_counts": t_counts,
                "pro_count": pro_cnt,
                "mid_count": mid_cnt,
                "gtd_count": gtd_cnt,
            }
        )

    # Previous-season lookup for Season-over-Season promotion/relegation
    has_prev_eval = bool(prev_season_eval and prev_season_eval.get("drivers"))
    has_prev_profiles = bool(
        prev_season_profiles
        and any(p.current_league_class for p in prev_season_profiles.values())
    )
    has_prev_season = bool(has_prev_eval or has_prev_profiles)
    prev_by_key: dict[str, dict[str, Any]] = (
        {d["driver_key"]: d for d in prev_season_eval["drivers"]}
        if has_prev_eval
        else {}
    )
    prev_cutoff: Optional[float] = (
        prev_season_eval["goalpost"]["cutoff"] if has_prev_eval else None
    )
    prev_label = prev_season_name or "Previous Season"
    cur_label = season_name or "Current Season"

    # Final current evaluation
    drivers = _aggregate_drivers(scored_sessions, profiles, config)
    eligible_scores = [d["final_score"] for d in drivers if not d["provisional"]]
    if not eligible_scores:
        eligible_scores = [d["final_score"] for d in drivers]
    goalpost = compute_goalpost(eligible_scores, config, tiers=tier_tuple)
    bubble_margin = max(0.0, float(config.bubble_margin))

    tier_counts = {t: 0 for t in tier_tuple}
    bubble_count = 0
    promoted_count = 0
    relegated_count = 0

    for rank, d in enumerate(drivers, start=1):
        d["rank"] = rank
        delta_to_cutoff, d_hi, d_lo, nearest_lbl, on_bubble = _delta_and_bubble(
            d["final_score"], goalpost, tier_tuple, bubble_margin
        )
        d["delta_to_cutoff"] = delta_to_cutoff
        d["delta_to_upper"] = d_hi
        d["delta_to_lower"] = d_lo
        d["nearest_cutoff_label"] = nearest_lbl

        calc_class = _classify_score(d["final_score"], goalpost, tier_tuple) if has_tiers else ""
        valid_lock = d["locked_class"] if d["locked_class"] in tier_tuple else None
        assigned_class = valid_lock or calc_class
        d["calculated_class"] = calc_class
        d["assigned_class"] = assigned_class
        d["is_locked"] = bool(valid_lock)
        d["on_bubble"] = bool(on_bubble) if has_tiers else False

        # Compare manual Current League Placement vs Goalpost Suggested Class
        cur_cls = d.get("current_league_class")
        if cur_cls not in tier_tuple:
            cur_cls = None
            d["current_league_class"] = None

        if not has_tiers:
            d["placement_status"] = "match"
        elif not cur_cls:
            d["placement_status"] = "unassigned"
        else:
            cmp_res = compare_tiers(cur_cls, assigned_class, tier_tuple)
            if cmp_res == "promoted":
                d["placement_status"] = "promote"
            elif cmp_res == "relegated":
                d["placement_status"] = "relegate"
            else:
                d["placement_status"] = "match"

        # Movement compared to previous season:
        # Prefer Prior Season League Roster -> Current Season League Roster,
        # falling back to Goalpost Suggested Class when a season has no manual roster placement.
        dkey = d["driver_key"]
        d["prev_season_name"] = prev_label if has_prev_season else None
        d["prev_cutoff"] = prev_cutoff
        d["prev_score"] = None
        d["prev_class"] = None
        d["movement_reason"] = ""

        if has_prev_season and has_tiers:
            prev_d = prev_by_key.get(dkey)
            prev_prof = (
                prev_season_profiles.get(dkey)
                if prev_season_profiles
                else None
            )
            raw_prev_roster = (
                prev_prof.current_league_class
                if prev_prof and prev_prof.current_league_class
                else (prev_d.get("current_league_class") if prev_d else None)
            )
            prev_roster_cls = raw_prev_roster if raw_prev_roster in tier_tuple else None
            cur_roster_cls = cur_cls

            if prev_d is not None:
                old_score: Optional[float] = prev_d["final_score"]
                d["prev_score"] = old_score
                d["score_trend"] = round(d["final_score"] - old_score, 2)
                prev_assigned = prev_d.get("assigned_class")
                old_cls: Optional[str] = prev_roster_cls or (
                    prev_assigned if prev_assigned in tier_tuple else None
                )
                old_src = "League Roster" if prev_roster_cls else "Goalpost"
            elif (
                prev_roster_cls
                and cur_roster_cls
                and prev_roster_cls != cur_roster_cls
            ):
                old_score = None
                d["score_trend"] = None
                old_cls = prev_roster_cls
                old_src = "League Roster"
            else:
                old_score = None
                old_cls = None
                old_src = ""

            if old_cls is None:
                d["movement"] = "new"
                d["score_trend"] = None
                d["movement_reason"] = (
                    f"New in {cur_label} (no scored races in {prev_label})."
                )
            else:
                new_cls = cur_roster_cls or assigned_class
                new_src = "League Roster" if cur_roster_cls else "Goalpost"
                d["prev_class"] = old_cls

                cmp_move = compare_tiers(old_cls, new_cls, tier_tuple)
                if cmp_move == "promoted":
                    d["movement"] = "promoted"
                    promoted_count += 1
                    d["movement_reason"] = (
                        f"{prev_label}: {old_cls} ({old_src}) "
                        f"→ {cur_label}: {new_cls} ({new_src})."
                    )
                elif cmp_move == "relegated":
                    d["movement"] = "relegated"
                    relegated_count += 1
                    d["movement_reason"] = (
                        f"{prev_label}: {old_cls} ({old_src}) "
                        f"→ {cur_label}: {new_cls} ({new_src})."
                    )
                else:
                    d["movement"] = "stable"
                    score_part = (
                        f" ({old_score:.2f} → {d['final_score']:.2f} pts)"
                        if old_score is not None
                        else ""
                    )
                    d["movement_reason"] = (
                        f"Remained {new_cls} ({prev_label} → {cur_label}){score_part}."
                    )
        else:
            d["movement"] = "stable"
            d["score_trend"] = None

        if has_tiers and assigned_class in tier_counts:
            tier_counts[assigned_class] += 1
        if d["on_bubble"]:
            bubble_count += 1

    pro_count = tier_counts[tier_tuple[0]] if has_tiers else 0
    mid_count = tier_counts[tier_tuple[1]] if len(tier_tuple) == 3 else 0
    gtd_count = tier_counts[tier_tuple[-1]] if has_tiers else 0

    # Normalized display weights
    w_sum = max(
        config.weight_qualifying
        + config.weight_finishing
        + config.weight_racecraft
        + config.weight_irating,
        1e-6,
    )
    effective_weights = {
        "qualifying_pct": round((config.weight_qualifying / w_sum) * 100.0, 1),
        "finishing_pct": round((config.weight_finishing / w_sum) * 100.0, 1),
        "racecraft_pct": round((config.weight_racecraft / w_sum) * 100.0, 1),
        "irating_pct": round((config.weight_irating / w_sum) * 100.0, 1),
    }

    return {
        "tiers": list(tier_tuple),
        "config": config.to_dict(),
        "effective_weights": effective_weights,
        "goalpost": goalpost,
        "goalpost_history": goalpost_history,
        "summary": {
            "total_drivers": len(drivers),
            "eligible_drivers": len(eligible_scores),
            "inactive_count": len(inactive_keys),
            "inactive_in_season_count": inactive_in_season_count,
            "tiers": list(tier_tuple),
            "tier_counts": tier_counts,
            "pro_count": pro_count,
            "mid_count": mid_count,
            "gtd_count": gtd_count,
            "bubble_count": bubble_count,
            "promoted_count": promoted_count,
            "relegated_count": relegated_count,
            "prev_season_name": prev_label if has_prev_season else None,
            "sessions_included": len(included_sessions),
            "sessions_total": len(sessions),
        },
        "drivers": drivers,
        "sessions_scored": [
            {
                "session_id": s["session_id"],
                "round_number": s["round_number"],
                "event_name": s["event_name"],
                "track_name": s["track_name"],
                "event_date": s["event_date"],
                "quali_ref_time": s["quali_ref_time"],
                "race_pace_ref_time": s["race_pace_ref_time"],
                "max_laps": s["max_laps"],
                "field_size": s["field_size"],
            }
            for s in scored_sessions
        ],
    }


# ── Pre-Season Testing Engine (Lap Pace + iRating Only) ──────────────────────


def _preseason_as_goalpost_cfg(config: PreseasonConfig) -> ScoringConfig:
    return ScoringConfig(
        goalpost_mode=config.goalpost_mode,
        pro_percentile_pct=config.pro_percentile_pct,
        pro_am_percentile_pct=config.pro_am_percentile_pct,
        stddev_offset=config.stddev_offset,
        stddev_offset_lower=config.stddev_offset_lower,
        manual_cutoff=config.manual_cutoff,
        manual_cutoff_lower=config.manual_cutoff_lower,
        bubble_margin=config.bubble_margin,
    )


def score_preseason_session(
    session: RaceSession,
    config: PreseasonConfig,
    inactive_keys: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Score one pre-season testing session using ONLY lap pace and iRating."""
    excluded = inactive_keys or set()
    entries = [e for e in session.entries if e.driver_key not in excluded]
    if not entries:
        return {
            "session_id": session.id,
            "round_number": session.round_number,
            "event_name": session.event_name,
            "track_name": session.track_name,
            "event_date": session.event_date,
            "best_ref_time": None,
            "avg_ref_time": None,
            "field_size": 0,
            "driver_scores": {},
        }

    # Resolve best and average lap pools
    best_times = [
        e.best_lap_time or e.qualify_time or e.avg_lap_time
        for e in entries
        if (e.best_lap_time or e.qualify_time or e.avg_lap_time) is not None
    ]
    avg_times = [
        e.avg_lap_time or e.best_lap_time or e.qualify_time
        for e in entries
        if (e.avg_lap_time or e.best_lap_time or e.qualify_time) is not None
    ]
    best_ref = _reference_time(best_times, config.pace_reference_mode)
    avg_ref = _reference_time(avg_times, config.pace_reference_mode)

    valid_iratings = sorted(
        e.irating for e in entries if e.irating is not None and e.irating > 0
    )
    field_ir_min = float(valid_iratings[0]) if valid_iratings else float(config.irating_floor)
    if len(valid_iratings) >= 3 and config.pace_reference_mode == "top3_avg":
        field_ir_max = sum(valid_iratings[-3:]) / 3.0
    elif valid_iratings:
        field_ir_max = float(valid_iratings[-1])
    else:
        field_ir_max = float(config.irating_ceiling)

    driver_scores: dict[str, dict[str, Any]] = {}
    ceil_pct = max(config.pace_ceiling_pct, 0.1)

    for entry in entries:
        eff_best = entry.best_lap_time or entry.qualify_time or entry.avg_lap_time
        eff_avg = entry.avg_lap_time or entry.best_lap_time or entry.qualify_time

        best_score: Optional[float] = None
        best_def: Optional[float] = None
        if eff_best is not None and best_ref is not None:
            best_def = ((eff_best - best_ref) / best_ref) * 100.0
            best_score = _scale_score(100.0 * (1.0 - max(0.0, best_def) / ceil_pct))

        avg_score: Optional[float] = None
        avg_def: Optional[float] = None
        if eff_avg is not None and avg_ref is not None:
            avg_def = ((eff_avg - avg_ref) / avg_ref) * 100.0
            avg_score = _scale_score(100.0 * (1.0 - max(0.0, avg_def) / ceil_pct))

        if config.pace_metric == "avg_lap":
            pace_score = avg_score if avg_score is not None else best_score
            pace_deficit_pct = avg_def if avg_def is not None else best_def
            used_time = eff_avg if eff_avg is not None else eff_best
        elif config.pace_metric == "blended":
            if best_score is not None and avg_score is not None:
                pace_score = _clamp(0.5 * best_score + 0.5 * avg_score)
                pace_deficit_pct = 0.5 * (best_def or 0.0) + 0.5 * (avg_def or 0.0)
                used_time = eff_best
            else:
                pace_score = best_score if best_score is not None else avg_score
                pace_deficit_pct = best_def if best_def is not None else avg_def
                used_time = eff_best if eff_best is not None else eff_avg
        else:  # "best_lap"
            pace_score = best_score if best_score is not None else avg_score
            pace_deficit_pct = best_def if best_def is not None else avg_def
            used_time = eff_best if eff_best is not None else eff_avg

        irating_score: Optional[float] = None
        if entry.irating is not None and entry.irating > 0:
            if config.irating_mode == "field_relative":
                span = field_ir_max - field_ir_min
                irating_score = (
                    _scale_score(((entry.irating - field_ir_min) / span) * 100.0)
                    if span > 0
                    else SCORE_CEILING
                )
            else:
                ir_floor = float(config.irating_floor)
                ir_ceil = max(float(config.irating_ceiling), ir_floor + 100.0)
                irating_score = _scale_score(
                    ((entry.irating - ir_floor) / (ir_ceil - ir_floor)) * 100.0
                )

        weighted: list[tuple[float, float]] = []
        if pace_score is not None and config.weight_pace > 0:
            weighted.append((config.weight_pace, pace_score))
        if irating_score is not None and config.weight_irating > 0:
            weighted.append((config.weight_irating, irating_score))

        total_w = sum(w for w, _ in weighted)
        if total_w > 0:
            session_total = sum(w * s for w, s in weighted) / total_w
        elif pace_score is not None:
            session_total = pace_score
        elif irating_score is not None:
            session_total = irating_score
        else:
            session_total = SCORE_FLOOR

        driver_scores[entry.driver_key] = {
            "entry_id": entry.id,
            "session_id": session.id,
            "round_number": session.round_number,
            "event_name": session.event_name,
            "track_name": session.track_name,
            "event_date": session.event_date,
            "driver_key": entry.driver_key,
            "driver_name": entry.driver_name,
            "cust_id": entry.cust_id,
            "car_name": entry.car_name,
            "car_class": entry.car_class,
            "best_lap_time": eff_best,
            "avg_lap_time": entry.avg_lap_time,
            "used_lap_time": used_time,
            "laps_completed": entry.laps_completed,
            "incidents": entry.incidents,
            "irating": entry.irating,
            "pace_deficit_pct": round(pace_deficit_pct, 3) if pace_deficit_pct is not None else None,
            "pace_score": round(pace_score, 2) if pace_score is not None else None,
            "irating_score": round(irating_score, 2) if irating_score is not None else None,
            "session_total_score": round(_clamp(session_total), 2),
        }

    return {
        "session_id": session.id,
        "round_number": session.round_number,
        "event_name": session.event_name,
        "track_name": session.track_name,
        "event_date": session.event_date,
        "best_ref_time": round(best_ref, 4) if best_ref is not None else None,
        "avg_ref_time": round(avg_ref, 4) if avg_ref is not None else None,
        "field_size": len(entries),
        "driver_scores": driver_scores,
    }


def _aggregate_preseason_drivers(
    scored_sessions: list[dict[str, Any]],
    profiles: dict[str, DriverProfile],
    config: PreseasonConfig,
) -> list[dict[str, Any]]:
    active_sessions = scored_sessions
    if config.history_mode == "rolling" and config.rolling_window > 0:
        active_sessions = scored_sessions[-int(config.rolling_window) :]

    driver_sessions: dict[str, list[dict[str, Any]]] = {}
    for sess in active_sessions:
        for dkey, dscore in sess["driver_scores"].items():
            driver_sessions.setdefault(dkey, []).append(dict(dscore))

    results: list[dict[str, Any]] = []
    for dkey, recs in driver_sessions.items():
        dropped_indices: set[int] = set()
        if config.history_mode == "best_session" and len(recs) > 1:
            best_idx = max(
                range(len(recs)), key=lambda i: recs[i]["session_total_score"]
            )
            dropped_indices = {i for i in range(len(recs)) if i != best_idx}
        else:
            drop_n = max(0, int(config.drop_worst_sessions))
            if drop_n > 0 and len(recs) > drop_n:
                indexed = sorted(
                    enumerate(recs), key=lambda pair: pair[1]["session_total_score"]
                )
                for idx, _ in indexed[:drop_n]:
                    dropped_indices.add(idx)

        kept: list[dict[str, Any]] = []
        history_rows: list[dict[str, Any]] = []
        for idx, r in enumerate(recs):
            is_dropped = idx in dropped_indices
            rc = dict(r)
            rc["dropped"] = is_dropped
            history_rows.append(rc)
            if not is_dropped:
                kept.append(r)

        if not kept:
            kept = [recs[-1]]

        def avg_field(fname: str) -> Optional[float]:
            vals = [r[fname] for r in kept if r[fname] is not None]
            return round(statistics.fmean(vals), 2) if vals else None

        base_score = avg_field("session_total_score") or SCORE_FLOOR
        profile = profiles.get(dkey)
        adjustment = float(profile.steward_adjustment) if profile else 0.0
        final_score = round(_clamp(base_score + adjustment, SCORE_FLOOR, SCORE_CEILING), 2)

        latest = recs[-1]
        pace_defs = [r["pace_deficit_pct"] for r in kept if r["pace_deficit_pct"] is not None]
        iratings = [r["irating"] for r in recs if r["irating"] is not None]
        total_laps = sum(r["laps_completed"] for r in recs)

        results.append(
            {
                "driver_key": dkey,
                "driver_name": profile.driver_name if profile else latest["driver_name"],
                "cust_id": (profile.cust_id if profile and profile.cust_id else latest["cust_id"]),
                "car_name": latest["car_name"],
                "car_class": latest["car_class"],
                "sessions_count": len(recs),
                "counted_sessions": len(kept),
                "dropped_sessions": len(dropped_indices),
                "provisional": len(recs) < max(1, int(config.min_sessions_for_goalpost)),
                "pace_score": avg_field("pace_score"),
                "irating_score": avg_field("irating_score"),
                "avg_pace_deficit_pct": round(statistics.fmean(pace_defs), 3) if pace_defs else None,
                "best_lap_time": latest["best_lap_time"],
                "avg_lap_time": latest["avg_lap_time"],
                "total_laps": total_laps,
                "latest_irating": iratings[-1] if iratings else None,
                "base_score": round(base_score, 2),
                "steward_adjustment": round(adjustment, 2),
                "final_score": final_score,
                "current_league_class": profile.current_league_class if profile else None,
                "locked_class": profile.locked_class if profile else None,
                "steward_notes": profile.steward_notes if profile else "",
                "history": history_rows,
            }
        )

    results.sort(key=lambda d: (-d["final_score"], d["driver_name"].lower()))
    return results


def evaluate_preseason(
    sessions: list[RaceSession],
    profiles: dict[str, DriverProfile],
    config: PreseasonConfig,
    *,
    tiers: Sequence[str] = DEFAULT_TIERS,
) -> dict[str, Any]:
    """Run full Pre-Season Testing Pace + iRating distribution and moving goalpost evaluation."""
    tier_tuple = tuple(tiers) or DEFAULT_TIERS
    included_sessions = [s for s in sessions if s.included and s.entries]
    included_sessions.sort(key=lambda s: (s.round_number, s.event_date, s.id or 0))

    inactive_keys = {k for k, p in profiles.items() if not p.active}
    scored_sessions = [
        score_preseason_session(s, config, inactive_keys=inactive_keys)
        for s in included_sessions
    ]
    gp_cfg = _preseason_as_goalpost_cfg(config)

    goalpost_history: list[dict[str, Any]] = []
    for i in range(len(scored_sessions)):
        prefix = scored_sessions[: i + 1]
        agg = _aggregate_preseason_drivers(prefix, profiles, config)
        eligible = [d["final_score"] for d in agg if not d["provisional"]]
        if not eligible:
            eligible = [d["final_score"] for d in agg]
        gp = compute_goalpost(eligible, gp_cfg, tiers=tier_tuple)

        t_counts = {t: 0 for t in tier_tuple}
        for d in agg:
            calc_cls = _classify_score(d["final_score"], gp, tier_tuple)
            eff_cls = d["locked_class"] if d["locked_class"] in tier_tuple else calc_cls
            if eff_cls in t_counts:
                t_counts[eff_cls] += 1

        sess_meta = scored_sessions[i]
        goalpost_history.append(
            {
                "round_number": sess_meta["round_number"],
                "event_name": sess_meta["event_name"],
                "track_name": sess_meta["track_name"],
                "cutoff": gp["cutoff"],
                "cutoff_lower": gp["cutoff_lower"],
                "mean": gp["mean"],
                "median": gp["median"],
                "tier_counts": t_counts,
                "pro_count": t_counts[tier_tuple[0]],
                "mid_count": t_counts[tier_tuple[1]] if len(tier_tuple) == 3 else 0,
                "gtd_count": t_counts[tier_tuple[-1]],
            }
        )

    drivers = _aggregate_preseason_drivers(scored_sessions, profiles, config)
    eligible_scores = [d["final_score"] for d in drivers if not d["provisional"]]
    if not eligible_scores:
        eligible_scores = [d["final_score"] for d in drivers]
    goalpost = compute_goalpost(eligible_scores, gp_cfg, tiers=tier_tuple)
    bubble_margin = max(0.0, float(config.bubble_margin))

    tier_counts = {t: 0 for t in tier_tuple}
    bubble_count = 0

    for rank, d in enumerate(drivers, start=1):
        d["rank"] = rank
        delta, d_hi, d_lo, nearest_lbl, on_bubble = _delta_and_bubble(
            d["final_score"], goalpost, tier_tuple, bubble_margin
        )
        d["delta_to_cutoff"] = delta
        d["delta_to_upper"] = d_hi
        d["delta_to_lower"] = d_lo
        d["nearest_cutoff_label"] = nearest_lbl

        calc_class = _classify_score(d["final_score"], goalpost, tier_tuple)
        valid_lock = d["locked_class"] if d["locked_class"] in tier_tuple else None
        assigned_class = valid_lock or calc_class
        d["calculated_class"] = calc_class
        d["assigned_class"] = assigned_class
        d["is_locked"] = bool(valid_lock)
        d["on_bubble"] = bool(on_bubble)

        cur_cls = d.get("current_league_class")
        if cur_cls not in tier_tuple:
            cur_cls = None
            d["current_league_class"] = None

        if not cur_cls:
            d["placement_status"] = "unassigned"
        else:
            cmp_res = compare_tiers(cur_cls, assigned_class, tier_tuple)
            if cmp_res == "promoted":
                d["placement_status"] = "promote"
            elif cmp_res == "relegated":
                d["placement_status"] = "relegate"
            else:
                d["placement_status"] = "match"

        if assigned_class in tier_counts:
            tier_counts[assigned_class] += 1
        if d["on_bubble"]:
            bubble_count += 1

    w_sum = max(config.weight_pace + config.weight_irating, 1e-6)
    effective_weights = {
        "pace_pct": round((config.weight_pace / w_sum) * 100.0, 1),
        "irating_pct": round((config.weight_irating / w_sum) * 100.0, 1),
    }

    return {
        "tiers": list(tier_tuple),
        "config": config.to_dict(),
        "effective_weights": effective_weights,
        "goalpost": goalpost,
        "goalpost_history": goalpost_history,
        "summary": {
            "total_drivers": len(drivers),
            "eligible_drivers": len(eligible_scores),
            "inactive_count": len(inactive_keys),
            "tiers": list(tier_tuple),
            "tier_counts": tier_counts,
            "pro_count": tier_counts[tier_tuple[0]],
            "mid_count": tier_counts[tier_tuple[1]] if len(tier_tuple) == 3 else 0,
            "gtd_count": tier_counts[tier_tuple[-1]],
            "bubble_count": bubble_count,
            "sessions_included": len(included_sessions),
            "sessions_total": len(sessions),
        },
        "drivers": drivers,
        "sessions_scored": [
            {
                "session_id": s["session_id"],
                "round_number": s["round_number"],
                "event_name": s["event_name"],
                "track_name": s["track_name"],
                "event_date": s["event_date"],
                "best_ref_time": s["best_ref_time"],
                "avg_ref_time": s["avg_ref_time"],
                "field_size": s["field_size"],
            }
            for s in scored_sessions
        ],
    }
