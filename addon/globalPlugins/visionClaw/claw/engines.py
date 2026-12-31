# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - the engine that runs the models, and keeping it up to date. The owner said on 2026-11-23: "first:
# identify what engine is being used to run the models, llamacpp, etcetera. next: give the user the option to download
# and update the engine to the latest version, along with all the latest dlls that go with it. including any that
# decode video and audio for future work on this project. I do not want the user's engine such as llamacpp to become
# outdated. everything must remain in sync."
#
# The engine is llama.cpp's server (llama.cpp by the ggml-org project, MIT licence), its Vulkan build for Windows, with
# every DLL that comes with it: the libraries of ggml, llama.cpp and mtmd, which decodes pictures and sound itself.
# Video it hands to FFmpeg (claw/ffmpeg.py). Read on 2026-11-23 from build 11435, which came with VisionClaw, and from
# build 12651, the newest that day: both answer "--version" with "version: ... (build N, commit C)", both list
# "--video-ffmpeg-dir" in their help, and llama.cpp marks every one of its releases as a pre-release, one every hour or
# so. The Windows Vulkan build is one zip file, llama-b<N>-bin-win-vulkan-<x64|arm64>.zip, with every file at its top
# and no llama.cpp licence in it; GitHub gives its size and SHA-256.
#
# Plain code decides everything here, and no model is asked: which engine is on the computer and which one is used,
# whether a newer build exists and which one file may be downloaded for it, which files of the download are kept, what
# its help must name, and every sentence the user is told. The NVDA side (engineupdate.py) goes online only after the
# user said yes or chose the daily look, downloads, and tests the new engine with one of the user's own models before it
# is used. The owner chose on 2026-11-23: "Only when asked, daily as a choice". Once the new engine is in use, every older
# engine VisionClaw downloaded is deleted (replaced): the owner said on 2026-11-24, "when a new version of llamacpp is
# downloaded by visionclaw, delete the old llama engine because it is no longer needed. visionclaw must not clutter the
# user's computer." Asked the same day whether the engine that came with VisionClaw should go too, he said: "Yes, delete
# it too". So it is deleted with the others, but only where the new build was tested with one of the user's own models;
# where no model was there to test it with, it stays as the one to go back to. No NVDA imports.

import datetime
import json
import os
import re

from . import host, updates

REPO = "ggml-org/llama.cpp"
# Every release is looked at, not only the one GitHub calls the latest: llama.cpp marks all of them as pre-releases.
RELEASES_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=10"
PAGE_URL = f"https://github.com/{REPO}/releases"
# The servers the list and the file may come from: GitHub's API, its pages, and the server it sends a release's files
# from (read on 2026-11-23: github.com answers a release file with a redirect to release-assets.githubusercontent.com).
HOSTS = ("api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
# Ten releases of llama.cpp were about 870 KB of JSON on 2026-11-23.
LIST_BYTES = 4000000
MANUAL, AUTO = updates.MANUAL, updates.AUTO
MODES = updates.MODES
CHECK_EVERY_SECONDS = updates.CHECK_EVERY_SECONDS

# Where the engines are kept: the one that came with VisionClaw in the add-on's own folder engine, a downloaded one in
# the folder engine of VisionClaw's data, one folder for each build (b12651), with engine.json, which says what it is.
FOLDER = "engine"
INFO = "engine.json"
STATE = "engines.json"
DOWNLOADS = "downloads"
INCOMING = ".incoming-"
# A folder being deleted is first renamed with this prefix, so that it is no engine any more at once; where a file of it
# was still in use and stays behind, what is left is swept when VisionClaw starts next (engineupdate.Keeper.cleanIncoming).
LEAVING = ".leaving-"
# What the engine says of itself while a newer build is tested with the user's models (engineupdate.Keeper._testModels):
# written in the engine folder while the test runs, and taken away when the test ends, however it ends; what a test
# that NVDA closed in the middle left is swept when VisionClaw starts (Keeper.cleanIncoming). Found inside NVDA on
# 2026-11-24: it stayed behind after "update the engine".
TEST_LOG = "test.log"
# On Linux it is llama.cpp's own program, from the system's packages (onlinux/enginekeeper.py).
EXE = "llama-server" if host.LINUX else "vcengine.exe"
SERVER = "llama-server.exe"
LICENCE_FILE = "LICENSE-llama.cpp"
KIND = "vulkan"
# Windows' own words for the processor (PROCESSOR_ARCHITECTURE, platform.machine()) and llama.cpp's for its builds.
ARCHES = {"amd64": "x64", "x86_64": "x64", "x64": "x64", "arm64": "arm64", "aarch64": "arm64"}
# The Vulkan build was 37 MB on 2026-11-23; anything far outside this is not the file it says it is.
MIN_BYTES, MAX_BYTES = 5 * 2 ** 20, 400 * 2 ** 20
# What an engine must have for VisionClaw to use it: the server, the libraries the server and the models need, and the
# library that reaches graphics chips through Vulkan.
NEEDED = (SERVER, "llama.dll", "ggml.dll", "ggml-base.dll", "mtmd.dll", "ggml-vulkan.dll")
# Every option VisionClaw starts the engine with (engine.py, claw/backend.py, voiceinput.py) and the two it asks it
# about. A build whose help does not name one of them is not used: it would not start. tests/test_engines.py fails when
# one of those files uses an option that is not here.
FLAGS = ("-m", "--host", "--port", "-c", "-np", "--no-webui", "--mmproj", "-ngl", "--device", "--no-mmproj-offload",
	"--fit", "--list-devices", "--version", "-t", "-tb", "-b", "-ub")
# Where the engine finds FFmpeg for video; given only to an engine whose help names it.
VIDEO_FLAG = "--video-ffmpeg-dir"
# The engine's own warm-up, an empty run before it says it is ready. VisionClaw warms the model up itself right after
# (engine.py, _warmUp: one real question, a picture for a model that sees), which compiles the graphics chip's shaders
# too, so the engine's own run is a second one that only adds to the wait. Given only to an engine whose help names it.
# Measured on 2026-12-06 with Qwen3.5 9B on the owner's RTX 5060 (8 GB): ready 0.1 to 0.5 s sooner, the first question
# as fast; on the processor alone and for the mixture-of-experts model, see docs/STATUS.md.
NO_WARMUP = "--no-warmup"
# Every option an engine's record keeps (engine.json, "flags"): those VisionClaw needs, and those it gives only to an
# engine whose help names them.
# For the search by meaning in the chat (meaningfinder.py): tried with the engine in use, and where an engine does not know
# them, the chat searches by words. Read in the help of b13030 on 2026-12-21.
EMBEDDING_FLAGS = ("--embedding", "--pooling")
OPTIONAL = (VIDEO_FLAG, NO_WARMUP) + EMBEDDING_FLAGS
RECORDED = FLAGS + OPTIONAL

_TAG = re.compile(r"^b(\d{1,7})$")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
_VERSION = re.compile(r"version:\s*(\S+)\s*\(build\s*(\d+),\s*commit\s*([0-9a-f]{6,40})\)", re.IGNORECASE)
_BUILT = re.compile(r"^\s*built with (.+?)\s*$", re.IGNORECASE | re.MULTILINE)
_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,90}$")
_FOLDER = re.compile(r"^b(\d{1,7})$")
_FLAG = re.compile(r"^--?[a-z][a-z0-9-]*$")
_PLACEHOLDER = re.compile(r"^(?:[A-Z][A-Z0-9_|<>-]*|\[[^\]]*\]|<[^>]*>|\{[^}]*\}),?$")


