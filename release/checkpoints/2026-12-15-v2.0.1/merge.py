from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,sys,zlib,json,shutil
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(root/'tools'))
from vpk import entries,pack_v1
base=root/'snapshots/2026-12-15-anime-outline/Claude_Rochelle_Anime_Outline.vpk'
portrait=root/'snapshots/2026-12-15-incap-book/Claude_Rochelle_Incap_Book.vpk'
out=root/'final/v2.0.1/Claude_Rochelle_v2.0.1.vpk'
snapshot=root/'snapshots'/here.name
key='materials/vgui/s_panel_producer_incap.vtf'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def unpack(pkg):
    for name,crc,pre,file,off,size in entries(pkg):
        with file.open('rb') as stream:
            stream.seek(off)
            payload=pre+stream.read(size)
        assert zlib.crc32(payload)==crc
        yield name,payload
assert sha(base)=='a1f1edb6f59e997153fd274c9b05ef1a173f531883f0d750c0e024d0ed3686b8'
assert sha(portrait)=='16e640dbdf6b4cba05e6cc30675e1a2fdc934270e5f0a932c57fcd9167690653'
art=dict(unpack(portrait))[key]
old={}
with TemporaryDirectory(dir=root/'work') as tmp:
    stage=Path(tmp)
    for name,data in unpack(base):
        old[name]=hashlib.sha256(data).hexdigest()
        dst=stage/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(data)
    assert len(old)==46 and key not in old
    (stage/key).write_bytes(art)
    for name in ('addoninfo.txt','credits.txt'):
        shutil.copyfile(here/name,stage/name)
    pack_v1(stage,[*old,key],out)
new={n:hashlib.sha256(data).hexdigest() for n,data in unpack(out)}
assert len(new)==47 and set(new)-set(old)=={key} and new[key]==hashlib.sha256(art).hexdigest()
assert {k for k in old if old[k]!=new[k]}=={'addoninfo.txt','credits.txt'}
summary=dict(version='2.0.1',package=out.name,sha256=sha(out),base=sha(base),portrait=sha(portrait),entries=len(new),added=[key],metadata=['addoninfo.txt','credits.txt'])
(here/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
(out.parent/'SHA256SUMS.txt').write_text(sha(out)+'  '+out.name+'\n',encoding='ascii')
snapshot.mkdir(exist_ok=True)
for f in [out,out.parent/'SHA256SUMS.txt',here/'manifest.json',here/'addoninfo.txt',here/'credits.txt',here/'merge.py']:
    shutil.copy2(f,snapshot)
    assert sha(f)==sha(snapshot/f.name)
print(summary)
