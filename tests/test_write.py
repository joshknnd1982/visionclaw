# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""New files made from blocks and tables (claw/documents/write.py), Phase 7a of docs/PLAN-chatbot.md. Written before the
writer, from what the plan asks:
- every kind (.txt .md .csv .html .docx .odt .xlsx .ods .pptx .odp) is made from an answer written in Markdown, with real
  headings, lists and table header rows, and read back with Phase 2a's own readers: it must read back the same
  (write.compare gives no difference);
- what makes each kind accessible is in the file itself: Word's heading styles with their outline levels, a list in
  numbering.xml, a table's header row repeated (tblHeader), the document's title and language; LibreOffice's headings
  with their outline levels, its table's header rows, its title; a web page's language, title, header cells with
  scope="col" and nested lists; a spreadsheet's header row and, in Excel, the name NVDA reads column headers from
  (ColumnTitle, read in NVDA 2026.3.1's NVDAObjects/window/excel.py), numbers kept as numbers with the format they were
  written in; every slide's title in the title placeholder, its bullets and a table's first row as its header;
- every XML part is well-formed and has no DOCTYPE, every OOXML part has a content type and every relationship's target
  is there, an OpenDocument file's mimetype comes first and unpacked and its manifest names every part;
- text with &, <, >, quotes, characters outside the Basic Multilingual Plane and control characters (left out) is kept;
- heading levels that skip are made whole, and an answer that starts at level 2 starts at level 1;
- a spreadsheet of an answer without a table holds its lines in column A, of one with text and tables only the tables
  (said), and two tables are two sheets; a CSV file of two tables has an empty row between them (said); slides are made
  one for each section, a table on a slide of its own;
- never over a file that is there: a number is added to the name, and the writing itself refuses a file that is there;
  a write that fails leaves no half file; a name Windows does not take is made one it takes.
Nothing goes online, no program is run, nothing is written outside a folder of the test's own.

	python tests/test_write.py
"""
import os
import shutil
import sys
import tempfile
import zipfile
from xml.etree import ElementTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: F401,E402
from visionClaw.claw import documents  # noqa: E402
from visionClaw.claw.documents import model, write  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(name)
		print(f"FAIL {name}: {str(detail)[:700]}")


ANSWER = """# Garden plan

A short plan for the spring garden & its costs, from <the notes> of "last year".

## Vegetables

- Tomatoes
  - Cherry tomatoes
  - Plum tomatoes
- Beans 🌱

1. Dig the beds
2. Plant the seeds
   1. Water them
3. Wait

## Costs

| Item | Cost | Share |
| --- | --- | --- |
| Seeds | $12.50 | 10% |
| Soil | 1,200 | 85.5% |
| Tools | 42 | 4.5% |
| Café chairs | 007 | none |

> Water in the morning.

```python
print("hello")
```

Done, and dusted.
"""

folder = tempfile.mkdtemp(prefix="vc-test-write-")
try:
	blocks = write.fromMarkdown(ANSWER)
	kinds = [block.kind for block in blocks]
	check("markdown: headings", [(b.level, b.text) for b in blocks if b.kind == model.HEADING] ==
		[(1, "Garden plan"), (2, "Vegetables"), (2, "Costs")], blocks)
	check("markdown: items", [(b.level, b.text, bool(b.get("marker"))) for b in blocks if b.kind == model.ITEM] == [
		(1, "Tomatoes", False), (2, "Cherry tomatoes", False), (2, "Plum tomatoes", False), (1, "Beans 🌱", False),
		(1, "Dig the beds", True), (1, "Plant the seeds", True), (2, "Water them", True), (1, "Wait", True)], blocks)
	check("markdown: a table", model.TABLE in kinds and model.CODE in kinds, kinds)
	check("title", write.titleOf(blocks, "fallback") == "Garden plan", write.titleOf(blocks))
	check("title: none", write.titleOf(write.fromMarkdown("Just words."), "Fallback name") == "Fallback name")
	# A heading after a table or a list heads a section, not the answer (found with the real Qwen4 35B A3B on 2026-12-16:
	# a study schedule was named "Tips for Customizing This Schedule", a heading under its table).
	after = write.fromMarkdown("A sample schedule.\n\n| Day | Subject |\n|---|---|\n| Monday | Maths |\n\n### Tips for it\n\n- Rest")
	check("title: not a heading after a table", write.titleOf(after, "Fallback name") == "Fallback name", write.titleOf(after, "Fallback name"))
	listed = write.fromMarkdown("Some tips.\n\n- One\n- Two\n\n## More tips\n\nText.")
	check("title: not a heading after a list", write.titleOf(listed, "Fallback name") == "Fallback name", write.titleOf(listed, "Fallback name"))
	intro = write.fromMarkdown("Here is your plan.\n\n## Spring plan\n\n- Dig")
	check("title: a heading after an opening paragraph", write.titleOf(intro, "x") == "Spring plan", write.titleOf(intro, "x"))

	# Heading levels made whole.
	shifted = write.tidy(write.fromMarkdown("## First\n\ntext\n\n#### Deep\n\n## Second\n"))
	check("tidy: starts at 1, no skip", [(b.level, b.text) for b in shifted if b.kind == model.HEADING] ==
		[(1, "First"), (2, "Deep"), (1, "Second")], shifted)
	items = write.tidy(write.fromMarkdown("- a\n      - b\n- c\n"))
	check("tidy: an item's level never skips", [b.level for b in items if b.kind == model.ITEM] == [1, 2, 1], items)
	odd = write.tidy([model.Block(model.PARAGRAPH, "bell\x07 and \x00null\x1b"), model.Block(model.PARAGRAPH, "  "),
		model.Block(model.MATH, "x = 1"), model.Block(model.PICTURE, "A red barn")])
	check("tidy: control characters left out, empty ones gone", [b.text for b in odd] ==
		["bell and null", "x = 1", "Picture: A red barn"], [b.text for b in odd])
	check("tidy: nothing left", write.tidy([model.Block(model.PARAGRAPH, " \x07 ")]) == [])

	# Every kind, made and read back the same.
	made = {}
	for ending in write.ENDINGS:
		path = os.path.join(folder, "Garden plan" + ending)
		result = write.build(ending, blocks, title="Garden plan", language="en-US")
		check(f"{ending}: bytes", isinstance(result.data, bytes) and len(result.data) > 20, result)
		write.save(path, result.data)
		made[ending] = (path, result)
		try:
			doc = documents.read(path)
		except documents.DocumentError as e:
			check(f"{ending}: read back", False, e)
			continue
		differences = write.compare(ending, blocks, doc, title="Garden plan")
		check(f"{ending}: reads back the same", not differences, differences)
		if ending not in (".txt", ".md", ".csv"):
			check(f"{ending}: its title", doc.title == "Garden plan", doc.title)
		check(f"{ending}: said", write.SAID[ending] and write.kindName(ending), ending)

	def parts(path):
		with zipfile.ZipFile(path) as archive:
			return {name: archive.read(name) for name in archive.namelist()}, archive.infolist()

	def xml(data):
		check("no DOCTYPE", b"<!DOCTYPE" not in data)
		return ElementTree.fromstring(data)

	# Every zip: well-formed XML; OOXML content types and relationships; ODF mimetype and manifest.
	for ending in (".docx", ".xlsx", ".pptx"):
		found, infos = parts(made[ending][0])
		for name, data in found.items():
			if name.endswith((".xml", ".rels")):
				try:
					xml(data)
				except ElementTree.ParseError as e:
					check(f"{ending}: {name} well-formed", False, e)
		typesRoot = xml(found["[Content_Types].xml"])
		ns = "{http://schemas.openxmlformats.org/package/2006/content-types}"
		defaults = {node.get("Extension").lower() for node in typesRoot.findall(f"{ns}Default")}
		overrides = {node.get("PartName") for node in typesRoot.findall(f"{ns}Override")}
		for name in found:
			if name == "[Content_Types].xml":
				continue
			check(f"{ending}: {name} has a content type", "/" + name in overrides or name.rsplit(".", 1)[-1].lower() in defaults,
				(name, overrides))
		for name in overrides:
			check(f"{ending}: override {name} is a part", name[1:] in found, name)
		rns = "{http://schemas.openxmlformats.org/package/2006/relationships}"
		for name, data in found.items():
			if not name.endswith(".rels"):
				continue
			base = name.replace("_rels/", "").rsplit(".rels", 1)[0]
			folderOf = base.rsplit("/", 1)[0] if "/" in base else ""
			for rel in xml(data).findall(f"{rns}Relationship"):
				if rel.get("TargetMode") == "External":
					continue
				target = rel.get("Target")
				full = target.lstrip("/") if target.startswith("/") else os.path.normpath(
					os.path.join(folderOf, target)).replace("\\", "/")
				check(f"{ending}: {name} target {target} is there", full in found, (full, sorted(found)))
	for ending in (".odt", ".ods", ".odp"):
		found, infos = parts(made[ending][0])
		check(f"{ending}: mimetype first and stored", infos[0].filename == "mimetype"
			and infos[0].compress_type == zipfile.ZIP_STORED and not infos[0].extra, infos[0])
		check(f"{ending}: mimetype", found["mimetype"] == {
			".odt": b"application/vnd.oasis.opendocument.text", ".ods": b"application/vnd.oasis.opendocument.spreadsheet",
			".odp": b"application/vnd.oasis.opendocument.presentation"}[ending], found["mimetype"])
		manifest = xml(found["META-INF/manifest.xml"])
		mns = "{urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}"
		listed = {node.get(f"{mns}full-path") for node in manifest.findall(f"{mns}file-entry")}
		for name in found:
			if name in ("mimetype", "META-INF/manifest.xml"):
				continue
			check(f"{ending}: manifest names {name}", name in listed, listed)
			if name.endswith(".xml"):
				xml(found[name])

	# Word: what makes it accessible.
	found, _infos = parts(made[".docx"][0])
	document = found["word/document.xml"].decode("utf-8")
	styles = found["word/styles.xml"].decode("utf-8")
	for level in (1, 2):
		check(f"docx: Heading{level} used", f'w:val="Heading{level}"' in document)
	for level in range(1, 7):
		check(f"docx: heading {level} defined with its outline level", f'w:name w:val="heading {level}"' in styles
			and f'<w:outlineLvl w:val="{level - 1}"/>' in styles, styles[:300])
	check("docx: the header row repeats (tblHeader)", "<w:tblHeader/>" in document)
	check("docx: numbering", "word/numbering.xml" in found and "<w:numPr>" in document)
	check("docx: language", 'w:lang w:val="en-US"' in styles)
	check("docx: title in core.xml", b"<dc:title>Garden plan</dc:title>" in found["docProps/core.xml"])
	check("docx: escaped", "&amp; its costs" in document and "&lt;the notes&gt;" in document, document[:2000])
	check("docx: no control character", "\x07" not in document)
	check("docx: settings mode 15", b'w:val="15"' in found.get("word/settings.xml", b""))
	# Two numbered lists restart: each has a numbering of its own.
	two = write.build(".docx", write.fromMarkdown("1. a\n2. b\n\nText.\n\n1. c\n2. d\n"), "Two lists").data
	path = os.path.join(folder, "Two lists.docx")
	write.save(path, two)
	read = documents.read(path)
	check("docx: two numbered lists each start at 1", [b.get("marker") for b in read.blocks if b.kind == model.ITEM] ==
		["1.", "2.", "1.", "2."], [b.get("marker") for b in read.blocks if b.kind == model.ITEM])
	started = write.build(".docx", write.fromMarkdown("3. three\n4. four\n"), "Start").data
	path = os.path.join(folder, "Start.docx")
	write.save(path, started)
	check("docx: a list that starts at 3", [b.get("marker") for b in documents.read(path).blocks if b.kind == model.ITEM] ==
		["3.", "4."])

	# LibreOffice Writer.
	found, _infos = parts(made[".odt"][0])
	content = found["content.xml"].decode("utf-8")
	check("odt: headings with outline levels", 'text:outline-level="1"' in content and 'text:outline-level="2"' in content)
	check("odt: table header rows", "<table:table-header-rows>" in content)
	check("odt: lists", "<text:list " in content and "text:list-item" in content)
	check("odt: title", b"<dc:title>Garden plan</dc:title>" in found["meta.xml"])
	check("odt: language", b'fo:language="en"' in found["styles.xml"] and b'fo:country="US"' in found["styles.xml"])
	check("odt: heading styles", b'style:name="Heading_20_1"' in found["styles.xml"] and
		b'style:default-outline-level="1"' in found["styles.xml"])

	# A web page.
	page = open(made[".html"][0], encoding="utf-8").read()
	check("html: language and title", '<html lang="en-US">' in page and "<title>Garden plan</title>" in page, page[:300])
	check("html: header cells", '<th scope="col">Item</th>' in page and "<thead>" in page and "<tbody>" in page)
	check("html: nested lists", "<ul>\n<li>Tomatoes\n<ul>" in page.replace("\r\n", "\n"), page)
	check("html: charset", '<meta charset="utf-8">' in page)
	check("html: main", "<main>" in page)

	# Markdown and text.
	text = open(made[".md"][0], encoding="utf-8").read()
	check("md: table", "| Item | Cost | Share |" in text and "| --- | --- | --- |" in text, text)
	check("md: nested", "    - Cherry tomatoes" in text and "    1. Water them" in text, text)
	plain = open(made[".txt"][0], encoding="utf-8").read()
	check("txt: the words", "Garden plan" in plain and "Cherry tomatoes" in plain and "Seeds\t$12.50\t10%" in plain, plain)

	# Spreadsheets: the header row, numbers as numbers, the name NVDA reads column headers from.
	found, _infos = parts(made[".xlsx"][0])
	workbook = found["xl/workbook.xml"].decode("utf-8")
	sheet = found["xl/worksheets/sheet1.xml"].decode("utf-8")
	check("xlsx: ColumnTitle on A1, of its sheet", 'name="ColumnTitle_' in workbook and 'localSheetId="0"' in workbook
		and "!$A$1</definedName>" in workbook, workbook)
	check("xlsx: the sheet named after its heading", '<sheet name="Costs"' in workbook, workbook)
	check("xlsx: frozen header row", 'state="frozen"' in sheet)
	doc = documents.read(made[".xlsx"][0])
	table = next(b for b in doc.blocks if b.kind == model.TABLE)
	cells = table.cells
	check("xlsx: a header is text", cells["A1"].kind == "text" and cells["B1"].text == "Cost", cells["A1"])
	check("xlsx: money is a number", cells["B2"].kind == "number" and cells["B2"].value == 12.5 and cells["B2"].text == "$12.50",
		cells["B2"])
	check("xlsx: thousands are a number", cells["B3"].value == 1200 and cells["B3"].text == "1,200", cells["B3"])
	check("xlsx: a percent is a number", cells["C2"].value == 0.1 and cells["C2"].text == "10%", cells["C2"])
	check("xlsx: one decimal percent", cells["C3"].text == "85.5%" and abs(cells["C3"].value - 0.855) < 1e-12, cells["C3"])
	check("xlsx: a plain number", cells["B4"].value == 42 and cells["B4"].text == "42", cells["B4"])
	check("xlsx: leading zeros stay text", cells["B5"].kind == "text" and cells["B5"].text == "007", cells["B5"])
	check("xlsx: header bold", 's="1"' in sheet)
	doc = documents.read(made[".ods"][0])
	cells = next(b for b in doc.blocks if b.kind == model.TABLE).cells
	check("ods: money is a number", cells["B2"].value == 12.5 and cells["B2"].text == "$12.50", cells["B2"])
	check("ods: thousands", cells["B3"].value == 1200 and cells["B3"].text == "1,200", cells["B3"])
	check("ods: percent", cells["C2"].value == 0.1 and cells["C2"].text == "10%", cells["C2"])
	found, _infos = parts(made[".ods"][0])
	check("ods: header rows", b"<table:table-header-rows>" in found["content.xml"])
	check("ods: the sheet named after its heading", b'table:name="Costs"' in found["content.xml"])
	csvText = open(made[".csv"][0], encoding="utf-8-sig").read()
	check("csv: the table, header first", csvText.splitlines()[0] == "Item,Cost,Share", csvText)
	check("csv: byte order mark for Excel", open(made[".csv"][0], "rb").read(3) == b"\xef\xbb\xbf")
	for ending in (".xlsx", ".ods", ".csv"):
		check(f"{ending}: the text around the table is said to be left out", any("text" in line.lower() for line in made[ending][1].said),
			made[ending][1].said)

	# Slides.
	plan = write.slides(write.tidy(blocks), "Garden plan")
	check("slides: one for each section, a table on a slide of its own", [slide.title for slide in plan] ==
		["Garden plan", "Vegetables", "Costs", "Costs, table"], [slide.title for slide in plan])
	found, _infos = parts(made[".pptx"][0])
	slidesFound = sorted(name for name in found if name.startswith("ppt/slides/slide") and name.endswith(".xml"))
	check("pptx: four slides", len(slidesFound) == 4, slidesFound)
	for name in slidesFound:
		data = found[name].decode("utf-8")
		check(f"pptx: {name} has a title placeholder", '<p:ph type="title"/>' in data, data[:500])
	check("pptx: a theme", "ppt/theme/theme1.xml" in found)
	presentation = found["ppt/presentation.xml"].decode("utf-8")
	check("pptx: ids as PowerPoint needs them", 'id="2147483648"' in presentation and '<p:sldId id="256"' in presentation)
	check("pptx: a table's first row is its header", 'firstRow="1"' in found[slidesFound[-1]].decode("utf-8"))
	doc = documents.read(made[".pptx"][0])
	check("pptx: nested bullets read back at their level", [(b.level, b.text) for b in doc.blocks if b.kind == model.ITEM][:3] ==
		[(1, "Tomatoes"), (2, "Cherry tomatoes"), (2, "Plum tomatoes")], [(b.level, b.text) for b in doc.blocks if b.kind == model.ITEM])
	found, _infos = parts(made[".odp"][0])
	check("odp: title frames", found["content.xml"].count(b'presentation:class="title"') == 4)
	none = write.slides(write.tidy(write.fromMarkdown("One line.\n\nAnother line.\n")), "Notes")
	check("slides: without headings, one slide with the title", [slide.title for slide in none] == ["Notes"], none)

	# A spreadsheet of an answer without a table; two tables; CSV of two tables.
	lines = write.build(".xlsx", write.fromMarkdown("# Shopping\n\n- Milk\n- Bread\n"), "Shopping")
	path = os.path.join(folder, "Shopping.xlsx")
	write.save(path, lines.data)
	rows = next(b for b in documents.read(path).blocks if b.kind == model.TABLE).rows
	check("xlsx without a table: lines in column A", [row[0] for row in rows] == ["Shopping", "Milk", "Bread"], rows)
	check("xlsx without a table: said", any("column A" in line for line in lines.said), lines.said)
	twoTables = "## North\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n## South\n\n| A | B |\n| --- | --- |\n| 3 | 4 |\n"
	result = write.build(".xlsx", write.fromMarkdown(twoTables), "Regions")
	path = os.path.join(folder, "Regions.xlsx")
	write.save(path, result.data)
	sheets = [b.address.sheet for b in documents.read(path).blocks if b.kind == model.TABLE]
	check("xlsx: two tables, two sheets named by their headings", sheets == ["North", "South"], sheets)
	result = write.build(".csv", write.fromMarkdown(twoTables), "Regions")
	check("csv: two tables with an empty row between", result.data.decode("utf-8-sig").replace("\r\n", "\n") ==
		"A,B\n1,2\n\nA,B\n3,4\n", result.data)
	check("csv: two tables said", any("empty row" in line for line in result.said), result.said)
	path = os.path.join(folder, "Regions.csv")
	write.save(path, result.data)
	check("csv: two tables read back the same", not write.compare(".csv", write.fromMarkdown(twoTables), documents.read(path)))
	# A cell with a semicolon, a tab or a bar is quoted, so that no reader takes that for the mark between cells (found
	# with the real Qwen4 35B A3B on 2026-12-16: an answer of one column with "tools; use underscores" read as two cells).
	for name, text in (
			("Lines", "Some tips:\n\n1. Avoid spaces; use underscores instead.\n2. Plain words here.\n3. A bar | in it."),
			("Cells", "| Key | What |\n| --- | --- |\n| Control+C | copies; keeps it |\n| Control+V | pastes |")):
		blocks = write.fromMarkdown(text)
		path = os.path.join(folder, name + ".csv")
		write.save(path, write.build(".csv", blocks, name).data)
		differences = write.compare(".csv", blocks, documents.read(path))
		check(f"csv: a semicolon in a cell reads back the same ({name})", not differences, differences)
	same = write.build(".xlsx", write.fromMarkdown("## A\n\n| x |\n| --- |\n| 1 |\n\n## A\n\n| y |\n| --- |\n| 2 |\n"), "Same")
	path = os.path.join(folder, "Same.xlsx")
	write.save(path, same.data)
	names = [b.address.sheet for b in documents.read(path).blocks if b.kind == model.TABLE]
	check("xlsx: sheet names never twice", len(set(name.lower() for name in names)) == 2, names)
	check("sheet name: what Excel takes", write.sheetName("Costs: [2026] / Q1?*", set()) == "Costs 2026 Q1", write.sheetName("Costs: [2026] / Q1?*", set()))
	check("sheet name: at most 31", len(write.sheetName("x" * 50, set())) <= 31)
	check("sheet name: History is Excel's own", write.sheetName("History", set()).lower() != "history")

	# Names and never over a file.
	check("name: what Windows takes", write.cleanName('Plan: "spring" <2026>?') == "Plan spring 2026", write.cleanName('Plan: "spring" <2026>?'))
	check("name: reserved", write.cleanName("CON") == "CON file", write.cleanName("CON"))
	check("name: trailing dots", write.cleanName("notes...") == "notes")
	check("name: long", len(write.cleanName("word " * 60)) <= write.NAME_CHARS)
	check("name: nothing left", write.cleanName("???") == "")
	first = write.freePath(folder, "Garden plan", ".docx")
	check("free path: a number added", os.path.basename(first) == "Garden plan (2).docx", first)
	open(first, "wb").close()
	check("free path: the next number", os.path.basename(write.freePath(folder, "Garden plan", ".docx")) == "Garden plan (3).docx")
	check("free path: free name as it is", os.path.basename(write.freePath(folder, "New one", ".txt")) == "New one.txt")
	before = open(made[".txt"][0], "rb").read()
	try:
		write.save(made[".txt"][0], b"over")
		check("save: refuses a file that is there", False)
	except FileExistsError:
		pass
	check("save: the file that was there is unchanged", open(made[".txt"][0], "rb").read() == before)

	broken = os.path.join(folder, "Broken.docx")
	writeAll = write._writeAll

	def halfway(handle, data):
		handle.write(data[:2048])
		raise OSError("The disk is full.")

	write._writeAll = halfway
	try:
		write.save(broken, made[".docx"][1].data)
		check("save: a failure raises", False)
	except OSError:
		pass
	finally:
		write._writeAll = writeAll
	check("save: no half file left", not os.path.exists(broken), os.listdir(folder))
	try:
		write.build(".docx", [], "Nothing")
		check("build: nothing to write refused", False)
	except write.NothingToWrite:
		pass
	check("build: unknown kind", write.SAID.get(".pdf") is None)

	# Long and wide content: still written and read back.
	long = "\n\n".join(f"Paragraph {at} says something about the garden." for at in range(1500))
	big = write.fromMarkdown("# Long\n\n" + long + "\n\n| " + " | ".join(f"C{at}" for at in range(30)) + " |\n| " +
		" | ".join("---" for _ in range(30)) + " |\n| " + " | ".join(str(at) for at in range(30)) + " |\n")
	for ending in (".docx", ".odt", ".xlsx", ".pptx"):
		path = os.path.join(folder, "Long" + ending)
		write.save(path, write.build(ending, big, "Long").data)
		differences = write.compare(ending, big, documents.read(path), title="Long")
		check(f"long {ending}: reads back the same", not differences, differences[:3])

	# A language other than English.
	german = write.build(".docx", blocks, "Gartenplan", language="de_DE").data
	path = os.path.join(folder, "Gartenplan.docx")
	write.save(path, german)
	check("language: de-DE", b'w:val="de-DE"' in zipfile.ZipFile(path).read("word/styles.xml"))
	check("language: a code", write.language("en_US") == "en-US" and write.language("") == "en-US" and write.language("fr") == "fr")

	# Markdown means what it says: a character that Markdown would take for a mark, a tag, a heading, a list or a quote is
	# escaped, so that any Markdown program shows it as it is (LibreOffice 26.8.3 took "<the notes>" for an HTML tag and left
	# it out, 2026-12-16), and VisionClaw's own reader reads an escaped character as that character.
	tricky = [
		model.Block(model.HEADING, "Tips #1 and #2 #", level=1),
		model.Block(model.PARAGRAPH, "Use *stars*, 2*3*4, `ticks`, [brackets](x), <the notes>, a<b, 5 > 3, snake_case_name, ~~gone~~."),
		model.Block(model.PARAGRAPH, "A backslash \\ and C:\\Users\\sam, and \\* already, &amp; and & alone, _not italic_."),
		model.Block(model.PARAGRAPH, "# not a heading\n> not a quote\n- not an item\n1. not a number\n+ nor this\n==="),
		model.Block(model.ITEM, "An item with *its* own [mark]", level=1),
		model.Block(model.TABLE, "", rows=[["Name | pipe", "*Bold*"], ["<b>", "`x`"]], headerRows=1)]
	made = write.build(".md", tricky, "Tips")
	text = made.data.decode("utf-8")
	check("markdown escape: a tag", "\\<the notes>" in text and "\\<b>" in text, text)
	check("markdown escape: stars and ticks", "\\*stars\\*" in text and "2\\*3\\*4" in text and "\\`ticks\\`" in text, text)
	check("markdown escape: brackets", "\\[brackets](x)" in text, text)
	check("markdown escape: line starts", "\\# not a heading" in text and "\\> not a quote" in text and "\\- not an item" in text
		and "1\\. not a number" in text and "\\+ nor this" in text, text)
	check("markdown escape: an entity", "\\&amp;" in text and "& alone" in text, text)
	check("markdown escape: underscores at a word's edge", "\\_not italic\\_" in text, text)
	check("markdown escape: no backslash where none is needed", "snake_case_name" in text and "C:\\Users\\sam" in text
		and "5 > 3" in text and "a\\<b" not in text, text)
	path = os.path.join(folder, "Tips.md")
	write.save(path, made.data)
	back = documents.read(path)
	differences = write.compare(".md", tricky, back, title="Tips")
	check("markdown escape: reads back the same", not differences, differences)
	paragraphs = [block.text for block in back.blocks if block.kind == model.PARAGRAPH]
	check("markdown escape: the words as written", any("Use *stars*, 2*3*4, `ticks`, [brackets](x), <the notes>, a<b, 5 > 3, "
		"snake_case_name, ~~gone~~." == " ".join(line.split()) for line in paragraphs), paragraphs)
	# VisionClaw's reader: an escaped character is that character (CommonMark's backslash escapes), not in code.
	from visionClaw.claw.documents import text as textReader
	check("reader: an escape", textReader.inline("Escaped \\*stars\\* and \\_not\\_ and a \\` tick") == "Escaped *stars* and _not_ and a ` tick",
		textReader.inline("Escaped \\*stars\\* and \\_not\\_ and a \\` tick"))
	check("reader: no escape in code", textReader.inline("code `a\\*b` here") == "code a\\*b here", textReader.inline("code `a\\*b` here"))
	check("reader: a path kept", textReader.inline("C:\\Users\\sam") == "C:\\Users\\sam", textReader.inline("C:\\Users\\sam"))
	check("reader: marks still read", textReader.inline("**Note:** a [guide](https://x.org)") == "Note: a guide (https://x.org)")
finally:
	shutil.rmtree(folder, ignore_errors=True)

check("the test's folder is gone", not os.path.exists(folder))
print(f"{len(failures)} failures" if failures else "test_write: all passed")
if failures:
	sys.exit(1)
print("OK")
