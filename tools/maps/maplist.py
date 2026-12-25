#!/usr/bin/env python3
"""The list of all maps but the duel ones: docs/maps.md (a table), docs/maps.pdf (A4 sheets with a picture
of each map and of each safe) and docs/maps-bw.pdf (the same for black and white printers).

  tools/maps/maplist.py [--shots DIR] [--safes DIR] [--no-pdf]

Names, authors, start points and bot files come from the maps as players get them: 1.1's pk3s and the
packages of build/hdpkg. MAPS holds what the files don't say. The pictures (DIR/<map>/<number>_hd.png)
are taken in the game; the PDFs need them, and google-chrome."""
import argparse
import base64
import html
import io
import math
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fanmaps  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
REFERENCE = "fort"          # extents are relative to this map
PAGES = 4                   # of the PDF
SIZES = [(60, "S"), (90, "M"), (115, "L"), (1e9, "XL")]

# layout: (its maps, number of the picture, what it is, what was changed)
MAPS = {
    # 1.1
    "alamo_2": ("dm_alamo_2 br_alamo_2", 4, "Walled town with a mission and white flat roofs", ""),
    "backwater": ("dm_backwater br_backwater", 0, "Creek between rocks, with bridges and cabins", ""),
    "canyon": ("dm_canyon", 0, "Small settlement down in a deep canyon", ""),
    "cobber": ("br_cobber", 4, "Bank in a canyon town at sunset", ""),
    "comanchecanyon": ("br_comanchecanyon", 0, "Narrow canyon with a camp and bridges", ""),
    "coyotebluff": ("dm_coyotebluff br_coyotebluff", 4, "Cabin and railway above a gorge, at dusk", ""),
    "dawnfort": ("dm_dawnfort br_dawnfort", 4, "Village and ruins among rocks, red dawn", ""),
    "dry": ("dm_dry", 2, "Main street of a desert town", ""),
    "durango": ("br_durango", 0, "Mexican town below red cliffs", ""),
    "elpaso": ("br_elpaso", 0, "Long town at the railway", ""),
    "farm": ("br_farm", 3, "Big hacienda with fields, evening light", ""),
    "fort": ("dm_fort", 5, "Army fort of wooden barracks", ""),
    "ghosttown": ("dm_ghosttown br_ghosttown", 2, "Moonlit town with church, graveyard and corn", ""),
    "hangemhigh": ("dm_hangemhigh br_hangemhigh", 2, "Tight town square around the gallows", ""),
    "lago": ("dm_lago br_lago", 3, "Wooden town in a red rock valley", ""),
    "lake": ("dm_lake br_lake", 1, "Wide green hills with firs, long shots", ""),
    "mexico": ("br_mexico", 4, "White Mexican town with narrow lanes", ""),
    "mine": ("dm_mine", 4, "Mining town between pink cliffs", ""),
    "newtown": ("dm_newtown br_newtown", 5, "Town under construction between boulders", ""),
    "nonamecity": ("dm_nonamecity br_nonamecity", 0, "Green mountain town with church and railway", ""),
    "sancuchillo": ("dm_sancuchillo", 4, "Mexican village in a rocky valley", ""),
    "santacruz": ("br_santacruz", 0, "Mexican town with plaza and cemetery", ""),
    "station": ("dm_station", 3, "Railway station with trains and sheds", ""),
    "steamboat": ("dm_steamboat", 1, "Paddle steamer on a river at night", ""),
    "tillian": ("dm_tillian", 2, "Farm with barns in open fields", ""),
    "train": ("dm_train br_train", 3, "On top of and inside a moving train", ""),
    # fan maps
    "5gent": ("dm_5gent", 4, "Ruined hacienda with gardens at dusk", ""),
    "aguacaliente": ("dm_aguacaliente", 0, "Forest valley with firs and wooden fences", ""),
    "barriles": ("dm_barriles", 0, "Ranch with fields between rocks, dusk", ""),
    "clayborn": ("br_clayborn", 2, "Clean white Mexican town", ""),
    "darkfort": ("dm_darkfort", 5, "Walled fort at night, lamp light", "one lost texture replaced"),
    "deadwood": ("dm_deadwood br_deadwood", 0, "Town with a church under cliffs, evening", ""),
    "deathvalleymine": ("br_deathvalleymine", 5, "Mine tunnels with rails, a lift and blasting", ""),
    "eltriunfo": ("dm_eltriunfo", 0, "Large brick fort with courtyards", ""),
    "fortsumner": ("dm_fortsumner", 2, "Stone town with plaza, fountain and church",
                   "six textures the author left out replaced"),
    "gstallion": ("dm_gstallion", 4, "Walled manor in dry hills", ""),
    "harbor": ("dm_harbor br_harbor", 1, "Brick harbour town at night", ""),
    "haunted": ("br_haunted", 4, "Haunted ghost town at night, with a railway", "map info added"),
    "julibartigo": ("dm_julibartigo", 2, "Palisade town with a water tower", ""),
    "littletown": ("br_littletown", 0, "Small pueblo with a palm and a well", ""),
    "losamigos": ("br_los_amigos", 0, "Snowy town with two church towers, night", ""),
    "mulpris": ("dm_mulpris", 0, "Old prison with yards and wall walks", "wrong map title corrected"),
    "nightfort": ("dm_nightfort", 3, "Fort village by night, by the maker of DawnFort",
                  "came only as source: compiled, map info and menu picture added"),
    "outpost": ("dm_outpost", 4, "Outpost on green hills with stone walls",
                "eight lost textures replaced, menu picture added"),
    "pueblomuerto": ("dm_pueblomuerto", 2, "Abandoned wooden town with a windmill", ""),
    "sanjuanico": ("dm_sanjuanico br_sanjuanico", 3, "Green hills with a town and tepees", ""),
    "santaclare": ("br_santaclare", 2, "Walled town with a church, bright sunset", ""),
    "simpsons": ("br_simpson12", 2, "Small stone yard with crates", ""),
    "sweetwater": ("dm_sweetwater", 5, "Saloon and ranch yard in the desert", "one sound path corrected"),
    "tijuana": ("dm_tijuana br_tijuana", 1, "Compact Mexican town at sunset", ""),
    "tinydesert": ("dm_tinydesertv3", 1, "Small rock maze with a water tower",
                   "28 faces without texture repaired"),
    "tombstone": ("dm_tombstone2 br_tombstone12", 2, "Scattered houses and firs inside rock walls", ""),
    "ttstation": ("dm_ttstation", 1, "Freight yard with tracks and crates", "one lost texture replaced"),
    "villa": ("dm_villa br_villa", 4, "Villa with garden, attic and cellar, night", ""),
    "wsand": ("dm_wsand", 5, "Ruined hideout in white dunes", ""),
    "xtown": ("dm_xtown br_xtown", 5, "Snowy town with Christmas lights", ""),
}
# where the money of the bank robbery maps is: map: [(number of the picture, text)]
SAFES = {
    "br_alamo_2": [
        ("1g", "Saloon, the house with the green roof in the middle: in the cellar"),
        ("2h", "Log house next to the saloon (sheriffs' start), upstairs: in the floor under the red bed"),
    ],
    "br_backwater": [
        ("1b", "Church next to the sheriffs' start: in the marble block behind the altar"),
        ("3b", "Train at the station, last wagon: behind the steel door, two bags"),
    ],
    "br_clayborn": [
        ("1a", "Small house with barred windows by the sheriffs' start, upstairs in the corner"),
        ("2a", "Storeroom at the end of the upstairs passage, down the long stairs: in the open crate"),
    ],
    "br_cobber": [
        ("1b", "Bank at the far end of town (sheriffs' start), upstairs: end of the room with the carpet"),
        ("2b", "Same bank, down in the cellar"),
    ],
    "br_comanchecanyon": [
        ("1a", "Sheriffs' camp, in the corner: army wagon next to the horses"),
        ("2b", "High ledge above the sheriffs' camp: behind the rock by the crates, blow it up"),
    ],
    "br_coyotebluff": [
        ("1a", "Cave deep below the valley, down from the railway tunnel: by the crate with gold"),
        ("2a", "Cave with torches: behind the plank wall by the fir, next to the small shed"),
    ],
    "br_dawnfort": [
        ("1g", "White jail by the big yellow tree: at the back wall"),
        ("2a", "House with the big porch near the sheriffs' start: in the brick cellar with barrels"),
    ],
    "br_deadwood": [
        ("1b", "Sheriff's office by the well (sheriffs' start), upstairs"),
        ("2s", "Bank next to the General Store: small back room, on the floor"),
    ],
    "br_deathvalleymine": [
        ("1a", "Lowest level of the mine, at the end of the hall: in the ore cart"),
        ("2a", "Next to the sheriffs' start, room behind the bars: in the open safe"),
    ],
    "br_durango": [
        ("1b", "Bank with barred windows, across from the General Store: at the back wall, next to the cell"),
        ("2a", "Red brick storehouse with the wooden ramp, at the edge of town: back corner behind the crates"),
    ],
    "br_elpaso": [
        ("1a", "Saloon, the red brick house, upstairs: behind the wall with the picture"),
        ("2g", "Bank, the white house on the corner: back room, in the wooden cupboard"),
    ],
    "br_farm": [
        ("1a", "Next to the sheriffs' start, storeroom behind the arches of the inner yard: under the lamp"),
        ("2a", "Open stable with arches by the water tower: at the back wall"),
    ],
    "br_ghosttown": [
        ("1s", "Churchyard, first grave by the church tower: blow it open"),
        ("2a", "Long stone house across from the church: in the attic, next to the door"),
    ],
    "br_hangemhigh": [
        ("1a", "Stone hut with the barred window, in the corner to the right of the saloon: open safe"),
        ("2a", "Hotel, the big house with balconies, ground floor: back corner on the red carpet"),
    ],
    "br_harbor": [
        ("1a", "Bank on the square with the well: behind the counter"),
        ("2a", "Prison near the sheriffs' start, upstairs: on the floor by the window"),
    ],
    "br_haunted": [
        ("1b", "Bank behind the garden wall (sheriffs' start), downstairs: vault with gold bars behind the steel door, two bags"),
    ],
    "br_lago": [
        ("1b", "Bank, the red corner house by the sheriffs' start: room with the red carpet"),
        ("2g", "Saloon, at the back: hidden passage behind a wooden wall panel"),
    ],
    "br_lake": [
        ("1a", "Cellar under the wooded hill: trapdoor in the shed at its foot, then behind the bars, by the gold"),
    ],
    "br_littletown": [
        ("1b", "Yard with the fountain (sheriffs' start): behind the cracked wall in the corner"),
        ("2a", "Yard with the fountain: small room behind the wooden door"),
    ],
    "br_los_amigos": [
        ("1a", "House with the balcony, up the street from the sheriff's office: upstairs by the stairs"),
        ("2a", "Sheriff's office next to the saloon: in the cell"),
    ],
    "br_mexico": [
        ("1a", "Long wooden shed in the yard with the big stairs: between the crates"),
        ("2b", "Church with the clock, behind the small fountain: corner behind the benches"),
    ],
    "br_newtown": [
        ("1a", "Saloon, the biggest house, in the middle: storeroom behind the bar"),
        ("2a", "Sheriff's brick house, across from the saloon: next to the cell"),
    ],
    "br_nonamecity": [
        ("1a", "Hotel, the big green house in the middle: cellar, in the big crate"),
        ("2g", "Bank next to the General Store, across from the hotel: back corner"),
    ],
    "br_sanjuanico": [
        ("1b", "Bank at the end of the bridge, upstairs: behind the steel doors in the wall"),
        ("2a", "Gold vault deep underground: down the shaft in the big house by the robbers' start, or by the bank"),
    ],
    "br_santaclare": [
        ("1h", "Bank across from Petersen's Saloon: room with yellow wallpaper, behind the steel door"),
        ("2g", "Cooper's Hardware next to Petersen's Saloon: storeroom, on the top shelf"),
    ],
    "br_santacruz": [
        ("1r", "Cemetery by the church: big grave with the stone cross, blow it open"),
        ("2b", "Bank on the square with the well (sheriffs' start): in the open safe"),
    ],
    "br_simpson12": [
        ("1a", "In the open, on the right as the sheriffs start"),
        ("2a", "In the open, on the left as the sheriffs start"),
    ],
    "br_tijuana": [
        ("1a", "Small stone hut by the cacti, behind the water tower: on the gold"),
        ("2b", "Casino, the big house on the main square, upstairs: behind the steel door of the office"),
    ],
    "br_tombstone12": [
        ("1b", "Bank, the wooden house by the sheriffs' start: back corner"),
        ("2a", "Sheriff's stone house next to the saloon: under the metal plate in the floor"),
    ],
    "br_train": [
        ("1a", "Bank wagon with the yellow sign, in the middle of the train: in the safe between the crates"),
    ],
    "br_villa": [
        ("1a", "Villa, one floor up, right wing: vault with gold behind the steel door"),
        ("2g", "Villa, one floor up, bedroom in the middle: inside the cracked chimney by the fireplace"),
    ],
    "br_xtown": [
        ("1a", "Outside, behind the tall house with the lights (sheriffs' start): steel cage by the Christmas tree"),
    ],
}
# bots that do less than on the other maps (tests/server/fanmaps-test.sh)
BOTS = {"deathvalleymine": "hardly",     # the two sides hardly meet
        "sanjuanico": "hardly in BR"}    # most rounds end by time
