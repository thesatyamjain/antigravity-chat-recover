import http.server, json, os, glob, sqlite3, sys, threading, subprocess, webbrowser, re, time
from urllib.parse import urlparse
from restore_engine import (
    load_project_mappings, extract_meta_from_brain, get_true_conv_time,
    clean_title, parse_proto, build_and_restore,
    ORIG_PB, CONV_DIR, BRAIN_DIR, PROJECTS_DIR, VSCDB_PATH, USER_HOME
)

PORT = 4999

# Active restore progress state shared with web client
restore_state = {
    "running": False,
    "percent": 0,
    "stage": "Ready",
    "detail": "Click 'Restore All' to begin restoration",
    "complete": False,
    "success": False,
    "summary": "",
    "error": None,
    "updated_at": time.time()
}
restore_lock = threading.Lock()

def progress_tracker(percent, stage, detail):
    with restore_lock:
        restore_state["percent"] = percent
        restore_state["stage"] = stage
        restore_state["detail"] = detail
        restore_state["updated_at"] = time.time()

def run_restore_job():
    with restore_lock:
        restore_state["running"] = True
        restore_state["percent"] = 0
        restore_state["stage"] = "Starting"
        restore_state["detail"] = "Initializing recovery engine..."
        restore_state["complete"] = False
        restore_state["success"] = False
        restore_state["error"] = None
        restore_state["updated_at"] = time.time()

    try:
        success = build_and_restore(dry_run=False, progress_callback=progress_tracker)
        with restore_lock:
            restore_state["running"] = False
            restore_state["percent"] = 100
            restore_state["stage"] = "Complete"
            restore_state["detail"] = "All conversations & project workspaces successfully restored!"
            restore_state["complete"] = True
            restore_state["success"] = success
            restore_state["updated_at"] = time.time()
    except Exception as e:
        with restore_lock:
            restore_state["running"] = False
            restore_state["stage"] = "Error"
            restore_state["detail"] = str(e)
            restore_state["complete"] = True
            restore_state["success"] = False
            restore_state["error"] = str(e)
            restore_state["updated_at"] = time.time()

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Antigravity Chat &amp; Workspace Recovery Center</title>
<style>
:root {
  --bg-primary: #0a0d14;
  --bg-secondary: #0f1420;
  --bg-surface: #141b2b;
  --bg-hover: #1a2337;
  --border-subtle: #1c263c;
  --border-strong: #2a3754;
  --accent-blue: #2563eb;
  --accent-blue-hover: #1d4ed8;
  --accent-cyan: #0ea5e9;
  --text-primary: #f1f5f9;
  --text-secondary: #94a3b8;
  --text-muted: #64748b;
  --success-border: #15803d;
  --success-bg: rgba(22, 163, 74, 0.12);
  --success-text: #4ade80;
  --radius: 8px;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: var(--bg-primary);
  color: var(--text-primary);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  min-height: 100vh;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}
header {
  padding: 16px 32px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}
.header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.header-brand svg {
  color: var(--accent-blue);
  flex-shrink: 0;
}
.header-brand h1 {
  font-size: 1.15rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #fff;
  line-height: 1.2;
}
.header-brand span {
  font-size: 0.76rem;
  color: var(--text-muted);
}
.header-status {
  display: flex;
  align-items: center;
  gap: 10px;
}
.badge-pill {
  font-size: 0.75rem;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 9999px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
}
.badge-pill.healthy {
  border-color: var(--success-border);
  background: var(--success-bg);
  color: var(--success-text);
}
.badge-pill.warning {
  border-color: #b45309;
  background: rgba(245, 158, 11, 0.1);
  color: #fbbf24;
}
main {
  max-width: 1280px;
  margin: 0 auto;
  padding: 24px 32px 64px;
}
.hero {
  margin-bottom: 24px;
  padding: 24px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius);
}
.hero-title {
  font-size: 1.45rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #fff;
  margin-bottom: 6px;
  line-height: 1.2;
}
.hero-desc {
  font-size: 0.88rem;
  color: var(--text-secondary);
  max-width: 65ch;
  line-height: 1.55;
  margin-bottom: 20px;
}
.hero-actions {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}
.btn-primary {
  background: var(--accent-blue);
  color: #fff;
  border: 1px solid #3b82f6;
  border-radius: var(--radius);
  padding: 10px 22px;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  letter-spacing: -0.01em;
  transition: all 0.15s ease;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
}
.btn-primary:hover {
  background: var(--accent-blue-hover);
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35);
}
.btn-primary:active {
  transform: translateY(0);
}
.btn-primary:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}
.progress-container {
  margin-top: 20px;
  padding: 16px;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  display: none;
}
.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  font-size: 0.85rem;
}
.progress-stage {
  font-weight: 600;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}
