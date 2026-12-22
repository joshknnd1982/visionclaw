# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Measures the Janas-LLM engine (docs/PLAN-janas-lookatmyquant.md, phase J0) from a terminal, outside NVDA, next to
llama.cpp started the way VisionClaw starts it. Nothing of Janas is in the add-on; this script downloads nothing,
changes nothing in the add-on and is not part of run_all.py. Only with the owner's yes, and never while another session
measures on the graphics card.

  python -u tests/live_janas.py time  JANASDIR MODELFILE LABEL [--only WHAT,WHAT] [janas-server options ...]
  python -u tests/live_janas.py llama MODELSFOLDER MODELID LABEL [BACKEND]
  python -u tests/live_janas.py check JANASDIR MODELFILE LABEL [janas-server options ...]
  python -u tests/live_janas.py calibrate JANASDIR MODELFILE LABEL [janas-server options ...]
  python -u tests/live_janas.py run   JANASDIR MODELFILE SCRIPT [arguments of the script ...]

time    starts janas-server and times it: ready, warm, a small form, a request of about 2,235 pieces, a long answer,
        each three times, with the memory and the graphics memory it took.
llama   the same for llama.cpp, through claw/runtime.py, so with VisionClaw's own options.
check   what VisionClaw needs of an engine: its forms, a seed, the setting against repeating, thinking, a request that
        is stopped, nothing sent over the network, nothing of a request written to the disk.
calibrate   has the engine measure once how this model runs fastest here, and says how long that took. The choices are
        kept in JANASDIR/kept and used by every later start.
run     runs another live script (tests/eval_all.py's sets, for example) with Janas in place of llama.cpp.

JANASDIR holds janas-server.exe and gets a folder "kept" for everything the engine writes. A --cache is always given:
without one Janas takes all the memory that is free. VC_JANAS_CACHE says how many GiB (16 where it is not set).
VC_JANAS_BALLAST=GB locks so much memory away while the timing runs, so that both engines have what a smaller computer
has left; it lets go by itself after BALLAST_SECONDS. VC_JANAS_TIMES says how often each request is asked (3).
VC_JANAS_NVDA=1 runs a stand-in for NVDA beside the timing: a process of normal priority whose short bursts of work are
timed. The results are printed, and written to JANASDIR/results as JSON.
"""
import csv
import ctypes
import http.client
import io
import json
import os
import runpy
import secrets
import statistics
import subprocess
import sys
import threading
import time
from ctypes import wintypes

import harness
from visionClaw import engine as engineModule
from visionClaw.claw import runtime
from visionClaw.claw.catalog import CODER, VISION

BELOW_NORMAL = 0x00004000
NO_WINDOW = 0x08000000
CONTEXT = 8192
PIECES = 2235
# What must be in every start (rules 3 to 6 of the plan): nothing online, nothing of a request on the disk.
ALWAYS = ("--no-web", "--no-mcp", "--no-store", "--keep-disk", "0", "--keep-disk-day", "0", "--parallel", "1")
# A word no file of the engine may hold afterwards: it is in every request.
MARK = "zanzibarquokka"


# --- The computer ---

class _Memory(ctypes.Structure):
	_fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
		(name, ctypes.c_ulonglong) for name in ("total", "avail", "totalPage", "availPage", "totalVirtual", "availVirtual",
			"availExtended")]


class _Process(ctypes.Structure):
	# PROCESS_MEMORY_COUNTERS_EX (psapi.h).
	_fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(name, ctypes.c_size_t) for name in (
		"peakWorkingSet", "workingSet", "peakPaged", "paged", "peakNonPaged", "nonPaged", "pagefile", "peakPagefile",
		"private")]


def freeGb():
	status = _Memory()
	status.dwLength = ctypes.sizeof(status)
	ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
	return status.avail / 2 ** 30


def processGb(handle):
	"""(working set, private bytes) of a process of this script's, in GB."""
	found = _Process()
	found.cb = ctypes.sizeof(found)
	call = ctypes.windll.psapi.GetProcessMemoryInfo
	call.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Process), wintypes.DWORD]
	if not call(int(handle), ctypes.byref(found), found.cb):
		return 0.0, 0.0
	return found.workingSet / 2 ** 30, found.private / 2 ** 30


