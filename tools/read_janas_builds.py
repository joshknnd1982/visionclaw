# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Reads, from Hugging Face's own API, the files in Janas's own format (.jns) that VisionClaw may offer, and writes them as
data into addon/globalPlugins/visionClaw/claw/janasbuilds.py, which the catalog builds its entries from.

A developer's tool, run by hand (docs/PLAN-janas-lookatmyquant.md, J4); the add-on never runs it. Only what the owner said
yes to on 2026-12-21: files published by prabanta-dev, the two builds of Qwen4 35B A3B quantized with LookAtMyQuant and
the prediction block that goes with both. Never from shinmegamiboson's pages, never a build below his floor for quants
(UD-IQ1_M, GSQ-RCO). Each file at the pinned revision, with its size and SHA-256; nothing is written from memory.

    python tools/read_janas_builds.py            read and write claw/janasbuilds.py
    python tools/read_janas_builds.py --check    read and say whether the file is what it would write
"""

import datetime
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "..", "addon", "globalPlugins", "visionClaw", "claw", "janasbuilds.py")
API = "https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
REPO, REV = "prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS", "6672024d878dfddc272d66352fec015af3209e6e"
# (the build as the user hears it, its file); the block that goes with both.
BUILDS = (("14.7 GB", "qwen4-35b-a3b-lamq-14.7.jns"), ("19.1 GB", "qwen4-35b-a3b-lamq-19.1.jns"))
BLOCK = "qwen4-35b-a3b-lamq-mtp-q8.jns"


def read():
	request = urllib.request.Request(API.format(repo=REPO, rev=REV), headers={"User-Agent": "VisionClaw-developer-tool"})
	with urllib.request.urlopen(request, timeout=90) as answer:
		info = json.loads(answer.read().decode("utf-8"))
	licence = (info.get("cardData") or {}).get("license")
	if info.get("sha") != REV or licence not in ("apache-2.0", ["apache-2.0"]):
		sys.exit(f"{REPO}: revision {info.get('sha')} or licence {licence} is not as pinned; nothing was written")
	found = {}
	for name in [name for _build, name in BUILDS] + [BLOCK]:
		facts = next((s for s in info["siblings"] if s["rfilename"] == name), None)
		lfs = (facts or {}).get("lfs") or {}
		if not isinstance(lfs.get("size"), int) or not lfs.get("sha256"):
			sys.exit(f"{REPO}: {name} is not there with a size and a SHA-256; nothing was written")
		found[name] = (name, lfs["size"], lfs["sha256"])
	return found


def render(found, day):
	lines = [
		"# Copyright (C) 2026 Josh Kennedy",
		"# This file is licensed under the GNU General Public License, version 2 or later.",
		"# See LICENSE for the full terms.",
		"",
		"# VisionClaw - the models in Janas's own format (.jns) that VisionClaw offers for the Janas-LLM engine, as data.",
		"# Written by tools/read_janas_builds.py from Hugging Face's API; never edited by hand.",
		"",
		f'READ = "{day}"',
		f'REPO, REVISION = "{REPO}", "{REV}"',
		"# {the build as the user hears it: (file name, size in bytes, SHA-256)}",
		"BUILDS = {"]
	lines += [f'\t"{build}": ("{name}", {found[name][1]}, "{found[name][2]}"),' for build, name in BUILDS]
	lines += ["}", "# Qwen's own prediction block, which goes with every build and lies beside it.",
		f'BLOCK = ("{BLOCK}", {found[BLOCK][1]}, "{found[BLOCK][2]}")', ""]
	return "\n".join(lines)


def main():
	found = read()
	if "--check" in sys.argv:
		with open(TARGET, encoding="utf-8") as f:
			now = f.read()
		day = now.partition('READ = "')[2][:10]
		sys.exit(0 if now == render(found, day) else "claw/janasbuilds.py is not what Hugging Face says at that revision")
	with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
		f.write(render(found, datetime.date.today().isoformat()))
	print("Wrote", os.path.normpath(TARGET))


if __name__ == "__main__":
	main()
