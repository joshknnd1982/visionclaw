# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - LibreOffice Writer with the same parts Microsoft Word gives to a program, so that doctools.py, which was
# written for Word's interface, formats and measures a document in Writer with nothing in it changed. This file is a program of
# its own: onlinux/writer.py runs it with the Python LibreOffice was built with, because only that one can load LibreOffice's
# interface (UNO). It imports nothing of VisionClaw. It is asked over standard input, one line of JSON at a time:
#   {"on": 0, "do": "get", "name": "Content"} -> {"object": 3}   or {"value": ...} or {"error": "..."}
#   {"on": 3, "do": "set", "name": "...", "to": 1}, {"on": 2, "do": "call", "name": "Item", "with": [1]}
# The first line says {"title": ...}, that of the window the user is in. Object 0 is the document in front, 1 the application. Only what the classes here offer can be asked for.
#
# LibreOffice's interface was read on 2026-12-31 in its own description, api.libreoffice.org: com.sun.star.text (TextDocument,
# TextViewCursor, TextTable, BaseFrameProperties, HoriOrientation, VertOrientation, RelOrientation), com.sun.star.style
# (ParagraphProperties, CharacterProperties, PageProperties, LineSpacing, ParagraphAdjust), com.sun.star.document.XUndoManager,
# com.sun.star.beans.XPropertyState. Lengths there are hundredths of a millimetre, Word's are points.
#
# A page style that is changed through this interface empties LibreOffice's list of what can be undone, the user's own steps
# too (tried with LibreOffice 26 on 2026-12-31). So the margins are set with the commands of LibreOffice's sidebar, which can be
# undone: PageLRMargin and PageULMargin, with the names svx/sdi/svx.sdi and svxitems.sdi give their parts.

import sys

if __name__ == "__main__" and sys.path and sys.path[0].endswith("onlinux"):
	del sys.path[0]  # nothing that lies beside this file is to be taken for a module of Python's

import contextlib
import json

POINT = 2540 / 72.0
UNDEFINED = 9999999
BODY_TEXT = 10
# Word's numbers and LibreOffice's words for the same.
ALIGNMENTS = {"LEFT": 0, "CENTER": 1, "RIGHT": 2, "BLOCK": 3, "STRETCH": 3}
SPACINGS = {0: 100, 1: 150, 2: 200}
MULTIPLE = 5
TEXT_BOX, PICTURE, DRAWN = 17, 13, 1
MOST_LINES = 500
MARGINS = {"LeftMargin": ("PageLRMargin", "Left"), "RightMargin": ("PageLRMargin", "Right"), "TopMargin": ("PageULMargin", "Upper"), "BottomMargin": ("PageULMargin", "Lower")}
SAME_MEASURES = {"Times New Roman": "Liberation Serif", "Arial": "Liberation Sans", "Courier New": "Liberation Mono", "Calibri": "Carlito", "Cambria": "Caladea"}


def points(length):
	return length / POINT


def length(value):
	return int(round(float(value) * POINT))


class Part:
	"""Something of Word's interface. A member is a property or a method of the class; its name begins with a capital."""

	def __init__(self, writer):
		self._writer = writer


class Collection(Part):
	def __init__(self, writer, items):
		super().__init__(writer)
		self._items = items

	@property
	def Count(self):
		return len(self._items)

	def Item(self, index):
		if not 1 <= int(index) <= len(self._items):
			raise IndexError("There is no such one.")
		return self._items[int(index) - 1]


class Where(Part):
	"""Settings of a stretch of text, or of several stretches."""

	def __init__(self, writer, cursors):
		super().__init__(writer)
		self._cursors = cursors

	def _read(self, name):
		"""The value all of the text has, or None where it has several."""
		found = []
		for cursor in self._cursors:
			if str(cursor.getPropertyState(name).value) == "AMBIGUOUS_VALUE":
				return None
			value = cursor.getPropertyValue(name)
			if value is None or found and value != found[0]:
				return None
			found.append(value)
		return found[0] if found else None

	def _write(self, name, value):
		for cursor in self._cursors:
			cursor.setPropertyValue(name, value)

	def _length(self, name):
		value = self._read(name)
		return UNDEFINED if value is None else points(value)


