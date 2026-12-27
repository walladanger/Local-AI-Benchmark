"""Read-only resource sampling. One worker supplies both windows."""

from collections import deque
from types import SimpleNamespace
from pathlib import Path
import http.client, json, math, os, re, threading, time
from system_data import SystemSampler, gpu_location

DEFAULT = dict(
    interval=2,
    cpu=95,
    ram=90,
    temp=82,
    vram=95,
    logging=True,
    sensors=False,
    servers=False,
)
ranges = dict(cpu=(1, 100), ram=(1, 100), temp=(40, 105), vram=(1, 100))


def validate(config):
    cfg = {**DEFAULT, **{k: v for k, v in config.items() if k in DEFAULT}}
    for key, (lo, hi) in ranges.items():
        if type(cfg[key]) is not int or not lo <= cfg[key] <= hi:
            raise ValueError(f"{key} must be between {lo} and {hi}")
    if type(cfg["interval"]) is not int or cfg["interval"] not in (1, 2, 5, 10):
        raise ValueError("Invalid refresh interval")
    for k in ("logging", "sensors", "servers"):
        if type(cfg[k]) is not bool:
            raise ValueError("Invalid monitor option")
    return cfg


def local(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=0.45)
    try:
        c.request("GET", path)
        r = c.getresponse()
        if r.status != 200:
            return {}
        return json.loads(r.read(1500000))
    finally:
        c.close()


def temperatures(node, devices, output, owner=""):
    text = str(node.get("Text", ""))
    if re.search(r"ryzen|intel.*core|processor|cpu\b", text, re.I) and node.get(
        "Children"
    ):
        owner = "cpu"
    if "RTX" in text.upper() and node.get("Children"):
        matches = [
            g
            for g in devices
            if g["name"].lower().replace("nvidia ", "") in text.lower()
        ]
        owner = matches[0] if len(matches) == 1 else None
    if node.get("Type") == "Temperature" or "°C" in str(node.get("Value")):
        value = re.search(r"(-?\d+(?:[.,]\d+)?)\s*°C", str(node.get("Value")))
        if value:
            n = float(value[1].replace(",", "."))
            if owner == "cpu" and re.search("package|tctl|tdie|core max", text, re.I):
                output["cpu:temp"] = max(output.get("cpu:temp", -100), n)
            if isinstance(owner, dict):
                if re.search("hot ?spot", text, re.I):
                    owner["hotspot"] = n
                if "memory" in text.lower():
                    owner["junction"] = n
    for child in node.get("Children", []):
        temperatures(child, devices, output, owner)


def nv_extra(n, g):
    h = n.nvmlDeviceGetHandleByUUID(g["uuid"])
    for k, fn in [
        ("pcieRx", lambda: n.nvmlDeviceGetPcieThroughput(h, 1) / 1024),
        ("pcieTx", lambda: n.nvmlDeviceGetPcieThroughput(h, 0) / 1024),
        ("thermal", lambda: bool(n.nvmlDeviceGetCurrentClocksEventReasons(h) & 0x60)),
    ]:
        try:
            g[k] = fn()
        except Exception:
            pass
    try:
        item = n.nvmlDeviceGetFieldValues(h, [n.NVML_FI_DEV_MEMORY_TEMP])[0]
        if item.nvmlReturn == 0 and 0 < item.value.uiVal < 150:
            g["junction"] = item.value.uiVal
    except Exception:
        pass


def alarms(v, devices, cfg):
    warnings = []
    for k, name, field in [("cpu:total", "CPU", "cpu"), ("ram:used_pct", "RAM", "ram")]:
        if (v.get(k) or 0) >= cfg[field]:
            warnings.append(name + " usage")
    for g in devices:
        if (g.get("temp") or 0) >= cfg["temp"]:
            warnings.append(g["label"] + " temperature")
        if (
            g.get("total")
            and g.get("used") is not None
            and g["used"] * 100 / g["total"] >= cfg["vram"]
        ):
            warnings.append(g["label"] + " VRAM")
        if g.get("thermal"):
            warnings.append(g["label"] + " thermal throttling")
    return warnings


def append(folder, point, limit=16 * 1024**2):
    directory = folder / "resources"
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / "system.jsonl"
    if path.exists() and path.stat().st_size >= limit:
        for i in range(7, 0, -1):
            src = path if i == 1 else directory / f"system.jsonl.{i-1}"
            if src.exists():
                src.replace(directory / f"system.jsonl.{i}")
    with path.open("a", encoding="utf8") as f:
        f.write(json.dumps(point, allow_nan=False, separators=(",", ":")) + "\n")


