# Hearthwood teaser: filming notes and hw_film

Written 2026-12-03 for the 11-second teaser (Java 26.3, Replay Mod, Iris). The shot list was
not attached, so shots 1-6 are read from the hw_film request: 1 diamond spit, 2 idle face,
3 axe/topple, 4 shelf mushroom cheer, 5 Sporelings at night, 6 Glum turns with Rotcaps near.

**Labels.** *Seen in game* = you reported it working in the client. *Machine tested* = passed in
the real 26.3 server engine with a simulated player (no client, no rendering, no Iris).
*Unchecked* = neither.

## 1. What each shot can do

| Shot | Feature | Label | Trigger | What can go wrong on camera |
|---|---|---|---|---|
| 1 | Diamond spit-back | Machine tested | `/function hw_film:shot1`, stand ~2 blocks from Glum, look at him, press **Q once** | See "Diamond" below |
| 2 | Idle face held | Machine tested | `/function hw_film:shot2` | Turning still happens (good). A meal or spit still plays, then idle returns. Released by shot1, shot4, reset, restore |
| 3 | Tree toppling | Seen in game (chopping, toppling, quick sapling); the netherite Efficiency V timing is calculated, not seen | `/function hw_film:shot3`, aim at the **bottom** log, hold attack | See "Toppling" below |
| 4 | Shelf mushroom cheer | Machine tested | `/function hw_film:shot4`, press **Q once** near him | See "Mushroom" below |
| 5 | Sporelings rising | Night raids seen in game (2026-12-02); rising at a chosen mark is machine tested | mark two spots, then `/function hw_film:shot5` | See "Sporelings" below |
| 6 | Glum turns to you, Rotcaps hold | Turning and calm machine tested | `/function hw_film:shot6` | See "Turning" below |

### Diamond (shot 1)
- He reacts only to an item **a player threw** (Q) that comes within his reach: **1.5 blocks** for an
  Ember, measured from half a block above his base. A Q toss flies about 2-3 blocks.
- Timing: grabbed at once, sniff (0.4 s), cough (0.8 s), **spit at about 1.05 s**, panda sneeze and
  llama spit sounds. Nobody can pick it up for 1.25 s after the spit.
