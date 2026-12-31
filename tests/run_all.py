# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Runs every test that needs no model and no NVDA. Run it before every commit:

  python tests/run_all.py

The tests run on a Windows desktop of their own and below normal priority, so that their windows never come up where the user
works: on 2026-12-22 NVDA stalled for up to six seconds at the start of every run. --here runs them on the user's desktop.

The live test, which needs the engine and a model on this computer, is run on its own:

  python tests/live_orchestrator.py
"""
import ctypes
import glob
import os
import py_compile
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import owntemp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TESTS = ("test_speaker.py", "test_busy.py", "test_core.py", "test_one_model.py", "test_prompts.py", "test_skills.py", "test_skills_window.py", "test_portable.py", "test_carried.py", "test_portable_window.py", "test_tools_window.py", "test_pot.py", "test_models_window.py", "test_moremodels.py", "test_gemma.py", "test_unsloth.py", "test_parts.py", "test_download.py", "test_codeplan.py", "test_understand.py", "test_pointer.py", "test_touch.py", "test_gamepad.py", "test_computer.py", "test_planning.py", "test_places.py", "test_eval_patterns.py", "test_advice.py", "test_stubborn.py", "test_modelpick.py", "test_votes.py", "test_corrections.py", "test_words_everywhere.py", "test_profiles.py", "test_followups.py", "test_dates.py", "test_voice.py", "test_ask_window.py", "test_guide.py", "test_goosewindow.py", "test_partners.py", "test_scrolling.py", "test_working.py", "test_guides.py", "test_training.py", "test_shapes.py", "test_commands.py", "test_lookup.py", "test_learn.py", "test_memories.py", "test_memories_window.py", "test_updates.py", "test_access.py", "test_pageview.py", "test_runtime.py", "test_help.py", "test_nvda_stub.py",
	"test_ten.py", "test_ten_tools.py", "test_docformat.py", "test_shopping.py", "test_humancheck.py", "test_naming.py", "test_focus.py", "test_whole.py", "test_versions.py", "test_answers.py", "test_stream_answers.py", "test_scratchpad.py", "test_diagnose.py", "test_scratch_ways.py", "test_nvdalog.py", "test_skilllog.py",
	"test_appaccess.py", "test_focustools.py", "test_placing.py", "test_everyday_skills.py",
	"test_foundation.py", "test_scrub.py", "test_errors.py", "test_curator.py",
	"test_pscheck.py", "test_psdescribe.py", "test_psrun.py", "test_psflow.py",
	"test_psforms.py", "test_pocket.py", "test_psabilities.py",
	# The iteration loop for PowerShell (docs/skillschain.md, Phase 4): rounds, stop rules, the writer of pieces.
	"test_psloop.py",
	# Tools (docs/skillschain.md, Phase 5): the closest similar, the catalog, the question, the manifest, removal. A
	# stand-in for Windows and for winget: nothing is installed, removed or downloaded.
	"test_psalike.py", "test_toolpacks.py",
	# Where a skill applies (docs/skillschain.md, Phase 6): the scope ladder for skills, what a skill needs, the file
	# of skills by where they apply, and the two scope evaluation sets, measured by plain code.
	"test_scope.py",
	# Chains of skills (docs/skillschain.md, Phase 7): the parser and compiler of up to ten skills, CHAIN.md and the ten
	# chains VisionClaw comes with; and whole chains from the request to the answer with stand-in tools.
	"test_skillchain.py", "test_chain_run.py",
	# Learning and recalling by itself (docs/skillschain.md, Phase 7b): the gate with every place where nothing is
	# learned, the curator with its detectors and the replayed sequences, and the recall facade.
	"test_learnrules.py", "test_learning.py", "test_recall.py",
	# Phase 8 of docs/skillschain.md: the abilities and chains of the use cases, and what VisionClaw says about itself.
	"test_usecases.py", "test_aboutself.py",
	# The last-resort gate and the native helpers (Phase 8b of docs/skillschain.md): plain logic, a scripted model and
	# stand-ins for the compiler and the helper programs; nothing is compiled and no helper is run.
	"test_lastresort.py", "test_native.py",
	# VisionClaw's Python port held against SmallClaw's own algorithm; its TypeScript side is skipped without Node.js.
	"parity_mmr.py",
	# How fast each model really answers on this computer, and the waiting limits plain code makes of it (Phase 9 of
	# docs/skillschain.md): made-up times, no engine and no model.
	"test_pace.py",
	# How fast the model wrote and read for one request, for the Ask window's box of tokens per second (claw/speed.py):
	# a stand-in llama.cpp server on this computer, the runtime's noting, the sentences, and a whole request.
	"test_speed.py",
	# The VisionClaw chat (docs/PLAN-chatbot.md, Phase 1): the box of tokens per second in every window where a model
	# answers; the chat as plain code with a scripted model, nothing of it in the log; saved chats; the chat window with
	# the real wxPython.
	"test_speed_windows.py", "test_chat.py", "test_chatstore.py", "test_chat_window.py", "test_documents.py",
	# Documents in the chat (Phase 2b): attaching, what a message asks of them, plain answers, passages with places,
	# summaries part by part, instructions inside a file that do nothing; with a scripted model and documents the test makes.
	"test_chatdocs.py",
	# Pictures, scanned pages, charts and equations in the chat (Phase 3): picture files and pictures inside documents, OCR
	# and the parts it cannot read, a chart's numbers from its own data, equations from Office Math and MathML, LaTeX, the
	# page of an equation; with a scripted model, a stand-in OCR and a stand-in for Windows' PDF renderer.
	"test_chatpics.py",
	# Spreadsheets and calculations in the chat (Phase 4): the safe evaluator, the table model, what a message is taken for,
	# the model's small forms with the column names as its choices, every number worked out by Python; with a scripted model.
	"test_chatdata.py",
	# Searching the internet from the chat (Phase 5): when it searches, the words sent and what never goes out, the result
	# links, a check for robots left to the user, whole turns that say "From the web" and name each site; with a stand-in
	# browser and a scripted model.
	"test_websearch.py",
	# Doing things from the chat (Phase 6): talk or do by plain code, the small form and the question when it is not sure,
	# the request handed to the real orchestrator with stand-in tools, the window that was in front, a question that changes
	# nothing, a line of a file that does nothing, the chat's words kept out of the log, the stores and anything learned,
	# and the chat's own skills.
	"test_chatdo.py",
	# Making new files from the chat (Phase 7a): every kind written from blocks and tables with real headings, lists and
	# header rows and read back the same by Phase 2a's readers; "save that as a Word document in Documents" read by plain
	# code, asked, written only in the user's own folders and never over a file, read back, offered to be opened; folders of
	# the test's own, nothing in the log.
	"test_write.py", "test_chatsave.py",
	# Editing a document that is there from the chat (Phase 7b): every operation on every kind of file the tests make, the
	# rest of the file byte for byte (entry by entry), a refusal for each case, the backup, undo with the very same bytes;
	# the user's words read by plain code, Before and After asked every time, nothing in the log.
	"test_docedit.py", "test_chatedit.py", "test_chatfolder.py", "test_chatcompare.py", "test_chataccess.py",
	# A scan made into an accessible document (Group 8a, idea 4) and a form filled in (idea 5): the wording sets, the
	# files the tests make, whole turns with stand-ins for the model, OCR and the user; nothing in the log.
	"test_chatscan.py", "test_chatform.py", "test_chattables.py", "test_chatproof.py", "test_chatfront.py", "test_chatsound.py", "test_chatkinds.py", "test_chattranslate.py",
	# Study mode (Group 8b, idea 12), a folder of photos (idea 13) and the chat's answer sent to a program (idea 14). Not
	# in this list until 2026-12-17, while idea 14 was built: test_chatstudy.py and test_chatphotos.py had been run alone.
	"test_chatstudy.py", "test_chatphotos.py", "test_chatsend.py", "test_chatfrom.py", "test_chathints.py", "test_chatsure.py",
	"test_chatexport.py", "test_chatprivate.py", "test_chatprojects.py", "test_projects_window.py", "test_meaning.py",
	"test_tries.py",
	# One general way of doing things (docs/PLAN-universal.md, U1): the loop that looks, takes one small step, checks and
	# looks again, on made-up programs; and whole requests where a part no job fits is worked out or planned ahead.
	"test_universal.py", "test_universal_run.py",
	# The sets that measure those other ways (tests/eval/answers-tries*.json) and the switch that makes their stand-in
	# tools fail with everything left as it was; one whole request with a scripted model.
	"test_eval_tries.py",
	# What a model is given to read, fit to the model and to the context this computer holds for it (claw/reading.py,
	# claw/gguf.py; docs/PLAN-small-steps.md, part S2): made-up model files, a stand-in runtime and a scripted model.
	"test_reading.py",
	# What VisionClaw writes by itself is read back before it is said to be kept (docs/PLAN-small-steps.md, part S3): a
	# memory it noticed, a window's layout, a scratchpad line. Folders of the test's own.
	"test_written.py",
	# The engine the models run in, llama.cpp, kept up to date, and FFmpeg for it: plain code, then NVDA's side against
	# stand-ins for GitHub, the engine's programs and the models. Nothing goes online and nothing is run.
	"test_engines.py", "test_engine_update.py", "test_tune.py", "test_engine_tune.py", "test_processor.py",
	# Janas-LLM, a second engine (docs/PLAN-janas-lookatmyquant.md), and one way to talk to any engine: stand-ins only.
	"test_janas.py", "test_enginekinds.py", "test_janas_runtime.py", "test_planner.py", "test_scan.py", "test_bestfit.py", "test_janas_update.py", "test_bestfit_window.py",
	# A window, a program or a page learned quick or deep (claw/windowlearn.py): the words, the parts, the relations, the
	# sentences, the file, the lenses and the small questions' checks, with plain Python and a made-up window.
	"test_windowlearn.py",
	# Words typed in a hurry, spelled the way they sound or heard wrongly (claw/spelling.py, 2026-11-25): the slips, the
	# grammar, learned spellings, a doubt put to a scripted model, and the correctly spelled requests left alone.
	"test_spelling.py",
	# A request to go somewhere read against the window in front first (claw/infront.py, 2026-11-25): stand-in windows,
	# the planner's sure job, and whole requests with a scripted model.
	"test_infront.py",
	"test_gitjobs.py",
	# What takes the room on a drive and deleting old temporary files (claw/diskspace.py, disktools.py): folders of its own.
	"test_diskspace.py",
	"test_accessible.py", "test_goose.py",
	"test_attached.py", "test_goose_attached.py", "test_goose_place.py", "test_goose_tested.py", "test_goose_library.py", "test_uninstall.py", "test_proving.py", "test_gittool.py", "test_addonget.py", "test_libraries.py", "test_readerscripts.py", "test_goose_newer.py", "test_gamesound.py", "test_goose_tools.py", "test_goose_timer.py", "test_goose_commands.py", "test_goose_rounds.py", "test_goose_stuck.py", "test_goosehints.py", "test_goose_hints.py", "test_goose_talk.py", "test_goose_change.py", "test_goose_purpose.py", "test_goose_found.py", "test_finder.py", "test_pykeys.py", "test_anytool.py",
	"test_languages.py",
	# Every coding project ends in a finished program, and every add-on VisionClaw writes is installed like any other
	# (the owner, 2026-12-22): the builds as plain logic, the add-on handed to NVDA against a stand-in, older versions of NVDA.
	"test_building.py", "test_trystart.py", "test_addon_install.py", "test_oldnvda.py",
	"test_intent.py",
	"test_takeapart.py",
	# VisionClaw cleans up after itself (the owner, 2026-11-23): a safe write that fails leaves no file beside the real
	# one, every ending of a request leaves the work folder empty and only the user's own stores behind, and what NVDA
	# closing in the middle leaves is swept at the next start. Plain Python and stand-ins; the data folder is the test's own.
	"test_cleanup.py",
	# Every tool that changes something says how it looks again afterwards, and Registry.call runs that look before the
	# step is done (claw/tools.py, readback=); the few that do not yet are named with their reason.
	"test_readback.py",
	# Every tool that acts on something a model chose says how that is checked before it acts, and Registry.call runs a
	# declared check before the tool starts (claw/tools.py, precheck=; the owner, 2026-12-05); those that do not yet are
	# named with what their check must hold, on a list that only shrinks.
	"test_precheck.py",
	# What Windows security did to a file VisionClaw's work opened, read from its own log and said with the answer
	# (claw/defender.py; found inside NVDA on 2026-11-24). Made-up events; the real log is never read here.
	"test_defender.py",
	# A step one of VisionClaw's own rules refuses is not offered to be tried again, and the answer says why (found
	# inside NVDA on 2026-11-24). Whole requests with a scripted model.
	"test_refused.py",
	# Where VisionClaw acts is read from NVDA and checked right before it acts: the window, the control, its kind,
	# class and states, browse or focus mode (claw/verify.py; the owner, 2026-11-24).
	"test_verify.py",
	# A deep inspection is checked again after a fix: a finding that is still there is said, and the next kind of fix
	# is tried for it (claw/audit.py, accesstools.afterFix; docs/PLAN-small-steps.md, S5). Stand-in pages and windows.
	"test_refix.py",
	# Every module of Python's own the add-on imports is one NVDA's Python ships (tests/nvda_stdlib.json). VisionClaw
	# 1.23.0 and 1.23.1 imported symtable, which NVDA leaves out, and NVDA loaded none of VisionClaw.
	"test_nvda_stdlib.py", "test_names.py", "test_ocr_alive.py")


APART = "VC_TESTS_APART"


def apart():
	"""This script once more on a desktop of its own, where every window of a test shows and takes the focus unseen; its exit
	code, or None where Windows gives no such desktop. What a process starts is on its desktop and at its priority too.
	Read on Microsoft Learn on 2026-12-22: CreateDesktopW, CreateProcessW, STARTUPINFOW, GetExitCodeProcess."""
	import msvcrt
	from ctypes import wintypes as w

	class Startup(ctypes.Structure):
		_fields_ = [("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR)] + [
			(name, w.DWORD) for name in ("x", "y", "width", "height", "charsX", "charsY", "fill", "flags")] + [
			("show", w.WORD), ("more", w.WORD), ("moreAt", w.LPVOID), ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE)]

	class Started(ctypes.Structure):
		_fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("processId", w.DWORD), ("threadId", w.DWORD)]

	user32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
	user32.CreateDesktopW.restype = w.HANDLE
	user32.CreateDesktopW.argtypes = [w.LPCWSTR, w.LPVOID, w.LPVOID, w.DWORD, w.DWORD, w.LPVOID]
	user32.CloseDesktop.argtypes = [w.HANDLE]
	name = f"VisionClawTests{os.getpid()}"
	desktop = user32.CreateDesktopW(name, None, None, 0, 0x10000000, None)  # GENERIC_ALL
	if not desktop:
		return None
	sys.stdout.flush()
	handles = [msvcrt.get_osfhandle(stream.fileno()) for stream in (sys.stdout, sys.stderr)]
	for handle in handles:
		os.set_handle_inheritable(handle, True)
	start = Startup(cb=ctypes.sizeof(Startup), desktop="WinSta0\\" + name, flags=0x100, stdout=handles[0], stderr=handles[1])  # STARTF_USESTDHANDLES
	made, code = Started(), w.DWORD(1)
	command = ctypes.create_unicode_buffer(subprocess.list2cmdline([sys.executable, "-u", os.path.abspath(__file__), *sys.argv[1:]]))
	os.environ[APART] = "1"
	kernel32.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, w.LPVOID, w.LPVOID, w.BOOL, w.DWORD, w.LPVOID, w.LPCWSTR, ctypes.POINTER(Startup), ctypes.POINTER(Started)]
	try:
		if not kernel32.CreateProcessW(None, command, None, None, True, 0x4000, None, None, ctypes.byref(start), ctypes.byref(made)):  # BELOW_NORMAL
			return None
		kernel32.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
		while kernel32.WaitForSingleObject(made.process, 500) == 0x102:  # WAIT_TIMEOUT: Control+C is heard in between
			pass
		kernel32.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
		kernel32.GetExitCodeProcess(made.process, ctypes.byref(code))
		return code.value
	finally:
		kernel32.CloseHandle.argtypes = [w.HANDLE]
		for handle in (made.process, made.thread):
			if handle:
				kernel32.CloseHandle(handle)
		user32.CloseDesktop(desktop)


def main():
	if sys.platform == "win32" and "--here" not in sys.argv and not os.environ.get(APART):
		code = apart()
		if code is not None:
			sys.exit(code)
		print("Windows gave no desktop of their own, so the tests run on this one.")
	failed = []
	# Every file of the add-on must at least compile.
	for path in glob.glob(os.path.join(ROOT, "addon", "**", "*.py"), recursive=True):
		try:
			py_compile.compile(path, doraise=True)
		except py_compile.PyCompileError as e:
			failed.append(os.path.relpath(path, ROOT))
			print(e.msg)
	# -j 4: four tests at a time, each in a process of its own; the results are said in the same order.
	workers = int(sys.argv[sys.argv.index("-j") + 1]) if "-j" in sys.argv else 1

	def one(name):
		# Each test has a folder of its own for temporary files, removed when it ends, however it ended (owntemp.py).
		folder = tempfile.mkdtemp(prefix=owntemp.PREFIX)
		try:
			return subprocess.run([sys.executable, os.path.join(HERE, name)], cwd=HERE, capture_output=True, text=True, env=owntemp.environment(folder))
		finally:
			owntemp.removeTree(folder)
	for name, result in zip(TESTS, ThreadPoolExecutor(workers).map(one, TESTS)):
		ok = result.returncode == 0 and result.stdout.strip().endswith("OK")
		print(f"{'passed' if ok else 'FAILED'}  {name}")
		if not ok:
			failed.append(name)
			print(result.stdout[-2000:], result.stderr[-3000:])
	if failed:
		sys.exit("Failed: " + ", ".join(failed))
	print("All tests passed.")


if __name__ == "__main__":
	main()
