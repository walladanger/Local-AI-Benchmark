import json, time, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from workers import engine as e

r = e.resources


class Resources(unittest.TestCase):
    def test_sampler(self):
        cards = [
            dict(
                uuid=str(i),
                name="NVIDIA GeForce RTX 3090",
                bus=f"00000000:0{i}:00.0",
                width=8,
                total=24576,
                used=23400,
                temp=89,
            )
            for i in (1, 3)
        ]

        def smi(query):
            if "compute" in query:
                return []
            return [["3", "25", "1510", "9400"], ["1", "30", "1720", "9750"]]

        m = r.Collector()
        with tempfile.TemporaryDirectory() as root:
            m.sample(dict(gpus=cards, cpu="CPU"), smi, Path(root), lambda *a: None)
            first = m.snapshot(60)
            self.assertIsNone(first["values"]["cpu:total"])
            self.assertEqual(len(first["alerts"]), 4)
            self.assertEqual(cards[0]["clock"], 1720)
            self.assertIn("03:00.0", cards[1]["label"])
            time.sleep(0.08)
            m.sample(dict(gpus=cards, cpu="CPU"), smi, Path(root), lambda *a: None)
            data = m.snapshot(60)
            self.assertIn("ram:total", data["values"])
            self.assertIn("rx", data["values"])
            self.assertEqual(len(data["history"]), 2)
            self.assertTrue(data["processes"])
            for line in (
                (Path(root) / "resources/system.jsonl").read_text().splitlines()
            ):
                self.assertNotIn("processes", json.loads(line))
                self.assertNotIn("servers", json.loads(line))

    def test_reset(self):
        x = r.SystemSampler(None)
        io = SimpleNamespace(read_bytes=1, write_bytes=2)
        self.assertEqual(x._rate("x", io, 1), (None, None))
        io.read_bytes += 1048576
        self.assertEqual(x._rate("x", io, 2), (1, 0))
        io.read_bytes = 0
        self.assertEqual(x._rate("x", io, 3), (None, None))

    def test_sensors(self):
        v = {}
        g = [dict(name="NVIDIA GeForce RTX 3090"), dict(name="NVIDIA GeForce RTX 3090")]
        node = dict(
            Text="NVIDIA GeForce RTX 3090",
            Children=[dict(Text="GPU Hot Spot", Value="82.1 °C")],
        )
        r.temperatures(node, g, v)
        self.assertNotIn("hotspot", g[0])
        r.temperatures(node, g[:1], v)
        self.assertEqual(g[0]["hotspot"], 82.1)
        r.temperatures(
            dict(
                Text="AMD Ryzen 7",
                Children=[dict(Text="Core (Tctl/Tdie)", Value="52,4 °C")],
            ),
            g,
            v,
        )
        self.assertEqual(v["cpu:temp"], 52.4)

    def test_limits(self):
        for options in ({"interval": 0}, {"ram": 101}, {"logging": "true"}):
            with self.assertRaises(ValueError):
                r.validate(options)
        with tempfile.TemporaryDirectory() as root:
            for i in range(12):
                r.append(Path(root), dict(i=i), 1)
            self.assertEqual(len(list((Path(root) / "resources").iterdir())), 8)

    def test_history(self):
        m = r.Collector()
        for i in range(3600):
            m.history.append(dict(elapsed=time.time() - 3599 + i, i=i))
        data = m.snapshot(3600)["history"]
        self.assertLessEqual(len(data), 240)
        self.assertEqual(data[-1]["i"], 3599)
        self.assertLessEqual(len(m.snapshot(60)["history"]), 61)

    def test_server_evidence(self):
        def fake(port, path):
            if port == 11434:
                return {"models": [dict(model="loaded", size_vram=100)]}
            if port == 1234:
                return {"data": [dict(id="available")]}
            raise TimeoutError()

        with patch.object(r, "local", side_effect=fake):
            rows = r.Collector().servers()
            self.assertTrue(rows[0]["loaded"])
            self.assertFalse(rows[1]["loaded"])
            self.assertIsNone(rows[1]["vram"])
