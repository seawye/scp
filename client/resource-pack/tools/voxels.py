"""Small voxel ray caster that shows the pack's own block textures. Used for the panorama and previews."""

import numpy as np

from scp_pack import blocks

# block -> (top, side, bottom) texture; blocks missing here use one texture on every face.
FACES = {
    "furnace": ("furnace_top", "furnace_front_on", "furnace_top"),
    "observer": ("observer_top", "observer_front", "observer_top"),
    "barrel": ("barrel_top", "barrel_side", "barrel_bottom"),
    "bookshelf": ("smooth_stone", "bookshelf", "smooth_stone"),
    "lodestone": ("lodestone_top", "lodestone_side", "lodestone_top"),
    "ochre_froglight": ("ochre_froglight_side",) * 3,
    "pearlescent_froglight": ("pearlescent_froglight_side",) * 3,
    "verdant_froglight": ("verdant_froglight_side",) * 3,
    "polished_basalt": ("polished_basalt_top", "polished_basalt_side", "polished_basalt_top"),
    "reinforced_deepslate": ("reinforced_deepslate_top", "reinforced_deepslate_side", "reinforced_deepslate_top"),
    "chiseled_quartz_block": ("chiseled_quartz_block_top", "chiseled_quartz_block", "chiseled_quartz_block_top"),
    "quartz_block": ("quartz_block_top", "quartz_block_side", "quartz_block_bottom"),
    "copper_bulb": ("copper_bulb_lit",) * 3,
    "door_top": ("iron_door_top",) * 3, "door_bottom": ("iron_door_bottom",) * 3,
}
LAMPS = {"sea_lantern": (15, "F4F8F2"), "pearlescent_froglight": (13, "E6F1F6"), "ochre_froglight": (12, "E9C581"),
         "redstone_lamp_on": (7, "E8897E"), "copper_bulb": (9, "E9C581"), "verdant_froglight": (8, "9CD0BA"),
         "glowstone": (11, "E9C581"), "lodestone": (4, "9ED3D6")}


class World:
    def __init__(self, x, y, z):
        self.grid = np.zeros((x, y, z), dtype=np.int32)
        self.names = [None]

    def fill(self, name, x0, y0, z0, x1, y1, z1):
        """Inclusive box; `None` carves air."""
        if name not in self.names:
            self.names.append(name)
        self.grid[x0:x1 + 1, y0:y1 + 1, z0:z1 + 1] = self.names.index(name)
        return self

    def bake(self):
        """Textures as one array, plus a light volume with soft falloff and occlusion."""
        sheet = blocks.textures()
        used = [("air",) * 3] + [FACES.get(n, (n,) * 3) for n in self.names[1:]]
        self.textures = np.zeros((len(used), 3, 16, 16, 4))
        for i, faces in enumerate(used[1:], 1):
            for f, name in enumerate(faces):
                self.textures[i, f] = sheet[f"block/{name}"].a / 255
        self.glow = np.array([n in LAMPS for n in self.names])
        clear = [n is None or "glass" in n or "grate" in n or "bars" in n for n in self.names]
        self.open = np.array(clear)[self.grid]
        centers = np.stack(np.meshgrid(*[np.arange(s) + 0.5 for s in self.grid.shape], indexing="ij"), -1)
        air = np.argwhere(self.open)
        points = centers[self.open]
        total = np.zeros((len(points), 3))
        for i, name in enumerate(self.names):
            if name not in LAMPS:
                continue
            power, color = LAMPS[name]
            tint = np.array([int(color[k:k + 2], 16) / 255 for k in (0, 2, 4)])
            for lamp in np.argwhere(self.grid == i) + 0.5:
                delta = lamp - points
                distance = np.linalg.norm(delta, axis=1)
                near = np.flatnonzero(distance < power * 1.7)
                seen = np.ones(len(near), bool)
                for t in np.linspace(0.06, 0.94, 22):
                    at = points[near] + delta[near] * t
                    cell = at.astype(int)
                    own = (cell == lamp.astype(int)).all(1)
                    seen &= self.open[tuple(cell.T)] | own
                d = distance[near][seen]
                total[near[seen]] += (tint * power * 0.075)[None] * (1 / (1 + 0.16 * d + 0.045 * d * d))[:, None]
        self.light = np.zeros(self.grid.shape + (3,))
        self.light[tuple(air.T)] = total + 0.035
        return self

    def _lit(self, points):
        """Trilinear light at surface points; closed cells add darkness, which reads as occlusion."""
        base = np.floor(points - 0.5).astype(int)
        frac = points - 0.5 - base
        out = np.zeros((len(points), 3))
        for corner in np.ndindex(2, 2, 2):
            cell = np.clip(base + corner, 0, np.array(self.grid.shape) - 1)
            weight = np.prod(np.where(np.array(corner), frac, 1 - frac), axis=1)
            out += self.light[tuple(cell.T)] * weight[:, None]
        return out

    def cast(self, origin, rays, steps=130):
        """Colour (0-1, linear-ish) seen along each ray from `origin`."""
        rays = rays / np.linalg.norm(rays, axis=1, keepdims=True)
        rays = np.where(np.abs(rays) < 1e-9, 1e-9, rays)
        color, through = np.zeros((len(rays), 3)), np.ones(len(rays))
        live = np.arange(len(rays))
        cell = np.tile(np.floor(origin).astype(int), (len(rays), 1))
        step = np.sign(rays).astype(int)
        delta = np.abs(1 / rays)
        side = np.where(rays > 0, cell + 1 - origin, origin - cell) * delta
        for _ in range(steps):
            axis = np.argmin(side[live], axis=1)
            t = side[live, axis]
            cell[live, axis] += step[live, axis]
            side[live, axis] += delta[live, axis]
            inside = ((cell[live] >= 0) & (cell[live] < self.grid.shape)).all(1)
            live, axis, t = live[inside], axis[inside], t[inside]
            if not len(live):
                break
            block = self.grid[tuple(cell[live].T)]
            hit = np.flatnonzero(block)
            if len(hit):
                ids, ax = live[hit], axis[hit]
                point = origin + rays[ids] * t[hit, None]
                local = np.clip(point - cell[ids], 0, 0.9999)
                u = np.where(ax == 0, local[:, 2], local[:, 0])
                v = np.where(ax == 1, local[:, 2], 1 - local[:, 1])
                face = np.where(ax == 1, np.where(step[ids, 1] < 0, 0, 2), 1)
                texel = self.textures[block[hit], face, np.clip((v * 16).astype(int), 0, 15), np.clip((u * 16).astype(int), 0, 15)]
                normal = np.zeros((len(ids), 3))
                normal[np.arange(len(ids)), ax] = -step[ids, ax]
                shade = np.where(ax == 1, 1.0, np.where(ax == 0, 0.8, 0.9))
                light = np.minimum(self._lit(point + normal * 0.5) * shade[:, None], 1.35)
                light = np.where(self.glow[block[hit]][:, None], 1.12, light)
                alpha = texel[:, 3] * through[ids]
                haze = np.exp(-t[hit] / 75)[:, None]
                lit = texel[:, :3] ** 1.6 * light * haze + (1 - haze) * np.array([0.012, 0.018, 0.021])
                color[ids] += lit * alpha[:, None]
                through[ids] -= alpha
                live = live[through[live] > 0.02]
        return color


def finish(color):
    """Filmic-ish tone curve back to display values."""
    mapped = np.clip(color * 1.25, 0, None)
    mapped = mapped * (1 + mapped / 4) / (1 + mapped * 0.8)
    return np.clip(mapped, 0, 1) ** (1 / 1.75)
