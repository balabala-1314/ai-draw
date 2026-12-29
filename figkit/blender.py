"""Helpers for Blender scripts (runs inside Blender's Python; data API + bmesh only, no bpy.ops / selection state).

    import bpy
    from figkit import blender as fb
    fb.reset()
    sc = fb.scene(width_mm=89, height_mm=55)          # print size -> pixels at 600 dpi (draft: 150 dpi, few samples)
    fb.backdrop()
    fb.slab("glass-slide", (60, 30, 2), mat=fb.glass())
    fb.droplet("drop", theta=115, volume=220, base=(0, 0, 2), mat=fb.water())
    fb.camera((0, -120, 45), look_at=(0, 0, 4), lens=85)
    fb.studio_lights()
    fb.render("fig4_droplet")                          # fig4_droplet.png + .blend + .build.json

Units: Blender units = mm. Lessons baked in (found on the user's Blender 5.x): a droplet's bottom face is
Transparent BSDF and sits exactly on the surface (an air gap draws a black ring, overlap refracts wrongly);
Principled BSDF socket names differ across versions; GPU chosen automatically (OptiX > CUDA > HIP > CPU).
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Vector

DRAFT = os.environ.get("FIGKIT_DRAFT") == "1"


# ---- scene -------------------------------------------------------------------------------------
def reset():
    """Empty the file by deleting data blocks (works from the UI and from the command line)."""
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.lights,
                 bpy.data.cameras, bpy.data.worlds, bpy.data.images, bpy.data.curves):
        for block in list(coll):
            coll.remove(block)


def gpu(scene):
    """Use the best GPU backend available; returns the backend name or 'CPU'."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        scene.cycles.device = "CPU"
        return "CPU"
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return kind
    scene.cycles.device = "CPU"
    return "CPU"


def scene(width_mm=89, height_mm=60, dpi=600, samples=256, transparent=False, background=(1, 1, 1),
          world_strength=0.4, exposure=0.0):
    """Cycles scene sized for print. `transparent` = alpha background (to place the render over an SVG)."""
    sc = bpy.context.scene
    if DRAFT:
        dpi, samples = 150, 32
    sc.render.engine = "CYCLES"
    sc.render.resolution_x = round(width_mm / 25.4 * dpi)
    sc.render.resolution_y = round(height_mm / 25.4 * dpi)
    sc.render.resolution_percentage = 100
    sc.render.pixel_aspect_x = sc.render.pixel_aspect_y = 1
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = "MILLIMETERS"
    c = sc.cycles
    c.samples = samples
    c.use_adaptive_sampling = True
    c.use_denoising = True
    c.max_bounces = 16
    c.transmission_bounces = 16
    c.glossy_bounces = 8
    c.transparent_max_bounces = 16
    c.caustics_reflective = True
    c.caustics_refractive = True
    c.blur_glossy = 0.5
    backend = gpu(sc)
    try:
        c.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
    except TypeError:
        pass
    sc.view_settings.view_transform = "Standard"     # colours as specified (AgX desaturates the palette)
    sc.view_settings.exposure = exposure
    try:
        sc.view_settings.look = "None"
    except TypeError:
        pass
    w = bpy.data.worlds.new("world")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*background, 1)
    bg.inputs["Strength"].default_value = world_strength
    sc.world = w
    sc["figkit"] = {"width_mm": width_mm, "height_mm": height_mm, "dpi": dpi, "backend": backend}
    return sc


def _link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---- materials ------------------------------------------------------------------------------------
def _set(node, names, value):
    """Set the first existing input of `names` (socket names changed between Blender 3.x / 4.x / 5.x)."""
    for n in names if isinstance(names, (list, tuple)) else [names]:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return True
    return False


