## First-run setup

Open Benchmarks or Install & repair and select **Auto setup**. Choose Review only for discovery, Guided setup for the pinned llama-bench package, or Automatic tools for llama-bench and NVIDIA bandwidth preparation. Review the Windows confirmation to open the styled setup terminal. Downloads run in the current app session and verified packages are staged under Data/tools. The terminal reports progress and can be closed without stopping the app.

Automatic bandwidth preparation may require CUDA Toolkit, CMake and Visual Studio C++ already installed. If prerequisites are missing, the terminal reports what to install before retrying. After setup, select an existing GGUF model and configure a supervised benchmark. Setup does not start a benchmark or install drivers or models.

# Windows desktop build

On Benchmarks, choose **Download benchmark** to install verified llmservebench packages locally. Confirm the download and keep Control Center open. In the browser dashboard select your running OpenAI-compatible endpoint and model, then start the run. Results appear in that dashboard. The Advanced CLI workflow remains separate.

For development run npm ci and npm run build, then cargo build --release --locked inside src-tauri. Package with packaging/stage.py using the Windows release folder, official embedded Python 3.13.12 archive and the two pinned wheels in vendor (see stage.py for names and hashes). Run python -m unittest discover tests for worker tests. The widescreen monitor appears at 1800 CSS pixels and a 2:1 or wider aspect ratio.

## Original release notes

# AI Benchmark Control Center 0.10.0

Windows 11 x64 • Obsidian • private development build

Extract the ZIP and double-click AI-Benchmark-0.10.0-Setup.exe. Use the AI Benchmark Control Center 0.7 desktop shortcut to open the installed application. GitHub sign-in is optional and used only for publishing source.

## Automated benchmarks in 0.10.0

Close any older copy first. Back up its Data folder and install in the same directory. The desktop shortcut retains the 0.7 name. Confirm v0.10 in the header.

1. The first Windows launch of this version looks for known tools in common installation folders. It downloads missing llama.cpp CUDA 12.4 packages (about 770 MB) and NVIDIA nvbandwidth 1.0.0 source, checking SHA-256 before extraction. Allow at least 4 GB of free disk space for llama.cpp plus build space. No models or drivers are downloaded. A previously registered executable can satisfy setup. Use Prepare missing tools after interruption or network failure. Install & repair lets you review detected executables and register trusted ones. Optional vendor software may require separate installation, a license or vendor sign-in.
2. Open Benchmarks → Automated benchmarks. Run driver test measures host-to-GPU and GPU-to-host bandwidth on one card using the installed NVIDIA driver. It records medians in Data/driver-transfers.jsonl. This test is independent of NVIDIA nvbandwidth. Building NVIDIA's tool also needs CMake, Visual Studio C++ with CUDA integration and a compatible CUDA Toolkit. Check Data/tools/nvbandwidth for the build log. The source build targets SM 86 and 89. If a build fails, use the driver test or locate a trusted nvbandwidth.exe. GPU peer access depends on the driver and topology.
3. Close unrelated GPU jobs first. Choose Scan model folder and select D:\MODELS. Pick local GGUF language models in order. For the first trial use one small model, one 3090 and Quick. Quick tests 512 and 2,048 prompt tokens. Extended reaches 32,768 prompt tokens. Every test runs separate prefill and 128-token generation measurements with three repetitions. Each workload launches a fresh llama-bench process and can rehash the model. Long prompts require additional memory.
4. Select one or more configurations and choose Start cycle. Both 3090s use an equal layer split. The 4070 runs independently. The optional final concurrent launch depends on three distinct models verified on three individual GPUs at the shortest prompt. It launches three independent tests together. Model loading times can vary, so simultaneous decoding is not guaranteed.
5. Supervise the run. Stop cancels the queue. An 82 °C guard and a 3,584 MiB free-memory threshold for the 4070 are sampled during benchmark runs. These checks cannot guarantee against transient spikes. A failed workload skips larger prompts for that model and configuration. After each process exits the queue waits up to 46 polls for free VRAM to return within 256 MiB of its initial reading. It leaves other sessions running. A recovery timeout stops the cycle.
6. Open reports leads to Data/exports. Each Cycle folder contains Progress.jsonl for completed batches and your selected PDF, XLSX, CSV and TXT outputs when runs are recorded. These contain local paths and identifiers. PDF uses abbreviated names and Windows Latin characters. Use Excel or text for full names. A missing placement observation gives an unverified score. Hard exits can leave only progress and history records. The browser preview cannot run GPU jobs.

