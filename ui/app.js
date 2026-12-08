/* GridBalance — Interactive Multi-Series Desktop Frontend */

const state = {
  activeSeries: "imsa", // "imsa" | "wec" | "gtwc"
  seriesMeta: null,
  seriesList: [],
  activeClassMeta: null,
  workspace: "season", // "season" | "preseason"
  activeClass: "GT3",
  classCounts: { GT3: 0, LMP2: 0, GTP: 0 },
  seasons: [],
  activeSeason: "Season 1",
  sessions: [],
  preseasonSessions: [],
  presets: {},
  evaluation: null,
  sessionEvaluations: {},
  preseasonEvaluation: null,
  preseasonSessionEvaluations: {},
  seasonScope: "all", // "all" | "<session_id>"
  psScope: "all", // "all" | "<session_id>"
  prMode: "season", // mode currently shown in Power Ranking Studio
  roster: [],
  config: null,
  preseasonConfig: null,
  rosterFilter: "all",
  rosterSearch: "",
  leagueRosterFilter: "all",
  leagueRosterSearch: "",
  psFilter: "all",
  psSearch: "",
  psSortField: "rank",
  psSortAsc: true,
  sortField: "rank",
  sortAsc: true,
  importPreview: null,
  activeDriverKey: null,
  activeSessionId: null,
  draggingGoalpost: null, // null | "upper" | "lower"
  draggingPsGoalpost: null, // null | "upper" | "lower"
  promptCallback: null,
};

function activeTiers() {
  if (state.activeClassMeta && Array.isArray(state.activeClassMeta.tiers)) {
    return state.activeClassMeta.tiers;
  }
  return state.activeClass === "GT3" ? ["GTD Pro", "GTD"] : [];
}

function preseasonTiers() {
  if (state.seriesMeta && Array.isArray(state.seriesMeta.preseason_tiers) && state.seriesMeta.preseason_tiers.length) {
    return state.seriesMeta.preseason_tiers;
  }
  return ["GTD Pro", "GTD"];
}

function hasBenchmark() {
  return activeTiers().length >= 2;
}

function isGt3Class() {
  return hasBenchmark();
}

function tierStyle(tierName, tiers = activeTiers()) {
  const sid = String(state.activeSeries || "imsa").toLowerCase();
  if (!tierName || !tiers.length) {
    if (sid === "gtwc") {
      return {
        role: "unassigned",
        badgeCls: "class-unassigned",
        btnCls: "active-unassigned",
        chipCls: "",
        dotCls: "",
        statCls: "stat-unassigned",
        color: "#ef4444",
        text: "#fca5a5",
        zoneBg: "rgba(239, 68, 68, 0.12)",
        nodeFg: "#ffffff",
      };
    }
    return {
      role: "unassigned",
      badgeCls: "class-unassigned",
      btnCls: "active-unassigned",
      chipCls: "",
      dotCls: "",
      statCls: "stat-unassigned",
      color: "#71717a",
      text: "#a1a1aa",
      zoneBg: "rgba(161, 161, 170, 0.08)",
      nodeFg: "#ffffff",
    };
  }
  const idx = tiers.indexOf(tierName);
  if (sid === "gtwc") {
    if (idx === 0) {
      return {
        role: "top",
        badgeCls: "class-pro",
        btnCls: "active-pro",
        chipCls: "chip-pro",
        dotCls: "dot-pro",
        statCls: "stat-pro",
        color: "#eab308",
        text: "#fde047",
        zoneBg: "rgba(234, 179, 8, 0.09)",
        nodeFg: "#18181b",
      };
    }
    if (tiers.length === 3 && idx === 1) {
      return {
        role: "mid",
        badgeCls: "class-mid",
        btnCls: "active-mid",
        chipCls: "chip-mid",
        dotCls: "dot-mid",
        statCls: "stat-mid",
        color: "#cbd5e1",
        text: "#f1f5f9",
        zoneBg: "rgba(203, 213, 225, 0.08)",
        nodeFg: "#09090b",
      };
    }
    return {
      role: "bottom",
      badgeCls: "class-gtd",
      btnCls: "active-gtd",
      chipCls: "chip-gtd",
      dotCls: "dot-gtd",
      statCls: "stat-gtd",
      color: "#cd7f32",
      text: "#f0b37e",
      zoneBg: "rgba(205, 127, 50, 0.10)",
      nodeFg: "#18181b",
    };
  }
  if (sid === "wec") {
    if (idx === 0) {
      return {
        role: "top",
        badgeCls: "class-pro",
        btnCls: "active-pro",
        chipCls: "chip-pro",
        dotCls: "dot-pro",
        statCls: "stat-pro",
        color: "#f97316",
        text: "#fdba74",
        zoneBg: "rgba(249, 115, 22, 0.10)",
        nodeFg: "#ffffff",
      };
    }
    return {
      role: "bottom",
      badgeCls: "class-gtd",
      btnCls: "active-gtd",
      chipCls: "chip-gtd",
      dotCls: "dot-gtd",
      statCls: "stat-gtd",
      color: "#10b981",
      text: "#6ee7b7",
      zoneBg: "rgba(16, 185, 129, 0.08)",
      nodeFg: "#ffffff",
    };
  }
  // IMSA / default: Top (Red), Mid (Blue), Bottom (Green)
  if (idx === 0) {
    return {
      role: "top",
      badgeCls: "class-pro",
      btnCls: "active-pro",
      chipCls: "chip-pro",
      dotCls: "dot-pro",
      statCls: "stat-pro",
      color: "#ef4444",
      text: "#f87171",
      zoneBg: "rgba(239, 68, 68, 0.09)",
      nodeFg: "#ffffff",
    };
  }
  if (tiers.length === 3 && idx === 1) {
    return {
      role: "mid",
      badgeCls: "class-mid",
      btnCls: "active-mid",
      chipCls: "chip-mid",
      dotCls: "dot-mid",
      statCls: "stat-mid",
      color: "#3b82f6",
      text: "#60a5fa",
      zoneBg: "rgba(59, 130, 246, 0.09)",
      nodeFg: "#ffffff",
    };
  }
  return {
    role: "bottom",
    badgeCls: "class-gtd",
    btnCls: "active-gtd",
    chipCls: "chip-gtd",
    dotCls: "dot-gtd",
    statCls: "stat-gtd",
    color: "#10b981",
    text: "#34d399",
    zoneBg: "rgba(16, 185, 129, 0.08)",
    nodeFg: "#ffffff",
  };
}

function activeClassAccent() {
  const sid = String(state.activeSeries || "imsa").toLowerCase();
  if (sid === "imsa") {
    if (state.activeClass === "LMP2") return "#3b82f6";
    if (state.activeClass === "GTP") return "#f8fafc";
    return "#10b981";
  }
  if (sid === "wec") {
    if (state.activeClass === "GTP") return "#ef4444";
    return "#f97316";
  }
  if (sid === "gtwc") {
    return "#eab308";
  }
  if (state.activeClassMeta && state.activeClassMeta.accent) return state.activeClassMeta.accent;
  return "#10b981";
}

function activeClassNodeFg() {
  const sid = String(state.activeSeries || "imsa").toLowerCase();
  if (sid === "imsa" && state.activeClass === "GTP") return "#09090b";
  if (sid === "gtwc") return "#18181b";
  return "#ffffff";
}

function activeSeriesName() {
  return (state.seriesMeta && state.seriesMeta.name) || "IMSA";
}

function activeSeriesShort() {
  return (state.seriesMeta && state.seriesMeta.short_name) || "IMSA";
}

let previewTimer = null;
let psPreviewTimer = null;
let toastTimer = null;

// ── Helpers ──────────────────────────────────────────────────────────────────

function api() {
  return window.pywebview && window.pywebview.api;
}

function $(id) {
  return document.getElementById(id);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatLapTime(sec) {
  if (sec === null || sec === undefined || Number.isNaN(Number(sec)) || Number(sec) <= 0) {
    return "--";
  }
  const s = Number(sec);
  const mins = Math.floor(s / 60);
  const rem = s - mins * 60;
  if (mins > 0) {
    return `${mins}:${rem.toFixed(3).padStart(6, "0")}`;
  }
  return `${rem.toFixed(3)}s`;
}

function showToast(msg, type = "info") {
  const el = $("toast");
  el.textContent = msg;
  el.className = `toast ${type === "error" ? "toast-error" : type === "success" ? "toast-success" : ""}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3400);
}

function openModal(id) {
  $(id).classList.remove("hidden");
}

function closeModal(id) {
  $(id).classList.add("hidden");
}

// ── Bootstrap & State Application ────────────────────────────────────────────

let appInitialized = false;

async function initApp() {
  if (appInitialized) return;
  appInitialized = true;
  bindEvents();
  try {
    const data = await api().get_state(null, null, null);
    applyFullState(data);
  } catch (err) {
    showToast(`Failed to initialize: ${err}`, "error");
  }
}

async function switchSeries(seriesId) {
  if (!seriesId || seriesId === state.activeSeries) return;
  try {
    state.workspace = "season";
    state.seasonScope = "all";
    state.psScope = "all";
    state.rosterFilter = "all";
    state.leagueRosterFilter = "all";
    state.psFilter = "all";
    $("seasonWorkspace").classList.remove("hidden");
    $("preseasonWorkspace").classList.add("hidden");
    $("btnImportLabel").textContent = "+ Import iRacing CSV / JSON";
    $("btnLoadSample").textContent = "Load Demo Season";
    const data = await api().switch_series(seriesId);
    applyFullState(data);
    requestAnimationFrame(() => {
      if (state.evaluation) {
        renderDistributionChart(getActiveSeasonEval());
        renderTrendChart(state.evaluation);
      }
    });
  } catch (err) {
    showToast(`Failed to switch series: ${err}`, "error");
  }
}

function applyFullState(data) {
  const prevSeries = state.activeSeries;
  const prevSeason = state.activeSeason;
  const prevClass = state.activeClass;
  if (data.active_series) state.activeSeries = data.active_series;
  if (data.series_meta) state.seriesMeta = data.series_meta;
  if (data.series_list) state.seriesList = data.series_list;
  if (data.active_class_meta) state.activeClassMeta = data.active_class_meta;
  state.seasons = data.seasons || [];
  state.activeSeason = data.active_season;
  if (data.active_class) state.activeClass = data.active_class;
  if (data.class_counts) state.classCounts = data.class_counts;
  state.sessions = data.sessions || [];
  state.preseasonSessions = data.preseason_sessions || [];
  state.presets = data.presets || {};
  state.evaluation = data.evaluation;
  state.sessionEvaluations = data.session_evaluations || {};
  state.preseasonEvaluation = data.preseason_evaluation;
  state.preseasonSessionEvaluations = data.preseason_session_evaluations || {};
  state.roster = data.roster || [];
  state.config = { ...data.evaluation.config };
  if (data.preseason_evaluation && data.preseason_evaluation.config) {
    state.preseasonConfig = { ...data.preseason_evaluation.config };
  }

  // Reset scope & filters if switching series/seasons/classes or if selected session was deleted
  if (
    prevSeries !== state.activeSeries ||
    prevSeason !== state.activeSeason ||
    prevClass !== state.activeClass ||
    (state.seasonScope !== "all" && !state.sessionEvaluations[state.seasonScope])
  ) {
    state.seasonScope = "all";
  }
  if (
    prevSeries !== state.activeSeries ||
    prevSeason !== state.activeSeason ||
    (state.psScope !== "all" && !state.preseasonSessionEvaluations[state.psScope])
  ) {
    state.psScope = "all";
  }
  if (prevSeries !== state.activeSeries || prevClass !== state.activeClass) {
    state.rosterFilter = "all";
    state.leagueRosterFilter = "all";
    state.psFilter = "all";
  }

  syncClassChrome();
  renderSeasonSelect();
  renderScopeSelectors();
  renderPresets();
  syncControlsFromConfig(state.config);
  renderEvaluation(getActiveSeasonEval());
  renderLeagueRosterTab();
  renderSessionsTab();

  if (state.preseasonConfig) {
    syncPreseasonControls(state.preseasonConfig);
  }
  if (state.preseasonEvaluation) {
    renderPreseasonEvaluation(getActivePreseasonEval());
  }
  renderPreseasonSessionsTab();

  if (data.import_message) {
    showToast(data.import_message, "success");
  }
}

function renderDynamicFilterChips() {
  const tiers = activeTiers();
  const psTiers = preseasonTiers();

  // Season Driver Placement filter chips
  const rWrap = $("rosterFilterChips");
  if (rWrap) {
    const rChips = [
      `<button class="chip ${state.rosterFilter === "all" ? "active" : ""}" data-filter="all">All</button>`,
      ...tiers.map((t) => {
        const st = tierStyle(t, tiers);
        const fval = `tier:${t}`;
        return `<button class="chip ${st.chipCls} ${state.rosterFilter === fval ? "active" : ""}" data-filter="${escapeHtml(fval)}">${escapeHtml(t)}</button>`;
      }),
      `<button class="chip chip-amber ${state.rosterFilter === "bubble" ? "active" : ""}" data-filter="bubble">Bubble</button>`,
      `<button class="chip ${state.rosterFilter === "moved" ? "active" : ""}" data-filter="moved">Moved</button>`,
      `<button class="chip ${state.rosterFilter === "locked" ? "active" : ""}" data-filter="locked">Locked</button>`,
    ];
    rWrap.innerHTML = rChips.join("");
    rWrap.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        rWrap.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.rosterFilter = chip.dataset.filter;
        renderRosterTable(getActiveSeasonEval());
      });
    });
  }

  // League Roster filter chips
  const lrWrap = $("leagueRosterFilterChips");
  if (lrWrap) {
    const lrChips = [
      `<button class="chip ${state.leagueRosterFilter === "all" ? "active" : ""}" data-filter="all">All</button>`,
      ...tiers.map((t) => {
        const st = tierStyle(t, tiers);
        const fval = `tier:${t}`;
        return `<button class="chip ${st.chipCls} ${state.leagueRosterFilter === fval ? "active" : ""}" data-filter="${escapeHtml(fval)}">${escapeHtml(t)}</button>`;
      }),
      `<button class="chip ${state.leagueRosterFilter === "unassigned" ? "active" : ""}" data-filter="unassigned">Unassigned</button>`,
      `<button class="chip chip-amber ${state.leagueRosterFilter === "mismatch" ? "active" : ""}" data-filter="mismatch">Mismatches</button>`,
      `<button class="chip ${state.leagueRosterFilter === "inactive" ? "active" : ""}" data-filter="inactive">Inactive</button>`,
    ];
    lrWrap.innerHTML = lrChips.join("");
    lrWrap.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        lrWrap.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.leagueRosterFilter = chip.dataset.filter;
        renderLeagueRosterTab();
      });
    });
  }

  // Pre-Season filter chips
  const psWrap = $("psFilterChips");
  if (psWrap) {
    const psChips = [
      `<button class="chip ${state.psFilter === "all" ? "active" : ""}" data-filter="all">All</button>`,
      ...psTiers.map((t) => {
        const st = tierStyle(t, psTiers);
        const fval = `tier:${t}`;
        return `<button class="chip ${st.chipCls} ${state.psFilter === fval ? "active" : ""}" data-filter="${escapeHtml(fval)}">Projected ${escapeHtml(t)}</button>`;
      }),
      `<button class="chip chip-amber ${state.psFilter === "bubble" ? "active" : ""}" data-filter="bubble">Bubble</button>`,
    ];
    psWrap.innerHTML = psChips.join("");
    psWrap.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        psWrap.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.psFilter = chip.dataset.filter;
        renderPreseasonTable(getActivePreseasonEval());
      });
    });
  }

  // Dynamic tier <select> options in Driver Inspector and Add Driver Modal
  const tierOptsHtml = (emptyLabel) =>
    `<option value="">${escapeHtml(emptyLabel)}</option>` +
    tiers.map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join("");
  const lockOptsHtml = () =>
    `<option value="">Auto (Follow Benchmark Score)</option>` +
    tiers.map((t) => `<option value="${escapeHtml(t)}">Lock to ${escapeHtml(t)}</option>`).join("");

  if ($("drvCurrentLeagueClass")) $("drvCurrentLeagueClass").innerHTML = tierOptsHtml("Unassigned");
  if ($("drvLockedClass")) $("drvLockedClass").innerHTML = lockOptsHtml();
  if ($("addDrvClass")) $("addDrvClass").innerHTML = tierOptsHtml("Unassigned");
}

function syncClassChrome() {
  const tiered = hasBenchmark();
  const tiers = activeTiers();
  const psTiers = preseasonTiers();
  const cls = state.activeClass;
  const counts = state.classCounts || {};
  const sName = activeSeriesName();
  const sShort = activeSeriesShort();

  // Series & class theme classes + header branding
  document.body.classList.remove("series-imsa", "series-wec", "series-gtwc", "class-gt3", "class-lmp2", "class-gtp");
  document.body.classList.add(`series-${state.activeSeries}`);
  if (state.workspace !== "preseason") {
    document.body.classList.add(`class-${cls.toLowerCase()}`);
  }
  document.title = `GridBalance — ${sName}`;
  if ($("brandTitle")) $("brandTitle").textContent = `GridBalance — ${sName}`;
  if ($("brandEmblem")) $("brandEmblem").textContent = sShort;

  document.querySelectorAll("#seriesSwitch .series-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.series === state.activeSeries);
  });

  // Dynamic class switcher buttons from active series metadata
  const modeSwitch = $("workspaceModeSwitch");
  if (modeSwitch && state.seriesMeta && Array.isArray(state.seriesMeta.classes)) {
    const activeView = state.workspace === "preseason" ? "preseason" : cls;
    const clsBtns = state.seriesMeta.classes.map((c) => {
      const cnt = counts[c.id] ?? 0;
      const modeCls = `mode-${c.id.toLowerCase()}`;
      return `<button class="mode-btn ${modeCls} ${activeView === c.id ? "active" : ""}" data-view="${escapeHtml(c.id)}">${escapeHtml(c.display_name)} <span class="tab-pill">${cnt}</span></button>`;
    });
    clsBtns.push(
      `<button class="mode-btn ${activeView === "preseason" ? "active" : ""}" data-view="preseason">Pre-Season <span class="tab-pill" id="preseasonTabPill">${state.preseasonSessions.length}</span></button>`
    );
    modeSwitch.innerHTML = clsBtns.join("");
    modeSwitch.querySelectorAll(".mode-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
  }

  document.body.classList.toggle("rack-stack-mode", !tiered && state.workspace === "season");
  $("benchmarkPanel").classList.toggle("hidden", !tiered);
  $("kpiCard5").classList.toggle("hidden", !tiered);
  $("kpiCardMid").classList.toggle("hidden", !(tiered && tiers.length === 3));
  $("seasonKpiStrip").classList.toggle("kpi-6", tiered && tiers.length === 3);

  $("psKpiCardMid").classList.toggle("hidden", psTiers.length !== 3);
  $("psKpiStrip").classList.toggle("kpi-6", psTiers.length === 3);

  // Chart legends
  $("distChartLegend").classList.toggle("hidden", !tiered);
  if (tiered) {
    const legItems = [...tiers].reverse().map((t) => {
      const st = tierStyle(t, tiers);
      return `<span><i class="dot ${st.dotCls}"></i> ${escapeHtml(t)}</span>`;
    });
    legItems.push(`<span><i class="dot dot-amber"></i> Bubble Zone</span>`);
    $("distChartLegend").innerHTML = legItems.join("");
  }
  if ($("psDistChartLegend")) {
    const psLeg = [...psTiers].reverse().map((t) => {
      const st = tierStyle(t, psTiers);
      return `<span><i class="dot ${st.dotCls}"></i> Projected ${escapeHtml(t)}</span>`;
    });
    psLeg.push(`<span><i class="dot dot-amber"></i> Bubble Zone</span>`);
    $("psDistChartLegend").innerHTML = psLeg.join("");
  }

  // Benchmark panel dynamic labels
  if (tiered) {
    $("benchmarkPanelTitle").textContent = tiers.length === 3 ? "3-Tier Benchmarks" : "Benchmark Score";
    $("lblProPct").textContent = `Top % → ${tiers[0]}`;
    if (tiers.length === 3) {
      $("lblProAmPct").textContent = `Next % → ${tiers[1]}`;
      $("lblStdUpper").textContent = `${tiers[0]} Cutoff (k₁·σ)`;
      $("lblStdLower").textContent = `${tiers[1]} Cutoff (k₂·σ)`;
      $("lblManualUpper").textContent = `${tiers[0]} Cutoff Score`;
      $("lblManualLower").textContent = `${tiers[1]} Cutoff Score`;
      $("gpCtrlGap").textContent = `Finds the optimal 1D 3-cluster performance breaks separating ${tiers.join(", ")} automatically.`;
    } else {
      $("lblStdUpper").textContent = "Std Dev Offset (k·σ)";
      $("lblManualUpper").textContent = "Manual Cutoff Score";
      $("gpCtrlGap").textContent = `Finds the optimal 1D 2-cluster performance cliff separating ${tiers[0]} and ${tiers[1]} automatically.`;
    }
  }

  // Pre-Season benchmark dynamic labels
  $("psLblProPct").textContent = `Top % → ${psTiers[0]}`;
  if (psTiers.length === 3) {
    $("psLblProAmPct").textContent = `Next % → ${psTiers[1]}`;
    $("psLblStdUpper").textContent = `${psTiers[0]} Cutoff (k₁·σ)`;
    $("psLblStdLower").textContent = `${psTiers[1]} Cutoff (k₂·σ)`;
    $("psLblManualUpper").textContent = `${psTiers[0]} Cutoff Score`;
    $("psLblManualLower").textContent = `${psTiers[1]} Cutoff Score`;
    $("psGpCtrlGap").textContent = `Automatically finds the optimal 3-cluster breaks separating ${psTiers.join(", ")}.`;
  } else {
    $("psLblStdUpper").textContent = "Std Dev Offset (k·σ)";
    $("psLblManualUpper").textContent = "Manual Cutoff Score";
    $("psGpCtrlGap").textContent = `Automatically finds the largest performance cliff separating projected ${psTiers[0]} and ${psTiers[1]}.`;
  }

  const classLabel = (state.activeClassMeta && state.activeClassMeta.short_label) || cls;
  $("brandSubtitle").textContent =
    state.workspace === "preseason"
      ? `${sName} · Pre-Season Testing (${psTiers.join(" / ")})`
      : tiered
        ? `${sName} · ${classLabel} Benchmarks & Power Rankings`
        : `${sName} · ${cls} Rack & Stack Power Rankings`;

  $("distChartTitle").textContent = tiered
    ? `Driver Score Distribution & ${tiers.length === 3 ? "Benchmarks" : "Benchmark Score"}`
    : `${cls} Score Distribution (Rack & Stack)`;
  $("distChartHint").textContent = tiered
    ? tiers.length === 3
      ? "Drag either benchmark handle to test manual 3-tier cutoffs · Click any driver node to inspect"
      : "Drag the amber benchmark handle to test manual cutoffs · Click any driver node to inspect"
    : `Pure ${cls} rack-and-stack power distribution · Click any driver node to inspect`;
  $("trendChartTitle").textContent = tiered ? "Benchmark Trend" : `${cls} Field Mean Trend`;
  $("trendChartHint").textContent = tiered
    ? tiers.length === 3
      ? `${tiers[0]} / ${tiers[1]} Benchmarks vs. Field Mean by Round`
      : "Benchmark vs. Field Mean by Round"
    : "Average Field Score by Round";

  $("tabBtnPlacement").textContent = tiered ? "Driver Placement" : `${cls} Rack & Stack`;
  $("tabBtnLeagueRoster").innerHTML = `${tiered ? "League Roster" : `${cls} Roster`} <span class="tab-pill" id="leagueRosterCountPill">${(state.roster || []).length}</span>`;
  $("thDeltaCol").textContent = tiered ? "Δ Benchmark" : "Gap to #1";

  if (!tiered) {
    state.rosterFilter = "all";
    state.leagueRosterFilter = "all";
  }

  renderDynamicFilterChips();
}

function getActiveSeasonEval() {
  if (state.seasonScope !== "all" && state.sessionEvaluations[state.seasonScope]) {
    return state.sessionEvaluations[state.seasonScope];
  }
  return state.evaluation;
}

function getActivePreseasonEval() {
  if (state.psScope !== "all" && state.preseasonSessionEvaluations[state.psScope]) {
    return state.preseasonSessionEvaluations[state.psScope];
  }
  return state.preseasonEvaluation;
}

function sessionTrackLabel(s) {
  if (!s) return "Session";
  return (s.track_name || "").trim() || (s.event_name || "").trim() || `Round ${s.round_number || ""}`.trim();
}

function renderScopeSelectors() {
  const sSel = $("seasonScopeSelect");
  const sOpts = [
    `<option value="all">Full Season (All Included Rounds)</option>`,
    ...state.sessions
      .filter((s) => state.sessionEvaluations[String(s.id)])
      .map(
        (s) =>
          `<option value="${s.id}">Round ${s.round_number} — ${escapeHtml(sessionTrackLabel(s))}${s.included ? "" : " (Excluded)"}</option>`
      ),
  ];
  sSel.innerHTML = sOpts.join("");
  sSel.value = state.seasonScope;

  if (state.seasonScope === "all") {
    const inc = state.sessions.filter((s) => s.included).length;
    $("seasonScopeMeta").textContent = inc ? `${inc} included round(s)` : "";
  } else {
    const ev = state.sessionEvaluations[state.seasonScope];
    const sm = ev && ev.session_meta;
    $("seasonScopeMeta").textContent = sm
      ? [sm.event_date, "Single-Race Power Ranking"].filter(Boolean).join(" · ")
      : "";
  }

  const pSel = $("psScopeSelect");
  const pOpts = [
    `<option value="all">All Pre-Season Testing Sessions</option>`,
    ...state.preseasonSessions
      .filter((s) => state.preseasonSessionEvaluations[String(s.id)])
      .map(
        (s) =>
          `<option value="${s.id}">Test ${s.round_number} — ${escapeHtml(sessionTrackLabel(s))}${s.included ? "" : " (Excluded)"}</option>`
      ),
  ];
  pSel.innerHTML = pOpts.join("");
  pSel.value = state.psScope;

  if (state.psScope === "all") {
    const inc = state.preseasonSessions.filter((s) => s.included).length;
    $("psScopeMeta").textContent = inc ? `${inc} included test(s)` : "";
  } else {
    const ev = state.preseasonSessionEvaluations[state.psScope];
    const sm = ev && ev.session_meta;
    $("psScopeMeta").textContent = sm
      ? [sm.event_date, "Single-Test Power Ranking"].filter(Boolean).join(" · ")
      : "";
  }
}

function renderSeasonSelect() {
  const sel = $("seasonSelect");
  sel.innerHTML = state.seasons
    .map(
      (s) =>
        `<option value="${escapeHtml(s)}" ${s === state.activeSeason ? "selected" : ""}>${escapeHtml(s)}</option>`
    )
    .join("");
}

function renderPresets() {
  const sel = $("presetSelect");
  const current = sel.value;
  sel.innerHTML =
    `<option value="">Load weight preset…</option>` +
    Object.keys(state.presets)
      .map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`)
      .join("");
  if (current && state.presets[current]) sel.value = current;
}

