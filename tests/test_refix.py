# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The second look after accessibility fixes are made (claw/audit.py: fixHolds, otherRules, checkedText; docs/PLAN-small-steps.md,
S5). The owner asked on 2026-12-04 that the fixes made from a deep inspection be checked, not only that their add-on runs:
the same page or window is read again, plain code says for each fix whether what it was made for is gone, and where it
is not, the next way is tried, each checked. Plain Python with made-up controls; NVDA's side is in tests/test_nvda_stub.py."""

import harness  # noqa: F401
from visionClaw.claw import audit, fixes


def button(ident="", cls=(), name="", tag="button", src=""):
	return {"role": "BUTTON", "name": name, "ident": ident, "cls": list(cls), "tag": tag, "src": src}


# What a fix that was made shows in a new reading.
closeRule = fixes.cleanRule({"role": "BUTTON", "ident": "closeBtn"})
nameFix = {"kind": fixes.NAME, "rule": closeRule, "label": "Close", "keys": []}
assert audit.fixHolds(nameFix, [button("closeBtn", name="Close")]) == (audit.HOLDS, 1, 0)
assert audit.fixHolds(nameFix, [button("closeBtn"), button("other", name="Other")]) == (audit.STILL, 1, 1)
assert audit.fixHolds(nameFix, [button("elsewhere")]) == (audit.GONE, 0, 0)
assert audit.fixHolds(nameFix, []) == (audit.GONE, 0, 0)
pressFix = {"kind": fixes.PRESS, "rule": fixes.cleanRule({"role": "BUTTON", "names": ["like"]}), "label": "Like",
	"keys": ["NVDA+alt+2"]}
assert audit.fixHolds(pressFix, [button("x", name="Like")]) == (audit.HOLDS, 1, 0)
assert audit.fixHolds(pressFix, [button("x", name="Share")])[0] == audit.GONE

# Other facts of the code that find exactly the same controls, the surest first; never the rule used, never one that
# finds anything else.
first = button("closeBtn", cls=("btn", "btn-close"))
second = button("menuBtn", cls=("btn", "btn-menu"))
reading = [first, second, button("", cls=("btn", "btn-close"), name="Close too")]
# The class names find a named control too, so only... nothing is left but the id, which was used.
assert audit.otherRules([first], closeRule, reading) == []
reading = [first, second]
assert audit.otherRules([first], closeRule, reading) == [fixes.cleanRule({"role": "BUTTON", "cls": ["btn-close"], "tag": "button"})]
# A control with a picture's file as well: the file comes before the class names.
pictured = button("playBtn", cls=("icon-play",), src="play.svg")
assert audit.otherRules([pictured], fixes.cleanRule({"role": "BUTTON", "ident": "playBtn"}), [pictured, second]) == [
	fixes.cleanRule({"role": "BUTTON", "src": "play.svg"}),
	fixes.cleanRule({"role": "BUTTON", "cls": ["icon-play"], "tag": "button"})]
# Two controls a name fix was made for: a rule must find both, and nothing more.
twin = button("", cls=("btn-close",))
one = button("closeBtn", cls=("btn-close",))
assert audit.otherRules([one, twin], fixes.cleanRule({"role": "BUTTON", "cls": ["btn-close"], "tag": "button"}),
	[one, twin]) == []  # the id finds one of them only
assert audit.otherRules([], closeRule, reading) == []

# The sentences: every fix shows; one did not, and was tried with another fact; one could not be told.
assert audit.checkedText("page", [(nameFix, audit.HOLDS, 1, 0)]) == "VisionClaw read the page again: every name shows."
assert audit.checkedText("window", [(nameFix, audit.HOLDS, 1, 0), (pressFix, audit.HOLDS, 1, 0)]) == (
	"VisionClaw read the window again: every name shows, and every key finds its control.")
assert audit.checkedText("page", [(pressFix, audit.HOLDS, 1, 0)]) == "VisionClaw read the page again: every key finds its control."
said = audit.checkedText("page", [(nameFix, audit.STILL, 2, 2), (pressFix, audit.GONE, 0, 0)])
assert said.startswith("VisionClaw read the page again: 0 of the 2 fixes show.") and "The name Close did not show on 2 controls" in said
assert "The key NVDA+alt+2, which presses Like, could not be checked: nothing it is for is in the page now." in said and said.endswith("press NVDA+Shift+Alt+B."), said
other = fixes.cleanRule({"role": "BUTTON", "cls": ["btn-close"], "tag": "button"})
said = audit.checkedText("page", [(nameFix, audit.STILL, 1, 1)], [(nameFix, other, audit.HOLDS)])
assert "Tried the name Close with another fact of the page's code, and now it shows." in said and "NVDA+Shift+Alt+B" not in said
said = audit.checkedText("window", [(nameFix, audit.STILL, 1, 1)], [(nameFix, other, audit.STILL), (nameFix, other, None)])
assert "and it still did not show." in said and "but it was not made." in said and "NVDA+Shift+Alt+B" in said, said
assert audit.checkedText("page", []) == ""

print("OK")
