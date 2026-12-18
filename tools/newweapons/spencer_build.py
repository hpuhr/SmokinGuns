"""Build the Spencer carbine on 1.1's Winchester 1866 animation.

    python spencer_build.py SRC SPENCER_BLEND TEXDIR PKG

SRC: 1.1's files unzipped from sg_pak0.pk3 (models/weapons2/winch66/...). SPENCER_BLEND: the cleaned
carbine (Ditmur's "1860 Spencer Carbine with engravings", CC BY 4.0: cloth, straps and carving removed,
barrel shortened; ~/tmp/sgmodels/spencer_ditmur/spencer_carbine.blend). TEXDIR: Ditmur's textures
(Spencer_low_def_new_uv_<material>_<kind>.png) plus Gun_Wood_BaseColor_plain.png and
Gun_Wood_Normal_plain.png, the wood without its carving. PKG: the package directory to write into.
Run with Blender's Python (bpy).

Writes, all new files:
  models/weapons2/spencer/v_spencer.md3        first person, every frame of 1.1's Winchester 1866
  models/weapons2/spencer/e_spencer.md3        third person and pickup
  models/weapons2/spencer/<material>_{d,n,s}   diffuse, normal (DirectX) and specular+gloss maps
  models/weapons2/spencer/CREDITS.txt          the model's author and licence

The Spencer is placed on the Winchester at rest (frame 98): bore on bore, trigger on trigger, scaled
so the butt ends where the Winchester's does; the hands keep 1.1's animation. In every frame the
Spencer follows the Winchester's frame; its lever, hammer and trigger turn about their own pivots
(read off the model) by the angle the Winchester's lever, hammer and trigger turn.
"""
import math, sys, zipfile
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nw_common import (md3, robust_kabsch, kabsch, rot, gun_axes, read_tags, frames_raw,  # noqa: E402
                       write_md3, mesh_corners, similarity)
import analyze  # noqa: E402  (tools/hdweapons: connected parts)

SRC, BLEND, TEXDIR, PKG = (Path(p) for p in sys.argv[1:5])
WI = SRC / 'models/weapons2/winch66'
OUT = PKG / 'models/weapons2/spencer'
OUT.mkdir(parents=True, exist_ok=True)
DIR = 'models/weapons2/spencer'
IDLE = 98                                   # rest frame of 1.1's Winchester 1866 (idle 94-102)

# The Winchester's moving parts, by where they sit at rest (view units, from analyze.py --ref 98)
W_PARTS = {'lever': (18.3, -13.9, -11.9), 'hammer': (18.15, -14.5, -8.2), 'trigger': (19.86, -13.97, -11.5)}
W_LEVER_HINGE = (22.43, -13.99, -10.34)
# The Spencer's pivots, read off a side view of the model (its units: x forward, y left, z up)
S_PIVOTS = {'Lever1': (0.66, 0.0, 2.58), 'Hammer': (-0.298, 0.0, 2.621), 'Trigger1': (-0.36, 0.0, 2.40)}
S_MOVING = {'Lever1': 'lever', 'Hammer': 'hammer', 'Trigger1': 'trigger'}

# ------------------------------------------------------------------ the Winchester
w = md3.read(str(WI / 'v_winchester66.md3'))
WS = {s['name']: s for s in w['surfaces']}
nf = w['frames']
WX = WS['Winchester']['xyz'].astype(float)
parts = analyze.components(WX[IDLE], WS['Winchester']['tris'])
cent = np.array([WX[IDLE][p].mean(0) for p in parts])
moving = {k: parts[int(np.argmin(np.linalg.norm(cent - np.array(v), axis=1)))] for k, v in W_PARTS.items()}
movers = np.zeros(len(WX[IDLE]), bool)
for v in moving.values():
    movers[v] = True
body_i = np.where(~movers)[0]
Wi = WX[IDLE]
a, up, n = gun_axes(Wi[body_i])
mot = [robust_kabsch(Wi[body_i], WX[f][body_i]) for f in range(nf)]
# the bore, not the body: the body's axis runs 5 degrees above it through the dropped stock
tubes = np.concatenate([p for p in parts if np.ptp(Wi[p] @ a) > 25])    # the barrel and magazine tube
a = np.linalg.svd(Wi[tubes] - Wi[tubes].mean(0))[2][0]
a *= np.sign(a @ (Wi[tubes].mean(0) - Wi[body_i].mean(0)))
barrel = body_i[Wi[body_i] @ a > (Wi[body_i] @ a).max() - 25]           # up front
up = up - (up @ a) * a; up /= np.linalg.norm(up)
n = np.cross(a, up)
left = -n                                    # n = a x up points to the gun's right


