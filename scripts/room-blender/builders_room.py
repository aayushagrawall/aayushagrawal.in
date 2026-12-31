"""The room on the site (docs/specs/2026-12-30-builders-room-design.md): the first bedroom from
build_room.py with its fabric, surfaces, light and right wall rebuilt, and signs of work added.

  python3 scripts/room-blender/builders_room.py preview OUT.png [night|day] [samples] [idle|right|desk|wall|bed]
  python3 scripts/room-blender/builders_room.py bake OUTDIR 4096 2048 128     everything, or in steps:
  python3 scripts/room-blender/builders_room.py build OUTDIR                  the models and scene.blend
  python3 scripts/room-blender/builders_room.py map OUTDIR albedo|night|day SIZE [samples]

Same coordinates, files and rules as build_room.py. On top of those:
  - things hung on the right wall are named 'rw_...': they become their own mesh, 'right_wall',
    which the site hides when the camera looks in through that wall
  - glow parts are named by colour: cool_* (the PC), eyes (the robot), warm_* (the solder station),
    and led_* / neon_* are red as before
  - room.json also has the polaroids (to click) and blocks (for the football to bounce off)
"""

import json
import math
import os
import random
import sys
import time

import bpy  # before bmesh, which it provides
import bmesh
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_room as br  # noqa: E402
from build_room import BACK, DESK_Y, FLOOR, FRONT, WALL_TOP, X0, X1, V, box, cyl, mat, mesh_obj, plane, smooth, sphere, srgb  # noqa: E402

SITE = os.path.join(br.REPO, 'static', 'textures', 'personal') + '/'
pi = math.pi
# emission strength of each glowing material, night and day
GLOW = {
    'neon': (6.5, 2.0),
    'led': (3.2, 1.2),
    'fridge_light': (3, 3),
    'fan': (2.4, 1.4),
    'eye': (5, 2),
    'ant': (4, 4),
    'dig': (2, 2),
    'scr': (0.5, 0.9),
    'bulb': (8, 0.5),
    'signm': (1.1, 0.5),
}


def nn(x, y, z):
    return noise.noise(Vector((x, y, z)))


def emit(name, color='#ffffff', strength=1.0):
    m = mat(name, color)
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    b.inputs['Emission Color'].default_value = srgb(color)
    b.inputs['Emission Strength'].default_value = strength
    return m


def grainy(m, c1, c2, scale, detail=4, bump=0.0, mult=False, lo=0.35, hi=0.65):
    """colour noise in world space (stretch with `scale`), plus bump"""
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    g = nt.nodes.new('ShaderNodeNewGeometry')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = scale
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 1
    n.inputs['Detail'].default_value = detail
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].position = lo
    r.color_ramp.elements[1].position = hi
    r.color_ramp.elements[0].color = srgb(c1)
    r.color_ramp.elements[1].color = srgb(c2)
    nt.links.new(g.outputs['Position'], mp.inputs[0])
    nt.links.new(mp.outputs[0], n.inputs['Vector'])
    nt.links.new(n.outputs[0], r.inputs[0])
    if mult and b.inputs['Base Color'].links:
        src = b.inputs['Base Color'].links[0].from_socket
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = 'MULTIPLY'
        mx.inputs[0].default_value = 1
        nt.links.new(src, mx.inputs[6])
        nt.links.new(r.outputs[0], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    else:
        nt.links.new(r.outputs[0], b.inputs['Base Color'])
    if bump:
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.03
        nt.links.new(n.outputs[0], bp.inputs['Height'])
        nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m


# ---- geometry
def uvquad(name, c, m, coll):
    ob = plane(name, c, m, coll)
    uv = ob.data.uv_layers.get('src') or ob.data.uv_layers.new(name='src')
    for p in ob.data.polygons:
        for li, q in zip(p.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[li].uv = q
    return ob


def tube(name, pts, r, m, coll, cyclic=False, res=6, smoothc=False):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r / 1000
    cu.bevel_resolution = res // 2
    cu.use_fill_caps = True
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    sp.use_cyclic_u = cyclic
    for p, q in zip(sp.points, pts):
        p.co = (*V(*q), 1)
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(m)
    coll.objects.link(ob)
    return ob


def rings(name, R, m, coll, cap=True, sub=0, sm=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(V(*p)) for p in r] for r in R]
    n = len(R[0])
    for a, b in zip(vs, vs[1:]):
        for k in range(n):
            bm.faces.new([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]])
    if cap:
        bm.faces.new(vs[0][::-1])
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj(name, bm, m, coll)
    if sm:
        smooth(ob)
    if sub:
        q = ob.modifiers.new('s', 'SUBSURF')
        q.levels = q.render_levels = sub
    return ob


def cushion(name, cx, y, cz, w, d, h, m, coll, p=4, amp=20, fs=2.2, rot=0, droop=0, n=48, seed=0, dent=0):
    """a stuffed or folded cloth shape: thick in the middle, thin at the edge, creased"""
    bm = bmesh.new()
    g = []
    for s in (1, -1):
        lay = []
        for i in range(n + 1):
            row = []
            for j in range(n + 1):
                u, v = 2 * i / n - 1, 2 * j / n - 1
                e = max(0, (1 - abs(u) ** p) * (1 - abs(v) ** p)) ** 0.5
                x, z = u * w / 2, v * d / 2
                c = nn(x / 1000 * fs + seed, z / 1000 * fs, seed) + 0.5 * nn(x / 1000 * fs * 2.3, z / 1000 * fs * 2.1 + seed, 3.1)
                c = 1 - abs(c) * 2.2
                yy = (
                    s * h / 2 * e
                    + (amp * c * e if s > 0 else 0)
                    - droop * max(abs(u), abs(v) * 0.0) ** 14
                    - dent * math.exp(-(u * u + v * v) * 5) * (s > 0)
                )
                X = x * math.cos(rot) - z * math.sin(rot)
                Z = x * math.sin(rot) + z * math.cos(rot)
                row.append(bm.verts.new(V(cx + X, y + yy, cz + Z)))
            lay.append(row)
        for i in range(n):
            for j in range(n):
                f = [lay[i][j], lay[i + 1][j], lay[i + 1][j + 1], lay[i][j + 1]]
                bm.faces.new(f)
        g.append(lay)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return smooth(mesh_obj(name, bm, m, coll))


