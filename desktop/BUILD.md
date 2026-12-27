# Resource monitor update 0.8.0

The 0.7.1 desktop host and benchmark worker were extended in place. See README for operation and limitations. The bundled offline wheels are pinned by SHA-256 in packaging/stage.py. Use the x64 embedded Python 3.13.12 archive, and install psutil 7.2.2 and openpyxl in the development test environment. Current test evidence is under evidence/0.8.0. No native Windows sensor or installation run was performed here.

Reused upstream work

- https://github.com/walladanger/New-gpu-monitor-4way4the4play/tree/024b11cc69eab6b6962e7063ae851a978942d469 — system_data.py SystemSampler and gpu_data.py PCIe labels adapted under MONITOR-LICENSE.txt. The Tk queue is replaced by a shared snapshot buffer. Network rates use the same reset-aware counter logic.
- https://github.com/walladanger/GPU-Monitoring/tree/b8115b154197862af0b2e651bdf4afc8647d1241 — Python adaptation of the ProcessCollectors.cs PID/start-time normalization and Telemetry.cs sensor queries. Neither original project is modified.

# Build and qualification ledger

## 0.7.0

This supersedes the historical 0.6 notes below. A new Rust Windows host embeds the updated React build. Single-instance handling routes History and Repair back to the open workspace. The package retains local Python isolation, signed-in account independence, a new version-specific folder and uninstall registration. System WebView2 Runtime remains a prerequisite. The application, installer and bundled code are unsigned.

Current functionality and user steps are in README.md. Validation evidence for this revision is under evidence/0.7.0. The regression suite exercises local HTTP, process management, CPU-side parsing and synthetic telemetry. Browser tests cover UI behavior with a simulated desktop bridge. A Windows cross-build and file-by-file installer extraction check are separate from Windows execution. No actual GPU scores or thermal qualifications are represented.

| Area | Included | Remaining boundary |
|---|---|---|
| Benchmarks | Managed llama-bench, nvbandwidth and gpu-bench, llmservebench client, built-in authenticated local streaming test, sequential tests, HWiNFO sensor summary and manual score entry | No vendor CLI orchestration for every catalog tile. Other products use external tools, local API mode, direct GUI launch or import. No license provisioning |
| Runtime control | Managed llama.cpp-compatible servers, DFlash and MTP flags, KoboldCpp KV, ExLlamaV3 via existing TabbyAPI, NInfer single GPU profiles, local Ollama server | Other providers use existing endpoints. No automatic Python environment creation, speculative model matching, expert routing, WSL administration or automatic model download |
| Measurements | Live and recorded charts, sampled energy, explicit wattage stop, PRE/POST and evidence-based high scores, prompt and concurrency sequences | Sensor polling cannot guarantee thermals or prove placement of all subprocesses. The 4070 is opt-in. No firmware changes, GPU power writes, unattended workload scheduling or unlock actions |
| Records | 100-row pages, reusable history on unchanged polling, Excel, JSON and CSV, SQLite backup and allowlisted support ZIP | No automatic previous-version data migration. CSV sensor summaries use English headings and peaks across devices. Make a full copy of Data for recovery |
| Validation | Cross-compiled x64 PE, NSIS package and portable files, parser and integration fixtures | Real Windows setup, shortcuts, WebView2, DPI, package downloads, vendor binaries, drivers, GPUs, security scan, signing and uninstall still need on-device checks |

Run the read-only tests/Check-Installation.ps1 after setup on Windows to verify the shortcut paths, registry and payload. The built-in check verifies files, SQLite and hardware detection. For testing, the optional Python openpyxl dependency adds an independent workbook read-back. To reproduce the interface tests use Playwright Chromium.

Additional adapter references

- https://github.com/ollama/ollama/releases/tag/v0.40.22
- https://github.com/binbinsh/gpu-bench
- https://github.com/Asahi-Prv/llmservebench
- https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md

## Historical 0.6.0-r2

This revision reuses the byte-verified 0.6.0 desktop binary, loader and Python distribution. The worker and installer changed. See evidence/revision-tests.txt and evidence/revision-package.txt. Other evidence files document the original 0.6.0 package. The Windows-only installation check has not run here.

## Baseline

The supplied handoff includes the PowerShell prototype, 16 benchmark IDs, 14 runtime IDs and a standalone theme. The archived AI-Benchmarks directory retains the previous scripts and appearance implementation for comparison. There is an additional CommonJS package marker to isolate legacy tests from the ESM frontend. The historical concept images are in the original handoff. The old installer is outside the release payload.

The linked conversation returned preview metadata. The candidate Local-AI-Launcher and GPUSelector repository descriptions cover different products. No local Windows disk, active Unsloth tree or hardware was available. The attached v0.5 contract and v0.4 code therefore form the migration baseline. No remote repository was changed.

## Release 0.6.0

The React page runs in Tauri 2. The host selects paths in native dialogs, checks the command type, tool ID, UUID shape, port and launch consent, and communicates privately with a persistent Python worker. The worker owns SQLite, registry validation, canonical paths, SHA checks, GPU policy, numeric limits, argument arrays, monitoring and child processes. No HTTP management listener. Only explicit endpoint tests, server checks and approved tool downloads need network sockets. Windows uses Job Objects for managed launches. The frontend includes a locally adapted shadcn-style button with Radix Slot, Tailwind, Lucide, TanStack Table and Recharts. The separate browser build is a UI preview only.

