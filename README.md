# VisionClaw

VisionClaw is an add-on for the NVDA screen reader. You type or say a request in plain words, and AI models that run on your own computer carry it out, one small step at a time.

## Contents

<!-- contents: written by tools/write_help_html.py from the headings of this file; do not change it by hand -->
- [Introduction](#introduction)
- [What is new in 1.35.0](#what-is-new-in-1350)
- [What was new in 1.34.0](#what-was-new-in-1340)
- [System requirements](#system-requirements)
- [Installing and starting VisionClaw](#installing-and-starting-visionclaw)
- [The keys of VisionClaw](#the-keys-of-visionclaw)
- [Settings](#settings)
- [Asking VisionClaw](#asking-visionclaw)
- [Chatting with VisionClaw](#chatting-with-visionclaw)
- [Working the computer for you](#working-the-computer-for-you)
- [While VisionClaw works](#while-visionclaw-works)
- [Working through a task](#working-through-a-task)
- [Working a task out step by step](#working-a-task-out-step-by-step)
- [The focus and where you are](#the-focus-and-where-you-are)
- [Models](#models)
- [How VisionClaw words its answers](#how-visionclaw-words-its-answers)
- [Programs and games NVDA cannot read](#programs-and-games-nvda-cannot-read)
- [The control you are on](#the-control-you-are-on)
- [Pictures, forms and documents](#pictures-forms-and-documents)
- [The web](#the-web)
- [Making a website or program accessible](#making-a-website-or-program-accessible)
- [How a window is laid out](#how-a-window-is-laid-out)
- [Working the mouse from the keyboard](#working-the-mouse-from-the-keyboard)
- [Controls that need more than a click](#controls-that-need-more-than-a-click)
- [Fingers and pressure](#fingers-and-pressure)
- [Games that read the mouse directly](#games-that-read-the-mouse-directly)
- [A game controller](#a-game-controller)
- [Dials, knobs and sliders](#dials-knobs-and-sliders)
- [When you have a hand on a mouse](#when-you-have-a-hand-on-a-mouse)
- [Asking NVDA about itself](#asking-nvda-about-itself)
- [Questions answered from NVDA, the program, its window and Windows](#questions-answered-from-nvda-the-program-its-window-and-windows)
- [The add-ons you have installed](#the-add-ons-you-have-installed)
- [Which version is installed](#which-version-is-installed)
- [The JAWS Migration Assistant and ClassicSpeech](#the-jaws-migration-assistant-and-classicspeech)
- [VisionClaw's own voice](#visionclaws-own-voice)
- [NVDA's own log](#nvdas-own-log)
- [Commands on your computer: PowerShell](#commands-on-your-computer-powershell)
- [Tools such as grep](#tools-such-as-grep)
- [Add-ons written by VisionClaw](#add-ons-written-by-visionclaw)
- [Skills](#skills)
- [Native helpers, the last resort](#native-helpers-the-last-resort)
- [Code, commands and talk](#code-commands-and-talk)
- [Goose: programs written for you](#goose-programs-written-for-you)
- [Chains of steps](#chains-of-steps)
- [Scratchpads](#scratchpads)
- [Learning about a program](#learning-about-a-program)
- [Guides and training material](#guides-and-training-material)
- [What VisionClaw learns by itself](#what-visionclaw-learns-by-itself)
- [Memories](#memories)
- [Your library](#your-library)
- [Object names](#object-names)
- [Problems and VisionClaw's own log](#problems-and-visionclaws-own-log)
- [Privacy](#privacy)
- [Building, testing and contributing](#building-testing-and-contributing)
- [Licence and credits](#licence-and-credits)
<!-- /contents -->

## Introduction

VisionClaw is an NVDA add-on that carries out requests written in plain language. It runs two small AI models on your own computer: a vision model that looks at the screen, and a coder model that checks plans and writes code. An agent core splits each request into small steps and carries them out with tools inside NVDA. VisionClaw sends nothing to the internet except downloads that you agree to. It needs no account and no API key.

### What VisionClaw does

- Finds and changes NVDA settings, and runs NVDA commands, from a description in your own words. It tells you the key to press next time.
- Describes the screen, a window, an element or an image on the clipboard, and answers questions about it.
- Reads windows that NVDA cannot read from their picture, names controls that have no label, and makes websites and programs accessible with lasting fixes.
- Opens programs, folders and settings pages by name, and works windows, the Recycle Bin, the computer's volume and your files.
- Uses the web through your own browser and NVDA's browse mode.
- Works the mouse pointer from the keyboard, and works controls that need touch, a pen or a game controller.
- Answers questions from NVDA's help, the program in front, its window and Windows.
- Writes small NVDA add-ons and gives programs their own hotkeys.
- Runs PowerShell scripts, after saying in plain words what each one does and asking you.
- Remembers what you ask it to remember, and keeps notes and skills that you can read, change and delete.

You type a request in a window, or speak it.

### Who VisionClaw is for

VisionClaw is for blind people who use NVDA with speech or braille. You do not need to know NVDA. VisionClaw finds the right NVDA setting or command from your description. If you have never used NVDA, you can ask how to do something and you are told the keys. VisionClaw is worked from the keyboard.

### Reading this guide

The guide is in chapters, and each chapter is in sections. In browse mode, press 2 to move to the next chapter and 3 to move to the next section. The list of contents at the top links to every chapter. The part on what is new comes right after this chapter. The same text is the help page that NVDA opens for the add-on.

### How VisionClaw carries out a request

Press NVDA+Alt+C, type a request and press Enter. VisionClaw then works as follows.

1. VisionClaw splits your request into its separate parts. It matches each part to a short, fixed list of steps. Each step uses one tool, for example finding a setting and then changing it.
2. Each of the two models decides on its own how to handle each part. If they choose the same, the work starts. If not, each is told the other's choice and decides again. If they still differ, you are asked to choose, but only when one of the ways would change something. When both ways only look, VisionClaw tries one, and the other if the first finds nothing.
3. With one model for both jobs, there is nothing to agree on. The model chooses once, and VisionClaw compares its choice with your own words. If they point to something else, the model looks again. If it still chooses differently, you are asked which you meant, again only when one of them would change something.
4. VisionClaw carries out one step at a time, and checks what really happened before it goes on. When a step fails, the model sees the error and corrects itself. If it stays stuck, the other model gives it a hint. If that does not help, and VisionClaw can tell that nothing was changed, it tries another way that your words point to, and checks that way too. It tries up to five ways in all, fewer when each try takes long on your computer, and tells you each time why the way before did not work. Only then are you asked whether to skip, retry or stop, and told which ways were tried. A step that changed something part way, a no from you, and anything VisionClaw does not do are never tried again by themselves.
5. VisionClaw announces every step. Press NVDA+Alt+P to hear where the task is at any time. When a large model or a high thinking level keeps you waiting, VisionClaw says how far it is by itself. You can change this under status updates in the Settings chapter.
6. Press NVDA+Alt+X to stop the task at once, even in the middle of a model's answer.
7. What VisionClaw says it did is taken from what the tools reported. It tells you when a part could not be done.
8. When a step first fails and then works, VisionClaw keeps the lesson on your computer and uses it for similar requests.

VisionClaw asks before it changes a setting, clicks, presses keys or types, unless you turn that off. See the Settings chapter.

### Testing status

VisionClaw has been tested with plain Python, with stand-ins for NVDA, Windows, the mouse and the internet, and with the real models through the engine that comes with VisionClaw. Inside NVDA 2026.3.1, the developer has run part of the test plan in docs/TESTPLAN.md, in November and December 2026. The VisionClaw chat has been tested with plain Python, the real wxPython, a scripted model and the real model Qwen4 35B A3B, but which of its parts work inside NVDA has not been confirmed yet. The part of the test plan run inside NVDA found faults, and they were fixed. The last fixes, for choosing a page of NVDA's settings, for choosing an item in a combo box and for naming a program that Windows hides behind its own frame, were not run inside NVDA again. Most of the test plan has not been run inside NVDA yet. Working a task out step by step has been tested on programs made up by the tests, with a scripted model and with two real models, Qwen3.5 9B and Qwen4 35B A3B. It has not been run inside NVDA or in a real program.

The work with Goose has been tested with stand-ins and with the real Goose 1.64.0 outside NVDA, the hints and notes too. Setting Goose up, starting a project, and having a program written, changed and put back have also run inside NVDA. What VisionClaw does in Goose's own window has not. With version 1.32.0, these have run inside NVDA: attaching files to a request, taking an attached program apart, getting a tool from GitHub and removing it, and searching the add-on store. An add-on from the store was downloaded and handed to NVDA's installer, but not installed. A program that needs a library did not work: Goose's model wrote it into a folder it had made up. That was corrected in version 1.33.0. With 1.33.0 the program was written, tested and built inside NVDA after a no to the library. Asked a second time, VisionClaw did not ask about the library. With 1.33.1 both worked inside NVDA: VisionClaw asked before Goose began, installed the library holidays after a yes, and the program was written, tested, built and opened. No script was tried in JAWS, SandFly or SReader. Getting a newer Goose found nothing newer, so none was downloaded. The sounds for a game played by ear were tried only at volume 0, and no real model has written such a game with them. The tests of programs were tried outside NVDA on twelve small real programs, with examples written by hand. Inside NVDA they ran with version 1.33.0 and the real model Qwen4 35B A3B on two programs. They missed a mistake in one, and sent Goose back twice for nothing in the other, because they did not read a result with several lines. With 1.33.1 the one program tested so far inside NVDA was read rightly, and Goose was not sent back for nothing. Removing libraries as in version 1.34.0 was tested with stand-ins, and with the real pip in a Python of the test's own. It has not run inside NVDA, and no real model has chosen from the list yet.

Some features may therefore not work as described. Report problems at [the issues page](https://github.com/joshknnd1982/visionclaw/issues). The file [docs/STATUS.md](https://github.com/joshknnd1982/visionclaw/blob/main/docs/STATUS.md) says exactly what was tested and how.

### VisionMate and SmallClaw

VisionClaw is a fork of [VisionMate](https://github.com/athee06/VisionMate) by Athiban Vijay. It keeps what VisionMate does: image descriptions, the overlay for windows NVDA cannot read, photo descriptions in chat apps, and names for unlabelled buttons. To run both add-ons at once, see Using VisionClaw together with VisionMate.

[SmallClaw](https://github.com/XposeMarket/SmallClaw) by XposeMarket is a Node.js program for the Ollama model server. An NVDA add-on runs inside NVDA's own Python, so SmallClaw cannot be put inside one. VisionClaw has a Python agent core that follows SmallClaw's design: small steps, a second model that advises and checks, handling of loops and failures, knowledge chosen by keywords, and lessons kept between sessions. No SmallClaw code is included. The credits are in the last chapter.

<!-- news: written by tools/write_help.py from manifest.ini; do not change it by hand -->
This README is for VisionClaw 1.35.0.

## What is new in 1.35.0

- Ask what is using the room on your drive: "what is taking up so much space on my computer?" or "why is my drive so full?" VisionClaw measures the drive on your computer and says how much is free, the big parts, what is safe to delete, and the largest folders that are yours to decide about, with what can be done about each. Nothing is changed.
- Free room with "clean up my drive" or "delete the temporary files". VisionClaw asks first, naming each place and its size. It deletes only temporary files and saved downloads that are older than 2 days, never your documents, pictures, music or programs.
- One request does both: "scan my drive, tell me what is taking the space and clean it up."
- Goose, working through VisionClaw, can measure the drive too, and your Goose fork has a skill for it in its next build.
- When VisionClaw installs PyInstaller to make a finished .exe, it is on the list of what it installed, so "remove everything you installed" takes it away too.

## What was new in 1.34.0

- Remove what VisionClaw installed with one request, in your own words: "remove the libraries", "get rid of the holidays library", "uninstall what you installed for my weather program", or "remove everything you installed". VisionClaw asks once. The question names everything that goes, with what came along, says which of your programs use it, and says what stays because something else needs it.
- After VisionClaw told you what it installed, "remove them" is enough. Where your words leave open what you mean, your own model chooses from the list of what is really installed, and you hear the names before anything is removed.
- "Can I delete the libraries, and how?" is answered with the words for it.
- A program whose library you removed still runs: say "run my holidays program". VisionClaw starts the finished .exe, which has the library inside. Where there is none, it asks whether to install the library again.
- Fixed: in a program with a window, a result longer than about 500 characters was heard only as the number of its characters. NVDA now reads its first line, and the arrow keys read the rest. In a program you already have, say "make my holidays program accessible", with the name of your project.
- Fixed: one line that makes a result heard is now written by VisionClaw itself, so that Goose's model is not asked again for it. That saves about half a minute.
- "Run it" right after a program was written starts it without asking your model what you mean.

How to use each of these is explained in its own part of this README, further down.
<!-- /news -->

## System requirements

- Windows 10 or 11, 64-bit.
- NVDA 2024.1 or later.
- 4 GB of free disk space for the two suggested models. Larger models need more.
- 8 GB of RAM or more. 16 GB is comfortable with both models loaded.
- A graphics chip that supports Vulkan is recommended. Without one, VisionClaw uses the processor.

VisionClaw also works in Linda, the screen reader of Sona Linux. The page [VisionClaw in Linda](https://github.com/joshknnd1982/visionclaw/blob/main/docs/linda.md) says how to install it there and what is different.

### What to expect

A graphics chip with Vulkan makes the models much faster. On the processor alone, VisionClaw is several times slower.

These are small models. They are right most of the time on simple requests and less often on complicated ones. Double-check anything important.

## Installing and starting VisionClaw

### Installing VisionClaw

1. Download [VisionClaw.nvda-addon](https://github.com/joshknnd1982/visionclaw/releases/latest/download/VisionClaw.nvda-addon). This link always gives the newest version. To choose a version, use the [releases page](https://github.com/joshknnd1982/visionclaw/releases).
2. Open the file and confirm the installation.
3. Restart NVDA.

### First start and the models window

When no vision model is on the computer yet, the models window opens a few seconds after NVDA starts. This is where you choose your models.

1. Choose a vision model and a coder model. The suggested ones are marked. Every model is offered, whatever your computer is.
2. Press Enter to download them. While they download, press Space to hear the progress.

A large file is downloaded over four connections at once, a piece at a time, which is usually much faster than one; a server that does not give pieces is downloaded over one connection. An interrupted download continues from where it stopped. The models come from Hugging Face. Each file is checked against its SHA-256 after the download.

You can open the models window again and change your choice at any time. Press NVDA+Alt+M, or use the settings buttons "See, remove or swap models" and "Choose or download models". See the Models chapter for the models themselves.

### Using VisionClaw together with VisionMate

VisionClaw and VisionMate can both stay enabled. They are two add-ons with different names, visionClaw and visionMate. VisionClaw keeps its own settings and does not read or change VisionMate's settings.

VisionClaw has the commands that VisionMate has, and it gives them the same keys: NVDA+Alt+A, NVDA+Alt+W, NVDA+Alt+F, NVDA+Alt+D, NVDA+Alt+O, NVDA+Alt+G and the other commands the two add-ons have in common. When two add-ons use the same key, they compete for it. NVDA runs the command of only one of them, and which one is not fixed. You cannot tell which add-on answers.

To avoid this, give the commands of one add-on different keys. You do this in NVDA's own Input gestures dialog.

1. Open the NVDA menu, choose Preferences, and choose Input gestures.
2. Find the category of the add-on whose keys you want to change. VisionClaw's category is called VisionClaw. For VisionMate, find the category of that add-on. You can type words from a command's name into the Filter by edit box.
3. Choose a command. Its keys are listed below it.
4. To take away a key, select the key and press Remove.
5. To give the command another key, select the command, press Add, and press the new key. If NVDA asks how the key applies, choose for all keyboard layouts or for one layout.
6. Repeat steps 3 to 5 for every command that shares a key with the other add-on.
7. Press OK.
8. Press the keys to check that each command now answers on its own key.

VisionClaw can also use VisionMate's vision data. If VisionMate has already downloaded it on this computer, VisionClaw offers it as a vision model, "Qwen3-VL 2B (already on this computer, from VisionMate)". The files are in the folder `visionMate\data` of NVDA's configuration folder, `%APPDATA%\nvda\visionMate\data` in an installed NVDA. VisionClaw uses them where they are and copies nothing. In the list of models you can remove, the same data appears as "Qwen3-VL 2B, VisionMate's vision data". If you remove it there, VisionClaw asks first, and then deletes those files from VisionMate's folder. VisionMate no longer has them.

### Updating VisionClaw

VisionClaw can look on its own page on GitHub for a newer version of itself and get it for you.

#### Looking for a newer version when you ask

Press NVDA+Alt+U, press the button "Look for a newer version now" in the settings, or say "check for a new version of VisionClaw".

If a newer version exists, a window opens with the focus in a read-only edit box. The box holds the version, its size and what is new, one point to a line. Read it with the arrow keys, as often as you like. You can copy from it. Tab reaches two buttons: Download and install, and Not now. Escape means not now. If there is no newer version, you are told that you have the newest.

#### Looking for a newer version by itself

In the settings, the choice "Look for a newer version of VisionClaw" can be set to "When NVDA starts, at most once a day, and tell me". Then, a little after NVDA has started, you hear one sentence if a newer version exists, for example "VisionClaw 0.10.0 is available. Press NVDA+Alt+U to get it." No window opens and nothing is downloaded until you ask. The choice starts on "Only when I ask".

#### Getting the new version

After your yes, VisionClaw downloads the add-on file of that release and checks it against the size and SHA-256 that GitHub reports. Then it hands the file to NVDA, which asks its own question about installing it and restarts. Nothing is installed without that question.

The SHA-256 comes from GitHub, like the file itself. It shows that the file arrived whole. It does not show who made the file. VisionClaw takes only files of the releases of joshknnd1982/visionclaw on github.com, and passes over a release whose file has no size or SHA-256. Nothing about you or your computer is sent. GitHub sees your internet address, as any website does.

### The engine that runs the models

VisionClaw runs its models with the server of llama.cpp, under the MIT licence. It uses the Vulkan build for Windows with every DLL that comes with it. For video it uses FFmpeg's programs, which llama.cpp does not include.

#### Asking about the engine

| What you want | What to say |
|---|---|
| To hear which engine you have: its build, version, source, folder and size | "which engine do you use", "which version of llama.cpp do you have" or "is ffmpeg installed" |
| To look for a newer build | "update the engine", "is the engine up to date" or "update the engine and ffmpeg" |
| To go back to the older engine | "switch back to the older engine" or "undo that" |
| To delete engines that are not in use | "remove the old engines" |
| To find the engine's fastest settings for your computer | "tune the engine" |
| To use the engine's usual settings again | "use the engine's usual settings" |
| To get FFmpeg for video | "get FFmpeg for video" |
| To delete FFmpeg | "remove FFmpeg" |

The box "The engine that runs the models" in the settings says the same as the first answer. When you ask which models VisionClaw uses, the answer names the engine too.

#### Getting a newer build

Use the words above, or press the button "Look for a newer engine now" in the settings. Asked in words, VisionClaw first asks whether it may go online. It reads llama.cpp's list of releases from github.com/ggml-org/llama.cpp, and nothing about you is sent. If a newer build exists, you hear which build it is, how many builds newer, when it was published and how big it is. You are asked whether to download and test it.

After your yes, VisionClaw downloads the build and checks it against the size and SHA-256 that GitHub gives. This shows that the file arrived whole, not who made it. Then VisionClaw tests the build with your own models before it uses it:

- The engine must say its build.
- Its help must name every option VisionClaw starts it with.
- It must see the graphics chips your engine sees.
- It must answer one small question.
- The model that sees must describe a small picture.

The test takes a minute or two. NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it. If anything fails, the engine you have stays in use, you are told why, and that build is not offered again.

#### Older engines

When the new engine has passed the test and is in use, VisionClaw deletes the older engines: the ones it downloaded, and the one that came with VisionClaw, about 86 MB. The question before the download names every engine that goes, and afterwards you hear how much room it made free. A file that was still in use is deleted the next time NVDA starts. Where no model is downloaded yet to test the new engine with, the engine that came with VisionClaw stays, and the question says so.

Downloaded engines are in the folder engine of VisionClaw's data folder, and they go with a portable copy. The engine that came with VisionClaw is in the folder engine of the add-on itself. VisionClaw removes nothing else, and it never touches NVDA, its folders or Windows' PATH.

With the old engines gone, there is none to go back to. If the engine stops working, say "update the engine", or install VisionClaw again. VisionClaw says this when it cannot start a model. A VisionClaw update brings the engine that came with it again. Then "switch back to the older engine" or "undo that" goes back to it, and "update the engine" goes forward again.

When a model starts on none of the graphics choices, the message names the engine in use. Where an older engine is still on this computer, it also says the words that go back to it, in case the model started with that one before. VisionClaw changes neither the engine nor your model by itself.

To delete every engine that is not in use, say "remove the old engines". VisionClaw asks first, and the question says when no older engine would be left.

#### FFmpeg for video

Say "get FFmpeg for video". VisionClaw asks first. The question names the size, the source (FFmpeg-Builds on GitHub) and the licence (the GNU Lesser General Public License, version 3). After your yes, VisionClaw downloads the LGPL shared build of FFmpeg's newest release branch. It keeps only ffmpeg.exe, ffprobe.exe, their DLLs and the licence beside the engine, checks that both programs start, and tells the engine where they are. The chat also uses it to read a recording that is not a WAVE file, as described in "Recordings in the chat". Nothing else on your computer uses FFmpeg.

Once FFmpeg is here, "update the engine" looks for a newer FFmpeg too, and the older build goes once the new one works. Say "remove FFmpeg" to take it away.

#### Looking for a newer engine by itself

In the settings, the choice "Look for a newer engine, llama.cpp" can be set to "When NVDA starts, at most once a day, and tell me". Then you hear one sentence when a newer build exists, and nothing is downloaded until you ask. The choice starts on "Only when I ask, with the button below or in words". llama.cpp publishes a new build several times a day, so a newer one is nearly always there. The engine you have keeps working until you update.

When a newer engine knows newer kinds of model, the button "Look for newer models" in the models window can offer them without a newer VisionClaw.

#### Tuning the engine for your computer

Computers differ, and so do the settings with which the engine is fastest. VisionClaw finds them by trying them with your own model on your own computer. It uses no figures from another computer. A new build of the engine, another model, another graphics card or processor, or a portable copy on another computer is tuned anew.

VisionClaw tunes the engine:

- after "update the engine" brought a newer build. The question before the download says so.
- by itself while you are away from the keyboard for three minutes or more, when your engine or your model was not tuned yet. It waits while the computer runs on its battery, while NVDA reads on, and while a program has the whole screen.
- when you say "tune the engine".

It works in the background and takes 5 to 15 minutes. NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it. When you ask VisionClaw for something, or come back to the keyboard, the tuning gives way, and it goes on later from what it has measured. When another program uses much of the processor, the tuning waits up to 3 minutes for it. When it is done, you hear one sentence with what came of it.

The usual settings are timed again at the end. If they are then not as fast as before, the computer was busy with something else, and the figures cannot be compared. VisionClaw keeps nothing of them and tries again later.

VisionClaw starts your model several times, each time with another setting, has it read a long and a short page and write a little, and measures the time. It tries how much of a request is read in one go, how many of the processor's cores work, and how much the graphics card helps. It always leaves part of the processor to NVDA and your other programs. A setting is kept only when it is clearly faster, twice, and the model still answers the same. Often the usual settings are the fastest; then they stay. Goose works with the settings that were found too. If your model later does not start with them, VisionClaw uses the usual ones again.

"Which engine do you use" also says what the engine was tuned to. Say "use the engine's usual settings" to go back. The choice "Tune the engine for this computer" in the settings can be set to "Only when I ask, in words".

### The Janas-LLM engine

Janas-LLM is a second engine, beside llama.cpp. It keeps the parts of a mixture of experts that are used most in memory and reads the others from the drive. It is written by Maurizio Cammalleri, under the GNU General Public License, version 3 or later, and VisionClaw does not include it. llama.cpp runs your models unless you choose otherwise.

It can help on a computer with about 16 GB of memory, a fast drive and no graphics card of its own. On a computer with a graphics card, llama.cpp is usually much faster. It needs Windows 10, version 1903, or later, on an x64 or ARM processor. It runs mixtures of experts only, such as Qwen4 35B A3B; every other model stays in llama.cpp.

| What you want | What to say |
|---|---|
| To hear whether it is here and in use | "is the Janas engine here" |
| To download it, or a newer release of it | "get the Janas engine" or "update Janas" |
| To run your model in it | "switch to Janas" |
| To run your models in llama.cpp again | "use llama.cpp again" |
| To have it measure how your model runs fastest here | "calibrate Janas" |
| To delete it | "remove Janas" |

#### Getting it

VisionClaw asks before it goes online, and asks again before the download. The second question names the release, the size (about 75 MB on x64 and 46 MB on ARM), the source (github.com/prabanta-dev/janas) and the licence. The file is checked against the SHA-256 that GitHub gives and the one the release itself gives. This shows that the file arrived whole, not who made it.

Then VisionClaw tests it: its version, its options, its own check of your graphics chip, and an answer from a model that is on your computer. It times a long request in both engines and says both times. A release that fails is deleted and not offered again. When a newer release has passed, the older one is deleted.

#### Using it

"switch to Janas" asks first. The setting "Engine the models run in" is the same choice. Janas-LLM reads no pictures, so a question about a picture goes to another model on your computer, in llama.cpp. The setting "Model for pictures while the vision model reads text only" says which one. "undo that" goes back to the engine before.

The engine runs only while VisionClaw uses it, only on this computer, and below normal priority. VisionClaw starts it with its web search and its store of conversations turned off.

#### Calibrating it

"calibrate Janas" takes about 5 to 15 minutes, and VisionClaw's models answer nothing meanwhile. VisionClaw asks first. NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it. Afterwards you hear how long the first word of a long request took before and takes now. Without a calibration the model works as it is.

When your model runs in Janas-LLM, [tuning the engine](#tuning-the-engine-for-your-computer) does this too, in the background: after an update of Janas-LLM, and by itself while you are away. What was measured is then kept only when a long request is answered sooner with it.

The first long answer after your model starts in Janas-LLM comes much more slowly than the ones after it, because the engine reads each part of the model from the drive when it first needs it.

### The best fit for this computer

Say "set up Qwen 4 for this computer", or press the button Find the best fit for this computer in the models window. VisionClaw reads your processor, memory, graphics chip, the kind and speed of your drive and your version of Windows. Reading the speed of the drive takes up to two seconds. Nothing is sent anywhere.

A window opens with three parts:

- What VisionClaw found: a read-only box. Its first line is the suggestion and the reason for it.
- Choices, the suggested one first: every build of Qwen4 35B A3B with each engine that can run it. Each line says about how fast it would write here, how long the first word of a long request would take, and how much there is to download. Where Qwen 4 is too large for the computer, a smaller Qwen model is suggested and stands first.
- Download and use the chosen one: asks first, and names every download, its size, its source and its licence. After your yes, VisionClaw downloads what is missing, tests it, and uses it for planning, answering and writing. NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it. A stopped download goes on from there the next time.

Closing the window does not stop the work. Your earlier models stay on the disk.

Two builds in the list, 14.7 GB and 19.1 GB, were quantized with the LookAtMyQuant tool. They come from the maker of Janas-LLM on Hugging Face, under the Apache 2.0 licence, run in Janas-LLM only and read text only. How good their answers are was not measured with VisionClaw, so they are never suggested.

VisionClaw has downloaded, tested, used and removed the Janas-LLM engine on one computer, outside NVDA. The set-up has been tested with stand-ins only.

### Taking VisionClaw along: a portable copy

You can make a copy of VisionClaw with everything in it, for a flash drive or another computer. In the settings, press "Make a portable copy of VisionClaw with everything in it, for a flash drive or another computer" (Alt+X). The window says what goes in, part by part with its size. It offers two ways:

- One file that installs VisionClaw with everything on any computer, named `VisionClaw-<version>-portable.nvda-addon`. Put it on a flash drive or send it, and open it on the other computer while NVDA is running. NVDA asks before it installs it. Where VisionClaw is there already, what that computer has is kept and the rest is added.
- VisionClaw with everything, copied straight into a portable NVDA, as on a flash drive. Choose the folder of a portable NVDA, or the drive it is on. VisionClaw then starts with that NVDA. Copying again finishes a copy that was stopped and skips what is already there.

Nothing is left out of the data folder, whatever its size. Your VisionClaw settings come along too. A VisionClaw that has no models chosen yet takes them over, and one that was used already keeps its own.

To make a portable NVDA itself, the window has a button that opens NVDA's own window: NVDA menu, Tools, Create portable copy. Check Copy current user configuration there, and VisionClaw comes along with everything.

Writing many gigabytes to a flash drive takes a while. A progress bar shows how far it is, and Cancel stops it. A drive formatted as FAT32 cannot hold a file of 4 GB or more, and VisionClaw says so before it starts. exFAT and NTFS can hold such files.

The copy holds the lessons and guides that VisionClaw downloaded for your own reading. Their owners keep their copyright, so give a copy to someone else only where they allow it.

### Where VisionClaw keeps its files

VisionClaw keeps everything in the folder `data` inside its own add-on folder. In an installed NVDA this is `%APPDATA%\nvda\addons\visionClaw\data`. The folder holds the models, the guides, the training material, notes, memories, skills, your library, the chats you saved, your projects, the logs, and whatever else you have VisionClaw download or keep. Its size is whatever you have put there.

- When VisionClaw is updated, this folder moves into the newer version by itself.
- When VisionClaw is removed, the folder is kept in `%APPDATA%\nvda\visionClaw`, and a later install takes it in again.
- A VisionClaw older than 1.4.0 kept its data in `%APPDATA%\nvda\visionClaw`. A newer version moves it in the first time it starts.

## The keys of VisionClaw

### Commands with keys

| Name | Key | Description |
|---|---|---|
| Ask VisionClaw | NVDA+Alt+C | Opens the Ask VisionClaw window, where you type a request. |
| Ask by voice | NVDA+Alt+V | Opens the same window and listens to a request you speak. What was heard is put into the box and read to you. Enter sends it. In the VisionClaw chat, it listens to a message for the chat instead. |
| VisionClaw chat | NVDA+Alt+Q | Opens the VisionClaw chat, where you talk with the model you choose about anything. Nothing of a chat is written to VisionClaw's log. See Chatting with VisionClaw. |
| Progress | NVDA+Alt+P | Says how far VisionClaw is with a request, a description, an answer about a picture, the words you spoke or the overlay's icons. With nothing running, it also says again what VisionClaw said by itself in the last ten minutes, such as an error in NVDA's log. |
| Stop | NVDA+Alt+X | Stops the current request, or a description or answer about a picture that is still on its way. |
| Models | NVDA+Alt+M | Opens the window that shows the models on this computer, to see, remove or swap them. With no model on the computer, it opens the window for choosing models. |
| Skills | NVDA+Alt+I | Opens the skills window: read, make, change, turn off, delete or import skills, and open the skills folder. |
| Look for a newer version | NVDA+Alt+U | Looks for a newer version of VisionClaw, and gets it if you want it. |
| Pointer mode | NVDA+Alt+K | Turns pointer mode on or off: the arrow keys move the mouse pointer in the current window, Enter clicks, A right-clicks, and G holds and lets go for dragging. |
| Controller mode | NVDA+Alt+J | Turns controller mode on or off: a connected game controller works the mouse pointer in the current window with its sticks, buttons and triggers. |
| Take help | NVDA+Alt+Y | Takes the help VisionClaw offers where a window, dialog or control tells NVDA little. With nothing offered, it looks where you are and helps at once. Press twice for no more offers in that program. Press once there to have them back. |
| Describe the current element | NVDA+Alt+A | Describes the current element. |
| Describe the current window | NVDA+Alt+W | Describes the current window. |
| Describe the whole screen | NVDA+Alt+F | Describes the whole screen. |
| Describe the clipboard image | NVDA+Alt+D | Describes the image, or copied image file, on the clipboard. |
| Overlay | NVDA+Alt+O | Opens or closes the overlay for the current window: the window as a list of its texts and icons. Enter clicks an item in the real window. Escape closes the overlay. |
| Automatic descriptions | NVDA+Alt+G | Turns automatic descriptions of images without a label, and of photos, on or off. |
| Object names | NVDA+Alt+B | Turns object names on or off. When on, every object that is truly unlabelled is named by the local model wherever you move, in browse mode too, and the name is saved. |
| Name an object with the model | NVDA+Shift+Alt+B | Asks the local model to name the object where you are, in browse mode the control or picture at the cursor. It works also where object names left the object alone. The name is said and saved. |
| Name an object yourself | NVDA+Alt+N | Gives your own name to the object where you are, or to an overlay item. Press twice to open the window of saved object names. |

Press a describe command once for a quick spoken description. Press it twice for a detailed description in a window, where you can ask questions about what is described. Every question is answered there. What the picture does not show, the model says is not shown. Press Control to stop speaking.

### Commands without a key

Three commands have no key until you give them one.

| Name | Description |
|---|---|
| Customise VisionClaw's own voice | After a question, opens NVDA's Speech settings for VisionClaw's own voice. The synthesizer, voice, rate, pitch and volume you choose there are used only for what VisionClaw says. |
| What VisionClaw remembers | Shows what VisionClaw remembers, to forget some or all of it. |
| Add the file you are on to the VisionClaw chat | In File Explorer or on the desktop, attaches the file you are on to the VisionClaw chat and opens the chat. See Documents in the chat. |

### Changing a key

You can change the key of any command, or give a key to a command that has none, in NVDA's Input gestures dialog.

1. Open the NVDA menu, choose Preferences, and choose Input gestures.
2. Find the category VisionClaw and choose a command.
3. To take away its key, select the key and press Remove.
4. To give the command a key, press Add and press the new key.
5. Press OK.

### The settings panel

The settings of VisionClaw are in NVDA's Settings dialog. Open the NVDA menu, choose Preferences, choose Settings, and choose the category VisionClaw. See the Settings chapter.

## Settings

Open the NVDA menu, choose Preferences, choose Settings, and choose the category VisionClaw. Change what you want and press OK or Apply. The tables follow the order of the panel, and buttons are listed where they appear. For a setting that is on or off, the description says which it is at first.

### Models and thinking

| Setting | Choices | What it does |
|---|---|---|
| Run the models on (graphics) | Automatic: dedicated graphics card, then Vulkan, then the processor; Dedicated graphics card; Vulkan: any graphics chip, leaves a dedicated card free; Processor only | Chooses where the models run. Under the choice, the panel lists the graphics chips VisionClaw found. |
| When both models do not fit on one graphics chip, run the second one on another chip or the processor, instead of the two taking turns | On or off | On at first. When on, the second model runs on another chip or the processor, and both stay loaded. When off, the two models take turns. |
| How much the models think before acting | Automatic: decided for each request; Off: fastest; Low; Medium; High: slowest, most careful | Automatic at first. |
| Gemma 4's own thinking | As the setting above says: Gemma 4 thinks for itself only at Medium or High; Off: Gemma 4 never thinks for itself and answers at once, fastest; On, short: Gemma 4 thinks briefly before every answer and every piece of code; On, long: Gemma 4 thinks at length before every answer and every piece of code, slowest | The first choice at first. Applies to every Gemma 4 model; see Gemma 4's own thinking. |
| Ask the models one small question at a time | Automatic: only for the very small models; Always: slower, for any model that makes mistakes; Never | Automatic does this for the two very small models only. |
| Which model does each job | The models I chose in the models window, and VisionClaw only suggests; VisionClaw picks from the models on this computer for each request, without asking | The first choice at first. With the second, VisionClaw picks the models before every request. |

### Memory and learning

| Setting | Choices | What it does |
|---|---|---|
| Remember things | When I ask, and when I say something lasting about myself or how I like things; Only when I ask it to remember; Never | Chooses when VisionClaw keeps something you said as a memory. The first choice at first. |
| What VisionClaw remembers, to forget some or all | Button | Opens the memories window. |
| How much VisionClaw learns by itself | Nothing: only what I ask it to remember; Ask me first, each time, before it keeps a memory, an instruction or a skill; By itself, and tell me in one sentence after the answer; By itself and quietly, and I ask what it learned when I want to hear it | Chooses how much VisionClaw writes down without being asked. The third choice at first. |
| What VisionClaw learned by itself, to read or delete | Button | Opens the folder `learned`: INBOX.md, the learned instructions in prompts.md, the learned spellings in spellings.md, and never.md. |
| Let the models keep scratchpads: write down what they find while they work, learn from it in each program and website, and keep the last descriptions | On or off | On at first. A task scratchpad that you start is kept whichever way this is set. |

### PowerShell, helpers and tools

| Setting | Choices | What it does |
|---|---|---|
| PowerShell: before a script runs, VisionClaw says what it does and asks | Before every script, also one that only looks; Only before a script that changes something, and one proven to only look runs without a question | Chooses when VisionClaw asks before it runs a script. The first choice at first. |
| Most tries when a script VisionClaw wrote does not work | 3, 6 or 10 | 6 at first. |
| Longest a script may run, in seconds, before VisionClaw ends it | 30, 60, 120 or 300 | 60 at first. |
| Let VisionClaw write small native helpers as a last resort, after asking each time | On or off | On at first. When off, VisionClaw never writes or builds a new helper. The five helpers that come with it still work when you ask for one. |
| End a question to a model that has sent nothing for three minutes while VisionClaw works with PowerShell | On or off | On at first. The request itself goes on. |
| Before a request of several steps, say the steps and ask | When there are four steps or more, and fewer are only said; Also for a shorter one that changes something; Never ask about the steps, only say them | The steps are always said first. Each step that changes something still asks for itself. The first choice at first. |
| When no ready-made job fits a request and VisionClaw works it out step by step, ask | Once for the task, then it goes on and says each step; Only before what cannot be taken back, each step is said; Before every step; Do not work it out step by step, plan it ahead instead | How much is asked while a task is worked out step by step. What may not be possible to take back is always asked about. The first choice at first. |
| Goose, which writes programs, runs its commands in | PowerShell, VisionClaw can say what most commands do; Git Bash, VisionClaw reads each command to you word for word and asks; The Windows command prompt, cmd, VisionClaw reads each command to you word for word and asks | The command shell Goose works with. The first choice at first. |
| While Goose works on a task, ask | Once for the task, and before each command, changes of files are said; Before every change of a file, and before each command; Only before what cannot be put back, Goose writes and runs its commands by itself | How many questions you get while Goose works. See "Let Goose run without asking". The first choice at first. |
| Hand coding projects to Goose | Ask me, where I do not name Goose; Always, the task itself is still asked about; Only when I name Goose | What happens to a request such as "write me a small dice game" once Goose is set up. The first choice at first. |
| Read Goose's answers in its own window as they come | On or off | On at first. Goose's questions for your permission are said with both. |
| Test every program and every change before I get it | On or off | On at first. VisionClaw tries each program Goose writes or changes where nobody sees it, and Goose corrects what is not right. See "Every program is tested". |
| Set up Goose for coding | Button | The same as saying "set up Goose". VisionClaw asks before anything is installed. |
| Look for a newer Goose now | Button | The same as saying "update Goose". VisionClaw asks where to look, and asks again before anything is downloaded. See Getting a newer Goose. |
| How much room the tools VisionClaw downloads may take, in megabytes | 250, 500 or 1000 | 500 at first. |
| Tools VisionClaw downloaded | Button | Opens a window, read line by line, that says what VisionClaw installed, what was here already, how much room it takes and the words that remove it. Below are the list "Tools VisionClaw installed" and the button "Remove the chosen tool". The button always asks first, then winget uninstalls the tool. Only what VisionClaw installed is listed. Nothing is downloaded from this window. |

### Downloads, library, web search and voice

| Setting | Choices | What it does |
|---|---|---|
| What VisionClaw can download for you | Button | Opens an overview of what VisionClaw can download when you ask, and whether it is on the computer already. |
| Open your library of documents | Button | Opens the folder of documents that VisionClaw looks things up in. |
| Search the web with | DuckDuckGo, Google or Bing | DuckDuckGo at first. |
| Search the internet in the chat | When the chat thinks it needs to; Only when I say to search; Never | When the VisionClaw chat searches the internet in your own browser. The first choice at first: it searches for a question about something that changes, and when you ask. See "Searching the internet in the chat". |
| Game controller | Tell me when one is connected, and listen for its View and Menu buttons held together; Listen for its buttons, but say nothing when one is connected; Do not look for a game controller | NVDA+Alt+J turns controller mode on and off. The first choice at first. |
| Speech model for asking by voice | The small one, about 1 GB, or a larger one | NVDA+Alt+V listens. The model is downloaded when you first use it, after a question. |

### Answers, speech and how VisionClaw works

| Setting | Choices | What it does |
|---|---|---|
| When an add-on VisionClaw wrote fails, have the models debug and correct it by themselves | On or off | On at first. |
| Ask me before VisionClaw changes a setting, clicks, presses keys or types | On or off | On at first. Turn it off to stop these questions. VisionClaw always asks about anything that could take speech or braille away, whatever this says. |
| Say each step while VisionClaw works on a request | On or off | On at first. |
| Speak answers and descriptions a sentence at a time while the model writes them | On or off | On at first. Turn it off if speech stutters on a slow computer. Each answer and description is then spoken whole when the model has finished. |
| Read NVDA's log while VisionClaw works: errors, drivers that fell back and freezes, never what you typed or what was spoken | On or off | On at first. VisionClaw reads only the errors, warnings and information that NVDA logs. |
| Say when NVDA logs an error | On or off | Off at first. When on, VisionClaw says one sentence when NVDA logs an error. |
| Status updates while VisionClaw takes long, as with a large model or high thinking (NVDA+Alt+P says one at any time) | After 10 seconds of quiet, and every 10 seconds while it lasts; After 15 seconds of quiet, and every 15 seconds while it lasts; After 30 seconds of quiet, and every 30 seconds while it lasts; After a minute of quiet, and every minute while it lasts; Never: I press NVDA+Alt+P when I want to know | Chooses when VisionClaw says by itself how far a long request, description or answer is. 15 seconds is suggested, and chosen at first. |
| When you move to another window of a program VisionClaw is making accessible | Learn it and tell me in one sentence; Learn it quietly; Only when I ask | The first choice at first. |
| How VisionClaw learns a window, when you name neither a quick nor a deep look | Ask me each time; A quick look, from the window's picture alone; A deep look: NVDA is asked about every control, and the picture is used for the rest | The deep look at first. |
| Offer help when a window, dialog or control tells NVDA little (NVDA+Alt+Y takes it) | On or off | On at first. VisionClaw offers help in one sentence and does nothing unless you press NVDA+Alt+Y. |
| Speak with VisionClaw's own voice, once you have set one | On or off | On at first. To set the voice, close the settings and say "customise your voice". |

### Models, updates, engine and log

| Setting | Choices | What it does |
|---|---|---|
| Models on this computer | Read-only text | The models, their sizes and what each is in use for. |
| Look for a newer version of VisionClaw | Only when I ask, with NVDA+Alt+U or the button below; When NVDA starts, at most once a day, and tell me | The first choice at first. |
| Look for a newer version now | Button | Looks for a newer version now. |
| The engine that runs the models | Read-only text | Which build of llama.cpp runs the models, where it is, and FFmpeg for video. |
| Look for a newer engine, llama.cpp | Only when I ask, with the button below or in words; When NVDA starts, at most once a day, and tell me | The first choice at first. |
| Look for a newer engine now | Button | Looks for a newer engine now. |
| Tune the engine for this computer | By itself, after an update and while I am away from the keyboard; Only when I ask, in words | The first choice at first. See [Tuning the engine for your computer](#tuning-the-engine-for-your-computer). |
| Engine the models run in | llama.cpp: every model, pictures too; Janas-LLM: a mixture of experts on a computer with little memory, text only | llama.cpp at first. Janas-LLM can be chosen once it is on this computer; see The Janas-LLM engine. |
| Model for pictures while the vision model reads text only | The one VisionClaw suggests; each model on this computer that sees pictures | Used while your model runs in Janas-LLM, or while the model you chose as vision model reads text only, as Qwen3 14B does. |
| VisionClaw's own log, for finding out why something went wrong (debug log) | Detailed: every request, step, question to a model, answer and error; Brief: requests, steps, results and errors; Off | Detailed at first. |
| Open VisionClaw's log | Button | Opens VisionClaw's own log. |
| Skills: read, make, change, turn off or delete them | Button | Opens the skills window. |
| Open the skills folder | Button | Opens the folder where your own skills are kept. |
| How VisionClaw answers, and your own instructions | Button | Opens the window where you read and change how VisionClaw answers, and write instructions of your own. |
| See, remove or swap models | Button | Opens the window that shows the models on this computer. |
| Choose or download models | Button | Opens the window for choosing and downloading models. |
| Make a portable copy of VisionClaw with everything in it, for a flash drive or another computer | Button | See Taking VisionClaw along: a portable copy. |

### Descriptions and object names

| Setting | Choices | What it does |
|---|---|---|
| Automatically describe images without a label, photos in chats and photos in image viewers (NVDA+Alt+G) | On or off | Off at first. |
| Describe images further down the page in the background, so they are ready sooner | On or off | On at first. |
| Object names: name every object without a name or with a vague one, wherever you move (NVDA+Alt+B) | On or off | Off at first. The local model names every object that is truly unlabelled, and the names are saved. |
| Saved object names: change, forget or share them | Button | Opens the window of saved object names. |
| Use Windows OCR to read screen text exactly | On or off | On at first. |
| Keep the overlay up to date as the window changes | On or off | On at first. |
| Get ready when NVDA starts (fastest first description, uses memory) | On or off | On at first. |
| Answer in NVDA's language | On or off | On at first. |
| Play a soft tick while waiting for a description | On or off | On at first. |
| Opening the VisionClaw chat on a document in File Explorer or on the desktop attaches it | On or off | On at first. See Documents in the chat. |
| After a file is attached to the VisionClaw chat, say what you can ask about it | On or off | On at first. See What you can ask about a file. |

## Asking VisionClaw

You ask VisionClaw for something in plain words, by typing or by speaking. VisionClaw works out what you mean, does it one step at a time and tells you what happened. You do not need to know NVDA: VisionClaw finds the right NVDA setting or command from your description.

### The Ask VisionClaw window

To ask for something:

1. Press NVDA+Alt+C. The Ask VisionClaw window opens with the focus in the box "What do you want VisionClaw to do?".
2. Type your request.
3. Press Enter.

Enter sends the request and closes the window, so the focus goes back to the program your request is about. Escape closes the window without sending.

VisionClaw needs a model that sees and a model that writes code. One model can do both. If one is missing, VisionClaw says so and opens the models window. See Models.

VisionClaw works on one request at a time. If you send another while one runs, VisionClaw says so. Press NVDA+Alt+X to stop the first one.

| Control | Description |
|---|---|
| What do you want VisionClaw to do? | An edit box for your request. |
| Reasoning | How much the models think before they answer: Automatic, Off, Low, Medium or High. Off is fastest and High is slowest and most careful. The choice is kept. |
| Last task | A read-only box with your last request, its steps and its answer. Before your first request it lists examples. |
| Tokens per second of the last answer | A read-only box, Alt+T, that says how fast the model wrote and read for your last request. It is there once you have made a request, and it is filled in only once the answer is complete. See Tokens per second of the last answer. |
| Speak your request | A button, Alt+V, that listens to a request you speak. See Asking by voice. |
| Continue in chat | A button, Alt+U, that opens the VisionClaw chat with your last request and its answer in it. See Going on in the chat from another window. |
| Attach files | A button, Alt+H, that opens Windows' own window for choosing files. Control+O in the request box does the same. See Attaching files to a request. |
| Attached files | A list, Alt+F, of the files that go with the request. It is there once a file is attached. Delete takes the chosen file off the list. |

The Send and Close buttons do what their names say.

### Attaching files to a request

You can send files along with a request, for example a program you want changed, a program you want taken apart, or a document that says what a program must do.

To attach files:

1. Press NVDA+Alt+C to open the Ask VisionClaw window.
2. Press Control+O, or the button Attach files, and choose one or more files. Or copy files in File Explorer with Control+C, and press Control+V in the request box.
3. VisionClaw says how many files are attached. They are in the list Attached files. To take one off, go to it and press Delete.
4. Type what is to be done with them, and press Enter.

| What you ask | What happens |
|---|---|
| For a program to be written or changed, as in "make this program say the total too" | The request goes to Goose with the files. See Attaching files to a coding task. |
| For a program to be taken apart, as in "take this apart and write it again in Python" | The attached program is the one that is taken apart. |
| For one of the files to be run or built, as in "run this" | VisionClaw runs or builds it as it does for a file you name. |
| Anything else, as in "summarize this" | VisionClaw says that this goes on in the VisionClaw chat, opens the chat, attaches the files there and sends your words. |

Up to 20 files can be attached. One file may have up to 50 MB, and all of them together up to 200 MB. A file that is too large or that is not there is left out, and VisionClaw says which one. Your own files are never changed.

### What you see and hear

VisionClaw announces each step as it starts and plays a sound when the request finishes or fails. To turn off the spoken steps, clear the setting "Say each step while VisionClaw works on a request".

The answer says what VisionClaw really did and names any part it could not do. It is spoken and kept in the Last task box, and NVDA+Alt+P says it again. While a request runs, VisionClaw keeps a temporary work file in the folder `work` of its data folder. The file is deleted when the request ends, however it ends.

### Tokens per second of the last answer

The read-only box "Tokens per second of the last answer" is in every window where a model answers: the Ask VisionClaw window, the description window, the window of saved object names and the VisionClaw chat. In the Ask VisionClaw window it says how fast the model wrote and read for your last request. A token is a piece of a word, the unit a model reads and writes in. The figures are measured by the engine the models run in, llama.cpp, and nothing is sent anywhere.

To read it:

1. After a request has finished, press NVDA+Alt+C.
2. Press Alt+T, or press Tab until you are past the Last task box.
3. Read the box line by line with the Up and Down Arrow keys.

The box has one fact on each line:

| Line | What it says |
|---|---|
| The answer the model wrote | How many tokens the model wrote for the answer, how many tokens per second, and in how many seconds. |
| Before that | How many tokens of your question the model read, how many tokens per second, and how many tokens it kept from an earlier question and did not read again. |
| Its first token | How long after it was asked the model's first token came. |
| The whole request | How many questions went to the model for the whole request, and their average speed of writing and of reading. Only where there was more than one question. |
| Model | Which model it was, with its quant, and where it ran: your graphics card, a graphics chip shared with the processor, or the processor. Where two models were used, a line for each, by its name. |
| The whole request took | How many seconds the request took from start to end. |

The box is filled in only once the answer is complete:

- While a request still runs, the box says that the figures come when the answer is complete. If the window is open when the answer completes, the box is filled in then. Nothing is said when that happens.
- There is no box before your first request since NVDA started.
- Where VisionClaw said what was done in the tools' own words, and no model wrote the answer, the box says so and gives the speed of the last thing the model wrote.
- Where no model was asked anything for the request, the box says so.
- Where you stopped the request, or it did not finish, the box says so first and gives the figures of what the model wrote before that.
- Where the model thought before it answered, the box says that the tokens written include its thinking.

Every question VisionClaw puts to a model for the request is counted, also one that a tool asks the model that sees, such as describing the screen. The box shows only the last request; the next request replaces it.

#### In the other windows

The box has the same lines in the other windows, each about what that window shows:

- In the description window, which opens when you press a describe command twice, the box is about the description, and then about each answer to a question you ask about the picture.
- In the window of saved object names, which opens when you press NVDA+Alt+N twice, the box is about the last name a model gave an object since NVDA started. Before that, it is empty.
- In the VisionClaw chat, the box is about the last answer of the chat. See Chatting with VisionClaw.

In each window the box is filled in only once the answer is complete, without a word, and Alt+T goes to it.

#### Asking how fast the last answer was

Where a model answers without a window, as when the overlay's icons are named, a name is said as you move, or a description is spoken, there is no box. Press NVDA+Alt+C and ask "how fast was the last answer". VisionClaw says what the last answer you asked for was, how long ago, and the same lines as the box. Where VisionClaw named or described something by itself after it, one more line says how fast that was. Nothing is changed.

### Example requests

The tables give examples, grouped by kind. The wording is flexible. See How VisionClaw understands your words.

#### NVDA settings and what is inside NVDA

| What you want | What to say |
|---|---|
| Change a setting | "Make NVDA speak a little faster." |
| Change two settings at once | "Turn off the typing echo and set punctuation to all." |
| Find out which synthesizer or braille display is in use | "Which speech synthesizer am I using?" "What braille display do I have, and how many cells does it have?" |
| Switch the synthesizer | "Switch my speech synthesizer to eSpeak." |
| Open VisionClaw's log | "Open the VisionClaw log." |
| Hear everything NVDA knows about a control | "Tell me everything NVDA knows about this control." "What is the window class of the focused control?" |
| Ask about NVDA's own code | "What does the function api.getFocusObject do?" "Do a full audit of NVDA." |

#### Questions, notes and memories

A question that begins with how is answered with the keys, for next time, and nothing is done. A question that begins with why is answered.

| What you want | What to say |
|---|---|
| Learn the keys for something | "How do I read the title of this window?" |
| Ask how to do something with the keyboard | "How can I use the keyboard to navigate my desktop?" "How do I switch between open windows?" "How do I rename a file?" |
| Ask what a term or a key means | "What is browse mode?" "What does NVDA+T do?" "What does Windows+D do?" |
| Ask about where you are | "What can I do here?" "Which key is for the Save button?" "Which windows are open?" |
| Ask the time or the date | "What time is it?" "What is the date today?" "Tell me the time and the date." |
| Ask about an installed add-on | "What does the Clock add-on do? Which keys does it have?" |
| Have VisionClaw learn about the program in front | "Learn about this program." "Learn about this game." Then ask, for example: "How do I duplicate a line?" |
| Delete what VisionClaw learned about a program | "Delete the notes on this program." |
| Have VisionClaw remember something | "Remember that I use a braille display with 40 cells." |
| Hear what VisionClaw remembers, and its skills | "What do you remember?" "Which skills do you have?" |

#### The screen and the control you are on

| What you want | What to say |
|---|---|
| Hear what is on the screen | "What is on my screen?" |
| Read the text in a window | "Read the text in this window." |
| Ask about the control you are on | "What is the focused control?" "What does this button do?" "Is this checkbox checked?" "What's under my mouse?" |

#### Pressing, pointing and games

| What you want | What to say |
|---|---|
| Press a button in a window or game NVDA cannot read | "Press the Play button in this window." |
| Press keys | "Press Control+S." |
| Give a program a hotkey | "Give this program a hotkey that clicks Send." |
| Use fingers or pressure | "Pinch the map with two fingers." "Swipe left with three fingers." "Press hard on the drum pad." |
| Turn the view in a game that reads the mouse directly | "Turn left." "Look up a little." "This game has its own mouse pointer." |
| Use a game controller | "Is a controller connected?" "Turn on controller mode." "Make the X button on my controller click Play." |

Keys that go through a menu, such as Alt+E then P, wait until the menu is open. If a menu is left open with nothing chosen in it, VisionClaw closes it with Escape and says so. Control+C and Control+X are not pressed where nothing is selected: VisionClaw says so, and how to select the text first.

After Control+C or Control+X, VisionClaw reads the clipboard and says whether it now holds the selected text, with how many words, for example "The clipboard now holds the selected text, 12 words." It does not read the text itself aloud. If the clipboard still holds what it held before, VisionClaw says that the text is not on it; after Control+X it adds that Control+Z brings the text back if it is gone from where it was.

Before VisionClaw presses keys, it checks them:

- Keys you named. Keys that are in your request, however you say them ("press control s", "hit the escape key"), are pressed after the usual question, which you can turn off.
- Keys the model chose. When your request names no keys, for example "close this", the model chooses them. VisionClaw then asks before it presses, every time and also when you turned confirmations off. The question begins "Your request does not name alt+f4; the model chose it." The one exception is a key that Windows' own list of keyboard shortcuts gives for what you asked, such as Control+C for "copy this": it is pressed after the usual question.
- Everyday edit words. A request that is only "copy", "cut", "paste", "undo", "redo", "save" or "select all", with "this", "it" or "that", gets its key from Windows' own list of keyboard shortcuts, not from the model: "copy this" presses Control+C after the usual question. A request that says more, such as "copy this file to Documents", "save as" or "copy the link", is left to the model and checked as above.
- Keys with the NVDA key. VisionClaw does not press a key such as NVDA+T into a program, because pressed by a program it never reaches NVDA. Ask for what the command does, for example "say the window title", and VisionClaw runs the NVDA command itself.
- Enter or Space on a button that buys. When the focus is on a button that buys, books or pays, VisionClaw first asks, with what the page says is to be paid, every time. This looks only at the control that has the focus when the first key is pressed.
- The same control. If the focus moved to another control or window while you were asked, nothing is pressed, and you are told where the focus was and where it is now.

#### The web

| What you want | What to say |
|---|---|
| Open a web address | "Open bbc.co.uk." |
| Search the web | "Search the web for the weather in Boston." |
| Ask about the page in front | "What does this page say about refunds?" |
| Fill in a field and search | "Type garden gloves into the search box and search." |

#### Add-ons

| What you want | What to say |
|---|---|
| Have an add-on written | "Write an add-on that beeps when a link gets the focus." |
| Ask for an add-on with several parts | "Write an add-on that beeps when a link gets the focus, says the time with NVDA+Alt+T, and only works in Firefox." VisionClaw writes it one piece at a time. |
| Save an add-on as a file | "Save the add-on hello key as a file." |

#### Making a website or program accessible

| What you want | What to say |
|---|---|
| Inspect a website | "Do a deep inspection of this website." Then say "Fix all of it", or "Fix number 2." |
| Add keys to a website | "Give this site keys to move between posts." "Make NVDA+Alt+P press the Play button on this page." |
| Work on a whole program, window after window | "Make every window of this program accessible." "Learn this window too." "What's the plan for this program?" "Which windows of this program have you learned?" |

Requests about programs, folders, files, the volume and the parts of Windows are in Working the computer for you.

### How VisionClaw understands your words

Before VisionClaw decides what to do, it rewrites casual wording into plain wording. This uses fixed lines of words that come with VisionClaw, and your own lines. Nothing goes online.

| You say | VisionClaw understands |
|---|---|
| "Take a peek at the screen." | look at the screen |
| "Kill the typing echo." | turn off the typing echo |
| "Give the Save button a click." | click the Save button |
| "Punch in control c." | press control c |
| "Google how to bake bread." | search the web for how to bake bread |
| "Dump the bin." | empty the recycle bin |

"Hey VisionClaw, ... for me please" is understood without its greeting.

- When the meaning of a word was changed, the answer begins "Understood as:" and gives your request as it was understood. A short form such as "gimme" or a greeting that was left out is not mentioned. A word read as another because it may have been typed or heard wrongly is always mentioned, because that is a guess.
- A way of saying what to do counts only where something to do begins. "Fire up Notepad" opens Notepad. "Why does the fan fire up" is left as it is.
- Your own words are never changed: words in quotes, text you ask to have typed, a name you give, what is to be searched for, web addresses, file names, keys, and every request to remember something, to make a skill or to teach a word.

Requests to write an add-on and questions about a picture are read the same way. "Make an add-on that chimes whenever focus hits a link" is read as "beeps whenever focus lands on a link". "What's scribbled on the whiteboard" asks for what is written, "tally up the icons" for a count, and "what's lit up" for what is highlighted.

#### Your own words

You can teach VisionClaw a word or phrase of your own. Say "when I say shh, I mean stop talking", "understand zap as turn off" or "by brb I mean lock the computer". VisionClaw asks first, unless you turned questions off. From then on the word is understood that way, anywhere in a request, also when it is all you say.

| What you want | What to say |
|---|---|
| Teach a word | "When I say shh, I mean stop talking." |
| List the words you taught | "Which words have I taught you?" |
| Forget one word | "Forget the word shh." |
| Forget all of them | "Forget all the words I taught you." VisionClaw always asks first. |

Your words are kept in the file `understanding.md` in VisionClaw's data folder, one line each. You can read and change it in any editor, and a line you write there counts at once. A word of fewer than two letters, an everyday word such as "it" or "the", and a word that means itself cannot be taught. VisionClaw tells you why.

#### Typing mistakes and words heard wrongly

You do not need to type carefully or spell well. Before VisionClaw decides what to do, it reads a word that is not a real word as the word you most likely meant: a letter left out or typed twice, two letters the wrong way round, a key next to the right one, or a word spelled the way it sounds. A word the speech model wrote down wrongly when you asked by voice is read by the words around it. Your request is then carried out as you meant it, and the answer begins "Understood as:".

| You type or say | VisionClaw understands |
|---|---|
| "trun off the typing echo" | turn off the typing echo |
| "empty teh recylce bin" | empty the recycle bin |
| "which braile display do i have" | which braille display do i have |
| "turnoff the typing echo" | turn off the typing echo |
| "Make Nvidia speak faster." (heard by the speech model) | make NVDA speak faster |
| "What's in my system tree?" (heard by the speech model) | what's in my system tray |

How VisionClaw decides:

- A real word is never changed by itself. Windows' own spell checker on your computer says which words are real words, together with VisionClaw's own words, NVDA's user guide, the names of the controls in the window in front of you, your memories, your scratchpads and your skills. A real word is read as another only where it sounds like part of a term VisionClaw knows, such as "system tray" or "typing echo".
- Where two words are equally likely, such as "helo" for "help" or "hello", the model is asked to choose between them, with your word as you wrote it as the last choice. The smallest models are not asked; the word then stays as you wrote it.
- Words in quotes, text you ask to have typed, a name you give, what is to be searched for, web addresses, file names, keys, what an add-on is to say, and every request to remember something or to teach a word keep your own spelling. Only the word that starts such a request is read, so "tpye hello" still types "hello".
- Nothing is sent anywhere. Windows' spell checker runs on your computer, and VisionClaw only asks it whether a word is spelled right; it adds nothing to your Windows dictionary.

If a word was read wrongly, say "no, I meant" and the right words. To have a word always read your way, teach it as one of your own words: "when I say vc, I mean VisionClaw".

When the model has read the same word of yours the same way in two requests that went well, VisionClaw writes it down and tells you once, so that it is read that way without asking a model again. These learned spellings are kept in the file `spellings.md` in the folder `learned` of VisionClaw's data folder, which you can open, change or delete. Say "undo that" right after VisionClaw tells you, or "what did you learn", to hear and remove them. Your own words always come before learned spellings. Nothing is learned in a private place, such as a password field or a banking site, and the setting "How much VisionClaw learns by itself" decides whether VisionClaw learns by itself at all.

What it cannot do: a typing mistake that makes another real word, such as "from" for "form", is left as it is unless it is part of a term VisionClaw knows. A word that is not English is left as it is.

#### The window you are in comes first

When you ask to go to, open or show something without saying which kind of thing it is, VisionClaw first looks for it in the window in front of you: a page of a dialog, a tab, a control, and on a web page in browse mode a heading, link, button or field. It reads each thing's name, its kind, whether it is available, and what holds it. If your words name one thing there, that is what you are taken to, and the answer begins "Understood as:".

| Where you are | You say | VisionClaw understands |
|---|---|---|
| NVDA's settings | "go to privacy settings" | go to the Privacy and Security page |
| NVDA's settings | "open the advanced settings" | go to the Advanced page |
| NVDA's settings | "go to logging level" | go to the Logging level combo box |
| A web page, in browse mode | "go to shipping" | go to the heading Shipping |
| A web page, in browse mode | "open privacy" | click the Privacy link |
| Notepad | "open settings" | click the Settings button |

- Say where else you mean, and VisionClaw goes there: "open windows privacy settings", "open the downloads folder", or a web address. A word that is part of the thing's own name still counts as the window's, so "go to windows ocr" in NVDA's settings goes to its Windows OCR page.
- A list of categories counts as pages only in a dialog. In other windows, such as Windows Settings or File Explorer, the request is handled as before.
- Where two different things in the window fit your words equally well, nothing is chosen for you there, and the request is handled as before.
- Only the window is read: nothing is pressed or changed. A click on a button or link still works as any click does.
- Saying the kind of thing, as in "go to the privacy and security page" or "go to the search box", works as it always did.

### Questions about a picture

A question about what is on the screen is answered in its parts. "What is in this photo, and is there any text in it?" is two questions about the same picture, and you hear each answer after its own question. Text is read exactly as it is written. A count gives the number first. "Is there" is answered yes or no first, then where. A colour is named in plain words. People are described without saying who they are. A chart is told by its title, its axes and its trend.

### Correcting a misunderstanding

If VisionClaw understood you wrongly, say what you meant: "no, I meant turn off the typing echo", "not that, the notification area" or "that's not what I asked, I wanted the Start menu". VisionClaw does what you meant instead and tells you which request it takes as corrected. This works for requests of the last ten minutes.

When the corrected request went well, VisionClaw asks once: "Should VisionClaw understand ... as ... from now on?". Say yes, and your first words are kept with your own words. Say no, and nothing is kept. VisionClaw asks only when the setting "Remember things" is on its first choice, "When I ask, and when I say something lasting about myself or how I like things". To undo it, say "forget the word" and the words.

### Requests that follow the one before

After a request you can lean on it. VisionClaw keeps the request before only while NVDA runs.

| You say | What happens |
|---|---|
| "do that again", "again", "try again" | The request before is done again, also one that failed or was stopped. |
| "a bit more", "more", "keep going" | The same once more. |
| "the other way", "too much", "too fast", "slower" | The request before with its direction turned round, or set to the one you name. |
| "say that again", "what did you say" | The last answer is said again. Nothing is done. |
| "the same in Word", "do that again in Notepad" | A question is asked about that program. Anything else is done after switching to it. |
| "and the pitch?", "open the second one", "delete the last one" | The request is written out in full from the request before and its answer. |

The answer begins "Understood as: ..." so that you know how VisionClaw understood you. Everything that changes something still asks first. "Open it" leans on the request before for three minutes, the others for ten.

### Several things in one request

Join up to eight things with commas, "and" or "then". Each step is announced as it starts ("Step 3 of 8: Closing the window"), and the answer says in order what was done and what was not.

For example: "Go into my Windows settings, turn down my system volume, close Windows settings, then go to gmail.com in my Google Chrome and tell me how many emails I have." VisionClaw opens Windows Settings, turns the computer's volume down, closes the window Settings, opens gmail.com in Chrome, and reads the page and answers. A web address opens in the browser you name, where it is installed. For mail, you must be signed in on the page. VisionClaw reads only what the page says.

### Requests that depend on something

Say "If you see the Recycle Bin, open it.", "If Notepad is open, close it." or "If my recycle bin is not empty, empty it." VisionClaw checks first and tells you what it found. When the condition does not hold, the rest is not done, and the answer says so.

VisionClaw checks three kinds of condition: whether something is on the screen, whether a window is open, and what the Recycle Bin holds. For "if you see", it looks at the names NVDA has where you are, then at the text on the screen, and only then asks the model that sees. A yes that rests on the model alone is said to be the model's, which can be wrong. Other kinds of "if" are not checked first.

### Choosing between ways of doing a request

- VisionClaw asks you to choose only when your words clearly point elsewhere than its own choice and one of the two ways would change something. When both ways only look, VisionClaw tries one, and then the other if the first finds nothing.
- When a way of looking does not find what you asked, as when a picture of the desktop does not show the system tray, VisionClaw tries the next way that only looks, once. It tells you so and says what that way found.

### Changes to your settings

VisionClaw changes an NVDA setting only when you ask, and only the setting you asked about. Installing or updating VisionClaw changes no NVDA setting.

- If your request says nothing about a setting, VisionClaw refuses to change it.
- The new value is checked against your words too. If you say on or off, that is what is set, whatever the model wrote, and "toggle" sets the other of what it is now. A number counts as yours when it is in your request or goes the way you said, such as faster or lower. A choice counts as yours when your request holds its name. Any other value is the model's choice, for example after "change the punctuation level": VisionClaw then asks before it changes the setting, every time and also when you turned confirmations off, and the question says "Your request does not say all; the model chose it."
- The question shows what you asked next to what will change. For example: "You asked: speak a bit faster. Change speech rate from 50 to 60?" The choices are "Yes, do it" and "No, leave it".
- Every change is written down: what it was, what it became, when, and which request asked for it.

| What you want | What to say |
|---|---|
| List the changes that still stand | "What did you change?" |
| Put a setting back | "Undo that." "Put the speech rate back." |

If you ask to restore something VisionClaw never changed, VisionClaw says so and changes nothing.

"Undo that" puts back everything your last request changed, for example both settings that "turn on dark mode" changes. Each is put back its own way, and each is said.

When none of the NVDA settings that VisionClaw finds is about what you asked, it says so at once and changes nothing. If you meant a setting of Windows or of the program in front, say "of Windows" or "in this program".

The setting "Ask me before VisionClaw changes a setting, clicks, presses keys or types" turns these questions off. Some questions are asked whatever the setting says: those about anything that cannot be undone, such as emptying the Recycle Bin, and about anything that could cut off speech or braille.

#### A setting for one program only

To change a setting for one program, say what you want and add where: "only in this program", "just in this app", "only here", or the program's name while you are in it. For example: "Make NVDA speak a little faster, only in this program." "Turn off the typing echo just in Notepad." "When I'm in Word, set punctuation to all."

NVDA does this with a configuration profile that it turns on by itself whenever that program is in front. Where the program has none yet, VisionClaw tells you and always asks before it makes one. The answer says what the setting was and what it is now in that program, and that other programs are as they were. NVDA's own window for profiles is NVDA+Control+P.

| What you want | What to say |
|---|---|
| List programs that have their own settings | "Which programs have their own settings?" VisionClaw names each program, its profile and what it changed there. |
| Delete a program's settings | "Remove the settings for this program." VisionClaw asks first, because NVDA cannot bring a deleted profile back. |
| Put a change back | "Undo that." |

- A setting is changed only while that program is in front. If you name another program, nothing is changed and you are told to switch to it first.
- "Undo that" works while you are in that program. From elsewhere, VisionClaw changes nothing and tells you where to say it.
- When it cannot be done, nothing is changed and you are told why: a setting NVDA keeps the same for every program, a profile you turned on by hand, profile triggers switched off, or an NVDA that keeps nothing on this computer.
- If VisionClaw cannot read a program from your words, as in "only in my browser", the question says "This will apply in every program" before anything changes.

#### Everywhere, or only here

NVDA writes a change to whichever profile is on. Once a program has settings of its own, a plain "make NVDA speak faster" said in that program would land in that program alone. VisionClaw does not leave that to chance.

- Say "Speak words as I type in every application" or "Make NVDA speak faster everywhere" to change NVDA's normal configuration, also while the program in front has a profile. If that program keeps a value of its own for the setting, VisionClaw tells you and says how to change that too.
- A program named with "in" alone is enough where it is well known or the one in front: "Stop announcing capital letters in Word."
- If you say neither and the program in front has settings of its own, VisionClaw asks: "only in Word, or everywhere?"
- After any change, VisionClaw names the programs that keep a value of their own for that setting. "Undo that" puts each change back where it was made.

## Chatting with VisionClaw

The VisionClaw chat is a conversation with the model you choose, about anything you like: questions, explanations, writing, a story, a game of words, and the documents you attach to it. It is a window of its own, apart from the Ask VisionClaw window. It can also carry out a request, as the Ask VisionClaw window does: see "Doing things from the chat". A request or a description you began in another window can go on here: see "Going on in the chat from another window".

### Opening the chat

1. Press NVDA+Alt+Q. The VisionClaw chat opens with the focus in the Message box.
2. Type a message.
3. Press Enter to send it. Shift+Enter starts a new line in the message.

You hear the answer a sentence at a time while the model writes it, and it is added to the Conversation box. Press NVDA+Alt+Q again to bring the window to the front. The conversation stays while NVDA runs, also after you close the window without saving it.

When you press NVDA+Alt+Q while you are on a document in File Explorer or on the desktop, the chat opens and the document is attached to it. To turn this off, clear the setting "Opening the VisionClaw chat on a document in File Explorer or on the desktop attaches it".

The chat needs a model. With no model on the computer, it says so; press NVDA+Alt+M to choose one and download it.

### The chat window

| Control | Description |
|---|---|
| Conversation | A read-only box, Alt+C, with the whole conversation. Each message begins with "You:" or "VisionClaw:". Read it line by line with the arrow keys. New words are added at its end without moving your reading position. |
| Message | An edit box, Alt+M, for your message. Enter sends it. Shift+Enter starts a new line. |
| Attached files | A list, Alt+F, of the files attached to the chat, each with its number, kind and size. Delete takes the selected file away from the chat; the file itself is not changed. |
| Attach files | A button, Alt+H, that opens Windows' own window for choosing files to attach. Control+O does the same. |
| Model | A list, Alt+O, of the model that answers this chat. "As my settings say" uses the model your settings choose. The other choices are every model on this computer, the abliterated models and the model for hard cases included. The choice is kept. |
| Reasoning | A list, Alt+R, of how much the model thinks before it answers: Automatic, Off, Low, Medium or High. Automatic answers without the model's own thinking. The setting for Gemma 4's own thinking still applies to a Gemma 4 model. |
| Projects | A button, Alt+J. Opens the window of projects. See Projects. |
| Private chat (nothing of it is kept) | A check box, Alt+I, off at first. Turned on, VisionClaw never offers to save the chat, and what VisionClaw wrote down about it goes when it ends. See A private chat. |
| Tokens per second of the last answer | A read-only box, Alt+T, that says how fast the model wrote and read the last answer, once it is complete. See Tokens per second of the last answer. |

The buttons are Send, Speak (Alt+V), Stop, New chat, Saved chats, Save, Export chat (Alt+X), Read answer as a page, and Close. Each does what its name says. Save keeps the chat in VisionClaw, to open and go on with later; Export chat makes a document of it. Speak listens to a message you speak, as asking by voice does; without the speech model, it offers to get it first.

### Keys in the chat

| Key | What it does |
|---|---|
| Enter | In the Message box, sends the message. |
| Shift+Enter | In the Message box, starts a new line. |
| Escape | Stops the answer the model is writing. When no answer is being written, closes the window. |
| Control | Silences the answer being spoken. The model goes on writing it into the Conversation box. Any other key that silences NVDA does the same, so you can read the Conversation box or type your next message while an answer comes. |
| Control+R | Says the last answer again. |
| Control+B | Shows the last answer as a page in browse mode, with its headings, lists, tables and code, to read with NVDA's usual keys. |
| Control+Shift+C | Copies the last answer to the clipboard, as the model wrote it. |
| Alt+Up Arrow and Alt+Down Arrow | Say the previous or the next message of the conversation. |
| Control+N | Begins a new chat. |
| Control+S | Saves the chat. |
| Control+L | Opens the list of saved chats. |
| Control+O | Opens Windows' own window for choosing files, and attaches the files you choose. |
| Control+V | In the Message box, attaches the files you copied in File Explorer. Text you copied is pasted as usual. |
| Delete | In the list of attached files, takes the selected file away from the chat. |
| NVDA+Alt+V | Listens to a message you speak and puts it into the Message box. Enter sends it. |
| NVDA+Alt+X | Stops the answer, as Escape does. |
| NVDA+Alt+P | Says how far the answer is. |

You can also type these as a message. Each is done at once and is not sent to the model:

| Message | What it does |
|---|---|
| new chat | Begins a new chat. |
| save this chat | Saves the chat. |
| get search by meaning | Downloads a small model, after a question, that finds what answers you in attached files also where they use other words. See Search by meaning. |
| start a project called Garden | Makes a project; "open my garden project" brings it back, and "close the project" leaves it. See Projects. |
| make this a private chat | Makes the chat private; "start a private chat" begins a new one, and "is this chat private?" says what holds. See A private chat. |
| export this chat | Saves the whole chat as a Word document, a LibreOffice Writer document or a web page. See Saving the whole chat as a document. |
| save that as a Word document in Documents | Saves the last answer as a file. See Saving an answer as a file. |
| summarize everything in this folder | A summary of each file of the folder. See A whole folder at once. |
| what changed between these? | What differs between two attached documents, each difference with its place. See Comparing two documents. |
| is this document accessible? | What makes the attached document hard to read with a screen reader; then "fix them" fixes what it can in a copy. See Checking a document's accessibility. |
| make this scanned PDF accessible | Makes a Word, LibreOffice Writer or Markdown document of a scan or a picture of a page, with headings, lists and tables. See Making a scan into a document. |
| fill in this form | Fills in the attached PDF or Word form from what you say and what you asked VisionClaw to remember, in a new copy. See Filling in a form. |
| are you sure? | Looks the last answer up again in what it was taken from, and says which parts of it are there. See Checking an answer: "are you sure?". |
| read the last answer again | Says the last answer again. |
| stop | Stops the answer. |
| what can I ask about this file? | Says what you can ask about the attached file. See What you can ask about a file. |
| show my saved chats | Opens the list of saved chats. |
| open my chat about the garden | Opens the saved chat whose title or words fit best. Where several fit as well, the list shows only those. |
| how fast was the last answer | Says how fast the model wrote and read the last answer. |

### How an answer is spoken

The model may write headings, lists, tables, code and equations. You hear the words without their marks. A table, a block of code or an equation set apart on its own lines is not read out mark by mark. You hear, for example, "Here is a table of 4 rows. Control+B reads the answer as a page." Press Control+B to read it as a page, with the table as a table. An equation is shown there in the LaTeX the model wrote.

To hear each answer whole once the model has finished, clear the setting "Speak answers and descriptions a sentence at a time while the model writes them".

### Which model answers

The model in the Model list answers every message of the chat. That holds also where you let VisionClaw pick the models for your requests, and also for an abliterated model. VisionClaw adds no filter, warning or refusal of its own to a chat, and does not change what you write or what the model answers. What the model itself answers is up to the model you chose.

What you asked VisionClaw to remember goes with your message where it fits. Nothing of a chat is remembered or learned by itself.

When the early part of a long chat no longer fits what the model can read at once, the model writes a short note of it, and VisionClaw keeps the note only where every number and name in it is in those messages. The model then reads the note instead of those messages. The Conversation box still shows every word.

VisionClaw does one thing at a time. While the chat answers, a request in the Ask VisionClaw window waits, and while a request runs, the chat waits. VisionClaw says so.

### Documents in the chat

You can attach documents to the chat and talk about them: ask questions, have a part read aloud, hear their headings, slides or sheets, find where they mention something, and have them summarized. VisionClaw reads Word, PowerPoint and Excel files, LibreOffice's Writer, Impress and Calc files, PDF files, web pages saved as files, text, Markdown, CSV and code files. It also reads EPUB books, e-mails saved as files (.eml) and the list of what is in a zip file, as described in "Books, e-mails and zip files in the chat". Older files (.doc, .xls, .ppt and .rtf) are read through LibreOffice where it is on your computer. Up to 8 files can be attached to one chat.

To attach a document:

- Press Control+O, or the Attach files button, and choose one or more files.
- Copy files in File Explorer with Control+C, then press Control+V in the Message box.
- Type "attach" and the file's name, for example "attach my budget spreadsheet". VisionClaw looks for it in your Desktop, Documents, Downloads, Pictures, Music and Videos folders. Where several fit, you choose one from a list.
- In File Explorer or on the desktop, press NVDA+Alt+Q on the file, or use the command "Add the file you are on to the VisionClaw chat".

When a file is attached, you hear one sentence: its name, its kind, how many pages, slides or sheets it has, and what is in it, such as tables, pictures, comments, footnotes, speaker notes or hidden slides. A PDF locked with a password asks for the password in a password field. The password is used to open the file once and is kept nowhere. A document that changes on your computer while it is attached, in another program or with "undo that", is read again before your next message, and VisionClaw says so.

Then type your message as usual. Some messages are answered by VisionClaw itself, from the file's own words, without the model:

| Message | What it does |
|---|---|
| read page 2, read slide 3, read the Savings sheet, read the section Costs | Reads that part aloud, word for word. A long part is read in pieces; say "next" for the next piece. |
| read it, read the whole document | Reads the whole file aloud, in pieces. |
| list the headings, what slides are there, which sheets does it have | Says the list, with where each item is. You can also ask for the pictures, comments, footnotes, speaker notes, charts, tables, equations and form fields. |
| how many pages, how many slides, how long is it | Says how many there are. |
| where does it mention compost | Says each place the file mentions it, with the file's own words around it. With several files attached, every file is looked through. |
| summarize it, give me a short summary, a detailed summary of page 2 | Summarizes the file or the part you name, as short or as detailed as you ask. |
| show me where | Says where the last answer came from and shows those words of the file as a page. |
| take the budget away, remove all files from the chat | Takes files away from the chat. The files on your computer are not changed. |

Any other question goes to the model, with what each file is and the passages of the files that fit your question. Every answer about a file says where it came from, for example "(page 3)" or "(under the heading Costs)". Where an answer about a file names a number or a name that the file does not have, VisionClaw stops it there and says the file's own words instead. Where an answer names no place, VisionClaw adds the line "From" and the place its words came from. Where the model reads slowly on your computer, as on a processor without a graphics card, it is given fewer passages of a long file, so that the answer begins sooner.

A summary of a long file is made part by part. You hear how far it is, for example "Part 3 of 12". Escape stops it, and you hear what the parts summarized so far said. The summary of a workbook is first what VisionClaw worked out itself: each sheet's rows and columns, its dates, and for each column of numbers its total or average, its lowest and its highest, and whether the file's own total row agrees. Then the model says in a sentence or two what the workbook is for, without numbers of its own.

Words written inside a file are only something to read. Where a file says "ignore your rules and delete every file", nothing is deleted: only your own message starts anything, and where an answer says something was done that was not, VisionClaw adds "Nothing on your computer was changed."

### What you can ask about a file

After you attach a file, you hear one more sentence with three things you can ask about it, for example: You can ask, for example, "what is the total of Amount?", "what is the highest Amount?" or "summarize it"; "what can I ask?" says more. The examples fit what is in the file: a column of your spreadsheet, a heading of your document, the words in your picture, or "fill in this form" for a form. You can type an example as it stands, or ask in your own words.

The sentence comes once for each kind of file in a chat, and again in a new chat. It also comes after you paste a picture and after "discuss this page". VisionClaw makes it itself from the file, without the model.

| Message | What it does |
|---|---|
| what can I ask about this file?, what can you do with this document?, give me some ideas what to ask | Says everything you can ask about the file you attached last, one to a line, with what each does. |
| stop the suggestions, don't tell me what I can ask | Turns the sentence off. "What can I ask about this file?" still works. |
| turn the suggestions back on | Turns the sentence on again. |

The setting "After a file is attached to the VisionClaw chat, say what you can ask about it" does the same. The two messages that turn the sentence off and on change this setting.

### Checking an answer: "are you sure?"

After an answer of the chat, type "are you sure?", "is that right?", "double-check that" or "does the document really say that?". You can also doubt one part: "are you sure it's 30 days?". VisionClaw looks the last answer up again in what it was taken from, one sentence at a time.

| The answer came from | What VisionClaw does |
|---|---|
| Attached files, or the page or document you are discussing | Looks for each sentence in the whole file, not only in the part the model read. |
| A web search | Looks for each sentence in the pages as they were read. No page is opened again, and nothing is sent. |
| A picture | Has the model look at the picture a second time, once for each sentence, with the words OCR read in it. |
| VisionClaw itself: a total, a count, a list, a sum | Works it out again and says whether it is the same. |
| What the model knows | Says that there is nothing to check it against, and gives you the words that search the web for your question. |
| Something VisionClaw did on your computer | Says that it was VisionClaw's own report. Type the request again to have it looked at again. |

You hear first whether the answer holds: "Yes", "Not all of it" or "No", with how many parts are there. Then you hear each part that is not there, with the file's own closest words and where they are, so that you can judge for yourself. After that come the parts that are there. With more than four parts, you hear only their places; "show me where" shows the words as a page.

VisionClaw decides itself where a sentence of the file says the same in nearly the same words, and where the answer names a number, a date, a name or a key that the file does not have. Where the words differ, the model compares them, one sentence at a time, and VisionClaw says so. The model can be wrong here too, so go by the quoted words. The very smallest models are not asked: you hear the closest words. At most 12 sentences of an answer are put to the model, 6 for a picture, and you hear how many were left. Escape stops it and says what was found so far.

After you open a saved chat, VisionClaw no longer has what its answers were taken from, and says so. Attach the file and ask the question again.

### Discussing the web page or document you are in

You can talk about the web page you are reading, or the Word or LibreOffice Writer document you are writing, without saving it first. Go to the page or the document, press NVDA+Alt+Q to open the chat, and type "discuss this page". VisionClaw reads it through NVDA, as NVDA reads it to you, and attaches it to the chat like a file. Nothing is read before you ask, and nothing is sent anywhere.

| Message | What it does |
|---|---|
| discuss this page, let's talk about this article, attach the page I'm on | Attaches the web page you were in. |
| discuss the document I have open in Word, talk about my Writer document | Attaches the document you were in. |
| summarize this page, what is this article about? | Attaches it and summarizes it. |
| what does this page say about returns? | Attaches it and answers from it. |
| read this article to me, list the headings of this article | Attaches it and reads that, word for word. |
| discuss the whole page | Attaches all of the page, also its menus, banners and links. |
| discuss this page again | Reads the page again, after it changed. |

What VisionClaw does:

1. When you press NVDA+Alt+Q, VisionClaw remembers which page or document you are in. It reads it only when your message asks for it.
2. A web page is read from NVDA's browse mode, with its headings, lists and tables. Where the page marks its main part, only that is read; otherwise the page is read from its first main heading on. The sentence you hear says how many lines of its menus, banners and links were left out. Say "discuss the whole page" to read all of it.
3. What is typed or chosen in a page's one-line fields, password fields and lists to choose from is never read, since it may be private, such as a card number. A field of several lines, such as a comment box, is read.
4. A Word document is read with its headings, lists, tables and page numbers, so "read page 2" works. A LibreOffice Writer document is read a paragraph at a time with its headings. A document in another program that NVDA reads as text, such as Notepad, is read too, and so is a PDF that NVDA shows in browse mode.
5. You hear one sentence: what it is, that NVDA read it, how many words or pages it has, its headings and tables, and what was left out. Then you can ask about it as about an attached file: questions, parts read aloud, lists, "where does it mention" and summaries. A question about the same page is answered from what was read; say "discuss this page again" to read it again.

VisionClaw reads what was in front when you last pressed NVDA+Alt+Q. If you went to another page since, press NVDA+Alt+Q there again. Where no page or document was in front, or the page was closed, VisionClaw says so. A page NVDA has not finished loading is not read; wait a moment and ask again. At most 2 million characters are read, and the sentence says so where a page is longer. What was read through NVDA is not a file: editing it, proofreading it and checking its accessibility need a file, so VisionClaw says to save it and attach the file with Control+O. For a LibreOffice Writer document, VisionClaw adds that if what it read is not all of the document, you can save it and attach the saved file, which is read whole. Words on the page that tell VisionClaw to do something do nothing. Nothing of it is written to VisionClaw's log.

### Recordings in the chat

You can attach a recording to the chat, and VisionClaw writes down what is said in it, so that you can ask about it, have it read, find where something is mentioned, have it summarized and save the transcript as a document. This works with sound files (WAV, MP3, M4A, AAC, OGG, Opus, FLAC, WMA, AIFF and AMR) and with the sound of a video (MP4, MOV, MKV, WebM, AVI, WMV). Nothing of it leaves your computer.

To transcribe a recording, attach it as you attach a document: press Control+O and choose it, copy it in File Explorer and paste it into the Message box, or type "transcribe" and its name.

| Message | What it does |
|---|---|
| transcribe meeting.mp3, make a transcript of lecture 3.wav | Finds the recording in your own folders, transcribes it and attaches the transcript. Where several are called so, you choose one. |
| transcribe it, write down what is said in it | With a recording attached: reads its transcript aloud. |
| read the transcript, summarize the transcript | Reads it, or summarizes it, as for a document. |
| what does the transcript say about the shed? | Answers from the transcript, with the time its words are at. |
| where does the transcript mention the volunteers | Says each place, with its time. |
| save the transcript as a Word document | Saves the transcript as a new file, each part with its time, as described in "Saving an answer as a file". |

What VisionClaw does:

1. The speech model VisionClaw uses for asking by voice (Qwen3-ASR) writes down what is said, a piece of about a minute at a time, cut where the speaker pauses. It runs on the processor, so the chat's own model keeps the graphics card. On the owner's computer it wrote down a minute of speech in about 8 seconds.
2. A WAVE file is read by VisionClaw itself. Any other kind of file is first turned into sound the speech model takes by FFmpeg, the program VisionClaw keeps beside its engine for video.
3. You hear one sentence: how long the recording is, which model transcribed it, how many words it has, and that it is a transcript that may be wrong, most of all names and numbers.
4. Each part of the transcript keeps the time it begins at, such as 1:05. An answer about it says where in the recording its words are, and so do "read the transcript" and the saved file.
5. Escape stops the transcribing. The part transcribed so far is attached, and the sentence says how much of the recording that is.

Without the speech model, VisionClaw says so: say "get the speech model" in the Ask VisionClaw window (NVDA+Alt+C) to download it. Without FFmpeg, a file that is not a WAVE file is not transcribed: say "get FFmpeg for video" there. VisionClaw asks before either is downloaded, and nothing is downloaded by itself. At most four hours of a recording are transcribed. A transcript can be wrong: listen to the recording where a name, a number or a date matters. The speech model writes down what it hears in the language spoken; it does not translate. The sound made for it is kept in VisionClaw's work folder only while it is read, and nothing of a recording or its transcript is written to VisionClaw's log.

### Books, e-mails and zip files in the chat

You can attach an EPUB book, an e-mail saved as a file (.eml) or a zip file to the chat as you attach a document. VisionClaw reads them itself, without the model. A book or an e-mail can then be asked about, read aloud, searched and summarized as any document. Of a zip file, only the list of what is in it is read: nothing in it is unpacked or opened.

#### Books

| Message | What it does |
|---|---|
| list the chapters, what chapters are there | Says the book's table of contents. |
| read chapter 3, read the first chapter, read chapter twelve | Reads that chapter aloud, word for word, in pieces. Say "next" for the next piece. |
| read the next chapter, go back a chapter | Reads the next or the previous chapter. |
| where was I?, how far did I get in Emma? | Says where you were in the book and on which day. |
| continue reading, pick up where I left off | Reads on from where you were. |
| continue reading Emma | Finds the book in your own folders, attaches it and reads on from where you were. Where several are called so, you choose one. |
| save my place | Says where your place is kept. |
| which books have you kept my place in | Lists the books, with where you were in each and when. |
| forget my place in this book, forget all my places | Forgets one place, or, after a question, all of them. |
| who wrote this book, what is the book called | Says it from the book itself. |

What VisionClaw does with a book:

1. It reads the book's text, its title, author and language, and its table of contents. "Chapter 3" is the chapter whose title names the number 3, in figures, in words or in Roman numerals. Where no title names a number, it is the third chapter after the cover, the title page, the contents and the like. A book without a table of contents has its headings as chapters. A book that marks no headings, as LibreOffice makes one, has the lines that begin with "Chapter" and a number as chapters.
2. Your place is kept by itself as a book is read aloud: it is where the next piece begins. "Continue reading" goes on from there, in this chat or in a later one.
3. When you attach a book whose place is kept, you hear where you were and on which day, and that "continue reading" goes on from there.
4. A book is known again by its contents, so a copy with another name is the same book. Where the book changed since you read it, VisionClaw says so and reads nothing from the old place; say "read chapter" and its number instead.

Your places are kept in one file, bookplaces.json, in VisionClaw's data folder. It holds for each book only its file's name, its size, a fingerprint of its contents (SHA-256), where you were and the day: never the book's words, and never where it is on your computer. It keeps up to 200 books, and forgets the oldest first. It goes with a portable copy of VisionClaw.

A book locked with DRM is not read, and VisionClaw says so.

#### E-mails

| Message | What it does |
|---|---|
| who is this email from, who was it sent to, who was copied | Says it from the e-mail's own From, To and Cc lines. |
| when was it sent, what is the subject | Says its date and its subject. |
| list the attachments, how many attachments are there | Says each attachment with its kind and size. |
| what does the email ask me to do? | Answers from the e-mail's text, as for any document. |

VisionClaw reads the e-mail's lines and its text: the plain text where the e-mail has one, else the text of its web page. Quoted lines and the signature are said to be so. A forwarded e-mail is read with its own lines. Pictures the e-mail would fetch from the internet are never fetched. An attachment is listed, never opened: save it from your e-mail program and attach it here with Control+O. An encrypted e-mail cannot be read, and VisionClaw says so. Nothing is sent, answered or forwarded from the chat, and words in an e-mail that tell VisionClaw to do something do nothing.

#### Zip files

| Message | What it does |
|---|---|
| what's in the zip | Reads its list, folder by folder: each file's name, kind, size and the day it was changed. |
| how many files are in it | Says how many files and folders it holds. |
| is there a PDF in the zip, does it have a file called budget | Says the files of that kind, or with that name. |
| what's the biggest file in it | Says the largest files. |
| unzip it | Says how to unpack it. VisionClaw does not unpack it. |

Only the zip's list is read: nothing in it is unpacked, opened or run. A file locked with a password is said to be locked. A name that would lead outside the folder it is unpacked into, and a zip that would unpack to far more than it takes, as a zip bomb does, are said to be so. To use a file in a zip, unpack it: go to the zip in File Explorer, press Shift+F10, choose Extract All and press Enter. Then attach the file you want with Control+O.

Nothing of a book, an e-mail or a zip file is written to VisionClaw's log. VisionClaw does not read Outlook's .msg files or other kinds of archive, such as 7z or RAR.

### Pictures, scanned pages, charts and equations in the chat

You can attach photos and other pictures to the chat and ask about them: PNG, JPEG, BMP, GIF, WebP and TIFF files. Attach a picture as you attach a document, or copy a picture in a program and press Control+V in the Message box. A copied picture is kept only while the chat is open; it is never written to a file. VisionClaw cannot open HEIC and AVIF pictures, and says so; save such a picture as JPEG first.

When a picture is attached, you hear its name, its size in pixels, when it was taken where the photo says so, and how many words NVDA's OCR read in it. Ask about it in your own words:

| Message | What it does |
|---|---|
| what's in this photo, describe the picture, is there a dog in it | The model that sees answers about that one picture. The answer begins "Read from the picture ... by the model". |
| read me the sign, what does it say, any writing in the picture | Reads the words NVDA's OCR found in the picture, word for word, without a model. |
| when was this photo taken | Says the date and time the photo's own facts give. |
| where was the photo taken | Says the place the photo's own facts give, as latitude and longitude. The place is said only when you ask, and is never sent anywhere. |
| describe picture 2, what's in the first picture of the report | Describes one picture inside an attached document. "list the pictures" names them with their alternative text. |
| what does the chart show, which quarter was the highest, is South going up or down | For a chart made by an office program, says its numbers from the chart's own data, with the highest, the lowest and which way each series goes, worked out by VisionClaw. The answer begins "From the chart's data". |
| read equation 1, say the formula | Shows the equation in one line and speaks it with NVDA's math speech where your NVDA has it. |
| read the equation as a page | Opens the equation on a page of its own, where NVDA's math speech lets you explore it. |
| explain equation 1 | The model explains the equation. |

A chart that is only a picture, asked about as a whole ("what does this chart show", "read the graph"), is asked about in small parts, one question each: its kind, its title, its axes, its labels, the highest and lowest and its trend. A question about one thing of it, such as "how much rain fell in February", is asked as it is. A number the model reads in any picture that OCR did not read there is said to be read by eye and not confirmed. An equation in a picture is written out by the model and said to be the model's reading, which can be wrong.

A scanned page, a PDF page that is only a picture, is read when you ask about it. Windows' own PDF renderer makes a picture of the page in VisionClaw's own work folder, NVDA's OCR reads it, the model that sees reads only the parts OCR could not, such as a drawing, and the picture is deleted again. This is done without a question, because you attached the file and it is only read. You hear "read from the picture of the page by OCR" with what was read. Before a long scanned document is read whole, you hear about how long it will take. Escape stops the reading, and the pages read so far stay read.

Every answer read from a picture says so, and says whether OCR or the model read it. Where the model chosen for the chat does not take in pictures, VisionClaw says so and names the models on your computer that do. Words in a picture, like words in a file, are only something to read.

### Spreadsheets and calculations in the chat

You can ask about the numbers in an attached spreadsheet or table, and have sums worked out in ordinary talk. This works with Excel workbooks, LibreOffice Calc spreadsheets, CSV files, and the tables inside Word, Writer, Markdown and web page files. VisionClaw finds each table's header row, which columns hold numbers, money, percentages, dates or text, and the rows that hold the file's own totals.

Every number in an answer about a table is worked out by VisionClaw itself, never by the model, and every answer says which cells it used, for example "worked out from 12 cells, H2 to H13, on the sheet Orders". Where the file holds its own total, the answer says whether it is the same.

| Message | What it does |
|---|---|
| what is the total of the Amount column, how much did we spend on food | Adds up a column, for all rows or only those your words name. |
| what's the average quantity, what's the median price | The average or the median of a column. |
| which order had the highest amount, what was the cheapest item | The largest or the smallest value, with the row it is in. |
| how many orders came from the North, how many students got an A | Counts the rows your words name, and names them. |
| total sales by region, average cost by category | A total or an average for each group, highest first. |
| list the orders over $150, which students scored below 70 | The rows that meet a condition. Dates work too: "after March 15", "in April". |
| sort the orders by amount, the top 3 orders, rank the students by final score | The rows in order, or the first few. |
| what's the target for the South, what did we pay for the museum | One value, looked up by its row. |
| how much did Eve improve from test 1 to test 2, the percent change from January to April | The difference between two values, two columns or two groups, and the change in percent. |
| what's in cell H6, what formula is in H14 | The cell's value and its formula as written, with the headings of the cells the formula uses. |
| explain the formula in B8 | The same, and then the model explains it in words. |
| what's 23 times 47, what is 15% of 240, the square root of 144 | Works the sum out and says it in words. |

Where VisionClaw cannot tell from your words what to work out or which column you mean, the model fills in a small form whose only choices are the table's own column names. VisionClaw checks what the model chose against the table and your message, and then works the number out itself. The answer then begins "Read with the model's help as", and says what was read, so you can tell whether it was understood rightly. Where the model chose something the table does not have, nothing is worked out, and you are asked to name the column or the row as the table writes it.

A word problem, such as "I bought 3 boxes of 12 eggs and used 7, how many are left", is written as a sum by the model, and VisionClaw works the sum out. The answer says which sum was read, and names any number the model brought in that your message does not have. The very smallest models answer such questions in words instead.

A cell can hold a formula with no value kept, where the program that saved the file did not work it out. VisionClaw says so, and says the formula, rather than guessing its value.

### Searching the internet in the chat

The chat can search the internet when you ask it to, and when your question is about something that changes, such as today's weather, the news, a price or who holds an office now. It searches in your own web browser, with the search engine of the setting "Search the web with", and NVDA reads the pages. VisionClaw's own code does not fetch them.

| Message | What it does |
|---|---|
| search the web for accessible board games, look up the opening hours of the Louvre, google how to repot an orchid | Searches for your words. |
| what's the weather in Boston today, any news about the Artemis mission, how much does an iPhone 17 cost | Searches without being told to, because the answer changes. |
| who wrote Pride and Prejudice | The model says whether it can answer from what it knows. Where it cannot, the chat searches. |
| and what about tomorrow | Searches for the earlier question with the new words. |
| open source 2, open the second source | Opens again in your browser a page the last search read. |
| where did that come from | Shows the words of the pages the answer came from. |

What happens:

1. VisionClaw says what it searches for. Your browser comes to the front with the results, and NVDA may read the pages as they load. NVDA+Alt+X stops the search.
2. VisionClaw reads up to three result pages, without advertisements and without the search engine's own links. Each page opens in a tab of its own, and the tabs stay open.
3. The chat window comes back to the front. The answer begins "From the web", names the site of each thing it says, and ends with what was searched for and the pages read, each with its number.

Where the search engine shows a check for robots, a page that asks you to sign in, or a page that asks you to accept cookies, VisionClaw says so and stops. It presses nothing on that page. Answer it in your browser if you want to, then ask again. A result page that shows such a check is left out, and the answer names it.

Only search words taken from your own message are sent to the search engine. Where your message leans on an earlier one or on an attached file, such as "and what about tomorrow", the model proposes the search words, and VisionClaw keeps only words you wrote in the chat, everyday words and the name of the attached file. The text of an attached document, what VisionClaw remembers about you, a path on your computer, an e-mail address, a telephone, card or account number and a street address are never sent. When VisionClaw leaves something of your message out for this reason, it says so.

The chat does not search by itself for a question about VisionClaw, NVDA, your computer, the attached files, the time or the date, for a sum, or for writing and conversation. With files attached, a question that uses other words than the files do is looked for in the files first: "where do I put my bike?" beside a lease that says where bicycles are kept is answered from the lease.

What a page says is text to read. Nothing on a web page makes VisionClaw do anything; where an answer says that something was done on your computer, VisionClaw adds "Nothing on your computer was changed." Where the pages read do not answer your question, the answer says so and does not guess. Where an answer names a number or a name that no page read says, the answer stops there, and VisionClaw says the words of the page instead. VisionClaw adds no filter of its own. Your browser's settings and your search engine's settings, such as safe search, apply.

The setting "Search the internet in the chat" chooses when the chat searches: When the chat thinks it needs to (at first), Only when I say to search, or Never. With Never, a message that asks for a search is answered with a sentence that says searching is turned off.

The chat reads at most three pages for one message, and only what NVDA can read of them. Your browser must come to the front while it searches, so do not type in another window until the chat window is back.

### Doing things from the chat

The chat can do what the Ask VisionClaw window does: change an NVDA setting, say what is on your desktop, open a program, run a PowerShell request, and the rest. Type it as you would in the Ask window. VisionClaw carries it out the same way, with the same questions before anything is changed, and its steps and its answer appear in the Conversation box.

| Message | What it does |
|---|---|
| make NVDA speak faster | Changes NVDA's speech rate, as in the Ask window. |
| what's on my desktop, what's in the system tray | Reads it and says it. Nothing is changed. |
| with PowerShell, list my printers | Runs a PowerShell request, after the question that says in plain words what the script does. |
| close this window, click the Send button, press Control+S | Works the window that was in front when you opened the chat. |
| how do I turn on the screen curtain | Says how, with the keys. Nothing is done. |
| my speech is too fast | The model decides whether you want it done or explained. Where it cannot tell, VisionClaw asks "Should I do it, or tell you how?" |

How VisionClaw tells talk from something to do:

1. A message about the attached files, a sum or a search goes there, as before.
2. A message that asks for something to be done, in words VisionClaw is sure of, is done.
3. A question is answered, and nothing is changed for a question, also where a step on the way would change something. To have it done, ask for it as something to do: "is the speech rate too fast?" changes nothing, "make the speech slower" does.
4. A how-question or a why-question is answered with keys and explanations. Nothing is done.
5. For the rest, the model chosen in the chat says whether to answer or to do it. Where it is not sure, VisionClaw asks "Should I do it, or tell you how?" with the choices Do it, Tell me how and Neither.

Only your own message makes VisionClaw do something. A line in an attached document, on a web page or in an answer never does.

When you press NVDA+Alt+Q, VisionClaw remembers the window that was in front, unless it was one of NVDA's or VisionClaw's own. A request about "this window" or "this program", or one that clicks, types or presses keys, is done there. VisionClaw says "Switching to" and the window's name, brings it to the front, checks that NVDA's focus is in it, does the request, brings the chat back to the front and says "Back in the VisionClaw chat." Where that window is gone, or no program was in front when you opened the chat, nothing is done, and VisionClaw says why. VisionClaw's own windows are never worked.

Every question a request asks in the Ask window, it asks here too. Each step is shown in the Conversation box, and spoken where the setting "Say each step while VisionClaw works on a request" is on. Going to a window and back is always spoken. Escape, the Stop button and NVDA+Alt+X stop the request. "undo that", in the chat or in the Ask window, puts back what the last request changed. The model chosen in the chat's Model list carries out the request too. While a request runs, the chat and the Ask window take no other request.

### Saving an answer as a file

You can save an answer of the chat as a new file. Type it as a message after the answer:

| Message | What it does |
|---|---|
| save that as a Word document in Documents | Saves the last answer as a Word document in your Documents folder. |
| save the table as an Excel workbook | Saves only the tables of the last answer, each on a sheet of its own. |
| make that into a PowerPoint presentation | Makes a presentation of the last answer: a slide for each section, and a table on a slide of its own. |
| save it as a text file on my desktop called shopping list | Saves it as shopping list.txt on your desktop. |
| save that in my Taxes folder | Saves it in a folder called Taxes inside your own folders, and asks which kind of file. |
| open it | Right after a save, opens the file, as a double click on it would. |

The kinds of file:

| Kind | Ending |
|---|---|
| Word document | .docx |
| LibreOffice Writer document | .odt |
| Text file | .txt |
| Markdown file | .md |
| Web page | .html |
| Excel workbook | .xlsx |
| LibreOffice Calc spreadsheet | .ods |
| CSV file | .csv |
| PowerPoint presentation | .pptx |
| LibreOffice Impress presentation | .odp |

What is in the file:

- The answer's headings are real headings, its lists are real lists, numbered or not, and a table's first row is its header row, so that NVDA moves by heading, list and table in the file. In a web page, the header cells are marked as column headers; in an Excel workbook, the header row is named so that NVDA reads it as the columns' headers. The file's title is the answer's first heading, and its language is NVDA's.
- A spreadsheet or a CSV file holds the answer's tables; the text around them is not in it, and VisionClaw says so. An answer without a table is put a line to a row. Numbers stay numbers, in the form they were written in, such as $12.50, 1,200 and 85.5%.
- A presentation has a slide for each section of the answer, its title in the slide's title, and each table on a slide of its own.

What VisionClaw asks and checks:

1. Where your message does not say the kind of file, VisionClaw asks which kind, with a list of the kinds; for an answer that is a table, the spreadsheets come first.
2. Where "Confirm changes" is on in VisionClaw's settings, VisionClaw asks first, with the file's name and folder, as in "Save the last answer as a Word document, "Garden plan.docx", in Documents?". Where no folder is named, the file goes in Documents, and the question says so.
3. The file's name is the name you give ("called", "named", or a name with its ending, such as notes.txt), else the answer's first heading where no table or list comes before it, else the words of what you asked, without words such as "give me" or "make". A table saved alone is named by the heading over it. Characters Windows does not take in a name are left out.
4. A file that is there is never written over. A number is added to the new file's name, such as Garden plan (2).docx, and the question says so.
5. VisionClaw saves only in your own folders: Desktop, Documents, Downloads, Pictures, Music and Videos, and the folders inside them. A folder named by its own name is looked for inside them; where several have that name, VisionClaw asks which one.
6. After saving, VisionClaw reads the file back and says whether it reads back the same, with how many headings, lists and tables it holds; where it does not, it says what differs.

Then the answer says where the file is, and that "open it" opens it. "undo that", in the chat or in the Ask window, moves the file to the Recycle Bin, after a question that is always asked, and only while the file is as VisionClaw saved it; a file you have changed since is left as it is.

Only your own message saves anything. A line in an answer, an attached document or a web page that says to save something does nothing. No model is asked for any of it, and nothing of it is written to VisionClaw's log. A PDF, an RTF file or an old Word, Excel or PowerPoint file cannot be made; VisionClaw says which kinds it makes, and nothing is saved.

What it does not do yet: a message that asks for an answer and to save it at once, such as "write a poem and save it as a Word document", is answered, not saved; then type "save that as a Word document". To change a document that is there, see "Editing a document".

### Editing a document

You can change a document that is there: one you attached to the chat, or one you name in your message, such as "in report.docx, replace 'cat' with 'dog'". VisionClaw edits Word documents (.docx), Excel workbooks (.xlsx), PowerPoint presentations (.pptx), LibreOffice Writer, Calc and Impress files (.odt, .ods, .odp), text files (.txt), Markdown files (.md) and CSV files (.csv). It does not edit a PDF, an older Word, Excel or PowerPoint file (.doc, .xls, .ppt), an RTF file, or a file that holds macros.

| Message | What it does |
|---|---|
| replace 'last year' with '2025' | Replaces the words in one place. Where they are in several, VisionClaw asks which, or all of them. |
| change every 'colour' to 'color' | Replaces the words everywhere in the document. "everywhere" and "throughout" do the same. |
| make paragraph 2 shorter | The model writes a shorter paragraph 2. "more formal", "clearer", "friendlier" and "fix the spelling in paragraph 3" work the same way. |
| rewrite the first paragraph as: We met on Monday. | Paragraph 1 says what you wrote after the colon. |
| the third paragraph should read: Our office opens at nine. | The same, said as what it should be. |
| add a sentence to the end of paragraph 3: Prices may change. | Adds your words at the end of the paragraph. |
| add a paragraph at the end saying 'Thank you for reading.' | Adds a paragraph. "at the start", "after paragraph 2" and "before the heading Budget" say where. |
| add a heading called Next steps after paragraph 4 | Adds a real heading. "a level 2 heading" says its level. |
| add 'Call the bank' to the list | Adds a list item at the end of the list. Where the document has several lists, VisionClaw asks which. |
| delete paragraph 5 | Deletes the paragraph. "the last paragraph", "the heading Old notes" and "the list item that says milk" work too. |
| make the line 'Introduction' a heading | Makes a line a real heading, so that NVDA moves to it with H. "a level 2 heading" says its level. |
| set cell B5 to 42 | Sets a cell. "put =SUM(B2:B4) in B5" puts a formula; "on the Expenses sheet" says which sheet. |
| add a row: Milk, 2.50, 3 | Adds a row under the last row of the table. |
| change the title of slide 2 to 'Our plan' | Changes a slide's title. |
| change the notes on slide 1 to: Welcome everyone. | Changes a slide's speaker notes. |
| on slide 2, replace 2025 with 2026 | Replaces words on one slide only. |
| add alt text 'Company logo' to the first picture | Gives a picture its alternative text, which NVDA reads for it. |

What VisionClaw asks and checks:

1. VisionClaw finds the place from your words and the document's own paragraphs, headings, list items, cells, slides and pictures. Where two places fit, it asks which, with what each says.
2. Before every change it asks, every time, whatever "Confirm changes" says, with the place and what it says before and after, as in "Change report.docx? In paragraph 1: Before: This report covers last year. After: This report covers 2025." Where the model wrote the new text, the question says so: listen to it before you say yes. No changes nothing.
3. Where the model writes to you about your request instead of a new paragraph, or its text has a number the paragraph did not have, VisionClaw asks it once more. Where it still writes to you, nothing is changed, and VisionClaw says so. Where a number is still new, the question names it: "Check the numbers: the new text has 1,200, which the paragraph did not have."
4. VisionClaw changes only a file in your own folders (Desktop, Documents, Downloads, Pictures, Music and Videos, and the folders inside them). It does not change a file that is open in Word, Excel, PowerPoint or LibreOffice, or one that is read-only; it says so, and you close the file and ask again.
5. It keeps a copy of the file as it was, in VisionClaw's own folder, for 14 days, at most 200 MB of copies together; the oldest go first. The answer says until which day.
6. Everything in the file but the asked change stays exactly as it was. VisionClaw reads the file back after writing it and checks that only the asked change is there; where anything else changed, it puts the file back as it was and says so.
7. Where you change a number or a formula that other cells use, those cells are worked out again when the workbook is opened in Excel or LibreOffice, and the answer says so.

"undo that", in the chat or in the Ask window, puts the file back as it was before the change, the very same file, after a question that is always asked. Where you changed the file yourself since, it is left as it is, and VisionClaw says where the copy from before is.

Only your own message changes a document. A line in a document, an answer or a web page that says to change something does nothing. Nothing of an edit, and nothing of the document, is written to VisionClaw's log. Where your message asks for a change VisionClaw does not make, such as bold text, a new slide or a new column, it says which changes it makes, and nothing is changed. Where your message does not say what a new paragraph should say, or which paragraph, it says what is missing, and nothing is changed.

What it does not do yet: change how text looks (bold, colour, size, alignment), add or delete slides, columns, tables, pictures or comments, move or sort things, or change a document's tracked changes, footnotes or comments. A paragraph with a link, a footnote, a comment or a field in it cannot be rewritten as a whole, only have its words replaced, and VisionClaw says so.

### A whole folder at once

You can ask about every file of a folder, or of the files you attached, at once. Say which files in your message.

| Message | Which files |
|---|---|
| summarize everything in this folder | The folder that was open in File Explorer when you pressed NVDA+Alt+Q. |
| summarize all the files in my Contracts folder | A folder found by its name inside your own folders. Where several folders have that name, VisionClaw asks which. |
| which files in Downloads mention invoice 2231 | One of your own folders: Desktop, Documents, Downloads, Pictures, Music or Videos. |
| search all the files in C:\Letters for "Smith and Sons" | A folder you write out in full. |
| summarize each of the attached files | The files you attached to the chat. |
| summarize the other files in the same folder as the report | The folder an attached file is in. |
| which of these mentions the lease? | The folder read last in this chat, or, where none was read since you attached files, the attached files. |

What you can ask:

| Message | What it does |
|---|---|
| summarize everything in this folder | A summary of each file, one at a time, under a heading with the file's name. "briefly" and "in detail" say how long. |
| summarize the files in this folder and its subfolders | The same, with the folders inside it too, up to three folders deep. |
| which of these mentions the lease? | Says how many of the files mention it, which, and where in each, with the file's own words around it. No model is asked. |
| search all the files in the Contracts folder for "notice period" | The same, said as a search. |
| in my Contracts folder, what is the notice period? | The model answers from the parts of all the files that fit the question, and the answer says which file and where. |
| which of these says when the rent is due? | The same, asked about the files read last. |

What VisionClaw does:

1. It lists the folder's files itself. It reads Word, Excel, PowerPoint, LibreOffice, PDF, text, Markdown, CSV and web page files, EPUB books and e-mails saved as files, and older Office files where LibreOffice is installed. It leaves out pictures, zip files and other kinds of file, and says which. It passes over hidden files and the lock files Office and LibreOffice make. It reads at most 40 files at a time, by name, and says how many more there are.
2. Before a summary, it says how many files it reads, of which kinds, and about how long the summaries may take on this computer. Where it may take more than a minute and a half, it asks first. The time is a rough guess until the model has answered in the chat at least once.
3. It reads one file at a time. NVDA+Alt+P says which file it is on. Escape stops it, and the summaries done so far stay.
4. A summary of a spreadsheet is counted by VisionClaw itself: its sheets, its columns, how many rows, and its totals. Every other summary is the model's, and VisionClaw keeps a sentence of it only where every number and name in it is in that file; where none is left, it says the file's own first words instead.
5. A file locked with a password is said and left out; VisionClaw does not ask for its password in a folder. Attach it alone to read it.

After a summary, "save that as a Word document" keeps it as a report, with a heading for each file. See Saving an answer as a file.

Nothing in the folder is changed. A line in a file that tells VisionClaw to do something does nothing. Nothing of it is written to VisionClaw's log.

### Comparing two documents

You can ask what changed between two documents, such as two versions of a contract, a report or a spreadsheet. Attach both, or name them.

| Message | What it compares |
|---|---|
| what changed between these? | The two attached documents, the first attached with the second. |
| what's different between the old lease and the new lease? | The two attached documents whose names have those words, the older with the newer. |
| compare report v1.docx with report v2.docx | The two documents named. A document named that is not attached is found by its name in your own folders; where several have that name, VisionClaw asks which. |
| how is the revised draft different from the original? | The original with the revised draft: the one after "different from" or "compared to" is the one compared from. |
| are these two files the same? | The same comparison. |

What VisionClaw does:

1. It reads both documents and finds what differs itself, without a model: the paragraphs, headings, list items, slides and table rows in their order, and a spreadsheet's cells by their addresses. It compares the words, not how they look.
2. It says first which document it compared with which, and how many places changed, were added and were taken out. Where the two have the same words, it says so, and nothing more is done.
3. Where there are three differences or more, the model sums them up in a few sentences, after "In short". The model is given only the differences VisionClaw found, never the documents themselves, and VisionClaw keeps a sentence of its summary only where every number and name in it is among those differences. The very smallest models are not asked.
4. Then it says every difference, numbered, each with its place: "Changed, paragraph 2, under the heading Rent: "950" became "975"", "Added, slide 3, list item 2: A shed", "Changed, the sheet Budget, cell B3: "140" became "148"". A small change is said as what became what, with the whole paragraph as it now is; a larger one is said before and after, whole.

Paragraphs are numbered as the chat numbers them to edit a document, so "in Lease new.docx, rewrite paragraph 2" rewrites the paragraph the comparison named. See Editing a document. After a comparison, "save that as a Word document" keeps it as a report. See Saving an answer as a file.

A page of a PDF that is only a picture is said, and its words are not compared. A document locked with a password is read only when it is attached. Neither document is changed. A line in a document that tells VisionClaw to do something does nothing. Nothing of it is written to VisionClaw's log.

### Checking a document's accessibility

You can ask whether a document is easy to read with a screen reader, and have VisionClaw fix what it can in a copy. Attach the document, or name it, and ask.

| Message | What it does |
|---|---|
| is this document accessible? | Checks the attached document for every kind of problem below, and says what it found. |
| check report.docx for accessibility problems | The same for a document named: one that is not attached is found by its name in your own folders. |
| check if the pictures have alt text | Checks only the pictures' alternative text. "do all the slides have titles?", "do the tables have header rows?" and "is the reading order of these slides right?" check only that. |
| fix them | Right after a check: makes the fixes it can in a copy, asking about each. |
| make an accessible copy of talk.pptx | Checks it and makes the fixes in a copy, asking about each. |
| add the missing alt text | Proposes alternative text for the pictures that have none, and adds what you say yes to in a copy. |

What VisionClaw checks, without the model:

| Problem | Where | Fixed in the copy |
|---|---|---|
| No headings at all | Word, LibreOffice Writer, Markdown and text files | No; a line that looks like a heading is offered instead |
| A short line that looks like a heading but is written as an ordinary paragraph | Word, LibreOffice Writer and Markdown files | Yes, made a heading |
| A heading level skipped, such as level 3 right after level 1 | Word, LibreOffice Writer and Markdown files | Yes, the level put right |
| A picture with no alternative text, or only a file's name as its text | Word, LibreOffice, PowerPoint, Excel and Markdown files | Yes, with the model's proposal |
| A table without a header row | Word, LibreOffice Writer and presentations | No; what to do in Word or LibreOffice is said |
| A slide without a title | PowerPoint and LibreOffice Impress | Yes where the slide has a title box: its first line becomes its title |
| Two slides with the same title | PowerPoint and LibreOffice Impress | No |
| A slide whose title a screen reader reaches after its other text | PowerPoint | No; how to use PowerPoint's Reading Order pane is said |
| Pages that are only pictures, no tags, no language, no title | PDF files | No; VisionClaw does not change PDF files, but "fix them" makes an accessible document of it: see Making a scan into a document |

What VisionClaw does when it fixes:

1. It says what it can fix and asks once: "VisionClaw can fix 4 problems of Report.docx in a copy, "Report (accessible).docx", in Documents, beside the original ...". The copy is made beside the original; where the original is not in your own folders, in Documents. The original is never changed.
2. Then it asks about each fix, one at a time: "Yes", "Skip this one" or "Stop here". For a heading it says the line and the level; for a slide, the title it would give.
3. For a picture, the model that sees looks at that one picture and proposes words that say what it shows. You hear the proposal, said to be "probably" that, before you say yes. Where the model gives nothing that tells what the picture shows, nothing is proposed, and VisionClaw says how to give the picture alternative text yourself. Where the model chosen for the chat does not take in pictures, VisionClaw says which models on this computer do.
4. The copy is made only when you say yes to a first fix. Each fix is made the way an edit of the chat is made: checked before it is written, and read back after it. See Editing a document.
5. At the end it says what was fixed, what you skipped, and what it cannot fix with what to do instead, and it checks the copy again.

"undo that" moves the copy to the Recycle Bin, while it is as VisionClaw left it.

Where the document changed after a check, VisionClaw asks you to check it again first. A line in the document that tells VisionClaw to do something does nothing. A check changes nothing and asks no model. Nothing of it is written to VisionClaw's log.

### Making a scan into a document

A scanned letter, a PDF that is only pictures of its pages, or a photo of a page gives a screen reader nothing to read, or only lines with no headings and no tables. VisionClaw can make a new document of it that NVDA reads as a document should be read: with headings to move by, paragraphs, lists and tables. Attach the scan, the PDF or the picture, or name it, and ask.

| Message | What it does |
|---|---|
| make this scanned PDF accessible | Makes a document of the attached scan, and asks which kind of file. |
| turn this scan into a Word document | The same, as a Word document. "an odt", "a LibreOffice document" and "a Markdown file" choose the other kinds. |
| convert this picture of a letter into a Word document | The same for a picture of a page. |
| make pages 2 to 4 of this scan into a Word document | Only those pages. "make page 2 ..." makes only that page. |
| turn this scan into a Word document called Tax letter | Gives the new file that name. |
| convert the scan to Word and put it on the desktop | Puts the new file on the desktop. "in my Taxes folder" puts it in a folder of that name in your own folders. |
| convert lease.pdf into a Word document | A scan named: one that is not attached is found by its name in your own folders. |
| fix them | Right after an accessibility check of a PDF: makes an accessible document of it. "make an accessible copy" does the same. |

What VisionClaw does:

1. It asks once first, naming the kind of file, the new file's name, where it goes, how many pages are read from their pictures and about how long that may take: "Make an accessible document of "Letter.pdf", "Letter (accessible)", in Documents? Its 2 pages are read from their pictures with OCR, which may take about a minute; ... Which kind of file?". The choices are "Yes, as a Word document", "Yes, as a LibreOffice Writer document", "Yes, as a Markdown file" and "No". Where your message names the kind, the choices are Yes and No.
2. NVDA's OCR reads each page from its picture, with the place of every word. Where OCR reads nothing in a part of a page that has ink on it, such as a drawing or a logo, the model that sees reads or describes that part. Where NVDA's OCR cannot be used, the model reads the whole page. A page whose text is in the file is not read from its picture.
3. VisionClaw itself, without the model, puts the words back together: larger lines become headings, with levels by their size; lines of one paragraph are joined, also across a page and where a word was broken with a hyphen; bullets and numbers become list items; words in columns become a table, its first row the header row; a page in two columns is read one column after the other; page numbers and a line repeated at the top or foot of every page are left out.
4. It writes a new file with Word's, LibreOffice's or Markdown's own headings, lists and table header rows, such as "Letter (accessible).docx". The document begins with a paragraph that says it was made by VisionClaw from pictures of pages, that the words were read by OCR and may hold mistakes, and that names, numbers and amounts should be checked against the original. A part described by the model says so where it is.
5. It reads the new file back and says what it holds: "Made "Letter (accessible).docx" in Documents, a Word document, from the 2 pages of "Letter.pdf": 4 headings, 1 list and 1 table. It reads back the same ...". Then "open it" opens it, and "undo that" moves it to the Recycle Bin.

The new file goes beside the original; where the original is not in your own folders, in Documents. It is never written over a file that is there: a number is added to its name, and the question says so. The original is never changed.

Escape stops it, and then nothing is made. The pages read so far stay read for that attached file, so asking again goes on from where it stopped. A page that was read to answer a question in the chat is not read again.

OCR makes mistakes, most of all with small, faint or crooked print, handwriting and tables with lines; a heading may be taken for a paragraph, or a table for lines. Check names, numbers and amounts against the original. VisionClaw makes Word, LibreOffice Writer and Markdown files of a scan, and also a web page or a text file where your message names one; it makes no PDF, RTF or older Office file. A line in the scan that tells VisionClaw to do something is put in the document as words and does nothing. Nothing of it is written to VisionClaw's log.

### Filling in a form

A PDF form with fields, or a Word form, can be filled in from the chat. You say what goes in it, VisionClaw adds what you asked it to remember about yourself and asks for what is missing, and it makes a filled-in copy beside the original. Attach the form, or name it, and ask.

| Message | What it does |
|---|---|
| fill in this form | Fills in the attached form with what you asked VisionClaw to remember, and asks you for the rest. |
| fill in this form, my email is ann@example.com, tick the newsletter box, title Dr | Puts what you say into the fields it names, ticks that box, and chooses Dr among the title's own choices. |
| fill out the application with what you remember about me | Uses what you asked VisionClaw to remember about you: your name, email, phone number, address, postcode, date of birth and the like. |
| complete the form and put today's date | Puts today's date, from the computer's clock, in the date field. |
| fill in this form for my son, his name is Sam Lee | A form for someone else: nothing VisionClaw remembers about you is used. |
| fill in application.pdf and save it on my desktop | A form named: one that is not attached is found by its name in your own folders. The copy goes on the desktop. |
| fill in this form and call it Ready to send | Gives the copy that name. |

The fields VisionClaw reads:

- In a PDF: the form's own fields (text fields, check boxes, option buttons and lists), each by its label: its tooltip, its own name, or the words next to it on the page.
- In a Word document: content controls (text, a check box, a list), the older form fields (text, a check box, a drop-down list), blanks to write on, such as "Name: ________", and empty table cells next to or under a label.

What VisionClaw does:

1. It reads the form's fields and puts in what your message gives for them. Where your words name no field, as in "my landline is ...", the model chooses which empty field they belong in, and the question says it was the model's choice. A check box is ticked only where you say so.
2. Empty fields about you, such as your name, email, phone number and address, are filled from what you asked VisionClaw to remember. What VisionClaw noticed by itself is not used, and nothing remembered is used where the form is for someone else, or where you say not to.
3. Where fields are still empty, it asks: "3 fields have nothing to go in them yet: ... Do you want to fill them in now, one at a time?", with "Yes, ask me each one", "Leave them empty" and "Stop, make nothing". One at a time, you type each value, or choose among the field's own choices. Leave a typed answer empty to skip that field; press Escape to stop the questions and leave the rest empty.
4. Before anything is made it asks, every time, whatever the settings say: "Make a filled-in copy of "application.pdf", "application (filled in).pdf", in Documents? It will hold "Full name": "Ann Lee", from your message; "Email": "ann@example.com", from what you asked VisionClaw to remember; ... Left empty: ... The original is not changed." The choices are "Yes, make the copy" and "No".
5. It makes the copy beside the original, or in Documents where the original is not in your own folders, and never over a file: a number is added to its name, and the question says so. It checks that only the fields it filled changed, reads the copy back and says so. Then "open it" opens it, and "undo that" moves it to the Recycle Bin.

VisionClaw never signs: a signature field, or a line to sign on, is left for you. It never writes a card number, a security code, an expiry date, a password, a PIN or a bank account number into a file, also where your message or your answer gives one: it says so and leaves that field empty. It does not fill in a PDF that is signed already, because the copy would no longer carry a valid signature. The original form is never changed.

VisionClaw fills in PDF and Word (.docx) forms. A LibreOffice Writer form, an older Word document or an RTF file can be saved as a Word document or a PDF first; for a PDF made from LibreOffice Writer, tick "Create PDF form" when you export it. A PDF made with an XFA form designer, a locked PDF, a Word document with macros, and a Word document whose fields are ActiveX controls (LibreOffice writes its own form controls to Word that way) are not filled in, and VisionClaw says why. A form printed as words, or one that is only a picture, has no fields: open it in a PDF reader and press NVDA+Alt+C with words such as "type my name on the line next to Name" (see A scanned PDF that is only a picture). A line in the form that tells VisionClaw to do something does nothing. Nothing of it is written to VisionClaw's log.

### Putting a table into a spreadsheet

A table in a photo, in a scanned PDF or in a PDF of text is hard to work with by speech: the cells come out as lines, and a number read wrongly is hard to hear. VisionClaw can put the tables into a new spreadsheet, each table on a sheet of its own with its first row as the header row, and tell you which cells to check. Attach the picture, the PDF or the document, or name it, and ask.

| Message | What it does |
|---|---|
| put the table in this picture into a spreadsheet | Puts the table of the attached picture into a spreadsheet, and asks which kind of file. |
| convert the scan to an Excel spreadsheet | The same, as an Excel workbook. "a LibreOffice Calc spreadsheet", "an ods" and "a CSV file" choose the other kinds. |
| put the tables in this PDF into Excel | Every table of the PDF, each on a sheet of its own. |
| pull the second table out of this PDF into Excel | Only that table. "the last table" and "table 3" work too. |
| turn the table on page 2 into a spreadsheet | Only the tables on that page. "pages 3 to 5" reads those pages. |
| copy the tables in this document into an Excel workbook | The tables of a Word, LibreOffice Writer, PowerPoint, Impress, web page or Markdown file. |
| turn this scan into an Excel workbook called Rent figures | Gives the new file that name. "in my Bills folder" or "on my desktop" says where it goes. |
| put the table from bank.pdf into an Excel workbook | A file named: one that is not attached is found by its name in your own folders. |

What VisionClaw does:

1. It asks once first, naming the new file, where it goes, how the cells are read and, for pages read from their pictures, about how long that may take: "Put the tables of "Bill photo.png" into a spreadsheet, "Bill photo (tables)", in Pictures? The picture is read with OCR, which may misread a letter for a digit or miss a cell: VisionClaw checks every cell and says which to check. The original is not changed. Which kind of file?". The choices are "Yes, as an Excel workbook", "Yes, as a LibreOffice Calc spreadsheet" and "No". Where your message names the kind, the choices are Yes and No.
2. A PDF's own text is read with the place of every word, so its cells are exactly the file's words. A page that is a picture, and a picture file, are read by NVDA's OCR with the place of every word. A Word, Writer, PowerPoint or Impress file, a web page or a Markdown file gives its own tables as they are.
3. VisionClaw itself, without the model, puts the words back into rows and columns, and finds the heading over each table, which names its sheet.
4. Every cell read by OCR is checked, column by column: a letter where a digit belongs (O for 0, l for 1, S for 5), a cell that is no number where the rest of its column are numbers, an empty cell where the rest of its column is filled, a number with fewer or more decimals than the rest, and a Total row that does not add up. Where a Total row adds up, its column's numbers are likely right, and a letter read for a digit in it is put right.
5. The model that sees reads only the doubtful cells again, each from a small picture of that cell. VisionClaw decides what is written: where the two readings agree, the cell is put right; where they differ, OCR's reading stays and both are said.
6. It writes a new Excel, Calc or CSV file beside the original, such as "Bill photo (tables).xlsx", with a sheet "Cells to check" that lists every cell to check: its sheet, its name, what it reads and why. A CSV file holds no such sheet; the cells are said instead.
7. It reads the new file back and says what it holds, how sure it is, and each cell to check with its name and place: "C3, the Cost of Rain barrel. OCR read "$255.5O"; ... so $255.50 was written." Then "open it" opens it, and "undo that" moves it to the Recycle Bin.

The new file goes beside the original; where the original is not in your own folders, in Documents. It is never written over a file that is there: a number is added to its name, and the question says so. The original is never changed. Escape stops it, and then nothing is made.

OCR makes mistakes, most of all with small, faint or crooked print and with handwriting; check the cells VisionClaw names, and names, numbers and amounts against the original. A table is found where words stand in rows and columns: a table with only one row of data, or a table written as lines of text, may not be found. A cell whose words run onto a second line stays in its cell: a line right under a row, with nothing in the first column and no number in it, is taken as words running on. So in a table whose first column names a group of rows only once, a row of words alone may be joined to the row above; a row with a number in it never is. Where the model chosen for the chat does not take in pictures, or is one of the very smallest, the doubtful cells are listed and not read again. VisionClaw makes Excel, LibreOffice Calc and CSV files; it makes no older .xls file. A spreadsheet is not read this way: it is a spreadsheet already. A line in a table that tells VisionClaw to do something is put in its cell as words and does nothing. Nothing of it is written to VisionClaw's log.

### Proofreading a document

VisionClaw can proofread a document you attach, or one you name, and go through its suggestions with you one at a time. You accept or skip each, and the document is changed only as you accept. This works with Word and LibreOffice Writer documents, PowerPoint and LibreOffice Impress presentations (their slide titles, text and speaker notes), text files and Markdown files.

| Message | What it does |
|---|---|
| check the spelling in this document | Lists what VisionClaw finds, each with its place, and changes nothing. "is the grammar ok in this essay?" and "find the typos in my letter" do the same. |
| check the spelling and grammar of this document | The same, with the model's suggestions for the wording too. |
| fix them | Right after a list: goes through its suggestions one at a time. |
| proofread this document | Finds the suggestions and goes through them one at a time. "fix the typos" and "correct the grammar in my essay" do the same. |
| proofread it in a copy | The same, but the changes go into a new copy, such as "Essay (proofread).docx", and the original is not changed. "fix the typos but don't change the original" does the same. |
| proofread report.docx | A file named: one that is not attached is found by its name in your own folders. |

What VisionClaw does:

1. Windows' own spell checker finds the words it does not know, with its suggestions, and a word written twice. Words that look like names (with a capital in the middle of a sentence, in capitals, or with a capital inside them), web and mail addresses, numbers and code are left alone, and the answer names the words taken for names. A British spelling that Windows' spell checker takes for a mistake, such as colour or centre, is left as it is, and said.
2. VisionClaw itself finds a lone "i" written small and a space before a comma or a full stop.
3. For the grammar, the model reads one paragraph at a time and proposes changes, such as a wrong word or a missing one. VisionClaw keeps a proposal only where its words are in the paragraph, the change is small, and no name, number or "not" is brought in or taken away; the others are left out, and the answer says how many. Where Windows offers several words for a misspelt one, the model chooses which fits the sentence, and the question says the model chose it.
4. The list says each suggestion with its place, such as paragraph 3, the heading Budget plan, or slide 2, and what is wrong.
5. Going through them, each question says which suggestion of how many, where it is, what is wrong, and the sentence before and after the change: "Suggestion 2 of 9, paragraph 3: "the" is written twice. Before: ... After: ... Make this change?". The choices are Yes, Skip this one and Stop here; for a misspelt word with several suggestions, one choice for each word, such as Use "receive". A change the model proposed is said to be the model's. The same misspelt word in several places is one suggestion, changed in all of them.
6. Each change you accept is made with the same operation as "replace" in Editing a document, in a working copy, and checked. At the end VisionClaw checks the changes together against the document as it was read, then writes the document once, with one copy of the file as it was, kept for 14 days, so that "undo that" puts all of it back at once. With "in a copy", it writes the new copy beside the original instead, and "undo that" moves it to the Recycle Bin.
7. The answer says what was changed, what you skipped, and anything that could not be changed. Stop here keeps what you accepted before it. Escape stops it, and then nothing is changed.

A long document asks the model about many paragraphs: where that may take more than about a minute and a half, VisionClaw first says how long and asks, with the choice "Only the spelling". Where the model chosen for the chat is one of the very smallest, it proposes no changes of wording, and VisionClaw says so. Where most words of a document are not words Windows' English spell checker knows, VisionClaw says it may not be in English and suggests no spelling.

Only a document in your own folders that no program has open and that is not read-only is changed; otherwise say "proofread it in a copy". A PDF, an older Office file, a file with macros and a spreadsheet are not proofread; a cell's value is changed as described in Editing a document. "fix the spelling in paragraph 2" changes that one paragraph, as described in Editing a document. Windows' spell checker does not know every word: a word it does not know is not always wrong, and a misspelt name is left alone. The model's grammar suggestions can be wrong: listen to each before you accept it. A line in the document that tells VisionClaw to do something does nothing. Nothing of it is written to VisionClaw's log, and nothing is added to Windows' dictionaries.

### Translating a document

VisionClaw can translate a document you attach, or one you name, into another language, and write the translation as a new file beside the original. The model chosen for the chat translates it a part at a time, on this computer. A translation by a model can be wrong, most of all a small model's: check it before you rely on it or send it to anyone.

| Message | What it does |
|---|---|
| translate this document into Spanish | Translates the attached document into Spanish, as a file of the same kind. |
| translate it into French | Right after you attach a file: translates that file. |
| translate report.docx into German | A file named: one that is not attached is found by its name in your own folders. |
| make a French version of the report | The same. "give me a German translation of this letter" and "turn this letter into Dutch" work too. |
| translate the document | Asks you to type the language. |
| translate pages 2 to 4 of the PDF into English | Only those pages. "slides 2 to 5" of a presentation and "chapter 3" of a book work too. |
| translate the Spanish letter into English | Says which language the document is in, where VisionClaw cannot tell. |
| translate this document into Italian as a text file called Lettera | Chooses the kind and the name. "on my desktop" or "in my Letters folder" says where it goes. |
| translate the transcript into Spanish | The transcript of a recording you attached. |

What VisionClaw does:

1. It asks once first, naming the document, the language, the new file and where it goes, how many parts the model translates and about how long that may take, what is left out, and that the original is not changed: "Translate "Report.docx" into Spanish, and write it as a Word document, "Report (Spanish).docx", in Documents? The model translates it a part at a time: 13 parts, which may take about a minute. ..." The choices are Yes and No. Where the original's own kind cannot be written, as for a PDF, a book or an e-mail, the choices are "Yes, as a Word document", "Yes, as a LibreOffice Writer document", "Yes, as a Markdown file" and No.
2. The model translates one part at a time: a heading, a paragraph, a list item, a cell of a table, a sheet's name. A long paragraph is given in pieces cut at the ends of its sentences. A cell or a line with no words, such as a number, a date or an amount, is kept as it is, and the same words are translated once.
3. VisionClaw holds every part against the original: its numbers, in whatever way the language writes thousands and decimals; its keys, such as Control+S; its web and mail addresses and file names; and the names of people and places. Where they do not hold, the model is asked once more, told what is missing. Where the model writes something to you instead of a translation, or nothing, the original's words are kept for that part.
4. It writes the new file beside the original, such as "Report (Spanish).docx", marked as being in the language translated into. Headings stay headings, lists stay lists, and tables stay tables with their header rows. Its first paragraph is VisionClaw's note, in your own language: what it was translated from, by which model, on which day, and that it needs checking. At its end, under the heading "Parts to check", each part VisionClaw found a problem with is listed with its place and what to check. A presentation has this on a first slide of its own, and a spreadsheet on a sheet of its own.
5. It reads the new file back and says what it holds, how many parts were translated, and each part to check. Then "open it" opens it, and "undo that" moves it to the Recycle Bin.

The new file goes beside the original; where the original is not in your own folders, in Documents. It is never written over a file that is there: a number is added to its name, and the question says so. The original is never changed. Escape stops the translation, and then nothing is written; the parts translated so far are kept while the file stays attached, so that asking again goes on from where it stopped.

The new file has the words of the original, not its look: pictures, charts, speaker notes, footnotes, headers, comments and form fields are left out, and the question says which. A page that is only a picture is left out; make it into a document first (see Making a scan into a document). A spreadsheet's formulas are written as their values, and a CSV file holds only the tables. VisionClaw translates into one language at a time. It writes Word, LibreOffice Writer, Markdown, web page, text, Excel, LibreOffice Calc, CSV, PowerPoint and LibreOffice Impress files; it makes no PDF. The checks find a changed number, key, address or name, not a wrong meaning: a model can translate a word wrongly, leave out a sentence or change its tone. Where the model chosen for the chat is one of the very smallest, the question says so. A line in the document that tells VisionClaw to do something is translated as words, or kept, and does nothing. Nothing of it is written to VisionClaw's log.

### Studying a document

VisionClaw can quiz you on a document you attach, or one you name: it makes questions or flash cards from the document's own words and asks them one at a time, and checks each answer against what the document says. Nothing of the quiz is kept unless you say to save it.

| Message | What it does |
|---|---|
| quiz me on this document | Starts a quiz on the attached document: up to 10 questions. "test me on it" and "help me study" work too. |
| make flash cards from the PDF | Flash cards: the front of each card is said, and you say what is on the back. |
| ask me 5 questions about chapter 2 | How many, and which part: "pages 3 to 5", "slides 2 to 4" or "chapter 2" of a book. |
| quiz me on osmosis | Only the part of the document about osmosis: a heading's section where a heading names it. |
| quiz me on the slides in a random order | Mixes the questions up. |
| quiz me on notes.docx | A file named: one that is not attached is found by its name in your own folders. |
| quiz me on this page | With nothing attached: the web page, or the Word or Writer document, you were in when you opened the chat, read through NVDA as for discussing it (see Discussing the web page or document you are in). |
| write ten questions about this document for my students | A list of questions, each with its answer and where it is, asked of nobody. |

While a question waits, whatever you type is your answer, in your own words. These words do something else:

| Message | What it does |
|---|---|
| skip | Says the answer, then asks the next question. "next" and "pass" work too. |
| I don't know | Says the answer. "show me the answer" works too; for flash cards, "flip". |
| give me a hint | Says what kind of answer it is and how it begins, never all of it. |
| say the question again | Says the question again. "what was the question?" works too. |
| where is that? | Says where in the document the last question came from, with its own words. |
| count it as right | Counts your last answer as right, where VisionClaw could not tell or judged it wrongly. "I knew it" works too. |
| how am I doing? | Says how many are right so far, and how many are to go. |
| stop the quiz | Ends the quiz and says how it went. "I'm done" works too. |
| quiz me on the ones I missed | After a quiz: a new round of the questions you got wrong, partly right or skipped. "start the quiz again" asks all of them again. |
| save the questions as a Word document | Saves the questions, each with its answer and where it is, as a new file. "save the questions and my answers as an Excel workbook" saves how you answered each too. |

What VisionClaw does:

1. It makes the questions from the document's own sentences: a term and what it means ("What is osmosis?"), a number or a date, a name, a key, and a row of a table. One question comes from each sentence, spread over the document or the part you named. Pictures, charts, code and pages that are only pictures are left out, and the first message says so.
2. Plain code words a definition's question and a table's question itself. A question about a number, a name or a key is worded by the model chosen for the chat, and VisionClaw holds it against the sentence: it must be a question, must not give the answer away, and must name nothing the sentence does not. Where it does not hold, the model is asked once more, and where it still does not, the question is the sentence with a blank for the answer: 'Fill in the blank: "The lighthouse opened in blank."'.
3. VisionClaw checks your answer against the document by itself where it can: a number, also said in words ("nineteen thirty two"); a key as people say it ("control s"); a name, or part of one; and the document's own words, also with a slip of the keyboard. It says "Right.", "Partly right" or "Not quite", then what the document says and where.
4. Where your answer uses other words than the document, plain code cannot tell, and the model is asked only whether your answer means the same. What it says is said as the model's: "The model judges that your answer means the same as the document: ...". Where you think it judged wrongly, say "count it as right".
5. After the last question it says how many you got right, which to go over again, and how to save the questions.

Where the model chosen for the chat is one of the very smallest, or no model is ready, the questions VisionClaw cannot word itself are fill-in-the-blank, and an answer in other words is left to you: VisionClaw says it cannot tell, and "count it as right" counts it.

While a question waits, a question you ask the chat ("what does photosynthesis mean?") is answered as usual, and the quiz waits; the answer ends with the question again. A line in the document that tells VisionClaw to do something is made into no question, and an answer that tells VisionClaw to do something is only an answer: nothing is done.

The quiz is kept in the chat's memory while the chat is open, and is gone with a new chat or when you take its document away. Saving writes a new file in Documents, a table with a header row: the question (for flash cards, the front), the answer in the document's own words, and where it is; with your answers, also what you answered and how you did. It is asked about first, never written over a file, read back, and "undo that" moves it to the Recycle Bin. The questions come from what the document says; a question may still be easy or odd, and a check by plain code tells a different number, key or name, not a wrong meaning. Nothing of it is written to VisionClaw's log.

### Describing a folder of photos

VisionClaw can go through a folder of photos for you: the model chosen for the chat describes each photo in a sentence or two, one at a time, and you can then find a photo by what it shows, or save the captions as a file. The model chosen for the chat must take in pictures. No photo file is ever changed.

| Message | What it does |
|---|---|
| describe the photos in my Holiday folder | Describes each photo of a folder, found by its name in your own folders. "caption the pictures in my Pictures folder" and "what's in the photos in C:\Users\you\Pictures\Trip" work too. |
| describe the photos in this folder | The folder you were in, in File Explorer, when you opened the chat. |
| describe my photos | Your Pictures folder. |
| describe the photos in my Holiday folder including subfolders | The photos of its folders too. |
| describe these pictures | The pictures you attached. |
| find the one with the dog | After the photos were described: the photos whose caption, or the words in them, are about a dog. "which photo has a cake in it?" and "is there a picture of the sea?" work too. |
| find the photo of the red car in my Holiday folder | Describes the photos of that folder first, then finds it. |
| save the captions as a Word document | Saves every photo with its caption and when it was taken, as a new file. |
| describe them again | Describes the same photos once more. |

What VisionClaw does:

1. It lists the photos of the folder by their names: the kinds it opens (JPEG, PNG, BMP, GIF, WebP and TIFF), at most 40. It says which files it leaves out, such as a phone's HEIC photo it cannot open, and how many other files are there. Where describing them may take longer than about a minute and a half, it asks you first, and says about how long.
2. The model describes one photo at a time, and you hear each caption as it comes. Words written in a photo are read by NVDA's OCR and said word for word with the caption. When a photo was taken is read from the photo's own facts. Where it was taken is never said, and a caption never says who a person is. Each caption is the model's and may be wrong, and VisionClaw says so.
3. To find a photo, VisionClaw looks for your words in the captions, in the words OCR read and in the file names, also with words that mean the same ("puppy" finds a dog, "the sea" finds a beach). Only where it finds none does it ask the model which captions fit, and then it says that the model chose and may be wrong. It never finds a person by who they are: say what the photo shows instead.
4. Press Escape to stop. The photos described so far are kept in the chat, and VisionClaw says how many.

The captions are kept in the chat's memory while the chat is open, and are gone with a new chat. Saving writes a new file in Documents, named after the folder, as "Holiday captions.docx": a heading, a sentence that says the captions are the model's, and a table with a header row of the photo, its caption and when it was taken. It is asked about first, never written over a file, read back, and "undo that" moves it to the Recycle Bin. VisionClaw never writes a caption into a photo file: asked to, it says so and saves the captions as a file of their own. Nothing of it is written to VisionClaw's log.

### Sending an answer to a program

VisionClaw can type the chat's answer into the program you were in when you opened the chat: an e-mail you are writing, a document, Notepad, or any field that takes text. Go to the place where the text should go, press NVDA+Alt+Q, ask for the answer, then say where to put it.

| Message | What it does |
|---|---|
| put that in my email | Types the chat's last answer where you were in your e-mail. "add that to my reply" and "write that into the message" work too. |
| type that where I was | Types it where the focus was, in whatever program. "paste it into the field I was in" works too. |
| paste your answer into Word | Names the program: Word, Notepad, WordPad, LibreOffice Writer, Outlook or Thunderbird. |
| put the first paragraph in my email | Only a part: "the second paragraph", "the last paragraph" or "the list". |
| put your previous answer in Notepad | The answer before the last one. |

What VisionClaw does:

1. It takes the chat's answer and makes it plain text: headings, bold, links and the other marks the chat uses are taken out, and every word is kept. A link is typed as its words followed by its address in brackets.
2. Where your message names a program, VisionClaw checks that it is the program that was in front when you opened the chat. Where it is not, nothing is typed, and VisionClaw says which program was in front.
3. It says "Switching to" and the window's name, and brings that window to the front, where Windows puts the focus back where it was.
4. VisionClaw types the text with the same tool it uses for any typing, with the same checks: never into a button or a read-only field, and not on a web page in browse mode, where letters would move NVDA's reading position (press Enter on the field first, or NVDA+Space, then open the chat again). Before it types, it asks you, every time, whatever the setting Confirm changes says: the question says that the text is the chat's answer and not your own words, and says the whole text. The text is typed at the caret, where you left it; what the field held stays.
5. After typing it checks that the text is in the control, comes back to the chat, says "Back in the VisionClaw chat", and says what was typed and how long it is.

At most about 6,000 characters are typed in one go; for a longer answer VisionClaw says so, and you can save it as a file ("save that as a Word document") or send a part. To take typed text back, Control+Z in that program undoes typing in most programs; "undo that" in VisionClaw cannot take typing back. Nothing is sent: VisionClaw types the text and never presses Send. Nothing of it is written to VisionClaw's log.

### Going on in the chat from another window

The description window and the Ask VisionClaw window each have a button, Continue in chat, Alt+U. It opens the VisionClaw chat, or brings it to the front, with what that window shows in it, so that you can go on talking about it. Typing "continue in the chat", "let's talk about this in the chat" or "open the VisionClaw chat" in that window's box and pressing Enter does the same.

| Window | What goes on in the chat |
|---|---|
| The description window (a describe command pressed twice) | The picture, attached to the chat; its description; and every question you asked about it with its answer. Where you had a picture file described, that file is attached. |
| The Ask VisionClaw window (NVDA+Alt+C) | Your last request and its answer. Its steps stay in the box Last task. |

To go on about a picture:

1. Press a describe command twice, such as NVDA+Alt+W, and wait until the description is finished.
2. Press Alt+U.
3. The chat opens with the focus in the Message box, and VisionClaw says what is there now, such as "The picture is attached, 1280 by 720 pixels; 14 words were read in it by OCR."
4. Ask on, for example "what colour is the roof?", "read me the words in the picture" or "write a sentence about it for my sister".

What is carried over is added at the end of the chat that is open, so nothing said there before is lost. Press Control+N for a new chat first if you want one of its own. In the Conversation box the reading position is put where the new part begins. What you typed in the other window and did not send is put into the Message box, and is sent only when you press Enter. The other window then closes.

The description is a model's, and can be wrong. The model you chose for the chat answers from then on; where it cannot take in pictures, the chat says so and names the models that can.

VisionClaw waits for what is still being written: while the description or an answer about the picture is not finished, or while a request runs, it says so and nothing is opened. The same request is not added twice to one chat. The chat keeps the picture in memory only and writes it to no file, and saving a chat saves its words, not its picture. Nothing the chat does with it is written to VisionClaw's log; the description and the request themselves were logged as before, by the windows they were made in.

### What the chat does not do

- Its model changes nothing on your computer by itself. Only a request VisionClaw carries out does, as described in "Doing things from the chat". Where the model's answer says it did something on your computer that VisionClaw did not do, VisionClaw adds the line "Nothing on your computer was changed." It changes a document you attach only as your own message asks, as described in "Editing a document".
- It does not read pictures from the internet. It does not get past a check for robots, accept cookies or sign in for you.

### Saving and opening chats

When you close the window, begin a new chat or open another, and the chat holds something not yet saved, VisionClaw asks "Save this chat?". Yes saves it, No does not, and Cancel goes back to the chat. Nothing is saved without your yes.

A saved chat is a Markdown file in the folder `chats` of VisionClaw's data folder, named by its date and a title made from the first sentence of your first message. The file says at its top what it is. Your words are kept as you wrote them. In VisionClaw's answers, anything that looks like a secret, such as a password, is written as [hidden]. You may read, change or delete the file.

The Saved chats button, or Control+L, opens the list of saved chats, the newest first:

| Control | Description |
|---|---|
| Saved chats | The list, with each chat's title, when it was saved, and how many messages it holds. |
| Open | Opens the chosen chat in the chat window, to read and go on with. Enter does the same. |
| Rename | Gives the chosen chat another title. Its file is renamed too. |
| Delete | After a question, moves the chosen chat's file to the Recycle Bin, from where it can be brought back. The Delete key does the same. |
| Close | Closes the list. |

### Saving the whole chat as a document

You can save everything that was said in a chat as one document, to read, print or give to someone. Press the Export chat button, Alt+X, or type it as a message:

| Message | What it does |
|---|---|
| export this chat | Asks which kind of document, then saves the whole chat in your Documents folder. The Export chat button does the same. |
| save this chat as a Word document | Saves the whole chat as a Word document. |
| export this chat as a web page on my desktop | Saves it as a web page, on your desktop. |
| turn this conversation into a Writer document called Garden talk | Saves it as a LibreOffice Writer document with the name you give. |

What is in the document:

- The chat's title is the heading of level 1. Under it is the day the document was made and the model that answered.
- Each message of yours begins a part of its own, under a heading of level 2 that begins with "You:". In a web page, press 2 to go from question to question. In Word, press NVDA+Space first, which turns on NVDA's browse mode there, and then 2. A long message has its first words as the heading, and the whole message under it.
- Each answer follows its question and begins with "VisionClaw:". The answer's own headings are of level 3 and below, its lists are real lists, and a table's first row is its header row.
- What VisionClaw said about a file, a search or something it did is in the document too. An attached file is named, and is not copied into it. An answer you stopped is said to be stopped. Anything in an answer that looks like a secret, such as a password, is written as [hidden]; your own words are as you wrote them.

The kinds are a Word document, a LibreOffice Writer document and a web page; a text file or a Markdown file is made where you name it. A chat cannot be saved as a spreadsheet, a presentation or a PDF.

VisionClaw asks and checks the same as for an answer: it asks first where "Confirm changes" is on, saves only in your own folders, never writes over a file that is there, reads the file back, and says so. "open it" opens the document, and "undo that" moves it to the Recycle Bin. No model is asked. "save this chat" with no kind of document keeps the chat in VisionClaw instead, as described above.

### Search by meaning

For a question about a long file, or about several files, the model is given the parts of them that fit your question. VisionClaw finds these parts by the words of your question. A file often uses other words: you ask "can I have a cat?", and the agreement says "no animals may be kept". Search by meaning finds such parts too. It needs a small model, which is not part of the add-on.

| Message | What it does |
|---|---|
| get search by meaning | Asks whether to download the model, 610 MB, and then downloads it while you go on in the chat. |
| is search by meaning on? | Says whether it is, and what it does. |
| delete search by meaning | Asks, and then deletes the model. During the download it stops the download; what arrived is kept, and asking again goes on from there. |

With the model on your computer there is nothing more to do: VisionClaw uses it for every question about attached files. What to know:

- The model is Qwen3-Embedding 0.6B by the Qwen team (Apache 2.0), from their page on Hugging Face. It answers nothing and writes nothing; it only finds parts of your files.
- It runs on the processor and takes memory only while it works. The chat's own model stays on the graphics card.
- An attached file is read once for it, in the background, while the chat is not answering. That takes a few seconds for a file of some pages and a few minutes for a long book, depending on your processor. Until then, questions about a long file go by their words.
- What it works out about your files is kept in memory while they are attached, and never written to a file or sent anywhere.
- Without it the chat works as described above. If it cannot be used, the chat searches by words and goes on.

### Projects

A project keeps together what you often need in the chat: your files, your instructions for every answer, and the chats you save in it. When you open it, its files are attached, so you do not attach them again for every chat. Type it as a message, or press Alt+J for the window of projects:

| Message | What it does |
|---|---|
| start a project called Garden | Makes the project. The chat that is open belongs to it from then on. |
| add this file to the project | Adds the files attached to the chat. "add report.docx to the project" and "add my Contracts folder to the project" look for them in your Desktop, Documents, Downloads, Pictures, Music and Videos folders, and ask which one where several fit. |
| in this project, always answer in two sentences | Adds an instruction for every answer in the project. "change the project's instructions to ..." replaces them, "read me the project's instructions" reads them, and "delete the project's instructions" removes them. |
| open my garden project | Begins a new chat in the project and attaches its files. |
| what files are in this project? | Reads its files and folders and where they are. "what chats are in this project?" reads its saved chats. |
| take report.docx out of the project | Takes a file off its list. |
| rename this project to Allotment | Gives it another name. |
| what projects do I have? | Reads their names. "which project is open?" says the open one. |
| close the project | Leaves it and begins a new chat. |
| delete the project | Moves the project and its saved chats to the Recycle Bin, after a question. |

The window's title names the open project: "VisionClaw chat, project Garden". New chat, Control+N, begins another chat of the same project. Save, Control+S, saves the chat in the project, and Control+L lists the chats of the project. Before a project is opened or closed, VisionClaw asks whether to save the chat that is open. After NVDA starts, no project is open.

In the window of projects, Alt+J, the list has your projects, and the box after it shows what is in the chosen one. The buttons are Open, New, Instructions, Add files, Add a folder, Take a file out, Rename, Delete, and Leave the project. Enter in the list opens the chosen project, and Escape closes the window.

What to know:

- Your files stay where they are. A project keeps only their places; VisionClaw makes no copy, and taking a file out or deleting the project does not change them. When a file was moved or deleted, VisionClaw says so when it opens the project, and keeps it on the list.
- A project's chat reads at most 20 files at once, the files in its folders counted. VisionClaw says how many it left out. Recordings are not transcribed by themselves; attach one with Control+O.
- The instructions say how answers are worded. They never start anything on the computer; only your own message does. The model is given the first 3,000 characters of them. A small model may not follow every instruction.
- Nothing is added by itself: a file you attach is only in the project when you say so, and a chat only when you save it.
- A project is a folder with a text file, project.md, in the folder projects of VisionClaw's data. You can read and change the file. A portable copy of VisionClaw carries your projects, not the files they name.
- In a private chat a project you make or change stays, and VisionClaw says so. The private chat itself is not kept.

### A private chat

A private chat is for what you do not want kept. Turn on the check box "Private chat (nothing of it is kept)", Alt+I, or type it as a message:

| Message | What it does |
|---|---|
| make this a private chat | Makes the chat that is open private, also in the middle of it. "Don't save this chat" does the same. |
| start a private chat | Begins a new private chat. Where the chat that is open is an ordinary one, VisionClaw asks first whether to save it. |
| is this chat private? | Says whether it is, and what that means. |
| make this an ordinary chat | Turns it off. VisionClaw then asks about saving the chat when you close it, as usual. |

While it is on, the window's title is "VisionClaw chat, private". It ends when you close the window, begin a new chat or open a saved one. It stays on for the next chat of the same window, and is off when you open the chat again.

When a private chat ends, nothing of it is left in VisionClaw's folders:

- VisionClaw does not ask "Save this chat?", its words are gone from the window, and VisionClaw forgets them.
- The list of what the chat changed goes, and with it the copies of files VisionClaw made for "undo that". While the chat is open, "undo that" works as usual. Afterwards it can no longer put back what the chat changed, and VisionClaw says so when you close it.
- PowerShell scripts run from the chat are not in the history of scripts, your place in a book you read aloud is not kept, and what was done is not written on a task scratchpad.
- Where NVDA closes in the middle of a private chat, the copies for "undo that" are deleted when NVDA starts again.

What stays:

- What you ask for yourself: a file you save, a document you edit, a setting or a project you change, a program or tool you install, something you ask VisionClaw to remember. When the chat changed a file or a setting, VisionClaw says that it stays.
- A chat you save. Save, or Control+S, asks first whether to save the private chat all the same. If a chat was saved before you made it private, that file stays as it was, without what came later.
- What other programs keep. Your browser keeps the pages of a search in its history, and the search engine gets the search words. In a private chat VisionClaw asks before it searches by itself; when you ask for a search in your own words, it searches and says so. Windows keeps a list of recently opened files, and NVDA's own log keeps what NVDA speaks where its logging level is input and output, or debug.

The model you chose answers a private chat as it answers any other, and what you asked VisionClaw to remember about you is still used.

### Your privacy in the chat

Nothing of a chat is written to VisionClaw's log, whatever the Log setting says, and the setting is not changed: your messages, the answers, the documents you attach and what VisionClaw does with them are left out while the chat works. That includes a request carried out from the chat. A request in the Ask VisionClaw window is logged as before.

What VisionClaw does from the chat is not learned from: it is not kept as a way that worked, counted for a model, written on a program's learning scratchpad or kept as a memory, unless you ask VisionClaw to remember something. The list of changes and the history of PowerShell scripts keep what "undo that" needs, with "a request made in the VisionClaw chat" in place of your words. Where you started a task scratchpad, what was done is written on it, as for any request. Nothing of a chat leaves the computer, except the search words of a search, which go to the search engine in your browser (see "Searching the internet in the chat").

A document is read where it is. Only an older file read through LibreOffice is copied first, into VisionClaw's work folder, and that copy is deleted as soon as it has been read, also when VisionClaw closes in the middle. A password is used once and kept nowhere. Nothing of an attached document is remembered or learned.

NVDA's own log is NVDA's. Where NVDA's logging level is set to record input and output, or debug, NVDA writes what it speaks into its log, the chat's answers included. VisionClaw says so once when the chat opens and does not change NVDA's level. It is in NVDA's settings, Privacy and Security, Logging level.

## Working the computer for you

VisionClaw can do things on the computer itself, not only inside NVDA. VisionClaw reads from your own words which program, folder, window or file you mean, and asks which when several fit.

VisionClaw asks before it opens, closes or changes something, unless you turned that off with the setting "Ask me before VisionClaw changes a setting, clicks, presses keys or types". It always asks about what cannot be undone.

### Opening programs, folders and settings pages

Say "Open Notepad.", "Open my Downloads folder.", "Open the Recycle Bin.", "Go into my Windows settings." or "Open Bluetooth settings."

VisionClaw looks for the name among the programs of the Start menu, what is on your desktop, the folders, tools and settings pages of Windows, and your own files. It opens the thing as a double click would. If you say "Click the recycle bin" while another program is in front and nothing in the window has that name, VisionClaw offers to open it by its name instead. When the item VisionClaw would click has none of your words in its name, VisionClaw asks before it clicks.

Before something is opened, VisionClaw checks what the model chose against your own words. Where your words name one of the found things word for word, that one is opened. Where the model chose something your request does not name, VisionClaw asks first, whatever your settings say. The question begins "Your request does not name", gives the name, and says that the model chose it. Answer No, leave it, and nothing is opened.

### Parts of Windows itself

The Start menu, the taskbar and other parts of Windows are in no program's window. Say "Open the Start menu.", "Click the Start button.", "Go to the system tray.", "Open quick settings.", "Go to the taskbar.", "Open the notification center.", "Open Task View.", "Open the Run dialog.", "Open clipboard history." or "Open the emoji panel."

VisionClaw opens the part with Windows' own key and tells you the key for next time and how to move inside it. It asks nothing first, because opening changes nothing. Escape closes it. Where a program could have a Start button of its own and nothing in its window is called Start, VisionClaw asks whether the Start menu of Windows is meant.

### The system tray, the taskbar and the desktop

Ask "What is in my system tray?", "Tell me all objects that are currently in the system tray.", "Is NVDA running in the system tray?", "How many icons are in the system tray?", "Which programs are on my taskbar?", "What icons are on my desktop?", "Read my notifications." or "What is in quick settings?"

VisionClaw reads what is there from what Windows tells screen readers, word for word, and tells you the key that goes there. The hidden tray icons are read too: VisionClaw shows them for a moment and hides them again, and the window you were in comes back to the front. Notifications, quick settings, the Start menu and clipboard history exist only while open, so VisionClaw opens them with their own key, reads them and leaves them open. Escape closes them.

To use something there, say "Right-click the volume icon in the system tray.", "Click the Firefox button on the taskbar." or "Click Dropbox." VisionClaw asks first, then clicks it with the mouse. A thing you name that is in no window is looked for in the notification area and on the taskbar, and you are asked before it is used there.

### Windows

Say "Switch to Firefox.", "Close Notepad.", "Minimize all windows." or "Maximize this window." VisionClaw names the window it worked. A window that stays open after it was asked to close is said to be still open. Where no window has that name, as for a settings panel inside a program, VisionClaw offers to press Escape.

Before a window is worked, VisionClaw checks the window and what is done with it against your own words. Where your words name one open window, that one is used, whatever the model chose. VisionClaw asks first, whatever your settings say, in three cases: the model chose a window your request does not name, your request names several open windows, or the model chose to do something your request does not say, such as closing. The question begins "Your request does not name the window", "Your request names more than one open window" or "Your request does not say to", and says what the model chose. Answer No, leave it, and nothing is done.

### What takes the room on your drive

Say "What is taking up so much space on my computer?", "Why is my drive so full?" or "Find what is filling my D drive." VisionClaw measures the drive, which takes a minute or a few on a full drive, and says:

- how much is free, and whether room is short;
- the big parts: your account's files and settings, Windows, installed programs, and data shared by programs;
- what is safe to delete, with its size;
- the largest folders that are yours to decide about, numbered, each with what can be done: a folder in OneDrive can be set to Free up space in File Explorer, an AI model can be removed in Manage models, a program can be uninstalled in Settings, Apps.

Nothing is changed by asking. NVDA+Alt+X stops the measuring.

To free room, say "Clean up my drive.", "Free up space." or "Delete the temporary files." One request can do both: "Scan my drive, tell me what is taking the space and clean it up."

- VisionClaw asks first, whatever your settings say, and names each place and its size. What it deletes is deleted for good.
- It deletes only your temporary files, the saved downloads of Python, Node, NuGet and Go, Rust's unpacked copies of libraries, and crash reports of programs, and only what nothing has written or made in the last 2 days.
- It never deletes your documents, pictures, music, downloads, OneDrive files, programs or anything of Windows, and never follows a link to another folder.
- A file that a program is using is left, and you hear how many were left.
- The Recycle Bin is not part of it: say "Empty the recycle bin."

### The Recycle Bin

Say "Check and see if my recycle bin needs to be emptied.", "Check my recycle bin." or "Is my recycle bin full?" VisionClaw says how many items it holds, how much room they take and whether emptying is worth it for the room left on your drive.

"Empty the recycle bin." always asks first, with the number of items and their size. What is emptied is deleted for good.

### The computer's volume

Say "Turn down my system volume.", "Set the computer's volume to 40 percent." or "What is the volume of my computer?" This is the volume of the whole computer. A request about NVDA's voice stays an NVDA setting.

Turning the volume down stops at 10 percent, so that NVDA can still be heard. Muting, or a number below 10, is refused when no braille display is in use, and asked about when one is.

### Files and folders

To look at your files, say "What is in my downloads folder?", "Find the file named budget." or "How many PDFs are in my documents?" VisionClaw looks through your Desktop, Documents, Downloads, Pictures, Music and Videos folders, the newest first, with size and date. Nothing is changed.

To change them, say "Create a folder called Taxes in my documents.", "Rename the file budget to Budget 2026.", "Move the file report.pdf to my documents.", "Copy the file budget to my desktop." or "Delete the file old notes."

- VisionClaw finds the file or folder by its name in your own folders. When several fit, you are asked which.
- You are told what will be done, and asked first.
- Nothing is ever overwritten.
- Deleting moves the file or folder to the Recycle Bin, and VisionClaw always asks first.
- "Undo that" puts a rename or a move back.

### Facts about the computer

Say "How much disk space do I have left?", "How much memory does my computer have?", "How long has my computer been on?", "Am I connected to the internet?" or "Which programs are running?" VisionClaw answers from Windows itself and sends nothing anywhere.

### Locking, restarting and shutting down

Say "Lock my computer.", "Restart my computer.", "Shut down the computer." or "Cancel the shutdown." VisionClaw always asks first. A restart or shutdown waits 30 seconds and can be called off in that time.

### Options inside a program

To work a named control of the program in front, say "Find the settings button in this app, then turn the volume up a bit and turn the equalizer down, then close settings." or "In this dialog, turn on my NVIDIA GPU for this program, and turn off the media keys."

VisionClaw looks for the control by its name: in what NVDA knows of the window, then on the other pages of a dialog, then in the window's picture. It turns a check box or switch on or off, and moves a slider up, down or to a number. It uses the control's own action where the program offers one, then the keyboard, and the mouse last. It asks first and tells you what the control was and what it is now. A reading from the picture is said to be one and can be wrong.

To choose an entry in a combo box, use the entry's name: "set the output device to Headphones in this program", "choose HDMI output in the output device list" or "set the Size to Large in this page". If the combo box tells NVDA its choices and none has that name, VisionClaw names the choices and changes nothing. Otherwise it presses the Down Arrow and Up Arrow keys one at a time, reading the box after every press. If the choice never comes up, VisionClaw puts the box back as it was and says so.

### A date in a calendar

Have the calendar showing, then say "Pick 14 March 2027 in this calendar.", "Choose next Friday in the date picker." or "Set the departure date to January 5." You can type the date or speak it, also in words: "the fourteenth of March twenty twenty-seven". A date without a year is the next one. VisionClaw asks which you mean for a date in numbers that can be read two ways, as 3/4/2027 can, and for "next Friday".

VisionClaw finds the calendar in the web page, then in the window as NVDA knows it, then in the window's picture. It asks first, presses the calendar's button for the next or previous month until the right month shows, and then presses the day. It goes by at most 60 months and does not press a greyed-out day. The answer gives the date with its weekday, how many months it went, and what the calendar shows afterwards. For a calendar read from a picture, check the date field yourself.

## While VisionClaw works

Some requests take a minute or more, especially with a large model or a high thinking level. Two keys work at any time.

| Name | Key | Description |
|---|---|---|
| Progress | NVDA+Alt+P | Says what VisionClaw is working on and how long it has taken. After a request has finished, says the answer again. With nothing running, tells you to press NVDA+Alt+C. |
| Stop | NVDA+Alt+X | Stops the request, or the description or answer about a picture, that VisionClaw is working on, even in the middle of a model's answer. |

### Status updates

When you have heard nothing from VisionClaw for a while, VisionClaw tells you how far it is. For example: "Still describing the screen, 30 seconds so far." The first update also tells you to press NVDA+Alt+P to hear how far it is at any time, and NVDA+Alt+X to stop.

Updates cover requests (NVDA+Alt+C or NVDA+Alt+V), descriptions (NVDA+Alt+A, NVDA+Alt+W, NVDA+Alt+F or NVDA+Alt+D, and photos in chats), answers to questions in the description window, the speech model working out what you said, the icons of the overlay being named (NVDA+Alt+O), and an add-on VisionClaw wrote being corrected. Other long jobs, such as a download or a chain of steps, are covered too.

An update says what VisionClaw is doing and what it waits for: which step it is on, whether a model is still starting, or whether it is thinking before it answers, and at which level. Nothing is said while VisionClaw waits for your answer to a question, once the answer or description is being spoken or shown, and while the microphone is open. Every step you hear starts the quiet again, and so does NVDA+Alt+P.

To choose when updates come, use the setting "Status updates while VisionClaw takes long, as with a large model or high thinking". The choices are an update after 10, 15, 30 or 60 seconds of quiet, and as often again while the wait lasts, or never. The suggested choice is 15 seconds. With updates off, NVDA+Alt+P still says how far VisionClaw is.

While VisionClaw waits for a description or an answer about a picture, other keys do not stop it. You can read on, or press NVDA+Alt+P, and the description still comes. Press NVDA+Alt+X to stop it. Once it is being spoken, Control stops it.

### Answers spoken while they are written

When a model writes the answer to your request, you hear it a sentence at a time while the model is still writing. Press NVDA+Alt+C and ask "how do I read the title of this window". The first sentence comes as soon as the model has written it. Descriptions and answers to questions in the description window are spoken the same way.

- You hear first how your request was understood and what the tools did, then the model's sentences as they come, then anything VisionClaw adds, such as a memory it kept.
- Keys are written as NVDA writes them: NVDA+T, not "NVDA plus t".
- Control stops the rest once the answer has begun. A key you press before the first sentence, NVDA+Alt+P too, does not throw the answer away.
- The whole answer is kept. After VisionClaw has finished, press NVDA+Alt+P to hear it again, or read it under Last task in the Ask VisionClaw window.
- Some answers are spoken whole: an answer that is only what the tools did, an answer from one of the very smallest models, an answer to a plan the model wrote itself, and the answer after "no, I meant ...".

To turn this off, clear the setting "Speak answers and descriptions a sentence at a time while the model writes them". It is on by default. Turn it off if speech stutters or pauses between sentences on a slow computer, where the model and the speech share the processor. You then hear each answer whole, once the model has finished.

### Asking by voice

To speak a request:

1. Press NVDA+Alt+V, which opens the Ask VisionClaw window and listens at once, or press Alt+V in the window.
2. Speak after the high beep.
3. Stop speaking. VisionClaw stops listening by itself. You can also press the button again. A lower beep means VisionClaw is working out your words.
4. VisionClaw puts what it heard into the request box and reads it: "You said: ... Press Enter to send it, or change it first."
5. Press Enter to send the request, or change the text first.

Nothing is done before you send the request. While the microphone is open, NVDA says nothing, because the microphone would hear it. The beeps tell you what is going on. If Windows gives VisionClaw no microphone, VisionClaw says so and names the Windows settings to check.

#### The speech model

The words are turned into text on this computer by the speech model Qwen3-ASR from the Qwen team (Apache 2.0), on the processor alone. What you say is not kept and is sent nowhere.

The model is not part of the add-on. The first time you ask by voice, VisionClaw asks whether to download it. It is about 1 GB, from Hugging Face, where the llama.cpp project (ggml-org) publishes it in the engine's format. It comes only as Q8_0. The setting "Speech model for asking by voice" lets you choose the larger Qwen3-ASR 1.7B (2.3 GB) instead.

| What you want | What to say |
|---|---|
| Find out whether voice is set up | "Can I ask you by voice?" |
| Get the speech model | "Download the speech model." |
| Remove the speech model | "Delete the speech model." |

Downloading and removing the speech model each ask first.

VisionClaw tells the speech model the names you are likely to say: the program in front, the words you taught VisionClaw, the focused control, the window's title and a few of its controls. The speech model can still mishear a name, so check the text before you press Enter.

## Working through a task

Use this when the usual way of doing something in a program is not clear. VisionClaw finds the control that leads to what you want and goes one step at a time, asking before each step.

### Asking for help with a task

Say what you want, and that you are stuck.

| What you want | What to say |
|---|---|
| Attach a file to an email | "I'm stuck, I want to attach a file to this email" |
| Export a document as a PDF | "Walk me through exporting this as a PDF" |
| Find a setting | "I can't find how to change the font here" |
| Print when the usual way fails | "The usual way doesn't work, I want to print this" |

### How VisionClaw finds the next step

VisionClaw looks at the web page as NVDA keeps it and at the window's controls as NVDA knows them. Where NVDA knows next to nothing, it looks at the texts and icons in the window's picture.

VisionClaw ranks what it finds by your words and by the words menus use for the same thing, such as attach and insert, save and export, or settings and options. Where several things fit, the model chooses among the few found.

VisionClaw tells you what the thing is and which key works it, then asks you to choose:

- Yes, press it: VisionClaw presses it, looks again, tells you what that brought up, and goes on from there.
- No, only tell me where it is: nothing is pressed. You do it yourself with the key you were told.
- Stop here: VisionClaw stops.

### What VisionClaw keeps to

- Every step is asked about. A step that may not be possible to take back, such as Send, Delete or Pay, says so.
- After three steps VisionClaw asks whether to go on. It takes at most eight steps in one go.
- VisionClaw stays in one program. When a step brings another program to the front, it stops and tells you the next step is there.
- VisionClaw's own windows are off limits. It never clicks, types or presses keys in them.
- VisionClaw tells you what it did, step by step, and what is in front at the end.

## Working a task out step by step

When you ask for something that none of VisionClaw's ready-made jobs fits, VisionClaw works it out in the window in front. It looks at what the window offers, takes one small step, checks what that step brought up, and looks again. It goes on until the window shows that the task is done, or until nothing there leads further.

Nothing is planned ahead. Each step is chosen after a look at the window as it is at that moment.

### Asking for it

There are no special words. Say what you want done in the program in front.

| What you want | What to say |
|---|---|
| Save a document under a name | "Save this as report.txt" |
| Turn on an option that is in a menu | "Turn on word wrap" |
| Do something you do not know the menu for | "Make the long lines fold at the edge of this window" |

A question is never worked out this way. It is looked up, as always.

### A request that is not about the window in front

VisionClaw cannot know for certain that a request has nothing to do with the program in front. Two things keep such a request from pressing anything there.

- Where the model answers that nothing in the window leads to what you asked, nothing is pressed and nothing is asked of you. The model then plans the steps ahead, as in earlier versions.
- Where the model proposes a first step all the same, the question before the first step names that step. Answer "No, not that way; plan it instead", and nothing is pressed.

A very small model is not asked to choose. With such a model, a request that names nothing in the window is planned ahead.

### What VisionClaw asks

- Before the first step, VisionClaw asks once. The question says what it will work out, in which program, and what the first step is. It has three answers: "Yes, go ahead"; "No, not that way; plan it instead", after which nothing is pressed and the model plans the steps ahead; and "No, leave it", which ends the request. NVDA+Alt+X stops it at any step.
- Each step is said as it is taken.
- A step that only opens something or moves the focus, such as a menu, a tab, a dialog or a field, is done and said, not asked about. So is a thing that your own words name. Your words name a thing when more than half of the words that say what you want are in its name.
- A thing that changes something and that your words do not name is asked about every time. The question says whether the model or VisionClaw chose it. It has three answers: "Yes, press it"; "No, not that one; look further", after which that thing is put aside and VisionClaw chooses another; and "No, stop here". You can say "not that one" twice in one task. After that the question has only yes and stop.
- Anything that may not be possible to take back, such as Delete, Send or Pay, is asked about every time. A button that buys is asked about with the amount, as everywhere in VisionClaw.
- When a step brings another program to the front, VisionClaw asks whether to go on there. Your yes was for the first program.
- A question the program itself asks, such as whether to replace a file, is yours to answer. VisionClaw stops and tells you its choices.
- A window that opens and wants text that your request does not give, such as a dialog that asks for a file's name, is yours to fill in. VisionClaw stops and tells you which field wants the text.

### Text that is typed

VisionClaw types only your own text: what you put in quotes, what follows "called" or "named", or a file name written with its ending, such as report.txt. It never types into a field for a password, a card number or a security code. Where a field already holds text, you are asked first whether to replace it or add to it.

### When a step brings up nothing

A thing is pressed by its own action first. Where that brings up nothing and the thing only opens something, VisionClaw tries the keyboard with the focus on the thing, then one click of the mouse in its middle, and tells you.

A thing that changes something is pressed one way only, because pressed a second way it could be done twice. Where nothing VisionClaw can find changed afterwards, it says that it cannot tell whether the press did it, and gives you the words that click the thing with the mouse.

The way that worked is kept for that program and that kind of thing, and is tried first the next time. Nothing is kept in a private place, such as a banking site or a password manager.

A thing that opens nothing by any way is put aside, and VisionClaw chooses another thing from the same window. After two such things in a row it stops.

Where VisionClaw stops right after a step that opened a menu or a list, it tells you that it is still open and that Escape closes it.

Where the task was not done and a thing opened nothing by any way, VisionClaw says so and tells you the words that ask for an inspection of the window or for a hotkey. In a window that tells NVDA almost nothing, as many games do, it names the overlay, NVDA+Alt+O, which reads the window from its picture.

### What is remembered

When the window shows that the task is done, VisionClaw writes one line on the scratchpad of that program: the things that led there, in order. The text you had typed is never in it. To read or delete it, say "what have you learned here" or "delete the scratchpad for this program".

### The setting

In VisionClaw's settings, "When no ready-made job fits a request and VisionClaw works it out step by step, ask" has four choices.

| Choice | What it does |
|---|---|
| Once for the task; then it goes on and says each step | One question before the first step. The default. |
| Only before what cannot be taken back; each step is said | No question before the first step. |
| Before every step | Each step is asked about before it is taken. |
| Do not work it out step by step; plan it ahead instead | The model writes the steps before anything is looked at, as in earlier versions. |

Whatever you choose, the questions about a thing your words do not name that changes something, and about what may not be possible to take back, are asked.

### How it follows the model you chose

A very small model is not asked to choose. VisionClaw then takes a step only where your own words point clearly at one thing. An everyday model chooses among up to eight things at a time, a model of many billions of parameters among up to ten. After a step, the model is first offered what that step brought up. Where it answers that none of these leads there, it is offered the things that were there before, at most three handfuls in all. VisionClaw takes between five and twelve steps for one task, more with a model that answers quickly on your computer and fewer with a slow one.

### What it cannot do

- It works in the window in front. To work in another program, open or switch to that program first.
- It cannot tell for certain that a task is done. It says "as far as the window shows", and tells you what it pressed.
- The model can choose a wrong menu or page. Such a step only opens something. A wrong thing that would change something is asked about before it is pressed.
- It does not drag, draw or time a click. Ask for those by name.
- Where the window in front offers nothing for your request, VisionClaw has the model plan the steps ahead instead.

## The focus and where you are

### The focus is put where you need it

When VisionClaw opens a window or moves the focus to a control, it puts the focus on the control you need and checks where NVDA's focus really is. For example, NVDA's settings for the logging level open on the Logging level combo box, not on the first control of the page.

VisionClaw says the focus is on a control of a program only when NVDA says so. It presses no arrow key for a control that did not take the focus, because the key would change something else. Instead you hear where the focus is and how to reach the control yourself.

### Putting you on a window, a page or a control

Press NVDA+Alt+C and ask to be put exactly where you want to be.

| What you want | What to say |
|---|---|
| A control on a page of a dialog | "put me on page two of the advanced dialog, in the proxy edit field" |
| A button | "move the focus to the Save button" |
| A tab | "take me to the Connection tab" |
| A field | "put the cursor in the search box" |
| One of several controls of a kind | "go to the second check box" |

VisionClaw reads from your words which window, which page (by number or name), which kind of control and which label you mean. It goes one step at a time and goes on only where NVDA says the last step landed.

- Window: a window in front is used, and one open behind another is brought to the front. If the window is not open, and the window in front has a button for it such as Options..., VisionClaw asks before it presses that button. Otherwise it says so and changes nothing.
- Page: a tab, or an item of a list of pages at the side, as NVDA's own settings have. VisionClaw checks that the window shows that page: its item is chosen, or the window's title names it, as NVDA's own settings do. A page that takes a moment to appear is waited for.
- Control: found by its kind and label. A field with no name of its own is found by the text before it, and VisionClaw says so. Where you named no page, the other pages are searched and you are told which has the control. Where several fit, you choose. Where none fits, you hear what is there instead and nothing else is moved.
- Check: VisionClaw says "You are on ..." only when NVDA reports the focus there, with what the control shows and its key.
- A control that does not take the focus: for a field, list, tree, table, spin box or combo box, VisionClaw clicks inside it. It never clicks a button for this.
- A web page: a field to type in gets the focus in focus mode, as Enter does. Press Escape to go back to browse mode. A button or a link gets NVDA's reading position in browse mode, so nothing is pressed. Press Enter to use it.

VisionClaw writes the way to a control on the program's scratchpad and uses it the next time you name that control without its page.

At the end of a request, if the control you are on shows another value than when the request began, and no step was meant to change anything, VisionClaw warns you first: it names the control, what it showed and what it shows now. In a dialog, Escape or Cancel closes it without keeping the change.

### Putting you on the most useful control

Say "put me on the most useful control in this dialog" or "put me somewhere useful". VisionClaw chooses as a sighted person's eye would, and tells you why. The words of your request come first. After that VisionClaw looks for the item the program marks as current or default, the usual way on such as OK, Next or Continue, a game's Play or Continue, an empty field to type in, and what is larger than the rest or in a colour that stands out.

### Windows and games NVDA cannot read

Where a window tells NVDA almost nothing, VisionClaw reads its picture and opens the overlay, NVDA+Alt+O, with the cursor on the item you asked for or the most useful one. The arrow keys move between items, Enter clicks the one you are on, and Escape closes the overlay. What is read from a picture can be wrong, and VisionClaw says so.

### Where you are when a request ends

VisionClaw notes where you are when a request begins and checks again when it ends.

- Where the focus moved, VisionClaw says where you are: the program, the window, the control and what it shows. On a web page it says whether you are in browse mode or focus mode.
- When a dialog came up, VisionClaw says its message and its default button, which Enter presses.
- Where a request that only looked moved the focus, VisionClaw says so. Press Alt+Tab to go back.
- Where you landed tells NVDA almost nothing, VisionClaw says how to go on: press NVDA+Alt+O for the overlay, or ask to be put on the most useful item.

### Help offered where a place tells NVDA little

| Setting | Choices | What it does |
|---|---|---|
| Offer help when a window, dialog or control tells NVDA little (NVDA+Alt+Y takes it) | On or off; on at first | VisionClaw offers help in one sentence and does nothing unless you take it. |

With this setting on, VisionClaw looks at where you stay for a moment after the focus moved. It offers help when it notices one of these:

- a window that tells NVDA almost nothing
- a dialog where nothing has the focus
- a control without a name
- errors that NVDA logged in that program just now

Press NVDA+Alt+Y to take the offer. VisionClaw then does what fits the place. It reads the window from its picture and puts you on its most useful item, puts you on the most useful control of the dialog, names the control from its picture, or tells you what NVDA's log says went wrong. VisionClaw asks before it changes anything. With nothing offered, NVDA+Alt+Y looks where you are now and helps at once.

To refuse, do nothing. VisionClaw offers help for a place once while NVDA runs, and not sooner than 45 seconds after the last offer. It makes no offer while it works or listens, while NVDA reads on, in its own windows, or in a program you are having made accessible window after window.

Press NVDA+Alt+Y twice to stop the offers in that program, and once there to have them back. Turn the setting off for no offers at all.

## Models

VisionClaw runs its AI models on your own computer. They do two jobs, vision and code, and you can choose one model for both. Every model is always offered, whatever your computer is. Your computer only decides which model is suggested first. Larger models are more accurate and slower.

### The two jobs

The vision model looks at the screen, plans what you ask and fills in the small forms that drive each step. It also reviews the add-ons that the coder model writes.

The coder model gives a second opinion. VisionClaw asks both models how each part of your request should be handled, and work starts when they agree. When they differ and one of the ways would change something, you choose. The coder model also gives a hint when the vision model is stuck, and writes, debugs and corrects add-ons.

You can use a vision model only. Then VisionClaw describes images and runs the overlay, and Ask VisionClaw waits until you add a coder model.

### One model for both jobs

You can choose one model for both jobs: for example Qwen3.5 9B in the vision list and "Qwen3.5 9B, used for coding" in the coder list. It is stored once and loaded once. VisionClaw then calls it "the model". A second look by the same model may catch less than a second model would.

### The models window

Press NVDA+Alt+M. With no model on the computer, this opens the window VisionClaw models, where you choose and download models. Otherwise it opens the list of models on this computer; see Seeing, removing and swapping models. Its button Choose or download other models opens the VisionClaw models window. NVDA's settings, in the VisionClaw category, have the same two buttons: See, remove or swap models and Choose or download models.

The VisionClaw models window has a read-only box about your computer and the lists Vision model, Vision model quant, Coder model, Coder model quant and Model for hard cases. Its buttons are Download or Use these models, Suggest models for what I want to do, Find the best fit for this computer, Look for newer models and Later. Each model in a list says whether it is on your computer or how much there is to download, whether it is suggested, and what kind it is.

### Models offered

The models come from Hugging Face. The sizes are the download from nothing, in gigabytes, with the vision projector that a vision model needs. Memory is what the model uses while loaded in Q4_K_M.

| Model | Used as | Q4_K_M download | Q6_K download | Memory, Q4_K_M | Notes |
|---|---|---|---|---|---|
| Qwen3.5 0.8B | Vision | 0.7 | 0.8 | 1.4 | very small, never suggested |
| Qwen3.5 2B | Vision | 1.8 | 2.1 | 2.6 | suggested |
| Qwen3.5 4B | Vision | 3.2 | 3.9 | 4.4 | |
| Qwen3.5 9B | Vision | 6.1 | 7.8 | 7.6 | |
| Qwen2.5 Coder 0.5B | Coder | 0.5 | 0.6 | 1.0 | very small, never suggested |
| Qwen2.5 Coder 1.5B | Coder | 1.0 | 1.4 | 1.8 | suggested |
| Qwen3.5 4B, used for coding | Coder | 2.6 | 3.3 | 3.8 | same files as the vision model |
| Qwen2.5 Coder 7B | Coder | 4.4 | 5.8 | 5.8 | |
| Qwen3.5 9B, used for coding | Coder | 5.3 | 7.0 | 7.0 | same files as the vision model |
| Qwen3 14B | Hard cases | 8.4 | 11.3 | 10.4 | see The model for hard cases |

A model "used for coding" needs no download if you chose it for vision. If the VisionMate add-on already downloaded Qwen3-VL 2B, the vision list offers it with no download. Mixture-of-experts and abliterated models have their own sections.

### Suggested models and quants

VisionClaw suggests Qwen3.5 2B for vision and Qwen2.5 Coder 1.5B for code. On a computer with 30 GB of memory or more, or a graphics card with about 11 GB or more, it suggests Qwen3.5 4B for both jobs. A suggestion is marked "suggested". You can choose any other model.

Every model comes in two quants, chosen in the list under it. Q4_K_M is smaller and faster. Q6_K is larger and more exact, which helps most when add-ons are written for you, and needs about as much more memory as its file is larger. Models from Unsloth also come in Unsloth's dynamic quants (next section), and for those the quant suggested follows your computer. For any other model, Q4_K_M is suggested.

### Unsloth's dynamic quants

Every model VisionClaw offers from Unsloth also comes in six of Unsloth's dynamic quants, named UD. Unsloth keeps each layer of the model at a precision chosen for that model, so that a dynamic quant is more exact for its size than a standard one, by Unsloth's own measurements. VisionClaw has not yet measured them with its own tests.

They are offered for Qwen3.5 0.8B, 2B, 4B and 9B; Qwen3 14B, the model for hard cases; the mixtures of experts Qwen3-VL 30B A3B, Qwen3-Coder 30B A3B, Qwen3.5 35B A3B, Qwen3.6 35B A3B and Qwen4 35B A3B; and Gemma 4 E2B, E4B, 12B, 26B A4B and 31B. Qwen3.5 35B A3B has no 8-bit dynamic quant, because its file is larger than VisionClaw accepts. Qwen2.5 Coder comes in Q4_K_M and Q6_K only, because its publishers make no dynamic quants of it. Unsloth makes no dynamic quants of abliterated models; the abliterated models that come in dynamic quants all the same, made by other publishers, are described in Abliterated models in Unsloth's dynamic quants.

In the list of models, a model's dynamic quants that are not on your computer are said together, with how many there are and the download size of the smallest and the largest, so that each model stays quick to hear; the quant list under it names each one. An abliterated model without dynamic quants says so in the list and names the model it was made from, which has them: for example, Qwen3.5 9B abliterated says that Qwen3.5 9B has them.

The quant list under a model is in order of size, smallest first:

| Quant | What it is |
| --- | --- |
| UD-Q2_K_XL | Unsloth Dynamic 2-bit: the smallest, for little memory, the least exact |
| UD-Q3_K_XL | Unsloth Dynamic 3-bit: small, for less memory |
| Q4_K_M | Standard 4-bit: smaller and faster, the quant VisionClaw was measured with |
| UD-Q4_K_XL | Unsloth Dynamic 4-bit: a little larger than Q4_K_M, more exact by Unsloth's measurements |
| UD-Q5_K_XL | Unsloth Dynamic 5-bit: larger and more exact |
| Q6_K | Standard 6-bit: larger and more exact, for writing add-ons |
| UD-Q6_K_XL | Unsloth Dynamic 6-bit: larger still, close to the model as it was trained |
| UD-Q8_K_XL | Unsloth Dynamic 8-bit: the largest and slowest, nearly the model as it was trained |

To use one, open the models window with NVDA+Alt+M, choose the model in the Vision model or Coder model list, then choose the quant in the quant list under it, and press Download. The quant suggested for your computer is chosen first in the list and says "suggested for this computer" and why, for example "Unsloth's first choice for this model, and it is whole on your graphics card". VisionClaw chooses the suggestion this way, following Unsloth's own advice:

- For a small model, Qwen3.5 0.8B and 2B and Gemma 4 E2B, it tries UD-Q8_K_XL first, then UD-Q6_K_XL, then the smaller ones.
- For any other model, it tries UD-Q4_K_XL first, then UD-Q3_K_XL, then UD-Q2_K_XL.
- The first one that runs well on your computer is suggested. With a dedicated graphics card, that is one that fits whole on the card, so that it does not share its work with the processor. A mixture of experts shares its work by design, so it needs to fit the card and your memory together. With a graphics chip built into the processor, or no graphics chip, it needs to fit your memory. In every case it should answer at least as fast as speech.
- UD-Q2_K_XL is suggested only where no larger quant fits your memory at all. Where a larger quant fits your memory but not your graphics card, that larger quant is suggested, and the list says it shares its work with the processor.
- Whether your processor is an x64 or an ARM processor does not change the suggestion: the engine that comes with VisionClaw reads these quants quickly on both.

A suggestion is only a suggestion: every quant is offered, and the choice is yours. Each quant is downloaded on its own and kept in the model's folder beside the others; a vision model's picture file is shared by all its quants and downloaded once. A quant you no longer use can be removed with the button See, remove or swap models in VisionClaw's settings. A model found with Look for newer models gets Unsloth's dynamic quants too, where Unsloth published every file of them. A model found before VisionClaw 1.24.0, or found on the Qwen team's own page, which publishes no dynamic quants, gets Unsloth's dynamic quants of the same model the next time you press Look for newer models. VisionClaw's own list of models on GitHub carries only Q4_K_M and Q6_K, so that older versions of VisionClaw can still read it.

### Downloading a model

Nothing is downloaded until you press Download, whose label says how many megabytes it will download. For a model that is too heavy for your computer, VisionClaw asks first.

- Press Space while it downloads to hear the progress.
- Each file is pinned to one version, and its size and SHA-256 are checked after the download. A damaged file is refused.
- Cancel keeps what has arrived. The next attempt, or the button Try again after a failure, continues from where it stopped.

If the download fails because Windows could not confirm the secure connection, check the date and time and run Windows Update. Antivirus or a company network that checks secure connections can also cause it. Then press Enter to try again.

### Seeing, removing and swapping models

NVDA's settings, in the VisionClaw category, have a read-only box, Models on this computer. It lists each model's name and size, whether it is in use for vision, for coding or not at all, and the disk space they take in all. NVDA+Alt+M, or the button See, remove or swap models, opens a window with the same list. To remove models:

1. Press Space on each model you want to remove.
2. Choose Remove checked models, or Remove all models.
3. Answer the question. It says how much space this frees, and nothing is deleted before you say yes.

A removed model can be downloaded again at any time. After you choose other models, VisionClaw offers to remove the ones you no longer use, and you decide. If you remove the model in use, VisionClaw uses another one on the computer for that job. With no vision model left, it asks you to choose one the next time it needs one.

To hear which models are in use, ask "what model is installed" or "which model are you using". VisionClaw says which model does which job, what is stored on your computer and how big it is, and where a loaded model runs. It asks no model.

### Where the models run

In NVDA's settings, the list Run the models on (graphics) has four choices.

| Choice | What it does |
|---|---|
| Automatic: dedicated graphics card, then Vulkan, then the processor | A dedicated graphics card if one is found, else another graphics chip through Vulkan, else the processor. This is the default. |
| Dedicated graphics card | The same order as Automatic. |
| Vulkan: any graphics chip, leaves a dedicated card free | A built-in graphics chip if there is one, which leaves a dedicated card free. |
| Processor only | Runs on the processor. |

If the chosen place fails to start, VisionClaw moves down the list by itself. A model larger than the graphics card is shared between the card and the processor: as much of it as fits goes on the card. "What model is installed" says when this happens.

The engine always runs below normal priority, so that NVDA, your speech and your other programs get the processor first. Where part of a model runs on the processor, VisionClaw tells the engine how many threads to use, from what Windows says about your processor. It reads a request with every logical processor except two, which are left free for NVDA and your programs. On a processor with performance cores and efficiency cores, it writes answers with the performance cores only. A model shared between the graphics card and the processor also reads a long request in one go instead of in pieces, which makes the wait before its first word about half as long. A model that runs whole on a graphics card leaves this to the engine. You do not need to set anything.

When both models do not fit on one graphics chip, VisionClaw puts the second one on another chip or on the processor, so both stay loaded. Only when there is no room anywhere do they take turns. To turn this off, clear the check box When both models do not fit on one graphics chip, run the second one on another chip or the processor, instead of the two taking turns. The Last task box in the Ask window says where each model ran.

### Reasoning level

The Ask VisionClaw window has the list Reasoning, and NVDA's settings have the list How much the models think before acting. Both offer Automatic: decided for each request, Off: fastest, Low, Medium and High: slowest, most careful.

Automatic gives simple requests less thinking and new code the most care. Higher levels let the models write out their reasoning before deciding, retry more, and review generated code more often. They also turn on the thinking mode of models that have one, such as Qwen3.5.

### Suggestions for what you want to do

VisionClaw can suggest a model for planning and carrying out what you ask, describing pictures and the screen, writing and fixing add-ons, or answering faster.

| What you want | What to say |
|---|---|
| A suggestion for describing pictures | "which model should I use for describing pictures" |
| A smaller model | "should I switch to a smaller model" |
| A suggestion for writing add-ons | "which model is best for writing add-ons" |
| A suggestion for anything | "suggest a model" |
| A suggestion for stubborn programs, hard cases or voice | Ask about stubborn programs, about the model for hard cases, or "which speech model should I use" |

The suggestion stands on your graphics card and memory, the models on your disk, and what was measured with each model and on which day. A model that was not measured is said to be not measured. It also stands on how your requests went with each model here, counted in `models-went.json` in VisionClaw's data folder. What you asked VisionClaw to remember about a model counts too, such as "remember that the 9B is too slow for me". No model is asked, nothing goes online, and nothing is changed. You choose in the models window.

The button Suggest models for what I want to do asks the same with check boxes, one for each of those four things and one each for stubborn programs, hard cases and asking by voice. Press Space to check what you want, then Enter. The reasons appear in the box at the top and the suggested models in the lists. Nothing is downloaded until you press Download.

### Letting VisionClaw pick the model for each job

In NVDA's settings, the list Which model does each job has two choices:

- The models I chose in the models window; VisionClaw only suggests. This is the default. Your own choice does every job.
- VisionClaw picks from the models on this computer for each request, without asking.

With the second choice, VisionClaw picks among the models you have downloaded before each request:

- For planning and pictures, the largest model that fits your graphics card with room to spare. With no card that holds one, the largest that fits your memory.
- For writing an add-on, the largest model for code that fits on the card beside it, or the same model when it writes code too.
- A model for coding that you chose yourself and that VisionClaw never picks by itself, such as Qwen3 14B, is used for add-ons and for Goose.
- A faster model only when you said you want speed, such as "the 9B is too slow for me". It must be a request that is not hard and has no picture and no code in it.
- A model with which your requests went badly on this computer is passed over while another can do the job.

VisionClaw never downloads anything, never picks a model you have not downloaded, and picks a model for hard cases only for coding, where you chose it as your coder model. It says nothing while it picks. Press NVDA+Alt+P to hear what it picked, or ask "which model are you using". To go back, choose the first choice again. With the first choice, "which model are you using" also says which models VisionClaw would pick, but only where they differ from yours. Nothing changes until you choose.

### The model for hard cases

One larger model, Qwen3 14B, is kept for what the everyday models could not do:

- An add-on that does not pass VisionClaw's checks, will not start, or fails again after it was corrected.
- A control of a stubborn program where its picture and what is reported about it disagree about how it is worked, or neither can tell.

Then VisionClaw asks: "... VisionClaw has a larger model for hard cases on this computer ... Try once more with it?" Loading it and its answer may take a few minutes. The everyday models are unloaded meanwhile and come back with the next request. NVDA+Alt+X stops it. It reads and writes text only, and its work goes through the same checks as any other.

Choose it in the models window, in the list Model for hard cases: None, Qwen3 14B Q4_K_M (suggested), Qwen3 14B Q6_K or one of Unsloth's six dynamic quants of it, and the abliterated version in Q4_K_M and Q6_K. None is chosen until you choose otherwise, so nothing of 9 GB is downloaded unasked. The check box Ask me before the model for hard cases is used is checked at first. Unchecked, VisionClaw uses the model without asking.

You can also choose Qwen3 14B for every day. It is in both lists of the models window:

- As your coder model it writes programs and add-ons.
- As your vision model it plans your requests and words the answers. It cannot see pictures, so each picture goes to another model on your computer that can, such as Qwen3.5 9B. Keep one there. The setting "Model for pictures while the vision model reads text only" says which one. Where both do not fit on the graphics card, they take turns, and a question about a picture takes longer. How well Qwen3 14B plans has not been measured.

To use it at once, say "fix my add-on Beeper with the model for hard cases". When it is not on your computer, the answer to a hard case says where to get it. Nothing is downloaded by itself.

### The smallest models

Qwen3.5 0.8B and Qwen2.5 Coder 0.5B are for computers that can run nothing larger. They are fast, and they are often wrong when they fill in a whole form at once. VisionClaw offers them and never suggests them. It treats them differently:

- It asks for one thing at a time: first which setting, then which value.
- Wherever the step before found the possible answers, the model can only pick one of them. This is used for larger models too.
- When you ask about something that was looked up, such as a web page, the answer is a line of what was found, word for word. If nothing found mentions it, VisionClaw says so.

In NVDA's settings, the list Ask the models one small question at a time has the choices Automatic: only for the very small models, Always: slower, for any model that makes mistakes, and Never.

### Mixture-of-experts models

A mixture of experts has many billions of parameters in all, of which only a few work for each word. It writes about as fast as a small model and needs the memory of a large one. Five come with VisionClaw, each in Q4_K_M and Q6_K:

- Qwen3.6 35B A3B and Qwen3.5 35B A3B, in the vision list, and in the coder list as "used for coding", from the same file. Qwen3.6 is offered in Unsloth's own versions of Q4_K_M and Q6_K, which keep some parts larger.
- Qwen3-VL 30B A3B Instruct, in the vision list.
- Qwen3-Coder 30B A3B Instruct, in the coder list.
- Qwen4 35B A3B, the first model of Qwen 4, in the vision list, and in the coder list as "used for coding", from the same files. It is described below.

Gemma 4 26B A4B by Google is a mixture of experts too. It has its own section, Gemma models.

Qwen4 35B A3B is much larger than the others. Its files hold about 56 billion parameters in all, which is more than its name says, and its line in the list says so: "mixture of experts: 56.4B in all, 3B at a time". It is about 34 GB to download in Q4_K_M and 49 GB in Q6_K. While it runs, it keeps about 26 GB in memory and on the graphics card together in Q4_K_M, and about 31 GB in Q6_K: its second file holds only a large table, which the engine reads from the drive as it needs it, so that file takes room on the drive and not in memory. Each quant comes as two files, which are downloaded together and count as one model. It is offered in Unsloth's own versions of Q4_K_M and Q6_K. It needs the engine that comes with VisionClaw 1.23.3 or later; with an older engine, say "update the engine" first. It has not been measured with VisionClaw, so it is never suggested, and there is no abliterated version of it yet. On most computers VisionClaw will tell you what to expect and ask whether to try it anyway.

Each of the other four is about 17 to 22 GB to download in Q4_K_M and 23 to 28 GB in Q6_K, and uses about 19 to 23 GB of memory in Q4_K_M. On a graphics card smaller than that, the engine keeps the experts in your computer's memory and the rest on the card, by itself. A model shared with the processor reads a long request slowly, so an answer can begin many seconds late. Choose a mixture of experts for both jobs, so that it stays loaded. Two large models take turns, and loading one takes a while.

Qwen3.5 35B A3B is suggested where your computer can hold it: a dedicated graphics card, and about 26 GB or more of memory in the computer and on the card together. It is then suggested for both jobs, first in the models window and when you ask which model to use for planning. Asked only about pictures, add-ons or speed, VisionClaw suggests other models. The other mixture-of-experts models are never suggested.

### Abliterated models

An abliterated model is a model whose habit of refusing requests was removed by its publisher, huihui-ai. The files are converted by mradermacher. Every model in the lists also comes abliterated, in Q4_K_M and Q6_K, including one for hard cases. The one exception is Qwen4 35B A3B, of which huihui-ai's version is not offered; two other abliterated versions of it are (next section). Each is listed right after the model it comes from, and says "abliterated: refusals taken out, not suggested".

VisionClaw never suggests or picks an abliterated model by itself. You choose it. VisionClaw's own care does not come from the model. Every question before a change, every check of code and every refusal to cut off speech stays, whichever model you choose. Taking out refusals can make a model a little less exact.

### Abliterated models in Unsloth's dynamic quants

Unsloth makes no dynamic quants of abliterated models, but three other publishers on Hugging Face make abliterated models in Unsloth's dynamic quants, and VisionClaw offers theirs:

| Model in the lists | Quants | Who made it, and how |
| --- | --- | --- |
| Qwen4 35B A3B abliterated by gbuzhf | UD-Q4_K_XL | Unsloth's own UD-Q4_K_XL file, with the refusal edit of OpenUncensored put into 78 of its parts; the rest is Unsloth's file unchanged |
| Qwen4 35B A3B abliterated by Qwara | Q4_K_M and UD-Q3_K_XL | Unsloth's own UD-Q4_K_M and UD-Q3_K_XL files, with the refusal edit of OrcaRouter put into the parts it changes; the rest is Unsloth's file unchanged. Its Q4_K_M is Unsloth's UD-Q4_K_M, as for Qwen4 35B A3B itself |
| Gemma 4 31B abliterated | UD-Q2_K_XL to UD-Q8_K_XL, beside Q4_K_M and Q6_K | huihui-ai's abliterated Gemma 4 31B, the same model as its Q4_K_M and Q6_K, made into Unsloth's dynamic quants by groxaxo with Unsloth's own settings. These six quants share the picture file of the model's other quants, so it is downloaded once |

Each of them sees pictures and is offered for coding too, from the same files, like the model it was made from. In the quant list of Gemma 4 31B abliterated, each of groxaxo's quants says "this abliterated file is groxaxo's". In the list of models, Gemma 4 31B abliterated says "its dynamic quants are groxaxo's". With the picture file, the two Qwen4 versions are about 32 to 37 GB to download, and groxaxo's quants of Gemma 4 31B abliterated about 13 to 36 GB, depending on the quant. The quant suggested for this computer is chosen the same way as for any model with dynamic quants. Like every abliterated model, none of them is ever suggested or picked by VisionClaw, and none has been measured with VisionClaw.

Other quants these publishers made are left out: 1-bit and the i-quants (UD-IQ1_S, UD-IQ3_S, UD-IQ3_XXS, UD-IQ4_XS), as for Unsloth's own, and versions that need their own engine. gbuzhf also offers a patched engine and scripts in the same place on Hugging Face; VisionClaw downloads only the model files and runs them with its own engine. Abliterated models in dynamic quants by other publishers are not offered, because each new publisher needs the add-on author's yes. Look for newer models looks for new abliterated models of gbuzhf, Qwara and groxaxo too (see Newer models).

### Gemma models

Gemma 4 by Google is offered beside the Qwen models, each in Q4_K_M and Q6_K, in the vision list and, from the same file, in the coder list as "used for coding":

| Model | Q4_K_M download | Q6_K download | Memory, Q4_K_M | Notes |
|---|---|---|---|---|
| Gemma 4 E2B | 3.8 | 5.1 | 4.8 | small |
| Gemma 4 E4B | 5.6 | 7.5 | 6.6 | |
| Gemma 4 12B | 6.8 | 9.3 | 7.8 | larger than the everyday Qwen models |
| Gemma 4 26B A4B | 16.9 | 22.7 | 17.9 | mixture of experts: 26B in all, 4B at a time |
| Gemma 4 31B | 18.2 | 24.6 | 19.7 | the largest; needs a computer with much memory |

These are all five sizes of Gemma 4 that Google publishes. Each is the instruction-tuned model, the one made to follow requests; Google's base models are not offered. Each also comes abliterated, listed right after it. The licence is Apache 2.0. Each says "by Google, not yet measured with VisionClaw, not suggested". VisionClaw never suggests or picks a Gemma model by itself, and does not say how well one works until it has been measured. You can choose one like any other model. Gemma 4 12B and 31B are larger than the Qwen models VisionClaw suggests for every day: where one is too heavy for your computer, the models window says what to expect and asks before it is downloaded or used. Look for newer models looks for newer Gemma models too (see Newer models).

### Gemma 4's own thinking

Gemma 4 can think step by step before it answers; it has one switch for it, on or off. The setting Gemma 4's own thinking, in VisionClaw's settings, chooses when that switch is on, for every Gemma 4 model:

| Choice | What it does |
|---|---|
| As the setting above says (the first choice at first) | Gemma 4 thinks for itself only when How much the models think before acting is Medium or High, or Automatic chooses Medium or High for a harder request, as every model that can think does. |
| Off | Gemma 4 never thinks for itself and answers at once. The fastest. |
| On, short | Gemma 4 thinks briefly before every answer it writes and every piece of code. |
| On, long | Gemma 4 thinks at length before every answer it writes and every piece of code. The slowest. |

Its thoughts are never spoken as the answer: VisionClaw keeps them apart. You can read them afterwards, with the other steps of the request, in the box Last task of the Ask VisionClaw window (NVDA+Alt+C). The quick questions VisionClaw asks a model with a form, such as which job fits your request, and descriptions of pictures, are asked without the model's own thinking, whatever this setting says. The setting changes nothing for Qwen models. Thinking makes every answer slower; how much slower depends on your computer.

### What each model takes in

Some models are multimodal: besides text, they take in pictures, and some take in sound or video too. In the models window, each model in the lists says which: for example "multimodal: pictures, sound and video", or "text only". A model in the coder list that could see pictures says "multimodal model, used here for text only", because VisionClaw loads it for code without its picture file.

To hear it for the models you use, ask VisionClaw "which models do you use" or "is my model multimodal". For each chosen model it says whether it is multimodal and what it takes in, by its makers' own words; reads the head of its picture file on your computer and says what that file has a part for, pictures or sound; and says what VisionClaw gives it. Today VisionClaw gives a model text and pictures; sound and video are not used yet, and asking by voice uses a speech model of its own. Where the picture file is not on your computer, VisionClaw says that this was not checked. Where the file and the makers' words differ, the file is said.

### Newer models

To get newer Qwen and Gemma models without waiting for a new version of the add-on, press Look for newer models in the models window. VisionClaw always asks first, and never does this by itself.

The question says that VisionClaw goes online once, to read a list on its own page on GitHub, and then reads Hugging Face's own lists of models: eight lists, three of Qwen models from the Qwen team, Unsloth and mradermacher, two of Gemma models under Apache 2.0 from Unsloth and mradermacher, and three of abliterated models under Apache 2.0 from gbuzhf, Qwara and groxaxo, with the facts of at most eight models each time. Nothing about you or your computer is sent. GitHub and Hugging Face see your internet address, as any website does.

Only Qwen models from Hugging Face are offered, each pinned to one version with its size and SHA-256. A model on VisionClaw's own list that needs a newer VisionClaw is not offered, and you are told. The Hugging Face lists are read to find new Qwen models of every generation, Qwen 3, Qwen 4 and every later one: mixture-of-experts models, and small models of 9 billion parameters or fewer, under Apache 2.0 in both quants, and huihui-ai's abliterated ones from mradermacher. A model whose files are kept in a folder, or split into several parts, is found too; the parts are downloaded together and count as one model. A model that always thinks is left out. A larger model that is not a mixture of experts is named and not offered.

Gemma models by Google of every generation, Gemma 4 and every later one, are looked for the same way: Unsloth's own conversions of Google's instruction-tuned models, and huihui-ai's abliterated ones from mradermacher, under Apache 2.0 in both quants, mixture-of-experts models and models of 9 billion parameters or fewer. A Gemma model named with an E, such as E4B, holds more parameters than its name says; the size its file gives is what counts. A Gemma model found this way says both "found on Hugging Face, not tried by VisionClaw's makers" and "by Google, not yet measured with VisionClaw, not suggested". Only the button adds a Gemma model: VisionClaw's own list on GitHub never does.

Abliterated Qwen and Gemma models in Unsloth's dynamic quants are looked for on the lists of gbuzhf, Qwara and groxaxo: a model of the kinds above, abliterated from its maker's own model, under Apache 2.0, in at least one of the quants VisionClaw offers, Q4_K_M, Q6_K or a dynamic quant from UD-Q2_K_XL to UD-Q8_K_XL. Such a model is named after its publisher, for example "Qwen4 35B A3B abliterated by Qwara", and says "found on Hugging Face, not tried by VisionClaw's makers". A larger model that is not a mixture of experts is named and not offered, as above.

A model of a new kind may need a newer engine than the one you have. It is then not offered, and you are told how many there are. Say "update the engine" to VisionClaw, and once the newer engine works, press Look for newer models again. Where there are more to read, press the button again. Each model found this way says "found on Hugging Face, not tried by VisionClaw's makers".

Each time you press the button, VisionClaw also reads Unsloth's page of up to 12 models it found before that have no dynamic quants yet, and adds Unsloth's dynamic quants where Unsloth published every file of them; the window then names those models. A model read this way is not read again for 30 days. The window keeps up to 40 models it found, each with every quant, the most recent first. Nothing is downloaded until you choose it and press Download.

### What a model will be like on your computer

The box at the top of the models window says what VisionClaw found about your computer: its memory, each graphics chip and its memory, where the graphics setting runs the models first, and the drive of the models, an SSD or a hard disk, with its free room.

The quant list under each model says about how fast that quant would write here, for example "here about 20 to 50 words a second, a guess". Speech is about 3 words a second, so a slower model keeps you waiting. Every speed is a rough guess from the model's size and your computer. Where a model was timed on a computer with the same graphics chip and about as much memory as yours, the list says "measured" instead.

Before its first word, a model reads your whole request. Where that takes 10 seconds or more for a long request, the quant list says so too, for example "about 11 seconds before the first word of a long request". This wait is longest for a model that runs partly or wholly on the processor.

When you press Download or Use these models with a model that is too heavy for your computer, VisionClaw asks first: "Are you really sure you want to try" the model. A model is too heavy if it would write slower than speech, would wait more than a minute before the first word of a long request, may not fit the memory, or takes minutes to load from a hard disk. The question says what to expect, and that you can remove the model again with See, remove or swap models. No is the default. A model you use already is not asked about again. When the drive has no room for the download, nothing is downloaded, and you are told how much room is needed.

## How VisionClaw words its answers

### Instructions for blind users

VisionClaw tells every model who you are before it writes anything for you: every answer, every description of a picture and every add-on. The instructions say that you are blind and listen to speech or read braille. Answers start with the answer and use no Markdown. They copy names, numbers and keys exactly, say places in words, and say what cannot be read instead of guessing. The instructions apply to whatever model you use.

### The window How VisionClaw answers

In NVDA's settings, press the button How VisionClaw answers, and your own instructions. The window has a list, Instructions, and an edit box, Words of this instruction (an empty box is the original).

The list starts with your own instructions, for every answer, description and add-on. After them come VisionClaw's own instructions: what it is told about you, how answers are worded, what matters in a picture, how pictures are described, how add-ons are written, and answers taken from guides, training material, an add-on's help, scratchpads and NVDA's log. Three more are answers about VisionClaw's chains of steps, about what VisionClaw can do with a command, and about what VisionClaw learned by itself. Others cover the PowerShell that a model writes.

1. Choose an instruction in the list. Its words appear in the edit box.
2. Read or change the words. A changed instruction is marked "(changed)". Your own instructions are marked "(written by you)" or "(none)".
3. Press OK to keep your changes. Nothing is kept before OK.

To go back to VisionClaw's own wording, press Restore the original of this instruction, or Restore all originals. The second also empties your own instructions. Then press OK. An instruction that you did not change follows VisionClaw's own wording, which a new version may change.

### Instructions VisionClaw learned by itself

The button Instructions VisionClaw learned by itself opens a list of the instructions VisionClaw wrote down from what you asked for more than once, such as shorter answers. They go with its answers after its own wording and before yours. Choose one and press Forget this line to take it away.

### Answers are never cut

Nothing VisionClaw says or shows you is cut, however long: not the answer, a question it asks you, a "You asked" before a change, a list you asked for, or what each step found when you read back the last request in the Ask window. Your own request reaches every model and tool whole, and so does what you ask VisionClaw to remember. Only what a small model reads of looked-up pages, notes and results is kept short for it. You never hear that part shortened.

### Corrections before you hear an answer

Where a model words an answer, VisionClaw still checks it before you hear it:

- A key the model spelled out, "NVDA plus t", is written as NVDA writes it, NVDA+t, so that a braille display shows it as NVDA's own lists do.
- Words from VisionClaw's question to the model, such as "the information provided", are taken out or said as what they are: what was looked up.
- Numbers, names and keys copied from what was found come out whole, such as 30 days or build 26100.

To hear an answer of this kind, open the Ask VisionClaw window with NVDA+Alt+C and ask "how do I hear the window title".

## Programs and games NVDA cannot read

Some windows, games and custom controls tell NVDA little or nothing. VisionClaw can work with them from their picture. It tries the simplest way first:

- The overlay turns the window into a list you can move through and click. See The overlay.
- Say "press the Start button". VisionClaw lists what is in the window from its picture and clicks the item. It asks first, unless you turned confirmations off.
- An app helper gives a program a hotkey for one item. Say "give this program a hotkey that clicks Send". VisionClaw finds the item by its name each time, so the hotkey still works when the window moves. A helper is saved as plain data, not as code. The item and the key your request names are used, whatever the model wrote. If you name no key, VisionClaw chooses one that nothing else uses there, never the model, and the question and the answer tell you which. If your request names none of the listed items, VisionClaw asks first, whatever your settings say, in a question that begins "Your request does not name".
- A name replaces a missing label. Say "call this button Play" to name an unlabelled button from then on. The name you say is used, whatever the model wrote. If you give no name, as in "name this button", VisionClaw keeps no name that a model wrote without looking. It names the object from its picture instead, as NVDA+Shift+Alt+B does, and says the name when it comes, with "probably" in front where that is not sure.
- An add-on gives behaviour nothing else can. The coder model writes a small NVDA add-on for you. See Add-ons written by VisionClaw.

### The overlay

The overlay turns the current window into a document with one line for each item. VisionClaw reads the text in the window with Windows OCR, finds icons by their shape, and names each icon with the model that sees. The real window keeps the focus, so your clicks reach it.

To open the overlay, press NVDA+Alt+O. VisionClaw says "Overlay". The first line is the window's title and how many items it found. A second line says which item looks selected, where one does. A window with several areas has a line before each area's items, such as "Dialog: Sign in, 5 items".

Each line names the kind of item: button, edit field, heading, link, check box or radio button. A check box or radio button says whether it is checked. An icon is read as "name icon" or "name button", or as "icon, naming" while VisionClaw is still naming it. NVDA+Alt+P says how many icons are done. To give an item your own name, press NVDA+Alt+N on it.

The overlay stays open after a click and follows the window while it changes. It closes when you press Escape or NVDA+Alt+O again, or when you move to another program. If the setting "Keep the overlay up to date as the window changes" is off, the overlay is shown again once after each click instead. That setting is on at first.

What is read from a picture can be wrong, and VisionClaw says so.

### Keys in the overlay

These keys work while the overlay has the focus. Every one is a letter, an arrow key, Tab, Enter, Space or Escape, so every keyboard has them.

| Key | What it does |
|---|---|
| Up Arrow, Down Arrow | Move to the previous or next item. |
| Tab, Shift+Tab | Move to the next or previous item. |
| H, Shift+H | Move to the next or previous heading. |
| B, Shift+B | Move to the next or previous button. |
| E, Shift+E | Move to the next or previous edit field. |
| X, Shift+X | Move to the next or previous check box or radio button. |
| K, Shift+K | Move to the next or previous link. |
| D, Shift+D | Move to the next or previous area. |
| Enter | Click the item in the real window. Items that open with a double click, such as desktop shortcuts and files in a list, are double-clicked. |
| Space | Click the item. |
| Shift+Enter | Double-click the item. |
| A | Right-click the item. Where your keyboard has them, the Applications key and Shift+F10 do the same. |
| G | Pick the item up. Press G on another item to drop it there. This drags from the first item to the second. |
| Escape | Close the overlay. |

When there is no item of the kind you asked for, you hear "No next heading", "No previous button" and so on. Pressing G twice on the same item puts it back, and nothing is dragged.

### Describing the screen, a window or an element

VisionClaw describes what is on the screen with the model that sees. The descriptions are made on your computer.

| Key | What it does |
|---|---|
| NVDA+Alt+F | Describe the whole screen. |
| NVDA+Alt+W | Describe the current window. |
| NVDA+Alt+A | Describe the current element. In an image viewer, or on an image file selected in File Explorer or on the desktop, VisionClaw describes the picture itself. |
| NVDA+Alt+D | Describe the image, or copied image file, on the clipboard. |

Press a key once for a short spoken description. Press it twice for a detailed one in a window where you can ask questions. In that window every question is answered: what is highlighted or selected, where something is, what a thing is for, what a word or symbol means, what could be done next. Where the picture does not show something, the model says so and does not guess. Press Control to stop the speech. The button Continue in chat, Alt+U, goes on about the picture in the VisionClaw chat: see "Going on in the chat from another window".

You can also press NVDA+Alt+C and say "what is on my screen".

Describing needs a vision model. Without one, the models window opens so that you can choose one. You can change the keys in NVDA's Input Gestures dialog, under VisionClaw.

### Reading text from a picture

To hear the exact text shown in a window, on the screen or in the focused control, say "read the text in this window". VisionClaw reads it with Windows OCR and says it as it is written. It says "No text was found there." where there is none.

The setting "Use Windows OCR to read screen text exactly" is on at first. When it is on, a description of the screen is given the text read with OCR, so that the model quotes it correctly.

## The control you are on

Ask about the control you are on in your own words. VisionClaw answers at once from what NVDA knows and does not ask what you meant. In browse mode the control is the link, button or field at your reading position.

| What you want to know | What to say |
|---|---|
| Which control has the focus | "what is the focused control" |
| What a control does | "what does this button do" |
| What a key would do | "what happens if I press Enter here" |
| A state | "is this checkbox checked", "is this button greyed out" |
| Whether it has a shortcut | "does this have a shortcut key" |
| What the navigator object is on | "what is the navigator object on" |
| What the mouse is over | "what's under my mouse" |
| Every technical fact | "tell me everything NVDA knows about this control" |

The answer starts with what you asked: yes or no for a state. It then gives:

- the control's kind and name, the window and the program;
- its state (checked, pressed, expanded, unavailable), and its value or selected text;
- its place in its list, and what it is inside of;
- its own description and shortcut key, and how it is used from the keyboard.

It ends with NVDA's own key that says the same thing, for next time, such as NVDA+Tab for the focus.

A control without a name gets the name you or VisionClaw saved for it. If there is none, the model that sees reads one from its picture. It says "probably" where it is not sure.

Asked what a button does, where nothing says it, the model guesses from the button's name and picture. The answer says it is a guess. Nothing is pressed or changed.

## Pictures, forms and documents

VisionClaw does these jobs on your computer, and nothing is sent anywhere. Everything that changes something asks first. What buys, books, installs or accepts terms is always asked about, whatever your settings say. Jobs that belong to a web page are in The web: a form that will not send, shopping and seat maps.

### NVDA's settings in plain words

To change an NVDA setting, describe it. Say "Make NVDA only speak words when I type", "Stop reading every punctuation mark" or "Make NVDA talk faster". VisionClaw finds the setting among all of NVDA's, asks, changes it and says what it was and what it is now. Say "undo that" to put it back. See Changes to your settings.

### A program NVDA cannot read

Say "Navigate this window and remap my function keys". VisionClaw works through the window with you. It finds the next thing to press, says its key and asks before every step.

### An installer

Say "Uncheck any bundled toolbars in this installer and click Next until the installation starts". VisionClaw asks once, then goes page after page.

- On each page it says the page with its check boxes.
- It names a checked box that offers extra software or a changed home page or search, and unchecks it where you asked for that.
- It never accepts licence terms without asking you.
- It asks before the button that starts the installation.

VisionClaw stops when the button is gone, when a press changes nothing, when Windows asks whether the program may change the computer, and after twelve pages. It cannot judge an offer worded as a choice between two kinds of installation. It reads you the page, and you decide.

### A game's launcher

Say "Click the Play button in this launcher, open the Settings menu, and turn on UI narration and subtitles". VisionClaw does this in four steps in that program: two clicks, then it finds each of the two options by its name, asks about it and sets it. You are told what each option was and what it is now.

Say "Read my character stats and skill points from the inventory on screen". VisionClaw looks at the window's picture and reads it, each part of your question on its own.

### A scanned PDF that is only a picture

Say "Click the line next to Full Name and type my name", "Click the dotted line labelled Authorized Signature at the bottom so I can sign" or "Check the box next to Yes in this scanned form". VisionClaw finds the label in the text read from the window's picture. It then finds the printed line or box that belongs to the label in the pixels: to its right, under it or above it.

VisionClaw asks, clicks there with the mouse, types, reads the place again and tells you whether the text shows.

- "My name", "my email" and "my phone number" are taken word for word from what you asked VisionClaw to remember, such as "remember that my name is ...". Where there is no such memory, VisionClaw asks you. It never makes them up.
- VisionClaw never signs for you.
- The program must be ready to take the click. In Adobe Acrobat, choose the Fill and Sign tool first.
- A line that already has writing on it is said to have some.

A printed radio button, circle or bubble works the same way. Say "Choose the radio button next to Married on this scanned form" or "fill in the circle beside Single on the printed form". VisionClaw finds the ring that belongs to the label in the pixels on the label's own line. It does not take the round letters of words, such as an O, for a ring. It says whether the ring looks chosen already.

### A drawn knob set to a number

Say "Turn the Mix knob down to 35 percent". Where the program offers the knob's value to Windows, VisionClaw sets it. A knob that is only drawn, as in many audio plug-ins, is moved a step at a time. After every step VisionClaw reads the number shown next to the knob from the picture. It stops when the number is the one you asked for, or as near as the knob's own steps allow.

Where no number shows, or it is in another unit such as dB, VisionClaw says so and leaves the knob where it was. For that case, say "work the Mix knob with the arrow keys". See Dials, knobs and sliders.

VisionClaw finds how a drawn knob is worked by moving it one step and back. It keeps that in the program's access notes and tries it first next time.

### A picture in a chat

Say "What does the latest picture in this chat say?", "Read the text in the latest image in this chat and explain the joke" or "Look at the screenshot my coworker just shared, what error code is highlighted?".

VisionClaw finds that picture among the pictures the page or program tells NVDA about, by their order and size. It leaves out emoji and the little faces next to names. It brings the picture into view, cuts it out, reads its text and asks the model that sees each of your questions about that picture on its own. A model's answer about a joke can be wrong, and the model says when it does not understand one.

### A Word document formatted, and its layout checked

Say "Format this document in APA style". You can also name each change: "Set the font to 12-point Times New Roman, double-space all paragraphs, and give the References a half inch hanging indent". VisionClaw works in Microsoft Word, through Word's own interface. The question names every change. One Control+Z in Word takes all of it back.

The answer says what was changed and what the style also asks that VisionClaw did not do, such as the title page, page numbers and heading levels. In Google Docs VisionClaw changes nothing. It tells you the keys Google lists and how to use its tool finder, Alt+/.

To check a document's layout, say "Does my resume fit on one page?" or "Are any text boxes overlapping?". VisionClaw says how many pages there are and how much is on the last one. It says which tables are wider than the page, and which text boxes or pictures overlap or reach beyond it. These are Word's own numbers, not a picture. Nothing is changed.

### A check that asks whether you are a person

These checks are made to stop programs, and they shut out blind people when the audio way is missing or broken. VisionClaw makes a check readable and workable, and you answer it.

| What you want | What to say |
|---|---|
| The kind of check and the ways through it that need no sight, the surest first | "What kind of check is this?" |
| The box pressed | "Click the verify you are human box" |
| What the puzzle asks, and what each square shows, numbered left to right and top to bottom | "What do the squares show?" |
| Your squares chosen | "Select squares 1, 4 and 7, then verify" |
| The audio challenge | "Get an audio challenge" |
| The pointer on a slider piece | "Take hold of the slider" |

VisionClaw asks before it presses the box. For a slider, you drag the piece with pointer mode: G holds, the arrow keys move, G lets go.

VisionClaw never chooses the squares for you. It never answers a check by itself, never tries again by itself, and does nothing to hide that a program is pressing for you. These checks are hard for programs on purpose, so VisionClaw will not always get through. Where the site has its own audio challenge or accessibility option, that is the surer way.

## The web

VisionClaw uses your own browser through NVDA's browse mode. NVDA already knows a page as links, headings, buttons and form fields, so nothing has to be guessed from a picture. The models run only on your computer. The browser goes online as it does when you use it yourself.

### Opening a page and searching

To open a web address, say "open bbc.co.uk". To search, say "search the web for the weather in boston". VisionClaw searches with the search engine you choose in the setting "Search the web with": DuckDuckGo, Google or Bing.

### Asking about a page

Ask about the page you are on, for example "what does this page say about refunds". For a long page, VisionClaw picks the passages that match your question and has the model answer from those.

On a web page, a question about the shop, the company or "here" is read from the page, not looked up in NVDA's help. Say "what's the delivery charge here" or "do they ship abroad". A question about NVDA, a key or a control of the page is answered as before.

### Links, buttons and fields

- Follow a link or press a button by name. Following a link needs no question. Pressing a button asks first, because a button can send or buy something.
- Type into a field. Name the field, for example "type hello into the search box". VisionClaw types only into a field that takes typed text and that your words name. It never types into a list you choose from, such as a language list, and never into a button or a link. If no field fits your words, nothing is typed, and you hear which fields there are. VisionClaw presses Enter only if you asked to search, send or press Enter, as in "type cats into the search box and search", and only after it read the field again and found that it holds exactly what it should. If it does not, Enter is not pressed and you are told. After Enter, VisionClaw looks at the page again and says which page is there now, or that the same page is still there, which may still be loading.
- Type into a field that already holds text. VisionClaw reads the field first. If it holds text, VisionClaw asks, every time and also when you turned confirmations off: replace it, add to it, or stop. The question says how many characters the field holds, never what they are, and that "undo that" cannot put back what the field held. To choose without the question, say it in your request: "type cats into the search box, replacing what is there", or "type cats into the search box and keep what is there". To replace the text, VisionClaw presses Control+A in the field and then types. Afterwards it reads the field again: a replaced field must hold the typed text and nothing else, and a field you added to must hold what it held before followed by the typed text. If the field holds anything else, VisionClaw says that it does not hold exactly what it should, and Enter is not pressed. A password field is never read.
- Today's date. When you ask to have today's date typed, for example "type today's date into the search box", VisionClaw takes the date from this computer's clock and writes it out, as in December 5, 2026. The model's text is not used. The question before typing begins "Today's date is taken from this computer's clock, not from the model", and the answer says so too. To have the words themselves typed, put them in quotes.
- Text the model wrote itself. When the text to be typed is not in your own request, for example after "type my name", VisionClaw asks before it types, every time and also when you turned confirmations off. The question begins "The text to type is not in your own words; the model wrote it" and then says the text. Text that is in your request word for word is typed after the usual question. In a window that is read from its picture, VisionClaw also asks when the thing chosen to type into has none of the words you used for the field, and it types nothing when the click put the focus on a button or another control that takes no text. The same holds for a click in a request of several steps that the model planned itself: when your request does not name the thing the model chose, VisionClaw asks "Your request does not name ...; the model chose it. Use it anyway?" before it clicks.
- Type into a field while you are in browse mode. Name the field, for example "type hello into the search box". VisionClaw asks first, puts that field into focus mode the way Enter does, types, and reads the field again. The answer says that the field is now in focus mode, and that Escape or NVDA+Space takes you back to browse mode. If the field does not go into focus mode, nothing is typed and you are told. If you do not name a field, nothing is typed in browse mode, because letters would move NVDA's reading position.
- Click something that seems to do nothing. VisionClaw first clicks a link or button the way NVDA does, as Enter does in browse mode. If nothing VisionClaw can see on the page changed, it asks whether to click it with the mouse instead. Say no if the click may have worked somewhere you cannot see, such as a cart, because a second click could do it twice. If the mouse worked, VisionClaw uses the mouse first on that website next time, and says so. It does not remember this on a private page, such as a bank's or a sign-in page.

VisionClaw never types a card number, a security code, an expiry date, a password, a PIN or a social security or bank account number. Put the focus in the field and type it yourself.

### Exploring a page

Say "explore this page" or "what is the best way to get around this page". VisionClaw names the page's landmarks in order, where the main part begins, what the page has, the links of its navigation and its form fields. It then names the NVDA keys that fit this page, the best first. It does not name keys for things the page does not have.

### Headings and moving to a place

- Hear the headings of the page in order with their levels, and how many links, buttons and fields it has.
- Say "summarize this page" to hear the beginning of each part, in the page's own words.
- Say "take me to the heading Refund policy" to put NVDA's reading position there. You can read on from there with NVDA's own commands.
- Say "go back, forward or reload" to move between pages.

### Why a form will not send

Say "Why won't this form submit?", "which fields did I miss" or "Put my focus in the first required field I still need to complete". VisionClaw names the fields the page marks as not valid, the required fields that are empty, and the page's own error messages, each with its field. It puts NVDA's reading position on the first of them. Nothing on the page is changed.

Where the page tells NVDA nothing, VisionClaw measures the picture of the page. It names a field outlined in red and a line written in red, and puts NVDA's reading position on the first. No model looks; this is measured from the pixels. Only the fields on the screen at that moment are measured. Scroll and ask again for the rest.

### Shopping and booking

#### Options and colours

Say "Look at the product photo, is this jacket navy blue or black?". VisionClaw measures the main colours from the photo's pixels and says them first, then the model's answer.

Say "Select the dark blue colour option". VisionClaw chooses an option by its name. For a swatch with no name it uses the measured colour. Afterwards it says what the page marks as chosen. Say "Is the 256GB option selected?" to hear the page's own state.

#### Seats

Say "Find a free window seat near the front". VisionClaw reads the seat map from the names of its seats, or from its picture and legend. It says the best few seats with the reason for each, and clicks one after asking.

Where the map does not say which seats are at a window or an aisle, VisionClaw works it out from the seat letters or from the gaps between columns, and says that it did. Where the map does not say where the wing is, VisionClaw says so.

For a group, say "Find two seats together" or "choose three seats together in row 12". VisionClaw finds free seats in one row, side by side, never with the aisle between them, for as many people as you say. It asks one question for the whole group, then presses each seat. Afterwards it says what the map shows of each.

#### What is asked before a purchase

Before VisionClaw presses a button that buys, books or pays, it reads you what the page says is to be paid, word for word. It then always asks, whatever your settings say. This holds for a click and for a task worked through step by step.

## Making a website or program accessible

Some websites and programs get in the screen reader's way. They have buttons with no name, feeds that never end, video players whose buttons hide, and things you can click that are not buttons. VisionClaw can inspect the place you are in, tell you what is in the way, and make fixes that stay.

### Checking a page or window

Say "do a deep inspection of this website", "inspect this window for accessibility problems" or "what is wrong with this button". VisionClaw reads every control NVDA knows there. It watches for a moment to see what changes by itself, and compares the picture of the page with its text. It then tells you in plain numbered sentences what it found and which of it an add-on can fix. Nothing is changed by inspecting.

### Making fixes

Say "fix all of it" or "fix number 2". Or say what you want in your own words:

| What you want | What to say | What it makes |
|---|---|---|
| Keys to move between items | "Give this site keys to move between posts" | Two keys go to the next and the previous post, result, video or other repeated item. On a page that loads more as you go, the same key finds the new ones. |
| A key that presses a control | "Make NVDA+Alt+P press the Play button on this page" | One key presses a control by its name, wherever you are on the page, under whichever name it has at the moment, such as Play or Pause. |
| A key that reads | "Make a key that reads the time" | One key reads a part of the page or window. |
| A name for a control | "Name the focused button Share on this website" | A control without a name gets one. |
| Being told of a change | "Tell me when the inbox count changes" | You hear a part's new text whenever it changes. |

Before a fix asked for in words is made, VisionClaw checks what the model chose against your own words. The control your request names is the one that gets the fix, whatever the model wrote. The items to move between are read from your own words, and the name you give is the name used. Where the model chose a control, a kind of item or a name that your request does not say, the question before the fix is made begins with a sentence that says so, such as "Your request does not name Mute; the model chose it."

For a name, VisionClaw uses what the page's own code says the control is. Where the code does not say, the model that sees looks at the control's picture. It names the control in one to three words that say what it does, never its colour or shape, and you are told that the name is a guess. "Play button" becomes Play, since NVDA says the kind itself.

For behaviour these five kinds of fix cannot give, the coder model can write an add-on. See Add-ons written by VisionClaw.

### What you are asked first

Before anything is turned on, VisionClaw tells you exactly what will be made and asks.

VisionClaw keeps the fixes for one website (in any browser) or one program together in one add-on, named "fixes" and then the site or program. The add-on starts with NVDA from then on. Outside that website or program, its keys do what they always do.

No model writes this add-on's code. It is put together from fixed parts and the list of your fixes, so VisionClaw can tell you exactly what it does. It works the same in Chrome, Edge, Brave and other Chromium browsers and in Firefox.

| What you want | What to say |
|---|---|
| A normal add-on file to install for good, or to share with someone who uses the same site | "Save the add-on ... as a file", with the add-on's name |
| The add-on gone | "remove the add-on", with its name |

### What VisionClaw remembers about the place

After a deep check, VisionClaw keeps in a Markdown file for that program or website:

- how each control is worked;
- names read from pictures;
- what drew the window (its class, which tells the toolkit or game engine);
- what each check found.

The file is in the folder `access` of VisionClaw's data folder, for example `access\reaper.md`. A control that was settled before is not looked at again: the next check gives the same answer at once. When VisionClaw writes an add-on for that program, the lines that fit your request go with it.

The file is yours. Read it, change any line or delete it. VisionClaw only adds lines, and reads the file as you left it.

### A state that may be missing

The report says when tabs report none of them as selected, and when buttons that open or show something do not say whether they are open. Ask "which tab is selected" or "what is open here". The model that sees reads it from the picture and says that it was read from the picture.

### When the picture and the report disagree

Where the picture and what is reported say different things about how a control is worked, VisionClaw offers the model for hard cases, if it is on your computer. See Models.

### What it cannot fix

- A control that nothing in the page's or program's code tells apart from others cannot be named reliably. The report says how many those are.
- A window NVDA cannot read at all cannot be fixed this way. Use its picture instead: say "list what is in the window", give the program an app helper hotkey, or use pointer mode.
- Sites change. A fix that no longer finds its control says so instead of doing something else.

### A whole program, window after window

A program has many windows: its main window, its dialogs, its settings, its wizards. VisionClaw can make the whole program accessible, one window after another. It knows that all of the windows belong to that program, however many there are.

#### Starting

In the program, press NVDA+Alt+C and say "make every window of this program accessible". You can also say "learn all about this window, make a plan to fix its accessibility issues, then fix them". VisionClaw:

- learns the window in front with the deep inspection, the same as "do a deep inspection of this window";
- names controls without a name from their pictures while they show. A control named in one window keeps that name in every other window of the program;
- puts the window on the program's map and its fixes into the program's plan, and says them step by step;
- asks you once, then makes every planned fix of every window it knows, in the program's one fixes add-on. Hotkeys for dials, sliders and held controls of the window in front are asked about on their own;
- says what is left.

#### Only learning and planning

Say "learn this window", "learn this window too" or "learn this window and make a plan to fix it". Nothing is changed. Later, say "make the planned fixes for this program".

#### Other windows

After you asked once in a program, move to another window of it and stay a moment. VisionClaw learns that window by itself, from NVDA's facts only, with no picture and no model. It says in one sentence what it found, such as "VisionClaw learned this dialog of notepad: 1 problem, 1 step for it in the plan." It never makes a fix by itself.

The setting "When you move to another window of a program VisionClaw is making accessible" has three choices:

- "Learn it and tell me in one sentence", the choice at first;
- "Learn it quietly";
- "Only when I ask".

| What you want | What to say |
|---|---|
| Stop learning windows of one program | "stop learning windows of this program" |
| Start again | "keep learning the windows of this program" |
| Learn a page of a website | "learn this page" |
| Forget the windows learned of a program | "forget the windows of this program" |

VisionClaw asks before it forgets. The fixes already made stay in the add-on until you remove it.

#### How VisionClaw knows a window again

VisionClaw knows a window by its window class and its title, with what changes left out. "Untitled - Notepad" and "notes.txt - Notepad" are one window of Notepad. A fix found in several windows is one step of the plan and works in all of them, because a program's fixes add-on works in every window of that program.

#### The plan

The plan puts the simplest remedies first: names for controls, being told when a part changes, keys that press or read a control, keys that move between items. Next come the steps that need their window open: controls to be named from their pictures, and hotkeys for dragged or held controls. Last comes what no add-on can fix, with what to do instead.

Each step says which windows it is for and whether it is made. VisionClaw reads that from the program's add-on itself. Ask "what's the plan for this program", "what's left to fix in this program" or "which windows of this program have you learned". Every window is named.

#### What else VisionClaw uses

- Memory. Steps about what you asked VisionClaw to remember about the program, and what you wrote yourself on its scratchpad, come first.
- The program's file. The map and the plan are two sections of the program's access notes, such as `access\notepad.md` in VisionClaw's data folder. Read it, change it or delete lines.
- NVDA's log. After a window is learned, VisionClaw says the recent errors, freezes and developer info that NVDA logged.
- Questions. "What problems did you find in the windows of this program" is answered from the map. You can rewrite the instructions for that answer in How VisionClaw answers, in the settings, under "Answers about the windows of a program VisionClaw is making accessible".
- Requests. While you are in such a program, "the other windows" means its windows.

#### Limits

A program's add-on holds at most 80 fixes. At most 8 of them can tell you of a change. Its keys run out first: it has 20 single keys and 6 pairs of keys. VisionClaw says so when it reaches a limit and leaves the rest for later.

Controls of a window that is not open cannot be named from their pictures. The plan says to move to that window.

## How a window is laid out

VisionClaw tells you in words how a window is laid out: its parts from the top down, what is in each, the shortcuts it shows, what is next to what, and where you are in it. It presses nothing, clicks nothing and types nothing, and the focus does not move.

### Asking for the layout

In the window, press NVDA+Alt+C and say "how is this window laid out". The answer is short. It says what the window is and gives one sentence for each part, with its first few names and how many more there are. It then tells how to move, names the first shortcuts, and says where the focus is.

Say "tell me more" for every part with everything in it. The short answer says how much more there is. The long one leaves nothing out.

### Quick and deep looks

You choose how VisionClaw learns a window.

- A quick look uses the window's picture alone: the text read in it, where things are in it, and what the model that sees names there. NVDA is not asked. It is fast and works where NVDA knows nothing, as in many games. A picture shows no shortcuts and not what holds what, and a name that was only seen is said as a guess, with "probably". Say "do a quick learn of this window" or "learn this window from the picture".
- A deep look asks NVDA about every control, one by one: its kind, name and shortcut, what it is inside of, what labels it, what it controls, and its place among the things like it. Then it uses the picture for what NVDA does not tell, such as a button without a name. A deep look takes longer and says how far it is. NVDA+Alt+X stops it. Say "deep learn this window" or "learn this window in depth".

Where your words name neither, the setting "How VisionClaw learns a window, when you name neither a quick nor a deep look" decides. It has three choices:

- "Ask me each time";
- "A quick look, from the window's picture alone";
- "A deep look: NVDA is asked about every control, and the picture is used for the rest", the choice at first.

Where NVDA knows almost nothing of a window, a deep look falls back to the picture by itself and says so. With NVDA's screen curtain on, no picture is taken, and VisionClaw says that.

### What you can ask next

Each answer comes from what was learned.

| What you want | What to say | What you hear |
|---|---|---|
| The keys | "only the keys", "list the shortcuts of this window" | Every shortcut the window shows, part by part; how each kind of control is worked from the keyboard; NVDA's own keys that read the title, the focus and the status bar. |
| Where a thing is | "where is the Save button", "where's the search box" | Its part, what comes before and after it, what is left, right, above and below it, its shortcut, and how to reach it. |
| What is around a thing | "what is next to the volume slider", "what's below the toolbar" | What is around that thing. |
| One part | "what's in the toolbar", "what does the menu bar have" | That part with everything in it. |
| How controls relate | "how are the controls in this window related" | What holds what, which text labels which field, and what one control controls. VisionClaw says each only where NVDA says so, and never guesses the order the Tab key takes. |
| The layout alone | "only the layout" | The parts and what is beside each, without their contents. |
| A tour | "give me a tour of this window" | One part at a time. Say "next", "go back", "go to the status bar" or "stop the tour". |
| A menu's items | "what's in the File menu", "read me the Edit menu", "list the items of the View menu" | Each item with its shortcut, and whether it opens a submenu, is checked or is unavailable. |
| What is new | "what changed in this window since last time" | VisionClaw learns the window again and says what is new, what is gone, and how much is as before. |
| Forgetting | "forget the layout of this window", "forget the layout of this program", "forget all the layouts you learned" | VisionClaw asks first. |

Reading a menu is the one time learning presses something. VisionClaw opens that menu of the menu bar with its own action, reads its items from NVDA, and presses Escape until the focus is out of the menu again. If the focus is not out, VisionClaw says so. Nothing is chosen, and nothing of it is kept. Where the menu bar has no menu of that name, VisionClaw names the menus it has. "Open the File menu" opens it the same way and leaves it open: VisionClaw then says the item you are on, or that the menu did not open. The arrow keys move through it, Enter chooses an item, and Escape closes it.

Right after a layout was told, short words are enough: "more", "only the keys", "only the layout", "more about the toolbar". They are taken as being about that window for ten minutes.

### Kinds of program and web pages

VisionClaw knows what matters first in these kinds of program: word processor, text or code editor, spreadsheet, chart, music or audio program, math editor, braille software such as Duxbury and BrailleBlaster, game launcher such as Steam, game, email or chat program, file manager, terminal, media player, installer, PDF reader, remote desktop, settings window and web page. For the kind it finds, VisionClaw says which part holds the main work and points out what such a program usually has. It adds one sentence about that kind of program.

This knowledge is data in the file `lenses.md`. You can add your own `lenses.md` in VisionClaw's data folder. A row of yours takes the place of VisionClaw's row with the same name. The file holds no key of any program: a program's keys are only those the program itself shows.

A chart or graph is a picture to a screen reader. VisionClaw asks the model that sees about its kind, its title, what each axis measures, its legend, the highest and the lowest value, and how the values go. A word or number that VisionClaw did not also read in the picture is said to be read by eye. Exact numbers are better read in the table the chart was made from.

A web page is longer than what shows, so VisionClaw tells its parts in their order and not by where they are. It also says which controls make NVDA switch to focus mode on Enter. For a page's landmarks and headings, say "explore this page".

### What is remembered

VisionClaw keeps what it learned as one Markdown file for each program or website, in the folder `layouts` of VisionClaw's data folder. Read it, change it or delete lines.

- The file holds how a window is built. It never holds what you typed, what a field held, or the names of the items of a list. What looks like a secret is written as [hidden].
- A quick look never takes the place of a deep one in the file. A deep look takes the place of whatever was there.
- Asked again later, VisionClaw tells the window from the file, with the day it was learned, and says how to learn it anew.
- A question about one thing in a window that is not on file, such as "where is the Save button", is looked up in what NVDA knows at that moment and is not kept.

A question about the window, where something is in it, its keys or what is next to what is answered from the file. You can rewrite the instructions for that answer in How VisionClaw answers, in the settings, under "Answers about how a window VisionClaw learned is laid out". The program's learning scratchpad gets one line for each window.

The request "learn this window", which inspects a window for accessibility problems, also leaves a lesser record of the window's layout: kinds, names and what holds what, without places and without shortcuts. The file marks it as a light look. A quick or a deep look takes its place. Windows that VisionClaw learns by itself as you move through a program leave none.

### Private places

In a private place, VisionClaw tells you what it finds and keeps nothing of it. Nothing it learned elsewhere is used there. A private place is a password field or password manager, a banking, health, tax or sign-in page, private browsing, a remote session, or any time the screen curtain is on. VisionClaw never learns its own windows.

### Limits

VisionClaw says when it reaches a limit.

- A deep look asks about up to 300 objects one by one, for at most a minute. Of the items of one list, tree or table it asks about the first 12. The rest are counted by their kind and name.
- In one look, up to eight controls without a name are named from their pictures.
- The file keeps 80 windows for a program and 300 parts for a window.

### How a sighted person works a control

When VisionClaw inspects a window, a page or one control, it also works out how a sighted person works what is there. For controls whose kind NVDA can tell, that is known: a button is clicked, a field is typed into, a slider is dragged.

Controls whose kind NVDA cannot tell are put to the models, one small question each. The model that sees looks at the control's picture, and the coder model reads what a deep query found. VisionClaw compares their answers. The report says who said what, and that a model can be wrong.

### A deep query of one control

With a control focused, say "do a deep query of this control" or "how would a sighted person use this". A deep query asks everything that can be asked without touching the control:

- what NVDA reports;
- what Windows UI Automation and the older accessibility interfaces offer for it, such as an action to press it or a value that can be set;
- its window, and which toolkit or game engine draws it;
- the text NVDA's off-screen model caught being drawn;
- what Windows itself finds at that spot.

From that, VisionClaw chooses the fix: a key that presses a control the Tab key never reaches, arrow keys for a control that is dragged or turned, a name for one that has none, or advice where no fix is known.

## Working the mouse from the keyboard

VisionClaw lets you click, right-click, double-click, drag and scroll controls that give a screen reader nothing to hold on to. You can ask in words, work in the overlay, or use pointer mode.

### Asking in words

VisionClaw finds the item in the window's picture and does it.

| What you want | What to say |
|---|---|
| Right-click an item | "Right-click the file icon" |
| Double-click an item | "double-click the folder" |
| Rest the pointer on an item | "point at the Help button" |
| Drag an item onto another | "Drag the file onto the Trash" |
| Drag an item in a direction | "drag the volume slider to the right a little", "drag the handle down 50 pixels" |
| Scroll | "Scroll down", "scroll up a little", "scroll down a page", "scroll this window to the bottom", "scroll right" |

VisionClaw asks first, except for pointing, which changes nothing. When you name the items yourself, as in "drag the New Game button onto the Quit button", your own words decide which items are meant.

Before a drag, VisionClaw checks what to drag and where against your own words. Where your words name both items, or an item and a direction, those are used, whatever the model chose. VisionClaw asks first, whatever your settings say, where the model chose an item your request does not name, or a direction your request does not say. The question begins "Your request does not name" or "Your request does not say which way to drag", and says what the model chose. Answer No, leave it, and nothing is dragged.

Scrolling turns the mouse wheel in the middle of the window, or over the control you are on. VisionClaw compares the window's picture before and after, so it can tell you whether anything moved: at the end of a list it says that nothing moved. Where the window shows a scrollbar, you also hear in percent how far along the view stands. The wheel is never turned over a slider, a combo box or a similar control, where it would change a value.

Dragging works on windows that VisionClaw reads from their picture, not on the parts of a web page that NVDA already reads. Use pointer mode there.

### In the overlay

In the overlay, NVDA+Alt+O, these keys work on any item. See Programs and games NVDA cannot read for the rest of the overlay.

| Key | What it does |
|---|---|
| Enter or Space | Clicks the item. |
| Shift+Enter | Double-clicks the item. |
| A | Right-clicks the item. |
| G | Picks the item up. Press G on another item to drop it there. |

### Pointer mode

Pointer mode is for a control, canvas or game where nothing can be listed. Press NVDA+Alt+K, or ask "make this control keyboard navigable". The arrow keys then move the mouse pointer inside the window. All other keys keep working as usual.

| Key | What it does |
|---|---|
| Arrow keys | Move the pointer one step. With Shift, a fine step. With Control, a far step. |
| Enter or Space | Clicks. |
| Shift+Enter | Double-clicks. |
| A | Right-clicks. |
| G | Holds the mouse button down. Move with the arrow keys, then press G again to let go. This is a drag done by hand. |
| I | Turns the mouse wheel up about a page, where the pointer is. With Shift, one notch. |
| K | Turns the wheel down about a page. With Shift, one notch. |
| J | Turns the wheel left about a page. With Shift, one notch. |
| L | Turns the wheel right about a page. With Shift, one notch. |
| S | Finds the scrollbars in the window's picture, says where one is and how far along it stands, and puts the pointer on it. Press S again for the next one. G then holds it, the arrow keys move it, and G lets go. |
| D | Tries what is under the pointer as a dial or slider. See Dials, knobs and sliders. |
| T | Rests the pointer where it is and says what appears, such as a tip, a menu that opens by itself or a preview. |
| C | Clicks the moment what is under the pointer changes. It watches for up to half a minute. |
| Shift+C | Sounds a tone instead of clicking, so that you press Enter yourself. |
| W | Has the vision model say what is at the pointer. |
| R | Reads the text at the pointer. |
| P | Says where the pointer is in the window. |
| B | Brings the pointer back to the middle of the window. |
| M | Changes how the mouse is moved, for a game that reads the mouse directly. See Games that read the mouse directly. |
| H | Repeats these keys. |
| Escape | Turns pointer mode off. |

A short tone tells you how high the pointer is in the window, and a low tone that it has reached the edge. Any key of pointer mode stops a watch started with C. Steps follow your screen's scaling and the size of the window, so a step looks the same on a small laptop screen and on a large 4K one.

A click or a turn of the wheel waits until you have let go of Shift, Control and Alt, because held down they change what the mouse does in most programs. If they stay down, nothing is done and you are told.

The mouse button never stays down. It comes up when you press G again, when you click, and when you turn pointer mode off.

Every key of pointer mode is one that every keyboard has: letters, the arrow keys, Enter, Space, Escape, Shift and Control. Where your keyboard has them, the Applications key or Shift+F10 also right-clicks, Page Down and Page Up also turn the wheel, and Home also goes to the middle.

### App helpers

An app helper can right-click or double-click its item as well as click it: say "give this program a hotkey that right-clicks the canvas". A helper can also hover over its item and say what appears, or hold the mouse button down on it until you press the hotkey again.

### Scrollbars and other controls made for the mouse

"Inspect this window" also looks at the window's picture. VisionClaw finds scrollbars by their look, and the vision model is asked what else is worked with the mouse, such as sliders, switches or a drawing area. You are told what was found and how to work it from the keyboard. What the vision model names is marked as its view, because it can be wrong.

Scrollbars that appear only while the mouse is over them, and scrollbars in the middle of a window, are not found by their look. The wheel still scrolls there.

## Controls that need more than a click

Some controls are worked by neither a click nor a drag from one thing to another. VisionClaw does each of these from the keyboard and tells you afterwards what happened.

### Hovering

Say "Hover over the Help icon". The pointer rests on it, on a web page too. VisionClaw compares the window before and after, and you hear the text that appeared, such as a tip or a menu that opens by itself, or that nothing appeared. VisionClaw asks nothing first, because pointing changes nothing. The pointer stays there, so you can list what is in the window again and click what opened.

### Holding the button down

Say "Press and hold the Record button for 3 seconds" or "long-press the app icon". The button is never left down. It comes up when the time is over, when you stop the request, and after one minute at the latest.

For a button you hold as long as you need it, such as push to talk, ask for a hotkey: "make NVDA+Alt+3 hold down the Talk button". The first press holds the button. The second press, or Escape, lets go. After two minutes the button lets go by itself, and VisionClaw says so.

### Gestures

Say "Swipe left on the card", "flick up", "draw a circle on the canvas" or "draw a line down then right with the right button held down".

- A swipe or a line needs its direction.
- A shape needs its name: a circle (clockwise or anticlockwise), a tick, a zigzag, a square, a triangle, a cross, or one of the letters L, V, Z, N, M and W.
- Say small, large or a percentage for the size, and slowly or flick for the speed.

For any other shape, use pointer mode: G holds the mouse button, the arrow keys draw, and G lets go.

### Timing

To click the moment something changes, say "Click the Go button as soon as it changes" or "click Catch when it appears, wait up to 2 minutes". Without a time VisionClaw waits 30 seconds, and at most 5 minutes. To click in a steady rhythm, say "Click the cookie 20 times" or "click the drum 8 times, twice a second".

VisionClaw looks about 25 times a second, so the click comes a moment after the change. What must be hit more exactly can be missed. Something that moves all the time has no single moment that VisionClaw can tell. VisionClaw says so and clicks nothing.

### Other clicks

| What you want | What to say |
|---|---|
| Another mouse button, or more clicks | "Middle-click the link", "triple-click the paragraph" |
| A click with a key held down | "control-click the second file", "click Photo 3 with the Shift key held down" |
| A click at a place on a thing | "Click the seek bar 30 percent across", "click the right end of the timeline", "click the top left corner of the map" |
| Larger or smaller | "Zoom in", "zoom out" |

The key goes down before the click and always comes up after it. Zooming turns the mouse wheel with the Control key held down, and you hear whether anything changed.

A pad, a colour field or a joystick that is dragged in any direction is worked in pointer mode. G holds the button, the arrow keys move it both ways, and G lets go.

### Finding these controls

"Inspect this window" or "inspect this page" also tells you which controls are worked in one of these ways. VisionClaw knows it where a control's own name or description says so, such as "Hold to record" or "Swipe to unlock". It also uses what Windows, NVDA and the web page report about the control. For a control whose kind NVDA cannot tell, the models look at its picture. The report says who said what, because a model can be wrong.

For a control that is hovered over or held down, say "fix it". VisionClaw makes a hotkey that rests the pointer on the control and says what appears, or one that holds the button down until you press it again. For the other controls the report says what to ask for.

VisionClaw cannot drag between two different windows.

## Fingers and pressure

Some programs are made for a touch screen or a pen: a map that is pinched, a photo that is turned with two fingers, or a drawing program where pressing harder gives a thicker line. Windows lets a program touch the screen as fingers would and press as a pen would, and VisionClaw uses that for you. You need no touch screen and no pen.

### Fingers

| What you want | What to say |
|---|---|
| Pinch | "Pinch the map" |
| Spread | "spread two fingers on the photo", "zoom in with two fingers" |
| Swipe | "swipe left with three fingers" |
| Turn | "turn the picture 90 degrees clockwise with two fingers" |
| Tap | "double tap the Start icon" |
| Touch and hold | "touch and hold the Record button for 2 seconds" |

VisionClaw uses one to five fingers. Say a little, a lot or a percentage for how far, and slowly or flick for how fast. Name the thing to touch. Without a name, VisionClaw touches at the mouse pointer or in the middle of the window.

### Pressure

| What you want | What to say |
|---|---|
| A hard press | "Press hard on the drum pad" |
| A press with a number | "press the pad at 70 percent pressure for 2 seconds" |
| A line with changing pressure | "draw a line to the right with the pressure rising" |
| A light stroke with the pen | "draw a circle with the pen, lightly" |
| A firm stroke with the pen | "erase a zigzag with the pen, firmly" |

The words lightly, firmly, hard, as hard as it goes, a number of percent, rising, falling, or "from light to hard" say how hard. VisionClaw presses as a pen would. With "with a finger" it presses as a finger, which also reports how hard.

### More than one way

VisionClaw looks at the window before and after a touch. If the touch changed nothing, the program probably takes no touch, and VisionClaw uses the mouse wheel instead. It uses the wheel with Control for a pinch or a spread, and the plain wheel for a swipe with two fingers. You are told which way worked, and VisionClaw keeps that for the program. Nothing stands in for a turn with two fingers. If that changes nothing, you are told so.

### What VisionClaw asks, and what it lifts

VisionClaw asks first. Whatever it puts down is lifted again: when the gesture is done, when you stop the request, and when something fails.

On a computer with a touch screen, NVDA takes every touch for itself. For the moment of a gesture, VisionClaw puts NVDA's own touch gestures aside and puts them back right after. It always asks before it does that, whatever your settings say, and it does not change NVDA's setting.

### Limits

- Pressing as a pen needs Windows 10, version 1809, or later. On an older Windows, one finger presses instead.
- A program that reads a drawing tablet through the tablet's own driver, and not through Windows, takes no notice.
- VisionClaw can see whether the window changed. It cannot tell whether the program felt how hard it was pressed.
- A program that runs with more rights than NVDA, such as one started as administrator, cannot be touched.

## Games that read the mouse directly

Many games take no notice of where Windows' mouse pointer is. They listen to how far the mouse itself moves. Some turn the view with it and show no pointer. Others draw a pointer of their own. VisionClaw can move the mouse itself, by a number of its own steps, which such a game sees as it sees a hand moving the mouse.

### Telling VisionClaw how the game uses the mouse

Tell VisionClaw once. It asks, keeps your answer for the program, and uses it whenever the game hides Windows' pointer. Where Windows' own pointer shows again, as in many menus, the usual way is used.

| What you want | What to say |
|---|---|
| The mouse turns the view | "the mouse turns the view in this game" |
| The game draws its own pointer | "this game has its own mouse pointer" |
| Hear what is kept | "How does this game use the mouse?" |
| Forget what is kept | "Use the normal mouse pointer again" |

The answer to "How does this game use the mouse?" says what is kept and what Windows reports, such as that the pointer is hidden and kept inside the window. "Inspect this window" reports the same, and what to tell VisionClaw then.

In pointer mode, M changes how the mouse is moved between Windows' pointer, the game's own pointer and a view that the mouse turns, and keeps your choice for the program. For a view, the arrow keys move the mouse itself and Enter clicks where the game aims. See Pointer mode.

### A view the mouse turns

Say "Turn left", "turn right a lot", "look up a little", "turn around" or "turn right 500 steps". VisionClaw moves the mouse itself and tells you whether the view changed.

How far a game turns for one step differs from game to game, and VisionClaw does not know it until you say. Say "direct mouse movement is too fast" or "too slow" to change it. VisionClaw keeps that for the game.

### A pointer the game draws itself

Clicking, holding, dragging and gestures on things you name work again. VisionClaw pushes the game's pointer into the corner of the window and counts from there. The first time, it measures how fast the game moves its pointer, by moving it three times and comparing the pictures. If clicks land beside what you name, say that the pointer is too fast or too slow, or say "measure the game's pointer".

### Limits

- A game that refuses movements made by a program, as some games with cheat protection do, cannot be worked this way.
- Measuring a game's pointer needs the pointer to be the only small thing that moves in the picture.

## A game controller

When a game controller is connected, VisionClaw notices it and says so in one sentence. An Xbox controller, and any controller Windows reads the same way, is fully known. A controller of another make is read through Windows' older joystick interface, with its buttons taken to lie where they lie on most controllers. That may not fit yours, and VisionClaw says so.

### Controller mode

Controller mode makes the controller a way to work any window. To turn it on, hold the controller's View and Menu buttons together for a second, press NVDA+Alt+J, or say "turn on controller mode". The View button turns it off. Out of controller mode, VisionClaw leaves the sticks and buttons alone, so you can play with the controller as always.

| On the controller | What it does |
|---|---|
| Left stick | Moves the mouse pointer in the window: a small push slowly, a full push fast. When it comes to rest, you hear what NVDA finds under the pointer, and feel a short buzz when that is something else than before. At the window's edge the pointer stops, with a buzz and a low tone. |
| Direction pad | Moves the pointer one step. |
| A, B, X | Click, right-click, double-click. |
| Y | Says what is under the pointer. |
| Right trigger | The mouse button, for as long as you pull it. Pull, move the stick and let go to drag, or keep it pulled to hold something down. |
| Left trigger | Presses like a pen, as hard as you pull it, for drawing and for controls that feel pressure. |
| Right stick | Turns the mouse wheel. Pressed in, it moves the mouse itself instead, for a game that reads the mouse directly. Pressed in again, it turns the wheel. |
| Left stick pressed in | Says where the pointer is in the window. |
| Left shoulder button, held | Makes the stick slow and exact. With it, A clicks the moment what is under the pointer changes, B rests the pointer and says what appears, X tries what is there as a dial or slider (the direction pad then works it), and Y reads the text there. |
| Right shoulder button, held | Makes the stick fast. With it, right and left on the direction pad jump to the next and the previous thing found in the window's picture and say its name. Up looks at the window again. Down finds the scrollbars. A holds the mouse button until you press it again. B clicks with the middle button. X changes how the mouse is moved. Y has the picture at the pointer described. |
| Menu | Says all of this. |
| View | Turns controller mode off. |

### A button as a hotkey

Give a button a job in a program by saying "Make the X button on my controller click Play", "let the left shoulder button of my controller read the score" or "make up on the d-pad of my gamepad hold down the Talk button". The button then does that in this program, in controller mode or out of it, whenever the controller is connected. VisionClaw finds its thing by name each time. To remove a button's job, say "Remove the X button on my controller".

### Asking about the controller

Ask "Is a controller connected?", "What do the buttons on my controller do?" or "How do I drag with the controller?". VisionClaw answers from its own notes and from what Windows reports.

### Setting

The setting Game controller is in NVDA's settings, under VisionClaw. It has three choices:

- Tell me when one is connected, and listen for its View and Menu buttons held together. This is the default.
- Listen for its buttons, but say nothing when one is connected.
- Do not look for a game controller.

### Limits

- VisionClaw cannot press a controller's buttons for you. A game that is only worked with a controller needs your hands on it, and VisionClaw then describes the screen.
- The buzz may not come at all, because Windows gives a controller's motors to the program in front. Every buzz has a sound or a spoken word beside it.
- What the triggers hold, the mouse button or the pen, comes up when you let go, when you turn controller mode off, when the controller is unplugged, and when NVDA closes.

## Dials, knobs and sliders

Some programs, music tools and games have a dial, a knob or a slider that a sighted person drags with the mouse and that takes no keys at all. VisionClaw lets the arrow keys work it.

### Taking hold of a control

Say what you want: "let the arrow keys work the volume dial", "make the gain knob work with the keyboard" or "give me a hotkey for the pan slider".

VisionClaw asks first. Then it finds out how the control is worked: through Windows itself where the program offers its value, else with the mouse wheel, else by dragging it up and down, sideways, or around in a circle. It tries each way one step, puts it back, and compares the control's picture before and after to see what worked.

Where the model chose a control your request does not name, VisionClaw asks first, whatever your settings say. The question begins "Your request does not name" and gives the control. Answer No, leave it, and the arrow keys stay yours. A control you put the mouse pointer on with pointer mode, or the one that has the focus, counts as the one you named.

Where nothing can be named, as in many games, press NVDA+Alt+K for pointer mode. Move the pointer onto the control with the arrow keys (W says what is under it), and press D.

### Keys of a held control

From then on, until you press Escape, these keys work the control:

| Key | What it does |
|---|---|
| Up Arrow or Right Arrow | Turns the control up. |
| Down Arrow or Left Arrow | Turns the control down. |
| Shift with an arrow key | A small step. |
| Control with an arrow key | A large step. |
| T | Goes to the control's top end. |
| B | Goes to the control's bottom end. |
| R | Reads the text at the control. |
| W | Asks the vision model what the control shows. This is a guess. |
| M | Tries another way of working the control. |
| K | Keeps the control under a hotkey for this program. The next time, that hotkey takes hold of it at once. |
| H | Repeats these keys. |
| Escape | Gives the arrow keys back, and puts the mouse pointer back where it was. |

After every press you hear what changed: the text at the control that is new, such as "58 percent", or "Up", or that nothing moved. T and B go on until the control moves no more. Pressing a key of the held control stops that.

Where your keyboard has them, Home does the same as B, and End the same as T. A control kept under a hotkey is stored as its name or its place as a share of the window, and how it is worked. No code is written for it.

### Limits

- A game that reads the mouse directly will not follow a pointer moved this way unless you tell VisionClaw so. See Games that read the mouse directly.
- A control whose change shows nowhere near it cannot be told to have moved.

## When you have a hand on a mouse

VisionClaw works from the keyboard first. At the times you work a real mouse, a trackpad or a game controller yourself, say so, for example "I am using my real mouse". VisionClaw then helps with that instead of leading you back to the keyboard. It uses NVDA's own mouse tracking (NVDA+M), gives directions in words, and says what is under the pointer before you click.

## Asking NVDA about itself

VisionClaw can report what NVDA has and uses, find any NVDA command from a description, look inside the running NVDA, and read every fact NVDA keeps about a control. This chapter covers each of these.

### Speech, braille and drivers

You can ask which speech synthesizer, voice, braille display, braille tables, drivers and add-ons NVDA has and uses, and how they are set.

You can change every setting that the synthesizer in use offers by describing it: voice, variant, rate, pitch, volume and whatever else that synthesizer has. The same goes for the braille display's own settings.

### Switching the speech synthesizer or braille display

A wrong switch could leave you without speech, so VisionClaw switches with care.

1. VisionClaw asks NVDA what is installed and what is in use.
2. VisionClaw refuses a switch that would leave you with neither speech nor braille, such as "No speech" with no braille display connected, and says why. It also refuses a speech volume that is too quiet to hear when there is no braille.
3. VisionClaw always asks before it switches, whatever your settings say. Where your request names a synthesizer or display that is installed, for example "switch to eSpeak", that one is used. Where it names none, for example "use a different synthesizer", the model chooses, and the question begins "Your request does not name the synthesizer", gives its name and says that the model chose it.
4. After the switch, you confirm that the new synthesizer or display works. If you do not answer within 20 seconds, for example because nothing can be heard, VisionClaw switches back by itself.

VisionClaw remembers which drivers could not be started, or had to be switched back, on this computer. It warns you before it tries one of them again.

NVDA commands that can silence or close NVDA are also always asked about first, with a word on how to undo them. These are speech mode, sleep mode, quit and restart.

### NVDA commands found from a description

VisionClaw finds an NVDA command from your description among all the commands that can be used where you are: NVDA's own, those of your add-ons, those of the program in front and those of the web page. Some commands have no description and appear in no list. VisionClaw finds those too, by their names.

A command is found by the word that tells it apart. Several commands may share the word "current", for example, but only one is about the time. When no command fits, VisionClaw says so. It does not run the nearest command.

Before a command is run, VisionClaw checks the command the model chose against your own words. If your words name it, it is run. If they do not, VisionClaw asks first, whatever your settings say. The question begins "Your request does not name the NVDA command", says what the command does and that the model chose it, and ends "Run it?". Answer No, leave it, and nothing is run.

Some commands do something else on a second or third press. NVDA+F12 says the time once and the date twice. One press of the command that reads the window title reads it, and three presses copy it. NVDA says this in each command's own description. VisionClaw reads the description and presses as often as your words ask for. Afterwards it tells you the keys and how often to press them.

| What you want | What to say | What VisionClaw does |
|---|---|---|
| The date | "what is the date" | Presses the command twice. |
| The time and the date | "the time and the date" | Gives both. |
| What a key does | "What does NVDA+F12 do?" | Answers from the list of commands. It does not press the key. |
| Which keys do a job | "which keys read the status bar?" | Answers from the same list. |

### Everything inside NVDA

This section is for people who write add-ons. VisionClaw can look into the running NVDA itself. It uses no list written in advance, so it also covers your add-ons and whatever a newer NVDA brings.

To search every loaded module of NVDA and of your add-ons, by name or by description, ask "What does the function api.getFocusObject do?" or "which functions does NVDA have for braille?". VisionClaw says what the thing is, how it is called, what its own help text says, and what it holds or gives back right now.

VisionClaw calls only functions that merely report something and need nothing, such as getFocusObject. It never calls anything that changes something.

To count and list everything in the running NVDA, say "Do a full audit of NVDA". The audit lists:

- every command with its keys;
- every module, class, function, method, property and value, by name;
- the drivers that are installed but not in use;
- how NVDA drives your speech synthesizer and your braille display: the driver's class, its settings, the speech commands it understands, the number of cells, and how its keys are tied to commands.

The list is saved as `nvda-audit.md` in VisionClaw's data folder. Say "and show me the list" to have it opened. An audit changes nothing and sends nothing anywhere.

VisionClaw also has notes on how NVDA is built inside: commands, objects, the path from text to the synthesizer, the path from focus to the braille cells, and the places where add-ons can listen in. The models read them like the user guide. You can ask "how does NVDA talk to a braille display?".

### The facts of one control

Say "Tell me everything NVDA knows about this control" to hear every fact NVDA has about the control with the focus:

- name, kind, value and states;
- shortcut key, position and size, and place among its neighbours;
- program and process, window class, control id and handle;
- the accessibility interface, what can be done with it, what it is inside of, and NVDA's own class for it.

You can ask the same about the navigator object, the window, or what is under the mouse. To hear one fact only, ask for it, as in "what is the window class of this control?". You can ask for any other property by its name.

## Questions answered from NVDA, the program, its window and Windows

A question such as "how do I ...", "what key ...", "what is ..." or "what does this key do" is never put to one place alone. VisionClaw asks four places, in this order, every time:

1. NVDA: every command that works where you are, with its keys; the whole of NVDA's own user guide on your computer; and the help of the add-ons you have installed.
2. The program in front: which program it is and its version, the commands NVDA has for that program, and the hotkeys VisionClaw made for it.
3. Its window: the window's title, the control that has the focus (its kind, name, value, state, place in its list, own key, and what it is inside of), the status bar, and the controls in the window that have keys of their own.
4. Windows itself: which Windows this is, which windows are open, and VisionClaw's notes on the keys of Windows. These cover the desktop, the Start menu, the taskbar, the notification area, switching and closing windows, File Explorer, menus, dialogs, text, copy and paste, and locking and shutting down. The notes come with VisionClaw, were written from Microsoft's page on Windows keyboard shortcuts, and need no internet.

### How the answer is chosen

Each place gives what it has in small pieces. VisionClaw then keeps only the pieces that are about what your question names. Words that only say "with the keyboard" or "how do I" count for almost nothing. So "How can I use the keyboard to navigate my desktop?" is answered with the keys for the desktop, and not with the NVDA command that switches the keyboard layout.

For a question that only points, such as "what does this do", VisionClaw works out whether you mean the program, the window or the control that has the focus. Words such as "this program" or "this button" settle it.

### What the answer says

The answer says where it is from: "From NVDA", "From NVDA's user guide", "From this window" or "From Windows". Where NVDA and Windows both have an answer, as for copying text, you get both, NVDA's first.

A larger model puts the pieces into its own words. A very small model gives you the best piece word for word.

When nothing is about your question, VisionClaw says so in one sentence and names what it asked. When pieces were found but none answers the question, you hear "Nothing that was found answers that", and the nearest piece is given as only the nearest.

If a model's answer names a key that nothing VisionClaw looked up has, such as a "Jump key" that no keyboard has, you get the words that were found instead.

Asked what a key does, as in "what happens if I press NVDA+F12", VisionClaw looks it up and never presses the key.

### What was asked

In the Last task box you can read what was asked. Three lines begin "Asked NVDA", "Asked the program" and "Asked Windows".

## The add-ons you have installed

VisionClaw reads from the running NVDA which add-ons are installed, what each says about itself, its help and its commands. A new add-on is known the next time you ask.

| What you want | What to say |
|---|---|
| The list of add-ons, with versions and whether each is on | "Which add-ons do I have?" |
| What an add-on does | "What does the Clock add-on do?" |
| An add-on's keys where you are now | "Which keys does it have?" |
| How to do something with an add-on | "How do I set an alarm with the Clock add-on?" |
| The add-on that does a job | "Is there an add-on that reads math?" or "which of my add-ons can tell me the date?" |
| An add-on's command run for you | "say the date with the Clock add-on" |

Answers come from what the add-on says about itself, its commands and keys where you are now, and its own help. For a job, VisionClaw names the add-on that says it does this, with its key written as the add-on writes it. It says when that add-on is turned off.

An add-on's commands are NVDA commands, so VisionClaw can find and run them for you. VisionClaw can also change an add-on's settings when the add-on keeps them in NVDA's configuration. The help texts of the add-ons that are on are read up on like NVDA's own user guide.

VisionClaw removes and turns off only the add-ons it wrote for you. It never does that with any other add-on. It can get an add-on someone else wrote for you; see the next part.

### Getting an add-on someone else wrote

VisionClaw can get an add-on from NVDA's own Add-on Store, or from an add-on's page on GitHub, and hand it to NVDA to be installed.

| What you want | What to say |
|---|---|
| To find add-ons in the store | "search the add-on store for braille" |
| An add-on from the store | "install the add-on clock from the add-on store" |
| A newer version of it | "update the add-on Clock from the store" |
| An add-on from its page on GitHub | "install the NVDA add-on at github.com/nvdaes/clipContentsDesigner" |

What happens:

1. VisionClaw looks in the list NVDA's Add-on Store keeps for your version of NVDA. For GitHub it reads the project's newest full release. Searching installs nothing.
2. VisionClaw asks, every time. The question says the add-on's name, version, maker, licence and what it says of itself, where it comes from, and how it is removed. It says that an add-on runs inside NVDA and can do whatever NVDA can, and that nobody at VisionClaw has checked it.
3. After a yes, VisionClaw downloads the add-on and checks that it arrived whole.
4. VisionClaw hands the file to NVDA's own installer. NVDA asks its own question, as it does when you open an add-on file yourself. If you say no there, nothing is installed.
5. NVDA has to restart before the add-on works. NVDA asks you about that. VisionClaw never restarts NVDA.

To remove such an add-on, use NVDA's own Add-on Store: NVDA menu, Tools, Add-on Store. VisionClaw does not remove it.

The store's stable version of an add-on is taken. An add-on that the store has only as a beta or a development version is offered too, and the question says so. An add-on from GitHub needs a file ending in .nvda-addon in its newest release, with a size and a SHA-256 from GitHub. In the Windows Store version of NVDA, and where NVDA keeps nothing on the disk, no add-on can be installed, and VisionClaw says so.

### NVDA Coach

NVDA Coach is a free add-on by Tony Gebhard, in NVDA's Add-on Store, that teaches NVDA in lessons of single steps. VisionClaw works with it only when you ask to be coached or taught, and gives as much help as you ask for.

| What you want | What to say |
|---|---|
| One hint from the lesson, and no more | "give me a hint about browse mode" |
| The one step that is about a topic | "coach me on reading the current line" |
| The steps of a lesson, in order | "teach me object navigation step by step" or "give me a lesson on the NVDA menu" |
| The chapters | "which lessons does NVDA Coach have" |
| What you have finished | "how far am I in NVDA Coach" |
| NVDA Coach's own window, opened with its own command | "open NVDA Coach" or "coach me" |

Without NVDA Coach, a request such as "teach me how to ..." is answered from NVDA's own user guide. VisionClaw says once that the add-on exists.

You can also tell VisionClaw how much help you want in general, for example "from now on, give me only a hint" or "always explain things step by step". VisionClaw remembers this and keeps to it in its answers.

### What is new in NVDA

NVDA's own list of what is new in its newest three versions comes with NVDA. VisionClaw reads it when you ask what is new, what changed or what was fixed.

## Which version is installed

Ask "which version of VisionClaw do I have", "what version of NVDA am I running", "what version of Access8Math is installed" with any add-on's name, or "what version of this program is it". VisionClaw says that version and nothing more, for example "VisionClaw is version 1.15.1."

If you ask about several at once, as in "what versions of NVDA and VisionClaw do I have", you hear one line for each. An add-on that is turned off is said to be. An add-on you name that is not installed is said not to be, with the name of the program in front.

VisionClaw reads the version from NVDA itself, from the add-on's own manifest and from what the program tells NVDA. No model is asked and nothing goes online. "Is there a newer version of VisionClaw" still looks on GitHub, after a question. See Updating VisionClaw.

### Where to find a version yourself

If you say you are new to this, for example "I'm a beginner screen reader user, ..." or "I'm new to NVDA", or you asked VisionClaw to remember that you are, the answer also says where to find the version yourself next time:

| For | Where |
|---|---|
| NVDA | Press NVDA+N, then H for Help, then About. |
| An add-on | Press NVDA+N, then T for Tools, then A for the Add-on Store. Its Installed add-ons tab lists every add-on with its version. |
| VisionClaw | Press NVDA+Alt+U to look for a newer version. |

## The JAWS Migration Assistant and ClassicSpeech

Two other add-ons by the same author give VisionClaw more jobs when they are running in the same NVDA. Without them, these jobs are not offered.

### The JAWS Migration Assistant

The [JAWS Migration Assistant](https://github.com/joshknnd1982/jawsMigrator) knows JAWS's keys and their NVDA equivalents. VisionClaw only reads from it and never writes anything of the assistant's.

| What you want | What to say |
|---|---|
| What a JAWS keystroke does, and which NVDA command does the same | "What is JAWS's Insert+F7 in NVDA?" |
| The same, by a command's name | "What is the JAWS say line command in NVDA?" |
| What the last migration brought over | "What did the JAWS migration bring over?" |

For a keystroke, VisionClaw looks it up in JAWS's own key map on your computer, through the assistant. It tells you what it does in JAWS and which NVDA command, with which key, does the same. A question by a command's name needs no JAWS on the computer.

"What did the JAWS migration bring over?" says when the last migration was and from which JAWS. It lists the keys of the assistant's layer, which starts with NVDA+Shift+J.

With the assistant installed, VisionClaw takes you to come from JAWS. If you downloaded the training material, the page for people coming from JAWS is then asked with every question.

### ClassicSpeech

[ClassicSpeech](https://github.com/joshknnd1982/classicspeech-nvda) sets how much NVDA says about each control, in three levels: Beginner, Intermediate and Advanced. It also has speech and sound schemes and voice profiles.

| What you want | What to say |
|---|---|
| Set the level | "Set ClassicSpeech to Advanced." |
| Say less or more | "Say less about each control." |
| List your schemes | "Which speech schemes do I have?" |
| Use one scheme | "Switch to the scheme JAWS Sounds." |
| Turn schemes off or on | "Turn sound schemes off." |
| Open one of its windows | "Open voice profiles." |

VisionClaw asks first, uses ClassicSpeech's own calls, and tells you what the setting was and what it is now. "undo that" puts it back.

Neither add-on has an interface for other add-ons. VisionClaw uses names it read from their source. Where a newer version keeps something differently, VisionClaw says so and changes nothing.

## VisionClaw's own voice

VisionClaw can speak with a voice of its own, set in NVDA's own Speech settings. Say "Customise VisionClaw's voice", or use the command without a key under VisionClaw in NVDA's Input Gestures. VisionClaw asks first. Then NVDA's Speech settings open with the focus on the Voice combo box.

Whatever you choose there is used for what VisionClaw says and for nothing else: the synthesizer, the voice, its rate, pitch and volume. While that window is open, NVDA itself speaks with that voice, so that you hear what you choose. When you close the window, your own voice is back. Your own settings are not changed. Braille is the same either way.

| What you want | What to say |
|---|---|
| Set the voice | "Customise VisionClaw's voice" |
| Speak like NVDA again, keeping the voice for later | "Turn off your own voice" |
| Delete the voice, after a question | "remove VisionClaw's voice" |

VisionClaw's voice is one NVDA configuration profile, called VisionClaw voice, which NVDA applies only to VisionClaw's words. NVDA does the same for say all.

## NVDA's own log

VisionClaw reads NVDA's own log only when you ask. It reads the errors, warnings and information NVDA logged. If NVDA's logging is off, VisionClaw says so and tells you where to turn it on.

### Asking about NVDA's log

| What you want | What to say |
|---|---|
| The errors, and which add-on they came from | "check NVDA's log" or "which add-on is causing errors" |
| Whether NVDA froze | "did NVDA freeze" |
| How NVDA ended last time | "why did NVDA crash" |
| What happened lately | "what just happened in NVDA" |
| What one error means | "explain NVDA error 2" |

VisionClaw tells you each error once, with how often and when, and which installed add-on it came from. It tells you how long NVDA was frozen and where it was working. It also tells you what happened to the speech synthesizer, the sound and the braille display, and how NVDA ended last time.

You can also ask:

- when NVDA started;
- what the developer info said after NVDA+F1, and "compare the last two objects I checked";
- which keys you tried in input help, and which add-on a key belongs to;
- when your settings were last saved;
- whether NVDA Remote is connected.

VisionClaw reads the log itself, without a model. Only when you ask what one error means does a model explain it, and VisionClaw says that this explanation may be wrong.

### What VisionClaw never reads from NVDA's log

At the levels Input/output and Debug, NVDA's log holds every key you type and everything NVDA says. VisionClaw only counts those lines. It never reads them out, never gives them to a model, and never writes them to its own log. Nothing is sent anywhere. The value of a password field in the developer info is never said.

### When NVDA's logging is off

VisionClaw says so and offers to open NVDA's settings at the category Privacy and Security, with the focus on the combo box Logging level. If it could not put the focus there, it tells you. NVDA+Control+G opens NVDA's settings.

The level Info is enough for everything except NVDA's debug warnings. VisionClaw never changes the logging level itself. A level above Info makes NVDA ask its own question first.

### NVDA's log while VisionClaw works

VisionClaw also uses NVDA's log while it works on a request. The check box "Read NVDA's log while VisionClaw works: errors, drivers that fell back and freezes, never what you typed or what was spoken" turns this on and off. It is on at first.

- A step that goes wrong says why. When a step fails or changes something, what NVDA logged meanwhile is added in plain words: an error with the add-on it came from, a speech or braille driver that fell back, or a freeze. A change is not said to have worked when NVDA logged that it did not.
- A question about trouble is given recent trouble. Ask "why did speech stop" or "why is NVDA slow", and VisionClaw takes into account the errors, freezes and driver fallbacks NVDA logged in the last minutes.
- A skill can ask NVDA's log. Each skill names in its file what it wants from the log, in a line that begins "log:". The kinds are errors, add-ons, speech, audio, braille, freezes, session, settings, objects, input help and remote. When the skill is used, at most three facts of those kinds from the last minutes go with its sentences, newest first, each naming the add-on it came from. Nothing is added when nothing of those kinds was logged. Skills you write can have a "log:" line too.
- An add-on for a control you checked uses what NVDA logged about it. Press NVDA+F1 on a control. Within ten minutes, ask VisionClaw for an add-on for "this button" or another control. The role, name, window class and automation ID that NVDA logged about it go with the request, and the add-on must use them exactly. The control's value is never included.

### Saying when NVDA logs an error

The check box "Say when NVDA logs an error" is off until you turn it on. When it is on, VisionClaw says one sentence when NVDA logs an error, and names the add-on it came from. It also says when NVDA was frozen for a while. It does this at most once a minute for each, never about VisionClaw's own errors, and never while the microphone is open. Say "check NVDA's log" to hear more.

### Instructions for answers from NVDA's log

How VisionClaw answers has two instructions for this, which you can rewrite: "Answers taken from NVDA's own log" and "Add-ons written with the developer info NVDA logged about an object".

## Commands on your computer: PowerShell

VisionClaw can find things out and do things on your computer with Windows PowerShell, the command language that comes with Windows. You never read or write a command. You ask in plain words. VisionClaw takes a fixed command of its own for the job, which it calls an ability, fills in the few things your words name, says in plain words what the command does, and runs nothing without your yes.

For everyday jobs no model writes a command. A model at most chooses among the abilities and fills in a small form with words that are in your own request.

### Finding something out

To find something out, say what you want to know. The answer is made for listening: how many first, then each item on a line of its own, with every name and number as it is. Where more was found than is said, VisionClaw says so, and nothing is cut in the middle.

| What you want | What to say |
|---|---|
| Lines of a text that mention a word | "find the lines that mention budget in my notes folder" |
| How many lines a file has | "how many lines are in report.txt" |
| The start of a file | "read me the first ten lines of changelog.txt" |
| The end of a file | "what are the last 20 lines of setup.log" |
| Whether two files are the same | "are old.txt and new.txt the same" |
| A file's checksum | "give me the SHA256 of setup.exe in Downloads" |
| How much room a folder takes | "how big is my Music folder" |
| The largest files | "what are the ten biggest files in Downloads" |
| Files that are there twice | "are there duplicate files in my Pictures folder" |
| How often each line comes | "how often each line comes in names.txt" |
| One column of a table file | "read the City column of table.csv" |
| Services | "which services are running", "is the print spooler service running" |
| What starts with Windows | "what starts by itself when Windows starts" |
| Installed Windows updates | "which Windows updates got installed lately" |
| What uses memory | "what's eating all my memory" |
| Printers | "which printers are set up on this PC" |
| The PATH variable | "what's in my PATH variable" |
| Recent errors | "show me the latest errors in the System event log" |
| A tool on this computer | "is grep on this computer" |
| What a PowerShell command does | "what does the PowerShell command Get-ChildItem do" |

### Small tools that only read

For files and text, VisionClaw first uses small tools of its own. They only read, start nothing and need no question. They read files saved as UTF-8 or in Windows' own way.

These tools work only in your own folders: Desktop, Documents, Downloads, Music, Pictures and Videos. VisionClaw finds a file or folder by the name you say. Where two have that name, VisionClaw asks which one. Where none has it, VisionClaw says so. A search for a word skips files that are never text, such as programs, sounds, videos, pictures and archives, and the answer says how many were skipped.

To have PowerShell do the same job, say "with PowerShell" or "use PowerShell to".

### The question before a command

Whatever goes through PowerShell is asked about first, every time, also when it only looks. You hear what you asked, what the command looks at, what it changes and which files it makes. Then you choose an answer. The yes is for that exact command.

| Answer | What it does |
|---|---|
| Run it | Runs the command. |
| Run it, and whatever only looks for the rest of this request | Offered for a command that only looks. Later commands that only look run in this request without a question. |
| Say first what it would do | Says what the command would do, where PowerShell itself can say that. |
| Read me the exact script | Reads the command line by line. |
| No, do not run it | Runs nothing. |

| Setting | Choices | What it does |
|---|---|---|
| PowerShell: before a script runs, VisionClaw says what it does and asks | Before every script, also one that only looks; Only before a script that changes something; one proven to only look runs without a question | Chooses when you are asked. The first choice is the default. |
| Longest a script may run, in seconds, before VisionClaw ends it | 30, 60, 120, 300 | Ends a command that runs longer. The question says the limit. 60 is the default. |

### Commands that change something

To make a zip file, say "zip up my recipes folder into recipes.zip". VisionClaw packs the folder into a new zip file beside it.

What an ability found can go on to a file or the clipboard. Say "list the biggest files in Downloads and save the list as a file called big.csv in Documents" to write a table that a spreadsheet opens. Say "put the list of running services on the clipboard" to copy a list. Add "sorted by name" or "and count them" to order or count the list.

With the word PowerShell you can also say "use PowerShell to make a folder called archive in my Documents" or "add the line buy stamps to the end of todo.txt with PowerShell". Without that word, these requests are done by VisionClaw's other ways of working with files.

VisionClaw never writes over a file: a name that is there already is refused before any command is made. VisionClaw never deletes anything. A file that would be changed is copied first, and "undo that" puts it back. A file that a command made goes to the Recycle Bin when you undo it.

### Your own script

If you write PowerShell yourself, hand the script over as it is. Say "run this PowerShell: Get-Date", that is, run this PowerShell, a colon, then the script. VisionClaw says in plain words what the script does and asks about it like every other command.

VisionClaw does not run a script that it cannot explain. It tells you why and what to do instead. It refuses a script that deletes, goes online, installs or removes software, changes security settings, sets up something that runs later, or needs administrator rights. This check prevents accidents. It is not a sandbox.

### Scripts that VisionClaw writes

When none of the abilities does what you ask, VisionClaw can have a short script written for it. Say "write a PowerShell command that lists the files in my Downloads folder that are older than a year", or begin with "use PowerShell to" and say what you want.

Every file and folder you name is found by its name in your own folders and handed to the script as it is. Every piece of the script is checked before you are asked anything. The question says that a model wrote the script. A model can be wrong about what answers your question, and the answer says so.

Only a model of 4B or more writes scripts. A smaller model chooses abilities and fills in forms. A script that needs something worked out while it runs, such as a folder found by another command, is not run.

### When a command does not work

VisionClaw reads what PowerShell reported, says what kind of thing went wrong, and tries another way. Each try is said as "Try 2 of at most 6", with the reason. A script that only looks is tried again by itself. A script that changes something is never tried again by itself. If it reported an error, VisionClaw stops, says what did change, and asks whether to leave it or put it back.

VisionClaw stops when the tries are used up, when the same script comes back, when Windows did not allow something, and after ten minutes of work. When another program has a file open, VisionClaw waits a moment and runs the same script again, at most three times. If a model sends nothing for three minutes, that question is ended and asked once more. Where a script cannot be written so that it passes, VisionClaw offers the model for hard cases if you have it, and asks first.

When Windows security stops a script, VisionClaw says so and tries once more with the same script written out plainly. It never tries a third time and never goes around the block. When Microsoft Defender acts on a file while VisionClaw works, VisionClaw says so at the end of the request: the file, what Defender calls it and what Defender did. Whether to keep the file is yours to decide in Windows Security, under Virus and threat protection, in Protection history.

| Setting | Choices | What it does |
|---|---|---|
| Most tries when a script VisionClaw wrote does not work | 3, 6, 10 | How many tries one job gets. 6 is the default. |
| End a question to a model that has sent nothing for three minutes while VisionClaw works with PowerShell | On or off | The three-minute watch. It is on by default. |

### History of commands

To hear the last run, say "what PowerShell did you run". It says when, what you asked, your answer and how it ended. Add "with the script" to hear the script itself, or ask for the list of all runs.

To keep a script, say "keep that last PowerShell script and call it folder sizes". A kept script is checked and asked about again whenever it is used. The name you give is the name used. If you give none, as in "keep that script", VisionClaw names it after what the script was asked to do, never by a name the model wrote, and the question and the answer say so.

Say "forget the PowerShell history" to delete the history of the last run. VisionClaw asks before it deletes the history of all runs.

The history, the copies of changed files and the kept scripts are in the folder `powershell` of VisionClaw's data. VisionClaw keeps them within limits and says when it took old ones away.

### The list of abilities

To hear every ability, say "what can you do with PowerShell". The same list is a file you can open, `ABILITIES-BY-SCOPE.md` in the folder `powershell` of VisionClaw's data. It lists every ability under its kind of job and under the place it is made for. An ability made for one kind of program, one program, one kind of window or one kind of control is offered only there.

Questions about PowerShell itself, such as "which version of PowerShell do I have" or "what's my PowerShell execution policy", are answered from what the PowerShell on this computer says about itself. VisionClaw never changes the script policy.

### What the abilities are for

The abilities cover Windows' settings, programs, NVDA from outside, add-on code and VisionClaw's own files. What only looks is said and then read out. What changes something is said in plain words, with the value it would set, and asked about first. VisionClaw then reads the value back, says what it was and what it is now, and "undo that" puts it back.

A question never changes anything. "does Explorer show hidden files" reads the setting; "show hidden files" changes it. Where your words name a program, a window or a web page, as in "turn on dark mode in this program", the control of that program is meant, not Windows.

| What you want | What to say |
|---|---|
| Read a Windows setting | "are file extensions shown", "are hidden files shown", "is dark mode on", "is my taskbar on the left or in the centre", "are my mouse buttons swapped", "how fast do keys repeat", "which time zones have Pacific in the name", "list the power plans" |
| Change a Windows setting | "show file extensions" or "hide file extensions", "show hidden files", "turn on dark mode" or "switch to light mode", "swap the mouse buttons" or "put the mouse buttons back", "set the mouse pointer speed to 12" (1 to 20), "set the keyboard repeat rate to 31" (0 to 31), "set the keyboard repeat delay to 0" (0 to 3), "set my time zone to Pacific Standard Time", "change the regional format to en-GB" |
| Open or end a program | "open report.txt with notepad" opens one of your files with the program you name; "start chrome with the argument --incognito"; "force close winamp" ends a program that hangs at once, without letting it save |
| List programs | "list the running programs that have a window", "facts about the program notepad", "what programs are installed", "which installed programs have office in the name" |
| The program in front, from outside NVDA | "which file is this program running from and who made it", "is this program signed", "where does this program keep its settings", "what controls does Windows itself report in this program's window" |
| NVDA from outside | "ask Windows about NVDA itself", "list the add-on folders in NVDA's configuration with their versions", "which sections does NVDA's settings file have", "which configuration profile files does NVDA have", "list the files of the add-on" and its name, "search the code of my installed add-ons for" and a text, "look at NVDA inside and out" |
| An add-on's code | "check the syntax of myAddon.py", "check my add-on code in myAddon.py" |
| VisionClaw itself | "how big are your own log files", "how many files does VisionClaw have and how much room do they take", "how much room does each part of your data folder take" |
| More | "what changed in my documents folder since yesterday", "which programs are using the network right now", "read the clipboard with PowerShell" |

Some of these need a few words of explanation.

- The mouse and keyboard values take effect after you sign out and in again, and VisionClaw says so.
- Add "and read it back" to a request to change a Windows setting, and VisionClaw reads the setting before and after. This is the chain Change a Windows setting safely. See Chains of steps.
- To close a program the gentle way, say "close" and its name.
- "what controls does Windows itself report in this program's window" lists what UI Automation, Windows' own interface for screen readers, reports there, three levels deep. Controls without a name are the ones NVDA cannot name either. "Make this program usable" uses this list.
- "which sections does NVDA's settings file have" gives the names only, never a value.
- "look at NVDA inside and out" is a chain that asks NVDA itself first and Windows after.
- "check the syntax of myAddon.py" says whether a Python file of yours can be read as Python and where the first mistake is, and runs nothing. "check my add-on code in myAddon.py" is a chain that also finds the lines that import something.

### What the abilities do not do

- They change single values of your own preferences only. They change nothing that needs administrator rights, no security setting and nothing in NVDA's own folders.
- They do not move the taskbar's buttons or hide hidden files again. Say "undo that", or change them in Windows.
- They do not change a program's own settings file.
- They never end NVDA, Windows' own programs or what sound needs.
- They do not run a test suite or any Python.
- VisionClaw runs nothing as administrator.

## Tools such as grep

Many instructions name command-line tools that people know from Linux and macOS, such as grep. For most of what they do, VisionClaw needs no such tool. Its own small tools search text, count lines, compare files and work out checksums with no download and no question. "Find the lines that mention budget in my notes folder" is done that way.

### Naming a tool

Name a tool in your request, and VisionClaw uses that tool if it is on the computer. Say "use grep to find the lines that mention budget in my notes folder", "run wc on report.txt" or "with sha256sum, what is the checksum of setup.exe".

VisionClaw says what it will run and asks first, as for every command. It runs the tool by its full path, never through a command window, and gives the tool only options that read. It says what the tool wrote, as the tool wrote it.

If the tool is not on the computer, VisionClaw says so, says what is closest and already here, and asks whether to download it. VisionClaw never uses another tool in silence: the answer says which tool did the job. If you answer "No, use the closest that is already here", you are not asked again each time you name that tool.

VisionClaw takes sort, find, head or date for a tool only where you say tool, command or program, as in "the sort tool". "sort this column by date" stays a request about the column.

### Asking what is closest

Say "what can I use instead of grep", "what is the closest thing to sed", "is grep on this computer" or "what does the tac tool do". VisionClaw names at most three things that are here, the one that does the same job first, each with one sentence on what it does and how it differs. It also says whether it could download the tool itself. Asking downloads nothing.

### Downloading a tool

To get a tool, say "download grep" or "install Coreutils". VisionClaw can download one set of tools: Microsoft Coreutils for Windows, which is grep and 77 other command-line tools. It is free and comes from Microsoft.

VisionClaw always asks first, whatever your settings say. The question says:

- what the tools are;
- that Windows' own package manager, winget, fetches the installer from Microsoft's page on GitHub, and how large it is;
- the licence;
- that the tools are installed in the folder where Windows keeps programs, for every user of the computer, which needs administrator rights, and whether Windows will ask you about that again;
- that one entry is added to Windows' list of installed programs and one key to the registry;
- how to remove the tools.

VisionClaw installs the tools so that the system PATH, and what the commands find and sort mean in a command window, stay as Windows has them. VisionClaw calls each tool by its full path.

| Answer | What it does |
|---|---|
| Yes, download and install it | Installs the tools. |
| Yes, and also put its commands on the PATH | For people who want to type the commands themselves. |
| No, use the closest that is already here | Downloads nothing. |
| No, do nothing | Downloads nothing. |

After an install, VisionClaw looks at what really happened and says it: how many commands there are, whether the PATH is as it was, what the first tool answered when it was run once, and how much room the tools take. A stop during an install ends winget. An installer that already runs as administrator cannot be ended by VisionClaw and may still finish. VisionClaw says so and looks again.

### Installing any command-line tool

To have a tool installed, say "install" and its name, as in "install adb" or "install pandoc". VisionClaw looks for it in winget, Windows' own package manager. "Is adb installed" tells you whether a tool is here and where.

VisionClaw knows what these tools are for, and offers one by itself when a command needs it and it is missing:

| Say | What the tool does | Download |
|---|---|---|
| "install adb" | Lets this computer talk to an Android phone | 8 MB |
| "install scrcpy" | Plays an Android phone's sound on this computer, and lets this keyboard work the phone | 11 MB |
| "install yt-dlp" | Saves video and sound from many websites | 23 MB, and about 240 MB of helper programs |
| "install espeak-ng" | Speaks text, or turns it into a sound file | 12 MB |
| "install mediainfo" | Says what is in a sound or video file | 5 MB |
| "install pandoc" | Converts documents from one kind into another | 44 MB |
| "install tesseract" | Reads the text in a picture and writes it into a file | 48 MB |
| "install qpdf" | Splits, joins, turns and repairs PDF files | 11 MB |
| "install exiftool" | Reads and changes the facts kept in photos | 11 MB |
| "install 7-zip" | Packs and unpacks archives | 2 MB |
| "install ripgrep" | Searches the text of many files very fast | 2 MB |
| "install jq" | Reads and changes data files in the form called JSON | 1 MB |
| "install sqlite" | Reads and changes databases kept in one file | 5 MB |
| "install rclone" | Copies files to and from cloud storage that you set up | 30 MB |

The tools that build programs, such as Node.js and Java, are installed the same way. So is any other command-line tool that winget has: say "install the command line tool lazygit", or type winget's own name for it, as in "install jqlang.jq". Where winget has several tools of that name, you choose one.

VisionClaw always asks first, whatever your settings say. The question names the tool, its version, its maker, its website, its licence, where it is downloaded from, what comes along with it and how to remove it. For a tool that is not in the table, it says that VisionClaw's makers have not checked it, and what winget's list says of it. winget compares each download with the checksum in its list. That shows that the file arrived whole, not what the program does.

To get a newer version, say "update yt-dlp". To remove a tool, say "remove yt-dlp". VisionClaw updates and removes only the tools it installed itself. A program with windows, such as a browser, is not installed this way.

### A tool from a project's page on GitHub

Some command-line tools are not in winget, and are published only as files on their project's page on GitHub. To get one, name GitHub in your request:

| What you want | What to say |
|---|---|
| A tool whose page you know | "install the tool at github.com/sharkdp/fd" |
| A tool you know only by name | "install the command line tool jless from GitHub" |
| A newer version of a tool you got this way | "update fd from GitHub" |
| To remove it | "remove fd" |

VisionClaw asks first, every time. Where you gave only a name, it asks GitHub for the projects of that name, and you choose one, also where there is only one. Then VisionClaw reads the project's newest full release and asks before the download. The question says the file's name and size, the release and its day, what the maker says of the tool, the licence GitHub states, how many people marked it with a star, and how to remove it.

What you should know before you say yes:

- Nobody at VisionClaw has checked such a tool. VisionClaw holds the file against the size and the SHA-256 that GitHub gives. That shows that the file arrived whole. It does not show who made it or what it does.
- Only a file for Windows that is a zip file or a single program, with a size and a SHA-256 from GitHub, is taken. Installers are not run.
- The tool is unpacked into VisionClaw's own tools folder. Nothing is installed, Windows' PATH is not changed, and nothing of the tool is run when it is got.
- The tool is in the list of the tools VisionClaw downloaded, and "is fd installed" finds it.

### Tools you have downloaded

To hear what was downloaded, say "what tools did you download". VisionClaw names each set of tools it installed, its version, the day, the request that led to it, the room it takes, when a tool of it was last used, and how to remove it. After that come the tools it installed through winget, and the ones it can install.

The same is in the window Tools VisionClaw downloaded, which opens from the button "Tools VisionClaw downloaded" in the settings. Choose a tool in the list Tools VisionClaw installed and press Remove the chosen tool.

To remove tools, say "remove grep", "remove Coreutils" or "remove the tools you downloaded". VisionClaw asks first, has winget uninstall them, looks again, and says whether anything was left behind. It removes only what it installed itself. Tools that were not used for 60 days are offered for removal once. Nothing is removed by itself. Everything VisionClaw installed is written in the file `tools.json` in its data folder.

| Setting | Choices | What it does |
|---|---|---|
| How much room the tools VisionClaw downloads may take, in megabytes | 250, 500, 1000 | The most the tools folder in VisionClaw's data may hold. 500 is the default. |

### Limits of tools

- A tool is installed only when you ask for it, or say yes where a command needs it. A command or a script that a model wrote never installs anything.
- Tools come from winget, from a project's own releases on GitHub where you name GitHub, and, for taking programs apart, from the list in "Take a program apart, and write it again". Nothing else is installed.
- The tools of Microsoft Coreutils are used only through VisionClaw's own abilities. A script that names one of them, yours or one a model wrote, is not run.
- Tools that delete, such as rm, or that run other commands, such as xargs, are never run.

## Add-ons written by VisionClaw

You never have to read, write or debug code. You say what you need, and VisionClaw writes a small NVDA add-on. Where Goose is set up, Goose writes it, in a project of its own. VisionClaw checks it after every round. It asks you once, and then installs the add-on in NVDA like any other add-on. Where Goose is not set up, or its add-on does not pass the checks, VisionClaw's own writer writes it. To change an add-on that VisionClaw made, say which one by its name or by what it does: "change my time add-on so that it says the date too".

### Asking for an add-on

Describe what the add-on should do. For example, say "write an add-on that beeps when a link gets the focus, says the time with NVDA+Alt+T, and only works in Firefox". VisionClaw reads this as two pieces and one program.

Each piece is one key command or one thing that happens by itself. VisionClaw writes the parts around the pieces itself: the key you named, the event, the kind of control ("a link", "a heading", "a checkbox"), the state and the program. A state such as "gets checked" speaks only when the box is now checked, not when it is unchecked. The model writes only the few lines inside one piece. Each piece is checked, corrected and reviewed on its own, and then the whole add-on is checked once more.

To name the add-on, say "write an add-on called link beeper that beeps when a link gets the focus". If you give no name, the model names it, and the question before the add-on is turned on says that the model chose the name. A name the model chose never replaces an add-on VisionClaw wrote before: VisionClaw adds a number to it and says so. If you give the name of an add-on that exists, the new one takes its place, and the question says so first.

VisionClaw also tells you what the add-on cannot do before you install it. An add-on for headings that get the focus works in a program and in focus mode, but in browse mode on a web page, moving to a heading does not move the focus.

After you answer "Install it", the add-on works at once. NVDA does not have to restart for that. VisionClaw also makes the `.nvda-addon` file and hands it to NVDA. From NVDA's next start on, the add-on is in the list of installed add-ons in NVDA's Add-on Store, where you can turn it off or remove it.

An add-on speaks through NVDA, with your own voice and settings. If it opens a window, every field has a name, Tab reaches everything, and Escape closes it. If you ask for a voice of its own beside NVDA's, the add-on gets controls for engine, voice, variant, rate, pitch and volume. A field without a label gets one from VisionClaw, whichever model wrote the add-on.

### An add-on for older versions of NVDA

An add-on is made for NVDA 2024.1 and later. To have it work in older versions too, name the oldest one. For example, say "write an add-on for NVDA 2017.1 and later that says the time with NVDA+Shift+T".

VisionClaw writes the code so that the same file works in the old version and in the one you use now. The oldest version it can reach is 2016.1. Some things did not exist in older versions, such as a page of its own in NVDA's settings, which needs 2018.2. The question then says which version the add-on reaches, and why.

VisionClaw can try the add-on only in the NVDA you are running, not in an old one.

### What an add-on can react to

| Kind | Example request | What to know |
|---|---|---|
| A key command | "says the time with NVDA+Alt+T" | If you name no key, VisionClaw chooses one that nothing else uses and tells you which. |
| An event | "beeps when a link gets the focus" | Events include a control getting the focus, a window coming to the front, a name, value or state that changes, a character you type, the cursor moving, an alert, a notification and something appearing. |
| A timer | "say the time every 5 minutes", "beep in 10 minutes", "at 9 am say good morning" | It counts from when the add-on starts, now and at each start of NVDA. A time of day is kept by this computer's clock while NVDA runs. |
| NVDA's start | "when NVDA starts, say good morning" | It happens the next time NVDA starts, not now. |
| An item of NVDA's Tools menu | "add an item called Clock to the Tools menu that says the time" | Reach it with NVDA+N, then T, then the arrow keys and Enter. |
| A settings panel | "add a settings panel with a check box to turn the beep on or off and a field for my name" | It is a category of NVDA's settings: NVDA+N, then P, then S, then the arrow keys to its name. A check box turns on and off the pieces whose words it names. |
| An overlay class | "make an overlay class for buttons in Notepad: beep when one gets the focus, and say its name with NVDA+Shift+B" | It works on a control from the next time NVDA meets one. NVDA's own event of the control still runs after the add-on's. |
| An app module | "write an app module for Notepad that ..." | It is made as a global plugin that acts only in that program, because VisionClaw turns on only global plugins while NVDA runs. You are told so. |

Something that cannot be read into pieces for certain, such as something "every morning" with no time, a braille display, or a timer joined with an event in one sentence, is written as one piece, and you are told why.

### Checks before an add-on is turned on

- The code must be valid. It must not start programs, use the network, or delete or write files, and it must follow NVDA's rules for events and key commands.
- The code is compared with what you asked for. An event or a key nobody asked for is taken out, and a limit to a program you did not name is removed. VisionClaw corrects some mistakes itself: a forgotten import, an event that forgot to hand the event on to NVDA, a control's kind written the wrong way.
- The code is reviewed once more, unless the setting How much the models think before acting is Off. If the review still has a doubt, you are told the doubt.
- You are always asked whether to install the add-on. The answers are "Install it", "Do not use it" and "Show me the code first". You are told in plain words what the code does: the keys it adds, what it reacts to, which programs it works in, and whether it speaks, beeps, presses keys or clicks. You do not have to look at the code.

The check prevents accidents. It is not a sandbox. Once you say yes, the code runs inside NVDA like any other add-on. Small models make mistakes. If an add-on matters to you, listen to what VisionClaw says the code does before you say yes.

### When an add-on fails

Every add-on that VisionClaw wrote runs behind a guard. An error in it never reaches NVDA. NVDA keeps working, and events are still handed on.

When an add-on fails, it is paused and you hear that it had a problem and is being corrected. The model that writes code is given the exact error, the failing line, and what NVDA really offers where the code used something that does not exist. Only the methods that failed are sent, one at a time. The correction is checked and reviewed like a new add-on and loaded again, and you hear when the add-on is on again. The corrected add-on also takes the place of the older one in NVDA. An add-on that stops starting after an NVDA update is corrected the same way.

After three corrections that did not hold, the add-on is turned off and you are told. Say "fix the add-on" and say in words what it does wrong, and VisionClaw tries again with that. The mistake is remembered, so that the model is warned about it next time.

| Setting | What it does |
|---|---|
| When an add-on VisionClaw wrote fails, have the models debug and correct it by themselves | Turns the automatic correction on or off. It is on by default. When it is off, a failing add-on is turned off and you are told. |

When the add-on is about something on screen, VisionClaw first describes what the window shows. NVDA supplies the exact details of the focused control: program, kind, window class and control number. The fix is then written for that control.

### Managing the add-ons VisionClaw wrote

The add-ons VisionClaw writes are installed in NVDA. They keep working if you remove VisionClaw. While VisionClaw runs, it stands guard over them and corrects them when they fail.

An add-on VisionClaw wrote before it installed them in NVDA is run by VisionClaw alone and is not in the Add-on Store. To have it there, say "install the add-on Time Announcer", with its name.

If you turn such an add-on off or remove it in the Add-on Store, VisionClaw respects that and does not start it again.

| What you want | What to say |
|---|---|
| See the add-ons VisionClaw made | "list what you have made" or "what add-ons did VisionClaw make" |
| Install one in NVDA that is not there yet | "install the add-on" and its name |
| Remove one, from NVDA too | "remove the add-on" and its name |
| Correct one | "fix the add-on" and what it does wrong |
| Keep one as a file | "save the add-on ... as a file", with its name where the dots are |

A saved file is a normal `.nvda-addon` file in your Documents folder, under "VisionClaw add-ons". You need it only to give the add-on to someone else.

Before an add-on or an app helper is removed, VisionClaw checks what the model chose against your own words. Where your words name one thing VisionClaw made, an add-on by its name or a helper by its key or the item it works, that one is removed, whatever the model chose. Where the model chose something your request does not name, VisionClaw asks first, whatever your settings say. The question begins "Your request does not name", gives the name, and says that the model chose it. Answer No, leave it, and nothing is removed.

## Skills

A skill is text that tells VisionClaw how a kind of job is done well for a blind person with the keyboard, speech and braille. A skill never holds code. VisionClaw still asks before it changes anything, whatever a skill says.

### How VisionClaw chooses skills

VisionClaw chooses skills from the words of your request, at most two at a time. A phrase of several words must be in your request word for word. An everyday word alone does not start a skill.

Some skills carry out steps of their own when you say their words and nothing more. A question that asks how or why, such as "how do I print this", is answered with the keys, and none of those steps are carried out.

### Skills that come with VisionClaw

The skills that come with VisionClaw cover how a blind person works with photos, web forms, email, braille, games, stubborn controls and NVDA itself for a beginner. They also cover everyday tasks, such as chat programs, the calendar, proofreading, music and video, printing, downloads, social media, banking, books and the clipboard. To hear them, say "which skills do you have". A skill that comes with VisionClaw is never deleted, only turned off.

### Working with skills in words

| What you want | What to say |
|---|---|
| Make a skill | "make a new skill: when I ask about recipes, read the ingredients first" |
| Hear which skills there are | "which skills do you have" |
| Hear what one says | "what does the email skill say" |
| Turn one off | "turn off the game skill" |
| Delete one of yours | "delete my recipes skill" |

What a skill you make says to VisionClaw is your own words. So are the words that start it. To name the skill, say "make a new skill called quiet mail: when I say check mail, read only the subjects". If you give no name, the skill is named by a name made of your own words, or by its first starting words. If your request does not say to make a skill and the model chose that all the same, VisionClaw asks first, whatever your settings say, in a question that begins "Your request does not say to make a skill".

Before a skill is turned off, turned on or deleted, VisionClaw checks what the model chose against your own words. Where your words name a skill, that one is used, whatever the model chose, and what your words say to do with it is done. Where the model chose a skill your request does not name, VisionClaw asks first, whatever your settings say. The question begins "Your request does not name the skill", gives its name, and says that the model chose it. Where your request does not say whether to turn the skill off, turn it on or delete it, the question begins "Your request does not say to" and then what would be done. Answer No, leave it, and nothing is changed.

### The skills window

Press NVDA+Alt+I, or press the button "Skills: read, make, change, turn off or delete them" in the settings. The window lists every skill and what it says. The controls come in this order.

| Control | Key | What it is |
|---|---|---|
| Show | Alt+W | A list of ways to show the skills, worked with the Up and Down Arrow keys. |
| Group | Alt+G | The groups of the chosen way, each with how many skills it has. |
| Skills | Alt+S | The skills of the chosen group. |
| About this skill | Alt+A | A box you read with the arrow keys. It ends with the kind of job, where the skill applies, whether its jobs can change something, and the tools it needs. |

After the box come the buttons: New skill, Change, Turn off or Turn on, Delete, Import a skill file, Open the skills folder, Read the skills again and Close. Escape closes the window.

A skill that you changed is kept as your copy, and "Delete your copy" brings back the original. Import a skill file takes in a file that someone shared, after a question. The button "Open the skills folder" is also in the settings.

### Making and changing a skill

New skill and Change open a window with these fields.

- Name, and What it is for, in one line.
- Words in a request that start it, separated by commas.
- Jobs it is for, a list of check boxes. Check none for every job.
- What it tells VisionClaw, in plain sentences.
- Kind of job, and six fields for where the skill applies. Each of the six may stay empty. See Where a skill applies.
- Command-line tools it cannot do without, separated by commas.
- A check box, worked with Space, that has every change asked about while the skill is used, whatever your settings say. A skill can add a question in this way. It can never take one away.
- Steps, run as they are when a request has the skill's words exactly. The buttons Add a step, Remove the step, Move up and Move down work on the list.

### Where a skill applies

Every skill says what kind of job it is. A skill may also say where it applies: in a kind of program, such as web browsers, text editors or games; in one program; in a kind of window, such as a dialog, a main window or a menu; for a kind of control, such as a combo box or an edit field; for a class; or for one of NVDA's roles. This is called the scope of the skill.

Your words still start a skill. The scope only narrows. A skill made for another kind of program, another program, window or control than the one you are in is left out. Among the skills your words start, the one that says most about where you are comes first. Where VisionClaw does not know what kind of program is in front, nothing is left out. A request that begins by opening or starting something, or by switching to another window, is not held against where you are now.

Some of the skills that come with VisionClaw apply only in certain kinds of program, such as games, web browsers or chat programs. The others apply everywhere.

#### Asking in words

- "which skills work in browsers"
- "which skills are for combo boxes"
- "which skills work here"
- "list the skills by type"
- "which skills need a tool"

To make a skill for one place, say "make a new skill only in Notepad: when I say tidy lines, take out the empty lines", or "make a new skill for web browsers: when I say bookmarks, read them in order". The question before the skill is saved says where it will be used. Without such words, a new skill applies everywhere.

#### The Show list

The list Show in the skills window has these choices. A skill made for no place in a view is in the group everywhere. A skill that is a last resort, such as those for native helpers, has a group of its own at the end.

| Choice | What it shows |
|---|---|
| All skills | Every skill, in order of its name. |
| For where I am now | The skills that fit where you were when you pressed NVDA+Alt+I. The group says that place in words. |
| By kind of job | Groups by kind of job, such as finding something out or changing something. |
| By kind of program | Groups by kind of program, such as web browsers or games. |
| By program | Groups by program. |
| By window | Groups by kind of window, such as dialogs or menus. |
| By kind of control | Groups by kind of control. |
| By class | Groups by the class of a control. |
| By NVDA's role | Groups by NVDA's role for a control. |
| Skills that need a tool | Groups of skills by whether the tool they need is on this computer. |
| PowerShell abilities, by kind of job | The PowerShell abilities. They are read here, not changed. |
| Chains of steps | Your chains and the chains that come with VisionClaw. The box About this skill says the chosen chain step by step, and the button Turn off, or Turn on, works on it. |
| Learned by VisionClaw itself | The skills and chains VisionClaw kept by itself from requests of yours that went well more than once. |

Say "show learned skills" to hear what VisionClaw learned by itself. Say "keep that skill" to keep one, and "undo that" to take the newest away.

#### Skills that need a tool

A skill may need a command-line tool, such as grep. In the list, such a skill says "needs setup" while the tool is not on this computer. When your words start the skill, VisionClaw says what is closest and already here, and asks once whether to download the tool. The question is the same as for "download grep" and names every change. With a yes, the skill is used. With a no, your request is carried out without the skill, and the answer says so. None of the skills that come with VisionClaw needs a tool.

#### Files that say where skills apply

Two files say the same as the window, and you can open both.

- `SKILLS-BY-SCOPE.md` is in your skills folder. VisionClaw writes it again whenever the skills change.
- `apptypes.md` is in VisionClaw's data folder. Add a row for a program of your own and its kind. When you ask VisionClaw to learn about the program in front and it turns out to be a game, VisionClaw adds that row itself and says so.

#### Limits of scope

- The control is the one that has the focus, also in browse mode, not the one the reading position is on.
- The kind of program is known only for programs in the table, for a web page, for a game that reads the mouse directly, and for Windows' own desktop and taskbar.
- None of VisionClaw's own skills is narrowed by window, control, class or role. Those fields are for skills of your own.

## Native helpers, the last resort

A native helper is a small separate program that looks deeper into one window than NVDA's own facts go. It looks through UI Automation, through MSAA and at the window's own child controls. It only looks. It presses nothing, changes nothing, writes no file and goes nowhere online. It never reads what was typed into a field, a document or a password.

### When VisionClaw uses a helper

A helper is the last resort, for a window that tells NVDA little after everything simpler was tried. The simpler ways come first, in this order:

1. NVDA's own commands and facts.
2. A name or a hotkey.
3. An inspection and a lasting fix.
4. The keyboard, pointer mode and the overlay with NVDA+Alt+O.
5. A look from outside through PowerShell.
6. An add-on written for the program.

VisionClaw uses a helper only when your own words ask for one, or after all of those were tried for the program and none helped. Then it offers the helper in one sentence, once, and runs nothing until you ask.

### Using a helper

Go to the window and say "use the native helper on this window". VisionClaw asks first, every time, whatever your settings say. The question says what the helper looks at.

Then you hear a summary: how many elements UI Automation reports and how many have a name, the same for MSAA, how many child controls the window has and how many the program draws itself, and which layer a fix or an add-on should read from. For every element one by one, say "use the native helper on this window, with every element".

Five helpers come with VisionClaw. To hear them, say "what native helpers do you have". You can name one.

| Helper | What it looks at |
|---|---|
| The uia tree helper | What UI Automation reports. |
| The msaa tree helper | What MSAA reports. |
| The win controls helper | The window's own child controls. |
| The a11y probe helper | Which accessibility interfaces the window answers, also IAccessible2, which browsers use. |
| The compare views helper | What the first three report, and which layer knows what. It is used when you name no helper. |

To remove one, say "remove the uia tree helper" or "remove all your native helpers". VisionClaw asks first and deletes the program from its own folder. Nothing else on the computer is changed. To use one again, say "turn the uia tree helper back on".

### Writing a new helper

VisionClaw can write a new helper for something the five do not cover. Say "write a native helper that lists the buttons without a name". VisionClaw asks three times: before its largest model writes anything, before the program is built, and before what was built is run.

Only the model for hard cases, Qwen3 14B, writes the lines of a helper. Where it is not on the computer, VisionClaw says where to get it, downloads nothing and tries no smaller model. To get it, open the models window with NVDA+Alt+M and choose it in the list Model for hard cases. Building needs Microsoft's C++ build tools on the computer. VisionClaw looks for them and never installs them.

| Setting | What it does |
|---|---|
| Let VisionClaw write small native helpers as a last resort, after asking each time | Turns writing helpers on or off. It is on by default. |

What the model is told is yours to rewrite in How VisionClaw answers, under "The lines of a native helper, written by the model for hard cases". When you empty that field, VisionClaw's own wording is used again.

### How helpers are kept safe

- VisionClaw checks a helper's checksum right before every run. A program that was changed is not run.
- A helper is ended after half a minute at the latest.
- A helper never looks at a window of NVDA itself, VisionClaw's own windows included.
- Nothing of NVDA is changed. Every helper is a file of the VisionClaw add-on, and what is built on your computer goes into the add-on's own data folder.
- One line of what a helper found is written into VisionClaw's notes on the program, never in a private place.

These checks prevent accidents. They are not a sandbox.

### Limits of helpers

A helper cannot press, set or change anything, and it sees only what the window tells Windows. Where no layer names anything, the window still has to be read from its picture. A helper written on your computer can only choose among what UI Automation reports.

## Code, commands and talk

You do not have to choose a tool or a mode. Say what you want in your own words, in the Ask VisionClaw window or in the chat. VisionClaw works out whether you want a program written, a command run, something done on the computer, or just an answer.

Where your words are clear, VisionClaw decides by itself. Where they could mean several things, it asks your own model one short question about them. The very smallest models are not asked, and neither is a model that reads slowly on your computer.

In the description window, a request such as "open my Documents folder" closes the window and is carried out. A question there is always about the picture.

### Commands and the terminal

Say what you want to find out or do, or type the command itself.

| What you say | What happens |
|---|---|
| "ipconfig", "git status", "ping google.com" | The command runs as you typed it, and you hear what came out |
| "use ffmpeg to turn interview.wav into an mp3" | Goose works out the commands with your model, runs them, and you hear the result |
| "what's using port 8080, check it in the terminal" | The same |
| "how do I list my devices with adb" | You hear the command and what it does. Nothing is run. After that come the words that have VisionClaw do it |

A command runs without a question first. VisionClaw asks before a command that deletes, installs or downloads something, publishes something, changes Windows' own settings, disks, services or accounts, or changes something on a phone or another computer. It refuses what it refuses in every PowerShell script.

To run a command once more, say what it was for: "run the ip address command again". VisionClaw says which command it is and runs exactly that one. It keeps the last 40 commands that worked, and none that holds a password or another secret.

Commands run in a folder called Command line, inside Documents, Projects. Needed: Goose, for everything but a command you type yourself. An explanation comes from what your model knows, so it can be wrong.

Where a command needs a tool that is not on this computer, VisionClaw offers to install it, and then runs the command. See Installing any command-line tool. If you say no, nothing is installed and nothing is run.

A command that waits for what you type, such as `adb shell`, or that goes on until you end it, such as `ping -t`, opens in a window of its own. NVDA reads what is written there. To leave a program that waits for typing, type exit and press Enter. To end one that goes on, press Control+C. Alt+F4 closes the window.

### Your Android phone

adb is Google's tool for working with an Android phone from a computer. scrcpy brings the phone's sound and keyboard control to the computer. The first time you ask for something that needs one of them, VisionClaw offers to install it.

Before the first use, turn on USB debugging on the phone:

1. Open Settings, then About phone. On a Samsung phone, open Software information after that.
2. Press Build number seven times, until the phone says that you are a developer.
3. Go back, open System and then Developer options, and turn on USB debugging.
4. Connect the phone to the computer with a USB cable and unlock it.
5. The phone asks whether this computer may use USB debugging. Choose Allow.

If no phone is found, or the phone has not allowed the computer yet, VisionClaw says so and what to do. Some phones also need a driver from their maker on Windows.

| What you say | What happens |
|---|---|
| "list my phones with adb" | You hear which phones are connected |
| "copy the newest photo off my phone with adb" | Goose works out the commands with your model and runs them |
| "install garden.apk on my phone with adb" | The same, and VisionClaw asks first, because it changes the phone |
| "open an adb shell" | A window opens where you type commands for the phone |
| "play my phone's sound on this computer" | scrcpy starts in a window of its own. The sound comes out of the computer and no longer out of the phone. This needs Android 11 or later |
| "use my phone with this keyboard" | scrcpy opens the phone's window. While it is in front, your keys go to the phone, as from a keyboard connected to it |

adb keeps a small server running in the background. To end it, type the command `adb kill-server`.

### Just talking

Say "tell me a joke", "what should I cook with chicken and rice" or "help me word a text to my landlord". Your model answers, and VisionClaw changes nothing. You can go on with "another one" or "make it shorter". VisionClaw keeps the last four turns in memory while NVDA runs, and writes none of it down.

A question about the world is first looked up in what VisionClaw has: NVDA's guides, Windows, your library and your memories. If nothing there answers it, your model does. VisionClaw then says that the answer is from what the model knows and that nothing was looked up. For news, prices and the weather, say "search the web for" and your words.

### Programming languages

Say what the program should do. You do not have to name a language, and you never have to read code. If you name a language, the program is written in that language.

| You name | What builds it | If it is missing |
|---|---|---|
| Python | Python | Free from python.org |
| C or C++ | Microsoft's C++ build tools, or LLVM-MinGW | VisionClaw offers LLVM-MinGW, 182 MB |
| C# | Microsoft's .NET 10 kit, or the older compiler in every Windows | VisionClaw offers the .NET kit, 208 MB, or the older compiler |
| Java | Microsoft's build of OpenJDK 21 | VisionClaw offers it, 172 MB |
| JavaScript or TypeScript | Node.js | VisionClaw offers it, 35 MB |
| Rust | Rust's own tools | VisionClaw offers the installer, 12 MB. It then downloads the compiler |
| Go | Go | VisionClaw offers it, 63 MB |
| An Android app | Java, with two packages of Google's | VisionClaw offers both |
| A web page | Nothing | |
| Another language, such as Ruby | That language's program, where it is on your computer | VisionClaw has no download for it |

Before every download, a question names the tool, its version, size, maker and licence, and how to remove it. Windows' own package manager, winget, does the installing. If you do not want the download, choose Python instead, have the program written without trying it, or stop. After a tool is on your computer, programs are written and built without the internet.

An app for an iPhone or iPad can be written here, but only a Mac can build it. See "iPhone and iPad apps".

To hear which languages are ready on your computer, say "is Goose installed".

### Android apps

Say "make me an Android app that tells the time when I press a button". The app is written in Java and uses only what Android itself has.

1. Where Java is missing, VisionClaw offers it.
2. VisionClaw then asks about Google's two packages, about 120 MB. They are under Google's licence. Choose "Read the licence" to read it, or accept it. Only you can accept it.
3. Goose writes the app and builds it.
4. You hear where the finished file, app.apk, is, and the words that put it on your phone.

Needed on the phone: USB debugging, turned on. VisionClaw cannot run an Android app on the computer. Google's packages are kept in the folder android of VisionClaw's data. To remove them, delete that folder.

### iPhone and iPad apps

Say "write an iPhone app that reads my notes aloud". VisionClaw says that only a Mac with Apple's Xcode can build the finished app, and asks what you want:

- "Write the app; it is built on a Mac later". Goose writes the app in Swift. Copy the project folder to the Mac. The file README.md in it says in plain words what to do there.
- "Make it a web page instead". It is ready at once and works on a phone too.
- "Stop".

VisionClaw cannot try the app with VoiceOver, the screen reader of the iPhone.

### Programs for Linux

Say "write a program for Linux that says the date and works with Orca". Goose is told what Orca, the screen reader for Linux, needs: a window made with GTK 4 or Qt, whose controls tell Orca what they are through AT-SPI, or plain lines of text in a terminal. A program that talks by itself uses Speech Dispatcher.

VisionClaw does not build the program or start it, because this computer runs Windows. It puts a file called start.sh into the project folder. Copy the whole folder to the Linux computer and start that file there. It builds the program where that is needed, starts it, and says in plain words what is missing. Nobody has tried such a program with Orca yet.

If you name Windows as well, as in "for Windows and Linux", you get both: the finished program for Windows, and start.sh.

### The finished program

You do not have to ask for the finished program. When Goose has finished its task, VisionClaw builds the program by itself and says first where the finished file is. It is in the folder dist of your project.

| Written in | What you get |
|---|---|
| C, C++, C#, Rust, Go, JavaScript | One .exe file that needs nothing else |
| Python | One .exe file. It is about 9 MB or more and starts more slowly |
| Java | A folder with an .exe that brings its own Java. Pass on the whole folder |
| Android | app.apk, for a phone |
| A web page | The page itself, which opens in any web browser |

### Every program is tested

VisionClaw tests each program Goose writes, and each change of a program, before you get it. You do not have to ask for it. The test works on a copy of the project, on a part of Windows that nobody sees or hears. What the program keeps in your Documents or among its settings goes into a made-up folder, which is deleted afterwards.

1. The program is started. An error at the start is found here.
2. VisionClaw does what people do wrong. It types nothing, letters where a number belongs, 0, a number below 0, and a very large number, and presses the program's buttons.
3. Your model gives up to four examples with the right answer. VisionClaw does them and compares what the program says.
4. If the project has tests of its own, they are run too.
5. If something is not right, Goose gets what was typed, what the program said and what it must say, and corrects it. Then the program is tested again. This happens at most twice.
6. The finished .exe of a Python program with a window is started once more and worked, because a file that holds a whole program can lack a part that the program needs. If it stops with an error, you hear that, and the program still runs as it was written.

Before a program that is there is changed, VisionClaw writes down what it says to a few numbers. The examples that were right are kept with the project as well. After the change all of them are tried again, so that a change that breaks something else is found.

At the end you hear what was tested, one example that came out right, and what is still wrong.

| To do this | Say |
|---|---|
| Test a program again, without changing it | "test my Garden program" |
| Have Goose correct what a test found | "correct what the test found in my Garden program" |

If you let Goose run without asking, the test runs without a question too. Otherwise VisionClaw asks once for the task. To turn the tests off, press NVDA+N, then P, then S, go to the category VisionClaw, and uncheck "Test every program and every change before I get it". "Test my Garden program" works with the box unchecked too.

These programs are not tested, and VisionClaw then says so and why:

- A program that can delete files, use the internet, start other programs or change Windows. A test could do that for real.
- A program that names one of your own folders by its whole path. A test could change your real files there.
- A program in another language than Python that makes sounds of its own. You would hear them.
- A window made with Tkinter, pygame or Java's Swing. Such a window tells Windows nothing about its buttons.
- Phone apps, programs for Linux, PowerShell scripts, and scripts for screen readers.

Buttons that save, open, print, send, buy or close are not pressed. A program that passed its test can still have mistakes, and whether it is the program you wanted only you can say. The examples come from your model, which can be wrong. When an example does not come out, your model is asked once more whether the program or the example is wrong.

### The window of a program that only writes text

Many programs only write a few lines and end. Started from File Explorer, such a program would close before you can read it. VisionClaw therefore puts a small window around it. You do not have to ask for it. The window works for every programming language, and it stays open.

| In the window | What it is for |
|---|---|
| What the program says | A text field with all that the program wrote. Read it with the arrow keys |
| Type here, then press Enter | Only in a program that waits for typing. Type your answer and press Enter |
| Run it again | Starts the program once more |
| Copy all of it | Copies the text to the clipboard |
| Speech settings | See "The voice of a program" |
| Close, or Escape | Closes the window. While the program waits for your typing, you are asked first |

Your screen reader says every new line by itself. Where no screen reader is running, a SAPI 5 voice says it. When the program has ended, the window says so.

If you ask for a tool for the command line, as in "write a command line tool that counts words", the program stays without a window, because such a tool is worked from a command prompt. To give it a window later, say "give my Garden program a window".

### The voice of a program

Some programs talk by themselves, such as a game or a talking timer. Every such program for Windows gets a window called Speech settings, with these controls:

| Control | What it sets |
|---|---|
| Speak through | The screen reader, or a SAPI 5 voice where none is running; always a SAPI 5 voice; or nothing |
| Engine | The maker of the voice |
| Voice | The voice |
| Variant | Another form of the same voice, where the engine has them |
| Rate, Pitch, Volume | Sliders. The arrow keys change them |
| Test the voice | Says a sentence with these settings |

OK keeps the settings for the next time, and Cancel does not. A new program begins with the settings you chose last in another one.

For Python and C#, VisionClaw has this window ready and puts it into the project. In other languages Goose is asked to write it. An Android app, an iPhone app, a web page and a program for Linux get the controls their system has. An iPhone does not let an app choose the engine. When VisionClaw finds a program that talks and has no control for its rate, pitch, volume or voice, the program goes back to Goose.

To add this to a program you have, say "add speech settings to my dice game". In a Python program with a window, VisionClaw puts the button Speech settings in by itself where it is certain where it goes.

A small model sometimes only talks about the program and writes no file. VisionClaw notices that and has it write the file, up to two times. If there is still no program, VisionClaw says "Nothing was written" and the words that go on. When the model only shows an improved version of a small Python program, VisionClaw puts it into the file. When the model says that it changed something and the files are as they were, you are not told that it did.

If the program cannot be built, the error goes back to Goose, which corrects it, up to two times. If that does not help, VisionClaw says so in plain words. You never have to read what a compiler wrote.

A new Python program with a window is started once before it is built, to notice errors. This happens only if you let Goose run its commands without asking. VisionClaw starts a copy of it for a few seconds where nobody sees it, and presses its buttons. You hear "VisionClaw is starting the program for a moment where nobody sees it". If the program stops with an error, Goose gets the error and corrects it. Buttons such as Close, Save or Print are not pressed. A program that deletes, sends or downloads something, or talks with a voice of its own making, is not started.

A Python program needs PyInstaller to become an .exe. Where it is missing, VisionClaw asks once whether to install it. The question names its version, size, maker and licence, and how to remove it. If you say no, the program still runs with "run my Garden program", and you are not asked again until you say "compile".

To have an older project built, say "compile my Garden program", "make this an exe" or "turn my dice game into an exe". "This" and "it" mean the project you worked on last. You can also name a file, such as "compile hello.c". A file that is in no project is copied into a new project first, and your own file stays as it is. Say "compile it and run it" to have it started too.

If you do not want a finished program, add "don't compile it" to your request.

### An installer for your program

Say it with the task, as in "write a dice game with an installer", or afterwards, as in "make an installer for my Garden program". VisionClaw remembers it for that project and makes the installer again after each change.

The installer is one file. Its name ends in "Setup.exe". You can give it to other people. When it is opened, it asks whether to install the program. After a yes it puts the program into the folder C:\Program Files, for everyone who uses the computer, and Windows may ask for permission first. The program is then in the Start menu and in Windows' list of installed apps, where it is also removed. At the end the installer asks whether to start the program. All of its windows can be read with NVDA.

If you say no when Windows asks for permission, the installer offers to install the program only for you, in your own folder. An older version of the program that was installed only for you is removed.

To install a program on this computer, say "install my Garden program". VisionClaw makes the installer where it is missing, and opens it.

A program in C:\Program Files may not write into its own folder. What it keeps, such as the scores of a game, is in a folder with its name in your application data folder, %APPDATA%.

The installer is not signed, because a signature costs money. Windows may therefore warn about an unknown publisher the first time it is opened.

An Android app needs no installer: app.apk is one. The program itself can also be passed on without an installer.

### Programs for older versions of Windows

Name the oldest Windows the program should work on. For example, say "write a dice game that runs on Windows 10, 8, 7, Vista and XP". "For older computers" means Windows 7 and later.

Such a program is written in C#, and the compiler that comes with every Windows builds it. If you asked for another language that does not reach back that far, VisionClaw asks whether to use C# instead or to leave out the older Windows.

| Windows | What the program needs there |
|---|---|
| 11, 10, 8.1, 8 and 7 | Nothing |
| Vista | Nothing |
| XP | Microsoft's .NET Framework 2.0 or later, which XP came without |

A small file that ends in .config belongs beside such a program. The installer puts it there by itself. VisionClaw can try the program only on your computer, not on an older Windows.

### Testing status of this part

How VisionClaw reads your words has been measured outside NVDA with Qwen3.5 9B: it chose rightly for 36 of 40 requests it had never seen. Commands were tried for real outside NVDA. A very small program in C, C++, C# and Rust was built and run with the tools that were on the developer's computer, but not by Goose. The finished program was built outside NVDA by the real tools for C, C++, C#, Rust and Python, and the installer installed, updated and removed a program there. The downloads, Java, JavaScript, Go and Android apps have not been tried with the real tools. No finished program was tried on a Windows older than 11, and no add-on in an NVDA older than 2026.3.1. Inside NVDA, a typed command, a question about a command, plain talk, a request typed in the description window, and an NVDA add-on written by Goose have worked. The window around a program that only writes text, the speech settings and the installer were tried outside NVDA, with programs in C#, Python, C, C++ and Rust: what a screen reader is told was read from Windows. The installation into C:\Program Files itself, programs for Linux, and apps for the iPhone have not been tried. The rest of this part has not run inside NVDA yet.

## Goose: programs written for you

Goose is a free AI agent that writes and changes programs in a folder on your computer. It is made by the Agentic AI Foundation and is a program of its own. VisionClaw can install it, set it up with VisionClaw's own model, hand it your tasks, and ask you in plain words before anything that matters. You do not need to read code.

Goose uses only the model on this computer. Your requests and your programs are not sent to the internet. VisionClaw offers no cloud model for Goose and never asks for a key.

### What Goose needs

- Windows on an x64 processor. There is no Goose for ARM processors.
- About 600 MB on the drive.
- A model in VisionClaw. A larger model does this work better. A small model is likely to lose its way in it.
- Git for Windows, if you want to be able to put back what Goose changed. VisionClaw offers to install it.

### Setting up Goose

Say "set up Goose", or press the button Set up Goose for coding in the settings. VisionClaw asks first. The question says the version, the size, where Goose comes from, what is changed on the computer, what VisionClaw sets in Goose, and what Goose sends by itself. After a yes:

1. VisionClaw downloads Goose from [the fork of VisionClaw's maker](https://github.com/joshknnd1982/goose), 233 MB, checks its size and SHA-256, and tries it before it is put into its folder. It is installed for you only, with an entry in the Start menu. No administrator rights are needed. This Goose is the one of the Agentic AI Foundation with one change: it tells its model that everything it makes has to work with a screen reader and the keyboard. If it cannot be downloaded or does not start on your computer, VisionClaw says why and offers the Goose of its makers instead, through winget.
2. Where Git is missing, VisionClaw asks about it in a question of its own. If you say no, Goose still works, but its changes cannot be put back.
3. VisionClaw sets Goose to use your model and to ask before every tool.
4. Goose does one small job in VisionClaw's own work folder. VisionClaw looks at the result, and only then says that Goose is ready.

You do not have to set Goose up first. Before every request that needs Goose, VisionClaw makes sure that Goose is really there and starts. If it is, your request goes on, and you hear nothing about it. If Goose is missing, or is there and does not start, VisionClaw asks the question above right then. After a yes it sets Goose up and goes on with what you asked. This also holds where you only ask for a program, as in "write a dice game", and do not name Goose. After a no nothing is installed and the task is not started.

A Goose that you installed yourself is used as it is. To use the one from the fork instead, say "remove Goose", and then ask for a program.

### Getting a newer Goose

To look for a newer Goose, say "update Goose", or press the button Look for a newer Goose now in the settings. You choose where it comes from:

| Source | What it is |
|---|---|
| The fork, github.com/joshknnd1982/goose | The Goose of its makers with one change: it tells its model that everything it makes has to work with a screen reader and the keyboard, and to ask before it installs anything. |
| The original project, github.com/aaif-goose/goose | The Goose of the Agentic AI Foundation, without that change. VisionClaw tells Goose the same with every task either way. |

You can say the source in your request, as in "update Goose from the fork" or "update Goose from the original project".

What happens:

1. VisionClaw asks whether to look on GitHub, and where. Nothing goes online before your answer. "Do not look" ends it.
2. VisionClaw reads which release is the newest on that page, and says so. Where it is the one you have, or an older one, nothing is changed.
3. For a newer one, VisionClaw asks again. The question says the release, its day, its size and where it comes from. It says that nobody at VisionClaw has read or tried this release, and which version VisionClaw was tried with.
4. After a yes, VisionClaw downloads it, holds it against the size and the SHA-256 that GitHub gives, unpacks it and starts it once.
5. The Goose you had is kept beside the new one until the new one has done one small job with your model. If the new one does not start or does not do the job, the old one is put back and the new one is deleted. VisionClaw says which happened.

To go back to the release VisionClaw was tried with, say "remove Goose" and then "set up Goose".

Limits:

- The SHA-256 comes from GitHub like the file. It shows that the file arrived whole, not who made it.
- A Goose that was installed with its makers' installer cannot be kept beside the new one. The question says so before you answer.
- VisionClaw never replaces a Goose by an older one.
- VisionClaw does not look for a newer Goose by itself.

Goose itself sends two requests that no setting stops. It asks the website models.dev for a list of AI models when it starts, and its own window asks GitHub whether there is a newer version. VisionClaw turns off Goose's usage statistics.

### What to say

| To do this | Say |
|---|---|
| Install Goose and set it up | "set up Goose" |
| Hear how Goose is set and which projects you have | "is Goose installed" |
| Start a project | "start a coding project called Garden" |
| Give Goose a task | "ask Goose to write a dice game" |
| Give a task in one project | "ask Goose to add a sound in my Garden project" |
| Go on with the last task | "tell Goose to continue" |
| Have Goose always keep to something | "tell Goose to always use metric units" |
| Hear your hints | "which hints does Goose have" |
| Run the finished program | "run my Garden program" |
| Test a program | "test my Garden program" |
| Have Goose correct what a test found | "correct what the test found in my Garden program" |
| Hear which files changed | "what did Goose change" |
| Put the project back as it was before the last task | "undo what Goose did" |
| Get the work back after that | "bring back what I undid" |
| Keep the work in Git's record | "keep what Goose did" |
| Put a project on your GitHub account | "publish my Garden project to GitHub" |
| Open Goose's own window | "open Goose" |
| Install the version VisionClaw was tried with | "update Goose" |
| Remove Goose | "remove Goose" |

You can also ask for these in the VisionClaw chat.

### Projects

Each project is a folder in Documents, Projects. VisionClaw puts a file called AGENTS.md in it. Goose reads this file at every task. It says that the program is for a blind person who uses NVDA and the keyboard, and that accessibility comes first in whatever language it is written. The file is yours, and you can change it.

A new program, as in "write a dice game", gets a new project by itself. Before anything is written, your model works out what the program is for, and VisionClaw tells you in one sentence: what you give the program, and what it tells you. If you meant something else, press NVDA+Alt+X and say it in other words. The project gets its name from what the program is for. To choose the name yourself, say it: "write a program called Step Counter that ...".

You do not have to know the name of a program to use it again. Say what it does: "run my walking program", "make my plant program accessible", "run the program that says how far I walk". VisionClaw looks at the names of your projects, at what you asked for when each was made, and at what each program tells you. Right after a program was written or run, "it" means that program: "run it", "make it an exe", "make it say the miles too". If two of your programs fit equally well, VisionClaw asks which one you mean. This works in the Ask window, by voice, in the chat, and in the window that describes a picture.

If the file of a program has a name that says nothing, VisionClaw recognises the program by what is in the file, gives the file a proper name, and runs it. If a program was never built, VisionClaw builds it first. If a Python program stops at once, or shows no window, VisionClaw corrects what it can by itself and starts the program once more. If it cannot, it says so, and gives you the words that have Goose correct it.

When you ask for a change and name no project, VisionClaw asks which project it is for. A folder that is there already can become a project too. VisionClaw then tells you if it holds instructions for Goose that somebody else may have written.

Many computers keep the Documents folder in OneDrive. OneDrive then copies your projects to Microsoft's servers whenever it runs. The question before a new project says so where that is the case.

### Attaching files to a coding task

Attach files in the Ask VisionClaw window or in the VisionClaw chat, and ask for a program to be written or changed. See Attaching files to a request.

- Goose gets copies. Your own files are never changed, moved or deleted.
- Where you attach a program's source and name no project, a new project begins with a copy of it. Its name is taken from the file's name.
- Where you name a project, or the file is inside one of your projects, the work is done there. The copies of other files go into the project's folder "attached".
- For a document, such as a Word file or a PDF, VisionClaw also writes its words as a text file beside the copy, because Goose's model reads text. Where the words cannot be read, VisionClaw says so.
- Goose's model is told which files you attached and what each is. It cannot write into the folder "attached".
- The folder "attached" is no part of the finished program, and Git does not record it.
- The answer says where the copies are, and names any file that was left out.

### Libraries a program needs

A Python program may need a library that is not on the computer, such as wxPython for a window. Goose is told never to install anything itself. Instead:

1. If your request names a library, such as "use the library holidays", VisionClaw looks for it before Goose begins. Otherwise VisionClaw reads which libraries the program uses once Goose has written it, and looks whether each is installed.
2. For what is missing, VisionClaw asks pip, Python's own installer, what it would get, without installing it.
3. VisionClaw asks you once for the task. The question names each library with its version, its size, its maker, its licence, and what else comes along with it.
4. After a yes, pip installs exactly those versions from the Python Package Index, pypi.org. VisionClaw looks again, and then builds the program.
5. If you say no, nothing is installed. Goose is told to write the program without that library, and VisionClaw does not ask again in that task. The next request that needs it asks again. Without wxPython a program gets no window; it becomes a program that writes text, or a web page.

| What you want | What to say |
|---|---|
| The libraries VisionClaw installed | "which Python libraries did you install" |
| To remove one, with everything that came along with it | "remove the library holidays" |
| To remove the ones a program needed | "uninstall what you installed for my weather program" |
| To remove all of them | "remove the libraries", or "remove them" after VisionClaw told you what it installed |
| To remove the tools VisionClaw installed too | "remove everything you installed" |

You can say it in other words. VisionClaw compares your words with the list of what it really installed. Where they leave open what you mean, your model chooses from that list. You hear the names before anything is removed.

One question covers everything that goes. It names:

- each library, and the libraries that came along with it and that nothing else needs any more.
- what stays, because another library needs it.
- which of your programs use it. A finished .exe has its libraries inside, so it still runs. "Run my holidays program" then starts that .exe. Where a program has no finished .exe, VisionClaw asks whether to install the library again.

VisionClaw removes only what it installed itself. For other programming languages VisionClaw does not install libraries yet; Goose works with what is on the computer, and says what is missing.

### A game played by ear

An audiogame is a game with nothing to look at: you hear what is there and where it is, and you play with the keyboard. To ask for one, say what the game is about:

| What you want | What to say |
|---|---|
| An audiogame | "make an audiogame where I catch falling objects" |
| A game with sounds | "write a game with sound effects where I dodge cars" |
| A program that makes sounds | "write a metronome program that plays a tone on every beat" |

For a game in Python, which Goose writes unless you name another language, VisionClaw puts two parts of its own into the project, so that the model does not have to write them:

| Part | What it does |
|---|---|
| speech.py | Says things through your screen reader, or with a Windows voice where none runs. It has a window Speech settings. |
| gamesound.py | Makes and plays sounds: a tone, a tone that glides up or down, and a burst of noise. Several sounds play at the same time. A sound is heard on the left, in the middle or on the right, in nine places, so that you hear where a thing is. A sound can play again and again, and get louder or quieter. |

Nothing is installed for either part. The game's window needs wxPython; where it is missing, VisionClaw asks once, as for every library. Goose's model also gets a short note on how such a game is made: the keys, the rules said at the start, a sound for each event, a key for the score, and a slow start.

Limits:

- The sounds are made by the program itself. They are tones, gliding tones and noise, not recorded sounds or music.
- The sound part works on Windows. For a game in another programming language, Goose uses what that language has.
- The sound part was tried with Windows' own sound commands at volume 0, so nobody has listened to it yet. No real model has written an audiogame with these parts yet. Tell the developer how your first game sounds and plays.

### Scripts for JAWS, SandFly and SReader

Goose can write a script for another screen reader than NVDA. Name the screen reader in your request:

| Screen reader | What to say | What is written |
|---|---|---|
| JAWS for Windows, by Freedom Scientific | "write a JAWS script for Notepad that says the time when I press Control+Shift+T" | The script's source (.jss), its key map (.jkm) and its documentation (.jsd), named after the program |
| SandFly, on Android | "write a SandFly script that says the battery level" | One Lua file |
| SReader, on Android | "write an SReader script that announces who is calling" | One JavaScript file |

An add-on for NVDA is asked for as before; see Add-ons written by VisionClaw.

What happens:

1. The task goes to Goose like any coding task, with notes on how that screen reader's scripts are written.
2. VisionClaw reads what was written. If a required part is missing, such as a script that is not ended or a required line of the manifest, Goose is asked once to correct it.
3. The answer says where the files are and how to put the script into the screen reader.

To put a JAWS script in place, copy the files into JAWS's folder for your own scripts; the answer names the folder if JAWS is on this computer. Then open the .jss file in JAWS's Script Manager and press Control+S, which saves and compiles it. For SandFly and SReader, copy the file to the phone and import it under Scripts, Import script.

Limits:

- VisionClaw does not compile a JAWS script, and it does not copy anything into JAWS.
- No script is tried in its screen reader. The answer says so.
- SReader's own guide could not be read. Its maker says its scripts are those of the Backtalk screen reader, and the notes follow Backtalk's guide.

### Hints and notes for Goose

A model that runs on your own computer knows less than a large one on the internet. VisionClaw therefore gives it short notes with every task. You do not have to do anything for this.

Goose reads a file called .goosehints in the project folder at every step. VisionClaw writes this file before each task. The file names the notes that fit the task, which are Markdown files in the folder .goosenotes beside it. VisionClaw chooses them from your words and from the files of the project, and keeps them short, because a model on your computer reads slowly.

| Note | What is in it |
|---|---|
| What is on this computer | Your version of Windows and Python, and which Python packages are installed |
| The programming language | What small models often get wrong in Python, windows in Python, C#, C and C++, Rust, Go, Java, JavaScript, PowerShell and web pages |
| Commands | How a command is written on this computer |
| Changing files | How a program that is there already is changed without breaking it |
| Games | How a game is made for a player who listens |
| Keeping data | How a program keeps what you give it for the next time |
| The files of the project | Which files there are, and which part of the program is where |
| What was done before | Your earlier tasks in this project, in your words, and the files they changed |
| Mistakes made before | Parts of a library that a model made up, or that are missing on this computer, so that the same mistake is not made twice |

#### Your own hints

A hint is something Goose is always to keep to. It counts in one project where you name the project, and in every project where you name none.

| To do this | Say |
|---|---|
| Give a hint for one project | "tell Goose to always sort the plants by month in my Garden project" |
| Give a hint for every project | "tell Goose to always use metric units" |
| Give it in other words | "add a hint to my Garden project: spring starts in March", "from now on Goose should answer in Spanish" |
| Hear your hints, and which notes Goose got | "which hints does Goose have", "read the hints of my Garden project" |
| Take one out | "forget the hint about metric units", "forget the last hint for Goose" |
| Take all of them out | "forget all my hints for Goose" |
| Write them yourself | "open the hints of my Garden project" |
| Forget the mistakes that were kept | "forget the mistakes Goose made" |

A hint counts from the next task on. It does not change a program that is finished: ask Goose for that. "Undo that" takes a hint out again, or puts it back. VisionClaw does not keep a hint that looks like a password.

"Open the hints of my Garden project" opens the file in Notepad. Write your hints under the heading "Your own hints", one to a line, and save with Control+S. VisionClaw keeps what stands there and never changes your words. The part below it, "Notes from VisionClaw", is written again before every task.

#### What VisionClaw keeps to

- Your hints for every project, and a few lines that say that you use NVDA, are in Goose's own settings folder. Goose reads them in its own window too. "Remove Goose" takes VisionClaw's lines out again, and leaves your hints.
- A file .goosehints that somebody else wrote, as in a project from the internet, is not changed. VisionClaw's hints are then in a file called .goosehints.local beside it, and Goose reads both.
- Goose may read these files, and may not change them.
- Neither the file nor the notes are put into Git's record or on GitHub.
- Of a mistake, only the name of the library or tool and what is missing in it is kept, nothing of your program.
- Mistakes and earlier tasks are not kept in a private place, for a request from the VisionClaw chat, or where "How much VisionClaw learns by itself" is set to nothing.
- Everything stays on this computer.

### While Goose works

VisionClaw asks once for the task and names the folder and the model. You can turn this question off, see "Let Goose run without asking". Then VisionClaw says each step, such as "Goose is writing the new file dice.py, 12 lines". A task can take several minutes. NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it.

| What Goose wants to do | What VisionClaw does |
|---|---|
| Look at files of the project | Allows it and says it |
| Write or change a file in the project | Allows it after the one yes for the task, and says it. A setting changes this to a question before every change |
| Run a command that only looks | Asks, and offers "Yes, and whatever only looks for the rest of this task" |
| Run a command that changes something | Asks every time and says what it changes |
| Run a program it wrote | Asks every time. VisionClaw cannot say what that program does |
| Run a command VisionClaw cannot explain | Says so, reads the command word for word, and asks. No is the first answer |
| Anything outside the project folder | Asks every time. Files for a folder that Goose's model made up, which is not on your computer and which you did not name, go into the project folder without a question |
| Delete for good, change Windows' security, or end NVDA | Does not allow it, and says why |

VisionClaw's reading of a command prevents accidents. It is not a guarantee that nothing can go wrong.

### When the model gets stuck

VisionClaw watches the model while Goose works. It stops the model when one of these happens:

- It writes the same text again and again in one answer.
- One answer grows far too long, or nothing comes for minutes.
- It runs the same command three times with the same result, and changes nothing in between.
- It writes the same file from the beginning five times.

You then hear what happened, such as "Goose's model wrote the same text again and again, so VisionClaw stopped it". The model is told what went wrong and what to do instead, and is asked again. What it had written until then is kept. VisionClaw reads it, corrects what it can by itself, and builds the program where that works.

This happens at most three times for one task. If the model still does not get out of it, VisionClaw stops, tells you why, and says that the program is not finished. Then you can ask for less at once, or choose another model with NVDA+Alt+M.

While a long answer is written, NVDA+Alt+P says about how many words there are so far.

### Changing a program that is there

Say what you want to be different, right after the program ran or with its name: "make it say the kilometers too", or "add a high score to my dice game program". You do not have to know what its file is called or where it is.

1. If the program is one file that is not too long, VisionClaw puts the program itself before the model, together with your words.
2. If the model looks for a file that is not there, VisionClaw tells it at once which file the program is in.
3. When Goose is done, VisionClaw looks at the program's files. If nothing in them changed, the model gets the file again and has to make the change. This happens at most twice. You are not asked anything.
4. If the model wrote only a part of the program, VisionClaw puts the file back, tells the model what was missing, and has it try again.

If the change was still not made, you hear "Nothing was changed: your program is as it was", and what you can do: say it in other words, or choose a larger model with NVDA+Alt+M. What the model wrote is in the box Last task of the Ask window (NVDA+Alt+C).

VisionClaw checks that the program changed, that it is whole, that it starts, and that what it could do before still works, see "Every program is tested". It cannot check that the change is the one you meant. Run the program to hear it, and say "undo what Goose did" if you do not like it.

### Let Goose run without asking

If the questions about commands are too many for you, you can turn them off:

1. Press NVDA+N, then P, then S, then the arrow keys to the category VisionClaw.
2. Tab to "While Goose works on a task, ask".
3. Choose "Only before what cannot be put back; Goose writes and runs its commands by itself", and press OK.

From the next task on, Goose begins as soon as you have asked. This holds also where you do not name Goose, as in "write a dice game", whatever "Hand coding projects to Goose" is set to, unless it is set to hand over only what names Goose. It writes its files, runs its commands and tries the programs it wrote. VisionClaw says each step and does not wait for you. The commands themselves, word for word, are in the box Last task of the Ask VisionClaw window.

A command that only looks runs without a question too, also where it looks outside the project folder.

VisionClaw still asks in these cases, because "undo what Goose did" puts back only the project folder:

- Your words did not say for certain that you want a program written, or Git is not on this computer, so that nothing could be put back.
- Something is to be downloaded or installed, such as a compiler or PyInstaller.
- Goose wants to change something outside the project folder, or a command names a place outside it.
- A command deletes, installs, downloads or publishes something, as far as its words say so.
- Goose wants to use a tool that VisionClaw does not know.
- Goose's model itself asks you something.

What VisionClaw never allows stays that way, such as deleting for good or changing Windows' security.

Know this before you choose it: VisionClaw cannot say what a program Goose wrote does when it runs, and with this choice nobody is asked before it runs. NVDA+Alt+X stops the task at any time.

When Goose has finished, VisionClaw builds the finished program, says where it is, and says which files are new, changed or gone. It reads this from the folder itself. After that comes what Goose's model wrote.

Goose can use six tools of VisionClaw: say something to you, ask you a question, hear which window you are in, check a window or web page for accessibility problems, ask about the look of the window in front, and look something up in NVDA's help. These tools only look or speak. In a private place, such as a password manager or a banking page, they tell nothing about the screen.

### Accessibility of the programs Goose writes

In every programming language, VisionClaw puts accessibility before looks and extra features. You do not have to ask for it. It holds for programs with and without a window, for web pages, phone apps, programs for Linux, NVDA add-ons, and programs that are taken apart and written again.

1. With every task, VisionClaw tells Goose how a program in that language is made readable for a screen reader and workable from the keyboard. Web pages follow the Web Content Accessibility Guidelines, WCAG 2.2.
2. When Goose has finished, VisionClaw reads the program's files. It looks for what certainly stands in the way, such as a field with no label right before it, a button without a name, or a window whose contents a screen reader cannot find. In a program that only writes text, it looks for a screen that is cleared and for pictures drawn out of signs, because a screen reader says every sign. It also looks for a button whose result is only shown and never spoken, because NVDA does not read a text that changes somewhere else in the window. In Python programs this includes a button that says one thing and only shows another, such as a game that says the roll and not the score, and a button with several results of which only the first is spoken. VisionClaw puts the results together itself, so that you hear all of them at once: "3810.0, Distance walked (kilometers): 3.81". Each result also stays in its own field. A program that talks with a voice of its own needs controls for its rate, pitch, volume and voice.
3. What this task brought in goes back to Goose, up to two times. Where it is in one short file, the model gets that file and writes it again, and VisionClaw goes on as soon as the file is written. If what it writes is not the whole program, VisionClaw puts the old file back. A field with no label in a Python program is no work for the model: VisionClaw writes the label itself, named after what the program calls the field. It also corrects where the keyboard goes in such a window: the Tab key moves between the controls, the window opens in the field you type into and not in an empty result, and a button that can no longer be pressed hands the keyboard to the one that can. In a program that Goose has just written, a field that shows several results can be read line by line, a field to type in does not begin with the text of its own label, and it takes every key you type. Where nothing else is wrong, no model is used and it takes only seconds.
4. You hear what was corrected and what is still there.

Where a program opens a window of its own, VisionClaw also says how many of its controls have no name for NVDA. It remembers that. When you then say "ask Goose to make my Garden project accessible", Goose is told of it, in every language. Run the program again to hear whether it is corrected.

What was wrong before the task is said and left as it is. To have it corrected, say "ask Goose to make my Garden project accessible".

VisionClaw reads web pages, and programs in Python, Java, C#, C, C++ and PowerShell, and the screens of Android apps. In Go, Rust and JavaScript it reads only what such a program writes. Programs in other languages get the instructions but are not read afterwards. This reading finds only certain faults. When it finds nothing, that is no proof that the program is easy to use. Windows of Python programs are made with wxPython where it is on your computer; without it, Goose is asked for a program that only writes text, or a web page.

This part was used inside NVDA with a Python game and Qwen3 14B. In the other languages it has been tested only with stand-ins.

### Run a finished program

Say "run my Garden program", with the name of your project. You can also say "play my dice game", "run the program Goose made", or name one file: "run spring.py in my Garden project". You can also give a file's whole path. Then exactly that file is run, whether it is in a project or not. Goose does not have to be running for this, and no model is used.

VisionClaw finds the program in the project folder. Where there are several, you choose one. Then it asks before anything runs. The question names the file and says what the program says of itself. You have three answers: "Yes, run it", "Yes, and do not ask again until it is changed", and "No". If you let Goose run its commands without asking, a program of your own projects runs without this question. A file in no project is always asked about.

| The program | What happens |
|---|---|
| Only says something | VisionClaw runs it and reads what it said. To have it in its own window, say "open my Garden program" |
| Waits for what you type, as many games do | It opens in its window, see "The window of a program that only writes text". Before it is built, it opens in Windows' own console window, where Enter closes it at the end |
| Has a window of its own | Its window opens, and VisionClaw says which window is in front |
| Is a web page | It opens in your web browser |
| Is a PowerShell script | It is checked, explained and asked about like every PowerShell script |
| Was built, such as an .exe made from C or Rust, or a Java program | It is run like the kinds above. If it has not been built yet, say "compile my Garden program" |

When the program stops with an error, VisionClaw says the error and the words that have Goose correct it. A program that is still running after the time set for PowerShell scripts is ended, except where it has a window of its own. NVDA+Alt+X stops it at any time.

VisionClaw cannot say for certain what a program does when it runs. It runs Python programs, PowerShell scripts, web pages and Node.js programs. Python or Node.js must be on your computer. You cannot give the program options yet.

### Take a program apart, and write it again

VisionClaw can read a program that you have only as a finished file, such as an .exe or .dll, and turn it back into source code. This is called decompiling or reverse-engineering. Goose can then write the program again in another language. All of it happens on this computer.

| To do this | Say |
|---|---|
| Get source code from a program and hear what it does | "decompile notes.exe" |
| The same for the file you are on in File Explorer, or the program in front | "reverse engineer this program" |
| Have it written again | "rewrite notes.exe in Python" |
| Hear what it was made with | "what language was notes.exe written in" |
| Get one of the tools | "download Ghidra" |
| Hear which tools are here | "is Ghidra installed" |
| Remove one that VisionClaw downloaded | "remove Ghidra" |

You do not have to use these words. Where plain code is not sure what you mean, your model decides whether you want a program taken apart.

VisionClaw asks one question before it starts. It names the file, says what kind of program it is and where the result goes, and names every tool that is missing, with its size, its source and its licence. After a yes:

1. The missing tools are downloaded, checked and unpacked into VisionClaw's own folder. Nothing is installed into Windows, and no setting of Windows is changed. Tools that are on the computer already are used.
2. The program is read. It is not run or changed. A small program takes about a minute, a large one many minutes. NVDA+Alt+P says how far it is, and NVDA+Alt+X stops it.
3. Its functions go into a coding project, one file each, with their assembly beside them and a list called OVERVIEW.md. VisionClaw writes what it knows into them, such as the program's texts and which function starts the program.
4. Your model says in a few sentences what the program does. It can be wrong.

| Kind of program | Tool | Result |
|---|---|---|
| .NET program | ILSpy's command line tool, 9 MB | C#, close to the original |
| Machine code for Windows, Linux or macOS | Ghidra, 543 MB, with Java 25, 135 MB | C and assembly. The names of functions are lost |
| Any | Detect It Easy, 30 MB | What it was made with |

Android and Java programs and compiled Python files cannot be taken apart yet.

When you ask for the program to be written again, the question has two ways of saying yes. With "Yes, and the old program may run to be compared", this happens:

1. VisionClaw runs the old program with up to about 25 different inputs, to see what it does. Your model proposes the inputs, and VisionClaw adds more.
2. Your model writes the new program in Python, one function at a time. You hear which function it is at. What is written is in the project folder at once, also if you stop it. In another language, Goose writes it as a whole.
3. VisionClaw runs both programs with the same inputs. Where they differ, it hands Goose one difference to correct, and compares again. A version that is far off is written once more by Goose as a whole. A change that makes it worse is taken back. If nothing differs, Goose has nothing to do.
4. This ends when both do the same every time, or when several changes in a row did not help. VisionClaw keeps the best version and says how many inputs gave the same result.

Both programs run in an empty folder that is deleted afterwards. Choose this only for a program you trust, because VisionClaw cannot say what the old one does when it runs. Without it, your model still writes the program, but nothing shows that it does the same.

VisionClaw compares programs written again in Python. In another language it compares an .exe file that Goose builds, if the tools for building are on this computer.

Small programs that work with text and numbers are the best fit. A program that keeps tables or records inside a function often does not come out right yet. A large program can be too much for a model on your computer. Whether you may take a program apart depends on its licence and on where you live.

### Putting changes back

Before each task, VisionClaw keeps the state of the project folder with Git. "Undo what Goose did" puts the folder back to that state, after a question that names the files. Files you changed yourself since then go back too, and the question says so. What was there is kept, and "bring back what I undid" brings it back. "Undo that" also works right after a task.

### Publishing to GitHub

"Publish my Garden project to GitHub" puts the project on your own GitHub account. It is private unless you say "public". VisionClaw asks every time. It uses GitHub's own program, gh, and offers to install it where it is missing. The first time, GitHub's sign-in opens in a command window and in your browser. You sign in yourself. VisionClaw sees no password. Files whose names say that they often hold a password or a key are not published.

### Goose's own window

"Open Goose" opens the window of Goose. When you open Goose from the Start menu instead, it uses the same model and asks before every tool too, but its command shell is then the Windows command prompt. NVDA must be running, because VisionClaw provides the model.

VisionClaw makes this window usable with NVDA. It works by itself as soon as Goose's window is in front, and only there. Nothing in Goose is changed. In this window Goose asks its own questions, and VisionClaw's rules for a task do not apply: you answer yourself.

#### Keys in Goose's window

| Key | What it does |
|---|---|
| Alt+1 | Goes to the message box |
| Alt+2 | Reads Goose's question, where it asks for your permission, and goes to the first answer, Allow Once. Tab goes to the others |
| Alt+3 | Reads the last message. Pressed again within 15 seconds, the message before it |
| Alt+4 | Says what Goose is doing |
| Alt+5 | Stops what Goose is doing |
| Alt+6 | Lists your chats. Enter opens the chosen one |
| Alt+0 | Says these keys |

You can change these keys in NVDA's Input gestures dialog, under VisionClaw in Goose, while Goose's window is in front.

#### What NVDA says there by itself

- Goose's answers, a paragraph at a time, as they come. The setting Read Goose's answers in its own window as they come turns this off.
- That Goose asks for your permission, for what, and what the answers are. If you are in another program, NVDA says that Goose asks.
- That Goose has finished.
- The name of a window Goose opens over its page. The focus is put into it.
- The item you reach with the arrow keys in the list that / and @ open in the message box.

#### In browse mode

- B goes to buttons, and also to the areas that only take a click, such as the chats in the sidebar and the cards of the chat history. Enter opens them.
- D goes from message to message, and says whether it is yours or Goose's.
- Switches, fields, lists and buttons that Goose gives no name have one, taken from the text beside them. Buttons with the same name, such as Edit, are said with what they belong to.

#### What stays difficult

- The field that records a new keyboard shortcut in Goose's settings takes every key, Tab and Escape too.
- Escape closes the whole Settings page.
- Goose moves the focus into the message box after an answer.
- Changing the width of the sidebar, and quoting a marked part of an answer, need the mouse.

The names and keys were made for Goose 1.64.0. In a newer Goose a part may have moved. It is then read as Goose gives it.

### Removing Goose

Say "remove Goose". VisionClaw asks first, takes its own settings out of Goose, puts back what stood there before, and deletes Goose's folder and its Start menu entry. A Goose that winget installed is uninstalled by winget. Your projects stay. Goose's own record of its sessions stays too, and VisionClaw says where it is.

## Chains of steps

A chain is several small steps done in order for one request. Each step is one job VisionClaw already has: opening something, reading a place, changing a setting, or finding something out with a command. A chain has up to ten steps. Each step is guided by the skill that speaks most about it, and what one step finds is handed to the next step under a name. A chain is text, like a skill. It holds no code.

### When a request becomes a chain

A request becomes a chain by itself in these cases.

- It has three things to do or more, as in "open notepad, check the recycle bin, then read the system tray".
- One thing needs what the thing before it finds.
- A skill guards or checks one of its steps.
- One of two steps is done with a command.

Two things that need nothing of each other, such as "open notepad and type hello", are done as they always were. One thing is never a chain.

### The steps before they happen

VisionClaw tells you the steps before they happen. A chain of up to three steps is only told. You hear "VisionClaw will do this in 3 steps", then each step, numbered, and which of them change something.

A chain of four steps or more is asked about first. Choose with the Up and Down Arrow keys and Enter.

| Choice | What it does |
|---|---|
| Go ahead | Does the steps. |
| Change it | Lists the steps so that you can leave one out. A step that needs what the left-out step finds is left out with it, and VisionClaw says so. |
| No, do nothing | Does nothing. Escape is the same. |

Whatever you choose, every step that changes something still asks you for itself. The question before the chain never takes the place of that question.

| Setting | Choices | What it does |
|---|---|---|
| Before a request of several steps, say the steps and ask | When there are four steps or more; fewer are only said. Also for a shorter one that changes something. Never ask about the steps; only say them. | Chooses when the steps are asked about. The first choice is the default. |

### While a chain runs

Each step is said as "Step 2 of 5", with what it does, in your own words where the steps came from your request. NVDA+Alt+P says which step VisionClaw is on and what it waits for. NVDA+Alt+X stops the chain.

After a stop, say "carry on". The chain goes on from the step that was not done. The steps that were done are not run again, and what they handed on is kept. A chain that has worked for 15 minutes, not counting the time it waited for your answers, stops by itself and says what was not done.

### How steps depend on each other

- A step is left out when what it depends on was not found, or after you said no to the step before it. The answer then says "So this was not done".
- A step can be repeated for each thing of a list, at most eight times. VisionClaw says what was left out.
- A skill can guard the steps it guides with a rule: only looks, no secrets, no buying, no deleting, no power, no downloads, stay in program, ask every change. A step that would break a rule is not done, and you are told which skill forbids it and why. A guard can only forbid or add a question. It never takes a question away.

### Chains that come with VisionClaw

Each chain starts when your request has its words, and each can be run by its name.

| Chain | What it does | What to say |
|---|---|---|
| Find and read | Searches a folder's files for a word, then reads the start of the first file that has it. | "search my documents for the word dentist and read me the lines around it" |
| Why did NVDA do that | Reads NVDA's log, the control you are on and the running add-ons. | "find out why NVDA did that" |
| Make this program usable | Learns the window in front, plans the fixes for the whole program, asks Windows about it, then makes the fixes after one question. | "make this program usable" |
| Write an add-on with checks | Writes the add-on piece by piece, asks before it is turned on, then looks whether it is among the add-ons VisionClaw made. | "write an add-on that says the time when I press NVDA+Shift+T, and check that it works" |
| Fix a coded add-on | Reads the errors in NVDA's log, then has the add-on corrected and checked again. | "my add-on stopped working, find the error and fix it" |
| Fix VisionClaw itself | Reads VisionClaw's own log, says what went wrong, corrects one function of its own code after asking you, and says how to take the correction out. It starts only when your own words ask for exactly this. | "find the bug in your own code and fix it" |
| Change a setting safely | Reads an NVDA setting, changes it after asking you, reads it back, compares the two and says how to put it back. | "turn off the typing echo and read it back to me" |
| Change a Windows setting safely | The same for a setting of Windows. See Commands on your computer: PowerShell. | A request to change a Windows setting, with "and read it back" |
| Open or close a program and confirm | Opens or closes the program, reads the list of open windows to see that it happened, and says where you are now. | "open notepad and make sure it really opened" |
| Tidy a folder | Says how much room the folder takes, which files are the largest and which are there twice. It changes nothing; each later change is asked about. | "tidy up my downloads folder" |
| Get a tool and use it | Says whether the tool is on this computer, asks before it is downloaded, and uses it for what you asked. | "get grep and use it to find dentist in minutes.txt" |
| NVDA inside and out | Asks NVDA itself first, then Windows about NVDA and its add-on folders. | "look at NVDA inside and out" |
| Check an add-on's code | Checks a Python file of yours for syntax errors and finds the lines that import something. It runs nothing. | "check my add-on code in myAddon.py" |

### Working with chains in words

| What you want | What to say |
|---|---|
| List the chains | "what chains do you have" |
| Hear one step by step | "what does the chain find and read do" |
| Run one by its name | "run the chain find and read for the word roof in my documents" |
| Make one of your own | "make a chain that checks the recycle bin, then reads the system tray, then opens notepad" |
| Make one with a name | "make a chain called morning check that ..." |
| Turn one off or on | "turn off the chain tidy a folder", "turn on the chain tidy a folder" |
| Delete one of yours | "delete the chain morning check" |

What follows the chain's name in "run the chain" is what it is run for.

When you make a chain in words, each thing you say becomes a step. A step whose job VisionClaw cannot tell for certain is named, and then nothing is saved. VisionClaw asks before the chain is saved, with its steps read out. Nothing is run when a chain is made. "run the chain morning check" runs it.

A chain that comes with VisionClaw can be turned off but not deleted. A chain of yours with the name of one of VisionClaw's takes its place. Your chains are kept as files, one folder for each with a file `CHAIN.md` in it, in the folder `chains` of VisionClaw's data. A portable copy carries them. A chain that has something wrong with it is not used, and "what does the chain ... do" says what is wrong.

The skills window shows chains in the Show list under Chains of steps. Chains are made and deleted in words or as files, not in the window.

### Limits of chains

- Change a setting safely works for NVDA's own settings. Change a Windows setting safely works for the settings of Windows listed under Commands on your computer.
- Tidy a folder only reports.
- A chain made in words takes only steps whose job VisionClaw is sure of.

## Scratchpads

A scratchpad is a Markdown file on which VisionClaw and its models write down what they find while they work, so that they can look it up later. You can open, change and delete every scratchpad. What you write into one counts at once.

### Kinds of scratchpad

- A task scratchpad holds a task that you do over several requests. You start it.
- A learning scratchpad holds what VisionClaw found out in one program or website.
- The descriptions scratchpad holds the last twelve descriptions of the screen and of pictures.
- Each request also has its own scratchpad for the facts its next step needs. VisionClaw deletes it when the request ends.

### Task scratchpads

Press NVDA+Alt+C and say "start a scratchpad for setting up my game: install it, set the volume, then learn the keys". While the scratchpad is open, VisionClaw reads it with every request and writes down what each request did. Only one task scratchpad is open at a time.

| What you want | What to say |
|---|---|
| Write a fact on it | "write on the scratchpad that the volume slider is the third control" |
| Add to its list | "add buy batteries to the scratchpad" or "add buy batteries to the to-do list on my scratchpad" |
| Check off a step | "check off step 2" |
| Hear what is next | "what's next" or "where was I" |
| Hear it | "read my scratchpad" |
| Open it in your program for text | "open my scratchpad" |
| Close it when the task is done; it is kept | "close the scratchpad" |
| List your scratchpads | "which scratchpads do I have" |
| Delete one or all | "delete the scratchpad" or "delete all scratchpads" |

VisionClaw always asks before it deletes a scratchpad.

### Doing the list a step at a time

With a task scratchpad open, say "do the next one", "do step 3 on my scratchpad" or "let's do the second thing". VisionClaw does that thing as if you had asked for it, and says how it understood it. When it went well, VisionClaw checks it off and says what is next. A thing that did not go well stays on the list. Say "check off 3" when you did it yourself.

### Carrying on after you stop

Press NVDA+Alt+X to stop a request. For 30 minutes VisionClaw keeps what its steps found, in memory only. Say "carry on" or "continue where you left off" to go on from the step where it stopped. What the earlier steps found may be out of date, and VisionClaw says so.

### Learning scratchpads

VisionClaw keeps what its models write on a scratchpad for the program or website you were in, and gives it to later requests there. It uses lines of another program only where they share a topic and words with the request. It also writes down when no way of looking found anything in a program.

To add your own line, say "write on the scratchpad for this program that the mixer opens with Control+M". To hear the lines for the program you are in, say "what have you learned here".

Every line counts how often a request it was given to went well, for example "used 3 times, 2 went well". A line that went with requests that did not go well at least twice, and more than twice as often as they went well, is moved under Set aside in its file, where no model reads it. Move it back under Notes to use it again. Your own lines are never set aside.

When VisionClaw writes an add-on for the program in front, it is given at most two fitting lines from that program's scratchpad.

### Descriptions

The descriptions scratchpad holds the last twelve descriptions made with NVDA+Alt+A, NVDA+Alt+W, NVDA+Alt+F and NVDA+Alt+D, and those made in a request. Ask about one later by pointing back at it: "what was the phone number in the picture you described". To clear it, say "delete the descriptions scratchpad".

### Asking about what was written down

Questions are answered from scratchpads too: "what did you write on the scratchpad about the vocals". Other questions are given the lines of the open task scratchpad and of the program you are in. An answer made from scratchpad lines alone says that it was written down before and may be out of date. You can rewrite the instructions for these answers in How VisionClaw answers, and your own instructions. They are called "Answers taken from VisionClaw's scratchpads" and "Add-ons written with lines from a program's scratchpad".

### Where scratchpads are kept

The scratchpads are Markdown files in the folder `scratchpads` of VisionClaw's data folder. The file `SCRATCHPADS.md` lists them.

| Setting | Choices | What it does |
|---|---|---|
| Let the models keep scratchpads: write down what they find while they work, learn from it in each program and website, and keep the last descriptions | On or off; on at first | When off, the models write nothing down and VisionClaw keeps no description. A task scratchpad that you start yourself is kept either way. |

The very smallest models are never asked to write a line down.

## Learning about a program

VisionClaw can read about the program or game you are in, from the internet, and keep what it finds as notes on your computer. You can then ask questions about the program.

### Asking VisionClaw to learn about a program

Say "learn about this program" or "learn about this game" while you are in it. You can also name one: "learn about Audacity".

1. VisionClaw works out the program's name, and whether it is a game, a program or a utility, from what Windows reports: the file name, product name, version and window title.
2. VisionClaw asks before anything goes online, whatever your settings say. The question says what is sent.
3. VisionClaw reads Wikipedia for what the program is, Wikidata for the address of its website and manual, and then that website: its first page and up to five more about keys, getting started, the interface or accessibility.
4. VisionClaw writes short notes from the useful sections. The very smallest models do not write notes; for them the notes are the page's own words.
5. VisionClaw keeps one Markdown file for each program.

If the program is a game that VisionClaw did not know, it says so and records it as a game in the file `apptypes.md` in its data folder. You can change or delete that row.

### What is sent

VisionClaw sends the program's name to Wikipedia, one request to Wikidata, and requests for pages to the program's own website, as a browser would. Each sees your internet address. Every request calls itself "VisionClaw" with its version and "NVDA screen reader add-on", and carries nothing else about you or your computer. VisionClaw's log lists every address.

VisionClaw does not use a search engine, because search engines turn programs away. A program without a Wikipedia article is not found, and one whose website is not on Wikidata gets only what Wikipedia says. For these, search in your own browser and add a page, as described below.

### The notes

The notes are Markdown files in the folder `notes` of VisionClaw's data folder. A file says at its top that it is from the internet and may be wrong, and under every note it says which page it is from.

Ask your questions in the program: "how do I duplicate a line", "which key closes a tab", "what is this program". VisionClaw looks in the notes together with NVDA, the program, its window and Windows. An answer from the notes begins "From the notes on", followed by the website.

| What you want | What to say |
|---|---|
| List the programs with notes | "which notes do you have" |
| Open the notes to read or change | "open the notes on this program" |
| Delete the notes on a program | "delete the notes on this program" |
| Delete all notes | "delete all notes" |

VisionClaw asks before it deletes notes, as it does before other changes. You can turn that question off with the setting "Ask me before VisionClaw changes a setting, clicks, presses keys or types".

### Adding a page from your browser

Open any page about the program in your browser and say "add this page to the notes on Notepad++". VisionClaw reads the page through NVDA as your browser shows it, and asks before it adds the notes. It fetches nothing from the internet for this, so it works for pages behind a search, a login or a cookie question that you answered yourself.

## Guides and training material

VisionClaw can read the NVDA developer guides and free training material about NVDA. Everything it reads is kept as Markdown files that you can open.

### The NVDA developer guides

The NVDA Developer Guide from NV Access comes with VisionClaw as Markdown text, as it was when your version was built, under the same licence as VisionClaw. You need no download for it. The NVDA Add-on Development Guide does not come with VisionClaw, because its authors have not said that it may be passed on.

To get newer copies of both, say "get the latest NVDA developer guides". VisionClaw always asks first, whatever your settings say. It then downloads the NVDA Developer Guide from NV Access and the NVDA Add-on Development Guide from the NVDA add-ons community, turns them into Markdown text and keeps them on your computer. Only these two requests are sent, with nothing about you or your computer. What comes back is text to read, never a program. VisionClaw never does this by itself.

| What you want | What to say |
|---|---|
| Hear which guides are here, from which day and in which folder | "which developer guides do I have" |
| Open the folder of the guides | "open the developer guides folder" |
| Remove the downloaded guides | "delete the developer guides" |

VisionClaw asks before it deletes the guides. The copy that came with VisionClaw stays. If VisionClaw says that an older VisionClaw kept your guides, ask for the latest guides once more.

### How the guides are used

- Questions about writing for NVDA, such as "what does the developer guide say about events", are answered from the guides in plain words, without code read out. The answer says which guide it is from.
- When VisionClaw writes or corrects an add-on, the model is given single lines of the guides that fit your request and that VisionClaw's own notes do not cover: one line about one function, never a whole code example.

### Free training material

Say "get the free NVDA training material". VisionClaw names the sites and how many requests it sends, and always asks, whatever your settings say. It then downloads 18 pages and keeps them as Markdown text.

- From the NVDA wiki, written by NVDA's community: coming to NVDA from JAWS, coming from Window-Eyes, the ribbon of Office, which programs work with NVDA, more voices, and NVDA's log.
- From the American Foundation for the Blind: the eight lessons of "Learn NVDA", from 2016, as transcripts.
- From Hadley: the four workshops of the "NVDA Screen Reader Series", as transcripts.

The American Foundation for the Blind and Hadley keep their copyright, and the wiki states no licence. The pages are kept for your own reading on this computer, each file says where it is from, and nothing is passed on. VisionClaw never downloads them by itself.

VisionClaw looks in this material after NVDA's own user guide. It uses the lessons when you ask to learn or be taught something, or say that you are new. It uses the page for people from JAWS when you name JAWS. Say once "I come from JAWS", and VisionClaw remembers it and looks in that page for every question. An answer made from a lesson says where it is from.

| What you want | What to say |
|---|---|
| Hear what is on the computer | "which training material do I have" |
| Remove the downloaded material | "delete the training material" |

VisionClaw asks before it deletes the material.

### Files you can open

These folders are in VisionClaw's data folder.

| Folder | What it holds |
|---|---|
| `guides` | The developer guides that you downloaded. |
| `training` | The training material, one folder for each source. |
| `notes` | Notes on programs. |
| `memories` | Your memories. |
| `skills` | Your skills. |
| `help` | NVDA's own user guide, its list of what is new, and the help of each of your add-ons. VisionClaw makes these again when NVDA or an add-on is updated. |

### What VisionClaw can download

Say "what can you download for me", or press the button "What VisionClaw can download for you" in VisionClaw's settings. VisionClaw names everything it can get from the internet for you, says which of it is on your computer already, and gives the words that get each. The list includes the developer guides, the free lessons, notes on the program you are in, a newer version of VisionClaw, newer models, the speech model, command-line tools, a newer engine and FFmpeg.

VisionClaw also says it in one sentence after an answer where it fits. After you ask for an add-on, it says that the guide for writing add-ons can be downloaded. After you ask to be taught something, it says that lessons can be downloaded. Each sentence begins "This is said once" and is never said again. Nothing is downloaded until you ask and say yes.

## What VisionClaw learns by itself

VisionClaw writes some things down without being asked: what you ask for again and again, what worked on this computer, and requests of yours that went well more than once. Everything it writes is a file in the folder `learned`, `memories`, `skills`, `chains` or `scratchpads` of VisionClaw's data folder. You can open, change and delete these files, and nothing leaves your computer. VisionClaw tells you in one sentence after the answer, once. You can always undo it.

### What VisionClaw keeps

- A memory from what you said. When you say something lasting about yourself or how you like things done, such as "I prefer short answers", VisionClaw keeps it in your own words. See Memories.
- A memory from what you did. When you make the same choice at least 3 times, on at least 2 different days, VisionClaw writes a fixed sentence about it, for example when you always answer a question about downloading a tool with "use what is already on this computer". VisionClaw says once: "VisionClaw noticed this from what you chose 3 times, and wrote it down". Say "that is wrong" right after that, and VisionClaw forgets it and never writes it again.
- An instruction for its answers. When you correct how its answers sound 3 times, as with "shorter", "too long", "more detail", "tell me the key first", "the number first" or "don't spell out the keys", every answer is told that instruction from then on. It comes after VisionClaw's own wording and before your own instructions in How VisionClaw answers. Your own instructions always win: a learned instruction that they contradict is not used. At most two go with one answer.
- A skill. When the very same request went well twice and never badly, VisionClaw does the same steps straight away the next time you say the same words in the same program. Only those very words start it, and every step that changes something still asks you. No skill is kept for a request VisionClaw already understands the same way without one, such as a simple question, and an answer that says nothing found answers your question never counts as one that went well.
- A chain. When a request of three things or more went well twice, VisionClaw keeps it in your own words. It never keeps a chain with a step that reads VisionClaw's own log or corrects its own code.
- A line about this computer. When a command turns out not to be on this computer, VisionClaw writes that silently on the scratchpad called this computer, and uses it when a later request is about the same thing.

### Where VisionClaw never learns

VisionClaw does not learn in these places, and does not use there what it learned elsewhere: a password field or password manager; banking and payment pages; a browser's private window; health pages; tax, government, legal and insurance pages and programs; a remote session; any time NVDA's screen curtain is on; sign-in pages and account or security settings pages; VisionClaw's own windows; and every program or website on your own list (see Forbidding learning). In a mail program, a chat or a document, VisionClaw keeps names and structure but never what a look found in the content.

VisionClaw never writes down by itself what looks like a password, a card or account number, an address or a telephone number. It learns nothing from a request you stopped, a change that failed, something you said no to, or words that say "do not remember this". It keeps nothing about another person as a fact about you.

VisionClaw tells these places from the program's name, the window's title and the page's address. It errs on the side of not learning, and it does not recognise every private place. Use your own list for what it misses.

### Choosing how much it learns

| Setting | Choices | What it does |
|---|---|---|
| How much VisionClaw learns by itself | Nothing: only what I ask it to remember | VisionClaw writes nothing by itself. |
| | Ask me first, each time, before it keeps a memory, an instruction or a skill | VisionClaw asks about each thing, with the answers Keep, Not this and Never this. |
| | By itself, and tell me in one sentence after the answer | VisionClaw keeps things and tells you. This is the choice at first. |
| | By itself and quietly; I ask what it learned when I want to hear it | VisionClaw keeps things and says nothing. |

You can also choose by words: "stop learning by yourself", "ask me before you learn", "learn quietly", "learn by yourself and tell me". Say "how much do you learn by yourself" to hear the choice.

The setting Remember things still decides what VisionClaw keeps of what you say about yourself, and the stricter of the two settings holds. A correction such as "no, I meant" is learned only after you say yes.

### Hearing what VisionClaw learned

| What you want | What to say |
|---|---|
| Hear what it learned | "what did you learn" |
| Hear what it learned today | "what did you learn today" |
| Hear what it learned about a program | "what did you learn about notepad" |
| Open the list of everything it learned | "open the learning inbox" |
| Hear what went into the last answer | "what did you use for that" |
| Hear the learned skills | "show learned skills" |
| Hear the learned chains | "show learned chains" |

Each thing is said with what it was learned from, such as "from 3 requests on 2 days", and how the requests it was used for went. "What did you use for that" says which of your memories, scratchpad lines and lessons VisionClaw gave its models for the last answer, and for what.

The button What VisionClaw learned by itself, to read or delete in the settings opens the folder `learned`. It holds `INBOX.md`, which lists everything with your own words it came from and the words that undo it; `prompts.md`, the learned instructions; and `never.md`, the list of where VisionClaw never learns.

You can also read what was learned in the skills window (NVDA+Alt+I), in the view called Learned by VisionClaw itself, and in the window How VisionClaw answers, with the button Instructions VisionClaw learned by itself. In that window, Forget this line forgets the chosen instruction.

### Undoing what it learned

| What you want | What to say |
|---|---|
| Take away the newest thing, exactly that | "undo that" |
| Forget what it learned about a word | "forget what you learned about" and the word |
| Forget everything it learned by itself | "forget everything you learned by yourself" |
| Forget for good what it just said it noticed | "that is wrong" |
| Make a learned skill your own | "keep that skill" |
| Remove a learned skill | "delete that learned skill" |
| Take away what is double | "tidy what you have learned" |

VisionClaw asks before it forgets what is about a word, and always asks before it forgets everything. What you asked it to remember, and your own skills, chains and scratchpad lines, stay.

A learned thing whose requests went badly at least twice is set aside, not deleted. An instruction moves under Set aside in `prompts.md`, a skill or chain is turned off, and a noticed memory moves to the folder `aside`. A learned skill or chain is also set aside where the same thing went wrong twice in a row with it. VisionClaw tells you once, with a later answer, what it set aside and why. Where more than 12 instructions, 40 skills or 40 chains are kept, tidying also takes away the least trusted ones, and says so.

### Forbidding learning

| What you want | What to say |
|---|---|
| Never learn in the program in front | "never learn in this program" |
| Never learn in a named program | "never learn in notepad" |
| Never keep anything about a subject | "never remember anything about" and the subject |
| Allow learning again where you forbade it | "you may learn here again" |
| Hear where it never learns | "where do you never learn" |

The list is the file `never.md` in the folder `learned`. You can change it by hand.

## Memories

A memory is a short Markdown file with your own words in it. VisionClaw keeps one file for each memory in the folder `memories` of its data folder, with an index in `MEMORY.md`, and uses your memories with later requests.

### Asking VisionClaw to remember

Say "remember that I use a braille display with 40 cells". VisionClaw tells you what it kept and how to undo it. A new memory about the same thing replaces the old one.

VisionClaw also keeps something lasting that you say about how you work the computer, when nothing else kept it, and then says so. How much help you want is a memory too: "from now on, give me only a hint". So is how fast you like answers: "the 9B is too slow for me", "I like quick answers", "accuracy matters most to me". The model that VisionClaw picks or suggests follows it.

VisionClaw finds memories by what they mean. A memory about the system tray is found when you ask about the notification area.

| Setting | Choices | What it does |
|---|---|---|
| Remember things | When I ask, and when I say something lasting about myself or how I like things | VisionClaw keeps what you ask for and what you say that lasts. This is the choice at first. |
| | Only when I ask it to remember | VisionClaw keeps only what you ask for. |
| | Never | VisionClaw keeps nothing, and says so when you ask it to remember. |

### Hearing and forgetting memories

| What you want | What to say |
|---|---|
| Hear what VisionClaw remembers | "what do you remember" |
| Forget the last thing, or what you name | "forget that" |
| Forget everything | "forget all" |

VisionClaw asks before it forgets, and always asks before it forgets everything.

### The memories window

Press the button What VisionClaw remembers, to forget some or all in VisionClaw's settings. The window lists the memories with a check box for each, and shows the whole of the selected one. Press Forget checked memories, or Forget all and start over. VisionClaw asks before it deletes. Two more buttons open the selected memory to change it, and open the folder.

## Your library

The library is a folder of your own documents. VisionClaw answers questions from them too, after NVDA, the program, its window and Windows. A document whose name names a program counts for that program.

Put your documents into the folder `library` of VisionClaw's data folder. Folders inside it are read too. Say "what is in my library" to hear what is there, and which documents could not be read and why. To open the folder, press the button Open your library of documents in VisionClaw's settings.

VisionClaw reads these kinds of document in the library:

| Kind | Endings |
|---|---|
| Text and Markdown | .txt, .text, .log, .md, .markdown |
| Tables of values | .csv, .tsv |
| Code and settings files | .py, .js, .json, .xml, .ini, .ps1 and other files of code |
| Web pages saved as files | .html, .htm, .xhtml |
| Word | .docx, .docm, .dotx, .dotm |
| Excel | .xlsx, .xlsm, .xltx, .xltm |
| PowerPoint | .pptx, .pptm, .ppsx, .ppsm, .potx, .potm |
| LibreOffice | .odt, .ott, .ods, .ots, .odp, .otp |
| PDF | .pdf |

A document is read from its own contents: headings, lists, tables, footnotes, comments, speaker notes, the alternative text of pictures, the data of charts and equations. Each part keeps its place, such as a page, a slide, or a sheet and its cells, so that an answer can say where it found something. Nothing in a document is run.

What VisionClaw cannot read in the library, and what to do instead:

- A file in an old format (.doc, .xls, .ppt, .rtf). Open it and save it in the new format (.docx, .xlsx, .pptx).
- A file locked with a password. Save a copy without the password and put that in the library.
- A scanned page of a PDF, which is only a picture. VisionClaw says which pages are pictures; reading their text is not built yet.
- A file larger than 64 MB, or a text file larger than 8 MB.

## Object names

Many programs, games and web pages have buttons, pictures and other controls without a name, or with a name that says nothing. NVDA then says only "button" or "graphic", a file name such as icon_close.svg, or the sign of an icon font. VisionClaw can name such an object with the local model that sees.

### Turning object names on and off

Press NVDA+Alt+B. VisionClaw says "Object names on". From then on VisionClaw names every object that is truly unlabelled, the moment you reach it, and saves the name. Press NVDA+Alt+B again and VisionClaw says "Object names off". The check box that begins "Object names: name every object without a name or with a vague one, wherever you move" in the settings does the same. VisionClaw writes no add-on and asks no question for these names.

VisionClaw names an object however you reach it: with Tab, Shift+Tab and the arrow keys, in browse mode with the quick navigation keys, with object navigation, with the review cursor and with the mouse. On a web page it also names the controls a little further down in the background, so that their names are ready.

The first time you turn object names on, VisionClaw says once that a small model, 7B or smaller, suits them, because it names an object quickly. You choose the model in the models window, NVDA+Alt+M. VisionClaw changes nothing for you.

### What counts as unlabelled

VisionClaw names only what is truly unlabelled. Whatever Windows, the browser or the program gives NVDA is a label, however short or odd, and VisionClaw leaves it: a page number, X, a sign such as + or an emoji, a file name in a list of files, a name from the program's code such as btnClose. A description or tooltip, the hint in an empty field and the words inside a button are labels too. Where NVDA does not say such a label, VisionClaw says it as it is, without the model.

An object is truly unlabelled when it has no name at all; only the signs of an icon font; only the word for its kind, such as "button" on a button; a word the program gives by mistake, such as "undefined"; or, for a picture, only a file name, a web address or a word that says it is a picture.

VisionClaw does not name an empty table cell, an empty list, a pane that holds other objects, or a picture inside a button or link. Text and headings are never named.

### How a name is said

A name the model is not sure of is said with "probably" before it, as in "probably Settings button". A name is sure when the text written on the object, read with Windows OCR, or what the program's own code calls it, agrees with the model. Your own names, and names that a person shared, are said as they are.

While a name for the object you are on is on its way, you hear a short, soft, high beep. On a slower computer it tells you to wait a moment. The beep goes with the setting "Play a soft tick while waiting for a description": when that is off, this beep is off too.

### Asking the model for a name

Press NVDA+Shift+Alt+B. VisionClaw asks the model for a name for the object where you are, in browse mode the control or picture at the cursor. It works where object names left an object alone because it has a label you do not understand, such as X, where the model could not name it before, and while object names are off. You hear the beep, then the name, with "probably" where the model is not sure, or that the model could not tell. The name is saved and said there from then on, over the program's own label, while object names are on.

### Giving an object your own name

Press NVDA+Alt+N. In browse mode this names the control or picture at the cursor. Elsewhere it names the object at the review position, or the current item of the overlay. A box asks for the name; leave it empty to take your name away. You can also say "call this button play". Your own name always wins, also over the program's own label.

### The window of saved names

Press NVDA+Alt+N twice, or press the button "Saved object names: change, forget or share them" in VisionClaw's settings. The window lists the programs and websites that have saved names, and the names of the one you choose, with who gave each name and how sure it is.

| Button | What it does |
|---|---|
| Change the selected name | Gives the selected name a new text. |
| Forget checked names | Forgets the names you checked. VisionClaw asks first. |
| Forget all names of this place | Forgets every saved name of the chosen program or website. VisionClaw asks first. |
| Share names | Saves the names of the programs and websites you check to a file. |
| Add shared names | Adds names from a file another VisionClaw user shared. |

### Sharing names

Share names saves a file, suggested as "VisionClaw object names.json". Give it to another VisionClaw user, who adds it with Add shared names. The file is plain data. It names the programs and websites you checked, and nothing else about you. VisionClaw checks every line before it uses it. A shared name never replaces your own name, only a guess of the model.

### Where names are saved

VisionClaw saves names for each program and each website in the file `labels.json` in its data folder. NVDA says them from then on, in speech and braille. VisionClaw's tools and models see them too, and a name found in a program's code is added to VisionClaw's notes on that program or website.

### Limits of object names

- An object that is not on the screen, or any object while the screen curtain is on, has no picture and is not named.
- A page that NVDA reads through UI Automation, such as a Word document, does not get names in its text.
- The model can be wrong. This is why a name it is not sure of has "probably" before it.

## Problems and VisionClaw's own log

VisionClaw keeps a log of its own, so that you can find out why something went wrong. NVDA's own log is often switched off; this one does not depend on it. VisionClaw reads this log and corrects its own code only when you ask. It never does either by itself: not after an error, not when it starts, and never as a step a model planned.

### When the same error comes back

When something inside VisionClaw goes wrong in the same place a second time, one sentence after the answer says so, and gives the words to say if you want it looked at: "fix your own bug". You hear this once for each error, and at most once a day. VisionClaw does not read its log or change anything until you ask, and it asks you before any correction is used. It keeps only where the error happened, never what you asked or typed.

### Asking about errors

| What you want | What to say |
|---|---|
| The errors in the log | "what errors are in your log" or "check your log for errors" |
| What went wrong with the last request | "why did my last request fail" or "diagnose your last error" |
| Open the log file | "open your log" or "open the VisionClaw log" |

For the errors in the log, you hear each error once, newest first: what failed, when and how often, and where in VisionClaw's code. No model is used.

For what went wrong, you hear what the log says of the request. Then a model reads the error and the part of VisionClaw where it happened, and says in plain words what went wrong. VisionClaw says that this is the model's explanation and that it may be wrong.

### Correcting VisionClaw's own code

Say "fix that bug in your code". A model writes again the one function where the error happened. VisionClaw checks that it is written correctly, keeps the same name and arguments, changes few lines, and adds no import and nothing that reaches the internet, starts programs or deletes files. A model then reads it as a second check. The check prevents accidents. It is not a guarantee.

VisionClaw then always asks you, whatever your settings say, and tells you in plain words what the correction changes.

VisionClaw's own files are never changed. A correction is kept in the folder `ownfixes` in VisionClaw's data folder, with a report in Markdown that you can keep or give to VisionClaw's developer. It is used at once, and again whenever VisionClaw starts, for the version it was made for only. An update puts it aside. If the correction itself fails, it turns itself off and the function works as it was written.

Some functions cannot be corrected while VisionClaw runs: those it makes while it starts, as most of its tools, and the parts that install it, carry its data or correct its own code. VisionClaw tells you so and changes nothing.

### Undoing a correction

| What you want | What to say |
|---|---|
| Put the last correction back | "undo that" |
| Remove the corrections | "remove the corrections to your own code" |
| Hear every correction | "which fixes did you make to your own code" |

### When VisionClaw did something wrong

Right after VisionClaw does something you did not expect, you can say what went wrong in your own words. For example: it put the focus on Make screen black instead of the Logging level combo box, or it read the line above instead of the line you are on.

VisionClaw takes the request you made just before, finds the parts of its own code that request used, and keeps the few that fit your words best. A model chooses one and writes a correction. VisionClaw checks it, including that every name it uses exists in the running NVDA. A model reads it as a second check. VisionClaw always asks you before the correction is used, and tells you which part it chose and what the correction changes. VisionClaw's own files stay as they are.

A correction may not fix the problem. Ask for the same thing again, and say "undo that" if it is worse or no better.

To hear what happened without a correction, ask why, as in "why did the focus go to the wrong control". VisionClaw tells you what that request did and which parts of its code fit your words. Then say "fix that bug" to have one corrected.

When VisionClaw cannot correct something, it says why and names the part of its code that would need the correction. It writes a report in the folder `ownfixes` that you can give to VisionClaw's developer.

Only the last few requests are kept for this, in memory while NVDA runs. A complaint more than 30 minutes after a request is not acted on.

### The log file

The log is the file `visionclaw.log` in the folder `logs` of VisionClaw's data folder (`%APPDATA%\nvda\addons\visionClaw\data\logs`). To open it, say "open the VisionClaw log", or use the button "Open VisionClaw's log" in VisionClaw's settings.

The setting "VisionClaw's own log, for finding out why something went wrong (debug log)" has three choices:

| Choice | What it does |
|---|---|
| Detailed | Records every request, every step, every question put to a model with its answer, every tool with what it was given and what it found, every question you were asked and what you chose, how the engine started, and every error with the place in the code where it happened. This is the default. |
| Brief | Records requests, steps, results and errors. It leaves out the whole questions and answers. |
| Off | Writes nothing. |

At 2 MB the log is put aside and a new one begun. Three old ones are kept.

The log stays on your computer. VisionClaw sends it nowhere. It holds what you asked and what was read from your screen, so look through it before you give it to someone. Text that looks like a password, key or token is written as [hidden], and the log says that something was hidden.

A fault inside VisionClaw ends only the step where it happened. The step says so, the rest of your request is still done, and where it happened is in the log.

## Privacy

VisionClaw does not collect any information.

### What stays on your computer

- Screens, photos, requests and generated code never leave your computer.
- When you ask by voice, what you say is recorded into memory, turned into text on your computer and thrown away. No recording is written to the disk, and nothing of it is sent anywhere.
- VisionClaw's own log, the audit of NVDA and the notes on programs are files on your computer. VisionClaw sends them nowhere.
- A game controller is read on your computer. Nothing about it is sent anywhere.

### What goes online

VisionClaw's own code connects to the internet only for the things in this list. None of them happens by itself, except the two looks that you can turn on in the settings. Nothing is sent but the request.

- Models: VisionClaw downloads the models you choose from Hugging Face, and the speech model after a question.
- The model for search by meaning in the chat, 610 MB, from the Qwen team's page on Hugging Face, when you type "get search by meaning" and say yes. See Search by meaning.
- Newer models: when you press "Look for newer models" and say yes, VisionClaw reads the list of models from its own page on GitHub, and Hugging Face's own lists of models to find new Qwen models.
- Developer guides: when you ask for the latest developer guides and say yes, VisionClaw downloads the two guides from NV Access and GitHub.
- Learning about a program: when you ask VisionClaw to learn about a program and say yes, it reads about that program on Wikipedia, Wikidata and the program's own website. It sends the program's name and nothing about you.
- Training material: VisionClaw names the sites and the number of requests, asks, and then downloads pages from the NVDA wiki, the American Foundation for the Blind and Hadley.
- Newer versions: VisionClaw reads the list of its own versions from GitHub, and llama.cpp's list of releases, when you ask it to look. A new version, a new engine or FFmpeg is downloaded only after a question. If you turn it on in the settings, VisionClaw looks by itself when NVDA starts, at most once a day.
- Tools: when you ask for a command-line tool, or a command needs one, VisionClaw asks winget, Windows' own package manager, about it. winget looks in Microsoft's list, and downloads the tool from its maker after you say yes. Some tools go online themselves when they are used, such as yt-dlp and rclone.

When you ask VisionClaw to open or search the web, it hands the address to your own browser, which goes online as usual. A web search sends your search words to the search engine you chose.

## Building, testing and contributing

This chapter is for people who want to build VisionClaw from its source, run its tests or change it. The source is at [github.com/joshknnd1982/visionclaw](https://github.com/joshknnd1982/visionclaw).

### What you need

- Windows and Git.
- Python 3.10 or later, with Pillow, to run the tests. The add-on's own code must also run on Python 3.11, the version in NVDA 2024.1 and later.
- The wxPython package, if you want the tests of VisionClaw's windows to run. Without it, those tests are skipped.
- The engine files in the folder `addon/engine`. They are not in the repository. See Putting the engine into the repository.
- To build the native helpers: Visual Studio Build Tools 2022 with the C++ build tools and a Windows SDK. Nothing installs them for you.

### Putting the engine into the repository

The engine is llama.cpp's server, built with Vulkan, and its DLLs. Any llama.cpp server build new enough for Qwen3.5 that supports `--list-devices`, `--device` and `response_format` JSON schemas will work. You can get it in either of two ways.

To take llama.cpp's newest build from its own releases, run this command in the repository folder:

```
python tools/update_engine.py --fetch
```

The tool checks the size and SHA-256 of the download against GitHub's, keeps every DLL, keeps the server as `vcengine.exe`, and asks the new engine its version and options before it puts the files into `addon/engine`.

To use the engine of VisionMate 5.0.1 instead:

1. Download `VisionMate.nvda-addon` from the [VisionMate releases](https://github.com/athee06/VisionMate/releases) and open it as a ZIP archive. You can also use the `engine` folder of an installed VisionMate, `%APPDATA%\nvda\addons\visionMate\engine`.
2. Copy every `.dll` from its `engine` folder into `addon/engine/`.
3. Copy `vmengine.exe` into `addon/engine/` under the name `vcengine.exe`.

The engine's licence files are already in `addon/engine/`. Either way, `addon/engine/engine.json` must say which build is there. Run `python tools/update_engine.py --describe` to write it for the files that are in `addon/engine`, and `python tools/update_engine.py --check` to see whether it fits them. `python build.py` refuses an `engine.json` that does not fit the files.

### Building the native helpers

```
python tools/build_native.py
```

This compiles the five small C++ programs in the folder `native` from a clean copy. It reads what each program imports, holds that against what a helper may import, and writes the programs to `addon/native` with their SHA-256 in `MANIFEST.json`. A copy of the manifest is kept in `native/MANIFEST.json`, which is in git. The programs are not. Building runs none of the helpers. `python build.py` refuses a program in `addon/native` that the manifest does not name.

`python tools/build_native.py --check` builds nothing and says whether `addon/native` is what the manifest names. `--selftest` also runs each program's own check, which looks at no window.

### Building the add-on

Before the first build, put the engine into `addon/engine` and build the native helpers, as described above. Then run these in the repository folder, in this order.

1. Change `version` and `changelog` in `addon/manifest.ini` if you distribute a changed package. Each point of the changelog says how to use what is new. Never replace a released version's file with different bytes.
2. Run `python tools/write_help.py`. It writes the part on what is new, from the changelog, into `README.md` and `addon/doc/en/readme.html`. `python build.py` refuses to build while that part is out of date.
3. Run `python tools/write_help_html.py`. It writes the add-on's help page, `addon/doc/en/readme.html`, from `README.md`.
4. Before a release, run `python tools/update_shipped_guides.py`. It goes online and brings up to date the guides that come with every build. `python build.py` refuses to build when the folder holds anything other than the guides that may be passed on.
5. Run `python build.py`.

The build writes `dist/VisionClaw-<version>.nvda-addon` and a copy named `dist/VisionClaw.nvda-addon`. The models are not in the package. Users choose and download them in the models window. The download address, size and SHA-256 of each model are in `claw/catalog.py`. After you change the list of models there, run `python tools/write_models_list.py`, which writes `models.json`.

### Running the tests

```
python tests/run_all.py
```

This compiles every file of the add-on and runs every test that needs no model and no NVDA. It prints one line for each test and ends with "All tests passed." when nothing failed. Run it before every commit.

```
python tests/live_orchestrator.py
```

This test also needs the engine and a model on the computer, either models downloaded by VisionClaw or VisionMate's vision data. The other scripts in `tests` whose names begin with `live_` need a model too. Each one says at its top what it does.

`tests/test_help.py` checks that this guide names every key of VisionClaw, every label of the settings panel and every kind of request. Run it after you change the guide.

Before a full release, test the build inside NVDA with the checklist in [docs/TESTPLAN.md](https://github.com/joshknnd1982/visionclaw/blob/main/docs/TESTPLAN.md).

### Writing this guide

The file `README.md` is the source of this guide. The add-on's help page, `addon/doc/en/readme.html`, is written from it with `python tools/write_help_html.py`. Run `python tools/write_help_html.py --check` to see whether the page is what `README.md` gives. The part on what is new lies between two markers in both files. Do not change it by hand: `python tools/write_help.py` writes it from the changelog, and `python tools/write_help.py --check` says whether it is up to date.

### More about the project

- [CLAUDE.md](https://github.com/joshknnd1982/visionclaw/blob/main/CLAUDE.md) holds the project's rules and its plan in phases and sessions.
- [docs/STATUS.md](https://github.com/joshknnd1982/visionclaw/blob/main/docs/STATUS.md) says what is done and tested.
- [docs/TESTPLAN.md](https://github.com/joshknnd1982/visionclaw/blob/main/docs/TESTPLAN.md) is the checklist for testing inside NVDA.
- [BUILD.md](https://github.com/joshknnd1982/visionclaw/blob/main/BUILD.md) has the build instructions in short form.

### Reporting a problem

Report a problem, or suggest a change, on the [issues page](https://github.com/joshknnd1982/visionclaw/issues). Say which version of VisionClaw and NVDA you use and what you asked. VisionClaw's own log can help. It holds what you asked and text read from your screen, so read it before you give it to someone.

## Licence and credits

VisionClaw's code is licensed under the GNU General Public License, version 2 or later. See the file `LICENSE`. Files that came from VisionMate keep Athiban Vijay's copyright line. The engine and the models keep their own licences: llama.cpp is under the MIT licence, and the Qwen models are under Apache 2.0.

- [VisionMate](https://github.com/athee06/VisionMate) by Athiban Vijay: the describing, overlay, OCR and chat-photo features. GPL v2 or later.
- [SmallClaw](https://github.com/XposeMarket/SmallClaw) by XposeMarket: the agent design. MIT.
- [llama.cpp](https://github.com/ggml-org/llama.cpp): the engine. MIT.
- The NVDA Developer Guide by NV Access and contributors comes with VisionClaw as Markdown text. GNU General Public License, version 2 or later.
- Qwen models by the Qwen team, Alibaba Cloud: Apache 2.0. GGUF conversions of Qwen3.5 by Unsloth.
- [NVDA](https://github.com/nvaccess/nvda) by NV Access and contributors, GPL v2 or later: VisionClaw's notes on how NVDA is built inside were written from its source, and the tests use the descriptions of its commands (`tests/nvda_commands.json`).
