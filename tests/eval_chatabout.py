# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Whether a question typed beside a very long attached file is taken to be about that file (chatdocs.aboutFiles), by
plain code: python tests/eval_chatabout.py [chat-about-held] [-v]. No model is run. general: the answer must be the model's
own; file: it is held against the file. Each general question is asked beside each long file alone and beside both."""
import builtins
import json
import os
import sys
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw.claw import chat, chatdocs, documents, reading  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LONG = {"guide": os.path.join(ROOT, "README.md"),
	"dev": os.path.join(ROOT, "addon", "globalPlugins", "visionClaw", "claw", "shipped", "guides", "nvda-developer-guide.md")}
CONTEXT = 16384


def about(files, question):
	given = chatdocs.relevant(files, question, chat.filesShare(reading.CHAT_PASSAGES, CONTEXT, None),
		fallback=chatdocs.refersToFile(question))
	return chatdocs.aboutFiles(question, given)


def main():
	sys.stdout.reconfigure(errors="replace")
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")] or ["chat-about"]
	files = {key: chatdocs.Attached(path, documents.read(path)) for key, path in LONG.items()}
	for name in names:
		with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
			data = json.load(f)
		for label, which in (("guide", ["guide"]), ("dev", ["dev"]), ("both", ["guide", "dev"])):
			beside = [files[key] for key in which]
			wrong = [ask for ask in data["general"] if about(beside, ask)]
			lost = [ask for key, ask in data["file"] if key in which and not about(beside, ask)]
			mine = sum(1 for key, _ask in data["file"] if key in which)
			print(f"{name}, beside {label}: general questions left to the model {len(data['general']) - len(wrong)} of "
				f"{len(data['general'])}; questions about the file held against it {mine - len(lost)} of {mine}")
			if "-v" in sys.argv:
				for ask in wrong:
					print("   taken for the file's:", ask)
				for ask in lost:
					print("   not taken for the file's:", ask)


if __name__ == "__main__":
	main()