def sneaker(name, X, Y, Z, upper_c, sole_c, accent_c, coll, flip=False):
    s = -1 if flip else 1
    L = 640
    um, sm = mat('upper' + upper_c, upper_c, 0.8), mat('sole' + sole_c, sole_c, 0.7)
    am, dk = mat('acc' + accent_c, accent_c, 0.7), mat('collar', '#1a1a1a', 0.9)
    prof = [
        (0, 62, 150),
        (0.05, 88, 205),
        (0.16, 100, 232),
        (0.3, 103, 205),
        (0.44, 106, 172),
        (0.58, 113, 138),
        (0.72, 118, 112),
        (0.85, 110, 92),
        (0.94, 84, 74),
        (1, 46, 50),
    ]

    def ring(t, hw, y0, y1, q=2.6, k=16):
        out = []
        for i in range(k):
            a = 2 * pi * i / k
            c, sn = math.cos(a), math.sin(a)
            yy = y0 + (y1 - y0) * (0.5 + 0.5 * abs(sn) ** (2 / q) * (1 if sn > 0 else -1))
            out.append((X + s * (t - 0.5) * L, Y + yy, Z + hw * abs(c) ** (2 / q) * (1 if c > 0 else -1)))
        return out

    rings(
        name + '_sole',
        [ring(t, hw + 13, 18 * max(0, (t - 0.8) / 0.2) ** 2, 66 + 10 * max(0, (t - 0.8) / 0.2), 6) for t, hw, h in prof],
        sm,
        coll,
        sub=1,
    )
    rings(name + '_upper', [ring(t, hw, 55, 66 + h) for t, hw, h in prof], um, coll, sub=1)
    rings(
        name + '_open',
        [
            [
                (X + s * (0.19 - 0.5) * L + q * 105 * math.cos(a), Y + 288 - 22 * math.cos(a) * 1 - (1 - q) * 10, Z + q * 66 * math.sin(a))
                for a in [2 * pi * i / 16 for i in range(16)]
            ]
            for q in (1, 0.5)
        ],
        dk,
        coll,
        sub=0,
    )
    for i in range(4):
        t = 0.36 + i * 0.07
        h = [p for p in prof if p[0] >= t][0][2]
        box(name + f'_lace{i}', X + s * (t - 0.5) * L, Y + 66 + h + 16 - i * 2, Z, 16, 12, 105, sm if upper_c != sole_c else dk, coll)
    for sd in (-1, 1):
        rings(
            name + f'_stripe{sd}',
            [
                [(X + s * (t - 0.5) * L, Y + 66 + yy + o, Z + sd * (b)) for o, b in ((-17, 107), (17, 107), (17, 112), (-17, 112))]
                for t, yy in ((0.2, 40), (0.36, 72), (0.55, 48))
            ],
            am,
            coll,
            sm=False,
        )


def neon_text(text, X, Y, Z, coll):
    A = lambda cx, cy, rx, ry, a0, a1, n=14: [
        (cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)
    ]
    G = {
        'S': (0.62, [A(0.31, 0.74, 0.29, 0.25, 20, 265) + A(0.31, 0.25, 0.3, 0.25, 95, -160)]),
        'T': (0.66, [[(0, 0.99), (0.64, 0.99)], [(0.32, 0.93), (0.32, 0)]]),
        'A': (0.7, [[(0, 0), (0.33, 0.99), (0.66, 0)], [(0.13, 0.34), (0.53, 0.34)]]),
        'Y': (0.66, [[(0, 0.99), (0.32, 0.48), (0.64, 0.99)], [(0.32, 0.42), (0.32, 0)]]),
        'U': (0.62, [[(0, 0.99), (0, 0.3)] + A(0.3, 0.3, 0.3, 0.3, 180, 360) + [(0.6, 0.99)]]),
        'P': (0.58, [[(0, 0), (0, 0.99), (0.28, 0.99)] + A(0.28, 0.735, 0.28, 0.255, 90, -90) + [(0.04, 0.48)]]),
        ' ': (0.32, []),
    }
    HGT = 640
    tot = sum(G[c][0] + 0.17 for c in text) * HGT
    x = X - tot / 2
    m = emit('neon', '#ff2430')
    d = mat('neon_clip', '#1a1a1c')
    ob = None
    for c in text:
        w, st = G[c]
        for q in st:
            ob = tube('neon_sign', [(x + a * HGT, Y - HGT / 2 + b * HGT, Z + 25) for a, b in q], 25, m, coll)
            for a, b in (q[0], q[-1]):
                cyl('neon_clip', x + a * HGT, Y - HGT / 2 + b * HGT, Z - 10, 16, 70, d, bpy.data.collections['bake'], seg=8, axis='Z')
        x += (w + 0.17) * HGT
    return ob


def blanket(bx, bz0b, bz1b, bl, bw, pw, BL, bake):
    sc = bpy.context.scene
    co = box('col', bx, FLOOR + 470, (bz0b + bz1b) / 2, bw + 70, 1000, bl, pw, bake)
    br.select_only([co])
    bpy.ops.object.modifier_add(type='COLLISION')
    co.collision.thickness_outer = 0.03
    co.collision.cloth_friction = 40
    fl = box('col2', -2500, FLOOR - 60, 5500, 8000, 120, 9000, pw, bake)
    br.select_only([fl])
    bpy.ops.object.modifier_add(type='COLLISION')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=74, y_segments=56, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * 1.12, v.co.y * 1.12, 0.02 * math.sin(v.co.x * 9 + v.co.y * 4)))
    ob = mesh_obj('blanket', bm, BL, bake)
    ob.matrix_world = Matrix.Translation(V(-4150, FLOOR + 1160, 6960)) @ Matrix.Rotation(0.16, 4, 'Z')
    m = ob.modifiers.new('c', 'CLOTH')
    st = m.settings
    st.quality = 6
    st.mass = 0.35
    st.tension_stiffness = 12
    st.compression_stiffness = 12
    st.bending_stiffness = 0.25
    m.collision_settings.distance_min = 0.02
    m.collision_settings.use_self_collision = True
    m.collision_settings.self_distance_min = 0.012
    for f in range(1, 56):
        sc.frame_set(f)
    br.select_only([ob])
    bpy.ops.object.modifier_apply(modifier='c')
    smooth(ob)
    q = ob.modifiers.new('t', 'SOLIDIFY')
    q.thickness = 0.03
    q = ob.modifiers.new('s', 'SUBSURF')
    q.levels = q.render_levels = 1
    for o in (co, fl):
        bpy.data.objects.remove(o, do_unlink=True)


def beanbag(bake):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=56, radius=1)
    bbx, bbz = 2700, 5600
    for v in bm.verts:
        n = v.co.normalized()
        x, y, z_ = n.x, n.z, -n.y
        a = math.atan2(z_, x)
        # slumped teardrop: wide and round at the floor, a soft neck leaning back, a seat pressed in the front
        t = (y + 1) / 2
        rad = 1080 * (math.sin(pi * min(1, t * 1.02)) ** 0.62) * (1 - 0.30 * t)
        yy = 1250 * t**1.15
        fold = 0.5 + 0.5 * math.cos(a * 6 + 3 * nn(math.cos(a), t * 2, math.sin(a)))
        f = 1 - 0.035 * (fold**6) * math.sin(pi * t)
        px_, pz_ = rad * f * math.cos(a) * 1.02, rad * f * math.sin(a) * 0.96
        lean = t**2 * 230
        px_ += lean * 0.75
        pz_ -= lean * 0.65
        d = ((px_ + 330) / 620) ** 2 + ((pz_ - 260) / 560) ** 2
        yy -= 210 * math.exp(-d * 0.7) * t**0.8
        yy += 16 * nn(px_ / 330, yy / 330, pz_ / 330)
        v.co = V(bbx + px_, FLOOR + 4 + max(0, yy), bbz + pz_)
    smooth(mesh_obj('beanbag_n', bm, grainy(mat('bag', '#444a36', 1), '#444a37', '#4b523d', (7, 7, 7), 3, 0.10), bake))


