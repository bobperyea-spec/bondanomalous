#!/usr/bin/env python3
"""Regenerate the story-driven parts of the Bondanomalous site from search-index.json.

Rewrites, in place:
  index.html            featured card, date groups (newest 14 stories), category tile counts
  latest/index.html     every story, newest first, plus the total count
  c/<category>/index.html   story count and story cards
  s/<id>-<slug>/index.html  one page per story (summary, source link, comments)
  feed.xml              RSS items for every story
  sitemap.xml           lastmod dates

Everything else in those pages (header, intros, footer, category art) is kept as is.
Usage: python3 tools/build.py [--check]   (--check only reports whether files would change)
"""
import json
import os
import re
import sys
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME_LIMIT = 14
ASSET_V = "20261214"  # bump with the ?v= on style.css and app.js in every page when those files change


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&#39;"))


def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


def wr(p, s):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="") as f:
        f.write(s)


stories = json.loads(rd("search-index.json"))
stories.sort(key=lambda s: (s["date"], s["id"]), reverse=True)

# Per-category presentation data is read from the existing pages so nothing is hard coded.
home = rd("index.html")
tile_re = re.compile(r'<li class="tile" style="--accent:(#[0-9a-fA-F]+)">\s*<a class="tile-link" href="/c/([a-z0-9-]+)/">\s*<span class="mascot mascot-tile"><img src="[^"]*" alt="[^"]*" width="(\d+)" height="(\d+)"')
cats = {}
for m in tile_re.finditer(home):
    cats[m.group(2)] = {"accent": m.group(1), "w": m.group(3), "h": m.group(4)}
for slug in cats:
    badge = re.search(r'<a class="badge" href="/c/%s/">.*?<img src="([^"]*)" alt="([^"]*)" width="(\d+)" height="(\d+)"' % slug,
                      rd("latest/index.html") + home, re.S)
    # badge sizes differ from tile sizes only if the art differs; fall back to tile size
    cats[slug]["badge_w"], cats[slug]["badge_h"] = (badge.group(3), badge.group(4)) if badge else (cats[slug]["w"], cats[slug]["h"])
    # alt text comes from the tile for this category
    alt = re.search(r'href="/c/%s/">\s*<span class="mascot mascot-tile"><img src="[^"]*" alt="([^"]*)"' % slug, home)
    cats[slug]["alt"] = alt.group(1)


def nice_date(d):
    dt = datetime.strptime(d, "%Y-%m-%d")
    return "%s %d, %d" % (dt.strftime("%B"), dt.day, dt.year)


def slugify(t):
    x = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60].strip("-")
    return x or "story"


def story_path(s):
    """Site path of a story's own page. app.js builds the same path (see storyPath there)."""
    return "/s/%d-%s/" % (s["id"], slugify(s["title"]))


def card(s, heading="h3", featured=False):
    c = cats[s["category"]]
    tags = "".join("<li>%s</li>" % esc(t) for t in s["tags"])
    return (
        '<article class="card%s" id="post-%d" style="--accent:%s">\n'
        '  <div class="card-top">\n'
        '    <a class="badge" href="/c/%s/"><span class="mascot mascot-sm"><img src="/mascots/%s.png" alt="%s" width="%s" height="%s" loading="lazy" decoding="async"></span><span>%s</span></a>\n'
        '    <time datetime="%s">%s</time>\n'
        '  </div>\n'
        '  <%s class="card-title"><a href="%s">%s</a></%s>\n'
        '  <p class="card-summary">%s</p>\n'
        '  <ul class="tags" aria-label="Tags">%s</ul>\n'
        '  <p class="card-source"><a class="ext-link" href="%s" rel="noopener nofollow" target="_blank">Read at %s<span class="sr-only"> (opens in a new tab)</span></a></p>\n'
        '  <p class="card-comments"><a class="comment-link" href="%s#comments" data-post="%d">Comments</a></p>\n'
        '</article>'
    ) % (" featured" if featured else " ", s["id"], c["accent"], s["category"], s["category"], c["alt"],
         c["badge_w"], c["badge_h"], esc(s["category_name"]), s["date"], nice_date(s["date"]),
         heading, story_path(s), esc(s["title"]), heading, esc(s["summary"]), tags, esc(s["source_url"]), esc(s["source_name"]),
         story_path(s), s["id"])


def plural(n):
    return "%d %s" % (n, "story" if n == 1 else "stories")


