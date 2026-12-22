# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a client of the Agent Client Protocol (ACP), the language another program speaks with Goose
# (docs/PLAN-goose.md, B2): JSON-RPC 2.0, one JSON message to a line, over a child's standard input and output.
#
# Read on 2026-12-21, nothing written from memory: agentclientprotocol.com (the overview), and Goose 1.64.0's own
# server, crates/goose/src/acp/server.rs and server/dispatch.rs (initialize, session/new, session/load, session/prompt,
# session/cancel, session/set_mode, session/set_config_option; the stream of session/update; session/request_permission,
# which the agent sends when it wants to use a tool and which it waits for). Tried the same day against the real
# goose.exe 1.64.0 with a stand-in for the model (tests/live_goose.py). Read both again for a newer Goose.
#
# How it is built: one thread only reads lines and puts them into a queue. Everything else happens in the thread that
# called: call() sends a request and works through the queue until its answer is there, and hands what the agent sends
# meanwhile to onUpdate and onRequest. So a question to the user can take as long as it takes, nothing is handled twice
# at once, and what the agent sent first is handled first. Every wait ends when the request is stopped.
#
# What arrives is data written by another program and its model: it is read here and never run, and a message that is
# none of the protocol's is left out and written to the log. No NVDA dependencies: the streams are given to it.

import json
import queue
import threading
import time

from . import debuglog

VERSION = 1
# JSON-RPC's own numbers for what went wrong (jsonrpc.org, "Error object").
METHOD_NOT_FOUND, INTERNAL_ERROR = -32601, -32603
# A message longer than this is not read: it is no message a coding task needs, and it would fill NVDA's memory.
MAX_LINE = 32 * 1024 * 1024
# How long the queue is waited on at a time, so that a stop is seen soon, in seconds.
TICK = 0.1
# How long the agent may take to end a turn by itself after it was told to stop, in seconds.
CANCEL_SECONDS = 10.0

# Why a turn ended, as the protocol names it.
END_TURN, MAX_TOKENS, MAX_TURNS, REFUSAL, CANCELLED = "end_turn", "max_tokens", "max_turn_requests", "refusal", "cancelled"


class AcpError(Exception):
	"""The agent answered with an error, went away, or was told to stop. code: JSON-RPC's number or None."""

	def __init__(self, message, code=None, data=None):
		super().__init__(message)
		self.code, self.data = code, data


class Gone(AcpError):
	"""The agent's program ended or closed its end."""


class Stopped(AcpError):
	"""The user stopped the request and the agent did not end the turn by itself in time."""


