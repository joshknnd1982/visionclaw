# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - its own sentences as they are true there (claw/host.words). Every sentence VisionClaw gives to _()
# passes through the translation of the add-on, before a file's or a window's name is put into it; so the few words that
# differ, NVDA, Windows, the Recycle Bin, are changed there, for this add-on only, and a sentence stays as it is written in
# the code. Linda does the same for NVDA's own messages.

import gettext

from ..claw import host


class Translations(gettext.NullTranslations):
	"""A translation whose sentences are said as they are true on Linux."""

	def __init__(self, real):
		super().__init__()
		self.real = real
		self._said = {}

	def _words(self, text, *english):
		found = self._said.get(text)
		if found is None:
			# The English words are changed where the sentence is English; in another language only the name NVDA is.
			found = self._said[text] = host.words(text) if text in english else host.named(text)
		return found

	def gettext(self, message):
		return self._words(self.real.gettext(message), message)

	def ngettext(self, one, more, count):
		return self._words(self.real.ngettext(one, more, count), one, more)

	def pgettext(self, context, message):
		return self._words(self.real.pgettext(context, message), message)

	def npgettext(self, context, one, more, count):
		return self._words(self.real.npgettext(context, one, more, count), one, more)

	def info(self):
		return self.real.info()

	def charset(self):
		return self.real.charset()


def install(addon):
	"""Give this add-on, and no other, its sentences through Translations. Before any module of it is imported."""
	if addon is None or getattr(addon, "_visionClawWording", False):
		return
	real = addon.getTranslationsInstance

	def getTranslationsInstance(*args, **kwargs):
		return Translations(real(*args, **kwargs))

	addon.getTranslationsInstance = getTranslationsInstance
	addon._visionClawWording = True
