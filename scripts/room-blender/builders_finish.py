"""Turns builders_room.py's PNG maps into the WebPs the site loads, and writes room.json.

  python3 scripts/room-blender/builders_finish.py OUTDIR      (install.sh runs it)
"""
import json
import os
import sys

from PIL import Image, ImageFilter

out = sys.argv[1]
at = lambda name: os.path.join(out, name)
Image.open(at('albedo.png')).save(at('albedo.webp'), quality=76, method=6)
for mode in ('night', 'day'):
    Image.open(at(f'light-{mode}.png')).filter(ImageFilter.GaussianBlur(0.8)).save(at(f'light-{mode}.webp'), quality=82, method=6)
meta = json.load(open(at('meta.json')))
props = meta['props']
room = {'lightMapIntensity': {m: json.load(open(at(f'scale-{m}.json'))) for m in ('night', 'day')}}
room.update(polaroids=props.pop('polaroids'), blocks=props.pop('blocks'), props=props, ball=meta['ball'])
json.dump(room, open(at('room.json'), 'w'), indent=1)
