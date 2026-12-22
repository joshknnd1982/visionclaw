# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Magnitude, a second engine beside llama.cpp, as plain code (docs/PLAN-magnitude.md, phases M1, H1 and
# H2). Nothing in the add-on uses this file yet: which engine runs a model is the user's choice in a combo box, and that
# part is not built. It downloads nothing and starts nothing; it says what may be downloaded, which files are kept, how
# the engine is started, what its configuration files hold, and every sentence about it.
#
# Magnitude is a local inference engine in Rust by its own makers (magnitudedev, Apache 2.0). VisionClaw takes it only
# from the owner's fork, joshknnd1982/magnitude, and only a release tagged for VisionClaw: until the fork has published
# one, there is nothing to download. What is written here was read on 2026-12-21 from version 0.3.47 (source commit
# 174521b4) and from the engine file of that release, unpacked and asked for its version on the owner's computer:
# inference/service/server/src/main.rs (the options of "serve"), installation.rs (what an installation must have),
# inference/service/contracts/src (the three configuration files), priority.rs, telemetry.rs, inference/engine/serving/
# src/chat.rs (the request), inference/docs/compatibility.md (the floors). Read them again for a newer version.
#
# No NVDA imports.

import json
import re

from . import engines
from .backend import AUTO, CPU, DEDICATED, VULKAN

NAME = "Magnitude"
REPO = "joshknnd1982/magnitude"
RELEASES_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
PAGE_URL = f"https://github.com/{REPO}/releases"
HOSTS = engines.HOSTS
# Where it is kept in VisionClaw's data, beside llama.cpp's builds: one folder for each version, its kernel cache and
# its configuration files. Never %USERPROFILE%\.magnitude, which belongs to a Magnitude the user installed himself.
FOLDER, CACHE, CONFIG, STORE = "magnitude", "cache", "config", "store"
EXE = "bin/magnitude-inference.exe"
PLANNER = "catalog/model-planner-inputs.bundle"
INSTALLATION = "installation.json"
MANIFEST = "magnitude-release.json"
# The engine's file was 188 MB for x64 and 167 MB for ARM64 on 2026-12-21; the manifest 11 KB.
MIN_BYTES, MAX_BYTES = 40 * 2 ** 20, 600 * 2 ** 20
MANIFEST_BYTES = 200000
# The one file of the engine in a release; never the CLI, the desktop app or the "acn" service.
_ASSETS = {"x64": "magnitude-icn-base-windows-x64-msvc.tar.gz", "arm64": "magnitude-icn-base-windows-arm64-msvc.tar.gz"}
_KIND = "icn-base"

# A release for VisionClaw: visionclaw-<Magnitude's version>-<the fork's number>. A test build of the fork (test-...) and
# a tag of the upstream project are never taken.
_TAG = re.compile(r"^visionclaw-(\d{1,4})\.(\d{1,4})\.(\d{1,5})-(\d{1,4})$")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,90}$")

# Fields of VisionClaw's requests that Magnitude does not know. It would take the request and leave them unused, without a
# word (chat.rs), so they are not sent, and what was left out is known.
NOT_TAKEN = ("dry_multiplier", "dry_base", "dry_allowed_length", "dry_penalty_last_n")
# Its telemetry goes out only where one of these variables names a place (telemetry.rs): none reaches the engine.
# Version 0.3.47 has no switch to stay offline. Started on 2026-12-21 with a local folder alone, it connected to
# huggingface.co for the public facts of its own helper model (lineage.rs, candidates). Its web requests follow the usual
# proxy variables, so VisionClaw points them at a port of its own that refuses every one: with that, nothing left the
# computer in any of the measured runs.
_VARIABLES = ("OTEL_", "MAGNITUDE_")
KEY_VARIABLE = "MAGNITUDE_ICN_AUTH_TOKEN"

# The floors (compatibility.md): CUDA from compute capability 8.0 on, Vulkan from 1.3 on.
CUDA_FLOOR, VULKAN_FLOOR = (8, 0), (1, 3)
CUDA, PROCESSOR = "cuda", "processor"


