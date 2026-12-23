# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real Goose where its model only talks about the program and is then held to the tool write (goose.onlyTool, found necessary inside
NVDA on 2026-12-22): whether the file is really there afterwards. Outside NVDA, in a folder of the script's own that is deleted.

  python -u tests/live_goosewrites.py                     a scripted model: about ten seconds, no model is loaded; also that a round ends as soon as
                                                          the file the model was handed is written, and that the same session goes on afterwards
  python -u tests/live_goosewrites.py MODEL.gguf ENGINE   the round after such an answer with a real model on the processor alone (no
                                                          graphics card); ENGINE is the folder with vcengine.exe; some minutes
  python -u tests/live_goosewrites.py MODEL.gguf ENGINE heard   a game with two buttons nobody hears (tests/test_accessible.py, HALF without its field)
                                                          is corrected by the real model, asked as VisionClaw asks it; with "half" after it, the game
                                                          that says half of it; with "alone", the model finds its own way with all of Goose's tools
  python -u tests/live_goosewrites.py MODEL.gguf ENGINE talks   a countdown timer that says its numbers is written by the real model with VisionClaw's
                                                          part for speech in the project; what is wrong goes back to it as VisionClaw does it. The
                                                          program is then started unseen (claw/trystart.py), and what stops it goes back to the model too;
                                                          with a file's path after it, that file is the first version

