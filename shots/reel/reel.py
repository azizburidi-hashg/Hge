"""Reel insert: a dusk city street lined with unfinished concrete skeleton buildings ("عماير عظم").
Vertical 1080x1920. Two modes on the same set:
  --arg mode=skeleton  camera walks down the street past the bare skeletons (columns, slabs, rebar, no walls)
  --arg mode=finish    the hero building on the left finishes itself floor by floor and its windows light up
Everything is primitives; no downloaded models.
"""
import math
import random

import bpy
import blender_kit as kit

a = kit.args()
MODE = a.get("mode", "skeleton", str)
end = a.frames
random.seed(4)

kit.setup(world="#0a0f22", look="Medium High Contrast", motion_blur=0.0, exposure=0.2)

CONC, CONC_D, REBAR = "#8f8a82", "#5f5b55", "#6b3b26"
conc = kit.matte(CONC, 0.9, "Concrete")
conc_d = kit.matte(CONC_D, 0.95, "ConcreteDark")
rebar = kit.metal(REBAR, 0.6, "Rebar")
asphalt = kit.matte("#16181c", 0.6, "Asphalt")
walk = kit.matte("#3a3a3c", 0.8, "Sidewalk")
facade = kit.matte("#d9d2c4", 0.55, "Facade")
glassm = kit.emission("#ffc27a", 0.0, "WindowGlow")

_cube = None


def box(name, size, loc, mat):
    """Box from one shared cube mesh (cheap): size is edge lengths, loc the centre."""
    global _cube
    if _cube is None:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        tmp = bpy.context.object
        _cube = tmp.data
        _cube.materials.clear()
        bpy.data.objects.remove(tmp)
    ob = bpy.data.objects.new(name, _cube)
    bpy.context.collection.objects.link(ob)
    ob.scale = size
    ob.location = loc
    if len(ob.material_slots) == 0:
        ob.data.materials.append(None)
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = mat
    return ob


# ---------------------------------------------------------------- street: road along +Y, sidewalks either side
box("Road", (9, 200, 0.1), (0, 80, -0.05), asphalt)
lane = kit.emission("#c9c2a8", 0.6, "Lane")
for s in (-1, 1):
    box(f"Walk{s}", (4, 200, 0.25), (s * 6.5, 80, 0.07), walk)
for k in range(0, 200, 6):
    box(f"Line{k}", (0.15, 3, 0.02), (0, k, 0.01), lane)


def skeleton(tag, x0, y0, nx, ny, floors, bay=4.0, h=3.3, finished=0):
    """Concrete frame: columns on an nx*ny grid, a slab per floor, rebar sticking up from the top columns."""
    parts = {"slabs": [], "cols": []}
    w, d = (nx - 1) * bay, (ny - 1) * bay
    for fl in range(floors):
        z = fl * h
        parts["slabs"].append(box(f"{tag}S{fl}", (w + 0.8, d + 0.8, 0.28), (x0, y0, z + 0.14 + 0.25), conc))
        for i in range(nx):
            for j in range(ny):
                parts["cols"].append(box(f"{tag}C{fl}{i}{j}", (0.45, 0.45, h - 0.28),
                                         (x0 - w / 2 + i * bay, y0 - d / 2 + j * bay, z + 0.25 + 0.28 + (h - 0.28) / 2), conc_d))
    top = floors * h + 0.39
    box(f"{tag}Roof", (w + 0.8, d + 0.8, 0.28), (x0, y0, top - 0.14 + 0.14), conc)
    for i in range(nx):
        for j in range(ny):
            for r in range(2):
                hh = random.uniform(0.6, 1.4)
                box(f"{tag}R{i}{j}{r}", (0.03, 0.03, hh),
                    (x0 - w / 2 + i * bay + random.uniform(-0.15, 0.15), y0 - d / 2 + j * bay + random.uniform(-0.15, 0.15),
                     top + hh / 2), rebar)
    return parts, (w, d, h, floors)


# ---------------------------------------------------------------- the buildings
HERO_X, HERO_Y = -11.5, 26.0
hero, (hw, hd, hh, hf) = skeleton("H", HERO_X, HERO_Y, 3, 4, 7)
blocks = [(-11.5, 46, 3, 3, 5), (-11.5, 64, 3, 4, 8), (-11.5, 86, 3, 3, 4),
          (12.0, 18, 3, 3, 6), (12.0, 36, 3, 4, 4), (12.0, 56, 3, 3, 7), (12.0, 78, 3, 3, 5)]
for n, (x, y, nx, ny, fl) in enumerate(blocks):
    skeleton(f"B{n}", x, y, nx, ny, fl)

# far skyline: dark finished towers so the street has an end
for k in range(9):
    hgt = random.uniform(18, 45)
    box(f"Far{k}", (random.uniform(6, 12), 8, hgt), (-40 + k * 10, 150 + random.uniform(-10, 10), hgt / 2),
        kit.matte("#0e1320", 0.8, "Far"))

