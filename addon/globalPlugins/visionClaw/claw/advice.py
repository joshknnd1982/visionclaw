# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - which of its models fits what the user wants to do, suggested by plain code; the user decides. The
# owner said on 2026-11-19: "if I should switch to smaller or different qwen variants according to user reviews and my
# available listed visionclaw qwen model choices; for planning, orchestrating, generalization, performing tasks,
# picture describing, coding, depending on what I wish to do, visionclaw should suggest what kind of switch I should
# make, then let the final decision up to me."
#
# What a suggestion stands on, and nothing else:
#   - what the user wants to do, read from their own words (purposesOf);
#   - the models of VisionClaw's catalog, their size and what each job uses, and which are on the disk;
#   - this computer: the memory of its dedicated graphics card and its memory;
#   - what was measured with real models and recorded in docs/STATUS.md (MEASURED), word for word, with its day;
#   - the user's own reviews: how requests went with each model on this computer (planning.Outcomes), and what the
#     user asked VisionClaw to remember about the models.
# A model is never asked: a model does not know itself, and would praise whatever it is. VisionClaw goes online for
# nothing here; reviews from the internet would need the owner's yes for a source, like every other.
# Nothing is changed: the answer ends with where the user chooses, the models window (NVDA+Alt+M). No NVDA dependencies.
#
# The owner said on 2026-11-19: "ensure visionclaw can suggest model type based on hardware and the task the user wishes
# to perform", with everyday models "capped at 9b parameter models, with edge cases using a 14b parameter model", in
# Q4_K_M or Q6_K. So besides the model for each job, a suggestion says: whether the model for hard cases (Qwen3 14B,
# claw/hardcase.py) runs on this computer and how; whether the graphics card has room for the Q6_K of the suggested model;
# and, for asking by voice, which speech model, which comes in Q8_0 only.

import re

from . import voice
from .catalog import CODER, VISION, DEFAULT_QUANT, Q6, baseId, canHold, isAbliterated, isEdge, isMoe, quantOf, suggestable, variant

PLAN, SEE, CODE, FAST = "plan", "see", "code", "fast"
ACCESS, HARD, VOICE = "access", "hard", "voice"
PURPOSES = (
	(PLAN, "planning and carrying out what you ask", VISION,
		r"\b(plan\w*|orchestrat\w*|choos\w*|understand\w*|generali[sz]\w*|smart\w*|clever\w*|agent\w*|tasks?|multi-?step|"
		r"carry\w* out|perform\w*|do(ing)? things|follow\w*|reason\w*|think\w*|accura\w*|right job)\b"),
	(SEE, "describing pictures and the screen", VISION,
		r"\b(pictures?|photos?|images?|describ\w*|screens?|see\w*|vision|visual\w*|look\w*|ocr|charts?|games?)\b"),
	(CODE, "writing and fixing add-ons", CODER,
		r"\b(cod(e|es|ing)|coder|add-?ons?|scripts?|programming|python|fix\w* add-?ons?)\b"),
	(FAST, "answering faster", VISION,
		r"\b(fast\w*|quick\w*|speed\w*|slow\w*|lag\w*|wait\w*|respon\w*|smaller|lighter|less memory)\b"),
	(ACCESS, "making stubborn programs, controls and web pages usable", VISION,
		r"\b(in)?accessib\w*|\b(stubborn|unlabel+ed|unnamed|custom controls?|widgets?|controls?|web ?pages?|websites?|"
		r"fix\w* (this |a |the )?(program|app|window|site|page))\b"),
	(HARD, "hard cases", CODER,
		r"\b(hard(est)?|difficult|tough|edge cases?|stubborn|14 ?b)\b"),
	(VOICE, "asking by voice", None,
		r"\b(voice|speak\w*|spoken|dictat\w*|microphone|mic|asr|speech (model|recogni\w*))\b"),
)
_WORDS = {ident: words for ident, words, _role, _pattern in PURPOSES}

