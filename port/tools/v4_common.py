import json, os, shutil, math
from PIL import Image

ROOT = '/home/user/workspace/pha'
OUT = ROOT + '/v4'
BP = OUT + '/behavior_packs/stephens_case_bp'
RP = OUT + '/resource_packs/stephens_case_rp'
JRP = ROOT + '/jrp/assets/minecraft'


def jl(p):
    with open(p) as f:
        return json.load(f)


def jd(p, d, indent=1):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        json.dump(d, f, indent=indent, ensure_ascii=False)


def jmodel(name):
    """Load a Java block model, resolving parent chain for elements/textures."""
    d = jl(f'{JRP}/models/block/{name}.json')
    tex = dict(d.get('textures', {}))
    els = d.get('elements')
    par = d.get('parent')
    while els is None and par:
        pn = par.split('/')[-1]
        p = jl(f'{JRP}/models/block/{pn}.json')
        for k, v in p.get('textures', {}).items():
            tex.setdefault(k, v)
        els = p.get('elements')
        par = p.get('parent')
    # resolve texture variables
    def res(v, depth=0):
        while isinstance(v, str) and v.startswith('#') and depth < 10:
            v = tex.get(v[1:], v); depth += 1
        return v
    tex = {k: res(v) for k, v in tex.items()}
    return els or [], tex


def tex_png(ref):
    n = ref.split('/')[-1].replace('minecraft:', '')
    return f'{JRP}/textures/block/{n}.png', n


def has_alpha(path):
    try:
        im = Image.open(path).convert('RGBA')
    except Exception:
        return False
    return im.getextrema()[3][0] < 255


def face_uv_default(name, f, t):
    if name in ('north', 'south'):
        return [f[0], 16 - t[1], t[0], 16 - f[1]]
    if name in ('east', 'west'):
        return [f[2], 16 - t[1], t[2], 16 - f[1]]
    return [f[0], f[2], t[0], t[2]]