def hoodie(i, z, col, bake):
    m = grainy(mat(f'hd{i}', col, 1), col, col, (8, 8, 8), 3, 0.4)
    dk = mat('hd_in', '#0e0e10', 1)
    rx, ry = X1 - 520, FLOOR + 2560
    t = 0.72 + 0.10 * math.sin(i * 2.1)
    c, s = math.cos(t), math.sin(t)
    P = lambda u, y, w: (rx + u * c - w * s, ry + y, z + u * s + w * c)
    sd = i * 3.7

    def sect(y, hw, ht, cx=0, k=28, q=3.0, wr=1):
        o = []
        for j in range(k):
            a = 2 * pi * j / k
            ca, sa = math.cos(a), math.sin(a)
            f = 1 + wr * 0.13 * nn(ca * 1.8 + sd, y / 260, sa * 1.8)
            o.append(P(cx + hw * abs(ca) ** (2 / q) * (1 if ca > 0 else -1), y, ht * f * abs(sa) ** (2 / q) * (1 if sa > 0 else -1)))
        return o

    rings(
        f'hood_body{i}',
        [
            sect(y, a, b)
            for y, a, b in (
                (-95, 95, 55),
                (-125, 190, 68),
                (-170, 290, 82),
                (-240, 322, 96),
                (-420, 318, 108),
                (-640, 322, 116),
                (-860, 326, 118),
                (-1060, 330, 116),
                (-1190, 328, 108),
                (-1215, 300, 86),
                (-1310, 298, 84),
            )
        ],
        m,
        bake,
        sub=1,
    )
    for sg in (-1, 1):
        rings(
            f'hood_sl{i}',
            [
                [
                    P(
                        sg * (x + rr * math.cos(a) * 1.0),
                        y + rr * 0.35 * math.cos(a) * sg * 0,
                        rr * 0.92 * math.sin(a) * (1 + 0.14 * nn(a + sd, y / 120, sg)) + 20,
                    )
                    for a in [2 * pi * j / 14 for j in range(14)]
                ]
                for x, y, rr in (
                    (250, -200, 95),
                    (335, -290, 104),
                    (382, -480, 96),
                    (402, -700, 90),
                    (410, -900, 84),
                    (412, -1070, 84),
                    (410, -1100, 62),
                    (410, -1180, 60),
                )
            ],
            m,
            bake,
            sub=1,
        )
    rings(
        f'hood_h{i}',
        [
            [
                P(q * 195 * math.cos(a), -45 + q * 0 + 165 * math.sin(a) * q - (1 - q) * 10, -70 + 150 * w)
                for a in [2 * pi * j / 18 for j in range(18)]
            ]
            for q, w in ((0.35, -0.35), (0.85, -0.1), (1, 0.35), (0.93, 0.8), (0.72, 0.98))
        ],
        m,
        bake,
        cap=True,
        sub=1,
    )
    rings(
        f'hood_in{i}',
        [[P(q * 135 * math.cos(a), -45 + 115 * math.sin(a) * q, 82) for a in [2 * pi * j / 16 for j in range(16)]] for q in (1, 0.4)],
        dk,
        bake,
    )
    rings(
        f'hood_pk{i}',
        [[P(u, y, w) for u, y in ((-190, -1130), (190, -1130), (190, -960), (120, -800), (-120, -800), (-190, -960))] for w in (108, 132)],
        m,
        bake,
        sm=False,
    )
    for u in (-45, 45):
        tube('cord', [P(u, -150, 100), P(u * 1.2, -300, 122), P(u * 1.1, -420, 126)], 7, mat('cord', '#d8d2c4', 1), bake)
    tube('hook', [P(0, -60, 0), P(0, 20, 0), P(22, 42, 0), P(6, 58, 0), P(-20, 40, 0)], 6, mat('steel'), bake)


def robot(x, z, yaw, bake, glow):
    y = DESK_Y
    w_, dk, rd = mat('rb', '#e4dfd3', 0.45), mat('rbd', '#24262b', 0.5), mat('tool_red')
    before = set(bpy.data.objects)
    for sg in (-1, 1):
        box('rb_tr', x + sg * 165, y + 75, z, 95, 150, 330, dk, bake, bevel=45)
        [cyl('rb_w', x + sg * 216, y + 75, z + q, 48, 10, mat('steel'), bake, seg=16, axis='X') for q in (-85, 85)]
    box('rb_b', x, y + 265, z, 330, 270, 250, w_, bake, bevel=60)
    box('rb_p', x, y + 275, z + 124, 170, 110, 12, rd, bake, bevel=16)
    cyl('rb_n', x, y + 425, z, 45, 70, dk, bake, seg=16)
    box('rb_h', x, y + 590, z, 470, 310, 300, w_, bake, bevel=80)
    box('rb_f', x, y + 590, z + 142, 380, 215, 22, dk, bake, bevel=34)
    for sg in (-1, 1):
        sphere('eyes', x + sg * 88, y + 600, z + 155, 1, emit('eye', '#6fe6ff'), glow, scale=(34, 44, 8))
        cyl('rb_ear', x + sg * 250, y + 590, z, 58, 50, rd, bake, seg=20, axis='X')
        br.rod('rb_arm', (x + sg * 180, y + 320, z), (x + sg * 265, y + 180, z + 110), 30, dk, bake, taper=0.9)
        sphere('rb_hand', x + sg * 268, y + 172, z + 116, 44, w_, bake, seg=14)
    br.rod('rb_an', (x, y + 740, z), (x + 18, y + 900, z), 9, mat('steel'), bake, taper=1)
    sphere('led_antenna', x + 18, y + 915, z, 34, emit('ant', '#ff3020'), glow, seg=14)
    p = V(x, y, z)
    M = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Translation(-p)
    bpy.context.view_layer.update()
    for o in set(bpy.data.objects) - before:
        o.matrix_world = M @ o.matrix_world


