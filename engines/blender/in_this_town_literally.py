"""In This Town: "Whatever you say literally happens" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, daytime).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_literally.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 1340             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.50  In this town, whatever you say literally happens.
    02.85-05.50  My neighbor said "holy cow." So now we have one.
    05.85-08.30  Jax said he was cooked. He needs twenty more minutes.
    08.60-11.20  The baker said his bread is fire. He was right.
    11.60-14.00  Grandma said she'd be back in two seconds. She was.
    14.35-17.00  I told a guy to touch grass. The grass touched him back.
    17.35-20.00  My teacher lost his head. It's okay, we found it.
    20.35-23.00  Then the mayor said prices are going through the roof.
    23.35-25.90  And Jax said he was so hungry, he could eat a house.
    26.30-28.10  That was my house.
    28.60-31.00  So the town made one rule. Nobody says anything.
    31.35-33.60  Three days of total silence. It was beautiful.
    33.85-35.90  Then a tourist showed up.
    36.30-38.30  Everybody tried to warn him. Quietly.
    38.60-41.30  He looked around and said, "Aww. What a small town."
    41.80-44.20  So now we're two inches tall.
    44.60-47.00  An ant moved into my house. He's actually really nice.
    47.35-50.00  To fix it, Jax just had to say, "What a big town."
    50.30-52.10  Four words. We practiced for two hours.
    52.40-54.30  He took a deep breath. He looked around.
    54.60-56.80  And he said, "Whoa. That's a big chicken."
    57.10-59.30  So please. Nobody say it looks hungry.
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
    p = argparse.ArgumentParser(prog="in_this_town_literally.py", description="Build and render the short.")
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
                    ("wax", "efe6cf"), ("red", "d8433b"), ("cloud", "ffffff"), ("pinknose", "e8a0a0"), ("firefly", "fff6d8"), ("bread", "c98a45"), ("carrot", "ff7a22"), ("steam", "e8eef8"), ("petal", "f4d35e"), ("blade", "5a9c40"), ("flame", "ff7a1a"), ("flame2", "ffd23a"),
                    ("halo", "ffe28a"), ("soup", "d9822b"), ("ant", "8a3b2a"), ("antd", "5c241b"), ("metalb", "2b2e38"), ("jaxgreen", "4fa36b")):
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
           "flame": (1.3, .6, 0), "flame2": (1.9, .6, 0), "halo": (2.4, .5, 0), "metalb": (0, .45, .4), "soup": (.15, .3, 0),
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
      "hx": [("Head", "location", 0, float)], "hz": [("Head", "location", 1, float)], "hy": [("Head", "location", 2, lambda v: -v)],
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
        if look.get("floral") and (i * 3 + j * 5) % 7 < 2:
            return ("f4d35e", "f7f2ea", "ef7f8f")[(i + j) % 3]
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
    if look.get("sunhat"):
        b += [("Head", (0, 0, 32.5), (13, 13, 1), "ecd9a0"), ("Head", (0, 0, 34.6), (8.6, 8.6, 3.4), "f4e4b4"), ("Head", (0, 0, 33.5), (8.9, 8.9, 1), "d8433b")]
    if look.get("tophat"):
        b += [("Head", (0, 0, 32.5), (11.5, 11.5, 1), "23252f"), ("Head", (0, 0, 36.6), (7.8, 7.8, 7.4), "23252f"), ("Head", (0, 0, 34), (8.1, 8.1, 1.4), "c8a030")]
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
    if look.get("bites"):                                   # (x, z, radius), straight through
        b = [k for k in b if all(math.hypot(k[0][0] - x, k[0][2] - z) > q for x, z, q in look["bites"])]
    root = empty("House_" + name)
    root.location = (*pos, 0)
    body = build_boxes(name + "_body", b, jitter=.08)
    door = build_boxes(name + "_door", [((.5, 0, .98), (.96, .12, 1.92), look.get("door", "rose"), .02, None),
                                        ((.82, -.1, .95), (.1, .1, .1), "gold", .01, None)])
    door.location = (-.5, -2.5, .02)
    body.parent = door.parent = root
    return root, door


HOMES = {"eaten": dict(wall="oak", roof="roof_blue", door="rose", bites=((2.5, 6.2, 2.25), (-3.1, 3.1, 1.3), (-1.0, 8.5, 1.1))),
         "mine": dict(wall="oak", roof="roof_blue", door="rose"), "bakery": dict(wall="cream", roof="roof_red", door="teal", bakery=1),
         "h1": dict(wall="teal", roof="roof_green", door="oak"), "jax": dict(wall="rose", roof="roof_blue", door="teal"),
         "h4": dict(wall="oak", roof="roof_red"), "b1": dict(wall="cream", roof="roof_green"),
         "b2": dict(wall="teal", roof="roof_red"), "b3": dict(wall="spruce", roof="roof_blue"),
         "b4": dict(wall="rose", roof="roof_green")}


# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="6b3f22", brow="4a2a16", eye="2c6e6a", top="f2b632",
            trim="d9921f", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1)
JAX = dict(skin="dba87f", nose="c99168", blush="e88f7a", hair="e3c25a", brow="b08f34", eye="3f6fae", top="4fa36b", trim="3a8053",
           legs="6b5a48", shoe="f0ede4", quiff=1, pocket=1)
BAKER = dict(skin="c98f6b", nose="b67c58", hair="33241c", brow="2a1c15", eye="3a2a1c", top="f3efe6", trim="d8433b", legs="4a4a5a",
             shoe="2a2622", toque=1, tache=1)
GRANDMA = dict(skin="efc6a8", nose="dfae8d", blush="f0a090", hair="a9afc2", brow="8d93a6", eye="5a6f8f", top="a96bb5", trim="8a4f98",
               legs="7a5a88", shoe="4a3048", bun=1, specs=1)
TEACHER = dict(skin="d9a585", nose="c48b6b", hair="7d6a58", brow="5d4d3f", eye="4a4a44", top="7fa0b8", trim="eef1f4", legs="4a4a5a",
               shoe="2a2622", tie="a8483c", tache=1)
MAYOR = dict(skin="e2ab8c", nose="cf9474", blush="ef9a86", hair="d8d8dc", brow="b8b8c0", eye="3a4a6a", top="34405e", trim="c8a030", legs="2c3346",
             shoe="1a1a20", tie="d8433b", tache=1, tophat=1)
TOURIST = dict(skin="f0bd9c", nose="e88f7a", blush="f08070", hair="b5622e", brow="8a4520", eye="4a7a3a", top="3fb0b8", trim="f4d35e",
               legs="d8c39a", shoe="f0ede4", floral=1, sunhat=1)
AWAY = dict(x=0, y=25, z=-60)                               # under the ground, where nobody can see
TAPED = 684                                                 # from here on nobody is allowed to talk


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("teacher", TEACHER, 1.02),
          ("mayor", MAYOR, 1.04), ("tourist", TOURIST, 1.03))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("e0884a", "7c2f26"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -60), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, teacher, mayor, tourist = (c[n] for n in ("milo", "jax", "baker", "grandma", "teacher", "mayor", "tourist"))
    folk = [c[f"t{i}"] for i in range(3)]
    everyone = list(c.values())
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0, hx=0, hy=0, hz=0)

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

    # 1 | 0-66 | "In this town, whatever you say literally happens."
    cut(0, milo, folk[0])
    place(milo, 0, 2.7, -2.2, 0, mouth=.9, mouthw=1.5, armR=70, outR=20, brow=.7)
    talk(milo, 2, 18, 1.0)
    place(folk[0], 0, 1.4, .8, 24, armL=150, armR=150, outL=20, outR=20, mouth=1.6, eyes=1.4, brow=1.2)
    milo.to(20, 23, "SINE", sq=.86)                                             # the ground jumps
    milo.to(23, 30, sq=1, z=0)
    milo.to(21, 25, turn=48, eyes=1.45, brow=1.2, mouth=1.4, mouthw=.8, armR=95, armL=80, outL=25, side=-6)
    milo.to(40, 44, turn=0, eyes=.7, brow=-.2, mouth=.25, mouthw=1, armR=0, side=0)
    milo.to(44, 49, armL=78, outL=52)                                           # yeah, that
    folk[0].to(24, 28, armL=0, armR=0, mouth=.9, turn=20)

    # 2 | 66-138 | "My neighbor said 'holy cow.' So now we have one."
    cut(66, folk[0], folk[1])
    for i, (a, x, y, yaw) in enumerate(((folk[0], 2.0, -1.7, 40), (folk[1], 4.3, -1.6, -40))):
        place(a, 66, x, y, yaw, armL=160, armR=160, outL=12, outR=12, eyes=1.2, mouth=.9, brow=1)
        for f in range(74 + i * 3, 126, 26):
            a.to(f, f + 9, "SINE", lean=68, armL=170, armR=170)
            a.to(f + 14, f + 23, "SINE", lean=0, armL=160, armR=160)

    # 3 | 138-204 | "Jax said he was cooked. He needs twenty more minutes."
    cut(138, jax, baker)
    place(jax, 138, 2.75, -2, 0, z=.42, armL=52, armR=52, outL=62, outR=62, eyes=.65, brow=-.3, mouth=.2)
    talk(jax, 142, 158, .8, .2)
    jax.to(166, 170, turn=38, nod=4, eyes=.9)
    jax.to(182, 186, turn=0, nod=0, eyes=.55)
    jax.to(190, 196, "SINE", z=.25, eyes=.35)
    place(baker, 138, 4.35, -1.2, -34, armR=95, outR=-18, brow=.6, mouth=.4)
    wave(baker, 140, 164, "armR", 82, 98, 6)
    baker.to(166, 171, armR=128, outR=-26, nod=-8)                              # tastes it
    baker.to(178, 182, nod=0, armR=88, outR=-18)
    baker.shake(182, 194, "turn", 16)

    # 4 | 204-276 | "The baker said his bread is fire. He was right."
    cut(204, baker)
    place(baker, 204, 3.2, -1.3, 0, z=.12, armL=70, armR=70, outL=50, outR=50, mouth=1, mouthw=1.6, brow=.8)
    talk(baker, 206, 224, 1.0)
    baker.to(226, 230, nod=22, eyes=1.4, brow=1.2, armL=80, armR=80, outL=20, outR=20, mouth=.9, mouthw=.8)
    baker.to(238, 242, nod=0, eyes=.7, brow=0, mouth=.3, armL=35, armR=35, outL=60, outR=60)                    # technically true
    baker.to(252, 255, look=0, nod=-14, eyes=1.5, brow=1.4, mouth=1.6)
    wave(baker, 256, 274, "armR", 120, 165, 3)
    wave(baker, 256, 274, "armL", 165, 120, 3)

    # 5 | 276-342 | "Grandma said she'd be back in two seconds. She was."
    cut(276, grandma, milo)
    place(milo, 276, 4.15, -1.3, -22, mouth=.3, armL=20)
    place(grandma, 276, 2.4, -2, 14, armR=120, outR=8, mouth=.8, mouthw=1.5, brow=.7)
    talk(grandma, 278, 290, .9)
    grandma.to(290, 294, "SINE", yaw=-90, lean=20, sq=.9, armR=-40, armL=40)
    grandma.to(296, 301, "LINEAR", x=-9, sq=1)
    milo.to(298, 302, turn=-24, eyes=1.3, brow=1)
    grandma.put(306, yaw=90)
    grandma.to(314, 319, "LINEAR", x=2.4)
    grandma.to(319, 324, yaw=6, lean=0, armL=20, armR=62, outR=12, mouth=1, mouthw=1.6, brow=.9)
    milo.to(319, 323, eyes=1.5, side=8, mouth=1.1, mouthw=.8, armL=60, armR=60)
    milo.to(330, 334, turn=22, eyes=.6, brow=-.2, mouth=.2, mouthw=1, side=0, armL=5, armR=5)

    # 6 | 342-414 | "I told a guy to touch grass. The grass touched him back."
    cut(342, folk[2])
    g = folk[2]
    place(g, 342, -4.6, -5, 6, lean=52, armL=60, armR=60, nod=20, eyes=.6, brow=-.4, angry=8)
    wave(g, 344, 362, "armR", 44, 64, 5)
    g.to(368, 372, nod=-20, eyes=1.4, brow=1)
    g.to(372, 377, lean=0, nod=0, armL=30, armR=30, outL=40, outR=40, mouth=1.1, mouthw=.8, turn=24)
    for f in (384, 392, 400):
        g.to(f, f + 2, "SINE", sq=.92, eyes=.3)
        g.to(f + 2, f + 7, "SINE", sq=1, eyes=1.2)
    g.to(386, 390, turn=0, mouth=.3, armL=5, armR=5, outL=8, outR=8)
    g.to(403, 408, mouth=.7, mouthw=1.6, eyes=.7)                                # kind of nice

    # 7 | 414-486 | "My teacher lost his head. It's okay, we found it."
    cut(414, teacher)
    place(teacher, 414, 2.45, -1.9, 0, hx=1.42, hz=-.28, hy=0, armL=80, armR=80, outL=16, outR=16, eyes=1.1, mouth=.6, brow=.8)
    wave(teacher, 416, 446, "armL", 60, 105, 6)
    wave(teacher, 416, 446, "armR", 105, 60, 6)
    talk(teacher, 420, 436, .9)
    teacher.to(438, 442, turn=-34, look=-.4, eyes=.7, brow=-.2, angry=10)          # over here
    wave(teacher, 448, 462, "outL", 30, 74, 4)
    teacher.to(462, 466, outL=82, armL=0)
    teacher.to(468, 473, turn=0, look=0, eyes=.45, mouth=.2, angry=0)

    # 8 | 486-558 | "Then the mayor said prices are going through the roof."
    cut(486, mayor, folk[1])
    place(mayor, 486, 1.7, -3.2, 0, armL=8, armR=130, outR=8, mouth=.9, brow=.4)
    talk(mayor, 488, 514, 1.1)
    mayor.to(516, 519, "SINE", sq=.85)
    mayor.to(519, 526, sq=1, eyes=1.5, brow=1.3, mouth=1.2, mouthw=.8, armR=70, armL=70, outL=40, outR=40)
    mayor.to(530, 538, yaw=150, turn=20)
    place(folk[1], 486, 3.7, -1.4, 0, mouth=.3)
    folk[1].to(518, 522, armL=165, armR=165, eyes=1.5, mouth=1.6, brow=1.2)
    folk[1].walk(530, 556, 7.5, -2.4, step=5)

    # 9 | 558-630 | "And Jax said he was so hungry, he could eat a house."
    cut(558, jax)
    place(jax, 558, .9, -2.2, 0, armL=48, armR=48, outL=-26, outR=-26, mouth=.8, brow=.9, eyes=.9, angry=-14)
    talk(jax, 562, 588, 1.0)
    jax.to(592, 597, turn=-52, look=-.5, angry=0, eyes=1.4, brow=.8, mouth=.3)      # oh. a house.
    jax.to(606, 611, turn=0, look=0, eyes=.7, brow=.2, mouthw=1.7, mouth=.9, angry=16)
    jax.to(614, 619, armL=70, armR=70, outL=-14, outR=-14)
    jax.to(620, 628, "SINE", mouth=2.3, eyes=1.2)

    # 10 | 630-684 | "That was my house."
    cut(630, milo, jax)
    place(milo, 630, 2.0, -2.6, 0, armL=150, armR=150, outL=-22, outR=-22, eyes=1.4, brow=1.3, mouth=1.1, mouthw=.8)
    milo.to(646, 652, armL=5, armR=5, outL=5, outR=5, eyes=.6, brow=-.3, mouth=.2, mouthw=1)
    milo.to(660, 665, turn=-46)
    place(jax, 630, .35, -2.0, 0, armL=30, armR=30, outL=22, outR=22, eyes=.45, mouth=.3, mouthw=1.6, brow=.5, lean=-10)
    wave(jax, 632, 652, "armR", 20, 44, 5)
    jax.to(666, 669, mouth=1.7, mouthw=1, eyes=.2, nod=-12)                        # burp
    jax.to(673, 677, mouth=.3, mouthw=1.5, eyes=.6, nod=0)

    # 11 | 684-750 | "So the town made one rule. Nobody says anything."
    line = ((milo, 3.0, -1.9, 0), (baker, 4.65, -1.5, -8), (grandma, 1.35, -1.6, 8), (folk[0], .75, .5, 14), (folk[2], 5.4, .5, -14),
            (jax, 2.2, .1, 4), (mayor, 3.85, .1, -4))
    cut(684, *(a for a, *_ in line))
    for i, (a, x, y, yaw) in enumerate(line):
        place(a, 684, x, y, yaw, brow=.3, eyes=1)
        for f in (700, 720):
            a.to(f, f + 6, "SINE", nod=20)
            a.to(f + 6, f + 12, "SINE", nod=0)
        a.to(738, 741, eyes=.6, look=(.4, -.4)[i % 2])

    # 12 | 750-810 | "Three days of total silence. It was beautiful."
    cut(750, milo, grandma)
    for a, x, yaw in ((milo, 3.95, -6), (grandma, 2.45, 6)):
        place(a, 750, x, -1.7, yaw, legL=84, legR=84, z=-.22 if a is milo else -.10, armL=26, armR=26, eyes=.5, brow=.3)
    milo.to(762, 770, "SINE", eyes=.12, nod=-8, armL=150, armR=150, outL=-26, outR=-26)
    grandma.to(772, 778, look=.4, turn=8, nod=8, eyes=.8)
    grandma.to(790, 796, look=0, turn=0, nod=0, eyes=.2)

    # 13 | 810-870 | "Then a tourist showed up."
    cut(810, tourist)
    place(tourist, 810, 6.0, -.9, -90, armL=0, eyes=1.1, mouth=.8, mouthw=1.6, brow=.8)
    tourist.walk(811, 842, 3.2, -2.2, step=6)
    tourist.to(843, 849, yaw=0, armL=0, armR=0)
    tourist.to(850, 854, armL=140, outL=22, mouth=1.1, mouthw=1.7, brow=1)
    wave(tourist, 854, 868, "outL", 8, 34, 4)

    # 14 | 870-924 | "Everybody tried to warn him. Quietly."
    three = ((milo, 3.0, -2.3, 0), (baker, 4.35, .2, -8), (grandma, 1.75, .1, 8))
    cut(870, *(a for a, *_ in three))
    for i, (a, x, y, yaw) in enumerate(three):
        place(a, 870, x, y, yaw, eyes=1.5, brow=1.3, armL=92, armR=92, outL=10, outR=10)
        a.shake(872 + i, 922, "turn", 26 - 4 * i)
        wave(a, 872 + i, 922, "outL", -30, 36, 4)
        wave(a, 872 + i, 922, "outR", -30, 36, 4)

    # 15 | 924-996 | "He looked around and said, 'Aww. What a small town.'"
    cut(924, tourist, milo, jax)
    place(tourist, 924, 3.15, -2.7, 0, mouth=.5, mouthw=1.6, brow=.7, armL=10, armR=10)
    tourist.to(928, 934, turn=-36, look=-.4)
    tourist.to(942, 949, turn=34, look=.4)
    tourist.to(955, 960, turn=0, look=0, armL=66, armR=66, outL=-24, outR=-24, brow=1, eyes=.8, tilt=8)
    talk(tourist, 961, 984, 1.0, .5)
    for a, x, yaw in ((milo, 1.55, 18), (jax, 4.75, -18)):
        place(a, 924, x, .2, yaw, eyes=1.5, brow=1.3, armL=95, armR=95, outL=20, outR=20)
        a.shake(926, 962, "turn", 20)
        a.to(972, 976, eyes=1.7, armL=150, armR=150, outL=-20, outR=-20)

    # 16 | 996-1068 | "So now we're two inches tall."
    cut(996, tourist, milo, grandma, jax)
    for i, (a, x, y, yaw) in enumerate(((tourist, 3.2, -3.0, 0), (milo, 1.8, -2.0, 0), (grandma, 4.6, -1.9, 0), (jax, 2.9, -.6, 0))):
        place(a, 996, x, y, yaw, eyes=1.4, brow=1.1, mouth=.4)
        a.to(1004, 1008, armL=70, armR=70, outL=50, outR=50)
        wave(a, 1008, 1022, "side", -8, 8, 3)
        a.to(1022, 1026, side=0, nod=-30, turn=(0, -30, 30, 0)[i], armL=10, armR=10, outL=10, outR=10)
    tourist.to(1042, 1047, nod=0, armL=62, armR=62, outL=48, outR=48, brow=1, eyes=.9, mouthw=1.5)            # my bad
    milo.to(1044, 1048, turn=34, nod=0, eyes=.55, brow=-.3, angry=18)

    # 17 | 1068-1134 | "An ant moved into my house. He's actually really nice."
    cut(1068, milo)
    place(milo, 1068, 2.05, -2.0, -22, eyes=1.3, brow=1)
    milo.to(1080, 1084, turn=20, eyes=.8, brow=.2)
    milo.to(1096, 1101, turn=-10, armR=78, outR=24)                                # fist bump
    milo.to(1108, 1111, armR=70)
    milo.to(1116, 1121, armR=5, outR=5, turn=20, nod=8)
    milo.to(1122, 1128, nod=0, eyes=.6)

    # 18 | 1134-1206 | "To fix it, Jax just had to say, 'What a big town.'"
    cut(1134, milo, jax)
    place(milo, 1134, 2.35, -2.1, 14, armR=160, outR=-10, eyes=1, brow=.4)
    place(jax, 1134, 4.05, -2.1, 0, eyes=.9, brow=.2, mouth=.3)
    wave(milo, 1138, 1160, "outR", -22, -4, 5)
    jax.to(1140, 1144, turn=-30, nod=-14, eyes=1.1)
    milo.to(1164, 1169, armL=88, armR=88, outL=70, outR=70, turn=24, eyes=1.3, brow=1)                         # BIG
    jax.to(1172, 1176, turn=0, nod=0, eyes=.6, tilt=12)
    jax.to(1186, 1190, turn=-30, tilt=0, eyes=1.2, brow=.9, armR=130, outR=8, mouth=.7, mouthw=1.6)            # got it
    milo.to(1186, 1190, armL=5, armR=5, outL=5, outR=5)

    # 19 | 1206-1254 | "Four words. We practiced for two hours."
    cut(1206, milo, jax)
    place(milo, 1206, 2.2, -1.9, 34, armL=88, armR=88, outL=66, outR=66, brow=.8)
    place(jax, 1206, 4.1, -1.9, -34, armL=20, armR=20, mouth=.9)
    wave(milo, 1208, 1230, "outL", 20, 70, 5)
    wave(milo, 1208, 1230, "outR", 20, 70, 5)
    talk(jax, 1208, 1230, 1.0)
    jax.to(1210, 1214, armL=120, armR=20, outL=30)
    jax.to(1222, 1226, armL=20, armR=120, outR=30)
    milo.to(1233, 1238, armL=142, armR=142, outL=-34, outR=-34, nod=26, eyes=.1)                               # help
    jax.to(1236, 1240, armL=40, armR=40, outL=40, outR=40, turn=26, mouth=.5, mouthw=1.6)

    # 20 | 1254-1308 | "He took a deep breath. He looked around."
    cut(1254, jax)
    place(jax, 1254, 3.0, -2.4, 0, eyes=.9, mouth=.3, brow=.3)
    jax.to(1257, 1268, "SINE", eyes=.12, sq=1.07, nod=-10, armL=20, armR=20, outL=24, outR=24, mouth=.8, mouthw=.7)
    jax.to(1270, 1277, "SINE", sq=1, nod=0, eyes=.8, mouth=.25, mouthw=1, outL=5, outR=5)
    jax.to(1284, 1286, "SINE", sq=.86)                                             # THUD
    jax.to(1286, 1292, sq=1, eyes=1.6, brow=1.4, mouth=.6, mouthw=.7)
    jax.to(1296, 1306, "SINE", turn=-62, look=-.5, nod=-12)

    # 21 | 1308-1368 | "And he said, 'Whoa. That's a big chicken.'"
    cut(1308, jax, milo)
    place(jax, 1308, 3.75, -3.4, 172, nod=-30, eyes=1.5, mouth=1.1, armL=10, armR=10)
    talk(jax, 1318, 1346, 1.0)
    jax.to(1326, 1331, armR=112, outR=4)
    place(milo, 1308, 2.35, -3.2, 180, nod=-26, eyes=1.5)
    milo.to(1348, 1353, turn=78, nod=0, eyes=.6, brow=-.4, angry=16)                # really

    # 22 | 1368-1440 | "So please. Nobody say it looks hungry."
    cut(1368, milo)
    place(milo, 1368, 3.0, -2.7, 0, eyes=.95, brow=.5, mouth=.6, armL=66, armR=66, outL=-26, outR=-26)
    talk(milo, 1370, 1384, .8)
    milo.to(1386, 1390, armL=5, outL=5, armR=136, outR=-22, mouth=.35, mouthw=.6)
    talk(milo, 1396, 1412, .7)
    milo.to(1416, 1420, eyes=1.3, look=-.3, brow=.9, armR=5, outR=5, mouth=.3)
    milo.to(1424, 1429, nod=-24, eyes=1.7, brow=1.5, mouth=1.8, mouthw=.8, armL=150, armR=150, outL=30, outR=30)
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


def loaf(name="Loaf"):
    return build_boxes(name, [((0, 0, 0), (.56, .26, .24), "bread", .05, None)] + [((k * .15 - .15, 0, .12), (.05, .2, .03), "cream", .005, None) for k in range(3)])


def flames(spots, f0, f1, parent=None, bone=None):
    """Blocky fire: every tongue flickers up and down on its own beat. spots = (x, y, z, size)."""
    r = random.Random(f0)
    for x, y, z, s in spots:
        ob = build_boxes("Flame", [((0, 0, .5), (.8, .8, 1), "flame", .04, None), ((0, 0, 1.15), (.45, .45, .5), "flame", .04, None),
                                   ((0, -.12, .38), (.5, .7, .7), "flame2", .04, None)])
        if parent:
            hold(ob, parent, bone, (x, y, z), (math.radians(-90), 0, 0), f0, f1)
        else:
            ob.location = (x, y, z)
            show(ob, f0, f1)
        up = r.randint(2, 3)
        for a in range(3):
            keys(ob, "scale", a, [(f, s * (r.uniform(.6, 1.35) if a == 2 else r.uniform(.85, 1.1)), "SINE") for f in range(f0, f1 + 4, up + 1)])


def steam(pos, f0, f1, n=9, up=1.8):
    r = random.Random(f0 + 1)
    for i in range(n):
        s = r.uniform(.10, .20)
        ob = build_boxes("Steam", [((0, 0, 0), (s, s, s), "steam", s * .2, None)])
        x, y, per, ph = pos[0] + r.uniform(-.6, .6), pos[1] + r.uniform(-.2, .5), r.randint(26, 38), r.randint(0, 30)
        zs, ss = [], []
        for f in range(f0 - ph, f1, per):
            zs += [(f, pos[2], "LINEAR"), (f + per - 1, pos[2] + up, "CONSTANT")]
            ss += [(f, .3, "SINE"), (f + per // 2, 1.2, "SINE"), (f + per - 1, .05, "CONSTANT")]
        ob.location = (x, y, 0)
        keys(ob, "location", 2, zs)
        for a in range(3):
            keys(ob, "scale", a, ss)
        show(ob, f0, f1)


def ant():
    """A polite ant on its hind legs, as tall as a person (origin on the ground, face = -Y). Returns body and waving arm."""
    b = [((0, .42, .62), (.74, .78, .78), "ant", .05, None), ((0, .42, .62), (.76, .16, .80), "antd", .05, None), ((0, .08, 1.12), (.36, .34, .56), "ant", .04, None),
         ((0, -.02, 1.72), (.78, .64, .64), "ant", .05, None)]
    for s in (-1, 1):
        b += [((s * .20, .05, .42), (.11, .11, .84), "antd", .01, None), ((s * .20, -.05, .05), (.15, .30, .10), "antd", .01, None),
              ((s * .30, -.10, .98), (.34, .10, .10), "antd", .01, None),
              ((s * .20, -.34, 1.80), (.22, .05, .26), "white", .01, None), ((s * .17, -.37, 1.79), (.11, .04, .17), "shadow", .005, None),
              ((s * .20, -.06, 2.16), (.06, .06, .28), "antd", .005, None), ((s * .27, -.12, 2.31), (.18, .06, .06), "antd", .005, None),
              ((s * .37, -.12, 2.34), (.11, .11, .11), "ant", .01, None), ((s * .09, -.12, 1.33), (.14, .06, .13), "red", .01, None)]
    b += [((0, -.34, 1.53), (.30, .04, .05), "shadow", .003, None), ((.17, -.34, 1.56), (.05, .04, .06), "shadow", .003, None), ((-.17, -.34, 1.56), (.05, .04, .06), "shadow", .003, None),
          ((0, -.15, 1.33), (.08, .07, .08), "petal", .005, None), ((-.46, -.18, 1.02), (.20, .20, .24), "white", .02, None)]
    arm = build_boxes("Ant_arm", [((.22, 0, 0), (.44, .10, .10), "antd", .01, None), ((.44, 0, .20), (.10, .10, .46), "antd", .01, None), ((.44, 0, .46), (.17, .15, .15), "ant", .02, None)])
    body = build_boxes("Ant", b)
    arm.parent, arm.location = body, (.16, -.06, 1.24)
    return body, arm


def shell(c, size, mat, jag=0):
    """A hollow, round-cornered lump of 1 m blocks."""
    w, l, h = size
    r, out = random.Random(w * l + h), []
    for i in range(w):
        for j in range(l):
            for k in range(h):
                e = (i in (0, w - 1)) + (j in (0, l - 1)) + (k in (0, h - 1))
                if e == 1 or (e == 2 and min(size) < 6):
                    out.append(((c[0] + i - (w - 1) / 2, c[1] + j - (l - 1) / 2, c[2] + k - (h - 1) / 2), (1, 1, 1), mat if r.random() > jag else "wool", .05, "fit"))
                elif e == 0 and (i in (1, w - 2)) + (j in (1, l - 2)) + (k in (1, h - 2)) >= 2:
                    out.append(((c[0] + i - (w - 1) / 2, c[1] + j - (l - 1) / 2, c[2] + k - (h - 1) / 2), (1, 1, 1), mat, .05, "fit"))
    return out


def big_chicken():
    """The same chicken, thirty metres tall. Returns body (origin = its middle), head (origin = bottom of the neck)."""
    b = shell((0, 0, 0), (13, 17, 12), "wool2", .3) + shell((0, 9, 5), (7, 5, 8), "wool2", .3)
    for s in (-1, 1):
        b += shell((s * 7, 0, 1), (3, 11, 8), "wool2", .5)
        b += [((s * 3.4, -1, -8.5 - k), (1.5, 1.5, 1), "carrot", .06, None) for k in range(-3, 6)]
        b += [((s * 3.4, -2.6, -13.9), (1.5, 4.6, 1), "carrot", .1, None)]
        b += [((s * 3.4 + t * 1.7, -3.2, -13.9), (1.2, 3, 1), "carrot", .1, None) for t in (-1, 1)]
    h = shell((0, 0, 4), (6, 6, 10), "wool2", .3) + shell((0, -1, 11), (8, 8, 8), "wool2", .3)
    h += [((0, -6.2, 11.6), (3.6, 3.4, 1.2), "carrot", .1, None), ((0, -5.9, 10.4), (3.2, 2.8, 1.0), "carrot", .1, None), ((0, -5.3, 8.6), (1.8, 1.2, 2.8), "red", .1, None)]
    h += [((0, y, 15.6 + z), (1.6, 1.9, 2.4), "red", .1, None) for y, z in ((-3, 0), (-1, .7), (1, .1))]
    for s in (-1, 1):
        h += [((s * 2.5, -5.05, 13.0), (2.1, .5, 2.1), "white", .08, None), ((s * 2.2, -5.35, 13.0), (1.1, .4, 1.3), "shadow", .05, None)]
    return build_boxes("Bigchicken", b, jitter=.03), build_boxes("Bigchicken_head", h, jitter=.03)


def build_giant_garden():
    """The town did not change. Everything else did."""
    r = random.Random(21)
    spots = [(x + r.uniform(-1.5, 1.5), y + r.uniform(-2, 2)) for x, y in
             ((-24, 26), (-17, 25), (-12, 30), (-6, 36), (0, 38), (6, 37), (12, 35), (18, 28), (25, 25), (-20, 14), (22, 15), (-28, 8), (29, 8),
              (-14, 40), (20, 40), (-9, 44), (3, 46), (13, 46), (-24, -1), (25, 0), (-11, 15), (11.6, 15), (-3, 33), (9, 33), (-16, 34), (16, 41), (-20, 20), (27, 18))]
    for i, (x, y) in enumerate(spots):
        h, w, bend, b = r.randint(11, 17), r.uniform(2.6, 3.6), r.uniform(-.035, .035), []
        for k in range(h):
            u = 1 - (k / h) ** 2 * .85
            b.append(((bend * k * k, 0, k * 2 + 1), (w * u, .6 + .4 * u, 2.5), "leaves" if i % 3 else "grass_top", .05, "fit"))
        if i in (2, 7, 14):                                                     # a daisy
            z, bx = h * 2 + .5, bend * h * h
            b += [((bx + 2.6 * math.cos(a * math.pi / 4), -.3, z + 2.6 * math.sin(a * math.pi / 4)), (2.0, .7, 2.0), "white", .15, None) for a in range(8)]
            b += [((bx, -.7, z), (2.6, 1.0, 2.6), "petal", .2, None)]
        o = build_boxes("Giantgrass", b, jitter=.06)
        o.location = (x, y, 0)
        f = 1002 + r.randint(0, 9)
        keys(o, "location", 2, [(0, -48, "CONSTANT"), (f, -h * 2 - 7, "BACK"), (f + 15, -.5, "CONSTANT")])
        keys(o, "rotation_euler", 1, [(0, 0, "CONSTANT"), (f + 6, -.05, "BACK"), (f + 26, 0, "CONSTANT")]).modifiers.new("NOISE").strength = .03
        show(o, 996, END + 5)


def build_action_props(cast, homes):
    C, L = "CONSTANT", "LINEAR"
    # 1-2: one holy cow
    o = cow()
    keyvec(o, "location", [(0, (4.25, -1.5, 9.0), C), (12, (4.25, -1.5, 9.0), "QUAD"), (21, (4.25, -1.5, .99), C), (66, (3.2, -.3, 1.45), "SINE"), (102, (3.2, -.3, 1.85), "SINE"), (138, (3.2, -.3, 1.5), C)])
    keys(o, "rotation_euler", 2, [(0, -.35, C), (66, 0, C)])
    for a in range(3):
        keys(o, "scale", a, [(0, 1, C), (21, .66 if a == 2 else 1.18, "BACK"), (30, 1, C)])
    show(o, 0, 138)
    dust(21, (4.25, -1.6, .1), 16, 1.9, .2, "path")
    halo = build_boxes("Halo", [((math.cos(k * math.pi / 8) * .36, math.sin(k * math.pi / 8) * .36, 0), (.15, .15, .08), "halo", .02, None) for k in range(16)])
    keyvec(halo, "location", [(66, (3.2, -1.05, 2.38), "SINE"), (102, (3.2, -1.05, 2.78), "SINE"), (138, (3.2, -1.05, 2.43), C)])
    show(halo, 66, 138)
    hub = empty("Rays")
    keyvec(hub, "location", [(66, (3.2, .6, 1.75), "SINE"), (102, (3.2, .6, 2.15), "SINE"), (138, (3.2, .6, 1.8), C)])
    keys(hub, "rotation_euler", 1, [(66, 0, L), (138, .9, C)])
    for k in range(12):
        a = k * math.pi / 6
        ray = build_boxes("Ray", [((0, 0, 1.5 + (k % 2) * .15), (.16, .05, 1.0 + (k % 2) * .5), "halo", .02, None)])
        ray.parent, ray.rotation_euler = hub, (0, a, 0)
        show(ray, 66, 138)
    # 3: Jax soup
    px, py = 2.75, -2.0
    b = []
    for k in range(12):
        a = k * math.pi / 6 + .26
        for z, w in ((.55, .74), (.85, .84), (1.10, .80)):
            b.append(((px + math.cos(a) * w, py + math.sin(a) * w, z), (.44, .44, .30), "metalb", .03, None))
        b.append(((px + math.cos(a) * .86, py + math.sin(a) * .86, 1.29), (.46, .46, .10), "metal", .02, None))
    b += [((px, py, .42), (1.4, 1.4, .1), "metalb", .02, None), ((px, py, 1.12), (1.5, 1.5, .06), "soup", .02, None)]
    b += [((px + x, py + y, .10), sz, "log", .03, None) for x, y, sz in ((0, -.55, (1.5, .2, .2)), (-.4, -.2, (.2, 1.3, .2)), (.45, -.2, (.2, 1.3, .2)))]
    show(build_boxes("Cauldron", b), 138, 204)
    flames([(px - .5, py - .75, .1, .34), (px + .05, py - .85, .1, .40), (px + .55, py - .72, .1, .32), (px - .15, py - .4, .1, .36)], 138, 204)
    steam((px, py + .1, 1.2), 138, 204, 12)
    for i, (x, y, m) in enumerate(((-.46, -.42, "carrot"), (.42, -.48, "carrot"), (-.05, -.60, "blade"), (.55, .05, "petal"))):
        v = build_boxes("Veg", [((0, 0, 0), (.24, .13, .13), m, .02, None)])
        keyvec(v, "location", [(f, (px + x, py + y, 1.17 + .035 * (-1) ** (j + i)), "SINE") for j, f in enumerate(range(138, 212, 9))])
        v.rotation_euler[2] = i * .8
        show(v, 138, 204)
    ladle = build_boxes("Ladle", [((0, 0, .32), (.06, .06, .9), "spruce", .01, None), ((0, 0, .80), (.20, .20, .14), "metal", .02, None)])
    hold(ladle, cast["baker"], "Arm.R", (0, -.66, .08), (math.radians(20), 0, 0), 138, 204)
    # 4: the bread is fire
    b = [((3.2, -2.05, .45), (2.5, .6, .9), "oak", .03, None), ((3.2, -2.05, .93), (2.7, .78, .08), "spruce", .02, None)]
    show(build_boxes("Counter", b), 204, 276)
    for k in range(4):
        lf = loaf()
        lf.location, lf.rotation_euler = (2.3 + k * .6, -2.1, 1.09), (0, 0, 1.2)
        show(lf, 204, 276)
        flames([(2.18 + k * .6, -2.05, 1.12, .20 + .05 * (k % 2)), (2.40 + k * .6, -2.0, 1.12, .25 - .05 * (k % 2))], 220 + (k * 5) % 8, 276)
    steam((3.2, -1.9, 1.6), 226, 276, 10, 2.4)
    flames([(-.10, .82, 0, .36), (.14, .80, .04, .30), (.0, .86, -.1, .42)], 248, 276, cast["baker"], "Head")
    # 5: groceries
    bag = build_boxes("Bag", [((0, 0, 0), (.36, .26, .46), "cream", .02, None), ((-.06, 0, .34), (.12, .12, .42), "bread", .03, None),
                              ((.10, 0, .28), (.10, .10, .22), "blade", .01, None), ((.02, .06, .27), (.14, .10, .14), "red", .03, None)])
    hold(bag, cast["grandma"], "Arm.R", (.06, -.68, .28), (math.radians(-25), 0, 0), 306, 342)
    dust(296, (2.2, -2.0, .1), 12, 1.1, .15, "path")
    dust(319, (2.3, -2.0, .1), 12, 1.1, .15, "path", 3)
    # 6: the grass
    arm = build_boxes("Grass_arm", [((0, 0, .32 + k * .5), (.46, .46, .52), "leaves", .03, "fit") for k in range(4)] + [((0, 0, 0), (.95, .95, .3), "dirt", .04, None)]
                      + [((.28 * s, -.1 * s, .5 + k * .5), (.10, .06, .34), "blade", .01, None) for k in range(4) for s in (-1, 1)])
    hand = build_boxes("Grass_hand", [((-.42, 0, .02), (.78, .74, .30), "leaves", .04, "fit")] + [((-1.02, -.28 + k * .19, 0), (.46, .15, .20), "grass_top", .03, "fit") for k in range(4)]
                       + [((-.35, -.46, 0), (.20, .26, .20), "grass_top", .03, "fit")])
    hand.parent, hand.location = arm, (0, 0, 2.28)
    keyvec(arm, "location", [(342, (-3.55, -4.9, -3.2), C), (366, (-3.55, -4.9, -3.2), "BACK"), (377, (-3.55, -4.9, 0), C)])
    keys(hand, "rotation_euler", 1, [(342, .9, C), (376, .9, "BACK"), (382, .30, "SINE")] + [(f + d, v, "SINE") for f in (384, 392, 400) for d, v in ((2, -.12), (6, .22))] + [(414, .0, C)])
    show(arm, 342, 414), show(hand, 342, 414)
    dust(367, (-3.55, -5.0, .1), 14, 1.3, .17, "dirt")
    # 7: lost and found
    b = [((3.9, -1.9, .53), (.80, .80, 1.02), "spruce", .04, None)] + [((3.9, -1.9, z), (.86, .86, .10), "metal", .02, None) for z in (.22, .84)]
    show(build_boxes("Barrel", b), 414, 486)
    # 8: prices
    zig = [(0, 0), (.5, .8), (1, 1.6), (.5, 2.4), (0, 3.2), (.5, 4.0), (1.0, 4.8), (1.5, 5.6), (2.0, 6.4), (2.5, 7.2)]
    b = [((x - 1, 0, z), (1.0, .9, .95), "red", .05, None) for x, z in zig]
    b += [((1.9 - i * .8 + .4, 0, 8.4), (.85, .9, .85), "red", .05, None) for i in range(1, 3)] + [((2.3, 0, 8.4 - i * .8), (.85, .9, .85), "red", .05, None) for i in range(0, 3)]
    b += [((-1, 0, -.9 - k), (1.0, .9, 1.0), "red", .05, None) for k in range(8)]
    ar = build_boxes("Pricearrow", b)
    keyvec(ar, "location", [(486, (0, 5.4, -9), C), (513, (0, 5.4, -4), "QUART"), (524, (0, 5.4, 8.2), "SINE"), (557, (0, 5.4, 9.4), C)])
    show(ar, 486, 558)
    for m, sd, n, sz in (("roof_blue", 0, 16, .7), ("oak", 1, 12, .55), ("gold", 2, 18, .3)):
        dust(516, (.4, 5.0, 7.0), n, 5.0, sz, m, sd)
    # 9-10: dinner
    whole, eaten = homes["mine"][0], homes["eaten"][0]
    for ch in whole.children:
        show(ch, 0, 630)
    for ch in eaten.children:
        show(ch, 630, END + 5)
    belly = build_boxes("Belly", [((0, 0, 0), (.74, .60, .62), "jaxgreen", .12, None)])
    hold(belly, cast["jax"], "Torso", (0, .20, .12), (0, 0, 0), 630, 684)
    snack = build_boxes("Snack", [((0, 0, 0), (.34, .34, .34), "roof_blue", .03, "fit")])
    hold(snack, cast["jax"], "Arm.R", (0, -.78, .06), (0, 0, 0), 630, 684)
    for i, (x, y, m) in enumerate(((3.3, -1.0, "oak"), (-.7, -.6, "roof_blue"), (3.0, 1.6, "roof_blue"), (.9, .8, "oak"), (1.3, -.7, "log"))):
        cr = build_boxes("Crumb", [((0, 0, .17), (.34, .34, .34), m, .02, "fit")])
        cr.location, cr.rotation_euler = (x, y, 0), (0, 0, i * .7)
        show(cr, 630, 684)
    # 11: the rule, and tape
    X = [((k * .22, -.13, k * .22 * s), (.34, .06, .34), "red", .01, None) for k in range(-4, 5) for s in (-1, 1) if k or s > 0]
    b = [((0, 0, 0), (2.9, .14, 2.3), "white", .04, None), ((0, .05, 0), (3.1, .12, 2.5), "log", .04, None), ((0, .1, -2.3), (.26, .2, 2.4), "log", .02, None),
         ((0, -.09, .12), (1.7, .05, 1.1), "black", .02, None), ((0, -.10, .12), (1.5, .06, .9), "white", .02, None), ((-.45, -.09, -.56), (.34, .05, .36), "black", .01, None)]
    b += X
    sign = build_boxes("Rule", b)
    sign.location = (3.0, 1.5, 3.35)
    show(sign, 684, 750)
    for n, spans in (("milo", [(TAPED, 1368)]), ("jax", [(TAPED, 1134)]), ("grandma", [(TAPED, 1068)]), ("baker", [(TAPED, 924)]), ("mayor", [(TAPED, 750)]),
                     ("t0", [(TAPED, 750)]), ("t2", [(TAPED, 750)])):
        tape = build_boxes("Tape", [((0, 0, 0), (.36, .135, .02), "red", .004, None), ((0, 0, -.12), (.462, .135, .22), "red", .004, None)])
        hold(tape, cast[n], "Head", (0, .085, .247), (0, 0, 0), *spans)
    # 12: peace and quiet, and one normal chicken
    b = [((3.2, -1.55, .40), (3.0, .62, .10), "oak", .02, None), ((3.2, -1.22, .85), (3.0, .10, .50), "oak", .02, None)]
    b += [((3.2 + s * 1.2, -1.5, .18), (.14, .5, .36), "log", .02, None) for s in (-1, 1)]
    show(build_boxes("Bench", b), 750, 810)
    ck, wings = chicken()
    keyvec(ck, "location", [(750 + i * 5, (5.3 - i * .36, -3.1, .35 + .05 * (i % 2)), "SINE") for i in range(13)])
    keys(ck, "rotation_euler", 2, [(750, -math.pi / 2, C), (793, -math.pi / 2, "SINE"), (799, -.2, C)])
    show(ck, 750, 810)
    for w in wings:
        show(w, 750, 810)
    flap(wings, 796, 810, 4, 30)
    # 13-16: tourist kit
    case = build_boxes("Suitcase", [((0, 0, 0), (.16, .56, .42), "rose", .03, None), ((0, 0, .25), (.05, .18, .06), "black", .01, None)])
    hold(case, cast["tourist"], "Arm.R", (0, -.95, 0), (math.radians(-90), 0, 0), 810, 870)
    camera = build_boxes("Camera", [((0, 0, 0), (.24, .16, .12), "black", .02, None), ((0, -.01, .09), (.12, .11, .10), "metal", .02, None), ((-.07, .09, 0), (.06, .03, .06), "red", .01, None),
                                    ((.11, .19, -.02), (.03, .30, .03), "log", .004, None), ((-.11, .19, -.02), (.03, .30, .03), "log", .004, None)])
    hold(camera, cast["tourist"], "Torso", (0, .28, .19), (0, 0, 0), (810, 870), (924, 1068))
    build_giant_garden()
    dust(1006, (3.2, -2.5, .1), 14, 3.0, .2, "path")
    # 17, 19: the new neighbour
    body, a = ant()
    keyvec(body, "location", [(1068, (.55, -1.7, 0), "SINE")] + [(1074 + i * 7, (.55, -1.7, .05 * (i % 2)), "SINE") for i in range(9)] + [(1206, (3.15, -.4, .02), C)])
    keys(body, "rotation_euler", 2, [(1068, .15, C), (1092, .15, "BACK"), (1100, .55, C), (1206, 0, C)])
    keys(body, "rotation_euler", 1, [(1068, 0, C), (1206, 0, "SINE"), (1214, .06, "SINE"), (1222, -.06, "SINE"), (1230, .06, "SINE"), (1240, 0, C)])
    pts = [(1068 + i * 5, .35 * (-1) ** i, "SINE") for i in range(5)] + [(1096, 0, "BACK"), (1101, .75, C), (1116, .75, "SINE"), (1122, 0, C), (1206, 0, C)]
    keys(a, "rotation_euler", 1, pts)
    show(body, (1068, 1134), (1206, 1254)), show(a, (1068, 1134), (1206, 1254))
    # 18: the plan
    def icon(x, z, s):
        out = [((x, -.10, z), (s, .05, s * .8), "oak", .01, None), ((x, -.12, z - s * .2), (s * .28, .05, s * .4), "black", .005, None)]
        return out + [((x, -.11, z + s * (.48 + k * .18)), (s * (1.3 - k * .42), .05, s * .19), "roof_blue", .005, None) for k in range(3)]
    b = [((0, 0, 0), (3.1, .14, 1.9), "white", .04, None), ((0, .05, 0), (3.3, .12, 2.1), "log", .04, None)] + [((s * 1.2, .1, -2.0), (.16, .16, 2.2), "log", .02, None) for s in (-1, 1)]
    b += icon(-1.12, -.42, .36) + icon(.74, -.24, 1.0) + [((-.42, -.10, -.3), (.44, .05, .16), "red", .01, None)]
    b += [((-.16 + k * .09, -.10, -.3), (.10, .05, .52 - k * .16), "red", .005, None) for k in range(3)]
    plan = build_boxes("Plan", b)
    plan.location = (3.2, -.7, 3.15)
    show(plan, 1134, 1206)
    # 20-22: chicken
    bod, head = big_chicken()
    S = .8
    bod.scale = head.scale = (S, S, S)
    X0, Y0, Z0 = 3.0, 21.0, 14.3 * S
    keyvec(bod, "location", [(1254, (X0, Y0, Z0 + 45), C), (1279, (X0, Y0, Z0 + 45), "QUAD"), (1285, (X0, Y0, Z0), C), (1368, (X0, 23, 5), C)])
    keyvec(head, "location", [(1254, (X0, Y0 - 5, Z0 + 49), C), (1279, (X0, Y0 - 5, Z0 + 49), "QUAD"), (1285, (X0, Y0 - 5, Z0 + 4), C), (1368, (X0, 17.5, 8.5), "SINE"),
                              (1420, (X0, 16.5, 8.0), "SINE"), (1428, (X0, 18, 10.0), "QUART"), (1442, (X0, 5.2, .9), C)])
    keys(head, "rotation_euler", 0, [(1254, 0, C), (1308, .10, "SINE"), (1326, .42, C), (1368, .62, "SINE"), (1420, .74, "SINE"), (1428, .5, "QUART"), (1442, .95, C)])
    keys(head, "rotation_euler", 1, [(1254, 0, C), (1334, 0, "BACK"), (1339, .32, C), (1356, .32, "BACK"), (1361, -.1, C), (1368, 0, C), (1390, 0, "BACK"), (1395, .3, C), (1408, .3, "BACK"), (1413, 0, C)])
    show(bod, 1254, END + 5), show(head, 1254, END + 5)
    dust(1285, (3.0, 14, .3), 22, 7.0, .5, "path")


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
    dict(f=0, cam=((3.1, -6.8, 1.5), (3.1, -6.4, 1.5)), at=((3.1, -2, 1.75), (3.1, -2, 1.6)), lens=28, fs=3.2, focus="milo", who=("milo",), shake=((21, 32, .22),)),
    dict(f=66, cam=((3.2, -7.4, 1.2), (3.2, -6.7, 1.2)), at=((3.2, 0, 1.9), (3.2, 0, 2.0)), lens=28, fs=4, focus=(3.2, -1, 2), who=()),
    dict(f=138, cam=((3.2, -7.3, 1.8), (3.15, -6.9, 1.8)), at=((3.2, -2, 1.45), (3.15, -2, 1.45)), lens=29, fs=3.2, focus="jax", who=("jax", "baker")),
    dict(f=204, cam=((3.2, -6.3, 1.6), (3.2, -5.8, 1.65)), at=((3.2, -1.6, 1.6), (3.2, -1.6, 1.7)), lens=28, fs=3.2, focus="baker", who=()),
    dict(f=276, cam=((3.2, -7.0, 1.5), (3.2, -6.7, 1.5)), at=((3.25, -2, 1.4), (3.25, -2, 1.4)), lens=29, fs=3.2, focus="milo", who=("milo",)),
    dict(f=342, cam=((-4.25, -9.8, 1.5), (-4.25, -9.3, 1.5)), at=((-4.2, -5, 1.45), (-4.2, -5, 1.55)), lens=30, fs=3.2, focus="t2", who=("t2@376",)),
    dict(f=414, cam=((3.05, -6.9, 1.5), (3.15, -6.4, 1.5)), at=((3.1, -2, 1.25), (3.2, -2, 1.25)), lens=29, fs=3.2, focus="teacher", who=("teacher",)),
    dict(f=486, cam=((1.7, -9.0, 1.5), (1.7, -10.0, 1.4)), at=((1.7, 2, 2.9), (1.7, 2, 5.4)), lens=24, fs=5.6, focus="mayor", who=(), shake=((514, 530, .35),)),
    dict(f=558, cam=((1.0, -6.6, 1.5), (.95, -5.5, 1.55)), at=((1.0, -2, 1.75), (.95, -2, 1.65)), lens=28, fs=3.2, focus="jax", who=("jax",)),
    dict(f=630, cam=((1.2, -8.6, 1.5), (1.2, -8.1, 1.5)), at=((1.2, 0, 2.7), (1.2, 0, 2.6)), lens=25, fs=5.6, focus="milo", who=("milo", "jax")),
    dict(f=684, cam=((3.05, -8.6, 1.7), (3.05, -8.0, 1.7)), at=((3.05, -1, 2.35), (3.05, -1, 2.3)), lens=27, fs=5.6, focus="milo", who=("milo",)),
    dict(f=750, cam=((3.2, -7.2, 1.2), (3.2, -6.7, 1.2)), at=((3.2, -1.8, 1.2), (3.2, -1.8, 1.2)), lens=29, fs=4, focus="milo", who=("milo", "grandma")),
    dict(f=810, cam=((3.3, -7.2, 1.5), (3.2, -6.0, 1.5)), at=((3.5, -2, 1.6), (3.2, -2, 1.5)), lens=28, fs=3.2, focus="tourist", who=("tourist@844",)),
    dict(f=870, cam=((3.05, -6.9, 1.6), (3.05, -6.3, 1.6)), at=((3.05, -1.8, 1.5), (3.05, -1.8, 1.5)), lens=29, fs=4, focus="milo", who=("milo", "baker", "grandma")),
    dict(f=924, cam=((3.15, -6.7, 1.6), (3.15, -5.9, 1.65)), at=((3.15, -2, 1.6), (3.15, -2, 1.6)), lens=28, fs=4, focus="tourist", who=("tourist",)),
    dict(f=996, cam=((3.2, -8.6, 1.6), (3.2, -11.4, 1.8)), at=((3.2, 1, 2.2), (3.2, 6, 7.6)), lens=24, fs=8, focus="tourist", who=(), shake=((1002, 1030, .3),)),
    dict(f=1068, cam=((1.35, -7.0, 1.5), (1.35, -6.6, 1.5)), at=((1.35, -1.5, 1.65), (1.35, -1.5, 1.65)), lens=28, fs=4, focus="milo", who=("milo",)),
    dict(f=1134, cam=((3.2, -7.9, 1.8), (3.2, -7.5, 1.8)), at=((3.2, -1.6, 2.35), (3.2, -1.6, 2.35)), lens=28, fs=4.5, focus="jax", who=("milo", "jax")),
    dict(f=1206, cam=((3.15, -7.0, 1.6), (3.15, -6.7, 1.6)), at=((3.15, -1.8, 1.6), (3.15, -1.8, 1.6)), lens=28, fs=4, focus="jax", who=("jax",)),
    dict(f=1254, cam=((3.0, -6.0, 1.6), (3.0, -5.4, 1.6)), at=((3.0, -2.4, 1.7), (3.0, -2.4, 1.75)), lens=26, fs=4, focus="jax", who=("jax",), shake=((1285, 1300, .25),)),
    dict(f=1308, cam=((3.0, -8.0, 1.0), (3.0, -8.6, .9)), at=((3.0, 6, 8.2), (3.0, 6, 9.4)), lens=20, fs=8, focus="jax", who=()),
    dict(f=1368, cam=((3.0, -6.6, 1.2), (3.0, -6.6, 1.2)), at=((3.0, -1, 2.7), (3.0, -1, 3.0)), lens=21, fs=5.6, focus="milo", who=("milo",)),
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
                if hit and not ob.hide_render and (loc - mid).length > .5 and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Steam", "Flame")):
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
    mp4_settings(sc, out / "in_this_town_literally.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_literally.mp4"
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
    homes = {n: house(n, look, PLOTS.get(n, PLOTS["mine"])) for n, look in HOMES.items()}
    cast = cast_and_animate()
    build_action_props(cast, homes)
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_literally.blend"))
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
