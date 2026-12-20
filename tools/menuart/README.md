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
| settings | tin gun-oil can, cleaning rod, bore brush, rag |
| demos | two cabinet photographs (sepia views of dm_fort) |
| quit | the dead man's hand (aces and eights), the hole card face down, the deck |

## Files

| File | What it does |
|---|---|
| `printed.py` | the printed paper, with Pillow: card faces and back, the oil label, cabinet photographs from map views |
| `wood.py` | the tabletop: flat-sawn planks with knots, stains, dents and glass rings (colour, roughness, height), 8192 px |
| `guns.py` | an HD revolver from its first-person MD3 at one frame, without the arms, lying on its side |
| `props.py` | the props in metres: cartridges, cards, oil can, rod, brush, rag, photographs, and their materials |
| `menu_scene.py` | the scene: table, lights, camera, layout by picture position; renders `full`, `items` and `mask_<group>` |
| `menu_compose.py` | the menu's pictures: `main.png`, `items.png`, the five `*_h.png` glows; prints the button rects |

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
5. When props move, copy the printed rects into the `*_button` items of `pkg/smokinguns/sgpx_src.dpkdir/ui/main.menu`.

The connect screen (`ui/connect.menu`) shows `ui/bg/main` too.
