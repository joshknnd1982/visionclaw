# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw - a new Python program with a window started once, unseen, to notice that it stops with an error.

Found on 2026-12-23 with the real Qwen3 14B: its talking timer was valid Python, passed every reading, and stopped with an error as soon as it
was started, because a label was made on another part of the window than wxPython allows. No reading of a file finds all of that, and the
user must never be the one who finds it. So the program is started for a few seconds on a Windows desktop nobody sees (CreateDesktop and
SetThreadDesktop, read on Microsoft Learn on 2026-12-23), from a copy of its project, and its buttons are pressed once; what it reports goes to
Goose. Nothing of it is seen, takes the focus or is spoken.

The same day, inside NVDA: a timer that started without an error and never counted. So the buttons are pressed a second time with a number in every empty
field, because a program that is given nothing mostly only says so, and a timer that runs out with nothing bound to its event is told of too.

Only where the user lets Goose run programs by itself (the setting gooseAsk, "free"), only for a program with a window of wxPython, and never
where its source names something that deletes, sends, downloads or reaches outside its folder (goose.reaches) or talks with a voice of its
own. This prevents accidents; it is no sandbox. No NVDA imports.
"""
import os
import re

from . import accessible, goose, gooserun

SECONDS = 13
# How the launcher ends a program that was still running, as it must be, one that showed nothing and was over, and one with a timer nothing answers.
STILL, NOTHING, IDLE = 77, 78, 79
# Its main loop runs, or ended at once, and Windows has no window of it; and one that has a window nobody is shown.
GONE, HIDDEN = 80, 81
MAX_BYTES = 30 * 1048576
_LEFT_OUT = {".git", "dist", "build", "__pycache__", "node_modules", ".venv", "venv", "attached"}
# Buttons that end the program, or do something with files, other people or the outside, are not pressed.
_NOT_PRESSED = r"close|exit|quit|cancel|delete|remove|erase|save|open|browse|load|import|export|print|send|mail|upload|download|install|buy|pay|shut|restart|log ?(?:in|out|off)|sign|speech settings|link|web"

STARTED = "error: VisionClaw started the program and pressed its buttons, and "

LAUNCH = '''# Written by VisionClaw: starts a program on a desktop nobody sees, presses its buttons once, and ends it.
import ctypes, os, re, runpy, sys, threading, time
from ctypes import wintypes
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.CreateDesktopW.restype = wintypes.HANDLE
user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
desktop = user32.CreateDesktopW("VisionClawTry%d" % os.getpid(), None, None, 0, 0x10000000, None)
if not desktop or not user32.SetThreadDesktop(desktop):
	os._exit(@STILL@)
def end(code=@STILL@):
	sys.stderr.flush()
	os._exit(@IDLE@ if silent and code == @STILL@ else code)
late = threading.Timer(@SECONDS@, end)
late.daemon = True
late.start()
began = 0.0
try:
	import winsound
	winsound.Beep = winsound.PlaySound = winsound.MessageBeep = lambda *a, **k: None
except ImportError:
	pass
import wx
wx.Bell = lambda *a, **k: None
silent, heard, binds = [], [], wx.EVT_TIMER.Bind
def bound(target, *a, **k):
	heard.append(target)
	return binds(target, *a, **k)
wx.EVT_TIMER.Bind = bound
class Timer(wx.Timer):
	def Notify(self):
		owner = self.GetOwner()
		if not any(owner is one for one in heard):
			silent.append(self)
		return super().Notify()
wx.Timer = Timer
real = wx.App.MainLoop
def everything(window):
	for child in window.GetChildren():
		yield child
		yield from everything(child)
def press(app, again=True):
	every = [item for top in wx.GetTopLevelWindows() for item in everything(top)]
	todo = [item for item in every if isinstance(item, wx.Button) and item.IsEnabled() and not re.search(@NOT@, item.GetLabelText(), re.I)][:12]
	def step():
		if not todo:
			empty = [item for item in every if item and isinstance(item, wx.TextCtrl) and item.IsEditable() and item.IsEnabled() and not item.GetValue()] if again else []
			for item in empty:
				item.ChangeValue("3")
			if empty:
				press(app, False)
			else:
				wx.CallLater(700 if again else 4500, end)
			return
		button = todo.pop(0)
		wx.CallLater(120, step)
		if button:
			event = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
			event.SetEventObject(button)
			button.GetEventHandler().ProcessEvent(event)
	step()
entered = []
def there(app):
	tops = [top for top in wx.GetTopLevelWindows() if top]
	if not tops or not any(top.GetHandle() for top in tops):
		end(@GONE@)
	with open(path, encoding="utf-8", errors="replace") as f:
		behind = "TaskBarIcon" in f.read()
	if not behind and not any(top.IsShown() for top in tops):
		end(@HIDDEN@)
	press(app)
def loop(app, *a, **k):
	global began
	entered.append(app)
	began = time.monotonic()
	wx.CallLater(700, there, app)
	made = real(app, *a, **k)
	# Before anything was pressed: only a program without a window is over that soon.
	if time.monotonic() - began < 0.6:
		end(@GONE@)
	return made
wx.App.MainLoop = loop
path = sys.argv[1]
sys.argv = sys.argv[1:]
sys.path[0] = os.path.dirname(path)
runpy.run_path(path, run_name="__main__")
end(0 if entered else @NOTHING@)
'''


def launcher():
	return LAUNCH.replace("@STILL@", str(STILL)).replace("@NOTHING@", str(NOTHING)).replace("@IDLE@", str(IDLE)).replace("@GONE@", str(GONE)).replace("@HIDDEN@", str(HIDDEN)).replace("@SECONDS@", str(SECONDS - 3)).replace("@NOT@", repr(rf"\b(?:{_NOT_PRESSED})"))


def mayTry(folder, program):
	"""Whether a Python program of a project may be started unseen: a window of wxPython, and nothing in any of its files that reaches outside or talks by itself."""
	if program is None or program.kind != gooserun.WINDOW or "wx" not in program.uses or not program.path.lower().endswith((".py", ".pyw")):
		return False
	text = "\n".join(accessible.read(path) for path in gooserun.files(folder) if path.lower().endswith((".py", ".pyw")))
	return bool(text) and not goose.reaches(text, folder) and accessible.ownVoice(text) is None and not re.search(r"\b(?:subprocess|socket|requests|urllib|smtplib|webbrowser|ctypes|winreg|shutil|keyboard|pyautogui|os\.system|os\.startfile)\b", text)


def copy(folder, target):
	"""The project's own files copied for the trial. Returns whether they are few enough."""
	import shutil
	total = 0
	for at, folders, names in os.walk(folder):
		folders[:] = [name for name in folders if name.lower() not in _LEFT_OUT]
		for name in names:
			path = os.path.join(at, name)
			total += os.path.getsize(path)
			if total > MAX_BYTES:
				return False
			there = os.path.join(target, os.path.relpath(path, folder))
			os.makedirs(os.path.dirname(there), exist_ok=True)
			shutil.copyfile(path, there)
	return True


