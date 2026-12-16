"""The skeletal players move smoothly through the cycles of their legs.

The renderer blends the turn of each joint between two frames, so a joint that turns half a turn
from one frame to the next spins the limb about itself in between.
Needs the IQM parts that tools/skeletal/build-players.sh writes into the dpkdir."""
import os, sys
import numpy as np
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools", "skeletal"))
import checkiqm

MODELS = os.path.join(REPO, "pkg", "smokinguns", "sgpx_src.dpkdir", "models", "wq3_players")
CHARACTERS = ["wq_male1", "wq_female1", "wq_male2", "wq_male3"]
# the looping animations of the legs in animation.cfg: first frame and frames
LOOPS = {"LEGS_WALK": (472, 21), "LEGS_RUN": (501, 14), "LEGS_RUN_BACK": (516, 15),
    "LEGS_SLIDE_LEFT": (531, 11), "LEGS_IDLE": (542, 20), "LEGS_CROUCH_WALK": (562, 31),
    "LEGS_CROUCHED_IDLE": (593, 20)}
# A thigh swings about 30 degrees from one frame of the run to the next.
MAX_TURN = 60


@pytest.mark.parametrize("character", CHARACTERS)
def test_joints_turn_little_between_frames(character):
    path = os.path.join(MODELS, character, "lower.iqm")
    if not os.path.exists(path):
        pytest.skip("no skeletal players built")
    q = checkiqm.read(path)
    rot = q["poses"][..., 3:7] / np.linalg.norm(q["poses"][..., 3:7], axis=-1, keepdims=True)
    worst = []
    for name, (first, n) in LOOPS.items():
        frames = list(range(first, first + n)) + [first]
        cos = np.abs((rot[frames[1:]] * rot[frames[:-1]]).sum(-1))
        turn = np.degrees(2 * np.arccos(np.clip(cos, 0, 1)))
        step, joint = np.unravel_index(turn.argmax(), turn.shape)
        worst.append((turn.max(), name, q["names"][joint], frames[step]))
    turn, name, joint, frame = max(worst)
    assert turn < MAX_TURN, "%s: %s turns %.0f degrees after frame %d" % (name, joint, turn, frame)