# --- What an engine is ---

def parseVersion(text):
	"""What an engine says of itself with --version, as {"version", "build", "commit", "compiler"}, or None where it
	says nothing VisionClaw knows."""
	found = _VERSION.search(str(text or ""))
	if not found:
		return None
	built = _BUILT.search(str(text or ""))
	return {"version": found.group(1), "build": int(found.group(2)), "commit": found.group(3),
		"compiler": built.group(1) if built else ""}


def flagsIn(helpText):
	"""The options an engine's --help names, each as it is written ("-ngl", "--fit"). Only the first column of a line
	that begins with an option counts, so that an option a description merely mentions is not taken for one."""
	found = set()
	for line in str(helpText or "").splitlines():
		words = line.split()
		if not words or not words[0].startswith("-"):
			continue
		for word in words:
			word = word.rstrip(",")
			if _FLAG.match(word):
				found.add(word)
			elif not _PLACEHOLDER.match(word):
				break
	return found


def missingFlags(helpText):
	"""The options VisionClaw needs that an engine's help does not name, in VisionClaw's order."""
	known = flagsIn(helpText)
	return [flag for flag in FLAGS if flag not in known]


def arch(machine):
	"""llama.cpp's word for this computer's processor ("x64", "arm64"), or "" where it builds nothing for Windows on it."""
	return ARCHES.get(str(machine or "").strip().lower(), "")


def assetName(build, archWord):
	return f"llama-b{int(build)}-bin-win-{KIND}-{archWord}.zip"


def needed(kind=KIND):
	return NEEDED if kind == KIND else NEEDED[:-1]


def unpackPlan(names):
	"""Which files of a downloaded engine are kept, and under which name: every DLL, the licence files, and the server
	as vcengine.exe; the other programs of the release are left out, since VisionClaw runs none of them. Returns
	(kept, leftOut): kept is a list of (name in the zip, name on the disk). Raises ValueError, with a sentence, where
	the download is not laid out as llama.cpp's builds are, or lacks a file VisionClaw needs."""
	kept, leftOut = [], []
	for name in names:
		name = str(name)
		if name.endswith("/") or "/" in name or "\\" in name or ".." in name or ":" in name or not _FILE.match(name):
			raise ValueError(
				f"the download holds {name!r}, and llama.cpp's builds keep every file at the top, so VisionClaw did not "
				"use it")
		low = name.lower()
		if low == SERVER:
			kept.append((name, EXE))
		elif low.endswith(".dll") or low.startswith("license"):
			kept.append((name, name))
		else:
			leftOut.append(name)
	have = {name.lower() for name, _disk in kept}
	missing = [name for name in needed() if name.lower() not in have]
	if missing:
		raise ValueError(f"the download has no {_joined(missing)}, which VisionClaw needs")
	return kept, leftOut


