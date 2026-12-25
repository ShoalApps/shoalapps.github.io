#!/usr/bin/env python3
"""Takes the website's app screenshots on an Android emulator.

Usage: python3 scripts/take-screenshots.py <squill|angelfish|butterflyfish|shoal>

Installs the newest published APK, walks to each screen and saves full-size PNGs in out/.
The "Take screenshots" workflow runs it and puts small copies in shots/new/ on its branch.
Look at them, delete any that aren't good, then swap the rest in:
    python3 scripts/take-screenshots.py --use
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path("out")
PACKAGES = {
    "squill": "io.github.shoalapps.squill",
    "angelfish": "io.github.shoalapps.swordfish",
    "butterflyfish": "io.github.shoalapps.blobfish",
    "shoal": "io.github.shoalapps.shoal",
}
# Buttons that close what an app shows on its first start. Error reports are declined.
PROMPTS = ("Wait", "No thanks", "Skip", "Not now", "Let's dive in", "Done", "Got it")


def adb(*args, timeout=60):
    try:
        run = subprocess.run(["adb", *args], capture_output=True, timeout=timeout)
        return (run.stdout + run.stderr).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return ""


def shell(command, timeout=60):
    return adb("shell", command, timeout=timeout)


def nodes():
    """Everything on the screen, as (text, description, x, y)."""
    for _ in range(4):
        shell("rm -f /sdcard/ui.xml")
        shell("uiautomator dump /sdcard/ui.xml", 40)
        try:
            tree = ET.fromstring(shell("cat /sdcard/ui.xml"))
        except ET.ParseError:
            time.sleep(1.5)
            continue
        found = []
        for node in tree.iter("node"):
            box = [int(n) for n in re.findall(r"\d+", node.get("bounds", ""))]
            if len(box) == 4:
                found.append((node.get("text", ""), node.get("content-desc", ""), (box[0] + box[2]) // 2, (box[1] + box[3]) // 2))
        return found
    return []


def tap(label, exact=True, wait=2.5, lowest=False, tries=1):
    for attempt in range(tries):
        found = nodes()
        if lowest:
            found.sort(key=lambda n: -n[3])
        for text, described, x, y in found:
            if any(v == label if exact else label.lower() in v.lower() for v in (text, described) if v):
                shell(f"input tap {x} {y}")
                print(f"tapped {label!r}", flush=True)
                time.sleep(wait)
                return True
        if attempt + 1 < tries:
            time.sleep(2)
    print(f"no {label!r} on screen", flush=True)
    return False


def clear_prompts():
    """What's new, the error report question and so on come one after another, so look until none is left."""
    quiet = 0
    before = None
    for _ in range(12):
        shown = {v for text, described, _, _ in nodes() for v in (text, described)}
        button = next((b for b in PROMPTS if b in shown), None)
        if button and shown == before:
            return  # Pressing it did nothing, so it's only a word on the page.
        before = shown
        if button:
            quiet = 0
            tap(button)
        else:
            quiet += 1
            if quiet == 2:
                return
            time.sleep(2)


def shot(name):
    png = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout
    (OUT / f"{name}.png").write_bytes(png)
    words = " | ".join(text or described for text, described, _, _ in nodes() if text or described)
    (OUT / f"{name}.txt").write_text(words + "\n", encoding="utf-8")
    print(f"saved {name}: {words[:400]}", flush=True)


def squill():
    shot("squill-notes")
    tap("Graph", lowest=True, wait=6)
    shot("squill-graph")
    tap("Notes", lowest=True)
    if tap("Welcome", exact=False, wait=4):
        shot("squill-note")


def angelfish():
    # YouTube often won't play videos on GitHub's network. If the picture says so, keep the one the site has.
    shell(f"am start -a android.intent.action.VIEW -d 'https://www.youtube.com/watch?v=aircAruvnKk' {PACKAGES['angelfish']}")
    time.sleep(35)
    clear_prompts()
    shot("angelfish-player")
    size = [int(n) for n in re.findall(r"\d+", shell("wm size"))[:2]]
    shell(f"input tap {size[0] // 2} {size[1] // 8}")  # the video, which brings up its buttons
    time.sleep(1)
    shot("angelfish-player-buttons")


