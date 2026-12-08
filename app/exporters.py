"""Export utilities (CSV, JSON, HTML, and Discord-ready roster text) for GridBalance."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any, Optional


def _resolve_tiers(evaluation: dict[str, Any], series_class: str) -> list[str]:
    tiers = evaluation.get("tiers")
    if isinstance(tiers, list):
        return list(tiers)
    gp_tiers = (evaluation.get("goalpost") or {}).get("tiers")
    if isinstance(gp_tiers, list):
        return list(gp_tiers)
    return ["GTD Pro", "GTD"] if (series_class or "GT3").upper() == "GT3" else []


def export_standings_csv(
    evaluation: dict[str, Any],
    series_class: str = "GT3",
    series_name: str = "IMSA",
) -> str:
    """Serialize evaluated driver standings & class placements to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    tiers = _resolve_tiers(evaluation, series_class)
    has_tiers = len(tiers) >= 2
    drivers = evaluation.get("drivers", [])
    top_score = drivers[0]["final_score"] if drivers else 0.0

    if not has_tiers:
        writer.writerow(
            [
                "Rank",
                "Driver",
                "Cust ID",
                "Car",
                "Series",
                "Class",
                "Final Score",
                "Gap to #1",
                "Qualifying Score",
                "Finishing Score",
                "Racecraft Score",
                "iRating Score",
                "Steward Adj",
                "Races",
                "Avg Quali Deficit %",
                "Avg Race Pace Deficit %",
                "Avg Finish",
                "Pos +/-",
                "Incidents",
                "Inc/Lap",
                "iRating",
                "Steward Notes",
            ]
        )
        for d in drivers:
            gap = d["final_score"] - top_score
            writer.writerow(
                [
                    d["rank"],
                    d["driver_name"],
                    d.get("cust_id") or "",
                    d.get("car_name") or "",
                    series_name,
                    series_class.upper(),
                    f"{d['final_score']:.2f}",
                    "LEADER" if d["rank"] == 1 else f"{gap:.2f}",
                    f"{d['quali_score']:.2f}" if d["quali_score"] is not None else "",
                    f"{d['finishing_score']:.2f}",
                    f"{d['racecraft_score']:.2f}",
                    f"{d['irating_score']:.2f}" if d.get("irating_score") is not None else "",
                    f"{d['steward_adjustment']:+.2f}",
                    d["races_count"],
                    f"{d['avg_quali_deficit_pct']:.3f}%" if d["avg_quali_deficit_pct"] is not None else "",
                    f"{d['avg_race_pace_deficit_pct']:.3f}%" if d["avg_race_pace_deficit_pct"] is not None else "",
                    f"{d['avg_finish_pos']:.2f}",
                    f"{d['total_pos_delta']:+d}",
                    d["total_incidents"],
                    f"{d['avg_inc_per_lap']:.3f}",
                    d.get("latest_irating") or "",
                    d.get("steward_notes") or "",
                ]
            )
        return output.getvalue()

    writer.writerow(
        [
            "Rank",
            "Driver",
            "Cust ID",
            "Current League Class",
            "Projected Class",
            "Calculated Class",
            "Locked",
            "On Bubble",
            "Movement",
            "Final Score",
            "Delta to Benchmark",
            "Qualifying Score",
            "Finishing Score",
            "Racecraft Score",
            "iRating Score",
            "Steward Adj",
            "Races",
            "Avg Quali Deficit %",
            "Avg Race Pace Deficit %",
            "Avg Finish",
            "Pos +/-",
            "Incidents",
            "Inc/Lap",
            "iRating",
            "Steward Notes",
        ]
    )
    for d in drivers:
        writer.writerow(
            [
                d["rank"],
                d["driver_name"],
                d.get("cust_id") or "",
                d.get("current_league_class") or "Unassigned",
                d["assigned_class"],
                d["calculated_class"],
                "Yes" if d["is_locked"] else "No",
                "Yes" if d["on_bubble"] else "No",
                d["movement"],
                f"{d['final_score']:.2f}",
                f"{d['delta_to_cutoff']:+.2f}",
                f"{d['quali_score']:.2f}" if d["quali_score"] is not None else "",
                f"{d['finishing_score']:.2f}",
                f"{d['racecraft_score']:.2f}",
                f"{d['irating_score']:.2f}" if d.get("irating_score") is not None else "",
                f"{d['steward_adjustment']:+.2f}",
                d["races_count"],
                f"{d['avg_quali_deficit_pct']:.3f}%" if d["avg_quali_deficit_pct"] is not None else "",
                f"{d['avg_race_pace_deficit_pct']:.3f}%" if d["avg_race_pace_deficit_pct"] is not None else "",
                f"{d['avg_finish_pos']:.2f}",
                f"{d['total_pos_delta']:+d}",
                d["total_incidents"],
                f"{d['avg_inc_per_lap']:.3f}",
                d.get("latest_irating") or "",
                d.get("steward_notes") or "",
            ]
        )
    return output.getvalue()


