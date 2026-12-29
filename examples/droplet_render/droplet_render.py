"""droplet_render - two equal-volume drops on a glass slide (θ = 35° vs 115°), studio light.
Render: figcall render droplet_render [--draft]"""
import bpy  # noqa: F401  (marks this as a Blender script for figcall)

from figkit import blender as fb

VOL = 60.0                      # mm³, same for both drops
SLIDE = (76, 26, 1.2)           # microscope slide, mm

fb.reset()
fb.scene(width_mm=89, height_mm=45, samples=256)
fb.backdrop(mat=fb.gradient_matte("#E4EAF0", "#3E4A56", z0=1, z1=12))
fb.slab("slide", SLIDE, location=(0, 0, SLIDE[2]), mat=fb.glass(), bevel=0.15)   # top face z=1.2, bottom on floor

for i, theta in enumerate((35, 115)):
    fb.droplet(f"drop-{theta}", theta=theta, volume=VOL, base=(-15 + 30 * i, 0, SLIDE[2]),
               mat=fb.water(fb.hex_rgb("#DDEBF7")))

fb.camera((0, -125, 16), look_at=(0, 0, 3.0), lens=100)
fb.studio_lights(target=(0, 0, 2), key=0.45, fill=0.12, rim=0.6)
fb.render("droplet_render")
