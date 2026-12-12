# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Gemma 4's 12B and 31B, whether each model is multimodal and what it takes in, and Gemma 4's own thinking modes (the
owner, 2026-12-12). Plain Python with made-up projector files, a stand-in runtime and a stand-in engine stream: no NVDA,
no engine, no real model file, nothing online.

  python tests/test_gemma.py
"""
import os
import shutil
import struct
import tempfile

import harness  # noqa: F401
from visionClaw import engine
from visionClaw.claw import catalog, llm as llmModule
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, PICTURES, SOUND, TEXT, VIDEO, VISION

FOLDER = tempfile.mkdtemp(prefix="vc-gemma-")
byId = {e["id"]: e for e in catalog.CATALOG}

# --- Gemma 4 12B and 31B: "search the internet for gemma 4 models that are not in the list, and adds them" ---
# Every size Google publishes (E2B, E4B, 12B, 26B A4B, 31B, read on Hugging Face on 2026-12-12) is offered, only the
# instruction-tuned one (-it), in Q4_K_M and Q6_K, for both jobs, each with its abliterated twin; never suggested.
for size in ("e2b", "e4b", "12b", "26b-a4b", "31b"):
	for suffix in ("", "-q6k", "-coder", "-coder-q6k", "-abliterated", "-abliterated-q6k", "-abliterated-coder",
			"-abliterated-coder-q6k"):
		entry = byId[f"gemma-4-{size}{suffix}"]
		assert entry["family"] == catalog.GEMMA and entry["thinking"] and not catalog.suggestable(entry), entry["id"]
		model = [f for f in entry["files"] if f["kind"] == "model"]
		assert len(model) == 1 and "-it" in model[0]["url"].split("/resolve/")[0] + model[0]["name"], entry["id"]
		assert catalog.checkEntry(entry)["id"] == entry["id"]
for ident in ("gemma-4-12b", "gemma-4-31b"):
	assert byId[ident]["source"].startswith("unsloth/") and not catalog.isMoe(byId[ident])
	assert byId[ident + "-abliterated"]["source"].startswith("mradermacher/Huihui-gemma-4-")
	# Both share their folder and projector between the two quants: the projector is downloaded once.
	four, six = byId[ident], byId[ident + "-q6k"]
	assert four["dir"] == six["dir"] and [f for f in four["files"] if f["kind"] == "mmproj"] == [
		f for f in six["files"] if f["kind"] == "mmproj"]
assert [f["size"] for f in byId["gemma-4-12b"]["files"]] == [7121861440, 175115840]
assert [f["size"] for f in byId["gemma-4-31b-q6k"]["files"]] == [25201486784, 1198957024]
# The search of the button does not offer them again: they are known.
assert catalog.foundName("unsloth/gemma-4-12b-it-GGUF")[0] in {catalog.foundName(e["source"])[0] for e in catalog.CATALOG
	if catalog.foundName(e["source"])}

# --- Multimodal: what each model takes in, by its makers' words, its projector file and what VisionClaw gives it ---
assert catalog.makersInputs(byId["gemma-4-12b"]) == (TEXT, PICTURES, SOUND, VIDEO)
assert catalog.makersInputs(byId["gemma-4-e2b-abliterated"]) == (TEXT, PICTURES, SOUND, VIDEO)
assert catalog.makersInputs(byId["gemma-4-31b"]) == catalog.makersInputs(byId["gemma-4-26b-a4b-coder"]) == (TEXT, PICTURES, VIDEO)
assert catalog.makersInputs(byId["qwen3.5-9b"]) == (TEXT, PICTURES, VIDEO)
for ident in ("qwen2.5-coder-7b", "qwen3-14b", "qwen3-coder-30b-a3b-abliterated", "qwen2.5-coder-0.5b-q6k"):
	assert catalog.makersInputs(byId[ident]) == (TEXT,) and not catalog.isMultimodal(byId[ident]), ident
# Every built-in model has its row: none is left to a guess.
assert all(catalog.makersInputs(e) is not None for e in catalog.CATALOG), [e["id"] for e in catalog.CATALOG
	if catalog.makersInputs(e) is None]
# A model that sees pictures is given text and pictures; used for coding it is loaded without its picture file.
assert catalog.loadedInputs(byId["gemma-4-12b"]) == (TEXT, PICTURES)
assert catalog.loadedInputs(byId["gemma-4-12b-coder"]) == (TEXT,) and catalog.isMultimodal(byId["gemma-4-12b-coder"])
# A found model is of no row: its picture file is all that is known.
found = dict(byId["gemma-4-e4b"], id="gemma-5-e4b-it", dir="gemma-5-e4b-it", found="2027-01-01")
assert catalog.makersInputs(found) is None and catalog.isMultimodal(found)
assert "has a picture file, so it takes in pictures; what else it takes in was not read." in catalog.inputsText(found)

said = catalog.inputsText(byId["gemma-4-12b"], (PICTURES, SOUND))
assert said == (
	"Gemma 4 12B is multimodal: by its makers' own words it takes in text, pictures, sound and video; a video is read as "
	"pictures in a row. Its picture file on this computer was checked: it has a part for pictures and a part for sound. "
	"VisionClaw gives it text and pictures; sound and video are not used yet."), said
said = catalog.inputsText(byId["gemma-4-31b-q6k"])
assert said.startswith("Gemma 4 31B is multimodal") and "was not found whole on this computer, so this was not checked here" in said
assert said.endswith("VisionClaw gives it text and pictures; video is not used yet."), said
# The file wins where it disagrees with the makers' words.
assert "Its makers say it takes in sound, but this file has no part for sound." in catalog.inputsText(byId["gemma-4-e4b"], (PICTURES,))
assert catalog.inputsText(byId["qwen2.5-coder-7b"]) == "Qwen2.5 Coder 7B is not multimodal: it reads and writes text only."
assert catalog.inputsText(byId["gemma-4-12b-coder"]).endswith(
	"Used for coding, it is loaded without its picture file, so here it reads text only.")


# A projector file's own head, written by the test in the layout of ggml's docs/gguf.md (claw/gguf.py): the keys llama.cpp's
# clip format gives it, read in the real files' heads on 2026-12-12.
def gString(text):
	data = text.encode("utf-8")
	return struct.pack("<Q", len(data)) + data


def projector(path, pairs):
	with open(path, "wb") as f:
		f.write(b"GGUF" + struct.pack("<IQQ", 3, 0, len(pairs) + 1))
		f.write(gString("general.architecture") + struct.pack("<I", 8) + gString("clip"))
		for key, value in pairs:
			if isinstance(value, bool):
				f.write(gString(key) + struct.pack("<I?", 7, value))
			else:
				f.write(gString(key) + struct.pack("<I", 8) + gString(value))


head = os.path.join(FOLDER, "head.gguf")
projector(head, [("clip.has_vision_encoder", True), ("clip.has_audio_encoder", True), ("clip.vision.projector_type", "gemma4uv")])
from visionClaw.claw import gguf  # noqa: E402
assert catalog.projectorInputs(gguf.read(head)) == (PICTURES, SOUND)
projector(head, [("clip.has_vision_encoder", True), ("clip.projector_type", "qwen3vl_merger")])
assert catalog.projectorInputs(gguf.read(head)) == (PICTURES,)
assert catalog.projectorInputs({}) is None and catalog.projectorInputs({"general.architecture": "clip"}) is None

# The Catalog reads the projector of the model on the disk, also for the entry used for coding, which has none of its own.
shelf = catalog.Catalog(os.path.join(FOLDER, "models"))
twelve, twelveCoder = byId["gemma-4-12b"], byId["gemma-4-12b-coder"]
assert shelf.checkedInputs(twelve) is None and shelf.checkedInputs(twelveCoder) is None
mmproj = next(f for f in twelve["files"] if f["kind"] == "mmproj")
os.makedirs(os.path.join(FOLDER, "models", twelve["dir"]))
path = os.path.join(FOLDER, "models", twelve["dir"], mmproj["name"])
projector(path, [("clip.has_vision_encoder", True), ("clip.has_audio_encoder", True)])
assert shelf.checkedInputs(twelve) is None  # not whole: its size is not the catalog's
with open(path, "ab") as f:
	f.write(b"\0" * (mmproj["size"] - os.path.getsize(path)))
assert shelf.checkedInputs(twelve) == (PICTURES, SOUND) == shelf.checkedInputs(twelveCoder)
assert shelf.checkedInputs(byId["qwen3.5-9b"]) is None
os.remove(path)

# --- Gemma 4's own thinking: the user's mode, for every Gemma 4 model; other models as the reasoning level says ---
assert llmModule.GEMMA_THINKING == ("follow", "off", "short", "long")
for ident in ("gemma-4-e2b", "gemma-4-12b-coder", "gemma-4-31b-abliterated-q6k", "gemma-4-26b-a4b"):
	entry = byId[ident]
	assert llmModule.ownThinking(entry, "off", "follow") == 0 and llmModule.ownThinking(entry, "high", "follow") == 1800
	assert llmModule.ownThinking(entry, "low", "follow") == 0 and llmModule.ownThinking(entry, "medium", "follow") == 700
	assert llmModule.ownThinking(entry, "high", "off") == 0
	assert llmModule.ownThinking(entry, "off", "short") == 700 and llmModule.ownThinking(entry, "off", "long") == 1800
# The mode is Gemma's alone; a model without its own thinking never thinks for itself.
assert llmModule.ownThinking(byId["qwen3.5-9b"], "off", "long") == 0 and llmModule.ownThinking(byId["qwen3.5-9b"], "high", "off") == 1800
assert llmModule.ownThinking(byId["qwen2.5-coder-7b"], "high", "long") == 0 and llmModule.ownThinking(None, "high") == 0


class Runtime:
	"""A stand-in runtime: one model for both jobs, the user's Gemma mode, and what each question asked the engine for."""

	def __init__(self, entry, mode, answers=None):
		self._entry, self.mode, self.asked = entry, mode, []
		self._answers = list(answers or ["The answer."])

	def entry(self, role):
		return self._entry

	def gemmaThinking(self):
		return self.mode

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.asked.append((dict(options or {}), maxTokens))
		return self._answers.pop(0) if self._answers else "Again."


