# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The Janas-LLM engine on NVDA's side (janasupdate.py) and the set-up of the best fit, against stand-ins for GitHub, the
engine's programs, the engines and the models: looked for after a question, got after a second one, held against GitHub's
SHA-256 and the release's own, tested and timed, the one before deleted, a release that fails never kept nor offered
again, a stop leaving nothing, switched to and back, undone, calibrated, removed. Nothing goes online, nothing is run.

  python tests/test_janas_update.py
"""
import builtins
import hashlib
import io
import json
import logging
import os
import sys
import tempfile
import threading
import time
import types
import zipfile

import harness  # noqa: F401

builtins._ = lambda text: text
_log = logging.getLogger("visionClaw-test")
_log.debugWarning = _log.warning
conf = {"visionModel": "", "coderModel": "", "backend": "auto", "engineKind": "llama", "picturesModel": ""}
said = []
for name, attributes in (
		("addonHandler", {"initTranslation": lambda: None}),
		("config", {"conf": {"visionClaw": conf}}),
		("globalVars", {"appArgs": types.SimpleNamespace(secure=False)}),
		("ui", {"message": said.append}),
		("wx", {"CallAfter": lambda fn, *a, **k: fn(*a, **k), "CallLater": lambda ms, fn, *a: None}),
		("logHandler", {"log": _log})):
	module = types.ModuleType(name)
	module.__dict__.update(attributes)
	sys.modules.setdefault(name, module)

from visionClaw import engineupdate, hardware, janasupdate, net  # noqa: E402
from visionClaw.claw import backend, bestfit, catalog, changes, enginekinds, engines, janas, scan  # noqa: E402
from visionClaw.claw.catalog import CODER, VISION  # noqa: E402
from visionClaw.claw.tools import ToolError  # noqa: E402

FILES = [janas.EXE, janas.CHIPS_EXE, janas.FILE_EXE, janas.LICENCE_FILE]


def zipped(version):
	data = io.BytesIO()
	with zipfile.ZipFile(data, "w") as z:
		for name in FILES + ["janas.exe", "janas-get.exe"]:
			z.writestr(janas.TOP + name, f"{name} of {version}".encode())
	return data.getvalue()


# --- GitHub ---

asked, files, releases = [], {}, []


def release(version, sideSha=None):
	data, name = zipped(version), janas.assetName("x64")
	base = f"https://github.com/{janas.REPO}/releases/download/{version}/"
	sha = hashlib.sha256(data).hexdigest()
	files[base + name] = data
	files[base + name + ".sha256"] = f"{sideSha or sha}  {name}\n".encode()
	return {"tag_name": version, "draft": False, "prerelease": False, "published_at": "2026-12-16T00:00:00Z", "assets": [
		{"name": name, "size": len(data), "digest": "sha256:" + sha, "browser_download_url": base + name},
		{"name": name + ".sha256", "size": 90, "digest": "sha256:" + "0" * 64, "browser_download_url": base + name + ".sha256"}]}


def fetchText(url, timeout=30, limit=None, hosts=None, agent=None, textOnly=False):
	asked.append(url)
	assert hosts == janas.HOSTS, hosts
	return json.dumps(releases) if url == janas.RELEASES_URL else files[url].decode()


stopAt = {"download": False}


def download(url, dest, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
	asked.append(url)
	assert size and sha256 and hashlib.sha256(files[url]).hexdigest() == sha256
	if stopAt["download"]:
		raise net.Cancelled()
	with open(dest, "wb") as f:
		f.write(files[url])
	return dest


net.fetchText, net.download = fetchText, download
engineupdate.machine = lambda: "x64"
# The stand-in files are a few bytes; the real limits are tested in test_janas.py.
janas.MIN_BYTES = 1
scan.windows = lambda: (10, 0, 26300)
hardware.freeMemoryGb = lambda: 20.0

# --- Its programs ---

says = {"chip": None, "opens": None, "version": None, "help": "\n".join(f"  {flag} N   something" for flag in janas.FLAGS)}
ran = []


def run(exe, arguments, timeout=60):
	ran.append((os.path.basename(exe), tuple(arguments)))
	name = os.path.basename(exe)
	if name == janas.CHIPS_EXE:
		return says["chip"]
	if name == janas.FILE_EXE:
		return says["opens"]
	version = open(exe, encoding="utf-8").read().split(" of ")[1]
	return says["version"] or f"janas-server {version}\n" if arguments == ["--version"] else says["help"]


engineupdate._run = run


class FakeEngine:
	started, answer, wait, fail = [], '{"answer": "yes"}', {"janas": 30.0, "llama": 4.0}, None
	calibration = []
	# What /health says, one after the other, the last one from then on; and what was asked, in order.
	health, order, asked = [{"status": "ok", "state": "ready"}], [], []

	def __init__(self, folder, logPath=None, extraArgs=(), kind=enginekinds.LLAMA):
		self.folder, self.kind, self.extra = folder, kind, list(extraArgs)

	def ensure(self, model, mmproj, args, context, env=None):
		if FakeEngine.fail and self.kind.ident == "janas":
			raise janasupdate.EngineError(FakeEngine.fail)
		assert mmproj is None, "Janas reads no pictures, and llama.cpp is timed the same way"
		FakeEngine.started.append((self.kind.ident, os.path.basename(model), tuple(args), dict(env or {})))

	def chat(self, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None):
		if options:
			return FakeEngine.answer
		FakeEngine.order.append(self.kind.ident)
		FakeEngine.asked.append(messages[-1]["content"])
		info.update(first=FakeEngine.wait[self.kind.ident], seconds=40.0, pieces=60, timings={"predicted_per_second": 10.0})
		return "It may be an editor."

	def api(self, path, method="GET", timeout=30):
		if path == "/health":
			FakeEngine.order.append("health")
			return FakeEngine.health.pop(0) if len(FakeEngine.health) > 1 else FakeEngine.health[0]
		assert path == "/janas/calibration"
		FakeEngine.calibration.append(method)
		return {"running": FakeEngine.calibration.count("GET") < 3, "fraction": 0.5}

	def stop(self):
		FakeEngine.started.append(("stopped",))


janasupdate.Engine = FakeEngine
janasupdate.CALIBRATE_LOOK = 0.01
janasupdate.WARM_LOOK, janasupdate.WARM_STILL = 0.01, 0.2
janasupdate.Keeper._expertBytes = staticmethod(lambda path: int(20.4 * 2 ** 30))


class Models(catalog.Catalog):
	"""Which models are here is said by the test; a download only says that it was asked for."""
	here = set()
	downloaded = []

	def isInstalled(self, entry):
		return entry["id"] in self.here

	def missingBytes(self, entry):
		return 0 if self.isInstalled(entry) else catalog.entrySize(entry)

	def download(self, entry, progress=None, cancel=None):
		if not self.isInstalled(entry):
			Models.downloaded.append(entry["id"])
			self.here.add(entry["id"])


class Runtime:
	def __init__(self, models):
		self.catalog, self.told, self.stopped = models, [], 0

	def useJanas(self, here, root="", gpu=True, opens=None):
		self.told.append((here and here["version"], gpu))

	def stopWhenIdle(self, cancel=None):
		self.stopped += 1

	def chain(self):
		return [backend.Backend(backend.DEDICATED, backend.Device("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 8148, 7000, True))]

	def devices(self):
		return [self.chain()[0].device]

	def entry(self, role):
		return self.catalog.selected(role, conf["visionModel" if role == VISION else "coderModel"])

	def eyes(self):
		return next((e for e in self.catalog.installed(VISION) if e["id"] == "qwen3.5-2b"), None)


class Plugin:
	def __init__(self, folder):
		self.engineDir = os.path.join(folder, "bundled")
		self.runtime = Runtime(Models(os.path.join(folder, "models")))
		self.changes = changes.ChangeLog(os.path.join(folder, "changes.json"))
		self.engines = engineupdate.Keeper(self, self.engineDir, folder, conf)
		self.janas = janasupdate.Keeper(self, folder)
		self.answers, self.questions, self.changed = [], [], 0

	def clawAsk(self, question, choices, *_a, **_k):
		self.questions.append(question)
		return self.answers.pop(0)

	def modelsChanged(self):
		self.changed += 1


class Task:
	def __init__(self, request):
		self.request, self.cancel = request, threading.Event()

	def check(self):
		pass


def tools(plugin):
	found = {}

	def add(name, description, fn, fields=None, **options):
		found[name] = lambda request, fn=fn: fn(Task(request), asked=request)

	def ask(question):
		plugin.questions.append(question)
		if plugin.answers.pop(0) != 0:
			raise ToolError("You said no.")
	janasupdate.register(plugin, add, lambda d, **k: d, lambda fn, *a: fn(*a), ask, ask)
	return found


def left(folder):
	"""What is in the engine's folder that should not be: a half folder, a download, a test's log."""
	bad = []
	for path, folders, names in os.walk(os.path.join(folder, "engine")):
		bad += [n for n in folders if n.startswith((engines.INCOMING, engines.LEAVING))]
		bad += [n for n in names if n.endswith((".zip", ".part", ".tmp")) or n == engines.TEST_LOG]
	return bad


QWEN = "qwen4-35b-a3b"
with tempfile.TemporaryDirectory() as folder:
	# As vkcheck.exe and jns_check.exe say it (tests/test_janas.py).
	says["chip"] = "Janas-LLM would use GPU 0; tests on it:\nevery test passed"
	says["opens"] = "x.gguf: arch qwen4exp, 40 layers, 256 experts (k 8), d_model 2048"
	plugin = Plugin(folder)
	keeper, do = plugin.janas, tools(plugin)
	keeper.start()
	assert plugin.runtime.told == [(None, True)] and "not on this computer" in do["janas_info"]("is janas here")
	for job in ("use_janas",):
		try:
			do[job]("switch to janas")
			raise AssertionError("switched to an engine that is not here")
		except ToolError as e:
			assert str(e) == janas.NOT_HERE
	assert "not on this computer" in do["remove_janas"]("remove janas") and do["calibrate_janas"]("calibrate janas") == janas.NOT_HERE
	assert do["use_llama"]("use llama.cpp again") == janas.ALREADY_LLAMA

	# A no goes online for nothing; a no to the download downloads nothing.
	plugin.answers = [1]
	assert "did not go online" in do["get_janas"]("get the janas engine") and not asked
	releases[:] = [release("v2026.12.16")]
	plugin.answers = [0, 1]
	text = do["get_janas"]("get the janas engine")
	assert "nothing was downloaded" in text and asked == [janas.RELEASES_URL], (text, asked)
	question = plugin.questions[-1]
	assert "GNU General Public License" in question and "MB" in question and janas.REPO in question, question

	# Got with no mixture of experts here: kept after its own checks, with no timing; the chip's own check is run.
	plugin.answers = [0, 0]
	text = do["get_janas"]("get the janas engine")
	assert "passed its test" in text and "still run in llama.cpp" in text and conf["engineKind"] == "llama", text
	assert sorted(os.listdir(keeper.using()["dir"])) == sorted(FILES + [janas.INFO]) and not left(folder), left(folder)
	assert (janas.CHIPS_EXE, ()) in ran and plugin.runtime.told[-1][0] == "v2026.12.16" and not FakeEngine.started
	assert plugin.changes.pending()[0]["what"] == "janas"
	plugin.answers = [0]
	assert "newest" in do["get_janas"]("update janas")

	# A newer one, with Qwen 4 here: timed in both engines with the same file, the older one deleted.
	Models.here = {QWEN, QWEN + "-coder", "qwen3.5-2b"}
	conf.update(visionModel=QWEN, coderModel=QWEN + "-coder")
	releases.insert(0, release("v2026.12.20"))
	plugin.answers = [0, 0]
	FakeEngine.health = [{"status": "ok", "state": "warming", "preload": {"done": n, "total": 9}} for n in (1, 5)] + [{"status": "ok", "state": "ready"}]
	text = do["get_janas"]("update janas")
	assert "30 seconds" in text and "4 seconds" in text and [one["version"] for one in keeper.all()] == ["v2026.12.20"], text
	kinds = [one[0] for one in FakeEngine.started]
	# Janas is asked once before it is timed, with another beginning, and then until its memory is filled: the first long
	# answer of the real one came at 1 to 3 pieces a second, the next at 9. llama.cpp is asked once, the same question.
	assert FakeEngine.order == ["janas"] + ["health"] * 3 + ["janas", "llama"], FakeEngine.order
	assert FakeEngine.asked[1] == FakeEngine.asked[2] and FakeEngine.asked[0][:9] != FakeEngine.asked[1][:9]
	# A filling that stopped before its end, as the real one did, is not waited for for good; a stop ends the wait.
	FakeEngine.health = [{"status": "ok", "state": "warming", "preload": {"done": 6203, "total": 6495}}]
	begun = time.monotonic()
	janasupdate.Keeper._warm(FakeEngine(""), None)
	assert janasupdate.WARM_STILL <= time.monotonic() - begun < 5
	stop = threading.Event()
	stop.set()
	try:
		janasupdate.Keeper._warm(FakeEngine(""), stop)
		raise AssertionError("a stop did not end the wait")
	except net.Cancelled:
		pass
	FakeEngine.health = [{"status": "ok", "state": "ready"}]
	assert kinds == ["janas", "stopped", "llama", "stopped"], kinds
	args = FakeEngine.started[0][2]
	assert "--cache" in args and "--no-web" in args and FakeEngine.started[0][3], args
	assert keeper.tests() and not left(folder)

	# One that fails its test: not kept, not offered again, the one here stays.
	releases.insert(0, release("v2026.12.21"))
	FakeEngine.answer = "yes of course"
	plugin.answers = [0, 0]
	text = do["get_janas"]("update janas")
	assert "form" in text and keeper.using()["version"] == "v2026.12.20" and not left(folder), text
	FakeEngine.answer = '{"answer": "yes"}'
	plugin.answers = [0]
	text = do["get_janas"]("update janas")
	assert not plugin.answers and "v2026.12.21" not in text, text
	# Its own SHA-256 file says something else than GitHub: refused before the download.
	releases.insert(0, release("v2026.12.22", sideSha="1" * 64))
	plugin.answers, before = [0, 0], len(asked)
	assert "was not downloaded" in do["get_janas"]("update janas")
	assert not any(url.endswith(".zip") for url in asked[before:]) and keeper.using()["version"] == "v2026.12.20"
	# A stop leaves nothing, and is no failure: offered again.
	releases.insert(0, release("v2026.12.23"))
	stopAt["download"], plugin.answers = True, [0, 0]
	assert "You stopped it" in do["get_janas"]("update janas") and not left(folder)
	stopAt["download"] = False
	assert keeper.look()["version"] == "v2026.12.23"

	# Switched to after a question that names where pictures go, told where it is so already, and back; undone.
	plugin.answers = [0]
	text = do["use_janas"]("switch to janas")
	assert conf["engineKind"] == "janas" and "Qwen3.5 2B" in plugin.questions[-1] and "Qwen4" in text, plugin.questions[-1]
	assert "already" in do["use_janas"]("switch to janas")
	assert do["use_llama"]("use llama.cpp again") == janas.LEFT and conf["engineKind"] == "llama"
	change = next(one for one in plugin.changes.pending() if one.get("what") == "engineKind")
	assert "Janas" in janasupdate.undo(plugin, change, lambda q: plugin.questions.append(q)) and conf["engineKind"] == "janas"
	assert "Janas-LLM" in plugin.questions[-1]
	# A model that is no mixture of experts stays in llama.cpp, and that is said.
	conf.update(visionModel="qwen3.5-2b", coderModel="", engineKind="llama")
	try:
		do["use_janas"]("switch to janas")
		raise AssertionError("a dense model was said to run in Janas")
	except ToolError as e:
		assert "llama.cpp only" in str(e)
	conf.update(visionModel=QWEN, coderModel=QWEN + "-coder")

	# Calibrated only after a question that says how long; a no changes nothing.
	plugin.answers = [1]
	assert "said no" in do["calibrate_janas"]("calibrate janas") and "minutes" in plugin.questions[-1] and not FakeEngine.calibration
	FakeEngine.wait = {"janas": 24.0, "llama": 4.0}
	plugin.answers = [0]
	text = do["calibrate_janas"]("calibrate janas")
	assert "30 seconds before" in text and "24 seconds now" in text and FakeEngine.calibration[0] == "POST", text
	test = list(keeper.tests().values())[0]
	assert test["janas"]["wait"] == 24.0 and test["llama"]["wait"] == 4.0 and not left(folder)
	stopped = Task("calibrate janas")
	stopped.cancel.set()
	FakeEngine.calibration.clear()
	try:
		keeper.calibrate(*keeper.models()[0], None, stopped.cancel)
		raise AssertionError("a stopped calibration went on")
	except net.Cancelled:
		assert not left(folder)

	# What a model file is to Janas is asked once and kept.
	count = len([one for one in ran if one[0] == janas.FILE_EXE])
	entry, path = keeper.models()[0]
	os.makedirs(os.path.dirname(path), exist_ok=True)
	open(path, "wb").write(b"model")
	keeper.askOpens(path)
	keeper.askOpens(path)
	assert len([one for one in ran if one[0] == janas.FILE_EXE]) == count + 1 and keeper.opens(path) is not None

	# The set-up: a build in Janas's own format, downloaded after the window's question, tested, chosen for both jobs.
	jns = next(e for e in plugin.runtime.catalog.entries(VISION) if catalog.isJns(e))
	row = bestfit.Row(jns, enginekinds.JANAS_ID, False, "", "", False)
	text = keeper.setUp(row, "set up Qwen 4 for this computer", None, None)
	assert conf["visionModel"] == jns["id"] and catalog.isJns({"id": conf["coderModel"], "engine": "janas"}) and conf["engineKind"] == "janas", conf
	assert jns["id"] in Models.downloaded and "Qwen3.5 2B" in text and plugin.changed == 1, text
	assert "engine only" in do["use_llama"]("use llama.cpp again") or "only" in do["use_llama"]("use llama.cpp again")
	# One that does not start there: the models stay as they were.
	conf.update(visionModel=QWEN, coderModel=QWEN + "-coder", engineKind="llama")
	FakeEngine.fail = "out of memory"
	other = [e for e in plugin.runtime.catalog.entries(VISION) if catalog.isJns(e)][-1]
	text = keeper.setUp(bestfit.Row(other, enginekinds.JANAS_ID, False, "", "", False), "", None, None)
	assert conf["visionModel"] == QWEN and conf["engineKind"] == "llama" and "out of memory" in text, text
	FakeEngine.fail = None

	# Removed after a question: the folder and its cache are gone and the models run in llama.cpp.
	conf["engineKind"] = "janas"
	os.makedirs(os.path.join(keeper.folder, janas.CACHE), exist_ok=True)
	plugin.answers = [0]
	text = do["remove_janas"]("remove janas")
	assert conf["engineKind"] == "llama" and not keeper.all() and not os.path.isdir(os.path.join(keeper.folder, janas.CACHE)), text
	assert plugin.runtime.told[-1][0] is None

	# What NVDA closing in the middle left is swept at the next start.
	os.makedirs(os.path.join(keeper.folder, engines.INCOMING + "v2026.12.23"))
	keeper.start()
	assert not left(folder)

print("test_janas_update: all passed. OK")
