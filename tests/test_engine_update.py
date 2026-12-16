# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine kept up to date on NVDA's side (engineupdate.py), against stand-ins: for NVDA's modules, for GitHub's
lists and files, for the new engine's programs and for the models. A newer build is looked for after a question,
downloaded after a second one, checked and tested, used, and gone back from with "undo that"; a build that fails is not
used and not offered again; FFmpeg is kept for the engine and the engine is told where it is; what is no longer used is
removed after a question, and nothing outside VisionClaw's own folder is. Nothing goes online and nothing is run.

  python tests/test_engine_update.py
"""
import builtins
import io
import json
import logging
import os
import sys
import tempfile
import threading
import types
import zipfile

import harness  # noqa: F401

builtins._ = lambda text: text
_log = logging.getLogger("visionClaw-test")
_log.debugWarning = _log.warning
for name, attributes in (
		("addonHandler", {"initTranslation": lambda: None}),
		("globalVars", {"appArgs": types.SimpleNamespace(secure=False)}),
		("ui", {"message": lambda text: said.append(text)}),
		("wx", {"CallAfter": lambda fn, *a, **k: fn(*a, **k), "CallLater": lambda ms, fn, *a: types.SimpleNamespace(Stop=lambda: None)}),
		("logHandler", {"log": _log})):
	module = types.ModuleType(name)
	module.__dict__.update(attributes)
	sys.modules.setdefault(name, module)
said = []

from visionClaw import engineupdate, net  # noqa: E402
from visionClaw.claw import catalog, changes, engines, ffmpeg  # noqa: E402
from visionClaw.claw.catalog import CODER, VISION  # noqa: E402


def check(condition, message):
	if not condition:
		raise AssertionError(message)


NAMES = ("llama-server.exe llama.dll ggml.dll ggml-base.dll mtmd.dll ggml-vulkan.dll llama-server-impl.dll llama-common.dll "
	"ggml-cpu-x64.dll libomp.dll LICENSE-LLVM-OpenMP llama-cli.exe llama-tts.exe llama-cli-impl.dll").split()
FF_ROOT = "ffmpeg-n9.0.2-62-gac1c6e003f-win64-lgpl-shared-9.0/"
FF_NAMES = [FF_ROOT + "LICENSE.txt", FF_ROOT + "bin/ffmpeg.exe", FF_ROOT + "bin/ffprobe.exe", FF_ROOT + "bin/ffplay.exe"] + [
	FF_ROOT + f"bin/{n}.dll" for n in ("avcodec-63", "avformat-63", "avutil-61", "swscale-10")] + [FF_ROOT + "include/x.h"]


def zipped(names):
	data = io.BytesIO()
	with zipfile.ZipFile(data, "w") as z:
		for name in names:
			z.writestr(name, b"file " + name.encode())
	return data.getvalue()


ENGINE_ZIP, FF_ZIP = zipped(NAMES), zipped(FF_NAMES)


def asset(build, data):
	name = engines.assetName(build, "x64")
	import hashlib
	return {"name": name, "size": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
		"browser_download_url": f"https://github.com/{engines.REPO}/releases/download/b{build}/{name}"}


# The stand-in for llama.cpp's list, FFmpeg-Builds' list, and their files. Every request is written down.
asked = []
releases = {"engine": [], "ffmpeg": []}
files = {}


def fetchText(url, timeout=30, limit=None, hosts=None, agent=None, textOnly=False):
	asked.append(url)
	check(hosts == engines.HOSTS, f"the list must be read only from the fixed servers: {hosts}")
	return json.dumps(releases["engine"] if url == engines.RELEASES_URL else releases["ffmpeg"])


stopDownload = {"now": False}


def download(url, dest, size=None, sha256=None, onProgress=None, cancel=None, hosts=None):
	asked.append(url)
	check(hosts == engines.HOSTS and size and sha256, "a download is checked and only from the fixed servers")
	if stopDownload["now"]:
		raise net.Cancelled()
	data = files[url]
	check(len(data) == size, "the size GitHub gives")
	with open(dest, "wb") as f:
		f.write(data)
	if onProgress:
		onProgress(size, size)
	return dest


net.fetchText = fetchText
net.download = download
# The stand-in files are a few bytes; the real limits (5 MB and more) are tested in test_engines.py.
engines.MIN_BYTES = 1
engineupdate.machine = lambda: "x64"

# The stand-in for what the new engine's programs say.
says = {"build": 12651, "help": "", "devices": "Available devices:\n  Vulkan0: NVIDIA GeForce RTX 5060 Laptop GPU (7810 MiB, 7042 MiB free)\n",
	"ffmpeg": "ffmpeg version n9.0.2-62-gac1c6e003f-20261123 Copyright\nconfiguration: --enable-version3 --enable-shared\n"}
HELP = "\n".join(f"{flag} X                                  something" for flag in engines.FLAGS + (engines.VIDEO_FLAG,))
says["help"] = HELP
ran = []


def run(exe, arguments, timeout=engineupdate.RUN_SECONDS):
	ran.append((os.path.basename(exe), tuple(arguments)))
	if os.path.basename(exe) in ("ffmpeg.exe", "ffprobe.exe"):
		return says["ffmpeg"].replace("ffmpeg version", "ffprobe version") if exe.endswith("ffprobe.exe") else says["ffmpeg"]
	if arguments == ["--version"]:
		return f"version: 1.0.0-dev (build {says['build']}, commit f5e6915c2)\nbuilt with Clang 22.1.8 for Windows x86_64\n"
	if arguments == ["--help"]:
		return says["help"]
	if arguments == ["--list-devices"]:
		return says["devices"]
	raise AssertionError(f"an option VisionClaw never gives: {arguments}")


engineupdate._run = run
started = []


class FakeEngine:
	"""The new engine, started with a model in the test: answers in the form, and describes a picture."""
	answer = '{"answer": "yes"}'

	def __init__(self, folder, logPath=None, extraArgs=()):
		self.folder, self.extra, self.logPath = folder, list(extraArgs), logPath

	def ensure(self, model, mmproj, args, context, env=None):
		# As the real engine does (engine.py, Engine._start): what it says of itself goes to the log file it was given.
		if self.logPath:
			with open(self.logPath, "w", encoding="utf-8") as f:
				f.write("load_tensors: offloaded 33/33 layers to GPU\nmain: server is listening on http://127.0.0.1\n")
		started.append((self.folder, os.path.basename(model), bool(mmproj), tuple(args), tuple(self.extra)))

	def chat(self, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None):
		check(options["response_format"]["json_schema"]["schema"] == engineupdate.TEST_SCHEMA, "asked in VisionClaw's form")
		return FakeEngine.answer

	def describe(self, jpegBytes, prompt, maxTokens, onText=None, cancel=None, system=None):
		return "Gray."

	def stop(self):
		pass


engineupdate.Engine = FakeEngine


class Runtime:
	def __init__(self, folder):
		self.model = os.path.join(folder, "model.gguf")
		self.mmproj = os.path.join(folder, "mmproj.gguf")
		for path in (self.model, self.mmproj):
			open(path, "wb").write(b"m")
		self.catalog = types.SimpleNamespace(paths=lambda entry: (self.model, self.mmproj if entry["role"] == VISION else None))
		self.stopped = 0

	def entry(self, role):
		return {"id": "qwen3.5-2b", "name": "Qwen3.5 2B", "role": VISION, "memoryGb": 2.5, "quant": "Q4_K_M"} if role == VISION else {
			"id": "qwen3.5-2b-coder", "name": "Qwen3.5 2B, used for coding", "role": CODER, "memoryGb": 2.5, "quant": "Q4_K_M"}

	def chain(self):
		from visionClaw.claw import backend
		return [backend.Backend(backend.DEDICATED, backend.Device("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 8148, 7000, True))]

	def devices(self):
		return self.chain()[0:1] and [self.chain()[0].device]

	def stopWhenIdle(self, cancel=None):
		self.stopped += 1


class Board:
	def __init__(self):
		self.jobs = []

	def begin(self, doing, activity="", cancel=None, doneText=""):
		job = types.SimpleNamespace(doing=doing, activity=[], setActivity=lambda text: job.activity.append(text))
		self.jobs.append(job)
		return job

	def end(self, job, said=True):
		job.ended = True


class Plugin:
	def __init__(self, folder):
		self.runtime = Runtime(folder)
		self.changes = changes.ChangeLog(os.path.join(folder, "changes.json"))
		self.undoers = {}
		self.board = Board()
		self.used = []
		self.answers = []
		self.questions = []

	def clawAsk(self, question, choices):
		self.questions.append(question)
		return self.answers.pop(0) if self.answers else 1

	def useEngine(self, engineDir, extraArgs=(), name=""):
		self.used.append((engineDir, list(extraArgs), name))


work = tempfile.mkdtemp(prefix="vc-engine-")
bundled = os.path.join(work, "addon", "engine")
data = os.path.join(work, "data")
os.makedirs(data)


def logsLeft():
	"""Log files the engine's test left in the engine folder of VisionClaw's data. Found inside NVDA on 2026-11-24: after
	"update the engine", data\\engine\\test.log stayed behind; it must go when the test ends, however it ends (CLAUDE.md:
	"Everything temporary is deleted when its job ends")."""
	folder = os.path.join(data, engines.FOLDER)
	return [name for name in os.listdir(folder) if name.lower().endswith(".log")] if os.path.isdir(folder) else []


def ship():
	"""The engine that came with VisionClaw, in the add-on's own folder engine; called again where a VisionClaw update
	brings it back after it was deleted."""
	os.makedirs(bundled, exist_ok=True)
	for name in ("vcengine.exe", "llama.dll", engines.LICENCE_FILE):
		open(os.path.join(bundled, name), "wb").write(b"\x00qwen35moe\x00")
	with open(os.path.join(bundled, engines.INFO), "w", encoding="utf-8") as f:
		json.dump({"build": 11435, "flags": list(engines.FLAGS) + [engines.VIDEO_FLAG], "kind": "vulkan", "arch": "x64"}, f)


ship()
conf = {"engineCheck": "manual", "engineLastCheck": ""}
plugin = Plugin(work)
keeper = plugin.engines = engineupdate.Keeper(plugin, bundled, data, lambda: conf)

# At NVDA's start: the one that came with VisionClaw; nothing is run, and the catalog asks this engine what it knows.
folder, extra, name = keeper.start()
check(folder == bundled and extra == [] and name == "llama.cpp build 11435" and not ran, (folder, extra, name, ran))
check(catalog.engineKnows == keeper.knows and keeper.knows("qwen35moe") and not keeper.knows("qwen4moe"), "what the engine knows")

# The tools.
tools = {}
engineupdate.register(plugin, lambda name, description, fn, fields=None, **options: tools.setdefault(name, (fn, options)),
	lambda description, **extra: dict(extra, description=description), None, lambda q: None, lambda q: None)
check(sorted(tools) == sorted(["engine_info", "check_engine", "engine_back", "get_ffmpeg", "remove_engine"]), sorted(tools))
check(tools["engine_info"][1].get("looks") and all(tools[n][1].get("changes") for n in tools if n != "engine_info"), "what looks, what changes")
check(plugin.undoers[changes.ENGINE] is engineupdate.undoEngine, "undo knows engine changes")
task = types.SimpleNamespace(request="update the engine", cancel=threading.Event(), check=lambda: None)
info = tools["engine_info"][0](task, asked="which engine do you use")
check("llama.cpp build 11435" in info and "came with VisionClaw" in info and "get FFmpeg for video" in info, info)

# A no before going online: nothing is read.
releases["engine"] = [{"tag_name": "b12651", "draft": False, "published_at": "2026-11-23T08:52:50Z", "assets": [asset(12651, ENGINE_ZIP)]}]
files[releases["engine"][0]["assets"][0]["browser_download_url"]] = ENGINE_ZIP
plugin.answers = [1]
answer = tools["check_engine"][0](task, asked="update the engine")
check("did not go online" in answer and not asked, (answer, asked))
check("llama.cpp's own page on GitHub" in plugin.questions[-1] and "Nothing about you" in plugin.questions[-1], plugin.questions[-1])

# Yes to going online, no to the download: the list is read, nothing is downloaded.
plugin.answers = [0, 1]
answer = tools["check_engine"][0](task, asked="update the engine")
check(asked == [engines.RELEASES_URL] and "not now" in answer and "12651 is available" in answer, (asked, answer))
check("1216 builds older" in plugin.questions[-1] and "Qwen3.5 2B" in plugin.questions[-1] and "describe a small picture" in plugin.questions[-1], plugin.questions[-1])
check(conf["engineLastCheck"], "the time of the look is kept")

# Yes and yes: downloaded, checked, tested with the user's model, used; and the engine it replaces, the one that came with
# VisionClaw, is deleted (the owner, 2026-11-24: "Yes, delete it too"), which the question before the download said.
asked.clear()
plugin.answers = [0, 0]
answer = tools["check_engine"][0](task, asked="update the engine")
newFolder = os.path.join(data, engines.FOLDER, "b12651")
check("the engine it replaces is deleted" in plugin.questions[-1] and "llama.cpp build 11435 that came with VisionClaw." in
	plugin.questions[-1] and "There is then no older engine to go back to" in plugin.questions[-1], plugin.questions[-1])
check("now uses llama.cpp build 12651" in answer and "Tested here" in answer and "switch back" not in answer, answer)
check("The engine it replaces was deleted, since it is no longer needed: llama.cpp build 11435 that came with VisionClaw" in answer
	and "There is now no older engine to go back to" in answer and "update the engine" in answer, answer)
check(not os.path.exists(bundled) and os.listdir(os.path.dirname(bundled)) == [], f"the engine that came with VisionClaw is gone, whole: {answer}")
check(os.path.isfile(os.path.join(newFolder, engines.EXE)) and not os.path.exists(os.path.join(newFolder, "llama-server.exe")), "the server is vcengine.exe")
check(os.path.isfile(os.path.join(newFolder, engines.LICENCE_FILE)), "llama.cpp's licence goes with the copy")
check(not os.path.exists(os.path.join(newFolder, "llama-cli.exe")) and os.path.isfile(os.path.join(newFolder, "llama-cli-impl.dll")), "every DLL, no other program")
record = engines.readInfo(newFolder)
check(record["build"] == 12651 and record["sha256"] and "Tested here" in record["tested"] and engines.VIDEO_FLAG in record["flags"], record)
check(set(record["files"]) >= {"vcengine.exe", "mtmd.dll", "ggml-vulkan.dll"}, record["files"])
check(not os.listdir(os.path.join(data, engines.FOLDER, engines.DOWNLOADS)), "the download is not kept")
check(plugin.used[-1][0] == newFolder and plugin.used[-1][2] == "llama.cpp build 12651", plugin.used)
check(started and started[0][0].endswith(".incoming-b12651") and started[0][2], f"tested with the model that sees, before it was used: {started}")
check(not logsLeft(), f"the log the engine wrote in its test is taken away once the test passed: {logsLeft()}")
check(plugin.runtime.stopped == 1, "the models were unloaded for the test")
check(("vcengine.exe", ("--help",)) in ran and ("vcengine.exe", ("--list-devices",)) in ran, ran)
check(keeper.using()["build"] == 12651, "the newest is used")
change = plugin.changes.pending()[0]
check(change["setting"] == changes.ENGINE + "llama.cpp" and change["from"] == "bundled" and change["to"] == "b12651", change)
check("llama.cpp build 12651" in keeper.infoText() and "Also on this computer" not in keeper.infoText(), keeper.infoText())
check("FFmpeg" in answer and "get FFmpeg for video" in answer, "said how to get FFmpeg")

# Nothing newer: said so.
plugin.answers = [0]
check("newest build" in tools["check_engine"][0](task, asked="is the engine up to date"), "the newest")
# Nothing is left to go back to: said so, and nothing is changed.
check("no other engine" in tools["engine_back"][0](task, asked="switch back to the older engine"), "nothing to go back to")
# Said where a model starts on no choice (runtime.startFailed, S5): no older engine here, so none is named.
check(keeper.olderName() == "", keeper.olderName())
back = engineupdate.undoEngine(plugin, dict(change, time=1.0), lambda q: plugin.questions.append(q))
check("not on this computer any more" in back and "Nothing was changed" in back and keeper.using()["build"] == 12651, back)
# A VisionClaw update brings the engine that came with it again; "undo that" goes back to it.
ship()
# With the engine that came with VisionClaw back, it is the older engine named after a model that did not start.
check(keeper.olderName() == "llama.cpp build 11435 that came with VisionClaw", keeper.olderName())

# Read back: where the record of engines does not choose the engine gone back to, "undo that" says so and the change stays.
realUndoSave = keeper._saveState
keeper._saveState = lambda state: None
back = engineupdate.undoEngine(plugin, change, lambda q: plugin.questions.append(q))
keeper._saveState = realUndoSave
check("read again" in back and "stays on the list" in back and plugin.changes.pending()[0]["time"] == change["time"], back)
keeper.apply(keeper.using())
# "Undo that": back to the one that came with VisionClaw, after a question.
back = engineupdate.undoEngine(plugin, change, lambda q: plugin.questions.append(q))
check("llama.cpp build 11435 again" in back and plugin.used[-1][0] == bundled and keeper.using()["bundled"], back)
check("Go back from llama.cpp build 12651 to llama.cpp build 11435?" in plugin.questions[-1], plugin.questions[-1])
check(not plugin.changes.pending() or plugin.changes.pending()[0]["time"] != change["time"], "marked undone")
# Nothing older than it to go back to.
check("no other engine" in tools["engine_back"][0](task, asked="switch back to the older engine"), "nothing before")
# A newer build is used again only when asked: the pin stays.
check(keeper.using()["bundled"], "the user's choice stays")

# A build that fails the test: not used, not kept, not offered again.
releases["engine"] = [{"tag_name": "b12700", "draft": False, "published_at": "2026-11-24T08:00:00Z", "assets": [asset(12700, ENGINE_ZIP)]}] + releases["engine"]
files[releases["engine"][0]["assets"][0]["browser_download_url"]] = ENGINE_ZIP
says["build"] = 12651  # it says it is another build
plugin.answers = [0, 0]
answer = tools["check_engine"][0](task, asked="update the engine")
check("did not pass VisionClaw's test" in answer and "not build 12700" not in answer and "build 12651, not 12700" in answer, answer)
check(not os.path.exists(os.path.join(data, engines.FOLDER, "b12700")) and keeper.using()["bundled"], "nothing of it is kept")
check(os.path.isfile(os.path.join(newFolder, engines.EXE)) and os.path.isfile(os.path.join(bundled, engines.EXE)),
	"a build that fails its test deletes no older engine")
check("12700" in keeper._state()["failed"], keeper._state())
_using, found = keeper.lookEngine()
check(found is None or found["build"] != 12700, "a failed build is not offered again")
# A build whose help lacks an option VisionClaw starts it with fails too; and one whose answer leaves the form.
for broke, word in ((lambda: says.update(help=HELP.replace("--fit X", "")), "--fit"), (lambda: setattr(FakeEngine, "answer", "Yes!"), "form")):
	build = 12800 + len(keeper._state()["failed"])
	releases["engine"] = [{"tag_name": f"b{build}", "draft": False, "published_at": "2026-11-25T08:00:00Z", "assets": [asset(build, ENGINE_ZIP)]}]
	files[releases["engine"][0]["assets"][0]["browser_download_url"]] = ENGINE_ZIP
	says.update(build=build, help=HELP)
	FakeEngine.answer = '{"answer": "yes"}'
	broke()
	plugin.answers = [0, 0]
	answer = tools["check_engine"][0](task, asked="update the engine")
	check("did not pass" in answer and word in answer, (word, answer))
	check(not os.path.exists(os.path.join(data, engines.FOLDER, f"b{build}")), f"{word}: nothing kept")
	check(not logsLeft(), f"{word}: the test's log is taken away when the test fails too: {logsLeft()}")
says["help"] = HELP
FakeEngine.answer = '{"answer": "yes"}'

# Stopped while it downloads: nothing changed, and the build is not counted as failed.
build = 12900
releases["engine"] = [{"tag_name": f"b{build}", "draft": False, "published_at": "2026-11-26T08:00:00Z", "assets": [asset(build, ENGINE_ZIP)]}]
files[releases["engine"][0]["assets"][0]["browser_download_url"]] = ENGINE_ZIP
says["build"] = build
stopDownload["now"] = True
plugin.answers = [0, 0]
answer = tools["check_engine"][0](task, asked="update the engine")
stopDownload["now"] = False
check("You stopped it" in answer and str(build) not in keeper._state()["failed"], answer)
check(os.path.isfile(os.path.join(newFolder, engines.EXE)), "a stopped update deletes no older engine")
# VisionClaw cleans up after itself (CLAUDE.md): stopped while the new engine is tested, by the request's own stop and not the
# download's, nothing half unpacked is left in the engine's folder.
from visionClaw.claw import task as taskForEngine  # noqa: E402
realEngineTest = keeper._test


def stoppedInTest(*args, **options):
	raise taskForEngine.Cancelled()


keeper._test = stoppedInTest
plugin.answers = [0, 0]
try:
	tools["check_engine"][0](task, asked="update the engine")
	raise AssertionError("the stop was not passed on")
except taskForEngine.Cancelled:
	pass
keeper._test = realEngineTest
check(not [name for name in os.listdir(os.path.join(data, engines.FOLDER)) if name.startswith(engines.INCOMING)],
	f"a stop during the test leaves nothing half unpacked: {os.listdir(os.path.join(data, engines.FOLDER))}")
check(os.path.isfile(os.path.join(newFolder, engines.EXE)), "a stop during the test deletes no older engine")
# Stopped while the model answers through the new engine, after the engine had written its log: the log goes too.
FakeEngine.answer = None
plugin.answers = [0, 0]
answer = tools["check_engine"][0](task, asked="update the engine")
FakeEngine.answer = '{"answer": "yes"}'
check("You stopped it" in answer and str(build) not in keeper._state()["failed"], answer)
check(not logsLeft(), f"a stop during the test takes the test's log away: {logsLeft()}")
# The request's own stop, while the model answers: the log goes all the same.


def stoppedInChat(self, *args, **options):
	raise taskForEngine.Cancelled()


realChat = FakeEngine.chat
FakeEngine.chat = stoppedInChat
plugin.answers = [0, 0]
try:
	tools["check_engine"][0](task, asked="update the engine")
	raise AssertionError("the stop was not passed on")
except taskForEngine.Cancelled:
	pass
FakeEngine.chat = realChat
check(not logsLeft(), f"the request's own stop during the test takes the test's log away: {logsLeft()}")


def plant(build):
	"""A downloaded engine as an older VisionClaw kept it: its folder with the engine and engine.json."""
	folder = os.path.join(data, engines.FOLDER, f"b{build}")
	os.makedirs(folder, exist_ok=True)
	open(os.path.join(folder, engines.EXE), "wb").write(b"exe " * 1000)
	with open(os.path.join(folder, engines.INFO), "w", encoding="utf-8") as f:
		json.dump({"build": build, "flags": list(engines.FLAGS)}, f)
	return folder


# Now it works: build 12900 is used, and every older engine is deleted, the one that came with VisionClaw too, without
# another question (the owner, 2026-11-24: "delete the old llama engine because it is no longer needed", and "Yes, delete
# it too"); the question before the download said so. 12651 is in use, and 12500 was left by an older VisionClaw.
keeper.pinTo(keeper.all()[0])
oldFolder = plant(12500)
check(keeper.using()["build"] == 12651 and [e["build"] for e in keeper.all()] == [12651, 12500, 11435], [e["build"] for e in keeper.all()])
plugin.answers = [0, 0]
questionsBefore = len(plugin.questions)
answer = tools["check_engine"][0](task, asked="update the engine")
check(len(plugin.questions) == questionsBefore + 2, f"no question besides going online and the download: {plugin.questions[questionsBefore:]}")
check("the engines it replaces are deleted" in plugin.questions[-1] and "llama.cpp build 12651, llama.cpp build 12500 and "
	"llama.cpp build 11435 that came with VisionClaw." in plugin.questions[-1] and "switch back" not in plugin.questions[-1],
	plugin.questions[-1])
check("now uses llama.cpp build 12900" in answer and keeper.using()["build"] == 12900, answer)
check("The engines it replaces were deleted, since they are no longer needed: llama.cpp build 12651, llama.cpp build 12500 "
	"and llama.cpp build 11435 that came with VisionClaw; that made" in answer and "MB free" in answer
	and "There is now no older engine to go back to" in answer, answer)
check(keeper._state()["pinned"] == "", "a new build is used once it is here")
everything = keeper.all()
check([e["build"] for e in everything] == [12900], [e["build"] for e in everything])
check(not os.path.exists(newFolder) and not os.path.exists(oldFolder) and not os.path.exists(bundled), "every old engine is gone")
check(not [name for name in os.listdir(os.path.join(data, engines.FOLDER)) if name.startswith(engines.LEAVING)]
	and os.listdir(os.path.dirname(bundled)) == [], f"nothing of them is left: {os.listdir(os.path.join(data, engines.FOLDER))}")
check(os.path.isfile(os.path.join(data, engines.FOLDER, "b12900", engines.LICENCE_FILE)), "the licence still goes with the copy")
check(plugin.used[-1][0] == os.path.join(data, engines.FOLDER, "b12900"), "the models run with the new one before the old ones go")
check(engines.spare(everything, keeper.using()) == [], "nothing old is left to offer for removal")
update = plugin.changes.pending()[0]
check(update["from"] == "b12651" and update["to"] == "b12900", update)
# "Undo that" after a VisionClaw update brought the engine that came with it again: the engine before was deleted, so that one
# is offered instead, and the question says so.
ship()
back = engineupdate.undoEngine(plugin, update, lambda q: plugin.questions.append(q))
check("was deleted when the newer one came" in plugin.questions[-1]
	and "Go back from llama.cpp build 12900 to llama.cpp build 11435 instead?" in plugin.questions[-1], plugin.questions[-1])
check("llama.cpp build 11435 again" in back and keeper.using()["bundled"] and plugin.used[-1][0] == bundled, back)
check(not plugin.changes.pending() or plugin.changes.pending()[0]["time"] != update["time"], "marked undone")
keeper.pinTo(keeper.all()[0])
check(keeper.using()["build"] == 12900, "forward again")
# Read back (CLAUDE.md, "One small thing, then check it"): where the record of engines could not be written, going back is
# not said to be done, and nothing is put on the list of changes for "undo that".
from visionClaw.claw.tools import ToolError  # noqa: E402
realSaveState, keptChanges = keeper._saveState, len(plugin.changes.pending())
keeper._saveState = lambda state: None
try:
	answer = tools["engine_back"][0](task, asked="switch back to the older engine")
except ToolError as e:
	answer = "refused: " + str(e)
keeper._saveState = realSaveState
check(answer.startswith("refused: ") and "llama.cpp build 12900" in answer and "read again" in answer, answer)
check(len(plugin.changes.pending()) == keptChanges, "nothing to undo was recorded")
keeper.apply(keeper.using())
# Going back by words, and forward again by asking for the newest.
plugin.answers = []
answer = tools["engine_back"][0](task, asked="switch back to the older engine")
check("llama.cpp build 11435 again" in answer and keeper.using()["bundled"], answer)
keeper.pinTo(keeper.all()[0])
check(keeper.using()["build"] == 12900 and keeper._state()["pinned"] == "", "forward again")

# Removing: only VisionClaw's own engine folder and the add-on's own folder engine; nothing elsewhere, even where it is called
# the one that came with VisionClaw.
outside = os.path.join(work, "elsewhere")
otherShipped = os.path.join(work, "other", "engine")
for folder in (outside, otherShipped):
	os.makedirs(folder)
	open(os.path.join(folder, engines.EXE), "wb").write(b"exe")
check(keeper.remove([{"dir": outside, "bundled": False}, {"dir": otherShipped, "bundled": True, "build": 1}]) == 0
	and os.path.isfile(os.path.join(outside, engines.EXE)) and os.path.isfile(os.path.join(otherShipped, engines.EXE)), "only its own")
spareFolder = plant(12651)
# A folder Windows will not let go of is still there afterwards, whole: said so, and not said to be removed, nor to have freed
# room (the audit of 2026-11-23: "Removed" was said whatever the disk showed).
import shutil as realShutil  # noqa: E402
realRmtree, realSetAside = realShutil.rmtree, engineupdate._setAside


def refused(folder):
	raise PermissionError("in use")


engineupdate._setAside = refused
try:
	answer = tools["remove_engine"][0](task, asked="remove all the old engines")
finally:
	engineupdate._setAside = realSetAside
check("could not be removed" in answer and "are still there" in answer and "Removed" not in answer and "MB free" not in answer
	and [e["build"] for e in keeper.all()] == [12900, 12651, 11435] and os.path.isfile(os.path.join(spareFolder, engines.EXE))
	and os.path.isfile(os.path.join(bundled, engines.EXE)), answer)
# Set aside, and a file of it still in use (as a running program holds it): it is no engine any more, said to be removed with
# the rest at the next start, no room is said to be free, and what is left is swept when VisionClaw starts.
realShutil.rmtree = lambda *args, **options: None
try:
	answer = tools["remove_engine"][0](task, asked="remove the old engines")
finally:
	realShutil.rmtree = realRmtree
leftOver = os.path.join(data, engines.FOLDER, engines.LEAVING + "b12651")
shippedLeft = os.path.join(os.path.dirname(bundled), engines.LEAVING + "engine")
check("Removed llama.cpp build 12651 and llama.cpp build 11435 that came with VisionClaw" in answer and "next time NVDA starts"
	in answer and "MB free" not in answer and [e["build"] for e in keeper.all()] == [12900] and os.path.isdir(leftOver)
	and os.path.isdir(shippedLeft), answer)
keeper.start()
check(not os.path.exists(leftOver) and not os.path.exists(shippedLeft) and [e["build"] for e in keeper.all()] == [12900],
	"what was left is swept at the next start")
check("the only engine on this computer" in tools["remove_engine"][0](task, asked="remove the old engines"), "nothing old here")
plant(12651)
check(engines.removedText([], 0, [{"build": 5}]).startswith("Nothing was removed") and "MB free" not in engines.removedText([{"build": 7}], 0)
	and "which made 3 MB free" in engines.removedText([{"build": 7}], 3 * 2 ** 20)
	and "llama.cpp build 7" in engines.removedText([{"build": 7}], 2 ** 20, [{"build": 5}]) and "llama.cpp build 5 could not be removed" in
	engines.removedText([{"build": 7}], 2 ** 20, [{"build": 5}]), "what is said is made from what the disk showed")
answer = tools["remove_engine"][0](task, asked="remove all the old engines")
check("Removed llama.cpp build 12651" in answer and "MB free" in answer and [e["build"] for e in keeper.all()] == [12900], answer)

# FFmpeg: looked for after a question, downloaded after a second one, checked, kept; the engine is told where it is.
ffName = FF_ROOT[:-1] + ".zip"
import hashlib  # noqa: E402
ffAsset = {"name": ffName, "size": len(FF_ZIP), "digest": "sha256:" + hashlib.sha256(FF_ZIP).hexdigest(),
	"browser_download_url": f"https://github.com/{ffmpeg.REPO}/releases/download/autobuild-2026-11-23-12-43/{ffName}"}
releases["ffmpeg"] = [{"tag_name": "autobuild-2026-11-23-12-43", "draft": False, "published_at": "2026-11-23T12:44:41Z", "assets": [ffAsset]}]
files[ffAsset["browser_download_url"]] = FF_ZIP
# FFmpeg's sizes must pass its own limits: a stand-in this small would be refused, so the limit is lowered for the test.
ffmpeg.MIN_BYTES = 1
# Read back (CLAUDE.md, "One small thing, then check it"): where the engine's folder, read again, does not have the new
# FFmpeg, that is said, and nothing is put on the list of changes.
realFfmpegs, recordedBefore = keeper.ffmpegs, len(plugin.changes.pending())
keeper.ffmpegs = lambda: []
plugin.answers = [0, 0]
answer = tools["get_ffmpeg"][0](task, asked="get ffmpeg for video")
keeper.ffmpegs = realFfmpegs
check("read again" in answer and "is ready" not in answer and len(plugin.changes.pending()) == recordedBefore, answer)
realShutil.rmtree(os.path.join(data, engines.FOLDER, ffmpeg.FOLDER, "n9.0.2-62-gac1c6e003f"))
plugin.answers = [0, 0]
answer = tools["get_ffmpeg"][0](task, asked="get ffmpeg for video")
ffFolder = os.path.join(data, engines.FOLDER, ffmpeg.FOLDER, "n9.0.2-62-gac1c6e003f")
check("FFmpeg 9.0.2 is ready" in answer and os.path.isfile(os.path.join(ffFolder, "ffmpeg.exe")), answer)
check(not os.path.exists(os.path.join(ffFolder, "ffplay.exe")) and os.path.isfile(os.path.join(ffFolder, "LICENSE.txt")), "only what the engine needs")
check("Lesser General Public License" in plugin.questions[-1] and "PATH is not changed" in plugin.questions[-1], plugin.questions[-1])
check(plugin.used[-1][1] == [engines.VIDEO_FLAG, ffFolder], f"the engine is told where FFmpeg is: {plugin.used[-1]}")
check(len(keeper.ffmpegs()) == 1 and "FFmpeg 9.0.2" in keeper.infoText(), keeper.infoText())
# With FFmpeg here, looking for a newer engine reads FFmpeg's list too and says it is the newest.
plugin.answers = [0]
answer = tools["check_engine"][0](task, asked="update the engine")
check("FFmpeg-Builds' list" in plugin.questions[-1] and "newest build VisionClaw offers of FFmpeg" in answer, (plugin.questions[-1], answer))
# A GPL build is not kept.
says["ffmpeg"] = says["ffmpeg"].replace("--enable-shared", "--enable-gpl")
releases["ffmpeg"][0]["assets"][0] = dict(ffAsset, name=ffName.replace("62-g", "63-g"),
	browser_download_url=ffAsset["browser_download_url"].replace("62-g", "63-g"))
files[releases["ffmpeg"][0]["assets"][0]["browser_download_url"]] = zipped([n.replace("62-g", "63-g") for n in FF_NAMES])
says["ffmpeg"] = says["ffmpeg"].replace("62-g", "63-g")
releases["ffmpeg"][0]["assets"][0]["size"] = len(files[releases["ffmpeg"][0]["assets"][0]["browser_download_url"]])
releases["ffmpeg"][0]["assets"][0]["digest"] = "sha256:" + hashlib.sha256(files[releases["ffmpeg"][0]["assets"][0]["browser_download_url"]]).hexdigest()
plugin.answers = [0, 0]
answer = tools["get_ffmpeg"][0](task, asked="update ffmpeg")
check("was not kept" in answer and "LGPL" in answer and len(keeper.ffmpegs()) == 1, answer)
# "Undo that" for FFmpeg where its folder stays: said so, and the change is not marked as put back. (The success of the
# undo is the same sentence as the tool's removal below, and was not run on its own.)
stayChange = {"what": "ffmpeg", "to": os.path.basename(ffFolder), "time": 123.0}
engineupdate._setAside = refused
try:
	answer = engineupdate.undoEngine(plugin, stayChange, lambda q: plugin.questions.append(q))
finally:
	engineupdate._setAside = realSetAside
check("could not be taken away" in answer and "still there" in answer and keeper.ffmpegs(), answer)
# Removed after a question; the engine is told it has no FFmpeg.
engineupdate._setAside = refused
try:
	answer = tools["remove_engine"][0](task, asked="remove ffmpeg")
finally:
	engineupdate._setAside = realSetAside
check("could not be removed" in answer and "is still there" in answer and "Removed" not in answer and keeper.ffmpegs(), answer)
answer = tools["remove_engine"][0](task, asked="remove ffmpeg")
check("Removed FFmpeg 9.0.2" in answer and not keeper.ffmpegs() and plugin.used[-1][1] == [], answer)

# Without a model downloaded to test a new engine with, the one that came with VisionClaw stays, and the question says why;
# the downloaded engine it replaces is deleted all the same.
ship()
plugin.runtime.entry = lambda role: None
check(not keeper.ffmpegs() and [e["build"] for e in keeper.all()] == [12900, 11435], [e["build"] for e in keeper.all()])
releases["engine"] = [{"tag_name": "b13100", "draft": False, "published_at": "2026-11-27T08:00:00Z", "assets": [asset(13100, ENGINE_ZIP)]}]
files[releases["engine"][0]["assets"][0]["browser_download_url"]] = ENGINE_ZIP
says["build"] = 13100
plugin.answers = [0, 0]
answer = tools["check_engine"][0](task, asked="update the engine")
del plugin.runtime.entry
check("no model is downloaded yet" in plugin.questions[-1] and "not leave clutter behind: llama.cpp build 12900." in plugin.questions[-1]
	and "Since no model is downloaded to test it with, the engine that came with VisionClaw, llama.cpp build 11435, stays"
	in plugin.questions[-1], plugin.questions[-1])
check("now uses llama.cpp build 13100" in answer and "not tested with a model" in answer and "The engine it replaces was deleted, "
	"since it is no longer needed: llama.cpp build 12900" in answer and "came with VisionClaw, llama.cpp build 11435, stays" in answer,
	answer)
check([e["build"] for e in keeper.all()] == [13100, 11435] and os.path.isfile(os.path.join(bundled, engines.EXE)), keeper.all())

# The daily look, only with the daily choice.
keeper.startLater()
check(keeper._timer is None, "only when asked, unless the user chose the daily look")
conf["engineCheck"], conf["engineLastCheck"] = "auto", ""
keeper.startLater()
check(keeper._timer is not None, "the daily look is set")
keeper.stop()

# What NVDA closing in the middle of an update leaves is swept when VisionClaw starts: only folders of its own prefix, in
# its own engine folder and its FFmpeg folder; the engines and FFmpeg that are kept stay.
leftEngine = os.path.join(data, engines.FOLDER, engines.INCOMING + "b13000")
leftFfmpeg = os.path.join(data, engines.FOLDER, ffmpeg.FOLDER, engines.INCOMING + "9.1")
# And what a deletion left where a file was still in use, in both folders.
leftOld = os.path.join(data, engines.FOLDER, engines.LEAVING + "b12000")
leftOldFfmpeg = os.path.join(data, engines.FOLDER, ffmpeg.FOLDER, engines.LEAVING + "n8.0")
for folder in (leftEngine, leftFfmpeg, leftOld, leftOldFfmpeg):
	os.makedirs(folder)
	open(os.path.join(folder, "half.dll"), "wb").write(b"x")
# And the log of a test NVDA closed in the middle of, as the owner's computer had it on 2026-11-24 (about 5 KB).
with open(os.path.join(data, engines.FOLDER, "test.log"), "w", encoding="utf-8") as f:
	f.write("load_tensors: offloaded 33/33 layers to GPU\n" * 100)
keptBefore = [item["dir"] for item in keeper.all()]
keeper.start()
check(not any(os.path.exists(f) for f in (leftEngine, leftFfmpeg, leftOld, leftOldFfmpeg)), "what a stopped update or deletion left is swept at start")
check(not logsLeft(), f"the log a test left when NVDA closed in its middle is swept at start: {logsLeft()}")
check([item["dir"] for item in keeper.all()] == keptBefore, "the engines that are kept stay")

import shutil  # noqa: E402
shutil.rmtree(work, ignore_errors=True)
print("test_engine_update: all checks passed")
print("OK")
