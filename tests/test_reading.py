# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What a model is given to read, fit to the model and to the context this computer holds for it (claw/reading.py,
claw/gguf.py; docs/PLAN-small-steps.md, part S2). Plain Python with made-up model files, a stand-in runtime and a
scripted model: no NVDA, no engine, no real model file.

  python tests/test_reading.py
"""
import json
import os
import shutil
import struct
import tempfile

import harness  # noqa: F401
from visionClaw.claw import agent, backend, gguf, llm as llmModule, orchestrator, planner, reading, runtime, tools
from visionClaw.claw import scratchpad, skills, lookup, worksheet
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION

FOLDER = tempfile.mkdtemp(prefix="vc-reading-")


def check(condition, what):
	if not condition:
		raise AssertionError(what)


# --- A GGUF file written by the test, in the layout of ggml's docs/gguf.md -------------------------------------------

def gString(text):
	data = text.encode("utf-8")
	return struct.pack("<Q", len(data)) + data


def gPair(key, kind, value):
	head = gString(key) + struct.pack("<I", kind)
	if kind == 8:
		return head + gString(value)
	if kind == 9:
		inner, items = value
		body = b"".join(gString(i) for i in items) if inner == 8 else b"".join(struct.pack("<i", i) for i in items)
		return head + struct.pack("<IQ", inner, len(items)) + body
	return head + struct.pack({4: "<I", 5: "<i", 6: "<f", 10: "<Q"}[kind], value)


def writeModel(name, pairs, version=3, magic=b"GGUF"):
	path = os.path.join(FOLDER, name)
	with open(path, "wb") as f:
		f.write(magic + struct.pack("<IQQ", version, 0, len(pairs)))
		for pair in pairs:
			f.write(gPair(*pair))
	return path


# The facts of Qwen3.5 9B Q4_K_M and Qwen2.5 Coder 1.5B Q4_K_M as their own files on the owner's computer give them
# (read with claw/gguf.py on 2026-12-04): what one token of context costs follows from them.
QWEN35_9B = [
	("general.architecture", 8, "qwen35"), ("general.name", 8, "Qwen3.5-9B"),
	("qwen35.block_count", 4, 32), ("qwen35.context_length", 4, 262144), ("qwen35.embedding_length", 4, 4096),
	("qwen35.attention.head_count", 4, 16), ("qwen35.attention.head_count_kv", 4, 4),
	("qwen35.attention.key_length", 4, 256), ("qwen35.attention.value_length", 4, 256),
	("qwen35.full_attention_interval", 4, 4), ("qwen35.rope.freq_base", 6, 10000000.0),
	("tokenizer.ggml.tokens", 9, (8, ["a", "b", "été"])), ("tokenizer.ggml.eos_token_id", 4, 248046),
]
CODER_15B = [
	("general.architecture", 8, "qwen2"), ("qwen2.block_count", 4, 28), ("qwen2.embedding_length", 4, 1536),
	("qwen2.attention.head_count", 4, 12), ("qwen2.attention.head_count_kv", 4, 2),
	("tokenizer.ggml.tokens", 9, (8, ["x"] * 50)),
]

nine = writeModel("nine.gguf", QWEN35_9B)
coder = writeModel("coder.gguf", CODER_15B)
found = gguf.read(nine)
check(found.get("general.architecture") == "qwen35" and found.get("qwen35.block_count") == 32
	and found.get("qwen35.full_attention_interval") == 4 and "general.name" not in found
	and not any(key.startswith("tokenizer") for key in found), f"only the architecture's own facts are kept: {found}")
check(gguf.number(found, "attention.head_count_kv") == 4 and gguf.number(found, "nothing", 7) == 7, "a fact by its name")
check(gguf.facts(nine) == found and gguf.facts(nine) is gguf.facts(nine), "a file's facts are read once while it stays")
# What is not a model file, or is broken, gives nothing and raises nothing.
check(gguf.read(os.path.join(FOLDER, "missing.gguf")) == {}, "a missing file")
check(gguf.read(writeModel("old.gguf", QWEN35_9B, version=1)) == {}, "a version this reader does not know")
check(gguf.read(writeModel("other.bin", QWEN35_9B, magic=b"GGML")) == {}, "not a GGUF file")
with open(nine, "rb") as f:
	whole = f.read()
with open(os.path.join(FOLDER, "cut.gguf"), "wb") as f:
	f.write(whole[:60])
check(gguf.read(os.path.join(FOLDER, "cut.gguf")) == {}, "a file that ends too early")
check(gguf.facts(None) == {} and gguf.number({}, "block_count") is None, "nothing to read")

# --- What a token of context costs ----------------------------------------------------------------------------------

# Qwen3.5 9B: one attention layer in four (8 of 32), 4 key and value heads of 256 numbers each, two bytes a number.
check(reading.kvBytes(gguf.read(nine)) == 8 * 4 * (256 + 256) * 2 == 32768, reading.kvBytes(gguf.read(nine)))
# Qwen2.5 Coder 1.5B: every layer is an attention layer, and a head is 1536 / 12 = 128 numbers long.
check(reading.kvBytes(gguf.read(coder)) == 28 * 2 * (128 + 128) * 2 == 28672, reading.kvBytes(gguf.read(coder)))
# Heads given layer by layer: each layer's own counts, and a layer with none counts nothing.
layered = {"general.architecture": "x", "x.block_count": 4, "x.attention.head_count": 8, "x.embedding_length": 512,
	"x.attention.head_count_kv": [2, 0, 4, 0]}
check(reading.kvBytes(layered) == (2 + 4) * (64 + 64) * 2, reading.kvBytes(layered))
check(reading.kvBytes({}) is None and reading.kvBytes({"general.architecture": "x", "x.block_count": 4}) is None,
	"facts that do not say give nothing")

# --- The ceiling ----------------------------------------------------------------------------------------------------

SIZES = runtime.CONTEXT_SIZES
# Room for 22,000 tokens: 16384 of them, and never more than the catalog's largest context for the model.
check(reading.ceilingTokens(16384, 32768, 22000 * 32768, SIZES, 8192) == 16384, "room to spare")
check(reading.ceilingTokens(32768, 32768, 22000 * 32768, SIZES, 8192) == 16384, "room for 16384 tokens")
# Room for 5,000 tokens: never less than what the engine starts the model with, which works.
check(reading.ceilingTokens(32768, 163840, 5000 * 163840, SIZES, 8192) == 8192, "at least the usual size")
check(reading.ceilingTokens(32768, 163840, -5, SIZES, 4096) == 4096, "no room at all: the usual size")
# Without the facts, the catalog's largest context, as before.
check(reading.ceilingTokens(16384, None, 10 ** 9, SIZES, 4096) == 16384 and reading.ceilingTokens(None, 1, None, SIZES, 4096)
	== 32768, "without the facts")
# A question that needs more than the ceiling: less room for its answer, down to half; else not asked.
check(reading.fit(3000, 300, None) == 300 and reading.fit(3000, 300, 4096) == 300, "a question that fits")
check(reading.fit(4196, 300, 4096) == 200, "less room for the answer")
check(reading.fit(4296, 300, 4096) is None and reading.fit(4096 + 20, 70, 4096) is None, "too long even so")

# --- The amounts, by the model that reads ---------------------------------------------------------------------------

TINY = {"id": "qwen3.5-0.8b", "small": True, "suggest": False, "maxContext": 16384}
SMALL = {"id": "qwen3.5-2b", "small": True, "maxContext": 16384}
NINE = {"id": "qwen3.5-9b", "small": False, "maxContext": 16384}
MOE = {"id": "qwen3.5-35b-a3b", "small": False, "moe": True, "maxContext": 16384}
HARD = {"id": "qwen3-14b", "small": False, "edge": True, "maxContext": 32768}
MADE_UP = {"id": "x"}
check([reading.tierOf(e) for e in (TINY, SMALL, NINE, MOE, HARD, MADE_UP, None)]
	== [reading.TINY, reading.SMALL, reading.EVERYDAY, reading.LARGE, reading.LARGE, None, None], "the kinds of model")
# What VisionClaw was measured with stays in each module, read from one place.
check(agent.RESULT_CHARS == worksheet.RESULT_CHARS == reading.MEASURED[reading.STEP] == 500
	and tools.RESULT_CHARS == reading.MEASURED[reading.RESULT] == 1500 and skills.GUIDE_CHARS == 520
	and lookup.BUDGET == 1150 and (scratchpad.FED_NOTES, scratchpad.CONTEXT_NOTES, scratchpad.CODER_NOTES) == (3, 2, 2),
	"the measured amounts")
for entry in (TINY, SMALL, MADE_UP, None):
	r = reading.Reader(entry, 16384)
	check(all(r.amount(kind) == reading.MEASURED[kind] for kind in reading.MEASURED), f"{entry}: as measured")
for entry in (NINE, MOE, HARD):
	r = reading.Reader(entry, 16384)
	check(r.amount(reading.RESULT) == 3000 and r.amount(reading.STEP) == 1000 and r.amount(reading.FOUND) == 2400,
		f"{entry}: more of what was found")
	check(all(r.amount(kind) == reading.MEASURED[kind] for kind in reading.LINES | {reading.GUIDE, reading.LOOKUP,
		reading.CODE, reading.METHOD, reading.PIECE}), f"{entry}: lines, passages and code as measured")
	# Without room for it here, as measured.
	check(reading.Reader(entry, 4096).amount(reading.STEP) == 500, f"{entry}: no room for more")
# Unknown room: the catalog's largest context.
check(reading.Reader(NINE).amount(reading.STEP) == 1000 and reading.Reader(dict(NINE, maxContext=4096)).amount(
	reading.STEP) == 500, "the room from the catalog")

# The readers of this thread: none, then the ones set, then none again.
LONG = "word " * 600
step = type("Step", (), {"status": taskModule.STEP_DONE, "title": "Finding", "result": LONG})()
check(reading.amount(reading.STEP) == 500 and len(agent.resultsText([step], 1)) < 560, "no reader: as measured")
before = reading.use(reading.Reader(NINE, 16384), reading.Reader(SMALL, 32768))
try:
	check(reading.amount(reading.STEP) == 1000 and reading.amount(reading.CODE) == 5000, "the lead reads more")
	shown = agent.resultsText([step], 1)
	check(1000 <= len(shown) < 1060, f"a step after it is given more of what a step found: {len(shown)}")
	check(reading.reader(reading.CODER).tier == reading.SMALL, "the model that writes code")
finally:
	reading.done(before)
check(reading.reader() is None and reading.amount(reading.STEP) == 500, "the readers are taken away again")


# --- A question longer than the model can take in here --------------------------------------------------------------

class Asked:
	"""A runtime that answers every question and writes down the room and the context it was asked with."""

	def __init__(self, entry, ceiling):
		self._entry, self._ceiling = entry, ceiling
		self.asked = []

	def entry(self, role):
		return self._entry

	def contextCeiling(self, role):
		return self._ceiling

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.asked.append((maxTokens, context))
		return json.dumps({"answer": "yes"}) if (options or {}).get("response_format") else "Yes."


ANSWER = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
task = taskModule.Task("test", lambda *a: None)
rt = Asked(NINE, 4096)
model = llmModule.LLM(rt, task)
# About 3,800 tokens to read and 300 for the answer: the answer gets less room, and the context stays at 4096.
model.json(VISION, "system", "x" * 11000, ANSWER, maxTokens=300)
check(rt.asked and rt.asked[-1][1] <= 4096 and rt.asked[-1][0] < 300, f"less room for the answer: {rt.asked}")
# Far too long: nothing is asked, and the sentence says why.
rt.asked.clear()
try:
	model.text(VISION, "system", "x" * 30000, maxTokens=300)
	raise AssertionError("a question that does not fit was asked")
except llmModule.LLMError as e:
	check("longer than it can take in on this computer" in str(e) and rt.asked == [], str(e))
# A question that fits is asked as before; a runtime that cannot say is asked as before.
model.text(VISION, "system", "short", maxTokens=300)
check(rt.asked[-1] == (300, 4096), rt.asked)
del Asked.contextCeiling
rt2 = Asked(NINE, None)
llmModule.LLM(rt2, task).text(VISION, "system", "x" * 30000, maxTokens=300)
check(rt2.asked == [(300, 16384)], rt2.asked)


# --- The runtime: the most context the model may have here ----------------------------------------------------------

CARD = backend.Device("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 7810, 7000, True)
SMALL_CARD = backend.Device("Vulkan0", "A 4 GB card", 4096, 3900, True)


class Engine:
	exe = "vcengine.exe"
	running, modelPath, context = False, None, 0

	def stop(self):
		pass


def makeRuntime(entry, device, choice="auto", free=24.0, sizes=(5680522464, 918166080), facts=None, coderEntry=None):
	paths = {entry["id"]: (nine, "mmproj.gguf")}
	if coderEntry is not None:
		paths[coderEntry["id"]] = (coder, None)
	catalog = type("Catalog", (), {
		"selected": lambda self, role, preferred=None: coderEntry if role == CODER and coderEntry else entry,
		"paths": lambda self, e: paths[e["id"]],
	})()
	settings = {"backend": choice}
	rt = runtime.ModelRuntime("engine", catalog, lambda: settings, lambda: free)
	rt.engines = {VISION: Engine(), CODER: Engine()}
	rt.devices = lambda refresh=False: [device] if device else []
	byPath = {nine: sizes[0], "mmproj.gguf": sizes[1], coder: 1117320768}
	rt._fileBytes = lambda path: byPath.get(path)
	if facts is not None:
		rt._fileFacts = lambda path: facts
	return rt


VISION_9B = dict(NINE, memoryGb=7.6, thinking=True, role=VISION)
# The owner's card with Qwen3.5 9B: room for its largest context.
rt = makeRuntime(VISION_9B, CARD)
check(rt.contextCeiling(VISION) == 16384, rt.contextCeiling(VISION))
# One model for both jobs: the code job has the context of the model that does it.
check(rt.contextCeiling(CODER) == 16384, rt.contextCeiling(CODER))
# A model whose every token costs ten times as much, on the same card: less than its largest context, never less
# than it starts with.
heavy = dict(gguf.read(nine), **{"qwen35.full_attention_interval": 1, "qwen35.attention.head_count_kv": 10})
rt = makeRuntime(VISION_9B, CARD, facts=heavy)
check(rt.contextCeiling(VISION) == 8192, rt.contextCeiling(VISION))
# A 4 GB card cannot hold the model whole; the engine splits it with the processor, whose free memory decides.
rt = makeRuntime(VISION_9B, SMALL_CARD, free=24.0, facts=heavy)
check(rt.contextCeiling(VISION) == 16384, rt.contextCeiling(VISION))
rt = makeRuntime(VISION_9B, SMALL_CARD, free=7.0, facts=heavy)
check(rt.contextCeiling(VISION) == 8192, rt.contextCeiling(VISION))
# A model of 25 GB shared between a card of 8 GB and the processor, not started yet: what the card will hold of it takes
# none of Windows' free memory. Found inside NVDA on 2026-12-22 with Qwen4 35B A3B: "about -2755 MB free", half its context.
SHARED = dict(VISION_9B, id="qwen4-35b-a3b-udq4kxl", memoryGb=26.2)
BIG = (int(24.6 * 2 ** 30), int(0.9 * 2 ** 30))
rt = makeRuntime(SHARED, CARD, free=24.3, sizes=BIG)
check(rt.contextCeiling(VISION) == 16384, rt.contextCeiling(VISION))
# Where even with the card's part there is no room, and on a built-in chip, whose memory is Windows' own: what it starts with.
rt = makeRuntime(SHARED, CARD, free=19.0, sizes=BIG)
check(rt.contextCeiling(VISION) == 8192, rt.contextCeiling(VISION))
rt = makeRuntime(SHARED, CARD._replace(dedicated=False), free=24.3, sizes=BIG)
check(rt.contextCeiling(VISION) == 8192, rt.contextCeiling(VISION))
# While it runs, Windows' free memory is what it left: it may have at least the context it already runs with (found inside NVDA
# on 2026-12-22: "about -427 MB free" and 8192, of an engine that was running with 16384).
rt = makeRuntime(SHARED, CARD, free=1.0, sizes=BIG)
rt.engines[VISION].running, rt.engines[VISION].modelPath, rt.engines[VISION].context = True, nine, 16384
rt.backends[VISION], rt.split[VISION] = backend.Backend(backend.DEDICATED, CARD), True
check(rt.contextCeiling(VISION) == 16384, rt.contextCeiling(VISION))
rt.engines[VISION].context = 8192
check(rt.contextCeiling(VISION) == 8192, rt.contextCeiling(VISION))
# Another model holds the card, and it cannot hold both: the other one is stopped first, so this one has the card to itself.
rt = makeRuntime(VISION_9B, CARD, coderEntry={"id": "qwen3-14b", "memoryGb": 11.0, "maxContext": 32768, "role": CODER})
rt.engines[CODER].running, rt.backends[CODER] = True, backend.Backend(backend.DEDICATED, CARD)
check(rt.contextCeiling(VISION) == 16384, rt.contextCeiling(VISION))
# The processor alone, with 2 GB free: what the engine starts it with.
rt = makeRuntime(VISION_9B, None, choice="cpu", free=2.0)
check(rt.contextCeiling(VISION) == 8192, rt.contextCeiling(VISION))
# A coder of its own: its catalog's largest context where the room is there.
CODER_15 = {"id": "qwen2.5-coder-1.5b", "small": True, "memoryGb": 1.8, "maxContext": 32768, "role": CODER}
rt = makeRuntime(dict(VISION_9B, id="qwen3.5-2b", small=True, memoryGb=2.6), CARD, sizes=(1280835840, 668227264),
	coderEntry=CODER_15)
check(rt.contextCeiling(CODER) == 32768 and rt.contextCeiling(VISION) == 16384, (rt.contextCeiling(CODER),
	rt.contextCeiling(VISION)))
# Facts that cannot be read: the catalog's largest context, as before.
rt = makeRuntime(VISION_9B, CARD, facts={})
check(rt.contextCeiling(VISION) == 16384, "without the file's facts")


# --- A request: the readers are the request's models, only while it runs --------------------------------------------

def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


seen = []


def makeRegistry():
	reg = tools.Registry()
	reg.add(tools.Tool("find_setting", "find an NVDA setting", lambda task, query: seen.append(
		("find", reading.amount(reading.STEP), reading.amount(reading.CODE))) or "speech.rate: Rate, 50",
		{"query": text("q", auto=True)}, looks=True, title="Finding the setting"))
	reg.add(tools.Tool("set_setting", "change an NVDA setting", lambda task, asked: seen.append(
		("set", reading.amount(reading.STEP), reading.amount(reading.CODE))) or "Rate was 50 and is now 60.",
		{"asked": text("asked", auto=True)}, changes=True, readback=tools.STATE, title="Changing the setting"))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	return reg


class Scripted:
	def __init__(self, entries, ceiling):
		self.entries, self.ceiling = entries, ceiling

	def hasModel(self, role):
		return True

	def entry(self, role):
		return self.entries[role]

	def contextCeiling(self, role):
		return self.ceiling

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		if not (options or {}).get("response_format"):
			return "Done."
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		return json.dumps({name: (spec.get("enum") or [True if spec.get("type") == "boolean" else "x"])[0]
			for name, spec in schema.items()})


REQUEST = "make the speech a bit faster please"
realDecided = planner.decided
planner.decided = lambda part, registry, before=None, facts=None: "change_setting" if part == REQUEST else realDecided(
	part, registry, before, facts)
try:
	for entries, ceiling, wanted in (
			({VISION: NINE, CODER: SMALL}, 16384, (1000, 5000)),
			({VISION: SMALL, CODER: SMALL}, 16384, (500, 5000)),
			({VISION: NINE, CODER: NINE}, 4096, (500, 5000))):
		seen.clear()
		orch = orchestrator.Orchestrator(Scripted(entries, ceiling), makeRegistry(), lambda question, options: 0,
			lambda: "Program: nvda.", None)
		done = orch.run(taskModule.Task(REQUEST))
		check(seen and all((amountStep, amountCode) == wanted for _tool, amountStep, amountCode in seen),
			f"{entries[VISION]['id']}, ceiling {ceiling}: {seen}, {done.state}")
		check(reading.reader() is None, "the readers end with the request")
finally:
	planner.decided = realDecided
	shutil.rmtree(FOLDER, ignore_errors=True)

print("test_reading: all passed. OK")