function syncControlsFromConfig(cfg) {
  // Main weights
  $("weight_qualifying").value = cfg.weight_qualifying;
  $("weight_finishing").value = cfg.weight_finishing;
  $("weight_racecraft").value = cfg.weight_racecraft;
  $("weight_irating").value = cfg.weight_irating ?? 10;
  updateWeightVisuals(cfg);

  // Sub-weights & thresholds
  $("subweight_race_pace").value = cfg.subweight_race_pace;
  const pacePct = Number(cfg.subweight_race_pace);
  $("valFinSplit").textContent = `${pacePct}% / ${100 - pacePct}%`;

  $("subweight_incidents").value = cfg.subweight_incidents;
  $("valSwInc").textContent = cfg.subweight_incidents;
  $("subweight_pos_delta").value = cfg.subweight_pos_delta;
  $("valSwDelta").textContent = cfg.subweight_pos_delta;
  $("subweight_completion").value = cfg.subweight_completion;
  $("valSwComp").textContent = cfg.subweight_completion;

  $("quali_pace_ceiling_pct").value = cfg.quali_pace_ceiling_pct;
  $("race_pace_ceiling_pct").value = cfg.race_pace_ceiling_pct;
  $("max_incidents_per_lap").value = cfg.max_incidents_per_lap;
  $("pace_reference_mode").value = cfg.pace_reference_mode;
  $("missing_quali_mode").value = cfg.missing_quali_mode;

  // iRating normalization controls
  const irMode = cfg.irating_mode || "fixed_range";
  $("irating_mode").value = irMode;
  $("irating_floor").value = cfg.irating_floor ?? 1000;
  $("irating_ceiling").value = cfg.irating_ceiling ?? 4500;
  $("ctrlIratingRange").classList.toggle("hidden", irMode !== "fixed_range");

  // Goalpost controls
  const tiers = activeTiers();
  const isThree = tiers.length === 3;
  document.querySelectorAll("#goalpostModeButtons .seg-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === cfg.goalpost_mode);
  });
  $("gpCtrlPercentile").classList.toggle("hidden", cfg.goalpost_mode !== "percentile");
  $("gpCtrlPercentileLower").classList.toggle("hidden", !(isThree && cfg.goalpost_mode === "percentile"));
  $("gpCtrlStddev").classList.toggle("hidden", cfg.goalpost_mode !== "stddev");
  $("gpCtrlStddevLower").classList.toggle("hidden", !(isThree && cfg.goalpost_mode === "stddev"));
  $("gpCtrlManual").classList.toggle("hidden", cfg.goalpost_mode !== "manual");
  $("gpCtrlManualLower").classList.toggle("hidden", !(isThree && cfg.goalpost_mode === "manual"));
  $("gpCtrlGap").classList.toggle("hidden", cfg.goalpost_mode !== "natural_gap");

  const proPct = Number(cfg.pro_percentile_pct ?? 40);
  const proAmPct = Number(cfg.pro_am_percentile_pct ?? 35);
  $("pro_percentile_pct").value = proPct;
  $("valProPct").textContent = `${proPct.toFixed(0)}%`;
  $("pro_am_percentile_pct").value = proAmPct;
  $("valProAmPct").textContent = `${proAmPct.toFixed(0)}%`;
  if (isThree) {
    const rem = Math.max(5, Math.round(100 - proPct - proAmPct));
    $("lblRemainingPct").textContent = `(${tiers[2]}: ${rem}%)`;
  }

  $("stddev_offset").value = cfg.stddev_offset;
  const sd = Number(cfg.stddev_offset);
  $("valStdOffset").textContent = `${sd >= 0 ? "+" : ""}${sd.toFixed(2)}σ`;

  const sdLo = Number(cfg.stddev_offset_lower ?? -0.5);
  $("stddev_offset_lower").value = sdLo;
  $("valStdOffsetLower").textContent = `${sdLo >= 0 ? "+" : ""}${sdLo.toFixed(2)}σ`;

  $("manual_cutoff").value = cfg.manual_cutoff;
  $("valManualCutoff").textContent = Number(cfg.manual_cutoff).toFixed(1);

  const mcLo = Number(cfg.manual_cutoff_lower ?? 70);
  $("manual_cutoff_lower").value = mcLo;
  $("valManualCutoffLower").textContent = mcLo.toFixed(1);

  $("bubble_margin").value = cfg.bubble_margin;
  $("valBubbleMargin").textContent = `±${Number(cfg.bubble_margin).toFixed(1)}`;

  // History controls
  $("history_mode").value = cfg.history_mode;
  $("ctrlRollingWindow").classList.toggle("hidden", cfg.history_mode !== "rolling");
  $("ctrlRecencyDecay").classList.toggle("hidden", cfg.history_mode !== "recency_weighted");

  $("rolling_window").value = cfg.rolling_window;
  $("valRolling").textContent = cfg.rolling_window;

  $("recency_decay").value = cfg.recency_decay;
  $("valDecay").textContent = Number(cfg.recency_decay).toFixed(2);

  $("drop_worst_races").value = String(cfg.drop_worst_races);
  $("min_races_for_goalpost").value = cfg.min_races_for_goalpost;
}

function updateWeightVisuals(cfg) {
  const wq = Number(cfg.weight_qualifying);
  const wf = Number(cfg.weight_finishing);
  const wr = Number(cfg.weight_racecraft);
  const wi = Number(cfg.weight_irating ?? 0);
  const total = Math.max(wq + wf + wr + wi, 0.0001);
  const pq = (wq / total) * 100;
  const pf = (wf / total) * 100;
  const pr = (wr / total) * 100;
  const pi = (wi / total) * 100;

  $("valWQuali").textContent = wq.toFixed(0);
  $("pctWQuali").textContent = `(${pq.toFixed(0)}%)`;
  $("valWFinish").textContent = wf.toFixed(0);
  $("pctWFinish").textContent = `(${pf.toFixed(0)}%)`;
  $("valWRacecraft").textContent = wr.toFixed(0);
  $("pctWRacecraft").textContent = `(${pr.toFixed(0)}%)`;
  $("valWIrating").textContent = wi.toFixed(0);
  $("pctWIrating").textContent = `(${pi.toFixed(0)}%)`;

  $("wbQuali").style.width = `${pq}%`;
  $("wbFinish").style.width = `${pf}%`;
  $("wbRacecraft").style.width = `${pr}%`;
  $("wbIrating").style.width = `${pi}%`;
}

function readConfigFromControls() {
  const pacePct = Number($("subweight_race_pace").value);
  return {
    ...state.config,
    weight_qualifying: Number($("weight_qualifying").value),
    weight_finishing: Number($("weight_finishing").value),
    weight_racecraft: Number($("weight_racecraft").value),
    weight_irating: Number($("weight_irating").value),
    subweight_race_pace: pacePct,
    subweight_finish_pos: 100 - pacePct,
    subweight_incidents: Number($("subweight_incidents").value),
    subweight_pos_delta: Number($("subweight_pos_delta").value),
    subweight_completion: Number($("subweight_completion").value),
    quali_pace_ceiling_pct: Number($("quali_pace_ceiling_pct").value) || 4.0,
    race_pace_ceiling_pct: Number($("race_pace_ceiling_pct").value) || 4.5,
    max_incidents_per_lap: Number($("max_incidents_per_lap").value) || 0.5,
    pace_reference_mode: $("pace_reference_mode").value,
    missing_quali_mode: $("missing_quali_mode").value,
    irating_mode: $("irating_mode").value,
    irating_floor: Number($("irating_floor").value) || 0,
    irating_ceiling: Number($("irating_ceiling").value) || 4500,
    pro_percentile_pct: Number($("pro_percentile_pct").value),
    pro_am_percentile_pct: Number($("pro_am_percentile_pct").value),
    stddev_offset: Number($("stddev_offset").value),
    stddev_offset_lower: Number($("stddev_offset_lower").value),
    manual_cutoff: Number($("manual_cutoff").value),
    manual_cutoff_lower: Number($("manual_cutoff_lower").value),
    bubble_margin: Number($("bubble_margin").value),
    history_mode: $("history_mode").value,
    rolling_window: Number($("rolling_window").value),
    recency_decay: Number($("recency_decay").value),
    drop_worst_races: Number($("drop_worst_races").value),
    min_races_for_goalpost: Math.max(1, Number($("min_races_for_goalpost").value) || 1),
  };
}

function scheduleConfigPreview() {
  state.config = readConfigFromControls();
  syncControlsFromConfig(state.config);
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => {
    try {
      const res = await api().preview_config(
        state.activeSeason,
        state.config,
        state.activeClass,
        state.activeSeries
      );
      state.evaluation = res.evaluation;
      if (res.session_evaluations) state.sessionEvaluations = res.session_evaluations;
      if (res.roster) state.roster = res.roster;
      renderEvaluation(getActiveSeasonEval());
      renderLeagueRosterTab();
    } catch (err) {
      console.error(err);
    }
  }, 35);
}

async function commitConfigSave() {
  clearTimeout(previewTimer);
  state.config = readConfigFromControls();
  syncControlsFromConfig(state.config);
  try {
    const res = await api().save_config(
      state.activeSeason,
      state.config,
      state.activeClass,
      state.activeSeries
    );
    state.evaluation = res.evaluation;
    if (res.session_evaluations) state.sessionEvaluations = res.session_evaluations;
    if (res.roster) state.roster = res.roster;
    renderEvaluation(getActiveSeasonEval());
    renderLeagueRosterTab();
  } catch (err) {
    showToast(`Error saving settings: ${err}`, "error");
  }
}

// ── Render Evaluation (KPIs, Charts, Roster) ─────────────────────────────────

function renderEvaluation(ev) {
  if (!ev) return;
  const gp = ev.goalpost;
  const sum = ev.summary;
  const tiers = activeTiers();
  const tiered = tiers.length >= 2;
  const isThree = tiers.length === 3 && gp.cutoff_lower !== null && gp.cutoff_lower !== undefined;
  const drivers = ev.drivers || [];

  $("badgeCutoffLive").textContent = isThree
    ? `${tiers[0]}: ${gp.cutoff.toFixed(1)}`
    : `${gp.cutoff.toFixed(1)} pts`;
  $("badgeCutoffLowerLive").classList.toggle("hidden", !isThree);
  if (isThree) {
    $("badgeCutoffLowerLive").textContent = `${tiers[1]}: ${Number(gp.cutoff_lower).toFixed(1)}`;
  }
  $("goalpostExplanation").textContent = gp.explanation;

  if (tiered) {
    const tTop = tiers[0];
    const tBot = tiers[tiers.length - 1];
    const tCounts = sum.tier_counts || {};
    const topSug = tCounts[tTop] ?? sum.pro_count ?? 0;
    const botSug = tCounts[tBot] ?? sum.gtd_count ?? 0;

    $("kpiCard1").className = "kpi-card kpi-amber";
    $("kpiCard2").className = "kpi-card kpi-pro";
    $("kpiCard3").className = "kpi-card kpi-gtd";
    $("kpiLabel1").textContent = isThree ? "Benchmarks" : "Benchmark Score";
    $("kpiCutoff").textContent = sum.total_drivers
      ? isThree
        ? `${gp.cutoff.toFixed(1)} / ${Number(gp.cutoff_lower).toFixed(1)}`
        : `${gp.cutoff.toFixed(2)}`
      : "--";
    $("kpiCutoffSub").textContent = sum.total_drivers
      ? `Mean ${gp.mean.toFixed(1)} · Med ${gp.median.toFixed(1)} · σ ${gp.stdev.toFixed(1)}`
      : "No drivers scored";

    const curTopCount = drivers.filter((d) => d.current_league_class === tTop).length;
    const curBotCount = drivers.filter((d) => d.current_league_class === tBot).length;

    $("kpiLabel2").textContent = tTop;
    $("kpiProCount").textContent = `${curTopCount}/${topSug}`;
    const proPct = sum.total_drivers ? ((topSug / sum.total_drivers) * 100).toFixed(0) : 0;
    $("kpiProPct").textContent = `Current / Suggested (${proPct}% of ${sum.total_drivers})`;

    if (isThree) {
      const tMid = tiers[1];
      const midSug = tCounts[tMid] ?? sum.mid_count ?? 0;
      const curMidCount = drivers.filter((d) => d.current_league_class === tMid).length;
      const midPct = sum.total_drivers ? ((midSug / sum.total_drivers) * 100).toFixed(0) : 0;
      $("kpiLabelMid").textContent = tMid;
      $("kpiMidCount").textContent = `${curMidCount}/${midSug}`;
      $("kpiMidPct").textContent = `Current / Suggested (${midPct}% of ${sum.total_drivers})`;
    }

    $("kpiLabel3").textContent = tBot;
    $("kpiGtdCount").textContent = `${curBotCount}/${botSug}`;
    const gtdPct = sum.total_drivers ? ((botSug / sum.total_drivers) * 100).toFixed(0) : 0;
    $("kpiGtdPct").textContent = `Current / Suggested (${gtdPct}% of ${sum.total_drivers})`;

    $("kpiLabel4").textContent = "On the Bubble";
    $("kpiBubbleCount").textContent = String(sum.bubble_count);
    $("kpiBubbleSub").textContent = `Within ±${Number(ev.config.bubble_margin).toFixed(1)} pts`;

    $("kpiLabel5").textContent = "Season Movement";
    $("kpiMovement").textContent = `▲ ${sum.promoted_count} / ▼ ${sum.relegated_count}`;
    $("kpiMovementSub").textContent = sum.prev_season_name
      ? `vs ${sum.prev_season_name}`
      : "No prior season";
  } else {
    const leader = drivers[0] || null;
    $("kpiCard1").className = "kpi-card kpi-amber";
    $("kpiCard2").className = "kpi-card kpi-neutral";
    $("kpiCard3").className = "kpi-card kpi-neutral";
    $("kpiLabel1").textContent = `${state.activeClass} Leader`;
    $("kpiCutoff").textContent = leader ? `${leader.final_score.toFixed(2)}` : "--";
    $("kpiCutoffSub").textContent = leader ? leader.driver_name : `No ${state.activeClass} races yet`;

    $("kpiLabel2").textContent = "Field Average";
    $("kpiProCount").textContent = sum.total_drivers ? gp.mean.toFixed(1) : "--";
    $("kpiProPct").textContent = sum.total_drivers
      ? `Med ${gp.median.toFixed(1)} · σ ${gp.stdev.toFixed(1)}`
      : "No drivers scored";

    $("kpiLabel3").textContent = `${state.activeClass} Drivers`;
    $("kpiGtdCount").textContent = String(sum.total_drivers);
    $("kpiGtdPct").textContent = "Active rack & stack";

    $("kpiLabel4").textContent = "Race Rounds";
    $("kpiBubbleCount").textContent = String(sum.sessions_included);
    $("kpiBubbleSub").textContent = `${state.activeClass} included rounds`;
  }
  $("sessionCountPill").textContent = String(state.sessions.length);

  const inactBtn = $("btnInactiveIndicator");
  if (sum.inactive_count > 0) {
    inactBtn.textContent = `${sum.inactive_count} inactive excluded`;
    inactBtn.classList.remove("hidden");
  } else {
    inactBtn.classList.add("hidden");
  }

  renderDistributionChart(ev);
  renderTrendChart(state.evaluation || ev);
  renderRosterTable(ev);
}