def export_standings_json(
    evaluation: dict[str, Any],
    season_name: str = "",
    mode: str = "season",
    session_evaluations: dict[str, Any] | None = None,
    series_class: str = "GT3",
    classes_payload: dict[str, Any] | None = None,
    seasons_payload: dict[str, Any] | None = None,
    seasons_order: list[str] | None = None,
    compact: bool = False,
    series_id: str = "imsa",
    series_meta: Optional[dict[str, Any]] = None,
) -> str:
    """Serialize full evaluation snapshot (with all seasons, classes, and per-race breakdowns) to JSON."""
    payload: dict[str, Any] = {
        "series_id": series_id,
        "series_meta": series_meta,
        "season_name": season_name or "GridBalance League",
        "mode": mode,
        "series_class": (series_class or "GT3").upper(),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        **evaluation,
    }
    if seasons_payload:
        payload["seasons"] = seasons_payload
        payload["seasons_order"] = seasons_order or list(seasons_payload.keys())
        if not compact:
            if session_evaluations is not None:
                payload["session_evaluations"] = session_evaluations
            if classes_payload:
                payload["classes"] = classes_payload
    else:
        if session_evaluations is not None:
            payload["session_evaluations"] = session_evaluations
        if classes_payload:
            payload["classes"] = classes_payload
    if compact:
        return json.dumps(payload, separators=(",", ": "))
    return json.dumps(payload, indent=2)


def export_standalone_webpage(
    template_html: str,
    season_name: str,
    evaluation: dict[str, Any],
    mode: str = "season",
    session_evaluations: dict[str, Any] | None = None,
    power_ranking_js: str = "",
    series_class: str = "GT3",
    classes_payload: dict[str, Any] | None = None,
    seasons_payload: dict[str, Any] | None = None,
    seasons_order: list[str] | None = None,
    series_id: str = "imsa",
    series_meta: Optional[dict[str, Any]] = None,
) -> str:
    """Build a single self-contained read-only HTML webpage with all seasons & PNG engine embedded."""
    snapshot_json = export_standings_json(
        evaluation,
        season_name=season_name,
        mode=mode,
        session_evaluations=session_evaluations,
        series_class=series_class,
        classes_payload=classes_payload,
        seasons_payload=seasons_payload,
        seasons_order=seasons_order,
        compact=True,
        series_id=series_id,
        series_meta=series_meta,
    )
    safe_json = snapshot_json.replace("</", "<\\/")
    html = template_html.replace("__EMBEDDED_SNAPSHOT_JSON__", safe_json, 1)
    if power_ranking_js:
        html = html.replace("__POWER_RANKING_JS__", power_ranking_js, 1)
    return html


def export_discord_roster(
    season_name: str,
    evaluation: dict[str, Any],
    series_class: str = "GT3",
    series_name: str = "IMSA",
) -> str:
    """Format a clean Discord-ready announcement for 2-tier, 3-tier, or Rack & Stack standings."""
    gp = evaluation["goalpost"]
    ew = evaluation["effective_weights"]
    drivers = evaluation.get("drivers", [])
    sclass = (series_class or "GT3").upper()
    tiers = _resolve_tiers(evaluation, sclass)

    if len(tiers) < 2:
        top_score = drivers[0]["final_score"] if drivers else 0.0
        lines: list[str] = [
            f"**{series_name} {sclass} Power Standings — {season_name}**",
            (
                f"Field Mean: **{gp['mean']:.2f} pts** | "
                f"Weights: Quali {ew['qualifying_pct']:.0f}% / Finish {ew['finishing_pct']:.0f}% / "
                f"Racecraft {ew['racecraft_pct']:.0f}% / iR {ew.get('irating_pct', 0):.0f}%"
            ),
            "",
            f"__**{sclass} RACK & STACK ({len(drivers)} drivers)**__",
            "```",
        ]
        for d in drivers:
            gap_str = "LEADER" if d["rank"] == 1 else f"{d['final_score'] - top_score:+.2f}"
            lines.append(
                f"#{d['rank']:>2}  {d['driver_name']:<24}  {d['final_score']:>6.2f} pts  ({gap_str:>6})"
            )
        lines.append("```")
        return "\n".join(lines)

    if len(tiers) == 3 and gp.get("cutoff_lower") is not None:
        bm_str = (
            f"Benchmarks: **{tiers[0]} ≥ {gp['cutoff']:.2f}** / "
            f"**{tiers[1]} ≥ {gp['cutoff_lower']:.2f} pts** "
            f"({gp['mode'].replace('_', ' ').title()})"
        )
    else:
        bm_str = f"Benchmark Score: **{gp['cutoff']:.2f} pts** ({gp['mode'].replace('_', ' ').title()})"

    lines = [
        f"**{series_name} Driver Placement Report — {season_name}**",
        (
            f"{bm_str} | "
            f"Weights: Quali {ew['qualifying_pct']:.0f}% / Finish {ew['finishing_pct']:.0f}% / "
            f"Racecraft {ew['racecraft_pct']:.0f}% / iR {ew.get('irating_pct', 0):.0f}%"
        ),
    ]

    for tier in tiers:
        grp = [d for d in drivers if d["assigned_class"] == tier]
        lines.extend(["", f"__**{tier.upper()} ({len(grp)} drivers)**__", "```"])
        for d in grp:
            flags = ""
            if d["movement"] == "promoted":
                flags += " [UP]"
            elif d["movement"] == "relegated":
                flags += " [DOWN]"
            if d["on_bubble"]:
                flags += " [BUBBLE]"
            if d["is_locked"]:
                flags += " [LOCK]"
            lines.append(
                f"#{d['rank']:>2}  {d['driver_name']:<24}  {d['final_score']:>6.2f} pts  "
                f"({d['delta_to_cutoff']:>+6.2f}){flags}"
            )
        lines.append("```")
    return "\n".join(lines)


