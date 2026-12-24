# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine tuned for the computer it runs on: which of its settings are tried with the user's own model, what counts as better, and what is kept. The owner on 2026-12-24: "whenever a new llamacpp or
janas build is updated, visionclaw plus goose must tune the new engines to work as efficiently as possible based on user's detected computer architecture and specs", and: "must always tune for each build,
accounting for me 'the user,' plus all other users on their various computers and their various architectures too."

claw/backend.py chooses the usual settings from what the computer is; they were measured on one computer. Here nothing is taken from that one: every setting is started with the model that is really used, on the
chip or the processor it really runs on, and asked questions of the lengths VisionClaw and Goose ask. A setting takes the place of the usual one only where it was clearly faster (GAIN), and was so again when it
was measured a second time. What is kept holds for that build, that model file and that computer alone (key), so a portable copy on another computer is tuned anew. Goose's model runs in the same engine,
started the same way, so it has all of it too.

The settings that are tried, each read in the help of llama.cpp b13696 on 2026-12-24 (GGML_OP_OFFLOAD_MIN_BATCH in its ggml-vulkan.cpp, see backend.SPLIT_ON_CHIP):
- batch: how many pieces of a request are worked in one go ("-ub", and "-b", which is never below it);
- onChip: for a model shared between a chip and the processor, the fewest pieces the chip helps with;
- threads, reading: the processor's threads for writing and for reading a request ("-t", "-tb"), where the processor computes. Never all of its logical processors: NVDA and the user's programs keep theirs;
- flash: flash attention turned off ("-fa off"), which some graphics chips are faster without.

