# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Janas-LLM, a second engine the user can choose (docs/PLAN-janas-lookatmyquant.md, J1). The owner chose on
# 2026-12-21, after it was measured on his computer (docs/STATUS.md, "Janas-LLM measured"): "Go on with Janas too": built,
# offered to every user, never the default, and suggested only on a computer with little memory and no graphics card of its
# own, the one case in which it was faster there.
#
# Janas-LLM is an engine in C by Maurizio Cammalleri, under the GNU General Public License, version 3 or later, published
# only at github.com/prabanta-dev/janas (its own read-me warns of a site that offers malware under its name). Read on
# 2026-12-21 from release v2026.12.16 and tried the same day: janas-server.exe runs from a folder that holds nothing else;
# it opens the GGUF files VisionClaw already downloads and Janas's own .jns files; its requests and answers are OpenAI's,
# with llama.cpp's own fields beside them; it says "janas-server v2026.12.16" to --version.
#
# Plain code decides everything here and no model is asked: which one file of which release may be downloaded, what of it is
# kept, how it is started, how much memory it may take, what the user's words ask, and every sentence. Three things hold for
# every start (ALWAYS, and a memory limit): the engine may not go online for a request, it writes nothing of a request to
# the disk, and it never takes all the memory that is free, as it would by itself. No NVDA dependencies.

import json
import os
import re

from . import engines, enginekinds, host

NAME = "Janas-LLM"
REPO = "prabanta-dev/janas"
RELEASES_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=10"
PAGE_URL = f"https://github.com/{REPO}/releases"
HOSTS = engines.HOSTS
LIST_BYTES = 4000000
# The release's own file with the zip's SHA-256 is one line of about 90 bytes.
SHA_BYTES = 2000

# Where it is kept: data/engine/janas/v2026.12.16, with its record engine.json; what it learns about this computer in
# data/engine/janas/cache (disposable; measured again on another computer); what VisionClaw measured of it in tests.json.
FOLDER = "janas"
CACHE = "cache"
INFO = engines.INFO
TESTS = "tests.json"
OPENS = "opens.json"
EXE, CHIPS_EXE, FILE_EXE = ("janas-server", "vkcheck", "jns_check") if host.LINUX else ("janas-server.exe", "vkcheck.exe", "jns_check.exe")
LICENCE_FILE = "LICENSE"
# What of the zip is kept, all from its one folder "janas": the server, the program that says whether a graphics chip
# computes what the processor does, the one that says whether it can open a model file, and the licence. Everything else is
# never unpacked: brebus (an app), janas-get (a downloader), janas-setup (changes editors' settings), the services that
# fetch weather, maps and prices, the converters.
KEPT = (EXE, CHIPS_EXE, FILE_EXE, LICENCE_FILE)
TOP = "janas/"
NEVER = ("brebus.exe", "janas-get.exe", "janas-setup.exe", "janas-mcp.exe", "janas-chat.exe")
# Windows' words for the processor, and Janas's in the names of its files.
ARCHES = {"x64": "x86_64", "arm64": "aarch64"}
# The zip was 78 MB for x64 and 49 MB for ARM64 on 2026-12-21; anything far outside this is not the file it says it is.
MIN_BYTES, MAX_BYTES = 10 * 2 ** 20, 400 * 2 ** 20
# Windows 10, version 1903, is build 18362 ("Needs" in the read-me that comes with it).
LEAST_WINDOWS = (10, 0, 18362)

# In every start (rules 3 and 4 of the plan). --no-web refuses its Wikipedia search, --no-mcp the servers a request may
# name; --no-store and the two --keep-disk keep conversations off the disk; one answer at a time.
ALWAYS = ("--no-web", "--no-mcp", "--no-store", "--keep-disk", "0", "--keep-disk-day", "0", "--parallel", "1")
# Every option VisionClaw starts it with: a release whose help does not name one of them is not used.
FLAGS = ("--host", "--port", "--ctx", "--cache", "--quality", "--cache-dir", "--no-gpu", "--think", "--keep",
	"--keep-memory", "--no-web", "--no-mcp", "--no-store", "--keep-disk", "--keep-disk-day", "--parallel", "--version")
