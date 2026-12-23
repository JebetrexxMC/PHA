import anvil
R='/home/user/workspace/pha/java/Horror Map 1.17/region'
class JW:
    def __init__(s): s.regs={}; s.ch={}
    def chunk(s,cx,cz):
        k=(cx,cz)
        if k not in s.ch:
            rk=(cx>>5,cz>>5)
            if rk not in s.regs: s.regs[rk]=anvil.Region.from_file(f'{R}/r.{rk[0]}.{rk[1]}.mca')
            s.ch[k]=anvil.Chunk.from_region(s.regs[rk],cx&31,cz&31)
        return s.ch[k]
    def get(s,x,y,z):
        c=s.chunk(x>>4,z>>4); b=c.get_block(x&15,y,z&15)
        p=b.properties
        return b.id+('['+','.join(f'{k}={v}' for k,v in p.items())+']' if p else '')
