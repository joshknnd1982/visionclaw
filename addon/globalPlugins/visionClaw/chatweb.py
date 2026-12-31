# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the VisionClaw chat's searches in the user's own browser, read through NVDA (docs/PLAN-chatbot.md, Phase 5;
# the eleventh exception under "Local only" in CLAUDE.md). A search page or a result page is opened in the user's own
# browser the way an address the user opens is (webtools.openAddress), and NVDA's browse mode reads it: its title, its
# address, its text and its links. Nothing is pressed on a page, nothing is typed, and no page is fetched by the add-on's
# own code. When the search is done, the chat window is brought back to the front and NVDA's focus is checked to be in it.
# The steps of a search are claw/websearch.py's; this file only gives them NVDA's facts. Nothing of it is written to
# VisionClaw's log: it runs on the chat's own threads, inside debuglog.quiet().
#
# Read from NVDA's source (release-2026.3.1): a link's destination is its object's value in Firefox and Chromium alike
# (source/textInfos/__init__.py, _getLinkDataAtCaretPosition, which NVDA+K uses); browse mode's links are its quick
# navigation items of the type "link", each with its object (source/browseMode.py, TextInfoQuickNavItem.obj).

import threading
import time

from .claw import host

# How many links of a search page are read at most, and how long NVDA may take to answer one question about the page.
MAX_LINKS = 200
MAIN_SECONDS = 15
# How long the chat may take to have NVDA's focus again once it was brought to the front, and between two looks.
BACK_SECONDS = 2.0
BACK_STEP = 0.1


def onMain(function, *args, timeout=MAIN_SECONDS):
	"""Run a function on NVDA's main thread and give its result; None where it failed or NVDA did not answer in time."""
	import wx
	if wx.IsMainThread():
		try:
			return function(*args)
		except Exception:
			return None
	box, done = {}, threading.Event()

	def run():
		try:
			box["value"] = function(*args)
		except Exception:
			pass
		finally:
			done.set()

	wx.CallAfter(run)
	done.wait(timeout)
	return box.get("value")


def pageNow():
	"""(address, title) of the web page NVDA's focus is in, or None. Main thread."""
	from . import webtools
	document = webtools.page()
	if document is None:
		return None
	return webtools.address(document), webtools.title(document)


def pageRead():
	"""(title, text) of the web page NVDA's focus is in, or None. Main thread."""
	from . import webtools
	return webtools.pageText()


def pageLinks():
	"""The links of the web page NVDA's focus is in, in page order, as (words, address): the address is the link object's
	value, as NVDA's own NVDA+K reads it. Main thread."""
	from . import webtools
	document = webtools.page()
	if document is None:
		return []
	found = []
	try:
		nodes = document._iterNodesByType("link")
		for node in nodes:
			try:
				label = " ".join(str(node.label or "").split())
				obj = node.obj
				url = str(getattr(obj, "value", "") or "")
			except Exception:
				continue
			if label and url:
				found.append((label, url))
			if len(found) >= MAX_LINKS:
				break
	except Exception:
		return found
	return found


class NvdaBrowser:
	"""The user's own browser, as claw/websearch.py's searchBrowser works it: open(url), now(), read(), links(), back().
	dialog: the chat window, brought back to the front when the search is done."""

	def __init__(self, dialog):
		self.dialog = dialog

	def open(self, url):
		from . import webtools
		if host.LINUX:
			# Here, on the chat's own thread: the desktop's opener takes its time, and says it where no browser is there.
			webtools.openAddress(url)
			return
		onMain(webtools.openAddress, url)

	def now(self):
		return onMain(pageNow)

	def read(self):
		return onMain(pageRead)

	def links(self):
		return onMain(pageLinks) or []

	def back(self):
		"""Bring the chat window back to the front with the focus in its Message box, and check that NVDA's focus is in the
		chat. Returns whether it is; False where the window is gone."""
		dialog = self.dialog
		try:
			if not dialog:
				return False
			handle = onMain(_handleOf, dialog)
		except Exception:
			return False
		if not handle:
			return False
		from . import computertools
		try:
			computertools.focusWindow(handle)
		except Exception:
			pass

		def focusMessage():
			if dialog:
				dialog.Raise()
				dialog.message.SetFocus()
			return True

		onMain(focusMessage)
		end = time.monotonic() + BACK_SECONDS
		while True:
			if onMain(_inWindow, handle):
				return True
			if time.monotonic() > end:
				return False
			time.sleep(BACK_STEP)


def _handleOf(dialog):
	"""The window's handle, by which it is brought to the front. Main thread."""
	if not host.LINUX:
		return dialog.GetHandle()
	from .onlinux import x11
	return x11.ofTitle(dialog.GetTitle())


def _inWindow(handle):
	"""Whether NVDA's focus is in the window of a handle. Main thread."""
	if host.LINUX:
		from .onlinux import x11
		return x11.front() == handle
	import api
	import winUser
	focus = api.getFocusObject()
	window = getattr(focus, "windowHandle", None)
	if not window:
		return False
	try:
		return winUser.getAncestor(window, winUser.GA_ROOT) == handle or window == handle
	except Exception:
		return window == handle


def openAddress(url):
	"""A page a search read, opened again in the user's browser ("open source 2"). Main thread. The address is one the
	search read: http or https, never a private address (claw/websearch.py)."""
	from . import webtools
	from .claw import websearch
	if websearch.isPrivate(url):
		raise ValueError("Not an address on the internet.")
	webtools.openAddress(url)
