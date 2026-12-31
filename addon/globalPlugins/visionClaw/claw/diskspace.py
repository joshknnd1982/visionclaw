# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What takes the room on a drive, said in plain words, and the leftovers that may be deleted.

Plain code measures, chooses and deletes; no model decides what goes. Only what is temporary, or what a program makes or
downloads again by itself, is ever deleted: only inside the fixed places of places(), only what has not changed for DAYS
days, and only after a question that names each place and its size. Documents, pictures, music, OneDrive, installed
programs and Windows are told about and never deleted here.

No NVDA imports: tools pass the progress, the cancel event and the question in.
"""
import ctypes
import os
import re
import shutil
import stat
import time

from . import computer, host

# What a request asks: say what takes the room, delete the leftovers, or both.
REPORT, CLEAN, BOTH = "report", "clean", "both"
# A leftover is deleted only when nothing in it was written or made in this many days.
DAYS = 2
# A folder is renamed with this before it is deleted: where a program holds a file in it open, Windows refuses the rename,
# and the folder stays whole.
LEAVING = ".vc-deleting"
# How many of the largest folders are named.
NAMED = 6
# A folder that holds this share of its parent stands for it: "Music" rather than "OneDrive".
MOSTLY = 0.7
# Folders of Program Files and ProgramData that Windows and many programs share: nothing to uninstall by their name.
SHARED = ("microsoft", "common files", "package cache", "windowsapps", "windows nt", "modifiablewindowsapps")
# A junction or a symbolic link leads elsewhere and is never followed; a cloud file or folder of OneDrive is followed.
LINKS = (0xA0000003, 0xA000000C)
# A file whose content is in the cloud only takes no room here.
CLOUD_ONLY = 0x400000 | 0x1000
SPARSE_OR_COMPRESSED = 0x200 | 0x800


# --- What the words ask ---

_DISK = r"(?:disk|disc|drive|ssd|hard ?drive|hdd|storage|[c-z]:(?![\\/\w])|[c-z] drive)"
_ROOM = rf"(?:space|room|storage|{_DISK})"
_HOW = re.compile(r"\bhow (do|can|would|should|could) (i|we|you|one)\b|\bhow to\b|\bwhat (key|keys|shortcut|command)\b", re.IGNORECASE)
# What is something else: another machine, a folder of the user's own, a web page, a program to be written.
_ELSEWHERE = re.compile(
	r"\b(phone|android|iphone|ipad|tablet)\b|\bon (this|the) (web ?)?(page|site|website)\b"
	r"|\b(downloads|documents|music|pictures|photos|videos|desktop) folder\b|\bin (my |the |your )?(downloads|documents|music|pictures|photos|videos)\b"
	# A folder or the libraries VisionClaw installed have their own requests.
	r"|\b(data|this|that) folder\b|\b(librar(y|ies)|add-?ons?)\b"
	r"|\b(write|make|create|build|code)\b.{0,20}\b(a|an)\b.{0,20}\b(program|app|script|tool|add-?on|game)\b"
	r"|\b(inbox|e-?mails?|search history|browsing history)\b", re.IGNORECASE)
_REPORTS = (
	rf"\b(taking|takes?|took|using|uses|used|eating|eats|hogging|hogs|hog|filling|fills|filled|consuming|consumes|wasting)\b.{{0,40}}\b{_ROOM}\b",
	rf"\b{_ROOM}\b.{{0,30}}\bused up\b",
	rf"\b(why|how come)\b.{{0,60}}\b(full|filling up|out of (space|room|storage)|low on (space|room|storage))\b",
	rf"\b{_DISK}\b.{{0,30}}\bfull\b.{{0,20}}\bwhy\b",
	rf"\b(making|makes)\b.{{0,40}}\b{_DISK}\b.{{0,20}}\bfull\b",
	rf"\bwhere\b.{{0,30}}\b(space|storage|room)\b.{{0,12}}\bgo(ne)?\b",
	rf"\b(analy[sz]e|scan)\b.{{0,30}}\b{_DISK}\b",
	rf"\b(running out of|low on|losing)\b.{{0,20}}\b{_ROOM}\b.{{0,40}}\b(what|why|which)\b",
	rf"\bbreakdown\b.{{0,30}}\b{_ROOM}\b",
)
_JUNK = r"(?:temporary files?|temp files?|temp folder|temporary folder|junk(?: files)?|caches|cache|leftover(?: temporary)? files?|leftovers)"
_CLEANS = (
	rf"\b(clean|tidy)( up| out)?\b.{{0,24}}\b{_DISK}\b",
	# "Free space" alone is a thing to ask about; freeing is asked with "up" or with how much.
	r"\bfree\s+up\b.{0,30}\b(space|storage|room)\b|\bfree\s+(some|a lot of|more)\s+(disk\s+|drive\s+)?(space|storage|room)\b|\bfree (some|it) up\b",
	rf"\bmake (some |more )?(room|space)\b.{{0,24}}\b({_DISK}|computer|pc|laptop)\b",
	r"\b(need|want) more (room|space|storage)\b.{0,40}\b(clean|clear|free)\b",
	rf"\b(delete|remove|clear|clean|get rid of|purge|erase)( out| up| off)?\b.{{0,30}}\b{_JUNK}\b",
)
# "Clean this up" after words that ask what takes the room, and "what is safe".
_AND_CLEAN = re.compile(
	r"\b(clean|clear)( up| out)? (this|it|that|them)( up| out)?\b|\b(clear|clean)( out| up)? what(ever)? (is|can be) safe\b"
	r"|\bget rid of (it|them|the junk)\b|\bclean it\b", re.IGNORECASE)


def wish(part):
	"""REPORT, CLEAN, BOTH, or None where the user's own words are about something else."""
	text = computer.own(part)
	if not text or _HOW.search(text) or _ELSEWHERE.search(text) or re.search(rf"\b{computer.BIN}\b", text, re.IGNORECASE):
		return None
	low = text.lower()
	reports = any(re.search(pattern, low) for pattern in _REPORTS)
	cleans = any(re.search(pattern, low) for pattern in _CLEANS)
	if reports and (cleans or _AND_CLEAN.search(low)):
		return BOTH
	if cleans:
		return CLEAN
	return REPORT if reports else None


