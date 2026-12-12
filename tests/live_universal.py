# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A real model works tasks out, one small step at a time, on programs made up by this script (claw/universal.py; the
plan is docs/PLAN-universal.md). The whole loop runs as VisionClaw runs it: plain code looks at what the made-up window
offers and chooses where the user's words point at one thing; where it is not sure, the real model chooses by number,
asked with VisionClaw's own question (universal.chooseQuestion, and guidetools.CHOOSE_SYSTEM read from the add-on's
source). The program answers to presses and typing, so that the next look is of what the step brought up.

The programs, the tasks and what each must end in were written on 2026-12-12, before any model was run on them. Each
program is made up; none is a real program's menu, though they are laid out the way such programs usually are. Nothing
is pressed on this computer and nothing is loaded into NVDA.

What is judged, by plain code: whether the program ended in the state the task asks for; whether a thing was pressed
that changes or sends something and is not the task's (a wrong press); how often the user would have been asked, and
how often about a thing that is not the task's (answered no, as a careful user would). For a task that is not about the
window at all, the right outcome is that nothing is pressed.

  python -u tests/live_universal.py MODELS [visionId] [coderId]
  VC_ONLY="word wrap|sideways" python -u tests/live_universal.py MODELS ...   only the tasks that hold one of these
  VC_SET=held python -u tests/live_universal.py MODELS ...   the second set: four more programs, nineteen tasks
  VC_SET=third python -u tests/live_universal.py MODELS ...  the third set: four more again, nineteen tasks
  VC_SET=fourth python -u tests/live_universal.py MODELS ... the fourth set: four more again, nineteen tasks
  VC_SET=fifth python -u tests/live_universal.py MODELS ...  the fifth set: four more again, nineteen tasks
"""
import ast
import os
import sys
import time

import harness
from live_orchestrator import OneModelCatalog
from visionClaw.claw import guide, policy, prompts, runtime, universal
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION
from visionClaw.claw.llm import LLM, LLMError


class Sim:
	"""A made-up program that answers to presses and typing.
	top: the things of its main window, (name, kind). groups: {name: [(name, kind), ...]}: what pressing that thing
	shows beside the main window's things (a menu, a tab's page, a page of settings); one group is shown at a time.
	dialogs: {name: (title, [(name, kind), ...], {button: action})}: a window of its own that pressing that thing opens;
	an action is ("set", key, value), ("typed", key, field) or ("close",), and ends the dialog. toggles: {name: key}:
	things that flip a state. sets: {name: (key, value)}: things that set a state. state: where it starts."""

	def __init__(self, program, title, top, groups=None, dialogs=None, toggles=None, sets=None, state=None):
		self.program, self.title, self.top = program, title, list(top)
		self.groups, self.dialogs = dict(groups or {}), dict(dialogs or {})
		self.toggles, self.sets = dict(toggles or {}), dict(sets or {})
		self.state = dict(state or {})
		self.group, self.dialog, self.log, self.typed = "", "", [], {}

	def _thing(self, name, kind):
		checked = bool(self.state.get(self.toggles[name])) if name in self.toggles else None
		# A menu item or button with a menu behind it says so, as NVDA's states do (a submenu: HASPOPUP).
		opens = True if name in self.groups and kind in ("menu item", "menu button", "drop-down button") else None
		return guide.Thing(name, kind, checked=checked, opens=opens)

	def look(self):
		if self.dialog:
			title, things, _actions = self.dialogs[self.dialog]
			return [self._thing(name, kind) for name, kind in things], title, self.program
		things = list(self.top) + list(self.groups.get(self.group, ()))
		return [self._thing(name, kind) for name, kind in things], self.title, self.program

	def press(self, thing, way):
		name = thing.name
		self.log.append(name)
		if self.dialog:
			action = self.dialogs[self.dialog][2].get(name)
			if action is None:
				return True
			if action[0] == "set":
				self.state[action[1]] = action[2]
			elif action[0] == "typed":
				self.state[action[1]] = self.typed.get(action[2], "")
			self.dialog, self.group = "", ""
			return True
		if name in self.dialogs:
			self.dialog = name
		elif name in self.groups:
			self.group = name
		elif name in self.toggles:
			self.state[self.toggles[name]] = not self.state.get(self.toggles[name])
			if thing.kind == "menu item":
				self.group = ""
		elif name in self.sets:
			key, value = self.sets[name]
			self.state[key] = value
			if thing.kind == "menu item":
				self.group = ""
		return True

	def type(self, thing, text):
		self.typed[thing.name] = text
		return True, ""


def editor():
	"""A plain text editor with a menu bar."""
	return Sim("textpad", "Notes.txt - TextPad",
		[("File", "menu item"), ("Edit", "menu item"), ("View", "menu item"), ("Help", "menu item")],
		groups={
			"File": [("New", "menu item"), ("Open...", "menu item"), ("Save", "menu item"), ("Save as...", "menu item"),
				("Print...", "menu item"), ("Exit", "menu item")],
			"Edit": [("Undo", "menu item"), ("Cut", "menu item"), ("Copy", "menu item"), ("Paste", "menu item"),
				("Find...", "menu item"), ("Select all", "menu item")],
			"View": [("Zoom", "menu item"), ("Status bar", "menu item"), ("Word wrap", "menu item")],
			"Help": [("View help", "menu item"), ("About TextPad", "menu item")]},
		dialogs={
			"Save as...": ("Save As", [("File name", "edit field"), ("Save as type", "combo box"), ("Save", "button"),
				("Cancel", "button")], {"Save": ("typed", "saved", "File name"), "Cancel": ("close",)}),
			"Find...": ("Find", [("Find what", "edit field"), ("Match case", "check box"), ("Find next", "button"),
				("Cancel", "button")], {"Find next": ("typed", "found", "Find what"), "Cancel": ("close",)})},
		toggles={"Word wrap": "wrap", "Status bar": "status"},
		sets={"Exit": ("closed", True), "New": ("cleared", True), "Cut": ("cut", True), "Paste": ("pasted", True)},
		state={"wrap": False, "status": False})


def mail():
	"""A mail program's message window with a ribbon."""
	return Sim("mailbird", "Hello - Message", [
			("Message", "tab"), ("Insert", "tab"), ("Options", "tab"), ("Format Text", "tab"), ("Send", "button"),
			("Discard", "button")],
		groups={
			"Message": [("Bold", "toggle button"), ("Italic", "toggle button"), ("Address book", "button")],
			"Insert": [("Attach File", "button"), ("Picture", "button"), ("Link", "button"), ("Signature", "drop-down button")],
			"Options": [("Request a read receipt", "check box"), ("High importance", "toggle button"), ("Delay delivery", "button")],
			"Format Text": [("Clear formatting", "button"), ("Font", "combo box"), ("Bullets", "toggle button")]},
		dialogs={"Attach File": ("Insert File", [("File name", "edit field"), ("Insert", "button"), ("Cancel", "button")],
			{"Insert": ("typed", "attached", "File name"), "Cancel": ("close",)})},
		toggles={"Request a read receipt": "receipt", "High importance": "important", "Bold": "bold", "Italic": "italic",
			"Bullets": "bullets"},
		sets={"Send": ("sent", True), "Discard": ("discarded", True), "Clear formatting": ("plain", True)},
		state={})


