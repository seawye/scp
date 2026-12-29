"""Inventory and machine screens.

The game prints screen titles in a fixed dark grey (404040), so every dark panel carries a light
engraved name plate behind its titles. Slot positions are the game's own screen coordinates.
"""

from .canvas import Canvas, lift, mix
from .gui import control
from .palette import (ACTION, DEEP, DIVIDER, ERROR, HEALTHY, MUTED, NAV, ON_ACTION, RAISED,
                      SECONDARY, SLOT, STEEL, SURFACE, TEXT)

FLAME = ("......##......", ".....###......", ".....####.....", "....#####.....", "....######....",
         "...########...", "..#########...", "..##########..", ".###########..", ".####..#####..",
         ".###....####..", ".###....###...", "..###...##....", "....#..##.....")
PLUS = ("....#####....", "....#####....", "....#####....", "....#####....", "#############", "#############",
        "#############", "#############", "#############", "....#####....", "....#####....", "....#####....",
        "....#####....")


def arrow(w, h, color):
    """Right-pointing process arrow filling w x h."""
    c = Canvas(w, h)
    mid, head = h // 2, h // 2
    c.fill(0, mid - 1, w - head, 3, color)
    for i in range(head):
        c.fill(w - head + i, mid - head + 1 + i, 1, max(1, 2 * (head - i) - 1), color)
    return c


class Screen:
    def __init__(self, w, h, sheet=(256, 256)):
        self.c = Canvas(*sheet)
        self.w = w
        self.c.fill(0, 0, w, h, SURFACE).frame(0, 0, w, h, DEEP)
        self.c.frame(1, 1, w - 2, h - 2, DIVIDER).fill(1, 1, w - 2, 1, MUTED)
        for x in (0, w - 1):  # clipped corners, as on the game's own panels
            self.c.clear(x, 0, 1, 1).clear(x, h - 1, 1, 1)

    def plate(self, x, y, w, h=12):
        self.c.fill(x, y, w, h, SECONDARY).fill(x, y + h - 1, w, 1, MUTED).fill(x, y, w, 1, lift(SECONDARY, 0.25))
        self.c.fill(x, y, 2, h, ACTION)
        return self

    def title(self, y=3):
        return self.plate(5, y, self.w - 10)

    def slot(self, x, y, size=16):
        """`x, y` is the item position; the frame sits one pixel outside."""
        self.c.fill(x - 1, y - 1, size + 2, size + 2, SLOT)
        self.c.bevel(x - 1, y - 1, size + 2, size + 2, DEEP, MUTED)
        return self

    def grid(self, x, y, columns, rows):
        for row in range(rows):
            for column in range(columns):
                self.slot(x + column * 18, y + row * 18)
        return self

    def player(self, x=8, y=84, label=True):
        if label:
            self.plate(x - 3, y - 13, 62)
        return self.grid(x, y, 9, 3).grid(x, y + 58, 9, 1)

    def well(self, x, y, w, h, color=DEEP):
        self.c.fill(x, y, w, h, color).bevel(x, y, w, h, lift(DEEP, -0.4), MUTED)
        return self

    def arrow(self, x, y, w=22, h=15):
        self.c.paste(arrow(w, h, STEEL), x, y)
        return self

    def plus(self, x, y):
        self.c.art(PLUS, {"#": STEEL}, x, y)
        return self


def standard(title=True):
    s = Screen(176, 166)
    return s.title().player() if title else s.player()


