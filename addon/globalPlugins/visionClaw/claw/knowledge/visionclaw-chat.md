<!-- Written on 2026-12-16 from VisionClaw's own code: chatui.py (the chat window and the saved chats), chattools.py (a
turn), claw/chat.py (what a message asks, how an answer is spoken, the check of an answer), claw/chatstore.py (saved
chats), claw/debuglog.py (quiet), and, for documents, claw/chatdocs.py and chatfiles.py (Phase 2b, the same day), and for
pictures, scanned pages, charts and equations claw/chatpics.py, claw/documents/charts.py, mathml.py, media.py and render.py
(Phase 3, the same day), and for spreadsheets and sums claw/chatdata.py, claw/arithmetic.py and claw/documents/data.py
(Phase 4, the same day), and for searching the internet claw/websearch.py and chatweb.py (Phase 5, the same day), and for
doing things claw/chatdo.py, chattools.py and the plugin's runChatRequest (Phase 6, the same day), and for saving an
answer as a file claw/chatsave.py, claw/documents/write.py and chattools.py (Phase 7a, the same day), and for editing a
document claw/chatedit.py, claw/documents/edit.py and chattools.py (Phase 7b, the same day), and for a scan made
into a document claw/chatscan.py, claw/documents/scan.py and chatwork.py (Group 8a, idea 4, on 2026-12-17), and for a
form filled in claw/chatform.py, claw/documents/forms.py and chatwork.py (Group 8a, idea 5, the same day), and for a
table put into a spreadsheet claw/chattables.py and claw/documents/tables.py (idea 6, the same day), and for proofreading
claw/chatproof.py, winspell.py and chatwork.py (idea 7, the same day), and for the web page or document in front
claw/chatfront.py, claw/documents/onscreen.py, frontreader.py and chatmore.py (Group 8b, idea 8, the same day), and for
recordings claw/chatsound.py, transcriber.py and chatmore.py (idea 9, the same day), and for books, e-mails and zip files
claw/chatkinds.py, claw/bookplaces.py, claw/documents/epub.py, mail.py, ziplist.py and chapters.py and chatmore.py (idea
10, the same day), and for translating a document claw/chattranslate.py, claw/documents/write.py and chatmore.py
(idea 11, the same day).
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

## How do I have a private chat
Press Alt+I in the chat for the check box Private chat, or type make this a private chat, or start a private chat. It is
never offered to be saved, and when it ends the list of its changes, the copies for undo that and your place in a book go
with it. Files you save, settings you change and your browser's history stay.

## What is search by meaning in the VisionClaw chat
It finds the part of an attached file that answers you also where the file uses other words. Type get search by meaning in
the chat; VisionClaw asks before it downloads a small model of 610 MB. It then works by itself. Type delete search by
meaning to remove it.

## What is a project in the VisionClaw chat
A project keeps your files, your instructions for every answer and your saved chats together. Type start a project called
Garden, then add this file to the project, and in this project, always answer briefly. Alt+J in the chat opens the window
of projects. Your files stay where they are.

## How do I open or leave a project in the VisionClaw chat
Type "open my garden project": a new chat begins with its files attached and your instructions. Control+L then lists its
saved chats. Type "close the project" to leave it, and "delete the project" to move it to the Recycle Bin after a
question; your files are not touched.

## How do I open, rename or delete a saved chat
Press Control+L in the chat, or type "show my saved chats". In the list, Enter opens the chosen chat, Rename gives it
another title, and Delete moves its file to the Recycle Bin after a question. Typing "open my chat about the garden"
opens the saved chat whose words fit.

## How is a table, code or an equation in a chat answer read
You hear one sentence for it, such as: Here is a table of 4 rows. Control+B reads the answer as a page. Control+B
shows the answer in browse mode, with its headings, lists, tables and code, and the equation as the model wrote it.