# Measured with real models in VisionClaw's own tests and recorded in docs/STATUS.md. Only what was run goes here,
# with its day; a model with nothing here is said to be not measured yet. (catalog id, purpose, sentence)
MEASURED = (
	("qwen3.5-9b", PLAN,
		"On 2026-11-19, as one model for both jobs, it chose the right job for 58 of 65 requests in words it had never "
		"seen, and carried out all 213 requests of VisionClaw's full test"),
	("qwen3.5-9b", SEE, "On 2026-11-18 it said rightly how each of 12 drawn controls is worked"),
	# Measured in Phase 9 of the plan (docs/STATUS.md): the first sentence of a model and a purpose is the one said.
	("qwen3.5-4b", PLAN,
		"On 2026-11-23 it was right on 1231 of 1328 test requests, the 9B on 1230, but it asked the user more"),
	("qwen3.5-4b", PLAN, "On 2026-11-17, with Qwen3.5 9B as the coder, it handled 20 of 21 requests of the full test rightly"),
	("qwen3.5-2b", PLAN,
		"On 2026-11-23 it was right on 1207 of 1328 test requests, the 9B on 1230, and it asked the user more"),
	("qwen2.5-coder-1.5b", CODE,
		"On 2026-11-23 nine add-ons it wrote piece by piece all did what was asked, where as one piece 4 did"),
	("qwen2.5-coder-7b", CODE,
		"On 2026-11-23 nine add-ons it wrote piece by piece all did what was asked, and it wrote 12 of 12 short "
		"PowerShell scripts for new tasks right; it does not fit a graphics card of 8 GB beside the 9B"),
	("qwen2.5-coder-1.5b", CODE,
		"On 2026-11-18 its add-ons passed VisionClaw's checks 12 of 12 times in Q4_K_M, and 9 of 12 in Q6_K"),
	("qwen3-14b", HARD,
		"On 2026-11-19, in Q4_K_M shared between a graphics card of 8 GB and the processor, nine add-ons it wrote piece by "
		"piece all did what was asked, where those of the 9B did 8, in about the same time; of twelve controls a program "
		"draws itself it told 6 rightly, as the 9B did, with fewer wrong guesses, about 17 seconds each"),
	# A mixture of experts, suggested for planning where the computer can hold it (catalog.SUGGESTED_MOE, canHold), as the
	# owner said on 2026-11-21 ("Suggest it"); not for pictures, add-ons or stubborn programs, where it was not measured.
	("qwen3.5-35b-a3b", PLAN,
		"On 2026-11-21, as one model for both jobs, in Q4_K_M shared between a graphics card of 8 GB and the processor, it "
		"was right on 1143 of VisionClaw's 1220 test requests where the 9B was right on 1131 on the same code, 17 better "
		"and 5 worse, but it asked the user 7 times where the 9B asked 3, and took about four times as long"),
	# Measured the same way and offered, but not suggested: the owner said yes to Qwen3.5 35B A3B only.
	("qwen3.6-35b-a3b", PLAN,
		"On 2026-11-21, as one model for both jobs, in Q4_K_M shared between a graphics card of 8 GB and the processor, it "
		"was right on 1143 of VisionClaw's 1220 test requests, as the other 35B model was, where the 9B was right on 1131 "
		"on the same code; it answered a little better and chose a little worse than the other 35B model, asked the user "
		"6 times where the 9B asked 3, and took about four times as long as the 9B"),
	# Gemma 4 and Qwen4 measured on 2026-12-12 on one frozen copy of the code, each as one model for both jobs, in Q4_K_M
	# on a graphics card of 8 GB (docs/STATUS.md, "Gemma 4 measured"; tags m-e2b, m-12b, m-26b-a4b, m-qwen4-35b-a3b).
	# None of them is suggested: the owner has not said yes to one. The first sentence of a model and a purpose is said.
	("qwen4-35b-a3b", PLAN,
		"On 2026-12-12, as one model for both jobs, it was right on 1378 of VisionClaw's 1461 test requests and asked "
		"the user 13 times, in about 96 minutes; on the same requests Gemma 4 26B A4B was right on 1377, the 12B on 1373 "
		"and E2B on 1343"),
	("qwen4-35b-a3b", SEE,
		"On 2026-12-12 it told the parts of five drawn windows 7 of 7 and named 15 of 17 drawn icon buttons, about 8 "
		"seconds a question"),
	("qwen4-35b-a3b", CODE,
		"On 2026-12-12 fifteen add-ons it wrote piece by piece all did what was asked, in about 3 minutes in all"),
	("gemma-4-26b-a4b", PLAN,
		"On 2026-12-12, as one model for both jobs, it was right on 1377 of VisionClaw's 1461 test requests where Qwen4 "
		"35B A3B was right on 1378, and asked the user 7 times where Qwen4 asked 13, in about 81 minutes"),
	("gemma-4-26b-a4b", SEE,
		"On 2026-12-12 it told the parts of five drawn windows 7 of 7 and named 15 of 17 drawn icon buttons, about 7 "
		"seconds a question"),
	("gemma-4-26b-a4b", CODE,
		"On 2026-12-12 fifteen add-ons it wrote piece by piece all did what was asked, in about 17 minutes in all, where "
		"Qwen4 35B A3B took about 3"),
	("gemma-4-12b", PLAN,
		"On 2026-12-12, as one model for both jobs, it was right on 1373 of VisionClaw's 1461 test requests where Qwen4 "
		"35B A3B was right on 1378, and asked the user 6 times where Qwen4 asked 13, in about 63 minutes"),
	("gemma-4-12b", SEE,
		"On 2026-12-12 it told the parts of five drawn windows 7 of 7 and named 16 of 17 drawn icon buttons, about 8 "
		"seconds a question"),
	("gemma-4-12b", CODE,
		"On 2026-12-12 fifteen add-ons it wrote piece by piece all did what was asked, in about 35 minutes in all, where "
		"Qwen4 35B A3B took about 3"),
	("gemma-4-e2b", PLAN,
		"On 2026-12-12, as one model for both jobs, it was right on 1343 of VisionClaw's 1461 test requests where Qwen4 "
		"35B A3B was right on 1378, and asked the user 12 times, in about 20 minutes"),
	("gemma-4-e2b", SEE,
		"On 2026-12-12 it told the parts of five drawn windows 6 of 7 and named 14 of 17 drawn icon buttons, about 1 "
		"second a question"),
	("gemma-4-e2b", CODE,
		"On 2026-12-12 fourteen of fifteen add-ons it wrote piece by piece did what was asked, in about a minute in all"),
	# Measured on 2026-12-09 with every routing and answer set (docs/STATUS.md, tag q4-after), never suggested: not said
	# yes to. Measured again on 2026-12-12 beside Gemma 4 (above), which is the sentence said.
	("qwen4-35b-a3b", PLAN,
		"On 2026-12-09, as one model for both jobs, in Q4_K_M shared between a graphics card of 8 GB and the processor, it "
		"was right on 1378 of VisionClaw's 1461 test requests and asked the user 13 times; no other model was run on the "
		"same requests, and they took it about 100 minutes"),
)
# The least memory a dedicated graphics card should have left over beside a model, in GB. Qwen3.5 9B (7.6 GB) ran
# on the owner's card of 8 GB on 2026-11-19.
HEADROOM = 0.2
# How many requests with a model on this computer before how they went is said.
LEAST_SEEN = 5
# Words that ask for a larger model: the everyday models are suggested for them, and the model for hard cases is named.
_LARGER = re.compile(r"\b(bigger|biggest|larger|largest|more (capable|powerful)|most (capable|powerful))\b", re.IGNORECASE)
# Memory left for Windows and NVDA beside the model for hard cases, in GB, when what the card cannot hold goes to the
# computer's memory.
HARD_SPARE = 4.0