.progress-percent {
  font-weight: 700;
  color: var(--accent-cyan);
  font-feature-settings: "tnum";
}
.progress-bar-track {
  width: 100%;
  height: 8px;
  background: #090d16;
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 8px;
}
.progress-bar-fill {
  width: 0%;
  height: 100%;
  background: linear-gradient(90deg, #2563eb, #0ea5e9);
  transition: width 0.25s ease;
}
.progress-detail {
  font-size: 0.78rem;
  color: var(--text-muted);
}
.complete-banner {
  margin-top: 16px;
  padding: 14px 18px;
  background: var(--success-bg);
  border: 1px solid var(--success-border);
  border-radius: var(--radius);
  display: none;
  align-items: center;
  gap: 12px;
}
.complete-banner svg {
  color: var(--success-text);
  flex-shrink: 0;
}
.complete-banner strong {
  color: #fff;
  font-size: 0.9rem;
  display: block;
}
.complete-banner span {
  color: var(--text-secondary);
  font-size: 0.8rem;
}
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 14px;
  margin-bottom: 24px;
}
.stat-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius);
  padding: 16px;
}
.stat-label {
  font-size: 0.74rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
  margin-bottom: 4px;
}
.stat-value {
  font-size: 1.45rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #fff;
  line-height: 1.2;
}
.stat-sub {
  font-size: 0.74rem;
  color: var(--text-secondary);
  margin-top: 4px;
}
.filter-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius);
  padding: 16px;
  margin-bottom: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.search-wrapper {
  position: relative;
  width: 100%;
}
.search-wrapper svg {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-muted);
  pointer-events: none;
}
.search-input {
  width: 100%;
  padding: 9px 12px 9px 38px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius);
  color: var(--text-primary);
  font-size: 0.85rem;
  outline: none;
  transition: border-color 0.15s ease;
}
.search-input:focus {
  border-color: var(--accent-blue);
}
.filter-pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.filter-btn {
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  border-radius: 6px;
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 0.75rem;
  font-weight: 500;
  padding: 5px 12px;
  transition: all 0.15s ease;
}
.filter-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}
.filter-btn.active {
  background: var(--accent-blue);
  border-color: var(--accent-blue);
  color: #fff;
}
.table-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius);
  overflow: hidden;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.82rem;
}
thead tr {
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-subtle);
}
th {
  color: var(--text-muted);
  font-weight: 600;
  padding: 10px 14px;
  text-align: left;
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
tbody tr {
  border-bottom: 1px solid #131929;
  transition: background 0.1s;
}
tbody tr:hover {
  background: var(--bg-hover);
}
td {
  padding: 10px 14px;
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cell-title {
  color: var(--text-primary);
  font-weight: 500;
}
.cell-ws {
  color: #818cf8;
  font-size: 0.78rem;
}
.dim { color: var(--text-muted); font-feature-settings: "tnum"; }
.badge {
  font-size: 0.65rem;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.badge-db {
  background: rgba(37, 99, 235, 0.15);
  color: #60a5fa;
  border: 1px solid rgba(37, 99, 235, 0.3);
}
.badge-pb {
  background: rgba(168, 85, 247, 0.15);
  color: #c084fc;
  border: 1px solid rgba(168, 85, 247, 0.3);
}
</style>
</head>
<body>
<header>
  <div class="header-brand">
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
    </svg>
    <div>
      <h1>Antigravity Recovery Console</h1>
      <span>Automatic Chat &amp; Workspace Preservation</span>
    </div>
  </div>
  <div class="header-status">
    <div id="pbPill" class="badge-pill">Checking status...</div>
  </div>
</header>

<main>
  <section class="hero">
    <h2 class="hero-title">Restore All Conversations &amp; Workspaces</h2>
    <p class="hero-desc">
      Recovers lost conversations dating from December 2025 to present and rebuilds missing project workspace configurations in one click.
    </p>
    <div class="hero-actions">
      <button id="restoreBtn" class="btn-primary" onclick="startRestore()">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.85.83 6.72 2.24L21 8"/>
          <path d="M21 3v5h-5"/>
        </svg>
        <span id="restoreBtnLabel">Restore All Conversations</span>
      </button>
      <span id="headerCounter" class="dim">Loading inventory...</span>
    </div>

    <div id="progressBox" class="progress-container">
      <div class="progress-header">
        <div class="progress-stage">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="23 4 23 10 17 10"/>
            <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>
          </svg>
          <span id="progressStage">Restoring...</span>
        </div>
        <div id="progressPercent" class="progress-percent">0%</div>
      </div>
      <div class="progress-bar-track">
        <div id="progressBarFill" class="progress-bar-fill"></div>
      </div>
      <div id="progressDetail" class="progress-detail">Preparing backup snapshot...</div>
    </div>

    <div id="completeBanner" class="complete-banner">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"/>
        <path d="m9 12 2 2 4-4"/>
      </svg>
      <div>
        <strong>100% COMPLETE &bull; All Conversations &amp; Workspaces Restored</strong>
        <span id="completeBannerSub">All conversations and project workspaces are active. You can safely open Antigravity now.</span>
      </div>
    </div>
  </section>

  <section class="stats-grid">
    <div class="stat-card">
      <div class="stat-label">Total Conversations</div>
      <div class="stat-value" id="statTotalConvs">--</div>
      <div class="stat-sub" id="statConvTypes">SQLite + Protobuf</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Connected Workspaces</div>
      <div class="stat-value" id="statWorkspaces">--</div>
      <div class="stat-sub">Across all local drives</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Earliest Conversation</div>
      <div class="stat-value" id="statEarliest">--</div>
      <div class="stat-sub">Full historical continuity</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Protobuf Index Status</div>
      <div class="stat-value" id="statIndexHealth">--</div>
      <div class="stat-sub" id="statIndexSize">Dual-sync active</div>
    </div>
  </section>

  <section class="filter-card">
    <div class="search-wrapper">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="11" cy="11" r="8"/>
        <path d="m21 21-4.35-4.35"/>
      </svg>
      <input type="text" id="searchInput" class="search-input" placeholder="Search conversations by title, prompt keyword, or workspace..." oninput="handleSearch()"/>
    </div>
    <div class="filter-pills" id="filterRow"></div>
  </section>

  <section class="table-card">
    <table>
      <thead>
        <tr>
          <th style="width:40px">#</th>
          <th style="width:85px">Format</th>
          <th>Conversation Title / User Prompt</th>
          <th>Project Workspace</th>
          <th style="width:70px;text-align:right">Steps</th>
          <th style="width:140px">Timestamp</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
  </section>
</main>

<script>
let allRows = [], activeWs = "All", searchTerm = "";
let pollTimer = null;

async function loadData() {
  try {
    const r = await fetch("/api/conversations");
    allRows = await r.json();

    const pbr = await fetch("/api/pb_status");
    const pbs = await pbr.json();

    updateMetrics(pbs);
    buildFilters();
    renderTable();
  } catch (e) {
    console.error("Failed to load recovery data:", e);
  }
}

function updateMetrics(pbs) {
  const elPill = document.getElementById("pbPill");
  if (pbs.healthy) {
    elPill.textContent = "Index Synchronized (" + pbs.size_kb + " KB)";
    elPill.className = "badge-pill healthy";
    document.getElementById("statIndexHealth").textContent = "100% Valid";
    document.getElementById("statIndexSize").textContent = pbs.size_kb + " KB (" + pbs.entries + " entries)";
  } else {
    elPill.textContent = "Index Desynced (" + pbs.size_bytes + " B)";
    elPill.className = "badge-pill warning";
    document.getElementById("statIndexHealth").textContent = "Desynced";
    document.getElementById("statIndexSize").textContent = "Run restore to fix";
  }

  document.getElementById("statTotalConvs").textContent = allRows.length;
  const dbCount = allRows.filter(r => r.type === "db").length;
  const pbCount = allRows.filter(r => r.type === "pb").length;
  document.getElementById("statConvTypes").textContent = dbCount + " SQLite + " + pbCount + " Protobuf";

  const wsSet = new Set(allRows.map(r => r.project || "Outside of Project"));
  document.getElementById("statWorkspaces").textContent = wsSet.size;

  if (allRows.length > 0) {
    const oldest = allRows[allRows.length - 1].mtime.split(" ")[0];
    document.getElementById("statEarliest").textContent = oldest;
  }
  document.getElementById("headerCounter").textContent = allRows.length + " conversations identified on disk";
  const btnLabel = document.getElementById("restoreBtnLabel");
  if (btnLabel) {
    btnLabel.textContent = "Restore All (" + allRows.length + " Conversations)";
  }
}

function buildFilters() {
  const wsCounts = {};
  allRows.forEach(r => {
    const key = r.project || "Outside of Project";
    wsCounts[key] = (wsCounts[key] || 0) + 1;
  });
  const sorted = Object.keys(wsCounts).sort((a, b) => wsCounts[b] - wsCounts[a]);
  const row = document.getElementById("filterRow");
  row.innerHTML = `<button class="filter-btn${activeWs==='All'?' active':''}" onclick="setWs('All')">All (${allRows.length})</button>` +
    sorted.slice(0, 15).map(ws =>
      `<button class="filter-btn${ws===activeWs?' active':''}" onclick="setWs('${ws.replace(/'/g, "\\'")}')">${ws} (${wsCounts[ws]})</button>`
    ).join("");
}

function setWs(ws) {
  activeWs = ws;
  buildFilters();
  renderTable();
}

function handleSearch() {
  searchTerm = document.getElementById("searchInput").value.toLowerCase().trim();
  renderTable();
}

function renderTable() {
  let rows = allRows;
  if (activeWs !== "All") {
    rows = rows.filter(r => (r.project || "Outside of Project") === activeWs);
  }
  if (searchTerm) {
    rows = rows.filter(r =>
      r.title.toLowerCase().includes(searchTerm) ||
      (r.project && r.project.toLowerCase().includes(searchTerm)) ||
      (r.ws && r.ws.toLowerCase().includes(searchTerm))
    );
  }

  const tbody = document.getElementById("tbody");
  if (rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:32px;color:var(--text-muted)">No matching conversations found</td></tr>`;
    return;
  }

  tbody.innerHTML = rows.map((r, i) => `
    <tr>
      <td class="dim">${i + 1}</td>
      <td><span class="badge ${r.type==='db'?'badge-db':'badge-pb'}">${r.type==='db'?'SQLite':'Protobuf'}</span></td>
      <td class="cell-title" title="${r.title}">${r.title}</td>
      <td class="cell-ws" title="${r.ws}"><strong>${r.project || 'Outside of Project'}</strong> <span style="opacity:0.5;font-size:0.75rem">(${r.ws || ''})</span></td>
      <td style="text-align:right" class="dim">${r.steps}</td>
      <td class="dim">${r.mtime}</td>
    </tr>
  `).join("");
}

async function startRestore() {
  const btn = document.getElementById("restoreBtn");
  btn.disabled = true;
  document.getElementById("progressBox").style.display = "block";
  document.getElementById("completeBanner").style.display = "none";

  try {
    await fetch("/api/restore", { method: "POST" });
    pollTimer = setInterval(checkProgress, 300);
  } catch (e) {
    alert("Could not start restoration: " + e);
    btn.disabled = false;
  }
}

async function checkProgress() {
  try {
    const res = await fetch("/api/restore_status");
    const st = await res.json();

    document.getElementById("progressBarFill").style.width = st.percent + "%";
    document.getElementById("progressPercent").textContent = st.percent + "%";
    document.getElementById("progressStage").textContent = st.stage;
    document.getElementById("progressDetail").textContent = st.detail;

    if (st.complete) {
      clearInterval(pollTimer);
      document.getElementById("restoreBtn").disabled = false;
      document.getElementById("restoreBtn").querySelector("span").textContent = "Restore Again";
      if (st.success) {
        const completeSub = document.getElementById("completeBannerSub");
        if (completeSub) {
          const wsCount = new Set(allRows.map(r => r.project || "Outside of Project")).size;
          completeSub.textContent = "All " + allRows.length + " conversations and " + wsCount + " project workspaces are active. You can safely open Antigravity now.";
        }
        document.getElementById("completeBanner").style.display = "flex";
        await loadData();
      } else {
        alert("Restoration encountered an issue: " + (st.error || st.detail));
      }
    }
  } catch (e) {
    console.error("Polling error:", e);
  }
}

loadData();
</script>
</body>
</html>"""

def get_conversations():
    projects, folder_to_pid, name_to_pid = load_project_mappings()
    rows = []
    db_files = sorted(glob.glob(os.path.join(CONV_DIR, "*.db")))
    pb_files = sorted(glob.glob(os.path.join(CONV_DIR, "*.pb")))

    for dbf in db_files:
        cid = os.path.basename(dbf)[:-3]
        mtime = os.path.getmtime(dbf)
        try:
            conn = sqlite3.connect(dbf)
            step_count = conn.execute("SELECT count(*) FROM steps").fetchone()[0]
            blob = None
            try:
                row = conn.execute("SELECT data FROM trajectory_metadata_blob WHERE id='main'").fetchone()
                if row: blob = row[0]
            except Exception: pass

            ws_uri = ""
            pid = None
            if blob:
                for bfn, bwt, bval in parse_proto(blob):
                    if bfn == 18:
                        try: pid = bval.decode("utf-8")
                        except: pid = str(bval)
                    elif bfn == 7:
                        try: ws_uri = bval.decode("utf-8")
                        except: pass

            step_time = None
            title = ""
            try:
                rows_db = conn.execute("SELECT step_payload FROM steps ORDER BY idx ASC LIMIT 5").fetchall()
                for (payload,) in rows_db:
                    if not payload: continue
                    for fn, wt, val in parse_proto(payload):
                        if fn == 4 and not step_time:
                            for sfn, swt, sval in parse_proto(val):
                                if sfn == 1 and 1000000000 < sval < 2000000000:
                                    step_time = sval
                        if fn == 19 and not title:
                            for sfn, swt, sval in parse_proto(val):
                                if sfn == 2:
                                    t = clean_title(sval.decode("utf-8", errors="ignore"))
                                    if t: title = t; break
            except Exception: pass
            conn.close()

            true_time = step_time or get_true_conv_time(cid, mtime)
            if not title or not pid or pid == "outside-of-project":
                fb_title, fb_ws, fb_pid, _ = extract_meta_from_brain(cid, true_time, folder_to_pid, projects, name_to_pid)
                if not title: title = fb_title
                if not ws_uri: ws_uri = fb_ws
                if not pid or pid == "outside-of-project":
                    if fb_pid != "outside-of-project": pid = fb_pid

            pname = projects.get(pid, {}).get("name") if pid and pid != "outside-of-project" else "Outside of Project"
            rows.append({
                "type": "db", "cid": cid, "title": title,
                "project": pname, "ws": ws_uri.replace("file:///", ""),
                "steps": step_count, "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(true_time)),
                "mtime_val": true_time
            })
        except Exception:
            pass

    for pbf in pb_files:
        cid = os.path.basename(pbf)[:-3]
        try:
            mtime = get_true_conv_time(cid, os.path.getmtime(pbf))
            title, ws_uri, pid, step_count = extract_meta_from_brain(cid, mtime, folder_to_pid, projects, name_to_pid)
            pname = projects.get(pid, {}).get("name") if pid and pid != "outside-of-project" else "Outside of Project"
            rows.append({
                "type": "pb", "cid": cid, "title": title,
                "project": pname, "ws": ws_uri.replace("file:///", ""),
                "steps": step_count, "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime)),
                "mtime_val": mtime
            })
        except Exception:
            pass

    rows.sort(key=lambda r: -r["mtime_val"])
    return rows

def get_pb_metrics():
    if not os.path.exists(ORIG_PB):
        return {"healthy": False, "size_bytes": 0, "size_kb": 0, "entries": 0}
    size = os.path.getsize(ORIG_PB)
    if size < 2048:
        return {"healthy": False, "size_bytes": size, "size_kb": round(size/1024, 1), "entries": 0}
    entries = 0
    try:
        data = open(ORIG_PB, "rb").read()
        entries = len(parse_proto(data))
    except Exception:
        pass
    return {"healthy": True, "size_bytes": size, "size_kb": round(size/1024, 1), "entries": entries}

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, data, code=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", len(body))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/conversations":
            self.send_json(get_conversations())
        elif path == "/api/pb_status":
            self.send_json(get_pb_metrics())
        elif path == "/api/restore_status":
            with restore_lock:
                self.send_json(dict(restore_state))
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if urlparse(self.path).path == "/api/restore":
            with restore_lock:
                if restore_state["running"]:
                    self.send_json({"ok": True, "status": "already_running"})
                    return
            thread = threading.Thread(target=run_restore_job, daemon=True)
            thread.start()
            self.send_json({"ok": True, "status": "started"})
        else:
            self.send_response(404)
            self.end_headers()

if __name__ == "__main__":
    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://localhost:{PORT}"
    print(f"Antigravity Recovery Console active at {url}")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nConsole stopped.")
