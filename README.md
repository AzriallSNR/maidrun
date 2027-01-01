# MAIDRUN

© 2026 AzriallSNR • Code: MIT • Art: CC BY 4.0

**MAIDRUN — Bit by Bit** is a fast side-scrolling platformer. Pick one of 14 characters (twelve maids and two butlers) and run across a circuit-board world. Collect bits and clean the system of computer viruses with punches and lightning shots. Get the highest score you can.

It is a single HTML5 canvas game in plain JavaScript, with no frameworks and no build step. It runs in any modern browser, in a small nginx Docker container, or as a desktop app for **Windows** and **Linux** (Electron).

## Install from terminal

These one-liners fetch the latest release from GitHub and install the build that updates itself (the Linux AppImage or the Windows setup).

**Linux** (x86_64, no sudo; installs for your user in `~/.local/share/maidrun`, adds the `maidrun` command and a menu entry):

```bash
curl -fsSL https://raw.githubusercontent.com/AzriallSNR/maidrun/main/install.sh | bash
```

To uninstall:

```bash
curl -fsSL https://raw.githubusercontent.com/AzriallSNR/maidrun/main/install.sh | bash -s -- --uninstall
```

**Windows** (PowerShell; downloads the setup exe to `%TEMP%` and runs it):

```powershell
irm https://raw.githubusercontent.com/AzriallSNR/maidrun/main/install.ps1 | iex
```

To uninstall on Windows, use **Settings → Apps → Installed apps → MAIDRUN**.

If you like, read the script before running it: [install.sh](install.sh) · [install.ps1](install.ps1).

