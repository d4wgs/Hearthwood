"""Right-click Glum: a single-chest menu whose items show how he is. Hover an icon for
the details; nothing else is written on screen. Nothing shows until the click.

How it works (a datapack cannot open a chest by itself):
- While a player looks at Glum, an invisible chest minecart is held a block in front of
  their eyes, so the right-click lands on it and the game opens its chest. It is removed as
  soon as they look away. The resource pack hides minecarts (all of them, in that world).
- The cart has no name (the game would draw a name in the world while it is looked at), so the
  window is painted by an oversized item in the first slot (ui_art.py).
- The slots are refilled every second, so the values stay current while it is open.
- The icons cannot be taken: anything taken out is removed from the player and put back, and
  anything put in is thrown back to them.
"""
from . import config as C
from . import hud, ui_art
from .pack import NS, ROOT_SEL

STORE = "storage glum:ui"
CART = "type=minecraft:chest_minecart,tag=gl.menu"
MINE = "minecraft:custom_data~{glum_ui:1b}"
FOODS = (("stick", "Stick", "#e2d8cc"), ("log", "Log", "#e8bd86"), ("sapling", "Sapling", "#a8e870"),
         ("mushroom", "Mushroom", "#ffd24a"))
GOOD, BAD, SOFT, LABEL = "#8cff66", "#ff6b5c", "#b9aca0", "#ded2c6"
WHITE = "#ffffff"
RAY_STEP, RAY_STEPS = 0.2, 24
# blocks the menu's line of sight passes through (anything else stops it, like a wall)
RAY_PASS = ["#minecraft:replaceable", "#minecraft:flowers", "#minecraft:saplings",
            "minecraft:leaf_litter", "minecraft:red_shrub", "minecraft:brown_mushroom",
            "minecraft:red_mushroom", "minecraft:bush", "minecraft:short_dry_grass",
            "minecraft:tall_dry_grass", "minecraft:light"]
SLOTS = ui_art.SLOTS
NAME_COL = ui_art.width("Mushroom") + 10             # food table: name, then three number columns
NUM_COL = 28