# names in the maps' info files that say more than the name
NAMES = {"dm_ghosttown": "Ghost Town", "dm_station": "Station", "dm_tijuana": "Tijuana",
         "dm_tombstone2": "Tombstone", "br_simpson12": "Simpsons"}


def read_maps():
    """map: its bsp, map info, whether it is 1.1's and whether it has a bot file"""
    maps = {}
    for pak in reversed([p for p in fanmaps.BASE if "baseq3" not in str(p)]):
        with zipfile.ZipFile(pak) as z:
            for n in z.namelist():
                m = re.fullmatch(r"maps/([^/]+)\.(bsp|cfg|aas)", n, re.I)
                if m:
                    maps.setdefault(m[1].lower(), {"base": True})[m[2].lower()] = z.read(n)
    for d in sorted(fanmaps.OUT.glob("sg*_src.dpkdir")):
        for f in d.glob("maps/*.*"):
            if f.suffix in (".bsp", ".cfg", ".aas"):
                maps.setdefault(f.stem.lower(), {"base": False})[f.suffix[1:]] = f.read_bytes()
    infos = {}
    for e in maps.values():
        for block in re.findall(r"\{(.*?)\}", e.get("cfg", b"").decode("latin1"), re.S):
            d = dict(re.findall(r'^\s*(\w+)\s+"([^"\r\n]*)"?', block, re.M))
            infos[d.get("map", "").lower()] = d
    return {m: {**e, "info": infos.get(m, {})} for m, e in maps.items() if "bsp" in e}