class Font(Where):
	@property
	def Name(self):
		return self._read("CharFontName") or ""

	@Name.setter
	def Name(self, value):
		self._write("CharFontName", str(value))

	@property
	def Size(self):
		value = self._read("CharHeight")
		return UNDEFINED if value is None else float(value)

	@Size.setter
	def Size(self, value):
		self._write("CharHeight", float(value))


class ParagraphFormat(Where):
	@property
	def LineSpacingRule(self):
		value = self._read("ParaLineSpacing")
		if value is None:
			return UNDEFINED
		return next((rule for rule, height in SPACINGS.items() if value.Mode == 0 and value.Height == height), MULTIPLE)

	@LineSpacingRule.setter
	def LineSpacingRule(self, rule):
		self._write("ParaLineSpacing", self._writer.spacing(SPACINGS[int(rule)]))

	SpaceBefore = property(lambda self: self._length("ParaTopMargin"), lambda self, value: self._write("ParaTopMargin", length(value)))
	SpaceAfter = property(lambda self: self._length("ParaBottomMargin"), lambda self, value: self._write("ParaBottomMargin", length(value)))
	LeftIndent = property(lambda self: self._length("ParaLeftMargin"), lambda self, value: self._write("ParaLeftMargin", length(value)))

	@property
	def FirstLineIndent(self):
		return self._length("ParaFirstLineIndent")

	@FirstLineIndent.setter
	def FirstLineIndent(self, value):
		self._write("ParaIsAutoFirstLineIndent", False)
		self._write("ParaFirstLineIndent", length(value))

	@property
	def Alignment(self):
		value = self._read("ParaAdjust")
		if value is None:
			return UNDEFINED
		return ALIGNMENTS.get(self._writer.adjust(value), 0)

	@Alignment.setter
	def Alignment(self, value):
		self._write("ParaAdjust", self._writer.adjusted(next(name for name, number in ALIGNMENTS.items() if number == int(value))))


class ListFormat(Part):
	def __init__(self, writer, paragraph):
		super().__init__(writer)
		self._paragraph = paragraph

	@property
	def ListType(self):
		return 1 if self._paragraph.getPropertyValue("ListId") and self._paragraph.getPropertyValue("NumberingIsNumber") else 0


class Range(Part):
	"""Some of the document's paragraphs, by their numbers counted from 0: start up to, not with, end. Where both are the same,
	it is the place at the end of the document. `selected` and `anchor` are stretches of text of LibreOffice's own."""

	def __init__(self, writer, start, end, cursors=None, words=None):
		super().__init__(writer)
		self._start, self._end, self._cursors, self._words = start, end, cursors, words

	Start = property(lambda self: self._start)
	End = property(lambda self: self._end)

	def _where(self):
		if self._cursors is None:
			self._cursors = self._writer.cursors(self._start, self._end)
		return self._cursors

	@property
	def Text(self):
		if self._words is not None:
			return self._words
		return "\r".join(self._writer.paragraphs[number].text for number in range(self._start, min(self._end, len(self._writer.paragraphs))))

	Font = property(lambda self: Font(self._writer, self._where()))
	ParagraphFormat = property(lambda self: ParagraphFormat(self._writer, self._where()))
	ListFormat = property(lambda self: ListFormat(self._writer, self._writer.paragraphs[self._start].found))

	def Information(self, kind):
		"""The page of its end 3, the place on the page across 5 and down 6, the line on the page 10, whether it is in a table 12."""
		if kind == 12:
			return self._writer.paragraphs[self._start].table
		place = self._cursors[0] if self._cursors else self._writer.endOfText()
		return self._writer.at(place, int(kind))


