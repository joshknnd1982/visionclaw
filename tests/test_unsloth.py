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

print("OK")