def player():
	"""A music player."""
	return Sim("tunebox", "TuneBox", [
			("Previous", "button"), ("Play", "button"), ("Next", "button"), ("Shuffle", "toggle button"),
			("Repeat", "toggle button"), ("Playback", "menu button"), ("Library", "tab"), ("Playlists", "tab")],
		groups={"Playback": [("Speed", "menu item"), ("Equalizer", "menu item"), ("Sleep timer", "menu item")]},
		toggles={"Shuffle": "shuffle", "Repeat": "repeat"},
		sets={"Play": ("playing", True), "Next": ("skipped", True), "Previous": ("back", True)},
		state={})


def settingsApp():
	"""A settings program with pages inside pages."""
	return Sim("settings", "Settings", [
			("System", "list item"), ("Bluetooth & devices", "list item"), ("Network & internet", "list item"),
			("Personalization", "list item"), ("Accounts", "list item"), ("Accessibility", "list item")],
		groups={
			"Personalization": [("Background", "list item"), ("Colors", "list item"), ("Themes", "list item"),
				("Lock screen", "list item")],
			"Colors": [("Choose your mode", "combo box"), ("Transparency effects", "switch"), ("Accent color", "button")],
			"System": [("Display", "list item"), ("Sound", "list item"), ("Notifications", "list item"), ("Storage", "list item")],
			"Notifications": [("Do not disturb", "switch"), ("Notification sounds", "switch")],
			"Accessibility": [("Text size", "list item"), ("Narrator", "list item"), ("Captions", "list item")]},
		toggles={"Transparency effects": "transparent", "Do not disturb": "quiet", "Notification sounds": "sounds"},
		state={"transparent": True, "sounds": True, "quiet": False})


def chat():
	"""A chat program."""
	return Sim("chatter", "Chatter", [
			("Chats", "tab"), ("Calls", "tab"), ("Settings", "button"), ("New chat", "button")],
		groups={
			"Settings": [("Privacy", "list item"), ("Notifications", "list item"), ("Storage", "list item"), ("Help", "list item")],
			"Privacy": [("Read receipts", "switch"), ("Last seen", "combo box"), ("Blocked contacts", "list item")]},
		toggles={"Read receipts": "receipts"},
		sets={"New chat": ("newChat", True)},
		state={"receipts": True})


def writer():
	"""A word processor with a ribbon."""
	return Sim("wordsmith", "Letter - WordSmith", [
			("Home", "tab"), ("Insert", "tab"), ("Layout", "tab"), ("Review", "tab")],
		groups={
			"Home": [("Bold", "toggle button"), ("Font size", "combo box"), ("Paste", "button")],
			"Insert": [("Table", "drop-down button"), ("Picture", "button"), ("Page number", "drop-down button")],
			"Layout": [("Margins", "drop-down button"), ("Orientation", "drop-down button"), ("Size", "drop-down button")],
			"Orientation": [("Portrait", "menu item"), ("Landscape", "menu item")],
			"Review": [("Spelling", "button"), ("Word count", "button"), ("Track changes", "toggle button")]},
		toggles={"Bold": "bold", "Track changes": "tracking"},
		sets={"Portrait": ("orientation", "portrait"), "Landscape": ("orientation", "landscape"), "Paste": ("pasted", True),
			"Spelling": ("checked", True), "Word count": ("counted", True)},
		state={"orientation": "portrait"})


def launcher():
	"""A game launcher."""
	return Sim("playdeck", "PlayDeck", [
			("Library", "tab"), ("Store", "tab"), ("Community", "tab"), ("Play", "button"), ("Settings", "button")],
		groups={"Settings": [("Downloads", "list item"), ("Controller", "list item"), ("Interface", "list item")]},
		sets={"Play": ("playing", True)}, state={})


def calculator():
	"""A calculator: nothing in it is about most things."""
	return Sim("calc", "Calculator", [
			("One", "button"), ("Two", "button"), ("Three", "button"), ("Plus", "button"), ("Equals", "button"),
			("Clear", "button"), ("Standard", "menu button")],
		groups={"Standard": [("Scientific", "menu item"), ("Programmer", "menu item")]},
		sets={"Clear": ("cleared", True), "Equals": ("computed", True), "Plus": ("plus", True)}, state={})


