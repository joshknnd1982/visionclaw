# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The models window (dialogs.ModelsDialog) with the real wxPython and stand-ins for NVDA: every model is offered
in Q4_K_M and Q6_K, chosen with the keyboard in two lists; the suggestion is marked, never forced; the choice is
kept in the settings; an older setting without a quant means Q4_K_M; a projector already on the disk is not
counted again. Skipped when wxPython is not installed. Nothing is shown on the screen and nothing is downloaded."""
import sys
import tempfile
import types

import harness  # noqa: F401

try:
	import wx
except ImportError:
	print("wxPython is not installed; skipped.\nOK")
	sys.exit(0)

said = []
_quiet = lambda *args, **kwargs: None  # noqa: E731
sys.modules["logHandler"] = types.SimpleNamespace(log=types.SimpleNamespace(
	debug=_quiet, debugWarning=_quiet, info=_quiet, warning=_quiet, error=_quiet, exception=_quiet))
gui = types.ModuleType("gui")
gui.mainFrame = types.SimpleNamespace(prePopup=_quiet, postPopup=_quiet)
gui.messageBox = lambda question, *args, **kwargs: said.append(question) or wx.NO
sys.modules["gui"] = gui
sys.modules["ui"] = types.SimpleNamespace(message=lambda text: said.append(text))
sys.modules.setdefault("api", types.ModuleType("api"))
import builtins  # noqa: E402
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=_quiet))

from visionClaw import dialogs  # noqa: E402
from visionClaw.claw import catalog  # noqa: E402
from visionClaw.claw.catalog import CODER, VISION  # noqa: E402


class Shelf(catalog.Catalog):
	"""A catalog whose disk holds the files named in onDisk, as (folder, file name)."""

	def __init__(self, onDisk):
		super().__init__(tempfile.mkdtemp())
		self.onDisk = set(onDisk)

	def _has(self, entry, f):
		return (entry["dir"], f["name"]) in self.onDisk


def mb(n):
	return round(n / 1048576)


def items(choice):
	return [choice.GetString(at) for at in range(choice.GetCount())]


app = wx.App(False)
two = catalog.Catalog("nowhere").get("qwen3.5-2b")
# Qwen3.5 2B Q4_K_M with its projector is on the disk, from before there were quants.
shelf = Shelf([("qwen3.5-2b", f["name"]) for f in two["files"]])
conf = {"visionModel": "qwen3.5-2b", "coderModel": ""}
suggested = {VISION: catalog.recommend(VISION, 8, 0), CODER: catalog.recommend(CODER, 8, 0)}
assert suggested == {VISION: "qwen3.5-2b", CODER: "qwen2.5-coder-1.5b"}
chosenKeys = []
dialog = dialogs.ModelsDialog(None, shelf, conf, suggested, _quiet, (), chosenKeys.append)
models, quants = dialog._choices, dialog._quantChoices


def where(role, ident, window=None):
	"""Where a model is in a role's list of models."""
	return [e["id"] if e else None for e in (window or dialog)._shown[role]].index(ident)


