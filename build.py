#!/usr/bin/env python3
"""Builds the website into the dist/ folder.

All the words live in content/site.json and content/projects.json.
Change those files (or ask Claude to), then run:  python3 build.py
GitHub runs this automatically every time a change is pushed (see .github/workflows/deploy.yml).

Images: each image is looked up in images/. If it hasn't been copied there
yet, the page uses the original Squarespace copy instead, so nothing breaks.
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote_plus

ROOT = Path(__file__).parent
CDN = "https://images.squarespace-cdn.com/content/v1/67ab805a8249564dd2905ed7/"
PREVIEW = "--preview" in sys.argv          # explicit index.html links, for previews
OUT = ROOT / ("preview" if PREVIEW else "dist")

import hashlib
JS_VERSION = hashlib.md5((ROOT / "static/lightbox.js").read_bytes()).hexdigest()[:8]
CSS_VERSION = hashlib.md5((ROOT / "static/style.css").read_bytes()).hexdigest()[:8]  # new styles always load

GA_ID = "G-1611D8VTRY"  # Google Analytics (GA4), loaded in the <head> of every page
GA_TAG = f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA_ID}');
</script>"""

site = json.loads((ROOT / "content/site.json").read_text())
data = json.loads((ROOT / "content/projects.json").read_text())
projects = data["projects"]
categories = data["categories"]
by_slug = {p["slug"]: p for p in projects}
quotes = {t["id"]: t for t in site["testimonials"]}
e = html.escape


def local_name(src):
    """'uuid/File+Name.png' -> 'uuid8-file-name.png' (the name used in images/)."""
    uid, fname = src.split("/", 1)
    fname = unquote_plus(fname)
    stem, _, ext = fname.rpartition(".")
    stem = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return f"{uid[:8]}-{stem}.{ext.lower()}"


def img_url(src, root, width=1500, trimmed=False):
    name = local_name(src)
    if name.endswith(".svg"):  # vector logos are used as they are: sharp at any size
        return f"{root}images/{name}"
    stem = name.rsplit(".", 1)[0] + ("-trim" if trimmed else "")
    web = f"{stem}-800.webp" if width <= 1000 else f"{stem}.webp"
    if width > 2000 and (ROOT / "images" / "web" / f"{stem}-full.webp").exists():
        web = f"{stem}-full.webp"  # largest copy, for the zoom viewer
    clear = web[:-5] + "-clear.webp"  # see-through logo copy (scripts/clear_logos.py)
    if trimmed and (ROOT / "images" / "web" / clear).exists():
        return f"{root}images/web/{clear}"
    if (ROOT / "images" / "web" / web).exists():
        return f"{root}images/web/{web}"
    if (ROOT / "images" / name).exists():
        return f"{root}images/{name}"
    return f"{CDN}{src}?format={width}w"


def logo_style(src, width, max_h):
    """All logos look the same size in their white square: every logo gets the same width
    (like CRN), unless that would make it taller than max_h; then it is fitted to that height.
    Returns an inline style."""
    try:
        from PIL import Image
        name = local_name(src).rsplit(".", 1)[0]
        f = ROOT / "images" / "web" / f"{name}-trim-800.webp"
        w, h = Image.open(f).size
    except Exception:
        return ""
    wf = min(width, max_h * w / h)
    return f' style="width:{wf * 100:.1f}%"'