# Memory taken and locked, so that Windows cannot use it for the engines or the files they read. It ends by itself.
BALLAST_SECONDS = 1500
_BALLAST = """
import ctypes, sys, time
from ctypes import wintypes
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.VirtualAlloc.restype = ctypes.c_void_p
k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
k.VirtualLock.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
k.GetCurrentProcess.restype = wintypes.HANDLE
k.SetProcessWorkingSetSize.argtypes = [wintypes.HANDLE, ctypes.c_size_t, ctypes.c_size_t]
size = int(float(sys.argv[1]) * 2 ** 30)
k.SetProcessWorkingSetSize(k.GetCurrentProcess(), size + 2 ** 28, size + 2 ** 29)
held, step = 0, 2 ** 28
while held < size:
	at = k.VirtualAlloc(None, step, 0x3000, 4)
	if not at or not k.VirtualLock(at, step):
		break
	held += step
print(round(held / 2 ** 30, 2), flush=True)
time.sleep(float(sys.argv[2]))
"""


def ballast():
	"""The process that holds the memory of VC_JANAS_BALLAST, or None."""
	size = float(os.environ.get("VC_JANAS_BALLAST") or 0)
	if not size:
		return None
	proc = subprocess.Popen([sys.executable, "-I", "-c", _BALLAST, str(size), str(BALLAST_SECONDS)],
		stdout=subprocess.PIPE, text=True, creationflags=NO_WINDOW)
	print(f"memory locked away: {proc.stdout.readline().strip()} GB of {size}; free now {freeGb():.1f} GB", flush=True)
	return proc


def busySeconds(handle=None):
	"""Seconds of processor time used so far: by one process, or by the whole computer (its idle time taken off)."""
	times = [wintypes.FILETIME() for _ in range(4)]
	kernel = ctypes.windll.kernel32
	if handle is None:
		kernel.GetSystemTimes(*(ctypes.byref(t) for t in times[:3]))
	else:
		kernel.GetProcessTimes(wintypes.HANDLE(int(handle)), *(ctypes.byref(t) for t in times))
	idle, system, user = [((t.dwHighDateTime << 32) + t.dwLowDateTime) / 1e7 for t in (times[:3] if handle is None else (times[0], times[2], times[3]))]
	return system + user - idle if handle is None else system + user


def cardMb():
	try:
		out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
			capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW).stdout
		return int(out.split()[0])
	except (OSError, ValueError, IndexError, subprocess.SubprocessError):
		return 0


def othersRunning():
	"""Engines of anybody's that are running: a run beside one is not clean."""
	out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=60,
		creationflags=NO_WINDOW).stdout
	names = ("vcengine.exe", "janas-server.exe", "llama-server.exe", "magnitude-inference.exe")
	return sorted((row[0], int(row[1])) for row in csv.reader(io.StringIO(out)) if len(row) > 1 and row[0].lower() in names)


class Watch:
	"""Watches one process while it works: its memory, the least memory that was free, and every connection of its that
	goes to another address than this computer's own. Looks twice a second, so a connection shorter than that can be
	missed; what is found is certain, what is not found is only not seen."""

	def __init__(self, proc):
		self.proc, self.peak, self.private, self.least, self.card = proc, 0.0, 0.0, freeGb(), 0
		self.outside, self.looks, self.priorities = set(), 0, set()
		# How many processors other programs kept busy, look by look: a run beside another session's tests is seen here.
		self.others, self._last = [], (time.monotonic(), busySeconds(), busySeconds(proc._handle))
		self._stop = threading.Event()
		self._thread = threading.Thread(target=self._run, daemon=True)
		self._thread.start()

	def _run(self):
		pid = str(self.proc.pid)
		while not self._stop.wait(0.5):
			work, private = processGb(self.proc._handle)
			self.peak, self.private = max(self.peak, work), max(self.private, private)
			self.least = min(self.least, freeGb())
			now = (time.monotonic(), busySeconds(), busySeconds(self.proc._handle))
			self.others.append(max(0.0, (now[1] - self._last[1] - now[2] + self._last[2]) / max(0.05, now[0] - self._last[0])))
			self._last = now
			self.looks += 1
			# 0x4000 is below normal, 0x20 normal: an engine can raise its own.
			self.priorities.add(hex(ctypes.windll.kernel32.GetPriorityClass(wintypes.HANDLE(int(self.proc._handle)))))
			if self.looks % 6 == 1:
				self.card = max(self.card, cardMb())
			try:
				out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20,
					creationflags=NO_WINDOW).stdout
			except (OSError, subprocess.SubprocessError):
				continue
			for line in out.splitlines():
				parts = line.split()
				if len(parts) < 4 or parts[-1] != pid:
					continue
				local, remote = parts[1], parts[2]
				if not remote.startswith(("127.0.0.1:", "0.0.0.0:", "[::1]:", "[::]:", "*:")) or not local.startswith(
						("127.0.0.1:", "[::1]:")):
					self.outside.add(" ".join(parts[:4]))

	def stop(self):
		self._stop.set()
		self._thread.join(30)
		return {"workingSetGb": round(self.peak, 2), "privateGb": round(self.private, 2),
			"leastFreeGb": round(self.least, 2), "cardMb": self.card, "outside": sorted(self.outside), "looks": self.looks,
			"priorities": sorted(self.priorities), "othersBusy": [round(statistics.mean(self.others or [0]), 1),
				round(sorted(self.others or [0])[int(len(self.others) * .95)] if self.others else 0, 1)]}