def principled(name, color=(0.8, 0.8, 0.8), roughness=0.4, metallic=0.0, transmission=0.0, ior=1.45,
               alpha=1.0, coat=0.0, emission=None):
    """Principled BSDF material; color = linear RGB (use hex_rgb('#...'))."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    _set(b, "Base Color", (*color, 1))
    _set(b, "Roughness", roughness)
    _set(b, "Metallic", metallic)
    _set(b, ["Transmission Weight", "Transmission"], transmission)
    _set(b, "IOR", ior)
    _set(b, "Alpha", alpha)
    _set(b, ["Coat Weight", "Clearcoat"], coat)
    if emission:
        _set(b, ["Emission Color", "Emission"], (*emission, 1))
        _set(b, "Emission Strength", 1.0)
    return m


def glass(color=(0.96, 0.98, 1.0), ior=1.46, roughness=0.0):
    """Clear glass material."""
    return principled("glass", color, roughness=roughness, transmission=1.0, ior=ior)


def water(color=(0.92, 0.96, 1.0), ior=1.333):
    """Water material (ior 1.333)."""
    return principled("water", color, roughness=0.0, transmission=1.0, ior=ior)


def matte(color=(0.85, 0.86, 0.88), roughness=0.6, name="matte"):
    """Diffuse material."""
    return principled(name, color, roughness=roughness)


def transparent(name="transparent"):
    """Fully transparent material (the object renders invisible)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(tr.outputs[0], out.inputs["Surface"])
    return m


def hex_rgb(h):
    """'#3F6E9A' -> linear RGB tuple (so Blender colours match the SVG palette)."""
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