def pn_lines(name, limit=15):
    """Project name for Previous | Next, with fixed line breaks for phones:
    names longer than `limit` letters are split into balanced lines (the breaks only show on phones)."""
    words = name.split()
    if len(name) <= limit or len(words) < 2:
        return e(name)
    n = -(-len(name) // limit)
    best = None
    from itertools import combinations
    for cuts in combinations(range(1, len(words)), min(n, len(words)) - 1):
        parts = [" ".join(words[a:b]) for a, b in zip((0,) + cuts, cuts + (len(words),))]
        score = max(len(x) for x in parts)
        if best is None or score < best[0]:
            best = (score, parts)
    return ' <br class="pn-br">'.join(e(x) for x in best[1])


def link(root, path):
    """Link to a folder page, e.g. link(root, 'work/') -> '../work/'."""
    if PREVIEW and (path == "" or path.endswith("/")):
        path += "index.html"
    if "#" in path and PREVIEW:
        a, h = path.split("#", 1)
        path = (a + ("index.html" if a.endswith("/") or a == "" else "")) + "#" + h
    return root + path


def abs_img(src, logo=False):
    """Social preview picture (Facebook, LinkedIn, iMessage...): a 1200x630 JPEG made from the
    original; logos are centered on white. Falls back to the web picture if that can't be made."""
    name = local_name(src).rsplit(".", 1)[0]
    out = OUT / "og" / f"{name}.jpg"
    try:
        if not out.exists():
            from PIL import Image, ImageOps
            im = Image.open(ROOT / "images" / local_name(src))
            im = im.convert("RGBA")
            if logo:
                bg = Image.new("RGBA", (1200, 630), (255, 255, 255, 255))
                from PIL import ImageChops
                flat = Image.new("RGBA", im.size, (255, 255, 255, 255))
                flat.alpha_composite(im)
                ink = ImageChops.difference(flat.convert("RGB"), Image.new("RGB", im.size, "white")).convert("L").point(lambda v: 255 if v > 24 else 0)
                im = flat.crop(ink.getbbox() or (0, 0, im.width, im.height))
                im.thumbnail((720, 380))
                bg.alpha_composite(im, ((1200 - im.width) // 2, (630 - im.height) // 2))
                im = bg
            else:
                flat = Image.new("RGBA", im.size, (230, 223, 211, 255))
                flat.alpha_composite(im)
                im = ImageOps.fit(flat, (1200, 630), centering=(0.5, 0.4))
            out.parent.mkdir(parents=True, exist_ok=True)
            im.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
        return f"{site['url']}/og/{out.name}"
    except Exception:
        u = img_url(src, "", 1500)
        return u if u.startswith("http") else f"{site['url']}/{u}"


def abs_url(src):
    """Full web address of a picture (for Google)."""
    u = img_url(src, "", 2000)
    return u if u.startswith("http") else f"{site['url']}/{u}"


def ld(*items):
    """Facts for Google (structured data), in the format search engines read."""
    return "".join('\n<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + '</script>'
                   for d in items)


PERSON_ID = site["url"] + "/#nathalie"
BUSINESS_ID = site["url"] + "/#business"


def person():
    """Who Nathalie is: name, job, city, skills, LinkedIn."""
    return {"@type": "Person", "@id": PERSON_ID, "name": site["name"], "url": site["url"] + "/about/",
            "image": abs_img(site["about"]["portrait"]["src"]), "jobTitle": "Graphic designer and illustrator",
            "email": "mailto:" + site["email"], "sameAs": [site["linkedin"]],
            "address": {"@type": "PostalAddress", "addressLocality": "Chicago", "addressRegion": "IL", "addressCountry": "US"},
            "knowsAbout": ["Graphic design", "Logo design", "Branding", "Brochure design", "Annual report design",
                           "Advertising design", "Pharmaceutical advertising", "Illustration", "Murals", "Book illustration"],
            "knowsLanguage": ["English", "French"], "worksFor": {"@id": BUSINESS_ID}}


def business():
    """The design business: what it offers, where, and how to reach it."""
    d = {"@type": "ProfessionalService", "@id": BUSINESS_ID, "name": site["name"] + " Design",
         "alternateName": site["name"], "description": site["description"], "url": site["url"] + "/",
         "image": abs_img(site["about"]["portrait"]["src"]), "logo": abs_img(site["mark"]["src"], logo=True),
         "email": site["email"], "sameAs": [site["linkedin"]],
         "address": {"@type": "PostalAddress", "addressLocality": "Chicago", "addressRegion": "IL", "addressCountry": "US"},
         "areaServed": [{"@type": "City", "name": "Chicago"}, {"@type": "Country", "name": "United States"}],
         "founder": {"@id": PERSON_ID},
         "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Graphic design services", "itemListElement": [
             {"@type": "Offer", "itemOffered": {"@type": "Service", "name": s["title"].replace("&", "and"), "description": s["text"]}}
             for s in site["services"]]}}
    if site.get("phone"):
        d["telephone"] = "+1 " + site["phone"]
    return d


def breadcrumbs(*steps):
    """Home > Work > Branding > Project, shown by Google under the page link."""
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": name, "item": f"{site['url']}/{path}"}
        for i, (name, path) in enumerate((("Home", ""),) + steps)]}


def graph(*items):
    return {"@context": "https://schema.org", "@graph": list(items)}


def page(title, body, root, description=None, current="", path="", image=None, extra_head="", logo=False,
         full_title=None, image_alt=None, og_type="website", index=True):
    desc = e(description or site["description"])
    url = f"{site['url']}/{path}"
    og_img = e(abs_img(image or site["hero"]["image"]["src"], logo))
    og_alt = e(image_alt or site["hero"]["image"]["alt"])
    full_title = e(full_title or (title + " | " + site["name"] if title else site["name"] + " | Chicago Graphic Designer & Illustrator"))
    robots = "" if index else '\n<meta name="robots" content="noindex">' 
    here = ' aria-current="page"'
    nav = "".join(
        f'<a href="{link(root, href)}"{here if current == key else ""}>{label}</a>'
        for key, href, label in [("about", "about/", "About"), ("work", "work/", "Work"), ("contact", "contact/", "Contact")]
    )
    year = "2026"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{GA_TAG}
