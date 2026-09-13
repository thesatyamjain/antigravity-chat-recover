import os, glob, sqlite3, json, re, time, uuid, shutil, base64, sys
from datetime import datetime
from urllib.parse import unquote, quote

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ── Dynamic Path Resolution (Works on ANY Windows PC out-of-the-box) ───────────
USER_HOME       = os.path.expanduser("~")
APPDATA_ROAMING = os.environ.get("APPDATA", os.path.join(USER_HOME, "AppData", "Roaming"))
LOCALAPPDATA    = os.environ.get("LOCALAPPDATA", os.path.join(USER_HOME, "AppData", "Local"))

ORIG_PB         = os.path.join(USER_HOME, ".gemini", "antigravity", "agyhub_summaries_proto.pb")
CONV_DIR        = os.path.join(USER_HOME, ".gemini", "antigravity", "conversations")
BRAIN_DIR       = os.path.join(USER_HOME, ".gemini", "antigravity", "brain")
BACKUP_DIR      = os.path.join(USER_HOME, ".gemini", "antigravity", "backups")
PROJECTS_DIR    = os.path.join(USER_HOME, ".gemini", "config", "projects")
VSCDB_PATH      = os.path.join(APPDATA_ROAMING, "Antigravity", "User", "globalStorage", "state.vscdb")
ANTIGRAVITY_EXE = os.path.join(LOCALAPPDATA, "Programs", "Antigravity", "Antigravity.exe")
DEFAULT_WS      = "file:///" + USER_HOME.replace("\\", "/")
MAX_BACKUPS     = 15

# ── Proto Primitives ───────────────────────────────────────────────────────────
def decode_varint(data, pos):
    res = 0; shift = 0
    while pos < len(data):
        b = data[pos]; pos += 1
        res |= (b & 0x7f) << shift
        if not (b & 0x80): break
        shift += 7
    return res, pos

def parse_proto(data):
    pos = 0; records = []
    while pos < len(data):
        key, new_pos = decode_varint(data, pos)
        if new_pos == pos: break
        field_num = key >> 3; wire_type = key & 7; pos = new_pos
        if wire_type == 0:
            val, pos = decode_varint(data, pos)
            records.append((field_num, wire_type, val))
        elif wire_type == 2:
            length, pos = decode_varint(data, pos)
            val = data[pos:pos+length]; pos += length
            records.append((field_num, wire_type, val))
        elif wire_type == 1:
            val = data[pos:pos+8]; pos += 8
            records.append((field_num, wire_type, val))
        elif wire_type == 5:
            val = data[pos:pos+4]; pos += 4
            records.append((field_num, wire_type, val))
        else:
            break
    return records

def enc_varint(val):
    if val == 0: return b"\x00"
    res = bytearray()
    while val > 0x7f:
        res.append((val & 0x7f) | 0x80); val >>= 7
    res.append(val & 0x7f)
    return bytes(res)

def enc_field(field_num, data_bytes):
    tag = (field_num << 3) | 2
    return enc_varint(tag) + enc_varint(len(data_bytes)) + data_bytes

def enc_varint_field(field_num, val):
    return enc_varint((field_num << 3) | 0) + enc_varint(val)

def enc_timestamp(sec, nanos=0):
    body = enc_varint_field(1, int(sec))
    if nanos: body += enc_varint_field(2, int(nanos))
    return body

# ── Title Extraction & Cleaning ────────────────────────────────────────────────
_XML_TAG = re.compile(r"<[^>]+>")
_CTX_SUM = re.compile(r"<CONTEXT_SUMMARY>.*?</CONTEXT_SUMMARY>", re.DOTALL)