Prefer to download by hand? Use the [Releases](../../releases) page, as described under [Desktop (Windows / Linux)](#desktop-windows--linux).

## What's new

### v0.4.16
- **Extra USBs.** Picking up a USB while carrying 3 now gives you 10 bits instead of score.
- **Steady slides.** You keep facing the same way until your slide ends, including through tunnels.
- **Powered PSU slides.** Step onto a fixed PSU strip to slide at 1.8x running speed. You are invulnerable and defeat ground bugs along the way; jump to end the slide early.
- **RAM timer.** Fixing RAM starts a 60-second HUD timer. Power-ups picked up during it last 1.5x as long. Passing RAM no longer makes your power-ups shorter.
- **Bigger worms.** Worms and their halves are 1.5x larger, and shooting a whole worm splits it just like punching it.

### v0.4.15
- The GPU target gets first pick of the flat spots before the rest of each folder is generated, so it appears more often. It now appears only after at least 45 bits along the floor, giving you a chance to collect enough bits to use it. It can appear early in a folder once those 45 bits are available.
- Later folders are longer, growing by 10% of their original length with each folder step: Downloads is 10% longer, Documents 20%, Program Files 30% and System32 40%, with the same density of content. Endless and the tutorial are unchanged.

### v0.4.14
- **Loose RAM.** Jump onto a loose memory stick to make timed power-ups last 50% longer for the rest of the folder. Passing it without fixing it makes them run out sooner.
- **Glitching GPU.** Shoot the reset target to make its flickering platforms solid and collect up to 30 bits.
- **Surging PSU.** Punch the breaker to turn floor sparks into a short speed boost, or jump over the sparks to skip it.

### v0.4.13
- **A slower, crackling punch.** The punch lasts a little longer so you can see it, and lightning now crackles forward and spreads into a wall that hits anything in front of her within her height.
- **Flyers overhead.** The punch does not hit flyers above her head from the ground. Jump, then punch while in the air to hit them.
- **Zip lines on a platform.** Each zip line now starts on a raised launch platform reached by a step. The arrows on the platform mark the way. Run right along the launch platform into the zip line to grab it automatically, or jump to grab the cable in mid-air at full speed. Run along the floor to skip it.
- **Tutorial zip line.** Tutorial station 8 uses the same step and launch platform and teaches you to climb up and run into the zip line, or stay on the floor to skip it.
- **Folder clusters on fan platforms.** The high platforms reached by fans now hold a folder with files to clean, like the clusters on the floor.
- **Boss side contact.** Touching a boss from the side, or the edge of its head without a proper stomp, now bounces you off and adds 10% corruption instead of killing you. Stomps still damage the boss, and its shots, blasts, shock waves and dashes still kill.
- **Slide lightning.** Sliding now sends out a lightning arrow, and the slide defeats viruses as far forward as the tip of the arrow, in either direction.

### v0.4.12
- **X confirms menus.** The X jump key now confirms menus and text dialogs like Space and Enter. In a text dialog, press ↑ first if you want to type a name starting with X.
- **Automatic zip lines.** Run right along the floor into the start of a zip line to grab it automatically. Jump before it to skip it. The two steps before each zip line are gone.
- **Tutorial.** A short tutorial teaches the controls and rules. It is offered on your first play and can be replayed from TUTORIAL on the title screen. It can be skipped, has no high score and you cannot die in it.
- **Clearer slide switches.** Slide switches are bigger, with a pulsing marker, a SLIDE label, arrows on the approach and a flat run-up. Cooling a chip gives 40 bits. Missing one adds 40% corruption that stays locked for the rest of the folder.

### v0.4.11

- **Slides defeat bugs.** Sliding into a virus defeats it with the normal score, bits and corruption reward, without using up FIREWALL.
- **Slide tunnel bounce-back.** Walking into the side of a slide tunnel without sliding bounces you back slightly so you can slide straight through.
- **No stuck bugs.** Ground viruses that get nudged by ramps or slide tunnels now keep enough room to patrol cleanly.
- **More hills and hilltop platforms.** Every folder has more hills, every hill has a platform above it, and corrupted floors and USB ports stay at their full counts.
- **RAM BOOST costs 30 bits.** RAM BOOST now costs 30 bits at a USB port and is included in auto-pick.
- **Clearer corruption popups.** Touching a corrupted floor near 100% corruption now shows the actual amount added up to the cap.
- **Files stay in the open.** Corrupted files and file clusters no longer sit under higher platforms or inside slide tunnels, and sliding past a file no longer starts cleaning it.
- **Overheating chips.** Folders now have hot chips embedded in the floor with slide switches ahead of them. Slide over a switch to cool its chip for +100 score and -10% corruption; leaving a chip hot raises the corruption penalty for later skipped viruses.
- **Space confirms menus.** Pressing Space confirms menus and text dialogs like Enter, and holding Space will not confirm the next screen or jump on the first frame of play.
- **Three slide tunnels, no cable ducts.** Cable ducts are removed and every folder now has three slide tunnels.

### v0.4.10

- **CACHE is used once.** Using a stored power-up uses up the Cache, so you need to find or buy another one to store a power-up again.
- **Disk health.** When you clear a folder, the results show a Disk health grade from S to D, based on how many bugs you squashed and how high corruption got. It does not change your score.
- **Corrupted floors bounce you out.** In folders, the first time you touch a corrupted floor it still adds +20% corruption, and now it also bounces you out past the edge. There are fewer corrupted floors in each folder.
- **Bits come back on RETRY FROM SAVE.** Bits that WI-FI pulled away return to where they started if that place is at or ahead of the save point.
- **USB ports stand clear.** In folders, USB ports keep more space from file clusters, corrupted files and platforms.

### v0.4.9

- **Curved ramps.** Run up and down hills without jumping. Each ramp starts with a gentle slope, curves upward and becomes gentle again at the top, and the way down works the same.
- **Slide tunnels.** Press ↓ or S, or the SLIDE button on a phone, to slide through a tunnel and collect the bits inside. You can also jump up the steps and run across its roof.
- **Zip lines.** Climb the steps and jump to grab a zip line. Press Space, X or ↑ again (JUMP on a phone) to jump off, or ↓ or S (SLIDE on a phone) to drop; otherwise you let go automatically at the end.
- **Corrupted floors.** In folders, corrupted floors replace pits, bridges, crumbling floors and deadly patches. Touching one adds +20% corruption, once per patch, or you can jump over it.
- **Higher floor and following camera.** The floor is higher in every mode, so the phone controls no longer cover your character's feet. The camera follows you upward when you jump high or climb a hill.
- **New floor look.** The floor has cleaner circuit traces and brighter edges to show where you can run, and platforms have rounded corners.
- **New punch pictures for all 14 characters.** Every character has a new punch animation and a new pose for riding zip lines.
- **Endless.** Endless keeps its old layout, but gets the higher floor, the following camera and the new floor look.

### v0.4.8

- **CPU fans.** Run over a fan in the floor to be lifted onto a high platform.
- **Longer punches with lightning.** Punches reach further, and every character's fist sparks with lightning. Mara-Jade has new punch pictures.
- **CACHE.** Pick up CACHE to store your next power-up for later. Press V, or the CACHE button on a phone, to use the stored power-up.
- **RAM BOOST.** Buy RAM BOOST at a USB port for 64 bits to jump twice as high for 8 seconds.
- **Worms.** Punching a Worm splits it into two halves, and each half needs another punch. Jumping on a Worm or hitting it with a lightning shot defeats it in one hit.
- **Spyware.** Spyware hides in the floor, flashes a warning as you get close, then rises out and chases you.
- **Your name.** The first time you open the game after getting this update, it asks for your name (up to 12 characters) and whether you want to share your scores. It remembers your answers.
- **Score sharing is your choice.** If you choose Yes, the game sends the best score saved on this device under your name, and your better scores from later runs, to a shared leaderboard on your home network. If you choose No, your scores stay on this device; any scores you shared before that are not removed.
- **Change sharing later.** Press S on the title screen, or tap the scores status there, to open the leaderboard settings. Saving a server address turns sharing on, and choosing to keep scores local turns it off.

### v0.4.7

- **Slide.** Press ↓ or S while running, or the SLIDE button on a phone, to slide under low cable ducts and collect the bits there.
- **New falling and sliding pictures.** Every character has a new picture for falling and another for sliding.
- **Save gates.** Run through a save gate to save, and a green hologram of the character who saved appears inside.
- **Tougher brute viruses.** Brute viruses now take two lightning shots and crack after the first, but jumping on one still defeats it at once.
- **Menu on the game-over screen.** Choose **MENU**, or press T, to return to the title screen.
- **Name and score changes.** Changing your name no longer changes the name on your old scores, and starting a run no longer gives you 10 points.
- **Character picture fixes.** Suki's long red skirt is split so her legs show, and the leg colours of Kurumi and Lyra are fixed.

### v0.4.6

- **Fresh start at save points.** Retrying from a save point now gives you 0 bits, and the bits ahead of you reappear.
- **New save-point gate.** A floating hard drive sits over a gate that changes from red to green and shows SAVED when you reach it.
- **More USB ports.** USB ports appear more often the further you run while carrying a USB stick.
- **Files on higher platforms.** Corrupted files can appear on higher platforms, and their rewards stay up there.
- **Platform walls.** Platform walls are drawn with whole computer chips and pulsing lights.
- **Fix for platforms.** Platforms no longer appear too close to a save point.

### v0.4.5

- **Lightning costs more.** A lightning shot now costs 15 bits, or 12 bits for Hera. Shots at faraway targets are less accurate, with Sera still the most accurate at long range.
- **Cleaning animations for everyone.** All 14 characters kneel and wipe when they repair a corrupted file, each with their own animation.
- **Akai is now Nigel.** Akai has a new name, Nigel, and swapped theme colours with Tetsu: Nigel's is now blue and Tetsu's is red.

### v0.4.4

- **Tidy title menu.** The title screen has four equal buttons in a neat grid, and the version number now sits above the sound button. Move between the buttons with the arrow keys or Tab, or use a mouse or touch screen.
- **Save points.** Hard-drive save points appear in both FOLDERS and Endless, letting you choose **RETRY FROM SAVE** after you lose. Any retry, from a save point or from the start of a folder, resets your score to 0, and a retried run can't enter the high-score table.
- **Nigel's shark tail.** Nigel (then called Akai) now shows his new shark tail in his standing and running pictures.
- **More platforms and stairs.** There are more platforms, with stairs that go up, rise and fall, or end in a jump down to another platform. The walls under platforms now match the floor.

### v0.4.3

- **Character perks.** Every character now has one small perk that is always on. There is no new button or cooldown.
  - **Aria:** a bug you miss adds 16% corruption instead of 20%.
  - **Hera:** a lightning bolt costs 8 bits instead of 10, and the warning reads "NEED 8 BITS".
  - **Mara-Jade:** WI-FI pulls in bits from 180 units away instead of 150. Her kneel-and-wipe is unchanged.
  - **Sera:** long-range bolts drift up or down by at most 60 units instead of 80.
  - **Iris:** her top speed is 10.3 instead of 10.
  - **Lyra:** corrupted files repair in 1.15 s instead of 1.4 s.
  - **Kira:** bits dropped by viruses are caught from 22 units away instead of 18.
  - **Vess:** the PING double jump lasts 12 s instead of 10 s.
  - **Suki:** the camera keeps her further left, so she sees about 38 units further ahead.
  - **Lexi:** each new bit milestone (8-BIT, 16-BIT and so on) gives her 2 bonus bits.
  - **Taka:** squashing a virus removes 11% corruption instead of 10%.
  - **Kurumi:** after her FIREWALL breaks she is safe for 1.5 s instead of 1 s.
  - **Akai:** he starts each folder with 5 bonus bits. Retry does not add them again, and Endless gives them once at the start.
  - **Tetsu:** a bug you miss adds 18% corruption instead of 20%.
- **Perk line on the select screen.** Under the name and role, one line describes a perk in the character's colour. With a mouse it shows the perk of the card you point at. With the keyboard or a touch screen it shows the perk of the highlighted card.
- **Version on the title screen.** The game version is shown in the bottom-right corner of the title screen.

### v0.4.2

- **TROJAN.EXE without the bow.** The TROJAN.EXE boss is redrawn without the bow.
- **Folder-node clusters.** Each folder has a folder hub raised above the floor, with 3 to 5 files per folder. Corrupted files stay on the floor.
- **Mara-Jade stocking wipe.** Mara-Jade (only her) kneels and wipes a corrupted file while she cleans it, in her stocking sprite.
- **Hera stocking ninja run.** Hera runs with her stocking ninja run.
- **Escape / P pause menu.** Escape or P opens a pause menu with Resume, Restart and Return to title.
- **Lightning bolt costs 10 bits.** A shot now costs 10 bits (was 4), and a shot without enough bits shows "NEED 10 BITS".
- **Broken-heart notice removed.** The broken-heart "xN lost!" landing notice and its sound are gone.
- **One-way raised platforms.** Raised platforms can be jumped onto from below and dropped through. Under each one is a full circuit-board support across the whole platform width, in the floor's green or red, and you can go back to earlier parts of the level.
- **Butlers Akai and Tetsu.** Akai and Tetsu join as butlers. Tetsu is the 14th character.
- **7x2 select grid.** The maid select screen is a 7 by 2 grid with all 14 characters.

### v0.4.1

- **USB chooser from the action buttons (C1).** While the USB port chooser is open, punch (Z or PUNCH) moves to the next power-up, the lightning shot button (C or the star button) moves to the previous one, and jump (Space, X, ↑ or JUMP) confirms. 1/2/3/4, ←/→, A/D, Enter and Esc still work. While the chooser is open these buttons do not punch, jump or fire, and holding the confirm button does not make her jump as it closes. The game still freezes while you choose, and the 3-second auto-pick is unchanged.
- **Corrupted files stay on the floor (C2).** Raised files were tried and then dropped at Master's request, so files sit on the floor as in v0.4.0 and the cleaning art can be drawn beside them.
- **Rewards from cleaned files are not picked up for you (C3).** The floppy or USB stick pops out of the repaired file, falls back beside it and stays there. You only get it if you touch it. If you run past and it leaves the screen behind you, it is gone, so slow down or turn back if you want it. A USB stick from a file only counts as finding a USB once you pick it up. Bits from squashed viruses still fly to you, and a repair still gives +100.
- **Cleaning takes longer (C4).** A repair now takes 1.4 seconds (was 0.6). She still does not have to stop, and the repair frames are stretched over the longer time.
- **Corruption gets worse on screen (C5).** Below 40% the screen tears lightly, as before. From 40% the playfield starts to jitter and shake a little and the tears get stronger. From 60% bigger slices break off, the colour split is wider and the picture jumps for a moment. From 80% the jitter is heavy and the screen looks torn, and at 100%, while bits drain, it is at its worst. All of this is visual only: pits, traps and collisions stay where they are, and the HUD stays still. Squashing a virus lowers corruption, and the effect calms down with it. The corruption rules are unchanged.
- **Long shots are less accurate (C6).** Within 220 units of the maid the lightning bolt is exactly as accurate as before. The farther away the target is when you shoot, the less the bolt steers and the further up or down it may drift, so it can fly past. A target near the right edge of the screen is about a coin flip. Bolt speed, range and cost are unchanged, and a straight shot with nothing to aim at still flies straight.
- **Stocking trial sprites (trial).** Mara-Jade, Kira, Sera, Iris, Aria, Vess, Lyra, Hera, Taka and Kurumi wear stockings in their standing pose and their 8-frame run. Their jump, attack, hurt, front and cast poses are unchanged, and Suki and Lexi are unchanged. This is a trial: the previous sprites are kept, and a later update can put them back if you prefer them.

### v0.4.0

- **Smoother run (D1).** All twelve maids now run on a new 8-frame cycle, played at 18 to 24 frames per second depending on how fast she is going. The little up-and-down bob is half as big and the forward lean is kept.
- **Folders are three times longer (D2).** Desktop, Downloads, Documents, Program Files and System32 are now 24,000, 27,000, 30,000, 33,000 and 36,000 units. Everything that paces a folder (where traps, pickups and USB ports start and how far apart ports are) stretches with it, and the progress bar and the green-to-red floor gradient stretch to match. Virus density, the 3-segment safe opening and the trap-free run-up to each boss are as before. Endless is unchanged.
- **Faster lightning bolts (D3).** Homing bolts fly at 20 (was 8) and straight bolts at 22 (was 11), and they steer and hit reliably at the new speed.
- **PING, a double jump (D4).** A new power-up, the fourth in the USB port chooser (keys 1/2/3/4, WI-FI / FIREWALL / OVERCLOCK / PING, or tap the icon). While it is active you get one extra mid-air jump per jump, at 90% of a normal jump. It lasts 10 seconds, picking up another tops it up, and a gold ring pulses under her feet on the second jump. The HUD shows a PING icon with its timer. The 3-second auto-pick prefers a power-up you do not have. PING also comes on floppies and from corrupted files.
- **Corrupted files (D5).** Three to five glitching files lie on the floor of every folder (and now and then in Endless), never on hazards or gaps and never close to a trap or a virus. Run through one to repair it without stopping (about 0.6 seconds): you get +100 score and one floppy or one USB stick (50/50). A USB stick from a file counts as finding a USB.
- **No USB port until you find a USB (D6).** Ports only appear once you have picked up a USB stick in the run; the 30-bit buy is locked until then. It carries across folders.
- **Tougher bosses with their own faces (D7).** Boss HP is doubled (ADWARE 20, TROJAN 28, MACRO 36, ROOTKIT 44, MEGAVIRUS 60), damage per hit is unchanged, and the HP bar has readable ticks. Each boss now has its own sprites for idle, moving, telegraph and hurt, and it breaks apart from its own picture when it is deleted.
- **FIREWALL fire bubble (D8).** The flame tongues are replaced by an animated fire bubble about 95 pixels across, with a pop animation when it breaks. The 1-second grace flicker and the rules are unchanged.

### v0.3.9

- **One score per player.** The leaderboard now keeps one row per player: their best run. A new run only replaces it when its score is higher, so if you score 800 and then 400, the 400 is ignored; if Jacen then scores 1000, he moves to first place. A player is the name (capital letters and spaces at the ends do not matter: "Jacen" and "jacen " are the same player), ties go to whoever got the score first, and the game-over card says what happened: "#1! YOU TAKE FIRST PLACE", "NEW BEST!" or "LOWER SCORE IGNORED, your best stays 800". It works the same on this device and on the shared home server; an old table is tidied to the best run per name the first time the new version starts (a copy of the old list is kept).
- **The maid on every row.** Each row shows the maid the player used: a small portrait next to the name, plus the maid's name (Mara-Jade, Kurumi, Lexi...). Older scores that have no maid show a dash.
- **Home server 1.1.0.** The leaderboard server keeps one row per player too, validates the maid, and on its first start folds an existing `scores.json` down to the best run per name (the original is kept as `scores.json.pre-r23.bak`). To update it, replace `server.js` and restart; see `server/leaderboard/README.md`. Older games keep working against it, and the new game also works against a 1.0.0 server.

### v0.3.8

- **A story intro.** MAIDRUN now opens with a short story, typed out on screen like a computer starting up: power, memory and disk checks come back OK, then the log reports an intrusion, names the viruses spreading through Desktop, Downloads, Documents, Program Files and System32 and the five bosses guarding the exits, and wakes the AI maids. Then the text starts to fall apart: letters swap, the screen tears and splits into red and cyan, the floor turns red, and the last line, "we need the USER's help", types out corrupted before a blinking PRESS START (TAP TO START on touch screens). It plays by itself the first time the game is started on a device and is remembered (it is stored in the browser or app data, so deleting that data plays it once more). It takes about 24 seconds; press any key, click or tap to jump to the last line, and once more to go to the title screen. Works with keyboard, mouse and touch.
- **PLAY INTRO on the title screen.** A new PLAY INTRO button next to HIGH SCORES (or press **I**) replays the story whenever you like, and returns to the title when it ends. The title screen also gets keyboard navigation for its second row: **↓** moves to HIGH SCORES, **←** / **→** switch between HIGH SCORES and PLAY INTRO, **Enter** opens it and **↑** or **Esc** goes back to the FOLDERS / ENDLESS row.
- **A terminal window of our own.** The intro's window has a Linux-terminal-style title bar instead of the Mac-style red, yellow and green dots: a small pixel MAIDRUN mark, the path `~/maidrun/boot.log`, and square pixel `_`, `□` and `×` buttons in the game's cyan and navy. They glitch along with the rest of the screen as the corruption builds, and the close button turns red.

### v0.3.7

- **A real circuit-board floor.** The floor is now a green PCB: copper traces routed at right angles and 45°, solder pads and vias, gold edge-connector fingers along the walkable edge, and chips, resistors with colour bands, capacitors and small SMD parts scrolling past. Soft light pulses run along the traces all the time. Every bug or virus you squash fires a burst of pulses out from where it died, the traces light up and the chip LEDs flicker; squash several in a row and the board gets busier (it is capped so it never gets in the way). Boss hits fire bigger bursts, and deleting a boss lights up the whole board. In FOLDERS mode the board turns from green to red as you get close to the folder's boss, is fully red in the boss arena, fades back to green once the boss is deleted, and starts green again in the next folder. Endless stays green. The board is drawn from pre-rendered tiles, so it stays cheap to draw.
- **A shared home leaderboard.** Everyone at home can now play against the same high-score table. A small server (`server/leaderboard/`, Node built-ins only, no `npm install`) keeps the scores in one JSON file on a machine on your network, and each copy of the game sends its runs there and shows the shared list. It is for the home LAN only: it answers private addresses only by default and must never be port-forwarded. Default port 8787. See `server/leaderboard/README.md` for Docker Compose and systemd installs, backup and reset.
- **Set the server on the title screen.** Press **S** (or click the SCORES chip, top left) and enter the server address, e.g. `http://192.168.50.11:8787`. **Test** checks it, **use the home server** fills in the usual address, and **local only (clear)** switches sharing off. The default is empty, so a fresh install sends nothing anywhere; the address is kept on this device.
- **A status chip.** SCORES: **ONLINE**, **OFFLINE (queued N)** or **LOCAL** shows on the title screen and on every leaderboard card. Online, the table is the shared list; offline, it is the last shared list plus this device's own runs. Requests have short timeouts and run in the background, so the game never waits for the network.
- **Runs are never lost offline.** If the server is down or you are away from home, runs wait in a queue on the device and are sent automatically when the server answers again (retried every 20 seconds, on every new run, and when the network comes back). A Retry folder run updates its single shared row to the best score, and renaming yourself renames your shared rows. The server checks every record (name up to 16 characters, sane numbers, known mode), ignores duplicates by id and rate-limits each address lightly.
- **Five folders, five bosses: the new main mode.** The run is no longer one endless stretch. FOLDERS mode takes the maid through Desktop, Downloads, Documents, Program Files and System32, each a fixed stretch (8,000 to 12,000 units when this mode arrived; since v0.4.0 they are 24,000, 27,000, 30,000, 33,000 and 36,000 units) with its own colours for the sky and accents. A title card types the folder's path on entry (`C:\Users\<your name>\Downloads`, `C:\Windows\System32`), and the HUD shows the folder and a progress bar to the boss. Each folder is harder than the last: more and faster viruses, wider and more frequent gaps, and traps that start earlier and come more often. The existing fairness rules (hazard spacing, reachable pickups and jumpable bridges) still apply, and the last stretch before each boss has no traps.
- **Boss fights.** Each folder ends in a locked one-screen arena with a big virus guarding the exit folder: ADWARE.EXE, TROJAN.EXE, MACRO.DOCM, ROOTKIT.DLL and the final boss, MEGAVIRUS.SYS. Bosses have an HP bar and telegraphed attacks: a dash along a marked lane, lobbed malware packets with marked landing spots, a jump-and-slam shockwave you hop over, and spawned bugs. Each folder adds or sharpens attacks, and the final boss uses all four and gets faster below half HP. Stomps take 2 HP, punches 1 and lightning shots 2. Touching a boss with the FIREWALL up breaks the shield and takes 3 HP. OVERCLOCK slows a boss to 25%. Every attack can be dodged without power-ups. A beaten boss glitches apart into a big burst of bits, and the exit opens.
- **Between folders.** Clearing a folder shows its time, bits collected, bugs squashed and skipped, peak corruption and score, then continues to the next folder. Score, bits and power-ups carry over, and corruption starts from zero in each folder. Beating System32 shows a victory screen, adds a 25,000-point bonus and ends the run with a SYSTEM CLEAN score card.
- **Retry folder.** From Downloads onwards, the game-over card has a third choice, **Retry folder** (**F**). It restarts the folder you died in, with your score and bits set back to what they were when you entered it. A run keeps a single leaderboard row with its best score, and runs that used Retry are marked with ↺.
- **Endless is still here.** Pick **ENDLESS** on the title screen (← / → to choose, or click) for the classic infinite run with its original tuning. The game remembers which mode you last picked.
- **The leaderboard shows how far you got.** The DIST column is now REACHED: the furthest folder for FOLDERS runs (★ ALL for a full clear), or metres for Endless and older scores.
- **Squashed viruses burst into bits.** Every virus you stomp, punch, shoot or burn with the FIREWALL pops into 5–6 bits (7–8 for brutes and flyers). The bits scatter for a moment, then fly to the maid and are collected automatically within a second, so none can be missed.
- **Corruption meter.** A virus that slips off the screen behind you adds 20% corruption; squashing one takes 10% off. It also fades very slowly by itself (0.5% a second) but not while it is full. A meter beside the bit counter shows it, and the screen gets progressively glitchier as it rises: scanline tears, an RGB split and flicker, kept subtle enough that pits and traps stay readable. At 100% your bits drain at one per quarter of a second until you squash a virus. It starts again from zero every run.
- **Score cards show score, bits and distance.** The game-over screen and the high-score table list name, score, bits collected and distance for every run, with your latest run highlighted. The game asks for your name once, remembers it, and you can change it from the title screen (**N** or tap the name) or from the game-over screen. Scores are still stored on this device; the score records and leaderboard code are laid out so a shared home-network leaderboard can be added next, with scores queued while it is unreachable.
- **A proper death animation.** Instead of an instant game over, the maid glitches, tears into sliced pixels and breaks apart into 0s and 1s over about a second, with a short burst of screen corruption, before the score card appears. Keys pressed during it are ignored.
- **Restart no longer flashes the old screen.** Pressing restart used to start a one-second fade over the frozen last frame of your previous run before the new run was set up, so you saw the old screen again. The new run is now set up at the instant you press restart and fades in from black in a fraction of a second.

### v0.3.6

- **Viruses no longer drop power-ups.** Power-ups dropped by killed viruses couldn't be picked up (since the maids grew bigger, a drop lying on the floor was out of reach of the old pickup check), and there are now enough floppies and USB sticks on the track to get power-ups anyway. Floppies, USB sticks and bits are collected normally when you run past them.
- **OVERCLOCK slows viruses to a quarter of their normal speed** (75% slower, was half speed), so the slow-down is easy to see. It eases in and out over a quarter of a second. The maid, her jumps and her shots are unchanged, and the sky, bit-rot and bridge timing still slow to half speed as before.
- **FIREWALL looks like fire.** The orange bubble is replaced by a subtle fire around the maid: small flickering flames and rising embers in orange, red and yellow that hug her outline, so she stays clearly visible. When the FIREWALL breaks on a hit, it bursts into flames and embers instead of popping. Gameplay is unchanged.
- **Pickups stay clear of hazards.** Floppies and USB sticks are never placed over a gap and always keep at least 160 units from corrupted data, bit-rot tiles, packet-loss bridges and their gaps, pits, and viruses (including the stretch a virus patrols). The old "reward" pickup floating over corrupted patches and the pickups over gaps are gone.
- **Choose your power-up at a USB port.** Plugging in a USB stick, or pressing ↓ / S to buy for 30 bits, now opens a small chooser above the terminal with WI-FI, FIREWALL and OVERCLOCK. Pick with **1**, **2** or **3**, with **←/→** and **Enter/Space**, or by tapping an icon on touch screens. If you don't choose within 3 seconds, it picks a power-up you don't already have. Choosing a power-up you already have tops up its time; FIREWALL is greyed out while it's already armed. The game pauses while the chooser is open. When buying, the 30 bits are only charged when you confirm, and **Esc** cancels the purchase.

### v0.3.5

- **Floppy disks and USB sticks on the track.** After the opening stretch you'll now and then find pickups lying on the floor, floating over a gap, or as a reward above a trap. A **floppy disk** gives its power-up at once (the stripe and icon on its label are the HUD colour of what you'll get: cyan WI-FI, orange FIREWALL, lime OVERCLOCK). A **USB stick** hovers just off the floor with a gentle bob and glow; grab it and it goes into your inventory (up to 3, shown as slots under the bit counter; a 4th is worth 50 points). WI-FI pulls floppies and USB sticks towards you like bits.
- **USB port terminals.** Every so often a small server console with a glowing USB port stands beside the track. Run into it while carrying a USB stick and the maid plugs one in automatically (a short plug-in animation and flash), then gets a power-up. No stick? Press **↓ / S** (or the PORT button on touch screens) while touching it to buy one for **30 bits**; the price is shown above the terminal and greys out when you can't afford it. A terminal hands out a power-up you don't already have; if you have all three it tops up whichever timer is lower. One use per terminal. Terminals never block the path or hurt you, and they never appear next to a trap or a virus.
- **Floor traps,** introduced gradually and a little more often the further you get and the higher your bit era:
  - **Corrupted data:** flickering glitch patches on the floor. Touching one counts as a hit: with FIREWALL up the firewall pops and you get a second of grace, otherwise it's fatal. Stomping doesn't help, but a short hop always clears it.
  - **Bit rot:** discoloured, cracked tiles that crack and shake when you step on them and crumble half a second later. Keep moving and you're fine; stand still and you fall.
  - **Packet-loss bridges:** blinking data bridges over pits on a steady rhythm: solid for 1.4 s, flickering as a warning for 0.5 s (still solid), gone for 0.6 s. You can walk across in time or simply jump the gap, which is never wider than a normal jump.