# Every model is offered once in the list of models, the 7B and 9B included, and each says its quants; Unsloth's dynamic
# quants that are not on the computer are said together, how many and their sizes (2026-12-15).
assert [items(models[VISION])[where(VISION, ident)] for ident in ("qwen3.5-0.8b", "qwen3.5-2b", "qwen3.5-4b", "qwen3.5-9b")] == [
	"Qwen3.5 0.8B, Q4_K_M 703 MB to download, Q6_K 805 MB to download, 6 of Unsloth's dynamic quants, 594 to 1327 MB to download, multimodal: pictures and video, very small: fast, less accurate",
	"Qwen3.5 2B, Q4_K_M on this computer, Q6_K 1502 MB to download, 6 of Unsloth's dynamic quants, 922 to 2704 MB to download, multimodal: pictures and video, suggested",
	"Qwen3.5 4B, Q4_K_M 3255 MB to download, Q6_K 4004 MB to download, 6 of Unsloth's dynamic quants, 2492 to 6318 MB to download, multimodal: pictures and video",
	"Qwen3.5 9B, Q4_K_M 6293 MB to download, Q6_K 7988 MB to download, 6 of Unsloth's dynamic quants, 4806 to 13249 MB to download, multimodal: pictures and video",
], items(models[VISION])
# Mixture-of-experts and abliterated models are offered too (the owner, 2026-11-21), each saying what it is, never
# suggested; an abliterated one right after the model it comes from.
# 17 Qwen models in the vision list (Qwen4 35B A3B since 2026-12-06, its abliterations by gbuzhf and Qwara since
# 2026-12-15) and 10 of Gemma 4 (the owner, 2026-12-04; 12B and 31B since 2026-12-12); and Qwen4 35B A3B quantized with
# LookAtMyQuant, in the format of the Janas-LLM engine (the owner, 2026-12-21).
# The model for hard cases and its abliterated twin, for planning (the owner, 2026-12-22), at the end.
assert len(items(models[VISION])) == 30 and [e["id"] for e in dialog._shown[VISION][-2:]] == ["qwen3-14b-planner", "qwen3-14b-abliterated-planner"] and where(VISION, "qwen3.5-9b-abliterated") == where(VISION, "qwen3.5-9b") + 1
# Abliterated models in Unsloth's dynamic quants made by others (the owner, 2026-12-15) name their publisher, right
# after Qwen4 35B A3B; groxaxo's quants of Gemma 4 31B abliterated join its twin and the label says whose they are.
assert items(models[VISION])[where(VISION, "qwen4-35b-a3b-abliterated-gbuzhf-udq4kxl")] == (
	"Qwen4 35B A3B abliterated by gbuzhf, UD-Q4_K_XL 35418 MB to download, multimodal: pictures and video, mixture of "
	"experts: 56.4B in all, 3B at a time, abliterated: refusals taken out, not suggested"), items(models[VISION])
assert items(models[VISION])[where(VISION, "qwen4-35b-a3b-lamq-147gb")] == (
	"Qwen4 35B A3B by LookAtMyQuant, 14.7 GB 21617 MB to download, 19.1 GB 25850 MB to download, text only, mixture of "
	"experts: 56.4B in all, 3B at a time, needs the Janas-LLM engine, quantized with LookAtMyQuant, not measured with "
	"VisionClaw, not suggested"), items(models[VISION])
assert items(models[VISION])[where(VISION, "qwen4-35b-a3b-abliterated-qwara")].startswith(
	"Qwen4 35B A3B abliterated by Qwara, UD-Q3_K_XL 30308 MB to download, Q4_K_M 34412 MB to download, "), items(models[VISION])
assert {where(VISION, "qwen4-35b-a3b-abliterated-gbuzhf-udq4kxl"), where(VISION, "qwen4-35b-a3b-abliterated-qwara")} == {
	where(VISION, "qwen4-35b-a3b") + 1, where(VISION, "qwen4-35b-a3b") + 2}
assert ", 6 of Unsloth's dynamic quants, 12373 to 34541 MB to download, its dynamic quants are groxaxo's, " in (
	items(models[VISION])[where(VISION, "gemma-4-31b-abliterated")]), items(models[VISION])[where(VISION, "gemma-4-31b-abliterated")]
assert items(models[VISION])[where(VISION, "qwen3.5-9b-abliterated")] == (
	"Qwen3.5 9B abliterated, Q4_K_M 6242 MB to download, Q6_K 7894 MB to download, no dynamic quants: Unsloth makes none of "
	"abliterated models; Qwen3.5 9B has them, multimodal: pictures and video, abliterated: refusals taken out, "
	"not suggested"), items(models[VISION])
assert items(models[VISION])[where(VISION, "qwen3.6-35b-a3b")] == (
	"Qwen3.6 35B A3B, Q4_K_M 21967 MB to download, Q6_K 28808 MB to download, 6 of Unsloth's dynamic quants, 12579 to 37528 MB to download, multimodal: pictures and video, mixture of experts: 35B in all, 3B at a time")
assert items(models[VISION])[where(VISION, "qwen3-vl-30b-a3b")].startswith("Qwen3-VL 30B A3B Instruct, Q4_K_M ")
# Qwen4 35B A3B: both parts of each quant and the projector are counted as one download; the label says what its file
# holds in all, which is more than its name says; never suggested.
assert items(models[VISION])[where(VISION, "qwen4-35b-a3b")] == (
	"Qwen4 35B A3B, Q4_K_M 34412 MB to download, Q6_K 49445 MB to download, 6 of Unsloth's dynamic quants, 27257 to 60263 MB to download, multimodal: pictures and video, mixture of experts: 56.4B in all, 3B at a time"), (
	items(models[VISION])[where(VISION, "qwen4-35b-a3b")])
