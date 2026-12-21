# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Search by meaning through the chat with the real models (Group 8c, idea 21 of docs/PLAN-chatbot.md): the add-on's own
meaningfinder.Finder with Qwen3-Embedding 0.6B on the processor, and a real chat model that answers. The four documents of
tests/eval/chat-meaning-held2.json and VisionClaw's README, a long one, are attached; every fourth question of the set is asked with the
search by meaning and without it. Plain code says whether the passage that answers was handed to the model; the answers are
there to be read. Then two messages about something else; with --general only such messages, more of them, with it. Everything in a folder of the script's own, deleted at the end.

	python -u tests/live_meaning_chat.py MODELS_FOLDER MODELID MEANING_FOLDER [--general]   (the folder that holds qwen3-embedding-0.6b)
"""
import os
import shutil
import sys
import tempfile
import time
import types

import eval_meaning
import harness

from live_chatphotos import Speaker, send  # noqa: E402
from visionClaw import chattools, meaningfinder  # noqa: E402
from visionClaw.claw import busy, catalog, chatdocs, debuglog, meaning, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402

GENERAL = ("why do we dream?", "tell me a joke", "how do I learn to play the piano?", "what is a black hole?", "how do I bake sourdough bread?",
	"who wrote Moby Dick?", "give me three tips for a job interview", "what does the key NVDA+T do?")


def main():
	if len(sys.argv) < 4:
		print(__doc__)
		sys.exit(2)
	sys.stdout.reconfigure(errors="replace")
	root = tempfile.mkdtemp(prefix="vc-live-meaning-")
	debuglog.start(os.path.join(root, "logs"), debuglog.DETAILED)
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": sys.argv[2], "coderModel": sys.argv[2]}
	models = catalog.Catalog(sys.argv[1])
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: chosen, logPaths={})
	plugin = types.SimpleNamespace(
		models=models, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=root,
		workDir=os.path.join(root, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	try:
		files, found = eval_meaning.attach(os.path.join(root, "docs"), "chat-meaning-held2")
		long = chatdocs.Attached(eval_meaning.README, eval_meaning.documents.read(eval_meaning.README))
		general = "--general" in sys.argv
		items = [] if general else found["items"][::4]
		finder = meaningfinder.Finder(lambda: harness.ENGINE_DIR, meaning.Store(sys.argv[3]))
		print("the model is here:", finder.ready())
		held = []
		relevant = chatdocs.relevant

		def watching(*args, **kwargs):
			held[:] = relevant(*args, **kwargs)
			return list(held)
		chatdocs.relevant = watching
		for withIt in (True,) if general else (True, False):
			session = chattools.Session(plugin, lambda text: None, Speaker, lambda function, *a: function(*a), model=sys.argv[2])
			session.finder = finder if withIt else None
			session.files = chatdocs.numbered(list(files.values()) + [long])
			if withIt:
				began = time.time()
				session.meaningSoon()
				session._meaningThread.join(400)
				pieces = sum(len(one.pieces) for one in session.files)
				print(f"{pieces} passages read in {time.time() - began:.0f} s on the processor; left: "
					f"{sum(len(meaningfinder._missing(one)) for one in session.files)}; broken: {session._meaningBroken}")
			got = 0
			print(f"\n=== {'With' if withIt else 'Without'} search by meaning ===")
			for item in items:
				held[:] = []
				_text, took = send(session, item["ask"])
				right = eval_meaning.answers(item, held, files)
				got += right
				print(f"{'ok  ' if right else 'MISS'} {item['ask']}   ({took:.1f} s)\n     {' '.join(session.conversation.turns[-1].shown().split())[:300]}")
			print(f"the passage that answers was given for {got} of {len(items)}")
			for message in GENERAL if general else GENERAL[:2]:
				held[:] = []
				_text, took = send(session, message)
				print(f"{message}: {len(held)} passages, {took:.1f} s: {' '.join(session.conversation.turns[-1].shown().split())[:200]}")
	finally:
		rt.shutdown() if hasattr(rt, "shutdown") else rt.stop()
		debuglog.stop()
		shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
	main()
