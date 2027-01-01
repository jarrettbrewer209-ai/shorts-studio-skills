"""In This Town: "Every time you lie, your head gets bigger" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_big_heads.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 56 1040             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.60  In this town, every time you lie, your head gets bigger.
    02.85-05.60  My friend Jax texted me, "five minutes away." He was in the bath.
    05.90-08.30  Now he can't fit through his own front door.
    08.60-11.30  So everybody got painfully honest. The baker calls his own bread mid.
    11.60-14.10  I showed Grandma my new haircut. She said, "Who did this to you?"
    14.35-17.10  But some people never learn. This guy said he read the terms and conditions.
    17.35-19.80  He's a tourist attraction now. Four stars.
    20.10-22.80  Then we held an election. Which, looking back, was insane.
    23.10-26.00  They both said, "no new taxes." The debate lasted nine seconds.
    26.35-29.00  We lost the bakery. Which is fine. The bread was mid.
    29.35-32.00  Then I noticed something about the hill we live on.
    32.35-35.70  It's warm. It breathes. And at night, it snores.
    36.10-38.60  So I started digging. Dirt. Dirt. More dirt.
    39.10-40.00  Forehead.
    41.00-44.00  This was never a hill. That's our first mayor.
    44.30-47.20  He said he'd only serve one term. That was two hundred years ago.
    47.50-49.60  And last night, he woke up.
    49.90-52.60  He asked us, "Is there something on my head?"
    52.90-55.20  Everybody looked at each other.
    55.60-57.70  And the whole town said... "Nope."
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
    p = argparse.ArgumentParser(prog="in_this_town_big_heads.py", description="Build and render the short.")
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
    for name, a, b, n in (("bigskin", "dba57e", "d49d76", 24), ("bignose", "cf946c", "c88c64", 8), ("bigshade", "b9805c", "b27956", 8),
                          ("bigblush", "dd8f76", "d98a71", 6), ("biglid", "d09a74", "ca946e", 10), ("bighair", "aeb2bd", "9ca0ac", 6),
                          ("bigleaf", "4f8f3a", "5a9c40", 4), ("bigsuit", "2b3a63", "27355b", 16), ("bigwhite", "eceae2", "e4e1d8", 6),
                          ("bigeye", "f4f1e6", "ece8da", 8), ("bigiris", "3f7f86", "367078", 6), ("bigmouth", "4a1c22", "3f171c", 6),
                          ("skinpores", "dba57e", "cf946c", 24)):
        t[name] = speckle(name, [a, a, b], n)                               # low contrast: these are huge
    for name, c in (("gold", "ffc62e"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
                    ("wax", "efe6cf"), ("red", "d8433b"), ("cloud", "8fa3cf"), ("star", "dfe8ff"), ("firefly", "ffd36b"), ("bread", "c98a45"), ("carrot", "ff7a22"), ("steam", "e8eef8"), ("petal", "f4d35e"), ("water", "6fc3e8"), ("bubble", "bfe6ff"), ("heartpink", "ff5fa2"), ("blade", "5a9c40")):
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
           "gold": (.25, .3, .7), "metal": (0, .4, .5), "flame": (28, .5, 0), "cloud": (.10, 1, 0),
           "eyeglow": (1.25, .5, 0), "water": (.25, .15, 0), "bubble": (.35, .15, 0), "bigeye": (.35, .5, 0), "bigiris": (.15, .4, 0), "steam": (.25, 1, 0)}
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
PLOTS = {"mine": (0, 6), "bakery": (7.5, 9.5), "h1": (-14.5, 8), "jax": (-7.4, 9.5), "h4": (15, 9.5), "b1": (-12, 19),
         "b2": (-4.6, 19), "b3": (10, 19), "b4": (17.5, 19)}
HOLE = (6.5, -7.5)                                          # middle of the 3x3 hole Milo digs
EDGE = (-44, 44, -34, 83)                                   # first and last block of the ground: x, x, y, y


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
    x0, x1, y0, y1 = EDGE
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            far = max(0, max(abs(x) - 27, y - 36))
            wave = 1.6 * math.sin(x * .23 + 1) * math.cos(y * .19) + 1.2 * math.sin((x + y) * .13)
            height[x, y] = max(0, min(8, int(far * .40 + (wave if far else 0))))
    plot = lambda x, y: any(abs(x + .5 - px) <= 3 and abs(y + .5 - py) <= 3 for px, py in PLOTS.values())
    hole = lambda x, y: abs(x + .5 - HOLE[0]) < 2 and abs(y + .5 - HOLE[1]) < 2
    road = lambda x, y: (-24 < x < 24 and -2 <= y <= 1) or (abs(x - 3) <= 1 and -20 < y < 30) or \
        any(abs(x + .5 - px) < 1 and 1 < y < py for px, py in PLOTS.values() if py < 12)
    for (x, y), h in height.items():
        low = min(height.get((x + dx, y + dy), -1) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        for z in range(min(low, h), h + 1):
            t.v[x, y, z - 1] = "grass" if z == h else "dirt"
        if hole(x, y):
            del t.v[x, y, -1]
        elif abs(x + .5 - HOLE[0]) < 3 and abs(y + .5 - HOLE[1]) < 3:
            t.v[x, y, -2] = "dirt"
        elif road(x, y) and not plot(x, y):
            t.v[x, y, -1] = "path"
    for x, y, k in ((-10, 22, "leaves_pink"), (18, 13, "leaves"), (-19, 11, "leaves"),
                    (20, 2, "leaves_pink"), (-21, 3, "leaves"), (8, 23, "leaves"), (-13, -9, "leaves_pink"), (13, -10, "leaves")):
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
    for x, y, e, a in ((-3.6, 2.6, 60, 1), (4.3, 4.6, 60, 0), (11.2, 5.2, 60, -1), (-10.8, 2.6, 60, 1), (-1.2, 12.5, 45, 1),
                       (6.6, 13, 45, -1), (-18.5, 2.6, 45, 1), (18.4, 2.6, 45, -1), (-9.4, -5.6, 40, 1), (11.4, -5, 40, -1),
                       (-7.4, 21, 40, 1), (7.4, 21, 40, -1)):
        t.lamp_post(x, y, e, a)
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
                or hole(cx, cy) or (x + 4) ** 2 + (y + 5) ** 2 < 9:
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
    cr.elements[0].position, cr.elements[0].color = 0, (.055, .105, .27, 1)
    cr.elements[1].position, cr.elements[1].color = .75, (.010, .020, .085, 1)
    cr.elements.new(.12).color = (.075, .15, .37, 1)
    cr.elements.new(.35).color = (.028, .062, .21, 1)
    nt.nodes["Background"].inputs[1].default_value = .95
    r = random.Random(3)
    stars = []
    for _ in range(700):
        az, el = r.uniform(0, 2 * math.pi), math.radians(r.uniform(4, 80))
        s = r.choice((.45, .45, .7, 1.0))
        stars.append(((760 * math.cos(el) * math.sin(az), 30 + 760 * math.cos(el) * math.cos(az), 760 * math.sin(el)),
                      (s * 4, s * 4, s * 4), "star", .01, None))
    build_boxes("Stars", stars)
    clouds = []
    for _ in range(20):
        cx, cy, cz = r.uniform(-90, 90), r.uniform(-90, 140), r.uniform(38, 52)
        if (-55 < cx < 30 and cy > 20) or cy < 0:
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
         "Glasses": ("Head", (0, -4, 28))}
D = math.radians
# channel -> list of (bone, path, index, function)
CH = {"x": [("Root", "location", 0, float)], "z": [("Root", "location", 1, float)],
      "y": [("Root", "location", 2, lambda v: -v)], "yaw": [("Root", "rotation_euler", 1, D)],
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
    if look.get("light", 1):
        point_light(name + "_light", (0, -3.3, 2.6), 45, (1, .62, .28), .2).parent = root
    return root, door


HOMES = {"mine": dict(wall="oak", roof="roof_blue", door="rose"), "bakery": dict(wall="cream", roof="roof_red", door="teal", bakery=1),
         "h1": dict(wall="teal", roof="roof_green", door="oak"), "jax": dict(wall="rose", roof="roof_blue", door="teal"),
         "h4": dict(wall="oak", roof="roof_red"), "b1": dict(wall="cream", roof="roof_green", light=0),
         "b2": dict(wall="teal", roof="roof_red", light=0), "b3": dict(wall="spruce", roof="roof_blue", light=0),
         "b4": dict(wall="rose", roof="roof_green", light=0)}


# ------------------------------------------------------------------------------- the first mayor (1 of his pixels = 11 m)
FRONT = -35.4                                               # his face is this plane
FACE = {"eye": 19.0, "eyez": -46.0}


def build_mayor():
    cx, cy, w = .5, 25.0, 91.0
    part = lambda n, boxes, loc=(0, 0, 0): (lambda o: (setattr(o, "location", loc), o)[1])(build_boxes("Mayor_" + n, boxes))
    b = [((cx, cy, -2 - 45), (w, cy * 2 - FRONT * 2 - 50 + 50, 90), "bigskin", .6, "fit")]
    y = FRONT
    for s in (-1, 1):                                       # tired eyes and cheeks
        b += [((cx + s * 19, y - .3, -57.5), (21, 1.2, 3), "bigshade", .3, "fit"), ((cx + s * 34, y - .2, -66), (13, 1, 7), "bigblush", .3, "fit")]
    for z, bw in ((-15, 46), (-21, 34)):
        b.append(((cx, y - .1, z), (bw, .8, 1.6), "bigshade", .2, "fit"))                                # worry lines
    b.append(((cx, y - 5, -60), (15, 11, 13), "bignose", .8, "fit"))
    for s in (-1, 1):
        for k, (mw, mh, mz) in enumerate(((12, 9, -71), (11, 8, -73), (7, 7, -77))):                     # moustache
            b.append(((cx + s * (6 + k * 10.5), y - 3 + k * .5, mz), (mw, 6, mh), "bighair", .6, "fit"))
    r = random.Random(5)
    for i in range(23):                                     # the grass was hair all along
        x = -43 + i * 3.95
        n = r.choice((3, 5, 6, 8, 11)) + (6 if abs(x) > 36 else 0)
        b.append(((x, y - .4, -1 - n / 2), (3.9, 2.4, n), "bigleaf", .15, "fit"))
        for s in (-1, 1):
            n2 = r.choice((8, 14, 20, 26))
            b.append(((cx + s * 46, -32 + i * 5.1, -1 - n2 / 2), (2.4, 5, n2), "bigleaf", .15, "fit"))
    for s in (-1, 1):                                       # ears, suit, collar
        b += [((cx + s * 48, 24, -52), (6, 16, 24), "bignose", .8, "fit"), ((cx + s * 68, cy, -160), (44, 46, 132), "bigsuit", 1, "fit"),
              ((cx + s * 13, 0, -102), (24, 8, 18), "bigwhite", .8, "fit")]
    b += [((cx, cy, -160), (91, 46, 134), "bigsuit", 1, "fit"), ((cx, .5, -112), (11, 6, 12), "red", .5, None),
          ((cx, .8, -150), (16, 4, 66), "red", .5, None), ((cx + 30, .5, -112), (12, 5, 12), "gold", .6, None)]
    part("head", b)
    o = {}
    for s, n in ((1, "L"), (-1, "R")):
        x = cx + s * FACE["eye"]
        part("eye" + n, [((0, 0, 0), (20, 1.4, 15), "bigeye", .3, "fit")], (x, y - .4, FACE["eyez"]))
        o["pup" + n] = part("pupil" + n, [((0, 0, 0), (8.6, 1, 10.5), "bigiris", .3, "fit"), ((0, -.5, 0), (4.6, .6, 6), "black", .2, None),
                                         ((2.1, -.9, 2.9), (2, .5, 2), "eyeglow", .1, None)], (x, y - 1.3, FACE["eyez"]))
        o["lid" + n] = part("lid" + n, [((0, 0, -8.2), (21.5, 3.4, 16.4), "biglid", .3, "fit"), ((0, -.6, -16), (22, 3.4, 1.4), "bigshade", .3, "fit")],
                            (x, y - 1.2, FACE["eyez"] + 8.4))
        o["brow" + n] = part("brow" + n, [((0, 0, 0), (24, 5, 5.5), "bighair", .5, "fit")], (x, y - 2, -33))
    o["mouth"] = part("mouth", [((0, 0, 0), (20, 1.6, 9), "bigmouth", .4, "fit"), ((0, -.4, 3.4), (15, 1.4, 2.4), "bigwhite", .2, "fit")],
                      (cx, y - .4, -82))
    o["bubble"] = part("snore", [((0, 0, 0), (13, 13, 13), "bubble", 2, None)], (cx + 9, y - 13, -66))
    C, SN = "CONSTANT", "SINE"
    pz = FACE["eyez"]

    def ch(names, path, idx, pts):
        for n in names:
            keys(o[n], path, idx, pts(n) if callable(pts) else pts)

    lids, pups, brows = ("lidL", "lidR"), ("pupL", "pupR"), ("browL", "browR")
    ch(lids, "scale", 2, [(0, 1, C), (1144, 1, SN), (1150, .72, C), (1156, .72, SN), (1160, .9, C), (1166, .9, "BACK"), (1173, .18, C),
                          (1183, .18, "LINEAR"), (1185, 1, "LINEAR"), (1188, .18, C), (1200, .30, C), (1230, .30, "BACK"), (1236, .12, C),
                          (1392, .12, C), (1408, .12, "BACK"), (1415, .02, C)])
    ch(pups, "location", 2, [(0, pz, C), (1200, pz - 1, C), (1212, pz - 1, "BACK"), (1218, pz + 2.6, C), (1392, pz + 2.6, C)])
    ch(pups, "location", 0, lambda n: [(0, o[n].location[0], C), (1192, o[n].location[0], C), (1238, o[n].location[0], "BACK"),
                                       (1244, o[n].location[0] - 4, C), (1254, o[n].location[0] - 4, "BACK"), (1260, o[n].location[0] + 4, C),
                                       (1392, o[n].location[0], C)])
    ch(brows, "location", 2, [(0, -34.5, C), (1166, -34.5, "BACK"), (1173, -31, C), (1212, -31, "BACK"), (1218, -28, C),
                              (1392, -31, C), (1408, -31, "BACK"), (1415, -25, C)])
    keys(o["browL"], "rotation_euler", 1, [(0, 0, C), (1212, 0, "BACK"), (1218, math.radians(-9), C)])
    talk = [(0, .3, C)]
    for k, f in enumerate(range(1202, 1258, 5)):
        talk.append((f, (1.0, .35, .8, .5)[k % 4], SN))
    ch(("mouth",), "scale", 2, talk + [(1260, .3, C), (1408, .3, "BACK"), (1415, 1.3, C)])
    snore = [(0, .01, C), (966, .35, SN)]
    for f in (990, 1038, 1086):
        snore += [(f, 1, SN), (f + 24, .35, SN)]
    snore += [(1134, 1.15, C), (1144, .01, C)]
    for a in range(3):
        keys(o["bubble"], "scale", a, snore)
    keys(o["bubble"], "hide_render", 0, [(0, 1, C), (966, 0, C), (1144, 1, C)])
    clouds = []
    for i in range(46):                                     # he sticks out of the clouds
        x, yy = r.uniform(-150, 150), r.uniform(-75, 60)
        if abs(x) < 52 and yy > -42:
            yy = r.uniform(-75, -46)
        z = r.uniform(-150, -118) - (12 if abs(x) < 55 else 0)
        for _ in range(4):
            clouds.append(((x + r.uniform(-14, 14), yy + r.uniform(-7, 7), z + r.uniform(-3, 3)),
                           (r.randint(16, 34), r.randint(12, 22), r.choice((6, 9))), "cloud", .6, None))
    build_boxes("Mayor_clouds", clouds)
    d = bpy.data.lights.new("Mayor_fill", "AREA")
    d.size, d.color = 60, (1, .80, .62)
    l = bpy.data.objects.new("Mayor_fill", d)
    bpy.context.scene.collection.objects.link(l)
    l.location, l.rotation_euler = (-70, -170, -30), (math.radians(84), 0, math.radians(-26))
    keys(d, "energy", 0, [(0, 0, C), (966, 1.1e5, C), (1272, 0, C), (1392, 1.1e5, C)])


# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="6b3f22", brow="4a2a16", eye="2c6e6a", top="f2b632",
            trim="d9921f", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1)
JAX = dict(skin="dba87f", nose="c99168", blush="e88f7a", hair="e3c25a", brow="b08f34", eye="3f6fae", top="dba87f", legs="f0f2f5",
           shoe="dba87f", quiff=1)
BAKER = dict(skin="c98f6b", nose="b67c58", hair="33241c", brow="2a1c15", eye="3a2a1c", top="f3efe6", trim="d8433b", legs="4a4a5a",
             shoe="2a2622", toque=1, tache=1)
GRANDMA = dict(skin="efc6a8", nose="dfae8d", blush="f0a090", hair="dfe1ea", brow="b9bcc9", eye="5a6f8f", top="a96bb5", trim="8a4f98",
               legs="7a5a88", shoe="4a3048", bun=1, specs=1)
TODD = dict(skin="f0bf9a", nose="dea57e", blush="ee9580", hair="b5512c", brow="8a3a1c", eye="4b7a3a", top="4f86c2", trim="3c6a9e",
            legs="6b5a48", shoe="2a2622")
CAND_A = dict(skin="e2ab84", nose="cf946c", hair="2b2320", brow="1c1613", eye="33506e", top="27365e", trim="f0f2f5", legs="27365e",
              shoe="14161c", tie="d8433b", quiff=1)
CAND_B = dict(skin="b97f5a", nose="a56d49", hair="c9ccd6", brow="a5a8b4", eye="4a3626", top="7c2f3a", trim="f0f2f5", legs="7c2f3a",
              shoe="14161c", tie="f2c632", quiff=1)
AWAY = dict(x=0, y=25, z=-40)                               # inside the hill, where nobody can see


def pop(a, f, size, wobble=6):
    """The rule of this town: the head jumps to its next size."""
    a.to(f - 3, f, "SINE", head=a.value("head") * .92)
    a.to(f, f + 7, "BACK", head=size)
    a.to(f, f + 4, "BACK", tilt=wobble)
    a.to(f + 5, f + 12, "BACK", tilt=0)


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -40), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("todd", TODD, 1),
          ("cand_a", CAND_A, 1), ("cand_b", CAND_B, 1))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("7fae52", "c9a45a"), ("e0884a", "7c2f26"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -40), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, todd, ca, cb = (c[n] for n in ("milo", "jax", "baker", "grandma", "todd", "cand_a", "cand_b"))
    folk = [c[f"t{i}"] for i in range(4)]
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1)

    def place(a, f, x, y, yaw=0, **k):
        a.put(f, **{**rest, "x": x, "y": y, "yaw": yaw, **k})

    # 1 | 0-66 | "In this town, every time you lie, your head gets bigger."
    place(milo, 0, 3.2, -2, 0, mouth=.9, mouthw=1.5, armR=60, outR=20, brow=.7)
    place(folk[0], 0, 9.5, 1.2, 90)
    folk[0].walk(1, 66, 5.6, 1.4, step=8)
    pop(milo, 9, 1.35)
    milo.to(14, 18, look=.5, brow=1)
    milo.to(22, 25, look=-.5, armR=10, outR=5)
    pop(milo, 30, 1.8, -7)
    milo.to(30, 33, eyes=1.25, mouth=.5, mouthw=.8)
    milo.to(38, 42, armL=100, armR=100, outL=22, outR=22, look=0)
    pop(milo, 50, 2.7, 8)
    milo.to(50, 53, eyes=1.5, mouth=2.0, brow=1.3, armL=60, armR=60, outL=70, outR=70)

    # 2 | 66-138 | "My friend Jax texted me, 'five minutes away.' He was in the bath."
    folk[0].put(66, **AWAY)
    milo.put(66, **AWAY)
    place(jax, 66, -7.35, 4.6, -4, z=-.42, armR=72, outR=-14, nod=14, armL=20, mouth=.7, mouthw=1.5)
    for f in (72, 77, 82, 87):
        jax.to(f, f + 2, "SINE", armR=78)
        jax.to(f + 2, f + 4, "SINE", armR=72)
    jax.to(93, 97, nod=0, brow=1, eyes=.7, armR=60)
    pop(jax, 106, 1.9)
    jax.to(106, 109, eyes=1.45, mouth=1.4, mouthw=.8, brow=1.2)
    pop(jax, 120, 2.6, -6)
    jax.to(120, 124, armL=60, outL=60)

    # 3 | 138-204 | "Now he can't fit through his own front door."
    place(jax, 138, -7.4, 4.2, 180, head=3.0)
    jax.walk(139, 152, -7.4, 6.1, swing=34, step=5, turn=False)
    for f in (152, 166, 176):
        jax.to(f, f + 3, "SINE", y=6.42)
        jax.to(f, f + 3, "SINE", nod=-14)
        jax.to(f + 3, f + 8, y=6.0, nod=0)
    jax.to(186, 191, yaw=360, y=5.6)
    jax.to(192, 196, eyes=.6, brow=-.4, mouth=.2, armL=30, armR=30, outL=50, outR=50)

    # 4 | 204-276 | "So everybody got painfully honest. The baker calls his own bread mid."
    jax.put(204, **AWAY)
    place(baker, 204, 7.4, 4.75, 0, armR=62, outR=-8, mouth=.5)
    place(folk[1], 204, 5.35, 3.3, 60, turn=20)
    folk[1].to(214, 218, nod=14)
    baker.to(214, 219, armR=105, nod=-4, look=-.5)
    baker.to(230, 234, look=0, turn=0, eyes=.65, brow=-.3, mouth=.2)
    baker.shake(238, 248, "turn", 9)
    folk[1].to(238, 242, nod=-6, mouth=1.0, eyes=1.3)
    baker.to(250, 254, armL=40, outL=66, armR=50, outR=60, tilt=10, mouth=.6, mouthw=1.4, brow=.9)
    folk[1].to(256, 260, turn=-60, eyes=.7, mouth=.3)

    # 5 | 276-342 | "I showed Grandma my new haircut. She said, 'Who did this to you?'"
    baker.put(276, **AWAY)
    folk[1].put(276, **AWAY)
    place(milo, 276, 1.15, .6, -8, armL=95, armR=95, outL=60, outR=60, mouth=1.1, mouthw=1.5, brow=.9)
    place(grandma, 276, -.15, .5, 40, eyes=.8)
    milo.jump(281, 288, .18)
    milo.to(292, 296, turn=-46, nod=8)
    grandma.to(296, 301, lean=12, nod=-14, eyes=.45, angry=10)
    grandma.to(308, 312, lean=0, eyes=1.4, brow=1.2, angry=0, mouth=1.1)
    grandma.to(314, 318, armR=100, outR=-10)
    milo.to(318, 323, turn=0, nod=6, armL=6, armR=6, outL=5, outR=5, mouth=.2, mouthw=.8, eyes=.7, brow=-.4)
    grandma.shake(324, 336, "turn", 8)

    # 6 | 342-414 | "But some people never learn. This guy said he read the terms and conditions."
    milo.put(342, **AWAY)
    grandma.put(342, **AWAY)
    place(todd, 342, -4, -5, 0, armL=72, outL=-12, nod=12, armR=20, mouth=.6, mouthw=1.4)
    place(folk[2], 342, -6.4, -3.6, 50)
    place(folk[3], 342, -1.7, -3.8, -50)
    todd.to(356, 360, nod=0, brow=.9, eyes=.75, armR=120, outR=10)
    pop(todd, 372, 1.8)
    todd.to(372, 376, eyes=1.3, armR=60, outR=60, mouth=1)
    pop(todd, 384, 3.4, -5)
    todd.to(384, 388, eyes=1.5, mouth=1.8)
    pop(todd, 396, 6.4, 3)
    for a, s in ((folk[2], -1), (folk[3], 1)):
        a.to(374, 378, eyes=1.4, mouth=1.4, nod=-10)
        a.to(397, 401, "SINE", x=a.value("x") + s * 1.5)
        a.jump(397, 404, .25)

    # 7 | 414-480 | "He's a tourist attraction now. Four stars."
    place(todd, 414, -4, -3.6, 0, z=-1.35, head=12, look=-.5, eyes=.7, brow=-.3, mouth=.3)
    place(folk[2], 414, -5.9, -8.9, 0, armR=140, outR=30, mouth=1, mouthw=1.5)
    place(folk[3], 414, -5.0, -9.2, 6, armL=92, outL=24, mouth=.8, mouthw=1.4)
    folk[2].jump(420, 428, .2)
    folk[3].jump(436, 444, .2)
    todd.to(430, 435, look=.5)
    todd.to(450, 455, look=0, brow=.6, eyes=1)
    todd.to(462, 466, eyes=.35, brow=-.5)

    # 8 | 480-552 | "Then we held an election. Which, looking back, was insane."
    for a in (todd, folk[2], folk[3]):
        a.put(480, **AWAY)
    place(ca, 480, 2.15, .9, 6, z=.7, armR=30, mouth=.9, mouthw=1.4)
    place(cb, 480, 4.6, .9, -6, z=.7, mouth=.4)
    for f in (484, 492, 500):
        ca.to(f, f + 4, armR=120, nod=-6, mouth=1.2)
        ca.to(f + 4, f + 7, "SINE", armR=80, nod=4, mouth=.5)
    ca.to(512, 516, armR=10, turn=40, eyes=.7, brow=-.3)
    for f in (512, 520, 528):
        cb.to(f, f + 4, armL=120, nod=-6, mouth=1.2)
        cb.to(f + 4, f + 7, "SINE", armL=80, nod=4, mouth=.5)
    cb.to(538, 542, turn=-40, armL=10, angry=16)
    ca.to(538, 542, angry=16)
    for a, x, y, t in ((folk[0], 1.3, -1.7, 172), (folk[1], 9.5, -1.5, 184), (folk[3], 5.3, -1.6, 190)):
        place(a, 480, x, y, t)
        a.jump(496, 504, .12)
        a.to(520, 524, armR=120)
        a.to(536, 540, armR=0)

    # 9 | 552-630 | "They both said, 'no new taxes.' The debate lasted nine seconds."
    for a, s in ((ca, 1), (cb, -1)):
        place(a, 552, a.value("x"), .9, 0, z=.7, mouth=1.3, mouthw=1.4, armR=120, armL=20, brow=.7, turn=s * 8)
        pop(a, 566 + (s < 0) * 3, 1.9, s * 5)
        a.to(570, 574, eyes=1.35, mouth=.6)
        pop(a, 580 + (s < 0) * 3, 3.2, -s * 4)
        a.to(584, 588, turn=-s * -40, angry=20, brow=-.3, armR=20)
        a.to(590, 594, "SINE", head=2.95)
        a.to(594, 601, head=5.4)
        a.to(596, 601, side=s * 7, x=a.value("x") - s * .15, eyes=1.5, mouth=1.8, angry=0, brow=1.2)
        a.shake(603, 616, "tilt", 3)
        a.to(618, 625, head=6.6, side=s * 15, x=a.value("x") - s * .3)
    for a in (folk[0], folk[1], folk[3]):
        a.put(552, **AWAY)

    # 10 | 630-702 | "We lost the bakery. Which is fine. The bread was mid."
    ca.put(630, **AWAY)
    place(cb, 630, 7.6, 8.6, 0, z=15, head=13, eyes=1.5, mouth=1.6, brow=1.2)
    cb.k["z"][-1] = (630, 15, "QUAD")
    cb.k["z"].append((641, .3, "CONSTANT"))
    cb.cur["z"] = .3
    cb.to(641, 644, "SINE", sq=.9)
    cb.to(644, 651, sq=1)
    cb.to(656, 661, eyes=.8, look=-.5, mouth=.4, brow=.3)
    cb.to(684, 688, look=.5)
    place(baker, 630, 6.5, -1.2, 176)
    place(milo, 630, 4.2, -1.3, 184)
    for a in (baker, milo):
        a.jump(642, 649, .3)
    baker.to(660, 665, yaw=350)
    milo.to(662, 667, yaw=368, eyes=1.3, brow=.9)
    baker.to(670, 675, armL=40, outL=64, armR=40, outR=64, tilt=9, mouth=.5, brow=.9)
    baker.to(684, 688, tilt=0, armL=5, armR=5, outL=5, outR=5)
    milo.to(676, 680, turn=36, eyes=.7, mouth=.2)
    milo.to(686, 690, turn=0, nod=10)
    milo.to(692, 695, nod=0)

    # 11 | 702-774 | "Then I noticed something about the hill we live on."
    baker.put(702, **AWAY)
    cb.put(702, **AWAY)
    place(milo, 702, 3.1, -5.2, 0, eyes=.8)
    milo.to(710, 714, turn=-46, nod=12)
    milo.to(724, 728, turn=44, nod=12, look=.4)
    milo.to(738, 743, turn=0, nod=26, look=0, eyes=1.0)
    milo.to(748, 751, "SINE", legR=30)
    milo.to(751, 753, "SINE", legR=0)
    milo.to(758, 762, nod=0, eyes=1.4, brow=1.1, mouth=.9, mouthw=.8)

    # 12 | 774-852 | "It's warm. It breathes. And at night, it snores."
    place(milo, 774, 2.9, -4.4, 0, eyes=1.3, brow=1, armL=24, armR=24, outL=60, outR=60, mouth=.7)
    place(grandma, 774, .6, -.6, 10)
    for i in range(3):
        f = 780 + i * 26
        milo.to(f, f + 10, "SINE", side=9 if i % 2 else -9, outL=80, outR=80)
        milo.to(f + 13, f + 22, "SINE", side=0, outL=55, outR=55)
    milo.to(800, 804, turn=-50)
    milo.to(822, 826, turn=0, eyes=1.5, mouth=1.6)
    grandma.to(816, 820, turn=20, eyes=1.4)

    # 13 | 852-924 | "So I started digging. Dirt. Dirt. More dirt."
    grandma.put(852, **AWAY)
    hx, hy = HOLE
    place(milo, 852, hx, hy + .1, 10, armR=70, armL=60, outL=-14, eyes=.8, angry=10, nod=10, mouth=.4)
    for f, z in ((866, -.67), (882, -1.33), (902, -2.0)):
        milo.to(f - 7, f - 3, "SINE", armR=128, armL=110, lean=-10)
        milo.to(f - 3, f, "SINE", armR=36, armL=34, lean=22)
        milo.to(f, f + 4, "QUAD", z=z)
        milo.to(f + 4, f + 9, armR=70, armL=60, lean=6)
    milo.to(912, 916, lean=0, nod=-18, eyes=1.0, angry=0, brow=.6)

    # 14 | 924-966 | "Forehead."
    place(milo, 924, hx - .75, hy + .75, 14, z=-2.0, armR=40, nod=30, turn=-10, eyes=1.1)
    milo.to(938, 942, nod=-24, turn=0, eyes=1.5, brow=1.3, mouth=1.5, mouthw=.8)
    milo.to(954, 958, nod=26, eyes=1.2)

    # 15-18 | 966-1272 | the first mayor. Everybody stands on him.
    place(milo, 966, 3, -16, 0, eyes=1.5, mouth=1.6, brow=1.2, armL=40, armR=40, outL=40, outR=40)
    # the bakery stays flat from here on, and the neighbours keep their heads
    for i, a in enumerate((grandma, baker, jax, *folk)):
        place(a, 966, (-3, 0, 6, 9, -6, 12, -9)[i], -10 + (i % 3) * 1.6, 0, eyes=1.3)

    # 19 | 1272-1332 | "Everybody looked at each other."
    line = ((milo, 3.35, -4.0, 0), (grandma, 2.15, -3.9, 6), (baker, 4.2, -3.8, -8), (jax, 3.9, -1.9, 0), (folk[0], 2.55, -2.1, 4),
            (folk[1], 1.2, -1.8, 8), (folk[2], 5.3, -1.9, -8), (folk[3], .2, -3.2, 14))
    for a, x, y, yaw in line:
        place(a, 1272, x, y, yaw, nod=-20, eyes=1.35, brow=1.1, mouth=.7, mouthw=.8)
        if a is jax:
            a.put(1272, head=1.45)
    for i, (a, x, y, yaw) in enumerate(line):
        d = -1 if x > 3 else 1
        a.to(1282 + i, 1286 + i, nod=0, turn=d * 48, look=d * .3, mouth=.25)
        a.to(1300 + i, 1304 + i, turn=-d * 44, look=-d * .3)
        a.to(1318 + i % 3, 1322 + i % 3, turn=0, look=0, eyes=1.0, brow=.3)

    # 20 | 1332-1392 | "And the whole town said... 'Nope.'"
    for i, (a, x, y, yaw) in enumerate(line):
        place(a, 1332, x, y, yaw, nod=-12, mouth=.3, head=1.3 if a is jax else 1)
        a.to(1340 + i % 4, 1345 + i % 4, armL=34, armR=34, outL=62, outR=62, mouth=1.0, mouthw=1.5, brow=1, nod=-6)
        a.shake(1350, 1362, "turn", 10)
        f = 1366 + (i * 5) % 8 if a is not milo else 1376
        pop(a, f, (2.2, 2.0, 2.4, 3.0, 2.3, 2.2, 2.4, 2.2)[i], (-6, 6)[i % 2])
        a.to(f, f + 3, eyes=1.5, mouth=1.8, mouthw=.9, brow=1.3)

    # 21 | 1392-1440 | from outside
    spots = ((milo, 2, -24), (grandma, -13, -22), (baker, 18, -20), (jax, 30, -14), (folk[0], -29, -16), (folk[1], -21, 4), (folk[2], 8, -8),
             (folk[3], 24, 8))
    for i, (a, x, y) in enumerate(spots):
        place(a, 1392, x, y, 0, head=6, eyes=1.4, mouth=1.5, brow=1.2)
        a.to(1394 + i * 2, 1402 + i * 2, head=26 + (i * 5) % 9)
        a.to(1412 + (i * 3) % 7, 1420 + (i * 3) % 7, head=42 + (i * 5) % 13)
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
        keys(ob, "location", 2, [(0, -9, "CONSTANT"), (f, pos[2], "QUART"), (f + t // 2, pos[2] + top, "QUAD"), (f + t, -9, "CONSTANT")])
        keys(ob, "rotation_euler", 0, [(0, 0, "LINEAR"), (f, 0, "LINEAR"), (f + t, r.uniform(-9, 9), "CONSTANT")])


def build_action_props(cast, homes):
    C, L = "CONSTANT", "LINEAR"
    r = random.Random(4)
    X90 = math.radians(-90)
    phone = lambda: build_boxes("Phone", [((0, 0, 0), (.17, .03, .30), "black", .01, None), ((0, .018, 0), (.14, .01, .25), "eyeglow", .002, None)])
    # the bath on the lawn
    bx, by = -7.35, 4.6
    tub = [((bx, by + s * .62, .36), (1.9, .14, .72), "white", .04, None) for s in (-1, 1)]
    tub += [((bx + s * .95, by, .36), (.14, 1.38, .72), "white", .04, None) for s in (-1, 1)]
    tub += [((bx + s * .75, by + t * .5, .05), (.18, .18, .12), "gold", .02, None) for s in (-1, 1) for t in (-1, 1)]
    tub += [((bx + .98, by, .95), (.10, .10, .5), "gold", .02, None), ((bx + .84, by, 1.17), (.36, .10, .10), "gold", .02, None)]
    tub += [((bx, by, .56), (1.8, 1.14, .06), "water", .01, None)]
    for _ in range(34):
        s = r.uniform(.10, .24)
        tub.append(((bx + r.uniform(-.8, .8), by + r.choice((-1, 1)) * r.uniform(.25, .5), .62 + r.uniform(0, .10)), (s, s, s), "white", .02, None))
    tub += [((bx - .62, by - .60, .82), (.24, .30, .18), "gold", .03, None), ((bx - .62, by - .70, .97), (.16, .16, .16), "gold", .03, None),
            ((bx - .62, by - .80, .95), (.08, .08, .05), "carrot", .01, None)]
    show(build_boxes("Bathtub", tub), 66, 138)
    hold(phone(), cast["jax"], "Arm.R", (0, -.70, .08), (0, 0, 0), 66, 138)
    for f in (106, 120):
        dust(f, (bx, by - .3, .7), 14, 1.5, .13, "water")
    for f in (155, 169, 179):
        dust(f, (-7.4, 6.6, 2.2), 6, .9, .10, "cobble")
    homes["jax"][1].rotation_euler[2] = 0
    keys(homes["jax"][1], "rotation_euler", 2, [(0, 0, C), (138, math.radians(-100), C), (204, 0, C)])
    # bread
    loaf = build_boxes("Loaf", [((0, 0, 0), (.52, .24, .22), "bread", .05, None)] + [((k * .14 - .14, 0, .11), (.05, .2, .03), "cream", .005, None) for k in range(3)])
    hold(loaf, cast["baker"], "Arm.R", (0, -.78, .05), (X90, 0, 0), 204, 276)
    # the haircut
    cut = [((k * .11 - .22, (-.06, .08, -.02, .1, -.08)[k], .62 + (.02, .16, .0, .08, .22)[k]), (.10, .16, (.28, .56, .16, .40, .70)[k]), ("heartpink", "bubble")[k % 2], .015, None) for k in range(5)]
    cut += [((.24, 0, .50), (.05, .3, .16), "log", .005, None), ((-.26, -.12, .49), (.10, .05, .12), "leaves_pink", .005, None)]
    hold(build_boxes("Haircut", cut), cast["milo"], "Head", (0, 0, 0), (X90, 0, 0), 276, 342)
    # the terms and conditions
    paper = [((0, 0, -.55), (.42, .02, 1.15), "white", .002, None)]
    paper += [((r.uniform(-.03, .03), -.013, -.06 - k * .055), (r.uniform(.24, .34), .004, .018), "metal", .001, None) for k in range(19)]
    paper += [((0, -.25, -1.12), (.42, .55, .02), "white", .002, None), ((.06, -.72, -1.10), (.42, .45, .02), "white", .002, None)]
    p = build_boxes("Terms", paper)
    p.location, p.rotation_euler = (-3.40, -5.72, 1.12), (0, 0, .10)
    show(p, 342, 414)
    # the attraction
    a = []
    for k in range(6):
        x = -6.6 + k * 1.04
        if k in (2, 3):
            continue
        a.append(((x, -8.0, .45), (.12, .12, .9), "gold", .02, None))
        if k in (0, 4):
            a += [((x + .52, -8.0, .68), (.95, .07, .07), "red", .02, None)]
    a += [((-2.3, -8.7, .8), (.14, .14, 1.6), "log", .01, None), ((-2.3, -8.78, 1.6), (1.5, .10, .5), "spruce", .02, None)]
    star = ("00100", "11111", "01110", "01010")
    for k in range(5):
        for i, row in enumerate(star):
            for j, b in enumerate(row):
                if b == "1":
                    a.append(((-2.86 + k * .28 + (j - 2) * .045, -8.86, 1.67 - i * .045), (.045, .04, .045), "gold" if k < 4 else "black", .002, None))
    a += [((-4, -3.6, 6.9), (.10, .10, 2.4), "log", .01, None), ((-3.45, -3.6, 7.8), (1.0, .06, .55), "red", .01, None)]
    show(build_boxes("Attraction", a), 414, 480)
    # the election
    e = [((3.35, 1.2, .3), (6.4, 3.0, .6), "spruce", .03, None), ((3.35, -.33, .3), (6.5, .08, .4), "red", .02, None)]
    for x, m in ((2.15, "roof_blue"), (4.6, "roof_red")):
        e += [((x, .1, 1.0), (.95, .5, .8), "oak", .03, None), ((x, .1, 1.44), (1.1, .64, .10), "spruce", .02, None),
              ((x, -.17, 1.0), (.5, .04, .5), m, .02, None), ((x, -.20, 1.0), (.24, .04, .24), "gold", .02, None),
              ((x + .3, .1, 1.58), (.05, .05, .26), "black", .005, None), ((x + .3, .02, 1.72), (.10, .12, .10), "metal", .02, None)]
    for x in (-.4, 7.1):
        e.append(((x, 1.5, 2.4), (.16, .16, 4.8), "log", .02, None))
    for k in range(16):
        u = k / 15
        e.append(((-.4 + 7.5 * u, 1.5, 4.7 - .9 * (1 - (2 * u - 1) ** 2)), (.36, .05, .42), ("red", "white", "roof_blue")[k % 3], .01, None))
    show(build_boxes("Election", e), 480, 630)
    # the bakery, before and after
    root = homes["bakery"][0]
    for i, v in ((0, 1.14), (1, 1.14), (2, .17)):
        keys(root, "scale", i, [(0, 1, C), (640, 1, L), (643, v, C)])
    dust(641, (7.6, 5.4, .3), 26, 5.0, .45, "cream")
    dust(642, (7.6, 5.0, .3), 18, 4.0, .35, "roof_red", 3)
    for i in range(7):                                                      # bread rain
        o = build_boxes("Loaf_flying", [((0, 0, 0), (.44, .22, .2), "bread", .05, None)])
        x, y = r.uniform(3.4, 8.2), r.uniform(-.4, 1.6)
        keyvec(o, "location", [(0, (7.5, 9, -9), C), (642, (7.5, 5, 1), "QUART"), (654 + i, ((7.5 + x) / 2, 3, r.uniform(3.4, 5)), "QUAD"),
                               (666 + i * 2, (x, y, .12), C)])
        keys(o, "rotation_euler", 1, [(0, 0, L), (642, 0, L), (666 + i * 2, r.uniform(-9, 9), C)])
        show(o, 642, 966)
    # the hole: three layers that disappear, and what is under them
    hx, hy = HOLE
    layer = lambda k: [((hx + i, hy + j, -.333 - k * .667), (1, 1, .667), ["dirt"] * 5 + ["grass_top" if not k else "dirt"], .014, "fit")
                       for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for k, f in enumerate((866, 882, 902)):
        show(build_boxes(f"Hole_{k}", layer(k)), 0, f)
        dust(f - 1, (hx + .4, hy - .3, -.3 - k * .5), 14, 1.7, .17, "dirt", k)
    show(build_boxes("Hole_end", layer(0)), 966, END + 5)                   # nobody needs to see it from far away
    build_boxes("Forehead", [((hx, hy, -2.03), (3, 3, .1), ["bigskin"] * 5 + ["skinpores"], .01, "fit"),
                             ((hx + .1, hy - .55, -1.97), (2.4, .10, .05), "bigshade", .01, None), ((hx - .1, hy - .95, -1.97), (1.9, .10, .05), "bigshade", .01, None),
                             ((hx + 1.0, hy + .3, -1.8), (.05, .05, .4), "log", .005, None), ((hx + 1.03, hy + .28, -1.55), (.12, .05, .05), "log", .005, None)])
    l = point_light("Hole_light", (hx + .2, hy - .9, -.4), 0, (1, .74, .52), .3)
    keys(l.data, "energy", 0, [(0, 0, C), (902, 26, C), (966, 0, C)])
    shovel = build_boxes("Shovel", [((0, 0, 0), (.07, .07, 1.2), "oak", .01, None), ((0, 0, -.72), (.30, .06, .36), "metal", .02, None),
                                    ((0, 0, .60), (.24, .07, .07), "oak", .01, None)])
    hold(shovel, cast["milo"], "Arm.R", (.10, -.62, .10), (math.radians(-40), 0, 0), 852, 966)
    # everyone regrets it
    for i, f in enumerate((1367, 1370, 1373, 1377)):
        dust(f, (3.3 + (-1.2, 1.3, .3, 0)[i], -4.1, 2.0), 7, 1.5, .10, "steam", i)


def build_ground(fixed):
    """Everything that stands on the hill hangs on one empty, so the hill can breathe."""
    g = empty("Hill")
    for o in list(bpy.context.scene.objects):
        if o is not g and o.parent is None and not o.constraints and o.name not in fixed:
            o.parent = g
    S, C = "SINE", "CONSTANT"
    breath = [(0, 0, C), (774, 0, S)]
    for i in range(3):
        breath += [(790 + i * 26, 1, S), (800 + i * 26, 0, S)]
    breath[-1] = (852, 0, C)
    keys(g, "location", 2, [(f, v * .85, e) for f, v, e in breath])
    keys(g, "rotation_euler", 0, [(f, math.radians(1.6) * v, e) for f, v, e in breath])
    keys(g, "rotation_euler", 1, [(f, math.radians(-1.8) * v, e) for f, v, e in breath])


def build_moon():
    o = build_boxes("Moon", [((0, 0, 0), (68, 68, 68), "moon", 1.6, "fit")])
    o.location, o.rotation_euler = (-145, 524, 260), (0, 0, .25)


def build_particles():
    r = random.Random(11)
    zones = [((-4, 9, -5, 12, .4, 6), 85), ((-18, -10, -1, 8, .3, 4), 34), ((-8, 9, -11, -4, .3, 3.5), 40), ((-3, 8, 5, 24, 3, 11), 30)]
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
    dict(f=0, cam=((3.25, -4.9, 1.55), (3.2, -6.5, 1.65)), at=((3.2, -2, 1.5), (3.2, -2, 1.9)), lens=27, fs=2.8, focus="milo", who=("milo",)),
    dict(f=66, cam=((-7.0, .3, 1.75), (-7.1, .7, 1.8)), at=((-7.3, 4.6, 1.25), (-7.3, 4.6, 1.5)), lens=29, fs=2.8, focus="jax", who=("jax",)),
    dict(f=138, cam=((-9.9, .4, 1.6), (-9.3, .2, 1.7)), at=((-7.5, 6, 1.9), (-7.4, 6, 1.95)), lens=28, fs=3.2, focus="jax", who=("jax@192",)),
    dict(f=204, cam=((6.75, .2, 1.7), (6.9, .8, 1.65)), at=((6.9, 4.3, 1.75), (7.0, 4.3, 1.65)), lens=28, fs=2.8, focus="baker", who=("baker",)),
    dict(f=276, cam=((.45, -4.0, 1.6), (.5, -3.5, 1.6)), at=((.45, .6, 1.6), (.5, .6, 1.65)), lens=32, fs=2.8, focus="milo", who=("milo", "grandma")),
    dict(f=342, cam=((-3.9, -10.6, 1.5), (-3.9, -13.2, 1.9)), at=((-4, -5, 1.5), (-4, -5, 2.6)), lens=28, fs=4, focus="todd", who=("todd",)),
    dict(f=414, cam=((-4.1, -17.0, 1.7), (-4.2, -16.2, 1.8)), at=((-4.35, -5, 2.9), (-4.4, -5, 2.9)), lens=27, fs=5.6, focus="todd", who=("t2",)),
    dict(f=480, cam=((3.3, -6.7, 2.6), (3.35, -6.0, 2.5)), at=((3.4, .9, 2.3), (3.4, .9, 2.25)), lens=27, fs=4, focus="cand_a", who=()),
    dict(f=552, cam=((3.35, -3.9, 2.1), (3.35, -10.0, 1.9)), at=((3.38, .9, 2.2), (3.38, .9, 3.3)), lens=25, fs=5.6, focus="cand_a", who=()),
    dict(f=630, cam=((5.4, -7.8, 1.5), (5.4, -7.0, 1.55)), at=((5.6, 3, 2.8), (5.5, 3, 2.5)), lens=25, fs=5.6, focus="baker", who=("milo@668", "baker@668"),
         shake=((641, 652, .55),)),
    dict(f=702, cam=((2.6, -11.0, 3.0), (2.95, -8.7, 1.8)), at=((3.0, -5.2, 1.4), (3.05, -5.2, 1.6)), lens=29, fs=3.2, focus="milo", who=("milo",)),
    dict(f=774, cam=((2.6, -11.2, 1.6), (2.7, -10.6, 1.6)), at=((2.5, 0, 2.6), (2.6, 0, 2.5)), lens=25, fs=5.6, focus="milo", who=("milo",)),
    dict(f=852, cam=((6.0, -11.9, 2.6), (6.2, -11.3, 2.9)), at=((6.45, -7.5, .8), (6.45, -7.4, -.5)), lens=28, fs=4, focus="milo", who=("milo",)),
    dict(f=924, cam=((6.35, -10.9, 2.7), (6.3, -10.4, 2.4)), at=((6.2, -7.4, -1.0), (6.1, -7.1, -.8)), lens=30, fs=4, focus="milo", who=("milo",)),
    dict(f=966, cam=((3, -31, 6), (6, -212, 34)), at=((3, 0, 3), (1.5, -34, -36)), lens=26, fs=32, focus=(3, 0, 0), who=()),
    dict(f=1056, cam=((-26, -150, -34), (-20, -138, -36)), at=((.5, -34, -50), (.5, -34, -52)), lens=27, fs=32, focus=(0, -35, -50), who=()),
    dict(f=1128, cam=((8, -126, -50), (5, -112, -49)), at=((.5, -34, -48), (.5, -34, -47)), lens=26, fs=32, focus=(0, -35, -46), who=(), shake=((1166, 1180, 3.0),)),
    dict(f=1200, cam=((14, -178, 14), (12, -166, 10)), at=((1.5, -34, -32), (1.5, -34, -31)), lens=27, fs=32, focus=(0, -35, -40), who=()),
    dict(f=1272, cam=((2.9, -9.9, 1.7), (3.1, -9.2, 1.7)), at=((3.1, -3.5, 1.6), (3.2, -3.5, 1.6)), lens=27, fs=5.6, focus="milo", who=("milo", "grandma", "baker")),
    dict(f=1332, cam=((3.1, -9.0, 1.7), (3.1, -9.9, 1.8)), at=((3.1, -3.8, 1.6), (3.1, -3.8, 1.95)), lens=28, fs=5.6, focus="milo", who=("milo",)),
    dict(f=1392, cam=((4, -112, 26), (7, -184, 34)), at=((1.5, -30, 2), (1.5, -34, -24)), lens=26, fs=32, focus=(0, -35, -20), who=()),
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
    sc.view_settings.exposure = .8
    # glow on bright things
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl, gl, co = (nt.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
    gl.glare_type, gl.quality, gl.threshold, gl.size, gl.mix = "FOG_GLOW", "HIGH", 1.4, 7, -.35
    nt.links.new(rl.outputs["Image"], gl.inputs[0])
    nt.links.new(gl.outputs[0], co.inputs[0])
    mp4_settings(sc, out / "in_this_town_big_heads.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_big_heads.mp4"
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
    sky = [o.name for o in bpy.context.scene.objects] + ["Moon"]
    build_town()
    homes = {n: house(n, look, PLOTS[n]) for n, look in HOMES.items()}
    build_mayor()
    cast = cast_and_animate()
    build_action_props(cast, homes)
    build_moon()
    build_particles()
    build_ground(sky)
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_big_heads.blend"))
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
