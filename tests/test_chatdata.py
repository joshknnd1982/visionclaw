# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Spreadsheets and calculations in the VisionClaw chat, Phase 4 of docs/PLAN-chatbot.md, with tables the test makes
(tests/databuild.py) and a scripted model:
- the small safe evaluator (claw/arithmetic.py): exact sums, how they are said, and everything it refuses;
- the table model (claw/documents/data.py): header rows, the kinds of column, the file's own totals, every operation,
  how a value is shown;
- what a message is taken for by plain code (claw/chatdata.py), and what it must be left alone for: talk, a question
  about a document's words, a picture, a summary;
- the model's small forms: the column names as the only choices, and what plain code refuses of what the model wrote;
- whole turns: an answer plain code worked out without a model, with the cells it used; the operation or a column
  chosen by the model and the number still Python's; a word problem written as a sum by the model and worked out by
  VisionClaw; a formula said by plain code and explained by the model, held against its cells; the very smallest model
  asked one field at a time and never asked for a sum;
- nothing of any of it is written to VisionClaw's log.
No model is run, nothing is installed, no file of the user's is read.

  python tests/test_chatdata.py
"""

import builtins
import json
import os
import shutil
import sys
import tempfile
import threading
import types
from fractions import Fraction

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import databuild  # noqa: E402
from visionClaw import chattools  # noqa: E402
from visionClaw.claw import arithmetic, busy, chatdata, chatdocs, debuglog, documents  # noqa: E402
from visionClaw.claw import runtime as runtimeModule  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.catalog import VISION  # noqa: E402
from visionClaw.claw.documents import data  # noqa: E402

failures = []


def check(name, condition, detail=""):
	if not condition:
		failures.append(f"{name}: {detail}")


EVERYDAY = {"id": "qwen9", "role": VISION, "name": "Qwen3.5 9B", "quant": "Q4_K_M", "small": False, "file": "a.gguf"}
TINY = {"id": "qwen08", "role": VISION, "name": "Qwen3.5 0.8B", "quant": "Q4_K_M", "small": True, "suggest": False,
	"file": "c.gguf"}


class Models:
	def __init__(self, entries):
		self.byId = {entry["id"]: entry for entry in entries}

	def get(self, ident):
		return self.byId.get(ident)

	def isInstalled(self, entry):
		return True

	def entries(self):
		return list(self.byId.values())

	def paths(self, entry):
		return [entry["file"]]

	def selected(self, role, preferred):
		return self.byId.get(preferred)


class Runtime:
	"""The real runtime's choice of model with a scripted engine: script(messages, options) gives the answer."""
	entry = runtimeModule.ModelRuntime.entry
	chatting = runtimeModule.ModelRuntime.chatting
	inChat = runtimeModule.ModelRuntime.inChat
	inHardCase = runtimeModule.ModelRuntime.inHardCase
	noting = runtimeModule.ModelRuntime.noting

	def __init__(self, models, settingsModel, script):
		self.catalog = models
		self._settings = lambda: {"visionModel": settingsModel, "coderModel": settingsModel}
		self._local = threading.local()
		self.script = script
		self.calls = []

	def contextCeiling(self, role):
		return None

	def gemmaThinking(self):
		return "follow"

	def loaded(self, role):
		return True

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		self.calls.append(([dict(m) for m in messages], dict(options or {})))
		debuglog.log("engine", "PRIVATE-ENGINE-PROMPT " + messages[-1]["content"])
		answer = self.script(messages, options or {})
		for at in range(0, len(answer), 5):
			if onText is not None:
				onText(answer[at:at + 5])
		return answer


class Speaker:
	def __init__(self, cancel, onFirst):
		self.fed, self.onFirst, self.cancel = [], onFirst, cancel

	def feed(self, text):
		if text and not self.fed:
			self.onFirst()
		if not self.cancel.is_set():
			self.fed.append(text)

	def flush(self):
		pass


