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


class Relay:
	"""use(cancel): a context manager that has the model ready and gives (host, port) of its engine while it is used.
	change(body): what plain code adds to a question before it goes on (claw/goose.py knows the model), or None.
	port: the one to listen on, or 0 for any that is free; OSError where it is taken."""

	def __init__(self, use, key, port=0, change=None, name="visionclaw"):
		self.key, self.name = key, name
		self._use, self._change = use, change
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
					for connection in upstream:
						try:
							connection.sock.shutdown(socket.SHUT_RDWR)
						except (OSError, AttributeError):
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
			with self._use(gone) as (host, port):
				connection = http.client.HTTPConnection(host, port, timeout=3600)
				upstream.append(connection)
				try:
					connection.request("POST", PATH, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
					answer = connection.getresponse()
					started = True
					handler.send_response(answer.status)
					handler.send_header("Content-Type", answer.getheader("Content-Type") or "application/json")
					handler.send_header("Connection", "close")
					handler.close_connection = True
					handler.end_headers()
					first = b""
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


def _message(data):
	try:
		return str(json.loads(data.decode("utf-8", "replace"))["error"]["message"])
	except (ValueError, KeyError, TypeError):
		return data.decode("utf-8", "replace").strip()[:300]
