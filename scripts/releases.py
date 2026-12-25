"""Writes releases.json and feed.xml: the newest build of each app, and what changed in the builds worth reading about.

Run by GitHub Actions with its token, so the website never calls the GitHub API from visitors' browsers.
Both files depend only on the releases themselves, so nothing changes until a release does. If GitHub can't
be reached this stops before writing anything.

Release notes are treated as plain text from a stranger: Markdown is flattened here, and the website and
the feed only ever show the result as text.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape, quoteattr

ORG = os.environ.get("GITHUB_REPOSITORY_OWNER", "ShoalApps")
SITE = f"https://{ORG.lower()}.github.io/"
# The order the website shows them in, by repository. Each release's download is <file>.apk, with copies
# under the app's older names for phones that still look for those.
APPS = {"squill": "CuttleNotes", "angelfish": "CuttleTube", "butterflyfish": "CuttleFeed", "shoal": "Cuttle Apps"}
OLD_FILES = {"squill": "Squill.apk", "angelfish": "Angelfish.apk", "butterflyfish": "Butterflyfish.apk", "shoal": "Shoal.apk"}
MAX_NOTES = 12
MAX_TEXT = 600

# Lines written by the automatic updates, which mean nothing to someone using the app.
ROUTINE = re.compile(
    r"""^(?:
        bump\s+(?:the\s+)?\S+(?:\s+group\b|\s+from\b|\s+to\b|\s+and\b)   # Dependabot
      | (?:chore|ci|build|test|docs|refactor|style)(?:\([^)]*\))?!?:\s
      | follow\s+\S+\s+(?:[0-9a-f]{7,40}|v?\d[\w.+-]*)\.?$               # Follow NewPipeExtractor <hash>, Follow VacuumTube v2.1.1
      | update\s+dependency\s
      | merge\s+(?:pull\s+request|(?:remote-tracking\s+)?branch|(?:origin/)?main|\#\d+)\b
      | revert\s+"
      | install\s+\S+\.apk\b
    )""", re.I | re.X)


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    for wait in (5, 20, None):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except (urllib.error.URLError, TimeoutError) as error:
            refused = isinstance(error, urllib.error.HTTPError) and error.code < 500
            if refused or wait is None:
                sys.exit(f"{url}: {error}")
            time.sleep(wait)


def plain(text):
    """Markdown to one line of plain text, without the control characters XML can't hold."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text).replace("`", "")
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT].rsplit(" ", 1)[0] + "…"


def news(body):
    """The bullets under "## What's new", without the routine ones."""
    bullets = []
    inside = open_bullet = False
    for line in (body or "").splitlines():
        if re.match(r"#{1,6}\s", line):
            inside = bool(re.match(r"#{1,6}\s+what[’']s new\b", line, re.I))
            open_bullet = False
        elif inside and (bullet := re.match(r"\s*[-*+]\s+(.+)", line)):
            bullets.append(bullet[1])
            open_bullet = True
        elif open_bullet and line.strip():
            bullets[-1] += " " + line.strip()
        else:
            open_bullet = False

    items = []
    for bullet in bullets:
        titled = re.match(r"\*\*(.+?)\*\*\s*(?:[—–:-]\s*)?(.*)", bullet)
        title, text = (plain(titled[1]), plain(titled[2])) if titled else ("", plain(bullet))
        if not (title or text) or ROUTINE.match(title or text):
            continue
        items.append({"title": title, "body": text} if title else {"body": text})
    return items


def asset(found):
    digest = found.get("digest") or ""
    url = found["browser_download_url"]
    if not url.startswith(f"https://github.com/{ORG}/"):
        sys.exit(f"Unexpected download address: {url}")
    return {
        "size": found["size"],
        "sha256": digest[7:] if re.fullmatch(r"sha256:[0-9a-f]{64}", digest) else None,
        "url": url,
    }


