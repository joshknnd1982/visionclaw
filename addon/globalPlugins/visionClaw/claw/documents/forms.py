# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the fields of a form, read and filled in, in a PDF or a Word document (Group 8a, idea 5 of
# docs/PLAN-chatbot.md). Read: every field with the words a person reads it by (its label), its kind (text, a check box,
# a group of option buttons, a list to choose from, a signature), what it holds now, whether it may be changed, how long
# its text may be, and where it is. Filled: a copy's bytes, made from the original's in memory, with only the fields
# given changed; the original is never written to. What is filled is then read again from those bytes and held against
# what was asked (verify), before anything is saved.
#
# A PDF form (its AcroForm fields) is filled with the bundled pypdf (claw/vendor/pypdf), as the owner allowed on
# 2026-12-16 ("Yes, PDF forms too", O6 of the plan): a text field and a list through pypdf's own filling, which writes the
# field's value and its appearance; a check box and an option button by their own states, read in the field's
# appearances. A PDF that is signed, made with Adobe's XFA, or locked with a password is not filled, and that is said.
# What the PDF reference says of fields was read in pypdf's own constants (FieldDictionaryAttributes.FfBits) and in the
# objects pypdf writes.
#
# A Word form (.docx): content controls (text, check box, list, date), the old form fields Word still writes (FORMTEXT,
# FORMCHECKBOX, FORMDROPDOWN), a printed blank to write on (a row of underscores or of dots after a label), and an empty
# table cell next to or under a label. Changed in the bytes of word/document.xml only, every other part of the zip copied
# as it was packed (xmlspans.py, rezip.py, as Phase 7b edits). What a content control and an old form field are was read
# in the files Word writes and in ECMA-376 (w:sdt, w:sdtPr, w14:checkbox, w:dropDownList, w:ffData).
#
# Nothing here signs, and nothing writes a field that holds a secret: that is decided by the chat (claw/chatform.py),
# which never gives such a field a value; fill refuses one all the same. No NVDA imports.

import io
import re

from . import docx, edit, model, rezip, xmlspans

TEXT, CHECK, RADIO, CHOICE, SIGNATURE, BUTTON = "text", "check box", "option buttons", "list", "signature", "button"
# The kinds of file whose forms are filled.
KINDS = (".pdf", ".docx")

W = docx.W
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
MC = docx.MC

# How many fields a form may have before it is said to be too large to go through here.
MAX_FIELDS = 300


class FormRefused(Exception):
	"""A form VisionClaw does not fill, with the reason as a sentence."""


class Field:
	"""One field. key: how fill finds it again. label: the words a person reads it by ("" where none could be found).
	kind: TEXT, CHECK, RADIO, CHOICE, SIGNATURE or BUTTON. options: the choices of RADIO and CHOICE as shown. value: what it
	holds now (a CHECK's is True or False; a RADIO's is the option chosen, or ""). readOnly: it may not be changed. required:
	the form says it must be filled. maxLength: the most characters it takes, or None. place: where it is, in words ("page
	2", "paragraph 4", "the table, row 2"). context: words near it, for the question to the user where its label is unclear.
	secret: the form itself says it is a password. multiline: it takes more than one line."""

	__slots__ = ("key", "label", "kind", "options", "value", "readOnly", "required", "maxLength", "place", "context", "secret",
		"multiline", "page", "how", "data")

	def __init__(self, key, label, kind, options=(), value="", readOnly=False, required=False, maxLength=None, place="",
			context="", secret=False, multiline=False, page=None, how="", data=None):
		self.key, self.label, self.kind = key, _clean(label), kind
		self.options = [_clean(option) for option in options or ()]
		self.value = value if kind == CHECK else _clean(value) if kind != TEXT or not multiline else str(value or "").strip()
		self.readOnly, self.required, self.maxLength = bool(readOnly), bool(required), maxLength
		self.place, self.context, self.secret, self.multiline = place, _clean(context), bool(secret), bool(multiline)
		self.page = page
		# how: which kind of field of its file it is (a content control, an old form field, a blank, a cell, a PDF field);
		# data: what fill needs to find it again.
		self.how = how
		self.data = data if data is not None else {}

	@property
	def empty(self):
		if self.kind == CHECK:
			return not self.value
		return not str(self.value or "").strip()

	def __repr__(self):
		return f"Field({self.key!r}, {self.label!r}, {self.kind}, value={self.value!r})"


class Form:
	"""A form's fields, in the order they come in the file. kind: "pdf" or "docx"."""

	def __init__(self, kind, fields, notes=()):
		self.kind = kind
		self.fields = list(fields)
		self.notes = list(notes)

	def byKey(self, key):
		return next((field for field in self.fields if field.key == key), None)


def _clean(text):
	return " ".join(str(text or "").split())


def endingOf(name):
	name = str(name or "").lower()
	return name[name.rfind("."):] if "." in name else ""


def read(data, name):
	"""A file's form, from its bytes; FormRefused with a sentence where it is not filled here."""
	ending = endingOf(name)
	if ending == ".pdf":
		return Form("pdf", _pdfFields(data, name))
	if ending == ".docx":
		return Form("docx", _Word(data, name).fields)
	raise FormRefused(f"{name} is not a PDF or a Word document, and VisionClaw fills in only the forms of those two kinds.")


def fill(form, data, name, values):
	"""The copy's bytes with the fields given filled: values {key: value} (text for TEXT; True or False for CHECK; an
	option as shown for RADIO and CHOICE). A field that is read-only, a signature, a button or secret is refused."""
	for key, value in values.items():
		field = form.byKey(key)
		if field is None:
			raise FormRefused(f"{name} has no such field.")
		if field.readOnly or field.kind in (SIGNATURE, BUTTON) or field.secret:
			raise FormRefused(f'The field "{field.label or field.place}" is not one VisionClaw fills in.')
		if field.kind in (RADIO, CHOICE) and value and value not in field.options:
			raise FormRefused(f'"{value}" is not one of the choices of "{field.label or field.place}".')
		if field.kind == TEXT and field.maxLength and len(str(value)) > field.maxLength:
			raise FormRefused(f'"{field.label or field.place}" takes at most {field.maxLength} characters.')
	if form.kind == "pdf":
		return _pdfFill(data, name, form, values)
	return _Word(data, name).fill(form, values)


def verify(form, old, new, name, values):
	"""What does not hold in the copy, as sentences ([] where it is as asked): every field given holds its value, every
	other field holds what it held, and nothing else of the file changed (for a Word document: every other part byte for
	byte, and every paragraph's words as they were but where a field was filled)."""
	problems = []
	try:
		after = read(new, name)
	except (FormRefused, model.DocumentError) as e:
		return [f"The copy could not be read again: {e}"]
	if form.kind == "pdf":
		return _pdfVerify(form, after, values, old, new)
	return _Word.verify(form, after, old, new, name, values, problems)


