# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The LibreOffice check of Phase 7b of docs/PLAN-chatbot.md: documents that are there, edited by VisionClaw
(claw/documents/edit.py). The script makes its own files (claw/documents/write.py and tests/docbuild.py), has the
LibreOffice on this computer write them out as every kind VisionClaw edits (Word from Writer and Writer from Word, Excel
from Calc and Calc from Excel, PowerPoint from Impress and Impress from PowerPoint, a text file, a CSV file), so that
what is edited is what an office program wrote, and then, for each kind and each operation of the fixed list, on a copy:
- the change is planned, made with edit.commit (a backup first, written whole, read back and checked);
- every zip entry but the changed ones is compared with the original record by record, packed as it was;
- VisionClaw's reader shows the asked change, and the old words gone where they were to go;
- LibreOffice opens the edited file and writes it out as PDF and in its partner format; that copy is read back and must
  show the change too; for a spreadsheet, LibreOffice writes the first sheet as CSV, and a formula that uses a changed
  cell must show the new value (the stored value was taken out and the program asked to work it out again);
- edit.restore puts the very same bytes back.
Every difference is printed whole. With --keep FOLDER (a folder that must not be there yet) each kind is also left there
twice, as LibreOffice wrote it ("before") and with several changes made one after another ("after"), for a person to open
by hand in LibreOffice and in Word. Everything else happens in a folder of the script's own in the temporary folder, with
a LibreOffice profile of its own, deleted at the end. Nothing of the user's is opened, nothing is installed, nothing goes
online, and no model is run. Without LibreOffice it says so and does nothing.

	python -u tests/live_docedit.py [--keep FOLDER]
"""
import atexit
import csv
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: F401,E402
import docbuild  # noqa: E402
from visionClaw.claw import documents  # noqa: E402
from visionClaw.claw.documents import convert, edit, model, write  # noqa: E402

TEXT = """# Quarterly report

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

SLIDES = """# Garden talk

## Plans

- Dig the beds
- Plant the seeds last year

## Costs

Seeds cost 12 dollars last year.
"""

TABLE = """## Costs

| Item | Cost |
| --- | --- |
| Seeds | 12.50 |
| Soil | 20 |
| Food | 7 |
"""

failures = []


def check(name, condition, detail=""):
	print(("ok   " if condition else "FAIL ") + name + ("" if condition else f": {detail}"))
	if not condition:
		failures.append(name)


keep = ""
if "--keep" in sys.argv:
	keep = os.path.abspath(sys.argv[sys.argv.index("--keep") + 1])
	if os.path.exists(keep):
		print(f"{keep} is there already; give a folder that is not.")
		sys.exit(2)
office = convert.findOffice()
if not office:
	print("LibreOffice is not on this computer, so the check was not run.")
	sys.exit(0)
folder = tempfile.mkdtemp(prefix="vc-live-docedit-")
atexit.register(shutil.rmtree, folder, True)
profile = os.path.join(folder, "profile")
work = os.path.join(folder, "work")
os.makedirs(work)
backups = edit.Backups(os.path.join(folder, "backups"))
print(f"LibreOffice: {office}")
count = [0]


