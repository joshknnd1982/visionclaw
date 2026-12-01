# VisionClaw's notes on native helpers: its last resort for a window that tells NVDA little

Written on 2026-11-21 from VisionClaw's own code (claw/lastresort.py, claw/native.py, claw/nativebuild.py, nativetools.py and the C++ in the folder native). These notes are asked only when a question names a native helper, a C++ helper or VisionClaw's last resort.

## What a native helper is and what it is for

A native helper is a small separate program that looks deeper into one window than NVDA's own facts go: through UI Automation, through MSAA, and at the window's own child controls. It only looks. It presses nothing, changes nothing, writes no file and goes nowhere online, and it never reads what was typed into a field.

## Why a native helper is the last resort and what VisionClaw tries first

Simpler ways come first: NVDA's own commands and facts, a name or a hotkey, an inspection and a lasting fix, the keyboard and the overlay with NVDA+Alt+O, a look from outside through PowerShell, an add-on written for the program. A helper is used only when you ask for one in words, or after all of those were tried for the program and none helped.

## How to use a native helper on the window in front

Go to the window and say: use the native helper on this window. VisionClaw asks first, every time, and says what the helper looks at. Then it says what was found: how much UI Automation, MSAA and the window's own controls each know, and which of them a fix should read from. For every element one by one, add: with every element.

## Which native helpers come with VisionClaw

Five. One compares what each layer knows. One lists what UI Automation reports. One lists what MSAA reports. One lists the window's own child controls and says which the program draws itself. One asks which accessibility interfaces the window answers. To hear them with what each does, say: what native helpers do you have.

## Whether a native helper is safe and what it never does

A helper only reads names, kinds, states and places. It never asks for the text of a field, a document or a password. VisionClaw runs only the program it was built with, checked by its checksum before every run, and ends it after half a minute at the latest. It is never run on a window of NVDA itself, and every helper is a file of the add-on: nothing of NVDA is changed. These checks prevent accidents; they are not a sandbox.

## How to remove a native helper or turn it back on

Say: remove the uia tree helper, or: remove all your native helpers. VisionClaw asks first, deletes the program from its own folder and stops using it. Nothing else on the computer is changed. To use one again, say: turn the uia tree helper back on.

## How to have VisionClaw write a new native helper

Say: write a native helper that lists, and then what you need, for example the buttons without a name. VisionClaw asks three times: before its largest model writes a few lines, before the program is built, and before it is run. It needs Microsoft's C++ build tools and the model for hard cases on the computer, and installs neither.

## Which model writes a native helper and what if it is not here

Only the model for hard cases, Qwen3 14B, writes the lines of a native helper; a smaller model is never tried for C++. Where it is not on the computer, VisionClaw says so and builds nothing. It can be downloaded in the models window, NVDA+Alt+M, in the list Model for hard cases; nothing is downloaded until you choose it there.

## What a helper that presses something or goes inside a program is and why none exists yet

Helpers that press something, or that run inside the program they look at, are planned and not built. They would be off until you turn them on, and asked about every time with their risks said: a helper inside another program can crash it. No native code is ever put inside NVDA itself, and NVDA is never changed: every helper is a file of the VisionClaw add-on.
