# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The models in Janas's own format (claw/catalog.py), and a model that runs in Janas-LLM beside models in llama.cpp
(claw/runtime.py), with stand-in engines: nothing is started, downloaded or read from the internet."""
import copy
import os
import tempfile

import harness  # noqa: F401
from visionClaw.claw import backend, catalog, enginekinds, fitcheck, gguf, janas, janasbuilds
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.claw.runtime import EYES, ModelRuntime
from visionClaw.engine import EngineError

GB = 2 ** 30

# --- The models in Janas's own format.
assert janasbuilds.REPO.split("/")[0] in catalog.JANAS_PUBLISHERS == ("prabanta-dev",)
assert list(janasbuilds.BUILDS) == ["14.7 GB", "19.1 GB"], "no build below the owner's floor"
assert [(e["id"], e["role"]) for e in catalog.JNS] == [
	("qwen4-35b-a3b-lamq-147gb", VISION), ("qwen4-35b-a3b-lamq-147gb-coder", CODER),
	("qwen4-35b-a3b-lamq-191gb", VISION), ("qwen4-35b-a3b-lamq-191gb-coder", CODER)]
for entry in catalog.JNS:
	assert catalog.checkEntry(entry) == entry and catalog.isJns(entry)
	assert not catalog.suggestable(entry) and catalog.loadedInputs(entry) == ("text",)
	assert "shinmegamiboson" not in str(entry)
	assert "text only" in catalog.inputsText(entry)
# Never from a fetched list, another publisher, or changed in anything; and never in the list older versions read.
for change in ({"id": "qwen4-other"}, {"source": "someone/x"}, {"memoryGb": 5.0}, {"engine": "other"}, {"licence": "MIT"}):
	try:
		catalog.checkEntry(dict(catalog.JNS[0], **change))
		raise AssertionError(change)
	except ValueError:
		pass
other = copy.deepcopy(catalog.JNS[0])
other.pop("engine")
other["files"][0]["url"] = other["files"][0]["url"].replace("prabanta-dev", "shinmegamiboson")
try:
	catalog.checkEntry(other)
	raise AssertionError("a .jns file of another publisher was taken")
except ValueError:
	pass
entries, _new, refused, _day = catalog.readList(
	{"format": catalog.LIST_FORMAT, "updated": "2026-12-21", "models": [dict(catalog.JNS[0], id="qwen4-new")]}, "9.9")
assert entries == [] and refused == 1
assert not [e for e in catalog.publishedList()["models"] if "jns" in str(e)]
names = [e["id"] for e in catalog.withJns() if e["role"] == VISION]
assert names.index("qwen4-35b-a3b-lamq-147gb") > names.index("qwen4-35b-a3b") and len(names) == len(set(names))
fit = fitcheck.check(catalog.JNS[0], fitcheck.machine(31.3, []))
assert 24 <= fit.reads[0] <= fit.reads[1] <= 35 and fit.wait[0] > 50 and "before the first word" in fitcheck.label(fit)


# --- A runtime with stand-in engines on a made-up computer.
class FakeEngine:
	started = []
	fail = ""

	def __init__(self):
		self.kind, self.engineDir, self.present = enginekinds.LLAMA, "llama", True
		self.modelPath, self.context, self.running, self.asked = None, 0, False, []

	def useDir(self, engineDir, extraArgs=(), kind=None):
		self.stop()
		self.engineDir, self.kind = engineDir, kind or self.kind

	def ensure(self, model, mmproj, args, context, env=None):
		if self.running and (self.modelPath, self.context) == (model, context):
			return
		FakeEngine.started.append((self.kind.ident, os.path.basename(model), bool(mmproj), list(args), context, dict(env or {})))
		if FakeEngine.fail == self.kind.ident:
			raise EngineError("it ended while it opened the model")
		self.modelPath, self.context, self.running = model, context, True

	def stop(self):
		self.running, self.modelPath, self.context = False, None, 0

	def chat(self, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None):
		self.asked.append(messages)
		return f"{self.kind.ident} {os.path.basename(self.modelPath)}"


CARD = backend.Device("Vulkan0", "A card", 8151, 7000, True)
PICTURE = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:"}}, {"type": "text", "text": "What is it?"}]}]
WORDS = [{"role": "user", "content": "Hello"}]


def world(installed, settings, free=25.0, devices=(CARD,), here=True, opens=None, gpu=True):
	class Models(catalog.Catalog):
		def isInstalled(self, entry):
			return entry["id"] in installed
	run = ModelRuntime("llama", Models("C:\\models"), lambda: dict(
		{"backend": "auto", "visionModel": "", "coderModel": "", "sideBySide": True}, **settings), lambda: world.free, {})
	world.free = free
	run.engines = {slot: FakeEngine() for slot in run.engines}
	run._devices = list(devices)
	run.devices = lambda refresh=False: list(devices)
	FakeEngine.started, FakeEngine.fail = [], ""
	if here:
		run.useJanas({"version": "v2026.12.16", "dir": "janasdir"}, "C:\\data\\engine", gpu=gpu, opens=opens)
	return run


gguf.expertBytes = lambda path: int(20.4 * GB)
QWEN4 = {"visionModel": "qwen4-35b-a3b", "coderModel": "qwen4-35b-a3b-coder"}
BOTH = {"qwen4-35b-a3b", "qwen4-35b-a3b-coder", "qwen3.5-2b", "qwen3.5-2b-coder"}

# Nothing changes where the user did not choose Janas, also with Janas here.
run = world(BOTH, QWEN4)
assert run.chat(VISION, WORDS, 10).startswith("llama Qwen4") and run.chat(VISION, PICTURE, 10).startswith("llama Qwen4")
assert all(kind == "llama" for kind, *_rest in FakeEngine.started)

# Chosen: Qwen 4 plans and writes in Janas, one model for both jobs; a picture goes to the small model that sees, in
# llama.cpp, and Qwen 4 stays loaded.
run = world(BOTH, dict(QWEN4, engineKind="janas"))
assert run.oneModel() and run.chat(VISION, WORDS, 10).startswith("janas Qwen4") and run.chat(CODER, WORDS, 10).startswith("janas Qwen4")
kind, model, mmproj, args, context, env = FakeEngine.started[0]
assert len(FakeEngine.started) == 1 and not mmproj and context == 16384 and "--no-web" in args and "--no-gpu" not in args
assert float(args[args.index("--cache") + 1]) <= 25 - janas.LEFT_GB and env["JANAS_CACHE_DIR"].startswith("C:\\data\\engine\\janas")
assert run.describe(b"x", "What is it?", 10).startswith("llama Qwen3.5-2B") and run.engines[VISION].running
assert FakeEngine.started[-1][2] is True and run.engines[EYES].running
text = run.whereText()
assert "in Janas-LLM v2026.12.16" in text and "model for pictures" in text
about = run.aboutText()
assert "runs in Janas-LLM v2026.12.16" in about and "Questions about pictures go to Qwen3.5 2B" in about
assert run.contextCeiling(VISION) == 16384  # what the catalog gives this model
run.stop()
assert not any(engine.running for engine in run.engines.values())

# The user goes back: the next request runs in llama.cpp again, and nothing is left of Janas.
settings = dict(QWEN4, engineKind="janas")
run = world(BOTH, settings)
run._settings = lambda: dict({"backend": "auto", "sideBySide": True}, **settings)
run.chat(VISION, WORDS, 10)
settings["engineKind"] = "llama"
assert run.chat(VISION, WORDS, 10).startswith("llama Qwen4") and run.engines[VISION].kind is enginekinds.LLAMA
# A newer llama.cpp leaves a model in Janas where it is, and is used by the next one in llama.cpp.
settings["engineKind"] = "janas"
run.chat(VISION, WORDS, 10)
run.useEngine("newer llama", ("--x",), "llama.cpp build 2")
assert run.engines[VISION].running and run.engines[EYES].engineDir == "newer llama"
settings["engineKind"] = "llama"
run.chat(VISION, WORDS, 10)
assert run.engines[VISION].engineDir == "newer llama"

# A model that is no mixture of experts, and a file Janas said it cannot open, stay in llama.cpp.
run = world({"qwen3.5-2b", "qwen3.5-2b-coder"}, {"visionModel": "qwen3.5-2b", "coderModel": "qwen3.5-2b-coder", "engineKind": "janas"})
assert run.chat(VISION, WORDS, 10).startswith("llama")
run = world(BOTH, dict(QWEN4, engineKind="janas"), opens=lambda path: False)
assert run.chat(VISION, WORDS, 10).startswith("llama")

# No other model that sees: Qwen 4 itself is loaded in llama.cpp for the picture, and they take turns.
run = world({"qwen4-35b-a3b", "qwen4-35b-a3b-coder"}, dict(QWEN4, engineKind="janas"), free=6.0)
world.free = 25.0
run.chat(VISION, WORDS, 10)
assert run.chat(VISION, PICTURE, 10).startswith("llama Qwen4") and not run.engines[VISION].running
# The model for pictures the user chose is taken, else the largest that can stay beside it.
three = BOTH | {"qwen3.5-4b", "qwen3.5-9b"}
assert world(three, dict(QWEN4, engineKind="janas")).eyes()["id"] == "qwen3.5-4b"
assert world(three, dict(QWEN4, engineKind="janas", picturesModel="qwen3.5-2b")).eyes()["id"] == "qwen3.5-2b"

# A model in Janas's own format: always in Janas, whatever the choice; without a model that sees, a picture is refused in
# words; without Janas, that is said with the words that get it.
LAMQ = {"visionModel": "qwen4-35b-a3b-lamq-147gb", "coderModel": "qwen4-35b-a3b-lamq-147gb-coder"}
run = world(set(LAMQ.values()), LAMQ)
assert run.chat(VISION, WORDS, 10) == "janas qwen4-35b-a3b-lamq-14.7.jns" and run.oneModel()


def refused(call):
	try:
		call()
	except EngineError as e:
		return str(e)
	raise AssertionError("not refused")


assert "No model that sees pictures" in refused(lambda: run.chat(VISION, PICTURE, 10))
run = world(set(LAMQ.values()), LAMQ, here=False)
assert "get the Janas engine" in refused(lambda: run.chat(VISION, WORDS, 10)) and "which is not on this computer" in run.aboutText()
# It is never used unless the user chose it.
assert world(set(LAMQ.values()), {}).entry(VISION) is None

# The memory: too little even after the other models were unloaded ends in words, never in a start without a limit; an idle
# model beside it is unloaded where the experts do not all fit.
run = world(BOTH, dict(QWEN4, engineKind="janas"), free=5.0)
assert "too little memory" in refused(lambda: run.chat(VISION, WORDS, 10)) and FakeEngine.started == []
run = world(BOTH, dict(QWEN4, engineKind="janas"), free=12.0)
run.engines[CODER].running = True
run.chat(VISION, WORDS, 10)
assert not run.engines[CODER].running and FakeEngine.started[0][3][1] == "6.5"
# What does not start in Janas is said, and llama.cpp is not started by itself; no graphics chip is given up for it.
run = world(BOTH, dict(QWEN4, engineKind="janas"))
FakeEngine.fail = "janas"
said = refused(lambda: run.chat(VISION, WORDS, 10))
assert "use llama.cpp again" in said and [kind for kind, *_r in FakeEngine.started] == ["janas"] and not run._failed
run.markFailed(VISION)
assert not run._failed
# "Processor only", and a chip its own check refused: no graphics chip is given to it.
run = world(BOTH, dict(QWEN4, engineKind="janas", backend="cpu"))
run.chat(VISION, WORDS, 10)
assert "--no-gpu" in FakeEngine.started[0][3]
run = world(BOTH, dict(QWEN4, engineKind="janas"), gpu=False)
run.chat(VISION, WORDS, 10)
assert "--no-gpu" in FakeEngine.started[0][3] and "processor" in run.whereText()
# Taken away while it runs: its model runs in llama.cpp with the next request.
run.useJanas(None)
assert run.chat(VISION, WORDS, 10).startswith("llama")

# The files of the two builds on the disk: the block they share is counted and removed only with the last.
with tempfile.TemporaryDirectory() as folder:
	models = catalog.Catalog(folder)
	small = copy.deepcopy(catalog.JNS)
	assert models.missingBytes(small[0]) == 21740654592 + 926146560
	rows = [row for row in models._rows() if row["dir"] == "qwen4-35b-a3b-lamq-jns"]
	assert len(rows) == 2 and all(row["shared"] == ["qwen4-35b-a3b-lamq-mtp-q8.jns"] for row in rows)
# While the user waits, the engine is named where it is not llama.cpp.
from visionClaw.claw import llm  # noqa: E402
waits = llm.LLM.__new__(llm.LLM)
waits.runtime = type("Runtime", (), {"otherEngine": lambda self, role: "Janas-LLM", "loaded": lambda self, role: False, "entry": lambda self, role: None})()
assert waits.waiting(VISION).endswith("in Janas-LLM.") and waits.waiting(VISION).startswith("Starting the "), waits.waiting(VISION)

print("test_janas_runtime: all passed. OK")
