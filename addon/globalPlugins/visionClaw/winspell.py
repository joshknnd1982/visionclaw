# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Windows' own spell checker, asked which words of a request are real words, so that VisionClaw never
# "corrects" a real word it happens not to know (claw/spelling.py). Only reading: nothing is added to, ignored in or
# taken from the user's dictionaries, and no word is changed here. Nothing goes online: the spell checker is part of
# Windows (Windows 8 and later) and runs out of process on this computer. No NVDA imports, so that it can be tried with
# plain Python; NVDA ships comtypes.
#
# Read on 2026-11-25:
#   - the interfaces and the order of their methods, from the Windows SDK's header on the owner's computer,
#     Windows Kits\10\Include\10.0.26100.0\um\spellcheck.h: ISpellCheckerFactory {8E018A9D-2415-4677-BF08-794EA61F94BB}
#     (get_SupportedLanguages, IsSupported, CreateSpellChecker), ISpellChecker {B6FD0B71-E2BC-4653-8D05-F197E412770B}
#     (get_LanguageTag, Check, Suggest, Add, Ignore, AutoCorrect, GetOptionValue, get_OptionIds, get_Id,
#     get_LocalizedName, add_SpellCheckerChanged, remove_SpellCheckerChanged, GetOptionDescription,
#     ComprehensiveCheck), IEnumSpellingError {803E3BD4-2828-4410-8290-418D1D73C762} (Next), ISpellingError
#     {B7C82D61-FBE8-4B47-9B27-6C0D2E0DE0A3} (get_StartIndex, get_Length, get_CorrectiveAction, get_Replacement), and the
#     class SpellCheckerFactory {7AB36653-1796-484B-BDFA-E74F1DB7C1DC};
#   - on Microsoft Learn: "ISpellChecker::Check method" (a correct text gives an empty enumeration), "IEnumSpellingError::
#     Next method" (S_FALSE: no error left), "ISpellCheckerFactory::CreateSpellChecker method" and "::IsSupported method"
#     (a BCP47 language tag), "CORRECTIVE_ACTION enumeration" (NONE 0, GET_SUGGESTIONS 1, REPLACE 2, DELETE 3), and
#     "About the Spell Checking API" (out of process; returned strings are freed with CoTaskMemFree; standard RPC
#     timeouts apply). Read them again before changing anything here; write no interface from memory.
# Only Check is called, with one word at a time, and IsSupported and CreateSpellChecker to make the checker. A word is
# real where Check finds no error in it. The user's own dictionary of Windows counts, as Windows makes it count.
#
# Proofer (Group 8a, idea 7 of docs/PLAN-chatbot.md: an attached document proofread in the VisionClaw chat) asks more of the
# same checker, read on Microsoft Learn on 2026-12-17: "ISpellChecker::Check method" (the text's errors, as an
# IEnumSpellingError), "ISpellChecker::Suggest method" (an IEnumString of suggestions; S_FALSE where the word is spelled
# right, and then the one string is the word itself), "ISpellingError interface" with its get_StartIndex, get_Length,
# get_CorrectiveAction and get_Replacement ("empty unless the corrective action is REPLACE"; the string is the caller's to
# free with CoTaskMemFree), "CORRECTIVE_ACTION enumeration" (REPLACE: "the user does not need to be prompted"; DELETE: the
# user is "prompted to delete the indicated text", as for a word written twice), and "IEnumString::Next" (the caller frees
# each string). IEnumString {00000101-0000-0000-C000-000000000046} and the order of its methods (Next, Skip, Reset, Clone)
# were read in Windows Kits\10\Include\10.0.26100.0\um\objidl.h the same day. StartIndex and Length count UTF-16 units,
# which are turned into Python's characters here. Still only reading: Add, Ignore and AutoCorrect are never called, and
# nothing is written to the user's dictionaries.

import threading

from .claw import host

# Which spellings count: American English, then British English, as Windows has them. A word either knows is real.
LANGUAGES = ("en-US", "en-GB")
# At most this many words are asked about in one go, and a word is looked at once while NVDA runs.
MAX_WORDS = 60
MAX_KEPT = 5000

_CLSID_FACTORY = "{7AB36653-1796-484B-BDFA-E74F1DB7C1DC}"


