import struct, io
# minimal Bedrock little-endian NBT reader/writer preserving types
END,BYTE,SHORT,INT,LONG,FLOAT,DOUBLE,BARR,STR,LIST,COMP,IARR,LARR=range(13)
class T:
    __slots__=('t','v')
    def __init__(s,t,v): s.t=t; s.v=v
    def __repr__(s): return f'T({s.t},{s.v!r})'
def rd_str(b):
    n=struct.unpack('<H',b.read(2))[0]; return b.read(n).decode('utf-8','surrogateescape')
def rd(b,t):
    if t==BYTE: return struct.unpack('<b',b.read(1))[0]
    if t==SHORT: return struct.unpack('<h',b.read(2))[0]
    if t==INT: return struct.unpack('<i',b.read(4))[0]
    if t==LONG: return struct.unpack('<q',b.read(8))[0]
    if t==FLOAT: return struct.unpack('<f',b.read(4))[0]
    if t==DOUBLE: return struct.unpack('<d',b.read(8))[0]
    if t==BARR: n=struct.unpack('<i',b.read(4))[0]; return b.read(n)
    if t==STR: return rd_str(b)
    if t==LIST:
        et=b.read(1)[0]; n=struct.unpack('<i',b.read(4))[0]
        return (et,[T(et,rd(b,et)) for _ in range(n)])
    if t==COMP:
        d={}
        while True:
            tt=b.read(1)[0]
            if tt==END: return d
            k=rd_str(b); d[k]=T(tt,rd(b,tt))
    if t==IARR: n=struct.unpack('<i',b.read(4))[0]; return list(struct.unpack(f'<{n}i',b.read(4*n)))
    if t==LARR: n=struct.unpack('<i',b.read(4))[0]; return list(struct.unpack(f'<{n}q',b.read(8*n)))
    raise ValueError(t)
def wr_str(o,s):
    e=s.encode('utf-8','surrogateescape'); o.write(struct.pack('<H',len(e))); o.write(e)
def wr(o,t,v):
    if t==BYTE: o.write(struct.pack('<b',v))
    elif t==SHORT: o.write(struct.pack('<h',v))
    elif t==INT: o.write(struct.pack('<i',v))
    elif t==LONG: o.write(struct.pack('<q',v))
    elif t==FLOAT: o.write(struct.pack('<f',v))
    elif t==DOUBLE: o.write(struct.pack('<d',v))
    elif t==BARR: o.write(struct.pack('<i',len(v))); o.write(v)
    elif t==STR: wr_str(o,v)
    elif t==LIST:
        et,items=v; o.write(bytes([et])); o.write(struct.pack('<i',len(items)))
        for it in items: wr(o,et,it.v)
    elif t==COMP:
        for k,x in v.items(): o.write(bytes([x.t])); wr_str(o,k); wr(o,x.t,x.v)
        o.write(b'\0')
    elif t==IARR: o.write(struct.pack('<i',len(v))); o.write(struct.pack(f'<{len(v)}i',*v))
    elif t==LARR: o.write(struct.pack('<i',len(v))); o.write(struct.pack(f'<{len(v)}q',*v))
def read_all(data):
    b=io.BytesIO(data); out=[]
    while b.tell()<len(data):
        t=b.read(1)[0]; name=rd_str(b); out.append((name,T(t,rd(b,t))))
    return out
def write_all(items):
    o=io.BytesIO()
    for name,x in items: o.write(bytes([x.t])); wr_str(o,name); wr(o,x.t,x.v)
    return o.getvalue()
def plain(x):
    if isinstance(x,T): x=x.v if x.t!=LIST else [plain(i) for i in x.v[1]]
    if isinstance(x,dict): return {k:plain(v) for k,v in x.items()}
    return x
