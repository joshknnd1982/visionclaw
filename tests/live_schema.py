# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Asks the bundled engine, with a real model, which shapes of a form it enforces: a choice among whole forms
(anyOf, oneOf), a fixed value (const), a list of allowed answers together with a longest length, a pattern, a list
with a least and a most, a form inside a form. For each shape it says whether the engine took the form, and whether
what the model wrote fits it. Later work rests on this (docs/skillschain/07-smallclaw-core-upgrades.md, item 15: one
call that chooses an ability and fills in its own fields); never write from memory what the engine accepts.

  python -u tests/live_schema.py MODELS [visionId] [coderId]

MODELS: the folder of the models, as for tests/live_orchestrator.py. Needs the engine and a model on this computer;
changes nothing. Not part of run_all.py.
"""
import json
import sys
import time

import harness
import live_orchestrator as live
from visionClaw.claw import runtime
from visionClaw.claw.catalog import VISION

SYSTEM = "You fill in one small form. Answer with the JSON form only."
SEARCH = {"type": "object", "properties": {
	"ability": {"const": "search_text"}, "words": {"type": "string", "maxLength": 40}, "folder": {"type": "string", "maxLength": 60}},
	"required": ["ability", "words", "folder"], "additionalProperties": False}
LIST = {"type": "object", "properties": {
	"ability": {"const": "list_files"}, "folder": {"type": "string", "maxLength": 60}},
	"required": ["ability", "folder"], "additionalProperties": False}
COUNT = {"type": "object", "properties": {
	"ability": {"const": "count_lines"}, "file": {"type": "string", "maxLength": 60}},
	"required": ["ability", "file"], "additionalProperties": False}


def fitsOne(found, shapes):
	"""Whether an answer is exactly one of the forms: its ability, and that form's fields and no others."""
	for shape in shapes:
		if found.get("ability") == shape["properties"]["ability"]["const"]:
			return set(found) == set(shape["required"])
	return False


CASES = (
	("anyOf over three whole forms", "The user asked: find the lines that mention NVDA in the folder notes.",
		{"anyOf": [SEARCH, LIST, COUNT]}, lambda found: fitsOne(found, (SEARCH, LIST, COUNT)) and found["ability"] == "search_text"),
	("anyOf, the second form is the one that fits", "The user asked: list the files in the folder downloads.",
		{"anyOf": [SEARCH, LIST, COUNT]}, lambda found: fitsOne(found, (SEARCH, LIST, COUNT)) and found["ability"] == "list_files"),
	("oneOf over three whole forms", "The user asked: how many lines has the file todo.txt.",
		{"oneOf": [SEARCH, LIST, COUNT]}, lambda found: fitsOne(found, (SEARCH, LIST, COUNT)) and found["ability"] == "count_lines"),
	("const for one field", "Fill in the form.",
		{"type": "object", "properties": {"kind": {"const": "fixed"}, "why": {"type": "string", "maxLength": 30}}, "required": ["kind", "why"]},
		lambda found: found.get("kind") == "fixed"),
	("a list of allowed answers together with a longest length", "The user asked: turn the typing echo off.",
		{"type": "object", "properties": {"value": {"type": "string", "enum": ["on", "off"], "maxLength": 10}}, "required": ["value"]},
		lambda found: found.get("value") == "off"),
	("anyOf inside one field: one of two words, or a number", "The user asked: set the speech rate to 70.",
		{"type": "object", "properties": {"value": {"anyOf": [{"type": "string", "enum": ["on", "off"]}, {"type": "integer"}]}}, "required": ["value"]},
		lambda found: found.get("value") == 70),
	("a pattern", "The user asked: make it 10 faster. Write the change as a number with + or - in front.",
		{"type": "object", "properties": {"value": {"type": "string", "pattern": "^[+-][0-9]{1,3}$"}}, "required": ["value"]},
		lambda found: found.get("value") == "+10"),
	("a list of two to three allowed names", "The user asked: read the files a.txt and b.txt. The files here are a.txt, b.txt, c.txt.",
		{"type": "object", "properties": {"files": {"type": "array", "items": {"type": "string", "enum": ["a.txt", "b.txt", "c.txt"]},
			"minItems": 2, "maxItems": 3}}, "required": ["files"]},
		lambda found: found.get("files") == ["a.txt", "b.txt"]),
	("a form inside a form", "The user asked: find NVDA in the folder notes.",
		{"type": "object", "properties": {"choice": {"type": "string", "enum": ["search", "list"]},
			"fields": {"type": "object", "properties": {"words": {"type": "string", "maxLength": 40}}, "required": ["words"]}},
			"required": ["choice", "fields"]},
		lambda found: found.get("choice") == "search" and isinstance(found.get("fields"), dict) and "words" in found["fields"]),
)


def main():
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	chosen = {"backend": "auto", "visionModel": sys.argv[2] if len(sys.argv) > 2 else "",
		"coderModel": sys.argv[3] if len(sys.argv) > 3 else ""}
	cat = live.OneModelCatalog(folder, harness.visionMateData())
	if not cat.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	took = fitted = 0
	try:
		print(f"Model: {(rt.entry(VISION) or {}).get('id')}")
		for name, user, schema, fits in CASES:
			options = {"response_format": {"type": "json_schema", "json_schema": {"name": "form", "strict": True, "schema": schema}},
				"temperature": 0}
			messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user + "\nAnswer with the JSON form only."}]
			started = time.time()
			info = {}
			try:
				# As VisionClaw asks for a form (llm.LLM._ask): raw, so that nothing is filtered out of the answer.
				answer = rt.chat(VISION, messages, 120, options=options, raw=True, info=info)
			except Exception as e:
				print(f"REFUSED  {name}: {type(e).__name__}: {str(e)[:300]}")
				continue
			took += 1
			try:
				found = json.loads(answer)
				ok = isinstance(found, dict) and bool(fits(found))
			except ValueError:
				found, ok = None, False
			fitted += ok
			print(f"{'fits    ' if ok else 'TAKEN, but the answer does not fit'}  {name} ({time.time() - started:.1f} s, "
				f"ended because: {info.get('finish')}): {answer!r}")
	finally:
		rt.stop()
	print(f"\nThe engine took {took} of {len(CASES)} forms; the answer fitted {fitted} of them.")


if __name__ == "__main__":
	main()
