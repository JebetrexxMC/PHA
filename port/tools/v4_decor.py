"""Convert Java-RP re-modelled vanilla decor blocks (buttons, pressure plates, trapdoors,
fence gates) into Bedrock custom blocks; project barrel/ladder models into vanilla textures."""
import json, os, shutil, sys, collections
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from v4_common import *

# Java vanilla 1.17.1 blockstate rules: state -> (model, x, y)
def button_rot(face, facing):
    y = {'north': 0, 'east': 90, 'south': 180, 'west': 270}[facing]
    if face == 'floor': return 0, y
    if face == 'wall': return 90, y
    return 180, {'north': 180, 'east': 270, 'south': 0, 'west': 90}[facing]

def trapdoor_rot(facing, half, opn):
    y = {'north': 0, 'east': 90, 'south': 180, 'west': 270}[facing]
    if not opn: return ('_top' if half == 'top' else '_bottom'), 0, y
    if half == 'bottom': return '_open', 0, y
    return '_open', 180, {'north': 180, 'east': 270, 'south': 0, 'west': 90}[facing]

def gate_rot(facing, opn):
    return ('_open' if opn else ''), 0, {'south': 0, 'west': 90, 'north': 180, 'east': 270}[facing]

def parse(s):
    n, _, rest = s.partition('[')
    props = dict(kv.split('=') for kv in rest.rstrip(']').split(',') if kv)
    return n, props

