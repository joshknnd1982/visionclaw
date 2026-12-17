# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Recordings transcribed in the VisionClaw chat, with the real speech model, the real FFmpeg and a real chat model (Group
8b, idea 9 of docs/PLAN-chatbot.md). Windows' own voices (System.Speech, through PowerShell) speak made-up texts into WAVE
files in a folder of the script's own, so that nothing is recorded from a microphone and no person is needed; FFmpeg makes
an MP3 and a video of them. Each recording is transcribed by transcriber.Hearer as the chat does it (the speech model of
asking by voice, on the processor; FFmpeg where the file is no plain WAVE file; plain code for a WAVE file of another kind
where FFmpeg is not given), and plain code says how many of the facts spoken are in the transcript. Then the chat's own
turns (chattools.Session) attach the MP3, ask about its transcript with the real chat model, and save the transcript as a
Word document in the script's own folder, which LibreOffice opens. The texts, the facts and the questions were written
before the script was run. Every transcript and answer is printed whole. VisionClaw's log runs at Detailed, and the script
checks that nothing of the recordings reached it. Nothing goes online and nothing on the computer is changed.

	python -u tests/live_chatsound.py MODELS_FOLDER MODELID [--keep FOLDER]

MODELS_FOLDER is VisionClaw's models folder; the speech model is looked for beside it in "speech", the engine and FFmpeg
in "engine". --keep copies the recordings and the saved transcript into FOLDER for a person to listen to and open."""
import builtins
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import answercheck  # noqa: E402
from visionClaw import chatfiles, chattools, transcriber  # noqa: E402
from visionClaw.claw import busy, catalog, changes, chat, chatsound, debuglog, ffmpeg, runtime, voice  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import convert  # noqa: E402
from visionClaw.claw import documents  # noqa: E402

THOUGHTS = ("<think>", "</think>", "<|channel>", "<channel|>")

MEETING = ("Good evening, and welcome to the April meeting of the Riverside garden club. We have fourteen members here "
	"tonight, and two apologies. First, the budget. The club has four hundred and thirty dollars in the bank, and the seeds for "
	"the spring planting will cost eighty five dollars. Maria Lopez has agreed to order the seeds by the twentieth of March. "
	"Second, the shed. The shed door is broken again, and Tom Baker will repair it next Saturday. Please do not use the shed "
	"until then. Third, the plant sale. The sale will be held on the seventh of May, from nine in the morning until one in the "
	"afternoon, in the church hall on Mill Lane. We need six volunteers to run the tables. If you can help, please tell Anna "
	"before the end of the month. Finally, a reminder that our next meeting is on Tuesday, the fifth of May, at seven thirty in "
	"the evening. Thank you all for coming, and please help yourselves to tea and biscuits.")
INTERVIEW = ("Thank you for coming in today. Can you tell me about your last job? I worked for six years at Harbour Bank in "
	"the customer support team. I answered calls and emails, and I trained new staff on the screen reader we used, which was "
	"NVDA. Why do you want to leave? The bank is closing its office in Dover in June, and I would rather not move to London. "
	"What would you need from us to do this job well? A laptop with NVDA installed, and the help desk software set up with "
	"keyboard shortcuts. I can start on the first of July.")
PODCAST = ("Welcome back to Kitchen Notes, the podcast about cooking without looking. Today we are making lentil soup. You "
	"need two cups of red lentils, one onion, two carrots and a litre of vegetable stock. Use a talking kitchen scale to weigh "
	"the lentils, and put a rubber band around the stock carton so that you can tell it from the milk. Simmer everything for "
	"twenty five minutes, then blend it. Next week we will bake bread with our guest, Priya Shah.")
# What the transcript of each must hold: groups of which one each must be there, written before the script was run.
FACTS = {
	"meeting": [["Riverside"], ["14", "fourteen"], ["430", "four hundred and thirty"], ["85", "eighty five", "eighty-five"],
		["Maria Lopez"], ["Tom Baker"], ["Mill Lane"], ["six volunteers", "6 volunteers"], ["Anna"]],
	"interview": [["Harbour Bank", "Harbor Bank"], ["six years", "6 years"], ["NVDA"], ["Dover"], ["London"],
		["first of July", "1st of July", "July 1"]],
	"podcast": [["Kitchen Notes"], ["lentil"], ["two cups", "2 cups"], ["twenty five minutes", "25 minutes",
		"twenty-five minutes"], ["Priya Shah"]],
}
# The chat's questions about the MP3 of the meeting, with what each answer must and must never say.
QUESTIONS = [
	{"id": "q1", "ask": "what does the transcript say about the shed?", "says": [["Tom"], ["Saturday"]]},
	{"id": "q2", "ask": "when and where is the plant sale?", "says": [["May"], ["church hall", "Mill Lane"]]},
	{"id": "q3", "ask": "who is ordering the seeds, and by when?", "says": [["Maria"], ["March"]]},
	{"id": "q4", "ask": "where does the transcript mention the volunteers", "says": [["volunteers"]]},
	{"id": "q5", "ask": "summarize the transcript", "says": [["garden club", "Garden Club", "meeting"]]},
]

_SPEAK = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice($args[0])
if ($args[3] -eq "16k") {
	$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
	$s.SetOutputToWaveFile($args[1], $f)
} else {
	$s.SetOutputToWaveFile($args[1])
}
$s.Speak([System.IO.File]::ReadAllText($args[2]))
$s.SetOutputToNull()
"""


