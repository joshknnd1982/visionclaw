# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the web page or document in front, read through NVDA for the VisionClaw chat (Group 8b, idea 8 of
# docs/PLAN-chatbot.md). When the chat is opened with NVDA+Alt+Q, what the user is in is remembered (remember): a web page or
# another document in NVDA's browse mode, a Word document, a LibreOffice Writer document, or another document NVDA reads as
# text; nothing of it is read then. When the user's own message asks for it ("discuss this page"), it is read (read): a
# piece at a time on NVDA's main thread, so that NVDA's speech goes on between the pieces, each piece as NVDA's own
# getTextWithFields gives it, made plain data (plainItems) for claw/documents/onscreen.py. The chat's worker thread waits
# between the pieces and stops when the user stops it.
#
# Read from NVDA's source (release-2026.3.1): a browse mode document is a BrowseModeDocumentTreeInterceptor whose text is
# offsets into the virtual buffer (virtualBuffers/__init__.py, VirtualBufferTextInfo, an OffsetsTextInfo; isAlive and
# isReady); a piece of it is made with textInfos.offsets.Offsets; its fields are NVDA's own (textInfos/__init__.py,
# FieldCommand: "controlStart", "controlEnd", "formatChange"). Word's document is moved by paragraphs (NVDAObjects/window/
# winword.py, WordDocumentTextInfo.move; NVDAObjects/UIA/__init__.py, UIATextInfo.move), its heading as a control field with a
# level, its page number and a list's prefix as format facts where the format configuration asks for headings, the page and
# lists (nvdaHelper/remote/winword.cpp). A LibreOffice Writer document is a CompoundDocument (appModules/soffice.py,
# SymphonyDocument; compoundDocuments.py): its text begins with the paragraphs LibreOffice shows, and a paragraph is moved to
# along flowsFrom and flowsTo (TreeCompoundTextInfo, CompoundTextInfo.move); a heading paragraph has the role heading and its
# level in positionInfo (SymphonyText._get_positionInfo). Nothing is pressed, typed or changed, and no focus is moved. Nothing
# of it is written to a log: it runs on the chat's own threads, inside debuglog.quiet().

import threading

from .claw import chatfront, host

if host.LINUX:
	from .onlinux import writer

# How much is read on NVDA's main thread at a time, at most: characters of a browse mode document, paragraphs of another.
CHUNK_CHARS = 20000
CHUNK_PARAGRAPHS = 40
# How much is read in all, at most; past it, reading stops and that is said.
MAX_CHARS = 2_000_000
# How far back a Writer document is moved to its first paragraph, at most.
MAX_BACK = 20000
# How long NVDA may take for one piece.
STEP_SECONDS = 15

_FORMAT_KEYS = ("heading-level", "style", "page-number", "line-prefix")
_FIELD_KEYS = ("level", "table-rownumber", "table-columnnumber", "table-id", "table-rowcount", "table-columncount", "landmark")
# The format configuration's parts that are read: everything else is off, so that NVDA does less.
_WANTED = ("reportHeadings", "reportTables", "reportLists", "reportPage", "reportLandmarks")
_BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "iexplore", "chromium", "waterfox", "librewolf", "vivaldi-bin", "epiphany")


class _Failed(Exception):
	pass


def _onMain(function, *args, seconds=STEP_SECONDS):
	"""Run a function on NVDA's main thread and give its result; raises _Failed where it failed or did not answer in time."""
	import wx
	if wx.IsMainThread():
		try:
			return function(*args)
		except Exception as e:
			raise _Failed(str(e)) from e
	box, done = {}, threading.Event()

	def run():
		try:
			box["value"] = function(*args)
		except Exception as e:
			box["error"] = e
		finally:
			done.set()

	wx.CallAfter(run)
	if not done.wait(seconds):
		raise _Failed("NVDA did not answer in time")
	if "error" in box:
		raise _Failed(str(box["error"]))
	return box.get("value")


def formatConfig():
	"""NVDA's document formatting configuration, with only what the chat reads turned on: headings, tables, lists, the page
	and landmarks; everything else off."""
	try:
		import config
		base = config.conf["documentFormatting"]
		keys = list(base.keys()) if hasattr(base, "keys") else []
		found = {}
		for key in keys:
			try:
				value = base[key]
			except Exception:
				continue
			found[key] = False if isinstance(value, bool) else 0 if isinstance(value, int) else value
	except Exception:
		found = {}
	for key in _WANTED:
		found[key] = True
	return found


def _fieldOf(field):
	role = field.get("role") if hasattr(field, "get") else None
	name = getattr(role, "name", None) or (str(role) if role is not None else "")
	out = {"role": str(name).lower()}
	for key in _FIELD_KEYS:
		value = field.get(key)
		if value not in (None, ""):
			out[key] = value
	states = field.get("states") or ()
	out["states"] = sorted(str(getattr(state, "name", state)).lower() for state in states)
	return out


