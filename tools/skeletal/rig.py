"""A skeleton with named joints for a body part of a 1.1 player model.

The hit cylinders of 1.1 (models/wq3_players/lower.hit and upper.hit) move with the bones of the biped
the animations were made with: the cylinders of thigh and shin meet at the knee in every frame. So each
cylinder gives one segment of the skeleton its place and axis. The twist about the axis comes from the
Dem Bones bone that carries the cylinder best. The hit files have no frames for the deaths (below
HIT_DEATHANIM_OFFSET), so there the segments are fitted to the vertices of the MD3 frames. Joints
between segments sit where the two segments move least apart. Tags hang on the segment they move with,
and a few Dem Bones bones hang on segments as helpers, for the belt and the hem, which no segment
carries.

Every joint has a bind matrix (its place in the rest frame) and a pose matrix in each frame, both in
model space; pose @ inverse(bind) moves the rest vertices into the frame. Segments and helpers bind with
the axes of model space, so a new animation needs only the rotations of the joints.
"""
import numpy as np
from scipy.optimize import least_squares, nnls
from scipy.spatial.transform import Rotation

OFS = 437   # HIT_DEATHANIM_OFFSET: frame f of a hit file is frame OFS + f of the MD3
SEGMENTS = {
	'lower': [('pelvis', None),
		('upper_leg_l', 'pelvis'), ('lower_leg_l', 'upper_leg_l'), ('foot_l', 'lower_leg_l'),
		('upper_leg_r', 'pelvis'), ('lower_leg_r', 'upper_leg_r'), ('foot_r', 'lower_leg_r')],
	'upper': [('stomach', None), ('chest', 'stomach'), ('neck', 'chest'),
		('shoulder_l', 'chest'), ('upper_arm_l', 'shoulder_l'), ('lower_arm_l', 'upper_arm_l'), ('hand_l', 'lower_arm_l'),
		('shoulder_r', 'chest'), ('upper_arm_r', 'shoulder_r'), ('lower_arm_r', 'upper_arm_r'), ('hand_r', 'lower_arm_r')],
}
HIT_PREFIX = {'lower': 'hit_l_', 'upper': 'hit_u_'}
HELPERS = {'lower': 4, 'upper': 6}
MAX_WEIGHTS = 4


def mat(R, t):
	m = np.zeros(R.shape[:-2] + (4, 4))
	m[..., :3, :3] = R
	m[..., :3, 3] = t
	m[..., 3, 3] = 1
	return m


def apply(m, p):
	return np.einsum('...ij,...j->...i', m[..., :3, :3], p) + m[..., :3, 3]


def carried(m, pts):
	"""The point q of the frame of m (frames, 4, 4) that best follows pts (frames, 3), and how far it misses."""
	q, *_ = np.linalg.lstsq(m[:, :3, :3].reshape(-1, 3), (pts - m[:, :3, 3]).reshape(-1), rcond=None)
	return q, np.linalg.norm(apply(m, q) - pts, axis=1)


def segment_poses(hit, part, rest, bones, frames):
	"""Pose of each segment in the frames with hit data: origin and x axis from the hit cylinder, twist
	from the Dem Bones bone (bones: frames, bones, 4, 4, rest space to frame) that carries it best."""
	poses = {}
	for name, _ in SEGMENTS[part]:
		z = hit['meshes'][HIT_PREFIX[part] + name]
		o, a = z['origin'], z['normal']
		e = o + a * z['length']
		b = min(range(bones.shape[1]),
			key=lambda j: carried(bones[frames, j], o)[1].mean() + carried(bones[frames, j], e)[1].mean())
		ar = a[rest - OFS]
		r0 = np.cross(ar, [0, 0, 1] if abs(ar[2]) < 0.9 else [1, 0, 0])
		r = np.einsum('fij,j->fi', bones[frames, b, :3, :3] @ np.linalg.inv(bones[rest, b, :3, :3]), r0)
		r -= a * (a * r).sum(1, keepdims=True)
		r /= np.linalg.norm(r, axis=1, keepdims=True)
		F = np.stack([a, r, np.cross(a, r)], -1)
		poses[name] = (F @ F[rest - OFS].T, b)    # rotation from the rest frame
	return poses


def joint_centre(Ra, ta, Rb, tb):
	"""The point that the rigid motions a and b (rest space to frame) move most alike."""
	p, *_ = np.linalg.lstsq((Ra - Rb).reshape(-1, 3), (tb - ta).reshape(-1), rcond=None)
	return p, np.linalg.norm(np.einsum('fij,j->fi', Ra - Rb, p) + ta - tb, axis=1)