# The stand-in for NVDA: a short burst of work every 20 thousandths of a second, each timed from when it was due.
_BURSTS = """
import sys, time
late, took = [], []
end = time.perf_counter() + float(sys.argv[1])
while time.perf_counter() < end:
	due = time.perf_counter() + 0.02
	time.sleep(0.02)
	begun = time.perf_counter()
	total = 0
	for i in range(12000):
		total += i * i % 7
	done = time.perf_counter()
	late.append((begun - due) * 1000)
	took.append((done - begun) * 1000)
def say(name, found):
	found.sort()
	print(name, round(found[len(found) // 2], 2), round(found[int(len(found) * .99)], 2), round(found[-1], 2))
say("late", late)
say("took", took)
"""


def bursts(seconds):
	return subprocess.Popen([sys.executable, "-I", "-c", _BURSTS, str(seconds)], stdout=subprocess.PIPE, text=True,
		creationflags=NO_WINDOW)


# --- Asking ---

def ask(port, key, messages, maxTokens, extra=None, stopAfter=None):
	"""One streamed request, as engine.Engine.chat sends it. stopAfter closes the connection after so many pieces."""
	body = {"messages": messages, "max_tokens": maxTokens, "temperature": 0, "stream": True, "cache_prompt": False,
		"chat_template_kwargs": {"enable_thinking": False}, "stream_options": {"include_usage": True}}
	body.update(extra or {})
	conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1800)
	headers = {"Content-Type": "application/json"}
	if key:
		headers["Authorization"] = "Bearer " + key
	start = time.monotonic()
	found = {"text": "", "thoughts": "", "first": None, "finish": None, "usage": {}, "timings": {}, "pieces": 0}
	try:
		conn.request("POST", "/v1/chat/completions", body=json.dumps(body).encode("utf-8"), headers=headers)
		answer = conn.getresponse()
		found["status"] = answer.status
		if answer.status != 200:
			found["error"] = answer.read()[:600].decode("utf-8", "replace")
			return found
		for raw in answer:
			line = raw.decode("utf-8", "replace").strip()
			if not line.startswith("data:") or line.endswith("[DONE]"):
				continue
			message = json.loads(line[5:])
			if "error" in message:
				found["error"] = json.dumps(message["error"])[:600]
				break
			found["usage"] = message.get("usage") or found["usage"]
			found["timings"] = message.get("timings") or found["timings"]
			for choice in message.get("choices") or ():
				delta = choice.get("delta") or {}
				text, thought = delta.get("content") or "", delta.get("reasoning_content") or ""
				if (text or thought) and found["first"] is None:
					found["first"] = time.monotonic() - start
				found["text"] += text
				found["thoughts"] += thought
				found["pieces"] += bool(text or thought)
				found["finish"] = choice.get("finish_reason") or found["finish"]
			if stopAfter and found["pieces"] >= stopAfter:
				break
	finally:
		conn.close()
		found["seconds"] = time.monotonic() - start
	return found


def longText(chars):
	"""Plain text out of VisionClaw's own notes on Windows' keys, the same every time."""
	path = os.path.join(harness.PLUGIN_DIR, "claw", "knowledge", "windows-keyboard.md")
	with open(path, encoding="utf-8") as f:
		text = f.read()
	return text[:chars]


FORM = {"response_format": {"type": "json_schema", "json_schema": {"name": "form", "strict": True, "schema": {
	"type": "object", "additionalProperties": False, "required": ["job"],
	"properties": {"job": {"type": "string", "enum": [
		"change_setting", "run_command", "look_up", "describe", "click_item", "open_thing", "read_place", "about_focus",
		"write_addon", "explain_keys", "scroll_view", "version_info"]}}}}}}


