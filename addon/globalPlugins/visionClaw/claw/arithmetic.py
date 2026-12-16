# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - arithmetic in ordinary talk (docs/PLAN-chatbot.md, Phase 4, item 5). A model never does arithmetic: plain code
# reads a sum written in words or signs from the user's own message ("what's 23 times 47", "15% of 240", "the square root of
# 81"), or the model writes the expression of a word problem in one small form, and a small safe evaluator works it out. The
# evaluator reads the expression with Python's own parser (ast) and knows numbers, brackets and the operators + - * / and **,
# nothing else: no name, no call, no attribute, no string; never eval. Numbers are kept as exact fractions, so 0.1 + 0.2 is
# 0.3; a power with a fractional exponent (a square root) is worked out with floating point and said to be "about" where it
# is not whole. The expression is said in words, which read the same at every punctuation level of NVDA and in braille: NVDA
# speaks the signs + - x = only at the level "some" or above (source/locale/en/symbols.dic, release-2026.3.1). No NVDA imports.

import ast
import fractions
import math
import re

# An expression longer than this is not read; a result with more digits than this, or a power whose result would, is too
# large to say.
MAX_LENGTH = 240
MAX_DIGITS = 60
# At most this many decimals are said; a result that needs more is said as "about".
DECIMALS = 6


class CalcError(Exception):
	"""An expression that cannot be worked out, with the sentence the user is told."""


# --- Working it out ---

def _number(node):
	value = node.value
	if isinstance(value, bool) or not isinstance(value, (int, float)):
		raise CalcError("The sum holds something that is not a number.")
	return fractions.Fraction(repr(value)) if isinstance(value, float) else fractions.Fraction(value)


def _tooLarge(value):
	if isinstance(value, fractions.Fraction):
		return max(len(str(abs(value.numerator))), len(str(value.denominator))) > MAX_DIGITS
	return math.isinf(value) or (value != 0 and abs(value) >= 10 ** MAX_DIGITS)


def _power(base, exponent):
	if isinstance(exponent, fractions.Fraction) and exponent.denominator == 1 and isinstance(base, fractions.Fraction):
		if base == 0 and exponent < 0:
			raise CalcError("Zero cannot be raised to a negative power: that is a division by zero.")
		# How many digits the result would have, before it is worked out.
		size = abs(exponent.numerator) * max(len(str(abs(base.numerator))), len(str(base.denominator)))
		if size > MAX_DIGITS * 2 and base not in (0, 1, -1):
			raise CalcError("The result is too large to work out.")
		return base ** exponent.numerator
	if float(base) < 0:
		raise CalcError("A negative number has no real root of that kind.")
	try:
		return float(base) ** float(exponent)
	except OverflowError:
		raise CalcError("The result is too large to work out.") from None


def _walk(node):
	if isinstance(node, ast.Expression):
		return _walk(node.body)
	if isinstance(node, ast.Constant):
		return _number(node)
	if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
		value = _walk(node.operand)
		return -value if isinstance(node.op, ast.USub) else value
	if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
		left, right = _walk(node.left), _walk(node.right)
		if isinstance(node.op, ast.Pow):
			value = _power(left, right)
		elif isinstance(node.op, ast.Div):
			if right == 0:
				raise CalcError("That divides by zero, which has no answer.")
			value = left / right if isinstance(left, fractions.Fraction) and isinstance(right, fractions.Fraction) \
				else float(left) / float(right)
		elif isinstance(node.op, ast.Mult):
			value = left * right
		elif isinstance(node.op, ast.Add):
			value = left + right
		else:
			value = left - right
		if isinstance(value, float) and isinstance(left, fractions.Fraction) and isinstance(right, fractions.Fraction):
			value = fractions.Fraction(value)
		if _tooLarge(value):
			raise CalcError("The result is too large to work out.")
		return value
	raise CalcError("The sum holds something other than numbers, brackets and + - * / or **.")


def parse(expression):
	"""The expression read by Python's own parser, checked to hold only numbers, brackets and the five operators."""
	text = clean(expression)
	if not text:
		raise CalcError("There is no sum to work out.")
	if len(text) > MAX_LENGTH:
		raise CalcError("The sum is too long to work out.")
	try:
		tree = ast.parse(text, mode="eval")
	except (SyntaxError, ValueError):
		raise CalcError("The sum is not written as numbers and signs that can be worked out.") from None
	for node in ast.walk(tree):
		if not isinstance(node, (ast.Expression, ast.Constant, ast.UnaryOp, ast.BinOp, ast.UAdd, ast.USub, ast.Add,
				ast.Sub, ast.Mult, ast.Div, ast.Pow)):
			raise CalcError("The sum holds something other than numbers, brackets and + - * / or **.")
	return tree