<title>{full_title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="{og_type}">
<meta property="og:locale" content="en_US">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="{e(site['name'])}">
<meta property="og:image" content="{og_img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{og_alt}">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{url}">{robots}{extra_head}
<link rel="icon" href="{img_url(site['mark']['src'], root, 100)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Jost:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}static/style.css?v={CSS_VERSION}">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{link(root, '')}">
      <img src="{img_url(site['mark']['src'], root, 100)}" alt="" width="36" height="36">
      <span>{e(site['name'])}</span>
    </a>
    <nav class="nav" aria-label="Main">{nav}<a class="btn btn-small" href="{link(root, 'contact/#start')}">Start a project</a><a class="nav-in" href="{e(site['linkedin'])}" target="_blank" rel="noopener" aria-label="Nathalie on LinkedIn" title="LinkedIn">in</a></nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-inner">
    <div>
      <p class="footer-name">{e(site['name'])}</p>
      <p>{e(site['role'].capitalize())} · {e(site['location'])}</p>
    </div>
    <div class="footer-links">
      <a href="mailto:{e(site['email'])}">{e(site['email'])}</a>
      {f'<a href="tel:+1{site["phone"].replace(" ", "")}">{e(site["phone"])}</a>' if site.get('phone') else ''}
      <a href="{e(site['linkedin'])}" rel="noopener">LinkedIn</a>
    </div>
    <p class="footer-copy">© {year} {e(site['name'])}</p>
  </div>
</footer>
<script src="{root}static/lightbox.js?v={JS_VERSION}" defer></script>
</body>
</html>
"""


def card(p, root, size="normal"):
    cat = next(c for c in categories if c["id"] == p["category"])
    fit = " fit-contain" if p["thumb"].get("fit") == "contain" else ""
    badge = '<span class="badge">Case study</span>' if p.get("case_study") else ""
    return f"""<a class="card card-{size}" href="{link(root, 'work/' + p['slug'] + '/')}">
  <div class="card-img{fit}">{badge}<img src="{img_url(p['thumb']['src'], root, 1000, bool(fit))}"{logo_style(p['thumb']['src'], 0.70, 0.62) if fit else ''} alt="{e(p['title'] + ', ' + p['deliverable'][0].lower() + p['deliverable'][1:])}" loading="lazy"></div>
  <div class="card-text">
    <p class="eyebrow">{e(p['deliverable'])} · {e(p['industry'])}</p>
    <h3>{e(p['title'])}</h3>
    <p>{e(p['summary'])}</p>
  </div>
</a>"""


def quote_block(t, cls=""):
    title = f'\n  <h3 class="quote-title">{e(t["title"])}</h3>' if t.get("title") else ""
    return f"""<figure class="quote {cls}">{title}
  <blockquote><p>“{e(t['quote'])}”</p></blockquote>
  <figcaption><strong>{e(t['name'])}</strong><span>{e(t['role']).rsplit(' ', 1)[0] + '&nbsp;' + e(t['role']).rsplit(' ', 1)[-1] if ' ' in t['role'] else e(t['role'])}</span></figcaption>
</figure>"""


def cta(root):
    return f"""<section class="cta">
  <div class="wrap cta-inner">
    <h2>Have a project in mind?</h2>
    <p>I'd love to hear what you're working on.</p>
    <a class="btn" href="{link(root, 'contact/#start')}">Start a project</a>
  </div>
</section>"""


NO_WIDOW = re.compile(r"(?:(?<=[^\s<>])|(?<=</span>)) ([^\s<>]{1,24})(?=</(?:p|h[1-4]|li|dd|figcaption|blockquote)>)")


def no_widows(content):
    """Glue the last two words of each paragraph, heading, list item and caption together
    (non-breaking space), so a line never ends with one word alone. Scripts are left as they are."""
    parts = re.split(r"(<script\b.*?</script>)", content, flags=re.S)
    return "".join(x if x.startswith("<script") else NO_WIDOW.sub(r"&nbsp;\1", x) for x in parts)


def write(path, content):
    if path.endswith(".html"):
        content = no_widows(content)
    f = OUT / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content)


# ---------- Home ----------
def build_home():
    root = ""
    h = site["hero"]
    featured = sorted([p for p in projects if p.get("featured")], key=lambda p: p["featured"])
    services = "".join(
        f'<a class="service" href="{link(root, s["link"])}"><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p>{"<ul class=service-list>" + "".join(f"<li>{e(i)}</li>" for i in s.get("includes", [])) + "</ul>" if s.get("includes") else ""}<span class="more">See work →</span></a>'
        for s in site["services"]
    )
    tq = "".join(quote_block(quotes[i]) for i in site["home_testimonials"])
    inds = "".join(f"<li>{e(i)}</li>" for i in site["industries"])
    body = f"""<section class="hero">
  <div class="wrap hero-inner">
    <div class="hero-text">
    <p class="eyebrow">{e(h['eyebrow'])}</p>
    <h1>{e(h['headline']).replace('hand-drawn', '<span class="nowrap">hand-drawn</span>')}</h1>
    <p class="lead">{e(h['intro'])}</p>
    <div class="actions">
      <a class="btn btn-outline" href="{link(root, 'work/')}">See my work</a>
      <a class="btn" href="{link(root, 'contact/#start')}">Start a project</a>
    </div>
    </div>
    <a class="hero-art" href="{link(root, h['image']['link'])}">
      <img src="{img_url(h['image']['src'], root, 1000)}" alt="{e(h['image']['alt'])}">
      <span>{e(h['image']['caption'])} →</span>
    </a>
  </div>
</section>
<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>Selected work</h2><a href="{link(root, 'work/')}">All projects →</a></div>
    <div class="grid grid-3 card-grid">{''.join(card(p, root) for p in featured)}</div>
  </div>
</section>
<section class="section section-tint">
  <div class="wrap">
    <div class="section-head"><h2>What I do</h2></div>
    <div class="grid grid-4">{services}</div>
    <div class="industries"><p>Trusted in</p><ul>{inds}</ul></div>
  </div>
</section>
<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>What clients say</h2><a href="{link(root, 'about/#testimonials')}">More testimonials →</a></div>
    <div class="grid grid-3 quotes">{tq}</div>
  </div>
</section>
{cta(root)}"""
    site_ld = {"@type": "WebSite", "@id": site["url"] + "/#website", "name": site["name"], "url": site["url"] + "/",
               "inLanguage": "en", "publisher": {"@id": BUSINESS_ID}}
    write("index.html", page("", body, root, extra_head=ld(graph(business(), person(), site_ld))))


# ---------- Work ----------
def grid_key(p):
    """Order inside a category: projects marked "first" lead, then case studies, then the rest."""
    return (not p.get("first"), not p.get("case_study"), p.get("featured") or 99)


def in_category(c):
    """The projects of one category, in the order they are shown."""
    return sorted([p for p in projects if p["category"] == c["id"]], key=grid_key)


def category_chips(root, current=None):
    """The category buttons; each one opens that category's own page."""
    here = ' aria-current="page"'
    return '<nav class="chips" aria-label="Categories">' + "".join(
        f'<a href="{link(root, "work/" + c["id"] + "/")}"{here if c is current else ""}>{e(c["name"])}</a>'
        for c in categories) + "</nav>"


def collection_ld(name, path, items):
    """A page that lists projects, described for Google."""
    return {"@context": "https://schema.org", "@type": "CollectionPage", "name": name,
            "url": f"{site['url']}/{path}", "author": {"@id": PERSON_ID},
            "mainEntity": {"@type": "ItemList", "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": f"{site['url']}/work/{p['slug']}/", "name": p["title"]}
                for i, p in enumerate(items)]}}


