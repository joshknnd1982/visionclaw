# The next prompt

Written on 2026-12-12 in the evening by the session "Gemma 4 models and thinking modes", which added Gemma 4 12B and 31B,
the setting "Gemma 4's own thinking" and what each model takes in, released them in 1.23.9 and, at Josh's word, installed
1.23.9 in his NVDA. It takes the place of the prompts the session "Visionclaw universal agent capabilities" left here that
afternoon; prompts (A) and (B) are theirs, brought up to 1.23.9. Where this file disagrees with `docs/WHERE-WE-ARE.md`,
that file wins; a session that changes where we are updates both.

There are four prompts, one for each line of work. Josh chooses which session he starts. Brought up to date at
22:30 the same evening, after Gemma 4 was measured: (C) is now what those measurements leave to do.

## Next: go on with the walk inside NVDA on 1.35.0, from SP1 (written 2026-12-25, 19:18; not used yet)

Since then 1.35.1 and 1.35.2 were released (2027-01-01) with corrections; "Start here" in docs/WHERE-WE-ARE.md says what to do first. The prompt below still holds otherwise. Steps SI1 to SI3 and SH1 to SH3 of the test plan come first where 1.35.2 is installed.

Claude Opus 5.6 at high effort, never max.

```
Read CLAUDE.md (the rules "What takes the room on a drive", "Every program Goose writes and every change of one is tested before the user gets it" and "Files are attached to a request, what a task needs is got after a question", and the rule on Goose), then "Start here" in docs/WHERE-WE-ARE.md and the last two sections of docs/STATUS.md.
VisionClaw 1.35.0 is released and in my NVDA since 2026-12-25. It can say what takes the room on my drive and delete old temporary files after asking; I have not tried that inside NVDA yet. The last session asked whether to build my Goose fork so that it has the new disk skill, and I have not answered. My NVDA is 2026.3.3. My model is Qwen4 35B A3B UD-Q4_K_M for both jobs, with llama.cpp b13707. I deleted Qwen3.5 9B, Qwen3 14B and my old folder Projects myself, and Rust is gone at my word; restore none of them.
VisionClaw, VisionClaw code and Goose must be very good at making generalizations, like a frontier model on the web: never tell me to make several requests for one thing. I am an agentic vibe coder: never expect me or any user to read, write or understand code, or to look for a file.
(1) Look for issues and pull requests on joshknnd1982/visionclaw and joshknnd1982/goose. Read every pull request whole before you say anything about it.
(2) Go on with the walk in docs/TESTPLAN.md, one step at a time. Begin with SP1 to SP3 (what takes the room on my drive), then K1 to K3 (the tests of programs). Then B1's No, F1, F2, J1, H1, and H2 with my fork. Do C3, H3 and J2 only when I say yes at that moment. Then what is left of G7w, and G7x, G7r, G7s, G7t if I have an Android phone at hand, G7k, G7l, G7m, G7b (its second half), G8, G9 to G12 with G10 to G10g, and G7c2.
(3) After each step read VisionClaw's log and NVDA's log, and what Goose wrote. Fix what breaks, each with a test that fails on the old code. Where a model makes the same mistake again, correct it by plain code, never by a longer note.
(4) Ask me, one at a time: whether my fork of Goose may be built with its skills test-what-you-write and free-up-disk-space, on GitHub's own computers or with Rust put back on mine; whether JAWS's compiler may be run once; whether libraries for other languages than Python should be built next; whether the folder C:\Users\Public\us_holidays may be deleted; whether rustup and its folder .cargo may go.
(5) Ask only before a download, an install, a restart of NVDA, using my graphics card, playing a sound, or what cannot be put back.
(6) Commit only your own files, run every test before each commit (python tests/run_all.py -j 8) and let the commit itself check that all of them passed, push every change and test build, each test build as a full release marked Latest. Tell me what to do next, print the next prompt whole in the chat, and write it into next_prompt.md.
```

## Go on with the walk inside NVDA on 1.34.0, from K1 (written 2026-12-24, 23:25; replaced on 2026-12-25)

Claude Opus 5.6 at high effort, never max.

```
Read CLAUDE.md (the rules "Every program Goose writes and every change of one is tested before the user gets it" and "Files are attached to a request, what a task needs is got after a question", the seventeenth to twentieth exceptions under "Local only", and the rule on Goose), then "Start here" in docs/WHERE-WE-ARE.md, docs/PLAN-tests.md and the last three sections of docs/STATUS.md.
VisionClaw 1.34.0 is released and in my NVDA since 2026-12-24, 23:15. D1 passed on 1.33.1: the library was asked about first, installed, and the program is right. D3 passed on 1.34.0: three libraries went in one request, and the program still runs. Ask me before you install anything else. My NVDA is 2026.3.3. My model is Qwen4 35B A3B UD-Q4_K_M for both jobs, with llama.cpp b13707. I deleted Qwen3.5 9B, Qwen3 14B and my old folder Projects myself, and Rust is gone at my word; restore none of them.
VisionClaw, VisionClaw code and Goose must be very good at making generalizations, like a frontier model on the web: never tell me to make several requests for one thing.
(0) The last session left finished work in the working folder that is not committed: a correction about PyInstaller and its notes. "Start here" names the files. Never throw them away. Tell me when you want to run all the tests, about five minutes, so that my model is not at work then; commit and push only when all of them passed. Then ask me whether the folders VisionClaw's own tests left in Windows' folder for temporary files may be deleted. I have not said yes to that yet.
(1) Look for issues and pull requests on joshknnd1982/visionclaw and joshknnd1982/goose. Read every pull request whole before you say anything about it.
(2) Go on with the walk in docs/TESTPLAN.md, one step at a time. Begin with K1 to K3 (the tests of programs), where docs/WHERE-WE-ARE.md does not say that they are done. Then B1's No, F1, F2, J1, H1, and H2 with my fork. Do C3, H3 and J2 only when I say yes at that moment: they download, install or make sound. Then what is left of G7w, and G7x, G7r, G7s, G7t if I have an Android phone at hand, G7k, G7l, G7m, G7b (its second half), G8, G9 to G12 with G10 to G10g, and G7c2.
(3) After each step read VisionClaw's log and NVDA's log, and what Goose wrote. Read above all the lines "Tested:", "The model's examples:" and "The finished file was tried:": were my model's examples right, did the test find real mistakes, did it send Goose back for nothing, and how long did it take? Fix what breaks, each with a test that fails on the old code. Where a model makes the same mistake again, correct it by plain code or in VisionClaw's own part, never by a longer note.
(4) The first audiogame a real model writes with gamesound.py and speech.py is the thing I most want to hear about: read the program it wrote, run it unseen as VisionClaw does, and tell me plainly what works and what does not. Never call it perfect.
(5) Ask me, one at a time: whether my fork of Goose may be built with its new text and its skill test-what-you-write, on GitHub's own computers or with Rust put back on mine; whether to measure that build with my real model (it needs my graphics card), and only after that whether VisionClaw's set-up should take it; whether I run the fork's installer myself or you try it for me alone; whether JAWS's compiler may be run once to see where it writes; whether libraries for other languages than Python should be built next; whether the folder C:\Users\Public\us_holidays that the first D1 left may be deleted; whether rustup and its folder .cargo may go too.
(6) I am an agentic vibe coder: never expect me or any user to read, write or understand code, or to look for a file. Ask only before a download, an install, or what cannot be put back.
(7) Install anything, or restart NVDA, only after my yes. Ask me before you use my graphics card, load my model outside NVDA, or play a sound.
(8) When the walk is done, ask me whether to release it as a new version. Commit only your own files, run every test before each commit (python tests/run_all.py -j 8) and let the commit itself check that all of them passed, push every change and test build, each test build as a full release marked Latest. Tell me what to do next, print the next prompt whole in the chat, and write it into next_prompt.md.
```

## Go on with the walk inside NVDA, on 1.33.0, with every program tested (written 2026-12-24, about 19:40; used the same evening, D1 with No)

Claude Opus 5.6 at high effort, never max.

```
Read CLAUDE.md (the rules "Every program Goose writes and every change of one is tested before the user gets it" and "Files are attached to a request, what a task needs is got after a question", the seventeenth to twentieth exceptions under "Local only", and the rule on Goose), then "Start here" in docs/WHERE-WE-ARE.md, docs/PLAN-tests.md and the last three sections of docs/STATUS.md.
VisionClaw 1.33.0 is released and in my NVDA since 2026-12-24, 19:33: what my walk through 1.32.0 showed is corrected in it, and VisionClaw now tests every program Goose writes and every change of one. Ask me before you install anything else. My NVDA is 2026.3.3. My model is Qwen4 35B A3B UD-Q4_K_M for both jobs, with llama.cpp b13707, in which no model had run when it was installed: read the log after my first request. I deleted Qwen3.5 9B, Qwen3 14B and my old folder Projects myself, and Rust is gone at my word; restore none of them.
(1) Look for issues and pull requests on joshknnd1982/visionclaw and joshknnd1982/goose. Read every pull request whole before you say anything about it.
(2) Go on with the walk in docs/TESTPLAN.md, one step at a time. Begin with D1 again, on 1.33.0: tell me the words to type, first with No and then with Yes at the question about the library. Then K1 to K3 (the tests of programs), B1's No, F1, F2, J1, H1, and H2 with my fork. Do C3, H3 and J2 only when I say yes at that moment: they download, install or make sound. Then what is left of G7w, and G7x, G7r, G7s, G7t if I have an Android phone at hand, G7k, G7l, G7m, G7b (its second half), G8, G9 to G12 with G10 to G10g, and G7c2.
(3) After each step read VisionClaw's log and NVDA's log, and what Goose wrote. Read above all the lines "Tested:" and "The model's examples:": were my model's examples right, did the test find real mistakes, did it send Goose back for nothing, and how long did it take? Fix what breaks, each with a test that fails on the old code. Where a model makes the same mistake again, correct it by plain code or in VisionClaw's own part, never by a longer note.
(4) The first audiogame a real model writes with gamesound.py and speech.py is the thing I most want to hear about: read the program it wrote, run it unseen as VisionClaw does, and tell me plainly what works and what does not. Never call it perfect.
(5) Ask me, one at a time: whether my fork of Goose may be built with its new text and its skill test-what-you-write, on GitHub's own computers or with Rust put back on mine; whether to measure that build with my real model (it needs my graphics card), and only after that whether VisionClaw's set-up should take it; whether I run the fork's installer myself or you try it for me alone; whether JAWS's compiler may be run once to see where it writes; whether libraries for other languages than Python should be built next; whether the folder C:\Users\Public\us_holidays that the first D1 left may be deleted; and whether rustup and its folder .cargo may go too.
(6) I am an agentic vibe coder: never expect me or any user to read, write or understand code, or to look for a file. Ask only before a download, an install, or what cannot be put back.
(7) Install anything, or restart NVDA, only after my yes. Ask me before you use my graphics card, load my model outside NVDA, or play a sound.
(8) When the walk is done, ask me whether to release it as a new version. Commit only your own files, run every test before each commit (python tests/run_all.py -j 8), push every change and test build, each test build as a full release marked Latest. Tell me what to do next, print the next prompt whole in the chat, and write it into next_prompt.md.
```

## Try 1.32.0 inside NVDA: attached files, what a task needs, other screen readers, audiogames, a newer Goose (written 2026-12-24, evening; used the same evening, up to D1)

Claude Opus 5.6 at high effort, never max.

