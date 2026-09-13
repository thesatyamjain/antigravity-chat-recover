# Contributing to Antigravity Chat Recover

Thank you for your interest in improving Antigravity Chat Recover! We welcome contributions from the community to help developers everywhere protect their conversation history and project configurations.

---

## Guiding Principles

1. **Zero External Dependencies**:
   This project strictly uses the standard library of Python 3.10+ (`sqlite3`, `http.server`, `urllib`, `json`, `subprocess`, `uuid`). Do NOT introduce dependencies that require `pip install` or external package managers.
2. **Universal Compatibility**:
   Never hardcode user-specific paths (e.g. `C:\Users\username`). Always use dynamic environment lookups (`os.path.expanduser("~")`, `%APPDATA%`, `%LOCALAPPDATA%`).
3. **Safety First**:
   All operations that modify index files must take automatic timestamped backups before applying changes.
4. **Clean Design**:
   The web dashboard follows high-contrast, clean dark typography without relying on emojis or bloated frontend frameworks.

---

## Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/<your-username>/antigravity-chat-recover.git
   cd antigravity-chat-recover
   ```

2. Verify that Python is accessible:
   ```bash
   python --version
   # or
   py --version
   ```

3. Run a dry-run test:
   ```bash
   python restore_engine.py --dry-run
   ```

4. Launch the local development dashboard:
   ```bash
   python dashboard.py
   ```

---

## Submitting Pull Requests

1. Fork the repo and create your branch from `main`:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Commit your changes with clear, descriptive commit messages.
3. Test thoroughly using `--dry-run` and live verification.
4. Open a pull request against the `main` branch with the provided PR template.