def purposesOf(words):
	"""What the user wants to do, from their own words: a list of purposes, or all three main ones. A list of purposes
	chosen in the models window is taken as it is."""
	if isinstance(words, (list, tuple)):
		chosen = [ident for ident, _words, _role, _pattern in PURPOSES if ident in words]
		return chosen or [PLAN, SEE, CODE]
	text = " ".join(str(words or "").lower().split())
	found = [ident for ident, _words, _role, pattern in PURPOSES if re.search(pattern, text)]
	return found or [PLAN, SEE, CODE]


def _models(entries, role):
	"""The models a job can use every day, each once, in the suggested quant, from the smallest to the largest. The
	model for hard cases is not one of them, and neither is a mixture of experts, an abliterated model or one found on
	Hugging Face: none of them was measured, so none is suggested (catalog.suggestable)."""
	seen, models = set(), []
	for entry in entries:
		if entry.get("role") != role or quantOf(entry) != DEFAULT_QUANT or entry["id"] in seen or not suggestable(entry):
			continue
		seen.add(entry["id"])
		models.append(entry)
	return sorted(models, key=lambda entry: entry.get("memoryGb", 0))


def _name(entry):
	return str(entry.get("name", entry.get("id", ""))).split(", used for")[0]


def fitsCard(entry, dedicatedMb):
	"""Whether a model runs on the dedicated graphics card with room to spare."""
	return dedicatedMb / 1024 >= entry.get("memoryGb", 99) + HEADROOM


