# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - pocket tools: its own small tools in Python that only read (docs/skillschain.md, Part 04, section
# 4; decision D9 of 2026-11-20: "Yes, on", tried first). What grep, head, tail, wc, diff, a checksum, du and the
# like do, without PowerShell and without anything downloaded. Each is one implementation of an ability
# (claw/psabilities.py); the same ability has a PowerShell implementation beside it.
#
# Rules: no pocket tool writes, moves, deletes or starts anything; each works on places that plain code found and
# judged (psabilities.Places: the user's own folders, never where keys are kept); a walk through a folder stays
# inside it, also where a link leads out; every loop looks at the stop; what is read is limited, and where a limit
# was reached the result says so. A tool gives rows (a list of dictionaries, with the column names its ability
# shows) or lines of text, and notes for the user; plain code puts them into words (psabilities.said).
# No NVDA dependencies.

import csv
import fnmatch
import hashlib
import io
import json
import os
import time

from . import host

if host.LINUX:
	from ..onlinux import files as onLinux

# The most files a walk looks at, the largest text file that is read, and the longest line that is given.
MAX_WALK = 20000
MAX_TEXT_BYTES = 20 * 1024 * 1024
MAX_HASH_BYTES = 4 * 1024 * 1024 * 1024
MAX_LINE = 600
ALGORITHMS = {"SHA256": "sha256", "SHA1": "sha1", "MD5": "md5", "SHA384": "sha384", "SHA512": "sha512"}

# Endings of files that are never text: programs and their parts, archives and packages (an NVDA add-on is a zip),
# sound, video, pictures, fonts, documents kept in a binary or zipped form, models and databases. A search for text
# does not open them at all. Found inside NVDA on 2026-11-24: a search of a Documents folder of 27,334 files opened
# thousands of programs and sounds to find that they were not text; Windows security scans every program that is
# opened, so it took minutes, and a file Defender took for harmful was opened in passing. Kept narrow: an ending that
# can be text (.dat, .log, .com as in a saved address, and no ending at all) is not in the list; such a file is still
# opened, and left out after it was read only where it holds no text, as before (readText).
NOT_TEXT = frozenset((
	# programs and their parts
	".exe", ".dll", ".sys", ".msi", ".msix", ".msp", ".appx", ".appxbundle", ".cab", ".ocx", ".cpl", ".scr", ".drv",
	".efi", ".pyd", ".pyc", ".pyo", ".obj", ".lib", ".pdb", ".exp", ".ilk", ".o", ".a", ".so", ".dylib", ".class",
	".jar", ".bin",
	# archives and packages
	".zip", ".7z", ".rar", ".gz", ".tgz", ".bz2", ".xz", ".zst", ".tar", ".iso", ".img", ".vhd", ".vhdx", ".wim",
	".nvda-addon", ".nupkg", ".whl", ".apk",
	# sound and video
	".wav", ".mp3", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".m4b", ".aac", ".wma", ".aif", ".aiff", ".mid", ".midi",
	".mp4", ".m4v", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv", ".mpg", ".mpeg", ".3gp",
	# pictures and fonts
	".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".icns", ".tif", ".tiff", ".webp", ".heic", ".psd",
	".ttf", ".otf", ".woff", ".woff2", ".eot",
	# documents in a binary or zipped form, databases and models
	".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".epub", ".pst", ".ost",
	".db", ".sqlite", ".mdb", ".accdb", ".gguf", ".onnx", ".safetensors", ".pt", ".lnk",
))


def notText(path):
	"""Whether a file's ending says it is never text, so that a search does not open it."""
	return os.path.splitext(str(path))[1].lower() in NOT_TEXT


class PocketError(Exception):
	"""A pocket tool could not do it. The message is a plain sentence for the user."""


class Stopped(Exception):
	"""The request was stopped while a pocket tool worked."""


class Found:
	"""What a pocket tool found. rows: a list of dictionaries, or None where it gives text. text: lines of text, or
	"". notes: sentences the user must hear with it, as that a limit was reached."""

	def __init__(self, rows=None, text="", notes=()):
		self.rows, self.text, self.notes = rows, text, list(notes)


