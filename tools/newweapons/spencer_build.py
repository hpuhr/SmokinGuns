"""Build the Spencer carbine on 1.1's Winchester 1866 animation.

    python spencer_build.py SRC SPENCER_BLEND TEXDIR PKG

SRC: 1.1's files unzipped from sg_pak0.pk3 (models/weapons2/winch66/...). SPENCER_BLEND: the cleaned
carbine (Ditmur's "1860 Spencer Carbine with engravings", CC BY 4.0: cloth, straps and carving removed,
barrel shortened; ~/tmp/sgmodels/spencer_ditmur/spencer_carbine.blend). TEXDIR: Ditmur's textures
(Spencer_low_def_new_uv_<material>_<kind>.png) plus Gun_Wood_BaseColor_plain.png and
Gun_Wood_Normal_plain.png, the wood without its carving. PKG: the package directory to write into.
Run with Blender's Python (bpy).

Writes, all new files:
  models/weapons2/spencer/v_spencer.md3        first person: frames 0-115 on 1.1's Winchester 1866,
                                               116-225 the Spencer's own reload through the butt tube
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
from nw_common import (md3, robust_kabsch, kabsch, rot, axis_angle, gun_axes, read_tags, frames_raw,  # noqa: E402
                       frames_from_scratch, write_md3, mesh_corners, similarity)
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


# ------------------------------------------------------------------ the butt magazine (for the reload)
# The Spencer loads through the butt plate: a spring tube runs in the stock from the plate toward the
# action, its handle the shutter strip on the plate. Ditmur's model has the shutter and the bore through
# the stock (radius 0.085), but not the tube: tube and cartridges run on that bore's axis.
TUBE_OUT = np.array([-3.842, 0.0, 1.975])         # the bore's middle in the butt plate (Spencer units)
TUBE_DIR = np.array([-1.176, 0.0, 2.494]) - TUBE_OUT; TUBE_DIR /= np.linalg.norm(TUBE_DIR)   # to its inner end
TUBE_LEN, TUBE_R, HOLE_R = 2.6, 0.07, 0.085
HOLE_DEEP = 0.10                                  # the dark disc closes the bore this far behind the plate
SHUTTER = 'pasted__pasted__Magazine_Shutter1'
TUBE_PARTS = ('SpringTube', SHUTTER)


def wind(P, N, T):
    """wind triangles as mesh_corners does (Quake, clockwise: outward = (p2-p0) x (p1-p0))"""
    out = np.cross(P[T[:, 2]] - P[T[:, 0]], P[T[:, 1]] - P[T[:, 0]])
    flip = np.einsum('ij,ij->i', out, N[T].mean(1)) < 0
    T[flip] = T[flip][:, [0, 2, 1]]
    return T


def tube_parts():
    side = np.array([0.0, 1.0, 0.0]); upv = np.cross(TUBE_DIR, side)
    seg = 14
    phi = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.cos(phi)[:, None] * side + np.sin(phi)[:, None] * upv
    sl = np.linspace(0.02, TUBE_LEN, 7)
    P = (TUBE_OUT + sl[:, None, None] * TUBE_DIR + TUBE_R * ring[None]).reshape(-1, 3)
    N = np.repeat(ring[None], len(sl), 0).reshape(-1, 3)
    T = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(len(sl) - 1) for j in range(seg)]
    T += [(i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(len(sl) - 1) for j in range(seg)]
    end = len(P)                                   # the inner end, closed
    P = np.r_[P, TUBE_OUT + TUBE_LEN * TUBE_DIR + TUBE_R * ring, [TUBE_OUT + TUBE_LEN * TUBE_DIR]]
    N = np.r_[N, np.repeat(TUBE_DIR[None], seg + 1, 0)]
    T += [(end + seg, end + j, end + (j + 1) % seg) for j in range(seg)]
    T = wind(P, N, np.array(T))
    sh = sp[SHUTTER]                               # the shutter's metal
    U = np.repeat(sh['U'].mean(0)[None], len(P), 0)
    sp['SpringTube'] = dict(P=P, N=N, U=U, T=T, M=np.zeros(len(T), int), mats=[sh['mats'][0]])
    # the bore is dark inside: a disc across it, a little behind the plate
    face = -TUBE_DIR
    c = TUBE_OUT + HOLE_DEEP * TUBE_DIR
    P = np.r_[c[None], c + HOLE_R * ring]
    N = np.repeat(face[None], len(P), 0)
    T = wind(P, N, np.array([(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]))
    from PIL import Image
    from scipy.ndimage import uniform_filter
    g = np.asarray(Image.open(sorted(TEXDIR.glob('Spencer_low_def_new_uv_Gunmetal_BaseCo*'))[0]).convert('L')
                   .resize((128, 128)), float)
    y, x = np.unravel_index(np.argmin(uniform_filter(g, 5)), g.shape)
    U = np.repeat(np.array([[(x + 0.5) / 128, 1 - (y + 0.5) / 128]]), len(P), 0)
    sp['TubeHole'] = dict(P=P, N=N, U=U, T=T, M=np.zeros(len(T), int), mats=['Gunmetal'])


tube_parts()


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
surf_mover = {}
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
        g['mover'] += [('tube' if name in TUBE_PARTS else S_MOVING.get(name))] * len(used)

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
    surf_mover[mname] = mover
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

# ------------------------------------------------------------------ the butt-tube reload: frames nf ..
# The gun turns muzzle down about the left hand on the fore-end, so the butt comes up into view; the right
# hand twists the shutter and pulls the spring tube out, puts it aside, pushes the missing cartridges into
# the butt one by one, brings the tube back, pushes it home and twists it shut; the gun goes back to rest.
# Three animations, which PM_SpencerReload (bg_pmove.cpp) plays one after the other:
#   open   up to the first cartridge being in         WP_ANIM_RELOAD
#   round  one more cartridge, for each further one   WP_ANIM_SPECIAL2
#   close  from the last cartridge back to rest       WP_ANIM_SPECIAL
# Times are in frames from the start of each; time 0 is the last frame of the animation before, so the
# frames of an animation are its times 1 .. N. The hand that works at the butt is 1.1's left hand of the
# Winchester's loading, which holds a cartridge between thumb and fingers, mirrored: it changes places with
# the right arm out of view.
# A frame is 40 ms (bg_misc.cpp). Open: 0.4 s to raise the butt, 1 s to twist the tube loose, pull it out and
# put it aside, 1 s to fetch a handful of cartridges and push in the first. Round: 0.6 s; the hand stays at the
# hole and brings the next cartridge up from its palm. Close: 1.4 s. The hand stays below about 3 m/s.
N_OPEN, N_ROUND, N_CLOSE = 60, 15, 35
RELOAD0, NR = nf, N_OPEN + N_ROUND + N_CLOSE
PINCH = 81                                         # 1.1's Winchester frame with the cartridge in the fingers
CAP_AT = np.array([24.0, -8.0, -3.0])             # where the open butt comes to, in view (eye at 0, x ahead)
CAP_FACE = np.array([-0.45, -0.30, 0.84])          # the way it faces: up, toward the eye and a little right


def align(src, dst):
    v = np.cross(src, dst); c = src @ dst
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else rot(np.cross(src, [0.31, 0.53, 0.79]), math.pi)
    return rot(v, math.atan2(np.linalg.norm(v), c))


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def keyed(keys, f):
    """value at frame f between (frame, value) keys, eased in and out between neighbours"""
    if f <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            return v0 + (np.asarray(v1) - v0) * smooth((f - f0) / (f1 - f0))
    return keys[-1][1]


def flow(keys, f):
    """value at frame f on a curve through (frame, value) keys: it slows down only where the movement turns or
    rests, and runs through the other keys without a stop (monotone cubic, each axis on its own)"""
    T = np.array([k[0] for k in keys], float); V = np.array([k[1] for k in keys], float)
    f = np.clip(f, T[0], T[-1])
    h = np.diff(T); d = np.diff(V, axis=0) / h[:, None]
    m = np.zeros_like(V)                                   # speeds at the keys; 0 at both ends and at turns
    for k in range(1, len(T) - 1):
        w0, w1 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
        same = d[k - 1] * d[k] > 1e-12
        m[k, same] = (w0 + w1) / (w0 / d[k - 1, same] + w1 / d[k, same])
    k = min(int(np.searchsorted(T, f, 'right')) - 1, len(h) - 1)
    x = (f - T[k]) / h[k]
    return ((1 + 2 * x) * (1 - x) ** 2 * V[k] + x * (1 - x) ** 2 * h[k] * m[k]
            + x * x * (3 - 2 * x) * V[k + 1] + x * x * (x - 1) * h[k] * m[k + 1])


SF = {s_['name']: s_ for s_ in out_surf}
LA, RA = SF['Left_Arm']['xyz'][IDLE], SF['Right_Arm']['xyz'][IDLE]
cL = LA[LA @ a > (LA @ a).max() - 5].mean(0)               # the left hand, on the fore-end
o_b = to_view(bore_s)
piv = o_b + a * ((cL - o_b) @ a) - up * 1.5                # the fore-end's middle under the hand
h0 = RA[RA @ a > (RA @ a).max() - 5].mean(0)               # the right hand, on the wrist
cap_v = to_view(TUBE_OUT)
u_in = B @ TUBE_DIR; u_in /= np.linalg.norm(u_in); out_v = -u_in
Lpull = TUBE_LEN * scale + 1.0
o_d = CAP_FACE / np.linalg.norm(CAP_FACE)
R0 = align(out_v, o_d)
# turned about the butt's axis so the comb faces the eye
psi = max(np.linspace(-math.pi, math.pi, 360, endpoint=False), key=lambda x: -(rot(o_d, x) @ R0 @ up)[0])
R_load = rot(o_d, psi) @ R0
ax_load, ang_load = axis_angle(R_load)


def gun_pose(sgun):
    """the gun at rest (0) up to butt up (1)"""
    R = rot(ax_load, ang_load * sgun)
    return R, cap_v + (CAP_AT - cap_v) * sgun - R @ cap_v


R1, t1 = gun_pose(1.0)
cap_L, out_L = R1 @ cap_v + t1, R1 @ out_v
print('reload: butt cap at %s, its face toward the eye %.2f' % (np.round(cap_L, 1), out_L @ (-cap_L / np.linalg.norm(cap_L))))

# the loading hand: mirrored, turned so its cartridge points into the tube and its forearm comes from the
# player's right; H is the point between its fingertips
MIR = np.diag([1.0, -1.0, 1.0])
bw = WS['bulletCHRO']
b_p = bw['xyz'][PINCH].astype(float) @ MIR
c_p = b_p.mean(0)
e_p = np.linalg.svd(b_p - c_p)[2][0]
pr_p = (b_p - c_p) @ e_p
rad_p = np.linalg.norm((b_p - c_p) - pr_p[:, None] * e_p, axis=1)
if rad_p[pr_p > 0].mean() > rad_p[pr_p < 0].mean():      # the nose is the thin end
    e_p = -e_p
CART_HALF = np.ptp(pr_p) / 2
hand_p = WS['Left_Arm']['xyz'][PINCH].astype(float) @ MIR - c_p
hand_pn = WS['Left_Arm']['normal'][PINCH].astype(float) @ MIR
hand_tris = WS['Left_Arm']['tris'][:, [0, 2, 1]]
dist_p = np.linalg.norm(hand_p, axis=1)
fore = hand_p[dist_p > np.quantile(dist_p, 0.95)].mean(0)
SHOULDER = np.array([-6.0, -22.0, -20.0])
R_h0 = align(e_p, -out_L)
want = SHOULDER - cap_L
roll = max(np.linspace(-math.pi, math.pi, 720, endpoint=False), key=lambda x: rot(out_L, x) @ R_h0 @ fore @ want)
R_hand = rot(out_L, roll) @ R_h0
# lowered toward the shoulder: the hand tilts a little about the cartridge and the wrist bends the rest
HAND_TILT, WRIST_BEND = math.radians(14), math.radians(28)
hand_v, hand_vn = hand_p @ R_hand.T, hand_pn @ R_hand.T
fdir = R_hand @ fore / np.linalg.norm(fore)
low = np.cross(fdir, want); low /= np.linalg.norm(low)     # turns the forearm toward the shoulder
Rk = rot(low, HAND_TILT)
hand_v, hand_vn, fdir = hand_v @ Rk.T, hand_vn @ Rk.T, Rk @ fdir
along = hand_v @ fdir
for j, w_ in enumerate(smooth((along - 7.0) / 6.0)):
    Rk = rot(low, WRIST_BEND * w_)
    hand_v[j] = Rk @ (hand_v[j] - fdir * 9.0) + fdir * 9.0
    hand_vn[j] = Rk @ hand_vn[j]
# smooth normals over 1.1's seams: from this side its hard edge at the root of the thumb shows as a notch
_, weld = np.unique(hand_p.round(2), axis=0, return_inverse=True); weld = weld.ravel()
fn = np.cross(hand_v[hand_tris[:, 2]] - hand_v[hand_tris[:, 0]], hand_v[hand_tris[:, 1]] - hand_v[hand_tris[:, 0]])
if np.einsum('ij,ij->i', fn, hand_vn[hand_tris].mean(1)).sum() < 0:
    fn = -fn
acc = np.zeros((weld.max() + 1, 3))
for c_ in range(3):
    np.add.at(acc, weld[hand_tris[:, c_]], fn)
hand_vn = acc[weld] / np.maximum(np.linalg.norm(acc[weld], axis=1), 1e-9)[:, None]
print('loading hand: forearm toward', np.round(rot(low, WRIST_BEND) @ fdir, 2))

POUCH = np.array([17.0, -25.0, -17.0])                     # down to the right, out of view
Poff = np.array([8.0, -42.0, -42.0])                       # further, for the tube and the change of hands
Pside = np.array([15.0, -27.0, -22.0])                     # where it puts the tube aside
Hgrip = cap_L + out_L * 0.9                                # on the shutter's strip
Hpull = Hgrip + out_L * Lpull
CART_SHOW = 0.8                                            # held by its rear half, so the nose shows
Hover = cap_L + out_L * (CART_HALF + CART_SHOW + 0.6)                  # the cartridge's nose just over the hole
Hin = cap_L + out_L * 0.5                   # pushed in until the fingers reach the plate
Hvia = Hover + out_L * 2.5 + np.array([-1.0, -5.0, 0.0])   # in from above and the right, clear of the butt
Hback = Hover + out_L * 1.5                    # between two cartridges: straight back, still in line with the hole

def on_gun(sgun):
    """1.1's right hand on the wrist of the gun"""
    R, t = gun_pose(sgun)
    return R @ h0 + t