## Visual presets

Open Visual presets from the palette button in the header or from Settings. Select a thumbnail to switch immediately. Press Escape to close the gallery without changing the layout. The app remembers your choice and each layout’s appearance settings.

Black Glass opens with four columns. Performance Analysis adds GPU shortcuts. Vortex puts navigation on the left, Purple Vortex puts hardware on the left, and Animated Dark Glass uses a compact grid. Copper Console uses numbered rows, Lagoon has wide teal shortcuts, and Daylight has a light dashboard. Narrow windows rearrange the controls.

## Resource monitor

Close the app before installing this update. Choose the same install folder to reuse your settings and results. The existing 0.7 shortcut names and default Obsidian-0.7.0 folder remain for in-place upgrades. Check the v0.10 badge after launching.

Open Resources → Overview. Pop out opens a second, always-on-top view using the same sampler. Closing the main app ends monitoring. Freeze pauses only that view. Select 1, 5, 15 or 60 minutes of current-session history. Long ranges display up to 240 time samples and can omit short spikes.

- Host graphs show CPU, memory, disk and network activity. CPU & storage shows logical processor usage, reported system frequency, physical drive throughput and free space by volume. Network is the aggregate of host adapters, including virtual interfaces.
- GPU sensors shows board clocks, reported fan speed, PCIe traffic and thermal flags where supported. The GPU UUID identifies each card and PCI address distinguishes identical models. The compute group totals RTX 3090 cards. The display group totals RTX 4070 cards, independent of current workload.
- Optional temperatures require Libre Hardware Monitor's local web endpoint on 127.0.0.1 port 8085. Enable sensor checks under Resources → Preferences. Only Celsius readings with recognizable labels are accepted. Hotspot and memory temperatures from that endpoint require an unambiguous model match. Duplicate cards may have missing values. NVML memory temperatures are matched by UUID. A dash indicates unknown or unavailable data.
- Processes shows CPU normalized over the host, working set, private memory and NVIDIA compute process placement. Windows may hide VRAM totals. Processes are matched by PID and start time. Up to 2,048 readable processes are shown.
- AI servers includes managed launches. Optional read-only loopback checks use Ollama /api/ps on 11434 for loaded models and model VRAM, and /v1/models on 1234, 8080 and 8081 for available models. No authentication keys are sent. An empty list can also mean the API needs authentication or uses another port.
- Preferences saves a 1, 2, 5 or 10 second sampling target, warning thresholds for CPU, RAM, VRAM and GPU temperature, and log and connection options. Slow queries can extend the interval. Warnings are informational. Run guards are configured separately.
- Continuous logging defaults on during app use, including while minimized. The file is D:\DEBUGGING LOGS\AI Benchmark Control Center\resources\system.jsonl with the fallback described below. Files rotate at 16 MiB with seven archives. The resource stream excludes process names and model lists. GPU identifiers and machine sensor values are present. The Support ZIP excludes raw streams.

## Central diagnostics in 0.7.1

Close the existing app before running setup. The default 0.7.0 installation folder is reused to preserve Data. The new AI Benchmark Diagnostics 0.7 desktop shortcut opens the log folder in Explorer independently of the desktop app. In the app use Logs → Open central logs.

New logs go to D:\DEBUGGING LOGS\AI Benchmark Control Center. If that location is unavailable at startup, the host tries %LOCALAPPDATA%\AI-Benchmarks\Logs, then %TEMP%\AI-Benchmarks\Logs. The desktop link points to the location selected at installation. Logs in the app shows the active path. Existing 0.7.0 logs stay in place.

