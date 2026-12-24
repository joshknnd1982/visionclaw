# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Goose from the fork of VisionClaw's owner, joshknnd1982/goose: the Goose of its makers, told that everything it makes has to work with a screen reader and the keyboard. The owner on
# 2026-12-24: "visionclaw plus goose must always check to see if goose is really installed. if so, user request continues. if not, visionclaw sets up goose for user from my github fork."
#
# Its release is a zip file and no installer: it is downloaded from that one address, held against the size and the SHA-256 pinned here, unpacked beside the place where Goose's own installer puts it, tried
# there, and only then put in that place. Nothing is started as administrator, and Windows' list of installed programs is not changed. Whoever calls this has asked (goosetools.py).
#
# Read on 2026-12-24 with GitHub's API and in the zip's own list of files: 97 entries, all in the folder Goose, 606,766,238 bytes unpacked; goose.exe in it is built from the fork and not signed.
# For a newer release read them again, never write them from memory. No NVDA dependencies.

import json
import os
import re
import shutil
import stat
import time
import zipfile

from . import goose

FORK = {
	"id": "goose", "name": "Goose, accessibility first", "source": "joshknnd1982/goose", "version": "1.64.0", "release": "accessible-1.64.0-1",
	"publisher": "Josh Kennedy, who makes VisionClaw", "licence": "the Apache License 2.0", "size": 243855594,
	"url": "https://github.com/joshknnd1982/goose/releases/download/accessible-1.64.0-1/Goose-win32-x64-accessible.zip",
	"sha256": "b7dbc17270ffb4fa12f193e07944ffede45e8c35a49d289bdb0f1292b93b9f14",
}
# The only servers the file may come from, also after a redirect.
HOSTS = ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
UNPACKED_BYTES = 606766238
TOP, PROGRAM = "Goose", os.path.join("resources", "bin", "goose.exe")

# A newer Goose, looked for on GitHub when the user asks. The owner on 2026-12-24: "there must be a button in visionclaw to update to the latest goose, for the user, from my github fork
# or from the original goose project, depending on user choice." Until then a newer release of the fork was pinned by hand, after its files were read; a release found this way was read
# by nobody at VisionClaw, and the question before the download says so. Read on that day with GitHub's API and in both zips' own lists of files (range requests, nothing unpacked): the
# original project's newest release is v1.64.0 with Goose-win32-x64.zip, 96 entries in the folder dist-windows, 628,692,840 bytes unpacked; the fork's is accessible-1.64.0-1 with
# Goose-win32-x64-accessible.zip, 97 entries in the folder Goose. Inside its one folder each is laid out the same. For a release named or packed in another way, VisionClaw says so and
# changes nothing: read GitHub's answer and the zip again before changing a name here, never from memory.
FROM_FORK, FROM_ORIGINAL = "fork", "original"
SOURCES = {
	FROM_FORK: {"repo": "joshknnd1982/goose", "asset": "Goose-win32-x64-accessible.zip", "tag": r"accessible-(\d+(?:\.\d+){1,3})-(\d+)",
		"called": "the fork of Josh Kennedy, who makes VisionClaw, which puts accessibility first"},
	FROM_ORIGINAL: {"repo": "aaif-goose/goose", "asset": "Goose-win32-x64.zip", "tag": r"v(\d+(?:\.\d+){1,3})",
		"called": "the original Goose project of the Agentic AI Foundation"},
}
# The only server the list of releases is read from, and the folders a release's zip may have its files in.
API_HOSTS = ("api.github.com",)
TOPS = (TOP, "dist-windows")
LEAST_BYTES, MOST_DOWNLOAD = 50 * 2 ** 20, 2 ** 30
SAME, NEWER, OLDER, OTHER = "same", "newer", "older", "other"
LOOK_FORK, LOOK_ORIGINAL, LOOK_NOT = "The fork, which puts accessibility first", "The original Goose project", "Do not look"
YES_REPLACE, NO_REPLACE = "Yes, replace it", "No"
# What the installer of Goose's makers leaves beside it, so that Windows can take it away.
UNINSTALLER = "Uninstall Goose.exe"
MOST_FILES, MOST_BYTES = 2000, 2 * 2 ** 30
# Folders of VisionClaw's own beside Goose's: the new one until it was tried, and the one that is replaced until the new one is in its place.
NEW, OLD = ".visionclaw-new", ".visionclaw-old"
HOLD_SECONDS = 10


class ForkError(Exception):
	"""It could not be done; the message is a sentence for the user, without its first capital."""


class Stopped(Exception):
	"""The user stopped it."""