def record(found, facts, files, flags, tested, today):
	"""What engine.json says of a downloaded engine: which build, where it came from, every file with its size and
	SHA-256, the options VisionClaw looks for in its help, and how it was tested here."""
	return {
		"engine": "llama.cpp server", "build": int(found["build"]), "version": facts.get("version", ""),
		"commit": facts.get("commit", ""), "compiler": facts.get("compiler", ""), "kind": KIND, "arch": found.get("arch", ""),
		"tag": found.get("tag", ""), "source": found.get("url", ""), "zip": found.get("name", ""),
		"sha256": found.get("sha256", ""), "size": int(found.get("size") or 0), "published": found.get("published", ""),
		"day": today, "files": files, "flags": sorted(flags), "tested": tested}


def readInfo(folder):
	"""What engine.json in an engine's folder says, or None."""
	try:
		with open(os.path.join(folder, INFO), encoding="utf-8") as f:
			info = json.load(f)
	except (OSError, ValueError):
		return None
	if not isinstance(info, dict):
		return None
	try:
		info["build"] = int(info.get("build") or 0)
	except (TypeError, ValueError):
		return None
	return info


def intact(folder, info):
	"""Whether every file engine.json names is in the folder with its size, and the engine is there."""
	if not os.path.isfile(os.path.join(folder, EXE)):
		return False
	files = info.get("files") if isinstance(info, dict) else None
	if not isinstance(files, dict):
		return True
	for name, facts in files.items():
		try:
			if os.path.getsize(os.path.join(folder, name)) != int((facts or {}).get("size")):
				return False
		except (OSError, TypeError, ValueError):
			return False
	return True


def folderSize(folder):
	total = 0
	try:
		for name in os.listdir(folder):
			path = os.path.join(folder, name)
			if os.path.isfile(path):
				total += os.path.getsize(path)
	except OSError:
		pass
	return total


def installed(bundledDir, dataDir):
	"""Every engine on this computer, newest first: the one that came with VisionClaw, and each downloaded one that is
	whole. Each is engine.json's facts with "dir" and "bundled". The one that came with VisionClaw counts as build 0
	where it has no engine.json, so that any downloaded build is newer."""
	found = []
	info = readInfo(bundledDir) or {}
	if os.path.isfile(os.path.join(bundledDir, EXE)):
		found.append(dict(info, dir=bundledDir, bundled=True, build=int(info.get("build") or 0)))
	root = os.path.join(dataDir, FOLDER)
	try:
		names = os.listdir(root)
	except OSError:
		names = []
	for name in names:
		match = _FOLDER.match(name)
		path = os.path.join(root, name)
		if not match or not os.path.isdir(path):
			continue
		info = readInfo(path)
		if info is None or info["build"] != int(match.group(1)) or not intact(path, info):
			continue
		found.append(dict(info, dir=path, bundled=False))
	# The one that came with VisionClaw goes after a downloaded one of the same build.
	return sorted(found, key=lambda e: (-e["build"], e["bundled"]))


BUNDLED = "bundled"


def key(engine):
	"""What an engine is known by in engines.json and in the list of changes: "bundled" for the one that came with
	VisionClaw, else its folder's name, "b12651"."""
	return BUNDLED if engine.get("bundled") else f"b{int(engine['build'])}"


def choose(engines, pinned=""):
	"""The engine to use: the one the user went back to (pinned, its key), while it is here; else the newest."""
	if not engines:
		return None
	for engine in engines:
		if pinned and key(engine) == pinned:
			return engine
	return engines[0]


def byKey(engines, wanted):
	return next((engine for engine in engines if key(engine) == wanted), None)


def before(engines, using):
	"""The engine to go back to from the one in use: the newest one older than it, or None."""
	older = [e for e in engines if e["dir"] != using["dir"] and e["build"] < using["build"]]
	return older[0] if older else None


def spare(engines, using):
	"""The engines that are not in use, which can be removed after a question: every downloaded one, and the one that
	came with VisionClaw too (the owner, 2026-11-24: "Yes, delete it too")."""
	return [e for e in engines if e["dir"] != using["dir"]]


def replaced(engines, build, shippedToo=True):
	"""The engines a newer build takes the place of, deleted once it passed its test and is in use
	(engineupdate.Keeper.getEngine): every one VisionClaw downloaded but that build, and the one that came with
	VisionClaw, which the owner said on 2026-11-24 is to go too ("Yes, delete it too"). shippedToo is False where the
	new build could not be tested with one of the user's models: then the one that came with VisionClaw stays, so that
	there is an engine to go back to."""
	return [e for e in engines if (shippedToo if e.get("bundled") else int(e["build"]) != int(build))]


def shipped(engines):
	"""The engine that came with VisionClaw, or None where it is not here."""
	return next((e for e in engines if e.get("bundled")), None)


