# A lens for each kind of program

VisionClaw uses this table when it learns how a window is laid out (claw/windowlearn.py). A lens says what a blind
person who works with the keyboard needs first in one kind of program: which part is the main one, which things
to point out when the window has them, which small questions the model that sees is asked when a window is learned
from its picture, and one sentence about that kind of program. A lens only chooses what is looked at and said
first. It holds no key of any program: a program's keys come from what the program itself shows, from NVDA's
commands, and from your notes and library. Where no lens fits, the general way applies and nothing is made up.

How a lens is chosen, the first that fits: a word of the lens in what you asked; the program's name; a word of
the lens in the name the program's maker gave it or in the window's title; the kind of program
(claw/apptypes.md, and your own apptypes.md); a kind of part that the window has.

The columns:

- Lens: what the lens is called.
- Programs: names as NVDA reports them (the file's name without ".exe"). Only names that are in claw/apptypes.md
  stand here, so that no name is written from memory.
- Kinds: kinds of program, as claw/apptypes.md has them.
- Words: words that name this kind of program. "duxbury" and "brailleblaster" are here because the owner named
  those two programs on 2026-11-23; the others are plain words for the kind.
- Marks: kinds of part, as NVDA names them, whose presence chooses the lens when nothing above did.
- Main: the kinds of part that hold the main work, the first that the window has.
- Looks for: words in the names of things that are pointed out when the window has them.
- Questions: which of the small questions about a picture are asked: 1 what is in this part, 3 which part holds
  the main work, 4 what is highlighted, 5 the questions about a chart, 6 the questions about a game.
- Says: one sentence about this kind of program, for someone who hears it or reads it in braille.

You can add lenses of your own: in VisionClaw's data folder, the file lenses.md takes rows of the same form, and a
row there with the same name wins over a row here.

| Lens | Programs | Kinds | Words | Marks | Main | Looks for | Questions | Says |
|---|---|---|---|---|---|---|---|---|
| word processor | winword | | word processor, writing program | | DOCUMENT, EDITABLETEXT | ribbon, navigation, headings, outline, status bar, page, styles | 1, 3, 4 | The main part is the document, where the arrow keys read and you type; what is around it changes how the text looks or moves you through it. |
| text editor | | text editor | text editor | | EDITABLETEXT, DOCUMENT | status bar, line, column, find, tabs | 1, 3, 4 | The main part is the text itself, where the arrow keys read and you type. |
| code editor | | code editor | code editor, ide | | EDITABLETEXT, DOCUMENT | explorer, file tree, outline, problems, terminal, output, status bar, tabs | 1, 3, 4 | The main part is the editor with the code; the panels around it hold the files, the problems found and a terminal. |
| spreadsheet | excel | | spreadsheet, worksheet, workbook | | TABLE, DATAGRID | name box, formula bar, sheet, chart | 1, 3, 4, 5 | The cells are a table of rows and columns; where the program has a name box it says which cell you are in, and its formula bar says what the cell holds. |
| chart | | | chart, graph, plot, diagram | CHART | CHART, CANVAS | table, data, legend | 1, 4, 5 | A chart is a picture to a screen reader; exact numbers are better read in the table the chart was made from, where there is one. |
| music and audio | | music software | audio editor, music program, daw, sequencer, mixer, recording program | | TABLE, LIST, TREEVIEW, CANVAS | track, transport, play, stop, record, position, tempo, mixer, master, meter, selection, timeline | 1, 3, 4 | Tracks, the buttons that play, stop and record, and the place in the piece matter most; faders and knobs are made for the mouse, and VisionClaw can take hold of one so that the arrow keys work it. |
| math editor | | | math editor, equation editor, formula editor, math program, mathematics | | DOCUMENT, EDITABLETEXT, CANVAS | formula, equation, symbols, palette, preview | 1, 3, 4 | The main part is where the expression is written; how it is read aloud depends on whether NVDA has an add-on that reads mathematics. |
| braille software | | | braille, duxbury, brailleblaster | | DOCUMENT, EDITABLETEXT | print, braille, translate, translation, table, code, emboss, page, line | 1, 3, 4 | The braille this program shows is what will be embossed or saved; it is not what your own braille display shows. |
| game launcher | | game launcher | game launcher, game store, game library | | LIST, TREEVIEW, DOCUMENT | library, store, friends, chat, downloads, settings, play, install | 1, 3, 4 | Much of such a program is a web page inside the program; where NVDA reads it in browse mode, the keys for web pages work in it. |
| game | | game | game | | CANVAS | play, continue, new game, options, settings, quit | 1, 3, 4, 6 | Most games tell a screen reader nothing, so what is said comes from the picture, and nothing was pressed. |
| email | | email client | email program, mail program | | LIST, TABLE, TREEVIEW | folders, inbox, message list, messages, reading pane, to, subject, send, reply | 1, 3, 4 | The folders, the list of messages and the message itself are the three parts that matter; a new message has fields for whom it is to, its subject and its text. |
| chat | | chat or messaging, video call | chat program, messaging program, messenger | | LIST, DOCUMENT | channels, chats, conversations, contacts, messages, message, send, mute, call | 1, 3, 4 | The list of chats or channels, the messages of the one that is open, and the box to write in are the three parts that matter. |
| file manager | | file manager | file manager, file explorer | | LIST, TABLE, TREEVIEW | navigation, address, search, items, details, preview | 1, 3, 4 | The list of files and folders is the main part; a tree of places is usually beside it. |
| terminal | | terminal | terminal, command line, console | TERMINAL | TERMINAL, EDITABLETEXT, DOCUMENT | tabs, profile | 1, 3 | A terminal is one long text: you type a command, and NVDA reads what comes out. |
| media player | | media player | media player, music player, video player | | LIST, CANVAS | play, pause, stop, next, previous, volume, position, seek, playlist, library | 1, 3, 4 | The buttons that play, pause and move through what is playing matter most, then the list of what can be played. |
| installer | | installer | installer, setup program, setup wizard | | PROPERTYPAGE, DIALOG | next, back, install, cancel, agree, accept, browse, finish | 1, 3, 4 | An installer is a row of pages, each with a few choices and buttons that go on or back; VisionClaw can go through it with you page by page. |
| pdf reader | | pdf reader | pdf reader, pdf viewer | | DOCUMENT | page, bookmarks, thumbnails, find, zoom | 1, 3, 4 | The main part is the document; a PDF that is only a scan tells a screen reader nothing until its text is recognised. |
| remote desktop | | remote desktop | remote desktop, remote session | | | | 1, 3 | While its window has the focus, the keys you press go to the other computer, and what it shows is a picture to NVDA on this one. |
| system settings | | system settings | settings window, control panel | | LIST, TREEVIEW | search, categories, navigation | 1, 3, 4 | A list of categories leads to pages of settings; each page is a column of controls with their names. |
| web page | | browser | web page, web site, website, web app | | DOCUMENT | navigation, main, search, banner, form | 1, 3, 4 | This is a web page, which NVDA reads in browse mode: the arrow keys read it, and NVDA+Space switches between browse mode and focus mode. |
