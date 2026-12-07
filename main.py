"""Astral Age Sprint entrypoint.

Copies the keyframes contact sheet (keyframes.jpg, built by
generate_video.py) to $MAKEFUN_OUTPUT_DIR/entry.png so the grader can
see the entry's stills. Stdlib-only (os, shutil).
"""
import os, shutil
src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'keyframes.jpg')
if not os.path.isfile(src):
    raise SystemExit(f'keyframes.jpg missing next to main.py; re-run generate_video.py first')
out = os.path.join(os.environ.get('MAKEFUN_OUTPUT_DIR', '/output'), 'entry.png')
os.makedirs(os.path.dirname(out), exist_ok=True)
shutil.copyfile(src, out)
if os.path.getsize(out) == 0:
    raise SystemExit(f'entry.png copied empty; source keyframes.jpg may be corrupt')
print(f'{out} ({os.path.getsize(out)} bytes)')