def asks(chars, turn):
	"""What is timed. turn is in the first words of every request, so that no engine can reuse the one before."""
	first = f"Request {turn}, {MARK}. "
	return {
		"form": ([{"role": "system", "content": first + "Choose the job that does what the user asked."},
			{"role": "user", "content": "The user asked: make NVDA speak a little faster."}], 40, FORM),
		"long request": ([{"role": "system", "content": first + "Answer the question from these notes only.\n\n" + longText(chars)},
			{"role": "user", "content": "Which keys copy and paste? Answer in one sentence."}], 60, {}),
		"long answer": ([{"role": "system", "content": first + "You answer a blind person who uses NVDA, in plain sentences."},
			{"role": "user", "content": "Explain step by step how to read a long web page with NVDA's browse mode: headings, "
				"landmarks, links, lists and tables, and how to get into a field to type."}], 300, {}),
	}


def figures(found):
	"""Pieces read and written, and how fast: the engine's own seconds where it gives them, else this script's clock."""
	usage, own = found["usage"], found["usage"].get("janas") or {}
	timings = found["timings"]
	read, wrote = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
	writing = max(1e-6, found["seconds"] - (found["first"] or 0))
	return {"read": read, "wrote": wrote, "first": round(found["first"] or 0, 2), "seconds": round(found["seconds"], 2),
		"readPerSecond": round(timings.get("prompt_per_second") or read / max(1e-6, found["first"] or 1e9), 1),
		"wrotePerSecond": round(timings.get("predicted_per_second") or max(0, wrote - 1) / writing, 1),
		"cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"), "own": own}


def timing(port, key, only=(), times=None):
	"""Every request times times (VC_JANAS_TIMES, 3). The long request is first made about PIECES long, by what the engine counts."""
	times = times or int(os.environ.get("VC_JANAS_TIMES", "3"))
	chars = 8000
	for _attempt in range(3):
		messages = asks(chars, f"size {_attempt}")["long request"][0]
		count = ask(port, key, messages, 1)["usage"].get("prompt_tokens") or PIECES
		if abs(count - PIECES) < 40:
			break
		chars = int(chars * PIECES / count)
	rows = []
	for what in ("form", "long request", "long answer"):
		if only and what not in only:
			continue
		for turn in range(times):
			messages, most, extra = asks(chars, f"{what} {turn}")[what]
			found = ask(port, key, messages, most, extra)
			if found.get("error"):
				print(f"  {what}: ERROR {found['error']}", flush=True)
				rows.append({"what": what, "error": found["error"]})
				break
			row = dict(figures(found), what=what, text=found["text"])
			rows.append(row)
			print(f"  {what}: read {row['read']} (kept {row['cached']}) at {row['readPerSecond']}/s, first word {row['first']} s, "
				f"wrote {row['wrote']} at {row['wrotePerSecond']}/s, {row['seconds']} s; {row['own']}", flush=True)
			print("     ", " ".join(found["text"].split())[:160], flush=True)
	return rows


def summary(label, rows):
	for what in ("form", "long request", "long answer"):
		found = [r for r in rows if r["what"] == what and "error" not in r]
		if found:
			mid = {k: statistics.median(r[k] for r in found) for k in ("readPerSecond", "first", "wrotePerSecond", "seconds")}
			print(f"RESULT {label}: {what}: read {mid['readPerSecond']:.0f}/s, first word {mid['first']:.1f} s, wrote "
				f"{mid['wrotePerSecond']:.1f}/s, {mid['seconds']:.1f} s", flush=True)


# --- Janas ---

