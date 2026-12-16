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


# --- What a chart's own numbers say, worked out by plain code (Phase 3 of docs/PLAN-chatbot.md) ---
# Every number said comes from the chart's own data; the highest, the lowest and the way a series goes are worked out
# here, never asked of a model.

LEVEL = "level"
RISES = "rises"
FALLS = "falls"
UP_DOWN_HIGHER = "up and down, higher"
UP_DOWN_LOWER = "up and down, lower"
UP_DOWN_SAME = "up and down, the same"
_SHARES = ("pie", "doughnut")


class SeriesFacts:
	"""What one series of a chart says: its numbers by category, the highest and the lowest with every category that
	has them, its first and last, and the way it goes (one of LEVEL, RISES, FALLS, UP_DOWN_*; None for fewer than two
	numbers)."""

	def __init__(self, name, points):
		self.name = name
		self.points = points
		numbers = [(category, value) for category, value in points if value is not None]
		self.count = len(numbers)
		self.highest = self.lowest = self.first = self.last = None
		self.trend = None
		if not numbers:
			return
		top = max(value for _category, value in numbers)
		bottom = min(value for _category, value in numbers)
		self.highest = (top, [category for category, value in numbers if value == top])
		self.lowest = (bottom, [category for category, value in numbers if value == bottom])
		self.first, self.last = numbers[0], numbers[-1]
		if len(numbers) < 2:
			return
		values = [value for _category, value in numbers]
		steps = [after - before for before, after in zip(values, values[1:])]
		if all(step == 0 for step in steps):
			self.trend = LEVEL
		elif all(step >= 0 for step in steps):
			self.trend = RISES
		elif all(step <= 0 for step in steps):
			self.trend = FALLS
		elif values[-1] > values[0]:
			self.trend = UP_DOWN_HIGHER
		elif values[-1] < values[0]:
			self.trend = UP_DOWN_LOWER
		else:
			self.trend = UP_DOWN_SAME


def _categories(chart):
	length = max([len(chart.categories)] + [len(values) for _name, values in chart.series])
	return [(chart.categories[at] if at < len(chart.categories) and chart.categories[at] else str(at + 1)) for at in range(length)]


def seriesFacts(chart):
	"""The facts of every series of a chart, in its order."""
	categories = _categories(chart)
	facts = []
	for at, (name, values) in enumerate(chart.series):
		points = [(category, values[index] if index < len(values) else None) for index, category in enumerate(categories)]
		facts.append(SeriesFacts(name or f"Series {at + 1}", points))
	return facts


def _and(words):
	words = list(words)
	if len(words) <= 1:
		return "".join(words)
	return ", ".join(words[:-1]) + " and " + words[-1]


def overall(chart):
	"""The highest and the lowest number of the whole chart, each with every (series, category) that has it; None for a
	chart without numbers."""
	numbers = []
	for facts in seriesFacts(chart):
		numbers.extend((value, facts.name, category) for category, value in facts.points if value is not None)
	if not numbers:
		return None
	top = max(value for value, _name, _category in numbers)
	bottom = min(value for value, _name, _category in numbers)
	return ((top, [(name, category) for value, name, category in numbers if value == top]),
		(bottom, [(name, category) for value, name, category in numbers if value == bottom]))


def _where(chart, pairs):
	if len(chart.series) == 1:
		return "in " + _and(category for _name, category in pairs)
	return _and(f"{name} in {category}" for name, category in pairs)


def extremesText(chart):
	"""The highest and the lowest number of the whole chart, in two sentences."""
	found = overall(chart)
	if found is None:
		return "The chart has no numbers."
	(top, highs), (bottom, lows) = found
	return (f"The highest value is {model.number(top)}, {_where(chart, highs)}. "
		f"The lowest value is {model.number(bottom)}, {_where(chart, lows)}.")


def trendText(facts):
	"""The way one series goes, in words; "" for fewer than two numbers."""
	if facts.trend is None:
		return ""
	firstCategory, firstValue = facts.first
	lastCategory, _lastValue = facts.last
	if facts.trend == LEVEL:
		return f"it stays at {model.number(firstValue)}"
	if facts.trend == RISES:
		return f"it rises from {firstCategory} to {lastCategory}"
	if facts.trend == FALLS:
		return f"it falls from {firstCategory} to {lastCategory}"
	if facts.trend == UP_DOWN_HIGHER:
		return "it goes up and down, ending higher than it began"
	if facts.trend == UP_DOWN_LOWER:
		return "it goes up and down, ending lower than it began"
	return "it goes up and down, ending where it began"


def seriesText(chart, facts):
	"""One sentence for a series: its highest, its lowest and, but for a pie, the way it goes."""
	if not facts.count:
		return f"{facts.name}: it has no numbers."
	top, highs = facts.highest
	bottom, lows = facts.lowest
	parts = [f"highest {model.number(top)} in {_and(highs)}"]
	if facts.count > 1:
		parts.append(f"lowest {model.number(bottom)} in {_and(lows)}")
	if chart.kind not in _SHARES:
		trend = trendText(facts)
		if trend:
			parts.append(trend)
	return f"{facts.name}: " + "; ".join(parts) + "."


def _share(value, total):
	share = round(value * 100.0 / total, 1)
	return f"{int(share)}" if share == int(share) else f"{share}"


def categoryLines(chart):
	"""A line for every category with each series' number; for a pie, each slice's number and its share in percent."""
	facts = seriesFacts(chart)
	categories = _categories(chart)
	lines = []
	if chart.kind in _SHARES and len(facts) == 1:
		total = sum(value for _category, value in facts[0].points if value is not None and value > 0)
		for category, value in facts[0].points:
			if value is None:
				lines.append(f"{category}: no value")
			elif total > 0 and value >= 0:
				lines.append(f"{category}: {model.number(value)} ({_share(value, total)} percent)")
			else:
				lines.append(f"{category}: {model.number(value)}")
		return lines
	for index, category in enumerate(categories):
		parts = []
		for one in facts:
			value = one.points[index][1]
			parts.append(f"{one.name} {'no value' if value is None else model.number(value)}")
		lines.append(f"{category}: " + "; ".join(parts))
	return lines


def chartAnswer(chart, fileName=""):
	"""Everything a chart's own data says, from its numbers: what it is, a line for each category, a sentence for each
	series, and its highest and lowest. Said to be from the chart's data."""
	if not chart.series:
		return "From the chart's data: " + chart.summary() + " It stores no numbers."
	lines = ["From the chart's data: " + chart.summary()]
	lines.extend(categoryLines(chart))
	facts = seriesFacts(chart)
	lines.extend(seriesText(chart, one) for one in facts)
	if len(facts) > 1:
		lines.append(extremesText(chart))
	return "\n".join(lines)


def chartMarkdown(chart):
	"""The chart's data as a Markdown table, for a page."""
	rows = chart.rows()
	if not rows:
		return ""
	escape = lambda cell: str(cell).replace("|", "\\|")  # noqa: E731
	lines = ["| " + " | ".join(escape(cell) for cell in rows[0]) + " |", "|" + " --- |" * len(rows[0])]
	lines.extend("| " + " | ".join(escape(cell) for cell in row) + " |" for row in rows[1:])
	return "\n".join(lines)
