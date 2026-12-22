# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""One way to talk to any engine (claw/enginekinds.py, engine.py): the same questions asked of a stand-in for llama.cpp's
server and of one that answers as Janas's own page (docs/serving.md of v2026.12.16) says it does. No engine is run."""
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import harness  # noqa: F401
from visionClaw import engine
from visionClaw.claw import enginekinds, janas, speed

ASKED = []


class Handler(BaseHTTPRequestHandler):
	def log_message(self, *args):
		pass

	def _send(self, status, body, kind="application/json"):
		self.send_response(status)
		self.send_header("Content-Type", kind)
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_GET(self):
		self._send(200, json.dumps(self.server.health).encode())

	def do_POST(self):
		body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
		ASKED.append((self.path, dict(self.headers), body))
		if self.server.key and self.headers.get("Authorization") != "Bearer " + self.server.key:
			return self._send(401, b'{"error": {"message": "wrong key"}}')
		if self.server.opening:
			# As the real janas-server does (seen on 2026-12-21): a piece with no words at once, keep-alive lines while it reads.
			self.send_response(200)
			self.send_header("Content-Type", "text/event-stream")
			self.end_headers()
			self.wfile.write(b'data: {"choices": [{"delta": {"role": "assistant", "content": ""}, "finish_reason": null}]}\n\n: keep-alive\n\n')
			self.wfile.flush()
			time.sleep(self.server.opening)
			self.wfile.write(b'data: {"choices": [{"delta": {"content": "Hello."}, "finish_reason": "stop"}]}\n\ndata: [DONE]\n\n')
			return
		pieces = [{"choices": [{"delta": {"reasoning_content": "Hm. "}}]}, {"choices": [{"delta": {"content": "Hello "}}]},
			{"choices": [{"delta": {"content": "there."}, "finish_reason": "stop"}]}]
		if self.server.janas and (body.get("stream_options") or {}).get("include_usage"):
			pieces.append({"choices": [], "usage": {"prompt_tokens": 2215, "completion_tokens": 16,
				"prompt_tokens_details": {"cached_tokens": 215}, "janas": {"context_used": 2232, "context_size": 8192,
					"input_seconds": 40.0, "output_seconds": 2.0}}})
		elif not self.server.janas:
			pieces[-1]["timings"] = {"prompt_n": 7, "prompt_ms": 10.0, "predicted_n": 3, "predicted_ms": 100.0}
		text = "".join(f"data: {json.dumps(piece)}\n\n" for piece in pieces) + "data: [DONE]\n\n"
		self._send(200, text.encode(), "text/event-stream")


class Alive:
	"""A process that runs."""
	def poll(self):
		return None

	def kill(self):
		pass

	def wait(self, timeout=None):
		pass


def server(isJanas, key=""):
	found = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
	found.janas, found.key, found.health, found.opening = isJanas, key, {"status": "ok"}, 0
	threading.Thread(target=found.serve_forever, daemon=True).start()
	return found


def standIn(kind, srv, key=""):
	eng = engine.Engine("C:\\nowhere", kind=kind)
	eng._proc, eng._port, eng._key, eng._config = Alive(), srv.server_address[1], key, ("m", None, (), 4096, ())
	return eng


QUESTION = [{"role": "user", "content": "Say hello."}]

# --- llama.cpp is as it was: no key, nothing added, its own figures passed on as they are.
srv = server(False)
eng = standIn(enginekinds.LLAMA, srv)
info = {}
assert eng.chat(QUESTION, 20, info=info) == "Hello there."
path, headers, body = ASKED[-1]
assert path == "/v1/chat/completions" and "Authorization" not in headers and "stream_options" not in body
assert body["dry_multiplier"] == 0.8 and body["chat_template_kwargs"] == {"enable_thinking": False}
assert info["timings"] == {"prompt_n": 7, "prompt_ms": 10.0, "predicted_n": 3, "predicted_ms": 100.0}
assert info["thinking"] == "Hm. " and info["finish"] == "stop"
assert engine.Engine("C:\\nowhere").exe.endswith("vcengine.exe")
assert enginekinds.LLAMA.arguments(5000, "m.gguf", "p.gguf", ["-ngl", "99"], 8192, ["--no-warmup"]) == [
	"-m", "m.gguf", "--host", "127.0.0.1", "--port", "5000", "-c", "8192", "-np", "1", "--no-webui", "--mmproj", "p.gguf",
	"-ngl", "99", "--no-warmup"]

