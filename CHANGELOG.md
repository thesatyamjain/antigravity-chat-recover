# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] - 2026-09-13

### Added
- **1-Click Restore**: Batch script with automatic Python detection, graceful Antigravity termination, and instant relaunch.
- **Web Recovery Console**: Visual dashboard on `http://localhost:4999` with real-time percentage progress gauge (`0%` to `100%`).
- **Protobuf Field 17 Subfield 18 Compliance**: Serializes project UUID and `"outside-of-project"` bindings so all `.pb` conversations render under their respective project headers in the Antigravity sidebar.
- **Dual-Storage Synchronization**: Synchronizes both `agyhub_summaries_proto.pb` (backend) and `state.vscdb` (Electron UI).
- **Automatic Workspace Discovery**: Auto-detects project folders from conversation transcripts and repairs missing project JSON configs in `~/.gemini/config/projects/`.
- **Accurate Historical Timestamps**: Extracts true creation dates from `transcript.jsonl` going back to 2025.
- **Dynamic Path Resolution**: Out-of-the-box support for any Windows user account without hardcoded paths.
- **Zero External Dependencies**: Built 100% with Python's standard library.
- **Automated CI Validation**: GitHub Actions workflow testing Python 3.10 through 3.13.