class Janas:
	"""One janas-server, in a job object that ends it with this script, below normal priority, its files in one folder."""

	def __init__(self, folder, model, options=(), key=None, context=CONTEXT):
		self.folder, self.kept, self.key = folder, os.path.join(folder, "kept"), key
		os.makedirs(self.kept, exist_ok=True)
		self.port = engineModule._freePort()
		options = list(options)
		if "--cache" not in options:
			options += ["--cache", os.environ.get("VC_JANAS_CACHE", "16")]
		if "--ctx" not in options:
			options += ["--ctx", str(context)]
		self.args = [os.path.join(folder, "janas-server.exe"), model, "--host", "127.0.0.1", "--port", str(self.port),
			"--cache-dir", os.path.join(self.kept, "cache"), *ALWAYS, *options]
		env = dict(os.environ, JANAS_CACHE_DIR=os.path.join(self.kept, "cache"), JANAS_MODELS=os.path.join(self.kept, "models"),
			XDG_DATA_HOME=os.path.join(self.kept, "data"), XDG_CACHE_HOME=os.path.join(self.kept, "xcache"),
			XDG_CONFIG_HOME=os.path.join(self.kept, "config"))
		if key:
			env["JANAS_API_KEY"] = key
		self.logPath = os.path.join(folder, f"log-{time.strftime('%H%M%S')}.txt")
		self.started = time.monotonic()
		with open(self.logPath, "w", encoding="utf-8") as out:
			self.proc = subprocess.Popen(self.args, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
				creationflags=NO_WINDOW | BELOW_NORMAL)
		self._job, self._k32 = engineModule._createKillOnCloseJob()
		self._k32.AssignProcessToJobObject(self._job, int(self.proc._handle))

	def health(self):
		try:
			conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
			conn.request("GET", "/health")
			return json.loads(conn.getresponse().read())
		except (OSError, ValueError, http.client.HTTPException):
			return {}
		finally:
			conn.close()

	def calibration(self, method="GET"):
		conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
		try:
			conn.request(method, "/janas/calibration", headers={"Authorization": "Bearer " + (self.key or "")})
			return json.loads(conn.getresponse().read())
		except (OSError, ValueError, http.client.HTTPException) as e:
			return {"error": str(e)}
		finally:
			conn.close()

	def wait(self, states=("ready", "warming"), limit=1200):
		"""Seconds from the start until the engine is in one of these states. Its filling of the cache can stop before the
		end and stay "warming" for good (seen on 2026-12-21 at 6,203 of 6,495 experts, with nothing being read): a filling
		that has not moved for 10 seconds counts as done."""
		done, moved = None, time.monotonic()
		while time.monotonic() - self.started < limit:
			if self.proc.poll() is not None:
				raise SystemExit(f"janas-server ended with {self.proc.returncode}:\n{self.log()[-3000:]}")
			health = self.health()
			if health.get("state") in states:
				return time.monotonic() - self.started
			if health.get("state") == "warming":
				if health.get("preload") != done:
					done, moved = health.get("preload"), time.monotonic()
				elif time.monotonic() - moved > 10:
					print(f"  the filling of its cache stopped at {done}", flush=True)
					return moved - self.started
			time.sleep(0.25)
		raise SystemExit("janas-server did not get ready:\n" + self.log()[-3000:])

	def log(self):
		with open(self.logPath, encoding="utf-8", errors="replace") as f:
			return f.read()

	def stop(self):
		self.proc.kill()
		self.proc.wait(20)


def keep(folder, label, data):
	out = os.path.join(folder, "results")
	os.makedirs(out, exist_ok=True)
	with open(os.path.join(out, label + ".json"), "w", encoding="utf-8") as f:
		json.dump(data, f, indent=1)


def timeJanas(folder, model, label, options):
	only = ()
	if "--only" in options:
		at = options.index("--only")
		only = tuple(options[at + 1].split(","))
		options = options[:at] + options[at + 2:]
	print(f"=== {label}: {os.path.basename(model)} {options}; free {freeGb():.1f} GB; card {cardMb()} MB", flush=True)
	before = othersRunning()
	if before:
		print("NOT CLEAN: other engines are running:", before, flush=True)
	weight = ballast()
	server = Janas(folder, model, options, secrets.token_hex(16))
	watch = Watch(server.proc)
	beside = None
	try:
		ready = server.wait()
		messages, most, extra = asks(10, "at once")["form"]
		early = figures(ask(server.port, server.key, messages, most, extra))
		warm = server.wait(("ready",))
		print(f"ready after {ready:.1f} s, a form right then took {early['seconds']} s, cache filled after {warm:.1f} s", flush=True)
		beside = bursts(45) if os.environ.get("VC_JANAS_NVDA") else None
		rows = timing(server.port, server.key, only)
	finally:
		seen = watch.stop()
		server.stop()
		if weight:
			weight.kill()
	print(server.log()[-1800:])
	summary(label, rows)
	print(f"RESULT {label}: {seen}", flush=True)
	nvda = beside.communicate()[0].split("\n") if beside else None
	if nvda:
		print(f"RESULT {label}: the stand-in for NVDA (middle, 99 of 100, worst, in ms): {nvda}", flush=True)
	keep(folder, label, {"model": os.path.basename(model), "args": server.args[2:], "ready": ready, "warm": warm, "early": early,
		"rows": rows, "seen": seen, "nvda": nvda, "clean": not before})


