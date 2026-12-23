# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A model that reads text only chosen for planning, with a model that sees asked about pictures (claw/catalog.py, PLANNERS;
claw/runtime.py, blind and eyes). The owner, 2026-12-22: "visionclaw is not letting me choose qwen 3 14b as a vision model".
Stand-in engines on a made-up computer: nothing is started or downloaded.

  python tests/test_planner.py
"""
import harness  # noqa: F401
from visionClaw.claw import advice, backend, catalog, hardcase, modelpick
from visionClaw.claw.catalog import CODER, VISION
from visionClaw.claw.runtime import EYES, ModelRuntime
from visionClaw.engine import EngineError

PICTURE = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:"}}, {"type": "text", "text": "What?"}]}]
WORDS = [{"role": "user", "content": "Hello"}]
ALL = catalog.withJns() + catalog.PLANNERS
BY = {entry["id"]: entry for entry in ALL}

# In the list, once for each quant, with the very files of the model for coding; never suggested, picked or published.
plan, code = BY["qwen3-14b-planner"], BY["qwen3-14b"]
assert plan["role"] == VISION and plan["files"] == code["files"] and plan["dir"] == code["dir"] and len(BY) == len(ALL)
assert {"qwen3-14b-planner-q6k", "qwen3-14b-abliterated-planner"} <= set(BY) and catalog.baseId("qwen3-14b-planner-q6k") == "qwen3-14b-planner"
assert catalog.displayName(plan) == "Qwen3 14B Q4_K_M, used for planning" and catalog.loadedInputs(plan) == ("text",)
assert not any(map(catalog.suggestable, catalog.PLANNERS)) and "planner" not in str(catalog.publishedList())
assert "pictures go to another model" in catalog.inputsText(plan) and "pictures go" not in catalog.inputsText(code)
assert not any(map(catalog.isPlanner, hardcase.candidates(ALL))) and len(hardcase.candidates(ALL)) == len(catalog.PLANNERS)
assert advice.hardPick(catalog.PLANNERS + ALL, 8151, 31)[0]["id"] == "qwen3-14b"
assert not modelpick._usable(catalog.PLANNERS, set(BY), VISION)

DEVICES = [backend.Device("Vulkan0", "A card", 8151, 7400, True)]


class FakeEngine:
	started = []

	def __init__(self, *_args):
		self.running, self.modelPath, self.context, self.present, self.exe = False, "", 0, True, ""

	def ensure(self, model, mmproj, args, context=4096, env=None):
		if not self.running or self.modelPath != model:
			FakeEngine.started.append((model.replace("\\", "/").split("/")[-1], bool(mmproj), "none" in args))
		self.running, self.modelPath, self.context = True, model, context

	def stop(self):
		self.running = False

	def chat(self, messages, *_args):
		return self.modelPath.replace("\\", "/").split("/")[-1]


def world(here, **settings):
	models = catalog.Catalog("nowhere")
	models.isInstalled = lambda entry: entry["id"] in here
	run = ModelRuntime("llama", models, lambda: dict({"backend": "auto", "sideBySide": True}, **settings), freeMemoryGb=lambda: 25.0)
	run.engines = {slot: FakeEngine() for slot in run.engines}
	run.devices = lambda refresh=False: DEVICES
	run._devices = DEVICES
	FakeEngine.started = []
	return run


OWNER = {"qwen3.5-9b", "qwen3.5-9b-coder", "qwen3-14b", "qwen3-14b-planner"}
run = world(OWNER, visionModel="qwen3-14b-planner", coderModel="qwen3-14b")
assert run.chain()[0].kind != backend.CPU, run.chain()
# One model for both jobs, loaded once.
assert run.oneModel() and run.chat(VISION, WORDS, 10) == run.chat(CODER, WORDS, 10) == "Qwen3-14B-Q4_K_M.gguf" and len(FakeEngine.started) == 1
# A picture goes to the one that sees, with its projector, on the graphics chip: the two take turns.
assert "Qwen3.5-9B" in run.chat(VISION, PICTURE, 10) and FakeEngine.started[-1][1:] == (True, False), FakeEngine.started
assert run.engines[EYES].running and not run.engines[VISION].running
# And back: the model that plans does not end up on the processor beside it.
assert "14B" in run.chat(VISION, WORDS, 10) and FakeEngine.started[-1][2] is False and not run.engines[EYES].running, FakeEngine.started
about = run.aboutText()
assert "one model, Qwen3 14B Q4_K_M, for both jobs" in about and "Questions about pictures go to Qwen3.5 9B" in about, about
# Without a model that sees, a picture is refused in words that say what to do.
run = world({"qwen3-14b", "qwen3-14b-planner"}, visionModel="qwen3-14b-planner", coderModel="qwen3-14b")
try:
	run.chat(VISION, PICTURE, 10)
	raise AssertionError("a picture went to a model that sees nothing")
except EngineError as e:
	assert "No model that sees pictures" in str(e) and "Janas" not in str(e), e
# Never used unless the user chose it.
assert world(OWNER).entry(VISION)["id"] == "qwen3.5-9b" and world({"qwen3-14b", "qwen3-14b-planner"}).entry(VISION) is None
print("OK")
