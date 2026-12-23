# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - which model does each job, when the user lets VisionClaw pick. The owner said on 2026-11-19: "clever
# model suggestions for the user to choose depending on job, or let visionclaw pick with silent autosuggestions."
# The user chooses in the settings (the setting "Which model does each job"):
#   - MINE, the default: the models the user chose in the models window do every job, as always. VisionClaw only
#     suggests when asked (claw/advice.py, the job model_advice) and marks its suggestion in the models window. Asked
#     which models it uses, it also says which models on this computer it would pick, where they differ from the
#     user's (suggestionText): a suggestion that is never spoken by itself.
#   - AUTO: before every request VisionClaw picks, among the models that are on this computer, the one for each job,
#     without a question and without a word: the pick is written to VisionClaw's log, said with the progress
#     (NVDA+Alt+P), and said when the user asks which model VisionClaw uses (pickedText).
# How it picks, by plain code, never by a model (a model does not know itself):
#   - Accuracy first, as the owner asked of everything: the largest model that runs on the dedicated graphics card
#     with room to spare; with none that fits there, the largest that fits the computer's memory.
#   - A faster model only where the user said they want speed (a memory such as "the 9B is too slow for me"), and
#     only for a request that plain code does not find hard (planner.complexity: at most two things, each of a kind
#     VisionClaw knows), with no picture and no code in it.
#   - Writing code: the largest model for code that fits on the graphics card beside the model that plans, or the
#     model that plans itself when it can write code too, which loads nothing more.
#   - Everything else of the second job (checking a plan, hints, reviews): the model that plans, when it can do both,
#     so that nothing more is loaded; else the model for code that is already loaded; else the smallest suggested.
#   - The user's own review counts: a model with which requests went badly on this computer (planning.Outcomes) is
#     passed over while another can do the job.
#   - Nothing is downloaded, and a model the user has not downloaded is never picked. A model that is only for hard
#     cases (catalog entries marked "edge") is never picked here by itself: it is used after a question, for a hard case.
#   - A coding model that VisionClaw never picks by itself and that the user chose in the models window writes code all the
#     same (ownCoder): nobody else could have chosen it (the owner, 2026-12-22, whose program the 9B had written though he had
#     chosen Qwen3 14B). It is not loaded only to look a plan over.
#   - Of one model in two quants, the quant the user chose wins; else Q4_K_M, which is suggested.
# Nothing is hidden or taken away: every model stays in the models window, and the user can go back to their own
# choice at any time. No NVDA dependencies.

import re

from .catalog import CODER, DEFAULT_QUANT, VISION, canHold, isAbliterated, isFound, isOtherFamily, quantOf

MINE, AUTO = "mine", "auto"
CHOICES = (MINE, AUTO)
# Room left over on a dedicated graphics card beside a model, in GB (as advice.HEADROOM).
HEADROOM = 0.2
# Without a graphics card that holds it, a model must fit in this share of the computer's memory.
MEMORY_SHARE = 0.45
# How many requests with a model on this computer before how they went counts, and below which share of requests
# that went well (Laplace's rule) a model is passed over.
LEAST_SEEN = 5
POOR = 0.5
# Words in what the user asked VisionClaw to remember that say they want speed, and that a model is too slow.
_SPEED = re.compile(
	r"\b(too slow|slow for me|faster answers?|answer(s)? faster|quick(er)? answers?|speed matters|prefer speed|"
	r"rather (have it )?fast)\b", re.IGNORECASE)
# Words of a request that ask about a picture or the screen, and that ask for code.
_PICTURE = re.compile(
	r"\b(describe|picture|photo|image|screenshot|screen|chart|graph|diagram|what do you see|look at|looks? like|"
	r"colou?r|read the text in)\b", re.IGNORECASE)
_CODE = re.compile(r"\b(add-?on|addon|script|code|program it|plugin)\b", re.IGNORECASE)

PLAN, SEE, CODE, CHECK = "plan", "see", "code", "check"
_JOB_WORDS = {
	PLAN: "planning what to do", SEE: "planning and looking at pictures", CODE: "writing code",
	CHECK: "checking the plan"}


class Pick:
	"""What was picked for a request: ids of the catalog for each role, and why, in plain words."""

	def __init__(self, vision=None, coder=None, why=None, jobs=()):
		self.vision = vision
		self.coder = coder
		self.why = dict(why or {})
		self.jobs = tuple(jobs)

	def ids(self):
		return {VISION: (self.vision or {}).get("id", ""), CODER: (self.coder or {}).get("id", "")}

	def __bool__(self):
		return self.vision is not None

	def __repr__(self):
		return f"Pick({self.ids()}, {self.jobs})"