def extent(bsp):
    """how far apart the start points, the money and the items are"""
    o, n = struct.unpack_from("<ii", bsp, 8)
    points = []
    for ent in re.findall(r"\{([^}]*)\}", bsp[o:o + n].decode("latin1")):
        e = dict(re.findall(r'"([^"]+)"\s+"([^"]*)"', ent))
        c = e.get("classname", "").lower()
        if "origin" in e and c.startswith(("info_player_", "team_ctf_", "item_", "weapon_")) and "intermission" not in c:
            points.append([float(v) for v in e["origin"].split()[:2]])
    return math.hypot(*(max(a) - min(a) for a in zip(*points)))


def collect():
    files = {m: e for m, e in read_maps().items() if not m.startswith("du_")}
    listed = [m for v in MAPS.values() for m in v[0].split()]
    if set(listed) != set(files):
        sys.exit(f"MAPS is wrong about: {' '.join(sorted(set(listed) ^ set(files)))}")
    packs = {m: k for k in fanmaps.PACKS for m in (p.stem for p in (fanmaps.OUT / f"sgmap{k}_src.dpkdir/maps").glob("*.bsp"))}
    reference = extent(files[MAPS[REFERENCE][0].split()[0]]["bsp"])
    rows = []
    for key, (names, shot, text, change) in MAPS.items():
        names = names.split()
        first = files[names[0]]
        info = first["info"]
        author = re.sub(r"^by ", "", info.get("author", ""), flags=re.I).replace(" | ", " & ").replace(" / ", " & ")
        title = NAMES.get(names[0], re.sub(r" \[[CW]\]$", "", info["longname"]))
        kinds = {n[:3] for n in names}
        modes = [m for p, m in (("dm_", "DM"), ("br_", "BR")) if p in kinds]
        percent = round(100 * max(extent(files[n]["bsp"]) for n in names) / reference)
        size = next(s for limit, s in SIZES if percent < limit)
        missing = [n for n in names if "aas" not in files[n]]
        pack = packs.get(names[0])
        rows.append(dict(key=key, title=title, author=author, names=names, shot=shot, text=text, change=change,
                         modes=modes, percent=percent, size=size,
                         bots="no" if missing else BOTS.get(key, "yes"), original=first["base"],
                         source="1.1" if first["base"] else ", ".join(fanmaps.PACKS[pack]) or "dm_NightFort.map"))
    return sorted(rows, key=lambda r: r["title"].lower())


