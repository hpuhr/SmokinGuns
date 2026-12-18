"""Build the Van Cleef Special: the Colt Peacemaker with a 12-inch barrel and a skeleton shoulder
stock, held where the Peacemaker is held in first person.

    python vancleef_build.py SRC STOCK_BLEND PKG [HDPKG]

SRC: 1.1's files, unzipped from sg_pak0.pk3 (models/weapons2/peacemaker/...). STOCK_BLEND: the
Buntline mock-up with its object 'stock' and the SAA grip 'handle_low' (Blender file). PKG: the
package directory to write into (pkg/smokinguns/sgpx_src.dpkdir). HDPKG: the HD weapons package
(build/hdpkg/smokinguns/sghdweap_src.dpkdir); if given, its Peacemaker view models (the gun from
tools/hdweapons/sf_build.py on 1.1's animation) become HDPKG's Van Cleef view models too, so that with the
HD packages loaded the Van Cleef looks like the Peacemaker. Run with Blender's Python (bpy).

Writes, all new files:
  models/weapons2/vancleef/v_vancleef.md3     first person, right hand (and the single gun)
  models/weapons2/vancleef/v_vancleef_l.md3   first person, left hand of a pair (1.1's left model: the
                                              same gun turned inside out, which the game mirrors)
  models/weapons2/vancleef/e_vancleef.md3     third person and pickup
  models/weapons2/vancleef/vancleef.tga       1.1's Peacemaker texture plus a nickel and a blued patch
                                              for the stock

Every frame of 1.1's animation is kept. In each frame the gun's own rigid motion is found, and:
- the barrel's front (everything past its empty middle) moves 4.5 inches forward: 7.5 to 12 inches;
- the stock follows the gun's frame (fitted to 1.1's grip, which differs from the SAA's it was made on);
- in the fire and alternative fire animations, the gun, hands and stock make only RECOIL of 1.1's
  motion away from rest;
- the draw and the put-away raise the gun from below instead of 1.1's twirl.
At rest the gun is exactly where the Peacemaker is, like every pistol (the stock stays below the view).
"""
import math, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nw_common import (md3, kabsch, robust_kabsch, partial, rot, gun_axes, read_tags, frames_raw,  # noqa: E402
                       write_md3, mesh_corners, similarity)

SRC, BLEND, PKG = (Path(p) for p in sys.argv[1:4])
HDPKG = Path(sys.argv[4]) if len(sys.argv) > 4 else None
PM = SRC / 'models/weapons2/peacemaker'
OUT = PKG / 'models/weapons2/vancleef'
SHADER = 'models/weapons2/vancleef/vancleef'

IDLE = 130                          # rest frame of 1.1's Peacemaker (idle animation 118-155)
FIRE = [range(43, 69), range(156, 177)]   # fire and alternative fire (fanning)
RECOIL = 0.25                       # share of 1.1's recoil kept
CHANGE = range(0, 37)               # draw: 1.1 twirls the gun; a stocked gun is raised from below instead
DROP = range(177, 187)              # put away (also the other gun of a pair while one reloads): the draw
                                    # backwards, so both start and end out of sight
SAA_LEN = 0.334                     # length of the SAA model the stock was made on (7.5" barrel), m
EXTRA = 4.5 * 0.0254                # 12" barrel instead of 7.5", m

# ------------------------------------------------------------------ the 1.1 gun at rest
right = md3.read(str(PM / 'v_peacemaker.md3'))
S = {s['name']: s for s in right['surfaces']}
G = S['Peacemaker']['xyz'].astype(float)                  # (F, V, 3)
Gi = G[IDLE]
a, up, n = gun_axes(Gi)
ca, cu = Gi @ a, Gi @ up
low = cu < cu.min() + 1.0
butt = Gi[low][np.argmin(ca[low])]                        # rear corner of the grip's butt
units = (ca.max() - ca.min()) / SAA_LEN                   # view-model units per metre
cut = ca.min() + 17.0               # the barrel's empty middle (no vertices from 14 to 21 along it)
grow = EXTRA * units
stretch = ca > cut                                        # barrel front, front sight, ejector head
# the bore: 1.1's barrel and ejector housing are tubes with vertices only at their ends, so their long
# edges across the empty middle run along the bore. It lies 10 degrees off the gun's long axis a (the grip
# tilts a), so the barrel must grow along the bore, not along a, or it bends at the cut.
_E = np.r_[S['Peacemaker']['tris'][:, [0, 1]], S['Peacemaker']['tris'][:, [1, 2]], S['Peacemaker']['tris'][:, [2, 0]]]
_long = (ca[_E].min(1) < ca.min() + 14.5) & (ca[_E].max(1) > ca.min() + 21)
_D = Gi[_E[_long, 1]] - Gi[_E[_long, 0]]
_D *= np.sign(_D @ a)[:, None]
bore = (_D / np.linalg.norm(_D, axis=1)[:, None]).mean(0)
bore /= np.linalg.norm(bore)
bore_pts = Gi[np.unique(_E[_long])]                       # both ends of the barrel and ejector housing
grip_part = (ca < ca.min() + 6) & (cu < cu.min() + 6)     # the grip's lower rear
print(f'view units per metre {units:.1f}; barrel grows {grow:.2f} units')