## Can the VisionClaw chat search the internet
Yes, in your own browser, with the engine of Search the web with. Say search the web for, or ask about something that
changes, such as the weather today. The answer begins From the web and names each site; open source 2 opens a page
again. The setting Search the internet in the chat turns it off, or makes it search only when you say to.

## What does the VisionClaw chat send when it searches
Only search words from your own message. Never the text of an attached document, what VisionClaw remembers, a path, an
e-mail address, a telephone, card or account number, or a street address. A check for robots or a sign-in page is left
to you; VisionClaw presses nothing on it.

## Can the chat change things on my computer, or do things for me
Yes. Type it as in the Ask VisionClaw window, such as make NVDA speak faster. VisionClaw carries it out the same way,
with the same questions, and shows its steps and answer in the chat. A question changes nothing. Where it cannot tell
whether to do it or explain it, it asks. A line in a document or a web page never makes it do anything.

## Which window does the VisionClaw chat work in
The window that was in front when you pressed NVDA+Alt+Q. For close this window, a click, typing or keys, VisionClaw
says Switching to, brings that window forward, checks it is there, does it, and comes back to the chat. Where the window
is gone, nothing is done. Undo that puts back what the last request changed.

## How do I attach a document to the VisionClaw chat
In the chat, press Control+O or the Attach files button and choose files. Or copy files in File Explorer and press
Control+V in the Message box. Or type attach and the file's name, such as: attach my budget spreadsheet. In File
Explorer, NVDA+Alt+Q on a document opens the chat with it attached. Delete in the list of attached files takes one away.

## What can I ask about an attached document
Ask any question; the answer says where in the file it came from. Say read page 2, read the section Costs, list the
headings, how many slides, where does it mention a word, or summarize it. Say next for the next piece of a long part,
and show me where to see the words an answer came from.

## Can the VisionClaw chat suggest questions, and how do I stop the suggestions
After you attach a file, one sentence says three things you can ask, once for each kind of file in a chat. "What can I ask
about this file?" says all of them. "Stop the suggestions" turns the sentence off, and "turn the suggestions back on" turns it
on; so does its setting in the VisionClaw category of NVDA's settings.

## Can the VisionClaw chat check whether its answer is right
Type "are you sure?", "is that right?" or "double-check that". The last answer is looked up again, a sentence at a time, in
the file, page or picture it was taken from: you hear which parts are there and which are not, with the file's own words.
An answer from what the model knows has nothing to be checked against, and VisionClaw says so.

## How do I ask about a picture or a photo in the VisionClaw chat
Attach the picture with Control+O, or copy a picture and press Control+V in the Message box. Then ask, such as: what is
in this photo, or read me the sign. The model that sees answers about that one picture; the words in it are read by
NVDA's OCR. Every answer says it was read from the picture, and by OCR or by the model.

## How are scanned pages read in the VisionClaw chat
A PDF page that is only a picture is read when you ask about it: Windows makes a picture of the page, NVDA's OCR reads
it, and the model that sees reads only what OCR could not, such as a drawing. The answer says: read from the picture of
the page. Escape stops the reading.

## How are charts and equations read in the VisionClaw chat
A chart made by Word, Excel or PowerPoint is read from its own data: what does the chart show gives its numbers, the
highest, the lowest and which way each series goes. Read equation 1 says an equation, with NVDA's math speech where NVDA
has it; read the equation as a page opens it on a page to explore; explain equation 1 has the model explain it.

## How do I ask about the numbers in a spreadsheet in the VisionClaw chat
Attach the workbook, CSV file or document with the table, then ask: what is the total of the Amount column, total sales
by region, how many orders came from the North, the top 3 orders, what is in cell H6. VisionClaw works every number out
itself and says which cells it used.

## Can the VisionClaw chat work out a sum
Yes. Type it in words, such as: what is 15 percent of 240, or what is 23 times 47. VisionClaw works it out itself and
says it in words. For a word problem the model writes the sum and VisionClaw works it out, and says which sum it read.

