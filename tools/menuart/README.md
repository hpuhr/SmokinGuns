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
| `ui_parts.py` | the menus' parts: popup boards, the button plate and its lit rim, the back and go cartridges |
| `ui_flat.py` | flat pictures: the demo menu's cabinet photograph |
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
5. `menu_compose.py RENDERS OUT --menu pkg/smokinguns/sgpx_src.dpkdir/ui/main.menu` also writes the button
   rects into the `*_button` items of that menu, when props have moved.

The connect screen (`ui/connect.menu`) shows `ui/bg/main` too.

## The submenus' backgrounds

`menu_scene.py RENDERS view_singleplayer view_multiplayer view_settings view_demos` renders close views of
the same table (`VIEWS`: the group, a turn round it, the distance, where it sits in the picture), with a
shallow depth of field. `menu_compose.py` makes them darker (`BACKGROUND_LIGHT`) with a stronger vignette and
writes `singleplayer.png`, `multiplayer.png` (join and create server), `settings.png` and `demos.png` to
`ui/bg`.

## Panels and buttons

`ui_parts.py ui/wq3_assets` renders, each part in a process of its own (about a minute in all):

| Picture | Used by |
|---|---|
| `menu_pop.png` | wide popups: multiplayer, quit |
| `menu_pop2.png` | medium popups: password, specify server, create favourite, vid and sound restart |
| `menu_pop3.png` | large popups: error, find player, server info |
| `button.png`, `button_selected.png` | every button; the second is drawn over the first while the mouse is on it |
| `menu_go.png`, `menu_back.png` and `_h` | the cartridges in the bottom corners of the submenus |
| `menu_top.png`, `menu_tex.png`, `menu_end.png` | the in-game menu's column; the row has a hole where its button is, the menu draws it over the button |
| `menu_width.png`, `menu_height.png` | the in-game submenus' frame, tiled by `UI_DrawIngameRect`: straight grain, lit by sun lights, so it repeats without a seam |
| `cursor.png` | a gunsight, the hot spot where the wires cross |
| `scrollbar*.png` | the lists' scrollbar: a groove, brass arrow buttons and thumb |
| `slider.png`, `slider_thumb.png` | a steel rod; the thumb is the face of the spare cylinder |

Small parts render at the aspect of their rect on a 16:9 screen, so round things stay round there.

The boards are the table's planks stained dark in a moulded frame with brass corner brackets, one for each
shape of popup so the frame keeps its width; the popups' windows have `border 0`, the frame is in the picture.
The button plate is cut from a part of the planks without a joint. `ui_flat.py ui/wq3_assets PHOTO ui/bg` draws
the demo menu's photograph from a map view (`m87p48_414p2_40_2_m28_hd.png` of dm_fort, step 1 above), and
the loading screen's cream mount round the map's levelshot (`ui/bg/photo.png`).

## The logo

`logo_scene.py OUT.png Sancreek-Regular.ttf --badge` renders the small logo of the bottom left corner,
`ui/wq3_assets/sg_logo2.png`: SG over two crossed Peacemakers.

`logo_scene.py OUT.png Sancreek-Regular.ttf` renders `ui/wq3_assets/logo.png` (3150 x 932, the aspect of the
logo's rect in `main.menu` on a 16:9 screen) on a transparent background, with the shadow on a shadow catcher
fading out towards the edges. The font is Sancreek (SIL Open Font License, https://github.com/google/fonts/tree/main/ofl/sancreek);
its licence goes next to the picture's package as `fonts/Sancreek-OFL.txt`. It renders three passes (the
picture, the letters alone for the outline, everything without the shadow for the edge fade) in about a minute.