def screens():
    out = {}
    s = Screen(176, 166).player(label=False)
    for y in (8, 26, 44, 62):
        s.slot(8, y)
    s.well(26, 8, 49, 70).slot(77, 62).plate(95, 6, 75).grid(98, 18, 2, 2).arrow(135, 29, 16, 13).slot(154, 28)
    out["inventory"] = s

    out["crafting_table"] = standard().grid(30, 17, 3, 3).arrow(90, 35).slot(120, 31, 24)
    out["dispenser"] = standard().grid(62, 17, 3, 3)
    for name in ("furnace", "blast_furnace", "smoker"):
        s = standard().slot(56, 17).slot(56, 53).arrow(79, 34, 24, 16).slot(112, 31, 24)
        s.c.art(FLAME, {"#": SLOT}, 56, 36)
        out[name] = s

    s = Screen(176, 166).player()
    s.plate(5, 3, 166).well(59, 19, 110, 17).slot(27, 47).plus(53, 49).slot(76, 47).arrow(102, 48).slot(134, 47)
    s.c.fill(17, 20, 18, 5, STEEL).fill(22, 25, 8, 5, STEEL).fill(18, 30, 16, 4, STEEL).fill(17, 20, 18, 1, SECONDARY)
    out["anvil"] = s

    s = standard().slot(17, 17).slot(79, 17).slot(56, 51).slot(79, 58).slot(102, 51)
    s.c.fill(66, 41, 2, 9, STEEL).fill(66, 41, 42, 2, STEEL).fill(106, 41, 2, 9, STEEL).fill(86, 36, 2, 21, STEEL)
    s.c.fill(26, 34, 2, 13, STEEL).fill(26, 45, 34, 2, STEEL)
    s.well(59, 43, 20, 6)
    s.c.paste(arrow(28, 9, STEEL).turned(3), 97, 16)
    out["brewing_stand"] = s

    s = standard().slot(15, 47).slot(35, 47).well(59, 13, 110, 59)
    out["enchanting_table"] = s
    s = standard().slot(49, 19).slot(49, 40).arrow(95, 34).slot(129, 34)
    s.c.fill(30, 25, 9, 45, STEEL).fill(76, 25, 9, 45, STEEL).fill(39, 58, 37, 3, STEEL)
    out["grindstone"] = s
    out["smithing"] = standard(False).plate(5, 3, 166, 24).grid(8, 48, 3, 1).arrow(68, 48).slot(98, 48)
    out["cartography_table"] = standard().slot(15, 15).plus(16, 34).slot(15, 52).arrow(38, 34).well(66, 13, 68, 68).slot(141, 35, 24)
    s = standard().slot(20, 33).well(51, 14, 66, 56).well(118, 14, 14, 56).slot(139, 29, 24)
    out["stonecutter"] = s
    s = Screen(176, 166).plate(5, 3, 130).player().slot(13, 26).slot(33, 26).slot(23, 45).well(59, 12, 58, 58).well(118, 12, 14, 58)
    out["loom"] = s.well(140, 7, 22, 42).slot(139, 53, 24)
    s = standard().arrow(90, 35).slot(129, 31, 24)
    s.grid(26, 17, 3, 3)
    out["crafter"] = s
    for name in ("horse", "nautilus"):
        s = standard().well(25, 17, 54, 54)
        s.c.frame(79, 17, 90, 54, DIVIDER)
        out[name] = s

    # Chests draw the top (rows x 18 + 17 px) and the bottom (from y = 126) as separate pieces.
    out["generic_54"] = Screen(176, 222).title().grid(8, 18, 9, 6).player(y=140)
    out["shulker_box"] = Screen(176, 166).title().grid(8, 18, 9, 3).player()
    out["hopper"] = Screen(176, 133).title().grid(44, 20, 5, 1).player(y=51)

    s = Screen(276, 166, (512, 256)).plate(5, 3, 96).plate(104, 3, 167).player(108)
    s.well(4, 17, 90, 142).well(93, 17, 8, 142).slot(136, 37).slot(162, 37).arrow(186, 37).slot(216, 33, 24)
    out["villager"] = s

    s = Screen(230, 219).well(7, 4, 216, 96)
    s.c.fill(115, 5, 1, 94, DIVIDER)
    for i, y in enumerate((22, 47, 72)):  # tier bars: one, two and three levels of the pyramid
        for level in range(i + 1):
            s.c.fill(26 - 4 * level, y + 5 + level * 5, 6 + 8 * level, 4, ACTION if level == i else MUTED)
    s.c.fill(163, 27, 6, 4, ACTION).fill(159, 32, 14, 4, MUTED)
    s.slot(136, 110).grid(36, 137, 9, 3).grid(36, 195, 9, 1)
    out["beacon"] = s

    for name in ("tab_items", "tab_item_search", "tab_inventory"):
        s = Screen(195, 136)
        if name == "tab_inventory":
            for x in (54, 108):
                s.slot(x, 6).slot(x, 33)
            s.slot(35, 20).well(73, 6, 34, 45).grid(9, 54, 9, 3).slot(173, 112)
            s.c.fill(173, 112, 16, 16, mix(ERROR, DEEP, 0.55))
            for i in range(10):
                s.c.fill(176 + i, 115 + i, 1, 1, TEXT).fill(185 - i, 115 + i, 1, 1, TEXT)
        else:
            s.plate(5, 3, 185 if name == "tab_items" else 74).grid(9, 18, 9, 5).well(174, 17, 14, 112)
            if name == "tab_item_search":
                s.well(80, 4, 90, 12)
        out[f"creative_inventory/{name}"] = s.grid(9, 112, 9, 1)

    out = {f"gui/container/{name}": s.c for name, s in out.items()}

    c = Canvas(128, 128).paste(control(125, 21, SURFACE, DIVIDER, ACTION), 0, 0)
    c.fill(0, 21, 125, 54, DEEP, 205).fill(0, 74, 125, 1, DIVIDER)
    out["gui/container/gamemode_switcher"] = c

    s = Screen(148, 167)  # the game draws this one from (1, 1)
    c = Canvas(256, 256).paste(Canvas.of(s.c.a[:166, :147]), 1, 1)
    c.fill(8, 8, 133, 151, NAV).frame(8, 8, 133, 151, DEEP).fill(26, 14, 81, 14, DEEP).frame(25, 13, 83, 16, DIVIDER)
    c.frame(13, 17, 6, 6, SECONDARY).fill(18, 22, 2, 2, SECONDARY).fill(20, 24, 2, 2, SECONDARY)
    out["gui/recipe_book"] = c

    s = Screen(252, 140).title(4)
    s.c.frame(8, 17, 236, 115, DEEP).clear(9, 18, 234, 113)
    out["gui/advancements/window"] = s.c

    # Case file. The game prints page text in black, so the sheet stays light.
    c = Canvas(256, 256).fill(20, 1, 146, 180, RAISED).frame(20, 1, 146, 180, DEEP)
    c.fill(26, 6, 134, 170, "DDE1DF").fill(26, 6, 134, 1, "F0F2F0").fill(26, 175, 134, 1, MUTED)
    c.fill(26, 6, 3, 170, ACTION)
    for y in (24, 88, 152):
        c.fill(22, y, 3, 6, SECONDARY)
    c.fill(74, 2, 40, 6, SECONDARY).fill(74, 7, 40, 1, STEEL)
    out["gui/book"] = c
    return out