- OVERCLOCK slows the bit-rot timer and the bridge rhythm to half speed along with the rest of the world. Pits still kill through FIREWALL. The level generator never puts two hazards closer than 300 units, never puts viruses on a trap segment or right after a bridge, and always leaves solid runway before and after every trap.

### v0.3.4

- **A living night sky.** The empty sky above the level now has quiet, purely decorative scenery: slow parallax banks of "data clouds" with blinking data pixels, a distant network of glowing nodes joined by faint links with tiny 0/1 packets travelling along them (the packets take the colour of your current bit era), and occasional sky traffic: a shooting star every so often and a slow satellite with a blinking red light. It sits well above the playfield, is drawn very faintly, never collides with anything, and can't hide viruses, bits or the HUD. It slows down with OVERCLOCK (the sky runs at half speed, and the red/blue Doppler tint washes over it too), and freezes when paused.
- **Bigger maids.** All twelve playable maids are 30% bigger (65×130 instead of 50×100) so they hold their own in the wider view, and the maid-select portraits are a little bigger too. The hitbox grew by the same factor, so it still matches the visible figure. Jump height, jump distance, speeds, gap and obstacle sizes, WI-FI range and power-up times are all unchanged. Flyers hover slightly higher so you can still walk underneath them.

### v0.3.3

