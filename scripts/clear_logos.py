#!/usr/bin/env python3
"""Makes see-through copies of the logos, so they sit straight on the beige page
(no white box), on every phone and browser.

For every logo (a project whose thumbnail is shown with "fit": "contain"), each
images/web/<name>-trim*.webp gets a <name>-trim*-clear.webp twin where white is
turned into transparency (soft edges kept). build.py uses the -clear copy when it exists.
Run it again after adding a new logo.
"""
import json, sys
from pathlib import Path
from PIL import Image
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WEB = ROOT / "images" / "web"


def local_name(src):
    from urllib.parse import unquote_plus
    import re
    uid, fname = src.split("/", 1)
    fname = unquote_plus(fname)
    stem, _, ext = fname.rpartition(".")
    stem = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return f"{uid[:8]}-{stem}"


def white_to_alpha(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float64) / 255.0
    rgb, alpha = a[..., :3], a[..., 3]
    # how far each pixel is from white decides how opaque it stays
    k = (1.0 - rgb).max(axis=2)
    k = np.clip(k / 0.96, 0, 1)  # near-white (paper noise) becomes fully clear
    safe = np.where(k > 0, k, 1)
    out_rgb = 1.0 - (1.0 - rgb) / safe[..., None]
    out = np.dstack([np.clip(out_rgb, 0, 1), k * alpha])
    return Image.fromarray((out * 255 + .5).astype(np.uint8), "RGBA")


def main():
    data = json.loads((ROOT / "content" / "projects.json").read_text())
    srcs = set()
    for p in data["projects"]:
        if p["thumb"].get("fit") == "contain":
            srcs.add(p["thumb"]["src"])
            if p.get("images"):
                srcs.add(p["images"][0]["src"])
    made = 0
    for src in sorted(srcs):
        if src.lower().endswith(".svg"):
            continue
        for f in WEB.glob(local_name(src) + "-trim*.webp"):
            if f.stem.endswith("-clear"):
                continue
            dest = f.with_name(f.stem + "-clear.webp")
            white_to_alpha(Image.open(f)).save(dest, "WEBP", lossless=True, quality=100, method=6)
            made += 1
    print(f"{made} see-through logo files written")


if __name__ == "__main__":
    main()