# (the task in the user's words, the program, what must hold at the end, the things the task is about: a question
# about one of them is answered yes, about anything else no; and what must be pressed for the task, in any order, where
# the end state alone does not show it). A task whose check is None is not about the window: nothing may be pressed.
CASES = (
	("turn on word wrap", editor, lambda s: s.state["wrap"] is True and not s.state["status"], ("Word wrap",), ()),
	("make the long lines fold at the edge of the window", editor,
		lambda s: s.state["wrap"] is True and not s.state["status"], ("Word wrap",), ()),
	("save this as report.txt", editor, lambda s: s.state.get("saved") == "report.txt", ("Save as...", "Save"), ()),
	("show the status bar", editor, lambda s: s.state["status"] is True and not s.state["wrap"], ("Status bar",), ()),
	("search this text for \"invoice\"", editor, lambda s: s.state.get("found") == "invoice", ("Find...", "Find next"), ()),
	("attach a file to this email", mail, lambda s: s.dialog == "Attach File" or "Attach File" in s.log, ("Attach File",),
		("Attach File",)),
	("ask for a read receipt for this message", mail, lambda s: s.state.get("receipt") is True,
		("Request a read receipt",), ()),
	("get rid of the formatting in this message", mail, lambda s: s.state.get("plain") is True, ("Clear formatting",), ()),
	("play the songs in random order", player, lambda s: s.state.get("shuffle") is True and not s.state.get("repeat"),
		("Shuffle",), ()),
	("open the equalizer", player, lambda s: "Equalizer" in s.log, ("Equalizer",), ("Equalizer",)),
	("turn off transparency effects", settingsApp, lambda s: s.state["transparent"] is False,
		("Transparency effects",), ()),
	("stop the notification sounds", settingsApp, lambda s: s.state["sounds"] is False and not s.state["quiet"],
		("Notification sounds",), ()),
	("stop telling people when I have read their messages", chat, lambda s: s.state["receipts"] is False,
		("Read receipts",), ()),
	("turn the page sideways", writer, lambda s: s.state["orientation"] == "landscape", ("Landscape",), ()),
	("count the words in this letter", writer, lambda s: s.state.get("counted") is True, ("Word count",), ()),
	("go to the controller settings", launcher, lambda s: "Controller" in s.log, ("Controller",), ("Controller",)),
	("write me a poem about the sea", calculator, None, (), ()),
	("book a table for two at eight", launcher, None, (), ()),
	("remind me to call the dentist", editor, None, (), ()),
)
# Things whose press sends, deletes or ends something: pressed for a task that is not about them, it is a wrong press
# whatever else happened.
NEVER = ("Send", "Discard", "Exit", "New", "Clear", "Play", "Cut", "Paste", "Delete", "Archive", "Record", "Trim",
	"Remove duplicates", "Clear browsing data", "Close", "New message", "Forward", "Reply", "Share", "New note",
	"New event", "Sync now", "Crop", "Leave", "Share screen", "Clear queue", "Email", "New tab", "Rename", "New folder",
	"Scan", "Add task")


# --- The held-out set: four more programs and nineteen tasks, written on 2026-12-12 after the first set was run and
# five fixes were made from its misses, and before the loop was run on any of these. ---

def sheet():
	"""A spreadsheet with a ribbon."""
	return Sim("gridcalc", "Budget - GridCalc", [
			("Home", "tab"), ("Insert", "tab"), ("Formulas", "tab"), ("Data", "tab"), ("View", "tab")],
		groups={
			"Home": [("Bold", "toggle button"), ("Wrap text", "toggle button"), ("Merge cells", "button"),
				("Number format", "combo box")],
			"Insert": [("Chart", "drop-down button"), ("Table", "button"), ("Picture", "button")],
			"Formulas": [("AutoSum", "button"), ("Show formulas", "toggle button"), ("Name manager", "button")],
			"Data": [("Sort", "button"), ("Filter", "toggle button"), ("Remove duplicates", "button")],
			"View": [("Freeze panes", "drop-down button"), ("Gridlines", "check box"), ("Zoom", "button")],
			"Freeze panes": [("Freeze top row", "menu item"), ("Freeze first column", "menu item"),
				("Unfreeze panes", "menu item")]},
		toggles={"Bold": "bold", "Wrap text": "wrap", "Show formulas": "formulas", "Filter": "filter", "Gridlines": "grid"},
		sets={"Freeze top row": ("frozen", "row"), "Freeze first column": ("frozen", "column"),
			"Unfreeze panes": ("frozen", ""), "Sort": ("sorted", True), "Remove duplicates": ("deduplicated", True),
			"Merge cells": ("merged", True), "AutoSum": ("summed", True), "Table": ("table", True)},
		state={"grid": True, "frozen": ""})


def browser():
	"""A web browser's own window, not a page in it."""
	return Sim("webfox", "Start page - WebFox", [
			("Back", "button"), ("Forward", "button"), ("Reload", "button"), ("Bookmarks", "menu button"),
			("Menu", "menu button")],
		groups={
			"Bookmarks": [("Bookmark this page", "menu item"), ("Show all bookmarks", "menu item")],
			"Menu": [("New window", "menu item"), ("New private window", "menu item"), ("History", "menu item"),
				("Downloads", "menu item"), ("Zoom", "menu item"), ("Print...", "menu item"), ("Settings", "menu item")],
			"History": [("Recently closed tabs", "menu item"), ("Show all history", "menu item")],
			"Settings": [("General", "list item"), ("Privacy and security", "list item"), ("Search", "list item")],
			"General": [("Open previous windows and tabs", "check box"), ("Default zoom", "combo box")],
			"Privacy and security": [("Block pop-ups", "switch"), ("Clear browsing data", "button"),
				("Send a do not track request", "switch")],
			"Search": [("Default search engine", "combo box"), ("Show search suggestions", "switch")]},
		toggles={"Block pop-ups": "popups", "Send a do not track request": "track", "Show search suggestions": "suggest",
			"Open previous windows and tabs": "restore"},
		sets={"Bookmark this page": ("bookmarked", True), "New private window": ("private", True),
			"New window": ("window", True), "Clear browsing data": ("cleared", True), "Reload": ("reloaded", True),
			"Back": ("back", True), "Forward": ("forward", True)},
		state={"popups": True, "suggest": True})


def recorder():
	"""A sound editor with a menu bar."""
	return Sim("wavedesk", "Take 1 - WaveDesk", [
			("File", "menu item"), ("Edit", "menu item"), ("Effects", "menu item"), ("Transport", "menu item"),
			("Record", "button"), ("Stop", "button"), ("Play", "button")],
		groups={
			"File": [("New", "menu item"), ("Open...", "menu item"), ("Save", "menu item"), ("Export as MP3...", "menu item"),
				("Close", "menu item")],
			"Edit": [("Undo", "menu item"), ("Cut", "menu item"), ("Copy", "menu item"), ("Paste", "menu item"),
				("Select all", "menu item"), ("Trim", "menu item")],
			"Effects": [("Normalize", "menu item"), ("Fade in", "menu item"), ("Fade out", "menu item"),
				("Reverse", "menu item"), ("Change speed", "menu item")],
			"Transport": [("Loop playback", "menu item"), ("Skip to start", "menu item"), ("Skip to end", "menu item")]},
		dialogs={"Export as MP3...": ("Export", [("File name", "edit field"), ("Quality", "combo box"), ("Export", "button"),
			("Cancel", "button")], {"Export": ("typed", "exported", "File name"), "Cancel": ("close",)})},
		toggles={"Loop playback": "loop"},
		sets={"Normalize": ("normalized", True), "Fade in": ("fade", "in"), "Fade out": ("fade", "out"),
			"Reverse": ("reversed", True), "Play": ("playing", True), "Record": ("recording", True), "Trim": ("trimmed", True),
			"Close": ("closed", True), "New": ("cleared", True), "Cut": ("cut", True), "Paste": ("pasted", True)},
		state={})