def fit_weights(rest_verts, verts, skin, k=MAX_WEIGHTS):
	"""Skin weights, at most k a vertex and summing to 1, that best give verts (frames, n, 3) from
	rest_verts with the skin matrices (frames, joints, 4, 4)."""
	P = np.einsum('fjab,nb->nfja', skin[..., :3, :3], rest_verts) + skin[None, ..., :3, 3]   # n, F, J, 3
	nj = skin.shape[1]
	W = np.zeros((len(rest_verts), nj))
	lam = 100.0
	for v in range(len(rest_verts)):
		A = np.vstack([P[v].transpose(0, 2, 1).reshape(-1, nj), lam * np.ones(nj)])
		b = np.append(verts[:, v].reshape(-1), lam)
		w, _ = nnls(A, b)
		keep = np.argsort(-w)[:k]
		w2, _ = nnls(A[:, keep], b)
		W[v, keep] = w2 / w2.sum()
	err = np.linalg.norm(np.einsum('nfja,nj->fna', P, W) - verts, axis=-1)
	return W, err


def rms(e):
	return float(np.sqrt((e ** 2).mean()))


class Rig:
	"""part, names, parent (index or -1), kind ('segment', 'tag' or 'helper'), bind (J, 4, 4),
	pose (frames, J, 4, 4), weights (welded vertices, J), and hit: the ends of the hit cylinder of each
	segment, in the frame of the segment."""

	def __init__(self):
		self.names, self.parent, self.kind, self.bind = [], [], [], []

	def add(self, name, parent, kind, bind):
		self.names.append(name)
		self.parent.append(-1 if parent is None else self.names.index(parent))
		self.kind.append(kind)
		self.bind.append(bind)

	def skin(self):
		return self.pose @ np.linalg.inv(np.array(self.bind))

	def local(self):
		"""Pose of each joint relative to its parent, in every frame."""
		loc = self.pose.copy()
		for j, p in enumerate(self.parent):
			if p >= 0:
				loc[:, j] = np.linalg.inv(self.pose[:, p]) @ self.pose[:, j]
		return loc


def tag_matrix(tag):
	"""Model space matrix of an MD3 tag (frames, 4, 3), with the joint axes that Daemon's RE_LerpTagET reads
	as the tag axes 0, 1, 2 in its axes 2, 0, 1. Some tags have scaled axes, but engines normalize them."""
	axes = tag[:, 1:4].astype(np.float64)
	axes /= np.linalg.norm(axes, axis=2, keepdims=True)
	return mat(np.stack([axes[:, 1], axes[:, 2], axes[:, 0]], -1), tag[:, 0])


def best_parent(rig, pose, segs, frames):
	"""The segment that a joint with these poses in frames (frames, 4, 4) moves with most rigidly."""
	def spread(s):
		loc = np.linalg.inv(rig.pose[frames, rig.names.index(s)]) @ pose
		return np.linalg.norm(loc[:, :3, 3] - loc[:, :3, 3].mean(0), axis=1).mean() + \
			5 * np.linalg.norm(loc[:, :3, :3] - loc[:, :3, :3].mean(0), axis=(1, 2)).mean()
	return min(segs, key=spread)


