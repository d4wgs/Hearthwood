# Performance: measured 2026-12-14

Forest, Glum and, for the first time, the whole pack with Rotcaps were measured on 2026-12-14, after the folder reorganisation and the lag review.

Commands executed per game tick, counted with the 26.3 server's own `/debug function` tracer (average / peak). **A command count is not a time**: a `data merge` on a display costs more than a score check. The milliseconds below come from the server's `/tick query` (headless, this PC; a tick has 50 ms).

Regression check: `python forest/tests/engine/perf.py --check` and `python glum/tests/engine/perf.py --check` compare against `testlib/perf_baseline.json` (average may rise 25% + 3 commands; peaks are printed, never failing). After a deliberate change, `--save` writes a new baseline. Each run takes several minutes: run it in the background.

## Forest (`SVMC_Forest1`, with tool wear, Domino and rotten trees)

| State | Average | Peak | 2026-12-01 |
|---|---|---|---|
| Idle, no players | 4.4 | 6 | 4.4 / 6 |
| 1 player outside the biome | 7.4 | 9 | 7.4 / 9 |
| 1 player in the biome, looking at open sky (longest ray) | 34.4 | 36 | 34.4 / 36 |
| 1 player aiming at the base of a 12-log poplar | 69.8 | 268 | 63.3 / 251 |
| 1 tree toppling | 32.4 | 134 | 30.7 / 131 |
| 10 stumps waiting (nothing due) | 13.6 | 28 | 12.8 / 24 |
| 10 trees regrowing at once (demo) | 156.4 | 2202 | 148.6 / 1747 |

Verdict: tool wear, Domino and the axe boosts add about 6 commands while aiming at a log. Nothing to fix. The baseline was not re-saved: these rows are within its tolerance.

## Glum (`SVMC_Glum1`, custom look, menu ray as changed on 2026-12-14)

| State | Average | Peak | 2026-12-01 (block look, old ray) |
|---|---|---|---|
| No Glums | 7.0 | 7 | 7.0 / 7 |
| 1 Glum, nobody within 48 blocks (frozen) | 20.6 | 161 | 20.6 / 161 |
| Idle, player 6 blocks away, any stage | 75 | 177 | 153–160 / 253–275 |
| Happy / hungry / sleeping loop, stage 4 | 79 / 79 / 70 | 199 / 196 / 162 | 170 / 170 / 151 |
| Turning to follow a player, stage 4 | 106 | 432 | 176 / 483 |
| Eating one meal, stage 1 / 4 | 90 / 89 | 240 / 241 | 171 / 187 |
| Rejecting an item, stage 1 / 4 | 96 / 98 | 211 / 206 | 183 / 210 |
| Stage-up 1→2 / 3→4 | 83 / 83 | 360 / 358 | 162 / 166 |
| Stage-down 4→3 | 85 | 338 | 175 / 544 |
| 5 Glums idle, stage 1 / 4 (player 12 blocks away) | 183 / 183 | 380 / 354 | 198 / 228 |
| 5 Glums happy, stage 1 / 4 | 203 / 204 | 515 / 495 | 225 / 280 |
| 5 Glums eating at once, stage 4 | 258 | 549 | 353 / 723 |
| 5 stage-ups at once (worst case) | 239 | 1623 | 279 / 2503 |

Real time (`/tick query`, 5 stage-4 Glums idle): **1.4–1.6 ms per tick**, against 0.6–0.8 ms with none. The block look took 2.5 ms.

Entities per Glum: 10–13 model item displays, 1 root item display, 1 interaction, 1 light block (the block look had 40–101 block displays).

### What changed on 2026-12-14

- **Custom look only:** fewer and simpler entities, about 40% less time per tick.
- **Menu line of sight** (`glum:ui/ray/0..24`): this was half of Glum's cost with a player near, about 100 commands per tick. It is now unrolled (no step counter). A step through open air is one command, and the exact checks run only where some entity is close. It also stops at the first block it cannot see through (`#glum:ray_pass`: air, grass, flowers, saplings, light and the like), so the menu no longer opens through a wall. Idle with a player near went from 151 to 75 commands.