def question(gitHere=True, broken=False, where=""):
	"""Before Goose is set up from the fork: every fact and every change, by plain code."""
	return "\n".join((
		f"Set up Goose, version {FORK['version']}? Goose is an AI agent that writes and changes programs in a folder on this computer. VisionClaw hands it tasks, asks you before it does anything that matters, and says what it did.",
		f"Where it comes from: VisionClaw downloads it from github.com/{FORK['source']}, the page of {FORK['publisher']}, {goose.megabytes(FORK['size'])}, and checks that it arrived whole. It is the Goose of the Agentic AI "
		"Foundation with one change: it tells its model that everything it makes has to work with a screen reader and the keyboard. It is free, under " + FORK["licence"] + ". Its program is not signed, so Windows does not know who made it.",
		f"What it changes: it is put into {where or goose.folder()}, for you only, takes about {goose.megabytes(UNPACKED_BYTES)}, and gets a Start menu entry. " + (
			"The Goose that is there now and does not start is taken away. " if broken else "") + "It needs no administrator rights.",
		goose.SETS, goose.SENT,
		("" if gitHere else "Git, which gives you the way back from what Goose changes, is not on this computer; VisionClaw asks about it next.")
		+ " To remove Goose later, say: remove Goose. Your project folders and Goose's own record of its sessions stay.",
	)).replace("\n ", "\n")


def _check(cancel):
	if cancel is not None and cancel.is_set():
		raise Stopped()


def entries(archive):
	"""The files of the zip as [(entry, its path below Goose's folder)], or ForkError where it is laid out in another way than was read."""
	found, whole, top = [], 0, ""
	for item in archive.infolist():
		parts = item.filename.replace("\\", "/").split("/")
		top = top or parts[0]
		if parts[0] not in TOPS or parts[0] != top or any(part in ("", ".", "..") or ":" in part for part in parts[1:-1]) or parts[-1] in (".", "..") or ":" in parts[-1] or stat.S_ISLNK(item.external_attr >> 16):
			raise ForkError("the download is packed in a way VisionClaw does not know")
		whole += item.file_size
		if parts[-1]:
			found.append((item, os.path.join(*parts[1:])))
	if len(found) > MOST_FILES or whole > MOST_BYTES or PROGRAM.lower() not in (path.lower() for _item, path in found):
		raise ForkError("the download is packed in a way VisionClaw does not know")
	return found


def unpack(path, to, cancel=None, progress=None):
	"""Unpack the zip into the folder to, which must not be there. progress(done, all): in bytes."""
	try:
		with zipfile.ZipFile(path) as archive:
			files, done = entries(archive), 0
			whole = sum(item.file_size for item, _name in files)
			for item, name in files:
				_check(cancel)
				target = os.path.join(to, name)
				os.makedirs(os.path.dirname(target), exist_ok=True)
				with archive.open(item) as source, open(target, "xb") as f:
					for block in iter(lambda: source.read(1 << 20), b""):
						_check(cancel)
						f.write(block)
						done += len(block)
						if progress is not None:
							progress(done, whole)
	except (zipfile.BadZipFile, EOFError, NotImplementedError, RuntimeError) as e:
		raise ForkError(f"the download could not be unpacked ({e})")


def _rename(was, to, cancel=None):
	"""Windows' virus scanner may still be reading what was just written: tried again for a moment."""
	end = time.monotonic() + HOLD_SECONDS
	while True:
		try:
			return os.rename(was, to)
		except PermissionError:
			if time.monotonic() >= end:
				raise
			_check(cancel)
			time.sleep(0.5)


def put(new, place, cancel=None, keep=False):
	"""The folder new takes the place of Goose's. What was there is taken away once it is; where it cannot be moved, all stays as it was. keep: what was there stays beside it, for
	back() or dropOld()."""
	old = place + OLD
	shutil.rmtree(old, ignore_errors=True)
	there = os.path.lexists(place)
	if there:
		try:
			_rename(place, old, cancel)
		except OSError:
			raise ForkError("the Goose that is there is in use. Close Goose's window and say it again")
	try:
		_rename(new, place, cancel)
	except (OSError, Stopped) as e:
		if there:
			os.rename(old, place)
		if isinstance(e, Stopped):
			raise
		raise ForkError(f"Windows did not let it be put into its folder ({e})")
	if not keep:
		shutil.rmtree(old, ignore_errors=True)


def back(place):
	"""The Goose that put(keep=True) set aside is in its place again, and the new one is gone. False where nothing was set aside or Windows did not let it."""
	old, bad = place + OLD, place + NEW
	if not os.path.isdir(old):
		return False
	shutil.rmtree(bad, ignore_errors=True)
	try:
		if os.path.lexists(place):
			_rename(place, bad)
		_rename(old, place)
	except OSError:
		return False
	shutil.rmtree(bad, ignore_errors=True)
	return True


