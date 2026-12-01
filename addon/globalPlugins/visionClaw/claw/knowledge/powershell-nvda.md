<!-- Written on 2026-11-21 from NVDA's own user guide on this computer (NVDA 2026.3.1,
C:\Program Files\NVDA\documentation\en\userGuide.html: "Location of Configuration files", "Configuration Profiles",
"Saving and Reloading the configuration", "Command Line Options", the log viewer, secure mode and the uninstaller),
and from the names of the files and folders in %APPDATA%\nvda on the computer these notes were written on, read that
day: names only, no file was opened but nvda.ini, and of that only its section names. What VisionClaw itself does is
from its own code (claw/psrules.py, claw/nvdalog.py). When it is brought up to date, read the user guide of the
installed NVDA again; write nothing from memory. Each section is short on purpose: one section is one answer.
Nothing may stand between this comment and the first heading but the title. -->
# NVDA's own folders and files, as Windows and PowerShell find them

## Where NVDA keeps its settings and add-ons on the disk: the configuration folder
An installed NVDA keeps its settings and add-ons in a folder of its own in your Windows user profile: nvda, under
your account's roaming application data, written %APPDATA%\nvda. A portable NVDA keeps them in the folder
userConfig inside its own folder. Each user of the computer has their own.

## How to open NVDA's configuration folder with the keyboard
For an installed NVDA: press the Windows key, go to Programs, then NVDA, then Explore user configuration
directory, and press Enter. A key of your own for this can be added in NVDA's Input Gestures dialog. A folder
window opens; the arrow keys move through it and Enter opens what is selected.

## What nvda.ini is, and which sections NVDA's settings file has
The file nvda.ini in the configuration folder is NVDA's settings file. It is plain text in sections, each named
between square brackets: general, speech, braille, keyboard, mouse, audio, vision, virtualBuffers,
documentFormatting and more. Add-ons add sections of their own, as VisionClaw does.

## Where NVDA keeps its add-ons, and what an add-on's folder holds
The folder addons in the configuration folder holds one folder for each installed add-on. In it is the file
manifest.ini, which says the add-on's name and version, and folders such as appModules or globalPlugins with its
code, doc with its help, and locale with its translations.

## Where NVDA keeps configuration profiles
The folder profiles in the configuration folder holds one file ending in .ini for each configuration profile. A
profile holds only the settings that were changed while it was being edited. NVDA+Control+P opens the
Configuration Profiles dialog, where profiles are made, renamed and deleted.

## Where NVDA's settings for the sign-in screen are kept
The settings NVDA uses on the sign-in screen and on User Account Control screens are in the folder systemConfig
in the folder NVDA is installed in. NVDA's user guide says not to touch it: set NVDA up while signed in, save, and
press the button for using the saved settings on secure screens in NVDA's General settings.

## How NVDA saves its settings, and how to go back to the saved ones
NVDA saves its settings when it exits, unless that was turned off in its General settings. NVDA+Control+C saves
them at once. NVDA+Control+R pressed once goes back to the settings as last saved; pressed three times it goes
back to NVDA's factory defaults.

## Where NVDA writes its log file
NVDA writes its log to the file nvda.log in Windows' temporary folder, %temp%. Each time NVDA starts, the log of
the run before becomes nvda-old.log there. NVDA+F1 opens the log viewer. To have it read for you, ask VisionClaw:
check NVDA's log. VisionClaw reads it with a reader of its own that leaves out what was typed and spoken.

## How NVDA is started with options: without add-ons, or with another configuration folder
NVDA takes options after its name, typed in the Run dialog, which Windows+R opens: nvda -q makes the running NVDA
exit; --disable-addons starts NVDA with every add-on suspended, to find out whether an add-on causes a problem;
-c and a folder starts it with the settings in that folder.

## Whether uninstalling NVDA removes its settings and add-ons
No. NVDA's user guide says that the files in %APPDATA%\nvda, the settings and the add-ons, are not removed by
NVDA's uninstaller. They stay for the next install, or until the folder is deleted by hand.

## What VisionClaw does and does not do in NVDA's folders with a script
A script that VisionClaw runs may look in NVDA's folders: list add-on folders, read an add-on's manifest, list the
sections of nvda.ini. It never writes there, never installs, removes or turns an add-on on or off, and never
restarts NVDA. NVDA's settings are changed by asking in words, and NVDA's own facts are read from inside NVDA.
