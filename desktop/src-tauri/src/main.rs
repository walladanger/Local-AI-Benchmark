#![windows_subsystem = "windows"]
use tauri::Manager;
static NAV: Mutex<Option<String>> = Mutex::new(None);
use rfd::{FileDialog, MessageButtons, MessageDialog, MessageDialogResult};
use serde::Deserialize;
use serde_json::{json, Value};
use std::fs::{self, File, OpenOptions};
use std::time::{SystemTime, UNIX_EPOCH};
use std::{
    io::{BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Child, ChildStdout, Command, Stdio},
    sync::{Arc, Mutex},
};
fn log_dir() -> PathBuf {
    static LOG: std::sync::OnceLock<PathBuf> = std::sync::OnceLock::new();
    LOG.get_or_init(|| {
        let local = std::env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .unwrap_or_else(std::env::temp_dir)
            .join("AI-Benchmarks/Logs");
        for dir in [
            PathBuf::from(r"D:\DEBUGGING LOGS\AI Benchmark Control Center"),
            local,
        ] {
            if fs::create_dir_all(&dir).is_ok()
                && OpenOptions::new()
                    .create(true)
                    .append(true)
                    .open(dir.join("startup.log"))
                    .is_ok()
            {
                return dir;
            }
        }
        std::env::temp_dir().join("AI-Benchmarks/Logs")
    })
    .clone()
}
fn writer(name: &str) -> Option<File> {
    let dir = log_dir();
    fs::create_dir_all(&dir).ok()?;
    let file = dir.join(name);
    if fs::metadata(&file)
        .map(|m| m.len() > 2_000_000)
        .unwrap_or(false)
    {
        for i in (1..=4).rev() {
            let old = if i == 1 {
                file.clone()
            } else {
                dir.join(format!("{name}.{}", i - 1))
            };
            let _ = fs::rename(old, dir.join(format!("{name}.{i}")));
        }
    }
    OpenOptions::new().create(true).append(true).open(file).ok()
}
fn record(message: &str) {
    if let Some(mut f) = writer("startup.log") {
        let ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_millis();
        let _ = writeln!(f, "{ms} PID {} {message}", std::process::id());
    }
}
fn diagnostics() {
    std::panic::set_hook(Box::new(|info| {
        record(&format!(
            "Native panic at {:?}\n{}",
            info.location(),
            std::backtrace::Backtrace::force_capture()
        ));
    }));
    record("AI Benchmark 0.10.0 entered main");
    let dir = directory();
    for path in [
        "WebView2Loader.dll",
        "python/python.exe",
        "python/python313.dll",
        "workers/engine.py",
        "workers/suite.py",
        "workers/transfer.py",
        "workers/Catalog.json",
        "workers/pins.json",
    ] {
        record(&format!(
            "Preflight {path} present={}",
            dir.join(path).is_file()
        ));
    }
}

