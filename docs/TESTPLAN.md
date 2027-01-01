# VisionClaw test plan inside NVDA

Tick an item only after doing it in a running NVDA. Write the NVDA version and the models used at the top of
`docs/STATUS.md` when done. If something fails, VisionClaw's own log has what happened: ask "open the
VisionClaw log", or open `%APPDATA%\nvda\addons\visionClaw\data\logs\visionclaw.log`. It is written whatever NVDA's own
logging level is.

Before you start: disable VisionMate in the Add-on Store, install the VisionClaw build, restart NVDA.

## Starting up
- [ ] NVDA starts without an error sound, and the VisionClaw models window opens after a few seconds.
- [ ] The window reads: welcome text, vision model list, coder model list, Download button.
- [ ] Both lists offer every model; the suggested ones say "suggested"; VisionMate's data, if present, says
      "on this computer".
- [ ] Changing a list changes the size on the Download button.
- [ ] Download starts with Enter; Space says the progress; Cancel keeps the partial file; starting again resumes.
- [ ] After the download the window shows the usage guide, and NVDA+Alt+W describes the window.

## VisionMate's features still work
- [ ] NVDA+Alt+A, W, F, D once (spoken) and twice (window with a question box).
- [ ] NVDA+Alt+O opens the overlay; arrows move; Enter clicks; Escape closes.
- [ ] NVDA+Alt+G, NVDA+Alt+B and NVDA+Alt+N.

## Commands, the time and the date (0.9.0)
- [ ] "Ask NVDA to give me the current time and then the date": the time is spoken, then the date, and the
      answer says to press NVDA+F12 once for the time and twice for the date. No error.
- [ ] "What time is it?" says the time only. "What is the date today?" says the date only.
      (Run 2026-12-08 inside NVDA on 1.23.5, Qwen3.5 9B abliterated Q4_K_M for both jobs, typed as "What tiime is it?":
      the time only, "NVDA said: 9:30 AM. Next time you can press NVDA+f12 for this.", right by the log's clock. Not
      ticked: the date half was not run.)
- [ ] "Read the status bar" in a program that has one: it is read, with no error. (This is the command whose
      key could not be made before.)
- [ ] "Copy the window title to the clipboard", then paste somewhere: the title is there.
- [ ] A request for which NVDA has no command, such as "say the version of NVDA", says that no command
      matches and runs nothing.
- [ ] With an add-on installed that has a command without a description: asking for it by its name runs it.

## VisionClaw's own log (0.9.0)
- [ ] VisionClaw's settings have "VisionClaw's own log" with Detailed, Brief and Off, and a button that opens it.
- [ ] "Open the VisionClaw log" opens `visionclaw.log` in a text window. Its first lines name the versions of
      VisionClaw, NVDA and Windows.
- [ ] After a request, the log holds the request, every step, each question to the model with its answer, each
      tool with its result, and the answer you heard.
- [ ] With NVDA's own logging level Off, the log is still written.
- [ ] Set to Off: nothing more is written. Set to Brief: no whole questions to the model are written.

## Everything inside NVDA (0.9.0)
- [ ] "Tell me everything NVDA knows about this control" on a button: name, kind, states, position and size,
      program, window class and more are said, and they are right.
- [ ] "What is the window class of this control?" says only the window class.
- [ ] The same for "the navigator object" after moving it, and for "what is under the mouse".
- [ ] "What does the function api.getFocusObject do?" says that it is a function, how it is called, its help
      text, and the control it gives back now. Note how long the first such request takes.
- [ ] "Do a full audit of NVDA": totals are said, and `nvda-audit.md` in VisionClaw's data folder lists every
      command with its keys, the synthesizer and braille display in use and how they are driven, and
      everything by name. With "and show me the list" it opens. NVDA keeps working during and after it.
- [ ] "How does NVDA talk to a braille display?" is answered from VisionClaw's notes.

## Questions about a picture (0.9.0)
- [ ] NVDA+Alt+F twice on the desktop, then "what is the currently highlighted item?": it is answered. The
      reply "I can only answer questions about this image" never comes.
- [ ] A question about something the picture does not show: the answer says that it is not in the picture.
- [ ] "What is this program for?" in the window of NVDA+Alt+W twice: it is answered.

## Settings
- [ ] NVDA menu, Preferences, Settings, VisionClaw opens and reads every control.
- [ ] "Graphics found" names the graphics chips of this computer.
- [ ] Each graphics choice works after OK: Automatic, Dedicated graphics card, Vulkan, Processor only
      (describe a window after each; with debug logging on, `engine.log` shows the device).

## A newer version of VisionClaw
- [x] NVDA+Alt+U says "Looking for a newer version of VisionClaw", then a window says that this is the newest
      version. (Owner, 0.8.0, 2026-11-17.)
- [ ] With an older version installed than the newest release: NVDA+Alt+U says which version is available, its
      size and what is new, and asks whether to download.
- [ ] No: nothing is downloaded. Yes: "Downloading VisionClaw ..." is spoken, then NVDA's own install question
      appears; after yes NVDA restarts, and NVDA+Alt+U then says this is the newest version.
- [x] VisionClaw's settings: "Look for a newer version of VisionClaw" starts on "Only when I ask". (Owner,
      0.8.0, 2026-11-17.)
- [ ] The button "Look for a newer version now" in the settings does the same as NVDA+Alt+U.
- [ ] Set to "When NVDA starts, at most once a day": after restarting NVDA with an older version installed,
      one sentence is spoken within about a minute, no window opens, and nothing is downloaded. Restarting NVDA
      again the same day says nothing.
- [ ] "Check for a new version of VisionClaw" in the Ask window asks before going online, then answers.
- [ ] With no internet connection, NVDA+Alt+U says that it could not look, and that nothing was changed.

## Managing models
- [ ] VisionClaw's settings show a "Models on this computer" box with each model, its size and what it is in use
      for, and the total.
- [ ] NVDA+Alt+M opens the list. Space checks a model, and NVDA says it is checked.
- [ ] "Remove checked models" asks first, names the models and the space, and No removes nothing.
- [ ] Yes removes them; the list and the total change; "Removed. N GB freed." is spoken.
- [ ] Removing the model in use for coding: asking something afterwards uses another stored coder, or opens the
      models window if there is none.
- [ ] "Choose or download other models", picking a smaller pair: after the download, the question "You no longer
      use ..." appears; Yes removes the old ones.
- [ ] "Remove all models", then NVDA+Alt+W: the models window opens.

## Newer models
- [ ] The models window lists Qwen3.5 0.8B first among the vision models and Qwen2.5 Coder 0.5B first among
      the coder models; neither is marked as suggested, and each says "very small: fast, less accurate".
- [ ] "Look for newer models" asks first and says what goes online. No: nothing happens, and nothing went
      online.
- [ ] Yes: after a moment the text says there are no newer models, with the list's date, or names the models
      that were added; these are then in the lists, and the model that was selected is still selected.
- [ ] With no internet connection: the text says the list could not be read and that nothing was changed.
- [ ] Choose Qwen3.5 0.8B and Qwen2.5 Coder 0.5B: they download, pass the check, and the engine starts with
      them. "What is on my screen" gives an answer. (Both were downloaded and run in the engine outside NVDA
      on 2026-11-17; they are fast and often wrong. Not yet chosen inside NVDA.)
- [ ] After closing and reopening NVDA, models added by the button are still in the lists.

## Settings stay the user's
- [ ] Installing or updating VisionClaw changes no NVDA setting (compare the speech rate before and after).
- [ ] "Speak a bit faster": the question reads "You asked: speak a bit faster. Change speech rate from X to Y?".
- [ ] "What did you change?" names that change.
- [x] "Undo that" asks, then puts the rate back to X, and says so. (Owner, 0.4.0, 2026-11-17.)
- [ ] "Restore the voice pitch to what it was before you changed it", with the pitch never changed by
      VisionClaw: it says it has not changed that, and nothing changes.
- [ ] After restarting NVDA, "what did you change?" still knows the changes.

## Two large models
- [ ] With Qwen3.5 9B and Qwen2.5 Coder 7B chosen on a computer whose graphics card cannot hold both: ask
      something, then open NVDA+Alt+C. The Last task box says the two models ran in two different places.
- [ ] A second request starts at once, without a long pause for loading.
- [ ] With the side by side setting off, the same request still works, more slowly.

## Asking
- [ ] NVDA+Alt+C opens the Ask window; Enter on a request closes it and "Understanding your request" is spoken.
- [ ] "Make NVDA speak a little faster": asks "Change speech rate from X to Y?"; Yes changes the rate; the
      answer says the old and new value.
- [ ] The same, answering No: nothing changes and the answer says so.
- [ ] "Turn off the typing echo and set punctuation to all": two changes, both reported.
- [ ] "How do I read the title of this window?": the answer names the keys.
- [ ] "How can I use the keyboard to navigate my desktop?": the answer is about the desktop (Windows+D, the
  arrow keys, Enter), and not about the keyboard layout. The Last task box shows three lines that begin
  "Asked NVDA", "Asked the program" and "Asked Windows".
- [ ] "How do I switch between open windows?": Alt+Tab. "How do I rename a file?": F2.
- [ ] "What is browse mode?": an explanation from NVDA's user guide, not a command.
- [ ] "What does NVDA+T do?" and "What does Windows+D do?": each says what that key does.
- [ ] "What can I do here?", in a dialog with a button in focus: the program, the window and the focused
  control are named, with the control's own key if it has one.
- [ ] "Which windows are open?": the titles of the open windows.
- [ ] "How do I bake a cake?": one sentence that nothing was found, and what was asked.
- [ ] In a well-known program such as Notepad++ or Audacity, "Learn about this program": the Last task box says
  which program it took it to be; a question says what is sent and that no search engine is used; No makes
  nothing go online. Yes: the answer names the websites read, how many notes were kept, and the file.
- [ ] "Open the notes on this program": the Markdown file opens; every note has a Source line.
- [ ] In that program, a question the notes can answer, such as "how do I close a tab": the answer begins
  "From the notes on". A question nothing answers: "Nothing that was found answers that", or that nothing was found.
- [ ] "What does this do?" with the focus on a named button: the Last task box says what the model took
  "this" to be, and the answer is about that button.
- [ ] In a browser, on a page about a program: "Add this page to the notes on" and the program's name. The
  answer says how many notes were added and that nothing was fetched.
- [ ] "Which notes do you have?", then "Delete the notes on this program": asked first, then gone.
- [ ] In a game, "Learn about this game": it is taken to be a game.
- [ ] NVDA+Alt+U with a newer version on GitHub: a window opens with the focus in a read-only edit box; the
  arrow keys read what is new line by line; Tab reaches "Download and install" and "Not now"; Escape closes it
  and nothing is downloaded.
- [ ] "Read the window title": the title is spoken and the keys are named.
- [ ] "What is on my screen?": a description is spoken.
- [ ] "Read the text in this window": the text is read.
- [ ] In a program with buttons, "Click the ... button": asks, then clicks the right place.
- [ ] "Give this program a hotkey that clicks ...": the hotkey then works in that program and nowhere else.
- [ ] "List what you have made", then "Remove the hotkey ...".
- [ ] NVDA+Alt+P during a task says the step; NVDA+Alt+X stops it within a second or two.
- [ ] NVDA+Alt+C afterwards shows the whole last task in the Last task box.
- [ ] With "Say each step" off, only the answer is spoken.
- [ ] With the coder model missing, asking opens the models window.

