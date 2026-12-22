# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Janas-LLM as plain code (claw/janas.py): which one file may be downloaded, what of it is kept, how it is started, how
much memory it may take, what the user's words ask, every sentence. Nothing goes online and nothing is run."""
import copy
import json
import os
import tempfile

import harness  # noqa: F401
from visionClaw.claw import engines, janas

SHA = "e98b05d3d69f7412b94351793a37ce901c84971f4daf28081317a2ecee9d58eb"


def asset(tag, name, size=78439830, sha=SHA, repo="prabanta-dev/janas"):
	return {"name": name, "size": size, "digest": "sha256:" + sha,
		"browser_download_url": f"https://github.com/{repo}/releases/download/{tag}/{name}"}


def release(tag, **more):
	return dict({"tag_name": tag, "draft": False, "prerelease": False, "published_at": "2026-12-16T08:01:19Z", "assets": [
		asset(tag, "janas-diag-windows-x86_64.zip", 3478554), asset(tag, "janas-linux-x86_64.tar.gz"),
		asset(tag, "janas-windows-aarch64.zip", 48702450), asset(tag, "janas-windows-aarch64.zip.sha256", 92),
		asset(tag, "janas-windows-x86_64.zip"), asset(tag, "janas-windows-x86_64.zip.sha256", 91)]}, **more)


# --- The sources never change without the owner's yes.
assert janas.REPO == "prabanta-dev/janas"
assert janas.RELEASES_URL == "https://api.github.com/repos/prabanta-dev/janas/releases?per_page=10"
assert janas.HOSTS == ("api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")

# --- Which release.
found = janas.newest([release("v2026.12.15"), release("v2026.12.16"), release("v2026.12.9")], "", "x64")
assert found["version"] == "v2026.12.16" and found["name"] == "janas-windows-x86_64.zip" and found["sha256"] == SHA
assert found["size"] == 78439830 and found["shaUrl"].endswith("/v2026.12.16/janas-windows-x86_64.zip.sha256")
assert janas.newest([release("v2026.12.16")], "", "arm64")["name"] == "janas-windows-aarch64.zip"
assert janas.newest([release("v2026.12.16")], "v2026.12.16", "x64") is None
assert janas.newest([release("v2026.12.16")], "v2026.12.9", "x64")["version"] == "v2026.12.16", "the day is a number, not a text"
assert janas.newest([release("v2026.12.16")], "", "x86") is None
assert janas.newest([release("v2026.12.16")], "", "x64", failed={"v2026.12.16": "it did not start"}) is None
for refused in (
		release("v2026.12.17-test1"), release("v2026.12.17", draft=True), release("v2026.12.17", prerelease=True),
		release("b13581"), release("2026.12.17"), "no release", release("v2026.12.17", assets=None),
		release("v2026.12.17", assets=[asset("v2026.12.17", "janas-windows-x86_64.zip")]),
		release("v2026.12.17", assets=[asset("v2026.12.17", n) for n in ("brebus.exe", "janas-get.exe", "janas-windows-x86_64.zip.sha256")]),
		release("v2026.12.17", assets=[asset("v2026.12.17", "janas-windows-x86_64.zip", repo="someone/janas"),
			asset("v2026.12.17", "janas-windows-x86_64.zip.sha256", 91)]),
		release("v2026.12.17", assets=[asset("v2026.12.17", "janas-windows-x86_64.zip", size=900),
			asset("v2026.12.17", "janas-windows-x86_64.zip.sha256", 91)]),
		release("v2026.12.17", assets=[dict(asset("v2026.12.17", "janas-windows-x86_64.zip"), digest=None),
			asset("v2026.12.17", "janas-windows-x86_64.zip.sha256", 91)])):
	assert janas.newest([refused, release("v2026.12.15")], "", "x64")["version"] == "v2026.12.15", refused
try:
	janas.newest({"message": "rate limit"}, "", "x64")
	raise AssertionError("an answer that is no list was taken")
except ValueError:
	pass
assert janas.confirmed(found, SHA + "  janas-windows-x86_64.zip\n")
for wrong in ("", "abc", SHA + "  janas-linux-x86_64.tar.gz", "0" * 64 + "  janas-windows-x86_64.zip"):
	try:
		janas.confirmed(found, wrong)
		raise AssertionError(f"taken: {wrong!r}")
	except ValueError:
		pass

# --- What of the zip is kept.
ZIP = ["janas/", "janas/janas-server.exe", "janas/vkcheck.exe", "janas/jns_check.exe", "janas/LICENSE", "janas/README.md",
	"janas/brebus.exe", "janas/janas-get.exe", "janas/janas-setup.exe", "janas/janas-mcp.exe", "janas/janas-chat.exe",
	"janas/services/janas-weather.exe", "janas/lib/libjanas_llm.dll"]
