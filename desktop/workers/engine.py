"""Obsidian local worker. Only accepts one versioned request per stdin line."""

from contextlib import closing
import csv, ctypes, datetime, hashlib, http.client, io, json, math, os, re, shutil, signal
import socket, sqlite3, statistics, subprocess as sp, sys, tempfile, threading, time
import urllib.request, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import resources, suite, live_bench
MONITOR = resources.Collector()
CAT = {t["id"]: t for t in json.loads((BASE / "Catalog.json").read_text())}
PINS = json.loads((BASE / "pins.json").read_text())
WIN = os.name == "nt"
FLAGS = 0x08000000 if WIN else 0
ROOT = BASE.parent / "Data"
LOCK = threading.RLock()
JOBS = {}
SYSTEM = {"gpus": [], "cpu": "Scanning…"}
LOOP = "127.0.0.1"
BENCH = "llama-bench"
LLAMA = ("llama", "QwenEngine", "Ampere", "DFlash")
KOB = ("KoboldCpp", "KoboldVariants")
SERVERS = (*LLAMA, *KOB, "Ninfer", "ExLlamaV3", "Ollama")
GPU = "gpu-bench"
CLIENT = "llmservebench"
ENDPOINTS = ("API", CLIENT)
NATIVE = {
    "MLPerf": "mlperf-client.exe",
    "HWiNFO": "hwinfo64.exe",
    "3DMark": "3dmark.exe",
    "GeekbenchAI": "geekbench ai.exe",
    "OCCT": "occt.exe",
    "AIDA64": "aida64.exe",
    "Procyon": "procyon.exe",
    "LMStudio": "lm studio.exe",
    "KoboldCpp": "koboldcpp.exe",
}
BINS = {
    **NATIVE,
    "Ollama": "ollama.exe",
    GPU: "gpu_bench.exe",
    CLIENT: "llmservebench.exe",
    **dict.fromkeys(LLAMA, "llama-server.exe"),
    **dict.fromkeys(KOB, "koboldcpp.exe"),
    "Ninfer": "ninfer-serve.exe",
    BENCH: "llama-bench.exe",
    "nvbandwidth": "nvbandwidth.exe",
    "ExLlamaV3": "main.py",
}
LIMITS = dict(
    port=(1024, 65535),
    prompt=(1, 262144),
    generation=(1, 8192),
    repeats=(1, 100),
    layers=(1, 999),
    batch=(1, 8192),
    ubatch=(1, 8192),
    threads=(1, 128),
    context=(256, 262144),
    parallel=(1, 8),
    temperature=(50, 90),
    reserve=(0, 10000),
    timeout=(1, 1440),
    buffer=(1, 4096),
    duration=(0, 1440),
    cooldown=(0, 600),
)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def dump(a):
    return json.dumps(a, ensure_ascii=True, allow_nan=False)


def safe(s):
    s = re.sub(r'(?i)bearer\s+[^\s",]+', "[redacted]", str(s))
    return re.sub(
        r'(?i)(bearer\s+|(?:key|token|secret|password|authorization)["\s:=]+)[^\s",]+',
        r"\1[redacted]",
        str(s),
    )[:4000]


def logs():
    return Path(os.environ["AI_BENCH_LOGS"]) if os.environ.get("AI_BENCH_LOGS") else ROOT / "logs"


def prune():
    # Only remove app-generated filenames under known tool and UUID directories.
    cutoff = time.time() - 30 * 86400
    for tool in BINS:
        parent = logs() / "apps" / tool
        if not parent.is_dir() or parent.is_symlink() or (WIN and parent.is_junction()):
            continue
        for run_dir in parent.iterdir():
            if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}",run_dir.name):
                continue
            if not run_dir.is_dir() or run_dir.is_symlink() or (WIN and run_dir.is_junction()):
                continue
            for path in run_dir.iterdir():
                if re.fullmatch(r"(?:\d+-(?:stdout|stderr)\.txt|telemetry\.jsonl)",path.name):
                    if path.is_file() and not path.is_symlink() and path.stat().st_mtime < cutoff:
                        path.unlink()
            if not any(run_dir.iterdir()):
                run_dir.rmdir()


def log(event, detail=""):
    try:
        with LOCK:
            p = logs() / "launcher/events.jsonl"
            p.parent.mkdir(parents=True,exist_ok=True)
            if p.exists() and p.stat().st_size > 2_000_000:
                for i in range(4,0,-1):
                    src = p if i==1 else p.with_suffix(f".jsonl.{i-1}")
                    if src.exists():
                        src.replace(p.with_suffix(f".jsonl.{i}"))
            with p.open("a", encoding="utf8") as f:
                f.write(dump(dict(time=now(),pid=os.getpid(),event=event,detail=safe(detail)))+"\n")
    except OSError:
        print("Cannot write diagnostic event",file=sys.stderr,flush=True)


def failure(event, exc):
    import traceback
    frames = [f"{Path(frame.filename).name}:{frame.lineno} {frame.name}"
              for frame in traceback.extract_tb(exc.__traceback__)[-25:]]
    log(event, f"{type(exc).__name__} · {' > '.join(frames)} · {safe(exc)[:400]}")


def events():
    try:
        lines = (logs() / "launcher/events.jsonl").read_text(encoding="utf8",errors="replace").splitlines()
        valid=[]
        for line in lines[-150:]:
            try:
                if isinstance(json.loads(line),dict):
                    valid.append(line)
            except ValueError:
                continue
        return valid[::-1]
    except OSError:
        return []


def db():
    return sqlite3.connect(ROOT / "history.db", timeout=8)


def init(path):
    global ROOT
    ROOT = Path(path)
    log("Worker initializing", sys.version.split()[0])
    try:
        prune()
    except OSError as e:
        failure("Log retention",e)
    for n in ("results", "tools"):
        (ROOT / n).mkdir(exist_ok=True, parents=True)
    with closing(db()) as c, c:
        ver = c.execute("pragma user_version").fetchone()[0]
        check(ver <= 1, "This database needs a newer app.")
        if not ver:
            if c.execute("select count(*) from sqlite_master").fetchone()[0]:
                with closing(sqlite3.connect(
                    ROOT / ("backup-" + uuid.uuid4().hex + ".db")
                )) as bak:
                    c.backup(bak)
            c.executescript("""begin immediate;
            create table if not exists runs(id text primary key,body text);
            create table if not exists prefs(key text primary key,body text);
            pragma user_version=1; commit;""")
        for k, b in c.execute("select id,body from runs").fetchall():
            r = json.loads(b)
            if r["status"] == "Running":
                r.update(
                    status="Interrupted",
                    message="The previous session closed during this run.",
                )
                c.execute("update runs set body=? where id=?", (dump(r), k))
    log("Startup", "0.10.0 / " + sys.platform)


def get(k, default=None):
    with closing(db()) as c, c:
        v = c.execute("select body from prefs where key=?", (k,)).fetchone()
    return json.loads(v[0]) if v else default


def put(k, v):
    with closing(db()) as c, c:
        c.execute("insert or replace into prefs values(?,?)", (k, dump(v)))


def history():
    with closing(db()) as c, c:
        rows = [
            json.loads(b)
            for b, in c.execute("select body from runs order by rowid desc")
        ]
    # Preserve earlier records on disk, but don't rank legacy endurance results.
    for r in rows:
        if r.get("verified") and r.get("passes", 0) > 1 and not r.get("passEvidence"):
            r.update(
                verified=False, message="Legacy run without per-pass GPU evidence."
            )
    return rows


def local(path):
    p = Path(path)
    check(
        p.is_absolute() and not str(p).startswith("\\\\"),
        "Choose an absolute path on a local disk.",
    )
    if WIN:
        check(
            ctypes.windll.kernel32.GetDriveTypeW(p.anchor) == 3,
            "Choose a fixed local drive.",
        )
    p = p.resolve(strict=True)
    check(not str(p).startswith("\\\\"), "Network paths are disabled.")
    return p


def sha(p, stop=None):
    h = hashlib.sha256()
    with p.open("rb") as f:
        while block := f.read(4194304):
            if stop and stop.is_set():
                raise InterruptedError("Cancelled")
            h.update(block)
    return h.hexdigest()