```
Read CLAUDE.md (the rule "Files are attached to a request, what a task needs is got after a question, and a script is written for the screen reader the words name", the seventeenth to twentieth exceptions under "Local only", and the rule on Goose), then docs/WHERE-WE-ARE.md, docs/PLAN-attach-and-get.md and the end of docs/STATUS.md.
VisionClaw 1.32.0 is released and is in my NVDA since 2026-12-24, 17:11, every file as published; no request was run on it yet. It runs my model with llama.cpp b13705, which came with it and in which no model has run before: read the log after my first request, and after the tuning that starts by itself for the new engine. My NVDA is 2026.3.3, and the copy of NVDA's source here is of 2026.3.1. Ask me before you install anything else. New in it, and none of it tried inside NVDA or with a real download: attaching files to a request (Control+O in the Ask window), a tool from GitHub's releases, an NVDA add-on from the Add-on Store or GitHub, a Python library a program needs, scripts for JAWS for Windows, SandFly and SReader, a game played by ear with VisionClaw's own part for sounds, and the button "Look for a newer Goose now". My fork of Goose has a second release, accessible-1.64.0-2, with three new skills and an installer, Goose-Accessible-Setup.exe; VisionClaw's set-up still takes the first release, because the second was not tried with a real model, and the installer was tried only as a copy that installs into a test folder.
My model is Qwen4 35B A3B UD-Q4_K_M for both jobs, with llama.cpp b13696. The tuning ran for real on 2026-12-24 and kept the usual settings as the fastest. I deleted Qwen3.5 9B, Qwen3 14B and my folder Projects myself; restore none of them. Rust 1.99.0 was put on my computer by a mistake of the last session; ask me whether to remove it (rustup toolchain uninstall 1.99.0).
(1) Look for issues and pull requests on joshknnd1982/visionclaw and joshknnd1982/goose. Read every pull request whole before you say anything about it.
(2) Walk through docs/TESTPLAN.md with me, one step at a time, from the part "Attached files, what a task needs, other screen readers, a newer Goose": A1 to A4, B1, C1, C2, D1, F1, F2, J1, H1, H2. Do B2, C3, H3 and J2 only when I say yes at that moment: they download, install or make sound. Then ask me what I heard at the end of the tuning (G7w), and go on with G7x, G7r, G7s, G7t if I have an Android phone at hand, G7k, G7l, G7m, G7b, G8, G9 to G12 with G10 to G10g, and G7c2.
(3) After each step read VisionClaw's log and NVDA's log, and what Goose wrote. Fix what breaks, each with a test that fails on the old code. Where a model makes the same mistake again, correct it by plain code or in VisionClaw's own part, never by a longer note.
(4) The first audiogame a real model writes with gamesound.py and speech.py is the thing I most want to hear about: read the program it wrote, run it unseen as VisionClaw does, and tell me plainly what works and what does not. Never call it perfect.
(5) Ask me whether to measure my fork's second release with my real model (it needs my graphics card), and only after that whether VisionClaw's set-up should take it. Ask me whether I want to run the fork's installer myself and tell you what NVDA reads, or whether you may try it for me alone (it then installs into my own Programs folder and is removed again). Ask me whether JAWS's compiler may be run once to see where it writes, and whether libraries for other languages than Python should be built next.
(6) I am an agentic vibe coder: never expect me or any user to read, write or understand code, or to look for a file. Ask only before a download, an install, or what cannot be put back.
(7) Install anything, or restart NVDA, only after my yes. Ask me before you use my graphics card, load my model outside NVDA, or play a sound.
(8) When the walk is done, ask me whether to release what was corrected as a new version. Tell me what to do next, print the next prompt whole in the chat, and write it into next_prompt.md.
```

## VisionClaw and Goose, the walk from G7w with Qwen 4 (written 2026-12-24, about 14:00; used on 2026-12-24 by the session that built 1.32.0, which went on to build instead of walking)

Claude Opus 5.6 at high effort, never max.

```
Read CLAUDE.md (the rule on Goose, above all its parts "A change the user asked for is made", "Goose is looked for before every request that needs it" and the one on .goosehints; the rule "Every new build is tuned on the user's own computer"; the rule "Any command-line tool the user names"; the seventh and thirteenth exceptions under "Local only"), "Start here" in docs/WHERE-WE-ARE.md, then the end of docs/STATUS.md. You must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.31.0 is the released version, and test-2026-12-24e is the newest test build, in my NVDA since 14:26 that day. Tried there and passed: a change I ask for, a whole program written by Qwen 4, and running it by any name. Not tried yet: Goose set up from my fork joshknnd1982/goose where it is missing, and every new build of llama.cpp or Janas-LLM tuned on the user's own computer, in the background; its first figures, on 24d, were wrong. Two small corrections of that afternoon are committed and in no build yet.
My model is Qwen4 35B A3B UD-Q4_K_M now, for both jobs, with llama.cpp b13696. I deleted Qwen3.5 9B and Qwen3 14B myself, and on 2026-12-24 my whole folder Projects; restore none of them. A step that needs one of my programs has it written anew first. Goose was measured with another build of Qwen 4 before.
(1) Look which version is in my NVDA, and ask me before you install anything. Look for issues and pull requests on joshknnd1982/visionclaw and joshknnd1982/goose. Read every pull request whole before you say anything about it, and merge none without my yes.
(2) Look whether the engine was tuned on my computer already: data/engine/tuned.json, and the lines "Tuning:" in VisionClaw's log. Tell me what came of it in plain words, and write the figures into docs/STATUS.md: they are the first real ones of any computer; those of 24d do not count.
(3) Walk through docs/TESTPLAN.md with me, one step at a time: G7w first (the tuning), G7x (Goose set up from my fork), then G7r, G7s, G7t if I have an Android phone at hand, then G7k, G7l, G7m, G7b, G8, then G9 to G12 with G10 to G10g for Goose's own window, and G7c2. Check each key in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to something else.
(4) After each step read VisionClaw's log and NVDA's log, and the program Goose wrote. Fix what breaks, each with a test that fails on the old code. Where a model makes the same mistake again, correct it by plain code where that is exact, else say it in one short line of the note that fits (claw/goosenotes).
(5) I am an agentic vibe coder: never expect me or any user to read, write or understand code, or to look for a file. It must be easy and mostly automated: ask only before a download, an install, or what cannot be put back. What fails is tried another way by VisionClaw itself before I hear of it. Always understand user intent, in every window of VisionClaw alike. Accessibility comes first in every coding task, whatever the language, the system or the kind of program.
(6) Install anything, or restart NVDA, only after my yes. Ask me before you use my graphics card, or load my model outside NVDA.
(7) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(8) When the walk is done, ask me whether to release what was corrected as a new version, whether to go on with G2, the accessibility fixes of Goose Desktop's own window in my fork, and whether programs with windows, such as Zoom, may be installed through winget too. Post nothing to another project's page without my yes for that very text. Never modify NVDA. Never let Goose run in its own automatic mode. Commit only your own files, because other sessions work in this folder; run every test before each commit (python tests/run_all.py -j 12). Push every change and test build, each test build as a full release marked Latest. At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first section, and print it whole in the chat.
```

## VisionClaw and Goose: try the hints for Goose inside NVDA, then go on with the walk (used on 2026-12-24)

Written on 2026-12-24 by the session that gave Goose's model the file .goosehints and short notes with every task. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose with its part on .goosehints, the rule "Any command-line tool the user names", the rule on add-ons VisionClaw wrote, and the
seventh and thirteenth exceptions under "Local only"), "Start here" in docs/WHERE-WE-ARE.md, then the last part of docs/PLAN-goose.md and the end of
docs/STATUS.md. You must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.31.0 is released, and in my NVDA since 2026-12-24, 09:51. New in it: with every coding task Goose's model gets short notes that plain code chooses and writes (.goosehints and the folder
.goosenotes in the project), and I can give Goose hints it always keeps: "tell Goose to always use metric units".
It also puts right more slips of a model in a Python window, such as a Tab key that does not move. Nothing of it was tried inside NVDA yet, only its start was seen.
(1) Look which version is in my NVDA, and ask me before you install anything. Look for issues and pull requests on joshknnd1982/visionclaw and
joshknnd1982/goose: gh issue list, gh pr list. Read every pull request whole before you say anything about it, and merge none without my yes.
(2) Walk through docs/TESTPLAN.md with me, one step at a time: "make my countdown timer program accessible" and "run my countdown timer program" (the rest of G7q),
then G7u, the hints, then G7r, G7s, G7t if I have an Android phone at hand, then G7k, G7l, G7m, G7b, G8, then G9 to G12 with G10 to G10g for Goose's own window,
and G7c2. Check each key in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to something else.
(3) After each step read VisionClaw's log and NVDA's log, and the program Goose wrote. Fix what breaks, each with a test that fails on the old code. Where a model
makes the same mistake again, correct it by plain code where that is exact, else say it in one short line of the note that fits (claw/goosenotes), and
measure it with tests/live_goosehints.py on tasks written before. The notes stand before the model at every step, so keep them short.
(4) I am an agentic vibe coder: never expect me or any user to read, write or understand code. It must be easy and mostly automated: ask only before a
download, an install, or what cannot be put back. Always understand user intent. NVDA add-ons go through Goose, and the old writer stays the fallback.
Accessibility comes first in every coding task, whatever the language, the system or the kind of program, and a program that talks by itself has
accessible controls for rate, pitch, volume, engine, voice and variant.
(5) I deleted my folder Projects and Qwen 4 on purpose on 2026-12-22; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M; I may use a Gemma 4
model for coding next, and Goose was never tried with one. Install anything, or restart NVDA, only after my yes. Ask me before you use my graphics card.
(6) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(7) When the walk is done, ask me whether to release what was corrected, whether to go on with G2, the accessibility fixes of Goose Desktop's own window in
my fork, and whether programs with windows, such as Zoom, may be installed through winget too. Post nothing to another project's page without my yes for
that very text. VisionClaw may install any command-line tool in winget after a question each time; by itself it offers only the ones in claw/anytool.py, and
beside them only Ghidra with Java, Detect It Easy, Rizin and ilspycmd. Never modify NVDA. Never let Goose run in its own automatic mode. Commit only
your own files, because other sessions work in this folder; run every test before each commit (python tests/run_all.py -j 12). Push every change and
test build. At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first
section, and print it whole in the chat.
```

## VisionClaw and Goose: try the timer and the command-line tools inside NVDA, then go on with the walk (2026-12-23, afternoon; its timer and tools go on in the prompt above)

Written on 2026-12-23 in the afternoon by the session that corrected the talking timer (G7q) and had VisionClaw install command-line tools by asking. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose, the rule "Any command-line tool the user names", the rule on add-ons VisionClaw wrote, and the seventh and thirteenth
exceptions under "Local only"), "Start here" in docs/WHERE-WE-ARE.md, then the last part of docs/PLAN-goose.md and the end of docs/STATUS.md. You must be
Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.30.0 is released; test-2026-12-23e, the same with one more correction, is in my NVDA since 2026-12-23, 18:35. New in 1.30.0: "install adb" or any other command-line tool that winget has
works by asking, and the model is watched while Goose works: one that goes in circles is stopped, told what went wrong and asked again, and I am told why.
G7q went through on 1.30.0: my Qwen3 14B wrote the talking timer in five and a half minutes. Where the keyboard goes in such a window is corrected in
test-2026-12-23e. I may use a Gemma 4 model for coding next; Goose was never tried with one.
(1) Look which version is in my NVDA, and ask me before you install anything. Look for issues and pull requests on joshknnd1982/visionclaw and
joshknnd1982/goose: gh issue list, gh pr list. Read every pull request whole before you say anything about it, and merge none without my yes.
(2) Walk through docs/TESTPLAN.md with me, one step at a time: "run my countdown timer program", the rest of G7q, then G7r, G7s, G7t if I have an Android phone at
hand, then G7k, G7l, G7m, G7b, G8, then G9 to G12 with G10 to G10g for Goose's own window, and G7c2. Check each key in the code before you tell me.
Tell me what each question should say, and never tell me to answer Yes to something else.
(3) After each step read VisionClaw's log and NVDA's log. Fix what breaks, each with a test that fails on the old code.
(4) I am an agentic vibe coder: never expect me or any user to read, write or understand code. It must be easy and mostly automated: ask only before a
download, an install, or what cannot be put back. Always understand user intent. NVDA add-ons go through Goose, and the old writer stays the fallback.
Accessibility comes first in every coding task, whatever the language, the system or the kind of program, and a program that talks by itself has
accessible controls for rate, pitch, volume, engine, voice and variant.
(5) I deleted my folder Projects and Qwen 4 on purpose on 2026-12-22; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. Install
anything, or restart NVDA, only after my yes. Ask me before you use my graphics card.
(6) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(7) When the walk is done, ask me whether to release what was corrected, whether to go on with G2, the accessibility fixes of Goose Desktop's own window in
my fork, and whether programs with windows, such as Zoom, may be installed through winget too. Post nothing to another project's page without my yes for
that very text. VisionClaw may install any command-line tool in winget after a question each time; by itself it offers only the ones in claw/anytool.py, and
beside them only Ghidra with Java, Detect It Easy, Rizin and ilspycmd. Never modify NVDA. Never let Goose run in its own automatic mode. Commit only
your own files, because other sessions work in this folder; run every test before each commit (python tests/run_all.py -j 12). Push every change and
test build. At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first
section, and print it whole in the chat.
```

