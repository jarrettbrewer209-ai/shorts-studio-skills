"""In This Town: "Your house moves if it doesn't like you" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_moving_houses.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 1200             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.60  In this town, if your house doesn't like you, it leaves.
    02.85-05.60  Like, it grows legs. Mine left while I was taking out the trash.
    05.90-08.80  So everybody sucks up to their house. You compliment the curtains.
    09.10-11.85  You feed it snacks. Mine only eats premium firewood.
    12.10-14.90  My neighbor forgot one birthday, and his house moved two towns over.
    15.10-17.50  He kept the door. He still knocks.
    17.90-20.80  Then things got weird. My house started seeing someone.
    21.10-23.70  The bakery. Who is way out of its league.
    24.10-27.00  They go on dates now, and nobody checks if I'm still inside.
    27.35-30.00  Now there's a shed. Apparently I'm the uncle.
    30.35-33.50  But last night, every house in town stood up at the same time.
    33.85-36.30  No note, no goodbye. They just started walking.
    36.60-39.70  So I checked the map, and they do this every single night.
    40.05-42.80  This town is four hundred miles from where it started.
    43.10-45.80  They were never leaving us. They were running from something.
    46.20-47.70  And it just caught up.
    48.80-50.20  It's their mom.
    51.40-54.20  They haven't called her in a hundred years.
    55.00-56.60  So she brought soup.
    57.40-59.20  And she says I look skinny.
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
    p = argparse.ArgumentParser(prog="in_this_town_moving_houses.py", description="Build and render the short.")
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
    w = np.tile(hexc("ffc163"), (16, 16, 1)) * (0.88 + 0.12 * rng("w").random((16, 16, 1)))
    w[:7, 9:] = hexc("ffdc94")
    w[[0, 15]] = w[:, [0, 15]] = hexc("4a3018")
    w[7:9] = w[:, 7:9] = hexc("5d3f22")
    t["window"] = w
    l = np.tile(hexc("ffce72"), (8, 8, 1))
    l[2:6, 2:6] = hexc("fff0bd")
    l[[0, 7]] = l[:, [0, 7]] = hexc("9c6a2a")
    t["lantern"] = l
    m = speckle("m", ["cdd3e2", "c2c9da", "d8deeb"])
    for r, c, s in ((1, 11, 3), (11, 1, 3), (13, 11, 2), (2, 3, 2), (8, 13, 2)):
        m[r:r + s, c:c + s] = hexc("9fa8c0")
    t["moon"] = m
    t["metal"] = speckle("me", ["6f7686", "666d7d", "79808f"])
    e = np.tile(hexc("fff0b8"), (12, 12, 1))
    e[[0, 11]] = e[:, [0, 11]] = hexc("6b4a24")
    t["eyeglow"] = e
    m = speckle("map", ["e9d7a6", "e2ce98", "efdfb4"], 48)[:32]
    m[:, :3] = m[22:, 34:] = m[27:, 26:] = hexc("7fb0c4")                   # sea
    for c, w in ((9, 5), (15, 7), (23, 5), (31, 6)):                         # mountains
        for k in range(w):
            m[8 + k // 1 - w // 2 + 2, c - k // 2:c + k // 2 + 1] = hexc("a08a63" if k > 1 else "f4f0e4")
    for r, c in ((17, 8), (19, 13), (16, 27), (24, 9), (26, 16), (12, 38), (15, 42)):
        m[r:r + 2, c:c + 2] = hexc("5f9150")
    for k in range(-2, 3):                                                   # X = where the town began
        m[5 + k, 43 + k] = m[5 + k, 43 - k] = hexc("c8342e")
    m[24:28, 4:8], m[23, 5:7] = hexc("3b5488"), hexc("3b5488")               # the town tonight
    m[[0, 31]] = m[:, [0, 47]] = hexc("8a6a3c")
    t["map"] = m
    for name, c in (("gold", "ffc62e"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
                    ("wax", "efe6cf"), ("red", "d8433b"), ("moonlid", "555e78"), ("moonhand", "9aa6c6"), ("mooneye", "fff2b8"),
                    ("cloud", "8fa3cf"), ("star", "dfe8ff"), ("firefly", "ffd36b"), ("sweat", "8fd6ff"),
                    ("heart", "ff4f7e"), ("bread", "c98a45"), ("soup", "f0872e"), ("carrot", "ff7a22"), ("steam", "e8eef8"), ("petal", "f4d35e"), ("blade", "5a9c40")):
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
SPECIAL = {"window": (5.0, .5, 0), "lantern": (16, .5, 0), "moon": (.30, .9, 0), "star": (3.0, .5, 0), "firefly": (22, .5, 0),
           "gold": (.25, .3, .7), "metal": (0, .4, .5), "flame": (28, .5, 0), "sweat": (.6, .2, 0), "cloud": (.10, 1, 0),
           "eyeglow": (1.25, .5, 0), "heart": (1.6, .5, 0), "map": (.18, .9, 0), "soup": (.5, .3, 0), "steam": (.25, 1, 0)}
ALIAS = {"flame": "lantern"}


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
PLOTS = {"mine": (0, 6), "bakery": (7.5, 9.5), "gus": (-14.5, 8), "h3": (-7.4, 9.5), "h4": (15, 9.5), "b1": (-12, 19),
         "b2": (-4.6, 19), "b3": (10, 19), "b4": (17.5, 19)}
BOARD = (-6.0, -7.0)                                        # notice board with the map


class Town:
    def __init__(self):
        self.v, self.props, self.lamps = {}, [], []
        self.r = random.Random(7)

    def prop(self, c, s, mat, bevel=.012, uv=None):
        self.props.append((c, s, mat, bevel, uv))

    def lantern(self, x, y, z, light=0):
        self.prop((x, y, z), (.34, .34, .40), "lantern", .03, "fit")
        self.prop((x, y, z + .24), (.42, .42, .08), "black")
        self.prop((x, y, z - .23), (.42, .42, .06), "black")
        if light:
            self.lamps.append(((x, y, z), light))

    def lamp_post(self, x, y, light=0, arm=0):
        self.prop((x, y, 1.45), (.2, .2, 2.9), "log")
        self.prop((x, y, .12), (.44, .44, .24), "cobble")
        self.prop((x + arm * .35, y, 2.95), (.95 if arm else .3, .16, .14), "log")
        self.lantern(x + arm * .7, y, 2.55 if arm else 3.25, light)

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
    for x in range(-44, 45):
        for y in range(-34, 84):
            far = max(0, max(abs(x) - 27, y - 36, -20 - y))
            wave = 1.6 * math.sin(x * .23 + 1) * math.cos(y * .19) + 1.2 * math.sin((x + y) * .13)
            height[x, y] = max(0, min(8, int(far * .40 + (wave if far else 0))))
    plot = lambda x, y: any(abs(x + .5 - px) <= 3 and abs(y + .5 - py) <= 3 for px, py in PLOTS.values())
    road = lambda x, y: (-24 < x < 24 and -2 <= y <= 1) or (abs(x - 3) <= 1 and -20 < y < 30) or \
        any(abs(x + .5 - px) < 1 and 1 < y < py for px, py in PLOTS.values() if py < 12)
    for (x, y), h in height.items():
        low = min(height.get((x + dx, y + dy), h) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        for z in range(low, h + 1):
            t.v[x, y, z - 1] = "grass" if z == h else "dirt"
        if plot(x, y):
            t.v[x, y, -1] = "dirt" if (x * 7 + y * 3) % 5 else "cobble"      # what is left when a house walks off
        elif road(x, y):
            t.v[x, y, -1] = "path"
    for x, y, k in ((-10, 22, "leaves_pink"), (18, 13, "leaves"), (-19, 11, "leaves"),
                    (20, 2, "leaves_pink"), (-21, 3, "leaves"), (8, 23, "leaves"), (-13, -9, "leaves_pink"), (12, -9, "leaves")):
        t.tree(x, y, 0, k, 4 + (x % 2))
    taken = []
    for _ in range(1100):
        x, y = r.randint(-42, 42), r.randint(-32, 80)
        lane = abs(x) < 15 and (y > 36 or y < -14)                                       # clear lane for a very large visitor
        if len(taken) > 150 or lane or any(abs(x - a) < 5 and abs(y - b) < 5 for a, b in taken):
            continue
        if abs(x) > 25 or y > 30 or y < -18:
            (t.spruce if r.random() < .75 else t.tree)(x, y, height[x, y])
            taken.append((x, y))
    for x in range(-26, 27, 5):                                              # tree line she steps over
        t.spruce(x + (x % 3), 33 + (x % 2) * 2, 0)
    for x, y, e, a in ((-3.6, 2.6, 60, 1), (4.3, 4.6, 60, 0), (11.2, 5.2, 60, -1), (-10.8, 2.6, 60, 1), (-1.2, 12.5, 45, 1),
                       (6.6, 13, 45, -1), (-18.5, 2.6, 45, 1), (18.4, 2.6, 45, -1), (-8.4, -4.6, 0, 1), (12, -5, 40, -1),
                       (-7.4, 21, 40, 1), (7.4, 21, 40, -1)):
        t.lamp_post(x, y, e, a)
    for x0 in (-18, -11, 10.6, 17.2):
        for k in range(2):
            t.prop((x0 + k, 2.6, .5), (.2, .2, 1.0), "spruce")
            for z in (.45, .8):
                t.prop((x0 + k + .5, 2.6, z), (.9, .09, .13), "spruce")
    for x, y, z, s in ((-3.2, 3.8, .4, .8), (-3.9, 3.4, .3, .6), (11.0, 4.2, .4, .8), (11.0, 4.1, 1.05, .5), (-10.9, 4.3, .4, .8),
                       (3.9, 10.6, .4, .8), (-17.9, 4.6, .35, .7)):
        t.prop((x, y, z), (s, s, s), "spruce", .03)
        t.prop((x, y, z), (s + .04, s * .16, s + .04), "log", .01)
    # notice board
    bx, by = BOARD
    for s in (-1, 1):
        t.prop((bx + s * 1.05, by, 1.2), (.16, .16, 2.4), "log")
    t.prop((bx, by, 1.62), (2.0, .10, 1.35), "oak")
    t.prop((bx, by, 2.42), (2.5, .5, .12), "roof_red")
    t.prop((bx, by - .07, 1.62), (1.76, .03, 1.16), ["white"] * 2 + ["map"] + ["white"] * 3, .004, "fit")
    # Gus kept the door
    gx, gy = PLOTS["gus"]
    for s in (-1, 1):
        t.prop((gx + s * .60, gy - 2.4, 1.05), (.18, .22, 2.1), "log")
    t.prop((gx, gy - 2.4, 2.18), (1.5, .24, .18), "log")
    for _ in range(1500):
        x, y = r.uniform(-22, 24), r.uniform(-14, 27)
        cx, cy = math.floor(x), math.floor(y)
        if (cx, cy, 0) in t.v or road(cx, cy) or plot(cx, cy) or height.get((cx, cy), 1) or (y < 0 and r.random() < .6):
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
    for i, (p, e) in enumerate(t.lamps):
        point_light(f"Lantern_{i:02d}", p, e, (1, .60, .26), .16)


def point_light(name, loc, energy, color, radius=.25):
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size = energy, color, radius
    ob = bpy.data.objects.new(name, d)
    ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    # lantern bodies glow but must not trap the light inside them: the lamp sits in a box, so it is linked slightly out
    ob.location.z -= .36 if name.startswith("Lantern") else 0
    return ob


def build_sky():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Dusk")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    tc, sep, ramp = (nt.nodes.new(n) for n in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Background"].inputs[0])
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0, (.115, .20, .42, 1)
    cr.elements[1].position, cr.elements[1].color = .75, (.010, .020, .085, 1)
    cr.elements.new(.12).color = (.075, .15, .37, 1)
    cr.elements.new(.35).color = (.028, .062, .21, 1)
    nt.nodes["Background"].inputs[1].default_value = .95
    r = random.Random(3)
    stars = []
    for _ in range(420):
        az, el = r.uniform(0, 2 * math.pi), math.radians(r.uniform(9, 80))
        s = r.choice((.45, .45, .7, 1.0))
        stars.append(((190 * math.cos(el) * math.sin(az), 30 + 190 * math.cos(el) * math.cos(az), 190 * math.sin(el)),
                      (s, s, s), "star", .01, None))
    build_boxes("Stars", stars)
    clouds = []
    for _ in range(20):
        cx, cy, cz = r.uniform(-90, 90), r.uniform(-90, 140), r.uniform(38, 52)
        if -55 < cx < 30 and cy > 20:
            continue                                            # keep the moon clear
        for _ in range(6):
            clouds.append(((cx + r.uniform(-8, 8), cy + r.uniform(-4, 4), cz + r.uniform(-.8, .8)),
                           (r.randint(5, 11), r.randint(4, 7), r.choice((1.5, 2.5))), "cloud", .1, None))
    c = build_boxes("Clouds", clouds)
    keys(c, "location", 0, [(0, 0, "LINEAR"), (END, 7, "LINEAR")])
    d = bpy.data.lights.new("Moonlight", "SUN")
    d.energy, d.color, d.angle = 1.0, (.50, .66, 1), .05
    ob = bpy.data.objects.new("Moonlight", d)
    ob.rotation_euler = (math.radians(48), 0, math.radians(-28))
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
         "Hat": ("Head", (0, 0, 32)), "Glasses": ("Head", (0, -4, 28))}
D = math.radians
# channel -> list of (bone, path, index, function)
CH = {"x": [("Root", "location", 0, float)], "z": [("Root", "location", 1, float)],
      "y": [("Root", "location", 2, lambda v: -v)], "yaw": [("Root", "rotation_euler", 1, D)],
      "lean": [("Torso", "rotation_euler", 0, D)], "twist": [("Torso", "rotation_euler", 1, D)],
      "side": [("Torso", "rotation_euler", 2, D)],
      "nod": [("Head", "rotation_euler", 0, D)], "turn": [("Head", "rotation_euler", 1, D)],
      "tilt": [("Head", "rotation_euler", 2, D)],
      "armL": [("Arm.L", "rotation_euler", 0, lambda v: -D(v))], "armR": [("Arm.R", "rotation_euler", 0, lambda v: -D(v))],
      "outL": [("Arm.L", "rotation_euler", 2, D)], "outR": [("Arm.R", "rotation_euler", 2, lambda v: -D(v))],
      "legL": [("Leg.L", "rotation_euler", 0, lambda v: -D(v))], "legR": [("Leg.R", "rotation_euler", 0, lambda v: -D(v))],
      "eyes": [("Eye.L", "scale", 1, float), ("Eye.R", "scale", 1, float)],
      "look": [("Pupil.L", "location", 0, lambda v: v * PX), ("Pupil.R", "location", 0, lambda v: v * PX)],
      "brow": [("Brow.L", "location", 1, lambda v: v * PX), ("Brow.R", "location", 1, lambda v: v * PX)],
      "angry": [("Brow.L", "rotation_euler", 2, D), ("Brow.R", "rotation_euler", 2, lambda v: -D(v))],
      "mouthw": [("Mouth", "scale", 0, float)], "mouth": [("Mouth", "scale", 1, float)],
      "hat": [("Hat", "location", 1, float)], "hatspin": [("Hat", "rotation_euler", 1, D)],
      "glasses": [("Glasses", "location", 1, lambda v: v * PX)]}
DEFAULT = {"eyes": 1.0, "mouthw": 1.0, "mouth": 0.35, "sq": 1.0}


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
    if look.get("hat"):
        b += [("Hat", (0, 0, 32.5), (11, 11, 1), look["hat"]), ("Hat", (0, 0, 35.6), (7.6, 7.6, 5.4), look["hat"]),
              ("Hat", (0, 0, 33.6), (7.9, 7.9, 1.1), look["tie"]),
              ("Glasses", (0, -4.35, 28.1), (7.6, .5, .6), "101218"), ("Glasses", (2, -4.4, 27.9), (3, .5, 2.4), "101218"),
              ("Glasses", (-2, -4.4, 27.9), (3, .5, 2.4), "101218"), ("Glasses", (2.6, -4.6, 28.4), (.8, .3, .6), "9fb4ff"),
              ("Glasses", (-1.4, -4.6, 28.4), (.8, .3, .6), "9fb4ff"),
              ("Head", (1.6, -4.2, 26.75), (2.6, .5, .7), hair), ("Head", (-1.6, -4.2, 26.75), (2.6, .5, .7), hair)]
    if look.get("beard"):
        b += [("Head", (0, -3.9, 24.1), (7, 1.2, 1.9), hair), ("Head", (0, -4.0, 22.8), (4, 1.0, 1.4), hair)]
    return b


class Actor:
    default = DEFAULT
    up = 1                                                      # which axis of the root scale is up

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
        return self.cur.get(ch, self.default.get(ch, 0.0))

    def targets(self, ch):
        """What a channel drives: (object, data path, index, function, group)."""
        if self.up == 2:                                        # houses are plain objects
            return [(*t, ch) for t in self.ch[ch]]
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
                if self.up == 2 and c.startswith("arm"):
                    continue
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
        root = 'pose.bones["Root"].scale' if self.up == 1 else "scale"
        for c, v in self.default.items():
            self.k.setdefault(c, [(0, v, "CONSTANT")])
        for c, pts in self.k.items():
            if c == "sq":
                for i in range(3):
                    keys(self.rig, root, i, [(f, self.size * (v if i == self.up else v ** -.5), e) for f, v, e in pts], "Root")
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


# ------------------------------------------------------------------------------------------------- living houses
LEG = 1.3


def empty(name, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


class House(Actor):
    """A 5x5 house that can stand up. Origin = middle of the floor, front = -Y, windows = eyes, door = mouth."""
    default = {"eyes": 1.0, "sq": 1.0, "rise": 0.0}
    up = 2

    def _build(self, name, look):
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
                        add((i, j, 4.5 + n), (1, 1, 1), "window" if n == 0 and i == 0 and j == -2 and look.get("attic") else wall,
                            .014, "fit")
        for k in range(3):
            add((1, 1, 6.2 + k * .8), (.8, .8, .8), "brick")
        add((0, -2.75, .08), (1.6, .8, .16), "cobble")
        for s in (-1, 1):
            add((s * 1.4, -2.6, 2.14), (1.5, .26, .16), "log")
            if look.get("lashes"):
                for k in (-1, 0, 1):
                    add((s * 1.4 + (k + s * .6) * .42, -2.72, 3.72), (.12, .3, .34), "black")
                add((s * 1.4 + s * .55, -2.58, 1.86), (.55, .1, .28), "leaves_pink")
        if look.get("bakery"):
            for k in range(6):
                add((-1.25 + k * .5, -2.95, 2.0), (.5, .8, .14), "red" if k % 2 else "white")
            add((0, -3.1, 4.75), (1.1, .2, .5), "bread", .05)
            add((0, -3.1, 5.1), (.7, .2, .3), "bread", .05)
        if look.get("mom"):
            for i, z in ((0, 8.1), (-1.1, 7.2), (1.1, 7.2), (-2.2, 6.2), (2.2, 6.2), (-3.2, 5.2), (3.2, 5.2)):
                for j in (-2.6, -.9, .8, 2.5):
                    add((i, j, z), (.95, 1.3, .75), "leaves_pink", .12)
                    add((i, j, z), (.55, 1.45, .4), "white", .05)
            for s in (-1, 1):                                                # reading glasses
                for dx, dz, w, h in ((0, .82, 1.8, .16), (0, -.82, 1.8, .16), (.82, 0, .16, 1.8), (-.82, 0, .16, 1.8)):
                    add((s * 1.4 + dx, -2.95, 2.95 + dz), (w, .14, h), "gold", .03)
            add((0, -2.95, 3.0), (1.1, .14, .16), "gold", .03)
            add((0, -2.62, 2.06), (1.3, .2, .24), "red", .05)               # lipstick
            add((0, -2.75, -.55), (3.4, .12, 1.5), "white", .03)            # apron
            for k in range(5):
                add((-1.36 + k * .68, -2.84, -.3 if k % 2 else -.8), (.3, .06, .3), "red", .02)
        if look.get("flower"):
            add((1.7, -2.7, 4.3), (.5, .2, .5), "petal", .05)
        self.rig = root = empty(name)
        self.body = build_boxes(name + "_body", b, jitter=.08)
        self.body.parent = root
        self.o = {"root": root, "body": self.body}
        for s, n in ((1, "L"), (-1, "R")):
            shoe = look.get("shoe", "darkbrick")
            leg = build_boxes(f"{name}_leg{n}", [((0, 0, -.55), (.75, .75, 1.1), "log", .03, None),
                                                 ((0, -.2, -LEG + .25), (1.1, 1.5, .5), shoe, .06, None)])
            leg.parent, leg.location = root, (s * 1.25, 0, 0)
            eye = build_boxes(f"{name}_eye{n}", [((0, 0, 0), (1.25, .12, 1.25), "eyeglow", .03, "fit")])
            pup = build_boxes(f"{name}_pupil{n}", [((0, 0, 0), (.52, .10, .72), "black", .02, None),
                                                   ((.12, -.05, .2), (.14, .04, .14), "white", .01, None)])
            brow = build_boxes(f"{name}_brow{n}", [((0, 0, 0), (1.45, .22, .24), look.get("brow", "log"), .03, None)])
            eye.parent, eye.location = self.body, (s * 1.4, -2.56, 2.95)
            pup.parent, pup.location = eye, (0, -.09, 0)
            brow.parent, brow.location = self.body, (s * 1.4, -2.72, 3.78)
            self.o.update({"leg" + n: leg, "eye" + n: eye, "pup" + n: pup, "brow" + n: brow})
        door = build_boxes(name + "_door", [((.5, 0, .98), (.96, .12, 1.92), look.get("door", "rose"), .02, None),
                                            ((.82, -.1, .95), (.1, .1, .1), "gold", .01, None)])
        door.parent, door.location = self.body, (-.5, -2.5, .02)
        self.o["door"] = door
        if look.get("light", 1):
            l = point_light(name + "_light", (0, -3.3, 2.5), look.get("light", 45), (1, .62, .28), .2)
            l.parent = self.body
        o = self.o
        self.ch = {"x": [(root, "location", 0, float)], "y": [(root, "location", 1, float)], "z": [(root, "location", 2, float)],
                   "yaw": [(root, "rotation_euler", 2, D)],
                   "rise": [(self.body, "location", 2, lambda v: LEG * v)]
                   + [(o["leg" + n], p, 2, f) for n in "LR" for p, f in
                      (("location", lambda v: LEG * v), ("scale", lambda v: max(.01, v)))],
                   "lean": [(self.body, "rotation_euler", 0, D)], "side": [(self.body, "rotation_euler", 1, D)],
                   "turn": [(self.body, "rotation_euler", 2, D)],
                   "legL": [(o["legL"], "rotation_euler", 0, lambda v: -D(v))],
                   "legR": [(o["legR"], "rotation_euler", 0, lambda v: -D(v))],
                   "eyes": [(o["eyeL"], "scale", 2, float), (o["eyeR"], "scale", 2, float)],
                   "look": [(o["pupL"], "location", 0, lambda v: v * .34), (o["pupR"], "location", 0, lambda v: v * .34)],
                   "looky": [(o["pupL"], "location", 2, lambda v: v * .26), (o["pupR"], "location", 2, lambda v: v * .26)],
                   "brow": [(o["browL"], "location", 2, lambda v: 3.78 + v * .3), (o["browR"], "location", 2, lambda v: 3.78 + v * .3)],
                   "angry": [(o["browL"], "rotation_euler", 1, lambda v: -D(v)), (o["browR"], "rotation_euler", 1, D)],
                   "door": [(door, "rotation_euler", 2, lambda v: -D(v))]}

    def sway(self):
        return [(self.body, "rotation_euler", 1, .7, 52), (self.body, "rotation_euler", 0, .5, 67)]

    def chomp(self, f, n=3, gap=5):
        for i in range(n):
            self.to(f + i * gap, f + i * gap + 2, "SINE", door=70)
            self.to(f + i * gap + 2, f + i * gap + 4, "SINE", door=0)

    def tremble(self, f0, f1):
        self.shake(f0, f1, "turn", 1.6)


# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="6b3f22", brow="4a2a16", eye="2c6e6a", top="f2b632",
            trim="d9921f", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1)
GUS = dict(skin="d8b49c", nose="c99a80", hair="d9d6cf", brow="bdb8ae", eye="4a5a6a", top="4e7d62", trim="8fb59c",
           legs="8a8276", shoe="7a4b38", beard=1)
HOMES = {"mine": dict(wall="oak", roof="roof_blue", door="rose", attic=1, light=60),
         "bakery": dict(wall="cream", roof="roof_red", door="teal", lashes=1, bakery=1, flower=1, light=60, shoe="roof_red"),
         "gus": dict(wall="teal", roof="roof_green", door="oak"), "h3": dict(wall="rose", roof="roof_blue", door="teal"),
         "h4": dict(wall="oak", roof="roof_red"), "b1": dict(wall="cream", roof="roof_green", light=0),
         "b2": dict(wall="teal", roof="roof_red", light=0), "b3": dict(wall="spruce", roof="roof_blue", light=0),
         "b4": dict(wall="rose", roof="roof_green", light=0),
         "shed": dict(wall="spruce", roof="roof_red", door="teal", light=0, flower=1),
         "mom": dict(wall="rose", roof="roof_red", door="teal", mom=1, shoe="leaves_pink", brow="spruce", light=0)}
AWAY = dict(x=70, y=-60)


def cast_and_animate():
    milo = Actor("Minecraft_Rig", MILO, (-.9, -.9), 12)
    gus = Actor("Minecraft_Rig_Neighbor", GUS, (-12.9, 2.7), -78)
    h = {n: House("House_" + n, look, PLOTS.get(n, (70, -60)), 0, {"shed": .25, "mom": 4.5}.get(n, 1.0)) for n, look in HOMES.items()}
    mine, bakery, gush, shed, mom = (h[n] for n in ("mine", "bakery", "gus", "shed", "mom"))
    row = [h[n] for n in ("h3", "h4", "b1", "b2", "b3", "b4")]
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0)
    calm = dict(rise=0, eyes=1, look=0, looky=0, brow=0, angry=0, turn=0, lean=0, side=0, door=0, legL=0, legR=0, sq=1, z=0, yaw=0)
    for i, b in enumerate(row):                                             # the others doze in the background
        b.put(0, eyes=.55, look=(-.3, .3)[i % 2])
        for f in range(40 + 23 * i, 700, 118):
            b.to(f, f + 5, look=b.value("look") * -1)

    # 1 | 0-66 | "In this town, if your house doesn't like you, it leaves."
    mine.put(0, eyes=.5, angry=20, look=-.5, looky=-.6, brow=-.4)
    milo.put(0, armL=10, mouth=.6, mouthw=1.3)
    milo.shake(2, 14, "nod", 4)
    mine.to(9, 14, look=.7, looky=0)
    mine.to(15, 22, rise=1, eyes=1, angry=0, brow=.5)
    mine.to(26, 31, yaw=90, look=0, lean=8)
    milo.to(25, 28, eyes=1.3, brow=.9, mouth=.3, mouthw=.8)
    milo.to(29, 33, turn=66)
    mine.walk(31, 64, 17, 2.4, swing=48, bounce=.55, step=6)
    milo.to(46, 50, turn=0, eyes=1.45, mouth=2.0, brow=1.2, armR=150, outR=-20)
    milo.jump(50, 58, .22)

    # 2 | 66-138 | "Like, it grows legs. Mine left while I was taking out the trash."
    milo.put(66, **rest)
    milo.put(66, x=-.55, y=-1.3, yaw=8, eyes=.8, brow=-.1, armL=40)
    mine.put(66, x=2.6, y=11, yaw=180, lean=8, rise=1)
    mine.walk(67, 137, 2.8, 40, swing=48, bounce=.5, step=6, turn=False)
    milo.shake(70, 80, "nod", 5)
    milo.to(84, 88, turn=52, look=.4)
    milo.to(97, 101, turn=0, look=0, mouth=.7, armL=48, outL=26, armR=60, outR=40)
    milo.to(112, 115, armL=12, armR=10, outR=5, brow=-.4, eyes=.6, mouth=.2)
    milo.to(124, 129, nod=16, tilt=8)

    # 3 | 138-216 | "So everybody sucks up to their house. You compliment the curtains."
    gus.put(138, yaw=-84, turn=-24, nod=-10, armL=70, armR=70, outL=-16, outR=-16, mouth=.8, mouthw=1.3)
    gush.put(138, eyes=.55, look=.5, looky=-.4, brow=.5, angry=-8)
    gus.jump(144, 152, .14)
    gus.jump(156, 164, .14)
    gus.to(168, 172, armL=130, outL=8)
    gush.to(172, 176, look=-.6, looky=.3, eyes=.75)
    gush.to(184, 189, eyes=.40, brow=1.2, side=-3)
    gush.to(196, 202, side=3)
    gus.to(190, 194, yaw=-40, turn=36, nod=0, mouth=.4, mouthw=1.5, eyes=1.35, armL=70)

    # 4 | 216-288 | "You feed it snacks. Mine only eats premium firewood."
    mine.put(216, **calm)
    mine.put(216, x=0, y=6, eyes=.7, look=.5, looky=-.5, angry=8)
    milo.put(216, **rest)
    milo.put(216, x=1.75, y=.9, yaw=-140, armR=60, nod=-8)
    mine.to(224, 228, eyes=1.0, angry=0, brow=.8)
    mine.to(230, 234, door=85)
    milo.to(228, 233, armR=-35, lean=-8)
    milo.to(234, 238, armR=120, lean=12)
    mine.to(244, 246, "SINE", door=0)
    mine.chomp(248, 3, 6)
    mine.to(246, 249, eyes=.35, brow=1)
    for f in (249, 255, 261):
        mine.to(f, f + 2, "SINE", sq=.94)
        mine.to(f + 2, f + 5, "SINE", sq=1.0)
    milo.to(248, 252, lean=0, armR=20)
    milo.to(262, 267, yaw=-60, turn=26, armR=95, outR=20, mouth=.7, mouthw=1.5, nod=0)
    mine.to(268, 272, eyes=.9, look=.6, looky=-.4)

    # 5 | 288-360 | "My neighbor forgot one birthday, and his house moved two towns over."
    gush.put(288, **AWAY)
    gus.put(288, **rest)
    gus.put(288, x=-14.4, y=3.9, yaw=4, mouth=.9, mouthw=1.4, brow=.7, armL=60, armR=60, outL=30, outR=30)
    gus.jump(291, 299, .15)
    gus.to(308, 312, turn=70, armL=20, armR=20, outL=8, outR=8, mouth=.5, mouthw=1)
    gus.to(320, 324, turn=-70)
    gus.to(332, 337, turn=0, nod=0, eyes=.75, brow=-.1, mouth=.2, mouthw=.8, angry=-18)
    gus.to(344, 351, "SINE", nod=20, armL=4, armR=4)

    # 6 | 360-426 | "He kept the door. He still knocks."
    gus.put(360, **rest)
    gus.put(360, x=-15.1, y=5.05, yaw=84, turn=-14, angry=-14, mouth=.2, armL=60)
    for f in (364, 370, 376):
        gus.to(f, f + 2, "SINE", armL=98)
        gus.to(f + 2, f + 5, "SINE", armL=78)
    gus.to(384, 388, armL=10, tilt=14)
    gus.to(394, 398, tilt=0, turn=-50, eyes=.8)
    for f in (406, 412):
        gus.to(f, f + 2, "SINE", armL=98)
        gus.to(f + 2, f + 5, "SINE", armL=78)

    # 7 | 426-504 | "Then things got weird. My house started seeing someone."
    mine.put(426, **calm)
    mine.put(426, x=-.1, y=6, look=.2)
    bakery.put(426, **calm)
    bakery.put(426, x=7.7, y=6)
    milo.put(426, **rest)
    milo.put(426, x=3.8, y=-3.0, yaw=0)
    mine.to(432, 438, rise=1)
    bakery.to(436, 442, rise=1)
    mine.to(441, 446, turn=30, look=.8)
    bakery.to(446, 451, turn=-30, look=-.8)
    bakery.to(455, 458, eyes=.2)
    bakery.to(460, 463, eyes=1)
    mine.to(462, 466, brow=1.3, eyes=1.15)
    mine.jump(468, 478, .6)
    milo.to(446, 450, turn=-58)
    milo.to(462, 466, turn=58)
    milo.to(482, 486, turn=0, eyes=1.35, brow=.9, mouth=1.1, mouthw=.8)
    bakery.to(482, 488, side=-4)
    mine.to(484, 490, side=4)

    # 8 | 504-576 | "The bakery. Who is way out of its league."
    milo.put(504, **rest)
    milo.put(504, x=5.75, y=.4, yaw=10, turn=30, nod=-8)
    bakery.put(504, **calm)
    bakery.put(504, x=7.7, y=6, rise=0, look=-.3, brow=.4, eyes=.85)
    for f in (512, 518):
        bakery.to(f, f + 2, "SINE", eyes=.1)
        bakery.to(f + 2, f + 4, "SINE", eyes=.85)
    bakery.to(524, 530, look=.6, looky=.4, side=3, brow=1)
    milo.to(524, 528, turn=-4, nod=0, armR=140, outR=-26, lean=10, mouth=.6, brow=-.2)      # behind his hand
    milo.shake(538, 548, "turn", 8)
    milo.to(554, 558, eyes=.6, mouth=.2, brow=-.4)

    # 9 | 576-654 | "They go on dates now, and nobody checks if I'm still inside."
    mine.put(576, **calm)
    mine.put(576, x=.9, y=6, turn=14, look=.7, eyes=.7, side=2)
    bakery.put(576, **calm)
    bakery.put(576, x=7.5, y=6, turn=-14, look=-.7, eyes=.7, side=-2)
    milo.put(576, **rest)
    milo.put(576, x=1.63, y=7.21, z=5.6, yaw=6)
    milo.to(598, 605, z=7.45)
    milo.to(604, 608, turn=55, eyes=1.2, mouth=.4)
    milo.to(616, 620, turn=0, eyes=.65, brow=-.3, armL=95, armR=95, outL=62, outR=62, mouth=1.0, mouthw=1.3)
    milo.shake(622, 640, "turn", 8)
    milo.to(640, 645, armL=30, armR=30, mouth=.2, nod=8)

    # 10 | 654-726 | "Now there's a shed. Apparently I'm the uncle."
    for b, x in ((mine, -.6), (bakery, 8.2)):
        b.put(654, **calm)
        b.put(654, x=x, y=6.5, rise=1, look=.5 if b is mine else -.5, looky=-.8, eyes=.6, brow=1)
    shed.put(654, x=4.6, y=5.0, rise=1, eyes=1.15, brow=1)
    shed.walk(655, 681, 4.35, -1.15, swing=50, bounce=.25, step=4)
    shed.to(682, 686, turn=-34, look=-.6, looky=.9)
    milo.put(654, **rest)
    milo.put(654, x=2.95, y=-1.0, yaw=10)
    milo.to(672, 676, turn=36, nod=16, eyes=1.25, mouth=.8)
    shed.jump(688, 695, .25)
    shed.jump(700, 707, .25)
    milo.to(696, 700, armL=42, outL=62)
    milo.to(704, 708, turn=0, nod=0, eyes=.7, brow=-.2, mouth=.2, mouthw=1.2)

    # 11 | 726-810 | "But last night, every house in town stood up at the same time."
    for n in ("mine", "bakery", "h3", "h4", "b1", "b2", "b3", "b4"):
        h[n].put(726, **calm)
        h[n].put(726, x=PLOTS[n][0], y=PLOTS[n][1], eyes=.07, look=0)
    shed.put(726, **AWAY)
    for i, n in enumerate(("mine", "h3", "bakery", "b2", "b3", "h4", "b1", "b4")):
        h[n].to(752, 755, eyes=1.1)
        h[n].to(766 + i % 3, 775 + i % 3, rise=1)
        h[n].to(790, 795, look=0, looky=-.2, eyes=.8)
    milo.put(726, **rest)
    milo.put(726, x=2.7, y=-6.6, yaw=0, mouth=.8, eyes=.12)                  # yawning
    milo.to(757, 760, eyes=1.2, mouth=.3)
    milo.to(776, 780, turn=70)
    milo.to(792, 796, turn=0, eyes=1.45, brow=1.2, mouth=1.6)

    # 12 | 810-876 | "No note, no goodbye. They just started walking."
    for n, x, y0, y1 in (("mine", -1.5, 6, -1.0), ("bakery", 7.2, 8, .6), ("h3", -8, 9, 2), ("b2", -4.8, 19, 11), ("b3", 9.6, 19, 11)):
        h[n].put(810, x=x, y=y0, rise=1, eyes=.8, look=0)
        h[n].walk(811, 875, x, y1, swing=34, bounce=.3, step=11, turn=False)
    milo.put(810, **rest)
    milo.put(810, x=2.7, y=-1.0, yaw=0, eyes=1.4, brow=1.1, mouth=1.7, z=0)
    milo.walk(811, 874, 2.9, -7.2, swing=55, step=5)
    milo.to(836, 840, turn=62)
    milo.to(850, 854, turn=0)

    # 13 | 876-960 | "So I checked the map, and they do this every single night."
    bx, by = BOARD
    for n in ("mine", "bakery", "h3", "b2", "b3"):
        h[n].put(876, **calm)
        h[n].put(876, x=PLOTS[n][0], y=PLOTS[n][1] + 1, rise=1, yaw=-90)
    mine.walk(877, 1031, -14, 6.5, swing=30, bounce=.25, step=13)
    bakery.walk(877, 1031, -5, 8, swing=30, bounce=.25, step=13)
    milo.put(876, **rest)
    milo.put(876, x=bx + 1.5, y=by - .42, yaw=-12, turn=-50, nod=-2, armR=95, outR=14, eyes=.8)
    milo.to(892, 896, turn=-6, mouth=.8, brow=.3)
    milo.to(908, 912, turn=-52, mouth=.4)
    milo.to(916, 919, armR=120)
    milo.to(924, 927, armR=88)
    milo.to(936, 940, turn=0, eyes=1.3, brow=1, mouth=1.0)

    # 14 | 960-1032 | "This town is four hundred miles from where it started."
    milo.put(960, **rest)
    milo.put(960, x=bx + 1.14, y=by - .62, yaw=-26, turn=-34, nod=-4, eyes=1.1, look=-.5)
    milo.to(1004, 1008, eyes=1.4, brow=1.1, mouth=1.1)
    milo.to(1014, 1018, turn=20, look=0)

    # 15 | 1032-1104 | "They were never leaving us. They were running from something."
    milo.put(1032, **rest)
    milo.put(1032, x=bx + 1.55, y=by - .8, yaw=0, turn=-45, nod=0, mouth=.4)
    milo.to(1040, 1044, turn=0, eyes=1.2, mouth=.6)
    milo.shake(1048, 1058, "turn", 7)
    milo.to(1066, 1070, eyes=.8, brow=-.3, mouth=.3)
    milo.to(1080, 1083, eyes=1.5, brow=1.3, mouth=.5, mouthw=.7)
    milo.jump(1080, 1086, .12)
    milo.to(1089, 1101, "SINE", turn=66)

    # 16 | 1104-1164 | "And it just caught up." Two lights behind the trees.
    for n, x, y, t in (("mine", -5.2, 4.5, 14), ("bakery", 11.0, 4.5, -14), ("h3", -13, 10, 10), ("b2", -7, 19, 8), ("b3", 13.5, 19, -8)):
        h[n].put(1104, **calm)
        h[n].put(1104, x=x, y=y, rise=.35, yaw=0, eyes=1.25, look=t / 20, brow=1)
        h[n].tremble(1106, 1160)
    milo.put(1104, **rest)
    milo.put(1104, x=1.6, y=-3.4, yaw=176)
    mom.put(1104, x=3, y=66, z=-34, rise=1, eyes=.05, brow=0)
    mom.to(1110, 1128, "SINE", z=-5)
    mom.to(1128, 1132, eyes=.7)
    mom.to(1142, 1147, eyes=1, angry=16)
    milo.to(1132, 1136, armL=40, armR=40, outL=40, outR=40)

    # 17 | 1164-1230 | "It's their mom."
    mom.put(1164, x=3, y=66, z=-6, eyes=.9, angry=16)
    mom.walk(1165, 1201, 3, 45, swing=26, bounce=3.0, step=12, turn=False)
    mom.to(1204, 1209, z=0, lean=5, looky=-.8)
    mom.to(1208, 1213, sq=.95)
    mom.to(1213, 1220, sq=1)
    milo.put(1164, x=1.6, y=-3.6, yaw=0, eyes=1.45, brow=1.2, mouth=1.8, armL=0, armR=0, outL=8, outR=8)
    milo.jump(1184, 1190, .2)
    milo.jump(1201, 1207, .25)
    milo.to(1209, 1213, turn=66, mouth=.6, nod=-10)

    # 18 | 1230-1314 | "They haven't called her in a hundred years."
    for n, x in (("mine", -.7), ("bakery", 7.7)):
        h[n].put(1230, **calm)
        h[n].put(1230, x=x, y=4.5, rise=0, sq=.9, eyes=1, look=0, looky=-.6, brow=1, angry=-14)
    shed.put(1230, **calm)
    shed.put(1230, x=3.55, y=.2, rise=.2, eyes=1.1, looky=0, angry=-14)
    milo.put(1230, **rest)
    milo.put(1230, x=2.1, y=-2.6, yaw=0, eyes=1.1)
    mom.put(1230, x=3.4, y=40, z=0, lean=8, looky=-1, angry=18, eyes=.8)
    for f in (1236, 1244, 1252, 1260, 1268):                                # foot tapping
        mom.to(f, f + 3, "SINE", legL=14)
        mom.to(f + 3, f + 6, "SINE", legL=0)
    mine.to(1240, 1244, look=-.9)
    bakery.to(1243, 1247, look=.9)
    shed.to(1262, 1266, look=.9)
    milo.to(1254, 1258, turn=-52)
    milo.to(1270, 1274, turn=52)
    milo.to(1288, 1292, turn=0, eyes=.65, brow=-.4, mouth=.2)
    mine.to(1284, 1288, look=.5, looky=.2)
    mine.to(1296, 1299, look=-.9, looky=-.6)

    # 19 | 1314-1374 | "So she brought soup."
    for n, x in (("mine", -3.6), ("bakery", 10.8)):
        h[n].put(1314, x=x, y=7, sq=1, look=.6 if n == "mine" else -.6, looky=0, eyes=1.2, angry=0)
    for n in ("h3", "b1", "b2", "b3"):
        h[n].put(1314, **AWAY)
    shed.put(1314, x=5.6, y=-.2, look=-.5, rise=0, angry=0, brow=1)
    mom.put(1314, x=3.5, y=44, z=-6, lean=8, angry=0, brow=.6, eyes=.9, looky=-.8, legL=0)
    milo.put(1314, **rest)
    milo.put(1314, x=1.35, y=-2.4, yaw=8, turn=30, nod=-16, eyes=1.3, mouth=.8)
    milo.jump(1337, 1345, .35)
    shed.jump(1337, 1345, .3)
    mine.jump(1338, 1346, .25)
    milo.to(1350, 1354, nod=0, turn=48, mouth=.4)
    milo.to(1360, 1364, turn=0, mouth=1.0, mouthw=1.4, brow=.8)
    mom.to(1350, 1355, eyes=.45, brow=1.2)

    # 20 | 1374-1440 | "And she says I look skinny."
    for n in ("mine", "bakery"):
        h[n].put(1374, **AWAY)
    shed.put(1374, x=3.85, y=-2.3, rise=0, look=-.6, looky=.6, eyes=1)
    mom.put(1374, x=3.4, y=40, z=-8.5, lean=6, eyes=.95, brow=.6, looky=-.7, look=-.1)
    milo.put(1374, **rest)
    milo.put(1374, x=2.45, y=-3.2, yaw=4, armL=66, armR=66, outL=-20, outR=-20, nod=14, eyes=.9)
    milo.to(1384, 1388, nod=0, eyes=1.1, mouth=.5)
    mom.shake(1390, 1410, "turn", 2.2)                                      # disapproving head shake
    milo.to(1398, 1402, nod=22)                                             # looks at himself
    milo.to(1410, 1414, nod=0, turn=0, eyes=.6, brow=-.3, mouth=.2)
    mom.to(1414, 1418, eyes=.4, brow=1.3)
    milo.to(1421, 1424, eyes=1.35, brow=1, sq=.94)
    milo.to(1425, 1430, sq=1)

    # townsfolk
    shirts, hairs = ("c2574f", "4f86c2", "7fae52", "a96bb5"), ("2b2320", "a5672f", "c9a45a", "7c2f26")
    crowd = []
    for i, (p, stops) in enumerate((((3.4, 9), ((4, 120, 2.0, 15), (500, 575, 9.4, 3))),
                                    ((-10.5, 3.6), ((60, 215, -17, 3.0), (300, 356, -19, 9))),
                                    ((9.5, 1.6), ((0, 60, 5, 1.2), (430, 503, -3, 1.8), (640, 720, 6.8, 1.6))),
                                    ((-4, 13), ((90, 210, -6, 5.2), (300, 420, -13, 12)))) ):
        look = dict(MILO, top=shirts[i], trim=shirts[i], hair=hairs[i], brow=hairs[i], hood=0, pocket=0, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        e = Actor(f"Minecraft_Rig_Town{i}", look, p, 0, .96 + .03 * (i % 3))
        for f0, f1, x, y in stops:
            e.walk(f0, f1, x, y, step=8)
        e.put(726, x=(-1.5, -4.5, 6.6, 9)[i], y=(-1.5, 0, -1, .5)[i], yaw=0, eyes=.6)      # out in the street at night
        e.to(777, 781, yaw=180)
        e.put(810, **AWAY)
        crowd.append(e)
    gus.put(726, **rest)
    gus.put(726, x=-1.0, y=-4.5, yaw=20)
    gus.to(778, 782, yaw=170)
    gus.put(810, **AWAY)
    for a in (milo, gus, *h.values(), *crowd):
        a.bake()
    return {**h, "milo": milo, "gus": gus}


# ------------------------------------------------------------------------------------------ props and particles
def hold(ob, actor, bone, loc, rot, f0, f1):
    """Put a prop in a character's hand between two frames (bone space: x side, y up, z front)."""
    con = ob.constraints.new("COPY_TRANSFORMS")
    con.target, con.subtarget, con.mix_mode = actor.rig, bone, "BEFORE_FULL"
    ob.location, ob.rotation_euler = loc, rot
    show(ob, f0, f1)