def extraArgs(using, ffmpegDir):
	"""What VisionClaw adds to every start of this engine, each only where the engine's help names the option: no warm-up
	of its own (NO_WARMUP), and where FFmpeg is, for video, where it is here. Nothing else."""
	flags = (using or {}).get("flags", ())
	extra = [NO_WARMUP] if NO_WARMUP in flags else []
	if ffmpegDir and VIDEO_FLAG in flags:
		extra += [VIDEO_FLAG, ffmpegDir]
	return extra


# --- What the engine knows ---

def knows(dllBytes, architecture):
	"""Whether the engine's llama.dll has a model architecture's name, such as "qwen35moe", as a text of its own: the
	way catalog.ENGINE_ARCHITECTURES was read from build 11435's llama.dll. So a newer engine, downloaded here, lets a
	newer kind of model be offered without a newer VisionClaw."""
	name = str(architecture or "")
	if not re.match(r"^[a-z][a-z0-9_-]{1,40}$", name):
		return False
	return b"\x00" + name.encode("ascii") + b"\x00" in (dllBytes or b"")


# --- A newer build on GitHub ---

def _asset(release, build, archWord):
	"""The engine's file of a release, as {"name", "url", "size", "sha256"}, or None. Only the Vulkan build for this
	processor, named for the release's own build, at its own address on github.com, with a size and a SHA-256, counts.
	The SHA-256 comes from GitHub like the file itself: it shows that the file arrived whole, not who made it."""
	tag = release.get("tag_name")
	wanted = assetName(build, archWord)
	for asset in release.get("assets") or ():
		if not isinstance(asset, dict) or asset.get("name") != wanted:
			continue
		size, digest = asset.get("size"), _DIGEST.match(str(asset.get("digest") or ""))
		if asset.get("browser_download_url") != f"https://github.com/{REPO}/releases/download/{tag}/{wanted}":
			continue
		if not isinstance(size, int) or isinstance(size, bool) or not MIN_BYTES <= size <= MAX_BYTES or not digest:
			continue
		return {"name": wanted, "url": asset["browser_download_url"], "size": size, "sha256": digest.group(1)}
	return None


def newest(releases, current, archWord, failed=()):
	"""The newest build that is newer than the one in use, as a dictionary: build, tag, name, url, size, sha256,
	published, arch; or None. releases is GitHub's list. Drafts, tags that are no build number, builds that failed
	VisionClaw's test here (failed), and releases without the one file that may be downloaded are passed over.
	Raises ValueError where what came back is not a list of releases."""
	if not isinstance(releases, list):
		raise ValueError("What GitHub answered is not a list of releases.")
	failed = {int(b) for b in failed}
	best = None
	for release in releases:
		if not isinstance(release, dict) or release.get("draft"):
			continue
		tag = _TAG.match(str(release.get("tag_name") or ""))
		if not tag:
			continue
		build = int(tag.group(1))
		if build <= int(current or 0) or build in failed or (best and build <= best["build"]):
			continue
		found = _asset(release, build, archWord)
		if found is None:
			continue
		found.update(build=build, tag=release["tag_name"], arch=archWord, published=str(release.get("published_at") or "")[:10])
		best = found
	return best


def due(mode, lastChecked, now):
	"""Whether the list should be read by itself now: only with the daily choice, and not within a day."""
	return updates.due(mode, lastChecked, now)


# --- What the user's words ask ---

INFO_JOB, UPDATE_JOB, BACK_JOB, FFMPEG_JOB, REMOVE_JOB, TUNE_JOB = "engine_info", "update_engine", "engine_back", "get_ffmpeg", "remove_engine", "tune_engine"
JOBS = (INFO_JOB, UPDATE_JOB, BACK_JOB, FFMPEG_JOB, REMOVE_JOB, TUNE_JOB)

# VisionClaw's engine by its names: llama.cpp, its server, ggml, and "the engine" said of VisionClaw or its models.
_ENGINE = re.compile(
	r"\bllama[ .-]?cpp\b|\bllama ?c\+\+|\bllama[ -]?server\b|\bvc ?engine\b|\bggml\b"
	r"|\b(your|yours|visionclaw'?s?|vision claw'?s?|the models'?|the model'?s|models?|ai|local|inference|llm) engines?\b"
	r"|\bengines? (that|which|you use to|visionclaw uses to) (runs?|run|loads?|load) (the |your |my |its |all the )?(ai |local )?models?\b"
	r"|\bengines? (is |are )?(being )?used (to run|for|by|with) (the |your |my |all the )?(ai |local )?models?\b"
	r"|\b(what|which) engines? (do|does|did|are|is) (you|visionclaw|vision claw)\b"
	r"|\b(newest|latest|newer|older|old|previous|current|bundled|original|downloaded|other|spare|unused) engines?\b"
	r"|\bthe engines?\b", re.IGNORECASE)
# The engine named where FFmpeg is to be got too: "update the engine and FFmpeg".
_ENGINE_TOO = re.compile(
	r"\b(update\w*|upgrad\w*|refresh|renew|sync\w*)\b.{0,40}\b(engines?|llama[ .-]?cpp|llama[ -]?server)\b"
	r"|\b(engines?|llama[ .-]?cpp)\b.{0,40}\b(update\w*|upgrad\w*|up[- ]?to[- ]?date|newest|latest)\b", re.IGNORECASE)
