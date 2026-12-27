"""In This Town: "Gravity takes a lunch break" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, daytime).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_gravity.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 56 1040             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions; the last shot loops into the first)
    00.10-02.50  In this town, gravity takes a lunch break.
    02.85-05.80  Every day at noon, everybody floats. For one minute.
    06.10-08.40  You just hold on to something.
    08.80-11.20  My friend Jax held on to a chicken.
    11.55-14.10  Grandma says her knees haven't felt this good since high school.
    14.35-17.00  Then the breaks got longer. One minute. Ten minutes. An hour.
    17.30-20.10  The baker threw a loaf at me on Tuesday. It's still coming.
    20.35-23.10  So I went to complain. Turns out gravity is just a guy named Greg.
    23.35-25.90  He's worked here four billion years. Zero days off.
    26.10-28.90  We offered him a raise. He said that's literally the opposite of his job.
    29.10-31.40  So he quit. And he turned it off on the way out.
    31.60-34.30  The cows left first. They didn't even look back.
    34.60-37.60  Then the bakery. Then my house. I still pay rent on that.
    37.90-40.40  Grandma's in orbit now. She waves every ninety minutes.
    40.65-43.30  Somebody had to turn it back on. So I swam.
    43.60-45.20  And I pulled the lever.
    45.70-48.10  Everything came back. Kind of all at once.
    48.40-50.60  Including the bread.
    50.90-53.60  But if I let go, everybody floats. So this is my job now.
    53.90-56.00  Forever. Zero days off.
    56.40-58.90  Anyway, it's almost noon. And I brought a sandwich.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, END = 24, 1440                     # frames 0..1439 = 60.0 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_gravity.py", description="Build and render the short.")
    p.add_argument("--out", default="renders", help="output folder (default: ./renders)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples per pixel (default 96)")
    p.add_argument("--scale", type=int, default=100, help="resolution in percent of 1080x1920 (default 100)")
    p.add_argument("--preview", type=int, nargs="+", metavar="FRAME", help="render only these stills")
    p.add_argument("--start", type=int, default=0, help="first frame")
    p.add_argument("--end", type=int, default=END - 1, help="last frame")
    p.add_argument("--vo", help="voiceover audio file to put in the MP4")
    p.add_argument("--cpu", action="store_true", help="do not use the GPU")
    p.add_argument("--check", action="store_true", help="only check framing, render nothing")
    p.add_argument("--share", action="store_true", help="several Blender processes render into the same folder at once")
    p.add_argument("--save-blend", action="store_true", help="also save the scene as a .blend file")
    return p.parse_args(argv)


# ------------------------------------------------------------------------------------------------ textures (16 px)
def rng(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


def hexc(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def speckle(name, colors, n=16, weights=None):
    return np.array([hexc(c) for c in colors])[rng(name).choice(len(colors), (n, n), p=weights)]


def make_textures():
    """Every texture as an array [row from top, column, rgb] in sRGB."""
    t = {}
    t["grass_top"] = speckle("gt", ["4f8f3a", "5a9c40", "478433", "66a848"])
    t["dirt"] = speckle("d", ["6b4a30", "7a5638", "5d402a", "83603f"])
    g = t["dirt"].copy()
    for c, d in enumerate(rng("gs").integers(3, 6, 16)):
        g[:d, c] = t["grass_top"][:d, c]
    t["grass_side"] = g
    t["path"] = speckle("p", ["a08a63", "927c58", "ae9870", "857150"])
    t["leaves"] = speckle("l", ["2f6b35", "3a7d3d", "28592e", "4a8f45"])
    t["leaves_cool"] = speckle("l2", ["2a5b50", "336b5c", "234c44", "3f7d69"])
    t["leaves_pink"] = speckle("l3", ["d98cab", "e8a4bd", "c57496", "f2bdd0"])
    for name, a, b in (("oak", "b08850", "8e6a3c"), ("spruce", "7a5533", "5d3f26"), ("teal", "4f8f8c", "3a6e6d"),
                       ("cream", "d8c8a0", "b5a47e"), ("rose", "b5685c", "8f4d45")):
        p = speckle(name, [a, a, a, b]) * 0.5 + hexc(a) * 0.5
        p[3::4] = hexc(b) * 0.85
        for row in range(4):
            p[row * 4:row * 4 + 3, (row * 7 + 2) % 16] = hexc(b)
        t[name] = p
    t["log"] = speckle("log", ["5a4028", "4a3420", "664a30"])
    t["log"][:, ::4] *= 0.75
    for name, a, b in (("brick", "7f8490", "565b68"), ("darkbrick", "4d5266", "343848"), ("roof_red", "a8483c", "74302b"),
                       ("roof_blue", "44608f", "2c4167"), ("roof_green", "4b7a58", "31543c")):
        s = hexc(a) * (0.9 + 0.2 * rng(name).random((16, 16, 1)))
        s[7::8] = hexc(b)
        s[:8, 7], s[8:, 15] = hexc(b), hexc(b)
        t[name] = s
    t["cobble"] = speckle("c", ["7b7f86", "6a6e76", "8d9199", "585c64"])
    w = np.tile(hexc("8fc4e6"), (16, 16, 1)) * (0.88 + 0.12 * rng("w").random((16, 16, 1)))
    w[:7, 9:] = hexc("c4e6f7")
    w[[0, 15]] = w[:, [0, 15]] = hexc("4a3018")
    w[7:9] = w[:, 7:9] = hexc("5d3f22")
    t["window"] = w
    l = np.tile(hexc("ffce72"), (8, 8, 1))
    l[2:6, 2:6] = hexc("fff0bd")
    l[[0, 7]] = l[:, [0, 7]] = hexc("9c6a2a")
    t["lantern"] = l
    t["metal"] = speckle("me", ["6f7686", "666d7d", "79808f"])
    for name, c in (("gold", "ffc62e"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
                    ("wax", "efe6cf"), ("red", "d8433b"), ("cloud", "ffffff"), ("pinknose", "e8a0a0"), ("firefly", "fff6d8"), ("bread", "c98a45"), ("carrot", "ff7a22"), ("steam", "e8eef8"), ("petal", "f4d35e"), ("blade", "5a9c40")):
        t[name] = np.tile(hexc(c), (2, 2, 1))
    return t


def make_image(name, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(arr[::-1], 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


# (emission strength, roughness, metallic) for everything that is not plain matte
SPECIAL = {"window": (.12, .18, 0), "lantern": (1.2, .5, 0), "firefly": (.6, .5, 0), "gold": (.12, .3, .6), "metal": (0, .35, .5),
           "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


def make_material(name, img):
    emit, rough, metal = SPECIAL.get(name, (0, .85, 0))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.interpolation = img, "Closest"           # crisp pixels
    tint = nt.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "tint"
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Color"], mul.inputs[0])
    nt.links.new(tint.outputs["Color"], mul.inputs[1])
    nt.links.new(mul.outputs[0], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emit
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return m


# ------------------------------------------------------------------------------------- bevelled boxes (one builder)
# Face order: 0 -X, 1 +X, 2 -Y (front), 3 +Y, 4 -Z, 5 +Z
def box_template():
    signs = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    vid = {(a, s): a * 8 + i for a in range(3) for i, s in enumerate(signs)}
    own = np.repeat(np.arange(3), 8)
    vsign = np.array(signs * 3, float)

    def uvbit(face, s):
        x, y, z = (c > 0 for c in s)
        return {0: (not y, z), 1: (y, z), 2: (x, z), 3: (not x, z), 4: (x, not y), 5: (x, y)}[face]

    polys = []                                                          # (corners [(axis, sign)], owner face)
    for a in range(3):
        b, c = [i for i in range(3) if i != a]
        for s in (-1, 1):
            ring = []
            for sb, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v = [0, 0, 0]
                v[a], v[b], v[c] = s, sb, sc
                ring.append((a, tuple(v)))
            polys.append((ring, a * 2 + (s > 0)))
    for a, b in ((0, 1), (0, 2), (1, 2)):
        c = 3 - a - b
        for sa in (-1, 1):
            for sb in (-1, 1):
                lo, hi = [0, 0, 0], [0, 0, 0]
                lo[a], lo[b], lo[c], hi[a], hi[b], hi[c] = sa, sb, -1, sa, sb, 1
                lo, hi = tuple(lo), tuple(hi)
                polys.append(([(a, lo), (a, hi), (b, hi), (b, lo)], b * 2 + (sb > 0) if b == 2 else a * 2 + (sa > 0)))
    for s in signs:
        polys.append(([(0, s), (1, s), (2, s)], 4 + (s[2] > 0)))
    loops, owner, bits, sizes = [], [], [], []
    for ring, face in polys:
        p = [np.array(s) * np.where(np.arange(3) == a, 1, .8) for a, s in ring]
        if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), sum(p)) < 0:      # normals must point outwards
            ring = ring[::-1]
        sizes.append(len(ring))
        for a, s in ring:
            loops.append(vid[a, s])
            owner.append(face)
            bits.append(uvbit(face, s))
    return (vsign, own, np.array(loops), np.array(owner), np.array(bits, float), np.array(sizes),
            np.array([f for _, f in polys]))


def build_boxes(name, boxes, collection=None, jitter=0.0):
    """boxes: (center, size, materials, bevel, uv) with materials = name or 6 names, and
    uv = None (16 px per metre), "fit" (whole texture on every face) or 6 rects (u0, v0, u1, v1)."""
    vsign, own, loops, owner, bits, sizes, pface = TEMPLATE
    n = len(boxes)
    names = []
    midx = np.zeros((n, 6), int)
    rect = np.zeros((n, 6, 4))
    for i, (_, sz, mats, _, uv) in enumerate(boxes):
        mats = [mats] * 6 if isinstance(mats, str) else mats
        for f, mt in enumerate(mats):
            if mt not in names:
                names.append(mt)
            midx[i, f] = names.index(mt)
        if uv == "fit":
            rect[i] = (0, 0, 1, 1)
        elif uv is None:
            for f in range(6):
                a = f // 2
                rect[i, f, 2:] = (sz[1] if a == 0 else sz[0]), (sz[1] if a == 2 else sz[2])
        else:
            rect[i] = uv
    centers = np.array([b[0] for b in boxes], float)
    half = np.array([b[1] for b in boxes], float) / 2
    bev = np.array([b[3] for b in boxes], float)
    inset = (np.arange(3)[None, :] != own[:, None]).astype(float)
    verts = centers[:, None] + vsign[None] * (half[:, None] - bev[:, None, None] * inset[None])
    r = rect[:, owner]
    uvs = np.stack([r[..., 0] + (r[..., 2] - r[..., 0]) * bits[None, :, 0],
                    r[..., 1] + (r[..., 3] - r[..., 1]) * bits[None, :, 1]], -1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 24)
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    nl = len(loops)
    me.loops.add(n * nl)
    me.loops.foreach_set("vertex_index", (loops[None] + np.arange(n)[:, None] * 24).astype(np.int32).ravel())
    me.polygons.add(n * len(sizes))
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    me.polygons.foreach_set("loop_start", (starts[None] + np.arange(n)[:, None] * nl).astype(np.int32).ravel())
    for nm in names:
        me.materials.append(MATS[nm])
    me.polygons.foreach_set("material_index", midx[:, pface].astype(np.int32).ravel())
    # tiny inset so 'Closest' never picks the neighbouring texel on an edge
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uvs.astype(np.float32).ravel())
    tint = np.ones((n, nl, 4), np.float32)
    if jitter:
        tint[..., :3] = (1 + jitter * (rng(name).random((n, 1, 1)) * 2 - 1))
    me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER").data.foreach_set("color", tint.ravel())
    me.update(calc_edges=True)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


# --------------------------------------------------------------------------------------------- the town (1 block = 1 m)
BLOCK = {"grass": ["grass_side"] * 4 + ["dirt", "grass_top"]}
PLOTS = {"mine": (0, 6), "bakery": (7.5, 9.5), "h1": (-14.5, 8), "jax": (-7.4, 9.5), "h4": (15, 9.5), "b1": (-12, 19),
         "b2": (-4.6, 19), "b3": (10, 19), "b4": (17.5, 19)}
EDGE = (-44, 44, -34, 83)                                   # first and last block of the ground: x, x, y, y


class Town:
    def __init__(self):
        self.v, self.props = {}, []
        self.r = random.Random(7)

    def prop(self, c, s, mat, bevel=.012, uv=None):
        self.props.append((c, s, mat, bevel, uv))

    def lantern(self, x, y, z):
        self.prop((x, y, z), (.34, .34, .40), "lantern", .03, "fit")
        self.prop((x, y, z + .24), (.42, .42, .08), "black")
        self.prop((x, y, z - .23), (.42, .42, .06), "black")

    def lamp_post(self, x, y, arm=0):
        self.prop((x, y, 1.45), (.2, .2, 2.9), "log")
        self.prop((x, y, .12), (.44, .44, .24), "cobble")
        self.prop((x + arm * .35, y, 2.95), (.95 if arm else .3, .16, .14), "log")
        self.lantern(x + arm * .7, y, 2.55 if arm else 3.25)

    def tree(self, x, y, z, kind="leaves", h=4):
        for k in range(h):
            self.v[x, y, z + k] = "log"
        for dz, r in ((-2, 2), (-1, 2), (0, 1), (1, 1)):
            for i in range(-r, r + 1):
                for j in range(-r, r + 1):
                    if abs(i) == r and abs(j) == r and (dz == 1 or self.r.random() < .5):
                        continue
                    self.v.setdefault((x + i, y + j, z + h + dz), kind)

    def spruce(self, x, y, z):
        for k in range(7):
            self.v[x, y, z + k] = "log"
        for k, r in enumerate((3, 2, 3, 2, 1, 1, 0)):
            for i in range(-r, r + 1):
                for j in range(-r, r + 1):
                    if abs(i) + abs(j) <= r + (r > 1):
                        self.v.setdefault((x + i, y + j, z + 2 + k), "leaves_cool")


def build_town():
    t = Town()
    r = t.r
    height = {}
    x0, x1, y0, y1 = EDGE
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            far = max(0, max(abs(x) - 27, y - 36))
            wave = 1.6 * math.sin(x * .23 + 1) * math.cos(y * .19) + 1.2 * math.sin((x + y) * .13)
            height[x, y] = max(0, min(8, int(far * .40 + (wave if far else 0))))
    plot = lambda x, y: any(abs(x + .5 - px) <= 3 and abs(y + .5 - py) <= 3 for px, py in PLOTS.values())
    road = lambda x, y: (-24 < x < 24 and -2 <= y <= 1) or (abs(x - 3) <= 1 and -20 < y < 30) or \
        any(abs(x + .5 - px) < 1 and 1 < y < py for px, py in PLOTS.values() if py < 12)
    for (x, y), h in height.items():
        low = min(height.get((x + dx, y + dy), -1) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        for z in range(min(low, h), h + 1):
            t.v[x, y, z - 1] = "grass" if z == h else "dirt"
        if road(x, y) and not plot(x, y):
            t.v[x, y, -1] = "path"
    for x, y, k in ((-10, 22, "leaves_pink"), (18, 13, "leaves"), (-19, 11, "leaves"),
                    (20, 2, "leaves_pink"), (-21, 3, "leaves"), (8, 23, "leaves"), (13, -10, "leaves")):
        t.tree(x, y, 0, k, 4 + (x % 2))
    taken = []
    for _ in range(1100):
        x, y = r.randint(-40, 40), r.randint(-31, 80)
        lane = abs(x) < 19 and y < -14                                       # keep the town visible from the front
        if len(taken) > 120 or lane or any(abs(x - a) < 5 and abs(y - b) < 5 for a, b in taken):
            continue
        if abs(x) > 25 or y > 30 or y < -18:
            (t.spruce if r.random() < .75 else t.tree)(x, y, height[x, y])
            taken.append((x, y))
    for x in range(-26, 27, 5):
        t.spruce(x + (x % 3), 33 + (x % 2) * 2, 0)
    for x, y, a in ((-3.6, 2.6, 1), (4.3, 4.6, 0), (11.2, 5.2, -1), (-10.8, 2.6, 1), (-1.2, 12.5, 1),
                       (6.6, 13, -1), (-18.5, 2.6, 1), (18.4, 2.6, -1), (11.4, -5, -1),
                       (-7.4, 21, 1), (7.4, 21, -1)):
        t.lamp_post(x, y, a)
    for fx in (-18, 10.6, 17.2):
        for k in range(2):
            t.prop((fx + k, 2.6, .5), (.2, .2, 1.0), "spruce")
            for z in (.45, .8):
                t.prop((fx + k + .5, 2.6, z), (.9, .09, .13), "spruce")
    for x, y, z, s in ((-3.2, 3.8, .4, .8), (-3.9, 3.4, .3, .6), (11.0, 4.2, .4, .8), (11.0, 4.1, 1.05, .5), (-10.9, 4.3, .4, .8),
                       (3.9, 10.6, .4, .8), (-17.9, 4.6, .35, .7)):
        t.prop((x, y, z), (s, s, s), "spruce", .03)
        t.prop((x, y, z), (s + .04, s * .16, s + .04), "log", .01)
    # the bakery's stall
    t.prop((7.4, 4.0, .45), (2.2, .7, .9), "oak")
    t.prop((7.4, 4.0, .93), (2.4, .85, .08), "spruce")
    for k in range(4):
        t.prop((6.6 + k * .42, 3.95, 1.05), (.34, .24, .18), "bread", .04)
    for _ in range(1500):
        x, y = r.uniform(-22, 24), r.uniform(-14, 27)
        cx, cy = math.floor(x), math.floor(y)
        if (cx, cy, 0) in t.v or road(cx, cy) or plot(cx, cy) or height.get((cx, cy), 1) or (y < 0 and r.random() < .6) \
                or (abs(x + 4) < 3 and abs(y + 5) < 2.6):
            continue
        if r.random() < .8:
            for dx, dy in ((0, 0), (.1, .06), (-.07, .09)):
                hh = r.uniform(.14, .34)
                t.prop((x + dx, y + dy, hh / 2), (.05, .05, hh), "blade", .004)
        else:
            t.prop((x, y, .15), (.04, .04, .3), "blade", .004)
            t.prop((x, y, .33), (.17, .17, .1), r.choice(["petal", "red", "white", "leaves_pink"]), .01)
    boxes = []
    for (x, y, z), k in t.v.items():
        if not all((x + dx, y + dy, z + dz) in t.v for dx, dy, dz in
                   ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))):      # skip blocks nobody can see
            boxes.append(((x + .5, y + .5, z + .5), (1, 1, 1), BLOCK.get(k, k), .014, "fit"))
    build_boxes("Town_blocks", boxes, jitter=.07)
    build_boxes("Town_props", t.props, jitter=.10)


def build_sky():
    """Noon: blue gradient, one hard warm sun behind the camera's shoulder, big square clouds."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Noon")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    tc, sep, ramp = (nt.nodes.new(n) for n in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Background"].inputs[0])
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0, (.50, .76, .98, 1)
    cr.elements[1].position, cr.elements[1].color = .8, (.035, .17, .62, 1)
    cr.elements.new(.14).color = (.24, .56, .95, 1)
    cr.elements.new(.40).color = (.085, .33, .84, 1)
    nt.nodes["Background"].inputs[1].default_value = .85
    r = random.Random(5)
    clouds = []
    for cx, cy, cz in [(-34, 95, 40), (6, 125, 58), (40, 105, 44), (-8, 80, 30), (62, 130, 62), (-70, 120, 56), (22, 70, 36), (-26, 60, 47),
                       (-50, 10, 50), (55, 20, 52), (0, -60, 60)]:
        for _ in range(7):
            clouds.append(((cx + r.uniform(-8, 8), cy + r.uniform(-4, 4), cz + r.uniform(-1.2, 1.2)),
                           (r.randint(5, 12), r.randint(4, 7), r.choice((2, 3, 4))), "cloud", .1, None))
    c = build_boxes("Clouds", clouds)
    keys(c, "location", 0, [(0, 0, "LINEAR"), (END, 7, "LINEAR")])
    d = bpy.data.lights.new("Sunlight", "SUN")
    d.energy, d.color, d.angle = 4.2, (1, .91, .76), .02
    ob = bpy.data.objects.new("Sunlight", d)
    ob.rotation_euler = (math.radians(46), 0, math.radians(-42))
    sc.collection.objects.link(ob)