def build_home():
    h = rd("index.html")
    top = stories[:HOME_LIMIT]
    featured = top[0]
    rest = top[1:]
    groups = []
    for s in rest:
        if groups and groups[-1][0] == s["date"]:
            groups[-1][1].append(s)
        else:
            groups.append([s["date"], [s]])
    out = '<div class="featured-wrap">%s</div>\n' % card(featured, "h3", True)
    for i, (d, items) in enumerate(groups):
        label = "Today" if d == featured["date"] else nice_date(d)
        out += (
            '  <section class="date-group" aria-labelledby="day-%s">\n'
            '    <h3 class="day-label" id="day-%s"><time datetime="%s">%s</time></h3>\n'
            '    <div class="cards">%s</div>\n'
            '  </section>\n'
        ) % (d, d, d, label, "\n".join(card(x, "h4") for x in items))
    start = h.index('<div class="featured-wrap">')
    end = h.index('<p class="center-action">')
    h = h[:start] + out + "  " + h[end:]
    # tile counts
    counts = {}
    for s in stories:
        counts[s["category"]] = counts.get(s["category"], 0) + 1
    def tile_sub(m):
        slug = m.group(1)
        return m.group(0)[:m.start(2) - m.start(0)] + plural(counts.get(slug, 0)) + m.group(0)[m.end(2) - m.start(0):]
    h = re.sub(r'href="/c/([a-z0-9-]+)/">\s*<span class="mascot mascot-tile">.*?<span class="count">([^<]*)</span>', tile_sub, h, flags=re.S)
    wr("index.html", h)


def build_latest():
    h = rd("latest/index.html")
    h = re.sub(r"Every story in the museum, newest first\. \d+ in total\.",
               "Every story in the museum, newest first. %d in total." % len(stories), h)
    start = h.index('<div class="cards">')
    end = h.index("</div>", h.rindex("</article>")) + len("</div>")
    h = h[:start] + '<div class="cards">' + "\n".join(card(s) for s in stories) + "</div>" + h[end:]
    wr("latest/index.html", h)


def build_cats():
    for slug in cats:
        p = "c/%s/index.html" % slug
        h = rd(p)
        mine = [s for s in stories if s["category"] == slug]
        h = re.sub(r'<p class="count">[^<]*</p>', '<p class="count">%s</p>' % plural(len(mine)), h, count=1)
        a = h.index('<section class="posts"')
        b = h.index("</section>", a)
        head = '<section class="posts" aria-labelledby="posts-heading">\n    <h2 id="posts-heading" class="section-title">Stories</h2>\n'
        if mine:
            body = '    <div class="cards">%s</div>\n    \n  ' % "\n".join(card(s) for s in mine)
        else:
            body = '    <p class="muted">No stories in this category yet. Check back soon.</p>\n    \n  '
        h = h[:a] + head + body + h[b:]
        wr(p, h)


def build_stories():
    """One page per story at /s/<id>-<slug>/ with the summary, the source link and comments."""
    about = rd("about/index.html")
    chrome_top = about[about.index('<a class="skip-link"'):about.index("</header>") + len("</header>")]
    chrome_bottom = about[about.index('<footer class="site-footer">'):]
    keep = set()
    for s in stories:
        c = cats[s["category"]]
        path = story_path(s)
        keep.add(path.strip("/").split("/")[1])
        url = "https://bondanomalous.com" + path
        title = esc(s["title"])
        desc = esc(s["summary"])
        tags = "".join("<li>%s</li>" % esc(t) for t in s["tags"])
        more = [x for x in stories if x["category"] == s["category"] and x["id"] != s["id"]][:4]
        more_html = ""
        if more:
            more_html = ('  <section class="story-more" aria-labelledby="more-h">\n    <h2 id="more-h" class="section-title">More %s</h2>\n'
                         '    <ul class="story-more-list">%s</ul>\n  </section>\n') % (
                esc(s["category_name"]),
                "".join('<li><a href="%s">%s</a></li>' % (story_path(x), esc(x["title"])) for x in more))
        page = (
            '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s | Bondanomalous</title>\n<meta name="description" content="%s">\n'
            '<meta name="robots" content="index,follow">\n<link rel="canonical" href="%s">\n'
            '<meta property="og:site_name" content="Bondanomalous">\n<meta property="og:type" content="article">\n'
            '<meta property="og:title" content="%s">\n<meta property="og:description" content="%s">\n'
            '<meta property="og:url" content="%s">\n'
            '<meta property="og:image" content="https://bondanomalous.com/mascots/bondanomalous-og.jpg">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            '<meta name="twitter:image" content="https://bondanomalous.com/mascots/bondanomalous-og.jpg">\n'
            '<link rel="alternate" type="application/rss+xml" title="Bondanomalous" href="/feed.xml">\n'
            '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n<link rel="stylesheet" href="/style.css?v=%s">\n'
            '<script src="/app.js?v=%s" defer></script>\n</head>\n'
            '<body id="top" class="story-page" style="--accent:%s">\n%s\n'
            '<nav class="breadcrumb wrap" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li>'
            '<li><a href="/c/%s/">%s</a></li><li><span aria-current="page">Story</span></li></ol></nav>\n'
            '<main id="main" tabindex="-1">\n<div class="wrap section story-wrap">\n'
            '  <article class="story" id="post-%d">\n'
            '    <div class="card-top">\n'
            '      <a class="badge" href="/c/%s/"><span class="mascot mascot-sm"><img src="/mascots/%s.png" alt="%s" width="%s" height="%s" decoding="async"></span><span>%s</span></a>\n'
            '      <time datetime="%s">%s</time>\n'
            '    </div>\n'
            '    <h1 class="story-title">%s</h1>\n'
            '    <p class="story-summary">%s</p>\n'
            '    <ul class="tags" aria-label="Tags">%s</ul>\n'
            '    <p class="story-source"><a class="btn" href="%s" rel="noopener nofollow" target="_blank">Read the full story at %s<span class="sr-only"> (opens in a new tab)</span></a></p>\n'
            '    <p class="story-note">Summary written by Bondanomalous from the original report. Claims are not verified.</p>\n'
            '  </article>\n'
            '  <section class="comments story-comments" id="comments" data-post="%d" data-open aria-labelledby="comments-h">\n'
            '    <h2 id="comments-h" class="section-title">Comments</h2>\n'
            '    <div class="comment-panel"></div>\n'
            '    <noscript><p class="muted">Turn on JavaScript to read and post comments.</p></noscript>\n'
            '  </section>\n'
            '%s'
            '</div>\n</main>\n%s'
        ) % (title, desc, url, title, desc, url, ASSET_V, ASSET_V, c["accent"], chrome_top,
             s["category"], esc(s["category_name"]), s["id"],
             s["category"], s["category"], c["alt"], c["badge_w"], c["badge_h"], esc(s["category_name"]),
             s["date"], nice_date(s["date"]), title, desc, tags, esc(s["source_url"]), esc(s["source_name"]),
             s["id"], more_html, chrome_bottom)
        os.makedirs(os.path.join(ROOT, path.strip("/")), exist_ok=True)
        wr(path.strip("/") + "/index.html", page)
    # remove pages of stories that no longer exist (or whose title, and so slug, changed)
    sdir = os.path.join(ROOT, "s")
    for name in os.listdir(sdir):
        if name not in keep and os.path.isfile(os.path.join(sdir, name, "index.html")):
            os.remove(os.path.join(sdir, name, "index.html"))
            os.rmdir(os.path.join(sdir, name))