def build(part, model, weld_first, hit, bones, rest, log=print):
	"""model: md3.read of the part; weld_first: one MD3 vertex of each welded vertex (prep.weld);
	hit: hitfile.read of the part; bones: Dem Bones transforms (frames, bones, 3, 4)."""
	xyz = model['surfaces'][0]['xyz'].astype(np.float64)[:, weld_first]       # frames, welded, 3
	nf = model['nframes']
	vrest = xyz[rest]
	B = np.zeros((nf, bones.shape[1], 4, 4))
	B[:, :, :3, :] = bones
	B[:, :, 3, 3] = 1
	hf = np.arange(OFS, nf)
	segs = [s for s, _ in SEGMENTS[part]]
	prefix = HIT_PREFIX[part]

	# Segments: poses and joint centres from the frames with hit data.
	rot = segment_poses(hit, part, rest, B, hf)
	rig = Rig()
	rig.part = part
	motion, centre = {}, {}
	for s, p in SEGMENTS[part]:
		z = hit['meshes'][prefix + s]
		R = rot[s][0]
		motion[s] = (R, z['origin'] - np.einsum('fij,j->fi', R, z['origin'][rest - OFS]))
		if p is None:
			centre[s] = z['origin'][rest - OFS]
		else:
			centre[s], gap = joint_centre(*motion[p], *motion[s])
			log(f'  joint {p}-{s}: the segments part by {gap.mean():.2f} on average, at most {gap.max():.2f}')
		rig.add(s, p, 'segment', mat(np.eye(3), centre[s]))
	rig.pose = np.tile(np.eye(4), (nf, len(segs), 1, 1))
	for j, s in enumerate(segs):
		R, t = motion[s]
		rig.pose[hf, j] = mat(R, np.einsum('fij,j->fi', R, centre[s]) + t)

	# Tags hang on the segment they move with; their poses are the tags of the MD3.
	extra = []
	for t in model['tagnames']:
		pose = tag_matrix(model['tags'][t])
		extra.append((t, best_parent(rig, pose[hf], segs, hf), 'tag', pose[rest], pose))

	# Helpers: the Dem Bones bones that most improve the skin of the frames with hit data. Each binds
	# where it moves most like the segment it hangs on.
	def helper(j):
		parent = best_parent(rig, B[hf, j], segs, hf)
		c, _ = joint_centre(*motion[parent], B[hf, j, :3, :3], B[hf, j, :3, 3])
		return (f'helper{j:02d}', parent, 'helper', mat(np.eye(3), c), B[:, j] @ mat(np.eye(3), c))

	def skin_error(more):
		poses = np.concatenate([rig.pose[hf]] + [e[4][hf, None] for e in more], 1)
		binds = np.array(rig.bind + [e[3] for e in more])
		return rms(fit_weights(vrest, xyz[hf], poses @ np.linalg.inv(binds))[1])
	cand = [helper(j) for j in range(bones.shape[1])]
	for _ in range(HELPERS[part]):
		e, h = min((skin_error(extra + [h]), h) for h in cand if h[0] not in [x[0] for x in extra])
		extra.append(h)
		log(f'  {h[0]} on {h[1]}: skin rmse of the frames with hit data {e:.3f}')

	for name, parent, kind, bind, pose in extra:
		rig.add(name, parent, kind, bind)
	rig.pose = np.concatenate([rig.pose] + [e[4][:, None] for e in extra], 1)

	# Death frames: start each segment at its Dem Bones bone, and fit the segments to the vertices with the
	# joints held together; then the weights again with all frames.
	dead = np.arange(0, OFS)
	for j, s in enumerate(segs):
		rig.pose[dead, j] = B[dead, rot[s][1]] @ mat(np.eye(3), centre[s])
	W, err = fit_weights(vrest, xyz[hf], rig.skin()[hf])
	for _ in range(2):
		solve_segments(rig, len(segs), W, vrest, xyz, dead)
		W, err = fit_weights(vrest, xyz, rig.skin())
		log(f'  skin of all frames: rmse {rms(err):.3f}, max {err.max():.2f}; '
			f'death frames rmse {rms(err[dead]):.3f}, others {rms(err[hf]):.3f}')
	rig.weights = W

	# Hit cylinders: their two ends in the frame of their segment.
	rig.hit = {}
	for s in segs:
		z = hit['meshes'][prefix + s]
		j = rig.names.index(s)
		ends = [carried(rig.pose[hf, j], x) for x in (z['origin'], z['origin'] + z['normal'] * z['length'])]
		rig.hit[s] = [q for q, _ in ends]
		log(f'  hit_{s}: ends follow the 1.1 cylinder to {max(d.max() for _, d in ends):.3f}')
	return rig


def solve_segments(rig, ns, W, vrest, xyz, frames):
	"""Fit the poses of the first ns joints (the segments) in frames to the vertices: the root moves
	freely, each other segment turns about its joint. The poses in rig.pose are the starting point."""
	binv = np.linalg.inv(np.array(rig.bind))
	parent = rig.parent[:ns]
	offs = [rig.bind[j][:3, 3] - rig.bind[p][:3, 3] if p >= 0 else None for j, p in enumerate(parent)]
	used = W[:, :ns].sum(1) > 0

	def poses(x):
		r = Rotation.from_rotvec(x[:3 * ns].reshape(ns, 3)).as_matrix()
		out = np.zeros((ns, 4, 4))
		for j, p in enumerate(parent):
			out[j] = mat(r[j], x[3 * ns:]) if p < 0 else out[p] @ mat(r[j], offs[j])
		return out

	for f in frames:
		sk = rig.pose[f, ns:] @ binv[ns:]
		base = np.einsum('nja,nj->na', np.einsum('jab,nb->nja', sk[:, :3, :3], vrest) + sk[:, :3, 3], W[:, ns:])
		loc = rig.pose[f, :ns].copy()
		for j, p in enumerate(parent):
			if p >= 0:
				loc[j] = np.linalg.inv(rig.pose[f, p]) @ rig.pose[f, j]
		x0 = np.concatenate([Rotation.from_matrix(loc[:, :3, :3]).as_rotvec().ravel(), loc[0, :3, 3]])

		def resid(x):
			sk = poses(x) @ binv[:ns]
			v = np.einsum('jab,nb->nja', sk[:, :3, :3], vrest) + sk[:, :3, 3]
			return (np.einsum('nja,nj->na', v, W[:, :ns]) + base - xyz[f])[used].ravel()

		rig.pose[f, :ns] = poses(least_squares(resid, x0, method='lm').x)
