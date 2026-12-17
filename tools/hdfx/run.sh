#!/bin/sh
# Run a script with the bpy Python (BPY_PYTHON: a Python with Blender 5.0.1's bpy module),
# memory-capped and niced, CPU only. Outputs go to HDFX_ROOT (default ~/tmp/hdfx).
exec systemd-run --user --scope -p MemoryMax=12G -p MemorySwapMax=0 -q \
    nice "${BPY_PYTHON:-python3}" "$@"