def driveOf(part, fallback="C:\\"):
	"""The drive the words name, "the D drive" or "D:", else fallback."""
	found = re.search(r"\b([c-z]):(?![\\/\w])|\b([c-z]) drive\b", computer.own(part).lower())
	return (found.group(1) or found.group(2)).upper() + ":\\" if found else fallback


# --- The places that may be cleared ---

class Place:
	def __init__(self, ident, name, path, words):
		self.ident, self.name, self.path, self.words = ident, name, path, words


def places(environment=None):
	"""The fixed places whose old contents may be deleted: temporary files and what programs make or download again."""
	if host.LINUX:
		from ..onlinux import room
		return room.places(environment)
	environment = environment if environment is not None else os.environ
	local, home = environment.get("LOCALAPPDATA", ""), environment.get("USERPROFILE", "")
	if not local or not home:
		return []
	join = os.path.join
	return [
		Place("temp", "temporary files", join(local, "Temp"), ("temp", "temporary", "junk", "leftover")),
		Place("pip", "Python's saved downloads", join(local, "pip", "cache"), ("pip", "python", "cache")),
		Place("npm", "Node's saved downloads", join(local, "npm-cache"), ("npm", "node", "cache")),
		Place("nuget", "NuGet's saved web downloads", join(local, "NuGet", "v3-cache"), ("nuget", "cache")),
		Place("go", "Go's build cache", join(local, "go-build"), ("go build", "golang", "cache")),
		Place("cargo", "Rust's unpacked copies of libraries", join(home, ".cargo", "registry", "src"), ("rust", "cargo", "cache")),
		Place("crashes", "crash reports of programs", join(local, "CrashDumps"), ("crash",)),
	]


def asked(part, among):
	"""The places the user's words name, or all of them where the words name none."""
	low = computer.own(part).lower()
	# "Delete the temporary files" means the temporary files; "clean the caches" means every cache.
	named = [place for place in among if any(re.search(rf"\b{re.escape(word)}(s|es)?\b", low) for word in place.words)]
	whole = re.search(rf"\b{_DISK}\b|\b(space|room|storage|safe|everything)\b", low)
	return named if named and not whole else list(among)


def _isLink(info):
	return stat.S_ISLNK(info.st_mode) or (bool(getattr(info, "st_file_attributes", 0) & 0x400) and getattr(info, "st_reparse_tag", 0) in LINKS)