def _modelFile(entry):
	return next((f["name"] for f in entry.get("files", ()) if f.get("kind") == "model"), entry.get("id", ""))


def sameFile(one, two):
	"""Whether two entries of the catalog are one model file: then one engine does both jobs."""
	return bool(one and two) and one.get("dir") == two.get("dir") and _modelFile(one) == _modelFile(two)


def name(entry):
	return str((entry or {}).get("name", (entry or {}).get("id", ""))).split(", used for")[0]


def jobsOf(request, triage=None):
	"""The jobs a request needs, from its words and plain code's first sorting of it (planner.quickTriage)."""
	triage = triage or {}
	jobs = [PLAN]
	text = str(request or "")
	if triage.get("needs_vision") or _PICTURE.search(text):
		jobs.append(SEE)
	jobs.append(CODE if triage.get("needs_code") or _CODE.search(text) else CHECK)
	return jobs


def wantsSpeed(remembered):
	"""Whether what the user asked VisionClaw to remember says they want answers faster."""
	return any(_SPEED.search(str(text)) for text in remembered or ())


def _fitsCard(entry, dedicatedMb, used=0.0):
	return dedicatedMb > 0 and dedicatedMb / 1024 - used >= entry.get("memoryGb", 99) + HEADROOM


def _fitsMemory(entry, ramGb):
	return entry.get("memoryGb", 99) <= max(1.0, (ramGb or 0) * MEMORY_SHARE)


def _record(entry, outcomes):
	good, bad = (outcomes or {}).get(entry["id"].replace("-coder", ""), (0, 0))
	return good, bad


def _poor(entry, outcomes):
	good, bad = _record(entry, outcomes)
	return good + bad >= LEAST_SEEN and (good + 1) / (good + bad + 2) < POOR


def _usable(entries, installed, role):
	"""The models of a role that are on this computer and may be picked, one entry for each model file. An abliterated
	model and one found on Hugging Face are never picked by VisionClaw: the user chooses those."""
	return [entry for entry in entries
		if entry.get("role") == role and entry.get("id") in installed and not entry.get("edge")
		and not isAbliterated(entry) and not isFound(entry) and not isOtherFamily(entry) and "memoryGb" in entry]


def ownCoder(entries, installed, chosen):
	"""The coding model the user chose (chosen: its id), where it is here and is one VisionClaw never picks by itself, else None."""
	for entry in entries:
		if chosen and entry.get("id") == chosen and entry.get("role") == CODER and entry.get("id") in (installed or ()):
			return None if _usable([entry], installed, CODER) else entry
	return None


def _oneQuant(models, chosen, loaded):
	"""Of a model in two quants, one: the one already loaded, else the one the user chose, else the suggested quant."""
	byModel = {}
	for entry in models:
		key = (entry.get("dir"), entry.get("role"))
		byModel.setdefault(key, []).append(entry)
	kept = []
	for group in byModel.values():
		group.sort(key=lambda entry: (
			entry["id"] not in loaded, entry["id"] not in chosen, quantOf(entry) != DEFAULT_QUANT))
		kept.append(group[0])
	return kept


def _largest(models):
	return max(models, key=lambda entry: (entry.get("memoryGb", 0), entry.get("suggest", True) is not False)) if models else None


def _smallestSuggested(models):
	suggested = [entry for entry in models if entry.get("suggest", True) is not False] or models
	return min(suggested, key=lambda entry: entry.get("memoryGb", 0)) if suggested else None


def _planner(models, dedicatedMb, ramGb, outcomes, fast, passed=()):
	"""The model that plans (and looks at pictures), with why. passed: the names of the models here that VisionClaw never
	picks (_passedOver)."""
	good = [entry for entry in models if not _poor(entry, outcomes)] or models
	onCard = [entry for entry in good if _fitsCard(entry, dedicatedMb)]
	if fast:
		quick = _smallestSuggested(onCard or good)
		if quick is not None:
			return quick, "you asked for faster answers, and this request is not a hard one: the fastest suggested model here"
	# Accuracy first (the owner, 2026-11-24): a small model never plans while a model that is not small fits the
	# computer's memory, also where the small one fits the graphics card and the other does not.
	big = [entry for entry in good if not entry.get("small")]
	bigOnCard = [entry for entry in onCard if not entry.get("small")]
	if bigOnCard:
		return _largest(bigOnCard), "the largest model here that fits your graphics card, which runs it fastest"
	bigInMemory = [entry for entry in big if _fitsMemory(entry, ramGb)]
	if bigInMemory:
		return _largest(bigInMemory), (
			"the largest model here that is not a small one; it does not fit your graphics card whole, so part of it may "
			"run on the processor, which is slower" if dedicatedMb > 0 else
			"the largest model here that is not a small one and fits your computer's memory; without a graphics card it "
			"runs slower")
	if onCard:
		return _largest(onCard), "the largest model here that fits your graphics card, which runs it fastest"
	inMemory = [entry for entry in good if _fitsMemory(entry, ramGb)]
	if inMemory:
		return _largest(inMemory), (
			"the largest model here that fits your computer's memory; without room on a graphics card it runs slower")
	return _leastBad(models, good, dedicatedMb, ramGb, passed)


