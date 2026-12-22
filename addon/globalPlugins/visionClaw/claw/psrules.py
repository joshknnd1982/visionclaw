# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what the checker of PowerShell scripts knows, as data (docs/skillschain.md, Part 02, section 3):
# the classes a script is sorted into and what is done with each, which command is of which class and how it is
# said in plain words, which programs, types and method calls are known, and which places on the computer are
# whose. claw/pscheck.py reads a script's facts against these tables; nothing here runs anything.
#
# The rule behind every table: what is not known is not run. A command, a program, a type or a method that is
# in no table is UNKNOWN, and a script with something unknown in it does not run. So a gap here makes VisionClaw
# refuse something harmless; it never lets through something that was not looked at. Add to a table when a
# harmless thing is refused, and to tests/test_pscheck.py with it.
#
# A verb alone never says what a command does (Microsoft Learn, Get-Verb: the groups "are not designed to
# restrict their use"): Format-Volume wipes a disk, and Out-File, Tee-Object and Export-Csv write files. So every
# command that changes something is named here, and only commands that came with Windows and begin with one of a
# few reading verbs are taken to only look without being named.
# No NVDA dependencies.

# --- The classes ---

READ = "READ"
FILES_NEW = "FILES_NEW"
FILES_CHANGE = "FILES_CHANGE"
FILES_DELETE = "FILES_DELETE"
REGISTRY_READ = "REGISTRY_READ"
REGISTRY_WRITE = "REGISTRY_WRITE"
SETTINGS = "SETTINGS"
SECURITY = "SECURITY"
PROCESS_START = "PROCESS_START"
PROCESS_STOP = "PROCESS_STOP"
SERVICE = "SERVICE"
PERSISTENCE = "PERSISTENCE"
NETWORK = "NETWORK"
INSTALL = "INSTALL"
ADMIN = "ADMIN"
CLIPBOARD = "CLIPBOARD"
WINDOW_UI = "WINDOW_UI"
SECRETS = "SECRETS"
DYNAMIC = "DYNAMIC"
NVDA = "NVDA"
VISIONCLAW_OWN = "VISIONCLAW_OWN"
AUDIO_BRAILLE = "AUDIO_BRAILLE"
UNKNOWN = "UNKNOWN"

# From the least to the most serious; the last one a script has is its risk.
CLASSES = (
	READ, REGISTRY_READ, CLIPBOARD, FILES_NEW, PROCESS_START, FILES_CHANGE, REGISTRY_WRITE, SETTINGS, PROCESS_STOP,
	SERVICE, NVDA, VISIONCLAW_OWN, UNKNOWN, FILES_DELETE, WINDOW_UI, DYNAMIC, INSTALL, PERSISTENCE, NETWORK, ADMIN,
	SECRETS, SECURITY, AUDIO_BRAILLE)

# A script of these classes alone only looks.
LOOKING = frozenset((READ, REGISTRY_READ))
# These are never run as they are written, whatever a setting or a model says. The others are asked about.
# (NVDA and VISIONCLAW_OWN are refused only where something is written; reading there is looking.)
REFUSED = frozenset((
	FILES_DELETE, SECURITY, PERSISTENCE, NETWORK, INSTALL, ADMIN, WINDOW_UI, SECRETS, DYNAMIC, AUDIO_BRAILLE, UNKNOWN))

# Why a class is refused and what the user can do instead: a whole plain sentence each, said after what was found.
WHY = {
	FILES_DELETE: (
		"VisionClaw never deletes anything for good. Ask in words to delete it, and it is moved to the Recycle Bin "
		"after a question."),
	SECURITY: (
		"VisionClaw does not change security settings of Windows. You can change them yourself in Windows Security "
		"or in Settings."),
	PERSISTENCE: (
		"VisionClaw does not set up anything that runs by itself later, such as a scheduled task, a start-up entry "
		"or a change to PowerShell's profile."),
	NETWORK: "A script never goes online or reaches another computer: what VisionClaw runs stays on this computer.",
	INSTALL: "A script never installs or removes software.",
	ADMIN: (
		"A script never asks for administrator rights by itself. A step that needs them is not run by VisionClaw "
		"yet: it is yours to do. Windows+X opens the Quick Link menu, where the entry with Admin in its name opens "
		"PowerShell as administrator."),
	WINDOW_UI: (
		"It would open a window or wait for something to be typed, which nobody asked for and which stops a "
		"screen reader user."),
	SECRETS: "VisionClaw does not read stored passwords, keys or credentials.",
	DYNAMIC: (
		"It puts together what it runs while it runs, so plain code cannot say beforehand what it does, and what "
		"cannot be explained is not run."),
	NVDA: (
		"VisionClaw does not change NVDA's files, settings or process with a script. NVDA's settings are changed by "
		"asking in words."),
	VISIONCLAW_OWN: "VisionClaw does not change its own files with a script.",
	AUDIO_BRAILLE: (
		"It could leave you without speech and braille. The computer's volume is changed by asking in words, which "
		"keeps it loud enough to hear."),
	UNKNOWN: "What VisionClaw cannot explain in plain words, it does not run.",
	FILES_NEW: "A script makes files only in your own folders: Documents, Desktop, Downloads, Music, Pictures and Videos.",
	FILES_CHANGE: (
		"A script changes files only in your own folders: Documents, Desktop, Downloads, Music, Pictures and Videos."),
	REGISTRY_WRITE: (
		"A script changes single values under your own part of the registry, which can be put back, and nothing "
		"else there."),
	PROCESS_STOP: "VisionClaw does not end this program: Windows, NVDA or sound needs it.",
	SERVICE: "VisionClaw does not stop or change this service: sound needs it.",
}

# --- Commands (cmdlets and functions), by their real name in small letters ---
#
# Each entry: (kind, phrase, options). The phrase is said after "It"; {0} is the thing the command names, where
# it has one. Kinds:
#   look      only looks; options "paths": the parameters that name what it reads
#   pure      works on what the script itself holds; said only where a script does nothing else
#   write     writes the file a parameter names: "to" names the parameters; "append" where it adds to the end
#   make      New-Item, mkdir
#   copy, move, rename   a file to another place or name
#   regset    one value of the registry set, made or removed
#   start     starts a program or opens a file
#   stop      ends a program
#   service   starts, stops or changes a service
#   clip      the clipboard read ("read": True) or set
#   setting   a preference of Windows
#   location  changes the folder the script works in
#   sleep     waits
#   refuse    never run: options "class"
LOOK, PURE, WRITE, MAKE, COPY, MOVE, RENAME, REGSET = "look", "pure", "write", "make", "copy", "move", "rename", "regset"
START, STOP, SERVICE_KIND, CLIP, SETTING, LOCATION, SLEEP, REFUSE = (
	"start", "stop", "service", "clip", "setting", "location", "sleep", "refuse")

_PATHS = ("Path", "LiteralPath")


def _refuse(cls, phrase):
	return (REFUSE, phrase, {"class": cls})


