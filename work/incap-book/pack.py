from pathlib import Path
import sys,hashlib,json,zlib
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parents[1]/'tools'),str(here.parent/'tpose-reference/import')]
from vpk import entries,pack_v1
from SourceIO.library.utils.pylib.vtf import load_vtf_texture
key='materials/vgui/s_panel_producer_incap.vtf'
pkg=here/'Claude_Rochelle_Incap_Book.vpk'
base=here.parents[1]/'snapshots/2026-12-15-anime-outline/Claude_Rochelle_Anime_Outline.vpk'
assert key not in {n for n,*_ in entries(base)}
pack_v1(here/'addon',[key,'addoninfo.txt'],pkg)
found={}
for n,c,pre,f,o,size in entries(pkg):
 with f.open('rb') as stream:
  stream.seek(o);raw=pre+stream.read(size)
 assert zlib.crc32(raw)==c
 found[n]=size
 if n==key:
  pixels,w,h,_=load_vtf_texture(raw)
  assert (w,h)==(256,128)
  alpha=bytes(pixels)[3::4]
  ys=[i//w for i,v in enumerate(alpha) if v]
  assert max(ys)<60
  print('alpha',min(ys),max(ys),h-1-max(ys))
result=dict(sha256=hashlib.sha256(pkg.read_bytes()).hexdigest(),entries=found,canvas=[w,h],occupied_rows=[min(ys),max(ys)],health_top=64)
(here/'manifest.json').write_text(json.dumps(result,indent=2))
print(result)
