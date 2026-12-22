# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what a model is likely to be like on this computer, worked out by plain code before it is downloaded or
# used: where it would run, about how fast it would answer, how long it takes to load from the drive, and whether it fits
# the memory and the drive. No NVDA dependencies.
#
# The owner, 2026-11-21: "if visionclaw determines hardware is too minimal, ask user: are you really sure you want to try
# to use this model? You can always delete it if it does not work. if you do not care about slow generation speeds, based
# on your hardware, you can still try it", and "put checks into visionclaw to make sure the user knows what user is
# getting into with such models along with possible generation speeds according to user's individual hardware setup,
# ram, hdd or ssd size, amount of vram, integrated gpu, use vulkan."
#
# How fast a model writes is mostly how fast its chip can read the part of the model that each word needs: the whole file
# for a dense model, the share of its active experts for a mixture of experts. So the guess is that share of the file,
# divided by how fast the chip reads memory, for the part on the chip and the part on the processor. The figures for
# reading are rough ranges for everyday computers, chosen on 2026-11-21 and not measured on any computer: every sentence
# made from them says that it is a rough guess. A figure measured for a model replaces the guess only on a computer
# like the one it was measured on (MEASURED): the same graphics chip first in line and about as much memory.

import collections
import math

from . import backend
from .catalog import entrySize, isDynamic, isJns, isMoe, modelName, quantOf, suggestedQuant

