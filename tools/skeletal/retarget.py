"""New animations for the skeletons of rig.py, from motion capture.

Each new animation takes the place of the frames of a 1.1 animation, with the same number of frames,
so animation.cfg, the cgame and the server need no change. One cycle of the motion capture is cut at
the step where the feet move most like those of the 1.1 cycle, and its frames sampled evenly. Each segment of the leg turns as the
bones of the capture do: the frame that hips, knees, ankles and toes span in the capture is the frame
they span in the rest pose of the player. The legs of the players are wider than those of the actor,
so they are splayed until the ankles are as far apart as in the 1.1 cycle. The torso tag turns about
the vertical with the shoulders of the actor, about its mean turn in the 1.1 cycle.

The captures are from the CMU Graphics Lab Motion Capture Database (http://mocap.cs.cmu.edu/), which
may be copied, modified, or redistributed without permission.
"""
import os
import numpy as np
import amc, rig

HERE = os.path.dirname(os.path.abspath(__file__))
# animation: part, first frame and frames of the 1.1 animation, capture subject, trial, and the seconds
# of the trial to take a cycle from
NEW = {
	'LEGS_RUN': ('lower', 501, 14, '09', '09_01', 0, 2),
	'LEGS_WALK': ('lower', 472, 21, '35', '35_01', 0, 3),
	'LEGS_RUN_BACK': ('lower', 516, 15, '76', '76_11', 0.9, 3.2),
}


def unit(v):
	return v / np.linalg.norm(v, axis=-1, keepdims=True)


def frame(a, r):
	"""Rotation whose x axis is along a and whose y axis is toward r."""
	a = unit(a)
	r = unit(r - a * (a * r).sum(-1, keepdims=True))
	return np.stack([a, r, np.cross(a, r)], -1)


def Rx(a):
	c, s = np.cos(a), np.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def Rz(a):
	c, s = np.cos(a), np.sin(a)
	m = np.zeros(np.shape(a) + (3, 3))
	m[..., 0, 0], m[..., 0, 1], m[..., 1, 0], m[..., 1, 1], m[..., 2, 2] = c, -s, s, c, 1
	return m


def capture_cycle(subject, trial, start, end, phase):
	"""One cycle of the capture between start and end seconds, in the axes of the game (x where the
	hips face on average, z up): the bone ends relative to the root, and the root moving about its mean
	place. phase: how far the left ankle is ahead of the right in each frame of the 1.1 cycle; the
	frames of the capture are sampled evenly from the step that matches it best."""
	bones, parent = amc.read_asf(os.path.join(HERE, 'mocap', subject + '.asf'))
	poses = [amc.pose(bones, parent, f) for f in amc.read_amc(os.path.join(HERE, 'mocap', trial + '.amc'))]
	names = ('root', 'lhipjoint', 'rhipjoint', 'lfemur', 'rfemur', 'ltibia', 'rtibia', 'ltoes', 'rtoes',
		'lclavicle', 'rclavicle')
	pts = {k: np.array([p[1][k] for p in poses]) for k in names}
	up = np.array([p[0]['root'][:, 1] for p in poses])
	lo, hi = int(start * 120), min(int(end * 120), len(poses) - 1)
	face = np.cross(pts['lhipjoint'][lo:hi] - pts['rhipjoint'][lo:hi], [0, 1, 0]).mean(0)
	fwd = unit(np.array([face[0], 0, face[2]]))
	Q = np.stack([fwd, np.cross([0, 1, 0], fwd), [0, 1, 0]])
	pts = {k: x @ Q.T for k, x in pts.items()}
	# the sideways axis of the hips at rest, as each bone of a leg turns it: the twist of the bone
	b = bones['lhipjoint'], bones['rhipjoint']
	side = b[0]['len'] * b[0]['dir'] - b[1]['len'] * b[1]['dir']
	sides = {'side_' + k: np.array([p[0][k] @ side for p in poses]) @ Q.T
		for k in ('lfemur', 'rfemur', 'ltibia', 'rtibia', 'lfoot', 'rfoot')}
	d = pts['ltibia'][:, 0] - pts['rtibia'][:, 0]
	steps = [i for i in range(lo + 5, hi - 5) if d[i] == d[i - 5:i + 6].min() and d[i] < 0.5 * d[lo:hi].min()]
	steps = [i for k, i in enumerate(steps) if k == 0 or i - steps[k - 1] > 30]   # one a step, a quarter second apart
	t0, t1 = steps[:2]
	n = len(phase)

	def at(x, t):
		i = np.floor(t).astype(int)
		f = (t - i)[:, None] if x.ndim > 1 else t - i
		return x[i] * (1 - f) + x[i + 1] * f

	def corr(a, b):
		a, b = a - a.mean(), b - b.mean()
		return (a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum())

	length = t1 - t0
	shifts = range(max(-t0, 1 - length), min(len(poses) - 2 - t1, length))   # any step of the cycle
	shift = max(shifts, key=lambda k: corr(at(d, t0 + k + length * np.arange(n) / n), phase))
	t0, t1 = t0 + shift, t1 + shift
	t = t0 + length * np.arange(n) / n
	out = {}
	for k, x in pts.items():
		if k == 'root':
			rel = x - np.outer(np.arange(len(x)), (x[t1] - x[t0]) / length)
		else:
			rel = x - pts['root']
		drift = rel[t1] - rel[t0]                # the cycle does not quite close; spread the gap over it
		out[k] = at(rel, t) - np.outer((t - t0) / length, drift)
	out['root'] -= out['root'].mean(0)
	out.update({k: at(x, t) for k, x in sides.items()})
	out['up'] = unit(at(up @ Q.T, t))
	return out