def build():
    """build_room.build(), then swap parts."""
    br.sneaker = sneaker
    br.neon_text = lambda text, X, Y, Z, coll: neon_text(text, 430, Y, Z, coll)  # right of the curtain
    br.build()
    C = bpy.data.collections
    bake, glow, occl, LN, LD = C['bake'], C['glow'], C['occluders'], C['lights_night'], C['lights_day']
    gone = ('throw', 'hoodie', 'hanger', 'beanbag', 'paper', 'poster_static', 'duvet', 'pillow', 'px_', 'rug')
    for o in list(bpy.data.objects):
        if o.name.startswith(gone):
            bpy.data.objects.remove(o, do_unlink=True)

    def obj(n):
        return [o for o in bpy.data.objects if o.name.split('.')[0] == n]

    obj('window_glass')[0].visible_shadow = False  # the sun comes in
    # ---- surfaces
    for n, a, b in (('wall', '#42444b', '#4a4c54'), ('wall_dark', '#3e4047', '#464850')):
        grainy(bpy.data.materials[n], a, b, (2.2, 2.2, 2.2), 8, 0.15)
    grainy(bpy.data.materials['floor'], '#8d8680', '#ffffff', (9, 0.7, 1), 5, 0, mult=True, lo=0.3, hi=0.7)
    grainy(bpy.data.materials['desk_top'], '#3f2615', '#7a5233', (1.0, 16, 16), 6, 0.15)
    oak = bpy.data.materials['desk_top']
    metal = bpy.data.materials['black_metal']
    wear = mat('wear', '#a57c55', 0.6)  # rubbed front edge of the desk
    for k, (a, b) in enumerate(((-3300, -2500), (-900, 150), (700, 1250), (1900, 2500))):
        box(f'wear{k}', (a + b) / 2, DESK_Y - 3, 1776, b - a, 10, 10, wear, bake, bevel=4)
    uvquad(
        'rug',
        [(-1500, FLOOR + 10, 4300), (3300, FLOOR + 10, 4300), (3300, FLOOR + 10, 1000), (-1500, FLOOR + 10, 1000)],
        mat('rug2', image='rug-woven.webp', rough=1),
        bake,
    )
    fr = mat('fringe', '#cfc4ae', 1)
    for sx in (-1500, 3300):
        for i in range(66):
            box('fringe', sx + (-45 if sx < 0 else 45), FLOOR + 8, 1025 + i * 50, 90, 8, 20, fr, bake, rot_y=random.Random(i).uniform(-0.25, 0.25))
    # ---- right wall: slats, pegboard, decks, whiteboard ('rw_' = hidden when you look in through that wall)
    felt = mat('felt', '#141210', 1)
    slat = [
        grainy(mat(f'slat{i}', c, 0.6), c, d, (14, 14, 0.9), 5, 0.1)
        for i, (c, d) in enumerate((('#5d3b22', '#8a5f3b'), ('#523219', '#7c5231'), ('#684328', '#946843')))
    ]
    z = -2560
    i = 0
    br.side_rect('rw_felt', X1 - 8, BACK, 3040, FLOOR + 180, WALL_TOP, felt, bake, -1)
    while z < 3000:
        box(f'rw_slat{i}', X1 - 38, (FLOOR + 180 + WALL_TOP) / 2, z + 45, 60, WALL_TOP - FLOOR - 180, 90, slat[(i * 7) % 3], bake, bevel=5)
        z += 130
        i += 1

    def wallpic(name, z0, z1, y0, y1, x, m):
        return uvquad(name, [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)], m, bake)

    pz0, pz1, py0, py1 = -1250, 1250, 250, 1950
    px = X1 - 130
    box('rw_pegback', X1 - 100, (py0 + py1) / 2, 0, 26, py1 - py0 + 40, pz1 - pz0 + 40, oak, bake, bevel=4)
    wallpic('rw_peg', pz0, pz1, py0, py1, px, mat('peg', image='pegboard.webp', rough=0.8))
    red, blk, steel, yel, wood = (
        mat('tool_red', '#b3222a', 0.5),
        mat('tool_blk', '#1b1b1e', 0.5),
        mat('steel', '#9ea3a8', 0.35),
        mat('tool_yel', '#d49a28', 0.55),
        mat('tool_wood', '#a87846', 0.7),
    )
    tx = px - 45
    for k, (zz, m) in enumerate(((-1080, red), (-950, yel), (-820, blk))):
        cyl(f'rw_sd{k}', tx, 1640, zz, 34, 230, m, bake, seg=12)
        cyl(f'rw_sds{k}', tx, 1390 - k * 20, zz, 11, 300, steel, bake, seg=8)
    for s in (-1, 1):
        br.rod('rw_plier', (tx, 1500, -560 + s * 8), (tx, 1150, -560 + s * 95), 24, red, bake, taper=0.9)
        br.rod('rw_plierj', (tx, 1490, -560 + s * 14), (tx, 1690, -560 - s * 4), 26, steel, bake, taper=0.5)
    cyl('rw_ham', tx, 1350, -220, 24, 620, wood, bake, seg=10)
    box('rw_hamh', tx, 1680, -220, 80, 95, 300, steel, bake, bevel=14)

    def loop(name, zz, yy, r, m, k=4, w=15):
        for j in range(k):
            tube(
                name,
                [
                    (tx - 12 + j * 13, yy + (r + j * 5) * math.sin(a) * 1.12, zz + (r - j * 4) * math.cos(a))
                    for a in [2 * pi * q / 40 for q in range(40)]
                ],
                w,
                m,
                bake,
                cyclic=True,
            )

    loop('rw_cableA', 240, 1490, 200, mat('cab1', '#2f8fb8', 0.6))
    loop('rw_cableB', 760, 1540, 165, blk)
    loop('rw_cableC', 1080, 1600, 110, mat('cab3', '#d2611f', 0.6), 3)
    for zz, m in ((-1030, yel), (-800, blk)):
        cyl('rw_tape', tx, 820, zz, 105, 90, m, bake, seg=28, axis='X')
        cyl('rw_tapeh', tx - 3, 820, zz, 58, 92, felt, bake, seg=24, axis='X')
    box('rw_ruler', tx + 15, 560, -250, 10, 70, 1300, steel, bake)
    for k, (zz, c) in enumerate(((380, '#b3222a'), (680, '#e0dbd0'), (980, '#3a5f7a'))):
        box(f'rw_bin{k}', px - 110, 760, zz, 210, 200, 270, mat(f'bin{k}', c, 0.6), bake, bevel=12)
        box(f'rw_binin{k}', px - 110, 862, zz, 170, 6, 230, felt, bake)
    for o in obj('deck0') + obj('deck1'):
        o.name = 'rw_' + o.name
        o.location.x -= 0.07
        o.location.y -= (1120 if '0' in o.name else 1130) / 1000
    wz0, wz1, wy0, wy1 = 3300, 5860, 560, 2390
    al = mat('alu', '#a9adb0', 0.35)
    wallpic('rw_board', wz0, wz1, wy0, wy1, X1 - 34, mat('board', image='whiteboard.webp', repeat=None, rough=0.4))
    for a, b, c, d in (((wz0 + wz1) / 2, wy0, wz1 - wz0 + 60, 40), ((wz0 + wz1) / 2, wy1, wz1 - wz0 + 60, 40)):
        box('rw_bf', X1 - 30, b, a, 50, d, c, al, bake, bevel=6)
    for a in (wz0, wz1):
        box('rw_bf', X1 - 30, (wy0 + wy1) / 2, a, 50, wy1 - wy0, 40, al, bake, bevel=6)
    box('rw_tray', X1 - 85, wy0 - 25, 4580, 150, 18, 1000, al, bake)
    for k, m in enumerate((blk, red, mat('mk', '#2457b0', 0.5))):
        cyl('rw_mk', X1 - 90, wy0 + 8, 4250 + k * 210, 20, 170, m, bake, seg=10, axis='Z')
    # ---- slim workbench under the pegboard
    by = -640
    bx0, bx1, bz0, bz1 = 5400, 6130, -1150, 1450
    box('bench', (bx0 + bx1) / 2, by - 50, (bz0 + bz1) / 2, bx1 - bx0, 100, bz1 - bz0, oak, bake, bevel=10)
    box('bench_shelf', (bx0 + bx1) / 2, FLOOR + 520, (bz0 + bz1) / 2, bx1 - bx0 - 80, 50, bz1 - bz0 - 120, oak, bake, bevel=8)
    for a in (bx0 + 60, bx1 - 60):
        for b in (bz0 + 60, bz1 - 60):
            box('bench_leg', a, (FLOOR + by - 100) / 2, b, 70, by - 100 - FLOOR, 70, metal, bake)
    cab = mat('cab', '#2a2d33', 0.6)
    dr = mat('drawer', '#c9d3d8', 0.35)
    box('drawers', 5960, by + 260, -760, 300, 520, 620, cab, bake, bevel=8)
    for r in range(4):
        for c in range(4):
            box('drawer', 5806, by + 75 + r * 122, -990 + c * 153, 16, 104, 136, [dr, dr, red, dr, yel][(r * 3 + c * 2) % 5], bake, bevel=6)
            box('drawerk', 5794, by + 55 + r * 122, -990 + c * 153, 14, 14, 50, blk, bake)
    box('solder', 5850, by + 120, 60, 330, 240, 300, mat('st', '#33363d', 0.5), bake, bevel=20)
    box('warm_solder', 5682, by + 150, 60, 8, 80, 170, emit('dig', '#ff5a2a'), glow)
    for j in range(9):
        tube(
            'coil',
            [(5600 + j * 22, by + 90 + j * 14 + 62 * math.sin(a), 360 + 62 * math.cos(a)) for a in [2 * pi * q / 20 for q in range(20)]],
            7,
            steel,
            bake,
            cyclic=True,
        )
    br.rod('iron', (5560, by + 70, 360), (5870, by + 265, 360), 20, yel, bake, taper=1.2)
    box('mat', 5700, by + 4, 930, 520, 8, 760, mat('cutmat', '#2c5a4c', 0.9), bake)
    pcb = mat('pcb', '#1f7a4d', 0.5)
    box('pcb', 5690, by + 18, 860, 240, 16, 330, pcb, bake)
    for k, (a, b, w) in enumerate(((5650, 800, 70), (5730, 920, 50), (5690, 980, 36))):
        box('chip', a, by + 34, b, w, 18, w, blk, bake)
    for k, (a, c) in enumerate(((-780, '#d2611f'), (-250, '#e0dbd0'), (700, '#2a2d33'))):
        box('crate', 5770, FLOOR + 545 + 170, a, 480, 330, 440 if k < 2 else 760, mat(f'crate{k}', c, 0.8), bake, bevel=14)
    # ---- polaroids on a string over the monitor
    sx0, sx1, sy = -1480, 1330, 2440
    sag = lambda x: sy - 150 * (1 - ((x - (sx0 + sx1) / 2) / ((sx1 - sx0) / 2)) ** 2)
    tube(
        'string', [(sx0 + (sx1 - sx0) * i / 30, sag(sx0 + (sx1 - sx0) * i / 30), BACK + 30) for i in range(31)], 6, mat('string', '#d9cfb8', 1), bake
    )
    for k, (x, t) in enumerate(((-1050, 0.05), (-370, -0.04), (330, 0.03), (1000, -0.06))):
        w, h = 500, 600
        top = sag(x) - 10
        c, s = math.cos(t), math.sin(t)
        P = [(x + a * c - b * s, top + a * s + b * c, BACK + 38) for a, b in ((-w / 2, -h), (w / 2, -h), (w / 2, 0), (-w / 2, 0))]
        br.META.setdefault('polaroids', []).append(
            dict(center=[round(x + (h / 2) * s, 1), round(top - (h / 2) * c, 1), BACK + 38], size=[w, h], tilt=t)
        )
        uvquad(f'polaroid{k}', P, mat(f'pol{k}', image=f'polaroid-{k+1}.webp', rough=0.6), bake)
        box('peg', x, top + 5, BACK + 55, 34, 110, 30, wood, bake, rot_z=0)
    br.poster('poster_static', 'poster-static.webp', X0 + 4, 1350, 4700, 1000, 1500, bake, wall='left')
    # ---- bed: creased duvet, stuffed pillows, a draped blanket (cloth simulation)
    bx, bw, bz1b, bl = (X0 + 40 - 3250) / 2, 2710, FRONT - 100, 5200
    bz0b = 2300
    dv = grainy(mat('duvet2', '#2c3440', 0.95), '#2a313d', '#323a48', (5, 5, 5), 4, 0.12)
    pw = mat('pillow', '#dedbd3', 0.95)
    cushion('duvet_n', bx, FLOOR + 895, bz1b - bl * 0.36 - 40, bw + 60, bl * 0.74, 150, dv, bake, p=14, amp=34, fs=1.5, droop=230, n=90, seed=2.3)
    cushion(
        'duvet_fold_n',
        bx,
        FLOOR + 1005,
        bz1b - bl * 0.72 - 130,
        bw + 50,
        470,
        170,
        mat('duvet_in', '#8d929b', 0.95),
        bake,
        p=8,
        amp=24,
        fs=2.4,
        droop=200,
        n=70,
        seed=5,
    )
    for dx, r, sd in ((-0.24, 0.06, 1), (0.24, -0.1, 7)):
        cushion('pillow_n', bx + dx * bw, FLOOR + 985, bz0b + 430, bw * 0.44, 690, 330, pw, bake, p=3, amp=26, fs=3, rot=r, n=44, seed=sd, dent=45)
    blanket(bx, bz0b, bz1b, bl, bw, pw, grainy(mat('blanket', '#8a3a26', 1), '#84351f', '#963f28', (9, 2.2, 9), 4, 0.9), bake)
    beanbag(bake)
    for i, col in enumerate(('#202124', '#74777c', '#46543c', '#d2ccbf', '#8a1f27')):
        hoodie(i, 3200 + 330 + i * 510, col, bake)
    # ---- desk: notebook, robot, headphones, PC
    nbm = mat('nb', image='notebook.webp', rough=0.95)
    c, s = math.cos(-0.12), math.sin(-0.12)
    nx, nz = -2120, 1010
    box('nb_cov', nx, DESK_Y + 12, nz, 1040, 24, 740, mat('nbc', '#7a1c22', 0.8), bake, bevel=8, rot_y=0.12)
    uvquad(
        'nb_page', [(nx + a * c - b * s, DESK_Y + 27, nz + a * s + b * c) for a, b in ((-500, 350), (500, 350), (500, -350), (-500, -350))], nbm, bake
    )
    br.rod('pen', (-1830, DESK_Y + 44, 1180), (-1500, DESK_Y + 44, 1290), 14, blk, bake, taper=0.8)
    robot(-2900, -560, 0.12, bake, glow)
    hx, hz = 2280, -250
    cyl('hp_base', hx, DESK_Y + 15, hz, 170, 30, blk, bake, seg=32)
    cyl('hp_post', hx, DESK_Y + 370, hz, 20, 720, steel, bake, seg=12)
    box('hp_top', hx, DESK_Y + 735, hz, 170, 40, 90, blk, bake, bevel=18)
    tube('hp_band', [(hx + 225 * math.cos(a), DESK_Y + 560 + 235 * math.sin(a), hz) for a in [pi * i / 24 for i in range(25)]], 27, blk, bake)
    for sg in (-1, 1):
        cyl('hp_cup', hx + sg * 222, DESK_Y + 470, hz, 130, 80, blk, bake, seg=28, axis='X')
        cyl('hp_pad', hx + sg * 170, DESK_Y + 470, hz, 118, 50, mat('pad', '#8a1f27', 0.9), bake, seg=28, axis='X')
        cyl('hp_ring', hx + sg * 264, DESK_Y + 470, hz, 78, 8, steel, bake, seg=24, axis='X')
    tx0, tz = 1960, -150
    box('pc', tx0, FLOOR + 700, tz, 520, 1300, 1250, mat('pcb_', '#17181b', 0.4), bake, bevel=14)
    cool = '#43c8ff'
    box('pc_glass', tx0 - 262, FLOOR + 720, tz, 6, 1120, 1090, mat('pc_glass', '#123a50', 0.3), bake)

    def ring(c, r, ax, w=13):
        tube(
            'cool_pc',
            [
                (c[0] + (r * math.cos(a) if ax == 'Z' else 0), c[1] + r * math.sin(a), c[2] + (r * math.cos(a) if ax == 'X' else 0))
                for a in [2 * pi * q / 32 for q in range(32)]
            ],
            w,
            emit('fan', cool),
            glow,
            cyclic=True,
        )

    for k in range(3):
        ring((tx0, FLOOR + 330 + k * 370, tz + 632), 150, 'Z')
    ring((tx0 - 272, FLOOR + 980, tz - 60), 150, 'X', 10)
    box('gpu', tx0 - 272, FLOOR + 560, tz, 12, 130, 820, mat('gpu', '#2b2d33', 0.4), bake)
    box('cool_pc', tx0 - 280, FLOOR + 610, tz, 6, 14, 700, emit('fan', cool), glow)
    # ---- stand-ins for what the site draws itself (CRT texture, screen, lamp, can, frame, sign), so the picture is complete
    crt = mat('crt', '#888888', 0.7)
    nt = crt.node_tree
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(br.REPO + '/static/models/Computer/baked_computer.webp')
    nt.links.new(t.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
    for o in occl.objects:
        if o.type == 'MESH':
            o.data.materials.clear()
            o.data.materials.append(crt)
    c, s = math.cos(math.radians(3)), math.sin(math.radians(3))
    uvquad('screen', [(a, 950 + b * c, 285 - b * s) for a, b in ((-598, -478), (598, -478), (598, 478), (-598, 478))], emit('scr', '#c9d2ea'), occl)

    def can():
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new('src')
        n = 48
        yaw = -1.15
        P = lambda i, y, r: V(1740 + r * math.cos(2 * pi * i / n + yaw), DESK_Y + y, 880 - r * math.sin(2 * pi * i / n + yaw))
        R = [[bm.verts.new(P(i, y, q)) for i in range(n + 1)] for y, q in ((8, 175), (45, 215), (790, 215), (845, 185))]
        vv = (0, 0.05, 0.95, 1)
        for a in range(3):
            for i in range(n):
                f = bm.faces.new([R[a][i + 1], R[a][i], R[a + 1][i], R[a + 1][i + 1]][::-1])
                for l, (ii, aa) in zip(f.loops, ((i + 1, a + 1), (i, a + 1), (i, a), (i + 1, a))):
                    l[uv].uv = (ii / n, vv[aa])
        smooth(mesh_obj('can', bm, mat('canl', image=SITE + 'can-label.webp', rough=0.4), occl))

    def frame():
        x, z, h, w = -1880, -1130, 1380, 990
        a = 0.08
        box('fr', x, DESK_Y + 690, z, w, h, 50, mat('walnut', '#3a2413', 0.6), occl, rot_x=-a)
        L = lambda u, v: (x + u, DESK_Y + 690 + v * math.cos(a) + 30 * math.sin(a), z - v * math.sin(a) + 30 * math.cos(a))
        uvquad(
            'fr_i',
            [L(u, v) for u, v in ((-440, -635), (440, -635), (440, 635), (-440, 635))],
            mat('resume', image=SITE + 'poster.webp', rough=0.8),
            occl,
        )

    frame()
    can()
    cyl('can_l', 1740, DESK_Y + 835, 880, 190, 30, steel, occl, seg=40)
    uvquad(
        'sign',
        [(1215 - 300, DESK_Y + 40, 200), (1215 + 300, DESK_Y + 40, 50), (1215 + 300, DESK_Y + 390, 0), (1215 - 300, DESK_Y + 390, 150)],
        emit('signm', '#5a2412'),
        occl,
    )
    lx, lz = -1330, 660
    cyl('lb', lx, DESK_Y + 20, lz, 180, 40, metal, occl, seg=32)
    E = (lx + 140, DESK_Y + 640, lz - 70)
    WR = (lx - 400, DESK_Y + 740, lz + 190)
    br.rod('l1', (lx, DESK_Y + 40, lz), E, 19, metal, occl, taper=1)
    br.rod('l2', E, WR, 17, metal, occl, taper=1)
    br.rod('shade', (WR[0], WR[1], WR[2]), (WR[0] - 190, WR[1] - 290, WR[2] + 90), 74, mat('shade', '#b8561d', 0.5), occl, seg=32, taper=2.7)
    sphere('bulb', WR[0] - 185, WR[1] - 285, WR[2] + 88, 80, emit('bulb', '#ffd9a0'), occl, seg=16)
    # ---- light
    L = lambda n: [o for o in bpy.data.objects if o.type == 'LIGHT' and o.name.split('.')[0] == n][0].data
    L('lamp').energy = 70
    L('monitor_glow').energy = 150
    L('led_top_light').energy = 210
    L('led_desk_light').energy = 60
    L('led_desk_down').energy = 45
    L('neon_light').energy = 200
    L('night_fill').energy = 2300
    L('moon').energy = 520
    L('fridge_light').energy = 55
    br.point('pc_l', (tx0 - 600, FLOOR + 700, tz + 100), cool, 150, 200, LN)
    br.point('pc_f', (tx0, FLOOR + 600, tz + 1000), cool, 60, 200, LN)
    br.area('peg_l', (5250, 2700, 0), (6150, 900, 0), '#ffcf9a', 120, 2200, 120, LN)
    [bpy.data.objects.remove(o, do_unlink=True) for o in list(LD.objects) if o.data.type == 'SUN']
    br.sun('sun', (-0.04, -0.50, 0.80), '#ffd9a6', 26, LD)  # over the desk, onto the cat, the blanket and the floor by the bed
    L('sun').angle = 0.012
    L('day_fill').energy = 2300
    L('window_sky').energy = 1100
    for nm, cc in (
        ('b1', [(-30000, WALL_TOP, BACK), (30000, WALL_TOP, BACK), (30000, 30000, BACK), (-30000, 30000, BACK)]),
        ('b2', [(X0 - 5, FLOOR, BACK), (X0 - 5, FLOOR, FRONT), (X0 - 5, 30000, FRONT), (X0 - 5, 30000, BACK)]),
    ):
        q = plane('sunblock', cc, metal, occl)
        q.visible_camera = q.visible_diffuse = q.visible_glossy = False

    br.META['blocks'] = [[bx0, X1, bz0, bz1], [tx0 - 260, tx0 + 260, tz - 625, tz + 625]]


def finish():
    """Curves to meshes, then one mesh per glow name."""
    curves = [o for o in bpy.data.objects if o.type == 'CURVE']
    if curves:
        br.select_only(curves)
        bpy.ops.object.convert(target='MESH')
    groups = {}
    for o in bpy.data.collections['glow'].objects:
        groups.setdefault(o.name.split('.')[0], []).append(o)
    for name, obs in groups.items():
        if len(obs) > 1:
            br.join(obs, name)


def use_mode(mode):
    br.use_lights(mode)
    br.set_world(*(('#c9d6ea', 0.95) if mode == 'day' else ('#1a2140', 0.8)))
    for name, (night, day) in GLOW.items():
        if name in bpy.data.materials:
            b = bpy.data.materials[name].node_tree.nodes['Principled BSDF']
            b.inputs['Emission Strength'].default_value = night if mode == 'night' else day


VIEWS = {
    'idle': ((-16700, 8500, 19200), (150, -1050, 500)),
    'right': ((18500, 8800, 15500), (0, -1000, 1000)),
    'desk': ((0, 1800, 5500), (0, 500, 0)),
    'wall': ((-5200, 1500, 3600), (6000, 300, 1700)),
    'bed': ((-1500, 2600, 10500), (-4200, -1500, 5200)),
}


def preview(out, mode='night', samples=16, view='idle'):
    build()
    finish()
    use_mode(mode)
    br.cycles(samples)
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.exposure = 1.25 if mode == 'night' else 0
    cd = bpy.data.cameras.new('cam')
    cd.sensor_fit, cd.angle_y, cd.clip_end = 'VERTICAL', math.radians(35), 1000
    cam = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    frm, to = VIEWS[view]
    cam.location = V(*frm)
    br.look_at(cam, frm, to)
    # Cycles draws both sides of the walls; hide the ones the site wouldn't draw from here
    away = {
        'idle': ('wall_left', 'skirt_left', 'poster_city', 'poster_personal', 'poster_static'),
        'right': ('wall_right', 'skirt_right', 'rw_'),
    }.get(view, ())
    for o in bpy.data.objects:
        if away and o.name.startswith(away):
            o.hide_render = True
        if o.type == 'LIGHT':
            o.visible_camera = False
    sc.render.resolution_x, sc.render.resolution_y = 960, 600
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)