// ── Interactive SVG Distribution & Moving Goalpost Chart ─────────────────────

function renderDistributionChart(ev) {
  const svg = $("distChartSvg");
  const wrap = $("distChartWrap");
  const width = Math.max(wrap.clientWidth || 640, 320);
  const height = Math.max(wrap.clientHeight || 225, 180);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

  const drivers = ev.drivers || [];
  if (!drivers.length) {
    svg.innerHTML = `
      <text x="${width / 2}" y="${height / 2}" text-anchor="middle" fill="#71717a" font-size="13">
        Import iRacing results or click "Load Demo Season" to visualize the Benchmark Score
      </text>`;
    return;
  }

  const gp = ev.goalpost;
  const tiers = activeTiers();
  const tiered = tiers.length >= 2;
  const isThree = tiers.length === 3 && gp.cutoff_lower !== null && gp.cutoff_lower !== undefined;
  const cutoff = gp.cutoff;
  const cutoffLo = isThree ? Number(gp.cutoff_lower) : null;
  const bubble = Number(ev.config.bubble_margin) || 0;

  const scores = drivers.map((d) => d.final_score);
  const rawMin = Math.min(...scores, (isThree ? cutoffLo : cutoff) - bubble);
  const rawMax = Math.max(...scores, cutoff + bubble);
  const pad = Math.max((rawMax - rawMin) * 0.12, 4);
  const xMin = Math.max(50, Math.floor(rawMin - pad));
  const xMax = Math.min(100, Math.ceil(rawMax + pad));
  const xSpan = Math.max(xMax - xMin, 5);

  const ml = 38;
  const mr = 24;
  const mt = 32;
  const mb = 30;
  const plotW = width - ml - mr;
  const plotH = height - mt - mb;

  const xOf = (score) => ml + ((score - xMin) / xSpan) * plotW;
  const scoreOfX = (px) => Math.max(50, Math.min(100, xMin + ((px - ml) / plotW) * xSpan));

  const cutX = xOf(cutoff);
  const cutLoX = isThree ? xOf(cutoffLo) : null;
  const bLeftX = xOf(Math.max(xMin, cutoff - bubble));
  const bRightX = xOf(Math.min(xMax, cutoff + bubble));
  const bLoLeftX = isThree ? xOf(Math.max(xMin, cutoffLo - bubble)) : null;
  const bLoRightX = isThree ? xOf(Math.min(xMax, cutoffLo + bubble)) : null;
  const meanX = xOf(gp.mean);

  // Stack / beeswarm y-positions so nearby drivers never overlap
  const sortedByScore = [...drivers].sort((a, b) => a.final_score - b.final_score);
  const placed = [];
  const radius = drivers.length > 35 ? 6 : 7.5;
  const minDist = radius * 2.35;
  const centerY = mt + plotH * 0.54;

  for (const d of sortedByScore) {
    const cx = xOf(d.final_score);
    let bestY = centerY;
    for (let step = 0; step < 18; step++) {
      const sign = step % 2 === 0 ? 1 : -1;
      const tier = Math.ceil(step / 2);
      const candY = centerY + sign * tier * (radius * 2.15);
      if (candY < mt + radius + 4 || candY > mt + plotH - radius - 4) continue;
      const collides = placed.some(
        (p) => Math.hypot(p.x - cx, p.y - candY) < minDist
      );
      if (!collides) {
        bestY = candY;
        break;
      }
    }
    placed.push({ d, x: cx, y: bestY });
  }

  // Grid ticks
  const tickCount = 6;
  let gridHtml = "";
  for (let i = 0; i <= tickCount; i++) {
    const val = xMin + (xSpan * i) / tickCount;
    const gx = xOf(val);
    gridHtml += `
      <line x1="${gx.toFixed(1)}" y1="${mt}" x2="${gx.toFixed(1)}" y2="${mt + plotH}" stroke="#27272a" stroke-dasharray="3 3" />
      <text x="${gx.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#71717a" font-size="11" font-family="Consolas, monospace">${val.toFixed(0)}</text>`;
  }

  const accent = activeClassAccent();
  const rackNodeFg = activeClassNodeFg();
  const topScore = drivers.length ? drivers[0].final_score : 50;

  // Driver nodes
  const nodesHtml = placed
    .map(({ d, x, y }) => {
      const st = tiered ? tierStyle(d.assigned_class, tiers) : null;
      const fill = tiered ? st.color : accent;
      const txtFg = tiered ? st.nodeFg : rackNodeFg;
      const stroke = tiered && d.on_bubble ? "#fbbf24" : tiered && d.is_locked ? "#a5b4fc" : "#09090b";
      const strokeW = tiered && (d.on_bubble || d.is_locked) ? 2.4 : 1.5;
      const initials = d.driver_name
        .split(/\s+/)
        .map((w) => w[0] || "")
        .join("")
        .slice(0, 2)
        .toUpperCase();
      return `
        <g class="drv-node" data-driver-key="${escapeHtml(d.driver_key)}" style="cursor: pointer;">
          <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${radius}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeW}" />
          ${
            radius >= 7
              ? `<text x="${x.toFixed(1)}" y="${(y + 3).toFixed(1)}" text-anchor="middle" fill="${txtFg}" font-size="7.5" font-weight="800" pointer-events="none">${escapeHtml(initials)}</text>`
              : ""
          }
        </g>`;
    })
    .join("");

  let zoneHtml = "";
  if (isThree) {
    const stTop = tierStyle(tiers[0], tiers);
    const stMid = tierStyle(tiers[1], tiers);
    const stBot = tierStyle(tiers[2], tiers);
    const midCenterX = (cutLoX + cutX) / 2;
    zoneHtml = `
      <rect x="${ml}" y="${mt}" width="${Math.max(0, cutLoX - ml).toFixed(1)}" height="${plotH}" fill="${stBot.zoneBg}" />
      <rect x="${cutLoX.toFixed(1)}" y="${mt}" width="${Math.max(0, cutX - cutLoX).toFixed(1)}" height="${plotH}" fill="${stMid.zoneBg}" />
      <rect x="${cutX.toFixed(1)}" y="${mt}" width="${Math.max(0, ml + plotW - cutX).toFixed(1)}" height="${plotH}" fill="${stTop.zoneBg}" />
      ${bubble > 0 ? `<rect x="${bLoLeftX.toFixed(1)}" y="${mt}" width="${Math.max(0, bLoRightX - bLoLeftX).toFixed(1)}" height="${plotH}" fill="rgba(245, 158, 11, 0.12)" />` : ""}
      ${bubble > 0 ? `<rect x="${bLeftX.toFixed(1)}" y="${mt}" width="${Math.max(0, bRightX - bLeftX).toFixed(1)}" height="${plotH}" fill="rgba(245, 158, 11, 0.12)" />` : ""}
      <text x="${ml + 8}" y="${mt + 15}" fill="${stBot.text}" font-size="10.5" font-weight="700" opacity="0.9">◀ ${escapeHtml(tiers[2].toUpperCase())}</text>
      <text x="${midCenterX.toFixed(1)}" y="${mt + 15}" text-anchor="middle" fill="${stMid.text}" font-size="10.5" font-weight="700" opacity="0.95">${escapeHtml(tiers[1].toUpperCase())}</text>
      <text x="${ml + plotW - 8}" y="${mt + 15}" text-anchor="end" fill="${stTop.text}" font-size="10.5" font-weight="700" opacity="0.9">${escapeHtml(tiers[0].toUpperCase())} ▶</text>`;
  } else if (tiered) {
    const stTop = tierStyle(tiers[0], tiers);
    const stBot = tierStyle(tiers[1], tiers);
    zoneHtml = `
      <rect x="${ml}" y="${mt}" width="${Math.max(0, cutX - ml).toFixed(1)}" height="${plotH}" fill="${stBot.zoneBg}" />
      <rect x="${cutX.toFixed(1)}" y="${mt}" width="${Math.max(0, ml + plotW - cutX).toFixed(1)}" height="${plotH}" fill="${stTop.zoneBg}" />
      ${bubble > 0 ? `<rect x="${bLeftX.toFixed(1)}" y="${mt}" width="${Math.max(0, bRightX - bLeftX).toFixed(1)}" height="${plotH}" fill="rgba(245, 158, 11, 0.13)" />` : ""}
      <text x="${ml + 8}" y="${mt + 15}" fill="${stBot.text}" font-size="10.5" font-weight="700" opacity="0.9">◀ ${escapeHtml(tiers[1].toUpperCase())}</text>
      <text x="${ml + plotW - 8}" y="${mt + 15}" text-anchor="end" fill="${stTop.text}" font-size="10.5" font-weight="700" opacity="0.9">${escapeHtml(tiers[0].toUpperCase())} ▶</text>`;
  } else {
    const rackBg = state.activeSeries === "imsa" && state.activeClass === "GTP"
      ? "rgba(255, 255, 255, 0.05)"
      : state.activeSeries === "wec" && state.activeClass === "GTP"
        ? "rgba(239, 68, 68, 0.06)"
        : "rgba(59, 130, 246, 0.06)";
    zoneHtml = `
      <rect x="${ml}" y="${mt}" width="${plotW}" height="${plotH}" fill="${rackBg}" />
      <text x="${ml + plotW - 8}" y="${mt + 15}" text-anchor="end" fill="${accent}" font-size="10.5" font-weight="700" opacity="0.95">${escapeHtml(state.activeClass)} RACK &amp; STACK ▶</text>`;
  }

  let handlesHtml = "";
  if (tiered) {
    handlesHtml += `
      <g id="goalpostHandle" style="cursor: ew-resize;">
        <line x1="${cutX.toFixed(1)}" y1="${mt - 4}" x2="${cutX.toFixed(1)}" y2="${mt + plotH}" stroke="#f59e0b" stroke-width="2.5" />
        <rect x="${(cutX - 34).toFixed(1)}" y="4" width="68" height="20" rx="5" fill="#f59e0b" />
        <text x="${cutX.toFixed(1)}" y="17.5" text-anchor="middle" fill="#09090b" font-size="11" font-weight="800" font-family="Consolas, monospace">⇄ ${cutoff.toFixed(1)}</text>
      </g>`;
    if (isThree) {
      handlesHtml += `
        <g id="goalpostHandleLower" style="cursor: ew-resize;">
          <line x1="${cutLoX.toFixed(1)}" y1="${mt - 4}" x2="${cutLoX.toFixed(1)}" y2="${mt + plotH}" stroke="#e2e8f0" stroke-width="2.5" />
          <rect x="${(cutLoX - 34).toFixed(1)}" y="4" width="68" height="20" rx="5" fill="#e2e8f0" />
          <text x="${cutLoX.toFixed(1)}" y="17.5" text-anchor="middle" fill="#09090b" font-size="11" font-weight="800" font-family="Consolas, monospace">⇄ ${cutoffLo.toFixed(1)}</text>
        </g>`;
    }
  }

  svg.innerHTML = `
    ${zoneHtml}
    ${gridHtml}
    <line x1="${ml}" y1="${mt + plotH}" x2="${ml + plotW}" y2="${mt + plotH}" stroke="#3f3f46" />
    <line x1="${meanX.toFixed(1)}" y1="${mt}" x2="${meanX.toFixed(1)}" y2="${mt + plotH}" stroke="#a1a1aa" stroke-width="1.2" stroke-dasharray="4 4" opacity="0.65" />
    <text x="${meanX.toFixed(1)}" y="${mt - 14}" text-anchor="middle" fill="#a1a1aa" font-size="9.5">Mean ${gp.mean.toFixed(1)}</text>
    ${nodesHtml}
    ${handlesHtml}
  `;

  svg._scoreOfX = scoreOfX;

  const tooltip = $("chartTooltip");
  const driverMap = new Map(drivers.map((d) => [d.driver_key, d]));

  svg.querySelectorAll(".drv-node").forEach((node) => {
    const key = node.dataset.driverKey;
    const d = driverMap.get(key);
    if (!d) return;

    node.addEventListener("mouseenter", (e) => {
      const gap = d.final_score - topScore;
      const rightLbl = tiered ? d.assigned_class : state.activeClass;
      const rightClr = tiered ? tierStyle(d.assigned_class, tiers).text : accent;
      const deltaText = tiered
        ? `(${d.delta_to_cutoff >= 0 ? "+" : ""}${d.delta_to_cutoff.toFixed(2)} vs ${d.nearest_cutoff_label || "Benchmark"})`
        : d.rank === 1
          ? "(Leader)"
          : `(${gap.toFixed(2)} to #1)`;
      tooltip.innerHTML = `
        <div style="display:flex;justify-content:space-between;gap:12px;margin-bottom:4px;">
          <strong>#${d.rank} ${escapeHtml(d.driver_name)}</strong>
          <span style="color:${rightClr};font-weight:700;">${escapeHtml(rightLbl)}</span>
        </div>
        <div style="font-family:Consolas,monospace;font-size:12px;margin-bottom:4px;">
          Total: <strong>${d.final_score.toFixed(2)}</strong> ${deltaText}
        </div>
        <div style="color:#93a4be;font-size:11px;">
          Q: ${d.quali_score !== null ? d.quali_score.toFixed(1) : "--"} · F: ${d.finishing_score.toFixed(1)} · RC: ${d.racecraft_score.toFixed(1)} · iR: ${d.irating_score !== null && d.irating_score !== undefined ? d.irating_score.toFixed(1) : "--"}
        </div>
        ${tiered && d.on_bubble ? `<div style="color:#fbbf24;font-size:11px;margin-top:3px;">★ On the Bubble</div>` : ""}
        ${tiered && d.is_locked ? `<div style="color:#c7d2fe;font-size:11px;margin-top:2px;">🔒 Locked by Steward</div>` : ""}
      `;
      tooltip.classList.remove("hidden");
      positionTooltip(e, wrap, tooltip);
    });

    node.addEventListener("mousemove", (e) => positionTooltip(e, wrap, tooltip));
    node.addEventListener("mouseleave", () => tooltip.classList.add("hidden"));
    node.addEventListener("click", () => openDriverInspector(key));
  });

  const handle = $("goalpostHandle");
  if (handle) {
    handle.addEventListener("mousedown", (e) => {
      e.preventDefault();
      state.draggingGoalpost = "upper";
      state.config.goalpost_mode = "manual";
      state.config.manual_cutoff = cutoff;
      if (isThree) state.config.manual_cutoff_lower = cutoffLo;
      syncControlsFromConfig(state.config);
    });
  }
  const handleLo = $("goalpostHandleLower");
  if (handleLo) {
    handleLo.addEventListener("mousedown", (e) => {
      e.preventDefault();
      state.draggingGoalpost = "lower";
      state.config.goalpost_mode = "manual";
      state.config.manual_cutoff = cutoff;
      state.config.manual_cutoff_lower = cutoffLo;
      syncControlsFromConfig(state.config);
    });
  }
}

function positionTooltip(e, wrap, tooltip) {
  const rect = wrap.getBoundingClientRect();
  let x = e.clientX - rect.left + 14;
  let y = e.clientY - rect.top - 12;
  if (x + 210 > rect.width) x = e.clientX - rect.left - 210;
  if (y + 100 > rect.height) y = rect.height - 104;
  tooltip.style.left = `${Math.max(8, x)}px`;
  tooltip.style.top = `${Math.max(8, y)}px`;
}

// ── Goalpost Trend Chart Across Rounds ───────────────────────────────────────