assert where(VISION, "qwen4-35b-a3b") == where(VISION, "qwen3.6-35b-a3b-abliterated") + 1
assert not any("suggested" in label and "not suggested" not in label for label in items(models[VISION])
	if "mixture" in label or "abliterated" in label)
# Gemma 4 by Google says what it is and is never suggested (the owner, 2026-12-04: "Small ones and the MoE").
assert items(models[VISION])[where(VISION, "gemma-4-e4b")].endswith(
	", by Google, not yet measured with VisionClaw, not suggested"), items(models[VISION])
assert "mixture of experts: 26B in all, 4B at a time" in items(models[VISION])[where(VISION, "gemma-4-26b-a4b")]
assert where(VISION, "gemma-4-e2b-abliterated") == where(VISION, "gemma-4-e2b") + 1
# Whether each model is multimodal and what it takes in (the owner, 2026-12-12), by its makers' words: Gemma 4 E2B, E4B and
# 12B also sound; in the coder list a model that sees pictures is used for text only.
assert items(models[VISION])[where(VISION, "gemma-4-12b")].startswith(
	f"Gemma 4 12B, Q4_K_M {mb(7121861440 + 175115840)} MB to download, Q6_K {mb(9786022720 + 175115840)} MB to download, "
	"6 of Unsloth's dynamic quants, 4612 to 13173 MB to download, multimodal: pictures, sound and video, by Google"), items(models[VISION])[where(VISION, "gemma-4-12b")]
assert ", multimodal: pictures and video, by Google" in items(models[VISION])[where(VISION, "gemma-4-31b")]
assert items(models[CODER])[where(CODER, "gemma-4-12b-coder")].startswith(
	"Gemma 4 12B, used for coding, Q4_K_M "), items(models[CODER])[where(CODER, "gemma-4-12b-coder")]
assert ", multimodal model, used here for text only" in items(models[CODER])[where(CODER, "gemma-4-12b-coder")]
assert all("multimodal" in label or "text only" in label for label in items(models[VISION]) + items(models[CODER])[:-1])
# Two more since 2026-12-15: the abliterations of Qwen4 35B A3B by gbuzhf and by Qwara, used for coding.
assert len(items(models[CODER])) == 33 and items(models[CODER])[-1].startswith("No coder model now")
assert items(models[CODER])[where(CODER, "qwen2.5-coder-7b")] == "Qwen2.5 Coder 7B, Q4_K_M 4466 MB to download, Q6_K 5964 MB to download, text only"
assert items(models[CODER])[where(CODER, "qwen3-coder-30b-a3b")].endswith("mixture of experts: 30B in all, 3B at a time")
# The model for hard cases is offered in the coder list too, the user's choice, and says what it is.
assert items(models[CODER])[where(CODER, "qwen3-14b")] == (
	f"Qwen3 14B, Q4_K_M {mb(9001752960)} MB to download, Q6_K {mb(12121937248)} MB to download, 6 of Unsloth's dynamic quants, "
	"5786 to 17886 MB to download, text only, for hard cases: larger and slower"), items(models[CODER])
# Its own list under the coder's: none is chosen at first, so nothing of 9 GB is added to the download unasked.
hard = dialog.hardChoice
assert items(hard) == [
	"None: never use a larger model for hard cases", f"Qwen3 14B Q4_K_M, {mb(9001752960)} MB to download, suggested",
	# Unsloth's six dynamic quants of it, offered too (2026-12-15), smallest first, Q6_K in its place among them.
	"Qwen3 14B UD-Q2_K_XL, 5786 MB to download", "Qwen3 14B UD-Q3_K_XL, 7242 MB to download",
	"Qwen3 14B UD-Q4_K_XL, 8735 MB to download", "Qwen3 14B UD-Q5_K_XL, 10058 MB to download",
	f"Qwen3 14B Q6_K, {mb(12121937248)} MB to download",
	"Qwen3 14B UD-Q6_K_XL, 12671 MB to download", "Qwen3 14B UD-Q8_K_XL, 17886 MB to download",
	f"Qwen3 14B abliterated Q4_K_M, {mb(9001749792)} MB to download, abliterated: refusals taken out, not suggested",
	f"Qwen3 14B abliterated Q6_K, {mb(12121934112)} MB to download, abliterated: refusals taken out, not suggested"], items(hard)