- **Sharp, widescreen picture.** The game now uses a 16:9 view (960×540 game units instead of 800×400) and draws at your screen's real resolution, including high-DPI displays, instead of stretching a small 800×400 image. Text, HUD, effects and the maids are crisp at 1280×720, 1080p and beyond, and the window letterboxes cleanly when it isn't 16:9 (resize and F11 fullscreen both work).
- **You see more of the level.** The world is the same size as before (same jumps, speeds, power-up times and maids), but the wider view shows about 20% more track, most of it ahead of the maid, plus more sky above her. The title and maid-select screens keep their layout and are scaled up to fill the wider screen.
- The desktop app no longer scales the page with a CSS transform; the game sizes its own canvas. The web/Docker build fills the browser window the same way.

### v0.3.2

- **FIREWALL now actually saves you.** Touching any virus (walker, brute or flyer, side or top) with FIREWALL up destroys the virus with its normal kill effects (score, possible power-up drop), pops the FIREWALL and leaves the maid alive with one second of flickering invulnerability. Before, the FIREWALL was used up but the virus stayed put, so the next frame killed her. Stomping a brute or flyer from above is still just a stomp and keeps the FIREWALL. Pits still kill through it.
- **Visible run animation for every maid.** The run cycle now has its own clock (faster legs at higher speed, never slowed by OVERCLOCK) plus a small bob and forward lean, because the art's four run frames differ by only a few pixels.