def _leastBad(models, good, dedicatedMb, ramGb, passed):
	"""Where no model fits the graphics card or its share of the memory: the smallest, with why in words that are true
	here. Found in the owner's log on 2026-12-12: with Qwen3.5 9B abliterated and Qwen4 35B A3B on the disk, the pick said
	"the smallest model here, as none fits the graphics card or the memory well", though the 9B is smaller (VisionClaw never
	picks an abliterated model) and Qwen4 runs on his computer, shared between the card and the processor. So a model that
	is the only one VisionClaw may pick is called that, with the models of the user's own choosing it passed over, and where
	the card and the memory together hold it (catalog.canHold, as fitcheck counts), it is said to run shared."""
	entry = _smallestSuggested(good)
	held = dedicatedMb > 0 and canHold(entry, ramGb, dedicatedMb)
	if len(models) > 1:
		if held:
			return entry, ("the smallest model here; none fits your graphics card whole, so part of it runs on the processor, "
				"which is slower")
		return entry, ("the smallest model here, as none fits the graphics card or the memory well" if dedicatedMb > 0 else
			"the smallest model here, as none fits this computer's memory well")
	lead = "the only model here it may pick" + (
		f", since it never picks {_listed(passed)}, which only you choose" if passed else "")
	if held:
		how = "it does not fit your graphics card whole, so part of it runs on the processor, which is slower"
	elif dedicatedMb > 0:
		how = "it may not fit your graphics card and memory together, so it may be slow or not start"
	else:
		how = "it is large for this computer's memory, and without a graphics card it runs slower"
	return entry, f"{lead}; {how}"


def _listed(names):
	names = list(names)
	return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _passedOver(entries, installed, role):
	"""The models of a role on this computer that VisionClaw never picks because the user chooses those (abliterated,
	found on Hugging Face, of another family), by name, each once."""
	return list(dict.fromkeys(name(entry) for entry in entries
		if entry.get("role") == role and entry.get("id") in installed and not entry.get("edge")
		and (isAbliterated(entry) or isFound(entry) or isOtherFamily(entry))))


def _coder(models, planner, wantsCode, dedicatedMb, ramGb, outcomes, loaded):
	"""The model for the second job, with why. planner: the model picked to plan."""
	twin = next((entry for entry in models if sameFile(entry, planner)), None)
	good = [entry for entry in models if not _poor(entry, outcomes)] or models
	if wantsCode:
		used = planner.get("memoryGb", 0) if _fitsCard(planner, dedicatedMb) else 0.0
		beside = [entry for entry in good if entry is not twin and _fitsCard(entry, dedicatedMb, used)]
		candidates = beside + ([twin] if twin is not None else [])
		best = _largest(candidates)
		if best is not None:
			return best, ("the model that plans, which writes code too, so nothing more is loaded" if best is twin
				else "the largest model for code that fits on your graphics card beside the model that plans")
		inMemory = [entry for entry in good if _fitsMemory(entry, ramGb)]
		if inMemory:
			return _largest(inMemory), "the largest model for code that fits your computer's memory; it runs slower"
		return _smallestSuggested(good), "the smallest model for code here"
	if twin is not None:
		return twin, "the model that plans checks its own plan, so nothing more is loaded"
	running = [entry for entry in good if entry["id"] in loaded]
	if running:
		return running[0], "the model for code that is loaded already"
	return _smallestSuggested(good), "the smallest suggested model for code here, which loads fastest"


