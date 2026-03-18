# rMoney

A local-first personal finance and investment tracking app.

The backend runs as a standalone executable (no server, no subscription, no cloud required).
The frontend is a native installable desktop app built with Vue 3 and Tauri.

---

## Documentation

- [Project Goal](docs/project%20goal.md) — what the app does and why
- [Architecture](docs/architecture.md) — technical decisions, stack, folder structure
- [Implementation Guide](docs/implementation.md) — step-by-step build plan with status tracking

---

## Quick Start (development)

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

API docs available at `http://localhost:8000/docs`

### Frontend

```powershell
cd frontends/app-full
npm install
npm run dev        # browser dev server at http://localhost:5173
npm run tauri dev  # native window (requires backend running)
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