def dropOld(place):
	"""The Goose that was set aside is deleted: the new one has shown that it works."""
	shutil.rmtree(place + OLD, ignore_errors=True)


def folderBytes(place):
	"""How much room a folder takes, counted from its files."""
	whole = 0
	for at, _folders, names in os.walk(place):
		for name in names:
			try:
				whole += os.path.getsize(os.path.join(at, name))
			except OSError:
				continue
	return whole


def latestUrl(source):
	return f"https://api.github.com/repos/{SOURCES[source]['repo']}/releases/latest"


def number(version):
	return tuple(int(part) for part in re.findall(r"\d+", str(version or ""))[:4])


def sourceSaid(text):
	"""Which Goose the user's own words name: FROM_FORK, FROM_ORIGINAL or "" where they name neither or both."""
	said = " ".join(str(text or "").lower().split())
	fork = bool(re.search(r"\b(?:fork|accessib\w*|josh\w*(?:'s)?|your (?:own )?(?:github|version)|visionclaw'?s? (?:own )?(?:github|version|goose))\b", said))
	original = bool(re.search(r"\b(?:original|official|upstream|aaif|agentic ai foundation|makers?'?s?|unchanged|plain)\b", said))
	return FROM_FORK if fork and not original else FROM_ORIGINAL if original and not fork else ""


def newest(text, source):
	"""The newest release of a source, from GitHub's own answer about it: {"from", "source", "release", "version", "build", "size", "sha256", "url", "published"}. ForkError, a sentence, where
	it is not a full release named as that source names its releases, or has not the one file with the size and the SHA-256 GitHub gives for it at the address it must have."""
	about = SOURCES[source]
	try:
		release = json.loads(text)
	except ValueError:
		release = None
	if not isinstance(release, dict) or not release.get("tag_name"):
		raise ForkError(f"GitHub's answer about github.com/{about['repo']} could not be read")
	tag = str(release["tag_name"])
	named = re.fullmatch(about["tag"], tag)
	if named is None or release.get("draft") or release.get("prerelease"):
		raise ForkError(f"the newest release of github.com/{about['repo']}, {tag}, is not named as its full releases are, so VisionClaw leaves it alone")
	for asset in release.get("assets") or ():
		if not isinstance(asset, dict) or asset.get("name") != about["asset"]:
			continue
		digest, size = re.fullmatch(r"sha256:([0-9a-f]{64})", str(asset.get("digest") or "")), asset.get("size")
		url = f"https://github.com/{about['repo']}/releases/download/{tag}/{about['asset']}"
		if asset.get("state") not in (None, "uploaded") or digest is None or isinstance(size, bool) or not isinstance(size, int) or not LEAST_BYTES <= size <= MOST_DOWNLOAD or asset.get("browser_download_url") != url:
			raise ForkError(f"GitHub does not give the size, the SHA-256 and the usual address for the file of the release {tag}, so VisionClaw leaves it alone")
		return {
			"from": source, "source": about["repo"], "release": tag, "version": named.group(1), "build": int(named.group(2)) if named.re.groups > 1 else 0,
			"size": size, "sha256": digest.group(1), "url": url, "published": str(release.get("published_at") or "")[:10]}
	raise ForkError(f"the release {tag} of github.com/{about['repo']} has no file called {about['asset']}, which is the one VisionClaw can take")


def against(found, version, kept):
	"""How a release that was found stands to the Goose that is here: NEWER, OLDER, SAME, or OTHER for the same version from the other source. version: what Goose's own program says. kept:
	what VisionClaw wrote down when it put Goose here, or {}; a Goose it did not unpack came from its makers' installer."""
	here, there = number(version), number(found["version"])
	if there != here:
		return NEWER if there > here else OLDER
	if (kept.get("from") or FROM_ORIGINAL) != found["from"]:
		return OTHER
	was = (number(str(kept.get("release") or "").rsplit("-", 1)[-1]) or (0,))[0] if found["from"] == FROM_FORK else 0
	return SAME if found["build"] == was else NEWER if found["build"] > was else OLDER


def hereSaid(version, kept):
	return f"Goose {version or 'of an unknown version'} is on this computer" + (f", from github.com/{SOURCES[kept['from']]['repo']}" if kept.get("from") in SOURCES else "")


def lookQuestion(version, kept):
	"""Before VisionClaw goes online for a newer Goose. The answer is also the user's choice of where it comes from."""
	return (
		f"{hereSaid(version, kept)}. Look on GitHub for a newer one? VisionClaw then reads what the newest release of one page there is: nothing is sent but the request, and nothing is "
		"downloaded before you have heard what was found and said yes. Where should it look? "
		f"At github.com/{SOURCES[FROM_FORK]['repo']}, {SOURCES[FROM_FORK]['called']}: it is the Goose of its makers with one change, that it tells its model that everything it makes has to "
		f"work with a screen reader and the keyboard. Or at github.com/{SOURCES[FROM_ORIGINAL]['repo']}, {SOURCES[FROM_ORIGINAL]['called']}, without that change. VisionClaw tells Goose the "
		"same with every task, whichever you choose.")