function renderTrendChart(ev) {
  const svg = $("trendChartSvg");
  const wrap = $("trendChartWrap");
  const width = Math.max(wrap.clientWidth || 280, 220);
  const height = Math.max(wrap.clientHeight || 225, 180);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

  const hist = ev.goalpost_history || [];
  if (!hist.length) {
    svg.innerHTML = `<text x="${width / 2}" y="${height / 2}" text-anchor="middle" fill="#71717a" font-size="12">No rounds yet</text>`;
    return;
  }

  const ml = 34;
  const mr = 18;
  const mt = 24;
  const mb = 30;
  const plotW = width - ml - mr;
  const plotH = height - mt - mb;

  const tiers = activeTiers();
  const tiered = tiers.length >= 2;
  const isThree = tiers.length === 3 && hist.some((h) => h.cutoff_lower !== null && h.cutoff_lower !== undefined);
  const accent = activeClassAccent();
  const vals = tiered
    ? hist.flatMap((h) => (isThree && h.cutoff_lower != null ? [h.cutoff, h.cutoff_lower, h.mean] : [h.cutoff, h.mean]))
    : hist.map((h) => h.mean);
  const yMin = Math.max(50, Math.floor(Math.min(...vals) - 4));
  const yMax = Math.min(100, Math.ceil(Math.max(...vals) + 4));
  const ySpan = Math.max(yMax - yMin, 8);

  const xOf = (idx) =>
    hist.length === 1 ? ml + plotW / 2 : ml + (idx / (hist.length - 1)) * plotW;
  const yOf = (v) => mt + plotH - ((v - yMin) / ySpan) * plotH;

  let gridHtml = "";
  for (let i = 0; i <= 4; i++) {
    const v = yMin + (ySpan * i) / 4;
    const gy = yOf(v);
    gridHtml += `
      <line x1="${ml}" y1="${gy.toFixed(1)}" x2="${ml + plotW}" y2="${gy.toFixed(1)}" stroke="#27272a" stroke-dasharray="3 3" />
      <text x="${ml - 6}" y="${(gy + 3.5).toFixed(1)}" text-anchor="end" fill="#71717a" font-size="10" font-family="Consolas, monospace">${v.toFixed(0)}</text>`;
  }

  const gpPts = hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.cutoff).toFixed(1)}`).join(" ");
  const gpLoPts = isThree
    ? hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.cutoff_lower ?? h.cutoff).toFixed(1)}`).join(" ")
    : "";
  const meanPts = hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.mean).toFixed(1)}`).join(" ");

  const dotsHtml = hist
    .map((h, i) => {
      const cx = xOf(i);
      const cyGp = yOf(h.cutoff);
      const cyMean = yOf(h.mean);
      if (!tiered) {
        return `
          <circle cx="${cx.toFixed(1)}" cy="${cyMean.toFixed(1)}" r="4.5" fill="${accent}" stroke="#09090b" stroke-width="1.5" />
          <text x="${cx.toFixed(1)}" y="${(cyMean - 9).toFixed(1)}" text-anchor="middle" fill="${accent}" font-size="10" font-weight="700" font-family="Consolas, monospace">${h.mean.toFixed(1)}</text>
          <text x="${cx.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#93a4be" font-size="10.5">R${h.round_number}</text>`;
      }
      let loHtml = "";
      if (isThree && h.cutoff_lower != null) {
        const cyLo = yOf(h.cutoff_lower);
        loHtml = `
          <circle cx="${cx.toFixed(1)}" cy="${cyLo.toFixed(1)}" r="4" fill="#38bdf8" stroke="#09090b" stroke-width="1.5" />
          <text x="${cx.toFixed(1)}" y="${(cyLo + 13).toFixed(1)}" text-anchor="middle" fill="#7dd3fc" font-size="9.5" font-weight="700" font-family="Consolas, monospace">${Number(h.cutoff_lower).toFixed(1)}</text>`;
      }
      return `
        <circle cx="${cx.toFixed(1)}" cy="${cyMean.toFixed(1)}" r="3" fill="#94a3b8" />
        <circle cx="${cx.toFixed(1)}" cy="${cyGp.toFixed(1)}" r="4.5" fill="#f59e0b" stroke="#09090b" stroke-width="1.5" />
        <text x="${cx.toFixed(1)}" y="${(cyGp - 9).toFixed(1)}" text-anchor="middle" fill="#fbbf24" font-size="10" font-weight="700" font-family="Consolas, monospace">${h.cutoff.toFixed(1)}</text>
        ${loHtml}
        <text x="${cx.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#93a4be" font-size="10.5">R${h.round_number}</text>`;
    })
    .join("");

  svg.innerHTML = `
    ${gridHtml}
    ${hist.length > 1 ? `<polyline fill="none" stroke="${tiered ? "#94a3b8" : accent}" stroke-width="${tiered ? "1.6" : "2.4"}" ${tiered ? 'stroke-dasharray="4 3"' : ""} points="${meanPts}" />` : ""}
    ${isThree && hist.length > 1 ? `<polyline fill="none" stroke="#38bdf8" stroke-width="2.2" points="${gpLoPts}" />` : ""}
    ${tiered && hist.length > 1 ? `<polyline fill="none" stroke="#f59e0b" stroke-width="2.4" points="${gpPts}" />` : ""}
    ${dotsHtml}
    <g font-size="10" fill="#93a4be">
      ${
        isThree
          ? `<line x1="${ml}" y1="10" x2="${ml + 12}" y2="10" stroke="#f59e0b" stroke-width="2.4" />
             <text x="${ml + 16}" y="13">${escapeHtml(tiers[0])}</text>
             <line x1="${ml + 48}" y1="10" x2="${ml + 60}" y2="10" stroke="#38bdf8" stroke-width="2.2" />
             <text x="${ml + 64}" y="13">${escapeHtml(tiers[1])}</text>
             <line x1="${ml + 114}" y1="10" x2="${ml + 126}" y2="10" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="4 3" />
             <text x="${ml + 130}" y="13">Mean</text>`
          : tiered
            ? `<line x1="${ml}" y1="10" x2="${ml + 14}" y2="10" stroke="#f59e0b" stroke-width="2.4" />
               <text x="${ml + 18}" y="13">Benchmark</text>
               <line x1="${ml + 78}" y1="10" x2="${ml + 92}" y2="10" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="4 3" />
               <text x="${ml + 96}" y="13">Mean</text>`
            : `<line x1="${ml}" y1="10" x2="${ml + 14}" y2="10" stroke="${accent}" stroke-width="2.4" />
               <text x="${ml + 18}" y="13">${escapeHtml(state.activeClass)} Field Mean</text>`
      }
    </g>
  `;
}

// ── Driver Placement Roster Table ────────────────────────────────────────────

function renderRosterTable(ev) {
  const drivers = ev.drivers || [];
  const hasDrivers = drivers.length > 0;
  $("emptyState").classList.toggle("hidden", hasDrivers);
  $("rosterTableWrap").classList.toggle("hidden", !hasDrivers);
  if (!hasDrivers) return;

  const tiers = activeTiers();
  const tiered = tiers.length >= 2;
  const q = state.rosterSearch.trim().toLowerCase();
  let filtered = drivers.filter((d) => {
    if (state.rosterFilter.startsWith("tier:")) {
      const targetTier = state.rosterFilter.slice(5);
      if (d.assigned_class !== targetTier) return false;
    }
    if (state.rosterFilter === "bubble" && !d.on_bubble) return false;
    if (state.rosterFilter === "moved" && d.movement !== "promoted" && d.movement !== "relegated") return false;
    if (state.rosterFilter === "locked" && !d.is_locked) return false;
    if (q) {
      const hay = `${d.driver_name} ${d.car_name} ${d.cust_id || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  // Sort
  const sf = state.sortField;
  const dir = state.sortAsc ? 1 : -1;
  filtered.sort((a, b) => {
    const va = a[sf];
    const vb = b[sf];
    if (typeof va === "string" || typeof vb === "string") {
      return String(va || "zzz").localeCompare(String(vb || "zzz")) * dir;
    }
    const na = va === null || va === undefined ? -9999 : Number(va);
    const nb = vb === null || vb === undefined ? -9999 : Number(vb);
    return (na - nb) * dir;
  });

  const accent = activeClassAccent();
  const topScore = drivers.length ? drivers[0].final_score : 50;

  const tbody = $("rosterTbody");
  tbody.innerHTML = filtered
    .map((d) => {
      const asgStyle = tierStyle(d.assigned_class, tiers);
      const curStyle = tierStyle(d.current_league_class, tiers);
      const badges = [];
      if (tiered && d.movement === "promoted") {
        badges.push(
          `<span class="badge badge-up" title="${escapeHtml(d.movement_reason || "Promoted vs prior season")}">▲ Promoted</span>`
        );
      }
      if (tiered && d.movement === "relegated") {
        badges.push(
          `<span class="badge badge-down" title="${escapeHtml(d.movement_reason || "Relegated vs prior season")}">▼ Relegated</span>`
        );
      }
      if (tiered && d.is_locked) badges.push(`<span class="badge badge-lock" title="Class manually locked by steward">🔒</span>`);
      if (tiered && d.provisional) badges.push(`<span class="badge badge-prov" title="Below minimum races for goalpost">PROV</span>`);

      const deltaCls = tiered
        ? d.on_bubble ? "delta-bubble" : d.delta_to_cutoff >= 0 ? "delta-pos" : "delta-neg"
        : d.rank === 1 ? "delta-bubble" : "";
      const qDef = d.avg_quali_deficit_pct !== null ? `+${d.avg_quali_deficit_pct.toFixed(2)}%` : "No Q";
      const rDef = d.avg_race_pace_deficit_pct !== null ? `+${d.avg_race_pace_deficit_pct.toFixed(2)}%` : "";
      const barColor = tiered ? asgStyle.color : accent;
      const adjTag = d.steward_adjustment ? ` (${d.steward_adjustment > 0 ? "+" : ""}${d.steward_adjustment})` : "";
      const gapToLead = d.final_score - topScore;

      return `
        <tr class="${tiered && d.on_bubble ? "row-bubble" : ""}" data-driver-key="${escapeHtml(d.driver_key)}">
          <td class="num" style="color:var(--text-muted);">${d.rank}</td>
          <td>
            <div class="driver-cell-name">
              <span>${escapeHtml(d.driver_name)}</span>
              ${badges.join("")}
            </div>
            <div class="driver-cell-sub">
              ${escapeHtml(d.car_name || state.activeClass)}${d.latest_irating ? ` · ${d.latest_irating} iR` : ""}${d.steward_notes ? ` · 📝 ${escapeHtml(d.steward_notes)}` : ""}
            </div>
          </td>
          <td class="gt3-only">
            ${
              d.current_league_class
                ? `<span class="class-badge ${curStyle.badgeCls}">${escapeHtml(d.current_league_class)}</span>${
                    d.placement_status === "promote"
                      ? `<div class="score-sub" style="color:#f87171;">▲ Suggested ${escapeHtml(d.assigned_class)}</div>`
                      : d.placement_status === "relegate"
                        ? `<div class="score-sub" style="color:#fbbf24;">▼ Suggested ${escapeHtml(d.assigned_class)}</div>`
                        : ""
                  }`
                : `<span class="class-badge class-unassigned">Unassigned</span>`
            }
          </td>
          <td class="gt3-only">
            <span class="class-badge ${asgStyle.badgeCls}">${escapeHtml(d.assigned_class)}</span>
          </td>
          <td class="num">
            <div class="score-cell">
              <span class="score-main">${d.final_score.toFixed(2)}${adjTag}</span>
              <div class="mini-bar"><span style="width:${Math.max(8, Math.min(100, ((d.final_score - 50) / 50) * 90 + 10)).toFixed(1)}%;background:${barColor};"></span></div>
            </div>
          </td>
          <td class="num ${deltaCls}">
            ${
              tiered
                ? `${d.delta_to_cutoff >= 0 ? "+" : ""}${d.delta_to_cutoff.toFixed(2)}${d.on_bubble ? `<div class="score-sub" style="color:#fbbf24;">BUBBLE</div>` : tiers.length === 3 && d.nearest_cutoff_label ? `<div class="score-sub">${escapeHtml(d.nearest_cutoff_label)}</div>` : ""}`
                : d.rank === 1
                  ? `<strong style="color:#fbbf24;">LEADER</strong>`
                  : `${gapToLead.toFixed(2)}`
            }
          </td>
          <td class="num">
            <div>${d.quali_score !== null ? d.quali_score.toFixed(1) : "--"}</div>
            <div class="score-sub">${qDef}</div>
          </td>
          <td class="num">
            <div>${d.finishing_score.toFixed(1)}</div>
            <div class="score-sub">P${d.avg_finish_pos.toFixed(1)} ${rDef}</div>
          </td>
          <td class="num">
            <div>${d.racecraft_score.toFixed(1)}</div>
            <div class="score-sub">${d.avg_inc_per_lap.toFixed(2)} inc/L · ${d.total_pos_delta >= 0 ? "+" : ""}${d.total_pos_delta} pos</div>
          </td>
          <td class="num">
            <div>${d.irating_score !== null && d.irating_score !== undefined ? d.irating_score.toFixed(1) : "--"}</div>
            <div class="score-sub">${d.latest_irating ? `${d.latest_irating} iR` : "No iR"}</div>
          </td>
          <td class="num">
            <div>${d.races_count}</div>
            ${d.dropped_races ? `<div class="score-sub">-${d.dropped_races} drop</div>` : ""}
          </td>
          <td>
            <button class="btn btn-ghost btn-xs btn-inspect" data-driver-key="${escapeHtml(d.driver_key)}">Inspect</button>
          </td>
        </tr>`;
    })
    .join("");

  tbody.querySelectorAll(".btn-inspect").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      openDriverInspector(btn.dataset.driverKey);
    });
  });

  tbody.querySelectorAll("tr").forEach((row) => {
    row.addEventListener("dblclick", () => openDriverInspector(row.dataset.driverKey));
  });
}

// ── League Roster Tab (Manual League Placements) ─────────────────────────────