def markdown(rows):
    maps = sum(len(r["names"]) for r in rows)
    own = [r for r in rows if r["original"]]
    out = f"""# Maps

{len(rows)} maps, {maps} with their variants: {len(own)} from Smokin' Guns 1.1 and {len(rows) - len(own)} fan maps.
The same list with pictures: [maps.pdf](maps.pdf), and for black and white printers
[maps-bw.pdf](maps-bw.pdf). All three are written by `tools/maps/maplist.py`.

- **Command name**: for `map <name>` in the console. `dm_` and `br_` variants share their layout.
- **Modes**: DM = deathmatch, team deathmatch and round teamplay; BR = bank robbery. The duel maps (`du_`) are not listed.
- **Size** and **Extent**: how far apart the start points, the money and the items are, compared with Fort
  (100 %). S below 60 %, M below 90 %, L below 115 %, XL above.
- **Bots**: whether bots play there. Hardly: they walk about, but seldom meet or get to the money.
- **Source**: 1.1, or the file in the "Extra Maps Pack" of ModDB that the package was made from.
- **Change**: what was repaired. Every fan map also got a new bot file with ladders.

| Map | Command name | Author | Modes | Size | Extent | Bots | Description | Source | Change |
|---|---|---|---|---|---|---|---|---|---|
"""
    for r in rows:
        cells = [r["title"], "<br>".join(f"`{n}`" for n in r["names"]), r["author"], ", ".join(r["modes"]), r["size"],
                 f"{r['percent']} %", r["bots"], r["text"], r["source"], r["change"]]
        out += "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |\n"
    return out