### v0.3.1

- **FIREWALL stays up until it takes a hit.** No more countdown: the orange bubble blocks exactly one hit and then pops. Picking up a second one while it's armed does nothing extra.
- **WI-FI lasts 10 seconds** (was 5), pulling in bits within about 150 pixels.
- **OVERCLOCK now slows the world instead of speeding you up.** For 8 seconds every virus (walkers, brutes and flyers), their animation, their dead-frame animation and falling power-up drops run at half speed, while the maid, her jumps and her own shots stay at normal speed. A Doppler-shift tint shows it's on: the side of the screen the maid is heading towards shifts blue and the side behind her shifts red, swapping smoothly when she turns round, and the viruses get a faint red/blue colour split. The OVERCLOCK bar stays lime.
- **HUD:** WI-FI and OVERCLOCK show a countdown bar with seconds left; FIREWALL shows ACTIVE with no bar.

### v0.3.0

- **Bits instead of rings.** Collectibles are now glowing bits that flip between 1 and 0 on the spot, and the HUD has a bit counter. Scattered bits fly out when you're hit.
- **Milestones** at 8, 16, 32, 64, 128, 256, 512 and 1024 bits. Each one shows a banner, plays a short SID-style chiptune jingle, and changes the bit counter's style through the computer eras (C64, Amiga/Mega Drive, PS1, N64, then neon). The counter keeps the highest era reached in a run.
- **Lightning shot costs 10 bits.** With fewer than 10 the game shows "NEED 10 BITS".
- **New power-ups:** WI-FI (pulls bits in, was the magnet), FIREWALL (blocks one hit, was the shield) and OVERCLOCK (was the speed shoes), each with its own original icon.
- **No third-party art left.** The last Kenney Platformer Pack sheets were removed and replaced with original art.
- Collecting 100 bits no longer resets the counter, so the higher milestones can be reached.

