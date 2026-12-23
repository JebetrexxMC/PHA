import anvil, glob, json, os, nbtlib
R='/home/user/workspace/pha/java/Horror Map 1.17/region'
cbs=[]; signs=[]; other={}
for f in glob.glob(R+'/*.mca'):
    reg=anvil.Region.from_file(f)
    for cx in range(32):
        for cz in range(32):
            try: c=reg.chunk_data(cx,cz)
            except Exception: continue
            if c is None: continue
            lvl=c['Level']
            for te in lvl['TileEntities']:
                i=te['id'].value
                other[i]=other.get(i,0)+1
                if 'command_block' in i:
                    cbs.append({'x':te['x'].value,'y':te['y'].value,'z':te['z'].value,'Command':te['Command'].value,'auto':(te['auto'].value if 'auto' in te else 0),'name':(te['CustomName'].value if 'CustomName' in te else '')})
                if 'sign' in i:
                    signs.append({'x':te['x'].value,'y':te['y'].value,'z':te['z'].value,**{k:te[k].value for k in ('Text1','Text2','Text3','Text4','Color','GlowingText') if k in te}})
print(other, len(cbs))
json.dump(cbs,open('/tmp/jcbs.json','w')); json.dump(signs,open('/tmp/jsigns.json','w'))