CSS = """
@page { size: A4; margin: 8mm 8mm 7mm }
* { box-sizing: border-box } body { margin: 0; font: 7.2pt/1.25 'DejaVu Sans', sans-serif; color: #000 }
.page { break-after: page; height: 281mm; display: flex; flex-direction: column } .page:last-child { break-after: auto }
h1 { font-size: 12pt; margin: 0 0 1.5mm } h1 small { font-size: 6.6pt; font-weight: normal; margin-left: 2mm }
.grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 2.2mm 2.5mm; flex: 1; min-height: 0 }
.card { overflow: hidden; display: flex; flex-direction: column; min-height: 0 }
.pic { position: relative; flex: 1; min-height: 0; background-size: cover; background-position: center; border-radius: 1mm }
.name { position: absolute; left: 0; right: 0; bottom: 0; padding: 3.5mm 1.3mm .7mm; color: #fff; font-weight: bold; font-size: 8.6pt;
  line-height: 1.05; background: linear-gradient(transparent, #000c 60%); border-radius: 0 0 1mm 1mm }
.tag { position: absolute; top: 1mm; right: 1mm; background: #fffd; border-radius: .6mm; padding: .1mm 1mm; font-size: 6pt }
.nobot { position: absolute; top: 1mm; left: 1mm; background: #fffd; border-radius: .6mm; padding: .1mm 1mm; font-size: 6pt }
.row { display: flex; justify-content: space-between; align-items: baseline; margin-top: .7mm; gap: 1mm }
.cmd { font: bold 6.6pt 'DejaVu Sans Mono', monospace; letter-spacing: -.25px }
.meta { white-space: nowrap; font-weight: bold; font-size: 6.6pt } .card > .text { font-size: 6.5pt; line-height: 1.2; height: 5.6mm }
.robbery { grid-column: span 2; display: grid; grid-template-columns: 1fr 1fr; gap: 1.2mm; min-height: 0 }
.safes { display: flex; flex-direction: column; gap: 1.2mm; min-height: 0 }
.safe { flex: 1; display: flex; gap: 1mm; min-height: 0 } .safe .pic { flex: 0 0 26mm }
.safe .text { font-size: 6.5pt; line-height: 1.17; align-self: center }
.n1 .safe { flex-direction: column; justify-content: center; gap: .7mm; padding-left: 2mm }
.n1 .safe .pic { flex: 0 0 62%; width: 36mm } .n1 .safe .text { align-self: auto }
"""
# black and white: the name in black under the picture, a frame around it, no grey text or tint
CSS_BW = """
.pic { border: .35mm solid #000; border-radius: 0 }
.tag, .nobot { background: #fff; border: .25mm solid #000; border-radius: 0; font-weight: bold }
.title { font-weight: bold; font-size: 9pt; line-height: 1.1; margin-top: .8mm } .row { margin-top: .3mm }
"""


