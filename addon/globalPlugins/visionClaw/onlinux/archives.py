# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - a tool that comes from its GitHub releases page (claw/gittool.py): which file of a release is for
# this computer, unpacking a .tar.gz as well as a .zip, and whether the program can start here at all. NixOS has no folder
# with the loader most Linux programs name, so one that is not made without it (statically) is said to be of no use, and
# not kept.

import os
import re
import shutil
import tarfile
import zipfile

ENDINGS = (".zip", ".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2")
FOR_LINUX = re.compile(r"(?:^|[-_.])(?:linux|linux(?:32|64)|unknown-linux|musl)(?:[-_.]|$)", re.IGNORECASE)
ELSEWHERE = re.compile(r"windows|win(?:32|64)|darwin|macos|apple|osx|android|freebsd|netbsd|openbsd|illumos|wasm|\.(?:exe|deb|rpm|apk|appimage|dmg|pkg|msi|sha\d*|sig|asc|txt|json|sbom|pem|zst)$", re.IGNORECASE)
# How the maker built it: the one that needs no library of the system comes first.
STATIC = re.compile(r"musl|static", re.IGNORECASE)


def suits(name):
	"""Whether a file of a release is a program for Linux, by its name."""
	return FOR_LINUX.search(name) is not None and ELSEWHERE.search(name) is None


def unpack(archive, folder, most, cancel):
	"""A .zip or .tar archive into a new folder, its one top folder left out where everything is in one. A name that leads
	outside, a link, or more than was expected, is refused. Files that were programs stay programs."""
	from .. import net
	if zipfile.is_zipfile(archive):
		with zipfile.ZipFile(archive) as z:
			_take([(info.filename, info.file_size, bool(info.external_attr >> 16 & 0o111), lambda info=info: z.open(info)) for info in z.infolist() if not info.is_dir()], folder, most, cancel, net)
		return
	with tarfile.open(archive) as t:
		_take([(info.name, info.size, bool(info.mode & 0o111), lambda info=info: t.extractfile(info)) for info in t if info.isfile()], folder, most, cancel, net)


def _take(files, folder, most, cancel, net):
	names = [name[2:] if name.startswith("./") else name for name, _size, _runs, _open in files]
	tops = {name.split("/")[0] for name in names}
	cut = len(next(iter(tops))) + 1 if len(tops) == 1 and all("/" in name for name in names) else 0
	if sum(size for _name, size, _runs, _open in files) > most:
		raise ValueError("the download holds more than it should")
	os.makedirs(folder, exist_ok=True)
	root = os.path.realpath(folder)
	for name, (_full, _size, runs, opened) in zip(names, files):
		if cancel is not None and cancel.is_set():
			raise net.Cancelled()
		path = os.path.realpath(os.path.join(folder, name[cut:]))
		if not path.startswith(root + os.sep):
			raise ValueError("the download holds a file that leads outside its folder")
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with opened() as source, open(path, "wb") as target:
			shutil.copyfileobj(source, target, 1 << 20)
		if runs:
			os.chmod(path, 0o755)


def isProgram(path):
	"""Whether a file is a program in machine code."""
	try:
		with open(path, "rb") as f:
			return f.read(4) == b"\x7fELF"
	except OSError:
		return False


def loader(path):
	"""The loader a program names (PT_INTERP of its ELF header), or "" for one that needs none."""
	try:
		with open(path, "rb") as f:
			head = f.read(64)
			if head[:4] != b"\x7fELF" or head[4] != 2 or head[5] != 1:
				return ""
			at, size, count = int.from_bytes(head[32:40], "little"), int.from_bytes(head[54:56], "little"), int.from_bytes(head[56:58], "little")
			for number in range(count):
				f.seek(at + number * size)
				entry = f.read(size)
				if int.from_bytes(entry[:4], "little") == 3:
					f.seek(int.from_bytes(entry[8:16], "little"))
					return f.read(int.from_bytes(entry[32:40], "little")).rstrip(b"\0").decode("utf-8", "replace")
	except OSError:
		pass
	return ""


def cannotStart(path):
	"""Why a program that was downloaded does not start on this computer, or ""."""
	needs = loader(path)
	if not needs or os.path.exists(needs) and "stub-ld" not in os.path.realpath(needs):
		return ""
	return (
		"it is made for other Linux distributions and does not start on this system. Say install, the words command line tool, and its name, to look for it among the packages of NixOS")