# "nothing lowered": its own default, low, leaves out experts that are not in memory. Accuracy first (rule 7).
QUALITY = "high"
# Conversations kept computed in memory besides the one in use, and the memory for them, so that a question like the one
# before is not read again; its own default is half of all the memory left.
KEPT_TALKS, KEPT_TALKS_GB = 2, 0.5

# How much memory it may take for the experts (--cache, in GiB), from what is free at that start. LEFT_GB stays free
# (what is free is counted after Windows, NVDA and the open programs took theirs); OVER_GB is what it took beside the model itself
# (measured on 2026-12-21: 18.0 GB in use with 14 GiB of experts and 2.6 GB of other weights). Below LEAST_CACHE_GB it
# would read nearly every expert from the drive for every word.
LEFT_GB = 2.0
OVER_GB = 1.5
LEAST_CACHE_GB = 2.0

_TAG = re.compile(r"^v(20\d\d)\.(\d{1,2})\.(\d{1,2})$")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
_SIDE = re.compile(r"^([0-9a-f]{64})\s+\*?(\S+)\s*$")
_VERSION = re.compile(r"\bjanas-server\s+(v20\d\d\.\d{1,2}\.\d{1,2})\b")


class Kind(enginekinds.Kind):
	"""How VisionClaw talks to janas-server (claw/enginekinds.py)."""

	ident = enginekinds.JANAS_ID
	name = NAME
	exe = EXE
	keyed = True
	# It listens only once the model is open; a file read for the first time from a slow drive takes its time.
	startSeconds = 300

	def arguments(self, port, model, mmproj, choice, context, extra):
		# It reads no pictures of the models VisionClaw gives it: a projector is never handed on (runtime.py asks a model
		# in llama.cpp about a picture).
		return [model, "--host", "127.0.0.1", "--port", str(port), "--ctx", str(context)] + list(choice) + list(extra)

	def environment(self, key):
		return {"JANAS_API_KEY": key} if key else {}

	def ready(self, health):
		# "warming" answers requests too, and can last for ever: its filling of the cache may stop before the end (seen on
		# 2026-12-21). "calibrating" makes a request wait.
		return isinstance(health, dict) and health.get("status") == "ok" and health.get("state") in (None, "ready", "warming")

	def request(self, body):
		# Its figures come with OpenAI's usage, which is sent only where it is asked for.
		return dict(body, stream_options={"include_usage": True}) if body.get("stream") else body

	def figures(self, message):
		usage = message.get("usage")
		own = usage.get("janas") if isinstance(usage, dict) else None
		if not isinstance(own, dict):
			return None

		def number(value):
			return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else 0.0
		kept = number((usage.get("prompt_tokens_details") or {}).get("cached_tokens"))
		read, wrote = max(0.0, number(usage.get("prompt_tokens")) - kept), number(usage.get("completion_tokens"))
		reading, writing = number(own.get("input_seconds")), number(own.get("output_seconds"))
		return {
			"cache_n": int(kept), "prompt_n": int(read), "prompt_ms": reading * 1000, "predicted_n": int(wrote),
			"predicted_ms": writing * 1000, "prompt_per_second": read / reading if reading else 0.0,
			"predicted_per_second": wrote / writing if writing else 0.0}


KIND = Kind()


# --- What may be downloaded ---

def _when(tag):
	found = _TAG.match(str(tag or ""))
	return tuple(int(part) for part in found.groups()) if found else None


def assetName(archWord):
	"""The one file of a release that may be downloaded for this processor ("x64", "arm64"), or "" for another."""
	return f"janas-windows-{ARCHES[archWord]}.zip" if archWord in ARCHES else ""


def _asset(release, name, least, most):
	"""A file of a release at its own address on github.com, with a size and a SHA-256 from GitHub, or None."""
	tag = release.get("tag_name")
	for asset in release.get("assets") or ():
		if not isinstance(asset, dict) or asset.get("name") != name:
			continue
		size, digest = asset.get("size"), _DIGEST.match(str(asset.get("digest") or ""))
		if asset.get("browser_download_url") != f"https://github.com/{REPO}/releases/download/{tag}/{name}":
			continue
		if not isinstance(size, int) or isinstance(size, bool) or not least <= size <= most or not digest:
			continue
		return {"name": name, "url": asset["browser_download_url"], "size": size, "sha256": digest.group(1)}
	return None


