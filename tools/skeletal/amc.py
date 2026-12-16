"""Read motion capture of the CMU Graphics Lab Motion Capture Database (ASF skeleton, AMC motion), and
pose its skeleton."""
import numpy as np

def euler(deg, order='XYZ'):
	"""Rotation matrix of angles in degrees about the axes of order, the first applied first."""
	m = np.eye(3)
	for ax, a in zip(order, np.radians(deg)):
		c, s = np.cos(a), np.sin(a)
		r = {'X': [[1, 0, 0], [0, c, -s], [0, s, c]], 'Y': [[c, 0, s], [0, 1, 0], [-s, 0, c]],
			'Z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[ax]
		m = np.array(r) @ m
	return m

def read_asf(path):
	"""Bones (direction, length, axis, degrees of freedom) and the parent of each bone."""
	lines = [l.strip() for l in open(path) if l.strip() and not l.startswith('#')]
	bones = {'root': dict(dir=np.zeros(3), len=0.0, axis=np.eye(3), dof=['rx', 'ry', 'rz'])}
	parent = {}
	i = 0
	while i < len(lines):
		if lines[i] == ':bonedata':
			i += 1
			while not lines[i].startswith(':'):
				assert lines[i] == 'begin'
				b = {'dof': []}
				i += 1
				while lines[i] != 'end':
					t = lines[i].split()
					if t[0] == 'name': name = t[1]
					elif t[0] == 'direction': b['dir'] = np.array(t[1:4], float)
					elif t[0] == 'length': b['len'] = float(t[1])
					elif t[0] == 'axis': b['axis'] = euler(np.array(t[1:4], float), t[4])
					elif t[0] == 'dof': b['dof'] = t[1:]
					i += 1
				bones[name] = b
				i += 1
		elif lines[i] == ':hierarchy':
			i += 2
			while lines[i] != 'end':
				t = lines[i].split()
				for c in t[1:]: parent[c] = t[0]
				i += 1
			i += 1
		else:
			i += 1
	return bones, parent

def read_amc(path):
	"""One dict of bone name to angles (and the place of the root) a frame."""
	frames, cur = [], None
	for l in open(path):
		l = l.strip()
		if not l or l[0] in '#:': continue
		t = l.split()
		if t[0].isdigit():
			cur = {}; frames.append(cur)
		else:
			cur[t[0]] = np.array(t[1:], float)
	return frames

def pose(bones, parent, frame):
	"""Rotation and end of each bone in one frame, in the axes (y up) and units of the database."""
	order = ['root']
	kids = {}
	for c, p in parent.items(): kids.setdefault(p, []).append(c)
	i = 0
	while i < len(order):
		order += kids.get(order[i], []); i += 1
	R, P = {}, {}
	for b in order:
		bd = bones[b]
		vals = frame.get(b, np.zeros(0))
		if b == 'root':
			M = euler(vals[3:6], 'XYZ')
			R[b] = M
			P[b] = vals[0:3]
			continue
		ang = np.zeros(3)
		for d, v in zip(bd['dof'], vals):
			ang['xyz'.index(d[1])] = v
		M = euler(ang, 'XYZ')
		C = bd['axis']
		R[b] = R[parent[b]] @ C @ M @ C.T
		P[b] = P[parent[b]] + bd['len'] * (R[b] @ bd['dir'])
	return R, P
