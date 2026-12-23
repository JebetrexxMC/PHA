"""Script-side v4 data: decor/sign/latch tasks, colored stand names, lever block textures."""
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(__file__))
from v4_common import *

LEVERS = [((12, 8, 126), 'west'), ((-646, 64, -264), 'south'), ((-649, 63, -250), 'south'), ((-652, 70, -253), 'west'),
          ((-626, 56, -267), 'north'), ((-602, 63, -208), 'east'), ((-542, 63, -270), 'east'), ((-519, 69, -236), 'south')]
DIRI = {'north': 0, 'east': 1, 'south': 2, 'west': 3}
COLORS = {24: '§b§l', 25: '§4§l', 26: '§6§l', 27: '§6§l', 29: '§a§l', 30: '§6§l', 31: '§3§l', 33: '§a§l', 34: '§b§l'}
TICK = [('sc_cmd1', [-160, 0, 48, -49, 255, 175]), ('sc_cmd2', [-48, 0, 48, 63, 255, 175])]

def build(decor, toggles, signs, log=print):
    S = BP + '/scripts'
    dtypes = sorted(set(d[3] for d in decor))
    dd = [[d[0], d[1], d[2], dtypes.index(d[3]), d[4]] for d in decor]
    tg = {k: {int(a): b for a, b in v.items()} for k, v in toggles.items() if '#' not in k}
    ov = {k.split('#')[0]: v for k, v in toggles.items() if k.endswith('#open')}
    V4 = {'dtypes': dtypes, 'decor': dd, 'toggles': tg, 'openv': ov,
          'signs': [{'pos': s['pos'], 'loc': [round(c, 4) for c in s['loc']], 'yaw': s['yaw'], 'f': s['f'], 'tex': s['tex'], 'glow': s['glow']} for s in signs],
          'latches': [[p[0], p[1], p[2], 20 + DIRI[d]] for p, d in LEVERS], 'tickingAreas': TICK}
    open(S + '/v4data.js', 'w').write('export const V4 = ' + json.dumps(V4, separators=(',', ':')) + ';\n')
    shutil.copy(os.path.dirname(__file__) + '/v4_main.js', S + '/v4.js')
    m = open(S + '/main.js').read()
    if "./v4.js" not in m:
        m = m.replace("import { DATA } from './data.js';", "import { DATA } from './data.js';\nimport { addTasks } from './v4.js';", 1)
        anchor = "let doneCache;\nfunction runTasks()"
        assert anchor in m
        m = m.replace(anchor, "addTasks(TASKS);\n" + anchor, 1)
        for c in ('summon', 'give', 'particle', 'xp'):
            assert f"name: P('{c}')" in m, c
            m = m.replace(f"registerCommand({{ name: P('{c}')", f"registerCommand({{ name: P('j{c}')")
        open(S + '/main.js', 'w').write(m)
    # colored bold stand names (Java JSON text components)
    dj = open(S + '/data.js').read()
    pre = 'export const DATA = '
    data = json.loads(dj[len(pre):].rstrip().rstrip(';'))
    for i, c in COLORS.items():
        n = data['stands'][i]['name']
        if not n.startswith('§'): data['stands'][i]['name'] = c + n
    open(S + '/data.js', 'w').write(pre + json.dumps(data, ensure_ascii=False) + ';\n')
    # vanilla lever fully hidden (cobblestone base too); latch model drawn by furniture entity
    bj = jl(RP + '/blocks.json')
    bj['lever'] = {'textures': {'up': 'lever', 'down': 'lever', 'side': 'lever'}, 'sound': 'wood'}
    jd(RP + '/blocks.json', bj)
    rebuild_cmd_structures(log)
    log(f'v4data: {len(dd)} decor, {len(signs)} signs, {len(LEVERS)} latches')

def fix_structures(log=print):
    import glob, struct
    for f in glob.glob(BP + '/structures/stephen/cmd_*.mcstructure'):
        d = bytearray(open(f, 'rb').read())
        tag = b'\x08\x07\x00Command'
        i = d.find(tag)
        if i < 0: continue
        j = i + len(tag); n = struct.unpack('<H', d[j:j + 2])[0]
        end = d.find(b'\x01\x04\x00auto', j + 2)
        real = end - (j + 2)
        if real != n:
            d[j:j + 2] = struct.pack('<H', real); open(f, 'wb').write(bytes(d))
            log(f'fixed structure string length {f.split("/")[-1]}: {n} -> {real}')

def rebuild_cmd_structures(log=print):
    """v3 wrote the block_palette entry with an extra nested compound; rebuild each cmd_* structure cleanly."""
    import glob, io, struct, bnbt
    from bnbt import T
    for f in glob.glob(BP + '/structures/stephen/cmd_*.mcstructure'):
        d = open(f, 'rb').read(); b = io.BytesIO(d)
        found = {}
        def s():
            n = struct.unpack('<H', b.read(2))[0]; return b.read(n).decode('utf-8', 'surrogateescape')
        def comp():
            out = {}
            while True:
                x = b.read(1)
                if not x or x[0] == 0: return out
                tt = x[0]; k = s()
                if tt == 10:
                    v = comp()
                    if k in ('states', 'block_entity_data'): found[k] = v
                elif tt == 9:
                    et = b.read(1)[0]; n = struct.unpack('<i', b.read(4))[0]
                    v = (et, [T(et, comp() if et == 10 else bnbt.rd(b, et)) for _ in range(n)])
                else:
                    v = bnbt.rd(b, tt)
                    if k in ('name', 'version') and 'block_entity_data' not in found: found.setdefault(k, (tt, v))
                out[k] = T(tt, v)
        b.read(1); s(); root = comp()
        origin = root['structure_world_origin']
        bed = found['block_entity_data']
        pal = {'name': T(8, found['name'][1]), 'states': T(10, found['states']), 'version': T(3, found['version'][1])}
        new = {
            'format_version': T(3, 1),
            'size': T(9, (3, [T(3, 1)] * 3)),
            'structure': T(10, {
                'block_indices': T(9, (9, [T(9, (3, [T(3, 0)])), T(9, (3, [T(3, -1)]))])),
                'entities': T(9, (10, [])),
                'palette': T(10, {'default': T(10, {
                    'block_palette': T(9, (10, [T(10, pal)])),
                    'block_position_data': T(10, {'0': T(10, {'block_entity_data': T(10, bed)})}),
                })}),
            }),
            'structure_world_origin': origin,
        }
        open(f, 'wb').write(bnbt.write_all([('', T(10, new))]))
        chk = bnbt.read_all(open(f, 'rb').read())
        assert chk[0][1].v['structure'].v['palette'].v['default'].v['block_position_data'].v['0'].v['block_entity_data'].v['Command'].v == bed['Command'].v
    log('rebuilt cmd structures')
