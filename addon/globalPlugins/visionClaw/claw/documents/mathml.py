# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an equation from a document read as one line of plain text by plain code: Word's and PowerPoint's
# equations (Office Math, OMML) and LibreOffice's (MathML). A fraction is (a)/(b), a power x^(2), a root sqrt(x), a
# sum "sum from i=1 to n of". The equation's own XML is kept beside it.
# Phase 3 of docs/PLAN-chatbot.md: plain code also turns Office Math into MathML (ommlToMathml), keeps only what MathML
# is from a file's MathML (cleanMathml), writes LaTeX of MathML (latexOf) and MathML of the LaTeX a model writes for an
# equation in a picture (latexToMathml, a small, common part of LaTeX; anything else is refused, never guessed), writes
# one line of MathML (lineOf), and words to speak where NVDA has no math speech (spokenLine). NVDA's MathCAT speaks the
# MathML itself, on NVDA's side. No NVDA imports.

import re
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


# --- MathML, LaTeX and words (Phase 3 of docs/PLAN-chatbot.md) ---

APPLY = "\u2061"
# Function names written as one word, upright, with an invisible "applied to" after them.
FUNCTIONS = ("arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "coth", "sin", "cos", "tan", "cot", "sec", "csc", "log",
	"ln", "lg", "exp", "lim", "liminf", "limsup", "max", "min", "sup", "inf", "det", "gcd", "arg", "deg", "dim", "ker", "Pr")
_UNDER_LIMITS = ("lim", "liminf", "limsup", "max", "min", "sup", "inf", "det", "gcd", "Pr")
GREEK = {
	"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ϵ": "epsilon", "ζ": "zeta", "η": "eta",
	"θ": "theta", "ϑ": "vartheta", "ι": "iota", "κ": "kappa", "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "π": "pi",
	"ρ": "rho", "σ": "sigma", "ς": "varsigma", "τ": "tau", "υ": "upsilon", "φ": "phi", "ϕ": "phi", "χ": "chi", "ψ": "psi",
	"ω": "omega", "Γ": "Gamma", "Δ": "Delta", "Θ": "Theta", "Λ": "Lambda", "Ξ": "Xi", "Π": "Pi", "Σ": "Sigma",
	"Υ": "Upsilon", "Φ": "Phi", "Ψ": "Psi", "Ω": "Omega",
}
_GREEK_OF = {name: letter for letter, name in GREEK.items()}
_GREEK_OF["varepsilon"] = "ε"
_GREEK_OF["varphi"] = "φ"
_GREEK_OF["epsilon"] = "ε"
_GREEK_OF["phi"] = "φ"
# Operators and symbols with a LaTeX command of their own, both ways.
SYMBOLS = {
	"±": "pm", "∓": "mp", "×": "times", "÷": "div", "·": "cdot", "⋅": "cdot", "∙": "cdot", "≤": "leq", "≥": "geq",
	"≠": "neq", "≈": "approx", "≡": "equiv", "∼": "sim", "∝": "propto", "→": "to", "←": "leftarrow", "↔": "leftrightarrow",
	"⇒": "Rightarrow", "⇐": "Leftarrow", "⇔": "Leftrightarrow", "∞": "infty", "∂": "partial", "∇": "nabla", "∈": "in",
	"∉": "notin", "⊂": "subset", "⊃": "supset", "⊆": "subseteq", "⊇": "supseteq", "∪": "cup", "∩": "cap", "∧": "wedge",
	"∨": "vee", "¬": "neg", "∀": "forall", "∃": "exists", "∅": "emptyset", "∘": "circ", "…": "ldots",
	"⋯": "cdots", "∑": "sum", "∏": "prod", "∫": "int", "∬": "iint", "∭": "iiint", "∮": "oint", "⋃": "bigcup",
	"⋂": "bigcap", "∐": "coprod", "′": "prime", "⟨": "langle", "⟩": "rangle",
}
_SYMBOL_OF = {name: symbol for symbol, name in SYMBOLS.items()}
_SYMBOL_OF.update({"le": "≤", "ge": "≥", "ne": "≠", "rightarrow": "→", "dots": "…", "colon": ":", "mid": "|",
	"lt": "<", "gt": ">", "lbrace": "{", "rbrace": "}", "vert": "|", "Vert": "‖", "lvert": "|", "rvert": "|",
	"lVert": "‖", "rVert": "‖", "cdot": "·", "ast": "∗", "star": "⋆", "degree": "°"})
