# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Builds the VisionClaw add-on.

Usage:
  python build.py

Needs the engine binaries in addon/engine (see BUILD.md) and the native helpers in addon/native
(python tools/build_native.py; a program there that native/MANIFEST.json does not name is refused). Writes to dist/:
  VisionClaw-<version>.nvda-addon   the add-on
  VisionClaw.nvda-addon             the same file under a fixed name, for the README's direct download link
"""
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "addon")
DIST = os.path.join(ROOT, "dist")
ENGINE = os.path.join(SRC, "engine", "vcengine.exe")


def checkShipped():
	"""What comes with every build as Markdown must be exactly the guides that may be passed on
	(guides.MAY_SHIP): a text put into the add-on is published to every user."""
	sys.path.insert(0, os.path.join(ROOT, "tests"))
	import harness  # noqa: F401
	from visionClaw.claw import guides
	have = sorted(name for name in os.listdir(guides.SHIPPED) if name.endswith(".md")) if os.path.isdir(guides.SHIPPED) else []
	want = sorted(ident + ".md" for ident in guides.MAY_SHIP)
	if have != want:
		sys.exit(
			f"The guides that come with the build are {have}, and should be {want}. Run "
			"python tools/update_shipped_guides.py first.")


def checkNative():
	"""The native helpers that come with the build must be exactly those native/MANIFEST.json names, each with the
	SHA-256 it names (docs/skillschain.md, Part 10): a program that is not listed, or that is not the one that was
	built and hashed, is never put into the add-on. The source they are built from goes along as text and must be
	the repository's."""
	sys.path.insert(0, os.path.join(ROOT, "tests"))
	import harness  # noqa: F401
	from visionClaw.claw import native
	folder = os.path.join(SRC, "native")
	again = " Run python tools/build_native.py first."
	manifest = native.readManifest(folder)
	if manifest is None:
		sys.exit("The native helpers are missing or have no sound MANIFEST.json: addon/native." + again)
	with open(os.path.join(ROOT, "native", native.MANIFEST), encoding="utf-8") as f:
		kept = f.read()
	with open(os.path.join(folder, native.MANIFEST), encoding="utf-8") as f:
		carried = f.read()
	if kept != carried:
		sys.exit("addon/native/MANIFEST.json is not the one in native/MANIFEST.json." + again)
	found = native.unlisted(folder)
	if found:
		sys.exit(
			"A program in addon/native is not what the manifest names: "
			+ "; ".join(f"{name}: {why}" for name, why in found) + ". It is not put into the add-on." + again)
	missing = [name for name, entry in manifest["helpers"].items() if not os.path.isfile(os.path.join(folder, entry["file"]))]
	if missing:
		sys.exit(f"The manifest names helpers that are not in addon/native: {', '.join(missing)}." + again)
	for part, names in (("common", sorted(os.listdir(os.path.join(ROOT, "native", "common")))), ("frame", ["uia-filter.cpp"])):
		for name in names:
			try:
				with open(os.path.join(ROOT, "native", part, name), "rb") as a, open(os.path.join(folder, native.SOURCE_FOLDER, part, name), "rb") as b:
					same = a.read() == b.read()
			except OSError:
				same = False
			if not same:
				sys.exit(f"The source carried in addon/native/source/{part}/{name} is not the repository's." + again)
	# No program hides in the folders beside the helpers.
	for dirpath, _dirnames, files in os.walk(os.path.join(folder, native.SOURCE_FOLDER)):
		for name in files:
			if not name.endswith((".h", ".cpp")):
				sys.exit(f"addon/native/source may hold only source text, and has {name}.")


def checkHelp():
	"""The help files must say what is new in the version being built (tools/write_help.py), so that every user
	reads it in NVDA's own help for the add-on."""
	sys.path.insert(0, os.path.join(ROOT, "tools"))
	import write_help
	problems = write_help.stale()
	if problems:
		sys.exit(". ".join(problems) + ". Run python tools/write_help.py first.")
	# The help page is written from README.md (tools/write_help_html.py), so that the two say the same.
	import write_help_html
	if write_help_html.withContents(write_help_html.readme()) != write_help_html.readme() or \
			write_help_html.wanted() != open(write_help.HTML, encoding="utf-8").read():
		sys.exit("addon/doc/en/readme.html is not what README.md gives. Run python tools/write_help_html.py first.")


def checkEngine():
	"""addon/engine/engine.json must say which build of llama.cpp the engine is, and fit its files, so that every user's
	VisionClaw knows which engine came with it and whether a newer one is newer (claw/engines.py)."""
	sys.path.insert(0, os.path.join(ROOT, "tools"))
	import update_engine
	problems = update_engine.check()
	if problems:
		sys.exit(" ".join(problems))


def main():
	checkShipped()
	checkNative()
	checkHelp()
	if not os.path.isfile(ENGINE):
		sys.exit("The engine is missing: addon/engine/vcengine.exe. See BUILD.md for where to get it.")
	checkEngine()
	manifest = open(os.path.join(SRC, "manifest.ini"), encoding="utf-8").read()
	version = re.search(r"^version\s*=\s*(\S+)", manifest, re.M).group(1)
	os.makedirs(DIST, exist_ok=True)
	out = os.path.join(DIST, f"VisionClaw-{version}.nvda-addon")
	count = 0
	with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
		for dirpath, dirnames, files in os.walk(SRC):
			# addon/data is VisionClaw's data folder when it runs from here; a build never carries anyone's data.
			dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not (dirpath == SRC and d == "data"))
			for name in sorted(files):
				if name.endswith((".pyc", ".log", ".part")):
					continue
				full = os.path.join(dirpath, name)
				z.write(full, os.path.relpath(full, SRC))
				count += 1
	# releases/latest/download/VisionClaw.nvda-addon then always downloads the newest version.
	shutil.copyfile(out, os.path.join(DIST, "VisionClaw.nvda-addon"))
	print(f"Built {out}: {count} files, {os.path.getsize(out) / 2 ** 20:.1f} MB")


if __name__ == "__main__":
	main()
