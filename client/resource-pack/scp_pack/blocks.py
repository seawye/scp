"""Facility block textures, 16x16. `textures()` maps `block/<name>` to a canvas."""

import zlib

from .canvas import Canvas, lift, mix
from .palette import (ACTION, DEEP, DIVIDER, ERROR, GRAPHITE, HEALTHY, LAB_WHITE, LAMP, NAV, PAINT,
                      RAISED, STEEL, STEEL_DARK, STEEL_LIGHT, SURFACE)

S = 16


def seed(name):
    return zlib.crc32(name.encode())


# ---- Surfaces -------------------------------------------------------------------------------

def concrete(name, color):
    """Calm cast wall: fine grain, a few pores, no border, so large walls do not show a grid."""
    c = Canvas(S, S, color).grain(seed(name), 2.6)
    for i in range(5):
        v = seed(f"{name}{i}")
        c.tint(v % S, v // 97 % S, 1 + v % 2, 1, 0.94 if i % 2 else 1.035)
    return c


def panel(name, color, rivets=True):
    """Painted metal sheet with a bevelled edge."""
    c = Canvas(S, S, color).grain(seed(name), 2.2)
    c.bevel(0, 0, S, S, lift(color, 0.16), lift(color, -0.32))
    if rivets:
        for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
            c.dot(x, y, lift(color, 0.28)).dot(x, y + 1, lift(color, -0.3))
    return c


def tiles(name, color, w, h, offset=0, joint=-0.4, grain=3.0, shine=0.09):
    """Tiles or bricks of w x h with a one-pixel joint; odd rows shift by `offset`."""
    c = Canvas(S, S, lift(color, joint))
    for row in range(S // h):
        for col in range(-1, S // w + 1):
            x = col * w + (offset if row % 2 else 0)
            tone = lift(color, ((seed(f"{name}{row}{col % (S // w)}") % 9) - 4) / 90)
            c.fill(x, row * h, w - 1, h - 1, tone)
            c.fill(x, row * h, w - 1, 1, lift(tone, shine))
    return c.grain(seed(name), grain)


def cracked(base, name):
    c = base.copy()
    x = 3 + seed(name) % 9
    for y in range(S):
        step = seed(f"{name}{y}") % 4
        x += (-1, 0, 1, 1)[step]
        c.tint(x % S, y, 2 if step == 3 else 1, 1, 0.45)
    return c


def inset(name, color, core=None):
    """Panel with a recessed centre plate."""
    c = panel(name, color, rivets=False)
    c.fill(3, 3, 10, 10, core or lift(color, -0.12)).bevel(3, 3, 10, 10, lift(color, -0.4), lift(color, 0.2))
    return c


def terrazzo(name, color):
    c = Canvas(S, S, color).grain(seed(name), 2)
    for i in range(16):
        v = seed(f"{name}-chip{i}")
        c.fill(v % S, v // 89 % S, 1 + v % 2, 1, lift(color, (-0.2, 0.22, -0.1, 0.14)[i % 4]))
    return c


def surfaces():
    out = {}
    for dye, color in PAINT.items():
        out[f"{dye}_concrete"] = concrete(dye, color)
        out[f"{dye}_terracotta"] = panel(f"{dye}-sheet", color)
    out["terracotta"] = panel("sheet", STEEL)

    slate, graphite, pale = "5C6A72", "3B474E", "AEB9BE"
    brick = {
        "stone_bricks": (slate, 8, 8, 4), "deepslate_bricks": (graphite, 8, 4, 4),
        "deepslate_tiles": (graphite, 8, 8, 0), "polished_blackstone_bricks": (GRAPHITE, 8, 4, 4),
        "quartz_bricks": (LAB_WHITE, 8, 4, 4), "tuff_bricks": ("66756F", 8, 8, 4),
        "prismarine_bricks": ("8FB1AE", 4, 4, 0),
    }
    for name, (color, w, h, offset) in brick.items():
        out[name] = tiles(name, color, w, h, offset)
        if name in ("stone_bricks", "deepslate_bricks", "deepslate_tiles", "polished_blackstone_bricks"):
            out[f"cracked_{name}"] = cracked(out[name], name)
    mossy = out["stone_bricks"].copy()
    for i in range(26):
        v = seed(f"moss{i}")
        mossy.dot(v % S, 15 - (v // 71 % 7) * (v // 7 % 3), mix("4F6B57", slate, (i % 3) / 5))
    out["mossy_stone_bricks"] = mossy

    out["polished_deepslate"] = tiles("deep", graphite, 16, 16, joint=-0.3, grain=2.2)
    out["polished_andesite"] = tiles("andesite", "808E95", 16, 16, joint=-0.25, grain=2.4)
    out["polished_diorite"] = tiles("diorite", LAB_WHITE, 16, 16, joint=-0.16, grain=2)
    out["polished_tuff"] = tiles("tuff", "72817B", 16, 16, joint=-0.25, grain=2.4)
    out["polished_blackstone"] = panel("black", GRAPHITE, rivets=False)
    out["andesite"], out["diorite"] = terrazzo("andesite", "808E95"), terrazzo("diorite", "C5CDD0")
    out["smooth_stone"] = tiles("smooth", "9AA6AC", 16, 16, joint=-0.2, grain=1.8)
    out["smooth_stone_slab_side"] = tiles("slab", "9AA6AC", 16, 8, joint=-0.3, grain=1.8)
    out["smooth_basalt"] = terrazzo("basalt", "414D54")
    out["polished_basalt_top"] = inset("basalt-top", "4E5B63")
    ribs = Canvas(S, S, "4E5B63").grain(3, 2)
    for x in range(0, S, 4):
        ribs.tint(x, 0, 1, S, 1.25).tint(x + 3, 0, 1, S, 0.6)
    out["polished_basalt_side"] = ribs
    out["dark_prismarine"] = tiles("dark-tile", "3F6166", 8, 8)

    for side in ("side", "top", "bottom"):
        out[f"quartz_block_{side}"] = concrete(f"lab-{side}", LAB_WHITE)
    pillar = concrete("lab-pillar", LAB_WHITE)
    for x in (0, 5, 10, 15):
        pillar.tint(x, 0, 1, S, 0.82)
    out["quartz_pillar_side"], out["quartz_pillar_top"] = pillar, inset("pillar", LAB_WHITE)
    # Lab wall with an amber service line at eye height.
    chiseled = concrete("lab-line", LAB_WHITE)
    chiseled.fill(0, 6, S, 1, lift(LAB_WHITE, -0.25)).fill(0, 7, S, 2, ACTION).fill(0, 9, S, 1, lift(LAB_WHITE, -0.25))
    out["chiseled_quartz_block"], out["chiseled_quartz_block_top"] = chiseled, inset("line", LAB_WHITE)

    out["chiseled_stone_bricks"] = inset("vault", slate)
    out["chiseled_deepslate"] = inset("vault-deep", graphite)
    out["chiseled_polished_blackstone"] = inset("vault-black", GRAPHITE, NAV)
    out["chiseled_tuff"], out["chiseled_tuff_top"] = inset("tuff", "66756F"), panel("tuff-top", "66756F")
    out["chiseled_tuff_bricks"] = inset("tuff-brick", "72817B")
    out["chiseled_tuff_bricks_top"] = panel("tuff-brick-top", "72817B")
    return out


# ---- Metalwork ------------------------------------------------------------------------------

def bars(vertical, color):
    c = Canvas(S, S)
    for i in range(1, S, 5):
        box = (i, 0, 2, S) if vertical else (0, i, S, 2)
        c.fill(*box, color)
        lit = (i, 0, 1, S) if vertical else (0, i, S, 1)
        c.fill(*lit, lift(color, 0.25))
    return c


def grate(name, color):
    """Walkway grating: open squares in a solid rim."""
    c = Canvas(S, S, color).grain(seed(name), 2)
    for y in range(2, S - 2, 4):
        for x in range(2, S - 2, 4):
            c.fill(x, y - 1, 3, 1, lift(color, 0.2)).clear(x, y, 3, 3)
    return c


def armour(name, color):
    """Blast plating: thick welded sheets."""
    c = panel(name, color)
    c.fill(1, 7, 14, 1, lift(color, -0.45)).fill(1, 8, 14, 1, lift(color, 0.14))
    c.dot(6, 2, lift(color, 0.2)).dot(9, 13, lift(color, 0.2))
    return c


def hazard(name, a=ACTION, b=NAV):
    c = Canvas(S, S, a)
    for y in range(S):
        for x in range(S):
            if (x + y) % 8 < 4:
                c.dot(x, y, b)
    return c.grain(seed(name), 3)


def door(color, stripe):
    """(top, bottom) of a sliding-style security door with a reinforced window."""
    top, bottom = panel("door-top", color, False), panel("door-bottom", color, False)
    top.fill(0, 15, S, 1, lift(color, -0.2)).fill(3, 4, 10, 6, DEEP).bevel(3, 4, 10, 6, lift(color, -0.45), lift(color, 0.25))
    top.fill(4, 5, 8, 4, "9DBBC6", 165)
    top.dot(6, 6, "FFFFFF", 190).dot(7, 5, "FFFFFF", 190).dot(5, 7, "FFFFFF", 190)
    top.fill(3, 12, 10, 2, stripe).fill(3, 14, 10, 1, lift(color, -0.3))
    bottom.fill(0, 0, S, 1, lift(color, 0.05))
    bottom.fill(12, 1, 2, 4, DEEP).dot(12, 2, HEALTHY).dot(13, 2, HEALTHY)
    for y in (7, 9, 11):
        bottom.fill(3, y, 9, 1, lift(color, -0.3)).fill(3, y + 1, 9, 1, lift(color, 0.14))
    for x in range(1, 15):
        bottom.fill(x, 13, 1, 2, stripe if (x // 2) % 2 else NAV)
    return top, bottom


def hatch(color):
    c = panel("hatch", color)
    for x in (4, 9):
        c.clear(x, 4, 3, 3).clear(x, 9, 3, 3)
    c.fill(4, 7, 8, 1, lift(color, 0.2)).fill(4, 8, 8, 1, lift(color, -0.3))
    return c


def lamp(name, color, lit):
    """Caged ceiling lamp."""
    glow = color if lit else lift(color, -0.72)
    c = Canvas(S, S, glow).grain(seed(name), 2)
    if lit:
        c.fill(4, 4, 8, 8, lift(color, 0.55)).fill(3, 5, 1, 6, lift(color, 0.3)).fill(12, 5, 1, 6, lift(color, 0.3))
    c.frame(0, 0, S, S, STEEL_DARK).frame(1, 1, 14, 14, lift(glow, -0.2 if lit else -0.35))
    for x, y in ((0, 0), (15, 0), (0, 15), (15, 15)):
        c.dot(x, y, STEEL)
    return c


def strip(name, color):
    """Seamless fluorescent strip: tiles into long light lines."""
    c = Canvas(S, S, lift(color, 0.45)).grain(seed(name), 1)
    c.fill(0, 0, S, 2, STEEL_DARK).fill(0, 14, S, 2, STEEL_DARK)
    c.fill(0, 2, S, 1, color).fill(0, 13, S, 1, color)
    return c


def metalwork():
    out = {
        "iron_block": armour("iron", STEEL), "netherite_block": armour("blast", GRAPHITE),
        "obsidian": armour("lining", "232C31"), "iron_bars": bars(True, STEEL),
        "iron_trapdoor": hatch(STEEL),
    }
    out["iron_door_top"], out["iron_door_bottom"] = door(STEEL, ACTION)
    ladder = Canvas(S, S)
    for y in range(2, S, 4):
        ladder.fill(3, y, 10, 1, STEEL_LIGHT).fill(3, y + 1, 10, 1, STEEL_DARK)
    for x in (2, 13):
        ladder.fill(x, 0, 1, S, STEEL).fill(x - 1, 0, 1, S, STEEL_DARK)
    out["ladder"] = ladder

    # Copper is the facility's service metal; it ages from warm brass to verdigris.
    stages = {"": "B08A5E", "exposed_": "A09078", "weathered_": "76908A", "oxidized_": "5F9088"}
    for age, color in stages.items():
        out[f"{age}copper" if age else "copper_block"] = armour(f"{age}copper", color)
        out[f"{age}cut_copper"] = tiles(f"{age}cut", color, 8, 8)
        out[f"{age}chiseled_copper"] = inset(f"{age}chisel", color)
        out[f"{age}copper_grate"] = grate(f"{age}grate", color)
        out[f"{age}copper_trapdoor"] = hatch(color)
        out[f"{age}copper_door_top"], out[f"{age}copper_door_bottom"] = door(color, STEEL_LIGHT)
        for suffix in ("", "_lit", "_powered", "_lit_powered"):
            bulb = panel(f"{age}bulb", color, rivets=False)
            bulb.paste(lamp("bulb", ACTION, "lit" in suffix), 0, 0)
            bulb.frame(0, 0, S, S, color).bevel(0, 0, S, S, lift(color, 0.2), lift(color, -0.35))
            if "powered" in suffix:
                bulb.fill(7, 0, 2, 1, ERROR).fill(7, 15, 2, 1, ERROR)
            out[f"{age}copper_bulb{suffix}"] = bulb

    out["sea_lantern"] = lamp("lab-lamp", LAMP, True)
    out["redstone_lamp"], out["redstone_lamp_on"] = lamp("alarm", ERROR, False), lamp("alarm", ERROR, True)
    out["glowstone"] = lamp("warm", ACTION, True)
    out["shroomlight"] = lamp("amber", "D98F4E", True)
    for name, color in (("ochre", ACTION), ("verdant", HEALTHY), ("pearlescent", "DDE9EE")):
        out[f"{name}_froglight_side"] = strip(name, color)
        out[f"{name}_froglight_top"] = lamp(name, color, True)

    frame = panel("frame", STEEL_DARK)
    out["reinforced_deepslate_top"] = out["reinforced_deepslate_bottom"] = frame
    jamb = hazard("jamb")
    jamb.fill(0, 0, 4, S, STEEL_DARK).fill(12, 0, 4, S, STEEL_DARK)
    jamb.fill(3, 0, 1, S, DEEP).fill(12, 0, 1, S, DEEP).fill(0, 0, 1, S, STEEL)
    out["reinforced_deepslate_side"] = jamb
    core = inset("core", GRAPHITE, DEEP)
    core.fill(6, 0, 4, S, "3E6D74").fill(7, 0, 2, S, "9ED3D6").frame(3, 3, 10, 10, STEEL_DARK)
    out["lodestone_side"] = core
    cap = inset("core-cap", GRAPHITE, DEEP)
    cap.fill(6, 6, 4, 4, "9ED3D6").frame(5, 5, 6, 6, "3E6D74")
    out["lodestone_top"] = cap
    return out


# ---- Glass ----------------------------------------------------------------------------------

def glass_pane(color, body, edge):
    c = Canvas(S, S, color, body).frame(0, 0, S, S, edge, 235)
    for x, y in ((3, 5), (4, 4), (5, 3), (4, 5), (5, 4), (10, 12), (11, 11), (12, 10)):
        c.dot(x, y, lift(color, 0.5), min(body + 70, 255))
    return c


def glazing():
    out = {}
    clear = Canvas(S, S).frame(0, 0, S, S, STEEL)
    for x, y in ((3, 4), (4, 3), (3, 6), (4, 5), (5, 4), (6, 3), (11, 12), (12, 11)):
        clear.dot(x, y, "DCE8EC")
    out["glass"] = clear
    edge = Canvas(S, S).fill(7, 0, 2, S, STEEL).fill(7, 0, 1, S, STEEL_LIGHT)
    out["glass_pane_top"] = edge
    out["tinted_glass"] = glass_pane(NAV, 190, STEEL_DARK)
    for dye, color in PAINT.items():
        out[f"{dye}_stained_glass"] = glass_pane(color, 110, lift(color, -0.35))
        out[f"{dye}_stained_glass_pane_top"] = Canvas(S, S).fill(7, 0, 2, S, lift(color, -0.2), 200)
    return out


# ---- Machinery and signage -------------------------------------------------------------------

def signage():
    """Glazed terracotta is the game's decorative set: here vents, racks, floor marks and stripes."""
    out = {}
    out["yellow_glazed_terracotta"] = hazard("yellow")
    out["orange_glazed_terracotta"] = hazard("orange", PAINT["orange"], LAB_WHITE)
    out["red_glazed_terracotta"] = hazard("red", PAINT["red"], LAB_WHITE)

    vent = panel("vent", STEEL)
    for y in range(3, 13, 2):
        vent.fill(3, y, 10, 1, DEEP).fill(3, y + 1, 10, 1, STEEL_LIGHT)
    out["gray_glazed_terracotta"] = vent

    fan = panel("fan", STEEL)
    for y in range(S):
        for x in range(S):
            dx, dy = x - 7.5, y - 7.5
            r = (dx * dx + dy * dy) ** 0.5
            if r < 6.2:
                blade = (dx * dy > 0) == (abs(dx) > abs(dy))
                fan.dot(x, y, STEEL_LIGHT if r < 1.6 else STEEL_DARK if blade else DEEP)
    out["light_gray_glazed_terracotta"] = fan

    tray = Canvas(S, S, DEEP).grain(5, 2)
    for x, color in ((2, PAINT["orange"]), (4, STEEL), (6, PAINT["cyan"]), (9, STEEL), (11, PAINT["red"]), (13, STEEL_LIGHT)):
        tray.fill(x, 0, 1, S, color)
    tray.fill(0, 7, S, 2, STEEL_DARK).fill(0, 7, S, 1, STEEL)
    out["black_glazed_terracotta"] = tray

    rack = Canvas(S, S, NAV).frame(0, 0, S, S, STEEL_DARK)
    for i, y in enumerate(range(2, 14, 3)):
        rack.fill(2, y, 12, 2, RAISED).fill(2, y, 12, 1, DIVIDER)
        rack.dot(3, y, HEALTHY).dot(5, y, ACTION if i % 2 else HEALTHY).fill(8, y + 1, 5, 1, DEEP)
    out["light_blue_glazed_terracotta"] = rack

    circuit = Canvas(S, S, "3C5348").grain(8, 2)
    for box in ((0, 3, 9, 1), (8, 3, 1, 6), (8, 8, 8, 1), (3, 11, 13, 1), (3, 6, 1, 6), (12, 0, 1, 5)):
        circuit.fill(*box, "86A88E")
    circuit.fill(4, 5, 3, 3, DEEP).fill(10, 10, 4, 3, DEEP).dot(12, 5, ACTION).dot(3, 6, ACTION)
    out["lime_glazed_terracotta"] = circuit

    cross = panel("medical", LAB_WHITE)
    cross.fill(6, 3, 4, 10, PAINT["green"]).fill(3, 6, 10, 4, PAINT["green"])
    out["pink_glazed_terracotta"] = cross

    for dye, mark in (("cyan", "9ED3D6"), ("green", HEALTHY), ("purple", ACTION), ("magenta", LAB_WHITE)):
        sign = panel(f"arrow-{dye}", GRAPHITE, rivets=False)
        for i in range(5):
            sign.fill(3 + i, 7 - i, 2, 1, mark).fill(12 - i - 1, 7 - i, 2, 1, mark)
        sign.fill(7, 4, 2, 9, mark)
        out[f"{dye}_glazed_terracotta"] = sign

    pipe = Canvas(S, S, DEEP)
    for x, color in ((1, PAINT["blue"]), (9, STEEL)):
        for i, shade in enumerate((-0.35, 0.05, 0.3, 0.1, -0.1, -0.4)):
            pipe.fill(x + i, 0, 1, S, lift(color, shade))
        pipe.fill(x - 1 if x > 1 else 0, 6, 8 if x > 1 else 8, 3, STEEL_DARK).fill(x, 6, 6, 1, STEEL_LIGHT)
    out["blue_glazed_terracotta"] = pipe

    crate = panel("crate", PAINT["brown"], rivets=False)
    crate.frame(1, 1, 14, 14, lift(PAINT["brown"], -0.25)).fill(4, 5, 8, 5, LAB_WHITE)
    crate.fill(5, 6, 4, 1, NAV).fill(5, 8, 6, 1, STEEL).dot(10, 6, PAINT["red"])
    out["brown_glazed_terracotta"] = crate
    white = tiles("white-tile", LAB_WHITE, 8, 8, joint=-0.2, grain=1.4)
    out["white_glazed_terracotta"] = white
    return out


def machines():
    out = {}
    case = panel("case", STEEL_DARK)

    front = case.copy()
    front.fill(3, 3, 10, 6, DEEP).fill(4, 4, 6, 1, HEALTHY).fill(4, 6, 8, 1, DIVIDER).fill(4, 7, 4, 1, "6E9485")
    front.fill(3, 11, 6, 2, NAV).dot(11, 11, ACTION).dot(12, 12, ERROR)
    out["observer_front"], out["observer_side"], out["observer_top"] = front, case, inset("scanner", STEEL_DARK)
    for name, light in (("observer_back", lift(ERROR, -0.6)), ("observer_back_on", ERROR)):
        back = case.copy()
        out[name] = back.fill(6, 6, 4, 4, DEEP).fill(7, 7, 2, 2, light)

    for name, tall in (("dispenser_front", False), ("dropper_front", False),
                       ("dispenser_front_vertical", True), ("dropper_front_vertical", True)):
        slot = case.copy().fill(4, 5, 8, 6, NAV).bevel(4, 5, 8, 6, DEEP, STEEL)
        if name.startswith("dispenser"):
            slot.fill(6, 7, 4, 2, ACTION)
        out[name] = slot.fill(3, 13, 10, 1, STEEL) if not tall else slot

    for name in ("furnace", "blast_furnace"):
        hot = name == "furnace"
        body = case if hot else panel("kiln", STEEL)
        out[f"{name}_side"], out[f"{name}_top"] = body, inset(f"{name}-top", STEEL_DARK if hot else STEEL)
        for suffix, glow in (("", NAV), ("_on", "E0A25A")):
            unit = body.copy().fill(3, 7, 10, 6, DEEP).bevel(3, 7, 10, 6, DEEP, STEEL_LIGHT)
            for y in (8, 10):
                unit.fill(4, y, 8, 1, glow)
            unit.fill(3, 3, 4, 2, NAV).dot(4, 3, HEALTHY if suffix else DIVIDER)
            unit.fill(9, 3, 1, 2, ACTION).fill(11, 3, 1, 2, STEEL_LIGHT)
            out[f"{name}_front{suffix}"] = unit

    # Steel storage drum.
    side = Canvas(S, S, PAINT["gray"]).grain(11, 2)
    for y in (0, 5, 10, 15):
        side.fill(0, y, S, 1, STEEL)
    side.fill(4, 7, 8, 2, ACTION).tint(0, 0, 1, S, 0.7).tint(15, 0, 1, S, 0.7)
    lid = panel("drum", PAINT["gray"], rivets=False).frame(2, 2, 12, 12, STEEL)
    out["barrel_side"], out["barrel_bottom"] = side, lid
    out["barrel_top"] = lid.copy().fill(9, 9, 3, 3, DEEP).fill(4, 4, 2, 2, STEEL_LIGHT)
    out["barrel_top_open"] = lid.copy().fill(3, 3, 10, 10, DEEP).frame(3, 3, 10, 10, STEEL_DARK)

    # Archive shelf with binders.
    shelf = Canvas(S, S, STEEL_DARK)
    dyes = ["blue", "light_gray", "gray", "yellow", "cyan", "light_gray", "red", "gray", "green", "light_gray"]
    for level, y in enumerate((1, 9)):
        shelf.fill(1, y, 14, 6, DEEP)
        for i in range(7):
            color = PAINT[dyes[(i * 3 + level * 4) % len(dyes)]]
            tall = 5 + (seed(f"binder{level}{i}") % 3 > 0)
            shelf.fill(1 + i * 2, y + 6 - tall, 2, tall, color).fill(2 + i * 2, y + 6 - tall, 1, tall, lift(color, -0.3))
            shelf.dot(1 + i * 2, y + 3, LAB_WHITE)
    out["bookshelf"] = shelf
    return out


# Textures whose cut-out edges must average instead of vanish at a distance, as in the base game.
MIPMAP_MEAN = ("glass",)


def textures():
    out = {}
    for group in (surfaces, metalwork, glazing, signage, machines):
        out.update(group())
    return {f"block/{name}": canvas for name, canvas in sorted(out.items())}


def metadata():
    out = {f"block/{name}": {"texture": {"mipmap_strategy": "mean"}} for name in MIPMAP_MEAN}
    # The game animates these two; an empty section makes our single frame stand still.
    for name in ("blast_furnace_front_on", "sea_lantern"):
        out.setdefault(f"block/{name}", {})["animation"] = {}
    return out
