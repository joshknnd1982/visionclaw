# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's pocket tools (claw/pocket.py): its own small tools in Python that only read. Every tool on files
the test made in a folder of its own; how files written in different ways are read; the limits; a walk that stays
inside its folder, also where a link leads out; stopping; and that no tool changes anything.

  python tests/test_pocket.py
"""
import os
import shutil
import sys
import tempfile
import threading

import harness  # noqa: F401
from visionClaw.claw import pocket

BASE = tempfile.mkdtemp(prefix="visionclaw-pocket-")
ROOT = os.path.join(BASE, "Documents")
OUTSIDE = os.path.join(BASE, "outside")
for folder in (ROOT, os.path.join(ROOT, "sub"), OUTSIDE):
	os.makedirs(folder)


def write(path, data):
	with open(path, "wb") as f:
		f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
	return path


A = write(os.path.join(ROOT, "a.txt"), "alpha\nBudget for March\nomega\n")
B = write(os.path.join(ROOT, "sub", "b.txt"), "the budget again\nand more\n")
write(os.path.join(ROOT, "sub", "copy-of-a.txt"), "alpha\nBudget for March\nomega\n")
write(os.path.join(ROOT, "picture.bin"), b"\x00\x01\x02budget\x00" * 50)
write(os.path.join(OUTSIDE, "secret.txt"), "budget outside\n")
UTF16 = write(os.path.join(ROOT, "utf16.txt"), "﻿café budget\n".encode("utf-16-le"))
ANSI = write(os.path.join(ROOT, "ansi.txt"), "café budget\n".encode("cp1252"))
BOM = write(os.path.join(ROOT, "bom.txt"), b"\xef\xbb\xbf" + "naïve budget\n".encode("utf-8"))
write(os.path.join(ROOT, "data.json"), '{"name": "demo", "nested": {"version": "1.2.3", "list": [1, 2]}}')
write(os.path.join(ROOT, "table.csv"), "name,city\nAnn,Oslo\nBo,Rome\nCy,Bonn\n")
try:
	import _winapi
	_winapi.CreateJunction(OUTSIDE, os.path.join(ROOT, "link"))
	HAS_LINK = True
except Exception:
	HAS_LINK = False


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def snapshot():
	found = {}
	for where, _folders, files in os.walk(BASE):
		for name in files:
			path = os.path.join(where, name)
			found[path] = (os.path.getsize(path), os.path.getmtime(path))
	return found


def main():
	print("VisionClaw's pocket tools")
	before = snapshot()
	try:
		found = pocket.search_text(ROOT, "budget")
		names = sorted(os.path.basename(row["Path"]) for row in found.rows)
		check(names == ["a.txt", "ansi.txt", "b.txt", "bom.txt", "copy-of-a.txt", "utf16.txt"], names)
		check(not any("outside" in row["Path"] or "link" in row["Path"] for row in found.rows), "a walk stays inside its folder" + ("" if HAS_LINK else " (no link could be made here)"))
		check(any("not text" in note or "never text" in note for note in found.notes), "a file that is no text is left out, and that is said")
		check(next(row for row in found.rows if row["Path"] == A) == {"Path": A, "LineNumber": 2, "Line": "Budget for March"}, "the line, its number, case does not matter")
		check([row["Line"] for row in pocket.search_text(ROOT, "café").rows] == ["café budget", "café budget"], "UTF-16 and Windows' own code page are read")
		check(len(pocket.search_text(ROOT, "budget", limit=2).rows) == 3, "one more than the limit is given, so that more can be said")
		check([os.path.basename(row["Path"]) for row in pocket.search_text(ROOT, "budget", files="b*.txt").rows] == ["bom.txt", "b.txt"], "a kind of file")
		check(pocket.search_file(A, "OMEGA").rows == [{"LineNumber": 3, "Line": "omega"}], "one file")
		check(pocket.count_text(A).rows == [{"Lines": 3, "Words": 5, "Characters": 29}], pocket.count_text(A).rows)
		check(pocket.head(A, 2).text == "alpha\nBudget for March" and pocket.tail(A, 1).text == "omega", "the first and the last lines")
		check(pocket.read_range(A, 2, 1).text == "Budget for March" and pocket.read_range(A, 9, 1).notes, "lines from the middle; past the end is said")
		check(pocket.sorted_lines(B).text == "and more\nthe budget again", "sorted")
		rows = pocket.compare(A, B).rows
		check({"SideIndicator": "<=", "InputObject": "alpha"} in rows and {"SideIndicator": "=>", "InputObject": "and more"} in rows and len(rows) == 5, rows)
		check(pocket.compare(A, os.path.join(ROOT, "sub", "copy-of-a.txt")).rows == [], "the same lines")
		import hashlib
		check(pocket.checksum(A, "sha256").rows == [{"Algorithm": "SHA256", "Hash": hashlib.sha256(open(A, "rb").read()).hexdigest().upper()}], "a checksum")
		check(pocket.file_facts(A).rows[0]["Length"] == 29 and pocket.file_facts(A).rows[0]["Name"] == "a.txt", "a file's facts")
		size = pocket.folder_size(ROOT).rows[0]
		inside = [path for path in before if path.startswith(ROOT) and os.sep + "link" + os.sep not in path]
		check(size["Count"] == len(inside) and size["Sum"] == sum(before[path][0] for path in inside), size)
		listed = pocket.list_folder(ROOT).rows
		check({"sub": "True", "a.txt": "False"}.items() <= {row["Name"]: row["PSIsContainer"] for row in listed}.items(), "a folder's own things, folders marked")
		check(os.path.basename(pocket.largest(ROOT, 1).rows[0]["FullName"]) == "picture.bin", "the largest file")
		check(len(pocket.newest(ROOT, 3).rows) == 3, "the newest files")
		check(pocket.count_files(ROOT, "*.txt").rows == [{"Count": 6}], pocket.count_files(ROOT, "*.txt").rows)
		check({row["Name"]: row["Count"] for row in pocket.by_type(ROOT).rows} == {".txt": 6, ".bin": 1, ".json": 1, ".csv": 1}, "by kind")
		twins = pocket.duplicates(ROOT).rows
		check(sorted(os.path.basename(row["FullName"]) for row in twins) == ["a.txt", "copy-of-a.txt"] and twins[0]["Group"] == 1, twins)
		check(pocket.json_value(os.path.join(ROOT, "data.json"), "nested.version").text == "1.2.3", "a value of a JSON file, a level down")
		for key in ("missing", "name.deeper"):
			try:
				pocket.json_value(os.path.join(ROOT, "data.json"), key)
				raise AssertionError("a key that is not there must be said")
			except pocket.PocketError:
				pass
		check(pocket.csv_rows(os.path.join(ROOT, "table.csv"), 2).text == "Row 1: name: Ann, city: Oslo\nRow 2: name: Bo, city: Rome", "rows of a table")
		# 2026-11-24: one column of a table, by its name or its number (cut), and each line with how often it comes
		# (sort | uniq -c).
		table = os.path.join(ROOT, "table.csv")
		check(pocket.columns(table, "City").text == "Oslo\nRome\nBonn" and pocket.columns(table, "2").text == "Oslo\nRome\nBonn", "a column")
		try:
			pocket.columns(table, "country")
			raise AssertionError("a column that is not there must be said")
		except pocket.PocketError as e:
			check("no column called country" in str(e) and "name and city" in str(e), str(e))
		check(pocket.sort_unique(A).rows == [{"Name": "alpha", "Count": 1}, {"Name": "Budget for March", "Count": 1}, {"Name": "omega", "Count": 1}],
			pocket.sort_unique(A).rows)
		for tool, arguments in ((pocket.head, (os.path.join(ROOT, "picture.bin"),)), (pocket.checksum, (A, "CRC"))):
			try:
				tool(*arguments)
				raise AssertionError("this must be refused with a sentence")
			except pocket.PocketError:
				pass
		# The links of a pipeline, on rows.
		rows = [{"Name": "b", "Length": "10"}, {"Name": "a", "Length": "9"}, {"Name": "c big", "Length": "200"}]
		check([row["Name"] for row in pocket.st_sort(rows, "Length")] == ["a", "b", "c big"], "numbers are sorted as numbers")
		check([row["Name"] for row in pocket.st_sort(rows, "Name", True)] == ["c big", "b", "a"], "the other way round")
		check(pocket.st_count(rows) == [{"Count": 3}] and pocket.st_first(rows, 1) == rows[:1] and pocket.st_match(rows, "Name", "BIG") == rows[2:], "count, first, only those with a text")
		# Stopped, and the limit of a walk.
		stop = threading.Event()
		stop.set()
		try:
			pocket.search_text(ROOT, "budget", cancel=stop)
			raise AssertionError("a stopped request must stop the tool")
		except pocket.Stopped:
			pass
		notes = []
		check(len(pocket.walk(ROOT, "*", None, notes, most=3)) == 3 and notes, "a walk ends at its limit and says so")
		check(snapshot() == before, "no pocket tool changed, made or removed anything")
		# Lines that repeat, counted as Group-Object counts them: without regard to case, the most often first.
		elsewhere = tempfile.mkdtemp(prefix="visionclaw-pocket-repeats-")
		try:
			repeats = write(os.path.join(elsewhere, "repeats.txt"), "b\nA\na\nc\nb\nb\n")
			check(pocket.sort_unique(repeats).rows == [{"Name": "b", "Count": 3}, {"Name": "A", "Count": 2}, {"Name": "c", "Count": 1}],
				pocket.sort_unique(repeats).rows)
		finally:
			shutil.rmtree(elsewhere, ignore_errors=True)
		# A file whose ending says it is never text is not opened by a search, whatever it holds. Found inside NVDA on
		# 2026-11-24: a search of 27,334 files opened thousands of programs and sounds, which Windows security scans as
		# they are opened, and took minutes. Here a program and a sound hold the word as plain text: only an opened file
		# could find it.
		mixed = tempfile.mkdtemp(prefix="visionclaw-pocket-mixed-")
		try:
			write(os.path.join(mixed, "notes.txt"), "the budget is due\n")
			write(os.path.join(mixed, "setup.exe"), "budget written as text in a program\n")
			write(os.path.join(mixed, "Song.WAV"), "budget written as text in a sound\n")
			write(os.path.join(mixed, "addon.nvda-addon"), "budget written as text in a package\n")
			write(os.path.join(mixed, "readme"), "budget in a file without an ending\n")
			found = pocket.search_text(mixed, "budget")
			names = sorted(os.path.basename(row["Path"]) for row in found.rows)
			check(names == ["notes.txt", "readme"], f"files that are never text are not opened: {names}")
			check(any("3 files" in note and "were not opened" in note for note in found.notes), found.notes)
			check(pocket.notText("C:\\x\\y.EXE") and pocket.notText("a.nvda-addon") and not pocket.notText("a.txt") and not pocket.notText("a.log") and not pocket.notText("readme"), "the endings")
		finally:
			shutil.rmtree(mixed, ignore_errors=True)
		check(not any(name in open(pocket.__file__, encoding="utf-8").read() for name in ("os.remove", "os.rename", "shutil", "subprocess", "os.system", '"w"', "'w'", '"a"', "os.makedirs")),
			"the pocket tools' own code has nothing that writes or starts something")
	finally:
		shutil.rmtree(BASE, ignore_errors=True)
	print(f"  {len(pocket.SOURCES)} tools and {len(pocket.STAGES)} links on files of the test's own: text written in four ways read, limits said, the walk kept inside, nothing changed")
	print("OK")


if __name__ == "__main__":
	sys.exit(main())