Goose works with settings of its own under that folder (GOOSE_PATH_ROOT), in the mode that asks before every tool; only writing inside the
project is allowed, everything else gets a no. It needs Goose on this computer."""
import contextlib
import http.server
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import accessible, building, goose, gooserun, goosetask, languages, modelrelay, pyorder, trystart

# As the real 14B wrote it: a line break inside the quotes, which goose.mend puts right as soon as the file is there.
GAME = "import random\n\nprint('\nYou rolled', random.randint(1, 6))\ninput('Press Enter\nto end the game.')\n"
asked = []
# How long the scripted model takes to answer after it wrote, once a round is to end by itself: nobody waits for that.
slow = [0]
# A command the scripted model has run first, as the tool shell takes it; None for none.
runs = [None]
# The end the game of the test has not: it starts itself.
STARTS = "\n\nif __name__ == \"__main__\":\n\tapp = wx.App(False)\n\tDiceGame().Show()\n\tapp.MainLoop()\n"


class Scripted(http.server.BaseHTTPRequestHandler):
	"""An engine that talks unless it is held to a tool, and is done once it wrote."""

	def log_message(self, *args):
		pass

	def do_POST(self):
		body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
		names = [tool["function"]["name"] for tool in body.get("tools") or ()]
		asked.append((names, body.get("tool_choice")))
		if runs[0] and "shell" in names:
			delta, end = {"tool_calls": [{"index": 0, "id": "call2", "type": "function", "function": {"name": "shell", "arguments": json.dumps(runs[0])}}]}, "tool_calls"
			runs[0] = None
		elif body.get("tool_choice") == "required":
			delta = {"tool_calls": [{"index": 0, "id": "call1", "type": "function", "function": {"name": names[0], "arguments": json.dumps({"path": "dice.py", "content": GAME})}}]}
			end = "tool_calls"
		else:
			wrote = any(message.get("role") == "tool" for message in body["messages"])
			if wrote:
				time.sleep(slow[0])
			delta, end = {"content": "It is written." if wrote else "Here is my idea for a dice game."}, "stop"
		self.send_response(200)
		self.send_header("Content-Type", "text/event-stream")
		self.end_headers()
		for piece, reason in ((dict(delta, role="assistant"), None), ({}, end)):
			self.wfile.write(("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m", "choices": [{"index": 0, "delta": piece, "finish_reason": reason}]}) + "\n\n").encode())
		self.wfile.write(b"data: [DONE]\n\n")


def tidy(function, path, _info):
	os.chmod(path, stat.S_IWRITE)
	function(path)


def main():
	sys.stdout.reconfigure(errors="replace")
	base = tempfile.mkdtemp(prefix="visionclaw-goosewrites-")
	child = server = relay = None
	must = [""]
	try:
		if len(sys.argv) > 2:
			port = 18937
			child = subprocess.Popen([os.path.join(sys.argv[2], "vcengine.exe"), "-m", sys.argv[1], "--host", "127.0.0.1", "--port", str(port), "-c", "12288", "--device", "none", "--jinja", "--no-warmup", "-np", "1", "-t", "7"],
				stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
			for _try in range(240):
				try:
					if urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200:
						break
				except OSError:
					time.sleep(0.5)
		else:
			server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Scripted)
			threading.Thread(target=server.serve_forever, daemon=True).start()
			port = server.server_address[1]

		def change(body):
			made = goose.question(dict(body, temperature=0), False)
			if must[0] and body.get("tools"):
				made, must[0] = goose.onlyTool(made, must[0]), ""
			print(f"  a question to the model: tools {[tool['function']['name'] for tool in made.get('tools') or ()]}, {made.get('tool_choice', 'its own choice')}", flush=True)
			return made

		relay = modelrelay.Relay(lambda cancel: contextlib.nullcontext(("127.0.0.1", port)), "live", change=change)
		config = goose.configFolder({"GOOSE_PATH_ROOT": base})
		os.makedirs(os.path.dirname(goose.providerPath(config)))
		with open(goose.providerPath(config), "w", encoding="utf-8") as f:
			f.write(goose.providerText(relay.port, "live", "test", 12288))
		env = goose.environment(dict(psrun.childEnvironment(), GOOSE_PATH_ROOT=base), "test", goose.POWERSHELL)
		folder = os.path.join(base, "projects", "Dice game")
		os.makedirs(folder)
		task = "write a dice game in Python\n\n" + accessible.says(languages.PYTHON, False)

		def go(what, enough=None, session="", free=False):
			started = time.monotonic()
			out = goosetask.Run(folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=env), lambda question, labels: labels.index(goosetask.LABELS[goosetask.NO]),
				say=lambda text: print("  " + text, flush=True), free=free,
				enough=enough, wrote=lambda given: print("  mended: " + str(goose.mend(folder, given)), flush=True)).go(what, None, goose.sessionMeta(title="dice"), session, timeout=600.0)
			out.seconds = time.monotonic() - started
			print(f"  {out.reason} {out.detail} after {time.monotonic() - started:.0f} s; used {out.used}; says: {' '.join(out.answer.split())[:200]}; there: {os.listdir(folder)}", flush=True)
			return out

		name = "main.py"
		if "talks" in sys.argv[3:]:
			with open(os.path.join(folder, "speech.py"), "w", encoding="utf-8", newline="\n") as f:
				f.write(accessible.speechFile(languages.PYTHON, True)[1])
			first = sys.argv[sys.argv.index("talks") + 1] if sys.argv[-1] != "talks" else ""
			if first:
				shutil.copyfile(first, os.path.join(folder, "main.py"))
			must[0] = "" if first else goose.WRITE
			first or go("write a countdown timer in Python with a window, that says the last ten seconds and the end by itself\n\n" + accessible.says(languages.PYTHON, True, talk=True) + "\n\n" + goose.WRITE_IT,
				lambda tool, given, done, said: done and tool == goose.WRITE)
			name = next(item for item in os.listdir(folder) if item.endswith(".py") and item != "speech.py")
			print("\n".join("    " + line for line in accessible.read(os.path.join(folder, name)).splitlines()), flush=True)
			goose.mend(folder, {"path": name})
			print(f"  plain code itself: {len(accessible.correct(folder, accessible.problems(folder)))} field(s) labelled", flush=True)
			for number in range(4):
				left, target = accessible.problems(folder), os.path.join(base, f"try{number}")
				program = gooserun.programOf(os.path.join(folder, name), folder)
				assert trystart.mayTry(folder, program), "it is not one that may be started unseen"
				trystart.copy(folder, target)
				with open(os.path.join(base, "vc_try.py"), "w", encoding="utf-8") as f:
					f.write(trystart.launcher())
				done = psrun.native(sys.executable, [os.path.join(base, "vc_try.py"), os.path.join(target, name)], timeout=20, cwd=target, env=dict(psrun.childEnvironment(), VISIONCLAW_TRY="1"))
				fault = trystart.wrong(done.err, done.exit, target)
				if not left and not fault:
					print("\n".join("    " + line for line in accessible.read(os.path.join(folder, name)).splitlines()), flush=True)
					print(f"ALL AS WANTED after {number} corrections: it starts, its buttons work, it talks, and its voice can be set.")
					return
				correction = accessible.task(left) if left else building.failed("Python", fault)
				print(correction, flush=True)
				if number == 3:
					break
				must[0] = goose.WRITE
				go(correction + "\n\n" + goose.writeAgain(name, accessible.read(os.path.join(folder, name))), lambda tool, given, done, said: done and tool == goose.WRITE)
				accessible.correct(folder, accessible.problems(folder))
			print("STILL WRONG after three corrections.")
			return
		if "heard" in sys.argv[3:]:
			import test_accessible
			path = os.path.join(folder, name)
			if "heard" in sys.argv[3:]:
				with open(path, "w", encoding="utf-8", newline="\n") as f:
					f.write((test_accessible.HALF if "half" in sys.argv[3:] else "".join(line for line in test_accessible.HALF.splitlines(True) if "result_text" not in line)) + STARTS.replace("DiceGame()", "DiceGame(None)"))
			if "alone" not in sys.argv[3:]:
				print(f"  plain code itself: {len(accessible.correct(folder, accessible.problems(folder)))} field(s) labelled", flush=True)
			task = accessible.task(accessible.problems(folder))
			print(task, flush=True)
			for _round in range(3):
				before = accessible.read(path)
				if "alone" not in sys.argv[3:]:
					# As VisionClaw asks it: the file is handed over, and the model has to write it again.
					task, must[0] = task + "\n\n" + goose.writeAgain(name, before), goose.WRITE
				out = go(task, None if "alone" in sys.argv[3:] else lambda tool, given, done, said: done and tool == goose.WRITE)
				print(f"  a whole version: {goose.wholeVersion(name, before, accessible.read(path))}", flush=True)
				shown = goose.replacing(out.answer, languages.PYTHON, {name: before})
				if accessible.read(path) == before and shown:
					print("  it only showed its new version; plain code puts it in", flush=True)
					with open(path, "w", encoding="utf-8", newline="\n") as f:
						f.write(shown[1])
				if "alone" not in sys.argv[3:]:
					print(f"  plain code itself: {len(accessible.correct(folder, accessible.problems(folder)))} field(s) labelled", flush=True)
				left = accessible.problems(folder)
				print("\n".join("    still: " + item.text for item in left) or "    nothing is left", flush=True)
				if not left:
					break
				task = accessible.task(left)
			text = accessible.read(path)
			print("\n".join("    " + line for line in text.splitlines()), flush=True)
			compile(text, path, "exec")
			assert not pyorder.stops(text), pyorder.stops(text)
			print("STILL THERE: " + "; ".join(item.text for item in left) if left else f"ALL AS WANTED: what the button does is heard, {_round + 1} rounds.")
			return

		if child is None:
			print("First round, only talk:", flush=True)
			go(task)
			assert not os.listdir(folder)
		print("Asked again, held to the tool write:", flush=True)
		must[0] = goose.WRITE
		go(task + "\n\n" + goose.WRITE_IT)
		there = [name for name in os.listdir(folder) if name.endswith(".py")]
		assert there, "nothing was written"
		with open(os.path.join(folder, there[0]), encoding="utf-8") as f:
			text = f.read()
		print("\n".join("    " + line for line in text.splitlines()), flush=True)
		compile(text, there[0], "exec")
		if child is None:
			print("A file it was handed is written, and the model would talk for half a minute more:", flush=True)
			slow[0], must[0] = 30, goose.WRITE
			out = go("correct it\n\n" + goose.writeAgain("dice.py", text), lambda tool, given, done, said: done and tool == goose.WRITE)
			slow[0] = 0
			assert out.reason == "enough" and out.used == {"write": 1} and not out.answer and out.seconds < 20 and accessible.read(os.path.join(folder, "dice.py")) == text, (out.reason, out.used, out.answer, out.seconds)
			print("A program that still counts when the time for its command is up: Goose says so, in words claw/goose.py knows, and the round ends there:", flush=True)
			with open(os.path.join(folder, "counts.py"), "w", encoding="utf-8", newline="\n") as f:
				f.write("import time\nfor left in range(60, 0, -1):\n\tprint(left)\n\ttime.sleep(1)\n")
			heard, runs[0] = [], {"command": "python counts.py", "timeout_secs": 3}
			ran = go("run it", lambda tool, given, done, said: tool == goose.SHELL and (heard.append((done, said)), goose.stillRan(said))[1], free=True)
			print(f"  {heard}", flush=True)
			assert ran.reason == "enough" and heard and heard[0][1].startswith("60\n59\n"), (ran.reason, ran.detail, heard)
			os.remove(os.path.join(folder, "counts.py"))
			print("Going on in the same session:", flush=True)
			again = go("go on", None, out.session)
			assert again.finished and again.answer == "It is written." and again.session == out.session, (again.reason, again.detail, again.answer)
		print(f"ALL AS WANTED: {there[0]} is there, {len(text.splitlines())} lines, and it is valid Python.")
	finally:
		if relay is not None:
			relay.close()
		if server is not None:
			server.shutdown()
		if child is not None:
			child.terminate()
			child.wait()
		shutil.rmtree(base, onerror=tidy)


if __name__ == "__main__":
	main()
