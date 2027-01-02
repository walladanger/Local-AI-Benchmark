---
title: AI Benchmark Control Center — Project Summary
date: 2027-01-02
version: 1.0
audience: Engineering Team, Architects, Stakeholders
---

# 1. Executive Summary

The AI Benchmark Control Center is a Windows desktop application for supervising local AI benchmarks, local inference runtimes, GPU telemetry and result reporting on a multi-GPU workstation (two RTX 3090s plus an RTX 4070 display card). The current implementation is **v0.10.0**, a Tauri (Rust) application with a React/TypeScript front end styled in an "Obsidian" dark-glass visual language, driven by Python workers that launch and monitor benchmark processes. A preserved legacy PowerShell/WinForms implementation with a localhost web dashboard lives in `AI-Benchmarks/`. The project is strictly local-first: it never uploads results, never downloads models, and enforces explicit, confirmed GPU selections (including a mandatory opt-in for mixed 3090/4070 shared inference) with thermal and VRAM guards during every supervised run.

# 2. Architecture Overview

![High-Level Architecture](diagrams/high-level-architecture.drawio.png)

The system centers on the desktop application, which you operate entirely through its GUI — no terminal commands are required for setup, benchmarking, export or recovery.

| Concern | Technology | Location |
|---|---|---|
| Desktop shell | Tauri (Rust), WebView2, strict CSP | `desktop/src-tauri/` |
| Front end | React + TypeScript + Vite | `desktop/src/` |
| Benchmark/telemetry engines | Python 3.13 (embedded, official archive) | `desktop/workers/` |
| Tool & runtime registry | `Catalog.json` (16 benchmarks, 14 runtimes) | `desktop/src/Catalog.json`, `AI-Benchmarks/Catalog.json` |
| Results, logs, exports | SQLite + JSONL + PDF/XLSX/CSV under `Data/` | beside the installed app |
| Legacy UI | PowerShell HttpListener web dashboard, `127.0.0.1:8765` | `AI-Benchmarks/` |

External systems are all local: the NVIDIA driver (NVML / `nvidia-smi`) for GPU inventory and telemetry, the `D:\MODELS` GGUF library, inference runtimes (llama.cpp/llama-bench, Ollama, LM Studio, NInfer-3090, ExLlamaV3 + TabbyAPI, KoboldCpp), and benchmark tools (nvbandwidth, gpu-bench, llmservebench, HWiNFO64, OCCT, MLPerf, Procyon and others). The GitHub repository carries source only — never models, binaries or results.

# 3. Processing Pipeline

![Processing Pipeline](diagrams/processing-pipeline.drawio.png)

A supervised benchmark run flows through eight stages:

1. **Tile selection** — you pick a benchmark or runtime tile from the phone-style grid.
2. **Per-app dashboard** — GPU UUID picker, preset (Quick / Diagnostic / Extended / Custom), model browse and prerequisites for that tool.
3. **Preflight checks** — registered executable hash verification, model fingerprinting, free-VRAM checks; mixed-GPU launches require fresh explicit opt-in confirmation; unknown UUIDs fail closed.
4. **Scoped worker launch** — each workload gets a fresh `llama-bench` (or tool) process with `CUDA_VISIBLE_DEVICES` and `CUDA_DEVICE_ORDER` set per child only, never globally.
5. **Measured runs with guards** — prompt sweeps (512 → 32,768), 128-token generation, three repeats, an 82 °C temperature guard and a 3,584 MiB free-VRAM threshold on the 4070.
6. **Placement verification** — NVML/nvidia-smi confirms which cards actually ran the job; unverified placement yields an unverified score that is never ranked.
7. **Result recording** — per-run JSON, `Progress.jsonl` batches, metrics and telemetry written to the local history; PRE/POST experiments are paired.
8. **Reports & comparison** — exports to `Data/exports` (PDF, XLSX, CSV, TXT), PRE/POST graphs and a high-score view restricted to complete, verified runs.

Failure handling is explicit: a failed workload skips larger prompts for that model/configuration, the queue polls (up to 46 times) for VRAM recovery, and failures remain visible in results rather than being zero-filled or hidden.

# 4. Core Components

