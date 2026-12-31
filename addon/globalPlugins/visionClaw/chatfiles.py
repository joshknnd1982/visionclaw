# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - files for the VisionClaw chat, on NVDA's side (docs/PLAN-chatbot.md, Phase 2b): the files copied to the
# clipboard, a file named in words found in the user's own folders, the file the user is on in File Explorer or on the
# desktop, and the runner that hands a file in an old format to LibreOffice through psrun.native. Nothing here opens,
# copies, moves or changes a file of the user's: a path is only handed to the chat's reader (claw/documents), which
# reads it. The chat calls all of it inside debuglog.quiet(), so nothing of it is written to a log.

import os

from .claw import documents
from .claw import chatdocs, chatsound

# At most this many documents found by words are offered to choose from.
MAX_FOUND = 12


def clipboardFiles():
	"""The files copied to the clipboard (Control+C on files in File Explorer), as paths; [] where it holds none. Read
	with wxPython's FileDataObject, which reads Windows' CF_HDROP format (15): "A handle to type HDROP that identifies a
	list of files", the paths being "a double null-terminated character array" (Microsoft Learn, "Standard Clipboard
	Formats" and "Shell Clipboard Formats", read on 2026-12-16). The clipboard is opened, read and closed again; nothing
	on it is changed."""
	import wx
	board = wx.TheClipboard
	if not board.Open():
		return []
	try:
		if not board.IsSupported(wx.DataFormat(wx.DF_FILENAME)):
			return []
		data = wx.FileDataObject()
		if not board.GetData(data):
			return []
		return [path for path in data.GetFilenames() if path]
	finally:
		board.Close()


def clipboardPicture():
	"""The picture copied to the clipboard by a program (Windows' CF_BITMAP), as a PIL image in memory, where the clipboard
	holds a picture and no text; else None. Read with wxPython's BitmapDataObject; nothing on the clipboard is changed, and
	the picture is never written to a file."""
	import wx
	from PIL import Image
	board = wx.TheClipboard
	if not board.Open():
		return None
	try:
		if not board.IsSupported(wx.DataFormat(wx.DF_BITMAP)) or board.IsSupported(wx.DataFormat(wx.DF_UNICODETEXT)) \
				or board.IsSupported(wx.DataFormat(wx.DF_TEXT)):
			return None
		data = wx.BitmapDataObject()
		if not board.GetData(data):
			return None
		bitmap = data.GetBitmap()
	finally:
		board.Close()
	if not bitmap or not bitmap.IsOk():
		return None
	image = bitmap.ConvertToImage()
	width, height = image.GetWidth(), image.GetHeight()
	if not width or not height or width * height > 50_000_000:
		return None
	return Image.frombytes("RGB", (width, height), bytes(image.GetData()))


# How long NVDA's OCR may take for one picture of a page.
OCR_SECONDS = 30


def ocrLines(image, cancel=None):
	"""What NVDA's OCR (Windows' own OCR through NVDA's contentRecog.uwpOcr, VisionClaw's ocr.py) reads in a picture: its
	lines of words, each word with its place in the picture's pixels. Raises documents.DocumentError where OCR cannot be
	used on this computer, or did not answer in time."""
	from . import ocr
	lines = ocr.recognize(image, timeout=OCR_SECONDS)
	if lines is None:
		raise documents.DocumentError("NVDA's OCR is not available here.")
	return lines


def renderRunner(program, payload, stop, seconds):
	"""Runs claw/documents/render.py's fixed program, which makes pages of a PDF pictures with Windows' own PDF renderer:
	through psrun.program, the payload as data, ended with everything it started where the user stops it or it takes longer
	than seconds. (what it wrote, "" or a sentence where it did not run to its end)."""
	from . import psrun
	from .claw import host
	cancel = stop if hasattr(stop, "is_set") else None
	if host.LINUX:
		from .onlinux import pdfpages
		return pdfpages.render(payload, cancel, seconds)
	done = psrun.program(program, payload, cancel=cancel, timeout=seconds)
	if done.ended == psrun.STOPPED:
		return done.out or "", "it was stopped"
	if done.ended == psrun.TIMED_OUT:
		return done.out or "", f"it took more than {seconds} seconds"
	if done.ended:
		return done.out or "", done.problem or "it did not run to its end"
	return done.out or "", " ".join((done.err or "").split())[:300]