# --- PDF ---

# The flags of a field (/Ff), as pypdf's constants name them (FieldDictionaryAttributes.FfBits).
_READ_ONLY, _REQUIRED, _MULTILINE, _PASSWORD, _RADIO, _PUSH, _COMBO = 1, 2, 1 << 12, 1 << 13, 1 << 15, 1 << 16, 1 << 17
# A field's own name that says nothing a person reads it by: "Text1", "Check Box 3", "field_2", "undefined".
_MEANINGLESS = re.compile(
	r"^(?:text|txt|field|fld|check\s*box|checkbox|chk|cb|box|button|btn|radio|rb|option|combo\s*box|combo|list\s*box|"
	r"dropdown|drop\s*down|dd|untitled|form|undefined|edit|textbox|text\s*field|text\s*box|group|choice)[\s_.-]*\d*$|^[\d\s_.-]+$",
	re.IGNORECASE)


def _plain(value):
	if value is None:
		return ""
	try:
		value = value.get_object()
	except Exception:
		pass
	return str(value)


def _humanName(name):
	"""A field's own name as words: "applicant_name" is "applicant name", "FirstName" "First Name"; "" where it says
	nothing a person reads it by."""
	name = _clean(name)
	if not name or _MEANINGLESS.match(name):
		return ""
	words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
	words = re.sub(r"[_]+|(?<=\w)[.](?=\w)", " ", words)
	words = re.sub(r"^(?:txt|tb|fld|chk|cb|rb|dd|cmb)(?=[A-Z ])\s*", "", words)
	parts = _clean(words).split(" ")
	parts = [part if at == 0 or (len(part) > 1 and part.isupper()) else part.lower() for at, part in enumerate(parts)]
	said = " ".join(parts)
	return said[:1].upper() + said[1:]


def _library():
	from . import pdf
	return pdf.library()


def _get(node, key):
	try:
		value = node.get(key)
		return value.get_object() if value is not None else None
	except Exception:
		return None


def _inherited(node, key):
	for _ in range(20):
		if node is None:
			return None
		if key in node:
			return _get(node, key)
		node = _get(node, "/Parent")
	return None


def _states(widget):
	"""A widget's states for "on", read in its normal appearances: every name but /Off."""
	ap = _get(widget, "/AP")
	normal = _get(ap, "/N") if ap is not None else None
	try:
		return [str(key) for key in normal.keys() if str(key) != "/Off"] if normal is not None else []
	except Exception:
		return []


def _textRuns(page):
	"""The page's pieces of text with where they begin, in the page's own units: [(text, x, y, size)]."""
	runs = []

	def visit(text, cm, tm, font, size):
		if not text or not text.strip():
			return
		try:
			x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
			y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
			scale = abs(cm[3] * tm[3]) or abs(tm[3]) or 1
		except Exception:
			return
		runs.append((text.strip(), x, y, (size or 10) * scale))

	try:
		page.extract_text(visitor_text=visit)
	except Exception:
		return []
	return runs


def _near(runs, rect, side="left"):
	"""The words next to a box on its page: on its line, left of it (or right of it for an option button's own words);
	else just above it. "" where there are none."""
	try:
		x0, y0, x1, y1 = (float(value) for value in rect)
	except Exception:
		return ""
	x0, x1 = min(x0, x1), max(x0, x1)
	y0, y1 = min(y0, y1), max(y0, y1)
	height = max(y1 - y0, 8)
	middle = (y0 + y1) / 2
	sameLine = [run for run in runs if abs(run[2] + run[3] * 0.35 - middle) <= height * 0.75]
	if side == "right":
		after = sorted((run for run in sameLine if run[1] >= x1 - 2), key=lambda run: run[1])
		return _label(after[0][0]) if after else ""
	before = [run for run in sameLine if run[1] < x0 - 1]
	if before:
		# The nearest words to the left; a line of several pieces is joined from where its last gap is.
		before.sort(key=lambda run: run[1])
		return _label(before[-1][0] if len(before[-1][0]) > 1 or len(before) == 1 else " ".join(run[0] for run in before[-2:]))
	above = [run for run in runs if y1 - 2 <= run[2] <= y1 + height * 2.5 and x0 - 40 <= run[1] <= x1]
	if above:
		above.sort(key=lambda run: (run[2], -run[1]))
		return _label(above[0][0])
	return ""


def _label(text):
	"""Words before a field, as its label: without the colon, the asterisk and the blank after them."""
	text = _clean(text).rstrip("_.: \t*")
	text = re.sub(r"\s*\(\s*(?:required|optional)\s*\)$", "", text, flags=re.IGNORECASE)
	return text[-80:].strip()


def _pdfFields(data, name):
	pypdf = _library()
	errors = pypdf.errors
	try:
		reader = pypdf.PdfReader(io.BytesIO(data), strict=False)
	except (errors.EmptyFileError, errors.PdfReadError, errors.PyPdfError, ValueError, OSError) as e:
		raise FormRefused(f"{name} is not a whole PDF file.") from e
	if reader.is_encrypted:
		raise FormRefused(f"{name} is locked with a password, and VisionClaw does not fill in a locked PDF.")
	try:
		root = reader.trailer["/Root"].get_object()
	except Exception as e:
		raise FormRefused(f"{name} is not a whole PDF file.") from e
	acro = _get(root, "/AcroForm")
	if acro is None:
		return []
	if "/XFA" in acro:
		raise FormRefused(f"{name} is a form made with Adobe's XFA, which VisionClaw does not fill in. Fill it in with Adobe "
			"Acrobat Reader.")
	# Which page each widget is on.
	pages = {}
	runsOf = {}
	for number, page in enumerate(reader.pages, 1):
		for ref in (_get(page, "/Annots") or []):
			idnum = getattr(ref, "idnum", None)
			if idnum is not None:
				pages[idnum] = number
	fields = []
	seen = set()

	def runs(number):
		if number not in runsOf:
			runsOf[number] = _textRuns(reader.pages[number - 1]) if number else []
		return runsOf[number]

	def walk(ref, parentName, depth):
		if depth > 20 or len(fields) > MAX_FIELDS:
			return
		node = ref.get_object() if hasattr(ref, "get_object") else ref
		idnum = getattr(ref, "idnum", None)
		if idnum is not None:
			if idnum in seen:
				return
			seen.add(idnum)
		own = _plain(node.get("/T"))
		qualified = f"{parentName}.{own}" if parentName and own else own or parentName
		kids = _get(node, "/Kids") or []
		named = [kid for kid in kids if "/T" in kid.get_object()]
		if named:
			for kid in kids:
				walk(kid, qualified, depth + 1)
			return
		widgets = list(kids) or [ref]
		field = _pdfField(node, qualified, widgets, pages, runs)
		if field is not None:
			fields.append(field)

	for ref in (_get(acro, "/Fields") or []):
		walk(ref, "", 0)
	if len(fields) > MAX_FIELDS:
		raise FormRefused(f"{name} has more than {MAX_FIELDS} fields, which is more than VisionClaw goes through here.")
	return fields