def card_name(names):
    """the name once: dm_fort as it is, dm_lago br_lago as *_lago (the modes tell the prefixes)"""
    if len(names) == 1:
        return names[0]
    bare = list(dict.fromkeys(n[3:] for n in names))
    # dm_tombstone2 and br_tombstone12: *_tombstone2/12
    return "*_" + "/".join([bare[0]] + [re.sub(r"^\D+", "", b) for b in bare[1:]])


def picture(path, bw, contrast=False):
    """a jpg as data: url, dark and bright maps brought to a similar brightness for printing"""
    from PIL import Image, ImageFilter, ImageStat
    im = Image.open(path).convert("RGB").resize((640, 480), Image.LANCZOS)
    mean = ImageStat.Stat(im.convert("L")).mean[0] / 255
    gamma = min(1.15, max(0.45, math.log(0.42) / math.log(max(mean, 0.02))))
    im = im.point([round(255 * (v / 255) ** gamma) for v in range(256)] * 3)
    import cv2
    import numpy as np
    if contrast and not bw:
        # the lightness from black to white, so that flat dark rooms gain the most; the colours grow with it
        lab = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2LAB)
        light = cv2.createCLAHE(clipLimit=1.4, tileGridSize=(3, 2)).apply(lab[..., 0]).astype(float)
        low, high = np.percentile(light, (1, 99))
        gain = min(255 / max(high - low, 1), 2.2)
        middle = (low + high) / 2
        x = np.clip((light - middle) * gain / 255 + 0.5 + (middle / 255 - 0.5) * 0.4, 0, 1)
        x = 0.6 * x + 0.4 * x * x * (3 - 2 * x)
        colour = (lab[..., 1:].astype(float) - 128) * min(1.35, 1 + (gain - 1) * 0.35) + 128
        lab = np.dstack([255 * x, np.clip(colour, 0, 255)]).round().astype("uint8")
        im = Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))
    elif bw:
        # texture grain smoothed, contrast in every part of the picture, then all of the way from black to white
        grey = cv2.bilateralFilter(np.asarray(im.convert("L")), 9, 28, 5)
        grey = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(3, 2)).apply(grey)
        low, high = np.percentile(grey, (2, 97))
        x = np.clip((grey.astype(float) - low) / max(high - low, 1), 0, 1)
        x = 0.4 * x + 0.6 * x * x * (3 - 2 * x)
        im = Image.fromarray((255 * x ** 0.8).astype("uint8")).filter(ImageFilter.UnsharpMask(2, 60, 6))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def lay_out(cards):
    """rows of 4 cells from cards of 1 or 2 cells, in their order; a card of 1 cell comes earlier where
    one of 2 doesn't fit"""
    cards, lines = list(cards), []
    while cards:
        line, free = [], 4
        while free and (card := next((c for c in cards if c[0] <= free), None)):
            cards.remove(card)
            line.append(card[1])
            free -= card[0]
        lines.append("".join(line))
    return lines


