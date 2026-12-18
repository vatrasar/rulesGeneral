---
trigger: always_on

---
**Important Note on Project Root:**
The actual project is located inside a folder named `project`. For the AI agent, the "root" folder is located "above" the `project` folder itself.

## Local Config & Data Directories (`config/` and `data/`)

- **`config/` (Local Configuration & Secrets):** Store local configuration files, API keys, tokens, and credentials in `config/` inside `project/`. Never hardcode secrets or commit them to tracked source folders.
- **`data/` (Local Data & Runtime State):** Store local databases, caches, knowledge files, and agent-generated runtime data in `data/` inside `project/` instead of scattering them across source folders.
- **Gitignore Policy:** Keep the contents of both directories ignored in `project/.gitignore` while preserving the empty folders via `.gitkeep` (`config/*`, `!config/.gitkeep`, `data/*`, `!data/.gitkeep`).