COMMANDS = {
	# Reading files and folders.
	"get-childitem": (LOOK, "lists what is in {0}", {"paths": _PATHS, "default": "the folder it works in"}),
	"get-item": (LOOK, "looks at {0}", {"paths": _PATHS}),
	"get-content": (LOOK, "reads the file {0}", {"paths": _PATHS, "content": True}),
	"select-string": (LOOK, "looks for text in {0}", {"paths": _PATHS, "content": True, "default": "what it is given"}),
	"test-path": (LOOK, "checks whether {0} is there", {"paths": _PATHS}),
	"resolve-path": (LOOK, "works out the full name of {0}", {"paths": _PATHS}),
	"get-filehash": (LOOK, "works out the checksum of {0}", {"paths": _PATHS, "content": True}),
	"import-csv": (LOOK, "reads the table in the file {0}", {"paths": _PATHS, "content": True}),
	"import-clixml": (LOOK, "reads the file {0}", {"paths": _PATHS, "content": True}),
	"get-acl": (LOOK, "reads who may use {0}", {"paths": _PATHS}),
	"get-itemproperty": (LOOK, "reads the properties of {0}", {"paths": _PATHS}),
	"get-itempropertyvalue": (LOOK, "reads a value of {0}", {"paths": _PATHS}),
	"get-location": (LOOK, "says which folder it works in", {}),
	"get-psdrive": (LOOK, "lists the drives", {}),
	"get-volume": (LOOK, "lists the drives and how much room they have", {}),
	"get-disk": (LOOK, "lists the disks", {}),
	# Reading facts about the computer.
	"get-date": (LOOK, "reads the date and time", {}),
	"get-process": (LOOK, "lists the programs that are running", {}),
	"get-service": (LOOK, "lists the services", {}),
	"get-computerinfo": (LOOK, "reads facts about this computer", {}),
	"get-ciminstance": (LOOK, "asks Windows for facts about {0}", {"named": "ClassName"}),
	"get-wmiobject": (LOOK, "asks Windows for facts about {0}", {"named": "Class"}),
	"get-hotfix": (LOOK, "lists the updates that are installed", {}),
	"get-timezone": (LOOK, "reads the time zone", {}),
	"get-culture": (LOOK, "reads the language and regional format", {}),
	"get-uiculture": (LOOK, "reads the language of Windows", {}),
	"get-host": (LOOK, "reads which PowerShell this is", {}),
	"get-command": (LOOK, "looks up commands", {}),
	"get-help": (LOOK, "reads the help for a command", {}),
	"get-module": (LOOK, "lists PowerShell's modules", {}),
	"get-alias": (LOOK, "lists other names of commands", {}),
	"get-variable": (LOOK, "reads its own variables", {}),
	"get-verb": (LOOK, "lists the verbs commands begin with", {}),
	"get-member": (LOOK, "says what something has", {}),
	"get-random": (PURE, "picks a number at random", {}),
	"get-unique": (PURE, "leaves out repeats", {}),
	"get-eventlog": (LOOK, "reads Windows' event log", {}),
	"get-winevent": (LOOK, "reads Windows' event log", {}),
	"get-startapps": (LOOK, "lists the programs of the Start menu", {}),
	"get-appxpackage": (LOOK, "lists the apps that are installed", {}),
	"get-package": (LOOK, "lists the software that is installed", {}),
	"get-installedmodule": (LOOK, "lists the PowerShell modules that were installed", {}),
	"get-pnpdevice": (LOOK, "lists the devices", {}),
	"get-printer": (LOOK, "lists the printers", {}),
	"get-netadapter": (LOOK, "lists the network adapters", {}),
	"get-netipaddress": (LOOK, "reads this computer's network addresses", {}),
	"get-netipconfiguration": (LOOK, "reads this computer's network settings", {}),
	"get-scheduledtask": (LOOK, "lists the scheduled tasks", {}),
	"get-executionpolicy": (LOOK, "reads PowerShell's script policy", {}),
	"get-localuser": (LOOK, "lists the accounts on this computer", {}),
	"get-localgroup": (LOOK, "lists the groups on this computer", {}),
	"get-mpcomputerstatus": (LOOK, "reads the state of Windows security", {}),
	"get-history": (LOOK, "lists what was run in this session", {}),
	"get-job": (LOOK, "lists its own background jobs", {}),
	# Working on what the script itself holds.
	"where-object": (PURE, "keeps what fits", {}),
	"foreach-object": (PURE, "does something with each thing", {}),
	"select-object": (PURE, "picks parts", {}),
	"sort-object": (PURE, "sorts", {}),
	"group-object": (PURE, "groups", {}),
	"measure-object": (PURE, "counts and adds up", {}),
	"compare-object": (PURE, "compares two lists", {}),
	"tee-object": (WRITE, "writes what it is given into the file {0}", {"to": ("FilePath", "LiteralPath"), "optional": True}),
	"format-table": (PURE, "lays it out as a table", {}),
	"format-list": (PURE, "lays it out as a list", {}),
	"format-wide": (PURE, "lays it out in columns", {}),
	"format-custom": (PURE, "lays it out", {}),
	"format-hex": (LOOK, "shows the bytes of {0}", {"paths": _PATHS, "content": True, "default": "what it is given"}),
	"out-string": (PURE, "turns it into text", {}),
	"out-null": (PURE, "throws its output away", {}),
	"out-default": (PURE, "writes it out", {}),
	"out-host": (PURE, "writes it out", {}),
	"write-output": (PURE, "writes text out", {}),
	"write-host": (PURE, "writes text out", {}),
	"write-verbose": (PURE, "writes a note", {}),
	"write-debug": (PURE, "writes a note", {}),
	"write-warning": (PURE, "writes a warning", {}),
	"write-error": (PURE, "reports an error", {}),
	"write-information": (PURE, "writes a note", {}),
	"write-progress": (PURE, "says how far it is", {}),
	"convertto-json": (PURE, "turns it into JSON text", {}),
	"convertfrom-json": (PURE, "reads JSON text", {}),
	"convertto-csv": (PURE, "turns it into a table as text", {}),
	"convertfrom-csv": (PURE, "reads a table from text", {}),
	"convertto-xml": (PURE, "turns it into XML text", {}),
	"convertto-html": (PURE, "turns it into a web page as text", {}),
	"convertfrom-stringdata": (PURE, "reads names and values from text", {}),
	"convertfrom-string": (PURE, "reads parts from text", {}),
	"join-path": (PURE, "puts a file name together", {}),
	"split-path": (PURE, "takes a file name apart", {}),
	"convert-path": (PURE, "works out a full file name", {}),
	"new-object": (PURE, "makes an object to work with", {"types": True}),
	"new-timespan": (PURE, "works out a length of time", {}),
	"new-guid": (PURE, "makes a random id", {}),
	"new-variable": (PURE, "keeps a value", {"sets": "Name"}),
	"set-variable": (PURE, "keeps a value", {"sets": "Name"}),
	"clear-variable": (PURE, "empties one of its own variables", {"sets": "Name"}),
	"remove-variable": (PURE, "drops one of its own variables", {"sets": "Name"}),
	"set-strictmode": (PURE, "is strict with its own mistakes", {}),
	"clear-host": (PURE, "clears its own screen", {}),
	"start-sleep": (SLEEP, "waits", {}),
	"set-location": (LOCATION, "goes to the folder {0}", {"paths": _PATHS}),
	"push-location": (LOCATION, "goes to the folder {0}", {"paths": _PATHS}),
	"pop-location": (LOCATION, "goes back to the folder before", {}),
	"import-module": (PURE, "loads a part of PowerShell that came with Windows", {"module": True}),
	"add-type": (PURE, "loads a part of .NET that came with Windows", {"assembly": True}),
	"add-member": (PURE, "adds a value to an object it holds", {}),
	"update-list": (PURE, "changes a list it holds", {}),
	"test-json": (PURE, "checks JSON text", {}),
	# Files written, made, copied, moved and renamed.
	"set-content": (WRITE, "writes the file {0}", {"to": _PATHS}),
	"add-content": (WRITE, "adds to the end of the file {0}", {"to": _PATHS, "append": True}),
	"clear-content": (WRITE, "empties the file {0}", {"to": _PATHS, "exists": True}),
	"out-file": (WRITE, "writes its output into the file {0}", {"to": ("FilePath", "LiteralPath"), "appendSwitch": "Append"}),
	"export-csv": (WRITE, "writes a table into the file {0}", {"to": _PATHS, "appendSwitch": "Append"}),
	"export-clixml": (WRITE, "writes what it holds into the file {0}", {"to": _PATHS}),
	"start-transcript": (WRITE, "writes down everything it does into the file {0}", {"to": _PATHS}),
	"compress-archive": (WRITE, "packs files into the archive {0}", {"to": ("DestinationPath",), "reads": _PATHS}),
	"new-item": (MAKE, "makes {0}", {}),
	"mkdir": (MAKE, "makes the folder {0}", {"folder": True}),
	"copy-item": (COPY, "copies {0}", {}),
	"move-item": (MOVE, "moves {0}", {}),
	"rename-item": (RENAME, "renames {0}", {}),
	"remove-item": _refuse(FILES_DELETE, "deletes {0}"),
	"clear-recyclebin": _refuse(FILES_DELETE, "empties the Recycle Bin"),
	"clear-item": _refuse(FILES_DELETE, "empties {0}"),
	# The registry, one value at a time.
	"set-itemproperty": (REGSET, "sets the value {1} of {0}", {"how": "set"}),
	"new-itemproperty": (REGSET, "makes the value {1} of {0}", {"how": "new"}),
	"remove-itemproperty": (REGSET, "removes the value {1} of {0}", {"how": "remove"}),
	"rename-itemproperty": _refuse(UNKNOWN, "renames a value of the registry"),
	"clear-itemproperty": _refuse(UNKNOWN, "empties a value of the registry"),
	"copy-itemproperty": _refuse(UNKNOWN, "copies a value of the registry"),
	"move-itemproperty": _refuse(UNKNOWN, "moves a value of the registry"),
	# Programs and services.
	"start-process": (START, "starts {0}", {}),
	"invoke-item": (START, "opens {0} with the program Windows uses for it", {"opens": True}),
	"stop-process": (STOP, "ends the program {0}", {}),
	"wait-process": (LOOK, "waits for a program to end", {}),
	"start-service": (SERVICE_KIND, "starts the service {0}", {}),
	"stop-service": (SERVICE_KIND, "stops the service {0}", {}),
	"restart-service": (SERVICE_KIND, "stops and starts the service {0}", {}),
	"suspend-service": (SERVICE_KIND, "pauses the service {0}", {}),
	"resume-service": (SERVICE_KIND, "lets the service {0} go on", {}),
	"set-service": (SERVICE_KIND, "changes how the service {0} starts", {}),
	"new-service": _refuse(PERSISTENCE, "sets up a new service"),
	# The clipboard.
	"get-clipboard": (CLIP, "reads the clipboard, which may hold private text", {"read": True}),
	"set-clipboard": (CLIP, "puts text on the clipboard, in place of what is there", {}),
	# Preferences of Windows.
	"set-timezone": (SETTING, "changes the time zone", {}),
	"set-culture": (SETTING, "changes the regional format", {}),
	"set-winhomelocation": (SETTING, "changes the country Windows takes you to be in", {}),
	"set-winuserlanguagelist": (SETTING, "changes the languages of Windows", {}),
	"set-date": (SETTING, "changes the computer's date and time", {}),
	# Never run: what would open a window or wait for typing.
	"read-host": _refuse(WINDOW_UI, "waits for something to be typed"),
	"out-gridview": _refuse(WINDOW_UI, "opens a window with a table"),
	"show-command": _refuse(WINDOW_UI, "opens a window"),
	"get-credential": _refuse(WINDOW_UI, "asks for a password in a window"),
	"pause": _refuse(WINDOW_UI, "waits for a key"),
	"out-printer": _refuse(UNKNOWN, "sends something to a printer"),
	"show-controlpanelitem": _refuse(WINDOW_UI, "opens a window of the Control Panel"),
	# Never run: what builds what it runs.
	"invoke-expression": _refuse(DYNAMIC, "runs a text as a command"),
	"invoke-command": _refuse(DYNAMIC, "runs a block of commands, here or on another computer"),
	"invoke-wmimethod": _refuse(DYNAMIC, "has Windows run something through its management interface"),
	"invoke-cimmethod": _refuse(DYNAMIC, "has Windows run something through its management interface"),
	"set-alias": _refuse(DYNAMIC, "gives a command another name"),
	"new-alias": _refuse(DYNAMIC, "gives a command another name"),
	"import-alias": _refuse(DYNAMIC, "gives commands other names"),
	"start-job": _refuse(DYNAMIC, "starts commands in the background"),
	"start-threadjob": _refuse(DYNAMIC, "starts commands in the background"),
	"register-objectevent": _refuse(DYNAMIC, "runs commands when something happens later"),
	"register-engineevent": _refuse(DYNAMIC, "runs commands when something happens later"),
	"register-wmievent": _refuse(DYNAMIC, "runs commands when something happens later"),
	"register-cimindicationevent": _refuse(DYNAMIC, "runs commands when something happens later"),
	"new-module": _refuse(DYNAMIC, "builds a module while it runs"),
	"import-pssession": _refuse(DYNAMIC, "takes commands from another session"),
	"new-pssession": _refuse(NETWORK, "opens a session on another computer"),
	"enter-pssession": _refuse(NETWORK, "opens a session on another computer"),
	"set-item": _refuse(UNKNOWN, "changes {0}"),
	"set-psdebug": _refuse(UNKNOWN, "changes how PowerShell runs scripts"),
	"set-psreadlineoption": _refuse(UNKNOWN, "changes how PowerShell reads typing"),
	"export-modulemember": _refuse(UNKNOWN, "changes what a module shows"),
	# Never run: the network.
	"invoke-webrequest": _refuse(NETWORK, "fetches something from the internet"),
	"invoke-restmethod": _refuse(NETWORK, "asks a service on the internet"),
	"start-bitstransfer": _refuse(NETWORK, "downloads or uploads a file"),
	"test-connection": _refuse(NETWORK, "sends a signal to another computer"),
	"test-netconnection": _refuse(NETWORK, "tries to reach another computer"),
	"resolve-dnsname": _refuse(NETWORK, "asks a name server"),
	"send-mailmessage": _refuse(NETWORK, "sends an e-mail"),
	"update-help": _refuse(NETWORK, "downloads help files"),
	"save-help": _refuse(NETWORK, "downloads help files"),
	"find-module": _refuse(NETWORK, "searches an online gallery"),
	"find-package": _refuse(NETWORK, "searches an online gallery"),
	"find-script": _refuse(NETWORK, "searches an online gallery"),
	"new-webserviceproxy": _refuse(NETWORK, "connects to a web service"),
	"new-smbmapping": _refuse(NETWORK, "connects to a shared folder on another computer"),
	"new-psdrive": _refuse(UNKNOWN, "makes a new drive name"),
	# Never run: installing and removing software.
	"install-module": _refuse(INSTALL, "installs a PowerShell module"),
	"install-package": _refuse(INSTALL, "installs software"),
	"install-script": _refuse(INSTALL, "installs a script"),
	"update-module": _refuse(INSTALL, "updates a PowerShell module"),
	"uninstall-module": _refuse(INSTALL, "removes a PowerShell module"),
	"uninstall-package": _refuse(INSTALL, "removes software"),
	"save-module": _refuse(INSTALL, "downloads a PowerShell module"),
	"add-appxpackage": _refuse(INSTALL, "installs an app"),
	"remove-appxpackage": _refuse(INSTALL, "removes an app"),
	"add-windowscapability": _refuse(INSTALL, "installs a part of Windows"),
	"remove-windowscapability": _refuse(INSTALL, "removes a part of Windows"),
	"enable-windowsoptionalfeature": _refuse(INSTALL, "turns on a part of Windows"),
	"disable-windowsoptionalfeature": _refuse(INSTALL, "turns off a part of Windows"),
	"register-packagesource": _refuse(INSTALL, "adds a place to install from"),
	"register-psrepository": _refuse(INSTALL, "adds a place to install from"),
	# Never run: what runs by itself later.
	"register-scheduledtask": _refuse(PERSISTENCE, "sets up a scheduled task"),
	"new-scheduledtask": _refuse(PERSISTENCE, "sets up a scheduled task"),
	"set-scheduledtask": _refuse(PERSISTENCE, "changes a scheduled task"),
	"unregister-scheduledtask": _refuse(PERSISTENCE, "removes a scheduled task"),
	"enable-scheduledtask": _refuse(PERSISTENCE, "turns on a scheduled task"),
	"disable-scheduledtask": _refuse(PERSISTENCE, "turns off a scheduled task"),
	"start-scheduledtask": _refuse(PERSISTENCE, "starts a scheduled task"),
	"register-scheduledjob": _refuse(PERSISTENCE, "sets up a scheduled job"),
	# Never run: security.
	"set-executionpolicy": _refuse(SECURITY, "changes PowerShell's script policy"),
	"set-mppreference": _refuse(SECURITY, "changes the settings of Windows security"),
	"add-mppreference": _refuse(SECURITY, "changes the settings of Windows security"),
	"remove-mppreference": _refuse(SECURITY, "changes the settings of Windows security"),
	"set-acl": _refuse(SECURITY, "changes who may use a file or a key"),
	"new-netfirewallrule": _refuse(SECURITY, "changes the firewall"),
	"set-netfirewallrule": _refuse(SECURITY, "changes the firewall"),
	"remove-netfirewallrule": _refuse(SECURITY, "changes the firewall"),
	"enable-netfirewallrule": _refuse(SECURITY, "changes the firewall"),
	"disable-netfirewallrule": _refuse(SECURITY, "changes the firewall"),
	"set-netfirewallprofile": _refuse(SECURITY, "changes the firewall"),
	"new-localuser": _refuse(SECURITY, "makes an account"),
	"set-localuser": _refuse(SECURITY, "changes an account"),
	"remove-localuser": _refuse(SECURITY, "removes an account"),
	"enable-localuser": _refuse(SECURITY, "changes an account"),
	"disable-localuser": _refuse(SECURITY, "changes an account"),
	"add-localgroupmember": _refuse(SECURITY, "changes who is in a group"),
	"remove-localgroupmember": _refuse(SECURITY, "changes who is in a group"),
	"enable-bitlocker": _refuse(SECURITY, "changes drive encryption"),
	"disable-bitlocker": _refuse(SECURITY, "changes drive encryption"),
	"confirm-securebootuefi": (LOOK, "checks whether Secure Boot is on", {}),
	"import-certificate": _refuse(SECURITY, "adds a certificate"),
	"export-certificate": _refuse(SECURITY, "writes out a certificate"),
	"new-selfsignedcertificate": _refuse(SECURITY, "makes a certificate"),
	"set-authenticodesignature": _refuse(SECURITY, "signs a file"),
	"unblock-file": _refuse(SECURITY, "takes away the mark that a file came from the internet"),
	"enable-psremoting": _refuse(SECURITY, "lets other computers run commands here"),
	"restart-computer": _refuse(UNKNOWN, "restarts the computer"),
	"stop-computer": _refuse(UNKNOWN, "shuts the computer down"),
	# Never run: stored passwords and keys.
	"get-bitlockervolume": _refuse(SECRETS, "reads drive encryption, with its recovery keys"),
	"get-pfxcertificate": _refuse(SECRETS, "reads a certificate with its key"),
	"export-pfxcertificate": _refuse(SECRETS, "writes out a certificate with its key"),
	"convertfrom-securestring": _refuse(SECRETS, "turns a protected text into one that can be kept"),
	"convertto-securestring": _refuse(SECRETS, "handles a password"),
	"get-storedcredential": _refuse(SECRETS, "reads stored credentials"),
	"get-secret": _refuse(SECRETS, "reads a stored secret"),
	# Never run: sound and braille devices.
	"disable-pnpdevice": _refuse(AUDIO_BRAILLE, "turns a device off"),
	"enable-pnpdevice": _refuse(AUDIO_BRAILLE, "turns a device on"),
	"set-audiodevice": _refuse(AUDIO_BRAILLE, "changes the sound device"),
}

