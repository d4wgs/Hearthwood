"""THE table of Rotcap kinds. What makes one differ from another is here; everything else is
shared behaviour. To give a kind a new attack, add a Move to its list (and a clip to anim.py if
it needs its own animation); see "Adding abilities" in rotcap/README.md.
"""
from dataclasses import dataclass, field


@dataclass
class Move:
    name: str
    clip: str = "attack"        # animation it plays, from anim.py
    effect: str = "strike"      # "strike": damage the Glum it stands before.  "" : nothing built in
    reach: float = 0.0          # extra blocks the effect still lands from
    when: str = ""              # `execute` condition for choosing it; the first move is the fallback
    windup: str = "minecraft:entity.puffer_fish.blow_up"
    impact: int = 0             # ticks into the clip; 0 = at the end of its third keyframe


@dataclass
class Kind:
    number: int                 # score rc.type
    name: str
    stage: int                  # the Glum stage it is sent against
    size: float                 # model scale
    body: float                 # scale of the husk underneath: hitbox and passenger height
    health: int                 # half hearts
    damage: int                 # health a Glum loses per hit
    reach: float                # extra blocks it stops from a Glum, for its bulk
    core: str                   # the part that speaks for the body when it dies
    pitch: float                # voice
    moves: list = field(default_factory=lambda: [Move("slam")])


KINDS = {
    "sporeling": Kind(1, "Sporeling", 1, 0.9, 0.65, 16, 3, 0.0, "body", 1.5),
    "capling": Kind(2, "Capling", 2, 0.9, 1.0, 30, 6, 0.0, "torso", 1.15),
    "shelfback": Kind(3, "Shelfback", 3, 1.12, 1.2, 50, 8, 0.2, "torso", 0.8),
    "mother_rot": Kind(4, "Mother Rot", 4, 1.16, 1.45, 100, 14, 0.5, "torso", 0.55),
}

# per Glum stage: (strike distance in blocks, size of the unseen villager inside him)
STAGES = {1: (1.7, 1.5), 2: (2.0, 2.0), 3: (2.4, 2.8), 4: (2.8, 3.4)}

# events other packs (or later updates) can react to: function tags #rotcap:hook/<kind>/<event>
EVENTS = ("on_spawn", "tick", "think", "on_impact", "on_hurt", "on_death")
