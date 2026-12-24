# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the address under which Goose reaches the model VisionClaw runs (docs/PLAN-goose.md, B1 and G4). The
# engine takes a new port each time it starts, stops when nobody uses it, and is started again with more context; Goose
# needs one address that stays true. So this listens on 127.0.0.1 on one port, starts the model when Goose asks for it,
# passes the question on to the engine and the answer back as it comes, and counts as a use of the model for as long as
# that takes, so that nothing unloads or restarts it in the middle.
#
# Only a program that knows the key VisionClaw made may use it: the key stands in the provider file VisionClaw writes
# into Goose's settings, which only this user can read. A web page in a browser is refused by its Origin. What passes
# through is not written to the log. No NVDA dependencies.
#
# An answer that goes round in circles is ended here (Circles), and a question that has to end in one file is put as a form (FORM): found inside NVDA
# on 2026-12-23, when Qwen3 14B wrote one answer for two hours and a quarter. The engine lets a model that has to use a tool write as much
# as it likes before it, and does not let it end before the tool was used (llama.cpp b13581, common/chat-auto-parser-generator.cpp: "content until the
# tool, the tool, the end"): the model had shown the whole file, wanted to be done, and was held to go on.

import hmac
import http.client
import http.server
import json
import select
import socket
import threading

from . import debuglog

HEADER = "X-VisionClaw-Key"
PATH = "/v1/chat/completions"
MODELS = "/v1/models"
MAX_BODY = 64 * 1024 * 1024
CHUNK = 16384
# In a question that goes on to the model: the tool of Goose's whose fields the model fills in as a form; the answer goes to Goose as a use of that tool.
FORM = "visionclaw_form"
TEXT, THOUGHT, TOOL = "content", "reasoning_content", "arguments"
# Why an answer was ended: it goes round in circles, it is longer than one may be, or nothing came any more.
CIRCLES, LONG, SILENT = "circles", "long", "silent"
# How long nothing may come: until the first word, while the question is read (longer for a longer one), and between two words.
FIRST_SECONDS, NEXT_SECONDS, READS = 600, 180, 60


class Circles:
	"""Whether an answer goes round in circles. feed(kind, piece) is True once it does: a long stretch comes word for word again, twice in what
	the model says, three times where it thinks or writes a file, or a shorter one comes a fourth time, wherever it is."""

	LONG, SHORT, STEP = 1200, 300, 200
	TIMES = {TEXT: 2, THOUGHT: 3, TOOL: 3}

	def __init__(self):
		self._text, self._looked = {}, {}

	def feed(self, kind, piece):
		text = self._text[kind] = self._text.get(kind, "") + piece
		if len(text) - self._looked.get(kind, 0) < self.STEP:
			return False
		self._looked[kind] = len(text)
		return self._comes(text, self.LONG) >= self.TIMES.get(kind, 3) or self._comes(text, self.SHORT) >= 4

	@staticmethod
	def _comes(text, size):
		"""How often the last stretch of a size stands in the text, each beside the others."""
		return text.count(text[-size:]) if len(text) >= 2 * size else 0

	def written(self):
		return sum(len(text) for text in self._text.values())


