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
if __name__=='__main__': unittest.main()
