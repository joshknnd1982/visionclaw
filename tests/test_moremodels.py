# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""More models (the owner, 2026-11-21): mixture-of-experts models and abliterated ones in Q4_K_M and Q6_K, never suggested
or picked by VisionClaw itself; new Qwen mixture-of-experts models found on Hugging Face's own lists by plain code, with a
stand-in for Hugging Face; and what a model is likely to be like on this computer, with the question before one that is too
heavy (claw/fitcheck.py). Plain Python; nothing goes online and nothing is downloaded."""
import copy
import json
import os
import tempfile

import harness
from visionClaw.claw import advice, backend, catalog, engines, fitcheck, hardcase, modelpick
from visionClaw.claw.catalog import CODER, VISION


def refused(entry, why):
	try:
		catalog.checkEntry(entry)
	except ValueError as e:
		assert why in str(e), (why, str(e))
		return
	raise AssertionError(f"not refused: {why}")


# --- The built-in models ---

byId = {e["id"]: e for e in catalog.CATALOG}
moe = [e for e in catalog.CATALOG if catalog.isMoe(e)]
abliterated = [e for e in catalog.CATALOG if catalog.isAbliterated(e)]
# The three the owner named, and Qwen3-Coder 30B A3B for the coder's job, each in both quants, standard and abliterated.
for ident in ("qwen3.6-35b-a3b", "qwen3.5-35b-a3b", "qwen3-vl-30b-a3b", "qwen3-coder-30b-a3b"):
	for suffix in ("", "-q6k", "-abliterated", "-abliterated-q6k"):
		assert ident + suffix in byId, ident + suffix
		entry = byId[ident + suffix]
		assert catalog.isMoe(entry) and entry["activeB"] == 3.0 and entry["totalB"] in (30.0, 35.0)
		assert catalog.quantOf(entry) == ("Q6_K" if suffix.endswith("q6k") else "Q4_K_M")
assert byId["qwen3-vl-30b-a3b"]["role"] == VISION and byId["qwen3-coder-30b-a3b"]["role"] == CODER
# Qwen3.5 and 3.6 35B A3B see pictures, and are offered for coding too, from the same file.
for ident in ("qwen3.5-35b-a3b", "qwen3.6-35b-a3b"):
	vision, coder = byId[ident], byId[ident + "-coder"]
	assert vision["dir"] == coder["dir"] and coder["files"] == [f for f in vision["files"] if f["kind"] == "model"]
	assert vision["thinking"] and coder["thinking"]
assert not byId["qwen3-vl-30b-a3b"]["thinking"] and not byId["qwen3-coder-30b-a3b"]["thinking"]
# Every built-in model has an abliterated twin from mradermacher, right after it, in its own folder, like it otherwise.
# The one model without a twin: Qwen4 35B A3B. Read on Hugging Face's lists on 2026-12-06: huihui-ai had published no
# abliteration of it and mradermacher no conversion of one (the other uncensored versions there are not huihui-ai's, and
# another source needs the owner's yes). When one exists in both quants, it is added and the model taken off this list.
NO_TWIN = ("qwen4-35b-a3b",)
# Unsloth's dynamic quants have no twin: mradermacher publishes the twins in Q4_K_M and Q6_K only (docs/PLAN-unsloth.md).
for at, entry in enumerate(catalog.CATALOG):
	if catalog.isAbliterated(entry) or catalog.isDynamic(entry):
		continue
	if entry["dir"] in NO_TWIN:
		assert not any(e["dir"] == entry["dir"] + "-abliterated" for e in catalog.CATALOG), entry["id"]
		continue
	twin = byId.get(entry["id"][:-6] + "-abliterated-coder" if entry["id"].endswith("-coder") else None) or byId.get(
		entry["id"].replace("-q6k", "") + "-abliterated" + ("-q6k" if entry["id"].endswith("-q6k") else ""))
	if entry["id"].endswith("-coder-q6k"):
		twin = byId[entry["id"][:-10] + "-abliterated-coder-q6k"]
	assert twin is not None, entry["id"]
	assert twin["source"].startswith("mradermacher/") and twin["dir"] == entry["dir"] + "-abliterated", twin["id"]
	for key in ("role", "small", "thinking", "maxContext", "quant", "licence"):
		assert twin.get(key) == entry.get(key), (twin["id"], key)
	assert twin.get("suggest", True) == entry.get("suggest", True) and twin.get("edge") == entry.get("edge")
	assert all("abliterated" in f["name"].lower() for f in twin["files"]), twin["id"]
	assert abs(twin["memoryGb"] - entry["memoryGb"]) < 1.0, twin["id"]
# 32 abliterated and 24 mixture-of-experts entries of Qwen models; Gemma 4 (2026-12-04) adds 12 and 8; Qwen4 35B A3B
# (2026-12-06) adds 4 mixture-of-experts entries and no abliterated one; Gemma 4 12B and 31B (2026-12-12) add 8 abliterated.
# Unsloth's dynamic quants (2026-12-15) add 58 mixture-of-experts entries, six or five quants for each job of each model.
# The abliterations of others in Unsloth's dynamic quants (2026-12-15) add 18 abliterated entries: gbuzhf's Qwen4 35B A3B in
# one quant and Qwara's in two, for both jobs (6, all mixtures of experts, 2 of them Q4_K_M), groxaxo's six of Gemma 4 31B
# abliterated for both jobs (12).
assert len(abliterated) == 70 and len([e for e in moe if not catalog.isDynamic(e)]) == 38 and len(moe) == 100

# Qwen4 35B A3B, built in since 2026-12-06 (the owner: "I want visionclaw to offer qwen 3 models, qwen 4 models, future
# qwen 5 ... models"): for both jobs from the same files, each quant two parts in a folder of its own, every part pinned.
four4, six4 = byId["qwen4-35b-a3b"], byId["qwen4-35b-a3b-q6k"]
coder4, coderSix4 = byId["qwen4-35b-a3b-coder"], byId["qwen4-35b-a3b-coder-q6k"]
assert [f["name"] for f in four4["files"]] == ["Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf",
	"Qwen4-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf", "mmproj-F16.gguf"], four4["files"]
assert [f["name"] for f in six4["files"]] == ["Qwen4-35B-A3B-UD-Q6_K-00001-of-00002.gguf",
	"Qwen4-35B-A3B-UD-Q6_K-00002-of-00002.gguf", "mmproj-F16.gguf"], six4["files"]
assert four4["files"][0]["url"] == ("https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/"
	"85a51187d937d87d799be9a10fa30732ee31432c/UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf")
assert six4["files"][1]["url"].endswith("/UD-Q6_K/Qwen4-35B-A3B-UD-Q6_K-00002-of-00002.gguf")
assert four4["files"][2]["url"].endswith("/85a51187d937d87d799be9a10fa30732ee31432c/mmproj-F16.gguf")
assert coder4["files"] == four4["files"][:2] and coderSix4["files"] == six4["files"][:2] and coder4["dir"] == four4["dir"]
# The sizes as Hugging Face gives them: 35.2 GB and 50.9 GB of weights, each part under 40 GiB.
assert sum(f["size"] for f in coder4["files"]) == 35184587040 and sum(f["size"] for f in coderSix4["files"]) == 50947469600
assert all(f["size"] <= 40 * 2 ** 30 for e in (four4, six4) for f in e["files"])
for entry in (four4, six4, coder4, coderSix4):
	assert catalog.checkEntry(copy.deepcopy(entry)) == entry, entry["id"]
	# Offered and never suggested: not measured. Its file says how many parameters it holds in all, which is more than
	# its name says (56,376,690,560, read on Hugging Face's API on 2026-12-06); 3 billion at a time is its makers' word.
	assert catalog.isMoe(entry) and not catalog.suggestable(entry) and entry["thinking"], entry["id"]
	assert entry["totalB"] == 56.4 and entry["activeB"] == 3.0 and "found" not in entry and "family" not in entry
	assert catalog.quantOf(entry) == ("Q6_K" if entry["id"].endswith("q6k") else "Q4_K_M")
# The second part of each quant holds only the per-layer table (per_layer_token_embd, 20.5 billion values; Unsloth's
# engram/README.md, read on 2026-12-09), which the engine reads from the disk as it needs it (--lazy-mode auto, "read the
# rows of such tensors from disk on demand instead of keeping them resident", in the help of b13030 the same day). It is
# marked so, and the memory figure leaves it out: what the engine held while it answered, measured on 2026-12-09 (26.2
# GB with the projector). Counted whole, the Q6_K was 49.3 GB and said not to fit a computer like the owner's
# (docs/PLAN-qwen4.md).
for entry in (four4, six4, coder4, coderSix4):
	assert [bool(f.get("onDemand")) for f in entry["files"] if f["kind"] == "model"] == [False, True], entry["id"]
assert (coder4["memoryGb"], four4["memoryGb"], coderSix4["memoryGb"], six4["memoryGb"]) == (25.4, 26.2, 30.6, 31.4)
assert not [e["id"] for e in catalog.CATALOG if not e["id"].startswith("qwen4-") and any(f.get("onDemand") for f in e["files"])]
assert four4["memoryGb"] <= 64 and six4["memoryGb"] <= 64
names4 = [catalog.modelName(e) for e in catalog.models(catalog.CATALOG)]
assert names4.index("Qwen4 35B A3B") == names4.index("Qwen3.6 35B A3B abliterated") + 1, names4
assert names4.index("Qwen4 35B A3B, used for coding") == names4.index("Qwen3.6 35B A3B abliterated, used for coding") + 1
# It is started with its first part, and every part is counted and downloaded.
shelfBuiltIn = catalog.Catalog(tempfile.mkdtemp())
model4, projector4 = shelfBuiltIn.paths(four4)
assert model4.endswith("Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf") and projector4.endswith("mmproj-F16.gguf")
# The engine that comes with VisionClaw knows its architecture (read in the llama.dll of b13030 on 2026-12-06). The
# engine is not in git; where it is in this folder, every architecture the catalog names is held against its llama.dll.
assert "qwen4exp" in catalog.ENGINE_ARCHITECTURES
bundledDll = os.path.join(harness.ROOT, "addon", "engine", "llama.dll")
if os.path.isfile(bundledDll):
	with open(bundledDll, "rb") as f:
		dllBytes = f.read()
	notNamed = [name for name in catalog.ENGINE_ARCHITECTURES if not engines.knows(dllBytes, name)]
	assert not notNamed, f"the engine in addon/engine does not name {notNamed} in its llama.dll"
# In the published list it needs the VisionClaw that reads a model in parts, 1.23.3; an older one cannot read the entry
# and leaves it out. Every other mixture of experts and abliterated model needs 1.23.0, as before.
listed4 = {m["id"]: m for m in catalog.publishedList()["models"]}
assert all(listed4[e["id"]]["minVersion"] == catalog.PARTS_VERSION == "1.23.3" for e in (four4, six4, coder4, coderSix4))
assert listed4["qwen3.6-35b-a3b"]["minVersion"] == catalog.MOE_VERSION and "minVersion" not in listed4["qwen3.5-9b"]
# A VisionClaw that has it built in leaves it out of what the list adds; one that does not is offered it from the list.
assert catalog.readList(catalog.publishedList(), "1.23.4") == ([], 0, 0, catalog.LIST_UPDATED)
assert catalog.readList({"format": catalog.LIST_FORMAT, "updated": "2026-12-06", "models": [dict(listed4["qwen4-35b-a3b"],
	id="qwen4-35b-a3b-listed", dir="qwen4-35b-a3b-listed")]}, "1.23.2")[1] == 1  # it needs a newer VisionClaw
names = [catalog.modelName(e) for e in catalog.models(catalog.CATALOG)]
assert names.index("Qwen3.5 9B abliterated") == names.index("Qwen3.5 9B") + 1
# Qwen3.6 35B A3B is in Unsloth's dynamic quants only, which are still its Q4_K_M and Q6_K.
assert [f["name"] for f in byId["qwen3.6-35b-a3b"]["files"]][0] == "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"
assert [f["name"] for f in byId["qwen3.6-35b-a3b-q6k"]["files"]][0] == "Qwen3.6-35B-A3B-UD-Q6_K.gguf"

# Who may publish what: mradermacher only abliterated models, the Qwen team and Unsloth only standard ones.
four = copy.deepcopy(byId["qwen3.5-9b-abliterated"])
refused(dict(four, abliterated=False), "the publisher is not known")
standard = copy.deepcopy(byId["qwen3.5-9b"])
refused(dict(standard, abliterated=True), "the publisher is not known")
renamed = copy.deepcopy(four)
renamed["files"][0]["name"] = renamed["files"][0]["url"].rsplit("/", 1)[1].replace("-abliterated", "")
renamed["files"][0]["url"] = renamed["files"][0]["url"].replace("abliterated.Q4", "Q4")
renamed["files"][0]["name"] = renamed["files"][0]["url"].rsplit("/", 1)[1]
refused(renamed, "an abliterated model's file is not named so")
refused(dict(copy.deepcopy(byId["qwen3.5-35b-a3b"]), activeB=None), "the active parameters are not allowed")
refused(dict(copy.deepcopy(byId["qwen3.5-35b-a3b"]), totalB=2.0), "the parameters in all are not allowed")
refused(dict(copy.deepcopy(byId["qwen3.5-35b-a3b"]), moe="yes"), "moe is not yes or no")
refused(dict(copy.deepcopy(byId["qwen3.5-35b-a3b"]), found="last week"), "the day it was found is not a day")
assert catalog.checkEntry(dict(copy.deepcopy(byId["qwen3.5-35b-a3b"]), found="2026-11-21"))["found"] == "2026-11-21"
assert "moe" not in catalog.checkEntry(copy.deepcopy(byId["qwen3.5-9b"]))

# Suggested only where measured and said yes to: Qwen3.5 35B A3B (the owner, 2026-11-21: "Suggest it"), in either quant
# and for either job, on a computer that can hold it; never Qwen3.6 35B A3B, the other mixtures of experts, anything
# abliterated or found.
assert catalog.SUGGESTED_MOE == ("qwen3.5-35b-a3b",)
assert all(catalog.suggestable(byId[i]) for i in ("qwen3.5-35b-a3b", "qwen3.5-35b-a3b-q6k", "qwen3.5-35b-a3b-coder",
	"qwen3.5-35b-a3b-coder-q6k"))
assert not any(catalog.suggestable(byId[i]) for i in ("qwen3.6-35b-a3b", "qwen3-vl-30b-a3b", "qwen3-coder-30b-a3b",
	"qwen3.5-35b-a3b-abliterated", "qwen3.5-35b-a3b-abliterated-coder"))
moe35 = byId["qwen3.5-35b-a3b"]
# Can hold it: a dedicated card, and the memory and the card's together with room beside it (as fitcheck counts).
assert catalog.canHold(moe35, 31.3, 8151) and catalog.canHold(moe35, 16, 12000) and catalog.canHold(moe35, 24, 24576)
assert not catalog.canHold(moe35, 16, 8151) and not catalog.canHold(moe35, 128, 0) and not catalog.canHold(moe35, 0, 8151)
assert catalog.canHold(byId["qwen3.5-35b-a3b-coder"], 25, 2048) == catalog.canHold(moe35, 25, 2048)  # one model for both
for ram, card in ((31.3, 8151), (64, 24576)):
	assert (catalog.recommend(VISION, ram, card), catalog.recommend(CODER, ram, card)) == (
		"qwen3.5-35b-a3b", "qwen3.5-35b-a3b-coder")
	held = fitcheck.check(moe35, fitcheck.machine(ram, [backend.Device("V0", "card", card, card, True)]))
	assert held.memoryOk and not held.heavy  # what is suggested is never one the hardware check asks about
for ram, card in ((16, 8151), (128, 0), (8, 0)):
	assert not catalog.isMoe(byId[catalog.recommend(VISION, ram, card)])

# Never suggested or picked by VisionClaw itself: the user chooses them.
for role in (VISION, CODER):
	for memory, card in ((8, 0), (31, 8192), (64, 24576), (128, 49152), (256, 98304)):
		suggested = byId[catalog.recommend(role, memory, card)]
		assert catalog.suggestable(suggested), (role, memory, card)
for purpose in (advice.PLAN, advice.SEE, advice.CODE, advice.FAST, advice.ACCESS):
	for card, ram in ((0, 8), (8151, 31), (24576, 64), (98304, 256)):
		entry, _why = advice.pick(purpose, catalog.CATALOG, card, ram, {}, False)
		assert entry is None or catalog.suggestable(entry), (purpose, card, ram, entry and entry["id"])
assert not catalog.isAbliterated(advice.hardPick(catalog.CATALOG, 24576, 64)[0])
installed = {e["id"] for e in catalog.CATALOG}
assert not any(catalog.isAbliterated(e) for role in (VISION, CODER) for e in modelpick._usable(catalog.CATALOG, installed, role))
assert any(catalog.isMoe(e) for e in modelpick._usable(catalog.CATALOG, installed, VISION))
# Unsloth's six dynamic quants of the standard 14B come after its Q4_K_M, before the abliterated one (2026-12-15).
assert [catalog.isAbliterated(e) for e in hardcase.candidates(catalog.CATALOG)] == [False] * 8 + [True] * 2

# --- New mixture-of-experts models found on Hugging Face's own lists ---

REV = "b" * 40


def sibling(name, size=19 * 2 ** 30, sha="c"):
	return {"rfilename": name, "size": size, "lfs": {"sha256": sha * 64, "size": size}}


def repoFacts(repo, files, arch="qwen35moe", licence="apache-2.0", base=None, rev=REV):
	return {"id": repo, "sha": rev, "cardData": {"license": licence, "base_model": base}, "gguf": {"architecture": arch},
		"siblings": [sibling(n, s, h) for n, s, h in files]}


LISTS = {url: [] for _publisher, url in catalog.HF_LISTINGS}
QWEN, UNSLOTH, MRADERMACHER = (url for _publisher, url in catalog.HF_LISTINGS[:3])
LISTS[QWEN] = [
	{"id": "Qwen/Qwen3.7-35B-A3B-GGUF", "createdAt": "2027-02-01T00:00:00.000Z"},
	{"id": "Qwen/Qwen3.7-35B-A3B-Base-GGUF", "createdAt": "2027-02-01T00:00:00.000Z"},  # no Base model is offered
	{"id": "Qwen/Qwen3.7-12B-GGUF", "createdAt": "2027-02-01T00:00:00.000Z"},  # no mixture of experts
	{"id": "Qwen/Qwen3.5-35B-A3B-GGUF", "createdAt": "2026-02-24T00:00:00.000Z"},  # built in, by its key: never read
	{"id": "Qwen/Qwen3.7-397B-A17B-GGUF", "createdAt": "2027-02-02T00:00:00.000Z"},  # too large in all
	{"id": "Qwen/Qwen3.7-30B-A3B-Thinking-GGUF", "createdAt": "2027-02-03T00:00:00.000Z"},  # always thinks
	{"id": "Qwen/Qwen3.8-30B-A3B-GGUF", "createdAt": "2027-01-01T00:00:00.000Z"},
	{"id": "Qwen/Qwen3.9-30B-A3B-GGUF", "createdAt": "2027-03-01T00:00:00.000Z"},
]
LISTS[UNSLOTH] = [
	{"id": "unsloth/Qwen3.7-35B-A3B-GGUF", "createdAt": "2027-02-01T10:00:00.000Z"},
	{"id": "unsloth/Qwen3.7-16B-A3B-GGUF", "createdAt": "2027-01-20T00:00:00.000Z"},  # pruned by someone else
	{"id": "unsloth/Huihui-Qwen3.7-35B-A3B-abliterated-GGUF", "createdAt": "2027-01-21T00:00:00.000Z"},  # not theirs to do
	{"id": "unsloth/Qwen3.6-35B-A3B-GGUF", "createdAt": "2026-04-16T00:00:00.000Z"},  # built in: never read
]
LISTS[MRADERMACHER] = [
	{"id": "mradermacher/Huihui-Qwen3.7-35B-A3B-abliterated-GGUF", "createdAt": "2027-02-05T00:00:00.000Z"},
	{"id": "mradermacher/Huihui-Qwen3.7-35B-A3B-abliterated-i1-GGUF", "createdAt": "2027-02-05T00:00:00.000Z"},
	{"id": "mradermacher/Qwen3.7-35B-A3B-GGUF", "createdAt": "2027-02-05T00:00:00.000Z"},  # not abliterated: not theirs
]
REPOS = {
	# The Qwen team's own conversion has no Q6_K, so Unsloth's is read next.
	"Qwen/Qwen3.7-35B-A3B-GGUF": repoFacts("Qwen/Qwen3.7-35B-A3B-GGUF", [("Qwen3.7-35B-A3B-Q4_K_M.gguf", 21 * 2 ** 30, "1"),
		("mmproj-Qwen3.7-35B-A3B-F16.gguf", 2 ** 30, "2")]),
	"unsloth/Qwen3.7-35B-A3B-GGUF": repoFacts("unsloth/Qwen3.7-35B-A3B-GGUF", [
		("Qwen3.7-35B-A3B-Q4_K_M.gguf", 21 * 2 ** 30, "3"), ("Qwen3.7-35B-A3B-UD-Q4_K_M.gguf", 22 * 2 ** 30, "4"),
		("Qwen3.7-35B-A3B-Q6_K.gguf", 28 * 2 ** 30, "5"), ("Qwen3.7-35B-A3B-UD-Q6_K_XL.gguf", 30 * 2 ** 30, "6"),
		("mmproj-F16.gguf", 2 ** 30, "7"), ("mmproj-BF16.gguf", 2 ** 30, "8"),
		("Q8_0/Qwen3.7-35B-A3B-Q8_0-00001-of-00002.gguf", 20 * 2 ** 30, "9")], base=["Qwen/Qwen3.7-35B-A3B"]),
	"unsloth/Qwen3.7-16B-A3B-GGUF": repoFacts("unsloth/Qwen3.7-16B-A3B-GGUF", [("Qwen3.7-16B-A3B-Q4_K_M.gguf", 9 * 2 ** 30, "a"),
		("Qwen3.7-16B-A3B-Q6_K.gguf", 12 * 2 ** 30, "b")], base=["someone/Qwen3.7-16B-A3B"]),
	"mradermacher/Huihui-Qwen3.7-35B-A3B-abliterated-GGUF": repoFacts(
		"mradermacher/Huihui-Qwen3.7-35B-A3B-abliterated-GGUF", [
			("Huihui-Qwen3.7-35B-A3B-abliterated.Q4_K_M.gguf", 21 * 2 ** 30, "d"),
			("Huihui-Qwen3.7-35B-A3B-abliterated.Q6_K.gguf", 28 * 2 ** 30, "e")], base="huihui-ai/Huihui-Qwen3.7-35B-A3B-abliterated"),
	# Of an architecture the bundled engine does not know: it needs a newer VisionClaw.
	"Qwen/Qwen3.9-30B-A3B-GGUF": repoFacts("Qwen/Qwen3.9-30B-A3B-GGUF", [("Qwen3.9-30B-A3B-Q4_K_M.gguf", 18 * 2 ** 30, "f"),
		("Qwen3.9-30B-A3B-Q6_K.gguf", 25 * 2 ** 30, "0")], arch="qwen39moe"),
	# Not under Apache 2.0.
	"Qwen/Qwen3.8-30B-A3B-GGUF": repoFacts("Qwen/Qwen3.8-30B-A3B-GGUF", [("Qwen3.8-30B-A3B-Q4_K_M.gguf", 18 * 2 ** 30, "1"),
		("Qwen3.8-30B-A3B-Q6_K.gguf", 25 * 2 ** 30, "2")], arch="qwen3moe", licence="other"),
}
asked = []


def fetch(url):
	asked.append(url)
	if url in LISTS:
		return copy.deepcopy(LISTS[url])
	for repo, facts in REPOS.items():
		if url == catalog.HF_REPO.format(repo=repo):
			return copy.deepcopy(facts)
	raise OSError(f"not found: {url}")


assert catalog.moeName("Qwen/Qwen3.7-35B-A3B-GGUF") == ("qwen3.7-35b-a3b", "Qwen3.7 35B A3B", 35.0, 3.0, False)
assert catalog.moeName("unsloth/Qwen3-VL-30B-A3B-Instruct-GGUF")[:2] == ("qwen3-vl-30b-a3b-instruct", "Qwen3-VL 30B A3B Instruct")
assert catalog.moeName("mradermacher/Huihui-Qwen3.7-35B-A3B-abliterated-GGUF")[0] == "qwen3.7-35b-a3b-abliterated"
for repo in ("Qwen/Qwen3.7-35B-A3B-Base-GGUF", "Qwen/Qwen3.7-12B-GGUF", "Qwen/Qwen3.7-397B-A17B-GGUF",
		"Qwen/Qwen3.7-30B-A3B-Thinking-GGUF", "unsloth/Huihui-Qwen3.7-35B-A3B-abliterated-GGUF",
		"mradermacher/Qwen3.7-35B-A3B-GGUF", "mradermacher/Huihui-Qwen3.7-35B-A3B-abliterated-i1-GGUF",
		"someone/Qwen3.7-35B-A3B-GGUF", "unsloth/Qwen3.7-35B-A3B-MTP-GGUF", None, ""):
	assert catalog.moeName(repo) is None, repo
found = catalog.findMoe(fetch, catalog.CATALOG, "2027-03-02")
# Only the fixed lists and the repositories of candidates are read; nothing built in, and nothing that is no candidate.
assert asked[:len(catalog.HF_LISTINGS)] == [url for _publisher, url in catalog.HF_LISTINGS]
assert all(url.startswith("https://huggingface.co/api/models") for url in asked)
assert not any("Qwen3.5-35B" in url or "Qwen3.6-35B" in url or "Thinking" in url or "397B" in url for url in asked), asked
assert found["names"] == ["Qwen3.7 35B A3B abliterated", "Qwen3.7 35B A3B"], found
assert found["tooNew"] == 1 and found["refused"] == 2 and not found["more"], found
assert any("no Q6_K" in why for why in found["reasons"]) and any("Apache" in why for why in found["reasons"])
assert any("Qwen team's own model" in why for why in found["reasons"]), found["reasons"]
made = {e["id"]: e for e in found["entries"]}
# Unsloth's repository also has the dynamic UD-Q6_K_XL, offered beside Q4_K_M and Q6_K since 2026-12-15 (its UD-Q4_K_M
# is no quant of the ladder, and the plain Q4_K_M comes first).
assert sorted(made) == sorted(["qwen3.7-35b-a3b", "qwen3.7-35b-a3b-q6k", "qwen3.7-35b-a3b-coder", "qwen3.7-35b-a3b-coder-q6k",
	"qwen3.7-35b-a3b-udq6kxl", "qwen3.7-35b-a3b-coder-udq6kxl",
	"qwen3.7-35b-a3b-abliterated", "qwen3.7-35b-a3b-abliterated-q6k"]), sorted(made)
assert [f["name"] for f in made["qwen3.7-35b-a3b-udq6kxl"]["files"]][0] == "Qwen3.7-35B-A3B-UD-Q6_K_XL.gguf"
seen = made["qwen3.7-35b-a3b"]
assert seen["source"] == "unsloth/Qwen3.7-35B-A3B-GGUF" and seen["found"] == "2027-03-02" and seen["role"] == VISION
assert [f["name"] for f in seen["files"]] == ["Qwen3.7-35B-A3B-Q4_K_M.gguf", "mmproj-F16.gguf"]  # the plain file, F16
assert [f["name"] for f in made["qwen3.7-35b-a3b-q6k"]["files"]][0] == "Qwen3.7-35B-A3B-Q6_K.gguf"
assert seen["thinking"] and catalog.isMoe(seen) and seen["activeB"] == 3.0 and seen["totalB"] == 35.0
assert all(f["url"].startswith(f"https://huggingface.co/unsloth/Qwen3.7-35B-A3B-GGUF/resolve/{REV}/") for f in seen["files"])
assert made["qwen3.7-35b-a3b-abliterated"]["role"] == CODER and catalog.isAbliterated(made["qwen3.7-35b-a3b-abliterated"])
for entry in found["entries"]:
	assert catalog.checkEntry(copy.deepcopy(entry)) == entry and not catalog.suggestable(entry)
# At most HF_MAX_REPOS repositories are read for one look; the rest are said to be there.
before = catalog.HF_MAX_REPOS
catalog.HF_MAX_REPOS = 1
asked.clear()
few = catalog.findMoe(fetch, catalog.CATALOG, "2027-03-02")
assert few["more"] and len(asked) == len(catalog.HF_LISTINGS) + 1 and few["refused"] == 0, (few, asked)
catalog.HF_MAX_REPOS = before
# A list that is not a list is refused; Hugging Face out of reach is said by the error.
for broken in ({"error": "x"}, "text"):
	try:
		catalog.findMoe(lambda url, broken=broken: broken, catalog.CATALOG)
		raise AssertionError("must not pass")
	except ValueError:
		pass
# The catalog keeps what was found beside the fetched list, checks it again when it is read, and keeps it when the
# fetched list is read again.
folder = tempfile.mkdtemp()
shelf = catalog.Catalog(folder)
result = shelf.lookMoe(fetch, "2027-03-02")
assert result["names"] == found["names"] and shelf.get("qwen3.7-35b-a3b")["found"] == "2027-03-02"
assert catalog.Catalog(folder).get("qwen3.7-35b-a3b-coder") is not None
assert shelf.lookMoe(fetch, "2027-03-03")["names"] == []  # found once, not again
listed = {"format": catalog.LIST_FORMAT, "updated": "2027-03-01", "models": []}
shelf.look("1.23.0", lambda url: copy.deepcopy(listed))
assert catalog.Catalog(folder).get("qwen3.7-35b-a3b") is not None
with open(os.path.join(folder, "offered.json"), encoding="utf-8") as f:
	saved = json.load(f)
saved["found"][0]["files"][0]["url"] = "https://example.com/evil.gguf"
saved["found"][1]["found"] = ""
with open(os.path.join(folder, "offered.json"), "w", encoding="utf-8") as f:
	json.dump(saved, f)
again = catalog.Catalog(folder)
assert again.get(saved["found"][0]["id"]) is None and again.get(saved["found"][1]["id"]) is None
assert again.get("qwen3.7-35b-a3b-coder") is not None

# --- Every generation of Qwen, and quants in folders and parts (the owner, 2026-12-06) ---
# "I want visionclaw to offer qwen 3 models, qwen 4 models, future qwen 5, 6, 7, 8, 9, 10, etcetera models and so on."
# Read on Hugging Face's API on 2026-12-06: Unsloth's Qwen4 35B A3B keeps each quant in a folder of its own, split into
# two parts (UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf), of the architecture qwen4exp.

# Any generation's number is read, for a mixture of experts and for a dense model.
for repo, key in (("unsloth/Qwen4-35B-A3B-GGUF", "qwen4-35b-a3b"), ("Qwen/Qwen5-30B-A3B-GGUF", "qwen5-30b-a3b"),
		("unsloth/Qwen10-35B-A3B-Instruct-GGUF", "qwen10-35b-a3b-instruct"), ("unsloth/Qwen12.5-30B-A3B-GGUF", "qwen12.5-30b-a3b")):
	assert catalog.moeName(repo)[0] == key, repo
for repo, key, words, size in (
		("unsloth/Qwen4-4B-GGUF", "qwen4-4b", "Qwen4 4B", 4.0),
		("unsloth/Qwen3-8B-GGUF", "qwen3-8b", "Qwen3 8B", 8.0),
		("Qwen/Qwen5-VL-2B-Instruct-GGUF", "qwen5-vl-2b-instruct", "Qwen5-VL 2B Instruct", 2.0),
		("unsloth/Qwen10-Coder-7B-Instruct-GGUF", "qwen10-coder-7b-instruct", "Qwen10-Coder 7B Instruct", 7.0),
		("unsloth/Qwen12.5-0.8B-GGUF", "qwen12.5-0.8b", "Qwen12.5 0.8B", 0.8),
		("unsloth/Qwen3-4B-Instruct-2507-GGUF", "qwen3-4b-instruct-2507", "Qwen3 4B Instruct 2507", 4.0),
		("mradermacher/Huihui-Qwen4-4B-abliterated-GGUF", "qwen4-4b-abliterated", "Qwen4 4B abliterated", 4.0)):
	named = catalog.denseName(repo)
	assert named is not None and named[:3] == (key, words, size), (repo, named)
# What is no model to chat with, a base model, one that always thinks, a mixture of experts, or a publisher it is not.
for repo in ("unsloth/Qwen3-Embedding-0.6B-GGUF", "Qwen/Qwen4-4B-Base-GGUF", "unsloth/Qwen4-4B-Thinking-GGUF",
		"unsloth/Qwen4-35B-A3B-GGUF", "someone/Qwen4-4B-GGUF", "unsloth/Huihui-Qwen4-4B-abliterated-GGUF",
		"mradermacher/Qwen4-4B-GGUF", "unsloth/Qwen-Image-2.1-GGUF", None, ""):
	assert catalog.denseName(repo) is None, repo

# A model published the way Qwen4 35B A3B is, under a later generation's name: Qwen4 35B A3B itself is built in since
# 2026-12-06, and a built-in model is never read again.
GB = 2 ** 30
SPLIT = [
	("UD-Q4_K_M/Qwen6-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf", 22 * GB, "1"),
	("UD-Q4_K_M/Qwen6-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf", 11 * GB, "2"),
	("UD-Q6_K/Qwen6-35B-A3B-UD-Q6_K-00001-of-00002.gguf", 27 * GB, "3"),
	("UD-Q6_K/Qwen6-35B-A3B-UD-Q6_K-00002-of-00002.gguf", 20 * GB, "4"),
	("UD-Q6_K_XL/Qwen6-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf", 28 * GB, "5"),
	("mmproj-F16.gguf", GB, "6"), ("mmproj-BF16.gguf", GB, "7")]
LISTS4 = {url: [] for _publisher, url in catalog.HF_LISTINGS}
LISTS4[UNSLOTH] = [
	{"id": "unsloth/Qwen6-35B-A3B-GGUF", "createdAt": "2026-12-03T00:00:00.000Z"},
	{"id": "unsloth/Qwen4-35B-A3B-GGUF", "createdAt": "2026-12-03T00:00:00.000Z"},  # built in since 2026-12-06: never read
	{"id": "unsloth/Qwen5-4B-GGUF", "createdAt": "2027-06-01T00:00:00.000Z"},
	{"id": "unsloth/Qwen5-2B-GGUF", "createdAt": "2027-06-01T00:00:00.000Z"},  # a part of its Q6_K is missing
	{"id": "unsloth/Qwen5-27B-GGUF", "createdAt": "2027-06-02T00:00:00.000Z"},  # above the 9B of everyday models
	{"id": "unsloth/Qwen3.5-9B-GGUF", "createdAt": "2026-02-27T00:00:00.000Z"},  # built in: never read
	{"id": "unsloth/Qwen3-Embedding-0.6B-GGUF", "createdAt": "2027-06-03T00:00:00.000Z"},  # no model to chat with
]
REPOS4 = {
	"unsloth/Qwen6-35B-A3B-GGUF": repoFacts("unsloth/Qwen6-35B-A3B-GGUF", SPLIT, arch="qwen4exp", base=["Qwen/Qwen6-35B-A3B"]),
	"unsloth/Qwen5-4B-GGUF": repoFacts("unsloth/Qwen5-4B-GGUF", [("Qwen5-4B-Q4_K_M.gguf", 3 * GB, "8"),
		("Qwen5-4B-Q6_K.gguf", 4 * GB, "9"), ("mmproj-F16.gguf", GB // 2, "a")], arch="qwen5", base=["Qwen/Qwen5-4B"]),
	"unsloth/Qwen5-2B-GGUF": repoFacts("unsloth/Qwen5-2B-GGUF", [("Qwen5-2B-Q4_K_M.gguf", GB, "b"),
		("Q6_K/Qwen5-2B-Q6_K-00001-of-00002.gguf", GB, "c")], arch="qwen5", base=["Qwen/Qwen5-2B"]),
}
asked4 = []


def fetch4(url):
	asked4.append(url)
	if url in LISTS4:
		return copy.deepcopy(LISTS4[url])
	for repo, facts in REPOS4.items():
		if url == catalog.HF_REPO.format(repo=repo):
			return copy.deepcopy(facts)
	raise OSError(f"not found: {url}")


# The engine in use knows the new architectures (the owner's engine, b13019, knows qwen4exp: read from its llama.dll).
catalog.engineKnows = lambda name: name in ("qwen4exp", "qwen5")
found4 = catalog.findMoe(fetch4, catalog.CATALOG, "2026-12-06")
catalog.engineKnows = None
assert not any("Qwen3.5-9B" in url or "Embedding" in url or "27B" in url or "Qwen4-35B" in url for url in asked4), asked4
assert found4["names"] == ["Qwen5 4B", "Qwen6 35B A3B"], found4
assert found4["tooLarge"] == ["Qwen5 27B"] and found4["refused"] == 1, found4
assert any("Q6_K" in why and "Qwen5-2B" in why for why in found4["reasons"]), found4["reasons"]
made4 = {e["id"]: e for e in found4["entries"]}
assert sorted(made4) == sorted(["qwen6-35b-a3b", "qwen6-35b-a3b-q6k", "qwen6-35b-a3b-coder", "qwen6-35b-a3b-coder-q6k",
	"qwen5-4b", "qwen5-4b-q6k", "qwen5-4b-coder", "qwen5-4b-coder-q6k"]), sorted(made4)
four = made4["qwen6-35b-a3b"]
# Every part of the quant, in order, then the projector; stored under its own name, read from its folder.
assert [f["name"] for f in four["files"]] == ["Qwen6-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf",
	"Qwen6-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf", "mmproj-F16.gguf"], four["files"]
assert four["files"][0]["url"] == ("https://huggingface.co/unsloth/Qwen6-35B-A3B-GGUF/resolve/" + REV
	+ "/UD-Q4_K_M/Qwen6-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf")
assert four["files"][2]["url"].endswith(f"/resolve/{REV}/mmproj-F16.gguf")
assert [f["name"] for f in made4["qwen6-35b-a3b-q6k"]["files"]][:2] == ["Qwen6-35B-A3B-UD-Q6_K-00001-of-00002.gguf",
	"Qwen6-35B-A3B-UD-Q6_K-00002-of-00002.gguf"]
assert catalog.isMoe(four) and four["totalB"] == 35.0 and catalog.entrySize(four) == 34 * GB
assert made4["qwen6-35b-a3b-q6k"]["memoryGb"] > four["memoryGb"] > 34
five = made4["qwen5-4b"]
assert not catalog.isMoe(five) and five["role"] == VISION and not five["small"] and five["thinking"]
assert made4["qwen5-4b-coder"]["role"] == CODER and made4["qwen5-4b-coder"]["files"] == five["files"][:1]
for entry in found4["entries"]:
	assert catalog.checkEntry(copy.deepcopy(entry)) == entry and not catalog.suggestable(entry), entry["id"]
# A model in parts is used from its first part, which brings the others (llama.cpp's own split files); its size on the
# disk is every part.
shelf4 = catalog.Catalog(tempfile.mkdtemp())
model, projector = shelf4.paths(four)
assert model.endswith("Qwen6-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf") and projector.endswith("mmproj-F16.gguf")
# Parts that are not every part of one model, in order, are refused; a folder may hold no dots.
whole = copy.deepcopy(four)
whole["files"] = whole["files"][1:]
refused(whole, "parts")
twice = copy.deepcopy(four)
twice["files"] = [twice["files"][1], twice["files"][0], twice["files"][2]]
refused(twice, "parts")
sneaky = copy.deepcopy(four)
sneaky["files"][0]["url"] = sneaky["files"][0]["url"].replace("/UD-Q4_K_M/", "/../")
refused(sneaky, "address")
deep = copy.deepcopy(four)
deep["files"][0]["url"] = deep["files"][0]["url"].replace("/UD-Q4_K_M/", "/a/b/")
refused(deep, "address")
big = copy.deepcopy(four)
big["files"][0]["size"] = 41 * GB
refused(big, "size")

# --- What a model is like on this computer ---

# What was measured on the owner's computer is kept, for the same file in both jobs; the guesses below are tested
# without it, and it is put back at the end.
measuredOnOwner = {ident: list(rows) for ident, rows in fitcheck.MEASURED.items()}
assert measuredOnOwner["qwen3.5-35b-a3b"][0][:2] == (21.0, "NVIDIA GeForce RTX 5060 Laptop GPU")
assert measuredOnOwner["qwen3.5-9b"][0][0] == measuredOnOwner["qwen3.5-9b-coder"][0][0]
assert all(ident in byId and rows for ident, rows in measuredOnOwner.items())
fitcheck.MEASURED.clear()

D = backend.Device
OWNER = fitcheck.machine(31.3, [D("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 8151, 7500, True),
	D("Vulkan1", "AMD Radeon 780M Graphics", 16000, 15000, False)], "auto", 600 * 2 ** 30, "ssd", "C:")
SMALL = fitcheck.machine(8, [D("Vulkan0", "Intel UHD Graphics", 4000, 3500, False)], "auto", 100 * 2 ** 30, "hdd", "C:")
NOCHIP = fitcheck.machine(32, [], "auto", 200 * 2 ** 30, None, "D:")
nine, moe35 = byId["qwen3.5-9b"], byId["qwen3.5-35b-a3b"]
# Where it runs is what the runtime does: whole on the card, shared with the processor, the built-in chip, the processor.
assert fitcheck.place(nine, OWNER)[0::2] == ("card", 1.0)
kind, device, share = fitcheck.place(moe35, OWNER)
assert kind == "card" and 0 < share < 0.5 and device.name.startswith("NVIDIA")
assert fitcheck.place(nine, SMALL)[0] == "chip" and fitcheck.place(nine, NOCHIP)[0] == "processor"
# The graphics setting is followed: Vulkan on the built-in chip leaves the card free; the processor only.
assert fitcheck.place(nine, OWNER._replace(choice=backend.VULKAN))[1].name == "AMD Radeon 780M Graphics"
assert fitcheck.place(nine, OWNER._replace(choice=backend.CPU))[0] == "processor"
# A mixture of experts reads only the share of its active experts for each word: much faster than a dense model of its size.
assert fitcheck.perWordGb(moe35) < fitcheck.perWordGb(nine) / 2
dense = dict(moe35, moe=False)
assert fitcheck.wordsRange(moe35, OWNER)[0] > 3 * fitcheck.wordsRange(dense, OWNER)[0]
fit = fitcheck.check(nine, OWNER, catalog.entrySize(nine))
assert not fit.heavy and fit.memoryOk and fit.diskOk and fit.words[0] > fitcheck.SPEECH_WORDS
assert fitcheck.label(fit).startswith("here about ") and fitcheck.label(fit).endswith(" words a second, a guess")
assert not fitcheck.check(moe35, OWNER, catalog.entrySize(moe35)).heavy
# Qwen4 35B A3B keeps only its first part in memory, the table being read from the disk: its Q6_K (about 29 GB) fits a
# computer like the owner's, and its Q4_K_M one of 28 GB with a card of 6 GB; neither of 16 GB with a card of 8 GB.
sixFit = fitcheck.check(six4, OWNER, 0)
assert sixFit.memoryOk and not fitcheck.label(sixFit).startswith("may not fit"), fitcheck.label(sixFit)
assert fitcheck.memoryOk(four4, fitcheck.machine(28, [D("V0", "Card", 6144, 6000, True)]))
assert fitcheck.memoryOk(four4, fitcheck.machine(16, [D("V0", "Card", 8151, 7500, True)])) is False
# Too heavy: not in the memory, slower than speech, or minutes of loading from a hard disk.
small = fitcheck.check(moe35, SMALL, catalog.entrySize(moe35))
assert small.heavy and small.memoryOk is False
assert fitcheck.label(small) == "may not fit this computer's memory: if it starts, far slower than speech"
slow = fitcheck.check(byId["qwen3-14b-q6k"], NOCHIP, 0)
assert slow.heavy and fitcheck.middle(slow.words) < fitcheck.SPEECH_WORDS and ", slower than speech" in fitcheck.label(slow)
assert not fitcheck.check(nine, NOCHIP).heavy  # Qwen3.5 9B on the processor: about 3 to 7 words a second
loading = fitcheck.check(byId["qwen3-vl-30b-a3b"], fitcheck.machine(64, [D("V0", "Big card", 24576, 24000, True)], "auto",
	500 * 2 ** 30, "hdd", "E:"))
assert loading.heavy and loading.memoryOk and loading.load[0] > fitcheck.LOAD_SLOW_SECONDS
assert not fitcheck.check(byId["qwen3.5-2b"], SMALL, 0).heavy
# Room on the drive.
assert fitcheck.diskOk(0, NOCHIP) and fitcheck.diskOk(90 * 2 ** 30, SMALL) is True
assert fitcheck.diskOk(99 * 2 ** 30, SMALL) is False and fitcheck.diskOk(5, NOCHIP._replace(diskFree=None)) is None
room = fitcheck.roomText(99 * 2 ** 30, SMALL)
assert room.startswith("There is not enough room on drive C: for this download: it needs about 101 GB") and "Nothing was downloaded" in room
# The question: the owner's own words, the facts in plain words, every guess said to be one, and how to remove it again.
question = fitcheck.question([(moe35, small)], SMALL)
assert question.startswith("Are you really sure you want to try Qwen3.5 35B A3B? Here is what to expect on this computer.")
assert "may not start at all" in question and "Loading it from your hard disk takes about" in question
assert "You can always remove it again if it does not work for you, with the button See, remove or swap models" in question
assert "If slow answers do not matter to you, you can still try it." in question and question.endswith("Try it anyway?")
assert "mixture of experts" in question and "best chosen for both jobs" in question
two = fitcheck.question([(moe35, small), (byId["qwen3-14b-q6k"], slow)], SMALL)
assert "try Qwen3.5 35B A3B and Qwen3 14B?" in two and two.endswith("Try them anyway?") and "a rough guess" in two
assert "slower than speech, which is about 3 words a second" in two
# What VisionClaw found about this computer, said once at the top of the models window.
said = fitcheck.machineText(OWNER)
assert said.startswith("What VisionClaw found about this computer: 31 GB of memory; NVIDIA GeForce RTX 5060 Laptop GPU, a "
	"dedicated graphics card, with 8 GB; AMD Radeon 780M Graphics, a graphics chip built into the processor, used through "
	"Vulkan, with 16 GB."), said
assert "drive C:, an SSD, with 600 GB free" in said and "a rough guess, not measured" in said
assert "no graphics chip the engine can use" in fitcheck.machineText(NOCHIP)
assert "a drive whose kind Windows did not say" in fitcheck.machineText(NOCHIP)
# Nothing a sighted person alone could follow, and no speed said without saying it is a guess.
for text in (question, two, said, room, fitcheck.label(fit)):
	low = text.lower()
	assert not any(word in low for word in ("click", "look at", "as you can see", "colour", "color", "icon")), text
assert all("guess" in fitcheck.label(f) or "may not fit" in fitcheck.label(f) for f in (fit, small, slow, loading))
# A speed that was measured replaces the guess, but only on a computer like the one it was measured on: the same graphics
# chip first in line, the same graphics setting, about as much memory.
saved = dict(fitcheck.MEASURED)
fitcheck.MEASURED.clear()
fitcheck.MEASURED["qwen3.5-9b"] = [(40.0, "NVIDIA GeForce RTX 5060 Laptop GPU", 31.3, "auto", "2026-11-21")]
assert fitcheck.wordsRange(nine, OWNER) == (40.0, 40.0)
assert "as measured on 2026-11-21 on a computer with the same graphics chip" in " ".join(
	fitcheck.explain(nine, fitcheck.check(nine, OWNER), OWNER))
assert fitcheck.label(fitcheck.check(nine, OWNER), True) == "here about 40 words a second, measured"
for other in (SMALL, NOCHIP, OWNER._replace(ramGb=16), OWNER._replace(choice=backend.CPU)):
	assert fitcheck.measuredHere(nine, other) is None and fitcheck.wordsRange(nine, other)[0] != fitcheck.wordsRange(nine, other)[1]
fitcheck.MEASURED.clear()
fitcheck.MEASURED.update(measuredOnOwner)
# Each measured speed is inside the range the guess gives for that computer: the figures of READ_GBPS hold there.
for ident, rows in measuredOnOwner.items():
	for words, chip, ramGb, choice, _day in rows:
		where = fitcheck.machine(ramGb, [D("Vulkan0", chip, 8151, 7500, True)], choice, 600 * 2 ** 30, "ssd", "C:")
		assert fitcheck.measuredHere(byId[ident], where)[0] == words
		saved = fitcheck.MEASURED.pop(ident)
		low, high = fitcheck.wordsRange(byId[ident], where)
		fitcheck.MEASURED[ident] = saved
		assert low <= words <= high, (ident, low, words, high)
# --- Gemma 4 by Google (the owner, 2026-12-04: "Small ones and the MoE") ---
# E2B, E4B and the 26B A4B mixture of experts, each in both quants, for both jobs, with its abliterated twin; from Unsloth,
# the twins from mradermacher; never suggested or picked; not in the published list; a fetched list adds none.
gemma = [e for e in catalog.CATALOG if catalog.isOtherFamily(e) and not catalog.isDynamic(e)]
# Unsloth's six dynamic quants of each of the five, for both jobs (2026-12-15): of the family, never suggested.
gemmaDynamic = [e for e in catalog.CATALOG if catalog.isOtherFamily(e) and catalog.isDynamic(e)]
# And groxaxo's six of Gemma 4 31B abliterated, for both jobs (2026-12-15).
assert len(gemmaDynamic) == 5 * 2 * 6 + 2 * 6 and all(e["family"] == catalog.GEMMA and not catalog.suggestable(e) for e in gemmaDynamic)
# Gemma 4 12B and 31B, the dense sizes above the everyday 9B, since 2026-12-12 at the owner's word: 16 entries more.
assert len(gemma) == 40 and all(e["family"] == catalog.GEMMA and e["licence"] == "Apache 2.0" for e in gemma)
for ident in ("gemma-4-e2b", "gemma-4-e4b", "gemma-4-12b", "gemma-4-26b-a4b", "gemma-4-31b"):
	for suffix in ("", "-q6k", "-abliterated", "-abliterated-q6k", "-coder", "-coder-q6k", "-abliterated-coder",
			"-abliterated-coder-q6k"):
		entry = byId[ident + suffix]
		assert catalog.quantOf(entry) == ("Q6_K" if suffix.endswith("q6k") else "Q4_K_M"), entry["id"]
		assert entry["source"].split("/")[0] == ("mradermacher" if "abliterated" in suffix else "unsloth"), entry["id"]
		assert not catalog.suggestable(entry) and entry["thinking"], entry["id"]
	assert byId[ident]["role"] == VISION and byId[ident + "-coder"]["role"] == CODER
	assert byId[ident]["dir"] == byId[ident + "-coder"]["dir"]
assert byId["gemma-4-26b-a4b"]["moe"] and byId["gemma-4-26b-a4b"]["activeB"] == 4.0 and byId["gemma-4-26b-a4b"]["totalB"] == 26.0
assert not catalog.isMoe(byId["gemma-4-e2b"]) and byId["gemma-4-e2b"]["small"] and not byId["gemma-4-e4b"]["small"]
# Listed after the Qwen models of each role, from the smallest to the largest, each twin right after its model.
visionNames = [catalog.modelName(e) for e in catalog.models(catalog.CATALOG) if e["role"] == VISION]
assert visionNames[-10:] == ["Gemma 4 E2B", "Gemma 4 E2B abliterated", "Gemma 4 E4B", "Gemma 4 E4B abliterated",
	"Gemma 4 12B", "Gemma 4 12B abliterated", "Gemma 4 26B A4B", "Gemma 4 26B A4B abliterated", "Gemma 4 31B",
	"Gemma 4 31B abliterated"], visionNames
# Never suggested, never picked, never in the published list (an older VisionClaw takes only Qwen models).
for role, memory, card in ((VISION, 64, 24000), (CODER, 64, 24000), (VISION, 8, 0)):
	assert not catalog.recommend(role, memory, card).startswith("gemma")
assert not any(m["id"].startswith("gemma") for m in catalog.publishedList()["models"])
# A fetched list adds no Gemma model that is not built in, and no family that is not known.
fetched = copy.deepcopy(byId["gemma-4-e4b"])
fetched.update(id="gemma-4-20b", dir="gemma-4-20b", name="Gemma 4 20B")
refused(fetched, "a model of another family is only offered built in")
refused(dict(copy.deepcopy(byId["qwen3.5-9b"]), family="llama"), "a model of another family is only offered built in")
refused(dict(copy.deepcopy(byId["gemma-4-e4b"]), family=None), "the id is not a Qwen model's")

# A long name is no reason to leave a model out. Found on 2026-12-06, the owner's first look inside NVDA: "1 more were left
# out" was mradermacher's Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated-GGUF, whose ids ("...-abliterated-coder-q6k") were
# longer than the 44 letters an id could have.
LONG = "mradermacher/Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated-GGUF"
longFacts = repoFacts(LONG, [("Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated.Q4_K_M.gguf", 18 * GB, "1"),
	("Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated.Q6_K.gguf", 24 * GB, "2"),
	("Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated.mmproj-f16.gguf", GB, "3")], arch="qwen3vlmoe",
	base=["huihui-ai/Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated"])
longMade = catalog.foundEntries(longFacts, "2026-12-06")
assert [e["id"] for e in longMade] == ["qwen3-omni-30b-a3b-instruct-abliterated", "qwen3-omni-30b-a3b-instruct-abliterated-q6k",
	"qwen3-omni-30b-a3b-instruct-abliterated-coder", "qwen3-omni-30b-a3b-instruct-abliterated-coder-q6k"], longMade
assert longMade[-1]["name"] == "Qwen3-Omni 30B A3B Instruct abliterated Q6_K, used for coding"

# --- Every generation of Gemma is looked for (the owner, 2026-12-06: "same goes for future gemma models") ---
# Unsloth's and mradermacher's lists of Gemma models under Apache 2.0 are read beside the Qwen ones; a Gemma model of any
# generation is read by its name, found in both quants, marked as found and of its family, and never suggested.
GEMMA_LISTS = [url for publisher, url in catalog.HF_LISTINGS if "gemma" in url]
assert len(GEMMA_LISTS) == 2 and all("license:apache-2.0" in url and url.startswith("https://huggingface.co/api/models?")
	for url in GEMMA_LISTS), GEMMA_LISTS
assert catalog.gemmaName("unsloth/gemma-4-E2B-it-GGUF") == ("gemma-4-e2b-it", "Gemma 4 E2B", 2.0, None, False, False)
assert catalog.gemmaName("unsloth/gemma-4-26B-A4B-it-GGUF") == ("gemma-4-26b-a4b-it", "Gemma 4 26B A4B", 26.0, 4.0, False, True)
assert catalog.gemmaName("unsloth/gemma-4-12b-it-GGUF")[1:3] == ("Gemma 4 12B", 12.0)
assert catalog.gemmaName("unsloth/gemma-3-270m-it-GGUF")[1:3] == ("Gemma 3 270M", 0.27)
assert catalog.gemmaName("mradermacher/Huihui-gemma-4-E2B-it-abliterated-v2-GGUF")[:2] == (
	"gemma-4-e2b-it-abliterated", "Gemma 4 E2B abliterated")
for gen in ("5", "6", "7", "10", "12.5"):
	assert catalog.gemmaName(f"unsloth/gemma-{gen}-E4B-it-GGUF")[1] == f"Gemma {gen} E4B", gen
	assert catalog.foundName(f"unsloth/gemma-{gen}-40B-A5B-it-GGUF")[5:] == (True, catalog.GEMMA), gen
for repo in ("unsloth/gemma-4-E2B-it-qat-GGUF", "unsloth/gemma-4-E2B-GGUF", "google/gemma-4-E2B-it-qat-q4_0-gguf",
		"unsloth/Huihui-gemma-4-E2B-it-abliterated-GGUF", "mradermacher/gemma-4-E2B-it-GGUF",
		"mradermacher/Huihui-gemma-4-E2B-it-abliterated-i1-GGUF", "mradermacher/Huihui-gemma-4-12B-agentic-fable5-abliterated-GGUF",
		"someone/gemma-5-E4B-it-GGUF", "unsloth/gemma-5-400B-A20B-it-GGUF", None, ""):
	assert catalog.gemmaName(repo) is None, repo
# The built-in Gemma 4 models are known by the same name, so they are never read again.
assert catalog.foundName(byId["gemma-4-e2b"]["source"])[0] == "gemma-4-e2b-it"
UNSLOTH_GEMMA, MRADERMACHER_GEMMA = GEMMA_LISTS
LISTS5 = {url: [] for _publisher, url in catalog.HF_LISTINGS}
LISTS5[UNSLOTH_GEMMA] = [
	{"id": "unsloth/gemma-5-E4B-it-GGUF", "createdAt": "2027-04-02T00:00:00.000Z"},
	{"id": "unsloth/gemma-5-E8B-it-GGUF", "createdAt": "2027-04-02T00:00:00.000Z"},  # its file says 15B in all
	{"id": "unsloth/gemma-5-12b-it-GGUF", "createdAt": "2027-04-03T00:00:00.000Z"},  # above 9B by its name: never read
	{"id": "unsloth/gemma-5-40B-A5B-it-GGUF", "createdAt": "2027-04-01T00:00:00.000Z"},
	{"id": "unsloth/gemma-5-E2B-it-qat-GGUF", "createdAt": "2027-04-04T00:00:00.000Z"},  # a QAT conversion: never read
	{"id": "unsloth/gemma-4-E2B-it-GGUF", "createdAt": "2026-04-01T00:00:00.000Z"},  # built in: never read
	{"id": "unsloth/gemma-5-E2B-it-GGUF", "createdAt": "2027-03-01T00:00:00.000Z"},  # under another licence
]
LISTS5[MRADERMACHER_GEMMA] = [{"id": "mradermacher/Huihui-gemma-5-E4B-it-abliterated-GGUF", "createdAt": "2027-04-05T00:00:00.000Z"}]


def gemmaFacts(repo, stem, inAll, base, licence="apache-2.0", moe=False):
	facts = repoFacts(repo, [(f"{stem}{dot}Q4_K_M.gguf", 3 * GB, "d"), (f"{stem}{dot}Q6_K.gguf", 4 * GB, "e"),
		(projector, GB // 2, "f")], arch="gemma5", licence=licence, base=base)
	facts["gguf"]["total"] = inAll
	return facts


dot, projector = "-", "mmproj-F16.gguf"
REPOS5 = {
	"unsloth/gemma-5-E4B-it-GGUF": gemmaFacts("unsloth/gemma-5-E4B-it-GGUF", "gemma-5-E4B-it", 7900000000,
		["google/gemma-5-E4B-it"]),
	"unsloth/gemma-5-E8B-it-GGUF": gemmaFacts("unsloth/gemma-5-E8B-it-GGUF", "gemma-5-E8B-it", 15000000000,
		["google/gemma-5-E8B-it"]),
	"unsloth/gemma-5-40B-A5B-it-GGUF": gemmaFacts("unsloth/gemma-5-40B-A5B-it-GGUF", "gemma-5-40B-A5B-it", 40000000000,
		["google/gemma-5-40B-A5B-it"]),
	"unsloth/gemma-5-E2B-it-GGUF": gemmaFacts("unsloth/gemma-5-E2B-it-GGUF", "gemma-5-E2B-it", 4600000000,
		["google/gemma-5-E2B-it"], licence="gemma"),
}
dot, projector = ".", "Huihui-gemma-5-E4B-it-abliterated.mmproj-f16.gguf"
REPOS5["mradermacher/Huihui-gemma-5-E4B-it-abliterated-GGUF"] = gemmaFacts(
	"mradermacher/Huihui-gemma-5-E4B-it-abliterated-GGUF", "Huihui-gemma-5-E4B-it-abliterated", 7900000000,
	["huihui-ai/Huihui-gemma-5-E4B-it-abliterated"])
asked5 = []


def fetch5(url):
	asked5.append(url)
	if url in LISTS5:
		return copy.deepcopy(LISTS5[url])
	for repo, facts in REPOS5.items():
		if url == catalog.HF_REPO.format(repo=repo):
			return copy.deepcopy(facts)
	raise OSError(f"not found: {url}")


catalog.engineKnows = lambda name: name == "gemma5"
found5 = catalog.findMoe(fetch5, catalog.CATALOG, "2027-04-10")
catalog.engineKnows = None
assert not any("12b" in url or "qat" in url or "gemma-4" in url for url in asked5), asked5
assert found5["names"] == ["Gemma 5 E4B abliterated", "Gemma 5 E4B", "Gemma 5 40B A5B"], found5
assert found5["tooLarge"] == ["Gemma 5 12B", "Gemma 5 E8B"], found5
assert found5["refused"] == 1 and any("Apache" in why and "gemma-5-E2B" in why for why in found5["reasons"]), found5
made5 = {e["id"]: e for e in found5["entries"]}
assert sorted(made5) == sorted(f"{key}{suffix}" for key in ("gemma-5-e4b-it", "gemma-5-e4b-it-abliterated",
	"gemma-5-40b-a5b-it") for suffix in ("", "-q6k", "-coder", "-coder-q6k")), sorted(made5)
for entry in found5["entries"]:
	assert entry["family"] == catalog.GEMMA and entry["found"] == "2027-04-10" and entry["thinking"], entry["id"]
	assert catalog.isOtherFamily(entry) and catalog.isFound(entry) and not catalog.suggestable(entry), entry["id"]
	assert catalog.checkEntry(copy.deepcopy(entry)) == entry, entry["id"]
assert made5["gemma-5-e4b-it"]["role"] == VISION and made5["gemma-5-e4b-it-coder"]["role"] == CODER
assert catalog.quantOf(made5["gemma-5-e4b-it-q6k"]) == "Q6_K" and not made5["gemma-5-e4b-it"]["small"]
assert made5["gemma-5-40b-a5b-it"]["moe"] and made5["gemma-5-40b-a5b-it"]["totalB"] == 40.0
assert made5["gemma-5-e4b-it-abliterated"]["source"].startswith("mradermacher/")
# Kept beside the fetched list and read again from the disk; a fetched list still adds no Gemma model that is not built
# in; a found Gemma from another publisher is refused.
folder5 = tempfile.mkdtemp()
shelf5 = catalog.Catalog(folder5)
catalog.engineKnows = lambda name: name == "gemma5"
assert shelf5.lookMoe(fetch5, "2027-04-10")["names"] == found5["names"]
catalog.engineKnows = None
assert catalog.Catalog(folder5).get("gemma-5-e4b-it")["family"] == catalog.GEMMA
listed5 = {"format": catalog.LIST_FORMAT, "updated": "2027-04-01", "models": [copy.deepcopy(made5["gemma-5-e4b-it"])]}
assert catalog.readList(listed5)[:3] == ([], 0, 1)
refused(dict(copy.deepcopy(made5["gemma-5-e4b-it"]), found=""), "a model of another family is only offered built in")
foreign = copy.deepcopy(made5["gemma-5-e4b-it"])
foreign["source"] = "Qwen/gemma-5-E4B-it-GGUF"
refused(foreign, "a model of another family is only offered built in")

print("OK")