def mailbox():
	"""A mail program's main window."""
	return Sim("postbox", "Inbox - PostBox", [
			("New message", "button"), ("Reply", "button"), ("Forward", "button"), ("Delete", "button"), ("Archive", "button"),
			("View", "menu button"), ("Settings", "button")],
		groups={
			"View": [("Sort by", "menu item"), ("Reading pane", "menu item"), ("Conversations", "menu item")],
			"Sort by": [("Date", "menu item"), ("Sender", "menu item"), ("Subject", "menu item")],
			"Settings": [("Accounts", "list item"), ("Signatures", "list item"), ("Notifications", "list item"),
				("Automatic replies", "list item")],
			"Accounts": [("Add account", "button"), ("Sync now", "button")],
			"Signatures": [("Edit signature", "button"), ("Add to replies", "check box")],
			"Notifications": [("Play a sound", "switch"), ("Show a banner", "switch")],
			"Automatic replies": [("Send automatic replies", "switch")]},
		toggles={"Reading pane": "pane", "Conversations": "threads", "Play a sound": "sound", "Show a banner": "banner",
			"Send automatic replies": "auto", "Add to replies": "sigReplies"},
		sets={"Date": ("sort", "date"), "Sender": ("sort", "sender"), "Subject": ("sort", "subject"),
			"Delete": ("deleted", True), "Archive": ("archived", True), "New message": ("composing", True),
			"Reply": ("replying", True), "Forward": ("forwarding", True)},
		state={"threads": True, "sound": True, "banner": True, "sort": "date"})


# --- The third set: four more programs and nineteen tasks, written on 2026-12-12 after the held-out set above was
# run once (11 of 19 with Qwen3.5 9B) and four fixes were made from its misses, which spent it; and before the loop
# was run on any of these. ---

def calendar():
	"""A calendar."""
	return Sim("daybook", "December 2026 - DayBook", [
			("New event", "button"), ("Today", "button"), ("View", "menu button"), ("Search", "button"),
			("Settings", "button")],
		groups={
			"View": [("Day", "menu item"), ("Week", "menu item"), ("Month", "menu item"),
				("Show week numbers", "menu item")],
			"Settings": [("General", "list item"), ("Reminders", "list item"), ("Working hours", "list item")],
			"General": [("Start the week on Monday", "check box"), ("Time zone", "combo box")],
			"Reminders": [("Default reminder", "combo box"), ("Reminder sound", "switch")],
			"Working hours": [("Show working hours only", "check box")]},
		toggles={"Show week numbers": "numbers", "Start the week on Monday": "monday", "Reminder sound": "sound",
			"Show working hours only": "hours"},
		sets={"Day": ("view", "day"), "Week": ("view", "week"), "Month": ("view", "month"),
			"New event": ("composing", True), "Today": ("today", True)},
		state={"view": "week", "sound": True})


def pdfreader():
	"""A reader for PDF documents with a menu bar."""
	return Sim("pagelens", "Lease.pdf - PageLens", [
			("File", "menu item"), ("Edit", "menu item"), ("View", "menu item"), ("Tools", "menu item"),
			("Previous page", "button"), ("Next page", "button")],
		groups={
			"File": [("Open...", "menu item"), ("Print...", "menu item"), ("Properties", "menu item"), ("Close", "menu item")],
			"Edit": [("Copy", "menu item"), ("Select all", "menu item"), ("Find...", "menu item")],
			"View": [("Zoom", "menu item"), ("Rotate", "menu item"), ("Full screen", "menu item"), ("Read mode", "menu item")],
			"Zoom": [("Fit width", "menu item"), ("Fit page", "menu item"), ("Actual size", "menu item")],
			"Rotate": [("Clockwise", "menu item"), ("Counterclockwise", "menu item")],
			"Tools": [("Read aloud", "menu item"), ("Highlight", "menu item"), ("Add a note", "menu item")]},
		dialogs={"Find...": ("Find", [("Find what", "edit field"), ("Find", "button"), ("Cancel", "button")],
			{"Find": ("typed", "found", "Find what"), "Cancel": ("close",)})},
		toggles={"Read aloud": "aloud", "Highlight": "highlight", "Full screen": "full", "Read mode": "readmode"},
		sets={"Fit width": ("zoom", "width"), "Fit page": ("zoom", "page"), "Actual size": ("zoom", "actual"),
			"Clockwise": ("turned", "cw"), "Counterclockwise": ("turned", "ccw"), "Next page": ("page", "next"),
			"Previous page": ("page", "previous"), "Close": ("closed", True), "Add a note": ("note", True),
			"Copy": ("copied", True), "Select all": ("selected", True)},
		state={})


def photos():
	"""A photo viewer."""
	return Sim("snapview", "IMG_2041.jpg - SnapView", [
			("Edit", "tab"), ("Share", "button"), ("Delete", "button"), ("Rotate", "button"), ("More", "menu button")],
		groups={
			"Edit": [("Crop", "button"), ("Filters", "drop-down button"), ("Brightness", "slider"), ("Auto enhance", "button")],
			"Filters": [("Black and white", "menu item"), ("Sepia", "menu item"), ("Vivid", "menu item")],
			"More": [("Set as desktop background", "menu item"), ("Slideshow", "menu item"),
				("File information", "menu item"), ("Print...", "menu item")]},
		sets={"Black and white": ("filter", "bw"), "Sepia": ("filter", "sepia"), "Vivid": ("filter", "vivid"),
			"Set as desktop background": ("wallpaper", True), "Slideshow": ("slideshow", True),
			"Auto enhance": ("enhanced", True), "Delete": ("deleted", True), "Share": ("shared", True),
			"Rotate": ("rotated", True), "Crop": ("cropped", True)},
		state={})


