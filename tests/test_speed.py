# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""How fast the model wrote and read for one request (claw/speed.py), for the box "Tokens per second of the last answer"
of the Ask VisionClaw window: the engine keeps llama.cpp's own figures from the last piece of a streamed answer (a
stand-in server on this computer sends the pieces as llama.cpp b13030 does, read in its tools/server/server-task.cpp
and server-common.cpp on 2026-12-15); the runtime adds what each question took to the request's list, whoever asks it,
and only while a request is noting; the sentences say the answer's own figures, the whole request, the model, and
nothing until the request is finished; a whole request with a scripted model marks the question that wrote the answer.
No real engine and no model is run; nothing goes online.

  python tests/test_speed.py
"""
import http.server
import json
import socketserver
import threading
import time

import harness  # noqa: F401
from visionClaw.claw import pace, runtime, speed
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.claw.llm import LLM
from visionClaw import engine as engineModule


def check(condition, message):
	if not condition:
		raise AssertionError(message)


TIMINGS = {
	"cache_n": 300, "prompt_n": 1204, "prompt_ms": 1482.0, "prompt_per_token_ms": 1.23, "prompt_per_second": 812.4,
	"predicted_n": 142, "predicted_ms": 3438.0, "predicted_per_token_ms": 24.3, "predicted_per_second": 41.3,
}


class _Server(http.server.BaseHTTPRequestHandler):
	"""Streams a chat answer the way llama.cpp's server does: one piece a token, the piece with finish_reason, and, where
	usage is asked for, a last piece with no choices; "timings" is a key of the very last piece."""

	usage = False
	timings = TIMINGS

	def log_message(self, *args):
		pass

	def do_POST(self):
		self.rfile.read(int(self.headers.get("Content-Length", 0)))
		self.send_response(200)
		self.send_header("Content-Type", "text/event-stream")
		self.end_headers()
		pieces = [{"choices": [{"index": 0, "delta": {"content": word}, "finish_reason": None}]} for word in ("Hello", " there", ".")]
		pieces.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
		if type(self).usage:
			pieces.append({"choices": [], "usage": {"completion_tokens": 3, "prompt_tokens": 9}})
		if type(self).timings is not None:
			pieces[-1]["timings"] = type(self).timings
		for piece in pieces:
			self.wfile.write(("data: " + json.dumps(piece) + "\n\n").encode("utf-8"))
		self.wfile.write(b"data: [DONE]\n\n")


class _Running:
	def poll(self):
		return None


def testEngine():
	"""The engine keeps the figures from the last piece, also where that piece has no choices, and the answer is as before."""
	server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Server)
	threading.Thread(target=server.serve_forever, daemon=True).start()
	try:
		engine = engineModule.Engine(harness.ENGINE_DIR)
		engine._proc, engine._port = _Running(), server.server_address[1]
		for usage in (False, True):
			_Server.usage = usage
			info = {}
			answer = engine.chat([{"role": "user", "content": "hi"}], 50, raw=True, info=info)
			check(answer == "Hello there.", answer)
			check(info.get("timings") == TIMINGS, ("the engine's own figures are kept", usage, info))
			found = speed.measured(info, "Made up 9B Q4_K_M", "the processor")
			check(found["engine"] and found["wrote"] == 142 and found["wroteRate"] == 41.3 and abs(found["wroteSeconds"] - 3.438) < 1e-9, found)
			check(found["read"] == 1204 and found["readRate"] == 812.4 and found["kept"] == 300, found)
		# An engine that sends no figures: the next question's info holds none from the one before.
		_Server.usage, _Server.timings = False, None
		check(engine.chat([{"role": "user", "content": "hi"}], 50, raw=True, info=info) == "Hello there.", "the answer")
		check("timings" not in info and info.get("pieces") == 4, info)
	finally:
		_Server.timings = TIMINGS
		server.shutdown()
		server.server_close()
		engine._proc = None


def testMeasured():
	found = speed.measured({"timings": TIMINGS, "first": 1.6, "seconds": 5.1, "thinking": "let me see", "answer": True}, "M", "W")
	check(found["answer"] and found["thinking"] and found["first"] == 1.6 and found["model"] == "M" and found["where"] == "W", found)
	# No figures from the engine: the pieces as they came, from the first to the last.
	counted = speed.measured({"pieces": 11, "first": 1.0, "seconds": 3.0})
	check(not counted["engine"] and counted["wrote"] == 11 and abs(counted["wroteRate"] - 5.0) < 1e-9 and "readRate" not in counted, counted)
	# Nothing measured, and nonsense, raise nothing.
	for info in ({}, None, {"timings": "x"}, {"timings": {"predicted_n": True, "predicted_ms": -3}}, {"pieces": 1, "first": 1, "seconds": 2}):
		found = speed.measured(info)
		check("wroteRate" not in found and not found["engine"], (info, found))
	# The engine's rate is used where it gave one; worked out where it gave 0.
	found = speed.measured({"timings": {"predicted_n": 20, "predicted_ms": 500.0, "predicted_per_second": 0}})
	check(abs(found["wroteRate"] - 40.0) < 1e-9, found)


def _task(state=taskModule.DONE, speeds=(), seconds=12.4):
	task = taskModule.Task("what is on my screen")
	task.speeds = list(speeds)
	task.setState(state, "Finished.")
	task.ended = task.started + seconds
	return task


def _q(wrote, ms, rate=None, answer=False, model="Qwen3.5 9B Q4_K_M", where="NVIDIA GeForce RTX 5060 Laptop GPU (dedicated graphics card)",
		read=None, readMs=None, kept=0, thinking="", first=None):
	timings = {"predicted_n": wrote, "predicted_ms": ms, "predicted_per_second": rate if rate is not None else wrote / (ms / 1000.0)}
	if read is not None:
		timings.update(prompt_n=read, prompt_ms=readMs, prompt_per_second=read / (readMs / 1000.0), cache_n=kept)
	return speed.measured({"timings": timings, "answer": answer, "thinking": thinking, "first": first}, model, where)


def testText():
	# While the request runs: only that the figures come when the answer is complete.
	running = taskModule.Task("x")
	running.speeds = [_q(10, 100.0, answer=True)]
	check(speed.text(running) == speed.NOT_YET, speed.text(running))
	# No model was asked anything.
	check(speed.text(_task()) == speed.NONE_ASKED, speed.text(_task()))
	# One question, which wrote the answer.
	said = speed.text(_task(speeds=[_q(142, 3438.0, 41.3, answer=True, read=1204, readMs=1482.0, kept=300, first=1.6)]))
	lines = said.split("\n")
	check(lines[0] == "The answer the model wrote: 142 tokens written at 41.3 tokens per second, in 3.4 seconds.", lines)
	check(lines[1] == (
		"Before that, the model read 1,204 tokens of the question at 812.4 tokens per second, in 1.5 seconds; 300 tokens it "
		"had read before were kept and not read again."), lines)
	check(lines[2] == "Its first token came 1.6 seconds after it was asked.", lines)
	check("Model: Qwen3.5 9B Q4_K_M, on NVIDIA GeForce RTX 5060 Laptop GPU (dedicated graphics card)." in lines, lines)
	check(lines[-1] == "The whole request took 12.4 seconds.", lines)
	check(not any(line.startswith("The whole request:") for line in lines), "one question is no whole request to sum up")
	# Several questions: the answer's own figures, then the whole request, averaged by how long each took.
	speeds = [_q(4, 100.0, 40.0, read=900, readMs=1000.0), _q(6, 300.0, 20.0, read=100, readMs=1000.0), _q(100, 2000.0, 50.0, answer=True)]
	lines = speed.text(_task(speeds=speeds)).split("\n")
	check(lines[0].startswith("The answer the model wrote: 100 tokens written at 50.0 tokens per second"), lines)
	whole = [line for line in lines if line.startswith("The whole request:")]
	# Written: (40*0.1 + 20*0.3 + 50*2) / 2.4 = 45.8; read: (900 + 100) / 2 = 500.
	check(whole == [
		"The whole request: 3 questions to the model, 110 tokens written at 45.8 tokens per second on average, and 1,000 "
		"tokens read at 500.0 tokens per second on average."], whole)
	# The answer in the tools' own words: the last thing the model wrote, said as that.
	lines = speed.text(_task(speeds=[_q(8, 200.0)])).split("\n")
	check(lines[0].startswith("The model did not write the answer itself") and "The last thing the model wrote: 8 tokens" in lines[0], lines)
	# Stopped, and failed: said first.
	check(speed.text(_task(taskModule.CANCELLED, [_q(8, 200.0)])).startswith(speed.STOPPED), "stopped")
	check(speed.text(_task(taskModule.FAILED, [_q(8, 200.0)])).startswith(speed.FAILED), "failed")
	check(speed.text(_task(taskModule.CANCELLED)) == speed.NONE_ASKED, "stopped before any model was asked")
	# Two models: each by its name, never by its job.
	lines = speed.text(_task(speeds=[_q(5, 100.0, model="Qwen3.5 2B Q4_K_M", where="the processor"), _q(50, 1000.0, answer=True)])).split("\n")
	check("Qwen3.5 2B Q4_K_M, on the processor: 1 question, 5 tokens written at 50.0 tokens per second on average." in lines, lines)
	check(any(line.startswith("The whole request: 2 questions to the models,") for line in lines), lines)
	check(not any(line.startswith("Model:") for line in lines) and not any("vision model" in line or "coder model" in line for line in lines), lines)
	# Thinking, and figures VisionClaw counted itself, are said.
	said = speed.text(_task(speeds=[_q(50, 1000.0, answer=True, thinking="hmm"), speed.measured({"pieces": 11, "first": 1.0, "seconds": 3.0})]))
	check("The tokens written include the model's own thinking." in said, said)
	check("For 1 question the engine gave no figures of its own, so VisionClaw counted" in said, said)
	# Questions the engine said nothing of.
	said = speed.text(_task(speeds=[speed.measured({}), speed.measured({})]))
	check(said == "The model was asked 2 questions for this request, but the engine did not say how fast it wrote.", said)
	missing = speed.text(_task(speeds=[_q(50, 1000.0, answer=True), speed.measured({})]))
	check("(the engine gave no figures for 1 of them)." in missing, missing)
	# Nothing breaks on a task that is not one.
	check(speed.text(object()) == speed.NOT_YET, "a task without a state is not finished")


class _Engine:
	"""A stand-in engine that fills in the engine's figures as engine.Engine.chat does."""

	running, modelPath = True, "Qwen3.5-9B-Q4_K_M.gguf"

	def chat(self, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None):
		if cancel is not None and cancel.is_set():
			return None
		info.update(first=0.2, pieces=11, seconds=0.7, timings={"predicted_n": 10, "predicted_ms": 500.0, "predicted_per_second": 20.0})
		return "an answer"


