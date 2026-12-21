#!/usr/bin/env python3
"""Bank robbery maps: let bots through the botclip that keeps them from the money and the escapes.

Many of 1.1's maps keep bots out of places with common/botclip (and common/donotenter): roofs, ledges,
whole parts of the map. Some of those hold the money or an escape, or the way between them
(br_coyotebluff: the cave room with a bag, the channel to the escape; br_comanchecanyon: the bridge
with a bag and its ramps). Botclip stops bots' movement as well as their routes (g_active.cpp), so
the map itself has to change: such a world brush gets a shader of its own without contents. It stops
no player and is not drawn, so for players the map stays the same.

Which brushes (open_br_botclips): botclip that holds an item_money or the middle of a trigger_escape,
botclip that a player's box on the bots' way between the money and the escapes touches, botclip at a
point of the map's BOT_OPEN (map.py), donotenter within 48 units of an item_money. The way
(route_points) comes from a bot file built without any of these brushes (open_all): the quickest
route from the escapes to each bag and back, over the travel types bots use, around areas they
don't enter (a trigger_hurt's), and through botclip only where there is no other way (each step in
it costs 20 s more).

tools/maps/build.py does this in the aas stage of a br_ map. By hand:
  tools/maps/br_aas.py map.bsp [noclip.aas]     prints what it would take out
"""
import heapq
import math
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sgbsp import Bsp  # noqa: E402

CONTENTS_DONOTENTER, CONTENTS_BOTCLIP = 0x200000, 0x400000
AREACONTENTS_LAVA, AREACONTENTS_SLIME, AREACONTENTS_DONOTENTER = 2, 4, 256
AREA_DISABLED = 8
# travel types bots don't use by default (TFL_DEFAULT): rocket and bfg jump, grapple, double, ramp
# and strafe jump
NO_TRAVEL = {12, 13, 14, 15, 16, 17}
PLAYER = ((-15, -15, -24), (15, 15, 32))
# the room a player needs to move on: pmove steps up to 22 units (STEPSIZE, bg_local.h), and only
# where the box fits that much higher, and SG's box is 28 high above the origin (MAXS_Z). With only
# PLAYER, br_coyotebluff kept a botclip 45 units above the way out: bots stood at a rail 4 units
# high that the botclip under it (taken out) had covered, unable to step up.
MOVER = ((-15, -15, -24), (15, 15, 28 + 22))