def _interfaces():
	"""The four interfaces as comtypes needs them, in the order of the header. Made only when asked for."""
	import ctypes
	from ctypes import POINTER, c_ulong, c_int, c_void_p
	from ctypes.wintypes import BOOL, LPCWSTR, LPWSTR, DWORD, BYTE
	from comtypes import GUID, HRESULT, IUnknown, COMMETHOD

	class IEnumString(IUnknown):
		_iid_ = GUID("{00000101-0000-0000-C000-000000000046}")
		_methods_ = [
			COMMETHOD([], HRESULT, "Next", (["in"], c_ulong, "celt"), (["in"], POINTER(c_void_p), "rgelt"),
				(["in"], POINTER(c_ulong), "fetched")),
			COMMETHOD([], HRESULT, "Skip", (["in"], c_ulong, "celt")),
			COMMETHOD([], HRESULT, "Reset"),
			COMMETHOD([], HRESULT, "Clone", (["out"], POINTER(c_void_p), "value")),
		]

	class ISpellingError(IUnknown):
		_iid_ = GUID("{B7C82D61-FBE8-4B47-9B27-6C0D2E0DE0A3}")
		_methods_ = [
			COMMETHOD(["propget"], HRESULT, "StartIndex", (["out", "retval"], POINTER(c_ulong), "value")),
			COMMETHOD(["propget"], HRESULT, "Length", (["out", "retval"], POINTER(c_ulong), "value")),
			COMMETHOD(["propget"], HRESULT, "CorrectiveAction", (["out", "retval"], POINTER(c_int), "value")),
			# The string is VisionClaw's to free (CoTaskMemFree), so it is taken as a bare pointer.
			COMMETHOD([], HRESULT, "get_Replacement", (["in"], POINTER(c_void_p), "value")),
		]

	class IEnumSpellingError(IUnknown):
		_iid_ = GUID("{803E3BD4-2828-4410-8290-418D1D73C762}")
		_methods_ = [
			COMMETHOD([], HRESULT, "Next", (["out"], POINTER(POINTER(ISpellingError)), "value")),
		]

	class ISpellChecker(IUnknown):
		_iid_ = GUID("{B6FD0B71-E2BC-4653-8D05-F197E412770B}")
		_methods_ = [
			COMMETHOD(["propget"], HRESULT, "LanguageTag", (["out", "retval"], POINTER(LPWSTR), "value")),
			COMMETHOD([], HRESULT, "Check", (["in"], LPCWSTR, "text"),
				(["out", "retval"], POINTER(POINTER(IEnumSpellingError)), "value")),
			COMMETHOD([], HRESULT, "Suggest", (["in"], LPCWSTR, "word"), (["out"], POINTER(POINTER(IEnumString)), "value")),
			# The rest are named so that the table has every place; none of them is ever called.
			COMMETHOD([], HRESULT, "Add", (["in"], LPCWSTR, "word")),
			COMMETHOD([], HRESULT, "Ignore", (["in"], LPCWSTR, "word")),
			COMMETHOD([], HRESULT, "AutoCorrect", (["in"], LPCWSTR, "fromWord"), (["in"], LPCWSTR, "toWord")),
			COMMETHOD([], HRESULT, "GetOptionValue", (["in"], LPCWSTR, "optionId"), (["out"], POINTER(BYTE), "value")),
			COMMETHOD(["propget"], HRESULT, "OptionIds", (["out"], POINTER(c_void_p), "value")),
			COMMETHOD(["propget"], HRESULT, "Id", (["out"], POINTER(LPWSTR), "value")),
			COMMETHOD(["propget"], HRESULT, "LocalizedName", (["out"], POINTER(LPWSTR), "value")),
			COMMETHOD([], HRESULT, "add_SpellCheckerChanged", (["in"], c_void_p, "handler"), (["out"], POINTER(DWORD), "cookie")),
			COMMETHOD([], HRESULT, "remove_SpellCheckerChanged", (["in"], DWORD, "cookie")),
			COMMETHOD([], HRESULT, "GetOptionDescription", (["in"], LPCWSTR, "optionId"), (["out"], POINTER(c_void_p), "value")),
			COMMETHOD([], HRESULT, "ComprehensiveCheck", (["in"], LPCWSTR, "text"), (["out"], POINTER(c_void_p), "value")),
		]

	class ISpellCheckerFactory(IUnknown):
		_iid_ = GUID("{8E018A9D-2415-4677-BF08-794EA61F94BB}")
		_methods_ = [
			COMMETHOD(["propget"], HRESULT, "SupportedLanguages", (["out"], POINTER(c_void_p), "value")),
			COMMETHOD([], HRESULT, "IsSupported", (["in"], LPCWSTR, "languageTag"), (["out", "retval"], POINTER(BOOL), "value")),
			COMMETHOD([], HRESULT, "CreateSpellChecker", (["in"], LPCWSTR, "languageTag"),
				(["out", "retval"], POINTER(POINTER(ISpellChecker)), "value")),
		]

	return ISpellCheckerFactory, ISpellChecker, IEnumSpellingError, ISpellingError, ctypes, IEnumString


