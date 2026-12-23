import sys, shutil, os, json, bnbt, struct
src, dst = sys.argv[1], sys.argv[2]
if os.path.exists(dst): shutil.rmtree(dst)
shutil.copytree(src, dst)
shutil.copytree('/home/user/workspace/pha/tools/testbp', dst+'/behavior_packs/sc_test')
bp=json.load(open(dst+'/world_behavior_packs.json')); bp.append({"pack_id":"0b6a1f3e-1111-4c2d-9e8f-aaaaaaaaaaa1","version":[1,0,0]})
json.dump(bp,open(dst+'/world_behavior_packs.json','w'))
d=open(dst+'/level.dat','rb').read(); items=bnbt.read_all(d[8:]); root=items[0][1].v
root.setdefault('experiments',bnbt.T(10,{})); ex=root['experiments'].v
ex['gametest']=bnbt.T(1,1); ex['experiments_ever_used']=bnbt.T(1,1); ex['saved_with_toggled_experiments']=bnbt.T(1,1)
body=bnbt.write_all(items); open(dst+'/level.dat','wb').write(d[:4]+struct.pack('<I',len(body))+body)