def evaluate(expression):
	"""The value of an expression: an exact Fraction, or a float where a fractional power was taken. CalcError where it
	cannot be worked out."""
	return _walk(parse(expression))


_THOUSANDS = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{3})+)(?![\d,])")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def clean(expression):
	"""An expression as the evaluator reads it: thousands' commas taken out of numbers, "15%" as (15/100), the signs people
	write (x between numbers, the multiplication and division signs, the minus sign, ^) as Python's, a money sign dropped."""
	text = " ".join(str(expression or "").split())
	text = _THOUSANDS.sub(lambda match: match.group(1).replace(",", ""), text)
	text = re.sub(r"[$£€¥]\s*(?=\d|\.\d)", "", text)
	text = _PERCENT.sub(r"(\1/100)", text)
	text = text.replace("×", "*").replace("÷", "/").replace("−", "-").replace("–", "-").replace("^", "**")
	text = re.sub(r"(?<=[\d)])\s*[xX]\s*(?=[\d(])", " * ", text)
	return text.strip()


# --- Said in words ---

def numberText(value):
	"""(a number as said, whether it is exact): 1081 is "1,081"; 312.5 is "312.5"; 10/3 is "3.333333", not exact."""
	if isinstance(value, float):
		if value == int(value) and abs(value) < 1e15:
			return f"{int(value):,}", True
		rounded = round(value, DECIMALS)
		text = f"{rounded:,.{DECIMALS}f}".rstrip("0").rstrip(".")
		return text, False
	if value.denominator == 1:
		return f"{value.numerator:,}", True
	exact = value * 10 ** DECIMALS
	exactDecimals = exact.denominator == 1
	scaled = fractions.Fraction(round(exact)) / 10 ** DECIMALS if not exactDecimals else value
	sign = "-" if scaled < 0 else ""
	whole, rest = divmod(abs(scaled.numerator), scaled.denominator)
	decimals = f"{fractions.Fraction(rest, scaled.denominator) * 10 ** DECIMALS:.0f}".rjust(DECIMALS, "0") if rest else ""
	text = f"{sign}{whole:,}" + (("." + decimals).rstrip("0").rstrip(".") if decimals else "")
	return text, exactDecimals


_WORDS = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times", ast.Div: "divided by"}
_RANK = {ast.Add: 1, ast.Sub: 1, ast.Mult: 2, ast.Div: 2, ast.Pow: 3}


def _isPercent(node):
	return (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and isinstance(node.left, ast.Constant)
		and isinstance(node.right, ast.Constant) and node.right.value == 100 and not isinstance(node.right.value, bool))


def _isRoot(node):
	return (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant)
		and node.right.value == 0.5)


def _rank(node):
	if isinstance(node, ast.BinOp) and not _isPercent(node) and not _isRoot(node):
		return _RANK[type(node.op)]
	return 4


def _said(node):
	if isinstance(node, ast.Expression):
		return _said(node.body)
	if isinstance(node, ast.Constant):
		return numberText(_number(node))[0]
	if isinstance(node, ast.UnaryOp):
		inner = _said(node.operand)
		if isinstance(node.op, ast.UAdd):
			return inner
		return f"-{inner}" if isinstance(node.operand, ast.Constant) else f"minus ({inner})"
	if _isPercent(node):
		return f"{numberText(_number(node.left))[0]} percent"
	if _isRoot(node):
		return f"the square root of {_said(node.left)}"
	rank = _RANK[type(node.op)]

	def side(child, right=False):
		text = _said(child)
		childRank = _rank(child)
		if childRank < rank or (right and childRank == rank and not isinstance(node.op, (ast.Add, ast.Mult))) \
				or (isinstance(node.op, ast.Pow) and childRank <= rank):
			return f"({text})"
		return text

	if isinstance(node.op, ast.Pow):
		exponent = node.right.value if isinstance(node.right, ast.Constant) else None
		if exponent == 2:
			return f"{side(node.left)} squared"
		if exponent == 3:
			return f"{side(node.left)} cubed"
		return f"{side(node.left)} to the power of {side(node.right, True)}"
	if isinstance(node.op, ast.Mult) and _isPercent(node.left):
		return f"{_said(node.left)} of {side(node.right, True)}"
	return f"{side(node.left)} {_WORDS[type(node.op)]} {side(node.right, True)}"