def wrong(err, code, target):
	"""What the program reported, as Python wrote it, for Goose, or "" where nothing went wrong. target: the folder of the trial's copy, which is left out."""
	text = str(err or "").replace("\r\n", "\n")
	if code == NOTHING and "Traceback" not in text:
		return STARTED + "it was over at once, because nothing keeps its window open: start wxPython's main loop at the end, with app.MainLoop()."
	if code == GONE and "Traceback (most recent call last)" not in text:
		return STARTED + (
			"no window of it came up: its main window is made with nothing at all, and then wxPython makes none. Give it None as its parent and a title: "
			"super().__init__(None, title=\"...\").")
	if code == HIDDEN and "Traceback (most recent call last)" not in text:
		return STARTED + "its window is made and never shown: call Show() on the main window before app.MainLoop()."
	if code == IDLE and "Traceback (most recent call last)" not in text:
		return STARTED + (
			"a timer of it runs out and nothing happens, so what the program is to do by itself never happens: a wx.Timer sends its event only to the window it was made with. Bind wx.EVT_TIMER on that window, with "
			"the timer as the source, and never on the timer itself.")
	if "Traceback (most recent call last)" not in text and (code in (0, STILL, None) or not re.search(r"\b\w*(?:Error|Exception)\b", text)):
		return ""
	at = text.find("Traceback (most recent call last)")
	block = text[max(at, 0):]
	# The first error only: what follows it mostly comes from it. The lines of the launcher and of Python's own files say nothing about the program.
	block = re.split(r"\n(?=Traceback \(most recent call last\))", block)[0]
	kept, lines = [], block.split("\n")
	keep = True
	for line in lines:
		if line.startswith("  File "):
			keep = os.path.normcase(target) in os.path.normcase(line)
		elif not line.startswith("    "):
			keep = True
		if keep:
			kept.append(line)
	short = "\n".join(kept).replace(target + os.sep, "").strip()
	return STARTED + f"it stopped with this error:\n{short[-1500:]}" if short else ""