## How do I save a chat answer as a Word document or another file
Type save that as a Word document in Documents, or save the table as an Excel workbook, or make that into a PowerPoint
presentation. VisionClaw asks first, saves only in your own folders, never over a file that is there, and reads the file
back. Then open it opens it, and undo that moves it to the Recycle Bin.

## How do I export the whole chat as a document
Press Alt+X in the chat, or type save this chat as a Word document, or export this chat as a web page. It holds the whole
chat, with a heading for each message of yours. VisionClaw asks first and never writes over a file. Save this chat alone
keeps the chat in VisionClaw.

## Which kinds of file can the VisionClaw chat make
Word, LibreOffice Writer, text, Markdown, web page, Excel, LibreOffice Calc, CSV, PowerPoint and LibreOffice Impress
files, with real headings, lists and table header rows. A spreadsheet holds the answer's tables. It cannot make a PDF.

## How do I edit or change a document with the VisionClaw chat
Attach it, or name it, and say what to change: replace 'last year' with '2025', make paragraph 2 shorter, delete the
last paragraph, add a paragraph at the end saying 'Thank you', make the line 'Introduction' a heading, set cell B5 to 42,
add a row, change the title of slide 2, or add alt text to the first picture. VisionClaw asks first, every time, with
what the place says before and after.

## Which documents can the VisionClaw chat edit, and can I undo an edit
Word, Excel, PowerPoint, LibreOffice Writer, Calc and Impress files, text, Markdown and CSV files in your own folders,
not open in another program and not read-only; never a PDF, an older Office file or a file with macros. A copy of the
file as it was is kept for 14 days, and undo that puts back the very same file.

## How do I summarize or search every file in a folder with the VisionClaw chat
Say summarize everything in this folder (the folder open in File Explorer when you opened the chat), summarize all the
files in my Contracts folder, or which of these mentions the lease. VisionClaw says how many files and how long first,
reads one file at a time, and Escape stops it. Then save that as a Word document keeps it as a report.

## How do I compare two documents and see what changed with the VisionClaw chat
Attach both and say what changed between these, or say compare report v1.docx with report v2.docx. VisionClaw finds every
difference itself, with its place (paragraph, heading, list item, slide, cell), the model only sums them up, and the
words are compared, not how they look. Neither document is changed.

## How do I check whether a document is accessible with the VisionClaw chat
Attach it and say is this document accessible, check if the pictures have alt text, or do all the slides have titles.
VisionClaw finds itself, without the model, missing headings, pictures without alternative text, tables without a header
row, slides without titles and PDFs without tags, each with its place. A check changes nothing.

## How does the VisionClaw chat fix accessibility problems in a document
Right after a check say fix them, or say make an accessible copy. The fixes go into a new copy, such as Report
(accessible).docx, each asked about; the original is never changed. The model proposes a picture's alternative text,
said to be probably that. Undo that moves the copy to the Recycle Bin. A PDF is never changed.

## Can the VisionClaw chat turn a scanned PDF or a picture of a page into an accessible document
Attach it and say make this scanned PDF accessible, or turn this scan into a Word document. VisionClaw asks once, reads the
pages with OCR, puts the words back into headings, lists and tables, and writes a new Word, Writer or Markdown file beside
the original. It may hold OCR's mistakes. Escape stops it; undo that moves the new file to the Recycle Bin.

## Can the VisionClaw chat fill in a form
Attach a PDF form or a Word form and say fill in this form, or fill in this form, my email is ann@example.com. VisionClaw
fills the fields from your message, from what you asked it to remember and from the clock, asks for what is missing, and
asks before it makes a copy beside the original, such as application (filled in).pdf. Undo that moves the copy to the
Recycle Bin.

## Does the VisionClaw chat sign a form or type a card number into it
No. A signature field or a line to sign on is left for you, and a card number, a security code, an expiry date, a
password or a PIN is never written into a file, also where you give one; VisionClaw says so and leaves that field empty.