function renderLeagueRosterTab() {
  const roster = state.roster || [];
  const tiers = activeTiers();
  const activeRoster = roster.filter((r) => r.active !== false);
  const inactiveRoster = roster.filter((r) => r.active === false);
  if ($("leagueRosterCountPill")) $("leagueRosterCountPill").textContent = String(roster.length);

  const unCnt = activeRoster.filter((r) => !r.current_league_class).length;
  const misCnt = activeRoster.filter(
    (r) => r.placement_status === "promote" || r.placement_status === "relegate"
  ).length;

  const statsEl = $("leagueRosterStats");
  if (statsEl) {
    const tierPills = tiers.map((t) => {
      const cnt = activeRoster.filter((r) => r.current_league_class === t).length;
      const st = tierStyle(t, tiers);
      return `<span class="stat-pill ${st.statCls} gt3-only">${escapeHtml(t)}: <strong>${cnt}</strong></span>`;
    });
    statsEl.innerHTML =
      tierPills.join("") +
      `<span class="stat-pill stat-unassigned gt3-only">Unassigned: <strong>${unCnt}</strong></span>` +
      `<span class="stat-pill stat-amber gt3-only">Mismatches: <strong>${misCnt}</strong></span>` +
      `<span class="stat-pill stat-muted">Inactive: <strong>${inactiveRoster.length}</strong></span>`;
  }

  const hasAny = roster.length > 0;
  $("leagueRosterEmpty").classList.toggle("hidden", hasAny);
  $("leagueRosterTableWrap").classList.toggle("hidden", !hasAny);
  if (!hasAny) return;

  const q = state.leagueRosterSearch.trim().toLowerCase();
  const filtered = roster.filter((r) => {
    const isActive = r.active !== false;
    if (state.leagueRosterFilter === "inactive") {
      if (isActive) return false;
    } else if (state.leagueRosterFilter !== "all") {
      if (!isActive) return false;
      if (state.leagueRosterFilter.startsWith("tier:")) {
        if (r.current_league_class !== state.leagueRosterFilter.slice(5)) return false;
      }
      if (state.leagueRosterFilter === "unassigned" && r.current_league_class) return false;
      if (
        state.leagueRosterFilter === "mismatch" &&
        r.placement_status !== "promote" &&
        r.placement_status !== "relegate"
      ) {
        return false;
      }
    }
    if (q) {
      const hay = `${r.driver_name} ${r.car_name} ${r.cust_id || ""} ${r.steward_notes || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  // Display tier buttons from lowest -> highest alongside Unassigned
  const orderedTierButtons = [...tiers].reverse();

  const tbody = $("leagueRosterTbody");
  tbody.innerHTML = filtered
    .map((r) => {
      const isActive = r.active !== false;
      const cur = r.current_league_class || "";
      const gpStyle = tierStyle(r.goalpost_class, tiers);
      const gpBadge = !isActive
        ? `<span class="class-badge class-unassigned">Excluded</span>`
        : r.goalpost_class
          ? `<span class="class-badge ${gpStyle.badgeCls}">${escapeHtml(r.goalpost_class)}</span>`
          : `<span class="class-badge class-unassigned">No Season Score</span>`;

      let statusHtml = `<span class="status-pill status-muted">• Unassigned</span>`;
      if (!isActive || r.placement_status === "inactive") {
        statusHtml = `<span class="status-pill status-muted">⏸ Inactive (Excluded)</span>`;
      } else if (r.placement_status === "match") {
        statusHtml = `<span class="status-pill status-match">✓ Matches Benchmark</span>`;
      } else if (r.placement_status === "promote") {
        statusHtml = `<span class="status-pill status-promote">▲ Suggested Promotion</span>`;
      } else if (r.placement_status === "relegate") {
        statusHtml = `<span class="status-pill status-relegate">▼ Suggested Relegation</span>`;
      } else if (r.placement_status === "no_races") {
        statusHtml = `<span class="status-pill status-muted">No Season Races</span>`;
      }

      const scoreText =
        isActive && r.final_score !== null
          ? `<div><strong>${r.final_score.toFixed(2)}</strong></div><div class="score-sub">${r.delta_to_cutoff >= 0 ? "+" : ""}${r.delta_to_cutoff.toFixed(2)} vs BM</div>`
          : `<span style="color:var(--text-dim);">--</span>`;

      const rowCls = !isActive
        ? "row-inactive"
        : r.placement_status === "promote" || r.placement_status === "relegate"
          ? "row-bubble"
          : "";

      const pickerButtons =
        `<button class="place-btn ${cur === "" ? "active-unassigned" : ""}" data-cls="">Unassigned</button>` +
        orderedTierButtons
          .map((t) => {
            const st = tierStyle(t, tiers);
            return `<button class="place-btn ${cur === t ? st.btnCls : ""}" data-cls="${escapeHtml(t)}">${escapeHtml(t)}</button>`;
          })
          .join("");

      return `
        <tr class="${rowCls}" data-driver-key="${escapeHtml(r.driver_key)}">
          <td>
            <div class="driver-cell-name">
              <span>${escapeHtml(r.driver_name)}</span>
              ${!isActive ? `<span class="badge badge-prov">INACTIVE</span>` : ""}
              ${r.locked_class ? `<span class="badge badge-lock" title="Projected class manually locked by steward">🔒</span>` : ""}
            </div>
            <div class="driver-cell-sub">
              ${r.cust_id ? `#${escapeHtml(r.cust_id)}` : "Manual"}${r.car_name ? ` · ${escapeHtml(r.car_name)}` : ""}${r.latest_irating ? ` · ${r.latest_irating} iR` : ""}${r.steward_notes ? ` · 📝 ${escapeHtml(r.steward_notes)}` : ""}
            </div>
          </td>
          <td>
            <div class="active-picker" data-driver-key="${escapeHtml(r.driver_key)}">
              <button class="active-btn ${isActive ? "is-active" : ""}" data-active="true" title="Include in scoring & goalpost distribution">Active</button>
              <button class="active-btn ${!isActive ? "is-inactive" : ""}" data-active="false" title="Exclude from scoring & goalpost distribution">Inactive</button>
            </div>
          </td>
          <td class="gt3-only">
            <div class="placement-picker" data-driver-key="${escapeHtml(r.driver_key)}">
              ${pickerButtons}
            </div>
          </td>
          <td class="gt3-only">${gpBadge}</td>
          <td class="gt3-only">${statusHtml}</td>
          <td class="num">${scoreText}</td>
          <td class="num">
            <div>${r.season_races}</div>
            ${r.total_races > r.season_races ? `<div class="score-sub">${r.total_races} total</div>` : ""}
          </td>
          <td style="white-space:nowrap;">
            ${
              isActive && r.final_score !== null
                ? `<button class="btn btn-ghost btn-xs btn-lr-inspect" data-driver-key="${escapeHtml(r.driver_key)}">Inspect</button>`
                : ""
            }
            ${
              r.total_races === 0
                ? `<button class="btn btn-danger btn-xs btn-lr-delete" data-driver-key="${escapeHtml(r.driver_key)}" title="Remove manually added driver">✕</button>`
                : ""
            }
          </td>
        </tr>`;
    })
    .join("");

  tbody.querySelectorAll(".active-picker .active-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const picker = btn.closest(".active-picker");
      const dkey = picker.dataset.driverKey;
      const nextActive = btn.dataset.active === "true";
      try {
        const data = await api().set_driver_active(
          state.activeSeason,
          dkey,
          nextActive,
          state.activeClass,
          state.activeSeries
        );
        applyFullState(data);
      } catch (err) {
        showToast(`Failed to update driver status: ${err}`, "error");
      }
    });
  });

  tbody.querySelectorAll(".placement-picker .place-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const picker = btn.closest(".placement-picker");
      const dkey = picker.dataset.driverKey;
      const newCls = btn.dataset.cls || null;
      try {
        const data = await api().set_driver_league_class(
          state.activeSeason,
          dkey,
          newCls,
          state.activeClass,
          state.activeSeries
        );
        applyFullState(data);
      } catch (err) {
        showToast(`Failed to update placement: ${err}`, "error");
      }
    });
  });

  tbody.querySelectorAll(".btn-lr-inspect").forEach((btn) => {
    btn.addEventListener("click", () => openDriverInspector(btn.dataset.driverKey));
  });

  tbody.querySelectorAll(".btn-lr-delete").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Remove this driver from the League Roster?")) return;
      const data = await api().delete_roster_driver(
        state.activeSeason,
        btn.dataset.driverKey,
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
      showToast("Driver removed from roster.");
    });
  });
}

// ── Sessions Tab ─────────────────────────────────────────────────────────────

function renderSessionsTab() {
  const list = $("sessionsList");
  if (!state.sessions.length) {
    list.innerHTML = `<div class="empty-state" style="padding:28px;"><p>No sessions imported in this season yet.</p></div>`;
    return;
  }

  const scoredMap = new Map(
    ((state.evaluation && state.evaluation.sessions_scored) || []).map((s) => [s.session_id, s])
  );

  list.innerHTML = state.sessions
    .map((s) => {
      const sc = scoredMap.get(s.id);
      return `
        <div class="session-card ${s.included ? "" : "excluded"}">
          <input type="checkbox" class="sess-toggle" data-id="${s.id}" ${s.included ? "checked" : ""} title="Include round in scoring" style="width:16px;height:16px;cursor:pointer;" />
          <div>
            <div class="session-title">
              <span class="badge badge-amber">R${s.round_number}</span>
              <span>${escapeHtml(s.event_name)}</span>
              <span class="badge badge-prov">${s.source_format.toUpperCase()}</span>
            </div>
            <div class="session-meta">
              <span>${escapeHtml(s.track_name || "Unknown Track")}</span>
              <span>${escapeHtml(s.event_date || "No date")}</span>
              <span><strong>${s.entry_count}</strong> drivers</span>
              ${sc && sc.quali_ref_time ? `<span>Pole Ref: <strong>${formatLapTime(sc.quali_ref_time)}</strong></span>` : ""}
              ${sc && sc.race_pace_ref_time ? `<span>Race Pace Ref: <strong>${formatLapTime(sc.race_pace_ref_time)}</strong></span>` : ""}
            </div>
          </div>
          <div class="session-actions">
            <button class="btn btn-secondary btn-xs btn-edit-sess" data-id="${s.id}">Edit Entries</button>
            <button class="btn btn-danger btn-xs btn-del-sess" data-id="${s.id}">Delete</button>
          </div>
        </div>`;
    })
    .join("");

  list.querySelectorAll(".sess-toggle").forEach((cb) => {
    cb.addEventListener("change", async () => {
      const data = await api().update_session(
        state.activeSeason,
        Number(cb.dataset.id),
        { included: cb.checked },
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
    });
  });

  list.querySelectorAll(".btn-edit-sess").forEach((btn) => {
    btn.addEventListener("click", () => openSessionEditor(Number(btn.dataset.id)));
  });

  list.querySelectorAll(".btn-del-sess").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Delete this race session and all its entries?")) return;
      const data = await api().delete_session(
        state.activeSeason,
        Number(btn.dataset.id),
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
      showToast("Session deleted.");
    });
  });
}

// ── Class & Workspace Switcher ───────────────────────────────────────────────

async function switchView(view) {
  if (view === "preseason") {
    state.workspace = "preseason";
    $("seasonWorkspace").classList.add("hidden");
    $("preseasonWorkspace").classList.remove("hidden");
    $("btnImportLabel").textContent = "+ Import Testing Session";
    $("btnLoadSample").textContent = "Load Sample Test";
    syncClassChrome();
    requestAnimationFrame(() => {
      if (state.preseasonEvaluation) {
        renderPreseasonDistributionChart(getActivePreseasonEval());
        renderPreseasonTrendChart(state.preseasonEvaluation);
      }
    });
    return;
  }

  const validClasses = (state.seriesMeta && state.seriesMeta.class_ids) || ["GT3"];
  const nextClass = validClasses.includes(view) ? view : validClasses[0];
  const classChanged = nextClass !== state.activeClass;
  state.workspace = "season";
  state.activeClass = nextClass;
  $("seasonWorkspace").classList.remove("hidden");
  $("preseasonWorkspace").classList.add("hidden");
  $("btnImportLabel").textContent = "+ Import iRacing CSV / JSON";
  $("btnLoadSample").textContent = "Load Demo Season";

  if (classChanged) {
    try {
      const data = await api().get_state(state.activeSeason, nextClass, state.activeSeries);
      applyFullState(data);
    } catch (err) {
      showToast(`Failed to switch class: ${err}`, "error");
      return;
    }
  } else {
    syncClassChrome();
  }

  requestAnimationFrame(() => {
    if (state.evaluation) {
      renderDistributionChart(getActiveSeasonEval());
      renderTrendChart(state.evaluation);
    }
  });
}

function syncPreseasonControls(cfg) {
  const wp = Number(cfg.weight_pace ?? 70);
  const wi = Number(cfg.weight_irating ?? 30);
  const tot = Math.max(wp + wi, 0.0001);
  const pp = (wp / tot) * 100;
  const pi = (wi / tot) * 100;

  $("ps_weight_pace").value = wp;
  $("ps_weight_irating").value = wi;
  $("psValWPace").textContent = wp.toFixed(0);
  $("psPctWPace").textContent = `(${pp.toFixed(0)}%)`;
  $("psValWIrating").textContent = wi.toFixed(0);
  $("psPctWIrating").textContent = `(${pi.toFixed(0)}%)`;
  $("psWbPace").style.width = `${pp}%`;
  $("psWbIrating").style.width = `${pi}%`;

  $("ps_pace_metric").value = cfg.pace_metric || "best_lap";
  $("ps_pace_ceiling_pct").value = cfg.pace_ceiling_pct ?? 4.0;
  $("ps_pace_reference_mode").value = cfg.pace_reference_mode || "pole";

  const irMode = cfg.irating_mode || "fixed_range";
  $("ps_irating_mode").value = irMode;
  $("ps_irating_floor").value = cfg.irating_floor ?? 1000;
  $("ps_irating_ceiling").value = cfg.irating_ceiling ?? 4500;
  $("psCtrlIratingRange").classList.toggle("hidden", irMode !== "fixed_range");

  const psTiers = preseasonTiers();
  const isThree = psTiers.length === 3;

  document.querySelectorAll("#psGoalpostModeButtons .seg-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === cfg.goalpost_mode);
  });
  $("psGpCtrlPercentile").classList.toggle("hidden", cfg.goalpost_mode !== "percentile");
  $("psGpCtrlPercentileLower").classList.toggle("hidden", !(isThree && cfg.goalpost_mode === "percentile"));
  $("psGpCtrlStddev").classList.toggle("hidden", cfg.goalpost_mode !== "stddev");
  $("psGpCtrlStddevLower").classList.toggle("hidden", !(isThree && cfg.goalpost_mode === "stddev"));
  $("psGpCtrlManual").classList.toggle("hidden", cfg.goalpost_mode !== "manual");
  $("psGpCtrlManualLower").classList.toggle("hidden", !(isThree && cfg.goalpost_mode === "manual"));
  $("psGpCtrlGap").classList.toggle("hidden", cfg.goalpost_mode !== "natural_gap");

  const psProPct = Number(cfg.pro_percentile_pct ?? 40);
  const psMidPct = Number(cfg.pro_am_percentile_pct ?? 35);
  $("ps_pro_percentile_pct").value = psProPct;
  $("psValProPct").textContent = `${psProPct.toFixed(0)}%`;
  $("ps_pro_am_percentile_pct").value = psMidPct;
  $("psValProAmPct").textContent = `${psMidPct.toFixed(0)}%`;
  if (isThree) {
    const rem = Math.max(5, Math.round(100 - psProPct - psMidPct));
    $("psLblRemainingPct").textContent = `(${psTiers[2]}: ${rem}%)`;
  }

  $("ps_stddev_offset").value = cfg.stddev_offset ?? 0.15;
  const sd = Number(cfg.stddev_offset ?? 0.15);
  $("psValStdOffset").textContent = `${sd >= 0 ? "+" : ""}${sd.toFixed(2)}σ`;

  const sdLo = Number(cfg.stddev_offset_lower ?? -0.5);
  $("ps_stddev_offset_lower").value = sdLo;
  $("psValStdOffsetLower").textContent = `${sdLo >= 0 ? "+" : ""}${sdLo.toFixed(2)}σ`;

  $("ps_manual_cutoff").value = cfg.manual_cutoff ?? 80;
  $("psValManualCutoff").textContent = Number(cfg.manual_cutoff ?? 80).toFixed(1);

  const mcLo = Number(cfg.manual_cutoff_lower ?? 70);
  $("ps_manual_cutoff_lower").value = mcLo;
  $("psValManualCutoffLower").textContent = mcLo.toFixed(1);

  $("ps_bubble_margin").value = cfg.bubble_margin ?? 2.5;
  $("psValBubbleMargin").textContent = `±${Number(cfg.bubble_margin ?? 2.5).toFixed(1)}`;

  $("ps_history_mode").value = cfg.history_mode || "all";
  $("psCtrlRollingWindow").classList.toggle("hidden", cfg.history_mode !== "rolling");
  $("ps_rolling_window").value = cfg.rolling_window ?? 5;
  $("psValRolling").textContent = cfg.rolling_window ?? 5;
  $("ps_drop_worst_sessions").value = String(cfg.drop_worst_sessions ?? 0);
  $("ps_min_sessions_for_goalpost").value = cfg.min_sessions_for_goalpost ?? 1;
}

function readPreseasonConfigFromControls() {
  return {
    ...state.preseasonConfig,
    weight_pace: Number($("ps_weight_pace").value),
    weight_irating: Number($("ps_weight_irating").value),
    pace_metric: $("ps_pace_metric").value,
    pace_ceiling_pct: Number($("ps_pace_ceiling_pct").value) || 4.0,
    pace_reference_mode: $("ps_pace_reference_mode").value,
    irating_mode: $("ps_irating_mode").value,
    irating_floor: Number($("ps_irating_floor").value) || 0,
    irating_ceiling: Number($("ps_irating_ceiling").value) || 4500,
    pro_percentile_pct: Number($("ps_pro_percentile_pct").value),
    pro_am_percentile_pct: Number($("ps_pro_am_percentile_pct").value),
    stddev_offset: Number($("ps_stddev_offset").value),
    stddev_offset_lower: Number($("ps_stddev_offset_lower").value),
    manual_cutoff: Number($("ps_manual_cutoff").value),
    manual_cutoff_lower: Number($("ps_manual_cutoff_lower").value),
    bubble_margin: Number($("ps_bubble_margin").value),
    history_mode: $("ps_history_mode").value,
    rolling_window: Number($("ps_rolling_window").value),
    drop_worst_sessions: Number($("ps_drop_worst_sessions").value),
    min_sessions_for_goalpost: Math.max(1, Number($("ps_min_sessions_for_goalpost").value) || 1),
  };
}

function schedulePreseasonPreview() {
  state.preseasonConfig = readPreseasonConfigFromControls();
  syncPreseasonControls(state.preseasonConfig);
  clearTimeout(psPreviewTimer);
  psPreviewTimer = setTimeout(async () => {
    try {
      const res = await api().preview_preseason_config(
        state.activeSeason,
        state.preseasonConfig,
        state.activeSeries
      );
      state.preseasonEvaluation = res.preseason_evaluation;
      if (res.preseason_session_evaluations) {
        state.preseasonSessionEvaluations = res.preseason_session_evaluations;
      }
      renderPreseasonEvaluation(getActivePreseasonEval());
    } catch (err) {
      console.error(err);
    }
  }, 35);
}

async function commitPreseasonSave() {
  clearTimeout(psPreviewTimer);
  state.preseasonConfig = readPreseasonConfigFromControls();
  syncPreseasonControls(state.preseasonConfig);
  try {
    const res = await api().save_preseason_config(
      state.activeSeason,
      state.preseasonConfig,
      state.activeSeries
    );
    state.preseasonEvaluation = res.preseason_evaluation;
    if (res.preseason_session_evaluations) {
      state.preseasonSessionEvaluations = res.preseason_session_evaluations;
    }
    renderPreseasonEvaluation(getActivePreseasonEval());
  } catch (err) {
    showToast(`Error saving pre-season settings: ${err}`, "error");
  }
}

function renderPreseasonEvaluation(ev) {
  if (!ev) return;
  const gp = ev.goalpost;
  const sum = ev.summary;
  const psTiers = preseasonTiers();
  const isThree = psTiers.length === 3 && gp.cutoff_lower !== null && gp.cutoff_lower !== undefined;
  const tCounts = sum.tier_counts || {};
  const tTop = psTiers[0];
  const tBot = psTiers[psTiers.length - 1];
  const topCnt = tCounts[tTop] ?? sum.pro_count ?? 0;
  const botCnt = tCounts[tBot] ?? sum.gtd_count ?? 0;

  if ($("preseasonTabPill")) $("preseasonTabPill").textContent = String(state.preseasonSessions.length);
  $("psSessionCountPill").textContent = String(state.preseasonSessions.length);
  $("psBadgeCutoffLive").textContent = isThree
    ? `${tTop}: ${gp.cutoff.toFixed(1)}`
    : `${gp.cutoff.toFixed(1)} pts`;
  $("psBadgeCutoffLowerLive").classList.toggle("hidden", !isThree);
  if (isThree) {
    $("psBadgeCutoffLowerLive").textContent = `${psTiers[1]}: ${Number(gp.cutoff_lower).toFixed(1)}`;
  }
  $("psGoalpostExplanation").textContent = gp.explanation;

  $("psKpiLabel1").textContent = isThree ? "Benchmarks" : "Benchmark Score";
  $("psKpiCutoff").textContent = sum.total_drivers
    ? isThree
      ? `${gp.cutoff.toFixed(1)} / ${Number(gp.cutoff_lower).toFixed(1)}`
      : `${gp.cutoff.toFixed(2)}`
    : "--";
  $("psKpiCutoffSub").textContent = sum.total_drivers
    ? `Mean ${gp.mean.toFixed(1)} · Med ${gp.median.toFixed(1)} · σ ${gp.stdev.toFixed(1)}`
    : "No test sessions scored";

  $("psKpiLabelPro").textContent = `Projected ${tTop}`;
  $("psKpiProCount").textContent = String(topCnt);
  const proPct = sum.total_drivers ? ((topCnt / sum.total_drivers) * 100).toFixed(0) : 0;
  $("psKpiProPct").textContent = `${proPct}% of ${sum.total_drivers} drivers`;

  if (isThree) {
    const tMid = psTiers[1];
    const midCnt = tCounts[tMid] ?? sum.mid_count ?? 0;
    const midPct = sum.total_drivers ? ((midCnt / sum.total_drivers) * 100).toFixed(0) : 0;
    $("psKpiLabelMid").textContent = `Projected ${tMid}`;
    $("psKpiMidCount").textContent = String(midCnt);
    $("psKpiMidPct").textContent = `${midPct}% of ${sum.total_drivers} drivers`;
  }

  $("psKpiLabelGtd").textContent = `Projected ${tBot}`;
  $("psKpiGtdCount").textContent = String(botCnt);
  const gtdPct = sum.total_drivers ? ((botCnt / sum.total_drivers) * 100).toFixed(0) : 0;
  $("psKpiGtdPct").textContent = `${gtdPct}% of ${sum.total_drivers} drivers`;

  $("psKpiBubbleCount").textContent = String(sum.bubble_count);
  $("psKpiBubbleSub").textContent = `Within ±${Number(ev.config.bubble_margin).toFixed(1)} pts`;

  $("psKpiSessionsCount").textContent = String(sum.sessions_included);
  $("psKpiSessionsSub").textContent = `${ev.effective_weights.pace_pct.toFixed(0)}% Pace / ${ev.effective_weights.irating_pct.toFixed(0)}% iR`;

  renderPreseasonDistributionChart(ev);
  renderPreseasonTrendChart(state.preseasonEvaluation || ev);
  renderPreseasonTable(ev);
}

function renderPreseasonDistributionChart(ev) {
  const svg = $("psDistChartSvg");
  const wrap = $("psDistChartWrap");
  const width = Math.max(wrap.clientWidth || 640, 320);
  const height = Math.max(wrap.clientHeight || 225, 180);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

  const drivers = ev.drivers || [];
  if (!drivers.length) {
    svg.innerHTML = `
      <text x="${width / 2}" y="${height / 2}" text-anchor="middle" fill="#71717a" font-size="13">
        Import a Pre-Season Testing CSV/JSON or click "Load Sample Test" to see Pace + iRating ballpark splits
      </text>`;
    return;
  }

  const gp = ev.goalpost;
  const psTiers = preseasonTiers();
  const isThree = psTiers.length === 3 && gp.cutoff_lower !== null && gp.cutoff_lower !== undefined;
  const cutoff = gp.cutoff;
  const cutoffLo = isThree ? Number(gp.cutoff_lower) : null;
  const bubble = Number(ev.config.bubble_margin) || 0;

  const scores = drivers.map((d) => d.final_score);
  const rawMin = Math.min(...scores, (isThree ? cutoffLo : cutoff) - bubble);
  const rawMax = Math.max(...scores, cutoff + bubble);
  const pad = Math.max((rawMax - rawMin) * 0.12, 4);
  const xMin = Math.max(50, Math.floor(rawMin - pad));
  const xMax = Math.min(100, Math.ceil(rawMax + pad));
  const xSpan = Math.max(xMax - xMin, 5);

  const ml = 38;
  const mr = 24;
  const mt = 32;
  const mb = 30;
  const plotW = width - ml - mr;
  const plotH = height - mt - mb;

  const xOf = (score) => ml + ((score - xMin) / xSpan) * plotW;
  const scoreOfX = (px) => Math.max(50, Math.min(100, xMin + ((px - ml) / plotW) * xSpan));

  const cutX = xOf(cutoff);
  const cutLoX = isThree ? xOf(cutoffLo) : null;
  const bLeftX = xOf(Math.max(xMin, cutoff - bubble));
  const bRightX = xOf(Math.min(xMax, cutoff + bubble));
  const bLoLeftX = isThree ? xOf(Math.max(xMin, cutoffLo - bubble)) : null;
  const bLoRightX = isThree ? xOf(Math.min(xMax, cutoffLo + bubble)) : null;
  const meanX = xOf(gp.mean);

  const sortedByScore = [...drivers].sort((a, b) => a.final_score - b.final_score);
  const placed = [];
  const radius = drivers.length > 35 ? 6 : 7.5;
  const minDist = radius * 2.35;
  const centerY = mt + plotH * 0.54;

  for (const d of sortedByScore) {
    const cx = xOf(d.final_score);
    let bestY = centerY;
    for (let step = 0; step < 18; step++) {
      const sign = step % 2 === 0 ? 1 : -1;
      const tier = Math.ceil(step / 2);
      const candY = centerY + sign * tier * (radius * 2.15);
      if (candY < mt + radius + 4 || candY > mt + plotH - radius - 4) continue;
      if (!placed.some((p) => Math.hypot(p.x - cx, p.y - candY) < minDist)) {
        bestY = candY;
        break;
      }
    }
    placed.push({ d, x: cx, y: bestY });
  }

  let gridHtml = "";
  for (let i = 0; i <= 6; i++) {
    const val = xMin + (xSpan * i) / 6;
    const gx = xOf(val);
    gridHtml += `
      <line x1="${gx.toFixed(1)}" y1="${mt}" x2="${gx.toFixed(1)}" y2="${mt + plotH}" stroke="#27272a" stroke-dasharray="3 3" />
      <text x="${gx.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#71717a" font-size="11" font-family="Consolas, monospace">${val.toFixed(0)}</text>`;
  }

  const nodesHtml = placed
    .map(({ d, x, y }) => {
      const st = tierStyle(d.assigned_class, psTiers);
      const fill = st.color;
      const stroke = d.on_bubble ? "#fbbf24" : d.is_locked ? "#a5b4fc" : "#09090b";
      const strokeW = d.on_bubble || d.is_locked ? 2.4 : 1.5;
      const initials = d.driver_name
        .split(/\s+/)
        .map((w) => w[0] || "")
        .join("")
        .slice(0, 2)
        .toUpperCase();
      return `
        <g class="ps-drv-node" data-driver-key="${escapeHtml(d.driver_key)}" style="cursor: pointer;">
          <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${radius}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeW}" />
          ${
            radius >= 7
              ? `<text x="${x.toFixed(1)}" y="${(y + 3).toFixed(1)}" text-anchor="middle" fill="${st.nodeFg}" font-size="7.5" font-weight="800" pointer-events="none">${escapeHtml(initials)}</text>`
              : ""
          }
        </g>`;
    })
    .join("");

  const stPsTop = tierStyle(psTiers[0], psTiers);
  const stPsMid = isThree ? tierStyle(psTiers[1], psTiers) : null;
  const stPsBot = tierStyle(psTiers[psTiers.length - 1], psTiers);

  const zoneHtml = isThree
    ? `
      <rect x="${ml}" y="${mt}" width="${Math.max(0, cutLoX - ml).toFixed(1)}" height="${plotH}" fill="${stPsBot.zoneBg}" />
      <rect x="${cutLoX.toFixed(1)}" y="${mt}" width="${Math.max(0, cutX - cutLoX).toFixed(1)}" height="${plotH}" fill="${stPsMid.zoneBg}" />
      <rect x="${cutX.toFixed(1)}" y="${mt}" width="${Math.max(0, ml + plotW - cutX).toFixed(1)}" height="${plotH}" fill="${stPsTop.zoneBg}" />
      ${bubble > 0 ? `<rect x="${bLoLeftX.toFixed(1)}" y="${mt}" width="${Math.max(0, bLoRightX - bLoLeftX).toFixed(1)}" height="${plotH}" fill="rgba(245, 158, 11, 0.12)" />` : ""}
      ${bubble > 0 ? `<rect x="${bLeftX.toFixed(1)}" y="${mt}" width="${Math.max(0, bRightX - bLeftX).toFixed(1)}" height="${plotH}" fill="rgba(245, 158, 11, 0.12)" />` : ""}
      <text x="${ml + 8}" y="${mt + 15}" fill="${stPsBot.text}" font-size="10.5" font-weight="700" opacity="0.9">◀ ${escapeHtml(psTiers[2].toUpperCase())}</text>
      <text x="${((cutLoX + cutX) / 2).toFixed(1)}" y="${mt + 15}" text-anchor="middle" fill="${stPsMid.text}" font-size="10.5" font-weight="700" opacity="0.95">${escapeHtml(psTiers[1].toUpperCase())}</text>
      <text x="${ml + plotW - 8}" y="${mt + 15}" text-anchor="end" fill="${stPsTop.text}" font-size="10.5" font-weight="700" opacity="0.9">${escapeHtml(psTiers[0].toUpperCase())} ▶</text>`
    : `
      <rect x="${ml}" y="${mt}" width="${Math.max(0, cutX - ml).toFixed(1)}" height="${plotH}" fill="${stPsBot.zoneBg}" />
      <rect x="${cutX.toFixed(1)}" y="${mt}" width="${Math.max(0, ml + plotW - cutX).toFixed(1)}" height="${plotH}" fill="${stPsTop.zoneBg}" />
      ${bubble > 0 ? `<rect x="${bLeftX.toFixed(1)}" y="${mt}" width="${Math.max(0, bRightX - bLeftX).toFixed(1)}" height="${plotH}" fill="rgba(245, 158, 11, 0.13)" />` : ""}
      <text x="${ml + 8}" y="${mt + 15}" fill="${stPsBot.text}" font-size="10.5" font-weight="700" opacity="0.9">◀ PROJECTED ${escapeHtml(psTiers[1].toUpperCase())}</text>
      <text x="${ml + plotW - 8}" y="${mt + 15}" text-anchor="end" fill="${stPsTop.text}" font-size="10.5" font-weight="700" opacity="0.9">PROJECTED ${escapeHtml(psTiers[0].toUpperCase())} ▶</text>`;

  svg.innerHTML = `
    ${zoneHtml}
    ${gridHtml}
    <line x1="${ml}" y1="${mt + plotH}" x2="${ml + plotW}" y2="${mt + plotH}" stroke="#3f3f46" />
    <line x1="${meanX.toFixed(1)}" y1="${mt}" x2="${meanX.toFixed(1)}" y2="${mt + plotH}" stroke="#a1a1aa" stroke-width="1.2" stroke-dasharray="4 4" opacity="0.65" />
    <text x="${meanX.toFixed(1)}" y="${mt - 14}" text-anchor="middle" fill="#a1a1aa" font-size="9.5">Mean ${gp.mean.toFixed(1)}</text>
    ${nodesHtml}
    <g id="psGoalpostHandle" style="cursor: ew-resize;">
      <line x1="${cutX.toFixed(1)}" y1="${mt - 4}" x2="${cutX.toFixed(1)}" y2="${mt + plotH}" stroke="#f59e0b" stroke-width="2.5" />
      <rect x="${(cutX - 34).toFixed(1)}" y="4" width="68" height="20" rx="5" fill="#f59e0b" />
      <text x="${cutX.toFixed(1)}" y="17.5" text-anchor="middle" fill="#09090b" font-size="11" font-weight="800" font-family="Consolas, monospace">⇄ ${cutoff.toFixed(1)}</text>
    </g>
    ${
      isThree
        ? `<g id="psGoalpostHandleLower" style="cursor: ew-resize;">
            <line x1="${cutLoX.toFixed(1)}" y1="${mt - 4}" x2="${cutLoX.toFixed(1)}" y2="${mt + plotH}" stroke="#e2e8f0" stroke-width="2.5" />
            <rect x="${(cutLoX - 34).toFixed(1)}" y="4" width="68" height="20" rx="5" fill="#e2e8f0" />
            <text x="${cutLoX.toFixed(1)}" y="17.5" text-anchor="middle" fill="#09090b" font-size="11" font-weight="800" font-family="Consolas, monospace">⇄ ${cutoffLo.toFixed(1)}</text>
          </g>`
        : ""
    }
  `;

  svg._scoreOfX = scoreOfX;

  const tooltip = $("psChartTooltip");
  const drvMap = new Map(drivers.map((d) => [d.driver_key, d]));
  svg.querySelectorAll(".ps-drv-node").forEach((node) => {
    const d = drvMap.get(node.dataset.driverKey);
    if (!d) return;
    node.addEventListener("mouseenter", (e) => {
      const st = tierStyle(d.assigned_class, psTiers);
      tooltip.innerHTML = `
        <div style="display:flex;justify-content:space-between;gap:12px;margin-bottom:4px;">
          <strong>#${d.rank} ${escapeHtml(d.driver_name)}</strong>
          <span style="color:${st.text};font-weight:700;">${escapeHtml(d.assigned_class)}</span>
        </div>
        <div style="font-family:Consolas,monospace;font-size:12px;margin-bottom:4px;">
          Ballpark: <strong>${d.final_score.toFixed(2)}</strong> (${d.delta_to_cutoff >= 0 ? "+" : ""}${d.delta_to_cutoff.toFixed(2)} vs Benchmark)
        </div>
        <div style="color:#93a4be;font-size:11px;">
          Pace: ${d.pace_score !== null ? d.pace_score.toFixed(1) : "--"} (${formatLapTime(d.best_lap_time)}) · iR: ${d.irating_score !== null ? d.irating_score.toFixed(1) : "--"} (${d.latest_irating ?? "--"})
        </div>
      `;
      tooltip.classList.remove("hidden");
      positionTooltip(e, wrap, tooltip);
    });
    node.addEventListener("mousemove", (e) => positionTooltip(e, wrap, tooltip));
    node.addEventListener("mouseleave", () => tooltip.classList.add("hidden"));
  });

  const handle = $("psGoalpostHandle");
  if (handle) {
    handle.addEventListener("mousedown", (e) => {
      e.preventDefault();
      state.draggingPsGoalpost = "upper";
      state.preseasonConfig.goalpost_mode = "manual";
      state.preseasonConfig.manual_cutoff = cutoff;
      if (isThree) state.preseasonConfig.manual_cutoff_lower = cutoffLo;
      syncPreseasonControls(state.preseasonConfig);
    });
  }
  const handleLo = $("psGoalpostHandleLower");
  if (handleLo) {
    handleLo.addEventListener("mousedown", (e) => {
      e.preventDefault();
      state.draggingPsGoalpost = "lower";
      state.preseasonConfig.goalpost_mode = "manual";
      state.preseasonConfig.manual_cutoff = cutoff;
      state.preseasonConfig.manual_cutoff_lower = cutoffLo;
      syncPreseasonControls(state.preseasonConfig);
    });
  }
}

function renderPreseasonTrendChart(ev) {
  const svg = $("psTrendChartSvg");
  const wrap = $("psTrendChartWrap");
  const width = Math.max(wrap.clientWidth || 280, 220);
  const height = Math.max(wrap.clientHeight || 225, 180);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

  const hist = ev.goalpost_history || [];
  if (!hist.length) {
    svg.innerHTML = `<text x="${width / 2}" y="${height / 2}" text-anchor="middle" fill="#71717a" font-size="12">No test sessions yet</text>`;
    return;
  }

  const ml = 34;
  const mr = 18;
  const mt = 24;
  const mb = 30;
  const plotW = width - ml - mr;
  const plotH = height - mt - mb;

  const psTiers = preseasonTiers();
  const isThree = psTiers.length === 3 && hist.some((h) => h.cutoff_lower !== null && h.cutoff_lower !== undefined);
  const vals = hist.flatMap((h) => (isThree && h.cutoff_lower != null ? [h.cutoff, h.cutoff_lower, h.mean] : [h.cutoff, h.mean]));
  const yMin = Math.max(50, Math.floor(Math.min(...vals) - 4));
  const yMax = Math.min(100, Math.ceil(Math.max(...vals) + 4));
  const ySpan = Math.max(yMax - yMin, 8);

  const xOf = (idx) =>
    hist.length === 1 ? ml + plotW / 2 : ml + (idx / (hist.length - 1)) * plotW;
  const yOf = (v) => mt + plotH - ((v - yMin) / ySpan) * plotH;

  let gridHtml = "";
  for (let i = 0; i <= 4; i++) {
    const v = yMin + (ySpan * i) / 4;
    const gy = yOf(v);
    gridHtml += `
      <line x1="${ml}" y1="${gy.toFixed(1)}" x2="${ml + plotW}" y2="${gy.toFixed(1)}" stroke="#27272a" stroke-dasharray="3 3" />
      <text x="${ml - 6}" y="${(gy + 3.5).toFixed(1)}" text-anchor="end" fill="#71717a" font-size="10" font-family="Consolas, monospace">${v.toFixed(0)}</text>`;
  }

  const gpPts = hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.cutoff).toFixed(1)}`).join(" ");
  const gpLoPts = isThree
    ? hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.cutoff_lower ?? h.cutoff).toFixed(1)}`).join(" ")
    : "";
  const meanPts = hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.mean).toFixed(1)}`).join(" ");

  const dotsHtml = hist
    .map((h, i) => {
      const cx = xOf(i);
      const cyGp = yOf(h.cutoff);
      const cyMean = yOf(h.mean);
      let loHtml = "";
      if (isThree && h.cutoff_lower != null) {
        const cyLo = yOf(h.cutoff_lower);
        loHtml = `
          <circle cx="${cx.toFixed(1)}" cy="${cyLo.toFixed(1)}" r="4" fill="#38bdf8" stroke="#09090b" stroke-width="1.5" />
          <text x="${cx.toFixed(1)}" y="${(cyLo + 13).toFixed(1)}" text-anchor="middle" fill="#7dd3fc" font-size="9.5" font-weight="700" font-family="Consolas, monospace">${Number(h.cutoff_lower).toFixed(1)}</text>`;
      }
      return `
        <circle cx="${cx.toFixed(1)}" cy="${cyMean.toFixed(1)}" r="3" fill="#94a3b8" />
        <circle cx="${cx.toFixed(1)}" cy="${cyGp.toFixed(1)}" r="4.5" fill="#f59e0b" stroke="#09090b" stroke-width="1.5" />
        <text x="${cx.toFixed(1)}" y="${(cyGp - 9).toFixed(1)}" text-anchor="middle" fill="#fbbf24" font-size="10" font-weight="700" font-family="Consolas, monospace">${h.cutoff.toFixed(1)}</text>
        ${loHtml}
        <text x="${cx.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="#93a4be" font-size="10.5">T${h.round_number}</text>`;
    })
    .join("");

  svg.innerHTML = `
    ${gridHtml}
    ${hist.length > 1 ? `<polyline fill="none" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="4 3" points="${meanPts}" />` : ""}
    ${isThree && hist.length > 1 ? `<polyline fill="none" stroke="#38bdf8" stroke-width="2.2" points="${gpLoPts}" />` : ""}
    ${hist.length > 1 ? `<polyline fill="none" stroke="#f59e0b" stroke-width="2.4" points="${gpPts}" />` : ""}
    ${dotsHtml}
    <g font-size="10" fill="#93a4be">
      ${
        isThree
          ? `<line x1="${ml}" y1="10" x2="${ml + 12}" y2="10" stroke="#f59e0b" stroke-width="2.4" />
             <text x="${ml + 16}" y="13">${escapeHtml(psTiers[0])}</text>
             <line x1="${ml + 48}" y1="10" x2="${ml + 60}" y2="10" stroke="#38bdf8" stroke-width="2.2" />
             <text x="${ml + 64}" y="13">${escapeHtml(psTiers[1])}</text>
             <line x1="${ml + 114}" y1="10" x2="${ml + 126}" y2="10" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="4 3" />
             <text x="${ml + 130}" y="13">Mean</text>`
          : `<line x1="${ml}" y1="10" x2="${ml + 14}" y2="10" stroke="#f59e0b" stroke-width="2.4" />
             <text x="${ml + 18}" y="13">Benchmark</text>
             <line x1="${ml + 78}" y1="10" x2="${ml + 92}" y2="10" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="4 3" />
             <text x="${ml + 96}" y="13">Mean</text>`
      }
    </g>
  `;
}

