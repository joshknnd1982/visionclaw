# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the window "Find the best fit for this computer" (docs/PLAN-janas-lookatmyquant.md, J7): what VisionClaw found
# about this computer, read line by line in a read-only box; a list of every build of Qwen 4 with each engine that can run
# it, the suggested one first; and one button that carries the chosen one out after a question that names every download.
# What is suggested, and every sentence, is claw/bestfit.py's; the work is janasupdate.Keeper's, away from NVDA's main
# thread, as a job that NVDA+Alt+P says how far it is and NVDA+Alt+X stops. Closing the window does not stop it.

import threading

import addonHandler
import gui
import ui
import wx

from . import engineupdate
from .claw import bestfit, debuglog, enginekinds, fitcheck, scan as scanModule
from .toolsui import _ask

addonHandler.initTranslation()


def _thread(work):
	threading.Thread(target=work, name="visionClaw-best-fit", daemon=True).start()


class BestFitDialog(wx.Dialog):
	"""here, facts: what janasupdate.Keeper.scan read. runner(work) runs the work away from NVDA's main thread, after(fn,
	*args) brings its end back there; tests give their own."""

	def __init__(self, parent, plugin, here, facts, request="", runner=None, after=None):
		# Translators: Title of the window that suggests a build of a model and an engine for this computer.
		super().__init__(parent, title=_("Find the best fit for this computer"))
		self.plugin, self.here, self.facts, self.request = plugin, here, facts, request
		self._runner, self._after = runner or _thread, after or wx.CallAfter
		self.busy = False
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the box that says what VisionClaw found about this computer and what it suggests.
		main.Add(wx.StaticText(self, label=_("&What VisionClaw found:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(620, 220))
		main.Add(self.text, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: Label of the list of builds of Qwen 4 with the engine that runs each.
		main.Add(wx.StaticText(self, label=_("&Choices, the suggested one first:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.list = wx.ListBox(self, size=(620, 160))
		main.Add(self.list, flag=wx.ALL | wx.EXPAND, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that downloads what the chosen build needs, if anything, and uses it, after a question.
		self.useBtn = wx.Button(self, label=_("&Download and use the chosen one..."))
		self.useBtn.Bind(wx.EVT_BUTTON, lambda evt: self.use())
		buttons.Add(self.useBtn, flag=wx.ALL, border=5)
		# Translators: Button that closes the window of the best fit for this computer. A job that has begun goes on.
		self.closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		self.closeBtn.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
		buttons.Add(self.closeBtn, flag=wx.ALL, border=5)
		main.Add(buttons, flag=wx.ALL | wx.ALIGN_RIGHT, border=5)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._onClose)
		self.fill()
		self.text.SetFocus()

	def _missing(self, entry):
		return self.plugin.runtime.catalog.missingBytes(entry)

	def fill(self):
		self.rows = bestfit.rows(self.plugin.runtime.catalog.entries(), self.here, self.facts, self.plugin.janas.tests())
		first = self.rows[0]
		self.text.SetValue("\n".join(
			[f"{bestfit.rowText(first, self._missing(first.entry))}. {first.why}", bestfit.headText(bestfit.janasRuns(self.facts))]
			+ scanModule.lines(self.here, self.facts)))
		self.list.Set([bestfit.rowText(row, self._missing(row.entry)) for row in self.rows])
		self.list.SetSelection(0)

	def use(self):
		if self.busy:
			# Translators: Said when the button is pressed while the chosen build is still being downloaded or tested.
			ui.message(_("VisionClaw is still working on it. Press NVDA+Alt+P to hear how far it is."))
			return
		row = self.rows[max(0, self.list.GetSelection())]
		missing = self._missing(row.entry)
		engineBytes = 0
		if row.engine == enginekinds.JANAS_ID and not self.plugin.janas.using():
			# Its size as it was on 2026-12-21; the exact one is asked of GitHub after the yes and checked.
			engineBytes = 78439830 if self.facts.arch == "x64" else 48702450
		question = bestfit.question(row, missing, engineBytes, self.here)
		if missing and fitcheck.diskOk(missing, self.here) is False:
			# The drive has too little room: said, nothing to ask.
			self.text.SetValue(question)
			self.text.SetFocus()
			return
		# Translators: Title of the question asked before a build of a model is downloaded and used.
		if not _ask(question, _("Use this build?"), self):
			return
		self.busy = True
		cancel = threading.Event()
		# Translators: What VisionClaw is doing, as a status update says it: "Still setting up Qwen 4".
		job = engineupdate._job(self.plugin, _("setting up Qwen 4"), cancel)
		# Translators: Said when VisionClaw begins to download or set up the chosen build of a model.
		ui.message(_("Setting it up. Press NVDA+Alt+P to hear how far it is, and NVDA+Alt+X to stop."))

		def work():
			try:
				said = self.plugin.janas.setUp(row, self.request or "Find the best fit for this computer (the window)", job, cancel)
			except Exception as e:
				debuglog.error("engine", "The set-up of the best fit failed", e)
				said = f"It could not be set up: {e}. What changed can be seen in the models window, NVDA+Alt+M."
			finally:
				engineupdate._end(self.plugin, job)
			self._after(self._done, said)
		self._runner(work)

	def _done(self, said):
		ui.message(said)
		if not self:
			return
		self.busy = False
		self.fill()
		self.text.SetValue(said + "\n\n" + self.text.GetValue())

	def _onClose(self, evt):
		self.Destroy()


def show(plugin, here, facts, request=""):
	"""Open the window, on NVDA's main thread."""
	from . import dialogs
	dialogs.show(BestFitDialog(gui.mainFrame, plugin, here, facts, request))


def ask(plugin):
	"""The button in the models window: read the computer away from NVDA's main thread, then open the window."""
	# Translators: Said when VisionClaw begins to read what this computer has, to suggest a build of a model.
	ui.message(_("Looking at this computer."))

	def work():
		try:
			here, facts = plugin.janas.scan()
		except Exception as e:
			debuglog.error("engine", "This computer could not be read for the best fit", e)
			wx.CallAfter(ui.message, f"This computer could not be read: {e}.")
			return
		wx.CallAfter(show, plugin, here, facts)
	_thread(work)