# ---------------------------------------------------------------------------------------------------- key helpers
def fcurve(owner, path, index=0, group=""):
    if owner.animation_data is None:
        owner.animation_data_create()
    ad = owner.animation_data
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"{owner.name}_action")
    fc = ad.action.fcurves.find(path, index=index)
    return fc or ad.action.fcurves.new(path, index=index, action_group=group)


def keys(owner, path, index, pts, group=""):
    """pts: (frame, value, interpolation until the next key)."""
    fc = fcurve(owner, path, index, group)
    d = {f: (v, i) for f, v, i in pts}
    fr = sorted(d)
    fc.keyframe_points.add(len(fr))
    for kp, f in zip(fc.keyframe_points, fr):
        v, i = d[f]
        kp.co = (f, v)
        kp.interpolation = i
        kp.easing = "EASE_OUT" if i in ("BACK", "QUART", "BOUNCE") else "AUTO"
        kp.back = 2.2
        kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    fc.update()
    return fc


def keyvec(owner, path, pts):
    """pts: (frame, (x, y, z), interpolation)."""
    for a in range(3):
        keys(owner, path, a, [(f, v[a], i) for f, v, i in pts])


# ------------------------------------------------------------------------------------------------ Minecraft_Rig
# Bones: Root > Torso > Head, Arm.L, Arm.R; Root > Leg.L, Leg.R; small face bones under Head.
# All bones point up, so for every one: X = nod/swing, Y = turn, Z = tilt.
BONES = {"Root": (None, (0, 0, 0)), "Torso": ("Root", (0, 0, 12)), "Head": ("Torso", (0, 0, 24)),
         "Arm.L": ("Torso", (6, 0, 22.5)), "Arm.R": ("Torso", (-6, 0, 22.5)),
         "Leg.L": ("Root", (2, 0, 12)), "Leg.R": ("Root", (-2, 0, 12)),
         "Eye.L": ("Head", (2, -4, 28)), "Eye.R": ("Head", (-2, -4, 28)),
         "Pupil.L": ("Eye.L", (1.5, -4, 28)), "Pupil.R": ("Eye.R", (-1.5, -4, 28)),
         "Brow.L": ("Head", (2, -4, 30)), "Brow.R": ("Head", (-2, -4, 30)), "Mouth": ("Head", (0, -4, 25.6)),
         "Glasses": ("Head", (0, -4, 28))}
D = math.radians
# channel -> list of (bone, path, index, function)
CH = {"x": [("Root", "location", 0, float)], "z": [("Root", "location", 1, float)],
      "y": [("Root", "location", 2, lambda v: -v)], "yaw": [("Root", "rotation_euler", 1, D)],
      "pitch": [("Root", "rotation_euler", 0, D)], "roll": [("Root", "rotation_euler", 2, D)],
      "lean": [("Torso", "rotation_euler", 0, D)], "twist": [("Torso", "rotation_euler", 1, D)],
      "side": [("Torso", "rotation_euler", 2, D)],
      "head": [("Head", "scale", i, float) for i in range(3)], "nod": [("Head", "rotation_euler", 0, D)], "turn": [("Head", "rotation_euler", 1, D)],
      "tilt": [("Head", "rotation_euler", 2, D)],
      "armL": [("Arm.L", "rotation_euler", 0, lambda v: -D(v))], "armR": [("Arm.R", "rotation_euler", 0, lambda v: -D(v))],
      "outL": [("Arm.L", "rotation_euler", 2, D)], "outR": [("Arm.R", "rotation_euler", 2, lambda v: -D(v))],
      "legL": [("Leg.L", "rotation_euler", 0, lambda v: -D(v))], "legR": [("Leg.R", "rotation_euler", 0, lambda v: -D(v))],
      "eyes": [("Eye.L", "scale", 1, float), ("Eye.R", "scale", 1, float)],
      "look": [("Pupil.L", "location", 0, lambda v: v * PX), ("Pupil.R", "location", 0, lambda v: v * PX)],
      "brow": [("Brow.L", "location", 1, lambda v: v * PX), ("Brow.R", "location", 1, lambda v: v * PX)],
      "angry": [("Brow.L", "rotation_euler", 2, D), ("Brow.R", "rotation_euler", 2, lambda v: -D(v))],
      "mouthw": [("Mouth", "scale", 0, float)], "mouth": [("Mouth", "scale", 1, float)],
      "glasses": [("Glasses", "location", 1, lambda v: v * PX)]}
DEFAULT = {"eyes": 1.0, "mouthw": 1.0, "mouth": 0.35, "sq": 1.0, "head": 1.0}


