"""Repair Mantaflow's Python class hierarchy in the bpy 5.0.1 module build.

In this build every Mantaflow Python type is registered without its base
class (LevelsetGrid does not derive from Grid_Real, and so on), so Blender's
own gas scripts fail with "'LevelsetGrid' object has no attribute
'setConst'" and abort the process. The C++ objects are fine; only the
Python types lost their bases. This patches tp_base, tp_bases and tp_mro of
the static types through ctypes (CPython 3.11 layout) before any domain is
created.

Usage: import bpy; import manta_fix; manta_fix.apply()
"""
import ctypes
import sys

# Mantaflow class -> base class (from the Mantaflow sources).
PARENTS = {
    'GridBase': 'PbClass',
    'Grid_Real': 'GridBase', 'Grid_Vec3': 'GridBase', 'Grid_int': 'GridBase',
    'FlagGrid': 'Grid_int', 'MACGrid': 'Grid_Vec3', 'LevelsetGrid': 'Grid_Real',
    'Grid4dBase': 'PbClass',
    'Grid4d_int': 'Grid4dBase', 'Grid4d_Real': 'Grid4dBase',
    'Grid4d_Vec3': 'Grid4dBase', 'Grid4d_Vec4': 'Grid4dBase',
    'Shape': 'PbClass', 'NullShape': 'Shape', 'Box': 'Shape',
    'Sphere': 'Shape', 'Cylinder': 'Shape', 'Slope': 'Shape',
    'ParticleBase': 'PbClass',
    'ParticleSystem_BasicParticleData': 'ParticleBase',
    'ParticleSystem_ParticleIndexData': 'ParticleBase',
    'ParticleSystem_TurbulenceParticleData': 'ParticleBase',
    'ParticleSystem_VortexParticleData': 'ParticleBase',
    'BasicParticleSystem': 'ParticleSystem_BasicParticleData',
    'ParticleIndexSystem': 'ParticleSystem_ParticleIndexData',
    'TurbulenceParticleSystem': 'ParticleSystem_TurbulenceParticleData',
    'VortexParticleSystem': 'ParticleSystem_VortexParticleData',
    'ParticleDataBase': 'PbClass',
    'ParticleDataImpl_Real': 'ParticleDataBase',
    'ParticleDataImpl_Vec3': 'ParticleDataBase',
    'ParticleDataImpl_int': 'ParticleDataBase',
    'Mesh': 'PbClass', 'VortexSheetMesh': 'Mesh',
    'MeshDataBase': 'PbClass',
    'MeshDataImpl_Real': 'MeshDataBase', 'MeshDataImpl_Vec3': 'MeshDataBase',
    'MeshDataImpl_int': 'MeshDataBase',
    'Solver': 'PbClass', 'MovingObstacle': 'PbClass', 'Timings': 'PbClass',
    'NoiseField': 'PbClass',
}

# Slot indices in PyTypeObject (pointer-sized fields), CPython 3.11.
TP_FLAGS, TP_BASE, TP_BASES, TP_MRO = 21, 32, 42, 43
_keep = []


def apply():
    assert sys.version_info[:2] == (3, 11), sys.version
    import manta
    slots = lambda t: ctypes.cast(id(t), ctypes.POINTER(ctypes.c_void_p))
    probe = manta.Grid_Real
    assert slots(probe)[TP_FLAGS] == probe.__flags__, 'layout mismatch'
    assert slots(probe)[TP_MRO] == id(probe.__mro__), 'layout mismatch'
    done = set()

    def fix(name):
        if name in done or name not in PARENTS:
            return
        parent_name = PARENTS[name]
        fix(parent_name)
        t, parent = getattr(manta, name), getattr(manta, parent_name)
        if parent in t.__mro__:
            done.add(name)
            return
        bases = (parent,)
        mro = (t,) + parent.__mro__
        _keep.extend([bases, mro])
        s = slots(t)
        s[TP_BASE] = id(parent)
        s[TP_BASES] = id(bases)
        s[TP_MRO] = id(mro)
        ctypes.pythonapi.Py_IncRef(ctypes.py_object(parent))
        ctypes.pythonapi.PyType_Modified(ctypes.py_object(t))
        done.add(name)

    for n in PARENTS:
        fix(n)
    assert hasattr(manta.LevelsetGrid, 'setConst')
    assert issubclass(manta.FlagGrid, manta.Grid_int)
