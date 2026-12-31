# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the Ask VisionClaw window, the questions VisionClaw asks the user, and how a task's progress
# is put into words.

import contextlib
import os
import threading

import addonHandler
import gui
import ui
import wx

from . import speedui
from .claw import attached as attachedFiles
from .claw import chatfrom, host, policy
from .claw import voice as voiceWords
from .claw import task as taskModule

addonHandler.initTranslation()


# When the Ask window is opened to listen at once, how long NVDA is given to begin saying that it has opened.
LISTEN_AFTER_MS = 900
# While the last request still runs, how often the Ask window looks whether its answer is complete, to fill in the box
# "Tokens per second of the last answer" (speedui.py, claw/speed.py). Nothing is said when it is filled in.
SPEED_CHECK_MS = speedui.CHECK_MS

# What VisionClaw is busy with (claw/busy.py), set by the plugin: while a question to the user is open, no status
# update says that VisionClaw is still working.
board = None


def reasoningLabels():
	return [
		# Translators: Choices for how much the models think before they act.
		_("Automatic: decided for each request"),
		_("Off: fastest"),
		_("Low"),
		_("Medium"),
		_("High: slowest, most careful"),
	]


def gemmaThinkingLabels():
	"""The choices of the setting for Gemma 4's own thinking, in the order of claw/llm.py's GEMMA_THINKING."""
	return [
		# Translators: A choice for how Gemma 4 models think for themselves before they answer.
		_("As the setting above says: Gemma 4 thinks for itself only at Medium or High"),
		# Translators: A choice for how Gemma 4 models think for themselves before they answer.
		_("Off: Gemma 4 never thinks for itself and answers at once, fastest"),
		# Translators: A choice for how Gemma 4 models think for themselves before they answer.
		_("On, short: Gemma 4 thinks briefly before every answer and every piece of code"),
		# Translators: A choice for how Gemma 4 models think for themselves before they answer.
		_("On, long: Gemma 4 thinks at length before every answer and every piece of code, slowest"),
	]


def statusLabels():
	"""The choices of the setting for status updates, in the order of claw/busy.py's CHOICES."""
	return [
		# Translators: Choices for when VisionClaw says how far it is while a request or description takes long.
		_("After 10 seconds of quiet, and every 10 seconds while it lasts"),
		_("After 15 seconds of quiet, and every 15 seconds while it lasts (suggested)"),
		_("After 30 seconds of quiet, and every 30 seconds while it lasts"),
		_("After a minute of quiet, and every minute while it lasts"),
		_("Never: I press NVDA+Alt+P when I want to know"),
	]


def stepwiseLabels():
	return [
		# Translators: Choices for whether the models are asked one small question at a time.
		_("Automatic: only for the very small models"),
		_("Always: slower, for any model that makes mistakes"),
		_("Never"),
	]


def _popup(dialog):
	"""Show a modal dialog the way NVDA's own windows appear, and return its result."""
	gui.mainFrame.prePopup()
	try:
		return dialog.ShowModal()
	finally:
		gui.mainFrame.postPopup()


def _fromWorker(show, cancel=None):
	"""Run show() on the main thread and wait for its result on a worker thread. None if the task is stopped.
	Meanwhile VisionClaw waits for the user, so no status update is said."""
	with board.asking() if board is not None else contextlib.nullcontext():
		return _shown(show, cancel)


def _shown(show, cancel):
	if wx.IsMainThread():
		return show()
	done = threading.Event()
	box = {}

	def run():
		try:
			box["value"] = show()
		finally:
			done.set()

	wx.CallAfter(run)
	while not done.wait(0.2):
		if cancel is not None and cancel.is_set():
			return None
	return box.get("value")


def choose(question, choices, cancel=None):
	"""Ask the user to pick one of several choices. Returns its index, or None if they cancelled."""
	def show():
		# Translators: Title of the window in which VisionClaw asks the user to choose.
		dialog = wx.SingleChoiceDialog(gui.mainFrame, question, _("VisionClaw asks"), list(choices))
		dialog.SetSelection(0)
		if host.LINUX:
			from .onlinux import labels
			labels.watch(dialog, question)
		try:
			return dialog.GetSelection() if _popup(dialog) == wx.ID_OK else None
		finally:
			dialog.Destroy()
	return _fromWorker(show, cancel)


