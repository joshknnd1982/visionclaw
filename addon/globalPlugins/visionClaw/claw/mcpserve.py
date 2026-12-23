# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a small server of the Model Context Protocol (MCP) on this computer, through which Goose may ask
# VisionClaw what a screen reader finds in a window (docs/PLAN-goose.md, B3). Here is only the protocol: which tools
# there are and what each does is given to it by goosebridge.py and mcpbridge.py.
#
# Read on 2026-12-21 in the protocol's own specification, version 2025-06-18 (github.com/modelcontextprotocol/
# modelcontextprotocol, docs/specification/2025-06-18: basic/transports, basic/lifecycle, server/tools), and tried the
# same day with the real Goose 1.64.0. What it says and what follows from it here:
# - "Streamable HTTP": every message is a POST to one address; a request is answered with one JSON object; a
#   notification with 202 and no body; a GET and a DELETE may be answered with 405, because nothing is sent unasked.
# - "Servers MUST validate the Origin header": Goose sends none, a web page always does, so a request with one is
#   refused. "SHOULD bind only to localhost": 127.0.0.1 and nothing else. "SHOULD implement proper authentication": a
#   key made when it starts, handed to Goose in memory for one session, compared in constant time.
#
# Whatever arrives is a model's words, never the user's. An error in a tool is told to Goose and written to the log; it
# never leaves this file, so it never reaches NVDA. No NVDA dependencies.

import hmac
import http.server
import json
import secrets
import threading

from . import debuglog

VERSIONS = ("2025-06-18", "2025-03-26", "2025-11-25")
PATH = "/mcp"
# The largest message taken, in bytes: a tool's form is small.
MAX_BODY = 256 * 1024
CHUNK = 16384
# JSON-RPC's own numbers.
PARSE_ERROR, INVALID, NO_METHOD, BAD_PARAMS = -32700, -32600, -32601, -32602


class Tool:
	"""One tool. run(form): a dictionary of the fields the model filled in, checked against properties; returns the
	text for the model. It runs in a thread of the server's. Raise ToolProblem to say what went wrong in words."""

	__slots__ = ("name", "description", "properties", "required", "run")

	def __init__(self, name, description, properties, run, required=()):
		self.name, self.description, self.properties = name, description, dict(properties)
		self.required, self.run = tuple(required), run

	def listed(self):
		return {
			"name": self.name, "description": self.description,
			"inputSchema": {"type": "object", "properties": self.properties, "required": list(self.required)},
			"annotations": {"readOnlyHint": True, "destructiveHint": False},
		}

	def form(self, given):
		"""The fields the model gave, only those the tool has and only of the right kind. ValueError where one that is
		required is missing."""
		found = {}
		for name, spec in self.properties.items():
			value = given.get(name) if isinstance(given, dict) else None
			kind = spec.get("type")
			if kind == "string" and isinstance(value, (str, int, float)) and not isinstance(value, bool):
				value = str(value)[: int(spec.get("maxLength", 2000))]
			elif kind == "array" and isinstance(value, list):
				value = [str(item)[:200] for item in value if isinstance(item, (str, int, float))][: int(spec.get("maxItems", 10))]
			elif kind == "boolean" and isinstance(value, bool):
				pass
			else:
				value = None
			if value not in (None, "", []):
				found[name] = value
			elif name in self.required:
				raise ValueError(f"The field {name} is missing.")
		return found


class ToolProblem(Exception):
	"""What a tool could not do, in words the model may read."""


