# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""More of what VisionClaw does in a real Linda without a model: a look at a window by one of its small programs, one finger on
the screen, the cleaning of the drive, and what is in the system tray. What changes something asks first, and is answered by keys."""
import json
import re
import subprocess
import sys
from pathlib import Path

import desktopSession
from test_visionclaw_actions import NO, YES, _open, _until, session  # noqa: F401 - session is a fixture
from visionclawRig import HERE, SONA_KEYS


def test_aDeeperLook(session):  # noqa: F811
	_open(session)
	words = "run the AT-SPI tree helper on this window and list everything"
	worked, said = session.ask("native_look", words, "AT-SPI tree helper", "it only looks", answer=NO)
	assert "You said no" in said, said
	worked, said = session.ask("native_look", words, "AT-SPI tree helper", "it only looks", answer=YES, timeout=120)
	assert worked and "Quarterly notebook" in said and "Save the note" in said, said
	worked, said = session.tool("native_info", "which native helpers do you have")
	assert worked, said


def test_aFinger(session, tmp_path):  # noqa: F811
	def notebook():
		return json.loads((tmp_path / "notebook.json").read_text(encoding="utf-8"))
	_open(session)
	worked, said = session.does("touch_gesture", "tap the Save the note button with one finger", first=("list_items",))
	assert worked, said
	_until(lambda: notebook()["saved"] == 1, f"The finger did not reach the button: {notebook()}", session)
	# Several fingers are the wheel's work here, and that is said.
	worked, said = session.does("touch_gesture", "swipe up with two fingers")
	assert worked and "wheel" in said, said
	worked, said = session.does("pen_stroke", "press firmly on the Save the note button for one second", first=("list_items",))
	assert worked and "no pressure" in said, said
	assert notebook()["saved"] == 2


def test_cleaning(session):  # noqa: F811
	# Only a folder well inside the user's own home is ever cleaned.
	cache = session.run("import os; os.environ['XDG_CACHE_HOME'] = result = os.path.join(os.path.expanduser('~'), '.cache-of-the-test')")
	picture = Path(cache) / "thumbnails" / "normal" / "old.png"
	picture.parent.mkdir(parents=True)
	picture.write_bytes(b"x" * 4000)
	worked, said = session.tool("clean_disk", "delete the old thumbnails")
	assert worked and "Nothing was deleted" in said and picture.exists(), said
	# A file that was just made is not old; what counts as old is set to now for this test.
	session.run("from globalPlugins.visionClaw.claw import diskspace\ndiskspace.DAYS = 0")
	worked, said = session.ask("clean_disk", "delete the old thumbnails", "pictures of files", answer=NO)
	assert "You said no" in said and picture.exists(), said
	worked, said = session.ask("clean_disk", "delete the old thumbnails", "pictures of files", answer=YES)
	assert worked and not picture.exists() and picture.parent.exists(), said


def test_abilities(session):  # noqa: F811
	"""What VisionClaw does by itself, without a model and without Goose, where it has a PowerShell command on Windows: what only
	looks asks nothing, what changes something asks first and can be undone, and what would take speech away is refused."""
	letters = Path(session.run("from globalPlugins.visionClaw.onlinux import programs\nresult = programs.userFolders()['documents']")) / "Letters"
	letters.mkdir(parents=True)
	(letters / "rent.txt").write_text("Dear Ann,\nthe budget for March is 300.\n", encoding="utf-8")
	(letters / "tea.txt").write_text("Buy tea.\n", encoding="utf-8")
	mark = session.desktop.mark()
	worked, said = session.tool("ps_look", "find the lines that mention budget in my Documents folder")
	assert worked and "rent.txt" in said and "budget for March" in said and "tea.txt" not in said, said
	for request, *parts in (("list the running programs with a window", "Fixture window"), ("what time zone is this", "time zone"), ("how many lines are in rent.txt", "2"),
			("is grep on this computer", "grep"), ("what is the folder on my path", "")):
		worked, said = session.tool("ps_look", request)
		assert worked and all(part in said for part in parts), (request, said)
	assert "VisionClaw asks" not in "\n".join(session.spoken(mark))
	archive, words = letters.parent / "letters.zip", "zip up my Letters folder into letters.zip"
	worked, said = session.ask("ps_do", words, "Pack the folder", "letters.zip", answer=NO)
	assert "You said no" in said and not archive.exists(), said
	worked, said = session.ask("ps_do", words, "Pack the folder", "letters.zip", answer=YES)
	assert worked and "Packed 2 files" in said and archive.exists(), said
	worked, said = session.does("undo_change", "undo that")
	assert worked and "trash" in said and not archive.exists() and letters.exists(), said
	# Ending the screen reader takes speech away, and no yes is asked for it.
	mark = session.desktop.mark()
	worked, said = session.tool("ps_do", "force close Linda")
	assert not worked and "VisionClaw does not end Linda" in said, said
	assert "VisionClaw asks" not in "\n".join(session.spoken(mark))
	worked, said = session.tool("ps_look", "are file extensions shown")
	assert worked and "shows every file's name whole" in said, said
	worked, said = session.tool("ps_look", "use PowerShell to read the registry value Version")
	assert not worked and "VisionClaw does not do this on Linux: reading the registry." in said, said
	# As the skills window shows them: none names what is only there on Windows, but those that say so themselves.
	shown = session.run('''
		from globalPlugins.visionClaw import skillsui
		result = [(one.linux, skillsui.abilityText(one)) for one in visionClaw().psAbilities.all()]
	''')
	assert len(shown) > 100 and not [text for kind, text in shown if kind != "windows" and re.search(r"Windows|PowerShell|NVDA|registry|Recycle", text)], shown


def test_keysOfTheDesktop(session, tmp_path):  # noqa: F811
	"""What a key with the Super key does comes from the desktop's own list, and is the whole answer."""
	assert SONA_KEYS.is_file(), f"{SONA_KEYS} was not brought along"
	session.run(f"import os; os.environ.update(XDG_CURRENT_DESKTOP='Sona', SONA_KEYS={str(SONA_KEYS)!r}, XDG_CONFIG_HOME={str(tmp_path / 'no-own-keys')!r})")
	for words, answer in (("what happens when I press Windows+L", "Windows+L does nothing on the Sona desktop. Control+Alt+L locks the screen."),
			("does Super+L lock the computer", "Super+L does nothing on the Sona desktop. Control+Alt+L locks the screen."),
			("what does Windows+E do", "Windows+E opens Sona Files, the file manager, on your home folder.")):
		assert session.tool("look_up", words) == (True, answer), words
	# It is a question for plain code: no model is asked what to do with it, and nothing is locked or pressed.
	job = session.run("from globalPlugins.visionClaw.claw import planner\nresult = planner.decided('does Windows+L lock the computer', visionClaw().orchestrator.registry)")
	assert job == "nvda_question", job
	# A key that is not the desktop's is looked up as before, and so is everything where the list is not there.
	worked, said = session.tool("look_up", "what does Control+Alt+L do")
	assert worked and "lock" in said.lower(), said
	session.run("import os; os.environ['SONA_KEYS'] = '/nowhere'")
	worked, said = session.tool("look_up", "what happens when I press Windows+L")
	assert worked and "nothing on the Sona desktop" in " ".join(said.split()), said