def makeRuntime():
	made = runtime.ModelRuntime.__new__(runtime.ModelRuntime)
	made.pace = pace.Pace()
	made.engines = {VISION: _Engine(), CODER: _Engine()}
	made.backends = {VISION: None, CODER: None}
	made.split = {VISION: False, CODER: True}
	made._idle = threading.Condition()
	made._busy = {VISION: 0, CODER: 0}
	made._lastUse = {VISION: 0.0, CODER: 0.0}
	made._local = threading.local()
	made.ensure = lambda role, context=None, cancel=None: made.engines[role]
	made._slot = lambda role: role
	made.entry = lambda role: {"id": "made-up", "name": "Qwen3.5 9B" if role == VISION else "Qwen2.5 Coder 1.5B", "quant": "Q4_K_M"}
	made.loaded = lambda role: True
	return made


def testRuntime():
	rt = makeRuntime()
	question = [{"role": "user", "content": "hi"}]
	# Outside a request that notes, nothing is kept, and the answer is as before.
	check(rt.chat(VISION, question, 50) == "an answer", "the answer")
	task = taskModule.Task("what is on my screen")
	with rt.noting(task.speeds):
		rt.chat(VISION, question, 50)  # a tool that asks the model that sees
		LLM(rt, task).text(CODER, "system", "user")  # the orchestrator's own question
		# Another thread's questions are not this request's.
		other = threading.Thread(target=lambda: rt.chat(VISION, question, 50))
		other.start()
		other.join()
		# A stopped question is not kept.
		stopped = threading.Event()
		stopped.set()
		rt.chat(VISION, question, 50, cancel=stopped)
	rt.chat(VISION, question, 50)
	check(len(task.speeds) == 2, task.speeds)
	first, second = task.speeds
	check(first["model"].startswith("Qwen3.5 9B") and first["where"] == "" and first["wroteRate"] == 20.0, first)
	check(second["model"].startswith("Qwen2.5 Coder 1.5B") and not second["answer"], second)
	# The question that words the answer is marked so.
	task.wording = True
	with rt.noting(task.speeds):
		LLM(rt, task).text(VISION, "system", "user")
	check(task.speeds[-1]["answer"], task.speeds[-1])
	# A fault while keeping it ends nothing.
	rt.entry = lambda role: 1 / 0
	with rt.noting(task.speeds):
		check(rt.chat(VISION, question, 50) == "an answer", "a fault in keeping the figures is no fault of the question")


