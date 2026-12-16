# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The LibreOffice round trip of Phase 2a of docs/PLAN-chatbot.md: every file tests/docbuild.py builds is turned by the
LibreOffice on this computer into the other office format (Word and LibreOffice Writer both ways, Excel and Calc,
PowerPoint and Impress), into PDF, and into the old formats (.doc, .xls, .ppt, .rtf), and each result is read again
with VisionClaw's readers: what it says, its structure and its places must still be there. The old formats are read the
way VisionClaw reads them, through convert.Converter, whose folder must be gone afterwards.

Everything happens in a folder of the script's own in the temporary folder, with a LibreOffice profile of its own, and
that folder is deleted when the script ends. Nothing of the user's is opened, nothing is installed and nothing goes
online. It needs LibreOffice; without it, it says so and does nothing.

  python -u tests/live_documents.py
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: F401,E402
import docbuild  # noqa: E402
from visionClaw.claw import documents  # noqa: E402
from visionClaw.claw.documents import convert, markdown, model, passages  # noqa: E402

failures = []
done = []


def check(name, condition, detail=""):
	(done if condition else failures).append(name if condition else f"FAIL {name}: {str(detail)[:500]}")


office = convert.findOffice()
if not office:
	print("LibreOffice is not on this computer, so the round trip was not run.")
	sys.exit(0)
folder = tempfile.mkdtemp(prefix="vc-live-documents-")
atexit.register(shutil.rmtree, folder, True)
profile = os.path.join(folder, "profile")
work = os.path.join(folder, "work")
os.makedirs(work)
print(f"LibreOffice: {office}")


def soffice(source, target):
	"""The source file turned into the target kind by LibreOffice, in a folder of its own; its path, or ""."""
	out = os.path.join(folder, "out-" + os.path.basename(source).replace(".", "-") + "-" + target.split(":")[0])
	os.makedirs(out, exist_ok=True)
	started = time.monotonic()
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	print(f"  {os.path.basename(source)} to {target}: {time.monotonic() - started:.1f} s, exit {result.returncode}, "
		f"{[os.path.basename(path) for path in made]}")
	return made[0] if made else ""


def heard(doc):
	return markdown.toMarkdown(doc)


def texts(doc, kind):
	return [block.text for block in doc.blocks if block.kind == kind]


def sheetCells(doc, name):
	block = next((block for block in doc.blocks if block.kind == model.TABLE and block.address.sheet == name), None)
	return block.cells if block is not None else {}