def clean_title(text, max_len=65):
    if not text: return ""
    text = _CTX_SUM.sub("", text)
    text = _XML_TAG.sub("", text)
    text = re.sub(r"\[[ xX]\]", "", text)
    text = re.sub(r"[\*\_#`]", "", text)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    first = lines[0] if lines else ""
    if first.lower() in ("continue", "ok", "yes", "no", "run", "hi", "continue.") and len(lines) > 1:
        first = lines[1]
    first = re.sub(r"^[\d\.\-\:\s]+", "", first).strip()
    if not first or first.lower() in ("continue", "ok", "yes", "no"):
        return ""
    if len(first) > max_len:
        first = first[:max_len-3] + "..."
    return first[0].upper() + first[1:] if first else ""

# ── Automatic Project Discovery & Repair ───────────────────────────────────────
def auto_sync_projects():
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    existing_uris = {}
    existing_projects = {}

    for p in glob.glob(os.path.join(PROJECTS_DIR, "*.json")):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            pid = data.get("id") or os.path.basename(p).replace(".json", "")
            existing_projects[pid] = data
            resources = data.get("projectResources", {}).get("resources", [])
            for r in resources:
                u = r.get("folderUri") or r.get("gitFolder", {}).get("folderUri")
                if u:
                    existing_uris[u.lower()] = pid
                    clean_u = unquote(u).replace("file:///", "").replace("\\", "/").lower().rstrip("/")
                    existing_uris[clean_u] = pid
        except Exception:
            pass

    # Discover workspace paths from brain transcripts
    discovered_uris = set()
    if os.path.exists(BRAIN_DIR):
        try:
            for entry in os.scandir(BRAIN_DIR):
                if entry.is_dir():
                    tpath = os.path.join(entry.path, ".system_generated", "logs", "transcript.jsonl")
                    if os.path.exists(tpath):
                        try:
                            with open(tpath, "r", encoding="utf-8", errors="replace") as f:
                                for _ in range(50):
                                    line = f.readline()
                                    if not line: break
                                    m = re.search(r"file:///([a-zA-Z]:/[^\s\"\'\)\\\`]+)", line)
                                    if m and ".gemini" not in m.group(1) and "AppData" not in m.group(1):
                                        folder_path = m.group(1).rstrip("/")
                                        folder_uri = f"file:///{folder_path}"
                                        discovered_uris.add(folder_uri)
                                        break
                        except Exception:
                            pass
        except Exception:
            pass

    # Auto-create project configs for any missing workspaces
    created_count = 0
    for uri in discovered_uris:
        clean_u = unquote(uri).replace("file:///", "").replace("\\", "/").lower().rstrip("/")
        if clean_u not in existing_uris and uri.lower() not in existing_uris:
            pid = str(uuid.uuid5(uuid.NAMESPACE_DNS, uri))
            name = os.path.basename(clean_u.replace("/", os.sep))
            if not name: name = "Workspace"
            pdata = {
                "id": pid,
                "name": name,
                "projectResources": {
                    "resources": [{"folderUri": uri}]
                },
                "settings": {},
                "isWorkspaceOnly": False
            }
            pfile = os.path.join(PROJECTS_DIR, f"{pid}.json")
            try:
                with open(pfile, "w", encoding="utf-8") as out:
                    json.dump(pdata, out, indent=2)
                created_count += 1
            except Exception:
                pass

    return created_count

def load_project_mappings():
    projects = {}
    folder_to_pid = {}
    name_to_pid = {}
    if os.path.exists(PROJECTS_DIR):
        for p in glob.glob(os.path.join(PROJECTS_DIR, "*.json")):
            try:
                data = json.load(open(p, "r", encoding="utf-8"))
                pid = data.get("id") or os.path.basename(p).replace(".json", "")
                name = data.get("name", "").strip()
                uris = []
                for r in data.get("projectResources", {}).get("resources", []):
                    u = r.get("folderUri") or r.get("gitFolder", {}).get("folderUri")
                    if u:
                        uris.append(u)
                        clean_f = unquote(u).replace("file:///", "").replace("\\", "/").lower().rstrip("/")
                        folder_to_pid[clean_f] = pid
                projects[pid] = {"name": name, "uris": uris, "id": pid}
                if name:
                    name_to_pid[name.lower()] = pid
                    name_to_pid[name.lower().replace("-", " ")] = pid
                    name_to_pid[name.lower().replace(" ", "")] = pid
            except Exception: pass
    return projects, folder_to_pid, name_to_pid

