# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what Linda says of the lists and boxes in VisionClaw's own windows.
# Windows names a list after the words that stand before it. On Linux wxPython gives those words to the frame around the
# list, and the list itself has no name: Linda said "VisionClaw asks, list, Yes, do it" and never what was asked. Linda
# mends this in its own windows (linuxPlatform/ownGui.py, _repairLabels), and here VisionClaw's are mended the same way.
# Where a later Linda has that function no more, the question is spoken by VisionClaw itself.

import functools

import ui
import wx

from ..claw import debuglog


def name(window, question=""):
	"""Name each list and box in the window after the words before it, and the list of a question after the question, whose
	earlier lines Linda reads with the window. Whether it could be done."""
	try:
		from linuxPlatform import ownGui
		ownGui._repairLabels(window)
		lines = [line for line in question.splitlines() if line.strip()]
		if lines:
			gtk = ownGui._gtkCalls()
			for part in window.GetChildren():
				if isinstance(part, (wx.ListBox, wx.TextCtrl)):
					gtk.setAccessibleName(gtk.control(ownGui._widget(part)), lines[-1])
		return True
	except Exception as e:
		debuglog.error("addon", "The parts of a window could not be named for Linda", e)
		return False


def watch(window, question=""):
	"""The same, and once more whenever the window comes to the front: wxPython gives the words away anew when it is first
	shown. question: what the window asks, spoken where its parts cannot be named."""
	name(window, question)
	said = []

	def onActive(evt):
		evt.Skip()
		if evt.GetActive() and window and not name(window, question) and question and not said:
			said.append(True)
			wx.CallAfter(ui.message, question)
	window.Bind(wx.EVT_ACTIVATE, onActive)


def _watched(cls):
	begin = cls.__init__

	@functools.wraps(begin)
	def __init__(self, *args, **kwargs):
		begin(self, *args, **kwargs)
		if type(self) is cls:
			watch(self)
	cls.__init__ = __init__


def adopt(module):
	"""Watch every window a module of VisionClaw makes. Called once, when the module was loaded."""
	for cls in list(vars(module).values()):
		if isinstance(cls, type) and issubclass(cls, wx.TopLevelWindow) and cls.__module__ == module.__name__ and "__init__" in vars(cls):
			_watched(cls)