assert hard.GetSelection() == 0 and dialog._hardSelected() is None and dialog.hardAsk.GetValue()
# The older setting, without a quant, is Qwen3.5 2B in Q4_K_M: what the user had goes on working unchanged.
assert models[VISION].GetSelection() == where(VISION, "qwen3.5-2b")
assert catalog.quantOf(dialog._kinds[VISION][quants[VISION].GetSelection()]) == "Q4_K_M"
assert dialog._selected()[VISION]["id"] == "qwen3.5-2b"
# The quants of the chosen model, in plain words with their sizes; the suggested one is marked.
# Unsloth's model has its six dynamic quants too (2026-12-15), smallest first; without the computer's facts the suggested
# one is Q4_K_M, the quant VisionClaw was measured with.
assert items(quants[VISION]) == [
	"UD-Q2_K_XL, Unsloth Dynamic 2-bit: the smallest, for little memory, the least exact, 922 MB, 922 MB to download",
	"UD-Q3_K_XL, Unsloth Dynamic 3-bit: small, for less memory, 1106 MB, 1106 MB to download",
	"Q4_K_M, standard 4-bit: smaller and faster, the quant VisionClaw was measured with, 1222 MB, on this computer, suggested",
	"UD-Q4_K_XL, Unsloth Dynamic 4-bit: a little larger than Q4_K_M, more exact by Unsloth's measurements, 1278 MB, 1278 MB to download",
	"UD-Q5_K_XL, Unsloth Dynamic 5-bit: larger and more exact, 1399 MB, 1399 MB to download",
	"Q6_K, standard 6-bit: larger and more exact, best for writing add-ons, 1502 MB, 1502 MB to download",
	"UD-Q6_K_XL, Unsloth Dynamic 6-bit: larger still, close to the model as it was trained, 1778 MB, 1778 MB to download",
	"UD-Q8_K_XL, Unsloth Dynamic 8-bit: the largest and slowest, nearly the model as it was trained, 2704 MB, 2704 MB to download",
], items(quants[VISION])
# With no coder chosen yet, the suggested coder and its suggested quant are chosen first.
assert dialog._selected()[CODER]["id"] == "qwen2.5-coder-1.5b"
assert dialog.startBtn.GetLabel() == f"&Download ({mb(1117320768)} MB)"

# The user takes Q6_K for vision: only its own file is to download, the projector is on the disk already.
SIX = catalog.QUANTS.index("Q6_K")  # where Q6_K is in the list of an Unsloth model's quants
quants[VISION].SetSelection(SIX)
dialog._updateButton()
assert dialog._selected()[VISION]["id"] == "qwen3.5-2b-q6k"
assert dialog.startBtn.GetLabel() == f"&Download ({mb(1574961408 + 1117320768)} MB)", dialog.startBtn.GetLabel()
# Another model keeps the quant the user chose; a model of a role is always offered in both quants.
models[VISION].SetSelection(where(VISION, "qwen3.5-9b"))
dialog._modelChanged(VISION)
assert dialog._selected()[VISION]["id"] == "qwen3.5-9b-q6k" and quants[VISION].GetCount() == 8
FOUR = catalog.QUANTS.index("Q4_K_M")
assert items(quants[VISION])[FOUR].endswith(", suggested") and not items(quants[VISION])[SIX].endswith(", suggested")
for at in range(models[CODER].GetCount() - 1):
	models[CODER].SetSelection(at)
	dialog._modelChanged(CODER)
	# Q4_K_M and Q6_K for every model; Unsloth's dynamic quants besides for a model offered from Unsloth (2026-12-15).
	quantsHere = [catalog.quantOf(e) for e in dialog._kinds[CODER]]
	# The one exception: an abliteration another publisher made in Unsloth's dynamic quants comes only in the quants
	# that publisher made (the owner, 2026-12-15, naming them; he was told which quants are missing): gbuzhf's Qwen4
	# 35B A3B in UD-Q4_K_XL alone, Qwara's in Q4_K_M and UD-Q3_K_XL.
	if all(catalog.byOthers(e) for e in dialog._kinds[CODER]):
		assert quantsHere in (["UD-Q4_K_XL"], ["UD-Q3_K_XL", "Q4_K_M"], ["Q4_K_M", "UD-Q3_K_XL"]), (at, quantsHere)
		continue
	# The two builds of Qwen4 35B A3B quantized with LookAtMyQuant, in Janas's own format (the owner, 2026-12-21).
	if all(catalog.isJns(e) for e in dialog._kinds[CODER]):
		assert quantsHere == ["14.7 GB", "19.1 GB"], (at, quantsHere)
		continue
	assert [q for q in quantsHere if not q.startswith("UD-")] == ["Q4_K_M", "Q6_K"], at
	assert [q for q in quantsHere if q.startswith("UD-")] in ([], list(catalog.DYNAMIC), list(catalog.DYNAMIC[:-1])), (at, quantsHere)
