# Template: new feature, update or change

Copy the block below into a **new session**, replace every `[x]` with your own words, and delete the lines you don't need. One feature per session keeps it cheap and fast.

Tips:
- A short, specific brief beats a long one. Numbers and "done when" matter most.
- If you don't know a number, write `your call` and Claude picks a sensible default and says which.
- Don't paste files or screenshots unless the look is the point.

---

```text
## What
Type: [x: new feature | new ability | new quest/NPC/building | balance change | bug fix | look/art change]
Name: [x: short name, e.g. "Sporeling spore burst"]
Pack: [x: forest | glum | rotcap | hearth | items | film | combined | not sure]

## Behaviour
When it happens: [x: trigger, e.g. "when a Sporeling dies"]
What it does: [x: effect in plain words]
Numbers: [x: radius, damage, seconds, chance, cost... or "your call"]
Look and sound: [x: particles, sounds, textures, or "plain"]
Who is affected: [x: player | Glum | Rotcaps | all]

## Limits
Don't touch: [x: anything that must stay the same, or "nothing special"]
Out of scope: [x: related ideas to leave for later]
Needs a design check before building: [x: yes (show me first) | no]

## Done when
- [x: what you will see in game, e.g. "the cloud slows me for 3 s"]
- Load check passes, and this scenario passes: [x: test name, or "pick the closest"]

## Handling
Install into my world: [x: no | yes, game is closed]
Rebuild the played pack (combined): [x: yes | no]
Full test suite: [x: background at the end | skip]
Update docs and memory: [x: README row only | none]
Video use: [x: yes, for a short about ... | no]
```

---

## Standing rules (already in CLAUDE.md, repeated so the brief stays short)

- The Python generators are the source of truth; never hand-edit `.mcfunction` or `build/` files.
- Read only the module being changed; check `ARCHITECTURE.md` section 7 before new mechanics.
- Quick checks first; full suites in the background; no shell `timeout` around tests.
- No subagents unless asked. Short progress updates.
- Install into a world only when asked, with the game closed.

## Filled-in example

```text
## What
Type: new ability
Name: Sporeling spore burst
Pack: rotcap

## Behaviour
When it happens: when a Sporeling dies
What it does: leaves a spore cloud that slows players and Glum's attackers briefly
Numbers: radius 3, Slowness I for 3 s
Look and sound: green dust particles, soft puff sound
Who is affected: player

## Limits
Don't touch: the Poison Ball drops
Out of scope: abilities for the other three kinds
Needs a design check before building: no

## Done when
- I walk into the cloud after a kill and get slowed
- Load check passes, and the rotcap hooks scenario passes

## Handling
Install into my world: no
Rebuild the played pack (combined): yes
Full test suite: background at the end
Update docs and memory: README row only
Video use: yes, for a short about spore bursts
```