def _check(cancel):
	if cancel is not None and cancel.is_set():
		raise Stopped()


def _stamp(seconds):
	return time.strftime("%Y-%m-%d %H:%M", time.localtime(seconds))


def readText(path, limit=MAX_TEXT_BYTES):
	"""A text file's text, or None where it is no text or is too large. A mark at its start says how it is
	written; without one it is read as UTF-8, and where that does not fit, as Windows' own code page."""
	try:
		if os.path.getsize(path) > limit:
			return None
		with open(path, "rb") as f:
			data = f.read()
	except OSError:
		return None
	if data[:3] == b"\xef\xbb\xbf":
		return data[3:].decode("utf-8", "replace")
	if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
		return data.decode("utf-16", "replace")
	if b"\x00" in data[:4096]:
		return None
	try:
		return data.decode("utf-8")
	except UnicodeDecodeError:
		return data.decode("cp1252", "replace")


def _lines(path):
	text = readText(path)
	if text is None:
		raise PocketError(f"{path} is not a text file VisionClaw can read, or it is larger than {MAX_TEXT_BYTES // (1024 * 1024)} megabytes.")
	return text.splitlines()


def walk(folder, pattern="*", cancel=None, notes=None, most=MAX_WALK):
	"""Every file in a folder and the folders below it whose name fits the pattern, as full paths, in order. It
	stays inside the folder: a folder that is a link to somewhere else is not entered."""
	root = os.path.realpath(folder)
	found = []
	for where, folders, files in os.walk(folder):
		_check(cancel)
		folders[:] = sorted(
			name for name in folders
			if os.path.realpath(os.path.join(where, name)).lower().startswith(root.lower().rstrip(os.sep) + os.sep))
		for name in sorted(files):
			if pattern in ("*", "*.*", "") or fnmatch.fnmatch(name.lower(), pattern.lower()):
				found.append(os.path.join(where, name))
				if len(found) >= most:
					if notes is not None:
						notes.append(f"Only the first {most} files were looked at; there are more.")
					return found
	return found


def _short(line):
	line = line.strip()
	return line if len(line) <= MAX_LINE else line[:MAX_LINE] + " (the line goes on)"


# --- Looking for text ---

def search_text(folder, text, files="*", limit=50, cancel=None):
	"""The lines that hold a text, in the files of a folder and the folders below it. Case does not matter."""
	notes, rows, skipped, unopened = [], [], 0, 0
	wanted = text.lower()

	def told():
		said = list(notes)
		if unopened:
			said.append(
				f"{unopened} files whose names end as programs, sounds, pictures, archives or packages do, which are never "
				"text, were not opened.")
		if skipped:
			said.append(f"{skipped} files that are not text, or are very large, were not read.")
		return said
	for path in walk(folder, files, cancel, notes):
		_check(cancel)
		if notText(path):
			unopened += 1
			continue
		content = readText(path)
		if content is None:
			skipped += 1
			continue
		for number, line in enumerate(content.splitlines(), 1):
			if wanted in line.lower():
				rows.append({"Path": path, "LineNumber": number, "Line": _short(line)})
				if len(rows) > limit:
					return Found(rows, notes=told())
	return Found(rows, notes=told())


def search_file(file, text, limit=50, cancel=None):
	wanted = text.lower()
	rows = []
	for number, line in enumerate(_lines(file), 1):
		if wanted in line.lower():
			rows.append({"LineNumber": number, "Line": _short(line)})
			if len(rows) > limit:
				break
	return Found(rows)


def count_text(file, cancel=None):
	text = readText(file)
	if text is None:
		raise PocketError(f"{file} is not a text file VisionClaw can read, or it is very large.")
	return Found([{"Lines": len(text.splitlines()), "Words": len(text.split()), "Characters": len(text)}])


def head(file, count=10, cancel=None):
	return Found(text="\n".join(_lines(file)[:count]))


def tail(file, count=10, cancel=None):
	lines = _lines(file)
	return Found(text="\n".join(lines[-count:] if count else []))


