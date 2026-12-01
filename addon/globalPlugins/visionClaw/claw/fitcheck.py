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
from .catalog import entrySize, isMoe, modelName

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
_OWNER_CARD = "NVIDIA GeForce RTX 5060 Laptop GPU"
MEASURED = {
	"qwen3.5-35b-a3b": [(21.0, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-35b-a3b-coder": [(21.0, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.6-35b-a3b": [(19.4, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.6-35b-a3b-coder": [(19.4, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-9b": [(41.5, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
	"qwen3.5-9b-coder": [(41.5, _OWNER_CARD, 31.3, "auto", "2026-11-21")],
}
# How near the memory must be for a computer to count as like the one a model was measured on, in GB.
MEASURED_RAM_GB = 4.0


def measuredHere(entry, here):
	"""(words a second, the day) measured for a model on a computer like this one, or None."""
	if not entry:
		return None
	first = backend.plan(here.choice, here.devices)[0]
	chip = first.device.name if first.device is not None else ""
	for words, measuredChip, ramGb, choice, day in MEASURED.get(entry.get("id"), ()):
		if measuredChip == chip and choice == here.choice and here.ramGb and abs(here.ramGb - ramGb) <= MEASURED_RAM_GB:
			return words, day
	return None

Machine = collections.namedtuple("Machine", "ramGb devices choice diskFree diskKind drive")
Fit = collections.namedtuple("Fit", "kind device share words load memoryOk diskOk heavy needGb")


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
	kind, _device, share = place(entry, here)
	read = perWordGb(entry)
	if read <= 0:
		return 0.0, 0.0
	found = []
	for at in (0, 1):
		seconds = read * share / READ_GBPS[kind][at] + read * (1 - share) / READ_GBPS["processor"][at]
		found.append(WORDS_PER_TOKEN / seconds)
	return found[0], found[1]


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
	fits = memoryOk(entry, here)
	heavy = middle(words) < SPEECH_WORDS or fits is False or load[0] > LOAD_SLOW_SECONDS
	return Fit(kind, device, share, words, load, fits, diskOk(missingBytes, here), heavy, float(entry.get("memoryGb") or 0))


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


def label(fit, measured=False):
	"""What a quant of a model is like here, short enough for the list of quants. measured: the speed was measured on a
	computer like this one (measuredHere), not guessed."""
	if fit.memoryOk is False:
		return "may not fit this computer's memory: if it starts, far slower than speech"
	text = f"here {speedText(fit.words)}, " + ("measured" if measured else "a guess")
	if middle(fit.words) < SPEECH_WORDS:
		text += ", slower than speech"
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
	if fit.kind == "processor" or fit.share < 1:
		lines.append("Before its first word it also reads the whole request, and with part of it on the processor that "
			"is slow: measured on one computer, about ten times slower than a model whole on the card, so a long request "
			"can take many seconds before the answer begins.")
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