BIG_OPERATORS = ("∑", "∏", "∫", "∬", "∭", "∮", "⋃", "⋂", "∐")
_INTEGRALS = ("∫", "∬", "∭", "∮")
# Accents over a letter: Office Math writes a combining character, MathML a spacing one, LaTeX a command.
_ACCENTS = {"\u0302": "^", "\u0303": "~", "\u0307": "˙", "\u0308": "¨", "\u20d7": "→", "\u0304": "¯", "\u0305": "¯",
	"\u0301": "´", "\u0300": "`", "\u0306": "˘", "\u030c": "ˇ", "\u20d6": "←"}
_ACCENT_LATEX = {"^": "hat", "~": "tilde", "˙": "dot", "¨": "ddot", "→": "vec", "¯": "bar", "´": "acute", "`": "grave",
	"˘": "breve", "ˇ": "check"}
_ACCENT_OF = {name: mark for mark, name in _ACCENT_LATEX.items()}
_ACCENT_OF.update({"overline": "¯", "widehat": "^", "widetilde": "~", "overrightarrow": "→"})
_MATRICES = {"[": "bmatrix", "(": "pmatrix", "|": "vmatrix", "{": "Bmatrix", "‖": "Vmatrix"}
_MATRIX_OF = {"matrix": ("", ""), "pmatrix": ("(", ")"), "bmatrix": ("[", "]"), "Bmatrix": ("{", "}"), "vmatrix": ("|", "|"),
	"Vmatrix": ("‖", "‖"), "smallmatrix": ("", ""), "cases": ("{", ""), "array": ("", ""), "aligned": ("", ""),
	"align": ("", ""), "align*": ("", ""), "gathered": ("", "")}
# What may stay of MathML a file brings: its elements and attributes that say what the mathematics is. Everything else,
# and every attribute that could fetch, run or style something, is left out.
_KEEP = {"math", "mrow", "mi", "mn", "mo", "mtext", "ms", "mspace", "msup", "msub", "msubsup", "mfrac", "msqrt", "mroot",
	"munder", "mover", "munderover", "mmultiscripts", "mprescripts", "none", "mtable", "mtr", "mtd", "mlabeledtr",
	"mfenced", "menclose", "mpadded", "mphantom", "mstyle", "merror"}
_DROP = {"annotation", "annotation-xml", "script", "style", "maction"}
_ATTRIBUTES = {"mathvariant", "open", "close", "separators", "fence", "stretchy", "form", "linethickness", "columnalign",
	"rowalign", "notation", "accent", "accentunder", "displaystyle", "scriptlevel", "largeop", "movablelimits", "separator",
	"lspace", "rspace", "width", "height", "depth", "display", "symmetric", "columnspan", "rowspan", "bevelled"}
_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?")


def _el(tag, *children, text=None, **attributes):
	node = ElementTree.Element(tag, {key.replace("_", "-"): value for key, value in attributes.items()})
	if text is not None:
		node.text = text
	for child in children:
		node.append(child)
	return node


def _wrap(nodes):
	"""One node for a list of nodes: the node itself where there is one, else an mrow."""
	nodes = [node for node in nodes if node is not None]
	if len(nodes) == 1:
		return nodes[0]
	return _el("mrow", *nodes)


def _isFunction(node):
	return node is not None and node.tag == "mi" and (node.text or "") in FUNCTIONS


def _applied(nodes):
	"""An invisible "applied to" after a function's name where something follows it, as MathML wants it."""
	out = []
	for at, node in enumerate(nodes):
		out.append(node)
		following = nodes[at + 1] if at + 1 < len(nodes) else None
		if _isFunction(node) and following is not None and not (following.tag == "mo" and (following.text or "") in
				(APPLY, "=", "+", "-", "−", ",", ")", "]", "<", ">", "≤", "≥")):
			out.append(_el("mo", text=APPLY))
	return out


def tokens(text, normal=False):
	"""The MathML tokens of a run of text in an equation: numbers, letters, function names, operators. normal: text the
	equation marks as words, kept as one mtext."""
	if normal:
		return [_el("mtext", text=text)] if text.strip() else []
	out, at = [], 0
	while at < len(text):
		char = text[at]
		if char.isspace():
			at += 1
			continue
		number = _NUMBER.match(text, at)
		if number:
			out.append(_el("mn", text=number.group()))
			at = number.end()
			continue
		if "a" <= char.lower() <= "z":
			end = at
			while end < len(text) and "a" <= text[end].lower() <= "z":
				end += 1
			word = text[at:end]
			if word in FUNCTIONS:
				out.append(_el("mi", text=word))
			else:
				out.extend(_el("mi", text=letter) for letter in word)
			at = end
			continue
		if char.isalpha() or char in "∞∅ℏℓ":
			out.append(_el("mi", text=char))
		elif char.isdigit():
			out.append(_el("mn", text=char))
		else:
			out.append(_el("mo", text="−" if char == "\u2212" else char))
		at += 1
	return _applied(out)


