# GridBalance

A standalone Windows desktop application for iRacing leagues to calculate driver placement scores, maintain **moving benchmark goalposts**, and generate Power Ranking graphics across multiple racing series.

## Supported Series (Isolated Database Tables)

Switch freely between series from the top bar. Each series stores its seasons, race rounds, entries, driver rosters, scoring weights, presets, and pre-season tests in its own dedicated SQLite tables (`imsa_*`, `wec_*`, `gtwc_*`):

- **IMSA** (`imsa_*` tables)
  - **GTD / GTD Pro** (`GT3`): 2-tier Benchmark Score splitting the field into **GTD Pro** & **GTD** on the same page
  - **LMP2**: Rack & Stack Power Rankings
  - **GTP**: Rack & Stack Power Rankings
  - **Pre-Season Testing**: Lap Pace + iRating ballpark split (`GTD Pro` / `GTD`)
- **WEC** (`wec_*` tables)
  - **GT3**: 2-tier Benchmark Score splitting the field into **LMGT3 Pro** & **LMGT3 Am** on the same page
  - **GTP**: Rack & Stack Power Rankings (Hypercar / GTP)
  - **Pre-Season Testing**: Lap Pace + iRating ballpark split (`LMGT3 Pro` / `LMGT3 Am`)
- **GT World Challenge** (`gtwc_*` tables)
  - **GT3**: 3-tier Benchmark Score with dual cutoffs splitting the field into **Pro**, **Pro-Am**, and **Am** on the same page (Percentile, Mean ± σ, 3-Cluster Auto Gap, and Manual with two draggable chart handles)
  - **Pre-Season Testing**: Lap Pace + iRating 3-tier ballpark split (`Pro` / `Pro-Am` / `Am`)

## Key Features

- **iRacing CSV & JSON Result Importer**: Drag-and-drop or native file picker, automatic multi-class routing tailored to the active series, qualifying CSV merge, and inline session entry editing.
- **Editable Scoring Weights & Sub-Weights**: Real-time sliders for Qualifying Pace, Finishing (Race Pace % + Position), Racecraft (Incidents/Lap + Positions Gained/Lost + Completion & Consistency), and iRating.
- **Interactive Moving Benchmarks**: Supports 2-tier (1 cutoff) and 3-tier (2 cutoffs) splits, Bubble Zone indicators, Season-over-Season promotion/relegation tracking, steward locks, and point adjustments.
- **Exports**: 2x HiDPI **Power Ranking PNG Studio** (2-column, 3-column, or Rack & Stack), **Standalone View-Only Webpage (.html)**, **JSON Snapshot**, **CSV**, and **Discord Roster** format.
- **Legacy Database Migration**: Automatically migrates legacy single-series `eor_gtd_data.db` tables into `imsa_*` if opened with `--db`.

## Running the App

### Standalone Executable
```powershell
.\dist\GridBalance.exe
```
The SQLite database (`gridbalance_data.db`) is saved automatically next to the executable.

### Run from Python Source
```powershell
python main.py
```

## Rebuilding the Standalone `.exe`
```powershell
python build_exe.py
```

## Running Tests
```powershell
python -m pytest -v
```
