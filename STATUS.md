# Progress ledger (agent-maintained)

Legend: ✅ verified on this machine · 🔧 implemented, needs your testing · ⏳ pending · ⛔ blocked

- ✅ Local git history initialized under `project/` (baseline import → tested increments; each commit is a tested change)
- ✅ All PS 5.1 scripts parse with zero errors via `Language.Parser::ParseFile` (enforced by `tests/Test-Core.ps1`)
- ✅ Python catalog tests (4) pass: 16 benchmarks / 14 runtimes, no GPU-Z, NInfer-3090 single-GPU default
- ✅ PowerShell core unit tests pass on this machine: UUID selection, mixed opt-in gating, llama-bench args, CSV quoting + formula-injection protection, CSV round-trip, catalog load
- ✅ Fixed defect: PS 5.1 `ConvertFrom-Json` array-wrapping quirk (catalog loaded as 1 object → empty tile grid). GUI smoke-verified on real machine: window opens, header shows CPU/RAM/GPUs, all 16 benchmark tiles render
- ✅ Fixed defect: paren imbalance in search-filter scriptblock (caught by real-parser test)
- ✅ Fixed defect: files now carry UTF-8 BOM + CRLF (PS 5.1 reads BOM-less scripts as ANSI and mangles backtick escapes)
- 🔧 New: results CSV export (Excel-safe, injection-protected), copy selected rows, persistent search filter
- 🔧 New: worker timeout, cancel-file cancellation, stale-cancel cleanup, compute-apps after-snapshot (placement evidence)
- ✅ Path B web UI live at http://127.0.0.1:8765/ (Web-Server.ps1 localhost JSON API + modern HTML/CSS/JS frontend): tile grid, live hardware chips, llama-bench modal with real GPU UUID checklist, mixed-mode opt-in + warning
- ✅ Model browser: scans D:\MODELS (23 GGUF files found, 382 GB total; incl. Qwen3.8-27B Q4_K_M 16.8 GB, Qwen4-35B-A3B Q4_K_M 36 GB, Flint Q6_K 32.7 GB)
- ✅ Preset persistence: save/load/delete via /api/presets (tested round-trip, live-API integration tests in tests/)
- ✅ Fixed: nvidia-smi failing inside server under ErrorActionPreference=Stop (native stderr → terminating error); Get-GpuInventory hardened
- ✅ Obsidian Black Glass UI applied to web frontend (ambient mesh, smoked-glass backdrop blur, Inter, Lucide-style SVG icons) per user design spec — commit df31d76
- ⏳ You: refresh browser, review Obsidian glass styling, click llama-bench tile, save a preset, then run first real benchmark (needs llama-bench.exe located — not yet installed)
- ⏳ llama-bench binary acquisition (pinned download + hash verification) → first real 3090-pair run
- ⏳ PRE/POST comparison screen, high-score ranking
- ⏳ Runtime adapters: KoboldCpp, ExLlamaV3+TabbyAPI, NInfer-3090 (metadata-only in v0.4; need install/launch/result integration + hardware tests)
- ⏳ Dependency installer/repair (pinned downloads), Ollama/LM Studio/vLLM server management, telemetry/guards
- ⛔ None yet; first hardware run pending llama-bench binary + GGUF model location

# Handoff status and limitations

- Original files: `original/AI-Benchmarks/` exactly copied from supplied ZIP; original production handover preserved. Original installer logic includes unpinned third-party downloads and assumptions that need audit; it is reference only.
- Revised source: `AI-Benchmarks/` keeps PowerShell/WinForms and original llama-bench command structure, with separate Core and Run-Job scripts and registry catalog. Development install copies launcher files with backups and creates shortcuts. It does **not** install third-party tools yet (the original installer logic was preserved for repair, not silently run).
- Implemented in source, not verified on Windows: tile grids and per-app dashboard scaffold; CPU/RAM/GPU header; native GUI file registration for named GUI apps; explicit selected-card list for llama-bench; explicit mixed 4070/3090 opt-in and per-run GUI confirmation (worker validates opt-in flag); scoped worker environment; GGUF and executable pickers, quick/standard/long prompt/custom numeric presets; request JSON, raw stdout/stderr, GPU before/after snapshots, result JSON, launcher log and basic sortable DataGridView history and selected-run llama-bench chart. Actual GPU placement remains unverified. Other adapters explicitly pending. No completed high-score or PRE/POST comparison code; full spreadsheet filtering, exports, multi-run graphs and cross-tool adapters remain pending. No native preset control except prototype llama-bench runner. No runtime server control or unattended operation. No power setting changes.
- Tests: `tests/Test-Core.ps1` is a small proposed regression harness; PowerShell not installed in this Linux packaging environment, so not executed. No Windows GUI, installer or actual GPU test performed. Static package integrity/catalog checks only; not a production release. Expect event-handler and layout fixes if Windows smoke testing reveals defects. The agent must inspect the patch and test before installing. No machine changes made here.
- Previous Work mode handoff was declined; package prepared in the available file environment rather than directly on the Windows machine. No direct local PC or GPU access.
- Source links are historical leads, not freshly verified contracts. No new downloads or third-party scripts executed. No firmware, EFI, Secure Boot, security or permanent device settings changed.

- v0.3 changes: GPU-Z removed from active catalog and native registration menu (no uninstall); 16 benchmark entries and 14 runtime entries. Archived original files are historical only and their mixed-GPU prohibition is superseded. No Windows validation of updated UI or tests; no measured results were generated.

- v0.4 changes: expanded existing KoboldCpp, ExLlamaV3 and Ninfer (now NInfer-3090) catalog entries, added read-only capability/control descriptions and upstream documentation links to dashboard source, extended production spec and agent prompt. No duplicates; still 16 benchmark / 14 runtime entries. No executable adapters added, no runtime binaries downloaded, no Windows tests executed. New Python catalog regression tests cover metadata and static dashboard integration. The existing GUI/runner and PowerShell test remain unverified on Windows.

## December 22 development continuation

- Local Git working tree is project/ on master. No remote URL is configured; no remote was contacted.
- Web installer now copies dashboard support files and creates a desktop shortcut, backing up installed files and preserving tools and results.
- Tool archive extraction now includes runtime DLLs and rejects duplicate filenames or missing requested executables.
- PowerShell core and synthetic archive tests passed under PowerShell 7.7. Python catalog tests passed with two live API tests skipped. Windows PowerShell 5.1, desktop installation and real GPU runs remain unverified.
