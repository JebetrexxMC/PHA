"""Orthographic projection of Java block models into flat textures (barrel / ladder)."""
import os, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from v4_common import *

def rot_fwd(p, rx, ry):
    x, y, z = p
    for _ in range((rx // 90) % 4): y, z = z, 16 - y
    for _ in range((ry // 90) % 4): x, z = 16 - z, x
    return [x, y, z]

def rot_inv(p, rx, ry):
    x, y, z = p
    for _ in range((ry // 90) % 4): x, z = z, 16 - x
    for _ in range((rx // 90) % 4): y, z = 16 - z, y
    return [x, y, z]

VIEW = {  # viewer side -> (ray dir world, pixel->world point fn) ; u/v follow Java default face uv
    'north': ((0, 0, 1), lambda u, v: [16 - u, 16 - v, -1]),
    'south': ((0, 0, -1), lambda u, v: [u, 16 - v, 17]),
    'east': ((-1, 0, 0), lambda u, v: [17, 16 - v, 16 - u]),
    'west': ((1, 0, 0), lambda u, v: [-1, 16 - v, u]),
    'up': ((0, -1, 0), lambda u, v: [u, 17, v]),
    'down': ((0, 1, 0), lambda u, v: [u, -1, 16 - v]),
}
FACE_OF_AXIS = {(0, -1): 'west', (0, 1): 'east', (1, -1): 'down', (1, 1): 'up', (2, -1): 'north', (2, 1): 'south'}

def render(model, rx, ry, side, res=32):
    els, tex = jmodel(model)
    imgs = {}
    for k, ref in tex.items():
        if isinstance(ref, str) and not ref.startswith('#'):
            try: imgs[k] = Image.open(tex_png(ref)[0]).convert('RGBA')
            except Exception: pass
    d_w, ptf = VIEW[side]
    out = Image.new('RGBA', (res, res), (0, 0, 0, 0))
    # model-space ray direction
    o0 = rot_inv([8, 8, 8], rx, ry)
    d1 = rot_inv([8 + d_w[0], 8 + d_w[1], 8 + d_w[2]], rx, ry)
    d = [d1[i] - o0[i] for i in range(3)]
    for py in range(res):
        for px in range(res):
            u = (px + 0.5) * 16 / res; v = (py + 0.5) * 16 / res
            o = rot_inv(ptf(u, v), rx, ry)
            best = None
            for e in els:
                f, t = e['from'], e['to']
                tmin, tmax, ent_ax = -1e9, 1e9, None
                ok = True
                for i in range(3):
                    if abs(d[i]) < 1e-9:
                        if o[i] < min(f[i], t[i]) or o[i] > max(f[i], t[i]): ok = False; break
                        continue
                    t1 = (f[i] - o[i]) / d[i]; t2 = (t[i] - o[i]) / d[i]
                    if t1 > t2: t1, t2 = t2, t1
                    if t1 > tmin: tmin, ent_ax = t1, i
                    tmax = min(tmax, t2)
                if not ok or tmin > tmax or ent_ax is None: continue
                if best and tmin >= best[0]: continue
                fname = FACE_OF_AXIS[(ent_ax, -1 if d[ent_ax] > 0 else 1)]
                fc = e.get('faces', {}).get(fname)
                if not fc: continue
                hp = [o[i] + d[i] * tmin for i in range(3)]
                # default uv at hit point
                x, y, z = hp
                du, dv = {'north': (16 - x, 16 - y), 'south': (x, 16 - y), 'east': (16 - z, 16 - y),
                          'west': (z, 16 - y), 'up': (x, z), 'down': (x, 16 - z)}[fname]
                dr = face_uv_default(fname, f, t)
                fu = (du - dr[0]) / ((dr[2] - dr[0]) or 1); fv = (dv - dr[1]) / ((dr[3] - dr[1]) or 1)
                r = fc.get('rotation', 0)
                for _ in range(r // 90): fu, fv = fv, 1 - fu
                uvr = fc.get('uv') or dr
                tu = uvr[0] + fu * (uvr[2] - uvr[0]); tv = uvr[1] + fv * (uvr[3] - uvr[1])
                im = imgs.get(fc.get('texture', '#0').lstrip('#'))
                if im is None: continue
                W, H = im.size
                c = im.getpixel((min(W - 1, max(0, int(tu / 16 * W))), min(H - 1, max(0, int(tv / 16 * H)))))
                if c[3] < 128: continue
                best = (tmin, c)
            if best: out.putpixel((px, py), best[1])
    return out

def build(log=print):
    tb = f'{RP}/textures/blocks'
    front = render('barrel', 90, 0, 'north'); front.save(f'{tb}/barrel_top.png'); front.save(f'{tb}/barrel_top_open.png')
    render('barrel', 90, 0, 'east').save(f'{tb}/barrel_side.png')
    render('barrel', 90, 0, 'south').save(f'{tb}/barrel_bottom.png')
    lad = render('ladder', 0, 0, 'north'); lad.save(f'{tb}/ladder.png')
    for n in ('barrel_top', 'barrel_side', 'barrel_bottom', 'ladder'):
        im = Image.open(f'{tb}/{n}.png'); a = sum(1 for p in im.getdata() if p[3])
        log(f'{n}: {a} opaque px of {im.size[0]*im.size[1]}')
    # opaque fill for barrel (opaque render): fill holes with the dominant colour
    for n in ('barrel_top', 'barrel_top_open', 'barrel_side', 'barrel_bottom'):
        im = Image.open(f'{tb}/{n}.png').convert('RGBA')
        bg = Image.new('RGBA', im.size, (40, 22, 14, 255)); bg.alpha_composite(im); bg.save(f'{tb}/{n}.png')

if __name__ == '__main__':
    build()