def collect(slug, name):
    api = f"https://api.github.com/repos/{ORG}/{slug}/releases"
    builds = []
    for release in get(f"{api}?per_page=100"):
        tag = re.fullmatch(r"build-(\d+)", release["tag_name"])
        if tag and not release["draft"] and not release["prerelease"]:
            builds.append((int(tag[1]), release))
    # GitHub sorts these by the age of the commit, so build 99 can come before build 100.
    builds.sort(key=lambda pair: pair[0], reverse=True)

    latest = None
    for build, release in builds:
        # A release whose APK is still uploading isn't the newest anyone can install.
        ready = {a["name"]: a for a in release["assets"] if a["state"] == "uploaded"}
        apk = ready.get(f"{name.replace(' ', '')}.apk") or ready.get(OLD_FILES[slug])
        if apk:
            latest = {"build": build, "date": release["published_at"], **asset(apk), "page": release["html_url"]}
            # A much smaller file for the processor nearly every phone has. The one above installs on anything.
            if small := ready.get(f"{name.replace(' ', '')}-arm64-v8a.apk"):
                latest["phone"] = asset(small)
            break
    if not latest:
        sys.exit(f"No {name}.apk in any release of {slug}")

    # Some releases repeat the notes of the ones before them. Each change belongs to the build that first had it.
    notes = []
    before = set()
    for build, release in reversed(builds):
        items = news(release["body"]) if build <= latest["build"] else []
        if not items:
            continue
        fresh = [item for item in items if item.get("title", item["body"]).lower() not in before]
        before = {item.get("title", item["body"]).lower() for item in items}
        if fresh:
            notes.append({"build": build, "date": release["published_at"], "page": release["html_url"], "items": fresh})
    notes.reverse()
    app = {"name": name, "latest": latest}
    if slug == "squill":
        desktop = get(f"{api}/tags/desktop-latest")
        app["desktop"] = [{"name": a["name"], **asset(a)}
                          for a in sorted(desktop["assets"], key=lambda a: a["name"]) if a["state"] == "uploaded"]
    app["notes"] = notes[:MAX_NOTES]
    return app


def feed(apps):
    entries = sorted(((note["date"], slug, app["name"], note) for slug, app in apps.items() for note in app["notes"]),
                     key=lambda entry: (entry[0], entry[1], entry[3]["build"]), reverse=True)
    # With no notes at all, the newest build is the last time anything happened.
    updated = entries[0][0] if entries else max(app["latest"]["date"] for app in apps.values())
    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en-GB">',
        "  <title>What's new in the Cuttle apps</title>",
        "  <subtitle>Changes worth knowing about in CuttleNotes, CuttleTube, CuttleFeed and Cuttle Apps.</subtitle>",
        f"  <id>{SITE}feed.xml</id>",
        f'  <link rel="self" type="application/atom+xml" href="{SITE}feed.xml"/>',
        f'  <link rel="alternate" type="text/html" href="{SITE}news.html"/>',
        f"  <icon>{SITE}logo.svg</icon>",
        f"  <updated>{updated}</updated>",
        "  <author><name>Cuttle Apps</name></author>",
    ]
    for date, slug, name, note in entries:
        # The content is HTML inside XML, so the text in it is escaped twice.
        html = "<ul>" + "".join(
            "<li>" + " ".join(part for part in (
                f"<strong>{escape(item['title'])}{':' if item['body'] else ''}</strong>" if "title" in item else "",
                escape(item["body"])) if part) + "</li>"
            for item in note["items"]) + "</ul>"
        out += [
            "  <entry>",
            f"    <title>{escape(name)} build {note['build']}</title>",
            f"    <id>tag:shoalapps.github.io,2026:{slug}/build-{note['build']}</id>",
            f"    <link rel=\"alternate\" type=\"text/html\" href={quoteattr(note['page'])}/>",
            f"    <published>{date}</published>",
            f"    <updated>{date}</updated>",
            f"    <category term={quoteattr(slug)} label={quoteattr(name)}/>",
            f'    <content type="html">{escape(html)}</content>',
            "  </entry>",
        ]
    return "\n".join(out + ["</feed>", ""])


apps = {slug: collect(slug, name) for slug, name in APPS.items()}
atom = feed(apps)
with open("releases.json", "w", encoding="utf-8") as out:
    json.dump(apps, out, indent=2, ensure_ascii=False)
    out.write("\n")
with open("feed.xml", "w", encoding="utf-8") as out:
    out.write(atom)
print(", ".join(f"{app['name']} {app['latest']['build']} ({len(app['notes'])} with notes)" for app in apps.values()))