def pick(purpose, entries, dedicatedMb, ramGb, chosen=None, oneModel=False):
	"""The model VisionClaw suggests for a purpose, as (entry, why), or (None, why)."""
	if purpose == HARD:
		return hardPick(entries, dedicatedMb, ramGb)
	if purpose == VOICE:
		return voice.model(voice.SUGGESTED), "the smaller speech model, measured in VisionClaw's own tests; it runs on the processor"
	role = {PLAN: VISION, SEE: VISION, CODE: CODER, FAST: VISION, ACCESS: VISION}[purpose]
	models = _models(entries, role)
	# A mixture of experts is suggested only for planning, where it was measured, and only where the computer holds it.
	held = [entry for entry in models if isMoe(entry) and canHold(entry, ramGb, dedicatedMb)]
	models = [entry for entry in models if not isMoe(entry)]
	suggested = [entry for entry in models if entry.get("suggest", True) is not False]
	if purpose == PLAN and held:
		return held[-1], (
			"the mixture of experts this computer can hold, shared between its graphics card and the processor, best as "
			"one model for both jobs so that it stays loaded")
	onCard = [entry for entry in suggested if fitsCard(entry, dedicatedMb)]
	if purpose == FAST:
		fast = [entry for entry in suggested if not entry.get("small")] if dedicatedMb else suggested
		choice = (fast or suggested or models)[0] if (fast or suggested or models) else None
		return choice, "the smallest that is still suggested: faster, and a little less exact"
	if purpose == CODE:
		current = next((entry for entry in models if entry["id"] == (chosen or {}).get(CODER)), None)
		if oneModel and current is not None and fitsCard(current, dedicatedMb):
			return current, "one model for both jobs is loaded only once, and it fits your graphics card"
		coders = [entry for entry in suggested if entry["id"].startswith("qwen2.5-coder")]
		roomy = [entry for entry in coders if fitsCard(entry, dedicatedMb)]
		if roomy:
			return roomy[-1], "the largest model made for code that fits your graphics card"
		return (coders[0] if coders else None), "a small model made for code, measured in VisionClaw's own tests"
	if onCard and purpose == ACCESS:
		return onCard[-1], (
			"the largest that fits your graphics card: it reads the pictures of controls that report nothing, and says how "
			"each is worked")
	if onCard:
		return onCard[-1], "the largest that fits your graphics card, which runs it fastest"
	inMemory = [entry for entry in suggested if entry.get("memoryGb", 99) <= max(1.0, ramGb * 0.45)]
	if inMemory:
		return inMemory[-1], "the largest that fits your computer's memory; without a graphics card big enough, it runs slower"
	return (suggested[0] if suggested else None), "the smallest that is suggested"


def hardPick(entries, dedicatedMb, ramGb):
	"""The model for hard cases in the suggested quant, and how it would run here, as (entry, why); (None, why) when this
	computer cannot hold it."""
	models = [entry for entry in entries if isEdge(entry) and entry["role"] == CODER and quantOf(entry) == DEFAULT_QUANT and not isAbliterated(entry)]
	if not models:
		return None, "there is no model for hard cases in the list"
	entry = models[0]
	need, card = entry.get("memoryGb", 99), (dedicatedMb or 0) / 1024
	if card and fitsCard(entry, dedicatedMb):
		return entry, "it fits your graphics card whole"
	if card + max(0.0, ramGb - HARD_SPARE) < need:
		return None, (
			f"it needs about {need:.0f} GB, more than your graphics card and memory can spare; the everyday models do "
			"every case")
	if card:
		return entry, (
			"it is larger than your graphics card, so it is shared between the card and the processor: slower, and used "
			"only for hard cases")
	return entry, "with no graphics card it runs on the processor alone: slow, and used only for hard cases"