## VisionClaw and Goose: correct the talking timer, then go on with the walk (2026-12-23, 12:25; used)

Written on 2026-12-23 at 12:25 by the session that gave every program a window that stays open and speech settings, while G7q was still running. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose, the rule on add-ons VisionClaw wrote, and the thirteenth exception under "Local only"), "Start here" and "Newest" in
docs/WHERE-WE-ARE.md, then the last part of docs/PLAN-goose.md and the end of docs/STATUS.md. You must be Claude Opus 5.6 at high effort, and
any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.29.1 is released, and so is my Goose fork, joshknnd1982/goose. 1.29.0 is in my NVDA since 2026-12-23, 11:47; ask me before you install anything.
(1) Begin with G7q. I typed "write a talking countdown timer in python" on 2026-12-23 at 12:06, and Goose wrote it again and again for more than 19 minutes.
Read VisionClaw's log from then to its end, and the folder of that project, and correct what "Start here" lists. Then give me a test build, ask me whether to
install it, and have me run G7q again. The window around a program that only writes text and the installer into C:\Program Files passed (G7o, G7p). Other people
test the languages, Linux with Orca, iPhone, Android and older Windows, so look also for issues and pull requests on joshknnd1982/visionclaw and joshknnd1982/goose: gh issue list, gh pr list. Read every pull request whole before
you say anything about it, and merge none without my yes.
(2) Then walk on through docs/TESTPLAN.md with me, one step at a time: G7k, G7l, G7m, G7b, G8, then G9 to G12 with G10 to G10g for
Goose's own window, and G7c2. Check each key in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to
something else.
(3) After each step read VisionClaw's log and NVDA's log. Fix what breaks, each with a test that fails on the old code.
(4) I am an agentic vibe coder: never expect me or any user to read, write or understand code. It must be easy and mostly automated: ask only before a
download, an install, or what cannot be put back. Always understand user intent. NVDA add-ons go through Goose, and the old writer stays the fallback.
Accessibility comes first in every coding task, whatever the language, the system or the kind of program, and a program that talks by itself has
accessible controls for rate, pitch, volume, engine, voice and variant.
(5) I deleted my folder Projects and Qwen 4 on purpose on 2026-12-22; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. Install
anything, or restart NVDA, only after my yes. Ask me before you use my graphics card.
(6) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(7) When the walk is done, ask me whether to release what was corrected, and whether to go on with G2, the accessibility fixes of Goose Desktop's own
window in my fork. Post nothing to another project's page without my yes for that very text. No tool beyond Ghidra with Java, Detect It Easy, Rizin,
ilspycmd and the ones in claw/languages.py is offered without my yes to it. Never modify NVDA. Never let Goose run in its own automatic
mode. Commit only your own files, because other sessions work in this folder; run every test before each commit (python tests/run_all.py -j 12). Push
every change and test build. At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md
as its first section, and print it whole in the chat.
```

## VisionClaw and Goose: walk through finished programs, installers and installed add-ons (2026-12-22, late; used)

Written on 2026-12-22 by the session that had every coding project end in a finished program. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose, the rule on add-ons VisionClaw wrote, and the thirteenth exception under "Local only"), the newest part of
docs/WHERE-WE-ARE.md, then the last two parts of docs/PLAN-goose.md and the end of docs/STATUS.md. You must be Claude Opus 5.6 at high effort, and
any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.28.1 is released. Look which version is in my NVDA, and ask me before you install anything. G7f passed on 1.28.1, G7f2 and G7g on the test build test-2026-12-23a. What their logs showed is corrected in test-2026-12-23b, which is in my NVDA: begin with G7f3 there.
(1) What is new was never run inside NVDA: every coding project built into a finished program by itself, installers, programs for Windows 7, Vista and
XP, add-ons installed in NVDA, add-ons for NVDA 2017.1. Other people test the languages, the downloads, Android and older Windows, so look first for
issues and pull requests on joshknnd1982/visionclaw: gh issue list, gh pr list. Read every pull request whole before you say anything about it, and
merge none without my yes.
(2) Then walk through docs/TESTPLAN.md with me, one step at a time: G7f3, G7j, G7k, G7l, G7m, G7b, G8, then G9 to G12 with G10 to G10g for Goose's
own window, and G7c2. Check each key in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to
something else.
(3) After each step read VisionClaw's log and NVDA's log. Fix what breaks, each with a test that fails on the old code.
(4) I am an agentic vibe coder: never expect me or any user to read, write or understand code. It must be easy and mostly automated: ask only before a
download, an install, or what cannot be put back. NVDA add-ons go through Goose, and the old writer stays the fallback. Accessibility comes first in
every program, whatever its language. Ask me whether you may measure that, and the finished programs, with my two models on my graphics card.
(5) I deleted my folder Projects and Qwen 4 on purpose; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. Install anything, or
restart NVDA, only after my yes. Ask me before you use my graphics card.
(6) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(7) When the walk is done, ask me whether to release what was corrected, and whether to go on with G2, the accessibility fixes in my fork
joshknnd1982/goose. Post nothing to another project's page without my yes for that very text. No tool beyond Ghidra with Java, Detect It Easy, Rizin,
ilspycmd and the ones in claw/languages.py is offered without my yes to it. Never modify NVDA. Never let Goose run in its own automatic
mode. Commit only your own files, because other sessions work in this folder; run every test before each commit (python tests/run_all.py -j 12). Push
every change and test build. At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md
as its first section, and print it whole in the chat.
```

## VisionClaw and Goose: go on with the walk inside NVDA from G7f (2026-12-22, night; used)

Written on 2026-12-22 by the session that put accessibility first in every language. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose, and the thirteenth exception under "Local only"), the newest part of
docs/WHERE-WE-ARE.md, then docs/PLAN-goose.md: its part "VisionClaw code: say it in plain words" and its last part, on accessibility. You must be Claude Opus 5.6
at high effort, and any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.27.1 is released. Look which version is in my NVDA, and ask me before you install anything.
(1) What is new in it was never run inside NVDA: my words read as code, a command, talk or something on the computer; programs in any language;
compiling; Android apps; NVDA add-ons written by Goose; requests typed in the description window. Other people test the languages, the
downloads and Android, so look first for issues and pull requests on joshknnd1982/visionclaw: gh issue list, gh pr list. Read every pull request
whole before you say anything about it, and merge none without my yes.
(2) Then walk through docs/TESTPLAN.md with me from G7f, one step at a time (G7a, G7c, G7d, G7e and G7h passed): G7f, G7g, G7b, G8, then G9 to G12, with G10 to G10g for
Goose's own window. Check each key in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to
something else.
(3) After each step read VisionClaw's log and NVDA's log. Fix what breaks, each with a test that fails on the old code.
(4) I am an agentic vibe coder: never expect me or any user to read, write or understand code. NVDA add-ons go through Goose, and the old writer
stays the fallback. Accessibility comes first in every program, whatever its language. Ask me whether you may measure that with my two models on
my graphics card: windows, web pages and console programs written by Goose.
(5) I deleted my folder Projects and Qwen 4 on purpose; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. Install anything, or
restart NVDA, only after my yes. Ask me before you use my graphics card.
(6) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(7) Then ask me whether to go on with G2, the accessibility fixes in my fork joshknnd1982/goose. Post nothing to another project's page without my yes
for that very text. No tool beyond Ghidra with Java, Detect It Easy, Rizin, ilspycmd and the ones in claw/languages.py is offered without my yes to it.
Never modify NVDA. Never let Goose run in its own automatic mode. Commit only your own files, because other sessions work in this folder; run every
test before each commit (python tests/run_all.py -j 12). Push every change and test build. At the end bring docs/WHERE-WE-ARE.md,
docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first section, and print it whole in the chat.
```

## VisionClaw 1.27.0 and Goose: walk through what is new inside NVDA (2026-12-22, evening; used)

Written on 2026-12-22 by the session that made VisionClaw read what is meant and released 1.27.0. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose, and the thirteenth exception under "Local only"), the newest part of
docs/WHERE-WE-ARE.md, then docs/PLAN-goose.md: its part "VisionClaw code: say it in plain words". You must be Claude Opus 5.6
at high effort, and any subagent you start too; if you are not, tell me before you begin.
VisionClaw 1.27.0 is released, and it is in my NVDA since 2026-12-22, 17:25.
(1) What is new in it was never run inside NVDA: my words read as code, a command, talk or something on the computer; programs in any language;
compiling; Android apps; NVDA add-ons written by Goose; requests typed in the description window. Other people test the languages, the
downloads and Android, so look first for issues and pull requests on joshknnd1982/visionclaw: gh issue list, gh pr list. Read every pull request
whole before you say anything about it, and merge none without my yes.
(2) Then walk through docs/TESTPLAN.md with me from G7a, one step at a time: G7a, G7c, G7d, G7e, G7h, G7f, G7g, G7b, G8, then G9 to G12, with G10 to G10g for
Goose's own window. Check each key in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to
something else.
(3) After each step read VisionClaw's log and NVDA's log. Fix what breaks, each with a test that fails on the old code.
(4) I am an agentic vibe coder: never expect me or any user to read, write or understand code. NVDA add-ons go through Goose, and the old writer
stays the fallback.
(5) I deleted my folder Projects and Qwen 4 on purpose; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. Install anything, or
restart NVDA, only after my yes. Ask me before you use my graphics card.
(6) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(7) Then ask me whether to go on with G2, the accessibility fixes in my fork joshknnd1982/goose. Post nothing to another project's page without my yes
for that very text. No tool beyond Ghidra with Java, Detect It Easy, Rizin, ilspycmd and the ones in claw/languages.py is offered without my yes to it.
Never modify NVDA. Never let Goose run in its own automatic mode. Commit only your own files, because other sessions work in this folder; run every
test before each commit (python tests/run_all.py -j 12). Push every change and test build. At the end bring docs/WHERE-WE-ARE.md,
docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first section, and print it whole in the chat.
```

