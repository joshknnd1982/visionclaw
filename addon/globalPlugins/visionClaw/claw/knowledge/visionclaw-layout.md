<!-- Written on 2026-11-23 from VisionClaw's own code: claw/windowlearn.py (what the words ask, the things and parts of a
window, the relations, every sentence, the lenses, the file), windowlearntools.py (the deep look through NVDA's objects,
the quick look from the picture, the small questions to the model that sees) and claw/lenses.md. The keys named here are
NVDA's own and Windows' own, as claw/knowledge/windows-keyboard.md and NVDA's user guide have them. When the code changes,
read it again and bring these up to date; do not write them from memory. Each section is short on purpose: one section
is one answer, and it is given to the user word for word by the smallest models.
Nothing may stand between this comment and the first heading but the title, or it becomes a section. -->
# VisionClaw and how a window is laid out, learned quick or deep

## How to learn how a window is laid out, and what VisionClaw says
In the window, say: how is this window laid out. VisionClaw says what the window is, its parts from the top down, what
is in each, the shortcuts it shows, and where you are in it. The answer is short. Say: tell me more, for every part with
everything in it.

## What a quick look is, and how to ask for one
A quick look uses the window's picture alone: the text read in it and what the model that sees names there. NVDA is not
asked. It is fast, but a picture shows no shortcuts and not what holds what. Say: do a quick learn of this window.

## What a deep look is, and how to ask for one
A deep look asks NVDA about every control, one by one: its kind, name, shortcut, what it is inside of, what labels it and
its place among the others. The picture is used for what NVDA does not tell. Say: deep learn this window. It can be
stopped with NVDA+Alt+X.

## Which look VisionClaw takes when you name none, the setting How VisionClaw learns a window
In VisionClaw's settings, How VisionClaw learns a window has three choices: a deep look, a quick look, or Ask me each
time. Deep is chosen at first. Where NVDA knows almost nothing of a window, as in many games, VisionClaw looks at its
picture instead and says so.

## How to hear only the keyboard shortcuts of a window, a sheet of its keys
Say: list the shortcuts of this window, or after a layout was told: only the keys. VisionClaw names every shortcut the
window shows, part by part, how its kinds of control are worked, and NVDA's keys that read the title and the focus. A
quick look cannot give shortcuts.

## How to find where a button or another thing is in a window, and what is next to it
Say: where is the Save button, or: what is next to the search box. VisionClaw says which part it is in, what comes
before and after it, what is beside it, its shortcut, and how to reach it. Nothing is clicked.

## How to hear what is in one menu of the menu bar, read me the File menu
Say: what's in the File menu, or: read me the Edit menu. VisionClaw opens that menu, reads each item with its shortcut
and whether it opens a submenu, is checked or is unavailable, then presses Escape until the focus is out of the menu,
and says whether it closed. Nothing is chosen and nothing of it is kept.

## How to take a tour of a window part by part
Say: give me a tour of this window. VisionClaw tells one part at a time. Say next for the part after it, go back for
the one before, or stop the tour. During a tour, say: go to the status bar, to hear that part.

## How to hear how the parts of a window relate, what holds what
Say: how are the controls in this window related. VisionClaw says which part holds which things, which text labels
which field, and what one control controls, each only where NVDA says so. It never guesses the order Tab takes.

## How to hear what changed in a window since VisionClaw learned it
Say: what changed in this window since last time. VisionClaw learns the window again the same way and says what is new,
what is gone, and how much is as before.

## Where VisionClaw keeps what it learned of a window's layout, and how to forget it
Each program has one Markdown file in the folder layouts of VisionClaw's data. You may change or delete any line. It
holds how a window is built, never what a field held. Say: forget the layout of this window, or of this program.
VisionClaw asks first.

## Why a quick look never replaces a deep look in the file
A deep look knows more than a picture shows. So a window learned deep stays as it is when a quick look is taken later;
VisionClaw says so. Say: deep learn this window again, to learn it anew.

## What VisionClaw does not keep or use in a private place
In a password field or password manager, a banking, health or sign-in page, private browsing, a remote session, or with
the screen curtain on, VisionClaw tells you what it finds and keeps nothing of it. With the screen curtain on it takes
no picture.

## How a web page is learned, and browse mode and focus mode
A page is longer than what shows, so its parts are told in their order, not by where they are. NVDA reads it in browse
mode; on a field to type in, Enter switches to focus mode and Escape switches back. For landmarks and headings, say:
explore this page.

## How a chart or graph is told
VisionClaw asks the model that sees one small question at a time: the kind of chart, its title, its axes, its legend,
the highest and lowest value, and how the values go. A number plain code did not read too is said to be read by eye.
Exact numbers are better read in the table behind the chart.

## How VisionClaw adapts what it says to the kind of program, a lens
For a word processor, a spreadsheet, a music or audio program, braille software, a game and others, VisionClaw knows
which part matters first and what to point out. That is data in the file lenses.md; you can add your own in VisionClaw's
data folder. A lens holds no key of a program.