QT = math.pi / 2
gun_open, gun_close = [(0, 0.0), (11, 1.0)], [(25.5, 1.0), (35, 0.0)]
# per animation: gun (0 rest, 1 butt up), right (1.1's right arm), load (the point between the loading
# hand's fingertips), slide and twist of the tube, away (the times the pulled tube goes with the hand to
# or from its place out of view), cart (the times the cartridge is in the fingers), fall (when it goes
# down the tube), shown (the times the loading hand is there)
PHASES = [
    dict(n=N_OPEN, gun=gun_open, right=[(0, h0), (2, on_gun(keyed(gun_open, 2))), (9, Poff)],
         load=[(3, Pside), (11, Hgrip + out_L * 2), (12.5, Hgrip), (16, Hgrip), (26, Hpull), (35, Pside), (37, POUCH),
               (40, POUCH), (50, Hvia), (55, Hover), (60, Hin)],
         slide=[(16, 0.0), (26, Lpull)], twist=[(12.5, 0.0), (16, QT)], away=(26, 35), cart=(38, 60), fall=None,
         shown=(3, 99)),
    dict(n=N_ROUND, gun=[(0, 1.0)], right=[(0, Poff)],
         load=[(0, Hin), (1, Hin), (6, Hback), (8, Hback), (11.5, Hover), (15, Hin)],
         slide=[(0, Lpull)], twist=[(0, QT)], away=None, cart=(4, 15), fall=0, shown=(0, 99)),
    dict(n=N_CLOSE, gun=gun_close, right=[(27, Poff), (33.5, on_gun(keyed(gun_close, 33.5))), (35, h0)],
         load=[(0, Hin), (1, Hin), (4, Hvia), (8.5, Pside), (9, Pside), (16, Hpull), (24, Hgrip), (27, Hgrip),
               (33, Pside)],
         slide=[(16, Lpull), (24, 0.0)], twist=[(24, QT), (27, 0.0)], away=(9, 16), cart=None, fall=0,
         shown=(0, 33)),
]
CART_FALL = 2.0                                             # frames from the fingers down the tube