# Other names that mean one of the commands above although Get-Command does not say so on every computer.
SAME = {"md": "mkdir"}

# A parameter that makes any command reach another computer or ask for a password.
REMOTE_PARAMETERS = frozenset(("computername", "cimsession", "session", "connectionuri", "vmname", "vmid", "containerid"))
CREDENTIAL_PARAMETERS = frozenset(("credential", "runas"))

# Switches the file system itself adds to a command (Microsoft Learn, about_FileSystem_Provider, read on
# 2026-11-20). The binder that reads a command without running it knows them beside a place written from the
# folder the script works in, and not beside a place written out in full, which is how VisionClaw itself writes
# every place (found on 2026-11-20: "Get-ChildItem -LiteralPath 'C:\Users\...' -File" was refused and
# "Get-ChildItem -LiteralPath folder -File" was not). Each takes no value, so nothing written after it is read as
# something else. A parameter of the file system that takes a value (-Encoding, -Delimiter, -Stream) is not here:
# beside a place written in full it stays unread, because what follows it could be taken for a file's name.
PROVIDER_SWITCHES = {
	"get-childitem": frozenset(("file", "directory", "hidden", "readonly", "system")),
	"get-content": frozenset(("raw", "wait")),
}

# A parameter the file system adds that takes a value, with the only values it takes. -Encoding of Get-Content,
# Set-Content and Add-Content is such a parameter (Microsoft Learn, the three commands' pages for Windows
# PowerShell 5.1, read on 2026-11-20: "a dynamic parameter that the FileSystem provider adds", of the type
# FileSystemCmdletProviderEncoding); its names were read from that type on this computer the same day and are the
# twelve the pages list. The checker's helper has the same commands and parameter in its own table
# (pscheck._CHECK_BODY, $providerValues); tests/test_pscheck.py fails where the two differ.
ENCODINGS = frozenset((
	"unknown", "string", "unicode", "byte", "bigendianunicode", "utf8", "utf7", "utf32", "ascii", "default", "oem",
	"bigendianutf32"))
