# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Measures the Magnitude engine (docs/PLAN-magnitude.md, phase M0) from a terminal, outside NVDA, with the very requests
tests/live_janas.py asks of Janas and of llama.cpp. Nothing of Magnitude is in the add-on; this script downloads
nothing and is not part of run_all.py. Only with the owner's yes, and never while another engine runs.

  python -u tests/live_magnitude.py look  FOLDER MODELSFOLDER            what the engine sees: chips, models
  python -u tests/live_magnitude.py time  FOLDER MODELSFOLDER MODEL LABEL [--only WHAT,WHAT] [--times N]
  python -u tests/live_magnitude.py check FOLDER MODELSFOLDER MODEL LABEL   forms, picture, thinking, stopping, network
  python -u tests/live_magnitude.py forms FOLDER MODELSFOLDER MODEL LABEL   every form of VisionClaw's
  python -u tests/live_magnitude.py sizes FOLDER MODELSFOLDER MODEL LABEL   requests as long as VisionClaw's own; with
                                                                         --llama MODELID, the same in llama.cpp

FOLDER holds bin/magnitude-inference.exe as unpacked, and gets a folder "kept" for everything the engine writes. MODEL is
a part of the model's name as "look" says it. --devices ID,ID (ids as "look" says them), --ram GB and --plain (no drafter)
go to the engine. The engine asks Hugging Face about the models it finds, and has no switch for it (found on 2026-12-21), so its
web requests are sent to DeadEnd, which refuses each one and writes down the site that was wanted. llama.cpp is timed with: python -u tests/live_janas.py llama MODELSFOLDER MODELID LABEL
"""
import ctypes
import http.client
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
from ctypes import wintypes

import harness  # noqa: F401 (puts the add-on's modules on the path)
import live_janas as shared
from visionClaw import engine as engineModule

BELOW_NORMAL = 0x00004000
NO_WINDOW = 0x08000000
PRIORITY_LIMIT = 0x20  # JOB_OBJECT_LIMIT_PRIORITY_CLASS, winnt.h, read on Microsoft Learn on 2026-12-21
EXE = "magnitude-inference.exe"


def lowJob():
	"""A job object that ends its processes with this script and keeps every one of them below normal priority:
	Magnitude sets its worker to normal priority itself (inference/service/server/src/priority.rs)."""
	k32 = ctypes.WinDLL("kernel32", use_last_error=True)
	k32.CreateJobObjectW.restype = wintypes.HANDLE
	k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
	k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
	job = k32.CreateJobObjectW(None, None)
	info = engineModule._ExtendedLimits()
	info.BasicLimitInformation.LimitFlags = engineModule._JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | PRIORITY_LIMIT
	info.BasicLimitInformation.PriorityClass = BELOW_NORMAL
	if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
		raise OSError(ctypes.get_last_error(), "the job object did not take its limits")
	return job, k32


def powershell(text):
	return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", text], capture_output=True, text=True,
		timeout=60, creationflags=NO_WINDOW).stdout


def processes():
	"""(pid, working set GB, priority) of every process of the engine."""
	out = powershell("Get-Process magnitude-inference -ErrorAction SilentlyContinue | "
		"ForEach-Object { '{0} {1} {2}' -f $_.Id, $_.WorkingSet64, $_.PriorityClass }")
	# A process that is just ending has no priority to say any more: it is left out.
	rows = [line.split() for line in out.splitlines()]
	return [(int(row[0]), int(row[1]) / 2 ** 30, row[2]) for row in rows if len(row) == 3]


class DeadEnd:
	"""A web proxy on this computer that lets nothing through: it notes the site each request was for and refuses it."""

	def __init__(self):
		self.wanted = {}
		self._socket = socket.create_server(("127.0.0.1", 0))
		self.port = self._socket.getsockname()[1]
		threading.Thread(target=self._run, daemon=True).start()

	def _run(self):
		while True:
			try:
				one, _address = self._socket.accept()
			except OSError:
				return
			threading.Thread(target=self._refuse, args=(one,), daemon=True).start()

	def _refuse(self, one):
		with one:
			try:
				one.settimeout(5)
				first = one.recv(4096).split(b"\r\n")[0].decode("latin-1").split(" ")
				site = " ".join(first[:2])[:200]
				self.wanted[site] = self.wanted.get(site, 0) + 1
				one.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
			except OSError:
				pass

	def variables(self):
		found = {name: f"http://127.0.0.1:{self.port}" for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")}
		return dict(found, NO_PROXY="127.0.0.1,localhost")


class Watch:
	"""All processes of the engine: memory, priority, graphics memory, the least memory free, and each connection to
	another computer. Looks about twice a second: a connection shorter than that can be missed."""

	def __init__(self):
		self.peak, self.least, self.card, self.looks = 0.0, shared.freeGb(), 0, 0
		self.outside, self.priorities = set(), set()
		self._pids = set()
		self._stop = threading.Event()
		self._threads = [threading.Thread(target=run, daemon=True) for run in (self._net, self._memory)]
		for thread in self._threads:
			thread.start()

	def _memory(self):
		while not self._stop.is_set():
			found = processes()
			self._pids |= {str(pid) for pid, _gb, _class in found}
			self.priorities |= {name for _pid, _gb, name in found}
			self.peak = max(self.peak, sum(gb for _pid, gb, _class in found))
			self.card = max(self.card, shared.cardMb())
			self._stop.wait(1)

	def _net(self):
		while not self._stop.wait(0.4):
			self.least = min(self.least, shared.freeGb())
			out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20,
				creationflags=NO_WINDOW).stdout
			self.looks += 1
			for line in out.splitlines():
				parts = line.split()
				if len(parts) >= 4 and parts[-1] in self._pids and not (parts[1].startswith(("127.0.0.1:", "[::1]:"))
						and parts[2].startswith(("127.0.0.1:", "0.0.0.0:", "[::1]:", "[::]:", "*:"))):
					self.outside.add(" ".join(parts[:4]))

	def stop(self):
		self._stop.set()
		for thread in self._threads:
			thread.join(30)
		return {"workingSetGb": round(self.peak, 2), "leastFreeGb": round(self.least, 2), "cardMb": self.card,
			"priorities": sorted(self.priorities), "outside": sorted(self.outside), "looks": self.looks}


class Magnitude:
	def __init__(self, folder, models, options):
		self.folder, self.kept, self.key = folder, os.path.join(folder, "kept"), secrets.token_hex(24)
		os.makedirs(self.kept, exist_ok=True)
		self.exe = os.path.join(folder, "bin", EXE)
		version = json.loads(subprocess.run([self.exe, "version", "--json"], capture_output=True, text=True, timeout=60,
			creationflags=NO_WINDOW).stdout)
		self._write(os.path.join(folder, "installation.json"), {"schemaVersion": 1, "nativeBuild": version["native_build"]})
		roots = [{"kind": "Folder", "path": os.path.abspath(models), "enabled": True}]
		self.port = engineModule._freePort()
		args = [self.exe, "serve", "--bind", f"127.0.0.1:{self.port}", "--instance-id", "visionclaw", "--exit-on-stdin-eof",
			"--model-store", os.path.join(self.kept, "store"), "--cache-root", os.path.join(self.kept, "cache"),
			"--installation", os.path.join(folder, "installation.json"), "--model-idle-timeout-minutes", "never",
			"--local-models-config", self._write(os.path.join(self.kept, "models.json"),
				{"roots": roots, "added": [], "hidden": [], "drafters": [], "contexts": []})]
		if options.get("devices"):
			args += ["--devices-config", self._write(os.path.join(self.kept, "devices.json"),
				{"mode": "custom", "deviceIds": options["devices"].split(",")})]
		if options.get("ram"):
			args += ["--memory-limits-config", self._write(os.path.join(self.kept, "limits.json"),
				{"host": {"maxBytes": int(float(options["ram"]) * 2 ** 30)}})]
		if options.get("plain"):
			args.append("--plain")
		# Nothing of the telemetry's variables reaches the engine; its private key does.
		env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OTEL_", "MAGNITUDE_"))
			and not k.upper().endswith("_PROXY")}
		self.deadEnd = DeadEnd()
		env.update(self.deadEnd.variables())
		env["MAGNITUDE_ICN_AUTH_TOKEN"] = self.key
		self.logPath = os.path.join(folder, f"log-{time.strftime('%H%M%S')}.txt")
		self._job, self._k32 = lowJob()
		self.started = time.monotonic()
		with open(self.logPath, "wb") as out:
			self.proc = subprocess.Popen(args, cwd=os.path.join(folder, "bin"), env=env, stdin=subprocess.PIPE, stdout=out,
				stderr=out, creationflags=NO_WINDOW | BELOW_NORMAL)
		if not self._k32.AssignProcessToJobObject(self._job, int(self.proc._handle)):
			self.proc.kill()
			raise OSError("the engine could not be put into the job object")

	@staticmethod
	def _write(path, data):
		with open(path, "w", encoding="utf-8") as f:
			json.dump(data, f)
		return path

	def get(self, path, method="GET", body=None, timeout=60, key=True):
		conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
		try:
			headers = {"Authorization": "Bearer " + self.key} if key else {}
			if body is not None:
				headers["Content-Type"] = "application/json"
			conn.request(method, path, body=None if body is None else json.dumps(body), headers=headers)
			answer = conn.getresponse()
			raw = answer.read().decode("utf-8", "replace")
			try:
				return answer.status, json.loads(raw)
			except ValueError:
				return answer.status, raw
		finally:
			conn.close()

	def wait(self, limit=120):
		while time.monotonic() - self.started < limit:
			if self.proc.poll() is not None:
				raise SystemExit(f"the engine ended with {self.proc.returncode}:\n{self.log()[-3000:]}")
			try:
				if self.get("/health", timeout=5, key=False)[0] == 200:
					return time.monotonic() - self.started
			except (OSError, http.client.HTTPException):
				pass
			time.sleep(0.2)
		raise SystemExit("the engine did not get ready:\n" + self.log()[-3000:])

	def models(self, wanted="", limit=90):
		"""The ids of the models found whose name holds wanted; the folder is scanned after the start."""
		until, found = time.monotonic() + limit, []
		while time.monotonic() < until:
			status, data = self.get("/v1/models")
			found = [one["id"] for one in data.get("data", ())] if status == 200 else []
			fitting = [one for one in found if wanted.lower() in one.lower()]
			if fitting:
				return fitting
			time.sleep(0.5)
		return found if not wanted else []

	def log(self):
		with open(self.logPath, encoding="utf-8", errors="replace") as f:
			return f.read()

	def stop(self):
		"""As VisionClaw would: its input is closed, and after five seconds it is ended."""
		began = time.monotonic()
		try:
			self.proc.stdin.close()
			self.proc.wait(5)
			how = "ended by itself"
		except (subprocess.TimeoutExpired, OSError):
			self.proc.kill()
			self.proc.wait(20)
			how = "had to be ended"
		self._k32.CloseHandle.argtypes = (wintypes.HANDLE,)
		self._k32.CloseHandle(self._job)
		time.sleep(0.5)
		print(f"RESULT stop: it {how} after {time.monotonic() - began:.1f} s; left running: {processes() or 'nothing'}", flush=True)
		print("RESULT sites it asked for and was refused:", self.deadEnd.wanted or "none", flush=True)


def readOptions(rest):
	options, i = {}, 0
	while i < len(rest):
		name = rest[i].lstrip("-")
		if name == "plain":
			options[name], i = True, i + 1
		else:
			options[name], i = rest[i + 1], i + 2
	return options


def others():
	found = shared.othersRunning() + [(EXE, pid) for pid, _gb, _class in processes()]
	if found:
		raise SystemExit(f"Not started: another engine is running, and both would be measured wrongly: {found}")


def begin(folder, models, wanted, label, options):
	others()
	print(f"=== {label}: Magnitude {options}; free {shared.freeGb():.1f} GB; card {shared.cardMb()} MB", flush=True)
	server = Magnitude(folder, models, options)
	watch = Watch()
	try:
		ready = server.wait()
		found = server.models(wanted)
		print(f"service ready after {ready:.1f} s; models: {found}", flush=True)
		if not found:
			raise SystemExit("the model was not found:\n" + server.log()[-2500:])
	except BaseException:
		watch.stop()
		server.stop()
		raise
	model = found[0]
	plain = shared.ask

	def asked(port, key, messages, maxTokens, extra=None, stopAfter=None):
		return plain(port, key, messages, maxTokens, dict(extra or {}, model=model), stopAfter)

	shared.ask = asked  # every request of the shared script names the model, which Magnitude needs
	return server, watch, model


def load(server):
	"""Seconds until the first request is answered: the model loaded, and its kernels tuned the first time."""
	began = time.monotonic()
	first = shared.ask(server.port, server.key, [{"role": "user", "content": "Hi"}], 1)
	took = time.monotonic() - began
	print(f"RESULT loaded and answered after {took:.1f} s; {first.get('error') or 'no error'}", flush=True)
	if first.get("error"):
		print(server.log()[-2500:])
		raise SystemExit(1)
	return round(took, 1)


def timeIt(folder, models, wanted, label, options):
	server, watch, model = begin(folder, models, wanted, label, options)
	rows, took = [], None
	try:
		took = load(server)
		rows = shared.timing(server.port, server.key, tuple(filter(None, options.get("only", "").split(","))),
			int(options.get("times", 3)))
		plan = server.get("/api/v1/instances")[1]
	finally:
		seen = watch.stop()
		server.stop()
	shared.summary(label, rows)
	print(f"RESULT {label}: {seen}", flush=True)
	print("instances:", json.dumps(plan)[:1500], flush=True)
	shared.keep(folder, label, {"model": model, "options": options, "load": took, "rows": rows, "seen": seen, "plan": plan})


def look(folder, models):
	others()
	server = Magnitude(folder, models, {})
	watch = Watch()
	try:
		print(f"ready after {server.wait():.1f} s", flush=True)
		print("without the key:", server.get("/v1/models", key=False)[0], flush=True)
		print("hardware:", json.dumps(server.get("/api/v1/hardware")[1], indent=1)[:7000], flush=True)
		print("models:", server.models("gguf", 20) or server.models(), flush=True)
		print("local:", json.dumps(server.get("/api/v1/local-models")[1], indent=1)[:5000], flush=True)
	finally:
		print("RESULT", watch.stop(), flush=True)
		server.stop()
	print(server.log()[-1500:])


def check(folder, models, wanted, label, options):
	server, watch, model = begin(folder, models, wanted, label, options)
	port, key, mark, result = server.port, server.key, shared.MARK, {}
	try:
		result["load"] = load(server)
		plain = [{"role": "user", "content": f"({mark}) In one sentence, what is a screen reader?"}]
		print("RESULT without the key:", server.get("/v1/models", key=False)[0], flush=True)
		hot = {"temperature": 0.7, "seed": 12, "top_p": 0.95}
		pair = [shared.ask(port, key, plain, 40, hot)["text"] for _ in range(2)]
		result["seed"] = pair[0] == pair[1]
		print("RESULT the same seed twice gives the same words:", result["seed"], pair, flush=True)
		repeat = [{"role": "user", "content": f"({mark}) Write the word tree twenty times, with spaces between, and nothing else."}]
		tight = shared.ask(port, key, repeat, 80, engineModule.ANTI_LOOP)
		result["dry"] = [tight.get("status"), len(tight["text"].split())]
		print("RESULT the setting against repeating (status, words written):", result["dry"], flush=True)
		sums = [{"role": "user", "content": f"({mark}) A shop has 17 boxes of 24 pens and sells 135 pens. How many are left?"}]
		thinking = {"chat_template_kwargs": {"enable_thinking": True}}
		for name, most, extra in (("off", 200, {}), ("on", 900, thinking), ("budget 60", 400, dict(thinking, thinking_budget_tokens=60))):
			one = shared.ask(port, key, sums, most, extra)
			result["thinking " + name] = [len(one["thoughts"]), one["finish"], one["text"][-100:], one.get("error")]
			print(f"RESULT thinking {name}:", result["thinking " + name], flush=True)
		from live_speed import window
		picture = engineModule.imageMessages(engineModule.prepareImage(window(), 768),
			"Describe this window for a blind user: what it asks, its buttons, and which one has the focus.")
		one = shared.ask(port, key, picture, 200)
		result["picture"] = [one.get("error"), round(one["seconds"], 1), one["text"]]
		print("RESULT picture:", result["picture"], flush=True)
		story = [{"role": "user", "content": f"({mark}) Write a story of two thousand words about a lighthouse."}]
		shared.ask(port, key, story, 3000, stopAfter=8)
		began = time.monotonic()
		shared.ask(port, key, plain, 1)
		result["afterStop"] = round(time.monotonic() - began, 2)
		print("RESULT seconds until the next request was answered after one was stopped:", result["afterStop"], flush=True)
	finally:
		result["seen"] = watch.stop()
		server.stop()
	print("RESULT", result["seen"], flush=True)
	files, marked = shared.written(server.kept)
	if mark in server.log():
		marked.append(server.logPath)
	print("RESULT it keeps", len(files), "files,", round(sum(size for _name, size in files) / 2 ** 20), "MB; with a word of a request:",
		marked or "none", flush=True)
	home = os.path.join(os.path.expanduser("~"), ".magnitude")
	print("RESULT a folder of its own in the user's folder:", os.path.isdir(home), flush=True)
	shared.keep(folder, "check-" + label, dict(result, files=files, marked=marked))


def formsOnly(folder, models, wanted, label, options):
	server, watch, _model = begin(folder, models, wanted, label, options)
	try:
		load(server)
		result = shared.checkForms(server)
	finally:
		watch.stop()
		server.stop()
	shared.keep(folder, "forms-" + label, result)


def sizes(folder, models, wanted, label, options):
	"""Small forms after requests of the lengths VisionClaw's own questions have, about 100 to 900 pieces, each four times
	with another beginning; the first of each is left out of the middle value."""
	rows = []

	def run(port, key):
		for chars in (150, 700, 1600, 3000):
			found = []
			for turn in range(4):
				messages = [{"role": "system", "content": f"Request {chars} {turn}. Choose the job that does what the user asked. "
					"What is known:\n" + shared.longText(chars)}, {"role": "user", "content": "The user asked: make NVDA speak a little faster."}]
				found.append(shared.figures(shared.ask(port, key, messages, 40, shared.FORM)))
			first, whole = (sorted(one[what] for one in found[1:])[1] for what in ("first", "seconds"))
			rows.append({"read": found[-1]["read"], "first": first, "seconds": whole})
			print(f"RESULT {label}: {found[-1]['read']} pieces: first word {first} s, whole form {whole} s", flush=True)

	if options.get("llama"):
		others()
		from live_orchestrator import OneModelCatalog
		from visionClaw.claw import runtime
		rt = runtime.ModelRuntime(harness.ENGINE_DIR, OneModelCatalog(models, None), lambda: {"backend": "auto", "visionModel": "",
			"coderModel": options["llama"]})
		try:
			run(rt.ensure(shared.CODER, shared.CONTEXT)._port, None)
		finally:
			rt.stop()
	else:
		server, watch, _model = begin(folder, models, wanted, label, options)
		try:
			load(server)
			run(server.port, server.key)
		finally:
			watch.stop()
			server.stop()
	shared.keep(folder, "sizes-" + label, rows)


def main():
	sys.stdout.reconfigure(errors="replace")
	jobs = {"time": timeIt, "check": check, "forms": formsOnly, "sizes": sizes}
	if len(sys.argv) == 4 and sys.argv[1] == "look":
		return look(os.path.abspath(sys.argv[2]), sys.argv[3])
	if len(sys.argv) < 6 or sys.argv[1] not in jobs:
		sys.exit(__doc__)
	jobs[sys.argv[1]](os.path.abspath(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], readOptions(sys.argv[6:]))


if __name__ == "__main__":
	main()
