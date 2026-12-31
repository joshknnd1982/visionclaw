# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A paper for LibreOffice Writer, as one file of plain XML (Flat ODT): a centred title, two headings, paragraphs of a sentence
and more, a short line, a list, a table that is too wide, two text boxes that overlap, and a list of sources. For
test_writer.py and test_visionclaw_writer.py."""
import re

BODY = "The quick brown fox jumps over the lazy dog, and this sentence goes on for a while so that it fills a line and more of the page. "
SOURCES = ("Adams, J. (2020). A study of foxes and of the dogs they jump over. Journal of Animals, 12(3), 45-67.", "Baker, L. (2021). Why dogs are lazy. Kennel Press.", "Clark, M. (2022). Sentences that hold every letter. Type and Print, 7, 1-9.")
_NAMES = {name: "urn:oasis:names:tc:opendocument:xmlns:" + urn + ":1.0" for name, urn in (
	("office", "office"), ("style", "style"), ("text", "text"), ("table", "table"), ("draw", "drawing"), ("fo", "xsl-fo-compatible"), ("svg", "svg-compatible"))}


def _box(name, left, top):
	return (f'<draw:frame draw:style-name="Box" draw:name="{name}" text:anchor-type="paragraph" svg:x="{left}in" svg:y="{top}in" svg:width="2in" svg:height="0.6in" draw:z-index="0">'
		f"<draw:text-box><text:p>Inside {name}</text:p></draw:text-box></draw:frame>")


def write(path):
	cells = "".join(f'<table:table-cell office:value-type="string"><text:p>Cell {number} says something that ends as a sentence does.</text:p></table:table-cell>' for number in (1, 2))
	content = [
		'<text:p text:style-name="Middle">Foxes and Dogs</text:p>', '<text:h text:style-name="Heading_20_1" text:outline-level="1">Introduction</text:h>',
		f"<text:p>{_box('Note', 1, 0.2)}{_box('Remark', 2, 0.4)}{BODY * 3}</text:p>", "<text:p>Sam Example</text:p>", f"<text:p>{BODY * 40}</text:p>",
		'<text:list text:style-name="Points"><text:list-item><text:p>A point of the list, which ends as a sentence does.</text:p></text:list-item></text:list>',
		f'<table:table table:name="Wide" table:style-name="Wide"><table:table-column table:number-columns-repeated="2"/><table:table-row>{cells}</table:table-row></table:table>',
		f"<text:p>{BODY * 2}</text:p>", '<text:h text:style-name="Heading_20_1" text:outline-level="1">References</text:h>', *(f"<text:p>{source}</text:p>" for source in SOURCES)]
	with open(path, "w", encoding="utf-8") as f:
		f.write(f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document {" ".join(f'xmlns:{name}="{urn}"' for name, urn in _NAMES.items())} office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.text">
<office:font-face-decls><style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans'"/></office:font-face-decls>
<office:styles>
<style:default-style style:family="paragraph"><style:paragraph-properties fo:margin-bottom="0.1in"/><style:text-properties style:font-name="Liberation Sans" fo:font-size="11pt"/></style:default-style>
<style:style style:name="Standard" style:family="paragraph"/>
<style:style style:name="Heading_20_1" style:display-name="Heading 1" style:family="paragraph" style:parent-style-name="Standard" style:default-outline-level="1"><style:text-properties fo:font-size="18pt" fo:font-weight="bold"/></style:style>
</office:styles>
<office:automatic-styles>
<style:style style:name="Middle" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties fo:text-align="center"/></style:style>
<style:style style:name="Wide" style:family="table"><style:table-properties style:width="8in" table:align="left"/></style:style>
<style:style style:name="Box" style:family="graphic"><style:graphic-properties style:wrap="parallel" style:vertical-pos="from-top" style:vertical-rel="paragraph" style:horizontal-pos="from-left" style:horizontal-rel="paragraph" fo:border="0.01in solid #000000"/></style:style>
<text:list-style style:name="Points"><text:list-level-style-bullet text:level="1" text:bullet-char="-"/></text:list-style>
<style:page-layout style:name="Letter"><style:page-layout-properties fo:page-width="8.5in" fo:page-height="11in" fo:margin-top="0.75in" fo:margin-bottom="0.75in" fo:margin-left="0.75in" fo:margin-right="0.75in"/></style:page-layout>
</office:automatic-styles>
<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="Letter"/></office:master-styles>
<office:body><office:text>{"".join(content)}</office:text></office:body>
</office:document>
""")


def formats(path):
	"""What a paper saved again by LibreOffice says of itself: its fonts, its line spacings and its first-line indents."""
	with open(path, encoding="utf-8") as f:
		said = f.read()
	said = said[said.index("<office:automatic-styles"):]
	return {name: set(re.findall(rf'{name}="([^"]+)"', said)) for name in ("style:font-name", "fo:line-height", "fo:text-indent", "fo:margin-left")}