def put(key, value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'data modify {STORE} {key} set value "{escaped}"'


def number(key, holder):
    return f"execute store result {STORE} {key} int 1 run scoreboard players get {holder}"


def parts(pieces):
    """one tooltip line from (text, colour) pairs, or (text, colour, font)"""
    out = []
    for piece in pieces:
        extra = f',font:"{piece[2]}"' if len(piece) > 2 else ""
        out.append('{text:"%s",color:"%s"%s}' % (piece[0], piece[1], extra))
    return '{text:"",italic:false,extra:[%s]}' % ",".join(out)


def entry(model, name, colour, lines):
    return ('minecraft:paper[minecraft:item_model="%s:ui/%s",minecraft:custom_data={glum_ui:1b},minecraft:max_stack_size=1,'
            'minecraft:tooltip_style="%s:ember",minecraft:item_name={text:"%s",color:"%s",bold:true},minecraft:lore=[%s]]'
            % (NS, model, NS, name, colour, ",".join(parts(line) for line in lines)))


def hidden(model):
    return ('minecraft:paper[minecraft:item_model="%s:ui/%s",minecraft:custom_data={glum_ui:1b},minecraft:max_stack_size=1,'
            'minecraft:tooltip_display={hide_tooltip:true}]' % (NS, model))


BLANK = hidden("blank")


# ------------------------------------------------------------ pieces of a hover line
def pic(name):
    return (ui_art.PICTURE_CHAR[name], WHITE, ui_art.FONT)


def gap(pixels):
    return (ui_art.pad(pixels), WHITE, ui_art.FONT)


def row(picture, label, column, *values):
    """picture, label, then the values starting in the same column on every line"""
    return [pic(picture), (" " + label, LABEL), gap(column - ui_art.width(label)), *values]


def meter(key):
    return [(f"$({key})", WHITE, hud.FONT)]


def tooltips(grown):
    """{slot name: (item model, title, colour, lines)}; $(x) is filled in from storage glum:ui"""
    attack, change, history = (ui_art.width(w) + 8 for w in ("Knockback", "Damage", "Together"))
    out = {
        "portrait": ("portrait_$(stage)", "Glum", "#fff1d0", [
            [("$(title)", "$(tcolor)")], [("$(stars)", WHITE, ui_art.FONT)]]),
        "health": ("health_$(hl)", "Health", "#ff7b76", [
            meter("hbar"), [("$(health) / $(hmax)   ", WHITE), ("$(heal)", "$(healc)")]]),
        "hunger": ("hunger_$(fl)", "Hunger", "#ffa938", [
            meter("fbar"), [("$(fuel) / $(fmax)   ", WHITE), ("$(fleft) min left", SOFT)]]),
        "mood": ("mood_$(moodn)", "$(mood)", "$(mcolor)", [[("$(tip)", "#f1e4c3")]]),
        "strike": ("strike_$(stage)", "Attack", "#ff8a2a", [
            row("sword", "Damage", attack, ("$(damage)$(damageh) ", WHITE), pic("heart")),
            row("burn", "Burn", attack, ("$(burn) s", WHITE)),
            row("push", "Knockback", attack, ("$(knock).$(knockd) blocks", WHITE)),
            row("clock", "Every", attack, ("$(every).$(everyd) s", WHITE))]),
        "food": ("food", "Food", "#ffc04d",
                 [[gap(NAME_COL + ui_art.GLYPH + 4), ("Heal", "#ff7b76"), gap(NUM_COL - ui_art.width("Heal")),
                   ("Food", "#ffa938"), gap(NUM_COL - ui_art.width("Food")), ("XP", "#8cff66")]]
                 + [[pic(key), (" " + label, colour), gap(NAME_COL - ui_art.width(label)),
                     ("$(hp_%s)" % key, WHITE), ("$(php_%s)" % key, WHITE, ui_art.FONT),
                     ("$(food_%s)" % key, WHITE), ("$(pfood_%s)" % key, WHITE, ui_art.FONT),
                     ("$(xp_%s)" % key, WHITE)] for key, label, colour in FOODS]
                 + [[("Toss it to him with Q", SOFT)]]),
        "record": ("record", "Your story", "#e8c08a", [
            row("sword", "Hits", history, ("$(hits)", WHITE)),
            row("meal", "Meals", history, ("$(meals)", WHITE)),
            row("clock", "Together", history, ("$(age) min", WHITE))]),
    }
    if grown:
        out["growth"] = ("growth_max", "Fully grown", "#ffd84a", [[("He has all his XP.", SOFT)]])
        out["next"] = ("next_max", "Final form", "#ffd84a", [[("Nothing left to grow into.", SOFT)]])
    else:
        out["growth"] = ("growth_$(xl)", "Experience", "#8cff66", [
            meter("gbar"), [("$(growth) / $(need) XP", WHITE)], [("$(gnum)", WHITE), ("$(gtext)", "$(gcolor)")]])
        out["next"] = ("next_$(nstage)", "Next: $(next)", "#ffd84a", [
            row("heart", "Health", change, ("$(hmax) → ", SOFT), ("$(nhealth)", GOOD)),
            row("flame", "Hunger", change, ("$(fmax) → ", SOFT), ("$(nfuel)", GOOD)),
            row("sword", "Damage", change, ("$(damage)$(damageh) → ", SOFT), ("$(ndamage)$(ndamageh) ", GOOD), pic("heart")),
            row("clock", "Every", change, ("$(every).$(everyd) → ", SOFT), ("$(nevery).$(neveryd) s", GOOD))])
    return out


def slot(name, item):
    # a macro line is only allowed where there is something to fill in
    return f"{'$' if '$(' in item else ''}item replace entity @s container.{SLOTS[name]} with {item}"


def generate(p):
    watch(p)
    guard(p)
    gather(p)
    contents(p)


# ------------------------------------------------------------ holding the cart in front of the eyes
def watch(p):
    p.fn("ui/tick", "Every tick: hold a menu before each player who looks at a Glum, tidy up the rest.", f"""
        scoreboard players add #ui gl.tmp 1
        execute as @a[gamemode=!spectator] at @s if entity @e[{ROOT_SEL},distance=..8] run function {NS}:ui/look
        execute unless entity @e[{CART},limit=1] run return 0
        # menus nobody looked past this tick are packed away
        execute as @e[{CART}] at @s unless score @s gl.live = #ui gl.tmp run function {NS}:ui/remove
        execute as @e[{CART}] at @s run function {NS}:ui/guard
        # an icon must never leave the menu
        clear @a *[{MINE}]
        execute as @e[type=minecraft:item] if items entity @s contents *[{MINE}] run kill @s
        """)
    p.fn("ui/look", "As a player near a Glum: is the crosshair on him?", f"""
        execute unless score @s gl.pid matches 1.. run function {NS}:ui/number
        # looking steeply down, the cart would sit inside the player
        execute unless entity @s[x_rotation=-90..62] run return 0
        scoreboard players set #hit gl.tmp 0
        execute anchored eyes positioned ^ ^ ^ run function {NS}:ui/ray/0
        execute if score #hit gl.tmp matches 1 run function {NS}:ui/offer
        """)
    p.fn("ui/number", "", """
        scoreboard players add #players gl.id 1
        scoreboard players operation @s gl.pid = #players gl.id
        """)
    # Line of sight, unrolled: one function per step, no counter. Through open air a step is
    # one command; only a step with some entity close by runs the two exact checks. The ray
    # stops at the first block it cannot see through, so the menu never opens through a wall.
    p.json(f"data/{NS}/tags/block/ray_pass.json", {"values": RAY_PASS})
    for i in range(RAY_STEPS + 1):
        nxt = (f"positioned ^ ^ ^{RAY_STEP} run return run function {NS}:ui/ray/{i + 1}"
               if i < RAY_STEPS else "run return 0")
        p.fn(f"ui/ray/{i}", f"Line-of-sight step {i}, {round(i * RAY_STEP, 1)} blocks from the eyes.", f"""
            execute if block ~ ~ ~ #{NS}:ray_pass unless entity @e[type=!minecraft:player,dx=0,dy=0,dz=0] {nxt}
            # a Rotcap in the way keeps its clicks
            execute as @e[tag=gl.foe,dx=0,dy=0,dz=0] positioned ~-0.99 ~-0.99 ~-0.99 if entity @s[dx=0,dy=0,dz=0] run return 0
            execute as @e[type=minecraft:interaction,tag=gl.hit,dx=0,dy=0,dz=0] positioned ~-0.99 ~-0.99 ~-0.99 if entity @s[dx=0,dy=0,dz=0] run return run function {NS}:ui/found
            execute if block ~ ~ ~ #{NS}:ray_pass {nxt}
            """)
    p.fn("ui/found", "As the click box under the crosshair.", """
        scoreboard players set #hit gl.tmp 1
        execute on vehicle run scoreboard players operation #gid gl.tmp = @s gl.id
        execute on vehicle run scoreboard players operation #gstage gl.tmp = @s gl.stage
        return 1
        """)
    p.fn("ui/offer", "As the player: keep their menu a block ahead, making one if there is none.", f"""
        scoreboard players operation #pid gl.tmp = @s gl.pid
        scoreboard players set #has gl.tmp 0
        execute as @e[{CART}] if score @s gl.pid = #pid gl.tmp run function {NS}:ui/claim
        execute if score #has gl.tmp matches 0 anchored eyes positioned ^ ^ ^1 positioned ~ ~-0.35 ~ run function {NS}:ui/open
        execute anchored eyes positioned ^ ^ ^1 positioned ~ ~-0.35 ~ as @e[{CART}] if score @s gl.pid = #pid gl.tmp run tp @s ~ ~ ~
        """)
    p.fn("ui/claim", "As this player's menu: still the right Glum at the same stage?", """
        execute unless score @s gl.id = #gid gl.tmp run return 0
        execute unless score @s gl.cstage = #gstage gl.tmp run return 0
        scoreboard players set #has gl.tmp 1
        scoreboard players operation @s gl.live = #ui gl.tmp
        """)
    # DisplayState: a block that draws nothing. Not air: air cannot be sent to the client, which
    # then draws the cart's own chest
    p.fn("ui/open", "a new menu here: unnamed, or the game would label it in the world", f"""
        summon minecraft:chest_minecart ~ ~ ~ {{Tags:["gl.menu","gl.new"],NoGravity:1b,Invulnerable:1b,Silent:1b,DisplayState:{{id:"minecraft:structure_void"}}}}
        execute as @e[{CART},tag=gl.new] at @s run function {NS}:ui/init
        """)
    p.fn("ui/init", "As the new menu.", f"""
        tag @s remove gl.new
        scoreboard players operation @s gl.pid = #pid gl.tmp
        scoreboard players operation @s gl.id = #gid gl.tmp
        scoreboard players operation @s gl.cstage = #gstage gl.tmp
        scoreboard players operation @s gl.live = #ui gl.tmp
        function {NS}:ui/refresh
        """)
    p.fn("ui/remove", "As a menu: empty it first, so that nothing drops.", """
        data modify entity @s Items set value []
        tp @s ~ -500 ~
        kill @s
        """)


# ------------------------------------------------------------ keeping the icons in place
def guard(p):
    p.fn("ui/guard", "As a menu, every tick.", f"""
        scoreboard players add @s gl.t 1
        # something put in goes back to the player
        execute if items entity @s container.* *[!{MINE}] run function {NS}:ui/evict
        # something taken out, or a second gone by: fill it again
        execute store result score #n gl.tmp run data get entity @s Items
        execute if score #n gl.tmp matches ..26 run return run function {NS}:ui/refresh
        execute if score @s gl.t matches 20.. run function {NS}:ui/refresh
        """)
    p.fn("ui/evict", "", [f"execute if items entity @s container.{i} *[!{MINE}] run function {NS}:ui/return {{slot:{i}}}"
                          for i in range(27)] + [f"function {NS}:ui/refresh"])
    p.fn("ui/return", "Macro, as the menu: hand a foreign item back.", f"""
        scoreboard players operation #pid gl.tmp = @s gl.pid
        summon minecraft:item ~ ~ ~ {{Item:{{id:"minecraft:stone",count:1}},Tags:["gl.back"],PickupDelay:0}}
        $data modify entity @e[type=minecraft:item,tag=gl.back,limit=1] Item set from entity @s Items[{{Slot:$(slot)b}}]
        data remove entity @e[type=minecraft:item,tag=gl.back,limit=1] Item.Slot
        execute as @a if score @s gl.pid = #pid gl.tmp at @s run tp @e[type=minecraft:item,tag=gl.back] ~ ~ ~
        tag @e[type=minecraft:item,tag=gl.back] remove gl.back
        $item replace entity @s container.$(slot) with minecraft:air
        """)
    p.fn("ui/refresh", "As a menu: read its Glum and rewrite the icons.", f"""
        scoreboard players set @s gl.t 0
        scoreboard players operation #want gl.tmp = @s gl.id
        scoreboard players set #read gl.tmp 0
        execute as @e[{ROOT_SEL}] if score @s gl.id = #want gl.tmp at @s run function {NS}:ui/gather
        execute if score #read gl.tmp matches 0 run return run function {NS}:ui/remove
        execute if score #stage gl.tmp matches 4 run return run function {NS}:ui/fill_grown with {STORE}
        function {NS}:ui/fill_growing with {STORE}
        """)


# ------------------------------------------------------------ what the menu says
def stars(stage):
    return ui_art.pad(1).join([ui_art.PICTURE_CHAR["star"]] * stage + [ui_art.PICTURE_CHAR["nostar"]] * (4 - stage))


def gather(p):
    lines = ["scoreboard players set #read gl.tmp 1", "scoreboard players operation #stage gl.tmp = @s gl.stage",
             f"function {NS}:health/ensure"]
    for s in C.STAGES:
        lines.append(f'execute if score @s gl.stage matches {s} run data merge {STORE} '
                     f'{{title:"{C.STAGE_NAMES[s]}",tcolor:"{hud.TITLE_COLOURS[s]}",stage:{s},stars:"{stars(s)}"}}')
    for m, (word, colour) in hud.WORDS.items():
        lines.append(f'execute if score @s gl.mood matches {m} run data merge {STORE} {{mood:"{word}",mcolor:"{colour}",moodn:{m}}}')
    lines += [f"function {NS}:ui/{n}" for n in ("health", "hunger", "growth", "fight", "record", "advice", "foods")]
    p.fn("ui/gather", "As Glum: write everything the menu shows into storage glum:ui.", lines)

    def tenths(key, value, cap):
        """key = how full, in tenths, rounded up"""
        return [f"scoreboard players operation #f gl.tmp = {value}", "scoreboard players operation #f gl.tmp *= #10 gl.tmp",
                f"scoreboard players operation #f gl.tmp += {cap}", "scoreboard players remove #f gl.tmp 1",
                f"scoreboard players operation #f gl.tmp /= {cap}", "execute if score #f gl.tmp matches 11.. run scoreboard players set #f gl.tmp 10",
                number(key, "#f gl.tmp")]

    def bar(key, char, value, cap):
        out = [f"scoreboard players operation #b gl.tmp = {value}", "scoreboard players operation #b gl.tmp *= #20 gl.tmp",
               f"scoreboard players operation #b gl.tmp += {cap}", "scoreboard players remove #b gl.tmp 1",
               f"scoreboard players operation #b gl.tmp /= {cap}", "execute if score #b gl.tmp matches 21.. run scoreboard players set #b gl.tmp 20"]
        return out + [f'execute if score #b gl.tmp matches {i} run {put(key, chr(char + i))}' for i in range(hud.STEPS + 1)]

    health = [f"function {NS}:health/max", number("health", "@s gl.health"), number("hmax", "#hmax gl.tmp")]
    health += tenths("hl", "@s gl.health", "#hmax gl.tmp") + bar("hbar", hud.HEALTH_CHAR, "@s gl.health", "#hmax gl.tmp")
    health += [put("heal", "Healing"), put("healc", GOOD), f"function {NS}:hunger/percent",
               "execute store result score #since gl.tmp run time query gametime",
               "scoreboard players operation #since gl.tmp -= @s gl.hit",
               "scoreboard players operation #wait gl.tmp = #hurt_delay_s gl.cfg",
               "scoreboard players operation #wait gl.tmp *= #20 gl.tmp"]
    for condition, words, colour in (
            ("if score #pct gl.tmp <= #heal_pct gl.cfg", "Too hungry to heal", "#ffb347"),
            ("if score #since gl.tmp < #wait gl.tmp", "Just hit", "#ff8a5c"),
            ("if score @s gl.health >= #hmax gl.tmp", "Full", GOOD),
            ("if score @s gl.out matches 1", "Flame out", BAD)):
        health += [f"execute {condition} run {put('heal', words)}", f"execute {condition} run {put('healc', colour)}"]
    p.fn("ui/health", "", health)

    hunger = [f"function {NS}:hunger/percent", number("fuel", "@s gl.fuel"), number("fmax", "#max gl.tmp"), number("fpct", "#pct gl.tmp")]
    hunger += tenths("fl", "@s gl.fuel", "#max gl.tmp") + bar("fbar", hud.FUEL_CHAR, "@s gl.fuel", "#max gl.tmp")
    hunger += [f"function {NS}:hunger/period", "scoreboard players operation #left gl.tmp = @s gl.fuel",
               "scoreboard players operation #left gl.tmp *= #period gl.tmp",
               "scoreboard players operation #left gl.tmp /= #1200 gl.tmp", number("fleft", "#left gl.tmp")]
    p.fn("ui/hunger", "", hunger)

    growth = [f"execute if score @s gl.stage matches 4 run return 0",
              f"function {NS}:grow/need", number("growth", "@s gl.growth"), number("need", "#need gl.tmp")]
    growth += tenths("xl", "@s gl.growth", "#need gl.tmp") + bar("gbar", hud.GROWTH_CHAR, "@s gl.growth", "#need gl.tmp")
    growth += ["scoreboard players operation #more gl.tmp = #need gl.tmp", "scoreboard players operation #more gl.tmp -= @s gl.growth",
               "execute if score #more gl.tmp matches ..0 run scoreboard players set #more gl.tmp 0",
               "scoreboard players operation #logs gl.tmp = #more gl.tmp", "scoreboard players operation #logs gl.tmp += #xp_log gl.cfg",
               "scoreboard players remove #logs gl.tmp 1",
               "execute if score #xp_log gl.cfg matches 1.. run scoreboard players operation #logs gl.tmp /= #xp_log gl.cfg",
               "# one line: what is left, or what stops him growing",
               number("gnum", "#logs gl.tmp"), put("gtext", " logs to go"), put("gcolor", "#ffc04d")]

    def note(condition, words, colour):
        return [f"execute {condition} run {put(k, v)}" for k, v in (("gnum", ""), ("gtext", words), ("gcolor", colour))]

    growth += note("if score #more gl.tmp matches 0", "Ready to grow!", GOOD) + [f"function {NS}:health/percent"]
    growth += note("if score #hpct gl.tmp < #grow_health_pct gl.cfg", "Heal him to grow", BAD) + [f"function {NS}:hunger/percent"]
    growth += note("if score #pct gl.tmp <= #grow_min_pct gl.cfg", "Feed him to grow", BAD)
    growth += [f'execute if score @s gl.stage matches {s} run data merge {STORE} {{next:"{C.STAGE_NAMES[s + 1]}",nstage:{s + 1}}}'
               for s in C.STAGES[:3]]
    for s in C.STAGES[:3]:
        growth.append(f"execute if score @s gl.stage matches {s} run function {NS}:ui/next{s + 1}")
    p.fn("ui/growth", "", growth)

    def blow(prefix, s):
        """one stage's strike: damage in hearts, the rest as whole numbers and tenths"""
        body = ["scoreboard players operation #a gl.tmp = #atk_damage_%d gl.cfg" % s,
                "scoreboard players operation #c gl.tmp = #a gl.tmp", "scoreboard players operation #a gl.tmp /= #2 gl.tmp",
                "scoreboard players operation #c gl.tmp %= #2 gl.tmp", number(prefix + "damage", "#a gl.tmp"),
                put(prefix + "damageh", ""), f"execute if score #c gl.tmp matches 1 run {put(prefix + 'damageh', '.5')}",
                number(prefix + "burn", f"#atk_burn_{s} gl.cfg")]
        for key, source, ticks in (("knock", f"#atk_knock_{s} gl.cfg", False), ("every", f"#atk_wait_{s} gl.cfg", True)):
            body.append(f"scoreboard players operation #a gl.tmp = {source}")
            if ticks:
                body.append("scoreboard players operation #a gl.tmp /= #2 gl.tmp")        # ticks -> tenths of a second
            body += ["scoreboard players operation #c gl.tmp = #a gl.tmp", "scoreboard players operation #a gl.tmp /= #10 gl.tmp",
                     "scoreboard players operation #c gl.tmp %= #10 gl.tmp", number(prefix + key, "#a gl.tmp"),
                     number(prefix + key + "d", "#c gl.tmp")]
        return body

    for s in C.STAGES:
        p.fn(f"ui/fight{s}", f"{C.STAGE_NAMES[s]}'s blow", blow("", s))
        if s > 1:
            p.fn(f"ui/next{s}", f"what becoming a {C.STAGE_NAMES[s]} brings",
                 blow("n", s) + [number("nhealth", f"#health_max_{s} gl.cfg"), number("nfuel", f"#fuel_max_{s} gl.cfg")])
    p.fn("ui/fight", "", [f"execute if score @s gl.stage matches {s} run function {NS}:ui/fight{s}" for s in C.STAGES])

    p.fn("ui/record", "his history", [
        number("hits", "@s gl.hits"), number("meals", "@s gl.meals"),
        "execute store result score #age gl.tmp run time query gametime", "scoreboard players operation #age gl.tmp -= @s gl.born",
        "scoreboard players operation #age gl.tmp /= #1200 gl.tmp", number("age", "#age gl.tmp")])

    advice = [put("tip", "All is well."), f"function {NS}:hunger/percent"]
    # the most urgent thing to say wins, so it is written last
    for condition, words in (
            ("if score @s gl.stage matches 4", "Fully grown. Keep him fed."),
            ("if score #pct gl.tmp < #happy_pct gl.cfg", "He could use a snack."),
            ("if score #pct gl.tmp < #hungry_pct gl.cfg", "Starving! Feed him."),
            ("if score @s gl.mood matches 7", "Badly hurt. Feed him."),
            ("if score @s gl.mood matches 8", "Under attack! Help him."),
            ("if score @s gl.mood matches 10", "Fighting back!"),
            ("if score @s gl.out matches 1", "Feed him to relight.")):
        advice.append(f"execute {condition} run {put('tip', words)}")
    p.fn("ui/advice", "what he needs right now", advice)

    # the food table: each number, and the gap that brings the next one into its column
    foods = []
    for key, _, _ in FOODS:
        for kind in ("hp", "food", "xp"):
            foods.append(number(f"{kind}_{key}", f"#{kind}_{key} gl.cfg"))
            if kind != "xp":
                for digits, span in ((1, "..9"), (2, "10..99"), (3, "100..999"), (4, "1000..")):
                    foods.append(f"execute if score #{kind}_{key} gl.cfg matches {span} run "
                                 f"{put(f'p{kind}_{key}', ui_art.pad(max(2, NUM_COL - 6 * digits)))}")
    p.fn("ui/foods", "", foods)


def contents(p):
    taken = {*SLOTS.values(), ui_art.PANEL_SLOT}
    p.fn("ui/blanks", "the empty places",
         [f"item replace entity @s container.{i} with {BLANK}" for i in range(27) if i not in taken])
    for kind, grown in (("growing", False), ("grown", True)):
        window = hidden("panel_$(stage)")
        lines = [f"function {NS}:ui/blanks", f"$item replace entity @s container.{ui_art.PANEL_SLOT} with {window}"]
        lines += [slot(name, entry(*what)) for name, what in tooltips(grown).items()]
        p.fn(f"ui/fill_{kind}", "Macro, as the menu: write the window and every icon.", lines)
