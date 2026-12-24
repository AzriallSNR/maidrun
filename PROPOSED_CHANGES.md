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

## Suggested order

1. Cache (small)
2. RAM Boost (small)
3. Bad Sectors (large, one folder first)

Release and playtest each step separately. Update the README with each one.