# ---- geometry ----------------------------------------------------------------------------------------
def _mesh_obj(name, bm, mats, smooth=False, location=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    return _link(ob)


def slab(name, size, location=(0, 0, 0), mat=None, bevel=0.0):
    """Box with its TOP face at location.z (so things placed at z sit on it). size = (x, y, thickness) in mm."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, 0, -size[2] / 2)), verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=3, affect="EDGES")
    return _mesh_obj(name, bm, [mat or matte()], location=location)


def cap_size(theta_deg, volume):
    """Spherical cap with contact angle θ and volume (mm³) -> (contact radius a, height h, sphere radius R)."""
    t = math.radians(theta_deg)
    c = math.cos(t)
    R = (3 * volume / (math.pi * (2 - 3 * c + c ** 3))) ** (1 / 3)
    return R * math.sin(t), R * (1 - c), R


def droplet(name, theta=90, volume=None, radius=None, base=(0, 0, 0), mat=None, rings=48, segments=96):
    """Sessile drop (spherical cap) with contact angle theta. Closed mesh; its flat bottom uses a transparent material
    and lies exactly on z = base.z. Give `volume` (mm³; keeps several drops comparable) or contact `radius` (mm)."""
    t = math.radians(theta)
    if volume is not None:
        a, h, R = cap_size(theta, volume)
    else:
        a = radius or 5
        R = a / math.sin(t)
        h = R * (1 - math.cos(t))
    zc = h - R                                    # sphere centre relative to the base plane
    bm = bmesh.new()
    top = bm.verts.new((0, 0, h))
    prev = None
    rings_v = []
    for i in range(1, rings + 1):
        phi = t * i / rings
        ring = [bm.verts.new((R * math.sin(phi) * math.cos(2 * math.pi * k / segments),
                              R * math.sin(phi) * math.sin(2 * math.pi * k / segments),
                              zc + R * math.cos(phi))) for k in range(segments)]
        if i == rings:                             # snap the contact line exactly onto the plane
            for v in ring:
                v.co.z = 0.0
        rings_v.append(ring)
        if prev is None:
            for k in range(segments):
                bm.faces.new((top, ring[k], ring[(k + 1) % segments]))
        else:
            for k in range(segments):
                bm.faces.new((prev[k], ring[k], ring[(k + 1) % segments], prev[(k + 1) % segments]))
        prev = ring
    bottom = bm.faces.new(list(reversed(rings_v[-1])))
    bottom.material_index = 1
    bm.normal_update()
    ob = _mesh_obj(name, bm, [mat or water(), transparent(name + "-bottom")], smooth=True, location=base)
    ob["contact_angle"] = theta
    ob["contact_radius_mm"] = round(a, 3)
    ob["height_mm"] = round(h, 3)
    return ob


def sphere(name, r, location=(0, 0, 0), mat=None, segments=64, rings=32):
    """UV sphere, radius / location in mm."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=r)
    return _mesh_obj(name, bm, [mat or matte()], smooth=True, location=location)


def gradient_matte(bottom="#E6EBF0", top="#4B5A6B", z0=0.0, z1=120.0, roughness=0.85, name="gradient"):
    """Matte whose colour runs from `bottom` (at z0) to `top` (at z1) in object space — a studio backdrop that
    is light under the subject and dark behind it, so glass and water edges read."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    _set(b, "Roughness", roughness)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = z0
    mr.inputs["From Max"].default_value = z1
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*hex_rgb(bottom), 1)
    ramp.color_ramp.elements[1].color = (*hex_rgb(top), 1)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def backdrop(size=400, height=200, radius=60, mat=None, y_back=80):
    """Seamless studio sweep (floor curving up into a wall behind the subject), floor at z=0."""
    bm = bmesh.new()
    prof = [(-size, 0.0)]
    prof += [(y_back - radius + radius * math.sin(math.pi / 2 * k / 12),
              radius - radius * math.cos(math.pi / 2 * k / 12)) for k in range(13)]
    prof += [(y_back, height)]
    left = [bm.verts.new((-size / 2, y, z)) for y, z in prof]
    right = [bm.verts.new((size / 2, y, z)) for y, z in prof]
    for i in range(len(prof) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    bm.normal_update()
    return _mesh_obj("backdrop", bm, [mat or matte((0.92, 0.93, 0.95), 0.8, "backdrop")], smooth=True,
                     location=(0, 0, -0.01))


# ---- camera & light -------------------------------------------------------------------------------------
def camera(location, look_at=(0, 0, 0), lens=85, ortho_scale=None, dof_mm=None, fstop=4.0):
    """Perspective camera (lens in mm) or orthographic (ortho_scale = visible width in mm)."""
    cam = bpy.data.cameras.new("camera")
    cam.clip_start, cam.clip_end = 1, 5000
    if ortho_scale:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho_scale
    else:
        cam.lens = lens
    if dof_mm:
        cam.dof.use_dof = True
        cam.dof.focus_distance = dof_mm               # scene units are mm
        cam.dof.aperture_fstop = fstop
    ob = _link(bpy.data.objects.new("camera", cam))
    ob.location = location
    d = Vector(look_at) - Vector(location)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.to_track_quat("-Z", "Y")
    bpy.context.scene.camera = ob
    return ob


def area_light(name, location, look_at=(0, 0, 0), strength=1.0, size=80, color=(1, 1, 1)):
    """Soft box. Cycles treats 1 unit as 1 m for light falloff, and our units are mm, so the wattage is scaled by
    the distance² to the target: `strength` 1 ≈ a well-exposed key light whatever the distance."""
    li = bpy.data.lights.new(name, "AREA")
    dist = (Vector(location) - Vector(look_at)).length
    li.energy = strength * 12.0 * dist * dist
    li.size = size
    li.color = color
    ob = _link(bpy.data.objects.new(name, li))
    ob.location = location
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (Vector(look_at) - Vector(location)).to_track_quat("-Z", "Y")
    return ob


def studio_lights(target=(0, 0, 0), scale=1.0, key=0.3, fill=0.1, rim=0.45):
    """Key (front-left, above), fill (front-right), rim (behind, makes glass and water edges read)."""
    tx, ty, tz = target
    s = scale
    area_light("key", (tx - 90 * s, ty - 90 * s, tz + 140 * s), target, strength=key, size=120 * s)
    area_light("fill", (tx + 120 * s, ty - 60 * s, tz + 60 * s), target, strength=fill, size=150 * s)
    area_light("rim", (tx + 20 * s, ty + 120 * s, tz + 90 * s), target, strength=rim, size=80 * s)


# ---- output ------------------------------------------------------------------------------------------------
def render(name, outdir=".", save_blend=True):
    """Render to <name>.png, save <name>.blend (editable scene) and <name>.build.json (print size for checks)."""
    sc = bpy.context.scene
    os.makedirs(outdir, exist_ok=True)
    png = os.path.abspath(os.path.join(outdir, name + ".png"))
    sc.render.filepath = png
    bpy.ops.render.render(write_still=True)       # the one operator used: rendering needs no selection
    if save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(outdir, name + ".blend")),
                                    check_existing=False)
    info = dict(sc.get("figkit", {}))
    with open(os.path.join(outdir, name + ".build.json"), "w", encoding="utf-8") as f:
        json.dump({"name": name, "size_mm": [info.get("width_mm"), info.get("height_mm")],
                   "blender": bpy.app.version_string, "backend": info.get("backend"), "draft": DRAFT,
                   "samples": sc.cycles.samples,
                   "pixels": [sc.render.resolution_x, sc.render.resolution_y]}, f, indent=1)
    return png
