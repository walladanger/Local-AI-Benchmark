import json, tomllib
from pathlib import Path
seen=set()
with open('NOTICES.txt','w',encoding='utf8') as f:
 print('AI Benchmark Control Center 0.7.0\nThird-party notices\n\nMicrosoft Edge WebView2Loader is a Microsoft WebView2 SDK component.\nhttps://www.nuget.org/packages/Microsoft.Web.WebView2\nPython 3.13.12 includes its license at python/LICENSE.txt.\nOther tools in the catalog are separate downloads under their own terms.\n',file=f)
 def add(path):
    for file in sorted(path.glob('*')):
        if file.name.lower().startswith(('license','notice','licence','copying','ofl.')) and file.is_file() and file.stat().st_size<100000:
            t=file.read_text(encoding='utf8',errors='ignore').strip()
            if t not in seen:
                print('\n'.join(x.rstrip() for x in t.splitlines()),file=f);seen.add(t)
 for name,item in json.load(open('package-lock.json'))['packages'].items():
    if name and (p:=Path(name)).is_dir():
        print('\n',name,item['version'],item.get('license',''),file=f);add(p)
 root=Path.home()/'.cargo/registry/src'
 for item in tomllib.load(open('src-tauri/Cargo.lock','rb'))['package']:
    for d in root.glob('*/'+item['name']+'-'+item['version']):
        p=tomllib.load((d/'Cargo.toml').open('rb'))['package']
        print('\n',item['name'],item['version'],p.get('license',''),file=f);add(d)