# Engines that are something else: of a search, a game, a voice, a program, a car.
_OTHER = re.compile(
	r"\b(search|searching|game|games|gaming|speech|voice|voices|tts|synth\w*|text[- ]to[- ]speech|braille|physics|"
	r"render\w*|browser|javascript|js|script|scripting|unreal|unity|godot|source|database|chess|rules?|template|"
	r"workflow|motor|jet|steam|diesel|petrol|gas|fire|translation|recognition|ocr|layout|web|pdf|print|"
	r"recommendation)\s+engines?\b"
	r"|\bengines? (of|for|in|behind|used by|that runs|that powers) (this|the|my|that|a|an) (game|program|app|application|"
	r"website|site|page|car|truck|plane|boat|search)\b"
	r"|\b(game|program|app|application|website|site|page)'?s engine\b"
	r"|\bwhat engine (does|did|is|was) (this|the|my|that|it) (game|program|app|application|website|site|page|made|built)\b"
	r"|\b(car|truck|vehicle|motorbike|motorcycle|boat|plane|aircraft|lawn ?mower|check engine)\b", re.IGNORECASE)
_FFMPEG = re.compile(r"\bff[ -]?mpeg\b|\bff[ -]?probe\b|\bvideo decod\w*\b|\bdecod\w* (of )?videos?\b", re.IGNORECASE)
# FFmpeg used for something: that is a tool used on a file, not FFmpeg kept for the engine.
_USE_FFMPEG = re.compile(
	r"\b(use|using|with|run|running|through|via)\s+ff[ -]?(mpeg|probe)\s+(to|on|for)\b"
	r"|\bff[ -]?(mpeg|probe)\b.{0,40}\b(convert|compress|trim|cut|extract|encode|record|merge|join|resize|transcode)\b"
	r"|\b(convert|compress|trim|cut|extract|encode|record|merge|join|resize|transcode)\b.{0,60}\bwith\s+ff[ -]?(mpeg|probe)\b",
	re.IGNORECASE)
# The engine tuned for the computer it runs on (claw/tune.py): said of the engine, or, with the computer named, of the models, VisionClaw or Goose.
_HERE = r"\b(?:for|to|on) (?:this|my|the) (?:computer|pc|laptop|machine|hardware|system|graphics card)\b"
_TUNES = re.compile(
	r"\b(?:re-?|fine-?)?tun(?:e|ing)\b|\boptimi[sz](?:e|ing)\b|\bspeed (?:it |that |things )?up\b|\b(?:find|try|test|measure|work out|look for) (?:out )?(?:the )?(?:fastest|best|quickest) settings\b"
	r"|\bmake\b.{1,40}\b(?:run|work|go|be|answer)?\s*(?:faster|quicker|as (?:fast|quick) as)\b", re.IGNORECASE)
_TUNED_THING = re.compile(r"\b(?:engines?|llama[ .-]?cpp|llama[ -]?server)\b", re.IGNORECASE)
_TUNED_HERE = re.compile(r"\b(?:engines?|(?:ai |local |the |my |your )models?|visionclaw|vision claw|goose|yourself)\b.*?" + _HERE, re.IGNORECASE)
_UNTUNE = re.compile(
	r"\bun-?tune\b|\b(?:stop|quit|without|forget|drop|undo|don'?t|do not|turn off)\b.{0,30}\b(?:tun(?:ed|ing|e)|tuned settings)\b|\b(?:use|go back to|back to|restore|with)\b.{0,20}\b(?:usual|normal|default|standard) settings\b", re.IGNORECASE)
_ASKING = re.compile(r"^\W*(?:what|which|who|when|where|is|are|was|were|did|does|do|has|have|should|tell me|say)\b", re.IGNORECASE)
# A how-question or a why-question is answered, and nothing is done (planner._HOW, _WHY): the help says how.
_HOW_WHY = re.compile(
	r"^\W*(?:(?:hey|ok|okay|please|so)\W+)*(?:vision ?claw\W+)?(how (do|can|could|would|should|does|did) (i|you|we|one|it|visionclaw)|"
	r"how to|why|what happens (if|when))\b", re.IGNORECASE)
_REMOVE = re.compile(
	r"\b(remove|delete|uninstall|erase|clean (up|out)|get rid of|throw (away|out)|free (up )?(the )?(space|room)|"
	r"take (away|off))\b", re.IGNORECASE)
_ALL = re.compile(r"\b(all|every|both|everything)\b", re.IGNORECASE)
_BACK = re.compile(
	r"\b(switch|go|roll|change|revert|return|move|put|turn)( it| things| that)? back\b|\broll ?back\b|\bdowngrad\w*\b"
	r"|\b(use|using|go to|switch to|change to|run|restore|go with|keep)( the| my)? (older|old|previous|earlier|last|"
	r"bundled|original|built[- ]in|first)\b"
	r"|\b(use|switch to|go back to|restore)\b.{0,40}\bcame with (visionclaw|vision claw|you|the add-?on)\b", re.IGNORECASE)