class Paragraph(Part):
	def __init__(self, writer, number):
		super().__init__(writer)
		self._number, self._found = number, writer.paragraphs[number].found

	Range = property(lambda self: Range(self._writer, self._number, self._number + 1))

	@property
	def _format(self):
		return ParagraphFormat(self._writer, [self._found])

	@property
	def OutlineLevel(self):
		return int(self._found.getPropertyValue("OutlineLevel")) or BODY_TEXT

	Alignment = property(lambda self: self._format.Alignment)

	@property
	def FirstLineIndent(self):
		return self._format.FirstLineIndent

	@FirstLineIndent.setter
	def FirstLineIndent(self, value):
		self._format.FirstLineIndent = value


class PageSetup(Part):
	"""The page, of every page style the document uses. Word measures a margin to the text; in LibreOffice a header or a footer
	stands between the margin and the text, so it is counted in."""

	SIDES = {"TopMargin": ("HeaderIsOn", "HeaderHeight"), "BottomMargin": ("FooterIsOn", "FooterHeight"), "LeftMargin": None, "RightMargin": None}

	def _between(self, style, side):
		extra = self.SIDES[side]
		return style.getPropertyValue(extra[1]) if extra and style.getPropertyValue(extra[0]) else 0

	def _get(self, side):
		found = {style.getPropertyValue(side) + (self._between(style, side) if side in self.SIDES else 0) for style in self._writer.pageStyles()}
		return points(found.pop()) if len(found) == 1 else UNDEFINED

	def _set(self, side, value):
		for style in self._writer.pageStyles():
			self._writer.setMargin(style, side, max(0, length(value) - self._between(style, side)))

	TopMargin = property(lambda self: self._get("TopMargin"), lambda self, value: self._set("TopMargin", value))
	BottomMargin = property(lambda self: self._get("BottomMargin"), lambda self, value: self._set("BottomMargin", value))
	LeftMargin = property(lambda self: self._get("LeftMargin"), lambda self, value: self._set("LeftMargin", value))
	RightMargin = property(lambda self: self._get("RightMargin"), lambda self, value: self._set("RightMargin", value))
	PageWidth = property(lambda self: self._get("Width"))
	PageHeight = property(lambda self: self._get("Height"))


class Shape(Part):
	"""A floating thing. Its place is told as Word tells it: a number of points, or a word for a place, and from where."""

	# LibreOffice's HoriOrientation and VertOrientation, and RelOrientation for what both are measured from.
	ACROSS = {1: -999996, 2: -999995, 3: -999998}
	DOWN = {1: -999999, 2: -999995, 3: -999997}
	PAGE, PAGE_TEXT = 7, 8

	def __init__(self, writer, found):
		super().__init__(writer)
		self._found = found

	@property
	def Name(self):
		return self._writer.nameOf(self._found)

	@property
	def Type(self):
		# A frame, the text box that is drawn, and a shape that has text in it.
		if self._found.supportsService("com.sun.star.text.TextFrame") or self._found.supportsService("com.sun.star.drawing.TextShape") or self._writer.asked(self._found, "TextBox"):
			return TEXT_BOX
		if self._found.supportsService("com.sun.star.text.TextGraphicObject") or self._found.supportsService("com.sun.star.drawing.GraphicObjectShape"):
			return PICTURE
		return DRAWN

	Width = property(lambda self: points(self._found.getSize().Width))
	Height = property(lambda self: points(self._found.getSize().Height))
	Anchor = property(lambda self: Range(self._writer, 0, 0, [self._found.getAnchor()]))

	def _place(self, which, words):
		orient = self._found.getPropertyValue(which + "Orient")
		if orient == 0:
			return points(self._found.getPropertyValue(which + "OrientPosition"))
		# At the top or the left of the paragraph: that is where the paragraph begins.
		return 0.0 if orient == (1 if which == "Vert" else 3) and self._relation(which) not in (self.PAGE, self.PAGE_TEXT) else float(words.get(orient, UNDEFINED))

	def _relation(self, which):
		return self._found.getPropertyValue(which + "OrientRelation")

	Left = property(lambda self: self._place("Hori", self.ACROSS))
	Top = property(lambda self: self._place("Vert", self.DOWN))

	@property
	def RelativeHorizontalPosition(self):
		# The page 1, its text 0, a column 2, the character it is anchored to 3.
		return {self.PAGE: 1, self.PAGE_TEXT: 0, 2: 3}.get(self._relation("Hori"), 2)

	@property
	def RelativeVerticalPosition(self):
		return {self.PAGE: 1, self.PAGE_TEXT: 0}.get(self._relation("Vert"), 2)


