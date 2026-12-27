"""In This Town: "Tomorrow you shows up" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, daytime).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_tomorrow.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 960              still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions; the last shot loops into the first)
    00.10-02.80  In this town, if you put something off, tomorrow you shows up.
    03.10-05.50  And he's mad. It was one bag of trash.
    05.85-08.30  Jax skipped leg day. This is tomorrow Jax.
    08.60-11.30  The baker forgot his dough. Tomorrow baker is still inside it.
    11.60-14.10  Grandma never puts anything off. So there's only one Grandma.
    14.35-17.10  But me? Dishes, tomorrow. Laundry, tomorrow. Taxes, tomorrow.
    17.35-19.80  By Friday there were nine of me. And one bathroom.
    20.10-22.50  They made a group chat. I'm not in it.
    22.85-25.60  Then one came from next year. He won't say what happened to our eyebrows.
    25.85-28.30  Then one came from ten years. He just hugged my knees and cried.
    28.60-31.30  And then the oldest one showed up. The beard got here first.
    31.60-33.80  He came eighty years to tell me one thing.
    34.20-35.80  "Bro. The trash."
    36.10-38.80  Nobody ever took it out. In his time, it's the mayor.
    39.20-41.20  And it followed him here.
    41.60-44.00  So all of us finally took out the trash. Together.
    44.40-46.80  And one by one, they went home. It was kind of sad.
    47.10-49.00  Then my arm started disappearing.
    49.40-51.60  Because I'm not the real me. I'm tomorrow.
    51.90-54.50  The real me has been on this couch the whole time.
    54.90-57.30  We saved the whole town. He said he'd thank me...
    58.00-58.80  "...tomorrow."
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
    p = argparse.ArgumentParser(prog="in_this_town_tomorrow.py", description="Build and render the short.")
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
    t["wool"] = speckle("wo", ["e4e0d6", "ece8de", "d9d4c8"])
    t["wool2"] = speckle("wo2", ["f6f3ec", "fbf9f4", "ece8de"])
    t["metal"] = speckle("me", ["6f7686", "666d7d", "79808f"])
    for name, c in (("gold", "ffc62e"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
                    ("wax", "efe6cf"), ("red", "d8433b"), ("cloud", "ffffff"), ("pinknose", "e8a0a0"), ("firefly", "fff6d8"), ("bread", "c98a45"), ("carrot", "ff7a22"), ("steam", "e8eef8"), ("petal", "f4d35e"), ("blade", "5a9c40"), ("halo", "ffe28a"), ("bag", "3f9a5c"), ("bagd", "2c7544"), ("dough", "f0dcae"), ("portal", "9a2cff"), ("portal2", "3a1a78"), ("portal3", "6a34c8"),
                    ("screen", "a8e4ff"), ("bubble", "3d8bff"), ("tear", "6cc4ff"), ("greybeard", "d0d0d8")):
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
           "halo": (1.2, .5, 0), "bag": (0, .38, 0), "portal": (.7, .5, 0), "portal2": (.5, .6, 0), "portal3": (.8, .6, 0), "screen": (1.2, .4, 0),
           "tear": (.4, .2, 0),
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
      "legw": [(b, "scale", i, float) for b in ("Leg.L", "Leg.R") for i in (0, 2)],
      "goneL": [("Arm.L", "scale", i, float) for i in range(3)], "goneR": [("Arm.R", "scale", i, float) for i in range(3)],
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
DEFAULT = {"legw": 1.0, "eyes": 1.0, "mouthw": 1.0, "mouth": 0.35, "sq": 1.0, "head": 1.0}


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
    if look.get("beard"):                                   # the further from the future, the longer
        n = look["beard"]
        b += [("Head", (0, -4.15, 24.2), (8.6, 1, 1.5), hair), ("Head", (1.7, -4.3, 26.85), (2.8, .7, .8), hair), ("Head", (-1.7, -4.3, 26.85), (2.8, .7, .8), hair),
              ("Head", (0, -3.7, 23.2 - n * .3), (6, 2, 1 + n * .6), hair)]
        for x in (1, -1):
            b += [("Head", (x * 3.5, -4.15, 25.6), (1.6, 1, 2.6), hair), ("Head", (x * 4.1, -1.4, 25.8), (.8, 5, 4), hair)]
        if n > 2:
            b += [("Head", (0, -4.0, 23.2 - n * .55), (4, 2, 1 + n * .9), hair)]
    if look.get("bun"):
        b += [("Head", (0, 0, 32.6), (8.6, 8.6, 1.4), hair), ("Head", (0, 1.4, 35), (4.4, 4.4, 3.6), hair), ("Head", (0, 4.2, 28.6), (8.6, 1, 7), hair)]
    if look.get("frames"):
        for x in (2, -2):
            b += [("Glasses", (x + dx, -4.55, 28 + dz), (w, .3, h), look["frames"]) for dx, dz, w, h in
                  ((0, 1.35, 3.3, .45), (0, -1.35, 3.3, .45), (1.45, 0, .45, 2.8), (-1.45, 0, .45, 2.8))]
            b += [("Glasses", (x * 2.12, -2.2, 28.6), (.3, 4.6, .5), look["frames"])]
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


# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="5e3519", brow="3f2411", eye="2c6e6a", top="f47a1c",
            trim="c4560d", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1, beard=1, frames="1b1d26")
JAX = dict(skin="dba87f", nose="c99168", blush="e88f7a", hair="e3c25a", brow="b08f34", eye="3f6fae", top="4fa36b", trim="3a8053",
           legs="6b5a48", shoe="f0ede4", quiff=1, pocket=1)
BAKER = dict(skin="c98f6b", nose="b67c58", hair="33241c", brow="2a1c15", eye="3a2a1c", top="f3efe6", trim="d8433b", legs="4a4a5a",
             shoe="2a2622", toque=1, tache=1)
GRANDMA = dict(skin="efc6a8", nose="dfae8d", blush="f0a090", hair="a9afc2", brow="8d93a6", eye="5a6f8f", top="a96bb5", trim="8a4f98",
               legs="7a5a88", shoe="4a3048", bun=1, frames="ffc62e")
YEAR = dict(MILO, brow="e8b48c", hair="33241c", top="c8641e", trim="7a4018", beard=3)         # something happened
TEN = dict(MILO, hair="7d6a5c", brow="6b5a4e", top="e26d1c", trim="a84c10", beard=6)
OLD = dict(MILO, hair="e4e4ea", brow="d6d6de", top="d4661e", trim="98480f", legs="5a6078", beard=17)
AWAY = dict(x=0, y=25, z=-60)                               # under the ground, where nobody can see
COUCH = (2.25, -1.45)
SIT = dict(z=-.15, legL=84, legR=84, lean=-10)


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), *((f"me{i}", MILO, 1) for i in range(1, 9)), ("real", MILO, 1), ("year", YEAR, 1), ("ten", TEN, 1), ("old", OLD, .9),
          ("jax", JAX, 1), ("jax2", JAX, 1), ("baker", BAKER, 1.02), ("baker2", BAKER, 1.02), ("grandma", GRANDMA, .84))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("6fae7a", "7c2f26"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, beard=0, frames=None, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -60), 0, .96 + .03 * (i % 3))
    milo, real, year, ten, old, jax, jax2, baker, baker2, grandma = (c[n] for n in "milo real year ten old jax jax2 baker baker2 grandma".split())
    me, folk = [c[f"me{i}"] for i in range(1, 9)], [c[f"t{i}"] for i in range(3)]
    everyone = list(c.values())
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0, legw=1, goneL=1, goneR=1)

    def place(a, f, x, y, yaw=0, **k):
        a.put(f, **{**rest, "x": x, "y": y, "yaw": yaw, **k})

    def cut(f, *stay):
        """A new shot: everybody who is not in it leaves the set."""
        for a in everyone:
            if a not in stay:
                a.put(f, **AWAY)

    def talk(a, f0, f1, big=1.0, rest_mouth=.3):
        for i, f in enumerate(range(f0, f1 - 2, 4)):
            a.to(f, f + 3, "SINE", mouth=big * (1, .35, .8, .25)[i % 4], mouthw=(1.1, 1.3, .9, 1.2)[i % 4])
        a.to(f1, f1 + 3, "SINE", mouth=rest_mouth, mouthw=1)

    def wave(a, f0, f1, ch, lo, hi, per=4):
        for i, f in enumerate(range(f0, f1 - per + 1, per)):
            a.to(f, f + per, "SINE", **{ch: hi if i % 2 == 0 else lo})

    def arrive(a, f, x, y, yaw=0, **k):
        """Jump out of a portal that stands .9 m behind the landing spot."""
        place(a, f, x, y + .8, yaw, z=.25, **k)
        a.to(f, f + 7, "SINE", y=y)
        a.to(f, f + 3, "QUART", z=.55)
        a.k["z"][-1] = (f + 3, .55, "QUAD")
        a.k["z"].append((f + 7, 0, "CONSTANT"))
        a.cur["z"] = 0
        a.to(f + 7, f + 9, "SINE", sq=.84)
        a.to(f + 9, f + 14, sq=1)

    cx, cy = COUCH
    # 1 | 0-72 | "In this town, if you put something off, tomorrow you shows up."
    cut(0, real, milo)
    place(real, 0, cx, cy, 0, **SIT, armL=20, armR=60, outR=30, mouth=.9, mouthw=1.4, eyes=.7, brow=-.2)
    talk(real, 1, 13, .9)
    wave(real, 1, 13, "outR", 20, 50, 4)                                        # later
    milo.put(0, **AWAY)
    arrive(milo, 20, 4.1, -1.75, -48, angry=20, brow=-.4, mouth=1.2, mouthw=1.4, armR=30)
    milo.to(30, 34, armR=96, outR=0)
    real.to(23, 27, turn=42, eyes=1.5, brow=1.3, mouth=1.2, mouthw=.8, armR=10, outR=20, side=-6)
    talk(milo, 34, 52, 1.2, .3)
    wave(milo, 36, 52, "armR", 80, 104, 4)
    milo.to(56, 60, turn=44, armR=5, eyes=.7, angry=6, mouth=.2)                # looks at us

    # 2 | 72-138 | "And he's mad. It was one bag of trash."
    cut(72, real, milo)
    place(milo, 72, 2.55, -1.9, 22, angry=22, brow=-.4, mouth=1.4, mouthw=1.4, armL=80, armR=40, outR=40)
    talk(milo, 74, 98, 1.5, .4)
    wave(milo, 74, 98, "armL", 66, 96, 4)
    wave(milo, 74, 98, "side", -6, 6, 5)
    milo.to(102, 106, turn=-22, eyes=.65, angry=10, armL=70, mouth=.25)
    place(real, 72, 1.0, .2, 14, **{**SIT, "z": -.15}, eyes=.8, brow=-.1, turn=20)
    # 3 | 138-204 | "Jax skipped leg day. This is tomorrow Jax."
    cut(138, jax, jax2)
    place(jax, 138, 2.15, -1.9, 6, armL=150, armR=150, outL=-26, outR=-26, mouth=.9, mouthw=1.6, brow=.6)
    wave(jax, 140, 160, "armL", 140, 165, 5)
    wave(jax, 140, 160, "armR", 165, 140, 5)
    jax.to(166, 170, turn=46, eyes=1.5, brow=1.3, mouth=1.2, mouthw=.8)
    jax.to(176, 180, nod=24, armL=10, armR=10, outL=10, outR=10)
    arrive(jax2, 160, 4.05, -1.9, -6, legw=.24, goneL=1.3, goneR=1.3, outL=35, outR=35, eyes=1.1, mouth=.4)
    wave(jax2, 170, 202, "side", -9, 9, 4)
    jax2.to(180, 184, nod=22, eyes=.7, brow=-.3)
    jax2.to(192, 196, nod=0, angry=14, turn=-40)

    # 4 | 204-276 | "The baker forgot his dough. Tomorrow baker is still inside it."
    cut(204, baker, baker2)
    place(baker, 204, 2.08, -1.9, 0, mouth=.9, brow=.8, armR=130, outR=-20)
    talk(baker, 206, 222, .9)
    baker.to(232, 236, turn=48, eyes=1.5, brow=1.3, armL=150, armR=150, outL=-22, outR=-22, mouth=1.5, mouthw=.8)
    place(baker2, 204, 4.0, 7, 0, z=-60)
    place(baker2, 230, 4.0, -.6, 0, z=.62, armL=60, armR=60, outL=70, outR=70, angry=16, brow=-.4, mouth=.6)
    baker2.to(230, 238, "SINE", y=-1.35)
    wave(baker2, 238, 274, "side", -7, 7, 5)
    wave(baker2, 238, 274, "armL", 40, 110, 5)
    wave(baker2, 238, 274, "armR", 110, 40, 5)
    talk(baker2, 244, 268, 1.3)

    # 5 | 276-342 | "Grandma never puts anything off. So there's only one Grandma."
    cut(276, grandma)
    place(grandma, 276, 2.35, -2, 10, armL=60, armR=70, outL=-20, outR=-20, brow=.4, mouth=.7, mouthw=1.5)
    wave(grandma, 278, 298, "yaw", -24, 30, 4)
    grandma.to(300, 305, yaw=0, armR=20, armL=20, outL=60, turn=0)
    grandma.to(312, 317, turn=48, eyes=.7)                                       # anybody coming? no.
    grandma.to(326, 331, turn=0, mouthw=1.7, mouth=.8, brow=.9, eyes=.5, armL=150, outL=-26)

    # 6 | 342-414 | "But me? Dishes, tomorrow. Laundry, tomorrow. Taxes, tomorrow."
    cut(342, milo, *me[:3])
    place(milo, 342, 2.98, -2.7, 0, eyes=.8, brow=.5, mouth=.8, mouthw=1.4)
    for f in (356, 374, 392):
        milo.to(f - 2, f + 2, armL=55, armR=55, outL=70, outR=70, tilt=8, eyes=.5, mouth=.9)      # tomorrow
        milo.to(f + 7, f + 11, armL=5, armR=5, outL=5, outR=5, tilt=0, eyes=.8, mouth=.3)
    for a, f, x, y, yaw in ((me[0], 359, 1.75, -1.5, 34), (me[1], 377, 4.32, -1.5, -34), (me[2], 395, 3.68, -.5, -14)):
        a.put(342, **AWAY)
        arrive(a, f, x, y, yaw, angry=20, brow=-.4, mouth=1.1, armR=78, armL=78, outL=-8, outR=-8)
        talk(a, f + 12, 413, 1.2)

    # 7 | 414-480 | "By Friday there were nine of me. And one bathroom."
    cut(414, milo, *me)
    for i, a in enumerate([*me[::-1], milo]):
        place(a, 414, 1.95 + i * .31, 1.9 - i * .56, -32, brow=.6, mouth=.3, armL=30, armR=30, outL=-22, outR=-22)
        wave(a, 415 + i % 3, 452, "side", -5, 5, 4 + i % 3)
        a.to(452 + i, 456 + i, turn=(26, 40)[i % 2], eyes=(.6, .8)[i % 2])
    for k in range(3):
        me[7].to(420 + k * 12, 423 + k * 12, "SINE", armR=100)                  # knock knock
        me[7].to(424 + k * 12, 427 + k * 12, "SINE", armR=78)
    milo.to(462, 466, turn=32, eyes=1.4, brow=1.2, angry=-12)

    # 8 | 480-546 | "They made a group chat. I'm not in it."
    cut(480, milo, *me[:5])
    place(milo, 480, 1.9, -2.3, 30, mouth=.3, eyes=1.1, brow=.6)
    for i, (a, x, y, yaw) in enumerate(zip(me, (3.3, 4.35, 2.9, 3.9, 4.75), (-1.7, -1.8, -.3, -.2, -.4), (0, -10, 6, 0, -14))):
        place(a, 480, x, y, yaw, armR=82, outR=-26, nod=24, eyes=.8, mouth=.7, mouthw=1.5)
        a.shake(488 + i * 3, 500 + i * 3, "side", 3)                            # that was a good one
        a.to(514 + i, 518 + i, turn=-44, nod=0, eyes=1.1, mouth=.2, mouthw=1, armR=40, outR=30)
    milo.to(498, 503, lean=14, x=2.15, nod=8)                                    # just looking
    milo.to(520, 524, lean=0, x=1.9, eyes=1.4, brow=1.2, nod=0)
    milo.to(530, 534, turn=-30, eyes=.55, brow=-.2, angry=-14)

    # 9 | 546-618 | "Then one came from next year. He won't say what happened to our eyebrows."
    cut(546, milo, year)
    place(milo, 546, 2.15, -2, 14, mouth=.4, eyes=1.1, brow=.5)
    arrive(year, 552, 4.05, -2, -8, eyes=1.6, mouth=.3, armL=8, armR=8)
    milo.to(562, 566, turn=30, eyes=1.4, brow=1.2)
    talk(milo, 568, 584, .9)
    milo.to(584, 588, armR=142, outR=16, turn=10, eyes=1.5)                     # still there
    wave(milo, 588, 602, "brow", .4, 1.6, 3)
    year.to(586, 590, turn=-40)
    year.shake(592, 608, "turn", 13)                                            # no
    year.to(610, 614, turn=0, eyes=1.7)

    # 10 | 618-684 | "Then one came from ten years. He just hugged my knees and cried."
    cut(618, milo, ten)
    place(milo, 618, 2.6, -2.1, 0, eyes=1.3, brow=1, mouth=.4, turn=30)
    place(ten, 618, 4.6, -2.1, -90, z=0, eyes=.8, brow=.7, angry=-20, mouth=.9, mouthw=1.4)
    ten.to(624, 634, "SINE", x=3.42, z=-.60, legL=-86, legR=-86, armL=84, armR=84, outL=-6, outR=-6)
    ten.to(636, 640, turn=44, nod=-8, eyes=.35, mouth=1.5)
    wave(ten, 640, 682, "lean", 0, 5, 6)
    talk(ten, 641, 680, 1.6)
    milo.to(634, 638, turn=26, nod=22, eyes=1.5, armL=60, armR=60, outL=60, outR=60, mouth=.8, mouthw=.8)
    milo.to(654, 659, armL=22, outL=26, armR=5, outR=5)                         # there, there
    wave(milo, 660, 682, "armL", 14, 30, 5)
    milo.to(662, 666, turn=0, nod=0, eyes=.8, brow=1, mouth=.2, angry=-12)

    # 11 | 684-756 | "And then the oldest one showed up. The beard got here first."
    cut(684, milo, old)
    place(milo, 684, 1.95, -1.7, 24, turn=22, eyes=1.1, brow=.6)
    milo.to(692, 696, nod=22, eyes=1.5, brow=1.3, mouth=.9, mouthw=.8)
    milo.jump(700, 708, .28)                                                    # it goes past his feet
    milo.to(714, 718, nod=0, turn=30)
    place(old, 684, 8.0, -1.6, -90, lean=20, nod=-12, armR=40, eyes=.45, brow=.2)
    old.walk(704, 740, 4.35, -1.7, swing=16, bounce=.04, step=7)
    old.to(742, 746, armR=40, yaw=-50)

    # 12 | 756-816 | "He came eighty years to tell me one thing."
    cut(756, milo, old)
    place(milo, 756, 2.3, -2, 30, eyes=1.2, brow=.9, turn=0)
    place(old, 756, 3.95, -2, -40, lean=12, armR=40, eyes=.4, brow=.3, nod=-6)
    wave(old, 758, 776, "armR", 34, 44, 6)
    old.to(780, 790, "SINE", lean=26, x=3.6, turn=-14, armL=110, outL=-24)
    milo.to(780, 790, "SINE", lean=14, turn=-14, nod=6, eyes=1.5, brow=1.3, mouth=.6, mouthw=.7)

    # 13 | 816-864 | "'Bro. The trash.'"
    cut(816, old)
    place(old, 816, 3.1, -2, 0, lean=6, nod=-4, eyes=.5, brow=.1, mouth=.2, armR=36)
    old.to(818, 822, eyes=1.2, brow=.8)
    old.to(822, 825, "SINE", mouth=1.5, mouthw=.9)                              # bro.
    old.to(830, 834, "SINE", mouth=.2)
    old.to(836, 839, "SINE", mouth=1.2, eyes=1.5, brow=1.2, angry=-10)          # the trash.
    old.to(842, 845, "SINE", mouth=.5, mouthw=1.3)
    old.to(848, 852, mouth=.2, mouthw=1)
    old.shake(836, 846, "turn", 5)

    # 14 | 864-936 | "Nobody ever took it out. In his time, it's the mayor."
    cut(864, *folk)
    for i, (a, x, y) in enumerate(zip(folk, (1.75, 4.75, 5.3), (-1.7, -1.8, -.1))):
        place(a, 864, x, y, (150, -150, -130)[i], armL=100, armR=100, outL=-20, outR=-20, mouth=.8, mouthw=1.5)
        wave(a, 866 + i, 934, "outL", -28, 14, 3)
        wave(a, 866 + i, 934, "outR", -28, 14, 3)
        a.jump(890 + i * 7, 898 + i * 7, .25)

    # 15 | 936-996 | "And it followed him here."
    cut(936, milo, old, *me[:4])
    for i, (a, x, y, yaw, f) in enumerate(((milo, 2.5, -3.2, 160, 958), (old, 3.9, -3.3, -160, 960), (me[0], 1.5, -1.9, 160, 955), (me[1], 5.0, -1.8, -160, 957),
                                           (me[2], .6, -.8, 150, 953), (me[3], 6.0, -.8, -150, 954))):
        place(a, 936, x, y, yaw, nod=-20, eyes=1.4, brow=1.2)
        a.to(f, f + 4, yaw=0 if a in (milo, old) else yaw * .25, nod=0, eyes=1.6, mouth=1.7, mouthw=.9, armL=150, armR=150, outL=-26, outR=-26, brow=1.5)
        wave(a, f + 5, 995, "armL", 130, 165, 3)
        wave(a, f + 5, 995, "armR", 165, 130, 3)
        if a not in (milo, old):
            a.walk(f + 5, 995, x * 1.7 - 2.2, y - 1.4, step=4, turn=False, bounce=.15)

    # 16 | 996-1062 | "So all of us finally took out the trash. Together."
    crew = [(milo, 3.1, -3.0), (me[0], 2.0, -2.5), (me[1], 4.25, -2.5), (me[2], 1.35, -1.3), (me[3], 4.95, -1.3), (year, 2.55, -1.1), (ten, 3.75, -1.1), (me[4], 1.7, .2), (me[5], 4.6, .2)]
    cut(996, *(a for a, *_ in crew))
    for a, x, y in crew:
        place(a, 996, x, y, 0, armL=172, armR=172, outL=4, outR=4, angry=16, mouth=.8, mouthw=1.6, eyes=.7)
        wave(a, 997, 1009, "side", -3, 3, 3)
        a.to(1010, 1019, "SINE", sq=.80, eyes=.3)
        a.to(1020, 1023, sq=1.12, eyes=1.3, mouth=1.8, mouthw=1, angry=0, brow=1)
        a.to(1024, 1030, sq=1, nod=-26)
        a.to(1040, 1044, nod=0, mouth=1, mouthw=1.6, armL=155, armR=155, outL=-28, outR=-28)
    for i, (a, *_) in enumerate(crew):
        a.jump(1045 + i % 4, 1055 + i % 4, .35)

    # 17 | 1062-1128 | "And one by one, they went home. It was kind of sad."
    row = [(me[0], 1.75, -1.8, 1078), (me[1], 4.6, -1.8, 1086), (year, 2.35, -.4, 1093), (ten, 4.0, -.4, 1099)]
    cut(1062, milo, *(a for a, *_ in row))
    place(milo, 1062, 3.15, -2.5, 0, mouth=.7, mouthw=1.6, brow=.6, armR=145, outR=-20)
    wave(milo, 1064, 1096, "outR", -40, -10, 4)
    for a, x, y, f in row:
        place(a, 1062, x, y, 0, mouth=.8, mouthw=1.5, brow=.7, armL=145, outL=-20)
        wave(a, 1063, f, "outL", -40, -10, 4)
        a.put(f, **AWAY)
    milo.to(1078, 1082, turn=-40)
    milo.to(1087, 1091, turn=40)
    milo.to(1101, 1106, turn=0, armR=60, outR=5, mouth=.3, mouthw=1, brow=.9, angry=-12)
    milo.to(1110, 1118, "SINE", armR=5, nod=14, eyes=.6)

    # 18 | 1128-1182 | "Then my arm started disappearing."
    cut(1128, milo)
    place(milo, 1128, 2.95, -2.3, 0, armL=70, outL=48, eyes=.9)
    milo.to(1134, 1138, turn=38, nod=6)
    milo.to(1142, 1160, "SINE", goneL=.02)
    milo.to(1146, 1150, eyes=1.6, brow=1.5, mouth=1.1, mouthw=.8)
    milo.to(1164, 1168, turn=0, nod=0, eyes=1.7, mouth=.5)

    # 19 | 1182-1242 | "Because I'm not the real me. I'm tomorrow."
    cut(1182, milo)
    place(milo, 1182, 3.05, -2.4, 0, goneL=.02, eyes=1.2, brow=1, mouth=.4, armR=60, outR=30)
    talk(milo, 1184, 1206, .8)
    milo.to(1206, 1222, "SINE", goneR=.02)
    talk(milo, 1210, 1224, .9)
    milo.to(1226, 1233, "SINE", turn=-52, look=-.4, eyes=1.4)                   # wait

    # 20 | 1242-1314 | "The real me has been on this couch the whole time."
    cut(1242, real)
    place(real, 1242, 3.05, cy, 0, **SIT, armR=60, outR=-24, armL=20, eyes=.45, brow=-.1, mouth=.7)
    wave(real, 1244, 1276, "mouth", .15, .9, 4)
    for f in (1250, 1270):
        real.to(f, f + 5, "SINE", armR=60)
        real.to(f + 6, f + 11, "SINE", armR=122, outR=20)
    real.to(1286, 1290, eyes=1, brow=.8, armR=20, outR=10)
    real.to(1292, 1296, armL=145, outL=-20, mouth=.7, mouthw=1.6, eyes=.7)        # sup
    wave(real, 1297, 1312, "outL", -38, -10, 4)

    # 21 | 1314-1380 | "We saved the whole town. He said he'd thank me..."
    cut(1314, real, milo)
    place(real, 1314, cx, cy, 0, **SIT, turn=30, eyes=.6, mouth=.3, armL=10, armR=20)
    place(milo, 1314, 4.0, -1.85, -30, goneL=.02, goneR=.02, angry=20, brow=-.3, mouth=1)
    talk(milo, 1316, 1340, 1.3)
    wave(milo, 1316, 1340, "side", -7, 7, 4)
    real.to(1346, 1351, armR=135, outR=-6, eyes=1, brow=.9, mouth=.6)           # one sec
    milo.to(1348, 1353, angry=-8, brow=1, eyes=1.3, mouth=.4)
    real.to(1364, 1372, "SINE", eyes=.3, nod=-14, mouth=1.8, mouthw=.9)         # yawn

    # 22 | 1380-1440 | "'...tomorrow.'"
    cut(1380, real, milo, me[0])
    place(real, 1380, cx, cy, 0, **SIT, armL=20, armR=60, outR=30, mouth=.4, eyes=.7, brow=-.2, turn=20)
    place(milo, 1380, 4.0, -1.85, -30, goneL=.02, goneR=.02, eyes=1.2, brow=.9)
    talk(real, 1391, 1405, 1.0)
    wave(real, 1391, 1405, "outR", 20, 50, 4)
    milo.to(1406, 1409, turn=30, eyes=.45, brow=-.5, mouth=.2)                  # of course
    milo.put(1416, **AWAY)
    me[0].put(1380, **AWAY)
    arrive(me[0], 1425, 4.1, -1.75, -48, angry=20, brow=-.4, mouth=1.4, mouthw=1.4, armR=60)
    real.to(1427, 1431, turn=42, eyes=1.5, brow=1.3, mouth=1.2, mouthw=.8, armR=10, outR=20)
    for a in everyone:
        a.bake()
    return c


# ------------------------------------------------------------------------------------------ props and particles
def hold(ob, actor, bone, loc, rot, *spans):
    """Put a prop on a character's bone for some frames (bone space: x side, y up, z front)."""
    con = ob.constraints.new("COPY_TRANSFORMS")
    con.target, con.subtarget, con.mix_mode = actor.rig, bone, "BEFORE_FULL"
    ob.location, ob.rotation_euler = loc, rot
    show(ob, *spans)
    return ob


