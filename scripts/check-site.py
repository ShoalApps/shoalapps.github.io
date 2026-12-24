"""Checks the website before it's published: broken links, missing files, repeated ids and bad data.

Run `python3 scripts/check-site.py` from the repository's root. It needs nothing installed and never
goes online, so links to other websites aren't followed.
"""
import json
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://shoalapps.github.io/"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
problems = []


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.name = path.name
        self.ids, self.links, self.open, self.meta = set(), [], [], {}
        self.title, self.json, self.reading = "", [], None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()
        if self.open:
            self.problem(f"<{self.open[-1]}> is never closed")

    def problem(self, text):
        problems.append(f"{self.name}:{self.getpos()[0]}: {text}")

    def handle_starttag(self, tag, attrs):
        self.start(tag, dict(attrs))
        if tag not in VOID:
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.start(tag, dict(attrs))

    def start(self, tag, attrs):
        if (name := attrs.get("id")) is not None:
            if name in self.ids:
                self.problem(f'id "{name}" is used twice')
            self.ids.add(name)
        for attribute in ("href", "src"):
            if attrs.get(attribute):
                self.links.append((self.getpos()[0], attrs[attribute]))
        if tag == "img" and "alt" not in attrs:
            self.problem("a picture has no alt text")
        if tag == "meta":
            self.meta[attrs.get("name") or attrs.get("property")] = attrs.get("content")
        if tag == "title" and "svg" not in self.open:
            self.reading = "title"
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self.reading = "json"
            self.json.append("")

    def handle_endtag(self, tag):
        if tag in ("title", "script"):
            self.reading = None
        if tag in VOID:
            return
        if not self.open or self.open[-1] != tag:
            self.problem(f"</{tag}> doesn't match <{self.open[-1] if self.open else 'nothing'}>")
            if tag not in self.open:
                return
            while self.open[-1] != tag:
                self.open.pop()
        self.open.pop()

    def handle_data(self, data):
        if self.reading == "title":
            self.title += data
        elif self.reading == "json":
            self.json[-1] += data


pages = {path.name: Page(path) for path in sorted(ROOT.glob("*.html"))}

for name, page in pages.items():
    if not page.title.strip():
        problems.append(f"{name}: no title")
    if not page.meta.get("description"):
        problems.append(f"{name}: no description")
    for block in page.json:
        try:
            json.loads(block)
        except ValueError as error:
            problems.append(f"{name}: structured data isn't valid JSON: {error}")
    # GitHub Pages shows 404.html at any address, so relative links there would break.
    base = SITE + ("" if name == "index.html" else name)
    addresses = page.links + [(0, page.meta["og:image"])] if page.meta.get("og:image") else page.links
    for line, link in addresses:
        if name == "404.html" and not urlsplit(link).scheme and not link.startswith(("/", "#")):
            problems.append(f"{name}:{line}: {link} must start with /")
        url = urlsplit(urljoin(base, link))
        if f"{url.scheme}://{url.netloc}/" != SITE:
            if url.scheme == "http":
                problems.append(f"{name}:{line}: {link} isn't https")
            continue
        file = unquote(url.path).lstrip("/") or "index.html"
        if not (ROOT / file).is_file():
            problems.append(f"{name}:{line}: {link} doesn't exist")
        elif url.fragment and file in pages and unquote(url.fragment) not in pages[file].ids:
            # news.html takes an app's name after the #.
            if not (file == "news.html" and url.fragment in {"squill", "angelfish", "butterflyfish", "shoal"}):
                problems.append(f"{name}:{line}: {link} points at a missing section")

titles = [page.title for page in pages.values()]
for title in {title for title in titles if titles.count(title) > 1}:
    problems.append(f'more than one page is called "{title}"')

for path in [*ROOT.glob("*.json"), *ROOT.glob("oauth/*.json"), *ROOT.glob("assets/art/*.json"), ROOT / "site.webmanifest"]:
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        problems.append(f"{path.relative_to(ROOT)}: {error}")
for path in [*ROOT.glob("*.xml"), *ROOT.glob("*.svg"), *ROOT.glob("assets/**/*.svg")]:
    try:
        ET.parse(path)
    except ET.ParseError as error:
        problems.append(f"{path.relative_to(ROOT)}: {error}")

for problem in problems:
    print(problem)
print(f"{len(pages)} pages checked, {len(problems)} problem{'' if len(problems) == 1 else 's'}")
sys.exit(bool(problems))