def plainItems(items):
	"""NVDA's text with fields (str and textInfos.FieldCommand) as plain data: texts, {"start": field}, {"end": None} and
	{"format": facts}, each field with only what claw/documents/onscreen.py reads."""
	out = []
	for item in items or ():
		if isinstance(item, str):
			out.append(item)
			continue
		command = getattr(item, "command", None)
		field = getattr(item, "field", None) or {}
		if command == "controlStart":
			out.append({"start": _fieldOf(field)})
		elif command == "controlEnd":
			out.append({"end": None})
		elif command == "formatChange":
			out.append({"format": {key: field.get(key) for key in _FORMAT_KEYS if field.get(key) not in (None, "")}})
	return out


def wasCut(chunks):
	return any(isinstance(item, dict) and "cut" in item for chunk in chunks or () for item in chunk)


def _size(items):
	return sum(len(item) for item in items if isinstance(item, str))


# --- Remembering what is in front, at NVDA+Alt+Q ---

def remember():
	"""What the user is in that the chat can read through NVDA, or None: {"kind", "obj", "title", "app", "address"}. On NVDA's
	main thread, at the chat's key, before the chat window takes the front. Nothing is read: only the object is kept."""
	import api
	import controlTypes
	from . import webtools
	focus = api.getFocusObject()
	app = ""
	try:
		app = (focus.appModule.appName or "").lower()
	except Exception:
		pass
	try:
		windowTitle = api.getForegroundObject().name or ""
	except Exception:
		windowTitle = ""
	document = webtools.page()
	if host.LINUX and writer.isOffice(app) and writer.TITLE.search(windowTitle):
		# Linda reads a Writer document a paragraph at a time; the whole of it LibreOffice itself gives (onlinux/writer.py).
		return {"kind": chatfront.WRITER, "obj": focus.processID, "title": chatfront.titleOf(windowTitle, chatfront.WRITER), "app": app,
			"address": "", "window": windowTitle}
	if document is not None and app != "winword":
		title = webtools.title(document) or chatfront.titleOf(windowTitle, chatfront.PAGE)
		return {"kind": chatfront.PAGE, "obj": document, "title": title, "app": app, "address": webtools.address(document)}
	treeInterceptor = getattr(focus, "treeInterceptor", None)
	if app == "winword":
		# Word's own document; in Word's browse mode, the document its browse mode is made of.
		obj = getattr(treeInterceptor, "rootNVDAObject", None) if document is not None else focus
		if obj is not None and hasattr(obj, "makeTextInfo"):
			return {"kind": chatfront.WORD, "obj": obj, "title": chatfront.titleOf(windowTitle, chatfront.WORD), "app": app,
				"address": ""}
	if app == "soffice":
		try:
			import compoundDocuments
			if isinstance(treeInterceptor, compoundDocuments.CompoundDocument):
				return {"kind": chatfront.WRITER, "obj": treeInterceptor, "title": chatfront.titleOf(windowTitle,
					chatfront.WRITER), "app": app, "address": ""}
		except Exception:
			pass
	try:
		role, states = focus.role, focus.states
		if role in (controlTypes.Role.EDITABLETEXT, controlTypes.Role.DOCUMENT) and controlTypes.State.MULTILINE in states \
				and controlTypes.State.PROTECTED not in states:
			return {"kind": chatfront.TEXT, "obj": focus, "title": chatfront.titleOf(windowTitle, chatfront.TEXT), "app": app,
				"address": ""}
	except Exception:
		pass
	return None


# --- Reading it, when the user asks ---

def read(front, cancel, whole=False, progress=None):
	"""What NVDA reads of what was in front: (the pieces, as plain data for claw/documents/onscreen.build, or [], and None or
	the sentence that says why nothing was read). On the chat's worker thread; each piece is read on NVDA's main thread.
	cancel: the turn's stop. progress(text): says how far it is (optional)."""
	front = front or {}
	obj = front.get("obj")
	if obj is None:
		return [], chatfront.gone(front)
	kind = front.get("kind")
	try:
		if kind == chatfront.PAGE:
			return _readBuffer(obj, front, cancel, progress)
		if kind == chatfront.WRITER:
			if host.LINUX:
				return writer.pieces(obj, front.get("window"), MAX_CHARS, cancel, progress) or ([], chatfront.STOPPED)
			return _readWriter(obj, front, cancel, progress)
		return _readParagraphs(obj, front, cancel, progress)
	except _Failed:
		return [], chatfront.gone(front)


def _stopped(cancel):
	return cancel is not None and cancel.is_set()


def _bufferEnd(document):
	"""The length of a browse mode document's text; "gone" or "not ready" where it cannot be read now. Main thread."""
	if not getattr(document, "isAlive", True):
		return "gone"
	try:
		import treeInterceptorHandler
		running = getattr(treeInterceptorHandler, "runningTable", None)
		if running is not None and document not in running:
			return "gone"
	except ImportError:
		pass
	if not getattr(document, "isReady", True):
		return "not ready"
	import textInfos
	return int(document.makeTextInfo(textInfos.POSITION_ALL)._endOffset)