def newest(releases, current, archWord, failed=()):
	"""The newest full release that is newer than the one here (current, its version or ""), as {"version", "tag", "name",
	"url", "size", "sha256", "shaUrl", "published", "arch"}, or None. Drafts, pre-releases, tags that are more than a date
	(v2026.12.16-test1), releases that failed VisionClaw's test here, and releases without the one zip or without its own
	file of its SHA-256 are passed over. Raises ValueError where what came back is not a list."""
	if not isinstance(releases, list):
		raise ValueError("What GitHub answered is not a list of releases.")
	have, best = _when(current) or (0, 0, 0), None
	name = assetName(archWord)
	for release in releases if name else ():
		if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
			continue
		tag = release.get("tag_name")
		when = _when(tag)
		if when is None or when <= have or tag in failed or (best and when <= _when(best["tag"])):
			continue
		found, side = _asset(release, name, MIN_BYTES, MAX_BYTES), _asset(release, name + ".sha256", 60, SHA_BYTES)
		if found is None or side is None:
			continue
		best = dict(found, version=tag, tag=tag, arch=archWord, shaUrl=side["url"],
			published=str(release.get("published_at") or "")[:10])
	return best


def confirmed(found, sideText):
	"""Whether the release's own file names the very SHA-256 GitHub gives for the zip. Raises ValueError where not: then
	nothing is downloaded."""
	match = _SIDE.match(str(sideText or "").strip())
	if not match or match.group(2) != found["name"]:
		raise ValueError(f"the release's own file of the SHA-256 of {found['name']} could not be read")
	if match.group(1) != found["sha256"]:
		raise ValueError(f"GitHub and the release's own file do not give the same SHA-256 for {found['name']}")
	return True


def unpackPlan(names):
	"""Which files of the zip are kept, and under which name: [(name in the zip, name on the disk)], and how many are left
	out. Raises ValueError, with the reason, where the zip is not laid out as Janas's is or lacks a file."""
	names = [str(name) for name in names]
	for name in names:
		if not name.startswith(TOP) or "\\" in name or ":" in name or ".." in name.split("/"):
			raise ValueError(f"the download holds {name!r}, and Janas's downloads keep everything in one folder, so VisionClaw did not use it")
	kept = [(TOP + name, name) for name in KEPT if TOP + name in names]
	missing = [name for name in KEPT if TOP + name not in names]
	if missing:
		raise ValueError(f"the download has no {engines._joined(missing)}, which VisionClaw needs")
	return kept, len([name for name in names if not name.endswith("/")]) - len(kept)


def parseVersion(text):
	"""What it says of itself with --version ("v2026.12.16"), or ""."""
	found = _VERSION.search(str(text or ""))
	return found.group(1) if found else ""


def missingFlags(helpText):
	known = engines.flagsIn(helpText)
	return [flag for flag in FLAGS if flag not in known]


def windowsOk(version):
	"""Whether Windows is new enough: version as (major, minor, build), None where it could not be read."""
	return None if not version else tuple(version[:3]) >= LEAST_WINDOWS


# --- What is here ---

def record(found, files, flags, tested, today):
	return {
		"engine": NAME, "version": found["version"], "arch": found.get("arch", ""), "source": found.get("url", ""),
		"zip": found.get("name", ""), "sha256": found.get("sha256", ""), "size": int(found.get("size") or 0),
		"published": found.get("published", ""), "day": today, "files": files, "flags": sorted(flags), "tested": tested}


def packaged(folder, run):
	"""What package.nix writes of the Janas it built, for linux-paths.json. run(program, option) gives what it prints. Raises ValueError where VisionClaw cannot use it."""
	exe = os.path.join(folder, EXE)
	version, helpText = parseVersion(run(exe, "--version")), run(exe, "--help")
	missing = missingFlags(helpText)
	if not version:
		raise ValueError(f"{exe} did not say its version")
	if missing:
		raise ValueError(f"{exe} does not know the options VisionClaw starts it with: {', '.join(missing)}")
	return {"engine": NAME, "version": version, "dir": folder, "flags": sorted(engines.flagsIn(helpText) & set(FLAGS))}