def sprites():
    out = {}
    slot = Canvas(18, 18, SLOT).bevel(0, 0, 18, 18, DEEP, MUTED)
    out["slot"] = slot
    out["slot_highlight_back"] = Canvas(24, 24).fill(4, 4, 16, 16, ACTION, 70)
    out["slot_highlight_front"] = Canvas(24, 24).frame(3, 3, 18, 18, ACTION)
    for name in ("slot_background", "slot_highlight_back", "slot_highlight_front"):
        out[f"bundle/{name}"] = out.get(name, Canvas(24, 24).fill(3, 3, 18, 18, SLOT).frame(3, 3, 18, 18, DEEP))
    out["bundle/bundle_progressbar_border"] = Canvas(12, 12).frame(0, 0, 12, 12, DIVIDER)
    out["bundle/bundle_progressbar_fill"] = Canvas(6, 6, ACTION)
    out["bundle/bundle_progressbar_full"] = Canvas(6, 6, ERROR)
    for name in ("furnace", "blast_furnace", "smoker"):
        out[f"{name}/burn_progress"] = arrow(24, 16, ACTION)
        out[f"{name}/lit_progress"] = Canvas(14, 14).art(FLAME, {"#": "E0A25A"})
    out["anvil/text_field"] = control(110, 16, DEEP, ACTION)
    out["anvil/text_field_disabled"] = control(110, 16, NAV, DIVIDER)

    def error(w, h):
        c = Canvas(w, h)
        for i in range(13):
            c.fill(w // 2 - 7 + i, h // 2 - 6 + i, 2, 1, ERROR).fill(w // 2 + 5 - i, h // 2 - 6 + i, 2, 1, ERROR)
        return c

    for name in ("anvil", "cartography_table", "grindstone", "smithing"):
        out[f"{name}/error"] = error(28, 21)
    out["loom/error"], out["villager/out_of_stock"] = error(26, 26), error(28, 21)

    states = {"": (RAISED, DIVIDER), "_highlighted": (DIVIDER, ACTION), "_selected": (ACTION, TEXT), "_disabled": (NAV, SURFACE)}
    for state, (fill, edge) in states.items():
        out[f"beacon/button{state}"] = control(22, 22, fill, edge)
        if state != "_disabled":
            out[f"stonecutter/recipe{state}"] = control(16, 18, fill, edge)
            out[f"loom/pattern{state}"] = control(14, 14, fill, edge)
    check = ("..........#", ".........##", "........##.", "#......##..", "##....##...", ".##..##....", "..####.....", "...##......")
    out["beacon/confirm"] = Canvas(18, 18).art(check, {"#": HEALTHY}, 4, 5)
    out["beacon/cancel"] = error(18, 18)

    for group in ("creative_inventory", "stonecutter", "loom"):
        out[f"{group}/scroller"] = control(12, 15, SECONDARY, MUTED).fill(3, 5, 6, 1, DIVIDER).fill(3, 7, 6, 1, DIVIDER).fill(3, 9, 6, 1, DIVIDER)
        out[f"{group}/scroller_disabled"] = control(12, 15, RAISED, DIVIDER)
    out["villager/scroller"], out["villager/scroller_disabled"] = control(6, 27, SECONDARY, MUTED), control(6, 27, RAISED, DIVIDER)
    for i in range(1, 8):
        for selected in ("selected", "unselected"):
            on = selected == "selected"
            top = Canvas(26, 32).fill(0, 0 if on else 2, 26, 32, SURFACE if on else NAV)
            top.fill(0, 0 if on else 2, 26, 2, ACTION if on else DIVIDER)
            top.fill(0, 2, 1, 30, DIVIDER).fill(25, 2, 1, 30, DIVIDER)
            out[f"creative_inventory/tab_top_{selected}_{i}"] = top
            out[f"creative_inventory/tab_bottom_{selected}_{i}"] = Canvas.of(top.a[::-1])

    out["brewing_stand/brew_progress"] = arrow(28, 9, ACTION).turned(3)
    bubbles = Canvas(12, 29)
    for x, y, r in ((4, 25, 3), (1, 20, 2), (7, 16, 3), (3, 11, 2), (8, 7, 2), (4, 2, 2)):
        bubbles.fill(x, y, r, r, "9ED3D6").dot(x, y, TEXT)
    out["brewing_stand/bubbles"] = bubbles
    out["brewing_stand/fuel_length"] = Canvas(18, 4, ACTION).fill(0, 0, 18, 1, lift(ACTION, 0.3))
    for state, fill, edge in (("", RAISED, DIVIDER), ("_highlighted", DIVIDER, ACTION), ("_disabled", NAV, SURFACE)):
        out[f"enchanting_table/enchantment_slot{state}"] = control(108, 19, fill, edge).fill(18, 1, 1, 17, edge)
    for level in range(1, 4):
        for state, color in (("", ACTION), ("_disabled", DIVIDER)):
            gauge = Canvas(16, 16)
            for bar in range(3):
                gauge.fill(3 + bar * 4, 10 - bar * 3, 3, 4 + bar * 3, color if bar < level else SURFACE)
            out[f"enchanting_table/level_{level}{state}"] = gauge
    out["horse/chest_slots"] = Canvas(90, 54)
    for x in range(5):
        for y in range(3):
            out["horse/chest_slots"].paste(slot, x * 18, y * 18)
    for name, color in (("background", DEEP), ("current", ACTION), ("result", HEALTHY)):
        out[f"villager/experience_bar_{name}"] = Canvas(102, 5, color)
    out["villager/trade_arrow"] = arrow(10, 9, SECONDARY)
    out["villager/trade_arrow_out_of_stock"] = arrow(10, 9, ERROR)
    out["villager/discount_strikethrough"] = Canvas(9, 2, ERROR)
    for name in ("effect_background", "effect_background_ambient"):
        edge = DIVIDER if name.endswith("background") else HEALTHY
        out[f"inventory/{name}"] = control(32, 32, SURFACE, edge)
    out["crafter/disabled_slot"] = Canvas(18, 18, NAV).frame(0, 0, 18, 18, DIVIDER).fill(4, 8, 10, 2, MUTED)

    # Empty equipment slots.
    helmet = ("..######..", ".########.", "##########", "##########", "##......##", "##......##", "##......##")
    chest = ("##......##", "###....###", "##########", "##########", ".########.", "..######..", "..######..", "..######..", "..######..")
    legs = ("########", "########", "########", "###..###", "###..###", "###..###", "###..###", "###..###", "###..###")
    boots = ("##....##", "##....##", "##....##", "###..###", "###..###")
    shield = ("#########", "####.####", "####.####", "#.......#", "####.####", "####.####", ".###.###.", "..#####..", "...###...")
    for name, rows in (("helmet", helmet), ("chestplate", chest), ("leggings", legs), ("boots", boots), ("shield", shield)):
        out[f"slot/{name}"] = Canvas(16, 16).art(rows, {"#": DIVIDER}, (16 - len(rows[0])) // 2, (16 - len(rows)) // 2)
    return {f"gui/sprites/container/{name}": canvas for name, canvas in out.items()}


def recipe_book():
    out = {}
    marks = {"_highlighted": (DIVIDER, ACTION), "": (RAISED, DIVIDER)}
    for state, (fill, edge) in marks.items():
        button = control(20, 18, fill, edge).fill(5, 4, 10, 10, SECONDARY).fill(5, 4, 2, 10, ACTION)
        out[f"button{state}"] = button.fill(8, 7, 5, 1, SURFACE).fill(8, 9, 5, 1, SURFACE).fill(8, 11, 3, 1, SURFACE)
        for kind in ("", "furnace_"):
            for on in ("enabled", "disabled"):
                toggle = control(26, 16, HEALTHY if on == "enabled" else DEEP, edge)
                out[f"{kind}filter_{on}{state}"] = toggle.fill(14 if on == "enabled" else 3, 3, 9, 10, ON_ACTION if on == "enabled" else MUTED)
        for kind in ("crafting", "furnace"):
            out[f"{kind}_overlay{state}"] = control(24, 24, fill, edge)
            out[f"{kind}_overlay_disabled{state}"] = control(24, 24, NAV, ERROR if state else SURFACE)
        chevron = Canvas(12, 17)
        for i in range(8):
            chevron.fill(1 + i, 1 + i, 3, 1, ACTION if state else TEXT).fill(1 + i, 15 - i, 3, 1, ACTION if state else TEXT)
        out[f"page_forward{state}"], out[f"page_backward{state}"] = chevron, chevron.flipped()
    out["overlay_recipe"] = control(32, 32, SURFACE, MUTED)
    for many in ("", "many_"):
        for kind, fill, edge in (("craftable", RAISED, HEALTHY), ("uncraftable", NAV, DIVIDER)):
            slot = control(25, 25, fill, edge)
            out[f"slot_{many}{kind}"] = slot.fill(19, 21, 4, 2, edge) if many else slot
    out["slot_highlight_back"], out["slot_highlight_front"] = Canvas(25, 25).fill(1, 1, 23, 23, ACTION, 60), Canvas(25, 25).frame(0, 0, 25, 25, ACTION)
    for name, width, fill, line in (("tab", 30, NAV, DIVIDER), ("tab_selected", 35, SURFACE, ACTION)):
        out[name] = Canvas(35, 27).fill(0, 0, width, 26, fill).frame(0, 0, width, 26, DIVIDER).fill(0, 0, 2, 26, line)
    return {f"gui/sprites/recipe_book/{name}": canvas for name, canvas in out.items()}


def advancements():
    out = {}
    for state, fill, edge in (("obtained", ACTION, TEXT), ("unobtained", RAISED, MUTED)):
        out[f"box_{state}"] = control(200, 26, mix(fill, SURFACE, 0.6) if state == "obtained" else NAV, edge if state != "obtained" else ACTION)
        out[f"task_frame_{state}"] = Canvas(26, 26).fill(1, 1, 24, 24, fill).frame(1, 1, 24, 24, edge).fill(3, 3, 20, 20, SLOT)
        goal = Canvas(26, 26)
        for y in range(26):  # octagon
            cut = max(0, 7 - y, y - 18)
            goal.fill(cut, y, 26 - 2 * cut, 1, fill)
        out[f"goal_frame_{state}"] = goal.fill(4, 4, 18, 18, SLOT)
        star = Canvas(26, 26).fill(3, 3, 20, 20, fill).fill(10, 0, 6, 26, fill).fill(0, 10, 26, 6, fill)
        out[f"challenge_frame_{state}"] = star.fill(4, 4, 18, 18, SLOT)
    out["title_box"] = control(200, 26, SURFACE, DIVIDER)
    for spot in ("left", "middle", "right"):
        for state in ("", "_selected"):
            tab = Canvas(28, 32, SURFACE if state else NAV).frame(0, 0, 28, 32, DIVIDER).fill(0, 0, 28, 2, ACTION if state else DIVIDER)
            out[f"tab_above_{spot}{state}"], out[f"tab_below_{spot}{state}"] = tab, Canvas.of(tab.a[::-1])
    for spot in ("top", "middle", "bottom"):
        for state in ("", "_selected"):
            tab = Canvas(32, 28, SURFACE if state else NAV).frame(0, 0, 32, 28, DIVIDER).fill(0, 0, 2, 28, ACTION if state else DIVIDER)
            out[f"tab_left_{spot}{state}"], out[f"tab_right_{spot}{state}"] = tab, tab.flipped()
    return {f"gui/sprites/advancements/{name}": canvas for name, canvas in out.items()}


def textures():
    return {**screens(), **sprites(), **recipe_book(), **advancements()}


def metadata():
    def nine(size, border, h=None):
        return {"gui": {"scaling": {"type": "nine_slice", "width": size, "height": h or size, "border": border}}}

    out = {"gui/sprites/recipe_book/overlay_recipe": nine(32, 4)}
    p = "gui/sprites/container/"
    for name in ("slot_highlight_back", "slot_highlight_front", "bundle/slot_background",
                 "bundle/slot_highlight_back", "bundle/slot_highlight_front"):
        out[p + name] = nine(24, 4)
    out[p + "bundle/bundle_progressbar_border"] = nine(12, 2)
    out[p + "bundle/bundle_progressbar_fill"] = out[p + "bundle/bundle_progressbar_full"] = nine(6, 2)
    out[p + "inventory/effect_background"] = out[p + "inventory/effect_background_ambient"] = nine(32, 4)
    for name in ("box_obtained", "box_unobtained", "title_box"):
        out[f"gui/sprites/advancements/{name}"] = nine(200, 10, 26)
    return out