def skin_boxes(look):
    """(bone, centre px, size px, colour or painter(face, col, row, w, h)) for one character."""
    s, top, leg, shoe, hair = (look[k] for k in ("skin", "top", "legs", "shoe", "hair"))
    trim = look.get("trim", top)

    def torso(f, i, j, w, h):
        if f == 2 and look.get("tie") and i in (3, 4):
            return look["tie"] if 0 < j < 8 else trim
        if f == 2 and look.get("tie") and i in (2, 5) and j < 5:
            return trim
        if f == 2 and look.get("pocket") and 7 <= j <= 9 and 1 < i < 6:
            return trim
        if j == h - 1 or (f == 2 and look.get("pocket") and j < 3 and i in (2, 5)):
            return trim
        return top

    def arm(f, i, j, w, h):
        return s if f == 4 or (f < 4 and j >= 9) else trim if f < 4 and j == 8 else top

    def leg_(f, i, j, w, h):
        return shoe if f == 4 or (f < 4 and j >= 10) else leg

    def head(f, i, j, w, h):
        if f == 5 or (f == 3 and j < 6) or (f in (0, 1) and (j < 2 or (j < 5 and (i > 4 if f == 1 else i < 3)))):
            return hair
        if f == 2 and (j < 1 or (j < 2 and i in (0, 1, 7))):
            return hair
        if f == 2 and j == 5 and i in (3, 4):
            return look["nose"]
        if f == 2 and look.get("blush") and j == 5 and i in (0, 7):
            return look["blush"]
        return s

    b = [("Head", (0, 0, 28), (8, 8, 8), head), ("Torso", (0, 0, 18), (8, 4, 12), torso),
         ("Arm.L", (6, 0, 18), (4, 4, 12), arm), ("Arm.R", (-6, 0, 18), (4, 4, 12), arm),
         ("Leg.L", (2, 0, 6), (4, 4, 12), leg_), ("Leg.R", (-2, 0, 6), (4, 4, 12), leg_)]
    for side, x in (("L", 1), ("R", -1)):
        b += [("Eye." + side, (x * 2, -4.02, 28), (2, .24, 2), "f7f7f2"),
              ("Pupil." + side, (x * 1.5, -4.10, 28), (1, .24, 2), look["eye"]),
              ("Brow." + side, (x * 2, -4.10, 29.6), (2.3, .34, .6), look["brow"])]
    b += [("Mouth", (0, -4.02, 25.6), (3, .22, 1.6), "4a1c22"), ("Mouth", (0, -4.08, 26.2), (2.4, .22, .4), "f7f2ea")]
    if look.get("quiff"):
        b += [("Head", (0, -.2, 32.5), (8.6, 8.6, 1.4), hair), ("Head", (1.5, -2.4, 33.8), (4, 3, 1.4), hair),
              ("Head", (0, 4.2, 29.8), (8.6, 1, 5), hair)]
    if look.get("hood"):
        b += [("Torso", (0, 2.6, 22.6), (7, 2, 3.2), trim)]
    if look.get("toque"):
        b += [("Head", (0, 0, 33), (8.8, 8.8, 2), "f3efe6"), ("Head", (0, 0, 36), (10, 10, 4.4), "fbf8f1")]
    if look.get("tache"):
        b += [("Head", (1.6, -4.2, 26.75), (2.6, .5, .8), hair), ("Head", (-1.6, -4.2, 26.75), (2.6, .5, .8), hair)]
    if look.get("bun"):
        b += [("Head", (0, 0, 32.6), (8.6, 8.6, 1.4), hair), ("Head", (0, 1.4, 35), (4.4, 4.4, 3.6), hair), ("Head", (0, 4.2, 28.6), (8.6, 1, 7), hair)]
    if look.get("specs"):
        for x in (2, -2):
            b += [("Glasses", (x + dx, -4.55, 28 + dz), (w, .25, h), "ffc62e") for dx, dz, w, h in
                  ((0, 1.35, 3.1, .4), (0, -1.35, 3.1, .4), (1.4, 0, .4, 2.8), (-1.4, 0, .4, 2.8))]
    return b


class Actor:
    def __init__(self, name, look, pos, yaw=0, size=1.0):
        self.name, self.size = name, size
        self.k, self.cur = {}, {}
        self._build(name, look)
        self.put(0, x=pos[0], y=pos[1], z=pos[2] if len(pos) > 2 else 0, yaw=yaw, sq=1)

    def _build(self, name, look):
        sc = bpy.context.scene
        arm = bpy.data.armatures.new(name)
        rig = self.rig = bpy.data.objects.new(name, arm)
        sc.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for bn, (par, h) in BONES.items():
            eb = arm.edit_bones.new(bn)
            eb.head = Vector(h) * PX
            eb.tail = eb.head + Vector((0, 0, .25 if bn in ("Root", "Torso", "Head") else .12))
            eb.align_roll(Vector((0, -1, 0)))
            if par:
                eb.parent = arm.edit_bones[par]
        bpy.ops.object.mode_set(mode="OBJECT")
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
        # one pixel atlas per character
        W = 128
        atlas = np.zeros((W, W, 3))
        x = y = shelf = 0
        boxes, groups = [], []
        noise = rng(name)
        for bone, c, s, paint in skin_boxes(look):
            rects = []
            for f in range(6):
                a = f // 2
                w = max(1, round(s[1] if a == 0 else s[0]))
                h = max(1, round(s[1] if a == 2 else s[2]))
                if x + w > W:
                    x, y, shelf = 0, y + shelf, 0
                shelf = max(shelf, h)
                for j in range(h):
                    for i in range(w):
                        col = paint if isinstance(paint, str) else paint(f, i, j, w, h)
                        atlas[y + j, x + i] = hexc(col) * (noise.uniform(.93, 1.04) if not isinstance(paint, str) else 1)
                rects.append(((x + .02) / W, 1 - (y + h - .02) / W, (x + w - .02) / W, 1 - (y + .02) / W))
                x += w
            assert y + shelf <= W, "atlas full"
            bevel = .010 if min(s) >= 1 else .002
            boxes.append((Vector(c) * PX, Vector(s) * PX, "skin_" + name, bevel, rects))
            groups.append(bone)
        MATS["skin_" + name] = make_material("skin_" + name, make_image("skin_" + name, atlas))
        body = self.body = build_boxes(name + "_mesh", boxes)
        for i, bone in enumerate(groups):
            g = body.vertex_groups.get(bone) or body.vertex_groups.new(name=bone)
            g.add(list(range(i * 24, i * 24 + 24)), 1, "REPLACE")
        body.parent = rig
        body.modifiers.new("Rig", "ARMATURE").object = rig

    # --- posing: values are held until the next key, so every move has a clear start and end
    def value(self, ch):
        return self.cur.get(ch, DEFAULT.get(ch, 0.0))

    def targets(self, ch):
        """What a channel drives: (object, data path, index, function, group)."""
        return [(self.rig, f'pose.bones["{b}"].{p}', i, fn, b) for b, p, i, fn in CH[ch]]

    def sway(self):
        return [(self.rig, f'pose.bones["{b}"].rotation_euler', i, amp, per) for b, i, amp, per in
                (("Torso", 0, 1.3, 44), ("Head", 2, 1.7, 61), ("Arm.L", 2, 2.2, 47), ("Arm.R", 2, 2.2, 53))]

    def put(self, f, **ch):
        """Jump to values at frame f (used on cuts)."""
        for c, v in ch.items():
            pts = self.k[c] = [k for k in self.k.get(c, []) if k[0] < f]
            if pts and pts[-1][0] == f - 1:                             # a move cut off by the camera cut
                pts[-1] = (f - 1, pts[-1][1], "CONSTANT")
            elif pts:
                pts.append((f - 1, self.value(c), "CONSTANT"))
            pts.append((f, v, "CONSTANT"))
            self.cur[c] = v

    def to(self, f0, f1, ease="BACK", **ch):
        """Move from the current values at f0 to new values at f1. BACK = snappy with overshoot."""
        for c, v in ch.items():
            pts = self.k.setdefault(c, [])
            if pts and pts[-1][0] >= f0:
                f0c = pts[-1][0]
                pts[-1] = (f0c, pts[-1][1], ease)
            else:
                pts.append((f0, self.value(c), ease))
            pts.append((max(f1, pts[-1][0] + 2), v, "CONSTANT"))
            self.cur[c] = v

    def jump(self, f0, f1, height=.45, squash=.82):
        """Crouch, stretch, hang, land, settle."""
        z, mid = self.value("z"), (f0 + f1) // 2
        self.to(f0 - 3, f0, "SINE", sq=squash)
        self.to(f0, f0 + 3, "SINE", sq=1.12)
        self.to(f0, mid, "QUART", z=z + height)
        self.k["z"][-1] = (mid, z + height, "QUAD")
        self.k["z"].append((f1, z, "CONSTANT"))
        self.cur["z"] = z
        self.to(f1 - 1, f1 + 2, "SINE", sq=squash)
        self.to(f1 + 2, f1 + 7, "BACK", sq=1)

    def walk(self, f0, f1, x, y, swing=38, bounce=.10, turn=True, step=7):
        x0, y0, z = self.value("x"), self.value("y"), self.value("z")
        if turn:
            yaw, old = math.degrees(math.atan2(x - x0, -(y - y0))), self.value("yaw")
            self.to(f0, f0 + 4, yaw=old + (yaw - old + 180) % 360 - 180)
        n = max(1, round((f1 - f0) / step))
        for f in range(f0, f1 + 1):
            u = (f - f0) / (f1 - f0)
            s = math.sin(u * n * math.pi)
            fade = min(1, (f - f0) / 3, (f1 - f) / 3)
            for c, v in (("x", x0 + (x - x0) * u), ("y", y0 + (y - y0) * u), ("z", z + bounce * abs(s)),
                         ("legL", swing * s * fade), ("legR", -swing * s * fade), ("side", 4 * s * fade),
                         ("armL", -swing * s * fade), ("armR", swing * s * fade)):
                self.k.setdefault(c, []).append((f, v, "LINEAR" if f < f1 else "CONSTANT"))
                self.cur[c] = v

    def shake(self, f0, f1, ch="turn", amp=9):
        base = self.value(ch)
        for i, f in enumerate(range(f0, f1 - 1, 2)):
            self.k.setdefault(ch, []).append((f, base + amp * (1 if i % 2 else -1), "LINEAR"))
        self.k[ch].append((f1, base, "CONSTANT"))

    def bake(self):
        """Write the keys: blinks, then f-curves, then a small idle sway so nobody ever freezes."""
        r = random.Random(self.name)
        ey, f = sorted(self.k.get("eyes", [])), r.randint(8, 40)
        while f < END - 8:
            if not any(f - 3 <= k[0] <= f + 7 for k in ey):
                before = [k for k in ey if k[0] < f]
                v = before[-1][1] if before else 1.0
                if v > .5 and not (before and before[-1][2] != "CONSTANT"):
                    ey += [(f, v, "LINEAR"), (f + 2, .08, "LINEAR"), (f + 5, v, "CONSTANT")]
                    ey.sort()
            f += r.randint(38, 75)
        self.k["eyes"] = ey
        root = 'pose.bones["Root"].scale'
        for c, v in DEFAULT.items():
            self.k.setdefault(c, [(0, v, "CONSTANT")])
        for c, pts in self.k.items():
            if c == "sq":
                for i in range(3):
                    keys(self.rig, root, i, [(f, self.size * (v if i == 1 else v ** -.5), e) for f, v, e in pts], "Root")
                continue
            for owner, path, idx, fn, group in self.targets(c):
                keys(owner, path, idx, [(f, fn(v), e) for f, v, e in pts], group)
        for owner, path, idx, amp, per in self.sway():
            fc = fcurve(owner, path, idx)
            if not len(fc.keyframe_points):
                fc.keyframe_points.insert(0, 0)
            m = fc.modifiers.new("FNGENERATOR")
            m.use_additive, m.amplitude = True, D(amp)
            m.phase_multiplier, m.phase_offset = 2 * math.pi / per, r.random() * 6


