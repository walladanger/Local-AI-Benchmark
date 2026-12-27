"""Automated supervised benchmark queue. One coordinator owns all selected devices."""

import csv, hashlib, json, os, shutil, statistics, subprocess, sys, tempfile, threading, time, urllib.request, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

NV_URL = "https://codeload.github.com/NVIDIA/nvbandwidth/zip/refs/tags/v1.0.0"
NV_SHA = "c01a128f175d35a4a6a03a8411ddb048cf55cd013c09cd830ba5bafe725e5a5c"
HEAD = [
    "Model",
    "GPU / PCI bus",
    "Prompt",
    "Generation",
    "Prefill t/s",
    "Decode t/s",
    "Status",
    "Placement",
    "Details",
    "Run ID",
    "Path",
    "UUIDs",
    "Build SHA256",
    "Model SHA256",
    "Wh",
    "Peak °C",
    "Peak MiB",
    "Round",
]


def setup_nv(e, j):
    root = e.ROOT / "tools" / "nvbandwidth"
    root.mkdir(exist_ok=True)
    archive = root / "v1.0.0.zip"
    if not archive.exists() or e.sha(archive) != NV_SHA:
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            part = Path(tmp) / "nv.zip"
            with urllib.request.urlopen(NV_URL, timeout=40) as r, part.open("wb") as f:
                e.check(r.url.startswith("https://"), "Unsafe redirect")
                while block := r.read(262144):
                    if j["stop"].is_set():
                        raise InterruptedError
                    f.write(block)
                    e.check(f.tell() < 64000000, "Unexpected NVIDIA archive size")
            e.check(e.sha(part) == NV_SHA, "NVIDIA archive checksum mismatch")
            part.replace(archive)
    cmake = shutil.which("cmake.exe", path=os.environ.get("PATH", ""))
    if cmake and not Path(cmake).is_absolute():
        cmake = None
    cuda = Path(os.environ["CUDA_PATH"]) if os.environ.get("CUDA_PATH") else None
    if not cuda:
        nvcc = shutil.which("nvcc.exe")
        if nvcc:
            cuda = Path(nvcc).resolve().parent.parent
    if not cmake:
        for key in ["ProgramFiles", "ProgramFiles(x86)"]:
            if key not in os.environ:
                continue
            vs = Path(os.environ[key]) / "Microsoft Visual Studio"
            match = next(
                vs.glob(
                    "*/*/Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"
                ),
                None,
            )
            if match:
                cmake = str(match)
                break
    e.check(
        cmake and cuda and (cuda / "bin/nvcc.exe").is_file(),
        "Source verified. Needs CMake, Visual Studio C++ and CUDA Toolkit. Use Driver test now or retry after installing prerequisites.",
    )
    folder = root / uuid.uuid4().hex[:10]
    folder.mkdir()
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    src = folder / "nvbandwidth-1.0.0"
    build = folder / "build"
    with (folder / "build.log").open("w") as log:
        for args in [
            [
                "-S",
                str(src),
                "-B",
                str(build),
                "-DCMAKE_CUDA_ARCHITECTURES=86;89",
                "-DCMAKE_EXE_LINKER_FLAGS=/LIBPATH:\u0022"
                + str(cuda / "lib/x64")
                + "\u0022",
            ],
            ["--build", str(build), "--config", "Release", "--parallel", "3"],
        ]:
            if j["stop"].is_set():
                raise InterruptedError
            p = subprocess.Popen(
                [cmake, *args],
                cwd=folder,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=e.FLAGS,
            )
            h = None
            try:
                h = e.job_handle(p)
                limit = time.monotonic() + 1200
                while p.poll() is None:
                    if j["stop"].wait(0.3):
                        raise InterruptedError
                    e.check(time.monotonic() < limit, "Build timeout")
                e.check(
                    p.returncode == 0,
                    "NVIDIA build failed. See " + str(folder / "build.log"),
                )
            finally:
                e.terminate(p, h)
    exe = next(build.rglob("nvbandwidth.exe"), None)
    e.check(exe, "No executable produced")
    e.register("nvbandwidth", exe, "v1.0.0 • local build")


