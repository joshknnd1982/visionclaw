# Copyright (C) 2026 Athiban Vijay
# Modified for VisionClaw, 2026, by Josh Kennedy.
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - resumable, verified downloads. No NVDA dependencies.

import ctypes
import hashlib
import json
import os
import socket
import ssl
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "VisionClaw"
_BLOCK = 1 << 20
# A large file is downloaded over several connections at once, each fetching one piece of it with a Range request: the
# servers of Hugging Face and GitHub often hold each connection to a speed of its own. The owner said on 2026-12-06,
# when a model came down slowly: "modify the model and engine download code so it goes as fast as possible". The pieces
# are written to the .part file in their order, so that the file on the disk is always a whole beginning of the download:
# stopped, it goes on from there as before, and the SHA-256 is counted in order as before. At most PIECES_AHEAD pieces are
# held in memory (96 MB). A server that does not give a piece downloads over one connection, as before.
CONNECTIONS = 4
PIECE = 16 << 20
PIECES_AHEAD = CONNECTIONS + 2
PARALLEL_FROM = 2 * PIECE
# How often one piece is tried again after a connection broke, before the download stops (what arrived is kept).
PIECE_TRIES = 3


class Cancelled(Exception):
	pass


def _isCertError(e):
	reason = getattr(e, "reason", e)
	return isinstance(reason, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(e)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
	def redirect_request(self, *args, **kwargs):
		return None


def _hostsFor(url, hops=5):
	"""The hosts a download passes through (GitHub redirects to a separate asset server).
	Uses an unverified connection only to read redirect locations; no data is trusted or kept."""
	hosts = []
	ctx = ssl._create_unverified_context()
	opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), _NoRedirect)
	for _ in range(hops):
		parts = urllib.parse.urlsplit(url)
		if parts.scheme != "https" or not parts.hostname:
			break
		if (parts.hostname, parts.port or 443) not in hosts:
			hosts.append((parts.hostname, parts.port or 443))
		try:
			req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Range": "bytes=0-0"})
			with opener.open(req, timeout=20):
				break
		except urllib.error.HTTPError as e:
			location = e.headers.get("Location")
			if e.code not in (301, 302, 303, 307, 308) or not location:
				break
			url = urllib.parse.urljoin(url, location)
		except Exception:
			break
	return hosts


class _CERT_ENHKEY_USAGE(ctypes.Structure):
	_fields_ = [("cUsageIdentifier", ctypes.c_ulong), ("rgpszUsageIdentifier", ctypes.c_void_p)]


class _CERT_USAGE_MATCH(ctypes.Structure):
	_fields_ = [("dwType", ctypes.c_ulong), ("Usage", _CERT_ENHKEY_USAGE)]


class _CERT_CHAIN_PARA(ctypes.Structure):
	_fields_ = [("cbSize", ctypes.c_ulong), ("RequestedUsage", _CERT_USAGE_MATCH)]