def build_work():
    root = "../"
    sections = ""
    for c in categories:
        items = in_category(c)
        sections += f"""<section class="section work-section" id="{c['id']}">
  <div class="wrap">
    <div class="section-head stack"><h2>{e(c['title'])}</h2><p>{e(c['intro'])}</p></div>
    <div class="grid grid-3 card-grid">{''.join(card(p, root) for p in items)}</div>
    <p class="to-top-row"><a class="to-top" href="#" aria-label="Back to the top of the page">↑</a></p>
  </div>
</section>"""
    body = f"""<section class="page-head">
  <div class="wrap">
    <h1>Work</h1>
    <p class="lead">A selection of branding, print, advertising and illustration projects from more than two decades of client work.</p>
    {category_chips(root)}
  </div>
</section>
{sections}
{cta(root)}"""
    items_ld = collection_ld("Work", "work/", [p for c in categories for p in in_category(c)])
    write("work/index.html", page("Work", body, root, current="work", path="work/",
          full_title="Portfolio: branding, print & illustration | " + site["name"],
          extra_head=ld(items_ld, breadcrumbs(("Work", "work/"))),
          description="Branding, brochures, annual reports, advertising and illustration by Chicago designer Nathalie Gribinski."))


# ---------- Category pages (work/branding/, work/marketing/...) ----------
def build_categories():
    root = "../../"
    for c in categories:
        items = in_category(c)
        path = f"work/{c['id']}/"
        body = f"""<section class="page-head">
  <div class="wrap">
    <p class="crumbs"><a href="{link(root, 'work/')}">← All work</a></p>
    <h1>{e(c['title'])}</h1>
    <p class="lead">{e(c['intro'])}</p>
    {category_chips(root, c)}
  </div>
</section>
<section class="section work-section">
  <div class="wrap">
    <div class="grid grid-3 card-grid">{''.join(card(p, root) for p in items)}</div>
    <p class="to-top-row"><a class="to-top" href="#" aria-label="Back to the top of the page">↑</a></p>
  </div>
</section>
{cta(root)}"""
        cover = items[0]
        write(path + "index.html", page(c["title"], body, root, current="work", path=path,
              image=cover["thumb"]["src"], logo=cover["thumb"].get("fit") == "contain",
              image_alt=f"{cover['title']}, {cover['deliverable'][0].lower() + cover['deliverable'][1:]}",
              extra_head=ld(collection_ld(c["title"], path, items), breadcrumbs(("Work", "work/"), (c["name"], path))),
              description=c["description"]))


