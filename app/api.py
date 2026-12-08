"""PyWebView JS-to-Python API bridge for GridBalance."""

from __future__ import annotations

import base64
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Optional

from app.database import Database
from app.exporters import (
    export_discord_roster,
    export_preseason_csv,
    export_preseason_discord,
    export_standalone_webpage,
    export_standings_csv,
    export_standings_json,
)
from app.models import (
    PreseasonConfig,
    RaceEntry,
    RaceSession,
    ScoringConfig,
)
from app.parser import (
    classify_imsa_entry,
    detect_and_parse_content,
    detect_and_parse_file,
    make_driver_key,
    parse_lap_time,
    split_entries_by_imsa_class,
)
from app.scoring import evaluate_preseason, evaluate_season
from app.series import (
    compare_tiers,
    default_goalpost_overrides,
    get_class_def,
    get_series,
    list_series_defs,
    normalize_class_for_series,
    normalize_series_id,
)


def get_resource_dir() -> Path:
    """Resolve bundled resource directory (works both in dev and PyInstaller frozen .exe)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_default_db_path() -> Path:
    """Store SQLite DB beside the executable (portable) or inside workspace in dev."""
    base = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent.parent
    )
    return base / "gridbalance_data.db"


class DesktopAPI:
    """Exposed to the frontend via `window.pywebview.api`."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._window: Any = None
        self._last_uploaded_content: Optional[tuple[str, str]] = None
        self._active_series_id: str = self.db.get_active_series()

    def attach_window(self, window: Any) -> None:
        self._window = window

    def _resolve_series(self, series_id: Optional[str]) -> str:
        if series_id is not None and str(series_id).strip():
            return normalize_series_id(series_id)
        return self._active_series_id

    # ── Series Switching ──────────────────────────────────────────────────────

    def switch_series(self, series_id: str) -> dict[str, Any]:
        """Switch active racing series, persist selection, and return its full state."""
        sid = self.db.set_active_series(series_id)
        self._active_series_id = sid
        sdef = get_series(sid)
        state = self.get_state(
            season_name=None, series_class=sdef.default_class, series_id=sid
        )
        state["import_message"] = f"Switched series to {sdef.name}."
        return state

    # ── Bootstrap & Evaluation ────────────────────────────────────────────────

    def _build_roster(
        self,
        profiles: dict[str, Any],
        evaluation: dict[str, Any],
        series_class: str = "GT3",
        series_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Build league roster strictly scoped to the active series & class."""
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        cdef = get_class_def(sid, sclass)
        tiers = cdef.tiers
        eval_by_key = {d["driver_key"]: d for d in evaluation.get("drivers", [])}
        telemetry = self.db.get_driver_latest_telemetry(
            series_class=sclass, series_id=sid
        )
        membership = self.db.get_driver_class_membership(series_id=sid)
        roster: list[dict[str, Any]] = []

        for dkey, prof in profiles.items():
            drv_classes = membership.get(dkey, set())
            if sclass == "GT3":
                if (
                    drv_classes
                    and "GT3" not in drv_classes
                    and not prof.current_league_class
                ):
                    continue
            else:
                if sclass not in drv_classes and dkey not in eval_by_key:
                    continue
            ev_d = eval_by_key.get(dkey)
            tel = telemetry.get(dkey, {})
            cur_cls = prof.current_league_class if prof.current_league_class in tiers else None
            gp_cls = ev_d["assigned_class"] if ev_d and ev_d.get("assigned_class") in tiers else None

            if not prof.active:
                status = "inactive"
            elif not ev_d:
                status = "no_races"
            elif not tiers:
                status = "match"
            elif not cur_cls:
                status = "unassigned"
            else:
                cmp_res = compare_tiers(cur_cls, gp_cls, tiers)
                if cmp_res == "promoted":
                    status = "promote"
                elif cmp_res == "relegated":
                    status = "relegate"
                else:
                    status = "match"

            roster.append(
                {
                    "driver_key": dkey,
                    "driver_name": prof.driver_name,
                    "cust_id": prof.cust_id,
                    "active": prof.active,
                    "car_name": (
                        ev_d["car_name"]
                        if ev_d and ev_d.get("car_name")
                        else tel.get("latest_car", "")
                    ),
                    "latest_irating": (
                        ev_d["latest_irating"]
                        if ev_d and ev_d.get("latest_irating") is not None
                        else tel.get("latest_irating")
                    ),
                    "season_races": ev_d["races_count"] if ev_d else 0,
                    "total_races": tel.get("total_races", 0),
                    "current_league_class": cur_cls,
                    "goalpost_class": gp_cls,
                    "final_score": ev_d["final_score"] if ev_d else None,
                    "delta_to_cutoff": ev_d["delta_to_cutoff"] if ev_d else None,
                    "on_bubble": ev_d["on_bubble"] if ev_d else False,
                    "locked_class": prof.locked_class if prof.locked_class in tiers else None,
                    "steward_adjustment": prof.steward_adjustment,
                    "steward_notes": prof.steward_notes,
                    "placement_status": status,
                }
            )

        roster.sort(
            key=lambda r: (
                0 if r["active"] else 1,
                0 if r["final_score"] is not None else 1,
                -(r["final_score"] or 0.0),
                r["driver_name"].lower(),
            )
        )
        return roster

    def _resolve_prior_season(
        self,
        seasons: list[str],
        active_season: str,
        series_class: str = "GT3",
        series_id: Optional[str] = None,
    ) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]], Optional[str]]:
        """Resolve the most recent preceding season within the same series & class."""
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        cdef = get_class_def(sid, sclass)
        if active_season not in seasons:
            return None, None, None
        idx = seasons.index(active_season)
        for cand in reversed(seasons[:idx]):
            cand_sessions = self.db.list_sessions(
                cand,
                include_entries=True,
                session_type="race",
                series_class=sclass,
                series_id=sid,
            )
            cand_profiles = self.db.get_driver_profiles(
                cand, series_class=sclass, series_id=sid
            )
            has_races = any(s.included and s.entries for s in cand_sessions)
            has_roster = any(
                p.current_league_class for p in cand_profiles.values()
            )
            if has_races or has_roster:
                cand_eval = None
                if has_races:
                    cand_cfg = self.db.get_config(
                        cand, series_class=sclass, series_id=sid
                    )
                    cand_eval = evaluate_season(
                        cand_sessions,
                        cand_profiles,
                        cand_cfg,
                        season_name=cand,
                        tiers=cdef.tiers,
                    )
                return cand_eval, cand_profiles, cand
        return None, None, None

    def _evaluate_with_prior_season(
        self,
        seasons: list[str],
        active_season: str,
        sessions: list[RaceSession],
        profiles: dict[str, Any],
        config: ScoringConfig,
        series_class: str = "GT3",
        prior_context: Optional[
            tuple[Optional[dict[str, Any]], Optional[dict[str, Any]], Optional[str]]
        ] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        cdef = get_class_def(sid, sclass)
        prev_eval, prev_profiles, prev_name = (
            prior_context
            if prior_context is not None
            else self._resolve_prior_season(
                seasons, active_season, series_class=sclass, series_id=sid
            )
        )
        ev = evaluate_season(
            sessions,
            profiles,
            config,
            season_name=active_season,
            prev_season_eval=prev_eval,
            prev_season_name=prev_name,
            prev_season_profiles=prev_profiles,
            tiers=cdef.tiers,
        )
        ev["series_class"] = sclass
        ev["series_id"] = sid
        return ev

    def _build_per_session_evals(
        self,
        sessions: list[RaceSession],
        profiles: dict[str, Any],
        config: ScoringConfig | PreseasonConfig,
        *,
        is_preseason: bool = False,
        prior_context: Optional[
            tuple[Optional[dict[str, Any]], Optional[dict[str, Any]], Optional[str]]
        ] = None,
        series_id: Optional[str] = None,
        series_class: Optional[str] = None,
    ) -> dict[str, dict[str, Any]]:
        sid = self._resolve_series(series_id)
        sdef = get_series(sid)
        per_sess: dict[str, dict[str, Any]] = {}
        if is_preseason:
            ps_tiers = sdef.preseason_class().tiers
            single_cfg = replace(
                config,
                history_mode="all",
                drop_worst_sessions=0,
                min_sessions_for_goalpost=1,
            )
            for s in sessions:
                if not s.entries or s.id is None:
                    continue
                s_copy = replace(s, included=True)
                ev = evaluate_preseason(
                    [s_copy], profiles, single_cfg, tiers=ps_tiers
                )
                ev["series_id"] = sid
                ev["session_meta"] = {
                    "id": s.id,
                    "round_number": s.round_number,
                    "event_name": s.event_name,
                    "track_name": s.track_name,
                    "event_date": s.event_date,
                }
                per_sess[str(s.id)] = ev
        else:
            prev_eval, prev_profiles, prev_name = (
                prior_context if prior_context is not None else (None, None, None)
            )
            single_cfg = replace(
                config,
                history_mode="all",
                drop_worst_races=0,
                min_races_for_goalpost=1,
            )
            for s in sessions:
                if not s.entries or s.id is None:
                    continue
                s_copy = replace(s, included=True)
                cls = normalize_class_for_series(sid, series_class or s.series_class)
                cdef = get_class_def(sid, cls)
                ev = evaluate_season(
                    [s_copy],
                    profiles,
                    single_cfg,
                    season_name=s.season_name or s.event_name,
                    prev_season_eval=prev_eval,
                    prev_season_name=prev_name,
                    prev_season_profiles=prev_profiles,
                    tiers=cdef.tiers,
                )
                ev["series_class"] = cls
                ev["series_id"] = sid
                ev["session_meta"] = {
                    "id": s.id,
                    "round_number": s.round_number,
                    "event_name": s.event_name,
                    "track_name": s.track_name,
                    "event_date": s.event_date,
                    "series_class": cls,
                }
                per_sess[str(s.id)] = ev
        return per_sess

    def get_state(
        self,
        season_name: Optional[str] = None,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        if series_id is not None and str(series_id).strip():
            self._active_series_id = sid
        sdef = get_series(sid)
        sclass = normalize_class_for_series(sid, series_class)
        cdef = get_class_def(sid, sclass)
        ps_cls = sdef.preseason_class()

        seasons = self.db.list_seasons(series_id=sid)
        active_season = season_name if season_name in seasons else seasons[0]
        sessions = self.db.list_sessions(
            active_season,
            include_entries=True,
            session_type="race",
            series_class=sclass,
            series_id=sid,
        )
        preseason_sessions = self.db.list_sessions(
            active_season,
            include_entries=True,
            session_type="preseason",
            series_class=ps_cls.id,
            series_id=sid,
        )
        profiles = self.db.get_driver_profiles(
            active_season, series_class=sclass, series_id=sid
        )
        ps_profiles = (
            profiles
            if sclass == ps_cls.id
            else self.db.get_driver_profiles(
                active_season, series_class=ps_cls.id, series_id=sid
            )
        )
        config = self.db.get_config(
            active_season, series_class=sclass, series_id=sid
        )
        preseason_config = self.db.get_preseason_config(
            active_season, series_id=sid
        )
        prior_ctx = self._resolve_prior_season(
            seasons, active_season, series_class=sclass, series_id=sid
        )
        evaluation = self._evaluate_with_prior_season(
            seasons,
            active_season,
            sessions,
            profiles,
            config,
            series_class=sclass,
            prior_context=prior_ctx,
            series_id=sid,
        )
        session_evaluations = self._build_per_session_evals(
            sessions,
            profiles,
            config,
            is_preseason=False,
            prior_context=prior_ctx,
            series_id=sid,
            series_class=sclass,
        )
        preseason_evaluation = evaluate_preseason(
            preseason_sessions,
            ps_profiles,
            preseason_config,
            tiers=ps_cls.tiers,
        )
        preseason_evaluation["series_id"] = sid
        preseason_session_evaluations = self._build_per_session_evals(
            preseason_sessions,
            ps_profiles,
            preseason_config,
            is_preseason=True,
            series_id=sid,
        )
        presets = self.db.get_presets(series_id=sid)
        roster = self._build_roster(
            profiles, evaluation, series_class=sclass, series_id=sid
        )
        class_counts = self.db.get_class_session_counts(
            active_season, "race", series_id=sid
        )

        def _sess_summary(s: RaceSession) -> dict[str, Any]:
            return {
                "id": s.id,
                "season_name": s.season_name,
                "round_number": s.round_number,
                "event_name": s.event_name,
                "track_name": s.track_name,
                "event_date": s.event_date,
                "subsession_id": s.subsession_id,
                "source_format": s.source_format,
                "notes": s.notes,
                "included": s.included,
                "session_type": s.session_type,
                "series_class": normalize_class_for_series(sid, s.series_class),
                "entry_count": len(s.entries),
            }

        return {
            "active_series": sid,
            "series_meta": sdef.to_dict(),
            "series_list": [sd.to_dict() for sd in list_series_defs()],
            "active_class_meta": cdef.to_dict(series_id=sdef.id),
            "seasons": seasons,
            "active_season": active_season,
            "active_class": sclass,
            "class_counts": class_counts,
            "sessions": [_sess_summary(s) for s in sessions],
            "preseason_sessions": [_sess_summary(s) for s in preseason_sessions],
            "presets": presets,
            "evaluation": evaluation,
            "session_evaluations": session_evaluations,
            "preseason_evaluation": preseason_evaluation,
            "preseason_session_evaluations": preseason_session_evaluations,
            "roster": roster,
            "db_path": str(self.db.db_path),
        }

    def preview_config(
        self,
        season_name: str,
        config_dict: dict[str, Any],
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Fast in-memory recalculation while dragging sliders."""
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        seasons = self.db.list_seasons(series_id=sid)
        config = ScoringConfig.from_dict(config_dict)
        sessions = self.db.list_sessions(
            season_name,
            include_entries=True,
            session_type="race",
            series_class=sclass,
            series_id=sid,
        )
        profiles = self.db.get_driver_profiles(
            season_name, series_class=sclass, series_id=sid
        )
        prior_ctx = self._resolve_prior_season(
            seasons, season_name, series_class=sclass, series_id=sid
        )
        evaluation = self._evaluate_with_prior_season(
            seasons,
            season_name,
            sessions,
            profiles,
            config,
            series_class=sclass,
            prior_context=prior_ctx,
            series_id=sid,
        )
        return {
            "active_series": sid,
            "active_class": sclass,
            "evaluation": evaluation,
            "session_evaluations": self._build_per_session_evals(
                sessions,
                profiles,
                config,
                is_preseason=False,
                prior_context=prior_ctx,
                series_id=sid,
                series_class=sclass,
            ),
            "roster": self._build_roster(
                profiles, evaluation, series_class=sclass, series_id=sid
            ),
        }

    def preview_preseason_config(
        self,
        season_name: str,
        config_dict: dict[str, Any],
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Fast in-memory recalculation for Pre-Season Testing sliders."""
        sid = self._resolve_series(series_id)
        ps_cls = get_series(sid).preseason_class()
        config = PreseasonConfig.from_dict(config_dict)
        sessions = self.db.list_sessions(
            season_name,
            include_entries=True,
            session_type="preseason",
            series_class=ps_cls.id,
            series_id=sid,
        )
        profiles = self.db.get_driver_profiles(
            season_name, series_class=ps_cls.id, series_id=sid
        )
        ev = evaluate_preseason(sessions, profiles, config, tiers=ps_cls.tiers)
        ev["series_id"] = sid
        return {
            "preseason_evaluation": ev,
            "preseason_session_evaluations": self._build_per_session_evals(
                sessions, profiles, config, is_preseason=True, series_id=sid
            ),
        }

    def save_preseason_config(
        self,
        season_name: str,
        config_dict: dict[str, Any],
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        config = PreseasonConfig.from_dict(config_dict)
        self.db.save_preseason_config(config, season_name, series_id=sid)
        return self.get_state(season_name, series_id=sid)

    def reset_preseason_config(
        self, season_name: str, series_id: Optional[str] = None
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        ps_cls = get_series(sid).preseason_class()
        default_cfg = PreseasonConfig.from_dict(
            default_goalpost_overrides(ps_cls.tiers)
        )
        self.db.save_preseason_config(default_cfg, season_name, series_id=sid)
        return self.get_state(season_name, series_id=sid)

    def save_config(
        self,
        season_name: str,
        config_dict: dict[str, Any],
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        config = ScoringConfig.from_dict(config_dict)
        self.db.save_config(config, season_name, series_class=sclass, series_id=sid)
        return self.get_state(season_name, series_class=sclass, series_id=sid)

    def reset_config(
        self,
        season_name: str,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        cdef = get_class_def(sid, sclass)
        default_cfg = ScoringConfig.from_dict(
            default_goalpost_overrides(cdef.tiers)
        )
        self.db.save_config(
            default_cfg, season_name, series_class=sclass, series_id=sid
        )
        return self.get_state(season_name, series_class=sclass, series_id=sid)

    def save_preset(
        self,
        season_name: str,
        preset_name: str,
        config_dict: dict[str, Any],
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        config = ScoringConfig.from_dict(config_dict)
        self.db.save_custom_preset(preset_name, config, series_id=sid)
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    def delete_preset(
        self,
        season_name: str,
        preset_name: str,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        self.db.delete_custom_preset(preset_name, series_id=sid)
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    # ── Seasons ───────────────────────────────────────────────────────────────

    def create_season(
        self,
        name: str,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        created = self.db.create_season(name, series_id=sid)
        return self.get_state(created, series_class=series_class, series_id=sid)

    def rename_season(
        self,
        old_name: str,
        new_name: str,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        renamed = self.db.rename_season(old_name, new_name, series_id=sid)
        state = self.get_state(renamed, series_class=series_class, series_id=sid)
        state["import_message"] = f"Renamed season to '{renamed}'."
        return state

    def delete_season(
        self,
        name: str,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        self.db.delete_season(name, series_id=sid)
        state = self.get_state(series_class=series_class, series_id=sid)
        state["import_message"] = f"Deleted season '{name}'."
        return state

    # ── File Import (Native Dialog & Drag-and-Drop) ───────────────────────────

    def pick_and_preview_file(
        self,
        season_name: str,
        session_type: str = "race",
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        if self._window is None:
            return {
                "cancelled": True,
                "error": "Native file dialog unavailable in headless mode.",
            }

        import webview

        file_types = ("iRacing Results (*.csv;*.json)", "All files (*.*)")
        selected = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            allow_multiple=False,
            file_types=file_types,
        )
        if not selected:
            return {"cancelled": True}

        file_path = (
            selected[0] if isinstance(selected, (list, tuple)) else str(selected)
        )
        return self.preview_file_path(
            season_name,
            file_path,
            session_type=session_type,
            series_class=series_class,
            series_id=series_id,
        )

    def _filter_detected_classes_for_series(
        self, detected: dict[str, int], series_id: str
    ) -> dict[str, int]:
        allowed = set(get_series(series_id).allowed_import_classes)
        return {k: v for k, v in detected.items() if k in allowed and v > 0}

    def preview_file_path(
        self,
        season_name: str,
        file_path: str,
        car_class_filter: Optional[str] = None,
        session_type: str = "race",
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sdef = get_series(sid)
        sclass = normalize_class_for_series(sid, series_class)
        parsed = detect_and_parse_file(file_path, car_class_filter=car_class_filter)
        self._last_uploaded_content = None
        stype = "preseason" if session_type == "preseason" else "race"
        preview_dict = parsed.to_dict()
        preview_dict["detected_imsa_classes"] = self._filter_detected_classes_for_series(
            parsed.detected_imsa_classes, sid
        )
        return {
            "cancelled": False,
            "file_path": file_path,
            "filename": Path(file_path).name,
            "session_type": stype,
            "series_id": sid,
            "series_class": sclass,
            "suggested_round": self.db.next_round_number(
                season_name, stype, sclass, series_id=sid
            ),
            "suggested_race_round": self.db.next_round_number(
                season_name, "race", sclass, series_id=sid
            ),
            "suggested_preseason_round": self.db.next_round_number(
                season_name, "preseason", sdef.preseason_class().id, series_id=sid
            ),
            "preview": preview_dict,
        }

    def preview_dropped_file(
        self,
        season_name: str,
        filename: str,
        content: str,
        car_class_filter: Optional[str] = None,
        session_type: str = "race",
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sdef = get_series(sid)
        sclass = normalize_class_for_series(sid, series_class)
        self._last_uploaded_content = (filename, content)
        parsed = detect_and_parse_content(
            content, filename=filename, car_class_filter=car_class_filter
        )
        stype = "preseason" if session_type == "preseason" else "race"
        preview_dict = parsed.to_dict()
        preview_dict["detected_imsa_classes"] = self._filter_detected_classes_for_series(
            parsed.detected_imsa_classes, sid
        )
        return {
            "cancelled": False,
            "file_path": None,
            "filename": filename,
            "session_type": stype,
            "series_id": sid,
            "series_class": sclass,
            "suggested_round": self.db.next_round_number(
                season_name, stype, sclass, series_id=sid
            ),
            "suggested_race_round": self.db.next_round_number(
                season_name, "race", sclass, series_id=sid
            ),
            "suggested_preseason_round": self.db.next_round_number(
                season_name, "preseason", sdef.preseason_class().id, series_id=sid
            ),
            "preview": preview_dict,
        }

    def refilter_preview(
        self,
        season_name: str,
        file_path: Optional[str],
        car_class_filter: Optional[str],
        session_type: str = "race",
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        if file_path:
            return self.preview_file_path(
                season_name,
                file_path,
                car_class_filter,
                session_type=session_type,
                series_class=series_class,
                series_id=series_id,
            )
        if self._last_uploaded_content:
            fname, content = self._last_uploaded_content
            return self.preview_dropped_file(
                season_name,
                fname,
                content,
                car_class_filter,
                session_type=session_type,
                series_class=series_class,
                series_id=series_id,
            )
        raise ValueError("No active import preview to re-filter.")

    def commit_import(
        self,
        season_name: str,
        payload: dict[str, Any],
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Save previewed import as Race round(s), Pre-Season test, or Qualifying merge inside the active series."""
        sid = self._resolve_series(series_id or payload.get("series_id"))
        sdef = get_series(sid)
        active_class = normalize_class_for_series(sid, payload.get("series_class"))
        allowed_classes = sdef.allowed_import_classes

        file_path = payload.get("file_path")
        car_class_filter = payload.get("car_class_filter")
        if file_path:
            parsed = detect_and_parse_file(file_path, car_class_filter=car_class_filter)
        elif self._last_uploaded_content:
            fname, content = self._last_uploaded_content
            parsed = detect_and_parse_content(
                content, filename=fname, car_class_filter=car_class_filter
            )
        else:
            raise ValueError("No import data loaded.")

        merge_session_id = payload.get("merge_quali_session_id")
        if merge_session_id:
            updated = self.db.merge_qualifying_into_session(
                int(merge_session_id), parsed.entries, series_id=sid
            )
            state = self.get_state(
                season_name, series_class=active_class, series_id=sid
            )
            state["import_message"] = (
                f"Merged qualifying times for {updated} driver(s) into session."
            )
            return state

        stype = "preseason" if payload.get("session_type") == "preseason" else "race"
        explicit_round = payload.get("round_number")
        event_name_in = (payload.get("event_name") or parsed.event_name or "").strip()
        track_name = (payload.get("track_name") or parsed.track_name or "").strip()
        event_date = (payload.get("event_date") or parsed.event_date or "").strip()
        notes = (payload.get("notes") or "").strip()

        detected_for_series = self._filter_detected_classes_for_series(
            parsed.detected_imsa_classes, sid
        )

        # Auto-classify multi-class files into the active series's classes simultaneously
        auto_split = stype == "race" and (
            car_class_filter == "__auto_imsa__"
            or (not car_class_filter and bool(detected_for_series))
        )
        if auto_split:
            buckets = split_entries_by_imsa_class(
                parsed.entries,
                fallback_class=active_class,
                allowed_classes=allowed_classes,
            )
            if not buckets:
                cls_list = ", ".join(allowed_classes)
                raise ValueError(
                    f"No {cls_list} drivers were detected in this file for {sdef.name}. Choose a manual class filter if needed."
                )
            imported_parts: list[str] = []
            total_routed = 0
            for cls in allowed_classes:
                cls_entries = buckets.get(cls)
                if not cls_entries:
                    continue
                total_routed += len(cls_entries)
                rnd = int(
                    explicit_round
                    or self.db.next_round_number(
                        season_name, "race", cls, series_id=sid
                    )
                )
                ename = event_name_in or f"Round {rnd}"
                self.db.add_session(
                    RaceSession(
                        id=None,
                        season_name=season_name,
                        round_number=rnd,
                        event_name=ename,
                        track_name=track_name,
                        event_date=event_date,
                        subsession_id=parsed.subsession_id,
                        source_format=parsed.source_format,
                        notes=notes,
                        included=True,
                        session_type="race",
                        series_class=cls,
                        entries=cls_entries,
                    ),
                    series_id=sid,
                )
                imported_parts.append(f"{len(cls_entries)} {cls}")

            skipped = len(parsed.entries) - total_routed
            skip_note = f" ({skipped} other-class skipped)" if skipped > 0 else ""
            ret_class = (
                active_class
                if active_class in buckets
                else next(iter(buckets.keys()), active_class)
            )
            state = self.get_state(
                season_name, series_class=ret_class, series_id=sid
            )
            state["import_message"] = (
                f"[{sdef.short_name}] Auto-classified {event_name_in or 'Race'}: "
                + " · ".join(imported_parts)
                + f" drivers.{skip_note}"
            )
            return state

        # Pre-Season Testing: keep GT3 (preseason class) drivers if multi-class file imported
        ps_cls_id = sdef.preseason_class().id
        import_entries = parsed.entries
        if stype == "preseason" and (
            car_class_filter in ("__auto_imsa__", None)
            and len(parsed.detected_imsa_classes) > 1
        ):
            gt3_only = split_entries_by_imsa_class(
                parsed.entries, fallback_class=None, allowed_classes=(ps_cls_id,)
            ).get(ps_cls_id, [])
            if gt3_only:
                import_entries = gt3_only

        target_class = ps_cls_id if stype == "preseason" else active_class
        if stype == "race":
            if car_class_filter in ("__imsa_GT3__", "__imsa_LMP2__", "__imsa_GTP__"):
                cand = car_class_filter.replace("__imsa_", "").replace("__", "")
                if cand in allowed_classes:
                    target_class = cand
            elif payload.get("target_series_class"):
                target_class = normalize_class_for_series(
                    sid, payload.get("target_series_class")
                )
            elif import_entries:
                detected_set = {
                    classify_imsa_entry(
                        e.car_class, e.car_name, fallback_class=active_class
                    )
                    for e in import_entries
                }
                detected_set = {c for c in detected_set if c in allowed_classes}
                if len(detected_set) == 1:
                    target_class = next(iter(detected_set))

        round_num = int(
            explicit_round
            or self.db.next_round_number(
                season_name, stype, target_class, series_id=sid
            )
        )
        default_label = (
            f"Test {round_num}" if stype == "preseason" else f"Round {round_num}"
        )
        event_name = event_name_in or default_label

        session = RaceSession(
            id=None,
            season_name=season_name,
            round_number=round_num,
            event_name=event_name,
            track_name=track_name,
            event_date=event_date,
            subsession_id=parsed.subsession_id,
            source_format=parsed.source_format,
            notes=notes,
            included=True,
            session_type=stype,
            series_class=target_class,
            entries=import_entries,
        )
        self.db.add_session(session, series_id=sid)
        state = self.get_state(
            season_name, series_class=target_class, series_id=sid
        )
        prefix = "Pre-Season Test" if stype == "preseason" else f"{target_class} Round"
        state["import_message"] = (
            f"[{sdef.short_name}] Imported {prefix} {round_num} ({event_name}) with {len(import_entries)} drivers."
        )
        return state

    # ── Session & Entry Management ────────────────────────────────────────────

    def get_session_details(
        self, session_id: int, series_id: Optional[str] = None
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sess = self.db.get_session(int(session_id), series_id=sid)
        if not sess:
            raise ValueError("Session not found.")
        return sess.to_dict()

    def update_session(
        self,
        season_name: str,
        session_id: int,
        updates: dict[str, Any],
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        self.db.update_session_meta(
            int(session_id),
            round_number=updates.get("round_number"),
            event_name=updates.get("event_name"),
            track_name=updates.get("track_name"),
            event_date=updates.get("event_date"),
            included=updates.get("included"),
            notes=updates.get("notes"),
            series_id=sid,
        )
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    def delete_session(
        self,
        season_name: str,
        session_id: int,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        self.db.delete_session(int(session_id), series_id=sid)
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    def update_entry(
        self,
        season_name: str,
        entry_id: int,
        updates: dict[str, Any],
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        cleaned: dict[str, Any] = {}
        for field_name in ("qualify_time", "avg_lap_time", "best_lap_time"):
            if field_name in updates:
                val = updates[field_name]
                cleaned[field_name] = (
                    parse_lap_time(val) if val not in (None, "") else None
                )
        for int_field in (
            "start_pos",
            "finish_pos",
            "laps_completed",
            "incidents",
            "irating",
        ):
            if int_field in updates:
                val = updates[int_field]
                cleaned[int_field] = int(val) if val not in (None, "") else None
        for str_field in ("driver_name", "car_name", "car_class", "out_status"):
            if str_field in updates:
                cleaned[str_field] = str(updates[str_field])
        self.db.update_entry(int(entry_id), cleaned, series_id=sid)
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    def delete_entry(
        self,
        season_name: str,
        entry_id: int,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        self.db.delete_entry(int(entry_id), series_id=sid)
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    # ── Driver Steward Overrides & League Roster ──────────────────────────────

    def update_driver_profile(
        self,
        season_name: str,
        driver_key: str,
        locked_class: Optional[str],
        steward_adjustment: float,
        steward_notes: str,
        driver_name: Optional[str] = None,
        current_league_class: Optional[str] = "__KEEP__",
        active: Any = "__KEEP__",
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        kwargs: dict[str, Any] = {
            "driver_key": driver_key,
            "locked_class": locked_class or None,
            "steward_adjustment": float(steward_adjustment or 0.0),
            "steward_notes": steward_notes or "",
            "driver_name": driver_name,
            "season_name": season_name,
            "series_class": sclass,
            "series_id": sid,
        }
        if current_league_class != "__KEEP__":
            kwargs["current_league_class"] = current_league_class or None
        if active != "__KEEP__":
            kwargs["active"] = bool(active)
        self.db.update_driver_profile(**kwargs)
        return self.get_state(season_name, series_class=sclass, series_id=sid)

    def set_driver_active(
        self,
        season_name: str,
        driver_key: str,
        active: bool,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        prof = self.db.set_driver_active(
            driver_key,
            bool(active),
            season_name=season_name,
            series_class=sclass,
            series_id=sid,
        )
        state = self.get_state(season_name, series_class=sclass, series_id=sid)
        status_label = (
            "Active (included in distribution)"
            if prof.active
            else "Inactive (excluded from distribution)"
        )
        state["import_message"] = f"{prof.driver_name} marked {status_label} in {sclass}."
        return state

    def set_driver_league_class(
        self,
        season_name: str,
        driver_key: str,
        current_league_class: Optional[str],
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        self.db.set_driver_league_class(
            driver_key,
            current_league_class or None,
            season_name=season_name,
            series_class=sclass,
            series_id=sid,
        )
        return self.get_state(season_name, series_class=sclass, series_id=sid)

    def sync_roster_from_goalpost(
        self,
        season_name: str,
        only_unassigned: bool = True,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        cdef = get_class_def(sid, sclass)
        sessions = self.db.list_sessions(
            season_name,
            include_entries=True,
            series_class=sclass,
            series_id=sid,
        )
        profiles = self.db.get_driver_profiles(
            season_name, series_class=sclass, series_id=sid
        )
        config = self.db.get_config(
            season_name, series_class=sclass, series_id=sid
        )
        evaluation = evaluate_season(
            sessions, profiles, config, tiers=cdef.tiers
        )

        updates: dict[str, Optional[str]] = {}
        for d in evaluation.get("drivers", []):
            dkey = d["driver_key"]
            prof = profiles.get(dkey)
            if only_unassigned and prof and prof.current_league_class:
                continue
            updates[dkey] = d["assigned_class"]

        updated = self.db.bulk_set_driver_league_classes(
            updates, season_name=season_name, series_class=sclass, series_id=sid
        )
        state = self.get_state(season_name, series_class=sclass, series_id=sid)
        state["import_message"] = (
            f"Synced current league placement for {updated} driver(s) from benchmark."
        )
        return state

    def sync_roster_from_preseason(
        self,
        season_name: str,
        only_unassigned: bool = True,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        ps_cls = get_series(sid).preseason_class()
        sessions = self.db.list_sessions(
            season_name,
            include_entries=True,
            session_type="preseason",
            series_class=ps_cls.id,
            series_id=sid,
        )
        profiles = self.db.get_driver_profiles(
            season_name, series_class=ps_cls.id, series_id=sid
        )
        config = self.db.get_preseason_config(season_name, series_id=sid)
        evaluation = evaluate_preseason(
            sessions, profiles, config, tiers=ps_cls.tiers
        )

        updates: dict[str, Optional[str]] = {}
        for d in evaluation.get("drivers", []):
            dkey = d["driver_key"]
            prof = profiles.get(dkey)
            if only_unassigned and prof and prof.current_league_class:
                continue
            updates[dkey] = d["assigned_class"]

        updated = self.db.bulk_set_driver_league_classes(
            updates,
            season_name=season_name,
            series_class=ps_cls.id,
            series_id=sid,
        )
        state = self.get_state(season_name, series_class=ps_cls.id, series_id=sid)
        state["import_message"] = (
            f"Seeded League Roster for {updated} driver(s) from Pre-Season Testing."
        )
        return state

    def load_sample_preseason(
        self, season_name: str, series_id: Optional[str] = None
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sdef = get_series(sid)
        ps_cls = sdef.preseason_class()
        sample_file = get_resource_dir() / "sample_data" / "preseason_test_daytona.csv"
        if not sample_file.exists():
            raise FileNotFoundError("Sample pre-season testing file not found.")
        self.db.create_season(season_name, series_id=sid)
        existing = self.db.list_sessions(
            season_name,
            include_entries=False,
            session_type="preseason",
            series_class=ps_cls.id,
            series_id=sid,
        )
        if any(s.event_name == "Daytona Pre-Season Open Test" for s in existing):
            state = self.get_state(season_name, series_id=sid)
            state["import_message"] = "Sample pre-season test session is already loaded."
            return state

        parsed = detect_and_parse_file(sample_file, car_class_filter="GT3 Class")
        sess = RaceSession(
            id=None,
            season_name=season_name,
            round_number=self.db.next_round_number(
                season_name, "preseason", ps_cls.id, series_id=sid
            ),
            event_name="Daytona Pre-Season Open Test",
            track_name=parsed.track_name
            or "Daytona International Speedway - Road Course",
            event_date=parsed.event_date or "2026-09-28",
            subsession_id=parsed.subsession_id,
            source_format=parsed.source_format,
            notes="Sample pre-season testing export",
            included=True,
            session_type="preseason",
            series_class=ps_cls.id,
            entries=parsed.entries,
        )
        self.db.add_session(sess, series_id=sid)
        state = self.get_state(season_name, series_id=sid)
        state["import_message"] = (
            f"[{sdef.short_name}] Loaded sample Pre-Season Test ({len(parsed.entries)} drivers)."
        )
        return state

    def add_roster_driver(
        self,
        season_name: str,
        driver_name: str,
        cust_id: Optional[str] = None,
        current_league_class: Optional[str] = None,
        steward_notes: str = "",
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sclass = normalize_class_for_series(sid, series_class)
        dkey = make_driver_key(cust_id, driver_name)
        self.db.add_roster_driver(
            driver_key=dkey,
            driver_name=driver_name,
            cust_id=cust_id,
            current_league_class=current_league_class or None,
            steward_notes=steward_notes or "",
            season_name=season_name,
            series_class=sclass,
            series_id=sid,
        )
        state = self.get_state(season_name, series_class=sclass, series_id=sid)
        state["import_message"] = f"Added '{driver_name.strip()}' to the League Roster."
        return state

    def delete_roster_driver(
        self,
        season_name: str,
        driver_key: str,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        self.db.delete_driver_profile(driver_key, series_id=sid)
        return self.get_state(season_name, series_class=series_class, series_id=sid)

    # ── Sample Data Loader ────────────────────────────────────────────────────

    def load_sample_season(
        self,
        season_name: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Import the bundled 3-round sample iRacing season into the active series."""
        sid = self._resolve_series(series_id)
        sdef = get_series(sid)
        target_season = season_name or f"{sdef.short_name} Demo Season"
        sample_dir = get_resource_dir() / "sample_data"
        files = [
            (
                1,
                sample_dir / "round1_watkins_glen.csv",
                "Watkins Glen 45m",
                "Watkins Glen International - Boot",
                "2026-10-05",
            ),
            (
                2,
                sample_dir / "round2_spa.json",
                "Spa-Francorchamps 60m",
                "Circuit de Spa-Francorchamps - Grand Prix Pits",
                "2026-10-19",
            ),
            (
                3,
                sample_dir / "round3_road_atlanta.csv",
                "Road Atlanta Sprint",
                "Michelin Raceway Road Atlanta - Full Course",
                "2026-11-02",
            ),
        ]
        self.db.create_season(target_season, series_id=sid)
        existing = self.db.list_sessions(
            target_season, include_entries=False, series_class="GT3", series_id=sid
        )
        existing_names = {s.event_name for s in existing}

        loaded = 0
        for rnd, fpath, ename, tname, edate in files:
            if not fpath.exists() or ename in existing_names:
                continue
            parsed = detect_and_parse_file(fpath, car_class_filter="GT3 Class")
            sess = RaceSession(
                id=None,
                season_name=target_season,
                round_number=rnd,
                event_name=ename,
                track_name=tname,
                event_date=edate,
                subsession_id=parsed.subsession_id,
                source_format=parsed.source_format,
                notes="Sample iRacing league export",
                included=True,
                series_class="GT3",
                entries=parsed.entries,
            )
            self.db.add_session(sess, series_id=sid)
            loaded += 1

        state = self.get_state(target_season, series_class="GT3", series_id=sid)
        state["import_message"] = (
            f"[{sdef.short_name}] Loaded {loaded} sample iRacing rounds into '{target_season}'."
            if loaded
            else f"Sample season '{target_season}' is already loaded."
        )
        return state

    # ── Exporters ─────────────────────────────────────────────────────────────

    def export_standings(
        self,
        season_name: str,
        fmt: str = "csv",
        mode: str = "season",
        session_id: Optional[int] = None,
        series_class: Optional[str] = None,
        series_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sid = self._resolve_series(series_id)
        sdef = get_series(sid)
        sclass = normalize_class_for_series(sid, series_class)
        ps_cls = sdef.preseason_class()
        is_pre = mode == "preseason"
        profiles = self.db.get_driver_profiles(
            season_name,
            series_class=ps_cls.id if is_pre else sclass,
            series_id=sid,
        )
        classes_payload: Optional[dict[str, Any]] = None
        seasons_payload: Optional[dict[str, Any]] = None
        seasons_order: Optional[list[str]] = None

        if is_pre:
            sessions = self.db.list_sessions(
                season_name,
                include_entries=True,
                session_type="preseason",
                series_class=ps_cls.id,
                series_id=sid,
            )
            config = self.db.get_preseason_config(season_name, series_id=sid)
            full_eval = evaluate_preseason(
                sessions, profiles, config, tiers=ps_cls.tiers
            )
            per_sess = self._build_per_session_evals(
                sessions, profiles, config, is_preseason=True, series_id=sid
            )
        else:
            seasons = self.db.list_seasons(series_id=sid)
            sessions = self.db.list_sessions(
                season_name,
                include_entries=True,
                session_type="race",
                series_class=sclass,
                series_id=sid,
            )
            config = self.db.get_config(
                season_name, series_class=sclass, series_id=sid
            )
            prior_ctx = self._resolve_prior_season(
                seasons, season_name, series_class=sclass, series_id=sid
            )
            full_eval = self._evaluate_with_prior_season(
                seasons,
                season_name,
                sessions,
                profiles,
                config,
                series_class=sclass,
                prior_context=prior_ctx,
                series_id=sid,
            )
            per_sess = self._build_per_session_evals(
                sessions,
                profiles,
                config,
                is_preseason=False,
                prior_context=prior_ctx,
                series_id=sid,
                series_class=sclass,
            )
            if fmt in ("html", "json"):
                classes_payload = {}
                for cls in sdef.class_ids():
                    if cls == sclass:
                        c_eval, c_per = full_eval, per_sess
                        c_has = bool(sessions)
                    else:
                        c_sess = self.db.list_sessions(
                            season_name,
                            include_entries=True,
                            session_type="race",
                            series_class=cls,
                            series_id=sid,
                        )
                        c_has = bool(c_sess)
                        if not c_has:
                            continue
                        c_cfg = self.db.get_config(
                            season_name, series_class=cls, series_id=sid
                        )
                        c_profiles = self.db.get_driver_profiles(
                            season_name, series_class=cls, series_id=sid
                        )
                        c_prior = self._resolve_prior_season(
                            seasons, season_name, series_class=cls, series_id=sid
                        )
                        c_eval = self._evaluate_with_prior_season(
                            seasons,
                            season_name,
                            c_sess,
                            c_profiles,
                            c_cfg,
                            series_class=cls,
                            prior_context=c_prior,
                            series_id=sid,
                        )
                        c_per = self._build_per_session_evals(
                            c_sess,
                            c_profiles,
                            c_cfg,
                            is_preseason=False,
                            prior_context=c_prior,
                            series_id=sid,
                            series_class=cls,
                        )
                    if c_has or cls == sclass:
                        classes_payload[cls] = {
                            "series_class": cls,
                            "evaluation": c_eval,
                            "session_evaluations": c_per,
                        }

                seasons_payload = {}
                seasons_order = []
                for sname in seasons:
                    if sname == season_name:
                        s_classes = dict(classes_payload)
                    else:
                        s_classes = {}
                        for cls in sdef.class_ids():
                            s_sess = self.db.list_sessions(
                                sname,
                                include_entries=True,
                                session_type="race",
                                series_class=cls,
                                series_id=sid,
                            )
                            if not s_sess:
                                continue
                            s_cfg = self.db.get_config(
                                sname, series_class=cls, series_id=sid
                            )
                            s_profiles = self.db.get_driver_profiles(
                                sname, series_class=cls, series_id=sid
                            )
                            s_prior = self._resolve_prior_season(
                                seasons, sname, series_class=cls, series_id=sid
                            )
                            s_eval = self._evaluate_with_prior_season(
                                seasons,
                                sname,
                                s_sess,
                                s_profiles,
                                s_cfg,
                                series_class=cls,
                                prior_context=s_prior,
                                series_id=sid,
                            )
                            s_per = self._build_per_session_evals(
                                s_sess,
                                s_profiles,
                                s_cfg,
                                is_preseason=False,
                                prior_context=s_prior,
                                series_id=sid,
                                series_class=cls,
                            )
                            s_classes[cls] = {
                                "series_class": cls,
                                "evaluation": s_eval,
                                "session_evaluations": s_per,
                            }
                    if s_classes or sname == season_name:
                        seasons_order.append(sname)
                        seasons_payload[sname] = {
                            "season_name": sname,
                            "classes": s_classes,
                        }

        selected_key = str(session_id) if session_id is not None else None
        evaluation = (
            per_sess.get(selected_key, full_eval) if selected_key else full_eval
        )
        scope_label = season_name
        if selected_key and selected_key in per_sess:
            sm = per_sess[selected_key]["session_meta"]
            tag = f"T{sm['round_number']}" if is_pre else f"R{sm['round_number']}"
            scope_label = f"{season_name} — {tag}: {sm['event_name']}"

        if fmt == "discord":
            text = (
                export_preseason_discord(
                    scope_label, evaluation, series_name=sdef.name
                )
                if is_pre
                else export_discord_roster(
                    scope_label,
                    evaluation,
                    series_class=sclass,
                    series_name=sdef.name,
                )
            )
            return {"ok": True, "text": text}

        if fmt == "html":
            tpl_path = get_resource_dir() / "ui" / "web_viewer.html"
            pr_js_path = get_resource_dir() / "ui" / "power_ranking.js"
            template_html = tpl_path.read_text(encoding="utf-8")
            pr_js = (
                pr_js_path.read_text(encoding="utf-8")
                if pr_js_path.exists()
                else ""
            )
            content = export_standalone_webpage(
                template_html,
                season_name=season_name,
                evaluation=full_eval,
                mode="preseason" if is_pre else "season",
                session_evaluations=per_sess,
                power_ranking_js=pr_js,
                series_class=sclass,
                classes_payload=classes_payload,
                seasons_payload=seasons_payload,
                seasons_order=seasons_order,
                series_id=sid,
                series_meta=sdef.to_dict(),
            )
            ext = "html"
        elif fmt == "json":
            content = export_standings_json(
                full_eval,
                season_name=season_name,
                mode="preseason" if is_pre else "season",
                session_evaluations=per_sess,
                series_class=sclass,
                classes_payload=classes_payload,
                seasons_payload=seasons_payload,
                seasons_order=seasons_order,
                series_id=sid,
                series_meta=sdef.to_dict(),
            )
            ext = "json"
        elif is_pre:
            content = export_preseason_csv(evaluation)
            ext = "csv"
        else:
            content = export_standings_csv(
                evaluation, series_class=sclass, series_name=sdef.name
            )
            ext = "csv"

        safe_season = "".join(
            c if c.isalnum() or c in ("-", "_") else "_" for c in scope_label
        )
        prefix = (
            f"{sdef.short_name}_PreSeason_Ballpark"
            if is_pre
            else f"{sdef.short_name}_{sclass}_Standings"
        )
        default_name = f"{prefix}_{safe_season}.{ext}"

        if self._window is not None:
            import webview

            ftypes = (
                ("Webpage HTML (*.html)",)
                if ext == "html"
                else ("JSON files (*.json)",)
                if ext == "json"
                else ("CSV files (*.csv)",)
            )
            dest = self._window.create_file_dialog(
                webview.FileDialog.SAVE,
                save_filename=default_name,
                file_types=ftypes,
            )
            if not dest:
                return {"ok": False, "cancelled": True}
            save_path = Path(
                dest[0] if isinstance(dest, (list, tuple)) else str(dest)
            )
            save_path.write_text(content, encoding="utf-8")
            return {"ok": True, "path": str(save_path)}

        return {"ok": True, "filename": default_name, "content": content}

    def save_png_base64(
        self, default_filename: str, data_url: str
    ) -> dict[str, Any]:
        if "," in data_url:
            _, b64 = data_url.split(",", 1)
        else:
            b64 = data_url
        png_bytes = base64.b64decode(b64)

        safe_name = (
            default_filename
            if default_filename.lower().endswith(".png")
            else f"{default_filename}.png"
        )
        if self._window is not None:
            import webview

            dest = self._window.create_file_dialog(
                webview.FileDialog.SAVE,
                save_filename=safe_name,
                file_types=("PNG Image (*.png)",),
            )
            if not dest:
                return {"ok": False, "cancelled": True}
            save_path = Path(
                dest[0] if isinstance(dest, (list, tuple)) else str(dest)
            )
            save_path.write_bytes(png_bytes)
            return {"ok": True, "path": str(save_path)}

        return {"ok": True, "filename": safe_name, "size": len(png_bytes)}