def model_files(base):
    root = local(base)
    check(root.is_dir(), "Choose a local model folder.")
    found = []
    visited = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        visited += 1
        if visited > 5000 or len(found) >= 1000:
            break
        parent = Path(parent)
        dirs[:] = [
            n
            for n in dirs
            if not n.startswith(".")
            and not (parent / n).is_symlink()
            and not (WIN and (parent / n).is_junction())
        ]
        if "config.json" in files and any(n.endswith(".safetensors") for n in files):
            found.append(dict(path=str(parent), kind="EXL3 candidate"))
        for n in files:
            if len(found) >= 1000:
                break
            f = parent / n
            if (
                f.suffix.lower() not in (".gguf", ".ninfer")
                or "mmproj" in n.lower()
                or f.is_symlink()
            ):
                continue
            m = re.search(r"-(\d{5})-of-\d{5}\.gguf$", n, re.I)
            if m and m[1] != "00001":
                continue
            found.append(dict(path=str(f), kind=f.suffix[1:].upper()))
    found.sort(key=lambda v: v["path"].lower())
    put("paths", sorted(set(get("paths", []) + [x["path"] for x in found])))
    put("catalog", found)
    return f"{len(found)} local model candidates · up to 1,000 listed"


def fingerprint(p, stop):
    m = re.fullmatch(r"(.*)-(\d{5})-of-(\d{5})(\.gguf)", p.name, re.I)
    if not m:
        return sha(p, stop)
    count = int(m[3])
    check(
        m[2] == "00001" and 1 <= count <= 1024,
        "Choose the first shard of the GGUF model.",
    )
    hashes = []
    for i in range(1, count + 1):
        part = p.parent / f"{m[1]}-{i:05d}-of-{m[3]}{m[4]}"
        check(
            part.is_file() and not part.is_symlink(),
            f"Missing or linked GGUF shard {i}.",
        )
        with part.open("rb") as f:
            check(f.read(4) == b"GGUF", f"Invalid GGUF shard {i}.")
        hashes.append(sha(part, stop))
    return hashlib.sha256("".join(hashes).encode()).hexdigest()


def register(t, path, version="Local"):
    p = local(path)
    check(p.is_file() and p.name.lower() == BINS[t], "Choose " + BINS[t])
    if t == "ExLlamaV3":
        check(
            (p.parent / "common/tabby_config.py").is_file()
            and (p.parent / ".venv/Scripts/python.exe").is_file(),
            "Select TabbyAPI main.py beside its .venv and common folders.",
        )
    entry = dict(path=str(p), sha=sha(p), version=version)
    with LOCK:
        allbuilds = get("builds", {})
        items = allbuilds.get(t, [])
        allbuilds[t] = [entry] + [i for i in items if i["path"] != str(p)]
        put("builds", allbuilds)
    log("Registered", t + " " + entry["sha"])
    return entry


def binary(t, signature):
    found = next(
        (x for x in get("builds", {}).get(t, []) if x["sha"] == signature), None
    )
    check(found, "Register the requested build first.")
    p = local(found["path"])
    check(
        p.name.lower() == BINS[t] and sha(p) == signature,
        "Executable changed. Review and register it again.",
    )
    return p


def install(t, j):
    key = "llama" if t in (BENCH, "DFlash") else t
    spec = PINS[key]
    dest = ROOT / "tools" / key
    dest.mkdir(exist_ok=True)
    total = sum(a["size"] for a in spec["assets"])
    done = 0
    check(
        shutil.disk_usage(dest).free > total * 5,
        "Insufficient free disk space for staging.",
    )
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp) / "ready"
        stage.mkdir()
        for a in spec["assets"]:
            f = Path(tmp) / a["url"].split("/")[-1]
            with urllib.request.urlopen(a["url"], timeout=30) as response, f.open(
                "xb"
            ) as out:
                check(response.url.startswith("https://"), "Insecure redirect.")
                while block := response.read(1048576):
                    if j["stop"].is_set():
                        raise InterruptedError
                    done += len(block)
                    check(done <= total, "Unexpected download size.")
                    out.write(block)
                    j["message"] = f"Downloading {done*100//total}%"
            j["message"] = "Checking SHA-256"
            check(
                f.stat().st_size == a["size"] and sha(f) == a["sha"],
                "Download integrity check failed.",
            )
            if f.suffix == ".zip":
                with zipfile.ZipFile(f) as z:
                    check(
                        sum(i.file_size for i in z.infolist()) < total * 4,
                        "Unexpected archive size.",
                    )
                    for i in z.infolist():
                        if j["stop"].is_set():
                            raise InterruptedError
                        check(
                            (stage / i.filename).resolve().is_relative_to(stage)
                            and ":" not in i.filename,
                            "Invalid archive path.",
                        )
                        z.extract(i, stage)
            else:
                f.rename(stage / f.name)
        final = dest / (spec["version"] + "-" + uuid.uuid4().hex[:8])
        targets = ("llama", BENCH, "DFlash") if key == "llama" else (key,)
        files = {k: next(stage.rglob(BINS[k]), None) for k in targets}
        check(all(files.values()), "Missing expected executable in archive.")
        if key == "llama":
            for lib in stage.rglob("*.dll"):
                target = files[key].parent / lib.name
                if not target.exists():
                    shutil.copy2(lib, target)
        stage.rename(final)
        for k, p in files.items():
            register(k, final / p.relative_to(stage), spec["version"])
    log("Install complete", key + " " + spec["version"])


def smi(query):
    path = (
        Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/nvidia-smi.exe"
        if WIN
        else "nvidia-smi"
    )
    s = sp.check_output(
        [str(path), query, "--format=csv,noheader,nounits"],
        stderr=sp.DEVNULL,
        creationflags=FLAGS,
        timeout=4,
    )
    return list(
        csv.reader(s.decode(errors="replace").splitlines(), skipinitialspace=True)
    )


def inventory():
    keys = "name uuid bus total used free util temp watts gen width maxGen maxWidth driver".split()
    rows = smi(
        "--query-gpu=name,uuid,pci.bus_id,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu,power.draw,pcie.link.gen.current,pcie.link.width.current,pcie.link.gen.max,pcie.link.width.max,driver_version"
    )
    return sorted(
        [
            dict(
                zip(
                    keys,
                    [
                        (
                            v.strip()
                            if i < 3 or i == 13
                            else (
                                float(v)
                                if re.fullmatch(r"\d+(?:\.\d+)?", v.strip())
                                else None
                            )
                        )
                        for i, v in enumerate(row)
                    ],
                    strict=True,
                )
            )
            for row in rows
        ],
        key=lambda g: g["bus"],
    )