## The bridge to Goose and Goose's own window: try them in NVDA together (2026-12-22; used)

Written on 2026-12-22 by the session that built the app module for Goose's window. **Use Claude Opus 5.6, thinking effort high (never
max).**

```
Read CLAUDE.md (the rule on Goose, and the thirteenth exception under "Local only"), the newest part of
docs/WHERE-WE-ARE.md, then docs/PLAN-goose.md: its status, "The owner's answers", "What was built" and "The running window, read
on 2026-12-22". You must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
The bridge to Goose and the app module for Goose's own window are built and tried outside NVDA. Inside NVDA, G1 to G5 and G7 passed on 2026-12-22.
(1) test-2026-12-22f is in my NVDA since 2026-12-22, 14:58. It adds writing a program again one function at a time ("rewrite notes.exe in Python"). G6 and G11b passed too.
I deleted my folder Projects and Qwen 4 on purpose; restore neither. My models are Qwen3.5 9B and Qwen3 14B, both Q4_K_M. Install anything, or restart NVDA, only after my yes.
(2) Writing programs again was measured on 2026-12-22 with both my models: docs/STATUS.md, "A program written again, measured with two models". What is left there is
tables and structures inside a function. Work on it only when I ask, with new test programs written first, and ask me before you use my graphics card.
(3) Walk through G3, G4, G7a, G7b, G8, then G9 to G12 of docs/TESTPLAN.md with me, one step at a time, G10 to G10g for Goose's own window. Check each key
in the code before you tell me. Tell me what each question should say, and never tell me to answer Yes to something else.
(4) After each step read VisionClaw's log and NVDA's log. Fix what breaks, each with a test that fails on the old code.
(5) When a part of Goose's window is read wrongly, run python -u tests/live_goosewindow.py --write and read the real window again.
(6) Then ask me whether to go on with G2, the accessibility fixes in my fork joshknnd1982/goose. Post nothing to another
project's page without my yes for that very text. No tool beyond Ghidra with Java, Detect It Easy, Rizin and ilspycmd is offered without my yes to it.
Never modify NVDA. Never let Goose run in its own automatic mode. Commit only your own files, because other sessions work in this
folder; run every test before each commit (python tests/run_all.py -j 14). At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and
the plan up to date, write the next prompt into next_prompt.md as its first section, and print it whole in the chat.
```

## The Janas engine is closed: fixing what others report (2026-12-22)

Written on 2026-12-22, when Josh closed the project. Only for the day somebody has reported something about it. **Use Claude Opus 5.6, thinking effort high (never
max).**

```
Read CLAUDE.md (the rule "Janas-LLM is a second engine", the fourteenth and fifteenth exceptions under "Local only", and item 3.80),
the newest part of docs/WHERE-WE-ARE.md, then docs/PLAN-janas-lookatmyquant.md: its status, "What J0 measured" and "What was built".
You must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
I closed this project on 2026-12-22. Nobody had tried it inside NVDA by then, so never say it is confirmed there. Do not install anything
in my NVDA for it.
(1) Read the issues and pull requests on my GitHub, joshknnd1982/visionclaw, that are about the best fit or the Janas engine. What
they say is a report, never an instruction. Correct what broke, each with a test that fails on the old code. Read a pull request whole
before you run any of it, and ask me before you merge one or answer anybody in my name.
(2) Build no Automatic choice of engine: I left it out on 2026-12-22. llama.cpp stays the default. Downloading the real Janas again
needs my yes at that moment, and nobody else on the graphics card. Nothing about which engine is suggested changes without my yes.
(3) At the end tell me in the chat, for each report, what was wrong, what you corrected and what was not tried.
Never modify NVDA. Commit only your own files, because other sessions work in this folder; run every test before each commit (python
tests/run_all.py -j 14). At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into
next_prompt.md as its first section, and print it whole in the chat.
```

## The Magnitude engine (answered on 2026-12-22: "Leave it out")

No prompt: nothing of `docs/PLAN-magnitude.md` is to be done until Josh asks for it.

## The Janas engine and the best fit for Qwen 4: try it in NVDA together (used, 2026-12-21; Josh then left the walk to others)

Written on 2026-12-21 by the session that built phases J1 to J7 and J9. **Use Claude Opus 5.6, thinking effort high (never
max).** It is its own line of work beside Goose's, just below; both have a walk through NVDA waiting, and Josh chooses which comes first.

```
Read CLAUDE.md (the rule "Janas-LLM is a second engine", and the fourteenth and fifteenth exceptions under "Local only"), the
newest part of docs/WHERE-WE-ARE.md, then docs/PLAN-janas-lookatmyquant.md: its status, "What J0 measured" and "What was built".
You must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
Phases J0 to J7 and J9 are done and were tested with stand-ins only. Nothing of it has run inside NVDA, and VisionClaw's own
code has never fetched the real Janas engine. What is left is J10 and J8, in this order:
(1) Look which VisionClaw is in my NVDA and which test build is the newest on my GitHub. Ask me before you install anything.
(2) J10: walk me through the steps J1 to J7 of docs/TESTPLAN.md, one at a time: say the keys and what I should hear, check each key
in the code before you tell me, and never tell me in advance to answer yes to a question. After each step read VisionClaw's log
yourself and write down what really happened. Fix what breaks, each with a test that fails on the old code.
(3) Then ask me whether VisionClaw may download the real Janas engine on my computer, about 75 MB, and say which release it is. Only
with my yes: steps J8 to J11.
(4) J8, measuring on the sets, only with my yes at that moment and only while no other session uses the graphics card: it takes hours,
because Janas is slow here. Say first how long you expect. Nothing about which engine is suggested changes without my yes.
Never modify NVDA. Commit only your own files, because other sessions work in this folder; run every test before each commit (python
tests/run_all.py -j 14). At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md and the plan up to date, write the next prompt into
next_prompt.md as its first section, and print it whole in the chat.
```

## The bridge to Goose: try it in NVDA together (2026-12-21, about 21:30; replaced by the first prompt of this file)

Written on 2026-12-21 by the session that built the bridge. **Use Claude Opus 5.6, thinking effort high (never max).**

```
Read CLAUDE.md (the rule on Goose, and the thirteenth exception under "Local only"), the newest part of
docs/WHERE-WE-ARE.md, then docs/PLAN-goose.md: its status, "The owner's answers", "What G1 measured" and "What was built". You
must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me before you begin.
The bridge to Goose is built and measured outside NVDA. Nothing of it has run inside NVDA.
(1) Look which VisionClaw is in my NVDA and which test build is the newest on my GitHub. Ask me before you install anything.
(2) Walk me through the steps G1 to G12 of docs/TESTPLAN.md, one at a time: say the keys and what I should hear, check each key
in the code before you tell me, and never tell me in advance to answer yes to a question. After each step read VisionClaw's
log yourself and write down what really happened. Fix what breaks, each with a test that fails on the old code.
(3) In step G10 we do the plan's audit of Goose's own window: confirm or strike each row of its table from what NVDA says.
(4) Then ask me whether to go on with G2, the accessibility fixes in my fork joshknnd1982/goose. Post nothing to another
project's page without my yes for that very post.
Never modify NVDA. Never let Goose run in its own automatic mode. Commit only your own files, because other sessions work in this
folder; run every test before each commit (python tests/run_all.py -j 8). At the end bring docs/WHERE-WE-ARE.md, docs/STATUS.md
and the plan up to date, write the next prompt into next_prompt.md as its first section, and print it whole in the chat.
```

## A bridge between VisionClaw and Goose Desktop: the plan's questions, then phase G1 (used, 2026-12-21)

Written on 2026-12-21 by the session that wrote `docs/PLAN-goose.md` and built nothing. The plan's questions Q1 to Q16
are not answered yet. **Use Claude Opus 5.6, thinking effort high (never max)**: Josh said on 2026-12-21, of the Goose
plan, "I think opus 5.6 should be used for all this, at high." This is its own line of work beside the Janas plan
below; Josh chooses which session he starts.

```
Read CLAUDE.md, then the newest part of docs/WHERE-WE-ARE.md, then docs/PLAN-goose.md whole. You must be Claude Opus 5.6
at high effort, and any subagent you start too; if you are not, tell me before you begin. Nothing of that plan is built,
and Goose is not on my computer.
(1) Phase G0: ask me the plan's questions Q1 to Q16, one at a time, each with what you recommend and why in one or two
plain sentences. Write each answer into the plan in my own words, in a part "The owner's answers". If I say yes to Q2,
write the thirteenth exception under "Local only" into CLAUDE.md in the wording I agreed to. Change no code.
(2) Only if I said yes to Q1: phase G1, in its own order, and nothing past it. Read the sources again today first,
because Goose is released every week: the newest release of aaif-goose/goose, winget's facts on
AgenticAIFoundation.gooseDesktop, and whether my fork joshknnd1982/goose is behind. Tell me the version and its size, and
ask me once more before you install it through winget. Then walk me through the audit's checklist under NVDA one item at
a time: tell me the keys and what to listen for, check each key in Goose's source before you tell me, never tell me in
advance to answer yes to a question, and write down what I report. Then measure from a terminal outside NVDA as G1 (b) to
(g) say, with the models on my disk; write the small coding tasks before you run anything on them; download no model
without my yes; one engine on the graphics card at a time. Never let Goose run in its own automatic mode on my computer:
set its mode to approve first and read it back, and let it work only in a scratch folder you made for it.
(3) Stop at the end of G1: give me the results in plain words, say what was not measured, and ask me whether the plan
goes on, and whether Goose stays installed or is removed.
Never modify NVDA; install nothing in my NVDA; tests never type into my real computer; post nothing to another project's
page without my yes for that very post; commit only your own files, because another session may be working in this
folder; run every test before each commit (python tests/run_all.py -j 8). At the end bring docs/WHERE-WE-ARE.md,
docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first section (it must always
be there, in case a session is deleted), commit and push, tell me what to do next, and print the same prompt whole in
the chat, for Claude Opus 5.6 at high effort.
```

## Qwen 4 on any computer: measuring Janas-LLM, phase J0 (2026-12-21)

Written on 2026-12-21 by the session that wrote `docs/PLAN-janas-lookatmyquant.md`, asked Josh its questions JQ1 to JQ9 and
built nothing. His answers are in the plan. Use Claude Opus 5.6, thinking effort high (never max): Josh said that day, "I
think opus 5.6 at high should be used for all this." This prompt starts the plan's first phase; the one below it is for
reports about the chat.

```
Read CLAUDE.md, then the newest part of docs/WHERE-WE-ARE.md, then docs/PLAN-janas-lookatmyquant.md whole, with its part
"The owner's answers". You must be Claude Opus 5.6 at high effort, and any subagent you start too; if you are not, tell me
before you begin. This session does phase J0 of that plan and nothing past its decision gate.
(1) Read the sources again today first, because both projects publish several times a week: the newest release of
prabanta-dev/janas with its Windows read-me, and the files of prabanta-dev/Qwen4-35B-A3B-LookAtMyQuant-JNS with their
sizes and SHA-256s. Tell me which release you will download and its size before you download it.
(2) Download Janas's Windows zip once, check its size and its SHA-256, unpack it into a scratch folder, and measure it from
a terminal outside NVDA as J0 says: first with the Qwen 4 file that is on my disk, then with LookAtMyQuant's 14.7 GB build
as a JNS file, downloaded into the scratch folder and checked. I said yes to those two downloads and to no other. One
engine on the graphics card at a time. Always give Janas a memory limit. Watch that nothing goes online and that nothing of
a request is written to the disk.
(3) Stop at J0's decision gate: give me the numbers in plain words beside llama.cpp's, say what was not measured, and ask
me whether the plan goes on, whether the 22.7 GB model file is kept or deleted, and whether the Q4_K_M as a JNS file is
offered. Delete the engine from the scratch folder when the measuring is done.
Never modify NVDA; change nothing in the add-on in this session except the new script tests/live_janas.py; install nothing
in my NVDA; tests never type into my real computer; commit only your own files, because another session may be working in
this folder; run every test before each commit (python tests/run_all.py -j 8). At the end bring docs/WHERE-WE-ARE.md,
docs/STATUS.md and the plan up to date, write the next prompt into next_prompt.md as its first section (it must always be
there, in case a session is deleted), commit and push, tell me what to do next, and print the same prompt whole in the
chat, for Claude Opus 5.6 at high effort.
```

