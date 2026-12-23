"""v5: build v4, copy to v5 and apply the v5 fixes."""
import json, os, shutil, sys, re, math, subprocess
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
ROOT = '/home/user/workspace/pha'
V4 = ROOT + '/v4'; OUT = ROOT + '/v5'
BP = OUT + '/behavior_packs/stephens_case_bp'; RP = OUT + '/resource_packs/stephens_case_rp'
VER = [1, 0, 5]

def jl(p):
    with open(p) as f: return json.load(f)
def jd(p, d, indent=1):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f: json.dump(d, f, indent=indent, ensure_ascii=False)
def step(m): print('==', m, flush=True)

if '--skip-v4' not in sys.argv:
    subprocess.check_call([sys.executable, ROOT + '/tools/build_v4.py'])
step('copy v4 -> v5')
if os.path.exists(OUT): shutil.rmtree(OUT)
shutil.copytree(V4, OUT)

# ---------------------------------------------------------------- versions
step('versions')
OURS = ('5f1c3a52-7c1e-4f0b-9b8e-1d2a3c4b5e61', 'a7d4e2b1-3c5f-4a69-8e0d-2b1c4d5e6f72')
for p in (BP + '/manifest.json', RP + '/manifest.json'):
    m = jl(p); m['header']['version'] = VER
    for mod in m['modules']: mod['version'] = VER
    for d in m.get('dependencies', []):
        if d.get('uuid') in OURS: d['version'] = VER
    jd(p, m)
for wf in ('world_behavior_packs.json', 'world_resource_packs.json'):
    w = jl(OUT + '/' + wf)
    for e in w: e['version'] = VER
    jd(OUT + '/' + wf, w, indent=None)

# ---------------------------------------------------------------- Java RP sound overrides of vanilla events
step('sounds')
sdp = RP + '/sounds/sound_definitions.json'
sd = jl(sdp); defs = sd['sound_definitions'] if 'sound_definitions' in sd else sd
OVR = {
    'mob.cow.step': ['mob/cow/step%d' % i for i in range(1, 5)],
    'mob.cow.say': ['mob/cow/say%d' % i for i in range(1, 5)],
    'mob.cow.hurt': ['mob/cow/hurt%d' % i for i in range(1, 4)],
    'mob.pig.say': ['mob/pig/say%d' % i for i in range(1, 4)],
    'mob.pig.death': ['mob/pig/death'],
    'mob.zombie.say': ['mob/zombie/say%d' % i for i in range(1, 4)],
    'mob.zombie.hurt': ['mob/zombie/hurt1', 'mob/zombie/hurt2'],
    'mob.slime.attack': ['mob/slime/attack1', 'mob/slime/attack2'],
    'mob.chicken.step': ['mob/chicken/step1', 'mob/chicken/step2'],
    'mob.chicken.plop': ['mob/chicken/plop'],
    'random.click': ['random/click'],
    'record.cat': ['music/game/records/cat'],
    'record.chirp': ['music/game/records/chirp'],
    'record.blocks': ['music/game/records/blocks'],
    'music.game.endboss': ['music/game/end/boss'],
}
for ev, files in OVR.items():
    ok = [f for f in files if os.path.exists(f'{RP}/sounds/{f}.ogg')]
    assert ok, ev
    cat = 'record' if ev.startswith('record') else ('music' if ev.startswith('music') else ('ui' if ev == 'random.click' else 'neutral'))
    defs[ev] = {'category': cat, 'sounds': [{'name': 'sounds/' + f, 'volume': 1.0, 'load_on_low_memory': True} for f in ok],
                'min_distance': 0.0, 'max_distance': 64.0}
jd(sdp, sd)

# ---------------------------------------------------------------- behaviour entities: lit property, body follows head
step('entities')
LIT = {'type': 'int', 'range': [0, 16], 'default': 0, 'client_sync': True}
for f in ('stand', 'furniture', 'signtext'):
    p = f'{BP}/entities/{f}.json'; d = jl(p); e = d['minecraft:entity']
    if f in ('stand', 'furniture'):
        e['description'].setdefault('properties', {})[f'stephen:lit'] = LIT
    e['components']['minecraft:body_rotation_always_follows_head'] = {}
    if f == 'stand':
        # tiny but non-zero pick box at the feet; never in the way of the crosshair
        e['components']['minecraft:custom_hit_test'] = {'hitboxes': [{'width': 0.01, 'height': 0.01, 'pivot': [0, 100, 0]}]}
    jd(p, d)

