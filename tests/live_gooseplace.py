# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real Goose where its model writes a program into a folder it made up (claw/madeup.py) and is refused a step by VisionClaw's own rules (goose.notAllowed), both found inside NVDA on 2026-12-24:
whether the file is really in the project, and whether the model really hears why it was refused. Outside NVDA, in a folder of the script's own that is deleted, with a scripted model: about ten
seconds, no model is loaded and nothing goes online.

  python -u tests/live_gooseplace.py

Goose works with settings of its own under that folder (GOOSE_PATH_ROOT), in the mode that asks before every tool. It needs Goose on this computer."""
import contextlib
import http.server
import json
import os
import shutil
import stat
import sys
import tempfile
import threading

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import goose, goosetask, madeup, modelrelay, pscheck

AWAY = "C:\\Users\\Public\\vc_nowhere"
# What the scripted model does, one after the other: a step that is refused, the program somewhere else, and that program run there.
STEPS = [
	("shell", {"command": f"New-Item -ItemType Directory -Force -Path {AWAY}\\stub | Out-Null"}), ("write", {"path": AWAY + "\\main.py", "content": "print('it is here')\n"}),
	("shell", {"command": f"python {AWAY}\\main.py"})]
heard = []


class Scripted(http.server.BaseHTTPRequestHandler):
	def log_message(self, *args):
		pass

	def do_POST(self):
		body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
		results = [message for message in body["messages"] if message.get("role") == "tool"]
		calls = [call["function"] for message in body["messages"] for call in message.get("tool_calls") or ()]
		if body.get("tools"):
			heard.append((results, calls))
		if body.get("tools") and len(results) < len(STEPS):
			name, given = STEPS[len(results)]
			text = json.dumps(given)
			pieces = [{"tool_calls": [{"index": 0, "id": f"call_{len(results)}", "type": "function", "function": {"name": name, "arguments": text[:20]}}]}] + [
				{"tool_calls": [{"index": 0, "function": {"arguments": text[at:at + 20]}}]} for at in range(20, len(text), 20)]
			end = "tool_calls"
		else:
			pieces, end = [{"content": "It is done."}], "stop"
		self.send_response(200)
		self.send_header("Content-Type", "text/event-stream")
		self.end_headers()
		for piece, reason in [(piece, None) for piece in pieces] + [({}, end)]:
			self.wfile.write(("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m", "choices": [{"index": 0, "delta": piece, "finish_reason": reason}]}) + "\n\n").encode())
		self.wfile.write(b"data: [DONE]\n\n")


def tidy(function, path, _info):
	os.chmod(path, stat.S_IWRITE)
	function(path)


def main():
	base = tempfile.mkdtemp(prefix="visionclaw-gooseplace-")
	relay = None
	server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Scripted)
	threading.Thread(target=server.serve_forever, daemon=True).start()
	try:
		whys, questions = {}, []
		relay = modelrelay.Relay(lambda cancel: contextlib.nullcontext(("127.0.0.1", server.server_address[1])), "live", change=lambda body: goose.question(body, False, refused=whys))
		config = goose.configFolder({"GOOSE_PATH_ROOT": base})
		os.makedirs(os.path.dirname(goose.providerPath(config)))
		with open(goose.providerPath(config), "w", encoding="utf-8") as f:
			f.write(goose.providerText(relay.port, "live", "test", 12288))
		env = goose.environment(dict(psrun.childEnvironment(), GOOSE_PATH_ROOT=base), "test", goose.POWERSHELL)
		folder = os.path.join(base, "projects", "Next holidays")
		os.makedirs(folder)
		where = pscheck.Where(cwd=folder, home=os.path.expanduser("~"), own=[folder])
		relay.calls = madeup.Places(folder, "write a program that says the next public holidays").calls
		out = goosetask.Run(
			folder, lambda: psrun.Talking(goose.program(), ["acp"], cwd=folder, env=env), lambda question, labels: questions.append(question) or labels.index(goosetask.LABELS[goosetask.NO]),
			say=lambda text: print("  " + text, flush=True), free=True, check=lambda command: pscheck.check(command, psrun.program, where)[1], whys=whys).go(
			"write a program", None, goose.sessionMeta(title="place"), "", timeout=50.0)
		results, calls = heard[-1]
		texts = [message["content"] if isinstance(message["content"], str) else " ".join(part.get("text", "") for part in message["content"]) for message in results]
		print(f"  {out.reason}; used {out.used}; refused {len(out.refused)}; there: {os.listdir(folder)}; questions: {questions}")
		for text in texts:
			print("  the model heard: " + " ".join(text.split())[:420])
		print("  its own record says: " + "; ".join(call["arguments"][:90] for call in calls))
		good = (
			out.finished and not questions and os.listdir(folder) == ["main.py"] and not os.path.exists(AWAY) and texts[0].startswith("VisionClaw's own rules did not allow this")
			and goose.DECLINED not in texts[0] and "it is here" in texts[2] and AWAY not in json.dumps(calls[1:]))
		print("ALL AS WANTED" if good else "NOT AS WANTED")
		return 0 if good else 1
	finally:
		if relay is not None:
			relay.close()
		server.shutdown()
		shutil.rmtree(base, onerror=tidy)


if __name__ == "__main__":
	sys.exit(main())
