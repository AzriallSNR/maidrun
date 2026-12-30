# Proposed changes

Status: **proposal, not yet implemented.** Based on the v0.4.8 code.

## 1. Replace pitfalls with Bad Sectors

**Why:** most players die by falling rather than to viruses.

**Proposal:** replace deadly drops with Bad Sectors, fragmented and damaged patches of floor.

- Touching one bounces the character out and adds 20% corruption (a starting value to playtest).
- It does not kill. At 100% corruption the existing rule applies and bits start draining.
- Squashing viruses already lowers corruption, so fighting them becomes more worthwhile.
- Covers pits, and the gaps left by packet-loss bridges and bit rot.

**To decide**
- Should later folders keep a few real pits for difficulty?
- Should the FIREWALL block a Bad Sector?
- Should character perks change the corruption amount?

**Test first:** try it in one folder. Check bit arcs over old gaps, platforms, boss fights and Endless mode.

**Done when:** no floor gap can kill, and a player can always get out of a Bad Sector without being hit repeatedly.

## 2. Make Cache single use

**Why:** once collected, the empty slot stays and can be refilled until death or the end of the folder.

**Proposal:** pressing V releases the stored power-up and removes the Cache slot. The player has to find or buy another.

**Done when:** after release, the next power-up activates normally instead of being stored.

## 3. Make RAM Boost cheaper and clearer

**Why:** 64 bits feels too expensive for 8 seconds of higher jumps. Other USB port power-ups cost 30.

**Proposal**
- Lower the price to 40 bits (a starting value to playtest).
- Show a "HIGH JUMP" message when it is bought.

**Done when:** the new price shows in the port chooser and the message appears.

## 4. Bug: bits appear in random places

**Seen:** bits sometimes sit scattered instead of in a neat line or arc.

**Likely cause (from the code, not yet reproduced):** WI-FI drags nearby bits towards the maid. Any it has not collected when it ends stay where they were dragged.

**Fix:** let uncollected bits glide back to their original spot. Check whether stray bits also appear in runs without WI-FI.

## 5. Keep USB ports on their own

**Seen:** a port can sit inside other things, such as a folder to clean.

**Likely cause (not yet reproduced):** the spacing checks cover individual corrupted files, but may miss the folder hub and the rest of its cluster.

**Fix:** reserve clear space around each port, with no folders, files or platforms overlapping it.

## 6. New world ideas

Guiding rule: **speed comes first**, as in Sonic. Nothing should force the player to stop and wait.

| Idea | How it works | Feedback |
|---|---|---|
| Data cables | Zip wires across Bad Sectors | Strong fit: adds speed |
| Pop-up windows | Appear as routes to higher platforms | Good fit if they appear early enough to jump to |
| Overheating chips | The maid lowers the voltage to cool them | Make it one punch on a regulator while running, with no repair animation |
| Recycle Bin | A secret room full of bits | Keep it optional and short, with a quick exit |

Download bars are left out because waiting would slow the game. A Firewall gate has the same risk.

## 7. Files floating like clouds

Keep the blue sky and add files with icons drifting high up, themed by folder.

| Folder | Files |
|---|---|
| Desktop | Shortcuts and pictures |
| Downloads | ZIP and EXE files |
| Documents | Text documents and spreadsheets |
| Program Files | Installers and settings files |
| System32 | DLL and SYS files |

**Feedback:** this gives each folder its own identity cheaply. Keep them faint, slow-moving and background only, so they are not mistaken for platforms, pop-ups or corrupted files. Use original icons instead of copying Microsoft's.

## 8. Difficulty and rating

- **Fragmented System32:** Bad Sectors are rare on Desktop and more common in each later folder.
- **Disk health rating:** a grade at the end of each folder, based on corruption and viruses cleared.

## 9. Controller and Steam Deck support

**Why:** the game only understands keyboard and touch, so playing on a Steam Deck or with a controller needs manual setup.

**Proposal**
- Built-in controller support for the Steam Deck, DualSense and other standard controllers.
- Every menu works with a controller: character select, USB port choices, pause and game over. On-screen hints show controller buttons.
- Optionally, a Steam option in the Linux installer that adds MAIDRUN to the Steam library.

**For now:** add the AppImage to Steam as a non-Steam game and map the buttons to keys with Steam Input.

**Done when:** a full run can be played on a Steam Deck with only the controller, apart from typing a name.

## Suggested order

1. Bug fix and USB port spacing
2. Cache and RAM Boost
3. Sky files
4. Bad Sectors, with the difficulty curve
5. Disk health rating
6. Data cables, pop-ups, chips, then the Recycle Bin
7. Controller and Steam Deck support

Release and playtest each step separately. Update the README with each one.