def test_lindasLog(session):  # noqa: F811
	"""Questions about Linda's own log: this run, the run before with a crash as Python writes it, and an object's facts."""
	worked, said = session.tool("nvda_log", "how long has Linda been running")
	assert worked and "This run of Linda, version" in said and "It runs with Python 3." in said, said
	worked, said = session.tool("nvda_log", "what errors are in Linda's log")
	assert worked, said
	folder = Path(session.run("import globalVars, os; result = os.path.dirname(globalVars.appArgs.logFileName)"))
	line = "INFO - core.main ({}) - MainThread (12):\nUsing Python version 3.13.5 (main)\n"
	(folder / "nvda-old.log").write_text(
		"INFO - __main__ (00:00:01.000) - MainThread (12):\nStarting NVDA version 2026.3.1 x86_64\n" + line.format("00:00:02.000"), encoding="utf-8")
	(folder / "nvda_crash-old.log").write_text(
		"Fatal Python error: Segmentation fault\n\nCurrent thread 0x00007f1c5c0b1740 [python3] (most recent call first):\n"
		'  File "/home/ann/.config/linda/addons/visionClawDriver/globalPlugins/visionClawDriver.py", line 40 in work\n'
		'  File "/nix/store/x-linda/share/linda/source/core.py", line 960 in main\n', encoding="utf-8")
	worked, said = session.tool("nvda_log", "did Linda crash")
	assert worked and "Linda crashed" in said and "Runs the tests of VisionClaw" in said, said
	# Her facts of an object, written to the log by Insert+F1, whose log viewer Escape closes.
	mark = session.desktop.mark()
	session.desktop.press("Insert+F1")
	session.heard("log viewer", since=mark)
	session.desktop.press("Escape")
	worked, said = session.tool("nvda_log", "what does the developer info in Linda's log say about its framework")
	assert worked and "AT-SPI" in said and "gtk" in said.lower(), said


