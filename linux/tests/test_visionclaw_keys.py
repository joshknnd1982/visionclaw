# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's keys in a real Linda without a model, and every tool the other tests do not use: each answers in words, none
breaks, and what works the mouse is seen in the program."""
import json
import re
import time

from test_visionclaw import _ended
from test_visionclaw_actions import NO, _open, _until, session  # noqa: F401 - session is a fixture
from visionclawRig import plain


def _notebook(tmp_path):
	return lambda: json.loads((tmp_path / "notebook.json").read_text(encoding="utf-8"))


def _key(session, key, *parts, timeout=15, rest=0.6):  # noqa: F811
	"""Press a key, hear these parts, and give back all that was said."""
	mark = session.desktop.mark()
	session.desktop.press(key)
	session.heard(*parts, since=mark, timeout=timeout)
	time.sleep(rest)
	said = "\n".join(session.spoken(mark))
	print(f"--- {key}\n{said}")
	return said


def _moveTo(session, name):  # noqa: F811
	"""Put the pointer of pointer mode on the middle of a control of the notebook."""
	session.run(f"""
		import api
		def move():
			found = next(one for one in api.getForegroundObject().recursiveDescendants if one.name == {name!r})
			place, mode = found.location, visionClaw().pointerMode
			mode.x, mode.y = place.left + place.width // 2, place.top + place.height // 2
		result = onMain(move)
	""")


def _toTheField(session):  # noqa: F811
	session.run("""
		import api
		def field():
			next(one for one in api.getForegroundObject().recursiveDescendants if one.role.name == "EDITABLETEXT").setFocus()
		result = onMain(field)
	""")
	time.sleep(1)


def test_theOverlay(session, tmp_path):  # noqa: F811
	notebook = _notebook(tmp_path)
	_open(session)
	typed = notebook()
	_key(session, "Insert+alt+o", "Overlay", "overlay document", timeout=60, rest=2)
	# Its first line is the window's title and how many items it has.
	_key(session, "Insert+Up", "Quarterly notebook", "items")
	for key in ("b", "x", "e", "h", "k", "d", "shift+b"):
		_key(session, key, "")
	_key(session, "control+Home", "items")
	# No key of the overlay reaches the program: not the letters, and not Tab, which would move its focus.
	assert notebook() == typed, (typed, notebook())
	for _line in range(40):
		if plain("Save the note") in plain(_key(session, "Tab", "", rest=0.4)):
			break
	else:
		raise AssertionError("the overlay does not have the button")
	session.desktop.press("space")
	_until(lambda: notebook()["saved"] == 1, "The overlay did not click the button", session)
	time.sleep(3)
	_key(session, "Escape", "")
	assert session.run("result = visionClaw()._overlayDoc is None")
	_ended(session)


def test_pointerMode(session, tmp_path):  # noqa: F811
	notebook = _notebook(tmp_path)
	_open(session)
	# In Linda's own thread, where its focus object may be asked.
	where = "import api\nresult = onMain(lambda: [api.getFocusObject().role.name, api.getFocusObject().name, api.getFocusObject().value])"
	place = "result = [visionClaw().pointerMode.x, visionClaw().pointerMode.y]"
	typed, focus = notebook(), session.run(where)
	_key(session, "Insert+alt+k", "Pointer mode")
	_key(session, "h", "arrow")
	_key(session, "b", "")
	_key(session, "p", "")
	mark = session.desktop.mark()
	steps = []
	for key in ("Right", "shift+Left", "shift+Up", "Down", "control+Right"):
		before = session.run(place)
		session.desktop.press(key)
		time.sleep(0.5)
		steps.append([key, before, session.run(place)])
	print(steps, session.spoken(mark))
	assert all(before != after for _press, before, after in steps), steps
	# Shift makes a small step: one of its keys does what the same key alone does, and less of it.
	far = {press: abs(after[0] - before[0]) + abs(after[1] - before[1]) for press, before, after in steps}
	assert 0 < far["shift+Left"] < far["Right"] and 0 < far["shift+Up"] < far["Down"] and far["control+Right"] > far["Right"], far
	# These keys are the pointer's alone: none is typed into the program or moves its focus.
	assert notebook() == typed and session.run(where) == focus, (typed, notebook(), focus, session.run(where))
	_moveTo(session, "Save the note")
	session.desktop.press("Return")
	_until(lambda: notebook()["saved"] == 1, "Enter did not click", session)
	# The slider is dragged by hand: G holds the button, the arrows move, G lets go.
	_moveTo(session, "Loudness")
	_key(session, "g", "")
	for _press in range(3):
		_key(session, "Right", "", rest=0.3)
	_key(session, "g", "")
	_until(lambda: notebook()["loudness"] > 30, f"The slider was not dragged: {notebook()}", session)
	_moveTo(session, "Loudness")
	before = notebook()["loudness"]
	_key(session, "k", "")
	_until(lambda: notebook()["loudness"] != before, f"The wheel did not turn: {notebook()}", session)
	_key(session, "r", "", rest=3)
	_key(session, "Escape", "off")
	# Now the keys are the program's again.
	_toTheField(session)
	session.desktop.press("h")
	_until(lambda: "h" in notebook()["text"], f"The key does not reach the program after pointer mode: {notebook()}", session)
	# The same by words: a drag, a shape, and clicks in a rhythm.
	saved = notebook()["saved"]
	worked, said = session.does("timed_click", "click Save the note three times, once a second", first=("list_items",))
	assert worked and notebook()["saved"] == saved + 3, (said, notebook())
	worked, said = session.does("drag_item", "drag Save the note right a little", first=("list_items",), item="Save the note", to="right a little")
	assert worked, said
	worked, said = session.does("draw_gesture", "draw a circle with the mouse in the middle of this window")
	assert worked, said
	# The middle of this window is its slider, which the wheel would change.
	worked, said = session.does("scroll_view", "scroll down a little")
	assert not worked and "nothing was scrolled" in said, said
	# The arrow keys hold the slider.
	worked, said = session.does("work_control", "let me work the Loudness slider with the arrow keys", item="Loudness")
	assert worked, said
	before, focus = notebook(), session.run(where)
	_key(session, "Up", "")
	_until(lambda: notebook()["loudness"] > before["loudness"], f"The held slider did not turn: {notebook()}", session)
	for key, way in (("shift+Right", 1), ("shift+Left", -1), ("shift+Up", 1), ("shift+Down", -1)):
		time.sleep(0.6)
		was = notebook()["loudness"]
		_key(session, key, "")
		_until(lambda: (notebook()["loudness"] - was) * way > 0, f"{key} did not turn the held slider: {was}, {notebook()}", session)
	_key(session, "h", "")
	_key(session, "Escape", "")
	assert notebook()["text"] == before["text"] and session.run(where)[:2] == focus[:2], (before, notebook(), focus, session.run(where))
	_ended(session)


def test_aHelpersHotkey(session, tmp_path):  # noqa: F811
	"""A program's own hotkey, which is kept from the program while the helper is there, and is the program's again after it."""
	notebook = _notebook(tmp_path)
	_open(session)
	session.desktop.typeText("Hello")
	_until(lambda: notebook()["text"] == "Hello", f"Typing did not arrive: {notebook()}", session)
	assert "selected" in _key(session, "control+a", "selected")
	worked, said = session.does("create_helper", "make Control+A click Save the note in this program", first=("list_items",),
		key="control+a", action="click", item="Save the note")
	assert worked and "control+a" in said.lower(), said
	_key(session, "End", "")
	assert "selected" not in _key(session, "control+a", "", rest=3)
	_until(lambda: notebook()["saved"] == 1, f"The hotkey did not click: {notebook()}", session)
	worked, said = session.does("remove_helper", "remove the helper Control+A", first=("list_helpers",), name="control+a")
	assert worked, said
	_toTheField(session)
	_key(session, "End", "")
	assert "selected" in _key(session, "control+a", "selected")
	assert notebook()["saved"] == 1, notebook()
	_ended(session)


# The keys that need a model, a microphone or a controller say so without one; the others open a window or turn something on.
KEYS = (("Insert+alt+x", ""), ("Insert+alt+y", ""), ("Insert+alt+j", "controller"), ("Insert+alt+g", "descriptions"), ("Insert+alt+g", "descriptions"),
	("Insert+alt+b", "names"), ("Insert+alt+b", "names"), ("Insert+shift+alt+b", ""), ("Insert+alt+a", ""), ("Insert+alt+w", ""), ("Insert+alt+f", ""),
	("Insert+alt+d", "clipboard"), ("Insert+alt+i", "skills"), ("Insert+alt+v", "Ask VisionClaw"))


def test_theOtherKeys(session):  # noqa: F811
	_open(session)
	missing = []
	for key, part in KEYS:
		mark = session.desktop.mark()
		session.desktop.press(key)
		end = time.monotonic() + 10
		while time.monotonic() < end and not ("".join(session.spoken(mark)).strip() and plain(part) in plain("".join(session.spoken(mark)))):
			time.sleep(0.1)
		time.sleep(1.5)
		said = "\n".join(session.spoken(mark))
		print(f"--- {key}\n{said}")
		if not said.strip() or plain(part) not in plain(said):
			missing.append((key, part, said))
		session.desktop.press("Escape")
		time.sleep(1)
	assert not missing, missing
	_ended(session)


# (tool, request, what a model would fill in besides, whether its questions are answered with yes)
SWEEP = (
	("remember", "remember that my printer is in the kitchen", {}, True),
	("forget_memory", "forget what you know about my printer", {}, True),
	("my_words", "when I say lights out I mean lock the computer", {}, True),
	("my_words", "which words did I teach you", {}, True),
	("my_words", "forget the word lights out", {}, True),
	("library", "what is in your library", {}, False),
	("scratchpad", "start a scratchpad for my tax return", {}, True),
	("scratchpad", "write on the scratchpad: call the bank", {}, True),
	("scratchpad", "what is next on my scratchpad", {}, True),
	("scratchpad_search", "what did I write about the bank", {}, True),
	("save_chain", "make a chain called morning start: open the quarterly notebook, then tell me the volume of the computer", {}, True),
	("chain_info", "which chains do you have", {}, False),
	("manage_chain", "turn off the chain morning start", {}, True),
	("manage_chain", "delete the chain morning start", {}, True),
	("add_skill", "make a skill called tea time: when I say tea time, tell me that tea steeps for three minutes", {"name": "tea time", "when": "tea time"}, True),
	("show_skill", "what does the skill tea time do", {"skill": "tea time"}, False),
	("manage_skill", "turn off the skill tea time", {"skill": "tea time"}, True),
	("manage_skill", "delete the skill tea time", {"skill": "tea time"}, True),
	("learned_info", "what did you learn by yourself", {}, False),
	("learn_level", "how much do you learn by yourself", {}, False),
	("never_learn", "never learn anything about my bank", {}, True),
	("never_learn", "where do you never learn", {}, False),
	("learned_skills", "which skills did you learn by yourself", {}, False),
	("undo_learning", "forget what you just learned", {}, False),
	("recall_explain", "what did you use for your last answer", {}, False),
	("list_changes", "", {}, False),
	("program_settings", "which programs have settings of their own", {}, False),
	("remove_program_settings", "delete the settings of this program", {}, False),
	("downloads_info", "", {}, False),
	("training_info", "which training material do you have", {}, False),
	("find_nvda", "speak a message", {}, False),
	("inspect_nvda", "what is ui.message", {"name": "ui.message"}, False),
	("object_info", "what do you know about the focused control", {}, False),
	("object_info", "what is under the mouse", {}, False),
	("own_errors", "what errors are in your log", {}, False),
	("own_fixes", "which corrections did you make of your own code", {}, False),
	("list_helpers", "", {}, False),
	("answer_speed", "", {}, False),
	("app_notes", "which programs do you have notes on", {}, False),
	("forget_notes", "forget all your notes about programs", {}, False),
	("learn_app", "learn about this program", {}, False),
	("own_voice", "do you have a voice of your own", {}, False),
	("controller_mode", "turn on controller mode", {}, False),
	("run_command", "say the time", {"command": "dateTime"}, True),
	("switch_driver", "switch to the synthesizer no speech", {"name": "silence"}, False),
	("mouse_way", "how do you move the mouse in this program", {}, False),
	("turn_view", "turn the view left a little", {}, True),
	("power", "restart the computer", {}, False),
	("power", "lock the computer", {}, False),
	("tune_engine", "find the fastest settings of your engine", {}, False),
	("janas_info", "do you have the Janas engine", {}, False),
	("get_janas", "get the newest Janas", {}, False),
	("remove_janas", "remove Janas", {}, False),
	("use_janas", "use the Janas engine", {}, False),
	("use_llama", "use llama.cpp again", {}, False),
	("calibrate_janas", "calibrate Janas", {}, False),
	("remove_engine", "remove the old engines", {}, False),
	("get_tool", "download ripgrep", {}, False),
	("remove_tool", "remove ripgrep", {}, False),
	("update_guides", "", {}, False),
	("remove_guides", "", {}, False),
	("update_training", "", {}, False),
	("remove_training", "", {}, False),
	("get_voice", "download the speech model", {}, False),
	("remove_voice", "delete the speech model", {}, False),
	("coach", "coach me", {}, False),
	("get_addon", "get the add-on Clock from the add-on store", {}, False),
	("ps_look", "how many files are in my Documents folder", {}, False),
	("ps_do", "zip up my Documents folder into papers.zip", {}, False),
	("ps_write", "write a PowerShell script that counts my files", {}, False),
	("ps_forget", "forget the last PowerShell run", {}, False),
	("native_remove", "remove all your native helpers", {}, False),
	("step_through", "press Next until the end", {}, False),
	("pick_date", "choose 14 March", {}, False),
	("fill_blank", "type Ann on the line Name", {}, False),
	("check_seen", "is there a Save the note button on the screen", {}, False),
	("look", "what is on the screen", {}, False),
	("human_check", "is this a check whether I am a person", {}, False),
	("learn_layout", "learn how this window is laid out", {}, False),
	("fix_program", "fix this whole program", {}, False),
	("look_up", "how do I hear the title of a window", {}, False),
	("command_help", "what does the command ls do", {}, False),
	("just_talk", "tell me something nice", {}, False),
	("note_page", "add this page to your notes on Firefox", {"name": "Firefox"}, False),
	("work_out", "make this note bold", {}, False),
	("native_build", "build a native helper that reads the volume", {}, False),
	("fix_self", "correct the error in your own code", {}, False),
	("create_addon", "write an add-on that beeps when a program opens", {"name": "beeper"}, False),
	("take_apart", "take the program /etc/hostname apart", {}, False),
	("goose_run", "run my coding project", {}, False),
	("goose_test", "test my coding project", {}, False),
	("goose_undo", "undo what Goose did", {}, False),
	("goose_open", "open Goose's own window", {}, False),
	("goose_update", "is there a newer Goose", {}, False),
	("goose_publish", "publish my coding project to GitHub", {}, False),
	("goose_keep", "keep the work in my coding project", {}, False),
	("goose_hints", "read the hints for Goose", {}, False),
	("goose_hint", "tell Goose to always use metric units", {}, False),
	("form_trouble", "", {}, False),
	("explore_page", "", {}, False),
	("remove_helper", "remove the helper Tidy", {"name": "Tidy"}, False),
	("install_addon", "install the add-on Tidy", {"name": "Tidy"}, False),
	("export_addon", "export the add-on Tidy", {"name": "Tidy"}, False),
	("repair_addon", "repair the add-on Tidy", {"name": "Tidy"}, False),
	("work_through", "help me save this note", {}, False),
	("name_control", "call this control Ink", {"name": "Ink"}, False),
	("ps_keep", "keep that script as tidy", {"name": "tidy"}, False),
	("look_picture", "what is in the latest picture", {}, False),
	("fix_access", "fix all of them", {}, False),
	("learn_program", "learn this program", {}, False),
	("check_engine", "look for a newer engine", {}, False),
	("engine_back", "go back to the engine before", {}, False),
	("best_fit", "which build of Qwen 4 fits this computer best", {}, False),
	("show_log", "", {}, False),
)
# These say names out of Linda's own source, or the titles of guides.
_SAYS_NVDA = {"find_nvda", "inspect_nvda", "downloads_info", "training_info", "update_guides", "update_training", "coach", "object_info"}


def test_addToTheScratchpad(session):  # noqa: F811
	"""The words VisionClaw itself gives for its scratchpad, "add something to the scratchpad", and what is heard of it then."""
	_open(session)
	for request, parts in (
		("start a scratchpad for my tax return", ("tax return",)),
		("add call the bank to the scratchpad", ("call the bank",)),
		("add delete the old receipts to my scratchpad", ("delete the old receipts",)),
		("what is next on my scratchpad", ("call the bank",)),
		("read my scratchpad", ("call the bank", "delete the old receipts"))):
		worked, said = session.does("scratchpad", request)
		assert worked and all(part in said.lower() for part in parts), (request, said)
	_ended(session)


def test_everyOtherTool(session):  # noqa: F811
	_open(session)
	wrong = []
	for name, request, fields, agrees in SWEEP:
		# Each in the program: what the one before opened or left in front is closed.
		try:
			worked, said = session.does(name, request, timeout=120, answer=("Return",) if agrees else NO, **fields)
		except AssertionError as e:
			# VisionClaw itself tells the user of a missing model where a request ends (orchestrator.py); here the tool alone is called.
			if "ModelMissing" in str(e):
				print(f"--- {name} ({request}): needs a model")
			else:
				wrong.append((name, request, str(e)[-1500:]))
			continue
		if "fault inside VisionClaw" in said or not said.strip() or "The form is missing" in said or "There is no tool" in said:
			wrong.append((name, request, said))
		if name not in _SAYS_NVDA and re.search(r"\bNVDA\b(?! (?:Developer|Add-on Development) Guide)", said):
			wrong.append((name, "says NVDA", said))
	# VisionClaw writes a missing model down as an error too where it goes on without it; there is none in this test.
	entries = re.split(r"(?m)^(?=\d{4}-\d\d-\d\d )", session.log)
	faults = [entry[:3000] for entry in entries if re.search(r"Traceback|\bERROR\b", entry) and "runtime.ModelMissing: " not in entry]
	for one in [*wrong, *faults]:
		print("WRONG:", one)
	assert not wrong and not faults, (len(wrong), len(faults))