def monitor():
    global SYSTEM
    last = None
    previous = None
    try:
        MONITOR.settings = resources.validate(get("monitor", {}))
    except Exception as e:
        failure("Invalid monitor preferences", e)
    while True:
        tick=time.monotonic()
        s = {"cpu": os.getenv("PROCESSOR_IDENTIFIER", "CPU"), "gpus": []}
        try:
            if WIN:
                import winreg

                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                ) as k:
                    s["cpu"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
                m = (ctypes.c_ulonglong * 8)()
                m[0] = 64
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                    s.update(
                        ram=round(m[1] / 2**30, 1), used=round((m[1] - m[2]) / 2**30, 1)
                    )
                a, b, c = (ctypes.c_ulonglong() for _ in range(3))
                if ctypes.windll.kernel32.GetSystemTimes(
                    ctypes.byref(a), ctypes.byref(b), ctypes.byref(c)
                ):
                    cur = (a.value, b.value + c.value)
                    if last and cur[1] > last[1]:
                        s["util"] = round(
                            100 * (1 - (cur[0] - last[0]) / (cur[1] - last[1]))
                        )
                    last = cur
            s["gpus"] = inventory()
        except Exception as e:
            s["warning"] = safe(e)
        signature = (s.get("warning"),[(g["name"],g["bus"],g["driver"]) for g in s["gpus"]])
        if signature != previous:
            if s.get("warning"):
                log("NVIDIA detection failed", s["warning"])
            else:
                log("Hardware inventory",dump(dict(cpu=s["cpu"],ram=s.get("ram"),gpu=signature[1])))
            previous = signature
        s["sampled"] = time.time()
        try:
            MONITOR.sample(s,smi,logs(),log)
        except Exception as e:
            failure("Resource sampling failed",e)
            with MONITOR.lock:
                MONITOR.latest={"notes":["Sampler unavailable. See launcher events."]}
        SYSTEM = s
        MONITOR.signal.wait(max(.1,MONITOR.settings["interval"]-(time.monotonic()-tick)))
        MONITOR.signal.clear()


def select(ids, devices, confirmed=False):
    check(1 <= len(ids) <= 3 and len(set(ids)) == len(ids), "Select 1–3 distinct GPUs.")
    result = []
    for i in ids:
        m = [g for g in devices if g["uuid"] == i]
        check(
            len(m) == 1 and re.fullmatch(r"GPU-[a-fA-F0-9-]{36}", i),
            "GPU missing or invalid. Refresh the selection.",
        )
        check(
            m[0]["name"] in ("NVIDIA GeForce RTX 3090", "NVIDIA GeForce RTX 4070"),
            "Unsupported card.",
        )
        result += m
    check(
        len(set(g["name"] for g in result)) == 1 or confirmed,
        "Mixed GPU launch needs fresh confirmation.",
    )
    return result


def guard(gpus, s):
    for g in gpus:
        if s.get("powerStop"):
            check(
                g.get("watts") is not None and g["watts"] < s["powerStop"],
                "Wattage stop threshold reached or sensor missing.",
            )
        check(
            g["temp"] is not None and g["temp"] < s["temperature"],
            "Temperature limit reached or sensor missing.",
        )
        check(
            g["free"] is not None
            and g["free"] >= (s["reserve"] if "4070" in g["name"] else 128),
            "VRAM reserve reached or sensor missing.",
        )


def validate(s):
    check(isinstance(s.get("gpus"), list), "Invalid device selection.")
    check(s["tool"] in CAT or s["tool"] == "API", "Unknown tool.")
    for k, (lo, hi) in LIMITS.items():
        check(
            type(s[k]) is int and lo <= s[k] <= hi,
            f"{k} must be an integer between {lo} and {hi}.",
        )
    for key, default, lo, hi in [
        ("powerStop", 0, 0, 650),
        ("draftTokens", 3, 1, 32),
        ("stressSeconds", 10, 1, 180),
    ]:
        val = s.get(key, default)
        check(
            type(val) is int and lo <= val <= hi,
            f"{key} must be an integer from {lo} to {hi}.",
        )
    check(s["phase"] in ("PRE", "POST", "Diagnostic"), "Unknown phase.")
    check(s["mode"] in ("Shared", "Sweep", "Independent"), "Unknown device mode.")
    check(
        len(s["notes"]) < 2001 and len(s["experiment"]) <= 120,
        "Shorten the notes or experiment.",
    )


def ollama_env(s):
    check(
        s["flash"] in ("auto", "on", "off")
        and s["kv"] in ("default", "q8_0", "f16", "q4_0"),
        "Invalid Ollama cache settings.",
    )
    check(
        s["kv"] not in ("q8_0", "q4_0") or s["flash"] == "on",
        "Switch flash attention on for quantized Ollama KV.",
    )
    env = dict(
        OLLAMA_HOST=f"127.0.0.1:{s['port']}",
        OLLAMA_NO_CLOUD="1",
        OLLAMA_NUM_PARALLEL=str(s["parallel"]),
        OLLAMA_CONTEXT_LENGTH=str(s["context"]),
        OLLAMA_VULKAN="0",
    )
    if s["flash"] != "auto":
        env["OLLAMA_FLASH_ATTENTION"] = "1" if s["flash"] == "on" else "0"
    if s["kv"] != "default":
        env["OLLAMA_KV_CACHE_TYPE"] = s["kv"]
    if WIN and Path(r"D:\MODELS\Ollama").is_dir():
        env["OLLAMA_MODELS"] = r"D:\MODELS\Ollama"
    return env


def draft_file(s, p):
    check(
        s.get("draftModel") in get("paths", []),
        "Choose a matching draft GGUF via Browse.",
    )
    d = local(s["draftModel"])
    check(
        d.is_file()
        and d.suffix.lower() == ".gguf"
        and "mmproj" not in d.name.lower()
        and not d.samefile(p),
        "Choose a separate GGUF draft model.",
    )
    with d.open("rb") as f:
        check(f.read(4) == b"GGUF", "Invalid draft GGUF header.")
    return d


def arguments(s, gpus, p, folder=None):
    t = s["tool"]
    n = len(gpus)
    port = str(s["port"])
    ctx = str(s["context"])
    host = ["--host", LOOP, "--port", port]
    model = str(p)
    if t == "Ollama":
        return ["serve"]
    if t == GPU:
        check(n == 1, "Choose one card per process or use Sweep.")
        return [
            "--devices",
            "0",
            "--precisions",
            "fp32,bf16,fp16",
            "--matrix",
            "4096",
            "--compute-iters",
            "10",
            "--mem",
            "20%",
            "--seconds",
            str(s.get("stressSeconds", 10)),
            "--report",
            str(folder / "gpu.json"),
        ]
    if t == CLIENT:
        name = s["model"]
        check(
            isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./:+@ -]{0,255}", name),
            "Unsupported model identifier. Use the built-in endpoint test.",
        )
        return [
            "run",
            "--base-url",
            f"http://127.0.0.1:{port}/v1",
            "--model",
            name,
            "--parallel",
            str(s["parallel"]),
            "--max-tokens",
            str(s["generation"]),
            "--runs",
            str(s["repeats"]),
            "--parallel-runs",
            str(s["repeats"]),
            "--prefill-tokens",
            str(s["prompt"]),
            "--out",
            str(folder / "endpoint.json"),
        ]
    if t == "nvbandwidth":
        check(
            s["test"]
            in (
                "host_to_device_memcpy_ce",
                "device_to_host_memcpy_ce",
                "device_to_device_memcpy_read_ce",
            ),
            "Unknown transfer.",
        )
        check(
            n == (2 if s["test"].startswith("device_to_device") else 1),
            "Choose one GPU for host transfers or a pair for peer transfers.",
        )
        return [
            "--testcase",
            s["test"],
            "--bufferSize",
            str(s["buffer"]),
            "--testSamples",
            str(s["repeats"]),
        ]
    if t == "Ninfer":
        check(
            n == 1 and "3090" in gpus[0]["name"] and p.suffix.lower() == ".ninfer",
            "NInfer requires one 3090 and a .ninfer file.",
        )
        args = [
            model,
            *host,
            "--device",
            "0",
            "--max-context",
            ctx,
            "--max-concurrency",
            str(s["parallel"]),
        ]
        spec = s.get("spec", "none")
        check(
            spec in ("none", "dflash", "dflash2", "mtp"),
            "Unsupported NInfer speculation.",
        )
        if spec != "none":
            args += ["--spec", spec, "--draft-tokens", str(s.get("draftTokens", 3))]
        check(
            s["kv"]
            in ("default", "bf16", "int8", "fp8", "rk8v4", "rk4v4", "nvfp4", "k8v4"),
            "Unsupported NInfer KV type.",
        )
        if s["kv"] != "default":
            args += ["--kv-dtype", s["kv"]]
        return args
    if t == "ExLlamaV3":
        check(
            p.is_dir()
            and (p / "config.json").is_file()
            and any(p.glob("*.safetensors")),
            "Select the EXL3 model directory.",
        )
        config = json.loads((p / "config.json").read_text(encoding="utf8"))
        check(
            "exl3" in dump(config.get("quantization_config", {})).lower()
            or "exl3" in p.name.lower(),
            "EXL3 format could not be identified.",
        )
        check(s["split"] in ("layer", "tensor"), "Unsupported parallel mode.")
        return [
            *host,
            "--model-dir",
            str(p.parent),
            "--model-name",
            p.name,
            "--max-seq-len",
            ctx,
            "--tensor-parallel",
            str(s["split"] == "tensor").lower(),
            "--gpu-split-auto",
            "true",
        ]
    check(
        p.suffix.lower() == ".gguf" and "mmproj" not in p.name.lower(),
        "Select a GGUF language model.",
    )
    with p.open("rb") as f:
        check(f.read(4) == b"GGUF", "Invalid GGUF header.")
    ratio = s["ratio"].strip().split(":") if s["ratio"].strip() else ["1"] * n
    check(
        len(ratio) == n
        and all(
            re.fullmatch(r"\d{1,4}(\.\d{1,3})?", x) and float(x) > 0 for x in ratio
        ),
        "Enter one positive ratio per selected GPU, in selection order.",
    )
    check(s["split"] in ("layer", "tensor"), "Unsupported split algorithm.")
    if t in KOB:
        args = [
            "--model",
            model,
            "--usecuda",
            "--gpulayers",
            str(s["layers"]),
            "--contextsize",
            ctx,
            "--batchsize",
            str(s["batch"]),
            *host,
        ]
        if n > 1:
            args += ["--splitmode", s["split"], "--tensor_split", *ratio]
        if s["kv"] != "default":
            check(s["kv"] in ("f16", "q8_0", "q4_0"), "Unsupported KV format.")
            args += ["--quantkv", s["kv"]]
        return args
    check(s["ubatch"] <= s["batch"], "Microbatch exceeds batch size.")
    args = [
        "-m",
        model,
        "-ngl",
        str(s["layers"]),
        "-b",
        str(s["batch"]),
        "-ub",
        str(s["ubatch"]),
        "-t",
        str(s["threads"]),
    ]
    if t == BENCH:
        args += [
            "-p",
            str(s["prompt"]),
            "-n",
            str(s["generation"]),
            "-r",
            str(s["repeats"]),
            "-o",
            "json",
        ]
    else:
        args += [*host, "-c", ctx, "-np", str(s["parallel"])]
    if n > 1:
        args += ["-sm", s["split"], "-ts", ("/" if t == BENCH else ",").join(ratio)]
    if s["flash"] != "auto":
        check(s["flash"] in ("on", "off"), "Invalid flash setting.")
        args += ["-fa", s["flash"]]
    if s["kv"] != "default":
        check(s["kv"] in ("f16", "q8_0", "q4_0"), "Invalid KV precision.")
        args += ["-ctk", s["kv"], "-ctv", s["kv"]]
    spec = s.get("spec", "draft-dflash" if t == "DFlash" else "none")
    if t == "DFlash":
        check(
            spec in ("draft-dflash", "draft-dflash2"),
            "Select a supported DFlash method.",
        )
        args += ["--spec-draft-model", str(draft_file(s, p))]
    elif spec != "none":
        check(t in LLAMA and spec == "draft-mtp", "Unsupported speculative mode.")
    if spec != "none":
        args += [
            "--spec-type",
            spec,
            "--spec-draft-n-max",
            str(s.get("draftTokens", 3)),
        ]
    return args