## Controls

| Key | Action |
| --- | --- |
| ← / → | Move |
| Space, X or ↑ | Jump (press again in mid-air while PING is active). On a zip line, press again to jump off |
| Z | Punch |
| C | Lightning shot (costs 15 bits, or 12 bits for Hera) |
| ↓ or S | Use a USB port terminal: buy a power-up, usually for 30 bits (carried USB sticks plug in automatically). Otherwise, slide while on the ground, or drop off a zip line |
| V | Use the power-up stored in CACHE |
| 1 / 2 / 3 / 4 / 5 / 6 | In the USB port chooser: pick WI-FI / FIREWALL / OVERCLOCK / PING / CACHE / RAM BOOST (30 bits) directly |
| ← → or A / D, Z / C, Enter / Space / X / ↑, Esc | In the USB port chooser: move (Z = next, C = previous), confirm, cancel a purchase |
| Zip line | Jump up the step and onto the zip line platform, then run right into the zip line to grab it automatically. Stay on the floor to skip it. Press Space, X or ↑ to jump off, or ↓ or S to drop. |
| P or Esc | Pause |
| M | Mute |
| R | Restart |
| ← / → on the title screen | Choose FOLDERS or ENDLESS |
| N on the title screen or game-over screen | Change your name. On the title screen you can also tap your name at the top right, or choose **change name** on the high-score table |
| S on the title screen | Score server settings (shared home leaderboard). Tap the scores status at the top left to open them on a phone |
| F11 | Fullscreen (desktop app) |