def _omml(node):
	"""An Office Math element as a list of MathML nodes."""
	name = localName(node.tag)
	if name.endswith("Pr"):
		return []
	part = lambda child: [] if _child(node, child) is None else _omml(_child(node, child))  # noqa: E731
	if name == "t":
		return tokens(node.text or "")
	if name == "r":
		text = "".join(child.text or "" for child in node if localName(child.tag) == "t")
		properties = _child(node, "rPr")
		normal = properties is not None and _child(properties, "nor") is not None
		return tokens(text, normal=normal)
	if name == "f":
		kind = _val(node, "fPr/type", "bar")
		return [_el("mfrac", _wrap(part("num")), _wrap(part("den")), **({"linethickness": "0"} if kind == "noBar" else {}))]
	if name == "sSup":
		return [_el("msup", _wrap(part("e")), _wrap(part("sup")))]
	if name == "sSub":
		return [_el("msub", _wrap(part("e")), _wrap(part("sub")))]
	if name == "sSubSup":
		return [_el("msubsup", _wrap(part("e")), _wrap(part("sub")), _wrap(part("sup")))]
	if name == "sPre":
		return [_el("mmultiscripts", _wrap(part("e")), _el("mprescripts"), _wrap(part("sub")) if part("sub") else _el("none"),
			_wrap(part("sup")) if part("sup") else _el("none"))]
	if name == "rad":
		degree = part("deg")
		if not degree or _val(node, "radPr/degHide") in ("1", "on", "true"):
			return [_el("msqrt", *part("e"))]
		return [_el("mroot", _wrap(part("e")), _wrap(degree))]
	if name == "nary":
		symbol = _val(node, "naryPr/chr", "∫")
		where = _val(node, "naryPr/limLoc", "subSup" if symbol in _INTEGRALS else "undOvr")
		low = [] if _val(node, "naryPr/subHide") in ("1", "on", "true") else part("sub")
		high = [] if _val(node, "naryPr/supHide") in ("1", "on", "true") else part("sup")
		operator = _el("mo", text=symbol)
		if low and high:
			made = _el("munderover" if where == "undOvr" else "msubsup", operator, _wrap(low), _wrap(high))
		elif low:
			made = _el("munder" if where == "undOvr" else "msub", operator, _wrap(low))
		elif high:
			made = _el("mover" if where == "undOvr" else "msup", operator, _wrap(high))
		else:
			made = operator
		return [made] + part("e")
	if name == "d":
		begin = _val(node, "dPr/begChr", "(")
		end = _val(node, "dPr/endChr", ")")
		separator = _val(node, "dPr/sepChr", ",")
		inner = []
		for at, child in enumerate(_children(node, "e")):
			if at:
				inner.append(_el("mo", text=separator))
			inner.extend(_omml(child))
		nodes = ([_el("mo", text=begin)] if begin else []) + inner + ([_el("mo", text=end)] if end else [])
		return [_el("mrow", *nodes)]
	if name == "func":
		return _applied(part("fName") + [_el("mo", text=APPLY)] + part("e"))
	if name == "limLow":
		return [_el("munder", _wrap(part("e")), _wrap(part("lim")))]
	if name == "limUpp":
		return [_el("mover", _wrap(part("e")), _wrap(part("lim")))]
	if name == "acc":
		mark = _val(node, "accPr/chr", "\u0302")
		return [_el("mover", _wrap(part("e")), _el("mo", text=_ACCENTS.get(mark, mark)), accent="true")]
	if name == "bar":
		if _val(node, "barPr/pos", "bot") == "top":
			return [_el("mover", _wrap(part("e")), _el("mo", text="¯"), accent="true")]
		return [_el("munder", _wrap(part("e")), _el("mo", text="_"), accentunder="true")]
	if name == "groupChr":
		mark = _val(node, "groupChrPr/chr", "\u23df")
		tag = "mover" if _val(node, "groupChrPr/pos", "bot") == "top" else "munder"
		return [_el(tag, _wrap(part("e")), _el("mo", text=mark))]
	if name == "borderBox":
		return [_el("menclose", *part("e"), notation="box")]
	if name == "eqArr":
		rows = [_el("mtr", _el("mtd", _wrap(_omml(child)))) for child in _children(node, "e")]
		return [_el("mtable", *rows)]
	if name == "m":
		rows = []
		for row in _children(node, "mr"):
			rows.append(_el("mtr", *[_el("mtd", _wrap(_omml(cell))) for cell in _children(row, "e")]))
		return [_el("mtable", *rows)]
	if name == "oMathPara":
		lines = [_wrap(_omml(child)) for child in _children(node, "oMath")]
		if len(lines) == 1:
			return [lines[0]]
		return [_el("mtable", *[_el("mtr", _el("mtd", line)) for line in lines])]
	if name == "phant":
		return []
	nodes = []
	for child in node:
		nodes.extend(_omml(child))
	return _applied(nodes)