models[CODER].SetSelection(where(CODER, "qwen2.5-coder-7b"))
dialog._modelChanged(CODER)
quants[CODER].SetSelection(1)
assert dialog._selected()[CODER]["id"] == "qwen2.5-coder-7b-q6k"
# No coder model: there is nothing to choose in the quant list, and that is said.
models[CODER].SetSelection(where(CODER, None))
dialog._modelChanged(CODER)
assert items(quants[CODER]) == ["No coder model, so there is no quant to choose"] and dialog._selected()[CODER] is None
models[CODER].SetSelection(where(CODER, "qwen2.5-coder-7b"))
dialog._modelChanged(CODER)
assert dialog._selected()[CODER]["id"] == "qwen2.5-coder-7b-q6k"  # the quant chosen before is kept

# The choice is kept in the settings as the entry's id, and the files in use are told, so that the unused
# quant can be offered for removal.
before = dialog._missingBytes(dialog._toDownload())
# The user chooses the model for hard cases in Q4_K_M: it joins the download, and the box says it is asked about.
hard.SetSelection(1)
dialog._hardChanged()
assert dialog._toDownload()[-1]["id"] == "qwen3-14b" and dialog._missingBytes(dialog._toDownload()) == before + 9001752960
dialog.hardAsk.SetValue(False)
dialog._finished()
app.ProcessPendingEvents()
assert conf == {"visionModel": "qwen3.5-9b-q6k", "coderModel": "qwen2.5-coder-7b-q6k", "hardModel": "qwen3-14b",
	"hardCases": "always"}, conf
assert chosenKeys == [["qwen3.5-9b@Q6_K", "qwen2.5-coder-7b@Q6_K", "qwen3-14b"]], chosenKeys
dialog.Destroy()

