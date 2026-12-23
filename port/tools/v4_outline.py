"""Thin orange look-at outline for item displays (Java glowing-item look-at highlight)."""
import copy, glob, json, os, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from v4_common import *

INFL = 0.28

def build(log=print):
    ce = jl(RP + '/entity/stephen_display.entity.json')
    d = ce['minecraft:client_entity']['description']
    rcj = jl(RP + '/render_controllers/stephen_display.render_controllers.json')
    base = rcj['render_controllers']['controller.render.stephen.display']
    garr = base['arrays']['geometries']['Array.g']
    names = []
    for g in garr:
        key = g.split('.', 1)[1]            # f_xxx
        names.append(key)
        gid = d['geometry'][key]
        fn = RP + '/models/entity/stephen/frame_' + key[2:] + '.geo.json'
        geo = jl(fn)
        g0 = copy.deepcopy(geo['minecraft:geometry'][0])
        g0['description']['identifier'] = gid.replace('geometry.stephen.frame_', 'geometry.stephen.outline_')
        g0['description']['texture_width'] = 16; g0['description']['texture_height'] = 16
        for b in g0['bones']:
            for c in b.get('cubes', []):
                c['inflate'] = c.get('inflate', 0) + INFL
                faces = c['uv'].keys() if isinstance(c.get('uv'), dict) else ['north', 'south', 'east', 'west', 'up', 'down']
                c['uv'] = {f: {'uv': [0, 0], 'uv_size': [1, 1]} for f in faces}
        jd(RP + '/models/entity/stephen/outline_' + key[2:] + '.geo.json',
           {'format_version': geo['format_version'], 'minecraft:geometry': [g0]}, indent=None)
        d['geometry']['o' + key[1:]] = g0['description']['identifier']
    Image.new('RGBA', (16, 16), (255, 160, 20, 255)).save(RP + '/textures/stephen/outline.png')
    d['textures']['outline'] = 'textures/stephen/outline'
    d['materials']['outline'] = 'stephen_outline'
    d['render_controllers'].append({'controller.render.stephen.display_outline':
                                    "q.property('stephen:item') > 0 && q.property('stephen:look')"})
    jd(RP + '/entity/stephen_display.entity.json', ce)
    oarr = ['Geometry.o' + n[1:] for n in names]
    assert oarr == sorted(oarr)
    rc = {'arrays': {'geometries': {'Array.g': oarr}}, 'geometry': base['geometry'],
          'materials': [{'*': 'Material.outline'}], 'textures': ['Texture.outline'], 'ignore_lighting': True}
    rcj['render_controllers']['controller.render.stephen.display_outline'] = rc
    jd(RP + '/render_controllers/stephen_display.render_controllers.json', rcj)
    mp = RP + '/materials/entity.material'
    mat = jl(mp) if os.path.exists(mp) else {'materials': {'version': '1.0.0'}}
    mat['materials']['stephen_outline:entity_alphatest'] = {
        '+states': ['InvertCulling'], '-states': ['DisableCulling'], '-defines': ['FANCY']}
    jd(mp, mat)
    log(f'outline geos: {len(names)}; rc geometry expr {base["geometry"]}')

if __name__ == '__main__':
    build()