# ---------------------------------------------------------------- the hero finishing itself (mode=finish)
if MODE == "finish":
    t0, t1 = kit.f(0.3), kit.f(2.6)
    for fl in range(hf):
        z = fl * hh + 0.53
        fa = int(t0 + (t1 - t0) * fl / hf)
        fb = fa + 8
        for side in ("front", "street"):
            if side == "front":
                size, loc = (hw + 0.9, 0.25, hh - 0.3), (HERO_X, HERO_Y - hd / 2 - 0.45, z + (hh - 0.3) / 2)
            else:
                size, loc = (0.25, hd + 0.9, hh - 0.3), (HERO_X + hw / 2 + 0.45, HERO_Y, z + (hh - 0.3) / 2)
            p = box(f"F{side}{fl}", size, loc, facade)
            kit.key(p, "scale", [(1, (size[0], size[1], 0.001)), (fa, (size[0], size[1], 0.001)), (fb, size, "out")])
            kit.key(p, "location", [(1, (loc[0], loc[1], z)), (fa, (loc[0], loc[1], z)), (fb, loc, "out")])
            # windows: a row of glowing panes per floor, front and street side
            n = 4 if side == "front" else 5
            for k in range(n):
                if side == "front":
                    wl = (HERO_X - hw / 2 + (k + 0.5) * (hw + 0.9) / n - 0.45, HERO_Y - hd / 2 - 0.6, z + hh * 0.48)
                    ws = (1.3, 0.05, 1.5)
                else:
                    wl = (HERO_X + hw / 2 + 0.6, HERO_Y - hd / 2 + (k + 0.5) * (hd + 0.9) / n - 0.45, z + hh * 0.48)
                    ws = (0.05, 1.5, 1.5)
                g = box(f"W{side}{fl}{k}", ws, wl, kit.emission("#ffc98a", 4.0, f"Win{side}{fl}{k}"))
                on = fb + random.randint(4, 30)
                kit.key(g, "scale", [(1, (0.001, 0.001, 0.001)), (on, (0.001, 0.001, 0.001)), (on + 3, ws, "out")])

# ---------------------------------------------------------------- light: low warm sun behind the street, cool sky fill, street lamps
sun = kit.light("SUN", (20, 160, 30), (0, 0, 0), 2.2, "#ffb070")
sun.data.angle = math.radians(2)
fill = kit.light("SUN", (-30, -60, 40), (0, 30, 0), 0.6, "#7f9cc8", name="Fill")
for k, y in enumerate(range(8, 100, 16)):
    for s in (-1, 1):
        box(f"Pole{s}{k}", (0.12, 0.12, 6), (s * 5.2, y, 3), conc_d)
        box(f"Lamp{s}{k}", (0.6, 0.25, 0.12), (s * 4.8, y, 6), kit.emission("#ffd9a0", 6, "Lamp"))
for ob in bpy.data.objects:
    if ob.type == "LIGHT":
        try:
            ob.data.use_shadow_jitter = False
        except Exception:
            pass

# sky: a big gradient-ish backdrop (warm low, deep blue high) behind the far end
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 190, 200))
sky = bpy.context.object
sky.scale = (3000, 500, 1)
sky.rotation_euler = kit.rot(90, 0, 0)
sm = bpy.data.materials.new("Sky")
sm.use_nodes = True
nt = sm.node_tree
for nd in list(nt.nodes):
    nt.nodes.remove(nd)
out = nt.nodes.new("ShaderNodeOutputMaterial")
em = nt.nodes.new("ShaderNodeEmission")
ramp = nt.nodes.new("ShaderNodeValToRGB")
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Y"], ramp.inputs[0])
ramp.color_ramp.elements[0].position = 0.36
ramp.color_ramp.elements[0].color = (1.0, 0.42, 0.16, 1)
ramp.color_ramp.elements[1].position = 0.52
ramp.color_ramp.elements[1].color = (0.03, 0.05, 0.14, 1)
nt.links.new(ramp.outputs[0], em.inputs[0])
em.inputs[1].default_value = 1.6
nt.links.new(em.outputs[0], out.inputs[0])
sky.data.materials.append(sm)

kit.motes(30, center=(0, 22, 3), spread=(10, 20, 4), size=0.02, color="#ffd8a8", strength=2.0)

# ---------------------------------------------------------------- camera
if MODE == "skeleton":
    cam = kit.camera((1.0, -6, 1.7), (-3.0, 30, 7.5), lens=22)
    kit.key(cam, "location", [(1, (1.0, -6, 1.7)), (end, (0.2, 4, 2.4), "linear")])
else:
    cam = kit.camera((3.5, 4, 1.6), (HERO_X, HERO_Y, 11), lens=20)
    kit.key(cam, "location", [(1, (3.5, 4, 1.6)), (end, (3.0, 7.5, 1.9), "in_out")])
kit.shake(cam, 0.012, 40)
kit.post(bloom=0.35, vignette=0.45, grain=0.03)
