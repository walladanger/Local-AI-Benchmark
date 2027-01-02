# AI Benchmark Control Center

Windows desktop control center for AI benchmarks, local inference runtimes, GPU telemetry and result reporting.

Full project documentation, architecture diagrams and the visual dashboard live in [docs/](docs/index.html) (`docs/project-summary.md` and `docs/project-summary.docx` included).

## Current desktop source

The v0.10.0 React/Tauri application lives in [desktop](desktop/README.md). It includes three-GPU controls, visual presets, resource monitoring and benchmark workflows. See the desktop README for setup, safeguards and limitations.

For development, install Node.js, Rust and the Windows Tauri prerequisites, plus Python dependencies for the workers. From `desktop` run `npm ci`, then `npm run build` and `npm test`. See [build notes](desktop/BUILD.md) and [packaging instructions](desktop/packaging/README.md) for Windows packaging.

## Previous implementation

The PowerShell and local web dashboard remains in `AI-Benchmarks/`. Its [original instructions](docs/legacy-readme.md) and history are preserved. Start it with `AI-Benchmarks/Start-Web.ps1` on Windows.

Source control excludes downloaded runtimes, model weights, build outputs and private logs. Desktop releases and hardware qualification are separate from source publication.