def pdf(rows, shots, safe_shots, out, bw=False):
    legend = ("DM deathmatch, team games · BR bank robbery + safes · S–XL size · "
              "1.1 original, others fan maps · *_ = dm_ or br_")
    cards = []
    for r in rows:
        pic = picture(shots / r["names"][0] / f"{r['shot']}_hd.png", bw)
        tag = '<span class="tag">1.1</span>' if r["original"] else ""
        bots = "" if r["bots"] == "yes" else f'<span class="nobot">bots: {html.escape(r["bots"])}</span>'
        meta = " ".join(r["modes"]) + f" · {r['size']}"
        title = html.escape(r["title"])
        inside, below = ("", f'<div class="title">{title}</div>') if bw else (f'<div class="name">{title}</div>', "")
        card = f"""<div class="card"><div class="pic" style="background-image:url({pic})">{tag}{bots}{inside}</div>{below}
<div class="row"><span class="cmd">{html.escape(card_name(r['names']))}</span><span class="meta">{meta}</span></div>
<div class="text">{html.escape(r['text'])}</div></div>"""
        robbery = [n for n in r["names"] if n.startswith("br_")]
        if robbery:
            safes = SAFES[robbery[0]]
            card = f'<div class="robbery">{card}<div class="safes n{len(safes)}">' + "".join(
                f"""<div class="safe"><div class="pic" style="background-image:url({picture(safe_shots / robbery[0] / f'{shot}_hd.png', bw, True)})"></div>
<div class="text">{html.escape(text)}</div></div>""" for shot, text in safes) + "</div></div>"
        cards.append((2 if robbery else 1, card))
    lines, pages = lay_out(cards), []
    for left in range(PAGES, 0, -1):            # full pages: 6 or 5 rows each
        n = math.ceil(len(lines) / left)
        pages.append(f"""<div class="page"><h1>Smokin' Guns maps <small>{legend}</small></h1>
<div class="grid" style="grid-template-rows: repeat({n}, minmax(0, 1fr))">{''.join(lines[:n])}</div></div>""")
        lines = lines[n:]
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "maps.html"
        page.write_text(f"<!DOCTYPE html><html lang=en><meta charset=utf-8><title>Smokin' Guns maps</title><style>{CSS}{CSS_BW if bw else ""}</style>"
                        f"<body>{''.join(pages)}</body></html>")
        subprocess.run(["google-chrome", "--headless", "--disable-gpu", f"--user-data-dir={tmp}/profile",
                        "--no-pdf-header-footer", f"--print-to-pdf={out}", page.as_uri()], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shots", type=Path, default=Path.home() / "tmp/sgmaps/fanshots")
    ap.add_argument("--safes", type=Path, default=Path.home() / "tmp/sgmaps/safes")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()
    rows = collect()
    docs = REPO / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "maps.md").write_text(markdown(rows))
    if not a.no_pdf:
        pdf(rows, a.shots, a.safes, docs / "maps.pdf")
        pdf(rows, a.shots, a.safes, docs / "maps-bw.pdf", bw=True)
    print(f"{len(rows)} maps, {sum(len(r['names']) for r in rows)} with variants")


if __name__ == "__main__":
    main()