def safeRoot(path, home):
	"""Whether a folder may be cleared: it is there, it is a real folder and no link, and it lies well inside the user's
	own profile. A temporary folder moved elsewhere by a setting or a junction is left alone."""
	try:
		info = os.lstat(path)
	except OSError:
		return False
	if not stat.S_ISDIR(info.st_mode) or _isLink(info):
		return False
	real, base = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(home))
	if not real.startswith(base + os.sep):
		return False
	return len(real[len(base) + 1:].split(os.sep)) >= 2


def _long(path):
	path = os.path.abspath(path)
	return path if path.startswith("\\\\") or os.name != "nt" else "\\\\?\\" + path


def _made(info):
	return getattr(info, "st_birthtime", info.st_ctime)


def measure(path, cancel=None):
	"""The room a file or folder takes and the latest moment anything in it was written or made. A link counts nothing."""
	info = os.lstat(_long(path))
	newest = max(info.st_mtime, _made(info))
	if _isLink(info):
		return 0, newest
	if not stat.S_ISDIR(info.st_mode):
		return info.st_size, newest
	total, stack = 0, [_long(path)]
	while stack:
		if cancel is not None and cancel.is_set():
			raise InterruptedError
		try:
			with os.scandir(stack.pop()) as entries:
				for entry in entries:
					try:
						inner = entry.stat(follow_symlinks=False)
					except OSError:
						newest = time.time()  # what cannot be read is not old
						continue
					newest = max(newest, inner.st_mtime, _made(inner))
					if _isLink(inner):
						continue
					if stat.S_ISDIR(inner.st_mode):
						stack.append(entry.path)
					else:
						total += inner.st_size
		except OSError:
			newest = time.time()
	return total, newest


class Leftovers:
	def __init__(self, place, items, size):
		self.place, self.items, self.size = place, items, size  # items: (path, size)


def leftovers(among, home, cancel=None, now=None, days=None):
	"""What may be deleted in each place: its direct files and folders that nothing wrote or made for days days."""
	days = DAYS if days is None else days
	limit = (now if now is not None else time.time()) - days * 86400
	found = []
	for place in among:
		if not safeRoot(place.path, home):
			continue
		items, size = [], 0
		try:
			names = os.listdir(_long(place.path))
		except OSError:
			continue
		for name in names:
			full = os.path.join(place.path, name)
			try:
				if _isLink(os.lstat(_long(full))):
					continue
				bytes_, newest = measure(full, cancel)
			except OSError:
				continue
			if newest <= limit:
				items.append((full, bytes_))
				size += bytes_
		if items and size:
			found.append(Leftovers(place, items, size))
	return found


def _writable(function, path, _error):
	try:
		os.chmod(path, stat.S_IWRITE)
		function(path)
	except OSError:
		pass


def _removeTree(path):
	try:
		shutil.rmtree(path, onexc=_writable)
	except TypeError:  # Python 3.11
		shutil.rmtree(path, onerror=_writable)


def delete(found, cancel=None):
	"""Deletes the leftovers for good. Returns (bytes freed, items deleted, items left because a program uses them)."""
	freed = deleted = left = 0
	for group in found:
		for path, size in group.items:
			if cancel is not None and cancel.is_set():
				return freed, deleted, left
			target = _long(path)
			try:
				info = os.lstat(target)
				if _isLink(info):
					continue
				if stat.S_ISDIR(info.st_mode):
					if not target.endswith(LEAVING):
						os.rename(target, target + LEAVING)
						target += LEAVING
					_removeTree(target)
					remaining = measure(target, cancel)[0] if os.path.lexists(target) else 0
					freed += max(0, size - remaining)
					if os.path.lexists(target):
						left += 1
						# What could not be deleted gets its name back, so that whatever uses it still finds it.
						if not _long(path).endswith(LEAVING):
							try:
								os.rename(target, _long(path))
							except OSError:
								pass
					else:
						deleted += 1
				else:
					try:
						os.remove(target)
					except PermissionError:
						os.chmod(target, stat.S_IWRITE)
						os.remove(target)
					freed += size
					deleted += 1
			except FileNotFoundError:
				continue
			except OSError:
				left += 1
	return freed, deleted, left


# --- Measuring a whole drive ---

def _onDisk(path, size, attributes):
	if attributes & CLOUD_ONLY:
		return 0
	if attributes & SPARSE_OR_COMPRESSED and size > 1 << 20 and os.name == "nt":
		high = ctypes.c_uint32(0)
		get = ctypes.windll.kernel32.GetCompressedFileSizeW
		get.restype = ctypes.c_uint32
		low = get(path, ctypes.byref(high))
		if low != 0xFFFFFFFF:
			return (high.value << 32) + low
	return size


