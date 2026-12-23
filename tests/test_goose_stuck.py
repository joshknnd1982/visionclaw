# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A model that is stuck at Goose's work, piece by piece: an answer that goes in circles, never ends or gives no sign is ended by the relay; a file is asked
for as a form the model can finish; the same step over and over ends a round; what plain code corrects itself; which of several projects is meant.
Found inside NVDA on 2026-12-23. The engine is stood in for, and nothing is downloaded."""
import contextlib
import http.client
import http.server
import json
import os
import sys
import threading
import time
import types

import harness  # noqa: F401
from visionClaw.claw import accessible, goose, goosetask, languages, modelrelay, pyorder

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "goosetimer2.txt"), encoding="utf-8") as f:
	TIMER = f.read()


def line(delta, end=None):
	return ("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": end}]}) + "\n\n").encode()


def circles():
	# The real answer's shape: the program shown once, then the same use of a tool as text without an end. It is ended early in the second.
	escaped = json.dumps({"path": "countdown_timer.py", "content": TIMER})
	text = "I will fix it.\n\n```\n" + TIMER + "```\n\n" + ("```python\n" + escaped + "\n```\n\n") * 9
	watch, at = modelrelay.Circles(), None
	for start in range(0, len(text), 5):
		if watch.feed(modelrelay.TEXT, text[start:start + 5]):
			at = start
			break
	assert at is not None and at < len(TIMER) + 2 * len(escaped), at
	# A file written once, also a long one with lines much alike, and an answer that shows it once and writes it once, are none.
	page = "".join(f"<tr><td>{number}</td><td>Item number {number}</td><td>{number * 7}</td></tr>\n" for number in range(700))
	for kind, whole in ((modelrelay.TOOL, page), (modelrelay.TOOL, TIMER), (modelrelay.TEXT, "```\n" + TIMER + "```\n" + escaped), (modelrelay.THOUGHT, TIMER + "\nSo:\n" + TIMER)):
		watch = modelrelay.Circles()
		assert not any(watch.feed(kind, whole[start:start + 7]) for start in range(0, len(whole), 7)), kind
	# One word, or one line, without an end.
	for piece in ("the ", "I need to run it again.\n"):
		watch = modelrelay.Circles()
		assert any(watch.feed(modelrelay.THOUGHT, piece) for _ in range(900)), piece


class Engine:
	"""Stands in for llama.cpp: says[...] is what the next answer is, as pieces, a wait in seconds, or "for ever"."""

	def __init__(self):
		self.seen, self.says, self.left = [], [], threading.Event()
		outer = self

		class Handler(http.server.BaseHTTPRequestHandler):
			def log_message(self, *args):
				pass

			def do_POST(self):
				outer.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
				self.send_response(200)
				self.send_header("Content-Type", "text/event-stream")
				self.end_headers()
				try:
					for piece in outer.says.pop(0):
						if isinstance(piece, (int, float)):
							time.sleep(piece)
							continue
						self.wfile.write(piece)
						self.wfile.flush()
				except OSError:
					outer.left.set()

		self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
		self.http.daemon_threads = True
		threading.Thread(target=self.http.serve_forever, daemon=True).start()

	@contextlib.contextmanager
	def use(self, _cancel):
		yield "127.0.0.1", self.http.server_address[1]


def asked(relay, body):
	conn = http.client.HTTPConnection("127.0.0.1", relay.port, timeout=20)
	conn.request("POST", modelrelay.PATH, json.dumps(body), {"Content-Type": "application/json", modelrelay.HEADER: "secret"})
	data = conn.getresponse().read().decode("utf-8")
	conn.close()
	pieces = [json.loads(row[5:]) for row in data.split("\n") if row.startswith("data:") and "[DONE]" not in row]
	return data, [piece["choices"][0] for piece in pieces if piece.get("choices")]


def relayed():
	engine, why, written = Engine(), [], []
	must = [False]
	tools = [{"type": "function", "function": {"name": name}} for name in ("developer__shell", "developer__write")]
	relay = modelrelay.Relay(engine.use, "secret", change=lambda body: goose.onlyTool(body, goose.WRITE, "main.py") if must[0] else body)
	relay.stuck, relay.writes = why.append, written.append
	question = {"model": "m", "messages": [{"role": "user", "content": "go"}], "stream": True, "tools": tools}
	try:
		# An answer without an end is ended, Goose hears an end it knows, and the engine is let go.
		same = "I will now write the corrected program into the file, and then I will run it again to see whether it works.\n"
		engine.says = [(line({"content": same}) for _ in range(100000))]
		data, choices = asked(relay, question)
		assert why == [modelrelay.CIRCLES] and choices[-1]["finish_reason"] == "stop" and data.endswith("data: [DONE]\n\n") and len(data) < 60000, (why, len(data))
		assert engine.left.wait(10) and written and written == sorted(written), written
		# An ordinary one passes as it is, with what a tool was given, and nobody is told anything.
		why.clear()
		usual = [line({"role": "assistant", "content": "Hi"}), line({"tool_calls": [{"index": 0, "id": "a", "function": {"name": "developer__shell", "arguments": "{}"}}]}), line({}, "tool_calls"), b"data: [DONE]\n\n"]
		engine.says = [usual]
		data, choices = asked(relay, question)
		assert data.encode() == b"".join(usual) and not why and engine.seen[-1]["tools"] == tools, data
		# Longer than an answer may be.
		engine.says = [[line({"content": "a"}), line({}, "length"), b"data: [DONE]\n\n"]]
		assert asked(relay, question)[1][-1]["finish_reason"] == "length" and why == [modelrelay.LONG]
		# A file as a form: no tool is offered, the model is held to the two fields from its first sign on, and Goose gets a use of its tool, a piece at a time.
		why.clear()
		must[0] = True
		form = json.dumps({"path": "main.py", "content": "print('hello')\n"})
		engine.says = [[line({"role": "assistant", "content": None}), line({"content": form[:9]}), line({"content": form[9:]}), line({}, "stop"), b"data: [DONE]\n\n"]]
		_data, choices = asked(relay, question)
		sent = engine.seen[-1]
		assert "tools" not in sent and "tool_choice" not in sent and modelrelay.FORM not in sent and sent["response_format"]["json_schema"]["schema"]["properties"]["path"] == {"type": "string", "enum": ["main.py"]}, sent
		assert sent["messages"][-1]["content"].startswith("go\n\n") and "as a form with two fields" in sent["messages"][-1]["content"] and sent["chat_template_kwargs"] == {"enable_thinking": False}, sent
		calls = [call for choice in choices for call in choice["delta"].get("tool_calls") or ()]
		assert [call["function"].get("name") for call in calls] == ["developer__write", None] and calls[0]["id"] and "".join(call["function"]["arguments"] for call in calls) == form, calls
		assert choices[-1]["finish_reason"] == "tool_calls" and not any(choice["delta"].get("content") for choice in choices) and not why, choices
		# The same for an answer in one piece.
		relayWhole = json.loads(modelrelay._asTool(json.dumps({"choices": [{"message": {"role": "assistant", "content": form}, "finish_reason": "stop"}]}).encode(), "write"))
		assert relayWhole["choices"][0]["message"]["tool_calls"][0]["function"] == {"name": "write", "arguments": form} and relayWhole["choices"][0]["finish_reason"] == "tool_calls"
		must[0] = False
		# No sign of life between two words.
		kept, modelrelay.NEXT_SECONDS = modelrelay.NEXT_SECONDS, 1
		try:
			engine.says = [[line({"content": "Well"}), 3]]
			asked(relay, question)
			assert why == [modelrelay.SILENT], why
		finally:
			modelrelay.NEXT_SECONDS = kept
	finally:
		relay.close()
		engine.http.shutdown()
		engine.http.server_close()
	assert modelrelay.FIRST_SECONDS >= 300 and modelrelay.NEXT_SECONDS >= 120, "a slow computer reads a long question for minutes"


def ends():
	# Every answer has an end, and a longer one where the model can keep more in mind; what Goose names itself stays.
	assert goose.longest({}, 0, 8192)["max_tokens"] == 4096 and goose.longest({}, 1800, 65536)["max_tokens"] == 16384 + 1800 and goose.longest({"max_tokens": 5}, 0, 65536) == {"max_tokens": 5}
	assert goose.onlyTool({"tools": [], "messages": []}, goose.WRITE) == {"tools": [], "messages": []}
	assert "300 words" in goose.writing(1800)
	for why in (modelrelay.CIRCLES, modelrelay.LONG, modelrelay.SILENT, goosetask.COMMAND, goosetask.FILE):
		for said in (goose.stuckNow(why), goose.stillStuck(why, 3, "M", False), goose.stillStuck(why, 1, "M", True)):
			assert "VisionClaw stopped it" in said and "{" not in said and "loop" not in said and "  " not in said, said
		assert "{" not in goose.outOfIt(why, "python main.py") and "example" not in goose.outOfIt(why).lower(), why
	assert goosetask.STOPPED_HERE[-1] in goosetask.ENDED_BY_ITSELF and "stuck" in goose.STOP_REASONS


def steps():
	"""The same step over and over, as goosetask.Run counts it."""
	def run():
		made = goosetask.Run("C:/x", None, None)
		made._stop = threading.Event()
		return made
	one = run()
	for number in range(goosetask.MOST_SAME):
		assert not one._stop.is_set()
		one._circles(goose.SHELL, {"command": "python a.py"}, True, "Error: 1")
	assert one._stop.is_set() and (one.outcome.reason, one.outcome.detail, one.outcome.about) == ("stuck", goosetask.COMMAND, "python a.py")
	# Something was changed in between, or what came back is another thing each time: that is work.
	two = run()
	for number in range(8):
		two._circles(goose.SHELL, {"command": "python a.py"}, True, f"Error: {number}")
		two._circles(goose.SHELL, {"command": "python b.py"}, True, "the same")
		two._circles(goose.EDIT, {"path": "a.py"}, True, "")
	assert not two._stop.is_set()
	three = run()
	for _number in range(goosetask.MOST_WRITES):
		three._circles(goose.WRITE, {"path": "a.py"}, True, "")
	assert three.outcome.detail == goosetask.FILE and three.outcome.about == "a.py"
	# What VisionClaw ended for another reason stays that.
	four = run()
	four.outcome.reason = "enough"
	four.stuck(modelrelay.CIRCLES)
	assert four.outcome.reason == "enough"


def shown():
	"""The program shown without a language beside it, and the same as a use of a tool written out as text: the version it showed is taken."""
	new = accessible.opener(TIMER)
	assert new and new.count("speech.settings(self)") == 1 and 'speechSettingsButton = wx.Button(panel, label="Speech settings")' in new, new
	answer = "I will fix it.\n\n```\n" + new + "```\n\nNow I write it.\n\n```python\n" + json.dumps({"path": "countdown_timer.py", "content": new}) + "\n```\n"
	assert goose.replacing(answer, languages.PYTHON, {"countdown_timer.py": TIMER}) == ("countdown_timer.py", new)
	assert goose.replacing("```\nYou rolled 4\nBye\nx\n```", languages.PYTHON, {"countdown_timer.py": TIMER}) is None
	assert goose.shownFile("```\nimport random\nprint(random.random())\ninput()\n```", languages.PYTHON) and not goose.shownFile("```\n1\n2\n3\n```", languages.PYTHON) and not goose.shownFile("```\nimport a\nimport b\nimport c\n```", languages.GO)
	# The button only where it is certain where it goes.
	for other in (TIMER.replace("import speech\n", ""), TIMER.replace("vbox = wx.BoxSizer(wx.VERTICAL)", "vbox = wx.GridSizer(2, 2, 5, 5)"), TIMER.replace("vbox.Add(self.stop_btn, 0, wx.ALL, 5)", "pass"), TIMER.replace("wx.Frame", "Base"), new, "x = ("):
		assert accessible.opener(other) is None, other[:300]


def typed():
	"""The field its number comes from was read-only and said 0: nobody could ever start that timer."""
	made = pyorder.typable(TIMER)
	assert 'self.display = wx.TextCtrl(panel, value="", style=0)' in made and made.replace('value="", style=0', 'value="0", style=wx.TE_READONLY') == TIMER, made
	both = pyorder.typable(TIMER.replace("style=wx.TE_READONLY", "style=wx.TE_READONLY | wx.TE_CENTER"))
	assert "style=0 | wx.TE_CENTER" in both
	# A calculator's display that its buttons write into, another field to type in, a timer that begins at ten by itself, and a field nobody reads a number from stay as they are.
	for other in (
			TIMER.replace('speech.say("Countdown stopped")', 'self.display.AppendText("7")'), TIMER.replace("self.start_btn = ", "self.other = wx.TextCtrl(panel)\n        self.start_btn = "),
			TIMER.replace('value="0"', 'value="10"'), TIMER.replace("int(self.display.GetValue())", "int(5)"), TIMER.replace("self.start_btn = ", "self.spin = wx.SpinCtrl(panel)\n        self.start_btn = "), made, ""):
		assert pyorder.typable(other) is None, other[:400]


def newest():
	"""The same program written anew is in a project with the next number: a part of the name means the newest, the whole name means that one."""
	goose.setState(True, goose.ASK_ME, ["Talking countdown timer", "Talking countdown timer 2", "Talking countdown timer 10", "Dice game", "Dice game go"])
	try:
		for text, project in (
				("run my countdown timer program", "talking countdown timer 10"), ("run my talking countdown timer program", "talking countdown timer"), ("run my talking countdown timer 2 program", "talking countdown timer 2"),
				("run my dice game", "dice game")):
			assert (goose.wish(text) or {}).get("project", "").lower() == project, (text, goose.wish(text))
	finally:
		goose.setState(False, goose.ASK_ME, [])


for part in (circles, relayed, ends, steps, shown, typed, newest):
	part()
	print(f"{part.__name__}: OK")
print("OK")