# ------------------------------------------------------------------ the stock, in the rest gun's frame
import bpy  # noqa: E402
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(BLEND)) as (src, dst):
    dst.objects = ['stock', 'handle_low']
stock_obj, handle = dst.objects
H = np.array([handle.matrix_world @ v.co for v in handle.data.vertices])
hl = H[:, 2] < H[:, 2].min() + 0.004
saa_butt = H[hl][np.argmin(H[hl][:, 1])]
B = np.c_[n, a, up]                                       # SAA x, y, z (m) -> view n, a, up
S0 = np.eye(4); S0[:3, :3] = B * units; S0[:3, 3] = butt - B @ saa_butt * units
SP, SN, _, ST, SM = mesh_corners(stock_obj, S0 @ np.array(stock_obj.matrix_world))


def surface_points(points, tris, k):
    out = []
    for i in range(k + 1):
        for j in range(k + 1 - i):
            u, v = i / k, j / k
            out.append(points[tris[:, 0]] * (1 - u - v) + points[tris[:, 1]] * u + points[tris[:, 2]] * v)
    return np.concatenate(out)


# The stock's heel cap is shaped for the SAA grip; 1.1's grip is thinner and slants at the bottom.
# Pair every point of the SAA grip's lower surface with the nearest point of 1.1's grip and move stock
# points near the grip by the smoothed offset of their pairs; the bars further back fade out of it.
gt = S['Peacemaker']['tris']
g11 = surface_points(Gi, gt[np.all(grip_part[gt], axis=1)], 6)
hm_tris = np.array([p.vertices[:3] for p in handle.data.polygons])
gsaa = surface_points(np.c_[H, np.ones(len(H))] @ S0.T[:, :3], hm_tris, 3)
gsaa = gsaa[(gsaa - butt) @ up < 4.5]
_, j = cKDTree(g11).query(gsaa)
off = g11[j] - gsaa
kd = cKDTree(gsaa)
dist, _ = kd.query(SP)
_, nb = kd.query(SP, k=24)
w = np.clip(1 - (dist - 0.6) / 2.5, 0, 1)[:, None]
SP = SP + w * off[nb].mean(1)
print(f'stock: {len(SP)} vertices, {len(ST)} triangles; moved onto 1.1 grip by up to '
      f'{np.linalg.norm(w * off[nb].mean(1), axis=1).max():.2f} units')

# ------------------------------------------------------------------ texture: 1.1's plus two patches
from PIL import Image  # noqa: E402
tex = Image.open(PM / 'peacem.tga').convert('RGB')
T = np.array(tex)
TW, TH = tex.size
used = np.zeros((TH, TW), bool)                            # texels any 1.1 triangle covers
from PIL import ImageDraw  # noqa: E402
mask = Image.new('L', (TW, TH), 0); md = ImageDraw.Draw(mask)
for s in right['surfaces']:
    if s['shaders'][0].lower().replace('\\', '/').endswith('peacemaker/peacem.tga'):
        for t in s['tris']:
            md.polygon([tuple(s['st'][v] * (TW, TH)) for v in t], fill=255, outline=255)
used = np.array(mask) > 0
free = (~used) & (T.max(2) < 16)
# the largest free rectangle at least PW x PH (scan; the texture is small)
PW, PH = 14, 40
best = None
for y in range(0, TH - PH - 2):
    for x in range(0, TW - PW - 2):
        if free[y:y + PH + 2, x:x + PW + 2].all():
            best = (x + 1, y + 1); break
    if best: break
