# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real Goose where its model only talks about the program and is then held to the tool write (goose.onlyTool, found necessary inside
NVDA on 2026-12-22): whether the file is really there afterwards. Outside NVDA, in a folder of the script's own that is deleted.

  python -u tests/live_goosewrites.py                     a scripted model: about ten seconds, no model is loaded
  python -u tests/live_goosewrites.py MODEL.gguf ENGINE   the round after such an answer with a real model on the processor alone (no
                                                          graphics card); ENGINE is the folder with vcengine.exe; some minutes
  python -u tests/live_goosewrites.py MODEL.gguf ENGINE heard   a game whose button nobody hears (tests/test_accessible.py, SILENT) is corrected
                                                          by the real model, asked as VisionClaw asks it; with "alone" after it, the model finds
                                                          its own way with all of Goose's tools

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
from visionClaw.claw import accessible, goose, goosetask, languages, modelrelay

# As the real 14B wrote it: a line break inside the quotes, which goose.mend puts right as soon as the file is there.
GAME = "import random\n\nprint('\nYou rolled', random.randint(1, 6))\ninput('Press Enter\nto end the game.')\n"
asked = []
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
		if body.get("tool_choice") == "required":
			delta = {"tool_calls": [{"index": 0, "id": "call1", "type": "function", "function": {"name": names[0], "arguments": json.dumps({"path": "dice.py", "content": GAME})}}]}
			end = "tool_calls"
		else:
			wrote = any(message.get("role") == "tool" for message in body["messages"])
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

		def go(what):
			started = time.monotonic()
			out = goosetask.Run(folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=env), lambda question, labels: labels.index(goosetask.LABELS[goosetask.NO]),
				say=lambda text: print("  " + text, flush=True), free=False,
				wrote=lambda given: print("  mended: " + str(goose.mend(folder, given)), flush=True)).go(what, None, goose.sessionMeta(title="dice"), timeout=600.0)
			print(f"  {out.reason} {out.detail} after {time.monotonic() - started:.0f} s; used {out.used}; says: {' '.join(out.answer.split())[:200]}; there: {os.listdir(folder)}", flush=True)
			return out

		if "heard" in sys.argv[3:]:
			import test_accessible
			path = os.path.join(folder, "main.py")
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(test_accessible.SILENT + STARTS)
			task = "\n\n".join(("make my Dice game project accessible", accessible.says(languages.PYTHON, True), accessible.there(accessible.problems(folder))))
			for _round in range(2):
				before = accessible.read(path)
				if "alone" not in sys.argv[3:]:
					# As VisionClaw asks it: the file is handed over, and the model has to write it again.
					task, must[0] = task + "\n\n" + goose.writeAgain("main.py", before), goose.WRITE
				out = go(task)
				print(f"  a whole version: {goose.wholeVersion('main.py', before, accessible.read(path))}", flush=True)
				shown = goose.replacing(out.answer, languages.PYTHON, {"main.py": before})
				if accessible.read(path) == before and shown:
					print("  it only showed its new version; plain code puts it in", flush=True)
					with open(path, "w", encoding="utf-8", newline="\n") as f:
						f.write(shown[1])
				left = accessible.problems(folder)
				if not left:
					break
				task = accessible.task(left)
			text = accessible.read(path)
			print("\n".join("    " + line for line in text.splitlines()), flush=True)
			compile(text, path, "exec")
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