def read_range(file, first=1, count=10, cancel=None):
	lines = _lines(file)
	notes = [] if first <= len(lines) else [f"The file has only {len(lines)} lines."]
	return Found(text="\n".join(lines[first - 1:first - 1 + count]), notes=notes)


def sorted_lines(file, cancel=None):
	seen, kept = set(), []
	for line in sorted(_lines(file), key=str.lower):
		if line.lower() not in seen:
			seen.add(line.lower())
			kept.append(line)
	return Found(text="\n".join(kept))


def compare(first, second, limit=50, cancel=None):
	"""The lines that are in one of two text files and not in the other, as Compare-Object says it: "<=" for a
	line only in the first, "=>" for one only in the second. The order of the lines does not matter."""
	one, two = _lines(first), _lines(second)
	left, right = list(two), list(one)
	rows = []
	for line in one:
		if line in left:
			left.remove(line)
		else:
			rows.append({"SideIndicator": "<=", "InputObject": _short(line)})
	for line in two:
		if line in right:
			right.remove(line)
		else:
			rows.append({"SideIndicator": "=>", "InputObject": _short(line)})
	return Found(rows[:limit + 1])


# --- Facts about files and folders ---

def checksum(file, algorithm="SHA256", cancel=None):
	name = ALGORITHMS.get(str(algorithm).upper())
	if name is None:
		raise PocketError(f"VisionClaw's own checksum knows {', '.join(ALGORITHMS)}.")
	if os.path.getsize(file) > MAX_HASH_BYTES:
		raise PocketError("That file is larger than 4 gigabytes, which is more than VisionClaw's own checksum reads.")
	digest = hashlib.new(name)
	with open(file, "rb") as f:
		while True:
			_check(cancel)
			block = f.read(1 << 20)
			if not block:
				break
			digest.update(block)
	return Found([{"Algorithm": str(algorithm).upper(), "Hash": digest.hexdigest().upper()}])


def file_facts(file, cancel=None):
	facts = os.stat(file)
	# On Linux st_ctime says when something about the file was changed last, and Python does not tell when it was made.
	made = onLinux.madeAt(file) if host.LINUX else facts.st_ctime
	return Found([{
		"Name": os.path.basename(file), "Length": facts.st_size, "CreationTime": _stamp(made) if made else "",
		"LastWriteTime": _stamp(facts.st_mtime)}])


def python_syntax(file, cancel=None):
	"""Whether a Python file can be read as Python at all, by Python's own parser, which runs none of it; with
	where the first mistake is, or how many functions and classes it has and what it imports."""
	import ast
	import sys
	text = readText(file)
	name = os.path.basename(file)
	if text is None:
		raise PocketError(f"{file} is not a text file VisionClaw can read, or it is very large.")
	version = f"{sys.version_info[0]}.{sys.version_info[1]}"
	try:
		tree = ast.parse(text, filename=name)
	except SyntaxError as e:
		line = (e.text or "").strip()
		return Found(text=(
			f"{name} has a syntax error at line {e.lineno}" + (f", column {e.offset}" if e.offset else "") + f": {e.msg}."
			+ (f" That line is: {_short(line)}" if line else "")
			+ f" It was read as Python {version}, the Python this NVDA runs; only the first mistake is found. Nothing was run."))
	except (ValueError, RecursionError) as e:
		raise PocketError(f"{name} could not be read as Python: {e}.")
	functions = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree))
	classes = sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree))
	imports = []
	for node in ast.walk(tree):
		for found in ([alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or "."] if isinstance(node, ast.ImportFrom) else []):
			if found not in imports:
				imports.append(found)
	return Found(text=(
		f"{name} has no syntax error. It has {len(text.splitlines())} lines, {functions} functions and {classes} classes"
		+ (f", and imports {', '.join(imports)}" if imports else ", and imports nothing")
		+ f". It was read as Python {version}, the Python this NVDA runs, and nothing of it was run: a file without syntax "
		"errors can still fail when it runs."))