def askText(question, cancel=None):
	"""Ask the user to type an answer. Returns the text, or "" if they cancelled."""
	def show():
		# Translators: Title of the window in which VisionClaw asks the user a question.
		dialog = wx.TextEntryDialog(gui.mainFrame, question, _("VisionClaw asks"))
		try:
			return dialog.GetValue().strip() if _popup(dialog) == wx.ID_OK else ""
		finally:
			dialog.Destroy()
	return _fromWorker(show, cancel) or ""


def askAnswer(question, cancel=None):
	"""Ask the user to type an answer, where leaving it empty and pressing Escape mean different things: the text ("" where
	it was left empty), or None where they pressed Escape or Cancel (the chat's questions for what a form is missing)."""
	def show():
		# Translators: Title of the window in which VisionClaw asks the user a question.
		dialog = wx.TextEntryDialog(gui.mainFrame, question, _("VisionClaw asks"))
		try:
			return dialog.GetValue().strip() if _popup(dialog) == wx.ID_OK else None
		finally:
			dialog.Destroy()
	return _fromWorker(show, cancel)


class _KeepDialog(wx.Dialog):
	"""Asks whether to keep a change, and closes by itself, with the answer no, after some seconds.
	Used after switching the speech synthesizer or braille display: if the new one gives no output, the user
	cannot answer, and not answering switches back."""

	def __init__(self, parent, question, keepLabel, backLabel, seconds):
		# Translators: Title of the window that asks whether a new synthesizer or braille display works.
		super().__init__(parent, title=_("VisionClaw: does it work?"))
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label=question), flag=wx.ALL, border=10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		keep = wx.Button(self, wx.ID_YES, label=keepLabel)
		back = wx.Button(self, wx.ID_NO, label=backLabel)
		buttons.Add(keep)
		buttons.Add(back, flag=wx.LEFT, border=10)
		main.Add(buttons, flag=wx.ALL | wx.ALIGN_RIGHT, border=10)
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		keep.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_YES))
		back.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_NO))
		self.Bind(wx.EVT_CLOSE, lambda e: self.EndModal(wx.ID_NO))
		self._timer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, lambda e: self.EndModal(wx.ID_NO) if self.IsModal() else None, self._timer)
		self._timer.StartOnce(int(seconds * 1000))
		keep.SetFocus()


def confirmKeep(question, seconds, cancel=None):
	"""Ask whether to keep a change. True only if the user says yes within the time; silence means no."""
	def show():
		dialog = _KeepDialog(
			gui.mainFrame, question,
			# Translators: Buttons of the window that asks whether a new synthesizer or braille display works.
			_("&Keep it"), _("&Switch back"), seconds)
		try:
			return _popup(dialog) == wx.ID_YES
		finally:
			dialog.Destroy()
	return bool(_fromWorker(show, cancel))


def continueLabel():
	# Translators: Button of the Ask VisionClaw window and of the description window that goes on in the VisionClaw chat.
	return _("Contin&ue in chat")


def progressText(task):
	"""Where a task is, in a sentence."""
	state, step, steps, activity, seconds = task.progress()
	if state == taskModule.DONE:
		# Translators: Progress of a finished task.
		return _("Finished. {answer}").format(answer=task.answer)
	if state == taskModule.CANCELLED:
		# Translators: Progress of a task the user stopped.
		return _("The task was stopped.")
	if state == taskModule.FAILED:
		# Translators: Progress of a task that failed.
		return _("The task failed.")
	if steps and state in (taskModule.WORKING, taskModule.CHECKING, taskModule.WAITING):
		# Translators: Progress of a running task. {activity} is what it is doing.
		return _("{activity} {seconds} seconds so far.").format(activity=activity, seconds=seconds)
	# Translators: Progress of a task that has not started its steps yet.
	return _("{activity} {seconds} seconds so far.").format(activity=activity or _("Starting."), seconds=seconds)


def logText(task):
	"""Everything a task did, for reading afterwards."""
	lines = [_("Request: {request}").format(request=task.request), ""]
	for _seconds, kind, text in task.log:
		if kind == taskModule.SAY:
			continue  # a piece of the answer, which follows whole
		if kind == taskModule.ANSWER:
			lines += ["", _("Answer: {answer}").format(answer=text), ""]
		elif kind == taskModule.THINK:
			lines.append(_("Thinking, {text}").format(text=text))
		else:
			lines.append(text)
	return "\n".join(lines)