def mathSpeech(markup):
	"""The words NVDA's math speech says for an equation's MathML: mathPres.speechProvider, which is MathCAT in NVDA
	2026.3.1 (source/mathPres/__init__.py, initialize), asked on NVDA's main thread; only its words, never its speech
	commands. None where NVDA has no math speech or it did not answer."""
	import threading
	import wx
	box, done = {}, threading.Event()

	def run():
		try:
			import mathPres
			provider = getattr(mathPres, "speechProvider", None)
			if provider is not None:
				sequence = provider.getSpeechForMathMl(markup)
				box["words"] = " ".join(str(item) for item in sequence or () if isinstance(item, str))
		except Exception:
			pass
		finally:
			done.set()

	wx.CallAfter(run)
	done.wait(10)
	return " ".join(box.get("words", "").split()) or None


def findNamed(words, cancel=None):
	"""The documents in the user's own folders (Desktop, Documents, Downloads, Pictures, Music, Videos) whose names hold
	the telling words of what the user said, the newest first: [(name, folder, changed as text, path)]. The words are
	read by plain code (computer.fileWish); a kind of file named ("the budget spreadsheet") narrows it. A whole path
	that is a file is taken as it is."""
	from . import computertools
	from .claw import computer
	said = str(words or "").strip().strip("\"'")
	if os.path.isabs(said) and os.path.isfile(said):
		return [(os.path.basename(said), os.path.dirname(said), "", said)]
	wish = computer.fileWish(said)
	if not wish["words"] and not wish["kinds"]:
		return []
	wish["order"] = computer.NEWEST
	shown, hits, _folders, _cut = computertools.searchFiles(wish, cancel)
	found = []
	for (name, where, _size, changed, isFolder), hit in zip(shown, hits):
		path = hit[5]
		if isFolder or not (documents.kindOf(path) or path.lower().endswith(chatdocs.PICTURE_ENDINGS) or chatsound.isSound(path)):
			continue
		found.append((name, where, changed, path))
		if len(found) >= MAX_FOUND:
			break
	return found


def focusedFile():
	"""The file the user is on in File Explorer or on the desktop, or None: where the focus is an item of a list in
	Windows' own Explorer, the path Windows gives for the item with the focus (explorer.py). A folder is no file."""
	import api
	import controlTypes
	from . import explorer
	try:
		obj = api.getFocusObject()
		if not explorer.isExplorer(getattr(getattr(obj, "appModule", None), "appName", "")):
			return None
		if obj.role != controlTypes.Role.LISTITEM:
			return None
		front = api.getForegroundObject()
		onDesktop = getattr(front, "windowClassName", "") in ("Progman", "WorkerW")
		path = explorer.desktopFile(obj.name) if onDesktop else explorer.focusedFile(front.windowHandle, obj.name)
	except Exception:
		return None
	return path if path and os.path.isfile(path) else None


def officeRunner(program, arguments, stop, seconds):
	"""Runs LibreOffice for claw/documents/convert.py: by its full path with a list of arguments and no shell, ended with
	everything it started where the user stops it or it takes longer than seconds (psrun.native and its job object).
	(its exit number or None, "" or a sentence where it did not run to its end)."""
	from . import psrun
	cancel = stop if hasattr(stop, "is_set") else None
	done = psrun.native(program, arguments, cancel=cancel, timeout=seconds, cwd=os.path.dirname(program))
	if done.ended == psrun.STOPPED:
		return done.exit, "it was stopped"
	if done.ended == psrun.TIMED_OUT:
		return done.exit, f"it took more than {seconds} seconds"
	if done.ended:
		return done.exit, done.problem or "it did not run to its end"
	return done.exit, ""