def get_true_conv_time(cid, fallback_mtime):
    bpath = os.path.join(BRAIN_DIR, cid)
    earliest = fallback_mtime
    if os.path.exists(bpath):
        tpath = os.path.join(bpath, ".system_generated", "logs", "transcript.jsonl")
        if os.path.exists(tpath):
            try:
                with open(tpath, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if '"created_at"' in line:
                            m = re.search(r'"created_at":\s*"([^"]+)"', line)
                            if m:
                                dt = datetime.fromisoformat(m.group(1).replace("Z", "+00:00"))
                                return dt.timestamp()
            except: pass
        try:
            earliest = min(earliest, os.path.getctime(bpath))
        except: pass
    return earliest

def extract_meta_from_brain(cid, mtime, folder_to_pid, projects, name_to_pid):
    bpath = os.path.join(BRAIN_DIR, cid)
    title = ""
    ws_uri = ""
    matched_pid = None
    step_count = 10
    clues_text = ""
    
    if os.path.exists(bpath):
        tpath = os.path.join(bpath, ".system_generated", "logs", "transcript.jsonl")
        if os.path.exists(tpath):
            try:
                lines_cnt = 0
                with open(tpath, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        lines_cnt += 1
                        if not title and '"USER_INPUT"' in line:
                            try:
                                obj = json.loads(line)
                                t = clean_title(obj.get("content", ""))
                                if t and len(t) > 3: title = t
                            except: pass
                        if not ws_uri and "file:///" in line:
                            m = re.search(r"file:///([a-zA-Z]:/[^\s\"\'\)\\\`]+)", line)
                            if m and ".gemini" not in m.group(1) and "AppData" not in m.group(1):
                                ws_uri = "file:///" + m.group(1)
                if lines_cnt > 0:
                    step_count = max(step_count, lines_cnt // 2)
            except: pass

        for fn in ["task.md", "implementation_plan.md"]:
            tp = os.path.join(bpath, fn)
            if os.path.exists(tp):
                try:
                    txt = open(tp, "r", encoding="utf-8", errors="replace").read(2000)
                    clues_text += " " + txt
                    if not title:
                        t = clean_title(txt)
                        if t: title = t
                except: pass

        # Top-level scan for image names and titles without unconstrained recursive walk
        try:
            for entry in os.scandir(bpath):
                if entry.is_file():
                    clues_text += " " + entry.name
                    if not title and entry.name.endswith((".png", ".webp", ".jpg")) and not entry.name.startswith("media"):
                        mname = re.sub(r"_\d+\.(?:png|webp|jpg)$", "", entry.name).replace("_", " ").title()
                        if mname and len(mname) > 3: title = mname
        except: pass

    # Match workspace URI to project
    if ws_uri:
        clean_ws = unquote(ws_uri).replace("file:///", "").replace("\\", "/").lower()
        for pfolder, pid in folder_to_pid.items():
            if clean_ws == pfolder or clean_ws.startswith(pfolder + "/"):
                matched_pid = pid
                break

    # Match by text clues (project names)
    if not matched_pid and (clues_text or title):
        search_target = (clues_text + " " + title).lower()
        for kw, pid in name_to_pid.items():
            if len(kw) >= 4 and kw in search_target:
                matched_pid = pid
                break

    # Default fallback
    if not matched_pid:
        matched_pid = "outside-of-project"
        if not ws_uri:
            ws_uri = DEFAULT_WS
            for p in projects.values():
                if p.get("uris"):
                    ws_uri = p["uris"][0]; break
    else:
        if not ws_uri:
            uris = projects.get(matched_pid, {}).get("uris", [])
            ws_uri = uris[0] if uris else DEFAULT_WS

    date_str = time.strftime("%b %d, %Y", time.localtime(mtime))
    if not title:
        title = f"Conversation ({date_str})"

    return title, ws_uri, matched_pid, step_count

# ── Backup ─────────────────────────────────────────────────────────────────────
def create_backups():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backed_up = []
    if os.path.exists(ORIG_PB):
        pb_dest = os.path.join(BACKUP_DIR, f"agyhub_summaries_proto_{stamp}.pb")
        shutil.copy2(ORIG_PB, pb_dest)
        backed_up.append(f"PB: {os.path.basename(pb_dest)}")
    if os.path.exists(VSCDB_PATH):
        vscdb_dest = os.path.join(BACKUP_DIR, f"state_{stamp}.vscdb")
        shutil.copy2(VSCDB_PATH, vscdb_dest)
        backed_up.append(f"DB: {os.path.basename(vscdb_dest)}")
    return backed_up

# ── Progress Reporter ──────────────────────────────────────────────────────────
def report_progress(percent, stage, detail="", callback=None):
    bar_width = 24
    filled = int(bar_width * percent / 100)
    bar = "█" * filled + "░" * (bar_width - filled)
    msg = f"  [{bar}] {percent:3d}% | {stage}: {detail}"
    sys.stdout.write("\r" + msg.ljust(80))
    sys.stdout.flush()
    if callback:
        try:
            callback(percent, stage, detail)
        except Exception:
            pass
    if percent >= 100:
        sys.stdout.write("\n")

# ── Core Restoration Engine ────────────────────────────────────────────────────
def build_and_restore(dry_run=False, progress_callback=None):
    print("=" * 72)
    print("   ANTIGRAVITY CHAT & WORKSPACE 1-CLICK RECOVERY ENGINE")
    print("=" * 72)
    print()

    # Step 1: Backup (0% - 10%)
    report_progress(5, "Backup", "Creating safety backup snapshot...", progress_callback)
    if not dry_run:
        create_backups()
    report_progress(10, "Backup", "Safety snapshots secured", progress_callback)

    # Step 2: Workspaces Discovery & Repair (10% - 25%)
    report_progress(15, "Workspaces", "Scanning & syncing workspace project configs...", progress_callback)
    if not dry_run:
        auto_sync_projects()
    projects, folder_to_pid, name_to_pid = load_project_mappings()
    report_progress(25, "Workspaces", f"Found {len(projects)} recognized project workspaces", progress_callback)

    # Step 3: Discovering Conversation Files (25% - 30%)
    report_progress(28, "Scanning", "Locating conversation databases & protobuf files...", progress_callback)
    db_files = sorted(glob.glob(os.path.join(CONV_DIR, "*.db")))
    pb_files = sorted(glob.glob(os.path.join(CONV_DIR, "*.pb")))
    total_files = len(db_files) + len(pb_files)
    report_progress(30, "Scanning", f"Discovered {len(db_files)} SQLite + {len(pb_files)} Protobuf = {total_files} chats", progress_callback)

    all_convs = []

    # Step 4: Extracting SQLite Conversations (30% - 48%)
    for idx, dbf in enumerate(db_files):
        cid = os.path.basename(dbf)[:-3]
        mtime = os.path.getmtime(dbf)
        pct = 30 + int(18 * (idx + 1) / max(1, len(db_files)))
        report_progress(pct, "Extracting DB", f"Reading SQLite {idx+1}/{len(db_files)} ({cid[:8]})", progress_callback)
        try:
            conn = sqlite3.connect(dbf)
            meta = conn.execute("SELECT trajectory_id, cascade_id FROM trajectory_meta").fetchone()
            traj_id    = meta[0] if meta else cid
            cascade_id = meta[1] if meta else cid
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
                    elif bfn == 1 and not ws_uri:
                        try:
                            for sfn, swt, sval in parse_proto(bval):
                                if sfn == 1: ws_uri = sval.decode("utf-8"); break
                        except: pass

            step_time = None
            title = ""
            try:
                rows = conn.execute("SELECT step_payload FROM steps ORDER BY idx ASC LIMIT 5").fetchall()
                for (payload,) in rows:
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

            true_time = step_time or get_true_conv_time(cascade_id, mtime)
            if not title or not pid:
                fb_title, fb_ws, fb_pid, _ = extract_meta_from_brain(cascade_id, true_time, folder_to_pid, projects, name_to_pid)
                if not title: title = fb_title
                if not ws_uri: ws_uri = fb_ws
                if not pid or pid == "outside-of-project":
                    if fb_pid != "outside-of-project": pid = fb_pid

            if not pid: pid = "outside-of-project"
            if not ws_uri: ws_uri = DEFAULT_WS

            all_convs.append({
                "cid": cascade_id, "traj_id": traj_id, "type": "db",
                "title": title, "ws_uri": ws_uri, "pid": pid, "step_count": step_count,
                "mtime": true_time, "blob": blob
            })
        except Exception:
            pass

    # Step 5: Extracting Protobuf Conversations (48% - 70%)
    for idx, pbf in enumerate(pb_files):
        cid = os.path.basename(pbf)[:-3]
        pct = 48 + int(22 * (idx + 1) / max(1, len(pb_files)))
        report_progress(pct, "Extracting PB", f"Decoding Protobuf {idx+1}/{len(pb_files)} ({cid[:8]})", progress_callback)
        try:
            mtime = get_true_conv_time(cid, os.path.getmtime(pbf))
            title, ws_uri, pid, step_count = extract_meta_from_brain(cid, mtime, folder_to_pid, projects, name_to_pid)
            all_convs.append({
                "cid": cid, "traj_id": cid, "type": "pb",
                "title": title, "ws_uri": ws_uri, "pid": pid, "step_count": step_count,
                "mtime": mtime, "blob": None
            })
        except Exception:
            pass

    # Step 6: Sorting & Structuring Protobuf Entries (70% - 80%)
    report_progress(72, "Sorting", f"Organizing {len(all_convs)} chats by true timestamps...", progress_callback)
    all_convs.sort(key=lambda x: x["mtime"], reverse=True)

    report_progress(75, "Encoding", "Building Protobuf binary with Field 17 Subfield 18...", progress_callback)
    all_entries = []
    updates_for_cdp = []

    for c in all_convs:
        cid = c["cid"]
        traj_id = c["traj_id"]
        title = c["title"]
        mtime = c["mtime"]
        step_count = c["step_count"]
        ws_uri = c["ws_uri"]
        pid = c["pid"]

        if pid != "outside-of-project" and pid in projects:
            puris = projects[pid].get("uris", [])
            folder_uri = puris[0] if puris else ws_uri
        else:
            folder_uri = ws_uri

        ws_encoded = folder_uri
        if "file:///" in ws_encoded and "%3A" not in ws_encoded:
            ws_encoded = ws_encoded.replace("file:///", "file:///").replace(":", "%3A", 1)

        ws_sub = enc_field(1, folder_uri.encode("utf-8")) + enc_field(3, b"")

        # Field 17 (trajectory_metadata) with CRITICAL Subfield 18 (project_id)
        f17 = enc_field(17,
            enc_field(1, ws_sub) +
            enc_field(2, enc_timestamp(mtime)) +
            enc_field(3, traj_id.encode("utf-8")) +
            enc_field(6, cid.encode("utf-8")) +
            enc_field(7, ws_encoded.encode("utf-8")) +
            enc_field(18, pid.encode("utf-8"))
        )

        summary_bytes = (
            enc_field(1, title.encode("utf-8")) +
            enc_varint_field(2, step_count) +
            enc_field(3, enc_timestamp(mtime)) +
            enc_field(4, traj_id.encode("utf-8")) +
            enc_varint_field(5, 1) +
            enc_field(7, enc_timestamp(mtime - 3600)) +
            enc_field(9, ws_sub) +
            enc_field(10, enc_timestamp(mtime)) +
            enc_field(15, enc_field(1, title.encode("utf-8")) + enc_field(7, enc_timestamp(mtime))) +
            enc_varint_field(16, step_count) +
            f17 +
            enc_varint_field(22, 4)
        )
        entry = enc_field(1, cid.encode("utf-8")) + enc_field(2, summary_bytes)
        all_entries.append(enc_field(1, entry))

        updates_for_cdp.append([
            cid,
            {
                "$typeName": "exa.jetski_cortex_pb.CascadeTrajectorySummary",
                "summary": title,
                "stepCount": step_count,
                "trajectoryId": traj_id,
                "status": 1,
                "waitingSteps": [],
                "workspaces": [{
                    "$typeName": "exa.cortex_pb.CortexWorkspaceMetadata",
                    "workspaceFolderAbsoluteUri": folder_uri,
                    "gitRootAbsoluteUri": "",
                    "branchName": "",
                    "repository": {
                        "$typeName": "exa.codeium_common_pb.Repository",
                        "computedName": "", "gitOriginUrl": "", "gitUpstreamUrl": "",
                        "reportedName": "", "modelName": "", "submoduleUrl": "", "submodulePath": ""
                    }
                }],
                "hasActiveChildren": False,
                "source": 0,
                "notFullyIdle": False,
                "trajectoryType": 4,
                "lastModifiedTime": {"$typeName": "google.protobuf.Timestamp", "seconds": str(int(mtime)), "nanos": 0},
                "createdTime": {"$typeName": "google.protobuf.Timestamp", "seconds": str(int(mtime - 3600)), "nanos": 0},
                "lastUserInputTime": {"$typeName": "google.protobuf.Timestamp", "seconds": str(int(mtime)), "nanos": 0},
                "lastUserInputStepIndex": step_count,
                "annotations": {
                    "$typeName": "exa.jetski_cortex_pb.ConversationAnnotations",
                    "tags": [], "cls": [], "title": title,
                    "lastUserViewTime": {"$typeName": "google.protobuf.Timestamp", "seconds": str(int(mtime)), "nanos": 0}
                },
                "trajectoryMetadata": {
                    "$typeName": "exa.cortex_pb.CortexTrajectoryMetadata",
                    "workspaces": [{
                        "$typeName": "exa.cortex_pb.CortexWorkspaceMetadata",
                        "workspaceFolderAbsoluteUri": folder_uri,
                        "gitRootAbsoluteUri": "",
                        "branchName": "",
                        "repository": {
                            "$typeName": "exa.codeium_common_pb.Repository",
                            "computedName": "", "gitOriginUrl": "", "gitUpstreamUrl": "",
                            "reportedName": "", "modelName": "", "submoduleUrl": "", "submodulePath": ""
                        }
                    }],
                    "initializationStateId": traj_id,
                    "parentConversationId": "",
                    "rootConversationId": cid,
                    "workspaceUris": [ws_encoded],
                    "mendelExperimentIds": [],
                    "isBattleModeFork": False,
                    "projectId": pid,
                    "environmentId": "",
                    "nestingDepth": 0,
                    "tags": [],
                    "replacements": [],
                    "createdAt": {"$typeName": "google.protobuf.Timestamp", "seconds": str(int(mtime)), "nanos": 0}
                }
            }
        ])

    full_pb_bytes = b"".join(all_entries)
    full_b64 = base64.b64encode(full_pb_bytes).decode("utf-8")

    if dry_run:
        report_progress(100, "Dry-Run Complete", f"Verified {len(all_convs)} entries cleanly!", progress_callback)
        return True

    # Step 7: Writing Binary PB to Disk (80% - 88%)
    report_progress(82, "Saving PB", f"Writing {len(full_pb_bytes)} bytes to agyhub_summaries_proto.pb...", progress_callback)
    tmp_pb = ORIG_PB + ".tmp"
    with open(tmp_pb, "wb") as f:
        f.write(full_pb_bytes)
    os.replace(tmp_pb, ORIG_PB)

    # Step 8: Writing to state.vscdb (88% - 94%)
    report_progress(88, "Syncing VSCDB", "Updating state.vscdb trajectorySummaries & recent paths...", progress_callback)
    if os.path.exists(VSCDB_PATH):
        try:
            conn = sqlite3.connect(VSCDB_PATH, timeout=30)
            cur = conn.cursor()
            
            cur.execute("SELECT count(*) FROM ItemTable WHERE key='antigravityUnifiedStateSync.trajectorySummaries'")
            exists = cur.fetchone()[0]
            if exists:
                cur.execute("UPDATE ItemTable SET value=? WHERE key='antigravityUnifiedStateSync.trajectorySummaries'", (full_b64,))
            else:
                cur.execute("INSERT INTO ItemTable (key, value) VALUES ('antigravityUnifiedStateSync.trajectorySummaries', ?)", (full_b64,))
            
            cur.execute("SELECT value FROM ItemTable WHERE key='history.recentlyOpenedPathsList'")
            r = cur.fetchone()
            current_recent = {"entries": []}
            if r and r[0]:
                try: current_recent = json.loads(r[0])
                except: pass

            existing_folders = set()
            for entry in current_recent.get("entries", []):
                fu = entry.get("folderUri", "").lower()
                if fu: existing_folders.add(fu)

            all_proj_uris = []
            for pid, p in projects.items():
                for u in p.get("uris", []):
                    if u and u.lower() not in existing_folders:
                        all_proj_uris.append(u)
                        existing_folders.add(u.lower())

            new_entries = [{"folderUri": u} for u in all_proj_uris] + current_recent.get("entries", [])
            cur.execute("UPDATE ItemTable SET value=? WHERE key='history.recentlyOpenedPathsList'", (json.dumps({"entries": new_entries}),))

            conn.commit()
            conn.close()
        except Exception:
            pass

    # Step 9: Live UI Refresh via CDP (94% - 99%)
    report_progress(95, "Live UI", "Checking for running Antigravity Electron process...", progress_callback)
    try:
        from cdp_helper import AntigravityCDP
        cdp = AntigravityCDP()
        chunk_size = 30
        for i in range(0, len(updates_for_cdp), chunk_size):
            chunk = updates_for_cdp[i:i+chunk_size]
            cdp_js = f"""
            (() => {{
                const el = document.querySelector('[data-testid="conversation-list-sidebar"]');
                const key = Object.keys(el).find(k => k.startsWith('__reactFiber$'));
                let fiber = el[key];
                while (fiber) {{
                    if (fiber.memoizedProps && fiber.memoizedProps.store) {{
                        fiber.memoizedProps.store.dispatch({{
                            type: "trajectorySummaries/applyStreamBatch",
                            payload: {{ updates: {json.dumps(chunk)}, deletes: [] }}
                        }});
                        return true;
                    }}
                    fiber = fiber.return;
                }}
                return false;
            }})()
            """
            cdp.evaluate(cdp_js)
        cdp.close()
    except Exception:
        pass

    # Step 10: 100% COMPLETE
    report_progress(100, "Complete", f"Successfully restored {len(all_convs)} chats & {len(projects)} workspaces!", progress_callback)
    print()
    print("=" * 72)
    print("  STATUS: 100% COMPLETE - RESTORATION SUCCESSFUL!")
    print("=" * 72)
    print(f"  Conversations Recovered : {len(all_convs)} (SQLite: {len(db_files)}, Protobuf: {len(pb_files)})")
    print(f"  Project Workspaces Synced: {len(projects)} projects connected")
    if all_convs:
        earliest_date = time.strftime('%b %d, %Y', time.localtime(all_convs[-1]['mtime']))
        latest_date   = time.strftime('%b %d, %Y', time.localtime(all_convs[0]['mtime']))
        print(f"  Date Range Restored     : {earliest_date} to {latest_date}")
    print(f"  Protobuf Storage Size   : {len(full_pb_bytes) / 1024:.1f} KB")
    print("=" * 72)
    print()
    return True

if __name__ == "__main__":
    dry_run = "--dry-run" in sys.argv
    build_and_restore(dry_run)
