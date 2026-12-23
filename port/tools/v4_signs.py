"""Java invisible signs -> pre-rendered floating sign text entities (stephen:signtext)."""
import json, math, os, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from v4_common import *

COL = {'0': 0x000000, '1': 0x0000AA, '2': 0x00AA00, '3': 0x00AAAA, '4': 0xAA0000, '5': 0xAA00AA, '6': 0xFFAA00,
       '7': 0xAAAAAA, '8': 0x555555, '9': 0x5555FF, 'a': 0x55FF55, 'b': 0x55FFFF, 'c': 0xFF5555, 'd': 0xFF55FF,
       'e': 0xFFFF55, 'f': 0xFFFFFF, 'g': 0xDDD605}
W, H, SC = 96, 48, 2       # canvas in Java font px, upscale factor

def load_font():
    im = Image.open(ROOT + '/bed/resource_packs/stephens_case_rp/font/default8.png').convert('RGBA')
    cw = im.size[0] // 16
    glyph = {}
    for code in range(256):
        cx, cy = code % 16, code // 16
        g = im.crop((cx * cw, cy * cw, cx * cw + cw, cy * cw + cw))
        if cw != 8: g = g.resize((8, 8), Image.NEAREST)
        cols = [x for x in range(8) if any(g.getpixel((x, y))[3] > 0 for y in range(8))]
        w = (max(cols) + 1) if cols else 0
        glyph[code] = (g, w + 1)
    glyph[32] = (glyph[32][0], 4)
    return glyph

def runs(line, default=0x000000):
    out = []; col = default; bold = False; ital = False; i = 0
    while i < len(line):
        ch = line[i]
        if ch == '§' and i + 1 < len(line):
            c = line[i + 1].lower(); i += 2
            if c in COL: col = COL[c]; bold = False; ital = False
            elif c == 'l': bold = True
            elif c == 'o': ital = True
            elif c == 'r': col = default; bold = False; ital = False
            continue
        out.append((ch, col, bold, ital)); i += 1
    return out