def changed_since(folder, days=1, limit=100, cancel=None):
	"""The files of a folder and the folders below it that were changed in the last days, the newest first."""
	notes = []
	since = time.time() - days * 86400
	found = []
	for path in walk(folder, "*", cancel, notes):
		_check(cancel)
		try:
			changed = os.path.getmtime(path)
		except OSError:
			continue
		if changed >= since:
			found.append((changed, path))
	found.sort(reverse=True)
	return Found([{"FullName": path, "LastWriteTime": _stamp(changed)} for changed, path in found[:limit + 1]], notes=notes)


def _sized(folder, pattern, cancel, notes):
	found = []
	for path in walk(folder, pattern, cancel, notes):
		try:
			facts = os.stat(path)
		except OSError:
			continue
		found.append((path, facts.st_size, facts.st_mtime))
	return found


def folder_size(folder, cancel=None):
	notes = []
	files = _sized(folder, "*", cancel, notes)
	return Found([{"Count": len(files), "Sum": sum(size for _path, size, _when in files)}], notes=notes)


def list_folder(folder, limit=200, cancel=None):
	rows = []
	for name in sorted(os.listdir(folder), key=str.lower):
		_check(cancel)
		path = os.path.join(folder, name)
		try:
			facts = os.stat(path)
		except OSError:
			continue
		isFolder = os.path.isdir(path)
		rows.append({
			"Name": name, "Length": "" if isFolder else facts.st_size, "LastWriteTime": _stamp(facts.st_mtime),
			"PSIsContainer": "True" if isFolder else "False"})
		if len(rows) > limit:
			break
	return Found(rows)


def largest(folder, count=10, cancel=None):
	notes = []
	files = sorted(_sized(folder, "*", cancel, notes), key=lambda item: -item[1])
	return Found([{"FullName": path, "Length": size} for path, size, _when in files[:count]], notes=notes)


def newest(folder, count=10, cancel=None):
	notes = []
	files = sorted(_sized(folder, "*", cancel, notes), key=lambda item: -item[2])
	return Found([{"FullName": path, "LastWriteTime": _stamp(when)} for path, _size, when in files[:count]], notes=notes)


def count_files(folder, files="*", cancel=None):
	notes = []
	return Found([{"Count": len(walk(folder, files, cancel, notes))}], notes=notes)


def find_files(folder, files="*", limit=100, cancel=None):
	notes = []
	found = _sized(folder, files, cancel, notes)
	return Found([{"FullName": path, "Length": size} for path, size, _when in found[:limit + 1]], notes=notes)


