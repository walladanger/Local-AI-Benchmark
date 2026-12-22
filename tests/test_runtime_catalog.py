import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class RuntimeCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog=json.loads((ROOT/'AI-Benchmarks/Catalog.json').read_text(encoding='utf-8-sig'))
        self.entries={x['id']:x for x in self.catalog}
    def test_catalog_preserves_unique_entries(self):
        self.assertEqual(len(self.entries),len(self.catalog))
        self.assertEqual(sum(x['category']=='benchmark' for x in self.catalog),16)
        self.assertEqual(sum(x['category']=='runtime' for x in self.catalog),14)
        self.assertFalse(any('gpu-z' in x['name'].lower() for x in self.catalog))
    def test_three_runtime_profiles_have_explicit_capabilities(self):
        for key, fmt in [('KoboldCpp','GGUF'),('ExLlamaV3','EXL3'),('Ninfer','.ninfer')]:
            with self.subTest(key=key):
                e=self.entries[key]; self.assertIn(fmt,e['modelFormats']);self.assertTrue(e['url'].startswith('https://github.com/')); self.assertTrue(e['dashboardNotes']);self.assertEqual(e['stage'],'Adapter required');self.assertTrue(e['controls'])
    def test_ninfer_windows_default_single_gpu(self):
        self.assertEqual(self.entries['Ninfer']['name'],'NInfer-3090')
        self.assertEqual(self.entries['Ninfer']['windowsMultiGpu'],'Unverified; disabled until qualified')
    def test_dashboard_consumes_notes(self):
        self.assertIn('$item.dashboardNotes',(ROOT/'AI-Benchmarks/Center.ps1').read_text())
class LiveApiTests(unittest.TestCase):
    """Integration tests against a running Web-Server.ps1 on 127.0.0.1:8765. Skipped when the server is not up."""
    import urllib.request, json
    BASE='http://127.0.0.1:8765'
    def setUp(self):
        try: self._get('/api/system')
        except Exception: self.skipTest('web server not running')
    def _get(self,path):
        import urllib.request, json
        with urllib.request.urlopen(self.BASE+path, timeout=5) as r: return json.loads(r.read())
    def _post(self,path,obj,method='POST'):
        import urllib.request, json
        req=urllib.request.Request(self.BASE+path,data=json.dumps(obj).encode(),headers={'Content-Type':'application/json'},method=method)
        with urllib.request.urlopen(req,timeout=5) as r: return json.loads(r.read())
    def test_system_reports_gpus(self):
        j=self._get('/api/system'); self.assertTrue(j['ok']); self.assertGreaterEqual(len(j['gpus']),1)
    def test_preset_crud_roundtrip(self):
        self.assertTrue(self._post('/api/presets',{'name':'it-preset','prompt':512})['ok'])
        names=[p['name'] for p in self._get('/api/presets')['presets']]
        self.assertIn('it-preset',names)
        loaded=self._get('/api/preset-load?name=it-preset')['preset']; self.assertEqual(loaded['prompt'],512)
        self.assertTrue(self._post('/api/presets',{'name':'it-preset'},method='DELETE')['ok'])
        self.assertNotIn('it-preset',[p['name'] for p in self._get('/api/presets')['presets']])

if __name__=='__main__': unittest.main()
