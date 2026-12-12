#!/usr/bin/env python3
"""Tell IndexNow (Bing, Yandex and others) which Bondanomalous URLs are new or changed.

Run after tools/build.py and after the site is deployed:
    python3 tools/indexnow.py            # URLs with today's lastmod in sitemap.xml
    python3 tools/indexnow.py --all      # every URL in the sitemap
"""
import glob, json, os, re, sys, datetime, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "bondanomalous.com"
keyfile = [p for p in glob.glob(os.path.join(ROOT, "*.txt")) if re.fullmatch(r"[0-9a-f]{32}\.txt", os.path.basename(p))][0]
KEY = os.path.basename(keyfile)[:-4]

sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
entries = re.findall(r"<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>", sm, re.S)
today = datetime.date.today().isoformat()
urls = [u for u, d in entries if "--all" in sys.argv or d.startswith(today)]
if not urls:
    print("Nothing changed today; nothing to submit."); sys.exit(0)

body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt", "urlList": urls}).encode()
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
with urllib.request.urlopen(req) as r:
    print(f"IndexNow accepted {len(urls)} URLs (HTTP {r.status})")
