"""The hit cylinders that the server reads stay on the skeletal players that the cgame draws.

Needs the IQM parts and hit files that tools/skeletal/build-players.sh writes into the dpkdir."""
import os, sys
import numpy as np
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools", "skeletal"))
import checkiqm, hitfile, rig

MODELS = os.path.join(REPO, "pkg", "smokinguns", "sgpx_src.dpkdir", "models", "wq3_players")
CHARACTERS = ["wq_male1", "wq_female1", "wq_male2", "wq_male3"]
REST = {"lower": 542, "upper": 519}


def skinned(path, segments):
    """Vertices of an IQM in every frame, and how much each vertex hangs on each of segments, through
    its joints or the joints they hang on (vertices, segments)."""
    q = checkiqm.read(path)
    bind = checkiqm.absolute(np.array([list(j[2:5]) + list(j[5:9]) + [j[9]] for j in q["joints"]]), q["parent"])
    skin = checkiqm.absolute(q["poses"], q["parent"]) @ np.linalg.inv(bind)
    pos = np.concatenate([q["arrays"][0], np.ones((len(q["arrays"][0]), 1))], 1)
    idx, wt = q["arrays"][4].astype(int), q["arrays"][5] / 255.0
    verts = sum(wt[None, :, c, None] * np.einsum("fvij,vj->fvi", skin[:, idx[:, c]], pos)[..., :3] for c in range(4))
    seg = []
    for j in range(len(q["names"])):
        while j >= 0 and q["names"][j] not in segments:
            j = q["parent"][j]
        seg.append(q["names"][j] if j >= 0 else None)
    segments = sorted(segments)
    share = np.zeros((len(pos), len(segments)))
    for c in range(4):
        for k, s in enumerate(segments):
            share[:, k] += wt[:, c] * (np.array(seg)[idx[:, c]] == s)
    return verts, {s: share[:, k] for k, s in enumerate(segments)}


def axis_distance(p, a, b):
    d = b - a
    t = np.clip(((p - a) * d).sum(-1) / (d * d).sum(-1), 0, 1)
    return np.linalg.norm(p - (a + t[..., None] * d), axis=-1)


@pytest.mark.parametrize("character", CHARACTERS)
@pytest.mark.parametrize("part", ["lower", "upper"])
def test_hit_cylinders_stay_on_the_body(character, part):
    iqm, hit = os.path.join(MODELS, character, part + ".iqm"), os.path.join(MODELS, part + ".hit")
    if not (os.path.exists(iqm) and os.path.exists(hit)):
        pytest.skip("run tools/skeletal/build-players.sh first")
    h = hitfile.read(hit, part)
    segment = {name: name[len(rig.HIT_PREFIX[part]):] for name in h["meshes"]}
    verts, share = skinned(iqm, set(segment.values()))
    assert len(verts) == rig.OFS + h["frames"]
    for name, m in h["meshes"].items():
        on = share[segment[name]] >= 0.5 * share[segment[name]].max()   # some segments carry little skin
        assert on.sum() > 0, name
        p = verts[rig.OFS:, on]
        a = m["origin"][:, None]
        dist = axis_distance(p, a, a + m["normal"][:, None] * m["length"]).mean(1)
        drift = dist - dist[REST[part] - rig.OFS]
        assert drift.max() < 1.5, f"{name} leaves the body of {character} in frame {rig.OFS + drift.argmax()} by {drift.max():.1f} units"