# ---------------------------------------------------------------- render: lit variants + name-tag anchor
step('render controllers')
os.makedirs(RP + '/textures/stephen/misc', exist_ok=True)
Image.new('RGBA', (16, 16), (0, 0, 0, 0)).save(RP + '/textures/stephen/misc/clear.png')
jd(RP + '/models/entity/stephen/anchor.geo.json', {'format_version': '1.12.0', 'minecraft:geometry': [{
    'description': {'identifier': 'geometry.stephen.anchor', 'texture_width': 16, 'texture_height': 16,
                    'visible_bounds_width': 2, 'visible_bounds_height': 3, 'visible_bounds_offset': [0, 1, 0]},
    'bones': [{'name': 'anchor', 'pivot': [0, 0, 0], 'cubes': [{'origin': [-0.05, 0, -0.05], 'size': [0.1, 0.1, 0.1], 'uv': [0, 0]}]}]}]}, indent=None)
# brightness emulation: light level L (lit = L + 1) -> darken by a black overlay
DARK = "math.clamp(1.0 - (0.12 + 0.88 * math.pow((q.property('stephen:lit') - 1) / 15.0, 1.25)), 0.0, 0.9)"
def add_lit(rc_file, ent_file):
    rc = jl(rc_file); ctrls = rc['render_controllers']
    for k in list(ctrls):
        if k.endswith('_lit'): continue
        c = json.loads(json.dumps(ctrls[k]))
        c['ignore_lighting'] = True
        c['overlay_color'] = {'r': 0.0, 'g': 0.0, 'b': 0.0, 'a': DARK}
        ctrls[k + '_lit'] = c
    jd(rc_file, rc)
    ce = jl(ent_file); desc = ce['minecraft:client_entity']['description']
    out = []
    for r in desc['render_controllers']:
        if isinstance(r, str): name, cond = r, 'true'
        else: (name, cond), = r.items()
        out.append({name: f"({cond}) && q.property('stephen:lit') == 0"})
        out.append({name + '_lit': f"({cond}) && q.property('stephen:lit') > 0"})
    desc['render_controllers'] = out
    return ce, desc
sp = RP + '/render_controllers/stephen_stand.render_controllers.json'
ep = RP + '/entity/stephen_stand.entity.json'
ce, desc = add_lit(sp, ep)
desc['geometry']['anchor'] = 'geometry.stephen.anchor'
desc['textures']['clear'] = 'textures/stephen/misc/clear'
desc['render_controllers'].append('controller.render.stephen.anchor')
jd(ep, ce)
rc = jl(sp)
rc['render_controllers']['controller.render.stephen.anchor'] = {'geometry': 'Geometry.anchor', 'materials': [{'*': 'Material.default'}], 'textures': ['Texture.clear']}
jd(sp, rc)
fp = RP + '/render_controllers/stephen_furniture.render_controllers.json'
fe = RP + '/entity/stephen_furniture.entity.json'
ce, desc = add_lit(fp, fe); jd(fe, ce)