def soffice(source, target, infilter=None):
	"""The source opened by LibreOffice and written out as target, in a folder of its own: (its path or "", exit code)."""
	count[0] += 1
	out = os.path.join(folder, f"out{count[0]}")
	os.makedirs(out)
	started = time.monotonic()
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck"] + ([f"--infilter={infilter}"] if infilter else [])
		+ ["--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	print(f"  LibreOffice: {os.path.basename(source)} to {target}: {time.monotonic() - started:.1f} s, exit {result.returncode}")
	return (made[0] if made else ""), result.returncode


def bytesOf(path):
	with open(path, "rb") as handle:
		return handle.read()


def records(data):
	"""Every entry of a zip as it is packed: {name: (its local record, its central record without the offset)}."""
	found = {}
	with zipfile.ZipFile(io.BytesIO(data)) as archive:
		infos = sorted(archive.infolist(), key=lambda info: info.header_offset)
		starts = [info.header_offset for info in infos] + [archive.start_dir]
		for at, info in enumerate(infos):
			found[info.filename] = data[starts[at]:starts[at + 1]]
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


def allText(path):
	"""Every text the reader gives of a file: blocks, table cells, pictures' alternative text, notes."""
	doc = documents.read(path)
	texts = []
	for block in doc.blocks:
		texts.append(" ".join(block.text.split()))
		for row in block.rows or ():
			texts.extend(" ".join(str(cell).split()) for cell in row)
		for key in ("alt", "notes", "title", "description"):
			value = block.get(key) if hasattr(block, "get") else None
			if value:
				texts.append(" ".join(str(value).split()))
	return texts


def has(texts, words):
	return any(words.lower() in text.lower() for text in texts)


def firstSheetCsv(path):
	"""The first sheet as LibreOffice works it out and writes it as CSV, in UTF-8: [[cell, ...], ...]."""
	out, code = soffice(path, "csv:Text - txt - csv (StarCalc):44,34,76")
	if not out:
		return None
	with open(out, encoding="utf-8-sig", newline="") as handle:
		return list(csv.reader(handle))


def cellOf(rows, ref):
	column = ord(ref[0].upper()) - ord("A")
	row = int(ref[1:]) - 1
	try:
		return rows[row][column]
	except (IndexError, TypeError):
		return None


def number(text):
	try:
		return float(str(text).replace("$", "").replace(",", "").replace("€", "").strip())
	except ValueError:
		return None


PARTNER = {".docx": ("odt", None), ".odt": ("docx:MS Word 2007 XML", None), ".txt": ("odt", None),
	".md": ("odt", None), ".pptx": ("odp", None), ".odp": ("pptx:Impress MS PowerPoint 2007 XML", None),
	".xlsx": ("ods", None), ".ods": ("xlsx:Calc MS Excel 2007 XML", None), ".csv": ("ods", None)}


def opened(path, wanted=(), gone=(), name=""):
	"""LibreOffice opens the edited file, writes it as PDF and in its partner format, and the partner shows the change."""
	pdf, code = soffice(path, "pdf")
	check(f"{name}: LibreOffice opens it and writes a PDF", bool(pdf) and code == 0 and os.path.getsize(pdf) > 500, (pdf, code))
	target, infilter = PARTNER[os.path.splitext(path)[1].lower()]
	other, code = soffice(path, target, infilter)
	check(f"{name}: LibreOffice writes it as {target.split(':')[0]}", bool(other) and code == 0, (other, code))
	if not other:
		return
	try:
		texts = allText(other)
	except Exception as e:
		check(f"{name}: what LibreOffice wrote reads back", False, e)
		return
	for words in wanted:
		check(f"{name}: LibreOffice's copy says {words!r}", has(texts, words), texts)
	for words in gone:
		check(f"{name}: LibreOffice's copy no longer says {words!r}", not has(texts, words), texts)


def edited(source, op, name, wanted=(), gone=(), libre=True, cells=None):
	"""One operation on a fresh copy of source: planned, committed, compared entry by entry, read back, opened by
	LibreOffice, undone. op(ed) gives the operation. cells: {ref: value} the first sheet must show once LibreOffice
	worked it out."""
	case = os.path.join(folder, f"case{len(os.listdir(folder))}")
	os.makedirs(case)
	path = os.path.join(case, os.path.basename(source))
	shutil.copyfile(source, path)
	original = bytesOf(path)
	try:
		ed = edit.load(path)
		change = ed.plan(op(ed))
		done = edit.commit(ed, change, backups, work)
	except edit.Refused as e:
		check(f"{name}: made", False, str(e))
		return None
	new = bytesOf(path)
	print(f"  {name}: {change.where}: before {change.before!r}, after {change.after!r}" + (
		f"; notes {change.notes}" if change.notes else ""))
	if zipfile.is_zipfile(io.BytesIO(original)):
		before, after = records(original), records(new)
		check(f"{name}: the same entries in the same order", list(before) == list(after), (list(before), list(after)))
		differ = [entry for entry in before if before[entry] != after.get(entry)]
		check(f"{name}: only the changed parts differ", set(differ) <= set(change.parts), (differ, change.parts))
	texts = allText(path)
	for words in wanted:
		check(f"{name}: it says {words!r}", has(texts, words), texts)
	for words in gone:
		check(f"{name}: it no longer says {words!r}", not has(texts, words), texts)
	check(f"{name}: the backup is the file as it was", bytesOf(done.backup) == original)
	if libre:
		opened(path, wanted, gone, name)
	if cells:
		rows = firstSheetCsv(path)
		check(f"{name}: LibreOffice works the sheet out", rows is not None, rows)
		for ref, value in (cells or {}).items():
			got = cellOf(rows or [], ref)
			check(f"{name}: LibreOffice shows {ref} as {value}", number(got) == value if isinstance(value, (int, float))
				else got == value, got)
	said = edit.restore(path, done.backup, done.before, done.after)
	check(f"{name}: undone, the very same bytes", bytesOf(path) == original, said)
	return path


def refused(source, op, name, words):
	path = os.path.join(folder, f"refused{len(os.listdir(folder))}" + os.path.splitext(source)[1])
	shutil.copyfile(source, path)
	try:
		ed = edit.load(path)
		ed.plan(op(ed))
		check(f"{name}: refused", False, "it was planned")
	except edit.Refused as e:
		check(f"{name}: refused", words.lower() in str(e).lower(), str(e))


def unitSaying(ed, words, kinds=None):
	found = ed.matching(words, kinds=kinds)
	if not found:
		raise edit.Refused(f"nothing says {words!r}: {[unit.text for unit in ed.units]}")
	return found[0]


# --- The files, as LibreOffice writes them ---

made = os.path.join(folder, "made")
os.makedirs(made)


def build(ending, text, name):
	path = os.path.join(made, name + ending)
	with open(path, "wb") as handle:
		handle.write(write.build(ending, write.fromMarkdown(text), title="Quarterly report").data)
	return path


def libre(source, target, name):
	"""source written by LibreOffice as target, renamed name."""
	out, code = soffice(source, target)
	if not out:
		print(f"LibreOffice did not write {target} from {os.path.basename(source)}.")
		failures.append(f"make {name}")
		return ""
	path = os.path.join(made, name)
	shutil.move(out, path)
	return path


sources = {}
sources[".docx"] = libre(build(".odt", TEXT, "text-from"), "docx:MS Word 2007 XML", "report.docx")
sources[".odt"] = libre(build(".docx", TEXT, "text-from"), "odt", "report.odt")
sources[".txt"] = libre(sources[".odt"], "txt:Text (encoded):UTF8", "report.txt") if sources[".odt"] else ""
sources[".md"] = build(".md", TEXT, "report")
sources[".pptx"] = libre(build(".odp", SLIDES, "slides-from"), "pptx:Impress MS PowerPoint 2007 XML", "talk.pptx")
sources[".odp"] = libre(build(".pptx", SLIDES, "slides-from"), "odp", "talk.odp")
budget = os.path.join(made, "budget-made.xlsx")
docbuild.xlsx(budget)
sources[".ods"] = libre(budget, "ods", "budget.ods")
money = os.path.join(made, "money-made.ods")
docbuild.ods(money)
sources[".xlsx"] = libre(money, "xlsx:Calc MS Excel 2007 XML", "money.xlsx")
sources[".csv"] = libre(build(".ods", TABLE, "table-from"), "csv:Text - txt - csv (StarCalc):44,34,76", "costs.csv")
pictured = {}
docxPicture = os.path.join(made, "pictured-made.docx")
docbuild.docx(docxPicture)
pictured[".odt"] = libre(docxPicture, "odt", "pictured.odt")
odtPicture = os.path.join(made, "pictured-made.odt")
docbuild.odt(odtPicture)
pictured[".docx"] = libre(odtPicture, "docx:MS Word 2007 XML", "pictured.docx")
pptxPicture = os.path.join(made, "deck-made.pptx")
docbuild.pptx(pptxPicture)
pictured[".odp"] = libre(pptxPicture, "odp", "deck.odp")
pictured[".pptx"] = libre(libre(pptxPicture, "odp", "deck-between.odp"), "pptx:Impress MS PowerPoint 2007 XML", "deck.pptx")

# --- Text flow: Word, Writer, Markdown, text ---

for ending in (".docx", ".odt", ".md", ".txt"):
	source = sources.get(ending)
	if not source:
		continue
	kind = ending[1:] + " (LibreOffice's)" if ending != ".md" else "md"
	print(f"\n== {kind}")
	ed = edit.load(source)
	print("  units:", [(unit.kind, unit.text) for unit in ed.units if unit.kind != edit.PICTURE])
	edited(source, lambda e: edit.Replace("last year", "2025", [e.matching("last year")[0]]), f"{kind}: replace one",
		["covers 2025 and the draft plan"], [])
	edited(source, lambda e: edit.Replace("last year", "2025", e.matching("last year")), f"{kind}: replace all",
		["covers 2025", "percent 2025"], ["last year"])
	edited(source, lambda e: edit.Rewrite(unitSaying(e, "Costs rose"), "Costs rose by 5 percent."), f"{kind}: rewrite",
		["Costs rose by 5 percent."], ["by 4 percent"])
	edited(source, lambda e: edit.Append(unitSaying(e, "This report covers"), "Read it slowly."), f"{kind}: append",
		["the draft plan. Read it slowly."], [])
	edited(source, lambda e: edit.Add(edit.PARAGRAPH, "Thank you for reading.", at=edit.END), f"{kind}: add at the end",
		["Thank you for reading."], [])
	edited(source, lambda e: edit.Delete(unitSaying(e, "out of date")), f"{kind}: delete a paragraph", [],
		["These notes are out of date."])
	if ending == ".txt":
		refused(source, lambda e: edit.MakeHeading(unitSaying(e, "Introduction"), 2), f"{kind}: no headings in a text file",
			"keeps no headings")
		continue
	edited(source, lambda e: edit.Add(edit.HEADING, "Next steps", 2, after=unitSaying(e, "This report covers")),
		f"{kind}: add a heading", ["Next steps"], [])
	edited(source, lambda e: edit.Add(edit.ITEM, "Eggs", after=unitSaying(e, "Bread", (edit.ITEM,))), f"{kind}: add an item",
		["Eggs"], [])
	edited(source, lambda e: edit.Delete(unitSaying(e, "Bread", (edit.ITEM,))), f"{kind}: delete an item", [], ["Bread"])
	edited(source, lambda e: edit.MakeHeading(unitSaying(e, "Introduction", (edit.PARAGRAPH,)), 2), f"{kind}: make a heading",
		["Introduction"], [])

for ending in (".docx", ".odt"):
	source = pictured.get(ending)
	if not source:
		continue
	kind = ending[1:] + " with a picture (LibreOffice's)"
	print(f"\n== {kind}")
	ed = edit.load(source)
	print("  pictures:", [(unit.where(), unit.text) for unit in ed.pictures()])
	if ed.pictures():
		edited(source, lambda e: edit.SetAlt(e.pictures()[0], "A small test picture"), f"{kind}: alternative text",
			["A small test picture"], [])
	else:
		check(f"{kind}: a picture to give alternative text", False, [unit.kind for unit in ed.units])

# --- Slides: PowerPoint and Impress ---

for ending in (".pptx", ".odp"):
	source = sources.get(ending)
	if not source:
		continue
	kind = ending[1:] + " (LibreOffice's)"
	print(f"\n== {kind}")
	ed = edit.load(source)
	print("  units:", [(unit.kind, unit.slide, unit.text) for unit in ed.units])
	edited(source, lambda e: edit.SetTitle(2, "Our plans"), f"{kind}: a slide's title", ["Our plans"], [])
	edited(source, lambda e: edit.Replace("last year", "in 2025", e.matching("last year")), f"{kind}: replace on slides",
		["Seeds cost 12 dollars in 2025."], ["last year"])
	edited(source, lambda e: edit.Rewrite(unitSaying(e, "Seeds cost"), "Seeds cost 15 dollars."), f"{kind}: rewrite a line",
		["Seeds cost 15 dollars."], ["12 dollars"])
	edited(source, lambda e: edit.Add(edit.ITEM, "Water them", after=unitSaying(e, "Dig the beds")), f"{kind}: add a line",
		["Water them"], [])
	edited(source, lambda e: edit.Delete(unitSaying(e, "Dig the beds")), f"{kind}: delete a line", [], ["Dig the beds"])
	if not ed.notes(2):
		# PowerPoint's own file may have no notes page for the slide, and then none is added; LibreOffice writes an empty
		# one for every slide, and then the notes are written into it.
		try:
			ed.plan(edit.SetNotes(2, "Speak slowly."))
			edited(source, lambda e: edit.SetNotes(2, "Speak slowly."), f"{kind}: notes into the empty notes page",
				["Speak slowly."], [])
		except edit.Refused as e:
			check(f"{kind}: no notes page added", "no speaker notes" in str(e).lower(), str(e))
for ending in (".pptx", ".odp"):
	source = pictured.get(ending)
	if not source:
		continue
	kind = ending[1:] + " with notes and a picture (LibreOffice's)"
	print(f"\n== {kind}")
	ed = edit.load(source)
	print("  units:", [(unit.kind, unit.slide, unit.text) for unit in ed.units])
	boxed = ed.matching("Top box")
	if boxed:
		edited(source, lambda e: edit.Replace("Top box", "Upper box", e.matching("Top box")), f"{kind}: replace in a text box",
			["Upper box"], ["Top box"])
	else:
		check(f"{kind}: the text box Top box", False, [unit.text for unit in ed.units])
	withNotes = [unit.slide for unit in ed.units if unit.kind == edit.NOTES]
	if withNotes:
		slide = withNotes[0]
		edited(source, lambda e: edit.SetNotes(slide, "Speak slowly here."), f"{kind}: speaker notes", ["Speak slowly here."], [])
	else:
		check(f"{kind}: a slide with speaker notes", False, "none")
	if ed.pictures():
		edited(source, lambda e: edit.SetAlt(e.pictures()[0], "A small test picture"), f"{kind}: alternative text",
			["A small test picture"], [])
	else:
		check(f"{kind}: a picture", False, "none")

# --- Spreadsheets: Calc and Excel, and CSV ---

source = sources.get(".ods")
if source:
	kind = "ods (LibreOffice's, from Excel)"
	print(f"\n== {kind}")
	rows = firstSheetCsv(source)
	print("  the first sheet as LibreOffice shows it:", rows[:9] if rows else rows)
	# LibreOffice keeps the cell's currency format ($1,300.00): the number is held against what it works out.
	edited(source, lambda e: edit.SetCell(None, "B3", "1300"), f"{kind}: a number the total uses", [], [],
		cells={"B3": 1300, "B5": 1650.5})
	edited(source, lambda e: edit.SetCell(None, "D3", "=B3+B4"), f"{kind}: a formula", [], [], cells={"D3": 1550.5})
	edited(source, lambda e: edit.SetCell(None, "A3", "Rent and rates"), f"{kind}: a text", ["Rent and rates"], [])
	edited(source, lambda e: edit.AddRow(None, ["Heating", "80"]), f"{kind}: a new row", ["Heating"], [])
	edited(source, lambda e: edit.Replace("Food", "Groceries", e.matching("Food", kinds=(edit.CELL,))), f"{kind}: replace in cells",
		["Groceries"], [])
source = sources.get(".xlsx")
if source:
	kind = "xlsx (LibreOffice's, from Calc)"
	print(f"\n== {kind}")
	rows = firstSheetCsv(source)
	print("  the first sheet as LibreOffice shows it:", rows[:9] if rows else rows)
	ed = edit.load(source)
	print("  cells:", [(unit.ref, unit.text) for unit in ed.units if unit.kind == edit.CELL][:30])
	total = next((unit.ref for unit in ed.units if unit.kind == edit.CELL and unit.text.strip() in ("13.5", "13.50")), "A8")
	edited(source, lambda e: edit.SetCell(None, "B3", "20"), f"{kind}: a number the total uses", [], [],
		cells={"B3": 20, total: 23})
	edited(source, lambda e: edit.SetCell(None, "D3", "=B3*2"), f"{kind}: a formula", [], [], cells={"D3": 21})
	edited(source, lambda e: edit.SetCell(None, "A3", "February"), f"{kind}: a text", ["February"], [])
	edited(source, lambda e: edit.AddRow(None, ["Mar", "4"]), f"{kind}: a new row", [], [])
source = sources.get(".csv")
if source:
	kind = "csv (LibreOffice's)"
	print(f"\n== {kind}")
	print("  as written:", bytesOf(source)[:200])
	edited(source, lambda e: edit.SetCell(None, "B2", "13.75"), f"{kind}: a value", ["13.75"], [])
	edited(source, lambda e: edit.AddRow(None, ["Pots", "9.99"]), f"{kind}: a new row", ["Pots"], [])
	edited(source, lambda e: edit.Replace("Soil", "Compost", e.matching("Soil")), f"{kind}: replace", ["Compost"], ["Soil"])
	refused(source, lambda e: edit.SetCell(None, "B5", "=B2+B3"), f"{kind}: no formulas", "keeps no formulas")

# --- For a person to open: each kind before, and after several changes one after another ---

if keep:
	os.makedirs(keep)
	plans = {
		".docx": (sources[".docx"], "Report"),
		".odt": (sources[".odt"], "Report"),
		".txt": (sources[".txt"], "Report"),
		".md": (sources[".md"], "Report"),
		".pptx": (pictured[".pptx"] or sources[".pptx"], "Talk"),
		".odp": (pictured[".odp"] or sources[".odp"], "Talk"),
		".xlsx": (sources[".xlsx"], "Money"),
		".ods": (sources[".ods"], "Budget"),
		".csv": (sources[".csv"], "Costs"),
	}
	steps = {
		".docx": [
			lambda e: edit.Replace("last year", "2025", e.matching("last year")),
			lambda e: edit.Rewrite(unitSaying(e, "Costs rose"), "Costs rose by 5 percent, less than we feared."),
			lambda e: edit.Add(edit.HEADING, "Next steps", 2, after=unitSaying(e, "This report covers")),
			lambda e: edit.Add(edit.ITEM, "Eggs", after=unitSaying(e, "Bread", (edit.ITEM,))),
			lambda e: edit.MakeHeading(unitSaying(e, "Introduction", (edit.PARAGRAPH,)), 2),
			lambda e: edit.Delete(unitSaying(e, "out of date")),
			lambda e: edit.Add(edit.PARAGRAPH, "Thank you for reading.", at=edit.END)],
		".pptx": [
			lambda e: edit.SetTitle(1, "Edited by VisionClaw"),
			lambda e: edit.Rewrite(unitSaying(e, "Details"), "All the details, rewritten by VisionClaw"),
			lambda e: edit.SetNotes([unit.slide for unit in e.units if unit.kind == edit.NOTES][0], "Speak slowly here."),
			lambda e: edit.SetAlt(e.pictures()[0], "A small test picture")],
		".xlsx": [
			lambda e: edit.SetCell(None, "B3", "20"),
			lambda e: edit.SetCell(None, "D3", "=B3*2"),
			lambda e: edit.SetCell(None, "A3", "February"),
			lambda e: edit.AddRow(None, ["Mar", "4"])],
		".ods": [
			lambda e: edit.SetCell(None, "B3", "1300"),
			lambda e: edit.SetCell(None, "D3", "=B3+B4"),
			lambda e: edit.Replace("Food", "Groceries", e.matching("Food", kinds=(edit.CELL,))),
			lambda e: edit.AddRow(None, ["Heating", "80"])],
		".csv": [
			lambda e: edit.SetCell(None, "B2", "13.75"),
			lambda e: edit.AddRow(None, ["Pots", "9.99"]),
			lambda e: edit.Replace("Soil", "Compost", e.matching("Soil"))],
	}
	steps[".odt"] = steps[".md"] = steps[".docx"]
	steps[".txt"] = [steps[".docx"][0], steps[".docx"][1], steps[".docx"][5], steps[".docx"][6]]
	steps[".odp"] = steps[".pptx"]
	for ending, (source, name) in plans.items():
		if not source:
			continue
		before = os.path.join(keep, f"{name} before{ending}")
		after = os.path.join(keep, f"{name} after{ending}")
		shutil.copyfile(source, before)
		shutil.copyfile(source, after)
		print(f"\n== kept: {os.path.basename(after)}")
		for at, step in enumerate(steps[ending]):
			try:
				ed = edit.load(after)
				change = ed.plan(step(ed))
				edit.commit(ed, change, backups, work)
				print(f"  {at + 1}. {change.where}: {change.before!r} became {change.after!r}")
			except edit.Refused as e:
				check(f"kept {name}{ending}: change {at + 1}", False, str(e))
		pdf, code = soffice(after, "pdf")
		check(f"kept {name}{ending}: LibreOffice opens it", bool(pdf) and code == 0, (pdf, code))
		if ending in (".xlsx", ".ods"):
			print("  LibreOffice works the first sheet out as:", firstSheetCsv(after)[:9])
	print(f"\nThe files are in {keep}.")

print(f"\n{len(failures)} failed" + (": " + "; ".join(failures) if failures else ""))
sys.exit(1 if failures else 0)