# --- Which file may be downloaded ---

def assetName(archWord):
	"""The engine's file for this processor ("x64", "arm64"), or "" where there is none."""
	return _ASSETS.get(archWord, "")


def versionOf(tag):
	"""A release's tag as numbers that can be compared, (0, 3, 47, 1), or None where it is no release for VisionClaw."""
	found = _TAG.match(str(tag or ""))
	return tuple(int(part) for part in found.groups()) if found else None


def _asset(release, name, least, most):
	for asset in release.get("assets") or ():
		if not isinstance(asset, dict) or asset.get("name") != name:
			continue
		size, digest = asset.get("size"), _DIGEST.match(str(asset.get("digest") or ""))
		if asset.get("browser_download_url") != f"https://github.com/{REPO}/releases/download/{release.get('tag_name')}/{name}":
			continue
		if not isinstance(size, int) or isinstance(size, bool) or not least <= size <= most or not digest:
			continue
		return {"name": name, "url": asset["browser_download_url"], "size": size, "sha256": digest.group(1)}
	return None


def newest(releases, current, archWord, failed=()):
	"""The newest release for VisionClaw that is newer than the one in use (a tag, or ""), as a dictionary: tag, version,
	name, url, size, sha256, published, arch and manifest (the file that names every file of the release); or None.
	Drafts, other tags, releases that failed VisionClaw's test here (failed: tags), and releases without both files are
	passed over. Raises ValueError where what came back is not a list of releases."""
	if not isinstance(releases, list):
		raise ValueError("What GitHub answered is not a list of releases.")
	have, best = versionOf(current) or (), None
	for release in releases:
		if not isinstance(release, dict) or release.get("draft"):
			continue
		version = versionOf(release.get("tag_name"))
		if version is None or version <= have or release["tag_name"] in failed or (best and version <= best["version"]):
			continue
		found = _asset(release, assetName(archWord), MIN_BYTES, MAX_BYTES)
		manifest = _asset(release, MANIFEST, 1, MANIFEST_BYTES)
		if found and manifest:
			best = dict(found, tag=release["tag_name"], version=version, arch=archWord, manifest=manifest,
				published=str(release.get("published_at") or "")[:10])
	return best


def confirmed(found, manifestText):
	"""Whether the release's own list of files names the engine's file with the size and the SHA-256 GitHub gives. Both
	come from the same page: that shows the file arrived whole, not who made it."""
	try:
		artifacts = json.loads(manifestText)["artifacts"]
		named = [one for one in artifacts if one.get("filename") == found["name"]]
	except (ValueError, TypeError, KeyError, AttributeError):
		return False
	return (len(named) == 1 and named[0].get("kind") == _KIND and named[0].get("bytes") == found["size"]
		and named[0].get("sha256") == found["sha256"])


def unpackPlan(members):
	"""Which files of the engine's archive are kept, by their paths in it. members is a list of (path, whether it is a
	plain file); folders are left out of it. Raises ValueError, with a sentence, for a link, a path that leads out of the
	folder, a program that is not the engine, or a file VisionClaw needs that is missing."""
	kept = []
	for name, plain in members:
		parts = str(name).split("/")
		if not plain or len(parts) > 3 or not all(_PART.match(part) and ".." not in part for part in parts):
			raise ValueError(f"the download holds {str(name)!r}, which an engine file of Magnitude does not have")
		low = str(name).lower()
		if low.endswith((".exe", ".com", ".bat", ".cmd", ".ps1", ".msi", ".scr")) and low != EXE:
			raise ValueError(f"the download holds another program, {str(name)!r}, so VisionClaw did not use it")
		kept.append(str(name))
	missing = [name for name in (EXE, PLANNER) if name not in kept]
	if not any(name.startswith("runtime/") for name in kept):
		missing.append("runtime")
	if missing:
		raise ValueError(f"the download has no {engines._joined(missing)}, which the engine needs")
	return kept


# --- How it is started ---

