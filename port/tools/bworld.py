import leveldb, struct, io, bnbt
class BW:
    def __init__(s,path):
        s.db=leveldb.LevelDB(path); s.cache={}
    def sub(s,cx,cy,cz):
        key=(cx,cy,cz)
        if key in s.cache: return s.cache[key]
        k=struct.pack('<iiBb',cx,cz,47,cy)
        try: data=s.db.get(k)
        except KeyError: data=None
        res=None
        if data: res=s.decode(data)
        s.cache[key]=res; return res
    def decode(s,data):
        b=io.BytesIO(data); ver=b.read(1)[0]
        if ver in (8,9):
            n=b.read(1)[0]
            if ver==9: b.read(1)
        layers=[]
        for _ in range(n):
            hdr=b.read(1)[0]; bits=hdr>>1
            if bits==0:
                idx=[0]*4096
            else:
                per=32//bits; words=(4096+per-1)//per
                arr=struct.unpack(f'<{words}I',b.read(4*words)); mask=(1<<bits)-1; idx=[]
                for w in arr:
                    for j in range(per):
                        idx.append((w>>(j*bits))&mask)
                idx=idx[:4096]
            ps=struct.unpack('<i',b.read(4))[0]
            pal=[]
            for _ in range(ps):
                t=b.read(1)[0]; bnbt.rd_str(b); pal.append(bnbt.plain(bnbt.T(t,bnbt.rd(b,t))))
            layers.append((idx,pal))
        return layers
    def get(s,x,y,z,layer=0):
        sc=s.sub(x>>4,y>>4,z>>4)
        if not sc or layer>=len(sc): return None
        idx,pal=sc[layer]; i=((x&15)<<8)|((z&15)<<4)|(y&15)
        return pal[idx[i]]
def fmt(b):
    if not b: return '-'
    n=b['name'].replace('minecraft:','')
    st=b.get('states',{})
    return n+('['+','.join(f'{k}={v}' for k,v in st.items())+']' if st else '')
