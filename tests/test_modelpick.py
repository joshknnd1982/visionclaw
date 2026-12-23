# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which model does each job when the user lets VisionClaw pick (claw/modelpick.py), on made-up computers. Plain
Python: no NVDA, no model, no graphics card.

  python tests/test_modelpick.py
"""
import harness  # noqa: F401
from visionClaw.claw import catalog, modelpick, planner
from visionClaw.claw.catalog import CODER, VISION

ALL = catalog.CATALOG


def picked(request, installed, card, ram=16, **more):
	return modelpick.pick(request, ALL, installed, card, ram, planner.quickTriage(request), **more)


def ids(found):
	return found.ids()[VISION], found.ids()[CODER]


# The owner's computer: the 9B for both jobs on an 8 GB card. It does everything, and nothing more is loaded.
owner = {"qwen3.5-9b", "qwen3.5-9b-coder"}
for request in ("speak faster", "describe the screen", "write an add-on that beeps when a link gets the focus"):
	found = picked(request, owner, 8151, 31)
	assert ids(found) == ("qwen3.5-9b", "qwen3.5-9b-coder"), (request, found)
	assert modelpick.sameFile(found.vision, found.coder)
text = modelpick.pickedText(picked("speak faster", owner, 8151, 31))
assert text.startswith("For planning what to do, VisionClaw picked Qwen3.5 9B: the largest model here that fits your "
	"graphics card"), text
assert "For checking the plan, the same model: the model that plans checks its own plan" in text, text
# One model is never called two, and no model's role is named in what the user is told.
for request in ("describe the screen", "write an add-on", "speak faster"):
	said = modelpick.pickedText(picked(request, owner, 8151, 31)).lower()
	for wrong in ("both models", "the two models", "the other model", "the vision model", "the coder model", "agree"):
		assert wrong not in said, (request, wrong, said)

# The owner's computer on 2026-11-24, as the engine reported it that day (7,810 MiB on the card), with the small 2B
# downloaded for a test and the 4B only as the coder (no picture part): a small model never plans while a model that
# is not small fits the memory, also where the small one fits the card and the other does not. The owner said that day,
# asked whether to change it: "Yes, change it". Before, the 2B planned, as "the largest model here that fits your
# graphics card".
today = {"qwen3.5-2b", "qwen3.5-4b-coder", "qwen3.5-9b", "qwen3.5-9b-coder", "qwen2.5-coder-1.5b"}
for request in ("What errors did nvda log?", "describe the screen", "speak faster"):
	found = picked(request, today, 7810, 31)
	assert ids(found) == ("qwen3.5-9b", "qwen3.5-9b-coder"), (request, found)
	assert "not a small one" in found.why[VISION] and "slower" in found.why[VISION], found.why
said = modelpick.pickedText(picked("speak faster", today, 7810, 31))
assert said.startswith("For planning what to do, VisionClaw picked Qwen3.5 9B: the largest model here that is not a small "
	"one;"), said
# Where no model that is not small fits the memory, a small one still plans.
assert ids(picked("speak faster", today, 7810, 6))[0] == "qwen3.5-2b"
# The user who asked for speed still gets the fastest suggested model for a simple request.
assert ids(picked("speak faster", today, 7810, 31, remembered=("the 9B is too slow for me",)))[0] == "qwen3.5-2b"

# The owner's computer on 2026-12-12: Qwen3.5 9B abliterated, which VisionClaw never picks, and Qwen4 35B A3B, which fits
# neither the 8 GB card nor its share of the memory, but the two together (catalog.canHold). Before, the pick said "the
# smallest model here, as none fits the graphics card or the memory well", though the 9B on the disk is smaller and Qwen4
# runs here, shared; asked, the owner said "Yes, fix the wording".
twelfth = {"qwen3.5-9b-abliterated", "qwen3.5-9b-abliterated-coder", "qwen4-35b-a3b", "qwen4-35b-a3b-coder"}
found = picked("speak faster", twelfth, 8151, 31)
assert ids(found) == ("qwen4-35b-a3b", "qwen4-35b-a3b-coder"), found
said = modelpick.pickedText(found)
assert said.startswith("For planning what to do, VisionClaw picked Qwen4 35B A3B: the only model here it may pick, since it "
	"never picks Qwen3.5 9B abliterated, which only you choose; it does not fit your graphics card whole, so part of it runs "
	"on the processor, which is slower."), said
assert "smallest" not in said and "none fits" not in said, said
# Where the card and the memory together cannot hold it either, nothing is claimed about how it runs.
why = picked("speak faster", twelfth, 8151, 16).why[VISION]
assert why.endswith("it may not fit your graphics card and memory together, so it may be slow or not start"), why
# Without a graphics card it is said to be large for the memory.
why = picked("speak faster", {"qwen4-35b-a3b"}, 0, 31).why[VISION]
assert why == ("the only model here it may pick; it is large for this computer's memory, and without a graphics card it "
	"runs slower"), why
# Several models, none of which fits the card or its share of the memory: the smallest, and how it runs here.
why = picked("speak faster", {"qwen4-35b-a3b", "qwen3.6-35b-a3b"}, 8151, 31)
assert ids(why)[0] == "qwen3.6-35b-a3b", why
assert why.why[VISION] == ("the smallest model here; none fits your graphics card whole, so part of it runs on the processor, "
	"which is slower"), why.why
assert picked("speak faster", {"qwen4-35b-a3b", "qwen3.6-35b-a3b"}, 8151, 16).why[VISION] == (
	"the smallest model here, as none fits the graphics card or the memory well")

# Several models here, an 8 GB card: the largest that fits plans; the 9B does not fit beside it with a coder.
several = {"qwen3.5-2b", "qwen3.5-4b", "qwen3.5-4b-coder", "qwen2.5-coder-1.5b", "qwen3.5-0.8b"}
found = picked("turn off the typing echo", several, 8151)
assert ids(found) == ("qwen3.5-4b", "qwen3.5-4b-coder"), found
# Writing code: a model for code beside the 4B on the card (4.4 + 1.8 + 0.2 <= 7.96) is smaller than the 4B's own
# twin (3.8), so the twin writes the code and nothing more is loaded.
found = picked("write an add-on that says the time with NVDA+Alt+T", several, 8151)
assert ids(found) == ("qwen3.5-4b", "qwen3.5-4b-coder"), found
assert found.why[CODER].startswith("the model that plans, which writes code too"), found.why
# With a larger model for code on the disk and a card of 12 GB, it writes the code beside the model that plans.
withCoder = several | {"qwen2.5-coder-7b"}
found = picked("write an add-on that says the time with NVDA+Alt+T", withCoder, 12288)
assert ids(found) == ("qwen3.5-4b", "qwen2.5-coder-7b"), found
assert "beside the model that plans" in found.why[CODER]
assert "For writing code, Qwen2.5 Coder 7B" in modelpick.pickedText(found), modelpick.pickedText(found)
# Not a request for code: the model that plans checks its own plan, and the 7B is not loaded for it.
assert ids(picked("what time is it", withCoder, 12288)) == ("qwen3.5-4b", "qwen3.5-4b-coder")
# On a card too small for the 7B beside the 4B (8 GB), the twin writes the code.
assert ids(picked("write an add-on that says the time", withCoder, 8151)) == ("qwen3.5-4b", "qwen3.5-4b-coder")

# No graphics card: the largest that fits the memory, and said to be slower.
found = picked("describe the screen", several, 0, 16)
assert ids(found)[0] == "qwen3.5-4b", found
assert "runs slower" in found.why[VISION]
found = picked("describe the screen", several, 0, 6)
assert ids(found)[0] == "qwen3.5-2b", found  # 4.4 GB is more than 45 percent of 6 GB; 2.6 GB is not
# Only a coder model for the second job that is not the planner's twin: the smallest suggested, loaded already wins.
small = {"qwen3.5-2b", "qwen2.5-coder-1.5b", "qwen2.5-coder-0.5b"}
assert ids(picked("what time is it", small, 4096)) == ("qwen3.5-2b", "qwen2.5-coder-1.5b")
assert ids(picked("what time is it", small, 4096, loaded={"qwen2.5-coder-0.5b"})) == ("qwen3.5-2b", "qwen2.5-coder-0.5b")

# The user asked for speed: a simple request is planned by the fastest suggested model; a picture, code or a hard
# request still gets the largest. The 0.8B is never suggested, so the 2B is the fastest suggested.
fast = ("the 9B is too slow for me",)
big = several | {"qwen3.5-9b", "qwen3.5-9b-coder"}
assert ids(picked("speak faster", big, 12288, remembered=fast))[0] == "qwen3.5-2b"
assert "you asked for faster answers" in picked("speak faster", big, 12288, remembered=fast).why[VISION]
assert ids(picked("describe the screen", big, 12288, remembered=fast))[0] == "qwen3.5-9b"
assert ids(picked("write an add-on that beeps", big, 12288, remembered=fast))[0] == "qwen3.5-9b"
assert ids(picked("speak faster", big, 12288))[0] == "qwen3.5-9b"
assert not modelpick.wantsSpeed(("my braille display is a Focus 40", "I like short answers"))

# The user's own review: a model with which requests went badly here is passed over while another can plan.
went = {"qwen3.5-4b": (2, 8)}
assert ids(picked("speak faster", several, 8151, outcomes=went))[0] == "qwen3.5-2b"
assert ids(picked("speak faster", several, 8151, outcomes={"qwen3.5-4b": (2, 2)}))[0] == "qwen3.5-4b"  # too few to count
assert ids(picked("speak faster", {"qwen3.5-4b", "qwen3.5-4b-coder"}, 8151, outcomes=went))[0] == "qwen3.5-4b"  # nothing else

# Two quants of one model: the one the user chose wins, else the one loaded, else Q4_K_M.
quants = {"qwen3.5-4b", "qwen3.5-4b-q6k"}
assert ids(picked("speak faster", quants, 8151))[0] == "qwen3.5-4b"
assert ids(picked("speak faster", quants, 8151, chosen={"qwen3.5-4b-q6k"}))[0] == "qwen3.5-4b-q6k"
assert ids(picked("speak faster", quants, 8151, loaded={"qwen3.5-4b-q6k"}))[0] == "qwen3.5-4b-q6k"

# A model only for hard cases ("edge") is never picked here, whatever its size.
edge = dict(next(entry for entry in ALL if entry["id"] == "qwen2.5-coder-7b"), id="hard-case-coder", edge=True, memoryGb=6.5)
found = modelpick.pick("write an add-on that beeps", ALL + [edge], {"qwen3.5-2b", "hard-case-coder", "qwen2.5-coder-1.5b"},
	12288, 16, planner.quickTriage("write an add-on that beeps"))
assert ids(found) == ("qwen3.5-2b", "qwen2.5-coder-1.5b"), found
# A coding model that only the user chooses, once they chose it, is the one that writes code, also where VisionClaw picks (the owner,
# 2026-12-22: "I cannot choose the qwen3 14b model as a coding model, even though it is installed"; the 9B had written his program).
hard = {"qwen3.5-9b", "qwen3.5-9b-coder", "qwen3-14b"}
found = picked("write an add-on that beeps", hard, 8151, 31, chosen={"qwen3.5-9b", "qwen3-14b"})
assert ids(found) == ("qwen3.5-9b", "qwen3-14b"), found
assert "For writing code, Qwen3 14B: the model for coding that you chose yourself." in modelpick.pickedText(found), modelpick.pickedText(found)
# It is not loaded only to look a plan over, and not used where the user did not choose it or it is not here.
assert ids(picked("speak faster", hard, 8151, 31, chosen={"qwen3.5-9b", "qwen3-14b"})) == ("qwen3.5-9b", "qwen3.5-9b-coder")
assert ids(picked("write an add-on that beeps", hard, 8151, 31, chosen={"qwen3.5-9b"})) == ("qwen3.5-9b", "qwen3.5-9b-coder")
assert modelpick.ownCoder(ALL, hard, "qwen3-14b")["id"] == "qwen3-14b"
assert modelpick.ownCoder(ALL, owner, "qwen3-14b") is None and modelpick.ownCoder(ALL, hard, "") is None
# One VisionClaw may pick itself is picked as before.
assert modelpick.ownCoder(ALL, hard, "qwen3.5-9b-coder") is None
assert "what writes code is the coder model you chose" in modelpick.settingText(modelpick.AUTO, "Qwen3 14B")
# Nothing to plan with on the disk: nothing is picked, and the user's own choice stays.
assert not picked("speak faster", {"qwen2.5-coder-1.5b"}, 8151)
assert modelpick.pickedText(picked("speak faster", set(), 8151)) == ""
# A model that is not on the disk is never picked.
assert all(ident in big for ident in ids(picked("describe the screen", big, 99999)))

# The jobs, from the words and plain code's first sorting.
assert modelpick.jobsOf("describe the screen", planner.quickTriage("describe the screen")) == ["plan", "see", "check"]
assert modelpick.jobsOf("write an add-on that beeps", planner.quickTriage("write an add-on that beeps")) == ["plan", "code"]
assert modelpick.jobsOf("speak faster", planner.quickTriage("speak faster")) == ["plan", "check"]
assert modelpick.settingText(modelpick.AUTO).startswith("VisionClaw picks the model for each job itself")
assert modelpick.settingText(modelpick.MINE) == ""

# The user chose the models: asked which models VisionClaw uses, it says which it would pick, only where they differ.
same = modelpick.suggestionText(picked("", owner, 8151, 31), picked("write an add-on", owner, 8151, 31),
	{VISION: "qwen3.5-9b", CODER: "qwen3.5-9b-coder"})
assert same == "", same
said = modelpick.suggestionText(picked("", withCoder, 12288), picked("write an add-on", withCoder, 12288),
	{VISION: "qwen3.5-2b", CODER: "qwen2.5-coder-1.5b"})
assert said.startswith("Of the models on this computer, VisionClaw would choose differently. For planning and pictures it "
	"would pick Qwen3.5 4B: the largest model here that fits your graphics card"), said
assert "For writing code it would pick Qwen2.5 Coder 7B" in said and said.endswith("nothing changes until you do."), said
said = modelpick.suggestionText(picked("", several, 8151), picked("write an add-on", several, 8151),
	{VISION: "qwen3.5-2b", CODER: "qwen2.5-coder-1.5b"})
assert "For writing code it would use Qwen3.5 4B too" in said, said
assert modelpick.suggestionText(modelpick.Pick(), modelpick.Pick(), {}) == ""
print("OK")
