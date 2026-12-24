# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's part for sounds in a game played by ear (claw/gamesound.py.txt), without a sound: it is loaded the way VisionClaw's unseen start of a new program has it, in which
every call does nothing, and what it writes into a sound is read back. Which words ask for it, and what Goose is told of it. Whether Windows plays the sounds is tried by
tests/live_gamesound.py, at volume 0."""
import array
import importlib.util
import json
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import accessible, goose, goosehints, gooserun, languages, libraries  # noqa: E402

PART = os.path.join(harness.ROOT, "addon", "globalPlugins", "visionClaw", "claw", "gamesound.py.txt")
# How many of the 12 held-out wordings were read as written at their first run, on 2026-12-24.
HELD_AT_FIRST = 11


def part():
	os.environ["VISIONCLAW_TRY"] = "1"
	try:
		with open(PART, encoding="utf-8") as f:
			text = f.read()
		module = type(sys)("gamesound")
		exec(compile(text, "gamesound.py", "exec"), module.__dict__)
	finally:
		del os.environ["VISIONCLAW_TRY"]
	return module, text


def sound():
	g, text = part()
	# It is VisionClaw's own part: told as that by its first lines, plain text, and nothing in it needs a package.
	assert "made with VisionClaw" in text[:600] and text.isascii() and "\r" not in text
	assert {line.split()[1].split(".")[0] for line in text.splitlines() if line.startswith("import ")} <= {"array", "atexit", "ctypes", "math", "os", "random", "shutil", "sys", "tempfile", "wave"}
	# While a new program is tried unseen, nothing is played, asked of Windows or written.
	assert g._silent
	beep, fall, hit = g.tone(880, 0.1), g.sweep(900, 300, 0.2), g.noise(0.1)
	g.play(beep, pan=-1.0)
	g.play(fall, loop=True)
	g.loudness(fall, 0.2)
	g.stop()
	assert not g.busy(beep) and g._folder is None and not g._open and len({beep, fall, hit}) == 3
	# Where a made sound is heard is written into the sound: two channels, the left one alone at the far left, both alike in the middle, nine places.
	try:
		heard = {}
		for pan in (-1.0, -0.5, 0.0, 0.5, 1.0, 7.0):
			with wave.open(g._file(beep, pan)) as f:
				assert (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()) == (2, 2, 44100, 4410)
				data = array.array("h", f.readframes(f.getnframes()))
			heard[pan] = (max(abs(value) for value in data[0::2]), max(abs(value) for value in data[1::2]))
		assert heard[-1.0][1] == 0 and heard[1.0][0] == 0 and heard[0.0][0] == heard[0.0][1] > 10000 and heard[-0.5][0] > heard[-0.5][1] > 0 and heard[0.5][1] > heard[0.5][0] > 0, heard
		assert heard[7.0] == heard[1.0] and g._place(-9) == 0 and g._place(0) == 4 and g._place(1) == g.PLACES - 1 == 8
		# A sound begins and ends without a click, and a length or a pitch out of all reason is brought into what can be heard.
		assert g._samples[beep][0] == 0 and abs(g._samples[beep][-1]) < 0.01 and len(g._samples[g.tone(5, 99)]) == 10 * g.RATE and len(g._samples[g.noise(0)]) == int(0.02 * g.RATE)
		assert len(g._files(beep)) == 5 and g._files("C:\\mine.wav") == ["C:\\mine.wav"]
		# A sound file that is not there is said, once, and nothing fails.
		g.play(g.load("no-such-file.wav"))
		g.load("no-such-file.wav")
		assert g.problems() == ["The sound file no-such-file.wav is not there."]
		folder = g._folder
		assert os.path.isdir(folder)
	finally:
		g._close()
	assert not os.path.exists(folder)


def words():
	with open(os.path.join(harness.ROOT, "tests", "eval", "audio-games.json"), encoding="utf-8") as f:
		items = json.load(f)["wordings"]
	goose.setState(True, goose.ASK_ME, [])
	try:
		right = {"dev": 0, "held": 0}
		for item in items:
			right[item["set"]] += (goose.jobOf(item["say"]) == goose.TASK, accessible.sounds(item["say"])) == (item["task"], item["sound"])
		assert right["dev"] == sum(item["set"] == "dev" for item in items) and right["held"] >= HELD_AT_FIRST, right
		# In one word, as those who play them write it: read, and handed on as it was said.
		found = goose.unnamed("make an audiogame where I catch falling objects")
		assert found and found["job"] == goose.TASK and found["what"] == "make an audiogame where I catch falling objects" and goose.makesNew(found["what"])
	finally:
		goose.setState(False)
	# No older request gets the part for sounds unasked: a handful of the thousands may ask for a sound, never one in ten.
	import oldersets
	older = oldersets.texts(("audio-games",))
	taken = [text for text in older if accessible.sounds(text)]
	assert len(older) > 3000 and len(taken) < len(older) // 40, (len(taken), taken[:12])


def told():
	# The part goes into a Python project for Windows only; Goose is told of it only where the words ask for sounds, and never for a program without a window.
	name, text = accessible.soundFile(languages.PYTHON)
	assert name == "gamesound.py" and "def play(sound, pan=0.0, volume=1.0, loop=False):" in text and accessible.soundFile(languages.PYTHON, "only") == ("", "") and accessible.soundFile(languages.CSHARP) == ("", "")
	with_, without = accessible.says(languages.PYTHON, True, talk=True, window=True, sound=True), accessible.says(languages.PYTHON, True, talk=True, window=True)
	assert "Sounds come from the file gamesound.py" in with_ and "gamesound" not in without and "speech.py" in with_ and "gamesound" not in accessible.says(languages.PYTHON, True, console=True, sound=True)
	assert "gamesound" not in accessible.says(languages.CSHARP, sound=True) and "gamesound" not in accessible.says(languages.PYTHON, True, linux="only", sound=True)
	# wxPython is not here and comes after a question: the window is written with it all the same, and the part for speech is told of, not a voice of the program's own.
	comes = accessible.says(languages.PYTHON, False, talk=True, window=True, sound=True, comes=True)
	assert "wxPython is not on this computer yet" in comes and "speech.py" in comes and "SPI_GETSCREENREADER" not in comes and "Sounds come from the file gamesound.py" in comes, comes
	assert "SPI_GETSCREENREADER" in accessible.says(languages.PYTHON, False, talk=True, window=True) and accessible.says(languages.PYTHON, True, talk=True) == accessible.says(languages.PYTHON, True, talk=True, comes=True)
	# A game played by ear talks, and is made with a window; its note is chosen for Python, with the note for games.
	for said in ("make an audiogame where I catch falling objects", "write an audio game about a maze"):
		assert accessible.talks(said) and accessible.aloud(said) and accessible.sounds(said), said
		chosen = goosehints.choose(languages.PYTHON, said, wx=True)
		assert goosehints.AUDIO in chosen and goosehints.GAME in chosen and chosen.index(goosehints.AUDIO) < chosen.index(goosehints.GAME), chosen
		# Where the room is short, the note for such a game is put in before the one for windows and the one for games.
		assert goosehints._ORDER.index(goosehints.AUDIO) < goosehints._ORDER.index(goosehints.WINDOW) < goosehints._ORDER.index(goosehints.GAME)
	assert goosehints.AUDIO not in goosehints.choose(languages.PYTHON, "write a dice game", wx=True) and goosehints.AUDIO not in goosehints.choose(languages.CSHARP, "make an audiogame")
	assert goosehints.AUDIO not in goosehints.choose(languages.PYTHON, "make an audiogame", wx=True, console=True)
	note = goosehints.shipped(goosehints.AUDIO)
	assert "gamesound.play(sound, pan=x)" in note and "speech.say(text)" in note and "wx.EVT_CHAR_HOOK" in note and "wx.Timer" in note and len(note) <= 950
	# VisionClaw's own parts are never looked up as libraries, and are none of the user's program.
	assert libraries.imported({"game.py": "import wx\nimport speech\nimport gamesound\n"}) == {"wx"}
	import tempfile
	folder = tempfile.mkdtemp(prefix="vc-sound-")
	try:
		with open(os.path.join(folder, "gamesound.py"), "w", encoding="utf-8") as f:
			f.write(text)
		with open(os.path.join(folder, "game.py"), "w", encoding="utf-8") as f:
			f.write("import gamesound\n")
		assert gooserun.ours(os.path.join(folder, "gamesound.py")) and not gooserun.ours(os.path.join(folder, "game.py"))
	finally:
		import shutil
		shutil.rmtree(folder, ignore_errors=True)


def main():
	sound()
	told()
	words()
	print("OK")


if __name__ == "__main__":
	main()
