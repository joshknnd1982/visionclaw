# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's part for sounds (claw/gamesound.py.txt) with Windows' real sound commands, and nothing to be heard: every sound is played at volume 0. It shows that several sounds
play at once, that one plays again and again and is stopped, how many copies of one sound play together, and that a sound file of the person's own is played. Whether left and right are
heard as meant needs ears: python -u tests/live_gamesound.py --aloud plays three short tones, left, middle and right, at a low volume. Never run --aloud for the owner without asking.
Not in run_all.py."""
import array
import os
import sys
import time
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "addon", "globalPlugins", "visionClaw", "claw", "gamesound.py.txt"), encoding="utf-8") as f:
	g = type(sys)("gamesound")
	exec(compile(f.read(), "gamesound.py", "exec"), g.__dict__)

if "--aloud" in sys.argv:
	beep = g.tone(660, 0.3)
	for pan in (-1.0, 0.0, 1.0):
		g.play(beep, pan=pan, volume=0.2)
		time.sleep(0.6)
	g._close()
	sys.exit(0)

levels = []
was = g._level
g._level = lambda volume: (levels.append(was(volume)), 0)[1]  # nothing is heard
beep, fall, hit = g.tone(880, 0.4), g.sweep(900, 300, 0.6), g.noise(0.3)
g.play(beep)
g.play(fall, pan=-1.0)
g.play(hit, pan=1.0, volume=0.5)
time.sleep(0.1)
assert g.busy(beep) and g.busy(fall) and g.busy(hit) and levels == [1000, 1000, 500], ("three sounds at once", levels)
time.sleep(0.9)
assert not g.busy(beep) and not g.busy(fall) and not g.busy(hit), "they end by themselves"
g.play(beep, loop=True, pan=0.5)
time.sleep(1.2)
assert g.busy(beep), "a loop goes on"
g.loudness(beep, 0.2)
g.stop(beep)
time.sleep(0.1)
assert not g.busy(beep), "stop ends it"
for _number in range(6):
	g.play(hit, pan=1.0)
assert len(g._open[g._file(hit, 1.0)]) == g.COPIES, "copies of one sound"
g.stop()
mine = os.path.join(g._here(), "mine.wav")
with wave.open(mine, "wb") as f:
	f.setnchannels(2)
	f.setsampwidth(2)
	f.setframerate(22050)
	f.writeframes(array.array("h", [0] * 22050).tobytes())
own = g.load(mine)
g.play(own, pan=-0.5, volume=0.4)
time.sleep(0.1)
assert g.busy(own), "a sound file of the person's own"
g.stop()
assert g.problems() == [], g.problems()
folder = g._folder
g._close()
assert not os.path.exists(folder)
print("OK: three sounds at once, a loop, stop, copies and a file of one's own, all at volume 0")