def butterflyfish():
    shell(f"am start -a android.intent.action.VIEW -d 'blobfish://signin' {PACKAGES['butterflyfish']}")
    time.sleep(6)
    clear_prompts()
    shot("butterflyfish-signin")
    shell("input keyevent 4")
    time.sleep(2)
    if not tap("Feeds"):
        tap("feeds", exact=False)
    tap("RSS")
    shot("butterflyfish-rss-empty")
    if tap("Website or feed address", exact=False):
        # NASA's news, as anyone may use its pictures.
        shell("input text https://www.nasa.gov/feed/")
        tap("Add feed", wait=3)
        time.sleep(12)
        shot("butterflyfish-rss-added")
        shell("input keyevent 4")
        time.sleep(2)
        shell("input keyevent 4")
        time.sleep(5)
        tap("RSS", wait=8)
        shot("butterflyfish-rss")


def shoal():
    width, height = [int(n) for n in re.findall(r"\d+", shell("wm size"))[:2]]
    for _ in range(4):  # The setup page's button is at its end.
        if tap("Finish", wait=8):
            break
        shell(f"input swipe {width // 2} {height * 3 // 4} {width // 2} {height // 4} 300")
        time.sleep(1.5)
    clear_prompts()
    shot("shoal-apps")


def download(app):
    request = urllib.request.Request(f"https://api.github.com/repos/{os.environ.get('GITHUB_REPOSITORY_OWNER', 'shoalapps')}/{app}/releases/latest")
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    release = json.load(urllib.request.urlopen(request, timeout=60))
    files = {a["name"]: a["browser_download_url"] for a in release["assets"]}
    # The renamed file if there is one; both names hold the same app.
    name = next((n for n in files if re.fullmatch(r"Cuttle\w+\.apk", n)), None) or next(n for n in files if n.endswith(".apk"))
    print(f"{release['tag_name']}: {name}", flush=True)
    urllib.request.urlretrieve(files[name], "app.apk")


def capture(app):
    OUT.mkdir(exist_ok=True)
    download(app)
    installed = adb("install", "-r", "-g", "app.apk", timeout=300)
    if "Success" not in installed:
        sys.exit("Couldn't install the app: " + installed)
    shell("cmd uimode night yes")
    # Slow emulators say other apps aren't responding, which would cover the picture.
    shell("settings put global hide_error_dialogs 1")
    # A plain status bar: ten o'clock, full battery, no notifications.
    shell("settings put global sysui_demo_allowed 1")
    for extra in ("enter", "clock -e hhmm 1000", "battery -e level 100 -e plugged false", "network -e wifi show -e level 4 -e fully true",
                  "network -e mobile hide", "notifications -e visible false"):
        shell(f"am broadcast -a com.android.systemui.demo -e command {extra}")
    shell(f"monkey -p {PACKAGES[app]} -c android.intent.category.LAUNCHER 1")
    time.sleep(15)
    shot(f"{app}-first-start")
    clear_prompts()
    globals()[app]()
    if not shell(f"pidof {PACKAGES[app]}").strip():
        sys.exit("The app isn't running any more, so it probably crashed.")


def shrink(folder):
    """Turns full-size PNGs into the site's small WebP files, in shots/new/, with the words that were on screen."""
    from PIL import Image
    new = ROOT / "shots" / "new"
    new.mkdir(parents=True, exist_ok=True)
    for source in sorted(Path(folder).glob("*.png")):
        Image.open(source).convert("RGB").resize((540, 1200), Image.LANCZOS).save(new / f"{source.stem}.webp", quality=82, method=6)
        words = source.with_suffix(".txt")
        if words.exists():
            (new / words.name).write_text(words.read_text(encoding="utf-8"), encoding="utf-8")


def use():
    """Swaps in each new picture that has the same name as one the site shows, and removes the rest."""
    new = ROOT / "shots" / "new"
    for picture in sorted(new.glob("*.webp")):
        if (ROOT / "shots" / picture.name).exists():
            picture.replace(ROOT / "shots" / picture.name)
            print("using", picture.name)
    shutil.rmtree(new)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--shrink":
        shrink(sys.argv[2])
    elif sys.argv[1:] == ["--use"]:
        use()
    elif len(sys.argv) == 2 and sys.argv[1] in PACKAGES:
        capture(sys.argv[1])
    else:
        sys.exit(__doc__)