Plain code, no model is asked anything about it. No NVDA dependencies: whatever starts an engine comes in as a function (trial)."""

import json
import os
import time

from . import backend, debuglog, processor, safewrite

FILE = "tuned.json"
# A setting has to save at least this share of the time to count: two runs with the same settings differ by a few percent.
GAIN = 0.05
# Two starts with the same settings this near to each other are alike. The first real tuning (the owner's computer, 2026-12-24) timed the usual settings once, at the very beginning, with the model still coming from the disk
# and other programs at work: 170 pieces a second, and 374 with a setting that was no better. So the usual settings are started until two starts are alike, at most this often, and once more at the end.
ALIKE, MOST_USUAL = 0.1, 4
# Tuned another way than now: what was kept then does not count.
WAY = 2
# What one round of work is, in pieces: the requests VisionClaw's questions were counted from on 2026-12-15 are mostly 35 to 879 pieces, Goose's and the long ones 2,000 and more.
LONG, MIDDLE, SHORT, WRITES = 2400, 1200, 400, 300
LONGEST_READ = 20.0  # seconds: on a slow computer the long request is made shorter
LEAST_LONG = 600
# How long it may take in all: some minutes, more where one start of the model alone takes long.
LEAST_SECONDS, MOST_SECONDS, TRIALS = 240.0, 900.0, 11
NEVER = 1000000  # onChip: the chip never helps
FLASH = "-fa"
# While the user is away: how long nothing was typed, and how often that is looked at.
AWAY_SECONDS, LOOK_SECONDS = 180, 60
BY_ITSELF, ASKED = "idle", "asked"
MODES = (BY_ITSELF, ASKED)


class Stopped(Exception):
	"""The user stopped it, or something else needs the model now."""


def key(engine, model, choice, split, cpu, memoryGb):
	"""What a tuning holds for. engine: the build in words; model: its file; choice: a backend.Backend."""
	chip = "the processor" if choice.device is None else f"{choice.device.name}, {choice.device.totalMb} MB" + (", shared" if split else "")
	cores = f"{cpu.fast} of {cpu.cores} cores, {cpu.logical} logical" if cpu else "cores unknown"
	return " | ".join((str(engine), os.path.basename(str(model)), chip, cores, f"{round(memoryGb or 0)} GB"))


def place(choice, split):
	return backend.PROCESSOR if choice.kind == backend.CPU else backend.SPLIT if split else backend.WHOLE


def ladders(where, cpu, flags=()):
	"""[(setting, its values in order, the usual one among them)], the one that mattered most first."""
	batches = [256, 512, 1024, 2048] + ([4096, 8192] if where == backend.SPLIT else [])
	found = [("batch", batches, backend.SPLIT_BATCH if where == backend.SPLIT else 512)]
	if where == backend.SPLIT:
		found.append(("onChip", [128, 512, backend.SPLIT_ON_CHIP, NEVER], backend.SPLIT_ON_CHIP))
	if where != backend.WHOLE and cpu and cpu.cores >= 1:
		most = max(1, cpu.logical - backend.LEFT_FREE)
		writing = sorted({max(1, cpu.fast // 2), max(1, cpu.fast * 3 // 4), cpu.fast, min(cpu.cores, most) if processor.hybrid(cpu) else cpu.fast})
		found.append(("threads", writing, cpu.fast))
		usual = max(cpu.fast, cpu.fastLogical - backend.LEFT_FREE)
		found.append(("reading", sorted({cpu.fast, usual, max(usual, most)}), usual))
	if FLASH in flags:
		found.append(("flash", ["auto", "off"], "auto"))
	return [item for item in found if len(item[1]) > 1]


def lengths(short, where):
	"""(the long request, the one between or 0, the short one) in pieces, from how many pieces a second the short one was read with."""
	long_ = int(min(LONG, max(LEAST_LONG, (short or 0) * LONGEST_READ)))
	return long_, min(MIDDLE, long_ // 2) if where == backend.SPLIT else 0, SHORT


def cost(figures):
	"""How many seconds one round of work takes with these figures: a long request, one between, four short ones, and what is written. figures: pieces a second as {"long", "middle", "short", "wrote"}."""
	at = lambda name: max(0.01, float(figures.get(name) or figures.get("long") or 0))  # noqa: E731
	return LONG / at("long") + MIDDLE / at("middle") + 4 * SHORT / at("short") + WRITES / max(0.01, float(figures.get("wrote") or 0))


class Result:
	"""setting: what is kept, {} where the usual settings are the fastest. usual, best: the figures of both, of several starts the better ones of the usual settings and the worse ones of the best. tried: how many
	settings beside the usual ones were started. whole: all of them were tried. steady: the usual settings were as fast at the end as before; else the computer did something else meanwhile, and nothing can be said."""

	def __init__(self, setting, usual, best, tried, whole, seconds, steady=True):
		self.setting, self.usual, self.best, self.tried, self.whole, self.seconds, self.steady = setting, usual, best, tried, whole, seconds, steady


def alike(one, other):
	"""Whether two starts took about the same time for a round of work."""
	return abs(cost(one) - cost(other)) <= ALIKE * min(cost(one), cost(other))


def run(trial, where, cpu, flags=(), known=None, clock=time.monotonic, say=None, fresh=None):
	"""Find the fastest settings. trial(setting): starts the model with them ({} is the usual ones) and gives its figures, or None where it did not start or did not answer as it has to; it raises Stopped.
	known: what was measured before this was stopped, {the setting as text: figures}; it is added to. fresh: called before a start with the usual settings that everything after it is held against. Returns a Result, or None
	where the model does not even run with the usual settings."""
	known, say, began = {} if known is None else known, say or (lambda number: None), clock()
	named = lambda setting: json.dumps(setting, sort_keys=True)  # noqa: E731
	starts = [0]

	def started(setting):
		starts[0] += 1
		say(starts[0])
		found = trial(setting)
		debuglog.log("engine", f"Tuning: {setting or 'the usual settings'}: {found}")
		return found

	def measured(setting):
		if named(setting) not in known:
			known[named(setting)] = started(setting)
		return known[named(setting)]

	# The usual settings, until two starts are alike: the first reads the model from the disk. After a break one start says whether the computer is as it was; else all is measured again.
	last, took = known.get(named({})), 0.0
	for _start in range(MOST_USUAL):
		if last is None and fresh:
			fresh()
		at = clock()
		found = started({})
		took = clock() - at
		if found is None:
			return None
		if last is not None and alike(found, last):
			last = min(found, last, key=cost)
			break
		known.clear()
		last = found
		if fresh:
			fresh()
	usual = known[named({})] = last
	budget = min(MOST_SECONDS, max(LEAST_SECONDS, TRIALS * took))
	best, figures, whole = {}, usual, True

	def better(setting):
		"""Whether these settings are clearly faster than the best until now; they are the best then."""
		nonlocal best, figures
		found = measured(setting)
		if found is None or cost(found) > cost(figures) * (1 - GAIN):
			return False
		best, figures = setting, found
		return True

	for name, values, start in ladders(where, cpu, flags):
		at = values.index(start)
		for way in (-1, 1):
			here, moved = at, False
			while 0 <= here + way < len(values):
				if clock() - began > budget:
					whole = False
					break
				here += way
				if not better(dict(best, **{name: values[here]})):
					break
				moved = True
			if moved:
				break
	# Both once more, from new starts: what was only luck, a cooler chip at the beginning, or another program at work meanwhile does not count.
	again = started(best) if best else None
	after = started({})
	steady = after is not None and alike(after, usual)
	usual = min((item for item in (usual, after) if item), key=cost)
	if best:
		slower = max(figures, again, key=cost) if again else None
		if slower is None or cost(slower) > cost(usual) * (1 - GAIN):
			best, figures = {}, usual
		else:
			figures, steady = slower, True
	return Result(best, usual, figures if best else usual, max(1, len(known) - 1), whole, clock() - began, steady)


# --- What is kept ---

class Kept:
	"""The file tuned.json in the engine's folder: {key: {"setting", "usual", "best", "day", "tried"}}."""

	def __init__(self, folder):
		self.path = os.path.join(folder, FILE)
		self._data = None

	def _all(self):
		if self._data is None:
			try:
				with open(self.path, encoding="utf-8") as f:
					found = json.load(f)
			except (OSError, ValueError):
				found = {}
			self._data = {str(name): item for name, item in found.items() if isinstance(item, dict) and isinstance(item.get("setting"), dict) and item.get("way") == WAY} if isinstance(found, dict) else {}
		return self._data

	def has(self, name):
		return name in self._all()

	def setting(self, name):
		"""The settings kept for this, or {} for the usual ones."""
		return dict((self._all().get(name) or {}).get("setting") or {})

	def keep(self, name, result, engines=()):
		"""Kept, and read back. engines: the builds that are here now; what was kept for others goes. Whether the file holds it."""
		day = time.strftime("%Y-%m-%d")
		data = {old: item for old, item in self._all().items() if not engines or old.split(" | ")[0] in engines}
		data[name] = {"setting": result.setting, "usual": result.usual, "best": result.best, "day": day, "tried": result.tried, "way": WAY}
		try:
			os.makedirs(os.path.dirname(self.path), exist_ok=True)
			safewrite.writeText(self.path, json.dumps(data, indent=1), encoding="utf-8", newline="\n")
		except OSError as e:
			debuglog.error("engine", "The settings the engine was tuned with could not be written", e)
			return False
		self._data = None
		return self.setting(name) == result.setting and self.has(name)

	def forget(self, name):
		if self._all().pop(name, None) is not None:
			safewrite.writeText(self.path, json.dumps(self._data, indent=1), encoding="utf-8", newline="\n")

	def usual(self, name):
		"""The usual settings from now on for this, and nothing is tried again by itself. Whether the file holds it."""
		return self.keep(name, Result({}, {}, {}, 0, True, 0.0))

	def about(self, name):
		"""One sentence on what is kept for this, for the question which engine runs; "" where nothing is."""
		item = self._all().get(name)
		if not item:
			return ""
		if not item["setting"]:
			return "It runs with its usual settings here" + (f"; VisionClaw tried others on {day(item.get('day'))}, and they were not faster." if item.get("tried") else ".")
		return f"It is tuned for this computer since {day(item.get('day'))}: the model writes {_times(item['best'].get('wrote'), item['usual'].get('wrote'))} and a long request is read {_times(item['best'].get('long'), item['usual'].get('long'))}."