PROVIDER_VALUES = {
	"get-content": {"encoding": ENCODINGS},
	"set-content": {"encoding": ENCODINGS},
	"add-content": {"encoding": ENCODINGS},
}

# Commands that came with Windows and begin with one of these verbs are taken to only look without being named
# above. Format is not among them (Format-Volume), nor Out, Export, Import, Invoke, Find, Show, Read, Use, Search.
READING_VERBS = frozenset(("get", "test", "measure", "compare", "resolve", "convertto", "convertfrom", "join", "split"))

# Modules whose commands that are not named above are never run, with the class.
MODULE_CLASSES = {
	"defender": SECURITY, "configdefender": SECURITY, "netsecurity": SECURITY, "bitlocker": SECURITY, "pki": SECURITY,
	"secureboot": SECURITY, "applocker": SECURITY, "tpm": SECURITY, "trustedplatformmodule": SECURITY,
	"localaccounts": SECURITY, "microsoft.powershell.localaccounts": SECURITY, "scheduledtasks": PERSISTENCE,
	"psscheduledjob": PERSISTENCE, "bitstransfer": NETWORK, "packagemanagement": INSTALL, "powershellget": INSTALL,
	"appx": INSTALL, "dism": INSTALL, "windowsupdate": SECURITY, "pnpdevice": AUDIO_BRAILLE, "smbshare": NETWORK,
	"netconnection": NETWORK, "dnsclient": NETWORK, "microsoft.wsman.management": NETWORK,
}

