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
assert len(dynamic) == 164, len(dynamic)
assert len({e["id"] for e in catalog.CATALOG}) == len(catalog.CATALOG), "every id once"
for entry in (e for e in dynamic if not catalog.isAbliterated(e)):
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
	if entry["dir"].startswith("qwen2.5-coder") or (catalog.isAbliterated(entry) and not catalog.byOthers(entry)):
		assert not catalog.isDynamic(entry), entry["id"]
# Every role of a model gets them: Qwen3.5 9B sees pictures and is used for coding; Qwen3 14B's come from Unsloth's
# repository though its Q4_K_M and Q6_K are the Qwen team's.
for ident in ("qwen3.5-9b", "qwen3.5-9b-coder", "gemma-4-e2b", "gemma-4-e2b-coder", "qwen4-35b-a3b-coder"):
	assert [catalog.quantOf(v) for v in catalog.variants(catalog.CATALOG, byId[ident])] == list(catalog.QUANTS), ident
assert [catalog.quantOf(v) for v in catalog.variants(catalog.CATALOG, byId["qwen3.5-35b-a3b"])] == list(catalog.QUANTS[:-1])
assert byId["qwen3-14b"]["source"] == "Qwen/Qwen3-14B-GGUF" and byId["qwen3-14b-udq4kxl"]["source"] == "unsloth/Qwen3-14B-GGUF"
assert byId["qwen3-14b-udq4kxl"].get("edge") is True, "still the model for hard cases"
# A model's first entry is still its Q4_K_M (the lists show one model once, chosen as before), but for gbuzhf's abliteration,
# which is in UD-Q4_K_XL only.
assert [e["id"] for e in catalog.models(catalog.CATALOG) if catalog.quantOf(e) != "Q4_K_M"] == [
	"qwen4-35b-a3b-abliterated-gbuzhf-udq4kxl", "qwen4-35b-a3b-abliterated-gbuzhf-coder-udq4kxl"]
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
# The published list carries no dynamic quant: an older VisionClaw could not read one. Nor an abliteration of gbuzhf, Qwara
# or groxaxo, whom an older VisionClaw does not know.
published = catalog.publishedList()["models"]
assert not any(catalog.isDynamic(e) or catalog.byOthers(e) for e in published)
assert len(published) == len([e for e in catalog.CATALOG if not catalog.isOtherFamily(e) and not catalog.isDynamic(e)]) - 2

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

# --- Abliterations other publishers made into Unsloth's dynamic quants (the owner, 2026-12-15) ---
# "You must also offer these abliterated ud-quant dynamic models, visionclaw should also look for abliterated ud-quant dynamic
# quant gemma models and offer those too", naming gbuzhf's and Qwara's Qwen4 35B A3B. Read on Hugging Face's API that day by
# tools/read_unsloth_quants.py; groxaxo is the one publisher of an abliterated Gemma 4 in them whose page states a licence.
assert catalog.DYNAMIC_ABLITERATED_PUBLISHERS == ("gbuzhf", "Qwara", "groxaxo")
assert {repo.split("/")[0] for repo, _r, _p, _q in unsloth.ABLITERATED.values()} == set(catalog.DYNAMIC_ABLITERATED_PUBLISHERS)
assert {key: (repo, rev) for key, repo, rev in tool.ABLITERATED_REPOS} == {k: v[:2] for k, v in unsloth.ABLITERATED.items()}
assert {k: sorted(v[3]) for k, v in unsloth.ABLITERATED.items()} == {
	"qwen4-35b-a3b-abliterated-gbuzhf": ["UD-Q4_K_XL"],
	"qwen4-35b-a3b-abliterated-qwara": ["Q4_K_M", "UD-Q3_K_XL"],
	"gemma-4-31b-abliterated": sorted(DYNAMIC)}, "only Q4_K_M and the ladder: not 1-bit, not IQ3, not IQ4_XS"
for folder, (repo, rev, projector, quants) in unsloth.ABLITERATED.items():
	assert re.match(r"^[0-9a-f]{40}$", rev) and repo.split("/")[0] in catalog.DYNAMIC_ABLITERATED_PUBLISHERS, folder
	for quant, files in quants.items():
		assert all("ablit" in name.lower() and folder_ == "" and re.match(r"^[0-9a-f]{64}$", sha) and size <= 40 * 2 ** 30
			for folder_, name, size, sha, _o in files), (folder, quant)
		# Qwen4's second part is its per-layer table, read from the disk as needed; the same file as Unsloth's own.
		if folder.startswith("qwen4"):
			assert [o for *_x, o in files] == [False, True] and files[1][3] == unsloth.QUANTS["qwen4-35b-a3b"][2][
				"UD-Q4_K_XL"][1][3], (folder, quant)
