from contextlib import closing
import json, os, sqlite3, tempfile, unittest, threading, zipfile, sys, time
from pathlib import Path
from unittest.mock import patch
from test_worker import e, cards, ids, settings, Fixture
import http.server


class Release(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        e.init(self.root)
        self.target = self.root / "target.gguf"
        self.target.write_bytes(b"GGUFtarget")
        self.draft = self.root / "draft.gguf"
        self.draft.write_bytes(b"GGUFdraft")

    def test_dflash_requires_separate_registered_draft(self):
        s = {**settings("DFlash"), "draftModel": str(self.target)}
        e.model_files(self.root)
        with self.assertRaises(ValueError):
            e.arguments(s, cards[:2], self.target)
        s["draftModel"] = str(self.draft)
        args = e.arguments(s, cards[:2], self.target)
        self.assertIn("draft-dflash", args)
        self.assertEqual(args[args.index("--spec-draft-model") + 1], str(self.draft))
        with self.assertRaises(ValueError):
            e.arguments({**s, "spec": "none"}, cards[:2], self.target)
        self.draft.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            e.arguments(s, cards[:2], self.target)

    def test_mtp_and_kobold(self):
        args = e.arguments(
            {**settings("llama"), "spec": "draft-mtp"}, cards[:2], self.target
        )
        self.assertIn("draft-mtp", args)
        args = e.arguments(
            {**settings("KoboldCpp"), "kv": "q8_0"}, cards[:2], self.target
        )
        self.assertIn("--quantkv", args)
        self.assertNotIn("--flashattention", args)

    def test_ninfer_profiles(self):
        s = {**settings("Ninfer"), "spec": "dflash2", "draftTokens": 8, "kv": "int8"}
        args = e.arguments(s, cards[:1], self.root / "a.ninfer")
        self.assertEqual(
            args[-6:],
            ["--spec", "dflash2", "--draft-tokens", "8", "--kv-dtype", "int8"],
        )
        with self.assertRaises(ValueError):
            e.arguments(s, cards[2:], self.root / "a.ninfer")
        with self.assertRaises(ValueError):
            e.arguments({**s, "spec": "invented"}, cards[:1], self.root / "a.ninfer")

    def test_guard_failure_stops_the_rest_of_series(self):
        with patch.object(
            e, "inventory", return_value=[{**g, "temp": 90} for g in cards]
        ):
            e.submit({**settings(), "series": "Prompt sweep"})
            for _ in range(100):
                if not e.JOBS:
                    break
                time.sleep(0.03)
            self.assertFalse(e.JOBS)
            self.assertEqual([r["status"] for r in e.history()], ["Failed"])

    def test_multifile_model(self):
        a = self.root / "a-00001-of-00002.gguf"
        b = self.root / "a-00002-of-00002.gguf"
        a.write_bytes(b"GGUFa")
        with self.assertRaises(ValueError):
            e.fingerprint(a, None)
        b.write_bytes(b"GGUFb")
        before = e.fingerprint(a, None)
        b.write_bytes(b"GGUFc")
        self.assertNotEqual(e.fingerprint(a, None), before)
        (self.root / "mmproj.gguf").write_bytes(b"GGUF")
        e.model_files(self.root)
        self.assertEqual(len(e.get("catalog")), 3)
        self.assertNotIn(str(b), e.get("paths"))

    def test_ollama_loopback(self):
        s = settings("Ollama")
        before = dict(os.environ)
        env = e.ollama_env(s)
        self.assertEqual(e.arguments(s, cards[:2], None), ["serve"])
        self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
        self.assertEqual(env["OLLAMA_HOST"], "127.0.0.1:8080")
        self.assertEqual(before, dict(os.environ))
        with self.assertRaises(ValueError):
            e.ollama_env({**s, "kv": "q8_0"})
        self.assertEqual(
            e.ollama_env({**s, "kv": "q8_0", "flash": "on"})["OLLAMA_KV_CACHE_TYPE"],
            "q8_0",
        )

    def test_guards(self):
        with self.assertRaises(ValueError):
            e.guard(cards, {**settings(), "powerStop": 24})
        with self.assertRaises(ValueError):
            e.guard([{**cards[1], "watts": None}], {**settings(), "powerStop": 300})
        with self.assertRaises(ValueError):
            e.validate({**settings(), "stressSeconds": 900})
        with self.assertRaises(ValueError):
            e.arguments(settings(e.GPU), cards[:2], None, self.root)

    def test_endpoint_parser(self):
        s = {**settings(e.CLIENT), "model": "qwen:latest"}
        args = e.arguments(s, [], None, self.root)
        self.assertIn("http://127.0.0.1:8080/v1", args)
        record = dict(
            model=s["model"],
            phases={
                "single": {"gen_tok_per_s": {"median": 40.0}, "ttft": {"median": 0.1}},
                "parallel": {
                    "1": {"aggregate_tok_per_s": 40, "ok_requests": 1, "requests": 2}
                },
            },
        )
        data = {"targets": {"default": record}}
        self.assertEqual(e.vendor_metrics(e.CLIENT, data, s), dict(decode=40, ttft=100))
        with self.assertRaises(ValueError):
            e.vendor_metrics(e.CLIENT, data, {**s, "model": "other"})
        with self.assertRaises(ValueError):
            e.arguments({**s, "model": "--submit"}, [], None, self.root)

    def test_worker_api_series(self):
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                keys = e.submit(
                    {
                        **settings("API"),
                        "model": "unit",
                        "gpus": [],
                        "repeats": 1,
                        "port": srv.server_port,
                        "series": "Prompt sweep",
                        "accessKey": "test-secret",
                    }
                )
                for _ in range(200):
                    if not e.JOBS:
                        break
                    time.sleep(0.03)
                self.assertFalse(e.JOBS)
                rows = e.history()[::-1]
                self.assertEqual([r["id"] for r in rows], keys)
                self.assertEqual(
                    [r["settings"]["prompt"] for r in rows], [512, 2048, 8192]
                )
                self.assertTrue(all(r["status"] == "Complete" for r in rows))
                self.assertNotIn("test-secret", e.dump(rows))
            finally:
                srv.shutdown()

    def test_cancel_sequence(self):
        with patch.object(e.threading.Thread, "start"):
            keys = e.submit(
                {**settings("API"), "gpus": [], "series": "Concurrency sweep"}
            )
            try:
                self.assertEqual(len(keys), 4)
                e.dispatch(dict(op="cancel", data={"id": keys[1], "group": True}))
                self.assertTrue(all(e.JOBS[k]["stop"].is_set() for k in keys))
            finally:
                for key in keys:
                    e.JOBS.pop(key)

    @unittest.skipIf(e.WIN, "POSIX fixture")
    def test_gpu_cli_and_trace(self):
        p = self.root / "gpu_bench.exe"
        p.write_text("#!" + sys.executable + "\n" + """import json,sys,time
if '--help' in sys.argv:
 print('--devices --precisions --matrix --compute-iters --mem --seconds --report')
 sys.exit()
data={"devices":[{"cuda_index":0,"compute":[{"precision":"fp32","throughput_unit":"TFLOP/s","throughput":42}],"memory":{"d2d_bandwidth_gbs":321}}]}
with open(sys.argv[-1],'w') as f:json.dump(data,f)
time.sleep(.1)
""")
        p.chmod(0o755)
        s = {**settings(e.GPU), "build": e.register(e.GPU, p)["sha"], "gpus": ids[:1]}
        with patch.object(e, "inventory", return_value=cards), patch.object(
            e, "smi", return_value=[]
        ):
            k = e.submit(s)[0]
            for _ in range(100):
                if not e.JOBS:
                    break
                time.sleep(0.03)
            r = e.history()[0]
            self.assertEqual(r["status"], "Complete", r["message"])
            self.assertEqual(r["metrics"]["fp32"], 42)
            self.assertEqual(r["metrics"]["bandwidth"], 321)
            self.assertFalse(r["verified"])
            self.assertEqual(e.trace(k)[0]["devices"], cards[:1])

    def test_sensor_csv(self):
        p = self.root / "sensor.csv"
        p.write_bytes(
            "Time;GPU Temperature [°C];GPU Power [W];GPU Power [W]\n1;64,1;220;210\n2;55;219;251,5\n".encode(
                "cp1252"
            )
        )
        e.import_data(p, "HWiNFO")
        self.assertEqual(
            e.history()[0]["metrics"], {"maxTemp": 64.1, "maxPower": 251.5}
        )
        self.assertFalse(e.history()[0]["verified"])

    def test_backup_and_summary(self):
        e.manual(dict(score=1200, phase="PRE", notes="secret-path", tool="OCCT"))
        self.assertFalse(e.history()[0]["verified"])
        e.save_copy("backup")
        e.save_copy("support")
        with closing(sqlite3.connect(next((self.root / "exports").glob("*.db")))) as b:
            self.assertEqual(b.execute("select count(*) from runs").fetchone()[0], 1)
        with zipfile.ZipFile(next((self.root / "exports").glob("*.zip"))) as z:
            self.assertNotIn("secret-path", z.read("diagnostics.json").decode())
        self.assertIn("1 records", e.health()["Database"])
        a = e.dispatch(dict(op="state"))
        self.assertIsNone(
            e.dispatch(dict(op="state", data={"historyVersion": a["historyVersion"]}))[
                "runs"
            ]
        )
        with self.assertRaises(ValueError):
            e.manual(dict(score=float("nan"), phase="PRE", tool="OCCT"))

    def test_xlsx(self):
        e.workbook(dict(rows=[["A", "B"], ["=BAD() < &", 1.25]]))
        out = next((self.root / "exports").glob("*.xlsx"))
        with zipfile.ZipFile(out) as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn(b"<f>", z.read("xl/worksheets/sheet1.xml"))
        try:
            import openpyxl
        except ImportError:
            return
        w = openpyxl.load_workbook(out)
        self.assertEqual(w.active["A2"].data_type, "s")
        self.assertEqual(w.active["B2"].value, 1.25)
        self.assertEqual(w.active["A2"].value, "=BAD() < &")
        w.close()