| Capability | Implemented | Outstanding |
|---|---|---|
| Catalog and settings | Separate grids, favorite and list controls, local appearance preferences, six rotating palettes, pause while hidden and during runs, saved presets | Real WebView2 DPI, accessibility and motion-overhead measurements |
| llama-bench | GGUF header, binary and model hash, split, KV, threads, repeats, median, standard deviation, JSON and logs, sweep and independent child modes | Windows CLI and driver compatibility, real model hashes, per-card and mixed measurements, full-offload evidence |
| nvbandwidth | Host and peer CLI selection with SUM parser | Windows support and output depend on the registered tool. No verified ranking |
| Endpoint test | Loopback models, streaming completions, synthetic prompt, TTFT, P95, throughput, concurrency, optional transient key | Actual endpoint compatibility and authentication. API tests cannot establish GPU placement or runtime version |
| Other benchmarks | Setup, source links and generic imports. Native registration for OCCT, HWiNFO, AIDA64, 3DMark, MLPerf, Procyon and Geekbench AI | No dedicated CLI automation or vendor-specific score parsers for the other 14 entries. File names and editions require validation. No automatic stress tests |
| Runtime control | SHA-pinned installer for llama.cpp, KoboldCpp and NInfer. Installed-compatible llama-server builds, KoboldCpp, single-3090 NInfer and existing TabbyAPI adapters with help checks and port validation | Actual install and hardware qualification. No automated TabbyAPI environment setup, expert parallel, DFlash draft pairing, MTP profiles or legacy row split. DFlash tile uses compatible ordinary server flags only. Unqualified variants may reject launch |
| Other providers | Endpoint mode for Ollama, LM Studio, Unsloth, vLLM, Strata and custom. LM Studio manual executable | No owned lifecycle for these services. Unauthenticated model listing or a compatible local key is required |
| Data | SQLite v1, crash marking, generic import, stored per-run JSON, sorting, resizable/hideable columns, selected CSV/JSON and SVG export, repeat via review, matching-run comparison and high scores | No Excel workbook, vendor log merging, virtualized giant tables, column drag ordering, automatic legacy directory migration or support ZIP. Only very close matches compare. Review performance before large imports |
| Safeguards | Per-process CUDA mask, opt-in and native confirmation, selected versus sampled PID placement, timeouts, stop, monitored temperature and free VRAM | PID sampling cannot prove all layers stayed on-device or see every child process. External services and manual GUIs are outside guard control. API cancellation may wait on HTTP timeout. No wattage changes, power restore or unattended qualification. No signing certificate |

Review the generated records before drawing performance conclusions. Unknown data should remain unranked. There is no live score in the package. Hardware validation must include a supervised diagnostic on a single 3090, each other supported card separately, the default pair, confirmed and denied mixed hardware, and disjoint servers on different ports. Test temperature and cancel paths with conservative thresholds. Check VRAM after exit and make sure unrelated services remain up. Verify PRE and POST with identical data, reboot, backup and rollback. Code signing, Windows Security scanning and Windows 11 installation, launch, upgrade, repair and uninstall are still pending.

## Rebuilding

Use Node 24, npm, Rust stable, Python 3.12 or newer, PowerShell 7 and NSIS 3.11. In this build the Rust target is x86_64-pc-windows-gnu with MinGW-w64 and a shared WebView2Loader.dll. Source includes locked JS and Cargo dependencies. A clean build needs access to their registries. From the project root in Bash with the cross compiler on PATH, run

    npm ci
    npm run build
    PREVIEW=1 node_modules/.bin/vite build
    cargo build --manifest-path src-tauri/Cargo.toml --release --locked --target x86_64-pc-windows-gnu
    python packaging/notices.py
    python packaging/stage.py src-tauri/target/x86_64-pc-windows-gnu/release /path/to/python-3.13.12-embed-amd64.zip
    makensis packaging/setup.nsi

Use a fresh parent folder with no stage subdirectory. Adjust the target directory for CARGO_TARGET_DIR. The official Python archive is available from https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip and checked by SHA-256. Downloaded third-party tool URLs, expected bytes and hashes are in workers/pins.json. Staging does not install those tools or models. The build runs without a signing step. The release includes the runtime dependencies and code notices.

## Evidence

Run python -m unittest discover tests -v, python legacy-tests/test_runtime_catalog.py, node --test legacy-tests/theme.test.cjs and pwsh -NoProfile -File tests/check.ps1. For the interface checks, use Playwright with Chromium and node tests/interface.cjs after building the preview. A separately installed Chromium module can be selected with CHROMIUM_MODULE. The automation fixtures use synthetic subprocesses, hardware observations, a loopback HTTP server and a simulated UI bridge. Only the tests contain synthetic metrics. The startup protocol was also exercised against a temporary copy of the packaged worker on Linux.

The evidence directory contains the test transcript, PE import inventory, executable hashes and file-level SHA-256 checks from extracting the NSIS installer. The complete extracted payload matched the portable directory. This does not establish Windows runtime success.

## Adapter references

- https://github.com/ggml-org/llama.cpp/blob/master/tools/llama-bench/README.md
- https://github.com/ggml-org/llama.cpp/releases/tag/b13171
- https://github.com/NVIDIA/nvbandwidth
- https://github.com/LostRuins/koboldcpp/releases/tag/v1.126.2
- https://github.com/Don-Chad/ninfer-3090/blob/v0.16.1-rtx3090/src/serve/serve_options.cpp
- https://github.com/theroyallab/tabbyAPI/blob/main/config_sample.yml