assert best, 'no free room in the texture for the stock patch'
px, py = best
# nickel: a narrow column of 1.1's barrel strip (bright and dark bands across it, like a polished rod)
strip = T[int(0.06 * TH):int(0.84 * TH), int(0.815 * TW):int(0.815 * TW) + 10]
nickel = np.array(Image.fromarray(strip).resize((PW - 4, PH)))
T[py:py + PH, px:px + PW - 4] = nickel
T[py:py + 6, px + PW - 4:px + PW] = (34, 36, 44)           # blued
OUT.mkdir(parents=True, exist_ok=True)
Image.fromarray(T).save(OUT / 'vancleef.tga')
print(f'texture: stock patch at texels {px},{py} ({PW}x{PH})')

# stock UVs: nickel faces take a place across the patch by their normal (lit side bright), and one
# along it by their place along the stock; blued faces sit in the blued block
along = (SP - butt) @ a
along = (along - along.min()) / (along.max() - along.min())
uv = np.zeros((len(SP), 2))
uv[:, 0] = (px + 1 + (PW - 6) * (0.5 + 0.5 * (SN @ up))) / TW
uv[:, 1] = (py + 1 + (PH - 2) * along) / TH
blued_v = np.unique(ST[SM == 1])
uv[blued_v] = ((px + PW - 2) / TW, (py + 3) / TH)


# ------------------------------------------------------------------ per-frame motion
def gun_motion(Gall):
    """rigid motion of the gun's frame in every frame, from the rest frame"""
    return [robust_kabsch(Gall[IDLE], Gall[f]) for f in range(len(Gall))]


fire_frames = set(f for r in FIRE for f in r)
alt_frames = set(FIRE[1])                                 # fanning: the left hand works the hammer
pivot = Gi[grip_part].mean(0)


def draw_motion(f):
    """draw and put away: from out of sight below, tipped muzzle down, eased into the rest pose"""
    if f in CHANGE:
        s = (f - CHANGE[0]) / (len(CHANGE) - 1)
    else:
        s = 1 - (f - DROP[0]) / (len(DROP) - 1)
    s = s * s * (3 - 2 * s)
    Rd = rot(n, math.radians(65) * (1 - s))              # muzzle down
    return Rd, pivot - Rd @ pivot - (1 - s) * np.array([12.0, 0, 40.0])


def final_motion(R, t, f):
    """the motion the gun makes in frame f in the new model (recoil cut in the fire animations)"""
    if f in CHANGE or f in DROP:
        return draw_motion(f)
    return partial(R, t, RECOIL, pivot) if f in fire_frames else (R, t)


RF, tF = np.eye(3), np.zeros(3)                             # at rest exactly where the Peacemaker is