def ask(entry, mode, reasoning="off"):
	rt = Runtime(entry, mode)
	answer = llmModule.LLM(rt, taskModule.Task("Say hello")).text(VISION, "You answer.", "Say hello", 200, reasoning=reasoning)
	return answer, rt.asked


answer, asked = ask(byId["gemma-4-12b"], "short")
assert answer == "The answer." and asked[0][0]["chat_template_kwargs"] == {"enable_thinking": True} and asked[0][1] >= 900
answer, asked = ask(byId["gemma-4-12b"], "off", reasoning="high")
assert "chat_template_kwargs" not in asked[0][0], asked
answer, asked = ask(byId["gemma-4-12b"], "follow", reasoning="high")
assert asked[0][0]["chat_template_kwargs"] == {"enable_thinking": True}
answer, asked = ask(byId["gemma-4-12b"], "follow", reasoning="off")
assert "chat_template_kwargs" not in asked[0][0]
answer, asked = ask(byId["qwen3.5-9b"], "long", reasoning="off")
assert "chat_template_kwargs" not in asked[0][0], "the mode is Gemma's alone"
# A runtime that cannot say the mode follows the reasoning level, as before.
rt = Runtime(byId["gemma-4-e4b"], "long")
del Runtime.gemmaThinking
llmModule.LLM(rt, taskModule.Task("Say hello")).text(CODER, "You answer.", "Say hello", 200, reasoning="off")
assert "chat_template_kwargs" not in rt.asked[0][0]