def rel(name, f):
    """the part's own turn in frame f, in the rest gun's frame: rotation only (about its hinge)"""
    idx = moving[name]
    R, t = mot[f]
    L = (WX[f][idx] - t) @ R                              # back into the rest gun's place
    Rr, _ = kabsch(Wi[idx], L)
    return Rr


# landmarks of the Winchester at rest
ca = Wi @ a
trig_w = Wi[moving['trigger']].mean(0)
butt_w = ca[body_i].min()
bore_up = (Wi[barrel] @ up).max() - 0.6                    # the bore sits under the barrel's top
bore_n = np.median(Wi[barrel] @ n)
muzzle_w = ca[body_i].max()

# ------------------------------------------------------------------ the Spencer, in its own units
import bpy  # noqa: E402
bpy.ops.wm.open_mainfile(filepath=str(BLEND))
objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
sp = {}
for o in objs:
    P, N, U, T, M = mesh_corners(o)
    sp[o.name] = dict(P=P, N=N, U=U, T=T, M=M, mats=[s.material.name for s in o.material_slots])


def finger_ring(d):
    """Close the lever with a finger ring behind the trigger guard, as on 1.1's Winchester, so the hand
    can push and pull it: a tube (Spencer units, side plane x-z) from inside the guard's open tail, back and
    down under the wrist (kept below the stock), into the guard's bottom bar."""
    ctrl = np.array([(-0.80, 2.165), (-0.90, 2.13), (-1.02, 2.07), (-1.08, 1.97), (-1.04, 1.87), (-0.92, 1.83),
                     (-0.76, 1.86), (-0.64, 1.93), (-0.58, 1.965)])
    pts = []
    for i in range(len(ctrl) - 1):                     # Catmull-Rom through the control points
        p0, p1, p2, p3 = ctrl[max(i - 1, 0)], ctrl[i], ctrl[i + 1], ctrl[min(i + 2, len(ctrl) - 1)]
        for u in np.linspace(0, 1, 6, endpoint=False):
            pts.append(0.5 * (2 * p1 + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    pts.append(ctrl[-1]); pts = np.array(pts)
    C = np.c_[pts[:, 0], np.zeros(len(pts)), pts[:, 1]]
    tan = np.gradient(C, axis=0); tan /= np.linalg.norm(tan, axis=1)[:, None]
    yax = np.array([0.0, 1.0, 0.0]); nrm = np.cross(tan, yax)
    half_w, half_t, seg = 0.05, 0.026, 12                # the guard bar's width and thickness
    phi = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    P = (C[:, None] + half_w * np.cos(phi)[None, :, None] * yax + half_t * np.sin(phi)[None, :, None] * nrm[:, None]).reshape(-1, 3)
    N = (np.cos(phi)[None, :, None] / half_w * yax + np.sin(phi)[None, :, None] / half_t * nrm[:, None]).reshape(-1, 3)
    N /= np.linalg.norm(N, axis=1)[:, None]
    T = []
    for i in range(len(C) - 1):
        for j in range(seg):
            a_, b_, c_, d_ = i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg
            T += [(a_, b_, c_), (b_, d_, c_)]
    T = np.array(T)
    # wind as mesh_corners does (Quake, clockwise: outward = (p2-p0) x (p1-p0))
    out = np.cross(P[T[:, 2]] - P[T[:, 0]], P[T[:, 1]] - P[T[:, 0]])
    flip = np.einsum('ij,ij->i', out, N[T].mean(1)) < 0
    T[flip] = T[flip][:, [0, 2, 1]]
    # the texture of the guard's tail, where the ring starts
    near = np.argsort(np.linalg.norm(d['P'] - C[0], axis=1))[:8]
    tri_near = np.where(np.isin(d['T'], near).any(1))[0][0]
    U = np.repeat(d['U'][near].mean(0)[None], len(P), 0)
    base = len(d['P'])
    d['P'] = np.r_[d['P'], P]; d['N'] = np.r_[d['N'], N]; d['U'] = np.r_[d['U'], U]
    d['T'] = np.r_[d['T'], T + base]; d['M'] = np.r_[d['M'], np.full(len(T), d['M'][tri_near])]
    print(f'finger ring: {len(P)} vertices, {len(T)} triangles')


finger_ring(sp['Lever1'])
allP = np.concatenate([d['P'] for d in sp.values()])
trig_s = sp['Trigger1']['P'].mean(0)
butt_s = allP[:, 0].min()
barrel_s = sp['pCylinder79']['P']
bore_s = np.array([0.0, 0.0, (barrel_s[:, 2].min() + barrel_s[:, 2].max()) / 2])
muzzle_s = barrel_s[:, 0].max()
scale = (trig_w @ a - butt_w) / (trig_s[0] - butt_s)
print(f'Spencer scale {scale:.2f} view units per model unit; '
      f'length {(muzzle_s - butt_s) * scale:.1f} (Winchester {muzzle_w - butt_w:.1f})')
# Spencer x, y, z -> view a, left, up; origin so that trigger, bore height and the middle line match
B = np.c_[a, left, up] * scale
O = (trig_w @ a - scale * trig_s[0]) * a + (bore_up - scale * bore_s[2]) * up + bore_n * n


def to_view(P):
    return P @ B.T + O


# The Spencer's lever pivots further forward than the Winchester's, so the same angle would swing its
# loop away from 1.1's hand: it turns instead so that its loop points where the Winchester's loop is.
lv = moving['lever']
dw = np.linalg.norm(Wi[lv] - W_LEVER_HINGE, axis=1)
loop_w = lv[dw > 0.7 * dw.max()]
piv_l = to_view(np.array(S_PIVOTS['Lever1']))
Ls = to_view(sp['Lever1']['P'])
ds = np.linalg.norm(Ls - piv_l, axis=1)
loop_s = Ls[ds > 0.7 * ds.max()].mean(0) - piv_l


def turn(v):
    v = v - (v @ n) * n
    return math.atan2(n @ np.cross(loop_s - (loop_s @ n) * n, v), (loop_s - (loop_s @ n) * n) @ v)


lever_ang = []
for f in range(nf):
    R, t = mot[f]
    lever_ang.append(turn(((WX[f][loop_w] - t) @ R).mean(0) - piv_l))
lever_R = [rot(n, x - lever_ang[IDLE]) for x in lever_ang]
# 1.1's right hand works the Winchester's loop: as the lever opens it moves over to the Spencer's loop
# (fully at full stroke, not at all at rest, where the finger is on the trigger)
open_ = np.abs(np.array(lever_ang) - lever_ang[IDLE]); open_ /= open_.max()
Lw = np.array([((WX[f][loop_w] - mot[f][1]) @ mot[f][0]).mean(0) for f in range(nf)])
Lsp = np.array([piv_l + lever_R[f] @ loop_s for f in range(nf)])
hand_fix = (Lsp - Lw) - (1 - open_)[:, None] * (Lsp[IDLE] - Lw[IDLE])
print('right hand moved up to %.1f units onto the Spencer loop' % np.linalg.norm(hand_fix, axis=1).max())
print('Spencer lever opens to %.0f degrees' % np.degrees(max(abs(x - lever_ang[IDLE]) for x in lever_ang)))

# ------------------------------------------------------------------ per-frame positions
surfaces = []
mat_names = sorted({m for d in sp.values() for m in d['mats']})
by_mat = {m: dict(P=[], N=[], U=[], T=[], piv=[], mover=[]) for m in mat_names}
for name, d in sp.items():
    for mi, mname in enumerate(d['mats']):
        tri = d['T'][d['M'] == mi]
        if not len(tri):
            continue
        used = np.unique(tri)
        remap = -np.ones(len(d['P']), int); remap[used] = np.arange(len(used))
        g = by_mat[mname]
        base = sum(len(x) for x in g['P'])
        g['P'].append(to_view(d['P'][used])); g['N'].append(d['N'][used] @ (B / scale).T)
        g['U'].append(d['U'][used]); g['T'].append(remap[tri] + base)
        piv = to_view(np.array(S_PIVOTS[name])) if name in S_MOVING else np.zeros(3)
        g['piv'].append(np.repeat(piv[None], len(used), 0))
        g['mover'] += [S_MOVING.get(name)] * len(used)

for mname, g in by_mat.items():
    if not g['P']:
        continue
    P0 = np.concatenate(g['P']); N0 = np.concatenate(g['N']); U = np.concatenate(g['U'])
    T = np.concatenate(g['T']).astype(np.int32); piv = np.concatenate(g['piv'])
    mover = np.array(g['mover'], object)
    X = np.empty((nf, len(P0), 3)); Nn = np.empty_like(X)
    for f in range(nf):
        L, LN = P0.copy(), N0.copy()
        for k in W_PARTS:
            sel = mover == k
            if sel.any():
                Rr = lever_R[f] if k == 'lever' else rel(k, f)
                L[sel] = (P0[sel] - piv[sel]) @ Rr.T + piv[sel]
                LN[sel] = N0[sel] @ Rr.T
        R, t = mot[f]
        X[f] = L @ R.T + t; Nn[f] = LN @ R.T
    st = np.c_[U[:, 0], 1 - U[:, 1]]
    surfaces.append(dict(name=mname, shaders=[f'{DIR}/{mname.lower()}'], tris=T, st=st, xyz=X, normal=Nn))
    print(f'{mname}: {len(P0)} vertices, {len(T)} triangles')

keep = [s for s in w['surfaces'] if s['name'] in ('Right_Arm', 'Left_Arm', 'bulletCHRO')]
out_surf = [dict(name=s['name'], shaders=s['shaders'], tris=s['tris'], st=s['st'],
                 xyz=s['xyz'].astype(float), normal=s['normal'].astype(float)) for s in keep] + surfaces

arm = next(s for s in out_surf if s['name'] == 'Right_Arm')
for f in range(nf):
    R, t = mot[f]
    d = np.linalg.norm(arm['xyz'][f] - (R @ Lw[f] + t), axis=1)
    wgt = np.clip(1 - (d - 4) / 14, 0, 1)                 # the hand fully, the forearm less, the elbow not
    arm['xyz'][f] += wgt[:, None] * (R @ hand_fix[f])

# 1.1 parks the cartridge in the Winchester's receiver between the throw-out on firing and the reload;
# the Spencer's receiver sits lower and would show it, so it shrinks to nothing near its parked spot
bul = next(s for s in out_surf if s['name'] == 'bulletCHRO')
park = bul['xyz'][IDLE].mean(0)
for f in range(nf):
    R, t = mot[f]
    c = bul['xyz'][f].mean(0)
    k = np.clip((np.linalg.norm((c - t) @ R - park) - 0.5) / 2.5, 0, 1)
    bul['xyz'][f] = c + (bul['xyz'][f] - c) * k * k * (3 - 2 * k)

# tag_flash: at the Spencer's muzzle, kept where it sits against the barrel in every frame
muzzle_view = to_view(np.array([muzzle_s, 0, bore_s[2]]))
tags = read_tags(str(WI / 'v_winchester66.md3'))
new_tags = []
for f in range(nf):
    R, t = mot[f]
    row = []
    for name, org, ax in tags[f]:
        L = (org - t) @ R
        L = L + ((muzzle_view @ a) - muzzle_w) * a           # slide to the new muzzle along the bore
        row.append((name, L @ R.T + t, ax))
    new_tags.append(row)
p = write_md3(OUT / 'v_spencer.md3', 'v_spencer', nf, frames_raw(str(WI / 'v_winchester66.md3')), new_tags, out_surf)
print(f'v_spencer.md3: {nf} frames, {len(p)} surfaces, {(OUT / "v_spencer.md3").stat().st_size / 1e6:.1f} MB')

# ------------------------------------------------------------------ third person: on e_winchester66
e = md3.read(str(WI / 'e_winchester66.md3'))
E = {s['name']: s for s in e['surfaces']}['Winchester']['xyz'][0].astype(float)
assert len(E) == len(Wi), 'e_winchester66 no longer matches the view model vertex for vertex'
sc_, Re, te = similarity(Wi[body_i], E[body_i])
err = np.linalg.norm(sc_ * Wi[body_i] @ Re.T + te - E[body_i], axis=1)
print(f'e_winchester66 = view model x {sc_:.4f}, fit error mean {err.mean():.3f} max {err.max():.3f}')
eout = []
for s in surfaces:
    P = s['xyz'][IDLE]
    eout.append(dict(name=s['name'], shaders=s['shaders'], tris=s['tris'], st=s['st'],
                     xyz=(sc_ * P @ Re.T + te)[None], normal=(s['normal'][IDLE] @ Re.T)[None]))
etags = read_tags(str(WI / 'e_winchester66.md3'))
emuz = sc_ * muzzle_view @ Re.T + te
etags = [[(nm, emuz if nm == 'tag_flash' else org, ax) for nm, org, ax in row] for row in etags]
write_md3(OUT / 'e_spencer.md3', 'e_spencer', 1, frames_raw(str(WI / 'e_winchester66.md3')), etags, eout)
print(f'e_spencer.md3: {(OUT / "e_spencer.md3").stat().st_size / 1e6:.1f} MB')

# ------------------------------------------------------------------ textures for Daemon
from PIL import Image  # noqa: E402
SIZE_D, SIZE_NS = 2048, 1024


def load(mat, kind):
    if mat == 'Gun_Wood' and kind in ('BaseColor', 'Normal'):
        return Image.open(TEXDIR / f'Gun_Wood_{kind}_plain.png')
    for f in sorted(TEXDIR.glob(f'Spencer_low_def_new_uv_{mat}_*.png')):
        if f.stem.split(f'{mat}_')[1].startswith(kind[:6]):
            return Image.open(f)
    raise FileNotFoundError(mat + ' ' + kind)


for mname in by_mat:
    if not by_mat[mname]['P']:
        continue
    base = np.asarray(load(mname, 'BaseColor').convert('RGB').resize((SIZE_D, SIZE_D)), float) / 255
    metal = np.asarray(load(mname, 'Metalness').convert('L').resize((SIZE_D, SIZE_D)), float)[..., None] / 255
    rough = np.asarray(load(mname, 'Roughness').convert('L').resize((SIZE_NS, SIZE_NS)), float) / 255
    # Daemon lights with a diffuse and a specular colour: metal keeps some of its colour as diffuse,
    # since most maps have no reflections for it to show
    diff = base * (1 - 0.6 * metal)
    Image.fromarray((diff * 255 + 0.5).astype(np.uint8)).save(OUT / f'{mname.lower()}_d.jpg', quality=92)
    b_small = np.asarray(Image.fromarray((base * 255).astype(np.uint8)).resize((SIZE_NS, SIZE_NS)), float) / 255
    m_small = np.asarray(Image.fromarray((metal[..., 0] * 255).astype(np.uint8)).resize((SIZE_NS, SIZE_NS)), float)[..., None] / 255
    spec = 0.05 * (1 - m_small) + b_small * m_small
    gloss = (1 - rough)[..., None]
    Image.fromarray((np.concatenate([spec, gloss], -1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(OUT / f'{mname.lower()}_s.png')
    nrm = np.asarray(load(mname, 'Normal').convert('RGB').resize((SIZE_NS, SIZE_NS)), np.uint8).copy()
    nrm[..., 1] = 255 - nrm[..., 1]                     # OpenGL (Ditmur's) -> DirectX (Daemon's)
    Image.fromarray(nrm).save(OUT / f'{mname.lower()}_n.png')
print('textures:', ', '.join(m.lower() for m in by_mat if by_mat[m]['P']))

(OUT / 'CREDITS.txt').write_text(
    'Spencer carbine model and textures: "1860 Spencer Carbine with engravings" by Ditmur,\n'
    'https://sketchfab.com/3d-models/94a99d051c6b42deb67e2607a83d2f11, licensed under CC BY 4.0\n'
    '(https://creativecommons.org/licenses/by/4.0/). Changed: the cloth, the leather straps and the carving\n'
    'are removed, the barrel is shortened, and the model is fitted to the Winchester 1866 animation of\n'
    "Smokin' Guns 1.1. The hands and their animation are Smokin' Guns 1.1's.\n")