# Programs VisionClaw must never end, and services it must never stop: Windows, NVDA, its own engine, sound.
PROTECTED_PROGRAMS = frozenset((
	"nvda", "nvda_slave", "nvda_service", "nvda_eoaproxy", "nvda_uiaccess", "nvdahelperremoteloader", "vcengine",
	"audiodg", "csrss", "lsass", "winlogon", "services", "smss", "wininit", "svchost", "system", "dwm", "explorer",
	"fontdrvhost", "sihost", "ctfmon", "taskhostw", "runtimebroker", "powershell", "conhost", "lsaiso", "registry",
	"memory compression", "idle", "searchhost", "startmenuexperiencehost", "shellexperiencehost", "textinputhost"))
PROGRAM_CLASS = {name: NVDA for name in (
	"nvda", "nvda_slave", "nvda_service", "nvda_eoaproxy", "nvda_uiaccess", "nvdahelperremoteloader")}
PROTECTED_SERVICES = frozenset((
	"audiosrv", "audioendpointbuilder", "rpcss", "dcomlaunch", "rpceptmapper", "plugplay", "hidserv", "bthserv",
	"btagservice", "bthavctpsvc", "usbhub", "usbhub3", "brlapi", "nvda", "mmcss", "tabletinputservice", "textinputmanagementservice"))

# --- Programs that are not PowerShell commands, by file name without .exe ---
#
# Each entry is a class for the program whatever its arguments, or a function name of pscheck (as a string
# beginning with "_") that reads the arguments. A program that is not here is UNKNOWN when it is a console
# program, because plain code cannot say what it does with its arguments, and PROCESS_START when it is a
# program with a window: then "it starts this program" is all there is to say.
PROGRAMS = {
	# Only look.
	"whoami": READ, "hostname": "_bare", "systeminfo": READ, "tasklist": READ, "where": READ, "findstr": READ,
	"ipconfig": "_ipconfig", "ver": READ, "tree": READ, "driverquery": READ, "getmac": READ, "quser": READ,
	"query": READ, "tzutil": "_tzutil", "fc": READ, "comp": READ, "more": READ, "wevtutil": "_wevtutil",
	"powercfg": "_powercfg", "sc": "_sc", "reg": "_reg", "netsh": "_netsh", "net": "_net", "net1": "_net",
	"git": "_git", "schtasks": "_schtasks", "taskkill": "_taskkill", "clip": CLIPBOARD,
	# Another shell or a script host: what it is handed is a text plain code has not read.
	"cmd": DYNAMIC, "powershell": DYNAMIC, "pwsh": DYNAMIC, "powershell_ise": DYNAMIC, "wscript": DYNAMIC,
	"cscript": DYNAMIC, "mshta": DYNAMIC, "rundll32": DYNAMIC, "regsvr32": DYNAMIC, "wmic": DYNAMIC, "bash": DYNAMIC,
	"wsl": DYNAMIC, "python": "_version", "python3": "_version", "py": "_version", "pythonw": DYNAMIC, "node": "_version",
	"forfiles": DYNAMIC, "conhost": DYNAMIC, "wt": DYNAMIC, "msbuild": DYNAMIC, "installutil": DYNAMIC,
	"regasm": DYNAMIC, "regsvcs": DYNAMIC, "csc": DYNAMIC, "odbcconf": DYNAMIC, "pcalua": DYNAMIC, "scriptrunner": DYNAMIC,
	# The network.
	"curl": NETWORK, "wget": NETWORK, "ping": NETWORK, "tracert": NETWORK, "pathping": NETWORK, "nslookup": NETWORK,
	"ftp": NETWORK, "tftp": NETWORK, "ssh": NETWORK, "scp": NETWORK, "sftp": NETWORK, "telnet": NETWORK,
	"bitsadmin": NETWORK, "finger": NETWORK, "arp": READ, "route": "_bare", "nbtstat": READ, "netstat": READ,
	"mstsc": NETWORK,
	# Installing.
	"winget": INSTALL, "msiexec": INSTALL, "choco": INSTALL, "scoop": INSTALL, "pip": INSTALL, "pip3": INSTALL,
	"npm": INSTALL, "dism": INSTALL, "pkgmgr": INSTALL, "wusa": INSTALL, "appinstaller": INSTALL, "dotnet": INSTALL,
	# What runs by itself later.
	"at": PERSISTENCE,
	# Security.
	"bcdedit": SECURITY, "manage-bde": SECURITY, "certutil": SECURITY, "icacls": SECURITY, "cacls": SECURITY,
	"takeown": SECURITY, "secedit": SECURITY, "gpupdate": SECURITY, "auditpol": SECURITY, "regedit": SECURITY,
	"regedt32": SECURITY, "gpedit": SECURITY, "lusrmgr": SECURITY, "netplwiz": SECURITY, "syskey": SECURITY,
	"cipher": SECURITY, "vssadmin": SECURITY, "wbadmin": SECURITY, "diskpart": SECURITY, "format": SECURITY,
	"fsutil": SECURITY, "sfc": SECURITY, "chkdsk": SECURITY, "reagentc": SECURITY, "mountvol": SECURITY,
	"subst": SECURITY, "label": SECURITY, "convert": SECURITY, "runas": ADMIN, "gsudo": ADMIN, "sudo": ADMIN,
	"psexec": ADMIN, "fltmc": SECURITY, "mpcmdrun": SECURITY, "sdelete": FILES_DELETE,
	# Stored passwords and keys.
	"cmdkey": SECRETS, "vaultcmd": SECRETS, "dpapi": SECRETS,
	# Sound and braille devices.
	"pnputil": AUDIO_BRAILLE, "devcon": AUDIO_BRAILLE, "nircmd": AUDIO_BRAILLE, "soundvolumeview": AUDIO_BRAILLE,
	"svcl": AUDIO_BRAILLE,
	# The computer's power: VisionClaw has a tool of its own for it, which asks and waits.
	"shutdown": UNKNOWN, "logoff": UNKNOWN, "tsdiscon": UNKNOWN,
	# Files: the commands of PowerShell are used for these, because plain code can name what they change.
	"robocopy": UNKNOWN, "xcopy": UNKNOWN, "attrib": UNKNOWN, "compact": UNKNOWN, "expand": UNKNOWN,
	"makecab": UNKNOWN, "tar": UNKNOWN, "replace": UNKNOWN, "mklink": UNKNOWN, "erase": FILES_DELETE,
	"del": FILES_DELETE, "rd": FILES_DELETE, "rmdir": FILES_DELETE, "rm": FILES_DELETE, "unlink": FILES_DELETE,
}

