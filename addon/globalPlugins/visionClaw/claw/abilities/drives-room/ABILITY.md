---
name: Say how much room the drives have
description: Lists the drives with their size and how much of it is free.
type: system
when: free space, disk space, room on, space on, drives, how full drive, how full disk, how full my drive, how full my disk, how full the drive
explicit: yes
powershell: Get-Volume
shows: DriveLetter, FileSystemLabel, Size, SizeRemaining
each: Drive {DriveLetter:or} {FileSystemLabel}: {SizeRemaining:size} free of {Size:size}
count: drive or part of one | drives or parts of one
---
