#!/usr/bin/env python3
"""Copies every image the site uses from Squarespace into the images/ folder.

Runs automatically on GitHub before each build. Images already in images/
are skipped, so it only downloads what's new. Once an image is in images/,
the site no longer depends on Squarespace for it.
"""
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent
CDN = "https://images.squarespace-cdn.com/content/v1/67ab805a8249564dd2905ed7/"


def local_name(src):
    import re
    from urllib.parse import unquote_plus
    uid, fname = src.split("/", 1)
    fname = unquote_plus(fname)
    stem, _, ext = fname.rpartition(".")
    stem = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return f"{uid[:8]}-{stem}.{ext.lower()}"


def all_sources():
    site = json.loads((ROOT / "content/site.json").read_text())
    data = json.loads((ROOT / "content/projects.json").read_text())
    srcs = {site["about"]["portrait"]["src"], site["mark"]["src"]}
    for p in data["projects"]:
        srcs.add(p["thumb"]["src"])
        srcs.update(i["src"] for i in p["images"])
    return sorted(s for s in srcs if not s.startswith(("http", "images/")))


def main():
    out = ROOT / "images"
    out.mkdir(exist_ok=True)
    new = failed = 0
    for src in all_sources():
        dest = out / local_name(src)
        if dest.exists():
            continue
        try:
            req = urllib.request.Request(CDN + src + "?format=2500w", headers={"User-Agent": "site-build"})
            dest.write_bytes(urllib.request.urlopen(req, timeout=60).read())
            new += 1
            print("saved", dest.name)
        except Exception as err:  # keep going; the page falls back to Squarespace
            failed += 1
            print("could not fetch", src, err)
    print(f"{new} new images, {failed} failed")


if __name__ == "__main__":
    main()