def by_type(folder, cancel=None):
	notes, counts = [], {}
	for path in walk(folder, "*", cancel, notes):
		ending = os.path.splitext(path)[1].lower()
		counts[ending] = counts.get(ending, 0) + 1
	rows = [{"Name": ending or "(no ending)", "Count": count} for ending, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
	return Found(rows, notes=notes)


def duplicates(folder, cancel=None):
	"""Files in a folder and the folders below it that hold exactly the same bytes: first by size, then by a
	checksum of those of one size. Empty files are left out."""
	notes, bySize = [], {}
	for path, size, _when in _sized(folder, "*", cancel, notes):
		if size:
			bySize.setdefault(size, []).append(path)
	rows, group = [], 0
	for size, paths in sorted(bySize.items(), key=lambda item: -item[0]):
		if len(paths) < 2:
			continue
		byHash = {}
		for path in paths:
			try:
				byHash.setdefault(checksum(path, "SHA256", cancel).rows[0]["Hash"], []).append(path)
			except (OSError, PocketError):
				continue
		for same in byHash.values():
			if len(same) > 1:
				group += 1
				rows.extend({"Group": group, "FullName": path, "Length": size} for path in same)
	return Found(rows, notes=notes)


# --- Files that hold data ---

def json_value(file, key, cancel=None):
	"""The value under a key of a JSON file. A key with dots in it goes down a level at each dot."""
	text = readText(file)
	if text is None:
		raise PocketError(f"{file} is not a text file VisionClaw can read.")
	try:
		value = json.loads(text)
	except ValueError as e:
		raise PocketError(f"{file} is not valid JSON: {e}")
	for part in [part for part in str(key).split(".") if part]:
		if isinstance(value, dict):
			found = [name for name in value if name.lower() == part.lower()]
			if not found:
				raise PocketError(f"There is no key {part} there. The keys are: {', '.join(str(name) for name in list(value)[:40])}.")
			value = value[found[0]]
		elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
			value = value[int(part)]
		else:
			raise PocketError(f"Under {key}, {part} leads nowhere.")
	if isinstance(value, (dict, list)):
		return Found(text=json.dumps(value, ensure_ascii=False, indent=1))
	return Found(text=str(value))


def csv_rows(file, count=5, cancel=None):
	text = readText(file)
	if text is None:
		raise PocketError(f"{file} is not a text file VisionClaw can read.")
	rows = []
	for number, row in enumerate(csv.DictReader(io.StringIO(text))):
		if number >= count:
			break
		rows.append(", ".join(f"{name}: {value}" for name, value in row.items() if name is not None))
	return Found(text="\n".join(f"Row {number}: {row}" for number, row in enumerate(rows, 1)))


# The most values of one column that are given (2026-11-24); where there are more, that is said.
MAX_COLUMN_VALUES = 500


def columns(file, column, cancel=None):
	"""One column of a table kept as a CSV file, as cut does: by the name its first row gives it, without regard to case,
	or by its number, counted from 1. A column that is not there is said with the columns that are."""
	text = readText(file)
	if text is None:
		raise PocketError(f"{file} is not a text file VisionClaw can read.")
	reader = csv.reader(io.StringIO(text))
	header = next(reader, None) or []
	names = [str(name).strip() for name in header]
	wanted = str(column or "").strip()
	if wanted.isdigit() and 1 <= int(wanted) <= len(names):
		at = int(wanted) - 1
	else:
		at = next((index for index, name in enumerate(names) if name.lower() == wanted.lower()), None)
	if at is None:
		shown = [name for name in names if name]
		listed = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1] if shown else "none"
		raise PocketError(f"The table has no column called {wanted}. Its columns are {listed}.")
	values, notes = [], []
	for row in reader:
		_check(cancel)
		if len(values) >= MAX_COLUMN_VALUES:
			notes.append(f"Only the first {MAX_COLUMN_VALUES} values are given; the table has more.")
			break
		values.append(_short(row[at]) if at < len(row) else "")
	return Found(text="\n".join(values), notes=notes)


def sort_unique(file, cancel=None):
	"""Each different line of a file with how often it comes, the most often first, as sort and uniq -c do; lines that
	differ only in case are one, as PowerShell's Group-Object counts them, written as they first came."""
	counts, first = {}, {}
	for line in _lines(file):
		_check(cancel)
		key = line.lower()
		counts[key] = counts.get(key, 0) + 1
		first.setdefault(key, line)
	order = sorted(counts, key=lambda key: (-counts[key], key))
	return Found([{"Name": first[key], "Count": counts[key]} for key in order])


# --- What is done with rows (the links of a pipeline) ---

def st_count(rows):
	return [{"Count": len(rows)}]


def st_first(rows, count=10):
	return rows[:count]


def _key(value):
	text = str(value)
	try:
		return (0, float(text), "")
	except ValueError:
		return (1, 0.0, text.lower())


def st_sort(rows, by, descending=False):
	return sorted(rows, key=lambda row: _key(row.get(by, "")), reverse=bool(descending))


def st_match(rows, field, text):
	wanted = str(text).lower()
	return [row for row in rows if wanted in str(row.get(field, "")).lower()]


SOURCES = {
	"search_text": search_text, "search_file": search_file, "count_text": count_text, "head": head, "tail": tail,
	"read_range": read_range, "sorted_lines": sorted_lines, "compare": compare, "checksum": checksum,
	"file_facts": file_facts, "folder_size": folder_size, "list_folder": list_folder, "largest": largest,
	"newest": newest, "count_files": count_files, "find_files": find_files, "by_type": by_type,
	"duplicates": duplicates, "json_value": json_value, "csv_rows": csv_rows, "python_syntax": python_syntax,
	"changed_since": changed_since, "columns": columns, "sort_unique": sort_unique}
STAGES = {"st_count": st_count, "st_first": st_first, "st_sort": st_sort, "st_match": st_match}
