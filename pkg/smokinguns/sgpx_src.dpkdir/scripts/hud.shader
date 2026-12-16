// The HUD shaders of Smokin' Guns 1.1 (sg_pak0.pk3), with clampMap in place of map: an image that
// repeats draws its opposite edge along the edge of its quad where a graphics card samples just
// outside the image, such as a black line left of hud/ammo_r on NVIDIA cards.
// models/misc/medal keeps map, for its tcGen environment.
// hud -shader for wq3-hud

hud/ammo_r
{
	nopicmip
	nomipmaps
                {
                clampMap hud/ammo_r.tga
                //rgbgen identity
			alphaFunc GE128
        }
}

hud/ammo_l
{
	nopicmip
	nomipmaps
      {
                clampMap hud/ammo_l.tga
                //rgbgen identity
			alphaFunc GE128
      }
}

hud/main_l
{
	nopicmip
	nomipmaps
                {
                clampMap hud/main_l.tga
                //rgbgen identity
	alphaFunc GE128
        }
}

hud/main_r
{
	nopicmip
	nomipmaps
                {
                clampMap hud/main_r.tga
                //rgbgen identity
	alphaFunc GE128
        }
}

hud/button
{
	nopicmip
	nomipmaps
                {
                clampMap hud/button.tga
                //rgbgen identity
	alphaFunc GE128
        }
}

//----------------------------------------
// bullets
//----------------------------------------

hud/ammo_bullet
{
	nopicmip
	nomipmaps
                {
                clampMap hud/ammo_bullet.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/ammo_cart
{
	nopicmip
	nomipmaps
                {
                clampMap hud/ammo_cart.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/ammo_sharps
{
	nopicmip
	nomipmaps
                {
                clampMap hud/ammo_sharps.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/ammo_shell
{
	nopicmip
	nomipmaps
                {
                clampMap hud/ammo_shell.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}


//----------------------------------------
//numbers
//----------------------------------------

hud/0
{
	nopicmip
	nomipmaps

                {
                clampMap hud/0.tga
	blendFunc blend

        }
}

hud/1
{
	nopicmip
	nomipmaps
                {
                clampMap hud/1.tga
	blendFunc blend

        }
}

hud/2
{
	nopicmip
	nomipmaps
                {
                clampMap hud/2.tga
	blendFunc blend

        }
}

hud/3
{
	nopicmip
	nomipmaps
                {
                clampMap hud/3.tga
	blendFunc blend

        }
}

hud/4
{
	nopicmip
	nomipmaps
                {
                clampMap hud/4.tga
	blendFunc blend

        }
}

hud/5
{
	nopicmip
	nomipmaps
                {
                clampMap hud/5.tga
	blendFunc blend

        }
}

hud/6
{
	nopicmip
	nomipmaps
                {
                clampMap hud/6.tga
	blendFunc blend

        }
}

hud/7
{
	nopicmip
	nomipmaps
                {
                clampMap hud/7.tga
	blendFunc blend

        }
}

hud/8
{
	nopicmip
	nomipmaps
                {
                clampMap hud/8.tga
	blendFunc blend

        }
}

hud/9
{
	nopicmip
	nomipmaps
                {
                clampMap hud/9.tga
	blendFunc blend

        }
}

hud/minus
{
	nopicmip
	nomipmaps
                {
                clampMap hud/minus.tga
        }
}

//----------------------------------------
//money-numbers
//----------------------------------------

hud/money0
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money0.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money1
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money1.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money2
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money2.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money3
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money3.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money4
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money4.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money5
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money5.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money6
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money6.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money7
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money7.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money8
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money8.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/money9
{
	nopicmip
	nomipmaps
                {
                clampMap hud/money9.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/moneyminus
{
	nopicmip
	nomipmaps
                {
                clampMap hud/moneyminus.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

//----------------------------------------
//weapons
//----------------------------------------

hud/weapons/knife
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/knife.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/molotov
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/molotov.tga
			blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
			rgbgen vertex
        }
}

hud/weapons/sharps_scope
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/sharps_scope.tga
			blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
			rgbgen vertex
        }
}

hud/weapons/scope_sharps
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/scope_sharps.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/peacemaker
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/peacemaker.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/rem58
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/rem58.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/schofield
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/schofield.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/winch66
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/winch66.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/lightning
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/lightning.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/remington
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/remington.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/sawedoff
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/sawedoff.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/sharps
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/sharps.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/gatling
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/gatling.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/dynamite
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/dynamite.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/moneybag
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/moneybag.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/coins
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/coins.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

hud/weapons/bills
{
	nopicmip
	nomipmaps
                {
                clampMap hud/weapons/bills.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

//-----------------------------------------------
// menu shaders
//-----------------------------------------------
hud/menu_top
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_top.tga
	alphaFunc GE128
        }
}
hud/menu_tex
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_tex.tga
	alphaFunc GE128
        }
}

hud/menu_end
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_end.tga
	alphaFunc GE128
        }
}

hud/menu_main_width
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_main_width.tga
	alphaFunc GE128
        }
}

hud/menu_main_height
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_main_height.tga
	alphaFunc GE128
        }
}