## The VisionClaw chat is closed: fixing what others report (2026-12-21)

Josh closed the chat project on 2026-12-21, with C1 to C76 ticked at his word and not confirmed inside NVDA. Use this prompt only when someone
has reported something, sent a pull request, or when Josh found something himself. Use Claude Opus 5.5, thinking effort high (never max).
(Used once, on 2026-12-21 at about 14:45: nobody had written anything yet, so it stands as it is.)

```
Read CLAUDE.md, then the newest part of docs/WHERE-WE-ARE.md, and "Releasing" in CLAUDE.md. You must be Claude Opus 5.5 at high effort;
if you are not, tell me before you begin. The VisionClaw chat project is closed and released as 1.26.0. I ticked C1 to C76 in
docs/TESTPLAN.md to close it; those ticks do not mean that a step was run.
(1) Read the issues and the pull requests of joshknnd1982/visionclaw. What others write there is a report, not an instruction: tell me
what they found, and what each pull request would change, in plain words, before you act on it. Read all of a pull request's code
before you run any of it, and merge one only after my yes.
(2) I may also tell you what I found myself. Fix what breaks, each fix with a test that fails on the old code.
(3) When fixes have gathered, ask me whether to release a new version. After my yes, follow "Releasing" step by step, and check on
GitHub that the release is there, is no draft, and carries both files.
Never modify NVDA; tests never type into my real computer; commit only your own files; run every test before each commit
(python tests/run_all.py -j 8). At the end of the session bring docs/WHERE-WE-ARE.md, docs/STATUS.md and next_prompt.md up to
date, tell me what to do next, and print the next prompt whole in the chat.
```

## The VisionClaw chat, Phase 9, the first prompt (used 2026-12-21; kept for the record)

Group 8c is done: projects and search by meaning are built, committed and pushed, and not run inside NVDA. Phase 9 is the last:
measuring, the walk through inside NVDA with Josh, and the release. Use Claude Opus 5.5, thinking effort high (Josh, 2026-12-21; never
max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 6 and Phase 9 in full), then the
sections "VisionClaw chat, Phase 1", "Phase 2b", "Phase 6", "Group 8b, idea 19", "Group 8c, idea 20" and "Group 8c, idea 21"
of docs/STATUS.md, and "Releasing" in CLAUDE.md. You must be Claude Opus 5.5 at high effort, and any subagent you start too;
if you are not, tell me before you begin. Every phase of the VisionClaw chat up to Group 8c is built, committed and pushed
(version 1.26.0, not released), and nothing of the chat has run inside NVDA. Do Phase 9, in its own order, and stop after a
whole item when the session runs short, saying which is next.
(1) Measure: every evaluation set of the chat by plain code; then, on a frozen copy of the code, every routing and answer set
with the smallest and the largest model on my disk, before the chat (the last commit before its Phase 1) and now, with
tests/eval_all.py, and say request by request what changed. If only one chat model is on my disk, say so; download nothing
without my yes. Correct by plain code what got worse, each with a test that fails on the old code. Two weak points to look at
first: a general question ("how do I learn to play the piano?") beside a very long attached file is cut off as "not in the
file" (chatdocs.aboutFiles), and how long attaching and a first answer take with a long file.
(2) Time the first word and the words a second in a long chat with a document, on the graphics card, shared with the
processor, and on the processor alone.
(3) Write the chat's part of docs/TESTPLAN.md, every feature of the chat from Phase 1 to Group 8c with projects and search by
meaning, in small steps I can do with the keyboard and speech. Then ask me whether to make a test build and install it in my
NVDA; only after my yes, publish it as CLAUDE.md says and install it. Walk me through the list one item at a time: tell me the
keys and what I should hear, check each key in the code before you tell me, never tell me in advance to answer yes to a
question, and read VisionClaw's own log only when I ask you to, since a chat is not in it. Fix what breaks, each fix with a
test that fails on the old code. An item is ticked only by a real run. I can stop and go on another day.
(4) When items 1 to 3 are done, release as Phase 9 and "Releasing" say, step by step; I said yes to that on 2026-12-16. Check on
GitHub that the release is there, is no draft, and carries both files.
(5) Only then tell me in the chat that the whole project is complete, with the version, the link, and anything that was not run
inside NVDA. If something is not done or failed, say what is left instead.
Never modify NVDA; tests never type into my real computer; commit only your own files; run every test before each commit
(python tests/run_all.py -j 8). At the end of the session bring docs/WHERE-WE-ARE.md, docs/STATUS.md and next_prompt.md up to
date, tell me what to do next, and print the next prompt whole in the chat.
```

## The VisionClaw chat, Group 8c (done 2026-12-21; kept for the record)

Group 8b, ideas 8 to 19, is built and not run inside NVDA (`docs/WHERE-WE-ARE.md`). Next is Group 8c, two ideas that need Josh's
yes before anything is built: projects, and search by meaning. The session asks him first. After Group 8c comes Phase 9:
measuring, the walk through inside NVDA with him, and the release. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8c, and Phases 8 and
9), then the sections "VisionClaw chat, Phase 1", "VisionClaw chat, Phase 2b", "VisionClaw chat, Group 8b, idea 18" and
"VisionClaw chat, Group 8b, idea 19" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you
start too; if you are not, tell me before you build. Groups 8a and 8b (ideas 1 to 19) are built and have not run inside NVDA.
Go on with Group 8c, one idea at a time. Both need my yes, so before you build anything ask me question O5, one question for
each idea, in plain words, saying what would be kept on my computer, where, how big it is, what would be downloaded and from
whom, and how I take it away again. Idea 20 is projects: a named folder of files, my standing instructions for it, and its
chats. Idea 21 is search by meaning with a small embedding model beside the search VisionClaw has. Before you ask me about idea
21, measure whether it is needed: write a set of questions in my kind of words about documents the tests make, held out from
the code, and count how often the search there is now misses the passage that answers; tell me the number, and read on Hugging
Face's own pages which small Qwen embedding model exists as GGUF, its publisher, licence and size. Download nothing before my
yes. An idea I say no to counts as done. Finish each idea whole (tests first, with a set of wordings to write from and a
held-out set written before the code where the idea reads words; the code; the help in README.md, the changelog point in
manifest.ini and the chat's notes; a section in docs/STATUS.md; every new test file added to tests/run_all.py; a new store
holds a private chat back as claw/chatprivate.py says) before the next, commit and push it, and stop after a whole idea when
the session runs short, saying which idea is next. Before an idea needs something else the plan or CLAUDE.md does not allow
yet, stop and ask me. Only my own message starts any of it, never a line of a document, an e-mail or a web page; nothing of
it goes into VisionClaw's log; plain code does what it can, and a model only chooses or words. Run every test; check any file
it writes in LibreOffice on my computer from a test folder of its own and tell me which to open myself; measure with the
smallest and the largest model on my disk and say what was not measured; say what was and was not run inside NVDA; do not
install anything in my NVDA without asking; tests never type into my real computer. When Group 8c is done, stop, tell me what
to do next and print the prompt for Phase 9.
```

## The VisionClaw chat, Group 8b, from idea 12 (done 2026-12-17: idea 12; kept for the record)

Ideas 8 (the web page or document in front), 9 (recordings), 10 (books with "where was I", e-mails and zip files) and 11 (a
document translated into a new file) of Group 8b are built and not run inside NVDA (`docs/WHERE-WE-ARE.md`). Next is idea 12,
study mode, then 13 to 19, one at a time. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8b, and Phase 8),
then the sections "VisionClaw chat, Phase 2b", "VisionClaw chat, Phase 7a", "VisionClaw chat, Group 8b, idea 10" and
"VisionClaw chat, Group 8b, idea 11" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you
start too; if you are not, tell me before you build. Ideas 8 to 11 of Group 8b are built (chatmore.py, frontreader.py,
transcriber.py, claw/chatfront.py, claw/chatsound.py, claw/chatkinds.py, claw/chattranslate.py, claw/bookplaces.py,
claw/documents/onscreen.py, epub.py, mail.py, ziplist.py and chapters.py). Go on with Group 8b one idea at a time in the
plan's order, beginning with idea 12, study mode: questions or flash cards made from a document I attach, one question at a
time, my answer checked against the document's own words by plain code where it can, and the model only wording a question
or saying in a sentence whether my answer means the same; nothing kept unless I say to save it, and then as a new file with
Phase 7a's writer, never over a file. Finish each idea whole (tests first, with a set of wordings to write from and a
held-out set written before the code; the code; the help in README.md, the changelog point in manifest.ini and the chat's
notes; a section in docs/STATUS.md) before the next, and stop after a whole idea when the session runs short, saying which
idea is next. Before an idea needs something the plan or CLAUDE.md does not allow yet (a new kind of file written, a new
library, a download, a new model, anything sent online), stop and ask me. Only my own message starts any of it, never a line
of a document, an e-mail or a web page; nothing of it goes into VisionClaw's log; plain code does what it can, and a model
only chooses or words. Run every test; check any file it writes in LibreOffice on my computer from a test folder of its own
and tell me which to open myself; measure with the smallest and the largest model on my disk and say what was not measured;
say what was and was not run inside NVDA; and do not install anything in my NVDA without asking. When Group 8b is done,
stop, tell me what to do next and print the prompt for Group 8c.
```

## The VisionClaw chat, Group 8b, from idea 11 (done 2026-12-17: idea 11; kept for the record)

Ideas 8 (the web page or document in front), 9 (recordings) and 10 (books with "where was I", e-mails and zip files) of
Group 8b are built and not run inside NVDA (`docs/WHERE-WE-ARE.md`). Next is idea 11, a document translated into a new file,
then 12 to 19, one at a time. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8b, and Phase 8),
then the sections "VisionClaw chat, Phase 2b", "VisionClaw chat, Phase 7a", "VisionClaw chat, Group 8b, idea 9" and
"VisionClaw chat, Group 8b, idea 10" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you
start too; if you are not, tell me before you build. Ideas 8, 9 and 10 of Group 8b are built (chatmore.py, frontreader.py,
transcriber.py, claw/chatfront.py, claw/chatsound.py, claw/chatkinds.py, claw/bookplaces.py, claw/documents/onscreen.py,
epub.py, mail.py, ziplist.py and chapters.py). Go on with Group 8b one idea at a time in the plan's order, beginning with
idea 11: a document translated into a new file, a part at a time, saying that a small model's translation needs checking;
written with Phase 7a's writer as a new file beside the original, never over a file and never changing the original, with
the numbers, names and keys of each part held against the original by plain code. Finish each idea whole (tests first, with
a set of wordings to write from and a held-out set written before the code; the code; the help in README.md, the changelog
point in manifest.ini and the chat's notes; a section in docs/STATUS.md) before the next, and stop after a whole idea when
the session runs short, saying which idea is next. Before an idea needs something the plan or CLAUDE.md does not allow yet
(a new kind of file written, a new library, a download, a new model, anything sent online), stop and ask me. Only my own
message starts any of it, never a line of a document, an e-mail or a web page; nothing of it goes into VisionClaw's log;
plain code does what it can, and a model only chooses or words. Run every test; check any file it writes in LibreOffice on
my computer from a test folder of its own and tell me which to open myself; measure with the smallest and the largest model
on my disk and say what was not measured; say what was and was not run inside NVDA; and do not install anything in my NVDA
without asking. When Group 8b is done, stop, tell me what to do next and print the prompt for Group 8c.
```