class Client:
	"""reader and writer: the child's standard output and input, as binary streams.
	onUpdate(sessionId, update): a session/update message, in order.
	onRequest(method, params): what the agent asks; returns the result, a dictionary, or None for a method that is not
	known here. An error raised in it is answered as an error and passed on once the answer is sent."""

	def __init__(self, reader, writer, onUpdate=None, onRequest=None):
		self._reader, self._writer = reader, writer
		self.onUpdate, self.onRequest = onUpdate, onRequest
		self._queue = queue.Queue()
		self._answers = {}
		self._next = 0
		self._lock = threading.Lock()
		self.gone = False
		self._thread = threading.Thread(target=self._read, name="visionClaw-acp", daemon=True)
		self._thread.start()

	# --- The lines ---

	def _read(self):
		"""Read whole lines until the agent closes its end. Runs in a thread of its own."""
		try:
			while True:
				line = self._reader.readline(MAX_LINE)
				if not line:
					break
				if not line.endswith(b"\n") and len(line) >= MAX_LINE:
					debuglog.log("goose", "A message longer than VisionClaw reads was left out.")
					while line and not line.endswith(b"\n"):
						line = self._reader.readline(MAX_LINE)
					continue
				self._queue.put(line)
		except (OSError, ValueError):
			pass  # the stream was closed: said by whoever waits
		self._queue.put(None)

	def _send(self, message):
		data = (json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8", "replace")
		try:
			with self._lock:
				self._writer.write(data)
				self._writer.flush()
		except (OSError, ValueError) as e:
			self.gone = True
			raise Gone(f"The agent took no more messages: {e}")

	def notify(self, method, params):
		"""Tell the agent something it does not answer."""
		self._send({"jsonrpc": "2.0", "method": method, "params": params})

	# --- What comes ---

	def _handle(self, line):
		"""One line: an answer, a message or a question of the agent's."""
		try:
			message = json.loads(line.decode("utf-8", "replace"))
		except ValueError:
			debuglog.detail("goose", "A line that is no message: " + line[:200].decode("utf-8", "replace"))
			return
		if not isinstance(message, dict):
			return
		method, ident = message.get("method"), message.get("id")
		params = message.get("params")
		params = params if isinstance(params, dict) else {}
		if not isinstance(method, str):
			if ident is not None and ("result" in message or "error" in message):
				self._answers[ident] = message
			return
		if ident is None:
			if method == "session/update" and self.onUpdate is not None:
				update = params.get("update")
				if isinstance(update, dict):
					self.onUpdate(str(params.get("sessionId") or ""), update)
			return
		failed = None
		try:
			result = self.onRequest(method, params) if self.onRequest is not None else None
		except Exception as e:
			failed, result = e, None
		if failed is not None:
			self._send({"jsonrpc": "2.0", "id": ident, "error": {"code": INTERNAL_ERROR, "message": "The client could not answer."}})
			raise failed
		if result is None:
			self._send({"jsonrpc": "2.0", "id": ident, "error": {"code": METHOD_NOT_FOUND, "message": f"{method} is not offered by this client."}})
		else:
			self._send({"jsonrpc": "2.0", "id": ident, "result": result})

	def pump(self, seconds=0.0):
		"""Handle what has arrived, waiting at most this long for the first message. False once the agent is gone and
		everything it sent is handled."""
		try:
			line = self._queue.get(timeout=seconds) if seconds > 0 else self._queue.get_nowait()
		except queue.Empty:
			return True
		if line is None:
			self.gone = True
			return False
		self._handle(line)
		return True

	# --- Asking the agent ---

	def call(self, method, params, cancel=None, timeout=None, onStop=None):
		"""Send a request and return the agent's result, a dictionary. What the agent sends meanwhile is handled here.
		cancel: the task's event. When it is set, onStop is called once, if there is one, to tell the agent, and the
		answer is waited for CANCEL_SECONDS longer; then Stopped is raised. timeout: seconds without the answer after
		which AcpError is raised, or None for no limit: the time spent in onRequest, where the user is asked, does not
		count."""
		self._next += 1
		ident = self._next
		self._send({"jsonrpc": "2.0", "id": ident, "method": method, "params": params})
		waited, stopAt = 0.0, None
		while True:
			if ident in self._answers:
				message = self._answers.pop(ident)
				error = message.get("error")
				if error is not None:
					error = error if isinstance(error, dict) else {"message": str(error)}
					data = error.get("data")
					text = str(error.get("message") or "The agent reported an error.")
					if data:
						text += " " + (data if isinstance(data, str) else json.dumps(data, ensure_ascii=False))
					raise AcpError(text, error.get("code"), data)
				result = message.get("result")
				return result if isinstance(result, dict) else {}
			if cancel is not None and cancel.is_set():
				now = time.monotonic()
				if stopAt is None:
					stopAt = now + CANCEL_SECONDS
					if onStop is None:
						raise Stopped("Stopped.")
					onStop()
				elif now >= stopAt:
					raise Stopped("The agent did not end by itself.")
			if timeout is not None and waited >= timeout:
				raise AcpError(f"The agent did not answer {method} in {timeout:g} seconds.")
			began = time.monotonic()
			empty = self._queue.empty()
			if not self.pump(TICK):
				if ident in self._answers:
					continue
				raise Gone("The agent's program ended.")
			if empty:
				waited += min(TICK, time.monotonic() - began)

	# --- The protocol's own jobs ---

	def initialize(self, name="VisionClaw", version="", timeout=60.0, cancel=None):
		return self.call("initialize", {
			"protocolVersion": VERSION, "clientCapabilities": {},
			"clientInfo": {"name": name, "version": version or "1"}}, cancel, timeout)

	def newSession(self, cwd, mcpServers=(), timeout=120.0, cancel=None):
		return self.call("session/new", {"cwd": cwd, "mcpServers": list(mcpServers)}, cancel, timeout)

	def loadSession(self, sessionId, cwd, mcpServers=(), timeout=120.0, cancel=None):
		return self.call("session/load", {"sessionId": sessionId, "cwd": cwd, "mcpServers": list(mcpServers)}, cancel, timeout)

	def setMode(self, sessionId, mode, timeout=30.0, cancel=None):
		return self.call("session/set_mode", {"sessionId": sessionId, "modeId": mode}, cancel, timeout)

	def prompt(self, sessionId, text, cancel=None):
		"""One turn. Returns why it ended (END_TURN, ...). A stop is sent to the agent as session/cancel."""
		result = self.call(
			"session/prompt", {"sessionId": sessionId, "prompt": [{"type": "text", "text": text}]}, cancel, None,
			onStop=lambda: self.notify("session/cancel", {"sessionId": sessionId}))
		return str(result.get("stopReason") or "")


# --- What the protocol's messages hold ---

def modeOf(result):
	"""The mode a session is in as the agent says it in its answer to session/new or session/load, or ""."""
	modes = result.get("modes") if isinstance(result, dict) else None
	return str((modes or {}).get("currentModeId") or "") if isinstance(modes, dict) else ""


def textOf(content):
	"""The text of a content block, or "" where it is none."""
	return str(content.get("text") or "") if isinstance(content, dict) and content.get("type") == "text" else ""


def cancelled():
	return {"outcome": {"outcome": "cancelled"}}


def answer(params, yes):
	"""The answer to session/request_permission: this once, yes or no, by the id the agent itself gave the choice.
	"Allow always" is never chosen; where the agent offers no "allow once", a yes is not given."""
	wanted = "allow_once" if yes else "reject_once"
	for option in params.get("options") or ():
		if isinstance(option, dict) and option.get("kind") == wanted and option.get("optionId"):
			return {"outcome": {"outcome": "selected", "optionId": str(option["optionId"])}}
	return cancelled()