function renderPreseasonTable(ev) {
  const drivers = ev.drivers || [];
  const hasDrivers = drivers.length > 0;
  $("psEmptyState").classList.toggle("hidden", hasDrivers);
  $("psTableWrap").classList.toggle("hidden", !hasDrivers);
  if (!hasDrivers) return;

  const psTiers = preseasonTiers();
  const q = state.psSearch.trim().toLowerCase();
  const filtered = drivers.filter((d) => {
    if (state.psFilter.startsWith("tier:")) {
      if (d.assigned_class !== state.psFilter.slice(5)) return false;
    }
    if (state.psFilter === "bubble" && !d.on_bubble) return false;
    if (q) {
      const hay = `${d.driver_name} ${d.car_name} ${d.cust_id || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const sf = state.psSortField;
  const dir = state.psSortAsc ? 1 : -1;
  filtered.sort((a, b) => {
    const va = a[sf];
    const vb = b[sf];
    if (typeof va === "string" || typeof vb === "string") {
      return String(va || "zzz").localeCompare(String(vb || "zzz")) * dir;
    }
    const na = va === null || va === undefined ? -9999 : Number(va);
    const nb = vb === null || vb === undefined ? -9999 : Number(vb);
    return (na - nb) * dir;
  });

  const tbody = $("psTbody");
  tbody.innerHTML = filtered
    .map((d) => {
      const asgStyle = tierStyle(d.assigned_class, psTiers);
      const curStyle = tierStyle(d.current_league_class, psTiers);
      const barColor = asgStyle.color;
      const deltaCls = d.on_bubble ? "delta-bubble" : d.delta_to_cutoff >= 0 ? "delta-pos" : "delta-neg";
      const pDef = d.avg_pace_deficit_pct !== null ? `+${d.avg_pace_deficit_pct.toFixed(2)}%` : "No Lap";
      return `
        <tr class="${d.on_bubble ? "row-bubble" : ""}">
          <td class="num" style="color:var(--text-muted);">${d.rank}</td>
          <td>
            <div class="driver-cell-name">
              <span>${escapeHtml(d.driver_name)}</span>
              ${d.is_locked ? `<span class="badge badge-lock" title="Class manually locked by steward">🔒</span>` : ""}
              ${d.provisional ? `<span class="badge badge-prov">PROV</span>` : ""}
            </div>
            <div class="driver-cell-sub">
              ${escapeHtml(d.car_name || "GT3")}${d.latest_irating ? ` · ${d.latest_irating} iR` : ""}${d.best_lap_time ? ` · Best ${formatLapTime(d.best_lap_time)}` : ""}
            </div>
          </td>
          <td>
            ${
              d.current_league_class
                ? `<span class="class-badge ${curStyle.badgeCls}">${escapeHtml(d.current_league_class)}</span>`
                : `<span class="class-badge class-unassigned">Unassigned</span>`
            }
          </td>
          <td><span class="class-badge ${asgStyle.badgeCls}">${escapeHtml(d.assigned_class)}</span></td>
          <td class="num">
            <div class="score-cell">
              <span class="score-main">${d.final_score.toFixed(2)}</span>
              <div class="mini-bar"><span style="width:${Math.max(8, Math.min(100, ((d.final_score - 50) / 50) * 90 + 10)).toFixed(1)}%;background:${barColor};"></span></div>
            </div>
          </td>
          <td class="num ${deltaCls}">
            ${d.delta_to_cutoff >= 0 ? "+" : ""}${d.delta_to_cutoff.toFixed(2)}
            ${d.on_bubble ? `<div class="score-sub" style="color:#fbbf24;">BUBBLE</div>` : psTiers.length === 3 && d.nearest_cutoff_label ? `<div class="score-sub">${escapeHtml(d.nearest_cutoff_label)}</div>` : ""}
          </td>
          <td class="num">
            <div>${d.pace_score !== null ? d.pace_score.toFixed(1) : "--"}</div>
            <div class="score-sub">${pDef} · ${formatLapTime(d.best_lap_time)}</div>
          </td>
          <td class="num">
            <div>${d.irating_score !== null ? d.irating_score.toFixed(1) : "--"}</div>
            <div class="score-sub">${d.latest_irating ? `${d.latest_irating} iR` : "No iR"}</div>
          </td>
          <td class="num">
            <div>${d.sessions_count}</div>
            <div class="score-sub">${d.total_laps} laps</div>
          </td>
          <td>
            <button class="btn btn-ghost btn-xs btn-ps-inactive" data-driver-key="${escapeHtml(d.driver_key)}" title="Mark driver inactive and exclude from distribution">Set Inactive</button>
          </td>
        </tr>`;
    })
    .join("");

  tbody.querySelectorAll(".btn-ps-inactive").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const data = await api().set_driver_active(
        state.activeSeason,
        btn.dataset.driverKey,
        false,
        "GT3",
        state.activeSeries
      );
      applyFullState(data);
    });
  });
}

function renderPreseasonSessionsTab() {
  const list = $("psSessionsList");
  if (!state.preseasonSessions.length) {
    list.innerHTML = `<div class="empty-state" style="padding:28px;"><p>No pre-season testing sessions imported in this season yet.</p></div>`;
    return;
  }

  const scoredMap = new Map(
    ((state.preseasonEvaluation && state.preseasonEvaluation.sessions_scored) || []).map((s) => [s.session_id, s])
  );

  list.innerHTML = state.preseasonSessions
    .map((s) => {
      const sc = scoredMap.get(s.id);
      return `
        <div class="session-card ${s.included ? "" : "excluded"}">
          <input type="checkbox" class="ps-sess-toggle" data-id="${s.id}" ${s.included ? "checked" : ""} title="Include test session in calculation" style="width:16px;height:16px;cursor:pointer;" />
          <div>
            <div class="session-title">
              <span class="badge badge-amber">T${s.round_number}</span>
              <span>${escapeHtml(s.event_name)}</span>
              <span class="badge badge-prov">${s.source_format.toUpperCase()}</span>
            </div>
            <div class="session-meta">
              <span>${escapeHtml(s.track_name || "Unknown Track")}</span>
              <span>${escapeHtml(s.event_date || "No date")}</span>
              <span><strong>${s.entry_count}</strong> drivers</span>
              ${sc && sc.best_ref_time ? `<span>Fastest Ref: <strong>${formatLapTime(sc.best_ref_time)}</strong></span>` : ""}
              ${sc && sc.avg_ref_time ? `<span>Avg Lap Ref: <strong>${formatLapTime(sc.avg_ref_time)}</strong></span>` : ""}
            </div>
          </div>
          <div class="session-actions">
            <button class="btn btn-secondary btn-xs btn-ps-edit-sess" data-id="${s.id}">Edit Entries</button>
            <button class="btn btn-danger btn-xs btn-ps-del-sess" data-id="${s.id}">Delete</button>
          </div>
        </div>`;
    })
    .join("");

  list.querySelectorAll(".ps-sess-toggle").forEach((cb) => {
    cb.addEventListener("change", async () => {
      const data = await api().update_session(
        state.activeSeason,
        Number(cb.dataset.id),
        { included: cb.checked },
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
    });
  });

  list.querySelectorAll(".btn-ps-edit-sess").forEach((btn) => {
    btn.addEventListener("click", () => openSessionEditor(Number(btn.dataset.id)));
  });

  list.querySelectorAll(".btn-ps-del-sess").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Delete this pre-season testing session?")) return;
      const data = await api().delete_session(
        state.activeSeason,
        Number(btn.dataset.id),
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
      showToast("Testing session deleted.");
    });
  });
}

// ── Import Preview Modal ─────────────────────────────────────────────────────

async function triggerFileImport(forcedType = null) {
  const stype = forcedType || (state.workspace === "preseason" ? "preseason" : "race");
  try {
    const res = await api().pick_and_preview_file(
      state.activeSeason,
      stype,
      state.activeClass,
      state.activeSeries
    );
    if (!res || res.cancelled) return;
    showImportPreviewModal(res);
  } catch (err) {
    showToast(`Import failed: ${err}`, "error");
  }
}

function showImportPreviewModal(res) {
  state.importPreview = res;
  const p = res.preview;
  const defaultPreseason = res.session_type === "preseason" || state.workspace === "preseason";

  $("importFilename").textContent = `${res.filename} · Detected ${p.source_format.toUpperCase()} (${p.entry_count} rows)`;

  // Action mode
  const modeSel = $("importModeSelect");
  if (defaultPreseason) {
    modeSel.value = "preseason";
  } else if (p.is_qualifying_only && state.sessions.length) {
    modeSel.value = "merge";
  } else {
    modeSel.value = "new";
  }

  // Warnings (suppress missing-quali warning when importing Pre-Season Testing)
  const warnBox = $("importWarnings");
  const visibleWarnings = (p.warnings || []).filter(
    (w) => !(modeSel.value === "preseason" && w.toLowerCase().includes("qualifying"))
  );
  if (visibleWarnings.length) {
    warnBox.innerHTML = visibleWarnings.map((w) => `<div>⚠ ${escapeHtml(w)}</div>`).join("");
    warnBox.classList.remove("hidden");
  } else {
    warnBox.classList.add("hidden");
  }

  // Merge targets
  const mergeSel = $("importMergeTarget");
  mergeSel.innerHTML = state.sessions.length
    ? state.sessions
        .map((s) => `<option value="${s.id}">R${s.round_number} — ${escapeHtml(sessionTrackLabel(s))}</option>`)
        .join("")
    : `<option value="">No existing sessions</option>`;

  toggleImportModeFields();

  // Car classes & automatic series class routing
  const clsSel = $("importClassFilter");
  const classes = p.available_classes || [];
  const imsaCounts = p.detected_imsa_classes || {};
  const imsaEntries = Object.entries(imsaCounts).filter(([, cnt]) => cnt > 0);
  const sShort = activeSeriesShort();

  const clsOpts = [];
  if (imsaEntries.length > 1) {
    const summary = imsaEntries.map(([k, v]) => `${v} ${k}`).join(" · ");
    clsOpts.push(`<option value="__auto_imsa__">Auto-Classify All ${escapeHtml(sShort)} Classes (${summary})</option>`);
    imsaEntries.forEach(([k, v]) => {
      clsOpts.push(`<option value="__imsa_${k}__">${k} Drivers Only (${v})</option>`);
    });
  } else if (imsaEntries.length === 1) {
    const [k, v] = imsaEntries[0];
    clsOpts.push(`<option value="__auto_imsa__">Auto-Classify → ${k} (${v} drivers)</option>`);
  }
  clsOpts.push(`<option value="__all__">Keep All Together in ${escapeHtml(state.activeClass)} (${p.entry_count} drivers)</option>`);
  classes.forEach((c) => {
    clsOpts.push(`<option value="${escapeHtml(c)}">Filter Raw Class: ${escapeHtml(c)}</option>`);
  });
  clsSel.innerHTML = clsOpts.join("");
  if (modeSel.value === "preseason" && imsaCounts.GT3 > 0 && imsaEntries.length > 1) {
    clsSel.value = "__imsa_GT3__";
  } else if (modeSel.value !== "preseason" && imsaEntries.length >= 1) {
    clsSel.value = "__auto_imsa__";
  }

  $("importRoundNum").value = res.suggested_round || 1;
  $("importEventName").value = p.event_name || "";
  $("importTrackName").value = p.track_name || "";
  $("importEventDate").value = p.event_date || "";

  renderImportPreviewTable(p);
  openModal("importModal");
}

function toggleImportModeFields() {
  const mode = $("importModeSelect").value;
  const isMerge = mode === "merge";
  $("importMergeTargetWrap").style.display = isMerge ? "" : "none";
  $("importNewSessionFields").style.display = isMerge ? "none" : "";
  if (state.importPreview && !isMerge) {
    $("importRoundNum").value =
      mode === "preseason"
        ? state.importPreview.suggested_preseason_round || 1
        : state.importPreview.suggested_race_round || 1;
  }
}

function renderImportPreviewTable(p) {
  $("importPreviewSummary").textContent = `Showing ${Math.min(p.entries.length, 30)} of ${p.entries.length} parsed driver entries:`;
  $("importPreviewTbody").innerHTML = p.entries
    .slice(0, 30)
    .map(
      (e) => `
      <tr>
        <td class="num">${e.finish_pos ?? "--"}</td>
        <td class="num">${e.start_pos ?? "--"}</td>
        <td><strong>${escapeHtml(e.driver_name)}</strong></td>
        <td>${escapeHtml(e.car_class || "--")}</td>
        <td class="num">${formatLapTime(e.qualify_time)}</td>
        <td class="num">${formatLapTime(e.avg_lap_time)}</td>
        <td class="num">${formatLapTime(e.best_lap_time)}</td>
        <td class="num">${e.laps_completed}</td>
        <td class="num">${e.incidents}x</td>
        <td class="num">${e.irating ?? "--"}</td>
      </tr>`
    )
    .join("");
}

// ── Driver Inspector Modal ───────────────────────────────────────────────────

function openDriverInspector(driverKey) {
  const activeEv = getActiveSeasonEval();
  const drivers = (activeEv && activeEv.drivers) || [];
  const d =
    drivers.find((item) => item.driver_key === driverKey) ||
    ((state.evaluation && state.evaluation.drivers) || []).find(
      (item) => item.driver_key === driverKey
    );
  if (!d) return;

  state.activeDriverKey = driverKey;
  $("drvName").textContent = d.driver_name;

  const tiers = activeTiers();
  const tiered = tiers.length >= 2;
  const badge = $("drvClassBadge");
  if (tiered) {
    const st = tierStyle(d.assigned_class, tiers);
    badge.textContent = d.assigned_class;
    badge.className = `class-badge ${st.badgeCls}`;
  } else {
    badge.textContent = state.activeClass;
    badge.className = "class-badge class-unassigned";
  }

  const moveBadge = $("drvMoveBadge");
  const prevLbl = d.prev_season_name || "prior season";
  if (tiered && d.movement === "promoted") {
    moveBadge.textContent = `▲ Promoted vs ${prevLbl}`;
    moveBadge.className = "badge badge-up";
  } else if (tiered && d.movement === "relegated") {
    moveBadge.textContent = `▼ Relegated vs ${prevLbl}`;
    moveBadge.className = "badge badge-down";
  } else {
    moveBadge.className = "badge hidden";
  }

  const moveNote = $("drvMovementNote");
  if (tiered && d.movement_reason) {
    moveNote.textContent = `Season-over-Season Comparison: ${d.movement_reason}`;
    moveNote.classList.remove("hidden");
  } else {
    moveNote.classList.add("hidden");
  }

  $("drvMeta").textContent = [
    d.cust_id ? `Cust ID #${d.cust_id}` : null,
    d.car_name || null,
    d.latest_irating ? `${d.latest_irating} iRating` : null,
    tiered ? `Calculated: ${d.calculated_class}` : `Class: ${state.activeClass}`,
  ]
    .filter(Boolean)
    .join(" · ");

  const topScore = drivers.length ? drivers[0].final_score : d.final_score;
  const gapStr = d.rank === 1 ? "LEADER" : (d.final_score - topScore).toFixed(2);
  $("drvKpis").innerHTML = `
    <div class="driver-kpi"><span>Final Score</span><strong>${d.final_score.toFixed(2)}</strong></div>
    ${
      tiered
        ? `<div class="driver-kpi"><span>vs Benchmark</span><strong style="color:${d.delta_to_cutoff >= 0 ? "#f87171" : "#34d399"}">${d.delta_to_cutoff >= 0 ? "+" : ""}${d.delta_to_cutoff.toFixed(2)}</strong></div>`
        : `<div class="driver-kpi"><span>Gap to #1</span><strong style="color:#fbbf24">${gapStr}</strong></div>`
    }
    <div class="driver-kpi"><span>Quali Score</span><strong style="color:var(--quali)">${d.quali_score !== null ? d.quali_score.toFixed(1) : "--"}</strong></div>
    <div class="driver-kpi"><span>Finish Score</span><strong style="color:var(--finish)">${d.finishing_score.toFixed(1)}</strong></div>
    <div class="driver-kpi"><span>Racecraft</span><strong style="color:var(--racecraft)">${d.racecraft_score.toFixed(1)}</strong></div>
    <div class="driver-kpi"><span>iRating Score</span><strong style="color:var(--irating)">${d.irating_score !== null && d.irating_score !== undefined ? d.irating_score.toFixed(1) : "--"}</strong></div>
  `;

  $("drvActiveStatus").value = "active";
  $("drvCurrentLeagueClass").value = d.current_league_class || "";
  $("drvLockedClass").value = d.locked_class || "";
  $("drvStewardAdj").value = d.steward_adjustment || 0;
  $("drvStewardNotes").value = d.steward_notes || "";

  $("drvHistoryTbody").innerHTML = d.history
    .map((h) => {
      const deltaStr = h.pos_delta > 0 ? `+${h.pos_delta}` : `${h.pos_delta}`;
      return `
        <tr class="${h.dropped ? "row-dropped" : ""}">
          <td class="num">R${h.round_number}</td>
          <td>
            ${escapeHtml(h.event_name)}
            ${h.dropped ? `<span class="badge badge-prov">DROPPED</span>` : ""}
          </td>
          <td class="num">P${h.start_pos} → P${h.finish_pos} (${deltaStr})</td>
          <td class="num">${formatLapTime(h.qualify_time)} ${h.quali_deficit_pct !== null ? `<small>(+${h.quali_deficit_pct.toFixed(2)}%)</small>` : ""}</td>
          <td class="num">${formatLapTime(h.avg_lap_time)} ${h.race_pace_deficit_pct !== null ? `<small>(+${h.race_pace_deficit_pct.toFixed(2)}%)</small>` : ""}</td>
          <td class="num">${h.incidents}x <small>(${h.inc_per_lap.toFixed(2)})</small></td>
          <td class="num">${h.quali_score !== null ? h.quali_score.toFixed(1) : "--"}</td>
          <td class="num">${h.finishing_score.toFixed(1)}</td>
          <td class="num">${h.racecraft_score.toFixed(1)}</td>
          <td class="num">${h.irating_score !== null && h.irating_score !== undefined ? h.irating_score.toFixed(1) : "--"}</td>
          <td class="num"><strong>${h.race_total_score.toFixed(2)}</strong></td>
        </tr>`;
    })
    .join("");

  openModal("driverModal");
}

// ── Session Entry Editor Modal ───────────────────────────────────────────────

async function openSessionEditor(sessionId) {
  try {
    const sess = await api().get_session_details(sessionId, state.activeSeries);
    state.activeSessionId = sessionId;
    $("sessModalTitle").textContent = `Round ${sess.round_number}: ${sess.event_name}`;
    $("sessModalSub").textContent = `${sess.track_name || "Track"} · ${sess.event_date || ""} · Edit any field and click Save Row`;

    $("sessEntriesTbody").innerHTML = sess.entries
      .map(
        (e) => `
        <tr data-entry-id="${e.id}">
          <td><strong>${escapeHtml(e.driver_name)}</strong></td>
          <td><input class="inline-input narrow" data-f="start_pos" type="number" value="${e.start_pos ?? ""}" /></td>
          <td><input class="inline-input narrow" data-f="finish_pos" type="number" value="${e.finish_pos ?? ""}" /></td>
          <td><input class="inline-input" data-f="qualify_time" type="text" value="${e.qualify_time ? formatLapTime(e.qualify_time) : ""}" placeholder="1:45.123" /></td>
          <td><input class="inline-input" data-f="avg_lap_time" type="text" value="${e.avg_lap_time ? formatLapTime(e.avg_lap_time) : ""}" placeholder="1:46.890" /></td>
          <td><input class="inline-input narrow" data-f="laps_completed" type="number" value="${e.laps_completed}" /></td>
          <td><input class="inline-input narrow" data-f="incidents" type="number" value="${e.incidents}" /></td>
          <td><input class="inline-input narrow" data-f="irating" type="number" value="${e.irating ?? ""}" placeholder="2500" /></td>
          <td style="white-space:nowrap;">
            <button class="btn btn-primary btn-xs btn-save-entry">Save</button>
            <button class="btn btn-danger btn-xs btn-del-entry">✕</button>
          </td>
        </tr>`
      )
      .join("");

    $("sessEntriesTbody").querySelectorAll(".btn-save-entry").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const row = btn.closest("tr");
        const eid = Number(row.dataset.entryId);
        const updates = {};
        row.querySelectorAll("input[data-f]").forEach((inp) => {
          updates[inp.dataset.f] = inp.value.trim();
        });
        const data = await api().update_entry(
          state.activeSeason,
          eid,
          updates,
          state.activeClass,
          state.activeSeries
        );
        applyFullState(data);
        showToast("Entry updated & scores recalculated.", "success");
      });
    });

    $("sessEntriesTbody").querySelectorAll(".btn-del-entry").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const row = btn.closest("tr");
        const eid = Number(row.dataset.entryId);
        const data = await api().delete_entry(
          state.activeSeason,
          eid,
          state.activeClass,
          state.activeSeries
        );
        applyFullState(data);
        row.remove();
        showToast("Driver entry removed.");
      });
    });

    openModal("sessionModal");
  } catch (err) {
    showToast(`Failed to load session: ${err}`, "error");
  }
}

// ── Power Ranking PNG Studio ─────────────────────────────────────────────────

function openPowerRankingStudio(mode = null) {
  const targetMode = mode || state.workspace;
  state.prMode = targetMode === "preseason" ? "preseason" : "season";
  const isPre = state.prMode === "preseason";
  const cls = isPre ? ((state.seriesMeta && state.seriesMeta.preseason_class_id) || "GT3") : state.activeClass;
  const tiers = isPre ? preseasonTiers() : activeTiers();
  const hasTiers = tiers.length >= 2;

  const sessionsList = isPre ? state.preseasonSessions : state.sessions;
  const evalMap = isPre ? state.preseasonSessionEvaluations : state.sessionEvaluations;
  const curScope = isPre ? state.psScope : state.seasonScope;

  const sel = $("prScopeSelect");
  const opts = [
    `<option value="all">${isPre ? "All Pre-Season Tests (Full Pre-Season)" : "Full Season (All Included Rounds)"}</option>`,
    ...sessionsList
      .filter((s) => evalMap[String(s.id)])
      .map(
        (s) =>
          `<option value="${s.id}">${isPre ? "Test" : "Round"} ${s.round_number} — ${escapeHtml(sessionTrackLabel(s))}</option>`
      ),
  ];
  sel.innerHTML = opts.join("");
  sel.value = curScope;

  $("prLayoutWrap").classList.toggle("hidden", !hasTiers);
  if (hasTiers) {
    const splitOpt = $("prLayoutSelect").querySelector('option[value="split"]');
    if (splitOpt) splitOpt.textContent = `Split by Current Tier (${tiers.join(" / ")})`;
  }
  if ($("prSeriesHeaderInput")) {
    $("prSeriesHeaderInput").value = "";
    $("prSeriesHeaderInput").placeholder = `Auto (${activeSeriesName()})`;
  }
  $("prTitleInput").value = "";
  $("prTitleInput").placeholder = `Auto (e.g. ${cls} POWER RANKINGS — FULL SEASON)`;

  openModal("powerRankingModal");
  renderPowerRankingPreview();
}

function getPowerRankingRenderOptions() {
  const isPre = state.prMode === "preseason";
  const cls = isPre ? ((state.seriesMeta && state.seriesMeta.preseason_class_id) || "GT3") : state.activeClass;
  const tiers = isPre ? preseasonTiers() : activeTiers();
  const hasTiers = tiers.length >= 2;
  const scopeVal = $("prScopeSelect").value || "all";
  const evalMap = isPre ? state.preseasonSessionEvaluations : state.sessionEvaluations;
  const fullEval = isPre ? state.preseasonEvaluation : state.evaluation;
  const evaluation = scopeVal !== "all" && evalMap[scopeVal] ? evalMap[scopeVal] : fullEval;

  let scopeTitle = isPre ? "PRE-SEASON OVERALL" : "FULL SEASON";
  let scopeSub = isPre
    ? `${evaluation.summary.sessions_included} Testing Session(s)`
    : `${evaluation.summary.sessions_included} Included Round(s)`;
  let fileSlug = isPre ? "PreSeason_Overall" : `${cls}_Full_Season`;

  let prevEvaluation = null;
  if (scopeVal !== "all" && evalMap[scopeVal]) {
    const sm = evalMap[scopeVal].session_meta;
    const prefix = isPre ? "TEST" : "ROUND";
    const trackLbl = sessionTrackLabel(sm);
    scopeTitle = `${prefix} ${sm.round_number} · ${trackLbl}`;
    scopeSub = [sm.event_date].filter(Boolean).join(" · ");
    fileSlug = `${cls}_${isPre ? "Test" : "Round"}${sm.round_number}_${trackLbl}`;

    const sessList = (isPre ? state.preseasonSessions : state.sessions)
      .filter((s) => evalMap[String(s.id)])
      .sort((a, b) => (a.round_number - b.round_number) || (a.id - b.id));
    const idx = sessList.findIndex((s) => String(s.id) === String(scopeVal));
    if (idx > 0) {
      prevEvaluation = evalMap[String(sessList[idx - 1].id)] || null;
    }
  }

  const theme = $("prThemeSelect").value || "broadcast";
  $("prColorWrap").classList.toggle("hidden", theme === "dark");

  return {
    evaluation,
    seasonEvaluation: fullEval,
    prevEvaluation,
    seriesId: state.activeSeries,
    seriesName: activeSeriesName(),
    seriesClass: cls,
    tiers,
    seasonName: state.activeSeason,
    scopeTitle,
    scopeSub,
    mode: state.prMode,
    theme,
    colorMode: $("prColorSelect").value || "manufacturer",
    layout: hasTiers ? $("prLayoutSelect").value : "ladder",
    showSubScores: $("prShowSubScores").checked,
    customHeader: $("prSeriesHeaderInput") ? $("prSeriesHeaderInput").value.trim() : "",
    customTitle: $("prTitleInput").value.trim(),
    isSingleRace: scopeVal !== "all",
    fileSlug,
  };
}

function renderPowerRankingPreview() {
  const opts = getPowerRankingRenderOptions();
  if (!opts.evaluation || !window.EORPowerRanking) return;
  window.EORPowerRanking.renderPowerRankingCanvas($("prCanvas"), opts);
}

// ── Event Binding ────────────────────────────────────────────────────────────

function bindEvents() {
  // Close modals
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });
  document.querySelectorAll(".modal").forEach((m) => {
    m.addEventListener("click", (e) => {
      if (e.target === m) m.classList.add("hidden");
    });
  });

  // Series selector (IMSA / WEC / GTWC)
  document.querySelectorAll("#seriesSwitch .series-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchSeries(btn.dataset.series));
  });

  // Season selector & creation
  $("seasonSelect").addEventListener("change", async (e) => {
    const data = await api().get_state(e.target.value, state.activeClass, state.activeSeries);
    applyFullState(data);
  });

  $("btnNewSeason").addEventListener("click", () => {
    openPromptModal("Create New Season", "Season Name", `Season ${state.seasons.length + 1}`, async (val) => {
      const data = await api().create_season(val, state.activeClass, state.activeSeries);
      applyFullState(data);
      showToast(`Created season '${val}'.`, "success");
    });
  });

  $("btnRenameSeason").addEventListener("click", () => {
    openPromptModal("Rename Season", "New Season Name", state.activeSeason, async (val) => {
      if (val === state.activeSeason) return;
      const data = await api().rename_season(
        state.activeSeason,
        val,
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
    });
  });

  $("btnDeleteSeason").addEventListener("click", async () => {
    const target = state.activeSeason;
    const totRaces = Object.values(state.classCounts || {}).reduce((a, b) => a + b, 0);
    const psCnt = state.preseasonSessions.length;
    const msg =
      `Delete ${activeSeriesName()} season "${target}"?\n\n` +
      `This will permanently remove ${totRaces} race round(s) and ${psCnt} pre-season test session(s) in this series. ` +
      `(Other series and your League Roster driver list will remain intact.)`;
    if (!confirm(msg)) return;
    try {
      const data = await api().delete_season(target, state.activeClass, state.activeSeries);
      applyFullState(data);
    } catch (err) {
      showToast(`Failed to delete season: ${err}`, "error");
    }
  });

  // Import triggers
  $("btnImportFile").addEventListener("click", () => triggerFileImport());
  $("btnEmptyImport").addEventListener("click", () => triggerFileImport("race"));
  $("btnSessionsImport").addEventListener("click", () => triggerFileImport("race"));
  $("btnPsEmptyImport").addEventListener("click", () => triggerFileImport("preseason"));
  $("btnPsSessionsImport").addEventListener("click", () => triggerFileImport("preseason"));

  // Sample loaders
  const loadSampleSeason = async () => {
    try {
      const data = await api().load_sample_season(`${activeSeriesShort()} Demo Season`, state.activeSeries);
      applyFullState(data);
    } catch (err) {
      showToast(`Failed to load sample season: ${err}`, "error");
    }
  };
  const loadSamplePreseason = async () => {
    try {
      const data = await api().load_sample_preseason(state.activeSeason, state.activeSeries);
      applyFullState(data);
    } catch (err) {
      showToast(`Failed to load sample pre-season test: ${err}`, "error");
    }
  };
  $("btnLoadSample").addEventListener("click", () => {
    if (state.workspace === "preseason") {
      loadSamplePreseason();
    } else {
      loadSampleSeason();
    }
  });
  $("btnEmptySample").addEventListener("click", loadSampleSeason);
  $("btnPsEmptySample").addEventListener("click", loadSamplePreseason);

  // Import modal controls
  $("importModeSelect").addEventListener("change", toggleImportModeFields);
  $("importClassFilter").addEventListener("change", async (e) => {
    if (!state.importPreview) return;
    const stype = $("importModeSelect").value === "preseason" ? "preseason" : "race";
    const res = await api().refilter_preview(
      state.activeSeason,
      state.importPreview.file_path,
      e.target.value,
      stype,
      state.activeClass,
      state.activeSeries
    );
    state.importPreview = res;
    renderImportPreviewTable(res.preview);
  });

  $("btnConfirmImport").addEventListener("click", async () => {
    if (!state.importPreview) return;
    const mode = $("importModeSelect").value;
    const isMerge = mode === "merge";
    const payload = {
      file_path: state.importPreview.file_path,
      car_class_filter: $("importClassFilter").value,
      session_type: mode === "preseason" ? "preseason" : "race",
      series_class: state.activeClass,
      series_id: state.activeSeries,
      merge_quali_session_id: isMerge ? Number($("importMergeTarget").value) : null,
      round_number: Number($("importRoundNum").value) || 1,
      event_name: $("importEventName").value.trim(),
      track_name: $("importTrackName").value.trim(),
      event_date: $("importEventDate").value.trim(),
    };
    try {
      const data = await api().commit_import(state.activeSeason, payload, state.activeSeries);
      closeModal("importModal");
      applyFullState(data);
    } catch (err) {
      showToast(`Import error: ${err}`, "error");
    }
  });

  // Scope selectors (Full Season vs Singular Race / Test)
  $("seasonScopeSelect").addEventListener("change", (e) => {
    state.seasonScope = e.target.value;
    renderScopeSelectors();
    renderEvaluation(getActiveSeasonEval());
  });

  $("psScopeSelect").addEventListener("change", (e) => {
    state.psScope = e.target.value;
    renderScopeSelectors();
    renderPreseasonEvaluation(getActivePreseasonEval());
  });

  // Power Ranking PNG Studio triggers & live controls
  $("btnOpenPowerRanking").addEventListener("click", () => openPowerRankingStudio("season"));
  $("btnOpenPsPowerRanking").addEventListener("click", () => openPowerRankingStudio("preseason"));
  $("prScopeSelect").addEventListener("change", renderPowerRankingPreview);
  $("prThemeSelect").addEventListener("change", renderPowerRankingPreview);
  $("prLayoutSelect").addEventListener("change", renderPowerRankingPreview);
  $("prColorSelect").addEventListener("change", renderPowerRankingPreview);
  $("prShowSubScores").addEventListener("change", renderPowerRankingPreview);
  if ($("prSeriesHeaderInput")) {
    $("prSeriesHeaderInput").addEventListener("input", renderPowerRankingPreview);
  }
  $("prTitleInput").addEventListener("input", renderPowerRankingPreview);

  $("btnSavePrPng").addEventListener("click", async () => {
    const opts = getPowerRankingRenderOptions();
    const safeName = `${activeSeriesShort()}_Power_Rankings_${state.activeSeason}_${opts.fileSlug}`
      .replace(/[^a-zA-Z0-9_-]+/g, "_")
      .replace(/_+/g, "_");
    const dataUrl = $("prCanvas").toDataURL("image/png");
    try {
      const res = await api().save_png_base64(`${safeName}.png`, dataUrl);
      if (res && res.ok && res.path) {
        showToast(`Saved Power Ranking PNG to ${res.path}`, "success");
      }
    } catch (err) {
      showToast(`Failed to save PNG: ${err}`, "error");
    }
  });

  $("btnCopyPrPng").addEventListener("click", async () => {
    try {
      const blob = await new Promise((resolve) => $("prCanvas").toBlob(resolve, "image/png"));
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      showToast("Power Ranking image copied! Paste directly into Discord with Ctrl+V.", "success");
    } catch (err) {
      showToast("Clipboard image copy unavailable — use Save Power Ranking (.png) instead.", "error");
    }
  });

  // Export menu
  $("btnExportMenu").addEventListener("click", (e) => {
    e.stopPropagation();
    $("exportDropdown").classList.toggle("hidden");
  });
  document.addEventListener("click", () => $("exportDropdown").classList.add("hidden"));

  document.querySelectorAll("#exportDropdown button").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const fmt = btn.dataset.export;
      if (fmt === "png") {
        openPowerRankingStudio(state.workspace);
        return;
      }
      const activeScope = state.workspace === "preseason" ? state.psScope : state.seasonScope;
      const sessionId = activeScope !== "all" ? Number(activeScope) : null;
      try {
        const res = await api().export_standings(
          state.activeSeason,
          fmt,
          state.workspace,
          sessionId,
          state.activeClass,
          state.activeSeries
        );
        if (fmt === "discord" && res.ok) {
          $("discordTextarea").value = res.text;
          openModal("discordModal");
        } else if (res.ok && res.path) {
          showToast(`Exported to ${res.path}`, "success");
        }
      } catch (err) {
        showToast(`Export error: ${err}`, "error");
      }
    });
  });

  // Pre-Season Testing controls
  $("btnResetPreseasonConfig").addEventListener("click", async () => {
    const data = await api().reset_preseason_config(state.activeSeason, state.activeSeries);
    applyFullState(data);
    showToast("Reset pre-season testing weights & benchmark to defaults.");
  });

  [
    "ps_weight_pace",
    "ps_weight_irating",
    "ps_pro_percentile_pct",
    "ps_pro_am_percentile_pct",
    "ps_stddev_offset",
    "ps_stddev_offset_lower",
    "ps_manual_cutoff",
    "ps_manual_cutoff_lower",
    "ps_bubble_margin",
    "ps_rolling_window",
  ].forEach((id) => {
    $(id).addEventListener("input", schedulePreseasonPreview);
    $(id).addEventListener("change", commitPreseasonSave);
  });

  [
    "ps_pace_metric",
    "ps_pace_ceiling_pct",
    "ps_pace_reference_mode",
    "ps_irating_mode",
    "ps_irating_floor",
    "ps_irating_ceiling",
    "ps_history_mode",
    "ps_drop_worst_sessions",
    "ps_min_sessions_for_goalpost",
  ].forEach((id) => {
    $(id).addEventListener("change", commitPreseasonSave);
  });

  document.querySelectorAll("#psGoalpostModeButtons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.preseasonConfig.goalpost_mode = btn.dataset.mode;
      syncPreseasonControls(state.preseasonConfig);
      commitPreseasonSave();
    });
  });

  document.querySelectorAll(".ps-tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".ps-tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.psTab;
      $("psTabStandings").classList.toggle("hidden", target !== "standings");
      $("psTabSessions").classList.toggle("hidden", target !== "sessions");
      $("psStandingsControls").classList.toggle("hidden", target !== "standings");
    });
  });

  $("psDriverSearch").addEventListener("input", (e) => {
    state.psSearch = e.target.value;
    renderPreseasonTable(getActivePreseasonEval());
  });

  document.querySelectorAll("#psTable th[data-ps-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const f = th.dataset.psSort;
      if (state.psSortField === f) {
        state.psSortAsc = !state.psSortAsc;
      } else {
        state.psSortField = f;
        state.psSortAsc = f === "rank" || f === "driver_name" || f === "assigned_class";
      }
      renderPreseasonTable(getActivePreseasonEval());
    });
  });

  $("btnPsSyncUnassigned").addEventListener("click", async () => {
    try {
      const data = await api().sync_roster_from_preseason(
        state.activeSeason,
        true,
        state.activeSeries
      );
      applyFullState(data);
    } catch (err) {
      showToast(`Sync failed: ${err}`, "error");
    }
  });

  $("btnPsSyncAll").addEventListener("click", async () => {
    if (!confirm("Overwrite all tested drivers' Current League Placement with these Pre-Season ballpark projections?")) {
      return;
    }
    try {
      const data = await api().sync_roster_from_preseason(
        state.activeSeason,
        false,
        state.activeSeries
      );
      applyFullState(data);
    } catch (err) {
      showToast(`Sync failed: ${err}`, "error");
    }
  });

  $("btnCopyDiscord").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("discordTextarea").value);
      showToast("Discord roster copied to clipboard!", "success");
    } catch {
      $("discordTextarea").select();
      document.execCommand("copy");
      showToast("Copied to clipboard!", "success");
    }
  });

  // Presets & Reset
  $("presetSelect").addEventListener("change", (e) => {
    const preset = state.presets[e.target.value];
    if (!preset) return;
    state.config = { ...state.config, ...preset };
    syncControlsFromConfig(state.config);
    commitConfigSave();
    showToast(`Applied preset: ${e.target.value}`, "success");
  });

  $("btnSavePreset").addEventListener("click", () => {
    openPromptModal("Save Weight Preset", "Preset Name", "Custom League Weights", async (val) => {
      state.config = readConfigFromControls();
      const data = await api().save_preset(
        state.activeSeason,
        val,
        state.config,
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
      showToast(`Saved preset '${val}'.`, "success");
    });
  });

  $("btnResetConfig").addEventListener("click", async () => {
    const data = await api().reset_config(
      state.activeSeason,
      state.activeClass,
      state.activeSeries
    );
    applyFullState(data);
    showToast("Reset scoring weights & benchmark to defaults.");
  });

  // Live range sliders (input -> instant preview, change -> persist to SQLite)
  const rangeIds = [
    "weight_qualifying",
    "weight_finishing",
    "weight_racecraft",
    "weight_irating",
    "subweight_race_pace",
    "subweight_incidents",
    "subweight_pos_delta",
    "subweight_completion",
    "pro_percentile_pct",
    "pro_am_percentile_pct",
    "stddev_offset",
    "stddev_offset_lower",
    "manual_cutoff",
    "manual_cutoff_lower",
    "bubble_margin",
    "rolling_window",
    "recency_decay",
  ];
  rangeIds.forEach((id) => {
    $(id).addEventListener("input", scheduleConfigPreview);
    $(id).addEventListener("change", commitConfigSave);
  });

  // Immediate select/number config controls
  const instantIds = [
    "quali_pace_ceiling_pct",
    "race_pace_ceiling_pct",
    "max_incidents_per_lap",
    "pace_reference_mode",
    "missing_quali_mode",
    "irating_mode",
    "irating_floor",
    "irating_ceiling",
    "history_mode",
    "drop_worst_races",
    "min_races_for_goalpost",
  ];
  instantIds.forEach((id) => {
    $(id).addEventListener("change", commitConfigSave);
  });

  // Goalpost mode segmented buttons
  document.querySelectorAll("#goalpostModeButtons .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.config.goalpost_mode = btn.dataset.mode;
      syncControlsFromConfig(state.config);
      commitConfigSave();
    });
  });

  // Draggable Goalpost mousemove / mouseup on window (Season & Pre-Season, 2-tier & 3-tier)
  window.addEventListener("mousemove", (e) => {
    if (state.draggingGoalpost) {
      const svg = $("distChartSvg");
      if (!svg._scoreOfX) return;
      const rect = svg.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const rawCutoff = Math.round(svg._scoreOfX(px) * 2) / 2;
      state.config.goalpost_mode = "manual";
      if (state.draggingGoalpost === "lower") {
        const maxLo = Math.max(50, Number(state.config.manual_cutoff) - 0.5);
        const clamped = Math.min(maxLo, Math.max(50, rawCutoff));
        $("manual_cutoff_lower").value = clamped;
        state.config.manual_cutoff_lower = clamped;
      } else {
        const minHi = activeTiers().length === 3 ? Math.min(98, Number(state.config.manual_cutoff_lower ?? 50) + 0.5) : 50;
        const clamped = Math.max(minHi, Math.min(98, rawCutoff));
        $("manual_cutoff").value = clamped;
        state.config.manual_cutoff = clamped;
      }
      scheduleConfigPreview();
    } else if (state.draggingPsGoalpost) {
      const svg = $("psDistChartSvg");
      if (!svg._scoreOfX) return;
      const rect = svg.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const rawCutoff = Math.round(svg._scoreOfX(px) * 2) / 2;
      state.preseasonConfig.goalpost_mode = "manual";
      if (state.draggingPsGoalpost === "lower") {
        const maxLo = Math.max(50, Number(state.preseasonConfig.manual_cutoff) - 0.5);
        const clamped = Math.min(maxLo, Math.max(50, rawCutoff));
        $("ps_manual_cutoff_lower").value = clamped;
        state.preseasonConfig.manual_cutoff_lower = clamped;
      } else {
        const minHi = preseasonTiers().length === 3 ? Math.min(98, Number(state.preseasonConfig.manual_cutoff_lower ?? 50) + 0.5) : 50;
        const clamped = Math.max(minHi, Math.min(98, rawCutoff));
        $("ps_manual_cutoff").value = clamped;
        state.preseasonConfig.manual_cutoff = clamped;
      }
      schedulePreseasonPreview();
    }
  });

  window.addEventListener("mouseup", () => {
    if (state.draggingGoalpost) {
      state.draggingGoalpost = null;
      commitConfigSave();
    }
    if (state.draggingPsGoalpost) {
      state.draggingPsGoalpost = null;
      commitPreseasonSave();
    }
  });

  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.tab;
      $("tabRoster").classList.toggle("hidden", target !== "roster");
      $("tabLeagueRoster").classList.toggle("hidden", target !== "leagueRoster");
      $("tabSessions").classList.toggle("hidden", target !== "sessions");
      $("rosterControls").classList.toggle("hidden", target !== "roster");
      $("leagueRosterControls").classList.toggle("hidden", target !== "leagueRoster");
    });
  });

  // Clicking "X inactive excluded" jumps to League Roster filtered to Inactive
  $("btnInactiveIndicator").addEventListener("click", () => {
    const lrTabBtn = document.querySelector('.tab-btn[data-tab="leagueRoster"]');
    if (lrTabBtn) lrTabBtn.click();
    const inactChip = document.querySelector('#leagueRosterFilterChips .chip[data-filter="inactive"]');
    if (inactChip) inactChip.click();
  });

  // League Roster tab controls
  $("leagueRosterSearch").addEventListener("input", (e) => {
    state.leagueRosterSearch = e.target.value;
    renderLeagueRosterTab();
  });

  $("btnSyncUnassigned").addEventListener("click", async () => {
    try {
      const data = await api().sync_roster_from_goalpost(
        state.activeSeason,
        true,
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
    } catch (err) {
      showToast(`Sync failed: ${err}`, "error");
    }
  });

  $("btnSyncAllGoalpost").addEventListener("click", async () => {
    if (!confirm("Update EVERY scored driver's Current League Placement to match the Benchmark Score?")) {
      return;
    }
    try {
      const data = await api().sync_roster_from_goalpost(
        state.activeSeason,
        false,
        state.activeClass,
        state.activeSeries
      );
      applyFullState(data);
    } catch (err) {
      showToast(`Sync failed: ${err}`, "error");
    }
  });

  const openAddDriverModal = () => {
    $("addDrvName").value = "";
    $("addDrvCustId").value = "";
    $("addDrvClass").value = "";
    $("addDrvNotes").value = "";
    openModal("addDriverModal");
    setTimeout(() => $("addDrvName").focus(), 40);
  };
  $("btnAddRosterDriver").addEventListener("click", openAddDriverModal);
  $("btnLrEmptyAdd").addEventListener("click", openAddDriverModal);
  $("btnLrEmptyImport").addEventListener("click", triggerFileImport);

  $("btnConfirmAddDriver").addEventListener("click", async () => {
    const name = $("addDrvName").value.trim();
    if (!name) {
      showToast("Please enter a driver name.", "error");
      return;
    }
    try {
      const data = await api().add_roster_driver(
        state.activeSeason,
        name,
        $("addDrvCustId").value.trim() || null,
        $("addDrvClass").value || null,
        $("addDrvNotes").value.trim(),
        state.activeClass,
        state.activeSeries
      );
      closeModal("addDriverModal");
      applyFullState(data);
    } catch (err) {
      showToast(`Failed to add driver: ${err}`, "error");
    }
  });

  // Roster Search
  $("driverSearch").addEventListener("input", (e) => {
    state.rosterSearch = e.target.value;
    renderRosterTable(getActiveSeasonEval());
  });

  // Sortable columns
  document.querySelectorAll("#rosterTable th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const f = th.dataset.sort;
      if (state.sortField === f) {
        state.sortAsc = !state.sortAsc;
      } else {
        state.sortField = f;
        state.sortAsc = f === "rank" || f === "driver_name" || f === "assigned_class";
      }
      renderRosterTable(getActiveSeasonEval());
    });
  });

  // Save Driver Steward Profile
  $("btnSaveDriverProfile").addEventListener("click", async () => {
    if (!state.activeDriverKey) return;
    const drivers = (state.evaluation && state.evaluation.drivers) || [];
    const drv = drivers.find((d) => d.driver_key === state.activeDriverKey);
    try {
      const data = await api().update_driver_profile(
        state.activeSeason,
        state.activeDriverKey,
        $("drvLockedClass").value || null,
        Number($("drvStewardAdj").value) || 0,
        $("drvStewardNotes").value.trim(),
        drv ? drv.driver_name : null,
        $("drvCurrentLeagueClass").value || null,
        $("drvActiveStatus").value === "active",
        state.activeClass,
        state.activeSeries
      );
      closeModal("driverModal");
      applyFullState(data);
      showToast("Steward driver settings saved.", "success");
    } catch (err) {
      showToast(`Failed to save driver settings: ${err}`, "error");
    }
  });

  // Prompt Modal confirm
  $("btnPromptConfirm").addEventListener("click", async () => {
    const val = $("promptModalInput").value.trim();
    if (!val) return;
    closeModal("promptModal");
    if (state.promptCallback) {
      try {
        await state.promptCallback(val);
      } catch (err) {
        showToast(`Error: ${err}`, "error");
      }
    }
  });
  $("promptModalInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("btnPromptConfirm").click();
  });

  // Drag-and-drop CSV/JSON anywhere on window
  let dragDepth = 0;
  window.addEventListener("dragenter", (e) => {
    e.preventDefault();
    dragDepth++;
    $("dropOverlay").classList.remove("hidden");
  });
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) $("dropOverlay").classList.add("hidden");
  });
  window.addEventListener("drop", (e) => {
    e.preventDefault();
    dragDepth = 0;
    $("dropOverlay").classList.add("hidden");
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const stype = state.workspace === "preseason" ? "preseason" : "race";
        const res = await api().preview_dropped_file(
          state.activeSeason,
          file.name,
          String(reader.result || ""),
          null,
          stype,
          state.activeClass,
          state.activeSeries
        );
        showImportPreviewModal(res);
      } catch (err) {
        showToast(`Could not parse dropped file: ${err}`, "error");
      }
    };
    reader.readAsText(file);
  });

  // Re-render visible SVG charts cleanly on window resize
  window.addEventListener("resize", () => {
    if (state.workspace === "preseason" && state.preseasonEvaluation) {
      renderPreseasonDistributionChart(getActivePreseasonEval());
      renderPreseasonTrendChart(state.preseasonEvaluation);
    } else if (state.evaluation) {
      renderDistributionChart(getActiveSeasonEval());
      renderTrendChart(state.evaluation);
    }
  });
}

function openPromptModal(title, label, defaultVal, callback) {
  $("promptModalTitle").textContent = title;
  $("promptModalLabel").textContent = label;
  $("promptModalInput").value = defaultVal || "";
  state.promptCallback = callback;
  openModal("promptModal");
  setTimeout(() => {
    $("promptModalInput").focus();
    $("promptModalInput").select();
  }, 40);
}

// Start when PyWebView injects `window.pywebview.api`
window.addEventListener("pywebviewready", initApp);
if (window.pywebview && window.pywebview.api) {
  initApp();
}