# texel density by name (the first match counts), before build_room.py's own list
DENSITY = [
    ('polaroid', 4.5),
    ('poster', 2.8),
    ('nb_page', 3.6),
    ('rw_board', 2.4),
    ('rw_deck', 2.2),
    ('rw_pegback', 0.5),
    ('rw_peg', 1.7),
    ('rw_felt', 0.15),
    ('rw_slat', 1.1),
    ('rw_', 1.8),
    ('fringe', 0.5),
    ('rb_', 2.4),
    ('hp_', 2.0),
    ('pc', 1.2),
    ('bench', 1.2),
    ('crate', 1.0),
    ('blanket', 1.4),
    ('duvet', 1.1),
    ('beanbag', 1.1),
    ('hood', 1.2),
    ('hook', 0.5),
    ('sneaker', 2.0),
    ('desk_top', 2.4),
    ('desk_', 0.8),
    ('floor', 1.25),
    ('wall_', 0.9),
]
# rounded shapes are modelled fine and thinned out before the bake: (name, share of the faces kept)
THIN = [
    ('blanket', 0.09), ('duvet_fold', 0.2), ('duvet', 0.11), ('pillow', 0.2), ('beanbag', 0.3), ('hood_body', 0.26), ('hood_', 0.3), ('sneaker', 0.3), ('rb_', 0.5),
    ('rw_cable', 0.5), ('coil', 0.35), ('cord', 0.5), ('plant_leaf', 0.8), ('chair_wheel', 0.6), ('fridge_can', 0.6),
]