class Speller:
	"""Which words Windows' spell checker takes for real words. realWords(words) gives the set of those that are; where
	Windows cannot be asked, the empty set, and the words count as unknown, as without it. Safe from any thread: each
	call makes its own checker in the calling thread's own apartment and lets it go again."""

	def __init__(self, languages=LANGUAGES):
		self.languages = tuple(languages)
		self._kept = {}
		self._lock = threading.Lock()
		self.broken = ""

	def realWords(self, words):
		words = [str(w) for w in words or () if str(w).isalpha()][:MAX_WORDS]
		with self._lock:
			unknown = [w for w in words if w.lower() not in self._kept]
		if unknown and not self.broken:
			for word, real in self._ask(unknown).items():
				with self._lock:
					if len(self._kept) >= MAX_KEPT:
						self._kept.clear()
					self._kept[word.lower()] = real
		with self._lock:
			return {w.lower() for w in words if self._kept.get(w.lower())}

	def _ask(self, words):
		"""Each word with whether one of the languages takes it as spelled right. Never raises."""
		if host.LINUX:
			from .onlinux import speller
			try:
				return speller.realWords(words)
			except OSError as e:
				self.broken = f"Hunspell could not be asked: {e}"
				return {}
		found = {}
		try:
			import comtypes
			import comtypes.client
			Factory, _Checker, _Enum, _Error, _ctypes, _Strings = _interfaces()
		except Exception as e:
			self.broken = f"comtypes is not there: {e}"
			return found
		initialised = False
		try:
			try:
				comtypes.CoInitialize()
				initialised = True
			except OSError:
				pass  # the thread has an apartment already
			factory = comtypes.client.CreateObject(_CLSID_FACTORY, interface=Factory)
			checkers = []
			for language in self.languages:
				try:
					if factory.IsSupported(language):
						checkers.append(factory.CreateSpellChecker(language))
				except Exception:
					continue
			if not checkers:
				self.broken = "Windows has no English spell checker"
				return found
			for word in words:
				forms = (word, word[:1].upper() + word[1:]) if word.islower() else (word,)
				found[word] = any(self._right(checker, form) for checker in checkers for form in forms)
		except Exception as e:
			self.broken = f"{type(e).__name__}: {e}"
		finally:
			if initialised:
				try:
					comtypes.CoUninitialize()
				except Exception:
					pass
		return found

	@staticmethod
	def _right(checker, word):
		"""Whether Check finds no error in a word. An error that asks only to delete a repeated word does not count."""
		errors = checker.Check(word)
		try:
			error = errors.Next()
		except Exception:
			return True
		return not bool(error)


# What a CorrectiveAction says (the CORRECTIVE_ACTION enumeration).
GET_SUGGESTIONS, REPLACE, DELETE = 1, 2, 3
# At most this many characters of one place are checked at once, and this many suggestions read for a word.
MAX_TEXT = 20000
MAX_SUGGESTIONS = 8


def _pythonIndex(text):
	"""A list giving, for each UTF-16 unit of text, the index of its character in Python's string (and one past the end)."""
	places = []
	for at, char in enumerate(text):
		places.append(at)
		if ord(char) > 0xFFFF:
			places.append(at)
	places.append(len(text))
	return places


