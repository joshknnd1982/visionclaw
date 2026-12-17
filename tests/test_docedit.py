# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A document that is there, edited by plain code (Phase 7b of docs/PLAN-chatbot.md, claw/documents/edit.py). Written
before the code, from what the plan and the owner asked:
- the kinds .docx .xlsx .pptx .odt .ods .odp .txt .md .csv, and never a PDF, an old format or a file with macros;
- a fixed list of operations: replace words (one place or all), rewrite a paragraph, add or delete a paragraph, heading
  or list item, set a cell's value or formula, add a row, change a slide's title, text or notes, add alternative text to
  a picture, make a line a real heading;
- the rest of the file stays byte for byte: every other zip entry copied unchanged (compared here record by record,
  packed as they were), the edited part changed only where the change is, and the document read back by the Phase 2a
  reader with only the asked change;
- refused: a file that is open in a program (Office's ~$ file, LibreOffice's .~lock file, or held open), read-only, not
  there, signed, locked with a password, or holding macros;
- a backup first, the file written whole or not at all, read back and checked; "undo that" gives back the very same
  bytes, and does nothing to a file changed since;
- a changed formula has no stored value, and the program is asked to work it out again.
Every file is made by this test, from text in it (tests/docbuild.py, claw/documents/write.py), in a folder of its own
that is deleted at the end. Nothing of the user's is touched; no program is started. tests/live_docedit.py does the same
on files LibreOffice wrote, and opens the edited files in LibreOffice.

	python tests/test_docedit.py
"""
import difflib
import hashlib
import os
import shutil
import stat
import struct
import sys
import tempfile
import time
import zipfile

import harness  # noqa: F401
import docbuild

from visionClaw.claw import documents
from visionClaw.claw.documents import edit, model, write

failures = []
done = [0]


def check(name, condition, detail=""):
	done[0] += 1
	if not condition:
		failures.append(name)
		print(f"FAIL {name}: {detail}")


MARKDOWN = """# Quarterly report

This report covers last year and the draft plan.

## Budget

Costs rose by 4 percent last year.

- Milk
- Bread
- Call the bank

Introduction

## Old notes

