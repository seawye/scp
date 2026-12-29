"""Menu widgets, toasts, tooltips and list icons. `textures()` maps `gui/...` to a canvas."""

from .canvas import Canvas, lift, mix
from .palette import (ACTION, DEEP, DIVIDER, ERROR, HEALTHY, MUTED, NAV, ON_ACTION, RAISED,
                      SECONDARY, SURFACE, TEXT)

W = "gui/sprites/widget/"


def control(w, h, fill, edge, accent=None):
    """Square control: flat fill, hairline edge, optional accent bar on the left."""
    c = Canvas(w, h, fill).frame(0, 0, w, h, edge)
    c.fill(1, 1, w - 2, 1, lift(fill, 0.07))
    if accent:
        c.fill(0, 0, 2, h, accent)
    return c


def glyph(size, rows, color, back=None, edge=None):
    c = Canvas(size, size) if back is None else control(size, size, back, edge)
    w, h = len(rows[0]), len(rows)
    return c.art(rows, {"#": color, "o": mix(color, back or DEEP, 0.5)}, (size - w) // 2, (size - h) // 2)


CHECK = ("........#", ".......##", "......##.", "#....##..", "##..##...", ".####....", "..##.....")
CROSS = ("##....##", ".##..##.", "..####..", "...##...", "..####..", ".##..##.", "##....##")
LOCK = ("..####..", ".#....#.", ".#....#.", "########", "########", "###..###", "###..###", "########", "########")
UNLOCK = ("..####..", ".#....#.", ".#......", "########", "########", "###..###", "###..###", "########", "########")
CHEVRON = ("##......", ".##.....", "..##....", "...##...", "....##..", "...##...", "..##....", ".##.....", "##......")
WARNING = ("....##....", "...####...", "...#..#...", "..##..##..", "..##..##..", ".###..###.",
           ".########.", "####..####", "##########")
STATES = {"": (SURFACE, DIVIDER, TEXT), "_highlighted": (RAISED, ACTION, ACTION), "_disabled": (NAV, SURFACE, MUTED)}


def widgets():
    out = {}
    for kind in ("button", "realms_button"):
        out[f"{kind}"] = control(200, 20, RAISED, DIVIDER)
        out[f"{kind}_highlighted"] = control(200, 20, DIVIDER, ACTION)
        out[f"{kind}_disabled"] = control(200, 20, NAV, SURFACE)
    out["text_field"] = control(200, 20, DEEP, DIVIDER)
    out["text_field_highlighted"] = control(200, 20, DEEP, ACTION)
    out["preedit"] = control(200, 20, DEEP, DIVIDER)
    out["slider"], out["slider_highlighted"] = control(200, 20, DEEP, DIVIDER), control(200, 20, DEEP, SECONDARY)
    for state, color in (("", SECONDARY), ("_highlighted", ACTION)):
        # Dark, because the game writes the light label across the handle.
        handle = control(8, 20, DIVIDER, color)
        out[f"slider_handle{state}"] = handle
    for state, edge in (("", MUTED), ("_highlighted", ACTION)):
        box = control(20, 20, DEEP, edge)
        out[f"checkbox{state}"] = box.copy()
        out[f"checkbox_selected{state}"] = box.fill(4, 4, 12, 12, ACTION).art(CHECK, {"#": ON_ACTION}, 5, 7)
    for state in ("", "_highlighted"):
        fill, edge, ink = STATES[state]
        out[f"cross_button{state}"] = glyph(14, CROSS, ink, fill, edge)
        right = Canvas(23, 13).art([r + "...." + r for r in CHEVRON], {"#": ink}, 2, 2)
        out[f"page_forward{state}"], out[f"page_backward{state}"] = right, right.flipped()
    for state, (fill, edge, ink) in STATES.items():
        out[f"locked_button{state}"] = glyph(20, LOCK, ink, fill, edge)
        out[f"unlocked_button{state}"] = glyph(20, UNLOCK, ink, fill, edge)
    out["scroller"] = control(6, 32, MUTED, SECONDARY)
    out["scroller_background"] = Canvas(6, 32, DEEP)
    out["slot_frame"] = control(80, 80, DEEP, DIVIDER)
    for selected in ("", "_selected"):
        for lit in ("", "_highlighted"):
            tab = Canvas(130, 24, SURFACE if selected else NAV)
            tab.fill(0, 0, 130, 2, ACTION if selected else MUTED if lit else DIVIDER)
            tab.fill(0, 2, 1, 22, DIVIDER).fill(129, 2, 1, 22, DIVIDER)
            out[f"tab{selected}{lit}"] = tab
    # Three 5x2 frames, animated by loading.png.mcmeta.
    loading = Canvas(5, 6)
    for frame in range(3):
        for i in range(3):
            loading.fill(i * 2, frame * 2, 1, 2, ACTION if i == frame else DIVIDER)
    out["loading"] = loading
    return {W + name: canvas for name, canvas in out.items()}


def surfaces():
    out = {}
    for prefix, alpha in (("", 226), ("inworld_", 190)):
        out[f"{prefix}menu_background"] = Canvas(16, 16, DEEP, alpha)
        out[f"{prefix}menu_list_background"] = Canvas(16, 16, NAV, alpha)
        out[f"{prefix}header_separator"] = Canvas(32, 2, DIVIDER).fill(0, 1, 32, 1, DEEP)
        out[f"{prefix}footer_separator"] = Canvas(32, 2, DIVIDER).fill(0, 0, 32, 1, DEEP)
    out["tab_header_background"] = Canvas(16, 16, NAV)
    out["sprites/popup/background"] = control(236, 34, SURFACE, MUTED)
    # Nine-sliced: only the outer 9-10 pixels keep their shape.
    out["sprites/tooltip/background"] = Canvas(100, 100).fill(8, 8, 84, 84, DEEP, 244)
    frame = Canvas(100, 100).frame(9, 9, 82, 82, DIVIDER)
    for x in (9, 89):
        frame.fill(x, 9, 2, 1, ACTION).fill(x, 90, 2, 1, ACTION)
    out["sprites/tooltip/frame"] = frame

    toast = control(160, 32, SURFACE, DIVIDER, ACTION)
    for name in ("advancement", "now_playing"):
        out[f"sprites/toast/{name}"] = toast
    # The game writes black text on these two, so they get the light plate.
    for name in ("recipe", "tutorial"):
        out[f"sprites/toast/{name}"] = control(160, 32, SECONDARY, DIVIDER, ACTION)
    system = control(160, 64, SURFACE, DIVIDER, ACTION)
    out["sprites/toast/system"] = system.art(WARNING, {"#": ACTION}, 4, 5)

    for state, (fill, edge, ink) in STATES.items():
        out[f"sprites/dialog/warning_button{state}"] = glyph(20, WARNING, ink, fill, edge)
    return {f"gui/{name}": canvas for name, canvas in out.items()}


PLAY = ("##.......", "####.....", "######...", "########.", "#########", "########.", "######...", "####.....", "##.......")
UP = ("....#....", "...###...", "..#####..", ".#######.", "#########")


def list_icons():
    """Overlay buttons on server, world and pack lists."""
    out = {}

    def big(rows, color, x, y, scale=2):
        art = Canvas(len(rows[0]), len(rows)).art(rows, {"#": color}).scaled(scale)
        c = Canvas(32, 32)
        shadow = Canvas(len(rows[0]), len(rows)).art(rows, {"#": DEEP}).scaled(scale)
        c.paste(shadow, x + 1, y + 1)
        return c.paste(art, x, y)

    down = UP[::-1]
    for state, ink in (("", TEXT), ("_highlighted", ACTION)):
        for group in ("server_list", "world_list"):
            out[f"{group}/join{state}"] = big(PLAY, ink, 8, 7)
        out[f"world_list/marked_join{state}"] = big(PLAY, ERROR if not state else ACTION, 8, 7)
        out[f"world_list/warning{state}"] = big(WARNING, ACTION if not state else TEXT, 6, 7)
        out[f"world_list/error{state}"] = big(CROSS, ERROR if not state else TEXT, 8, 9)
        out[f"transferable_list/select{state}"] = big(PLAY, ink, 8, 7)
        out[f"transferable_list/unselect{state}"] = big([r[::-1] for r in PLAY], ink, 6, 7)
        for group, x in (("server_list", 0), ("transferable_list", 17)):
            out[f"{group}/move_up{state}"] = big(UP, ink, x + 2, 5, 1)
            out[f"{group}/move_down{state}"] = big(down, ink, x + 2, 21, 1)

    def signal(filled, color, w=10):
        c = Canvas(w, 8)
        for i in range(5):
            c.fill(i * 2, 6 - i, 1, 2 + i, color if i < filled else DIVIDER)
        return c

    for i in range(1, 6):
        color = ERROR if i == 1 else ACTION if i < 4 else HEALTHY
        out[f"server_list/ping_{i}"] = out[f"icon/ping_{i}"] = signal(i, color)
        out[f"server_list/pinging_{i}"] = signal(0, DIVIDER).fill((i - 1) * 2, 7 - i, 1, 1 + i, SECONDARY)
    small = ("#...#", ".#.#.", "..#..", ".#.#.", "#...#")
    for name in ("server_list/unreachable", "server_list/incompatible", "icon/ping_unknown"):
        out[name] = signal(0, DIVIDER).art(small, {"#": ERROR}, 4, 0)
    out["icon/checkmark"] = Canvas(9, 8).art(CHECK, {"#": HEALTHY}, 0, 0)
    search = (".####...", "#....#..", "#....#..", "#....#..", "#....#..", ".####...", ".....##.", "......##")
    out["icon/search"] = Canvas(12, 12).art(search, {"#": SECONDARY}, 2, 2)
    info = ("..##..", "..##..", "......", ".###..", "..##..", "..##..", "..##..", ".####.")
    out["icon/info"] = glyph(20, info, SECONDARY, SURFACE, DIVIDER)
    return {f"gui/sprites/{name}": canvas for name, canvas in out.items()}


def textures():
    return {**widgets(), **surfaces(), **list_icons()}


# Metadata the game needs beside the sprites: nine-slice borders and animations.
def _nine(w, h, border, stretch=False):
    scaling = {"type": "nine_slice", "width": w, "height": h, "border": border}
    if stretch:
        scaling["stretch_inner"] = True
    return {"gui": {"scaling": scaling}}


def metadata():
    out = {}
    handle = {"left": 2, "top": 2, "right": 2, "bottom": 3}
    tab = {"left": 2, "top": 2, "right": 2, "bottom": 0}
    for name in ("button", "realms_button"):
        for state, border in (("", 3), ("_highlighted", 3), ("_disabled", 1)):
            out[f"{W}{name}{state}"] = _nine(200, 20, border)
    for name in ("text_field", "text_field_highlighted", "slider", "slider_highlighted", "preedit"):
        out[W + name] = _nine(200, 20, 1)
    for state in ("", "_highlighted"):
        out[f"{W}slider_handle{state}"] = _nine(8, 20, handle)
        out[f"{W}tab{state}"] = out[f"{W}tab_selected{state}"] = _nine(130, 24, tab)
    out[W + "scroller"] = out[W + "scroller_background"] = _nine(6, 32, 1)
    out[W + "loading"] = {"animation": {"width": 5, "height": 2, "frametime": 6}}
    s = "gui/sprites/"
    out[s + "popup/background"] = _nine(236, 34, 6)
    out[s + "tooltip/background"] = _nine(100, 100, 9)
    out[s + "tooltip/frame"] = _nine(100, 100, 10, stretch=True)
    out[s + "toast/now_playing"] = _nine(160, 32, 4)
    out[s + "toast/tutorial"] = _nine(160, 32, 3)
    out[s + "toast/system"] = _nine(160, 64, {"left": 17, "top": 30, "right": 4, "bottom": 4})
    return out