def makeSession(entry, script, folder):
	models = Models([entry])
	runtime = Runtime(models, entry["id"], script)
	speakers, said = [], []
	plugin = types.SimpleNamespace(
		models=models, runtime=runtime, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=folder,
		workDir=os.path.join(folder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)

	def speaker(cancel, onFirst):
		speakers.append(Speaker(cancel, onFirst))
		return speakers[-1]

	session = chattools.Session(plugin, said.append, speaker, lambda f, *a: f(*a), model="")
	return session, runtime, speakers, said


def attach(session, paths):
	ended = []
	refused = session.attach(paths, ended.append)
	if refused:
		return refused
	session.thread.join(20)
	check("attach ended", not session.thread.is_alive() and ended)
	return ""


def turn(session, message):
	shown, ended = [], []
	refused = session.send(message, "auto", shown.append, ended.append)
	if refused:
		return refused, None, ""
	session.thread.join(20)
	check("turn ended", not session.thread.is_alive(), message)
	return "", ended[0] if ended else None, "".join(shown)


def formOf(options):
	"""The fields of the form a model is asked to fill in, or None where it is asked to write freely."""
	form = (options or {}).get("response_format")
	if not form:
		return None
	return list(form["json_schema"]["schema"].get("properties", {}))


def enumOf(options, field):
	return form_(options)["properties"][field].get("enum")


def form_(options):
	return options["response_format"]["json_schema"]["schema"]


# --- The small safe evaluator ---

def value(expression):
	return arithmetic.evaluate(expression)


check("times", value("23*47") == 1081)
check("exact tenths", value("0.1+0.2") == Fraction(3, 10), value("0.1+0.2"))
check("brackets", value("(3+4)*2") == 14)
check("order of operations", value("7+8*2") == 23)
check("percent", arithmetic.evaluate(arithmetic.fromWords("what is 15% of 240?")) == 36)
check("power", value("2**10") == 1024)
check("root", value("144**0.5") == 12, value("144**0.5"))
check("third", arithmetic.numberText(value("10/3")) == ("3.333333", False), arithmetic.numberText(value("10/3")))
for bad in ("__import__('os')", "2**99999", "1/0", "abs(3)", "[1, 2]", "'a'", "x", "1" * 300, "9" * 70 + "*2",
		"(-8)**0.5", "().__class__"):
	try:
		arithmetic.evaluate(bad)
		check("refused", False, bad)
	except arithmetic.CalcError:
		pass
check("said", arithmetic.said("23*47") == "23 times 47", arithmetic.said("23*47"))
percent = arithmetic.answer(arithmetic.fromWords("what is 15% of 240?"))
check("said percent", percent[0].startswith("15 percent of 240 is 36"), percent)
for message, expected in (("what's 23 times 47?", 1081), ("what is 15% of 240?", 36), ("how much is 1,250 divided by 4?",
		Fraction(625, 2)), ("what's 2 to the power of 10", 1024), ("what's the square root of 144?", 12),
		("what is 100 minus 37 plus 12", 75), ("twenty three times four", 92), ("(3+4)*2", 14)):
	found = arithmetic.fromWords(message)
	check("read from words", found is not None and arithmetic.evaluate(found) == expected, (message, found))
for message in ("tell me about the year 1969", "write a poem about 2 cats", "how many people lived in London in 1900 and in 2000?",
		"I have 2 questions about Paris", "call me at 555 1234", "what happened on 9 11"):
	check("talk is no sum", arithmetic.fromWords(message) is None, message)
check("word problem", arithmetic.asksToWorkOut("I bought 3 boxes of 12 eggs and used 7. How many eggs are left?"))
check("no word problem", not arithmetic.asksToWorkOut("how many people lived in London in 1900 and in 2000?"))
check("brought in", arithmetic.broughtIn("3*12-8", "I bought 3 boxes of 12 eggs and used 7") == ["8"],
	arithmetic.broughtIn("3*12-8", "I bought 3 boxes of 12 eggs and used 7"))

folder = tempfile.mkdtemp(prefix="vc-chatdata-")
try:
	debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
	paths, _set = databuild.buildSet("chat-data", folder)

	def attached(key):
		return chatdocs.Attached(paths[key], documents.read(paths[key]))

	sales, grades, expenses, visits, books, budget = (attached(key) for key in (
		"sales", "grades", "expenses", "visits", "books", "budget"))

	# --- The table model ---
	orders, targets = data.tablesOf(sales.doc)
	kinds = {column.name: column.kind for column in orders.columns}
	check("kinds", kinds["Amount"] == data.MONEY and kinds["Discount"] == data.PERCENT and kinds["Date"] == data.DATE
		and kinds["Quantity"] == data.NUMBER and kinds["Region"] == data.TEXT, kinds)
	check("identifier", orders.column("Order").identifier and orders.label is orders.column("Order"))
	check("total row apart", len(orders.rows) == 12 and [row.label for row in orders.totals] == ["Total"],
		[row.label for row in orders.totals])
	total = data.run(orders, data.Query(data.SUM, orders.column("Amount")))
	check("sum exact", abs(total.value - 2048.46) < 1e-9 and total.total is not None, total.value)
	check("cells used", chatdata._cells(total.used, orders) == "H2 to H13", chatdata._cells(total.used, orders))
	check("shown as money", data.show(2048.459, orders.column("Amount")) == ("$2,048.46", True),
		data.show(2048.459, orders.column("Amount")))
	check("half up", data.show(2.675, orders.column("Amount"))[0] == "$2.68", data.show(2.675, orders.column("Amount")))
	grouped = data.run(orders, data.Query(data.SUM, orders.column("Amount"), group=orders.column("Region")))
	check("groups", {group: round(float(amount), 2) for group, amount, _c, _r in grouped.groups} == {
		"North": 417.0, "South": 447.0, "East": 424.48, "West": 759.98}, grouped.groups)
	top = data.run(orders, data.Query(data.TOP, orders.column("Amount"), n=3))
	check("top with tie", [row.label for row, _v in top.listed] == ["Order 1005", "Order 1009", "Order 1003"]
		and [row.label for row in top.ties] == ["Order 1011"], ([row.label for row, _v in top.listed], top.ties))
	check("tie's cell used", "H12" in [one.ref for one in top.used], [one.ref for one in top.used])
	north = data.Query(data.LOOKUP, targets.column("Target"), other=targets.column("Last year"))
	north.op, north.row = data.CHANGE, next(row for row in targets.rows if row.label == "North")
	north.column, north.other = targets.column("Last year"), targets.column("Target")
	change = data.run(targets, north)
	check("percent change", "+31.58%" in chatdata.answerText(chatdata.Wish(chatdata.TABLE, sales, targets, north), change),
		chatdata.answerText(chatdata.Wish(chatdata.TABLE, sales, targets, north), change))
	monthly = data.tablesOf(budget.doc)[0]
	check("rows below apart", [row.label for row in monthly.below][:1] == ["Food share"], [row.label for row in monthly.below])
	csv = data.tablesOf(expenses.doc)[0]
	check("csv cells", csv.rows[0].values[0].ref == "A2", csv.rows[0].values[0].ref)
	word = data.tablesOf(visits.doc)[0]
	check("a document's table", word.label.name == "Month" and not word.sheet, word.label)

	# --- What a message is taken for ---
	def taken(message, files):
		return chatdata.wish(message, files)

	for message, files, op in (
			("what is the total of the Amount column?", [sales], data.SUM),
			("how many orders came from the North region?", [sales], data.COUNT),
			("how many lamps did we sell?", [sales], data.SUM),
			("which region had the most orders?", [sales], data.COUNT),
			("what's the average quantity?", [sales], data.AVERAGE),
			("list the orders over $150", [sales], data.LIST),
			("which day did we spend the most?", [expenses], data.SUM),
			("what was the most expensive item?", [expenses], data.MAX),
			("how many pages per day did I read for Dune?", [books], data.RATIO)):
		found = taken(message, files)
		check("taken", found is not None and found.kind == chatdata.TABLE and found.query.op == op and found.ready(),
			(message, found))
	found = taken("how many orders came from the North region?", [sales])
	text, forModel = chatdata.plainAnswer(found)
	check("count with cells", text.startswith("There are 4 rows where Region is North") and "D2, D5, D8 and D13" in text, text)
	check("note for the model", forModel.startswith("(VisionClaw worked this out by plain code"), forModel)
	found = taken("what's in cell H6?", [sales])
	check("cell", found.kind == chatdata.CELL and "=F6*G6" in chatdata.plainAnswer(found)[0], found)
	found = taken("what is the value of B10?", [budget])
	text = chatdata.plainAnswer(found)[0]
	check("formula without value", "keeps no value" in text and "=AVERAGE(B2:B5)" in text, text)
	found = taken("what's 23 times 47?", [])
	check("arithmetic", found.kind == chatdata.ARITH and "1,081" in chatdata.plainAnswer(found)[0], found)
	for message, files in (
			("tell me a joke", [sales]), ("summarize this spreadsheet", [sales]), ("list the sheets", [sales]),
			("what does the report say about the newsletter?", [visits]), ("describe the chart", [sales]),
			("tell me about the year 1969", []), ("write a poem about 2 cats", []),
			("how many people lived in London in 1900 and in 2000?", []), ("hello", [sales]),
			("what is the best way to keep a budget?", []), ("who wrote Dune?", [books])):
		check("left alone", taken(message, files) is None, (message, taken(message, files)))

	found = taken("who did worse on the final than on test 2?", [grades])
	text = chatdata.plainAnswer(found)[0]
	check("two columns compared", found.ready() and text.startswith("There are 2 rows where Final is less than Test 2")
		and "Eve" in text and "Finn" in text, text)
	found = taken("how many did better on the final than on test 1?", [grades])
	check("cells of both columns", "D2 to D9 and B2 to B9" in chatdata.plainAnswer(found)[0], chatdata.plainAnswer(found)[0])
	check("a column of days is the longest", taken("which book took the longest to read?", [books]).query.column.name == "Days")
	facts = chatdata.summaryFacts(sales)
	check("summary rows", facts[0].startswith("The sheet Orders has 12 rows of data") and "the row Total" in facts[0], facts[:1])
	check("summary total", any("Amount adds up to $2,048.46" in line and "the row Total says the same" in line
		for line in facts), facts)
	check("prices averaged", any("Unit price averages" in line for line in facts), facts)
	check("dates spanned", any("Date runs from March 2, 2026 to April 14, 2026" in line for line in facts), facts)
	check("no table, no facts", chatdata.summaryFacts(visits) == [])

	# A table inside a document, asked about in words: the document's words, not a column.
	garden = chatdocs.Attached(*(lambda p: (p, documents.read(p)))(databuild.build(
		{"file": "Garden.docx", "title": "Garden", "blocks": [["h", 1, "Costs"], ["table", [["Item", "Cost in dollars"], ["Seeds", "25"],
		["Rain barrel", "85"]]]]}, folder)))
	check("cost looked up", taken("how much does the rain barrel cost?", [garden]).query.op == data.LOOKUP)
	check("size is no cost", taken("how big is the rain barrel?", [garden]) is None)
	check("words about a row", taken("what does the guide say about the rain barrel?", [garden]) is None)
	asking = chatdocs.Attached(*(lambda p: (p, documents.read(p)))(databuild.build(
		{"file": "Trip.docx", "title": "Trip", "blocks": [["table", [["What", "Euros"], ["Train", "60"], ["Hotel", "240"]]]]}, folder)))
	check("a column called What", taken("what is the capital of Portugal?", [asking]) is None)
	# A guide with tables of keys and options attached (2026-12-21): the person who writes is no key I, one everyday word names no
	# row of a sentence, and "What it does" or "For" is no column a general question asks for.
	path = os.path.join(folder, "guide.md")
	with open(path, "w", encoding="utf-8") as handle:
		handle.write("# Keys\n\n| Choice | What it does |\n|---|---|\n| I | Turns the wheel up |\n| The start of a file | Reads its first lines |\n\n"
			"# Where\n\n| For | Where |\n|---|---|\n| NVDA | NVDA menu, Help |\n")
	guide = chatdocs.Attached(path, documents.read(path))
	for message in ("do I have to carry everything myself?", "I want to wipe everything and start again", "what is a black hole?",
			"what is the capital of Peru?", "give me three tips for a job interview"):
		check("a guide's tables", taken(message, [guide]) is None, (message, taken(message, [guide])))
	mentions = [mention.thing for mention, _column in chatdata._valueMentions(chatdata._Words("what does the key I do?"), chatdata.tablesOf([guide])[0][1])]
	check("the key I", mentions == ["I"], mentions)
	# One thing the table has no column for is asked of the whole document, whatever text of a cell it shares ("what is the club's
	# phone number?" was answered with the rows the club paid for, 2026-12-21).
	club = chatdocs.Attached(*(lambda p: (p, documents.read(p)))(databuild.build(
		{"file": "Club.docx", "title": "Club", "blocks": [["table", [["Item", "Paid by", "Cost"], ["Hose", "The club", "$20"],
		["Rain barrel", "The club", "$64"], ["Seeds", "Ann Lee", "$12"]]]]}, folder)))
	for message in ("what is the club's phone number?", "who is the club's treasurer?"):
		check(f"one thing the table has not: {message!r}", taken(message, [club]) is None, taken(message, [club]))
	check("what the club paid for", taken("what did the club pay for?", [club]).query.op == data.LIST)
	check("the hose's price", taken("how much was the hose?", [club]).query.op == data.LOOKUP)
	check("a column called What, named", taken("how much is the Hotel?", [asking]).query.column.name == "Euros")

	# --- The model's forms ---
	found = taken("how much more did the West region make than the East?", [sales])
	text = chatdata.plainAnswer(found)[0]
	check("difference of groups", "$335.50" in text and found.query.column.name == "Amount", text)
	found = taken("which is bigger, North or South?", [sales])
	check("two rows compared", found.query.op == data.DIFFERENCE and found.missing == ["column"], found)
	found = taken("what is the highest for Ava Brown?", [sales])
	check("a column missing", found.missing == ["column"] and found.query.op == data.MAX, found)
	system, question, schema = chatdata.valueForm(found)
	check("the column and a grouping", list(schema["properties"]) == ["column", "group by"], schema)
	check("grouping by texts", schema["properties"]["group by"]["enum"] == [chatdata.NO_GROUP, "Customer", "Region", "Product"],
		schema["properties"]["group by"])
	check("real names", set(schema["properties"]["column"]["enum"]) == {"Quantity", "Unit price", "Amount", "Discount", "Date"},
		schema["properties"]["column"]["enum"])
	check("no example in the form", "for example" not in (system + question).lower() and "e.g." not in system)
	refused = chatdata.withValues(found, {"column": "Profit"})
	check("column refused", isinstance(refused, str) and "did not choose a column" in refused, refused)
	found = taken("list the orders over $150", [sales])
	found.query.conditions = []
	refused = chatdata.withValues(found, {"condition column": "Customer", "condition test": data.IS,
		"condition value": "Zed Zimmer"})
	check("value refused", isinstance(refused, str) and "no row of the table has" in refused, refused)
	found = taken("list the orders over $150", [sales])
	found.query.conditions = []
	refused = chatdata.withValues(found, {"condition column": "Amount", "condition test": data.MORE, "condition value": "777"})
	check("number refused", isinstance(refused, str) and "neither in your question nor in the table" in refused, refused)
	found = chatdata.Wish(chatdata.TABLE, sales, orders, data.Query(None, orders.column("Amount")), ["operation"],
		message="the Amount?")
	system, question, schema = chatdata.operationForm(found)
	check("nothing to work out offered", chatdata.NO_OPERATION in schema["properties"]["operation"]["enum"])
	check("nothing to work out", chatdata.withOperation(found, {"operation": chatdata.NO_OPERATION}) is None)
	check("no choice", isinstance(chatdata.withOperation(found, {"operation": "guess"}), str))

	# --- Whole turns with a scripted model ---
	# Ava Brown's largest order, worked out here from the rows themselves.
	avaMost = "${:,.2f}".format(max(float(row.get(orders.column("Amount")).value) for row in orders.rows
		if row.get(orders.column("Customer")).text == "Ava Brown"))
	state = {"operation": "total", "column": "Amount", "expression": "3*12-7", "explain": "",
		"about": "It keeps track of a shop's orders by customer, region and product."}

	def script(messages, options):
		system, user = messages[0]["content"], messages[-1]["content"]
		fields = formOf(options)
		if fields is not None:
			if fields == ["operation"]:
				return json.dumps({"operation": state["operation"]})
			if fields == ["expression"]:
				return json.dumps({"expression": state["expression"]})
			answer = {}
			for field in fields:
				schema = form_(options)["properties"][field]
				if field == "column":
					answer[field] = state["column"]
				elif "enum" in schema:
					answer[field] = schema["enum"][0]
				elif schema.get("type") == "integer":
					answer[field] = 3
				else:
					answer[field] = ""
			return json.dumps(answer)
		if "explain" in user.lower() and "holds the formula" in user:
			return state["explain"]
		if "what the workbook is for" in system:
			return state["about"]
		return "Talking freely."

	session, runtime, speakers, said = makeSession(EVERYDAY, script, folder)
	check("attached", attach(session, [paths["sales"]]) == "")
	before = len(runtime.calls)
	refused, done, shown = turn(session, "what is the total of the Amount column?")
	check("plain without model", len(runtime.calls) == before and "$2,048.46" in shown and "H2 to H13" in shown, shown)
	check("spoken as is", "".join(speakers[-1].fed).startswith(shown), speakers[-1].fed)
	check("note kept", done.forModel.startswith("(VisionClaw worked this out"), done.forModel)
	words, page = session.whereAnswer()
	check("where", "Shop sales.xlsx" in words, words)

	# The model fills in only the column; the difference is Python's.
	before = len(runtime.calls)
	refused, done, shown = turn(session, "what is the highest for Ava Brown?")
	asked = runtime.calls[before:]
	check("one form", len(asked) == 1 and formOf(asked[0][1]) == ["column", "group by"], [formOf(call[1]) for call in asked])
	check("highest by Python", avaMost in shown and "Read with the model's help" in shown, (avaMost, shown))

	# A column the table does not have: nothing is worked out, and no number of the model's is said.
	state["column"] = "Profit"
	refused, done, shown = turn(session, "what is the highest for Ava Brown?")
	check("refused column said", "did not choose a column" in shown and "So nothing was worked out" in shown, shown)
	state["column"] = "Amount"

	# The operation chosen by the model, or nothing to work out (then it talks).
	found = chatdata.wish("the Amount for the West region?", session.files)
	check("operation missing", found is not None and found.missing == ["operation"], found)
	refused, done, shown = turn(session, "the Amount for the West region?")
	check("operation by model", "$759.98" in shown and "Read with the model's help as: total of Amount" in shown, shown)
	state["operation"] = chatdata.NO_OPERATION
	refused, done, shown = turn(session, "the Amount for the West region?")
	check("nothing to work out talks", shown == "Talking freely.", shown)
	state["operation"] = "total"

	# A word problem: the model writes the sum, VisionClaw works it out.
	refused, done, shown = turn(session, "I bought 3 boxes of 12 eggs and used 7. How many eggs are left?")
	check("word problem", "is 29" in shown and "the sum the model read" in shown, shown)
	state["expression"] = "3*12-8"
	refused, done, shown = turn(session, "I bought 3 boxes of 12 eggs and used 7. How many eggs are left?")
	check("brought in said", "brought in 8" in shown, shown)
	state["expression"] = "__import__('os')"
	refused, done, shown = turn(session, "I bought 3 boxes of 12 eggs and used 7. How many eggs are left?")
	check("bad sum talks", shown == "Talking freely.", shown)
	state["expression"] = ""
	refused, done, shown = turn(session, "I bought 3 boxes of 12 eggs and used 7. How many eggs are left?")
	check("no sum talks", shown == "Talking freely.", shown)
	refused, done, shown = turn(session, "what's 23 times 47?")
	check("plain sum", shown.startswith("23 times 47 is 1,081."), shown)

	# A formula: said by plain code, explained by the model, held against its cells.
	check("budget attached", attach(session, [paths["budget"]]) == "")
	state["explain"] = "It divides the food spending, 450, by the total, 1780, so food is a quarter of the month."
	refused, done, shown = turn(session, "explain the formula in B8")
	check("formula then explanation", shown.startswith("Cell B8") and "=B3/B6" in shown and "It divides the food spending"
		in shown, shown)
	check("explanation kept for the model", "It divides" in done.forModel, done.forModel)
	state["explain"] = "It divides 450 by 1780. That makes 31 percent of the budget."
	refused, done, shown = turn(session, "explain the formula in B8")
	check("made-up number stopped", "31 percent" not in shown and "divides 450 by 1780" in shown
		and "went on to name 31" in shown + done.added and "explain the formula" not in shown + done.added, (shown, done.added))
	check("the cell as the file shows it", "shows 25.28%" in shown, shown)

	# A workbook summarized: its numbers said first by plain code, then the model says what it is for, with no number.
	refused, done, shown = turn(session, "summarize Shop sales.xlsx")
	check("summary facts first", shown.startswith("The sheet Orders has 12 rows of data") and "$2,048.46" in shown
		and shown.rstrip().endswith("by customer, region and product."), shown)
	state["about"] = "It records 11 individual orders across four regions."
	refused, done, shown = turn(session, "summarize Shop sales.xlsx")
	check("a number of the model's stopped", "11 individual" not in shown and "went on to name 11" in shown + done.added,
		(shown, done.added))

	# The very smallest model: never asked for a sum, one field at a time, no explanation of its own.
	tiny, tinyRuntime, _tinySpeakers, _tinySaid = makeSession(TINY, script, folder)
	attach(tiny, [paths["sales"], paths["budget"]])
	state["expression"] = "3*12-7"
	before = len(tinyRuntime.calls)
	refused, done, shown = turn(tiny, "I bought 3 boxes of 12 eggs and used 7. How many eggs are left?")
	check("tiny writes no sum", all(formOf(call[1]) != ["expression"] for call in tinyRuntime.calls[before:])
		and shown == "Talking freely.", shown)
	before = len(tinyRuntime.calls)
	refused, done, shown = turn(tiny, "what is the highest for Ava Brown?")
	check("tiny one field", all(len(formOf(call[1]) or []) <= 1 for call in tinyRuntime.calls[before:])
		and avaMost in shown, (shown, [formOf(call[1]) for call in tinyRuntime.calls[before:]]))
	before = len(tinyRuntime.calls)
	refused, done, shown = turn(tiny, "explain the formula in B8")
	check("tiny formula plain", len(tinyRuntime.calls) == before and "=B3/B6" in shown, shown)

	# Nothing of any of it in VisionClaw's log.
	debuglog.log("test", "AFTER-THE-CHAT")
	logText = open(debuglog.path(), encoding="utf-8").read()
	for word in ("Amount", "2,048.46", "eggs", "PRIVATE-ENGINE-PROMPT", "B3/B6", "Shop sales", "West region"):
		check("not in the log", word.lower() not in logText.lower(), word)
	check("log works", "AFTER-THE-CHAT" in logText)
finally:
	debuglog.stop()
	shutil.rmtree(folder, ignore_errors=True)

if failures:
	print("\n".join(failures))
	print(f"{len(failures)} failed")
	sys.exit(1)
print("OK")