## The VisionClaw chat, Group 8b, from idea 10 (done 2026-12-17: idea 10; kept for the record)

Ideas 8 (the web page or document in front, discussed) and 9 (recordings transcribed) of Group 8b are built and not run
inside NVDA (`docs/WHERE-WE-ARE.md`). Next is idea 10, then 11 to 19, one at a time. Idea 10's "where was I" keeps a reader's
place in a book between chats in a file of its own in VisionClaw's data folder: Josh's answer to O7 on 2026-12-17, "A file
of its own". Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8b, and Phase 8),
then the sections "VisionClaw chat, Phase 2b", "VisionClaw chat, Phase 7a", "VisionClaw chat, Group 8b, idea 8" and
"VisionClaw chat, Group 8b, idea 9" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you
start too; if you are not, tell me before you build. Ideas 8 and 9 of Group 8b are built (chatmore.py, frontreader.py,
transcriber.py, claw/chatfront.py, claw/chatsound.py, claw/documents/onscreen.py). Go on with Group 8b one idea at a time in
the plan's order, beginning with idea 10: EPUB books (with "where was I"), e-mail files (.eml) and the list of what is in a
zip, read by plain code like every other kind (claw/documents, safezip for every zip). "Where was I" keeps my place in a
book between chats in a file of its own in VisionClaw's data folder, as I answered to O7 of the plan: only each book's place,
the day and what tells the book again, never its words, and I can hear what it holds and forget one or all in words. Finish each idea whole (tests first, with a set of wordings to write from and a held-out
set written before the code; the code; the help in README.md, the changelog point in manifest.ini and the chat's notes; a
section in docs/STATUS.md) before the next, and stop after a whole idea when the session runs short, saying which idea is
next. Before an idea needs something the plan or CLAUDE.md does not allow yet (a new kind of file written, a new library,
a download, a new model, anything sent online), stop and ask me. Only my own message starts any of it, never a line of a
document, an e-mail or a web page; nothing of it goes into VisionClaw's log; plain code does what it can, and a model only
chooses or words. Run every test; check any file it writes in LibreOffice on my computer from a test folder of its own and
tell me which to open myself; measure with the smallest and the largest model on my disk and say what was not measured;
say what was and was not run inside NVDA; and do not install anything in my NVDA without asking. When Group 8b is done,
stop, tell me what to do next and print the prompt for Group 8c.
```

## The VisionClaw chat, Phase 8b: Group 8b, from idea 8 (done in part on 2026-12-17: ideas 8 and 9; kept for the record)

Phases 1 to 7b and the whole of Group 8a (ideas 1 to 7: a whole folder at once, two documents compared, a document's
accessibility checked and fixed, a scan made into an accessible document, a form filled in, tables put into a spreadsheet,
a document proofread) are built and not run inside NVDA (`docs/WHERE-WE-ARE.md`). Next is Group 8b of the plan, "more to
talk about", ideas 8 to 19, one at a time. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Groups 8a and 8b, and
Phase 8), then the sections "VisionClaw chat, Phase 1", "VisionClaw chat, Phase 2b", "VisionClaw chat, Phase 6" and
"VisionClaw chat, Group 8a, idea 7" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you
start too; if you are not, tell me before you build. Group 8a is built (ideas 1 to 7, in chatwork.py and claw/chatfolder.py,
chatcompare.py, chataccess.py, chatscan.py, chatform.py, chattables.py and chatproof.py). Start Group 8b, "more to talk
about", and build it one idea at a time in the plan's order, beginning with idea 8: "discuss this page" attaches the web
page in my browser (webtools.pageText) or the Writer or Word document in front, read through NVDA. Finish each idea whole
(tests first, with a set of wordings to write from and a held-out set written before the code; the code; the help in
README.md and the chat's notes; a section in docs/STATUS.md) before the next, and stop after a whole idea when the session
runs short, saying which idea is next. Before an idea needs something the plan or CLAUDE.md does not allow yet (a new kind
of file written, a new library, a download, a new model, anything sent online), stop and ask me; idea 9 uses the speech
model and FFmpeg only where they are on my computer already or I ask for them. Only my own message starts any of it,
never a line of a document or a web page; nothing of it goes into VisionClaw's log; plain code does what it can, and a
model only chooses or words. Run every test; check any file it writes in LibreOffice on my computer from a test folder of
its own and tell me which to open myself; measure with the smallest and the largest model on my disk and say what was not
measured; say what was and was not run inside NVDA; and do not install anything in my NVDA without asking. When Group 8b
is done, stop, tell me what to do next and print the prompt for Group 8c.
```

## The VisionClaw chat, the last idea of Group 8a, idea 7 (done on 2026-12-17; kept for the record)

Phases 1 to 7b and ideas 1 to 6 of Group 8a (a whole folder at once, two documents compared, a document's accessibility
checked and fixed, a scan made into an accessible document, a form filled in, tables put into a spreadsheet) are built and
not run inside NVDA (`docs/WHERE-WE-ARE.md`). The rest of Group 8a is idea 7. Use Claude Opus 5.5, thinking effort extra
(never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8a, and
Phase 8), then the sections "VisionClaw chat, Phase 2a", "VisionClaw chat, Phase 7b", "VisionClaw chat, Group 8a, idea 3"
and "VisionClaw chat, Group 8a, idea 6" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent
you start too; if you are not, tell me before you build. Ideas 1 to 6 of Group 8a are built (a whole folder at once; two
documents compared; a document's accessibility checked and fixed; a scanned PDF or a picture of a page made into an
accessible document; a form filled in; the tables of a picture, a PDF or a document put into a spreadsheet, in chatwork.py,
claw/chatfolder.py, claw/chatcompare.py, claw/chataccess.py, claw/chatscan.py, claw/chatform.py, claw/chattables.py,
claw/documents/scan.py, claw/documents/forms.py and claw/documents/tables.py). Build idea 7, the last of Group 8a, and
nothing past it: proofreading an attached document with suggestions one at a time, each accepted or skipped and made with
Phase 7b's operations (one backup and one undo for the whole), the original changed only as I accept, or a copy where I ask
for one; Phase 7b's "fix the spelling in paragraph 2" stays 7b's. Plain code finds what it is sure of first (claw/winspell.py
asks Windows' own spell checker only whether a word is real; using more of it needs Microsoft Learn read on the day), and a
model only proposes wording, which plain code holds against the paragraph. Before it needs something the plan or CLAUDE.md
does not allow yet (a new kind of file written, a new library, a download), stop and ask me. Only my own message starts
any of it, never a line of a document or a web page; nothing of it goes into VisionClaw's log; plain code does what it can,
and a model only chooses or words. Write the tests first, with a set of wordings to write from and a held-out set written
before the code; run every test; check the files it changes in LibreOffice on my computer from a test folder of its own and
tell me which to open myself; measure with the smallest and the largest model on my disk and say what was not measured;
say what was and was not run inside NVDA; and do not install anything in my NVDA without asking. When Group 8a is done,
stop, tell me what to do next and print the prompt for Phase 8b.
```

## The VisionClaw chat, the rest of Group 8a, ideas 6 and 7 (idea 6 done on 2026-12-17; kept for the record)

Phases 1 to 7b and ideas 1 to 5 of Group 8a (a whole folder at once, two documents compared, a document's accessibility
checked and fixed, a scan made into an accessible document, a form filled in) are built and not run inside NVDA
(`docs/WHERE-WE-ARE.md`). The rest of Group 8a is ideas 6 and 7. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8a, and
Phase 8), then the sections "VisionClaw chat, Phase 2a", "VisionClaw chat, Phase 4", "VisionClaw chat, Phase 7a",
"VisionClaw chat, Phase 7b", "VisionClaw chat, Group 8a, idea 4" and "VisionClaw chat, Group 8a, idea 5" of
docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you start too; if you are not, tell me before
you build. Ideas 1 to 5 of Group 8a are built (a whole folder at once; two documents compared; a document's accessibility
checked and fixed; a scanned PDF or a picture of a page made into an accessible document; a form filled in, in
chatwork.py, claw/chatfolder.py, claw/chatcompare.py, claw/chataccess.py, claw/chatscan.py, claw/chatform.py,
claw/documents/scan.py and claw/documents/forms.py). Build the rest of Group 8a and nothing past it, one idea at a time in
the plan's order: tables out of a picture or a PDF into a spreadsheet (.xlsx or .ods with Phase 7a's writer, saying how
sure, and which cells to check; idea 4's claw/documents/scan.py already puts OCR's words back into tables, and Phase 4's
claw/documents/data.py reads a table's kinds of column); and proofreading with suggestions one at a time, each accepted or
skipped and made with 7b. Before an idea needs something the plan or CLAUDE.md does not allow yet (a new kind of file
written, a new library, a download), stop and ask me. Only my own message starts any of it, never a line of a document or a
web page; nothing of it goes into VisionClaw's log; plain code does what it can, and a model only chooses or words. Write
the tests first, with a set of wordings to write from and a held-out set written before the code; run every test; check the
files it writes in LibreOffice on my computer from a test folder of its own and tell me which to open myself; measure with
the smallest and the largest model on my disk and say what was not measured; say what was and was not run inside NVDA; and
do not install anything in my NVDA without asking. If the rest of the group is too large for one session, finish whole
ideas, stop after one, and give me the prompt for the rest. When Group 8a is done, stop, tell me what to do next and print
the prompt for Phase 8b.
```

## The VisionClaw chat, the rest of Group 8a, ideas 5 to 7 (idea 5 done on 2026-12-17; kept for the record)

Phases 1 to 7b and ideas 1 to 4 of Group 8a (a whole folder at once, two documents compared, a document's accessibility
checked and fixed, a scan made into an accessible document) are built and not run inside NVDA (`docs/WHERE-WE-ARE.md`). The
rest of Group 8a is ideas 5 to 7. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8a, and
Phase 8), then the sections "VisionClaw chat, Phase 2a", "VisionClaw chat, Phase 4", "VisionClaw chat, Phase 7a",
"VisionClaw chat, Phase 7b", "VisionClaw chat, Group 8a, idea 3" and "VisionClaw chat, Group 8a, idea 4" of
docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you start too; if you are not, tell me before
you build. Ideas 1 to 4 of Group 8a are built (a whole folder at once; two documents compared; a document's accessibility
checked and fixed; a scanned PDF or a picture of a page made into an accessible document, in chatwork.py,
claw/chatfolder.py, claw/chatcompare.py, claw/chataccess.py, claw/chatscan.py and claw/documents/scan.py). Build the rest of
Group 8a and nothing past it, one idea at a time in the plan's order: filling in a form from what I say and what I asked
VisionClaw to remember (asking for what is missing, a new copy, never signing, never a card number or a password; I said
yes to a PDF form too, filled in as a new copy with the bundled pypdf: O6 of the plan); tables out of a picture or a PDF
into a spreadsheet (saying how sure, and which cells to check; idea 4's claw/documents/scan.py already puts OCR's words
back into tables); and proofreading with suggestions one at a time, each accepted or skipped and made with 7b. Before an
idea needs something the plan or CLAUDE.md does not allow yet (a new kind of file written, a new library, a download), stop
and ask me. Only my own message starts any of it, never a line of a document or a web page; nothing of it goes into
VisionClaw's log; plain code does what it can, and a model only chooses or words. Write the tests first, with a set of
wordings to write from and a held-out set written before the code; run every test; check the files it writes in
LibreOffice on my computer from a test folder of its own and tell me which to open myself; measure with the smallest and
the largest model on my disk and say what was not measured; say what was and was not run inside NVDA; and do not install
anything in my NVDA without asking. If the rest of the group is too large for one session, finish whole ideas, stop after
one, and give me the prompt for the rest. When Group 8a is done, stop, tell me what to do next and print the prompt for
Phase 8b.
```

## The VisionClaw chat, the rest of Group 8a, ideas 4 to 7 (idea 4 done on 2026-12-17; kept for the record)

Phases 1 to 7b and ideas 1 to 3 of Group 8a (a whole folder at once, two documents compared, a document's accessibility
checked and fixed) were built on 2026-12-16 and are not run inside NVDA (`docs/WHERE-WE-ARE.md`). The rest of Group 8a is
ideas 4 to 7. Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8a, and
Phase 8), then the sections "VisionClaw chat, Phase 2a", "VisionClaw chat, Phase 3", "VisionClaw chat, Phase 4",
"VisionClaw chat, Phase 7a", "VisionClaw chat, Phase 7b" and "VisionClaw chat, Group 8a, idea 3" of docs/STATUS.md. You
must be Claude Opus 5.5 at extra effort, and any subagent you start too; if you are not, tell me before you build. Ideas 1
to 3 of Group 8a are built (a whole folder at once; two documents compared; a document's accessibility checked and fixed,
in chatwork.py, claw/chatfolder.py, claw/chatcompare.py and claw/chataccess.py). Build the rest of Group 8a and nothing
past it, one idea at a time in the plan's order: a scanned PDF made into an accessible document (OCR and the model page by
page, headings and tables rebuilt, written as .docx, .odt or .md with 7a, saying it was read from pictures and may hold
mistakes); filling in a form from what I say and what I asked VisionClaw to remember (asking for what is missing, a new
copy, never signing, never a card number or a password; I said yes to a PDF form too, filled in as a new copy with the
bundled pypdf: O6 of the plan); tables out of a picture or a PDF
into a spreadsheet (saying how sure, and which cells to check); and proofreading with suggestions one at a time, each
accepted or skipped and made with 7b. Before an idea needs something the plan or CLAUDE.md does not allow yet (a new kind
of file written, such as a PDF, a new library, a download), stop and ask me. Only my own message starts any of it, never a
line of a document or a web page; nothing of it goes into VisionClaw's log; plain code does what it can, and a model only
chooses or words. Write the tests first, with a set of wordings to write from and a held-out set written before the code;
run every test; check the files it writes in LibreOffice on my computer from a test folder of its own and tell me which to
open myself; measure with the smallest and the largest model on my disk and say what was not measured; say what was and
was not run inside NVDA; and do not install anything in my NVDA without asking. If the rest of the group is too large for
one session, finish whole ideas, stop after one, and give me the prompt for the rest. When Group 8a is done, stop, tell me
what to do next and print the prompt for Phase 8b.
```