class Cell(Part):
	RowIndex = 1

	def __init__(self, writer, table):
		super().__init__(writer)
		self._table = table

	@property
	def Width(self):
		"""A table that is as wide as the text has no width of its own to compare (HoriOrientation FULL)."""
		return UNDEFINED if self._table.getPropertyValue("HoriOrient") == 6 else points(self._table.getPropertyValue("Width"))


class TableRange(Part):
	def __init__(self, writer, table):
		super().__init__(writer)
		self._table = table

	Cells = property(lambda self: Collection(self._writer, [Cell(self._writer, self._table)]))


class Table(Part):
	def __init__(self, writer, table):
		super().__init__(writer)
		self._table = table

	Range = property(lambda self: TableRange(self._writer, self._table))


class Selection(Part):
	Range = property(lambda self: self._writer.selected())


class UndoRecord(Part):
	def StartCustomRecord(self, name):
		self._writer.document.getUndoManager().enterUndoContext(str(name))

	def EndCustomRecord(self):
		self._writer.document.getUndoManager().leaveUndoContext()


class Application(Part):
	Selection = property(lambda self: Selection(self._writer))
	UndoRecord = property(lambda self: UndoRecord(self._writer))
	FontNames = property(lambda self: Collection(self._writer, self._writer.fonts()))


class Document(Part):
	@property
	def Name(self):
		return self._writer.document.getTitle()

	ReadOnly = property(lambda self: bool(self._writer.document.isReadonly()))
	ProtectionType = -1
	Content = property(lambda self: Range(self._writer, 0, len(self._writer.paragraphs), self._writer.whole()))
	Paragraphs = property(lambda self: self._writer.collection)
	PageSetup = property(lambda self: PageSetup(self._writer))
	Shapes = property(lambda self: Collection(self._writer, [Shape(self._writer, found) for found in self._writer.shapes()]))
	Tables = property(lambda self: Collection(self._writer, [Table(self._writer, found) for found in self._writer.tables()]))

	def Range(self, start, end):
		return Range(self._writer, int(start), int(end))

	def Pieces(self, start, many):
		return self._writer.pieces(int(start), int(many))

	def ComputeStatistics(self, kind):
		if int(kind) != 2:
			raise ValueError("Only the pages are counted.")
		return int(self._writer.controller.getPropertyValue("PageCount"))


class Kept:
	"""A paragraph as LibreOffice has it. table: () outside a table, else its name and its cell's name, as "B2"."""

	def __init__(self, found, table):
		self.found, self.table = found, table

	@property
	def text(self):
		return self.found.getString()


def cellPlace(name):
	"""(column, row) of a cell by its name, as LibreOffice counts: "B2" is (2, 2). Its columns go on after Z with a."""
	letters = name.rstrip("0123456789.")
	column = 0
	for letter in letters:
		column = column * 52 + (ord(letter) - 64 if letter <= "Z" else ord(letter) - 70)
	rest = name[len(letters):].split(".")[0]
	return column or 1, int(rest or 1)


