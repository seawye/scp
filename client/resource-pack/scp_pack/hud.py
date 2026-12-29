"""In-game HUD: hotbar, vitals, bars, crosshair, boss bars and the locator."""

from .canvas import Canvas, lift
from .palette import ACTION, DEEP, DIVIDER, ERROR, HEALTHY, MUTED, NAV, SECONDARY, SURFACE, TEXT

# Vitals are drawn on a 9x9 grid: '#' outline, 'x' body, 'o' light.
HEART = (".##...##.", "#xx#.#xx#", "#xoxxxxx#", "#xxxxxxx#", "#xxxxxxx#", ".#xxxxx#.", "..#xxx#..", "...#x#...", "....#....")
CANISTER = ("...###...", "..#xxx#..", ".#######.", ".#xoxxx#.", ".#xoxxx#.", ".#xoxxx#.", ".#xxxxx#.", ".#xxxxx#.", "..#####..")
VEST = ("##.....##", "#x#...#x#", "#xx###xx#", "#xoxxxxx#", "#xoxxxxx#", ".#xxxxx#.", ".#xxxxx#.", ".#xxxxx#.", "..#####..")
AIR = ("...###...", ".##xxx##.", ".#xoxxx#.", "#xoxxxxx#", "#xxxxxxx#", "#xxxxxxx#", ".#xxxxx#.", ".##xxx##.", "...###...")


def icon(rows, body, edge=DEEP, half=False, inside=True, hard=False):
    colors = {"#": edge, "x": body, "o": lift(body, 0.45)}
    c = Canvas(9, 9)
    if inside:  # body only: the game draws the empty container underneath
        rows = [r.replace("#", ".") for r in rows]
    c.art(rows, colors)
    if hard:  # hardcore vitals carry a notch
        c.fill(4, 3, 1, 3, lift(body, -0.5)).fill(3, 4, 3, 1, lift(body, -0.5))
    if half:
        c.clear(5, 0, 4, 9)
    return c


def vitals():
    out = {}
    kinds = {"": "CF6F66", "poisoned_": "8FA85C", "withered_": "4A4F57", "absorbing_": ACTION, "frozen_": "8FC3D6"}
    for kind, color in kinds.items():
        for hard in ("", "hardcore_"):
            for part in ("full", "half"):
                for blink in ("", "_blinking"):
                    tone = lift(color, 0.45) if blink else color
                    out[f"heart/{kind}{hard}{part}{blink}"] = icon(HEART, tone, half=part == "half", hard=bool(hard))
    for name in ("container", "container_hardcore"):
        out[f"heart/{name}"] = icon(HEART, SURFACE, inside=False)
        out[f"heart/{name}_blinking"] = icon(HEART, SURFACE, TEXT, inside=False)
    out["heart/vehicle_container"] = icon(HEART, SURFACE, inside=False)
    out["heart/vehicle_full"] = icon(HEART, "B98A5E")
    out["heart/vehicle_half"] = icon(HEART, "B98A5E", half=True)
    for hunger, color in (("", "C9A877"), ("_hunger", "8FA85C")):
        out[f"food_empty{hunger}"] = icon(CANISTER, SURFACE, inside=False)
        out[f"food_full{hunger}"] = icon(CANISTER, color)
        # Food fills from the right, so its half icon is the right half.
        out[f"food_half{hunger}"] = icon(CANISTER, color).clear(0, 0, 4, 9)
    out["armor_empty"] = icon(VEST, SURFACE, inside=False)
    out["armor_full"] = icon(VEST, SECONDARY, inside=False)
    half = icon(VEST, SURFACE, inside=False)
    out["armor_half"] = half.paste(icon(VEST, SECONDARY, half=True), 0, 0)
    out["air"] = icon(AIR, "9CCBD8", "3D5F6B", inside=False)
    out["air_bursting"] = Canvas(9, 9).art(("#...#...#", ".#.....#.", ".........", ".........", "#.......#",
                                            ".........", ".........", ".#.....#.", "#...#...#"), {"#": "9CCBD8"})
    out["air_empty"] = icon(AIR, SURFACE, DIVIDER, inside=False)
    return out