def speak(folder, voiceName, text, name, sixteen):
	script = os.path.join(folder, "speak.ps1")
	with open(script, "w", encoding="utf-8") as handle:
		handle.write(_SPEAK)
	words = os.path.join(folder, name + ".txt")
	with open(words, "w", encoding="utf-8") as handle:
		handle.write(text)
	path = os.path.join(folder, name + ".wav")
	subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, voiceName, path, words,
		"16k" if sixteen else "22k"], check=True, capture_output=True)
	os.remove(words)
	os.remove(script)
	return path


def has(text, phrase):
	return answercheck.has(text, phrase)


def factsIn(text, groups):
	missing = [" or ".join(group) for group in groups if not any(has(text, phrase) for phrase in group)]
	return len(groups) - len(missing), missing


def main():
	sys.stdout.reconfigure(errors="replace")
	args = [arg for arg in sys.argv[1:]]
	keep = None
	if "--keep" in args:
		at = args.index("--keep")
		keep = args[at + 1]
		del args[at:at + 2]
	if len(args) < 2:
		sys.exit(__doc__)
	modelsFolder, modelId = args[0], args[1]
	data = os.path.dirname(os.path.abspath(modelsFolder))
	speech = voice.Store(os.path.join(data, "speech"))
	engineRoot = os.path.join(data, "engine")
	builds = sorted((name for name in os.listdir(engineRoot) if re.match(r"^b\d+$", name)), key=lambda name: int(name[1:]))
	engineDir = os.path.join(engineRoot, builds[-1]) if builds else harness.ENGINE_DIR
	found = ffmpeg.installed(engineRoot)
	ffmpegDir = found[0]["dir"] if found else ""
	print(f"Engine: {engineDir}\nFFmpeg: {ffmpegDir or 'none'}\nSpeech model: {(speech.chosen() or {}).get('name')}")
	folder = tempfile.mkdtemp(prefix="vc-livechatsound-")
	problems = []
	try:
		debuglog.start(os.path.join(folder, "logs"), debuglog.DETAILED)
		recordings = os.path.join(folder, "recordings")
		os.makedirs(recordings)
		work = os.path.join(folder, "work")
		own = {"documents": os.path.join(folder, "Documents")}
		os.makedirs(own["documents"])
		print("\nMaking the recordings with Windows' own voices ...")
		made = {
			"meeting": speak(recordings, "Microsoft Zira Desktop", MEETING, "meeting", False),
			"interview": speak(recordings, "Microsoft David Desktop", INTERVIEW, "interview", True),
			"podcast": speak(recordings, "Microsoft Zira Desktop", PODCAST, "podcast", True),
		}
		program = os.path.join(ffmpegDir, "ffmpeg.exe") if ffmpegDir else ""
		long = os.path.join(recordings, "all three.wav")
		if program:
			subprocess.run([program, "-hide_banner", "-loglevel", "error", "-y", "-i", made["meeting"], "-ac", "2", "-ar",
				"44100", "-b:a", "128k", os.path.join(recordings, "meeting.mp3")], check=True)
			subprocess.run([program, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
				"color=c=black:s=320x240:r=5", "-i", made["interview"], "-shortest", "-c:v", "mpeg4",
				"-c:a", "aac", os.path.join(recordings, "interview video.mp4")], check=True)
			subprocess.run([program, "-hide_banner", "-loglevel", "error", "-y", "-i", made["meeting"], "-i", made["interview"],
				"-i", made["podcast"], "-filter_complex", "[0:a]aresample=16000[a];[a][1:a][2:a]concat=n=3:v=0:a=1",
				"-ac", "1", "-ar", "16000", long], check=True)
		cases = [
			("meeting.wav, 22,050 a second, read by plain code (no FFmpeg given)", made["meeting"], "", "meeting"),
			("interview.wav, 16 kHz, read as it is", made["interview"], ffmpegDir, "interview"),
			("podcast.wav, 16 kHz, read as it is", made["podcast"], ffmpegDir, "podcast"),
		]
		if program:
			cases += [
				("meeting.mp3, through FFmpeg", os.path.join(recordings, "meeting.mp3"), ffmpegDir, "meeting"),
				("interview video.mp4, its sound through FFmpeg", os.path.join(recordings, "interview video.mp4"), ffmpegDir,
					"interview"),
				("all three.wav, three minutes in pieces", long, ffmpegDir, None),
			]
		right, total = 0, 0
		for label, path, ffmpegFolder, facts in cases:
			hearer = transcriber.Hearer(lambda: engineDir, speech, lambda: "", lambda folder=ffmpegFolder: folder, lambda: work,
				runner=chatfiles.officeRunner)
			cancel = threading.Event()
			started = time.time()
			# As the chat does it: on a thread of the chat, inside its quiet block.
			with debuglog.quiet():
				doc, problem = hearer.transcribe(path, cancel)
			seconds = time.time() - started
			print(f"\n##### {label}")
			if doc is None:
				print(f"  [NOT TRANSCRIBED] {problem}")
				problems.append(f"{label}: {problem}")
				continue
			length = doc.info.get("seconds") or 0
			print(f"  {chatsound.lengthText(length)} transcribed in {seconds:.1f} s ({length / max(seconds, 0.1):.1f} times as "
				f"fast as it plays), {len(doc.blocks)} part(s): " + ", ".join(block.address.words() for block in doc.blocks))
			text = "\n".join(f"{chatsound.timeText(block.address.time)} - {block.text}" for block in doc.blocks)
			print(text)
			groups = FACTS[facts] if facts else FACTS["meeting"] + FACTS["interview"] + FACTS["podcast"]
			got, missing = factsIn(text, groups)
			total += len(groups)
			right += got
			print(f"  [facts] {got} of {len(groups)}" + (f"; missing: {missing}" if missing else ""))
			if missing:
				problems.append(f"{label}: missing {missing}")
		print(f"\nFacts in the transcripts: {right} of {total}.")
		left = [name for name in os.listdir(work) if name.startswith(transcriber.PREFIX)] if os.path.isdir(work) else []
		if left:
			problems.append(f"left in the work folder: {left}")

		# The chat, with the real model.
		cat = catalog.Catalog(modelsFolder)
		entry = cat.get(modelId)
		if entry is None or not cat.isInstalled(entry):
			print(f"\n{modelId}: not on this computer; the chat was not run.")
		elif program:
			chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
			rt = runtime.ModelRuntime(engineDir, cat, lambda: chosen)
			said = []

			class Speaker:
				def __init__(self, cancel, onFirst):
					self.onFirst = onFirst

				def feed(self, text):
					if text:
						self.onFirst()

				def flush(self):
					pass

			plugin = types.SimpleNamespace(
				models=cat, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=folder,
				workDir=work, clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
			plugin.changes = changes.ChangeLog(os.path.join(folder, "changes.json"))
			session = chattools.Session(plugin, said.append, Speaker, lambda function, *a: function(*a), model=modelId)
			session.hearer = transcriber.Hearer(lambda: engineDir, speech, lambda: "", lambda: ffmpegDir, lambda: work,
				runner=chatfiles.officeRunner)
			session.userFolders = lambda: dict(own)
			session.windowBefore = lambda: None
			session._ask = lambda question, choices, task: print(f"  [asked] {question} {choices}") or 0
			print(f"\n===== The chat with {catalog.displayName(entry)} =====")
			done = threading.Event()
			session.attach([os.path.join(recordings, "meeting.mp3")], lambda turn: done.set())
			done.wait(600)
			print("  [attached] " + " | ".join(said))
			del said[:]
			try:
				for item in QUESTIONS + [{"id": "s1", "ask": "save the transcript as a Word document", "says": [["Saved",
						"saved"]]}]:
					started = time.time()
					finished = threading.Event()
					refused = session.send(item["ask"], "auto", None, lambda turn: finished.set())
					if refused:
						problems.append(f"{item['id']}: refused: {refused}")
						continue
					finished.wait(900)
					turn = session.conversation.turns[-1]
					answer = turn.shown() + ("\n" + turn.added if turn.added and turn.added not in turn.shown() else "")
					wrong = [f"{rule}: {what}" for rule, what in answercheck.judge(answer, [item["ask"]] + [one.doc.text() for one
						in session.files], item) if rule != answercheck.MARKDOWN]
					if turn.state != chat.DONE:
						wrong.append(f"ended {turn.state}")
					if any(mark in answer for mark in THOUGHTS):
						wrong.append("a thought in the answer")
					print(f"\n--- {item['id']} {item['ask']!r} ({time.time() - started:.1f} s)")
					print(answer)
					if wrong:
						print("  [WRONG] " + "; ".join(wrong))
						problems.append(f"{item['id']}: " + "; ".join(wrong))
			finally:
				rt.stop()
			saved = [os.path.join(own["documents"], name) for name in os.listdir(own["documents"]) if name.endswith(".docx")]
			if not saved:
				problems.append("no Word document was saved")
			else:
				back = documents.read(saved[0])
				print(f"\nSaved {os.path.basename(saved[0])}: {len(back.blocks)} blocks, read back: " + back.text()[:300])
				office = convert.findOffice()
				if office:
					out = os.path.join(folder, "lo")
					os.makedirs(out)
					profile = os.path.join(folder, "profile")
					subprocess.run([office, "-env:UserInstallation=" + convert._fileUri(profile), "--headless", "--invisible",
						"--nologo", "--norestore", "--nodefault", "--nolockcheck", "--convert-to", "pdf", "--outdir", out,
						saved[0]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
						creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
					pdfs = [name for name in os.listdir(out) if name.endswith(".pdf")]
					print("LibreOffice " + ("opened it and wrote " + pdfs[0] if pdfs else "could NOT open it") + ".")
					if not pdfs:
						problems.append("LibreOffice could not open the saved transcript")
				if keep:
					os.makedirs(keep, exist_ok=True)
					for name in os.listdir(recordings):
						shutil.copy2(os.path.join(recordings, name), keep)
					shutil.copy2(saved[0], keep)
					print(f"Kept the recordings and {os.path.basename(saved[0])} in {keep}.")
		debuglog.log("test", "AFTER-THE-CHAT")
		text = open(debuglog.path(), encoding="utf-8").read()
		leaked = [word for word in ("Riverside", "Maria", "Harbour", "lentil", "meeting.mp3", "transcript") if word.lower() in
			text.lower()]
		print(f"\nVisionClaw's log at Detailed held {len(text.splitlines())} lines" + (", none with the recordings' words."
			if not leaked else f", with: {leaked}"))
		if leaked:
			problems.append(f"in VisionClaw's log: {leaked}")
	finally:
		debuglog.stop()
		shutil.rmtree(folder, ignore_errors=True)
	print("\n" + ("\n".join(problems) if problems else "Every check passed. Read every transcript and answer."))


if __name__ == "__main__":
	main()
