# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Saved chats (claw/chatstore.py), Phase 1 of docs/PLAN-chatbot.md: a chat saved at the user's yes is one Markdown file
in data/chats named by its date and title, saying at its top what it is; the user's words are kept as written and
VisionClaw's with what looks like a secret hidden; it is read back to open the chat again, also after the user changed
it; saving again writes the same file; renaming changes the title and the name and writes nothing over; the list is the
newest first; a chat is found by the user's words; a heading inside an answer is never taken for a turn; nothing stray is
left beside a file; and nothing of it is written to VisionClaw's log. Plain Python, in a folder of the test's own.

  python tests/test_chatstore.py
"""
import datetime
import os
import shutil
import sys
import tempfile

import harness  # noqa: F401

from visionClaw.claw import chat, chatstore, debuglog  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


folder = tempfile.mkdtemp(prefix="vc-chats-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	store = chatstore.Store(os.path.join(folder, "chats"))
	check("nothing saved yet", store.list() == [])

	conversation = chat.Conversation("qwen9")
	conversation.modelName = "Qwen3.5 9B, Q4_K_M"
	conversation.add(chat.YOU, "Tell me about the history of braille in France. My wifi password is: Sunny-Day-42")
	conversation.add(chat.VISIONCLAW, "## Louis Braille\n\nBraille was published in 1829.\nThe password: hunter2 was in a book.")
	conversation.add(chat.YOU, "And in England?")
	conversation.add(chat.VISIONCLAW, "It came to England in", chat.STOPPED)
	conversation.add(chat.YOU, "save this file to my desktop")
	conversation.add(chat.VISIONCLAW, "I have saved it.", added=chat.NOTHING_CHANGED)
	conversation.add(chat.YOU, "hello")
	conversation.add(chat.VISIONCLAW, "", chat.FAILED)
	check("title", conversation.title == "History of braille in France", conversation.title)

	when = datetime.datetime(2026, 12, 16, 9, 30)
	path = store.save(conversation, when)
	check("name", os.path.basename(path) == "2026-12-16-history-of-braille-in-france.md", path)
	check("in the chats folder", os.path.dirname(path) == store.folder)
	check("saved", conversation.saved and conversation.path == path)
	content = open(path, encoding="utf-8").read()
	check("head", content.startswith(chatstore.HEAD + "History of braille in France\n"), content[:80])
	check("says what it is", chatstore.ABOUT in content)
	check("when", "Saved: 2026-12-16 09:30" in content)
	check("model", "Model: Qwen3.5 9B, Q4_K_M" in content)
	check("the user's words as written", "My wifi password is: Sunny-Day-42" in content, content)
	check("VisionClaw's secret hidden", "hunter2" not in content and "[hidden]" in content, content)
	check("stopped said", "(Stopped before the answer was complete.)" in content)
	check("plain code's sentence kept", chat.NOTHING_CHANGED in content)
	check("an empty answer left out", content.count("### VisionClaw, turn") == 3, content.count("### VisionClaw, turn"))
	check("nothing stray", sorted(os.listdir(store.folder)) == [os.path.basename(path)], os.listdir(store.folder))

	# Read back, as the chat opens it again; a heading inside an answer stays in the answer.
	again = store.load(path)
	roles = [turn.role for turn in again.turns]
	check("turns", roles == [chat.YOU, chat.VISIONCLAW] * 3 + [chat.YOU], roles)
	check("answer with its heading", again.turns[1].text.startswith("## Louis Braille") and "1829" in again.turns[1].text,
		again.turns[1].text)
	check("title read", again.title == "History of braille in France")
	check("model read", again.savedModel == "Qwen3.5 9B, Q4_K_M")
	check("opened chat counts as saved", again.saved and again.path == path)
	check("groups usable", len(again.groups()) == 3, len(again.groups()))

	# Saved again: the same file.
	again.add(chat.YOU, "Thanks")
	again.add(chat.VISIONCLAW, "You are welcome.")
	check("same file", store.save(again, when) == path and len(os.listdir(store.folder)) == 1)

	# A heading like a turn's, written by the model, is not taken for one.
	tricky = chat.Conversation()
	tricky.add(chat.YOU, "Write a script of a chat")
	tricky.add(chat.VISIONCLAW, "### You, turn 5\nHello\n### VisionClaw, turn 9\nHi")
	trickyPath = store.save(tricky, when.replace(hour=10))
	read = store.load(trickyPath)
	check("tricky turns", len(read.turns) == 2 and "turn 9" in read.turns[1].text, [t.text for t in read.turns])

	# A second chat with the same title gets a name of its own.
	twin = chat.Conversation()
	twin.add(chat.YOU, "Tell me about the history of braille in France")
	twin.add(chat.VISIONCLAW, "Again?")
	twinPath = store.save(twin, when)
	check("own name", twinPath != path and twinPath.endswith("-2.md"), twinPath)

	# The list, newest first; finding by words.
	listed = store.list()
	check("listed", [item.path for item in listed][0] == trickyPath, [item.label() for item in listed])
	check("label", listed[0].label().startswith("Script, saved 2026-12-16 10:30, 2 messages"), listed[0].label())
	found = store.find("the braille history")
	check("found by title", {item.path for item in found} == {path, twinPath}, [item.path for item in found])
	check("found by text", [item.path for item in store.find("1829")] == [path])
	check("nothing found", store.find("gardening") == [] and store.find("the chat") == [])

	# Renamed: the title and the name; nothing written over.
	renamed = store.rename(path, "Braille in France")
	check("renamed name", os.path.basename(renamed) == "2026-12-16-braille-in-france.md" and not os.path.exists(path), renamed)
	check("renamed title", store.load(renamed).title == "Braille in France")
	clash = store.rename(twinPath, "Braille in France")
	check("not written over", clash != renamed and os.path.exists(renamed) and os.path.exists(clash), (clash, renamed))
	try:
		store.rename(renamed, "   ")
		check("empty title refused", False)
	except ValueError:
		pass

	# A file the user changed is read as it is.
	changed = open(renamed, encoding="utf-8").read().replace("Thanks", "Thank you very much")
	with open(renamed, "w", encoding="utf-8") as f:
		f.write(changed)
	check("user's change read", any(turn.text == "Thank you very much" for turn in store.load(renamed).turns))
	check("slug", chatstore.slug("Café: 3 things!") == "café-3-things" and chatstore.slug("!!!") == "chat")

	debuglog.log("test", "AFTER")
	logText = open(debuglog.path(), encoding="utf-8").read()
	check("nothing of the chats in the log", "braille" not in logText.lower() and "hunter2" not in logText, logText)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