def tube_offset(ph, u):
    """where the pulled tube is (view space), relative to fully pulled on the axis"""
    if ph['away'] and ph['away'][0] <= u <= ph['away'][1]:
        return flow(ph['load'], u) - Hpull
    out = ph['n'] == N_ROUND or (u > ph['away'][1] if ph['n'] == N_OPEN else u < ph['away'][0])
    return Pside - Hpull if out else np.zeros(3)


# the cartridges: 1.1's, as the loading hand holds it
bi = np.arange(len(bw['xyz'][0]))                         # case and bullet: 1.1's two pieces
btris = bw['tris'][:, [0, 2, 1]]                          # mirrored with the hand
bst = bw['st']
cart_p = (b_p - c_p) @ R_hand.T - out_L * CART_SHOW; cart_pn = bw['normal'][PINCH].astype(float) @ MIR @ R_hand.T
bc = bw['xyz'][IDLE].astype(float).mean(0)


cart_xyz = np.empty((nf + NR, len(bi), 3)); cart_nrm = np.empty_like(cart_xyz)
park_c = bc                                                 # hidden: in the receiver, shrunk to a point
for f in range(nf):
    R, t = mot[f]
    cart_xyz[f] = R @ park_c + t; cart_nrm[f] = cart_pn[0]

lh_xyz = np.repeat(np.repeat(Poff[None, None], len(hand_p), 1), nf + NR, 0)      # hidden: a point out of view
new_frames = {k: (np.empty((NR,) + v['xyz'].shape[1:]), np.empty((NR,) + v['xyz'].shape[1:])) for k, v in SF.items()}
steps = [(ph, u) for ph in PHASES for u in range(1, ph['n'] + 1)]
for i, (ph, u) in enumerate(steps):
    Rg, tg = gun_pose(keyed(ph['gun'], u))
    H, HL = keyed(ph['right'], u), flow(ph['load'], u)
    slide, tw = keyed(ph['slide'], u), keyed(ph['twist'], u)
    if 0 < slide < Lpull:                                 # the tube goes with the hand that pulls it
        slide = (HL - Hgrip) @ out_L
    Rt = rot(u_in, tw)
    for name_, srf in SF.items():
        X0 = srf['xyz'][IDLE]; N0_ = srf['normal'][IDLE]
        if name_ == 'Right_Arm':
            X, Nn_ = X0 + (H - h0), N0_
        elif name_ == 'bulletCHRO':
            X, Nn_ = np.repeat((Rg @ park + tg)[None], len(X0), 0), N0_
        else:
            X, Nn_ = X0 @ Rg.T + tg, N0_ @ Rg.T
            mv = surf_mover.get(name_)
            if mv is not None:
                sel = mv == 'tube'
                if sel.any():
                    L = (X0[sel] - cap_v) @ Rt.T + cap_v + out_v * slide
                    X[sel] = L @ Rg.T + tg + tube_offset(ph, u)
                    Nn_[sel] = N0_[sel] @ Rt.T @ Rg.T
        new_frames[name_][0][i], new_frames[name_][1][i] = X, Nn_
    # the loading hand, shrunk to a point out of view while 1.1's right arm is there
    if ph['shown'][0] <= u <= ph['shown'][1]:
        lh_xyz[nf + i] = hand_v + HL
    # the cartridge: in the fingers until pushed in, then down the tube; hidden, shrunk to a point: in the
    # tube, or out of view where the hand takes the next one
    cart_nrm[nf + i] = cart_pn
    if ph['cart'] and ph['cart'][0] <= u <= ph['cart'][1]:
        cart_xyz[nf + i] = cart_p + HL
        if ph['n'] == N_ROUND:                             # it slides out of the palm to the fingertips
            cart_xyz[nf + i] += out_L * 2 * CART_HALF * (1 - smooth((u - ph['cart'][0]) / 5.0))
    elif ph['fall'] is not None and u - ph['fall'] <= CART_FALL + 1:
        cart_xyz[nf + i] = cart_p + Hin - out_L * 5.0 * min((u - ph['fall']) / CART_FALL, 1.0)
    elif ph['fall'] is not None and u - ph['fall'] <= CART_FALL + 2:
        cart_xyz[nf + i] = cap_L - out_L * 5
    else:
        cart_xyz[nf + i] = POUCH if ph['n'] != N_CLOSE else Rg @ (cap_v - out_v * 5) + tg