class _Scripted(_Engine):
	"""The stand-in engine answering a whole request from a script, as test_core's scripted model does."""

	def __init__(self, script):
		self.script = script

	def chat(self, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None):
		if cancel is not None and cancel.is_set():
			return None
		system = messages[0]["content"]
		user = messages[1]["content"] if len(messages) > 1 else ""
		answer = self.script(system, user)
		wrote = 40 if not isinstance(answer, dict) else 5
		info.update(first=0.1, pieces=wrote + 1, seconds=0.5, timings={
			"predicted_n": wrote, "predicted_ms": 400.0, "predicted_per_second": wrote / 0.4,
			"prompt_n": 500, "prompt_ms": 250.0, "prompt_per_second": 2000.0, "cache_n": 0})
		return answer if isinstance(answer, str) else json.dumps(answer)


def _script(system, user):
	if system.startswith("You split a request"):
		return {"parts": ["How do I read the title of this window?"]}
	if system.startswith("You choose how VisionClaw"):
		return {"choice": "explain_keys"}
	if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader. Answer"):
		return "Press NVDA+T to hear the window title."
	if system.startswith("You check finished work"):
		return {"done": True, "missing": ""}
	if system.startswith("You check a plan while it runs"):
		return {"change": False, "why": ""}
	raise AssertionError("unexpected prompt: " + system[:80])


