# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A copy of VisionClaw with everything in it: made in its own window in a real Linda, and then a second Linda is started with it."""
import signal
import time
import zipfile

import desktopSession
from visionclawRig import Session, plain

REMEMBERED = "My sister's name is Ada."


def _make(session, folder, kind, *question):
	"""The window, filled in and answered; what Linda said until it was done."""
	mark = session.desktop.mark()
	session.run("onMain(visionClaw().showPortable)")
	print(session.heard("make a portable copy", "What goes into the copy", since=mark))
	# Of a field of several lines Linda reads the one with the cursor; the rest is read with the arrow keys.
	told = session.run("""
		import wx
		result = onMain(lambda: next(one for one in wx.GetTopLevelWindows() if type(one).__name__ == "PortableDialog").summary.GetValue())
	""")
	print(told)
	assert "The engine and the other programs belong to the system" in told
	mark = session.desktop.mark()
	number = session.begin(f"""
		import wx
		dialog = next(one for one in wx.GetTopLevelWindows() if type(one).__name__ == "PortableDialog")
		def fill():
			dialog.folder.SetValue({str(folder)!r})
			dialog.kind.SetSelection({kind})
			dialog._make()
		onMain(fill)
		result = dialog.nvdaBtn.IsShown()
	""")
	if question:
		session.heard(*question, since=mark)
		time.sleep(0.5)
		session.desktop.press("alt+y")
	assert session.result(number, 60) is False
	said = session.heard("Done.", since=mark, timeout=60)
	session.desktop.press("Return")
	time.sleep(0.5)
	session.desktop.press("Escape")
	print(said)
	return said


def _end(session):
	session.nvda.process.send_signal(signal.SIGTERM)
	assert session.nvda.waitForExit(20) == 0, session.nvda.describe()


def _first(desktop, tmp_path):
	session = Session(desktop, tmp_path)
	(session.data / "visionclaw" / "memories").mkdir(parents=True, exist_ok=True)
	(session.data / "visionclaw" / "memories" / "test-note.txt").write_text(REMEMBERED, encoding="utf-8")
	return session


def test_aFolderToCarryAround(desktop, tmp_path):
	session = _first(desktop, tmp_path)
	flash = tmp_path / "flash"
	flash.mkdir()
	said = _make(session, flash, 1, "Make the folder", "linda-portable")
	assert plain("start-linda.sh") in plain(said), said
	_end(session)
	made = flash / "linda-portable"
	assert "--config-path" in (made / "start-linda.sh").read_text(encoding="utf-8")
	assert (made / "nvda.ini").exists() and (made / "addons" / "visionClawDriver" / "manifest.ini").exists()
	assert (made / "addons" / "visionClaw" / "data" / "memories" / "test-note.txt").read_text(encoding="utf-8") == REMEMBERED
	# Another computer: nothing of VisionClaw's is there yet, and nothing is put there.
	other = tmp_path / "other"
	desktopSession.activate("Fixture window")
	again = Session(desktop, tmp_path, data=other, ready=made)
	folder = again.run("result = visionClaw().dataDir")
	assert folder.endswith("/addons/visionClaw/data"), folder
	assert again.run(f"import os; result = os.path.isfile(os.path.join({folder!r}, 'memories', 'test-note.txt'))")
	assert not (other / "visionclaw").exists(), list((other / "visionclaw").iterdir())
	_end(again)


def test_oneFile(desktop, tmp_path):
	session = _first(desktop, tmp_path)
	flash = tmp_path / "flash"
	flash.mkdir()
	_make(session, flash, 0)
	_end(session)
	made, = flash.glob("*.nvda-addon")
	# As Linda's add-on store unpacks it on another computer.
	config = Session._config(tmp_path / "config-there", None)
	addon = config / "addons" / "visionClaw"
	addon.rename(tmp_path / "before")
	with zipfile.ZipFile(made) as f:
		f.extractall(addon)
	other = tmp_path / "other"
	(other / "visionclaw" / "memories").mkdir(parents=True)
	(other / "visionclaw" / "memories" / "test-note.txt").write_text("mine", encoding="utf-8")
	again = Session(desktop, tmp_path, data=other, ready=config)
	# The data moved to where Linux keeps it; what that computer had already is kept.
	assert again.run("result = visionClaw().dataDir") == str(other / "visionclaw")
	assert (other / "visionclaw" / "memories" / "test-note.txt").read_text(encoding="utf-8") == "mine"
	assert not again.run("import os; result = os.path.exists(os.path.join(visionClaw().addonDir, 'data'))")
	_end(again)
