"""Runs Strikepoint's Blender scripts in a .blend without opening Blender's window, then saves it.

  python sp_blender.py <file.blend> <script.py> [<script.py> ...]      needs `pip install bpy`
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(sys.argv[1]))
for name in sys.argv[2:]:
    path = os.path.join(HERE, name)
    with open(path, encoding="utf-8") as handle:
        exec(compile(handle.read(), path, "exec"), {"__name__": "__main__", "__file__": path})
bpy.ops.wm.save_mainfile()