def _refreshWindowsRoots(url):
	"""Windows installs many root certificates only when something first asks for them, and
	Python can't trigger that. Asking Windows to build each server's certificate chain makes it
	fetch the missing root, after which normal (verified) connections work. NVDA does the same
	for its own update check."""
	if sys.platform != "win32":
		return False
	crypt32 = ctypes.windll.crypt32
	crypt32.CertCreateCertificateContext.restype = ctypes.c_void_p
	crypt32.CertCreateCertificateContext.argtypes = [ctypes.c_ulong, ctypes.c_char_p, ctypes.c_ulong]
	crypt32.CertGetCertificateChain.argtypes = [
		ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
		ctypes.POINTER(_CERT_CHAIN_PARA), ctypes.c_ulong, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
	crypt32.CertFreeCertificateChain.argtypes = [ctypes.c_void_p]
	crypt32.CertFreeCertificateContext.argtypes = [ctypes.c_void_p]
	ctx = ssl._create_unverified_context()
	refreshed = False
	for host, port in _hostsFor(url):
		try:
			with socket.create_connection((host, port), timeout=20) as raw:
				with ctx.wrap_socket(raw, server_hostname=host) as s:
					der = s.getpeercert(True)
		except OSError:
			continue
		cert = crypt32.CertCreateCertificateContext(1, der, len(der))  # X509_ASN_ENCODING
		if not cert:
			continue
		chain = ctypes.c_void_p()
		para = _CERT_CHAIN_PARA(cbSize=ctypes.sizeof(_CERT_CHAIN_PARA))
		if crypt32.CertGetCertificateChain(None, cert, None, None, ctypes.byref(para), 0, None, ctypes.byref(chain)):
			crypt32.CertFreeCertificateChain(chain)
			refreshed = True
		crypt32.CertFreeCertificateContext(cert)
	return refreshed


def _open(req, timeout):
	"""urlopen that, on a certificate error, gets Windows to install the missing root and retries once."""
	try:
		return urllib.request.urlopen(req, timeout=timeout)
	except (urllib.error.URLError, ssl.SSLError) as e:
		if not _isCertError(e):
			raise
		try:
			refreshed = _refreshWindowsRoots(req.full_url)
		except Exception:
			refreshed = False
		if not refreshed:
			raise
		# A new connection builds a fresh SSL context, which re-reads the Windows store.
		return urllib.request.urlopen(req, timeout=timeout)


def fetchJson(url, timeout=20, limit=None):
	"""Read a small JSON file from an address. limit: the most bytes it may have; a longer answer is refused."""
	req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
	with _open(req, timeout) as r:
		body = r.read() if limit is None else r.read(limit + 1)
	if limit is not None and len(body) > limit:
		raise ValueError("The answer is longer than it may be.")
	return json.loads(body.decode("utf-8"))


def fetchText(url, timeout=30, limit=None, hosts=None, agent=None, textOnly=False):
	"""Read a text from an address. limit: the most bytes it may have. hosts: the only servers the answer may
	come from, also after a redirect; anything else is refused. agent: what the request calls itself, where
	a server asks for more than a name. textOnly: refuse an answer that is not text, such as a picture or a
	program, before any of it is read."""
	req = urllib.request.Request(url, headers={"User-Agent": agent or USER_AGENT, "Cache-Control": "no-cache"})
	with _open(req, timeout) as r:
		host = urllib.parse.urlsplit(r.geturl()).hostname or ""
		if hosts is not None and host not in hosts:
			raise ValueError("The answer came from a place it may not come from.")
		kind = (r.headers.get("Content-Type") or "").lower()
		if textOnly and kind and not kind.startswith("text/") and not any(word in kind for word in ("html", "json", "xml")):
			raise ValueError("The answer is not text.")
		body = r.read() if limit is None else r.read(limit + 1)
	if limit is not None and len(body) > limit:
		raise ValueError("The answer is longer than it may be.")
	return body.decode("utf-8", "replace")


class _NoPieces(Exception):
	"""The server did not give the first piece as a piece: the download goes over one connection."""


def _hostOf(url):
	return urllib.parse.urlsplit(url).hostname or ""


def _piece(url, start, end, cancel, hosts):
	"""Bytes start to end (both counted) of url, as one Range request, and the address they came from after redirects.
	Raises _NoPieces where the server sends something else than that piece, ValueError where it comes from a server it
	may not come from, Cancelled, OSError."""
	req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Range": f"bytes={start}-{end}"})
	with _open(req, 60) as r:
		came = r.geturl()
		if hosts is not None and _hostOf(came) not in hosts:
			raise ValueError("The file came from a place it may not come from, so nothing was kept.")
		told = (r.headers.get("Content-Range") or "").replace("bytes ", "").split("/")[0]
		if r.status != 206 or told.split("-")[0].strip() != str(start):
			raise _NoPieces()
		chunks, want = [], end - start + 1
		while want > 0:
			if cancel is not None and cancel.is_set():
				raise Cancelled()
			block = r.read(min(_BLOCK, want))
			if not block:
				break
			chunks.append(block)
			want -= len(block)
	if want:
		raise OSError(f"A piece of the download came incomplete: {want} bytes missing.")
	return b"".join(chunks), came


def _inPieces(url, part, done, size, digest, onProgress, cancel, hosts):
	"""Download bytes done to size of url over CONNECTIONS connections, PIECE bytes at a time, writing each piece to the
	file part in its order and counting it into digest. Returns how many bytes the file then holds. The file is opened only
	once the first piece came from a server it may come from. Raises _NoPieces before anything was written where the
	server gives no pieces; Cancelled, OSError or ValueError otherwise, with what was written kept."""
	stop = threading.Event()
	starts = list(range(done, size, PIECE))
	first, place = _piece(url, starts[0], min(starts[0] + PIECE, size) - 1, cancel, hosts)
	got = {0: first}
	state = {"next": 1, "place": place, "error": None}
	lock = threading.Condition()
	room = threading.Semaphore(PIECES_AHEAD - 1)

	def stopping():
		return stop.is_set() or (cancel is not None and cancel.is_set())

	def work():
		while True:
			while not room.acquire(timeout=0.25):
				if stopping():
					return
			with lock:
				index = state["next"]
				if index >= len(starts) or state["error"] is not None:
					room.release()
					return
				state["next"] += 1
				at = state["place"]
			start = starts[index]
			end = min(start + PIECE, size) - 1
			for attempt in range(PIECE_TRIES + 1):
				if stopping():
					return
				try:
					data, _came = _piece(at, start, end, cancel, hosts)
					break
				except Cancelled:
					return
				except ValueError as e:
					with lock:
						state["error"] = e
						lock.notify_all()
					return
				except Exception as e:  # a broken connection, a piece cut short (http.client's own errors too)
					# A signed address of a content server may have run out: ask the first address again.
					if attempt == PIECE_TRIES:
						with lock:
							state["error"] = e if isinstance(e, OSError) else OSError(
								f"The server stopped giving pieces of the file: {e or type(e).__name__}")
							lock.notify_all()
						return
					try:
						_unused, at = _piece(url, start, start, cancel, hosts)
						with lock:
							state["place"] = at
					except (ValueError, Cancelled):
						return
					except Exception:
						pass
					if cancel is not None:
						cancel.wait(1)
			with lock:
				got[index] = data
				lock.notify_all()

	workers = [threading.Thread(target=work, name="visionClaw-download", daemon=True) for _ in range(CONNECTIONS)]
	for worker in workers:
		worker.start()
	total = size
	f = None
	try:
		f = open(part, "ab" if done else "wb")
		for index in range(len(starts)):
			with lock:
				while index not in got:
					if state["error"] is not None:
						raise state["error"]
					if cancel is not None and cancel.is_set():
						raise Cancelled()
					lock.wait(0.25)
				data = got.pop(index)
			f.write(data)
			digest.update(data)
			done += len(data)
			if index:
				room.release()
			if onProgress is not None:
				onProgress(done, total)
	finally:
		stop.set()
		if f is not None:
			f.close()
	return done


def download(url, dest, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
	"""Download url to dest, resuming from dest + '.part' if a previous attempt was interrupted.
	Calls onProgress(doneBytes, totalBytes). hosts: the only servers the file may come from, also after a redirect;
	anything else is refused before any of it is written. Raises Cancelled, OSError, or ValueError if the file is
	corrupt or comes from a server it may not come from."""
	part = dest + ".part"
	digest = hashlib.sha256()
	done = 0
	if os.path.isfile(part):
		# Re-hash what we already have so the final checksum covers the whole file.
		with open(part, "rb") as f:
			for block in iter(lambda: f.read(_BLOCK), b""):
				digest.update(block)
				done += len(block)
		if size and done > size:
			os.remove(part)
			digest, done = hashlib.sha256(), 0
	if size and size - done >= PARALLEL_FROM:
		try:
			done = _inPieces(url, part, done, size, digest, onProgress, cancel, hosts)
		except _NoPieces:
			pass
	headers = {"User-Agent": USER_AGENT}
	if done:
		headers["Range"] = f"bytes={done}-"
	if not (size and done == size):
		with _open(urllib.request.Request(url, headers=headers), 60) as r:
			if hosts is not None and (urllib.parse.urlsplit(r.geturl()).hostname or "") not in hosts:
				raise ValueError("The file came from a place it may not come from, so nothing was kept.")
			if done and r.status != 206:
				# Server ignored the range request; start again.
				digest, done = hashlib.sha256(), 0
				mode = "wb"
			else:
				mode = "ab" if done else "wb"
			total = size or (done + int(r.headers.get("Content-Length") or 0)) or None
			with open(part, mode) as f:
				while True:
					if cancel is not None and cancel.is_set():
						raise Cancelled()
					block = r.read(_BLOCK)
					if not block:
						break
					f.write(block)
					digest.update(block)
					done += len(block)
					if onProgress is not None:
						onProgress(done, total)
	if size and done != size:
		raise OSError(f"Download incomplete: got {done} of {size} bytes.")
	if sha256 and digest.hexdigest().lower() != sha256.lower():
		os.remove(part)
		raise ValueError("The downloaded file is damaged. Please try again.")
	os.replace(part, dest)
	return dest