class Server:
	"""Serves tools on 127.0.0.1 while it is open. mcpServer() is what session/new of the ACP takes."""

	def __init__(self, tools, version="1", name="visionclaw"):
		self.tools = {tool.name: tool for tool in tools}
		self.name, self.version = name, version
		self.token = secrets.token_urlsafe(32)
		# How often each tool was called, for what is said at the end of a task and for tests.
		self.called = {}
		outer = self

		class Handler(http.server.BaseHTTPRequestHandler):
			protocol_version = "HTTP/1.1"
			timeout = 600

			def log_message(self, *args):
				pass

			def _reply(self, code, body=None):
				data = b"" if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
				self.send_response(code)
				if data:
					self.send_header("Content-Type", "application/json")
				self.send_header("Content-Length", str(len(data)))
				if code >= 400:
					self.send_header("Connection", "close")
					self.close_connection = True
				self.end_headers()
				if data:
					self.wfile.write(data)

			def _refused(self):
				"""Whether this request is not Goose's: a web page's, another address, or without the key. What was sent with it is taken off the
				line first: Windows would otherwise break the answer off too."""
				code = self._wrong()
				if code:
					try:
						self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), CHUNK)))
					except ValueError:
						pass
					self._reply(code)
				return bool(code)

			def _wrong(self):
				if self.headers.get("Origin") is not None:
					return 403
				elif self.path.split("?")[0] != PATH:
					return 404
				elif not hmac.compare_digest(
						(self.headers.get("Authorization") or "").encode("utf-8", "replace"), f"Bearer {outer.token}".encode()):
					return 401
				return 0

			def do_GET(self):
				if not self._refused():
					self._reply(405)

			do_DELETE = do_GET

			def do_POST(self):
				if self._refused():
					return
				try:
					length = int(self.headers.get("Content-Length") or "")
				except ValueError:
					return self._reply(411)
				if not 0 <= length <= MAX_BODY:
					return self._reply(413)
				try:
					message = json.loads(self.rfile.read(length).decode("utf-8"))
				except ValueError:
					return self._reply(400, {"jsonrpc": "2.0", "id": None, "error": {"code": PARSE_ERROR, "message": "This is no JSON."}})
				answer = outer.answer(message)
				self._reply(202 if answer is None else 200, answer)

			def handle_one_request(self):
				try:
					super().handle_one_request()
				except (OSError, ValueError):
					self.close_connection = True

		class Quiet(http.server.ThreadingHTTPServer):
			daemon_threads = True
			allow_reuse_address = False

			def handle_error(self, request, address):
				debuglog.detail("goose", "A request to VisionClaw's tools for Goose broke off.")

		self._http = Quiet(("127.0.0.1", 0), Handler)
		self.port = self._http.server_address[1]
		self._thread = threading.Thread(
			target=self._http.serve_forever, kwargs={"poll_interval": 0.2}, name="visionClaw-mcp", daemon=True)
		self._thread.start()

	@property
	def url(self):
		return f"http://127.0.0.1:{self.port}{PATH}"

	def mcpServer(self):
		"""This server as session/new of the Agent Client Protocol names one that is reached over HTTP."""
		return {
			"type": "http", "name": self.name, "url": self.url,
			"headers": [{"name": "Authorization", "value": f"Bearer {self.token}"}]}

	def close(self):
		try:
			self._http.shutdown()
			self._http.server_close()
		except OSError:
			pass

	def answer(self, message):
		"""The answer to one message, or None where none is due."""
		if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
			return {"jsonrpc": "2.0", "id": None, "error": {"code": INVALID, "message": "This is no message of the protocol."}}
		ident, method = message.get("id"), message.get("method")
		params = message.get("params") if isinstance(message.get("params"), dict) else {}
		if ident is None or not isinstance(method, str):
			return None

		def result(value):
			return {"jsonrpc": "2.0", "id": ident, "result": value}

		if method == "initialize":
			asked = params.get("protocolVersion")
			return result({
				"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
				"serverInfo": {"name": self.name, "title": "VisionClaw", "version": self.version}})
		if method == "ping":
			return result({})
		if method == "tools/list":
			return result({"tools": [tool.listed() for tool in self.tools.values()]})
		if method == "tools/call":
			tool = self.tools.get(params.get("name"))
			if tool is None:
				return {"jsonrpc": "2.0", "id": ident, "error": {"code": BAD_PARAMS, "message": "There is no such tool."}}
			text, bad = self._run(tool, params.get("arguments") or {})
			return result({"content": [{"type": "text", "text": text}], "isError": bad})
		return {"jsonrpc": "2.0", "id": ident, "error": {"code": NO_METHOD, "message": f"{method} is not offered."}}

	def _run(self, tool, given):
		"""(the text for the model, whether it went wrong). Never raises."""
		self.called[tool.name] = self.called.get(tool.name, 0) + 1
		try:
			return str(tool.run(tool.form(given)) or "Nothing was found."), False
		except (ToolProblem, ValueError) as e:
			return str(e), True
		except Exception as e:
			if type(e).__name__ in ("Cancelled", "EngineCancelled"):
				return "The person stopped the task.", True
			debuglog.error("goose", f"VisionClaw's tool {tool.name} for Goose failed", e)
			return "VisionClaw could not do this.", True