# --- Janas: its key with every request, its figures asked for and given llama.cpp's names, thoughts apart.
srv = server(True, "secret-of-this-start")
eng = standIn(janas.KIND, srv, "secret-of-this-start")
info = {}
assert eng.chat(QUESTION, 20, info=info) == "Hello there."
path, headers, body = ASKED[-1]
assert headers["Authorization"] == "Bearer secret-of-this-start" and body["stream_options"] == {"include_usage": True}
assert body["dry_multiplier"] == 0.8, "it takes llama.cpp's own setting against repeating under the same names"
assert info["timings"]["prompt_n"] == 2000 and info["timings"]["cache_n"] == 215 and info["timings"]["predicted_n"] == 16
assert info["timings"]["prompt_per_second"] == 50.0 and info["timings"]["predicted_per_second"] == 8.0
assert info["thinking"] == "Hm. "
row = speed.measured(info, "Qwen4", "the processor")
assert row, "the box of tokens per second has nothing for Janas"
# Without the key it is refused, and the refusal is an error in words, never an empty answer.
try:
	standIn(janas.KIND, srv, "wrong").chat(QUESTION, 20)
	raise AssertionError("a wrong key was taken")
except engine.EngineError as e:
	assert "wrong key" in str(e)
assert janas.KIND.figures({"usage": {"prompt_tokens": 3}}) is None and janas.KIND.figures({"choices": []}) is None

# --- The first piece is the first with something in it: Janas sends an empty one at once, and reads for half a minute after it.
# Taken for the first word, it said "after 0 seconds", kept a slow model for a fast one (claw/pace.py), and told the watchdog
# that an answer had begun (claw/stall.py).
srv.opening, beats, begun = 0.6, [], time.monotonic()
info = {"beat": lambda: beats.append(time.monotonic() - begun)}
assert standIn(janas.KIND, srv, "secret-of-this-start").chat(QUESTION, 20, raw=True, info=info) == "Hello."
assert info["first"] >= 0.5 and info["pieces"] == 1 and len(beats) == 1 and beats[0] >= 0.5, (info, beats)
srv.opening = 0

# --- When it is ready: "warming" answers requests and may last for ever; while it calibrates, a request would wait.
for health, ready in (({"status": "ok", "state": "ready"}, True), ({"status": "ok", "state": "warming", "preload": {"done": 1, "total": 9}}, True),
		({"status": "ok", "state": "calibrating"}, False), ({"status": "loading"}, False), ([], False)):
	assert janas.KIND.ready(health) is ready, health
	srv.health = health
	eng = standIn(janas.KIND, srv)
	eng.stop = lambda: None
	begun = time.monotonic()
	try:
		eng._waitHealthy(0.5)
		assert ready
	except engine.EngineError:
		assert not ready and time.monotonic() - begun >= 0.4

# --- A real start of a stand-in program: the arguments and the environment it gets, a key that is new each time and is in
# no argument, and another engine from the next start on (useDir).
with tempfile.TemporaryDirectory() as folder:
	script = os.path.join(folder, "say.py")
	with open(script, "w", encoding="utf-8") as f:
		f.write(
			"import json, os, sys\n"
			"from http.server import BaseHTTPRequestHandler, HTTPServer\n"
			"json.dump([sys.argv[1:], os.environ.get('JANAS_API_KEY'), os.environ.get('JANAS_CACHE_DIR')], open(os.path.join(os.path.dirname(__file__), 'got.json'), 'w'))\n"
			"class H(BaseHTTPRequestHandler):\n"
			"\tdef log_message(self, *a): pass\n"
			"\tdef answer(self):\n"
			"\t\tn = int(self.headers.get('Content-Length') or 0); self.rfile.read(n)\n"
			"\t\tb = json.dumps({'status': 'ok', 'state': 'warming'}).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)\n"
			"\tdo_GET = do_POST = answer\n"
			"HTTPServer(('127.0.0.1', int(sys.argv[sys.argv.index('--port') + 1])), H).serve_forever()\n")

	class Standing(janas.Kind):
		exe = os.path.basename(sys.executable)

		def arguments(self, *args):
			return [script] + super().arguments(*args)
	eng = engine.Engine(folder)
	assert eng.kind is enginekinds.LLAMA
	eng.useDir(os.path.dirname(sys.executable), (), Standing())
	keys = []
	for _ in range(2):
		eng.ensure("m.gguf", None, janas.engineArgs(4, folder), 8192, env=janas.environment(folder))
		try:
			assert eng.running and eng.context == 8192 and eng.modelPath == "m.gguf"
			with open(os.path.join(folder, "got.json"), encoding="utf-8") as f:
				got, key, cache = json.load(f)
		finally:
			eng.stop()
		assert got[0] == "m.gguf" and "--no-web" in got and got[got.index("--cache") + 1] == "4" and cache.startswith(folder)
		assert key and key not in " ".join(got)
		keys.append(key)
	assert keys[0] != keys[1]

assert set(enginekinds.kinds()) == {enginekinds.LLAMA_ID, enginekinds.JANAS_ID}
assert enginekinds.kind("janas") is janas.KIND and enginekinds.kind("something else") is enginekinds.LLAMA
print("test_enginekinds: all passed. OK")
