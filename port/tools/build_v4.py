import json, os, shutil, sys, re
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from v4_common import *
import v4_decor, v4_proj

def step(m): print('==', m, flush=True)

# ---------------------------------------------------------------- 0. copy
step('copy')
if os.path.exists(OUT): shutil.rmtree(OUT)
shutil.copytree(ROOT + '/bed', OUT)

# ---------------------------------------------------------------- 1. versions
step('versions')
for p in (BP + '/manifest.json', RP + '/manifest.json'):
    m = jl(p); m['header']['version'] = [1, 0, 4]
    for mod in m['modules']: mod['version'] = [1, 0, 4]
    for d in m.get('dependencies', []):
        if 'uuid' in d and d['uuid'] in ('5f1c3a52-7c1e-4f0b-9b8e-1d2a3c4b5e61', 'a7d4e2b1-3c5f-4a69-8e0d-2b1c4d5e6f72'):
            d['version'] = [1, 0, 4]
    jd(p, m)
for wf, uid in (('world_behavior_packs.json', None), ('world_resource_packs.json', None)):
    w = jl(OUT + '/' + wf)
    for e in w: e['version'] = [1, 0, 4]
    jd(OUT + '/' + wf, w, indent=None)

# ---------------------------------------------------------------- 2. render-controller array order (Bedrock sorts arrays by name)
step('render controller order')
NFURN = 24
fe = jl(RP + '/entity/stephen_furniture.entity.json')
desc = fe['minecraft:client_entity']['description']
geo = {}; tex = {}
for i in range(20):
    geo['g%02d' % i] = desc['geometry']['g%d' % i]
    tex['t%02d' % i] = desc['textures']['t%d' % i]
# lever latch models (Java lever.json re-modelled as a door latch) -> furniture 20..23
LEVER_DIRS = {'north': 0, 'east': 90, 'south': 180, 'west': 270}
els, ltex = jmodel('lever')
src, n = tex_png(ltex['0'])
os.makedirs(RP + '/textures/stephen/furniture', exist_ok=True)
shutil.copy(src, RP + '/textures/stephen/furniture/latch.png')
W = Image.open(src).size[0]
def conv_ent_cube(e):
    f, t = e['from'], e['to']; s = W / 16
    c = {'origin': [f[0] - 8, f[1], 8 - t[2]], 'size': [t[0] - f[0], t[1] - f[1], t[2] - f[2]]}
    r = e.get('rotation')
    if r and r.get('angle'):
        a = r['angle']; o = r['origin']
        c['pivot'] = [o[0] - 8, o[1], 8 - o[2]]
        c['rotation'] = {'x': [a, 0, 0], 'y': [0, -a, 0], 'z': [0, 0, -a]}[r['axis']]
    uv = {}
    swap = {'north': 'south', 'south': 'north'}
    for fn, fc in e['faces'].items():
        u = fc.get('uv') or face_uv_default(fn, f, t)
        if fn in ('up', 'down'):
            d = {'uv': [u[2] * s, u[3] * s], 'uv_size': [(u[0] - u[2]) * s, (u[1] - u[3]) * s]}
        else:
            d = {'uv': [u[0] * s, u[1] * s], 'uv_size': [(u[2] - u[0]) * s, (u[3] - u[1]) * s]}
        uv[swap.get(fn, fn)] = d
    c['uv'] = uv
    return c
lcubes = [conv_ent_cube(e) for e in els]
for k, (dn, ry) in enumerate(LEVER_DIRS.items()):
    i = 20 + k
    gid = f'geometry.stephen.furn_{i}'
    jd(f'{RP}/models/entity/stephen/furn_{i}.geo.json', {'format_version': '1.12.0', 'minecraft:geometry': [{
        'description': {'identifier': gid, 'texture_width': W, 'texture_height': W,
                        'visible_bounds_width': 3, 'visible_bounds_height': 3, 'visible_bounds_offset': [0, 0.5, 0]},
        'bones': [{'name': 'root', 'pivot': [0, 8, 0], 'rotation': [0, ry, 0], 'cubes': lcubes}]}]}, indent=None)
    geo['g%02d' % i] = gid; tex['t%02d' % i] = 'textures/stephen/furniture/latch'
desc['geometry'] = geo; desc['textures'] = tex
jd(RP + '/entity/stephen_furniture.entity.json', fe)
rc = jl(RP + '/render_controllers/stephen_furniture.render_controllers.json')
c = rc['render_controllers']['controller.render.stephen.furniture']
c['arrays']['geometries']['Array.g'] = ['Geometry.g%02d' % i for i in range(NFURN)]
c['arrays']['textures']['Array.t'] = ['Texture.t%02d' % i for i in range(NFURN)]
jd(RP + '/render_controllers/stephen_furniture.render_controllers.json', rc)
print('furniture rc:', c['geometry'], c['textures'])