def _pdfField(node, qualified, widgets, pages, runs):
	kind = _plain(_inherited(node, "/FT"))
	flags = _inherited(node, "/Ff")
	try:
		flags = int(flags or 0)
	except (TypeError, ValueError):
		flags = 0
	firstRef = widgets[0]
	first = firstRef.get_object() if hasattr(firstRef, "get_object") else firstRef
	page = pages.get(getattr(firstRef, "idnum", None))
	rect = first.get("/Rect")
	label = _plain(node.get("/TU")) or _plain(_inherited(node, "/TU")) or _humanName(_plain(node.get("/T")))
	context = _near(runs(page), rect) if page and rect is not None else ""
	if not label:
		label = context
	place = f"page {page}" if page else ""
	readOnly, required = bool(flags & _READ_ONLY), bool(flags & _REQUIRED)
	data = {"name": qualified}
	if kind == "/Sig":
		return Field(qualified, label or "Signature", SIGNATURE, value="signed" if node.get("/V") is not None else "",
			readOnly=True, place=place, context=context, page=page, how="pdf", data=data)
	if kind == "/Btn":
		if flags & _PUSH:
			return Field(qualified, label, BUTTON, readOnly=True, place=place, page=page, how="pdf", data=data)
		value = _plain(_inherited(node, "/V"))
		if flags & _RADIO:
			states, shown = [], []
			options = _inherited(node, "/Opt")
			for at, ref in enumerate(widgets):
				widget = ref.get_object()
				for state in _states(widget):
					if state in states:
						continue
					states.append(state)
					said = _plain(options[at]) if options is not None and at < len(options) else ""
					if not said:
						said = state.lstrip("/")
						if _MEANINGLESS.match(said) or said.isdigit() or re.fullmatch(r"choice\s*\d+", said, re.IGNORECASE):
							widgetPage = pages.get(getattr(ref, "idnum", None)) or page
							words = _near(runs(widgetPage), widget.get("/Rect"), "right") if widgetPage else ""
							said = words or said
					shown.append(said)
			data["states"] = states
			chosen = shown[states.index(value)] if value in states else ""
			return Field(qualified, label, RADIO, options=shown, value=chosen, readOnly=readOnly, required=required,
				place=place, context=context, page=page, how="pdf", data=data)
		if not (_plain(node.get("/TU")) or _plain(_inherited(node, "/TU")) or _humanName(_plain(node.get("/T")))) and page and \
				rect is not None:
			label = _near(runs(page), rect, "right") or label
		states = _states(first)
		data["states"] = states[:1] or ["/Yes"]
		on = bool(value) and value != "/Off" or _plain(first.get("/AS")) not in ("", "/Off")
		return Field(qualified, label, CHECK, value=on, readOnly=readOnly, required=required, place=place, context=context,
			page=page, how="pdf", data=data)
	if kind == "/Ch":
		options, exports = [], []
		for option in (_inherited(node, "/Opt") or []):
			option = option.get_object() if hasattr(option, "get_object") else option
			if isinstance(option, (list, tuple)) and len(option) >= 2:
				exports.append(_plain(option[0]))
				options.append(_plain(option[1]))
			else:
				exports.append(_plain(option))
				options.append(_plain(option))
		kept = [at for at, option in enumerate(options) if not _PLACEHOLDER.match(option)]
		options, exports = [options[at] for at in kept], [exports[at] for at in kept]
		data["exports"] = exports
		value = _plain(_inherited(node, "/V"))
		value = options[exports.index(value)] if value in exports else value
		value = "" if _PLACEHOLDER.match(value) else value
		return Field(qualified, label, CHOICE, options=options, value=value, readOnly=readOnly, required=required,
			place=place, context=context, page=page, how="pdf", data=data)
	if kind == "/Tx":
		maxLength = _inherited(node, "/MaxLen")
		try:
			maxLength = int(maxLength) if maxLength is not None else None
		except (TypeError, ValueError):
			maxLength = None
		value = _plain(_inherited(node, "/V"))
		value = "" if _PLACEHOLDER.match(value) else value
		return Field(qualified, label, _kindOfBlank(label), value=value, readOnly=readOnly, required=required,
			maxLength=maxLength, place=place, context=context, secret=bool(flags & _PASSWORD),
			multiline=bool(flags & _MULTILINE), page=page, how="pdf", data=data)
	return None


def signed(form):
	"""Whether a form holds a signature already: a filled copy would no longer carry it."""
	return any(field.kind == SIGNATURE and field.value for field in form.fields)


def _pdfFill(data, name, form, values):
	pypdf = _library()
	from ..vendor.pypdf.generic import NameObject, TextStringObject
	reader = pypdf.PdfReader(io.BytesIO(data), strict=False)
	writer = pypdf.PdfWriter(clone_from=reader)
	# The writer's own field objects, by the same qualified names.
	byName = {}

	def walk(ref, parentName, depth):
		if depth > 20:
			return
		node = ref.get_object()
		own = _plain(node.get("/T"))
		qualified = f"{parentName}.{own}" if parentName and own else own or parentName
		kids = _get(node, "/Kids") or []
		if [kid for kid in kids if "/T" in kid.get_object()]:
			for kid in kids:
				walk(kid, qualified, depth + 1)
			return
		byName[qualified] = (node, [kid.get_object() for kid in kids] or [node])

	acro = _get(writer._root_object, "/AcroForm")
	for ref in (_get(acro, "/Fields") or []):
		walk(ref, "", 0)
	texts = {}
	for key, value in values.items():
		field = form.byKey(key)
		node, widgets = byName.get(field.data["name"], (None, None))
		if node is None:
			raise FormRefused(f'The field "{field.label or field.place}" could not be found again in {name}.')
		if field.kind == CHECK:
			state = NameObject(field.data["states"][0] if value else "/Off")
			node[NameObject("/V")] = state
			for widget in widgets:
				widget[NameObject("/AS")] = state if (not value or state in _states(widget)) else NameObject("/Off")
		elif field.kind == RADIO:
			state = field.data["states"][field.options.index(value)] if value else "/Off"
			node[NameObject("/V")] = NameObject(state)
			for widget in widgets:
				widget[NameObject("/AS")] = NameObject(state if state in _states(widget) else "/Off")
		elif field.kind == CHOICE:
			exports = field.data.get("exports") or field.options
			texts[field.data["name"]] = exports[field.options.index(value)] if value in field.options else ""
		else:
			texts[field.data["name"]] = str(value)
	if texts:
		try:
			writer.update_page_form_field_values(None, texts, auto_regenerate=None)
		except Exception as e:
			raise FormRefused(f"The fields of {name} could not be filled in: {e}") from e
		# What pypdf wrote is held against what was asked, field by field: a value it did not write is written here.
		for qualified, value in texts.items():
			node, _widgets = byName[qualified]
			if _plain(node.get("/V")) != value:
				node[NameObject("/V")] = TextStringObject(value)
	# Every viewer is asked to draw the fields again from their values.
	writer.set_need_appearances_writer(True)
	out = io.BytesIO()
	try:
		writer.write(out)
	except Exception as e:
		raise FormRefused(f"The copy of {name} could not be written: {e}") from e
	return out.getvalue()