class Lazy(Collection):
	"""The paragraphs, each made as it is asked for."""

	def __init__(self, writer):
		super().__init__(writer, writer.paragraphs)

	def Item(self, index):
		super().Item(index)
		return Paragraph(self._writer, int(index) - 1)


class Writer:
	"""The document in front, in LibreOffice's own words."""

	def __init__(self, uno, desktop, title):
		self.uno = uno
		self.document = self.inFront(desktop, title)
		if self.document is None or not self.document.supportsService("com.sun.star.text.TextDocument"):
			raise LookupError("no text document")
		self.controller = self.document.getCurrentController()
		self.text = self.document.getText()
		self._paragraphs = self._collection = self._shown = None

	@staticmethod
	def inFront(desktop, title):
		"""The document whose window has the title the user is in; else the one LibreOffice itself has in front."""
		frames = desktop.getFrames()
		for number in range(frames.getCount()):
			frame = frames.getByIndex(number)
			if title and frame.getTitle() == title and frame.getController() is not None:
				return frame.getController().getModel()
		return desktop.getCurrentComponent()

	@property
	def paragraphs(self):
		if self._paragraphs is None:
			self._paragraphs = list(self._read(self.text, ()))
		return self._paragraphs

	@property
	def collection(self):
		if self._collection is None:
			self.paragraphs  # noqa: B018 - read before they are counted
			self._collection = Lazy(self)
		return self._collection

	def _read(self, text, table):
		parts = text.createEnumeration()
		while parts.hasMoreElements():
			part = parts.nextElement()
			if part.supportsService("com.sun.star.text.TextTable"):
				for name in part.getCellNames():
					yield from self._read(part.getCellByName(name), (part.getName(), name))
			elif part.supportsService("com.sun.star.text.Paragraph"):
				yield Kept(part, table)

	def pieces(self, start, many):
		"""Some paragraphs as frontreader.plainItems gives NVDA's: texts, and the starts and ends of headings and cells."""
		items, size = [], 0
		for kept in self.paragraphs[start:start + many]:
			text = kept.text
			label = str(self.asked(kept.found, "ListLabelString") or "").strip()
			if label:
				text = f"{label} {text}"
			size += len(text)
			level = int(self.asked(kept.found, "OutlineLevel") or 0)
			if kept.table:
				column, row = cellPlace(kept.table[1])
				items += [
					{"start": {"role": "table", "table-id": "writer-" + kept.table[0], "states": []}},
					{"start": {"role": "tablecell", "table-rownumber": row, "table-columnnumber": column, "states": []}}, text, {"end": None}, {"end": None}]
			elif level:
				items += [{"start": {"role": "heading", "level": level, "states": []}}, text, {"end": None}, "\n"]
			else:
				items += [text, "\n"]
		return items, (start + many if start + many < len(self.paragraphs) else None), size

	def whole(self):
		"""All of the main text. The paragraphs in tables come one by one: a stretch of text is in one table cell or in none."""
		return self.cursors(0, len(self.paragraphs))

	def cursors(self, start, end):
		"""Stretches of text that hold the paragraphs from start up to end; for none, the end of the text."""
		found, run = [], []
		for kept in self.paragraphs[start:end]:
			if kept.table:
				found.append(run)
				found.append([kept])
				run = []
			else:
				run.append(kept)
		found.append(run)
		made = []
		for run in found:
			if run:
				first = run[0].found
				cursor = first.getText().createTextCursorByRange(first.getStart())
				cursor.gotoRange(run[-1].found.getEnd(), True)
				made.append(cursor)
		return made or [self.endOfText()]

	def endOfText(self):
		return self.text.createTextCursorByRange(self.text.getEnd())

	def selected(self):
		"""What is selected; without a selection, the place where the cursor is."""
		found = self.document.getCurrentSelection()
		ranges = []
		if found is not None and hasattr(found, "getCount"):
			for number in range(found.getCount()):
				one = found.getByIndex(number)
				if hasattr(one, "getString") and hasattr(one, "getText"):
					ranges.append(one)
		words = "\n".join(one.getString() for one in ranges)
		return Range(self, 0, len(words), [one.getText().createTextCursorByRange(one) for one in ranges] or [self.endOfText()], words)

	def pageStyles(self):
		styles = self.document.getStyleFamilies().getByName("PageStyles")
		every = [styles.getByIndex(number) for number in range(styles.getCount())]
		used = [style for style in every if style.isInUse()] or every[:1]
		if len(used) > 1:
			# One that only comes after another is in use too, and is on no page yet.
			used = [style for style in used if style.getName() in self.shownStyles()] or used
		return used

	def shownStyles(self):
		"""{the name of a page style: the first page that has it}."""
		if self._shown is None:
			self._shown = {}
			with self.cursorComesBack() as cursor:
				for page in range(1, int(self.controller.getPropertyValue("PageCount")) + 1):
					cursor.jumpToPage(page)
					self._shown.setdefault(cursor.getPropertyValue("PageStyleName"), page)
		return self._shown

	@contextlib.contextmanager
	def cursorComesBack(self):
		"""The cursor the user sees, which is put back where it was, with what was selected."""
		kept = self.controller.getSelection()
		try:
			yield self.controller.getViewCursor()
		finally:
			if kept is not None:
				self.controller.select(kept)

	def setMargin(self, style, side, value):
		"""Set one margin of a page style so that Control+Z can undo it. The command is for the page the cursor is on, and is for
		two margins."""
		if abs(style.getPropertyValue(side) - value) <= 1:
			return
		command = MARGINS[side][0]
		both = {f"Page.{part}": value if name == side else style.getPropertyValue(name) for name, (one, part) in MARGINS.items() if one == command}
		with self.cursorComesBack() as cursor:
			if len(self.pageStyles()) > 1:
				cursor.jumpToPage(self.shownStyles()[style.getName()])
			self.command(command, both)
		if abs(style.getPropertyValue(side) - value) > 2:
			raise ValueError("LibreOffice did not set the margin.")

	def command(self, name, arguments):
		"""Give LibreOffice a command, as its menus and its sidebar do."""
		address = self.uno.createUnoStruct("com.sun.star.util.URL")
		address.Complete = address.Main = ".uno:" + name
		address.Protocol, address.Path = ".uno:", name
		values = []
		for key, value in {**arguments, "SynchronMode": True}.items():
			one = self.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
			one.Name, one.Value = key, value
			values.append(one)
		self.controller.getFrame().queryDispatch(address, "_self", 0).dispatch(address, tuple(values))

	def fonts(self):
		"""The fonts that are here, and those LibreOffice shows with one of the same measures (its own list, VCL.xcu): a paper in
		Times New Roman is set in it, and has the same lines and pages, on a computer that has only Liberation Serif."""
		here = {font.Name for font in self.controller.getFrame().getContainerWindow().getFontDescriptors() if font.Name}
		return sorted(here | {name for name, same in SAME_MEASURES.items() if same in here})

	def tables(self):
		found = self.document.getTextTables()
		return [found.getByIndex(number) for number in range(found.getCount())]

	def shapes(self):
		"""What floats: frames, pictures, drawings. One that stands in the text as a character does not."""
		found = self.document.getDrawPage()
		every = [found.getByIndex(number) for number in range(found.getCount())]
		return [one for one in every if str(getattr(self.asked(one, "AnchorType"), "value", "")) != "AS_CHARACTER"]

	@staticmethod
	def asked(found, name):
		"""A property that not everything has, or None."""
		try:
			return found.getPropertyValue(name)
		except Exception:
			return None

	def nameOf(self, found):
		return (found.getName() if hasattr(found, "getName") else "") or self.asked(found, "Title") or ""

	def spacing(self, height):
		value = self.uno.createUnoStruct("com.sun.star.style.LineSpacing")
		value.Mode, value.Height = 0, height
		return value

	def adjusted(self, name):
		return self.uno.Enum("com.sun.star.style.ParagraphAdjust", name)

	@staticmethod
	def adjust(value):
		"""LibreOffice gives the alignment as its number here and as its name there."""
		name = getattr(value, "value", None)
		return name if isinstance(name, str) else ("LEFT", "RIGHT", "BLOCK", "CENTER", "STRETCH")[int(value)]

	def at(self, place, kind):
		"""Something of a place on its page. Only the cursor the user sees knows of pages: it goes there and comes back."""
		styles = self.pageStyles() if kind == 6 else ()
		with self.cursorComesBack() as cursor:
			cursor.gotoRange(place, False)
			page = cursor.getPage()
			if kind == 3:
				return page
			if kind in (5, 6):
				spot = cursor.getPosition()
				if kind == 5:
					return points(spot.X)
				down = spot.Y
				cursor.jumpToStartOfPage()
				top = next((style.getPropertyValue("TopMargin") + PageSetup(self)._between(style, "TopMargin") for style in styles), 0)
				return points(down - cursor.getPosition().Y + top)
			if kind == 10:
				lines = 1
				while lines < MOST_LINES and cursor.goUp(1, False) and cursor.getPage() == page:
					lines += 1
				return lines
			raise ValueError("There is no such place.")