# ---------------------------------------------------------------- furniture: bake bone rotations into the cubes
step('furniture bake')
def R(axis, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    if axis == 0: return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == 1: return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def euler_to_m(r):
    # Bedrock geometry convention (Blockbench codec): M = Rz(-rz) Ry(ry) Rx(-rx)
    return R(2, -r[2]) @ R(1, r[1]) @ R(0, -r[0])
def m_to_euler(M):
    sb = -M[2][0]
    if abs(sb) > 0.99999:
        b = math.copysign(90.0, sb); a = 0.0
        c = math.degrees(math.atan2(-M[0][1], M[1][1]))
    else:
        b = math.degrees(math.asin(sb))
        a = math.degrees(math.atan2(M[2][1], M[2][2]))
        c = math.degrees(math.atan2(M[1][0], M[0][0]))
    r = [-a, b, -c]
    return [round(v, 4) + 0.0 for v in r]
def bake(path):
    d = jl(path); g = d['minecraft:geometry'][0]
    bones = {b['name']: b for b in g['bones']}
    memo = {}
    def aff(name):
        if name in memo: return memo[name]
        b = bones[name]
        M, t = (np.eye(3), np.zeros(3)) if not b.get('parent') else aff(b['parent'])
        if b.get('rotation') and any(b['rotation']):
            Rb = euler_to_m(b['rotation']); pv = np.array(b.get('pivot', [0, 0, 0]), float)
            # x -> M (Rb (x - pv) + pv) + t
            t = M @ (pv - Rb @ pv) + t; M = M @ Rb
        memo[name] = (M, t); return memo[name]
    cubes = []
    for b in g['bones']:
        if not b.get('cubes'): continue
        M, t = aff(b['name'])
        for c in b['cubes']:
            c = dict(c)
            Mc, tc = M, t
            if c.get('rotation') and any(c['rotation']):
                Rc = euler_to_m(c['rotation']); pv = np.array(c.get('pivot', [0, 0, 0]), float)
                tc = M @ (pv - Rc @ pv) + t; Mc = M @ Rc
            dvec = Mc.T @ tc
            c['origin'] = [round(c['origin'][i] + dvec[i], 5) + 0.0 for i in range(3)]
            if np.allclose(Mc, np.eye(3)):
                c.pop('rotation', None); c.pop('pivot', None)
            else:
                c['rotation'] = m_to_euler(Mc); c['pivot'] = [0, 0, 0]
                assert np.allclose(euler_to_m(c['rotation']), Mc, atol=1e-4), (path, c['rotation'])
            cubes.append(c)
    g['bones'] = [{'name': 'root', 'pivot': [0, 0, 0], 'cubes': cubes}]
    jd(path, d, indent=None)
    return len(cubes)
n = 0
for i in range(24):
    p = f'{RP}/models/entity/stephen/furn_{i}.geo.json'
    if os.path.exists(p): n += bake(p)
print('baked cubes', n)

# ---------------------------------------------------------------- 3D held items (attachables, Java hand model)
step('attachables')
dj = open(BP + '/scripts/data.js').read(); DATA = json.loads(dj[dj.index('{'):dj.rindex('}') + 1])
na = 0
for fn in sorted(os.listdir(BP + '/items')):
    it = jl(BP + '/items/' + fn)['minecraft:item']; iid = it['description']['identifier']; key = iid.split(':')[1]
    info = DATA['items'].get(key)
    if not info: print('  no item data', iid); continue
    mref = 'minecraft:%s|%s' % (info['base'], info['cmd'] if info['cmd'] is not None else '')
    mdl = DATA['models'].get(mref)
    if not mdl: print('  no model', iid, mref); continue
    mk = mdl['mk']
    hp = f'{RP}/models/entity/stephen/hand_{mk}.geo.json'
    if not os.path.exists(hp): print('  no hand geo', iid, mk); continue
    hg = jl(hp); g = hg['minecraft:geometry'][0]
    g['description']['identifier'] = f'geometry.stephen.att_{mk}'
    for b in g['bones']:
        if not b.get('parent'):
            b['name'] = 'stephen_att'
            b['binding'] = "c.item_slot == 'main_hand' ? 'rightarm' : 'leftarm'"
        elif b['parent'] == 'rightarm':
            b['parent'] = 'stephen_att'
    jd(f'{RP}/models/entity/stephen/att_{mk}.geo.json', hg, indent=None)
    jd(f'{RP}/attachables/{key}.json', {'format_version': '1.10.0', 'minecraft:attachable': {'description': {
        'identifier': iid,
        'materials': {'default': 'entity_alphatest', 'enchanted': 'entity_alphatest_glint'},
        'textures': {'default': f'textures/stephen/items/hand_{mk}', 'enchanted': 'textures/misc/enchanted_item_glint'},
        'geometry': {'default': f'geometry.stephen.att_{mk}'},
        'render_controllers': ['controller.render.item_default']}}})
    na += 1
print('attachables', na)

# ---------------------------------------------------------------- scripts
step('scripts')
shutil.copy(ROOT + '/tools/v5_main.js', BP + '/scripts/v5.js')
mp = BP + '/scripts/main.js'; s = open(mp).read()
if "./v5.js" not in s:
    s = s.replace("import { addTasks } from './v4.js';", "import { addTasks } from './v4.js';\nimport './v5.js';")
# advancements: Java chat message only (no toast / title)
old = """  let q = toastQueue.get(player.id);
  if (!q) { q = []; toastQueue.set(player.id, q); }
  q.push(key);
  if (q.length === 1) showToast(player);
}"""
assert old in s
s = s.replace(old, "}")
s = s.replace("world.sendMessage(`${player.name} has ${challenge ? 'completed the challenge' : 'reached the goal'} ${br}[${PLAIN(a.title)}]`);",
              "world.sendMessage(`${player.name} has ${challenge ? 'completed the challenge' : 'made the advancement'} ${br}[${PLAIN(a.title)}]`);")
open(mp, 'w').write(s)

# ---------------------------------------------------------------- command blocks
step('command blocks')
import v4_cbs
REPL = [
    ('setblock -650 55 -259 minecraft:red_sandstone_wall', 'setblock -650 55 -259 minecraft:cobblestone'),
    ('setblock -650 56 -259 minecraft:prismarine_wall', 'setblock -650 56 -259 minecraft:light_gray_wool'),
    ('minecraft:block.stone.step', 'step.stone'),
]
def fix5(cmd, pos):
    c = cmd
    for a, b in REPL: c = c.replace(a, b)
    if c.startswith('setblock -649 55 -259 minecraft:jungle_fence'): c = 'setblock -649 55 -259 minecraft:cobblestone'
    return c, 0
v4_cbs.fix = fix5
v4_cbs.run(OUT + '/db')
print('done')