def show(ob, *spans):
    """Visible only in these (first, last+1) spans; give two numbers for a single span."""
    spans = [spans] if isinstance(spans[0], int) else spans
    pts = [] if spans[0][0] == 0 else [(0, 1, "CONSTANT")]
    for a, b in spans:
        pts += [(a, 0, "CONSTANT"), (b, 1, "CONSTANT")]
    ob.hide_render = spans[0][0] > 0
    keys(ob, "hide_render", 0, pts)
    return ob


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
        show(ob, f, f + t)


def steam(pos, f0, f1, n=9, up=1.8, mat="steam", wide=.6):
    r = random.Random(f0 + 1)
    for i in range(n):
        s = r.uniform(.10, .20) * (.6 if mat == "portal" else 1)
        ob = build_boxes("Steam", [((0, 0, 0), (s, s, s), mat, s * .2, None)])
        x, y, per, ph = pos[0] + r.uniform(-wide, wide), pos[1] + r.uniform(-.2, .3), r.randint(26, 38), r.randint(0, 30)
        zs, ss = [], []
        for f in range(f0 - ph, f1, per):
            zs += [(f, pos[2], "LINEAR"), (f + per - 1, pos[2] + up, "CONSTANT")]
            ss += [(f, .3, "SINE"), (f + per // 2, 1.2, "SINE"), (f + per - 1, .05, "CONSTANT")]
        ob.location = (x, y, 0)
        keys(ob, "location", 2, zs)
        for a in range(3):
            keys(ob, "scale", a, ss)
        show(ob, f0, f1)


def portal(f0, f1, x, y, size=1.0, z=0.0, still=False):
    """A blocky ring that snaps open at f0 and shut at f1. Standing on the ground, facing the camera."""
    r, n, ring = 1.12, 0 if still else 9, []
    for k in range(20):
        a = k * math.pi / 10
        ring.append(((math.cos(a) * r, 0, math.sin(a) * r), (.32, .22, .32), "portal", .04, None))
    for i in range(n):
        for j in range(n):
            u, w = (i - 4) * .25, (j - 4) * .25
            if u * u + w * w < 1.1:
                ring.append(((u, .06, w), (.25, .06, .25), "portal2" if (i * 2 + j * 3) % 5 else "portal3", .004, None))
    ob = build_boxes("Portal", ring)
    ob.location = (x, y, z + 1.2 * size)
    for a in range(0 if still else 3):
        keys(ob, "scale", a, [(f0, .01, "BACK"), (f0 + 6, size, "CONSTANT"), (f1 - 5, size, "SINE"), (f1, .01, "CONSTANT")])
    keys(ob, "rotation_euler", 1, [(f0, 0, "LINEAR"), (f1, (f1 - f0) * .02, "CONSTANT")])
    if still:
        ob.scale = (size,) * 3
    show(ob, f0, f1)
    return ob


def bag(name="Trash", face=False):
    """A full trash bag, one metre tall. With a face it is also an elected official."""
    b = [((0, 0, .40), (.86, .62, .72), "bag", .09, None), ((0, 0, .36), (.70, .78, .60), "bag", .09, None), ((0, 0, .34), (.98, .46, .46), "bag", .09, None),
         ((0, 0, .80), (.50, .42, .18), "bag", .05, None), ((0, 0, .92), (.24, .24, .12), "petal", .02, None)]
    b += [((s * .15, 0, 1.03), (.20, .16, .16), "petal", .03, None) for s in (-1, 1)]
    if face:                                                # unimpressed, in a sash and a tie
        for s in (-1, 1):
            b += [((s * .16, -.40, .56), (.17, .05, .15), "white", .01, None), ((s * .15, -.43, .54), (.07, .04, .09), "shadow", .005, None),
                  ((s * .16, -.42, .625), (.20, .07, .06), "bagd", .005, None), ((s * .13, -.40, .375), (.05, .04, .05), "shadow", .003, None)]
        b += [((0, -.40, .35), (.24, .04, .04), "shadow", .003, None)]
        b += [((-.30 + k * .10, -.415, .06 + k * .035), (.11, .05, .10), "gold", .005, None) for k in range(7)]
    return build_boxes(name, b)


def flies(f0, f1, x, y, z, n=4, r=.5):
    q = random.Random(f0)
    for i in range(n):
        ob = build_boxes("Fly", [((0, 0, 0), (.05, .05, .05), "shadow", .005, None), ((0, .01, .03), (.12, .03, .01), "white", .001, None)])
        pts = [(f, (x + q.uniform(-r, r), y + q.uniform(-r, .1), z + q.uniform(-.2, .35)), "SINE") for f in range(f0, f1 + 7, 6)]
        keyvec(ob, "location", pts)
        show(ob, f0, f1)


def couch(x, *spans):
    y = COUCH[1]
    b = [((x, y - .02, .24), (2.0, .95, .36), "teal", .05, None), ((x, y + .40, .72), (2.2, .30, .90), "teal", .06, None)]
    b += [((x + s * .48, y - .06, .42), (.92, .86, .12), "cream", .04, None) for s in (-1, 1)]
    b += [((x + s * 1.1, y, .42), (.26, 1.05, .66), "teal", .06, None) for s in (-1, 1)]
    b += [((x + s * 1.0, y - .35, .04), (.14, .14, .08), "log", .01, None) for s in (-1, 1)]
    return show(build_boxes("Couch", b), *spans)


def build_action_props(cast, homes):
    C = "CONSTANT"
    cx, cy = COUCH
    # the couch, always with the same person on it
    couch(cx, (0, 72), (1314, END + 5))
    o = couch(cx, 72, 138)
    o.location = (1.0 - cx, .2 - cy, 0)
    couch(3.05, 1242, 1314)
    # the trash bag gets a little bigger every time you see it
    for f0, f1, x, y, s in ((0, 72, 3.62, -2.75, .55), (72, 138, 3.75, -2.1, .8), (342, 414, 1.55, -3.4, .62), (480, 546, 5.35, -2.6, .85), (546, 618, 3.1, .3, 1.15), (618, 684, 1.1, -.9, 1.4),
                            (756, 816, 5.1, .2, 1.9)):
        t = bag()
        t.location, t.scale = (x, y, 0), (s, s, s)
        show(t, f0, f1)
    flies(72, 138, 3.75, -2.2, 1.0)
    flies(0, 72, 3.62, -2.75, .7, 2, .3)
    flies(546, 618, 3.1, 0, 1.5, 3), flies(618, 684, 1.1, -1.2, 1.7, 3)
    # everybody who comes from tomorrow
    for f, end, x, y in ((16, 60, 4.1, -.85), (156, 190, 4.05, -1.0), (224, 262, 4.0, -.2), (355, 380, 1.75, -.6), (373, 398, 4.32, -.6), (391, 414, 3.68, .4), (548, 578, 4.05, -1.1), (1420, 1446, 4.1, -.85)):
        portal(f, end, x, y, 1.05 if f != 224 else 1.35)
        dust(f + 5, (x, y - .3, .9), 10, 1.5, .12, "portal")
    portal(308, 326, 4.15, -1.2, 1.0)                                           # nobody
    # 3: leg day
    b = [((0, 0, .16), (.70, .08, .08), "metal", .01, None)] + [((s * k, 0, .16), (.09, h, h), "black", .02, None) for s in (-1, 1) for k, h in ((.26, .32), (.36, .24))]
    o = build_boxes("Dumbbell", b)
    o.location, o.rotation_euler = (3.1, -2.75, 0), (0, 0, .35)
    show(o, 138, 204)
    # 4: the dough
    r = random.Random(4)
    b = [((0, 0, .82), (1.75, 1.5, 1.35), "dough", .22, None), ((0, 0, .72), (2.05, 1.2, 1.0), "dough", .2, None), ((0, 0, .70), (1.4, 1.75, .95), "dough", .2, None), ((0, .05, 1.35), (1.2, 1.0, .55), "dough", .16, None)]
    b += [((r.uniform(-.8, .8), -.72 - r.uniform(0, .1), r.uniform(.4, 1.2)), (.3, .16, .26), "dough", .05, None) for _ in range(6)]
    o = build_boxes("Dough", b)
    keyvec(o, "location", [(230, (4.0, -.6, 0), "SINE"), (238, (4.0, -1.35, 0), C)])
    for a in range(3):
        keys(o, "scale", a, [(230 + k * 6, (1.05 if (k + (a == 2)) % 2 else .96), "SINE") for k in range(9)])
    show(o, 230, 276)
    for k in range(4):
        dr = build_boxes("Drip", [((0, 0, 0), (.22, .22, .12), "dough", .04, None)])
        dr.location = (2.9 + k * .75, -2.6 - (k % 2) * .25, .05)
        show(dr, 238, 276)
    # 5: everything is done
    b = [((0, 0, 0), (1.7, .12, 1.9), "white", .04, None), ((0, .05, 0), (1.9, .10, 2.1), "log", .04, None)] + [((s * .7, .1, -1.6), (.14, .14, 1.6), "log", .02, None) for s in (-1, 1)]
    for k in range(4):
        z = .62 - k * .42
        b += [((.24, -.08, z), (.86, .05, .11), "metal", .005, None)]
        b += [((-.60 + i * .07, -.09, z - .07 + abs(i - 1) * (.07 if i < 1 else .075)), (.09, .05, .10), "blade", .005, None) for i in range(5)]
    o = build_boxes("Todo", b)
    o.location = (3.0, .2, 2.65)
    show(o, 276, 342)
    broom = build_boxes("Broom", [((0, 0, 0), (.06, .06, 1.5), "oak", .01, None), ((0, 0, -.82), (.42, .16, .32), "petal", .03, None)])
    hold(broom, cast["grandma"], "Arm.R", (.10, -.66, .10), (math.radians(-62), 0, 0), 276, 342)
    for f in (280, 288, 296):
        dust(f, (2.3, -2.3, .1), 6, .9, .10, "halo", f)
    # 6: dishes, laundry, taxes
    plates = build_boxes("Plates", [((0, 0, k * .07), (.42 - k % 2 * .06, .42, .05), "white" if k % 2 else "teal", .01, None) for k in range(8)])
    wash = build_boxes("Laundry", [((0, 0, 0), (.66, .44, .34), "oak", .03, None), ((-.12, 0, .22), (.34, .34, .18), "red", .05, None), ((.16, .02, .24), (.30, .32, .22), "white", .05, None), ((.02, -.05, .36), (.28, .24, .14), "roof_blue", .05, None)])
    tax = build_boxes("Taxes", [((k % 2 * .03, 0, k * .035), (.36, .46, .03), "white", .003, None) for k in range(16)] + [((0, -.02, .58), (.16, .16, .03), "red", .005, None)])
    for ob, n, f in ((plates, "me1", 359), (wash, "me2", 377), (tax, "me3", 395)):
        hold(ob, cast[n], "Torso", (0, .33, .56), (math.radians(-90), 0, 0), f, 414)
    # 7: one bathroom
    b = [((0, 0, 1.15), (1.15, 1.1, 2.3), "spruce", .03, None), ((0, 0, 2.38), (1.5, 1.45, .18), "roof_red", .03, None), ((0, 0, 2.56), (1.0, 1.0, .18), "roof_red", .03, None),
         ((0, -.57, 1.0), (.78, .06, 1.86), "oak", .02, None), ((.28, -.62, .95), (.08, .06, .10), "gold", .01, None)]
    b += [((-.06, -.61, 1.55), (.10, .04, .30), "shadow", .003, None), ((.04, -.61, 1.66), (.12, .04, .08), "shadow", .003, None), ((.04, -.61, 1.44), (.12, .04, .08), "shadow", .003, None)]
    o = build_boxes("Outhouse", b)
    o.location = (1.35, 1.5, 0)
    keys(o, "rotation_euler", 1, [(414 + k * 6, .02 * (-1) ** k, "SINE") for k in range(12)])
    show(o, 414, 480)
    # 8: the group chat
    for i in range(5):
        ph = build_boxes("Phone", [((0, 0, 0), (.17, .03, .30), "black", .01, None), ((0, -.018, 0), (.14, .01, .25), "screen", .003, None)])
        hold(ph, cast[f"me{i + 1}"], "Arm.R", (0, -.70, .10), (math.radians(35), math.radians(180), 0), 480, 546)
    for i, (x, y, z, f, m) in enumerate(((2.95, -1.6, 2.35, 484, "white"), (4.5, -1.7, 2.45, 490, "bubble"), (3.6, -.3, 2.95, 497, "bubble"), (4.75, -.4, 3.05, 504, "white"))):
        b = [((0, 0, 0), (.92, .10, .42), m, .04, None), ((-.28, 0, -.27), (.14, .08, .14), m, .01, None)]
        b += [((d * .22, -.06, 0), (.12, .04, .12), "metal" if m == "white" else "white", .01, None) for d in (-1, 0, 1)]
        o = build_boxes("Bubble", b)
        keyvec(o, "location", [(f, (x, y, z - .15), "BACK"), (f + 7, (x, y, z), "SINE"), (524, (x, y, z + .06), C)])
        for a in range(3):
            keys(o, "scale", a, [(f, .01, "BACK"), (f + 6, 1, C), (516 + i, 1, "SINE"), (520 + i, .01, C)])
        show(o, f, 521 + i)
    # 9: smoke, no fire, no comment
    for x in (3.9, 4.2):
        steam((x, -2.1, 1.95), 562, 618, 5, .9, "metal", .25)
    # 10: ten years of tears
    r = random.Random(10)
    for k in range(14):
        f = 640 + k * 3
        o = build_boxes("Tear", [((0, 0, 0), (.07, .07, .09), "tear", .01, None)])
        s = r.choice((-1, 1))
        keyvec(o, "location", [(f, (3.38 + s * .12, -2.42, 1.10), "QUAD"), (f + 9, (3.38 + s * r.uniform(.2, .5), -2.7 - r.uniform(0, .3), .04), C)])
        show(o, f, f + 10)
    # 11-12: the beard
    for k in range(15):
        x = 6.6 - k * .38
        f = 687 + int(k * 1.35)
        seg = build_boxes("Beard", [((x, -1.75 + .05 * (-1) ** k, .06), (.42, .62 - .02 * k, .12), "greybeard", .03, None), ((x, -1.75 - .16 + .08 * (k % 3), .12), (.40, .12, .05), "wool", .01, None)])
        show(seg, f, 756 if x < 3.7 else 704 + int((8.0 - x) / 3.65 * 36))
    roll = build_boxes("Beard_roll", [((0, 0, 0), (.44, .66, .44), "greybeard", .06, None), ((0, 0, 0), (.30, .68, .56), "wool", .05, None)])
    keyvec(roll, "location", [(684, (7.2, -1.75, .26), "LINEAR"), (707, (1.0, -1.75, .26), "SINE"), (716, (.75, -1.75, .22), C)])
    keys(roll, "rotation_euler", 1, [(684, 0, "LINEAR"), (707, -20, "SINE"), (716, -21, C)])
    show(roll, 684, 756)
    b = [((3.35 - k * .39, -2.45 - .10 * k, .06), (.38, .55, .12), "greybeard", .03, None) for k in range(9)]
    show(build_boxes("Beard_rest", b), 756, 816)
    cane = build_boxes("Cane", [((0, 0, -.18), (.07, .07, 1.0), "log", .01, None), ((0, -.08, .33), (.07, .24, .07), "log", .01, None)])
    hold(cane, cast["old"], "Arm.R", (0, -.62, .10), (math.radians(-60), 0, 0), (684, 864))
    # 14: his time
    ring = portal(864, 936, 3.2, -4.6, 1.42, .05, True)
    ring.name = "Window"
    may = bag("Mayor", True)
    P = lambda f, a, h: [(f, a, "SINE"), (f + h, -a, "SINE")]
    keyvec(may, "location", [(864, (3.2, .3, .82), C), (936, (3.2, 2.4, .6), "QUART"), (944, (3.2, 1.6, 2.4), "QUAD"), (951, (3.2, .6, 0), C), (963, (3.2, .6, 0), "QUART"), (969, (3.2, .1, .9), "QUAD"), (974, (3.2, -.2, 0), C),
                             (984, (3.2, -.2, 0), "QUART"), (990, (3.2, -.5, .9), "QUAD"), (995, (3.2, -.8, 0), C),
                             (996, (3.2, -1.2, 2.02), C), (1010, (3.2, -1.2, 2.02), "SINE"), (1019, (3.2, -1.2, 1.55), "QUART"), (1023, (3.2, -1.2, 2.6), "LINEAR"), (1046, (3.2, 14, 40), C)])
    for a in range(3):
        keys(may, "scale", a, [(864, 2.2, C)] + [(866 + k * 7, 2.2 * (1.05 if (k + (a == 2)) % 2 else .95), "SINE" if k < 9 else C) for k in range(10)] + [(936, 3.6, C)]
             + [q for f in (951, 974, 995) for q in ((f, 3.6 * (.74 if a == 2 else 1.18), "BACK"), (f + 8 if f < 990 else 995.5, 3.6, C))][:-1] + [(996, 2.6, C)])
    keys(may, "rotation_euler", 1, [(864 + k * 9, .10 * (-1) ** k, "SINE") for k in range(8)] + [(936, 0, C), (996, 0, C), (1023, 0, "LINEAR"), (1046, 7, C)])
    show(may, 864, 1046)
    b = [((3.2, -.95, .62), (1.9, .5, 1.24), "oak", .03, None), ((3.2, -.95, 1.28), (2.1, .7, .10), "spruce", .02, None), ((3.2, -1.22, .70), (.7, .05, .7), "gold", .02, None), ((3.2, -1.25, .66), (.34, .05, .34), "bag", .03, None), ((3.2, -1.25, .87), (.12, .05, .10), "red", .01, None)]
    b += [((x, 1.6, 2.2), (.12, .12, 4.4), "log", .01, None) for x in (.7, 5.7)] + [((x + .02, 1.54, 3.7), (.9, .05, .9), "bag", .02, None) for x in (1.2, 5.2)] + [((x + .02, 1.50, 3.7), (.34, .05, .34), "petal", .01, None) for x in (1.2, 5.2)]
    show(build_boxes("Podium", b), 864, 936)
    # 15-16
    p2 = portal(934, 975, 3.2, 2.6, 2.3)
    p2.name = "Portal_big"
    for f, y in ((951, .4), (974, -.4)):
        dust(f, (3.2, y - 1, .1), 18, 3.4, .26, "path")
    for k in range(3):
        dust(1044 + k * 3, (2.0 + k * 1.2, -1.6, 3.4), 10, 2.0, .13, ("halo", "red", "bubble")[k], k)
    # 17-22: going home
    for f, x, y in ((1078, 1.75, -1.8), (1086, 4.6, -1.8), (1093, 2.35, -.4), (1099, 4.0, -.4), (1416, 4.1, -1.85)):
        for z in (.5, 1.2):
            dust(f, (x, y, z), 10, 1.0, .16, "portal", int(z * 10))
    steam((3.42, -2.4, .85), 1140, 1182, 18, .9, "portal", .16)
    steam((3.46, -2.45, .95), 1182, 1242, 9, .7, "portal", .10)
    steam((2.62, -2.5, .85), 1204, 1242, 18, .9, "portal", .16)
    for x in (3.62, 4.38):
        steam((x, -1.9, .9), 1314, 1416, 9, .8, "portal", .10)
    # 20: the whole time
    bowl = build_boxes("Chips", [((0, 0, 0), (.44, .40, .16), "red", .03, None)] + [((-.13 + k % 3 * .13, -.1 + k // 3 * .18, .10), (.13, .12, .08), "petal", .01, None) for k in range(6)])
    bowl.location = (3.38, -2.0, .60)
    show(bowl, 1242, 1314)
    b = [((4.75, -2.3, .06 + k * .11), (.72, .72, .10), "oak", .01, None) for k in range(5)] + [((1.45, -2.5, .16), (.16, .16, .32), "red", .03, None), ((1.72, -2.75, .08), (.32, .16, .16), "blade", .03, None), ((1.3, -2.85, .16), (.16, .16, .32), "roof_blue", .03, None)]
    show(build_boxes("Snacks", b), (1242, 1314))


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
    dict(f=0, cam=((3.1, -7.1, 1.5), (3.1, -6.7, 1.5)), at=((3.1, -1.6, 1.4), (3.1, -1.6, 1.4)), lens=28, fs=4, focus="real", who=("real", "milo@32")),
    dict(f=72, cam=((2.6, -7.0, 1.5), (2.6, -6.5, 1.5)), at=((2.6, -1.9, 1.45), (2.6, -1.9, 1.45)), lens=28, fs=4, focus="milo", who=("milo",)),
    dict(f=138, cam=((3.1, -7.1, 1.5), (3.1, -6.7, 1.4)), at=((3.1, -1.9, 1.35), (3.1, -1.9, 1.25)), lens=28, fs=4, focus="jax", who=("jax", "jax2@172")),
    dict(f=204, cam=((3.1, -7.4, 1.6), (3.1, -7.0, 1.6)), at=((3.1, -1.6, 1.55), (3.1, -1.6, 1.6)), lens=28, fs=4, focus="baker", who=("baker", "baker2@240")),
    dict(f=276, cam=((3.0, -7.0, 1.5), (3.0, -6.5, 1.5)), at=((3.0, -1.8, 1.7), (3.0, -1.8, 1.6)), lens=28, fs=4, focus="grandma", who=("grandma",)),
    dict(f=342, cam=((3.1, -7.6, 1.6), (3.1, -7.2, 1.6)), at=((3.1, -2, 1.5), (3.1, -2, 1.5)), lens=28, fs=5, focus="milo", who=("milo", "me1@370", "me2@388")),
    dict(f=414, cam=((3.3, -7.9, 1.9), (3.3, -7.6, 1.9)), at=((3.3, -1, 1.55), (3.3, -1, 1.55)), lens=27, fs=5.6, focus="milo", who=("milo",)),
    dict(f=480, cam=((3.2, -8.0, 1.7), (3.15, -7.8, 1.7)), at=((3.2, -1.7, 1.75), (3.15, -1.7, 1.7)), lens=28, fs=5, focus="milo", who=("milo", "me1", "me2")),
    dict(f=546, cam=((3.1, -6.8, 1.55), (3.1, -6.3, 1.6)), at=((3.1, -2, 1.5), (3.1, -2, 1.55)), lens=28, fs=4, focus="year", who=("milo", "year@564")),
    dict(f=618, cam=((3.05, -6.7, 1.45), (3.05, -6.3, 1.4)), at=((3.05, -2, 1.3), (3.05, -2, 1.25)), lens=28, fs=4, focus="milo", who=("milo", "ten@640")),
    dict(f=684, cam=((3.0, -7.3, 1.4), (3.0, -7.0, 1.4)), at=((3.0, -1.7, 1.2), (3.0, -1.7, 1.25)), lens=28, fs=4, focus="milo", who=("milo",)),
    dict(f=756, cam=((3.05, -6.7, 1.5), (3.0, -5.9, 1.5)), at=((3.05, -2, 1.35), (3.0, -2, 1.4)), lens=28, fs=4, focus="old", who=("milo", "old")),
    dict(f=816, cam=((3.1, -5.2, 1.45), (3.1, -4.6, 1.45)), at=((3.1, -2, 1.35), (3.1, -2, 1.38)), lens=30, fs=3.2, focus="old", who=("old",)),
    dict(f=864, cam=((3.2, -9.0, 1.7), (3.2, -8.0, 1.7)), at=((3.2, -1, 2.0), (3.2, -1, 2.0)), lens=28, fs=8, focus=(3.2, -1, 2), who=()),
    dict(f=936, cam=((3.2, -8.8, 1.1), (3.2, -9.2, 1.1)), at=((3.2, 0, 2.7), (3.2, 0, 2.7)), lens=24, fs=8, focus="milo", who=("milo@964", "old@964"), shake=((950, 962, .3), (973, 984, .3))),
    dict(f=996, cam=((3.15, -8.9, 1.5), (3.15, -9.4, 1.5)), at=((3.15, -1.4, 2.4), (3.15, -1.4, 2.6)), lens=26, fs=8, focus="milo", who=("milo", "me1", "me2")),
    dict(f=1062, cam=((3.15, -7.6, 1.6), (3.15, -7.0, 1.6)), at=((3.15, -2, 1.5), (3.15, -2, 1.5)), lens=28, fs=5, focus="milo", who=("milo",)),
    dict(f=1128, cam=((3.15, -6.0, 1.5), (3.15, -5.5, 1.5)), at=((3.15, -2.2, 1.4), (3.15, -2.2, 1.4)), lens=28, fs=3.2, focus="milo", who=("milo",)),
    dict(f=1182, cam=((3.05, -5.7, 1.5), (3.05, -5.1, 1.55)), at=((3.05, -2.3, 1.45), (3.05, -2.3, 1.5)), lens=28, fs=3.2, focus="milo", who=("milo",)),
    dict(f=1242, cam=((3.05, -6.2, 1.3), (3.05, -6.9, 1.4)), at=((3.05, -1.6, 1.15), (3.05, -1.6, 1.15)), lens=28, fs=4, focus="real", who=("real",)),
    dict(f=1314, cam=((3.1, -6.9, 1.5), (3.1, -6.6, 1.5)), at=((3.1, -1.6, 1.35), (3.1, -1.6, 1.35)), lens=28, fs=4, focus="real", who=("real", "milo")),
    dict(f=1380, cam=((3.1, -6.8, 1.5), (3.1, -7.1, 1.5)), at=((3.1, -1.6, 1.4), (3.1, -1.6, 1.4)), lens=28, fs=4, focus="real", who=("real", "me1@1434")),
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
                if hit and not ob.hide_render and (loc - mid).length > .5 and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Steam", "Fly", "Tear", "Portal")):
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
    mp4_settings(sc, out / "in_this_town_tomorrow.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_tomorrow.mp4"
    mp4_settings(sc, mp4)
    if args.vo:
        seq.new_sound("vo", str(Path(args.vo).resolve()), 2, 0)
        sc.render.ffmpeg.audio_codec, sc.render.ffmpeg.audio_bitrate = "AAC", 192
    bpy.ops.render.render(animation=True, scene=sc.name)
    print("Saved", mp4)


def main():
    args = parse_args()
    global bpy, np, Vector, TEMPLATE, MATS
    import bpy
    import numpy as np
    from mathutils import Vector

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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_tomorrow.blend"))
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