# -------------------------------------------------------------------------------------------------------- houses
def empty(name, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


def house(name, look, pos):
    """A 5x5 house. Origin = middle of the floor, front = -Y. Returns the root and the door."""
    wall, roof = look["wall"], look["roof"]
    b = []
    add = lambda c, s, m, bev=.02, uv=None: b.append((c, s, m, bev, uv))
    for i in range(-2, 3):
        for j in range(-2, 3):
            for k in range(4):
                if abs(i) < 2 and abs(j) < 2:
                    continue
                if (i, j) == (0, -2) and k < 2:
                    add((0, -1.4, k + .5), (1, 1, 1), "black")
                    continue
                m = "log" if abs(i) == 2 and abs(j) == 2 else "cobble" if k == 0 else wall
                if k == 2 and j == 0 and abs(i) == 2:
                    m = "window"
                add((i, j, k + .5), (1, 1, 1), m, .014, "fit")
    for n in range(4):
        for j in range(-3, 4):
            for i in {-(3 - n), 3 - n}:
                add((i, j, 4.5 + n), (1, 1, 1), roof, .02, "fit")
            if abs(j) == 2:
                for i in range(-(2 - n), 3 - n):
                    add((i, j, 4.5 + n), (1, 1, 1), "window" if n == 0 and i == 0 and j == -2 else wall, .014, "fit")
    for k in range(3):
        add((1, 1, 6.2 + k * .8), (.8, .8, .8), "brick")
    add((0, -2.75, .08), (1.6, .8, .16), "cobble")
    for s in (-1, 1):
        add((s * 1.45, -2.48, 2.3), (1.0, .14, 1.0), "window", .02, "fit")
        add((s * 1.45, -2.6, 1.68), (1.3, .34, .3), "log")
        for k in range(3):
            add((s * 1.45 + (k - 1) * .36, -2.62, 1.92), (.26, .24, .22), ("red", "petal", "leaves_pink")[k], .02)
    add((0, -2.62, 2.1), (1.3, .2, .2), "log")
    if look.get("bakery"):
        for k in range(10):
            add((-2.25 + k * .5, -2.95, 3.1), (.5, .9, .14), "red" if k % 2 else "white")
        add((0, -3.1, 4.75), (1.3, .25, .55), "bread", .05)
        add((0, -3.1, 5.12), (.8, .25, .3), "bread", .05)
    root = empty("House_" + name)
    root.location = (*pos, 0)
    body = build_boxes(name + "_body", b, jitter=.08)
    door = build_boxes(name + "_door", [((.5, 0, .98), (.96, .12, 1.92), look.get("door", "rose"), .02, None),
                                        ((.82, -.1, .95), (.1, .1, .1), "gold", .01, None)])
    door.location = (-.5, -2.5, .02)
    body.parent = door.parent = root
    return root, door


HOMES = {"mine": dict(wall="oak", roof="roof_blue", door="rose"), "bakery": dict(wall="cream", roof="roof_red", door="teal", bakery=1),
         "h1": dict(wall="teal", roof="roof_green", door="oak"), "jax": dict(wall="rose", roof="roof_blue", door="teal"),
         "h4": dict(wall="oak", roof="roof_red"), "b1": dict(wall="cream", roof="roof_green"),
         "b2": dict(wall="teal", roof="roof_red"), "b3": dict(wall="spruce", roof="roof_blue"),
         "b4": dict(wall="rose", roof="roof_green")}


# ------------------------------------------------------------------------------- the first mayor (1 of his pixels = 11 m)
# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="6b3f22", brow="4a2a16", eye="2c6e6a", top="f2b632",
            trim="d9921f", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1)
JAX = dict(skin="dba87f", nose="c99168", blush="e88f7a", hair="e3c25a", brow="b08f34", eye="3f6fae", top="4fa36b", trim="3a8053",
           legs="6b5a48", shoe="f0ede4", quiff=1, pocket=1)
BAKER = dict(skin="c98f6b", nose="b67c58", hair="33241c", brow="2a1c15", eye="3a2a1c", top="f3efe6", trim="d8433b", legs="4a4a5a",
             shoe="2a2622", toque=1, tache=1)
GRANDMA = dict(skin="efc6a8", nose="dfae8d", blush="f0a090", hair="a9afc2", brow="8d93a6", eye="5a6f8f", top="a96bb5", trim="8a4f98",
               legs="7a5a88", shoe="4a3048", bun=1, specs=1)
GREG = dict(skin="d9a585", nose="c48b6b", hair="7d6a58", brow="5d4d3f", eye="4a4a44", top="b9c4cf", trim="eef1f4", legs="4a4a5a",
            shoe="2a2622", tie="5f6f86", tache=1)
AWAY = dict(x=0, y=25, z=-40)                               # under the ground, where nobody can see
OFFICE = (-4.0, -4.0)                                       # Greg's booth
LEVER = (-3.0, -4.1, .75)                                   # its pivot, within reach of whoever sits there
ON, OFF = -6, 36                                            # gravity only works while somebody holds it
HOLD = dict(armL=0, outL=128)
LEVER_KEYS = [(0, ON, "CONSTANT"), (708, ON, "BACK"), (713, OFF, "CONSTANT"), (1066, OFF, "QUAD"), (1071, ON, "CONSTANT"), (1228, ON, "BACK"),
              (1233, OFF, "CONSTANT"), (1246, OFF, "QUAD"), (1249, ON, "CONSTANT"), (1410, ON, "BACK"), (1415, OFF, "CONSTANT")]


def fly(a, f0, f1, c0, c1, r0=(0, 0, 0), r1=None, ease="SMOOTH", bob=.05):
    """Weightless move: the MIDDLE of the body goes c0 > c1 while it turns r0 > r1 (pitch, yaw, roll in degrees)."""
    r1 = r1 or r0
    old = a.cur.copy()
    for f in range(f0, f1 + 1):
        u = (f - f0) / (f1 - f0)
        u = {"SMOOTH": u * u * (3 - 2 * u), "IN": u * u, "OUT": 1 - (1 - u) ** 2}.get(ease, u)
        rot = [p + (q - p) * u for p, q in zip(r0, r1)]
        up = Euler([D(v) for v in rot], "XYZ").to_matrix() @ Vector((0, .95 * a.size, 0))
        c = Vector(c0).lerp(Vector(c1), u)
        c.z += bob * math.sin(f * .16 + len(a.name))
        val = dict(x=c.x - up.x, y=c.y + up.z, z=c.z - up.y, pitch=rot[0], yaw=rot[1], roll=rot[2])
        if f == f0 and any(abs(old.get(k, 0) - v) > 1.2 for k, v in val.items()):
            a.put(f, **val)
        for ch, v in val.items():
            pts = a.k.setdefault(ch, [])
            while pts and pts[-1][0] >= f:
                pts.pop()
            pts.append((f, v, "LINEAR" if f < f1 else "CONSTANT"))
            a.cur[ch] = v