def calibrate(folder, model, label, options, limit=5400):
	print(f"=== calibrate {label}: {os.path.basename(model)} {options}; free {freeGb():.1f} GB", flush=True)
	server = Janas(folder, model, options, secrets.token_hex(16))
	watch = Watch(server.proc)
	state = {}
	try:
		server.wait(("ready",))
		beside = bursts(120) if os.environ.get("VC_JANAS_NVDA") else None
		began = time.monotonic()
		print("asked for:", server.calibration("POST"), flush=True)
		said = None
		while time.monotonic() - began < limit:
			time.sleep(5)
			state = server.calibration()
			if state.get("fraction") != said:
				said = state.get("fraction")
				print(f"  {time.monotonic() - began:.0f} s: {json.dumps(state)[:400]}", flush=True)
			if "running" in state and not state["running"] and time.monotonic() - began > 15:
				break
		took = time.monotonic() - began
		print(f"RESULT calibrate {label}: {took:.0f} s; {json.dumps(state)}", flush=True)
	finally:
		seen = watch.stop()
		server.stop()
	print(f"RESULT calibrate {label}: {seen}", flush=True)
	nvda = beside.communicate()[0].split("\n") if beside else None
	print(f"RESULT calibrate {label}: the stand-in for NVDA: {nvda}\n{server.log()[-2500:]}", flush=True)
	keep(folder, "calibrate-" + label, {"seconds": took, "state": state, "seen": seen, "nvda": nvda})


def timeLlama(folder, ident, label, choice):
	from live_orchestrator import OneModelCatalog
	cat = OneModelCatalog(folder, None)
	entry = cat.get(ident)
	if entry is None or not cat.isInstalled(entry):
		raise SystemExit(f"{ident} is not on this computer")
	role = entry["role"]
	chosen = {"backend": choice, "visionModel": ident if role == VISION else "", "coderModel": ident if role == CODER else ""}
	print(f"=== {label}: llama.cpp, {ident}, {choice}; free {freeGb():.1f} GB; card {cardMb()} MB", flush=True)
	before = othersRunning()
	if before:
		print("NOT CLEAN: other engines are running:", before, flush=True)
	weight = ballast()
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	start = time.monotonic()
	engine = rt.ensure(role, CONTEXT)
	ready = time.monotonic() - start
	watch = Watch(engine._proc)
	print(f"ready after {ready:.1f} s. {rt.whereText()}", flush=True)
	beside = bursts(45) if os.environ.get("VC_JANAS_NVDA") else None
	try:
		rows = timing(engine._port, None)
	finally:
		seen = watch.stop()
		rt.stop()
		if weight:
			weight.kill()
	summary(label, rows)
	print(f"RESULT {label}: {seen}", flush=True)
	nvda = beside.communicate()[0].split("\n") if beside else None
	if nvda:
		print(f"RESULT {label}: the stand-in for NVDA (middle, 99 of 100, worst, in ms): {nvda}", flush=True)
	out = os.environ.get("VC_JANAS_OUT")
	if out:
		keep(out, label, {"model": ident, "ready": ready, "rows": rows, "seen": seen, "nvda": nvda, "clean": not before})


# --- What VisionClaw needs of an engine ---

def fits(value, schema):
	"""Whether a value fits a schema, for the few words of JSON Schema VisionClaw's forms use."""
	for word in ("anyOf", "oneOf"):
		if word in schema:
			return any(fits(value, one) for one in schema[word])
	if "const" in schema:
		return value == schema["const"]
	if "enum" in schema:
		return value in schema["enum"]
	kind = schema.get("type")
	if isinstance(kind, list):
		return any(fits(value, dict(schema, type=one)) for one in kind)
	if kind == "object" or "properties" in schema:
		return (isinstance(value, dict) and all(name in value for name in schema.get("required", ()))
			and all(name in schema.get("properties", {}) and fits(one, schema["properties"][name]) for name, one in value.items()))
	if kind == "array":
		return (isinstance(value, list) and len(value) >= schema.get("minItems", 0) and len(value) <= schema.get("maxItems", 10 ** 6)
			and all(fits(one, schema.get("items", {})) for one in value))
	if kind == "string":
		return isinstance(value, str) and schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 10 ** 6)
	if kind == "integer":
		return isinstance(value, int) and not isinstance(value, bool) and (
			schema.get("minimum", value) <= value <= schema.get("maximum", value))
	if kind == "number":
		return isinstance(value, (int, float)) and not isinstance(value, bool)
	if kind == "boolean":
		return isinstance(value, bool)
	return kind is None or (kind == "null" and value is None)