def _math(nodes):
	root = _el("math", _wrap(nodes)) if nodes else _el("math")
	root.attrib = {"xmlns": MATHML}
	return ElementTree.tostring(root, encoding="unicode")


def ommlToMathml(source):
	"""Office Math (Word's and PowerPoint's equations) as MathML, by plain code; "" where it cannot be read."""
	try:
		node = ElementTree.fromstring(source) if isinstance(source, str) else source
	except ElementTree.ParseError:
		return ""
	if node is None:
		return ""
	try:
		nodes = _omml(node)
	except RecursionError:
		return ""
	return _math(nodes) if nodes else ""


def _clean(node):
	"""A MathML element with only what says what the mathematics is, as a new element; None where it is left out."""
	name = localName(node.tag)
	if name in _DROP:
		return None
	if name == "semantics":
		for child in node:
			if localName(child.tag) not in _DROP:
				return _clean(child)
		return None
	if name not in _KEEP:
		return None
	kept = ElementTree.Element(name, {localName(key): value for key, value in node.attrib.items()
		if localName(key) in _ATTRIBUTES and ":" not in value and "(" not in value})
	if name in ("mi", "mn", "mo", "mtext", "ms"):
		kept.text = "".join(node.itertext())
		return kept
	for child in node:
		made = _clean(child)
		if made is not None:
			kept.append(made)
	return kept


def cleanMathml(markup):
	"""MathML from a file, with only the elements and attributes that say what the mathematics is: nothing that could
	fetch, run or style something, no annotation; "" where it is no MathML."""
	try:
		node = ElementTree.fromstring(markup) if isinstance(markup, str) else markup
		if node is None or localName(node.tag) != "math":
			return ""
		kept = _clean(node)
	except (ElementTree.ParseError, RecursionError):
		return ""
	if kept is None:
		return ""
	kept.attrib = {"xmlns": MATHML, **{key: value for key, value in kept.attrib.items() if key == "display"}}
	return ElementTree.tostring(kept, encoding="unicode")


def mathmlOf(block):
	"""The MathML of an equation block: from its Office Math, its MathML or its LaTeX; "" where it has none."""
	math = getattr(block, "math", None) or {}
	if math.get("omml"):
		return ommlToMathml(math["omml"])
	if math.get("mathml"):
		return cleanMathml(math["mathml"])
	if math.get("latex"):
		return latexToMathml(math["latex"])
	return ""


def _parse(markup):
	if isinstance(markup, str):
		try:
			return ElementTree.fromstring(markup)
		except ElementTree.ParseError:
			return None
	return markup


def _join(pieces):
	"""LaTeX pieces put together, with a space where a command word would run into a letter or a digit."""
	out = ""
	for piece in pieces:
		if not piece:
			continue
		if re.search(r"\\[A-Za-z]+$", out) and piece[:1].isalnum():
			out += " "
		out += piece
	return out


def _brace(text):
	return "{" + text + "}"


def _latexToken(node):
	name, text = localName(node.tag), (node.text or "").strip()
	if name == "mi":
		if text in GREEK:
			return "\\" + GREEK[text]
		if text in SYMBOLS:
			return "\\" + SYMBOLS[text]
		if text in FUNCTIONS:
			return "\\" + text
		if len(text) > 1:
			return "\\mathrm" + _brace(text)
		return text
	if name == "mn":
		return text
	if name == "mo":
		if text == APPLY or not text:
			return ""
		if text in ("−", "\u2212"):
			return "-"
		if text in ("{", "}"):
			return "\\" + text
		if text == "‖":
			return "\\|"
		if text in SYMBOLS:
			return "\\" + SYMBOLS[text]
		if text in GREEK:
			return "\\" + GREEK[text]
		return text
	if name in ("mtext", "ms"):
		return "\\text" + _brace(text) if text else ""
	return text


def _matrix(rows, open_):
	env = _MATRICES.get(open_, "matrix") if open_ else "matrix"
	return f"\\begin{{{env}}}" + rows + f"\\end{{{env}}}"


def _text(node):
	return (node.text or "").strip()