# Each Qwen4 abliteration is a model of its own, in a folder of its own, for both jobs, with its own repository's projector
# (byte for byte Unsloth's); never suggested; the model it was made from is Qwen4 35B A3B.
for ident, quant, publisher in (("qwen4-35b-a3b-abliterated-gbuzhf-udq4kxl", "UD-Q4_K_XL", "gbuzhf"),
		("qwen4-35b-a3b-abliterated-gbuzhf-coder-udq4kxl", "UD-Q4_K_XL", "gbuzhf"),
		("qwen4-35b-a3b-abliterated-qwara", "Q4_K_M", "Qwara"), ("qwen4-35b-a3b-abliterated-qwara-udq3kxl", "UD-Q3_K_XL", "Qwara"),
		("qwen4-35b-a3b-abliterated-qwara-coder", "Q4_K_M", "Qwara")):
	entry = byId[ident]
	assert catalog.checkEntry(copy.deepcopy(entry)) == entry, ident
	assert catalog.quantOf(entry) == quant and catalog.byOthers(entry) == publisher and not catalog.suggestable(entry)
	assert entry["dir"] == f"qwen4-35b-a3b-abliterated-{publisher.lower()}" and entry["source"].startswith(publisher + "/")
	assert catalog.isMoe(entry) and entry["thinking"] and f"abliterated by {publisher}" in entry["name"]
	assert catalog.standardOf(catalog.CATALOG, entry)["role"] == entry["role"]
	assert catalog.standardOf(catalog.CATALOG, entry)["dir"] == "qwen4-35b-a3b"
	projectors = [f for f in entry["files"] if f["kind"] == "mmproj"]
	assert len(projectors) == (1 if entry["role"] == VISION else 0)
	assert all(f["sha256"] == "3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6" for f in projectors)
	assert all(f"huggingface.co/{entry['source']}/resolve/" in f["url"] for f in entry["files"]), ident
	assert entry["memoryGb"] < 30, "the per-layer table is not memory"
assert [catalog.quantOf(v) for v in catalog.variants(catalog.CATALOG, byId["qwen4-35b-a3b-abliterated-qwara"])] == [
	"UD-Q3_K_XL", "Q4_K_M"]
assert "qwen4-35b-a3b-abliterated-qwara-q6k" not in byId, "Qwara publishes no Q6_K"
# groxaxo's quants of Gemma 4 31B abliterated join that model, huihui-ai's abliteration v2 as mradermacher's Q4_K_M and Q6_K
# are: the same folder and the same projector, mradermacher's, a file every quant of the folder shares (groxaxo publishes
# the projector in BF16 only).
for ident in ("gemma-4-31b-abliterated", "gemma-4-31b-abliterated-coder"):
	kinds = catalog.variants(catalog.CATALOG, byId[ident])
	assert [catalog.quantOf(v) for v in kinds] == list(catalog.QUANTS), ident
	for kind in kinds:
		assert kind["dir"] == "gemma-4-31b-abliterated" and catalog.isAbliterated(kind) and kind["family"] == catalog.GEMMA
		assert [f for f in kind["files"] if f["kind"] == "mmproj"] == [f for f in byId[ident]["files"] if f["kind"] == "mmproj"]
		assert catalog.byOthers(kind) == ("groxaxo" if catalog.isDynamic(kind) else ""), kind["id"]
		model = [f for f in kind["files"] if f["kind"] == "model"]
		assert all(f["url"].startswith(f"https://huggingface.co/{kind['source']}/resolve/") for f in model)
assert catalog.standardOf(catalog.CATALOG, byId["gemma-4-31b-abliterated-udq4kxl"])["id"] == "gemma-4-31b"
# The other abliterated twins have none: mradermacher publishes none, and no other publisher was read for them.
assert not any(catalog.isDynamic(v) for v in catalog.variants(catalog.CATALOG, byId["gemma-4-26b-a4b-abliterated"]))
# Which quant is suggested for them follows where they run, as for any model with dynamic quants; never the model itself.
assert suggested("gemma-4-31b-abliterated", BIG)[0] == "UD-Q4_K_XL"
assert catalog.quantOf(fitcheck.suggestQuant(catalog.variants(catalog.CATALOG,
	byId["qwen4-35b-a3b-abliterated-gbuzhf-udq4kxl"]), OWNER)[0]) == "UD-Q4_K_XL"

# What a fetched or found list may hold: an abliteration of these publishers only, named so ("ablit" is gbuzhf's word).
qwara = copy.deepcopy(byId["qwen4-35b-a3b-abliterated-qwara"])
for wrong in (dict(qwara, abliterated=False), dict(qwara, source="someone/Qwen4-35B-A3B-Unsloth-abliterated-GGUF")):
	try:
		catalog.checkEntry(wrong)
	except ValueError:
		continue
	raise AssertionError("taken")

# --- "Look for newer models" looks for them too: those publishers' own lists, abliterated, under Apache 2.0 ---
lists = [url for publisher, url in catalog.HF_LISTINGS if publisher in catalog.DYNAMIC_ABLITERATED_PUBLISHERS]
assert len(lists) == 3 and all("search=abliterated" in url and "license:apache-2.0" in url and "filter=gguf" in url
	for url in lists)