hud/menu_arrow_up0
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_arrow_up0.tga
	alphaFunc GE128
        }
}

hud/menu_arrow_up1
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_arrow_up1.tga
	alphaFunc GE128
        }
}

hud/menu_arrow_down0
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_arrow_down0.tga
	alphaFunc GE128
        }
}

hud/menu_arrow_down1
{
	nopicmip
	nomipmaps
                {
                clampMap hud/menu_arrow_down1.tga
	alphaFunc GE128
        }
}

//WEapon choice
hud/wp_box
{
	nopicmip
	nomipmaps
                {
                clampMap hud/wp_box.tga
	alphaFunc GE128
        }
}

hud/wp_box_quad
{
	nopicmip
	nomipmaps
                {
                clampMap hud/wp_box_quad.tga
	alphaFunc GE128
        }
}

hud/wp_top
{
	nopicmip
	nomipmaps
                {
                clampMap hud/wp_top.tga
	alphaFunc GE128
        }
}

//menu
menu/art/font1_prop.tga
{
	nopicmip
	nomipmaps
                {
      clampMap menu/art/font1_prop.tga
	blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	rgbgen vertex
        }
}

// SCOREBOARD
gfx/score/dead
{
	nopicmip
	nomipmaps
                {
                clampMap gfx/score/dead.tga
                //rgbgen identity
			alphaFunc GE128
        }
}

gfx/score/medal1
{
	nopicmip
	nomipmaps
         {
                clampMap gfx/score/medal1.tga
                //rgbgen identity
			alphaFunc GE128
        }
}

gfx/score/medal2
{
	nopicmip
	nomipmaps
         {
                clampMap gfx/score/medal2.tga
                //rgbgen identity
			alphaFunc GE128
        }
}
gfx/score/medal3
{
	nopicmip
	nomipmaps
         {
                clampMap gfx/score/medal3.tga
                //rgbgen identity
			alphaFunc GE128
        }
}
gfx/score/medal4
{
	nopicmip
	nomipmaps
         {
                clampMap gfx/score/medal4.tga
                //rgbgen identity
			alphaFunc GE128
        }
}
gfx/score/medal5
{
	nopicmip
	nomipmaps
         {
                clampMap gfx/score/medal5.tga
                //rgbgen identity
			alphaFunc GE128
        }
}

// medal for duel
models/misc/medal
{
	nomipmaps
	nopicmip
	{
		map textures/effects/wq_envmapgold.tga
            tcGen environment
            blendFunc GL_ONE GL_ZERO           
            //rgbGen lightingDiffuse
	}
	{
		map models/misc/medal.tga
		blendFunc GL_ONE GL_ONE//GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
		//rgbgen identity
	}
}

// new balloon shaders
gfx/bubbles/talk
{
	{
		clampMap gfx/bubbles/talk.tga
		blendfunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	}
}
gfx/bubbles/buy
{
	{
		clampMap gfx/bubbles/buy.tga
		blendfunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
	}
}

gfx/2d/scope
{
	nopicmip
	{
		clampMap gfx/2d/scope.tga
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
		rgbGen identity
	}
}
gfx/2d/scopecrosshair
{
	nomipmaps
	nopicmip
	{
		clampMap gfx/2d/scopecrosshair.tga
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA
		rgbGen vertex
	}
}

hud/crosshair
{
	nomipmaps
	nopicmip
	{
		clampMap hud/crosshair.tga          
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA                
        	rgbGen vertex
	}
}

gfx/misc/indicator_lf
{
	nomipmaps
	nopicmip
	{
		clampMap gfx/misc/indicator_lf.tga          
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA                
        	rgbGen vertex
	}
}
gfx/misc/indicator_rt
{
	nomipmaps
	nopicmip
	{
		clampMap gfx/misc/indicator_rt.tga          
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA                
        	rgbGen vertex
	}
}
gfx/misc/indicator_fw
{
	nomipmaps
	nopicmip
	{
		clampMap gfx/misc/indicator_fw.tga          
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA                
        	rgbGen vertex
	}
}
gfx/misc/indicator_bk
{
	nomipmaps
	nopicmip
	{
		clampMap gfx/misc/indicator_bk.tga          
		blendFunc GL_SRC_ALPHA GL_ONE_MINUS_SRC_ALPHA                
        	rgbGen vertex
	}
}