def forms():
	"""(name, schema) for every form there is: each tool's of the live test's stand-ins, the forms the add-on's modules
	hold as constants, and the shapes of tests/live_schema.py."""
	import importlib
	import pkgutil
	import live_orchestrator as live
	import live_schema
	registry = live.makeRegistry(None, {})
	found = [("tool " + name, tool.schema()) for name, tool in sorted(registry._tools.items())]
	from visionClaw import claw
	for info in pkgutil.iter_modules(claw.__path__):
		module = importlib.import_module("visionClaw.claw." + info.name)
		for name, value in sorted(vars(module).items()):
			if "SCHEMA" in name and isinstance(value, dict) and ("properties" in value or "anyOf" in value):
				found.append((f"{info.name}.{name}", value))
	found += [("shape: " + name, schema) for name, _user, schema, _fits in live_schema.CASES]
	seen, single = set(), []
	for name, schema in found:
		text = json.dumps(schema, sort_keys=True)
		if text not in seen and schema.get("properties", True):
			seen.add(text)
			single.append((name, schema))
	return single


def checkForms(server):
	good, bad = 0, []
	for name, schema in forms():
		body = {"response_format": {"type": "json_schema", "json_schema": {"name": "form", "strict": True, "schema": schema}}}
		found = ask(server.port, server.key, [
			{"role": "system", "content": f"{MARK}. You fill in one small form for a blind person who uses NVDA. Answer with the JSON form only."},
			{"role": "user", "content": f"The form is for: {name}. The user asked: make NVDA speak a little faster, to 60."}], 300, body)
		try:
			fine = not found.get("error") and fits(json.loads(found["text"]), schema)
		except ValueError:
			fine = False
		if fine:
			good += 1
		else:
			bad.append((name, found.get("status"), found.get("finish"), (found.get("error") or found["text"])[:200]))
	print(f"RESULT forms: {good} of {good + len(bad)} taken, answered and fitting", flush=True)
	for row in bad:
		print("   NOT:", row, flush=True)
	return {"good": good, "bad": bad}


def written(folder):
	"""Every file under a folder, and those that hold the word that was in every request."""
	files, marked = [], []
	for base, _dirs, names in os.walk(folder):
		for name in names:
			path = os.path.join(base, name)
			files.append((os.path.relpath(path, folder), os.path.getsize(path)))
			with open(path, "rb") as f:
				if MARK.encode() in f.read():
					marked.append(path)
	return files, marked