def installed(engineRoot):
	"""Every Janas VisionClaw downloaded that is whole, newest first: its record with "dir". engineRoot: the folder engine
	of VisionClaw's data. A Janas the user installed themself is never looked for."""
	root, found = os.path.join(engineRoot, FOLDER), []
	try:
		names = os.listdir(root)
	except OSError:
		names = []
	for name in names:
		folder = os.path.join(root, name)
		if _when(name) is None or not os.path.isdir(folder):
			continue
		try:
			with open(os.path.join(folder, INFO), encoding="utf-8") as f:
				info = json.load(f)
			whole = isinstance(info, dict) and info.get("version") == name and all(
				os.path.getsize(os.path.join(folder, one)) == int(facts["size"]) for one, facts in info["files"].items())
			whole = whole and {EXE, LICENCE_FILE} <= set(info["files"])
		except (OSError, ValueError, KeyError, TypeError, AttributeError):
			continue
		if whole:
			found.append(dict(info, dir=folder))
	return sorted(found, key=lambda one: _when(one["version"]), reverse=True)


# --- How it is started ---

def cacheGb(freeGb, expertsGb, denseGb):
	"""How many GiB of experts it may keep in memory, in halves: all of them where they fit, else what is free at this
	start less what stays free for Windows and NVDA and what the rest of the model takes; None where that is too little to
	start it at all. freeGb None (Windows did not say): the least, so that it is never started without a limit."""
	most = max(LEAST_CACHE_GB, float(expertsGb or 0) + 0.5)
	if freeGb is None:
		return LEAST_CACHE_GB
	room = float(freeGb) - LEFT_GB - OVER_GB - float(denseGb or 0)
	if room < LEAST_CACHE_GB:
		return None
	return int(min(most, room) * 2) / 2


def engineArgs(cache, cacheDir, gpu=True, quality=QUALITY):
	"""What is told to a start beside the model, the port and the context: always a memory limit, always nothing online and
	nothing kept on the disk. cache: from cacheGb."""
	if not cache or cache <= 0:
		raise ValueError("Janas is never started without a limit for its memory")
	return ["--cache", f"{cache:g}", "--quality", quality, "--think", "off", "--keep", str(KEPT_TALKS), "--keep-memory",
		f"{KEPT_TALKS_GB:g}", "--cache-dir", cacheDir, *ALWAYS] + ([] if gpu else ["--no-gpu"])


def environment(engineRoot):
	"""The folders it may use, all inside VisionClaw's own: %LOCALAPPDATA%\\janas and %APPDATA%\\janas belong to a Janas the
	user may have installed and are never touched."""
	root = os.path.join(engineRoot, FOLDER)
	cache = os.path.join(root, CACHE)
	return {"JANAS_CACHE_DIR": cache, "JANAS_MODELS": os.path.join(root, "none"), "XDG_DATA_HOME": cache,
		"XDG_CACHE_HOME": cache, "XDG_CONFIG_HOME": cache}


# --- What its own two small programs say ---

def chipOk(text):
	"""What vkcheck says of the graphics chip Janas would use: True where every test passed, False where a test failed or
	it would take none, None where nothing it says is known."""
	low = str(text or "").lower()
	if "every test passed" in low and "would use gpu" in low:
		return True
	if "would use gpu" in low or "gpu 0:" in low or "no gpu" in low or "no vulkan" in low:
		return False
	return None


_ARCH = re.compile(r"\barch ([a-z0-9_-]{2,40}), (\d{1,4}) layers\b")


def fileOk(text):
	"""The architecture jns_check names for a model file it can open ("qwen4exp"), or "" where it cannot."""
	found = _ARCH.search(str(text or ""))
	return found.group(1) if found else ""


# --- What the user's words ask ---

INFO_JOB, GET_JOB, USE_JOB, LEAVE_JOB, REMOVE_JOB = "janas_info", "get_janas", "use_janas", "use_llama", "remove_janas"
TUNE_JOB = "calibrate_janas"
JOBS = (INFO_JOB, GET_JOB, USE_JOB, LEAVE_JOB, REMOVE_JOB, TUNE_JOB)

