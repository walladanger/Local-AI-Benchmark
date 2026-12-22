"""Create the private, offline desktop payload after Cargo's Windows build."""
from pathlib import Path
import sys,zipfile,hashlib,shutil,json,os
src=Path(__file__).resolve().parents[1]
out=src.parent/'stage'
out.mkdir(exist_ok=False)
bin_dir=Path(sys.argv[1])
py=Path(sys.argv[2])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if sha(py)!='76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0':
    raise ValueError('Expected official python-3.13.12-embed-amd64.zip')
with zipfile.ZipFile(py) as z:z.extractall(out/'python')
for name,digest in {'nvidia_ml_py-13.620.70-py3-none-any.whl': 'fc0f62c93a180e6b19ab3f95942aca08d6139ed4208968c95863af499605d201', 'psutil-7.2.2-cp37-abi3-win_amd64.whl': 'eb7e81434c8d223ec4a219b5fc1c47d0417b12be7ea866e24fb5ad6e84b3d988'}.items():
    wheel=src/'vendor'/name
    if sha(wheel)!=digest: raise ValueError('Wheel hash mismatch')
    with zipfile.ZipFile(wheel) as z:
        for part in z.namelist():
            if part.startswith("psutil/") or part=="pynvml.py":z.extract(part,out/'python')
            if part.endswith('/LICENSE'):(out/'psutil-LICENSE.txt').write_bytes(z.read(part))
shutil.copyfile(bin_dir/'obsidian-bench.exe',out/'AI-Benchmark.exe')
shutil.copyfile(bin_dir/'WebView2Loader.dll',out/'WebView2Loader.dll')
(out/'workers').mkdir()
for f in ('pins.json','serve-pins.json','live_bench.py','engine.py','suite.py','transfer.py','system_data.py','resources.py','Catalog.json'):shutil.copy2(src/'workers'/f,out/'workers')
for f in ('README.md','NOTICES.txt','MONITOR-LICENSE.txt'):shutil.copy2(src/f,out)
(out/'.obsidian-070').write_text('AI Benchmark Control Center 0.10.0')
(out/'SHA256SUMS.txt').write_text(''.join(f'{sha(f)}  {f.relative_to(out).as_posix()}\n' for f in sorted(out.rglob('*')) if f.is_file()))
with (src/'packaging/remove-files.nsh').open('w') as h:
    for f in sorted(out.rglob('*')):
        if f.is_file():print('Delete "$INSTDIR\\'+str(f.relative_to(out)).replace('/','\\')+'"',file=h)
    for sub in ('python\\psutil','python','workers'):print('RMDir "$INSTDIR\\'+sub+'"',file=h)
