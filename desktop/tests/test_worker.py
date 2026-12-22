from contextlib import closing
from workers import engine as e
import unittest, json, tempfile, os, threading, time, http.server
from pathlib import Path
from unittest.mock import patch

ids = ["GPU-" + str(i) * 8 + "-0000-0000-0000-000000000000" for i in range(3)]
cards = [
    dict(
        name="NVIDIA GeForce RTX " + ("4070" if i == 2 else "3090"),
        uuid=g,
        temp=55,
        free=5000,
        used=900,
        watts=24,
    )
    for i, g in enumerate(ids)
]


def settings(t=e.BENCH):
    return dict(
        tool=t,
        gpus=ids[:2],
        model="",
        build="",
        phase="PRE",
        experiment="test",
        notes="",
        mode="Shared",
        port=8080,
        prompt=512,
        generation=128,
        repeats=3,
        layers=99,
        batch=512,
        ubatch=128,
        threads=6,
        parallel=1,
        context=8192,
        temperature=82,
        reserve=3584,
        timeout=5,
        duration=0,
        cooldown=0,
        ratio="",
        split="layer",
        kv="default",
        flash="auto",
        buffer=512,
        test="host_to_device_memcpy_ce",
    )


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"unit"}]}')

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(
            b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: {"usage":{"completion_tokens":2,"prompt_tokens":15}}\n\ndata: [DONE]\n\n'
        )