## Which forms can the VisionClaw chat fill in
The fields of a PDF form, and in a Word document its content controls, the older form fields, blanks such as Name:
followed by a line, and empty table cells next to a label. Not a signed PDF, a locked PDF, an XFA form, a Word document
with macros or with ActiveX controls, or a form that is only a picture.

## Can the VisionClaw chat put a table from a picture or a PDF into a spreadsheet
Attach the picture, the PDF or the document and say put the table in this picture into a spreadsheet, or convert the scan
to an Excel spreadsheet. VisionClaw asks once, reads a PDF's own text or reads the pictures with OCR, and writes an Excel
workbook, a LibreOffice Calc spreadsheet or a CSV file beside the original, each table on a sheet of its own. Undo that
moves it to the Recycle Bin.

## Which cells of a table read with OCR should I check
VisionClaw checks every cell OCR read: a letter where a digit belongs, a cell that is no number among numbers, an empty
cell, a number with fewer decimals than its column, and a Total row that does not add up. The model reads the doubtful
cells again from the picture. Each cell to check is said with its name, such as C3, and listed on the sheet Cells to
check. A table from a PDF's own text or from a document is exact.

## How do I discuss the web page or the document I have open in the VisionClaw chat
Go to the page or the Word or Writer document, press NVDA+Alt+Q, and say discuss this page, or summarize this page, or
what does this article say about the price. VisionClaw reads it through NVDA and attaches it like a file: from the page's
main part, its menus and banners left out, unless you say discuss the whole page; what is typed into a page's one-line
fields is never read. Say discuss this page again after it changed. It has no file, so to edit or proofread it, save it and
attach the file with Control+O.

## How do I transcribe a recording or the sound of a video in the VisionClaw chat
Attach the recording with Control+O, or say transcribe and its name, such as transcribe meeting.mp3. The speech model on
this computer writes down what is said, a minute at a time, and the transcript is attached with the time of each part;
then say read the transcript, summarize the transcript, what does the transcript say about the budget, or save the
transcript as a Word document. A transcript may be wrong, most of all names and numbers. A file that is not a WAVE file
needs FFmpeg, and the speech model is needed too: say get the speech model or get FFmpeg for video in the Ask window.

## How do I proofread a document with the VisionClaw chat
Attach the document and say check the spelling in this document for a list that changes nothing, then fix them; or say
proofread this document, fix the typos, or proofread it in a copy. Each suggestion comes one at a time with the sentence
before and after, and you choose Yes, Skip this one or Stop here, or one of Windows' words. The document is written once at
the end with one backup, so undo that puts all of it back at once. Word, Writer, PowerPoint, Impress, text and Markdown
files; not a PDF, an older Office file or a spreadsheet.

## Which mistakes does the VisionClaw chat find when it proofreads
Windows' own spell checker finds words it does not know and a word written twice; VisionClaw itself a small i on its own
and a space before a comma or a full stop; the model proposes changes of grammar one paragraph at a time, and VisionClaw
keeps only those whose words are in the paragraph and that bring in no name, number or not. Names, addresses, numbers and
British spellings are left alone and said.

## Which files does the VisionClaw chat read in a folder
Word, Excel, PowerPoint, LibreOffice, PDF, text, Markdown, CSV and web page files, EPUB books and e-mails saved as files,
at most 40 at a time; pictures, zip files and other kinds are said and left out, and hidden files and lock files are
passed over. Subfolders only when you say so.

## How do I read an EPUB book in the VisionClaw chat, chapter by chapter
Attach the book with Control+O, then say list the chapters, read chapter 3, read the next chapter or go back a chapter.
A chapter is read aloud in pieces; say next for the next piece. Chapter 3 is the chapter whose title names the number 3,
else the third after the cover and the contents. Ask who wrote it, or ask about it and summarize it as any document. A
book locked with DRM is not read.

