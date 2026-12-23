import json, collections
from jworld import JW
j=JW(); d=json.load(open('/tmp/decor.json')); out=[]
for x,y,z,li,b in d:
    n=b['name'].replace('minecraft:','')
    if n in ('redstone_wire','redstone_torch','dark_oak_button'): continue
    try: s=j.get(x,y,z)
    except Exception as e: s='ERR'
    out.append([x,y,z,n,s])
json.dump(out,open('/tmp/jdecor.json','w'))
c=collections.Counter(o[4] for o in out); 
for k,v in sorted(c.items()): print(v,k)