def auth(key):
    check(
        isinstance(key, str)
        and len(key) <= 2048
        and all(32 <= ord(c) < 127 for c in key),
        "Invalid API key format.",
    )
    return {"Authorization": "Bearer " + key} if key else {}


def models(port, key=""):
    check(type(port) == int and 1024 <= port <= 65535, "Invalid local port.")
    c = http.client.HTTPConnection(LOOP, port, timeout=3)
    try:
        c.request("GET", "/v1/models", headers=auth(key))
        r = c.getresponse()
        check(
            r.status == 200,
            f"Model list returned HTTP {r.status}. Check server and authentication.",
        )
        return [
            x["id"]
            for x in json.loads(r.read(2000000))["data"]
            if isinstance(x.get("id"), str)
        ][:500]
    finally:
        c.close()


def api(s, stop, key=""):
    start = time.monotonic()
    c = http.client.HTTPConnection(LOOP, s["port"], timeout=30)
    prompt = (
        "Summarize this sequence of numbers in plain English and explain how to check the sum.\n"
        + " 1234" * s["prompt"]
    )
    try:
        c.request(
            "POST",
            "/v1/chat/completions",
            dump(
                dict(
                    model=s["model"],
                    messages=[dict(role="user", content=prompt)],
                    temperature=0,
                    max_tokens=s["generation"],
                    stream=True,
                    stream_options={"include_usage": True},
                )
            ),
            {"Content-Type": "application/json", **auth(key)},
        )
        r = c.getresponse()
        check(
            r.status == 200,
            f"Generation returned HTTP {r.status}. Check streaming usage support.",
        )
        first = None
        usage = {}
        done = False
        for line in r:
            if stop.is_set():
                raise InterruptedError
            check(len(line) < 2**20, "Oversized event.")
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                done = True
                break
            e = json.loads(data)
            check("error" not in e, "Generation error.")
            if e.get("usage"):
                usage = e["usage"]
            for choice in e.get("choices", []):
                if choice.get("delta", {}).get("content") and not first:
                    first = time.monotonic()
        end = time.monotonic()
        check(done and first, "Incomplete stream or empty response.")
        tokens = usage.get("completion_tokens")
        return dict(
            ttft=(first - start) * 1000,
            latency=(end - start) * 1000,
            tokens=tokens,
            input=usage.get("prompt_tokens"),
            rate=tokens / (end - start) if tokens else None,
        )
    finally:
        c.close()


def vendor_metrics(t, data, s):
    result = {}

    def add(k, v, scale=1):
        if v is None:
            return
        check(
            type(v) in (float, int)
            and math.isfinite(v * scale)
            and v >= 0
            and k not in result,
            "Invalid vendor measurement.",
        )
        result[k] = v * scale

    if t == GPU:
        devices = data.get("devices", [])
        check(
            len(devices) == 1 and devices[0].get("cuda_index") == 0,
            "Unexpected CUDA device report.",
        )
        dev = devices[0]
        for row in dev.get("compute", []):
            precision = row.get("precision")
            if (
                precision in ("fp32", "fp16", "bf16")
                and row.get("throughput_unit") == "TFLOP/s"
            ):
                add(precision, row.get("throughput"))
        mem = dev.get("memory") or {}
        add("bandwidth", mem.get("d2d_bandwidth_gbs"))
        add("streaming", mem.get("streaming_bandwidth_gbs"))
    elif t == CLIENT:
        targets = data.get("targets", {})
        check(len(targets) == 1, "Expected one server result.")
        record = next(iter(targets.values()))
        check(
            not record.get("error") and record.get("model") == s["model"],
            "Endpoint test failed or reported a different model.",
        )
        phases = record.get("phases", {})
        single = phases.get("single") or {}
        add("decode", (single.get("gen_tok_per_s") or {}).get("median"))
        add("ttft", (single.get("ttft") or {}).get("median"), 1000)
        add(
            "prefill",
            ((phases.get("prefill") or {}).get("prompt_tok_per_s") or {}).get("median"),
        )
        level = (phases.get("parallel") or {}).get(str(s["parallel"]), {})
        if level.get("ok_requests") == level.get("requests"):
            add("aggregate", level.get("aggregate_tok_per_s"))
    check(result, "No recognized measurements. Inspect the JSON report.")
    return result


def parse(t, raw, s):
    if t == "nvbandwidth":
        vals = re.findall(r"(?im)^\s*SUM\s+\S+\s+([\d.]+)\s*$", raw)
        check(
            len(vals) == 1 and float(vals[0]) > 0,
            "No unique positive transfer result. Check raw output for peer support.",
        )
        return {"bandwidth": float(vals[0])}
    rows = json.loads(raw)
    out = {}
    for name, k, setting in [
        ("decode", "n_gen", "generation"),
        ("prefill", "n_prompt", "prompt"),
    ]:
        matches = [r for r in rows if r.get(k) == s[setting]]
        check(len(matches) == 1, "Missing or ambiguous " + name + " row.")
        row = matches[0]
        vals = row.get("samples_ts") or [row.get("avg_ts")]
        check(
            all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in vals),
            "Invalid token rate.",
        )
        if row.get("samples_ts"):
            check(len(vals) == s["repeats"], "Incomplete samples.")
        out[name] = statistics.median(vals)
        out[name + "Best"] = max(vals)
        if len(vals) > 1:
            out[name + "SD"] = statistics.stdev(vals)
    return out


