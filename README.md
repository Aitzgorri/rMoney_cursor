# rMoney

A local-first personal finance tracking app.

**Source:** [github.com/Aitzgorri/rMoney_cursor](https://github.com/Aitzgorri/rMoney_cursor)

The backend runs as a standalone Python executable — no server, no subscription, no cloud required.
The frontend is a native desktop app built with Vue 3 and Tauri v2.

---

## Documentation

- [Project Goal](docs/project%20goal.md) — what the app does and why
- [Architecture](docs/architecture.md) — technical decisions, stack, folder structure
- [Implementation Guide](docs/implementation.md) — step-by-step build plan with status tracking

---

## Running the app (development)

### Quickest option — start.bat

From the project root (Windows only):

```bat
start.bat            # backend from source (uvicorn) + Tauri dev window
start.bat --exe      # backend from packaged dist\rMoney-backend.exe + Tauri dev window
```

This opens the backend and frontend in separate console windows.
On **first launch** the app will show the **First-Run Wizard** to configure your locale,
base currency, and network access mode before reaching the dashboard.

> **Note:** The first `npm run tauri dev` triggers a full Rust compilation that can take
> several minutes. Subsequent starts are much faster.

### Manual steps

**Backend:**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

API docs: `http://127.0.0.1:8000/docs`

**Frontend** (in a second terminal):

```powershell
cd frontends/app-full
npm install
npm run tauri dev   # native window — requires backend running
```

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.14+ | Backend runtime |
| Node.js | 20 LTS+ | Frontend tooling |
| Rust (rustup) | 1.77+ | Tauri native compilation |
| Git | 2.x+ | Version control |

See [Implementation Guide — Prerequisites](docs/implementation.md#prerequisites--developer-machine-setup) for full setup instructions.

---

## Building for distribution

**Backend executable:**

```powershell
cd backend
.venv\Scripts\pyinstaller ..\packaging\backend.spec --distpath ..\dist
```

**Frontend installer:**

```powershell
cd frontends/app-full
npm run tauri build
```