class Relay:
	"""use(cancel): a context manager that has the model ready and gives (host, port) of its engine while it is used.
	change(body): what plain code adds to a question before it goes on (claw/goose.py knows the model), or None.
	port: the one to listen on, or 0 for any that is free; OSError where it is taken."""

	def __init__(self, use, key, port=0, change=None, name="visionclaw"):
		self.key, self.name = key, name
		self._use, self._change = use, change
		# writes(characters): called now and then while the model writes, for a status update. stuck(why): called once an answer was ended here because the
		# model does not get anywhere with it: CIRCLES, LONG or SILENT. None for nobody.
		self.writes = self.stuck = None
		# calls(tool, the text of its fields): what the model asks a tool for, put right by plain code before Goose gets it (claw/madeup.py). None for nobody.
		self.calls = None
		# How many questions went through, the last problem in a sentence, and what is being answered now.
		self.asked, self.problem, self.busy = 0, "", 0
		self._lock = threading.Lock()
		outer = self

		class Handler(http.server.BaseHTTPRequestHandler):
			protocol_version = "HTTP/1.1"

			def log_message(self, *args):
				pass

			def say(self, code, body):
				data = json.dumps(body).encode("utf-8")
				self.send_response(code)
				self.send_header("Content-Type", "application/json")
				self.send_header("Content-Length", str(len(data)))
				self.send_header("Connection", "close")
				self.close_connection = True
				self.end_headers()
				self.wfile.write(data)

			def taken(self):
				"""What was sent with a question that is refused is taken off the line first: Windows would otherwise break the answer off too."""
				try:
					self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), CHUNK)))
				except ValueError:
					pass

			def refused(self):
				if self.headers.get("Origin") is not None or not hmac.compare_digest(
						(self.headers.get(HEADER) or "").encode("utf-8", "replace"), outer.key.encode()):
					self.taken()
					self.say(403, {"error": {"message": "This address is VisionClaw's own."}})
					return True
				return False

			def do_GET(self):
				if self.refused():
					return
				if self.path.split("?")[0] == MODELS:
					return self.say(200, {"object": "list", "data": [{"id": outer.name, "object": "model"}]})
				self.say(404, {"error": {"message": "There is nothing here."}})

			def do_POST(self):
				if self.refused():
					return
				if self.path.split("?")[0] != PATH:
					self.taken()
					return self.say(404, {"error": {"message": "There is nothing here."}})
				try:
					length = int(self.headers.get("Content-Length") or "")
				except ValueError:
					return self.say(411, {"error": {"message": "The length is missing."}})
				if not 0 < length <= MAX_BODY:
					return self.say(413, {"error": {"message": "The question is too long."}})
				try:
					body = json.loads(self.rfile.read(length).decode("utf-8"))
				except ValueError:
					body = None
				if not isinstance(body, dict):
					return self.say(400, {"error": {"message": "This is no question."}})
				outer.pass_(self, body)

			def handle_one_request(self):
				try:
					super().handle_one_request()
				except (OSError, ValueError):
					self.close_connection = True

		class Quiet(http.server.ThreadingHTTPServer):
			daemon_threads = True
			# On Windows an address may otherwise be taken by a second program while the first still listens.
			allow_reuse_address = False

			def handle_error(self, request, address):
				debuglog.detail("goose", "A question of Goose's to the model broke off.")

		self._http = Quiet(("127.0.0.1", port), Handler)
		self.port = self._http.server_address[1]
		threading.Thread(target=self._http.serve_forever, kwargs={"poll_interval": 0.5}, name="visionClaw-relay", daemon=True).start()

	def close(self):
		try:
			self._http.shutdown()
			self._http.server_close()
		except OSError:
			pass

	def pass_(self, handler, body):
		"""Pass one question on to the engine and its answer back."""
		gone, done = threading.Event(), threading.Event()
		upstream = []

		def watch():
			"""Goose went away, as after a stop: the engine is told by closing the connection, so that it writes no more."""
			while not done.is_set():
				try:
					ready, _w, _x = select.select([handler.connection], [], [], 0.5)
					left = bool(ready) and handler.connection.recv(1, socket.MSG_PEEK) == b""
				except (OSError, ValueError):
					left = True
				if left and not done.is_set():
					gone.set()
					for line in upstream:
						try:
							line.shutdown(socket.SHUT_RDWR)
						except OSError:
							pass
					return
				if ready:
					done.wait(0.5)

		threading.Thread(target=watch, name="visionClaw-relay-watch", daemon=True).start()
		with self._lock:
			self.asked += 1
			self.busy += 1
		started = False
		try:
			if self._change is not None:
				body = self._change(body) or body
			body = dict(body)
			form = body.pop(FORM, "")
			with self._use(gone) as (host, port):
				sent = json.dumps(body).encode("utf-8")
				connection = http.client.HTTPConnection(host, port, timeout=max(FIRST_SECONDS, len(sent) // READS))
				try:
					connection.connect()
					# Kept here: where the engine says that it closes the line after its answer, the connection forgets it at once.
					upstream.append(connection.sock)
					if gone.is_set():
						return
					connection.request("POST", PATH, sent, {"Content-Type": "application/json"})
					answer = connection.getresponse()
					started = True
					handler.send_response(answer.status)
					handler.send_header("Content-Type", answer.getheader("Content-Type") or "application/json")
					handler.send_header("Connection", "close")
					handler.close_connection = True
					handler.end_headers()
					first = b""
					if answer.status < 400 and body.get("stream"):
						upstream[0].settimeout(NEXT_SECONDS)
						self._stream(answer, handler.wfile, form)
					elif answer.status < 400 and form:
						handler.wfile.write(callsIn(_asTool(answer.read(), form), self.calls))
					elif answer.status < 400 and self.calls is not None:
						handler.wfile.write(callsIn(answer.read(), self.calls))
					else:
						while True:
							data = answer.read1(CHUNK)
							if not data:
								break
							first = first or data[:2000]
							handler.wfile.write(data)
							handler.wfile.flush()
					if answer.status >= 400:
						self.problem = _message(first)
						debuglog.log("goose", f"The engine refused a question of Goose's ({answer.status}): {self.problem}")
				finally:
					connection.close()
		except Exception as e:
			if not gone.is_set() and isinstance(e, TimeoutError):
				self._ended(SILENT, 0)
			if not gone.is_set():
				self.problem = str(e)
				debuglog.error("goose", "A question of Goose's to the model was not answered", e)
				if not started:
					handler.say(503, {"error": {"message": f"VisionClaw could not have the model answer: {e}"}})
			handler.close_connection = True
		finally:
			done.set()
			with self._lock:
				self.busy -= 1


	def _stream(self, answer, out, form):
		"""An answer as it comes, a line at a time, until the model is done or goes round in circles. form: its words are the fields of that tool."""
		circles, begun, told, last = Circles(), False, 0, {}
		# The uses of tools in this answer, {the number: [the tool's name, the text of its fields so far]}: kept until they are whole, where plain code is to put them right.
		held = {}
		calls = self.calls  # as it is now: a round that is ended takes it away while an answer may still be coming

		def letGo(right):
			"""What was kept goes on: put right where the answer came to its end, as it is where it was cut off."""
			if held:
				made = [{"index": number, "function": {"arguments": calls(name, text) if right else text}} for number, (name, text) in sorted(held.items()) if text]
				held.clear()
				out.write(b"data: " + json.dumps(dict(last, choices=[{"index": 0, "delta": {"tool_calls": made}, "finish_reason": None}])).encode("utf-8") + b"\n\n")
		while True:
			line = answer.readline()
			if not line:
				letGo(True)
				return
			piece = None
			if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
				try:
					piece = json.loads(line[5:].decode("utf-8", "replace"))
				except ValueError:
					piece = None
			choice = _choice(piece)
			if choice is None:
				if line[5:].strip() == b"[DONE]" and line.startswith(b"data:"):
					letGo(True)
				out.write(line)
				if not line.strip():
					out.flush()
				continue
			last, stuck = piece, False
			delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
			for kind, text in _pieces(delta):
				stuck = circles.feed(kind, text) or stuck
			if form:
				text = delta.pop(TEXT, None)
				if text:
					call = {"index": 0, "function": {"arguments": text}}
					if not begun:
						call.update(id="call_" + form, type="function")
						call["function"]["name"] = form
					begun = True
					delta["tool_calls"] = [call]
				if choice.get("finish_reason") == "stop" and begun:
					choice["finish_reason"] = "tool_calls"
			if calls is not None:
				for call in delta.get("tool_calls") or ():
					function = (call or {}).get("function")
					if isinstance(function, dict):
						kept = held.setdefault(call.get("index") or 0, [str(function.get("name") or ""), ""])
						kept[0] = kept[0] or str(function.get("name") or "")
						# The piece itself goes on without the text, so that Goose sees that the model is at work.
						kept[1] += function.get("arguments") or ""
						function["arguments"] = ""
				if choice.get("finish_reason") or stuck:
					letGo(choice.get("finish_reason") not in (None, "length"))
			out.write(b"data: " + json.dumps(piece).encode("utf-8") + b"\n")
			if self.writes is not None and circles.written() - told >= 400:
				told = circles.written()
				self.writes(told)
			if choice.get("finish_reason") == "length":
				self._ended(LONG, circles.written())
			elif stuck and not choice.get("finish_reason"):
				self._ended(CIRCLES, circles.written())
				end = dict(last, choices=[{"index": 0, "delta": {}, "finish_reason": "stop"}])
				out.write(b"\ndata: " + json.dumps(end).encode("utf-8") + b"\n\ndata: [DONE]\n\n")
				out.flush()
				return

	def _ended(self, why, written):
		debuglog.log("goose", f"The model does not get anywhere with this answer ({why}, {written} characters), so it was ended.")
		if self.stuck is not None:
			self.stuck(why)


def _choice(piece):
	"""The first answer in a piece of a stream, or None."""
	choices = piece.get("choices") if isinstance(piece, dict) else None
	return choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None


def _pieces(delta):
	"""What a piece of a stream adds: [(the kind, the text)]."""
	found = [(kind, delta[kind]) for kind in (TEXT, THOUGHT) if isinstance(delta.get(kind), str)]
	for call in delta.get("tool_calls") or ():
		text = ((call or {}).get("function") or {}).get("arguments")
		if isinstance(text, str):
			found.append((TOOL, text))
	return found


def _asTool(data, form):
	"""A whole answer to a form, as a use of the tool."""
	try:
		answer = json.loads(data.decode("utf-8", "replace"))
		message = answer["choices"][0]["message"]
		text = message.pop("content", "")
		message.update(content=None, tool_calls=[{"id": "call_" + form, "type": "function", "function": {"name": form, "arguments": text or "{}"}}])
		answer["choices"][0]["finish_reason"] = "tool_calls"
		return json.dumps(answer).encode("utf-8")
	except (ValueError, KeyError, TypeError, IndexError):
		return data


def callsIn(data, calls):
	"""A whole answer with the fields of each tool it uses put right (Relay.calls); as it is where it cannot be read."""
	if calls is None:
		return data
	try:
		answer = json.loads(data.decode("utf-8"))
		for choice in answer["choices"]:
			for call in choice["message"].get("tool_calls") or ():
				call["function"]["arguments"] = calls(call["function"]["name"], call["function"]["arguments"])
		return json.dumps(answer).encode("utf-8")
	except (ValueError, KeyError, TypeError, AttributeError):
		return data


def _message(data):
	try:
		return str(json.loads(data.decode("utf-8", "replace"))["error"]["message"])
	except (ValueError, KeyError, TypeError):
		return data.decode("utf-8", "replace").strip()[:300]
