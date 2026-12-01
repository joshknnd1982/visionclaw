# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - FFmpeg, which llama.cpp's engine hands video to. The engine reads pictures and sound itself, with its
# library mtmd.dll; for video it starts FFmpeg's ffmpeg.exe and ffprobe.exe, which llama.cpp does not ship: its help
# says "--video-ffmpeg-dir DIR  path to the directory containing ffmpeg and ffprobe (default: search in PATH)", in build
# 11435 and in build 12651 alike (read on 2026-11-23).
#
# The owner was asked on 2026-11-23 whether VisionClaw may offer FFmpeg, and from where, and chose "FFmpeg-Builds on
# GitHub": the Windows builds FFmpeg's own site links to, the LGPL shared build of a release branch, kept in VisionClaw's
# data folder beside the engine, Windows' PATH not changed, asked about on its own, never downloaded by itself. Read the
# same day: the project moved from github.com/BtbN/FFmpeg-Builds to github.com/FFmpeg-Builds/FFmpeg-Builds (the old
# address answers with a redirect); every day it publishes a release named autobuild-<date>, besides one named latest
# whose files change; a release branch's Windows file is ffmpeg-n<version>-<arch>-lgpl-shared-<branch>.zip, with one
# folder at its top that holds bin (ffmpeg.exe, ffprobe.exe, ffplay.exe and nine DLLs), lib, include, doc, presets and
# LICENSE.txt, which is the GNU Lesser General Public License, version 3; GitHub gives each file's size and SHA-256;
# "ffmpeg -version" says "ffmpeg version n9.0.2-62-gac1c6e003f-20261123" and its configuration has --enable-version3 and
# no --enable-gpl.
#
# Only a dated release is used, never "latest", and only a release branch, never the master branch, which changes every
# day: the newest release branch that is there, so that FFmpeg does not go out of date either. Kept: ffmpeg.exe,
# ffprobe.exe, the DLLs and the licence; ffplay.exe (a player with a window), the files for programmers and the presets
# are left out. No NVDA imports. No model is asked anything here.

import datetime
import json
import os
import re

REPO = "FFmpeg-Builds/FFmpeg-Builds"
RELEASES_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=5"
PAGE_URL = f"https://github.com/{REPO}/releases"
HOSTS = ("api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
# Five releases of FFmpeg-Builds were about 600 KB of JSON on 2026-11-23.
LIST_BYTES = 4000000
# Inside the engine's folder of VisionClaw's data: ffmpeg/n9.0.2-62-gac1c6e003f, with ffmpeg.json.
FOLDER = "ffmpeg"
INFO = "ffmpeg.json"
LICENCE = "the GNU Lesser General Public License, version 3"
ARCHES = {"x64": "win64", "arm64": "winarm64"}
# The LGPL shared build of the 9.0 branch was 78 MB on 2026-11-23, for arm64 55 MB.
MIN_BYTES, MAX_BYTES = 10 * 2 ** 20, 300 * 2 ** 20
PROGRAMS = ("ffmpeg.exe", "ffprobe.exe")
# The libraries without which neither program starts; the others of the build are kept with them.
LIBRARIES = ("avcodec", "avformat", "avutil")

_RELEASE = re.compile(r"^autobuild-\d{4}-\d{2}-\d{2}-\d{2}-\d{2}$")
_ASSET = re.compile(
	r"^ffmpeg-n(?P<version>(?P<branch>\d{1,3}\.\d{1,3})(?:\.\d{1,3})*-\d{1,6}-g[0-9a-f]{6,40})"
	r"-(?P<arch>win64|winarm64)-lgpl-shared-(?P=branch)\.zip$")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
_SAYS = re.compile(r"^ff(?:mpeg|probe) version n?(\S+)", re.MULTILINE)
_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,90}$")
_FOLDER = re.compile(r"^n\d{1,3}\.\d{1,3}(?:\.\d{1,3})*-\d{1,6}-g[0-9a-f]{6,40}$")


def versionKey(version):
	"""A version of FFmpeg such as "9.0.2-62-gac1c6e003f" as numbers that sort: (9, 0, 2, 62)."""
	head, _sep, rest = str(version or "").partition("-")
	numbers = [int(n) for n in head.split(".") if n.isdigit()]
	while len(numbers) < 3:
		numbers.append(0)
	commits = rest.split("-", 1)[0]
	return tuple(numbers[:3]) + (int(commits) if commits.isdigit() else 0,)