def leg_frames(p, up, side):
	"""Rotation frames of the segments of the legs from the points of hips, knees, ankles and toes.
	side: the sideways axis of each segment, which sets its twist. It comes from the turn of the bones,
	not from the points: the toes point along the shin when the foot stretches, and a frame set by them
	would flip half a turn about the shin there."""
	F = {'pelvis': frame(np.cross(p['hip_l'] - p['hip_r'], up), p['hip_l'] - p['hip_r'])}
	for s in 'lr':
		F['upper_leg_' + s] = frame(p['knee_' + s] - p['hip_' + s], side['upper_leg_' + s])
		F['lower_leg_' + s] = frame(p['ankle_' + s] - p['knee_' + s], side['lower_leg_' + s])
		F['foot_' + s] = frame(p['toe_' + s] - p['ankle_' + s], side['foot_' + s])
	return F


def legs(r, vrest, cap, old):
	"""Poses of all joints of the lower rig r in the frames of cap (capture_cycle). vrest: the rest
	vertices that r.weights skin; old: the poses of the 1.1 cycle this one replaces."""
	B = np.array(r.bind)
	J = {s: j for j, s in enumerate(r.names)}
	at = lambda s: B[J[s]][:3, 3]
	ours = {'hip_l': at('upper_leg_l'), 'hip_r': at('upper_leg_r'), 'knee_l': at('lower_leg_l'),
		'knee_r': at('lower_leg_r'), 'ankle_l': at('foot_l'), 'ankle_r': at('foot_r')}
	for s in 'lr':
		v = vrest[r.weights[:, J['foot_' + s]] > 0.5]
		ours['toe_' + s] = v[np.argmax(v[:, 0])]
	theirs = {'hip_l': cap['lhipjoint'], 'hip_r': cap['rhipjoint'], 'knee_l': cap['lfemur'], 'knee_r': cap['rfemur'],
		'ankle_l': cap['ltibia'], 'ankle_r': cap['rtibia'], 'toe_l': cap['ltoes'], 'toe_r': cap['rtoes']}
	hips = (ours['hip_l'] - ours['hip_r'])[None]
	rest = leg_frames({k: v[None] for k, v in ours.items()}, np.array([[0, 0, 1.0]]),
		{s + x: hips for s in ('upper_leg_', 'lower_leg_', 'foot_') for x in 'lr'})
	side = {seg + s: cap['side_' + s[0] + bone] for seg, bone in
		(('upper_leg_', 'femur'), ('lower_leg_', 'tibia'), ('foot_', 'foot')) for s in 'lr'}
	turn = {s: F @ rest[s][0].T for s, F in leg_frames(theirs, cap['up'], side).items()}
	length = lambda p: np.linalg.norm(p['knee_l'] - p['hip_l'], axis=-1) + np.linalg.norm(p['ankle_l'] - p['knee_l'], axis=-1)
	root = cap['root'] * length(ours) / length(theirs).mean()
	n = len(root)
	pose = np.tile(np.eye(4), (n, len(r.names), 1, 1))

	def chain():
		pose[:, J['pelvis']] = rig.mat(turn['pelvis'], at('pelvis') + root)
		for s, p in rig.SEGMENTS['lower'][1:]:
			local = np.einsum('fji,fjk->fik', turn[p], turn[s])
			pose[:, J[s]] = pose[:, J[p]] @ rig.mat(local, np.tile(at(s) - at(p), (n, 1)))

	chain()
	for s in 'lr':
		hip, ankle = pose[:, J['upper_leg_' + s], :3, 3], pose[:, J['foot_' + s], :3, 3]
		a = np.arctan2(old[:, J['foot_' + s], 1, 3].mean() - ankle[:, 1].mean(), (hip[:, 2] - ankle[:, 2]).mean())
		for seg in ('upper_leg_', 'lower_leg_'):
			turn[seg + s] = Rx(a) @ turn[seg + s]
	chain()
	# the lowest ankle of the cycle as low as in the 1.1 cycle
	low = lambda p: np.minimum(p[:, J['foot_l'], 2, 3], p[:, J['foot_r'], 2, 3]).min()
	pose[:, :, 2, 3] += low(old) - low(pose)

	# tags and helpers hang on their segments as at rest; the torso turns with the shoulders
	for j, kind in enumerate(r.kind):
		if kind != 'segment':
			p = r.parent[j]
			pose[:, j] = pose[:, p] @ (np.linalg.inv(B[p]) @ B[j])
	sh = cap['lclavicle'] - cap['rclavicle']
	yaw = np.arctan2(-sh[:, 0], sh[:, 1])
	u, _, vt = np.linalg.svd(old[:, J['tag_torso'], :3, :3].mean(0))
	pose[:, J['tag_torso'], :3, :3] = Rz(yaw - yaw.mean()) @ (u @ vt)
	return pose


def apply(r, vrest):
	"""Put the new animations of the part of r into its frames; returns the frame ranges replaced."""
	done = []
	J = {s: j for j, s in enumerate(r.names)}
	for name, (part, first, n, subject, trial, start, end) in NEW.items():
		if part != r.part:
			continue
		frames = np.arange(first, first + n)
		old = r.pose[frames]
		phase = old[:, J['foot_l'], 0, 3] - old[:, J['foot_r'], 0, 3]
		r.pose[frames] = legs(r, vrest, capture_cycle(subject, trial, start, end, phase), old)
		done.append((first, n))
	return done