def testRequest():
	"""A whole request through the orchestrator, with the real runtime around a scripted engine: every question is kept,
	the one that wrote the answer is marked, and the box says the answer's own figures once the request is finished."""
	from visionClaw.claw import orchestrator, tools
	rt = makeRuntime()
	rt.engines = {VISION: _Scripted(_script), CODER: _Scripted(_script)}
	reg = tools.Registry()
	reg.add(tools.Tool(
		"look_up", "ask NVDA, the program, the window and Windows about a question",
		lambda task, question: "From NVDA: title: Reports the title of the window. Keys: NVDA+t.",
		{"question": {"type": "string", "description": "the question", "auto": True}}, looks=True,
		title="Asking NVDA, the program, the window and Windows"))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	task = taskModule.Task("How do I read the title of this window?")
	orchestrator.Orchestrator(rt, reg, lambda question, options: None, lambda: "Program: notepad.").run(task)
	check(task.state == taskModule.DONE and "NVDA+T" in task.answer, (task.state, task.answer))
	check(task.speeds and all(found["engine"] for found in task.speeds), task.speeds)
	answers = [found for found in task.speeds if found["answer"]]
	check(len(answers) == 1 and answers[0]["wrote"] == 40, task.speeds)
	check(not task.wording, "the mark is taken off again")
	said = speed.text(task)
	check(said.startswith("The answer the model wrote: 40 tokens written at 100.0 tokens per second, in 0.4 seconds."), said)
	# The stand-in has another model for each job: each is said by its name, and the questions are to the models.
	check("3 questions to the models" in said and "\nQwen3.5 9B Q4_K_M: 2 questions, 45 tokens written" in said, said)
	check("\nQwen2.5 Coder 1.5B Q4_K_M: 1 question, 5 tokens written" in said and "The whole request took" in said, said)
	# After the request, the runtime notes nothing more into it.
	before = len(task.speeds)
	rt.chat(VISION, [{"role": "system", "content": "You check finished work"}, {"role": "user", "content": ""}], 50)
	check(len(task.speeds) == before, "a question after the request is not the request's")


def testEnded():
	task = taskModule.Task("x")
	check(task.ended is None, "a running task has not ended")
	before = time.monotonic()
	task.setState(taskModule.DONE, "Finished.")
	ended = task.ended
	check(ended is not None and ended >= before, ended)
	task.setState(taskModule.FAILED, "again")
	check(task.ended == ended, "the first end counts")


testEngine()
testMeasured()
testText()
testRuntime()
testRequest()
testEnded()
print("OK")
