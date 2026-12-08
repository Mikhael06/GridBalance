# GridBalance

A standalone Windows desktop application for iRacing leagues to calculate driver placement scores, maintain **moving benchmark goalposts**, and generate Power Ranking graphics across multiple racing series.

## How the Scoring & Weighting System Works

Every category score and final driver score in GridBalance lives on a **50 to 100 point scale**:
- **100 pts** = benchmark perfection in that metric (e.g., pole pace, P1 finish, 0x incidents, or iRating at/above ceiling).
- **50 pts** = score floor (e.g., pace deficit at or past the ceiling, last place finish, or incident rate at/above the max threshold).

Using a 50–100 scale keeps charts readable and prevents a single rough metric from collapsing a driver's season average. Every slider in the **Score Weights** panel recalculates the entire field in real time and can be saved into reusable **Weight Presets** or reverted with **Reset**.

---

### 1. Top-Level Score Weights

A driver's single-race score is the weighted average of four pillars. The sliders do **not** need to sum to 100—GridBalance automatically normalizes whatever values you choose into percentages (shown next to each slider):

| Pillar | Default Weight | What It Measures |
| :--- | :---: | :--- |
| **Qualifying Pace** | **25** (25%) | Single-lap qualifying speed relative to the class reference time. |
| **Finishing (Pace + Pos)** | **40** (40%) | Blended score of sustained race lap pace and official finishing position. |
| **Racecraft** | **25** (25%) | Clean driving (incidents per lap), positions gained/lost, and race completion/consistency. |
| **iRating** | **10** (10%) | Driver skill rating normalized to 50–100 (set to `0` for pure on-track scoring). |

$$\text{Race Score} = \frac{w_Q \cdot S_{\text{Quali}} + w_F \cdot S_{\text{Finish}} + w_{RC} \cdot S_{\text{Racecraft}} + w_{iR} \cdot S_{\text{iRating}}}{w_Q + w_F + w_{RC} + w_{iR}}$$

> **Note:** If Qualifying or iRating is omitted for a driver in a session (e.g., `Re-weight` mode or missing iRating), its weight is automatically redistributed proportionally across the remaining active pillars so the driver is never artificially penalized. The **Power Ranking PNG Studio** also excludes iRating by design to show pure on-track form.

---

### 2. Finishing Breakdown (Sub-Weights)

Under **Sub-Weights & Pace Normalization → Finishing Breakdown**, a single split slider controls how **Finishing (Pace + Pos)** is weighted:

- **Race Pace % vs Finish Pos** (default **65% / 35%**):
  - **Race Pace % (65%)**: Measures a driver's average race lap time (falling back to best lap if average lap is unavailable) against the class race pace reference time using the **Race Pace Ceiling (%)**.
    - *Early-DNF Safeguard*: If a driver completes fewer than **50%** of the leader's laps, their raw pace score is scaled down linearly (`50%` to `100%` of earned pace) so a driver who runs 2 clean laps and crashes out cannot post an inflated race-pace score.
  - **Finish Pos (35%)**: Scales official class finishing position linearly from **P1 = 100 pts** down to **last place = 50 pts** (`50 + 50 × (N - finish_pos) / (N - 1)`). If inactive drivers are excluded from the roster, active drivers are densely re-ranked automatically.

---

### 3. Racecraft Breakdown (Sub-Weights)

Under **Racecraft Breakdown**, three sliders (automatically normalized to 100%) combine to form the **Racecraft** pillar:

| Sub-Metric | Default | How It Is Calculated |
| :--- | :---: | :--- |
| **Cleanliness (Inc/Lap)** | **55** | Computes `incidents / max(laps_completed, 1)` and scales linearly from **0.00 inc/lap = 100 pts** down to **`Max Inc / Lap` = 50 pts**. |
| **Positions Gained / Lost** | **30** | Computes `start_pos − finish_pos` scaled by field size (`max(0.45 × field_size, 4)`), centered at a 65/100 raw baseline (82.5 pts on the 50–100 scale for holding position). **Front-Runner Fairness**: Drivers who start and finish inside the **Top 3** without losing spots earn a bonus (`P1: +21`, `P2: +14`, `P3: +7` raw pts) so polesitters are not penalized for having nobody ahead to pass. |
| **Completion & Consistency** | **15** | Starts with `laps_completed / leader_laps`. For drivers who complete at least **75%** of the race with both best and average lap times recorded, it blends **70% lap completion + 30% pace consistency** (how close their average lap is to their best lap, using a 5% spread ceiling). |