def _latex(node):
	name = localName(node.tag)
	kids = [child for child in node if localName(child.tag) not in _DROP]
	if name in ("mi", "mn", "mo", "mtext", "ms"):
		return _latexToken(node)
	if name == "semantics":
		return _latex(kids[0]) if kids else ""
	if name == "mfrac" and len(kids) >= 2:
		return "\\frac" + _brace(_latex(kids[0])) + _brace(_latex(kids[1]))
	if name in ("msup", "msub", "msubsup") and len(kids) >= 2:
		base = _latex(kids[0])
		if localName(kids[0].tag) == "mrow" and len(kids[0]) > 1 and not base.startswith(("(", "[")):
			base = _brace(base)
		if name == "msup":
			return base + "^" + _brace(_latex(kids[1]))
		if name == "msub":
			return base + "_" + _brace(_latex(kids[1]))
		return base + "_" + _brace(_latex(kids[1])) + ("^" + _brace(_latex(kids[2])) if len(kids) > 2 else "")
	if name == "msqrt":
		return "\\sqrt" + _brace(_join(_latex(kid) for kid in kids))
	if name == "mroot" and len(kids) >= 2:
		return "\\sqrt[" + _latex(kids[1]) + "]" + _brace(_latex(kids[0]))
	if name in ("munder", "mover", "munderover") and len(kids) >= 2:
		base, baseText = _latex(kids[0]), _text(kids[0])
		operator = localName(kids[0].tag) in ("mo", "mi") and (baseText in BIG_OPERATORS or baseText in _UNDER_LIMITS)
		mark = _text(kids[1]) if localName(kids[1].tag) == "mo" else ""
		if name == "mover" and mark in _ACCENT_LATEX and not operator:
			return "\\" + _ACCENT_LATEX[mark] + _brace(base)
		if name == "munder" and mark in ("_", "⏟"):
			return ("\\underline" if mark == "_" else "\\underbrace") + _brace(base)
		if name == "mover" and mark == "⏞":
			return "\\overbrace" + _brace(base)
		if operator:
			if name == "munder":
				return base + "_" + _brace(_latex(kids[1]))
			if name == "mover":
				return base + "^" + _brace(_latex(kids[1]))
			return base + "_" + _brace(_latex(kids[1])) + "^" + _brace(_latex(kids[2] if len(kids) > 2 else kids[1]))
		if name == "munder":
			return "\\underset" + _brace(_latex(kids[1])) + _brace(base)
		if name == "mover":
			return "\\overset" + _brace(_latex(kids[1])) + _brace(base)
		return "\\overset" + _brace(_latex(kids[2] if len(kids) > 2 else kids[1])) + _brace(
			"\\underset" + _brace(_latex(kids[1])) + _brace(base))
	if name == "mtable":
		return _matrix(_rows(node), "")
	if name == "mfenced":
		separator = (node.get("separators") or ",")[:1]
		return node.get("open", "(") + separator.join(_latex(kid) for kid in kids) + node.get("close", ")")
	if name == "menclose":
		return "\\boxed" + _brace(_join(_latex(kid) for kid in kids))
	if name == "mmultiscripts" and kids:
		base, after, before, pre = _latex(kids[0]), [], [], False
		for kid in kids[1:]:
			if localName(kid.tag) == "mprescripts":
				pre = True
				continue
			(before if pre else after).append("" if localName(kid.tag) == "none" else _latex(kid))
		text = ""
		if len(before) >= 2:
			text += "{}_" + _brace(before[0]) + "^" + _brace(before[1])
		text += base
		if len(after) >= 2:
			text += "_" + _brace(after[0]) + "^" + _brace(after[1])
		return text
	if name in ("mspace", "none", "mprescripts", "mphantom"):
		return ""
	# math, mrow, mstyle, mpadded, merror and the rest: their children in order; a matrix between its delimiters.
	if (len(kids) == 3 and localName(kids[0].tag) == "mo" and localName(kids[1].tag) == "mtable"
			and localName(kids[2].tag) == "mo"):
		return _matrix(_rows(kids[1]), _text(kids[0]))
	return _join(_latex(kid) for kid in kids)


def _rows(table):
	rows = []
	for row in table:
		if localName(row.tag) not in ("mtr", "mlabeledtr"):
			continue
		rows.append("&".join(_latex(cell) for cell in row if localName(cell.tag) == "mtd"))
	return "\\\\".join(rows)


def latexOf(markup):
	"""LaTeX of MathML, by plain code; "" where there is none."""
	node = _parse(markup)
	if node is None:
		return ""
	try:
		return _latex(node).strip()
	except RecursionError:
		return ""