class Side:
	"""Answers what is asked."""

	def __init__(self, writer):
		self.things = [Document(writer), Application(writer)]

	def answer(self, asked):
		thing, name, do = self.things[int(asked["on"])], str(asked["name"]), asked["do"]
		member = getattr(type(thing), name, None)
		if not name[:1].isupper() or member is None:
			raise AttributeError("There is no " + name)
		if do == "set":
			if not isinstance(member, property) or member.fset is None or isinstance(asked["to"], (list, dict)):
				raise AttributeError(name + " cannot be set")
			setattr(thing, name, asked["to"])
			return {"value": None}
		found = getattr(thing, name)
		if do == "call":
			found = found(*[one for one in asked.get("with", ()) if isinstance(one, (int, float, str))])
		elif callable(found):
			return {"method": True}
		if isinstance(found, Part):
			self.things.append(found)
			return {"object": len(self.things) - 1}
		return {"value": found}


def connected(name, seconds):
	"""LibreOffice's desktop, over the pipe it was asked to listen at."""
	import time

	import uno
	from com.sun.star.connection import NoConnectException
	context = uno.getComponentContext()
	resolver = context.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", context)
	until = time.monotonic() + seconds
	while True:
		try:
			there = resolver.resolve("uno:pipe,name=" + name + ";urp;StarOffice.ComponentContext")
			return uno, there.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", there)
		except NoConnectException:
			if time.monotonic() > until:
				raise
			time.sleep(0.1)


def main():
	if sys.argv[1:] == ["--selftest"]:
		import uno
		print("uno: ok" if uno.getComponentContext() is not None else "uno: no context")
		return 0

	def say(answer):
		sys.stdout.write(json.dumps(answer) + "\n")
		sys.stdout.flush()
	title = json.loads(sys.stdin.readline() or "{}").get("title", "")
	try:
		side = Side(Writer(*connected(sys.argv[1], float(sys.argv[2])), title))
	except LookupError:
		say({"ready": False, "why": "document"})
		return 1
	except ImportError as fault:
		say({"ready": False, "why": "python", "error": str(fault)})
		return 1
	except Exception as fault:
		say({"ready": False, "why": "connection", "error": f"{type(fault).__name__}: {fault}"})
		return 1
	say({"ready": True})
	for line in sys.stdin:
		try:
			say(side.answer(json.loads(line)))
		except Exception as fault:
			say({"error": f"{type(fault).__name__}: {fault}"[:500]})
	return 0


if __name__ == "__main__":
	sys.exit(main())
