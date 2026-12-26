"""In This Town: "The sun has to be rented" (30 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_sun_rental.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 660              still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.25  In this town, the sun has to be rented.
    02.45-05.00  One coin gets you ten minutes, and tanning costs extra.
    05.15-07.60  Miss one payment, and they repo your daylight.
    07.80-10.90  My neighbor's on the free plan, so he gets a candle. With ads.
    11.05-14.20  Then I paid four minutes late, so the landlord took my shadow.
    14.40-17.10  Bro rolled it up like a yoga mat.
    17.30-20.10  So last night, I climbed up to steal the whole sun.
    20.30-23.20  But there's a sticker on the back. It says "rented."
    23.45-25.85  Turns out he's four billion years behind on rent.
    26.10-28.40  Anyway, the owner just woke up.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, END = 24, 720                      # frames 0..719 = 30.0 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_sun_rental.py", description="Build and render the short.")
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


FONT = {"R": "110101110101101", "E": "111100110100111", "N": "110101101101101",
        "T": "111010010010010", "D": "110101101101110", "A": "010101111101101"}


def write_text(img, text, x, y, color, s=1):
    for ch in text:
        for k, bit in enumerate(FONT[ch]):
            if bit == "1":
                r, c = divmod(k, 3)
                img[y + r * s:y + r * s + s, x + c * s:x + c * s + s] = hexc(color)
        x += 4 * s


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
    e = np.zeros((16, 16, 3))
    for r in range(16):
        for c in range(16):
            d = max(abs(r - 7.5), abs(c - 7.5))
            e[r, c] = hexc("fff3b0" if d < 3 else "ffd858" if d < 5 else "ffb52e" if d < 7 else "f28a1c")
    t["sun"] = e * (0.93 + 0.07 * rng("s").random((16, 16, 1)))
    l = np.tile(hexc("ffce72"), (8, 8, 1))
    l[2:6, 2:6] = hexc("fff0bd")
    l[[0, 7]] = l[:, [0, 7]] = hexc("9c6a2a")
    t["lantern"] = l
    m = speckle("m", ["cdd3e2", "c2c9da", "d8deeb"])
    for r, c, s in ((1, 11, 3), (11, 1, 3), (13, 11, 2), (2, 3, 2), (8, 13, 2)):
        m[r:r + s, c:c + s] = hexc("9fa8c0")
    t["moon"] = m
    t["metal"] = speckle("me", ["6f7686", "666d7d", "79808f"])
    b = speckle("bp", ["59606f", "525968", "616877"], 32)
    for r in range(3, 11, 2):
        b[r, 4:28] = hexc("2a2e38")
    b[[1, 30], 1] = b[[1, 30], 30] = hexc("a5acba")
    t["backpanel"] = b
    k = np.tile(hexc("f6f0dc"), (13, 29, 1))
    k[[0, 12]] = k[:, [0, 28]] = hexc("c8342e")
    write_text(k, "RENTED", 3, 4, "c8342e")
    t["sticker"] = k
    a = np.tile(hexc("ff3f7f"), (16, 16, 1))
    a[[0, 15]] = a[:, [0, 15]] = hexc("ffe14d")
    write_text(a, "AD", 1, 3, "ffffff", 2)
    t["ad"] = a
    for name, c in (("gold", "ffc62e"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
                    ("wax", "efe6cf"), ("red", "d8433b"), ("moonlid", "555e78"), ("moonhand", "9aa6c6"), ("mooneye", "fff2b8"),
                    ("cloud", "8fa3cf"), ("star", "dfe8ff"), ("firefly", "ffd36b"), ("sweat", "8fd6ff"),
                    ("screen", "7dff9a"), ("petal", "f4d35e"), ("blade", "5a9c40")):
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
SPECIAL = {"window": (5.0, .5, 0), "sun": (0, .6, 0), "bigsun": (7, .6, 0), "lantern": (16, .5, 0), "moon": (.30, .9, 0), "moonhand": (.30, .9, 0),
           "mooneye": (1.9, .5, 0), "star": (3.0, .5, 0), "firefly": (22, .5, 0), "gold": (.25, .3, .7), "ad": (.8, .5, 0),
           "metal": (0, .4, .5), "backpanel": (0, .5, .2), "flame": (28, .5, 0), "screen": (3, .5, 0), "sweat": (.6, .2, 0),
           "cloud": (.10, 1, 0), "sticker": (.25, .7, 0), "brightsun": (2.6, .6, 0)}
ALIAS = {"bigsun": "sun", "flame": "lantern", "brightsun": "sun"}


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
TOWER = (2, 27)                                             # south-west cell of the 7x7 shaft
DECK = 16.0                                                 # height of the tower deck
SUN_POS = (6.5, 30.0, 18.1)                                 # the real sun, 3 m, on the deck
MOON = (-22.0, 110.0, 47.0)


class Town:
    def __init__(self):
        self.v, self.props, self.lamps = {}, [], []
        self.r = random.Random(7)

    def fill(self, x0, x1, y0, y1, z0, z1, kind):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    self.v[x, y, z] = kind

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

    def house(self, x, y, w, d, h, wall, roof, door="S", chimney=True):
        """w x d footprint with its south-west cell at (x, y); gable roof whose ridge runs along Y."""
        x1, y1 = x + w - 1, y + d - 1
        for z in range(h):
            for i in range(x, x1 + 1):
                for j in range(y, y1 + 1):
                    edge_x, edge_y = i in (x, x1), j in (y, y1)
                    if not (edge_x or edge_y):
                        continue
                    k = "log" if edge_x and edge_y else "cobble" if z == 0 else wall
                    along = (j - y) if edge_x else (i - x)
                    if k == wall and z % 4 in (1, 2) and along % 3 == 2 and z % 4 == 2 - (z > 4):
                        k = "window"
                    self.v[i, j, z] = k
        layers = (w + 1) // 2 + 1
        for n in range(layers):
            a, b = x - 1 + n, x1 + 1 - n
            if a > b:
                break
            for j in range(y - 1, y1 + 2):
                for i in {a, b}:
                    self.v[i, j, h + n] = roof
                if j in (y, y1):
                    for i in range(a + 1, b):
                        self.v[i, j, h + n] = "window" if n == 1 and i == (a + b) // 2 else wall
        if chimney:
            for z in range(h, h + layers + 1):
                self.v[x + 1, y + d - 3, z] = "brick"
        fx, fy, dx, dy = {"S": (x + w // 2, y, 0, -1), "E": (x1, y + d // 2, 1, 0), "W": (x, y + d // 2, -1, 0)}[door]
        for z in (0, 1):
            self.v[fx, fy, z] = "spruce"
        c = (fx + .5 + dx * .52, fy + .5 + dy * .52)
        self.prop((c[0], c[1], .95), (.9 if dy else .1, .9 if dx else .1, 1.9), "rose")
        self.prop((c[0] + dx * .07 + (.3 if dy else 0), c[1] + dy * .07 + (.3 if dx else 0), .95), (.1, .1, .1), "gold")
        self.prop((c[0] + dx * .35, c[1] + dy * .35, .06), (1.2 if dy else .7, 1.2 if dx else .7, .12), "cobble")
        self.lantern(c[0] + dx * .2 + (.85 if dy else 0), c[1] + dy * .2 + (.85 if dx else 0), 2.1, 28)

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


def rental_sun(name, x, y, z, size=1.0, lit=True):
    """A sun cube on a repo chain, with the claw that holds it."""
    s = size / 2
    b = [((0, 0, s + .10), (.5 * size, .5 * size, .14), "metal", .02, None)]
    b += [((sx * (s + .05), 0, s * .55), (.08, .22, s * 1.0), "metal", .015, None) for sx in (-1, 1)]
    b += [((0, 0, s + .3 + k * .24), (.16 if k % 2 else .06, .06 if k % 2 else .16, .2), "metal", .015, None)
          for k in range(50)]
    claw = build_boxes(name + "_claw", b)
    cube = build_boxes(name, [((0, 0, 0), (size,) * 3, "brightsun" if lit else "metal", .04, "fit")])
    claw.parent = cube
    cube.location = (x, y, z)
    cube.visible_shadow = False
    return cube


def build_town():
    t = Town()
    r = t.r
    houses = [(-10, 5, 6, 7, 5, "oak", "roof_red", "E"), (3, 7, 6, 7, 6, "cream", "roof_blue", "W"),
              (11, 7, 7, 7, 5, "teal", "roof_red", "S"), (-9, 16, 6, 7, 7, "rose", "roof_blue", "E"),
              (4, 18, 6, 6, 5, "oak", "roof_green", "W"), (-8, 28, 6, 7, 5, "cream", "roof_red", "E"),
              (-19, 1, 6, 7, 6, "teal", "roof_green", "E"), (-19, 14, 6, 7, 5, "oak", "roof_blue", "E"),
              (13, 20, 6, 7, 6, "rose", "roof_green", "W"), (20, 6, 6, 7, 6, "oak", "roof_blue", "W"),
              (-17, -17, 6, 6, 5, "cream", "roof_green", "E"), (6, -14, 6, 6, 5, "rose", "roof_blue", "W")]
    # ground with hills around the town
    height = {}
    for x in range(-42, 43):
        for y in range(-44, 78):
            far = max(0, max(abs(x) - 26, y - 44, -24 - y))
            wave = 1.6 * math.sin(x * .23 + 1) * math.cos(y * .19) + 1.2 * math.sin((x + y) * .13)
            height[x, y] = max(0, min(9, int(far * .42 + (wave if far else 0))))
    road = lambda x, y: (abs(x) <= 1 and -20 < y < 26) or (-14 < x < 19 and y in (-3, -2)) or (12 <= x <= 14 and -2 < y < 7)
    for (x, y), h in height.items():
        low = min(height.get((x + dx, y + dy), h) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        for z in range(low, h + 1):
            t.v[x, y, z - 1] = "grass" if z == h else "dirt"
        if road(x, y):
            t.v[x, y, -1] = "path"
    for h in houses:
        t.house(*h)
    # sun tower
    tx, ty = TOWER
    for z in range(int(DECK) - 1):
        for i in range(7):
            for j in range(7):
                if i in (0, 6) or j in (0, 6):
                    slit = z % 5 == 3 and (i == 3 or j == 3) and (i, j) != (3, 0)
                    t.v[tx + i, ty + j, z] = "window" if slit else "darkbrick" if (i in (0, 6) and j in (0, 6)) else "brick"
    t.fill(tx - 2, tx + 8, ty - 2, ty + 8, int(DECK) - 1, int(DECK) - 1, "spruce")
    for y in (25, 26):
        del t.v[5, y, int(DECK) - 1]
    for i in range(tx - 2, tx + 9):
        t.v[i, ty - 2, int(DECK) - 2] = t.v[i, ty + 8, int(DECK) - 2] = "darkbrick"
    for z in range(0, int(DECK) * 3 + 2):                                    # ladder on the south face
        t.prop((5.5, 26.92, z / 3 + .1), (.7, .09, .09), "oak")
    for sx in (-.38, .38):
        t.prop((5.5 + sx, 26.92, DECK / 2), (.09, .1, DECK), "oak")
    for cx, cy in ((.2, 25.2), (10.8, 25.2), (.2, 35.8), (10.8, 35.8)):
        t.prop((cx, cy, DECK + .6), (.3, .3, 1.2), "log")
        t.lantern(cx, cy, DECK + 1.42, 14)
    t.prop((SUN_POS[0], SUN_POS[1], DECK + .25), (2.2, 2.2, .5), "darkbrick")
    # back of the sun: a cheap metal panel, like the back of a fridge
    sx, sy, sz = SUN_POS
    t.prop((sx, sy + 1.58, sz), (3.1, .16, 3.1), "backpanel", .03, "fit")
    t.prop((5.95, sy + 1.68, 17.5), (1.32, .03, .60), ["white"] * 3 + ["sticker"] + ["white"] * 2, .005, "fit")
    # trees, lamps, fences, small stuff
    taken = [(h[0] - 3, h[0] + h[2] + 2, h[1] - 3, h[1] + h[3] + 2) for h in houses] + [(-1, 12, 23, 38)]
    free = lambda x, y, m=0: not road(x, y) and all(not (a - m <= x <= b + m and c - m <= y <= d + m) for a, b, c, d in taken)
    stage = lambda x, y: (-12 < x < -3 and -11 < y < 5) or (8 < x < 18 and -7 < y < 7) or (-4 < x < 4 and -9 < y < 7)
    for x, y, k in ((-4, 13, "leaves_pink"), (10, 15, "leaves"), (-13, 11, "leaves"), (-3, 24, "leaves_pink"),
                    (19, 1, "leaves_pink"), (-13, 24, "leaves"), (18, 15, "leaves"), (-22, 10, "leaves")):
        t.tree(x, y, 0, k, 4 + (x % 2))
    for _ in range(900):
        x, y = r.randint(-40, 40), r.randint(-42, 76)
        if len(taken) > 175:
            break
        if (abs(x) > 24 or y > 42 or y < -16) and free(x, y):
            (t.spruce if r.random() < .7 else t.tree)(x, y, height[x, y])
            taken.append((x - 2, x + 2, y - 2, y + 2))
    for x, y, e, a in ((-2.5, 3.5, 60, 1), (2.6, 5.5, 60, -1), (-2.5, 14.5, 45, 1), (2.6, 16.5, 45, -1), (-9.3, -1.5, 0, 0),
                       (10.6, 4.2, 45, 1), (-2.5, 25, 45, 1), (-13.5, -4.5, 40, 1), (17.5, -.5, 40, -1), (2.6, -8.5, 40, -1),
                       (-2.5, -12.5, 40, 1)):
        t.lamp_post(x, y, e, a)
    for y in range(3, 7):
        for x in (15.9, 10.1):
            t.prop((x, y + .5, .5), (.2, .2, 1.0), "spruce")
            for z in (.45, .8):
                t.prop((x, y + 1, z), (.09, .9, .13), "spruce")
    for x, y, z, s in ((-3.3, 8.4, .4, .8), (-3.4, 7.4, .35, .7), (-3.3, 8.2, 1.05, .5), (15.2, 6.3, .4, .8),
                       (-5.2, 3.9, .4, .8), (-4.4, 4.2, .3, .6), (9.4, 27, 16.35, .7), (.9, 34.4, 16.4, .8), (1.7, 34.7, 16.3, .6)):
        t.prop((x, y, z), (s, s, s), "spruce", .03)
        t.prop((x, y, z), (s + .04, s * .16, s + .04), "log", .01)
    for _ in range(1500):
        x, y = r.uniform(-22, 24), r.uniform(-14, 27)
        cx, cy = math.floor(x), math.floor(y)
        if (cx, cy, 0) in t.v or road(cx, cy) or height.get((cx, cy), 1):
            continue
        if stage(x, y) and r.random() < .3:
            continue
        if r.random() < .8:
            for dx, dy in ((0, 0), (.1, .06), (-.07, .09)):
                hh = r.uniform(.14, .34)
                t.prop((x + dx, y + dy, hh / 2), (.05, .05, hh), "blade", .004)
        else:
            t.prop((x, y, .15), (.04, .04, .3), "blade", .004)
            t.prop((x, y, .33), (.17, .17, .1), r.choice(["petal", "red", "white", "leaves_pink"]), .01)

    solid = t.v
    boxes = []
    for (x, y, z), k in solid.items():
        near = [(x + dx, y + dy, z + dz) in solid for dx, dy, dz in
                ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))]
        if not all(near):                                       # skip blocks nobody can see
            boxes.append(((x + .5, y + .5, z + .5), (1, 1, 1), BLOCK.get(k, k), .014, "fit"))
    build_boxes("Town_blocks", boxes, jitter=.07)
    build_boxes("Town_props", t.props, jitter=.10)
    for i, (p, e) in enumerate(t.lamps):
        point_light(f"Lantern_{i:02d}", p, e, (1, .60, .26), .16)
    # other people's rented suns: most are paid, some were switched off
    for i, (x, y, z, lit) in enumerate(((-7, 8.5, 12.5, 1), (6.2, 10.5, 13.5, 1), (-6, 19.5, 15.5, 0), (-5, 31.5, 13, 1),
                                        (23, 9, 13.5, 1), (-16, 4.5, 13.5, 1), (-16, 17, 12.5, 0), (16, 23, 13.5, 1),
                                        (-9, -10, 12, 1), (9, -11, 12, 1))):
        rental_sun(f"Rental_{i}", x, y, z, 1.3, bool(lit))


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
        if -60 < cx < 25 and cy > 25:
            continue                                            # keep the moon clear
        for _ in range(6):
            clouds.append(((cx + r.uniform(-8, 8), cy + r.uniform(-4, 4), cz + r.uniform(-.8, .8)),
                           (r.randint(5, 11), r.randint(4, 7), r.choice((1.5, 2.5))), "cloud", .1, None))
    c = build_boxes("Clouds", clouds)
    keys(c, "location", 0, [(0, 0, "LINEAR"), (END, 7, "LINEAR")])
    d = bpy.data.lights.new("Moonlight", "SUN")
    d.energy, d.color, d.angle = .55, (.50, .66, 1), .05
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
        for c, pts in self.k.items():
            if c == "sq":
                for i in range(3):
                    keys(self.rig, 'pose.bones["Root"].scale', i,
                         [(f, self.size * (v if i == 1 else v ** -.5), e) for f, v, e in pts], "Root")
                continue
            for bone, path, idx, fn in CH[c]:
                keys(self.rig, f'pose.bones["{bone}"].{path}', idx, [(f, fn(v), e) for f, v, e in pts], bone)
        for c, v in DEFAULT.items():
            if c not in self.k:
                for bone, path, idx, fn in CH[c]:
                    keys(self.rig, f'pose.bones["{bone}"].{path}', idx, [(0, fn(v), "CONSTANT")], bone)
        for bone, idx, amp, per in (("Torso", 0, 1.3, 44), ("Head", 2, 1.7, 61), ("Arm.L", 2, 2.2, 47), ("Arm.R", 2, 2.2, 53)):
            fc = fcurve(self.rig, f'pose.bones["{bone}"].rotation_euler', idx, bone)
            if not len(fc.keyframe_points):
                fc.keyframe_points.insert(0, 0)
            m = fc.modifiers.new("FNGENERATOR")
            m.use_additive, m.amplitude = True, D(amp)
            m.phase_multiplier, m.phase_offset = 2 * math.pi / per, r.random() * 6


# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="6b3f22", brow="4a2a16", eye="2c6e6a", top="f2b632",
            trim="d9921f", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1)
LORD = dict(skin="d9a584", nose="c48f6e", hair="1d1a22", brow="1d1a22", eye="3a2a4a", top="5d3a86", trim="f0ead8",
            legs="3a2558", shoe="15131a", tie="ffc62e", hat="241a33")
GUS = dict(skin="d8b49c", nose="c99a80", hair="d9d6cf", brow="bdb8ae", eye="4a5a6a", top="4e7d62", trim="8fb59c",
           legs="8a8276", shoe="7a4b38", beard=1)


def cast_and_animate():
    milo = Actor("Minecraft_Rig", MILO, (0, 0), 28)
    lord = Actor("Minecraft_Rig_Landlord", LORD, (3.6, 1.2), -60, 1.08)
    gus = Actor("Minecraft_Rig_Neighbor", GUS, (13, 2), 0)

    # 1 | 0-58 | "In this town, the sun has to be rented." Coin in, daylight on.
    milo.put(0, armL=55, outL=6, turn=14, nod=6, mouth=.3, brow=.2)
    milo.to(3, 9, armL=92)
    milo.to(11, 15, armL=20, nod=-26, turn=-18)
    milo.to(16, 20, eyes=1.25, brow=.8, mouth=1.5, mouthw=1.1)
    milo.to(19, 24, yaw=4, armL=168, armR=168, outL=-16, outR=-16)
    milo.jump(20, 31, .5)
    milo.jump(37, 47, .35)
    milo.to(33, 37, nod=-4, turn=0)
    milo.to(50, 55, armL=15, armR=15, outL=10, outR=10)

    # 2 | 58-122 | "One coin gets you ten minutes, and tanning costs extra."
    milo.put(58, x=-.24, y=0, yaw=6, nod=-14, tilt=8, turn=0, eyes=.12, mouth=.5, mouthw=1.35, brow=.6, armL=0, armR=0,
             outL=8, outR=8, z=0, sq=1)
    milo.to(62, 74, "SINE", tilt=-8)
    milo.to(76, 90, "SINE", tilt=7)
    lord.put(58, x=2.6, y=.12, yaw=-16)
    lord.put(84, armR=0)
    lord.to(88, 95, x=.42, side=8, tilt=-6)
    lord.to(93, 99, armR=78, outR=4, mouth=.9, mouthw=1.3, brow=.7)
    milo.to(98, 102, eyes=1.3, nod=0, tilt=0, turn=42, look=.6, brow=1.0, mouth=.9, mouthw=.7)
    lord.shake(102, 112, "nod", 6)
    milo.to(110, 114, turn=-4, look=0, mouth=.25, mouthw=.9, brow=-.1, eyes=.75)

    # 3 | 122-186 | "Miss one payment, and they repo your daylight."
    milo.put(122, x=-.35, y=0, yaw=8, turn=0, nod=0, eyes=1, mouth=.4, mouthw=1, brow=.4, tilt=0)
    lord.put(122, x=-1.35, y=.5, yaw=22, side=0, tilt=0, armR=0, outR=6, mouth=.3, mouthw=1, brow=0, nod=0, turn=10)
    milo.to(125, 129, armL=35, armR=35, outL=-14, outR=-14, nod=24)          # pats his empty pockets
    milo.to(132, 135, outL=22, outR=22)
    milo.to(136, 139, outL=-14, outR=-14)
    milo.to(142, 146, outL=50, outR=50, nod=-4, turn=20, brow=1)
    lord.to(143, 148, armR=165, turn=18, mouth=.8, mouthw=1.4)              # whistles for the repo claw
    milo.to(150, 153, nod=-34, turn=0, eyes=1.35, mouth=1.9, mouthw=1.0)
    milo.to(153, 157, armL=172, armR=172, outL=-8, outR=-8)
    milo.jump(155, 169, .95, .78)
    lord.to(166, 170, armR=20)
    milo.to(171, 176, armL=8, armR=8, outL=4, outR=4, nod=26, lean=14, mouth=.4, eyes=.8, brow=.2, angry=16)
    lord.to(173, 177, turn=10, tilt=8)
    milo.to(178, 182, nod=2)

    # 4 | 186-264 | "My neighbor's on the free plan, so he gets a candle. With ads."
    gus.put(186, nod=-28, turn=6, mouth=.3, eyes=1)
    gus.to(188, 193, armL=70, armR=70, outL=-10, outR=-10, nod=-30)          # warms his hands
    gus.to(208, 212, nod=0, turn=0, mouth=.9, mouthw=1.3, brow=.6)
    gus.to(214, 218, armL=95, outL=12)
    gus.to(226, 231, nod=-22, armL=60, mouth=.4, mouthw=1)
    gus.to(243, 246, nod=0, turn=-44, look=-.5, eyes=1.35, brow=1.1, mouth=1.2, armL=20, armR=20)
    gus.jump(244, 251, .16, .9)
    gus.to(254, 258, turn=0, look=0, eyes=.55, brow=-.2, mouth=.2, mouthw=.8)

    # 5 | 264-346 | "Then I paid four minutes late, so the landlord took my shadow."
    milo.put(262, x=-7.75, y=-2, yaw=50, lean=0, angry=0, nod=0, turn=10, armL=0, armR=0, outL=5, outR=5, mouth=.5,
             eyes=1, brow=.6)
    lord.put(262, x=-5.95, y=-2, yaw=-48, turn=-8, tilt=0, armR=0, outR=5, armL=0, mouth=.3, mouthw=1, nod=0)
    milo.to(266, 270, armL=88)                                               # offers the coin
    milo.jump(272, 279, .14, .92)
    lord.to(274, 278, armL=80, outL=-34, nod=22, turn=8)                     # checks his watch
    lord.to(286, 289, nod=0, turn=-10, brow=.4)
    lord.shake(290, 299, "turn", 16)
    lord.to(300, 306, armL=52, outL=0, armR=52, lean=42, nod=-18, legL=22, legR=-14, mouth=.8, mouthw=1.4)
    milo.to(301, 305, armL=20, nod=26, turn=18, eyes=1.3, mouth=1.0)
    lord.to(308, 340, "SINE", x=-6.35)
    for i, f in enumerate(range(308, 338, 6)):
        lord.to(f, f + 5, "SINE", armL=74 if i % 2 else 40, armR=40 if i % 2 else 74, legL=-16 if i % 2 else 22,
                legR=22 if i % 2 else -16)
    milo.jump(318, 327, .30)
    milo.to(319, 323, armL=60, armR=60, outL=60, outR=60, mouth=1.8, brow=1.1)
    milo.shake(330, 344, "turn", 12)

    # 6 | 346-414 | "Bro rolled it up like a yoga mat." (scream)
    milo.put(346, x=-7.95, y=-2, yaw=6, turn=0, nod=30, armL=5, armR=5, outL=10, outR=10, mouth=.4, eyes=1.1, brow=.5)
    lord.put(346, x=-7.0, y=-.9, lean=0, nod=0, turn=0, legL=0, legR=0, armL=0, armR=0, outL=5, outR=5, mouth=.4, mouthw=1)
    lord.walk(347, 401, -6.35, 3.4, bounce=.13)
    milo.to(350, 354, legL=38, outL=32)                                      # checks under his foot
    milo.to(360, 363, legL=0, legR=38, outL=10, outR=32)
    milo.to(368, 371, legR=0, outR=10, nod=0, turn=48)
    milo.to(378, 382, turn=0, nod=0, eyes=.7, brow=-.2, mouth=.2)
    milo.to(387, 391, eyes=1.45, brow=1.3, mouth=2.3, mouthw=1.15, armL=165, armR=165, outL=-22, outR=-22, nod=-8)
    milo.shake(391, 412, "tilt", 7)
    milo.jump(394, 402, .10, .93)
    lord.to(403, 407, turn=-70)

    # 7 | 414-486 | "So last night, I climbed up to steal the whole sun."
    milo.put(414, x=5.5, y=26.50, z=8.0, yaw=180, nod=-22, turn=0, tilt=0, mouth=.3, mouthw=1, eyes=1, brow=.2, sq=1,
             armL=150, armR=95, outL=0, outR=0, legL=20, legR=60)
    for i, f in enumerate(range(415, 484, 8)):
        if 443 <= f < 459:                                                   # stops, checks nobody is watching
            continue
        odd = i % 2
        milo.to(f, f + 6, "SINE", armL=95 if odd else 158, armR=158 if odd else 95, legL=62 if odd else 14,
                legR=14 if odd else 62, z=milo.value("z") + .62, side=5 if odd else -5)
    milo.to(441, 445, turn=-78, nod=4, eyes=1.3, look=-.5, brow=.7)
    milo.to(451, 454, look=.3, eyes=.8)
    milo.to(457, 461, turn=-72, nod=-16, look=.4, eyes=1.2, mouth=.9, mouthw=1.3)

    # 8 | 486-562 | "But there's a sticker on the back. It says rented."
    milo.put(486, x=8.7, y=32.75, z=DECK, yaw=-128, turn=20, nod=0, armL=0, armR=0, outL=5, outR=5, legL=0, legR=0, side=0,
             mouth=.4, mouthw=1, eyes=1, brow=.3)
    milo.walk(487, 505, 7.14, 32.75, turn=False)
    milo.to(506, 510, turn=10, nod=4, look=.6)
    milo.to(512, 517, lean=13, eyes=.55, brow=-.2, mouth=.2)                 # squints at it
    milo.to(520, 525, armL=40, outL=48)
    milo.to(537, 540, eyes=1.45, brow=1.2, mouth=1.5, lean=-8)
    milo.jump(538, 546, .14, .9)
    milo.to(547, 551, turn=-40, look=0, nod=2, mouth=.8, mouthw=.7)

    # 9 | 562-622 | "Turns out he's four billion years behind on rent."
    milo.put(562, x=1.28, y=30.3, z=DECK, yaw=-10, turn=30, nod=0, lean=0, armR=0, outR=5, armL=0, outL=5, mouth=.3, mouthw=.9, eyes=1, brow=.4)
    lord.put(562, x=2.36, y=30.5, z=DECK, yaw=-28, turn=0, armL=0, armR=0, outL=5, outR=5, nod=0)
    lord.jump(565, 573, .3)
    lord.to(568, 572, armL=60, armR=60, outL=62, outR=62, mouth=1.0, mouthw=1.4, brow=.8)   # guilty shrug
    lord.to(580, 584, glasses=3.1, eyes=1.35, brow=1.2)                     # glasses jump up
    lord.to(586, 590, turn=-28, look=-.6, mouth=.5, mouthw=.8)
    milo.to(590, 593, turn=50, eyes=.6, brow=-.3)
    lord.to(596, 600, turn=6, look=0, armL=140, armR=140, outL=-30, outR=-30, mouth=1.7, mouthw=1.1)
    lord.to(597, 603, "QUART", hat=.55, hatspin=200)                         # hat pops
    lord.to(604, 611, "BOUNCE", hat=0, hatspin=360)
    milo.to(606, 609, turn=8, look=0, mouth=.2)
    lord.shake(606, 620, "turn", 7)

    # 10 | 622-670 | "Anyway, the owner just..." (the moon opens its eyes behind them)
    milo.put(622, x=1.05, y=30.4, yaw=12, turn=0, nod=0, mouth=.5, mouthw=1, eyes=.8, brow=0, armL=0, armR=0)
    lord.put(622, x=2.55, y=30.4, yaw=8, turn=-16, nod=0, armL=20, armR=20, outL=8, outR=8, mouth=.6, glasses=3.1, eyes=1)
    milo.to(626, 631, armL=70, outL=45, mouth=.9, mouthw=1.2)
    milo.to(642, 645, eyes=1.4, brow=1.0, mouth=.4, armL=5, outL=5)
    lord.to(644, 647, eyes=1.45, brow=1.2, mouth=.4, turn=0)
    milo.to(649, 652, turn=48)
    lord.to(650, 653, turn=-52)
    milo.to(657, 660, turn=0, mouth=2.2, mouthw=1.1, armL=160, armR=160, outL=-20, outR=-20)
    lord.to(658, 661, turn=0, mouth=2.0, mouthw=1.1, armL=165, armR=165, outL=-20, outR=-20)
    milo.jump(660, 667, .22)
    lord.jump(661, 668, .22)

    # 11 | 670-720 | "...woke up." They blame each other; the moon wants its money.
    milo.put(671, x=.05, y=30.6, z=DECK, sq=1, yaw=160, turn=0, nod=-14, armL=5, armR=5, outL=5, outR=5)
    lord.put(671, x=1.95, y=30.6, z=DECK, sq=1, yaw=172, turn=0, nod=-14, armL=5, armR=5, outL=5, outR=5)
    lord.to(688, 692, turn=54, nod=0, armL=70, outL=72, mouth=1.2)           # "him!"
    milo.to(693, 697, turn=-54, nod=0, armR=70, outR=72, mouth=1.4)          # "HIM!"
    lord.jump(698, 705, .16)
    milo.jump(700, 707, .16)

    # townsfolk in the background
    shirts = ("c2574f", "4f86c2", "7fae52", "d58a3c", "a96bb5", "4aa39a")
    hairs = ("2b2320", "a5672f", "c9a45a", "5a3a28", "7c2f26", "3a3f55")
    extras = []
    for i, (p, stops) in enumerate((((-1.6, 9.5), ((0, 90, -1.4, 15), (100, 186, 1.2, 9))),
                                    ((1.7, 13), ((0, 70, 1.4, 7.5), (78, 180, -1.2, 14.5))),
                                    ((-5.0, 3.3), ((262, 330, -8.9, 3.4), (346, 410, -5.2, 3.6))),
                                    ((15.6, 3.2), ((186, 260, 14.3, 4.9),)),
                                    ((-1.4, 20), ((10, 120, 1.2, 12),)), ((9, 0), ((0, 260, 9.2, 3), (264, 340, -3, -1.0)))) ):
        look = dict(MILO, top=shirts[i], trim=shirts[i], hair=hairs[i], brow=hairs[i], hood=0, pocket=0, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        e = Actor(f"Minecraft_Rig_Town{i}", look, p, 0, .96 + .03 * (i % 3))
        for f0, f1, x, y in stops:
            e.walk(f0, f1, x, y, step=8)
        extras.append(e)
    for a in (milo, lord, gus, *extras):
        a.bake()
    # the landlord owns Milo's shadow from frame 308 on: Milo really has none after that
    fc = keys(milo.body, "visible_shadow", 0, [(0, 1, "CONSTANT"), (264, 0, "CONSTANT")])
    return {"milo": milo, "lord": lord, "gus": gus}


# ------------------------------------------------------------------------------------------ props, particles, moon
def emission_socket(mat):
    return 'nodes["Principled BSDF"].inputs["Emission Strength"].default_value'


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    # Milo's coin meter
    meter = build_boxes("Coin_meter", [((1.0, -.2, .5), (.16, .16, 1.0), "metal", .015, None),
                               ((1.0, -.2, .05), (.4, .4, .1), "darkbrick", .015, None),
                               ((1.0, -.2, 1.2), (.44, .32, .5), "roof_blue", .02, None),
                               ((1.0, -.37, 1.30), (.28, .03, .14), "screen", .004, None),
                               ((1.0, -.37, 1.10), (.05, .03, .14), "black", .004, None),
                               ((1.0, -.2, 1.48), (.5, .38, .07), "gold", .015, None)])
    keys(meter, "location", 0, [(0, 0, C), (58, 1.5, C), (122, 0, C)])           # out of the way of the close-up
    coin = build_boxes("Coin", [((0, 0, 0), (.20, .05, .20), "gold", .012, None), ((0, 0, 0), (.10, .07, .10), "gold", .01, None)])
    keyvec(coin, "location", [(0, (.62, -.72, 1.32), "QUAD"), (6, (.86, -.62, 1.62), "QUAD"), (11, (1.0, -.40, 1.10), C),
                              (12, (0, 0, -5), C), (268, (-7.06, -2.45, 1.45), C), (300, (0, 0, -5), C)])
    keys(coin, "rotation_euler", 2, [(0, 0, L), (11, 9, C)])
    # Milo's rented sun + its light
    sun = rental_sun("Milo_sun", 0, .5, 3.35, 1.0)
    m = MATS["sun"].copy()
    m.name = "Milo_sun_mat"
    bs = m.node_tree.nodes["Principled BSDF"]
    m.node_tree.links.remove(bs.inputs["Base Color"].links[0])
    bs.inputs["Base Color"].default_value = (.10, .07, .05, 1)              # looks switched off until the coin drops
    sun.data.materials[0] = m
    lamp = point_light("Milo_sun_light", (0, .5, 3.35), 0, (1, .74, .38), .5)
    on = [(0, 0, C), (16, 1, C), (17, .15, C), (19, 1.3, L), (26, 1, C), (161, .2, C), (163, .9, C), (165, .1, C), (166, .5, C),
          (168, 0, C)]
    keys(m.node_tree, emission_socket(m), 0, [(f, v * 2.6 + .01, i) for f, v, i in on])
    keys(lamp.data, "energy", 0, [(f, v * 330, i) for f, v, i in on])
    rise = [(0, 3.35, C), (146, 3.35, L), (148, 3.25, L), (150, 3.42, L), (152, 3.25, "QUART"), (157, 4.1, "SINE"), (180, 15, C)]
    for ob in (sun, lamp):
        keys(ob, "location", 2, rise)
        keys(ob, "location", 0, [(0, 0, C), (58, .1, C), (150, .1, L), (154, .25, L), (160, .0, L), (170, .3, C)])
    # the neighbour's candle on a bracket, and the ad
    x, y = 13, 1.55
    build_boxes("Candle", [((x, y, 2.55), (.13, .13, .34), "wax", .01, None), ((x, y, 2.35), (.36, .36, .05), "metal", .01, None),
                           ((x, y, 5.3), (.03, .03, 5.3), "black", .003, None)])
    fl = build_boxes("Candle_flame", [((0, 0, .06), (.08, .08, .14), "flame", .01, "fit")])
    fl.location = (x, y, 2.74)
    r = random.Random(5)
    flick = [(f, r.uniform(.8, 1.25), L) for f in range(180, 268, 3)]
    keys(fl, "scale", 2, flick)
    cl = point_light("Candle_light", (x, y - .12, 2.72), 12, (1, .58, .22), .05)
    keys(cl.data, "energy", 0, [(f, v * 13, i) for f, v, i in flick])
    ad = build_boxes("Ad_sign", [((0, 0, 0), (.62, .09, .62), ["black"] * 2 + ["ad"] + ["black"] * 3, .02, "fit"),
                                 ((-.25, 0, 3), (.03, .03, 5.3), "black", .003, None), ((.25, 0, 3), (.03, .03, 5.3), "black", .003, None)])
    ad.location = (12.40, 1.75, 6)
    keys(ad, "location", 2, [(0, 6, C), (237, 6, "BOUNCE"), (247, 2.02, C)])
    keys(ad, "rotation_euler", 1, [(0, 0, C), (243, .30, L), (247, -.22, L), (251, .14, L), (255, -.08, L), (260, .03, L), (264, 0, C)])
    al = point_light("Ad_light", (12.40, 1.35, 2.0), 0, (1, .3, .55), .2)
    blink = [(0, 0, C)] + [(f, 9 if k % 2 == 0 else 3.5, C) for k, f in enumerate(range(243, 264, 5))] + [(264, 0, C)]
    keys(al.data, "energy", 0, blink)
    # Milo's shadow: strips from his feet (x = -7.5) out to its head, rolled up from the head end
    lay = point_light("Shadow_lantern", (-9.25, -1.95, 3.0), 110, (1, .62, .28), .12)
    x0, step = -7.62, .085
    for i in range(16):                                        # 16 strips of 2 px = a short, wide shadow
        w = .45 if i < 6 else .9 if i < 12 else .45            # legs, torso with arms, head
        if i < 6:
            bx = [((0, s * .125, 0), (step, .2, .012), "shadow", .001, None) for s in (-1, 1)]
        else:
            bx = [((0, 0, 0), (step, w, .012), "shadow", .001, None)]
        ob = build_boxes(f"Shadow_{i:02d}", bx)
        ob.location = (x0 + i * step, -2, .012)
        gone = 340 - round(i * 32 / 16)
        keys(ob, "scale", 0, [(0, 0, C), (264, 1, C), (gone, 0, C)])
    roll = build_boxes("Shadow_roll", [((0, 0, 0), (.26, .92, .26), "shadow", .03, None), ((0, 0, 0), (.18, .95, .18), "black", .02, None)])
    keys(roll, "location", 0, [(0, x0 + 16 * step, C), (308, x0 + 16 * step, L), (340, x0, C)])
    keys(roll, "location", 1, [(0, -2, C)])
    keys(roll, "location", 2, [(0, .06, C), (308, .05, L), (340, .16, C)])
    keys(roll, "rotation_euler", 1, [(0, 0, C), (308, 0, L), (340, -9.4, C)])
    for a in (0, 2):
        keys(roll, "scale", a, [(0, 0, C), (307, .25, L), (340, 1.15, C), (346, 0, C)])
    carry = build_boxes("Shadow_carried", [((0, 0, 0), (.27, 1.0, .27), "shadow", .03, None), ((0, 0, 0), (.18, 1.03, .18), "black", .02, None)])
    con = carry.constraints.new("COPY_TRANSFORMS")
    con.target, con.subtarget = cast["lord"].rig, "Torso"
    con.mix_mode = "BEFORE_FULL"
    carry.location = (-.62, .42, 0)                            # bone space: x side, y up, z front
    carry.rotation_euler = (math.radians(90), 0, 0)
    carry.hide_render = True
    keys(carry, "hide_render", 0, [(0, 1, C), (346, 0, C), (414, 1, C)])
    # the real sun
    big = build_boxes("The_Sun", [((0, 0, 0), (3, 3, 3), "bigsun", .08, "fit")])
    big.location, big.visible_shadow = SUN_POS, False
    bl = point_light("The_Sun_light", SUN_POS, 1500, (1, .70, .34), 1.0)
    off = [(0, 1, C), (703, .3, C), (705, 1, C), (707, .2, C), (709, .7, C), (711, 0, C)]
    keys(MATS["bigsun"].node_tree, emission_socket(None), 0, [(f, 2.8 * v + .02, i) for f, v, i in off])
    keys(bl.data, "energy", 0, [(f, 1500 * v, i) for f, v, i in off])
    # little lamp so the sticker can be read
    point_light("Sticker_light", (6.2, 34.6, 18.6), 42, (1, .82, .62), .3)
    # sweat
    for i in range(6):
        s = build_boxes(f"Sweat_{i}", [((0, 0, 0), (.055, .055, .09), "sweat", .006, None)])
        f = 584 + i * 6
        a = (2.36 + (.24 if i % 2 else -.24), 30.15, 17.85)
        b = (a[0] + (.35 if i % 2 else -.35), 30.05, 18.05)
        c = (b[0] + (.15 if i % 2 else -.15), 30.0, 17.1)
        keyvec(s, "location", [(0, (0, 0, -5), C), (f, a, L), (f + 4, b, L), (f + 11, c, C), (f + 12, (0, 0, -5), C)])


def build_moon():
    C = "CONSTANT"
    mx, my, mz = MOON
    piv = bpy.data.objects.new("Moon", None)
    bpy.context.scene.collection.objects.link(piv)
    piv.location = MOON
    piv.rotation_euler = (0, 0, math.radians(15))               # faces the tower

    def part(name, boxes):
        o = build_boxes(name, boxes)
        o.parent = piv
        return o

    part("Moon_body", [((0, 0, 0), (30, 30, 30), "moon", .5, "fit")])
    opens = [(0, .02, C), (640, .02, "SINE"), (645, .3, C), (649, .3, "BACK"), (654, 1, C), (676, 1, "SINE"), (680, .62, C)]
    for s in (-1, 1):
        lid = part(f"Moon_lid_{s}", [((s * 6.5, -15.2, 2), (6.4, .8, 1.0), "moonlid", .1, None),
                                     ((s * 9.2, -15.2, 2.9), (1.0, .8, 1.0), "moonlid", .1, None)])
        for a in range(3):
            keys(lid, "scale", a, [(0, 1, C), (641, 0, C)])
        eye = part(f"Moon_eye_{s}", [((0, 0, 0), (6.6, .8, 6.6), "mooneye", .1, None),
                                     ((-1.0, -.5, -.6), (2.6, .6, 3.6), "black", .1, None)])
        eye.location = (s * 6.5, -15.2, 2)
        keys(eye, "scale", 2, opens)
        keys(eye, "location", 0, [(0, s * 6.5, C)])
        brow = part(f"Moon_brow_{s}", [((0, 0, 0), (8, 1.4, 1.7), "moonlid", .1, None)])
        brow.location = (s * 6.5, -15.6, 7.6)
        keys(brow, "location", 2, [(0, 7.6, C), (649, 7.6, "BACK"), (654, 9, C), (676, 9, "BACK"), (681, 6.2, C)])
        keys(brow, "rotation_euler", 1, [(0, 0, C), (676, 0, "BACK"), (681, s * -.30, C)])
    mouth = part("Moon_mouth", [((0, 0, 0), (7, .8, 1.5), "moonlid", .1, None)])
    mouth.location = (0, -15.2, -6.5)
    keys(mouth, "scale", 0, [(0, .45, C), (676, .45, "BACK"), (681, 1.2, C)])
    # open hand: "pay up"
    hand = part("Moon_hand", [((0, 0, 0), (9, 7, 2.6), "moonhand", .3, None), ((5.4, 1, 1.4), (2.2, 3, 2.2), "moonhand", .3, None)]
                + [((-3.3 + k * 2.3, -5.2, .3), (1.8, 5, 2.0), "moonhand", .3, None) for k in range(4)])
    keyvec(hand, "location", [(0, (8, -30, -48), C), (682, (8, -30, -48), "BACK"), (691, (8, -30, -15), C)])
    curl = [(0, -62)] + [(f, -62 if i % 2 else -20) for i, f in enumerate(range(695, 720, 4))]          # "give it here"
    keys(hand, "rotation_euler", 0, [(0, D(-62), C), (691, D(-62), "SINE")] + [(f, D(v), "SINE") for f, v in curl[1:]])
    d = bpy.data.lights.new("Moon_stare", "SPOT")
    d.color, d.spot_size, d.shadow_soft_size = (.80, .88, 1), .35, 2
    o = bpy.data.objects.new("Moon_stare", d)
    o.location = (-13, 78, 40)
    o.rotation_euler = (Vector((2, 30.5, 17)) - o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    keys(d, "energy", 0, [(0, 0, C), (649, 0, "LINEAR"), (654, 60000, C)])


def build_particles():
    r = random.Random(11)
    zones = [((-3, 3, -3, 12, .4, 5), 55), ((-10, -4, -5, 4, .3, 4), 32), ((10, 16, -1, 6, .3, 4), 26),
             ((0, 10, 25, 36, 16.3, 20), 42), ((2, 9, 20, 26, 7, 16), 20)]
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
            p = (r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(z0, z1))
            for a in range(3):
                fc = keys(ob, "location", a, [(0, p[a], "LINEAR"), (END, p[a] + (1.6 if a == 2 else r.uniform(-1, 1)), "LINEAR")])
                m = fc.modifiers.new("NOISE")
                m.scale, m.strength, m.phase = r.uniform(26, 48), .7, r.random() * 100
    leaf = None
    for _ in range(70):
        if leaf is None:
            ob = build_boxes("Leaf", [((0, 0, 0), (.09, .09, .02), "leaves_pink", .003, None)])
            leaf = ob.data
        else:
            ob = bpy.data.objects.new("Leaf", leaf)
            bpy.context.scene.collection.objects.link(ob)
        x, y, per, ph = r.uniform(-11, 16), r.uniform(-4, 16), r.randint(110, 190), r.randint(0, 150)
        pts = []
        for f in range(-ph, END, per):
            pts += [(f, 6.5, "LINEAR"), (f + per - 1, .05, "CONSTANT")]
        keys(ob, "location", 2, pts)
        for a, v in ((0, x), (1, y)):
            m = keys(ob, "location", a, [(0, v, "CONSTANT")]).modifiers.new("NOISE")
            m.scale, m.strength, m.phase = 40, 1.6, r.random() * 90
        for a in range(3):
            keys(ob, "rotation_euler", a, [(0, 0, "LINEAR"), (END, r.uniform(-22, 22), "LINEAR")])


# ------------------------------------------------------------------------------------------------------- cameras
# start, camera A>B, target A>B, lens, f-stop, focus (actor or point), fill light (position, watts), faces to protect
SHOTS = [
    dict(f=0, cam=((.7, -6.2, 1.25), (.45, -4.9, 1.35)), at=((.2, 0, 1.95), (.2, 0, 2.05)), lens=32, fs=2.8, focus="milo",
         fill=((-2.2, -4.0, 2.6), 30), who=("milo",)),
    dict(f=58, cam=((-.1, -2.6, 1.66), (.14, -3.15, 1.70)), at=((-.16, 0, 1.60), (.09, 0, 1.66)), lens=38, fs=2.0, focus="milo",
         fill=((-1.4, -2.8, 2.2), 20), who=("milo", "lord@100")),
    dict(f=122, cam=((-.5, -5.6, .55), (-.1, -5.1, .6)), at=((-.45, 0, 1.75), (-.45, 0, 1.95)), lens=29, fs=2.8, focus="milo",
         fill=((-2.4, -3.4, 2.4), 32), who=("milo", "lord")),
    dict(f=186, cam=((13.35, -3.1, 1.75), (12.85, -.95, 1.72)), at=((12.9, 2, 1.85), (12.72, 2, 1.74)), lens=34, fs=2.0,
         focus="gus", fill=((14.6, -1.2, 2.4), 16), who=("gus",)),
    dict(f=264, cam=((-6.45, -7.6, 2.7), (-6.9, -6.7, 2.45)), at=((-6.81, -2, 1.0), (-7.08, -2, .95)), lens=32, fs=2.8,
         focus="milo", fill=((-5.0, -5.6, 3.2), 30), who=("milo", "lord")),
    dict(f=346, cam=((-7.3, -5.3, 1.5), (-7.62, -4.15, 1.62)), at=((-7.55, -2, 1.45), (-7.80, -2, 1.60)), lens=33, fs=1.8,
         focus="milo", fill=((-6.2, -4.4, 2.3), 22), who=("milo",)),
    dict(f=414, cam=((9.6, 23.6, 10.3), (8.6, 23.5, 13.4)), at=((5.45, 26.4, 10.1), (5.45, 26.4, 13.4)), lens=34, fs=2.8,
         focus="milo", fill=((8.4, 24.2, 14.0), 45), who=("milo",)),
    dict(f=486, cam=((6.9, 37.6, 17.9), (6.45, 36.7, 17.65)), at=((6.52, 32, 17.45), (6.58, 32, 17.48)), lens=33, fs=2.8,
         focus="milo", fill=((8.2, 35.6, 18.6), 26), who=("milo@508",)),
    dict(f=562, cam=((.15, 25.7, 17.0), (.45, 26.9, 17.3)), at=((1.72, 30.4, 17.45), (1.74, 30.4, 17.55)), lens=33, fs=2.4,
         focus="lord", fill=((.4, 27.2, 18.6), 38), who=("milo", "lord")),
    dict(f=622, cam=((3.35, 24.0, 16.7), (3.2, 24.6, 16.8)), at=((1.75, 30.4, 18.6), (1.75, 30.4, 18.75)), lens=30, fs=4.0,
         focus="milo", fill=((3.6, 27.4, 17.6), 34), who=("milo", "lord")),
    dict(f=670, cam=((4.2, 19.5, 17.2), (4.0, 20.4, 17.2)), at=((-1.9, 40.4, 22.4), (-1.9, 40.4, 22.4)), lens=36, fs=8.0,
         focus=MOON, fill=((3.6, 27.4, 18.4), 14), who=()),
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
        c = cam.constraints.new("TRACK_TO")
        c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
        cd.dof.use_dof, cd.dof.aperture_fstop = True, s["fs"]
        if isinstance(s["focus"], str):
            cd.dof.focus_object, cd.dof.focus_subtarget = cast[s["focus"]].rig, "Head"
        else:
            cd.dof.focus_distance = 85
        sc.timeline_markers.new(f"Shot {i + 1}", frame=f0).camera = cam
        if i == 0:
            sc.camera = cam
        p, e = s["fill"]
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
                if hit and (loc - mid).length > .5 and not ob.name.startswith(("Firefly", "Leaf")):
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
    sc.view_settings.exposure = .55
    # glow on bright things
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl, gl, co = (nt.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
    gl.glare_type, gl.quality, gl.threshold, gl.size, gl.mix = "FOG_GLOW", "HIGH", 1.4, 7, -.35
    nt.links.new(rl.outputs["Image"], gl.inputs[0])
    nt.links.new(gl.outputs[0], co.inputs[0])
    mp4_settings(sc, out / "in_this_town_sun_rental.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_sun_rental.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_sun_rental.blend"))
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
