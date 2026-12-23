import anvil, glob, json, nbtlib
R='/home/user/workspace/pha/java/Horror Map 1.17/entities'
from nbt import nbt as N
def py(t):
    if isinstance(t,N.TAG_Compound): return {k:py(t[k]) for k in t.keys()}
    if isinstance(t,N.TAG_List): return [py(v) for v in t.tags]
    v=t.value
    if isinstance(v,(bytearray,bytes)): return list(v)
    if hasattr(v,'__iter__') and not isinstance(v,str): return list(v)
    return v
out=[]
for f in glob.glob(R+'/*.mca'):
    reg=anvil.Region.from_file(f)
    for cx in range(32):
        for cz in range(32):
            try: c=reg.chunk_data(cx,cz)
            except Exception: continue
            if c is None: continue
            for e in c.get('Entities',[]): out.append(py(e))
json.dump(out,open('/tmp/jents.json','w'))
import collections
print(len(out), collections.Counter(e['id'] for e in out))