def rotpt(p, rx, ry):
    x, y, z = p
    for _ in range((rx // 90) % 4):
        y, z = z, 16 - y
    for _ in range((ry // 90) % 4):
        x, z = 16 - z, x
    return x, y, z

def conv_cube(e, mi):
    f, t = e['from'], e['to']
    c = {'origin': [8 - t[0], f[1], f[2] - 8], 'size': [t[0] - f[0], t[1] - f[1], t[2] - f[2]]}
    r = e.get('rotation')
    if r and r.get('angle'):
        a = r['angle']; o = r['origin']
        c['pivot'] = [8 - o[0], o[1], o[2] - 8]
        c['rotation'] = {'x': [-a, 0, 0], 'y': [0, -a, 0], 'z': [0, 0, a]}[r['axis']]
    if e.get('inflate'): c['inflate'] = e['inflate']
    uv = {}
    for fn, fc in e.get('faces', {}).items():
        u = fc.get('uv') or face_uv_default(fn, f, t)
        m = mi.get(fc.get('texture', '#0').lstrip('#'), 'm0')
        if fn in ('up', 'down'):
            d = {'uv': [u[2], u[3]], 'uv_size': [u[0] - u[2], u[1] - u[3]]}
        else:
            d = {'uv': [u[0], u[1]], 'uv_size': [u[2] - u[0], u[3] - u[1]]}
        d['material_instance'] = m
        if fc.get('rotation'): d['uv_rotation'] = fc['rotation']
        uv[fn] = d
    c['uv'] = uv
    return c

def ensure_tex(ref):
    src, n = tex_png(ref)
    dst = f'{RP}/textures/stephen/block/{n}.png'
    if not os.path.exists(dst) and os.path.exists(src):
        shutil.copy(src, dst)
    tt = jl(f'{RP}/textures/terrain_texture.json')
    key = 'st_block_' + n
    if key not in tt['texture_data']:
        tt['texture_data'][key] = {'textures': f'textures/stephen/block/{n}'}
        jd(f'{RP}/textures/terrain_texture.json', tt)
    return key, has_alpha(src)

def fix_zfight(cubes):
    """Nudge coplanar same-facing overlapping faces of axis-aligned cubes apart."""
    def box(c):
        o, s = c['origin'], c['size']
        return [o[i] for i in range(3)], [o[i] + s[i] for i in range(3)]
    n = 0
    for i in range(len(cubes)):
        if 'rotation' in cubes[i]: continue
        for j in range(i):
            if 'rotation' in cubes[j]: continue
            a0, a1 = box(cubes[i]); b0, b1 = box(cubes[j])
            hit = False
            for ax in range(3):
                o1, o2 = [k for k in range(3) if k != ax]
                ov = (min(a1[o1], b1[o1]) - max(a0[o1], b0[o1]) > 1e-4 and
                      min(a1[o2], b1[o2]) - max(a0[o2], b0[o2]) > 1e-4)
                if not ov: continue
                if abs(a0[ax] - b0[ax]) < 1e-4 or abs(a1[ax] - b1[ax]) < 1e-4:
                    hit = True
            if hit:
                # the smaller cube (usually a detail: drawer, handle) wins by a hair
                vi = cubes[i]['size'][0] * cubes[i]['size'][1] * cubes[i]['size'][2]
                vj = cubes[j]['size'][0] * cubes[j]['size'][1] * cubes[j]['size'][2]
                k = i if vi <= vj else j
                cubes[k]['inflate'] = max(cubes[k].get('inflate', 0), 0.02)
                n += 1
    return n

DECOR_TYPES = {
    'polished_blackstone_button': 'button', 'birch_button': 'button', 'jungle_button': 'button',
    'oak_button': 'button', 'spruce_button': 'button', 'stone_button': 'button', 'warped_button': 'button',
    'stone_pressure_plate': 'plate', 'acacia_trapdoor': 'trapdoor',
    'oak_fence_gate': 'gate', 'crimson_fence_gate': 'gate',
}
BEDROCK_NAME = {'oak_button': 'wooden_button', 'oak_fence_gate': 'fence_gate'}
FUNC = ('command_block', 'piston', 'dispenser', 'dropper', 'noteblock', 'tnt', 'observer', 'rail', 'bell')

def variant_of(jname, props):
    kind = DECOR_TYPES[jname]
    if kind == 'button':
        rx, ry = button_rot(props['face'], props['facing']); return jname, rx, ry
    if kind == 'plate':
        return jname, 0, 0
    if kind == 'trapdoor':
        suf, rx, ry = trapdoor_rot(props['facing'], props['half'], props['open'] == 'true')
        return jname + suf, rx, ry
    suf, rx, ry = gate_rot(props['facing'], props['open'] == 'true')
    return jname + suf, rx, ry

def build(log=print):
    from bworld import BW
    bw = BW('/tmp/bdb')
    jdec = jl('/tmp/jdecor.json')
    lang_add = []
    placements = []   # [x,y,z,blockid,v]
    toggles = {}      # blockid -> {v: v_other}
    skipped = 0
    final = []
    by_type = collections.defaultdict(list)
    for x, y, z, bname, js in jdec:
        jn, props = parse(js)
        if jn not in DECOR_TYPES: continue
        by_type[jn].append((x, y, z, props))
    for jn, items in by_type.items():
        kind = DECOR_TYPES[jn]
        bid = 'stephen:d_' + jn
        variants = {}   # (model,rx,ry) -> v
        need = set()
        for x, y, z, props in items:
            if kind == 'button':
                # keep real buttons that might drive redstone / commands
                near = False
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        for dz in range(-2, 3):
                            try:
                                b = bw.get(x + dx, y + dy, z + dz)
                                nm = b['name'] if b else ''
                            except Exception:
                                nm = ''
                            if any(k in nm for k in FUNC): near = True
                if near: skipped += 1; continue
            key = variant_of(jn, props)
            need.add(key)
            if kind in ('trapdoor', 'gate'):
                p2 = dict(props); p2['open'] = 'false' if props['open'] == 'true' else 'true'
                need.add(variant_of(jn, p2))
            placements.append((x, y, z, key))
        keys = sorted(need)
        for i, k in enumerate(keys): variants[k] = i
        # toggle map
        if kind in ('trapdoor', 'gate'):
            tm = {}
            for x, y, z, props in items:
                p2 = dict(props); p2['open'] = 'false' if props['open'] == 'true' else 'true'
                a, b = variant_of(jn, props), variant_of(jn, p2)
                tm[variants[a]] = variants[b]; tm[variants[b]] = variants[a]
            toggles[bid] = tm
            toggles[bid + '#open'] = [v for k, v in variants.items() if '_open' in k[0]]
        # geometry per variant
        perms = []
        mats_global = {}
        for (model, rx, ry), v in variants.items():
            els, tex = jmodel(model)
            mi = {}; mats = {}
            for k, ref in tex.items():
                if k == 'particle' or not isinstance(ref, str) or ref.startswith('#'): continue
                key, alpha = ensure_tex(ref)
                m = 'm%d' % len(mi); mi[k] = m
                mats[m] = {'texture': key, 'render_method': 'alpha_test' if alpha else 'opaque',
                           'ambient_occlusion': False, 'face_dimming': True}
            cubes = [conv_cube(e, mi) for e in els]
            fix_zfight(cubes)
            gid = f'geometry.stephen.d_{jn}_{v}'
            geo = {'format_version': '1.12.0', 'minecraft:geometry': [{
                'description': {'identifier': gid, 'texture_width': 16, 'texture_height': 16,
                                'visible_bounds_width': 4, 'visible_bounds_height': 4, 'visible_bounds_offset': [0, 1, 0]},
                'bones': [{'name': 'root', 'pivot': [0, 0, 0]},
                          {'name': 'py0', 'parent': 'root', 'pivot': [0, 8, 0], 'rotation': [0, ry, 0]},
                          {'name': 'px0', 'parent': 'py0', 'pivot': [0, 8, 0], 'rotation': [rx, 0, 0], 'cubes': cubes}]}]}
            jd(f'{RP}/models/blocks/d_{jn}_{v}.geo.json', geo, indent=None)
            # world-space AABB (Java coords) after blockstate rotation, clipped to the block
            lo = [99, 99, 99]; hi = [-99, -99, -99]
            for e in els:
                for cx in (e['from'][0], e['to'][0]):
                    for cy in (e['from'][1], e['to'][1]):
                        for cz in (e['from'][2], e['to'][2]):
                            p = rotpt((cx, cy, cz), rx, ry)
                            for i in range(3): lo[i] = min(lo[i], p[i]); hi[i] = max(hi[i], p[i])
            lo = [max(0, min(16, a)) for a in lo]; hi = [max(0, min(16, a)) for a in hi]
            for i in range(3):
                if hi[i] - lo[i] < 1: hi[i] = min(16, lo[i] + 1); lo[i] = hi[i] - 1
            box = {'origin': [lo[0] - 8, lo[1], lo[2] - 8], 'size': [hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]]}
            comps = {'minecraft:geometry': gid, 'minecraft:material_instances': dict(mats, **{'*': mats['m0']}),
                     'minecraft:selection_box': box}
            if kind in ('trapdoor', 'gate'):
                cb = dict(box)
                if kind == 'gate' and '_open' not in model:
                    cb = {'origin': box['origin'], 'size': [box['size'][0], 16 - box['origin'][1], box['size'][2]]}
                comps['minecraft:collision_box'] = cb if '_open' not in model or kind == 'trapdoor' else False
            perms.append({'condition': f"q.block_state('stephen:v') == {v}", 'components': comps})
        comps = {'minecraft:light_dampening': 0, 'minecraft:destructible_by_mining': {'seconds_to_destroy': 1},
                 'minecraft:display_name': f'tile.{bid}.name', 'minecraft:light_emission': 0,
                 'minecraft:geometry': 'geometry.stephen.empty',
                 'minecraft:material_instances': {'*': {'texture': 'stephen_empty', 'render_method': 'alpha_test'}},
                 'minecraft:collision_box': False, 'minecraft:selection_box': {'origin': [-8, 0, -8], 'size': [16, 16, 16]}}
        if kind in ('trapdoor', 'gate'):
            comps['stephen:toggle'] = {}
        blk = {'format_version': '1.21.90', 'minecraft:block': {
            'description': {'identifier': bid, 'menu_category': {'category': 'construction'},
                            'states': {'stephen:v': list(range(max(2, len(variants))))}},
            'components': comps, 'permutations': perms}}
        jd(f'{BP}/blocks/d_{jn}.json', blk)
        pretty = jn.replace('_', ' ').title()
        lang_add.append(f'tile.{bid}.name={pretty}')
        for x, y, z, key in placements:
            final.append([x, y, z, bid, variants[key]])
        placements = []
        log(f'{bid}: {len(variants)} variants')
    log(f'decor placements {len(final)}, functional buttons kept {skipped}')
    with open(f'{RP}/texts/en_US.lang', 'a') as f:
        f.write('\n' + '\n'.join(lang_add) + '\n')
    return final, toggles