# "Janus" is how the speech model may write it down; alone it is also a god and a picture model, so only with "engine".
_JANAS = re.compile(r"\bjanas(?:[- ]?llm)?\b|\bjanus(?:[- ]llm| engine)\b|\b(?:the )?engine janus\b", re.IGNORECASE)
_LLAMA = re.compile(r"\bllama[ .-]?cpp\b|\bllama ?c\+\+", re.IGNORECASE)
_NOT = re.compile(r"\b(?:don'?t|do not|never|not)\b.{0,20}\b(?:use|get|download|install|switch|remove|update)\b", re.IGNORECASE)
_REMOVE = engines._REMOVE
_LEAVE = re.compile(
	r"\b(?:use|using|run|switch(?: back)? to|go back to|change(?: back)? to|return to|back to)\s+(?:the )?(?:engine )?"
	r"(?:llama[ .-]?cpp|llama ?c\+\+)|\b(?:stop|quit) using janas\b|\b(?:switch|go|change) (?:away |back )from janas\b"
	r"|\b(?:switch|turn) (?:janas(?:-llm)? off|off janas)\b", re.IGNORECASE)
_GET = re.compile(r"\b(?:get|download|install|fetch|add|update|upgrade|newer|newest|latest|set ?up|up[- ]to[- ]date)\b", re.IGNORECASE)
_TUNE = re.compile(r"\b(?:re-?)?calibrat\w*\b|\b(?:re-?)?tun(?:e|ing)\b|\boptimi[sz]e\b", re.IGNORECASE)
_USE = re.compile(r"\b(?:use|switch|change|run|turn on|go (?:over )?to|start|try|activate)\b", re.IGNORECASE)
_ASKS = re.compile(r"^\W*(?:what|which|is|are|do|does|have|has|did|who|where|when|can|tell me|say)\b|\?\s*$", re.IGNORECASE)


def wish(part):
	"""What the user's words ask of Janas, as one of JOBS, or None. Kept narrow: only words that name Janas, or that say
	to use llama.cpp again; an older engine, a newer llama.cpp and llama.cpp's own facts stay with claw/engines.py, and a
	how-question or a why-question is answered from the help and starts nothing."""
	text = " ".join(str(part or "").split())
	if not text or engines._HOW_WHY.match(text) or _NOT.search(text):
		return None
	named = bool(_JANAS.search(text))
	if _LEAVE.search(text) and not re.search(r"\b(?:older|old|newer|newest|latest|build|update|before)\b", text, re.IGNORECASE):
		return LEAVE_JOB if not re.match(r"^\W*(?:what|which|do|does|are|is)\b", text, re.IGNORECASE) else (INFO_JOB if named else None)
	if not named:
		return None
	if _REMOVE.search(text):
		return REMOVE_JOB
	if _ASKS.search(text) and not re.match(r"^\W*(?:can|could|would|will) you\b", text, re.IGNORECASE):
		return INFO_JOB
	if _TUNE.search(text):
		return TUNE_JOB
	if _GET.search(text):
		return GET_JOB
	if _USE.search(text):
		return USE_JOB
	return INFO_JOB if len(text.split()) <= 4 else None


# --- What the user is told ---

def named(engine):
	return f"{NAME} {engine['version']}" if engine else NAME


# What was measured, for the sentences below, word for word from docs/STATUS.md ("Janas-LLM measured", 2026-12-21).
MEASURED = (
	"Measured on 2026-12-21 on a computer with a graphics card of 8 GB and 31 GB of memory, with Qwen 4: llama.cpp gave the "
	"first word of an answer to a long request after 4 seconds, Janas-LLM after about 30. With only about 10 GB of memory "
	"free and no card, Janas-LLM took 35 seconds where llama.cpp took 78, and wrote more slowly. The answers were as good.")
FOR_WHOM = "It can help on a computer with little memory and no graphics card of its own; on others, llama.cpp is usually faster."


