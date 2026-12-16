#!/bin/sh
# Make the skeletal IQM parts of the four player models of 1.1, with 9 times the triangles on curved
# surfaces and new animations from motion capture, and put them into the port's dpkdir, where the cgame
# draws them instead of the MD3 parts (cg_skeletalPlayers). The hit files of the server come from the
# skeleton of wq_male1, so the hit cylinders follow the new animations too.
#
#   DEM_BONES=/path/to/dem-bones tools/skeletal/build-players.sh
#
# Needs Eigen (libeigen3-dev), the Dem Bones headers (https://github.com/electronicarts/dem-bones,
# BSD-3-Clause) for the first run, and the 1.1 data in $SG11 (default /usr/games/smokinguns).
# wq_male1 is fitted first; the others start from its bones, so all share one rig.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
SG11=${SG11:-/usr/games/smokinguns}
OUT=$REPO/pkg/smokinguns/sgpx_src.dpkdir/models/wq3_players
WORK=$REPO/build/skeletal

if [ ! -x "$HERE/fitbones" ]; then
  : "${DEM_BONES:?set DEM_BONES to a checkout of https://github.com/electronicarts/dem-bones}"
  g++ -O2 -fopenmp -std=c++17 -I"$DEM_BONES/include" -I/usr/include/eigen3 "$HERE/fitbones.cpp" -o "$HERE/fitbones"
fi

mkdir -p "$WORK"
unzip -qo "$SG11/smokinguns/sg_pak0.pk3" 'models/wq3_players/*/lower.md3' 'models/wq3_players/*/upper.md3' 'models/wq3_players/*/head.md3' \
  'models/wq3_players/lower.hit' 'models/wq3_players/upper.hit' -d "$WORK/md3"
P=$WORK/md3/models/wq3_players
python3 -I "$HERE/md3toiqm.py" "$P/wq_male1" "$P" "$OUT/wq_male1" --keep "$WORK/fits/wq_male1"
for c in wq_female1 wq_male2 wq_male3; do
  python3 -I "$HERE/md3toiqm.py" "$P/$c" "$P" "$OUT/$c" --like "$WORK/fits/wq_male1"
done
for part in lower upper; do
  python3 -I "$HERE/iqm2hit.py" "$OUT/wq_male1/$part.iqm" "$OUT/$part.hit" "$P/$part.hit"
done