for name_, srf in SF.items():
    srf['xyz'] = np.concatenate([srf['xyz'], new_frames[name_][0]])
    srf['normal'] = np.concatenate([srf['normal'], new_frames[name_][1]])
out_surf.append(dict(name='Cartridge', shaders=bw['shaders'],
                     tris=btris.astype(np.int32), st=bst, xyz=cart_xyz, normal=cart_nrm))
out_surf.append(dict(name='Loading_Arm', shaders=WS['Left_Arm']['shaders'], tris=hand_tris.astype(np.int32),
                     st=WS['Left_Arm']['st'], xyz=lh_xyz, normal=np.repeat(hand_vn[None], nf + NR, 0)))
for ph, u in steps:
    Rg, tg = gun_pose(keyed(ph['gun'], u))
    new_tags.append([(nm, Rg @ org + tg, ax @ Rg.T) for nm, org, ax in new_tags[IDLE]])
NF = nf + NR
for nm, ph in zip(('open', 'round', 'close'), PHASES):    # the loading hand's speed, view units per second
    V = np.array([flow(ph['load'], u) for u in np.arange(max(ph['shown'][0], 0), min(ph['n'], ph['shown'][1]) + .01, 0.25)])
    sp = np.linalg.norm(np.diff(V, axis=0), axis=1) / 0.010
    inview = np.linalg.norm(V[1:] - cap_L, axis=1) < 22
    print(f'  {nm}: hand up to {sp[inview].max():.0f} near the butt, {sp.max():.0f} anywhere')
print(f'reload: open {RELOAD0}+{N_OPEN}, round {RELOAD0 + N_OPEN}+{N_ROUND}, close {RELOAD0 + N_OPEN + N_ROUND}+{N_CLOSE}')

p = write_md3(OUT / 'v_spencer.md3', 'v_spencer', NF,
              frames_raw(str(WI / 'v_winchester66.md3')) + frames_from_scratch(NR, 'reload'), new_tags, out_surf)
print(f'v_spencer.md3: {NF} frames, {len(p)} surfaces, {(OUT / "v_spencer.md3").stat().st_size / 1e6:.1f} MB')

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