def paddle(a, f0, f1, per=9, arm=40, leg=26, base=70):
    """Arms and legs looking for something to stand on."""
    for i, f in enumerate(range(f0, f1 - per + 1, per)):
        s = 1 if i % 2 else -1
        a.to(f, f + per, "SINE", armL=base + s * arm, armR=base - s * arm, legL=s * leg, legR=-s * leg)


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -40), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("greg", GREG, 1.04))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("e0884a", "7c2f26"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -40), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, greg = (c[n] for n in ("milo", "jax", "baker", "grandma", "greg"))
    folk = [c[f"t{i}"] for i in range(3)]
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0)

    def place(a, f, x, y, yaw=0, **k):
        a.put(f, **{**rest, "x": x, "y": y, "yaw": yaw, **k})

    def away(f, *who):
        for a in who:
            a.put(f, **AWAY)

    ox, oy = OFFICE

    # 1 | 0-66 | "In this town, gravity takes a lunch break."
    place(milo, 0, 3.2, -2, 0, mouth=.9, mouthw=1.5, armR=60, outR=20, brow=.7)
    place(folk[0], 0, 5.4, 2.2, -30, armR=30)
    fly(milo, 8, 65, (3.2, -2, .95), (3.15, -2, 2.05), (0, 0, 0), (0, 0, -14), "OUT")
    fly(folk[0], 12, 65, (5.4, 2.2, .92), (5.2, 2.2, 3.4), (0, -30, 0), (30, 10, 60), "LINEAR")
    milo.to(10, 13, eyes=1.4, brow=1.2, mouth=1.3, mouthw=.8, nod=16)
    paddle(milo, 14, 41)
    milo.to(42, 46, nod=0, eyes=.75, brow=-.2, mouth=.25, mouthw=1, armL=62, armR=62, outL=-30, outR=-30)     # used to it
    paddle(folk[0], 12, 66)

    # 2 | 66-144 | "Every day at noon, everybody floats. For one minute."
    away(66, folk[0])
    crowd = ((milo, (3.1, -1.5, 2.0), (3.3, -1.5, 2.5), (0, 0, -10), (0, 14, 12)), (baker, (6.6, 1.2, 3.1), (6.2, 1.2, 4.0), (0, -20, 50), (0, 10, 120)),
             (grandma, (.7, .4, 3.6), (1.0, .4, 4.6), (0, 20, 160), (0, 0, 250)), (folk[0], (-1.6, 3, 1.6), (-1.4, 3, 2.7), (20, 30, -30), (60, 10, -70)),
             (folk[1], (4.8, 4, 5.0), (4.4, 4, 6.3), (0, 0, 200), (0, 40, 150)), (folk[2], (1.4, 6, 6.2), (1.8, 6, 7.4), (0, 30, 80), (0, -30, 130)))
    for i, (a, p, q, r0, r1) in enumerate(crowd):
        place(a, 66, 0, 0, 0, eyes=1.1, mouth=.9, mouthw=1.3)
        fly(a, 66, 143, p, q, r0, r1, "LINEAR")
        paddle(a, 68 + i, 141, 11 + i % 3)

    # 3 | 144-210 | "You just hold on to something."
    away(144, baker, grandma, *folk)
    place(milo, 144, 0, 0, 0, armL=172, armR=172, outL=4, outR=4, mouth=.3, eyes=.8, nod=-4)
    fly(milo, 144, 209, (3.40, -2, 1.62), (3.40, -2, 1.72), (0, 0, 84), (0, 0, 98), "LINEAR", .07)
    for i, f in enumerate(range(146, 200, 13)):
        milo.to(f, f + 13, "SINE", legL=(16, -16)[i % 2], legR=(-16, 16)[i % 2])
    milo.to(170, 174, eyes=1.3, brow=1, look=.4)
    milo.to(188, 192, eyes=.7, brow=0, look=0, mouth=.7, mouthw=1.4)

    # 4 | 210-276 | "My friend Jax held on to a chicken."
    away(210, milo)
    place(jax, 210, -.2, -1, 0, armL=168, armR=168, outL=-7, outR=-7, mouth=.8, mouthw=1.5, brow=.5)
    fly(jax, 210, 222, (-.2, -1, .95), (-.2, -1, 1.15), (0, 0, 0), (0, 0, 0), "IN", 0)
    fly(jax, 222, 275, (-.2, -1, 1.15), (.3, -1, 4.6), (0, 0, 0), (0, 24, -10), "IN", 0)
    jax.to(224, 228, eyes=1.4, brow=1.3, mouth=1.1, mouthw=.8)
    for i, f in enumerate(range(226, 268, 7)):
        jax.to(f, f + 7, "SINE", legL=(34, -34)[i % 2], legR=(-34, 34)[i % 2])
    jax.to(244, 248, mouth=1.9, eyes=1.5)

    # 5 | 276-342 | "Grandma says her knees haven't felt this good since high school."
    away(276, jax)
    place(grandma, 276, 0, 0, 0, mouth=1.0, mouthw=1.6, brow=.8, outL=70, outR=70)
    fly(grandma, 276, 341, (1.9, -1.4, 1.75), (2.2, -1.4, 1.95), (0, 0, -20), (0, 0, 370), "SMOOTH")
    for i, f in enumerate(range(278, 336, 8)):
        grandma.to(f, f + 8, "SINE", legL=(62, -30)[i % 2], legR=(-30, 62)[i % 2], armL=(60, -20)[i % 2], armR=(-20, 60)[i % 2])
    place(folk[1], 276, 4.4, 1.2, 0, eyes=1.4, mouth=1.0)
    fly(folk[1], 276, 341, (4.5, 1.6, 1.5), (4.4, 1.6, 1.9), (0, -30, 10), (0, -36, -6), "LINEAR")

    # 6 | 342-414 | "Then the breaks got longer. One minute. Ten minutes. An hour."
    away(342, grandma, folk[1])
    place(milo, 342, 0, 0, 0, eyes=.7, brow=-.3, mouth=.2, armL=58, armR=58, outL=-34, outR=-34)
    fly(milo, 342, 413, (2.1, -3.0, 1.55), (2.5, -3.0, 1.75), (0, 8, -8), (0, 0, 172), "SMOOTH")
    milo.to(366, 370, look=.5)
    milo.to(386, 392, eyes=.35)

    # 7 | 414-486 | "The baker threw a loaf at me on Tuesday. It's still coming."
    place(baker, 414, 0, 0, 0, armR=95, outR=-10, eyes=.8, angry=16, mouth=.5, brow=-.2)
    fly(baker, 414, 485, (1.05, -1.6, 1.35), (1.0, -1.6, 1.5), (0, 46, 4), (0, 46, -5), "LINEAR")
    place(milo, 414, 0, 0, 0, eyes=.6, brow=-.2, mouth=.2, armL=8, armR=8, outL=20, outR=20)
    fly(milo, 414, 485, (3.2, -1.8, 1.5), (3.25, -1.8, 1.6), (0, -34, -5), (0, -34, 4), "LINEAR")
    milo.to(436, 440, turn=26, eyes=.75)                                        # looks at us
    milo.to(458, 462, turn=0, brow=.5)
    baker.to(448, 452, turn=-30, eyes=1, angry=0)
    baker.to(468, 472, turn=0, eyes=.7, angry=16)

    # 8 | 486-558 | "So I went to complain. Turns out gravity is just a guy named Greg."
    away(486, baker)
    place(milo, 486, -7.6, -6.0, 90, angry=16, eyes=.8)
    milo.walk(487, 512, -5.65, -5.8, step=6)
    milo.to(512, 517, yaw=70, turn=-10)
    milo.to(520, 524, armR=110, outR=-6, mouth=1.2, mouthw=1.3)
    for f in (526, 534):
        milo.to(f, f + 3, "SINE", armR=80, nod=8)
        milo.to(f + 3, f + 6, "SINE", armR=112, nod=-4)
    place(greg, 486, ox, oy, 0, **{**HOLD, "eyes": .55, "brow": -.2, "armR": 76, "outR": -16, "nod": 10, "mouth": .2})
    greg.to(536, 541, turn=-34, nod=0)
    greg.to(548, 551, eyes=.4)

    # 9 | 558-624 | "He's worked here four billion years. Zero days off."
    away(558, milo)
    place(greg, 558, ox, oy, 0, **{**HOLD, "eyes": .5, "brow": -.4, "mouth": .15, "armR": 64, "outR": -6})
    greg.to(574, 580, "SINE", eyes=.15, nod=14, tilt=6)
    greg.to(592, 595, nod=-3, tilt=0, eyes=.95, brow=.4)
    greg.to(602, 608, "SINE", eyes=.45, nod=4, brow=-.4)

    # 10 | 624-696 | "We offered him a raise. He said that's literally the opposite of his job."
    place(milo, 624, -5.5, -5.5, 24, armL=60, armR=60, outL=26, outR=26, mouth=1.1, mouthw=1.6, brow=.9)
    place(greg, 624, ox, oy, 0, **{**HOLD, "turn": -32, "eyes": .6, "brow": -.3, "mouth": .2, "armR": 60, "outR": -6})
    milo.to(632, 636, armR=130)                                                 # up!
    milo.to(644, 648, armR=60)
    greg.to(650, 654, turn=0, eyes=.45)
    greg.to(664, 668, turn=-32, mouth=.7, brow=.1, armR=30, outR=10)
    greg.to(676, 680, mouth=.2, brow=-.4, armR=60, outR=-6)
    milo.to(676, 680, armL=5, armR=5, outL=5, outR=5, mouth=.2, eyes=1.3, brow=.4, mouthw=.8)

    # 11 | 696-756 | "So he quit. And he turned it off on the way out."
    place(milo, 696, -5.6, -5.6, 30, eyes=1.3, brow=.8)
    place(greg, 696, ox, oy, 0, **{**HOLD, "eyes": .6, "mouth": .2})
    greg.to(704, 707, turn=30, eyes=.9)
    greg.to(708, 712, outL=30)                                                  # lets go
    greg.to(716, 720, turn=0, eyes=.5, outL=5)
    fly(greg, 720, 755, (ox, oy, 1.0), (-3.6, oy - 1.6, 3.5), (0, 0, 0), (-10, 30, -24), "SMOOTH", 0)
    greg.to(728, 733, outL=140, armL=0)                                         # bye
    milo.to(711, 715, armL=80, armR=80, outL=30, outR=30, mouth=1.6, eyes=1.5, brow=1.3)
    fly(milo, 716, 755, (-5.6, -5.6, .95), (-5.7, -5.6, 1.9), (0, 30, 0), (0, 10, 24), "IN", 0)

    # 12 | 756-828 | the cows leave
    away(756, milo, greg)

    # 13 | 828-906 | "Then the bakery. Then my house. I still pay rent on that."
    place(milo, 828, 0, 0, 0, armL=20, armR=150, outR=10, mouth=1.4, eyes=1.2, brow=1)
    fly(milo, 828, 905, (3.4, -2.6, 1.9), (3.2, -2.6, 2.2), (0, 175, 6), (0, 185, -8), "LINEAR")
    paddle(milo, 832, 868, 12, 20, 24, 110)
    fly(milo, 872, 905, (3.3, -2.6, 2.05), (3.2, -2.6, 2.2), (0, 180, 0), (0, 355, -6), "OUT")
    milo.to(884, 888, armL=34, armR=34, outL=60, outR=60, mouth=.2, eyes=.6, brow=-.2)

    # 14 | 906-972 | "Grandma's in orbit now. She waves every ninety minutes."
    away(906, milo)
    place(grandma, 906, 0, 0, 0, mouth=1.1, mouthw=1.6, brow=.9, armR=20, outR=20, outL=30)
    fly(grandma, 906, 971, (.15, -2, 73.3), (2.0, -2, 73.8), (0, 20, -24), (0, -20, 16), "LINEAR", .02)
    grandma.to(916, 920, outR=140, armR=10)
    for f in range(922, 960, 8):
        grandma.to(f, f + 4, "SINE", outR=162)
        grandma.to(f + 4, f + 8, "SINE", outR=122)

    # 15 | 972-1044 | "Somebody had to turn it back on. So I swam."
    away(972, grandma)
    place(milo, 972, 0, 0, 0, eyes=1, angry=14, mouth=.5, nod=-46, armL=170, armR=170)
    fly(milo, 972, 1043, (-9.0, -6.6, 2.1), (-5.6, -6.2, 1.9), (66, 62, 0), (66, 62, 0), "LINEAR", .10)
    for i, f in enumerate(range(973, 1036, 14)):
        milo.to(f, f + 8, "SINE", armL=20, armR=20, outL=60, outR=60, legL=-24, legR=24)
        milo.to(f + 8, f + 14, "SINE", armL=170, armR=170, outL=5, outR=5, legL=24, legR=-24)

    # 16 | 1044-1092 | "And I pulled the lever."
    place(milo, 1044, 0, 0, 0, angry=16, mouth=.8, armL=60, armR=60, outL=40, outR=20, eyes=1)
    fly(milo, 1044, 1060, (-5.4, -5.0, 2.3), (-4.15, oy, 1.6), (50, 60, 0), (6, 20, 10), "SMOOTH", 0)
    milo.to(1056, 1061, armL=0, outL=118, turn=20)
    milo.to(1061, 1064, mouth=1.6, nod=-8)
    fly(milo, 1064, 1071, (-4.15, oy, 1.6), (ox, oy, .95), (6, 20, 10), (0, 0, 0), "IN", 0)
    milo.to(1066, 1071, outL=128, turn=0, nod=6)
    milo.to(1071, 1073, "SINE", sq=.85)
    milo.to(1073, 1080, sq=1, eyes=1.5, brow=1.2, angry=0, mouth=.3, armR=60, outR=-6, nod=0)

    # 17 | 1092-1158 | "Everything came back. Kind of all at once."
    away(1092, milo)
    for i, (a, x, y) in enumerate(((jax, 2.2, -2.9), (baker, 4.6, -2.7), (folk[0], 3.4, -.2), (folk[1], 6.4, .2), (folk[2], .6, -.4))):
        place(a, 1092, 0, 0, 0, eyes=1.5, mouth=1.8, brow=1.3, armL=150, armR=150, outL=40, outR=40, mouthw=.8)
        f = 1108 + i * 3
        fly(a, 1092, f, (x, y, 9 + i * 1.3), (x, y, .3), (0, 0, 20 * (-1) ** i), (86, 0, 0), "IN", 0)
        fly(a, f, f + 7, (x, y, .3), (x, y, .24), (86, 0, 0), (90, 0, 0), "OUT", 0)
        a.to(1132 + i * 2, 1137 + i * 2, nod=-50, eyes=.6, mouth=.3)

    # 18 | 1158-1218 | "Including the bread."
    away(1158, jax, baker, *folk)
    place(milo, 1158, ox, oy, 0, **{**HOLD, "mouth": .6, "mouthw": 1.5, "brow": .6, "armR": 60, "outR": -6})
    milo.to(1172, 1176, turn=-20, look=-.4, eyes=.8)
    milo.to(1188, 1191, "SINE", tilt=-26, side=-6, eyes=.1, mouth=.9)
    milo.to(1191, 1198, tilt=0, side=0)
    milo.to(1200, 1204, turn=0, look=0, eyes=.55, brow=-.4, mouth=.2, mouthw=1)

    # 19 | 1218-1290 | "But if I let go, everybody floats. So this is my job now."
    place(milo, 1218, ox, oy, 0, **{**HOLD, "mouth": .4, "look": -.4, "turn": -20, "armR": 60, "outR": -6})
    place(jax, 1218, -5.5, -5.5, 24, mouth=.4)
    milo.to(1226, 1230, outL=60, eyes=1.1, brow=.6)
    fly(jax, 1231, 1245, (-5.5, -5.5, .95), (-5.5, -5.5, 1.7), (0, 24, 0), (0, 24, 12), "OUT", 0)
    jax.to(1231, 1235, eyes=1.5, mouth=1.6, armL=90, armR=90, outL=40, outR=40, brow=1.2)
    milo.to(1245, 1248, outL=128)
    fly(jax, 1247, 1253, (-5.5, -5.5, 1.7), (-5.5, -5.5, .95), (0, 24, 12), (0, 24, 0), "IN", 0)
    jax.to(1253, 1255, "SINE", sq=.8)
    jax.to(1255, 1261, sq=1, armL=5, armR=5, outL=5, outR=5, mouth=.3, eyes=.8)
    milo.to(1262, 1267, turn=0, look=0, eyes=.6, brow=-.4, mouth=.2)
    jax.to(1266, 1270, armR=130, outR=8, mouth=.8, mouthw=1.5)

    # 20 | 1290-1350 | "Forever. Zero days off."  (same picture as Greg's)
    away(1290, jax)
    place(milo, 1290, ox, oy, 0, **{**HOLD, "eyes": .5, "brow": -.4, "mouth": .15, "armR": 64, "outR": -6})
    milo.to(1304, 1310, "SINE", eyes=.15, nod=14, tilt=6)
    milo.to(1322, 1325, nod=-3, tilt=0, eyes=.95, brow=.4)
    milo.to(1332, 1338, "SINE", eyes=.45, nod=4, brow=-.4)

    # 21 | 1350-1440 | "Anyway, it's almost noon. And I brought a sandwich."
    place(milo, 1350, ox, oy, 0, **{**HOLD, "eyes": .6, "brow": -.2, "mouth": .2, "armR": 50, "outR": -6})
    milo.to(1362, 1366, turn=-16, nod=16, eyes=1, look=-.4)
    milo.to(1378, 1382, turn=0, nod=0, look=0, brow=.7)
    milo.to(1392, 1396, turn=-16, nod=16, look=-.4, mouth=.6, mouthw=1.5, brow=1)
    milo.to(1404, 1409, armR=92, outR=-22)
    milo.to(1409, 1413, armL=70, outL=-22, turn=0, nod=2, look=0, mouth=.9, eyes=1.1)
    fly(milo, 1416, 1439, (ox, oy, .95), (ox + .1, oy, 1.75), (0, 0, 0), (0, 0, -9), "IN", 0)
    place(jax, 1350, -5.7, -5.2, 30)
    fly(jax, 1417, 1439, (-5.7, -5.2, .95), (-5.7, -5.2, 2.5), (0, 30, 0), (0, 10, 40), "IN", 0)
    jax.to(1417, 1421, armL=100, armR=100, outL=50, outR=50, eyes=1.5, mouth=1.6)
    for a in c.values():
        a.bake()
    return c


# ------------------------------------------------------------------------------------------ props and particles
def hold(ob, actor, bone, loc, rot, f0, f1):
    """Put a prop in a character's hand between two frames (bone space: x side, y up, z front)."""
    con = ob.constraints.new("COPY_TRANSFORMS")
    con.target, con.subtarget, con.mix_mode = actor.rig, bone, "BEFORE_FULL"
    ob.location, ob.rotation_euler = loc, rot
    show(ob, f0, f1)