![Component Relationships](diagrams/component-relationships.drawio.png)

## Front end (`desktop/src/`)

| File | Responsibility |
|---|---|
| `main.tsx` | Application entry and view routing |
| `core.tsx` | App shell, shared state, navigation |
| `Cycle.tsx` | Benchmark cycle queue and execution control |
| `monitor.tsx` | Resource monitor (host graphs, GPU sensors, processes, AI servers) |
| `results.tsx` | Spreadsheet-style results list, graphs, high scores |
| `setup.tsx` | First-run guided setup with styled progress terminal |
| `visual.tsx` | Visual preset gallery |
| `workspace.tsx` | Workspace/model management |
| `theme.js`, `visual.css`, `cycle.css` | Obsidian visual preset system |

## Native shell (`desktop/src-tauri/`)

`main.rs` owns the native window, WebView2 setup and process supervision; `tauri.conf.json` pins version 0.10.0, a strict Content-Security-Policy and the `#0a0b10` base background.

## Python workers (`desktop/workers/`)

| Worker | Responsibility |
|---|---|
| `engine.py`, `suite.py` | Benchmark orchestration and suites |
| `resources.py`, `system_data.py` | NVML telemetry sampling |
| `live_bench.py`, `transfer.py`, `first-run.ps1` | llama-bench driver, setup and transfer |

## Catalog registry (`Catalog.json`)

The catalog is the single registry seed for both implementations: 16 benchmark entries and 14 runtime/provider entries, each with `id`, `name`, `url`, `category` and adapter `stage`. GPU-Z is deliberately excluded. Adapters progress through stages such as "Prototype adapter" (llama-bench) and "Adapter required".

# 5. Data & Contracts

- **Runs** are recorded as per-run JSON under result directories plus `Progress.jsonl` batches, with SQLite history for the results list. Every record links to exact settings, model/version/hash, selected and observed GPU UUIDs, workload, preset, raw output and conditions.
- **Metrics** distinguish prompt/prefill vs generation throughput, TTFT, latency, VRAM, temperature and power; missing values stay blank/N/A — never zero.
- **Exports** produce PDF (Latin-1, abbreviated names), XLSX, CSV and TXT into `Data/exports`; CSV export is formula-injection protected.
- **Logs** are split three ways: launcher diagnostics (`startup.log`, `events.jsonl`), per-application diagnostics (`apps/<tool>/<run-id>/` stdout/stderr/telemetry, 30-day rotation) and results history. Central logs live under `D:\DEBUGGING LOGS\AI Benchmark Control Center` with fallbacks.
- **Presets** save/clone/delete per tool; imported presets never bypass the mixed-GPU confirmation.

# 6. Infrastructure & Deployment

The application ships as a private development build (Windows 11 x64, "Obsidian" edition). Packaging uses `desktop/packaging/stage.py` with a Windows release folder, the official embedded Python 3.13 archive and pinned wheels; the installer is built with NSIS (`packaging/setup.nsi`). Development requires Node.js, Rust and Windows Tauri prerequisites: from `desktop/`, run `npm ci`, then `npm run build`, and `cargo build --release --locked` inside `src-tauri`. Worker tests run with `python -m unittest discover tests`. The default install root is `D:\AI-Benchmarks` (fallback to a local user folder), models stay in `D:\MODELS`, and the uninstaller preserves `Data/`. Executables are unsigned; no models, drivers or firmware are ever installed automatically.

# 7. Extension Patterns

**Add a new benchmark tool**

1. Add an entry to `desktop/src/Catalog.json` (and mirror in `AI-Benchmarks/Catalog.json`) with a stable `id`, upstream `url`, `category: "benchmark"` and an honest `stage`.
2. Implement a typed adapter — allowlisted options and executable paths, no freeform shell — following the llama-bench prototype in `desktop/workers/live_bench.py`.
3. Register the tool in the per-app dashboard scaffold (`desktop/src/Cycle.tsx`) with GPU picker, presets and prerequisites.
4. Record results in the shared per-run JSON schema so they appear in `results.tsx` exports and (if complete and placement-verified) the high-score view.
5. Extend `tests/test_runtime_catalog.py` / `desktop/tests/` coverage for the new entry.