## Where was I in a book, and how does the VisionClaw chat keep my place
Your place is kept by itself as a book is read aloud. Say where was I, or continue reading, in any later chat; continue
reading and the book's name finds it in your own folders and attaches it. Say which books have you kept my place in,
forget my place in this book, or forget all my places. The places are kept in one file of VisionClaw's data,
bookplaces.json, with only the book's file name, size and fingerprint, where you were and the day, never its words.

## Can the VisionClaw chat read an e-mail file or the list of a zip file
Yes. Attach an e-mail saved as a file, ending in eml, and say who is this email from, when was it sent, list the
attachments, or ask what it says. Attachments are listed, never opened: save one from your e-mail program and attach it.
Attach a zip file and say what's in the zip, how many files are in it, is there a PDF in the zip, or what's the biggest
file in it. Nothing in a zip is unpacked; to unpack it, use Extract All in File Explorer.

## How do I translate a document into another language with the VisionClaw chat
Attach the document and say translate this document into Spanish, or translate it into French right after attaching it;
or say translate report.docx into German, translate pages 2 to 4 of the PDF into English, or translate it as a text file
called Lettera. VisionClaw asks once, then the model translates it a part at a time, and a new file such as Report
(Spanish).docx is written beside the original, never over a file; the original is never changed. Say open it to
open it, and undo that to move it to the Recycle Bin.

## What does the VisionClaw chat check in a translation
Each part's numbers, keys such as Control+S, web and mail addresses, file names and names of people and places are held
against the original; where they do not hold, the model is asked once more, and what is still wrong is listed at the end
of the new file under Parts to check. A part the model did not translate keeps the original's words. The checks do not
find a wrong meaning: a translation by a model needs checking before you rely on it. Pictures, notes and comments are left
out, and one language is translated at a time.

## How do I study a document with flash cards or a quiz in the VisionClaw chat
Attach the document and say quiz me on this document, make flash cards from the PDF, ask me 5 questions about chapter 2
or quiz me on osmosis. The questions are made from the document's own sentences and asked one at a time; type the answer
in your own words, or say skip, give me a hint, I don't know, say the question again, how am I doing or stop the quiz.
Afterwards say quiz me on the ones I missed, or save the questions as a Word document; nothing is kept unless you save it.

## How does the VisionClaw chat check an answer in study mode
A number, also said in words, a key as people say it, a name and the document's own words are checked by VisionClaw
itself. Only an answer in other words is put to the model, which says whether it means the same, said as the model's.
Each answer is followed by what the document says and where. Say count it as right where you think it was judged wrongly.

## How do I describe a folder of photos in the VisionClaw chat
Say describe the photos in my Holiday folder, describe the photos in this folder (the folder you were in in File Explorer
when you opened the chat), describe my photos, or describe these pictures for the pictures you attached. The model chosen for
the chat describes each photo, one at a time, with the words OCR read in it and when it was taken. Escape stops and keeps
what was described.

## How do I find a photo by what it shows in the VisionClaw chat
After the photos were described, say find the one with the dog, or which photo has a cake in it. VisionClaw looks in the
captions itself, also with words that mean the same, and asks the model only where it finds none, saying so. It never finds
a person by who they are. Say save the captions as a Word document to keep them: no photo file is ever changed.

## How do I put the VisionClaw chat's answer into my email or a document
Go to the place where the text should go, press NVDA+Alt+Q, ask for the answer, then say put that in my email, type that
where I was, or paste your answer into Word. VisionClaw goes to that program and types the answer as plain text, after a
question that is asked every time, then comes back to the chat. Say put the first paragraph in my email for a part. It
never presses Send, and Control+Z in that program takes the typing back.

## How do I continue in the VisionClaw chat from a description or from the Ask window
In the description window (a describe command pressed twice) or in the Ask VisionClaw window, press Alt+U, Continue in chat.
The described picture, its description and your questions about it, or your last request and its answer, are then in the chat,
and you ask on in the Message box.