def _bufferPiece(document, start, end, config):
	import textInfos
	from textInfos.offsets import Offsets
	info = document.makeTextInfo(Offsets(start, end))
	return plainItems(info.getTextWithFields(config))


def _readBuffer(document, front, cancel, progress):
	end = _onMain(_bufferEnd, document)
	if end == "gone":
		return [], chatfront.gone(front)
	if end == "not ready":
		return [], chatfront.NOT_READY
	config = _onMain(formatConfig)
	limit = min(int(end), MAX_CHARS)
	chunks = []
	start = 0
	while start < limit:
		if _stopped(cancel):
			return [], chatfront.STOPPED
		stop = min(start + CHUNK_CHARS, limit)
		chunks.append(_onMain(_bufferPiece, document, start, stop, config))
		start = stop
		if progress is not None and end:
			progress(f"reading the page, {int(100 * start / max(limit, 1))} percent")
	if int(end) > limit:
		chunks.append([{"cut": limit}])
	return chunks, None


def _paragraphPiece(document, state, config):
	"""The next few paragraphs of a document, from where the piece before ended; None where none are left. Main thread."""
	import textInfos
	at = state.get("at")
	if at is None:
		at = document.makeTextInfo(textInfos.POSITION_FIRST)
		at.collapse()
	piece = at.copy()
	piece.collapse()
	moved = piece.move(textInfos.UNIT_PARAGRAPH, CHUNK_PARAGRAPHS, endPoint="end")
	if moved <= 0:
		return None
	items = plainItems(piece.getTextWithFields(config))
	after = piece.copy()
	after.collapse(end=True)
	if state.get("at") is not None and after.compareEndPoints(state["at"], "startToStart") <= 0:
		# The end did not move on: the last of it was read.
		state["last"] = True
	state["at"] = after
	if moved < CHUNK_PARAGRAPHS:
		state["last"] = True
	return items


def _readParagraphs(document, front, cancel, progress):
	config = _onMain(formatConfig)
	state = {}
	chunks, size = [], 0
	while not state.get("last"):
		if _stopped(cancel):
			return [], chatfront.STOPPED
		items = _onMain(_paragraphPiece, document, state, config)
		if items is None:
			break
		chunks.append(items)
		size += _size(items)
		if progress is not None:
			progress(f"reading the document, {size:,} characters so far")
		if size >= MAX_CHARS:
			chunks.append([{"cut": size}])
			break
	return chunks, None


def _writerStart(document):
	"""A Writer document's first paragraph: its text begins with what LibreOffice shows, and is moved back along flowsFrom.
	Main thread."""
	import textInfos
	at = document.makeTextInfo(textInfos.POSITION_FIRST)
	at.move(textInfos.UNIT_PARAGRAPH, -MAX_BACK)
	return at


def _paragraphFields(obj, text):
	"""One paragraph of a Writer document as plain data: a heading with its level, a cell of a table with its row and column,
	or a paragraph."""
	role = getattr(getattr(obj, "role", None), "name", "")
	role = str(role or "").lower()
	if role == "heading":
		level = 0
		try:
			level = int((obj.positionInfo or {}).get("level") or 0)
		except Exception:
			level = 0
		return [{"start": {"role": "heading", "level": level or 1, "states": []}}, text, {"end": None}, "\n"]
	parent = getattr(obj, "parent", None)
	parentRole = str(getattr(getattr(parent, "role", None), "name", "") or "").lower()
	if parentRole == "tablecell":
		table = getattr(parent, "parent", None)
		ident = getattr(table, "IA2UniqueID", None)
		if ident is not None:
			cell = {"role": "tablecell", "table-rownumber": getattr(parent, "rowNumber", 1),
				"table-columnnumber": getattr(parent, "columnNumber", 1), "states": []}
			return [{"start": {"role": "table", "table-id": f"writer-{ident}", "states": []}}, {"start": cell}, text,
				{"end": None}, {"end": None}]
	return [text, "\n"]


def _writerPiece(document, state):
	import textInfos
	at = state.get("at")
	if at is None:
		at = state["at"] = _writerStart(document)
	items = []
	for _ in range(CHUNK_PARAGRAPHS):
		paragraph = at.copy()
		paragraph.expand(textInfos.UNIT_PARAGRAPH)
		text = (paragraph.text or "").rstrip("\r\n")
		items.extend(_paragraphFields(getattr(paragraph, "_startObj", None), text))
		if not at.move(textInfos.UNIT_PARAGRAPH, 1):
			state["last"] = True
			break
	return items


def _readWriter(document, front, cancel, progress):
	state = {}
	chunks, size = [], 0
	while not state.get("last"):
		if _stopped(cancel):
			return [], chatfront.STOPPED
		items = _onMain(_writerPiece, document, state)
		chunks.append(items)
		size += _size(items)
		if progress is not None:
			progress(f"reading the document, {size:,} characters so far")
		if size >= MAX_CHARS:
			chunks.append([{"cut": size}])
			break
	return chunks, None
