# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Builds the pictures and documents of Phase 3 of docs/PLAN-chatbot.md from code in this file, so that no binary file is
kept in git: a photo with the date and the place it was taken in it, a picture of a sign with words on it, a drawn chart, a
drawn equation, a PDF of scanned pages (text and a drawing, with no text in the file), a PDF of one text page and one
scanned page, a Word document with a picture of words, a chart and equations, a PowerPoint presentation and an Excel
workbook with charts, and a LibreOffice text document with a chart and a formula. What each holds is in its constants,
so that the tests say what they look for. Used by tests/test_chatpics.py and tests/live_chatpics.py.
"""
import os

from PIL import Image, ImageDraw, ImageFont

import docbuild

# The photo: taken on 3 June 2025 at 14:05, at 51 degrees 30 minutes 26 seconds north and 0 degrees 7 minutes 39 seconds
# west (London).
PHOTO_TAKEN = "2025:06:03 14:05:00"
PHOTO_PLACE = ((51.0, 30.0, 26.0), "N", (0.0, 7.0, 39.0), "W")
SIGN_LINES = ("PLATFORM 4", "TRAINS TO OXFORD", "DEPART 10:45")
# The drawn chart: rainfall in millimetres by month.
CHART_TITLE = "Rainfall in mm"
CHART_BARS = (("Jan", 40), ("Feb", 55), ("Mar", 30), ("Apr", 70))
# The scanned pages: what is written on each, and what is drawn on the second.
SCAN_PAGES = (
	("Invoice 4471", "Total due: 318.40 dollars", "Pay by March 14, 2027"),
	("Delivery note", "Leave the parcel at the back door"),
)
# A chart with known values, for the plain code that works out the highest, the lowest and the trend.
SALES_TITLE = "Sales by quarter"
SALES_CATEGORIES = ("Q1", "Q2", "Q3", "Q4")
SALES_SERIES = (("North", (120, 150, 180, 210)), ("South", (90, 70, 60, 40)), ("East", (50, 80, 50, 80)))
# The equations of the Word document, in Office Math (OMML), and what each is.
M = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


def _run(text):
	return f"<m:r><m:t>{text}</m:t></m:r>"


QUADRATIC = (
	f"<m:oMath {M}>" + _run("x=") + "<m:f><m:num>" + _run("-b±") + "<m:rad><m:radPr><m:degHide m:val=\"1\"/></m:radPr>"
	"<m:deg/><m:e><m:sSup><m:e>" + _run("b") + "</m:e><m:sup>" + _run("2") + "</m:sup></m:sSup>" + _run("-4ac")
	+ "</m:e></m:rad></m:num><m:den>" + _run("2a") + "</m:den></m:f></m:oMath>")
SUM = (
	f"<m:oMath {M}><m:nary><m:naryPr><m:chr m:val=\"∑\"/></m:naryPr><m:sub>" + _run("i=1") + "</m:sub><m:sup>" + _run("n")
	+ "</m:sup><m:e>" + _run("i") + "</m:e></m:nary>" + _run("=") + "<m:f><m:num>" + _run("n")
	+ "<m:d><m:e>" + _run("n+1") + "</m:e></m:d></m:num><m:den>" + _run("2") + "</m:den></m:f></m:oMath>")
CUBE_ROOT = (
	f"<m:oMath {M}><m:rad><m:deg>" + _run("3") + "</m:deg><m:e>" + _run("27") + "</m:e></m:rad>" + _run("=3") + "</m:oMath>")
MATRIX = (
	f"<m:oMath {M}><m:d><m:dPr><m:begChr m:val=\"[\"/><m:endChr m:val=\"]\"/></m:dPr><m:e><m:m><m:mr><m:e>" + _run("1")
	+ "</m:e><m:e>" + _run("2") + "</m:e></m:mr><m:mr><m:e>" + _run("3") + "</m:e><m:e>" + _run("4")
	+ "</m:e></m:mr></m:m></m:e></m:d></m:oMath>")
SINE = (
	f"<m:oMath {M}><m:func><m:fName>" + _run("sin") + "</m:fName><m:e>" + _run("θ") + "</m:e></m:func>" + _run("=")
	+ "<m:f><m:num>" + _run("a") + "</m:num><m:den>" + _run("c") + "</m:den></m:f></m:oMath>")
LIMIT = (
	f"<m:oMath {M}><m:func><m:fName><m:limLow><m:e>" + _run("lim") + "</m:e><m:lim>" + _run("x→0")
	+ "</m:lim></m:limLow></m:fName><m:e><m:f><m:num>" + _run("sin x") + "</m:num><m:den>" + _run("x")
	+ "</m:den></m:f></m:e></m:func>" + _run("=1") + "</m:oMath>")
EQUATIONS = {"quadratic": QUADRATIC, "sum": SUM, "cube root": CUBE_ROOT, "matrix": MATRIX, "sine": SINE, "limit": LIMIT}


def _font(size):
	for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
		try:
			return ImageFont.truetype(name, size)
		except OSError:
			continue
	return ImageFont.load_default()


def photo(path):
	"""A photo with the date and the place it was taken in its own facts (EXIF), and a drawn red ball on grass."""
	image = Image.new("RGB", (640, 480), (90, 160, 70))
	draw = ImageDraw.Draw(image)
	draw.rectangle((0, 0, 640, 200), fill=(150, 200, 240))
	draw.ellipse((260, 260, 380, 380), fill=(210, 30, 30))
	exif = Image.Exif()
	exif[0x010F] = "VisionClaw test camera"
	exif.get_ifd(0x8769)[36867] = PHOTO_TAKEN
	gps = exif.get_ifd(0x8825)
	latitude, north, longitude, west = PHOTO_PLACE
	gps[1], gps[2], gps[3], gps[4] = north, latitude, west, longitude
	image.save(path, "JPEG", exif=exif, quality=90)
	return path


def sign(path):
	"""A picture of a sign with three lines of words on it."""
	image = Image.new("RGB", (900, 420), (20, 60, 140))
	draw = ImageDraw.Draw(image)
	font = _font(64)
	for at, line in enumerate(SIGN_LINES):
		draw.text((50, 40 + at * 120), line, font=font, fill="white")
	image.save(path)
	return path


def chartPicture(path):
	"""A bar chart drawn as a picture: a title, an axis title, a bar for each month with its value written above it."""
	image = Image.new("RGB", (900, 650), "white")
	draw = ImageDraw.Draw(image)
	draw.text((260, 20), CHART_TITLE, font=_font(44), fill="black")
	draw.line((120, 560, 860, 560), fill="black", width=3)
	draw.line((120, 120, 120, 560), fill="black", width=3)
	draw.text((10, 300), "mm", font=_font(30), fill="black")
	for at, (month, value) in enumerate(CHART_BARS):
		left = 170 + at * 170
		top = 560 - value * 5
		draw.rectangle((left, top, left + 100, 560), fill=(40, 90, 200))
		draw.text((left + 25, top - 40), str(value), font=_font(30), fill="black")
		draw.text((left + 20, 575), month, font=_font(30), fill="black")
	image.save(path)
	return path


def equationPicture(path):
	"""An equation drawn as a picture: a squared plus b squared equals c squared."""
	image = Image.new("RGB", (700, 220), "white")
	draw = ImageDraw.Draw(image)
	big, small = _font(80), _font(44)
	x = 60
	for base, power in (("a", "2"), (" + b", "2"), (" = c", "2")):
		draw.text((x, 70), base, font=big, fill="black")
		x += int(draw.textlength(base, font=big))
		draw.text((x + 4, 50), power, font=small, fill="black")
		x += int(draw.textlength(power, font=small)) + 10
	image.save(path)
	return path


def _scanPage(lines, figure=False):
	image = Image.new("RGB", (1240, 1754), "white")
	draw = ImageDraw.Draw(image)
	font = _font(48)
	for at, line in enumerate(lines):
		draw.text((100, 150 + at * 110), line, font=font, fill="black")
	if figure:
		# A drawing no OCR reads: a house, a box with a roof, far below the words.
		draw.rectangle((400, 900, 840, 1300), outline="black", width=8)
		draw.polygon(((380, 900), (620, 700), (860, 900)), outline="black", width=8)
		draw.rectangle((580, 1100, 660, 1300), outline="black", width=8)
	return image


def scannedPdf(path):
	"""A PDF of two scanned pages: pictures of pages, with no text in the file. The second has a drawing below its words."""
	first = _scanPage(SCAN_PAGES[0])
	second = _scanPage(SCAN_PAGES[1], figure=True)
	first.save(path, "PDF", resolution=150, save_all=True, append_images=[second])
	return path


# A scan at a low resolution: its stored picture is too small to read from (media.PAGE_SIDE), so the chat has Windows' own
# PDF renderer make a picture of the page.
SMALL_SCAN_LINES = ("Receipt 9902", "Two coffees: 7.80", "Total: 12.35", "Thank you")


def smallScan(path):
	"""A PDF of one scanned page, stored as a picture of 420 by 594 pixels: words, and a circle drawn below them."""
	image = Image.new("RGB", (420, 594), "white")
	draw = ImageDraw.Draw(image)
	font = _font(30)
	for at, line in enumerate(SMALL_SCAN_LINES):
		draw.text((30, 40 + at * 60), line, font=font, fill="black")
	draw.ellipse((150, 380, 270, 500), outline="black", width=4)
	image.save(path, "PDF", resolution=50.0)
	return path


def mixedPdf(path):
	"""A PDF of pages of text and a scanned page (docbuild's own, made by hand)."""
	docbuild.pdf(path)
	return path


def _chartRels():
	return docbuild.chartXml(SALES_TITLE, "barChart", list(SALES_SERIES), list(SALES_CATEGORIES))


def docxWithPictures(path, picture):
	"""A Word document with a picture of words (its file given), a chart of known values, and six equations."""
	ns = docbuild.NS_DOC
	body = '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Results</w:t></w:r></w:p>'
	body += '<w:p><w:r><w:t>The sign at the station:</w:t></w:r></w:p>'
	body += ('<w:p><w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="914400"/><wp:docPr id="1" name="Picture 1" '
		'descr="The station sign"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
		'<pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="Picture 1" descr="The station sign"/><pic:cNvPicPr/></pic:nvPicPr>'
		'<pic:blipFill><a:blip r:embed="rIdImage"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm>'
		'<a:off x="0" y="0"/><a:ext cx="914400" cy="914400"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
		'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
	body += ('<w:p><w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="914400"/><wp:docPr id="4" name="Picture 2"/><a:graphic>'
		'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
		'<pic:cNvPr id="4" name="Picture 2"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rIdGrey"/>'
		'</pic:blipFill><pic:spPr/></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
	body += ('<w:p><w:r><w:drawing><wp:inline><wp:extent cx="5486400" cy="3200400"/><wp:docPr id="2" name="Chart 1"/><a:graphic>'
		'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart r:id="rIdChart"/></a:graphicData>'
		'</a:graphic></wp:inline></w:drawing></w:r></w:p>')
	body += '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Formulas</w:t></w:r></w:p>'
	for _name, omml in EQUATIONS.items():
		body += f"<w:p><m:oMathPara>{omml}</m:oMathPara></w:p>"
	styles = (docbuild.DECL + f'<w:styles {docbuild.W}><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>'
		'<w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style></w:styles>')
	main = "application/vnd.openxmlformats-officedocument.wordprocessingml"
	with open(picture, "rb") as handle:
		pictureBytes = handle.read()
	parts = {
		"[Content_Types].xml": docbuild.types(docbuild._DEFAULTS, [
			("/word/document.xml", f"{main}.document.main+xml"), ("/word/styles.xml", f"{main}.styles+xml"),
			("/word/charts/chart1.xml", docbuild.CHART_TYPE)]),
		"_rels/.rels": docbuild.rels(("rId1", "officeDocument", "word/document.xml")),
		"word/document.xml": docbuild.DECL + f"<w:document {ns}><w:body>{body}</w:body></w:document>",
		"word/_rels/document.xml.rels": docbuild.rels(
			("rIdStyles", "styles", "styles.xml"), ("rIdChart", "chart", "charts/chart1.xml"),
			("rIdImage", "image", "media/image1.png"), ("rIdGrey", "image", "media/image2.png")),
		"word/styles.xml": styles,
		"word/charts/chart1.xml": _chartRels(),
		"word/media/image1.png": pictureBytes,
		"word/media/image2.png": docbuild.PNG,
	}
	return docbuild.writeZip(path, parts)


def every(folder):
	"""Every picture and document of Phase 3 in folder: {key: path}."""
	os.makedirs(folder, exist_ok=True)
	made = {
		"photo": photo(os.path.join(folder, "Beach day.jpg")),
		"sign": sign(os.path.join(folder, "Station sign.png")),
		"chartPicture": chartPicture(os.path.join(folder, "Rainfall chart.png")),
		"equationPicture": equationPicture(os.path.join(folder, "Pythagoras.png")),
		"scanned": scannedPdf(os.path.join(folder, "Scanned invoice.pdf")),
		"mixed": mixedPdf(os.path.join(folder, "Mixed pages.pdf")),
		"smallScan": smallScan(os.path.join(folder, "Small scan.pdf")),
		"pptx": docbuild.pptx(os.path.join(folder, "Points talk.pptx")),
		"xlsx": docbuild.xlsx(os.path.join(folder, "Spending.xlsx")),
		"odt": docbuild.odt(os.path.join(folder, "My garden.odt")),
	}
	made["docx"] = docxWithPictures(os.path.join(folder, "Results report.docx"), made["sign"])
	return made