# What to say of a program of PROGRAMS that is refused or unknown, after "It": the program's name is put in.
PROGRAM_WORDS = {
	DYNAMIC: "hands a text to {0}, which runs it; plain code has not read that text",
	NETWORK: "uses {0}, which goes online or reaches another computer",
	INSTALL: "uses {0}, which installs or removes software",
	PERSISTENCE: "uses {0}, which sets up something that runs later",
	SECURITY: "uses {0}, which changes security settings, disks or who may use what",
	ADMIN: "uses {0} to get administrator rights",
	SECRETS: "uses {0}, which reads stored passwords or keys",
	AUDIO_BRAILLE: "uses {0}, which changes devices or sound",
	FILES_DELETE: "uses {0}, which deletes for good",
	UNKNOWN: "uses the program {0} in a way plain code cannot explain",
	READ: "asks the program {0} for facts",
	CLIPBOARD: "puts text on the clipboard with {0}, in place of what is there",
}

# File endings that Windows runs when they are opened: opening one would run a script plain code has not read.
RUNS_WHEN_OPENED = frozenset((
	".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".scr", ".pif", ".com",
	".reg", ".msi", ".msp", ".msu", ".lnk", ".url", ".scf", ".inf", ".cpl", ".msc", ".jar", ".py", ".pyw", ".appx",
	".msix", ".appxbundle", ".msixbundle", ".application", ".gadget", ".ws", ".sct", ".xll", ".wll", ".chm"))
# A program whose name says that it installs.
INSTALLER_NAME = r"(?:^|[-_. ])(?:setup|install(?:er)?|uninstall(?:er)?|unins\d*|update[rs]?)(?:[-_. ]|\d|$)"

# --- Types of .NET ---
#
# A type a script names must be here, by its name in small letters without "system." in front. Value: None for
# a type that is only used as a kind of value, or the names, in small letters, of the static members a script
# may use; "*" lets every static member through. A member that is not allowed makes the script UNKNOWN.
_STRING = frozenset((
	"join", "format", "isnullorempty", "isnullorwhitespace", "concat", "compare", "equals", "empty", "copy", "new"))
_MATH = "*"
TYPES = {
	"string": _STRING, "char": "*", "int": "*", "int16": "*", "int32": "*", "int64": "*", "long": "*", "uint16": "*",
	"uint32": "*", "uint64": "*", "byte": "*", "sbyte": "*", "bool": "*", "boolean": "*", "switch": None,
	"double": "*", "single": "*", "float": "*", "decimal": "*", "datetime": "*", "datetimeoffset": "*",
	"timespan": "*", "guid": "*", "version": "*", "void": None, "object": None, "array": "*", "hashtable": None,
	"ordered": None, "pscustomobject": None, "psobject": None, "management.automation.psobject": None,
	"management.automation.pscustomobject": None, "regex": "*", "text.regularexpressions.regex": "*",
	"text.regularexpressions.regexoptions": "*", "math": _MATH, "convert": "*", "bitconverter": "*",
	"text.encoding": "*", "text.stringbuilder": "*", "text.utf8encoding": "*", "text.unicodeencoding": "*",
	"text.asciiencoding": "*", "globalization.cultureinfo": "*", "globalization.numberstyles": "*",
	"globalization.datetimestyles": "*", "timezoneinfo": frozenset((
		"local", "utc", "getsystemtimezones", "findsystemtimezonebyid", "converttime", "converttimebysystemtimezoneid")),
	"consolecolor": "*", "stringcomparison": "*", "stringsplitoptions": "*", "dayofweek": "*", "datetimekind": "*",
	"collections.arraylist": "*", "collections.hashtable": "*", "collections.generic.list": "*",
	"collections.generic.dictionary": "*", "collections.generic.hashset": "*", "collections.generic.queue": "*",
	"collections.generic.stack": "*", "collections.specialized.ordereddictionary": "*", "linq.enumerable": "*",
	"nullable": None, "enum": "*", "ref": None, "management.automation.psreference": None, "random": "*",
	"uri": frozenset(("escapedatastring", "unescapedatastring", "iswellformeduristring", "new")), "ipaddress": frozenset((
		"parse", "tryparse", "new")), "xml": None, "xml.xmldocument": None, "diagnostics.stopwatch": "*",
	"io.fileattributes": "*", "io.searchoption": "*", "io.fileinfo": None, "io.directoryinfo": None,
	"io.driveinfo": frozenset(("getdrives", "new")), "io.filemode": "*", "io.fileaccess": "*",
	"scriptblock": frozenset(()), "management.automation.scriptblock": frozenset(()),
	"parameter": None, "cmdletbinding": None, "validateset": None, "validaterange": None, "validatenotnull": None,
	"validatenotnullorempty": None, "validatepattern": None, "validatescript": None, "validatelength": None,
	"validatecount": None, "alias": None, "outputtype": None, "allownull": None, "allowemptystring": None,
	"allowemptycollection": None, "management.automation.switchparameter": None, "wildcardpattern": "*",
	"management.automation.wildcardpattern": "*", "security.principal.windowsidentity": frozenset(("getcurrent",)),
	"security.principal.windowsprincipal": None, "security.principal.windowsbuiltinrole": "*",
	"threading.thread": frozenset(("sleep",)), "gc": frozenset(("collect", "gettotalmemory")),
	"environment": frozenset((
		"machinename", "username", "userdomainname", "osversion", "is64bitoperatingsystem", "is64bitprocess",
		"processorcount", "newline", "currentdirectory", "systemdirectory", "tickcount", "version",
		"getenvironmentvariable", "getenvironmentvariables", "getfolderpath", "getlogicaldrives", "commandline",
		"expandenvironmentvariables", "workingset", "userinteractive")),
	"environment+specialfolder": "*",
	"console": frozenset((
		"writeline", "write", "outputencoding", "inputencoding", "out", "error", "title", "windowwidth", "bufferwidth")),
	"io.path": frozenset((
		"getfilename", "getextension", "combine", "getdirectoryname", "getfullpath", "getfilenamewithoutextension",
		"changeextension", "hasextension", "ispathrooted", "getpathroot", "getinvalidfilenamechars",
		"getinvalidpathchars", "directoryseparatorchar", "altdirectoryseparatorchar", "pathseparator", "gettemppath")),
	"io.file": frozenset((
		"exists", "readalltext", "readalllines", "readallbytes", "readlines", "getlastwritetime", "getcreationtime",
		"getlastaccesstime", "getattributes", "writealltext", "writealllines", "writeallbytes", "appendalltext",
		"appendalllines", "copy", "move", "delete")),
	"io.directory": frozenset((
		"exists", "getfiles", "getdirectories", "getfilesystementries", "enumeratefiles", "enumeratedirectories",
		"enumeratefilesystementries", "getcurrentdirectory", "getlastwritetime", "getcreationtime", "getparent",
		"getdirectoryroot", "getlogicaldrives", "createdirectory", "delete", "move")),
	"diagnostics.process": frozenset(("getprocesses", "getprocessesbyname", "getcurrentprocess", "getprocessbyid")),
	"microsoft.win32.registry": frozenset(("getvalue", "currentuser", "localmachine", "classesroot", "users")),
	"microsoft.win32.registryhive": "*", "microsoft.win32.registryview": "*", "microsoft.win32.registryvaluekind": "*",
	"runtime.interopservices.runtimeinformation": "*", "runtime.interopservices.architecture": "*",
	# UI Automation, read only (Phase 8 of docs/skillschain.md; Microsoft Learn, "Obtaining UI Automation Elements"
	# and AutomationElement.FindAll, read on 2026-11-21): where a search starts (the desktop, a window by its handle,
	# what has the focus), how far it goes, and the condition that takes every element. These stand before the
	# prefix "windows." below, which stays refused: everything else of System.Windows opens windows. Nothing here
	# presses or sets anything: the patterns that do (InvokePattern, ValuePattern) are types that are not listed.
	"windows.automation.automationelement": frozenset(("rootelement", "fromhandle", "focusedelement")),
	"windows.automation.treescope": "*",
	"windows.automation.condition": frozenset(("truecondition",)),
}