def check(folder, model, label, options):
	print(f"=== check {label}: {os.path.basename(model)} {options}", flush=True)
	key = secrets.token_hex(16)
	server = Janas(folder, model, options, key)
	watch = Watch(server.proc)
	result = {}
	try:
		print(f"ready after {server.wait():.1f} s; {server.health()}", flush=True)
		plain = [{"role": "user", "content": f"({MARK}) In one sentence, what is a screen reader?"}]
		result["withoutKey"] = ask(server.port, None, plain, 5).get("status")
		print("RESULT without the key:", result["withoutKey"], "(401 is what is wanted)", flush=True)
		result["forms"] = checkForms(server)
		# A seed.
		hot = {"temperature": 0.7, "seed": 12, "top_p": 0.95}
		pair = [ask(server.port, key, plain, 40, hot)["text"] for _ in range(2)]
		other = ask(server.port, key, plain, 40, dict(hot, seed=99))["text"]
		result["seed"] = [pair[0] == pair[1], pair[0] != other]
		print("RESULT the same seed twice gives the same words, another seed others:", result["seed"], pair, other, flush=True)
		greedy = [ask(server.port, key, plain, 40)["text"] for _ in range(2)]
		print("RESULT temperature 0 twice gives the same words:", greedy[0] == greedy[1], flush=True)
		# The setting against repeating, and a copy with it off.
		repeat = [{"role": "user", "content": f"({MARK}) Write the word tree twenty times, with spaces between, and nothing else."}]
		loose = ask(server.port, key, repeat, 60)["text"].split()
		tight = ask(server.port, key, repeat, 60, engineModule.ANTI_LOOP)
		result["dry"] = [len(loose), len(tight["text"].split()), tight.get("status")]
		print("RESULT words written without and with ANTI_LOOP:", result["dry"], repr(tight["text"][:120]), flush=True)
		facts = "Windows 11 24H2, build 26100.4652; NVDA+shift+control+f; open from nine to five; a full refund within 30 days."
		copy = ask(server.port, key, [{"role": "user", "content": f"({MARK}) Copy this line word for word and add nothing: {facts}"}], 80)
		result["copy"] = copy["text"].strip() == facts
		print("RESULT a line copied word for word with ANTI_LOOP off:", result["copy"], repr(copy["text"]), flush=True)
		# Thinking.
		sums = [{"role": "user", "content": f"({MARK}) A shop has 17 boxes of 24 pens and sells 135 pens. How many are left?"}]
		off = ask(server.port, key, sums, 200)
		on = ask(server.port, key, sums, 1500, {"chat_template_kwargs": {"enable_thinking": True}})
		bounded = ask(server.port, key, sums, 600, {"chat_template_kwargs": {"enable_thinking": True}, "thinking_budget_tokens": 60})
		result["thinking"] = [[len(one["thoughts"]), one["finish"], one["text"][-120:]] for one in (off, on, bounded)]
		print("RESULT thinking off, on, with a budget of 60 (length of the thoughts, finish, end of the answer):",
			result["thinking"], flush=True)
		# A request that is stopped, then one that must not wait for it.
		story = [{"role": "user", "content": f"({MARK}) Write a story of two thousand words about a lighthouse."}]
		ask(server.port, key, story, 3000, stopAfter=8)
		began = time.monotonic()
		ask(server.port, key, plain, 1)
		result["afterStop"] = round(time.monotonic() - began, 2)
		print("RESULT seconds until the next request was answered after one was stopped:", result["afterStop"], flush=True)
		# A long request stopped while it is read.
		chars = len(longText(10 ** 6))
		conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=60)
		conn.request("POST", "/v1/chat/completions", body=json.dumps({"messages": [
			{"role": "user", "content": f"({MARK} again) {longText(min(chars, 24000))}"}], "max_tokens": 5, "stream": True}).encode(),
			headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
		time.sleep(1.5)
		conn.sock.close()
		conn.close()
		began = time.monotonic()
		ask(server.port, key, plain, 1)
		result["afterStopReading"] = round(time.monotonic() - began, 2)
		print("RESULT the same after one was stopped while it was read:", result["afterStopReading"], flush=True)
		usage = ask(server.port, key, plain, 20)["usage"]
		print("RESULT usage:", usage, flush=True)
		result["usage"] = usage
	finally:
		result["seen"] = watch.stop()
		server.stop()
	print("RESULT connections to anywhere but this computer:", result["seen"]["outside"] or "none seen",
		f"({result['seen']['looks']} looks)", flush=True)
	files, marked = written(server.kept)
	for place in (os.environ["LOCALAPPDATA"], os.environ["APPDATA"], os.path.expanduser("~/.cache"),
			os.path.expanduser("~/.local/share")):
		if os.path.isdir(os.path.join(place, "janas")):
			more, held = written(os.path.join(place, "janas"))
			print("RESULT it wrote outside its folder:", place, more, flush=True)
			marked += held
	if MARK in server.log():
		marked.append(server.logPath)
	print("RESULT files it keeps:", files, flush=True)
	print("RESULT files that hold a word of a request:", marked or "none", flush=True)
	result.update(files=files, marked=marked)
	keep(folder, "check-" + label, result)


# --- Another live script with Janas in place of llama.cpp ---

def runScript(folder, model, script, args):
	options = os.environ.get("VC_JANAS_OPTIONS", "").split()

	class JanasEngine(engineModule.Engine):
		"""engine.Engine with another program behind it: the same requests, the same answers read."""

		def _start(self, config):
			modelPath, _mmproj, _backend, context, _env = config
			self._server = Janas(folder, model, options, context=context)
			self._port, self._proc, self._config = self._server.port, self._server.proc, config
			self._server.wait(("ready",))
			self._warmUp(False)

	runtime.Engine = JanasEngine
	sys.argv = [script] + args
	runpy.run_path(script, run_name="__main__")


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 5 or sys.argv[1] not in ("time", "llama", "check", "calibrate", "run"):
		sys.exit(__doc__)
	what, folder, model, label, rest = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
	if what == "llama":
		return timeLlama(folder, model, label, rest[0] if rest else "auto")
	folder = os.path.abspath(folder)
	if what == "time":
		return timeJanas(folder, model, label, rest)
	if what == "calibrate":
		return calibrate(folder, model, label, rest)
	if what == "check":
		return check(folder, model, label, rest)
	return runScript(folder, model, label, rest)


if __name__ == "__main__":
	main()