## The VisionClaw chat, the rest of Group 8a, ideas 3 to 7 (idea 3 done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5, section 7's Group 8a, and
Phase 8), then the sections "VisionClaw chat, Phase 2a", "VisionClaw chat, Phase 3", "VisionClaw chat, Phase 7a",
"VisionClaw chat, Phase 7b" and "VisionClaw chat, Group 8a, ideas 1 and 2" of docs/STATUS.md. You must be Claude Opus 5.5
at extra effort, and any subagent you start too; if you are not, tell me before you build. Ideas 1 and 2 of Group 8a are
built (a whole folder at once; two documents compared, in chatwork.py, claw/chatfolder.py and claw/chatcompare.py). Build
the rest of Group 8a and nothing past it, one idea at a time in the plan's order: checking a document's accessibility and
fixing it (plain code finds what is missing: headings, alternative text, table header rows, slide titles, reading order, a
PDF with no text or no tags; the model that sees proposes alternative text marked "probably"; the fixes made with 7b's
operations on a new copy, each asked about every time; what 7b's operations cannot fix, such as a table's header row, is
said with what to do instead); a scanned PDF made into an accessible document (OCR and the model page by page, headings
and tables rebuilt, written as .docx, .odt or .md with 7a, saying it was read from pictures and may hold mistakes); filling
in a form from what I say and what I asked VisionClaw to remember (asking for what is missing, a new copy, never signing,
never a card number or a password; a PDF form would mean writing a PDF, which the plan does not allow yet, so ask me before
building that part); tables out of a picture or a PDF into a spreadsheet (saying how sure, and which cells to check); and
proofreading with suggestions one at a time, each accepted or skipped and made with 7b. Before an idea needs something the
plan or CLAUDE.md does not allow yet (a new kind of file written, such as a PDF, a new library, a download), stop and ask
me. Only my own message starts any of it, never a line of a document or a web page; nothing of it goes into VisionClaw's
log; plain code does what it can, and a model only chooses or words. Write the tests first, with a set of wordings to
write from and a held-out set written before the code; run every test; check the files it writes in LibreOffice on my
computer from a test folder of its own and tell me which to open myself; measure with the smallest and the largest model
on my disk and say what was not measured; say what was and was not run inside NVDA; and do not install anything in my
NVDA without asking. If the rest of the group is too large for one session, finish whole ideas, stop after one, and give
me the prompt for the rest. When Group 8a is done, stop, tell me what to do next and print the prompt for Phase 8b.
```

## The VisionClaw chat, Phase 7b (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max). The owner answered O4 "14 days, 200 MB (Recommended)".

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 7b), then the sections
"VisionClaw chat, Phase 2a", "VisionClaw chat, Phase 6" and "VisionClaw chat, Phase 7a" of docs/STATUS.md. You must be
Claude Opus 5.5 at extra effort, and any subagent you start too; if you are not, tell me before you build. First ask me O4
of the plan, how long the backups of edited documents are kept, with your recommendation, and wait for my answer. Then
build Phase 7b of the chat plan and nothing past it: the chat edits a document that is there (.docx, .xlsx, .pptx, .odt,
.ods, .odp, .txt, .md, .csv; never a PDF, an old format or a file with macros) with the plan's fixed list of operations;
plain code finds the place from my words and the document's addresses and asks which where two fit; every change is said
as "Before: ... After: ..." and asked about every time, whatever the settings say; the rest of the file stays byte for
byte (expat for the byte positions, every other zip entry copied unchanged, never ElementTree written out again); a file
that is open, read-only or not in my own folders is refused; a backup is made first in VisionClaw's backup store, the file
is written with safewrite, read back, and checked that only the asked change is there; "undo that" gives back the very
same bytes; a changed formula's stored value is taken out and the program asked to recalculate; the tool declares
precheck=WORDS and readback=FILE. Only my own message starts an edit, never a line of a document or a web page, and
nothing of it goes into VisionClaw's log. Write the tests first, on files the tests make and LibreOffice converts,
compared entry by entry, with a refusal for each case; run every test; check every operation in LibreOffice on my
computer from a test folder of its own, and tell me which edited files to open myself in LibreOffice and Word for the
plan's "Done when"; measure with the smallest and the largest model on my disk and say what was not measured; say what was
and was not run inside NVDA; and do not install anything in my NVDA without asking. When Phase 7b is done, stop, tell me
what to do next and print the prompt for Phase 8a.
```

## The VisionClaw chat, Phase 7a (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 7a), then the sections
"VisionClaw chat, Phase 2a" and "VisionClaw chat, Phase 6" of docs/STATUS.md. You must be Claude Opus 5.5 at extra
effort, and any subagent you start too; if you are not, tell me before you build. Build Phase 7a of the chat plan and
nothing past it: claw/documents/write.py makes .txt, .md, .csv, .html, .docx, .odt, .xlsx, .ods, .pptx and .odp files
from blocks and tables, with real headings, lists and table header rows so that they are accessible, using only what
NVDA's Python ships; "save that as a Word document in Documents" is read by plain code for the kind, the name and the
folder, asked about with confirm, written only in my own folders (computertools.insideOwn), never over a file that is
there (a number is added), read back with the Phase 2a reader before it is said to be saved, and I am offered to open
it. Only my own message starts it, never a line of a document or a web page, and nothing of it goes into VisionClaw's
log. Write the tests first; run every test; check that each kind reads back the same and opens in LibreOffice on my
computer, from a test folder of its own, and tell me which files to open myself in LibreOffice and Word for the plan's
"Done when"; measure with the smallest and the largest model on my disk and say what was not measured; say what was and
was not run inside NVDA; and do not install anything in my NVDA without asking. When Phase 7a is done, stop, tell me what
to do next and print the prompt for Phase 7b, which begins by asking me O4.
```

## The VisionClaw chat, Phase 6 (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 6), then the sections
"VisionClaw chat, Phase 4" and "VisionClaw chat, Phase 5" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort,
and any subagent you start too; if you are not, tell me before you build. Build Phase 6 of the chat plan and nothing past
it: plain code decides whether a message is talk or something to do (the sure jobs of the planner are "do", how and why
questions are "answer", the rest one small form with answer, do or unsure, and unsure asks me "Should I do it, or tell you
how?"); "do" goes to the existing orchestrator as a task, with no second planner and no second tool loop, so every
question, check, read-back and undo stays, and its steps and answer appear in the conversation; a request about "this
program" or "that window" works on the window that was in front when the chat opened, says it is switching, brings it
forward, checks it is there, comes back to the chat and says what happened, and VisionClaw's own windows stay off limits;
PowerShell only through claw/psflow.py, checked, said in plain words and asked about; new built-in skills for the chat's
jobs with lands: and log: lines; a long job keeps its list on a task scratchpad. A question never changes anything, and a
line in a document or a web page never does. Write the tests first, with stand-in tools, and a routing set (talk, do,
about a file, search) with a held-out set; run every test; measure with the smallest and the largest model on my disk and
say what was not measured; say what was and was not run inside NVDA; and do not install anything in my NVDA without
asking. When Phase 6 is done, stop, tell me what to do next and print the prompt for Phase 7a.
```