On a phone, use the on-screen buttons to move, jump, punch and shoot. **SLIDE** slides or drops you off a zip line, **PORT** opens a USB port, and **CACHE** appears when you have a stored power-up.

On the game-over screen, press **S** for **RETRY FROM SAVE** (if you reached a save point), **R** to restart, **M** to change character, **T** for **MENU** to return to the title screen, **N** to change your name or, in FOLDERS mode from Downloads onwards, **F** to retry the folder. You can also click or tap these choices. Retrying from a save point or a folder starts your score again from 0, and that run is not saved to the high-score table. High scores are saved locally: in browser localStorage, or in the app's user-data folder for the desktop build, and are also sent to the home leaderboard if you chose to share them.

## Run it

### Desktop (Windows / Linux)

Download the latest build from the [Releases](../../releases) page.

- **Windows**: `MAIDRUN-x.y.z-portable.exe` runs straight away; `MAIDRUN-x.y.z-setup.exe` installs it. The builds are not code-signed, so SmartScreen may show "Windows protected your PC". Click **More info → Run anyway**.
- **Linux**:
  ```bash
  chmod +x MAIDRUN-*-linux-x86_64.AppImage
  ./MAIDRUN-*-linux-x86_64.AppImage
  ```
  If it complains about FUSE, install `libfuse2` (Debian/Ubuntu: `sudo apt install libfuse2`, or `libfuse2t64` on Ubuntu 24.04+). Another option is to unpack the `.tar.gz` and run `./maidrun`.

