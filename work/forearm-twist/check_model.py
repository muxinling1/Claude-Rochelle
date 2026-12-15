from pathlib import Path
import sys,struct,zlib,collections
sys.path.insert(0,'tools')
from vpk import entries
for p in ['mesh-detail/Claude_Rochelle_Mesh_Detail.vpk','forearm-twist/Claude_Rochelle_Twist.vpk']:
 data={}
 for n,c,pre,file,off,size in entries(Path('work')/p):
  if 'v_arms_producer_new' not in n:continue
  with file.open('rb') as f:f.seek(off);v=pre+f.read(size)
  assert zlib.crc32(v)==c
  data[n.split('.')[-1]]=v
 m,v,t=[data[k] for k in ['mdl','vvd','vtx']]
 assert m[8:12]==v[8:12]==t[16:20]
 count,offset=struct.unpack_from('<ii',m,156)
 names=[]
 for j in range(count):
  start=offset+216*j;off=start+struct.unpack_from('<i',m,start)[0];names.append(m[off:m.index(b'\0',off)].decode())
 nv=struct.unpack_from('<I',v,16)[0];base=struct.unpack_from('<I',v,56)[0]
 counts=collections.Counter()
 for j in range(nv):
  *weights,i1,i2,i3,k=struct.unpack_from('<3f4B',v,base+48*j)
  assert 1<=k<=3 and abs(sum(weights[:k])-1)<1e-4
  counts.update(names[i] for i in [i1,i2,i3][:k])
 print(p,count,nv,[(n,c) for n,c in counts.items() if 'Forearm' in n])