- startup.log records Unix milliseconds, PID, native entry, component checks, WebView2 setup, page loads, frontend readiness, worker startup and normal exit. Rust panics include available stack frames. Frontend exceptions include filtered asset locations where available.
- python-stderr.log captures interpreter startup errors, unhandled exceptions and supported fatal faults. Native and Python stderr files rotate at the next open after 2 MB. Each retains four prior files.
- launcher\events.jsonl records UTC startup, hardware and driver inventory changes, registered runtimes, launch events, worker errors with stack locations and shutdown. It rotates after 2 MB with four archives.
- apps\<tool>\<run ID> holds benchmark stdout, stderr and telemetry. App-generated run logs older than 30 days are cleared at worker startup. Export any needed evidence before expiry. Results and settings remain in Data. Back up the logs separately.

Review raw logs for private paths or vendor output before sharing. The support ZIP still excludes raw logs. Failures before Windows enters main, abrupt kills, and power loss can prevent diagnostics. A missing final entry can indicate an interrupted session. This is application logging, not a system-wide crash dumper.

## Changes in 0.7.0

- GPU monitor shows utilization, board power, temperatures, VRAM, 3090 totals and all-GPU totals. Freeze view holds the chart while work continues. The display GPU is excluded from default compute selections. Results → View sensor history shows downsampled per-run readings. Full recordings are in the central logs folder under apps, tool and run ID. Sampled Wh estimates energy across selected boards while sampled, including unrelated work on those cards.
- Scan model folder lists up to 1,000 candidates within 5,000 directories. Browse also supports individual files. For split GGUF models choose the first shard. Every shard contributes to the fingerprint.
- Use an existing server or register ollama.exe to launch an isolated local process. Use Check connection after the server starts. If port 11434 is occupied, connect there or choose another port for the new server. The managed process requests local-only operation and uses D:\MODELS\Ollama if present. Set flash attention to On for quantized KV. Only select trusted local models.
- DFlash requires a matching target and separate draft GGUF. Advanced settings expose draft MTP for compatible llama.cpp servers and MTP, DFlash, DFlash2 and KV options for compatible NInfer artifacts on one 3090. Models and binaries must both support the method. Unsupported help flags block launch.
- Run sequence offers a 512 / 2048 / 8192 prompt sweep and endpoint concurrency of 1 / 2 / 4 / 8. Start short and check context capacity before using these. Stop group cancels a queue. A failed sequential run cancels remaining entries. An optional per-card wattage threshold stops owned work after a high reading. Hardware power limits stay unchanged.
- Register a compatible Windows gpu_bench.exe for a supervised CUDA load test or llmservebench.exe for a local OpenAI-compatible server that does not require authentication. These executables are separate downloads or builds. Both require matching CLI options and JSON schemas. They remain unranked. Use the built-in endpoint test for authenticated servers.
- Record external scores in a benchmark's Setup panel. The HWiNFO panel can summarize sensor CSV files with English GPU headings. Excel writes the selected or filtered table to Data\exports. The optional support ZIP contains only hardware properties and summary counts. Inspect it before sharing.
- Under Install & repair, click Check installation to verify packaged file hashes, database integrity and NVIDIA detection. Back up database makes a checked SQLite copy in Data\exports. For full recovery, also back up the entire Data directory while the app is closed. The SQLite copy alone omits logs, models, executables and telemetry files.
- 0.7 installs beside 0.6. Export earlier results as JSON and import them into Results for unverified reference. Leave the previous installation intact for rollback. Only run one version at a time. The optional GitHub folder in the full ZIP contains the source history and a private publishing utility for an authenticated GitHub CLI.

## First launch

Use one installation method. Both include the desktop application, a private copy of Python, WebView2Loader and local assets. Microsoft Edge WebView2 Runtime is required. No global Python, Rust, Node or terminal setup is needed. The executables are unsigned. Keep Windows protections enabled. If a security product blocks a file, leave it blocked and review the source and detection before proceeding.

- For setup, run the installer. It creates launcher, history and repair shortcuts in the current user’s desktop. The default folder is D:\AI-Benchmarks\Obsidian-0.7.0 on a fixed D drive. A local user folder is the fallback.
- For portable use, extract the full folder to a writable local disk, then open AI-Benchmark.exe. Keep the worker directory, Python directory and loader DLL next to it. Use one window per workspace.
- A browser preview lets you explore the design and target hardware. It cannot access GPUs or launch processes.

