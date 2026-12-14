# SVMC_Rotcap1 — toadstool raiders (Java 26.3 datapack + resource pack)

Four poisonous toadstool creatures of the autumn wood. They replace the Snuffer (kept outside the project in `..\ForestClearing_archive\snuffer_v1\`) and act exactly as it did: a Rotcap rises from the ground, walks to Glum through the forest, smothers his flame, and folds up when killed. Glum strikes back at them. Tested on the headless 26.3 server. Night raids of 4 have been seen in the game client (2026-12-02); their looks up close are not confirmed yet. The previews are rendered by the generator and only approximate the game's lighting.

| Kind | Meets Glum's stage | Looks like | Health | Hit on Glum | Husk size |
|---|---|---|---|---|---|
| Sporeling | 1 Ember | A squat toadstool with a wide spotted cap | 16 | 3 | 0.65 |
| Capling | 2 Hearthling | A lanky stalker with a pointed cap, moss mantle and twig claws | 30 | 6 | 1.0 |
| Shelfback | 3 Bonfire Spirit | A hunched log beast armored in shelf fungi | 50 | 8 | 1.2 |
| Mother Rot | 4 Hearth Guardian | A towering matriarch on a root mound with an umbrella cap | 100 | 14 | 1.45 |

A Capling has the Snuffer's numbers (30 health, 6 damage). Walking speed (19), the 2 s wait between attacks, the way it is drawn off by a player, the unstuck rules for ledges and the withering at daybreak are the Snuffer's, for every kind. A kind's husk is scaled so that its hitbox suits its body.

## Try it

```
/time set night
/function rotcap:ambush
```

| Command (`/function rotcap:...`) | What it does |
|---|---|
| `ambush` | The kind matching the nearest Glum's stage rises at the edge of his clearing |
| `spawn` | The same kind rises four blocks in front of you |
| `ambush_kind {kind:"capling"}` | A chosen kind at the edge of the clearing |
| `spawn_kind {kind:"capling"}` | A chosen kind in front of you |
| `summon/<kind>` | A chosen kind rises where the command runs (use `execute positioned`) |
| `dispel` | All of them collapse |
| `tune {key:"damage_capling",value:10}` | Changes a number, see below |
| `help`, `uninstall` | |

| Key | Default | Meaning |
|---|---|---|
| `health_<kind>` | 16, 30, 50, 100 | Half hearts, for new ones |
| `damage_<kind>` | 3, 6, 8, 14 | Health Glum loses per hit |
| `speed` | 19 | Walking speed in hundredths. The walk animation is timed for 19 |
| `cooldown` | 40 | Ticks between two attacks |
| `dawn` | 1 | Rotcaps that came at night wither when the raid ends (`night_end`) |
| `max_alive`, `max_minions` | 24, 4 | Limits for minions (see below) |
| `crush`, `prey_range` | 20, 24 | Forest pack hooks: health a Rotcap loses under any toppling trunk; a Rotcap woken from a rotten tree (`#forest:hooks/rotten_wake`) hunts its chopper while they are this close, then Glum |

## Night raids

Rotcaps rise by themselves at night. The raid runs from **time 14000 to 22000** (time of day, out of 24000: about 6.7 minutes of play), and the whole time it keeps **4 Rotcaps** on the map: whenever fewer are about, another rises at the edge of Glum's clearing, at most one every 6 seconds. (Until 2026-12-02 the night was cut into raids and lulls with a quota per raid.)

- **The raid keeps 4 Rotcaps about** (`night_max`), counting every Rotcap on the map. It is the raid's target, not a cap: commands (`ambush`, `spawn`, `summon/<kind>`), minions (limited by `max_alive`) and rotten trees can add more, and the raid then waits until fewer than 4 are about.
- The kind matches Glum's stage, as with `ambush`.
- Nothing rises unless a player (not a spectator) is within **60 blocks** of a Glum that is not out (`night_range`). With several Glums, a Rotcap rises at a random one of those with a player near.
- When the raid starts and when it ends, the players within `night_range` of Glum get a short message above the hotbar (`night_cue`).
- At 22000 every Rotcap that rose at night withers (`dawn`). Sleeping through the night ends the raid.
- **Glum stays where he is.** Nothing here moves him. Rotcaps walk to him; he does not flee.

| Key | Default | Meaning |
|---|---|---|
| `night_on` | 1 | 0 = no automatic raids (commands still work) |
| `night_start` | 14000 | Time of day the raid starts |
| `night_end` | 22000 | Time of day the raid ends and the night's Rotcaps wither |
| `night_max` | 4 | The raid raises another whenever fewer than this many Rotcaps are about |
| `night_gap` | 6 | Least seconds between two rising |
| `night_cue` | 1 | The two short messages |
| `night_range` | 60 | Blocks: a player must be this close to a Glum for Rotcaps to rise there |

`night_start` must be smaller than `night_end` (the raid cannot run past midnight, time 0). Existing worlds get the new keys when the world is opened or `/reload`ed; the old raid/lull keys are removed then.

## Adding abilities later

Everything that makes a kind different is in one table, `generator/rotgen/types.py`, and every kind has open ends for new behaviour. Nothing below is used by the four kinds yet; it is tested with a stand-in pack (`tests/test_rotcap.py hooks`).

**1. React to events, from any datapack.** Each kind has function tags that are empty today. Add your function to one (tags from several packs merge):

| Tag (`#rotcap:hook/<kind>/...`) | Runs | As and where |
|---|---|---|
| `on_spawn` | once, after it is set up | the new Rotcap |
| `tick` | every tick it lives | the Rotcap |
| `think` | twice a second | the Rotcap |
| `on_hurt` | when it takes a real hit | the Rotcap |
| `on_impact` | when any of its attacks lands | the Rotcap |
| `move/<move>` | when that one attack lands | the Rotcap |
| `on_death` | once, as it begins to fold | its main body part, at its feet |

For example `data/rotcap/tags/function/hook/mother_rot/think.json` with `{"values": ["mypack:brood"]}`. Each Rotcap also has a score `rc.skill` that counts down to 0 by itself, handy as a cooldown, and `rc.id`.

The items pack uses `on_death` to drop Poison Balls. A Rotcap that withers at dawn has the tag `rc.withered` on its parts, so listeners can tell it was not killed.

**2. Spawn others.** As a Rotcap, at the place the new one should rise: `function rotcap:minion {kind:"sporeling"}`. It fails (and you can ignore that) once `max_alive` Rotcaps are about or the Rotcap already has `max_minions`. Minions carry the tag `rc.minion` and `rc.parent` = their parent's `rc.id`. To raise one anywhere, with no limit, run `function rotcap:summon/<kind>`.

**3. Give a kind a new attack.** In `types.py` add a `Move` to its list:

```python
KINDS["capling"].moves.append(Move("spit", clip="attack", effect="", reach=4.0,
                                   when="if predicate mypack:often"))
```

The first move is the fallback; later ones are chosen when their `when` condition holds (an `execute` condition). `effect=""` means the pack does nothing built in, so the move's own function does everything: add it to `#rotcap:hook/<kind>/move/spit`. `effect="strike"` damages the Glum in front of it. `reach` is how much further from Glum the move lands. To make a kind stop further away, as a ranged attacker would, raise its `reach` in the table. A new animation goes in `anim.py` as another clip (name it in `clip=`); it needs a keyframe list like `attack`.

**4. Change a kind's body.** Its boxes are in `model.py`, its keyframes in `anim.py`; rebuild with `python rotcap/generator/build.py`. Run `tests/check_geometry.py` after changing boxes.

## How it works

- A hidden **husk** does the walking, pathfinding and health; item displays ride it as the visible body (4, 6, 6 and 9 of them), so the body never trails behind. The husk carries the tags `rc.mob`, `rc.t.<kind>` and `gl.foe` (what makes Glum strike it).
- An unseen **villager** stands inside Glum while Rotcaps are about; the husk chases it with the game's own pathfinding. A player who hits a Rotcap draws it onto themselves.
- Stuck on a ledge: after 1.5 s without getting nearer it hops, and after 6 s it steps over what holds it.
- A world that had the Snuffer: the first load removes its creatures, scores and settings.
- Models, textures and keyframes are generated from `generator/rotgen/`. The design draft code is in `concept/` (the preview uses its renderer); the approved draft pictures are in `..\ForestClearing_archive\rotcap_concept\images_v2\`.

## Build and test

```powershell
python rotcap/generator/build.py
python rotcap/generator/preview.py          # previews/ (needs numpy and Pillow)
python combined/build.py                    # the combined pack the tests use
python tools/resources/check_resources.py   # parses the resource pack with the game client's own code
python rotcap/tests/check_geometry.py       # every box lands where the design puts it
python rotcap/tests/test_rotcap.py          # all kinds on a flat floor, and the hooks
python rotcap/tests/test_forest.py <copy of a world>   # through the real forest
```

After a rebuild, copy the zip into the world's `datapacks/` and the resources zip to `resourcepacks/resources.zip` (`combined/install_when_closed.py` does it safely).
