# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the read-only box "Tokens per second of the last answer", the same in every window where a model answers:
# the Ask VisionClaw window, the description window, the window of saved object names and the VisionClaw chat. The owner
# asked on 2026-12-15 for "a read-only edit box ... which displays info about tokens per sec after the given model
# responds to any request" (docs/PLAN-chatbot.md, Phase 1). The box is filled in without a word once the answer is
# complete, never while it is written; its timer stops when the window closes. What it says is plain code's
# (claw/speed.py).

import addonHandler
import wx

from .claw import speed as speedWords

addonHandler.initTranslation()

# While an answer is being written, how often the box looks whether it is complete.
CHECK_MS = 500


class _Timer(wx.Timer):
	"""A timer that belongs to no window: it calls tick itself, so that it never sends an event to a window that is gone.
	The box stops it as soon as its window is gone (SpeedBox.check)."""

	def __init__(self, tick):
		super().__init__()
		self._tickCall = tick

	def Notify(self):
		self._tickCall()


def label():
	# Translators: Label of the read-only box that says how fast the model wrote and read for the last answer, in tokens
	# per second. It is filled in once the answer is complete. The & marks the key that goes to the box with Alt.
	return _("&Tokens per second of the last answer:")


class SpeedBox:
	"""The label and the read-only, multi-line box, added to a window's sizer. watch(source) shows how fast a request's
	task or a speed.Record was, filled in once it is finished; None shows nothing yet (empty: no answer was asked for)."""

	def __init__(self, window, sizer, source=None, size=(560, 110), border=10, label=None):
		self.window = window
		self.label = wx.StaticText(window, label=label or globals()["label"]())
		sizer.Add(self.label, flag=wx.LEFT | wx.RIGHT, border=border)
		self.box = wx.TextCtrl(window, value="", size=size, style=wx.TE_MULTILINE | wx.TE_READONLY)
		sizer.Add(self.box, flag=wx.ALL | wx.EXPAND, border=border)
		self.source = None
		self.timer = None
		# The window's own id: while it is destroyed, wx hands over a plain wx.Window for it, never the same object, and
		# the destroy events of its controls come up to it too.
		self._windowId = window.GetId()
		window.Bind(wx.EVT_WINDOW_DESTROY, self._destroyed)
		if source is not None:
			self.watch(source)

	def watch(self, source):
		"""Show how fast this answer was: at once where it is finished, else once it is. Nothing is said."""
		self.stop()
		self.source = source
		if not self.box:
			return
		self.box.SetValue(speedWords.text(source) if source is not None else "")
		if source is not None and not getattr(source, "finished", True):
			self.timer = _Timer(self.check)
			self.timer.Start(CHECK_MS)

	def check(self):
		"""Look whether the answer is complete; then fill the box in and stop looking. Where the window is gone, only stop."""
		if self.source is None or not self.window or not self.box:
			self.stop()
			return
		if not getattr(self.source, "finished", True):
			return
		self.stop()
		self.box.SetValue(speedWords.text(self.source))

	def stop(self):
		if self.timer is not None:
			try:
				self.timer.Stop()
			except Exception:
				pass
			self.timer = None

	def running(self):
		return self.timer is not None and self.timer.IsRunning()

	def _destroyed(self, event):
		if event.GetId() == self._windowId:
			self.stop()
		event.Skip()

	def value(self):
		return self.box.GetValue() if self.box else ""