# ---------- Project pages ----------
def build_projects():
    root = "../../"
    order = []
    for c in categories:
        order += [p for p in projects if p["category"] == c["id"]]
    for i, p in enumerate(order):
        cat = next(c for c in categories if c["id"] == p["category"])
        if p.get("sections"):
            text = "".join(
                f'<div class="cs-block"><h2>{e(s["heading"])}</h2>' + "".join(f"<p>{e(t)}</p>" for t in s["text"]) + "</div>"
                for s in p["sections"]
            )
        else:
            text = "".join(f"<p>{e(t)}</p>" for t in p["body"])
        fit = " fit-contain" if p["thumb"].get("fit") == "contain" else ""
        # logo projects: only the logo itself (first picture) sits on a white square;
        # business cards, stationery and photos are shown on their own, untrimmed
        figs, ims, n = [], p["images"], 0
        while n < len(ims):
            im = ims[n]
            nx = ims[n + 1] if n + 1 < len(ims) else None
            if im["alt"].endswith("business card, front") and nx and nx["alt"].endswith("business card, back"):
                # business card: front and back in one card that flips when clicked
                figs.append(
                    f'<figure class="shot card flip" tabindex="0" role="button" aria-pressed="false" aria-label="{e(im["alt"][:-7])}. Click or tap to flip">'
                    f'<div class="flip-inner"><img class="flip-front" src="{img_url(im["src"], root, 2000)}" alt="{e(im["alt"])}" loading="lazy">'
                    f'<img class="flip-back" src="{img_url(nx["src"], root, 2000)}" alt="{e(nx["alt"])}" loading="lazy"></div>'
                    f'<figcaption class="flip-hint"><span class="hint-click">Click</span><span class="hint-tap">Tap</span> to flip ↻</figcaption></figure>'
                )
                n += 2
                continue
            # logo projects: the logo sits on its white square; other pictures (T-shirts, stationery, photos)
            # are shown on their own and fill the picture column
            cls = (fit if n == 0 else "")
            figs.append(f'<figure class="shot{cls}"><img src="{img_url(im["src"], root, 2000, bool(fit) and n == 0)}" data-full="{img_url(im["src"], root, 3000, bool(fit) and n == 0)}"{logo_style(im["src"], 0.80, 0.70) if fit and n == 0 else ""} alt="{e(im["alt"])}" loading="lazy"></figure>')
            n += 1
        imgs = "".join(figs)
        extra = ""
        if p.get("flipbook"):
            extra += f'<p><a class="btn btn-ghost" href="{e(p["flipbook"]["url"])}" rel="noopener" target="_blank">{e(p["flipbook"]["label"])} ↗</a></p>'
        q = quote_block(quotes[p["testimonial"]], "quote-large") if p.get("testimonial") else ""
        # previous / next stay inside the project's own category and loop around
        same = sorted([x for x in order if x["category"] == p["category"]], key=grid_key)  # same order as the Work grid
        k = same.index(p)
        nxt = same[(k + 1) % len(same)]
        prv = same[(k - 1) % len(same)]
        related = by_slug.get(p.get("related", ""))
        rel = f'<p class="related">Related: <a href="{link(root, "work/" + related["slug"] + "/")}">{e(related["title"])}</a></p>' if related else ""
        body = f"""<article class="project{' case-study' if p.get('case_study') else ''}">
  <div class="wrap">
    <div class="project-body">
      <div class="ph-top">
        <p class="crumbs"><a href="{link(root, 'work/' + cat['id'] + '/')}">← {e(cat['name'])}</a><span class="crumb-pn"><a href="{link(root, 'work/' + prv['slug'] + '/')}" aria-label="Previous project: {e(prv['title'])}">← <span class="pn-name">{pn_lines(prv['title'])}</span><span class="pn-short">Previous</span></a><span class="crumb-bar" aria-hidden="true"></span><a href="{link(root, 'work/' + nxt['slug'] + '/')}" aria-label="Next project: {e(nxt['title'])}"><span class="pn-name">{pn_lines(nxt['title'])}</span><span class="pn-short">Next</span> →</a></span></p>
        <p class="eyebrow">{'Case study · ' if p.get('case_study') else ''}{e(p['deliverable'])}</p>
        <h1>{e(p['title'])}</h1>
        <p class="lead">{e(p['summary'])}</p>
      </div>
      <div class="project-text">
        <dl class="meta"><div><dt>Industry</dt><dd>{e(p['industry'])}</dd></div><div><dt>Work</dt><dd>{e(p['deliverable'])}</dd></div></dl>
        {text}{extra}{rel}
      </div>
      <div class="shots">{imgs}</div>
    </div>
    {q}
  </div>
</article>
{cta(root)}"""
        what = p["deliverable"][0].lower() + p["deliverable"][1:]
        desc = f"{p['title']}: {what} by Chicago graphic designer Nathalie Gribinski. {p['summary']}"
        if len(desc) > 160:
            desc = f"{p['title']}: {what} by Nathalie Gribinski. {p['summary']}"
        url = f"{site['url']}/work/{p['slug']}/"
        work_ld = {"@context": "https://schema.org", "@type": "CreativeWork", "name": p["title"], "headline": f"{p['title']}: {what}",
                   "description": p["summary"], "url": url, "genre": p["deliverable"], "about": p["industry"],
                   "creator": {"@type": "Person", "@id": PERSON_ID, "name": site["name"], "url": site["url"] + "/about/"},
                   "image": [abs_url(im["src"]) for im in p["images"]][:6] or [abs_img(p["thumb"]["src"])],
                   "inLanguage": "en", "isPartOf": {"@type": "CollectionPage", "url": f"{site['url']}/work/{cat['id']}/"}}
        write(f"work/{p['slug']}/index.html", page(p["title"], body, root, current="work", path=f"work/{p['slug']}/", image=p["thumb"]["src"], logo=p["thumb"].get("fit") == "contain",
              full_title=f"{p['title']}: {what}" + (f" | {site['name']}" if len(p['title'] + what + site['name']) < 60 else ""), image_alt=f"{p['title']}, {what}", og_type="article",
              extra_head=ld(work_ld, breadcrumbs(("Work", "work/"), (cat["name"], f"work/{cat['id']}/"), (p["title"], f"work/{p['slug']}/"))),
              description=desc))


