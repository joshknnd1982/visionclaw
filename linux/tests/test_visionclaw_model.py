# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw in a real Linda with a real small model, Qwen3.5 2B, on the processor alone: the model is downloaded in
VisionClaw's own window, and then it is asked, looks at the screen, and changes a setting. Needs the internet
(LINDA_RIG_NET=1) and about 2 GB; run on its own."""
import re
import time
from pathlib import Path

import pytest
from visionclawRig import MODEL, Session, getModel, plain


@pytest.fixture
def session(desktop, tmp_path):
	# Speech as status and the thinking of a model take long on a processor alone; what is asked stays asked.
	return Session(desktop, tmp_path, {"visionModel": MODEL, "coderModel": MODEL, "debugLog": "detailed", "backend": "cpu", "engineTune": "asked",
		# The chat answers from what the model knows. Its search in the browser is in test_visionclaw_web.py.
		"chatSearch": "never"})


# The models here are the smallest there are, and they often take a plain question for a task, as they do on Windows with the
# same code. What they make of these is printed and is no part of the test's result.
QUESTIONS = (("how many legs does a spider have", "eight"), ("what is the capital of France", "Paris"))
ENDED = "Request ended as"


def _ask(session, words, *parts, timeout=900):
	"""A request typed into the Ask window, as a user types it; what was spoken until the answer came, or None where the
	request ended without it."""
	mark, before, over = session.desktop.mark(), session.log.count(ENDED), None
	session.desktop.press("Insert+alt+c")
	session.heard("Ask VisionClaw", since=mark)
	time.sleep(1)
	session.desktop.typeText(words)
	started, chose = time.monotonic(), False
	mark = session.desktop.mark()
	session.desktop.press("Return")
	try:
		deadline = time.monotonic() + timeout
		while not all(plain(part) in plain("\n".join(session.spoken(mark))) for part in parts):
			if not chose and "waiting for your choice" in "\n".join(session.spoken(mark)).lower():
				# A small model may read a request in two ways, and VisionClaw asks then. The first choice is taken.
				chose = True
				time.sleep(2)
				session.desktop.press("Return")
			if over is None and session.log.count(ENDED) > before:
				over = time.monotonic()
			if over is not None and time.monotonic() > over + 15:
				print(session.log[-5000:])
				return None
			assert session.nvda.process.poll() is None, session.nvda.describe()
			assert time.monotonic() < deadline, f"not heard within {timeout} s: {parts}\n{session.log[-5000:]}"
			time.sleep(0.2)
		said = "\n".join(session.spoken(mark))
	finally:
		print(f"=== {words} ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark)), flush=True)
	return said


def test_abilitiesAndKeys(session):
	"""Typed into the Ask window and judged by what Linda says: what VisionClaw does by itself, and the keys of the system."""
	desktop = session.desktop
	getModel(session)
	documents = Path(session.run("from globalPlugins.visionClaw.onlinux import programs\nresult = programs.userFolders()['documents']"))
	letters, archive = documents / "Letters", documents / "letters.zip"
	letters.mkdir(parents=True)
	(letters / "rent.txt").write_text("Dear Ann,\nthe budget for March is 300.\n", encoding="utf-8")
	try:
		for words, parts in (
				("what happens when I press Super+D", ("goes to the Desktop",)), ("what happens if I press Control+Alt+L", ("locks the screen",)),
				("what happens when I press Windows+L", ("Sona has nothing on",)), ("find the lines that mention budget in my Documents folder", ("rent.txt", "budget for March"))):
			mark = desktop.mark()
			said = _ask(session, words, *parts)
			assert said, (words, session.spoken(mark))
			assert "VisionClaw asks" not in said, said
			desktop.press("Escape")
			time.sleep(1)
		# Which keys do something: what models this small take that for is printed, and is no part of the result.
		for words, part in (("what key locks the computer", "Control+Alt+L"), ("how do I show the desktop", "Super+D")):
			print(f"{words}: {'answered' if _ask(session, words, part) else 'not answered'}")
			desktop.press("Escape")
			time.sleep(1)
		assert _ask(session, "zip up my Letters folder into letters.zip", "Pack the folder", "Yes, do it"), "it was not asked"
		time.sleep(1)
		assert not archive.exists(), "done before the answer"
		mark = desktop.mark()
		desktop.press("Return")
		session.heard("Packed 1 file", since=mark, timeout=120)
		assert archive.exists()
		desktop.press("Escape")
		time.sleep(1)
		assert _ask(session, "force close Linda", "VisionClaw does not end Linda"), "it was not refused"
		desktop.press("Escape")
	finally:
		print(session.log[-15000:])


def test_withAModel(session):
	desktop = session.desktop
	getModel(session)
	print(session.tool("engine_info", "which engine is VisionClaw using"))
	try:
		# A look at the window in front, by its picture.
		mark = desktop.mark()
		started = time.monotonic()
		desktop.press("Insert+alt+w")
		deadline = time.monotonic() + 900
		# After fifteen seconds VisionClaw says that it is still describing, which is no description.
		while not re.search(r"button|window|text|screen", "\n".join(said for said in session.spoken(mark) if "escribing" not in said), re.IGNORECASE):
			assert time.monotonic() < deadline, session.spoken(mark)
			time.sleep(0.5)
		time.sleep(3)
		print(f"=== the window described ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark)), flush=True)
		desktop.press("Escape")
		time.sleep(1)
		# Words that VisionClaw's own code knows for talk: the model answers, and nothing else is tried.
		assert _ask(session, "tell me a fun fact about the moon", "moon"), "the model did not answer"
		desktop.press("Escape")
		time.sleep(1)
		for words, part in QUESTIONS:
			print(f"{words}: {'answered' if _ask(session, words, part) else 'not answered'}")
			desktop.press("Escape")
			time.sleep(1)
		# The setting has three numbers, 0 to 2. Which one "turn on" means a model this small gets wrong at times, so it is named.
		value = "import config\nresult = config.conf['keyboard']['speakTypedWords']"
		before = session.run(value)
		assert _ask(session, "set speak typed words to 1", "Change keyboard speak typed words from 0 to", "Yes, do it"), "the setting was not found"
		time.sleep(1)
		assert session.run(value) == before == 0, "changed before the answer"
		mark = desktop.mark()
		desktop.press("Return")
		deadline = time.monotonic() + 600
		while session.run(value) == before:
			assert time.monotonic() < deadline, session.log[-6000:]
			time.sleep(1)
		time.sleep(5)
		print("=== after yes\n" + "\n".join(session.spoken(mark)), flush=True)
		desktop.press("Escape")
		time.sleep(1)
		# The chat, where a question is a question.
		mark = desktop.mark()
		desktop.press("Insert+alt+q")
		session.heard("chat", "Message", since=mark)
		time.sleep(1)
		desktop.typeText("How many legs does a spider have?")
		mark, started = desktop.mark(), time.monotonic()
		desktop.press("Return")
		while not re.search(r"\b(?:8|eight)\b", "\n".join(session.spoken(mark)), re.IGNORECASE):
			assert session.nvda.process.poll() is None, session.nvda.describe()
			assert time.monotonic() < started + 600, session.spoken(mark)
			time.sleep(0.5)
		time.sleep(3)
		print(f"=== in the chat ({time.monotonic() - started:.0f} s)\n" + "\n".join(session.spoken(mark)), flush=True)
	finally:
		print(session.log[-15000:])