# --- What the user is told ---

def day(iso):
	try:
		when = time.strptime(str(iso), "%Y-%m-%d")
	except ValueError:
		return "an earlier day"
	return f"{when.tm_mday} {time.strftime('%B %Y', when)}"


def _times(now, before):
	share = float(now or 0) / max(0.01, float(before or 0))
	return "as fast as before" if abs(share - 1) < GAIN else f"{share:.1f} times as fast" if share >= 1.1 else f"{round((share - 1) * 100)} percent faster" if share > 1 else f"{round((1 - share) * 100)} percent slower"


def text(result, engine, model, whereSaid):
	"""What came of it, from the figures alone. engine: the build in words."""
	minutes = max(1, round(result.seconds / 60))
	took = f"in {minutes} minute{'' if minutes == 1 else 's'}"
	if not result.setting:
		return (f"VisionClaw tuned {engine} for {model} on {whereSaid}: it tried {result.tried} setting{'' if result.tried == 1 else 's'} {took}, and the usual ones are the fastest on this computer, so they stay."
			+ ("" if result.whole else " Not all of them were tried, because that would have taken too long here."))
	return (f"VisionClaw tuned {engine} for {model} on {whereSaid}, {took}. With the settings it found, a long request is read {_times(result.best.get('long'), result.usual.get('long'))}, a short one "
		f"{_times(result.best.get('short'), result.usual.get('short'))}, and the model writes {_times(result.best.get('wrote'), result.usual.get('wrote'))}. Goose works with them too.")


