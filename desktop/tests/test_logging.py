import unittest, tempfile, os, time, uuid
from pathlib import Path
from unittest.mock import patch
from workers import engine as e


class Logging(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name) / "DEBUGGING LOGS" / "AI Benchmark Control Center"
        env = patch.dict(os.environ, AI_BENCH_LOGS=str(self.folder))
        env.start()
        self.addCleanup(env.stop)
        e.init(Path(d.name) / "Data")

    def test_central_path(self):
        self.assertEqual(e.dispatch({"op":"state"})["logRoot"], str(self.folder))
        self.assertFalse((e.ROOT/"logs").exists())
        self.assertIn("Worker initializing", e.events()[-1])
        try:
            raise ValueError("password=sentinel")
        except ValueError as exc:
            e.failure("test",exc)
        self.assertIn("test_central_path",e.events()[0])
        self.assertNotIn("sentinel",e.events()[0])

    def test_rotation(self):
        log = self.folder/"launcher/events.jsonl"
        for n in range(6):
            log.write_bytes(b" " * 2000001)
            e.log("rotate",n)
        self.assertEqual(len(list(log.parent.glob("events.jsonl.*"))),4)
        self.assertIn("rotate",e.events()[0])

    def test_prune(self):
        key = str(uuid.uuid4())
        folder = self.folder/"apps"/e.BENCH/key
        folder.mkdir(parents=True)
        old=folder/"1-stdout.txt"
        keep=folder/"personal.txt"
        for f in (old,keep):
            f.touch()
            os.utime(f,(1,1))
        (folder/"telemetry.jsonl").write_text('{"elapsed":1}\n')
        e.prune()
        self.assertTrue(keep.exists())
        self.assertFalse(old.exists())
        self.assertEqual(e.trace(key)[0]["elapsed"],1)
        self.assertTrue((e.ROOT/"history.db").exists())