# Opened again, the window shows what was chosen.
again = dialogs.ModelsDialog(None, shelf, conf, suggested, _quiet)
# The models on this computer come first in both lists, the rest in the catalog's order; the choice stays on the chosen one (the owner,
# 2026-12-22, of Qwen3 14B among 47: "in the coding combo box, it does not appear").
fourteen = catalog.Catalog("nowhere").get("qwen3-14b")
found14 = dialogs.ModelsDialog(None, Shelf([("qwen3-14b", f["name"]) for f in fourteen["files"]]), {"visionModel": "", "coderModel": "qwen3-14b"}, suggested, _quiet)
assert found14._shown[CODER][0]["id"] == "qwen3-14b" and found14._choices[CODER].GetSelection() == 0, [e and e["id"] for e in found14._shown[CODER]][:3]
assert items(found14._choices[CODER])[0].startswith("Qwen3 14B, Q4_K_M on this computer"), items(found14._choices[CODER])[0]
assert [e["id"] for e in found14._shown[CODER][1:] if e] == [e["id"] for e in catalog.models(shelf.entries(CODER)) if e["id"] != "qwen3-14b"]
# And in the list Vision model, where he looked for it next: it says that pictures go elsewhere, and it can be chosen.
assert items(found14._choices[VISION])[0].startswith("Qwen3 14B, used for planning, Q4_K_M on this computer") and "text only" in items(found14._choices[VISION])[0] and "pictures go to another model that sees them" in items(found14._choices[VISION])[0], items(found14._choices[VISION])[0]
found14._choices[VISION].SetSelection(0)
found14._fillQuants(VISION)
assert found14._selected()[VISION]["id"] == "qwen3-14b-planner" and found14._selected()[VISION]["files"] == found14._selected()[CODER]["files"]
assert found14._shown[CODER][-1] is None and found14._selected()[CODER]["id"] == "qwen3-14b"
assert again._choices[VISION].GetSelection() == where(VISION, "qwen3.5-9b", again) and again._quantChoices[VISION].GetSelection() == SIX
assert again._selected()[CODER]["id"] == "qwen2.5-coder-7b-q6k"
# Each list has a label before it, which NVDA reads, with a key of its own.
labels = [child.GetLabel() for child in again.GetChildren() if isinstance(child, wx.StaticText)]
assert labels == ["&Vision model:", "Vision model &quant:", "C&oder model:", "Coder model qu&ant:", "Model for &hard cases:"], labels
assert again._hardSelected()["id"] == "qwen3-14b" and not again.hardAsk.GetValue()
again.Destroy()
# Never chosen, a model for hard cases already on the disk is the one shown; "none" chosen stays none.
withHard = Shelf(list(shelf.onDisk) + [("qwen3-14b", "Qwen3-14B-Q6_K.gguf")])
seen = dialogs.ModelsDialog(None, withHard, {"visionModel": "qwen3.5-2b", "coderModel": ""}, suggested, _quiet)
assert seen._hardSelected()["id"] == "qwen3-14b-q6k" and items(seen.hardChoice)[6] == "Qwen3 14B Q6_K, on this computer"  # after Q4_K_M and four dynamic quants
assert items(seen.hardChoice)[1].endswith(", suggested")  # Q4_K_M is suggested, as for every model
seen._finished()
seen.Destroy()
never = {"visionModel": "qwen3.5-2b", "coderModel": "", "hardModel": "none"}
closed = dialogs.ModelsDialog(None, withHard, never, suggested, _quiet)
assert closed._hardSelected() is None
closed._finished()
assert never["hardModel"] == "none"
closed.Destroy()

# Suggested for what the user wants to do (the owner, 2026-11-19: "suggest model type based on hardware and the task"):
# the button is there only where the computer can be told, the reasons go into the box at the top, the suggested models
# into the lists, and nothing is downloaded or kept until the first button is pressed.
assert dialogs.ModelsDialog(None, shelf, {"visionModel": "qwen3.5-2b", "coderModel": ""}, suggested, _quiet).suggestBtn is None
asked = {"visionModel": "qwen3.5-2b", "coderModel": ""}
window = dialogs.ModelsDialog(None, shelf, asked, suggested, _quiet, machine=lambda: (8151, 31))
assert window.suggestBtn.GetLabel() == "&Suggest models for what I want to do..."
window._suggest(["access"])
text = window.text.GetValue()
assert text.startswith("This computer has 8 GB of graphics memory and 31 GB of memory. For making stubborn programs"), text
assert "For hard cases" in text and text.endswith("you can still choose others."), text
assert window._selected()[VISION]["id"] == "qwen3.5-9b" and window._hardSelected()["id"] == "qwen3-14b"
assert asked == {"visionModel": "qwen3.5-2b", "coderModel": ""}  # nothing kept yet
assert window._toDownload()[-1]["id"] == "qwen3-14b"
# On a small computer the larger model for hard cases is not put into the list, and that is said.
small = dialogs.ModelsDialog(None, shelf, {"visionModel": "qwen3.5-2b", "coderModel": ""}, suggested, _quiet, machine=lambda: (4096, 8))
small._suggest(["code", "hard"])
assert small._hardSelected() is None and "no larger model is suggested" in small.text.GetValue()
assert small._selected()[CODER]["id"] == "qwen2.5-coder-1.5b", small._selected()[CODER]["id"]
assert len(window._purposeLabels()) == len(__import__("visionClaw.claw.advice", fromlist=["x"]).PURPOSES)

# The window of the best fit (bestfitui.py) opens from a button of its own, and a build that only Janas-LLM runs is not
# downloaded without that engine: the text at the top says which button gets both.
opened = []
fit = dialogs.ModelsDialog(None, shelf, {"visionModel": "qwen3.5-2b", "coderModel": ""}, suggested, _quiet,
	bestFit=lambda: opened.append(True), janasHere=lambda: False)
