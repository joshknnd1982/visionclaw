# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""Tables for the tests of Group 8a, idea 6 (the tables of a picture, a PDF or a document put into a spreadsheet), built by
hand so that every cell is known exactly: a PDF whose pages are text placed word by word (a heading, a paragraph, a table
of four columns with a Total row, a second table further down, and a page's number at its foot), as a word processor's PDF
places them, and pictures of tables drawn with PIL, with the words OCR is taught for each."""
import os

import docbuild

PAGE_POINTS = (612, 792)


def _shown(text):
	"""A text shown with Tj, or, given as a list of pieces and numbers, a few letters at a time with TJ, the numbers moving
	the next piece in thousandths of the font's size (as many programs write kerned text)."""
	if isinstance(text, (list, tuple)):
		return "[" + " ".join(docbuild._pdfString(piece) if isinstance(piece, str) else str(piece) for piece in text) + "] TJ"
	return f"{docbuild._pdfString(text)} Tj"


def pdfText(path, pages):
	"""A PDF of text pages. pages: a list of pages, each a list of (text, x, y, size) placed with its own text matrix, in
	points from the page's lower left corner (as PDF measures them); None for a page that is only a picture (scanned)."""
	objects = []

	def add(body):
		objects.append(body)
		return len(objects)

	catalog = add(None)
	pagesNumber = add(None)
	font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
	image = add(("<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>",
		b"\x80"))
	kids = []
	for words in pages:
		if words is None:
			stream = "q 400 0 0 500 100 150 cm /Im1 Do Q"
		else:
			stream = "BT " + " ".join(f"/F1 {size} Tf 1 0 0 1 {x} {y} Tm {_shown(text)}" for text, x, y, size in words) + " ET"
		data = stream.encode("cp1252")
		content = add(("<< /Length %d >>" % len(data), data))
		number = add(f"<< /Type /Page /Parent {pagesNumber} 0 R /MediaBox [0 0 {PAGE_POINTS[0]} {PAGE_POINTS[1]}] "
			f"/Resources << /Font << /F1 {font} 0 R >> /XObject << /Im1 {image} 0 R >> >> /Contents {content} 0 R >>")
		kids.append(number)
	objects[catalog - 1] = f"<< /Type /Catalog /Pages {pagesNumber} 0 R >>"
	objects[pagesNumber - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{kid} 0 R' for kid in kids)}] /Count {len(kids)} >>"
	out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
	offsets = []
	for number, body in enumerate(objects, 1):
		offsets.append(len(out))
		out += f"{number} 0 obj\n".encode("ascii")
		if isinstance(body, tuple):
			head, data = body
			out += head.encode("latin-1") + b"\nstream\n" + data + b"\nendstream"
		else:
			out += body.encode("latin-1")
		out += b"\nendobj\n"
	xref = len(out)
	out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")
	for offset in offsets:
		out += f"{offset:010d} 00000 n \n".encode("ascii")
	out += f"trailer\n<< /Size {len(objects) + 1} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
	if path:
		with open(path, "wb") as handle:
			handle.write(bytes(out))
	return bytes(out)


def tableWords(rows, left, top, columns, pitch=18, size=11):
	"""The words of a table's rows placed in columns: (text, x, y, size) for each cell, each row pitch points below the
	one before. columns: each column's left edge, in points from the page's left."""
	placed = []
	for at, row in enumerate(rows):
		y = top - at * pitch
		for col, text in enumerate(row):
			if text:
				placed.append((text, left + columns[col], y, size))
	return placed


# The statement of a page with two tables: what the tests expect to read back.
COSTS = [["Month", "Seeds", "Water", "Total"], ["January", "$12.50", "$4.00", "$16.50"], ["February", "$8.00", "$4.25", "$12.25"],
	["March", "$120.00", "$6.10", "$126.10"], ["Total", "$140.50", "$14.35", "$154.85"]]
VISITS = [["Day", "Visitors"], ["Saturday", "41"], ["Sunday", "37"]]


def statementPages():
	"""The words of a two-page statement: page 1 a heading, a paragraph, the table of costs and its Total row, a second
	heading and a table of visits, and its number at the foot; page 2 only a paragraph."""
	first = [("Garden accounts", 72, 720, 20), ("These are the costs of the garden for the year, by month.", 72, 690, 11),
		("Costs", 72, 655, 16)]
	first += tableWords(COSTS, 72, 630, (0, 120, 220, 320))
	first += [("Visits", 72, 520, 16)]
	first += tableWords(VISITS, 72, 495, (0, 120))
	first += [("Page 1", 290, 40, 9)]
	second = [("The garden is open every weekend from April to October.", 72, 720, 11), ("Page 2", 290, 40, 9)]
	return [first, second]


def statement(path):
	return pdfText(path, statementPages())


if __name__ == "__main__":
	import sys
	statement(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.getcwd(), "statement.pdf"))
