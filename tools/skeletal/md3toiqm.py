#!/usr/bin/env python3
"""Make skeletal IQM body parts from the MD3 parts of a Smokin' Guns player model.

    md3toiqm.py SOURCE_DIR HIT_DIR OUT_DIR [--bones lower=20,upper=26] [--level 3]

SOURCE_DIR holds lower.md3, upper.md3 and head.md3 of one character, and HIT_DIR lower.hit and
upper.hit (all from sg_pak0.pk3). For the body parts, Dem Bones fits bones to all their frames, and
rig.py makes a skeleton with named joints from them and the hit cylinders. lower.iqm and upper.iqm get
the same frames and tags, so the game plays them with the frame numbers of animation.cfg, and a joint
for each hit cylinder (iqm2hit.py). Some animations are new, from motion capture (retarget.py). The head has one
frame, and head.iqm has its one pose. With --level, each triangle becomes level x level triangles on a
curved surface (tessellate.py). Needs tools/fitbones, built from fitbones.cpp (see its first lines).
"""
import argparse, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import prep, convert, fitio, hitfile, md3, retarget, rig

HERE = os.path.dirname(os.path.abspath(__file__))
# The rest pose of each part: the first frame of LEGS_IDLE and of TORSO_RIFLE_STAND.
REST = {"lower": 542, "upper": 519}


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("source")
	ap.add_argument("hit")
	ap.add_argument("out")
	ap.add_argument("--bones", default="lower=20,upper=26", help="target bone count of each part")
	ap.add_argument("--level", type=int, default=3, help="split each triangle into level x level on a "
		"curved surface, for round shapes (1 keeps the triangles of the MD3)")
	ap.add_argument("--keep", help="directory to keep the .out fits in, for --like")
	ap.add_argument("--like", help="directory of the .out fits of another character, whose bones start "
		"the fit of this one (all player models share one animation rig)")
	a = ap.parse_args()
	bones = dict(kv.split("=") for kv in a.bones.split(","))
	os.makedirs(a.out, exist_ok=True)
	if a.keep:
		os.makedirs(a.keep, exist_ok=True)
	with tempfile.TemporaryDirectory() as tmp:
		for part, rest in REST.items():
			md3path = os.path.join(a.source, part + ".md3")
			fit_in, fit_out = os.path.join(tmp, part + ".in"), os.path.join(tmp, part + ".out")
			prep.prepare(md3path, fit_in, rest)
			init = [os.path.join(a.like, part + ".out")] if a.like else []
			subprocess.run([os.path.join(HERE, "fitbones"), fit_in, fit_out, bones[part], "4", "100", *init],
				check=True, stderr=subprocess.DEVNULL)
			if a.keep:
				shutil.copy(fit_out, os.path.join(a.keep, part + ".out"))
			out = os.path.join(a.out, part + ".iqm")
			char = os.path.basename(os.path.normpath(a.source))
			material = f"models/wq3_players/{char}/{char}_{part}.tga"   # as in the .skin files
			model = md3.read(md3path)
			first, _ = prep.weld(model['surfaces'][0]['xyz'])
			_, fit = fitio.read_out(fit_out)
			print(char, part)
			r = rig.build(part, model, first, hitfile.read(os.path.join(a.hit, part + ".hit"), part),
				fit.astype(np.float64), rest)
			new = retarget.apply(r, model['surfaces'][0]['xyz'][rest][first].astype(np.float64))
			convert.convert(md3path, r, rest, out, material, a.level)
			subprocess.run([sys.executable, "-I", os.path.join(HERE, "checkiqm.py"), out, md3path] +
				[f"{f}:{n}" for f, n in new], check=True)
		char = os.path.basename(os.path.normpath(a.source))
		convert.convert_static(os.path.join(a.source, "head.md3"), os.path.join(a.out, "head.iqm"),
			f"models/wq3_players/{char}/{char}_head.tga", a.level)


if __name__ == "__main__":
	main()
