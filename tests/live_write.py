# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The LibreOffice check of Phase 7a of docs/PLAN-chatbot.md: every kind of file VisionClaw makes
(claw/documents/write.py) is written from an answer the script holds, read back by VisionClaw's own readers, and then
opened by the LibreOffice on this computer, which writes it out again in the other office format (Word and LibreOffice
Writer both ways, Excel and Calc both ways, PowerPoint and Impress both ways; a text file, a Markdown file and a web page
to Writer; a CSV file to Calc) and as PDF. What LibreOffice wrote is read back by VisionClaw's readers too: where
LibreOffice understood the headings, the lists and the tables' header rows, they are still there. Every difference is
printed whole.

Everything happens in a folder of the script's own in the temporary folder, with a LibreOffice profile of its own, and that
folder is deleted when the script ends. With --keep FOLDER the ten files are also left in FOLDER, a folder that must not
be there yet, for a person to open by hand in LibreOffice and in Word. Nothing of the user's is opened, nothing is
installed, nothing goes online, and no model is run. Without LibreOffice it says so and does nothing.

  python -u tests/live_write.py [--keep FOLDER]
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
from visionClaw.claw import documents  # noqa: E402
from visionClaw.claw.documents import convert, model, write  # noqa: E402

ANSWER = """# Spring garden plan

This plan covers the beds, the seeds & the costs, from <the notes> of "last year". Café chairs go by the shed.

## Vegetables

- Tomatoes
  - Cherry tomatoes
  - Plum tomatoes
- Beans
- Lettuce

### What to do first

1. Dig the beds
2. Plant the seeds
   1. Water them
   2. Cover them at night
3. Wait two weeks

## Costs

| Item | Cost | Share |
| --- | --- | --- |
| Seeds | $12.50 | 10% |
| Soil | 1,200 | 85.5% |
| Tools | 42 | 4.5% |
| Labels | 007 | none |

> Water in the morning, never at noon.

## Notes

The shed key is under the blue pot.
"""

# Where LibreOffice writes each kind out again: (the target, how LibreOffice is asked for it, the filter it opens the file
# with, or None for its own choice). A web page is opened as a Writer document, with Writer's own HTML filter: opened as a
# web page (Writer/Web) and written as ODT, LibreOffice 26.8.3 writes the first heading as a paragraph of the style Heading 1
# (read on 2026-12-16; written as Word it is Heading1), which VisionClaw's ODT reader does not count as a heading.
PARTNERS = {
	".docx": (".odt", "odt", None), ".odt": (".docx", "docx:MS Word 2007 XML", None), ".txt": (".odt", "odt", None),
	".md": (".odt", "odt", None), ".html": (".odt", "odt", "HTML (StarWriter)"), ".xlsx": (".ods", "ods", None),
	".ods": (".xlsx", "xlsx:Calc MS Excel 2007 XML", None), ".csv": (".ods", "ods", None), ".pptx": (".odp", "odp", None),
	".odp": (".pptx", "pptx:Impress MS PowerPoint 2007 XML", None)}

failures, notes = [], []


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
folder = tempfile.mkdtemp(prefix="vc-live-write-")
atexit.register(shutil.rmtree, folder, True)
profile = os.path.join(folder, "profile")
print(f"LibreOffice: {office}")


def soffice(source, target, infilter=None):
	"""The source file opened by LibreOffice and written out as target, in a folder of its own; its path, or ""."""
	out = os.path.join(folder, "out-" + os.path.basename(source).replace(".", "-") + "-" + target.split(":")[0])
	os.makedirs(out, exist_ok=True)
	started = time.monotonic()
	result = subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
		"--nologo", "--norestore", "--nodefault", "--nolockcheck"] + ([f"--infilter={infilter}"] if infilter else [])
		+ ["--convert-to", target, "--outdir", out, source],
		stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
		creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
	made = [os.path.join(out, name) for name in os.listdir(out)]
	print(f"  LibreOffice: {os.path.basename(source)} to {target}: {time.monotonic() - started:.1f} s, exit "
		f"{result.returncode}, {[os.path.basename(path) for path in made]}")
	return made[0] if made else ""


def outline(doc):
	"""Headings, list items and tables of a document, as a short line each, for the report."""
	lines = []
	for block in doc.blocks:
		if block.kind == model.HEADING:
			lines.append(f"heading {block.level}{' (title)' if block.get('role') == 'title' else ''}: {block.text}")
		elif block.kind == model.ITEM:
			lines.append(f"item {block.level} {block.get('marker') or '-'}: {block.text}")
		elif block.kind == model.TABLE:
			lines.append(f"table {len(block.rows)} rows, header {block.rows[0] if block.rows else []}")
	return lines


blocks = write.fromMarkdown(ANSWER)
title = write.titleOf(blocks)
made = os.path.join(folder, "made")
os.makedirs(made)
try:
	for ending in write.ENDINGS:
		print(f"\n{write.SAID[ending]} ({ending})")
		result = write.build(ending, blocks, title=title, language="en-US")
		path = os.path.join(made, f"Spring garden plan{ending}")
		write.save(path, result.data)
		for line in result.said:
			print(f"  said: {line}")
		doc = documents.read(path)
		differences = write.compare(ending, blocks, doc, title=title)
		check(f"{ending}: VisionClaw reads it back the same", not differences, differences)
		target, how, infilter = PARTNERS[ending]
		again = soffice(path, how, infilter)
		check(f"{ending}: LibreOffice opened it and wrote it out as {target}", bool(again) and again.endswith(target), again)
		if again:
			theirs = documents.read(again)
			# What LibreOffice wrote out is held against what VisionClaw meant, in the kind LibreOffice wrote.
			kept = write.compare(target, blocks, theirs)
			if ending in (".txt", ".csv"):
				# A text file and a CSV file have no headings, lists or header rows of their own for LibreOffice to keep: their
				# words and rows are what is held against them, and the outline LibreOffice made is printed for the report.
				words = " ".join(" ".join(block.text.split()) for block in theirs.blocks if block.text)
				words += " " + " ".join(" ".join(row) for block in theirs.blocks if block.kind == model.TABLE for row in block.rows)
				if ending == ".csv":
					rows = [block.rows for block in theirs.blocks if block.kind == model.TABLE]
					check(f"{ending}: LibreOffice's copy has the table's rows", rows and rows[0][0] == ["Item", "Cost", "Share"], rows[:1])
				else:
					check(f"{ending}: LibreOffice's copy has every word", all(word in words for word in ("Spring", "garden", "Cherry",
						"Seeds", "noon", "shed")), words[:300])
			else:
				check(f"{ending}: LibreOffice's copy keeps the headings, lists and header rows", not kept, kept)
			for line in outline(theirs)[:12]:
				print(f"    LibreOffice's copy: {line}")
		pdf = soffice(path, "pdf")
		if pdf:
			text = " ".join(block.text for block in documents.read(pdf).blocks)
			check(f"{ending}: LibreOffice printed it to PDF with its words", "Seeds" in text or "Spring" in text, text[:200])
		else:
			check(f"{ending}: LibreOffice printed it to PDF", False, "no PDF was made")
	if keep:
		shutil.copytree(made, keep)
		print(f"\nThe ten files are in {keep}.")
finally:
	pass

print(f"\n{len(failures)} failed." if failures else "\nEverything was read back the same.")
sys.exit(1 if failures else 0)
