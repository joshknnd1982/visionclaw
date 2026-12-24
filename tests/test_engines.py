# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine the models run in and FFmpeg for it, as plain code (claw/engines.py, claw/ffmpeg.py): what an engine says
of itself, which options VisionClaw needs, which files of a download are kept, which release may be downloaded, which
engine is used and which one is gone back to, what a newer engine knows, what the user's words ask, the sentences, and
the fixed sources. No known request and no request of any evaluation set is taken. Plain Python; nothing goes online
and nothing is run.

  python tests/test_engines.py
"""
import glob
import json
import os
import re
import tempfile

import harness  # noqa: F401
from visionClaw.claw import catalog, changes, engines, ffmpeg, offers, planner, tune

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = harness.PLUGIN_DIR


def check(condition, message):
	if not condition:
		raise AssertionError(message)


# --- What an engine says of itself (read from builds 11435 and 12651 on 2026-11-23) ---

old = engines.parseVersion("version: 0.6.0-dev (build 11435, commit 43fe9c642)\nbuilt with Clang 20.1.8 for Windows x86_64\n")
check(old == {"version": "0.6.0-dev", "build": 11435, "commit": "43fe9c642", "compiler": "Clang 20.1.8 for Windows x86_64"}, old)
new = engines.parseVersion("version: 1.0.0-dev (build 12651, commit f5e6915c2)\nbuilt with Clang 22.1.8 for Windows x86_64")
check(new["build"] == 12651 and new["commit"] == "f5e6915c2", new)
check(engines.parseVersion("") is None and engines.parseVersion("llama-server, a server") is None, "no version, nothing")

HELP = """----- common params -----