def quantText(entry, dedicatedMb, entries):
	"""Whether the graphics card has room for the Q6_K of the suggested model, in a sentence, or ""."""
	if entry is None or not dedicatedMb:
		return ""
	six = variant(entries, entry, Q6)
	if six is None:
		return ""
	if fitsCard(six, dedicatedMb):
		return (f"Your graphics card also has room for the Q6_K of {_name(entry)}, larger and closer to the model as it "
			"was trained; it was not measured better, so Q4_K_M is suggested.")
	return (f"The Q6_K of {_name(entry)} does not fit your graphics card whole: it would be shared with the processor "
		"and answer more slowly.")


def _measuredIds(entry):
	"""The ids a model's measurements may stand under in MEASURED: its own id without its quant, and, for a model that
	sees used for coding ("qwen3.5-9b-coder"), the id of the model itself. Until 2026-11-23 "-coder" was taken out of
	the middle of an id too, so that Qwen2.5 Coder 1.5B, the coder VisionClaw suggests, was said to be not measured."""
	ident = baseId(entry)
	return (ident, re.sub(r"-coder$", "", ident))


def _measured(entry, purpose):
	purpose = SEE if purpose == ACCESS else purpose
	ids = _measuredIds(entry)
	said = [sentence for ident, about, sentence in MEASURED if ident in ids and about == purpose]
	return f"Measured: {said[0]}." if said else "It has not been measured in VisionClaw's tests yet."


def _seen(entry, outcomes):
	good, bad = (outcomes or {}).get(entry["id"].replace("-coder", ""), (0, 0))
	if good + bad < LEAST_SEEN:
		return ""
	return f"On this computer, requests with it went well {good} of {good + bad} times."


def _hardSentence(entry, why, stored):
	if entry is None:
		return f"For hard cases: no larger model is suggested, as {why}."
	where = (" It is on your disk already." if entry["id"] in (stored or ()) else
		f" It is not on your disk yet: about {entry.get('memoryGb', 0):.0f} GB while it runs.")
	return (
		f"For hard cases, such as an add-on the everyday models could not write or a control they could not tell: "
		f"{_name(entry)}, as {why}. It is used only after you say yes, and reads and writes text only; choose it in the "
		f"list Model for hard cases.{where} {_measured(entry, HARD)}")


def _voiceSentence(entry, ramGb, speech):
	where = " It is on your disk already." if entry["id"] in (speech or ()) else ""
	larger = voice.model("qwen3-asr-1.7b")
	more = (f" {larger['name']} is larger, about {larger['memoryGb']:.0f} GB while it runs, and was not measured."
		if larger is not None and ramGb >= 12 else "")
	return (
		f"For asking by voice: {entry['name']}, the smaller speech model, measured in VisionClaw's own tests: 24 of 24 "
		f"requests heard word for word. It runs on the processor, about {entry['memoryGb']:.0f} GB, only while you speak."
		f"{where}{more} The speech models come only as Q8_0: there is no Q4_K_M or Q6_K of them.")


def choices(words, entries, dedicatedMb, ramGb, chosen=None, oneModel=False):
	"""The models the suggestion would choose for what the user wants to do, for the models window to show:
	{VISION: entry or None, CODER: entry or None, HARD: entry or None}. Nothing is chosen for the user by it."""
	purposes = purposesOf(words)
	found = {VISION: None, CODER: None, HARD: None}
	for purpose in purposes:
		entry, _why = pick(purpose, entries, dedicatedMb, ramGb, chosen, oneModel)
		if purpose == HARD:
			found[HARD] = entry
		elif purpose == CODE:
			found[CODER] = found[CODER] or entry
		elif purpose != VOICE:
			found[VISION] = found[VISION] or entry
	# A mixture of experts does both jobs from one file: two large models would take turns, each loaded again.
	if found[VISION] is not None and isMoe(found[VISION]):
		found[CODER] = _twin(entries, found[VISION]) or found[CODER]
	if ACCESS in purposes and found[HARD] is None:
		found[HARD] = hardPick(entries, dedicatedMb, ramGb)[0]
	return found


def _twin(entries, entry):
	"""The entry "used for coding" of a model that sees pictures, in the same quant and folder, or None."""
	return next((e for e in entries if e.get("role") == CODER and e.get("dir") == entry.get("dir")
		and quantOf(e) == quantOf(entry) and not isEdge(e)), None)