def infoText(here, using, engineKind):
	"""Whether Janas is here and in use, what it is for, and the words for it. here: installed(); using: whether a model
	runs in it or would; engineKind: the setting."""
	lines = [
		f"{NAME} is a second engine VisionClaw can run a model with, beside llama.cpp. It is written by Maurizio Cammalleri, "
		"under the GNU General Public License, version 3 or later."]
	if here:
		one = here[0]
		day = engines._day(one.get("day"))
		lines.append(f"{named(one)} is on this computer" + (f", downloaded on {day}" if day else "") + f", in {one['dir']}, "
			f"{engines._megabytes(engines.folderSize(one['dir']))} MB.")
		lines.append("It is the engine you chose." if engineKind == enginekinds.JANAS_ID
			else "It is not in use: your models run in llama.cpp. Say \"switch to Janas\" to use it.")
	else:
		lines.append("It is not on this computer. Say \"get the Janas engine\" to download it, after a question.")
	lines += [FOR_WHOM, MEASURED, "It reads text only: a question about a picture goes to a model in llama.cpp."]
	if here:
		lines.append("Say \"use llama.cpp again\" to go back, or \"remove the Janas engine\" to delete it.")
	return "\n".join(lines)


def availableText(found):
	day = engines._day(found.get("published"))
	return f"{NAME} {found['version']} is available" + (f", published on {day}" if day else "") + f", a download of {engines._megabytes(found['size'])} MB."


def question(found, here, modelLine, tuning=""):
	"""The question before the download, whole: the file, its size, where it is from, its licence, that few Windows
	computers have run it, how it is checked and tested, and what stays as it is."""
	return " ".join(part for part in (
		availableText(found),
		f"You have {here[0]['version']}, which is deleted once the new one has passed its test." if here else "",
		f"It is the file {found['name']} from its maker's own page, github.com/{REPO}, under the GNU General Public License, "
		"version 3 or later; its source is on the same page. Its size and SHA-256 come from there too, which shows that the "
		"file arrived whole, not who made it.",
		"It is a young engine: its maker's page names five Windows computers that ran it.",
		FOR_WHOM,
		"VisionClaw starts it so that it goes nowhere online, keeps nothing of what you ask on the disk, and leaves memory "
		"free for NVDA." + (" " + modelLine if modelLine else ""),
		"llama.cpp stays, and stays the engine in use until you say otherwise." if not here else "",
		tuning,
		"Nothing about you is sent. Download and test it?") if part)


def modelLine(names):
	return (f"After the download it is tested here with {engines._joined(names)}, and timed beside llama.cpp." if names else
		"No model it can run is on this computer yet, so it is only started to say its version and its options.")


def newestText(here):
	return (f"{named(here[0])} is the newest release; there is nothing newer to download." if here else
		f"{NAME} has no release that VisionClaw can use on this computer's processor. Nothing was downloaded.")


def failedText(found, why):
	return (f"{NAME} {found['version']} was downloaded and did not pass VisionClaw's test: {why}. It is not used, it was "
		"deleted, and it is not offered again. Your models run in llama.cpp as before.")


def timingText(test):
	"""What the test on this computer measured, in a sentence. test: {"model", "janas": {"wait", "wrote"}, "llama": the same
	or None}, wait in seconds before the first word, wrote in words a second."""
	if not test or not test.get("janas"):
		return ""

	def one(name, figures):
		return f"{name} gave the first word after {figures['wait']:.0f} seconds and wrote about {figures['wrote']:.0f} words a second"
	text = f"Timed here with {test['model']} and a long request: " + one(NAME, test["janas"])
	if test.get("llama"):
		text += "; " + one("llama.cpp", test["llama"])
		text += ". " + (f"{NAME} was faster here." if faster(test) else "llama.cpp was faster here.")
	else:
		text += "."
	return text


def _whole(figures, words=100):
	"""Seconds until an answer of so many words to a long request is there."""
	return figures["wait"] + words / max(0.05, figures["wrote"])


def faster(test):
	"""Whether Janas gave a whole answer to a long request sooner than llama.cpp in the test here: the wait before the first
	word and the writing of a hundred words together, by a tenth or more, so that chance decides nothing. None where one of
	them was not timed."""
	if not test or not test.get("janas") or not test.get("llama"):
		return None
	return _whole(test["janas"]) < 0.9 * _whole(test["llama"])