# How fast each kind of chip reads memory, in GB a second, as (slow, fast) for an everyday computer: a dedicated graphics
# card reads its own memory (most cards of 4 to 16 GB); a graphics chip built into the processor, used through Vulkan, and
# the processor itself read the computer's memory, which is slower.
READ_GBPS = {"card": (150.0, 350.0), "chip": (25.0, 60.0), "processor": (20.0, 50.0)}
# How fast a drive reads a model file, in MB a second, as (slow, fast): a hard disk, an SSD, a drive Windows did not say.
DISK_MBPS = {"hdd": (80.0, 160.0), "ssd": (400.0, 3000.0), None: (80.0, 3000.0)}
# About three words for every four pieces a model writes.
WORDS_PER_TOKEN = 0.75
# About how many words a second speech is spoken at an everyday rate: a model slower than this keeps the user waiting.
SPEECH_WORDS = 3.0
# What a graphics card keeps for itself and the screen; what Windows, NVDA and the open programs need beside a model;
# what is left on the drive after a download.
CARD_SPARE_GB = 1.0
MEMORY_SPARE_GB = 3.0
DISK_SPARE_GB = 2.0
# Loading for longer than this, each time a model is loaded, is worth a question.
LOAD_SLOW_SECONDS = 120
# Before its first word a model reads the whole request. A long request, as VisionClaw's longer questions to a model are
# (the instructions, what was found, the user's words), is about this many pieces.
LONG_REQUEST = 2000
# How fast each kind of chip reads a request, as (slow, fast) pieces a second for a model of one billion parameters that
# work at a time; a model of 9 billion reads nine times slower. Reading is counting, not memory, so it goes by the
# parameters that work, and a mixture of experts on the processor reads at about half of that (MOE_READ_SHARE): each
# expert sees only some of the pieces. Rough figures set from what was measured on 2026-12-06 on the owner's computer
# (llama.cpp b13030; NVIDIA GeForce RTX 5060 Laptop GPU of 8 GB, AMD Ryzen 7 260, 31 GB; a request of 2,114 pieces): Qwen3.5
# 9B whole on the card read 1,430 to 1,440 pieces a second (12,900 for one billion); on the processor alone 87 and 88
# with the engine's own threads, 99 and 108 with every logical processor reading (about 900); Qwen4 35B A3B shared
# between the card and the processor 172 to 191. Each is inside the range below. Not measured: a built-in graphics chip.
READ_PIECES_B = {"card": (4000.0, 40000.0), "chip": (300.0, 3000.0), "processor": (300.0, 2000.0)}
MOE_READ_SHARE = 0.5
# Reading a long request for longer than this before the first word, each time, is worth a question.
READ_SLOW_SECONDS = 60
# Words a second measured for a model with tests/live_speed.py, as {model id: [(words a second, the graphics chip that
# was first in line, memory in GB, the graphics setting, the day)]}. A figure goes here only from a run that was timed,
# never from a guess, and it is used only on a computer like that one (measuredHere); anywhere else the guess stands.
# Measured on 2026-11-21 on the owner's computer (31 GB, NVIDIA GeForce RTX 5060 Laptop GPU of 8 GB, an SSD), the graphics
# setting Automatic, with no other engine running, four everyday questions with thinking off (tests/live_speed.py):
# Qwen3.5 35B A3B Q4_K_M, shared between the card and the processor, wrote 21.0 words a second (23.8 pieces) and read
# the request at 37 to 87 pieces a second; Qwen3.5 9B Q4_K_M, whole on the card, wrote 41.5 words a second (47.4 pieces)
# on its two clean answers and read at 720 to 790. Both are inside the ranges READ_GBPS gives (11 to 29, and 21 to 50),
# so those figures were left as they are. The "used for coding" entry of each is the same file, and so the same speed.
# Qwen3.6 35B A3B UD-Q4_K_M, the same way the same afternoon, alone on the card: loaded in 17 s, wrote 19.4 words a second
# (23.8 pieces, as the Qwen3.5 one) and read the request at 35 to 80 pieces a second; the guess was 11 to 28.
# Measured on 2026-12-06 the same way, with llama.cpp b13030 and the engine options of 1.23.5 (claw/backend.py): Qwen4 35B
# A3B UD-Q4_K_M, shared between the card and the processor, loaded in 25 s and wrote 16.1 words a second (20.0 pieces);
# the guess was 10 to 26. It read the short requests of the script at 44 to 88 pieces a second, a long one of 2,114 pieces
# at 172 to 197 (READ_MEASURED). Qwen3.5 9B abliterated Q4_K_M, whole on the card, 41.6 words a second, as the 9B.
_OWNER_CARD = "NVIDIA GeForce RTX 5060 Laptop GPU"
# Pieces of a request read a second, measured the same way as MEASURED and used the same way (readHere): {model id:
# [(pieces a second, chip, memory in GB, graphics setting, day)]}. Measured on 2026-12-06 on the owner's computer, llama.cpp
# b13030, a request of 2,114 pieces with thinking off, nothing else running: Qwen3.5 9B whole on the card 1,430 to 1,440
# (the abliterated twin, the same size); Qwen4 35B A3B UD-Q4_K_M shared between the card and the processor 172 to 191.
# Measured again on 2026-12-09 with the batches given to a shared model since that day (backend.SPLIT_BATCH), 2,235
# pieces: Qwen4 35B A3B 458 to 459 (docs/PLAN-qwen4.md).
READ_MEASURED = {
	"qwen3.5-9b": [(1430.0, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen3.5-9b-coder": [(1430.0, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen3.5-9b-abliterated": [(1430.0, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen3.5-9b-abliterated-coder": [(1430.0, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen4-35b-a3b": [(458.0, _OWNER_CARD, 31.3, "auto", "2026-12-09")],
	"qwen4-35b-a3b-coder": [(458.0, _OWNER_CARD, 31.3, "auto", "2026-12-09")],
}
MEASURED = {
	"qwen3.5-35b-a3b": [(21.0, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-35b-a3b-coder": [(21.0, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.6-35b-a3b": [(19.4, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.6-35b-a3b-coder": [(19.4, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-9b": [(41.5, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-9b-coder": [(41.5, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-9b-abliterated": [(41.6, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen3.5-9b-abliterated-coder": [(41.6, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen4-35b-a3b": [(16.1, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
	"qwen4-35b-a3b-coder": [(16.1, _OWNER_CARD, 31.3, "auto", "2026-12-06")],
}
# A model in the Janas-LLM engine (claw/janas.py): words written a second and pieces of a request read a second, as (slow,
# fast), over everything measured with Qwen4 35B A3B on 2026-12-21 on the owner's computer, with its card, without it, and
# with memory locked away to stand in for computers of 24 and 16 GB (docs/STATUS.md, "Janas-LLM measured"): 5.2 to 15.2
# pieces written, 23 to 74 read. The models in Janas's own format wrote 7.1 to 8.9 and read 24 to 35. One computer's
# figures, so a rough guess anywhere else.
JANAS_WORDS, JANAS_READS = (3.9, 11.4), (28.0, 74.0)
JNS_WORDS, JNS_READS = (5.3, 6.7), (24.0, 35.0)
# How near the memory must be for a computer to count as like the one a model was measured on, in GB.
MEASURED_RAM_GB = 4.0


def measuredHere(entry, here, table=None):
	"""(words a second, the day) measured for a model on a computer like this one, or None. table: READ_MEASURED for
	the pieces of a request read a second."""
	if not entry:
		return None
	first = backend.plan(here.choice, here.devices)[0]
	chip = first.device.name if first.device is not None else ""
	for words, measuredChip, ramGb, choice, day in (MEASURED if table is None else table).get(entry.get("id"), ()):
		if measuredChip == chip and choice == here.choice and here.ramGb and abs(here.ramGb - ramGb) <= MEASURED_RAM_GB:
			return words, day
	return None

Machine = collections.namedtuple("Machine", "ramGb devices choice diskFree diskKind drive")
# reads: pieces of a request read a second, as (slow, fast). wait: seconds before the first word of an answer to a long
# request, as (fast, slow).
Fit = collections.namedtuple("Fit", "kind device share words load memoryOk diskOk heavy needGb reads wait")


def machine(ramGb=None, devices=(), choice=backend.AUTO, diskFree=None, diskKind=None, drive=""):
	"""What VisionClaw knows of this computer: memory in GB, the graphics chips (backend.Device), the graphics setting,
	the free bytes and the kind ("ssd", "hdd" or None) of the drive the models are kept on, and its name ("C:")."""
	return Machine(ramGb, list(devices or ()), choice or backend.AUTO, diskFree, diskKind, drive or "")


def place(entry, here):
	"""Where a model would run, as the runtime decides it: (kind, device, share), kind "card" for a dedicated graphics
	card, "chip" for a graphics chip built into the processor, "processor" for the processor alone; share is how much of
	the model is on the chip, the rest being on the processor."""
	first = backend.plan(here.choice, here.devices)[0]
	if first.kind == backend.CPU or first.device is None:
		return "processor", None, 0.0
	kind = "card" if first.device.dedicated else "chip"
	need = float(entry.get("memoryGb") or 0)
	if not backend.splits(need, first) or need <= 0:
		return kind, first.device, 1.0
	return kind, first.device, max(0.0, min(1.0, (first.device.totalMb / 1024 - CARD_SPARE_GB) / need))


def _modelGb(entry):
	return sum(f["size"] for f in entry.get("files", ()) if f.get("kind") == "model") / 2 ** 30


def perWordGb(entry):
	"""How much of a model is read for each piece it writes, in GB: the whole file, or for a mixture of experts the share
	of its parameters that work at a time."""
	gb = _modelGb(entry)
	if isMoe(entry) and entry.get("totalB"):
		gb *= min(1.0, float(entry.get("activeB") or 0) / float(entry["totalB"]))
	return gb


def wordsRange(entry, here):
	"""About how many words a second a model would write here, as (slow, fast): a rough guess."""
	measured = measuredHere(entry, here)
	if measured is not None:
		return measured[0], measured[0]
	if isJns(entry):
		return JNS_WORDS
	kind, _device, share = place(entry, here)
	read = perWordGb(entry)
	if read <= 0:
		return 0.0, 0.0
	found = []
	for at in (0, 1):
		seconds = read * share / READ_GBPS[kind][at] + read * (1 - share) / READ_GBPS["processor"][at]
		found.append(WORDS_PER_TOKEN / seconds)
	return found[0], found[1]


def _activeB(entry):
	"""The billions of parameters that work for each piece: the active ones of a mixture of experts, else the whole
	model, read from the catalog or, where it gives none, from the file's size (about 0.6 GB for a billion at Q4_K_M)."""
	if isMoe(entry) and entry.get("activeB"):
		return float(entry["activeB"])
	if entry.get("totalB"):
		return float(entry["totalB"])
	return max(0.1, _modelGb(entry) / 0.6)


def readsRange(entry, here):
	"""About how many pieces of a request a model reads a second here, as (slow, fast): measured on a computer like
	this one where it was (READ_MEASURED), else a rough guess from where it runs and the parameters that work."""
	measured = measuredHere(entry, here, READ_MEASURED)
	if measured is not None:
		return measured[0], measured[0]
	if isJns(entry):
		return JNS_READS
	kind, _device, share = place(entry, here)
	active = _activeB(entry)
	cpuShare = MOE_READ_SHARE if isMoe(entry) else 1.0
	found = []
	for at in (0, 1):
		seconds = active * share / READ_PIECES_B[kind][at] + active * (1 - share) / (READ_PIECES_B["processor"][at] * cpuShare)
		found.append(1 / seconds if seconds > 0 else 0.0)
	return found[0], found[1]


def waitRange(reads):
	"""Seconds before the first word of an answer to a long request, as (fast, slow)."""
	slow, fast = reads
	return (LONG_REQUEST / fast if fast > 0 else float("inf"), LONG_REQUEST / slow if slow > 0 else float("inf"))


def middle(words):
	"""The middle of a range of words a second (the geometric mean), which decides whether a model is slower than speech."""
	slow, fast = words
	return math.sqrt(max(0.0, slow) * max(0.0, fast))


def loadRange(entry, here):
	"""About how many seconds loading a model from the drive takes, as (fast, slow)."""
	megabytes = entrySize(entry) / 1e6
	slow, fast = DISK_MBPS.get(here.diskKind, DISK_MBPS[None])
	return megabytes / fast, megabytes / slow


def memoryOk(entry, here):
	"""Whether a model fits this computer's memory, with a dedicated card's own memory beside it; None if not known."""
	if not here.ramGb:
		return None
	kind, device, _share = place(entry, here)
	card = max(0.0, device.totalMb / 1024 - CARD_SPARE_GB) if kind == "card" and device is not None else 0.0
	return float(entry.get("memoryGb") or 0) <= here.ramGb - MEMORY_SPARE_GB + card


def diskOk(missingBytes, here):
	"""Whether what is left to download fits the drive with room to spare; None if the drive's room is not known."""
	if not missingBytes:
		return True
	if here.diskFree is None:
		return None
	return here.diskFree - missingBytes >= DISK_SPARE_GB * 2 ** 30


def check(entry, here, missingBytes=0):
	"""Everything plain code can say about a model on this computer, as a Fit. heavy: the user should be asked before
	trying it, because the middle of its guess is slower than speech, it may not fit the memory, or it takes minutes to
	load."""
	kind, device, share = place(entry, here)
	words, load = wordsRange(entry, here), loadRange(entry, here)
	reads = readsRange(entry, here)
	wait = waitRange(reads)
	fits = memoryOk(entry, here)
	heavy = (middle(words) < SPEECH_WORDS or fits is False or load[0] > LOAD_SLOW_SECONDS
		or LONG_REQUEST / max(middle(reads), 1e-9) > READ_SLOW_SECONDS)
	return Fit(kind, device, share, words, load, fits, diskOk(missingBytes, here), heavy, float(entry.get("memoryGb") or 0),
		reads, wait)


# --- Which quant is suggested on this computer ---
# The owner, 2026-12-15: "Offer and suggest different quants based on the user's computer architecture type ... unsloth
# has unique dynamic quants, and I want users to be able to take advantage of this" (docs/PLAN-unsloth.md). The quants
# tried, in order, are Unsloth's own advice, read on its pages that day: "the recommended starting point for the small
# models is 8-bit and the larger models is Dynamic 4-bit", and "at least 2-bit dynamic quant UD-Q2_K_XL". The first of them
# that runs well here is suggested: a dense model whole on a dedicated graphics card, so that it does not share its work
# with the processor; a mixture of experts, which shares its work by design, where it fits the card and the memory
# together; on a built-in graphics chip or the processor alone, where it fits the memory; and in every case not slower than
# speech by the guess. The kind of processor changes nothing: llama.cpp b13030, the engine that comes with VisionClaw,
# reads the K quants these are made of the fast way on x64 and on ARM processors alike (its ggml-cpu/repack.cpp, read the
# same day). Unsloth measured these quants; VisionClaw has not measured them on its own sets yet, and the words say so.
SMALL_LADDER = ("UD-Q8_K_XL", "UD-Q6_K_XL", "UD-Q4_K_XL", "UD-Q3_K_XL", "UD-Q2_K_XL")
LADDER = ("UD-Q4_K_XL", "UD-Q3_K_XL", "UD-Q2_K_XL")
FLOOR = "UD-Q2_K_XL"


def _runsWell(entry, here):
	"""Where a quant would run here and whether it runs well there, as (how it fits in words, runs well, fits the
	memory). How it fits: "card" whole on a dedicated card, "both" on the card and in the memory together, "memory" in
	the computer's memory."""
	kind, _device, share = place(entry, here)
	fits = memoryOk(entry, here) is not False
	fast = middle(wordsRange(entry, here)) >= SPEECH_WORDS
	if kind == "card" and not isMoe(entry):
		return ("card" if share >= 1 else "both"), fits and fast and share >= 1, fits
	return ("both" if kind == "card" else "memory"), fits and fast, fits


_FITS_WORDS = {
	"card": "is whole on your graphics card",
	"both": "fits your graphics card and memory together",
	"memory": "fits this computer's memory",
}


def suggestQuant(kinds, here):
	"""Which quant of a model to suggest on this computer, and why, in a few words: (entry, why). kinds: the entries of
	one model for one role (catalog.variants). A model without Unsloth's dynamic quants, or a computer whose facts are not
	known (here None), keeps the quant suggested as before (catalog.suggestedQuant) and no words. Plain code; every quant
	is still offered, and the user chooses."""
	kinds = [k for k in kinds or () if k is not None]
	if not kinds:
		return None, ""
	byQuant = {quantOf(k): k for k in kinds}
	before = byQuant.get(suggestedQuant(kinds[0])) or kinds[0]
	small = bool(kinds[0].get("small")) and not isMoe(kinds[0])
	ladder = [q for q in (SMALL_LADDER if small else LADDER) if q in byQuant]
	if here is None or not ladder or not any(isDynamic(q) for q in byQuant):
		return before, ""
	fitting = None
	for quant in ladder:
		entry = byQuant[quant]
		where, well, fits = _runsWell(entry, here)
		# The 2-bit quant is Unsloth's floor, not a way to get onto the card: it is suggested only where nothing larger fits
		# the memory at all (on an 8 GB card, Qwen3 14B shared in 4-bit rather than whole in 2-bit).
		if well and (quant != FLOOR or fitting is None):
			if quant == ladder[0]:
				return entry, (f"Unsloth's first choice for {'a small model' if small else 'this model'}, and it "
					f"{_FITS_WORDS[where]}")
			return entry, f"the largest of Unsloth's dynamic quants that {_FITS_WORDS[where]} and is not slower than speech"
		if fits and fitting is None:
			fitting = (entry, where)
	if fitting is not None:
		entry, where = fitting
		if where == "both" and not isMoe(entry):
			after = "; none is whole on your graphics card, so it shares its work with the processor and answers more slowly"
		else:
			after = "; by the guess none of them answers as fast as speech here"
		return entry, f"the largest of Unsloth's dynamic quants that {_FITS_WORDS[where]}{after}"
	return byQuant[ladder[-1]], "the smallest of Unsloth's dynamic quants; even it may not fit this computer's memory"


def suggestText(entry, why):
	"""The suggestion of a quant in a sentence, for the help and for a question about it."""
	if not entry or not why:
		return ""
	return (f"{quantOf(entry)} is suggested for {modelName(entry)} on this computer: {why}. Unsloth measured its dynamic "
		"quants; VisionClaw has not measured them on its own tests yet. Every quant is offered, and the choice is yours.")


# --- In words ---

def _number(value):
	return str(int(round(value)))


def speedText(words):
	"""A range of words a second in words: "about 5 to 12 words a second"."""
	slow, fast = words
	if fast < 1:
		return "less than one word a second"
	if slow < 1:
		return f"from less than one to about {_number(fast)} words a second"
	if _number(slow) == _number(fast):
		return f"about {_number(fast)} words a second"
	return f"about {_number(slow)} to {_number(fast)} words a second"


def _duration(seconds):
	if seconds < 90:
		return f"{_number(max(1, seconds))} seconds"
	return f"{_number(seconds / 60)} minutes"


def loadText(load):
	fast, slow = load
	if _duration(fast) == _duration(slow):
		return _duration(fast)
	if fast >= 90 or slow < 90:
		unit = " minutes" if fast >= 90 else " seconds"
		return f"{_duration(fast).replace(unit, '')} to {_duration(slow)}"
	return f"{_duration(fast)} to {_duration(slow)}"


def waitText(wait):
	"""Seconds before the first word in words: "about 5 to 12 seconds"."""
	fast, slow = wait
	if _duration(fast) == _duration(slow):
		return "about " + _duration(fast)
	return "about " + loadText(wait)


def waitMiddle(fit):
	"""The middle of the wait before the first word of a long request, in seconds."""
	return LONG_REQUEST / max(middle(fit.reads), 1e-9)


def label(fit, measured=False):
	"""What a quant of a model is like here, short enough for the list of quants. measured: the speed was measured on a
	computer like this one (measuredHere), not guessed. A wait of 10 seconds or more before the first word of a long
	request is said too, so that it is heard before the model is chosen."""
	if fit.memoryOk is False:
		return "may not fit this computer's memory: if it starts, far slower than speech"
	text = f"here {speedText(fit.words)}, " + ("measured" if measured else "a guess")
	if middle(fit.words) < SPEECH_WORDS:
		text += ", slower than speech"
	if waitMiddle(fit) >= 10:
		text += f", {waitText(fit.wait)} before the first word of a long request"
	return text


def whereText(fit):
	"""Where a model would run, in words."""
	if fit.kind == "processor":
		return "on the processor alone"
	name = fit.device.name if fit.device is not None else "the graphics chip"
	if fit.kind == "chip":
		where = f"on {name}, the graphics chip built into the processor, through Vulkan"
	else:
		where = f"on {name}, your dedicated graphics card"
	if fit.share < 1:
		gb = fit.device.totalMb / 1024 if fit.device is not None else 0
		where = (f"shared between {name} and the processor, because it needs about {_number(fit.needGb)} GB and the "
			f"graphics chip has {_number(gb)} GB")
	return where


def explain(entry, fit, here):
	"""What the user should know before trying a model here, as sentences, from plain facts."""
	name = modelName(entry)
	lines = [f"{name} would run {whereText(fit)}."]
	measured = measuredHere(entry, here)
	if fit.memoryOk is not False:
		lines.append(f"It would write {speedText(fit.words)}" + (
			f", as measured on {measured[1]} on a computer with the same graphics chip and about as much memory."
			if measured else ": a rough guess from its size and this computer, not measured."))
		if middle(fit.words) < SPEECH_WORDS:
			lines.append("That is slower than speech, which is about 3 words a second, so answers keep you waiting.")
	if fit.memoryOk is not False and (fit.kind == "processor" or fit.share < 1 or waitMiddle(fit) >= 10):
		read = measuredHere(entry, here, READ_MEASURED)
		lines.append("Before its first word it also reads the whole request" + (
			", and with part of it on the processor that is slow" if fit.kind == "processor" or fit.share < 1 else "")
			+ f": for a long request, as VisionClaw's longer questions are, {waitText(fit.wait)} before the answer begins"
			+ (f", as measured on {read[1]} on a computer with the same graphics chip and about as much memory."
				if read else ", a rough guess, not measured."))
		if waitMiddle(fit) > READ_SLOW_SECONDS:
			lines.append("That wait comes with every question VisionClaw puts to it, and a request often has several.")
	if isMoe(entry):
		lines.append(f"It is a mixture of experts: about {_number(entry.get('activeB') or 0)} billion of its "
			f"{_number(entry.get('totalB') or 0)} billion parameters work for each word, which is why it is faster than "
			"its size, and it is best chosen for both jobs, so that it stays loaded.")
	if fit.memoryOk is False:
		lines.append(f"It needs about {_number(fit.needGb)} GB of memory while it runs, and this computer has "
			f"{_number(here.ramGb or 0)} GB" + (
				f" and {_number(fit.device.totalMb / 1024)} GB on its graphics card" if fit.kind == "card" and fit.device else "")
			+ ". It may not start at all, or Windows may use the drive as memory, which makes it write far slower than speech "
			"and the whole computer very slow, NVDA too.")
	drive = {"hdd": "hard disk", "ssd": "SSD"}.get(here.diskKind, "drive")
	if fit.load[0] > 30 or here.diskKind == "hdd":
		lines.append(f"Loading it from your {drive} takes about {loadText(fit.load)}, each time it is loaded.")
	return lines


def roomText(missingBytes, here):
	"""Why a download cannot start: the drive has too little room."""
	need = (missingBytes + DISK_SPARE_GB * 2 ** 30) / 2 ** 30
	free = (here.diskFree or 0) / 2 ** 30
	drive = f"drive {here.drive}" if here.drive else "the drive the models are kept on"
	return (f"There is not enough room on {drive} for this download: it needs about {_number(need)} GB with a little to "
		f"spare, and {_number(free)} GB are free. Nothing was downloaded. Remove models you no longer use, with the button "
		"See, remove or swap models in VisionClaw's settings, or make room on the drive, and try again.")


def question(items, here):
	"""The question before models that are heavy for this computer are tried. items: [(entry, fit)]. The owner's own
	words, 2026-11-21: "are you really sure you want to try to use this model? You can always delete it if it does not
	work. if you do not care about slow generation speeds, based on your hardware, you can still try it"."""
	names = [modelName(entry) for entry, _fit in items]
	one = len(names) == 1
	head = names[0] if one else ", ".join(names[:-1]) + " and " + names[-1]
	lines = [f"Are you really sure you want to try {head}? Here is what to expect on this computer."]
	for entry, fit in items:
		lines += explain(entry, fit, here)
	lines.append(("You can always remove it again if it does not work for you" if one else
		"You can always remove them again if they do not work for you")
		+ ", with the button See, remove or swap models in VisionClaw's settings. If slow answers do not matter to you, "
		"you can still try it.")
	lines.append("Try it anyway?" if one else "Try them anyway?")
	return " ".join(lines)


def machineText(here):
	"""What VisionClaw found about this computer, in a few sentences, for the top of the models window."""
	parts = []
	if here.ramGb:
		parts.append(f"{_number(here.ramGb)} GB of memory")
	for device in here.devices:
		kind = "dedicated graphics card" if device.dedicated else "graphics chip built into the processor, used through Vulkan"
		parts.append(f"{device.name}, a {kind}, with {_number(device.totalMb / 1024)} GB")
	if not here.devices:
		parts.append("no graphics chip the engine can use, so the models run on the processor")
	text = "What VisionClaw found about this computer: " + "; ".join(parts) + "."
	first = backend.plan(here.choice, here.devices)[0]
	text += f" With the graphics setting now chosen, models run first on {backend.describe(first)}."
	if here.diskFree is not None:
		drive = {"hdd": "a hard disk", "ssd": "an SSD"}.get(here.diskKind, "a drive whose kind Windows did not say")
		where = f"drive {here.drive}" if here.drive else "a drive"
		text += f" The models are kept on {where}, {drive}, with {_number(here.diskFree / 2 ** 30)} GB free."
	text += (" The quant lists say about how fast each model would write here: a rough guess, not measured. Speech is "
		"about 3 words a second.")
	return text