def viewpoints():
    """Places the site's camera can be: the room view as it sways and is dragged round, free look
    (which can also go behind the walls), and the desk."""
    out = []
    for a in range(0, 360, 20):  # free look circles the desk, never below it
        for up in (3, 25, 50, 80):
            for d in (5000, 11000, 27000):
                r = d * math.cos(math.radians(up))
                out.append((r * math.sin(math.radians(a)), d * math.sin(math.radians(up)) - 200, r * math.cos(math.radians(a))))
    out += [(27000 * math.sin(math.radians(a)), y, 27000 * math.cos(math.radians(a))) for a in range(-80, 81, 10) for y in (5000, 9000)]
    out += [(x, y, z) for x in (-2600, 0, 2600) for y in (700, 1800, 4200) for z in (2600, 5500, 9000)]
    return [V(*c) for c in out]


def split_hidden(obs, occl):
    """Moves the faces nobody can ever see (undersides, backs, what's inside something else) from
    `obs` to a mesh in `occl`: they still block light in the bake but aren't downloaded."""
    import numpy as np
    from mathutils.bvhtree import BVHTree

    verts, polys, owner = [], [], []
    for o in obs:
        base, M = len(verts), o.matrix_world
        verts += [M @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            polys.append([base + i for i in p.vertices])
            owner.append((o, p.index))
    tree = BVHTree.FromPolygons(verts, polys)
    cams = viewpoints()
    random.Random(3).shuffle(cams)
    cam = np.array(cams)
    inside = cam[:, 0] < X1 / 1000  # what hangs on the right wall isn't drawn from beyond it

    def open_line(a, c):
        """Can `c` see `a`? Only faces turned towards the camera hide anything (the site doesn't draw the others)."""
        d = c - a
        left = d.length
        d.normalize()
        for _ in range(40):
            hit, n, _i, dist = tree.ray_cast(a, d, left)
            if hit is None:
                return True
            if n.dot(d) > 0.0:
                return False
            a = hit + d * 0.0005
            left -= dist + 0.0005
        return True

    hidden = {}
    last = 0
    for (o, i), poly in zip(owner, polys):
        pts = [verts[k] for k in poly]
        p = o.data.polygons[i]
        n = (pts[1] - pts[0]).cross(pts[-1] - pts[0])
        for k in range(1, len(pts) - 1):  # Newell-ish: fine for bent quads
            n += (pts[k] - pts[0]).cross(pts[k + 1] - pts[0])
        if n.length < 1e-12:
            continue
        n.normalize()
        mid = sum(pts, Vector()) / len(pts)
        spots = [mid]
        if p.area > 0.004:
            spots += [q.lerp(mid, 0.06) for q in pts] + [q.lerp(mid, 0.5) for q in pts]
            # right at the edges too: of the slab's top only a rim shows round the floor
            rim = pts + [(q + r) / 2 for q, r in zip(pts, pts[1:] + pts[:1])]
            spots += [q.lerp(mid, 0.004) for q in rim]
        faces = ((cam - np.array(mid)) @ np.array(n)) > 0
        if o.name.startswith('rw_'):
            faces &= inside
        idx = [last] * bool(faces[last]) + [k for k in np.flatnonzero(faces)]  # its neighbour's camera first
        for k in idx:
            if any(open_line(q + n * 0.002, cams[k]) for q in spots):
                last = k
                break
        else:
            hidden.setdefault(o, []).append(i)
    count = 0
    for o, idx in hidden.items():
        count += len(idx)
        idx = set(idx)
        for keep, coll in ((False, occl), (True, None)):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.index in idx) == keep], context='FACES')
            if keep:
                bm.to_mesh(o.data)
            elif bm.faces:
                h = o.copy()
                h.data = o.data.copy()
                h.name = 'hidden'
                bm.to_mesh(h.data)
                coll.objects.link(h)
            bm.free()
    print('hidden faces', count, 'of', len(polys), flush=True)