def _pdfVerify(form, after, values, old, new):
	problems = []
	for field in form.fields:
		again = after.byKey(field.key)
		if again is None:
			problems.append(f'The field "{field.label or field.key}" is not in the copy.')
			continue
		wanted = values[field.key] if field.key in values else field.value
		if field.kind == CHECK:
			wanted = bool(wanted)
		if again.value != wanted:
			problems.append(f'"{field.label or field.key}" holds "{again.value}" in the copy, not "{wanted}".')
	if len(after.fields) != len(form.fields):
		problems.append("The copy has another number of fields.")
	try:
		pypdf = _library()
		before = pypdf.PdfReader(io.BytesIO(old), strict=False)
		copy = pypdf.PdfReader(io.BytesIO(new), strict=False)
		if len(before.pages) != len(copy.pages):
			problems.append("The copy has another number of pages.")
		else:
			for number, (one, two) in enumerate(zip(before.pages, copy.pages), 1):
				if _clean(one.extract_text()) != _clean(two.extract_text()):
					problems.append(f"The words of page {number} are not the same in the copy.")
	except Exception as e:
		problems.append(f"The copy's pages could not be read again: {e}")
	return problems


# --- Word ---

# A printed blank to write on: three underscores or more, or five dots or more (also the ellipsis character).
_BLANK = re.compile(r"_{3,}|\.{5,}|…{2,}|(?:\.\s){4,}\.")
# Content controls that are no field of a form.
_NOT_FIELDS = ("docPartObj", "docPartList", "picture", "group", "bibliography", "citation", "equation")
# A content control's own words that only say it is one: "Click or tap here to enter text."
_PLACEHOLDER = re.compile(r"^(?:click|tap|choose|select|enter)\b.*\b(?:enter|text|item|date|here)\b", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?]$")


def _labelFrom(text):
	"""The words right before a field in its paragraph as its label: from the last tab, run of spaces or field before it;
	"" where they are a sentence rather than a label."""
	text = re.split(r"\t| {2,}", str(text or ""))[-1]
	text = _label(text)
	words = text.split()
	if not words or len(words) > 10:
		return " ".join(words[-6:]) if words else ""
	return text


# A blank or a cell a person signs on: a signature, never written (as a PDF's signature field).
_SIGNED_HERE = re.compile(r"\bsign(?:ature|ed)?\b|\bsign\s+here\b|^\s*(?:your\s+)?initials?\s*$|\bwitness\b", re.IGNORECASE)


def _kindOfBlank(label):
	return SIGNATURE if _SIGNED_HERE.search(label or "") else TEXT


class _Para:
	"""A paragraph's text with, for each character, where its bytes are: chars [(char, start, end, owner)], where owner
	is None for plain text, else the field it belongs to ("sdt", n) or ("legacy", n). node: the w:p."""

	__slots__ = ("node", "chars", "index", "cell")

	def __init__(self, node, index, cell=None):
		self.node, self.chars, self.index, self.cell = node, [], index, cell

	def text(self, owner=None, every=False):
		return "".join(char for char, _s, _e, own in self.chars if every or own == owner)


# The parts of ActiveX controls in a Word document (word/activeX/activeX1.xml and .bin).
_ACTIVEX = re.compile(r"^word/activeX/", re.IGNORECASE)


