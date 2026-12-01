<!-- Written on 2026-11-24 from VisionClaw's own code: claw/skillchain.py (what a chain is, the words that start one, the
overview and its question, the limits), chaintools.py (the words that list, say, make, turn off and delete a chain) and
claw/orchestrator.py (a chain run, stopped and carried on). The keys named here are NVDA's own and VisionClaw's own, as
the help says them. When the code changes, read it again and bring these up to date; do not write them from memory.
Each section is short on purpose: one section is one answer, and it is given to the user word for word by the smallest
models. Nothing may stand between this comment and the first heading but the title, or it becomes a section. -->
# VisionClaw and chains of steps

## What a chain of steps is
A chain is several small steps done in order for one request, each one job VisionClaw already has, up to ten steps.
What one step finds is handed to the next by plain code. A chain holds no code: it only says which jobs are done in
which order. Every step that changes something still asks you for itself.

## How to hear which chains there are, and what one does
Say: what chains do you have. VisionClaw lists them, with the words that start each. Say: what does the chain find and
read do, to hear it step by step, with what each step hands on and how it is checked.

## How to run a chain by its name
Say: run the chain, then its name, then what it is for, as: run the chain find and read for the word roof in my
documents. Most chains also start by themselves when your request has their words.

## How to make a chain of your own in words
Say: make a chain that checks the recycle bin, then reads the system tray, then opens notepad. Or give it a name: make a
chain called morning check that, and the steps. VisionClaw reads out the steps and asks before it is saved. Nothing is
run when a chain is made.

## How to turn a chain off or on, or delete one
Say: turn off the chain tidy a folder, turn on the chain tidy a folder, or delete the chain morning check. A chain that
comes with VisionClaw can be turned off but not deleted. In the skills window, NVDA+Alt+I, the Show list has Chains of
steps.

## What is asked before a chain runs, and the setting for it
A chain of up to three steps is only told. One of four steps or more is asked about first: Go ahead, Change it, or No.
The setting Before a request of several steps, say the steps and ask, in VisionClaw's settings, can also ask for a
shorter one that changes something, or never ask. Every step that changes something still asks for itself.

## How to follow, stop and carry on a chain
While a chain runs, each step is said as Step 2 of 5. NVDA+Alt+P says which step it is on. NVDA+Alt+X stops it, and
then carry on goes on from the step that was not done. A chain stops by itself after 15 minutes of work and says what
was not done.