def prepare(e, j, a):
    status = e.ROOT / "first-run-status.json"
    errors = []
    j["firstRun"] = bool(a.get("firstRun"))

    def progress(message, done=False):
        if a.get("firstRun"):
            tmp = status.with_suffix(".tmp")
            tmp.write_text(e.dump(dict(message=message, done=done)), encoding="utf-8")
            tmp.replace(status)

    try:
        progress("Detecting installed tools")
        e.put("discovered", discover(e))
        tools = a.get("tools", ["llama-bench", "nvbandwidth"])
        for t in tools:
            if j["stop"].is_set():
                errors.append("Setup cancelled")
                break
            if t not in ("llama-bench", "nvbandwidth", "KoboldCpp", "Ollama", "Ninfer"):
                continue
            if t in e.get("builds", {}) and any(Path(x["path"]).is_file() for x in e.get("builds", {})[t]):
                progress(t + " already installed")
                continue
            j["message"] = "Preparing " + t
            progress(j["message"])
            try:
                if t == "nvbandwidth":
                    setup_nv(e, j)
                else:
                    e.install(t, j)
                msg = "Ready"
            except InterruptedError:
                errors.append("Setup cancelled")
                break
            except Exception as ex:
                msg = str(ex)[:400]
                errors.append(t + ": " + msg)
                e.failure(t + " preparation", ex)
            e.put("setupStatus", {**e.get("setupStatus", {}), t: msg})
            progress(t + ": " + msg)
    except Exception as ex:
        errors.append(str(ex)[:400])
        raise
    finally:
        progress("Setup needs attention: " + "; ".join(errors) if errors else "Setup complete. Return to Control Center to select a model and configure a test.", True)


def release(e, before, stop, tries=46):
    for i in range(tries):
        if stop.wait(1):
            raise InterruptedError
        live = {g["uuid"]: g for g in e.inventory()}
        if all(
            g["uuid"] in live
            and live[g["uuid"]].get("free") is not None
            and live[g["uuid"]]["free"] >= g["free"] - 256
            for g in before
        ):
            return
    raise RuntimeError(
        "VRAM did not return to within 256 MiB of baseline. Queue stopped. Close other GPU workloads and retry."
    )


def pdf(file, rows, title):
    import textwrap

    pages = [rows[i : i + 7] for i in range(0, len(rows), 7)]
    objs = [
        "",
        "",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for num, page in enumerate(pages, 1):
        parts = [
            ".045 .055 .10 rg 0 0 842 595 re f",
            ".47 .43 .99 rg 0 585 842 10 re f",
        ]

        def label(x, y, t, size=10, color=".91 .92 1"):
            v = (
                str(t)
                .replace("\\", "\\\\")
                .replace("(", "\\(")
                .replace(")", "\\)")
                .replace("\n", " ")
                .replace("\r", " ")
            )
            parts.append(f"{color} rg BT /F1 {size} Tf {x} {y} Td ({v}) Tj ET")

        label(28, 545, "AI Benchmark   /   " + title, 19)
        label(704, 548, f"{num}  /  {len(pages)}   •   LOCAL")
        label(28, 518, "MODEL   /   GPU", 10, ".55 .82 .98")
        for x, t in zip(
            [424, 508, 603, 681], ["IN / OUT", "PREFILL t/s", "DECODE t/s", "OUTCOME"]
        ):
            label(x, 518, t)
        for n, r in enumerate(page):
            y = 464 - 63 * n
            parts.append(f".095 .115 .18 rg 22 {y-13} 798 59 re f")
            label(31, y + 30, str(r[0])[:63], 10)
            label(31, y + 16, str(r[1])[:73], 9, ".55 .82 .98")
            for x, t in zip(
                [424, 508, 603, 681],
                [f"{r[2]} / {r[3]}", r[4], r[5], r[6] + " • " + r[7]],
            ):
                label(x, y + 26, t, 10)
            lines = textwrap.wrap(str(r[8]), 135)
            for k, line in enumerate(lines[:2]):
                label(31, y + 4 - 10 * k, line, 8, ".72 .76 .89")
        label(
            28,
            29,
            "Median tokens per second   /   Placement requires CUDA evidence   /   See workbook for full paths, hashes and telemetry.",
            9,
        )
        stream = "\n".join(parts)
        objs.extend(
            [
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Resources << /Font << /F1 3 0 R >> >> /Contents {len(objs)+2} 0 R >>",
                f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
            ]
        )
    objs[0] = "<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = "<< /Type /Pages /Count %d /Kids [%s] >>" % (
        len(pages),
        " ".join(f"{x} 0 R" for x in range(4, len(objs) + 1, 2)),
    )
    data = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(data))
        data.extend(f"{i} 0 obj\n{obj}\nendobj\n".encode("cp1252", "replace"))
    pos = len(data)
    data.extend(
        (
            "xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
            + "".join("%010d 00000 n \n" % x for x in offsets)
            + f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n"
        ).encode()
    )
    file.write_bytes(data)