# A form is never answered with Gemma's own thinking. Measured on 2026-12-12 with the engine b13030: given a form
# (response_format), every Gemma 4 model began with a block of thoughts although its thinking was off, until the few
# tokens of a form were gone, and the answer was empty; with the engine's thinking budget at 0 (thinking_budget_tokens)
# each answered at once. A Qwen model is asked exactly as before.
FORM = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}


def form(entry, reasoning="off"):
	rt = Runtime(entry, "follow", answers=['{"name": "Play"}'])
	found = llmModule.LLM(rt, taskModule.Task("Name this button")).json(VISION, "You name.", "Name it.", FORM, 24,
		reasoning=reasoning)
	return found, rt.asked[0][0]


for gemma in ("gemma-4-e2b", "gemma-4-12b", "gemma-4-26b-a4b-coder", "gemma-4-31b-abliterated"):
	found, options = form(byId[gemma])
	assert found == {"name": "Play"} and options.get("thinking_budget_tokens") == 0, (gemma, options)
	assert "response_format" in options
found, options = form(byId["gemma-4-e4b"], reasoning="high")
assert options.get("thinking_budget_tokens") == 0, "VisionClaw's own written-out reasoning is a field of the form"
for qwen in ("qwen3.5-9b", "qwen4-35b-a3b", "qwen2.5-coder-1.5b"):
	found, options = form(byId[qwen])
	assert "thinking_budget_tokens" not in options, (qwen, options)

# --- A thought left in the answer is never spoken: the engine's safety net (engine.ThoughtFilter) ---


def stream(pieces):
	said, thinking = [], []
	filt = engine.ThoughtFilter(lambda text: said.append(text) or True, thinking)
	for piece in pieces:
		filt.feed(piece)
	filt.finish()
	return "".join(said), "".join(thinking)


assert stream(["<|channel>thought\nThe user wants", " a greeting.<channel|>", "Hello there."]) == (
	"Hello there.", "\nThe user wants a greeting.")
assert stream(["<", "|chan", "nel>thought\nx", "<chan", "nel|>\n\nHi."]) == ("Hi.", "\nx")
assert stream(["<think>plan</think>Done."]) == ("Done.", "plan")
assert stream(["Hello <|channel>thought there."]) == ("Hello <|channel>thought there.", "")
assert stream(["<b>bold</b>"]) == ("<b>bold</b>", "")
assert stream(["  ", "Plain answer."]) == ("  Plain answer.", "")
assert stream(['{"job": "look"}']) == ('{"job": "look"}', "")
# A thought that never ended stays thinking: nothing of it is spoken.
assert stream(["<|channel>thought\nstill thinking when the room ran out"]) == ("", "\nstill thinking when the room ran out")
# The filter passes on the guard's answer that the model must stop.
stops = engine.ThoughtFilter(lambda text: False, [])
assert stops.feed("<|channel>thought x<channel|>") is True and stops.feed("more") is False

shutil.rmtree(FOLDER, ignore_errors=True)
print("OK")