def unsteady(byItself=True):
	"""Said where the figures cannot be compared."""
	return ("VisionClaw could not tell which settings of the engine are fastest, because the computer was busy with something else meanwhile. The usual settings stay. "
		+ ("VisionClaw tries it again while you are away from the keyboard." if byItself else "Say \"tune the engine\" again when the computer has little to do."))


MINUTES = "5 to 15 minutes"


def question(byItself=True):
	"""What the question before a new build says of it."""
	return (f"Afterwards VisionClaw tunes it for this computer: in the background it tries which settings of the engine are fastest with your model here, for {MINUTES}, and gives way when you ask for something."
		if byItself else "")


def soonText(byItself=True, mains=True):
	"""Said once a new build is in use, or the user asked for the tuning."""
	if not byItself:
		return "Say \"tune the engine\" to have VisionClaw find its fastest settings for this computer."
	if mains is False:
		return "VisionClaw tunes it for this computer as soon as the computer is plugged in: on the battery the figures would be wrong."
	return (f"VisionClaw tunes it for this computer now, in the background, which takes {MINUTES}, and tells you when it is done. Ask for anything meanwhile: the tuning gives way and goes on later. "
		"NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it.")


STOPPED = "You stopped the tuning of the engine, so its usual settings are used. Say \"tune the engine\" to do it later."
USUAL = "The engine runs with its usual settings again from the next start on. Say \"tune the engine\" to have VisionClaw find the fastest ones again."
NO_MODEL = "No model is on this computer yet, so there is nothing to tune the engine with. Choose one in the models window, NVDA+Alt+M."


def mayNow(idle, mains, busy, listening, full=False, asked=False, rested=0.0, rest=0.0):
	"""Whether the engine may be tuned at this moment. asked: the user or an update asked for it, so nobody has to be away; else the user has to be away from the keyboard, with nothing on the whole screen (full), such as
	a game that is played with a controller. Never on the battery, while VisionClaw works, or while NVDA reads on or listens. rested: how long no model was used; rest: how long that has to be, after the tuning gave way."""
	if mains is False or busy or listening or rested < rest:
		return False
	return asked or (idle >= AWAY_SECONDS and not full)


# --- What the model is asked while it is timed ---

COLOURS = ("green", "red", "blue", "white", "brown")
FORM = {"type": "object", "properties": {"colour": {"type": "string", "enum": list(COLOURS)}}, "required": ["colour"], "additionalProperties": False}
WRITE = "Write the numbers from one to one hundred as words, in order, with a comma after each. Write nothing else."
WRITE_PIECES = 96
_LINES = (
	"The bus to the harbour leaves at the full hour and stops near the old library.", "A baker on the corner sells warm bread until noon, and soup on cold days.",
	"In the garden behind the house grow beans, onions and a small pear tree.", "The radio plays quiet music in the evening while the kettle boils.",
	"Two letters arrived on Monday, one from a cousin and one from the bank.", "The stairs have twelve steps, a handrail on the left and a landing halfway up.",
	"Before the walk the dog waits at the gate with its lead beside it.", "The market is open on Friday, and the fruit is best early in the morning.")


def page(pieces, number):
	"""(a request of about this many pieces, the colour that answers it). number: another one each time, so that the engine reads all of it again; one line in the middle holds what is asked for."""
	colour = COLOURS[number % len(COLOURS)]
	count = max(2, round(pieces / 17))
	lines = [_LINES[(number + at) % len(_LINES)] for at in range(count)]
	lines.insert(count // 2, f"The front door of the house was painted {colour} last summer.")
	return f"Page {number} of a notebook. " + " ".join(lines) + "\n\nWhich colour is the front door? Answer in the form.", colour


def figure(timings, name):
	"""Pieces a second from what the engine says of one question: name is "prompt" or "predicted"; None where it does not say."""
	try:
		count, milliseconds = float(timings[f"{name}_n"]), float(timings[f"{name}_ms"])
	except (KeyError, TypeError, ValueError):
		return None
	return count * 1000 / milliseconds if count >= 1 and milliseconds > 0 else None