def pack(obs, size=4096, gap=8):
    """Packs the 'atlas' UV islands of `obs` as upright boxes, tallest first, each at the lowest
    place it fits (Blender's own packer leaves more than half of this atlas empty)."""
    import numpy as np
    from bpy_extras.mesh_utils import mesh_linked_uv_islands

    isles = []  # (object, its loops, their UVs moved to 0,0)
    uvs = {}
    for o in obs:
        me = o.data
        uv = np.empty(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers['atlas'].data.foreach_get('uv', uv)
        uvs[o] = uv = uv.reshape(-1, 2).astype(np.float64)
        for polys in mesh_linked_uv_islands(me):
            loops = np.array([li for p in polys for li in me.polygons[p].loop_indices])
            q = uv[loops]
            best = None
            for a in np.radians(np.arange(0, 90, 3)):  # the turn with the smallest box
                r = q @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
                w, h = np.ptp(r, axis=0)
                if best is None or w * h < best[0] * 0.995:
                    best = (w * h, r)
            r = best[1] - best[1].min(axis=0)
            if r[:, 1].max() > r[:, 0].max():
                r = np.stack([r[:, 1].max() - r[:, 1], r[:, 0]], axis=1)  # lying down
            isles.append((o, loops, r))
    dims = np.array([r.max(axis=0) for _, _, r in isles])
    order = np.lexsort((-dims[:, 0], -dims[:, 1]))

    def lay(scale):
        px = np.ceil(dims * scale).astype(int) + gap
        sky = np.zeros(size, dtype=int)
        at = np.zeros((len(isles), 2), dtype=int)
        for k in order:
            w, h = px[k]
            if w > size:
                return None
            top = sky.copy()  # the highest point under a box of width w starting at each x
            step = 1
            while step * 2 <= w:
                top[: size - step] = np.maximum(top[: size - step], top[step:])
                step *= 2
            n = size - w + 1
            under = np.maximum(top[:n], top[w - step : w - step + n])
            x = int(under.argmin())
            y = int(under[x])
            if y + h > size:
                return None
            sky[x : x + w] = y + h
            at[k] = x, y
        return at

    lo, hi = 0.0, size / math.sqrt((dims[:, 0] * dims[:, 1]).sum())
    best = None
    for _ in range(12):
        mid = (lo + hi) / 2
        at = lay(mid)
        if at is None:
            hi = mid
        else:
            lo, best = mid, at
    for (o, loops, r), xy in zip(isles, best):
        uvs[o][loops] = (r * lo + xy + gap / 2) / size
    for o in obs:
        o.data.uv_layers['atlas'].data.foreach_set('uv', uvs[o].astype(np.float32).ravel())
        o.data.update()
    print(len(isles), 'islands,', round(lo / 1000, 3), 'pixels a unit at weight 1')


def prepare():
    """Like build_room.prepare_room, with the right wall's things as a second mesh."""
    bake = bpy.data.collections['bake']
    props = [o for o in bpy.data.collections['props'].objects if o.type == 'MESH']
    br.DENSITY[:0] = DENSITY
    for o in list(bake.objects) + props:
        br.select_only([o])
        name = o.name
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        keep = next((k for n, k in THIN if name.startswith(n)), 1)
        if keep < 1 and len(o.data.polygons) > 60:
            m = o.modifiers.new('thin', 'DECIMATE')
            m.ratio = keep
            bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if os.environ.get('COUNT'):
        n = {}
        for o in bake.objects:
            k = o.name.split('.')[0].rstrip('0123456789')
            n[k] = n.get(k, 0) + len(o.data.polygons)
        print(sorted(n.items(), key=lambda x: -x[1])[:32], flush=True)
    split_hidden(list(bake.objects), bpy.data.collections['occluders'])
    for o in list(bake.objects):
        if not o.data.polygons:
            bpy.data.objects.remove(o, do_unlink=True)
    for o in list(bake.objects) + props:
        br.select_only([o])
        me = o.data
        if 'src' not in me.uv_layers:
            me.uv_layers.new(name='src')
        me.uv_layers.active = me.uv_layers.new(name='atlas')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.01, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        k = br.weight(o.name) * math.sqrt(br.mesh_area(o) / max(br.uv_area(me, 'atlas'), 1e-9))
        for d in me.uv_layers['atlas'].data:
            d.uv = d.uv * k
    out = []
    for name, obs in (
        ('room', [o for o in bake.objects if not o.name.startswith('rw_')]),
        ('right_wall', [o for o in bake.objects if o.name.startswith('rw_')]),
    ):
        br.select_only(obs)
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = ob.data.name = name
        ob.data.uv_layers.active = ob.data.uv_layers['atlas']
        out.append(ob)
    # Blender's packer first: it pulls apart pieces that touch or overlap, so pack() sees each one
    br.select_only(out + props, out[0])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method='FRACTION', margin=0.0005, shape_method='AABB')
    bpy.ops.object.mode_set(mode='OBJECT')
    pack(out + props)
    used = sum(br.uv_area(o.data, 'atlas') for o in out + props)
    print('faces', {o.name: len(o.data.polygons) for o in out + props}, 'atlas used', round(used, 3), flush=True)
    return out, props