# ---------- About ----------
def build_about():
    root = "../"
    a = site["about"]
    steps = "".join(f'<li><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p></li>' for s in a["process"])
    tq = "".join(quote_block(t) for t in site["testimonials"])
    body = f"""<section class="page-head">
  <div class="wrap about">
    <div class="about-text">
      <h1>About</h1>
      <p class="lead">{e(a['lead'])}</p>
      <div class="about-more">
      {''.join(f'<p>{e(t)}</p>' for t in a['body'])}
      <p><a class="btn" href="{link(root, 'contact/#start')}">Start a project</a></p>
      </div>
    </div>
    <a class="portrait-link" href="{link(root, 'contact/#me')}" aria-label="Contact Nathalie"><img class="portrait" id="me" src="{img_url(a['portrait']['src'], root, 1000)}" alt="{e(a['portrait']['alt'])}"></a>
  </div>
</section>
<section class="section section-tint">
  <div class="wrap">
    <div class="section-head"><h2>How I work</h2></div>
    <ol class="process">{steps}</ol>
  </div>
</section>
<section class="section" id="testimonials">
  <div class="wrap">
    <div class="section-head"><h2>Testimonials</h2></div>
    <div class="masonry">{tq}</div>
  </div>
</section>
{cta(root)}"""
    about_ld = {"@context": "https://schema.org", "@type": "AboutPage", "url": f"{site['url']}/about/",
                "mainEntity": dict(person(), worksFor=business())}
    write("about/index.html", page("About", body, root, current="about", path="about/", image=site["about"]["portrait"]["src"],
          full_title=f"About {site['name']} | Chicago graphic designer & illustrator", image_alt=site["about"]["portrait"]["alt"],
          extra_head=ld(about_ld, breadcrumbs(("About", "about/"))),
          description="Nathalie Gribinski is a Chicago graphic designer and illustrator with 20+ years of experience, originally from Paris."))