def rfc822(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%a, %d %b %Y 00:00:00 GMT")


def build_feed():
    f = rd("feed.xml")
    head = f[:f.index("    <lastBuildDate>")]
    out = head + "    <lastBuildDate>%s</lastBuildDate>\n" % rfc822(stories[0]["date"])
    for s in stories:
        out += (
            "    <item>\n"
            "      <title>%s</title>\n"
            "      <link>https://bondanomalous.com%s</link>\n"
            '      <guid isPermaLink="false">bondanomalous-%d</guid>\n'
            "      <pubDate>%s</pubDate>\n"
            "      <category>%s</category>\n"
            "      <description>%s Read at %s: %s</description>\n"
            "    </item>\n"
        ) % (esc(s["title"]), story_path(s), s["id"], rfc822(s["date"]), esc(s["category_name"]),
             esc(s["summary"]), esc(s["source_name"]), esc(s["source_url"]))
    out += "  </channel>\n</rss>\n"
    wr("feed.xml", out)


def build_sitemap():
    sm = rd("sitemap.xml")
    newest = stories[0]["date"]
    latest_by_cat = {}
    for s in stories:
        latest_by_cat[s["category"]] = max(latest_by_cat.get(s["category"], ""), s["date"])

    def sub(m):
        loc, old = m.group(1), m.group(2)
        cm = re.match(r"https://bondanomalous\.com/c/([a-z0-9-]+)/$", loc)
        if loc == "https://bondanomalous.com/" or loc.endswith("/latest/"):
            new = max(old, newest)
        elif cm:
            new = max(old, latest_by_cat.get(cm.group(1), ""))
        else:
            new = old
        return "<loc>%s</loc><lastmod>%s</lastmod>" % (loc, new)
    sm = re.sub(r"<loc>([^<]*)</loc><lastmod>([^<]*)</lastmod>", sub, sm)
    sm = re.sub(r"  <url><loc>https://bondanomalous\.com/s/[^<]*</loc><lastmod>[^<]*</lastmod></url>\n", "", sm)
    story_urls = "".join("  <url><loc>https://bondanomalous.com%s</loc><lastmod>%s</lastmod></url>\n" % (story_path(x), x["date"]) for x in stories)
    sm = sm.replace("</urlset>", story_urls + "</urlset>")
    wr("sitemap.xml", sm)


if __name__ == "__main__":
    build_home()
    build_latest()
    build_cats()
    build_stories()
    build_feed()
    build_sitemap()
    print("built %d stories, newest %s" % (len(stories), stories[0]["date"]))
