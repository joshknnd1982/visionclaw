<!-- Written on 2026-11-21 from VisionClaw's own abilities (claw/abilities/), each of which names where its value
was read that day: Microsoft Learn, "Reference for Windows 11 and Windows 10 settings" (Personalization, colors)
and "Reference for Windows 11 settings" (Personalization, Taskbar, Alignment) under
learn.microsoft.com/windows/apps/develop/settings/, the pages of SHELLSTATE and the SSF constants, and the values
on the computer VisionClaw is developed on, held against what Windows itself reported there. When an ability
changes, change its section here; write nothing from memory. Each section is short on purpose: one section is one
answer. Nothing may stand between this comment and the first heading but the title. -->
# The settings of Windows VisionClaw reads and changes

## How VisionClaw changes a setting of Windows, and how to undo it
Say what you want in plain words, as show file extensions. VisionClaw says which value it would set, asks you, sets
it, reads it back and says what it was and what it is now. Say undo that to put it back. To have the setting read
before and after, add: and read it back. Nobody needs to read a command.

## How do I show or hide file extensions in File Explorer
Say show file extensions, or hide file extensions. To hear how it is set, ask: are file extensions shown. With
extensions shown, NVDA reads a file's ending, such as .txt or .exe, with its name. An open File Explorer window may
show the change only after it is closed and opened again.

## How do I show hidden files in File Explorer
Say show hidden files. To hear how it is set, ask: are hidden files shown. VisionClaw has no ability that hides them
again: say undo that straight afterwards, or change it in File Explorer's options, on the View page of Folder
Options.

## How do I turn dark mode or light mode on in Windows
Say turn on dark mode, or switch to light mode. To hear how it is set, ask: is dark mode on. It sets the mode for
programs and for Windows itself. Nothing changes for speech or braille; it matters to someone with some sight.
Some programs change only after they are started again.

## Where are the taskbar's buttons, left or centre
Ask: is my taskbar on the left or in the centre. VisionClaw reads it and does not change it. To change it, say open
taskbar settings and go to Taskbar behaviors. The keys are the same either way: Windows+T goes to the taskbar,
Control+Escape opens the Start menu.

## How do I swap the mouse buttons for a left hand, or set the pointer's speed
Say swap the mouse buttons, or put the mouse buttons back; set the mouse pointer speed to a number from 1 to 20. To
hear how they are set, ask: are my mouse buttons swapped. Windows uses the new value after you have signed out and
in again.

## How do I change how fast keys repeat when held down
Say set the keyboard repeat rate to a number from 0, the slowest, to 31; or set the keyboard repeat delay to a
number from 0, the shortest, to 3. To hear both, ask: how fast do keys repeat. Windows uses the new value after you
have signed out and in again.

## How do I change the time zone
Ask which time zones have a word in the name, as Pacific, to hear the names Windows knows. Then say set my time zone
to and the first name of the line you want. It is not recorded for undo that: set the zone you had before the same
way. Asking what time zone is this says the one in use.

## How do I change the regional format for dates and numbers
Say change the regional format to and a code of language and country, as en-GB or de-DE. It changes how dates,
times and numbers are written, and so how NVDA reads them; it does not change the language of Windows or of NVDA.
Programs use it once they are started again.

## Which power plans are there, and which is in use
Ask: list the power plans. Windows names each plan and marks the one in use with a star. VisionClaw reads them and
does not switch the plan. To change it, say open power settings.

## What VisionClaw does not change in Windows
It changes single values of your own preferences only, each after a question. It does not change security
settings, anything that needs administrator rights, what starts by itself, sound devices, or a program's own
settings file. The computer's volume and NVDA's settings are changed by asking in plain words, without PowerShell.
