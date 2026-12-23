import leveldb, struct, sys, json
from bworld import BW
import bnbt
names=set(sys.argv[1].split(','))
bw=BW('/tmp/bdb'); out=[]
for k,v in bw.db.iterate():
    if len(k) in (10,14) and k[-2]==47:
        cx,cz=struct.unpack('<ii',k[:8]); cy=struct.unpack('<b',k[-1:])[0]
        if len(k)==14: continue
        layers=bw.decode(v)
        for li,(idx,pal) in enumerate(layers):
            hit=[i for i,p in enumerate(pal) if p['name'].replace('minecraft:','') in names]
            if not hit: continue
            hs=set(hit)
            for i,pi in enumerate(idx):
                if pi in hs:
                    x=(i>>8)&15; z=(i>>4)&15; y=i&15
                    out.append([cx*16+x,cy*16+y,cz*16+z,li,pal[pi]])
json.dump(out,open(sys.argv[2],'w')); print(len(out))