def said(expression):
	"""An expression in words: "3 times 12 minus 7", "15 percent of 240", "(3 plus 4) times 2"."""
	return _said(parse(expression))


def answer(expression):
	"""(the sentence that says the sum and its result, the result's text, the value): "23 times 47 is 1,081." CalcError
	where it cannot be worked out."""
	value = evaluate(expression)
	text, exact = numberText(value)
	return f"{said(expression)} is {'' if exact else 'about '}{text}.", text, value


# --- A sum in the user's own words, read by plain code ---

_UNITS = {
	"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
	"eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
	"eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
	"eighty": 80, "ninety": 90}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000}
_LEAD = re.compile(
	r"^[^\w(.$£€¥-]*(?:(?:hey|ok(?:ay)?|so|please|quick(?:ly)?)[,\s]+)*(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?"
	r"(?:(?:tell\s+me|work\s+out|calculate|compute|figure\s+out|find)\s+)?(?:(?:what|how\s+much)\s+(?:is|'s|are|does|do)\s+|"
	r"what's\s+|whats\s+|calculate\s+|compute\s+|work\s+out\s+|figure\s+out\s+|solve\s+)?", re.IGNORECASE)
_TAIL = re.compile(r"\s*(?:,?\s*(?:please|thanks|thank\s+you))?\s*(?:equals?|make|come\s+to|give\s+me)?\s*[?.!=]*\s*$",
	re.IGNORECASE)
_TOKEN = re.compile(
	r"\d[\d,]*(?:\.\d+)?|\.\d+|square\s+root\s+of|to\s+the\s+power\s+of|multiplied\s+by|divided\s+by|times|plus|minus|"
	r"percent\s+of|per\s*cent\s+of|%\s*of|percent|per\s*cent|%|squared|cubed|over|take\s+away|[a-z]+|[-+*/×÷x^()]|\S",
	re.IGNORECASE)
_OPERATORS = {
	"+": "+", "plus": "+", "-": "-", "minus": "-", "take away": "-", "*": "*", "×": "*", "x": "*", "times": "*",
	"multiplied by": "*", "/": "/", "÷": "/", "divided by": "/", "over": "/", "^": "**", "to the power of": "**"}


def fromWords(text):
	"""The expression of a message that is nothing but a sum, in words or signs, read by plain code: "what's 23 times 47?"
	is "23 * 47". None where the message is anything more (a word problem goes to the model's small form)."""
	words = _TAIL.sub("", _LEAD.sub("", " ".join(str(text or "").split()), count=1))
	if not words or len(words) > MAX_LENGTH:
		return None
	tokens = [" ".join(token.lower().split()) for token in _TOKEN.findall(words)]
	out, numbers, operators = [], 0, 0
	pending = None
	at = 0

	def flush():
		nonlocal pending
		if pending is not None:
			out.append(str(pending))
			pending = None

	while at < len(tokens):
		token = tokens[at]
		if token[0].isdigit() or token.startswith("."):
			if pending is not None or (out and out[-1] not in ("+", "-", "*", "/", "**", "(")):
				return None
			out.append(token.replace(",", ""))
			numbers += 1
		elif token in _UNITS or token in _SCALES or token == "a" and at + 1 < len(tokens) and tokens[at + 1] in _SCALES:
			# A number in words: "twenty three", "two hundred", "a thousand".
			value = 0 if pending is None else pending
			if token == "a":
				value = value or 1
			elif token in _SCALES:
				value = (value or 1) * _SCALES[token]
			elif pending is not None and pending % 10 == 0 and pending % 100 != 0 and _UNITS[token] < 10:
				value = pending + _UNITS[token]
			elif pending is not None and pending >= 100 and pending % 100 == 0:
				value = pending + _UNITS[token]
			elif pending is not None:
				return None
			else:
				value = _UNITS[token]
			if pending is None:
				if out and out[-1] not in ("+", "-", "*", "/", "**", "("):
					return None
				numbers += 1
			pending = value
		elif token in ("and",) and pending is not None and pending >= 100:
			pass
		elif token in ("percent of", "per cent of", "% of"):
			flush()
			if not out or out[-1] in ("+", "-", "*", "/", "**", "("):
				return None
			out[-1] = f"({out[-1]}/100)"
			out.append("*")
			operators += 1
		elif token in ("percent", "per cent", "%"):
			flush()
			if not out or out[-1] in ("+", "-", "*", "/", "**", "("):
				return None
			out[-1] = f"({out[-1]}/100)"
		elif token in ("squared", "cubed"):
			flush()
			if not out:
				return None
			out.append("**")
			out.append("2" if token == "squared" else "3")
			operators += 1
		elif token == "square root of":
			flush()
			# The square root of what follows, up to the next operator: written as (...) ** 0.5.
			nxt = at + 1
			if nxt >= len(tokens):
				return None
			inner = fromWords(" ".join(tokens[nxt:]))
			if inner is None:
				single = tokens[nxt].replace(",", "")
				try:
					float(single)
				except ValueError:
					return None
				inner = single
				if nxt + 1 < len(tokens):
					return None
			out.append(f"({inner}) ** 0.5")
			numbers += 1
			operators += 1
			break
		elif token in _OPERATORS:
			flush()
			if token == "-" and (not out or out[-1] in ("+", "-", "*", "/", "**", "(")):
				out.append("-")
			else:
				if not out or out[-1] in ("+", "-", "*", "/", "**", "("):
					return None
				out.append(_OPERATORS[token])
				operators += 1
		elif token in ("(", ")"):
			flush()
			out.append(token)
		elif token in ("$", "£", "€", "¥", "the", "of", "by", "dollars", "euros", "pounds"):
			if token == "of" and not (out and out[-1] == "**"):
				return None
		else:
			return None
		at += 1
	flush()
	if numbers < 1 or operators < 1 or out[-1] in ("+", "-", "*", "/", "**"):
		return None
	expression = " ".join(out)
	try:
		evaluate(expression)
	except CalcError:
		return None
	return expression