for repo, key, words in (
		("gbuzhf/Qwen4-35B-A3B-UD-Q4_K_XL-abliterated-GGUF", "qwen4-35b-a3b-abliterated-gbuzhf", "Qwen4 35B A3B abliterated by gbuzhf"),
		("Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF", "qwen4-35b-a3b-abliterated-qwara", "Qwen4 35B A3B abliterated by Qwara"),
		("groxaxo/Huihui-gemma-4-31B-it-abliterated-v2-GGUF", "gemma-4-31b-it-abliterated-groxaxo", "Gemma 4 31B abliterated by groxaxo"),
		("groxaxo/Huihui-Qwen5-9B-abliterated-GGUF", "qwen5-9b-abliterated-groxaxo", "Qwen5 9B abliterated by groxaxo"),
		("Qwara/Qwen6-80B-A6B-Unsloth-abliterated-GGUF", None, None),  # larger than MOE_MAX_TOTAL_B
		("deewu0809/gemma-4-26B-A4B-it-abliterated-GGUF", None, None),  # a publisher the owner did not name
		("gbuzhf/Qwen-Sharp-Arrow-Chat-Templates", None, None), ("Qwara/Qwen4-35B-A3B-Unsloth-abliterated-i1-GGUF", None, None),
		("groxaxo/Qwen4-35B-A3B-GGUF", None, None)):  # not abliterated: not theirs
	named = catalog.foundName(repo)
	assert (named and named[:2]) == ((key, words) if key else None), (repo, named)
# The built-in ones are known, so a look skips them; a new one of theirs is read and offered, every quant that is whole.
catalog.engineKnows = lambda name: name in ("qwen3", "qwen3vl", "gemma4")
newGemma = {"id": "groxaxo/Huihui-gemma-5-8B-it-abliterated-GGUF", "sha": NEW, "cardData": {"license": "apache-2.0",
	"base_model": ["huihui-ai/Huihui-gemma-5-8B-it-abliterated"]}, "gguf": {"architecture": "gemma4", "total": 8 * 10 ** 9},
	"siblings": [sibling(f"Huihui-gemma-5-8B-it-abliterated-{q}.gguf", 5 * 2 ** 30, str(i)) for i, q in enumerate(
		("UD-Q2_K_XL", "UD-Q4_K_XL", "UD-IQ1_S", "UD-Q8_K_XL"))] + [sibling("mmproj-BF16.gguf", 2 ** 29, "f"),
		sibling("Huihui-gemma-5-8B-it-UD-Q6_K_XL.gguf", 6 * 2 ** 30, "c")]}  # not named as abliterated: left out
LISTS2 = {url: [] for _p, url in catalog.HF_LISTINGS}
LISTS2[lists[2]] = [{"id": "groxaxo/Huihui-gemma-4-31B-it-abliterated-v2-GGUF", "createdAt": "2026-04-12T00:00:00.000Z"},
	{"id": newGemma["id"], "createdAt": "2027-03-01T00:00:00.000Z"}]
LISTS2[lists[1]] = [{"id": "Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF", "createdAt": "2026-12-04T00:00:00.000Z"}]
seen = []


def hub2(url):
	seen.append(url)
	if url in LISTS2:
		return LISTS2[url]
	if url == catalog.HF_REPO.format(repo=newGemma["id"]):
		return copy.deepcopy(newGemma)
	raise urllib.error.HTTPError(url, 404, "Not Found", None, None)


found = catalog.findMoe(hub2, catalog.CATALOG, "2027-03-02", {})
assert found["names"] == ["Gemma 5 8B abliterated by groxaxo"], found
assert [url for url in seen if "/api/models/" in url] == [catalog.HF_REPO.format(repo=newGemma["id"])], "built-in ones skipped"
madeNow = {e["id"]: e for e in found["entries"]}
assert sorted(madeNow) == ["gemma-5-8b-it-abliterated-groxaxo-udq2kxl", "gemma-5-8b-it-abliterated-groxaxo-udq4kxl",
	"gemma-5-8b-it-abliterated-groxaxo-udq8kxl"], sorted(madeNow)
for entry in found["entries"]:
	assert catalog.isFound(entry) and catalog.isAbliterated(entry) and entry["family"] == catalog.GEMMA
	assert entry["role"] == CODER, "no projector in F16: for coding only, as any found model"
	assert catalog.checkEntry(copy.deepcopy(entry)) == entry and not catalog.suggestable(entry)
	assert catalog.byOthers(entry) == "groxaxo"
# Never one that is not an abliteration of its maker's own model, and never one without a quant VisionClaw offers.
for change in ({"cardData": {"license": "apache-2.0", "base_model": "someone/gemma-5-8B-it-merged"}},
		{"cardData": {"license": "other", "base_model": "huihui-ai/Huihui-gemma-5-8B-it-abliterated"}},
		{"siblings": [sibling("Huihui-gemma-5-8B-it-abliterated-UD-IQ1_S.gguf")]}):
	try:
		catalog.foundEntries(dict(copy.deepcopy(newGemma), **change), "2027-03-02")
	except ValueError:
		continue
	raise AssertionError(change)
catalog.engineKnows = knowsBefore

print("OK")