def updateQuestion(found, version, kept, how, place, tried, takes, byInstaller=False, tests=True):
	"""Before a release that was found is downloaded: every fact and every change, by plain code. how: NEWER or OTHER. tried: the version VisionClaw was tried with. takes: the room the Goose
	that is here takes, in bytes. byInstaller: the Goose here came from its makers' installer. tests: VisionClaw's small test job can run afterwards."""
	about = SOURCES[found["from"]]
	fromWhen = f" of {found['published']}" if found["published"] else ""
	parts = [
		f"Replace Goose {version or 'of an unknown version'} by Goose {found['version']}? It is the release {found['release']}{fromWhen} of github.com/{found['source']}, {about['called']}."
		+ (" It is the same version as the Goose that is here, from the other of the two." if how == OTHER else ""),
		f"What it is: a download of {goose.megabytes(found['size'])} from that page. VisionClaw holds it against the size and the SHA-256 that GitHub gives for it, which shows that the file arrived "
		"whole, not who made it. It is free, under the Apache License 2.0."
		+ (" The fork's own program is not signed, so Windows does not know who made it." if found["from"] == FROM_FORK else " It is without the fork's change for accessibility."),
		f"What you should know: nobody at VisionClaw has read or tried this release. VisionClaw was tried with Goose {tried}, and a newer Goose may work in another way than VisionClaw expects.",
		f"What it changes: Goose's folder, {place}, gets the new one" + (f"; the one there now takes {goose.megabytes(takes)}, and the new one about as much" if takes else "") + ". "
		+ ("The Goose that is here was installed with its makers' installer: winget uninstalls it once the new one has been unpacked and has started, so VisionClaw cannot put it back. "
			if byInstaller else "The Goose that is here is kept beside it until the new one has started" + (" and has done one small test job with your model" if tests else "")
			+ "; where it does not, the old one is put back and the new one deleted. ")
		+ "Your projects, Goose's settings and its own record of its sessions stay. It needs no administrator rights.",
		goose.SENT,
		"To go back later, say: remove Goose. Then say: set up Goose, which sets up the release VisionClaw was tried with.",
	]
	return "\n".join(parts)


def nothingNewer(found, version, kept, how):
	"""Said where what was found is not newer than what is here."""
	fromWhen = f", of {found['published']}" if found["published"] else ""
	if how == OLDER:
		return (
			f"{hereSaid(version, kept)}. The newest release of github.com/{found['source']} is {found['release']}{fromWhen}, which is Goose {found['version']} and older than the one that is here. "
			"VisionClaw does not replace a Goose by an older one, so nothing was changed.")
	return f"{hereSaid(version, kept)}, and that is the newest release there: {found['release']}{fromWhen}. Nothing was changed."


LOOKING = "Asking GitHub for the newest release of github.com/{repo}."
NOT_LOOKED = "You said not to look, so nothing went online and nothing was changed."
SAID_NO = "You said no, so nothing was downloaded and the Goose that was here is as it was."


def couldNotLook(source, why):
	return f"VisionClaw could not find out what the newest Goose of github.com/{SOURCES[source]['repo']} is: {str(why).rstrip('.')}. Nothing was changed."


def updated(found, was, took=None):
	return (
		f"Goose {found['version']}, the release {found['release']} of github.com/{found['source']}, is on this computer now, in place of Goose {was or 'of an unknown version'}. It started"
		+ (f", and its small test job with your model worked in {took:.0f} seconds" if took is not None else "") + ". Nobody at VisionClaw has tried this release with everything VisionClaw "
		"does: should Goose behave oddly, say: remove Goose. Then say: set up Goose.")


def putBack(found, was, why, isBack):
	return (
		f"Goose {found['version']} from github.com/{found['source']} was downloaded, and {str(why).rstrip('.')}. "
		+ (f"So the Goose that was here, {was or 'of an unknown version'}, is back in its place, and the new one is deleted." if isBack
			else "The Goose that was here could not be put back. Say: remove Goose. Then say: set up Goose."))


def takeAway(place):
	"""Goose's folder deleted, whole or not at all. ForkError where it is in use."""
	old = place + OLD
	shutil.rmtree(old, ignore_errors=True)
	try:
		os.rename(place, old)
	except OSError:
		raise ForkError("Goose is still in use. Close its window and say it again")
	shutil.rmtree(old, ignore_errors=True)