def job_handle(proc):
    # Windows Job Object. Kill only processes in this job on last handle close.
    if not WIN:
        return None
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.CreateJobObjectW(None, None))
    check(h.value, "Cannot create process group.")
    info = (ctypes.c_uint32 * 36)()
    info[4] = 0x2000
    if not k.SetInformationJobObject(
        h, 9, ctypes.byref(info), 144
    ) or not k.AssignProcessToJobObject(h, ctypes.c_void_p(int(proc._handle))):
        k.CloseHandle(h)
        raise OSError("Windows denied job isolation.")
    return h


def terminate(p, h):
    if WIN:
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
        elif p.poll() is None:
            p.kill()
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    p.wait(timeout=5)


def placement_pass(rows, expected, seen_together, query_failed):
    """One concurrent observation is required for every pass, plus CUDA sample data."""
    cuda = bool(rows) and all(
        row.get("samples_ts")
        and "CUDA" in re.split(r"[^A-Z0-9]+", str(row.get("backends", "")).upper())
        for row in rows
    )
    return dict(
        observedTogether=bool(seen_together),
        queryFailed=query_failed,
        cudaSamples=cuda,
        verified=bool(expected and seen_together and not query_failed and cuda),
    )


def execute(j, r, s, folder, consent, secret):
    stop = j["stop"]
    t = s["tool"]
    ids = s["gpus"]
    validate(s)
    start = time.monotonic()

    def alive():
        if stop.is_set():
            raise InterruptedError
        check(time.monotonic() - start < s["timeout"] * 60, "Run timed out.")

    if t == "API":
        check(s["prompt"] <= 65536, "Limit synthetic prompt blocks to 65,536.")
        check(
            s["model"] in models(s["port"], secret),
            "Choose an advertised model from a live server.",
        )
        j["message"] = "Warming up"
        api(s, stop, secret)
        samples = []
        begin = time.monotonic()
        with ThreadPoolExecutor(max_workers=s["parallel"]) as pool:
            for i in range(s["repeats"]):
                alive()
                j["message"] = f"Round {i+1} of {s['repeats']}"
                samples.extend(
                    pool.map(lambda _: api(s, stop, secret), range(s["parallel"]))
                )
        alive()
        r["metrics"] = {
            k: statistics.median(a[k] for a in samples)
            for k in samples[0]
            if all(a[k] != None for a in samples)
        }
        if all(x["tokens"] is not None for x in samples):
            r["metrics"]["aggregate"] = sum(x["tokens"] for x in samples) / (
                time.monotonic() - begin
            )
        r["metrics"]["p95"] = sorted(x["latency"] for x in samples)[
            math.ceil(0.95 * len(samples)) - 1
        ]
        (folder / "samples.json").write_text(dump(samples))
        r["message"] = "Existing API server. GPU placement not independently verified."
        return
    if t == CLIENT:
        check(
            not secret, "Use the built-in endpoint test for servers that require a key."
        )
        check(
            s["model"] in models(s["port"]),
            "Choose a model advertised by this endpoint.",
        )
    check(
        t in (*SERVERS, BENCH, "nvbandwidth", GPU, CLIENT),
        "Manual tool. Import an exported result.",
    )
    j["message"] = "Validating GPU inventory"
    cards = [] if t == CLIENT else select(ids, inventory(), consent)
    guard(cards, s)
    r["devices"] = cards
    log("Runtime preflight", t+" "+r["id"])
    exe = binary(t, s["build"])
    log("Build verified",t+" "+exe.name+" "+s["build"])
    model = None
    if t not in ("nvbandwidth", GPU, CLIENT, "Ollama"):
        check(s["model"] in get("paths", []), "Choose a model using Browse.")
        model = local(s["model"])
    args = arguments(s, cards, model, folder)
    if t in SERVERS:
        with socket.socket() as sock:
            sock.bind((LOOP, s["port"]))
    runner = [str(exe)]
    if t == "ExLlamaV3":
        runner = [str(exe.parent / ".venv/Scripts/python.exe"), str(exe)]
    env = {
        **os.environ,
        "CUDA_VISIBLE_DEVICES": ",".join(ids),
        "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
    }
    if t == "Ollama":
        env.update(ollama_env(s))
    opts = dict(
        cwd=exe.parent,
        creationflags=FLAGS,
        start_new_session=not WIN,
        env=env,
        stdin=sp.DEVNULL,
    )
    j["message"] = "Checking build capabilities"
    probe = sp.run(
        [*runner, *([args[0]] if t in (CLIENT, "Ollama") else []), "--help"],
        **opts,
        capture_output=True,
        timeout=30,
    )
    helptext = (probe.stdout + probe.stderr).decode(errors="replace")
    for a in args:
        if a.startswith("-"):
            check(
                re.search(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", helptext),
                f"Build does not advertise {a}.",
            )
    if t == "Ninfer":
        for option in ("--spec", "--kv-dtype"):
            if option in args:
                value = args[args.index(option) + 1]
                check(
                    re.search(
                        r"(?<![-\w])" + re.escape(value) + r"(?![-\w])", helptext
                    ),
                    f"NInfer does not advertise {value}.",
                )
    if "--spec-type" in args:
        kind = args[args.index("--spec-type") + 1]
        check(
            re.search(r"(?<![-\w])" + re.escape(kind) + r"(?![-\w])", helptext),
            f"Build does not list {kind}. Choose a compatible server.",
        )
    if t == "DFlash":
        j["message"] = "Fingerprinting draft model"
        r["draftHash"] = fingerprint(draft_file(s, model), stop)
    if "tensor" in args:
        check(
            re.search(r"(?<![-\w])tensor(?![-_\w])", helptext),
            "Tensor split not listed by build.",
        )
    if model:
        j["message"] = "Fingerprinting model"
        if model.is_file():
            r["modelHash"] = fingerprint(model, stop)
        else:
            r["modelHash"] = hashlib.sha256(
                dump(
                    [
                        (x.name, sha(x, stop))
                        for x in sorted(model.iterdir())
                        if x.is_file()
                    ]
                ).encode()
            ).hexdigest()
    alive()
    if t != CLIENT:
        guard(select(ids, inventory(), consent), s)
    r.update(args=args, executable=str(exe))
    observed = set()
    r["passEvidence"] = []
    rounds = []
    paths = logs() / "apps" / t / r["id"]
    paths.mkdir(parents=True)
    j["message"] = "Starting process"
    measured = time.monotonic()
    while True:
        alive()
        i = len(rounds) + 1
        last_energy = None
        if i > 1:
            guard(select(ids, inventory(), consent), s)
        seen_together = False
        unknown = False
        out = paths / f"{i}-stdout.txt"
        err = paths / f"{i}-stderr.txt"
        with out.open("xb") as a, err.open("xb") as b:
            p = sp.Popen([*runner, *args], **opts, stdout=a, stderr=b)
            h = None
            try:
                h = job_handle(p)
                j["message"] = (
                    "Loading model" if t in SERVERS else f"Measuring · pass {i}"
                )
                r["pid"] = p.pid
                log("Process started",f"{t} PID {p.pid} run {r['id']}")
                live = False
                while p.poll() is None:
                    alive()
                    check(
                        max(out.stat().st_size, err.stat().st_size) < 32 * 1024**2,
                        "Output exceeded size guard.",
                    )
                    if t == CLIENT:
                        stop.wait(0.4)
                        continue
                    snap = select(ids, inventory(), consent)
                    stamp = time.monotonic()
                    with (paths / "telemetry.jsonl").open(
                        "a", encoding="utf8"
                    ) as trace:
                        trace.write(
                            dump(dict(elapsed=round(stamp - measured, 3), devices=snap))
                            + "\n"
                        )
                    if all(g.get("watts") is not None for g in snap):
                        watts = sum(g["watts"] for g in snap)
                        if last_energy and stamp - last_energy[0] < 6:
                            r["metrics"]["energyWh"] = (
                                r["metrics"].get("energyWh", 0)
                                + (last_energy[1] + watts)
                                * (stamp - last_energy[0])
                                / 7200
                            )
                        last_energy = (stamp, watts)
                    else:
                        last_energy = None
                    guard(snap, s)
                    for key, attr in [
                        ("maxTemp", "temp"),
                        ("peakVRAM", "used"),
                        ("maxPower", "watts"),
                    ]:
                        vals = [g[attr] for g in snap if g[attr] != None]
                        if vals:
                            r["metrics"][key] = max([r["metrics"].get(key, 0), *vals])
                    try:
                        active = {
                            u
                            for pid, u in smi("--query-compute-apps=pid,gpu_uuid")
                            if pid == str(p.pid)
                        }
                        if p.poll() is None:
                            observed.update(active)
                            if active == set(ids):
                                seen_together = True
                    except Exception:
                        unknown = True
                    r["observed"] = sorted(observed)
                    check(
                        observed.issubset(ids),
                        "Unexpected GPU placement. Process stopped.",
                    )
                    if t in SERVERS and not live:
                        try:
                            live = bool(models(s["port"], secret)) or t == "Ollama"
                        except Exception:
                            pass
                        if live:
                            j["message"] = "Serving on 127.0.0.1:" + str(s["port"])
                        elif time.monotonic() - measured > 300:
                            raise ValueError(
                                "No compatible model list after 5 minutes. Check server logs or authentication."
                            )
                    stop.wait(1)
                alive()
                r["exit"] = p.returncode
                check(
                    p.returncode == 0,
                    f"Process exited with code {p.returncode}. See diagnostics.",
                )
            finally:
                terminate(p, h)
        if t in SERVERS:
            raise ValueError("Server exited. Check its diagnostic log.")
        raw = out.read_text(encoding="utf8", errors="replace")
        if t in (GPU, CLIENT):
            report = folder / ("gpu.json" if t == GPU else "endpoint.json")
            check(
                report.is_file() and report.stat().st_size <= 16000000,
                "Missing or oversized benchmark report.",
            )
            rounds.append(
                vendor_metrics(t, json.loads(report.read_text(encoding="utf8")), s)
            )
            break
        rounds.append(parse(t, raw, s))
        if t == BENCH:
            output_rows = json.loads(raw)
            evidence = placement_pass(output_rows, ids, seen_together, unknown)
            r["passEvidence"].append(dict(number=i, pid=p.pid, **evidence))
            row = output_rows[0]
            r["version"] = row.get("build_commit")
            r["modelType"] = row.get("model_type")
        if time.monotonic() - measured >= s["duration"] * 60:
            break
        j["message"] = "Cooling down"
        stop.wait(
            min(
                s["cooldown"],
                max(0, s["duration"] * 60 - (time.monotonic() - measured)),
            )
        )
        alive()
        if time.monotonic() - measured >= s["duration"] * 60:
            break
    r["passes"] = len(rounds)
    r["metrics"].update({k: statistics.median(x[k] for x in rounds) for k in rounds[0]})
    r["verified"] = (
        t == BENCH
        and bool(rounds)
        and len(r["passEvidence"]) == len(rounds)
        and all(item["verified"] for item in r["passEvidence"])
    )
    r["message"] = (
        "CUDA samples and selected GPU UUIDs observed together on every pass."
        if r["verified"]
        else "Insufficient backend or placement evidence for a verified score."
    )


def run(j, s, consent, secret):
    t = s["tool"]
    key = j["id"]
    folder = ROOT / "results" / key
    folder.mkdir()
    r = dict(
        schema=1,
        id=key,
        started=now(),
        status="Running",
        tool=t,
        settings=s,
        verified=False,
        metrics={},
        observed=[],
        message="",
        app="0.10.0",
    )
    with closing(db()) as c, c:
        c.execute("insert into runs values(?,?)", (key, dump(r)))
    try:
        execute(j, r, s, folder, consent, secret)
        r["status"] = "Complete"
    except InterruptedError:
        r.update(
            status="Stopped" if t in SERVERS else "Cancelled",
            message="Stopped by user.",
        )
    except Exception as e:
        failure(t+" "+key,e)
        r.update(status="Failed", message=safe(e) or type(e).__name__)
    finally:
        r["finished"] = now()
        with closing(db()) as c, c:
            c.execute("update runs set body=? where id=?", (dump(r), key))
        (folder / "result.json").write_text(dump(r), encoding="utf8")
        log(r["status"], key + " " + t + " " + r["message"])
    return r["status"]


def submit(s, confirmed=False, download=False):
    s = s.copy()
    secret = s.pop("accessKey", "")
    auth(secret)
    t = s["tool"]
    check(t in CAT or t == "API", "Invalid tool")
    reqs = [s]
    if not download:
        validate(s)
        if t in ENDPOINTS:
            check(s["mode"] == "Shared", "Choose normal endpoint mode.")
            check(
                s.get("gpus") == [], "External endpoint cannot enforce GPU selection."
            )
        elif s["mode"] != "Shared":
            check(
                t in (BENCH, "nvbandwidth", GPU)
                and 0 < len(s["gpus"]) <= 3
                and len(set(s["gpus"])) == len(s["gpus"]),
                "Choose distinct cards for a benchmark sweep.",
            )
            reqs = [{**s, "gpus": [g], "ratio": ""} for g in s["gpus"]]
        series = s.get("series", "Single")
        check(
            series in ("Single", "Prompt sweep", "Concurrency sweep"), "Unknown series."
        )
        if series != "Single":
            check(s["mode"] != "Independent", "Use Sweep or Shared for a series.")
            check(
                (series == "Prompt sweep" and t in (BENCH, *ENDPOINTS))
                or (series == "Concurrency sweep" and t in ENDPOINTS),
                "Unsupported series.",
            )
            field, values = (
                ("prompt", [512, 2048, 8192])
                if series == "Prompt sweep"
                else ("parallel", [1, 2, 4, 8])
            )
            reqs = [
                {**request, field: v, "series": "Single", "seriesOrigin": series}
                for request in reqs
                for v in values
            ]
    with LOCK:
        for j in JOBS.values():
            check(not j.get("exclusive"),"Wait for automation to finish.")
            if download:
                check(not j.get("install"), "Another installation is active.")
            elif not j.get("install"):
                check(not (set(j["gpus"]) & set(s["gpus"])), "Selected GPU is busy.")
                if (t in SERVERS and j["tool"] in (*SERVERS, *ENDPOINTS)) or (
                    t in ENDPOINTS and j["tool"] in ENDPOINTS
                ):
                    check(s["port"] != j["port"], "Port already in use.")
        jobs = []
        group_id = str(uuid.uuid4())
        for pos, a in enumerate(reqs, 1):
            j = dict(
                group=group_id,
                position=pos,
                count=len(reqs),
                id=str(uuid.uuid4()),
                tool=t,
                stop=threading.Event(),
                message="Queued",
                modelName=Path(a.get("model","")).name,
                gpus=a.get("gpus", []),
                port=a.get("port"),
                install=download,
                started=now(),
            )
            JOBS[j["id"]] = j
            jobs.append((j, a))

        def work(pairs):
            for j, a in pairs:
                try:
                    if not j["stop"].is_set():
                        if download:
                            install(t, j)
                        else:
                            if run(j, a, confirmed, secret) == "Failed":
                                for other, _ in pairs:
                                    other["stop"].set()
                except Exception as e:
                    for other, _ in pairs:
                        other["stop"].set()
                    failure(
                        "Install error" if download else "Worker error",
                        e,
                    )
                finally:
                    with LOCK:
                        JOBS.pop(j["id"], None)

        groups = [[x] for x in jobs] if s.get("mode") == "Independent" else [jobs]
        for group in groups:
            threading.Thread(target=work, args=(group,), daemon=True).start()
    return [j["id"] for j, a in jobs]


def health():
    base = BASE.parent
    mismatches = []
    manifest = base / "SHA256SUMS.txt"
    count = 0
    if manifest.is_file():
        for line in manifest.read_text(encoding="utf8").splitlines():
            expected, name = line.split("  ", 1)
            path = (base / name).resolve()
            if (
                not path.is_relative_to(base)
                or not path.is_file()
                or sha(path) != expected
            ):
                mismatches.append(name)
            count += 1
    with closing(db()) as c, c:
        ok = c.execute("pragma quick_check").fetchone()[0]
        runs = c.execute("select count(*) from runs").fetchone()[0]
    return {
        "Package": (
            "Manifest unavailable"
            if not count
            else (
                "Repair needed · " + ", ".join(mismatches)
                if mismatches
                else f"{count} files verified"
            )
        ),
        "Database": f"{ok} · {runs} records",
        "Worker": "Python " + sys.version.split()[0],
        "Free disk": f"{shutil.disk_usage(ROOT).free/2**30:.1f} GiB",
        "Hardware": (
            f"{len(SYSTEM['gpus'])} NVIDIA GPUs detected"
            if SYSTEM["gpus"]
            else "No GPU telemetry · check driver and nvidia-smi"
        ),
        "Saved builds": sum(map(len, get("builds", {}).values())),
    }


def save_copy(op):
    dest = ROOT / "exports"
    dest.mkdir(exist_ok=True)
    stem = (
        op
        + "-"
        + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        + "-"
        + uuid.uuid4().hex[:6]
    )
    if op == "backup":
        out = dest / (stem + ".db")
        with closing(db()) as c, c, closing(sqlite3.connect(out)) as b:
            c.backup(b)
            check(
                b.execute("pragma quick_check").fetchone()[0] == "ok",
                "Database backup check failed.",
            )
    else:
        out = dest / (stem + ".zip")
        # Construct from an allowlist. No raw logs, model names, notes or device IDs.
        data = {
            "app": "0.10.0",
            "python": sys.version.split()[0],
            "platform": sys.platform,
            "gpu": [
                {
                    k: g.get(k)
                    for k in ("name", "total", "driver", "gen", "width", "maxWidth")
                }
                for g in SYSTEM["gpus"]
            ],
            "packages": {
                t: len(items) for t, items in get("builds", {}).items() if t in BINS
            },
            "summary": {},
        }
        for r in history():
            if r["tool"] in CAT or r["tool"] == "API":
                status = r["status"]
                if status in (
                    "Running",
                    "Complete",
                    "Stopped",
                    "Cancelled",
                    "Failed",
                    "Interrupted",
                    "Imported",
                ):
                    label = r["tool"] + " / " + status
                    data["summary"][label] = data["summary"].get(label, 0) + 1
        with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as z:
            z.writestr("diagnostics.json", json.dumps(data, indent=2))
    return "Saved in Data / exports / " + out.name


def manual(a):
    t = a["tool"]
    check(t in CAT and CAT[t]["category"] != "runtime", "Choose a benchmark.")
    score = a["score"]
    check(
        type(score) in (int, float) and math.isfinite(score) and score >= 0,
        "Enter a valid score.",
    )
    check(a["phase"] in ("PRE", "POST", "Diagnostic"), "Invalid phase.")
    settings = {k: str(a.get(k, ""))[:500] for k in ("experiment", "phase", "notes")}
    settings["gpus"] = []
    key = str(uuid.uuid4())
    r = dict(
        id=key,
        started=now(),
        tool=t,
        status="Imported",
        verified=False,
        settings=settings,
        metrics=dict(score=score),
        observed=[],
        message="Manually entered score. Placement unverified.",
    )
    folder = ROOT / "results" / key
    folder.mkdir()
    (folder / "result.json").write_text(dump(r))
    with closing(db()) as c, c:
        c.execute("insert into runs values(?,?)", (key, dump(r)))
    return "Score saved in Results"


def sensors(text):
    sep = max(",;\t", key=text.splitlines()[0].count)
    it = csv.reader(io.StringIO(text), delimiter=sep)
    headers = next(it)
    indices = {}
    for i, h in enumerate(headers):
        h = h.strip().lower()
        if "gpu temperature" in h and "c]" in h:
            indices[i] = "maxTemp"
        elif re.search(r"(?:total )?gpu power \[w\]", h):
            indices[i] = "maxPower"
        elif "gpu memory allocated [mb]" in h:
            indices[i] = "peakVRAM"
        elif "gpu core load [%]" in h:
            indices[i] = "maxLoad"
    result = {}
    for row in it:
        for i, k in indices.items():
            if i >= len(row):
                continue
            try:
                v = float(row[i].replace(",", "."))
            except ValueError:
                continue
            if math.isfinite(v) and v >= 0:
                result[k] = max(result.get(k, 0), v)
    check(
        result,
        "No supported HWiNFO GPU readings in this CSV. Use English sensor headings with units.",
    )
    return dict(
        metrics=result,
        tool="HWiNFO",
        notes="Peak across all logged GPUs · "
        + hashlib.sha256(text.encode()).hexdigest()[:16],
    )


def trace(key):
    check(re.fullmatch("[a-f0-9-]{36}", key), "Invalid run ID.")
    path = next((logs()/"apps").glob("*/"+key+"/telemetry.jsonl"), ROOT / "results" / key / "telemetry.jsonl")
    check(path.is_file(), "No managed GPU samples for this run.")
    with path.open(encoding="utf8") as f:
        size = sum(1 for line in f)
        f.seek(0)
        rows = []
        for i, line in enumerate(f):
            if i % max(1, math.ceil(size / 360)) and i != size - 1:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
            if len(rows) > 360:
                break
        return rows


def workbook(a, destination=None):
    from xml.sax.saxutils import escape

    rows = a["rows"]
    check(
        isinstance(rows, list)
        and 1 < len(rows) <= 50001
        and len(dump(rows)) <= 32000000,
        "Choose up to 50,000 rows and 32 MB.",
    )

    def col(i):
        return (col((i - 1) // 26) if i > 26 else "") + chr(65 + (i - 1) % 26)

    def cell(v):
        if type(v) in (int, float) and math.isfinite(v):
            return f"<c><v>{v}</v></c>"
        text = escape(
            re.sub(
                r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]",
                "",
                str(v if v is not None else ""),
            )[:32767]
        )
        return f'<c t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'

    dest = ROOT / "exports"
    dest.mkdir(exist_ok=True)
    out = destination or dest / ("Results-" + uuid.uuid4().hex[:10] + ".xlsx")
    ns = "http://schemas.openxmlformats.org/"
    rel = ns + "officeDocument/2006/relationships"

    def links(target, kind):
        return f'<Relationships xmlns="{ns}package/2006/relationships"><Relationship Id="rId1" Type="{rel}/{kind}" Target="{target}"/></Relationships>'

    n = len(rows[0])
    check(
        1 <= n <= 128 and all(isinstance(row, list) and len(row) == n for row in rows),
        "Invalid worksheet columns.",
    )
    with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        )
        z.writestr("_rels/.rels", links("xl/workbook.xml", "officeDocument"))
        z.writestr(
            "xl/_rels/workbook.xml.rels", links("worksheets/sheet1.xml", "worksheet")
        )
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{ns}spreadsheetml/2006/main" xmlns:r="{rel}"><sheets><sheet name="Results" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        with z.open("xl/worksheets/sheet1.xml", "w") as f:
            f.write(
                f'<worksheet xmlns="{ns}spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="{n}" width="22" customWidth="1"/></cols><sheetData>'.encode()
            )
            for row in rows:
                f.write(("<row>" + "".join(map(cell, row)) + "</row>").encode())
            f.write(
                f'</sheetData><autoFilter ref="A1:{col(n)}{len(rows)}"/></worksheet>'.encode()
            )
    return "Saved in Data / exports / " + out.name


def import_data(path, tool):
    p = local(path)
    check(
        p.suffix.lower() in (".json", ".csv") and p.stat().st_size <= 16000000,
        "Choose JSON or CSV under 16 MB.",
    )
    raw = p.read_bytes()
    try:
        text = raw.decode(
            "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        )
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    rows = (
        [sensors(text)]
        if tool == "HWiNFO"
        and p.suffix.lower() == ".csv"
        and "gpu " in text[:20000].lower()
        else (
            list(csv.DictReader(io.StringIO(text)))
            if p.suffix.lower() == ".csv"
            else json.loads(text)
        )
    )
    if isinstance(rows, dict):
        rows = [rows]
    check(isinstance(rows, list) and len(rows) <= 5000, "Choose up to 5,000 records.")
    added = 0
    skipped = 0
    with closing(db()) as c, c:
        for i, row in enumerate(rows):
            if not isinstance(row, dict) or not row:
                skipped += 1
                continue
            key = hashlib.sha256((dump(row) + str(i)).encode()).hexdigest()
            cfg = row.get("settings", row)
            if not isinstance(cfg, dict):
                cfg = row
            s = {
                k: str(cfg.get(k, cfg.get(k.title(), "")))[:500]
                for k in ("experiment", "phase", "model", "notes", "preset")
            }
            s["gpus"] = []
            for k in ("prompt", "generation", "context", "batch", "repeats"):
                if (
                    isinstance(cfg.get(k), (int, float))
                    or str(cfg.get(k, "")).isdigit()
                ):
                    s[k] = int(cfg[k])
            m = {}
            for k, v in (
                row.get("metrics") if isinstance(row.get("metrics"), dict) else row
            ).items():
                k = {
                    "Decode t/s": "decode",
                    "Prompt t/s": "prefill",
                    "End-to-end t/s": "rate",
                    "First token ms": "ttft",
                    "Latency ms": "latency",
                    "GB/s": "bandwidth",
                    "Manual score": "score",
                }.get(k, k)
                k = {
                    "avg_ts": "decode" if row.get("n_gen") else "prefill",
                    "tokens/s": "decode",
                    "tps": "decode",
                }.get(k, k)
                if k in (
                    "decode",
                    "prefill",
                    "score",
                    "ttft",
                    "latency",
                    "aggregate",
                    "p95",
                    "rate",
                    "bandwidth",
                    "maxTemp",
                    "maxPower",
                    "peakVRAM",
                    "maxLoad",
                    "energyWh",
                    "fp32",
                    "fp16",
                    "bf16",
                    "streaming",
                ):
                    try:
                        v = float(v)
                        if math.isfinite(v) and v >= 0:
                            m[k] = v
                    except (TypeError, ValueError):
                        pass
            t = row.get("tool", row.get("Tool", row.get("Test", tool)))
            if not isinstance(t, str) or t not in (*CAT, "API"):
                t = tool
            if not m and not any(s.values()) and not row.get("status"):
                skipped += 1
                continue
            r = dict(
                id=key,
                started=str(
                    row.get("started", row.get("date", row.get("Start · UTC", now())))
                )[:80],
                tool=t,
                status="Imported",
                verified=False,
                settings=s,
                metrics=m,
                observed=[],
                message="Manual data. Placement unverified.",
                source=p.name,
            )
            if c.execute(
                "insert or ignore into runs values(?,?)", (key, dump(r))
            ).rowcount:
                folder = ROOT / "results" / key
                folder.mkdir(exist_ok=True)
                (folder / "source.json").write_text(dump(row))
                added += 1
    return f"{added} imported, {skipped} rejected, {len(rows)-skipped-added} duplicates"


def dispatch(q):
    op = q["op"]
    a = q.get("data", {})
    t = a.get("tool", "")
    if op in ("cycle","driver","prepare"):
        return suite.launch(sys.modules[__name__],op,a)
    if op=="reports":
        path=ROOT/"exports"
        path.mkdir(exist_ok=True)
        os.startfile(path)
        return True
    if op=="monitorsettings":
        cfg=resources.validate(a)
        put("monitor",cfg)
        MONITOR.settings=cfg
        MONITOR.signal.set()
        return cfg
    if op=="snapshot":
        snap=MONITOR.snapshot(a.get("seconds",300))
        with LOCK:
            snap["managed"]=[dict(tool=j["tool"],port=j.get("port"),status=j["message"],model=j.get("modelName")) for j in JOBS.values() if j["tool"] in SERVERS and not j.get("install")]
        snap["logRoot"]=str(logs())
        return snap
    if op == "state":
        stamp = str((ROOT / "history.db").stat().st_mtime_ns)
        with LOCK:
            jobs = [{k: v for k, v in j.items() if k != "stop"} for j in JOBS.values()]
        return dict(
            discovered=get("discovered",{}),setupStatus=get("setupStatus",{}),lastCycle=get("lastCycle",{}),
            driverResult=get("driverResult",{}),suiteError=get("suiteError",""),
            system=SYSTEM, liveBench=dict(live_bench.STATUS),
            jobs=jobs,
            builds=get("builds", {}),
            catalog=get("catalog", []),
            prefs=get("ui", {}),
            historyVersion=stamp,
            runs=history() if a.get("historyVersion") != stamp else None,
            root=str(ROOT),
            logs=events(),logRoot=str(logs()),
        )
    if op == "health":
        return health()
    if op in ("backup", "support"):
        return save_copy(op)
    if op == "manual":
        return manual(a)
    if op == "workbook":
        return workbook(a)
    if op == "trace":
        return trace(a["id"])
    if op == "prefs":
        check(len(dump(a)) < 500000, "Settings too large.")
        put("ui", a)
        return True
    if op == "cancel":
        with LOCK:
            if a["id"] in JOBS:
                job = JOBS[a["id"]]
                for member in JOBS.values():
                    if member is job or (
                        a.get("group") is True
                        and job.get("group")
                        and member.get("group") == job["group"]
                    ):
                        member["stop"].set()
        return True
    if op == "models":
        return models(a["port"], a.get("accessKey", ""))
    if op == "start":
        return submit(a, q.get("confirmed") is True)
    if op == "install" and t == CLIENT:
        if a.get("reopen") and not live_bench.STATUS.get("url"):
            raise ValueError("Refresh the dashboard and retry.")
        return live_bench.launch()
    if op == "install":
        check(t in (*PINS, BENCH, "DFlash"), "No pinned package available.")
        return submit({"tool": t}, download=True)
    if op == "register":
        return register(t, a["path"])
    if op == "scan":
        return model_files(a["path"])
    if op == "model":
        p = local(a["path"])
        check(
            p.is_dir() or p.suffix.lower() in (".gguf", ".ninfer"), "Unsupported model."
        )
        put("paths", list(set(get("paths", []) + [str(p)])))
        return str(p)
    if op == "native":
        check(t in NATIVE, "No manual GUI registered.")
        exe = binary(t, a["build"])
        sp.Popen(
            [str(exe)],
            cwd=exe.parent,
            stdin=sp.DEVNULL,
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
        )
        log("Manual launch", t)
        return True
    if op == "import":
        return import_data(a["path"], t if t in CAT else "Manual")
    if op == "raw":
        key = a["id"]
        check(re.fullmatch("[a-f0-9-]{36,64}", key), "Invalid ID.")
        files = list((ROOT / "results" / key).glob("*.json")) + list(
            (logs() / "apps").glob("*/" + key + "/*.txt")
        )
        texts = []
        for f in files[:12]:
            with f.open("rb") as stream:
                if f.stat().st_size > 4000:
                    stream.seek(-4000, 2)
                texts.append(
                    f.name
                    + " (last 4 KB)\n"
                    + safe(stream.read().decode("utf8", errors="replace"))
                )
        return "\n".join(texts)
    if op == "link":
        url = CAT[t]["url"]
        check(url.startswith("https://"), "No source listed.")
        os.startfile(url)
        return True
    if op == "folder":
        os.startfile(ROOT)
        return True
    raise ValueError("Unknown operation.")


if __name__ == "__main__":
    if WIN:
        import msvcrt

        ROOT.mkdir(exist_ok=True)
        lockfile = (ROOT / "workspace.lock").open("a+b")
        try:
            msvcrt.locking(lockfile.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            for line in sys.stdin:
                print(
                    dump(
                        {
                            "error": "This workspace is already open. Close the other window and restart."
                        }
                    ),
                    flush=True,
                )
            sys.exit()
    init(ROOT)
    for tool, builds in get("builds",{}).items():
        if tool in BINS:
            for item in builds:
                log("Runtime inventory",f"{tool} {item['version']} present={Path(item['path']).is_file()}")
    threading.excepthook=lambda args:failure("Worker thread failure",args.exc_value)
    threading.Thread(target=monitor, daemon=True).start()
    if WIN and not get("prepared10",False):
        put("prepared10",True)
        suite.launch(sys.modules[__name__],"prepare",{})
    for line in sys.stdin:
        try:
            q = json.loads(line)
            check(q.get("schema") == 1, "Unsupported protocol.")
            print(dump({"ok": dispatch(q)}), flush=True)
        except Exception as e:
            failure("Error", e)
            print(dump({"error": safe(e) or type(e).__name__}), flush=True)
    with LOCK:
        for j in JOBS.values():
            j["stop"].set()
    for i in range(60):
        if not JOBS:
            break
        time.sleep(0.1)

    log("Worker stopped")