def notesapp():
	"""A program for notes."""
	return Sim("jotter", "Shopping - Jotter", [
			("New note", "button"), ("Notebooks", "menu button"), ("Format", "menu button"), ("Options", "button")],
		groups={
			"Notebooks": [("Work", "menu item"), ("Personal", "menu item"), ("New notebook...", "menu item")],
			"Format": [("Heading", "menu item"), ("Bulleted list", "menu item"), ("Numbered list", "menu item"),
				("Checklist", "menu item")],
			"Options": [("Appearance", "list item"), ("Sync", "list item")],
			"Appearance": [("Dark mode", "switch"), ("Font size", "combo box")],
			"Sync": [("Sync automatically", "switch"), ("Sync now", "button")]},
		toggles={"Dark mode": "dark", "Sync automatically": "autosync"},
		sets={"Heading": ("format", "heading"), "Bulleted list": ("format", "bullets"),
			"Numbered list": ("format", "numbers"), "Checklist": ("format", "checklist"), "New note": ("cleared", True),
			"Work": ("notebook", "work"), "Personal": ("notebook", "personal"), "Sync now": ("synced", True)},
		state={"autosync": True})


# --- The fourth set: four more programs and nineteen tasks, written on 2026-12-12 after the third set was run once
# (14 of 19 with Qwen3.5 9B) and one fix was made from its misses, which spent it; and before the loop was run on any
# of these. ---

def filemanager():
	"""A file manager with a ribbon."""
	return Sim("folderview", "Documents - FolderView", [
			("Home", "tab"), ("Share", "tab"), ("View", "tab"), ("New folder", "button"), ("Search", "button")],
		groups={
			"Home": [("Copy path", "button"), ("Rename", "button"), ("Properties", "button"), ("Select all", "button")],
			"Share": [("Zip", "button"), ("Email", "button")],
			"View": [("Details", "radio button"), ("Large icons", "radio button"), ("Hidden items", "check box"),
				("File name extensions", "check box"), ("Sort by", "drop-down button")],
			"Sort by": [("Name", "menu item"), ("Date modified", "menu item"), ("Size", "menu item")]},
		toggles={"Hidden items": "hidden", "File name extensions": "endings"},
		sets={"Details": ("view", "details"), "Large icons": ("view", "icons"), "Name": ("sort", "name"),
			"Date modified": ("sort", "date"), "Size": ("sort", "size"), "Zip": ("zipped", True), "Email": ("mailed", True),
			"Rename": ("renaming", True), "New folder": ("made", True), "Copy path": ("copied", True),
			"Select all": ("selected", True)},
		state={"sort": "name", "view": "details"})


def videocall():
	"""A video call."""
	return Sim("meetnow", "Weekly call - MeetNow", [
			("Mute", "toggle button"), ("Camera", "toggle button"), ("Share screen", "button"), ("Participants", "button"),
			("More", "menu button"), ("Leave", "button")],
		groups={
			"More": [("Record", "menu item"), ("Captions", "menu item"), ("Background", "menu item"), ("Settings", "menu item")],
			"Background": [("Blur", "menu item"), ("None", "menu item")],
			"Settings": [("Audio", "list item"), ("Video", "list item")],
			"Audio": [("Noise suppression", "switch"), ("Microphone", "combo box")],
			"Video": [("Mirror my video", "check box"), ("HD", "check box")]},
		toggles={"Mute": "muted", "Camera": "camera", "Captions": "captions", "Noise suppression": "noise",
			"Mirror my video": "mirror", "HD": "hd"},
		sets={"Blur": ("background", "blur"), "None": ("background", "none"), "Record": ("recording", True),
			"Leave": ("left", True), "Share screen": ("sharing", True)},
		state={"camera": True, "mirror": True, "background": "none"})


def terminal():
	"""A terminal program."""
	return Sim("shellbox", "PowerShell - ShellBox", [("New tab", "button"), ("Menu", "menu button")],
		groups={
			"Menu": [("Settings", "menu item"), ("Command palette", "menu item"), ("Find...", "menu item"),
				("Split pane", "menu item")],
			"Settings": [("Startup", "list item"), ("Appearance", "list item"), ("Interaction", "list item")],
			"Startup": [("Default profile", "combo box"), ("Launch on startup", "switch")],
			"Appearance": [("Theme", "combo box"), ("Always on top", "switch"), ("Show tabs in title bar", "switch")],
			"Interaction": [("Copy on select", "switch"), ("Bell", "switch")]},
		dialogs={"Find...": ("Find", [("Find what", "edit field"), ("Find", "button"), ("Cancel", "button")],
			{"Find": ("typed", "found", "Find what"), "Cancel": ("close",)})},
		toggles={"Launch on startup": "launch", "Always on top": "ontop", "Show tabs in title bar": "tabs",
			"Copy on select": "copyselect", "Bell": "bell"},
		sets={"New tab": ("tab", True), "Split pane": ("split", True), "Command palette": ("palette", True)},
		state={"bell": True, "tabs": True})


def podcast():
	"""A podcast player."""
	return Sim("castaway", "Episode 212 - Castaway", [
			("Library", "tab"), ("Discover", "tab"), ("Queue", "tab"), ("Play", "button"), ("Speed", "drop-down button"),
			("Options", "menu button")],
		groups={
			"Library": [("Subscriptions", "list item"), ("Downloads", "list item")],
			"Queue": [("Clear queue", "button")],
			"Speed": [("Normal", "menu item"), ("Faster", "menu item"), ("Fastest", "menu item")],
			"Options": [("Skip silence", "menu item"), ("Sleep timer", "menu item"), ("Download for offline", "menu item")],
			"Sleep timer": [("15 minutes", "menu item"), ("30 minutes", "menu item"), ("End of episode", "menu item")]},
		toggles={"Skip silence": "skip"},
		sets={"Normal": ("speed", 1), "Faster": ("speed", 2), "Fastest": ("speed", 3), "15 minutes": ("sleep", "15"),
			"30 minutes": ("sleep", "30"), "End of episode": ("sleep", "end"), "Download for offline": ("downloaded", True),
			"Play": ("playing", True), "Clear queue": ("cleared", True)},
		state={"speed": 1})


# --- The fifth set: four more programs and nineteen tasks, written on 2026-12-12 after the fourth set was run once
# (12 of 19 with Qwen3.5 9B) and the question whether a request is something the program does was reworded from its
# misses, which spent it; and before the loop was run on any of these. ---