def advise(words, entries, chosen, stored, dedicatedMb, ramGb, outcomes=None, remembered=(), oneModel=False, speech=()):
	"""What VisionClaw suggests for what the user wants to do, in sentences. chosen: {VISION: id, CODER: id};
	stored: the catalog ids on the disk; outcomes: {model id: (good, bad)} on this computer; remembered: what the
	user asked VisionClaw to remember about models; speech: the speech models on the disk. Nothing is changed by it."""
	chosen = chosen or {}
	byId = {entry["id"]: entry for entry in entries}
	parts = []
	parts.append(
		f"This computer has {dedicatedMb / 1024:.0f} GB of graphics memory and {ramGb:.0f} GB of memory." if dedicatedMb
		else f"This computer has no dedicated graphics card, and {ramGb:.0f} GB of memory.")
	purposes = purposesOf(words)[:3]
	# The user's own review: a model they said is too slow brings the faster choice in.
	if FAST not in purposes and any(re.search(r"\b(too )?slow\b", str(text), re.IGNORECASE) for text in remembered or ()):
		purposes.append(FAST)
	quantFor = moe = None
	for purpose in purposes:
		if purpose == HARD:
			parts.append(_hardSentence(*hardPick(entries, dedicatedMb, ramGb), stored))
			continue
		if purpose == VOICE:
			parts.append(_voiceSentence(voice.model(voice.SUGGESTED), ramGb, speech))
			continue
		role = VISION if purpose in (PLAN, SEE, FAST, ACCESS) else CODER
		current = byId.get(chosen.get(role, ""))
		entry, why = pick(purpose, entries, dedicatedMb, ramGb, chosen, oneModel)
		if entry is None:
			continue
		if purpose == CODE and moe is not None and _twin(entries, moe) is not None:
			# The mixture of experts suggested for planning does this job too, from the same file.
			parts.append(
				f"For {_WORDS[purpose]}: the same model, {_name(moe)}, so that one model does both jobs and stays loaded; "
				"it was not measured on writing add-ons.")
			continue
		if purpose == SEE and moe is not None:
			# Planning and pictures are one job's model: the one suggested for planning sees pictures too.
			parts.append(f"For {_WORDS[purpose]}: the same model, {_name(moe)}, which sees pictures too; it was not "
				"measured on describing them.")
			continue
		if isMoe(entry):
			moe = entry
		quantFor = quantFor or entry
		sameModel = current is not None and _name(current) == _name(entry)
		head = (f"For {_WORDS[purpose]}: keep {_name(entry)}, which you use now"
			if sameModel else f"For {_WORDS[purpose]}: VisionClaw suggests {_name(entry)}"
			+ (f" in place of {_name(current)}" if current is not None else ""))
		where = "" if sameModel else (" It is on your disk already." if entry["id"] in (stored or ()) else
			f" It is not on your disk yet: about {entry.get('memoryGb', 0):.1f} GB while it runs.")
		parts.append(f"{head}, as {why}.{where} {_measured(entry, purpose)} {_seen(entry, outcomes)}".strip())
	if (ACCESS in purposes or _LARGER.search(str(words or ""))) and HARD not in purposes:
		parts.append(_hardSentence(*hardPick(entries, dedicatedMb, ramGb), stored))
	if remembered:
		parts.append("You asked VisionClaw to remember: " + "; ".join(remembered[:3]) + ".")
	if purposes != [VOICE]:
		parts.append(quantText(quantFor, dedicatedMb, entries))
		parts.append(
			"Each model comes as Q4_K_M, smaller and faster, or Q6_K, larger; Q4_K_M is suggested, as Q6_K was not "
			"measured better.")
	# The last sentence, where the user chooses, is never the part that is cut.
	tail = "VisionClaw only suggests and has changed nothing: to choose, press NVDA+Alt+M, the models window."
	text = " ".join(" ".join(part.split()) for part in parts if part)
	room = 1400 - len(tail) - 1
	if len(text) > room:
		text = text[:room].rsplit(". ", 1)[0] + "."
	return f"{text} {tail}"


def remembers(texts):
	"""Of what the user asked VisionClaw to remember, what is about its models: their names, size or speed."""
	return [text for text in texts or () if re.search(r"\b(models?|qwen|\d+(\.\d+)?b\b|too slow|too fast|quant)", str(text), re.IGNORECASE)]