def render(text, glyph):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    lines = (text.split('\n') + ['', '', '', ''])[:4]
    for li, line in enumerate(lines):
        rs = runs(line)
        def cw(r):
            code = ord(r[0]) if ord(r[0]) < 256 else 63
            return glyph[code][1] + (1 if r[2] else 0)
        width = sum(cw(r) for r in rs)
        x = W // 2 - width // 2
        y = H // 2 - 20 + li * 10
        for r in rs:
            code = ord(r[0]) if ord(r[0]) < 256 else 63
            g, _ = glyph[code]
            rgb = r[1]
            col = ((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255, 255)
            for gy in range(8):
                for gx in range(8):
                    if g.getpixel((gx, gy))[3] > 0:
                        sh = (1 if gy < 4 else 0) if r[3] else 0
                        for bx in ((0, 1) if r[2] else (0,)):
                            px, py = x + gx + bx + sh, y + gy
                            if 0 <= px < W and 0 <= py < H: img.putpixel((px, py), col)
            x += cw(r)
    return img.resize((W * SC, H * SC), Image.NEAREST)

FACE_YAW = {2: 180, 3: 0, 4: 90, 5: -90}       # Bedrock facing_direction -> yaw the text faces

def build(log=print):
    glyph = load_font()
    signs = jl('/tmp/bsigns.json'); blocks = {(b[0], b[1], b[2]): b[4] for b in jl('/tmp/signblocks.json')}
    os.makedirs(RP + '/textures/stephen/signs', exist_ok=True)
    out = []; textures = {}; arr = []
    k = 0
    for s in signs:
        pos = (s['x'], s['y'], s['z'])
        blk = blocks.get(pos)
        if not blk: continue
        ft = s['FrontText']; txt = ft.get('Text', '')
        if not txt.replace('\n', '').replace('§', '').strip():
            vis = False
        else:
            vis = True
        st = blk['states']
        if 'standing' in blk['name']:
            yaw = st['ground_sign_direction'] * 22.5
            if yaw > 180: yaw -= 360
            yo, zo, f = 0.8333, 0.0467, 0
        else:
            yaw = FACE_YAW[st['facing_direction']]; yo, zo, f = 0.5208, -0.3908, st['facing_direction']
        r = math.radians(yaw)
        fx, fz = -math.sin(r), math.cos(r)        # facing vector for Bedrock yaw
        loc = [pos[0] + 0.5 + fx * zo, pos[1] + yo, pos[2] + 0.5 + fz * zo]
        idx = -1
        if vis:
            name = 's%02d' % k; k += 1
            render(txt, glyph).save(f'{RP}/textures/stephen/signs/{name}.png')
            textures[name] = f'textures/stephen/signs/{name}'
            idx = k  # 1-based
        out.append({'pos': [pos[0], pos[1], pos[2]], 'loc': [round(v, 4) for v in loc], 'yaw': yaw, 'f': f,
                    'tex': idx, 'glow': 1 if ft.get('IgnoreLighting') else 0})
    names = sorted(textures)
    # entity, geometry, render controller
    jd(RP + '/models/entity/stephen/signtext.geo.json', {'format_version': '1.12.0', 'minecraft:geometry': [{
        'description': {'identifier': 'geometry.stephen.signtext', 'texture_width': W * SC, 'texture_height': H * SC,
                        'visible_bounds_width': 2, 'visible_bounds_height': 2, 'visible_bounds_offset': [0, 0, 0]},
        'bones': [{'name': 'root', 'pivot': [0, 0, 0], 'cubes': [{
            'origin': [-8, -4, 0], 'size': [16, 8, 0],
            'uv': {'north': {'uv': [0, 0], 'uv_size': [W * SC, H * SC]}}}]}]}]})
    jd(RP + '/entity/stephen_signtext.entity.json', {'format_version': '1.10.0', 'minecraft:client_entity': {'description': {
        'identifier': 'stephen:signtext',
        'materials': {'default': 'entity_alphatest', 'glow': 'entity_emissive_alpha'},
        'textures': textures, 'geometry': {'default': 'geometry.stephen.signtext'},
        'render_controllers': [{'controller.render.stephen.signtext': "q.property('stephen:sign') > 0 && !q.property('stephen:glow')"},
                               {'controller.render.stephen.signtext_glow': "q.property('stephen:sign') > 0 && q.property('stephen:glow')"}]}}})
    tarr = ['Texture.' + n for n in names]
    rc = lambda mat: {'arrays': {'textures': {'Array.t': tarr}}, 'geometry': 'Geometry.default',
                      'materials': [{'*': mat}], 'textures': ["Array.t[q.property('stephen:sign') - 1]"]}
    jd(RP + '/render_controllers/stephen_signtext.render_controllers.json', {'format_version': '1.10.0', 'render_controllers': {
        'controller.render.stephen.signtext': rc('Material.default'),
        'controller.render.stephen.signtext_glow': rc('Material.glow')}})
    jd(BP + '/entities/signtext.json', {'format_version': '1.21.90', 'minecraft:entity': {
        'description': {'identifier': 'stephen:signtext', 'is_spawnable': False, 'is_summonable': True,
                        'properties': {'stephen:sign': {'type': 'int', 'range': [0, 127], 'default': 0, 'client_sync': True},
                                       'stephen:glow': {'type': 'bool', 'default': False, 'client_sync': True}}},
        'components': {'minecraft:physics': {'has_gravity': False, 'has_collision': False},
                       'minecraft:pushable': {'is_pushable': False, 'is_pushable_by_piston': False},
                       'minecraft:damage_sensor': {'triggers': [{'cause': 'all', 'deals_damage': 'no'}]},
                       'minecraft:collision_box': {'width': 0.01, 'height': 0.01},
                       'minecraft:custom_hit_test': {'hitboxes': [{'width': 0.0, 'height': 0.0, 'pivot': [0, 100, 0]}]},
                       'minecraft:knockback_resistance': {'value': 1}, 'minecraft:persistent': {},
                       'minecraft:fire_immune': {}, 'minecraft:health': {'value': 20, 'max': 20},
                       'minecraft:type_family': {'family': ['stephen', 'signtext', 'inanimate']},
                       'minecraft:conditional_bandwidth_optimization': {}}}})
    # invisible click target that replaces the sign block
    sel = {0: {'origin': [-6, 7, -1], 'size': [12, 9, 2]}, 2: {'origin': [-8, 4.5, 6], 'size': [16, 8, 2]},
           3: {'origin': [-8, 4.5, -8], 'size': [16, 8, 2]}, 4: {'origin': [6, 4.5, -8], 'size': [2, 8, 16]},
           5: {'origin': [-8, 4.5, -8], 'size': [2, 8, 16]}}
    perms = [{'condition': f"q.block_state('stephen:f') == {f}", 'components': {'minecraft:selection_box': b}} for f, b in sel.items()]
    jd(BP + '/blocks/sign_hitbox.json', {'format_version': '1.21.90', 'minecraft:block': {
        'description': {'identifier': 'stephen:sign_hitbox', 'menu_category': {'category': 'none'},
                        'states': {'stephen:f': [0, 2, 3, 4, 5]}},
        'components': {'minecraft:geometry': 'geometry.stephen.empty',
                       'minecraft:material_instances': {'*': {'texture': 'stephen_empty', 'render_method': 'alpha_test'}},
                       'minecraft:collision_box': False, 'minecraft:light_dampening': 0,
                       'minecraft:destructible_by_mining': {'seconds_to_destroy': 1},
                       'minecraft:display_name': 'tile.stephen:sign_hitbox.name',
                       'minecraft:selection_box': sel[0]},
        'permutations': perms}})
    with open(f'{RP}/texts/en_US.lang', 'a') as f: f.write('tile.stephen:sign_hitbox.name=Sign\n')
    log(f'signs: {len(out)} placed, {len(names)} text textures')
    return out

if __name__ == '__main__':
    build()
