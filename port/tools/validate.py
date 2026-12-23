import json, time, os, sys, re
cmds=json.load(open(sys.argv[1]))
uniq=sorted(set(c for c in cmds if c.strip()))
log='/tmp/bds.log'
res={}
f=open('/tmp/bds_in','w')
for i,c in enumerate(uniq):
    pos=os.path.getsize(log)
    cc=c.lstrip('/')
    f.write(f'execute if entity @e[tag=zz_never] run {cc}\n'); f.flush()
    t0=time.time(); out=''
    while time.time()-t0<2:
        time.sleep(0.01)
        if os.path.getsize(log)>pos:
            time.sleep(0.02)
            out=open(log,'rb').read()[pos:].decode('utf8','replace'); break
    res[c]=out.strip()
json.dump(res,open(sys.argv[2],'w'),indent=0)
bad={c:o for c,o in res.items() if 'Syntax' in o or 'Unknown' in o or 'nvalid' in o or not o.startswith('[') or ('No targets' not in o)}
print(len(uniq),'bad',len(bad))