kept, left = janas.unpackPlan(ZIP)
assert [disk for _name, disk in kept] == ["janas-server.exe", "vkcheck.exe", "jns_check.exe", "LICENSE"] and left == 8
assert not {disk for _name, disk in kept} & set(janas.NEVER)
for bad in (ZIP + ["evil.exe"], ZIP + ["janas/../../evil.exe"], ZIP + ["janas\\evil.exe"], ZIP + ["C:/evil.exe"],
		[n for n in ZIP if "server" not in n], [n for n in ZIP if "LICENSE" not in n]):
	try:
		janas.unpackPlan(bad)
		raise AssertionError(f"taken: {bad}")
	except ValueError as e:
		assert str(e)

# --- What it says of itself. The help's lines are as v2026.12.16 writes them.
HELP = """usage: janas-server <model.jns> [options]
  --host ADDR       address to listen on (default 127.0.0.1: this
  --port N          default 8080
  --ctx N           context in tokens (default 16384)
  --cache GIB       memory for the experts (default: automatic)
  --quality Q       the lowest quality the engine may choose to be
  --no-gpu          never give the GPU work
  --think on|off    reasoning before replying, for models that do
  --keep N          conversations kept computed besides the one
  --keep-memory GIB memory for them (default: half of what the
  --no-store        keep them in memory only, until it stops
  --keep-disk GIB   disk for them below the memory, so that they
  --keep-disk-day GIB
  --cache-dir DIR   where Janas keeps what it learns about this
  --parallel N      replies written at once, every weight read once
  --no-mcp          refuse tools of type mcp in /responses: by
  --no-web          refuse the web_search tool in /responses: by
  --version, --help
"""
assert janas.missingFlags(HELP) == []
assert janas.missingFlags(HELP.replace("--no-web ", "--offline")) == ["--no-web"]
assert janas.parseVersion("janas-server v2026.12.16\n") == "v2026.12.16" and janas.parseVersion("llama 1") == ""
assert janas.windowsOk((10, 0, 26300)) and janas.windowsOk((10, 0, 17763)) is False and janas.windowsOk(None) is None
assert janas.chipOk("Janas-LLM would use GPU 0; tests on it:\nevery test passed") is True
assert janas.chipOk("GPU 0: Intel Arc\nJanas-LLM would use GPU 0; tests on it:\n  integer dot product: WRONG") is False
assert janas.chipOk("") is None
assert janas.fileOk("x.gguf: arch qwen4exp, 40 layers, 256 experts (k 8), d_model 2048") == "qwen4exp"
assert janas.fileOk("x.gguf: cannot be read") == ""

# --- How it is started: every option of rules 3 to 7 of the plan, in every start.
args = janas.engineArgs(4.5, "C:\\data\\engine\\janas\\cache")
for need in ("--no-web", "--no-mcp", "--no-store"):
	assert need in args
for option, value in (("--keep-disk", "0"), ("--keep-disk-day", "0"), ("--cache", "4.5"), ("--quality", "high"), ("--parallel", "1"),
		("--cache-dir", "C:\\data\\engine\\janas\\cache"), ("--keep-memory", "0.5")):
	assert args[args.index(option) + 1] == value, option
assert "--no-gpu" not in args and "--no-gpu" in janas.engineArgs(4, "x", gpu=False)
whole = janas.KIND.arguments(5000, "m.gguf", None, janas.engineArgs(4, "x", gpu=False), 8192, [])
assert whole[:7] == ["m.gguf", "--host", "127.0.0.1", "--port", "5000", "--ctx", "8192"]
assert {word for word in whole if word.startswith("--")} <= set(janas.FLAGS), "an option its help is not asked about"
assert not {"--metrics", "--monitor", "--test", "--api-key", "--store", "--calibrate"} & set(whole)
for never in (0, None, -1):
	try:
		janas.engineArgs(never, "x")
		raise AssertionError("started without a limit for its memory")
	except ValueError:
		pass
