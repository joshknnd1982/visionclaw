# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - spell checking with Hunspell and its English dictionaries, in the place of Windows' own spell
# checker (winspell.py). Hunspell is asked through its pipe (hunspell(1), "-a"): one line begins with ^, so that nothing in
# it is a command, and for each word an answer comes back: * and + and - for a word that is right, & with suggestions or #
# without for one that is not. Only reads; nothing is added to a dictionary.

import re
import subprocess

from ..claw import debuglog, host

DICTIONARIES = ("en_US", "en_GB")
SECONDS = 20
# As winspell.py has them: what is to be done about a word.
GET_SUGGESTIONS, DELETE = 1, 3
MAX_SUGGESTIONS = 5
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_TWICE = re.compile(r"\b([^\W\d_]+)(\s+)(\1)\b", re.IGNORECASE)
_ANSWER = re.compile(r"^& \S+ \d+ \d+: (.+)$")


def ask(words, dictionary):
	"""{word: None where the dictionary knows it, else its suggestions}. Raises OSError where Hunspell cannot be asked."""
	program = host.program("hunspell")
	if not program:
		raise OSError("the program hunspell is not installed")
	words = list(dict.fromkeys(words))
	try:
		done = subprocess.run([program, "-a", "-i", "utf-8", "-d", dictionary], input="".join(f"^{word}\n" for word in words).encode("utf-8"),
			stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=SECONDS)
	except subprocess.SubprocessError as e:
		raise OSError(str(e)) from e
	if done.returncode != 0:
		raise OSError(done.stderr.decode("utf-8", "replace").strip()[:200] or f"hunspell ended with {done.returncode}")
	# The first line says which program it is; then the answers to each line, and an empty line after them.
	answers = done.stdout.decode("utf-8", "replace").split("\n")[1:]
	found, at = {}, 0
	for word in words:
		wrong = None
		while at < len(answers) and answers[at].strip():
			said = answers[at]
			at += 1
			if said.startswith("&"):
				match = _ANSWER.match(said)
				wrong = [one.strip() for one in match.group(1).split(",")] if match else []
			elif said.startswith("#"):
				wrong = wrong or []
		at += 1
		found[word] = wrong
	return found


def realWords(words):
	"""{word: whether one of the dictionaries knows it}. Raises OSError where none could be asked."""
	real, trouble, asked = dict.fromkeys(words, False), None, False
	for dictionary in DICTIONARIES:
		try:
			answers = ask(words, dictionary)
		except OSError as e:
			trouble = e
			continue
		asked = True
		for word, wrong in answers.items():
			real[word] = real[word] or wrong is None
	if not asked:
		raise trouble or OSError("no dictionary")
	return real


class Proofer:
	"""What winspell.Proofer does, with Hunspell: check(text), suggest(word), close(), and broken."""

	def __init__(self, languages=None):
		self.broken = ""
		self._wrong = {}
		try:
			realWords(["word"])
		except OSError as e:
			self.broken = f"Hunspell could not be asked: {e}"

	def _look(self, words):
		words = [word for word in dict.fromkeys(words) if word not in self._wrong]
		if not words:
			return
		answers = []
		for dictionary in DICTIONARIES:
			try:
				answers.append(ask(words, dictionary))
			except OSError as e:
				debuglog.log("spelling", f"The dictionary {dictionary} could not be asked: {e}.")
		if not answers:
			raise OSError("Hunspell could not be asked")
		for word in words:
			known = any(one[word] is None for one in answers)
			self._wrong[word] = None if known else next((one[word] for one in answers if one[word]), [])

	def check(self, text):
		if self.broken:
			raise OSError(self.broken)
		text = str(text or "")
		words = [(found.start(), found.group().replace("’", "'")) for found in _WORD.finditer(text)]
		self._look([word for _at, word in words])
		found = [(at, len(word), GET_SUGGESTIONS, "") for at, word in words if self._wrong.get(word) is not None]
		found += [(twice.start(3), len(twice.group(3)), DELETE, "") for twice in _TWICE.finditer(text)]
		return sorted(found)

	def suggest(self, word):
		word = str(word or "").strip()
		if self.broken or not word:
			return []
		try:
			self._look([word])
		except OSError:
			return []
		return [one for one in self._wrong.get(word) or () if one != word][:MAX_SUGGESTIONS]

	def close(self):
		self._wrong = {}