def reports(e, folder, rows, formats, summary):
    if not rows:
        return
    table = [HEAD, *rows]
    if "txt" in formats:
        (folder / "Results.txt").write_text(
            summary + "\n" + "\n".join(" | ".join(map(str, r)) for r in table),
            encoding="utf8",
        )
    if "csv" in formats:
        with (folder / "Results.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as out:
            csv.writer(out).writerows(
                [
                    [
                        (
                            "'" + x
                            if isinstance(x, str)
                            and x.lstrip().startswith(("=", "+", "-", "@"))
                            else x
                        )
                        for x in row
                    ]
                    for row in table
                ]
            )
    if "xlsx" in formats:
        e.workbook({"rows": table}, folder / "Results.xlsx")
    if "pdf" in formats:
        pdf(folder / "Results.pdf", rows, summary)


def single(e, j, s, cards, stage):
    key = str(uuid.uuid4())
    job = dict(j, id=key, gpus=s["gpus"], tool=e.BENCH)
    e.run(job, s, False, "")
    r = json.loads(
        (e.ROOT / "results" / key / "result.json").read_text(encoding="utf8")
    )
    m = r["metrics"]
    return [
        Path(s["model"]).name,
        " + ".join(g["name"].split()[-1] + " " + g["bus"] for g in cards),
        s["prompt"],
        s["generation"],
        round(m["prefill"], 2) if "prefill" in m else "",
        round(m["decode"], 2) if "decode" in m else "",
        r["status"],
        "Verified" if r["verified"] else "Unverified",
        stage + " • " + r["message"],
        key,
        s["model"],
        ",".join(s["gpus"]),
        s["build"],
        r.get("modelHash", ""),
        m.get("energyWh", ""),
        m.get("maxTemp", ""),
        m.get("peakVRAM", ""),
        stage,
    ]


def cycle(e, j, a):
    stop = j["stop"]
    folder = (
        e.ROOT
        / "exports"
        / ("Cycle-" + time.strftime("%Y%m%d-%H%M%S") + "-" + j["id"][:6])
    )
    folder.mkdir(parents=True)
    rows = []
    passed = {}
    summary = "Finished"

    def checkpoint(group):
        rows.extend(group)
        with (folder / "Progress.jsonl").open("a", encoding="utf8") as f:
            for row in group:
                f.write(json.dumps(dict(zip(HEAD, row))) + "\n")

    def batch(tasks, stage):
        ids = [g for s in tasks for g in s["gpus"]]
        before = e.select(ids, e.inventory(), True)
        e.guard(before, tasks[0])
        if stop.is_set():
            raise InterruptedError
        j["message"] = (
            stage
            + " • "
            + str(len(rows) + 1)
            + " • "
            + str(tasks[0]["prompt"])
            + " tokens • "
            + Path(tasks[0]["model"]).name
        )
        with ThreadPoolExecutor(len(tasks)) as pool:
            work = [
                pool.submit(single, e, j, s, e.select(s["gpus"], before), stage)
                for s in tasks
            ]
            group = [x.result() for x in work]
        checkpoint(group)
        j["message"] = "Waiting for VRAM recovery"
        release(e, before, stop)
        for row in group:
            if row[6] == "Failed" and any(
                k in row[8].lower()
                for k in ("temperature", "sensor", "wattage", "timed out")
            ):
                raise RuntimeError(row[8])
        return group

    try:
        for model in a["models"]:
            for ids in a["groups"]:
                for prompt in a["prompts"]:
                    s = dict(a["settings"], model=model, gpus=ids, prompt=prompt)
                    row = batch([s], "Sequential")[0]
                    if row[6] != "Complete":
                        if row[6] == "Cancelled":
                            raise InterruptedError
                        break
                    if len(ids) == 1 and row[7] == "Verified":
                        passed.setdefault(ids[0], []).append(s)
        if a.get("parallelTest"):
            from itertools import product

            singles = [g[0] for g in a["groups"] if len(g) == 1]
            candidates = [
                [
                    dict(s, prompt=a["prompts"][0])
                    for s in passed.get(i, [])
                    if s["prompt"] == a["prompts"][0]
                ]
                for i in singles
            ]
            match = next(
                (
                    combo
                    for combo in product(*candidates)
                    if len({s["model"] for s in combo}) == 3
                ),
                None,
            )
            if match:
                batch(match, "Concurrent launch")
            else:
                summary = "Concurrent test skipped • need three distinct individually verified models"
    except InterruptedError:
        summary = "Cancelled"
    except Exception as err:
        summary = "Stopped • " + str(err)[:160]
        e.failure("Cycle", err)
    finally:
        failed = sum(r[6] != "Complete" for r in rows)
        if failed and summary == "Finished":
            summary = f"Finished with {failed} incomplete tests"
        e.put("lastCycle", dict(summary=summary, count=len(rows), folder=str(folder)))
        reports(
            e,
            folder,
            rows,
            a["formats"],
            summary[:39] + " • " + time.strftime("%Y-%m-%d %H:%M"),
        )


def driver(e, j, a):
    devices = e.select(a["gpus"], e.inventory())
    e.guard(devices, {"temperature": 82, "reserve": 3584})
    e.check(devices[0]["free"] > 1024, "Insufficient VRAM")
    j["message"] = "CUDA driver • 64 MiB pinned copies"
    p = subprocess.Popen(
        [sys.executable, str(e.BASE / "transfer.py")],
        env={**os.environ, "CUDA_VISIBLE_DEVICES": devices[0]["uuid"]},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=e.FLAGS,
    )
    h = None
    try:
        h = e.job_handle(p)
        deadline = time.monotonic() + 25
        while p.poll() is None:
            if j["stop"].wait(0.2):
                raise InterruptedError
            e.check(time.monotonic() < deadline, "Transfer timeout")
        out, err = p.communicate()
        e.check(p.returncode == 0, err.decode(errors="replace")[-250:])
        result = dict(
            json.loads(out),
            gpu=devices[0]["bus"],
            uuid=devices[0]["uuid"],
            date=e.now(),
        )
        e.put("driverResult", result)
        with (e.ROOT / "driver-transfers.jsonl").open("a") as f:
            f.write(json.dumps(result) + "\n")
    finally:
        e.terminate(p, h)


def launch(e, op, a):
    with e.LOCK:
        e.check(not e.JOBS, "Wait for active jobs to finish first.")
        ids = []
        if op == "cycle":
            models = a["models"]
            groups = a["groups"]
            known = {x["path"] for x in e.get("catalog", []) if x["kind"] == "GGUF"}
            e.check(
                0 < len(models) <= 100
                and len(set(models)) == len(models)
                and set(models) <= known,
                "Choose 1–100 scanned GGUF files.",
            )
            e.check(
                0 < len(groups) <= 4 and len(set(map(tuple, groups))) == len(groups),
                "Select unique device groups.",
            )
            for g in groups:
                e.check(1 <= len(g) <= 2, "Invalid GPU group")
                e.select(g, e.SYSTEM["gpus"])
            ids = list(dict.fromkeys(i for g in groups for i in g))
            if a.get("parallelTest"):
                e.check(
                    len([g for g in groups if len(g) == 1]) == 3 and len(models) >= 3,
                    "Concurrent launch needs three models and three single cards.",
                )
            e.check(
                a["prompts"]
                in ([512, 2048], [512, 2048, 8192], [512, 2048, 8192, 32768]),
                "Invalid workload",
            )
            e.check(
                a["formats"] and set(a["formats"]) <= {"txt", "pdf", "xlsx", "csv"},
                "Select report formats",
            )
            s = a["settings"]
            s.update(
                tool=e.BENCH,
                mode="Shared",
                phase="Diagnostic",
                gpus=groups[0],
                duration=0,
                temperature=82,
                reserve=3584,
                series="Single",
                generation=128,
                repeats=3,
                ratio="",
                split="layer",
                spec="none",
            )
            e.validate(s)
            e.check(
                any(
                    b["sha"] == s["build"] for b in e.get("builds", {}).get(e.BENCH, [])
                ),
                "Choose an installed build",
            )
        elif op == "driver":
            ids = a["gpus"]
            e.check(len(ids) == 1, "Choose one GPU")
        key = str(uuid.uuid4())
        j = dict(
            id=key,
            tool={
                "cycle": "Model cycle",
                "prepare": "Tool setup",
                "driver": "Driver test",
            }[op],
            stop=threading.Event(),
            gpus=ids,
            started=e.now(),
            message="Starting",
            install=op == "prepare",
            exclusive=True,
        )
        e.JOBS[key] = j

        def task():
            try:
                e.put("suiteError", "")
                {"cycle": cycle, "prepare": prepare, "driver": driver}[op](e, j, a)
            except InterruptedError:
                pass
            except Exception as ex:
                e.failure(op, ex)
                e.put("suiteError", str(ex)[:350])
            finally:
                with e.LOCK:
                    e.JOBS.pop(key, None)

        threading.Thread(target=task, daemon=True).start()
        return key


def discover(e):
    # Treat every match as an untrusted suggestion until Windows confirmation.
    roots = [
        Path(os.environ[k])
        for k in ("ProgramFiles", "ProgramFiles(x86)")
        if k in os.environ
    ]
    if "LOCALAPPDATA" in os.environ:
        roots.append(Path(os.environ["LOCALAPPDATA"]) / "Programs")
    roots.extend([e.ROOT / "tools", Path(r"D:\AI-Benchmarks")])
    names = {v.lower(): k for k, v in e.BINS.items() if v.endswith(".exe")}
    names["llama-server.exe"] = "llama"
    found = {}
    for root in roots:
        if not root.is_absolute() or str(root).startswith("\\\\") or not root.is_dir():
            continue
        for i, (base, dirs, files) in enumerate(os.walk(root)):
            if i > 2500:
                break
            base = Path(base)
            dirs[:] = [
                x
                for x in dirs
                if len(base.relative_to(root).parts) < 5
                and not (base / x).is_symlink()
                and not (e.WIN and (base / x).is_junction())
                and x.lower() not in ("data", "node_modules", ".git", ".venv")
            ]
            for name in files:
                key = names.get(name.lower())
                if key and not (base / name).is_symlink():
                    found.setdefault(key, str(base / name))
    return found
