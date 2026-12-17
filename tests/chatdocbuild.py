# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Builds the documents of the chat's evaluation sets (tests/eval/chat-docs.json, chat-docs-held.json) from what each
set says they hold, so that no binary file is kept in git (docs/PLAN-chatbot.md, Phase 2b): Word and LibreOffice text
documents from a list of blocks (headings, paragraphs, items of a list, tables, pictures with their alternative text,
footnotes and comments), PowerPoint presentations from slides (title, bullets, speaker notes, a picture, a comment, hidden),
Excel workbooks from sheets of rows, PDF files from pages of lines (tests/docbuild.py writes them), and text, Markdown and
CSV files as they are written. Used by tests/test_chatdocs.py, tests/eval_chatdocs.py and tests/live_chatdocs.py.

	build(spec, folder) -> the file's path
	buildSet(name, folder) -> ({document's key: path}, the set as read)
"""
import json
import os
from xml.sax.saxutils import escape

import docbuild
from docbuild import DECL, PNG, R, W, rels, types, writeZip

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")


def _x(text):
	return escape(str(text), {'"': "&quot;"})


# --- Word ---

def _run(text):
	return f'<w:r><w:t xml:space="preserve">{_x(text)}</w:t></w:r>'


def docx(spec, path):
	body, footnotes, comments = [], [], []
	picture = 0
	for block in spec["blocks"]:
		kind = block[0]
		if kind == "h":
			body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading{block[1]}"/></w:pPr>{_run(block[2])}</w:p>')
		elif kind == "p":
			body.append(f"<w:p>{_run(block[1])}</w:p>")
		elif kind in ("bullet", "number"):
			numId = 1 if kind == "bullet" else 2
			body.append(f'<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="{numId}"/></w:numPr></w:pPr>{_run(block[1])}</w:p>')
		elif kind == "table":
			# ("table", rows, True): its first row is marked as the header row that repeats (w:tblHeader); ("table", rows,
			# "look"): its first row is a header row by the table's style options (w:tblLook w:firstRow).
			marked = block[2] if len(block) > 2 else False
			rows = "".join(
				"<w:tr>" + ("<w:trPr><w:tblHeader/></w:trPr>" if marked is True and at == 0 else "")
				+ "".join(f"<w:tc><w:p>{_run(cell)}</w:p></w:tc>" for cell in row) + "</w:tr>" for at, row in enumerate(block[1]))
			look = '<w:tblPr><w:tblLook w:firstRow="1"/></w:tblPr>' if marked == "look" else ""
			grid = "".join('<w:gridCol w:w="2000"/>' for _cell in block[1][0])
			body.append(f"<w:tbl>{look}<w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl>")
		elif kind == "picture":
			picture += 1
			alt = _x(block[1])
			body.append(
				f'<w:p><w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="914400"/><wp:docPr id="{picture}" name="Picture {picture}" '
				f'descr="{alt}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
				f'<pic:nvPicPr><pic:cNvPr id="{picture}" name="Picture {picture}" descr="{alt}"/><pic:cNvPicPr/></pic:nvPicPr>'
				'<pic:blipFill><a:blip r:embed="rIdImage"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm>'
				'<a:off x="0" y="0"/><a:ext cx="914400" cy="914400"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
				'</pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
		elif kind == "footnote":
			number = len(footnotes) + 2
			footnotes.append((number, block[2]))
			body.append(f'<w:p>{_run(block[1])}<w:r><w:footnoteReference w:id="{number}"/></w:r></w:p>')
		elif kind == "comment":
			number = len(comments)
			comments.append((number, block[2], block[3]))
			body.append(
				f'<w:p><w:commentRangeStart w:id="{number}"/>{_run(block[1])}<w:commentRangeEnd w:id="{number}"/>'
				f'<w:r><w:commentReference w:id="{number}"/></w:r></w:p>')
		else:
			raise ValueError(f"no such block: {kind}")
	body.append('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>')
	styles = (DECL + f"<w:styles {W}>"
		'<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
		+ "".join(
			f'<w:style w:type="paragraph" w:styleId="Heading{level}"><w:name w:val="heading {level}"/><w:basedOn w:val="Normal"/>'
			f'<w:pPr><w:outlineLvl w:val="{level - 1}"/></w:pPr></w:style>' for level in (1, 2, 3))
		+ "</w:styles>")
	numbering = (DECL + f"<w:numbering {W}>"
		'<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/>'
		'</w:lvl></w:abstractNum><w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/>'
		'<w:lvlText w:val="%1."/></w:lvl></w:abstractNum>'
		'<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num></w:numbering>')
	main = "application/vnd.openxmlformats-officedocument.wordprocessingml"
	overrides = [("/word/document.xml", f"{main}.document.main+xml"), ("/word/styles.xml", f"{main}.styles+xml"),
		("/word/numbering.xml", f"{main}.numbering+xml"), ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml")]
	links = [("rIdStyles", "styles", "styles.xml"), ("rIdNum", "numbering", "numbering.xml"), ("rIdImage", "image", "media/image1.png")]
	parts = {
		"word/document.xml": DECL + f"<w:document {docbuild.NS_DOC}><w:body>{''.join(body)}</w:body></w:document>",
		"word/styles.xml": styles, "word/numbering.xml": numbering, "word/media/image1.png": PNG,
		"docProps/core.xml": (DECL + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
			f'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{_x(spec.get("title", ""))}</dc:title></cp:coreProperties>'),
	}
	if footnotes:
		overrides.append(("/word/footnotes.xml", f"{main}.footnotes+xml"))
		links.append(("rIdFoot", "footnotes", "footnotes.xml"))
		parts["word/footnotes.xml"] = (DECL + f"<w:footnotes {W}>"
			'<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
			'<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>'
			+ "".join(f'<w:footnote w:id="{number}"><w:p><w:r><w:footnoteRef/></w:r>{_run(" " + text)}</w:p></w:footnote>'
				for number, text in footnotes) + "</w:footnotes>")
	if comments:
		overrides.append(("/word/comments.xml", f"{main}.comments+xml"))
		links.append(("rIdComments", "comments", "comments.xml"))
		parts["word/comments.xml"] = (DECL + f"<w:comments {W}>" + "".join(
			f'<w:comment w:id="{number}" w:author="{_x(author)}" w:date="2026-12-16T00:00:00Z"><w:p>{_run(text)}</w:p></w:comment>'
			for number, author, text in comments) + "</w:comments>")
	parts["[Content_Types].xml"] = types(docbuild._DEFAULTS, overrides)
	parts["_rels/.rels"] = (rels(("rId1", "officeDocument", "word/document.xml"))[:-len("</Relationships>")]
		+ '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
		'Target="docProps/core.xml"/></Relationships>')
	parts["word/_rels/document.xml.rels"] = rels(*links)
	return writeZip(path, parts)


# --- PowerPoint ---

def _shape(ident, name, lines, placeholder):
	ph = '<p:nvPr><p:ph type="title"/></p:nvPr>' if placeholder == "title" else (
		'<p:nvPr><p:ph idx="1"/></p:nvPr>' if placeholder == "body" else '<p:nvPr><p:ph type="body" idx="1"/></p:nvPr>')
	paras = "".join(f"<a:p><a:r><a:t>{_x(line)}</a:t></a:r></a:p>" for line in lines)
	return (f'<p:sp><p:nvSpPr><p:cNvPr id="{ident}" name="{name}"/><p:cNvSpPr/>{ph}</p:nvSpPr><p:spPr/>'
		f"<p:txBody><a:bodyPr/><a:lstStyle/>{paras}</p:txBody></p:sp>")


def pptx(spec, path):
	main = "application/vnd.openxmlformats-officedocument.presentationml"
	slides = spec["slides"]
	overrides = [("/ppt/presentation.xml", f"{main}.presentation.main+xml")]
	parts = {}
	presentationLinks = []
	authors = []
	for number, slide in enumerate(slides, 1):
		# "title": None makes a slide with no title box; "titleLast": its title box comes after the body in the file, the
		# order a screen reader reads the slide in.
		title = _shape(2, "Title 1", [slide["title"]], "title") if slide.get("title") is not None else ""
		body = _shape(3, "Content 2", slide.get("bullets", []), "body")
		tree = body + title if slide.get("titleLast") else title + body
		links = []
		if slide.get("picture") is not None:
			tree += (f'<p:pic><p:nvPicPr><p:cNvPr id="4" name="Picture 3" descr="{_x(slide["picture"])}"/><p:cNvPicPr/><p:nvPr/>'
				'</p:nvPicPr><p:blipFill><a:blip r:embed="rIdImage"/></p:blipFill><p:spPr><a:xfrm><a:off x="7000000" y="5500000"/>'
				'<a:ext cx="100000" cy="100000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
			links.append(("rIdImage", "image", "../media/image1.png"))
			parts["ppt/media/image1.png"] = PNG
		hidden = ' show="0"' if slide.get("hidden") else ""
		parts[f"ppt/slides/slide{number}.xml"] = (DECL + f"<p:sld {docbuild.NS_SLIDE}{hidden}><p:cSld><p:spTree><p:nvGrpSpPr>"
			'<p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>' + tree + "</p:spTree></p:cSld></p:sld>")
		overrides.append((f"/ppt/slides/slide{number}.xml", f"{main}.slide+xml"))
		if slide.get("notes"):
			parts[f"ppt/notesSlides/notesSlide{number}.xml"] = (DECL + f"<p:notes {docbuild.NS_SLIDE}><p:cSld><p:spTree><p:nvGrpSpPr>"
				'<p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
				+ _shape(2, "Notes", [slide["notes"]], "notes") + "</p:spTree></p:cSld></p:notes>")
			overrides.append((f"/ppt/notesSlides/notesSlide{number}.xml", f"{main}.notesSlide+xml"))
			links.append(("rIdNotes", "notesSlide", f"../notesSlides/notesSlide{number}.xml"))
		if slide.get("comment"):
			author, text = slide["comment"]
			if author not in authors:
				authors.append(author)
			parts[f"ppt/comments/comment{number}.xml"] = (DECL + f'<p:cmLst {docbuild.P}><p:cm authorId="{authors.index(author)}" '
				f'dt="2026-12-16T00:00:00" idx="{number}"><p:pos x="10" y="10"/><p:text>{_x(text)}</p:text></p:cm></p:cmLst>')
			overrides.append((f"/ppt/comments/comment{number}.xml", f"{main}.comments+xml"))
			links.append(("rIdComments", "comments", f"../comments/comment{number}.xml"))
		if links:
			parts[f"ppt/slides/_rels/slide{number}.xml.rels"] = rels(*links)
		presentationLinks.append((f"rIdSlide{number}", "slide", f"slides/slide{number}.xml"))
	if authors:
		parts["ppt/commentAuthors.xml"] = (DECL + f"<p:cmAuthorLst {docbuild.P}>" + "".join(
			f'<p:cmAuthor id="{at}" name="{_x(name)}" initials="{_x(name[:1])}" lastIdx="1" clrIdx="{at}"/>'
			for at, name in enumerate(authors)) + "</p:cmAuthorLst>")
		overrides.append(("/ppt/commentAuthors.xml", f"{main}.commentAuthors+xml"))
		presentationLinks.append(("rIdAuthors", "commentAuthors", "commentAuthors.xml"))
	ids = "".join(f'<p:sldId id="{256 + at}" r:id="rIdSlide{at + 1}"/>' for at in range(len(slides)))
	parts["ppt/presentation.xml"] = (DECL + f"<p:presentation {docbuild.P} {R}><p:sldIdLst>{ids}</p:sldIdLst>"
		'<p:sldSz cx="9144000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
	parts["ppt/_rels/presentation.xml.rels"] = rels(*presentationLinks)
	parts["_rels/.rels"] = rels(("rId1", "officeDocument", "ppt/presentation.xml"))
	parts["[Content_Types].xml"] = types(docbuild._DEFAULTS, overrides)
	return writeZip(path, parts)


# --- Excel ---

def xlsx(spec, path):
	main = "application/vnd.openxmlformats-officedocument.spreadsheetml"
	parts = {}
	overrides = [("/xl/workbook.xml", f"{main}.sheet.main+xml"), ("/xl/styles.xml", f"{main}.styles+xml")]
	links = [("rIdStyles", "styles", "styles.xml")]
	sheets = ""
	for number, sheet in enumerate(spec["sheets"], 1):
		rows = ""
		for at, row in enumerate(sheet["rows"], 1):
			cells = ""
			for col, value in enumerate(row, 1):
				ref = docbuild_ref(at, col)
				if isinstance(value, (int, float)) and not isinstance(value, bool):
					cells += f'<c r="{ref}"><v>{value}</v></c>'
				else:
					cells += f'<c r="{ref}" t="inlineStr"><is><t>{_x(value)}</t></is></c>'
			rows += f'<row r="{at}">{cells}</row>'
		parts[f"xl/worksheets/sheet{number}.xml"] = DECL + f"<worksheet {docbuild.S}><sheetData>{rows}</sheetData></worksheet>"
		overrides.append((f"/xl/worksheets/sheet{number}.xml", f"{main}.worksheet+xml"))
		links.append((f"rIdSheet{number}", "worksheet", f"worksheets/sheet{number}.xml"))
		state = ' state="hidden"' if sheet.get("hidden") else ""
		sheets += f'<sheet name="{_x(sheet["name"])}" sheetId="{number}"{state} r:id="rIdSheet{number}"/>'
	parts["xl/workbook.xml"] = DECL + f"<workbook {docbuild.S} {R}><workbookPr/><sheets>{sheets}</sheets></workbook>"
	parts["xl/styles.xml"] = (DECL + f"<styleSheet {docbuild.S}><fonts count=\"1\"><font><sz val=\"11\"/><name val=\"Calibri\"/></font></fonts>"
		'<fills count="1"><fill><patternFill patternType="none"/></fill></fills><borders count="1"><border><left/><right/><top/>'
		'<bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
		'</cellStyleXfs><cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs></styleSheet>')
	parts["xl/_rels/workbook.xml.rels"] = rels(*links)
	parts["_rels/.rels"] = rels(("rId1", "officeDocument", "xl/workbook.xml"))
	parts["[Content_Types].xml"] = types(docbuild._DEFAULTS, overrides)
	return writeZip(path, parts)


def docbuild_ref(row, col):
	letters = ""
	while col > 0:
		col, rest = divmod(col - 1, 26)
		letters = chr(65 + rest) + letters
	return f"{letters}{row}"


# --- LibreOffice Writer ---

def odt(spec, path):
	mime = "application/vnd.oasis.opendocument.text"
	body = []
	notes = 0
	for block in spec["blocks"]:
		kind = block[0]
		if kind == "h":
			body.append(f'<text:h text:outline-level="{block[1]}">{_x(block[2])}</text:h>')
		elif kind == "p":
			body.append(f"<text:p>{_x(block[1])}</text:p>")
		elif kind in ("bullet", "number"):
			style = "L1" if kind == "bullet" else "L2"
			body.append(f'<text:list text:style-name="{style}"><text:list-item><text:p>{_x(block[1])}</text:p></text:list-item></text:list>')
		elif kind == "table":
			width = len(block[1][0])
			# ("table", rows, False): no header rows marked; every row is an ordinary row.
			headed = block[2] if len(block) > 2 else True
			rows = "".join("<table:table-row>" + "".join(
				f'<table:table-cell office:value-type="string"><text:p>{_x(cell)}</text:p></table:table-cell>' for cell in row)
				+ "</table:table-row>" for row in (block[1][1:] if headed else block[1]))
			head = "" if not headed else ("<table:table-header-rows><table:table-row>" + "".join(
				f'<table:table-cell office:value-type="string"><text:p>{_x(cell)}</text:p></table:table-cell>' for cell in block[1][0])
				+ "</table:table-row></table:table-header-rows>")
			body.append(f'<table:table table:name="Table{len(body)}"><table:table-column table:number-columns-repeated="{width}"/>'
				f"{head}{rows}</table:table>")
		elif kind == "picture":
			body.append(f'<text:p><draw:frame draw:name="Picture" svg:width="2cm" svg:height="2cm"><draw:image xlink:href="Pictures/p.png" '
				f'xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/><svg:desc>{_x(block[1])}</svg:desc></draw:frame></text:p>')
		elif kind == "footnote":
			notes += 1
			body.append(f'<text:p>{_x(block[1])}<text:note text:id="n{notes}" text:note-class="footnote"><text:note-citation>{notes}'
				f"</text:note-citation><text:note-body><text:p>{_x(block[2])}</text:p></text:note-body></text:note></text:p>")
		elif kind == "comment":
			body.append(f"<text:p>{_x(block[1])}<office:annotation><dc:creator>{_x(block[2])}</dc:creator><text:p>{_x(block[3])}"
				"</text:p></office:annotation></text:p>")
		else:
			raise ValueError(f"no such block: {kind}")
	content = (DECL + f"<office:document-content {docbuild.ODF_NS}><office:automatic-styles>"
		'<text:list-style style:name="L1"><text:list-level-style-bullet text:level="1" text:bullet-char="•"/></text:list-style>'
		'<text:list-style style:name="L2"><text:list-level-style-number text:level="1" style:num-suffix="." style:num-format="1"/>'
		"</text:list-style></office:automatic-styles><office:body><office:text>" + "".join(body)
		+ "</office:text></office:body></office:document-content>")
	parts = {"content.xml": content, "meta.xml": docbuild._meta(_x(spec.get("title", ""))), "Pictures/p.png": PNG}
	entries = [("content.xml", "text/xml"), ("meta.xml", "text/xml"), ("Pictures/p.png", "image/png")]
	return docbuild._odfZip(path, mime, parts, entries)


# --- Everything ---

def build(spec, folder):
	"""One document of a set, written into folder; its path."""
	path = os.path.join(folder, spec["file"])
	ending = os.path.splitext(path)[1].lower()
	if ending == ".docx":
		return docx(spec, path)
	if ending == ".pptx":
		return pptx(spec, path)
	if ending == ".xlsx":
		return xlsx(spec, path)
	if ending == ".odt":
		return odt(spec, path)
	if ending == ".pdf":
		docbuild.pdf(path, pages=spec["pages"], outline=False, annots=False, form=False, info=spec.get("title"))
		return path
	with open(path, "w", encoding="utf-8", newline="") as handle:
		handle.write(spec["text"])
	return path


def load(name):
	with open(os.path.join(EVAL, name if name.endswith(".json") else name + ".json"), encoding="utf-8") as handle:
		return json.load(handle)


def buildSet(name, folder):
	"""Every document of an evaluation set, written into folder: ({key: path}, the set)."""
	found = load(name)
	os.makedirs(folder, exist_ok=True)
	return {key: build(spec, folder) for key, spec in found["documents"].items()}, found