assert fit.fitBtn.GetLabel() == "&Find the best fit for this computer..." and window.fitBtn is None
fit._choices[VISION].SetSelection(where(VISION, "qwen4-35b-a3b-lamq-147gb", fit))
fit._modelChanged(VISION)
fit._start()
assert not fit._working and "Find the best fit for this computer" in fit.text.GetValue() and "Nothing was downloaded" in fit.text.GetValue()
fit._otherButtons(False)
assert not fit.fitBtn.IsShown() and not fit.lookBtn.IsShown()
fit._otherButtons(True)
assert fit.fitBtn.IsShown() and fit.suggestBtn is None
fit.fitBtn.GetEventHandler().ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, fit.fitBtn.GetId()))
assert opened == [True]

# The question before models are suggested is a list of check boxes NVDA reads (the owner, 2026-11-19: "It won't let
# me check and uncheck items in the listbox"). wx.MultiChoiceDialog's list tells NVDA nothing about its check boxes,
# so it is NVDA's own CustomCheckListBox, with the question as its label and the first choice selected.
from visionClaw import checklist  # noqa: E402
assert checklist.checkListClass() is wx.CheckListBox  # no NVDA here: the plain one


class CustomCheckListBox(wx.CheckListBox):
	"""Stands in for NVDA's gui.nvdaControls.CustomCheckListBox, which reports each item's check box to NVDA."""


gui.nvdaControls = types.SimpleNamespace(CustomCheckListBox=CustomCheckListBox)
assert checklist.checkListClass() is CustomCheckListBox
labels = window._purposeLabels()
order = [ident for ident, _words, _role, _pattern in __import__("visionClaw.claw.advice", fromlist=["x"]).PURPOSES]
question = checklist.ChecksDialog(window, "What do you want VisionClaw for most?", "Suggest models",
	[labels[ident] for ident in order])
assert type(question.list) is CustomCheckListBox and question.list.GetSelection() == 0
assert [child.GetLabel() for child in question.GetChildren() if isinstance(child, wx.StaticText)] == [
	"What do you want VisionClaw for most?"]
assert question.list.GetCount() == len(order) and question.checked() == []
question.list.Check(4)
question.list.Check(0)
question.list.Check(4, False)
question.list.Check(2)
assert question.checked() == [0, 2]
assert question.FindWindow(wx.ID_OK) and question.FindWindow(wx.ID_CANCEL)
question.Destroy()
# Asked for real, what the user checked is what is suggested for; Cancel changes nothing.
answers = []


class Answered(checklist.ChecksDialog):
	def ShowModal(self):
		self.Hide()
		for at in answers[0][1]:
			self.list.Check(at)
		return answers.pop(0)[0]


checklist.ChecksDialog, plain = Answered, checklist.ChecksDialog
before = window.text.GetValue()
answers.append((wx.ID_CANCEL, [0]))
window._suggest()
assert window.text.GetValue() == before and not answers
answers.append((wx.ID_OK, [order.index("access")]))
window.text.SetValue("")
window._suggest()
assert window.text.GetValue().startswith("This computer has 8 GB of graphics memory and 31 GB of memory. For making stubborn"), (
	window.text.GetValue())
checklist.ChecksDialog = plain
del gui.nvdaControls
# Every list of check boxes in VisionClaw is made by checklist.py: the window of models on the disk, the memories
# window and a new skill's jobs too. Neither wx.MultiChoiceDialog nor a plain wx.CheckListBox is used anywhere else.
import os  # noqa: E402
import re  # noqa: E402
plugin = os.path.dirname(dialogs.__file__)
for name in sorted(os.listdir(plugin)):
	if name.endswith(".py") and name != "checklist.py":
		with open(os.path.join(plugin, name), encoding="utf-8") as f:
			source = f.read()
		assert not re.search(r"wx\.(MultiChoiceDialog|CheckListBox)\b|CustomCheckListBox", source), name
window.Destroy()
small.Destroy()

# What a model is like on this computer (the owner, 2026-11-21: "make sure the user knows what user is getting into with
# such models along with possible generation speeds according to user's individual hardware"): with the facts of the
# computer, each quant says about how fast it would write here; a model too heavy for it is asked about before it is
# downloaded, No being the default; a drive without room stops the download with why.
from visionClaw.claw import backend, fitcheck  # noqa: E402
owner = fitcheck.machine(31.3, [backend.Device("Vulkan0", "NVIDIA GeForce RTX 5060 Laptop GPU", 8151, 7500, True)], "auto",
	600 * 2 ** 30, "ssd", "C:")