class Collector:
    def __init__(self):
        self.history = deque(maxlen=3601)
        self.lock = threading.Lock()
        self.settings = DEFAULT.copy()
        self.latest = {}
        self.process_times = {}
        self.next_check = 0
        self.external = []
        self.sampler = None
        self.nv = None
        self.signal = threading.Event()

    def processes(self, api, gpu):
        # Adapted from GPU-Monitoring ProcessCollectors.cs. PID reuse resets the baseline.
        now = time.monotonic()
        rows = []
        current = {}
        for proc in api.process_iter():
            try:
                with proc.oneshot():
                    key = (proc.pid, proc.create_time())
                    if not proc.pid:
                        continue
                    ct = proc.cpu_times()
                    t = ct.user + ct.system
                    prev = self.process_times.get(key)
                    current[key] = (now, t)
                    pct = None
                    if prev and now > prev[0] and t >= prev[1]:
                        pct = min(
                            100,
                            round(
                                (t - prev[1])
                                * 100
                                / (now - prev[0])
                                / (os.cpu_count() or 1),
                                2,
                            ),
                        )
                    mem = proc.memory_info()
                    rows.append(
                        dict(
                            pid=proc.pid,
                            name=proc.name()[:100],
                            cpu=pct,
                            rss=round(mem.rss / 1048576, 1),
                            private=(
                                round(mem.private / 1048576, 1)
                                if hasattr(mem, "private")
                                else None
                            ),
                            gpu=gpu.get(proc.pid, []),
                        )
                    )
            except (api.Error, OSError, ValueError):
                pass
            if len(rows) >= 2048:
                break
        self.process_times = current
        return rows

    def servers(self):
        result = []
        for port, path in [
            (11434, "/api/ps"),
            (1234, "/v1/models"),
            (8080, "/v1/models"),
            (8081, "/v1/models"),
        ]:
            try:
                data = local(port, path)
                loaded = port == 11434
                for x in data["models" if loaded else "data"][:80]:
                    result.append(
                        dict(
                            port=port,
                            model=str(x.get("model") or x.get("name") or x.get("id"))[
                                :180
                            ],
                            vram=x.get("size_vram") if loaded else None,
                            loaded=loaded,
                        )
                    )
            except Exception:
                pass
        return result

    def sample(self, s, smi, folder, log):
        import psutil

        cfg = self.settings
        if self.sampler is None:
            self.sampler = SystemSampler(psutil)
            try:
                import pynvml

                pynvml.nvmlInit()
                self.nv = pynvml
            except Exception:
                log("Monitor", "Extended NVML sensors unavailable")
        snap = self.sampler.sample()
        v = dict(snap.values)
        if not self.history:
            for k in v:
                if k.startswith("cpu:thread:") or k == "cpu:total":
                    v[k] = None
        try:
            net = psutil.net_io_counters()
            v["rx"], v["tx"] = self.sampler._rate(
                "network",
                SimpleNamespace(read_bytes=net.bytes_recv, write_bytes=net.bytes_sent),
                snap.stamp,
            )
        except Exception:
            pass
        devices = s["gpus"]
        by_id = {g["uuid"]: g for g in devices}
        gpu = {}
        for i, g in enumerate(devices):
            g["label"] = gpu_location(
                SimpleNamespace(
                    name=g["name"],
                    pci_bus=g["bus"],
                    pcie_width=int(g["width"] or 0),
                    index=i + 1,
                )
            )
            if self.nv:
                try:
                    nv_extra(self.nv, g)
                except Exception:
                    pass
        if devices:
            try:
                for uid, fan, core, mem in smi(
                    "--query-gpu=uuid,fan.speed,clocks.current.graphics,clocks.current.memory"
                ):
                    for k, num in zip(("fan", "clock", "memclock"), (fan, core, mem)):
                        if uid in by_id and num.strip().isdigit():
                            by_id[uid][k] = int(num)
            except Exception:
                pass
            try:
                for uid, pid, name, used in smi(
                    "--query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory"
                ):
                    if uid in by_id and pid.isdigit():
                        gpu.setdefault(int(pid), []).append(
                            dict(
                                label=by_id[uid]["label"],
                                used=int(used) if used.isdigit() else None,
                            )
                        )
            except Exception:
                pass
        notes = []
        if cfg["sensors"]:
            try:
                temperatures(local(8085, "/data.json"), devices, v)
            except Exception:
                notes.append("Libre Hardware Monitor unavailable on port 8085")
        if cfg["servers"] and time.monotonic() >= self.next_check:
            self.external = self.servers()
            self.next_check = time.monotonic() + 10
        rows = self.processes(psutil, gpu)
        v = {
            k: round(x, 3) if x is not None and math.isfinite(x) else None
            for k, x in v.items()
        }
        alerts = alarms(v, devices, cfg)
        point = dict(elapsed=time.time(), values=v, devices=devices, alerts=alerts)
        if cfg["logging"]:
            try:
                append(folder, point)
            except OSError:
                notes.append(
                    "Resource log unavailable. Check free space and permissions."
                )
        if alerts != self.latest.get("alerts", []) and cfg["logging"]:
            log("Monitor warnings", ", ".join(alerts) or "Cleared")
        with self.lock:
            self.history.append(point)
            self.latest = dict(
                **point,
                cpu=s.get("cpu"),
                processes=rows,
                servers=self.external if cfg["servers"] else [],
                notes=notes,
            )

    def snapshot(self, seconds):
        if seconds not in (60, 300, 900, 3600):
            seconds = 300
        cutoff = time.time() - seconds
        with self.lock:
            recent = [x for x in self.history if x["elapsed"] >= cutoff]
            step = max(1, math.ceil(len(recent) / 240))
            return dict(
                **self.latest, history=recent[::-step][::-1], settings=self.settings
            )