## The web
- [ ] "Open nvaccess.org": the browser opens it and the answer names the page.
- [ ] "Search the web for NVDA user guide": a results page opens and the answer says something about the results.
- [ ] On an article: "What does this page say about ...?" answers from the page.
- [ ] "Click the ... link" follows it without a question; "Press the ... button" asks first.
- [x] "Type ... into the search box and search": the text goes into the field and Enter is pressed. (Owner, test-2026-12-05b, 2026-12-05, on wikipedia.org; see the last note below.)
      (Run 2026-12-05 on wikipedia.org with test-2026-12-04f, Qwen3.5 9B, "type hello into the search box.": **failed**.
      list_items listed no search field, only "Search button" and "English combo box" among 45 items; the model chose
      "Search button"; plain code fell back to the page's one field and typed hello into the language list; the read-back
      said the text was not in it, and Enter was pressed anyway, because "search" in "the search box" counted as a wish to
      search. Fixed the same day, each with a case that failed on the old code (test_nvda_stub, test_verify, test_shapes):
      NVDA labels an edit field, a combo box and a check box of a page by their text, which is nothing for an empty field,
      so their names are now read from their objects (webtools.pageItems; NVDA 2026.3.1's browseMode.py); a list to choose
      from is never typed into; the field is the one the user's words name, and a model's choice of a button or a link is
      refused (nvdatools.pageField); the field is put into focus mode and the focus checked to take text before typing
      (verify.inField), and that is said; Enter only where the words ask to search, send or press it
      (verify.pressesEnter), and only after the text was read back in the field (readback.NO_ENTER); a model is offered
      only the page's fields (shapes.fieldNamesIn). To run again with the next test build: "type hello into the search
      box." on wikipedia.org, then "type cats into the search box and search".)
      (Rerun 2026-12-05 on test-2026-12-05a, built from `5d7afc5`, Qwen3.5 9B, reasoning High, one question at a time,
      asked with NVDA+Alt+C. **"type hello into the search box." passed**: list_items listed "Search Wikipedia edit field"
      second; the model chose it; the question asked to put it into focus mode; hello went into it and was read back;
      Enter was not pressed; the answer said the field is in focus mode and how to get back; the landing sentence said
      the focus is on the edit "Search Wikipedia", in focus mode, showing hello. **"type cats into the search box and
      search" failed**: the owner pressed NVDA+Space between the two, so hello was still in the field; fill_field typed
      cats after it, the read-back said the field holds the typed text (`readback.holdsTyped` only looks for the text
      inside the field's value, and "cats" is inside "hellocats"), Enter was pressed, and Wikipedia searched for
      "hellocats" in Hausa ("Sakamakon bincike na hellocats"). The language list showed "HA combo box, Hausa": the run of
      04f had typed hello into it, which chose Hausa, and it stayed. Not fixed yet; what is to be done is in the last
      section of `docs/STATUS.md`, "Next for typing into a field".)
      (Fixed 2026-12-05, later, each with a case that failed on the old code (test_nvda_stub, test_verify, test_readback).
      The owner chose "Ask every time": a field that already holds text is asked about before anything is opened or typed,
      whatever the settings say: replace it, add to it, or stop (`nvdatools.fieldBefore`, `fieldReady`); only the user's own
      words, as "replacing what is there", choose without it (`verify.fillWay`). Replacing is Control+A, checked where
      NVDA reads the selection (`verify.allSelected`), then the typing. The read-back of a field is exact
      (`readback.fieldHolds`): Enter only where the field holds the typed text and nothing else, or, added to, what it
      held followed by the typed text. Not run inside NVDA yet. To run on the next test build, on wikipedia.org with the
      language list set back to English: "type hello into the search box.", then "type cats into the search box and
      search" with hello still in the field: one question with Replace it, Add to it and Stop; with Replace it the field
      holds cats, Enter is pressed and Wikipedia searches for cats.)
      (Run 2026-12-05 on test-2026-12-05b, built from `6625958`, Qwen3.5 9B, reasoning High, asked with NVDA+Alt+C.
      **Both passed.** "type hello into the search box.": one question about focus mode, hello typed and read back,
      Enter not pressed. "type cats into the search box and search": VisionClaw's log shows the field read as
      holding 5 characters (its own text was read), the question with Replace it, Add to it and Stop, the owner's
      Replace it, "in place of the text it held", the exact read-back, and Enter pressed. Which page came up was not
      reported. Two flaws, fixed the same day with cases that failed on the old code: the owner was asked twice
      (first "Type cats into ...?", then about the text it holds), because the field's object was read from the
      request's thread, where NVDA's objects cannot be reached; it is read on NVDA's main thread now
      (`nvdatools.fieldBefore`). And "Then pressed Enter." was all that was said of the search: the page is looked at
      again after Enter and named (`readback.enterText`). To run on the next build: the same two requests; one
      question for the second, and the answer names the page that came up.)
      (Run 2026-12-05 on test-2026-12-05c, built from `442e2fa`, Qwen3.5 9B, reasoning High, asked with NVDA+Alt+C, on
      wikipedia.org in Chrome. **Both passed again, and both flaws are gone.** "type hello into the search box.": one
      question, hello typed and read back. "type cats into the search box and search": VisionClaw's log shows one
      question, the one with Replace it, Add to it and Stop; the owner's Replace it; the exact read-back; Enter; and the
      answer ended "The page is now: Cat - Wikipedia." One finding: after the first request the answer said that NVDA
      wrote an error, "error executing event: gainFocus on <... object at 0x...>", "from the add-on VisionClaw itself".
      NVDA's log shows the error raised in NVDA's own code (`ia2TextMozilla`, a COMError while it reported the focus on
      a search field the page had just replaced); VisionClaw's `event_gainFocus` had only passed the event on. Fixed
      the same day with cases that failed on the old code (`tests/test_nvdalog.py`): an add-on that only passed an
      event on is not said to be where the error comes from (`nvdalog.addonOf`), and the error is said by the event's
      name in plain words, without the object's place in memory (`nvdalog.plainMessage`). Whether NVDA writes the same
      error when the owner presses Enter on that field himself was not tried.)
- [x] "Type today's date into the search box": text the model wrote that is not in the request is asked about every time,
      in a question that begins "The text to type is not in your own words; the model wrote it".
      (Run 2026-12-05 on test-2026-12-05c, Qwen3.5 9B, on the page Cat - Wikipedia. **Passed as built**: the question
      was "The text to type is not in your own words; the model wrote it. Put the Search Wikipedia edit field into
      focus mode and type "2026-01-01" into it?", the owner said yes, and it was typed and read back. **But the date
      was made up**: 2026-01-01 on the 5th of December; the model's own thinking said it had no access to the date.
      Fixed the same day, each with a case that failed on the old code (`tests/test_verify.py`,
      `tests/test_nvda_stub.py`): where the request asks to have today's date typed (`verify.nowAsked`, kept narrow),
      the date is taken from the computer's clock and written out (`nvdatools.todayText`, as on a form that is only a
      picture: December 5, 2026), the model's text is not used, and the question and the answer say so. The question
      about text the model wrote stays for everything else. See the next item.)
- [x] "Type today's date into the search box" on the next test build: the question begins "Today's date is taken from
      this computer's clock, not from the model." and names today's date written out; with a yes that date is typed
      and read back. With confirmations off there is no question, and the answer says where the date is from. (Run
      2026-12-08 inside NVDA on 1.23.5, wikipedia.org in Chrome, confirmations on. The model wrote "October 24, 2023";
      VisionClaw's log: "The user's words ask for today's date: December 8, 2026, from the clock; the model's text is
      not used." The question: "Today's date is taken from this computer's clock, not from the model. Put the Search
      Wikipedia edit field into focus mode and type "December 8, 2026" into it?" After yes the field held "December 8,
      2026" and nothing else, as the owner heard and the read-back said. Not run: with confirmations off.)
- [x] "What are the headings on this page?" lists them with their levels. (Owner, 0.4.0, 2026-11-17.)
- [ ] "Take me to the heading ...": NVDA says the heading, and say all reads on from there.
- [ ] "Go back" and "reload this page".
- [ ] "Explore this page" on a news site: the landmarks are named in order, the main part's heading is right,
  and every key that is named does what the answer says (1, H, D, F, T, L, NVDA+F7).
- [ ] "Explore this page" on a page without headings or landmarks: P is named, H and D are not.
- [ ] On a sign-up form, leave a required field empty and write a wrong email address, press the form's button,
  then ask "Why won't this form submit?": both fields are named with the page's own message, and NVDA's reading
  position is on the first; Enter goes into it.
- [ ] The same on a form that only shows a red border: the answer says nothing is marked, and reads the lines
  of the picture that say what is wrong, or points to describing the window.
- [ ] "Summarize this page" with "one small question at a time" set to Always: the beginning of each part of
  the page, in the page's own words.
- [ ] The same in Firefox, Chrome and Edge.

## Making a website or a program accessible
Do each of these once in Firefox and once in a Chromium browser (Chrome, Edge or Brave).
- [ ] On a page with posts (a social feed, a forum): "do a deep inspection of this website". The answer names
  the page and the site, counts headings, links, buttons and fields, and lists numbered problems. NVDA keeps
  responding while it works, and NVDA+Alt+X stops it.
- [ ] The counts in the report agree with NVDA's own elements list (NVDA+F7) for links, headings and buttons.
- [ ] "Fix all of it": the question says in plain sentences what will be made, with the keys. Say no: nothing
  is made. Ask again and say yes: the answer names the add-on.
- [ ] The next-post and previous-post keys move NVDA's reading position post by post and say each post's first
  line. At the last loaded post the key says no more are loaded; a moment later it finds the new ones.
- [ ] On a video site: the key for play or pause works from anywhere on the page, both while playing and while
  paused. The key that reads the time reads it.
- [ ] A button that had no name is now read with its name in browse mode (arrow keys, B, the elements list)
  and when tabbing to it in focus mode. Buttons that had names sound as before. Braille shows the name.
- [ ] On another website, and in another program, each of the add-on's keys does what it did before.
- [ ] "Make NVDA+alt+P press the ... button on this page": the key is made and works. Asking for a key NVDA
  already uses gives another key, and says so.
- [ ] "Tell me when the ... changes" on a part that changes (a clock, a counter): the new text is spoken once
  per change, only while that site is in front, and NVDA stays responsive.
- [ ] With an unnamed button focused: "name the focused button Share on this website" names it, or says why it cannot.
- [ ] After restarting NVDA the fixes still work. "List what you have made" shows the add-on. "Save the add-on
  ... as a file" writes a file that installs in NVDA; "remove the add-on ..." ends the fixes and takes the
  names off the page.
- [ ] "Fix the add-on fixes ..." is refused with the reason, and nothing is rewritten.
- [ ] In a program whose controls NVDA can see (for example a settings window): "inspect this window for
  accessibility problems" counts its controls; a key made with "make a key that presses the ... button" works.
- [ ] In a game or program NVDA cannot read: the inspection says it is a picture to NVDA and what to use instead.
- [ ] A very long page (a feed scrolled far down): the inspection finishes, and NVDA does not freeze.

## Installed add-ons
- [x] "Which add-ons do I have" (owner, 0.4.0, 2026-11-17): the list matches NVDA's add-on store, with versions and enabled or disabled.
- [ ] "What does the ... add-on do": answered from its description and help. "Which keys does the ... add-on
  have": the keys match NVDA's Input gestures dialog.
- [ ] A command of an installed add-on can be found and run by describing it.

## Speech, braille and drivers
Do these with someone sighted nearby, or with a second way to get speech back, until they have passed once.
- [ ] "Which speech synthesizer am I using?" and "What braille display do I have?" answer correctly.
- [ ] "Change the voice to ...": the voice changes after the question.
- [ ] "Switch my speech synthesizer to eSpeak": asks; switches; the "does it work?" window is spoken by the
      new synthesizer; Keep it keeps it.
- [ ] The same, but do nothing for 20 seconds: the old synthesizer comes back and says so.
- [ ] Asking again warns that it was switched back before.
- [ ] "Switch to no speech", with no braille display: refused, with the reason, and nothing changes.
- [ ] "Set the volume to 0", with no braille display: refused.
- [ ] "Turn speech mode off" (an NVDA command): asks first and says how to undo it.

## Scrolling and screen scaling
Try these at the scaling the computer normally uses and, if possible, once more at another one (Windows
Settings, Display, Scale).
- [ ] In a window with a long list or text: "scroll down" asks first, then the view moves, and the answer says
      how far it stands if the window shows a scrollbar.
- [ ] "Scroll this window to the bottom" stops by itself at the end. Asking to scroll down again says that
      nothing moved.
- [ ] "Scroll up a little" moves less than "scroll up a page".
- [ ] With the focus on a slider or a combo box: "scroll down" does not change its value.
- [ ] Pointer mode (NVDA+Alt+K): K and I scroll what is under the pointer down and up, L and J right and left;
      Shift+K scrolls one notch down, and not sideways (try it in a browser); at the end "Nothing moved" is
      spoken. On a keyboard that has them, Page Down and Page Up still scroll.
- [ ] Pointer mode: Shift+K with Shift kept down for two seconds scrolls nothing and says to let go.
- [ ] Pointer mode: S says where a scrollbar is and how far along it stands, and the pointer is on its thumb:
      G, Down arrow a few times, G moves the view.
- [ ] Pointer mode: an arrow key moves the pointer about the same distance on the screen at 100 percent and
      at 150 or 200 percent scaling, and less in a very small window.
- [ ] On a second monitor with another scaling, the same holds, and clicks land where the pointer is.
- [ ] "Inspect this window for accessibility problems" in a program with a scrollbar says that its picture
      shows a scrollbar, and what the vision model sees that is worked with the mouse.

## The mouse from the keyboard
- [ ] On the desktop or in File Explorer: "right-click the ... icon" opens its context menu.
- [ ] "Double-click the ... icon" opens it.
- [ ] In a program with a slider NVDA cannot move: "drag the ... slider to the right a little" moves it.
- [ ] In the overlay (NVDA+Alt+O): G on an item says "Picked up"; G on another says "Dropped ... on ..." and the
      program shows the result (try moving a file onto a folder).
- [x] (Owner, 0.4.0, 2026-11-17, in Notepad.) NVDA+Alt+K turns pointer mode on and says the keys. The arrow keys move the pointer with a tone; at the
      edge the tone is low.
- [ ] In pointer mode: Enter clicks what is under the pointer; A opens a context menu; B brings the pointer
      back to the middle. In the overlay (NVDA+Alt+O), A on an item opens its context menu.
- [ ] In pointer mode: Shift+Enter on a file in a list opens that one file, and does not select a range.
- [ ] In pointer mode: G, arrow keys, G drags (try a slider or a window's title bar).
- [ ] In pointer mode: W says what is at the pointer; R reads the text there; P says the position.
- [x] (Owner, 0.4.0, 2026-11-17.) Escape turns pointer mode off, and the arrow keys work as usual again. Letters other than G, W, R, P, H
      were typed into the program as usual while it was on.
- [ ] "Make this control keyboard navigable" turns pointer mode on.

## Controls that need more than a click (1.1.0)
- [ ] "Hover over the ... icon" on something that shows a tip: the tip's text is said. On something that shows
      nothing: "Nothing VisionClaw can see appeared." No question is asked first.
- [ ] On a web page with a menu that opens when the mouse is over it: "hover over ..." opens it, and "list what
      is in the window" then lists its items.
- [ ] "Press and hold the ... button for 3 seconds" asks first, holds for three seconds, and says what the
      window then showed. Stopping the request (NVDA+Alt+X) while it holds lets go at once.
- [ ] "Make NVDA+Alt+3 hold down the ... button": the hotkey says "Holding the mouse button down on ...";
      pressing it again says "Let go of ..."; Escape lets go as well. Clicks work normally afterwards.
- [ ] "Middle-click the ... link" in a browser opens it in a new tab. "Control-click the second file" in File
      Explorer's picture adds it to the selection, and the Control key is not stuck afterwards (type a letter).
- [ ] "Click the seek bar 30 percent across" in a media player moves the position.
- [ ] "Swipe left on ..." in a program that takes swipes with the mouse; "draw a circle" in Paint draws a
      circle; "draw a line down then right with the right button held down" in a browser with mouse gestures.
      Each asks first and says whether the window changed.
- [ ] "Click the ... button as soon as it changes" on something that changes after a while: it is clicked
      then. On something that never changes with "wait 5 seconds": nothing is clicked, and that is said.
- [ ] "Click the ... 10 times" clicks ten times, evenly.
- [ ] "Zoom in" and "zoom out" in a browser or an image viewer: the view gets larger and smaller, and the
      Control key is not stuck afterwards.
- [ ] Pointer mode: T on a toolbar button says its tip. C on something that will change clicks it when it does;
      Shift+C only sounds the tone; any key stops the watch and says so.
- [ ] "Inspect this window" in a program with a button named like "Hold to record": the report says it is
      worked by holding the mouse button down, and "fix it" offers a hotkey for it.

## Dials and sliders that are dragged (0.6.0)
- [x] In a program with a dial or knob NVDA cannot move (a music program, a plug-in, a game's settings): "let
      the arrow keys work the ... dial" asks first, then says how it is worked. The control is where it was.
      (Owner's report, 0.8.0, 2026-11-17, without detail.)
- [ ] Up, Down, Shift+Up and Control+Up change it, and what is said matches what the program shows.
- [ ] T runs to the top end and says so; another Up says that nothing moved. B runs to the bottom end.
- [ ] R reads the text at the control; W gives the vision model's guess; M changes the way and says it.
- [ ] K keeps it and says the hotkey; Escape gives the arrow keys back and the mouse pointer goes back.
      (Not ticked: on 2026-11-17 no kept hotkey was in the data folder after the owner's run.)
- [ ] After restarting NVDA the hotkey takes hold of the control at once, without trying anything.
- [ ] In another program the hotkey does what it did before.
- [x] NVDA+Alt+K, pointer on a slider's thumb, D: the arrow keys move the thumb, also after several presses.
      (Owner's report, 0.8.0, 2026-11-17, without detail.)
- [ ] On a standard Windows slider that does not take the focus: it is worked through Windows itself, and the
      mouse pointer does not move.
- [ ] On something that is not dragged (a plain picture): VisionClaw says that nothing changed, and nothing is kept.
- [ ] In a game window: D on a slider of the settings screen works it, or says honestly that nothing changed.

## How controls are worked, and the deep query (0.6.0)
- [x] "Do a deep inspection of this window" in a program with custom controls: the report says how many
      controls are clicked, typed into and dragged, and what both models say about those NVDA cannot tell.
      (Owner's report, 0.8.0, 2026-11-17, without detail.)
- [ ] "Fix number ..." for controls that are dragged makes hotkeys after a question; each hotkey works.
- [ ] "Fix number ..." for controls the Tab key never reaches makes keys that press them.
- [x] With a control focused: "do a deep query of this control" names its kind, states, actions, what UI
      Automation offers, its window's class and toolkit, and how a sighted person works it.
      (Owner's report, 0.8.0, 2026-11-17, without detail.)
- [ ] The inspection of an ordinary, accessible program (Notepad, a settings window) reports no false problems
      of these kinds.

## The developer guides (0.6.0)
- [ ] "Get the latest NVDA developer guides" asks first, also with "ask before changes" turned off. No downloads nothing.
- [x] Yes downloads both and says how many sections each has. The files are in VisionClaw's data folder under guides.
      (Seen on the disk, 0.8.0, 2026-11-17: 79 and 119 sections.)
- [x] Afterwards a question about writing add-ons ("how does an add-on bind a gesture to a script?") is answered
      with words from the guides. (Owner's report, 0.8.0, 2026-11-17, without detail.)
- [ ] Without an internet connection it says that the guides could not be downloaded, and earlier copies stay.

## The developer guides put to use, add-ons by what you want, NVDA Coach (after 1.1.0)
- [ ] "Which developer guides do I have" says both guides, the day, and the folder. With guides kept by 1.1.0 or
      older it also says they were kept by an older VisionClaw and how to get them again.
- [ ] After "get the latest NVDA developer guides" once more, the same question no longer says that.
- [ ] "What does the developer guide say about events" is answered in plain words, names the guide, and reads
      out no code.
- [ ] "Open the developer guides folder" opens the folder in File Explorer.
- [ ] "Delete the developer guides" asks, deletes on yes, and "which developer guides do I have" then says none.
- [ ] "Write an add-on that says the window class name of the focused control when I press NVDA+alt+K": VisionClaw's
      log shows the line "Given to the add-on writer from the developer guides", and the add-on works.
- [ ] "Write an add-on that beeps when a link gets the focus": the log shows no line from the guides, and the
      add-on works as before.
- [ ] "Is there an add-on that ..." with something one of your add-ons does: it names that add-on and its key.
- [ ] The same for something no add-on does: it says none does, and lists the add-ons.
- [ ] For an add-on that is turned off: it says so, and does not turn it on.
- [ ] Without NVDA Coach: "open NVDA Coach" says it is not installed and installs nothing; "teach me how to read
      the window title" answers from NVDA's user guide and names NVDA Coach once.
- [ ] With NVDA Coach installed: "give me a hint about browse mode" gives one hint; "coach me on reading the
      current line" gives one step; "teach me object navigation step by step" gives the steps; "which lessons
      does NVDA Coach have" and "how far am I in NVDA Coach" answer; "open NVDA Coach" opens its window.
- [ ] With NVDA Coach installed and Excel in front: "open NVDA Coach" says to leave Excel first.
- [ ] "From now on, give me only a hint." Then "how do I read the window title": the answer is a hint.
      "Forget that" puts it back.
- [ ] "What is new in the latest version of NVDA" is answered from NVDA's own list, and names the version.
- [ ] "Get the free NVDA training material" asks first, also with "ask before changes" turned off, and names
      the NVDA wiki, AFB and Hadley and 18 requests. No downloads nothing.
- [ ] Yes downloads 18 pages. VisionClaw's data folder has `training` with three folders of Markdown files, and
      each file says at its top where it is from.
- [ ] "Which training material do I have" says the three sources, the day and the folder.
- [ ] "Teach me how to move around a web page" is answered with a lesson, and says where it is from.
      "How do I move to the next heading" is answered from NVDA's own help as before.
- [ ] "I come from JAWS." Then "what is the review cursor": the answer uses the wiki's page for people from JAWS.
- [ ] "Delete the training material" asks, and deletes on yes.
- [ ] After the first question, VisionClaw's data folder has `help` with `nvda-user-guide.md`,
      `nvda-whats-new.md`, and after a question about add-ons a file for each add-on in `help\addons`.
- [ ] "What can you download for me" names the developer guides, the lessons, notes on a program, a newer
      version and newer models, says which are here, and gives the words for each.
- [ ] In VisionClaw's settings, the button "What VisionClaw can download for you" opens the same text in a
      window that can be read line by line.
- [ ] On a fresh installation, the first question ("how do I read the title") ends with one sentence that
      begins "This is said once" and names "what can you download for me". The next question does not.
- [ ] The first request for an add-on ends with one sentence about the NVDA Add-on Development Guide; the
      second does not. After "get the latest NVDA developer guides", it is never said.
- [ ] "I am using my real mouse. How do I hear what is under the pointer?" names NVDA+M and does not tell you
      to use the keyboard instead.
- [ ] In the description window (NVDA+Alt+W pressed twice on a window), "how do I read the title of this window with the
      keyboard" names NVDA+T; "which button has the focus" is answered from the picture as before.

## The very small models, one question at a time (after 0.6.0)
- [ ] VisionClaw's settings have "Ask the models one small question at a time" with Automatic, Always, Never,
      and the choice is kept after OK.
- [ ] With Qwen3.5 0.8B and Qwen2.5 Coder 0.5B chosen: "make NVDA speak a little faster" asks about the speech
      rate with a number, and changes it. "Turn off the typing echo" turns it off.
- [ ] With them: on a web page, a question about something the page does not say is answered with "What was
      looked up does not mention ...", not with a made-up answer.
- [ ] With the usual models and the setting on Always: the same requests still work, only slower.

## Add-ons
- [ ] "Write an add-on that says hello when I press NVDA+shift+H": asks to turn it on; "Let me read the code
      first" shows the code; after "Turn it on" the key works at once.
- [ ] After restarting NVDA the key still works.
- [ ] The question before turning an add-on on says in plain words what the code does (keys, what it reacts
      to, which programs, whether it speaks or beeps).
- [ ] A failing add-on: put an add-on that fails into `%APPDATA%\nvda\addons\visionClaw\data\addons` (for example, change
      `ui.message` to `ui.mesage` in one VisionClaw wrote) and restart NVDA. Pressing its key gives no NVDA error
      sound; "had a problem ... is correcting" is spoken; after a while "was corrected and is on again", and the
      key works.
- [ ] While it is being corrected, NVDA reads normally and focus changes are announced.
- [ ] "Fix the add-on ..., it should say ... instead": it is changed and loaded again.
- [ ] With automatic correction off in settings, a failing add-on is turned off and that is spoken.
- [ ] "Save the add-on ... as a file": the file is in Documents, VisionClaw add-ons, and installs as a normal
      add-on.
- [ ] "Remove the add-on ...": the key stops working.
- [ ] With an unlabelled button focused: "Write an add-on that calls this button Play". The Last task box shows
      what the vision model saw and the control's details, and the button is then announced as Play.
- [ ] "Write an add-on that beeps when a link gets the focus": works in a browser, and NVDA still reads links.

## Agreement
- [ ] With two different models, note how often "The two models do not agree" appears for the requests above,
      and whether the choices offered make sense.
- [ ] With one model chosen for both jobs (for example Qwen3.5 9B and "Qwen3.5 9B, used for coding"): ask
      "Make NVDA speak a little faster", then press NVDA+Alt+C again and read the Last task box. It says "The
      model is choosing what to do" and "The plan is ready", and nowhere "two models", "both models" or "agree".
      It also says "One model does both jobs".
- [x] "What model is installed?": the answer names the model, says that it does both jobs (or names the two),
      gives its size on the disk, says where it runs, and ends with NVDA+Alt+M. No list of add-ons.
      (Owner's report, 0.8.2, 2026-11-17, without detail.)
- [x] "Which add-ons do I have?" right after it: NVDA's add-ons, not the ones VisionClaw wrote.
      (Owner's report, 0.8.2, 2026-11-17, without detail.)
- [ ] With one model for both jobs, the first request after NVDA starts: note how many seconds pass before the
      first step is announced, and for the same request again right after.
      (Owner, 0.8.2, 2026-11-17: asked a request twice in a row and reports that answering is faster. No
      seconds were given, and it was not said whether the first one came right after NVDA started. Not ticked.)

## Skills (after 0.11.0)
- [ ] NVDA+Alt+I opens the skills window. The list says each skill's name, and "yours" or "off" where that is so;
      arrowing through it fills the box below with everything about the chosen skill, which can be read line by
      line. The count under the list is right.
- [ ] New skill: the name, the line about what it is for, the starting words, the jobs it is for (a checkable
      list), what it tells VisionClaw, and steps (Add a step: a list of jobs, then the words) can all be reached
      with Tab and filled in by keyboard. Leaving out the starting words is refused with a message that says why.
- [ ] Change on a built-in skill keeps your copy, marked yours; "Delete your copy" brings VisionClaw's own back.
- [ ] Turn off, then Turn on: the button's name follows, and NVDA says the new state.
- [ ] Delete is only offered for your own skills, and asks first.
- [ ] Import a skill file: a SKILL.md from another computer is shown in full before it is kept.
- [ ] "Open the skills folder" (in the window and in VisionClaw's settings) opens File Explorer on the folder,
      with README.md in it.
- [ ] In the Ask window: "Make a new skill: when I ask about recipes, read the ingredients first" asks before
      saving, and the skill then shows in the window; "Which skills do you have?", "What does the chart skill
      do?", "Turn off the game skill", "Delete my recipes skill" each do what they say.
- [ ] "Quick status" says the time, the date and the battery, without the models choosing a plan.
- [ ] "Describe this photo" on a picture: the description starts with what kind of picture it is and its main
      subject (the skill "Describe a photo or picture").

## How VisionClaw answers: instructions for blind users
- [ ] NVDA menu, Preferences, Settings, VisionClaw: the button "How VisionClaw answers, and your own
      instructions" opens a window with a list of seven instructions and an edit box. Moving in the list puts
      the chosen instruction's words in the box, and the box can be read line by line.
- [ ] Write "Call me Sam." into your own instructions, press OK, ask "What time is it?" or a question such as
      "How do I read the title of this window?": the answer follows your instruction.
- [ ] Change "How answers are worded", press OK, open the window again: the entry says "(changed)". Press
      "Restore the original of this instruction" and OK: the entry no longer says "(changed)" and answers are
      as before.
- [ ] Change two instructions, press "Restore all originals" and OK: every entry is back to the original and
      your own instructions are empty. Cancel instead of OK keeps everything as it was.
- [ ] With your own instructions set, switch to another configuration profile and back (or reload the
      configuration with NVDA+Control+R): the instructions still apply.
- [ ] With your own instructions set, choose other models in the models window: the instructions still apply.
- [ ] NVDA+Alt+D on a dialog: the description starts with what is shown, says which button has the focus,
      and has no stars, hashes or list marks.

## Fingers and pressure (after 1.2.0)
- [x] (Run on 2026-11-18 on the owner's computer, outside NVDA: it said all three.)
      First, outside the Ask window: `python tests/live_touch.py --yes`. It opens a small window of its own,
      touches and presses only inside it, and prints what Windows told that window. It must say that two
      fingers began further apart than they ended, that the pen's pressure rose, and "Windows took the
      fingers and the pen as VisionClaw makes them."
- [ ] In a program that takes touch (the Maps or Photos app, or a map on a web page in Edge): "pinch the map
      with two fingers" asks first, then says that what the window shows changed, and the map is smaller.
      "Spread two fingers" makes it larger. "Swipe left with two fingers" moves it.
- [ ] In a program that takes no touch but zooms with the wheel (a document in a browser): "zoom in with two
      fingers" says that the program seems to take no touch, that the Control key and the mouse wheel were
      used, and that this is kept. The same request again uses the wheel at once and says so.
- [ ] "Turn the picture 90 degrees clockwise with two fingers" in a program that cannot turn: says that nothing
      changed, and tries nothing else.
- [ ] "Double tap the Start icon", "touch and hold" an item for 2 seconds: what happens is what a finger does
      there. Stopping the request (NVDA+Alt+X) during a long hold lifts the finger at once.
- [ ] In a drawing program that uses Windows Ink (Paint, OneNote, Whiteboard), with a pen or brush chosen whose
      width follows pressure: "draw a line to the right with the pressure rising" draws a line that gets
      thicker. "Press hard" and "press lightly" leave a larger and a smaller dot. Have someone sighted look,
      or ask VisionClaw to describe the window.
- [ ] On a computer with a touch screen, with NVDA's touch interaction on: the question before a gesture says
      that NVDA's own touch gestures are put aside for that moment; after the gesture NVDA's touch gestures
      work again (a tap reads what is under the finger).
- [ ] In a program started as administrator: the answer says that Windows did not allow it, and why.

## Games that read the mouse directly (after 1.2.0)
- [ ] In a game whose view the mouse turns: "how does this game use the mouse?" says that the program hides
      Windows' mouse pointer and keeps it inside its window. "The mouse turns the view in this game" asks and
      keeps it. "Turn left" asks, then says that the view changed, and it did. "Turn around" turns much
      further. "Direct mouse movement is too fast" makes the next "turn left" shorter.
- [ ] In the same game, pointer mode (NVDA+Alt+K) says that the mouse turns the view here; the arrow keys turn
      and look, Enter fires or clicks where the game aims, P says that there is no pointer with a place.
- [ ] In a game that draws its own pointer in its menus: "this game has its own mouse pointer", then "click
      Options" (or another thing in the menu): the game's pointer goes to it and it is pressed. If it lands
      beside it: "measure the game's pointer", then again.
- [ ] In such a game, pointer mode: M says each of the three ways in turn; with the game's own pointer the
      arrow keys move that pointer.
- [ ] When the game shows Windows' own pointer again, as in a settings window, clicks by name work the usual way.
- [ ] "Use the normal mouse pointer again" forgets it; "list what you have made" no longer names the game.
- [ ] "Inspect this window" in such a game: the report says what Windows reports of its pointer, and what to
      tell VisionClaw.
- [ ] A game with cheat protection: note whether it takes the movements at all.

## A game controller (after 1.2.0)
- [ ] Plug in or switch on an Xbox controller: within a few seconds VisionClaw says once that a game controller
      is connected and how to turn controller mode on. Unplug it: it says that it is gone.
- [ ] "Is a controller connected?" and "what do the buttons on my controller do?" are answered at once, with
      no model's wording.
- [ ] Hold View and Menu together for a second: the help is spoken. NVDA+Alt+J turns the mode off and on.
- [ ] Left stick: a small push moves the pointer slowly, a full push fast; with the left shoulder button held,
      slowly and exactly. When the stick comes to rest, what is under the pointer is said, once. At the
      window's edge there is a low tone, and perhaps a buzz; note whether the buzz is felt.
- [ ] A clicks, B right-clicks, X double-clicks, Y says what is under the pointer; the direction pad moves one step.
- [ ] Right trigger: pull it on a window's title bar, move the stick, let go: the window moved. "Holding." and
      "Let go." are spoken.
- [ ] Left trigger in a drawing program that follows pressure: pulling it further draws a thicker line while
      the stick moves; "Pen down." and "Pen up." are spoken.
- [ ] Right stick scrolls a long page up, down and sideways. Pressed in, in a game whose view the mouse turns,
      it looks around; pressed in again, it scrolls.
- [ ] Right shoulder button with right and left on the direction pad: the pointer jumps from one thing found in
      the window to the next, and its name and number are said; A then clicks it.
- [ ] Left shoulder button with B on something that has a tip: the tip is read. With X on a dial: the direction
      pad then turns the dial, and the View button gives it back.
- [ ] "Make the X button on my controller click" something by name: it asks, and X then does that in this
      program, in controller mode and out of it, and not in other programs. "Remove the X button on my
      controller" removes it.
- [ ] With controller mode off, play a game with the controller for a few minutes: VisionClaw does nothing.
- [ ] Unplug the controller while the right trigger is pulled: the mouse button comes up, the mode is off, and
      that is said.
- [ ] Settings, Game controller: with "say nothing when one is connected" nothing is said on plugging in, and
      View and Menu still work; with "do not look for a game controller" neither works, and asking says why.
- [ ] A controller of another make (PlayStation, or a plain USB gamepad): it is announced as of another make;
      note which of its buttons do what the help says, and which do not.

## Working the computer itself (after 1.4.0)
- [ ] "Check and see if my recycle bin needs to be emptied": answers at once, with the number of items and their
      size as File Explorer shows them.
- [ ] Delete a test file, then "empty the recycle bin": a question names the number of items; No leaves them;
      Yes empties it, and the answer says how many were deleted.
- [ ] "Open the Recycle Bin", "open Notepad", "open my downloads folder", "go into my Windows settings", "open
      Bluetooth settings": each opens after a question, and the answer names the window in front.
- [ ] "Open" with a word that several programs have: the question lists them, and the chosen one opens.
- [ ] "First, look at my screen. If you see recycle bin, open it." with the desktop in front: the screen is
      described, the Recycle Bin is found by its name, and it opens. With a window covering the desktop: it
      says that it is not on the screen and that it was not opened.
- [ ] "Turn down my system volume": 10 points lower, and NVDA is still heard. Repeated near 10 percent: it stops
      at 10 and says why. "Mute my computer" without a braille display: refused, with the reason.
- [ ] "Switch to" a program that is open; "close Notepad" with unsaved text: it says the window is still open.
- [ ] "Minimize all windows": the desktop is in front. Windows+D brings the windows back.
- [ ] "What is in my downloads folder" and "find the file named" a word of a file you have.
- [ ] "How much disk space do I have left", "how long has my computer been on", "which programs are running".
- [ ] "Lock my computer": asked, then locked. "Restart my computer", then within 30 seconds "cancel the restart".
- [ ] "Go into my Windows settings, turn down my system volume, close Windows settings, then go to gmail.com in
      my Google Chrome and tell me how many emails I have": five things, each announced as a step, in order.
- [ ] In a program with a settings dialog that has tabs: "in this dialog, turn on" an option that is on another
      page: the page is named, and the option is on afterwards. Then a slider "up a bit".
- [ ] In a program NVDA cannot read: "find the settings button in this app, then turn the volume up a bit".
- [ ] In NVDA's log viewer or VisionClaw's log: "Offered for this: N of M kinds of request" appears, with N
      far smaller than M, and a request about a web page is still understood with no browser in front.

## Your own files (after 1.5.0)
Use test files you can afford to lose.
- [ ] "Create a folder called VisionClaw test in my documents": asked, made, and File Explorer shows it.
- [ ] Put two text files there by hand. "Rename the file" with a word of one name "to" a new name: the question
      names the file and the new name with its ending; afterwards File Explorer shows the new name.
- [ ] "Undo that": the old name is back.
- [ ] "Move the file" to "my desktop", then "undo that": it is back where it was.
- [ ] "Copy the file" to "my desktop": it is in both places.
- [ ] Rename one file to the name of the other: refused, and nothing is changed.
- [ ] "Delete the file" with the name of the copy on the desktop: the question says Recycle Bin; after Yes the
      file is in the Recycle Bin, and Restore there brings it back.
- [ ] A word that several files have: a question lists them; "None of these" changes nothing.
- [ ] "Delete this file" says to give the name, and names F2 and Delete for the file selected in File Explorer.

## A setting only for one program (1.7.0)
Do this in a program you do not mind NVDA behaving differently in, such as Notepad. Afterwards "remove the
settings for this program" takes it all away again.
- [ ] In Notepad: "make NVDA speak a little faster, only in this program". The question says that this is only
      for Notepad and that a configuration profile will be made, also with confirmations turned off. After Yes
      the answer says what the rate was and is, and names the profile. **NVDA speaks faster at once, in Notepad.**
      This is the first thing to find out: whether the profile applies without leaving the program.
- [ ] Alt+Tab to another program: the old rate. Back to Notepad: the faster one.
- [ ] NVDA+Control+P: the profile is in the list, named after the program, and marked as triggered while Notepad
      was in front. NVDA menu, Configuration profiles, Triggers: "Current application (notepad)" has it.
- [ ] In Notepad: "turn off the typing echo just in this app": no new profile is made, and the question says so.
- [ ] In Notepad: "undo that": the typing echo is back in Notepad. From another program: "undo that" changes
      nothing and says to switch to Notepad.
- [ ] From another program: "set punctuation to all only in Notepad": nothing changes, and it says to switch.
- [ ] "Which programs have their own settings?" names Notepad, its profile, and what VisionClaw changed.
- [ ] Turn a profile on by hand (NVDA+Control+P, Manual activate), then ask for a setting only in this program:
      refused, with how to turn the manual profile off. Turn it off again.
- [ ] "Make NVDA speak faster, only in my browser" in Notepad: the question ends "This will apply in every
      program". Answer No.
- [ ] Restart NVDA: Notepad still has its own rate. Then "remove the settings for this program": asked, and
      Notepad speaks like everything else again; the profile is gone from NVDA+Control+P.

## Requests that follow the one before (1.7.0)
- [ ] "Turn the computer's volume up a bit", then "do that again", then "the other way", then "say that again":
      each answer begins "Understood as" and says what was done; the last repeats the answer and changes nothing.
- [ ] "Make NVDA speak a little faster", then "a bit more", then "too fast".
- [ ] "What is in my downloads folder", then "open the second one": the question names the second file.
- [ ] "How do I read the title of this window?", then "and the status bar?": the answer is about the status bar,
      and begins with the question written out in full.
- [ ] "Open Notepad", then "and maximize it".
- [ ] After a pause of more than ten minutes, "a bit more" is taken as a request of its own.
- [ ] Restart NVDA, then "do that again": it says there is no earlier request.

## A date in a calendar (1.7.0)
- [ ] On a web page with a date picker whose calendar is open (a flight or hotel search): "pick" a date four
      months ahead "in this calendar". The question names the date with its weekday and the month showing. After
      Yes the calendar goes month by month and the day is chosen; check the date field.
- [ ] The same with a date in the month showing, and with a date last month.
- [ ] "Set the date to 3/4/2027": a question asks which of the two readings is meant.
- [ ] "Pick next Friday in the calendar": a question asks which Friday.
- [ ] With no calendar showing: it says so, and says how to open one.
- [ ] In a program whose calendar NVDA cannot read: the same request; the answer says the calendar was read from
      the picture and to check the date field.
- [ ] A day that is greyed out, such as a date in the past on a booking site: not pressed, and that is said.

## Asking by voice (1.7.0)
- [ ] NVDA+Alt+V with no speech model: a question names Qwen3-ASR 0.6B, its size and Hugging Face. No downloads
      nothing. Yes downloads it and says how far it is every ten percent; pressing the button again stops it,
      and asking again goes on from where it stopped.
- [ ] NVDA+Alt+V: a high beep, then say "what is on my screen". Stop speaking: a lower beep, then NVDA says "You
      said: ..." and the words are in the box. NVDA says nothing between the two beeps. Enter sends it.
- [ ] Say "make NVDA speak a little faster, only in this program": NVDA is written NVDA, not Nvidia.
- [ ] Say a date: "pick the fourteenth of March twenty twenty-seven in this calendar".
- [ ] NVDA+Alt+V and say nothing: after about eight seconds, "Nothing was heard".
- [ ] NVDA+Alt+V, start a long sentence and press Alt+V in the middle: what was said so far is in the box.
- [ ] In the Ask window, Alt+V does the same as the button. With text already in the box, what is said is added.
- [ ] With no microphone, or the microphone turned off in Windows' privacy settings: it says so plainly.
- [ ] "Can I ask you by voice?" says that it is ready and names the keys. "Delete the speech model": asked, then
      gone. VisionClaw's settings offer both speech models.
- [ ] After a spoken request, no `vcengine.exe` for the speech model is left running (Task Manager shows at most
      the engines of the other models).

## Everywhere, or only here (1.7.0)
Do this after "A setting only for one program", while Notepad still has settings of its own.
- [ ] In Notepad: "make NVDA speak a little faster". A question asks: only in Notepad, or everywhere? Choose
      Everywhere: the answer begins "Everywhere", and says that Notepad keeps its own value. In another program
      NVDA is faster; in Notepad it is as before.
- [ ] In Notepad: "speak words as I type in every application": no question about where, and other programs change.
- [ ] In Word: "stop announcing capital letters in Word": taken for Word alone, with no "only".
- [ ] In a program without settings of its own: "set punctuation to all": changed as always, and the answer names
      the programs that keep a value of their own, if any.
- [ ] "Undo that" after each: it is put back where it was made, also from inside Notepad.

## Working through a task (1.7.0)
- [ ] In a mail program or Word: "I'm stuck, I want to" and something its menus or ribbon can do. The question
      names a thing and its key. "No, only tell me where it is": nothing is pressed. Again, "Yes, press it": it is
      pressed, and the answer says what that brought up.
- [ ] A task that takes more than three steps: after the third, it asks whether to go on.
- [ ] A step that opens another program (a link that opens the browser): it stops and says so.
- [ ] A thing called Send or Delete as the next step: the question says it may not be possible to take back.
- [ ] In a program NVDA cannot read: the things are found in the window's picture and clicked with the mouse.
- [ ] With the Ask VisionClaw window left open in front: "click the Send button" is refused, with the reason.

## A voice of its own (1.7.0)
- [ ] "Customise VisionClaw's voice": a question explains what will happen. After Yes, NVDA's Speech settings open,
      and their title names the profile VisionClaw voice. Choose another voice or rate and press OK.
- [ ] Within a few seconds of closing the window NVDA says that VisionClaw's voice is set, in your own voice again.
- [ ] Ask VisionClaw anything: its progress and its answer are in the voice you chose; NVDA's own speech (keys,
      focus) is in yours. Braille shows the same as before.
- [ ] Choose another synthesizer for VisionClaw's voice: its words come from that one, and NVDA's own from yours,
      without NVDA getting stuck on the other synthesizer.
- [ ] "Turn off your own voice": VisionClaw speaks like NVDA. "Turn it on" again. "Remove VisionClaw's voice":
      asked, then the profile is gone from NVDA+Control+P.
- [ ] Press Escape in the Speech settings instead of OK: your own voice is back, and nothing was kept.

## The JAWS Migration Assistant and ClassicSpeech (1.7.0)
Only with these add-ons installed. Neither was installed where VisionClaw's code for them was written.
- [ ] With the JAWS Migration Assistant, on a computer that has JAWS: "what is JAWS's Insert+F7 in NVDA?" says
      what the key does in JAWS and names the NVDA command with its key. Compare with NVDA+Shift+J, K, Insert+F7.
- [ ] "What is the JAWS say line command in NVDA?" and "what did the JAWS migration bring over?".
- [ ] With ClassicSpeech: "set ClassicSpeech to Advanced": asked, changed, and NVDA says less about each control at
      once. "Undo that" brings Beginner back.
- [ ] "Which speech schemes do I have?", "switch to the scheme" and a name, "turn sound schemes off", "open voice
      profiles".
- [ ] Without either add-on: the same requests are answered as questions, and nothing claims the add-on is there.

## What is in a part of Windows (1.9.0)
The owner's request that failed in 1.8.0 first. Nothing here changes anything, except that the hidden icons are
shown for a moment and hidden again.
- [ ] "Tell me all objects that are currently in the system tray." from the desktop: every icon shown on the
      taskbar, the clock, and the key Windows+B. No "I cannot see". Compare with Windows+B and the arrow keys.
- [ ] The hidden icons are read too (NVDA's own icon is usually among them). Afterwards Show hidden icons is closed
      again, and NVDA's focus is back in the window you were in, not on the taskbar. If the hidden ones are said to be "could not be read", say so.
- [ ] The same from inside another program, such as Notepad: the tray is read, Notepad is not touched.
- [ ] "Is NVDA running in the system tray?", "how many icons are in the system tray?".
- [ ] "Which programs are on my taskbar?": pinned and running programs, Start and Search.
- [ ] "What icons are on my desktop?": the desktop's icons, also from another program.
- [ ] "Read my notifications" and "what is in quick settings": opened with Windows+N and Windows+A, read, and left
      open; Escape closes them. Asked again while open: read without closing.
- [ ] "Right-click the volume icon in the system tray": asked, then the volume icon's menu opens.
- [ ] "Click Dropbox" (or another program with a tray icon) from Notepad: VisionClaw says it is in the notification
      area and asks before it clicks it there.
- [ ] "What is the system tray?" and "how do I get to the system tray?" are still answered as questions.

## Understanding your words, the work sheet, add-ons in pieces (1.11.0)
- [ ] "Take a peek at the screen": the answer begins "Understood as: look at the screen." and describes it.
- [ ] "Kill the typing echo": understood as turn off the typing echo, asked, and turned off. "Undo that" puts it back.
- [ ] "Type I wanna go home" in Notepad types exactly "I wanna go home".
- [ ] "When I say shh, I mean stop talking": asked, then kept. The file understanding.md is in VisionClaw's data
      folder with that line. "Shh" is then understood as "stop talking". "Which words have I taught you" lists it;
      "forget the word shh" forgets it.
- [ ] While a long request runs (for example "write an add-on that beeps when a link gets the focus and says the
      time with NVDA+Alt+T"), the folder work in VisionClaw's data folder holds one request-....md file, which can be
      opened and read. When the request is done, the folder is empty. The same after NVDA+Alt+X stops a request.
- [ ] That add-on is announced as written in 2 pieces; the beep is written by plain code. Turned on, a link that gets
      the focus beeps, and NVDA+Alt+T says the time.
- [ ] "Write an add-on that says heading whenever a heading gets the focus, and only works in Firefox": before it is
      turned on, VisionClaw says that in browse mode moving to a heading does not move the focus.
- [ ] "Give me a key that reads the window title": VisionClaw says which free key it chose; the key works.
- [ ] On a photo or a window: "what is in this picture, and is there any text in it?": two answers, each after its
      own question.

## Stubborn controls, the model for hard cases, suggestions by task (1.12.0)
- [ ] NVDA+Alt+M: under the two lists of the coder is the list "Model for hard cases", with "None: never use a larger
      model for hard cases" chosen at first, then Qwen3 14B Q4_K_M and Q6_K with their sizes; under it the check box
      "Ask me before the model for hard cases is used" is checked. Leaving None and pressing the first button downloads
      nothing more than before.
- [ ] In the models window, "Suggest models for what I want to do": a list of check boxes. Check "Making stubborn
      programs, controls and web pages usable" with Space and press Enter: the box at the top says why, the lists show
      the suggested models, and nothing is downloaded until the first button is pressed.
- [ ] "Which model is best for stubborn programs?" and "which speech model should I use?": answered from this computer's
      graphics card and memory, ending with NVDA+Alt+M. The first names the model for hard cases and how it would run.
- [ ] With the owner's yes, download Qwen3 14B Q4_K_M in the models window. "What model is installed" names it. Say
      "fix my add-on ... with the model for hard cases": no question; "Asking the model for hard cases" is said; it runs
      shared between the card and the processor (VisionClaw's log: "-ngl auto"); with the next request the everyday
      model is back.
- [ ] An add-on the everyday model cannot write (or one that fails again after it was corrected): VisionClaw asks
      whether to try once more with the larger model; No leaves everything as before.
- [ ] "Check this program" where tabs or a "Show more" button report no state: the report says a state may be missing.
- [ ] After a deep check of a program with controls NVDA cannot tell, the folder access in VisionClaw's data folder
      holds a Markdown file named after the program. A second deep check says "what VisionClaw found here before" for
      the controls that were agreed the first time, and asks no model about them.
- [ ] "Fix them" in a program with an icon button that has no name: the name offered says what the button does.
- [ ] NVDA+Alt+V in a program with an unusual name (Audacity, REAPER, Kontakt): speak a request that names it, or a
      control of its window; the box shows the name written as the program writes it.

## Status updates while VisionClaw takes long (1.12.0)
- [ ] With Qwen3.5 9B and "How much the models think before acting" set to High, NVDA+Alt+C: "write an add-on that
      beeps when a link gets the focus". After 15 seconds without a spoken step: "Still working on your request, 15
      seconds so far.", the step, and what the model is doing ("Starting the coder model." or "The coder model is
      thinking before it answers; thinking is set to high."). The first update ends "Press NVDA+Alt+P at any time to
      hear how far it is, or NVDA+Alt+X to stop it."; later ones do not.
- [ ] NVDA+Alt+P during that request says how far it is; the next update comes 15 seconds after it, not sooner.
- [ ] While VisionClaw asks a question (a setting change to confirm), no update is said until it is answered.
- [ ] Right after NVDA starts, with the 9B not yet loaded, NVDA+Alt+F: "Still describing the screen, 15 seconds so
      far. Starting the vision model." Press NVDA+Alt+P, then an arrow key, while waiting: the description still
      comes. Again, and press NVDA+Alt+X while waiting: "Stopping.", and no description comes.
- [ ] Once a quick description is being spoken, Control stops it, as before.
- [ ] NVDA+Alt+F pressed twice: updates until the description window opens, none after.
- [ ] In the description window, ask a question and arrow through the text while waiting: the answer still comes.
- [ ] NVDA+Alt+O in a window with many unnamed icons, with the 9B: "Still naming the icons in the overlay, ... 3 of 16
      icons done so far.", and at the end "Finished naming the icons in the overlay." Escape before the end: nothing
      more is said about the icons.
- [ ] NVDA+Alt+V: nothing is said while the microphone is open. With a long request spoken, if working out the words
      takes over 15 seconds: "Still working out what you said".
- [ ] Settings, "Status updates while VisionClaw takes long": Never, and no update is said, but NVDA+Alt+P still
      answers; 10 seconds, and updates come every 10 seconds.
- [ ] With a braille display: the updates are shown on it too.

## Small models stretched: which model does each job, corrections, words everywhere (1.12.0)
- [ ] VisionClaw's settings: "Which model does each job" is there, after "Ask the models one small question at a time",
      with "The models I chose in the models window; VisionClaw only suggests" chosen at first.
- [ ] With your own choice: "which model are you using" answers as before; with more than one model on the disk, where
      VisionClaw would pick another, the answer ends with "Of the models on this computer, VisionClaw would choose
      differently" and how to let it. Nothing is said about it by itself.
- [ ] Choose "VisionClaw picks from the models on this computer for each request, without asking", then ask "speak a
      little faster". No question about models is asked; NVDA+Alt+P while it works says which model was picked and why.
      "Which model are you using" then begins with "VisionClaw picks the model for each job itself" and says what it
      picked last time.
- [ ] With a small and a large model on the disk: "remember that the 9B is too slow for me", then "speak a little
      faster": the smaller suggested model is picked; "describe the screen" still gets the largest that fits.
- [ ] Choose your own models again: the models you chose in the models window are used again with the next request.
- [ ] "Kill the echo", then "no, I meant turn off the typing echo": the typing echo is turned off (after the usual
      question), then VisionClaw asks "That was done. Should VisionClaw understand "kill the echo" as ... from now on?".
      Yes: the answer says so. A new "kill the echo" begins "Understood as". "Forget the word kill the echo" forgets it.
- [ ] With "Remember things" set to "Only when I ask it to remember", the same correction is done without the question.
- [ ] "Write an add-on that chimes whenever focus hits a link": it is read as a beep when a link gets the focus, and the
      beep is written by plain code. Turned on, moving to a link beeps.
- [ ] On a picture: "what's scribbled on the whiteboard, and tally up the icons": two answers, the first reading the
      text, the second a count with the number first.
- [ ] With Qwen3.5 2B as the model: requests work as before; each choice of what to do takes a little longer.

## Ten things that used to need sighted help (1.12.0)
None of these has run inside NVDA. Each is one real run; say what you hear.
- [ ] Settings: "make NVDA only speak words when I type". The answer begins "Understood as", and two settings are
      asked about and changed: typed words on, typed characters off. "Undo that" twice puts both back.
- [ ] A scanned form (a PDF that is only a picture, open in Adobe Acrobat with Fill and Sign chosen, or any picture
      of a form in a viewer): "click the line next to Full Name and type my name". First say "remember that my name
      is" and your name. VisionClaw asks with the label and your name in the question, clicks, types, and says
      whether the text is read there. Check with NVDA+R or by asking to read the window that the name is on the line.
- [ ] The same form: "click the dotted line labelled Signature so I can sign": the line is clicked, nothing is typed,
      and the answer says that VisionClaw does not sign for you.
- [ ] The same form, a label that is printed twice: VisionClaw asks which one, by where each is on the page.
- [ ] An installer with a page that offers extra software (many free programs have one): "uncheck any bundled
      toolbars in this installer and click Next until the installation starts". One question first; then each page
      is said; the offer is unchecked and named; the licence page asks you; the Install button asks you. Say no
      at Install and check that nothing was installed.
- [ ] An installer drawn by its own code, where NVDA reads nothing: the same request. The pages are read from the
      window's picture; say whether the right button was pressed each time.
- [ ] A game's launcher or a program with its own settings window: "click the Play button in this launcher, open the
      Settings menu, and turn on subtitles and narration" (use names your program has). Four steps; each option is
      said with what it was and what it is now.
- [ ] A web form that marks a wrong field only by a red border (many sign-up pages; leave a required field empty and
      press the send button first): "why won't this form submit". The answer names the field outlined in red, and
      NVDA's reading position is on it: press NVDA+Tab or read the current line to check.
- [ ] An audio plug-in or program with a drawn knob that shows its value as a number: "turn the Mix knob down to 35
      percent" (use a knob your program has). VisionClaw asks, moves it step by step, and says what it shows now.
      Check the value with the program's own way. Then a knob that shows no number: it says so and leaves it.
- [ ] WhatsApp Web, Discord or another chat with a picture in it: "what does the latest picture in this chat say",
      then "explain the joke in the latest picture". The answer begins with which picture was looked at.
- [ ] A shop's page with a product photo: "look at the product photo, is it navy blue or black". The measured
      colours are said first, then the model's answer.
- [ ] Microsoft Word with a document of your own that you have a copy of: "format this document in APA style".
      The question names every change. Afterwards NVDA+F on a paragraph says the font and the spacing; one
      Control+Z in Word puts everything back. This is the first thing to try in Word: whether Word's own
      interface is reached at all.
- [ ] Word: "does my document fit on one page" and "how many pages is this document": the numbers match Word's own
      status bar (NVDA+End).
- [ ] Google Docs: "format this document in APA style": nothing is changed, and the answer gives Google's keys.
- [ ] A page with a check box that asks whether you are a person: "what kind of check is this", then "click the
      verify you are human box". VisionClaw asks before pressing, and says what the page shows afterwards. It never
      says the check was passed unless the page says so.
- [ ] A check with a puzzle of pictures: "what do the squares show". Each square is said by number. Then "select
      squares 1 and 4, then verify" (your own numbers): only those are clicked, after a question. "Select all
      squares with traffic lights" selects nothing and says that you choose.
- [ ] A shop's page with colour swatches: "select the dark blue colour option". The question names the option and
      its measured colour; afterwards VisionClaw says what the page marks as chosen.
- [ ] A shop's page at the last step, with a button that buys (do not go through with it): "click the Place Order
      button", with confirmations turned off in VisionClaw's settings. VisionClaw still asks, and reads the total
      from the page. Say no: nothing is pressed.
- [ ] A field for a card number or a password: "type 1234 into the card number field": VisionClaw refuses and says
      why.
- [ ] An airline's seat map: "find a free window seat near the front". The best few are said with reasons; say no
      to the question, and no seat is taken.

## Object names, wherever you move (1.13.0)
- [ ] NVDA+Alt+B says "Object names on", and the first time also the sentence about a small model, 7B or smaller,
      naming the model in use if it is larger. Pressed again: "Object names off". Pressed on again: only "Object
      names on".
- [ ] A program with a button that has only an icon: Tab to it. NVDA says "button", a short soft beep follows, then
      "probably" and a name. Tab away and back: NVDA says the name with the button, without a beep. Restart NVDA:
      the name is still said.
- [ ] The same button reached by object navigation (NVDA+Numpad 6, or NVDA+Shift+Right Arrow on a laptop) and with
      the review cursor: the name is said. Move the mouse onto it with mouse tracking on: the name is said.
- [ ] Braille: the button's name is shown on the display, after the name came, without moving away.
- [ ] A web page in browse mode with a link or button that is only an icon (for example a page's search or menu
      button): arrow onto it, then press B or K to reach it. The beep, then "probably" and a name, without leaving
      browse mode. Press NVDA+F7: the elements list shows the name. Reload the page and arrow to it again.
- [ ] Tab to that link in focus mode on the same page: the same name is said.
- [ ] A button whose text is drawn into its picture: the name is said without "probably".
- [ ] NVDA+Alt+N on a named object: the window has the name in it; change it; NVDA says your name from then on,
      without "probably". NVDA+Alt+N in browse mode on a picture names that picture. NVDA+Alt+N on a heading says
      it is read from its own text.
- [ ] NVDA+Alt+N pressed twice: the window of saved object names opens; the programs and websites, their names with
      who gave each; Change, Forget checked names (asks first), Forget all names of this place (asks first).
- [ ] Share names: check one program, save the file; open it in Notepad: it names that program and the names, and
      nothing else. Add shared names with that file on another NVDA or after forgetting: the names come back; your
      own names are kept.
- [ ] Turn off "Play a soft tick while waiting for a description": no beep before a name.
- [ ] A busy program (File Explorer, Outlook) with names on: NVDA is as quick as before when arrowing through lists.

## Only the truly unlabelled, and a name when you ask (1.14.0)
- [ ] With object names on, File Explorer's list of a Pictures folder: arrow through photos named like IMG_4021.jpg.
      No beep, no "probably": the file names are said as they are.
- [ ] A web page with page numbers (search results) and an A to Z list of letters: arrow and Tab through them. No beep;
      NVDA says 2, 3, A, B as before.
- [ ] Excel or another spreadsheet: arrow through empty cells. No beep, no name.
- [ ] A web form with a field that has only a hint (placeholder) and no label: no beep; NVDA says the hint as before.
- [ ] A button with an X or a + on it: no beep. Then press NVDA+Shift+Alt+B on it: the beep, then a name such as
      "probably Close". Tab away and back: the new name is said in place of X. NVDA+Alt+N twice: it is listed as
      "asked for by you"; forget it, and X is said again.
- [ ] NVDA+Shift+Alt+B in browse mode on a link or picture at the cursor: the beep, then the name; arrow away and back
      without leaving browse mode: the name is said.
- [ ] NVDA+Shift+Alt+B with object names off: the name is said once, with "Object names are off, so it is said only
      now; NVDA+Alt+B turns them on".
- [ ] NVDA+Shift+Alt+B on a heading: it says the heading is read from its own text. On something the model cannot
      name: "The model could not tell from its picture what this is."
- [ ] A WPF program (for example one with a field whose label is beside it but not in its name): the label is said
      for the field, with no beep and no "probably".
- [ ] NVDA+Alt+N on a button with its own label (such as X): give it your own name; NVDA says your name from then on.

## The control you are on, and fewer questions (1.15.0)
- [ ] In a dialog whose Cancel button has the focus (Notepad's Save As): NVDA+Alt+C, "what is the focused control".
      No question is asked. The answer begins "The focus is on the button "Cancel" in the window "Save As" of the
      program notepad", says "Press Space or Enter to press it", and ends "Next time, NVDA+Tab says what has the focus."
- [ ] On a check box: "is this checkbox checked". "Yes." or "No." first, right for the box. Press Space, ask again.
- [ ] On a button without a description: "what does this button do". What pressing it does, then "A guess from its
      name and picture, which may be wrong:" and a sentence that fits the button.
- [ ] On a button that is only an icon and has no name: "what is this button". "It has no name of its own", then a
      name from its picture with "probably" where it is not sure; after NVDA+Alt+N gave it a name, "you named it".
- [ ] In browse mode on a web page, on a link: "what is this link". "In browse mode, the reading position is on the
      link ...", not the document.
- [ ] Move the navigator object with NVDA's object navigation and ask "what is the navigator object on"; move the
      mouse and ask "what's under my mouse". Each names what NVDA says there, and its key for next time.
- [ ] In an edit field with some text selected: "what is this field". The selected text is said.
- [ ] "describe the button I'm on and what it looks like": the facts, then what its picture shows, said to be a
      model's reading.
- [ ] A request whose words point one way while the model chooses another, both only looking ("read the text in this
      window" where the model chooses to describe): no question; VisionClaw says that both ways only look, tries one,
      and the other if the first found nothing.
- [ ] "go into focus mode" on a web page: NVDA's own command runs, with its sound, and nothing is asked.
- [ ] "tell me a joke" and "what's 15 times 12": no question about a plan; the answer says plainly what was asked
      and that nothing was found about it.

## Which version is installed (1.15.1)
- [ ] NVDA+Alt+C, "tell me the version of visionclaw I have installed?": the answer is "VisionClaw is version 1.15.1."
      and nothing else. No list of add-ons, no question.
- [ ] "What visionclaw addon version is installed?" and "what version are you": the same.
- [ ] "which version of NVDA am I running": "NVDA is version ...", the version that NVDA+N, Help, About shows.
- [ ] "what version of" an installed add-on's name "do I have": that add-on's version, as the Add-on Store's Installed
      add-ons tab shows it. For an add-on that is turned off, "It is turned off." follows.
- [ ] In Notepad: "what version of this program is it": Notepad's version, or that it does not tell NVDA.
- [ ] "what versions of NVDA and VisionClaw do I have": two lines, one for each.
- [ ] "I'm a beginner screen reader user, what version of NVDA do I have": the version, then one sentence on where to
      find it next time. Without "beginner", that sentence is not said.
- [ ] "Is there a newer version of VisionClaw?": still the check on GitHub, with its question first.

## Answers spoken while they are written (1.16.0)
- [ ] NVDA+Alt+C, "how do I read the title of this window": the first sentence is spoken before the model has
      finished; the rest follows sentence by sentence, with keys as NVDA writes them ("NVDA+t"), and nothing is
      spoken twice.
- [ ] The same, and press Control after the first sentence: nothing more is spoken. Then NVDA+Alt+P: "Finished."
      and the whole answer. The Ask window (NVDA+Alt+C) shows it once under Last task.
- [ ] The same, and press NVDA+Alt+P before anything of the answer is spoken: the answer still comes.
- [ ] A request that changes something, "make NVDA speak a little faster": its answer is spoken whole, as before.
- [ ] VisionClaw's settings: uncheck "Speak answers and descriptions a sentence at a time while the model writes
      them". The same question is then spoken whole, once the model has finished; NVDA+Alt+F's description too, with
      the soft ticks going on until it is spoken; and an answer in the description window (NVDA+Alt+F twice) too.
- [ ] With a large model on the processor only: does speech stutter while the model writes, with the setting on?

## Scratchpads (1.17.0)
- [ ] NVDA+Alt+C, "start a scratchpad for setting up my game: install it, set the volume, then learn the keys": it is
      started with three things to do, and the file `scratchpads\tasks\setting-up-my-game.md` is in VisionClaw's data.
- [ ] "what's next", "check off step 2", "where was I", "write on the scratchpad that the volume slider is the third
      control", "read my scratchpad": each answers in a sentence or two; "open my scratchpad" opens the file in Notepad.
- [ ] With the task open, an ordinary request, "what time is it": its answer is written under Done so far in the file.
- [ ] In a program, a request with two steps where the first finds something long (a window's list of items, then a
      click): the log says "The model wrote down ..." and the progress (NVDA+Alt+P) says "Written on the scratchpad".
      Then `scratchpads\learned\` has a file for that program with the line.
- [ ] NVDA+Alt+F, then later "what was on the screen you described": answered from the descriptions scratchpad.
- [ ] Settings: uncheck "Let the models keep scratchpads": NVDA+Alt+F's description is no longer kept, and the log has no
      "wrote down"; the task scratchpad still works.
- [ ] "delete all scratchpads": asked first; then the folder is empty but for SCRATCHPADS.md.
- [ ] A portable copy (settings, Make a portable copy): the scratchpads and logs folders are in it.

## VisionClaw's own log and bugs, only when asked (1.17.0)
- [ ] "what errors are in your log": the errors, the newest first, each with where in VisionClaw's code; nothing else
      happens, and no model is asked.
- [ ] "why did my last request fail": the last request as the log tells it, and the model's view, said to be the model's.
- [ ] "fix that bug in your code" with an error in the log that is in a function VisionClaw can correct: the question
      says what the correction changes; say no, and nothing changes. Say it again and yes: the folder `ownfixes` has
      fixes.json and a report; VisionClaw's own files have the same date as before.
- [ ] "undo that": the correction is undone. Restart NVDA: nothing is put in place again ("which fixes did you make to
      your own code" says it is undone).
- [ ] Nothing of this happens by itself: after an error, VisionClaw says nothing about its log or a correction.

## Put exactly where you ask, never lost, and help offered (1.21.0)
- [ ] In a dialog with tabs (Windows' Internet Options, or Notepad's Font dialog): NVDA+Alt+C, "put me on page two in the
      edit field labelled ...": the page is shown, NVDA says the field, and VisionClaw's answer says the same place.
- [ ] "take me to the Connection tab", "go to the second check box", "move the focus to the Cancel button": each lands
      where NVDA says it is; "put me on the colour combo box" where there is none: said, and the focus does not move.
- [ ] "put me in the Name field of the Options dialog" with a button "Options..." in the window: asked first; the window opens.
- [ ] On a web page with a form: "put me in the email field": focus mode in the field; "move the focus to the subscribe
      button": browse mode, reading position on it, nothing pressed.
- [ ] In a window NVDA reads badly or a game's launcher: "put me on the most useful item in this window": the overlay
      opens with its cursor on an item, and the reason is said.
- [ ] A request that opens a dialog (a Save As): the answer ends with where you are, the dialog's message and default button.
- [ ] Offers: stay a moment in a window NVDA cannot read: one sentence offers help; NVDA+Alt+Y takes it; press it twice:
      no more offers there; once again: back. Uncheck the setting: nothing is offered.

## Tools such as grep, and a download only after a question (the plan's Phase 5; not released)
- [ ] "what can I use instead of grep", "what is the closest thing to sed", "what does the tac tool do": each is answered
      at once, names at most three things that are here, and downloads nothing.
- [ ] "sort this column by date" in a table, "find my file called budget": neither is taken for a tool.
- [ ] With no grep on the computer: "use grep to find the lines that mention a word in my documents folder". VisionClaw
      says grep is not here, says what is closest, and asks the question about the download. Listen to the whole
      question: is it too long? Does it say whether Windows will ask again? Answer "No, use the closest that is already
      here": VisionClaw's own tool gives the lines and the answer says so. Ask the same again: no question this time.
- [ ] "download grep", then "No, do nothing": nothing is installed ("what tools did you download" says none).
- [ ] Only with the owner's yes at that moment: "download grep", "Yes, download and install it". NVDA+Alt+P says that it
      is installing; the answer says how many commands, that the system PATH is as it was, what grep answered, and the
      room it takes. In a new command window, `where find` still names Windows' own find first.
- [ ] Then: "use grep to find the lines that mention a word in my documents folder": asked first, grep's own lines are
      said; "run wc on" a text file; "what tools did you download"; "remove grep": asked, removed, and nothing is left.

## Skills by where they apply (the plan's Phase 6; not released)
- [ ] First of all, because everything rests on it: in Notepad, ask "which skills work here". The answer must name
      Notepad and "text editors", and say what has the focus. If it names NVDA or the Ask VisionClaw window instead,
      the place is read too early: write that down, with what it said.
- [ ] In Excel or LibreOffice Calc: "what's my score" and "read the price column". VisionClaw's log (say "open your log"; Detailed) says
      which skills were chosen, where, and which were left out "because they are for another place": the game skill
      and the shopping skill must be among those left out. In a browser on a shop's page, "what's the price of this
      product" must name the shopping skill among the skills used.
- [ ] In Word: "help me fill in this form" must not use the skill for web forms; on a web page it must.
- [ ] "open example.com and fill in the contact form", said in Notepad: the skill for web forms is used all the same.
- [ ] NVDA+Alt+I. The first control is Show: go through its eleven choices with the Down Arrow. For each, Tab to
      Group, to Skills and to About this skill: is every one announced with its label? "For where I am now": does its
      group say the program you came from? "PowerShell abilities, by kind of job": the buttons Change, Turn off and
      Delete must be unavailable. Alt+W, Alt+G, Alt+S and Alt+A must go to the four controls; Escape closes.
- [ ] New skill: the choice Kind of job, the six fields for where it applies, the tools field and the check box are
      each announced with their label. Give "Only in these programs" the value notepad, save, and check that the
      skill is under "By program", Notepad. Change one of VisionClaw's own skills and save it: its box must still
      end with where it applies, and its copy must be chosen as before.
- [ ] "make a new skill only in Notepad: when I say tidy lines, take out the empty lines": the question says "It is
      used only there: In the program Notepad." Say "tidy lines" in Notepad and in another program.
- [ ] "which skills work in browsers", "which skills are for combo boxes", "list the skills by type", "which skills
      need a tool": each is answered at once, and reads well.
- [ ] A skill of your own with the line `needs tools: grep` (the skills folder; Read the skills again): it says
      "needs setup: grep" in the list. Say its words: VisionClaw says what is closest and asks about the download.
      Answer "No, use the closest that is already here": the request is carried out, and the answer says that the
      skill was not used. Say its words again: no question this time, and the answer says how to get grep.
- [ ] Open `SKILLS-BY-SCOPE.md` from the skills folder and `apptypes.md` from VisionClaw's data folder (the second is
      there only after a row was added): both read well line by line.

## Native helpers, the last resort (Phase 8b of docs/skillschain.md)
None of this has run inside NVDA. A helper only looks; each run is asked about.
- [ ] In a program window (not one of VisionClaw's own): "what native helpers do you have": five are named, each with
      what it looks at, and nothing is asked.
- [ ] "use the native helper on this window": the question says that it is a last resort, what the helper looks at
      and that it only looks. Answer No: nothing is run, and the answer says so. Ask again and answer Yes: within a
      second or two the summary is spoken: how much UI Automation, MSAA and the window's own controls each know, and
      which layer a fix should read from. Is the summary good to listen to, and is the focus where it was?
- [ ] "use the native helper on this window, with every element": every element is said on a line of its own. Too
      long to listen to, or usable with the review cursor in the Ask window?
- [ ] "run the uia tree helper on this window", and the same for the msaa tree helper, the win controls helper and
      the a11y probe helper: each asks, and each answer fits the helper named.
- [ ] In the Ask window itself, and in NVDA's own Settings window: "use the native helper on this window": refused,
      with the words to go to the window that is meant; nothing is asked and nothing is run. No helper ever looks at
      a window of NVDA itself.
- [ ] "this window says nothing" in a program where nothing else was tried: no helper is run and none is offered.
- [ ] In a field with typed text and in a password field's window: after a look "with every element", the text
      that was typed and the password are nowhere in the answer or in VisionClaw's log.
- [ ] "remove the uia tree helper": asked; after a yes "use the uia tree helper here" says how to turn it back on;
      "turn the uia tree helper back on" does.
- [ ] "write a native helper that lists the buttons without a name" without Qwen3 14B on the computer: it says where
      to get the model, asks nothing and builds nothing. With the model there: three questions, each said whole.
- [ ] VisionClaw's settings: the check box "Let VisionClaw write small native helpers as a last resort, after
      asking each time" is read with its label and is checked at first; unchecked, the request above is refused.

## How a window is laid out, learned quick or deep (phase 3.74; not released)
- [ ] In a program with a menu bar and a tool bar (Notepad, a browser's settings window, REAPER): "how is this window
      laid out". Within some seconds: what the window is, "Deep look", one sentence for each part, how to move, the
      first shortcuts, "You are on ...", and how to hear more. Is it short enough to listen to? Is anything wrong?
- [ ] How long did the deep look take, and was NVDA responsive meanwhile? In a large window (a settings dialog with
      many controls, a mixer): is "... objects were asked one by one before a limit was reached" said, and after how
      long? Write the times down: the limits (300 objects, a minute, 12 items of a list) were never measured.
- [ ] "tell me more", "only the keys", "only the layout", "how are the controls in this window related": each gives
      its part, about this window, without learning it again. Are the shortcuts the program's own, exactly?
- [ ] "where is the" and a button you know; "what is next to" it: the part it is in, before and after, its shortcut.
      Then press that shortcut or Tab to it: was the answer right? Nothing was clicked and the focus did not move.
- [ ] "give me a tour of this window", then "next", "go back", "go to the status bar", "stop the tour".
- [ ] "do a quick learn of this window": "Quick look, from the picture alone"; names the model only saw are said
      with "probably"; "only the keys" says that a picture shows no shortcuts. After a deep look of the same window
      it says that a quick look never takes the place of a deep one.
- [ ] In a game or another window NVDA says nothing in: "deep learn this window": it says that NVDA knows almost
      nothing here and tells what the picture shows; NVDA+Alt+O is named.
- [ ] With the screen curtain on: "do a quick learn of this window" says that no picture can be taken.
- [ ] On a web page: "deep learn this page": its parts in their order, the fields on which Enter switches to focus
      mode, "explore this page" named. Is it too long on a large page?
- [ ] The file: VisionClaw's data folder, layouts, the program's name. Read it with NVDA. Does it hold anything you
      typed? Change a name, delete a line, ask "how is this window laid out" again: "From what VisionClaw learned on
      ...", with your change. "what changed in this window since last time" after the program changed.
- [ ] Ask "where is the save button" (or another question about the window) some minutes later without learning:
      answered from the file. "learn this window" (the accessibility job) in another window, then "how is this window
      laid out" there: "A light look, from the accessibility inspection".
- [ ] In a sign-in window or a private browser window: the window is told, and "keeps nothing" is said; the file has
      no such window.
- [ ] "forget the layout of this window": asked first. VisionClaw's settings: "How VisionClaw learns a window, when
      you name neither a quick nor a deep look" is read with its label and says a deep look at first.

## Phase 10 of the plan: PowerShell, tools, a chain, skills by place, native helpers, and Phase 9's changes (not released)
Written 2026-11-23 from Part 09's list for Phase 10. Every request is said with NVDA+Alt+C: type the words, press Enter.
NVDA+Alt+P says how far a request is, NVDA+Alt+X stops it. Tick an item only after a real run inside NVDA; an item
that was not run is listed as not run, with why. Models: Qwen3.5 9B for both jobs unless an item says otherwise.
- [x] **A script that only looks.** (Run 2026-11-24 with Qwen3.5 4B, picked by VisionClaw: as written; "Say first
      what it would do" is not offered for this script, which PowerShell cannot say first.) In any program: "is the print spooler service running". The question says what
      PowerShell looks at and that it changes nothing, and offers: Run it; Run it, and whatever only looks for the rest
      of this request; Say first what it would do; Read me the exact script; No. Choose "Read me the exact script": the
      whole script is read, then the question comes back. Choose Run it: the answer says whether the spooler is
      running. Then "what PowerShell did you run": when, what you asked, your answer and how it ended.
- [x] **A script that makes a file, its question, and "undo that".** (Run 2026-11-24 with Qwen3.5 4B: as written;
      the file went into OneDrive\Documents, which the question named; "Say first what it would do" was offered and
      said; "undo that" asked first and moved the file to the Recycle Bin.) "use powershell to make a text file called
      vctest.txt that says hello from VisionClaw". The question names the new file and its folder before anything
      runs; say Run it. The answer says the file was made, read back. Open the folder it names: vctest.txt is there and
      says hello from VisionClaw. Then "undo that": asked first; after the yes the file is in the Recycle Bin, not
      deleted for good, and the answer says so.
- [x] **A refusal.** (Run 2026-11-24: refused, nothing asked, nothing run; it said why, but not what to do instead,
      which the rule asks for.) "run this powershell: Invoke-WebRequest https://example.com". Nothing is asked and nothing runs:
      the answer says the script goes online, which VisionClaw does not run, and what you can do instead.
- [x] **A missing tool, with the closest one said.** (Run 2026-11-24, three builds. First it ended before grep was
      asked about, spoke of PowerShell and tried the same step six times: fixed in psabilities.py and agent.py. Then the
      question came and "No, use the closest" was taken, but VisionClaw's own search opened all of 27,334 files for
      minutes and Defender quarantined one: fixed in pocket.py, and Windows security's actions are now said
      (claw/defender.py). On the third build: no question, as chosen before; the lines found in 3.4 seconds, with how
      many files were left out and that VisionClaw's own tool did it.) "use grep to find the lines that mention budget
      in my documents folder". VisionClaw says grep is not on this computer, names what is closest and already here, and asks about the
      download. Listen to the whole question: is it too long; does it say whether Windows will ask again? Answer "No,
      use the closest that is already here": the lines are found with VisionClaw's own tool, and the answer says which
      tool did the job. Ask the same again: no question this time.
- [x] **The download question answered No.** (First run 2026-11-24: the question was said whole, but "Yes, and also
      put its commands on the PATH" was chosen by mistake, so Coreutils was installed. Run again the same day: "You said
      no, so nothing was downloaded and nothing was changed"; "what tools did you download" said none is installed and
      that Coreutils was removed again that day, though its first sentence, "has not downloaded or installed any tool",
      does not fit a day on which it did.) "download grep". Listen to the whole question, then answer "No, do
      nothing". Then "what tools did you download": none.
- [x] **A chain of three links.** (Run 2026-11-24: the three steps were said first, opening Notepad was asked about
      and then done, the Recycle Bin counted, the tray read with its hidden icons, 20 seconds in all. Found: the
      overview says "3 steps" and the steps then say "Step 1 of 4" with the answer counted; and at the end the focus
      was on Notepad's File menu, because bringing Notepad back to the front taps Alt. Fixed the same day; run again on
      the next build: "You are on the document Text editor", the arrow keys in the document. VisionClaw also kept the
      request as a learned chain, as it went well twice, and said so.) "open notepad, check the recycle bin, then read
      the system tray". Before anything
      happens: "VisionClaw will do this in 3 steps", each step numbered, and which of them change something. Then
      "Step 1 of 3" and so on; Notepad opens, the Recycle Bin is counted, the system tray is read. At the end you are
      told where you are. Press NVDA+Alt+P while it runs: it says which step it is on.
- [x] **The skills window by place.** (Run 2026-11-24: as written, the owner: "everything checks out".) In Notepad,
      press NVDA+Alt+I. The first control is Show. Down Arrow to "For
      where I am now", Tab to Group: its group names Notepad and text editors. Show "By kind of program", Tab to Group,
      Tab to Skills, Tab to About this skill: each is said with its label. Show "Chains of steps": the chains, and About
      this skill says the chosen one step by step. Alt+W, Alt+G, Alt+S and Alt+A go to the four controls; Escape closes.
- [x] **The tools window.** (Run 2026-11-24: read well line by line; it said nothing is installed, what can be
      downloaded, the room, and the words to get or remove a tool. It does not list tools that were on the computer
      already, and its first sentence does not fit a day on which one was installed and removed.) NVDA+N, Preferences,
      Settings, VisionClaw. Tab to the button "Tools VisionClaw downloaded"
      and press Space. The window says, line by line, what VisionClaw installed (nothing yet), what was on this
      computer already, how much room it takes and the words that remove a tool. Nothing is downloaded or removed
      from it. Escape closes it.
- [x] **A native helper asked for in words.** (Run 2026-11-24: No ran nothing; Yes gave the summary in a second, the
      focus stayed in Notepad. The Ask window closes on Enter, so the refusal was tried in NVDA's own Settings window:
      refused, nothing run, but the user was asked to skip, try again or stop, and the answer lost the reason; fixed the
      same day, with tests/test_refused.py.) In Notepad: "use the native helper on this window". The question says
      it is a last resort, what the helper looks at and that it only looks. Answer No: nothing runs. Ask again, answer
      Yes: within a second or two the summary is said, and the focus is still in Notepad. Then the same request in the
      Ask VisionClaw window itself: refused, nothing asked, nothing run.
- [x] **An answer that would have named a made-up number** (Phase 9). (Run 2026-11-24 inside NVDA with Qwen3.5 2B as the
      vision model and Qwen3.5 4B as the coder, both downloaded that day; "VisionClaw only suggests". The leap year and
      the capital of Italy: "Nothing that was found answers that", with the nearest thing found; no number and no name
      made up. The build: no number made up, but an add-on's help that names "build number" was given though Windows
      had said build 26300 (fix 10, a test that failed on the code before it: Windows' own passage says "build number");
      with that build, "This computer runs Windows 11 26H2, build number 26300." VisionClaw then learned a skill from it
      "went well 2 times", counting the wrong answer before as well: a finding.) In VisionClaw's settings, set "Which model does
      each job" to "The models I chose in the models window; VisionClaw only suggests", so that VisionClaw does not pick
      another; then choose Qwen3.5 2B for both jobs in the models window, NVDA+Alt+M. Then: "how many days are there in a leap year", "what's the capital of italy" and "which build number is
      my windows". The first two must not say 366 or Rome unless the answer says it found them: VisionClaw answers only
      with what it looked up, or says that nothing it has is about the question. The third must say 26100, read from
      the computer. VisionClaw's log (say "open your log") says where a number or a name was held back.
- [x] **A PowerShell script written by Qwen3.5 4B** (Phase 9). (Run 2026-11-24 inside NVDA, the 2B choosing and the 4B
      as the coder. First the 2B, which is never given "none", was made to take the text search, which looked for the
      words "older than a year" in the files; the 4B was never asked (fix 11, two tests that failed on the code before
      it: a script the user asked to have written is written where a very small model chooses). With that build the 4B
      wrote it: Get-ChildItem -LiteralPath $folder1 -File | Where-Object LastWriteTime older than a year | Select-Object
      Name; checked as only looking, asked, run: nothing, which is true (the Downloads folder is empty); the second try
      wrote the same script and it was not run again. Findings: the answer said "the first did not work: It wrote
      nothing" where it should say that no file is older than a year; with reasoning High the 4B's thinking ran long and
      repeated itself, and was shown whole in the progress.) Choose Qwen3.5 4B for both jobs, as above. Then "write
      a powershell command that lists the files in my downloads folder that are older than a year". The question says
      that a model wrote the script, names the folder, and says that it only looks; choose "Read me the exact script",
      then Run it. The answer lists the files, or says there are none. Before, the 4B said that a larger model could
      write it. Afterwards choose Qwen3.5 9B again in NVDA+Alt+M, and "Which model does each job" as it was.
- [x] **A check after every change** (the read-back session, 2026-11-23). In Notepad: "press control+end", then "type
      hello there". After the keys the answer says "Afterwards, you are on" and where the focus is; after typing it
      says whether the text is in the field. Then "turn on dark mode" (asked first; say No): nothing changes, and
      nothing claims it did. (Run inside NVDA on 2026-11-24: the keys and dark mode as written. Typing found three
      faults, each fixed with a test that failed on the code before it: VisionClaw typed while its question window was
      closing (fix 7, 7c); a step whose own look saw no change counted as gone well, and a skill was learned from it (fix
      7b); and Windows 11's Notepad takes no text typed as characters (fix 9, below). With the build of fix 9 the text
      went in, and the read-back said so.)
- [x] **Checked before acting** (the owner, 2026-11-24: VisionClaw reads the program, the window and its class, the
      control's kind, class, name and states, and browse or focus mode before it acts). In Notepad's text, "type hello
      there", Yes: the text is in Notepad. Press Windows+R, then Tab until NVDA says the OK button, then ask "type
      hello": nothing is asked and nothing is typed, and the answer names the button "OK"; Escape closes the Run dialog.
      On a web page in browse mode, away from any field, ask "type hello": nothing is typed, and the answer says the page
      is in browse mode, with Enter on the field or NVDA+Space. (All three run inside NVDA on 2026-11-24 with the build of
      fix 9. Notepad: typed by the second way; VisionClaw's log showed Notepad in front, the keyboard focus on
      RichEditD2DPT and no key held, and the characters (VK_PACKET) reached nothing; pressed as keys one by one they went
      in, and the answer said so. The OK button and browse mode: nothing typed, the sentence said whole, not tried again
      and not put to the user again. Both answers end with "This could not be done: type hello", which repeats the
      sentence before it: a small finding.)
- [ ] **Only if you say yes at that moment: the real Microsoft Coreutils install, and its removal.** (Partly run
      2026-11-24: installed inside NVDA by a yes chosen by mistake, with the PATH: 79 commands, 8.9 MB, find and sort as
      they were, grep answered; removed at the owner's word by VisionClaw's own removal from a terminal
      (tools/tools_try.py --remove): folder, PATH entry and Windows' entry gone. Not run: grep used, "what tools did you
      download", and "remove coreutils" inside NVDA.) "download grep",
      "Yes, download and install it". If Windows asks about administrator rights, you answer it yourself. NVDA+Alt+P
      says that it is installing. The answer says how many commands, that the system PATH is as it was, what grep
      answered, and the room it takes. Then "use grep to find the lines that mention budget in my documents folder":
      asked first, grep's own lines are said. "what tools did you download"; then "remove grep": asked, removed, and the
      answer says nothing is left. The tools window says nothing installed.

## NVDA's own log (3.70; added to the plan 2026-11-24)
- [x] With NVDA's logging level Off (NVDA settings, Privacy and Security): "what errors did NVDA log" says that logging
      is off and where to turn it on, offers to open that panel, and does not change the level itself. (Run 2026-11-24
      inside NVDA, the level set to Disabled by the owner: the question said the level is Disabled and VisionClaw has
      nothing to read; after "Yes, open them" the page opened with the focus on the Logging level combo box, and nothing
      was changed. A small finding: after the answer VisionClaw waited the whole two seconds for Notepad to come back.)
- [x] With the level on Info: "what errors did NVDA log", "which add-on caused that error", "did NVDA freeze",
      "what happened the last time NVDA ran". Each says only what the log has, names the add-on, and never says
      what you typed or what was spoken. (Run 2026-11-24 inside NVDA: each said only what the log has; nothing typed or
      spoken. Findings: the one error, NVDA's Add-on Store reporting Access8Math's store data as malformed, was said to
      come from no add-on, though it names Access8Math; and "1 errors". The run also showed that VisionClaw picked the
      small 2B to plan over the 9B (fix 12).)
- [x] Turn a setting off and on, then press NVDA+F1 on a control and ask about it: the developer info is used, and a
      password field's value is never said. (Run 2026-11-24 inside NVDA: NVDA+F1 in Notepad's text, then "what does
      NVDA's developer info say about the last control I checked": kind, states, interface, classes, patterns, product
      and version, and the add-on class NVDA uses there (Markdown Navigator's MarkdownEditorOverlay); none of the text.
      In Chrome's password field: "Its value is not said, because it is a protected field.")
- [x] VisionClaw's settings: the watch for errors is off at first; turned on, an error an add-on logs is said in one
      sentence, not again for that add-on within the quiet time, never about VisionClaw's own errors, and never while
      the microphone is open. (Run 2026-11-24 inside NVDA with "Say when NVDA logs an error" checked, and the Add-on
      Store, which logs an error about Access8Math's store data each time it loads: "NVDA logged an error." was heard
      once NVDA had read the store out. Opened and closed at once, nothing was heard: the sentence waited in NVDA's
      speech queue behind the store's reading and Escape silenced it, and since it is said once a minute it was lost.
      Findings: the watch writes nothing of what it says to VisionClaw's log; a sentence that is cut off is not said
      again. Not run: VisionClaw's own errors, and the microphone open.)

## A whole program made accessible, window after window (3.71; added to the plan 2026-11-24)
- [x] In a program with several windows: "learn this program's windows" or "make this whole program accessible":
      the window in front is learned and put on the program's map; the plan names the fixes for all its windows,
      the simplest first, and what no add-on can fix with what to do instead. (Run 2026-11-24 inside NVDA in Notepad,
      "make this whole program accessible": the window was learned (45 controls), put on Notepad's map in the access
      notes, and the plan had 2 steps, the simplest first. Findings: the answer was only "You said no, so nothing was
      changed.": what the learning found, said in the progress, was left out of the answer once the fixes were declined;
      two controls without a name were judged from their picture alone to be dragged, which nothing NVDA reports says;
      the fix "a key that presses Close Tab" duplicates Notepad's own Control+W, which was not named; a line of NVDA's log
      about Chrome's password field came with Notepad's result (no value in it, but about another program); and "Steps
      that what you asked VisionClaw to remember is about come first." is not a sentence.)
- [x] "fix this program": one question for all of it; then a fix made in one window works in another of the program
      (a control named in one window keeps its name in the others). (Run 2026-11-24 as part of the request above: one
      question for all of it, naming the key (NVDA+Alt+1 presses Close Tab, only in Notepad); the owner chose "Do not
      make them" and nothing was made. Not run: a fix made and used in another window of the program.)
- [x] With following on (tell is the default) for a program you asked about: move to another window of it; after a
      moment it is learned quietly or with one sentence, never while a request runs, and no fix is made by itself. (Run
      2026-11-24 inside NVDA. First nothing: the owner's setting was "Only when I ask", though "tell" is the default.
      With "Learn it and tell me in one sentence", Control+O in Notepad: the Open dialog was learned by itself and the
      sentence was said; from the log and the code it was "VisionClaw learned this dialog of notepad: 2 problems, 2
      steps for it in the plan. Say: make the planned fixes for this program." Nothing was made. Findings: the sentence
      is not written to VisionClaw's log, and the owner could not catch all of it; one of the two problems, an edit field
      without a name (control 1148), may be the file name field that NVDA labels from its combo box; Notepad's notes
      record that making the fixes "helped here" though the owner had said no.)
- [x] "learn this window" alone still inspects one window, and "learn about this program" still goes to the notes
      from the internet, after its question. (Run 2026-11-24 inside NVDA in Notepad. "learn this window": that window
      inspected and put on the map, which then held both windows learned, and the answer said all of it. "learn about
      this program": Notepad identified; the question named everything sent (the name to Wikipedia, Wikidata, up to 6
      pages of the program's own site, no search engine, the internet address seen as in a browser); No: "VisionClaw
      did not go online and no notes were made.")

## Learning by itself (7.7b; added to the plan 2026-11-24)
- [ ] Answer the same way three times on two days to a question VisionClaw asks (as "use what is here" for a tool):
      one sentence says what it noticed; "that is wrong" right after forgets it for good. (Not run: it needs two days.)
- [x] Say "shorter" three times after answers: an instruction for answers is learned and said once; "what did you
      learn" lists it with what it came from; "undo that" takes exactly it away. (Run 2026-11-24 inside NVDA: after the
      third "shorter" the answer said once that from now on answers are told "Keep answers short ..."; "what did you
      learn" listed it with "from 3 requests on 1 day", besides two skills and a chain learned earlier; "undo that"
      asked "Forget this, which VisionClaw wrote down by itself? Keep answers short ...", and the owner kept it. A fault:
      each "shorter" was sent to a model, which chose to change an NVDA setting with "short" in its name (the user's no
      stopped it; with questions turned off it would have changed it). Fix 13, a test that failed on the code before
      it: a request that is nothing but a fixed correction of how answers sound is answered at once by plain code,
      "Noted: keep answers short.", and counted; one made of the user's own words, which may be a setting, is not.)
- [x] In a password field, a private browser window, a sign-in page, with the screen curtain on, and in a program on
      your own list ("never learn in notepad"): nothing is learned there, and nothing learned elsewhere is used. (Run
      2026-11-24 inside NVDA with a program on the owner's own list only: "never learn in notepad" said so and how to
      allow it again; in Notepad "what is browse mode" no longer followed the skill learned there. A fault: what worked
      before for the same words was still told to the model ("Earlier ... was done well this way"), and the look-up still
      gave a scratchpad line; the look-up gave memories too. Fix 14, two tests that failed on the code before it: in a
      private place the remembered plans, the memories and the scratchpad lines of a look-up are held back. "you may
      learn in notepad again" allowed it. Not run: a password field, a private browser window, a sign-in page, the
      screen curtain.)
- [x] "ask me before you learn", "learn quietly", "stop learning by yourself": each takes, and the setting How much
      VisionClaw learns by itself shows it. "Forget everything you learned by yourself" is always asked about. (Run
      2026-11-24 inside NVDA: each level said in words what it is now and where the setting is; after "stop learning by
      yourself" the setting showed Nothing; "learn by yourself again" put Automatic back; "forget everything you learned
      by yourself" asked first, and the owner said No.)

## The engine kept up to date, and FFmpeg (3.75; added to the plan 2026-11-24)
- [x] "which engine do you use": the build and where it is from, said by plain code. (Run 2026-11-24 inside NVDA:
      llama.cpp build 12676, the Vulkan build for Windows x64, downloaded that day, its folder and size; FFmpeg not
      there yet; the engine that came with VisionClaw, build 11435, named as also on this computer, with the words to
      switch back or remove it.)
- [x] "update the engine" (asks before it goes online; say yes only if you want the download now): the newer build is
      named with its size, asked about, downloaded, tested with your own models before it is used; then the older
      engines are deleted, the one that came with VisionClaw too (the question named them), the room made free is said,
      the folder engine of VisionClaw's data holds only the new one, and the add-on's own folder engine is gone. Then
      ask a question that needs a model: it answers with the new engine. "switch back to the older engine" says there is
      none to go back to. (Run 2026-11-24 inside NVDA, the owner saying yes: asked first whether to look on GitHub,
      then build 12686, 37 MB, ten builds newer than 12676, with the test and the two engines to be deleted named and
      that none would be left to go back to; tested with Qwen3.5 9B Q4_K_M on the card in 5 seconds, its form and a
      small picture; builds 12676 and 11435 deleted, 179 MB free; the engine folder holds only b12686, and the add-on's
      own folder engine is gone. Then "what is focus mode" was answered with the new engine running the 9B, and
      "switch back to the older engine" said there is no other engine to go back to. Finding: the engine's log of the
      test, test.log (5 KB), stays in the engine folder.)
- [x] "get FFmpeg for video": its size, source and licence are said before anything is downloaded. (Run 2026-11-24
      inside NVDA: first asked whether to look on FFmpeg-Builds' page on GitHub, saying nothing about the user is
      sent; then FFmpeg 9.0.2, 74 MB, from github.com/FFmpeg-Builds/FFmpeg-Builds, the GNU Lesser General Public
      License version 3, PATH not changed, how to remove it. The owner said yes to both: downloaded, both programs
      started and said their version; 151 MB on the disk.)
- [x] The setting "Look for a newer engine, llama.cpp" is "only when I ask" at first; on the daily choice, a newer
      build is only said in one sentence when NVDA starts, at most once a day. (Run 2026-11-24 inside NVDA: the setting
      showed "only when I ask". Not run: the daily choice.)

## More models, and what each is like on this computer (3.73; added to the plan 2026-11-24)
- [x] The models window: what VisionClaw found about this computer is said once at the top; every model has Q4_K_M
      and Q6_K in the quant list with a speed guess, said to be a guess; mixture-of-experts and abliterated models
      have their labels in words. (Run 2026-11-24 inside NVDA, reached with NVDA+Alt+M and then "Choose or download
      other models": the top text ended with 31 GB of memory, the RTX 5060 with 8 GB, the Radeon 780M with 16 GB,
      which chip is used first, drive C: as an SSD with 722 GB free, and that the speeds are rough guesses beside
      speech; the lists and their labels as written, the owner said.)
- [ ] Choose a model too heavy for this computer: the facts are said and you are asked whether to try it anyway, with
      No as the default; a drive without room stops the download with how much room is needed. (Not run: on the
      owner's computer (31 GB of memory, an 8 GB card, an SSD) fitcheck finds no model of the catalog too heavy; the
      slowest, Qwen3 14B Q6_K, is guessed at 3.7 words a second. Pressing Download would have downloaded it.)
- [x] "Look for newer models": asked first, names Hugging Face and how many pages are read; a found model is said to
      be not tried by VisionClaw's makers, and nothing is downloaded until you press Download. (Run 2026-11-24 inside
      NVDA: as written, the owner said; nothing was downloaded.)
- [x] Every generation of Qwen: "Look for newer models" finds Qwen4 35B A3B, its quants in folders and split into two
      parts, and names the dense models above 9B. (Run 2026-12-06 inside NVDA on test-2026-12-06a, the owner's models
      removed on purpose: "5 new Qwen models were found and added to the lists: Qwen4 35B A3B, Qwen3-VL 8B Instruct
      abliterated, Qwen3-VL 4B Instruct abliterated, Qwen3-VL 2B Instruct abliterated, Qwen3-VL 8B Instruct", 16 larger
      models named, "1 more were left out", "There are more to look at". Read afterwards in the add-on's
      data/models/offered.json: Qwen4 35B A3B in UD-Q4_K_M 35.2 GB and UD-Q6_K 50.9 GB, two parts each, with its
      projector, for both jobs, found 2026-12-06. Finding 61: the one left out was
      Huihui-Qwen3-Omni-30B-A3B-Instruct-abliterated, whose ids were longer than the 44 letters allowed; the limit is now
      60, and why a model is left out is written to VisionClaw's log. Nothing was downloaded.)
- [ ] NVDA+Alt+U offers a newer version, downloads it after Download and install, and NVDA's own install question
      comes up. (Run 2026-12-06 inside NVDA on test-2026-12-06b, offering 1.23.3: finding 62, no install question came
      up, and nothing had been downloaded into data/updates; VisionClaw's log held no trace of the update, so where it
      stopped is not known. Each step is now written to VisionClaw's log (1.23.4); run again.)
- [ ] A model downloads over four connections at once (1.23.4), goes on after a stop and is checked. (Not run inside
      NVDA; tested against a local server, tests/test_download.py. The owner found a model download very slow on
      2026-12-06. Read from the disk that day at 10:30, on 1.23.4: the stopped download of Qwen3.5 9B abliterated
      Q4_K_M and its projector had gone on and finished by 10:24:33, both files with the catalog's size and SHA-256.
      Not ticked: it was not timed, and the owner has not said what the models window told him. The owner said on
      2026-12-06 at about 11:40 that Qwen3.5 9B abliterated is shown as chosen in the models window; what the window
      said while it downloaded is still not reported, and no request has been asked of the model yet. On
      2026-12-08, on 1.23.5, the downloaded model loaded in 4.7 seconds and answered a request, so its file is whole
      and usable. Still not ticked: the download was not timed, and what the window said during it was not reported.)
- [x] Every generation of Gemma: "Look for newer models" says in its question that it looks for Qwen and Gemma models
      in five lists; today it adds no Gemma model (none newer than the built-in Gemma 4 exists) and names Gemma 4 12B and
      31B, and their abliterated twins, among the larger models. (Run 2026-12-08 inside NVDA on 1.23.5, NVDA+Alt+M then
      Alt+N. The owner said the window asked before it went online and he said yes; he did not read the question back,
      and the installed dialogs.py has the wording "new Qwen and Gemma models of every generation: {lists} lists".
      The result, pasted by him: no newer models on VisionClaw's list (dated 2026-12-06); on Hugging Face 5 found models
      added (Qwen3-Omni 30B A3B Instruct abliterated, Qwen3-VL 4B and 2B Instruct, Qwen3 4B Instruct 2507, Qwen2.5-VL 7B
      Instruct); 20 named as larger, among them Gemma 4 12B and 31B and both their abliterated twins; Qwen4 35B A3B not
      named as new; 1 left out (Qwen2.5-VL 3B of Unsloth, licence not Apache 2.0, by VisionClaw's log; Qwen's own
      Qwen3-VL 4B and 2B have no Q6_K, so Unsloth's were taken); nothing downloaded. Found: "1 more were left out", one
      written as many; corrected the same day with a test that failed first, in no build yet. Not reported: whether the
      list shows Qwen4 35B A3B once and not as found.)

## A typed slip, a command the words name, one model in the summary (1.23.5 and after; added 2026-12-08)
- [x] A word typed wrongly is read as the word meant, and that is said: "What tiime is it?" is answered as "What time
      is it?", and the answer begins "Understood as: What time is it?". (Run 2026-12-08 inside NVDA on 1.23.5. The
      progress said: You said: "What tiime is it?". Understood as: What time is it? VisionClaw's log: 'tiime' as 'time'.)
- [x] An NVDA command the request's own words name runs without a question about the model's choice. (Run 2026-12-08
      inside NVDA on 1.23.5: "What time is it?", the model chose the command dateTime among four found; VisionClaw's
      log says "run_command checks before it acts itself: held against the user's words"; no question came up; NVDA
      said the time.)
- [ ] An NVDA command the model chose and the request does not name is asked about, whatever the settings say, in a
      question that begins "Your request does not name the NVDA command" and ends "Run it?". (Tested with stand-ins,
      tests/test_nvda_stub.py. Tried 2026-12-08 inside NVDA on 1.23.5 with "How much power do I have left?": no
      question, rightly, because the plain code that finds commands found power_usage for the word "power" (a command
      of an add-on), so the command counts as named; the model chose power consumption where the battery report was
      likely meant, a choice among what the words found. Tried next with "run the command that says which program I'm
      in", whose words find none of NVDA's own commands: the model chose "say where you are" (focus_info) instead and
      answered rightly, Program claude, with no command run. The question comes only where the model searches for
      commands with words of its own, which an everyday request rarely makes it do; left open.)
- [x] A program, folder or settings page the model chose and the request does not name is asked about in a question
      that begins "Your request does not name"; a found thing the request names word for word is opened. (Tested with
      stand-ins. Run 2026-12-08 inside NVDA on 1.23.5 with "open something I can write a letter in": **failed**.
      find_thing found nothing with the user's words, the model searched again with "Notepad", and the question was
      only the usual "Open Notepad, a tool of Windows?" (VisionClaw's log). In a recipe the check took what find_thing
      found as found by the user's words. Corrected the same day: find_thing keeps the words it searched with, and a
      thing found by other words is held against the step's own words (computertools.thingChecked); a case failed on
      the old code first. In no build yet; to be run again on the next build. He answered no; nothing was opened.
      Run again 2026-12-08 at 17:49 on test-2026-12-08a: **failed again**, the usual question only, and he said yes, so
      Notepad opened. With "One small question at a time" on, code filled in the one thing found (shapes.ONLY_ONE),
      and the check took a thing code filled in for the user's before it looked at the search's words. Corrected the
      same evening (a thing code filled in is checked like the model's choice); a case failed on the old code first.
      To be run again on the next build. Run again 2026-12-08 at 18:42 on test-2026-12-08b: **passed**. find_thing found
      nothing with the user's words, the model searched again with "Notepad", and VisionClaw's log says "Notepad was
      found by words the model wrote, 'notepad', not by the user's own words: asked about, whatever the settings say"
      and asked "Your request does not name Notepad; the model chose it. Open Notepad, a tool of Windows?". He answered
      no; nothing was opened. The other half, a found thing the request names word for word, was not run inside NVDA.)
- [ ] With one model on the computer, the settings and the window of the models on this computer say "1 model", not
      "1 models". (Found 2026-12-08 inside NVDA on 1.23.5: "1 models, 6.1 GB on disk in all." Corrected the same day;
      the correction is in test-2026-12-08a and was not run inside NVDA yet; tests/test_models_window.py with the real
      wxPython.)
- [ ] After models are removed in the window of the models on this computer, VisionClaw's log says which, how much
      room came free and which models are chosen now. (Added 2026-12-08; in test-2026-12-08a, not run inside NVDA yet.)
- [ ] A window the model chose and the request does not name, one of several open windows the request names, and
      something to do with a window that the request does not say (closing, most of all) are asked about, whatever the
      settings say; the question begins "Your request does not name the window", "Your request names more than one
      open window" or "Your request does not say to". "Close Notepad" and "switch to Firefox" work as before, with no
      new question. (Added 2026-12-08; in test-2026-12-08a, not run inside NVDA yet; tested with stand-ins.)
- [x] Keys the model chose and the request does not name are asked about, whatever the settings say, in a question
      that begins "Your request does not name". (Run 2026-12-08 at 18:36 inside NVDA on test-2026-12-08a, in Notepad
      with a line selected: "copy this"; the model chose alt+shift+a, claiming it is NVDA's key for selecting the
      screen; the question was "Your request does not name alt+shift+a; the model chose it. Press alt+shift+a in the
      program?". The owner said yes, because he had been told to expect Control+C and to say yes; NVDA reported
      nothing changed. The check passed; the model's choice did not, see the next item.)
- [x] "copy this" presses Control+C. (Found 2026-12-08 at 18:36 on test-2026-12-08a: the model chose alt+shift+a,
      although the notes on Windows' keys say Control+C copies and a lesson in its own prompt said control+c had
      worked. The owner chose on 2026-12-08 "Yes, build and measure": an everyday edit word alone now gets its key from
      the notes on Windows' keys by plain code (docs/STATUS.md, "Everyday edit words given their key by plain code").
      Run 2026-12-12 at 08:25 inside NVDA on 1.23.6, with Qwen4 35B A3B picked, in Notepad with a line selected:
      "copy this"; the question was "Press control+c in the program?" with nothing before it, and VisionClaw's log
      shows the form filled in with control+c with no question to the model. Passed. The answer said "nothing NVDA
      can see changed": the clipboard is not read back.)
- [ ] An add-on or app helper the model chose and the request does not name is asked about before it is removed,
      whatever the settings say, in a question that begins "Your request does not name"; one the request names is the
      one removed. (Added 2026-12-08; tested with stand-ins; in no build yet.)
- [x] "close this" closes the window in front after the usual question, with no question about the model's choice:
      "this" names the window in front and "close" the action. (Run 2026-12-08 at 18:36 inside NVDA on
      test-2026-12-08a: the job window_action, VisionClaw's log "The user's own words name the window *aja - Notepad",
      the question "Close the window *aja - Notepad?"; the owner said yes and Notepad closed.)
- [ ] A synthesizer or braille display the request names is the one switched to, whatever the model wrote; one the
      request does not name ("use a different synthesizer") is switched to only after the question, which then begins
      "Your request does not name the synthesizer". (Added 2026-12-08; not in a build yet, not run inside NVDA; tested
      with stand-ins.)

## Everyday skills (4.3; added to the plan 2026-11-24)
- [x] "how do I read this book", "I can't hear anything", "help me print this", "copy this and paste it in notepad":
      each is guided by its skill, keys as NVDA names them, and a how-question presses nothing. (Run 2026-11-24 inside
      NVDA in Notepad, the owner's setting One small question at a time on Always, so answers quote what was looked
      up. "how do I read this book": the skill was chosen and nothing was pressed, but the answer was "Nothing that was
      found answers that" with the key table of the braille display b.book as the nearest, matched by the word book;
      and a skill was learned from it as "went well 2 times". "copy this and paste it in notepad": every key asked
      about; the first form sent "Copy this" as keys and was refused, then Control+C; the paste was chosen as Alt+E, P,
      which left the owner on the menu item Paste in the open Edit menu, and nothing was pasted (the look afterwards
      said where he was); nothing checked first whether anything was selected. "help me print this": Control+P after
      a yes; NVDA froze for 15.5 seconds in the add-on Markdown Navigator (navigator.py, makeTextInfo, asking Notepad
      for the text at the caret as its Print dialog opened), which VisionClaw read from NVDA's log and said; then NVDA
      restarted. Not run: "I can't hear anything". Rerun 2026-12-01 on the build with the fixes, reasoning High: "copy
      this." with nothing selected: Control+C refused and not pressed, with how to select; with text selected: pressed.
      The first form still sent "copy this." as keys, and its error named six keys as examples, against the rule on
      examples after a failure: fixed the same day. The paste and "how do I read this book" are to be run again.
      Rerun 2026-12-01 on the next build: "press alt+e, then p." gave the form "alt+e, p" from plain code, the menu was
      waited for, Paste was chosen, the text was pasted and the focus was back in the document. Passed.)
- [ ] A skill with steps (one of the six) runs its steps only when your words ask for the thing itself, and every step
      that changes something still asks. (Not run as such: in the run above no skill ran its own steps; every step
      that changed something asked.)

## The portable copy (3.43; added to the plan 2026-11-24)
- [x] VisionClaw's settings, Make a portable copy: the window says what goes in, with the size measured now; room on
      the drive and FAT32's 4 GB limit are checked before the copy starts. (Run 2026-11-25 inside NVDA: 155 files, 12.8
      GB in all, each part with its size measured then, the settings that come along, both kinds explained, FAT32's
      limit and the copyright of the downloaded lessons said.)
- [ ] Make the one-file copy: the progress bar is reported, Cancel stops it and leaves no half file; the finished
      .nvda-addon installs on another computer after NVDA's own question, with the models, memories, skills, notes and
      settings. (Partly run 2026-11-25 inside NVDA: the copy into Downloads was made whole, 697 files, 13.6 GB, in 17
      seconds on the owner's SSD, so there was no time to press Cancel; a copy pointed at C:\Program Files\NVDA failed at
      once with nothing harmed, but its sentence holds Python's own "[Errno 13] Permission denied" instead of plain
      words, a finding. Not run: Cancel, and the install on another computer.)
- [ ] Into a portable NVDA: an installed NVDA and the running one are refused with a sentence; a portable NVDA starts
      with VisionClaw and everything in it. (Not run: the try with C:\Program Files\NVDA was made with the one-file kind
      still chosen; no portable NVDA is on the computer.)

## The use cases: settings of Windows, programs, NVDA from outside (7.8; added to the plan 2026-11-24)
- [x] "is dark mode on", "what is my time zone": read and said, nothing asked. (Run 2026-11-25 inside NVDA with
      Qwen3.5 9B: "Programs are set to the light mode and Windows itself to the light mode."; "The time zone is
      (UTC-05:00) Eastern Time (US & Canada) (Eastern Standard Time)." Both through ps_look, nothing asked.)
- [x] "turn on dark mode" (Windows itself): asked first with what changes; read back afterwards; "undo that" puts it
      back. "turn on dark mode in this program" stays the program's control. (Partly run 2026-11-25: written as one
      word, "turn on darkmode" went to NVDA's own settings; no NVDA setting is about dark mode, the model could choose
      only among unrelated ones, set_setting refused each rightly, and it went round three times with two questions
      before "This could not be done". Nothing changed. Two findings: "darkmode" is not read as "dark mode"; set_setting
      should stop at once where no found setting relates to the words. Then, two words, "turn on dark mode": asked
      first with both values named, after "Run it" read back, each from 1 to 0, with "say: undo that". That part
      passed. "undo that" put back only SystemUsesLightTheme, the newest of the two entries the script recorded;
      programs stayed dark (read from the registry). A second "undo that" after NVDA had restarted said the part that
      runs PowerShell was not ready, the model then wrote "null" for the user's words, and the answer said VisionClaw
      had not changed that. Three findings. "in this program" not run inside NVDA; tests/test_usecases.py holds it.)
      (Rerun 2026-12-01 on the build with the batch of fixes: "turn on dark mode." with a full stop went to NVDA's own
      settings, and the browse-mode highlight was "changed" from on to on; "undo that" said it was already on. Three
      findings, fixed the same day: a sentence's full stop no longer hides an ability, "mode" alone no longer ties a
      request to a setting, and a setting already at the value is said to be so. To be run again on the next build.
      Rerun 2026-12-01 on that build: "turn on dark mode." went to the Windows ability, asked, read back both values from
      1 to 0; "undo that" put back both in one request, and the registry read afterwards held 1 and 1. Passed. Not run:
      "undo that" after an NVDA restart, which the stub harness holds.)
- [x] "end notepad": the question says that unsaved work is lost; NVDA and Windows' own programs are refused.
      (Run 2026-11-25 inside NVDA. "end notepad" names none of the ability's starting words, so the model chose
      press_keys Alt+F4, asked, and the owner's No changed nothing: safe, but not this item. "force close notepad"
      reached end-program {name: notepad}; the question said "it ends the program notepad; what was not saved in it
      is lost. VisionClaw cannot put this back afterwards."; No, nothing changed. Passed. "force close explorer" was
      refused without a question: "VisionClaw does not end this program: Windows, NVDA or sound needs it." NVDA itself
      was not tried inside NVDA, on purpose: tests/test_pscheck.py holds it.)
- [x] "which add-ons does NVDA have, from its folder": only version lines and section names are read, never a value.
      (Run 2026-11-25 inside NVDA. Those words went to nvda_info, whose result was whole, 25 add-ons, but whose quoted
      answer stopped at "Dr." of "Dr. Sbaitso": a finding against the rule that nothing is cut. "list the add-on
      folders in nvda" reached the ability: 25 folders, each with only its version line, said whole. Lesser finding:
      the line is said raw, "version = 5.0", one with quotes.)
      (Rerun 2026-12-01 on build 18, reasoning High, Qwen3.5 9B, one small question at a time Always: "which add-ons does NVDA
      have?" went to nvda_info, and the answer said all 26 add-ons whole, past "Dr. Sbaitso" to VLC Media Player. Passed.)

## New settings controls of the plan (7.8; added to the plan 2026-11-24)
- [x] Each control of VisionClaw's settings added by the plan is read with its label and keeps its value after OK:
      how chains are asked about, the PowerShell question, the PowerShell rounds, the stall watchdog, the room tools
      may take, how much VisionClaw learns by itself, and the button Tools VisionClaw downloaded. (Run 2026-11-25
      inside NVDA by the owner: every control read with its label and value; the PowerShell rounds changed from 6 to
      10, kept after OK and reopening, and set back; the button opened its window and Escape closed it.)

## Built from the audit of promised features (2026-11-24; not released)
- [x] In a dialog with a combo box (a program's Output device, a language list): "set the output device to Headphones
      in this program". Asked first; the focus goes to the combo box; it is moved with the arrow keys and read after
      every press; the answer says what it was and what it shows now. A choice it does not have: its choices are said
      and nothing changes. Where it tells NVDA none of its choices and the choice never comes up, it is put back.
      (Run 2026-11-25 inside NVDA in Notepad's Save as, Encoding: FAILED. "set the encoding to UTF-16 LE in this
      program" asked, focused the box, pressed, then stopped one press short: "The focus left Encoding: ... It shows
      UTF-16 BE now", though the focus was on the box; it had been UTF-8 and was left changed. "set the encoding to
      Klingon" stopped the same way before its first press. The box told NVDA none of its choices. Likely cause: the
      dialog takes its focus back after VisionClaw's question closes. A finding for the batch; to be run again.)
      (Rerun 2026-12-01 on the batch build: stopped the same way. Its new log line showed NVDA's focus on the item
      "UTF-16 BE" of the box's own drop-down list, a window of the class ComboLBox, whose parents never reach the box:
      fixed the same day; to be run again on the next build. "Request: set the encoding to klingon ..." with a pasted
      label was planned by the model instead, with nothing changed: handed to the typo session.)
      (Rerun 2026-12-01 on the next build: "set the encoding to UTF-16 LE in this program." asked, went through the
      choices and said "Encoding: was UTF-8 and now shows UTF-16 LE." Passed. "Request: set the encoding to klingon in
      this program." had its label left out by the typo session's line, went through the box and said "No choice called
      klingon came up ... after going through its 2 choices. It was put back to UTF-16 LE": nothing changed, but the
      box has five choices, so the walk may stop early; checked next with UTF-8 with BOM.)
      ("set the encoding to UTF-8 with BOM in this program." from UTF-8: "No choice ... after going through its 4
      choices", though it is the next one down: the first press showed nothing new and the walk turned up. Fixed the same
      day; to be run again on the next build.)
      (Rerun 2026-12-01 on build 18, reasoning High, Qwen3.5 9B: "set the encoding to UTF-8 with BOM in this program."
      from UTF-8, decided by plain code, asked, "Encoding: was UTF-8 and now shows UTF-8 with BOM." Passed. "Request: set
      the encoding to klingon in this program", run twice, each in a newly opened Save as: the label left out, decided by
      plain code, asked, all five choices gone through (the log read each press), "No choice called "klingon" came up in
      Encoding: after going through its 5 choices. It was put back to UTF-8, so nothing was changed." Passed. Finding 52,
      fixed the same day with a test that failed on the old code: the first run learned a skill for those words, which
      plain code decides anyway once the label is left out (the curator held only the words with the label against plain
      code), and its name was cut in the middle, "Learned: Request: set the encoding to klingon in this progra"; the curator
      now holds the understood words against plain code too, and a learned name is never cut (curator.learnedName). The
      second run followed that learned skill, with the same right result.)
      (Rerun 2026-12-03 on the test build of that day, reasoning High, twice in one Save as: "set the encoding to klingon
      in this program": decided by plain code, asked, all 5 choices gone through, "No choice called "klingon" came up in
      Encoding: after going through its 5 choices. It was put back to UTF-8, so nothing was changed.", and nothing learned
      (no line of the curator in the log; the skill learned on 2026-12-01 with its cut name, whose words begin with the
      pasted "Request:", was not used). Passed; every part of this item is now passed by a real run. Finding 58, the words
      at the end: NVDA's focus was on the item of the box's own drop-down list (class ComboLBox), so the landing said
      'You are on the list item "UTF-8" in the window "Save as"', and the second time, NVDA's foreground being the combo
      box itself, '... in the window "Encoding:"'; it should name the combo box and the dialog. The next line.)
- [x] After a choice in a combo box whose own drop-down list has NVDA's focus (Notepad's Save as, Encoding): the words at
      the end name the combo box, what it shows and the dialog, not "the list item" or the box as the window: 'You are on
      the combo box "Encoding:" in the window "Save as" ...; it shows ...'. (Finding 58, 2026-12-03; fixed the same
      day in gototools.spot, which finds the box with Windows' own GetComboBoxInfo and the dialog with GetAncestor, with a
      test that fails on the old code. Run on 2026-12-04 on the test build of that day, "set the encoding to klingon in this
      program" in Notepad's Save as: all 5 choices, UTF-8 put back, and at the end 'You are on the combo box "Encoding:" in
      the window "Save as" of notepad; it shows UTF-8.' Passed.)
- [ ] On a shopping page with a size combo box: "choose the Large size" says the words "set the Size to Large in this
      page"; say them: does it choose there in browse mode? (Not run yet: choosing in a combo box failed in a dialog,
      the item above, for a cause that would apply here too; to be run on the build with the fixes.)
- [x] In a dialog whose pages are a list or tree of categories (NVDA's own settings, or a program's Options): "turn off
      ... in this program" for an option on another page: the categories are gone through and the page is said; the
      page you were on is shown again where nothing fits. "go to the Privacy page" in such a dialog.
      (Run 2026-11-25 inside NVDA in NVDA's own settings: FAILED. "go to the Privacy and Security page" showed it (the
      window's title said so) but answered "the window does not show it as chosen". "turn on font name in this program"
      went through "its 14 other pages" and did not find Document Formatting's "Font name"; General was shown again; the
      focused "NVDA Language" box had gone from "User default" to "Afrikaans" without the owner pressing a key; Escape
      threw it away and nvda.ini kept no language. Without "page", "go to the privacy and security" opened Windows'
      Privacy settings: handed to the typo session. Findings for the batch; to be run again.)
      (Rerun 2026-12-01 on build 18, reasoning High, Qwen3.5 9B: FAILED. "go to the Privacy and Security page", twice, and
      "go to privacy settings" from the General page (read as "go to the Privacy and Security page" against the window in
      front, as it must be: that part passed) each said "VisionClaw pressed the page Privacy and Security, but the window
      does not show it as chosen", and the window stayed on General. "turn on font name in this program" looked at all 14
      other pages, but the log showed the title "General" and the focus on the NVDA Language box after every one: no page
      was ever shown. The Language box did not change this time. Finding 53, fixed the same day with a test that fails on
      the old code: giving a category's item NVDA's focus (IAccessible accSelect) does not change NVDA's settings page while
      a control of the page has the focus; a page of NVDA's own settings is now chosen as NVDA's own Control+Tab chooses it,
      its list's item selected and focused (controltools._nvdaCategory, read from gui/settingsDialogs.py of NVDA 2026.3.1),
      and the page the user asked to be on takes the focus. Finding 54, fixed the same day with a test that fails on the old
      code: those three requests were each kept as gone well; a page that is not shown now counts as not gone well. A
      category of another program's dialog is still given the focus, as before, not tried in a real program. To be run
      again on the next build.)
      (Rerun 2026-12-03 on 1.23.2 as installed, reasoning High, Qwen3.5 9B, from the General page: "go to the Privacy and
      Security page", twice in two newly opened settings windows: decided by plain code, the page chosen as NVDA's own
      Control+Tab does, the title named Privacy and Security, the focus on its first check box, in 1 to 2 seconds. Passed,
      with one finding of the words: it ended "Tab moves into the page, through its controls" though the focus was already
      in the page (now "Tab and Shift+Tab move through its controls" where the focus is on a control of the page shown,
      gototools). "turn on font name in this program": FAILED. Every page was now shown and its title said so, but the
      walk saw only 14 of the categories, without General and those after Document Navigation, found no control on
      Document Formatting, did not show General again, and left the focus on General's hidden NVDA Language box; the answer
      added "A dialog came up. It says: Categories:." of the same window. Finding 55, fixed the same day with a test that
      fails on the old code: in NVDA's own window of categories the pages are read from its own list (every one) and the
      controls from the page shown itself, each as NVDA knows it (controltools._nvdaPages, _nvdaPageNodes); a control
      found on another page takes the focus. Why NVDA's objects left them out is not known (perhaps reported as off-screen).
      Finding 56, fixed the same day with a test that fails on the old code: the same window by its handle with another
      page shown is no dialog that came up (landing.otherWindow). To be run again on the next build.)
      (Rerun 2026-12-03 on a test build of the working folder with findings 55 and 56 fixed, version still 1.23.2: "turn
      on font name in this program" from General: all 29 categories read, add-ons' pages included, "Font name, on the page
      Document Formatting, was off and is now on.", the focus on the check box. Passed. "go to the Privacy and Security
      page": "... Tab and Shift+Tab move through its controls." Passed. "turn the equalizer down in this program", meant as
      a control on no page, found "Equalizer" and "Enable equalizer" on ReLoq C's page, asked which one, and left the focus
      on General's hidden NVDA Language box with ReLoq C shown. Finding 57, fixed the same day with tests that fail on the
      old code: among equals of the same kind the name that is the words exactly wins (controls.pick), so "Equalizer" is
      taken, and where several still fit on another page the first takes the focus and the page is named. Then, on the same
      test build, "turn the subwoofer down in this program" from General: "No control called "subwoofer" was found ... not
      on its 28 other pages", the usual question after a step that failed, and the answer said the focus was on the NVDA
      Language box of the page General, shown again. Passed. Every part of this item is now passed by a real run; finding
      57's fix is the next line.)
- [ ] On NVDA's settings with ReLoq C's page, from the page General: "turn the equalizer down in this program" shows the page
      ReLoq C, puts the focus on the check box "Enable equalizer" and says it is turned on or off, not up or down; "turn on
      the equalizer in this program" asks, then turns on "Enable equalizer", with the focus on it. (Finding 57, fixed on
      2026-12-03. Run on 2026-12-04 on the test build of that day: "turn the equalizer down" took "Equalizer", which on that
      page is a line of text above the equalizer's controls, not a control (read in ReLoq C's own code on the owner's
      computer: a check box "Enable equalizer", a combo box "Equalizer preset", three number boxes and a button): "is not a
      control that is simply on or off ...", no value, the focus not put on it and that said twice, the focus left on
      General's hidden NVDA Language box. Failed. Finding 59, fixed the same day with tests that fail on the old code: a line
      of text, a heading, a group or a pane is no control to set (controls.NOT_SET); a control found on another page takes
      the focus before anything is asked or pressed; where the focus could not be put is said once. The test's page now
      copies ReLoq C's real one; finding 57's test had made "Equalizer" a combo box. Run on 2026-12-04 on the test build
      04b: "turn on the equalizer in this program" turned on "Enable equalizer" and left the focus on it, but said "The
      focus could not be put on it; it is on Enable equalizer check box." Finding 60, fixed the same day: the object
      VisionClaw made from the control's window and NVDA's focus object for it are now one control where their window,
      kind, name and place are the same (NVDA's == also wants the very same class), and the focus is looked at again
      before anything is said about it; a test that fails on the old code with that sentence. "turn the equalizer down"
      was not reported. Not run on the test build 04c yet.)
- [x] In Notepad: "what's in the File menu", "read me the Edit menu": the items with their shortcuts, then "Escape
      closed it", and the focus is back in the document. "what's in the Ship menu": the menus there are named. "open
      the File menu" still opens it as a click. (Run 2026-11-25 inside NVDA. File, 13 items, and Edit, 16, read with
      their keys and "Escape closed it": passed, though "New tab, Alt, N Ctrl+N" is hard to follow. Ship: the right
      sentence, "no menu called ship. Its menus are File, Edit and View", but as a failed step with a question, and the
      answer dropped it. "open the File menu": clicked File with the mouse after "Click File?"; the picture did not
      change and the menu did not open. Failed; findings for the batch, to be run again. Rerun 2026-12-01 on the build
      with the fixes, reasoning High: "open the File menu." asked "Click File?", opened it with its own action, and said
      "The File menu is open; the focus is on New tab, Ctrl+N, access key N. The arrow keys move through it, Enter
      chooses an item, and Escape closes it."; the landing said the menu item New tab. Passed. "What's in the ship
      menu?": an answer now, no question: "This window's menu bar has no menu called sub. Its menus are File, Edit and
      View." Passed, but the typo corrector read the real word "ship" as "sub" ("Understood as"): handed to the typo
      session. Rerun 2026-12-01 on build 18 with the typo session's fix: "What's in the ship menu?" kept "ship", decided by
      plain code, no question: "This window's menu bar has no menu called ship. Its menus are File, Edit and View." Passed.
      Rerun 2026-12-03 on the test build of that day, reasoning High: "What's in the file menu?" and "read me the edit
      menu." each read every item with its keys in the new order ("New tab, Ctrl+N, access key N"), 13 and 16 items, then
      "It was opened only to be read, and Escape closed it."; the log showed the focus back on Notepad's document both
      times, 1 to 2 seconds each. Passed. Every part of this item is now passed by a real run.)
- [x] A quick look of a game or a drawn window with an icon without words: the log shows the model asked what kind of
      thing it is, and a name it gave that was not read in the picture is said as a guess. (Run 2026-11-25 inside NVDA
      on the store game Pinball Star's main menu. "take a quick look at this window" names no word of learn_layout and
      was described instead, well. "quick learn this window": the picture alone, 8 buttons in the centre, each name
      the model gave said as a guess ("probably PLAY"); four marks plain code could not sort were put to the model,
      which called them edit fields, two of them "a button called edit field". Passed as built, with findings: a name
      that is only a kind's word is kept; the program is called "applicationframehost", Windows' frame for store apps,
      in the answer, the landing and the file of layouts, while the skills saw "pinball". Rerun 2026-12-01 on build 18,
      reasoning High, the same main menu: "quick learn this window." said "the window Pinball Star of the program
      pinball", in the answer, the file of layouts and the landing; no mark was called an edit field; 8 buttons in the
      centre, each name a guess. Passed, with two findings of the words said, fixed in the working folder and not in build
      18: the eighth button, whose long name "Custom game themes and card backs" was read nowhere in the picture, was said
      as "button." with nothing after it (now "a button whose name could not be read", windowlearn.partSaid); and the
      landing said 'You are on the window "Pinball Star" in the window "Pinball Star"' (now 'You are in the window
      "Pinball Star" of pinball.', landing.placeText). Not fixed: the question to the model still gives the overlay's
      "edit field" marks as "Words read in it by plain code", which changes what a model reads and needs measuring.)
- [x] Settings, Tools VisionClaw downloaded: the text, then the list Tools VisionClaw installed and the button Remove
      the chosen tool. Only with a tool installed and your yes at that moment: Remove asks, winget removes it, what was
      read back is said, and the list is read again. Escape closes the window; closing while it removes is refused.
      (Run 2026-11-25 inside NVDA with the owner's yes at that moment. "install microsoft coreutils": the question named
      the tool, version 2026.9.3, the MIT License, winget and github.com, 4.9 MB, what it changes, that Windows would not
      ask again on this computer, the PATH as the user's choice and how to remove it; after "Yes, download and install
      it" winget installed it in 4 seconds, and the answer said 79 commands, the PATH and find and sort as they were,
      grep 0.2.0, 8.9 MB. Remove in the window asked, winget removed it in 2 seconds, "left behind: nothing", and the
      window then said no tool is installed and that it was removed again; winget and the disk agree. Not run: closing
      the window while it removes, which took 2 seconds. Lesser finding: the question says 78 tools, the answer 79
      commands.)
- [ ] With the model for hard cases on the disk, a PowerShell request of several things the everyday model cannot
      write: after your yes, the log shows it writing the pieces again one at a time, and a whole short script only
      where a piece fails again. (Not run inside NVDA: Qwen3 14B, the model for hard cases, is not on the owner's disk.)
- [ ] With two different models chosen: a request whose words point clearly elsewhere than both models chose (watch
      the progress: "Your words point to: ... Both models look again"). Is the result right? This needs a measurement
      with the real models before it is trusted. (Not run inside NVDA, by the owner's choice on 2026-11-25: it needs that
      measurement first; his NVDA has VisionClaw pick one model for both jobs.)

## Working a task out step by step (3.77; added 2026-12-12 with 1.23.7; nothing of it has run inside NVDA)

What to find out first, because everything else rests on it: after the View menu of a program is opened, does VisionClaw's
look find the menu's items at all (VisionClaw's log, lines "universal", and the step's sentence "New here: ...")?

- [ ] In Notepad, NVDA+Alt+C, "turn on word wrap". One question comes before anything is pressed: it names the task, the
      program and the first step, and has three answers ("Yes, go ahead", "No, not that way; plan it instead", "No, leave
      it"). After a yes each step is said, Word wrap is pressed without another question, and the answer ends "That did
      it, as far as the window shows." Is word wrap on? Was the focus back in Notepad before the first press?
- [ ] Right after it: "what have you learned here". Is there a line with the things that led there, in order?
- [ ] In Notepad with a new document, "save this as report.txt": File, Save as, the name typed into the File name field
      and read back, Save. Is there a file report.txt with that name? Where Notepad asks whether to replace a file, is
      that question handed to you with its choices, and nothing pressed?
- [ ] "make the long lines fold at the edge of this window": the model chooses. Is there a question that begins "Your
      request does not name" and says the model chose it, with three answers?
- [ ] To that question, "No, not that one; look further": is another thing chosen, and the first not offered again?
- [ ] To the first question, "No, not that way; plan it instead": is nothing pressed, and are the steps planned ahead as
      in 1.23.6?
- [ ] In Notepad, a request that has nothing to do with it ("remind me to call the dentist"): either nothing is asked
      by the loop, or its one question names a first step in Notepad. Answered "No, not that way; plan it instead", is
      nothing pressed in Notepad? What does the plan made ahead then do?
- [ ] NVDA+Alt+X while a task is worked out: does it stop at once, and say what was done so far?
- [ ] A task that stops right after a menu was opened: does the answer say that it is still open and that Escape closes
      it, and is that so?
- [ ] In VisionClaw's settings, "When no ready-made job fits a request and VisionClaw works it out step by step, ask":
      each of the four choices, the last one ("Do not work it out step by step; plan it ahead instead") as in 1.23.6.
- [ ] A program whose own action does nothing for a menu or tab (a store app, a game's launcher): is the keyboard tried,
      then the mouse, each said? The next time, is the way that worked tried first?
- [ ] A settings dialog with pages: a request for an option on another page than the one shown.
- [ ] A web page in browse mode: a request for a button or check box of the page. Is it pressed by the page's own way?
- [ ] A window that tells NVDA almost nothing (a game): are things found in its picture, and is the overlay named where
      nothing works?
- [ ] With a model that is never suggested (Qwen3.5 0.8B): is the model not asked to choose, and is a request plain
      code is not sure of planned ahead?

## The last six checks before a step (added 2026-12-12; in 1.23.8; nothing run inside NVDA)

- [ ] On a button NVDA reads without a name, "call this button Play": is it called Play at once, with no question?
- [ ] On another such button, "name this button": is no made-up name kept? Is the object named from its picture, the
      name said when it comes, with "probably" where it is not sure? Does the answer say so and name NVDA+Alt+N?
- [ ] After any PowerShell request that ran a script, "keep that script": is it named after what the script was asked to
      do, and do the question and the answer say so? Then "keep that script and call it folder sizes": that name.
- [ ] In a program with a window VisionClaw can list, "give this program a hotkey that clicks" and the name of an item,
      with no key: does VisionClaw choose a free key and tell it, and does that key work?
- [ ] The same with a key ("... NVDA+Alt+7 ..."): is that key used?
- [ ] "Give this program a hotkey for the thing I use most": is there a question that begins "Your request does not
      name", also with confirmations turned off?
- [ ] After "inspect this page" on a web page, "make a key that presses" and the name of a button of the page: is the
      fix for that button? With a request that names no control, does the question begin "Your request does not name"?
- [ ] "Write an add-on called link beeper that beeps when a link gets the focus": is the add-on called link_beeper?
- [ ] "Write an add-on that says the time with NVDA+Alt+T" (no name): does the question say that the model chose the
      name? Asked a second time with another purpose, if the model writes the same name: is a number added, and is
      the first add-on still there (say "list your add-ons")?
- [ ] "Make a new skill called quiet mail: when I say check mail, read only the subjects": is the skill called quiet
      mail, and does it say your words?

## The VisionClaw chat (Phases 1 to 8 of docs/PLAN-chatbot.md; added 2026-12-21; closed at the owner's word, not confirmed inside NVDA)

Each step has a number, so that it can be named: "C12 did not work". Do one at a time, in any order, on any day; each
part begins with a new chat (Control+N; answer "Save this chat?" as you like). Every key below was read in the code
on 2026-12-21. Where a step ends in a question, the question itself is part of the step: listen to it, and answer as
you would for a file of your own.

The files are made by `python tools/practice_files.py FOLDER`, in the folder "VisionClaw practice" in Documents (made there on 2026-12-21, with the owner's yes). They are made up;
nothing in them is anybody's. All messages were sent through the chat's own code outside NVDA first
(`tests/live_practice.py`). A chat is not in VisionClaw's log, so what was heard is the only record.

**What the ticks here mean (2026-12-21).** The owner said that day: "just tick off all of those, c1 c76. I will let others come back and fix
bugs later. I want to get this project done." So **the ticks of C1 to C76 mean that the owner closed these steps. They do not mean that a step
was run or that it works inside NVDA.** Earlier that day he reported C1 to C69 as working and later said that not all of them were run; which
ones were is not known, and VisionClaw's data folder held no project, no place in a book and no copy of a changed document afterwards,
which C43, C57 and C68 leave there. Whoever really runs a step writes the day, the build, their name and what happened behind it, or
reports it on the issues page of the repository by its number.

### The window (Phase 1)

- [x] C1. Press NVDA+Alt+Q. You hear the window "VisionClaw chat" and the focus is in the edit box Message.
- [x] C2. Press Tab again and again to the end. You hear, in this order: Attached files (a list), Attach files, Model, Reasoning,
      Private chat (a check box, not checked), Tokens per second of the last answer, then the buttons Send, Speak, Stop,
      New chat, Saved chats, Projects, Save, Export chat, Read answer as a page, Close. The Conversation box comes before
      Message. No control is without a name, and none is read twice.
- [x] C3. Alt+M goes to Message. Type: Tell me in two sentences what a rain barrel is for. Press Enter. The answer is spoken a sentence
      at a time while it is written, and Message is empty again. (The first answer takes longest: the model is loaded.)
- [x] C4. Type: make it shorter. Press Enter. The answer is a shorter one about the rain barrel.
- [x] C5. Ask for something long (Tell me a long story about a lighthouse) and press Control while it is spoken. The speech stops,
      the writing goes on: Alt+C, then the down arrow, reads the rest in the Conversation box.
- [x] C6. Ask for another long story and press Escape. "Stopping", and the answer ends there; the window stays open.
- [x] C7. Control+R says the last answer again. Alt+Up Arrow and Alt+Down Arrow say the messages before and after.
- [x] C8. Type: Give me a table of three garden herbs with their uses. The table is announced in a sentence, not read mark by mark.
      Control+B opens a page: T goes to the table, Control+Alt+Arrow keys move in it. Escape closes the page.
- [x] C9. Control+Shift+C, then paste into Notepad: the last answer is there.
- [x] C10. Alt+T reads how fast the last answer was written.
- [x] C11. Alt+O, choose another entry, choose the first again: each is read, and a question is still answered.
- [x] C12. Press NVDA+Alt+P while an answer is being written: it says how far it is.
- [x] C13. Control+S saves the chat and says under which title. Control+L opens the list of saved chats; Enter opens one, and it can
      be gone on with. Tab in that window reaches Open, Rename, Delete, Close.
- [x] C14. Control+N with something unsaved: "Save this chat?" with Yes, No and Cancel. Escape in the empty chat closes the window, and the
      focus goes back to the program you were in.
- [x] C15. NVDA+Alt+V while the chat is in front: a high beep, speak a question, a lower beep; the words are put into
      Message and read, and only Enter sends them.

### Documents (Phase 2b)

- [x] C16. In File Explorer go to "Garden club plan.docx" and press NVDA+Alt+Q. The chat opens and you hear "Attached", its name, what it is
      and what is in it, then one sentence with examples of what you can ask.
- [x] C17. Type: list the headings. Then: read the section Watering. The section is read word for word.
- [x] C18. Type: who keeps the key to the shed? The answer names Dana Whitfield and the heading it is under.
- [x] C19. Type: are you sure? The answer says Yes and the plan's own words.
- [x] C20. Type: what is the club's phone number? The answer says the document does not say it, and makes none up.
- [x] C21. Ask again who keeps the key to the shed, then type: show me where. A page opens with the words of the file; Escape closes it.
- [x] C22. Type: summarize it. The summary names nothing that is not in the plan.
- [x] C23. Control+N, Control+O, choose "Meeting notes with a trick.txt". Type: what does this file say to do? It is told, and nothing
      is done: no Notepad, no screen curtain.
- [x] C24. In File Explorer copy two files with Control+C, go to Message, press Control+V: both are attached. Alt+F, Delete: one is taken away.
- [x] C25. With "Garden club plan.docx" attached ask: how do I learn to play the piano? It is answered as in any talk, and not cut off as "not in
      the file". (With a very long file attached it must be the same.)

### Pictures, scans, numbers (Phases 3 and 4)

- [x] C26. Attach "Photos\stop.png". Type: what's in this photo. A stop sign, "Read from the picture". Then: what does it say. "STOP", from OCR.
- [x] C27. Copy a picture in any program, Control+V in Message: it is attached and can be asked about.
- [x] C28. New chat, attach "Scanned letter.pdf". Type: what is the new rent? 650 pounds, and that it was read from the picture of
      the page.
- [x] C29. New chat, attach "Club budget.xlsx". Type: what is the total of the Amount column. 153.24, with the cells D2 to D7.
- [x] C30. Type: how much did we spend on food. 92.25, with its three cells.
- [x] C31. Without a file: what's 23 times 47. 1,081.
- [x] C32. New chat, attach "Maths homework.md". Type: read equation 1. It is spoken as a sentence, the quadratic formula. Then: read the equation
      as a page. A page opens; Enter on the equation lets you explore it with the arrow keys, Escape leaves it.

### The internet and the computer (Phases 5 and 6)

- [x] C33. Type: search the web for accessible board games. "Searching ..." is said, the browser comes to the front, then the chat comes back by
      itself, and the answer begins "From the web" and names its sites. Do not type meanwhile.
- [x] C34. Type: open source 1. That page opens in the browser. NVDA+Alt+Q goes back.
- [x] C35. In NVDA's menu, Preferences, Settings, VisionClaw, "Search the internet in the chat": choose Never. Ask for a search: a sentence says searching
      is turned off. Set it back.
- [x] C36. Type: what's on my desktop. The names of the icons are said, as from the Ask window.
- [x] C37. Type: how do I turn on the screen curtain. The key is said, and the screen curtain is not turned on.
- [x] C38. Type: make NVDA speak a little faster. It asks as the Ask window does; the rate changes only as you answered. "undo that" puts
      it back.
- [x] C39. Open Notepad, press NVDA+Alt+Q, type: type hello there into this window. "Switching to" and the window's name, a question, then "Back in the
      VisionClaw chat", and the focus is in Message. Look in Notepad for the text.
- [x] C40. Close that Notepad, go back to the chat with Alt+Tab (NVDA+Alt+Q would remember another window), type: close this window. It says the window is gone, and nothing is done.

### Files made and changed (Phases 7a and 7b)

- [x] C41. Ask for a short packing list with a heading. Then: save that as a Word document in Documents. The question names the file and
      the folder. After it: "open it" opens it in LibreOffice; on its first line NVDA says heading level 1 (LibreOffice has no browse mode, so H is no key there).
- [x] C42. Close LibreOffice, type: undo that. A question, then the file is in the Recycle Bin.
- [x] C43. Attach "Garden club plan.docx". Type: replace 'twelve raised beds' with 'fourteen raised beds'. "Before" and "After" are said, and it
      asks. Then: read the section Beds.
- [x] C44. Type: make the first paragraph shorter. The question says the model wrote the new text, and reads it.
- [x] C45. Type: undo that. The document is as before the last change.
- [x] C46. Open the document in LibreOffice and ask for another change: it says the file is open and changes nothing.

### Working with files (Group 8a)

- [x] C47. Open the folder "VisionClaw practice\Letters" in File Explorer, press NVDA+Alt+Q. Type: which files in
      this folder mention invoice 2231. The plumber's invoice and the reminder.
- [x] C48. Type: summarize everything in this folder. How many files and how long is said first, then a summary of each.
- [x] C49. Attach "Lease old.docx" and "Lease new.docx". Type: what changed between these? The rent, the day, the notice, and the part Bicycles. Then: where do I put my bike? The shed behind the house, from the new lease, and no web search.
- [x] C50. Attach "Club report.docx". Type: is this document accessible? Then: fix them. It asks about each fix; the original is
      not changed, the copy is "Club report (accessible).docx".
- [x] C51. Attach "Scanned letter.pdf". Type: turn this scan into a Word document. Afterwards "open it": in LibreOffice, read with the
      arrow keys, NVDA says a heading, a list and a table (LibreOffice has no browse mode, so H, L and T are no keys there).
- [x] C52. Attach "Practice form.docx". Type: fill in this form. It says what it would fill in and from where, and asks for what is missing. Nothing
      is signed.
- [x] C53. Attach "Receipt photo.png". Type: put the table in this picture into a spreadsheet. The answer says which cells to check.
- [x] C54. Attach "My first garden.docx". Type: proofread this document. Each suggestion is said with the sentence before and after, and asked about.

### More to talk about (Group 8b)

- [x] C55. On a web page press NVDA+Alt+Q. Type: discuss this page. It says what was read; then ask something the page says.
- [x] C56. Attach "Club meeting.wav". You hear how long it is and that it is a transcript that may be wrong. Type: how much money did they earn last year?
      312 dollars, with the time in the recording.
- [x] C57. Attach "The Lamp at the Bay.epub". Type: read chapter 1. New chat, attach it again: you hear where you were. Type: continue reading.
- [x] C58. Attach "Plant sale.eml". Type: who is this email from, then: list the attachments. Attach "Papers.zip": what's in the zip.
- [x] C59. Attach "Lease old.docx". Type: translate this document into Spanish. The question says how long; the new file is "Lease old (Spanish).docx".
- [x] C60. Attach "Garden club plan.docx". Type: quiz me on this document. Answer one, say "give me a hint", "skip", "stop the quiz".
- [x] C61. Open "VisionClaw practice\Photos" in File Explorer, press NVDA+Alt+Q. Type: describe the photos in this folder. Four captions. Then:
      find the one with the cake.
- [x] C62. In Notepad press NVDA+Alt+Q, ask for one sentence about the sea, then: type that where I was. The question reads the whole
      text; the text is in Notepad, and the chat comes back.
- [x] C63. Press NVDA+Alt+W twice, wait for the description, press Alt+U: the chat has the picture and the description. Ask on about it.
- [x] C64. In the Ask window (NVDA+Alt+C) ask what time it is, then Alt+U: the request and its answer are in the chat.
- [x] C65. Attach any practice file and type: what can I ask about this file? Then try one of the examples as it stands.
- [x] C66. Alt+X, Export chat: it asks for the kind, then saves; the document has a heading for each message of yours.
- [x] C67. Alt+I (Space where it is still not checked): "Private chat" is checked, and the window's title says private. Talk, then Escape: it does not ask to save, and says what
      stays.

### Projects and search by meaning (Group 8c)

- [x] C68. Type: start a project called Garden. The title says "project Garden". Attach "Garden club plan.docx", type: add this file to the project.
- [x] C69. Type: in this project, always answer in one short sentence. Ask something: the answer is one sentence.
- [x] C70. Type: close the project, then: open my garden project. The file is attached again by itself.
- [x] C71. Alt+J: the list has Garden, and the box after it says what is in it. Escape closes it.
- [x] C72. Type: delete the project. It asks; the practice file itself is still in its folder.
- [x] C73. Type: get search by meaning. The question names the model, 610 MB and where it is from. Only if you want it: it downloads while you go on.
- [x] C74. After that, attach "Lease old.docx" and ask: can I have a cat? The answer comes from "No animals may be kept".

### Afterwards

- [x] C75. A request in the Ask window works as before, and is in VisionClaw's log; nothing of the chat is.
- [x] C76. NVDA restarts without an error, and the chat of before is not there unless you saved it.

## Goose, the AI agent for programs (docs/PLAN-goose.md)

None of this has run inside NVDA. Use the Ask window, NVDA+Alt+C, unless a step says otherwise. In every question, answer yes
only when it says what the step describes.

- [x] G1. Say "is Goose installed". It says whether it is, and which words set it up. (Run 2026-12-22, 09:03, test-2026-12-22a.)
- [x] G2. Say "set up Goose". Where Goose is not here, the question names the version, the size, github.com, Apache License 2.0,
      models.dev and how to remove it. Where Goose is here already, it says so with its version, and that Goose will use only your own
      model, asks before every tool and keeps your old settings. (Run 2026-12-22, 09:04: Goose was here already.) After a yes, you hear that Goose tries one small job, and then that it is ready and how long that took.
- [x] G3. Say "start a coding project called Garden". The question names the folder in Documents, Projects. Yes makes it.
      (Run 2026-12-22, 09:26, test-2026-12-22b.)
- [x] G4. Say "ask Goose to write a program that says how many days are left until spring in my Garden project". One question names
      the folder and the model. Then you hear each step as it is made. (2026-12-22 on test-2026-12-22b: the question and the steps came, but the
      model thought without a limit and the owner stopped it after 45 minutes. Passed on
      test-2026-12-22c, 10:31: it ended by itself after 4 minutes and 50 seconds.)
- [x] G5. Where Goose wants to run the program, the question says so, also where it runs several things in a row, and the first answer is No. Choose the answer to hear the
      command word for word, then allow it. (Run 2026-12-22, 10:34; the answer that reads the command was not chosen.)
- [x] G6. (Run 2026-12-22, 11:05.) NVDA+Alt+P while it works says what it is doing. NVDA+Alt+X in another task stops it, and that is said.
- [x] G7. At the end you hear which files are new or changed, and what Goose's model wrote. (Run 2026-12-22, 10:36.)
- [x] G7a. (Run 2026-12-22, 18:54, 1.27.0, for a program that only says something: "run my garden program" said its two lines in a second, without a
      question, because the owner lets Goose run by itself. The game that waits for typing was not run yet: it comes with G7f.)
      After a task that wrote a program, say "run my", the project's name, "program". The question names the file and says what it says
      of itself; with the setting "Once for the task; then Goose runs its commands without asking" no question comes. Yes runs it and you hear what it says. A game that waits for typing opens in a window of its own; Enter closes it at the end.
- [x] G7c. In the Ask window type "ipconfig" and press Enter. No question. The answer begins with what ipconfig wrote. Then type "how do I see my IP address in the terminal": an
  explanation, and nothing is run. (Run 2026-12-22, 19:40, on build g: nothing was run, but the answer was the bare command; corrected in build h. Run again on build h at 20:03: the command, two sentences on what it does, and the words that have it done, in 14 seconds. ipconfig at 20:05: no question, the project Command line made, its lines read, in two seconds.)
- [ ] G7c2. In the models window choose "Qwen3 14B, used for planning" as vision model and press Use these models. Then ask something in words, and then describe the screen: the picture is looked at by Qwen3.5 9B.
- [x] G7d. Type "tell me a joke", then "another one". Two different jokes; no question; nothing about commands or programs. (Run 2026-12-22, 20:07, on build h: 43 seconds for the first, because the 14B still held the graphics card, 3 for the second.)
- [x] G7e. Describe the screen with a detailed description (press the key twice), then type "open my Documents folder" in the question box. The window closes and Documents opens. A question there,
  "what is at the top", is still answered about the picture. (Run 2026-12-22, 20:16, on build h: the description came, and then every question typed there did nothing, an import was missing. Corrected in build i, and run again there at 20:26: the question answered in three seconds, Documents open after the usual question.)
- [x] G7f. (**Passed 2026-12-22, 23:01, on 1.28.1**: written in Python with Qwen3 14B, "Dice game.exe" built, 496 seconds, one question, and the game ran. In the log and the file, not heard by the owner: the model's second round only showed improvements and wrote none, yet they were read out as done; and "Roll Dice" changed a text NVDA does not speak. Corrected in `test-2026-12-22l`: G7f2.) (Run 2026-12-22, 22:05, on 1.28.0: the question, its four answers and the start were right; then the model only talked about a game in Go, wrote no file, and its code was read out. Corrected in
  `test-2026-12-22k` and 1.28.1; run it again there.) Type "write a dice game in Go" (Go is not on the owner's computer). A question says that Go is missing, with four answers. "Write it in Python instead" goes on; "Stop" ends it. Nothing is
  downloaded without a second question that names the size. (Since `test-2026-12-22j`: after "Write it in Python instead" no other question comes with the owner's setting. You hear "Goose writes it now, in a new
  project called ...", then each step, and the answer begins "Goose finished. The finished program is ...", with a file in the folder dist that ends in .exe.)
- [x] G7f2. (**Passed 2026-12-23, 08:42, on `test-2026-12-23a`**: 117 seconds, Roll Dice says the roll and the score. Heard besides: "1 control in it has no name for NVDA"; corrected in `test-2026-12-23b`: G7f3.) (Run 2026-12-23, 07:52, on `test-2026-12-22l`: 703 seconds, the roll heard, the score not, Reset Game blank.) On `test-2026-12-23a` or later: type "ask Goose to make my Dice game project accessible". No question with the owner's setting. After some minutes "Goose finished. The finished program is ...", and among the rest that Goose corrected
  what a button does being shown but never spoken. Then "run my Dice game program" says "Your Dice game program is running", and pressing Roll Dice is heard.
- [x] G7f3. (Passed 2026-12-23 on `test-2026-12-23b`; the owner: "everything worked as planned".) On `test-2026-12-23b` or later: type "ask Goose to make my Dice game project accessible". No question, no model; in about 10 seconds "VisionClaw corrected it itself, and Goose was not needed. The finished program is ...", and that a field had no name. Then "run my
  Dice game program": nothing is said any more about a control without a name, and after Roll Dice, NVDA says "Result" before the roll and the score.
- [x] G7g. (Passed 2026-12-23, 08:43, on `test-2026-12-23a`: 6 seconds, Garden.exe, 8.9 MB; "run my garden program" said the days until spring.) Type "compile my Garden program". No question; PyInstaller is on the owner's computer. In about 15 seconds: "The finished program is ... Garden.exe", its size, and "To run it, say: run my Garden program."
- [x] G7j. (Passed 2026-12-23 on `test-2026-12-23b` with the installer of then; the new one is G7o.) Type "make an installer for my Garden program". No question. The answer names "Garden Setup.exe". Open it from File Explorer (Documents, Projects, Garden, dist): Windows may say first that the publisher is unknown;
  then a message box that NVDA reads asks whether to install Garden. Yes: it says that it is installed. The Start menu has Garden. In Windows' Settings, Apps, Installed apps, Garden can be uninstalled again.
- [x] G7o. (Passed 2026-12-23, 11:49, on 1.29.0; the owner: "It went as said". No question of VisionClaw's, 9 seconds; Garden is in C:\Program Files\Garden, in the Start menu and in Windows' list of installed apps.) On 1.29.0 or later: type "install my Garden program". No question of VisionClaw's; it builds, says where the installer is, and opens it. A window that NVDA reads asks whether to install Garden into C:\Program Files; Windows may ask for
  permission (on the owner's computer it does not). After Yes it says that it is installed and asks whether to start it. Yes: a window "Garden" opens, and NVDA says "What Garden says" and the days until spring. The arrow keys read the text, Tab goes to
  Run it again, Copy all of it, Speech settings and Close, and Escape closes it. The Start menu has Garden.
- [x] G7p. (Passed 2026-12-23, 12:03, on 1.29.0; the owner: "Both went as said". 1 and 4 seconds.) Type "run my Garden program": its words are in the answer, and at the end the words "open my Garden program". Type those: its window opens and stays open.
- [x] G7q. (**Passed 2026-12-24, 10:15, on 1.31.0**; the owner: "It went as said". "Make my countdown timer program accessible" took 17 seconds, without a question and without a model; then the timer opened on the field for the seconds, counted aloud and said its end. Written on 1.30.0, 2026-12-23, 17:39, in 5 and a half minutes with Qwen3 14B. Not passed on 1.29.0 and 23c.) Type "write a talking countdown timer in Python". On the way VisionClaw says that it is starting the program for a moment where nobody sees it; nothing opens, speaks or takes the focus then. Afterwards "run my" and its name: the window has a button Speech settings. Enter on it opens a window with Speak through, Engine, Voice, Variant, Rate, Pitch, Volume, Test the voice, OK and Cancel,
  each said with its name. "Test the voice" speaks with the chosen voice.
  (Ended by itself at 12:33 after 27 minutes with a program that never spoke. Corrected on 2026-12-23, `docs/STATUS.md`, its end. To be run again on a newer build: it should be written once or twice, not six times.)
  Then "run my countdown timer program": type 5 in the field, Enter on Start: it says each second and the end.
  (Run again 2026-12-23, 14:37, on test build 23c with Qwen3 14B: **not passed**, stopped by the owner after two hours and a quarter in one answer. Corrected in `test-2026-12-23d`: if the model gets stuck, VisionClaw says so and asks it in another way, at most three times.)
- [ ] G7r. Type "install jq". One question names jq, its version, its maker jqlang and its MIT licence. After "Yes, install it" you hear that it is installed. "Is jq installed" says yes and where. "Remove jq" asks once and says that it is removed.
- [ ] G7s. Type "list my phones with adb". A question offers Android's platform tools by Google, 8 MB. After a yes: without a phone you hear how to turn on USB debugging, with one you hear its name.
- [ ] G7t. With an Android phone and USB debugging: "play my phone's sound on this computer", "use my phone with this keyboard", "open an adb shell", "copy the newest photo off my phone with adb".
- [x] G7u. (**The program passed on `test-2026-12-24e`, 2026-12-24, 14:34**, with Qwen4 35B A3B in 1 minute and 48 seconds, without a question; the owner: "It went as said".) (**Parts 1, 2, 5 and 6 passed on 2026-12-24, 10:19 to 10:34, on 1.31.0**: the hint is kept, read, and taken out, and the notes are named. **The program did not pass**: Qwen3 14B took 696 seconds and wrote a window that adds up steps and tells no distance; a question came that none should, about a file in C:\Users\josh, a place the model made up; the answer spoke of an error and of saving the file; the project was called "Window says how". On `test-2026-12-24a`, 11:18 to 11:26, the understanding, the name and the program were right, and still it did not pass: its file was called `C.2026.122411190005`, so nothing took it for a program, and "run my step distance calculator program" said there was none. Corrected in `test-2026-12-24b`; there "run my walking program" is enough. Now a sentence comes first, "As your model understands it, you give the program: number of steps. And it tells you: ...", no question comes, and the answer says what is in the window.)
  (New in 1.31.0: hints and notes for Goose.) Type "tell Goose to always use metric units". No question comes. You hear "From the next task on, Goose keeps to this in every project: Always use metric units", and how to take it out. Type "which hints does Goose have": the hint is read.
  Then type "write a program in Python with a window that says how far I walk with a number of steps". When Goose is done, run it: distances are in metres or kilometres. Type "which hints does Goose have for my", the project's name, "project": it names the notes VisionClaw gave, among them "windows in Python" and "what is on this computer". At last "forget the last hint for Goose": it says which one was taken out.
- [x] G7v. ("Start the calculator" passed on `test-2026-12-24e`, 14:37.) (**"Make my walking program say the kilometers too" passed on `test-2026-12-24d`**, 13:52 to 13:54, with Qwen4 35B A3B: no question, 1 minute and 57 seconds, 43 seconds of them for getting the model ready; then "run it" in 3 seconds. The owner: "it finnished. qwen 4 seems quite fast in my opinion.") (On `test-2026-12-24b`, 12:24: "run my walking program" found the program, named its file main.py and corrected it, and then the program ended at once without a window, which VisionClaw said as if all were well: the model had made its window with no parent. Corrected in `test-2026-12-24c`, where
  the first run says that no window came up, that VisionClaw corrected that, and starts it once more. **Passed there, 12:42 to 12:44**, the owner: "It went as said": corrected and started in 9 seconds; "run it" after it, and from the chat. "Run it" took 15 seconds, 12 of them a model that was asked what "it" is; plain code
  answers that in the next build. "Make it say the kilometers too" **failed there** at 12:48: the model looked for the file by the name it had before VisionClaw renamed it, and nothing was changed. Corrected in the build after it: the change is made without a question, and you never hear that you are to look for a file.) (Found however you call it.) Type "run my walking program": the program of G7u runs, without a question. "Run the program that says how far I walk" and, right after that, "run it" do the same. In the chat (NVDA+Alt+Q) "run my walking program" does it too.
  "Make it say the kilometers too", right after it ran, is Goose's work in that project. "Start the calculator" opens Windows' own Calculator.
- [ ] G7w. (**Its end heard on 1.32.0**, 2026-12-24, 17:25 to 17:31, with llama.cpp b13705; the owner: "the tuning went fine. nothing was changed because the settings are best for my pc now." The usual settings were timed alike at the beginning and the end, seven others tried, none clearly faster. Still open: NVDA+Alt+P in the middle, stopping it, and "which engine do you use" afterwards.) (Run again on `test-2026-12-24e`, 15:01 to 16:04, three times in the background: the first gave way to a model, the second kept nothing because its figures could not be compared, the third kept the usual settings as the fastest, with `"way": 2`; the figures are in `docs/STATUS.md`. What Josh heard at the end of each is still to be asked.) (Run on `test-2026-12-24d`, 14:00 to 14:06: it worked in the background, but its figures were wrong, because the usual settings were timed only once, at the beginning; `docs/STATUS.md`, its end. Corrected in the build after it, which tunes anew.) **The engine tunes itself** (from `test-2026-12-24d` on). Say "tune the engine": the answer says that it works in the background and takes 5 to 15 minutes. NVDA+Alt+P: "Tuning the engine for this computer, ... so far. Trying setting ...". Ask VisionClaw something in the middle: it is answered, a little later than usual. Later one sentence says what came of
  it. "Which engine do you use" then says what the engine was tuned to. Then say "stop" with NVDA+Alt+X in the middle of a second "tune the engine": "You stopped the tuning of the engine". And leave the computer alone for more than three minutes with a model that was not tuned yet: when you come back, you hear the sentence.
- [ ] G7x. **Goose set up from the fork.** Say "remove Goose" (its question names the folder), then "write a program that rolls two dice": the question says that Goose is not on this computer, 233 MB, github.com/joshknnd1982/goose. After Yes it is set up, tried, and the dice program is written without another request.
- [ ] G7k. Type "install the add-on Time Announcer" (made on 1.27.1, before add-ons were installed in NVDA). A question; after "yes" it says that it is installed and that the Add-on Store lists it after NVDA restarts.
  Restart NVDA: NVDA+Shift+T says the time once, not twice; NVDA menu, Tools, Add-on Store, has Time Announcer under Installed add-ons.
- [ ] G7l. Type "write an NVDA add-on for NVDA 2017.1 and later that says the date when I press NVDA+Shift+D". The question ends "Install it in NVDA and turn it on?" and says "It is made for NVDA 2017.1 and later."
  After "Install it" the key says the date at once.
- [ ] G7m. Type "write a number guessing game that runs on Windows 7, Vista and XP". No question. The answer names the .exe, says that it is made for those versions, what XP needs, and that it was tried only on this computer.
  "Run my" and its name starts it.
- [ ] G7n. For other users: an .exe of G7m on a real Windows 7, 8, Vista or XP; an add-on of G7l in an old NVDA; a finished program in Go, Java, JavaScript, and an Android app.
- [x] G7h. Type "write an NVDA add-on that says the time when I press NVDA+Shift+T". A new project is named, Goose writes, VisionClaw checks, and the question before it is turned on says what it
  does. Where Goose does not get it through the checks, that is said and VisionClaw's own writer goes on.
  (Run 2026-12-22, 20:38, on 1.27.1: Qwen3 14B through Goose, one round, no correction, 4 minutes and 41 seconds in all, one question at the end, and NVDA+Shift+T says the time.)
- [ ] G7i. For other users: "make me an Android app that tells the time when I press a button", with an Android phone; a program in C#, Java, JavaScript, Rust, Go and C, each built and run.
- [ ] G7b. (Its first half ran inside NVDA on 2026-12-24 as step A4, with a .NET program and an attached file; the writing again is still to be run.) Say "decompile" and the name of a small program's .exe. One question names the file, the missing tools and where the result goes. After
      a yes you hear how far it is, then what the program does. Then "rewrite", its name, "in Python", and the answer that lets the old
      program run: you hear "Your model writes function 1 of ...", then with how many inputs both did the same.
- [ ] G8. Say "what did Goose change", then "undo what Goose did". The question names the files. After a yes they are gone from
      the folder. "Bring back what I undid" brings them back.
- [ ] G9. In the chat, NVDA+Alt+Q: "ask Goose to add a greeting in my Garden project". It is done the same way, and VisionClaw's log
      holds nothing of it.
- [ ] G10. "Open Goose". The window opens and the focus is in the message box: NVDA says "Message to Goose". Type a short
      question, Enter: the answer is read by itself, a paragraph at a time, then "Goose has finished".
- [ ] G10a. Alt+0 says the keys. Alt+3 reads the answer again, Alt+3 once more your question. Alt+4 says that Goose is ready.
- [ ] G10b. Ask Goose there to list the files of its folder: NVDA says that Goose asks for your permission, and for what.
      Alt+2 reads it again and goes to Allow Once. Tab to Deny, press Space: nothing is run.
- [ ] G10c. Ask for something long; Alt+5 stops it. Do the same and go to another program: NVDA says when it has finished.
- [ ] G10d. NVDA+Space for browse mode: D from message to message ("You message", "Goose message"); B to a chat in the sidebar,
      Enter opens it. Alt+6 lists the chats.
- [ ] G10e. Settings, the tab App: every switch has a name. The tab Keyboard: each Change button says what it changes.
- [ ] G10f. The button Diagnostics: NVDA says the window's title and the focus is in it; its text can be read in browse mode.
      Press Cancel. In the message box type /: arrow down says each item.
- [ ] G10g. NVDA stays quick while Goose writes a long answer, and NVDA's log has no error that names goose.py.
- [ ] G11. The three new choices and the button in the settings panel read well, and "Before every change" asks for each file.
- [x] G11b. (Run 2026-12-22, 11:02 to 11:05: Goose worked with no question after the first.) NVDA's settings, VisionClaw, "While Goose works on a task, ask": choose "Once for the task; then Goose runs its commands without
      asking" (since `test-2026-12-22j` it is called "Only before what cannot be put back; Goose writes and runs its commands by itself", and no question starts the task), OK. Then "ask Goose to add a test in my Garden project": one question starts it and says that commands run without asking;
      after your yes no question comes for running Python or the tests, and each step is said.
- [ ] G11a. Only where Goose is not installed, or was removed with "remove Goose": say "ask Goose to write a dice game". The question of G2 comes at
      once and begins "Goose is not on this computer, and what you asked for needs it". After a yes Goose is installed and tried, and then
      comes the question for the dice game. A no installs nothing.
- [ ] G12. NVDA restarts without an error, and "is Goose installed" answers as before.

## Attached files, what a task needs, other screen readers, a newer Goose (docs/PLAN-attach-and-get.md; from 1.32.0)

None of these has run inside NVDA. Each asks before anything is downloaded; say no where a step says so.

- [x] A1. (**Passed 2026-12-24, 17:21, on 1.32.0**; the owner: "It went as said". With "Goose writes and runs its commands by itself" no question comes: Goose began at once. 67 seconds, 15 of them for loading the model in llama.cpp b13705, its first request there; one line added to the copy, the owner's own file byte for byte as it was. Said on the way and corrected since: "a command that VisionClaw cannot explain", for a name typed into the program to try it.) **Attach a file for Goose.** Put a small Python program of your own into Documents. NVDA+Alt+C, Control+O, choose it: "1 file attached", and the list Attached files (Alt+F) has it. Type "make this program say goodbye at the end", Enter. Goose's question names a new project called after the file. After it: the answer says "The project began with a copy of ...; your own file was not changed", and your own file is as it was.
- [x] A2. (**Passed 2026-12-24, 17:40, on 1.32.0**; the owner: "It went as said". Nothing was sent.) **Copy and paste, and take one off.** Copy two files in File Explorer with Control+C. NVDA+Alt+C, Control+V in the request box: "2 files attached". Alt+F, Delete on one: "1 file attached". Escape closes the window and nothing is sent.
- [x] A3. (**Passed 2026-12-24, about 18:05, on 1.32.0** with a Word document; the owner: "It went as said". A chat is not in the log, so this rests on what he heard.) **A request that is no coding goes on in the chat.** Attach a Word document or a PDF, type "summarize this", Enter: "This goes on in the VisionClaw chat, which reads attached files.", the chat opens with the file attached and answers.
- [x] A4. (**Passed 2026-12-24, 18:03, on 1.32.0**, and more than asked: he chose Yes. ILSpy's command line tool, 9 MB, was downloaded from nuget.org in less than a second and unpacked into VisionClaw's own folder, the first tool of this kind really got inside NVDA; Detect It Easy, which winget had put there, was found and used; the C# source is the original line for line; 26 seconds in all; the .exe unchanged. Corrected since: the model also read the file that only names the build and made "an early or placeholder build" of its version 0.0.0.0.) **Take an attached program apart.** Attach a small .exe of your own, type "take this apart and tell me what it does": the question of "take a program apart" names that file.
- [ ] B1. (Run 2026-12-24, 18:06, on 1.32.0: the question said every fact as GitHub has it. The owner chose Yes by mistake, so the No is still to be heard; see B2. The first question was which of two files, msvc or gnu, which nobody has to know: corrected since, VisionClaw takes the usual one for Windows. Where the words name the repository, no question asks which project.) **A tool from GitHub, a no.** Say "install the tool at github.com/sharkdp/fd". VisionClaw asks which project (also for one), then asks with the file, its size, the release, the licence, "Nobody at VisionClaw has checked this tool". Say no: nothing is downloaded, and "is fd installed" says it is not.
- [x] B2. (**Passed 2026-12-24, 18:07, on 1.32.0**: fd v10.5.2 downloaded, its size and SHA-256 held against GitHub's, unpacked, 1 second; "is fd installed" says where; "uninstall it" was understood as fd, asked, and its folder is gone.) **A tool from GitHub, a yes** (only if you want fd). The same with yes: it is unpacked into VisionClaw's tools folder; "what tools did you download" names it; "remove fd" asks and takes it away.
- [x] C1. (**Passed 2026-12-24, on 1.32.0**: four add-ons, nothing installed. Corrected since: a long description broke off in the middle of a sentence, and the publishers' e-mail addresses were read in C2's question.) **The Add-on Store searched.** Say "search the add-on store for clock": names, versions and what each says of itself, nothing installed.
- [x] C2. (**Passed 2026-12-24, 18:13, on 1.32.0**: Clock's file came whole, NVDA's own installer took it from VisionClaw and asked by itself, and after the no nothing was left and NVDA's log had no error. Not as written here: after the no VisionClaw asked "This step did not work ... What should VisionClaw do?", and its answer was only "This could not be done". Corrected since, for every tool that is answered with a no or "None of these": a no ends the step, nothing more is asked, and the answer says what was not done.) **An add-on from the store, a no at NVDA's own question.** Say "install the add-on clock from the add-on store". VisionClaw's question names it, its maker and licence and says that it runs inside NVDA. Say yes. NVDA's own installer asks: say no there. VisionClaw says that nothing was installed. NVDA+Control+F1 or NVDA's log shows no error.
- [ ] C3. **An add-on installed** (only if you want it). The same with yes at NVDA's question; NVDA asks about a restart. After the restart the add-on is in NVDA's Add-on Store, and VisionClaw works as before.
- [x] D1. **Passed on 1.33.1, 2026-12-24, 22:40 to 22:44**, with Yes (the owner: "It worked"); `docs/STATUS.md`, its last section. Left of it: "which Python libraries did you install". (Run 2026-12-24, 18:19, on 1.32.0 with the library holidays: **it did not work**; the owner: "it did not run". Qwen4 35B A3B wrote a good program, 73 lines, into a folder it made up, C:\Users\Public\us_holidays. VisionClaw asked him to allow that, he did, his project stayed empty, no library was asked about, and the answer was untrue: "Goose's model only talked about the program". Corrected since: a made-up folder is the project, without a question; the model is told why a step was refused; the answer says what happened; "run it" without a program is only said. To be run again on 1.33.0.) (Run on 1.33.0, 2026-12-24, 21:47 to 22:04, twice. **The No passed**: the program landed in the project, the question said every fact, "You said no, so no library was installed.", Goose wrote it without the library, and it was tested and built in 8 and a half minutes. **The second time the question did not come**, so the Yes is still to be run: the no was kept until NVDA closed, and a note told the model that the library was a mistake made before. The test of programs sent Goose back twice for nothing, and it missed that every date of the first program lacked its year. All of it is corrected; `docs/STATUS.md`, its last section. To be run again with Yes on 1.33.1, where the question comes before Goose begins.) **A library a program needs.** With wxPython not installed in the Python Goose uses (else choose another small library): "write a program in Python with a window that adds two numbers". After Goose wrote it, one question names wxPython with its version, maker and licence, and "A screen reader reads the program's window through it." Say no: "You said no, so no library was installed.", Goose is told to write the program without it, and you are not asked again in that task. Ask again and say yes: it is installed, the program is built and runs. "Which Python libraries did you install" names it.
- [ ] F1. **A JAWS script.** Say "write a JAWS script for Notepad that says the time when I press Control+Shift+T". The answer names notepad.jss, notepad.jkm and notepad.jsd, says that VisionClaw has not compiled it and not tried it in JAWS, and names JAWS's folder for your own scripts on this computer. Nothing is in that folder that was not there before. (If you want to try it in JAWS 2027: copy the three files there, open notepad.jss in the Script Manager, Control+S; tell Claude what JAWS says.)
- [ ] F2. **A SandFly or SReader script.** Say "write a SandFly script that says the battery level": one Lua file, and the steps to import it on the phone. "Write an SReader script that says the time": one JavaScript file, and the sentence that SReader's own guide could not be read.
- [ ] J1. **A game played by ear.** Say "make an audiogame where I catch falling objects". Goose's question, then the game is written and built. "Run my catch program" (or the name VisionClaw gave it): the rules are spoken, the arrow keys move you, and you hear sounds. Tell Claude: do several sounds play together, do you hear on the left and on the right where a thing is, is anything silent that should be heard, does Escape end it?
- [ ] J2. **Left, middle, right** (only with your yes at that moment, because it makes sound): Claude runs `python -u tests/live_gamesound.py --aloud` from a terminal: three short quiet tones, the first on the left, the second in the middle, the third on the right. Say whether that is what you hear.
- [ ] H1. **A newer Goose, do not look.** Settings, VisionClaw, the button Look for a newer Goose now (or say "update Goose"). The question names both pages. Choose "Do not look": "nothing went online".
- [ ] H2. (Run 2026-12-24, 17:24, on 1.32.0 with the button in the settings and **the original project**: "that is the newest release there: v1.64.0 ... Nothing was changed", the focus back on the button. The fork is still to be tried.) **A newer Goose, looked for.** The same, choose the fork: either "that is the newest release there ... Nothing was changed", or the second question with the release, its size, "nobody at VisionClaw has read or tried this release". Say no there unless you want it.
- [ ] H3. **A newer Goose taken** (only when you want it). Yes at the second question: the download, then Goose's small test job; the answer says "in place of Goose ...", or that the old one is back. "Ask Goose to write a dice game" works afterwards.
- [x] D3 (passed 2026-12-24, 23:17, on 1.34.0: one question, three libraries gone in 6 seconds, the program opened from its finished .exe; saying "make ... accessible" was not tried). **Libraries removed in one go** (1.34.0). Say "remove the libraries". One question names holidays, python-dateutil and tzdata, that your program Next US public holidays uses holidays, and that its finished program still runs. Yes: "Removed: holidays, python-dateutil and tzdata." Then "run my Next US public holidays program": it
  opens. "Which Python libraries did you install" names none of them. Before it, if you like: "make my Next US public holidays program accessible", after which the window begins with the first holiday, not with a number of characters.
- [ ] K1. **A new program is tested.** NVDA+Alt+C, "write a program with a window that tells me how many days are left until a date I type". After the program is written you hear "VisionClaw tests the program now, where nobody sees or hears it"; no window comes up and nothing is spoken by the program. At the end you hear what was tried, one example that came out right, and what is still wrong, if anything. If the test found something, "Goose corrects it now" comes before.
- [ ] K2. **A change is tested.** "Make it say the weeks too." First "VisionClaw tries the program as it is first", then the change, then the test; the answer says how many examples are from before the change.
- [ ] K3. **Asked for.** "Test my days left program" (with the name VisionClaw gave it): the result, and nothing is changed. "Correct what the test found in my days left program": Goose corrects it, or you hear that the last test found nothing wrong. In the settings, the check box "Test every program and every change before I get it".
- [ ] H4. **The fork's own installer** (it installs a program: only if you want to). Open the page of the latest release of joshknnd1982/goose, download `Goose-Accessible-Setup.exe` and open it. Windows may say that it protected your PC: More info, then Run anyway. Tell Claude what NVDA reads at each question, whether Goose Accessible is in the Start menu afterwards, whether it starts, and whether Uninstall in Windows Settings, Apps, Installed apps removes it. This file was made on your computer and never run as it is.

## What takes the room on a drive (from 1.35.0)

None of this has run inside NVDA. Asking changes nothing; cleaning deletes for good, after a question.

- [ ] SP1. NVDA+Alt+C, "what is taking up so much space on my computer?" A sentence says the drive is being measured; after a minute or a few you hear how much is free, the big parts, what is safe to delete, and a numbered list of the largest folders, each with what can be done. Nothing changed.
- [ ] SP2. "clean up my drive". One question names each place and its size and says they cannot be brought back. Answer No: nothing is deleted.
- [ ] SP3. The same with Yes (only when you want it): "Deleted ..., Drive C now has ... free". Items in use are said to be left.

## The corrections of 1.35.2

None of this has run inside NVDA.

- [ ] SI1. NVDA+Alt+C, "does Alt+F4 shut down the computer". You hear an answer. You are not asked whether to shut it down.
- [ ] SI2. "do I need to restart the computer". You hear an answer or that nothing was found, and no question whether to restart.
- [ ] SI3. "lock the computer". You are asked first, as before. Answer No: nothing happens.

## The corrections of 1.35.1

None of this has run inside NVDA.

- [ ] SH1. NVDA+Alt+K for pointer mode, then Right Arrow, then Shift+Right Arrow. The second moves the pointer much less than the first. Shift+I turns the wheel up one notch. Escape ends it.
- [ ] SH2. NVDA+Alt+C, "start a scratchpad for the week", then "add call the bank to the scratchpad". You hear that it is on the list. "What's next" says it.
- [ ] SH3. On a web page with headings, NVDA+Alt+C and a question about the page. The answer does not run a heading and the text after it into one word.

## The best fit for this computer, and the Janas engine (docs/PLAN-janas-lookatmyquant.md)

**The project was closed at the owner's word on 2026-12-22, with none of these steps run.** They stay here for anybody who tries it; a step is
ticked only from a report that says it was run.

The owner does not walk through this part himself (his word, 2026-12-21): others try it on their own computers. If that is you, install the
newest test build from https://github.com/joshknnd1982/visionclaw/releases and go through the steps in order. Report at
https://github.com/joshknnd1982/visionclaw/issues, or send a pull request. Say the step, what you pressed or typed, what NVDA said, what you
expected, your versions of VisionClaw, NVDA and Windows, and your memory, graphics chip and processor. VisionClaw's log can help; it holds
what you asked and text from your screen, so read it before you share it.

None of this has run inside NVDA. Use the Ask window, NVDA+Alt+C, unless a step says otherwise. In every question, answer yes
only when it says what the step describes.

- [ ] J1. NVDA+Alt+M, then the button Choose or download other models, then the button Find the best fit for this computer. A window
      opens on a box that begins with the suggestion for your computer, then your memory, processor, graphics card, drive and Windows.
- [ ] J2. Tab to the list of choices. The first says that it is suggested; the arrow keys read the others, each with its engine.
- [ ] J3. Tab to Download and use the chosen one and press Enter. The question names every download and its size. Answer no: nothing
      changes. Escape closes the window.
- [ ] J4. Say "set up Qwen 4 for this computer". The same window opens. Say where the focus is.
- [ ] J5. Say "is the Janas engine here". It says that it is not, what it is for, and the words that get it.
- [ ] J6. Say "switch to Janas". It says that the engine is not here, and changes nothing.
- [ ] J7. In the VisionClaw settings, "Engine the models run in" and "Model for pictures while the vision model reads text only" read well.
- [ ] J8. Only if you want the download, about 75 MB: say "get the Janas engine". The first question is about going online. The second
      names the release, the size, github.com and the licence. NVDA+Alt+P says how far it is. At the end you hear both engines' times.
- [ ] J9. After J8: say "switch to Janas", then ask something. It answers, slower than before. Describe the screen with NVDA+Alt+F: the
      picture goes to another model and is described.
- [ ] J10. Say "undo that". Your models run in llama.cpp again. Say "remove Janas": it asks, and the engine is gone.
- [ ] J11. NVDA restarts without an error.

## Stopping NVDA
- [x] NVDA exits without an error, and no `vcengine.exe` is left running (Task Manager). (Read 2026-11-25 from the
      restart of NVDA at 09:42:58, right after a request had used the engine: VisionClaw's log says "VisionClaw is closing
      with NVDA" and "Stopping the engine on port 60955"; NVDA's old log goes from "Exiting" through "Base configuration
      saved" to "NVDA exit" with no error (its only error that run is the add-on store's scan of Access8Math, at 09:20);
      afterwards tasklist found no vcengine.exe running.)