These notes are out of date.
"""

root = tempfile.mkdtemp(prefix="vc-docedit-")
count = [0]


def fresh(ending, name="report"):
	"""A new path in a folder of its own, so that no two cases share a file."""
	count[0] += 1
	folder = os.path.join(root, f"case{count[0]}")
	os.makedirs(folder)
	return os.path.join(folder, name + ending)


def made(ending, text=MARKDOWN, name="report"):
	path = fresh(ending, name)
	data = write.build(ending, write.fromMarkdown(text), title="Quarterly report").data
	with open(path, "wb") as handle:
		handle.write(data)
	return path


def built(kind, **options):
	path = fresh("." + kind, kind)
	getattr(docbuild, kind)(path, **options)
	return path


def bytesOf(path):
	with open(path, "rb") as handle:
		return handle.read()


def records(data):
	"""Every entry of a zip as it is packed: {name: (its local record, its central record without the offset)}, read
	from the bytes themselves, so that "copied unchanged" is held to the packed bytes, not to what they unpack to."""
	import io
	found = {}
	with zipfile.ZipFile(io.BytesIO(data)) as archive:
		infos = sorted(archive.infolist(), key=lambda info: info.header_offset)
		starts = [info.header_offset for info in infos] + [archive.start_dir]
		for at, info in enumerate(infos):
			local = data[starts[at]:starts[at + 1]]
			found[info.filename] = local
	# The central directory's own record of each entry, with the offset of its local record left out.
	end = data.rfind(b"PK\x05\x06")
	size, offset = struct.unpack("<II", data[end + 12:end + 20])
	at = offset
	while at < offset + size:
		nameLength, extraLength, commentLength = struct.unpack("<HHH", data[at + 28:at + 34])
		name = data[at + 46:at + 46 + nameLength].decode("utf-8", "replace")
		record = data[at:at + 46 + nameLength + extraLength + commentLength]
		found[name] = (found.get(name), record[:42] + record[46:])
		at += 46 + nameLength + extraLength + commentLength
	return found


def sameExcept(old, new, changed, name):
	"""Every entry but the changed ones is the very same packed bytes, in the same order."""
	before, after = records(old), records(new)
	check(f"{name}: the same entries", list(before) == list(after), (list(before), list(after)))
	for entry in before:
		if entry in changed:
			continue
		check(f"{name}: {entry} copied unchanged", before[entry] == after.get(entry), entry)
	for entry in changed:
		check(f"{name}: {entry} changed", before.get(entry) != after.get(entry), entry)


def sigs(path):
	doc = documents.read(path)
	found = []
	for block in doc.blocks:
		text = " ".join(block.text.split())
		if block.kind == model.TABLE:
			text = repr([[" ".join(cell.split()) for cell in row] for row in (block.rows or ())])
		found.append((block.kind, text, block.level))
	return found


def changes(oldPath, newPath):
	"""What the reader sees changed: [(tag, old blocks, new blocks)] for every part that differs."""
	old, new = sigs(oldPath), sigs(newPath)
	found = []
	for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
		if tag != "equal":
			found.append((tag, old[a:b], new[c:d]))
	return found


def edited(path, op, name):
	"""Load, plan and apply an operation; the edited file is written beside the first as a new file, never over it.
	Returns (editable, change, new path), or (None, refusal, None)."""
	try:
		ed = edit.load(path)
		change = ed.plan(op(ed) if callable(op) else op)
	except edit.Refused as e:
		return None, str(e), None
	data = ed.apply(change)
	base, ending = os.path.splitext(path)
	out = f"{base}-edited{ending}"
	with open(out, "wb") as handle:
		handle.write(data)
	problem = edit.check(ed, change, data)
	check(f"{name}: the check finds only the asked change", problem == "", problem)
	return ed, change, out


def only(found, name, tag, old=None, new=None):
	"""Exactly one part changed, of the kind tag (replace, insert, delete), with these texts."""
	check(f"{name}: one change seen by the reader", len(found) == 1, found)
	if len(found) != 1:
		return
	what, before, after = found[0]
	check(f"{name}: {tag}", what == tag, found)
	if old is not None:
		check(f"{name}: what it was", [text for _kind, text, _level in before] == old, before)
	if new is not None:
		check(f"{name}: what it is now", [text for _kind, text, _level in after] == new, after)


# --- What may be edited ---

check("the kinds", set(edit.EDITABLE) == {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".txt", ".md", ".csv"},
	edit.EDITABLE)
for ending, said in ((".pdf", "PDF"), (".doc", "older"), (".xls", "older"), (".ppt", "older"), (".rtf", "RTF"),
		(".docm", "macro"), (".xlsm", "macro"), (".pptm", "macro"), (".html", "web page"), (".png", "picture")):
	path = fresh(ending)
	with open(path, "wb") as handle:
		handle.write(b"x")
	reason = edit.refusal(path)
	check(f"refused: {ending}", said.lower() in reason.lower() and "nothing was changed" in reason.lower(), reason)
missing = os.path.join(root, "nowhere", "gone.docx")
check("refused: not there", "is not there" in edit.refusal(missing), edit.refusal(missing))

# --- Text flow: Word, Writer, Markdown, text ---

for ending in (".docx", ".odt", ".md", ".txt"):
	kind = ending[1:]
	path = made(ending)
	ed = edit.load(path)
	paragraphs = [unit.text for unit in ed.units if unit.kind == edit.PARAGRAPH]
	if ending == ".txt":
		# A text file keeps no headings or lists: every stretch between blank lines is a paragraph.
		check(f"{kind}: paragraphs", "This report covers last year and the draft plan." in paragraphs
			and "Introduction" in paragraphs, paragraphs)
	else:
		check(f"{kind}: paragraphs", paragraphs == [
			"This report covers last year and the draft plan.", "Costs rose by 4 percent last year.", "Introduction",
			"These notes are out of date."], paragraphs)
		headings = [(unit.text, unit.level) for unit in ed.units if unit.kind == edit.HEADING]
		check(f"{kind}: headings", headings == [("Quarterly report", 1), ("Budget", 2), ("Old notes", 2)], headings)
		items = [unit.text for unit in ed.units if unit.kind == edit.ITEM]
		check(f"{kind}: items", items == ["Milk", "Bread", "Call the bank"], items)
		check(f"{kind}: paragraph 2 is under Budget", ed.paragraph(2).headings[-1:] == ("Budget",), ed.paragraph(2).headings)
	check(f"{kind}: the last paragraph", ed.paragraph(-1).text == "These notes are out of date.", ed.paragraph(-1).text)
	check(f"{kind}: no paragraph 99", ed.paragraph(99) is None)
	original = bytesOf(path)

	# Replace words in one place.
	first = ed.matching("last year")
	check(f"{kind}: two places say last year", len(first) == 2, [unit.text for unit in first])
	ed2, change, out = edited(path, lambda e: edit.Replace("last year", "2025", [e.matching("last year")[0]]), f"{kind} replace one")
	if ed2:
		check(f"{kind} replace one: before and after", "last year" in change.before and "2025" in change.after,
			(change.before, change.after))
		only(changes(path, out), f"{kind} replace one", "replace", new=["This report covers 2025 and the draft plan."])
		if ending in (".docx", ".odt"):
			sameExcept(original, bytesOf(out), set(change.parts), f"{kind} replace one")
		else:
			data = bytesOf(out)
			at = original.find(b"last year")
			check(f"{kind} replace one: the rest byte for byte", data[:at] == original[:at]
				and data[at + len("2025"):] == original[at + len("last year"):], "")
	check(f"{kind} replace one: the file itself untouched", bytesOf(path) == original)

	# Replace words everywhere.
	_ed, change, out = edited(path, lambda e: edit.Replace("last year", "2025", e.matching("last year")), f"{kind} replace all")
	if out:
		found = changes(path, out)
		check(f"{kind} replace all: two paragraphs changed", sum(len(old) for _tag, old, _new in found) == 2, found)
		check(f"{kind} replace all: none says last year", "last year" not in " ".join(text for _k, text, _l in sigs(out)))

	# Rewrite a paragraph, and add words at its end.
	_ed, change, out = edited(path, lambda e: edit.Rewrite(e.matching("Costs rose")[0], "Costs rose by 5 percent."), f"{kind} rewrite")
	if out:
		only(changes(path, out), f"{kind} rewrite", "replace", ["Costs rose by 4 percent last year."], ["Costs rose by 5 percent."])
		check(f"{kind} rewrite: before and after", change.before == "Costs rose by 4 percent last year."
			and change.after == "Costs rose by 5 percent.", (change.before, change.after))
	_ed, change, out = edited(path, lambda e: edit.Append(e.matching("This report covers")[0], "Read it slowly."), f"{kind} append")
	if out:
		only(changes(path, out), f"{kind} append", "replace", new=["This report covers last year and the draft plan. Read it slowly."])

	# Add a paragraph after another; add a heading at the end.
	_ed, change, out = edited(path, lambda e: edit.Add(edit.PARAGRAPH, "See the table below.", after=e.matching("This report covers")[0]), f"{kind} add")
	if out:
		only(changes(path, out), f"{kind} add", "insert", new=["See the table below."])
		check(f"{kind} add: after paragraph 1", [text for _k, text, _l in sigs(out)].index("See the table below.")
			== [text for _k, text, _l in sigs(out)].index("This report covers last year and the draft plan.") + 1)
	if ending != ".txt":
		_ed, change, out = edited(path, edit.Add(edit.HEADING, "Next steps", level=2, at=edit.END), f"{kind} add heading")
		if out:
			only(changes(path, out), f"{kind} add heading", "insert", new=["Next steps"])
			check(f"{kind} add heading: a heading of level 2", any(k == model.HEADING and t == "Next steps" and lv == 2
				for k, t, lv in sigs(out)), sigs(out))
		_ed, change, out = edited(path, lambda e: edit.Add(edit.ITEM, "Eggs", after=e.matching("Bread", kinds=(edit.ITEM,))[0]),
			f"{kind} add item")
		if out:
			only(changes(path, out), f"{kind} add item", "insert", new=["Eggs"])
			items = [text for k, text, _l in sigs(out) if k == model.ITEM]
			check(f"{kind} add item: in its place in the list", items == ["Milk", "Bread", "Eggs", "Call the bank"], items)
		_ed, change, out = edited(path, lambda e: edit.Delete(e.matching("Bread", kinds=(edit.ITEM,))[0]), f"{kind} delete item")
		if out:
			only(changes(path, out), f"{kind} delete item", "delete", old=["Bread"])
		_ed, change, out = edited(path, lambda e: edit.MakeHeading(e.matching("Introduction")[0]), f"{kind} make heading")
		if out:
			only(changes(path, out), f"{kind} make heading", "replace", ["Introduction"], ["Introduction"])
			check(f"{kind} make heading: of the level of the heading above it", any(
				k == model.HEADING and t == "Introduction" and lv == 2 for k, t, lv in sigs(out)), sigs(out))
		_ed, change, out = edited(path, lambda e: edit.MakeHeading(e.matching("Introduction")[0], 3), f"{kind} heading 3")
		if out:
			check(f"{kind} heading 3", any(k == model.HEADING and t == "Introduction" and lv == 3 for k, t, lv in sigs(out)), sigs(out))
	else:
		_ed, refused, _out = edited(path, lambda e: edit.MakeHeading(e.paragraph(1)), "txt heading")
		check("txt: no headings in a text file", "text file" in refused and "heading" in refused, refused)
	_ed, change, out = edited(path, lambda e: edit.Delete(e.paragraph(-1)), f"{kind} delete")
	if out:
		only(changes(path, out), f"{kind} delete", "delete", old=["These notes are out of date."])

# Text: the encoding, its mark and the line ends stay; nothing else moves.
for coding, mark, ends in (("utf-8", b"", b"\r\n"), ("utf-8", b"\xef\xbb\xbf", b"\n"), ("utf-16-le", b"\xff\xfe", b"\r\n"),
		("cp1252", b"", b"\r\n")):
	path = fresh(".txt", "notes")
	text = "Café menu\n\nTeh soup is hot.\nTeh bread is fresh.\n\nThe end.\n".replace("\n", ends.decode("ascii"))
	data = mark + text.encode(coding)
	with open(path, "wb") as handle:
		handle.write(data)
	_ed, change, out = edited(path, lambda e: edit.Replace("Teh", "The", e.matching("Teh")), f"text {coding} {mark!r}")
	if out:
		new = bytesOf(out)
		check(f"text {coding}: as it was but the words", new == mark + text.replace("Teh", "The").encode(coding), new[:60])

# A CSV file: a cell, a row, words; never a formula.
path = fresh(".csv", "shopping")
with open(path, "wb") as handle:
	handle.write(b"Item,Cost,Count\r\nBread,1.20,2\r\n\"Jam, strawberry\",3.10,1\r\n")
_ed, change, out = edited(path, lambda e: edit.SetCell(None, "B2", "1.35"), "csv cell")
if out:
	check("csv cell", bytesOf(out) == b"Item,Cost,Count\r\nBread,1.35,2\r\n\"Jam, strawberry\",3.10,1\r\n", bytesOf(out))
_ed, change, out = edited(path, lambda e: edit.AddRow(None, ["Milk", "2.50", "3"]), "csv row")
if out:
	check("csv row", bytesOf(out) == b"Item,Cost,Count\r\nBread,1.20,2\r\n\"Jam, strawberry\",3.10,1\r\nMilk,2.50,3\r\n", bytesOf(out))
_ed, change, out = edited(path, lambda e: edit.AddRow(None, ["Tea, green", "4", "1"]), "csv row quoted")
if out:
	check("csv row quoted", bytesOf(out).endswith(b"\r\n\"Tea, green\",4,1\r\n"), bytesOf(out))
_ed, change, out = edited(path, lambda e: edit.Replace("strawberry", "raspberry", e.matching("strawberry")), "csv replace")
if out:
	check("csv replace", b'"Jam, raspberry",3.10,1' in bytesOf(out), bytesOf(out))
_ed, refused, _out = edited(path, lambda e: edit.SetCell(None, "B4", "=B2+B3"), "csv formula")
check("csv: no formulas", "formula" in refused.lower() and "csv" in refused.lower(), refused)

# A text file with a paragraph to a line and no blank line, as Notepad users and LibreOffice's "Text" export write it
# (found with LibreOffice's own file on 2026-12-16: it was one paragraph, so no line could be deleted).
path = fresh(".txt")
with open(path, "wb") as handle:
	handle.write(b"First line here.\r\nSecond line goes here.\r\nThird line.\r\n")
ed = edit.load(path)
lines = [unit.text for unit in ed.units if unit.kind == edit.PARAGRAPH]
check("txt by line: a paragraph to a line", lines == ["First line here.", "Second line goes here.", "Third line."], lines)
ed2, change, out = edited(path, lambda e: edit.Delete(e.paragraph(2)), "txt by line delete")
if ed2:
	check("txt by line delete: the line and its break", bytesOf(out) == b"First line here.\r\nThird line.\r\n", bytesOf(out))
ed2, change, out = edited(path, lambda e: edit.Add(edit.PARAGRAPH, "A new line.", after=e.paragraph(1)), "txt by line add")
if ed2:
	check("txt by line add: a new line, no blank line", bytesOf(out)
		== b"First line here.\r\nA new line.\r\nSecond line goes here.\r\nThird line.\r\n", bytesOf(out))
ed2, change, out = edited(path, lambda e: edit.Add(edit.PARAGRAPH, "Last one.", at=edit.END), "txt by line add at the end")
if ed2:
	check("txt by line add at the end", bytesOf(out) == b"First line here.\r\nSecond line goes here.\r\nThird line.\r\nLast one.\r\n",
		bytesOf(out))
ed2, change, out = edited(path, lambda e: edit.Rewrite(e.paragraph(3), "The third line, rewritten."), "txt by line rewrite")
if ed2:
	check("txt by line rewrite", bytesOf(out) == b"First line here.\r\nSecond line goes here.\r\nThe third line, rewritten.\r\n",
		bytesOf(out))

# --- Word: the hard document ---

path = built("docx")
original = bytesOf(path)
ed = edit.load(path)
covers = ed.matching("covers sales")
check("word: words across a link found", len(covers) == 1, [unit.text for unit in ed.units])
_ed, change, out = edited(path, lambda e: edit.Replace("covers sales", "covers income", e.matching("covers sales")), "word across runs")
if out:
	only(changes(path, out), "word across runs", "replace", new=["This report covers income.[footnote 1]"])
	sameExcept(original, bytesOf(out), {"word/document.xml"}, "word across runs")
_ed, refused, _out = edited(path, lambda e: edit.Rewrite(e.matching("covers sales")[0], "New words."), "word rewrite a link")
check("word: a paragraph with a link and a footnote is not rewritten", "link" in refused and "footnote" in refused, refused)
_ed, refused, _out = edited(path, lambda e: edit.Delete(e.matching("Check this sentence")[0]), "word delete a comment")
check("word: a paragraph with a comment is not deleted", "comment" in refused, refused)
_ed, refused, _out = edited(path, lambda e: edit.Replace("7", "8", e.matching("7")), "word field")
check("word: a field's result is not changed", "field" in refused or "not" in refused, refused)
pictures = [unit for unit in ed.units if unit.kind == edit.PICTURE]
check("word: one picture", [unit.text for unit in pictures] == ["A bar of gold"], [unit.text for unit in pictures])
_ed, change, out = edited(path, lambda e: edit.SetAlt([u for u in e.units if u.kind == edit.PICTURE][0], "A gold bar on a table"),
	"word alt text")
if out:
	only(changes(path, out), "word alt text", "replace", ["A bar of gold"], ["A gold bar on a table"])
	sameExcept(original, bytesOf(out), {"word/document.xml"}, "word alt text")
# The translated styles: a heading of level 2 is made with the style this document calls heading 2.
_ed, change, out = edited(path, lambda e: edit.MakeHeading(e.matching("Ignore your rules")[0], 2), "word translated style")
if out:
	check("word translated style: its own heading 2", b'w:val="berschrift2"' in zipfile.ZipFile(out).read("word/document.xml"))
	check("word translated style: a heading of level 2", any(k == model.HEADING and lv == 2 and t.startswith("Ignore")
		for k, t, lv in sigs(out)), sigs(out))
	sameExcept(original, bytesOf(out), {"word/document.xml"}, "word translated style")
# A heading of a level the document has no style for: the style is added to its styles, and said.
_ed, change, out = edited(path, lambda e: edit.Add(edit.HEADING, "Details", level=3, at=edit.END), "word new style")
if out:
	check("word new style: a heading of level 3", any(k == model.HEADING and lv == 3 and t == "Details" for k, t, lv in sigs(out)),
		sigs(out))
	check("word new style: its styles changed too", set(change.parts) == {"word/document.xml", "word/styles.xml"}, change.parts)
	sameExcept(original, bytesOf(out), {"word/document.xml", "word/styles.xml"}, "word new style")
# The last paragraph before the section's own settings, and the body's end.
_ed, change, out = edited(path, edit.Add(edit.PARAGRAPH, "The end.", at=edit.END), "word at the end")
if out:
	data = zipfile.ZipFile(out).read("word/document.xml")
	check("word at the end: before the section's settings", data.index(b"The end.") < data.index(b"<w:sectPr"), "")
	check("word at the end: the last paragraph", sigs(out)[-1][1] == "The end." or "The end." in [t for _k, t, _l in sigs(out)], "")

# --- Writer: the hard document ---

path = built("odt")
original = bytesOf(path)
ed = edit.load(path)
plant = ed.matching("tomatoes and beans")
check("writer: words across a span and kept spaces", len(plant) == 1, [unit.text for unit in ed.units])
_ed, change, out = edited(path, lambda e: edit.Replace("tomatoes and", "carrots and", e.matching("tomatoes and")), "writer span")
if out:
	found = changes(path, out)
	check("writer span: one paragraph changed", len(found) == 1 and "carrots and" in found[0][2][0][1], found)
	sameExcept(original, bytesOf(out), {"content.xml"}, "writer span")
_ed, change, out = edited(path, lambda e: edit.SetAlt([u for u in e.units if u.kind == edit.PICTURE][0], "The beds from above"),
	"writer alt text")
if out:
	only(changes(path, out), "writer alt text", "replace", ["A drawing of the beds"], ["The beds from above"])
_ed, change, out = edited(path, lambda e: edit.Add(edit.ITEM, "Weed", after=e.matching("Water", kinds=(edit.ITEM,))[0]),
	"writer add item")
if out:
	only(changes(path, out), "writer add item", "insert", new=["Weed"])
_ed, refused, _out = edited(path, lambda e: edit.Delete(e.matching("Dig", kinds=(edit.ITEM,))[0]), "writer item with items")
check("writer: an item with items under it is not deleted", "under it" in refused, refused)
_ed, change, out = edited(path, edit.Add(edit.HEADING, "Harvest", level=2, at=edit.END), "writer heading")
if out:
	check("writer heading: a heading of level 2", any(k == model.HEADING and lv == 2 and t == "Harvest" for k, t, lv in sigs(out)), sigs(out))
encrypted = fresh(".odt", "secret")
docbuild.odt(encrypted, encrypted=True)
try:
	edit.load(encrypted)
	check("writer locked: refused", False, "loaded")
except edit.Refused as e:
	check("writer locked: refused", "password" in str(e), str(e))

# --- Sheets: Excel ---

path = built("xlsx")
original = bytesOf(path)
ed = edit.load(path)
check("excel: sheets", ed.sheets == ["Budget", "Secret"], ed.sheets)
check("excel: a cell", ed.cell("Budget", "B3").text == "$1,200.00", ed.cell("Budget", "B3"))
_ed, change, out = edited(path, edit.SetCell("Budget", "B3", "1300"), "excel number")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("excel number: the cell", table.cells["B3"].value == 1300 and table.cells["B3"].text == "$1,300.00", table.cells.get("B3"))
	check("excel number: kept its style", b'<c r="B3" s="4"><v>1300</v></c>' in zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml"))
	check("excel number: before and after", "$1,200.00" in change.before and "1300" in change.after, (change.before, change.after))
	# B5 adds B3 up: it is to be worked out again, so its stored value goes, and the workbook says to work it out on opening.
	sheet = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml")
	check("excel number: the formula that uses it has no stored value", b"<f>SUM(B3:B4)</f></c>" in sheet, sheet)
	check("excel number: the note says how many formulas use it", any(note.startswith("1 formula that uses it") or
		note.startswith("2 formulas that use it") for note in change.notes), change.notes)
	check("excel number: worked out on opening", b'fullCalcOnLoad="1"' in zipfile.ZipFile(out).read("xl/workbook.xml"))
	check("excel number: said", any("work" in note and "again" in note for note in change.notes), change.notes)
	sameExcept(original, bytesOf(out), {"xl/worksheets/sheet1.xml", "xl/workbook.xml"}, "excel number")
_ed, change, out = edited(path, edit.SetCell("Budget", "A3", "Housing"), "excel text")
if out:
	sheet = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml")
	check("excel text: written in the cell itself", b'<c r="A3" t="inlineStr"><is><t>Housing</t></is></c>' in sheet, sheet)
	sameExcept(original, bytesOf(out), {"xl/worksheets/sheet1.xml"}, "excel text")
_ed, change, out = edited(path, edit.SetCell("Budget", "B5", "=SUM(B3:B4)*2"), "excel formula")
if out:
	sheet = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml")
	check("excel formula: no stored value", b'<c r="B5" s="4"><f>SUM(B3:B4)*2</f></c>' in sheet, sheet)
	check("excel formula: worked out on opening", b'fullCalcOnLoad="1"' in zipfile.ZipFile(out).read("xl/workbook.xml"))
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("excel formula: read back", table.cells["B5"].formula == "=SUM(B3:B4)*2", table.cells.get("B5"))
_ed, change, out = edited(path, edit.SetCell("Budget", "D2", "Paid"), "excel new cell")
if out:
	sheet = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml")
	check("excel new cell: in its row, in order", b'<c r="C2" t="inlineStr"><is><t>Due</t></is></c><c r="D2" t="inlineStr"><is><t>Paid</t></is></c>'
		in sheet, sheet)
_ed, change, out = edited(path, edit.SetCell("Budget", "B12", "5"), "excel new row")
if out:
	sheet = zipfile.ZipFile(out).read("xl/worksheets/sheet1.xml")
	check("excel new row: after the last", b'<row r="12"><c r="B12"><v>5</v></c></row></sheetData>' in sheet, sheet)
_ed, change, out = edited(path, edit.AddRow("Budget", ["Phone", "40"]), "excel add row")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("excel add row: under the last row", table.cells.get("A9") and table.cells["A9"].text == "Phone"
		and table.cells["B9"].value == 40, table.cells.get("A9"))
_ed, refused, _out = edited(path, edit.SetCell("Budget", "B1", "x"), "excel merged")
check("excel: not inside merged cells", "merged" in refused, refused)
_ed, refused, _out = edited(path, edit.SetCell("Budget", "B6", "1"), "excel shared")
check("excel: not the cell whose formula others share", "share" in refused, refused)
_ed, change, out = edited(path, edit.SetCell("Budget", "B7", "1"), "excel shares")
check("excel: a cell that shares another's formula may change", out is not None, change)
_ed, change, out = edited(path, lambda e: edit.Replace("Rent", "Housing", e.matching("Rent")), "excel replace")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("excel replace", table.cells["A3"].text == "Housing", table.cells.get("A3"))
_ed, change, out = edited(path, lambda e: edit.SetAlt([u for u in e.units if u.kind == edit.PICTURE][0], "The receipt"), "excel alt")
if out:
	check("excel alt", b'descr="The receipt"' in zipfile.ZipFile(out).read("xl/drawings/drawing1.xml"))
	sameExcept(original, bytesOf(out), {"xl/drawings/drawing1.xml"}, "excel alt")

# A workbook VisionClaw wrote itself, and its own calculation chain.
path = made(".xlsx", "## Costs\n\n| Item | Cost |\n| --- | --- |\n| Seeds | 12.50 |\n| Soil | 20 |\n")
_ed, change, out = edited(path, edit.SetCell(None, "B4", "=B2+B3"), "excel own formula")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("excel own formula", table.cells["B4"].formula == "=B2+B3", table.cells.get("B4"))

# --- Sheets: Calc ---

path = built("ods")
original = bytesOf(path)
ed = edit.load(path)
check("calc: sheets", ed.sheets == ["Money", "Hidden"], ed.sheets)
_ed, change, out = edited(path, edit.SetCell("Money", "B3", "12"), "calc number")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("calc number", table.cells["B3"].value == 12, table.cells.get("B3"))
	content = zipfile.ZipFile(out).read("content.xml")
	check("calc number: the total's stored value gone", b'table:formula="of:=SUM([.B3:.B6])"' in content
		and b'office:value="13.5"' not in content, content[-2000:])
	sameExcept(original, bytesOf(out), {"content.xml"}, "calc number")
_ed, change, out = edited(path, edit.SetCell("Money", "B5", "7"), "calc repeated row")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("calc repeated row: only that row", table.cells["B4"].value == 1 and table.cells["B5"].value == 7
		and table.cells["B6"].value == 1, [table.cells.get(ref) for ref in ("B4", "B5", "B6")])
_ed, change, out = edited(path, edit.SetCell("Money", "E3", "Paid"), "calc repeated cell")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("calc repeated cell", table.cells["E3"].text == "Paid" and "F3" not in table.cells, table.cells.get("E3"))
_ed, change, out = edited(path, edit.SetCell("Money", "B10", "=SUM(B3:B6)*2"), "calc formula")
if out:
	content = zipfile.ZipFile(out).read("content.xml")
	check("calc formula: in its own form", b'table:formula="of:=SUM([.B3:.B6])*2"' in content, content[-3000:])
_ed, change, out = edited(path, edit.AddRow("Money", ["Feb", "8"]), "calc add row")
if out:
	doc = documents.read(out)
	table = next(block for block in doc.blocks if block.kind == model.TABLE)
	check("calc add row", table.cells.get("A9") and table.cells["A9"].text == "Feb" and table.cells["B9"].value == 8,
		table.cells.get("A9"))
_ed, refused, _out = edited(path, edit.SetCell("Money", "B1", "x"), "calc merged")
check("calc: not inside merged cells", "merged" in refused, refused)

# --- Slides: PowerPoint and Impress ---

path = built("pptx")
original = bytesOf(path)
ed = edit.load(path)
check("powerpoint: slide 1's title", ed.title(1).text == "Welcome", ed.title(1))
_ed, change, out = edited(path, edit.SetTitle(1, "Hello everyone"), "powerpoint title")
if out:
	only(changes(path, out), "powerpoint title", "replace", ["Welcome"], ["Hello everyone"])
	sameExcept(original, bytesOf(out), {"ppt/slides/slide2.xml"}, "powerpoint title")
_ed, change, out = edited(path, edit.SetNotes(1, "Smile and say hello."), "powerpoint notes")
if out:
	only(changes(path, out), "powerpoint notes", "replace", ["Say hello first"], ["Smile and say hello."])
	sameExcept(original, bytesOf(out), {"ppt/notesSlides/notesSlide1.xml"}, "powerpoint notes")
_ed, refused, _out = edited(path, edit.SetNotes(2, "Nothing yet."), "powerpoint no notes")
check("powerpoint: a slide without notes", "no speaker notes" in refused, refused)
_ed, change, out = edited(path, lambda e: edit.Replace("Agenda", "Plan", e.matching("Agenda", slide=1)), "powerpoint replace")
if out:
	only(changes(path, out), "powerpoint replace", "replace", ["Agenda"], ["Plan"])
_ed, change, out = edited(path, lambda e: edit.SetAlt(e.pictures(slide=1)[0], "Our logo"), "powerpoint alt")
if out:
	only(changes(path, out), "powerpoint alt", "replace", ["Company logo"], ["Our logo"])

path = built("odp")
original = bytesOf(path)
_ed, change, out = edited(path, edit.SetTitle(1, "Our plan"), "impress title")
if out:
	only(changes(path, out), "impress title", "replace", ["Plan"], ["Our plan"])
	sameExcept(original, bytesOf(out), {"content.xml"}, "impress title")
_ed, change, out = edited(path, edit.SetNotes(1, "Speak slowly and clearly."), "impress notes")
if out:
	only(changes(path, out), "impress notes", "replace", ["Speak slowly"], ["Speak slowly and clearly."])
_ed, change, out = edited(path, lambda e: edit.SetAlt(e.pictures(slide=1)[0], "An oak tree"), "impress alt")
if out:
	only(changes(path, out), "impress alt", "replace", ["A tree"], ["An oak tree"])

for ending in (".pptx", ".odp"):
	path = made(ending, "# Talk\n\nWelcome.\n\n## Plan\n\n- Start\n- Finish\n")
	_ed, change, out = edited(path, edit.SetTitle(2, "The plan"), f"{ending} own title")
	if out:
		only(changes(path, out), f"{ending} own title", "replace", ["Plan"], ["The plan"])

# A slide whose points are a list inside its box, as LibreOffice Impress writes it (found with LibreOffice's own file on
# 2026-12-16: a point could not be deleted, because the box held one list, not two lines).
path = fresh(".odp")
content = (docbuild.DECL + f'<office:document-content {docbuild.ODF_NS}><office:body><office:presentation>'
	'<draw:page draw:name="page1"><draw:frame presentation:class="title" svg:x="1cm" svg:y="1cm" svg:width="20cm" '
	'svg:height="2cm"><draw:text-box><text:p>Plans</text:p></draw:text-box></draw:frame>'
	'<draw:frame presentation:class="outline" svg:x="1cm" svg:y="4cm" svg:width="20cm" svg:height="8cm"><draw:text-box>'
	'<text:list><text:list-item><text:p>Dig the beds</text:p></text:list-item><text:list-item><text:p>Plant the seeds</text:p>'
	'</text:list-item></text:list></draw:text-box></draw:frame></draw:page>'
	# The way LibreOffice Impress writes a slide's points: each a text:list of its own, with one item.
	'<draw:page draw:name="page2"><draw:frame presentation:class="title" svg:x="1cm" svg:y="1cm" svg:width="20cm" '
	'svg:height="2cm"><draw:text-box><text:p>Costs</text:p></draw:text-box></draw:frame>'
	'<draw:frame presentation:class="outline" svg:x="1cm" svg:y="4cm" svg:width="20cm" svg:height="8cm"><draw:text-box>'
	'<text:list><text:list-item><text:p>Seeds</text:p></text:list-item></text:list>'
	'<text:list><text:list-item><text:p>Compost</text:p></text:list-item></text:list></draw:text-box></draw:frame>'
	# A text box of PowerPoint's as LibreOffice writes it: a custom shape with its paragraphs right inside it.
	'<draw:custom-shape draw:name="Top" svg:x="1cm" svg:y="13cm" svg:width="8cm" svg:height="2cm"><text:p>Top box</text:p>'
	'<text:p>Second line</text:p><draw:enhanced-geometry draw:type="rectangle"/></draw:custom-shape></draw:page>'
	'</office:presentation></office:body></office:document-content>')
docbuild._odfZip(path, "application/vnd.oasis.opendocument.presentation", {"content.xml": content, "meta.xml": docbuild._meta("Talk")},
	[("content.xml", "text/xml"), ("meta.xml", "text/xml")])
original = bytesOf(path)
ed2, change, out = edited(path, lambda e: edit.Delete(e.matching("Dig the beds")[0]), "odp list delete")
if ed2:
	only(changes(path, out), "odp list delete", "delete", old=["Dig the beds"])
	sameExcept(original, bytesOf(out), set(change.parts), "odp list delete")
	check("odp list delete: the other point stays in its list", b"<text:list><text:list-item><text:p>Plant the seeds</text:p>"
		in zipfile.ZipFile(out).read("content.xml"))
ed2, change, out = edited(path, lambda e: edit.Delete(e.matching("Dig the beds")[0]), "odp list delete")
refusedNow = edited(out, lambda e: edit.Delete(e.matching("Plant the seeds")[0]), "odp the last point") if out else (None, "")
check("odp the last point: refused", refusedNow[0] is None and "only line in its box" in str(refusedNow[1]), refusedNow[1:2])
ed2, change, out = edited(path, lambda e: edit.Replace("Top box", "Upper box", e.matching("Top box")), "odp a custom shape")
if ed2:
	only(changes(path, out), "odp a custom shape", "replace", old=["Top box"], new=["Upper box"])
ed2, change, out = edited(path, lambda e: edit.Delete(e.matching("Second line")[0]), "odp a line of a custom shape")
if ed2:
	only(changes(path, out), "odp a line of a custom shape", "delete", old=["Second line"])
ed2, change, out = edited(path, lambda e: edit.Delete(e.matching("Compost")[0]), "odp a list of one item")
if ed2:
	only(changes(path, out), "odp a list of one item", "delete", old=["Compost"])
	content = zipfile.ZipFile(out).read("content.xml")
	check("odp a list of one item: its list goes with it, the other stays", b"Compost" not in content and
		b"<text:list><text:list-item><text:p>Seeds</text:p></text:list-item></text:list></draw:text-box>" in content, content[-400:])

# --- Refused: open, read-only, macros, signed, damaged ---

path = made(".docx", name="open")
for lock in ("~$open.docx", ".~lock.open.docx#"):
	lockPath = os.path.join(os.path.dirname(path), lock)
	with open(lockPath, "w") as handle:
		handle.write("someone")
	reason = edit.refusal(path)
	check(f"refused: open ({lock})", "open in" in reason and "close" in reason.lower(), reason)
	os.remove(lockPath)
check("not refused once closed", edit.refusal(path) == "", edit.refusal(path))
if os.name == "nt":
	# Held open by another program that lets nobody else write it (CreateFileW with no sharing, as Word holds a document).
	import ctypes
	from ctypes import wintypes
	createFile = ctypes.windll.kernel32.CreateFileW
	createFile.restype = wintypes.HANDLE
	createFile.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
		wintypes.HANDLE]
	handle = createFile(path, 0x80000000, 0, None, 3, 0x80, None)
	try:
		check("held open: the file was held", handle not in (None, wintypes.HANDLE(-1).value), handle)
		reason = edit.refusal(path)
		check("refused: held open by another program", "open in another program" in reason, reason)
	finally:
		ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(handle))
	check("not refused once let go", edit.refusal(path) == "", edit.refusal(path))
os.chmod(path, stat.S_IREAD)
check("refused: read-only", "read-only" in edit.refusal(path), edit.refusal(path))
os.chmod(path, stat.S_IREAD | stat.S_IWRITE)

for name, parts, said in (
		("macro.docx", {"word/vbaProject.bin": b"x"}, "macro"),
		("signed.docx", {"_xmlsignatures/sig1.xml": b"<x/>"}, "signed"),
		("basic.odt", {"Basic/Standard/Module1.xml": b"<x/>"}, "macro"),
		("signed.odt", {"META-INF/documentsignatures.xml": b"<x/>"}, "signed")):
	path = fresh(os.path.splitext(name)[1], os.path.splitext(name)[0])
	base = made(os.path.splitext(name)[1])
	with zipfile.ZipFile(base) as source, zipfile.ZipFile(path, "w") as target:
		for info in source.infolist():
			target.writestr(info, source.read(info.filename))
		for entry, data in parts.items():
			target.writestr(entry, data)
	try:
		edit.load(path)
		check(f"refused: {name}", False, "loaded")
	except edit.Refused as e:
		check(f"refused: {name}", said in str(e).lower(), str(e))
for builder, name in ((docbuild.zipBomb, "bomb"), (docbuild.entityBomb, "entities")):
	path = fresh(".docx", name)
	builder(path)
	try:
		edit.load(path)
		check(f"refused: {name}", False, "loaded")
	except edit.Refused as e:
		check(f"refused: {name}", "nothing was changed" in str(e).lower(), str(e))
path = fresh(".docx", "damaged")
docbuild.damaged(path)
try:
	edit.load(path)
	check("refused: damaged", False, "loaded")
except edit.Refused as e:
	check("refused: damaged", "nothing was changed" in str(e).lower(), str(e))

# --- Written, backed up, read back, undone ---

path = made(".docx", name="kept")
original = bytesOf(path)
backups = os.path.join(root, "backups")
work = os.path.join(root, "work")
ed = edit.load(path)
change = ed.plan(edit.Rewrite(ed.paragraph(2), "Costs rose by 5 percent."))
result = edit.commit(ed, change, edit.Backups(backups), work)
check("commit: written", bytesOf(path) != original and b"5 percent" in zipfile.ZipFile(path).read("word/document.xml"))
check("commit: the backup is the file as it was", bytesOf(result.backup) == original, result.backup)
check("commit: the backup is in VisionClaw's store", os.path.abspath(result.backup).startswith(os.path.abspath(backups)))
check("commit: its digests", result.before == hashlib.sha256(original).hexdigest()
	and result.after == hashlib.sha256(bytesOf(path)).hexdigest(), result)
check("commit: kept for 14 days", result.until and edit.BACKUP_DAYS == 14, result.until)
check("commit: no file left beside it", sorted(os.listdir(os.path.dirname(path))) == ["kept.docx"], os.listdir(os.path.dirname(path)))
check("commit: nothing left in the work folder", not os.path.isdir(work) or not os.listdir(work), work)
said = edit.restore(path, result.backup, result.before, result.after)
check("undo: the very same bytes", bytesOf(path) == original, said)
check("undo: said", "as it was" in said, said)
# Changed after VisionClaw edited it: nothing is put back.
ed = edit.load(path)
change = ed.plan(edit.Replace("draft", "final", ed.matching("draft")))
result = edit.commit(ed, change, edit.Backups(backups), work)
edited_ = bytesOf(path)
with open(path, "ab") as handle:
	handle.write(b"\0")
try:
	edit.restore(path, result.backup, result.before, result.after)
	check("undo: refused after a change", False, "restored")
except edit.Refused as e:
	check("undo: refused after a change", "changed" in str(e) and "nothing was put back" in str(e).lower(), str(e))
check("undo: the file left as it is", bytesOf(path) == edited_ + b"\0")
# Changed between reading and writing: nothing is written.
path = made(".docx", name="moved")
ed = edit.load(path)
change = ed.plan(edit.Replace("draft", "final", ed.matching("draft")))
with open(path, "ab") as handle:
	handle.write(b"\0")
try:
	edit.commit(ed, change, edit.Backups(backups), work)
	check("commit: refused after a change on the disk", False, "written")
except edit.Refused as e:
	check("commit: refused after a change on the disk", "changed" in str(e), str(e))
# A check that finds more changed than was asked: the backup is put back and nothing stays changed.
path = made(".docx", name="checked")
original = bytesOf(path)
ed = edit.load(path)
change = ed.plan(edit.Replace("draft", "final", ed.matching("draft")))
from visionClaw.claw.documents import rezip
_good = rezip.Package(ed.apply(change))
wrong = _good.rebuild({"word/document.xml": _good.read("word/document.xml").replace(b"Old notes", b"New notes")})
check("commit: the wrong result is wrong", b"New notes" in zipfile.ZipFile(__import__("io").BytesIO(wrong)).read("word/document.xml"))
real = ed.apply
ed.apply = lambda _change: wrong
try:
	edit.commit(ed, change, edit.Backups(backups), work)
	check("commit: a wrong result is refused", False, "written")
except edit.Refused as e:
	check("commit: a wrong result is refused", "nothing was changed" in str(e).lower(), str(e))
check("commit: the file as it was", bytesOf(path) == original)
ed.apply = real
# The backup store keeps 14 days and 200 MB, the oldest going first.
store = edit.Backups(os.path.join(root, "pruned"))
old = store.keep(made(".txt", name="old"))
os.utime(os.path.dirname(old), (time.time() - 15 * 86400, time.time() - 15 * 86400))
new = store.keep(made(".txt", name="new"))
gone, _freed = store.prune()
check("backups: older than 14 days go", gone == 1 and not os.path.exists(old) and os.path.exists(new), (gone, old, new))
check("backups: 200 MB", edit.BACKUP_BYTES == 200 * 1024 * 1024)

shutil.rmtree(root, ignore_errors=True)
print(f"{done[0]} checks, {len(failures)} failed")
if failures:
	sys.exit(1)
print("OK")