_UPDATE = re.compile(
	r"\b(update\w*|upgrad\w*|newer|newest|latest|up[- ]?to[- ]?date|out[- ]?of[- ]?date|outdated|old|new (version|build|"
	r"release)s?|in sync|sync\w*|current)\b", re.IGNORECASE)
_GET = re.compile(r"\b(download\w*|get|fetch|install\w*|add|set ?up|need|want|grab|bring|look for|check for|refresh|renew)\b",
	re.IGNORECASE)
_INFO = re.compile(
	r"\b(what|which|whats|tell|say|show|list|info\w*|about|versions?|builds?|where|using|use|uses|used|run|runs|running|"
	r"have|has|status|details?|know|is|are|does|do)\b|\?\s*$", re.IGNORECASE)
# A question about the models, which model_info answers; it says the engine too (runtime.aboutText).
_MODELS = re.compile(r"\b(which|what) (ai )?models?\b|\bmodels? (do|does|are|is) (you|visionclaw)\b", re.IGNORECASE)


def wish(part):
	"""What the user's words ask of VisionClaw's engine or of FFmpeg for it, or None where they ask no such thing:
	{"job": one of JOBS, "ffmpeg": FFmpeg is named, "all": every old one is meant}. Kept narrow: a search engine, a
	game's engine, a voice, FFmpeg used on a file, and a how-question or a why-question are no job here."""
	text = " ".join(str(part or "").split())
	if not text or _HOW_WHY.match(text):
		return None
	ff = bool(_FFMPEG.search(text))
	engine = bool(_ENGINE.search(text)) and not _OTHER.search(text)
	if not ff and not _ASKING.match(text) and not _OTHER.search(text):
		if engine and _UNTUNE.search(text):
			return {"job": TUNE_JOB, "ffmpeg": False, "all": False, "usual": True}
		if _TUNES.search(text) and (engine and _TUNED_THING.search(text) or _TUNED_HERE.search(text)) and not (_UPDATE.search(text) or _REMOVE.search(text)):
			return {"job": TUNE_JOB, "ffmpeg": False, "all": False, "usual": False}
	if not ff and not engine:
		return None
	# A sound or video file named by its ending is something FFmpeg is to be used on.
	if ff and (_USE_FFMPEG.search(text) or re.search(r"\w\.(?:mp[34]|m4[av]|wav|flac|ogg|opus|wma|aac|avi|mkv|mov|webm|wmv)\b", text, re.IGNORECASE)):
		return None
	found = {"ffmpeg": ff, "all": bool(_ALL.search(text))}
	if _REMOVE.search(text):
		return dict(found, job=REMOVE_JOB)
	if engine and _BACK.search(text):
		return dict(found, job=BACK_JOB)
	# FFmpeg to be got "for the engine" is FFmpeg alone; the engine is updated too only where the words say so.
	if ff and engine and not _ENGINE_TOO.search(text):
		engine = False
	if engine and (_UPDATE.search(text) or _GET.search(text)) and not re.search(r"^\W*(what|which)\b", text, re.IGNORECASE):
		return dict(found, job=UPDATE_JOB)
	if ff and not engine and (_GET.search(text) or _UPDATE.search(text)) and not re.search(
			r"^\W*(what|which|is|are|do|does|have)\b", text, re.IGNORECASE):
		return dict(found, job=FFMPEG_JOB)
	if engine and _MODELS.search(text):
		return None
	if _INFO.search(text):
		return dict(found, job=INFO_JOB)
	return None


def jobOf(part):
	found = wish(part)
	return found["job"] if found else None


# --- What the user is told ---

def _joined(items):
	items = [str(i) for i in items]
	if len(items) <= 1:
		return "".join(items)
	return ", ".join(items[:-1]) + " and " + items[-1]


def _day(iso):
	"""A day as people say it: 23 November 2026; "" where it is not a day."""
	try:
		when = datetime.date.fromisoformat(str(iso or "")[:10])
	except ValueError:
		return ""
	return f"{when.day} {when.strftime('%B')} {when.year}"


def _megabytes(size):
	return max(1, round(int(size or 0) / 2 ** 20))


def named(engine):
	"""An engine as the user hears it: "llama.cpp build 12651"."""
	if not engine:
		return "no engine"
	build = engine.get("build") or 0
	return f"llama.cpp build {build}" if build else "the llama.cpp engine that came with VisionClaw"


def where(engine):
	return "it came with VisionClaw" if engine.get("bundled") else (
		f"VisionClaw downloaded it on {_day(engine.get('day'))}" if _day(engine.get("day")) else "VisionClaw downloaded it")


