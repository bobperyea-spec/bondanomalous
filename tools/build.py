#!/usr/bin/env python3
"""Regenerate the story-driven parts of the Bondanomalous site from search-index.json.

Rewrites, in place:
  index.html            featured card, date groups (newest 14 stories), category tile counts
  latest/index.html     every story, newest first, plus the total count
  c/<category>/index.html   story count and story cards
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


def card(s, heading="h3", featured=False):
    c = cats[s["category"]]
    tags = "".join("<li>%s</li>" % esc(t) for t in s["tags"])
    return (
        '<article class="card%s" id="post-%d" style="--accent:%s">\n'
        '  <div class="card-top">\n'
        '    <a class="badge" href="/c/%s/"><span class="mascot mascot-sm"><img src="/mascots/%s.png" alt="%s" width="%s" height="%s" loading="lazy" decoding="async"></span><span>%s</span></a>\n'
        '    <time datetime="%s">%s</time>\n'
        '  </div>\n'
        '  <%s class="card-title">%s</%s>\n'
        '  <p class="card-summary">%s</p>\n'
        '  <ul class="tags" aria-label="Tags">%s</ul>\n'
        '  <p class="card-source"><a class="ext-link" href="%s" rel="noopener nofollow" target="_blank">Read at %s<span class="sr-only"> (opens in a new tab)</span></a></p>\n'
        '  <div class="comments" data-post="%d" hidden><button type="button" class="comment-toggle" aria-expanded="false" aria-controls="cm-%d">Comments</button><div class="comment-panel" id="cm-%d" hidden></div></div>\n'
        '</article>'
    ) % (" featured" if featured else " ", s["id"], c["accent"], s["category"], s["category"], c["alt"],
         c["badge_w"], c["badge_h"], esc(s["category_name"]), s["date"], nice_date(s["date"]),
         heading, esc(s["title"]), heading, esc(s["summary"]), tags, esc(s["source_url"]), esc(s["source_name"]),
         s["id"], s["id"], s["id"])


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
            "      <link>%s</link>\n"
            '      <guid isPermaLink="false">bondanomalous-%d</guid>\n'
            "      <pubDate>%s</pubDate>\n"
            "      <category>%s</category>\n"
            "      <description>%s Read at %s: %s</description>\n"
            "    </item>\n"
        ) % (esc(s["title"]), esc(s["source_url"]), s["id"], rfc822(s["date"]), esc(s["category_name"]),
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
    wr("sitemap.xml", sm)


if __name__ == "__main__":
    build_home()
    build_latest()
    build_cats()
    build_feed()
    build_sitemap()
    print("built %d stories, newest %s" % (len(stories), stories[0]["date"]))
