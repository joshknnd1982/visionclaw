---
name: Find and read
description: Searches the files of one of your folders for a word, then reads the beginning of the first file that has it.
when: read me the lines around it, read me the lines around, read me that part, read me the part, find and read, search and read, and read it to me
type: read
risk: read
lands: stay
links:
- search: recipe ps_look; words {rest}; title search your files for it; writes file:path; verify found; fallback files
- read: recipe ps_look; words show the first lines of {file}; title read the beginning of the file that has it; reads file
---
Say first which file it was found in and how many lines mention it, then the lines themselves, in the order they stand in the file. Say file names exactly as they are written.