def parseVersion(text):
	"""What the engine says of itself with "version --json", as {"version", "build", "target", "api"}, or None."""
	try:
		said = json.loads(text)
		found = {"version": str(said["version"]), "build": str(said["native_build"]).strip(), "target": str(said["target"]),
			"api": int(said["api_version"])}
	except (ValueError, TypeError, KeyError):
		return None
	return found if found["build"] else None


def installation(build):
	"""What installation.json holds: the engine starts only beside such a file, named for its own build."""
	return {"schemaVersion": 1, "nativeBuild": build}


def modelsConfig(folders):
	"""The models it may see: VisionClaw's own folders, and nothing from Hugging Face. That alone does not keep it offline:
	it still asks huggingface.co about a model it finds in a folder (seen on 2026-12-21); environment() does."""
	return {"roots": [{"kind": "Folder", "path": path, "enabled": True} for path in folders], "added": [], "hidden": [],
		"drafters": [], "contexts": []}


def devicesConfig(ids):
	"""Which graphics chips it uses, by its own ids; without any, its own choice."""
	return {"mode": "custom", "deviceIds": list(ids)} if ids else {"mode": "automatic", "deviceIds": []}


def limitsConfig(memorySpareGb, cardSpareGb):
	"""What it must leave free, as room and never as a size for one computer: in the computer's memory for Windows, NVDA
	and the open programs, on the card for the screen (the figures of claw/fitcheck.py)."""
	return {"host": {"reserveBytes": int(memorySpareGb * 2 ** 30)}, "vram": {"reserveBytes": int(cardSpareGb * 2 ** 30)}}


def serveArgs(port, store, cache, installationPath, models, devices, limits):
	"""The engine's arguments, after its program: on this computer alone, ended with VisionClaw, its files where VisionClaw
	keeps them, and its models unloaded by VisionClaw only. Its private key goes into its environment, never here, where
	other programs could read it."""
	return ["serve", "--bind", f"127.0.0.1:{int(port)}", "--instance-id", "visionclaw", "--exit-on-stdin-eof",
		"--model-store", store, "--cache-root", cache, "--installation", installationPath,
		"--local-models-config", models, "--devices-config", devices, "--memory-limits-config", limits,
		"--model-idle-timeout-minutes", "never"]


