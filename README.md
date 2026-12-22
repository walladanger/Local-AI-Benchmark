# Local AI Benchmark

AI Benchmark Control Center is a Windows PowerShell and local web dashboard for managing AI benchmark tools, inference runtimes and GPU assignments.

## Current development build

- 16 benchmark entries and 14 runtime entries in the catalog.
- Hardware header, benchmark and runtime dashboards, run history, logs and throughput chart.
- llama-bench worker with GPU UUID selection and explicit mixed-GPU opt-in.
- Most adapters remain pending. Review [STATUS.md](STATUS.md) and [PRODUCTION-SPEC.md](PRODUCTION-SPEC.md) for verification and limitations.

## Start the dashboard

On Windows with PowerShell, run from the repository root.

```powershell
.\AI-Benchmarks\Start-Web.ps1
```

The launcher opens the loopback dashboard on port 8765. Keep the server console open. For the development installer, inspect and run `AI-Benchmarks\Install.cmd`. It installs launcher files and creates shortcuts. Third-party tools are managed separately. Review the script before installing.

## Tests

```powershell
.\tests\Test-Core.ps1
.\tests\Test-ToolArchive.ps1
python -m unittest discover -s tests -p "test_*.py"
```

The repository excludes downloaded executables, models, logs and results. Tool downloads are defined in `AI-Benchmarks/Tools-Manifest.json`. Review provenance and checksums before use. No benchmark runs automatically from this README.

## Development

Read [AGENT-PROMPT.md](AGENT-PROMPT.md), [PRODUCTION-SPEC.md](PRODUCTION-SPEC.md) and [STATUS.md](STATUS.md). Preserve user data and review pending adapters, cancellation and thermal safeguards before unattended runs.
