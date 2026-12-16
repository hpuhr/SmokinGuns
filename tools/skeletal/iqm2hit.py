#!/usr/bin/env python3
"""Write the hit file of a body part from the hit joints of its IQM (convert.py), for the server.

    iqm2hit.py part.iqm part.hit template.hit

The server reads lower.hit and upper.hit for all player models, from frame HIT_DEATHANIM_OFFSET of the
models on. Each cylinder of the hit file follows the joint of its name in the IQM: its origin at the
joint, its axis along the x axis of the joint. The tag of the hit file (tag_torso in lower.hit,
tag_head in upper.hit) follows the tag joint. The names, radii, edges and lengths of the cylinders come
from template.hit, the hit file of 1.1.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checkiqm, hitfile, rig

TAG = {'lower': 'tag_torso', 'upper': 'tag_head'}


def main(iqmpath, out, template):
	part = os.path.basename(template).split('.')[0]
	q = checkiqm.read(iqmpath)
	pose = checkiqm.absolute(q['poses'], q['parent'])[rig.OFS:]          # frames, joints, 4, 4
	t = hitfile.read(template, part)
	j = q['names'].index(TAG[part])
	r = pose[:, j, :3, :3]
	tags = np.stack([hitfile.vectoangles(r[:, :, 2]), pose[:, j, :3, 3]], 1)   # tag axis 0 is joint axis 2
	meshes = []
	for name, m in t['meshes'].items():
		j = q['names'].index(name)
		meshes.append((name, m['header'], pose[:, j, :3, 0], pose[:, j, :3, 3]))
	hitfile.write(out, tags, meshes)
	print(out, len(pose), 'frames,', len(meshes), 'cylinders')


if __name__ == '__main__':
	main(*sys.argv[1:4])