def infoText(using, engines, ffmpegLine, archWord=""):
	"""Which engine VisionClaw runs its models with, in plain sentences: the engine, its build, where it is from and
	where it is, what it decodes itself, FFmpeg for video, the other engines here, and the words that update it."""
	if not using:
		return (
			"VisionClaw's engine is missing: there is no vcengine.exe in its engine folder. Say \"update the engine\" to "
			"download llama.cpp's newest build, after a question.")
	lines = [
		"VisionClaw runs its models with llama.cpp's server, the engine of the llama.cpp project, under the MIT licence.",
		f"The engine in use is {named(using)}"
		+ (f", version {using['version']}, commit {using['commit']}" if using.get("version") and using.get("commit") else "")
		+ f", the {(using.get('kind') or KIND).capitalize()} build for Windows"
		+ (f" {using.get('arch') or archWord}" if (using.get("arch") or archWord) else "")
		+ f"; {where(using)}. It is in {using['dir']}, "
		+ f"{_megabytes(folderSize(using['dir']))} MB.",
		"It reads pictures and sound itself, with its library mtmd.dll. For video it uses FFmpeg.",
		ffmpegLine,
	]
	others = [e for e in engines if e["dir"] != using["dir"]]
	if others:
		lines.append("Also on this computer: " + _joined(
			f"{named(e)}, {where(e)}, {_megabytes(folderSize(e['dir']))} MB" for e in others) + ".")
		lines.append("Say \"switch back to the older engine\" to use the one before, or \"remove the old engines\" to make room.")
	lines.append(
		"To look for a newer build, say \"update the engine\", or press the button Look for a newer engine in VisionClaw's "
		"settings. Nothing is downloaded without a question.")
	return "\n".join(line for line in lines if line)


def availableText(found, using):
	"""The sentence that says a newer build exists."""
	gap = int(found["build"]) - int((using or {}).get("build") or 0)
	day = _day(found.get("published"))
	have = f"You have build {using['build']}, {gap} builds older" if (using or {}).get("build") else "You have the engine that came with VisionClaw"
	return (
		f"llama.cpp build {found['build']} is available" + (f", published on {day}" if day else "") + f". {have}. "
		f"It is a download of {_megabytes(found['size'])} MB.")


def called(engine):
	"""An engine as the user hears it in a list of engines: "llama.cpp build 11435 that came with VisionClaw" for the one
	that came with VisionClaw, so that it is known among the others; else named."""
	if engine and engine.get("bundled") and engine.get("build"):
		return f"{named(engine)} that came with VisionClaw"
	return named(engine)


def startFailed(using, older):
	"""Said after what the engine said, where a model started on no choice of graphics (docs/PLAN-small-steps.md, S5):
	the engine in use by its name and, where an older engine is on this computer, the words that go back to it. It does
	not say that the engine is at fault: a model may also not start for want of memory. Nothing is changed by itself.
	using, older: the engines in words, or ""."""
	if not using:
		return ""
	text = f"The models run with {using}, the engine in use."
	if older:
		text += (
			" If this model started before with an older engine, say \"switch back to the older engine\" to go back to "
			f"{older}, which is still on this computer.")
	return text


def noFallback(start, which):
	"""Said where no older engine is left: that, and what to do if the one left ever stops working."""
	return (f"{start} no older engine to go back to: if {which} ever stops working, say \"update the engine\" to get "
		"llama.cpp's newest build again, or install VisionClaw again.")


def _stays(fallback, why=""):
	"""The sentence that says the engine that came with VisionClaw stays to go back to, or "" where it is not here."""
	if not fallback:
		return ""
	name = f", {named(fallback)}," if fallback.get("build") else ""
	return (f"{why}{'t' if why else 'T'}he engine that came with VisionClaw{name} stays, so that \"switch back to the "
		"older engine\" or \"undo that\" goes back to it.")


def laterText(names):
	"""Said where a file of a deleted folder was still in use (engineupdate.Keeper.removeChecked): the rest goes when
	VisionClaw starts next."""
	names = list(names)
	if not names:
		return ""
	return (f"A file of {_joined(names)} was still in use, so what is left of {'them' if len(names) > 1 else 'it'} is "
		"deleted the next time NVDA starts.")


def question(found, using, modelLine, ffmpegLine="", others=(), shippedToo=True, tuning=""):
	"""The question before a newer engine is downloaded, whole: which build, how big, from where, how it is checked and
	tested, which engines it replaces and are deleted once it works (others: the engines on this computer now;
	shippedToo: the new build is tested with a model, so the one that came with VisionClaw goes too), and what there is
	to go back to."""
	old = replaced(others, found["build"], shippedToo)
	fallback = shipped([e for e in others if e not in old])
	deleted = ""
	if old:
		many = len(old) > 1
		deleted = (f"Once it has passed the test and is in use, the engine{'s' if many else ''} it replaces "
			f"{'are' if many else 'is'} deleted, since {'they are' if many else 'it is'} no longer needed and VisionClaw does "
			f"not leave clutter behind: {_joined(called(e) for e in old)}." + ("" if fallback else " " + noFallback("There is then", "the new one")))
	# Without a model to test it with, the one that came with VisionClaw is kept, and the question says why.
	why = "Since no model is downloaded to test it with, " if not shippedToo and shipped(others) else ""
	return " ".join(part for part in (
		availableText(found, using),
		f"It is the {KIND.capitalize()} build for Windows {found.get('arch', '')}, from llama.cpp's own page on GitHub, "
		f"github.com/{REPO}, with every DLL that comes with it; its size and SHA-256 come from GitHub, which shows that the "
		"file arrived whole, not who made it.",
		"Before VisionClaw uses it, it is checked and tested here: " + modelLine
		+ " If anything fails, the engine you have stays in use and nothing is changed.",
		deleted,
		_stays(fallback, why) if using else "",
		tuning,
		ffmpegLine,
		"Nothing about you is sent. Download and test it?") if part)