type Result<T> = std::result::Result<T, String>;
type Bridge = Arc<Mutex<Option<Worker>>>;
struct Worker {
    child: Child,
    pipe: BufReader<ChildStdout>,
}
fn directory() -> PathBuf {
    std::env::current_exe()
        .unwrap()
        .parent()
        .unwrap()
        .to_owned()
}
impl Worker {
    fn spawn() -> Result<Self> {
        let dir = directory();
        record("Launching embedded Python");
        let stderr = writer("python-stderr.log")
            .map(Stdio::from)
            .unwrap_or_else(Stdio::null);
        let mut child = Command::new(dir.join("python/python.exe"))
            .args(["-I", "-B", "-u", "-X", "utf8", "-X", "faulthandler"])
            .arg(dir.join("workers/engine.py"))
            .current_dir(dir)
            .env("AI_BENCH_LOGS", log_dir())
            .stderr(stderr)
            .creation_flags(0x08000000)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .map_err(|e| {
                record(&format!("Python startup failed: {e}"));
                format!("Worker startup failed. Check the diagnostic logs. {e}")
            })?;
        record(&format!("Python created, PID {}", child.id()));
        let pipe = BufReader::new(child.stdout.take().unwrap());
        Ok(Self { child, pipe })
    }
    fn send(&mut self, request: Value) -> Result<Value> {
        writeln!(self.child.stdin.as_mut().unwrap(), "{}", request).map_err(|e| e.to_string())?;
        let mut line = String::new();
        self.pipe.read_line(&mut line).map_err(|e| e.to_string())?;
        if line.is_empty() {
            record(&format!(
                "Worker pipe closed, status {:?}",
                self.child.try_wait()
            ));
        }
        let resp: Value = serde_json::from_str(&line).map_err(|_| {
            record("Worker response missing or invalid. See python-stderr.log");
            "Worker offline. Check write access to the extracted folder and restart.".to_string()
        })?;
        if let Some(e) = resp["error"].as_str() {
            return Err(e.to_owned());
        }
        Ok(resp["ok"].clone())
    }
}
#[derive(Deserialize)]
#[serde(rename_all = "lowercase")]
enum Action {
    Autosetup,
    Cycle, Driver, Prepare, Reports,
    State,
    Snapshot,
    Monitorsettings,
    Detach,
    Logdir,
    Diagnostic,
    Health,
    Backup,
    Support,
    Workbook,
    Trace,
    Manual,
    Prefs,
    Models,
    Start,
    Cancel,
    Register,
    Model,
    Scan,
    Install,
    Native,
    Import,
    Raw,
    Link,
    Folder,
    Export,
}
fn confirm(message: &str) -> bool {
    MessageDialog::new()
        .set_title("AI Benchmark Control Center")
        .set_description(message)
        .set_buttons(MessageButtons::YesNo)
        .show()
        == MessageDialogResult::Yes
}
fn run(action: Action, mut data: Value, bridge: Bridge) -> Result<Value> {
    let catalog: Value = serde_json::from_str(include_str!("../../src/Catalog.json")).unwrap();
    let tool = data["tool"].as_str().unwrap_or("").to_owned();
    let valid = catalog.as_array().unwrap().iter().any(|v| v["id"] == tool);
    if matches!(
        action,
        Action::Start | Action::Native | Action::Register | Action::Install | Action::Link
    ) && !(valid || (matches!(action, Action::Start) && tool == "API"))
    {
        return Err("Unknown tool".into());
    }
    let mut approved = false;
    let op = match action {
        Action::Autosetup => {
            let mode = data["mode"].as_str().unwrap_or("");
            let tools: Vec<&str> = match mode {
                "review" => vec![],
                "guided" => vec!["llama-bench"],
                "automatic" => vec!["llama-bench", "nvbandwidth"],
                _ => return Err("Choose a setup level.".into()),
            };
            if !confirm("Open the setup terminal and run the selected setup? Downloads are verified against pinned hashes. NVIDIA bandwidth tools may require CUDA, CMake and Visual Studio. No models or drivers will be installed and no benchmarks will run.") {
                return Ok(Value::Null);
            }
            let dir = directory().join("Data");
            fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
            let status = dir.join("first-run-status.json");
            fs::write(&status, r#"{"message":"Starting setup","done":false}"#).map_err(|e| e.to_string())?;
            let powershell = PathBuf::from(std::env::var_os("SystemRoot").ok_or("Windows directory unavailable")?)
                .join("System32/WindowsPowerShell/v1.0/powershell.exe");
            Command::new(powershell)
                .args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-File"])
                .arg(directory().join("workers/first-run.ps1"))
                .arg("-StatusPath").arg(status)
                .creation_flags(0x00000010)
                .spawn().map_err(|e| format!("Could not open setup terminal: {e}"))?;
            data = json!({"tools": tools, "firstRun": true});
            "prepare"
        }
        Action::Prepare => {
            data=json!({});
            "prepare"
        },
        Action::Reports => "reports",
        Action::Driver => "driver",
        Action::Cycle => {
            if !confirm("Start the selected benchmark cycle? This can fully load your selected GPUs. Save other work and keep the application open. Only owned test processes will be stopped.") {return Ok(Value::Null)}
            "cycle"
        },
        Action::Snapshot => "snapshot",
        Action::Monitorsettings => "monitorsettings",
        Action::Detach => return Err("Window unavailable".into()),
        Action::Logdir => {
            Command::new(
                PathBuf::from(std::env::var_os("SystemRoot").unwrap_or_default())
                    .join("explorer.exe"),
            )
            .arg(log_dir())
            .spawn()
            .map_err(|e| e.to_string())?;
            return Ok(json!(true));
        }
        Action::Diagnostic => {
            if let Some(event) = data["event"].as_str() {
                if matches!(
                    event,
                    "Frontend loaded"
                        | "Frontend ready"
                        | "Front-end exception"
                        | "Unhandled rejection"
                ) {
                    record(event);
                    if let Some(stack) = data["stack"].as_str() {
                        for frame in stack
                            .lines()
                            .filter(|l| l.trim().starts_with("at ") && l.contains("/assets/"))
                            .take(20)
                        {
                            if let Some(location) = frame.split("/assets/").last() {
                                let clean: String = location
                                    .chars()
                                    .take_while(|c| {
                                        c.is_ascii_alphanumeric() || "-_.:".contains(*c)
                                    })
                                    .take(140)
                                    .collect();
                                record(&format!("    at assets/{clean}"));
                            }
                        }
                    }
                }
            }
            return Ok(json!(true));
        }
        Action::Health => "health",
        Action::Backup => "backup",
        Action::Trace => "trace",
        Action::Workbook => "workbook",
        Action::Support => "support",
        Action::Manual => "manual",
        Action::State => "state",
        Action::Prefs => "prefs",
        Action::Models => "models",
        Action::Cancel => "cancel",
        Action::Raw => "raw",
        Action::Link => "link",
        Action::Folder => "folder",
        Action::Start => {
            let ids = data["gpus"].as_array().ok_or("Missing selection")?;
            if tool != "API"
                && tool != "llmservebench"
                && (ids.is_empty()
                    || ids.len() > 3
                    || ids.iter().any(|x| {
                        !x.as_str()
                            .is_some_and(|s| s.starts_with("GPU-") && s.len() == 40)
                    }))
            {
                return Err("Select available GPUs.".into());
            }
            if !data["port"]
                .as_u64()
                .is_some_and(|n| (1024..=65535).contains(&n))
            {
                return Err("Invalid port".into());
            }
            if data["mixed"] == true && ids.len() > 1 && data["mode"] == "Shared" {
                approved=confirm(&format!("Share this workload across the selected GPUs?\nThe display card uses PCIe x1. VRAM pressure can disrupt the desktop and slow inference.\n{}\nThis applies to this launch only.",json!(ids)));
                if !approved {
                    return Err("Launch cancelled.".into());
                }
            }
            if tool == "gpu-bench" && !confirm("Start the GPU load test? Compute and memory tests can fully load the selected cards. Supervise this run and stop if needed.") {
                return Err("Load test cancelled.".into());
            }
            "start"
        }
        Action::Register | Action::Model | Action::Import | Action::Scan => {
            let d = FileDialog::new();
            let (method, path) = match action {
                Action::Scan => {
                    let d = if std::path::Path::new(r"D:\MODELS").is_dir() {
                        d.set_directory(r"D:\MODELS")
                    } else {
                        d
                    };
                    (
                        "scan",
                        d.set_title("Scan a local folder for model files")
                            .pick_folder(),
                    )
                }
                Action::Import => (
                    "import",
                    d.add_filter("Results", &["json", "csv"]).pick_file(),
                ),
                Action::Model => {
                    let d = if std::path::Path::new(r"D:\MODELS").is_dir() {
                        d.set_directory(r"D:\MODELS")
                    } else {
                        d
                    };
                    (
                        "model",
                        if tool == "ExLlamaV3" {
                            d.pick_folder()
                        } else {
                            d.add_filter("Local models", &["gguf", "ninfer"])
                                .pick_file()
                        },
                    )
                }
                Action::Register if data["candidate"].is_string() => ("register",data["candidate"].as_str().map(PathBuf::from)),
                _ => (
                    "register",
                    d.add_filter(
                        "Application",
                        if tool == "ExLlamaV3" {
                            &["py"]
                        } else {
                            &["exe"]
                        },
                    )
                    .pick_file(),
                ),
            };
            let Some(path) = path else {
                return Ok(Value::Null);
            };
            if method=="register" && !confirm(&format!("Trust this installed build and its local dependencies for {tool}?\n{}\nRegister only software you trust.",path.display())){return Ok(Value::Null)}
            data = json!({"tool":tool,"path":path});
            method
        }
        Action::Native => {
            if !confirm("Open the registered native application? Native settings and GPU placement are managed by that application. No automated guard or verified score applies."){return Ok(Value::Null)}
            "native"
        }
        Action::Install => {
            if tool == "llmservebench" {
                if data["reopen"] != true && !confirm("Download and verify llmservebench and its Python dependencies from GitHub and PyPI? The live dashboard opens in your browser on this computer.") {return Ok(Value::Null)}
            } else if !confirm(&format!("Download and verify the pinned {tool} package from GitHub? Existing builds and models will be preserved.")){return Ok(Value::Null)}
            "install"
        }
        Action::Export => {
            let ext = match data["format"].as_str() {
                Some("csv") => "csv",
                Some("json") => "json",
                Some("svg") => "svg",
                _ => return Err("Unsupported format".into()),
            };
            let Some(path) = FileDialog::new()
                .set_file_name(format!("Benchmark-Results.{ext}"))
                .add_filter("Export", &[ext])
                .save_file()
            else {
                return Ok(Value::Null);
            };
            if path.extension().and_then(|x| x.to_str()) != Some(ext) {
                return Err("Keep the original file extension.".into());
            }
            std::fs::write(path, data["text"].as_str().ok_or("Missing export")?)
                .map_err(|e| e.to_string())?;
            return Ok(json!(true));
        }
    };
    let mut guard = bridge.lock().map_err(|_| "Worker unavailable")?;
    if guard.is_none() {
        *guard = Some(Worker::spawn()?);
    }
    let mut result = guard
        .as_mut()
        .unwrap()
        .send(json!({"schema":1,"op":op,"data":data,"confirmed":approved}))?;
    if op == "state" {
        result["initial"] = json!(NAV.lock().unwrap().take());
    }
    Ok(result)
}
#[tauri::command]
async fn request(
    app: tauri::AppHandle,
    action: Action,
    data: Value,
    state: tauri::State<'_, Bridge>,
) -> Result<Value> {
    if matches!(action, Action::Detach) {
        if let Some(w) = app.get_webview_window("monitor") {
            w.unminimize().map_err(|e| e.to_string())?;
            w.set_focus().map_err(|e| e.to_string())?;
        } else {
            tauri::WebviewWindowBuilder::new(
                &app,
                "monitor",
                tauri::WebviewUrl::App("index.html#monitor".into()),
            )
            .title("Resource monitor · AI Benchmark")
            .inner_size(940.0, 750.0)
            .min_inner_size(480.0, 420.0)
            .always_on_top(true)
            .build()
            .map_err(|e| e.to_string())?;
        }
        return Ok(json!(true));
    }
    let bridge = state.inner().clone();
    tauri::async_runtime::spawn_blocking(move || run(action, data, bridge))
        .await
        .map_err(|e| e.to_string())?
}
fn main() {
    diagnostics();
    let bridge: Bridge = Arc::new(Mutex::new(None));
    *NAV.lock().unwrap() = std::env::args().nth(1);
    record("Starting Tauri and WebView2");
    let result = tauri::Builder::default()
        .setup(|_| {
            record("Tauri setup complete");
            Ok(())
        })
        .on_page_load(|_, payload| {
            record(&format!("WebView2 page {:?}", payload.event()));
        })
        .plugin(tauri_plugin_single_instance::init(|app, args, _cwd| {
            if let Some(target @ ("history" | "repair")) = args.get(1).map(String::as_str) {
                *NAV.lock().unwrap() = Some(target.to_owned());
            }
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }))
        .on_window_event(|window, event| {
            if window.label() == "main" && matches!(event, tauri::WindowEvent::Destroyed) {
                if let Some(w) = window.get_webview_window("monitor") {
                    let _ = w.close();
                }
            }
        })
        .manage(bridge)
        .invoke_handler(tauri::generate_handler![request])
        .run(tauri::generate_context!());
    match result {
        Ok(()) => record("Desktop host exited normally"),
        Err(e) => {
            record(&format!("Desktop / WebView2 initialization failed: {e}"));
            panic!("Desktop host failed");
        }
    }
}