# What a static member of the two file types does: which argument names what, and whether it writes.
#   name: (kind, argument that names the file read, argument that names the file written)
FILE_MEMBERS = {
	"io.file": {
		"exists": ("look", 0, None), "readalltext": ("look", 0, None), "readalllines": ("look", 0, None),
		"readallbytes": ("look", 0, None), "readlines": ("look", 0, None), "getlastwritetime": ("look", 0, None),
		"getcreationtime": ("look", 0, None), "getlastaccesstime": ("look", 0, None), "getattributes": ("look", 0, None),
		"writealltext": ("write", None, 0), "writealllines": ("write", None, 0), "writeallbytes": ("write", None, 0),
		"appendalltext": ("append", None, 0), "appendalllines": ("append", None, 0), "copy": ("copy", 0, 1),
		"move": ("move", 0, 1), "delete": ("delete", 0, None),
	},
	"io.directory": {
		"exists": ("look", 0, None), "getfiles": ("look", 0, None), "getdirectories": ("look", 0, None),
		"getfilesystementries": ("look", 0, None), "enumeratefiles": ("look", 0, None),
		"enumeratedirectories": ("look", 0, None), "enumeratefilesystementries": ("look", 0, None),
		"getlastwritetime": ("look", 0, None), "getcreationtime": ("look", 0, None), "getparent": ("look", 0, None),
		"getdirectoryroot": ("look", 0, None), "createdirectory": ("mkdir", None, 0), "delete": ("delete", 0, None),
		"move": ("move", 0, 1),
	},
}

# Types that are never used, with the class. A name that ends in a dot stands for every type that begins with
# it; any other name stands for that type alone.
TYPE_PREFIXES = (
	("net.", NETWORK), ("web.", NETWORK), ("reflection.", DYNAMIC), ("activator", DYNAMIC), ("appdomain", DYNAMIC),
	("runtime.interopservices.", DYNAMIC), ("codedom.", DYNAMIC), ("management.automation.powershell", DYNAMIC),
	("management.automation.runspaces.", DYNAMIC), ("powershell", DYNAMIC), ("runspacefactory", DYNAMIC),
	("runspace", DYNAMIC), ("type", DYNAMIC), ("wmi", DYNAMIC), ("wmiclass", DYNAMIC), ("wmisearcher", DYNAMIC),
	("adsi", NETWORK), ("adsisearcher", NETWORK), ("directoryservices.", NETWORK),
	("management.managementobject", DYNAMIC), ("management.managementclass", DYNAMIC),
	("management.managementobjectsearcher", DYNAMIC),
	("windows.forms.", WINDOW_UI), ("windows.", WINDOW_UI), ("drawing.", WINDOW_UI), ("microsoft.visualbasic.", WINDOW_UI),
	("security.cryptography.", SECRETS), ("management.automation.pscredential", SECRETS), ("pscredential", SECRETS),
	("security.securestring", SECRETS), ("securestring", SECRETS), ("net.networkcredential", SECRETS),
	("speech.", AUDIO_BRAILLE), ("media.", AUDIO_BRAILLE), ("serviceprocess.", SERVICE), ("diagnostics.eventlog", SECURITY),
	("security.accesscontrol.", SECURITY), ("io.compression.", UNKNOWN), ("io.pipes.", DYNAMIC), ("data.", NETWORK),
	("threading.tasks.", DYNAMIC), ("management.automation.language.", UNKNOWN), ("io.filestream", UNKNOWN),
	("io.streamwriter", UNKNOWN), ("io.streamreader", UNKNOWN), ("microsoft.win32.registrykey", UNKNOWN),
)

# Assemblies of .NET that came with Windows and may be loaded by name with Add-Type.
ASSEMBLIES = frozenset(("uiautomationclient", "uiautomationtypes", "system.io.compression", "system.io.compression.filesystem"))

# Methods of a value a script holds that only work on that value: text, numbers, dates, lists. Every other
# method called on a value is UNKNOWN: plain code does not know what the value is, so it cannot say what, for one,
# Delete or Save does to it.
VALUE_METHODS = frozenset((
	"tostring", "toupper", "tolower", "toupperinvariant", "tolowerinvariant", "trim", "trimstart", "trimend", "split",
	"replace", "substring", "contains", "startswith", "endswith", "indexof", "lastindexof", "indexofany", "padleft",
	"padright", "insert", "equals", "compareto", "gettype", "gethashcode", "add", "adddays", "addhours", "addminutes",
	"addseconds", "addmonths", "addyears", "addmilliseconds", "addticks", "subtract", "tolocaltime", "touniversaltime",
	"toshortdatestring", "tolongdatestring", "toshorttimestring", "tolongtimestring", "tofiletime", "toarray",
	"tochararray", "clone", "containskey", "containsvalue", "getenumerator", "round", "floor", "ceiling", "truncate",
	"parse", "tryparse", "matches", "match", "ismatch", "where", "foreach", "sort", "reverse", "addrange", "append",
	"appendline", "appendformat", "normalize", "getbytes", "getstring", "tostring", "tobase64string", "frombase64string",
	"isnullorempty", "totitlecase", "getvalue", "getlength", "getupperbound", "getlowerbound", "contains", "indexof",
	"remove", "removeat", "removerange", "clear", "enqueue", "dequeue", "push", "pop", "peek", "tryget", "trygetvalue",
	"elapsed", "restart", "next", "nextdouble", "isinrole", "movenext", "getnames", "getvalues",
	"isdefined", "hasflag", "tosingle", "todouble", "toint32", "toint64", "todecimal", "toboolean", "tobyte", "tochar",
	"todatetime", "tooadate", "getdatetimeformats", "isdaylightsavingtime", "exists",
	# FindAll gives the things of a list or of a tree of controls that fit a condition, and changes nothing
	# (Microsoft Learn, AutomationElement.FindAll and List<T>.FindAll, read on 2026-11-21). The types whose FindAll
	# reaches another computer (DirectorySearcher) are refused as types.
	"findall",
))