def scan(root, cancel=None, deepest=12, tell=None):
	"""The size of every folder of a drive down to deepest levels: {path: bytes}, the total measured and how many places
	could not be read. Links and junctions are not followed; cloud-only files count nothing."""
	sizes, denied = {}, 0
	root = os.path.abspath(root)
	order, stack = [], [(root, 0, None)]
	while stack:
		if cancel is not None and cancel.is_set():
			raise InterruptedError
		path, depth, parent = stack.pop()
		index = len(order)
		order.append([path, depth, parent, 0])
		if tell and depth == 1:
			tell(path)
		try:
			with os.scandir(_long(path)) as entries:
				for entry in entries:
					try:
						info = entry.stat(follow_symlinks=False)
						if stat.S_ISDIR(info.st_mode):
							if not _isLink(info):
								stack.append((os.path.join(path, entry.name), depth + 1, index))
						elif not _isLink(info):
							order[index][3] += _onDisk(entry.path, info.st_size, getattr(info, "st_file_attributes", 0))
					except OSError:
						denied += 1
		except OSError:
			denied += 1
	# Children come after their parents in order, so adding from the end up gives every folder its whole size.
	for path, depth, parent, size in reversed(order):
		if parent is not None:
			order[parent][3] += size
	for path, depth, parent, size in order:
		if depth <= deepest and size:
			sizes[os.path.normcase(path)] = (size, path)
	total = order[0][3] if order else 0
	return sizes, total, denied


def _sizeOf(sizes, path):
	return sizes.get(os.path.normcase(os.path.abspath(path)), (0, path))[0]


def _children(sizes, path):
	base = os.path.normcase(os.path.abspath(path)).rstrip("\\/") + os.sep
	return sorted(
		((size, full) for key, (size, full) in sizes.items() if key.startswith(base) and os.sep not in key[len(base):]),
		reverse=True)


def _drill(sizes, path, stops):
	"""The folder that really holds the room: while one folder inside holds most of it, that one."""
	while os.path.normcase(path) not in stops:
		inner = _children(sizes, path)
		if not inner or inner[0][0] < MOSTLY * _sizeOf(sizes, path):
			return path
		path = inner[0][1]
	return path


def _spoken(path, base):
	"""A folder inside base in words, the inner name first: "blindCoolTech in Music"."""
	return " in ".join(reversed(os.path.relpath(path, base).split(os.sep)))


def choices(sizes, root, home, roaming, local, dataDir=""):
	"""The largest folders that are the user's to decide about, each (size, what it is, what to do about it). Temporary
	files and caches are not among them: they are told as safe to delete."""
	models = os.path.join(dataDir, "models") if dataDir else ""
	oneDrive = os.path.join(home, "OneDrive")
	temp = os.path.join(local, "Temp")
	stops = {os.path.normcase(os.path.abspath(p)) for p in (models,) if p}
	skip = {os.path.normcase(os.path.abspath(p)) for p in (temp, home, os.path.join(home, "AppData"), oneDrive, local, roaming)}
	programs = [os.path.join(root, name) for name in ("Program Files", "Program Files (x86)", "ProgramData")]
	candidates = []
	for parent in (home, oneDrive, local, roaming):
		for size, path in _children(sizes, parent):
			if os.path.normcase(path) in skip:
				continue
			path = _drill(sizes, path, stops)
			candidates.append((_sizeOf(sizes, path), path, None))
	# A program is named by its own folder, never by a folder deep inside it.
	for parent in programs:
		for size, path in _children(sizes, parent):
			if os.path.basename(path).lower() not in SHARED:
				candidates.append((size, path, parent))
	named, seen = [], []
	lowModels, lowOneDrive, lowHome = (os.path.normcase(os.path.abspath(p)) if p else "" for p in (models, oneDrive, home))
	for size, path, parent in sorted(candidates, key=lambda item: item[0], reverse=True):
		key = os.path.normcase(path)
		if any(key == k or key.startswith(k + os.sep) or k.startswith(key + os.sep) for k in seen):
			continue
		seen.append(key)
		name = os.path.basename(path.rstrip("\\/"))
		if lowModels and (key == lowModels or key.startswith(lowModels + os.sep)):
			named.append((size, "VisionClaw's local AI models", "To remove one, open VisionClaw's settings and choose Manage models."))
		elif key.startswith(lowOneDrive + os.sep):
			named.append((size, f"the folder {_spoken(path, oneDrive)} in OneDrive",
				"In File Explorer, Free up space keeps it online and takes it off this computer."))
		elif parent and os.path.basename(parent) == "ProgramData":
			named.append((size, f"data that the program {name} keeps for everyone", "It goes when you uninstall that program."))
		elif parent:
			named.append((size, f"the program folder {name}", "If you do not use it, uninstall it in Settings, Apps."))
		else:
			shown = _spoken(path, home) if key.startswith(lowHome + os.sep) else path
			named.append((size, f"the folder {shown}", ""))
		if len(named) >= NAMED:
			break
	return named