---

### 4. Pace & Incident Thresholds

These controls set the sensitivity curves for pace and incident scoring:

- **Quali Ceiling (%)** (default **`4.0%`**): The qualifying lap-time deficit off the reference time that hits the **50 pt** floor.
  - *Formula*: `Score = 50 + 50 × (1 − deficit% / ceiling%)`, clamped to `[50, 100]`.
  - *Example at 4.0% ceiling*: `+0.0%` off pole = **100 pts**, `+2.0%` off pole = **75 pts**, `≥ +4.0%` off pole = **50 pts**.
- **Race Pace Ceiling (%)** (default **`4.5%`**): Same linear curve applied to average race lap deficit vs. the race pace reference time. Only drivers completing at least **70%** of leader laps are eligible to set the race pace reference time.
- **Max Inc / Lap (50 pts)** (default **`0.50`**): Incident rate per lap that floors the Cleanliness sub-score at **50 pts**.
  - *Example at 0.50*: `0x` in 20 laps (`0.00 inc/lap`) = **100 pts**; `5x` in 20 laps (`0.25 inc/lap`) = **75 pts**; `10x+` in 20 laps (`≥ 0.50 inc/lap`) = **50 pts**.
- **Pace Reference**:
  - **`Fastest (Pole)`** *(default)*: Compares everyone against the single fastest qualifying time and fastest eligible average race lap in class.
  - **`Top-3 Average`**: Uses the average of the fastest 3 drivers in class as the reference time, preventing a single alien outlier from compressing the rest of the field.
- **Missing Qualifying Handling**:
  - **`Re-weight Finish & Racecraft`** *(default)*: Drops Qualifying for that driver in that round and proportionally redistributes the Qualifying weight across Finishing, Racecraft, and iRating.
  - **`Use Fastest Race Lap Proxy`**: Substitutes the driver's fastest race lap against the qualifying reference time.
  - **`Assign Floor (50) Qualifying Points`**: Scores missing qualifying times at the **50 pt** floor.

---

### 5. iRating Normalization

Under **iRating Normalization**, choose how a driver's iRating translates to the 50–100 scale:

- **`Fixed Floor → Ceiling`** *(default)*: Maps iRating linearly between **iR Floor (50 pts)** (default **`1000`**) and **iR Ceiling (100 pts)** (default **`4500`**), clamped at both ends.
  - *Example*: `1000 iR` (or lower) = **50 pts**, `2750 iR` = **75 pts**, `4500 iR` (or higher) = **100 pts**.
  - Best for keeping scores stable and comparable across rounds and seasons regardless of who attends a specific race.
- **`Field Relative (Min → Max)`**: Scales each race's active grid from the lowest iRating in class (**50 pts**) to the highest in class (**100 pts**, or the Top-3 iRating average when `Top-3 Average` pace reference is selected).

---

### Worked Single-Race Example (Default Weights)

Suppose a driver finishes **P5 of 20** after starting **P8**, qualifies **+1.0%** off pole (`4.0%` ceiling), runs **+1.5%** off race pace (`4.5%` ceiling), completes all 20 laps cleanly with **2x** (`0.10 inc/lap`), and holds **2750 iRating** (`1000 → 4500` fixed range):

1. **Qualifying Pace (25%)**: `50 + 50 × (1 − 1.0 / 4.0)` = **87.50**
2. **Finishing (40%)**: Race Pace `50 + 50 × (1 − 1.5 / 4.5) = 83.33` (65%) + Finish Pos `50 + 50 × (15 / 19) = 89.47` (35%) → **85.48**
3. **Racecraft (25%)**: Cleanliness `50 + 50 × (1 − 0.10 / 0.50) = 90.00` (55%) + Pos Delta `+3 spots → 88.33` (30%) + Completion & Consistency `95.50` (15%) → **90.33**
4. **iRating (10%)**: `50 + 50 × ((2750 − 1000) / (4500 − 1000))` = **75.00**
5. **Combined Race Score**: `0.25(87.50) + 0.40(85.48) + 0.25(90.33) + 0.10(75.00)` = **86.15 pts**

Across multiple rounds in a season, per-race scores are combined using your chosen **Season History** setting (straight average or recency-weighted decay, with optional worst-race drops), plus any manual steward point adjustments, and then evaluated against the class's **Benchmark Score** cutoff(s).

---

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