class _Word:
	"""A Word document's form: its fields found in the bytes of word/document.xml, and a copy with some of them filled."""

	def __init__(self, data, name):
		self.name = name
		try:
			self.package = rezip.Package(data)
		except rezip.ZipRefused as e:
			raise FormRefused(f"{name} is not a whole Word document: {e}.") from e
		for part in self.package.names():
			if edit._MACROS.search(part):
				raise FormRefused(f"{name} holds macros, and VisionClaw does not fill in a file with macros.")
			if edit._SIGNED.search(part):
				raise FormRefused(f"{name} is signed, and a filled-in copy would no longer carry its signature.")
			if _ACTIVEX.search(part):
				# LibreOffice writes a Writer document's form controls to Word this way (found on 2026-12-17 with
				# LibreOffice 26.8.3): programs' controls kept as binary parts, which VisionClaw neither reads nor writes.
				raise FormRefused(f"{name} keeps its fields as ActiveX controls, which VisionClaw does not fill in. Fill it "
					"in in Word or LibreOffice Writer, or ask for a copy of the form with ordinary form fields.")
		self.partName = self._main()
		try:
			self.data = self.package.read(self.partName)
			self.part = xmlspans.parse(self.data)
		except (rezip.ZipRefused, xmlspans.XmlRefused) as e:
			raise FormRefused(f"{name} is not a Word document VisionClaw can read the form of: {e}.") from e
		self.w = self.part.prefixes.get(W)
		if self.w is None:
			raise FormRefused(f"{name} is not a Word document VisionClaw can read the form of.")
		body = self.part.root.find(W, "body")
		if body is None:
			raise FormRefused(f"{name} has no body of text.")
		self.paras = []
		self.sdts = []
		self.legacies = []
		self.fields = []
		self.cells = []
		self._tNodes = {}
		self._spaced = set()
		self._walk(body)
		self._find()

	def _main(self):
		try:
			rels = self.package.read("_rels/.rels")
		except rezip.ZipRefused:
			return "word/document.xml"
		found = re.search(rb'Type="[^"]*/officeDocument"[^>]*Target="/?([^"]+)"', rels) or re.search(
			rb'Target="/?([^"]+)"[^>]*Type="[^"]*/officeDocument"', rels)
		return found.group(1).decode("utf-8", "replace") if found else "word/document.xml"

	# --- The paragraphs and what is in them ---

	def q(self, local):
		return f"{self.w}:{local}" if self.w else local

	def _walk(self, container, cell=None):
		for child in container.children:
			if child.uri == W and child.local == "p":
				self._paragraph(child, cell)
			elif child.uri == W and child.local == "tbl":
				self._table(child)
			elif child.uri == W and child.local == "sdt":
				self._blockSdt(child, cell)
			elif child.uri == W and child.local == "customXml":
				self._walk(child, cell)
			elif child.uri == MC and child.local == "AlternateContent":
				choice = next((one for one in child.children if one.uri == MC and one.local in ("Choice", "Fallback")), None)
				if choice is not None:
					self._walk(choice, cell)

	def _table(self, table):
		rows = []
		for row in self._rows(table):
			cells = []
			for cell in self._cellsOf(row):
				start = len(self.paras)
				self._walk(cell, cell)
				cells.append((cell, self.paras[start:]))
			rows.append(cells)
		self.cells.append(rows)

	def _rows(self, node):
		for child in node.children:
			if child.uri == W and child.local == "tr":
				yield child
			elif child.uri == W and child.local in ("sdt", "customXml"):
				content = child.find(W, "sdtContent") if child.local == "sdt" else child
				if content is not None:
					yield from self._rows(content)

	def _cellsOf(self, node):
		for child in node.children:
			if child.uri == W and child.local == "tc":
				yield child
			elif child.uri == W and child.local in ("sdt", "customXml"):
				content = child.find(W, "sdtContent") if child.local == "sdt" else child
				if content is not None:
					yield from self._cellsOf(content)

	def _blockSdt(self, sdt, cell):
		content = sdt.find(W, "sdtContent")
		info = self._sdtInfo(sdt)
		if info is None or content is None:
			if content is not None:
				self._walk(content, cell)
			return
		paras = [child for child in content.children if child.uri == W and child.local == "p"]
		others = [child for child in content.children if not (child.uri == W and child.local in ("p", "bookmarkStart",
			"bookmarkEnd", "proofErr", "permStart", "permEnd"))]
		if len(paras) != 1 or others:
			# More than one paragraph, or a table, in one control: no field of a form; its words are read as they are.
			self._walk(content, cell)
			return
		number = len(self.sdts)
		info.update({"node": sdt, "content": content, "block": True, "para": len(self.paras)})
		self.sdts.append(info)
		self._paragraph(paras[0], cell, owner=("sdt", number))

	def _sdtInfo(self, sdt):
		"""A content control's facts: {"kind", "label", "options", "locked", "placeholder" (shown), "props"}, or None where it
		is no field of a form (a table of contents, a picture, one bound to the document's data)."""
		props = sdt.find(W, "sdtPr")
		if props is None:
			return None
		names = {child.local for child in props.children}
		if any(name in names for name in _NOT_FIELDS) or "dataBinding" in names:
			return None
		alias = props.find(W, "alias")
		tag = props.find(W, "tag")
		lock = props.find(W, "lock")
		info = {"props": props, "label": _clean(alias.get(W, "val", "")) if alias is not None else "",
			"tag": _humanName(tag.get(W, "val", "")) if tag is not None else "", "options": [], "values": [],
			"placeholder": props.find(W, "showingPlcHdr") is not None,
			"locked": lock is not None and lock.get(W, "val", "") in ("contentLocked", "sdtContentLocked")}
		box = props.find(W14, "checkbox")
		if box is not None:
			info["kind"] = CHECK
			checked = box.find(W14, "checked")
			info["checked"] = checked is not None and checked.get(W14, "val", "1") in ("1", "true", "on")
			for which, default in (("checkedState", "2612"), ("uncheckedState", "2610")):
				state = box.find(W14, which)
				try:
					info[which] = chr(int(state.get(W14, "val", default) if state is not None else default, 16))
				except ValueError:
					info[which] = chr(int(default, 16))
			return info
		listNode = props.find(W, "dropDownList") or props.find(W, "comboBox")
		if listNode is not None:
			info["kind"] = CHOICE
			info["list"] = listNode
			for item in listNode.findall(W, "listItem"):
				shown = item.get(W, "displayText", "") or item.get(W, "value", "")
				if shown and shown not in info["options"]:
					info["options"].append(shown)
					info["values"].append(item.get(W, "value", "") or shown)
			return info
		info["kind"] = TEXT
		info["date"] = props.find(W, "date") is not None
		info["multiline"] = False
		text = props.find(W, "text")
		if text is not None and text.get(W, "multiLine", "") in ("1", "true"):
			info["multiline"] = True
		return info

	def _paragraph(self, p, cell, owner=None):
		para = _Para(p, len(self.paras), cell)
		self.paras.append(para)
		self._inside(p, para, owner, {"field": None, "state": None})

	def _inside(self, node, para, owner, ctx):
		for child in node.children:
			if child.uri == W:
				local = child.local
				if local == "r":
					self._readRun(child, para, owner, ctx)
				elif local in ("hyperlink", "smartTag", "fldSimple", "ins", "customXml", "dir", "bdo"):
					self._inside(child, para, owner, ctx)
				elif local == "sdt":
					info = self._sdtInfo(child)
					content = child.find(W, "sdtContent")
					if content is None:
						continue
					if info is None or owner is not None:
						self._inside(content, para, owner, ctx)
						continue
					number = len(self.sdts)
					info.update({"node": child, "content": content, "block": False, "para": para.index})
					self.sdts.append(info)
					self._inside(content, para, ("sdt", number), ctx)
			elif child.uri == MC and child.local == "AlternateContent":
				choice = next((one for one in child.children if one.uri == MC and one.local in ("Choice", "Fallback")), None)
				if choice is not None:
					self._inside(choice, para, owner, ctx)

	def _readRun(self, run, para, owner, ctx):
		for child in run.children:
			if child.uri != W:
				continue
			local = child.local
			if local == "fldChar":
				kind = child.get(W, "fldCharType", "")
				if kind == "begin":
					data = child.find(W, "ffData")
					if data is not None and owner is None:
						number = len(self.legacies)
						self.legacies.append({"begin": child, "beginRun": run, "data": data, "para": para.index,
							"result": [], "separate": None, "end": None})
						ctx["field"] = number
					else:
						ctx["field"] = None
					ctx["state"] = "code"
				elif kind == "separate":
					ctx["state"] = "result"
					if ctx["field"] is not None:
						self.legacies[ctx["field"]]["separate"] = run
				elif kind == "end":
					if ctx["field"] is not None:
						self.legacies[ctx["field"]]["end"] = run
					ctx["field"] = ctx["state"] = None
				continue
			if ctx["state"] == "code":
				continue
			fieldOwner = owner
			if ctx["state"] == "result" and ctx["field"] is not None:
				fieldOwner = ("legacy", ctx["field"])
				self.legacies[ctx["field"]]["result"].append(child)
			if local == "t":
				text, offsets = xmlspans.unescape(self.data[child.startEnd:child.end], child.startEnd)
				for at, char in enumerate(text):
					para.chars.append((char, offsets[at], offsets[at + 1], fieldOwner))
					# Which w:t a character's bytes are in, so that a change finds its tag.
					self._tNodes[offsets[at]] = child
			elif local == "tab":
				para.chars.append(("\t", child.start, child.start, fieldOwner))
			elif local in ("br", "cr"):
				para.chars.append(("\n", child.start, child.start, fieldOwner))
			elif local == "noBreakHyphen":
				para.chars.append(("-", child.start, child.start, fieldOwner))

	# --- The fields ---

	def _find(self):
		order = []
		for number, info in enumerate(self.sdts):
			para = self.paras[info["para"]]
			order.append((info["node"].start, self._sdtField(number, info, para)))
		for number, info in enumerate(self.legacies):
			field = self._legacyField(number, info)
			if field is not None:
				order.append((info["begin"].start, field))
		blanks = 0
		for para in self.paras:
			for start, field in self._blanks(para, blanks):
				order.append((start, field))
				blanks += 1
		for start, field in self._cellFields():
			order.append((start, field))
		order.sort(key=lambda pair: pair[0])
		self.fields = [field for _start, field in order if field is not None]
		if len(self.fields) > MAX_FIELDS:
			raise FormRefused(f"{self.name} has more than {MAX_FIELDS} fields, which is more than VisionClaw goes through here.")

	def _before(self, para, at):
		"""The plain words of a paragraph before a field that begins at the byte at (another field's words as a tab)."""
		return "".join(char if own is None else "\t" for char, start, _e, own in para.chars if start < at)

	def _after(self, para, at):
		"""The plain words of a paragraph after a field that ends at the byte at, up to the next field."""
		text = []
		for char, start, _e, own in para.chars:
			if start < at:
				continue
			if own is not None:
				break
			text.append(char)
		return "".join(text)

	def _leftCell(self, para):
		"""The words of the cell to the left of the cell a paragraph is in, where it is a short label."""
		if para.cell is None:
			return ""
		for rows in self.cells:
			for row in rows:
				for at, (cell, paras) in enumerate(row):
					if cell is para.cell and at > 0:
						words = " ".join(one.text(every=True) for one in row[at - 1][1]).strip()
						return _label(words) if words and len(words.split()) <= 10 else ""
		return ""

	def _place(self, para):
		if para.cell is not None:
			for number, rows in enumerate(self.cells, 1):
				for rowNumber, row in enumerate(rows, 1):
					if any(cell is para.cell for cell, _paras in row):
						return f"the table{'' if len(self.cells) == 1 else ' ' + str(number)}, row {rowNumber}"
		return f"paragraph {para.index + 1}"

	def _sdtField(self, number, info, para):
		owner = ("sdt", number)
		shown = para.text(owner)
		before = _labelFrom(self._before(para, info["node"].start))
		label = info["label"] or info["tag"] or before or self._leftCell(para)
		if not label and info["kind"] == CHECK:
			# A check box's own words come after it: "[box] Send me the newsletter".
			label = _label(self._after(para, info["node"].endEnd))
		context = _clean(para.text(every=True))
		readOnly = info["locked"]
		data = {"sdt": number}
		if info["kind"] == CHECK:
			return Field(f"sdt{number}", label, CHECK, value=info["checked"], readOnly=readOnly, place=self._place(para),
				context=context, how="content control", data=data)
		empty = info["placeholder"] or bool(_PLACEHOLDER.match(shown.strip()))
		value = "" if empty else shown
		if info["kind"] == CHOICE:
			return Field(f"sdt{number}", label, CHOICE, options=info["options"], value=value if value in info["options"] else "",
				readOnly=readOnly, place=self._place(para), context=context, how="content control", data=data)
		return Field(f"sdt{number}", label, _kindOfBlank(label), value=value, readOnly=readOnly, place=self._place(para), context=context,
			multiline=info.get("multiline", False), how="content control", data=data)

	def _legacyField(self, number, info):
		data = info["data"]
		para = self.paras[info["para"]]
		owner = ("legacy", number)
		name = data.find(W, "name")
		status = data.find(W, "statusText")
		helpText = data.find(W, "helpText")
		said = ""
		for node in (status, helpText):
			if node is not None and node.get(W, "type", "text") == "text" and node.get(W, "val", ""):
				said = _label(node.get(W, "val", ""))
				break
		label = said or _labelFrom(self._before(para, info["begin"].start)) or self._leftCell(para)
		if not label and data.find(W, "checkBox") is not None and info["end"] is not None:
			label = _label(self._after(para, info["end"].endEnd))
		label = label or _humanName(name.get(W, "val", "") if name is not None else "")
		enabled = data.find(W, "enabled")
		readOnly = enabled is not None and enabled.get(W, "val", "1") in ("0", "false", "off")
		context = _clean(para.text(every=True))
		box = data.find(W, "checkBox")
		if box is not None:
			checked = box.find(W, "checked")
			default = box.find(W, "default")
			if checked is not None:
				on = checked.get(W, "val", "1") in ("1", "true", "on")
			else:
				on = default is not None and default.get(W, "val", "0") in ("1", "true", "on")
			return Field(f"legacy{number}", label, CHECK, value=on, readOnly=readOnly, place=self._place(para), context=context,
				how="old form field", data={"legacy": number})
		drop = data.find(W, "ddList")
		if drop is not None:
			options = [_clean(entry.get(W, "val", "")) for entry in drop.findall(W, "listEntry")]
			result = drop.find(W, "result")
			try:
				index = int(result.get(W, "val", "0")) if result is not None else 0
			except ValueError:
				index = 0
			value = options[index] if 0 <= index < len(options) else ""
			return Field(f"legacy{number}", label, CHOICE, options=options, value=value, readOnly=readOnly,
				place=self._place(para), context=context, how="old form field", data={"legacy": number})
		maxLength = None
		textInput = data.find(W, "textInput")
		if textInput is not None:
			limit = textInput.find(W, "maxLength")
			try:
				maxLength = int(limit.get(W, "val", "0")) or None if limit is not None else None
			except ValueError:
				maxLength = None
		value = para.text(owner).replace(" ", " ").replace(" ", " ").strip()
		if info["separate"] is None or info["end"] is None:
			readOnly = True
		return Field(f"legacy{number}", label, _kindOfBlank(label), value=value, readOnly=readOnly, maxLength=maxLength,
			place=self._place(para), context=context, how="old form field", data={"legacy": number})

	def _blanks(self, para, first):
		"""The printed blanks of a paragraph: [(their start in the part, Field)]."""
		found = []
		plain = [(at, char) for at, (char, _s, _e, own) in enumerate(para.chars) if own is None]
		if not plain:
			return found
		text = "".join(char for _at, char in plain)
		last = 0
		for match in _BLANK.finditer(text):
			start, end = match.start(), match.end()
			before = text[last:start]
			label = _labelFrom(before)
			after = text[end:]
			if not label:
				named = re.match(r"\s*\(([^)]{1,40})\)", after)
				label = _label(named.group(1)) if named else ""
			if not label and not before.strip() and para.index > 0:
				previous = self.paras[para.index - 1].text(every=True).strip()
				if previous and previous.endswith(":") and len(previous.split()) <= 8:
					label = _label(previous)
			last = end
			if not label:
				continue
			first_ = plain[start][0]
			last_ = plain[end - 1][0]
			key = f"blank{first + len(found)}"
			found.append((para.chars[first_][1], Field(key, label, _kindOfBlank(label), value="", place=self._place(para),
				context=_clean(para.text(every=True)), how="blank", data={"para": para.index, "from": first_, "to": last_,
				"text": text, "start": start, "end": end})))
		return found

	def _cellFields(self):
		"""Empty cells next to a label (in the same row) or under one (a row of labels over a row of empty cells)."""
		found = []
		count = 0

		def words(paras):
			return " ".join(one.text(every=True) for one in paras).strip()

		def isEmpty(paras):
			if not paras:
				return False
			return all(not one.chars for one in paras)

		def isLabel(paras):
			text = words(paras)
			return bool(text) and len(text.split()) <= 8 and len(text) <= 60 and not any(
				own is not None for one in paras for _c, _s, _e, own in one.chars) and not _BLANK.search(text)

		for rows in self.cells:
			for rowNumber, row in enumerate(rows):
				for at, (cell, paras) in enumerate(row):
					if not isEmpty(paras):
						continue
					label = ""
					if at > 0 and isLabel(row[at - 1][1]):
						label = _label(words(row[at - 1][1]))
					elif rowNumber > 0:
						above = rows[rowNumber - 1]
						if at < len(above) and all(isLabel(one[1]) for one in above) and isLabel(above[at][1]):
							label = _label(words(above[at][1]))
					if not label:
						continue
					para = paras[0]
					found.append((para.node.start, Field(f"cell{count}", label, _kindOfBlank(label), value="",
						place=self._place(para),
						context=label, how="table cell", data={"para": para.index})))
					count += 1
		return found

	# --- Filling ---

	def _rPrOf(self, run):
		"""A run's own properties, as bytes, without a style that only says it is a placeholder; b"" where none."""
		if run is None:
			return b""
		props = run.find(W, "rPr")
		if props is None:
			return b""
		raw = self.data[props.start:props.endEnd]
		for child in props.children:
			if child.uri == W and child.local == "rStyle" and "laceholder" in child.get(W, "val", ""):
				raw = raw.replace(self.data[child.start:child.endEnd], b"")
		return raw

	def _newRun(self, text, rPr=b""):
		t = self.q("t")
		return (f"<{self.q('r')}>".encode("utf-8") + rPr + f'<{t} xml:space="preserve">'.encode("utf-8")
			+ xmlspans.escape(text).encode("utf-8") + f"</{t}>".encode("utf-8") + f"</{self.q('r')}>".encode("utf-8"))

	def _replaceChars(self, para, indexes, value, changes):
		"""The characters at indexes (in order, of one paragraph) replaced by value: the first w:t they are in gets the new
		words in place of its own characters there, every other one loses its characters; a w:t gets xml:space="preserve"
		where its words would begin or end with a space."""
		byNode = {}
		for at in indexes:
			char, start, end, _own = para.chars[at]
			node = self._tNodes.get(start)
			if node is None or start == end:
				continue
			byNode.setdefault(node.start, [node, start, end])
			byNode[node.start][2] = end
		first = True
		for _key, (node, start, end) in sorted(byNode.items()):
			new = xmlspans.escape(value).encode("utf-8") if first else b""
			changes.append((start, end, new))
			tag = self.data[node.start:node.startEnd]
			if first and b"xml:space" not in tag and node.start not in self._spaced:
				# The new words keep their spaces: Word drops a space at the start or end of a w:t without it.
				self._spaced.add(node.start)
				changes.append((node.start, node.startEnd, xmlspans.setAttr(tag, "xml:space", "preserve")))
			first = False
		return not first

	def fill(self, form, values):
		changes = []
		for key, value in values.items():
			field = form.byKey(key)
			how = field.how
			if how == "content control":
				self._fillSdt(field, value, changes)
			elif how == "old form field":
				self._fillLegacy(field, value, changes)
			elif how == "blank":
				self._fillBlank(field, value, changes)
			elif how == "table cell":
				self._fillCell(field, value, changes)
		try:
			part = xmlspans.splice(self.data, changes)
			xmlspans.parse(part)
		except xmlspans.XmlRefused as e:
			raise FormRefused(f"The form of {self.name} could not be filled in: {e}.") from e
		return self.package.rebuild({self.partName: part})

	def _fillSdt(self, field, value, changes):
		info = self.sdts[field.data["sdt"]]
		props, content = info["props"], info["content"]
		if field.kind == CHECK:
			box = props.find(W14, "checkbox")
			checked = box.find(W14, "checked") if box is not None else None
			w14 = self.part.prefixes.get(W14) or "w14"
			if checked is not None:
				tag = self.data[checked.start:checked.startEnd]
				changes.append((checked.start, checked.startEnd, xmlspans.setAttr(tag, f"{w14}:val", "1" if value else "0")))
			elif box is not None:
				new = f'<{w14}:checked {w14}:val="{1 if value else 0}"/>'.encode("utf-8")
				changes.append((box.startEnd, box.startEnd, new))
			glyph = info["checkedState"] if value else info["uncheckedState"]
			para = self.paras[info["para"]]
			indexes = [at for at, (_c, _s, _e, own) in enumerate(para.chars) if own == ("sdt", field.data["sdt"]) and
				para.chars[at][1] != para.chars[at][2]]
			if indexes:
				self._replaceChars(para, indexes[:1], glyph, changes)
				if len(indexes) > 1:
					self._replaceChars(para, indexes[1:], "", changes)
			return
		placeholder = props.find(W, "showingPlcHdr")
		if placeholder is not None:
			changes.append((placeholder.start, placeholder.endEnd, b""))
		ownProps = props.find(W, "rPr")
		if info["block"]:
			p = next(child for child in content.children if child.uri == W and child.local == "p")
			firstRun = next((child for child in p.iter(W, "r")), None)
			rPr = self.data[ownProps.start:ownProps.endEnd] if ownProps is not None else self._rPrOf(firstRun)
			if self._selfClosing(p):
				tag = self.data[p.start:p.startEnd]
				changes.append((p.start, p.endEnd, tag[:-2].rstrip() + b">" + self._newRun(value, rPr) + f"</{self.q('p')}>".encode()))
				return
			ppr = p.find(W, "pPr")
			changes.append((ppr.endEnd if ppr is not None else p.startEnd, p.end, self._newRun(value, rPr)))
			return
		firstRun = next((child for child in content.iter(W, "r")), None)
		rPr = self.data[ownProps.start:ownProps.endEnd] if ownProps is not None else self._rPrOf(firstRun)
		if self._selfClosing(content):
			tag = self.data[content.start:content.startEnd]
			changes.append((content.start, content.endEnd, tag[:-2].rstrip() + b">" + self._newRun(value, rPr)
				+ f"</{self.q('sdtContent')}>".encode()))
			return
		changes.append((content.startEnd, content.end, self._newRun(value, rPr)))
		if field.kind == CHOICE:
			listNode = info.get("list")
			index = info["options"].index(value) if value in info["options"] else -1
			if listNode is not None and index >= 0:
				tag = self.data[listNode.start:listNode.startEnd]
				changes.append((listNode.start, listNode.startEnd, xmlspans.setAttr(tag, self.q("lastValue"),
					info["values"][index])))

	def _selfClosing(self, node):
		"""Whether an element is written as one tag (<w:p/>), which must be opened before anything goes into it."""
		return self.data[node.start:node.startEnd].endswith(b"/>")

	def _fillLegacy(self, field, value, changes):
		info = self.legacies[field.data["legacy"]]
		data = info["data"]
		if field.kind == CHECK:
			box = data.find(W, "checkBox")
			checked = box.find(W, "checked")
			if checked is not None:
				tag = self.data[checked.start:checked.startEnd]
				changes.append((checked.start, checked.startEnd, xmlspans.setAttr(tag, self.q("val"), "1" if value else "0")))
			elif self._selfClosing(box):
				tag = self.data[box.start:box.startEnd]
				changes.append((box.start, box.endEnd, tag[:-2].rstrip() + b">" + f'<{self.q("checked")} {self.q("val")}="'
					f'{1 if value else 0}"/></{self.q("checkBox")}>'.encode()))
			else:
				changes.append((box.end, box.end, f'<{self.q("checked")} {self.q("val")}="{1 if value else 0}"/>'.encode()))
			return
		if field.kind == CHOICE:
			drop = data.find(W, "ddList")
			index = field.options.index(value)
			result = drop.find(W, "result")
			if result is not None:
				tag = self.data[result.start:result.startEnd]
				changes.append((result.start, result.startEnd, xmlspans.setAttr(tag, self.q("val"), str(index))))
			elif self._selfClosing(drop):
				tag = self.data[drop.start:drop.startEnd]
				changes.append((drop.start, drop.endEnd, tag[:-2].rstrip() + b">" + f'<{self.q("result")} {self.q("val")}='
					f'"{index}"/></{self.q("ddList")}>'.encode()))
			else:
				changes.append((drop.startEnd, drop.startEnd, f'<{self.q("result")} {self.q("val")}="{index}"/>'.encode()))
		para = self.paras[info["para"]]
		owner = ("legacy", field.data["legacy"])
		indexes = [at for at, (_c, start, end, own) in enumerate(para.chars) if own == owner and start != end]
		shown = value
		if indexes and self._replaceChars(para, indexes, shown, changes):
			return
		if field.kind == CHOICE:
			# A list's entry chosen is its result: a field with no words shown needs no run.
			return
		separate = info["separate"]
		if separate is None:
			raise FormRefused(f'The field "{field.label}" cannot be filled in: its result has no place.')
		changes.append((separate.endEnd, separate.endEnd, self._newRun(shown, self._rPrOf(info["beginRun"]))))

	def _fillBlank(self, field, value, changes):
		para = self.paras[field.data["para"]]
		plain = [at for at, (_c, _s, _e, own) in enumerate(para.chars) if own is None]
		indexes = plain[field.data["start"]:field.data["end"]]
		text = field.data["text"]
		before = text[field.data["start"] - 1] if field.data["start"] > 0 else ""
		after = text[field.data["end"]] if field.data["end"] < len(text) else ""
		written = value
		if before and not before.isspace() and before not in "([\"'":
			written = " " + written
		if after and not after.isspace() and after not in ".,;:)]\"'!?":
			written = written + " "
		if not self._replaceChars(para, indexes, written, changes):
			raise FormRefused(f'The blank for "{field.label}" could not be filled in.')

	def _fillCell(self, field, value, changes):
		para = self.paras[field.data["para"]]
		p = para.node
		ppr = p.find(W, "pPr")
		rPr = b""
		if ppr is not None:
			mark = ppr.find(W, "rPr")
			if mark is not None:
				inner = b"".join(self.data[child.start:child.endEnd] for child in mark.children if not (child.uri == W and
					child.local in ("ins", "del", "moveFrom", "moveTo", "rPrChange", "rStyle")))
				rPr = f"<{self.q('rPr')}>".encode() + inner + f"</{self.q('rPr')}>".encode() if inner else b""
		tag = self.data[p.start:p.startEnd]
		if tag.endswith(b"/>"):
			changes.append((p.start, p.endEnd, tag[:-2].rstrip() + b">" + self._newRun(value, rPr) + f"</{self.q('p')}>".encode()))
		else:
			changes.append((p.end, p.end, self._newRun(value, rPr)))

	# --- The copy read again ---

	@staticmethod
	def verify(form, after, old, new, name, values, problems):
		try:
			differ = rezip.sameExcept(old, new, {_Word(old, name).partName})
		except (rezip.ZipRefused, FormRefused) as e:
			return [f"The copy could not be compared with the original: {e}"]
		if differ:
			problems.append("Other parts of the file changed: " + ", ".join(differ) + ".")
		before, copy = _Word(old, name), _Word(new, name)
		if len(before.paras) != len(copy.paras):
			problems.append("The copy has another number of paragraphs.")
			return problems
		filledParas = {}
		for key, value in values.items():
			field = form.byKey(key)
			if field.how in ("content control", "old form field"):
				again = after.byKey(key)
				wanted = bool(value) if field.kind == CHECK else value
				if again is None or again.value != wanted:
					problems.append(f'"{field.label or field.place}" holds "{again.value if again else ""}" in the copy, '
						f'not "{wanted}".')
				number = (before.sdts[field.data["sdt"]]["para"] if field.how == "content control" else
					before.legacies[field.data["legacy"]]["para"])
				filledParas.setdefault(number, []).append((field, value))
			else:
				filledParas.setdefault(field.data["para"], []).append((field, value))
		for at, (one, two) in enumerate(zip(before.paras, copy.paras)):
			if at not in filledParas:
				if one.text(every=True) != two.text(every=True):
					problems.append(f"The words of paragraph {at + 1} changed in the copy.")
				continue
			# What the paragraph's own words (outside its fields) must be: each blank's characters replaced by its value, as
			# fill writes it; an empty cell holding the value; else as they were.
			plainText = one.text()
			blanks = sorted((pair for pair in filledParas[at] if pair[0].how == "blank"), key=lambda pair: -pair[0].data["start"])
			for field, value in blanks:
				start, end = field.data["start"], field.data["end"]
				before_ = plainText[start - 1] if start > 0 else ""
				after_ = plainText[end] if end < len(plainText) else ""
				written = value
				if before_ and not before_.isspace() and before_ not in "([\"'":
					written = " " + written
				if after_ and not after_.isspace() and after_ not in ".,;:)]\"'!?":
					written += " "
				plainText = plainText[:start] + written + plainText[end:]
			for field, value in filledParas[at]:
				if field.how == "table cell":
					plainText = value
			if two.text() != plainText:
				problems.append(f'Paragraph {at + 1} reads "{two.text()}" in the copy, not "{plainText}".')
		return problems