def bar(color=None, w=182):
    if color is None:
        return Canvas(w, 5, DEEP, 215).frame(0, 0, w, 5, DIVIDER)
    c = Canvas(w, 5).fill(1, 1, w - 2, 3, color)
    return c.fill(1, 1, w - 2, 1, lift(color, 0.25)).clear(0, 0, 1, 5)


def bars():
    out = {"hotbar": Canvas(182, 22, DEEP, 205).frame(0, 0, 182, 22, DIVIDER)}
    for i in range(9):
        out["hotbar"].frame(2 + i * 20, 2, 18, 18, DIVIDER, 230)
    out["hotbar_selection"] = Canvas(24, 23).frame(0, 0, 24, 23, DEEP).frame(1, 1, 22, 21, ACTION).frame(2, 2, 20, 19, ACTION)
    offhand = Canvas(29, 24).fill(0, 1, 22, 22, DEEP, 205).frame(0, 1, 22, 22, DIVIDER)
    out["hotbar_offhand_left"], out["hotbar_offhand_right"] = offhand, offhand.flipped()
    dial = Canvas(18, 18).fill(3, 2, 12, 14, DEEP, 215).frame(3, 2, 12, 14, DIVIDER)
    out["hotbar_attack_indicator_background"] = dial
    out["hotbar_attack_indicator_progress"] = Canvas(18, 18).fill(4, 3, 10, 12, ACTION)
    out["experience_bar_background"], out["experience_bar_progress"] = bar(), bar(HEALTHY)
    out["jump_bar_background"], out["jump_bar_progress"], out["jump_bar_cooldown"] = bar(), bar(ACTION), bar(MUTED)
    # Inverted against the world by the game, so it is plain white.
    out["crosshair"] = Canvas(15, 15).fill(7, 3, 1, 3, "FFFFFF").fill(7, 9, 1, 3, "FFFFFF").fill(3, 7, 3, 1, "FFFFFF").fill(9, 7, 3, 1, "FFFFFF").dot(7, 7, "FFFFFF")
    out["crosshair_attack_indicator_background"] = Canvas(16, 4).fill(0, 1, 16, 2, "808080")
    out["crosshair_attack_indicator_progress"] = Canvas(16, 4).fill(0, 1, 16, 2, "FFFFFF")
    out["crosshair_attack_indicator_full"] = Canvas(16, 16).frame(4, 4, 8, 8, "FFFFFF").clear(7, 4, 2, 8).clear(4, 7, 8, 2)
    for name in ("effect_background", "effect_background_ambient"):
        out[name] = Canvas(24, 24, DEEP, 215).frame(0, 0, 24, 24, DIVIDER if name.endswith("background") else HEALTHY)
    out["locator_bar_background"] = Canvas(12, 5, DEEP, 215).frame(0, 0, 12, 5, DIVIDER)
    for i, size in enumerate((7, 5, 3, 1)):
        at = (9 - size) // 2
        # The game tints these per player, so they stay white.
        out[f"locator_bar_dot/default_{i}"] = Canvas(9, 9).fill(at, at, size, size, "FFFFFF").frame(at, at, size, size, "B0B0B0" if size > 1 else "FFFFFF")
    return out


def boss_bars():
    colors = {"blue": "6F9CC0", "green": HEALTHY, "pink": "C98FA8", "purple": "9A86BE", "red": ERROR, "white": TEXT, "yellow": ACTION}
    out = {}
    for name, color in colors.items():
        out[f"{name}_background"], out[f"{name}_progress"] = bar(), bar(color)
    for parts in (6, 10, 12, 20):
        marks = Canvas(182, 5)
        for i in range(1, parts):
            marks.fill(round(i * 182 / parts), 1, 1, 3, NAV)
        out[f"notched_{parts}_background"] = out[f"notched_{parts}_progress"] = marks
    return out


def textures():
    out = {f"gui/sprites/hud/{name}": c for name, c in {**vitals(), **bars()}.items()}
    out.update({f"gui/sprites/boss_bar/{name}": c for name, c in boss_bars().items()})
    return out


def metadata():
    border = {"left": 5, "right": 5, "top": 1, "bottom": 1}
    return {"gui/sprites/hud/locator_bar_background":
            {"gui": {"scaling": {"type": "nine_slice", "width": 12, "height": 5, "border": border}}}}
