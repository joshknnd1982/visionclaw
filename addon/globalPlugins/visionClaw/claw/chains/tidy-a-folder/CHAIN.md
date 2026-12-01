---
name: Tidy a folder
description: Says how much room one of your folders takes, which files in it are the largest and which are the same file twice, so that you can say what to move or remove. It changes nothing itself.
when: tidy up my, tidy up the, tidy my, tidy the, help me tidy, clean up my, clean up the, sort out my, sort out the
inputs: folder
type: files
risk: read
lands: stay
links:
- size: recipe ps_look; words how big is the {folder} folder; title say how much room the {folder} folder takes
- largest: recipe ps_look; words which are the largest files in the {folder} folder; title find its largest files
- same: recipe ps_look; words find duplicate files in the {folder} folder; title find files that are there twice; says To tidy, say what to do with a file by its name, such as move it to another folder or move it to the Recycle Bin. Each change is asked about first, and nothing is deleted for good.
---
Say the folder's size first, then the largest files with their sizes, then the files that are there twice. Say file names exactly as they are written.