def _asset(release, archWord):
	"""The build of a release that may be downloaded, as {"name", "url", "size", "sha256", "version", "branch"}: the LGPL
	shared build of the newest release branch the release has, for this processor, at its own address on github.com,
	with a size and a SHA-256; or None."""
	tag = release.get("tag_name")
	best = None
	for asset in release.get("assets") or ():
		if not isinstance(asset, dict):
			continue
		name = str(asset.get("name") or "")
		match = _ASSET.match(name)
		if not match or match.group("arch") != archWord:
			continue
		size, digest = asset.get("size"), _DIGEST.match(str(asset.get("digest") or ""))
		if asset.get("browser_download_url") != f"https://github.com/{REPO}/releases/download/{tag}/{name}":
			continue
		if not isinstance(size, int) or isinstance(size, bool) or not MIN_BYTES <= size <= MAX_BYTES or not digest:
			continue
		found = {"name": name, "url": asset["browser_download_url"], "size": size, "sha256": digest.group(1),
			"version": match.group("version"), "branch": match.group("branch")}
		if best is None or versionKey(found["version"]) > versionKey(best["version"]):
			best = found
	return best


def newest(releases, current, arch):
	"""The newest LGPL shared build of a release branch that is newer than the FFmpeg here ("" where there is none), as
	{"name", "url", "size", "sha256", "version", "branch", "tag", "published", "arch"}; or None. arch is llama.cpp's
	word for the processor ("x64", "arm64"). Only releases named autobuild-<date> count. Raises ValueError where what
	came back is not a list of releases."""
	if not isinstance(releases, list):
		raise ValueError("What GitHub answered is not a list of releases.")
	archWord = ARCHES.get(arch)
	if not archWord:
		return None
	best = None
	for release in releases:
		if not isinstance(release, dict) or release.get("draft") or not _RELEASE.match(str(release.get("tag_name") or "")):
			continue
		found = _asset(release, archWord)
		if found is None:
			continue
		if current and versionKey(found["version"]) <= versionKey(current):
			continue
		if best is not None and versionKey(found["version"]) <= versionKey(best["version"]):
			continue
		found.update(tag=release["tag_name"], published=str(release.get("published_at") or "")[:10], arch=arch)
		best = found
	return best


def unpackPlan(names, zipName):
	"""Which files of the download are kept, and under which name: ffmpeg.exe, ffprobe.exe and the DLLs from its folder
	bin, and its licence. Returns (kept, leftOut), kept a list of (name in the zip, name on the disk). Raises ValueError,
	with a sentence, where the download is not laid out as FFmpeg-Builds' builds are."""
	root = zipName[:-4] + "/" if zipName.lower().endswith(".zip") else ""
	kept, leftOut = [], []
	for name in names:
		name = str(name)
		if not root or not name.startswith(root) or ".." in name or "\\" in name or ":" in name:
			raise ValueError(f"the download holds {name!r} outside the folder {root!r}, so VisionClaw did not use it")
		inner = name[len(root):]
		if not inner or inner.endswith("/"):
			continue
		parts = inner.split("/")
		if len(parts) == 1 and parts[0].upper().startswith("LICENSE") and _FILE.match(parts[0]):
			kept.append((name, parts[0]))
		elif len(parts) == 2 and parts[0] == "bin" and _FILE.match(parts[1]) and (
				parts[1].lower() in PROGRAMS or parts[1].lower().endswith(".dll")):
			kept.append((name, parts[1]))
		else:
			leftOut.append(name)
	have = [disk.lower() for _name, disk in kept]
	missing = [p for p in PROGRAMS if p not in have] + [
		f"{lib}.dll" for lib in LIBRARIES if not any(h.startswith(lib + "-") and h.endswith(".dll") for h in have)]
	if missing:
		raise ValueError(f"the download has no {_joined(missing)}")
	if not any(disk.upper().startswith("LICENSE") for _name, disk in kept):
		raise ValueError("the download has no licence")
	return kept, leftOut


def says(text):
	"""The version "ffmpeg -version" or "ffprobe -version" says, such as "9.0.2-62-gac1c6e003f-20261123", or ""."""
	found = _SAYS.search(str(text or ""))
	return found.group(1) if found else ""