own = janas.environment("C:\\data\\engine")
assert set(own) == {"JANAS_CACHE_DIR", "JANAS_MODELS", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME"}
assert all(path.startswith("C:\\data\\engine") for path in own.values())

# The memory: all the experts where they fit, less where it is short, nothing at all where it is too short, and always a
# limit, also where Windows did not say how much is free.
assert janas.cacheGb(60, 20.4, 2.6) == 20.5
assert janas.cacheGb(9.8, 20.4, 2.6) == 3.5
assert janas.cacheGb(7, 20.4, 2.6) is None
assert janas.cacheGb(None, 20.4, 2.6) == janas.LEAST_CACHE_GB
for free in (8.2, 12, 17.5, 24.5, 100):
	cache = janas.cacheGb(free, 20.4, 2.6)
	assert cache <= 20.9 and free - cache - 2.6 - janas.OVER_GB >= janas.LEFT_GB - 0.01, free

# --- What is here: only a whole one, only its own folder, newest first.
with tempfile.TemporaryDirectory() as root:
	def put(version, files=("janas-server.exe", "LICENSE"), size=5, info=None):
		folder = os.path.join(root, "janas", version)
		os.makedirs(folder)
		for name in files:
			with open(os.path.join(folder, name), "wb") as f:
				f.write(b"12345")
		record = janas.record(dict(found, version=version), {name: {"size": size, "sha256": "x"} for name in files}, janas.FLAGS,
			"ok", "2026-12-21")
		with open(os.path.join(folder, "engine.json"), "w", encoding="utf-8") as f:
			json.dump(info or record, f)
	assert janas.installed(root) == []
	put("v2026.12.9")
	put("v2026.12.16")
	put("v2026.12.17", size=6)
	put("v2026.12.18", files=("LICENSE",))
	put("v2026.12.19", info={"version": "v2026.12.1"})
	put("cache")
	assert [one["version"] for one in janas.installed(root)] == ["v2026.12.16", "v2026.12.9"]
	text = janas.infoText(janas.installed(root), None, "llama")
	assert "v2026.12.16 is on this computer" in text and "switch to Janas" in text and "21 December 2026" in text
	assert "It is the engine you chose." in janas.infoText(janas.installed(root), None, "janas")

# --- What the words ask.
for words, job in (
		("get the Janas engine", janas.GET_JOB), ("download Janas-LLM", janas.GET_JOB), ("update the Janas engine", janas.GET_JOB),
		("can you install janas for me", janas.GET_JOB), ("is there a newer janas?", janas.INFO_JOB),
		("switch to Janas", janas.USE_JOB), ("use the janas engine", janas.USE_JOB), ("run my models in Janas", janas.USE_JOB),
		("use llama.cpp again", janas.LEAVE_JOB), ("switch back to llama.cpp", janas.LEAVE_JOB), ("stop using Janas", janas.LEAVE_JOB),
		("remove the Janas engine", janas.REMOVE_JOB), ("delete janas", janas.REMOVE_JOB),
		("what is Janas?", janas.INFO_JOB), ("do I have janas", janas.INFO_JOB), ("the janas engine", janas.INFO_JOB),
		("use the janus engine", janas.USE_JOB),
		("update the engine", None), ("switch back to the older engine", None), ("which engine do you use", None),
		("do you use llama.cpp?", None), ("how do I get Janas", None), ("don't use janas", None), ("open janus", None),
		("why is janas slow", None), ("update llama.cpp", None), ("switch to the older llama.cpp", None), ("", None)):
	assert janas.wish(words) == job, (words, janas.wish(words))
	if janas._JANAS.search(words) is None and job is None:
		continue
	if job in (janas.GET_JOB, janas.USE_JOB, janas.REMOVE_JOB):
		assert engines.wish(words) is None or "engine" in words

# No known request and no request of an evaluation set is taken.
folder = os.path.join(harness.ROOT, "tests", "eval")
for name in sorted(os.listdir(folder)):
	if not name.endswith(".json") or name.startswith("results"):
		continue
	data = json.load(open(os.path.join(folder, name), encoding="utf-8"))
	rows = data.get("requests") if isinstance(data, dict) else data
	for item in rows if isinstance(rows, list) else ():
		words = item.get("request") if isinstance(item, dict) else item
		if isinstance(words, str) and "llama" not in words.lower():
			assert janas.wish(words) is None, (name, words)

# --- The sentences: whole, plain, nothing only sight tells, and the question says everything that matters.
question = janas.question(found, [], janas.modelLine(["Qwen4 35B A3B"]))
for need in ("75 MB", "janas-windows-x86_64.zip", "github.com/prabanta-dev/janas", "General Public License", "five Windows computers",
		"nowhere online", "memory free for NVDA", "Download and test it?", "llama.cpp stays"):
	assert need in question, need
assert "is deleted once the new one" in janas.question(found, [{"version": "v2026.12.9"}], "")
test = {"model": "Qwen4 35B A3B", "janas": {"wait": 35, "wrote": 5.8}, "llama": {"wait": 78, "wrote": 6.8}}
assert janas.faster(test) is True and "Janas-LLM was faster here" in janas.timingText(test)
other = {"model": "Qwen4 35B A3B", "janas": {"wait": 33, "wrote": 9.4}, "llama": {"wait": 4, "wrote": 16}}
assert janas.faster(other) is False and "llama.cpp was faster here" in janas.timingText(other)
assert janas.faster(dict(test, llama=None)) is None and janas.timingText(None) == ""
near = copy.deepcopy(test)
near["llama"] = {"wait": 36, "wrote": 5.8}
assert janas.faster(near) is False, "a difference this small may be chance"
sentences = [question, janas.failedText(found, "it did not start"), janas.adoptedText(found, janas.timingText(test)),
	janas.switchQuestion(found, "Qwen4 35B A3B", ""), janas.switchQuestion(found, "Qwen4 35B A3B", "Qwen3.5 2B"),
	janas.switchedText(found, "Qwen4"), janas.NOT_HERE, janas.LEFT, janas.notStartedText("Qwen4", "it ended."),
	janas.newestText([]), janas.newestText([found])]
for sentence in sentences:
	assert "  " not in sentence and sentence[-1] in ".?" and "click" not in sentence.lower(), sentence

print("test_janas: all passed. OK")