def environment(inherited, key, refusingPort):
	"""The engine's environment: what it inherits, without any variable that could send its telemetry somewhere or
	change how it works, its private key, and its web requests sent to refusingPort, a port of VisionClaw's own on this
	computer that refuses every one. It is never started without that port."""
	if not 0 < int(refusingPort) < 65536:
		raise ValueError("Magnitude is not started without the port that refuses its web requests")
	kept = {name: value for name, value in inherited.items()
		if not name.upper().startswith(_VARIABLES) and not name.upper().endswith("_PROXY")}
	kept.update({name: f"http://127.0.0.1:{int(refusingPort)}" for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")})
	kept["NO_PROXY"] = "127.0.0.1,localhost"
	kept[KEY_VARIABLE] = key
	return kept


def request(body, model):
	"""A request of VisionClaw's as Magnitude takes it: with the model's name, without what it would leave unused."""
	return dict({name: value for name, value in body.items() if name not in NOT_TAKEN}, model=model)


# --- Where it runs on this computer (H1, H2) ---

def _below(fact, floor):
	"""Whether a fact is known and below a floor. A fact that could not be read holds nothing back."""
	return fact is not None and tuple(fact) < floor


def ways(choice, chips):
	"""The ways to run a model on this computer, best first; the processor is always the last. chips: a dictionary for each
	graphics chip with name, dedicated, totalMb, nvidia, and, where they could be read, cuda (its compute capability) and
	vulkan (its version), each as (8, 9) and (1, 3). The user's graphics setting decides as it does for llama.cpp
	(claw/backend.py, plan): the dedicated card first, CUDA before Vulkan; with the Vulkan setting the built-in chip
	first, and never CUDA; with the processor setting, the processor alone."""
	found = []
	own = sorted((c for c in chips if c.get("dedicated")), key=lambda c: -(c.get("totalMb") or 0))[:1]
	builtIn = [c for c in chips if not c.get("dedicated")][:1]
	if choice in (AUTO, DEDICATED):
		found += [(CUDA, c) for c in own if c.get("nvidia") and not _below(c.get("cuda"), CUDA_FLOOR)]
		order = own + builtIn
	elif choice == VULKAN:
		order = builtIn + own
	elif choice == CPU:
		order = []
	else:
		raise ValueError(f"no such graphics setting: {choice!r}")
	found += [(VULKAN, c) for c in order if not _below(c.get("vulkan"), VULKAN_FLOOR)]
	return [{"path": path, "chip": chip["name"]} for path, chip in found] + [{"path": PROCESSOR, "chip": ""}]


def wayKey(way, driver=""):
	"""What a way that failed is remembered by: the path, the chip and its driver, so that a new driver is tried again."""
	return "|".join((way["path"], way["chip"], driver if way["chip"] else ""))


def lackText(chips):
	"""What this computer's graphics chips lack for Magnitude, a sentence for each chip it cannot use at all; "" where
	nothing is known to be missing."""
	said = []
	for chip in chips:
		if not _below(chip.get("vulkan"), VULKAN_FLOOR) or (chip.get("nvidia") and not _below(chip.get("cuda"), CUDA_FLOOR)
				and chip.get("cuda") is not None):
			continue
		have = ".".join(str(n) for n in chip["vulkan"])
		said.append(f"Magnitude cannot use the graphics chip {chip['name']}: it needs Vulkan 1.3, and this one has Vulkan {have}. "
			"A newer driver may bring it.")
	return " ".join(said)


# --- What the user is told ---

def _reads(tag):
	version = versionOf(tag)
	return f"{NAME} {'.'.join(str(n) for n in version[:3])}, build {version[3]} for VisionClaw" if version else NAME


def noneText():
	return ("There is nothing to download yet: no release of the Magnitude engine for VisionClaw has been published. "
		"The models go on running in llama.cpp.")


def question(found, nvidia):
	"""The question before Magnitude is downloaded, whole. nvidia: this computer has an NVIDIA card."""
	day = engines._day(found.get("published"))
	return " ".join(part for part in (
		f"{_reads(found['tag'])}" + (f", published on {day}," if day else "") + " is a second engine for VisionClaw's models, "
		f"beside llama.cpp. It is a download of {engines._megabytes(found['size'])} MB, for Windows {found['arch']}, from "
		f"VisionClaw's own copy of the project on GitHub, github.com/{REPO}.",
		"Magnitude is free software under the Apache License 2.0; its makers say they have no Windows computer to test it on.",
		"The download also holds NVIDIA's runtime compiler, under NVIDIA's own licence, for NVIDIA cards" + ("." if nvidia else
			"; this computer has none, and it is not used here."),
		"Its size and SHA-256 come from GitHub, which shows that the file arrived whole, not who made it.",
		"Before a model runs in it, it is tested here with your own model. llama.cpp stays on this computer, and the models "
		"Magnitude cannot run stay in it.",
		"Nothing about you is sent. Download and test it?") if part)


def staysText(names):
	"""The chosen models that still run in llama.cpp when Magnitude is chosen, in one sentence; "" where there are none."""
	names = list(dict.fromkeys(names))
	if not names:
		return ""
	return (f"{engines._joined(names)} still run{'' if len(names) > 1 else 's'} in llama.cpp, because Magnitude cannot run "
		f"{'these kinds' if len(names) > 1 else 'this kind'} of model.")


def tuningText():
	"""Said with the first status update of a model's first load."""
	return ("The Magnitude engine is tuning itself to this computer for this model. This happens once for each model, and can "
		"take several minutes.")


def notStartedText(model):
	"""The question where Magnitude could not start a model; the setting is not changed by it."""
	return f"Magnitude could not start {model}. Run it in llama.cpp this time?"
