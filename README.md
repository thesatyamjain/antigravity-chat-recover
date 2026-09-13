# Antigravity Chat & Workspace Recover (AG-Chat-Recover)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-lightgrey.svg)]()
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20External%20Deps-orange.svg)]()
[![Privacy: 100% Offline](https://img.shields.io/badge/Privacy-100%25%20Offline-success.svg)]()

> **One-click recovery tool for lost Antigravity conversations and missing project workspaces.**  
> Automatically restores full chat history (dating back to 2025) and reconnects your workspaces into the Antigravity sidebar.

---

## The Problem

Have you ever experienced a sudden PC crash, hard restart, power outage, or Antigravity update, only to reopen the app and find that:

1. **Your conversation panel is completely empty** or only shows a couple of recent chats?
2. **Your project workspaces are missing** from the sidebar?
3. You had to manually search your `.gemini/antigravity/brain` folder and reopen chats one-by-one?

### Why this happens
Antigravity buffers active session summaries in memory and flushes them to disk (`agyhub_summaries_proto.pb` and Electron `state.vscdb`) upon clean exit. When Windows crashes or reboots unexpectedly:
- The summary index files get truncated or reset.
- The raw conversation files (`.db` SQLite and `.pb` Protobuf) and brain transcripts still exist on disk in `~/.gemini/antigravity/conversations/` and `~/.gemini/antigravity/brain/`.
- Modern Antigravity groups chats strictly by **Project ID** (`projectId` in Protobuf Field 17 Subfield 18). When project links are broken or missing, the UI silently drops those chats as orphaned.

**AG-Chat-Recover solves this permanently in one click.**

---

## Quick Start (For Beginners)

### Option 1: 1-Click Complete Restore (Recommended)
1. Close Antigravity.
2. Double-click **`1-Click-Restore.bat`**.
3. Watch the progress bar advance from `0%` to `100%`.
4. Antigravity will automatically relaunch with all your conversations and workspaces restored!

---

### Option 2: Visual Recovery Console (Web Dashboard)
1. Double-click **`Open-Dashboard.bat`**.
2. Your browser will automatically open `http://localhost:4999`.
3. Here you can:
   - Browse and search all conversations by keyword, prompt title, or workspace.
   - Filter chats by project.
   - Inspect true creation dates (from 2025 to present) and step counts.
   - Click **Restore All** to watch the real-time percentage progress bar (`0%` to `100%`).

---

## Key Features

- **Universal Compatibility**: Uses dynamic path resolution (`%USERPROFILE%`, `%APPDATA%`) — runs out-of-the-box on any Windows machine.
- **Dual-Storage Recovery**: Reconstructs both SQLite (`.db`) and Protobuf (`.pb`) conversations into Antigravity's Protobuf index (`agyhub_summaries_proto.pb`) and Electron storage (`state.vscdb`).
- **Workspace Auto-Discovery**: Automatically inspects conversation transcripts to detect and regenerate missing project configs in `~/.gemini/config/projects/`.
- **Accurate Historical Timestamps**: Reads true conversation creation times from `transcript.jsonl` rather than misleading file modification dates.
- **Field 17 Subfield 18 Compliant**: Serializes exact project associations so chats render cleanly under their respective project headers in the sidebar.
- **Zero External Dependencies**: 100% pure Python standard library (`sqlite3`, `http.server`, `urllib`, `json`, `uuid`). No `pip install` required.
- **Safety First**: Automatically takes timestamped snapshots in `~/.gemini/antigravity/backups/` before modifying any files.
- **100% Offline & Private**: Runs entirely locally on your PC. No data is sent over the internet.

---

## Project Structure

```text
ag-chat-recover/
│
├── 1-Click-Restore.bat     # One-click CLI launcher with progress indicator
├── Open-Dashboard.bat      # Visual web dashboard launcher
├── restore_engine.py       # Core recovery engine (dynamic paths, auto-sync, protobuf serializer)
├── dashboard.py            # Local HTTP server with real-time percentage tracking
├── cdp_helper.py           # Chrome DevTools Protocol helper for live UI updates
├── README.md               # User guide & technical explanation
└── LICENSE                 # MIT License
```

---

## Requirements

- **Operating System**: Windows 10 / Windows 11
- **Python**: Python 3.10 or newer (Standard installation, available at [python.org](https://www.python.org/downloads/))

---

## Frequently Asked Questions (FAQ)

#### Will this overwrite or delete my code files?
**No.** This tool only repairs Antigravity's metadata indices (`agyhub_summaries_proto.pb`, `state.vscdb`, and `projects/*.json`). It never modifies your source code files or projects.

#### What if I have chats from months or a year ago?
AG-Chat-Recover extracts true creation dates directly from the conversation transcripts in your brain directory. Your oldest chats (dating back to December 2025 and earlier) will be restored in proper chronological order.

#### Where are safety backups stored?
Every time you run a restore, snapshots of your index files are saved in:  
`%USERPROFILE%\.gemini\antigravity\backups\`

---

## License

This project is open-source and licensed under the [MIT License](LICENSE). Feel free to share it with the Antigravity community!
