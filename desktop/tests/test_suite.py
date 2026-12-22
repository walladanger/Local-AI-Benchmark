import tempfile, threading, time, json, unittest, zipfile, os, shutil
from pathlib import Path
from unittest.mock import patch, Mock
from test_worker import cards, ids, settings, e

s = e.suite


class Queue(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        e.init(self.root)
        self.cards = [dict(g, bus=str(i)) for i, g in enumerate(cards)]
        self.j = {"stop": threading.Event(), "id": "123456"}
        self.models = []
        for name in ["=1+1", "two", "three"]:
            m = self.root / (name + ".gguf")
            m.write_bytes(b"GGUFtest")
            self.models.append(str(m))
        e.model_files(self.root)
        self.a = dict(
            settings=settings(),
            models=self.models,
            formats=["pdf", "csv", "xlsx", "txt"],
            prompts=[512, 2048],
            groups=[[i] for i in ids],
            parallelTest=True,
        )

    def test_wait_timeout(self):
        stop = Mock()
        stop.wait.return_value = False
        with patch.object(
            e, "inventory", return_value=[dict(x, free=3000) for x in self.cards]
        ):
            with self.assertRaisesRegex(RuntimeError, "VRAM"):
                s.release(e, self.cards, stop, 2)

    def test_triple_and_export(self):
        def measure(e, j, req, cs, phase):
            return [
                Path(req["model"]).name,
                cs[0]["name"],
                req["prompt"],
                128,
                33,
                12,
                "Complete",
                "Verified",
                "Simulated",
                *[""] * 8,
                phase,
            ]

        with patch.object(e, "inventory", return_value=self.cards), patch.object(
            s, "single", side_effect=measure
        ), patch.object(s, "release") as recovered:
            s.cycle(e, self.j, self.a)
            self.assertEqual(recovered.call_count, 19)
        result = e.get("lastCycle")
        self.assertEqual(result["count"], 21)
        f = Path(result["folder"])
        self.assertIn("'=1+1", (f / "Results.csv").read_text(encoding="utf-8-sig"))
        self.assertTrue((f / "Results.txt").is_file())
        with zipfile.ZipFile(f / "Results.xlsx") as z:
            self.assertNotIn(b"<f>", z.read("xl/worksheets/sheet1.xml"))
        self.assertEqual(
            len(
                {
                    json.loads(r)["Model"]
                    for r in (f / "Progress.jsonl").read_text().splitlines()[-3:]
                }
            ),
            3,
        )
        if os.getenv("SAMPLE_OUT"):
            shutil.copy(f / "Results.pdf", os.environ["SAMPLE_OUT"])

    def test_no_verified_no_concurrency(self):
        with patch.object(e, "inventory", return_value=self.cards), patch.object(
            s,
            "single",
            return_value=[
                "demo",
                "GPU",
                512,
                128,
                1,
                2,
                "Complete",
                "Unverified",
                "No evidence",
                *[""] * 9,
            ],
        ), patch.object(s, "release"):
            s.cycle(e, self.j, self.a)
        self.assertIn("skipped", e.get("lastCycle")["summary"])

    def test_stops(self):
        self.j["stop"].set()
        with patch.object(e, "inventory", return_value=self.cards), patch.object(
            s, "single"
        ) as run:
            s.cycle(e, self.j, self.a)
            run.assert_not_called()
        self.assertEqual(e.get("lastCycle")["summary"], "Cancelled")

    def test_pinned_failure(self):
        import io

        response = io.BytesIO(b"not an archive")
        response.url = "https://example.org"
        with patch.object(s.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "checksum"):
                s.setup_nv(e, self.j)
        self.assertFalse(list(self.root.rglob("*.zip")))

    @unittest.skipIf(e.WIN, "POSIX subprocess fixture")
    def test_full_queue(self):
        exe = self.root / "llama-bench.exe"
        exe.write_text("""#!/usr/bin/env python3
import json,sys
if '--help' in sys.argv:print('-m -ngl -b -ub -t -p -n -r -o -sm -ts');sys.exit()
print(json.dumps([dict(n_gen=128,samples_ts=[4,5,3],backends='CUDA'),dict(n_prompt=int(sys.argv[sys.argv.index('-p')+1]),samples_ts=[11,12,10],backends='CUDA')]))
""")
        exe.chmod(0o755)
        self.a["settings"]["build"] = e.register(e.BENCH, exe)["sha"]
        self.a.update(groups=[ids[:2]], models=self.models[:2], parallelTest=False)
        with patch.object(e, "SYSTEM", {"gpus": self.cards}), patch.object(
            e, "inventory", return_value=self.cards
        ), patch.object(e, "smi", return_value=[]):
            e.dispatch(dict(op="cycle", data=self.a))
            with self.assertRaises(ValueError):
                s.launch(e, "driver", dict(gpus=ids[:1]))
            for i in range(220):
                if not e.JOBS:
                    break
                time.sleep(0.1)
        self.assertFalse(e.JOBS)
        self.assertEqual(e.get("suiteError"), "")
        self.assertEqual(e.get("lastCycle")["count"], 4)
        self.assertTrue(all(x["metrics"]["decode"] == 4 for x in e.history()))
