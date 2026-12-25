# Every program and every change is tested

**The owner, 2026-12-24, about 18:39**: "I also want visionclaw, plus visionclaw code, plus my fork of goose, to run tests on programs and on changed code, just like how premium frontier models do when they
write code, to ensure programs are as crash-free and bug-free as possible, no matter what the coding task may be."

## What a large model in the cloud does, and how it is done here

| What it does | Here |
|---|---|
| Starts the program and looks whether it stops with an error | Plain code, for every kind of program that can be run here |
| Tries what people really do wrong: nothing typed, letters where a number belongs, zero, a number below zero, a very large one | Plain code, without a model |
| Works out examples with the right answer and compares | The user's model fills in one small form (what is typed, what is pressed, what must then be said); plain code does it and compares |
| Decides whether the program or the example is wrong | One small question for the model |
| Corrects the program and tries again | Goose gets what was typed, what came and what should have come; at most `programtests.ROUNDS` times |
| Runs all earlier tests again after a change | The checks of a program are kept with VisionClaw's facts about the project and run again after every change; for a program without any, plain code first writes down what the old version does |
| Runs the project's own tests | Plain code runs them with the language's own test tool, where there are any |
| Says what was tested | In plain words: what was typed, what was pressed, what came; and what could not be tested, with the reason |

## The parts

- `claw/drive.cs.txt`: a driver, C# as every Windows compiles it, a program of its own outside NVDA. It starts the finished program on a Windows desktop nobody sees, reads its window through Windows' own accessibility interface (UI
  Automation, as a screen reader does), types, chooses and presses, and writes down what the window says after each step. So one driver works windows of every language, and a web page in Edge.
- `claw/proving.py`: plain logic: what is in a window, what plain code tries by itself, the form for the model, how an answer is compared, what goes back to Goose, every sentence.
- `prover.py`: runs it, from a copy of the project in VisionClaw's work folder. No NVDA imports.
- `programtests.py`: leads one task through: before a change, after every round, what goes back to Goose, what is kept for the next change.
- `goosetools.py`: after every round that built a program; the job `goose_test` ("test my walking program"); the setting `gooseTests`.
- The text and the skill `test-what-you-write` of the fork. The notes for Goose's model (`claw/goosenotes`) are as they were: what plain code finds and sends back needs no longer note.

## What keeps it safe

- Only a copy is started, in a job that ends it with everything it started, on a desktop nobody sees, with `VISIONCLAW_TRY` set, so VisionClaw's own parts for speech and sounds stay silent.
- A program whose source names something that deletes, sends, downloads, starts other programs, presses keys elsewhere, changes Windows, reaches outside its folder or makes a sound of its own is not tried this way, and that is said.
- A web page is opened in an Edge profile of its own that is deleted afterwards, with every address switched off.
- Buttons that close, save, open, print, send, buy and the like are not pressed.
- It runs without a question only where the user lets Goose run programs by itself (`gooseAsk`, "free"); else one question for the task.
- The reading prevents accidents; it is no sandbox.

## Not covered, and said

Android and iPhone apps, programs for Linux and macOS, scripts for screen readers, games by ear beyond their start, windows that tell Windows nothing of their controls (Tkinter, Java's Swing), and whether a program is what the user
wanted: that only they can say.