def modelLine(names, picture=False):
	"""How the new engine is tested, in a sentence, with the models that are tested. picture: one of them sees pictures,
	and is asked to describe a small one."""
	if not names:
		return ("no model is downloaded yet, so it is started only to say its version, its options and the graphics "
			"chips it sees.")
	return (f"it is started with {_joined(names)}, the model{'s' if len(names) > 1 else ''} you use, and asked one small "
		"question in the form VisionClaw asks in" + (", and to describe a small picture" if picture else "")
		+ ". That takes a minute or two.")


def newestText(using):
	return f"You have the newest build of llama.cpp's engine, {named(using)}."


def adoptedText(old, new, tested, removed=None, fallback=None):
	"""What is said once the new engine is in use: how it was tested, the older engines it replaces that were deleted,
	said from what the disk showed afterwards (removed: engineupdate.Keeper.removeChecked's gone, freed and stayed), and
	what there is to go back to (fallback: the engine that came with VisionClaw)."""
	gone, freed, stayed = removed or ((), 0, ())
	said = [f"VisionClaw now uses {named(new)}.", tested]
	if gone:
		many = len(gone) > 1
		said.append(f"The engine{'s' if many else ''} it replaces {'were' if many else 'was'} deleted, since "
			f"{'they are' if many else 'it is'} no longer needed: {_joined(called(e) for e in gone)}"
			+ (f"; that made {_megabytes(freed)} MB free." if freed > 0 else "."))
		said.append(laterText(called(e) for e in gone if e.get("later")))
	if stayed:
		many = len(stayed) > 1
		said.append(f"{_joined(called(e) for e in stayed)} could not be deleted and {'are' if many else 'is'} still there: "
			"say \"remove the old engines\" to try again.")
	if old:
		said.append(_stays(fallback) or (noFallback("There is now", "this one") if gone and not stayed else ""))
	return " ".join(part for part in said if part)


def failedText(found, reason):
	return (
		f"llama.cpp build {found['build']} did not pass VisionClaw's test, so the engine you have stays in use and "
		f"nothing was changed: {reason}. The download was taken away again, and this build is not offered again; a newer "
		"one will be.")


def backText(old, new):
	return f"VisionClaw now uses {named(new)} again, instead of {named(old)}. The models start with it the next time they are needed."


def notBackText(wanted, chosen):
	"""Said where the record of engines, read again after going back, does not choose the engine gone back to."""
	return (f"The models were switched to {named(wanted)}, but when VisionClaw's record of engines was read again it "
		f"still chooses {named(chosen)}, so that one is used again the next time NVDA starts. Nothing was put on the "
		"list of changes.")


def noBackText(using):
	return f"There is no other engine on this computer to go back to: VisionClaw uses {named(using)}, the only one here."


def removeQuestion(engines):
	"""The question before engines that are not in use are removed; where the one that came with VisionClaw is among
	them, it says that no older engine is left to go back to."""
	last = " " + noFallback("Afterwards there is", "the one in use") if any(e.get("bundled") for e in engines) else ""
	return (
		"Remove " + _joined(f"{called(e)}, {_megabytes(folderSize(e['dir']))} MB" for e in engines)
		+ f"? {'They are' if len(engines) > 1 else 'It is'} not in use; the engine VisionClaw uses stays.{last} "
		"Nothing else is touched.")


def removedText(gone, freed, stayed=()):
	"""What was removed, said from what the disk showed afterwards (engineupdate.Keeper.removeChecked), never from what
	was asked: the ones that are gone, the room that really came free (nothing is said where none did), and the ones
	that are still there."""
	said = []
	if gone:
		said.append(f"Removed {_joined(called(e) for e in gone)}" + (f", which made {_megabytes(freed)} MB free" if freed > 0 else "") + ".")
		said.append(laterText(called(e) for e in gone if e.get("later")))
	if stayed:
		many = len(stayed) > 1
		said.append(
			("" if gone else "Nothing was removed. ") + f"{_joined(called(e) for e in stayed)} could not be removed and "
			f"{'are' if many else 'is'} still there. Close any program that uses {'them' if many else 'it'}, and say it again.")
	return " ".join(part for part in said if part) or "Nothing was removed."


def nothingToRemoveText(using):
	return f"There is no old engine to remove: VisionClaw uses {called(using)}, the only engine on this computer."


def startedText(found):
	"""Said by itself after NVDA started, with the daily choice: one sentence, no window."""
	return (
		f"A newer engine for VisionClaw's models, llama.cpp build {found['build']}, is available. To get it, ask "
		"VisionClaw: update the engine.")