# ---------- Contact ----------
def build_contact():
    root = "../"
    # a "book a call" link appears once site.json has one (e.g. a Calendly address)
    booking = (f', <a href="{e(site["booking"])}" rel="noopener" target="_blank">book a 15-minute call</a>'
               if site.get("booking") else "")
    body = f"""<section class="page-head">
  <div class="wrap contact">
    <div class="contact-text">
      <h1>Let's talk about your project</h1>
      <p class="lead">Tell me a little about what you need, and we can take it from there.</p>
      <div class="contact-more">
        <a class="portrait-link" href="{link(root, 'about/#me')}" aria-label="About Nathalie"><img class="contact-photo" id="me" src="{img_url('a7e42cad-local/nathalie-portrait.jpg', root, 1000)}" alt="Nathalie Gribinski" loading="lazy"></a>
        <p>My email: <a href="mailto:{e(site['email'])}">{e(site['email'])}</a>.</p>
        {f'<p>My phone: <a href="tel:+1{site["phone"].replace(" ", "")}">{e(site["phone"])}</a></p>' if site.get("phone") else ''}
        <p>Based in {e(site['location'])}, working with clients anywhere.</p>
      </div>
    </div>
    <form class="form" id="start" action="mailto:{e(site['email'])}" method="post" enctype="text/plain">
      <h2>Tell me about your project</h2>
      {'<p class="form-intro">Press Send and your message comes straight to me. No email app needed. I&#8217;ll reply by email or phone, whichever you give me.</p>' if site.get('form_endpoint') else ''}
      <label>Your name<input name="name" autocomplete="name" required></label>
      <p class="form-hint" id="reach-hint">Please leave your email, your phone number, or both.</p>
      <div class="row">
        <label>Your email<input name="email" type="email" autocomplete="email" aria-describedby="reach-hint"></label>
        <label>Or your phone<input name="phone" type="tel" autocomplete="tel" aria-describedby="reach-hint"></label>
      </div>
      <label>When do you need it?<input name="when" placeholder="e.g. by March, or no rush"></label>
      <label>Project title<input name="title" placeholder="e.g. Logo for a new bakery"></label>
      <label>A few words about the project<textarea name="message" rows="5" placeholder="What it's for, who it's for, and anything you already have (a logo, text, photos)." required></textarea></label>
      <button class="btn" type="submit">Send</button>
      <p class="form-status" id="form-status" role="status" tabindex="-1" hidden></p>
      <p class="small">{'' if site.get('form_endpoint') else 'This opens your email app with your message ready to send. '}You can also write to <a href="mailto:{e(site['email'])}">{e(site['email'])}</a>{booking}, or connect on <a href="{e(site['linkedin'])}" rel="noopener">LinkedIn</a>.</p>
    </form>
    <script>
    // "Start a project" (top menu and buttons) lands here: bring the form into view and put the cursor in it
    function startHere() {{
      if (location.hash !== '#start') return;
      var f = document.getElementById('start');
      f.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
      f.classList.remove('flash'); void f.offsetWidth; f.classList.add('flash');
      setTimeout(function () {{ f.querySelector('[name=name]').focus({{ preventScroll: true }}); }}, 400);
    }}
    window.addEventListener('hashchange', startHere);
    startHere();
    // clicking it again while already here still brings back the form
    document.querySelectorAll('a[href$="#start"]').forEach(function (a) {{
      a.addEventListener('click', function (ev) {{ if (location.hash === '#start') {{ ev.preventDefault(); startHere(); }} }});
    }});
    document.getElementById('start').addEventListener('submit', function (ev) {{
      ev.preventDefault();
      var f = ev.target, v = function (n) {{ return f.elements[n].value.trim(); }};
      if (!v('email') && !v('phone')) {{
        var em = f.elements['email'];
        em.setCustomValidity('Please leave your email or your phone number so I can reply.');
        em.reportValidity();
        em.addEventListener('input', function () {{ em.setCustomValidity(''); }}, {{ once: true }});
        f.elements['phone'].addEventListener('input', function () {{ em.setCustomValidity(''); }}, {{ once: true }});
        return;
      }}
      var body = 'Name: ' + v('name') + '\\nEmail: ' + (v('email') || '-') + '\\nPhone: ' + (v('phone') || '-') +
                 '\\nTiming: ' + (v('when') || '-') + '\\nProject title: ' + (v('title') || '-') + '\\n\\n' + v('message');
      var subject = 'New project from ' + v('name') + (v('title') ? ': ' + v('title') : '');
      function byEmailApp() {{
        location.href = 'mailto:{e(site['email'])}?subject=' + encodeURIComponent(subject) +
                        '&body=' + encodeURIComponent(body);
      }}
      var endpoint = {json.dumps(site.get('form_endpoint', ''))};
      if (!endpoint) return byEmailApp();
      // the message goes straight to Nathalie's inbox; if that fails, fall back to the email app
      var btn = f.querySelector('button[type=submit]'), note = document.getElementById('form-status');
      btn.disabled = true; btn.textContent = 'Sending…';
      var data = new FormData(f);
      if (!v('email')) data.delete('email');
      if (!v('phone')) data.delete('phone');
      data.append('_subject', subject);
      fetch(endpoint, {{ method: 'POST', body: data, headers: {{ 'Accept': 'application/json' }} }})
        .then(function (r) {{ if (!r.ok) throw new Error(r.status); }})
        .then(function () {{
          f.reset(); btn.textContent = 'Sent';
          note.textContent = 'Thank you! Your message is on its way, and I\\u2019ll reply soon.';
          note.hidden = false; note.focus();
        }})
        .catch(function () {{ btn.disabled = false; btn.textContent = 'Send'; byEmailApp(); }});
    }});
    </script>
  </div>
</section>"""
    contact_ld = {"@context": "https://schema.org", "@type": "ContactPage", "url": f"{site['url']}/contact/",
                  "mainEntity": business()}
    write("contact/index.html", page("Contact", body, root, current="contact", path="contact/",
          full_title=f"Contact {site['name']}, Chicago graphic designer",
          extra_head=ld(contact_ld, breadcrumbs(("Contact", "contact/"))),
          description="Contact Chicago graphic designer Nathalie Gribinski about branding, print, advertising or illustration."))