## First supervised test

1. Check Settings for your real GPU UUIDs, link widths and free memory. If the cards are missing, check the NVIDIA driver and nvidia-smi. The browser preview has no live measurements.
2. Choose llama-bench. Use Locate build for a trusted llama-bench.exe or approve the pinned llama.cpp CUDA download. The verified download also registers llama-server.exe. When installation finishes, choose the registered build. Select an existing GGUF with Browse.
3. Check the selected 3090s and use Quick, Diagnostic for the first test. Start the test and keep the window open. The first run hashes the model and may take time. Use Stop to cancel an owned job. Confirm observed cards in Results. Try longer runs only after supervised verification.
4. To compare, use PRE then POST with the same experiment name, model, build and workload. Record the intended change in Notes. Select matching rows in Results, choose a metric, then Graph. The comparison checks recorded settings and device metadata. Keep other system conditions stable. The high score view only includes complete, placement-verified llama-bench runs, grouped by configuration.
5. For a running LM Studio or Ollama server, use Model runtimes, Check connection, choose an advertised model and Send to benchmark. Recheck the local connection in the test screen. Enter a required API key there if applicable. It stays out of saved presets and history. Local servers may themselves forward requests. Use a trusted endpoint. API tests use streaming chat completions with a synthetic repeated input, a warm-up and measured rounds. Prompt blocks are not a token count. First token means the first nonempty content delta. End-to-end rate includes prefill. Total rate includes concurrent requests. Missing usage stays blank.

## Controls and limits

- Shared uses selected UUIDs in selection order. Sweep runs cards one at a time. Independent starts separate processes. To run a small display-card server, manually select only that card, choose a different port such as 8081 and leave a VRAM reserve. Verify memory and temperature in person. A mixed shared launch requires a fresh opt-in and a native confirmation every time. A display card on PCIe ×1 can bottleneck transfers. Unsupported NInfer combinations are rejected.
- Default guard thresholds are 82 °C and 3,584 MiB free on the 4070. Guards poll during owned runs and cannot prevent instantaneous memory exhaustion. Do not use this build for unattended stress tests. Stop each workload before closing. Never assume external services, vendor GUIs or CPU fallback are isolated. The app does not change firmware, power limits, security settings or global CUDA variables.
- Tools labelled Manual use vendor workflows and generic CSV or JSON import. Registered means a build path is saved, not that it has passed a test. Native applications keep their own settings. Check licensing before use. The GPU Unlock item is a manual benchmark record only. No unlock software is installed.
- Install & repair can stage pinned builds of llama.cpp, KoboldCpp, Ollama and NInfer. A new download goes into its own folder. Models are never downloaded. Trusted local binaries are fingerprinted on registration and checked at launch. Choose software and adjacent dependencies from trusted sources. Forks must expose matching help flags. If a required option is missing, the launch stops. NInfer requires one 3090 and a compatible .ninfer file. ExLlamaV3 expects an existing TabbyAPI main.py with .venv\Scripts\python.exe and an EXL3 directory. TabbyAPI dependency setup is manual.
- Data is beside the app in Data. Exit first and back up this entire folder to preserve history, settings and any staged tools. Results and per-application logs contain local paths and potentially sensitive vendor output. Review before sharing. Logs shows redacted excerpts. Original vendor output remains local. Use Settings to open the data folder. CSV and JSON exports follow the visible selection or all filtered rows. Imports stay unverified and do not modify the source. Generic import recognizes run objects, score, tps, decode, prefill and exported columns. Unrecognized schemas may require conversion.
- To roll back, close the app and use Uninstall.exe in the installed folder. The uninstaller preserves Data and external models. Portable users can keep the folder or archive it. The earlier WinForms installation stays separate. This project never overwrites an existing v0.4 installation.

## Qualification

Compiled on Linux for x64 Windows. Windows first launch, WebView2, installer, uninstall, real drivers, telemetry, thermal limits, process cleanup, build compatibility and real PRE/POST results still require Windows validation. See the source archive for the test evidence and capability ledger.
