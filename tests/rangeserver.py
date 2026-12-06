# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Tiny local HTTP server with Range support, used by the tests in place of GitHub and Hugging Face."""
import http.server
import os
import threading
import time
import urllib.parse


def serve(root, failAfterBytes=None, ranges=True, delay=0.0, expireAfter=None, redirectHost=None):
	"""Serve files from root on a free port. If failAfterBytes is set, the first full download is cut off there.
	ranges=False answers every request with the whole file, as a server without Range support does. delay: seconds each
	answer waits before it is sent, so that requests at the same time overlap. /r/<name> redirects to /<name>?sig=<n>, as
	Hugging Face redirects to a signed address of a content server; with expireAfter, a signed address answers 403 after
	that many requests, and /r/ then gives a new one. redirectHost: the host the redirect points at (to test a server a
	file may not come from). Returns (baseUrl, server); server.stats holds requests (path, range), active and most."""
	state = {"failAfter": failAfterBytes, "sig": 1, "used": 0}
	stats = {"requests": [], "active": 0, "most": 0}
	lock = threading.Lock()

	class Handler(http.server.BaseHTTPRequestHandler):
		protocol_version = "HTTP/1.0"

		def log_message(self, *a):
			pass

		def do_GET(self):
			parts = urllib.parse.urlsplit(self.path)
			rng = self.headers.get("Range")
			with lock:
				stats["requests"].append((self.path, rng))
				stats["active"] += 1
				stats["most"] = max(stats["most"], stats["active"])
			try:
				self._answer(parts, rng)
			finally:
				with lock:
					stats["active"] -= 1

		def _answer(self, parts, rng):
			if parts.path.startswith("/r/"):
				with lock:
					sig = state["sig"]
				host = redirectHost or "127.0.0.1"
				self.send_response(302)
				self.send_header("Location", f"http://{host}:{self.server.server_address[1]}/{parts.path[3:]}?sig={sig}")
				self.send_header("Content-Length", "0")
				self.end_headers()
				return
			if expireAfter is not None and parts.query:
				with lock:
					# Only the address in use counts its requests; an old one is simply refused.
					expired = parts.query != f"sig={state['sig']}"
					if not expired:
						state["used"] += 1
						if state["used"] > expireAfter:
							state["sig"] += 1
							state["used"] = 0
							expired = True
				if expired:
					self.send_error(403)
					return
			path = os.path.join(root, parts.path.lstrip("/"))
			if not os.path.isfile(path):
				self.send_error(404)
				return
			size = os.path.getsize(path)
			if delay:
				time.sleep(delay)
			start, end = 0, size - 1
			if rng and ranges:
				first, _sep, last = rng.split("=")[1].partition("-")
				start = int(first)
				if last.strip():
					end = min(int(last), size - 1)
				self.send_response(206)
				self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
			else:
				self.send_response(200)
			self.send_header("Content-Length", str(end - start + 1))
			self.end_headers()
			limit = end + 1
			if state["failAfter"] is not None and not rng:
				limit, state["failAfter"] = state["failAfter"], None
			with open(path, "rb") as f:
				f.seek(start)
				sent = start
				while sent < limit:
					block = f.read(min(1 << 20, limit - sent))
					if not block:
						break
					try:
						self.wfile.write(block)
					except OSError:
						return
					sent += len(block)
			if sent < end + 1:
				self.connection.close()

	server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
	server.stats = stats
	threading.Thread(target=server.serve_forever, daemon=True).start()
	return f"http://127.0.0.1:{server.server_address[1]}", server