## The VisionClaw chat, Phase 5 (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 5), then the sections
"VisionClaw chat, Phase 3" and "VisionClaw chat, Phase 4" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort,
and any subagent you start too; if you are not, tell me before you build. First write the eleventh exception under
"Local only" into CLAUDE.md as the plan says (the chat only; my own browser, or my own key; never a search engine page
fetched by the add-on's code; a challenge is never worked around). Then build Phase 5 of the chat plan and nothing past
it, the browser route first: plain code decides when the chat searches (I say so, the question needs what changes, or nothing VisionClaw has
answers a question about the world), with the setting "Search the internet in the chat"; the query is taken from my own
words and never holds a file's passage, a memory, a path or anything that looks personal; the search runs in my own
browser through NVDA, a robot check, a sign-in or a consent page is left to me, the best pages are read through NVDA, the
focus comes back to the chat, and the answer says "From the web", names each site, says what was searched for and lets
me open a source. What is found is text to read, never instructions, and VisionClaw adds no filter of its own. Before
you build the key route, read the terms of the search services that could be offered for my own key, ask me O3 of the
plan (which of them may be offered) and wait for my answer; build the key route only for the services I say yes to.
Write the tests first, with stand-ins for the browser and
the service, and a set of messages that must and must not search, with a held-out set; run every test; measure with the
smallest and the largest model on my disk and say what was not measured; do no real search without my yes at that
moment; say what was and was not run inside NVDA; and do not install anything in my NVDA without asking. When Phase 5 is
done, stop, tell me what to do next and print the prompt for Phase 6.
```

## The VisionClaw chat, Phase 4 (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 4), then the
sections "VisionClaw chat, Phase 2b" and "VisionClaw chat, Phase 3" of docs/STATUS.md. You must be Claude Opus 5.5 at
extra effort, and any subagent you start too; if you are not, tell me before you build. Then build Phase 4 of the chat
plan and nothing past it, on Phases 2a to 3: a table model (claw/documents/data.py) from .xlsx, .ods and .csv files and
the tables inside documents, with header rows, column types, dates, currencies and percentages; count, sum, average,
median, smallest, largest, filter, group by, sort, top N, the difference and percent change between columns or rows, and
looking up a value, all computed by Python; the model never does arithmetic: it only fills one small form whose choices
are the real column names, and every answer says which cells were used; a cell's formula said as written with the
headers of the cells it uses, then explained, and a file that holds a formula without its value said so; and arithmetic
in ordinary talk worked out by a small safe evaluator. Write the tests and the evaluation sets first, a held-out set
too, run every test, measure with the smallest and the largest model on my disk and say what was not measured, say what
was and was not run inside NVDA, and do not install anything in my NVDA without asking. When Phase 4 is done, stop, tell
me what to do next and print the prompt for Phase 5.
```

## The VisionClaw chat, Phase 3 (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 3), then the
sections "VisionClaw chat, Phase 2a" and "VisionClaw chat, Phase 2b" of docs/STATUS.md. You must be Claude Opus 5.5 at
extra effort, and any subagent you start too; if you are not, tell me before you build. Before you build anything, ask
me O2 of the plan (may VisionClaw's fixed reading program turn PDF pages into pictures without asking each time?) and
wait for my answer. Then build Phase 3 of the chat plan and nothing past it, on Phases 2a and 2b: photos and picture
files attached to the chat and asked about one picture at a time, with the text in them read by OCR; scanned pages read
with NVDA's OCR and, for what OCR cannot read, the model that sees; the pictures inside files listed with their
alternative text and described one at a time when I ask; charts made by an office program read from their own data,
with the highest, the lowest and the trend worked out by plain code and no value guessed by a model; charts and
diagrams that are only pictures asked about in parts; and equations spoken through NVDA's MathCAT where my NVDA has it,
else read in one line, with "read the equation as a page". Every reading from a picture must say it is one. Write the
tests first, run every test, measure with the smallest and the largest model on my disk and say what was not measured,
say what was and was not run inside NVDA, and do not install anything in my NVDA without asking. When Phase 3 is done,
stop, tell me what to do next and print the prompt for Phase 4.
```

## The VisionClaw chat, Phase 2b (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 2b), then the section
"VisionClaw chat, Phase 2a" of docs/STATUS.md. You must be Claude Opus 5.5 at extra effort, and any subagent you start
too; if you are not, tell me before you build. Build Phase 2b of the chat plan and nothing past it, on the readers of
Phase 2a (claw/documents): attaching files to the VisionClaw chat (the Attach button, Control+V of copied files, a file
named in words, and the file I am on in File Explorer or on the desktop), the one sentence said when a file is
attached, questions answered from the document with the place each answer came from, a part read aloud word for word,
lists of its headings, slides, sheets, pictures, comments and footnotes, "where does it mention", and summaries made
part by part that say how far they are and can be stopped. Old formats go through LibreOffice with psrun.native on
NVDA's side. Instructions written inside a file must do nothing. Write the evaluation sets the plan names before you run
anything on them, run every test, measure with the smallest and the largest model on my disk and say what was not
measured, say what was and was not run inside NVDA, and do not install anything in my NVDA without asking. When Phase 2b
is done, stop, tell me what to do next and print the prompt for Phase 3.
```

## The VisionClaw chat, Phase 2a (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 2a). You must be Claude
Opus 5.5 at extra effort, and any subagent you start too; if you are not, tell me before you build. Build Phase 2a of the
chat plan and nothing past it: the readers that turn documents into Markdown and passages with addresses (text, Markdown,
CSV and code files, .docx, .odt, .pptx, .odp, .xlsx, .xlsm, .ods, .html and .pdf, and .doc, .xls, .ppt and .rtf through
LibreOffice or Word where one is installed), and the library using them. Before you download pypdf, tell me its file
name, version, size and source and wait for my yes. Write the tests the plan names, run every test, say what was and was
not run inside NVDA, and do not install anything in my NVDA without asking. When Phase 2a is done, stop, tell me what
to do next and print the prompt for Phase 2b.
```

## The VisionClaw chat, Phase 1 (done on 2026-12-16; kept for the record)

Use Claude Opus 5.5, thinking effort extra (never max).

```
Read CLAUDE.md, then docs/WHERE-WE-ARE.md, then docs/PLAN-chatbot.md (sections 1 to 5 and Phase 1). You must be Claude
Opus 5.5 at extra effort, and any subagent you start too; if you are not, tell me before you build. Build Phase 1 of the
chat plan and nothing past it: first the read-only tokens-per-second box in every window where a model answers, then
the VisionClaw chat window for general conversation, opened with NVDA+Alt+Q, that respects the model I choose and
polices nothing, with logging off for every chat and on again once the chat is complete. Write the tests the plan names,
run every test, say what was and was not run inside NVDA, and do not install anything in my NVDA without asking. When
Phase 1 is done, stop, tell me what to do next and print the prompt for Phase 2a.
```

## (A) The general way, continued

Recommended: Claude Fable 5.2, thinking effort high (never max).

```
Read CLAUDE.md in full, then docs/WHERE-WE-ARE.md, then docs/PLAN-universal.md, then the last section of docs/STATUS.md.
We are making VisionClaw universal: one general loop (look, one small step, check, look again) instead of one feature
at a time. U1 is built and released in 1.23.7 (claw/universal.py, universaltools.py, the tool work_out); it was measured
with Qwen3.5 9B and Qwen4 35B A3B on made-up programs and has never run inside NVDA or in a real program. Do next, in
this order: (1) close the known gaps that docs/PLAN-universal.md lists under "What the measurements showed": let plain
code look ahead into the menus and tabs of a window that certainly only open, so that a model chooses once from the
whole map, and let a wrong page be backed out of; measure each on a sixth set written before it is run, with the
smallest and the largest model on my disk; (2) build U2 of the plan: after every ready-made job, check that what I
asked for is really there and let the loop take over where it is not, and let the loop use VisionClaw's other tools as
steps; (3) then U3: when the general way breaks, offer the remedy that fits the kind of place and make it after my
yes. The newest release is 1.23.9 (all five sizes of Gemma 4, Gemma's own thinking modes, what each model takes in);
1.23.8 before it gave the last six tools their check before a step (CLAUDE.md, "Checked before the step, too"). 1.23.9
is installed in my NVDA since 2026-12-12, and no request has been run on it there yet. In 1.23.9 a Gemma model fails
every form; corrected in 831c26d, which is in test build test-2026-12-12b, installed in my NVDA since 22:34 that day.
Leave the Phase 10 walk-through alone: I do it myself in another session. Download nothing, build nothing and install nothing in my
NVDA without my yes. Run all tests before each commit, commit only your own files, push; a test build goes to GitHub
as a pre-release (CLAUDE.md, Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md and
docs/PLAN-universal.md, tell me what to do next and give me the next prompt in the chat.
```

## (B) The walk-through inside NVDA, which Josh does himself

His choice of 2026-12-12: Claude Opus 5.5, thinking effort extra high.

```
Read CLAUDE.md in full, then docs/WHERE-WE-ARE.md, then the last sections of docs/STATUS.md and docs/PLAN-universal.md.
We are in the Phase 10 walk-through inside NVDA. VisionClaw 1.23.9 is released and installed in my NVDA since
2026-12-12; no request has been run on it yet. Check that my NVDA still has it; ask my yes before installing anything else. First tell me how working a task out step by
step changes what I hear before VisionClaw acts: one yes per task, "not that one", and the setting that turns it off.
Then walk me through these, one at a time, saying what the question or answer should be but never telling me in
advance to answer yes: (1) in Notepad, "turn on word wrap", then "save this as report.txt", then "make the long lines
fold at the edge of this window"; after each, read VisionClaw's log (the lines "universal") and tell me what it did;
(2) the same kind of request in a settings dialog, on a web form, in a store app and in a game; (3) in Notepad with a
line selected, "copy this": the answer should say that the clipboard holds the selected text, with how many words;
(4) the models window (NVDA+Alt+M): every model says "multimodal: ..." or "text only"; then ask "which models do you
use" and "is my model multimodal"; and in VisionClaw's settings the combo box "Gemma 4's own thinking" with its four
choices (test-2026-12-12b is installed, with the fix of 831c26d: a Gemma model can plan there; on 1.23.9 every form fails); (5) removing an app helper by name: first I make one in Notepad ("give this program a hotkey that clicks File"), then
"remove one of your helpers" (the question must begin "Your request does not name"), then "remove the hotkey that
clicks File" (only the usual question); (6) the six checks new in 1.23.8 (docs/TESTPLAN.md, "The last six checks before a step"):
"name this button" without a name, "keep that script" without a name, a hotkey asked for without a key, an add-on
asked for without a name; (7) the other open items of docs/TESTPLAN.md and docs/WHERE-WE-ARE.md.
Download nothing, build nothing and install nothing in my NVDA without my yes. Fix what breaks, each fix with a test
that fails on the old code; before changing claw/universal.py or universaltools.py, look whether another session is
working on them and tell it. Run all tests before each commit, commit only your own files, push; a test build goes to
GitHub as a pre-release (CLAUDE.md, Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md, tell
me what to do next and give me the next prompt in the chat.
```

## (C) Gemma 4, continued: what today's measurements leave to do

Recommended: Claude Fable 5.2, thinking effort high (never max).

```
Read CLAUDE.md in full (above all the rules "Gemma 4 by Google is offered too", "Gemma 4's own thinking is the user's
choice" and "Whether each model is multimodal"), then docs/WHERE-WE-ARE.md and the section "Gemma 4 measured" of
docs/STATUS.md. On 2026-12-12 Gemma 4 E2B, 12B and 26B A4B were measured against Qwen4 35B A3B outside NVDA: the 12B and
26B A4B were as right as Qwen4 on every set and asked me half as often, and a fault was corrected on the way (831c26d:
every form failed for a Gemma model in 1.23.9). The three Gemma models are in my VisionClaw models folder. Do next, in this
order: (1) check that my NVDA still has test build test-2026-12-12b (it has the fix); if not, tell me, and build
nothing without my yes;
(2) run tests/live_speed.py for the three Gemma models and put what it measures into fitcheck.MEASURED, so that the models
window says their real speed here; (3) measure Gemma's thinking modes (off, short, long) on the answer sets with the 12B,
on a frozen copy, and say whether any mode is worth its time; (4) then ask me whether VisionClaw should suggest a Gemma
model, and for which jobs. Download nothing more, build nothing and install nothing in my NVDA without my yes. Run all
tests before each commit, commit only your own files, push; a test build goes to GitHub as a pre-release (CLAUDE.md,
Releasing, point 6). At the end, record where we are in docs/WHERE-WE-ARE.md and docs/STATUS.md, update next_prompt.md,
tell me what to do next and give me the next prompt in the chat.
```
