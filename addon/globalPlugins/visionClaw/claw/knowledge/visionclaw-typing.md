# VisionClaw's notes on words typed in a hurry, misspelled, or heard wrongly

Written on 2026-11-25 from VisionClaw's own code (claw/spelling.py, claw/understand.py, claw/understanding.md, claw/learned.py, claw/curator.py, winspell.py, spellingtools.py). These notes are asked only when a question is about typing mistakes, spelling, or a word heard wrongly. Each section is one answer.

## What VisionClaw does with a typo or a misspelled word

You do not need to type carefully. Before VisionClaw decides what to do, it compares a word that is no real word with the words it knows: a letter left out, one too many, two letters the wrong way round, a key next to the right one, a double letter, or a word spelled the way it sounds. Where one word is clearly closest, your request is read with it, and the answer begins with Understood as, so you always know how you were read.

## What VisionClaw does with a word the speech model heard wrongly

When you ask by voice, a word may be written down as another that sounds alike, or a name may be split in two. VisionClaw reads such words by the words around them: a word that sounds like part of a term it knows, such as the system tray or the typing echo, is read as that term, and the pieces of a name it knows are joined. Names the speech model often gets wrong, such as NVDA and VisionClaw, are read right however it wrote them. What was heard is put into the box first, so you can still correct it before you press Enter.

## Which words VisionClaw never changes

A real word is never changed by itself: Windows' own spell checker on this computer says which words are real, along with VisionClaw's own words, the names in the window in front, your memories and your scratchpads. Words in quotes, text you ask to have typed, a name you give, what you search for, web addresses, file names, keys, and every request to remember something or to teach a word are kept exactly as you wrote them. Nothing is sent anywhere.

## When VisionClaw is not sure which word you meant

Where two words are as close, the model that chooses your request's job is asked which one you meant, with the word as you wrote it as the last choice, and plain code takes only a word it offered. The very smallest models are not asked; the word then stays as you wrote it.

## How to put a wrong reading right

Say no, I meant, and the right words, right after the answer; VisionClaw does that instead. To have a word always read your way, teach it: say when I say, your word, I mean, and the words. Your own words always come first. To hear them, say: which words did I teach you.

## How VisionClaw learns your own spellings

When the model read the same word of yours the same way in 2 requests that went well, VisionClaw writes it down by itself and tells you once, so that it is read so without asking a model. It is kept in the file spellings.md in the folder learned of VisionClaw's data, which you can open, change or delete. To take one away, say undo that right after you are told, or say what did you learn. Nothing is learned in a private place, such as a password field or a banking site.