def _chooseFiles(parent):
	"""The paths chosen in Windows' own window for opening files, or []."""
	# Translators: Title of the window that attaches files to a request in the Ask VisionClaw window.
	dialog = wx.FileDialog(parent, _("Attach files to your request"), style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST)
	try:
		return list(dialog.GetPaths()) if dialog.ShowModal() == wx.ID_OK else []
	finally:
		dialog.Destroy()


def _clipFiles():
	from . import chatfiles
	return chatfiles.clipboardFiles()


class AskDialog(wx.Dialog):
	"""Where the user types a request. Enter sends it and closes the window, so the program the request is
	about has the focus again while VisionClaw works. onSend(request, reasoning) starts the task."""

	def __init__(self, parent, onSend, lastTask=None, reasoning=policy.AUTO, voice=None, listenNow=False, names=(),
			onContinue=None):
		"""voice: asking by voice (voiceui.Voice), or None for a window without it. listenNow: begin to listen as
		soon as the window is there. names: names that may be said, such as the program in front. onContinue(typed): goes on
		in the VisionClaw chat with the last request and what is typed here, and gives whether it did (Group 8b, idea 15 of
		docs/PLAN-chatbot.md); None for a window without the button."""
		# Translators: Title of the window for asking VisionClaw to do something.
		super().__init__(parent, title=_("Ask VisionClaw"))
		self._onSend = onSend
		self._onContinue = onContinue
		self._voice, self._names = voice, tuple(names or ())
		main = wx.BoxSizer(wx.VERTICAL)
		# Translators: Label of the box where the user types a request.
		main.Add(wx.StaticText(self, label=_("&What do you want VisionClaw to do?")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
		self.request = wx.TextCtrl(self, size=(560, -1), style=wx.TE_PROCESS_ENTER)
		main.Add(self.request, flag=wx.ALL | wx.EXPAND, border=10)
		# The files that go with the request (claw/attached.py). The list is there only while a file is attached, so that Tab does not stop at an empty list.
		self._files = []
		# Translators: Label of the list of files attached to a request in the Ask VisionClaw window.
		self.filesLabel = wx.StaticText(self, label=_("Attached &files (Delete takes one away):"))
		self.filesList = wx.ListBox(self, size=(560, 60))
		main.Add(self.filesLabel, flag=wx.LEFT | wx.RIGHT, border=10)
		main.Add(self.filesList, flag=wx.ALL | wx.EXPAND, border=10)
		self.filesLabel.Hide()
		self.filesList.Hide()
		row = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: Label of the choice of how much the models think.
		row.Add(wx.StaticText(self, label=_("&Reasoning:")), flag=wx.ALIGN_CENTER_VERTICAL)
		self.reasoning = wx.Choice(self, choices=reasoningLabels())
		self.reasoning.SetSelection(policy.REASONING_CHOICES.index(reasoning) if reasoning in policy.REASONING_CHOICES else 0)
		row.Add(self.reasoning, flag=wx.LEFT, border=8)
		main.Add(row, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
		# Translators: Label of the box that shows what VisionClaw did last time.
		main.Add(wx.StaticText(self, label=_("&Last task:")), flag=wx.LEFT | wx.RIGHT, border=10)
		last = logText(lastTask) if lastTask is not None else _(
			# Translators: Shown in the Ask VisionClaw window before any request was made.
			"Nothing yet. Examples of what you can ask:\n"
			"Make NVDA speak a little faster.\n"
			"What is on my screen?\n"
			"How do I read the title of this window?\n"
			"Press the Play button in this window.\n"
			"Give this program a hotkey that clicks Send.\n"
			"Write an add-on that beeps when a link gets the focus.\n"
			"Make NVDA speak faster, only in this program.\n"
			"Pick 14 March 2027 in this calendar.\n"
			"After a request you can also say: do that again, a bit more, the other way, say that again.\n\n"
			"To attach files to a request, press Control+O here, or copy them in File Explorer and press Control+V here.\n"
			"To speak your request, press Alt+V here, or NVDA+Alt+V from anywhere.\n"
			"While VisionClaw works: NVDA+Alt+P says the progress, NVDA+Alt+X stops the task."
		)
		self.log = wx.TextCtrl(self, value=last, size=(560, 220), style=wx.TE_MULTILINE | wx.TE_READONLY)
		main.Add(self.log, proportion=1, flag=wx.ALL | wx.EXPAND, border=10)
		# How fast the model wrote and read for the last request, in tokens per second, as the engine measured it: there
		# once a request was made, and filled in only when its answer is complete (speedui.SpeedBox, claw/speed.py).
		self.speed = None
		self.speedBox = None
		if lastTask is not None:
			self.speedBox = speedui.SpeedBox(self, main, lastTask)
			self.speed = self.speedBox.box
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		self.voiceBtn = None
		if voice is not None:
			# Translators: Button in the Ask VisionClaw window that listens to a request the user speaks.
			self._speakLabel = _("Speak your request (&V)")
			self.voiceBtn = wx.Button(self, label=self._speakLabel)
			self.voiceBtn.Bind(wx.EVT_BUTTON, lambda e: self.speak())
			buttons.Add(self.voiceBtn, flag=wx.RIGHT, border=10)
		# Translators: Button in the Ask VisionClaw window that attaches files to the request.
		attachBtn = wx.Button(self, label=_("Attac&h files..."))
		attachBtn.Bind(wx.EVT_BUTTON, lambda e: self.attachFiles())
		buttons.Add(attachBtn, flag=wx.RIGHT, border=10)
		# Translators: Button that sends the request to VisionClaw.
		sendBtn = wx.Button(self, label=_("&Send"))
		buttons.Add(sendBtn)
		if onContinue is not None:
			continueBtn = wx.Button(self, label=continueLabel())
			continueBtn.Bind(wx.EVT_BUTTON, lambda e: self.continueInChat())
			buttons.Add(continueBtn, flag=wx.LEFT, border=10)
		# Translators: Button that closes the Ask VisionClaw window.
		closeBtn = wx.Button(self, wx.ID_CLOSE, label=_("&Close"))
		buttons.Add(closeBtn, flag=wx.LEFT, border=10)
		main.Add(buttons, flag=wx.ALL | wx.ALIGN_RIGHT, border=10)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CLOSE)
		self.CentreOnScreen()
		self.request.Bind(wx.EVT_TEXT_ENTER, lambda e: self._send())
		sendBtn.Bind(wx.EVT_BUTTON, lambda e: self._send())
		closeBtn.Bind(wx.EVT_BUTTON, lambda e: self._close())
		self.Bind(wx.EVT_CLOSE, lambda e: self._close())
		self.Bind(wx.EVT_CHAR_HOOK, self._onKey)
		self.request.SetFocus()
		if listenNow and voice is not None:
			# NVDA first says that this window has opened. Listening begins a moment later and cuts that short, so
			# that NVDA's own voice is not what the microphone hears.
			wx.CallLater(LISTEN_AFTER_MS, lambda: self.speak() if self else None)

	@property
	def _speedTimer(self):
		"""The timer that looks whether the last request's answer is complete, or None once it is (speedui.SpeedBox)."""
		return self.speedBox.timer if self.speedBox is not None else None

	def _speedCheck(self):
		"""While the window is open and the last request runs: once its answer is complete, the box of tokens per second
		is filled in, without a word, and the looking stops."""
		if self and self.speedBox is not None:
			self.speedBox.check()

	def _stopSpeedCheck(self):
		if self.speedBox is not None:
			self.speedBox.stop()

	def _close(self):
		self._stopSpeedCheck()
		if self._voice is not None:
			self._voice.stop()
		self.Destroy()

	# --- Files attached to the request ---

	def _onKey(self, event):
		key = event.GetKeyCode()
		control, plain = event.ControlDown() and not event.ShiftDown() and not event.AltDown(), not (event.ControlDown() or event.ShiftDown() or event.AltDown())
		if control and key == ord("O"):
			self.attachFiles()
			return
		if control and key == ord("V") and self.FindFocus() is self.request and self.pasteFiles():
			return
		if plain and key in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE) and self.FindFocus() is self.filesList:
			self.takeAway()
			return
		event.Skip()

	def attachedNow(self):
		return tuple(self._files)

	def attach(self, paths):
		"""Attach files to the request, and say how many are attached now. A folder, a file that is not there and more than the most are said and left out."""
		found, left = attachedFiles.checked(list(self._files) + [str(path) for path in paths or ()])
		added = [path for path in found if path not in self._files]
		self._files = found
		self._showFiles()
		ui.message(" ".join([attachedFiles.attachedText(found, added)] + left))

	def attachFiles(self):
		"""The Attach files button and Control+O: Windows' own window for choosing files."""
		paths = _chooseFiles(self)
		if paths:
			self.attach(paths)
		self.request.SetFocus()

	def pasteFiles(self):
		"""Control+V in the request box: files copied in File Explorer are attached. False where the clipboard holds none, and then the text is pasted as always."""
		try:
			paths = _clipFiles()
		except Exception:
			paths = []
		if not paths:
			return False
		self.attach(paths)
		return True

	def takeAway(self):
		"""Delete in the list: the chosen file goes with the request no longer. The file itself is not touched."""
		index = self.filesList.GetSelection()
		if not 0 <= index < len(self._files):
			return
		name = os.path.basename(self._files.pop(index))
		self._showFiles(min(index, len(self._files) - 1))
		# Translators: Said in the Ask VisionClaw window when an attached file is taken away. {name} is the file; {now} says how many are attached now.
		ui.message(_("{name} was taken away. {now}").format(name=name, now=attachedFiles.attachedText(self._files)))
		if not self._files:
			self.request.SetFocus()

	def _showFiles(self, select=0):
		labels = []
		for path in self._files:
			try:
				size = attachedFiles.sizeSaid(os.path.getsize(path))
			except OSError:
				size = ""
			labels.append(", ".join(part for part in (os.path.basename(path), attachedFiles.kindSaid(path), size) if part))
		self.filesList.Set(labels)
		if labels:
			self.filesList.SetSelection(max(0, min(select, len(labels) - 1)))
		self.filesLabel.Show(bool(labels))
		self.filesList.Show(bool(labels))
		self.Layout()
		self.Fit()

	def _send(self):
		request = self.request.GetValue().strip()
		if not request:
			if self._files:
				ui.message(attachedFiles.NO_WORDS)
			return
		if self._onContinue is not None and chatfrom.wish(request):
			# "Continue this in the chat", typed or spoken here, means the button.
			self.continueInChat("")
			return
		reasoning = policy.REASONING_CHOICES[max(0, self.reasoning.GetSelection())]
		files = self.attachedNow()
		self._close()
		if files:
			self._onSend(request, reasoning, files)
		else:
			self._onSend(request, reasoning)

	def continueInChat(self, typed=None):
		"""Go on in the VisionClaw chat with the last request and its answer; what is typed in the box, and not sent, goes
		along. The window closes only where it went on."""
		if self._onContinue is None:
			return
		if self._onContinue(self.request.GetValue().strip() if typed is None else typed):
			self._close()

	# --- Asking by voice ---

	def speak(self):
		"""The voice button: begin to listen; while listening, stop and use what was said; while the speech model
		is being downloaded, stop the download. With no speech model yet, the user is asked whether to get one."""
		voice = self._voice
		if voice is None:
			return
		if voice.downloading():
			voice.stopDownload()
			return
		if voice.listening():
			voice.stop()
			return
		if not voice.ready():
			voice.offer(self, then=lambda: self.speak() if self else None)
			return
		# While the microphone is open NVDA must say nothing. A button that has the focus is read out when its
		# name changes, so the name is changed only when the focus is somewhere else.
		if not self.voiceBtn.HasFocus():
			# Translators: The voice button of the Ask VisionClaw window while VisionClaw listens.
			self.voiceBtn.SetLabel(_("Stop listening (&V)"))
		voice.start(self._voiceState, self._voiceDone, self._names)

	def _voiceState(self, state):
		if not self or self.voiceBtn is None:
			return
		if state == "thinking":
			# Translators: The voice button of the Ask VisionClaw window while the spoken words are worked out.
			self.voiceBtn.SetLabel(_("Working out what you said"))

	def _voiceDone(self, text, problem):
		"""What was heard is put into the box, where it can be read and changed, and is read out. Nothing is sent
		until the user presses Enter."""
		if not self:
			return  # the window was closed meanwhile
		self.voiceBtn.SetLabel(self._speakLabel)
		if text:
			before = self.request.GetValue().strip()
			self.request.SetValue(f"{before} {text}" if before else text)
			self.request.SetInsertionPointEnd()
			self.request.SetFocus()
			ui.message(voiceWords.saidText(text))
		elif problem:
			ui.message(problem)
