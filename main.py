#!/usr/bin/env python3
"""Astral Age Sprint — make.fun entrypoint (standard library only).

The video (video.mp4) and its 8-still sheet (keyframes.jpg) are made ahead of
time by make_video.py, which renders every frame and every note
procedurally. This entrypoint hands the sheet to the judge: it copies
keyframes.jpg to /output/entry.png and prints that path.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")


def main():
    src = os.path.join(HERE, "keyframes.jpg")
    if not os.path.isfile(src):
        raise SystemExit("keyframes.jpg missing: run make_video.py first")
    if os.path.getsize(src) > 1_048_576:
        raise SystemExit("keyframes.jpg is over the 1 MiB gate cap")
    out = os.path.join(OUT_DIR, "entry.png")
    os.makedirs(OUT_DIR, exist_ok=True)
    shutil.copyfile(src, out)
    print(out)


if __name__ == "__main__":
    main()