Tracer errors seen are expected "no entity / sound too far away / can't find function glum:on_*" lines from unused hook tags.

## The whole pack with Rotcaps (`SVMC_Hearthwood.zip`)

Measured with `python combined/perf.py` (about 5 minutes; run it in the background). Milliseconds per tick from `/tick query` over 200 ticks; P95 is the slowest 5% of ticks. Headless, this PC. The numbers wobble by a few tenths between runs.

| State | ms per tick | P95 | Entities |
|---|---|---|---|
| Nothing placed, 1 player | 0.5 | 0.8 | 1 |
| 1 Glum (stage 4), player 30 blocks away | 1.4 | 4.5 | 17 |
| 1 Glum (stage 4), player 6 blocks away looking at him | 1.6 | 5.9 | 17 |
| **Night raid: Glum fighting 4 Rotcaps**, player 6 away | **3.6** | 5.7 | 58 |
| 4 Sporelings attacking Glum (he does not strike back) | 2.5 | 5.2 | 38 |
| 4 Caplings attacking Glum | 2.2 | 3.3 | 46 |
| 4 Shelfbacks attacking Glum | 2.1 | 3.3 | 46 |
| 4 Mother Rots attacking Glum | 2.2 | 3.4 | 58 |
| Everything removed again | 0.4 | 0.7 | 1 |

**Verdict:** the heaviest moment in play, the night raid, uses about **7% of the 50 ms a tick may take**. A Rotcap costs roughly 0.15 ms per tick: about 60–90 commands (mostly cheap score checks), one read of its health for the red hurt flash, and one copy of its position. Model parts per Rotcap: Sporeling 4, Capling and Shelfback 6, Mother Rot 9. In the raid, with Glum fighting back, each Rotcap adds about 0.5 ms, so the raid's 4 is a design choice, not a lag limit: even 12 would come to roughly 8 ms (15% of the budget) on the server. The client's frame rate (display entities, particles) is the likelier limit and has not been measured.

Where a Capling's commands go per tick (traced 2026-12-14, about 89 in all): `mob/tick` 20, `mob/moving` 14 (walk or stand, from the position change), `mob/act` 11, its walk animation about 15, `mob/hurt` 6, reach checks 10, the rest under 3 each.

On 2026-12-14 the paired position reads (`mob/moving` every tick; `progress`, `aim`, `leap` and spawning) became one copy into `rotcap:tmp pos`, because every `data get entity` makes the game save the whole husk first.

**Rotten trees** were not timed: near a player a rotten tree runs two particle commands every 2 seconds (`forest:rot/puff`), and the eyes and the fall only happen while one is chopped.

## Rules for new features (lag)

1. **Read entity data once.** `data get entity` and `if data entity` save the whole entity each time; on a player that includes the whole inventory. Copy what you need into storage once (`data modify storage … set from entity @s Pos`), then read the storage. Never read a player's data every tick.
2. **Every `@e` needs `type=`** and, if possible, `distance=` or `dx=`. An untyped `@e[tag=…]` walks every entity in every dimension. The two left on the tick path (`@e[tag=gl.stagger]`, `@e[tag=svmc.poisoned]`) mark mobs of any type.
3. **Put a cheap check first.** Return early when nothing is there (`unless entity …,limit=1`, an `installed` flag) and do the costly part only where it is needed, like the menu ray's one-command air step.
4. **Use the slow clocks.** What a player does not see change every tick runs every 4, 10 or 20 ticks (Glum's `gl.t` slots, `rotcap:slow`, `hearth:second`, `forest:regrow/loop`).
5. **Unroll short loops** into numbered functions instead of a step counter (the Forest chop ray and the Glum menu ray).
6. **Display entities cost the client.** Animate with interpolation (one `data merge` per keyframe), not a `tp` every tick, and count entities per creature before adding parts.
7. **Measure.** Run the two perf scripts with `--check` after a change on a tick path, and `python combined/perf.py` for the time of the whole pack.

## Not measured

- Real client frame rate: display entities (Glum 13, Rotcaps 4–9 each, falling trees), particles and the resource pack.
- Hearth buildings and NPCs in numbers (their work runs once a second, or every 4 ticks for NPC heads).