def test_theTray(session, tmp_path):  # noqa: F811
	"""What is in the system tray, the open windows, the notifications, the menu; and a click on an icon of the tray."""
	worked, said = session.tool("read_place", "what is in the system tray")
	assert not worked and "Sona Manager" in said, said
	clicks = tmp_path / "clicks.txt"
	tray = subprocess.Popen([sys.executable, str(HERE / "tray.py"), str(clicks)], stdout=subprocess.PIPE, text=True)
	try:
		assert tray.stdout.readline().strip() == "ready"
		worked, said = session.tool("read_place", "what is in the system tray")
		assert worked and "has 1 icon" in said and "Zoom Workplace" in said and "Super+B" in said, said
		worked, said = session.does("click_item", "click Zoom Workplace in the system tray", first=("list_items",), item="Zoom Workplace")
		assert worked and clicks.read_text(encoding="utf-8").split() == ["Activate"], said
		worked, said = session.tool("read_place", "read my notifications")
		assert worked and "2 items" in said and said.index("Mail: New mail. From Ann") < said.index("Clock: Tea is ready"), said
		worked, said = session.tool("read_place", "what is on the taskbar")
		assert worked and "Fixture window" in said, said
		worked, said = session.tool("read_place", "what is in quick settings")
		assert worked and "Network" in said, said
		_open(session)
		worked, said = session.does("click_item", "click the Fixture window on the taskbar", first=("list_items",), item="Fixture window")
		assert worked, said
		_until(lambda: "Fixture window" in desktopSession.activeTopLevelNames(), "The window did not come to the front", session)
	finally:
		tray.kill()
		tray.wait()


def test_backToTheChat(session):  # noqa: F811
	"""After a search in the user's browser the chat comes to the front again, with the focus in its message box."""
	session.run("onMain(visionClaw().showChat)")
	name = session.run("""
		import time
		import wx
		found = lambda: next((one.GetTitle() for one in wx.GetTopLevelWindows() if type(one).__name__ == "ChatDialog" and one.IsShown()), "")
		end = time.monotonic() + 10
		while not onMain(found) and time.monotonic() < end:
			time.sleep(0.1)
		result = onMain(found)
	""")
	assert name
	desktopSession.activate("Fixture window")
	back = session.run("""
		import wx
		from globalPlugins.visionClaw import chatweb
		dialog = next(one for one in wx.GetTopLevelWindows() if type(one).__name__ == "ChatDialog")
		result = [chatweb.NvdaBrowser(dialog).back(), onMain(lambda: wx.Window.FindFocus() is dialog.message)]
	""")
	assert back == [True, True] and name in desktopSession.activeTopLevelNames(), (back, name, desktopSession.activeTopLevelNames())


def test_aVoiceOfItsOwn(session):  # noqa: F811
	"""Linda's Speech settings open for VisionClaw's voice, in a configuration profile of its own, and the user's voice is back
	when they are closed."""
	mark = session.desktop.mark()
	number = session.begin("""
		from globalPlugins.visionClaw import ownvoice
		result = [onMain(ownvoice.check), onMain(ownvoice.customise), onMain(ownvoice.profileName)]
	""")
	problem, said, name = session.result(number)
	assert problem == "" and name and "Linda's Speech settings are open" in said, (problem, said, name)
	session.heard("Speech", since=mark)
	assert session.run("import config; result = config.conf.profiles[-1].name") == name
	mark = session.desktop.mark()
	session.desktop.press("Escape")
	session.heard("VisionClaw's voice is set", since=mark)
	assert session.run("import config; result = len(config.conf.profiles)") == 1
	mark = session.desktop.mark()
	session.run("from globalPlugins.visionClaw import ownvoice; onMain(ownvoice.say, 'This is VisionClaw speaking.')")
	session.heard("This is VisionClaw speaking", since=mark)
	worked, said = session.tool("controller_info", "is a game controller connected")
	assert worked and "No game controller" in said and "Windows" not in said, said