def _line(node):
	name = localName(node.tag)
	kids = [child for child in node if localName(child.tag) not in _DROP]
	if name in ("mi", "mn", "mtext", "ms"):
		return "".join(node.itertext()).strip()
	if name == "mo":
		text = "".join(node.itertext()).strip()
		return " " if text == APPLY else ("-" if text == "−" else text)
	if name == "semantics":
		return _line(kids[0]) if kids else ""
	if name == "mfrac" and len(kids) >= 2:
		return f"{_group(_line(kids[0]))}/{_group(_line(kids[1]))}"
	if name == "msup" and len(kids) >= 2:
		return f"{_line(kids[0])}^{_group(_line(kids[1]))}"
	if name == "msub" and len(kids) >= 2:
		return f"{_line(kids[0])}_{_group(_line(kids[1]))}"
	if name in ("msubsup", "munderover", "munder", "mover") and len(kids) >= 2:
		base = _text(kids[0])
		if base in BIG_OPERATORS:
			text = _NARY.get(base, base)
			if name in ("msubsup", "munderover", "munder"):
				text += f" from {_line(kids[1])}"
			if name == "mover":
				text += f" to {_line(kids[1])}"
			elif len(kids) > 2:
				text += f" to {_line(kids[2])}"
			return text + " of "
		mark = _text(kids[1]) if localName(kids[1].tag) == "mo" else ""
		if name == "mover" and mark in _ACCENT_LATEX:
			return f"{_ACCENT_LATEX[mark]}({_line(kids[0])})"
		if len(kids) > 2:
			return f"{_line(kids[0])}_{_group(_line(kids[1]))}^{_group(_line(kids[2]))}"
		return f"{_line(kids[0])}{'^' if name == 'mover' else '_'}{_group(_line(kids[1]))}"
	if name == "msqrt":
		return f"sqrt({''.join(_line(kid) for kid in kids).strip()})"
	if name == "mroot" and len(kids) >= 2:
		return f"root {_line(kids[1])} of {_group(_line(kids[0]))}"
	if name == "mfenced":
		return node.get("open", "(") + ", ".join(_line(kid) for kid in kids) + node.get("close", ")")
	if name == "mtable":
		return "[" + "; ".join(", ".join(_line(cell) for cell in row) for row in kids) + "]"
	if name in ("mspace", "none", "mprescripts", "mphantom"):
		return ""
	return "".join(_line(kid) for kid in kids)


def lineOf(markup):
	"""One line of plain text of MathML, as the line of a document's equation is written; "" where there is none."""
	node = _parse(markup)
	if node is None:
		return ""
	try:
		text = _line(node)
	except RecursionError:
		return ""
	return " ".join(text.split()).replace("( ", "(").replace(" )", ")")


class _Refused(Exception):
	"""LaTeX that plain code does not read: refused, never guessed."""


_LATEX_TOKEN = re.compile(r"\\[A-Za-z]+\*?|\\.|[{}^_&\[\]]|[0-9]+(?:\.[0-9]+)?|[A-Za-z]|\s+|.", re.S)
_SPACES = ("quad", "qquad", ",", ";", ":", "!", " ", "displaystyle", "textstyle", "limits", "nolimits")
_FONTS = {"mathbf": "bold", "mathit": "italic", "mathbb": "double-struck", "mathcal": "script", "mathsf": "sans-serif",
	"boldsymbol": "bold", "mathfrak": "fraktur"}
_OPERATOR_TEXT = {"'": "′", "\u2212": "−", "*": "∗"}


