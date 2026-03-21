# rMoney — Frontend

Vue 3 + TypeScript + Vite + Tauri v2 desktop app.

This is the frontend component of rMoney. It connects to the rMoney backend
(FastAPI + SQLite) over HTTP and renders as a native desktop window via Tauri.

---

## Development

Start from the project root using `start.bat` (recommended), or manually:

```powershell
npm install
npm run dev          # browser-only dev server at http://localhost:5173
npm run tauri dev    # native Tauri window (requires backend running)
npm run build        # production Vite + vue-tsc build
npm run tauri build  # native installer
```

> The first `npm run tauri dev` compiles the Tauri Rust shell — this takes several minutes.
> Subsequent runs use the cached build and start in seconds.

---

## First-run wizard

On first launch (empty database), the app automatically redirects to the
**First-Run Wizard** (`/wizard`). The wizard collects:

- Language and date format
- Base currency
- Network access mode (localhost-only vs. LAN)

After completion the wizard can be re-run from **Settings → Re-run setup wizard**.

---

## Stack

| Layer | Technology |
|---|---|
| Framework | Vue 3 (`<script setup>` SFCs) |
| Build tool | Vite 8 |
| Language | TypeScript (strict) |
| Native shell | Tauri v2 |
| Styling | Tailwind CSS v4 |
| Routing | Vue Router 4 |
| State | Pinia |
| Data fetching | TanStack Query (Vue) |
| Icons | lucide-vue-next |
| UI primitives | radix-vue / shadcn-vue |

## IDE setup

Use the **Vue - Official** (Volar) extension for Vue 3 + TypeScript support.
Disable **Vetur** if installed — it is designed for Vue 2 and conflicts with Volar.
