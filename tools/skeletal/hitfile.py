"""Read and write the hit files of Smokin' Guns (G_ParseHitFile in code/game/g_hit.cpp).

A hit file has a header of three shorts (ident 21, frames, meshes). Body parts other than the head then
have one tag a frame: angles and origin as floats (tag_torso in lower.hit, tag_head in upper.hit). Each
mesh is a cylinder: name[20], radii a1 and a2, edge directions dir1 and dir2 and length as shorts, then
its axis and origin in each frame as shorts, the origin and length in 1/64 units.
"""
import struct
import numpy as np

IDENT = 21
SCALE = 64.0


def read(path, part):
	b = open(path, 'rb').read()
	ident, nf, nm = struct.unpack_from('<3h', b, 0)
	assert ident == IDENT, path
	pos = 6
	tags = None
	if part != 'head':
		tags = np.frombuffer(b, '<f4', nf * 6, pos).reshape(nf, 2, 3)   # angles, origin
		pos += nf * 24
	meshes = {}
	for _ in range(nm):
		name = b[pos:pos + 20].split(b'\0')[0].decode()
		header = struct.unpack_from('<9h', b, pos + 20)
		pos += 38
		fr = np.frombuffer(b, '<i2', nf * 6, pos).reshape(nf, 2, 3)
		pos += nf * 12
		a1, a2, *rest = header
		meshes[name] = dict(header=header, raw=fr, a1=a1 / SCALE, a2=a2 / SCALE, dir1=rest[0:3], dir2=rest[3:6],
			length=rest[6] / SCALE, normal=fr[:, 0] / np.linalg.norm(fr[:, 0], axis=1, keepdims=True),
			origin=fr[:, 1] / SCALE)
	assert pos == len(b), (path, pos, len(b))
	return dict(frames=nf, tags=tags, meshes=meshes)


def vectoangles(v):
	"""Quake 3's vectoangles, for many vectors."""
	v = np.asarray(v, np.float64)
	yaw = np.degrees(np.arctan2(v[:, 1], v[:, 0]))
	yaw = np.where(yaw < 0, yaw + 360, yaw)
	pitch = np.degrees(np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1])))
	pitch = np.where(pitch < 0, pitch + 360, pitch)
	flat = (v[:, 0] == 0) & (v[:, 1] == 0)
	yaw = np.where(flat, 0, yaw)
	pitch = np.where(flat, np.where(v[:, 2] > 0, 90, 270), pitch)
	return np.stack([-pitch, yaw, np.zeros(len(v))], 1)


def write(path, tags, meshes):
	"""tags: (frames, 2, 3) angles and origin, or None for the head. meshes: list of (name, header of 9
	shorts, axis (frames, 3) of unit length, origin (frames, 3))."""
	nf = len(meshes[0][2])
	out = [struct.pack('<3h', IDENT, nf, len(meshes))]
	if tags is not None:
		out.append(np.asarray(tags, '<f4').tobytes())
	for name, header, axis, origin in meshes:
		out.append(name.encode().ljust(20, b'\0') + struct.pack('<9h', *header))
		fr = np.stack([np.trunc(axis * SCALE), np.round(origin * SCALE)], 1)   # 1.1 cut the axes short
		assert np.abs(fr).max() < 32768, name
		out.append(fr.astype('<i2').tobytes())
	open(path, 'wb').write(b''.join(out))