def parts(sizes, root, home):
	"""The big parts of the drive, each (size, what it is)."""
	own = _sizeOf(sizes, home)
	found = [
		(own, "your account's files and settings"),
		(_sizeOf(sizes, os.path.join(root, "Windows")), "Windows"),
		(_sizeOf(sizes, os.path.join(root, "Program Files")) + _sizeOf(sizes, os.path.join(root, "Program Files (x86)")), "installed programs"),
		(_sizeOf(sizes, os.path.join(root, "ProgramData")), "data shared by programs"),
	]
	return sorted([item for item in found if item[0] >= 1 << 30], reverse=True)


# --- The sentences ---

def _listed(items):
	return "; ".join(items)


def safeText(found, days=None):
	days = DAYS if days is None else days
	if not found:
		return f"There are no temporary files or saved downloads older than {days} days to delete."
	whole = sum(group.size for group in found)
	each = _listed([f"{group.place.name}, {computer.sizeText(group.size)}" for group in found])
	return f"Safe to delete, {computer.sizeText(whole)} in all, none of it changed for {days} days: {each}."


def reportText(root, free, total, big, found, mine, binSize=None, unread=0, cleanWords=True):
	"""What takes the room on a drive, to be read out."""
	letter = root[:1].upper()
	share = round(100 * free / total) if total else 0
	short = total and (free < computer.LOW_SHARE * total or free < computer.LOW_BYTES)
	lines = [f"Drive {letter} has {computer.sizeText(free)} free of {computer.sizeText(total)}, {share} percent free. "
		+ ("Room is short." if short else "Room is not short.")]
	if big:
		lines.append("The big parts: " + _listed([f"{name}, {computer.sizeText(size)}" for size, name in big]) + ".")
	# found is None where the temporary files were just dealt with and are not to be told again.
	if found is not None:
		lines.append(safeText(found))
	if binSize:
		lines.append(f"The Recycle Bin holds {computer.sizeText(binSize)}; to empty it, say: empty the Recycle Bin.")
	if mine:
		lines.append("The largest things that are yours to decide about:")
		lines.extend(f"{number}. {what[0].upper()}{what[1:]}, {computer.sizeText(size)}. {todo}".rstrip() for number, (size, what, todo) in enumerate(mine, 1))
	if unread >= 2 << 30:
		lines.append(f"About {computer.sizeText(unread)} could not be measured, most likely restore points and Windows' own files.")
	if found and cleanWords:
		lines.append("To delete what is safe, say: clean up my drive.")
	return "\n".join(lines)


def question(found, days=None):
	"""The question before anything is deleted."""
	days = DAYS if days is None else days
	each = " ".join(f"{group.place.name[0].upper()}{group.place.name[1:]}: {computer.sizeText(group.size)}." for group in found)
	whole = computer.sizeText(sum(group.size for group in found))
	return (f"Delete these for good? {each} {whole} in all, none of it changed for {days} days. They cannot be brought "
		"back; programs make or download them again when they need them. Your documents, pictures, music and programs "
		"are not touched.")


def doneText(root, freed, deleted, left, before, after):
	letter = root[:1].upper()
	said = f"Deleted {computer.sizeText(freed)}, {computer.many(deleted, 'item')}."
	if after is not None:
		said += f" {'The drive' if host.LINUX else f'Drive {letter}'} now has {computer.sizeText(after)} free"
		said += f", {computer.sizeText(after - before)} more than before." if before is not None and after > before else "."
	if left:
		said += f" {computer.many(left, 'item')} could not be deleted, most likely because a program is using them, and were left."
	return said
