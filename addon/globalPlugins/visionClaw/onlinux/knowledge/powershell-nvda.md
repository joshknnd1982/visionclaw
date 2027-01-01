<!-- The counterpart of claw/knowledge/powershell-nvda.md on Linux (claw/host.note). Written on 2026-12-31 from Linda's own
source (source/linuxPlatform/xdg.py, source/argsParsing.py, source/logHandler.py, source/globalCommands.py, readme.md and
docs/installation.md), from its user guide where it is NVDA's, and from VisionClaw's own code. When it is brought up to date,
read the sources again; write nothing from memory. Each section is short on purpose: one section is one answer. Nothing may
stand between this comment and the first heading but the title. -->
# Linda's own folders and files

## Where Linda keeps its settings and add-ons on the disk: the configuration folder
In the folder linda inside the folder .config of your home folder, written ~/.config/linda. Each user of the computer has
their own.

## How to open Linda's configuration folder with the keyboard
Its path begins with a hidden folder, so type it: in Sona Files, the file manager, Control+L takes a typed path. Type the path of
your home folder, then /.config/linda, and press Enter. Control+Shift+Alt+H opens your home folder in Sona.

## What nvda.ini is, and which sections Linda's settings file has
The file nvda.ini in the configuration folder is Linda's settings file; it has the name it has in NVDA. It is plain text in
sections, each named between square brackets: general, speech, braille, keyboard, mouse, audio, vision, virtualBuffers,
documentFormatting and more. Add-ons add sections of their own, as VisionClaw does.

## Where Linda keeps its add-ons, and what an add-on's folder holds
The folder addons in the configuration folder holds one folder for each installed add-on. In it is the file manifest.ini,
which says the add-on's name and version, and folders such as appModules or globalPlugins with its code, doc with its help,
and locale with its translations. VisionClaw's own is a link to its package, when it was installed with Sona Manager or Nix.

## Where Linda keeps configuration profiles
The folder profiles in the configuration folder holds one file ending in .ini for each configuration profile. A profile holds
only the settings that were changed while it was being edited. Linda+Control+P opens the Configuration Profiles dialog, where
profiles are made, renamed and deleted.

## How Linda saves its settings, and how to go back to the saved ones
Linda saves its settings when it exits, unless that was turned off in its General settings. Linda+Control+C saves them at
once. Linda+Control+R pressed once goes back to the settings as last saved; pressed three times it goes back to the factory
defaults.

## Where Linda writes its log file
Linda writes its log to the file nvda.log in the folder .local/state/linda of your home folder. Each time Linda starts, the log
of the run before becomes nvda-old.log there. Linda+F1 opens the log viewer. To have it read for you, ask VisionClaw: check
Linda's log. VisionClaw reads it with a reader of its own that leaves out what was typed and spoken.

## How Linda is started with options: without add-ons, or with another configuration folder
Linda takes options after its name, typed in a terminal: linda -q makes the running Linda exit; linda --disable-addons starts
it with every add-on suspended, to find out whether an add-on causes a problem; linda -c and a folder starts it with the
settings in that folder. In Sona, Control+Alt+N starts Linda again in the usual way.

## Whether removing Linda removes its settings and add-ons
No. The settings and the add-ons stay in the folder .config/linda of your home folder until that folder is deleted by hand.

## What VisionClaw does and does not do in Linda's folders
VisionClaw may look in Linda's folders: list add-on folders, read an add-on's manifest, list the sections of nvda.ini. It never
writes there for such a question, never installs, removes or turns an add-on on or off, and never restarts Linda. Linda's
settings are changed by asking in words, and Linda's own facts are read from inside Linda.