def export_preseason_csv(evaluation: dict[str, Any]) -> str:
    """Serialize Pre-Season Testing Pace + iRating ballpark standings to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Rank",
            "Driver",
            "Cust ID",
            "Current League Class",
            "Projected Class",
            "Calculated Class",
            "Locked",
            "On Bubble",
            "Final Score",
            "Delta to Benchmark",
            "Pace Score",
            "Avg Pace Deficit %",
            "iRating Score",
            "iRating",
            "Testing Sessions",
            "Total Laps",
            "Steward Notes",
        ]
    )
    for d in evaluation.get("drivers", []):
        writer.writerow(
            [
                d["rank"],
                d["driver_name"],
                d.get("cust_id") or "",
                d.get("current_league_class") or "Unassigned",
                d["assigned_class"],
                d["calculated_class"],
                "Yes" if d["is_locked"] else "No",
                "Yes" if d["on_bubble"] else "No",
                f"{d['final_score']:.2f}",
                f"{d['delta_to_cutoff']:+.2f}",
                f"{d['pace_score']:.2f}" if d.get("pace_score") is not None else "",
                f"{d['avg_pace_deficit_pct']:.3f}%" if d.get("avg_pace_deficit_pct") is not None else "",
                f"{d['irating_score']:.2f}" if d.get("irating_score") is not None else "",
                d.get("latest_irating") or "",
                d["sessions_count"],
                d["total_laps"],
                d.get("steward_notes") or "",
            ]
        )
    return output.getvalue()


def export_preseason_discord(
    season_name: str,
    evaluation: dict[str, Any],
    series_name: str = "IMSA",
) -> str:
    """Format a Discord announcement for Pre-Season Testing ballpark placements."""
    gp = evaluation["goalpost"]
    ew = evaluation["effective_weights"]
    drivers = evaluation.get("drivers", [])
    tiers = _resolve_tiers(evaluation, "GT3") or ["GTD Pro", "GTD"]

    if len(tiers) == 3 and gp.get("cutoff_lower") is not None:
        bm_str = (
            f"Benchmarks: **{tiers[0]} ≥ {gp['cutoff']:.2f}** / "
            f"**{tiers[1]} ≥ {gp['cutoff_lower']:.2f} pts** "
            f"({gp['mode'].replace('_', ' ').title()})"
        )
    else:
        bm_str = f"Benchmark Score: **{gp['cutoff']:.2f} pts** ({gp['mode'].replace('_', ' ').title()})"

    lines: list[str] = [
        f"**{series_name} Pre-Season Testing Ballpark — {season_name}**",
        (
            f"{bm_str} | "
            f"Weights: Pace {ew['pace_pct']:.0f}% / iRating {ew['irating_pct']:.0f}%"
        ),
    ]
    for tier in tiers:
        grp = [d for d in drivers if d["assigned_class"] == tier]
        lines.extend(["", f"__**PROJECTED {tier.upper()} ({len(grp)} drivers)**__", "```"])
        for d in grp:
            flags = " [BUBBLE]" if d["on_bubble"] else ""
            ir_str = f"{d['latest_irating']} iR" if d.get("latest_irating") else "--"
            lines.append(
                f"#{d['rank']:>2}  {d['driver_name']:<24}  {d['final_score']:>6.2f} pts  ({ir_str}){flags}"
            )
        lines.append("```")
    return "\n".join(lines)