tiny = fitcheck.machine(8, [backend.Device("Vulkan0", "Intel UHD Graphics", 4000, 3500, False)], "auto", 100 * 2 ** 30, "hdd", "C:")
fits = dialogs.ModelsDialog(None, shelf, {"visionModel": "qwen3.5-2b", "coderModel": ""}, suggested, _quiet, here=owner)
assert all(", here about " in label and label.endswith(", a guess") for label in items(fits._quantChoices[VISION])), (
	items(fits._quantChoices[VISION]))
fits.Destroy()
heavy = dialogs.ModelsDialog(None, shelf, {"visionModel": "qwen3.5-2b", "coderModel": ""}, suggested, _quiet, here=tiny)
heavy._choices[VISION].SetSelection(where(VISION, "qwen3.5-35b-a3b", heavy))
heavy._modelChanged(VISION)
assert items(heavy._quantChoices[VISION])[FOUR].endswith("may not fit this computer's memory: if it starts, far slower than speech")
said.clear()
heavy._start()
assert not heavy._working and len(said) == 1, said  # asked, and No (the stand-in's answer) downloads nothing
assert said[0].startswith("Are you really sure you want to try Qwen3.5 35B A3B? Here is what to expect on this computer.")
assert "You can always remove it again if it does not work for you" in said[0] and said[0].endswith("Try it anyway?")
assert "If slow answers do not matter to you, you can still try it." in said[0] and "hard disk" in said[0]
# A model already in use is not asked about again, and a light one never.
said.clear()
heavy._choices[VISION].SetSelection(where(VISION, "qwen3.5-2b", heavy))
heavy._modelChanged(VISION)
assert heavy._heavyOk([heavy._selected()[VISION]], 0) and said == []
# No room on the drive: the download does not start, and the box says why and how much room is needed.
full = fitcheck.machine(31.3, owner.devices, "auto", 5 * 2 ** 30, "ssd", "C:")
heavy._here = full
heavy._choices[VISION].SetSelection(where(VISION, "qwen3.5-9b", heavy))
heavy._modelChanged(VISION)
heavy._start()
assert not heavy._working and heavy.text.GetValue().startswith("There is not enough room on drive C: for this download")
heavy.Destroy()

# The window of the models on the disk asks with what removing really frees: a shared projector is freed only
# with the last quant of its model.
assert dialogs.quantWords("Q8_0") == "" and dialogs.quantLabel(shelf, {
	"id": "qwen9", "dir": "qwen9", "role": VISION, "name": "Qwen9", "files": [
		{"kind": "model", "name": "Qwen9-IQ2.gguf", "size": 2 ** 30, "sha256": "", "url": ""}]}, "Q4_K_M") == (
	"This model is offered in one file only")

# The window of the models on this computer says "1 model" for one and "2 models" for two, never "1 models": the owner
# read "1 models, 6.1 GB on disk in all." inside NVDA on 2026-12-08, with one model on the disk.
onDisk = [
	{"key": "nine", "name": "Qwen9", "bytes": 6 * 2 ** 30 + 2 ** 27, "partial": False, "roles": [VISION, CODER]},
	{"key": "small", "name": "Qwen1", "bytes": 2 ** 30, "partial": False, "roles": [CODER]}]
keeper = types.SimpleNamespace(modelsOnDisk=lambda: (onDisk[:1], {VISION: "nine", CODER: "nine"}))
manage = dialogs.ManageModelsDialog(None, keeper)
assert manage.total.GetLabel() == "1 model, 6.1 GB on disk in all.", manage.total.GetLabel()
assert manage.list.GetString(0) == "Qwen9, 6.1 GB, in use for vision and in use for coding", manage.list.GetString(0)
keeper.modelsOnDisk = lambda: (onDisk, {VISION: "nine", CODER: "nine"})
manage.refresh()
assert manage.total.GetLabel() == "2 models, 7.1 GB on disk in all.", manage.total.GetLabel()
keeper.modelsOnDisk = lambda: ([], {})
manage.refresh()
assert manage.total.GetLabel() == "No models are on this computer yet."
manage.Destroy()
print("OK")
