# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Unsloth's dynamic quants (the owner, 2026-12-15; docs/PLAN-unsloth.md): the data claw/unsloth.py holds, the catalog's
entries made of it, the quant suggested by where a model runs on made-up computers, the published list an older
VisionClaw reads, and the dynamic quants of a model found on Hugging Face's own lists. Plain Python: nothing online,
nothing downloaded, no engine.

  python tests/test_unsloth.py
"""
import importlib.util
import os
import re

import harness  # noqa: F401
from visionClaw.claw import backend, catalog, fitcheck, hardcase, unsloth
from visionClaw.claw.catalog import CODER, VISION

HERE = os.path.dirname(os.path.abspath(__file__))
byId = {e["id"]: e for e in catalog.CATALOG}
DYNAMIC = ("UD-Q2_K_XL", "UD-Q3_K_XL", "UD-Q4_K_XL", "UD-Q5_K_XL", "UD-Q6_K_XL", "UD-Q8_K_XL")

# --- The ladder ---
assert catalog.DYNAMIC == DYNAMIC == unsloth.LADDER
assert catalog.QUANTS == ("UD-Q2_K_XL", "UD-Q3_K_XL", "Q4_K_M", "UD-Q4_K_XL", "UD-Q5_K_XL", "Q6_K", "UD-Q6_K_XL",
	"UD-Q8_K_XL"), "the quants, smallest first"
assert catalog.DEFAULT_QUANT == "Q4_K_M", "an older setting without a quant still means Q4_K_M"
assert catalog.quantSuffix("Q6_K") == "q6k" and catalog.quantSuffix("UD-Q4_K_XL") == "udq4kxl"
assert catalog.isDynamic("UD-Q2_K_XL") and not catalog.isDynamic("Q4_K_M") and not catalog.isDynamic("")

# --- The data: read from Hugging Face's API by tools/read_unsloth_quants.py, never by hand ---
assert re.match(r"^\d{4}-\d{2}-\d{2}$", unsloth.READ)
for folder, (repo, rev, quants) in unsloth.QUANTS.items():
	assert repo.startswith("unsloth/") and re.match(r"^[0-9a-f]{40}$", rev), folder
	assert set(quants) <= set(DYNAMIC), folder
	for quant, files in quants.items():
		assert files and all(re.match(r"^[0-9a-f]{64}$", sha) and size > 50 * 2 ** 20 and size <= 40 * 2 ** 30
			and quant.upper() in name.upper() for _f, name, size, sha, _o in files), (folder, quant)
		assert all(folder_ in ("", quant) for folder_, *_rest in files), (folder, quant)
# The tool's revisions are the catalog's own pins for the same repository, so that every quant shares the projector.
spec = importlib.util.spec_from_file_location("readUnsloth", os.path.join(HERE, "..", "tools", "read_unsloth_quants.py"))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)
assert tool.LADDER == DYNAMIC
assert {key: (repo, rev) for key, repo, rev in tool.REPOS} == {k: v[:2] for k, v in unsloth.QUANTS.items()}
for entry in catalog.CATALOG:
	pinned = unsloth.QUANTS.get(entry["dir"])
	if pinned and entry["source"] == pinned[0]:
		assert all(f"/resolve/{pinned[1]}/" in f["url"] for f in entry["files"]), entry["id"]

# Every model VisionClaw offers from Unsloth has them; Qwen2.5 Coder (Unsloth publishes no dynamic quants of it) and the
# abliterated twins (mradermacher's) have none.
EXPECTED = {"qwen3.5-0.8b", "qwen3.5-2b", "qwen3.5-4b", "qwen3.5-9b", "qwen3-14b", "qwen3-vl-30b-a3b", "qwen3-coder-30b-a3b",
	"qwen3.5-35b-a3b", "qwen3.6-35b-a3b", "qwen4-35b-a3b", "gemma-4-e2b", "gemma-4-e4b", "gemma-4-12b", "gemma-4-26b-a4b",
	"gemma-4-31b"}
assert set(unsloth.QUANTS) == EXPECTED
assert "UD-Q8_K_XL" not in unsloth.QUANTS["qwen3.5-35b-a3b"][2], "its 8-bit file is over 40 GiB"
assert sum(len(q) for _r, _v, q in unsloth.QUANTS.values()) == 89

# --- The entries ---
dynamic = [e for e in catalog.CATALOG if catalog.isDynamic(e)]
assert len(dynamic) == 148, len(dynamic)
assert len({e["id"] for e in catalog.CATALOG}) == len(catalog.CATALOG), "every id once"
for entry in dynamic:
	assert entry["dir"] in EXPECTED and not catalog.isAbliterated(entry), entry["id"]
	assert entry["source"] == unsloth.QUANTS[entry["dir"]][0], entry["id"]
	assert catalog.checkEntry(entry)["quant"] == entry["quant"], entry["id"]
	assert entry["id"] == f"{catalog.baseId(entry)}-{catalog.quantSuffix(entry['quant'])}"
	assert entry["quant"] in entry["name"] and catalog.modelName(entry) == catalog.modelName(byId[catalog.baseId(entry)])
	four = byId[catalog.baseId(entry)]
	assert four["quant"] == "Q4_K_M" and four["role"] == entry["role"] and four["dir"] == entry["dir"]
	# The same projector as the model's Q4_K_M: one file in the folder, downloaded once.
	assert [f for f in entry["files"] if f["kind"] == "mmproj"] == [f for f in four["files"] if f["kind"] == "mmproj"]
	assert catalog.storeKey(entry) == f"{entry['dir']}@{entry['quant']}"
for entry in catalog.CATALOG:
	if entry["dir"].startswith("qwen2.5-coder") or catalog.isAbliterated(entry):
		assert not catalog.isDynamic(entry), entry["id"]
# Every role of a model gets them: Qwen3.5 9B sees pictures and is used for coding; Qwen3 14B's come from Unsloth's
# repository though its Q4_K_M and Q6_K are the Qwen team's.
for ident in ("qwen3.5-9b", "qwen3.5-9b-coder", "gemma-4-e2b", "gemma-4-e2b-coder", "qwen4-35b-a3b-coder"):
	assert [catalog.quantOf(v) for v in catalog.variants(catalog.CATALOG, byId[ident])] == list(catalog.QUANTS), ident
assert [catalog.quantOf(v) for v in catalog.variants(catalog.CATALOG, byId["qwen3.5-35b-a3b"])] == list(catalog.QUANTS[:-1])
assert byId["qwen3-14b"]["source"] == "Qwen/Qwen3-14B-GGUF" and byId["qwen3-14b-udq4kxl"]["source"] == "unsloth/Qwen3-14B-GGUF"
assert byId["qwen3-14b-udq4kxl"].get("edge") is True, "still the model for hard cases"
# A model's first entry is still its Q4_K_M (the lists show one model once, chosen as before).
assert all(catalog.quantOf(e) == "Q4_K_M" for e in catalog.models(catalog.CATALOG))
# Qwen4's second part is its per-layer table, read from the disk as it is needed: not counted as memory.
q4xl = byId["qwen4-35b-a3b-udq4kxl"]
models = [f for f in q4xl["files"] if f["kind"] == "model"]
assert len(models) == 2 and not models[0].get("onDemand") and models[1].get("onDemand")
assert q4xl["memoryGb"] < byId["qwen4-35b-a3b"]["memoryGb"] + 2, "the table is not memory"
assert all("/UD-Q4_K_XL/" in f["url"] for f in models)
# Ids: any quant comes off.
assert catalog.baseId("qwen3.5-9b-coder-udq4kxl") == "qwen3.5-9b-coder" and catalog.baseId("qwen3.5-9b-q6k") == "qwen3.5-9b"
assert catalog.baseId(byId["gemma-4-12b-coder-udq8kxl"]) == "gemma-4-12b-coder"
assert catalog._modelOf(byId["qwen3.5-35b-a3b-coder-udq3kxl"]) == "qwen3.5-35b-a3b"
# Suggesting a model is as it was: only Q4_K_M entries are recommended, and a dynamic quant is no new kind of model.
assert catalog.suggestable(byId["qwen3.5-9b-udq4kxl"]) and not catalog.suggestable(byId["gemma-4-12b-udq4kxl"])
assert catalog.quantOf(byId[catalog.recommend(VISION, 31, 8151)]) in ("Q4_K_M",)

# --- What a fetched list may hold ---
raw = dict(byId["qwen3.5-9b-udq4kxl"])
assert catalog.checkEntry(raw)["quant"] == "UD-Q4_K_XL"
for wrong in ("ud-q4_k_xl", "UD-", "UD-Q4_K_XL_TOO_LONG_NAME", "UD-Q6_K_XL"):
	try:
		catalog.checkEntry(dict(raw, quant=wrong))
	except ValueError:
		continue
	raise AssertionError(f"quant {wrong} taken")
# The published list carries no dynamic quant: an older VisionClaw could not read one.
published = catalog.publishedList()["models"]
assert not any(catalog.isDynamic(e) for e in published)
assert len(published) == len([e for e in catalog.CATALOG if not catalog.isOtherFamily(e) and not catalog.isDynamic(e)])

# --- The model for hard cases: Q4_K_M first, as it was measured ---
hard = hardcase.candidates(catalog.CATALOG)
assert catalog.quantOf(hard[0]) == "Q4_K_M" and not catalog.isAbliterated(hard[0])
assert [catalog.quantOf(e) for e in hard if not catalog.isAbliterated(e)] == ["Q4_K_M"] + [
	q for q in catalog.QUANTS if q != "Q4_K_M"]

# --- Which quant is suggested on this computer ---
D = backend.Device
OWNER = fitcheck.machine(31.3, [D("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 8151, 7500, True)])
SMALLCARD = fitcheck.machine(16, [D("V0", "A card of 4 GB", 4096, 4000, True)])
CHIP = fitcheck.machine(16, [D("V0", "A graphics chip built into the processor", 8000, 7000, False)])
PROCESSOR = fitcheck.machine(8, [])
BIG = fitcheck.machine(64, [D("V0", "A card of 24 GB", 24576, 24000, True)])


def suggested(ident, here):
	entry, why = fitcheck.suggestQuant(catalog.variants(catalog.CATALOG, byId[ident]), here)
	return catalog.quantOf(entry), why


# A model whole on the card in Unsloth's own first choice: Dynamic 4-bit, or 8-bit for a small model.
quant, why = suggested("qwen3.5-9b", OWNER)
assert quant == "UD-Q4_K_XL" and why.startswith("Unsloth's first choice for this model") and "whole on your graphics card" in why
assert suggested("qwen3.5-9b-coder", OWNER)[0] == "UD-Q4_K_XL"
assert suggested("qwen3.5-0.8b", OWNER) == ("UD-Q8_K_XL",
	"Unsloth's first choice for a small model, and it is whole on your graphics card")
assert suggested("gemma-4-e2b", BIG)[0] == "UD-Q8_K_XL"
# A mixture of experts shares its work by design: where the card and the memory hold it together.
quant, why = suggested("qwen4-35b-a3b", OWNER)
assert quant == "UD-Q4_K_XL" and "fits your graphics card and memory together" in why
assert suggested("qwen3.5-35b-a3b", BIG)[0] == "UD-Q4_K_XL"
# The 2-bit quant is the floor, never a way onto the card: Qwen3 14B on an 8 GB card stays in 4-bit, shared, and says so.
quant, why = suggested("qwen3-14b", OWNER)
assert quant == "UD-Q4_K_XL" and "shares its work with the processor" in why, (quant, why)
# A smaller quant where the larger one is not whole on a small card.
assert suggested("qwen3.5-2b", SMALLCARD)[0] == "UD-Q6_K_XL"
# A built-in graphics chip or the processor alone: by the memory.
assert suggested("qwen3.5-9b", CHIP) == ("UD-Q4_K_XL", "Unsloth's first choice for this model, and it fits this computer's memory")
assert suggested("gemma-4-e2b", PROCESSOR)[0] == "UD-Q4_K_XL"
quant, why = suggested("qwen3.5-9b", PROCESSOR)
assert quant == "UD-Q2_K_XL" and "may not fit" in why
# A model without dynamic quants, and a computer whose facts are not known, keep the suggestion as before, without words.
assert suggested("qwen2.5-coder-1.5b", OWNER) == ("Q4_K_M", "")
assert suggested("qwen3.5-9b-abliterated", OWNER) == ("Q4_K_M", "")
assert fitcheck.suggestQuant(catalog.variants(catalog.CATALOG, byId["qwen3.5-9b"]), None)[1] == ""
assert catalog.quantOf(fitcheck.suggestQuant(catalog.variants(catalog.CATALOG, byId["qwen3.5-9b"]), None)[0]) == "Q4_K_M"
assert fitcheck.suggestQuant([], OWNER) == (None, "")
# The sentence says whose measurement it is.
text = fitcheck.suggestText(*fitcheck.suggestQuant(catalog.variants(catalog.CATALOG, byId["qwen3.5-9b"]), OWNER))
assert text.startswith("UD-Q4_K_XL is suggested for Qwen3.5 9B on this computer") and "VisionClaw has not measured" in text
# Every suggestion on every made-up computer is a quant the model has, with its reason in plain words.
for here in (OWNER, SMALLCARD, CHIP, PROCESSOR, BIG):
	for model in catalog.models(catalog.CATALOG):
		entry, why = fitcheck.suggestQuant(catalog.variants(catalog.CATALOG, model), here)
		assert entry in catalog.variants(catalog.CATALOG, model)
		assert bool(why) == any(catalog.isDynamic(v) for v in catalog.variants(catalog.CATALOG, model)), model["id"]
		assert "[" not in why and "_" not in why.replace("UD-", "")

# --- A model found on Hugging Face's own lists gets Unsloth's dynamic quants too ---
REV = "d" * 40


def sibling(name, size=6 * 2 ** 30, sha="e"):
	return {"rfilename": name, "size": size, "lfs": {"sha256": sha * 64, "size": size}}


facts = {"id": "unsloth/Qwen5-35B-A3B-GGUF", "sha": REV, "cardData": {"license": "apache-2.0",
	"base_model": "Qwen/Qwen5-35B-A3B"}, "gguf": {"architecture": "qwen35moe"}, "siblings": [sibling(n) for n in (
		"Qwen5-35B-A3B-Q4_K_M.gguf", "Qwen5-35B-A3B-Q6_K.gguf", "Qwen5-35B-A3B-UD-Q2_K_XL.gguf",
		"Qwen5-35B-A3B-UD-Q4_K_XL.gguf", "Qwen5-35B-A3B-UD-IQ1_S.gguf", "mmproj-F16.gguf")]}
made = catalog.foundEntries(facts, "2026-12-15")
quants = sorted({catalog.quantOf(e) for e in made})
assert quants == ["Q4_K_M", "Q6_K", "UD-Q2_K_XL", "UD-Q4_K_XL"], quants
assert len(made) == 8 and all(catalog.isFound(e) for e in made)
assert {e["id"] for e in made} >= {"qwen5-35b-a3b-udq4kxl", "qwen5-35b-a3b-coder-udq2kxl"}, [e["id"] for e in made]
assert all(f["url"].endswith("Qwen5-35B-A3B-UD-Q4_K_XL.gguf") for e in made if e["quant"] == "UD-Q4_K_XL"
	for f in e["files"] if f["kind"] == "model")
# mradermacher's abliterated conversions have no dynamic quants: none is looked for there.
assert catalog.MAX_FOUND >= 8 * 16

# --- Models found before 1.24.0 get their dynamic quants when the user looks again ---
# Found inside NVDA on 2026-12-15: every model "Look for newer models" had found before 1.24.0 was kept with Q4_K_M and Q6_K
# only, a look skips a model offered already, and so none of them ever got Unsloth's dynamic quants; nor did a model found on
# the Qwen team's own page, which publishes none. A look now reads Unsloth's page of each again, apart from new models.
import copy  # noqa: E402
import json  # noqa: E402
import tempfile  # noqa: E402
import urllib.error  # noqa: E402

OLD, NEW = "a" * 40, "b" * 40


def oldFacts(repo, stem, rev, base, dynamic=(), projector=None, arch="qwen3vl", projectorSha="7"):
	names = [(f"{stem}-Q4_K_M.gguf", "1"), (f"{stem}-Q6_K.gguf", "2")] + [(f"{stem}-{q}.gguf", str(i + 3))
		for i, q in enumerate(dynamic)]
	sibs = [sibling(n, 3 * 2 ** 30, s) for n, s in names]
	if projector:
		sibs.append(sibling(projector, 2 ** 29, projectorSha))
	return {"id": repo, "sha": rev, "cardData": {"license": "apache-2.0", "base_model": base}, "gguf": {"architecture": arch},
		"siblings": sibs}


knowsBefore = catalog.engineKnows
catalog.engineKnows = lambda name: name in ("qwen3", "qwen3vl")
# As 1.23.9 found them: Unsloth's vision model and the Qwen team's text model, Q4_K_M and Q6_K only.
vlOld = oldFacts("unsloth/Qwen3-VL-4B-Instruct-GGUF", "Qwen3-VL-4B-Instruct", OLD, "Qwen/Qwen3-VL-4B-Instruct",
	projector="mmproj-F16.gguf")
textOld = oldFacts("Qwen/Qwen3-8B-GGUF", "Qwen3-8B", OLD, "Qwen/Qwen3-8B", arch="qwen3")
before = [e for e in catalog.foundEntries(vlOld, "2026-12-08") + catalog.foundEntries(textOld, "2026-12-14")
	if not catalog.isDynamic(e)]
assert len(before) == 6
# Today Unsloth's pages are at a newer revision, with the dynamic quants; its projector was uploaded again under the same name.
PAGES = {
	"unsloth/Qwen3-VL-4B-Instruct-GGUF": oldFacts("unsloth/Qwen3-VL-4B-Instruct-GGUF", "Qwen3-VL-4B-Instruct", NEW,
		"Qwen/Qwen3-VL-4B-Instruct", DYNAMIC, projector="mmproj-F16.gguf", projectorSha="9"),
	"unsloth/Qwen3-8B-GGUF": oldFacts("unsloth/Qwen3-8B-GGUF", "Qwen3-8B", NEW, "Qwen/Qwen3-8B", DYNAMIC[2:4], arch="qwen3"),
}
reads = []


def hub(url):
	reads.append(url)
	if url in [u for _p, u in catalog.HF_LISTINGS]:
		return []
	for repo, facts in PAGES.items():
		if url == catalog.HF_REPO.format(repo=repo):
			return copy.deepcopy(facts)
	raise urllib.error.HTTPError(url, 404, "Not Found", None, None)


assert [key for key, _r, _o in catalog.withoutDynamic(catalog.CATALOG + before, {}, "2026-12-15")] == ["qwen3-8b",
	"qwen3-vl-4b-instruct"], "the most recently found first; nothing built in"
assert catalog.unslothRepo("Qwen/Qwen3-8B-GGUF") == "unsloth/Qwen3-8B-GGUF"
assert catalog.unslothRepo("unsloth/Qwen3-8B-GGUF") == "unsloth/Qwen3-8B-GGUF"
assert catalog.unslothRepo("mradermacher/Huihui-Qwen3-8B-abliterated-GGUF") is None
result = catalog.findMoe(hub, catalog.CATALOG + before, "2026-12-15", {})
assert result["dynamic"] == ["Qwen3 8B", "Qwen3-VL 4B Instruct"], result
assert result["checked"] == {"qwen3-8b": "2026-12-15", "qwen3-vl-4b-instruct": "2026-12-15"}
added = {e["id"]: e for e in result["entries"]}
assert sorted(added) == sorted(["qwen3-8b-udq4kxl", "qwen3-8b-udq5kxl"] + [f"qwen3-vl-4b-instruct{r}-{catalog.quantSuffix(q)}"
	for r in ("", "-coder") for q in DYNAMIC]), sorted(added)
# The Qwen team's model gets Unsloth's dynamic quants, from Unsloth's page, in the same folder: one model in the list.
eight = added["qwen3-8b-udq4kxl"]
assert eight["source"] == "unsloth/Qwen3-8B-GGUF" and eight["dir"] == "qwen3-8b" and eight["role"] == CODER
assert all(f["url"].startswith(f"https://huggingface.co/unsloth/Qwen3-8B-GGUF/resolve/{NEW}/") for f in eight["files"])
offeredNow = catalog.CATALOG + before + result["entries"]
assert [catalog.quantOf(v) for v in catalog.variants(offeredNow, before[-2])] == ["Q4_K_M", "UD-Q4_K_XL", "UD-Q5_K_XL", "Q6_K"]
# Unsloth's own model keeps the projector it has here, the file that may be on this computer already, not the one uploaded
# again; the dynamic model file is read at the page's revision of today.
vision = added["qwen3-vl-4b-instruct-udq4kxl"]
projector = [f for f in vision["files"] if f["kind"] == "mmproj"][0]
assert projector == [f for f in before[0]["files"] if f["kind"] == "mmproj"][0] and f"/{OLD}/" in projector["url"]
assert f"/{NEW}/" in vision["files"][0]["url"] and vision["files"][0]["name"] == "Qwen3-VL-4B-Instruct-UD-Q4_K_XL.gguf"
assert all(catalog.checkEntry(copy.deepcopy(e)) == e and catalog.isFound(e) for e in result["entries"])
assert [catalog.quantOf(v) for v in catalog.variants(offeredNow, before[0])] == list(catalog.QUANTS)
# Read only Hugging Face's own lists and these pages, apart from the new models' budget.
assert all(url.startswith("https://huggingface.co/api/models") for url in reads)
# Read once: a model read for them is not read again for DYNAMIC_AGAIN_DAYS, whatever was found; then again.
assert catalog.withoutDynamic(catalog.CATALOG + before, result["checked"], "2026-12-20") == []
assert len(catalog.withoutDynamic(catalog.CATALOG + before, result["checked"], "2027-01-20")) == 2
# A model with dynamic quants already, a built-in one and an abliterated one are never read for them.
assert catalog.withoutDynamic(offeredNow, {}, "2026-12-15") == []
# Where Unsloth has no page of the model, that is kept as read; where Hugging Face was out of reach for a moment, it is not.
PAGES.pop("unsloth/Qwen3-8B-GGUF")
missing = catalog.findMoe(hub, catalog.CATALOG + before, "2026-12-15", {"qwen3-vl-4b-instruct": "2026-12-15"})
assert missing["dynamic"] == [] and missing["checked"] == {"qwen3-8b": "2026-12-15"} and missing["entries"] == [], missing


def outOfReach(url):
	if url in [u for _p, u in catalog.HF_LISTINGS]:
		return []
	raise urllib.error.URLError("timed out")


assert catalog.findMoe(outOfReach, catalog.CATALOG + before, "2026-12-15", {})["checked"] == {}
# At most HF_MAX_DYNAMIC pages are read for them in one look; the rest are said to be there.
limit = catalog.HF_MAX_DYNAMIC
catalog.HF_MAX_DYNAMIC = 1
few = catalog.findMoe(hub, catalog.CATALOG + before, "2026-12-15", {})
assert few["more"] and len(few["checked"]) == 1
catalog.HF_MAX_DYNAMIC = limit
assert catalog.HF_MAX_DYNAMIC >= 10, "a user who looked before 1.24.0 has about ten models found; one look reads them all"

# The catalog keeps the entries and the days on the disk, through a look at VisionClaw's own list too.
PAGES["unsloth/Qwen3-8B-GGUF"] = oldFacts("unsloth/Qwen3-8B-GGUF", "Qwen3-8B", NEW, "Qwen/Qwen3-8B", DYNAMIC, arch="qwen3")
folder = tempfile.mkdtemp()
with open(os.path.join(folder, "offered.json"), "w", encoding="utf-8") as f:
	json.dump({"format": catalog.LIST_FORMAT, "updated": "", "models": [], "found": before}, f)
shelf = catalog.Catalog(folder)
assert shelf.lookMoe(hub, "2026-12-15")["dynamic"] == ["Qwen3 8B", "Qwen3-VL 4B Instruct"]
again = catalog.Catalog(folder)
assert again.get("qwen3-8b-udq8kxl") is not None and again.get("qwen3-vl-4b-instruct-coder-udq2kxl") is not None
assert again.get("qwen3-8b") is not None and again.get("qwen3-vl-4b-instruct-q6k") is not None, "nothing found before is lost"
again.look("1.24.1", lambda url: {"format": catalog.LIST_FORMAT, "updated": "2026-12-15", "models": []})
with open(os.path.join(folder, "offered.json"), encoding="utf-8") as f:
	assert json.load(f)["dynamicRead"] == {"qwen3-8b": "2026-12-15", "qwen3-vl-4b-instruct": "2026-12-15"}
reads.clear()
assert again.lookMoe(hub, "2026-12-16")["dynamic"] == [] and not any("/api/models/unsloth" in url for url in reads)
catalog.engineKnows = knowsBefore

# --- Whole models are kept, the newest first ---
# In 1.24.0 the found entries were cut to 136 by count, and a look that added dynamic quants took the oldest models' entries.
many = []
for n in range(catalog.MAX_FOUND_MODELS + 3):
	many += [{"dir": f"m{n}", "id": f"m{n}"}, {"dir": f"m{n}", "id": f"m{n}-q6k"}]
many += [{"dir": "m0", "id": "m0-udq4kxl"}]
kept = catalog.keepFound(many)
folders = {e["dir"] for e in kept}
assert len(folders) == catalog.MAX_FOUND_MODELS and "m0" in folders and "m3" not in folders and "m4" in folders
assert {e["id"] for e in kept if e["dir"] == "m0"} == {"m0", "m0-q6k", "m0-udq4kxl"}, "a model is kept whole"
assert catalog.MAX_FOUND >= catalog.MAX_FOUND_MODELS * 16
# The model an abliterated one was made from, for the models window.
assert catalog.standardOf(catalog.CATALOG, byId["qwen3.5-9b-abliterated"])["id"] == "qwen3.5-9b"
assert catalog.standardOf(catalog.CATALOG, byId["qwen3.5-9b-abliterated-coder"])["id"] == "qwen3.5-9b-coder"
assert catalog.standardOf(catalog.CATALOG, byId["qwen3.5-9b"]) is None

print("OK")