def show(ob, *spans):
    """Visible only in these (first, last+1) spans; give two numbers for a single span."""
    spans = [spans] if isinstance(spans[0], int) else spans
    pts = [] if spans[0][0] == 0 else [(0, 1, "CONSTANT")]
    for a, b in spans:
        pts += [(a, 0, "CONSTANT"), (b, 1, "CONSTANT")]
    ob.hide_render = spans[0][0] > 0
    keys(ob, "hide_render", 0, pts)


def dust(f, pos, n=12, spread=2.0, size=.22, mat="path", seed=0):
    """A burst of little blocks thrown up from the ground."""
    r = random.Random(f * 7 + seed)
    for i in range(n):
        s = size * r.uniform(.5, 1.2)
        ob = build_boxes("Dust", [((0, 0, 0), (s, s, s), mat, s * .1, None)])
        a, d = r.uniform(0, 6.28), spread * r.uniform(.4, 1)
        end = (pos[0] + math.cos(a) * d, pos[1] + math.sin(a) * d)
        t = r.randint(12, 18)
        for k in range(2):
            keys(ob, "location", k, [(0, pos[k], "CONSTANT"), (f, pos[k], "QUART"), (f + t, end[k], "CONSTANT")])
        top = spread * r.uniform(.4, .8)
        keys(ob, "location", 2, [(0, -9, "CONSTANT"), (f, pos[2], "QUART"), (f + t // 2, pos[2] + top, "QUAD"), (f + t, -9, "CONSTANT")])
        keys(ob, "rotation_euler", 0, [(0, 0, "LINEAR"), (f, 0, "LINEAR"), (f + t, r.uniform(-9, 9), "CONSTANT")])


def cow(name="Cow", spot="black"):
    """Origin = middle of the body, face = -Y."""
    b = [((0, .1, 0), (.75, 1.3, .7), "white", .03, None), ((0, -.75, .28), (.52, .46, .52), "white", .03, None),
         ((0, -1.0, .16), (.40, .10, .22), "pinknose", .02, None)]
    b += [((s * .24, .1 + t * .5, -.62), (.22, .22, .58), "white", .02, None) for s in (-1, 1) for t in (-1, 1)]
    b += [((s * .24, .1 + t * .5, -.94), (.23, .23, .10), "log", .01, None) for s in (-1, 1) for t in (-1, 1)]
    b += [((s * .26, .32, z), (.26, .42, .30), spot, .02, None) for s, z in ((-1, .16), (1, .24))]
    b += [((.12, -.3, .22), (.55, .34, .30), spot, .02, None), ((-.16, -.76, .40), (.24, .48, .32), spot, .02, None)]
    b += [((s * .32, -.68, .42), (.16, .08, .10), spot, .01, None) for s in (-1, 1)]
    b += [((s * .19, -.70, .60), (.08, .08, .16), "wax", .01, None) for s in (-1, 1)]
    for s in (-1, 1):
        b += [((s * .16, -.985, .36), (.13, .03, .13), "white", .003, None), ((s * .14, -1.0, .36), (.06, .03, .10), "shadow", .002, None),
              ((s * .09, -1.055, .17), (.05, .02, .06), "shadow", .002, None)]
    b += [((0, .80, .05), (.07, .07, .5), "white", .01, None), ((0, .80, -.24), (.12, .12, .14), spot, .01, None)]
    return build_boxes(name, b)


def chicken():
    """Body and two wings (wings are separate so they can flap)."""
    b = [((0, .02, 0), (.34, .46, .32), "white", .03, None), ((0, -.24, .26), (.22, .20, .34), "white", .02, None), ((0, -.38, .26), (.14, .12, .08), "carrot", .01, None),
         ((0, -.36, .18), (.08, .06, .10), "red", .01, None), ((0, -.22, .46), (.06, .18, .08), "red", .01, None), ((0, .30, .12), (.20, .14, .24), "white", .02, None)]
    b += [((s * .115, -.27, .32), (.02, .06, .06), "shadow", .002, None) for s in (-1, 1)]
    b += [((s * .08, 0, -.24), (.05, .05, .18), "carrot", .005, None) for s in (-1, 1)]
    b += [((s * .08, -.05, -.33), (.11, .16, .03), "carrot", .005, None) for s in (-1, 1)]
    body = build_boxes("Chicken", b)
    wings = []
    for s in (-1, 1):
        w = build_boxes("Chicken_wing", [((s * .20, 0, 0), (.38, .30, .06), "white", .02, None)])
        w.parent, w.location = body, (s * .17, .02, .08)
        wings.append(w)
    return body, wings


def flap(wings, f0, f1, per=4, amp=55):
    for s, w in zip((-1, 1), wings):
        pts = [(f, math.radians(-s * amp * (1 if i % 2 else -.7)), "SINE") for i, f in enumerate(range(f0, f1 + 1, per))]
        keys(w, "rotation_euler", 1, pts)


def drift(ob, f0, f1, p, q, r0=(0, 0, 0), r1=(0, 0, 0), ease="LINEAR", vis=True):
    """A prop goes p > q and turns r0 > r1 (degrees), and only exists in between."""
    keyvec(ob, "location", [(f0, p, ease), (f1, q, "CONSTANT")])
    keyvec(ob, "rotation_euler", [(f0, [math.radians(v) for v in r0], "LINEAR"), (f1, [math.radians(v) for v in r1], "CONSTANT")])
    if vis:
        show(ob, f0, f1)
        for ch in ob.children:
            show(ch, f0, f1)
    return ob


def crate(s=.7):
    return build_boxes("Crate", [((0, 0, 0), (s, s, s), "spruce", .03, None), ((0, 0, 0), (s + .04, s * .16, s + .04), "log", .01, None)])


def pot():
    return build_boxes("Pot", [((0, 0, 0), (.32, .32, .30), "roof_red", .02, None), ((0, 0, .26), (.05, .05, .26), "blade", .005, None),
                               ((0, 0, .44), (.22, .22, .16), "petal", .02, None)])


def loaf(name="Loaf"):
    return build_boxes(name, [((0, 0, 0), (.56, .26, .24), "bread", .05, None)] + [((k * .15 - .15, 0, .12), (.05, .2, .03), "cream", .005, None) for k in range(3)])


def build_action_props(cast, homes):
    C, L = "CONSTANT", "LINEAR"
    r = random.Random(4)
    # 1-2: things leave the ground
    for i, (mk, x, y, z) in enumerate(((crate, 1.7, .6, .36), (pot, 4.5, -.6, .16), (pot, 2.0, -1.0, .16), (cow, .4, 5.5, 1.0))):
        o = mk()
        keyvec(o, "location", [(0, (x, y, z), C), (8 + i * 2, (x, y, z), "SINE"), (66, (x + .3 * (-1) ** i, y, z + 2.2 + .5 * i), C)])
        keyvec(o, "rotation_euler", [(0, (0, 0, 0), C), (8 + i * 2, (0, 0, 0), L), (66, (.7, .5 * (-1) ** i, 1.0), C)])
        show(o, 0, 66)
    for i, (mk, p, q) in enumerate(((cow, (-1.8, 6, 4.6), (-1.2, 6, 5.8)), (crate, (5.3, -.6, 1.2), (5.5, -.6, 2.0)), (pot, (1.7, -2.2, 1.1), (1.8, -2.2, 1.8)),
                                    (cow, (7.5, 5, 6.2), (7.1, 5, 7.6)), (pot, (4.3, -1.8, 3.6), (4.5, -1.8, 4.2)), (loaf, (5.4, .4, 2.6), (5.0, .4, 3.0)),
                                    (crate, (-.6, 1.0, 2.9), (-.8, 1.0, 3.8)), (crate, (2.4, 3.4, 8.0), (2.6, 3.4, 9.0)))):
        drift(mk(), 66, 144, p, q, (r.uniform(-60, 60), r.uniform(-60, 60), r.uniform(-50, 50)), (r.uniform(-60, 60), r.uniform(-60, 60), r.uniform(-50, 50)))
    # 3: something to hold on to
    show(build_boxes("Post", [((2.42, -2, 1.45), (.2, .2, 2.9), "log", .012, None), ((2.42, -2, .12), (.44, .44, .24), "cobble", .012, None),
                              ((2.42, -2, 3.1), (.34, .34, .40), "lantern", .03, "fit"), ((2.42, -2, 3.34), (.42, .42, .08), "black", .012, None)]), 144, 210)
    for p, q in (((4.6, .6, 3.0), (4.9, .6, 3.6)), ((1.4, .8, 1.2), (1.1, .8, 1.7))):
        drift(crate(.5), 144, 210, p, q, (10, 40, 0), (60, 80, 30))
    # 4: the chicken goes up with Jax under it
    ck, wings = chicken()
    jp = [(p[0], p[1]) for p in cast["jax"].k["z"] if 210 <= p[0] <= 275]
    xs, rl = dict((p[0], p[1]) for p in cast["jax"].k["x"]), dict((p[0], p[1]) for p in cast["jax"].k["roll"])
    for f, z in jp:
        u = math.radians(rl[f])
        keyvec(ck, "location", [(f, (xs[f] - math.sin(u) * 2.22, -1.02, z + math.cos(u) * 2.22), L)])
    show(ck, 210, 276)
    for w in wings:
        show(w, 210, 276)
    flap(wings, 210, 276, 3)
    # 6: the clock
    cx, cy, cz = 3.0, .6, 3.55
    ring = [((cx, cy, cz), (2.5, .16, 2.5), "white", .05, None), ((cx, cy + .06, cz), (2.8, .2, 2.8), "gold", .06, None), ((cx, cy + .1, 1.1), (.4, .3, 2.3), "log", .02, None)]
    for k in range(12):
        a = k * math.pi / 6
        ring.append(((cx + math.sin(a) * 1.05, cy - .10, cz + math.cos(a) * 1.05), (.16, .05, .16) if k % 3 else (.24, .05, .24), "black", .005, None))
    show(build_boxes("Clock", ring), 342, 414)
    for nm, ln, w, turns in (("Hour", .60, .14, .25), ("Minute", .90, .09, 3.0)):
        o = build_boxes("Clock_" + nm, [((0, 0, ln / 2 - .08), (w, .05, ln), "red" if nm == "Minute" else "black", .01, None)])
        o.location = (cx, cy - (.16 if nm == "Hour" else .20), cz)
        keys(o, "rotation_euler", 1, [(0, 0, C), (354, 0, "QUAD"), (410, turns * 2 * math.pi, C)])
        show(o, 342, 414)
    # 7: the loaf
    drift(loaf(), 414, 486, (1.75, -1.75, 1.95), (2.2, -1.8, 2.0), (0, -8, 0), (0, 50, 20))
    # 8-21: Greg's office
    ox, oy = OFFICE
    b = [((ox + .05, oy + 1.15, 1.35), (3.6, .2, 2.7), "teal", .03, None), ((ox + .05, oy + 1.05, .06), (3.9, 2.6, .12), "spruce", .02, None)]
    b += [((ox + .05 + s * 1.75, oy + .5, 1.35), (.2, 1.4, 2.7), "log", .03, None) for s in (-1, 1)]
    b += [((ox - 1.72 + k * .39, oy + .25, 2.82), (.39, 2.2, .16), "red" if k % 2 else "white", .02, None) for k in range(10)]
    b += [((ox, oy - .75, .42), (1.9, .62, .72), "oak", .03, None), ((ox, oy - .75, .82), (2.1, .8, .09), "spruce", .02, None)]
    # an arrow pointing down: this is the gravity office
    b += [((ox, oy - .95, 3.45), (1.5, .14, 1.1), "white", .03, None), ((ox, oy - 1.04, 3.62), (.24, .06, .50), "red", .01, None)]
    b += [((ox, oy - 1.04, 3.34 - k * .10), (.74 - k * .22, .06, .10), "red", .005, None) for k in range(4)]
    b += [((ox + s * .62, oy - .1, 2.98), (.1, 1.5, .1), "log", .01, None) for s in (-1, 1)]
    b += [((ox - .75, oy - .80, .96), (.20, .20, .20), "white", .02, None), ((ox - .88, oy - .80, .96), (.08, .05, .12), "white", .01, None),
          ((ox - .75, oy - .80, 1.065), (.15, .15, .02), "log", .002, None)]
    b += [((ox + .72 + r.uniform(-.03, .03), oy - .72, .89 + k * .03), (.36, .44, .028), "white", .002, None) for k in range(9)]
    lx, ly, lz = LEVER
    b += [((lx, ly, lz / 2), (.42, .42, lz), "darkbrick", .03, None), ((lx, ly, lz), (.52, .30, .16), "metal", .03, None)]
    show(build_boxes("Office", b), (486, 756), (972, 1092), (1158, END + 5))
    lv = build_boxes("Lever", [((0, 0, .5), (.10, .10, 1.0), "metal", .02, None), ((0, 0, 1.08), (.24, .24, .24), "red", .05, None)])
    lv.location = LEVER
    pts = [(f, math.radians(v), e) for f, v, e in LEVER_KEYS]
    keys(lv, "rotation_euler", 1, pts)
    show(lv, (486, 756), (972, 1092), (1158, END + 5))
    sand = lambda: build_boxes("Sandwich", [((0, 0, z), (w, w, h), m, .015, None) for z, w, h, m in
                                            ((-.09, .30, .07, "cream"), (-.04, .33, .03, "blade"), (-.005, .29, .04, "red"), (.03, .31, .03, "petal"), (.08, .30, .07, "cream"))])
    s = sand()
    s.location = (ox - .30, oy - .86, .99)
    show(s, (486, 756), (1290, 1405))
    hold(sand(), cast["milo"], "Arm.R", (.04, -.76, .06), (math.radians(-90), 0, 0), 1405, END + 5)
    # Greg packed
    case = build_boxes("Suitcase", [((0, 0, 0), (.16, .56, .40), "log", .03, None), ((0, 0, .24), (.05, .18, .06), "black", .01, None)])
    hold(case, cast["greg"], "Arm.R", (0, -.92, 0), (math.radians(-90), 0, 0), 716, 756)
    tie = build_boxes("Tie", [((0, .27, .125), (.12, .06, .02), "roof_blue", .004, None), ((0, .10, .125), (.10, .30, .018), "roof_blue", .004, None)])
    hold(tie, cast["milo"], "Torso", (0, .25, 0), (0, 0, 0), 1290, END + 5)
    # 11: gravity off
    for i, (p, q) in enumerate((((-7.4, -4.0, .3), (-7.6, -4.0, 2.4)), ((-1.2, -4.2, .3), (-1.0, -4.2, 2.0)))):
        o = crate(.6)
        keyvec(o, "location", [(0, p, C), (714 + i * 3, p, "SINE"), (756, q, C)])
        keyvec(o, "rotation_euler", [(0, (0, 0, 0), C), (714 + i * 3, (0, 0, 0), L), (756, (.7, -.6, .4), C)])
        show(o, 696, 756)
    # 12: the cows leave
    for i, (x, y, z, dz, t) in enumerate(((2.3, -1.5, 1.2, 4.0, 24), (4.6, .5, 2.4, 4.5, -20), (.6, 1.6, 3.4, 5.2, 14), (3.6, 4.0, 5.2, 5.5, -10))):
        drift(cow(spot=("black", "log")[i % 2]), 756, 828, (x, y, z), (x + (.5, -.4, .3, -.3)[i], y, z + dz), (0, (-8, 10, -6, 8)[i], 150 + t),
              (-16, (10, -12, 14, -8)[i], 190 - t))
    # 13 and 17: the houses go, and come back
    for n, f0, h, tilt, f1 in (("bakery", 832, 24, 9, 1108), ("mine", 852, 20, -11, 1113), ("jax", 870, 16, 8, 1104), ("h4", 866, 14, -6, 1118),
                               ("b2", 846, 17, 7, 1106), ("b3", 858, 19, -8, 1111)):
        root = homes[n][0]
        keys(root, "location", 2, [(0, 0, C), (f0, 0, "QUAD"), (906, h, C), (972, 30, C), (1092, 26, "QUAD"), (f1, 0, C)])
        for ax, k in ((1, 1), (0, -.6)):
            keys(root, "rotation_euler", ax, [(0, 0, C), (f0, 0, "SINE"), (906, math.radians(tilt * k), C), (1092, math.radians(tilt * k), "QUAD"), (f1, 0, C)])
        for i in range(3):
            keys(root, "scale", i, [(0, 1, C), (f1, .80 if i == 2 else 1.10, "BACK"), (f1 + 9, 1, C)])
        px, py = PLOTS[n]
        dust(f0 + 2, (px, py - 2.6, .2), 10, 2.6, .28, "dirt")
        if py < 12:
            dust(f1, (px, py - 3.0, .3), 18, 4.0, .40, "path", 1)
            dust(f1 + 1, (px, py - 3.0, .3), 10, 3.2, .34, "dirt", 2)
    for i, (x, y) in enumerate(((1.7, 1.9), (-.9, 1.4), (5.2, 2.0))):                  # cows land on their feet, crates do not
        f = 1112 + i * 5
        o = cow(spot=("black", "log")[i % 2])
        keyvec(o, "location", [(1092, (x, y, 14 + 2 * i), "QUAD"), (f, (x, y, 1.0), C)])
        o.rotation_euler[2] = (.5, -.4, .3)[i]
        for a in range(3):
            keys(o, "scale", a, [(0, 1, C), (f, .72 if a == 2 else 1.14, "BACK"), (f + 8, 1, C)])
        show(o, 1092, 1158)
        dust(f, (x, y, .2), 8, 1.6, .18, "path", i)
    # 14: up here with Grandma
    ck2, w2 = chicken()
    drift(ck2, 906, 972, (2.7, -.2, 72.5), (-.1, -.2, 74.7), (0, 0, -30), (20, -30, 40))
    flap(w2, 906, 972, 5)
    cl = [((x + r.uniform(-7, 7), y + r.uniform(-5, 5), z + r.uniform(-1, 1)), (r.randint(6, 13), r.randint(5, 9), r.choice((2, 3))), "cloud", .1, None)
          for x, y, z in ((-14, 34, 62), (12, 40, 60), (0, 62, 63), (30, 60, 66), (-34, 66, 65), (2, 22, 56), (20, 90, 72), (-18, 100, 74)) for _ in range(8)]
    show(build_boxes("Clouds_high", cl), 906, 972)
    # 15: the way there
    for p, q, m in (((-6.4, -2.0, 4.0), (-6.2, -2.0, 4.6), crate), ((-6.6, -7.4, .8), (-6.9, -7.4, 1.1), pot), ((-2.0, -2.0, 4.6), (-1.7, -2.0, 5.2), cow)):
        drift(m(), 972, 1044, p, q, (20, 10, 160), (50, 40, 190))
    # 18: the loaf arrives
    lf = loaf()
    keyvec(lf, "location", [(1158, (-8.2, -6.0, 3.0), L), (1189, (-4.42, -4.15, 1.75), "QUAD"), (1201, (-4.75, -4.75, 1.0), C)])
    keys(lf, "rotation_euler", 1, [(1158, 0, L), (1189, 9, L), (1200, 12.57, C)])
    show(lf, 1158, 1218)
    dust(1189, (-4.4, -4.2, 1.7), 9, .9, .07, "bread")
    dust(1253, (-5.5, -5.5, .1), 8, 1.1, .13, "path")
    # 21: noon again
    for i, (mk, p) in enumerate(((crate, (-1.5, -3.4, .36)), (pot, (-2.3, -5.6, .16)), (cow, (-8.0, -1.0, 1.0)))):
        o = mk()
        keyvec(o, "location", [(0, p, C), (1416 + i, p, "QUAD"), (1441, (p[0], p[1], p[2] + 1.8), C)])
        o.rotation_euler[2] = .4 * i
        keys(o, "rotation_euler", 1, [(0, 0, C), (1416 + i, 0, "QUAD"), (1441, .5, C)])
        show(o, 1350, END + 5)


def build_particles():
    r = random.Random(11)
    zones = [((-4, 9, -5, 12, .4, 6), 40), ((-8, 9, -11, -4, .3, 3.5), 20)]
    mesh = None
    for (x0, x1, y0, y1, z0, z1), n in zones:
        for _ in range(n):
            if mesh is None:
                ob = build_boxes("Firefly", [((0, 0, 0), (1, 1, 1), "firefly", .1, None)])
                mesh = ob.data
            else:
                ob = bpy.data.objects.new("Firefly", mesh)
                bpy.context.scene.collection.objects.link(ob)
            ob.scale = (r.uniform(.016, .036),) * 3
            p = Vector((r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(z0, z1)))
            while any((p - Vector(c)).length < 3.6 for s in SHOTS for c in s["cam"]):       # never right in the lens
                p = Vector((r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(z0, z1)))
            for a in range(3):
                fc = keys(ob, "location", a, [(0, p[a], "LINEAR"), (END, p[a] + r.uniform(-1.5, 1.5) * (.3 if a == 2 else 1), "LINEAR")])
                m = fc.modifiers.new("NOISE")
                m.scale, m.strength, m.phase = r.uniform(26, 48), .7, r.random() * 100
    leaf = None
    for _ in range(80):
        if leaf is None:
            ob = build_boxes("Leaf", [((0, 0, 0), (.09, .09, .02), "leaves_pink", .003, None)])
            leaf = ob.data
        else:
            ob = bpy.data.objects.new("Leaf", leaf)
            bpy.context.scene.collection.objects.link(ob)
        x, y, per, ph = r.uniform(-18, 12), r.uniform(-8, 14), r.randint(110, 190), r.randint(0, 150)
        pts = []
        for f in range(-ph, END, per):
            pts += [(f, 6.5, "LINEAR"), (f + per - 1, .05, "CONSTANT")]
        keys(ob, "location", 2, pts)
        for a, v in ((0, x), (1, y)):
            m = keys(ob, "location", a, [(0, v, "CONSTANT")]).modifiers.new("NOISE")
            m.scale, m.strength, m.phase = 40, 1.6, r.random() * 90
        for a in range(3):
            keys(ob, "rotation_euler", a, [(0, 0, "LINEAR"), (END, r.uniform(-40, 40), "LINEAR")])


# ------------------------------------------------------------------------------------------------------- cameras
# start, camera A>B, target A>B, lens, f-stop, focus (actor or point), faces to protect, optional (from, to, amount) shakes
SHOTS = [
    dict(f=0, cam=((3.2, -6.2, 1.5), (3.2, -5.9, 1.9)), at=((3.2, -2, 1.45), (3.2, -2, 2.4)), lens=28, fs=2.8, focus="milo", who=("milo",)),
    dict(f=66, cam=((3.0, -9.6, 1.6), (3.0, -8.9, 1.8)), at=((3.0, 0, 3.3), (3.0, 0, 3.8)), lens=27, fs=5.6, focus="milo", who=()),
    dict(f=144, cam=((3.4, -6.7, 1.6), (3.4, -6.2, 1.6)), at=((3.4, -2, 1.75), (3.4, -2, 1.8)), lens=28, fs=2.8, focus="milo", who=("milo",)),
    dict(f=210, cam=((-.2, -5.4, 1.4), (.1, -5.6, 2.6)), at=((-.2, -1, 1.6), (.2, -1, 5.1)), lens=26, fs=3.2, focus="jax", who=("jax",)),
    dict(f=276, cam=((2.2, -5.6, 1.5), (2.3, -5.2, 1.6)), at=((2.3, -1.4, 1.8), (2.4, -1.4, 1.9)), lens=28, fs=3.2, focus="grandma", who=()),
    dict(f=342, cam=((2.55, -7.7, 1.7), (2.6, -7.3, 1.7)), at=((2.55, -1, 2.5), (2.6, -1, 2.5)), lens=27, fs=4, focus="milo", who=("milo",)),
    dict(f=414, cam=((2.1, -7.1, 1.6), (2.15, -6.7, 1.6)), at=((2.15, -1.7, 1.75), (2.2, -1.7, 1.8)), lens=27, fs=4, focus="milo", who=("milo", "baker")),
    dict(f=486, cam=((-4.9, -11.4, 1.7), (-4.8, -9.6, 1.6)), at=((-4.8, -4.6, 1.9), (-4.7, -4.6, 1.7)), lens=29, fs=4, focus="greg", who=("greg",), fill=3),
    dict(f=558, cam=((-3.9, -7.7, 1.6), (-3.9, -6.8, 1.55)), at=((-3.85, -4, 1.5), (-3.85, -4, 1.45)), lens=31, fs=2.8, focus="greg", who=("greg",), fill=4),
    dict(f=624, cam=((-4.85, -10.1, 1.6), (-4.85, -9.7, 1.6)), at=((-4.85, -4.8, 1.6), (-4.85, -4.8, 1.6)), lens=30, fs=4, focus="greg", who=("greg", "milo"), fill=3.5),
    dict(f=696, cam=((-4.7, -10.4, 1.7), (-4.9, -11.4, 1.8)), at=((-4.7, -5, 1.7), (-4.9, -5, 2.4)), lens=28, fs=4, focus="greg", who=("milo",), fill=3.5),
    dict(f=756, cam=((3.0, -7.6, 1.2), (3.0, -7.4, 1.3)), at=((3.0, 1, 3.4), (3.0, 1, 7.0)), lens=26, fs=5.6, focus=(2.6, -.5, 3), who=()),
    dict(f=828, cam=((3.4, -9.2, 1.5), (3.4, -10.2, 1.4)), at=((3.5, 3, 3.6), (3.5, 3, 5.6)), lens=24, fs=5.6, focus="milo", who=("milo@890",), shake=((832, 846, .12),)),
    dict(f=906, cam=((1.2, -6.8, 74.2), (1.2, -6.5, 74.3)), at=((1.2, -2, 73.7), (1.2, -2, 73.8)), lens=28, fs=5.6, focus="grandma", who=("grandma",)),
    dict(f=972, cam=((-8.7, -11.6, 1.8), (-5.2, -11.2, 1.8)), at=((-8.6, -5.8, 2.1), (-5.0, -5.8, 2.0)), lens=29, fs=4, focus="milo", who=("milo",)),
    dict(f=1044, cam=((-4.0, -8.6, 1.7), (-3.95, -7.7, 1.6)), at=((-4.0, -4.2, 1.85), (-3.9, -4.2, 1.5)), lens=30, fs=3.2, focus="milo", who=("milo@1054",), shake=((1071, 1082, .16),), fill=4),
    dict(f=1092, cam=((3.4, -9.6, 2.6), (3.4, -8.6, 2.5)), at=((3.4, 1, 3.2), (3.4, 0, 1.9)), lens=24, fs=5.6, focus="baker", who=(), shake=((1104, 1126, .5),)),
    dict(f=1158, cam=((-4.0, -8.4, 1.6), (-3.95, -7.7, 1.6)), at=((-3.95, -4, 1.55), (-3.9, -4, 1.5)), lens=30, fs=3.2, focus="milo", who=("milo",), fill=4),
    dict(f=1218, cam=((-4.9, -10.2, 1.6), (-4.9, -9.8, 1.6)), at=((-4.9, -4.8, 1.7), (-4.9, -4.8, 1.65)), lens=30, fs=4, focus="milo", who=("milo", "jax"), fill=3.5),
    dict(f=1290, cam=((-3.9, -7.7, 1.6), (-3.9, -6.8, 1.55)), at=((-3.85, -4, 1.5), (-3.85, -4, 1.45)), lens=31, fs=2.8, focus="milo", who=("milo",), fill=4),
    dict(f=1350, cam=((-4.1, -8.0, 1.6), (-4.3, -9.6, 1.65)), at=((-4.0, -4, 1.5), (-4.3, -4, 1.95)), lens=29, fs=4, focus="milo", who=("milo",), fill=4),
]


def build_cameras(cast):
    sc = bpy.context.scene
    d = bpy.data.lights.new("Face_fill", "AREA")
    d.size, d.color = 1.6, (1, .93, .84)
    fill = bpy.data.objects.new("Face_fill", d)
    sc.collection.objects.link(fill)
    fill.visible_camera = False
    aim = bpy.data.objects.new("Face_fill_aim", None)
    sc.collection.objects.link(aim)
    tr = fill.constraints.new("TRACK_TO")
    tr.target, tr.track_axis, tr.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    posk, aimk, enk = [], [], []
    for i, s in enumerate(SHOTS):
        f0 = s["f"]
        f1 = SHOTS[i + 1]["f"] if i + 1 < len(SHOTS) else END
        cd = bpy.data.cameras.new(f"Shot_{i + 1:02d}")
        cam = bpy.data.objects.new(cd.name, cd)
        tgt = bpy.data.objects.new(f"{cd.name}_target", None)
        for o in (cam, tgt):
            sc.collection.objects.link(o)
        cd.sensor_fit, cd.sensor_height, cd.lens, cd.clip_end = "VERTICAL", 36, s["lens"], 2500
        # aim the target at the middle of the Shorts safe zone, not at the middle of the frame
        cd.shift_x, cd.shift_y = .034, -.075
        keyvec(cam, "location", [(f0, s["cam"][0], "SINE"), (f1, s["cam"][1], "CONSTANT")])
        keyvec(tgt, "location", [(f0, s["at"][0], "SINE"), (f1, s["at"][1], "CONSTANT")])
        for a in range(3):                                      # a little handheld life
            m = fcurve(tgt, "location", a).modifiers.new("NOISE")
            m.scale, m.strength, m.phase = 30, .05, i * 13 + a * 5
            for a0, a1, amount in s.get("shake", ()):               # footsteps you can feel
                m = fcurve(tgt, "location", a).modifiers.new("NOISE")
                m.scale, m.strength, m.phase = 2.6, amount, a * 7
                m.use_restricted_range, m.frame_start, m.frame_end, m.blend_out = True, a0, a1, (a1 - a0) * .7
        c = cam.constraints.new("TRACK_TO")
        c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
        cd.dof.use_dof, cd.dof.aperture_fstop = True, s["fs"]
        if isinstance(s["focus"], str):
            who = cast[s["focus"]]
            cd.dof.focus_object = who.rig
            cd.dof.focus_subtarget = "Head"
        else:
            cd.dof.focus_distance = (Vector(s["focus"]) - Vector(s["cam"][0])).length
        sc.timeline_markers.new(f"Shot {i + 1}", frame=f0).camera = cam
        if i == 0:
            sc.camera = cam
        a, b = Vector(s["cam"][1]), Vector(s["at"][1])              # soft light on the faces, just off camera
        near = a + (b - a) * min(.45, 2.2 / (b - a).length)
        p, e = near + Vector((-1.3, 0, 1.0)), min(60, 3.2 * (b - near).length ** 2) * s.get("fill", 1)
        posk.append((f0, p, "CONSTANT"))
        aimk.append((f0, s["at"][0], "CONSTANT"))
        enk.append((f0, e, "CONSTANT"))
    keyvec(fill, "location", posk)
    keyvec(aim, "location", aimk)
    keys(d, "energy", 0, enk)


# ----------------------------------------------------------------------------------------------- checks and render
def check_framing(cast):
    """Every protected head must be inside the safe zone and visible from the camera, every 4 frames."""
    from bpy_extras.object_utils import world_to_camera_view
    sc, bad = bpy.context.scene, 0
    for i, s in enumerate(SHOTS):
        f1 = SHOTS[i + 1]["f"] if i + 1 < len(SHOTS) else END
        for spec in s["who"]:
            who, _, since = spec.partition("@")
            lo, hi, notes = [9, 9], [-9, -9], []
            for f in range(int(since or s["f"]), f1, 4):
                sc.frame_set(f)
                dg = bpy.context.evaluated_depsgraph_get()
                cam = next(m.camera for m in sorted(sc.timeline_markers, key=lambda m: -m.frame) if m.frame <= f)
                cam_eval = cam.evaluated_get(dg)
                rig = cast[who].rig
                mw = rig.matrix_world @ rig.pose.bones["Head"].matrix
                pts = [mw @ (Vector((x, y, z)) * PX) for x in (-4, 4) for y in (0, 8) for z in (-4, 4)]
                uv = [world_to_camera_view(sc, cam_eval, p) for p in pts]
                xs, ys = [p.x for p in uv], [1 - p.y for p in uv]
                lo = [min(lo[0], *xs), min(lo[1], *ys)]
                hi = [max(hi[0], *xs), max(hi[1], *ys)]
                if min(xs) < SAFE[0] or max(xs) > SAFE[1] or min(ys) < SAFE[2] or max(ys) > SAFE[3]:
                    notes.append(f"{f}:out")
                eye = cam_eval.matrix_world.translation
                mid = mw @ (Vector((0, 4, 4.4)) * PX)
                hit, loc, _, _, ob, _ = sc.ray_cast(dg, eye, (mid - eye).normalized())
                if hit and not ob.hide_render and (loc - mid).length > .5 and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Loaf")):
                    notes.append(f"{f}:behind {ob.name}")
            bad += len(notes)
            print(f"CHECK shot {i + 1:2d} {who:5s} x {lo[0]:.2f}-{hi[0]:.2f}  y {lo[1]:.2f}-{hi[1]:.2f}  "
                  f"{'OK' if not notes else 'PROBLEM ' + ' '.join(notes[:8])}")
    print("CHECK", "all faces clear" if not bad else f"{bad} problem samples")
    return bad


def use_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            return kind
    return None


def mp4_settings(sc, path):
    r = sc.render
    r.filepath = str(path)
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    r.ffmpeg.constant_rate_factor, r.ffmpeg.ffmpeg_preset, r.ffmpeg.gopsize = "HIGH", "GOOD", 12


def setup_render(args, out):
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine = "CYCLES"
    gpu = None if args.cpu else use_gpu()
    c.device = "GPU" if gpu else "CPU"
    print("Render device:", gpu or "CPU")
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = args.samples, True, .02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 5, 3, 2, 2
    c.sample_clamp_indirect = 4
    c.caustics_reflective = c.caustics_refractive = False
    r.use_persistent_data = True
    # smooth motion at 24 fps; the shutter opens ON the frame, so nothing smears across a camera cut
    r.use_motion_blur, r.motion_blur_shutter, r.motion_blur_position = True, .45, "START"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, args.scale
    r.fps, sc.frame_start, sc.frame_end = FPS, args.start, args.end
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = .1
    # glow on bright things
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl, gl, co = (nt.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
    gl.glare_type, gl.quality, gl.threshold, gl.size, gl.mix = "FOG_GLOW", "HIGH", 1.4, 7, -.35
    nt.links.new(rl.outputs["Image"], gl.inputs[0])
    nt.links.new(gl.outputs[0], co.inputs[0])
    mp4_settings(sc, out / "in_this_town_gravity.mp4")       # for Render Animation in the Blender window


def encode(args, out, frames):
    """PNG frames (and the voiceover, if given) to MP4, with Blender's own encoder."""
    sc = bpy.data.scenes.new("Encode")
    sc.render.resolution_x = int(1080 * args.scale / 100) // 2 * 2
    sc.render.resolution_y = int(1920 * args.scale / 100) // 2 * 2
    sc.render.resolution_percentage = 100
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, args.start, args.end
    sc.view_settings.view_transform = "Standard"                # AgX is already in the PNGs
    seq = sc.sequence_editor_create().sequences
    strip = seq.new_image("frames", str(frames[0]), 1, args.start, fit_method="FIT")
    for f in frames[1:]:
        strip.elements.append(f.name)
    mp4 = out / "in_this_town_gravity.mp4"
    mp4_settings(sc, mp4)
    if args.vo:
        seq.new_sound("vo", str(Path(args.vo).resolve()), 2, 0)
        sc.render.ffmpeg.audio_codec, sc.render.ffmpeg.audio_bitrate = "AAC", 192
    bpy.ops.render.render(animation=True, scene=sc.name)
    print("Saved", mp4)


def main():
    args = parse_args()
    global bpy, np, Vector, Euler, TEMPLATE, MATS
    import bpy
    import numpy as np
    from mathutils import Euler, Vector

    if bpy.app.background or not bpy.data.filepath:
        for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras,
                     bpy.data.armatures, bpy.data.actions, bpy.data.images):
            for item in list(coll):
                coll.remove(item)
        bpy.context.scene.timeline_markers.clear()
    out = Path(args.out).resolve()
    TEMPLATE = box_template()
    tex = make_textures()
    img = {k: make_image(k, v) for k, v in tex.items()}
    MATS = {k: make_material(k, img[k]) for k in tex}
    build_sky()
    build_town()
    homes = {n: house(n, look, PLOTS[n]) for n, look in HOMES.items()}
    cast = cast_and_animate()
    build_action_props(cast, homes)
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_gravity.blend"))
    if args.check:
        check_framing(cast)
        return
    if not bpy.app.background:
        print("Scene is ready. Render > Render Animation writes the MP4.")
        return
    out.mkdir(parents=True, exist_ok=True)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    if args.preview:
        for f in args.preview:
            sc.frame_set(f)
            sc.render.filepath = str(out / f"preview_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        return
    folder = out / f"frames_{args.scale}"
    sc.render.filepath = str(folder / "f_")
    sc.render.use_overwrite, sc.render.use_placeholder = False, args.share
    if not args.share:                                          # empty files left by a stopped --share render
        for f in folder.glob("f_*.png"):
            if not f.stat().st_size:
                f.unlink()
    bpy.ops.render.render(animation=True)
    frames = [folder / f"f_{f:04d}.png" for f in range(args.start, args.end + 1)]
    missing = [f.name for f in frames if not f.exists() or not f.stat().st_size]
    if missing:
        print(f"{len(missing)} frames are not finished yet (first: {missing[0]}). Run the same command again.")
        return
    encode(args, out, frames)


if __name__ == "__main__":
    main()
