# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Whether a model already on the computer closes the gap tests/eval_meaning.py measures, by naming other words a document may
use for what a question asks (idea 21 of docs/PLAN-chatbot.md, Group 8c). For each question of tests/eval/chat-meaning-held.json
the model is asked once, in one small form, for other words; the passages are then ranked by the words of the question and
those words together, and the same settings are counted. Only a measurement: nothing of VisionClaw does this.

	python -u tests/live_meaning.py MODELS_FOLDER MODELID
"""
import os
import shutil
import sys
import tempfile
import time

import eval_meaning
import harness
from visionClaw.claw import catalog, chat, chatdocs, llm as llmModule, mmr, planning, prompts, reading, runtime
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION

SYSTEM = (
	"The user asks a question about documents. Name other words and short phrases that a document may use for the things the "
	"question speaks of: more formal words, words that mean the same, and the words the answer itself is likely to hold. "
	"Do not answer the question.")
SCHEMA = {
	"type": "object", "properties": {"words": {"type": "array", "items": {"type": "string", "maxLength": 40},
		"minItems": 4, "maxItems": 12}}, "required": ["words"], "additionalProperties": False}


def ranked(files, question, words, chars, limit):
	"""chatdocs.relevant's choice, with the model's words beside the question's."""
	everything = [(item, piece) for item in files for piece in item.pieces]
	total = sum(len(piece.text) + len(piece.title) + 24 for _item, piece in everything)
	if total <= chars and limit is None:
		return [chatdocs.Given(1, item, piece) for item, piece in everything]
	texts = [f"{piece.title}\n{piece.text}" for _item, piece in everything]
	scores = [first + second for first, second in zip(planning.bm25(question, texts), planning.bm25(words, texts))]
	fitting = [at for at in range(len(texts)) if scores[at] > 0]
	found, used = [], 0
	for place in mmr.order([scores[at] for at in fitting], [everything[at][1].text for at in fitting]):
		item, piece = everything[fitting[place]]
		cost = len(piece.text) + len(piece.title) + 24
		if found and used + cost > chars or limit is not None and len(found) >= limit:
			break
		found.append(chatdocs.Given(1, item, piece))
		used += cost
	return found


def main():
	sys.stdout.reconfigure(errors="replace")
	modelsFolder, modelId = sys.argv[1:3]
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, catalog.Catalog(modelsFolder), lambda: chosen)
	llm = llmModule.LLM(rt, taskModule.Task("other words"))
	folder = tempfile.mkdtemp(prefix="vc-livemeaning-")
	try:
		files, found = eval_meaning.attach(folder)
		long = chatdocs.Attached(eval_meaning.README, eval_meaning.documents.read(eval_meaning.README))
		names = ", ".join(one.name for one in files.values())
		took, words = [], {}
		for item in found["items"]:
			began = time.time()
			answer = llm.json(VISION, prompts.IDENTITY + "\n" + SYSTEM,
				f"The documents: {names}\n\nThe question: {item['ask']}", SCHEMA, maxTokens=160)
			took.append(time.time() - began)
			words[item["id"]] = " ".join(answer.get("words") or [])
			print(f"{item['id']} {item['ask']}\n     {', '.join(answer.get('words') or [])}")
		took.sort()
		print(f"\nAsked in {took[len(took) // 2]:.1f} s (middle), {took[-1]:.1f} s at most.")
		chars = chat.filesShare(reading.CHAT_PASSAGES, eval_meaning.CONTEXT, None)
		for name, which, limit in eval_meaning.settings(files, long):
			missed = [item for item in found["items"] if not eval_meaning.answers(
				item, ranked(which(item), item["ask"], words[item["id"]], chars, limit), files)]
			print(f"{name}: missed {len(missed)} of {len(found['items'])}: " + ", ".join(item["id"] for item in missed))
	finally:
		shutil.rmtree(folder, ignore_errors=True)
		rt.shutdown() if hasattr(rt, "shutdown") else rt.stop()


if __name__ == "__main__":
	main()