def adoptedText(engine, testText, removedText=""):
	"""Said once a release is here and passed. Measuring how a model runs fastest is a job of its own, asked about first."""
	return " ".join(part for part in (
		f"{named(engine)} is on this computer and passed its test.", testText,
		"Your models still run in llama.cpp. Say \"switch to Janas\" to use it, and \"calibrate Janas\" to have it measure how your "
		"model runs fastest here.", removedText) if part)


def switchQuestion(engine, model, pictures):
	"""Asked before the models are switched to Janas. model: the model that would run in it, in words; pictures: which model
	is asked about pictures then, in words, or ""."""
	return " ".join((
		f"Run {model} in {named(engine)} from now on?", FOR_WHOM,
		(f"Questions about pictures go to {pictures}, in llama.cpp." if pictures else
			"It reads no pictures, and no other model that sees is on this computer: a picture is then described by the same "
			"model in llama.cpp, which has to be loaded each time."),
		"Say \"use llama.cpp again\" to go back."))


# How long a calibration took on the owner's computer on 2026-12-21 (336 seconds with Qwen4 35B A3B), as the rough range said.
CALIBRATE_MINUTES = "about 5 to 15 minutes"


def calibrateQuestion(model, jns=False):
	"""Asked before the engine measures how a model runs fastest here (the owner, 2026-12-21: "Ask first, say how long")."""
	return (f"Let {NAME} measure how {model} runs fastest on this computer? It takes {CALIBRATE_MINUTES}, and VisionClaw's models "
		"answer nothing meanwhile. Press NVDA+Alt+P to hear how far it is and NVDA+Alt+X to stop it. Without it the model works "
		"as it is. On one computer it made the wait before a long answer a quarter shorter"
		+ (", but with the models in Janas's own format it made that wait longer." if jns else "."))


def calibratedText(model, seconds, before, after):
	"""What a calibration did, from the timings before and after it (timingText's figures), or None where not timed."""
	text = f"{NAME} measured how {model} runs fastest here, in {max(1, round(seconds / 60))} minutes."
	if before and after:
		text += (f" The first word of an answer to a long request came after {before['wait']:.0f} seconds before and after "
			f"{after['wait']:.0f} seconds now, and it writes about {after['wrote']:.0f} words a second, before {before['wrote']:.0f}.")
	return text


def switchedText(engine, model):
	return f"{model} runs in {named(engine)} from now on. It starts with your next request. Say \"use llama.cpp again\" to go back."


NOT_HERE = f"{NAME} did not come with this package of VisionClaw, so your models run in llama.cpp. Nothing was changed." if host.LINUX else f"{NAME} is not on this computer. Say \"get the Janas engine\" to download it, after a question. Nothing was changed."
LEFT = "Your models run in llama.cpp again from the next request on."
ALREADY_LLAMA = "Your models run in llama.cpp already. Nothing was changed."


def needsText(model):
	return (f"{model} runs in the {NAME} engine only, and that is not on this computer. The button \"Find the best fit for this "
		"computer\" gets both, after a question. Nothing was downloaded.")


def notStartedText(model, why):
	"""Said where a model did not start in Janas: nothing is switched by itself (the plan, J7)."""
	return (f"{model} did not start in {NAME}: {str(why).rstrip('.')}. Say \"use llama.cpp again\" to run your models in "
		"llama.cpp, and then ask again.")


def tooLittleText(model, freeGb):
	return (f"there is too little memory free for {model}: {freeGb:.0f} GB, and Windows and NVDA need some of it. Close other "
		"programs, or choose a smaller model")


def removeQuestion(here, inUse):
	size = sum(engines._megabytes(engines.folderSize(one["dir"])) for one in here)
	return (f"Remove {engines._joined(named(one) for one in here)}, {size} MB?"
		+ (" Your models then run in llama.cpp again." if inUse else "")
		+ " No model is deleted, and you can download the engine again.")


def removedText(gone, freed, stayed):
	if not gone:
		return f"{named(stayed[0]) if stayed else NAME} could not be removed: its folder is still there. Close any program that uses it, and say it again."
	text = f"Removed {engines._joined(named(one) for one in gone)}" + (f", which made {engines._megabytes(freed)} MB free." if freed > 0 else ".")
	return text + (f" {engines._joined(named(one) for one in stayed)} is still there." if stayed else "")