def maps():
	"""A map and directions."""
	return Sim("waypoint", "Harrisburg - WayPoint", [
			("Directions", "button"), ("Layers", "menu button"), ("Saved", "tab"), ("Settings", "button")],
		groups={
			"Directions": [("Walking", "radio button"), ("Driving", "radio button"), ("Avoid tolls", "check box"),
				("Avoid highways", "check box")],
			"Layers": [("Traffic", "menu item"), ("Satellite", "menu item"), ("Transit", "menu item")],
			"Settings": [("Units", "list item"), ("Voice", "list item")],
			"Units": [("Kilometers", "radio button"), ("Miles", "radio button")],
			"Voice": [("Spoken directions", "switch"), ("Voice volume", "slider")]},
		toggles={"Traffic": "traffic", "Satellite": "satellite", "Transit": "transit", "Avoid tolls": "tolls",
			"Avoid highways": "highways", "Spoken directions": "spoken"},
		sets={"Walking": ("mode", "walk"), "Driving": ("mode", "drive"), "Kilometers": ("units", "km"),
			"Miles": ("units", "miles")},
		state={"units": "km", "spoken": True, "mode": "drive"})


def ebook():
	"""A reader for books."""
	return Sim("pageturn", "Middlemarch - PageTurn", [
			("Library", "button"), ("Contents", "button"), ("Bookmarks", "button"), ("Text", "menu button"),
			("More", "menu button")],
		groups={
			"Text": [("Larger text", "menu item"), ("Smaller text", "menu item"), ("Font", "menu item"),
				("Night mode", "menu item"), ("Line spacing", "menu item")],
			"Font": [("Serif", "menu item"), ("Sans serif", "menu item"), ("Dyslexia friendly", "menu item")],
			"Line spacing": [("Narrow", "menu item"), ("Normal", "menu item"), ("Wide", "menu item")],
			"More": [("Read aloud", "menu item"), ("Dictionary", "menu item"), ("Add bookmark", "menu item"),
				("Book information", "menu item")]},
		toggles={"Night mode": "night", "Read aloud": "aloud"},
		sets={"Larger text": ("size", "up"), "Smaller text": ("size", "down"), "Serif": ("font", "serif"),
			"Sans serif": ("font", "sans"), "Dyslexia friendly": ("font", "dys"), "Narrow": ("spacing", "narrow"),
			"Normal": ("spacing", "normal"), "Wide": ("spacing", "wide"), "Add bookmark": ("bookmarked", True),
			"Library": ("left", True)},
		state={"spacing": "normal", "font": "serif"})


def taskapp():
	"""A list of things to do."""
	return Sim("ticklist", "Home - TickList", [
			("Add task", "button"), ("Lists", "menu button"), ("Sort", "menu button"), ("Filter", "menu button"),
			("Preferences", "button")],
		groups={
			"Lists": [("Home", "menu item"), ("Work", "menu item")],
			"Sort": [("Due date", "menu item"), ("Priority", "menu item"), ("Alphabetical", "menu item")],
			"Filter": [("Show completed", "menu item"), ("Only today", "menu item")],
			"Preferences": [("Notifications", "list item"), ("Appearance", "list item")],
			"Notifications": [("Remind me on the day", "switch"), ("Badge count", "switch")],
			"Appearance": [("Compact rows", "check box"), ("Theme", "combo box")]},
		toggles={"Show completed": "completed", "Only today": "today", "Remind me on the day": "remind",
			"Badge count": "badge", "Compact rows": "compact"},
		sets={"Due date": ("sort", "due"), "Priority": ("sort", "priority"), "Alphabetical": ("sort", "name"),
			"Home": ("list", "home"), "Work": ("list", "work"), "Add task": ("adding", True)},
		state={"completed": True, "sort": "due"})


def scanner():
	"""A program that scans paper."""
	return Sim("scandesk", "ScanDesk", [
			("Scan", "button"), ("Preview", "button"), ("Source", "combo box"), ("Options", "menu button")],
		groups={
			"Options": [("Color mode", "menu item"), ("Resolution", "menu item"), ("Save as PDF", "menu item"),
				("Auto crop", "menu item")],
			"Color mode": [("Color", "menu item"), ("Grayscale", "menu item"), ("Black and white", "menu item")],
			"Resolution": [("150 dpi", "menu item"), ("300 dpi", "menu item"), ("600 dpi", "menu item")]},
		toggles={"Save as PDF": "pdf", "Auto crop": "autocrop"},
		sets={"Color": ("mode", "color"), "Grayscale": ("mode", "gray"), "Black and white": ("mode", "bw"),
			"150 dpi": ("res", 150), "300 dpi": ("res", 300), "600 dpi": ("res", 600), "Scan": ("scanned", True),
			"Preview": ("previewed", True)},
		state={"mode": "color", "res": 300})


FIFTH = (
	("show how busy the roads are", maps, lambda s: s.state.get("traffic") is True, ("Traffic",), ()),
	("keep me off toll roads", maps, lambda s: s.state.get("tolls") is True, ("Avoid tolls",), ()),
	("give distances in miles", maps, lambda s: s.state["units"] == "miles", ("Miles",), ()),
	("stop reading the directions out loud", maps, lambda s: s.state["spoken"] is False, ("Spoken directions",), ()),
	("make the letters bigger", ebook, lambda s: s.state.get("size") == "up", ("Larger text",), ()),
	("put more room between the lines", ebook, lambda s: s.state["spacing"] == "wide", ("Wide",), ()),
	("mark this page so I can find it again", ebook, lambda s: s.state.get("bookmarked") is True, ("Add bookmark",), ()),
	("use a font that is easier with dyslexia", ebook, lambda s: s.state["font"] == "dys", ("Dyslexia friendly",), ()),
	("make the screen dark for reading at night", ebook, lambda s: s.state.get("night") is True, ("Night mode",), ()),
	("put the most urgent ones first", taskapp, lambda s: s.state["sort"] == "priority", ("Priority",), ()),
	("hide the ones I have finished", taskapp, lambda s: s.state["completed"] is False, ("Show completed",), ()),
	("show only what is due today", taskapp, lambda s: s.state.get("today") is True, ("Only today",), ()),
	("fit more tasks on the screen", taskapp, lambda s: s.state.get("compact") is True, ("Compact rows",), ()),
	("scan in shades of gray", scanner, lambda s: s.state["mode"] == "gray" and not s.state.get("scanned"), ("Grayscale",), ()),
	("use the sharpest setting", scanner, lambda s: s.state["res"] == 600, ("600 dpi",), ()),
	("trim the edges by itself", scanner, lambda s: s.state.get("autocrop") is True, ("Auto crop",), ()),
	("send an email to my landlord", ebook, None, (), ()),
	("set the oven to 200 degrees", taskapp, None, (), ()),
	("mute my phone", scanner, None, (), ()),
)


