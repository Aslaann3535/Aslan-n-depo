# PixelForge 0.1

AI-assisted game creation studio for Windows (developed and tested headless on Linux).
Version 0.1 is the foundation milestone: projects, settings, AI provider management.

## What works in 0.1

| Area | Status |
|------|--------|
| Main window, dark theme, sidebar with all 10 sections | working |
| Dashboard: project count, project list, create / remove / open folder | working |
| Project persistence (SQLite + a folder with `project.json` per project) | working |
| Settings (Ollama URL, request timeout), persisted in SQLite | working |
| AI Manager: Ollama connection test, model list, default model | working |
| AI Manager: OpenAI-compatible cloud providers, key in OS vault, connection test | working (tested against a local fake server only; not against a real cloud service) |
| Task routing (per-generator provider choice) | saved and resolvable via `AIManager.route()`; no generator uses it yet |
| Character Studio, World Builder, Asset Forge, Story Forge, Enemy Forge, Asset Library, Engine Export | **not implemented**: pages say so and contain no controls |
| Godot / Unity / Unreal export, plugin system | **not implemented** (empty packages reserved) |

No direct engine integration exists or is claimed.

## Install (Windows)

```powershell
py -3.10 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pixelforge
```

Optional: install [Ollama](https://ollama.com), run `ollama pull llama3`, then use
**AI Manager -> Test Connection**.

Data lives in `%APPDATA%\PixelForge` (override with the `PIXELFORGE_HOME` environment variable).
API keys are stored in Windows Credential Manager through `keyring`, never in the database.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest        # UI tests run with Qt's offscreen platform
```

## Build an .exe

```powershell
pip install -r requirements-dev.txt
pyinstaller --noconsole --name PixelForge pixelforge\__main__.py
```
(The PyInstaller build has not been run yet; see Known issues.)

## Layout

```
pixelforge/
  core/       app context, settings, paths, errors
  database/   SQLite connection + migrations, repositories
  ai/         provider abstraction, Ollama, cloud, credentials, manager/routing
  generators/ assets/ engines/ plugins/   reserved, not implemented
  ui/         theme, reusable components, main window, pages/
tests/
```

## Known issues

- Not yet run on real Windows, nor against a real Ollama or cloud endpoint (only fake HTTP servers).
- PyInstaller packaging untested.
- Removing a project deletes only its database record; the folder stays on disk.
- Provider connection tests only list models; text generation is not implemented yet.