def pick(request, entries, installed, dedicatedMb, ramGb, triage=None, loaded=(), chosen=(), outcomes=None,
		remembered=()):
	"""The models for a request (a Pick), or an empty Pick when no model for planning is on this computer.
	entries: the catalog; installed: the ids on the disk; dedicatedMb: the dedicated graphics card's memory, 0 for
	none; ramGb: the computer's memory; triage: planner.quickTriage of the request; loaded: the ids loaded now;
	chosen: the ids the user chose; outcomes: {model id: (good, bad)} on this computer; remembered: what the user
	asked VisionClaw to remember."""
	installed, loaded, chosen = set(installed or ()), set(loaded or ()), set(chosen or ())
	triage = triage or {}
	jobs = jobsOf(request, triage)
	planners = _oneQuant(_usable(entries, installed, VISION), chosen, loaded)
	coders = _oneQuant(_usable(entries, installed, CODER), chosen, loaded)
	if not planners:
		return Pick(jobs=jobs)
	fast = (wantsSpeed(remembered) and SEE not in jobs and CODE not in jobs
		and triage.get("complexity", "simple") != "complex")
	planner, planWhy = _planner(planners, dedicatedMb, ramGb, outcomes, fast, _passedOver(entries, installed, VISION))
	why = {VISION: planWhy}
	coder = None
	own = next((entry for entry in (ownCoder(entries, installed, ident) for ident in sorted(chosen)) if entry is not None), None)
	if own is not None and (CODE in jobs or not coders):
		coder, why[CODER] = own, "the model for coding that you chose yourself"
	elif coders:
		coder, codeWhy = _coder(coders, planner, CODE in jobs, dedicatedMb, ramGb, outcomes, loaded)
		why[CODER] = codeWhy
	return Pick(planner, coder, why, jobs)


def pickedText(picked):
	"""What was picked, in sentences for the user; "" when nothing was."""
	if not picked:
		return ""
	planner, coder = picked.vision, picked.coder
	job = _JOB_WORDS[SEE if SEE in picked.jobs else PLAN]
	lines = [f"For {job}, VisionClaw picked {name(planner)}: {picked.why.get(VISION, '')}."]
	if coder is not None:
		second = _JOB_WORDS[CODE if CODE in picked.jobs else CHECK]
		if sameFile(coder, planner):
			lines.append(f"For {second}, the same model: {picked.why.get(CODER, '')}.")
		else:
			lines.append(f"For {second}, {name(coder)}: {picked.why.get(CODER, '')}.")
	return " ".join(lines)


def suggestionText(everyday, forCode, chosen):
	"""For a user who chose the models themselves: which models on this computer VisionClaw would pick, in sentences,
	where they differ from the chosen ones; "" when they are the same or nothing was picked. Said only when the user
	asks which models VisionClaw uses, never by itself. everyday: the pick for a request without code; forCode: the
	pick for writing an add-on; chosen: {VISION: id, CODER: id}."""
	chosen = chosen or {}
	lines = []
	planner = everyday.vision if everyday else None
	if planner is not None and planner["id"] != chosen.get(VISION):
		lines.append(f"For planning and pictures it would pick {name(planner)}: {everyday.why.get(VISION, '')}.")
	coder = forCode.coder if forCode else None
	if coder is not None and coder["id"] != chosen.get(CODER):
		if sameFile(coder, forCode.vision):
			lines.append(f"For writing code it would use {name(coder)} too: {forCode.why.get(CODER, '')}.")
		else:
			lines.append(f"For writing code it would pick {name(coder)}: {forCode.why.get(CODER, '')}.")
	if not lines:
		return ""
	return ("Of the models on this computer, VisionClaw would choose differently. " + " ".join(lines)
		+ " To let it pick for each request, choose \"VisionClaw picks\" under \"Which model does each job\" in "
		"VisionClaw's settings; nothing changes until you do.")


def settingText(choice, own=""):
	"""How the models are picked now, in a sentence or two, for the answer about VisionClaw's models and the models window. own: the
	name of the coding model the user chose that writes code all the same (ownCoder), or ""."""
	if choice == AUTO:
		return (f"VisionClaw picks the model for each job itself, but what writes code is the coder model you chose, {own}. "
			"To use the models you chose for everything, change \"Which model does each job\" in VisionClaw's settings." if own else
			"VisionClaw picks the model for each job itself, from the models on this computer, without asking; "
			"to use the models you chose instead, change \"Which model does each job\" in VisionClaw's settings.")
	return ""


__all__ = ["MINE", "AUTO", "CHOICES", "Pick", "pick", "ownCoder", "pickedText", "suggestionText", "settingText", "jobsOf", "wantsSpeed",
	"sameFile"]