class _Latex:
	def __init__(self, text):
		self.items = [piece for piece in _LATEX_TOKEN.findall(text or "") if not piece.isspace()]
		self.at = 0

	def peek(self):
		return self.items[self.at] if self.at < len(self.items) else None

	def take(self):
		piece = self.peek()
		if piece is None:
			raise _Refused("ends too soon")
		self.at += 1
		return piece

	def expect(self, piece):
		if self.take() != piece:
			raise _Refused(f"{piece} missing")

	def expression(self, stops=("}",)):
		nodes = []
		while True:
			piece = self.peek()
			if piece is None or piece in stops or piece in ("\\right", "\\end"):
				break
			nodes.extend(self.scripted())
		return _applied(nodes)

	def group(self):
		"""An argument: a group in braces, or one piece."""
		if self.peek() == "{":
			self.take()
			nodes = self.expression()
			self.expect("}")
			return _wrap(nodes) if nodes else _el("mrow")
		piece = self.peek()
		if piece is not None and re.fullmatch(r"[0-9]{2,}(?:\.[0-9]+)?", piece):
			# One digit is the argument; the rest stays for after it.
			self.items[self.at] = piece[1:]
			return _el("mn", text=piece[0])
		nodes = self.atom()
		if not nodes:
			raise _Refused("an empty argument")
		return _wrap(nodes)

	def raw(self):
		"""The text of an argument in braces, as it is written."""
		self.expect("{")
		depth, out = 1, []
		while True:
			piece = self.take()
			if piece == "{":
				depth += 1
			elif piece == "}":
				depth -= 1
				if depth == 0:
					break
			out.append(piece[1:] if piece.startswith("\\") and len(piece) == 2 else piece)
		return " ".join(" ".join(out).split()) if any(len(piece) > 1 for piece in out) else "".join(out)

	def scripted(self):
		nodes = self.atom()
		if not nodes:
			return nodes
		base, low, high = nodes[-1], None, None
		while self.peek() in ("^", "_", "'"):
			piece = self.take()
			if piece == "'":
				high = _el("mo", text="′") if high is None else _wrap([high, _el("mo", text="′")])
				continue
			if piece == "^":
				if high is not None:
					raise _Refused("two powers")
				high = self.group()
			else:
				if low is not None:
					raise _Refused("two subscripts")
				low = self.group()
		if low is None and high is None:
			return nodes
		text = (base.text or "") if base.tag in ("mo", "mi") else ""
		under = text in _UNDER_LIMITS or (text in BIG_OPERATORS and text not in _INTEGRALS)
		if low is not None and high is not None:
			made = _el("munderover" if under else "msubsup", base, low, high)
		elif low is not None:
			made = _el("munder" if under else "msub", base, low)
		else:
			made = _el("mover" if under else "msup", base, high)
		return nodes[:-1] + [made]

	def delimiter(self):
		piece = self.take()
		if piece == ".":
			return ""
		if piece.startswith("\\"):
			word = piece[1:]
			if word in ("{", "}"):
				return word
			if word == "|":
				return "‖"
			if word in _SYMBOL_OF:
				return _SYMBOL_OF[word]
			raise _Refused(f"the delimiter {piece}")
		if piece in ("(", ")", "[", "]", "|", "/", "<", ">"):
			return piece
		raise _Refused(f"the delimiter {piece}")

	def atom(self):
		piece = self.take()
		if piece == "{":
			nodes = self.expression()
			self.expect("}")
			return [_el("mrow", *nodes)] if len(nodes) > 1 else nodes
		if piece in ("}", "^", "_", "&"):
			raise _Refused(f"{piece} out of place")
		if _NUMBER.fullmatch(piece):
			return [_el("mn", text=piece)]
		if len(piece) == 1 and piece.isalpha():
			return [_el("mi", text=piece)]
		if not piece.startswith("\\"):
			return [_el("mo", text=_OPERATOR_TEXT.get(piece, piece))]
		word = piece[1:]
		if word in ("{", "}", "%", "$", "#", "_"):
			return [_el("mo", text=word)]
		if word == "|":
			return [_el("mo", text="‖")]
		if word == "\\":
			raise _Refused("a new line outside a matrix")
		if word in _SPACES:
			return []
		if word in ("frac", "dfrac", "tfrac", "cfrac"):
			top = self.group()
			return [_el("mfrac", top, self.group())]
		if word == "binom":
			top = self.group()
			return [_el("mrow", _el("mo", text="("), _el("mfrac", top, self.group(), linethickness="0"), _el("mo", text=")"))]
		if word == "sqrt":
			if self.peek() == "[":
				self.take()
				degree = self.expression(stops=("]",))
				self.expect("]")
				return [_el("mroot", self.group(), _wrap(degree))]
			inner = self.group()
			return [_el("msqrt", *(list(inner) if inner.tag == "mrow" else [inner]))]
		if word == "left":
			open_ = self.delimiter()
			inner = self.expression(stops=())
			self.expect("\\right")
			close = self.delimiter()
			return [_el("mrow", *([_el("mo", text=open_)] if open_ else []), *inner,
				*([_el("mo", text=close)] if close else []))]
		if word in ("right", "end"):
			raise _Refused(f"{piece} out of place")
		if word == "begin":
			return [self.environment()]
		if word in ("text", "textrm", "textit", "textbf", "mbox"):
			return [_el("mtext", text=self.raw())]
		if word in ("mathrm", "operatorname", "mathop"):
			name = self.raw().strip()
			return [_el("mi", text=name)] if name else []
		if word in _FONTS:
			inner = self.group()
			return [_el("mstyle", inner, mathvariant=_FONTS[word])]
		if word in _ACCENT_OF:
			inner = self.group()
			return [_el("mover", inner, _el("mo", text=_ACCENT_OF[word]), accent="true")]
		if word == "underline":
			return [_el("munder", self.group(), _el("mo", text="_"), accentunder="true")]
		if word in ("underbrace", "overbrace"):
			inner = self.group()
			return [_el("munder" if word == "underbrace" else "mover", inner, _el("mo", text="⏟" if word == "underbrace" else "⏞"))]
		if word == "boxed":
			return [_el("menclose", self.group(), notation="box")]
		if word in _GREEK_OF:
			return [_el("mi", text=_GREEK_OF[word])]
		if word in FUNCTIONS:
			return [_el("mi", text=word)]
		if word in ("infty", "emptyset", "partial", "nabla"):
			return [_el("mi", text=_SYMBOL_OF[word])]
		if word in ("ell", "hbar"):
			return [_el("mi", text={"ell": "ℓ", "hbar": "ℏ"}[word])]
		if word in _SYMBOL_OF:
			return [_el("mo", text=_SYMBOL_OF[word])]
		raise _Refused(f"the command {piece}")

	def environment(self):
		env = self.raw()
		if env not in _MATRIX_OF:
			raise _Refused(f"the environment {env}")
		if env == "array":
			self.raw()
		rows, cells, current = [], [], []
		while True:
			piece = self.peek()
			if piece is None:
				raise _Refused("an environment without its end")
			if piece == "\\end":
				self.take()
				if self.raw() != env:
					raise _Refused("an environment ended by another")
				break
			if piece == "&":
				self.take()
				cells.append(current)
				current = []
				continue
			if piece == "\\\\":
				self.take()
				cells.append(current)
				rows.append(cells)
				cells, current = [], []
				continue
			current.extend(self.expression(stops=("&", "\\\\")))
		if current or cells:
			cells.append(current)
			rows.append(cells)
		table = _el("mtable", *[_el("mtr", *[_el("mtd", _wrap(cell) if cell else _el("mrow")) for cell in row]) for row in rows])
		open_, close = _MATRIX_OF[env]
		return _el("mrow", *([_el("mo", text=open_)] if open_ else []), table, *([_el("mo", text=close)] if close else []))


