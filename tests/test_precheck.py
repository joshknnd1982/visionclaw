# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Every tool that acts on something a model chose says how that is checked before it acts (CLAUDE.md, "Checked before
the step, too, not only after it"). The owner said on 2026-12-05, after text for "the search box" went into a list a
model had chosen: "make visionclaw use its various small to large AI models in a much smarter way which tests and
verifies each step before and after the step is executed."

What is checked, with plain Python; nothing of the real computer is touched:

  1. claw/tools.py: a tool declares its check before the step (precheck=): a named kind its own code does (what the
     model chose held against the user's words; that, and the place read from NVDA now), a function that Registry.call
     runs right before the tool, or "not chosen, because ..." with the reason. A function's check is part of the step:
     the tool does not start until it passed. Where it refuses, the tool does not run, the step fails with the check's
     own sentence, and everything is as it was; where the check itself cannot check, the tool does not run either.
  2. The tools of the add-on that change something and have a field a model fills in are asked of the real registry in
     tests/test_nvda_stub.py (the source cannot tell which fields code fills in). Those that declare nothing yet are
     listed in NOT_YET, each with what its check must hold; a tool on that list that declares one fails this test, so
     that the list only shrinks. The owner asked for them one tool at a time, each with a case that fails on the old
     code; that case is in the tool's own test, mostly tests/test_nvda_stub.py.

Not covered, and said so: whether a declared check is right in every branch of its tool, and anything inside NVDA.

  python tests/test_precheck.py
"""
import ast
import os

import harness
from visionClaw.claw import tools
from visionClaw.claw.tools import Registry, Result, Tool, ToolError

PLUGIN = harness.PLUGIN_DIR
done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


# The tools that change something, have a field a model fills in, and declare no check before the step yet, each with
# what its check must hold what the model chose against. One tool at a time comes off, with a case that fails on the old
# code. Never add a tool here: a new tool declares its check from the start.
NOT_YET = {
	"add_fix": "the item and the name a model wrote, against the user's words and the inspection's findings",
	"add_skill": "the name and the starting words a model wrote, against the user's own words",
	"click_item": "the item a model chose, against the user's own words: today against the step's asked, which a model writes in a plan of its own",
	"create_addon": "the name a model wrote for the add-on, against the user's words",
	"create_helper": "the key and the item a model chose, against the user's words and the listed items",
	"drag_item": "the item and where it is dragged to, against the user's words and the listed items",
	"manage_skill": "the skill a model chose, against the user's words and the skills there are",
	"name_control": "the name a model wrote for the control, against the user's words",
	"open_thing": "the thing a model chose among what find_thing found, against the user's words",
	"press_keys": "the keys a model wrote, against the keys the user's words name and the place read now",
	"ps_keep": "the name a model wrote for the kept script, against the user's words",
	"remove_helper": "the helper or add-on a model chose, against the user's words and what there is",
	"run_command": "the command a model chose among what find_command found, against the user's words",
	"set_setting": "the setting and the value a model chose, against the user's words and what find_setting found",
	"switch_driver": "the driver a model chose, against the user's words and the drivers there are",
	"window_action": "the window a model chose among what list_windows found, against the user's words",
	"work_control": "the item a model chose, against the user's words and the listed items",
}


class _Task:
	pass


def _registry(fn, precheck, readback=None):
	registry = Registry()
	registry.add(Tool("change_it", "change it", fn, {"what": {"type": "string", "description": "what"}},
		changes=True, precheck=precheck, readback=readback))
	return registry


def testDeclarations():
	for kind in (tools.WORDS, tools.PLACE):
		tool = Tool("t", "t", lambda task, **form: "x", changes=True, precheck=kind)
		check(tools.precheckOf(tool) == ("own", kind), f"the kind {kind} is kept")
	tool = Tool("t", "t", lambda task, **form: "x", changes=True, precheck=tools.notChosen("the field only names a file to keep"))
	check(tools.precheckOf(tool) == ("not chosen", "the field only names a file to keep"), "the reason is kept")
	first = lambda task, form: None  # noqa: E731
	tool = Tool("t", "t", lambda task, **form: "x", changes=True, precheck=first)
	check(tools.precheckOf(tool) == ("check", first), "a function is kept")
	check(tools.precheckOf(Tool("t", "t", lambda task, **form: "x", changes=True)) is None, "nothing declared is None")
	for wrong in ("checked", "", 3, tools.STATE):
		try:
			Tool("t", "t", lambda task, **form: "x", changes=True, precheck=wrong)
		except ValueError:
			check(True, "an unknown kind is refused")
		else:
			raise AssertionError(f"{wrong!r} was taken for a check before the step")
	try:
		tools.notChosen("  ")
	except ValueError:
		check(True, "not chosen needs its reason")
	else:
		raise AssertionError("a check that is not needed was declared without a reason")
	# Which fields a model fills in: those code does not fill in from the user's words or from a slot.
	field = {"type": "string", "description": "x"}
	tool = Tool("t", "t", lambda task, **form: "x", {"item": dict(field), "asked": dict(field, auto=True),
		"way": dict(field, auto=lambda part: "x"), "from": dict(field, auto=tools.slot("found"))}, changes=True)
	check(tool.chosen() == ["item"], f"the fields a model fills in: {tool.chosen()}")
	registry = Registry()
	registry.add(Tool("a", "a", lambda task, item: "x", {"item": dict(field)}, changes=True, precheck=tools.WORDS))
	registry.add(Tool("b", "b", lambda task, item: "x", {"item": dict(field)}, changes=True))
	registry.add(Tool("c", "c", lambda task, item: "x", {"item": dict(field)}, looks=True))
	registry.add(Tool("d", "d", lambda task, asked: "x", {"asked": dict(field, auto=True)}, changes=True))
	check(registry.unchecked() == ["b"], "the registry names the tools that change something, have a field a model fills "
		f"in and declare nothing: {registry.unchecked()}")


def testCalls():
	ran, seen = [], []

	def tool(task, what):
		ran.append(what)
		return f"Set {what}."

	def passes(task, form):
		seen.append(dict(form))
	worked, result = _registry(tool, passes).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set x." and ran == ["x"] and seen == [{"what": "x"}],
		"a check that passes adds nothing, runs before the tool, and is given the form")

	del ran[:]

	def refuses(task, form):
		raise ToolError("Nothing was done: the list is no field to type into.")
	task = _Task()
	worked, result = _registry(tool, refuses).call(task, "change_it", {"what": "x"})
	check(not worked and result == "Nothing was done: the list is no field to type into." and not ran,
		"a check that refuses ends the step with its own sentence, and the tool does not run")
	check(tools.lastResult(task).data.get("asItWas") is True, "nothing was done, so everything is as it was")

	def broken(task, form):
		raise RuntimeError("no window")
	task = _Task()
	worked, result = _registry(tool, broken).call(task, "change_it", {"what": "x"})
	check(not worked and not ran and result.startswith("Nothing was done: the check before this step did not work")
		and "RuntimeError" in result and "VisionClaw's log" in result, f"a check that cannot check: nothing is done: {result}")
	check(len(getattr(task, "faultErrors", [])) == 1, "the fault is kept on the task, as a tool's own fault is")

	class Cancelled(Exception):
		pass

	def stopped(task, form):
		raise Cancelled()
	try:
		_registry(tool, stopped).call(_Task(), "change_it", {"what": "x"})
	except Cancelled:
		check(not ran, "a stop during the check is passed on, and the tool does not run")
	else:
		raise AssertionError("a stop during the check was swallowed")

	# Before and after: the check runs first, then the tool, then the look.
	order = []
	registry = _registry(lambda task, what: order.append("tool") or "Set.", lambda task, form: order.append("before"),
		lambda task, form, text: order.append("after"))
	worked, result = registry.call(_Task(), "change_it", {"what": "x"})
	check(worked and order == ["before", "tool", "after"], f"checked before the step and looked at after it: {order}")
	del order[:]
	registry = _registry(lambda task, what: order.append("tool") or "Set.", refuses, lambda task, form, text: order.append("after"))
	worked, result = registry.call(_Task(), "change_it", {"what": "x"})
	check(not worked and order == [], "after a check that refused there is nothing to look at again")

	worked, result = _registry(tool, tools.PLACE).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set x.", "a tool whose own code checks is left as it is")
	worked, result = _registry(tool, tools.notChosen("the field decides nothing")).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set x.", "a declared reason changes nothing the user hears")
	worked, result = _registry(lambda task, what: Result("Set.", {"value": 1}), passes).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set.", "a Result goes on as before after a check that passed")


def scan():
	"""Every tool the add-on registers with changes=True, read from its source: {name: whether it declares precheck=}."""
	found = {}
	for folder, _dirs, files in os.walk(PLUGIN):
		for name in files:
			if not name.endswith(".py"):
				continue
			path = os.path.join(folder, name)
			with open(path, encoding="utf-8") as f:
				source = f.read()
			if "add(" not in source and "Tool(" not in source:
				continue
			for node in ast.walk(ast.parse(source)):
				if not isinstance(node, ast.Call) or not node.args or not isinstance(node.args[0], ast.Constant):
					continue
				called = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
				if called not in ("add", "Tool") or not isinstance(node.args[0].value, str):
					continue
				keywords = {k.arg: k.value for k in node.keywords if k.arg}
				if "changes" in keywords and getattr(keywords["changes"], "value", None) is True:
					found[node.args[0].value] = "precheck" in keywords
	return found


def testEveryTool():
	found = scan()
	check(len(found) >= 70, f"the tools that change something were all found ({len(found)})")
	early = sorted(name for name in NOT_YET if found.get(name))
	check(not early, f"these declare a check before the step now and must come off NOT_YET: {early}")
	gone = sorted(name for name in NOT_YET if name not in found)
	check(not gone, f"these are on NOT_YET but are no tool that changes something: {gone}")
	for name, reason in NOT_YET.items():
		check(len(reason.split()) >= 6, f"{name} needs to say on NOT_YET what its check must hold")
	# The first tools that declare: typing, where the rule began.
	for name in ("type_text", "fill_field"):
		check(found.get(name) is True, f"{name} declares its check before the step")


def main():
	testDeclarations()
	testCalls()
	testEveryTool()
	print(f"{done[0]} checks")
	print("OK")


if __name__ == "__main__":
	main()
