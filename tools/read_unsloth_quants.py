# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Reads, from Hugging Face's own API, the files of Unsloth's dynamic quants of every model VisionClaw offers from Unsloth,
and writes them as data into addon/globalPlugins/visionClaw/claw/unsloth.py, which the catalog builds its entries from.

A developer's tool, run by hand (docs/PLAN-unsloth.md): the add-on itself never runs it and never reads this API for it.
Every file is read at the revision the catalog already pins for that repository, so that every quant of a model shares
its folder and its vision projector, and with its size and SHA-256, which the download checks. Nothing is written from
memory: a quant is written only where the API names every one of its files with a size and a SHA-256.

    python tools/read_unsloth_quants.py            read and write claw/unsloth.py
    python tools/read_unsloth_quants.py --check    read and say what would change; write nothing
"""

import datetime
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "..", "addon", "globalPlugins", "visionClaw", "claw", "unsloth.py")
API = "https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"

# Unsloth's dynamic quants VisionClaw offers, smallest first (docs/PLAN-unsloth.md, "The ladder"). Below UD-Q2_K_XL Unsloth
# itself says not to use a quant for agentic work and tool calling (its page "Unsloth Dynamic 3.0 GGUFs", read 2026-12-15).
LADDER = ("UD-Q2_K_XL", "UD-Q3_K_XL", "UD-Q4_K_XL", "UD-Q5_K_XL", "UD-Q6_K_XL", "UD-Q8_K_XL")
# The largest file checkEntry takes (40 GiB); a quant with a larger file is left out and said.
MAX_FILE = 40 * 2 ** 30

# (the catalog's folder for the model, Unsloth's repository, the revision): the revisions the catalog pins for the Q4_K_M
# and Q6_K files of the same repository, so that the projector is the same file. Qwen3 14B's Q4_K_M and Q6_K come from the
# Qwen team's own repository; Unsloth's is read at its newest revision, read on 2026-12-15.
REPOS = (
	("qwen3.5-0.8b", "unsloth/Qwen3.5-0.8B-GGUF", "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0"),
	("qwen3.5-2b", "unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae"),
	("qwen3.5-4b", "unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523"),
	("qwen3.5-9b", "unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5"),
	("qwen3-14b", "unsloth/Qwen3-14B-GGUF", "a04a82c4739b3ef5fa6da7d10261db2c67dd1985"),
	("qwen3-vl-30b-a3b", "unsloth/Qwen3-VL-30B-A3B-Instruct-GGUF", "0af19e7479857aa7f3246466a4ad16c7e7299639"),
	("qwen3-coder-30b-a3b", "unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF", "b17cb02dd882d5b6ab62fc777ad2995f19668350"),
	("qwen3.5-35b-a3b", "unsloth/Qwen3.5-35B-A3B-GGUF", "bc014a17be43adabd7066b7a86075ff935c6a4e2"),
	("qwen3.6-35b-a3b", "unsloth/Qwen3.6-35B-A3B-GGUF", "a483e9e6cbd595906af30beda3187c2663a1118c"),
	("qwen4-35b-a3b", "unsloth/Qwen4-35B-A3B-GGUF", "85a51187d937d87d799be9a10fa30732ee31432c"),
	("gemma-4-e2b", "unsloth/gemma-4-E2B-it-GGUF", "0314792d7f1f7e229411f620751375812bb9faf2"),
	("gemma-4-e4b", "unsloth/gemma-4-E4B-it-GGUF", "bfc15c382204943c3a8fff0c750b94ae2364d7a3"),
	("gemma-4-12b", "unsloth/gemma-4-12b-it-GGUF", "fc034cfff751157913579611efad8462ac1be606"),
	("gemma-4-26b-a4b", "unsloth/gemma-4-26B-A4B-it-GGUF", "c099eb48e663fd284577b04978a94ffccb261841"),
	("gemma-4-31b", "unsloth/gemma-4-31B-it-GGUF", "c1ac76e99d5513b141e8adde7288b85c3f9c32ec"),
)
# Models whose last part holds only the per-layer table the engine reads from the disk as it needs it (claw/catalog.py, the
# comment above _QWEN4_35B; Unsloth's page on Qwen4: "We made the last file of GGUFs the engram").
ON_DEMAND_LAST = ("qwen4-35b-a3b",)
_PART = re.compile(r"^(?P<head>.+)-(?P<at>\d{5})-of-(?P<of>\d{5})\.gguf$")


def _get(url):
	request = urllib.request.Request(url, headers={"User-Agent": "VisionClaw-developer-tool"})
	with urllib.request.urlopen(request, timeout=90) as answer:
		return json.loads(answer.read().decode("utf-8"))


def _files(info):
	"""{path: (size, sha256)} of every GGUF file the API gives with both."""
	found = {}
	for s in info.get("siblings") or ():
		path, lfs = s.get("rfilename"), s.get("lfs") or {}
		size, sha = lfs.get("size", s.get("size")), lfs.get("sha256")
		if isinstance(path, str) and path.endswith(".gguf") and isinstance(size, int) and isinstance(sha, str):
			found[path] = (size, sha)
	return found


def _quant(files, quant):
	"""The files of one quant as [(folder, name, size, sha256)], one file at the top of the repository or every part in a
	folder named after the quant, in order; None where neither is there whole."""
	top = [p for p in files if "/" not in p and p.upper().endswith(f"-{quant}.GGUF")]
	if len(top) == 1:
		size, sha = files[top[0]]
		return [("", top[0], size, sha)]
	parts = sorted(p for p in files if p.startswith(f"{quant}/") and _PART.match(p.rpartition("/")[2]))
	if not parts:
		return None
	numbers = [_PART.match(p.rpartition("/")[2]) for p in parts]
	if [int(n.group("at")) for n in numbers] != list(range(1, len(parts) + 1)) or int(numbers[0].group("of")) != len(parts):
		return None
	return [(quant, p.rpartition("/")[2], *files[p]) for p in parts]


def read():
	data, notes = {}, []
	for key, repo, rev in REPOS:
		info = _get(API.format(repo=repo, rev=rev))
		licence = (info.get("cardData") or {}).get("license")
		if info.get("sha") != rev or licence not in ("apache-2.0", ["apache-2.0"]):
			notes.append(f"{repo}: left out, revision {info.get('sha')} or licence {licence} is not as pinned")
			continue
		files, quants = _files(info), {}
		for quant in LADDER:
			found = _quant(files, quant)
			if found is None:
				notes.append(f"{repo}: no {quant}")
				continue
			if any(size > MAX_FILE for _f, _n, size, _s in found):
				notes.append(f"{repo}: {quant} left out, a file is larger than 40 GiB")
				continue
			quants[quant] = [(folder, name, size, sha, key in ON_DEMAND_LAST and at == len(found) - 1 and len(found) > 1)
				for at, (folder, name, size, sha) in enumerate(found)]
		data[key] = (repo, rev, quants)
	return data, notes


def render(data, day):
	lines = [
		"# Copyright (C) 2026 Josh Kennedy",
		"# This file is licensed under the GNU General Public License, version 2 or later.",
		"# See LICENSE for the full terms.",
		"",
		"# VisionClaw - Unsloth's dynamic quants of the models VisionClaw offers, as data: written by",
		f"# tools/read_unsloth_quants.py from Hugging Face's own API (/api/models/<repo>/revision/<rev>?blobs=true) on {day}.",
		"# Never edit it by hand: run the tool again. Every file is at the revision the catalog pins for its repository, with",
		"# its size and SHA-256, which the download checks. claw/catalog.py builds an entry of each quant (docs/PLAN-unsloth.md).",
		"# No NVDA dependencies.",
		"",
		f'READ = "{day}"',
		"# The quants, smallest first.",
		f"LADDER = {LADDER!r}",
		"# {the catalog's folder for the model: (Unsloth's repository, revision, {quant: [(folder in the repository, file name,",
		"#   size, SHA-256, read from the disk as it is needed)]})}",
		"QUANTS = {",
	]
	for key, (repo, rev, quants) in data.items():
		lines.append(f'\t"{key}": ("{repo}", "{rev}", {{')
		for quant, files in quants.items():
			lines.append(f'\t\t"{quant}": [')
			for folder, name, size, sha, onDemand in files:
				lines.append(f'\t\t\t("{folder}", "{name}", {size}, "{sha}", {onDemand}),')
			lines.append("\t\t],")
		lines.append("\t}),")
	lines.append("}")
	return "\n".join(lines) + "\n"


def main():
	data, notes = read()
	text = render(data, datetime.date.today().isoformat())
	for note in notes:
		print(note)
	print(f"{sum(len(q) for _r, _v, q in data.values())} quants of {len(data)} models read.")
	if "--check" in sys.argv:
		return
	with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
		f.write(text)
	print(f"Written: {os.path.normpath(TARGET)}")


if __name__ == "__main__":
	main()
