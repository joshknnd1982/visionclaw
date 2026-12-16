<!-- Written on 2026-12-16 from VisionClaw's own code: chatui.py (the chat window and the saved chats), chattools.py (a
turn), claw/chat.py (what a message asks, how an answer is spoken, the check of an answer), claw/chatstore.py (saved
chats), claw/debuglog.py (quiet), and, for documents, claw/chatdocs.py and chatfiles.py (Phase 2b, the same day).
When the code changes, read it again and bring these up to date; do not write them from memory. Each section is short on purpose: one section is one answer, and it is given to the user word for word by
the smallest models. Nothing may stand between this comment and the first heading but the title, or it becomes a
section. -->
# The VisionClaw chat

## How do I open the VisionClaw chat, and how do I send a message
Press NVDA+Alt+Q. The chat opens with the focus in the Message box. Type a message and press Enter to send it;
Shift+Enter starts a new line. The answer is spoken a sentence at a time while it is written, and added to the
Conversation box, which you read with the arrow keys.

## What are the keys of the VisionClaw chat
Escape stops an answer, and closes the window when none is written. Control+R says the last answer again. Control+B
shows it as a page. Control+Shift+C copies it. Alt+Up Arrow and Alt+Down Arrow say the previous and next message.
Control+N begins a new chat, Control+S saves it, Control+L lists saved chats.

## Which model answers in the chat, and can I choose it
The Model list of the chat, Alt+O, chooses the model that answers every message: as your settings say, or any model
on this computer, abliterated ones too. VisionClaw adds no filter, warning or refusal of its own to a chat.

## Is my chat saved or logged
Nothing of a chat is written to VisionClaw's log. When you close the chat, VisionClaw asks whether to save it; nothing
is saved without your yes. A saved chat is a Markdown file in the folder chats of VisionClaw's data. NVDA's own log
records speech only where its logging level is set to input and output, or debug.

## How do I open, rename or delete a saved chat
Press Control+L in the chat, or type "show my saved chats". In the list, Enter opens the chosen chat, Rename gives it
another title, and Delete moves its file to the Recycle Bin after a question. Typing "open my chat about the garden"
opens the saved chat whose words fit.

## How is a table, code or an equation in a chat answer read
You hear one sentence for it, such as: Here is a table of 4 rows. Control+B reads the answer as a page. Control+B
shows the answer in browse mode, with its headings, lists, tables and code, and the equation as the model wrote it.

## Can the chat change things on my computer
No. The chat only talks. Where its answer says it did something on your computer, VisionClaw adds: Nothing on your
computer was changed. To have something done, use the Ask VisionClaw window, NVDA+Alt+C. The documents you attach
are only read, never changed.

## How do I attach a document to the VisionClaw chat
In the chat, press Control+O or the Attach files button and choose files. Or copy files in File Explorer and press
Control+V in the Message box. Or type attach and the file's name, such as: attach my budget spreadsheet. In File
Explorer, NVDA+Alt+Q on a document opens the chat with it attached. Delete in the list of attached files takes one away.

## What can I ask about an attached document
Ask any question; the answer says where in the file it came from. Say read page 2, read the section Costs, list the
headings, how many slides, where does it mention a word, or summarize it. Say next for the next piece of a long part,
and show me where to see the words an answer came from.