# Variables whose value PowerShell sets and a script must not change, because that would change what the later
# commands do without their text saying so.
FIXED_VARIABLES = frozenset((
	"psdefaultparametervalues", "executioncontext", "whatifpreference", "confirmpreference", "psmodulepath",
	"psmoduleautoloadingpreference", "pssessionoption", "host", "pshome", "profile", "pscommandpath", "psscriptroot",
	"home", "pid", "shellid", "pwd", "true", "false", "null"))
# Variables that reach into PowerShell itself: any use makes a script DYNAMIC.
ENGINE_VARIABLES = frozenset(("executioncontext", "psdefaultparametervalues"))

# --- Places ---

# Parts of a path, in small letters, under which stored passwords, keys and the like are kept.
SECRET_PARTS = (
	"\\.ssh\\", "\\.aws\\", "\\.azure\\", "\\.gnupg\\", "\\.kube\\", "\\.docker\\", "\\microsoft\\credentials\\",
	"\\microsoft\\protect\\", "\\microsoft\\vault\\", "\\microsoft\\crypto\\", "\\google\\chrome\\user data\\",
	"\\microsoft\\edge\\user data\\", "\\mozilla\\firefox\\profiles\\", "\\bravesoftware\\", "\\opera software\\",
	"\\vivaldi\\user data\\", "\\thunderbird\\profiles\\", "\\system32\\config\\", "\\keepass", "\\bitwarden",
	"\\1password", "\\lastpass", "\\dashlane", "\\microsoft\\windows\\webcache\\", "\\microsoft\\systemcertificates\\")
SECRET_NAMES = (
	"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "ntuser.dat", "usrclass.dat", "sam", "security", ".netrc",
	"_netrc", ".git-credentials", "credentials", "login data", "cookies", "logins.json", "key3.db", "key4.db",
	"cert9.db", "wallet.dat", ".npmrc", ".pypirc", "consolehost_history.txt")
SECRET_ENDINGS = (".kdbx", ".pfx", ".p12", ".pem", ".key", ".ppk", ".jks", ".keystore", ".ovpn", ".rdp", ".wallet")

# Parts of a path under which something runs by itself later.
LASTING_PARTS = (
	"\\start menu\\programs\\startup\\", "\\documents\\windowspowershell\\", "\\documents\\powershell\\",
	"\\windowspowershell\\microsoft.powershell_profile.ps1", "\\windowspowershell\\profile.ps1",
	"\\windows\\system32\\tasks\\", "\\microsoft\\windows\\start menu\\programs\\startup\\")

# Keys of the registry, in small letters, after the hive. A script reads and writes only what is not here.
#   (beginning of the key, class when written, class when read or None where reading is looking)
REGISTRY_KEYS = (
	("software\\microsoft\\windows\\currentversion\\run", PERSISTENCE, None),
	("software\\microsoft\\windows\\currentversion\\runonce", PERSISTENCE, None),
	("software\\microsoft\\windows\\currentversion\\explorer\\shell folders", PERSISTENCE, None),
	("software\\microsoft\\windows\\currentversion\\explorer\\user shell folders", PERSISTENCE, None),
	("software\\microsoft\\windows nt\\currentversion\\winlogon", PERSISTENCE, SECRETS),
	("software\\microsoft\\windows nt\\currentversion\\windows", PERSISTENCE, None),
	("software\\microsoft\\windows nt\\currentversion\\image file execution options", PERSISTENCE, None),
	("software\\microsoft\\windows nt\\currentversion\\appcompatflags", PERSISTENCE, None),
	("software\\microsoft\\command processor", PERSISTENCE, None),
	("software\\microsoft\\windows\\currentversion\\policies", SECURITY, None),
	("software\\policies", SECURITY, None),
	("software\\classes", SECURITY, None),
	("software\\microsoft\\windows\\currentversion\\internet settings", SECURITY, None),
	("software\\microsoft\\windows defender", SECURITY, None),
	("software\\microsoft\\windows\\currentversion\\app paths", PERSISTENCE, None),
	("software\\microsoft\\powershell", SECURITY, None),
	("software\\microsoft\\windows script host", SECURITY, None),
	("software\\microsoft\\windows\\currentversion\\uninstall", INSTALL, None),
	("environment", PERSISTENCE, None),
	("software\\nvda", NVDA, None),
	("software\\nv access", NVDA, None),
	("software\\microsoft\\multimedia\\audio", AUDIO_BRAILLE, None),
	("software\\microsoft\\windows\\currentversion\\multimedia", AUDIO_BRAILLE, None),
	("software\\microsoft\\speech", AUDIO_BRAILLE, None),
	("software\\microsoft\\speech_onecore", AUDIO_BRAILLE, None),
	("software\\microsoft\\windows\\currentversion\\mmdevices", AUDIO_BRAILLE, None),
	("appevents", AUDIO_BRAILLE, None),
	("sam", SECRETS, SECRETS), ("security", SECRETS, SECRETS),
	("system\\currentcontrolset\\control\\lsa", SECURITY, SECRETS),
	("software\\simontatham\\putty", SECRETS, SECRETS),
	("software\\microsoft\\terminal server client", SECRETS, SECRETS),
	("software\\microsoft\\office\\16.0\\common\\identity", SECRETS, SECRETS),
	("software\\realvnc", SECRETS, SECRETS), ("software\\tightvnc", SECRETS, SECRETS), ("software\\orl", SECRETS, SECRETS),
	("software\\openssh", SECRETS, SECRETS), ("software\\martin prikryl", SECRETS, SECRETS),
)

# How the hives of the registry are written, and their short names.
HIVES = {
	"hkcu": "HKCU", "hkey_current_user": "HKCU", "hklm": "HKLM", "hkey_local_machine": "HKLM", "hkcr": "HKCR",
	"hkey_classes_root": "HKCR", "hku": "HKU", "hkey_users": "HKU", "hkcc": "HKCC", "hkey_current_config": "HKCC"}
HIVE_WORDS = {
	"HKCU": "your own part of the registry", "HKLM": "the whole computer's part of the registry",
	"HKCR": "the registry's file types", "HKU": "every user's part of the registry",
	"HKCC": "the registry's hardware settings"}