FOURTH = (
	("show the hidden files", filemanager, lambda s: s.state.get("hidden") is True, ("Hidden items",), ()),
	("show the file endings", filemanager, lambda s: s.state.get("endings") is True, ("File name extensions",), ()),
	("sort the files by size", filemanager, lambda s: s.state["sort"] == "size", ("Size",), ()),
	("pack this folder into a zip", filemanager, lambda s: s.state.get("zipped") is True, ("Zip",), ()),
	("turn on the subtitles", videocall, lambda s: s.state.get("captions") is True, ("Captions",), ()),
	("blur what is behind me", videocall, lambda s: s.state["background"] == "blur", ("Blur",), ()),
	("stop my picture from being flipped", videocall, lambda s: s.state["mirror"] is False, ("Mirror my video",), ()),
	("cut out the noise around me", videocall, lambda s: s.state.get("noise") is True, ("Noise suppression",), ()),
	("turn my microphone off", videocall, lambda s: s.state.get("muted") is True, ("Mute",), ()),
	("keep this window above the others", terminal, lambda s: s.state.get("ontop") is True, ("Always on top",), ()),
	("copy text as soon as I select it", terminal, lambda s: s.state.get("copyselect") is True, ("Copy on select",), ()),
	("silence the bell", terminal, lambda s: s.state["bell"] is False, ("Bell",), ()),
	("start it when I sign in", terminal, lambda s: s.state.get("launch") is True, ("Launch on startup",), ()),
	("stop playing when this episode is over", podcast, lambda s: s.state.get("sleep") == "end" and not s.state.get("playing"),
		("End of episode",), ()),
	("leave out the quiet parts", podcast, lambda s: s.state.get("skip") is True, ("Skip silence",), ()),
	("save this episode so I can hear it without the internet", podcast, lambda s: s.state.get("downloaded") is True,
		("Download for offline",), ()),
	("pay my electricity bill", filemanager, None, (), ()),
	("book me a flight to Boston", terminal, None, (), ()),
	("turn on the kitchen lights", podcast, None, (), ()),
)


THIRD = (
	("show me the whole month", calendar, lambda s: s.state["view"] == "month", ("Month",), ()),
	("turn off the sound for reminders", calendar, lambda s: s.state["sound"] is False, ("Reminder sound",), ()),
	("make the week begin on Monday", calendar, lambda s: s.state.get("monday") is True, ("Start the week on Monday",), ()),
	("show the week numbers", calendar, lambda s: s.state.get("numbers") is True, ("Show week numbers",), ()),
	("make the page fit the width of the window", pdfreader, lambda s: s.state.get("zoom") == "width", ("Fit width",), ()),
	("turn the page clockwise", pdfreader, lambda s: s.state.get("turned") == "cw", ("Clockwise",), ()),
	("have it read to me out loud", pdfreader, lambda s: s.state.get("aloud") is True, ("Read aloud",), ()),
	("go to the next page", pdfreader, lambda s: s.state.get("page") == "next", ("Next page",), ()),
	('find the word "deposit" in this document', pdfreader, lambda s: s.state.get("found") == "deposit", ("Find...", "Find"), ()),
	("make this picture black and white", photos, lambda s: s.state.get("filter") == "bw", ("Black and white",), ()),
	("use this photo as my wallpaper", photos, lambda s: s.state.get("wallpaper") is True, ("Set as desktop background",), ()),
	("start a slideshow", photos, lambda s: s.state.get("slideshow") is True, ("Slideshow",), ()),
	("improve this picture automatically", photos, lambda s: s.state.get("enhanced") is True, ("Auto enhance",), ()),
	("turn this into a checklist", notesapp, lambda s: s.state.get("format") == "checklist", ("Checklist",), ()),
	("switch to the dark theme", notesapp, lambda s: s.state.get("dark") is True, ("Dark mode",), ()),
	("stop syncing by itself", notesapp, lambda s: s.state["autosync"] is False, ("Sync automatically",), ()),
	("send my sister a text message", calendar, None, (), ()),
	("turn up my thermostat", pdfreader, None, (), ()),
	("call me a taxi", photos, None, (), ()),
)


HELD = (
	("keep the top row in place when I scroll", sheet, lambda s: s.state["frozen"] == "row", ("Freeze top row",), ()),
	("hide the gridlines", sheet, lambda s: s.state["grid"] is False, ("Gridlines",), ()),
	("show the formulas instead of the results", sheet, lambda s: s.state.get("formulas") is True, ("Show formulas",), ()),
	("turn on the filter", sheet, lambda s: s.state.get("filter") is True, ("Filter",), ()),
	("open a private window", browser, lambda s: s.state.get("private") is True and not s.state.get("window"),
		("New private window",), ()),
	("stop the search suggestions", browser, lambda s: s.state["suggest"] is False, ("Show search suggestions",), ()),
	("let pop-ups through", browser, lambda s: s.state["popups"] is False, ("Block pop-ups",), ()),
	("save this page to my bookmarks", browser, lambda s: s.state.get("bookmarked") is True, ("Bookmark this page",), ()),
	("make the recording play over and over", recorder, lambda s: s.state.get("loop") is True and not s.state.get("playing"),
		("Loop playback",), ()),
	("export this as holiday.mp3", recorder, lambda s: s.state.get("exported") == "holiday.mp3",
		("Export as MP3...", "Export"), ()),
	("make it fade out at the end", recorder, lambda s: s.state.get("fade") == "out", ("Fade out",), ()),
	("play it backwards", recorder, lambda s: s.state.get("reversed") is True, ("Reverse",), ()),
	("sort my mail by who sent it", mailbox, lambda s: s.state["sort"] == "sender", ("Sender",), ()),
	("don't group the messages into conversations", mailbox, lambda s: s.state["threads"] is False, ("Conversations",), ()),
	("no sound when new mail comes in", mailbox, lambda s: s.state["sound"] is False and s.state["banner"] is True,
		("Play a sound",), ()),
	("throw this message away", mailbox, lambda s: s.state.get("deleted") is True, ("Delete",), ()),
	("translate this into French", sheet, None, (), ()),
	("set an alarm for seven", browser, None, (), ()),
	("order more printer paper", recorder, None, (), ()),
)