def build(src_path, out_path, motion_path, left):
    """src_path: the Peacemaker view model to build on (1.1's or the HD one); motion_path: 1.1's model
    of the same hand, whose gun gives the motion (the HD gun moves with 1.1's frame); left: the left
    model of a pair, stored inside out"""
    m = md3.read(str(src_path))
    nf = m['frames']
    Gall = {s['name']: s for s in md3.read(str(motion_path))['surfaces']}['Peacemaker']['xyz'].astype(float)
    assert len(Gall) == nf, 'the model and 1.1 differ in frames'
    mot = gun_motion(Gall)
    out = []
    for s in m['surfaces']:
        X = s['xyz'].astype(float); Nn = s['normal'].astype(float)
        Xo, No = np.empty_like(X), np.empty_like(Nn)
        for f in range(nf):
            R, t = mot[f]
            L = (X[f] - t) @ R                               # back into the rest gun's place
            Ln = Nn[f] @ R
            if (f in CHANGE or f in DROP) and s['name'] != 'Left_Arm':
                L = X[IDLE].copy(); Ln = Nn[IDLE].copy()     # the rest pose, raised (draw_motion)
            if s['name'].startswith('Peacemaker'):
                L[(X[IDLE] @ a) > cut] += grow * bore
            R2, t2 = final_motion(R, t, f)
            if s['name'] == 'Left_Arm' and f in fire_frames and f not in alt_frames:
                R2, t2 = R, t                                # it waits out of sight: not part of the shot
            W = L @ R2.T + t2
            Xo[f] = W @ RF.T + tF
            No[f] = Ln @ R2.T @ RF.T
            if s['name'] == 'Left_Arm':
                # the left hand takes the new pose only while it is at the gun (reload, fanning); away
                # from it, it waits out of sight where 1.1 keeps it, and between the two it blends
                d = cKDTree(Gall[f]).query(X[f])[0].min()
                wgt = float(np.clip((12.0 - d) / 9.0, 0, 1))
                Xo[f] = wgt * Xo[f] + (1 - wgt) * (X[f] @ RF.T + tF)
                No[f] = wgt * No[f] + (1 - wgt) * Nn[f] @ RF.T
        shader = SHADER if s['name'] == 'Peacemaker' and s['shaders'][0].lower().endswith('peacem.tga') \
            else s['shaders'][0]
        out.append(dict(name=s['name'], shaders=[shader], tris=s['tris'], st=s['st'], xyz=Xo, normal=No))
    # the stock
    Xs, Ns = np.empty((nf, len(SP), 3)), np.empty((nf, len(SP), 3))
    for f in range(nf):
        R2, t2 = final_motion(*mot[f], f)
        Xs[f] = (SP @ R2.T + t2) @ RF.T + tF
        Ns[f] = SN @ R2.T @ RF.T
    if left:                                                 # inside out, like the left gun
        out.append(dict(name='Stock', shaders=[SHADER], tris=ST[:, ::-1], st=uv, xyz=Xs, normal=-Ns))
    else:
        out.append(dict(name='Stock', shaders=[SHADER], tris=ST, st=uv, xyz=Xs, normal=Ns))
    # tag_flash at the new muzzle
    tags = read_tags(str(src_path))
    new_tags = []
    for f in range(nf):
        R, t = mot[f]; R2, t2 = final_motion(R, t, f)
        row = []
        for (name, org, ax), (_, org_i, ax_i) in zip(tags[f], tags[IDLE]):
            if f in CHANGE or f in DROP:
                org, ax, R, t = org_i, ax_i, np.eye(3), np.zeros(3)
            L = (org - t) @ R + grow * bore
            Lax = ax @ R
            row.append((name, (L @ R2.T + t2) @ RF.T + tF, Lax @ R2.T @ RF.T))
        new_tags.append(row)
    parts = write_md3(out_path, out_path.stem, nf, frames_raw(str(src_path)), new_tags, out)
    print(f'{out_path.name}: {nf} frames, {len(parts)} surfaces, {out_path.stat().st_size / 1e6:.1f} MB')


for hand in ('', '_l'):
    build(PM / f'v_peacemaker{hand}.md3', OUT / f'v_vancleef{hand}.md3', PM / f'v_peacemaker{hand}.md3', hand == '_l')
    if HDPKG:
        HDOUT = HDPKG / 'models/weapons2/vancleef'
        HDOUT.mkdir(parents=True, exist_ok=True)
        build(HDPKG / f'models/weapons2/peacemaker/v_peacemaker{hand}.md3', HDOUT / f'v_vancleef{hand}.md3',
              PM / f'v_peacemaker{hand}.md3', hand == '_l')

# ------------------------------------------------------------------ third person: e_peacemaker
e = md3.read(str(PM / 'e_peacemaker.md3'))
es = e['surfaces'][0]
E = es['xyz'][0].astype(float)
assert len(E) == len(Gi), 'e_peacemaker no longer matches the view model vertex for vertex'
sc, Re, te = similarity(Gi, E)
err = np.linalg.norm(sc * Gi @ Re.T + te - E, axis=1)
print(f'e_peacemaker = view model x {sc:.4f}, fit error mean {err.mean():.3f} max {err.max():.3f}')
ae = Re @ bore
E2 = E.copy(); E2[stretch] += sc * grow * ae
Es = sc * SP @ Re.T + te
etags = read_tags(str(PM / 'e_peacemaker.md3'))
etags = [[(nm, org + sc * grow * ae, ax) for nm, org, ax in row] for row in etags]
eout = [dict(name='Peacemaker', shaders=[SHADER], tris=es['tris'], st=es['st'],
             xyz=E2[None], normal=es['normal'][:1].astype(float)),
        dict(name='Stock', shaders=[SHADER], tris=ST, st=uv, xyz=Es[None], normal=(SN @ Re.T)[None])]
write_md3(OUT / 'e_vancleef.md3', 'e_vancleef', 1, frames_raw(str(PM / 'e_peacemaker.md3')), etags, eout)
print('e_vancleef.md3 written')
