# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Magnitude, a second engine, as plain code (claw/magnitude.py): which one file of which release may be downloaded, which
files of it are kept, how it is started and with which environment, its configuration files, what of a request it is
sent, which way it runs on made-up computers, and the sentences. Plain Python; nothing goes online and nothing is run.

  python tests/test_magnitude.py
"""
import json

import harness  # noqa: F401
from visionClaw import engine
from visionClaw.claw import magnitude


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def refused(call, *args):
	try:
		call(*args)
	except ValueError as e:
		return str(e)
	return ""


# --- The one source, and the one file ---

check(magnitude.REPO == "joshknnd1982/magnitude", "only the owner's fork is a source of the engine")
check(magnitude.RELEASES_URL == "https://api.github.com/repos/joshknnd1982/magnitude/releases?per_page=30", magnitude.RELEASES_URL)
check(magnitude.HOSTS == ("api.github.com", "github.com", "release-assets.githubusercontent.com",
	"objects.githubusercontent.com"), magnitude.HOSTS)
X64, ARM = "magnitude-icn-base-windows-x64-msvc.tar.gz", "magnitude-icn-base-windows-arm64-msvc.tar.gz"
check(magnitude.assetName("x64") == X64 and magnitude.assetName("arm64") == ARM and magnitude.assetName("") == "", "names")
SHA, SHA2 = "62e0acf2" * 8, "17474cc4" * 8


def release(tag, names=(X64, magnitude.MANIFEST), repo=magnitude.REPO, **more):
	sizes = {magnitude.MANIFEST: 10716}
	return dict({"tag_name": tag, "draft": False, "published_at": "2026-12-21T07:18:45Z", "assets": [
		{"name": name, "size": sizes.get(name, 188457681), "digest": "sha256:" + (SHA2 if name == magnitude.MANIFEST else SHA),
			"browser_download_url": f"https://github.com/{repo}/releases/download/{tag}/{name}"} for name in names]}, **more)


GOOD = release("visionclaw-0.3.47-1")
found = magnitude.newest([GOOD], "", "x64")
check(found["tag"] == "visionclaw-0.3.47-1" and found["name"] == X64 and found["sha256"] == SHA and found["manifest"]["size"] == 10716, found)
# Versions are compared as numbers, the fork's own number last.
many = [release(f"visionclaw-0.3.{n}") for n in ("9-1", "47-2", "47-10", "46-11")]
check(magnitude.newest(many, "", "x64")["tag"] == "visionclaw-0.3.47-10", "the newest by its numbers")
check(magnitude.newest(many, "visionclaw-0.3.47-10", "x64") is None, "nothing newer")
check(magnitude.newest(many, "", "x64", ("visionclaw-0.3.47-10",))["tag"] == "visionclaw-0.3.47-2", "one that failed is passed over")
# Never the CLI, the desktop app, the service, another repository, another tag, a test build, a draft, another processor.
for other in (
		release("visionclaw-0.3.47-1", ("magnitude-cli-only-windows-x64-msvc.tar.gz", magnitude.MANIFEST)),
		release("visionclaw-0.3.47-1", ("magnitude-desktop-windows-x64-0.3.47.exe", magnitude.MANIFEST)),
		release("visionclaw-0.3.47-1", ("magnitude-acn-windows-x64-msvc.tar.gz", magnitude.MANIFEST)),
		release("visionclaw-0.3.47-1", repo="magnitudedev/magnitude"), release("visionclaw-0.3.47-1", (X64,)),
		release("@magnitudedev/cli@0.3.47"), release("test-2026-12-21a"), release("v0.3.47"),
		release("visionclaw-0.3.47-1", (ARM, magnitude.MANIFEST)), release("visionclaw-0.3.47-1", draft=True)):
	check(magnitude.newest([other], "", "x64") is None, f"taken wrongly: {other}")
for key, value in (("size", 5), ("size", True), ("size", None), ("digest", None), ("digest", "sha256:12"),
		("browser_download_url", "http://github.com/" + X64)):
	bad = release("visionclaw-0.3.47-1")
	bad["assets"][0][key] = value
	check(magnitude.newest([bad], "", "x64") is None, f"{key} = {value} was taken")
check(magnitude.newest([None, 3, {}], "", "x64") is None and magnitude.newest([GOOD], "", "") is None, "nothing usable")
check(refused(magnitude.newest, {"message": "API rate limit exceeded"}, "", "x64"), "no list is said")

# The release's own list of files must say the same.
LISTED = {"schemaVersion": 2, "artifacts": [{"id": "icn-base-windows-x64-msvc", "kind": "icn-base", "filename": X64,
	"bytes": 188457681, "sha256": SHA}]}
check(magnitude.confirmed(found, json.dumps(LISTED)), "the two agree")
for change in ({"bytes": 1}, {"sha256": SHA2}, {"kind": "cli"}, {"filename": ARM}):
	other = {"artifacts": [dict(LISTED["artifacts"][0], **change)]}
	check(not magnitude.confirmed(found, json.dumps(other)), f"{change} was taken")
check(not magnitude.confirmed(found, "no json") and not magnitude.confirmed(found, "[]") and not magnitude.confirmed(found, "{}"), "junk")
check(not magnitude.confirmed(found, json.dumps({"artifacts": LISTED["artifacts"] * 2})), "a file named twice")

# --- What is kept of it: the archive as it was listed on 2026-12-21 ---

FILES = ["bin/magnitude-inference.exe", "bin/msvcp140.dll", "bin/vcruntime140_1.dll", "bin/vcruntime140.dll",
	"catalog/model-planner-inputs.bundle", "runtime/nvrtc-builtins64_129.dll", "runtime/NVRTC-LICENSE.txt",
	"runtime/nvrtc64_120_0.dll"]
check(magnitude.unpackPlan([(name, True) for name in FILES]) == FILES, "everything is kept, NVIDIA's licence with it")
for name, plain in (("../evil.dll", True), ("/bin/x.dll", True), ("C:/x.dll", True), ("bin\\x.dll", True), ("bin/x.dll", False),
		("bin/other.exe", True), ("bin/run.CMD", True), ("a/b/c/d.dll", True), ("bin/..", True), ("", True)):
	check(refused(magnitude.unpackPlan, [(one, True) for one in FILES] + [(name, plain)]), f"{name!r} was taken")
for gone in (FILES[0], FILES[4]):
	check(gone in refused(magnitude.unpackPlan, [(one, True) for one in FILES if one != gone]), f"without {gone}")
check("runtime" in refused(magnitude.unpackPlan, [(one, True) for one in FILES if not one.startswith("runtime")]), "no runtime")

# --- How it is started ---

SAID = ('{"version":"0.1.0","api_version":2,"native_build":"0.1.0+src.73ab626f17857c0cb9f56e5c","capabilities":["hardware"],'
	'"target":"x86_64-pc-windows-msvc","profile":"release"}')
version = magnitude.parseVersion(SAID)
check(version == {"version": "0.1.0", "build": "0.1.0+src.73ab626f17857c0cb9f56e5c", "target": "x86_64-pc-windows-msvc", "api": 2}, version)
check(magnitude.parseVersion("") is None and magnitude.parseVersion("[]") is None and magnitude.parseVersion(
	SAID.replace("0.1.0+src.73ab626f17857c0cb9f56e5c", " ")) is None, "no version")
check(magnitude.installation("b") == {"schemaVersion": 1, "nativeBuild": "b"}, "installation.json")
config = magnitude.modelsConfig([r"C:\Users\Zoë Ünal\models"])
check(config["roots"] == [{"kind": "Folder", "path": r"C:\Users\Zoë Ünal\models", "enabled": True}] and config["added"] == [],
	"only VisionClaw's folder, nothing from Hugging Face")
check(magnitude.devicesConfig([]) == {"mode": "automatic", "deviceIds": []}, "its own choice")
check(magnitude.devicesConfig(["cuda:0"]) == {"mode": "custom", "deviceIds": ["cuda:0"]}, "a chosen chip")
check(magnitude.limitsConfig(3, 1) == {"host": {"reserveBytes": 3 * 2 ** 30}, "vram": {"reserveBytes": 2 ** 30}}, "room left")
args = magnitude.serveArgs(5151, "S", "K", "I", "M", "D", "L")
check(args[:3] == ["serve", "--bind", "127.0.0.1:5151"] and "--exit-on-stdin-eof" in args, args)
check(args[args.index("--model-idle-timeout-minutes") + 1] == "never" and "--auth-token" not in args, "the key is in no argument")
env = magnitude.environment({"PATH": "p", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://x", "Otel_x": "1", "MAGNITUDE_OTEL": "1",
	"MAGNITUDE_HOME": "h", "LOTEL_": "stays", "https_proxy": "http://elsewhere", "NO_PROXY": "*"}, "secret", 4242)
DEAD = "http://127.0.0.1:4242"
check(env == {"PATH": "p", "LOTEL_": "stays", "MAGNITUDE_ICN_AUTH_TOKEN": "secret", "HTTP_PROXY": DEAD, "HTTPS_PROXY": DEAD,
	"ALL_PROXY": DEAD, "NO_PROXY": "127.0.0.1,localhost"}, env)
check(refused(magnitude.environment, {}, "secret", 0), "never started without the port that refuses its web requests")

# What it is sent: everything VisionClaw's engine sends but the setting against repeating, all of it.
check(set(magnitude.NOT_TAKEN) == set(engine.ANTI_LOOP), "engine.ANTI_LOOP changed: read chat.rs again")
body = dict(engine.ANTI_LOOP, messages=[], temperature=0, thinking_budget_tokens=0)
check(magnitude.request(body, "m") == {"messages": [], "temperature": 0, "thinking_budget_tokens": 0, "model": "m"}, "the request")
check("dry_base" in body and "model" not in body, "the caller's own request is left as it was")

# --- Which way it runs, on computers written down before the code was tried ---

RTX40 = {"name": "RTX 4070", "dedicated": True, "nvidia": True, "totalMb": 12000, "cuda": (8, 9), "vulkan": (1, 4)}
GTX = {"name": "GTX 1060", "dedicated": True, "nvidia": True, "totalMb": 6000, "cuda": (6, 1), "vulkan": (1, 3)}
RX = {"name": "RX 7600", "dedicated": True, "nvidia": False, "totalMb": 8000, "vulkan": (1, 3)}
ARC = {"name": "Arc A750", "dedicated": True, "nvidia": False, "totalMb": 8000, "vulkan": (1, 3)}
IRIS = {"name": "Iris Xe", "dedicated": False, "nvidia": False, "totalMb": 0, "vulkan": (1, 3)}
RADEON = {"name": "Radeon 780M", "dedicated": False, "nvidia": False, "totalMb": 0, "vulkan": (1, 3)}
OLD = {"name": "HD 4000", "dedicated": False, "nvidia": False, "totalMb": 0, "vulkan": (1, 0)}
UNREAD = {"name": "Some card", "dedicated": True, "nvidia": True, "totalMb": 8000, "cuda": None, "vulkan": None}
ADRENO = {"name": "Adreno X1", "dedicated": False, "nvidia": False, "totalMb": 0, "vulkan": (1, 3)}
for what, choice, chips, wanted in (
		("a desktop with an RTX 40 card", "auto", [RTX40], "cuda RTX 4070, vulkan RTX 4070, processor"),
		("an older GTX card, which only Vulkan reaches", "auto", [GTX], "vulkan GTX 1060, processor"),
		("an AMD card", "auto", [RX], "vulkan RX 7600, processor"),
		("an Intel Arc card", "dedicated", [ARC], "vulkan Arc A750, processor"),
		("a laptop with a built-in chip only", "auto", [IRIS], "vulkan Iris Xe, processor"),
		("a laptop with both", "auto", [RADEON, RTX40], "cuda RTX 4070, vulkan RTX 4070, vulkan Radeon 780M, processor"),
		("the same with the Vulkan setting", "vulkan", [RADEON, RTX40], "vulkan Radeon 780M, vulkan RTX 4070, processor"),
		("the same with the processor setting", "cpu", [RADEON, RTX40], "processor"),
		("two cards: the larger", "auto", [GTX, RTX40], "cuda RTX 4070, vulkan RTX 4070, processor"),
		("Windows on ARM", "auto", [ADRENO], "vulkan Adreno X1, processor"),
		("a chip below the floor", "auto", [OLD], "processor"),
		("no chip at all", "auto", [], "processor"),
		("facts that could not be read hide nothing", "auto", [UNREAD], "cuda Some card, vulkan Some card, processor")):
	got = ", ".join(" ".join(filter(None, (way["path"], way["chip"]))) for way in magnitude.ways(choice, chips))
	check(got == wanted, f"{what}: {got}, not {wanted}")
check(refused(magnitude.ways, "metal", []), "an unknown setting is a fault")
first = magnitude.ways("auto", [RTX40])[0]
check(magnitude.wayKey(first, "572.97") != magnitude.wayKey(first, "580.1"), "a new driver is tried again")
check("Vulkan 1.3" in magnitude.lackText([OLD]) and "Vulkan 1.0" in magnitude.lackText([OLD, RTX40]), "what is missing is said")
check(magnitude.lackText([RTX40, GTX, UNREAD, IRIS]) == "", "nothing is known to be missing")

# --- The sentences ---

asked = magnitude.question(found, True)
for words in ("Magnitude 0.3.47, build 1 for VisionClaw", "21 December 2026", "180 MB", "github.com/joshknnd1982/magnitude",
		"Apache License 2.0", "no Windows computer", "NVIDIA's own licence", "not who made it", "llama.cpp stays", "?"):
	check(words in asked, f"the question does not say {words!r}: {asked}")
check("this computer has none" in magnitude.question(found, False) and "this computer has none" not in asked, "NVIDIA or not")
check(magnitude.staysText([]) == "" and magnitude.staysText(["Qwen3 14B"]).startswith("Qwen3 14B still runs in llama.cpp"), "one")
check(magnitude.staysText(["A", "B", "A"]).startswith("A and B still run in llama.cpp"), magnitude.staysText(["A", "B", "A"]))
for text in (asked, magnitude.noneText(), magnitude.tuningText(), magnitude.notStartedText("Qwen4 35B A3B"), magnitude.staysText(["A"])):
	check(not any(word in text.lower() for word in ("both models", "the two models", "vision model", "coder model", "*", "`")), text)

print("OK")