try:
	built = docbuild.every(os.path.join(folder, "built"))

	# Word to LibreOffice Writer and back.
	odt = soffice(built["docx"], "odt")
	doc = documents.read(odt)
	page = heard(doc)
	check("docx to odt: headings", [heading for heading in ("Introduction", "Numbers") if heading in texts(doc, model.HEADING)]
		== ["Introduction", "Numbers"], texts(doc, model.HEADING))
	check("docx to odt: lists", ["First point", "Sub point", "Second point", "A bullet"] == texts(doc, model.ITEM)[:4],
		texts(doc, model.ITEM))
	check("docx to odt: table", "| North | 120 |" in page, page)
	check("docx to odt: footnote, comment, picture", "Figures are in dollars." in page and "Is this right?" in page
		and "A bar of gold" in page, page)
	check("docx to odt: tracked deletion and hidden text stay out, and said", "secret hidden" not in page and "removed" not in page
		and len(doc.warnings) == 2, (doc.warnings, page))
	back = soffice(odt, "docx")
	doc = documents.read(back)
	page = heard(doc)
	check("odt to docx: headings by their styles", "Introduction" in texts(doc, model.HEADING), texts(doc, model.HEADING))
	check("odt to docx: text and list", "This report covers sales" in page and "First point" in page, page)
	doc = documents.read(soffice(built["odt"], "docx"))
	page = heard(doc)
	check("odt to docx: LibreOffice's own document", "Garden plan" in texts(doc, model.HEADING) and "| Seeds | 5 |" in page
		and "In May." in page, page)

	# Excel to LibreOffice Calc and back.
	ods = soffice(built["xlsx"], "ods")
	doc = documents.read(ods)
	cells = sheetCells(doc, "Budget")
	check("xlsx to ods: values as shown", cells.get("B3") is not None and "1,200.00" in cells["B3"].text, cells.get("B3"))
	check("xlsx to ods: formula in Excel's form", cells.get("B5") is not None and cells["B5"].formula == "=SUM(B3:B4)", cells.get("B5"))
	check("xlsx to ods: dates", cells.get("C3") is not None and cells["C3"].kind == "date", cells.get("C3"))
	check("xlsx to ods: hidden sheet and merged title", any(name == "Secret" and hidden for name, hidden, _rows, _what in doc.info["sheets"])
		and "A1:C1" in (next(block for block in doc.blocks if block.kind == model.TABLE and block.address.sheet == "Budget").get("merges") or []),
		doc.info)
	pieces = passages.passages(doc)
	check("xlsx to ods: passage past the merged title", "Row 2: the headings Item (A2); Amount (B2)" in pieces[0].text, pieces[0].text)
	doc = documents.read(soffice(ods, "xlsx"))
	cells = sheetCells(doc, "Budget")
	check("ods to xlsx: formula and value", cells.get("B5") is not None and cells["B5"].formula == "=SUM(B3:B4)"
		and "1,550.50" in cells["B5"].text, cells.get("B5"))
	check("ods to xlsx: date", cells.get("C3") is not None and cells["C3"].kind == "date", cells.get("C3"))
	doc = documents.read(soffice(built["ods"], "xlsx"))
	cells = sheetCells(doc, "Money")
	check("ods to xlsx: LibreOffice's own sheet, repeats and formula", [cells[f"A{row}"].text for row in (4, 5, 6) if f"A{row}" in cells]
		== ["Same"] * 3 and cells.get("A8") is not None and cells["A8"].formula == "=SUM(B3:B6)", sorted(cells))

	# PowerPoint to LibreOffice Impress and back.
	odp = soffice(built["pptx"], "odp")
	doc = documents.read(odp)
	check("pptx to odp: slides in order", [title for _number, title, _hidden in doc.info["slides"]] == ["Welcome", "Results"], doc.info)
	check("pptx to odp: hidden slide", doc.info["slides"][1][2], doc.info)
	page = heard(doc)
	check("pptx to odp: notes and table", "Say hello first" in page and "| Blue | 7 |" in page, page)
	first = [block.text for block in doc.blocks if block.address.slide == 1][:4]
	check("pptx to odp: reading order", first == ["Welcome", "Top box", "Left box", "Right box"], first)
	doc = documents.read(soffice(odp, "pptx"))
	check("odp to pptx: slides", [title for _number, title, _hidden in doc.info["slides"]] == ["Welcome", "Results"], doc.info)

	# To PDF.
	doc = documents.read(soffice(built["docx"], "pdf"))
	page = heard(doc)
	check("docx to pdf: text and pages", "This report covers sales" in page and doc.info["pages"] >= 1 and "# Page 1" in page, page)
	pieces = passages.passages(doc)
	check("docx to pdf: every passage on one page", all(piece.address.page for piece in pieces), [piece.address.page for piece in pieces])
	doc = documents.read(soffice(built["xlsx"], "pdf"))
	check("xlsx to pdf: the sheet's values", "Rent" in heard(doc), heard(doc))

	# The old formats, read as VisionClaw reads them: through the Converter, whose folder goes afterwards.
	converter = convert.Converter(work, convert.subprocessRunner, office=office)
	for source, target, what in ((built["docx"], "doc", "Introduction"), (built["docx"], "rtf", "Introduction"),
			(built["xlsx"], "xls", "Quarterly budget"), (built["pptx"], "ppt", "Welcome")):
		old = soffice(source, target)
		started = time.monotonic()
		doc = documents.read(old, converter=converter)
		page = heard(doc)
		print(f"  read {os.path.basename(old)} through the Converter: {time.monotonic() - started:.1f} s")
		check(f"{target} read through LibreOffice", what in page and any("old format" in line for line in doc.warnings), page[:600])
		check(f"{target}: the Converter's folder is gone", os.listdir(work) == [], os.listdir(work))
	pieces = passages.passages(documents.read(soffice(built["xlsx"], "xls"), converter=converter))
	check("xls passages name cells", any("Amount (B3)" in piece.text for piece in pieces), [piece.text[:120] for piece in pieces])
finally:
	shutil.rmtree(folder, ignore_errors=True)

print(f"{len(done)} checks passed.")
if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
