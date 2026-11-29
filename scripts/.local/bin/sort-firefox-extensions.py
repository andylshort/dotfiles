#!/usr/bin/env python3
"""Alphabetise Firefox's extensions panel. Previews unless given --apply."""
import argparse, configparser, json, re, shutil, subprocess, sys, time
from pathlib import Path


def default_profile():
    """The profile each Firefox install uses (from installs.ini), if there is only one."""
    found = set()
    for root in (Path.home() / ".config/mozilla/firefox", Path.home() / ".mozilla/firefox"):
        ini = configparser.ConfigParser(interpolation=None)
        ini.read(root / "installs.ini", encoding="utf-8")
        for install in ini.sections():
            path = ini[install].get("Default")
            if path and (root / path / "prefs.js").is_file():
                found.add((root / path).resolve())
    if len(found) != 1:
        listed = "".join(f"\n  {p}" for p in sorted(found))
        sys.exit(f"Found {len(found)} default Firefox profiles; choose one with --profile DIR.{listed}")
    return found.pop()

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--apply", action="store_true", help="save the new order (quit Firefox first)")
parser.add_argument("--profile", type=Path, metavar="DIR",
                    help="profile directory (default: detected from installs.ini)")
args = parser.parse_args()

profile = args.profile or default_profile()
prefs = profile / "prefs.js"
apply = args.apply
if not prefs.is_file():
    sys.exit(f"No prefs.js in {profile}; is it a Firefox profile directory?")
print(f"Profile: {profile}\n")

if apply and subprocess.run(["pgrep", "-x", "firefox|firefox-bin"], stdout=subprocess.DEVNULL).returncode == 0:
    sys.exit("Firefox is still running. Quit it fully, then run this again.")

names = {}
for a in json.loads((profile / "extensions.json").read_text(encoding="utf-8"))["addons"]:
    widget = re.sub(r"[^a-z0-9_-]", "_", a["id"].lower()) + "-browser-action"
    names[widget] = a["defaultLocale"]["name"]

text = prefs.read_text(encoding="utf-8")
match = re.search(r'^user_pref\("browser\.uiCustomization\.state", (".*")\);$', text, re.M)
if not match:
    sys.exit("Toolbar layout preference not found; nothing changed.")
state = json.loads(json.loads(match[1]))
area = state["placements"]["unified-extensions-area"]
area.sort(key=lambda w: names.get(w, w).casefold())

for w in area:
    print(names.get(w, w))

if not apply:
    print("\nPreview only. Quit Firefox and run with --apply to save.")
    sys.exit()

backup = prefs.with_name(f"prefs.js.bak-{time.strftime('%Y%m%d-%H%M%S')}")
shutil.copy2(prefs, backup)
value = json.dumps(json.dumps(state, separators=(",", ":"), ensure_ascii=False), ensure_ascii=False)
prefs.write_text(text[:match.start(1)] + value + text[match.end(1):], encoding="utf-8")
print(f"\nSaved. Backup: {backup}")