def latexToMathml(text):
	"""MathML of a small, common part of LaTeX, as a model writes it for an equation it reads in a picture: numbers,
	letters, operators, fractions, powers and indices, roots, sums, products, integrals, limits, functions, Greek
	letters, brackets, matrices, accents and text. Anything else, and LaTeX that is not well formed, gives "": plain
	code never guesses what a command means."""
	text = (text or "").strip().strip("$").strip()
	if text.startswith("\\[") and text.endswith("\\]"):
		text = text[2:-2]
	if text.startswith("\\(") and text.endswith("\\)"):
		text = text[2:-2]
	if not text or len(text) > 2000:
		return ""
	parser = _Latex(text)
	try:
		nodes = parser.expression(stops=())
		if parser.peek() is not None:
			raise _Refused(f"{parser.peek()} out of place")
	except (_Refused, IndexError, RecursionError):
		return ""
	return _math(nodes) if nodes else ""


def latexText(text):
	"""One line of LaTeX in plain text: through MathML where plain code reads it, else the LaTeX with its backslashes
	and braces taken out, so that nothing of LaTeX's own marks is said."""
	made = latexToMathml(text)
	if made:
		return lineOf(made)
	plain = re.sub(r"\\([A-Za-z]+)", r" \1 ", text or "")
	plain = plain.replace("\\", " ").replace("{", "(").replace("}", ")").replace("$", "")
	return " ".join(plain.split()).replace("( ", "(").replace(" )", ")")


_SPOKEN = (
	(re.compile(r"sqrt\("), " the square root of ("),
	(re.compile(r"\^2(?![0-9])"), " squared"),
	(re.compile(r"\^3(?![0-9])"), " cubed"),
	(re.compile(r"\^"), " to the power of "),
	(re.compile(r"_"), " sub "),
	(re.compile(r"±"), " plus or minus "),
	(re.compile(r"∓"), " minus or plus "),
	(re.compile(r"≠"), " is not equal to "),
	(re.compile(r"≤"), " is less than or equal to "),
	(re.compile(r"≥"), " is greater than or equal to "),
	(re.compile(r"≈"), " is approximately "),
	(re.compile(r"="), " equals "),
	(re.compile(r"<"), " is less than "),
	(re.compile(r">"), " is greater than "),
	(re.compile(r"\+"), " plus "),
	(re.compile(r"[-−]"), " minus "),
	(re.compile(r"[×·⋅]"), " times "),
	(re.compile(r"÷"), " divided by "),
	(re.compile(r"/"), " over "),
	(re.compile(r"→"), " tends to "),
	(re.compile(r"∞"), " infinity "),
	(re.compile(r"∑"), " sum "),
	(re.compile(r"∫"), " integral "),
	(re.compile(APPLY), " "),
)


def spokenLine(line):
	"""Words to speak for one line of an equation, where NVDA has no math speech of its own: equals, plus or minus,
	the square root of, squared, over. A bracket stays a bracket."""
	text = line or ""
	for pattern, words in _SPOKEN:
		text = pattern.sub(words, text)
	return " ".join(text.split()).replace("( ", "(").replace(" )", ")")
