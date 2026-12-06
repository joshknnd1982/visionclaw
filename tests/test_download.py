# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Downloads over several connections at once (the owner, 2026-12-06: "modify the model and engine download code so it
goes as fast as possible"): a large file comes in pieces over net.CONNECTIONS connections, written in order, so that the
unfinished file is always a whole beginning of it; it goes on after a stop, keeps its SHA-256 check and the servers it may
come from, asks a content server's signed address again when it runs out, and goes over one connection where the server
gives no pieces. Against a local server (tests/rangeserver.py); nothing goes online."""
import hashlib
import os
import tempfile
import threading

import harness  # noqa: F401
import rangeserver
from visionClaw import net

# Small pieces, so that a file of a few megabytes is many pieces.
net.PIECE = 128 * 1024
net.PARALLEL_FROM = 2 * net.PIECE
served = tempfile.mkdtemp()
data = os.urandom(3 * 2 ** 20 + 12345)
with open(os.path.join(served, "model.gguf"), "wb") as f:
	f.write(data)
small = os.urandom(net.PARALLEL_FROM - 1)
with open(os.path.join(served, "small.gguf"), "wb") as f:
	f.write(small)
sha, smallSha = hashlib.sha256(data).hexdigest(), hashlib.sha256(small).hexdigest()
pieces = -(-len(data) // net.PIECE)


def fresh():
	return os.path.join(tempfile.mkdtemp(), "model.gguf")


def starts(server):
	return [int(r.split("=")[1].split("-")[0]) for path, r in server.stats["requests"] if r and not path.startswith("/r/")]


# Over several connections at once, through a redirect to a signed address, as from Hugging Face. On the code before,
# everything came over one connection.
base, server = rangeserver.serve(served, delay=0.02)
dest, progress = fresh(), []
net.download(f"{base}/r/model.gguf", dest, len(data), sha, lambda done, total: progress.append((done, total)))
assert open(dest, "rb").read() == data and not os.path.exists(dest + ".part")
assert server.stats["most"] >= 2, server.stats["most"]
assert len(starts(server)) >= pieces and sorted(set(starts(server))) == list(range(0, len(data), net.PIECE)), starts(server)
assert progress[-1] == (len(data), len(data)) and all(a[0] < b[0] for a, b in zip(progress, progress[1:])), progress
# A small file comes over one connection, as before.
server.stats["requests"].clear()
smallDest = os.path.join(tempfile.mkdtemp(), "small.gguf")
net.download(f"{base}/small.gguf", smallDest, len(small), smallSha)
assert open(smallDest, "rb").read() == small and len(server.stats["requests"]) == 1
# What arrived before is kept, and the download goes on from there: nothing before it is asked again.
dest = fresh()
with open(dest + ".part", "wb") as f:
	f.write(data[:300000])
server.stats["requests"].clear()
net.download(f"{base}/r/model.gguf", dest, len(data), sha)
assert open(dest, "rb").read() == data and min(starts(server)) == 300000, starts(server)
# Stopped in the middle: the unfinished file is a whole beginning of the download, and it goes on from there.
dest, stop = fresh(), threading.Event()


def stopSoon(done, total):
	if done >= 4 * net.PIECE:
		stop.set()


try:
	net.download(f"{base}/r/model.gguf", dest, len(data), sha, stopSoon, stop)
	raise AssertionError("a stopped download should have stopped")
except net.Cancelled:
	pass
kept = open(dest + ".part", "rb").read()
assert 4 * net.PIECE <= len(kept) < len(data) and data.startswith(kept), len(kept)
net.download(f"{base}/r/model.gguf", dest, len(data), sha)
assert open(dest, "rb").read() == data
# A damaged file is refused and not kept.
dest = fresh()
try:
	net.download(f"{base}/r/model.gguf", dest, len(data), "0" * 64)
	raise AssertionError("a damaged download should have been refused")
except ValueError:
	pass
assert not os.path.exists(dest) and not os.path.exists(dest + ".part")
server.shutdown()

# A server that gives no pieces: the whole file over one connection, as before.
base, server = rangeserver.serve(served, ranges=False)
dest = fresh()
net.download(f"{base}/model.gguf", dest, len(data), sha)
assert open(dest, "rb").read() == data
server.shutdown()

# A signed address that runs out: the first address is asked again for a new one, and the download goes on.
base, server = rangeserver.serve(served, expireAfter=12)
dest = fresh()
net.download(f"{base}/r/model.gguf", dest, len(data), sha)
assert open(dest, "rb").read() == data
assert sum(1 for path, _r in server.stats["requests"] if path.startswith("/r/")) >= 2
server.shutdown()

# A redirect to a server the file may not come from is refused before anything is written.
base, server = rangeserver.serve(served, redirectHost="localhost")
dest = fresh()
try:
	net.download(f"{base}/r/model.gguf", dest, len(data), sha, hosts={"127.0.0.1"})
	raise AssertionError("a file from another server should have been refused")
except ValueError:
	pass
assert not os.path.exists(dest) and not os.path.exists(dest + ".part")
server.shutdown()

# A connection that breaks is tried again; a server that keeps failing stops the download with what arrived kept.
base, server = rangeserver.serve(served)
broken = {"left": 3}
realPiece = net._piece


def flaky(url, start, end, cancel, hosts):
	if start and broken["left"]:
		broken["left"] -= 1
		raise OSError("the connection broke")
	return realPiece(url, start, end, cancel, hosts)


net._piece = flaky
dest = fresh()
net.download(f"{base}/model.gguf", dest, len(data), sha)
assert open(dest, "rb").read() == data and broken["left"] == 0


def dead(url, start, end, cancel, hosts):
	if start >= 2 * net.PIECE:
		raise OSError("the server is gone")
	return realPiece(url, start, end, cancel, hosts)


net._piece = dead
dest = fresh()
try:
	net.download(f"{base}/model.gguf", dest, len(data), sha, cancel=threading.Event())
	raise AssertionError("a download from a server that is gone should have stopped")
except OSError:
	pass
kept = open(dest + ".part", "rb").read()
assert data.startswith(kept) and len(kept) == 2 * net.PIECE, len(kept)
net._piece = realPiece
server.shutdown()
print("OK")