se = jl(RP + '/entity/stephen_stand.entity.json')
sd = se['minecraft:client_entity']['description']
src = jl(RP + '/render_controllers/stephen_stand.render_controllers.json')
for part in ('armor_head', 'armor_chest', 'armor_legs', 'armor_feet'):
    arr = src['render_controllers']['controller.render.stephen.' + part]['arrays']['textures']['Array.t']
    new = []
    for i, t in enumerate(arr):
        old = t.split('.', 1)[1]; nk = 'a%d_%s' % (i, old)
        sd['textures'][nk] = sd['textures'][old]
        new.append('Texture.' + nk)
    src['render_controllers']['controller.render.stephen.' + part]['arrays']['textures']['Array.t'] = new
# check other arrays are sorted
for k, v in src['render_controllers'].items():
    for kind in v.get('arrays', {}).values():
        for an, arr in kind.items():
            if arr != sorted(arr): print('UNSORTED', k, an)
jd(RP + '/render_controllers/stephen_stand.render_controllers.json', src)
jd(RP + '/entity/stephen_stand.entity.json', se)
drc = jl(RP + '/render_controllers/stephen_display.render_controllers.json')
for k, v in drc['render_controllers'].items():
    for kind in v.get('arrays', {}).values():
        for an, arr in kind.items():
            if arr != sorted(arr): print('UNSORTED', k, an)

# ---------------------------------------------------------------- 3. content-log fixes
step('content log fixes')
an = jl(RP + '/animations/stephen_stand.animation.json')
an['animations']['animation.stephen.stand.small'] = {'loop': True, 'bones': {'body': {'scale': 1.0}}}
jd(RP + '/animations/stephen_stand.animation.json', an)
jd(RP + '/models/entity/stephen/empty_marker.geo.json', {'format_version': '1.12.0', 'minecraft:geometry': [{
    'description': {'identifier': 'geometry.stephen.marker_empty', 'texture_width': 16, 'texture_height': 16},
    'bones': [{'name': 'root', 'pivot': [0, 0, 0]}]}]})
me = jl(RP + '/entity/stephen_marker.entity.json')
md = me['minecraft:client_entity']['description']
md['textures'] = {'default': 'textures/stephen/empty'}
md['geometry'] = {'default': 'geometry.stephen.marker_empty'}
md['render_controllers'] = ['controller.render.stephen.marker']
jd(RP + '/entity/stephen_marker.entity.json', me)
jd(RP + '/render_controllers/stephen_marker.render_controllers.json', {'format_version': '1.10.0', 'render_controllers': {
    'controller.render.stephen.marker': {'geometry': 'Geometry.default', 'materials': [{'*': 'Material.default'}],
                                         'textures': ['Texture.default']}}})
assert os.path.exists(RP + '/textures/stephen/empty.png')

# ---------------------------------------------------------------- 4. entity hitboxes / shadows
step('entity hitboxes')
def ent(n): return jl(f'{BP}/entities/{n}.json')
st = ent('stand'); c = st['minecraft:entity']['components']
c['minecraft:collision_box'] = {'width': 0.01, 'height': 0.01}
c['minecraft:custom_hit_test'] = {'hitboxes': [{'width': 0.0, 'height': 0.0, 'pivot': [0, 100, 0]}]}
jd(f'{BP}/entities/stand.json', st)
dp = ent('display'); c = dp['minecraft:entity']['components']
c['minecraft:collision_box'] = {'width': 0.15, 'height': 0.1}
c['minecraft:custom_hit_test'] = {'hitboxes': [{'width': 0.55, 'height': 0.45, 'pivot': [0, 0.2, 0]}]}
dp['minecraft:entity']['description']['properties']['stephen:look'] = {'type': 'bool', 'default': False, 'client_sync': True}
jd(f'{BP}/entities/display.json', dp)
fu = ent('furniture')
fu['minecraft:entity']['description']['properties']['stephen:model']['range'] = [0, 63]
jd(f'{BP}/entities/furniture.json', fu)

# ---------------------------------------------------------------- 5. lever texture hidden (latch model drawn by furniture entity)
step('lever texture')
Image.new('RGBA', (16, 16), (0, 0, 0, 0)).save(RP + '/textures/blocks/lever.png')

# ---------------------------------------------------------------- 6. decor blocks + projected textures
step('decor blocks')
decor, toggles = v4_decor.build()
step('projected textures')
v4_proj.build()

json.dump({'decor': decor, 'toggles': toggles}, open('/tmp/v4_decor_out.json', 'w'))
print('part1 done')

# ---------------------------------------------------------------- 7. signs, outline, scripts
import v4_signs, v4_outline, v4_scripts
step('signs')
signs = v4_signs.build()
json.dump(signs, open('/tmp/v4_signs_out.json', 'w'))
step('outline')
v4_outline.build()
step('scripts')
v4_scripts.build(decor, toggles, signs)
print('all done')

step('command blocks')
import v4_cbs
v4_cbs.run(OUT + '/db')
