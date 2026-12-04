# EOR Driver Distribution

A standalone Windows desktop application for iRacing leagues to calculate driver placement scores and maintain a **moving goalpost** between **GTD Pro** and **GTD**.

## Features

- **iRacing CSV & JSON Result Importer**:
  - Imports official iRacing UI/Legacy CSV exports (with metadata headers) and iRacing Data API / UI JSON exports (automatically handling 0-indexed positions, `1/10,000`th-second lap times, and separate `Open Qualifying` + `Race` simsessions).
  - Supports **drag-and-drop** anywhere on the window or native Windows file picker.
  - Multi-class **Car Class Filter** with automatic in-class position re-ranking.
  - **Qualifying CSV Merge** to attach a separate qualifying export to an existing race round.
- **Editable Scoring Weights & Sub-Weights**:
  - Real-time sliders for **Qualifying Pace**, **Finishing** (Race Pace % + Finishing Position), **Racecraft** (Incidents/Lap + Positions Gained/Lost + Completion & Consistency), and **iRating** (Fixed Floor→Ceiling or Field-Relative scaling).
  - Track-length-normalized pace deficits (`% off Pole` or `% off Top-3 Average`), configurable missing-qualifying handling, and custom saved weight presets.
- **Interactive Moving Goalpost**:
  - **Percentile Split** (e.g., Top 40% → GTD Pro), **Mean ± σ**, **Auto Natural Gap** (1D 2-cluster optimal performance break), and **Manual Cutoff** (with an interactive draggable handle directly on the distribution chart).
  - **Bubble Zone (`± pts`)** highlights borderline drivers, and **Round Movement** tracks promotions (`▲ PRO`) and relegations (`▼ GTD`) across rounds.
- **Multi-Race Season Tracker, League Roster & Steward Controls**:
  - All rounds, rolling last-N rounds, or recency-weighted decay; optional drop worst 1–2 races; minimum races eligibility (provisional flag).
  - **League Roster** tab automatically adds drivers from imported files so you can manually assign each driver's current league placement (`GTD Pro`, `GTD`, or `Unassigned`), flag promotion/relegation mismatches against the moving goalpost, or sync placements in one click.
  - Persistent SQLite database (`eor_gtd_data.db`), inline session entry editor, driver class locks, manual steward score adjustments, and exports to **CSV**, **JSON**, and **Discord roster format**.

## Running the App

### Standalone Executable (Recommended)
Run the packaged Windows executable:
```powershell
.\dist\EOR_GTD_Distribution.exe
```
The SQLite database (`eor_gtd_data.db`) is saved automatically next to the executable.

### Run from Python Source
```powershell
.\.venv\Scripts\python.exe main.py
```

## Rebuilding the Standalone `.exe`
```powershell
.\.venv\Scripts\python.exe build_exe.py
```

## Running Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
