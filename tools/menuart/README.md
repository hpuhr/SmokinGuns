# The main menu's table

1.1's main menu is a rendered table: revolvers, cartridges, cards, a cleaning kit and a photograph on wooden
planks, with a glow round each group of props when the mouse is over its button. These tools render that
scene again in Blender (Cycles) at 3840 x 2160, with the HD revolvers of `build/hdpkg/smokinguns/sghdweap_src.dpkdir`
and props built here. A 16:9 picture fills a 16:9 screen unstretched; the menu's 640 x 480 coordinates stretch
with it, so the buttons stay on their props.

| Group (button) | Props |
|---|---|
| create (Singleplayer) | Peacemaker, six .45 Colt rounds, a spent case |
| join (Multiplayer) | Schofield and Remington 1858, crossed |
| settings | tin gun-oil can, spare cylinder, cleaning rod, bore brush |
| demos | two cabinet photographs (sepia views of dm_fort) |
| quit | the dead man's hand (aces and eights), the hole card face down, the deck |

## Files

| File | What it does |
|---|---|
| `printed.py` | the printed paper, with Pillow: card faces and back, the oil label, cabinet photographs from map views |
| `wood.py` | the tabletop: flat-sawn planks with knots, stains, dents and glass rings (colour, roughness, height), 8192 px |
| `guns.py` | an HD revolver from its first-person MD3 at one frame, without the arms, lying on its side |
| `props.py` | the props in metres: cartridges, cards, oil can, spare cylinder, rod, brush, photographs, and their materials |
| `menu_scene.py` | the scene: table, lights, camera, layout by picture position; renders `full`, `items` and `mask_<group>` |
| `menu_compose.py` | the menu's pictures: `main.png`, `items.png`, the five `*_h.png` glows; writes the button rects |
| `logo_scene.py` | the "Smokin' Guns" logo: ivory lettering on an arch with a dark outline, a smoking Peacemaker at each end |

## Making the pictures

Run Blender's Python (`~/tools/stunts_remaster/env/bin/python`) memory-capped:
`systemd-run --user --scope -p MemoryMax=16G -p MemorySwapMax=0 -q nice <python> ...`.

1. Map views for the photographs (headless, silent):
   `tools/render_views.py --out PHOTOS --size 1800x1200 --map dm_fort "-112.06 -545.57 40 2 -138.21" "463.56 354.09 40 -2 -12.84"`
2. `printed.py TEX PHOTOS/m112p06_..._hd.png PHOTOS/463p56_..._hd.png` and `wood.py TEX` (TEX defaults to
   `/home/sk/tmp/mainmenu/tex`; set `MENUART_TEX` for another folder).
3. `menu_scene.py RENDERS` renders every pass, each in a process of its own (about 2 minutes on an RTX 3080
   with OptiX). `--preview` renders a quarter size, `--only-full` only the whole picture, `--pass P` one pass.
4. `menu_compose.py RENDERS build/hdpkg/smokinguns/sghdui_src.dpkdir/ui/bg` writes the pictures. Daemon loads
   `main.png` where the menu names `ui/bg/main.tga`, so the old `.tga` files of these names are deleted there.
5. `menu_compose.py ... --menu pkg/smokinguns/sgpx_src.dpkdir/ui/main.menu` also writes the button rects into the `*_button` items of `pkg/smokinguns/sgpx_src.dpkdir/ui/main.menu`.

The connect screen (`ui/connect.menu`) shows `ui/bg/main` too.

## The logo

`logo_scene.py OUT.png Sancreek-Regular.ttf` renders `ui/wq3_assets/logo.png` (3150 x 932, the aspect of the
logo's rect in `main.menu` on a 16:9 screen) on a transparent background, with the shadow on a shadow catcher
fading out towards the edges. The font is Sancreek (SIL Open Font License, https://github.com/google/fonts/tree/main/ofl/sancreek);
its licence goes next to the picture's package as `fonts/Sancreek-OFL.txt`. It renders three passes (the
picture, the letters alone for the outline, everything without the shadow for the edge fade) in about a minute.
