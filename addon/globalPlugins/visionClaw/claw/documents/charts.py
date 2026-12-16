# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a chart an office program made, read from the chart's own data, never from its picture: its kind, its
# title, the titles of its axes, the names of its series and categories, and the numbers the program last stored for
# it. Word, PowerPoint and Excel keep a chart as DrawingML (a part chartN.xml); LibreOffice keeps it as an object with
# a small table of its own. No model reads a chart's numbers. No NVDA imports.

from . import model
from .safezip import localName

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_KINDS = {
	"barChart": "bar", "bar3DChart": "bar", "lineChart": "line", "line3DChart": "line", "pieChart": "pie",
	"pie3DChart": "pie", "ofPieChart": "pie", "doughnutChart": "doughnut", "areaChart": "area", "area3DChart": "area",
	"scatterChart": "scatter", "radarChart": "radar", "bubbleChart": "bubble", "stockChart": "stock",
	"surfaceChart": "surface", "surface3DChart": "surface",
}


def _all(node, name):
	return [child for child in node.iter() if localName(child.tag) == name]


def _first(node, name):
	for child in node.iter():
		if localName(child.tag) == name:
			return child
	return None


def _text(node):
	"""The text of a title: rich text runs, or a cached reference."""
	if node is None:
		return ""
	runs = [child.text or "" for child in node.iter(f"{{{A}}}t")]
	if runs:
		return " ".join("".join(runs).split())
	values = [child.text or "" for child in node.iter(f"{{{C}}}v")]
	return " ".join(" ".join(values).split())


def _cache(node):
	"""The points a series stores for a reference: a list, with None where a point is missing."""
	if node is None:
		return []
	cache = None
	for name in ("numCache", "strCache", "numLit", "strLit"):
		cache = _first(node, name)
		if cache is not None:
			break
	if cache is None:
		return []
	count = cache.find(f"{{{C}}}ptCount")
	size = int(count.get("val", "0")) if count is not None and count.get("val", "").isdigit() else 0
	points = {}
	for point in cache.findall(f"{{{C}}}pt"):
		index = point.get("idx", "")
		value = point.find(f"{{{C}}}v")
		if index.isdigit() and value is not None:
			points[int(index)] = value.text or ""
	size = max([size] + [index + 1 for index in points])
	return [points.get(at) for at in range(min(size, model.MAX_REPEAT * 10))]


def _number(text):
	if text is None:
		return None
	try:
		value = float(text)
	except ValueError:
		return None
	return int(value) if value == int(value) and abs(value) < 1e15 else value


def ooxml(root):
	"""A DrawingML chart part (c:chartSpace) as a model.Chart."""
	chart = root.find(f"{{{C}}}chart")
	if chart is None:
		return model.Chart()
	title = _text(chart.find(f"{{{C}}}title"))
	kind, series, categories = "", [], []
	plot = chart.find(f"{{{C}}}plotArea")
	if plot is not None:
		for group in plot:
			name = localName(group.tag)
			if name not in _KINDS:
				continue
			kind = kind or _KINDS[name]
			direction = group.find(f"{{{C}}}barDir")
			if name.startswith("bar") and direction is not None and direction.get("val") == "col":
				kind = "column" if kind == "bar" else kind
			for ser in group.findall(f"{{{C}}}ser"):
				label = ser.find(f"{{{C}}}tx")
				serName = _text(label) if label is not None else ""
				cats = _cache(ser.find(f"{{{C}}}cat")) or _cache(ser.find(f"{{{C}}}xVal"))
				values = _cache(ser.find(f"{{{C}}}val")) or _cache(ser.find(f"{{{C}}}yVal"))
				if cats and not categories:
					categories = [text or "" for text in cats]
				series.append((serName, [_number(value) for value in values]))
		axes = []
		for axis in plot:
			if localName(axis.tag) in ("catAx", "valAx", "dateAx", "serAx"):
				words = _text(axis.find(f"{{{C}}}title"))
				if words:
					axes.append(words)
	else:
		axes = []
	if not title and len(series) == 1 and series[0][0]:
		# A chart of one series without a title of its own shows the series' name as its title.
		title = series[0][0] if chart.find(f"{{{C}}}autoTitleDeleted") is None or \
			chart.find(f"{{{C}}}autoTitleDeleted").get("val") in ("0", "false") else ""
	return model.Chart(kind, title, series, categories, axes)


CHART = "urn:oasis:names:tc:opendocument:xmlns:chart:1.0"
TABLE = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"


def _odfText(node):
	return " ".join("".join(node.itertext()).split()) if node is not None else ""


def odf(root):
	"""A LibreOffice chart object's content (office:document-content with chart:chart) as a model.Chart: its kind,
	title, axes' titles and the small table it keeps its data in, series in its columns."""
	chart = next(iter(root.iter(f"{{{CHART}}}chart")), None)
	if chart is None:
		return model.Chart()
	kind = chart.get(f"{{{CHART}}}class", "").split(":")[-1]
	title = _odfText(chart.find(f"{{{CHART}}}title"))
	axes = [_odfText(axis.find(f"{{{CHART}}}title")) for axis in chart.iter(f"{{{CHART}}}axis")]
	axes = [words for words in axes if words]
	rows = []
	table = next(iter(chart.iter(f"{{{TABLE}}}table")), None)
	if table is not None:
		for row in table.iter(f"{{{TABLE}}}table-row"):
			cells = []
			for cell in row:
				if localName(cell.tag) not in ("table-cell", "covered-table-cell"):
					continue
				value = cell.get(f"{{{OFFICE}}}value")
				cells.append(value if value is not None else _odfText(cell))
			rows.append(cells)
	series, categories = [], []
	if rows:
		header = rows[0][1:]
		body = rows[1:]
		categories = [row[0] if row else "" for row in body]
		for at, name in enumerate(header, 1):
			series.append((name, [_number(row[at]) if at < len(row) else None for row in body]))
	if kind == "bar":
		vertical = any(node.get(f"{{{CHART}}}vertical") == "true" for node in root.iter() if f"{{{CHART}}}vertical" in node.attrib)
		kind = "bar" if vertical else "column"
	return model.Chart(kind, title, series, categories, axes)