- **Which way it flies:** straight back at **the player who threw it**, in a hop (up 0.38). The aim is
  capped at 7 blocks on each axis. If the thrower is 32+ blocks away or gone, it drops about 3 blocks
  in front of Glum instead. Measured in the engine: thrown from 6 blocks south, it landed
  **1.5 blocks behind the player** (the item passes through the player's body).
- On camera: from your own eyes it flies straight at the lens. For a readable arc, film side-on
  with a Replay Mod camera.
- Nothing happens while he is **out** (dark). Throw one at a time: a stack is held and spat as one.

### Mushroom (shot 4)
- Shelf mushroom is his favourite: eat (three bites) **2.5 s**, then the **joy** face with allay
  and level-up sounds for **4 s**. About **6.5 s in all**: over half of an 11 s teaser. Start rolling before the toss.
- Each mushroom adds 40 growth. He grows at 512 growth with more than 50% fuel and health.
  **Ctrl+Q (a whole stack) feeds up to 16 at once = 640 growth = a stage-up transformation
  mid-take.** Press Q once. `reset` clears growth.

### Turning (part of shot 6, and any shot)
- He turns to the nearest **non-spectator** player within **8 blocks**, about 110° a second
  (180° takes about 1.6 s), and looks curious (allay sound) when someone walks up.
- He does **not** turn while asleep (after 30 s with nobody within 16 blocks), while out, while
  eating, spitting or transforming, or toward a **spectator**. Replay Mod's free camera is not a
  player: he turns to the player who was recording.
- With a Rotcap in reach and attacks on, he snaps to face it and strikes instead. `shot6` turns that off.
- **Wait 1 second after `shot6` before rolling.** A swing Glum had already started still lands
  (0.6 s in; measured once, hitting both Sporelings). A Rotcap swing already started lands no hit.

### Sporelings (shot 5)
- They rise from the ground with rooted-dirt particles and a warden-dig sound, then walk to
  Glum and slam (3 damage each hit). They only walk to a **lit** Glum within 60 blocks.
- **Difficulty must not be peaceful** (they are husks underneath; the game removes them in peaceful).
- Put the marks on **open, flat ground** with 2 blocks of air: `shot5` summons exactly on the mark.
  A mark on a slope or in leaves can leave one stuck (it hops after 1.5 s, steps over after 6 s).
- In normal play (not hw_film) a raid runs 14000-22000 and keeps **4** alive, rising 13-18 blocks
  out in random directions at most one every 6 s. hw_film turns this off while filming, so only
  your two appear.

### Toppling (shot 3)
- Only the **bottom log** of a natural poplar fells the tree. You must stand in the Dappled Forest.
  With netherite Efficiency V the bottom log takes about 1.6 s (9 logs) to 3.6 s (25 logs).
- The trunk falls **away from you**; all logs drop where it lands; the canopy bursts.
- **Within 33 blocks of Glum every drop flies into your inventory** (Hearth auto-pickup), so the
  logs vanish instead of piling up. For a pile on camera, film over 33 blocks from Glum, or turn it off
  for the take: `/function hearth:tune {key:"pickup_range",value:0}` and back with `value:33`
  (hw_film does not save this one).
- Creative mode drops no logs. A sapling appears at once and regrows in 30-60 s; inside a clearing
  (or 5 blocks round it) nothing regrows.

## 2. Can a Sporeling raid make Glum fight, drop a stage or go out during a take?

| | Answer | Label |
|---|---|---|
| Fight | **Yes.** He strikes any Sporeling within 2.3 blocks, every 6 s as an Ember (2 damage, 2 s burning, 3 blocks knockback). Measured: 10 blows in 30 s against two Sporelings. | Machine tested |
| Drop a stage | **No, not as an Ember.** The Ember has no stage below; at 0 health it **goes out** instead. A Hearthling or bigger would drop one stage at 0 health. | Machine tested (rule in the code and Glum suite) |
| Go out | **Not in one 11 s take from full health, but yes over several.** Measured: two Sporelings took a full Ember **60 → 24 health in 30 s** (about 13 per 11 s). A normal 4-Sporeling raid put a full Ember out in **41 s**. He heals only after 10 s without a hit, 1 point per 3 s. **Run `reset` between takes.** | Machine tested |

## 3. hw_film commands

All run with `/function hw_film:<name>` by you, near Glum. The first one saves your settings.

| Command | Does |
|---|---|
| `reset` | Rotcaps dispelled, Glum replays the Ember transformation (3 s) and ends at full health, 75% fuel, no growth; items within 64 blocks deleted |
| `day` | Time to 11000 (late afternoon), clear weather, bars hidden |
| `shot1` / `shot4` | 4 diamonds / 4 shelf mushrooms, and his mood released |
| `shot2` | Idle face held |
| `shot3` | Netherite axe with Efficiency V |
| `mark {n:1}`, `mark {n:2}` | Marks where each Sporeling rises (your feet, block centre) |
| `shot5` | Time to 18000 (midnight), Rotcaps cleared, a Sporeling at each mark facing Glum |
| `shot6` / `shot6_off` | Rotcaps and Glum hold their attacks / attacks back |
| `status` | Shows what was saved |
| `restore` | Rotcaps dispelled, mood released; game rules, time of day, Glum's bars, hunger freeze, attack and Rotcap raids back to the saved values |
| `uninstall` | `restore`, then deletes its marks, scoreboard and storage |

**While filming:** `advance_time`, `advance_weather` and `spawn_mobs` are off, Glum's hunger is
frozen and automatic Rotcap raids are off. **Time only moves forward** when set (the moon and day
count stay right), so `restore` moves the clock on to the saved time of day.

**What hw_film cannot do without touching the main packs:**
- **Restore the weather.** 26.3 has no command to read it. `restore` turns the weather cycle back
  on; the weather itself stays clear until it changes.
- **Restore Glum's stage, growth, fuel or health.** `reset` makes him an Ember; putting a grown Glum
  back exactly would mean writing his internal scores. This is why you film on a **copy** of the world.

It never edits the other packs' files. It calls their own commands; `shot6` and film mode change three
of their stored settings (`glum` attack and freeze, `rotcap` night_on), and `restore` puts them back.

## 4. Install on a copy of the world (game closed)

The worlds live in the "26.3 Recording" launcher profile's folder,
`%APPDATA%\.minecraft\instances\26.3-recording\saves`, which already holds a "Hearthwood FILM" copy.
To make a fresh copy:

```powershell
Copy-Item -Recurse "$env:APPDATA\.minecraft\instances\26.3-recording\saves\Glum Guardian Prototype" "$env:APPDATA\.minecraft\instances\26.3-recording\saves\Hearthwood FILM"
```
```powershell
Copy-Item "C:\mc-datapacks\Hearthwood\film\hw_film.zip" "$env:APPDATA\.minecraft\instances\26.3-recording\saves\Hearthwood FILM\datapacks\"
```

The copy keeps the old in-game name: in the world list, pick the folder "Hearthwood FILM" (Edit
shows it) and rename it there. Check the copy is not on Peaceful.

## 5. 15-minute in-game test (on the copy)

Before you start: open "Hearthwood FILM", stand within 6 blocks of Glum in survival, and run `/function hw_film:help`.

| # | Paste | You should see | If it fails, send me |
|---|---|---|---|
| 1 | `/function hw_film:reset` | Gold "Film mode on" line, then "Reset"; Glum shrinks/flares and is an Ember; nearby items gone | Screenshot, `/function glum:stats` output, `/function hw_film:status` output |
| 2 | `/function hw_film:day` | Sky jumps to late afternoon, clear; mood and bars over his head gone (name stays) | Screenshot of the sky and Glum, `/gamerule advance_time` output |
| 3 | `/function hw_film:shot1`, then Q one diamond at him | He grabs it, sniffs, coughs, spits it back toward you about 1 s later | Replay clip or 3 screenshots, how far you stood, `/function glum:stats` |
| 4 | `/function hw_film:shot2` | Idle face stays; he still turns as you walk round him | Screenshot of his face, `/function glum:stats` (mood line) |
| 5 | `/function hw_film:shot3`, chop a poplar's bottom log (well away from Glum, or note it's near) | Axe in inventory; log breaks in 2-4 s; tree falls away from you; sapling appears | Tree height in logs, distance to Glum, screenshot, the gold/red chat lines |
| 6 | `/function hw_film:reset`, then `/function hw_film:shot4`, Q one mushroom | He eats (2.5 s), then a big joyful face with a level-up chime | Replay clip, `/function glum:stats` |
| 7 | Stand on spot A: `/function hw_film:mark {n:1}`; spot B: `/function hw_film:mark {n:2}` | Green sparkles and the mark's coordinates in chat | The chat lines |
| 8 | `/function hw_film:shot5` | Midnight; two Sporelings rise at A and B and walk to Glum; he strikes back | Screenshot, `/execute if entity @e[tag=rc.mob]` output, `/difficulty` output |
| 9 | `/function hw_film:shot6`, walk a half circle round Glum at 5 blocks | Rotcaps stand at him without slamming; he does not strike; he turns to follow you | Replay clip, `/function hw_film:status` |
| 10 | `/function hw_film:shot6_off` | Within a few seconds they slam again and he strikes | Chat line, screenshot |
| 11 | `/function hw_film:restore` | Gold "Normal play restored"; Rotcaps fold up; bars back; time of day as before you started; time moves | `/function hw_film:status`, `/gamerule advance_time`, `/gamerule spawn_mobs` outputs |
| 12 | `/function hw_film:uninstall`, then `/datapack disable "file/hw_film.zip"` (do **not** `/reload` first) | "Removed" line, then the disable confirmation | Both chat lines, and `/datapack list enabled` |

Then close the game and delete the zip:

```powershell
Remove-Item "$env:APPDATA\.minecraft\instances\26.3-recording\saves\Hearthwood FILM\datapacks\hw_film.zip"
```

For any failure, the game log helps too: `%APPDATA%\.minecraft\instances\26.3-recording\logs\latest.log`.

## 6. Build and test

```powershell
python film/build.py
```
```powershell
python film/test_film.py --raid
```

The test boots the 26.3 server engine on a flat test world with `combined/SVMC_Hearthwood.zip`
(the build in "Glum Guardian Prototype") plus `hw_film.zip`; `--raid` also times a normal raid on an Ember.
