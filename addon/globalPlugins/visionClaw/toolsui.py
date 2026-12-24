# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the window of the tools VisionClaw downloaded (the button "Tools VisionClaw downloaded..." in the
# settings): what is on this computer and how much room it takes, read line by line in a read-only box, and a list of
# the tool packs VisionClaw itself installed, with a button that removes the chosen one. Remove asks first, always, with
# the question the tools' own removal words (toolpacks.Tools.removeQuestion), and goes through that removal
# (toolpacks.Tools.remove, winget, read back afterwards) as a job that can be asked about with NVDA+Alt+P; what it read
# back is said, and the window is read again. Nothing is ever downloaded from this window: a tool is asked for in words.
# A pack that did not come from VisionClaw is not in the list, and is never removed.

import threading

import addonHandler
import gui
import ui
import wx

from .claw import anytool, debuglog, gittool, toolpacks

addonHandler.initTranslation()


def _ask(question, title, parent):
	gui.mainFrame.prePopup()
	try:
		return gui.messageBox(question, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent) == wx.YES
	finally:
		gui.mainFrame.postPopup()


def _thread(work):
	threading.Thread(target=work, name="visionClaw-remove-tool", daemon=True).start()


class ToolsDialog(wx.Dialog):
	"""The tools VisionClaw downloaded, and the button that removes one it installed. runner(work) runs the removal away
	from NVDA's main thread, and after(fn, *args) brings its end back there; tests give their own."""

	def __init__(self, parent, plugin, runner=None, after=None):
		# Translators: Title of the window that says which tools VisionClaw downloaded.
		super().__init__(parent, title=_("Tools VisionClaw downloaded"))
		self.plugin = plugin
		self._runner = runner or _thread
		self._after = after or wx.CallAfter
		self._busy = False
		self._entries = []
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the box that says which tools VisionClaw downloaded and what is on this computer.
		main.Add(wx.StaticText(self, label=_("&What is on this computer:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(600, 240))
		main.Add(self.text, flag=wx.ALL | wx.EXPAND, border=10)
		# Translators: Label of the list of the tool packs VisionClaw itself installed, which can be removed here.
		main.Add(wx.StaticText(self, label=_("&Tools VisionClaw installed:")), flag=wx.LEFT | wx.RIGHT, border=10)
		self.packs = wx.ListBox(self, size=(600, 80))
		main.Add(self.packs, flag=wx.ALL | wx.EXPAND, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Button that removes the chosen tool pack, after a question.
		self.removeBtn = wx.Button(self, label=_("&Remove the chosen tool..."))
		# Translators: Button that closes the window.
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("C&lose"))
		for button in (self.removeBtn, closeBtn):
			buttons.Add(button, flag=wx.RIGHT, border=10)
		main.Add(buttons, flag=wx.ALL, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		self.removeBtn.Bind(wx.EVT_BUTTON, lambda e: self._remove())
		self.packs.Bind(wx.EVT_LISTBOX, lambda e: self._enable())
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		self.Bind(wx.EVT_CLOSE, self._onClose)
		self.refresh()
		self.text.SetFocus()

	def _tools(self):
		return getattr(self.plugin, "tools", None)

	def refresh(self):
		"""Read the tools again: what the box says, and which packs VisionClaw installed."""
		tools = self._tools()
		text = ""
		try:
			if tools is not None:
				tools.forget()
				text = tools.infoText() + "\n" + anytool.Shelf(tools).infoText() + "\n" + gittool.Shelf(tools).infoText()
		except Exception as e:
			debuglog.error("tools", "The list of tools could not be made", e)
			text = ""
		# Translators: Said in the window of the tools VisionClaw downloaded, where the list could not be made.
		text = text or _("The list of tools could not be made. Ask: what tools did you download.")
		# Translators: The last lines of the window that says which tools VisionClaw downloaded.
		text += "\n\n" + _(
			"Nothing is downloaded from this window. To get a tool, ask for it in words, as install adb: VisionClaw says "
			"what it is and where it comes from, and asks before anything is downloaded. To remove a tool VisionClaw "
			"installed, choose it in the list below and press Remove, or say remove and its name; it asks first.")
		self.text.SetValue(text)
		try:
			self._entries = [entry for entry in toolpacks.CATALOG if tools is not None and tools.ours(entry)] + (anytool.Shelf(tools).ours() + gittool.Shelf(tools).ours() if tools is not None else [])
		except Exception as e:
			debuglog.error("tools", "Which tools VisionClaw installed could not be read", e)
			self._entries = []
		self.packs.Set([entry["name"] for entry in self._entries])
		if self._entries:
			self.packs.SetSelection(0)
		self._enable()

	def _enable(self):
		self.removeBtn.Enable(bool(self._entries) and self.packs.GetSelection() != wx.NOT_FOUND and not self._busy)

	def _remove(self):
		at = self.packs.GetSelection()
		tools = self._tools()
		if self._busy or tools is None or at == wx.NOT_FOUND or at >= len(self._entries):
			return
		entry = self._entries[at]
		if str(entry.get("id") or "").startswith(anytool.PREFIX):
			tools = anytool.Shelf(tools)  # one of winget's tools, and no pack of the catalog
		elif str(entry.get("id") or "").startswith(gittool.PREFIX):
			tools = gittool.Shelf(tools)  # one from a GitHub releases page: its folder is deleted, and nothing goes online
		# Translators: Title of the question before a tool VisionClaw installed is removed.
		if not _ask(tools.removeQuestion(entry), _("Remove a tool"), self):
			# Translators: Said when the user answers no to removing a tool.
			ui.message(_("Nothing was removed."))
			return
		self._busy = True
		self._enable()
		board = getattr(self.plugin, "board", None)

		def work():
			job = board.begin(f"removing {entry['name']}", "Waiting for winget to uninstall it") if board is not None else None
			try:
				_worked, said = tools.remove(entry)
			except Exception as e:
				debuglog.error("tools", "A tool could not be removed", e)
				said = f"{entry['name']} could not be removed: {e}"
			finally:
				if job is not None:
					board.end(job, said=False)
			self._after(self._finished, said)

		self._runner(work)

	def _finished(self, said):
		self._busy = False
		ui.message(said)
		if self:
			self.refresh()

	def _onClose(self, event):
		if self._busy:
			# Translators: Said when the window is closed while a tool is being removed.
			ui.message(_("A tool is being removed. VisionClaw says when it is done."))
			event.Veto()
			return
		self.Destroy()


def show(plugin, parent=None):
	gui.mainFrame.prePopup()
	try:
		dialog = ToolsDialog(parent or gui.mainFrame, plugin)
		dialog.Show()
	finally:
		gui.mainFrame.postPopup()