class Worker(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="bench test ")
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        e.init(self.root)
        self.model = self.root / "a test.gguf"
        self.model.write_bytes(b"GGUFstub")

    def wait(self):
        for i in range(180):
            if not e.JOBS:
                break
            time.sleep(0.05)
        self.assertFalse(e.JOBS)
        return e.history()[0]

    def test_catalog(self):
        self.assertEqual(len(e.CAT), 30)
        self.assertTrue(set(e.BINS) <= set(e.CAT))
        for spec in e.PINS.values():
            for a in spec["assets"]:
                self.assertRegex(a["sha"], "^[a-f0-9]{64}$")

    def test_selection(self):
        for bad in [[], ids + ids, ["unknown"], ids[1:], ids, [ids[0]] * 2]:
            with self.assertRaises(ValueError):
                e.select(bad, cards)
        self.assertEqual(e.select(ids, cards[::-1], True), cards)
        self.assertEqual(e.select([ids[2]], cards), [cards[2]])

    def test_budgets(self):
        for k, (a, b) in e.LIMITS.items():
            for v in (a - 1, b + 1, True):
                with self.assertRaises(ValueError):
                    e.validate({**settings(), k: v})
        with self.assertRaises(ValueError):
            e.guard([{**cards[2], "free": 1200}], settings())
        with self.assertRaises(ValueError):
            e.guard([{**cards[1], "temp": 89}], settings())

    def test_split(self):
        s = settings()
        s["ratio"] = "3:1"
        self.assertIn("3/1", e.arguments(s, cards[:2], self.model))
        s["tool"] = "KoboldCpp"
        self.assertEqual(e.arguments(s, cards[:2], self.model)[-2:], ["3", "1"])
        for bad in ("1", "1:-2", "3:0", "1:2:3"):
            with self.assertRaises(ValueError):
                e.arguments({**s, "ratio": bad}, cards[:2], self.model)
        with self.assertRaises(ValueError):
            e.arguments({**s, "split": "row"}, cards[:2], self.model)

    def test_specialized(self):
        s = settings("Ninfer")
        p = self.model.with_suffix(".ninfer")
        self.assertIn("--device", e.arguments(s, cards[:1], p))
        for bad in (cards[:2], cards[2:]):
            with self.assertRaises(ValueError):
                e.arguments(s, bad, p)
        with self.assertRaises(ValueError):
            e.arguments(s, cards[:1], self.model)
        with self.assertRaises(ValueError):
            e.arguments(settings("ExLlamaV3"), cards[:1], self.model)

    def test_bad_output(self):
        for raw in ("[]", "invalid", "{}", '[{"n_gen":128,"avg_ts":-1}]'):
            with self.assertRaises(ValueError):
                e.parse(e.BENCH, raw, settings())
        self.assertEqual(
            e.parse("nvbandwidth", "SUM host_to_device_memcpy_ce 18.01", {})[
                "bandwidth"
            ],
            18.01,
        )

    def test_api(self):
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            e.submit(
                {
                    **settings("API"),
                    "port": server.server_port,
                    "parallel": 2,
                    "gpus": [],
                    "model": "unit",
                    "accessKey": "unit-secret",
                }
            )
            r = self.wait()
            server.shutdown()
        self.assertEqual(r["status"], "Complete")
        self.assertFalse(r["verified"])
        self.assertEqual(r["metrics"]["tokens"], 2)
        self.assertGreater(r["metrics"]["aggregate"], 0)
        self.assertNotIn("unit-secret", json.dumps(r))

    def test_legacy(self):
        p = self.root / "h.csv"
        p.write_text('tool,tps,notes\nllama-bench,25,"line1,\nline2"\nx,,\n')
        self.assertIn("1 imported, 1 rejected", e.import_data(p, "Manual"))
        self.assertIn("1 duplicates", e.import_data(p, "Manual"))
        self.assertFalse(e.history()[0]["verified"])

    def test_recovery(self):
        with closing(e.db()) as c, c:
            c.execute("insert into runs values(?,?)", ("lost", '{"status":"Running"}'))
        e.init(self.root)
        self.assertEqual(e.history()[0]["status"], "Interrupted")

    def test_mask_failure(self):
        with patch.object(e, "inventory", return_value=cards):
            e.submit({**settings(), "gpus": ids, "mixed": True})
            r = self.wait()
            self.assertEqual(r["status"], "Failed")
            self.assertIn("confirmation", r["message"])

    def test_redact(self):
        self.assertNotIn(
            "foo", e.safe("Authorization: Bearer foo api_key=foo password=foo")
        )

    def fake(self, sleep="1.3", code=0):
        p = self.root / "llama-bench.exe"
        p.write_text(
            """#!/usr/bin/env python3
import os,sys,time,json
if '--help' in sys.argv:
 print('-m -ngl -b -ub -t -p -n -r -o -sm -ts')
 sys.exit()
print(os.environ['CUDA_VISIBLE_DEVICES'],file=sys.stderr,flush=True)
time.sleep("""
            + sleep
            + """)
print(json.dumps([dict(n_gen=128,samples_ts=[4,5,3],backends='CUDA'),dict(n_prompt=512,samples_ts=[11,12,10],backends='CUDA')]))
sys.exit("""
            + str(code)
            + """)
"""
        )
        p.chmod(0o755)
        s = settings()
        s["model"] = e.dispatch({"op": "model", "data": {"path": str(self.model)}})
        s["build"] = e.register(e.BENCH, p)["sha"]
        return s

    @unittest.skipIf(e.WIN, "POSIX process fixture")
    def test_real_process(self):
        env = os.getenv("CUDA_VISIBLE_DEVICES")
        s = self.fake()

        def query(q):
            r = e.history()[0]
            path = self.root / "logs/apps" / e.BENCH / r["id"] / "1-stderr.txt"
            if not path.read_text():
                return []
            import subprocess

            return [
                [x, g]
                for x in subprocess.check_output(
                    ["pgrep", "-f", str(self.root / "llama-bench.exe")]
                )
                .decode()
                .split()
                for g in ids[:2]
            ]

        with patch.object(e, "inventory", return_value=cards), patch.object(
            e, "smi", side_effect=query
        ):
            e.submit(s)
            r = self.wait()
        self.assertEqual(r["status"], "Complete", r)
        self.assertEqual(r["metrics"]["decode"], 4)
        self.assertEqual(
            (self.root / "logs/apps" / e.BENCH / r["id"] / "1-stderr.txt")
            .read_text()
            .strip(),
            ",".join(ids[:2]),
        )
        self.assertEqual(os.getenv("CUDA_VISIBLE_DEVICES"), env)

    @unittest.skipIf(e.WIN, "POSIX process fixture")
    def test_overlap_cancel(self):
        with patch.object(e, "inventory", return_value=cards), patch.object(
            e, "smi", return_value=[]
        ):
            s = self.fake("20")
            key = e.submit(s)[0]
            time.sleep(0.4)
            with self.assertRaises(ValueError):
                e.submit(s)
            e.dispatch(dict(op="cancel", data=dict(id=key)))
            r = self.wait()
        self.assertEqual(r["status"], "Cancelled")

    @unittest.skipIf(e.WIN, "POSIX process fixture")
    def test_failed_process(self):
        with patch.object(e, "inventory", return_value=cards), patch.object(
            e, "smi", return_value=[]
        ):
            e.submit(self.fake("0", 9))
            r = self.wait()
        self.assertEqual(r["status"], "Failed")
        self.assertFalse(r["verified"])

    @unittest.skipIf(e.WIN, "POSIX process fixture")
    def test_changed_exe(self):
        s = self.fake()
        (self.root / "llama-bench.exe").write_text("different")
        with self.assertRaises(ValueError):
            e.binary(e.BENCH, s["build"])

    def test_pass_requires_concurrent_residency(self):
        rows = [{"samples_ts": [2, 4], "backends": "CUDA"}]
        self.assertTrue(e.placement_pass(rows, ids, True, False)["verified"])
        self.assertFalse(e.placement_pass(rows, ids, False, False)["verified"])
        self.assertFalse(e.placement_pass(rows, ids, True, True)["verified"])
        for other in ("CPU", "NOTCUDA", ""):
            bad = [dict(rows[0], backends=other)]
            self.assertFalse(e.placement_pass(bad, ids, True, False)["verified"])

    def test_old_endurance_result_remains_immutable_and_unranked(self):
        old = dict(verified=True, passes=2, status="Complete")
        with closing(e.db()) as c, c:
            c.execute("insert into runs values(?,?)", ("legacy", e.dump(old)))
        self.assertFalse(e.history()[0]["verified"])
        with closing(e.db()) as c, c:
            self.assertEqual(json.loads(c.execute("select body from runs").fetchone()[0]), old)

    def test_disjoint_server_with_active_benchmark_and_same_unused_port(self):
        e.JOBS["bench"] = dict(tool=e.BENCH, gpus=ids[:2], port=8080)
        try:
            with patch.object(e.threading.Thread, "start"):
                keys = e.submit({**settings("llama"), "gpus": ids[2:]})
                self.assertEqual(len(keys), 1)
                del e.JOBS["bench"]
                with self.assertRaisesRegex(ValueError, "Port"):
                    e.submit({**settings("llama"), "gpus": ids[:2]})
        finally:
            e.JOBS.clear()

    def test_endurance_cannot_combine_incomplete_passes(self):
        class Child:
            pid = 42
            returncode = 0
            def __init__(self, args, **kwargs):
                self.running = True
                kwargs["stdout"].write(json.dumps([
                    dict(n_gen=128, samples_ts=[4,5,3], backends="CUDA"),
                    dict(n_prompt=512, samples_ts=[11,12,10], backends="CUDA")
                ]).encode())

            def poll(self):
                return None if self.running else 0

            def wait(self, **kwargs):
                return 0

        s = self.fake()
        s.update(duration=1, cooldown=0, timeout=10)
        seq = iter([ids[:1], ids[1:2]])
        t = [0]
        current = []
        def spawn(*args, **kwargs):
            proc = Child(*args, **kwargs)
            current.append(proc)
            return proc

        stop = threading.Event()
        def sensor(_):
            t[0] += 31
            return [["42", device] for device in next(seq)]

        def tick(_):
            current[-1].running = False

        j = dict(stop=stop)
        r = dict(id="r", metrics={})
        with patch.object(e, "inventory", return_value=cards), \
             patch.object(e, "smi", side_effect=sensor), \
             patch.object(e, "job_handle"), patch.object(e, "terminate"), \
             patch.object(e.sp, "Popen", side_effect=spawn), \
             patch.object(e.sp, "run", return_value=e.sp.CompletedProcess([],0,b"-m -ngl -b -ub -t -p -n -r -o -sm -ts",b"")), \
             patch.object(stop, "wait", side_effect=tick), \
             patch.object(e.time, "monotonic", side_effect=lambda:t[0]):
            e.execute(j, r, s, self.root, False, "")
        self.assertEqual(r["passes"], 2)
        self.assertEqual(r["observed"], sorted(ids[:2]))
        self.assertFalse(r["verified"])