def show(ob, f0, f1):
    ob.hide_render = f0 > 0
    keys(ob, "hide_render", 0, [(0, int(f0 > 0), "CONSTANT"), (f0, 0, "CONSTANT"), (f1, 1, "CONSTANT")])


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
        keys(ob, "location", 2, [(0, -9, "CONSTANT"), (f, pos[2], "QUART"), (f + t // 2, pos[2] + top, "QUAD"), (f + t, -.2, "CONSTANT")])
        keys(ob, "rotation_euler", 0, [(0, 0, "LINEAR"), (f, 0, "LINEAR"), (f + t, r.uniform(-9, 9), "CONSTANT")])


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, gus = cast["milo"], cast["gus"]
    bag = lambda n: build_boxes(n, [((0, 0, -.24), (.34, .30, .38), "black", .07, None), ((0, 0, -.02), (.12, .12, .1), "red", .01, None)])
    hold(bag("Trash_bag"), milo, "Arm.L", (0, -.62, 0), (math.radians(-90), 0, 0), 0, 113)
    drop = bag("Trash_bag_dropped")
    drop.location = (-.12, -1.75, .5)
    keys(drop, "location", 2, [(0, 1.0, C), (113, 1.0, "QUAD"), (118, .52, C)])
    show(drop, 113, 138)
    # firewood
    log = build_boxes("Firewood", [((0, 0, 0), (.24, .24, .75), "log", .02, None), ((0, 0, 0), (.18, .18, .77), "oak", .01, None)])
    keyvec(log, "location", [(0, (1.45, .75, 1.75), C), (228, (1.45, .75, 1.75), "SINE"), (234, (1.75, .45, 1.95), L),
                             (240, (.8, 2.3, 2.4), L), (245, (0, 3.9, 1.0), C)])
    keys(log, "rotation_euler", 0, [(0, 1.2, C), (234, 1.2, L), (245, 9, C)])
    show(log, 216, 246)
    r = random.Random(4)
    for i in range(10):                                                     # crumbs
        c = build_boxes("Crumb", [((0, 0, 0), (.07, .07, .07), "log", .008, None)])
        f = 249 + (i % 3) * 6
        x = r.uniform(-.4, .4)
        keyvec(c, "location", [(0, (0, 5, -3), C), (f, (x, 3.3, 1.0), L), (f + 4, (x * 2, 2.7, 1.2), L), (f + 9, (x * 3, 2.3, .04), C), (290, (0, 5, -3), C)])
    # birthday
    hat = build_boxes("Party_hat", [((0, 0, k * .1), (.36 - k * .085, .36 - k * .085, .1), ("red", "gold")[k % 2], .01, None) for k in range(4)]
                      + [((0, 0, .43), (.1, .1, .1), "white", .02, None)])
    hold(hat, gus, "Head", (0, .50, 0), (math.radians(-90), 0, .12), 288, 426)
    cake = [((0, 0, .3), (.7, .7, .6), "spruce", .02, None), ((0, 0, .74), (.5, .5, .26), "cream", .02, None),
            ((0, 0, .89), (.54, .54, .08), "leaves_pink", .015, None)]
    for x, y in ((-.14, -.1), (.14, -.1), (0, .13)):
        cake += [((x, y, 1.0), (.04, .04, .16), "wax", .004, None), ((x, y, 1.11), (.05, .05, .07), "flame", .006, "fit")]
    c = build_boxes("Birthday_cake", cake)
    c.location = (-13.72, 3.5, 0)
    show(c, 288, 360)
    gx, gy = PLOTS["gus"]
    d = build_boxes("Kept_door", [((0, 0, 1.0), (1.0, .12, 2.0), "oak", .02, None), ((.34, -.1, .95), (.1, .1, .1), "gold", .01, None)])
    d.location = (gx, gy - 2.4, 0)
    keys(d, "rotation_euler", 0, [(0, 0, C)] + [k for f in (366, 372, 378, 408, 414) for k in ((f, .035, L), (f + 3, 0, C))])
    show(d, 288, 726)
    # hearts
    shape = ("0110110", "1111111", "1111111", "0111110", "0011100", "0001000")
    px = [((j * .1 - .3, 0, .25 - i * .1), (.1, .1, .1), "heart", .008, None) for i, row in enumerate(shape) for j, b in enumerate(row) if b == "1"]
    for i in range(11):
        o = build_boxes("Heart", px)
        date = i >= 6
        f = (456 + i * 7) if not date else 578 + (i - 6) * 13
        x, y, z = (r.uniform(2.4, 5.2), 3.2, 4.6) if not date else (r.uniform(3.4, 5.0), 3.2, 5.2)
        o.scale = (r.uniform(.8, 1.5),) * 3
        keys(o, "location", 0, [(0, x, L), (f, x, "SINE"), (f + 14, x + .3, "SINE"), (f + 28, x - .3, "SINE"), (f + 42, x + .2, C)])
        keys(o, "location", 1, [(0, y, C)])
        keys(o, "location", 2, [(0, z, C), (f, z, L), (f + 42, z + 3.4, C)])
        show(o, f, min(f + 42, 504 if not date else 654))
    # the route on the map: dashes appear one after the other
    bx, by = BOARD
    for i in range(15):
        u = i / 14
        x, z = .66 - 1.30 * u, .38 - .72 * u + .13 * math.sin(u * 9)
        o = build_boxes("Route", [((bx + x, by - .092, 1.62 + z), (.06, .012, .035), "red", .002, None)])
        show(o, 884 + i * 2 if i < 6 else 966 + (i - 6) * 4, END + 5)
    # dust, thuds
    for f, p in ((22, (0, 4.5, .1)), (38, (3, 2.4, .1)), (45, (6, 2.4, .1)), (52, (9, 2.4, .1))):
        dust(f, p, 9, 1.8)
    for i, n in enumerate(("mine", "h3", "bakery", "b2", "b3", "h4")):
        dust(768 + i % 3, (PLOTS[n][0], PLOTS[n][1] - 2.6, .1), 8, 2.6, .3, seed=i)
    for f in (821, 832, 843, 854, 865):
        dust(f, (-1.5, 4.5 - (f - 821) * .12, .1), 6, 1.8, .24)
        dust(f + 3, (7.2, 4.5 - (f - 821) * .12, .1), 5, 1.8, .24)
    dust(1080, (bx + 1.4, by - .8, .05), 14, 1.6, .10)
    for f in (1189, 1201):
        dust(f, (2, 30, 1), 22, 11, 1.3, "leaves_cool")
        dust(f, (1.6, -3.0, .05), 12, 2.2, .13)
    # soup, delivered by a very large oven mitt
    pot = [((0, 0, .95), (3.0, 3.0, 1.9), "roof_blue", .12, None), ((0, 0, 1.88), (3.3, 3.3, .2), "metal", .05, None),
           ((0, 0, 1.93), (2.7, 2.7, .16), "soup", .03, None)]
    pot += [((s * 1.75, 0, 1.4), (.6, 1.0, .3), "metal", .05, None) for s in (-1, 1)]
    pot += [((x, y, 2.05), (.42, .42, .2), m, .04, None) for x, y, m in ((-.7, -.8, "carrot"), (.5, -.9, "leaves"), (.1, .2, "carrot"), (.8, .5, "leaves"), (-.8, .6, "carrot"))]
    p = build_boxes("Soup_pot", pot)
    arm = build_boxes("Oven_mitt", [((2.4, .4, 1.9), (1.3, 1.6, 2.2), "leaves_pink", .2, None), ((1.9, -.6, 1.7), (.6, .7, 1.0), "leaves_pink", .15, None),
                                    ((2.4, .4, 3.1), (1.6, 1.9, .5), "white", .1, None), ((2.4, .4, 14), (1.0, 1.0, 22), "rose", .1, None)])
    p.location, arm.location = (3.9, 1.6, 12), (3.9, 1.6, 12)
    keys(p, "location", 2, [(0, 12, C), (1318, 12, "QUAD"), (1337, 0, C)])
    keys(arm, "location", 2, [(0, 12, C), (1318, 12, "QUAD"), (1337, 0, C), (1346, 0, "QUAD"), (1366, 14, C)])
    for o in (p, arm):
        show(o, 1314, 1440)
    dust(1337, (3.9, .4, .05), 18, 3.0, .2)
    for _ in range(9):                                                      # steam over the pot
        w = r.uniform(.16, .34)
        o = build_boxes("Steam", [((0, 0, 0), (w, w, w), "steam", w * .1, None)])
        ph, pts = r.randint(0, 24), [(0, -5, C)]
        for f in range(1337 + ph, 1374, 24):
            pts += [(f, 2.2, L), (min(f + 24, 1374) - 1, 4.8, C)]
        keys(o, "location", 2, pts + [(1374, -5, C)])
        keyvec_xy(o, r.uniform(3.0, 4.8), r.uniform(.8, 2.0))
    for k in range(3):
        z = 1.06 + k * .125
        o = build_boxes(f"Bowl_{k}", [((0, 0, 0), (.38, .38, .12), ("roof_blue", "cream", "roof_red")[k], .02, None),
                                      ((0, 0, .055), (.30, .30, .03), "soup", .005, None)])
        o.location = (2.47, -3.86, z)
        if k:                                                               # "eat."
            f = 1412 + k * 8
            keys(o, "location", 2, [(0, 3.2, C), (f, 3.2, "QUAD"), (f + 5, z, C)])
        show(o, 1374 if not k else 1412 + k * 8, 1440)
    # sweat on the guilty houses
    for i, (x, f) in enumerate(((-2.6, 1246), (9.6, 1252), (-2.4, 1272), (9.4, 1280))):
        o = build_boxes("Sweat", [((0, 0, 0), (.22, .22, .36), "sweat", .03, None)])
        keyvec(o, "location", [(0, (0, 0, -5), C), (f, (x, 1.75, 3.6), "QUAD"), (f + 16, (x, 1.75, .2), C), (f + 17, (0, 0, -5), C)])


def keyvec_xy(o, x, y):
    for a, v in ((0, x), (1, y)):
        m = keys(o, "location", a, [(0, v, "CONSTANT")]).modifiers.new("NOISE")
        m.scale, m.strength, m.phase = 20, .12, x * 50 + y


def build_moon():
    o = build_boxes("Moon", [((0, 0, 0), (17, 17, 17), "moon", .4, "fit")])
    o.location, o.rotation_euler = (-34, 125, 66), (0, 0, .25)


def build_particles():
    r = random.Random(11)
    zones = [((-4, 9, -5, 12, .4, 6), 85), ((-18, -10, -1, 8, .3, 4), 34), ((-8, -2, -10, -4, .3, 3.5), 30), ((-3, 8, 5, 24, 3, 11), 30)]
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
    dict(f=0, cam=((.2, -7.6, 1.2), (-.1, -6.2, 1.4)), at=((-.1, 0, 2.5), (-.35, 0, 2.05)), lens=27, fs=4, focus="milo", who=("milo",)),
    dict(f=66, cam=((-.6, -4.8, 1.7), (-.55, -4.3, 1.68)), at=((-.2, -1.3, 1.6), (-.25, -1.3, 1.58)), lens=34, fs=2.8, focus="milo", who=("milo",)),
    dict(f=138, cam=((-12.7, -4.2, 1.5), (-12.9, -2.4, 1.6)), at=((-13.5, 4, 2.6), (-13.3, 4, 2.1)), lens=28, fs=4, focus="gus", who=("gus",)),
    dict(f=216, cam=((-1.3, -4.6, 1.5), (-1.0, -3.9, 1.5)), at=((.7, 2, 2.2), (.95, 2, 2.0)), lens=27, fs=4, focus="milo", who=("milo@268",)),
    dict(f=288, cam=((-14.0, -1.0, 1.75), (-14.2, .9, 1.65)), at=((-14.2, 3.9, 1.6), (-14.3, 3.9, 1.56)), lens=33, fs=2.4, focus="gus", who=("gus",)),
    dict(f=360, cam=((-12.1, .9, 1.6), (-12.5, 1.5, 1.6)), at=((-14.65, 5.2, 1.4), (-14.75, 5.2, 1.45)), lens=34, fs=2.8, focus="gus", who=("gus",)),
    dict(f=426, cam=((3.8, -12.4, 1.9), (3.8, -11.2, 2.0)), at=((3.8, 3, 3.3), (3.8, 3, 3.1)), lens=23, fs=5.6, focus="milo", who=("milo",)),
    dict(f=504, cam=((6.6, -4.4, 1.8), (6.2, -2.9, 1.7)), at=((6.5, .4, 2.2), (6.1, .4, 1.75)), lens=30, fs=3.2, focus="milo", who=("milo",)),
    dict(f=576, cam=((4.0, -8.6, 6.6), (1.9, 2.7, 8.9)), at=((4.0, 6, 5.0), (1.75, 7.2, 8.55)), lens=28, fs=5.6, focus="milo", who=("milo@616",)),
    dict(f=654, cam=((3.7, -6.2, 1.2), (3.6, -5.5, 1.25)), at=((3.6, -1, 1.6), (3.55, -1, 1.5)), lens=30, fs=3.2, focus="milo", who=("milo",)),
    dict(f=726, cam=((2.2, -19, 5.6), (2.2, -17.4, 6.6)), at=((2.0, 6, 4.0), (2.0, 6, 4.2)), lens=26, fs=8, focus="mine", who=(), shake=((768, 780, .25),)),
    dict(f=810, cam=((3.0, -11.6, .7), (3.0, -11.0, .75)), at=((2.8, -2, 2.6), (2.8, -2, 2.4)), lens=25, fs=4, focus="milo", who=("milo",), shake=((812, 876, .12),)),
    dict(f=876, cam=((-5.0, -12.6, 1.7), (-5.1, -12.0, 1.7)), at=((-5.3, -7.2, 1.62), (-5.3, -7.2, 1.62)), lens=34, fs=4, focus="milo", who=("milo",)),
    dict(f=960, cam=((-5.75, -11.0, 1.66), (-5.75, -10.4, 1.68)), at=((-5.45, -7, 1.62), (-5.33, -7, 1.62)), lens=26, fs=5.6, focus="milo", who=("milo",)),
    dict(f=1032, cam=((-4.3, -10.7, 1.66), (-4.4, -10.0, 1.66)), at=((-4.4, -7.8, 1.6), (-4.42, -7.8, 1.6)), lens=36, fs=2.2, focus="milo", who=("milo",),
         shake=((1080, 1096, .20),)),
    dict(f=1104, cam=((2.0, -9.6, 1.4), (2.0, -9.0, 1.4)), at=((2.6, 20, 6.8), (2.6, 20, 8.6)), lens=28, fs=8, focus="milo", who=()),
    dict(f=1164, cam=((2.0, -10.2, 1.0), (2.0, -9.6, 1.0)), at=((2.6, 20, 9.0), (2.6, 20, 9.6)), lens=26, fs=11, focus="mom", who=("milo",),
         shake=((1189, 1197, .8), (1201, 1213, 1.4))),
    dict(f=1230, cam=((3.4, -10.6, 1.5), (3.4, -9.8, 1.6)), at=((3.4, 3, 3.9), (3.4, 3, 3.7)), lens=24, fs=8, focus="milo", who=("milo",)),
    dict(f=1314, cam=((2.7, -8.9, 1.5), (2.6, -8.1, 1.5)), at=((2.8, 0, 2.9), (2.7, 0, 2.6)), lens=26, fs=5.6, focus="milo", who=("milo",), shake=((1337, 1346, .5),)),
    dict(f=1374, cam=((2.6, -7.2, 1.6), (2.55, -6.5, 1.62)), at=((2.62, -3.2, 1.75), (2.62, -3.2, 1.72)), lens=33, fs=5.6, focus="milo", who=("milo",)),
]


def build_cameras(cast):
    sc = bpy.context.scene
    d = bpy.data.lights.new("Face_fill", "AREA")
    d.size, d.color = 1.2, (1, .86, .72)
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
        cd.sensor_fit, cd.sensor_height, cd.lens, cd.clip_end = "VERTICAL", 36, s["lens"], 600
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
            if who.up == 1:
                cd.dof.focus_subtarget = "Head"
        else:
            cd.dof.focus_distance = (Vector(s["focus"]) - Vector(s["cam"][0])).length
        sc.timeline_markers.new(f"Shot {i + 1}", frame=f0).camera = cam
        if i == 0:
            sc.camera = cam
        a, b = Vector(s["cam"][1]), Vector(s["at"][1])              # soft light on the faces, just off camera
        near = a + (b - a) * min(.45, 2.2 / (b - a).length)
        p, e = near + Vector((-1.3, 0, 1.0)), min(60, 3.2 * (b - near).length ** 2)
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
                if hit and (loc - mid).length > .5 and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Steam", "Heart")):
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
    sc.view_settings.exposure = .8
    # glow on bright things
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl, gl, co = (nt.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
    gl.glare_type, gl.quality, gl.threshold, gl.size, gl.mix = "FOG_GLOW", "HIGH", 1.4, 7, -.35
    nt.links.new(rl.outputs["Image"], gl.inputs[0])
    nt.links.new(gl.outputs[0], co.inputs[0])
    mp4_settings(sc, out / "in_this_town_moving_houses.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_moving_houses.mp4"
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
    MATS = {k: make_material(k, img[ALIAS.get(k, k)]) for k in [*tex, *ALIAS]}
    build_sky()
    build_town()
    cast = cast_and_animate()
    build_action_props(cast)
    build_moon()
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_moving_houses.blend"))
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
