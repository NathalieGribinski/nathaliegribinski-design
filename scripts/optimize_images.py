#!/usr/bin/env python3
"""Makes small, fast web versions of every image in images/.

For each original it writes WebP files to images/web/:
  name.webp      at most 1600 pixels wide, for project pages
  name-800.webp  at most 800 pixels wide, for grids and thumbnails
  name-trim*.webp the same with empty white margins cut away (used for logos)
Originals stay untouched in images/. Already-made versions are skipped.
"""
from pathlib import Path
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "images"
OUT = SRC / "web"


def save(im, dest, width):
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dest, "WEBP", quality=82, method=6)


def trim(im):
    """Cut away the empty white or transparent margin around a logo."""
    rgb = Image.new("RGB", im.size, (255, 255, 255))
    rgb.paste(im, mask=im.split()[-1] if im.mode == "RGBA" else None)
    diff = ImageChops.difference(rgb, Image.new("RGB", im.size, (255, 255, 255))).convert("L")
    box = diff.point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(box) if box else im


def main():
    OUT.mkdir(exist_ok=True)
    made = 0
    for f in sorted(SRC.iterdir()):
        if not f.is_file() or f.suffix.lower() not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
            continue
        big, small = OUT / (f.stem + ".webp"), OUT / (f.stem + "-800.webp")
        tbig, tsmall = OUT / (f.stem + "-trim.webp"), OUT / (f.stem + "-trim-800.webp")
        if big.exists() and small.exists() and tbig.exists() and tsmall.exists():
            continue
        im = Image.open(f)
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        save(im, big, 1600)
        save(im, small, 800)
        t = trim(im)
        save(t, tbig, 1600)
        save(t, tsmall, 800)
        made += 1
    print(f"made web versions of {made} images")


if __name__ == "__main__":
    main()