def isLgpl(text):
	"""Whether what "ffmpeg -version" says is an LGPL build: its configuration has neither --enable-gpl nor
	--enable-nonfree."""
	configuration = next((line for line in str(text or "").splitlines() if line.strip().startswith("configuration:")), "")
	return bool(configuration) and "--enable-gpl" not in configuration and "--enable-nonfree" not in configuration


def record(found, files, today):
	return {"program": "FFmpeg", "version": found["version"], "branch": found["branch"], "arch": found.get("arch", ""),
		"tag": found.get("tag", ""), "source": found["url"], "zip": found["name"], "sha256": found["sha256"],
		"size": int(found["size"]), "published": found.get("published", ""), "day": today, "files": files,
		"licence": LICENCE}


def installed(engineRoot):
	"""Every FFmpeg VisionClaw keeps that is whole, newest first, each ffmpeg.json's facts with "dir"."""
	root = os.path.join(engineRoot, FOLDER)
	found = []
	try:
		names = os.listdir(root)
	except OSError:
		return found
	for name in names:
		path = os.path.join(root, name)
		if not _FOLDER.match(name) or not os.path.isdir(path):
			continue
		try:
			with open(os.path.join(path, INFO), encoding="utf-8") as f:
				info = json.load(f)
		except (OSError, ValueError):
			continue
		if not isinstance(info, dict) or "n" + str(info.get("version")) != name:
			continue
		if not all(os.path.isfile(os.path.join(path, p)) for p in PROGRAMS):
			continue
		files = info.get("files") if isinstance(info.get("files"), dict) else {}
		try:
			if any(os.path.getsize(os.path.join(path, n)) != int((f or {}).get("size")) for n, f in files.items()):
				continue
		except (OSError, TypeError, ValueError):
			continue
		found.append(dict(info, dir=path))
	return sorted(found, key=lambda e: versionKey(e.get("version")), reverse=True)


def _joined(items):
	items = [str(i) for i in items]
	if len(items) <= 1:
		return "".join(items)
	return ", ".join(items[:-1]) + " and " + items[-1]


def _day(iso):
	try:
		when = datetime.date.fromisoformat(str(iso or "")[:10])
	except ValueError:
		return ""
	return f"{when.day} {when.strftime('%B')} {when.year}"


def _megabytes(size):
	return max(1, round(int(size or 0) / 2 ** 20))


def named(found):
	return f"FFmpeg {found['version'].split('-')[0]}" if found else "FFmpeg"


def infoLine(using):
	"""One sentence on FFmpeg for the engine's facts."""
	if not using:
		return ("FFmpeg is not here; VisionClaw can download it for the engine, after a question: say \"get FFmpeg for "
			"video\". Nothing on this computer uses VisionClaw's FFmpeg yet; it is kept for the engine.")
	day = _day(using.get("day"))
	return (
		f"{named(using)}, the LGPL shared build of its {using.get('branch')} release branch from FFmpeg-Builds"
		+ (f", downloaded on {day}" if day else "") + f", is in {using['dir']}; the engine is told where it is.")


def question(found, using):
	"""The question before FFmpeg is downloaded, whole."""
	have = f"You have {named(using)}, an older build. " if using else ""
	return (
		f"{have}VisionClaw's engine reads pictures and sound itself; for video it uses FFmpeg's programs ffmpeg.exe and "
		f"ffprobe.exe, which llama.cpp does not include. {named(found)}, the LGPL shared build of FFmpeg's {found['branch']} "
		f"release branch for Windows, published on {_day(found.get('published')) or 'a recent day'}, is a download of "
		f"{_megabytes(found['size'])} MB from FFmpeg-Builds on GitHub, github.com/{REPO}, the builds FFmpeg's own site links "
		"to; its size and SHA-256 come from GitHub, which shows that the file arrived whole, not who made it. It is under "
		f"{LICENCE}. VisionClaw keeps only ffmpeg.exe, ffprobe.exe, their DLLs and the licence, in the folder engine of "
		"its data, and checks that both programs start; Windows' PATH is not changed. Say \"remove FFmpeg\" to take it "
		"away again. Nothing about you is sent. Download it?")


def doneText(found, kept):
	return (
		f"{named(found)} is ready for the engine, {kept} files, checked: both programs started and said their version. "
		"The engine is told where it is the next time a model starts. Say \"remove FFmpeg\" to take it away again.")


def newestText(using):
	return f"You have the newest build VisionClaw offers of FFmpeg, {named(using)}."