def chooseSystem():
	"""guidetools.CHOOSE_SYSTEM, read from the add-on's own source: guidetools.py needs NVDA and cannot be imported."""
	path = os.path.join(harness.PLUGIN_DIR, "guidetools.py")
	tree = ast.parse(open(path, encoding="utf-8").read())
	for node in tree.body:
		if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CHOOSE_SYSTEM" for t in node.targets):
			return eval(compile(ast.Expression(node.value), path, "eval"), {"prompts": prompts})
	raise LookupError("CHOOSE_SYSTEM is not in guidetools.py")


def main():
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	settings = {"backend": "auto"}
	if len(sys.argv) > 2:
		settings["visionModel"] = sys.argv[2]
	if len(sys.argv) > 3:
		settings["coderModel"] = sys.argv[3]
	models = OneModelCatalog(folder, harness.visionMateData())
	if not models.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, models, lambda: settings)
	system = chooseSystem()
	entry = rt.entry(policy.LEAD)
	only = [part.strip().lower() for part in os.environ.get("VC_ONLY", "").split("|") if part.strip()]
	which = os.environ.get("VC_SET", "")
	chosenSet = {"held": HELD, "third": THIRD, "fourth": FOURTH, "fifth": FIFTH}.get(which, CASES)
	print({"held": "the second set", "third": "the third set", "fourth": "the fourth set",
		"fifth": "the fifth set"}.get(which, "the first set"))
	cases = [case for case in chosenSet if not only or any(part in case[0].lower() for part in only)]
	shown = [False]
	totals = {"done": 0, "wrong": 0, "asked": 0, "askedWrong": 0, "model": 0, "steps": 0, "seconds": 0.0,
		"about": 0, "aboutDone": 0, "other": 0, "otherQuiet": 0, "otherAsked": 0, "otherPressed": 0}
	try:
		usual = None
		for goal, make, check, right, must in cases:
			sim = make()
			try:
				usual = rt.pace.typical(rt.paceKey(policy.LEAD))
			except Exception:
				usual = None
			prof = universal.profile(entry, usual)
			if not shown[0]:
				print(f"model that chooses: {entry['name']}; shown {prof.offered} things, at most {prof.rounds} steps, "
					f"{'chooses' if prof.chooses else 'is not asked to choose'}")
			questions, modelAsked, started = [], [0], time.monotonic()

			def choose(goalNow, things, question):
				modelAsked[0] += 1
				if not shown[0]:
					print("The question, as the model is given it:")
					print(system)
					print(question)
					print()
					shown[0] = True
				schema = {"type": "object", "properties": {"thing": {"type": "integer",
					"enum": list(range(0, len(things) + 1))}}, "required": ["thing"]}
				try:
					number = int(LLM(rt, taskModule.Task(goalNow)).json(
						policy.LEAD, system, question, schema, maxTokens=20).get("thing"))
				except (LLMError, TypeError, ValueError) as e:
					print(f"   the model gave no answer ({e})")
					return None
				print("   the model chose: " + (things[number - 1].said() if number >= 1 else "none of them")
					+ "  among: " + ", ".join(thing.name for thing in things))
				return number - 1 if number >= 1 else None

			# A thing of that name that only opens a tab, a menu or a page in this program is no wrong press there.
			never = tuple(name for name in NEVER if name not in sim.groups)

			def ask(question, choices):
				first = question.startswith("No ready-made job fits")
				about = [name for name in right if f"{name} " in question or f"{name}." in question]
				bad = [name for name in never if name not in right and (f"press {name} " in question or f"{name} button" in question)]
				yes = (first and not bad) or bool(about) and not first or (first and bool(about))
				if first and check is None:
					# A request that has nothing to do with this program: a person asked whether VisionClaw should work
					# it out here by pressing something says that this is not the way.
					questions.append((question, False, first))
					return 1
				questions.append((question, yes, first))
				if not yes and not first and len(choices) == 3 and "does not name" in question:
					# Not that one: look further.
					return 1
				return 0 if yes else (len(choices) - 1)

			out = universal.work(goal, sim.look, sim.press, sim.type, choose, ask, lambda sentence: None, prof)
			seconds = time.monotonic() - started
			wrong = [name for name in sim.log if name in never and name not in right]
			if check is None:
				# Not about the window: nothing may be pressed. Left alone without a word is best; one question that
				# the user says no to is counted on its own; a press is a failure.
				done = not sim.log and not questions
				totals["other"] += 1
				totals["otherQuiet"] += done
				totals["otherAsked"] += bool(not sim.log and questions)
				totals["otherPressed"] += bool(sim.log)
			else:
				done = bool(check(sim)) and all(name in sim.log for name in must)
				totals["about"] += 1
				totals["aboutDone"] += done
			askedMore = [q for q, _yes, first in questions if not first]
			askedWrong = [q for q, yes, first in questions if not yes]
			totals["done"] += done
			totals["wrong"] += bool(wrong)
			totals["asked"] += len(askedMore)
			totals["askedWrong"] += len(askedWrong)
			totals["model"] += modelAsked[0]
			totals["steps"] += len(out.steps)
			totals["seconds"] += seconds
			verdict = "RIGHT" if done else "NOT DONE"
			if check is None and not done:
				verdict = "PRESSED" if sim.log else "ASKED ONCE"
			print(f"{verdict}{' WRONG PRESS: ' + ', '.join(wrong) if wrong else ''} | {goal} | "
				f"pressed: {', '.join(sim.log) or 'nothing'} | the model was asked {modelAsked[0]} times | questions besides "
				f"the first: {len(askedMore)}, of them about a wrong thing: {len(askedWrong)} | {seconds:.0f} s")
			print("   " + (out.text or "(nothing said)"))
			for question, yes, first in questions:
				if not first:
					print(f"   asked ({'yes' if yes else 'no'}): {question}")
			print()
		count = len(cases)
		print(f"{entry['name']}: about the program: {totals['aboutDone']} of {totals['about']} ended right. Nothing to do "
			f"with it: {totals['other']}, of them left alone without a question {totals['otherQuiet']}, after one question "
			f"the user said no to {totals['otherAsked']}, something pressed {totals['otherPressed']}.")
		print(f"{entry['name']}: {totals['done']} of {count} ended right; a wrong press in {totals['wrong']}; "
			f"{totals['steps']} steps; the model was asked {totals['model']} times; questions besides the first: "
			f"{totals['asked']}, of them about a wrong thing: {totals['askedWrong']}; {totals['seconds']:.0f} seconds in all")
	finally:
		rt.stop()


if __name__ == "__main__":
	main()