The window opens at 1280×720, and the game scales to fit while keeping its aspect ratio.

#### Automatic updates

The Windows **installer** (`-setup.exe`) and the Linux **AppImage** update themselves. On startup they quietly check this repository's [Releases](../../releases), download a newer version in the background, and then ask whether to restart now or later. If you choose later, the update installs the next time you quit. If you're offline, nothing happens and the game just starts.

The Windows **portable exe** and the Linux **`.tar.gz`** don't update themselves. Download a new copy from Releases when you want a newer version.

### Browser

Open `game/index.html` directly, or serve the folder:

```bash
node tools/build/write_version.js   # refreshes game/version.js (the title-screen version) from package.json
python3 -m http.server 8080 -d game
# then open http://localhost:8080/
```

### Docker

```bash
node tools/build/write_version.js
docker build -f docker/Dockerfile -t maidrun .
docker run -d --name maidrun --restart unless-stopped -p 8090:80 maidrun
# then open http://localhost:8090/
```

### From source (desktop)

```bash
npm ci
npm start            # run the Electron app
npm run dist:linux   # AppImage + tar.gz into release/
npm run dist:win     # portable .exe + NSIS installer (on Windows)
```

## Making a release

GitHub Actions (`.github/workflows/build.yml`) builds the Windows and Linux packages on every push to `main` and uploads them as workflow artefacts. To publish a release:

1. Bump `version` in `package.json` (e.g. `0.3.0`), add a matching `### v0.3.0` section under [What's new](#whats-new), and commit.
2. Tag and push:
   ```bash
   git tag v0.3.0
   git push origin main v0.3.0
   ```
3. The workflow takes that version's section from [What's new](#whats-new) for the release notes and adds the install instructions after it. If the section is missing, the release fails before anything is created. You can preview the notes with `node tools/build/release_notes.js v0.3.0`.
4. The workflow builds both platforms and attaches the `.exe`, `.AppImage` and `.tar.gz` files to the GitHub Release for that tag, together with `latest.yml`, `latest-linux.yml` and the `.blockmap` files that the self-updater reads. Don't delete those from a release. You can also re-run it from the Actions tab (**Run workflow** on the tag).

## Repository layout

| Path | What |
| --- | --- |
| `game/` | The game: `index.html` plus `assets/Spritesheets/*.png` |
| `server/leaderboard/` | The shared home-LAN leaderboard server (Node built-ins only) with Dockerfile, docker-compose.yml, systemd unit and its own README |
| `desktop/main.js` | Electron wrapper (window, fit-to-window scaling, F11 fullscreen, no menu bar) |
| `docker/` | nginx Dockerfile and config for the web version |
| `tools/art/` | Sprite pipeline: maid frame cutter (`make_maid_frames.py`), virus frames, PCB floor tiles, maid designs |
| `tools/build/` | `patch_build.py` + `patch_parts*.py`: the scripted patches that turned the original game (`tools/base/original_index.html`) into MAIDRUN |
| `tools/tests/` | Playwright/Chrome smoke tests (key handling, shooting, game-over flow, stretch check, …) |

To regenerate the web build from the patch pipeline (needs Python 3):

```bash
MAIDRUN_OUT=/tmp/maidrun-web python3 tools/build/patch_build.py
diff /tmp/maidrun-web/index.html game/index.html && echo identical
```

The art scripts need Pillow, NumPy and SciPy. The tests need Playwright (`pip install playwright`); set `CHROME=/path/to/chrome` to use a system Chrome. Generated intermediates go to `work/` (git-ignored, overridable with `MAIDRUN_WORK`).

## Credits

- All sprites (maids, viruses, circuit board, bits, power-ups), sounds, game design and code: **Suki, Master and Homelab Helper**.

See [CREDITS.md](CREDITS.md) and [LICENSE](LICENSE).

© 2026 AzriallSNR • Code: MIT • Art: CC BY 4.0

## Licence

- **Code:** [MIT](LICENSE), © 2026 AzriallSNR.
- **Original art** (maid sprites, viruses, circuit-board tiles, bits, power-up icons and the app icon): [CC BY 4.0](LICENSE-ART), © 2026 AzriallSNR.
- **How to credit:** "MAIDRUN art by AzriallSNR (github.com/AzriallSNR/maidrun), CC BY 4.0". Please keep the copyright notice with the code too.