def build_all(out):
    """The scene, unwrapped and saved to OUT/scene.blend, and the models the site loads."""
    os.makedirs(out, exist_ok=True)
    build()
    finish()
    rooms, props = prepare()
    with open(os.path.join(out, 'meta.json'), 'w') as f:
        json.dump({'props': br.META, 'ball': {'at': br.BALL, 'r': 330}}, f, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'scene.blend'))
    br.export_glb(rooms, os.path.join(out, 'room.glb'), 'atlas')
    br.export_glb(props, os.path.join(out, 'props.glb'), 'atlas')
    br.export_glb(list(bpy.data.collections['glow'].objects), os.path.join(out, 'glow.glb'), 'src')


def pad(image, specks=False, steps=10):
    """Grows every piece into the empty pixels round it. (Blender's own margin is painted object by
    object, over the pieces already there: the cat's edges ended up on the pegboard.)
    `specks`: first tone down single pixels much brighter than their neighbours."""
    import numpy as np

    w, h = image.size
    px = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    rgb, full = px[..., :3].copy(), px[..., 3] > 0.5
    print('painted', round(float(full.mean()), 3), flush=True)

    def around(a):
        q = np.pad(a, ((1, 1), (1, 1)) + ((0, 0),) * (a.ndim - 2))
        return [q[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]

    if specks:
        lum = np.where(full, rgb.max(axis=2), np.nan)
        near = np.stack(around(lum))
        near[near == 0] = np.nan
        with np.errstate(all='ignore'):
            limit = np.nan_to_num(np.nanmedian(near, axis=0), nan=np.inf) * 1.5 + 0.02
        rgb *= np.minimum(1, limit / np.maximum(np.nan_to_num(lum), 1e-6))[..., None]
    rgb[~full] = 0
    for _ in range(steps):
        n = sum(a.astype(np.float32) for a in around(full))
        grow = ~full & (n > 0)
        total = sum(around(rgb))
        rgb[grow] = total[grow] / n[grow][:, None]
        full |= grow
    px[..., :3] = rgb
    px[..., 3] = 1
    image.pixels.foreach_set(px.ravel())


def bake_map(out, kind, size, samples):
    """One of the maps (albedo, night, day) from OUT/scene.blend; they can run side by side."""
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, 'scene.blend'))
    every = [bpy.data.objects['room'], bpy.data.objects['right_wall']] + list(bpy.data.collections['props'].objects)
    br.cycles(samples)
    bpy.context.scene.cycles.sample_clamp_indirect = 4  # no bright specks
    use_mode('day' if kind == 'albedo' else kind)
    img = bpy.data.images.new(kind, size, size, alpha=True, float_buffer=True)
    img.generated_color = (0, 0, 0, 0)  # pad() goes by the alpha
    if kind == 'albedo':
        img.colorspace_settings.name = 'Linear Rec.709'
        br.bake_into(every, img, 'albedo', 4, margin=0)
        pad(img)
        br.save_image(img, os.path.join(out, 'albedo.png'))
    else:
        br.bake_into(every, img, 'light', samples, margin=0)
        pad(img, specks=True)
        sc = br.light_scale(img)
        with open(os.path.join(out, f'scale-{kind}.json'), 'w') as f:
            json.dump(round(sc, 4), f)
        br.save_image(img, os.path.join(out, f'light-{kind}.png'), scale=sc)
    print(kind, 'baked in', round(time.time() - t0, 1), 's', flush=True)


if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'preview':
        preview(a[2], a[3] if len(a) > 3 else 'night', int(a[4]) if len(a) > 4 else 16, a[5] if len(a) > 5 else 'idle')
    elif a[1] == 'build':
        build_all(a[2])
    elif a[1] == 'map':
        bake_map(a[2], a[3], int(a[4]), int(a[5]) if len(a) > 5 else 64)
    elif a[1] == 'bake':
        size, light, samples = (int(x) for x in a[3:6])
        build_all(a[2])
        bake_map(a[2], 'albedo', size, 4)
        bake_map(a[2], 'night', light, samples)
        bake_map(a[2], 'day', light, samples)