def build_404():
    write("404.html", page("Page not found", """<section class="page-head"><div class="wrap narrow">
<h1>Page not found</h1><p class="lead">That page has moved or no longer exists.</p>
<p><a class="btn" href="/work/">See my work</a></p></div></section>""", "/", index=False,
          description="That page has moved or no longer exists. See the work of Chicago graphic designer Nathalie Gribinski."))


def redirect_page(target):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>This page has moved</title><link rel="canonical" href="{target}">
<meta http-equiv="refresh" content="0; url={target}"><meta name="robots" content="noindex"></head>
<body><p>This page has moved to <a href="{target}">{target}</a>.</p></body></html>"""


def build_redirects():
    """Old Squarespace addresses keep working: each one becomes a tiny page that forwards to the new page."""
    moves = {"branding": "work/branding/", "marketing": "work/marketing/",
             "advertisingnew": "work/advertising/", "illustrations": "work/illustration/",
             "testimonials": "about/#testimonials"}
    for old in ["new-page-1-3", "new-page-1-4-2-1", "new-page-3-1", "new-page-1-4", "new-page-5-1", "new-page-96-1"]:
        moves[old] = "work/"  # broken links from the old home page carousel
    for p in projects:
        for old in p.get("old", []):
            moves[old] = f"work/{p['slug']}/"
    for old, new in moves.items():
        write(f"{old}/index.html", redirect_page("../" + new))
    # sitemap: every page, with its pictures, so Google finds them (also in Google Images)
    pics = {"": [site["hero"]["image"]["src"]], "about/": [site["about"]["portrait"]["src"]],
            "work/": [], "contact/": []}
    for c in categories:
        pics[f"work/{c['id']}/"] = []
    for p in projects:
        pics[f"work/{p['slug']}/"] = [im["src"] for im in p["images"]]
    sm = "".join(f"\n<url><loc>{site['url']}/{u}</loc>"
                 + "".join(f"<image:image><image:loc>{e(abs_url(src))}</image:loc></image:image>" for src in srcs)
                 + "</url>" for u, srcs in pics.items())
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                                     f'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">{sm}\n</urlset>\n')
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n")
    (OUT / ".nojekyll").write_text("")


if __name__ == "__main__":
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")
    if (ROOT / "images").exists():
        # publish only the small web versions when they exist, plus any originals that don't have one
        web = ROOT / "images" / "web"
        for f in (ROOT / "images").iterdir():
            if f.is_file() and not (web / (f.stem + ".webp")).exists():
                (OUT / "images").mkdir(exist_ok=True)
                shutil.copy2(f, OUT / "images" / f.name)
        if web.exists():
            shutil.copytree(web, OUT / "images" / "web")
    build_home(); build_work(); build_categories(); build_projects(); build_about(); build_contact(); build_404(); build_redirects()
    print(f"Built {len(projects)} projects into {OUT.name}/")
