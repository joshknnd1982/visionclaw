# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an equation from a document read as one line of plain text by plain code: Word's and PowerPoint's
# equations (Office Math, OMML) and LibreOffice's (MathML). A fraction is (a)/(b), a power x^(2), a root sqrt(x), a
# sum "sum from i=1 to n of". The equation's own XML is kept beside it, so that Phase 3 of docs/PLAN-chatbot.md can
# make MathML and LaTeX of it and have NVDA's MathCAT speak it. No NVDA imports.

from xml.etree import ElementTree

from .safezip import localName

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MATHML = "http://www.w3.org/1998/Math/MathML"
_NARY = {"∑": "sum", "∏": "product", "∫": "integral", "∬": "double integral", "∭": "triple integral", "∮": "contour integral",
	"⋃": "union", "⋂": "intersection"}


def _group(text):
	"""A part put in brackets where it is more than one plain thing, so that the line keeps its meaning."""
	text = text.strip()
	if len(text) <= 1 or text.isalnum() or (text.startswith("(") and text.endswith(")") and text.count("(") == 1):
		return text
	return f"({text})"


def _children(node, name):
	return [child for child in node if localName(child.tag) == name]


def _child(node, name):
	for child in node:
		if localName(child.tag) == name:
			return child
	return None


def _val(node, path, default=""):
	"""The m:val of a property such as naryPr/chr."""
	here = node
	for name in path.split("/"):
		here = _child(here, name) if here is not None else None
	return here.get(f"{{{M}}}val", default) if here is not None else default


def ommlText(node):
	"""An OMML element (oMathPara, oMath or any part of one) as one line of text."""
	name = localName(node.tag)
	if name == "t":
		return node.text or ""
	if name in ("rPr", "ctrlPr", "fPr", "radPr", "naryPr", "sSupPr", "sSubPr", "sSubSupPr", "dPr", "funcPr", "accPr",
			"barPr", "limLowPr", "limUppPr", "eqArrPr", "mPr", "boxPr", "groupChrPr", "borderBoxPr", "oMathParaPr", "sPrePr"):
		return ""
	part = lambda child: ommlText(_child(node, child)) if _child(node, child) is not None else ""  # noqa: E731
	if name == "f":
		return f"{_group(part('num'))}/{_group(part('den'))}"
	if name == "sSup":
		return f"{part('e')}^{_group(part('sup'))}"
	if name == "sSub":
		return f"{part('e')}_{_group(part('sub'))}"
	if name == "sSubSup":
		return f"{part('e')}_{_group(part('sub'))}^{_group(part('sup'))}"
	if name == "sPre":
		return f"_{_group(part('sub'))}^{_group(part('sup'))} {part('e')}"
	if name == "rad":
		degree = part("deg").strip()
		if degree and _val(node, "radPr/degHide") not in ("1", "on", "true"):
			return f"root {degree} of {_group(part('e'))}"
		return f"sqrt({part('e').strip()})"
	if name == "nary":
		symbol = _val(node, "naryPr/chr", "∫")
		said = _NARY.get(symbol, symbol)
		low, high = part("sub").strip(), part("sup").strip()
		text = said
		if low:
			text += f" from {low}"
		if high:
			text += f" to {high}"
		return f"{text} of {part('e')}"
	if name == "d":
		begin = _val(node, "dPr/begChr", "(")
		end = _val(node, "dPr/endChr", ")")
		separator = _val(node, "dPr/sepChr", ",")
		inner = f"{separator} ".join(ommlText(child) for child in _children(node, "e"))
		return f"{begin}{inner}{end}"
	if name == "func":
		return f"{part('fName')}{_group(part('e')) if not part('e').startswith('(') else part('e')}"
	if name in ("limLow", "limUpp"):
		return f"{part('e')}_{_group(part('lim'))}" if name == "limLow" else f"{part('e')}^{_group(part('lim'))}"
	if name == "eqArr":
		return "; ".join(ommlText(child) for child in _children(node, "e"))
	if name == "m":
		rows = []
		for row in _children(node, "mr"):
			rows.append(", ".join(ommlText(child) for child in _children(row, "e")))
		return "[" + "; ".join(rows) + "]"
	if name == "oMathPara":
		return "; ".join(ommlText(child) for child in _children(node, "oMath"))
	return "".join(ommlText(child) for child in node)


def mathmlText(node):
	"""A MathML element as one line of text. A LibreOffice formula's own StarMath line is not used: it is
	LibreOffice's language, and the MathML is what the formula is."""
	name = localName(node.tag)
	kids = [child for child in node if localName(child.tag) not in ("annotation", "annotation-xml")]
	if name in ("mi", "mn", "mo", "mtext", "ms"):
		return "".join(node.itertext()).strip()
	if name == "mfrac" and len(kids) >= 2:
		return f"{_group(mathmlText(kids[0]))}/{_group(mathmlText(kids[1]))}"
	if name == "msup" and len(kids) >= 2:
		return f"{mathmlText(kids[0])}^{_group(mathmlText(kids[1]))}"
	if name == "msub" and len(kids) >= 2:
		return f"{mathmlText(kids[0])}_{_group(mathmlText(kids[1]))}"
	if name == "msubsup" and len(kids) >= 3:
		return f"{mathmlText(kids[0])}_{_group(mathmlText(kids[1]))}^{_group(mathmlText(kids[2]))}"
	if name == "msqrt":
		return f"sqrt({''.join(mathmlText(kid) for kid in kids)})"
	if name == "mroot" and len(kids) >= 2:
		return f"root {mathmlText(kids[1])} of {_group(mathmlText(kids[0]))}"
	if name in ("munderover",) and len(kids) >= 3:
		base = mathmlText(kids[0])
		return f"{_NARY.get(base, base)} from {mathmlText(kids[1])} to {mathmlText(kids[2])} of"
	if name in ("munder", "mover") and len(kids) >= 2:
		return f"{mathmlText(kids[0])}{'_' if name == 'munder' else '^'}{_group(mathmlText(kids[1]))}"
	if name == "mfenced":
		return f"{node.get('open', '(')}{', '.join(mathmlText(kid) for kid in kids)}{node.get('close', ')')}"
	if name == "mtable":
		return "[" + "; ".join(", ".join(mathmlText(cell) for cell in row) for row in kids) + "]"
	return " ".join(text for text in (mathmlText(kid) for kid in kids) if text).replace(" ( ", " (").replace(" )", ")")


def source(node):
	"""An equation's own XML, kept beside its line."""
	try:
		return ElementTree.tostring(node, encoding="unicode")
	except Exception:
		return ""


def tidy(text):
	"""One line of an equation, without the spaces Office leaves around it."""
	return " ".join((text or "").split())
