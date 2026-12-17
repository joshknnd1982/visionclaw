# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the list of what is in a zip (Group 8b, idea 10 of docs/PLAN-chatbot.md), read as a document: how many files and
# folders it holds and how much they take unpacked and packed, then each folder with its files, each file with its kind,
# its size, the day it was changed and whether it is locked with a password. The zip is opened with safezip and its limits
# like every zip VisionClaw reads, and only its directory is read: nothing in it is unpacked, opened, run or written
# anywhere, so a zip bomb is only said to be one ("it would unpack to 20 MB from 21 KB"). A name that would lead out of the
# folder a zip is unpacked into ("../", a drive, a path from the root) is listed as it is and said, since a harmful zip uses
# such names; it is never followed. No NVDA imports.

import posixpath
import re

from . import model, safezip
from .mail import sizeWords
from .model import Address, Block, Document

KINDS = (".zip",)
KIND = "zip"
# A zip that would unpack to more than this many times what it takes, and to more than this many bytes, is said to.
SAID_RATIO = model.MAX_RATIO
SAID_FROM = 1024 * 1024
# A folder is a heading at most this deep.
MAX_LEVEL = 6
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
	"December")
_OUTSIDE = re.compile(r"^(?:/|\\|[A-Za-z]:)|(?:^|[/\\])\.\.(?:[/\\]|$)")


def _changed(info):
	try:
		year, month, day = info.date_time[:3]
		if 1980 <= year <= 2107 and 1 <= month <= 12 and 1 <= day <= 31:
			return f"{_MONTHS[month - 1]} {day}, {year}"
	except (TypeError, ValueError, IndexError):
		pass
	return ""


def kindWords(name):
	"""What a file in a zip is, from its name, as a person says it: "a PDF file", "a picture", "a zip file"."""
	from . import kindOf
	ending = posixpath.splitext(name)[1].lower()
	said = kindOf(name)
	if said:
		return f"{'an' if said[:1].lower() in 'aeiou' else 'a'} {said} file"
	if ending in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif", ".avif", ".svg"):
		return "a picture"
	if ending in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".aif", ".aiff", ".amr"):
		return "a sound file"
	if ending in (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".3gp"):
		return "a video"
	if ending in (".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".js", ".jar", ".dll"):
		return "a program or script"
	if ending in (".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".xz"):
		return "an archive"
	return f"a {ending.lstrip('.').upper()} file" if ending else "a file"


def outside(name):
	"""Whether a name in a zip would lead out of the folder it is unpacked into."""
	return bool(_OUTSIDE.search(str(name or "")))


def read(path, name, stop=None):
	with safezip.Archive(path, name, "zip") as archive:
		infos = list(archive.zip.infolist())
	doc = Document(path, KIND, posixpath.splitext(name)[0] if "/" not in name else name)
	files, folders, leading = [], set(), []
	for info in infos:
		model.check(stop)
		entry = info.filename.replace("\\", "/")
		if info.is_dir() or entry.endswith("/"):
			folder = entry.rstrip("/")
			if folder and not outside(folder):
				folders.add(folder)
			continue
		if outside(entry):
			leading.append(entry)
			files.append(("", entry, info))
			continue
		folder, _sep, own = entry.rpartition("/")
		files.append((folder, own, info))
		# Every folder on the way is a folder of the zip, also where the zip keeps no entry of its own for it.
		parts = folder.split("/") if folder else []
		for at in range(1, len(parts) + 1):
			folders.add("/".join(parts[:at]))
	unpacked = sum(info.file_size for _folder, _own, info in files)
	packed = sum(info.compress_size for _folder, _own, info in files)
	locked = [own for _folder, own, info in files if info.flag_bits & 0x1]
	summary = (f"It holds {len(files):,} {'file' if len(files) == 1 else 'files'} in {len(folders):,} "
		f"{'folder' if len(folders) == 1 else 'folders'}, {sizeWords(unpacked)} unpacked ({sizeWords(packed)} packed).")
	if locked:
		summary += f" {len(locked)} {'is' if len(locked) == 1 else 'are'} locked with a password."
	number = 0

	def address(headings):
		nonlocal number
		number += 1
		return Address(headings=headings, paragraph=number)

	doc.add(Block(model.PARAGRAPH, summary, address=address(())))
	byFolder = {}
	for folder, own, info in files:
		byFolder.setdefault(folder, []).append((own, info))
	empty = sorted(folder for folder in folders if folder not in byFolder and not any(
		other.startswith(folder + "/") for other in byFolder))
	order = sorted(byFolder, key=lambda folder: (folder != "", folder.lower()))
	entries = []
	for folder in order:
		model.check(stop)
		heading = folder or "Not in a folder"
		level = min(MAX_LEVEL, folder.count("/") + 1) if folder else 1
		doc.add(Block(model.HEADING, heading, level=level, address=address((heading,))))
		for own, info in byFolder[folder]:
			said = [own, kindWords(own), sizeWords(info.file_size)]
			changed = _changed(info)
			if changed:
				said.append(f"changed {changed}")
			if info.flag_bits & 0x1:
				said.append("locked with a password")
			doc.add(Block(model.ITEM, ", ".join(said), level=1, address=address((heading,)), zipEntry=True))
			entries.append({"name": own, "folder": folder, "size": info.file_size, "packed": info.compress_size,
				"kind": kindWords(own), "changed": changed, "locked": bool(info.flag_bits & 0x1)})
	if empty:
		doc.add(Block(model.HEADING, "Empty folders", level=1, address=address(("Empty folders",))))
		for folder in empty:
			doc.add(Block(model.ITEM, folder, level=1, address=address(("Empty folders",))))
	if leading:
		doc.warn(f"{len(leading)} of its {'name leads' if len(leading) == 1 else 'names lead'} out of the folder it would be "
			"unpacked into, which a harmful zip does; be careful unpacking it: " + ", ".join(leading) + ".")
	if unpacked > SAID_FROM and packed and unpacked > packed * SAID_RATIO:
		doc.warn(f"It would unpack to {sizeWords(unpacked)} from {sizeWords(packed)} packed, far more than it takes, as a zip "
			"bomb does; nothing of it was unpacked.")
	doc.info.update({"files": len(files), "folders": len(folders), "unpacked": unpacked, "packed": packed, "entries": entries,
		"locked": len(locked), "outside": len(leading), "empty": empty})
	return doc
