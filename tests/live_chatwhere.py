# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Where a real model says an answer is to be looked for, with files attached (claw/chatdo.unsureWhere, Phase 9 of
docs/PLAN-chatbot.md):

	python -u tests/live_chatwhere.py MODELS modelId

Questions in other words than their file's (tests/eval/chat-meaning-held.json and chat-meaning-held2.json, those plain code
does not take for the file's) must be looked for in the file; the general questions of tests/eval/chat-about.json and
chat-about-held.json, each beside a file of those sets, somewhere else. Nothing goes online and nothing is changed.
"""
import builtins
import json
import os
import random
import shutil
import sys
import tempfile
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import eval_chatdo  # noqa: E402
import eval_meaning  # noqa: E402
from visionClaw.claw import catalog, chatdo, prompts, runtime  # noqa: E402
from visionClaw.claw import task as taskModule  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402
from visionClaw.claw.llm import LLM  # noqa: E402

EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, modelId = sys.argv[1], sys.argv[2]
	cat = catalog.Catalog(folder)
	entry = cat.get(modelId)
	if entry is None or not cat.isInstalled(entry):
		sys.exit(f"The model {modelId} is not in {folder}.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: {"backend": "auto", "visionModel": modelId, "coderModel": modelId})
	llm = LLM(rt, taskModule.Task("where"))
	tools = eval_chatdo.registry()

	def where(message, files, computer=False):
		return chatdo.whereIs(llm.json(
			VISION, prompts.IDENTITY + "\n" + chatdo.whereSystem(computer), chatdo.whereQuestion(message, files),
			chatdo.whereSchema(computer), maxTokens=24))

	work = tempfile.mkdtemp(prefix="vc-livechatwhere-")
	try:
		attached, right, asked = [], 0, 0
		for name in ("chat-meaning-held", "chat-meaning-held2"):
			files, found = eval_meaning.attach(work, name)
			attached += list(files.values())
			for item in found["items"]:
				beside = [files[item["doc"]]]
				way = chatdo.route(item["ask"], beside, tools, setting="auto")
				web = way.detail if way.kind == chatdo.SEARCH else None
				if not chatdo.unsureWhere(item["ask"], web, way):
					continue
				asked += 1
				got = where(item["ask"], beside, way.kind == chatdo.LOOK)
				right += got == chatdo.IN_FILES
				if got != chatdo.IN_FILES:
					print(f"MISS {beside[0].name}: {item['ask']} -> {got}", flush=True)
		print(f"{right} of {asked} questions in other words than their file's are looked for in the file")
		random.seed(3)
		general = 0
		questions = []
		for name in ("chat-about", "chat-about-held"):
			with open(os.path.join(EVAL, f"{name}.json"), encoding="utf-8") as handle:
				questions += json.load(handle)["general"]
		for question in questions:
			beside = random.choice(attached)
			got = where(question, [beside])
			general += got == chatdo.ELSEWHERE
			if got != chatdo.ELSEWHERE:
				print(f"MISS general, beside {beside.name}: {question} -> {got}", flush=True)
		print(f"{general} of {len(questions)} general questions are looked for somewhere else")
	finally:
		rt.stop()
		shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()