-h,    --help, --usage                  print usage and exit
--version                               show version and build info
-c,    --ctx-size N                     size of the prompt context (default: 4096, 0 = loaded from model)
-t,    --threads N                      number of CPU threads to use during generation (default: -1)
-tb,   --threads-batch N                number of threads to use during batch and prompt processing (default:
-b,    --batch-size N                   logical maximum batch size (default: 2048)
-ub,   --ubatch-size N                  physical maximum batch size (default: 512)
-np,   --parallel N                     number of server slots (default: -1, -1 = auto)
-fit,  --fit [on|off]                   whether to adjust unset arguments to fit in device memory ('on' or
-ngl,  --gpu-layers, --n-gpu-layers N   max. number of layers to store in VRAM, either an exact number,
-dev,  --device <dev1,dev2,..>          comma-separated list of devices to use for offloading (none = don't
--list-devices                          print list of available devices and exit
-m,    --model FNAME                    model path to load
--host HOST                             ip address to listen, or bind to an UNIX socket if the address ends
--port PORT                             port to listen (default: 8080)
--no-webui                              Disable the Web UI (default: enabled)
-mm,   --mmproj FILE                    path to a multimodal projector file. see tools/mtmd/README.md
--mmproj-offload, --no-mmproj-offload   whether to enable GPU offloading for multimodal projector (default:
--video-ffmpeg-dir DIR                  path to the directory containing ffmpeg and ffprobe (default: search
                                        in PATH)
-mmdev, --mmproj-device DEVICE          device to use for multimodal projector (none = don't offload, default:
                                        use --list-devices to see a list of available devices
"""
flags = engines.flagsIn(HELP)
check(engines.missingFlags(HELP) == [], engines.missingFlags(HELP))
check(engines.VIDEO_FLAG in flags and "--parallel" in flags and "-mmdev" in flags, flags)
# An option a description only mentions is no option of its own.
check("--list-devices" in engines.flagsIn("--list-devices   print list") and not engines.flagsIn(
	"                                        use --list-devices to see a list"), "a mention is no option")
check(engines.missingFlags(HELP.replace("--fit [on|off]", "--fitx [on|off]").replace("-fit, ", "")) == ["--fit"], "a lost option is said")

# Every option VisionClaw starts the engine with is in FLAGS: a build that does not know one is never used.
used = set()
for name in ("engine.py", os.path.join("claw", "backend.py"), "voiceinput.py"):
	with open(os.path.join(PLUGIN, name), encoding="utf-8") as f:
		used |= set(re.findall(r'"(--?[a-z][a-z0-9-]*)"', f.read()))
used -= {"-"}
# The one that is given only where the tuning read it in that very build's help and found it faster (claw/tune.py, enginetune.py).
used -= {tune.FLASH}
check(used <= set(engines.FLAGS), f"options used but not in engines.FLAGS: {sorted(used - set(engines.FLAGS))}")

check(engines.arch("AMD64") == "x64" and engines.arch("ARM64") == "arm64" and engines.arch("x86") == "", "processors")

# --- The files of a download (the list of llama-b12651-bin-win-vulkan-x64.zip, read on 2026-11-23) ---

NAMES = """ggml-vulkan.dll ggml-cpu-skylakex.dll ggml-cpu-piledriver.dll llama-batched-bench.exe ggml-base.dll llama.exe
llama-bench-impl.dll ggml-rpc-server.exe llama-bench.exe llama-batched-bench-impl.dll llama-mtmd-debug.exe
llama-qwen2vl-cli.exe llama-tokenize.exe ggml-cpu-alderlake.dll llama-imatrix.exe llama-mtmd-cli.exe libomp.dll
ggml-cpu-haswell.dll llama-common.dll llama-completion.exe llama-quantize.exe llama-gemma3-cli.exe llama-completion-impl.dll
ggml-cpu-ivybridge.dll ggml-cpu-cooperlake.dll LICENSE-LLVM-OpenMP ggml-cpu-zen4.dll ggml-cpu-sse42.dll mtmd.dll
llama-results.exe ggml-cpu-cannonlake.dll ggml-cpu-cascadelake.dll llama-connect.exe llama-perplexity.exe
llama-server-impl.dll llama-llava-cli.exe llama-quantize-impl.dll ggml-cpu-x64.dll ggml-rpc.dll llama-perplexity-impl.dll
llama-gguf-split.exe ggml-cpu-sapphirerapids.dll ggml.dll llama-minicpmv-cli.exe ggml-cpu-icelake.dll
ggml-cpu-sandybridge.dll llama-cli.exe llama-tts.exe llama-fit-params-impl.dll llama-server.exe llama-fit-params.exe
llama-cli-impl.dll llama.dll""".split()
check(len(NAMES) == 53, len(NAMES))
kept, leftOut = engines.unpackPlan(NAMES)
disk = {d for _n, d in kept}
check(len(kept) == 32 and len(leftOut) == 21, (len(kept), len(leftOut)))
check(engines.EXE in disk and "llama-server.exe" not in disk, "the server is kept as vcengine.exe")
check(all(n.endswith(".dll") or n.startswith("LICENSE") or n == engines.EXE for n in disk), disk)
check(all(n.endswith(".exe") for n in leftOut) and "llama-tts.exe" in leftOut, leftOut)
# Every DLL of the release is kept, the ones that decode pictures and sound among them.
check({n for n in NAMES if n.endswith(".dll")} <= disk and "mtmd.dll" in disk, "every DLL is kept")
for bad, word in ((NAMES + ["bin/evil.dll"], "folders"), (NAMES + ["..\\x.dll"], "folders"), ([n for n in NAMES if n != "ggml-vulkan.dll"], "ggml-vulkan.dll"),
		([n for n in NAMES if n != "llama-server.exe"], "llama-server.exe")):
	try:
		engines.unpackPlan(bad)
	except ValueError as e:
		check(word in str(e) or "at the top" in str(e), f"{word}: {e}")
	else:
		raise AssertionError(f"{word}: a bad download was accepted")

# --- Which release may be downloaded ---


def asset(build, name=None, url=None, size=38939211, digest="sha256:" + "a" * 64):
	name = name or engines.assetName(build, "x64")
	return {"name": name, "size": size, "digest": digest,
		"browser_download_url": url or f"https://github.com/{engines.REPO}/releases/download/b{build}/{name}"}


def release(build, assets=None, draft=False, tag=None):
	return {"tag_name": tag or f"b{build}", "draft": draft, "prerelease": True, "published_at": "2026-11-23T08:52:50Z",
		"assets": assets if assets is not None else [asset(build), asset(build, engines.assetName(build, "arm64"))]}


found = engines.newest([release(12651), release(12650), release(12649)], 11435, "x64")
check(found["build"] == 12651 and found["name"] == "llama-b12651-bin-win-vulkan-x64.zip" and found["sha256"] == "a" * 64, found)
check(found["published"] == "2026-11-23" and found["arch"] == "x64", found)
check(engines.newest([release(12651)], 11435, "arm64")["name"].endswith("vulkan-arm64.zip"), "arm64")
check(engines.newest([release(12651)], 12651, "x64") is None, "not newer")
check(engines.newest([release(12651), release(12650)], 11435, "x64", failed=["12651"])["build"] == 12650, "a failed build is passed over")
check(engines.newest([release(12651, draft=True)], 11435, "x64") is None, "a draft")
check(engines.newest([release(12651, tag="latest")], 11435, "x64") is None, "a tag that is no build")
check(engines.newest([release(12651, [asset(12651, url="https://example.com/x.zip")])], 11435, "x64") is None, "another address")
check(engines.newest([release(12651, [asset(12651, digest="")])], 11435, "x64") is None, "no SHA-256")
check(engines.newest([release(12651, [asset(12651, size=1000)])], 11435, "x64") is None, "far too small")
check(engines.newest([release(12651, [asset(12650)])], 11435, "x64") is None, "named for another build")
check(engines.newest([release(12651, [asset(12651, engines.assetName(12651, "x64").replace("vulkan", "cuda-12.4"))])], 0, "x64") is None, "only the Vulkan build")
try:
	engines.newest({"message": "rate limited"}, 0, "x64")
except ValueError:
	pass
else:
	raise AssertionError("an answer that is no list")

# --- Which engine is used ---

with tempfile.TemporaryDirectory() as work:
	bundled = os.path.join(work, "addon-engine")
	data = os.path.join(work, "data")
	os.makedirs(bundled)
	open(os.path.join(bundled, engines.EXE), "wb").write(b"exe")
	check([e["build"] for e in engines.installed(bundled, data)] == [0], "the bundled one counts as build 0 without engine.json")
	with open(os.path.join(bundled, engines.INFO), "w", encoding="utf-8") as f:
		json.dump({"build": 11435, "flags": ["--video-ffmpeg-dir"]}, f)

	def made(build, files=None, info=True):
		folder = os.path.join(data, engines.FOLDER, f"b{build}")
		os.makedirs(folder, exist_ok=True)
		open(os.path.join(folder, engines.EXE), "wb").write(b"exe")
		open(os.path.join(folder, "llama.dll"), "wb").write(b"12345")
		if info:
			with open(os.path.join(folder, engines.INFO), "w", encoding="utf-8") as f:
				json.dump({"build": build, "files": files or {"llama.dll": {"size": 5}}, "flags": []}, f)
		return folder

	made(12600)
	made(12651)
	made(12700, files={"llama.dll": {"size": 6}})  # not whole: a file has another size
	made(12800, info=False)  # no engine.json
	everything = engines.installed(bundled, data)
	check([e["build"] for e in everything] == [12651, 12600, 11435], [e["build"] for e in everything])
	using = engines.choose(everything)
	check(using["build"] == 12651 and engines.key(using) == "b12651", using)
	check(engines.choose(everything, "b12600")["build"] == 12600, "pinned")
	check(engines.choose(everything, engines.BUNDLED)["bundled"], "the bundled one pinned")
	check(engines.choose(everything, "b99999")["build"] == 12651, "a pin that is gone counts for nothing")
	check(engines.before(everything, using)["build"] == 12600, "the one before")
	check(engines.before(everything, everything[-1]) is None, "nothing before the oldest")
	# Every engine that is not in use is spare (the owner, 2026-11-24: an old engine is no longer needed; and of the one that
	# came with VisionClaw, "Yes, delete it too").
	check([e["build"] for e in engines.spare(everything, using)] == [12600, 11435], "every engine not in use is spare")
	made(12500)
	everything = engines.installed(bundled, data)
	check([e["build"] for e in engines.spare(everything, engines.choose(everything))] == [12600, 12500, 11435], "every old one is spare")
	check([e["build"] for e in engines.spare(everything, everything[-1])] == [12651, 12600, 12500], "gone back to the bundled one")
	# What a new build replaces: every engine but that build, the one that came with VisionClaw too, unless the new build
	# could not be tested with a model.
	check([e["build"] for e in engines.replaced(everything, 12900)] == [12651, 12600, 12500, 11435], "a newer build replaces them all")
	check([e["build"] for e in engines.replaced(everything, 12651)] == [12600, 12500, 11435], "the new build itself stays")
	check([e["build"] for e in engines.replaced(everything, 12900, shippedToo=False)] == [12651, 12600, 12500], "untested with a model")
	check(engines.shipped(everything)["bundled"] and engines.shipped(everything[:-1]) is None, "the engine that came with VisionClaw")
	check(engines.called(everything[-1]) == "llama.cpp build 11435 that came with VisionClaw" and engines.called(using) == "llama.cpp build 12651", "said apart")
	check(engines.extraArgs(everything[-1], "C:\\ff") == [engines.VIDEO_FLAG, "C:\\ff"], "FFmpeg for an engine that knows the option")
	check(engines.extraArgs(using, "C:\\ff") == [] and engines.extraArgs(everything[-1], "") == [], "only where both are there")
	text = engines.infoText(using, everything, ffmpeg.infoLine(None), "x64")
	check("llama.cpp build 12651" in text and "switch back to the older engine" in text and "update the engine" in text, text)
	check("get FFmpeg for video" in text and "MIT" in text, text)

# --- What a newer engine knows ---

dll = b"\x00llama\x00qwen2moe\x00qwen35moe\x00qwen4moe\x00"
check(engines.knows(dll, "qwen4moe") and not engines.knows(dll, "qwen4") and not engines.knows(dll, "qwen9moe"), "an architecture's name")
check(not engines.knows(dll, "") and not engines.knows(dll, "qwen4moe\x00x"), "nothing odd")
saved = catalog.engineKnows
try:
	catalog.engineKnows = None
	check(catalog.knownArchitecture("qwen35moe") and not catalog.knownArchitecture("qwen4moe"), "the list alone")
	catalog.engineKnows = lambda name: engines.knows(dll, name)
	check(catalog.knownArchitecture("qwen4moe"), "a newer engine knows more")
	catalog.engineKnows = lambda name: 1 / 0
	check(not catalog.knownArchitecture("qwen4moe") and catalog.knownArchitecture("qwen3moe"), "a fault knows nothing new")
finally:
	catalog.engineKnows = saved
check(changes.kindOf({"setting": changes.ENGINE + "llama.cpp"}) == changes.ENGINE, "an engine change has its own kind")

# --- FFmpeg (FFmpeg-Builds, read on 2026-11-23) ---


def ffAsset(name, tag="autobuild-2026-11-23-12-43", size=77746499, digest="sha256:" + "b" * 64, url=None):
	return {"name": name, "size": size, "digest": digest,
		"browser_download_url": url or f"https://github.com/{ffmpeg.REPO}/releases/download/{tag}/{name}"}


dated = {"tag_name": "autobuild-2026-11-23-12-43", "draft": False, "published_at": "2026-11-23T12:44:41Z", "assets": [
	ffAsset("ffmpeg-N-129241-g05c674c913-win64-lgpl-shared.zip"),
	ffAsset("ffmpeg-n8.1.3-39-g660b5aa7db-win64-lgpl-shared-8.1.zip"),
	ffAsset("ffmpeg-n9.0.2-62-gac1c6e003f-win64-gpl-shared-9.0.zip"),
	ffAsset("ffmpeg-n9.0.2-62-gac1c6e003f-win64-lgpl-shared-9.0.zip"),
	ffAsset("ffmpeg-n9.0.2-62-gac1c6e003f-winarm64-lgpl-shared-9.0.zip", size=54804169),
	ffAsset("ffmpeg-n9.0.2-62-gac1c6e003f-linux64-lgpl-shared-9.0.tar.xz")]}
latest = {"tag_name": "latest", "draft": False, "published_at": "2026-11-23T13:07:10Z", "assets": [
	ffAsset("ffmpeg-n9.0-latest-win64-lgpl-shared-9.0.zip", tag="latest")]}
got = ffmpeg.newest([latest, dated], "", "x64")
check(got["name"] == "ffmpeg-n9.0.2-62-gac1c6e003f-win64-lgpl-shared-9.0.zip" and got["branch"] == "9.0", got)
check(got["version"] == "9.0.2-62-gac1c6e003f" and got["tag"] == "autobuild-2026-11-23-12-43", got)
check(ffmpeg.newest([dated], "", "arm64")["name"].startswith("ffmpeg-n9.0.2-62-gac1c6e003f-winarm64"), "arm64")
check(ffmpeg.newest([dated], "9.0.2-62-gac1c6e003f", "x64") is None, "not newer")
check(ffmpeg.newest([dated], "9.0.2-10-gaaaaaaa", "x64")["version"] == "9.0.2-62-gac1c6e003f", "more commits on the branch is newer")
check(ffmpeg.newest([latest], "", "x64") is None, "never the release whose files change")
check(ffmpeg.newest([dict(dated, assets=[ffAsset("ffmpeg-N-129241-g05c674c913-win64-lgpl-shared.zip")])], "", "x64") is None, "never master")
check(ffmpeg.newest([dated], "", "x86") is None, "no build for the processor")
check(ffmpeg.versionKey("9.0.2-62-gac1c6e003f") == (9, 0, 2, 62) and ffmpeg.versionKey("9.1-3-gabcdef1") == (9, 1, 0, 3), "versions")
root = "ffmpeg-n9.0.2-62-gac1c6e003f-win64-lgpl-shared-9.0/"
ffNames = [root, root + "LICENSE.txt", root + "bin/", root + "bin/ffplay.exe", root + "bin/ffprobe.exe", root + "bin/ffmpeg.exe"] + [
	root + f"bin/{n}.dll" for n in ("avcodec-63", "avutil-61", "avformat-63", "swscale-10", "avdevice-63", "swresample-7", "avfilter-12")] + [
	root + "include/libavcodec/avcodec.h", root + "lib/avcodec.lib", root + "presets/libvpx-720p.ffpreset", root + "doc/ffmpeg.html"]
fkept, fleft = ffmpeg.unpackPlan(ffNames, got["name"])
fdisk = sorted(d for _n, d in fkept)
check(len(fkept) == 10 and "ffplay.exe" not in fdisk and "LICENSE.txt" in fdisk and "ffmpeg.exe" in fdisk, fdisk)
check(any(n.endswith("ffplay.exe") for n in fleft) and any("include" in n for n in fleft), fleft)
for bad in (ffNames + ["elsewhere/evil.dll"], [n for n in ffNames if not n.endswith("ffprobe.exe")], [n for n in ffNames if "avcodec" not in n],
		[n for n in ffNames if not n.endswith("LICENSE.txt")]):
	try:
		ffmpeg.unpackPlan(bad, got["name"])
	except ValueError:
		pass
	else:
		raise AssertionError("a bad FFmpeg download was accepted")
said = "ffmpeg version n9.0.2-62-gac1c6e003f-20261123 Copyright (c) 2000-2026 the FFmpeg developers\nbuilt with gcc 16.2.0\nconfiguration: --enable-version3 --enable-shared\n"
check(ffmpeg.says(said) == "9.0.2-62-gac1c6e003f-20261123" and ffmpeg.isLgpl(said), "what ffmpeg says")
check(not ffmpeg.isLgpl(said.replace("--enable-shared", "--enable-gpl")) and not ffmpeg.isLgpl("ffmpeg version x"), "a GPL build is refused")
with tempfile.TemporaryDirectory() as work:
	folder = os.path.join(work, ffmpeg.FOLDER, "n" + got["version"])
	os.makedirs(folder)
	for name in ffmpeg.PROGRAMS:
		open(os.path.join(folder, name), "wb").write(b"x")
	with open(os.path.join(folder, ffmpeg.INFO), "w", encoding="utf-8") as f:
		json.dump(ffmpeg.record(got, {"ffmpeg.exe": {"size": 1}}, "2026-11-23"), f)
	here = ffmpeg.installed(work)
	check(len(here) == 1 and here[0]["version"] == got["version"], here)
	check("FFmpeg 9.0.2" in ffmpeg.infoLine(here[0]) and "LGPL" in ffmpeg.infoLine(here[0]), ffmpeg.infoLine(here[0]))
	open(os.path.join(folder, "ffmpeg.exe"), "wb").write(b"xx")
	check(ffmpeg.installed(work) == [], "a changed program is no FFmpeg that is whole")

# --- The sources are fixed (the owner's yes of 2026-11-23); this fails when they change ---

check(engines.REPO == "ggml-org/llama.cpp" and engines.RELEASES_URL == "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10", "llama.cpp's address")
check(ffmpeg.REPO == "FFmpeg-Builds/FFmpeg-Builds" and ffmpeg.RELEASES_URL.startswith("https://api.github.com/repos/FFmpeg-Builds/FFmpeg-Builds/releases"), "FFmpeg's address")
check(engines.HOSTS == ffmpeg.HOSTS == ("api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"), "the servers")
check(engines.KIND == "vulkan" and "lgpl-shared" in ffmpeg._ASSET.pattern and "gpl-shared" not in ffmpeg._ASSET.pattern.replace("lgpl-shared", ""), "the builds")

# --- The sentences ---

shippedEngine = {"build": 11435, "dir": "x", "bundled": True}
question = engines.question(found, shippedEngine, engines.modelLine(["Qwen3.5 2B"], picture=True), others=[shippedEngine])
for words in ("llama.cpp build 12651 is available", "1216 builds older", "37 MB", "github.com/ggml-org/llama.cpp", "every DLL",
		"SHA-256", "not who made it", "Qwen3.5 2B", "describe a small picture", "stays in use",
		# The owner, 2026-11-24: the old engine is deleted once the new one works, the one that came with VisionClaw too
		# ("Yes, delete it too"); the question says so, so that the yes covers it, and what to do if the new one stops.
		"Once it has passed the test and is in use, the engine it replaces is deleted",
		"no longer needed", "llama.cpp build 11435 that came with VisionClaw.", "There is then no older engine to go back to",
		"say \"update the engine\" to get llama.cpp's newest build again", "Nothing about you is sent", "Download and test it?"):
	check(words in question, f"the question does not say {words!r}: {question}")
check("switch back" not in question, f"nothing left to switch back to: {question}")
# Without a model to test the new one with, the one that came with VisionClaw stays, and the question says why.
question = engines.question(found, shippedEngine, engines.modelLine([]), others=[shippedEngine], shippedToo=False)
check("deleted" not in question and "Since no model is downloaded to test it with, the engine that came with VisionClaw, "
	"llama.cpp build 11435, stays" in question and "switch back to the older engine" in question, question)
downloaded = {"build": 12600, "dir": "y", "bundled": False}
question = engines.question(found, downloaded, engines.modelLine([]), others=[downloaded, shippedEngine], shippedToo=False)
check("the engine it replaces is deleted" in question and "not leave clutter behind: llama.cpp build 12600." in question
	and "Since no model is downloaded" in question and "no older engine" not in question, question)
question = engines.question(found, downloaded, engines.modelLine(["Qwen3.5 2B"]), others=[downloaded, shippedEngine])
check("the engines it replaces are deleted" in question and "llama.cpp build 12600 and llama.cpp build 11435 that came with "
	"VisionClaw." in question and "There is then no older engine" in question and "switch back" not in question, question)
# What is said once the new engine is in use, made from what the disk showed.
adopted = engines.adoptedText(downloaded, {"build": 12651}, "Tested here.", ([downloaded, shippedEngine], 172 * 2 ** 20, []))
for words in ("now uses llama.cpp build 12651", "Tested here.", "The engines it replaces were deleted, since they are no longer "
		"needed: llama.cpp build 12600 and llama.cpp build 11435 that came with VisionClaw; that made 172 MB free.",
		"There is now no older engine to go back to", "update the engine"):
	check(words in adopted, f"the answer does not say {words!r}: {adopted}")
adopted = engines.adoptedText(downloaded, {"build": 12651}, "Tested here.", ([downloaded], 80 * 2 ** 20, []), shippedEngine)
check("The engine it replaces was deleted" in adopted and "80 MB free" in adopted
	and "came with VisionClaw, llama.cpp build 11435, stays" in adopted and "undo that" in adopted, adopted)
adopted = engines.adoptedText(downloaded, {"build": 12651}, "Tested here.", ([], 0, [shippedEngine]))
check("llama.cpp build 11435 that came with VisionClaw could not be deleted and is still there" in adopted
	and "remove the old engines" in adopted and "was deleted" not in adopted and "no older engine" not in adopted, adopted)
adopted = engines.adoptedText(downloaded, {"build": 12651}, "Tested here.", ([dict(downloaded, later=True)], 0, []), shippedEngine)
check("was still in use" in adopted and "next time NVDA starts" in adopted and "MB free" not in adopted, adopted)
check("deleted" not in engines.adoptedText(None, {"build": 12651}, "Tested here.") and "switch back" not in engines.adoptedText(
	None, {"build": 12651}, "Tested here.", None, shippedEngine), "no engine before: nothing to go back from")
# Removing by hand: the one that came with VisionClaw is named as such, and the question says nothing is left to go back to.
removing = engines.removeQuestion([shippedEngine])
check(removing.startswith("Remove llama.cpp build 11435 that came with VisionClaw") and "Afterwards there is no older engine"
	in removing and "the engine VisionClaw uses stays" in removing, removing)
check("no older engine" not in engines.removeQuestion([downloaded]), "a downloaded one alone leaves the one that came with VisionClaw")
check("the only engine on this computer" in engines.nothingToRemoveText(downloaded), "nothing to remove")
check("no model is downloaded yet" in engines.modelLine([]), "without a model")
question = ffmpeg.question(got, None)
for words in ("ffmpeg.exe", "ffprobe.exe", "74 MB", "github.com/FFmpeg-Builds/FFmpeg-Builds", "Lesser General Public License",
		"PATH is not changed", "remove FFmpeg", "Download it?"):
	check(words in question, f"the FFmpeg question does not say {words!r}: {question}")
every = [engines.availableText(found, {"build": 11435}), engines.adoptedText(downloaded, {"build": 12651}, "Tested here.",
	([downloaded], 2 ** 20, [dict(downloaded, build=12500)]), shippedEngine), engines.nothingToRemoveText(downloaded),
	engines.failedText(found, "its help does not name --fit"), engines.backText({"build": 12651}, {"build": 11435}),
	engines.noBackText({"build": 11435, "bundled": True}), engines.startedText(found), engines.newestText({"build": 12651}),
	ffmpeg.doneText(got, 10), ffmpeg.newestText(got), question]
for text in every:
	check("[cut]" not in text and "..." not in text, text)
	for words in ("both models", "the two models", "the other model", "the vision model", "the coder model", "click", "look at", "as you can see"):
		check(words not in text.lower(), f"{words!r} in {text!r}")
check("NVDA+Alt+" not in engines.startedText(found) and "update the engine" in engines.startedText(found), "found by itself: the words that get it")
check("update the engine" in offers.overview({}) and "get FFmpeg for video" in offers.overview({"ffmpeg": False}), "the overview names both")

# --- What the user's words ask ---

wants = {
	"what engine do you use": engines.INFO_JOB, "which version of llama.cpp do you have": engines.INFO_JOB,
	"what build is your engine": engines.INFO_JOB, "tell me about the engine that runs the models": engines.INFO_JOB,
	"Identify what engine is being used to run the models": engines.INFO_JOB, "is ffmpeg installed": engines.INFO_JOB,
	"update the engine": engines.UPDATE_JOB, "update llama.cpp": engines.UPDATE_JOB, "is the engine up to date": engines.UPDATE_JOB,
	"get the latest llama.cpp": engines.UPDATE_JOB, "download the newest engine with all its dlls": engines.UPDATE_JOB,
	"update visionclaw's engine": engines.UPDATE_JOB, "check for a newer llama.cpp build": engines.UPDATE_JOB,
	"switch back to the older engine": engines.BACK_JOB, "roll back the engine": engines.BACK_JOB,
	"go back to the previous engine": engines.BACK_JOB, "use the engine that came with visionclaw": engines.BACK_JOB,
	"get ffmpeg for video": engines.FFMPEG_JOB, "download ffmpeg": engines.FFMPEG_JOB, "install ffmpeg for the engine": engines.FFMPEG_JOB,
	"update ffmpeg": engines.FFMPEG_JOB, "remove the old engines": engines.REMOVE_JOB, "delete all old engines": engines.REMOVE_JOB,
	"remove ffmpeg": engines.REMOVE_JOB, "update the engine and ffmpeg": engines.UPDATE_JOB,
}
for request, job in wants.items():
	check(engines.jobOf(request) == job, f"{request!r}: wanted {job}, got {engines.jobOf(request)}")
	check(planner.hint(request) == job, f"{request!r}: the planner chose {planner.hint(request)}, not {job}")
check(engines.wish("update the engine and ffmpeg")["ffmpeg"] and engines.wish("delete all old engines")["all"], "ffmpeg and all")
check(engines.wish("remove ffmpeg")["ffmpeg"] and not engines.wish("remove the old engines")["ffmpeg"], "what is removed")
for request in (
		"search the web for cats", "what search engine do you use", "change the search engine to bing", "what engine does this game use",
		"what game engine is this", "change the speech engine", "how do i update the engine", "why is the engine slow",
		"use ffmpeg to convert this video to mp3", "convert video.mp4 with ffmpeg", "the car engine is making a noise", "update visionclaw",
		"check for updates", "what models do you use", "which models and engine do you use", "open steam", "what is the unreal engine",
		"read the page", "describe the screen", "start the engine in this game", "what's the voice engine", "download grep", ""):
	check(engines.wish(request) is None, f"{request!r} must be no engine job, got {engines.wish(request)}")
check(planner.hint("update visionclaw") == "update_visionclaw", "VisionClaw's own update stays its own")
for job in engines.JOBS:
	check(job in planner.RECIPES and job in planner._SURE and job in planner._WHOLE and job in planner._NEEDS, job)
	check(job in offers.ABOUT_DOWNLOADS, job)


def texts(value, found):
	"""Every request-like text of an evaluation file."""
	if isinstance(value, dict):
		for key, inner in value.items():
			if key in ("request", "words", "part") and isinstance(inner, str):
				found.append(inner)
			else:
				texts(inner, found)
	elif isinstance(value, list):
		for inner in value:
			if isinstance(inner, str):
				found.append(inner)
			else:
				texts(inner, found)


# No known request and no request of any evaluation set reaches an engine job.
seen = []
# The sets of 2026-12-22 ask for things of these jobs on purpose; tests/test_intent.py holds what each must reach.
for path in glob.glob(os.path.join(HERE, "eval", "*.json")):
	if os.path.basename(path).startswith(("requests-cmd", "requests-intent", "requests-mean")):
		continue
	with open(path, encoding="utf-8") as f:
		texts(json.load(f), seen)
check(len(seen) > 1000, len(seen))
taken = [(t, engines.jobOf(t)) for t in seen if engines.jobOf(t)]
check(not taken, f"known or evaluation requests taken by the engine jobs: {taken[:10]}")

print(f"test_engines: all checks passed ({len(seen)} known and evaluation texts, none taken)")
print("OK")