class Proofer:
	"""Windows' spell checker for proofreading a document (claw/chatproof.find): check(text) gives the words it does not
	know and a word written twice, as [(start, length, action, replacement)] in Python's characters; suggest(word) gives its
	suggestions. Made in the thread that uses it and let go there with close(); broken says why it could not be made ("" where
	it could). A word counts as unknown only where every English spelling Windows has (American and British) finds it so,
	so that "colour" and "color" are both right. Only reading."""

	def __init__(self, languages=LANGUAGES):
		self.broken = ""
		self._checkers = []
		self._factory = None
		self._initialised = False
		self._free = None
		try:
			import comtypes
			import comtypes.client
			Factory, _Checker, _Enum, _Error, ctypes, _Strings = _interfaces()
		except Exception as e:
			self.broken = f"comtypes is not there: {e}"
			return
		self._ctypes = ctypes
		try:
			try:
				comtypes.CoInitialize()
				self._initialised = True
			except OSError:
				pass  # the thread has an apartment already
			free = ctypes.windll.ole32.CoTaskMemFree
			free.argtypes = [ctypes.c_void_p]
			free.restype = None
			self._free = free
			self._factory = comtypes.client.CreateObject(_CLSID_FACTORY, interface=Factory)
			for language in languages:
				try:
					if self._factory.IsSupported(language):
						self._checkers.append(self._factory.CreateSpellChecker(language))
				except Exception:
					continue
			if not self._checkers:
				self.broken = "Windows has no English spell checker"
		except Exception as e:
			self.broken = f"{type(e).__name__}: {e}"

	def _errors(self, checker, text):
		"""Every error Check finds in text, as [(start, end, action, replacement)] in UTF-16 units."""
		ctypes = self._ctypes
		found = []
		errors = checker.Check(text)
		while True:
			error = errors.Next()
			if not error:
				break
			pointer = ctypes.c_void_p()
			replacement = ""
			try:
				error.get_Replacement(ctypes.byref(pointer))
				if pointer.value:
					replacement = ctypes.wstring_at(pointer.value)
			finally:
				if pointer.value:
					self._free(pointer)
			start, length = int(error.StartIndex), int(error.Length)
			found.append((start, start + length, int(error.CorrectiveAction), replacement))
		return found

	def check(self, text):
		"""The words of text Windows does not know, and a word written twice, as [(start, length, action, replacement)] in
		Python's characters. Raises where Windows cannot be asked."""
		if self.broken:
			raise OSError(self.broken)
		text = str(text or "")[:MAX_TEXT]
		if not text.strip():
			return []
		places = _pythonIndex(text)
		first = self._errors(self._checkers[0], text)
		others = [{(start, end) for start, end, action, _r in self._errors(checker, text) if action != DELETE}
			for checker in self._checkers[1:]]
		found = []
		for start, end, action, replacement in first:
			if action != DELETE and any((start, end) not in other for other in others):
				continue
			if not 0 <= start < end < len(places):
				continue
			at, until = places[start], places[end]
			if until > at:
				found.append((at, until - at, action, replacement))
		return found

	def suggest(self, word):
		"""Windows' suggestions for a word, best first, without the word itself; [] where it has none or the word is right.
		From the first spelling that has any."""
		if self.broken:
			return []
		ctypes = self._ctypes
		word = str(word or "").strip()
		if not word:
			return []
		for checker in self._checkers:
			found = []
			strings = checker.Suggest(word)
			while len(found) < MAX_SUGGESTIONS:
				cell = (ctypes.c_void_p * 1)()
				got = ctypes.c_ulong(0)
				strings.Next(1, cell, ctypes.byref(got))
				if not got.value or not cell[0]:
					break
				try:
					one = ctypes.wstring_at(cell[0])
				finally:
					self._free(cell[0])
				if one and one != word and one not in found:
					found.append(one)
			if found:
				return found
		return []

	def close(self):
		"""Let the checkers go, in the thread that made them."""
		self._checkers = []
		self._factory = None
		if self._initialised:
			self._initialised = False
			try:
				import gc
				import comtypes
				gc.collect()
				comtypes.CoUninitialize()
			except Exception:
				pass


if host.LINUX:
	from .onlinux.speller import Proofer  # noqa: F401, F811
