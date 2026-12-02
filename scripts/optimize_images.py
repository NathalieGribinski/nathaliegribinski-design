#!/usr/bin/env python3
"""Makes small, fast web versions of every image in images/.

For each original it writes WebP files to images/web/:
  name.webp      at most 1600 pixels wide, for project pages
  name-800.webp  at most 800 pixels wide, for grids and thumbnails
  name-trim*.webp the same with empty white margins cut away (used for logos)
  name-full.webp  up to 2400 pixels wide, only for originals larger than 1600,
                  used when a picture is opened in the zoom viewer
Graphics (PNG) are saved at high quality so type stays crisp.
Bump VERSION to remake every file after changing the settings.
Originals stay untouched in images/. Already-made versions are skipped.
"""
from pathlib import Path
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "images"
OUT = SRC / "web"


VERSION = "2"


def save(im, dest, width, graphic=False):
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    if graphic:
        im.save(dest, "WEBP", lossless=True, quality=100, method=6)
        if dest.stat().st_size > 1_200_000:  # very detailed artwork: near-lossless is plenty
            im.save(dest, "WEBP", quality=94, method=6)
    else:
        im.save(dest, "WEBP", quality=88, method=6)


def trim(im):
    """Cut away the empty white or transparent margin around a logo."""
    rgb = Image.new("RGB", im.size, (255, 255, 255))
    rgb.paste(im, mask=im.split()[-1] if im.mode == "RGBA" else None)
    diff = ImageChops.difference(rgb, Image.new("RGB", im.size, (255, 255, 255))).convert("L")
    box = diff.point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(box) if box else im


def main():
    OUT.mkdir(exist_ok=True)
    stamp = OUT / ".version"
    redo = not stamp.exists() or stamp.read_text().strip() != VERSION
    made = 0
    for f in sorted(SRC.iterdir()):
        if not f.is_file() or f.suffix.lower() not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
            continue
        big, small = OUT / (f.stem + ".webp"), OUT / (f.stem + "-800.webp")
        tbig, tsmall = OUT / (f.stem + "-trim.webp"), OUT / (f.stem + "-trim-800.webp")
        full, tfull = OUT / (f.stem + "-full.webp"), OUT / (f.stem + "-trim-full.webp")
        im = Image.open(f)
        large = im.width > 1600
        wanted = [big, small, tbig, tsmall] + ([full, tfull] if large else [])
        if not redo and all(w.exists() for w in wanted):
            continue
        graphic = f.suffix.lower() in {".png", ".gif"}
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        t = trim(im)
        save(im, big, 1600, graphic)
        save(im, small, 800, graphic)
        save(t, tbig, 1600, graphic)
        save(t, tsmall, 800, graphic)
        if large:
            save(im, full, 2400, graphic)
            save(t, tfull, 2400, graphic)
        made += 1
    stamp.write_text(VERSION + "\n")
    print(f"made web versions of {made} images")


if __name__ == "__main__":
    main()