**Add a visual preset** — extend the preset definitions in `desktop/src/visual.tsx` and its CSS in `desktop/src/visual.css`; the gallery in `visual.tsx` picks up new thumbnails automatically.

**Add a worker test** — add a `test_*.py` module under `desktop/tests/`; the suite is discovered with `python -m unittest discover tests`.

# 8. Rules & Anti-Patterns

**Do:**

- Select GPUs by actual UUID; default compute selection is the two 3090s.
- Require explicit opt-in and per-launch confirmation for any mixed 3090/4070 shared inference, including imports and repeat runs.
- Set CUDA environment variables per child process only.
- Verify actual device placement via NVML before ranking any score.
- Keep failures, skips, OOM and cancellations distinct and visible.
- Preserve previous results, presets and the legacy `AI-Benchmarks/` implementation.

**Don't:**

- Never auto-select all three GPUs or silently include the 4070 in shared inference.
- Never install GPU-Z, unlocker software, or change firmware, Secure Boot, power limits or global CUDA settings.
- Never download models or claim a clone/install is a benchmark.
- Never rank manual/unverified results as verified high scores, or invent missing metric values.
- Never upload results or telemetry externally.

# 9. Dependencies

| Category | Item | Notes |
|---|---|---|
| Front end | React, TypeScript, Vite | `desktop/package.json`; build via `npm ci && npm run build` |
| Native shell | Tauri (Rust), WebView2 Runtime | `desktop/src-tauri/Cargo.toml`; WebView2 required at runtime |
| Workers | CPython 3.13 (embedded), pinned wheels | official archive staged by `packaging/stage.py` |
| Packaging | NSIS installer, embedded Python | `desktop/packaging/` |
| GPU access | NVIDIA driver, NVML, `nvidia-smi` | placement verification and telemetry |
| Benchmark tools | llama.cpp CUDA 12.4 (pinned, SHA-256 verified), NVIDIA nvbandwidth 1.0.0 source | downloaded on first run with verification |
| Optional telemetry | Libre Hardware Monitor web endpoint (`127.0.0.1:8085`) | hotspot/memory temperatures |
| Legacy | PowerShell 5.1+, Python 3 | `AI-Benchmarks/`, `tests/` |

# 10. Code Structure

```
Local-AI-Benchmark/
├── README.md                  # Project overview and pointers
├── AGENT-PROMPT.md             # Handoff prompt for the receiving coding agent
├── PRODUCTION-SPEC.md          # v0.4 implementation contract (authoritative)
├── STATUS.md                   # Progress ledger (verified / pending / blocked)
├── AI-Benchmarks/              # Legacy PowerShell implementation (preserved)
│   ├── Core.ps1                # Validation, CSV, metric logic
│   ├── Run-Job.ps1             # Benchmark job runner
│   ├── Web-Server.ps1          # Localhost JSON API + web dashboard host
│   ├── Start-Web.ps1           # Web UI launcher (127.0.0.1:8765)
│   ├── Catalog.json            # Benchmark/runtime registry (legacy copy)
│   └── web/index.html          # Obsidian glass dashboard frontend
├── desktop/                    # v0.10.0 Tauri + React application
│   ├── src/                    # React/TypeScript front end
│   │   ├── main.tsx, core.tsx  # Entry, shell, navigation
│   │   ├── Cycle.tsx           # Benchmark cycle control
│   │   ├── monitor.tsx         # Resource monitor
│   │   ├── results.tsx         # Results, graphs, high scores
│   │   ├── setup.tsx           # First-run guided setup
│   │   ├── visual.tsx          # Visual preset gallery
│   │   └── workspace.tsx       # Workspace/model management
│   ├── src-tauri/              # Rust native shell (main.rs, tauri.conf.json)
│   ├── workers/                # Python benchmark/telemetry engines
│   ├── packaging/              # stage.py, NSIS installer scripts
│   ├── tests/                  # Python worker tests + interface checks
│   └── AI-Benchmarks/Appearance/  # Theme catalog & previews
├── tests/                      # PowerShell + catalog regression tests
└── docs/                       # This documentation set
```