class BspInfo:
    def __init__(self, data):
        self.bsp = Bsp(data)
        d = self.bsp.data
        lump = lambda i: struct.unpack_from("<ii", d, 8 + 8 * i)
        self.lump = lump
        self.planes = [struct.unpack_from("<4f", d, lump(2)[0] + 16 * k) for k in range(lump(2)[1] // 16)]
        self.models = [struct.unpack_from("<6f4i", d, lump(7)[0] + 40 * k) for k in range(lump(7)[1] // 40)]
        self.brushes = [struct.unpack_from("<3i", d, lump(8)[0] + 12 * k) for k in range(lump(8)[1] // 12)]
        self.sides = [struct.unpack_from("<2i", d, lump(9)[0] + 8 * k) for k in range(lump(9)[1] // 8)]
        self.shaders = self.bsp.shaders()
        ents = [dict(re.findall(r'"([^"]+)"\s+"([^"]*)"', e))
                for e in re.findall(r"\{([^}]*)\}", self.bsp.entities())]
        self.money = [tuple(map(float, e["origin"].split())) for e in ents
                      if e.get("classname") == "item_money" and "origin" in e]
        self.escapes = [self.models[int(e["model"][1:])][:6] for e in ents
                        if e.get("classname") == "trigger_escape" and e.get("model", "").startswith("*")]

    def world_brushes(self, contents):
        m = self.models[0]
        return [b for b in range(m[8], m[8] + m[9]) if self.shaders[self.brushes[b][2]][2] & contents]

    def brush_planes(self, b):
        fs, ns, _ = self.brushes[b]
        return [self.planes[self.sides[k][0]] for k in range(fs, fs + ns)]

    def bounds(self, b):
        lo, hi = [-1e9] * 3, [1e9] * 3
        for p in self.brush_planes(b):
            for a in range(3):
                if abs(p[a]) == 1 and all(p[j] == 0 for j in range(3) if j != a):
                    if p[a] > 0:
                        hi[a] = min(hi[a], p[3])
                    else:
                        lo[a] = max(lo[a], -p[3])
        return lo, hi

    def without(self, brushes):
        """the BSP with these brushes given a shader without contents (added at the end of the file)"""
        if not brushes:
            return bytes(self.bsp.data)
        d = bytearray(self.bsp.data)
        so, sn = self.lump(1)
        new = d[so:so + sn] + struct.pack("<64sii", b"textures/common/bot_opened", 0, 0)
        struct.pack_into("<ii", d, 8 + 8 * 1, len(d), len(new))
        d += new
        for b in brushes:
            struct.pack_into("<i", d, self.lump(8)[0] + 12 * b + 8, sn // 72)
        return bytes(d)


def box_touches(planes, p, box=PLAYER, shrink=1.0):
    """whether a box (a little smaller, so that touching a face doesn't count) at p overlaps a brush"""
    mins = [v + shrink for v in box[0]]
    maxs = [v - shrink for v in box[1]]
    for n in planes:
        if n[0] * p[0] + n[1] * p[1] + n[2] * p[2] + sum(n[a] * (mins[a] if n[a] > 0 else maxs[a])
                                                         for a in range(3)) > n[3]:
            return False
    return True


def open_all(bsp_data):
    """the BSP without any world botclip or donotenter brush, for the bot file route_points reads"""
    info = BspInfo(bsp_data)
    return info.without(info.world_brushes(CONTENTS_BOTCLIP | CONTENTS_DONOTENTER))


class Aas:
    def __init__(self, data):
        hdr = bytearray(data[:12 + 14 * 8])
        if struct.unpack_from("<i", hdr, 4)[0] == 5:        # version 5 headers are xor'ed
            for i in range(8, len(hdr)):
                hdr[i] ^= (i - 8) * 119 & 0xff
        lumps = [struct.unpack_from("<ii", hdr, 12 + 8 * i) for i in range(14)]

        def rows(i, fmt):
            o, n = lumps[i]
            sz = struct.calcsize(fmt)
            return [struct.unpack_from(fmt, data, o + sz * k) for k in range(n // sz)]
        self.planes = rows(2, "<4fi")
        self.areas = rows(7, "<3i9f")
        self.settings = rows(8, "<7i")
        self.reach = rows(9, "<3i6fiH2x")
        self.nodes = rows(10, "<3i")

    def point_area(self, p):
        n = 1
        while n > 0:
            plane, front, back = self.nodes[n]
            pl = self.planes[plane]
            n = front if pl[0] * p[0] + pl[1] * p[1] + pl[2] * p[2] - pl[3] > 0 else back
        return -n

    def usable(self, a):
        s = self.settings[a]
        return s[5] > 0 and not s[1] & AREA_DISABLED and \
            not s[0] & (AREACONTENTS_LAVA | AREACONTENTS_SLIME | AREACONTENTS_DONOTENTER)

    def box_areas(self, lo, hi):
        return [a[0] for a in self.areas[1:] if all(a[6 + i] >= lo[i] and a[3 + i] <= hi[i] for i in range(3))]

    def target_area(self, p, rng=256):
        """the area of a point on the ground (an item: areas start a bit above it), else the nearest
        usable area within range"""
        for dz in (0, 16, 32, 48):
            a = self.point_area((p[0], p[1], p[2] + dz))
            if a and self.usable(a):
                return a
        best, bestd = 0, None
        for a in self.box_areas([v - rng for v in p], [v + rng for v in p]):
            if not self.usable(a):
                continue
            ar = self.areas[a]
            d = sum(max(ar[3 + i] - p[i], 0, p[i] - ar[6 + i]) ** 2 for i in range(3))
            if bestd is None or d < bestd:
                best, bestd = a, d
        return best

    def route(self, sources, targets, penalty=lambda k: 0):
        """the quickest way from any of sources {area: point} to any of the target areas, a
        reachability k costing penalty(k) more: the points on it, from the start through each
        reachability's start and end"""
        dist, prev, pos = {}, {}, {}
        pq = []
        for a, p in sources.items():
            dist[a], pos[a] = 0, p
            heapq.heappush(pq, (0, a))
        while pq:
            c, a = heapq.heappop(pq)
            if c > dist[a]:
                continue
            if a in targets:
                pts = []
                while a in prev:
                    k, a0 = prev[a]
                    r = self.reach[k]
                    pts[:0] = [tuple(r[3:6]), tuple(r[6:9])]
                    a = a0
                return [pos[a]] + pts
            s = self.settings[a]
            for k in range(s[6], s[6] + s[5]):
                r = self.reach[k]
                b = r[0]
                if r[9] & 0xffffff in NO_TRAVEL or not self.usable(b):
                    continue
                nc = c + math.dist(pos[a], r[3:6]) * 0.33 + r[10] + penalty(k)
                if nc < dist.get(b, 1e18):
                    dist[b], prev[b], pos[b] = nc, (k, a), tuple(r[6:9])
                    heapq.heappush(pq, (nc, b))
        return None


def route_points(aas_data, bsp_data, step=8):
    """points every step units along the bots' way from the escapes to each bag and back, in a bot
    file without botclip; with what it found, as lines to print"""
    aas, info = Aas(aas_data), BspInfo(bsp_data)
    escapes = {}
    for lo, hi in ((e[:3], e[3:]) for e in info.escapes):
        glo = [lo[i] + PLAYER[0][i] for i in range(3)]
        ghi = [hi[i] + PLAYER[1][i] for i in range(3)]
        for a in aas.box_areas(glo, ghi):
            if aas.usable(a):
                ar = aas.areas[a]
                escapes[a] = tuple(min(max(ar[9 + i], glo[i]), ghi[i]) for i in range(3))
    log = [f"escapes: {len(info.escapes)}, {len(escapes)} areas"]
    # the way keeps out of the botclip where it can: a reachability that starts, ends or is halfway in
    # it costs as much as 20 s more
    clips = [(info.brush_planes(b), *info.bounds(b)) for b in info.world_brushes(CONTENTS_BOTCLIP)]
    cache = {}

    def penalty(k):
        if k not in cache:
            r = aas.reach[k]
            pts = (r[3:6], r[6:9], tuple((r[3 + i] + r[6 + i]) / 2 for i in range(3)))
            cache[k] = 2000 if any(box_touches(pl, p) for pl, lo, hi in clips for p in pts
                                   if all(lo[i] - 40 <= p[i] <= hi[i] + 40 for i in range(3))) else 0
        return cache[k]

    lines = []
    for m in info.money:
        bag = aas.target_area(m)
        if not bag or not escapes:
            log.append(f"money at {m}: area {bag}, no way")
            continue
        there = aas.route(escapes, {bag}, penalty)
        back = aas.route({bag: m}, set(escapes), penalty)
        log.append(f"money at {m}: area {bag}, from an escape {'no way' if not there else len(there) // 2},"
                   f" back {'no way' if not back else len(back) // 2} reachabilities")
        for way in (there, back):
            if way:
                lines.append(way)
    points = []
    for way in lines:
        for p, q in zip(way, way[1:]):
            n = max(1, int(math.dist(p, q) / step))
            points += [tuple(p[i] + (q[i] - p[i]) * t / n for i in range(3)) for t in range(n)]
        points.append(way[-1])
    return points, log


def open_br_botclips(bsp_data, extra=(), route=()):
    """The BSP with the brushes the module's docstring names taken out: botclip that holds the money,
    an escape's middle or a point of extra, or that a player's box at a point of route touches, with room to step up (MOVER);
    donotenter within 48 units of the money. Returns (data, [(brush, mins, maxs, shader)])."""
    info = BspInfo(bsp_data)
    points = [tuple(p) for p in extra] + info.money + \
        [tuple((e[i] + e[i + 3]) / 2 for i in range(3)) for e in info.escapes]
    opened = []
    for b in info.world_brushes(CONTENTS_BOTCLIP):
        pl = info.brush_planes(b)
        lo, hi = info.bounds(b)
        if any(all(q[0] * p[0] + q[1] * p[1] + q[2] * p[2] <= q[3] for q in pl) for p in points) or \
                any(box_touches(pl, p, MOVER) for p in route
                    if all(lo[i] - 64 <= p[i] <= hi[i] + 64 for i in range(3))):
            opened.append(b)
    for b in info.world_brushes(CONTENTS_DONOTENTER):
        lo, hi = info.bounds(b)
        if any(sum(max(lo[a] - p[a], 0, p[a] - hi[a]) ** 2 for a in range(3)) <= 48 ** 2 for p in info.money):
            opened.append(b)
    report = [(b, *[[round(v) for v in x] for x in info.bounds(b)], info.shaders[info.brushes[b][2]][0])
              for b in opened]
    return info.without(opened), report


if __name__ == "__main__":
    data = Path(sys.argv[1]).read_bytes()
    route = []
    if len(sys.argv) > 2:
        route, log = route_points(Path(sys.argv[2]).read_bytes(), data)
        print("\n".join(log))
    for r in open_br_botclips(data, route=route)[1]:
        print(*r)
