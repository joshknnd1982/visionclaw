# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Whether an embedding model finds the passages that answer a question where today's search misses them (Group 8c, idea 21 of
docs/PLAN-chatbot.md): the questions and settings of tests/eval_meaning.py, with every passage and question turned into numbers by
the engine that comes with VisionClaw (--embedding --pooling last, as the model's card says), and the nearest passages taken.
Counted alone, together with today's search (BM25; each one's order counted, reciprocal rank fusion), and, with the output
of tests/live_meaning.py, together with the words the chat's model named. Reading only; the engine is stopped at the end.

	python -u tests/live_embedding.py MODEL.gguf [--cpu] [--words live_meaning.txt]
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import eval_meaning
import harness
from visionClaw.claw import chat, chatdocs, mmr, planning, reading

PORT = 18977
# The question's side as the model's card asks for it; the passages go in as they are.
INSTRUCT = "Instruct: Given a question about the user's documents, find the passages that answer it\nQuery:"


def embed(texts, batch=32):
	found = []
	for at in range(0, len(texts), batch):
		request = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/embeddings", data=json.dumps(
			{"input": texts[at:at + batch]}).encode(), headers={"Content-Type": "application/json"})
		with urllib.request.urlopen(request, timeout=300) as answer:
			data = json.load(answer)["data"]
		found += [one["embedding"] for one in sorted(data, key=lambda one: one["index"])]
	return found


def fused(*scores):
	"""Reciprocal rank fusion of several scores for the same passages; a passage a search gave nothing counts nothing."""
	total = [0.0] * len(scores[0])
	for one in scores:
		for rank, at in enumerate(sorted(range(len(one)), key=lambda at: -one[at])):
			if one[at] > 0:
				total[at] += 1.0 / (60 + rank)
	return total


def taken(every, texts, scores, chars, limit):
	total = sum(len(piece.text) + len(piece.title) + 24 for _item, piece in every)
	if total <= chars and limit is None:
		return [chatdocs.Given(1, item, piece) for item, piece in every]
	# The best 80 are enough to fill the room.
	fitting = sorted((at for at in range(len(every)) if scores[at] > 0), key=lambda at: -scores[at])[:80]
	found, used = [], 0
	for place in mmr.order([scores[at] for at in fitting], [every[at][1].text for at in fitting]):
		item, piece = every[fitting[place]]
		cost = len(piece.text) + len(piece.title) + 24
		if found and used + cost > chars or limit is not None and len(found) >= limit:
			break
		found.append(chatdocs.Given(1, item, piece))
		used += cost
	return found


def main():
	sys.stdout.reconfigure(errors="replace")
	cpu = "--cpu" in sys.argv
	named = {}
	if "--words" in sys.argv:
		with open(sys.argv[sys.argv.index("--words") + 1], encoding="utf-8", errors="replace") as handle:
			for found in re.finditer(r"^(q\d+) .*\n     (.*)$", handle.read(), re.MULTILINE):
				named[found.group(1)] = found.group(2)
	folder = tempfile.mkdtemp(prefix="vc-liveembed-")
	began = time.time()
	engine = subprocess.Popen(
		[os.path.join(harness.ENGINE_DIR, "vcengine.exe"), "-m", sys.argv[1], "--embedding", "--pooling", "last", "--port", str(PORT),
			"-c", "8192", "-b", "2048", "-ub", "2048", "-np", "1"] + (["-ngl", "0", "--device", "none"] if cpu else ["-ngl", "99"]),
		stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
	try:
		while True:
			try:
				if urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2).status == 200:
					break
			except OSError:
				if engine.poll() is not None or time.time() - began > 120:
					raise SystemExit(f"the engine did not start ({engine.poll()})")
				time.sleep(0.2)
		print(f"The engine was ready in {time.time() - began:.1f} s, on {'the processor' if cpu else 'the graphics card'}.")
		files, found = eval_meaning.attach(folder)
		long = chatdocs.Attached(eval_meaning.README, eval_meaning.documents.read(eval_meaning.README))
		items = found["items"]
		pieces = [piece for item in list(files.values()) + ([] if cpu else [long]) for piece in item.pieces]
		began = time.time()
		numbers = embed([f"{piece.title}\n{piece.text}" for piece in pieces])
		size = sum(len(piece.text) for piece in pieces)
		print(f"{len(pieces)} passages of {size} characters read in {time.time() - began:.1f} s.")
		vector = dict(zip(map(id, pieces), numbers))
		began = time.time()
		asked = dict(zip((item["id"] for item in items), (embed([INSTRUCT + item["ask"]])[0] for item in items)))
		print(f"A question in {1000 * (time.time() - began) / len(items):.0f} ms.")
		if cpu:
			return
		chars = chat.filesShare(reading.CHAT_PASSAGES, eval_meaning.CONTEXT, None)
		for name, which, limit in eval_meaning.settings(files, long):
			missed = {}
			for item in items:
				every = [(one, piece) for one in which(item) for piece in one.pieces]
				texts = [f"{piece.title}\n{piece.text}" for _one, piece in every]
				near = [max(0.0, sum(a * b for a, b in zip(asked[item["id"]], vector[id(piece)]))) for _one, piece in every]
				words = planning.bm25(item["ask"], texts)
				ways = {"today, whole file where it fits": words, "meaning": near, "meaning + today": fused(near, words)}
				if named:
					more = [first + second for first, second in zip(words, planning.bm25(named[item["id"]], texts))]
					ways["the model's words + today"] = more
					ways["all three"] = fused(near, more)
				for way, scores in ways.items():
					missed.setdefault(way, [])
					if not eval_meaning.answers(item, taken(every, texts, scores, chars, limit), files):
						missed[way].append(item["id"])
			print(name + ": missed " + "; ".join(f"{way} {len(ids)}" for way, ids in missed.items()))
	finally:
		engine.terminate()
		engine.wait(20)
		shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
	main()