# --- A word problem: whether a message asks to work a number out of numbers it gives ---

_NUMBERS = re.compile(r"(?<![\w.])[$£€¥]?\d[\d,]*(?:\.\d+)?%?|\b(?:" + "|".join(sorted(_UNITS, key=len, reverse=True)) + r")\b",
	re.IGNORECASE)
_CUES = re.compile(
	r"\b(?:how\s+(?:much|many)\b.*\b(?:left|remain|remaining|altogether|in\s+total|total|combined|together|each|per|more|less|"
	r"fewer|older|younger|longer|shorter|heavier|lighter|bigger|smaller|cost|costs|pay|save|saved|owe|share|change|tip|"
	r"interest|discount|tax|get|have|need|make|earn)|split|share|divided|divide|times|multiplied|plus|minus|subtract|add\s+up|"
	r"sum\s+of|average\s+of|percent|per\s*cent|tip|discount|twice|double|half\s+of|what'?s\s+my\s+share|each\s+(?:get|pay|person))\b",
	re.IGNORECASE)


def numbersOf(text):
	"""The numbers written in a text, as Fractions; "15%" gives 15 and 15/100."""
	found = []
	for match in _NUMBERS.finditer(str(text or "")):
		token = match.group(0).lower().lstrip("$£€¥")
		percent = token.endswith("%")
		token = token.rstrip("%").replace(",", "")
		try:
			value = fractions.Fraction(_UNITS[token]) if token in _UNITS else fractions.Fraction(token)
		except (ValueError, ZeroDivisionError):
			continue
		found.append(value)
		if percent:
			found.append(value / 100)
	return found


def asksToWorkOut(text):
	"""Whether a message gives at least two numbers and asks for a number worked out of them ("I bought 3 boxes of 12 eggs
	and used 7: how many are left?"). Kept narrow: a question about years or history with two numbers is not one."""
	return len(numbersOf(text)) >= 2 and _CUES.search(str(text or "")) is not None


def broughtIn(expression, message):
	"""The numbers of an expression the model wrote that are not in the user's message, as said: ["4"]. 100 is in a message
	that speaks of a percent."""
	given = set(numbersOf(message))
	if re.search(r"%|\bper\s*cent\b", str(message or ""), re.IGNORECASE):
		given.add(fractions.Fraction(100))
	try:
		tree = parse(expression)
	except CalcError:
		return []
	found = []
	for node in ast.walk(tree):
		if isinstance(node, ast.Constant) and not isinstance(node.value, bool):
			value = _number(node)
			if value not in given and not (value == fractions.Fraction(1, 2) and _isRootValue(tree, node)):
				text = numberText(value)[0]
				if text not in found:
					found.append(text)
	return found


def _isRootValue(tree, constant):
	return any(_isRoot(node) and node.right is constant for node in ast.walk(tree))
