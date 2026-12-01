# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The engine that comes with every build of VisionClaw: llama.cpp's server, its Vulkan build for Windows x64, with
every DLL that comes with it, in addon/engine, and addon/engine/engine.json, which says which build it is.

  python tools/update_engine.py --describe   write engine.json for the engine in addon/engine as it is; nothing goes
                                             online. Runs the engine only to ask its version and its options.
  python tools/update_engine.py --check      say whether engine.json fits the files in addon/engine; runs nothing
  python tools/update_engine.py --fetch      download llama.cpp's newest build from github.com/ggml-org/llama.cpp,
                                             check its size and SHA-256 against GitHub's, keep the files the add-on
                                             keeps (claw/engines.unpackPlan), ask the new engine its version and
                                             options, and only then put it in addon/engine with its engine.json

The add-on's own plain code decides what is newer and what is kept, so that the engine a build carries and the one a
user downloads later are made the same way. Run --fetch before a release (BUILD.md), then the tests, then build.py.
Nothing about anyone is sent; it is a plain request for a public list and a public file.
"""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import harness  # noqa: E402,F401
from visionClaw.claw import engines  # noqa: E402

ENGINE_DIR = os.path.join(ROOT, "addon", "engine")
AGENT = "VisionClaw build tool"
CREATE_NO_WINDOW = 0x08000000


def run(exe, arguments):
	done = subprocess.run([exe] + arguments, capture_output=True, timeout=90, creationflags=CREATE_NO_WINDOW,
		stdin=subprocess.DEVNULL, cwd=os.path.dirname(exe))
	return (done.stdout + done.stderr).decode("utf-8", "replace")


def hashed(folder):
	files = {}
	for name in sorted(os.listdir(folder)):
		path = os.path.join(folder, name)
		if not os.path.isfile(path) or name == engines.INFO or not (name.lower().endswith((".dll", ".exe"))):
			continue
		digest = hashlib.sha256()
		with open(path, "rb") as f:
			for block in iter(lambda: f.read(1 << 20), b""):
				digest.update(block)
		files[name] = {"size": os.path.getsize(path), "sha256": digest.hexdigest()}
	return files


def describe(folder, found=None):
	"""engine.json for the engine in a folder, from what it says of itself."""
	exe = os.path.join(folder, engines.EXE)
	facts = engines.parseVersion(run(exe, ["--version"]))
	if facts is None:
		sys.exit(f"{exe} did not say its version.")
	helpText = run(exe, ["--help"])
	missing = engines.missingFlags(helpText)
	if missing:
		sys.exit(f"The engine's help does not name {', '.join(missing)}, which VisionClaw starts it with.")
	flags = engines.flagsIn(helpText) & set(engines.FLAGS + (engines.VIDEO_FLAG,))
	found = dict(found or {}, build=facts["build"])
	found.setdefault("arch", "x64")
	info = engines.record(found, facts, hashed(folder), flags, "Checked by tools/update_engine.py: it said its version and options.",
		datetime.date.today().isoformat())
	with open(os.path.join(folder, engines.INFO), "w", encoding="utf-8", newline="\n") as f:
		json.dump(info, f, indent=1)
		f.write("\n")
	return info


def check():
	info = engines.readInfo(ENGINE_DIR)
	if info is None:
		return ["addon/engine/engine.json is missing; run python tools/update_engine.py --describe"]
	if not engines.intact(ENGINE_DIR, info):
		return ["addon/engine/engine.json does not fit the files in addon/engine; run python tools/update_engine.py --describe"]
	return []


def fetch():
	def get(url, limit=None):
		if urllib.parse.urlsplit(url).hostname not in engines.HOSTS:
			sys.exit(f"{url} is not one of the fixed servers")
		with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=120) as answer:
			if urllib.parse.urlsplit(answer.geturl()).hostname not in engines.HOSTS:
				sys.exit(f"{url} was answered from somewhere else")
			return answer.read() if limit is None else answer.read(limit + 1)

	current = (engines.readInfo(ENGINE_DIR) or {}).get("build") or 0
	found = engines.newest(json.loads(get(engines.RELEASES_URL, engines.LIST_BYTES)), current, "x64")
	if found is None:
		print(f"addon/engine has the newest build, {current}.")
		return
	print(f"Downloading {found['name']}, {found['size'] // 2 ** 20} MB.")
	work = tempfile.mkdtemp(prefix="vcengine-")
	try:
		data = get(found["url"])
		if len(data) != found["size"] or hashlib.sha256(data).hexdigest() != found["sha256"]:
			sys.exit("The download does not have the size and SHA-256 GitHub gives for it. Nothing was changed.")
		path = os.path.join(work, found["name"])
		with open(path, "wb") as f:
			f.write(data)
		unpacked = os.path.join(work, "engine")
		os.makedirs(unpacked)
		with zipfile.ZipFile(path) as z:
			kept, leftOut = engines.unpackPlan(z.namelist())
			for name, disk in kept:
				with z.open(name) as source, open(os.path.join(unpacked, disk), "wb") as target:
					shutil.copyfileobj(source, target)
		describe(unpacked, found)
		for name in os.listdir(ENGINE_DIR):
			if name.lower().endswith((".dll", ".exe")) or name == engines.INFO:
				os.remove(os.path.join(ENGINE_DIR, name))
		for name in os.listdir(unpacked):
			if name.upper().startswith("LICENSE") and os.path.isfile(os.path.join(ENGINE_DIR, name)):
				continue
			shutil.copy2(os.path.join(unpacked, name), os.path.join(ENGINE_DIR, name))
		print(f"addon/engine now holds llama.cpp build {found['build']}, {len(kept)} files; left out: {', '.join(leftOut)}.")
	finally:
		shutil.rmtree(work, ignore_errors=True)


def main():
	if "--describe" in sys.argv:
		info = describe(ENGINE_DIR)
		print(f"Wrote addon/engine/engine.json for llama.cpp build {info['build']}, {len(info['files'])} files.")
	elif "--fetch" in sys.argv:
		fetch()
	else:
		problems = check()
		print(" ".join(problems) or "addon/engine/engine.json fits the engine in addon/engine.")
		sys.exit(1 if problems else 0)


if __name__ == "__main__":
	main()
