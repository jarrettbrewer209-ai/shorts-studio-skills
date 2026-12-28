"""In This Town: "Every time you lie, you get taller" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, a city at noon).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_taller.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 1420             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.60  In this town, every time you lie, you get taller.
    03.10-05.40  I texted "on my way." I was still in bed.
    05.60-08.10  Dave told a girl he's six foot. Now he is.
    08.40-10.20  Then he told her he's rich.
    10.60-13.10  Grandma said she loves my beard. Twelve feet. That one hurt.
    13.40-15.30  So everybody got honest. Way too honest.
    15.60-17.60  The baker told me the bread is from March.
    17.85-20.10  My boss said he doesn't know what we do here either.
    20.40-22.60  And our basketball team? All car salesmen.
    22.90-25.60  Jax got dumped and said "I'm fine." We never found the top of him.
    25.90-28.80  Then all our phones updated. And everybody clicked "I have read the terms."
    29.60-31.00  Nobody read the terms.
    31.40-33.90  And from up there, I saw two towers I never noticed before.
    34.20-35.80  They had shoelaces.
    36.30-38.60  That's not a building. That's the mayor.
    38.90-41.10  He said "trust me." And he got even taller.
    41.40-43.60  But then I told the truth by accident. And I shrank.
    43.90-46.10  So I told them everything. I ate Grandma's pie.
    46.40-48.30  I've never washed my pillowcase.
    48.60-50.50  I cried at a car commercial.
    50.90-53.30  And it worked. Everybody's back to normal.
    53.60-55.80  And that story is one hundred percent true.
    56.40-57.60  ...Okay. Ninety.
    57.90-59.00  What did YOU lie about?
    59.20-59.80  Coo.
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
    p = argparse.ArgumentParser(prog="in_this_town_taller.py", description="Build and render the short.")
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
    t["asphalt"] = speckle("as", ["4b4e57", "52555f", "464952", "585b64"])
    t["concrete"] = speckle("co", ["a9a9a6", "b3b3af", "9f9f9d"])
    t["concrete"][[0, 15]] *= .82
    t["concrete"][:, [0, 15]] *= .82
    t["stone"] = speckle("st", ["b9b4a8", "c4bfb2", "aca79b"])
    for name, a, b in (("brickred", "a5523f", "7c3a2e"), ("creamstone", "d6c49c", "b09f7a"), ("bluestone", "6f88a8", "566d8c")):
        m = hexc(a) * (0.9 + 0.2 * rng(name).random((16, 16, 1)))
        m[3::4] = hexc(b)
        for row in range(4):
            m[row * 4:row * 4 + 3, (row * 4 + 3) % 8::8] = hexc(b)
        t[name] = m
    for name, a, b, c in (("glass", "7fb4dc", "a9d4f0", "e8e4da"), ("glass2", "5d8db8", "86b4d8", "4a4f5c")):
        m = np.tile(hexc(a), (16, 16, 1)) * (0.92 + 0.08 * rng(name).random((16, 16, 1)))
        for q in range(16):
            m[q, max(0, 11 - q):max(0, 14 - q)] = hexc(b)
        m[[0, 1, 14, 15]] = m[:, [0, 1, 14, 15]] = hexc(c)
        m[7:9] = hexc(c)
        t[name] = m
    t["metal"] = speckle("me", ["6f7686", "666d7d", "79808f"])
    for name, c in (("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
                    ("wax", "efe6cf"), ("red", "d8433b"), ("cloud", "ffffff"), ("pinknose", "e8a0a0"), ("firefly", "fff6d8"), ("bread", "c98a45"), ("carrot", "ff7a22"), ("steam", "e8eef8"), ("petal", "f4d35e"), ("blade", "5a9c40"), ("halo", "ffe28a"), ("tear", "a8dcf4"), ("metalb", "2f333f"), ("pigeon", "9aa3b5"), ("pigeond", "717b90"), ("neck", "3f8f7c"), ("hoodie", "f47a1c"),
                    ("jaxgreen", "4fa36b"), ("lilac", "a96bb5"), ("beard", "5e3519"), ("blond", "e3c25a"), ("yellow", "f2b21c"), ("green", "3f8f5f"), ("paint", "eceae2"), ("sausage", "b8452e"),
                    ("cardboard", "b98a55"), ("bluebill", "2f6fb8"), ("glassd", "22324a"), ("headlight", "fff0c0"), ("litred", "ff1206"), ("lityellow", "ffa200"),
                    ("litgreen", "0ce850"), ("litpurple", "b80cf0")):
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
           "halo": (1.2, .5, 0), "glass": (.04, .12, .1), "glass2": (.04, .12, .1), "glassd": (0, .1, .2), "headlight": (.6, .4, 0), "tear": (.1, .2, 0),
           "litred": (1.0, .4, 0), "lityellow": (1.0, .4, 0), "litgreen": (.9, .4, 0), "litpurple": (1.0, .4, 0), "metalb": (0, .45, .3), "yellow": (0, .4, 0),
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


# --------------------------------------------------------------------------------------------- the city (1 block = 1 m)
def tower(b, x0, y0, w, d, h, wall, win="glass", floor=3, seed=0):
    """A hollow block tower. x0, y0 = front left corner; windows on every side, a parapet on top."""
    r = random.Random(seed)
    for i in range(w):
        for j in range(d):
            if not (i in (0, w - 1) or j in (0, d - 1)):
                continue
            for k in range(h):
                n = i if j in (0, d - 1) else j
                last = (w if j in (0, d - 1) else d) - 1
                m = win if k > 3 and k < h - 1 and (k - 4) % floor < floor - 1 and n % 3 and n < last else wall
                b.append(((x0 + i + .5, y0 + j + .5, k + .5), (1, 1, 1), m, .014, "fit"))
    b.append(((x0 + w / 2, y0 + d / 2, h - .3), (w - 1, d - 1, .4), "concrete", .02, None))
    b.append(((x0 + w / 2, y0 - .05, h + .1), (w + .3, .5, .35), "stone", .03, None))
    b.append(((x0 + w / 2, y0 - .05, 4.0), (w + .2, .35, .25), "stone", .03, None))
    for _ in range(3):
        b.append(((x0 + r.uniform(1.5, w - 1.5), y0 + r.uniform(1.5, d - 1.5), h + .6), (1.4, 1.2, 1.3), "metal", .04, None))


def shopfront(b, x0, x1, y, stripes):
    """Big windows, a door and a striped awning along the front of a building."""
    n = int((x1 - x0) / .5)
    for k in range(n):
        x = x0 + .25 + k * .5
        b.append(((x, y - .55, 3.02), (.5, 1.2, .12), stripes[k % 2], .02, None))
        b.append(((x, y - 1.13, 2.86), (.5, .08, .28), stripes[k % 2], .02, None))
    for k in range(int((x1 - x0) / 1.6)):
        x = x0 + .9 + k * 1.6
        b.append(((x, y - .04, 1.6), (1.35, .12, 1.9), "glass", .02, "fit"))
        b.append(((x, y - .08, .45), (1.45, .16, .30), "spruce", .02, None))


def build_town():
    b, p = [], []
    # ground: one big street corner
    for x in range(-14, 22):
        for y in range(-13, 5):
            b.append(((x + .5, y + .5, -.5), (1, 1, 1), "asphalt", .006, "fit"))
    for y in range(5, 46):
        for x in range(1, 7):
            b.append(((x + .5, y + .5, -.5), (1, 1, 1), "asphalt" if 1 < x < 6 else "concrete", .010, "fit"))
    p.append(((3.5, 30, -1.6), (160, 180, 1), "asphalt", .01, None))
    for k in range(13):                                                         # the crosswalk
        p.append(((-2.9 + k * 1.05, -2.35, .012), (.56, 3.3, .03), "paint", .004, None))
    for y in range(6, 44, 3):
        p.append(((4.0, y, .012), (.14, 1.4, .03), "yellow", .004, None))
    p.append(((3.5, 1.35, .012), (9, .28, .03), "paint", .004, None))
    for x0, x1 in ((-14, 1.9), (6.1, 22)):                                       # kerbs and pavements in front of the shops
        n = int(x1 - x0)
        for k in range(n):
            for y in (2.5, 3.5, 4.5):
                b.append(((x0 + (k + .5) * (x1 - x0) / n, y, .02), ((x1 - x0) / n, 1, .24), "concrete", .015, "fit"))
    # the two corner buildings
    tower(b, -9, 5, 10, 9, 15, "brickred", seed=1)
    tower(b, 6, 5, 10, 9, 19, "creamstone", seed=2)
    shopfront(p, -4.6, 1, 5, ("green", "white"))
    shopfront(p, 6, 12, 5, ("red", "white"))
    for k in range(4):                                                          # fire escape
        z = 5.2 + k * 2.6
        p += [((-1.2, 4.55, z), (2.6, .9, .08), "black", .01, None), ((-1.2, 4.12, z + .75), (2.6, .05, .05), "black", .005, None), ((-1.2, 4.12, z + .4), (2.6, .05, .05), "black", .005, None)]
        p += [((-2.45 + i * .5, 4.12, z + .38), (.05, .05, .76), "black", .005, None) for i in range(6)]
        p += [((-2.1 + i * .22, 4.35, z - .2 - i * .28), (.24, .4, .05), "black", .005, None) for i in range(9)]
    # more city behind them
    for i, (x, y, w, d, h, m) in enumerate(((-11, 15, 12, 9, 12, "stone"), (6, 15, 9, 8, 13, "brickred"), (-9, 25, 10, 9, 17, "creamstone"), (6, 24, 11, 9, 14, "bluestone"),
                                            (-12, 35, 13, 10, 15, "bluestone"), (6, 34, 10, 10, 20, "stone"), (0, 50, 9, 6, 21, "creamstone"), (-24, 6, 13, 10, 28, "bluestone"),
                                            (17, 6, 12, 10, 25, "stone"), (12, 52, 12, 6, 30, "brickred"), (-18, 52, 12, 6, 33, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 5)
    p += [((4.5, 53, 22 + k * 2), (3.2 - k * .7, 3.2 - k * .7, 2), "stone", .05, None) for k in range(4)] + [((4.5, 53, 31.5), (.3, .3, 6), "metal", .02, None)]
    for x, y, z in ((-4, 9, 15), (10, 9, 19), (-3, 19, 12), (9, 19, 13)):                    # water tanks
        p += [((x, y, z + 2.6), (2.4, 2.4, 2.4), "spruce", .1, None), ((x, y, z + 4.1), (2.0, 2.0, .5), "roof_red", .08, None), ((x, y, z + 4.6), (1.0, 1.0, .5), "roof_red", .08, None)]
        p += [((x + s * .9, y + t * .9, z + .7), (.18, .18, 1.6), "log", .01, None) for s in (-1, 1) for t in (-1, 1)]
    # the bank and the bakery
    p += [((7.75, 4.75, 6.9), (3.0, .3, 2.9), "green", .04, None), ((7.75, 4.8, 6.9), (3.3, .3, 3.2), "metal", .04, None)]
    p += [((6.95 + i * .28, 4.56, 7.74 - j * .28), (.28, .14, .28), "gold", .02, None) for j, row in enumerate(("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#..")) for i, q in enumerate(row) if q == "#"]
    p += [((-1.0, 4.75, 4.15), (3.0, .3, 1.3), "cream", .03, None), ((-1.0, 4.52, 4.10), (1.5, .16, .56), "bread", .10, None), ((-1.0, 4.50, 4.36), (1.2, .14, .20), "bread", .06, None)]
    p += [((-1.45 + k * .45, 4.42, 4.2), (.10, .04, .36), "petal", .01, None) for k in range(3)]
    # street furniture
    p += [((6.6, 1.95, .34), (.34, .34, .62), "red", .04, None), ((6.6, 1.95, .70), (.26, .26, .16), "red", .04, None), ((6.6, 1.95, .42), (.52, .18, .18), "red", .02, None)]
    for x, y in ((-1.8, 2.9), (7.9, 2.9), (1.4, 13), (6.5, 13), (1.4, 24), (6.5, 24)):
        p += [((x, y, 2.1), (.12, .12, 4.0), "metalb", .01, None), ((x, y, .25), (.30, .30, .3), "metalb", .03, None), ((x, y, 4.2), (.40, .40, .40), "lantern", .03, "fit"), ((x, y, 4.45), (.5, .5, .1), "metalb", .01, None)]
    for x, y in ((-3.6, 3.0), (9.6, 3.0), (1.45, 17.5), (6.5, 19), (1.45, 29)):
        r = random.Random(int(x * 7 + y))
        p += [((x, y, .14), (1.0, 1.0, .1), "dirt", .02, None), ((x, y, 1.1), (.24, .24, 2.0), "log", .02, None)]
        b += [((x + i * .8, y + j * .8, 2.4 + k * .8), (.84, .84, .84), "leaves", .02, "fit") for i in (-1, 0, 1) for j in (-1, 0, 1) for k in range(3)
              if abs(i) + abs(j) + (k == 2) < 3 and r.random() < .92]
    p += [((-.4, 3.3, .5), (.62, .62, .86), "green", .04, None), ((-.4, 3.3, .97), (.70, .70, .10), "metalb", .03, None)]
    p += [((7.2, 3.6, .75), (.75, .62, 1.25), "roof_blue", .05, None), ((7.2, 3.26, 1.0), (.52, .05, .10), "black", .005, None)]
    build_boxes("Town_blocks", b, jitter=.07)
    build_boxes("Town_props", p, jitter=.05)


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
    c.visible_shadow = False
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
# Bones: Root > Grow > Torso > Head, Arm.L, Arm.R; Grow > Leg.L, Leg.R; small face bones under Head.
# All bones point up, so for every one: X = nod/swing, Y = turn, Z = tilt.
BONES = {"Root": (None, (0, 0, 0)), "Grow": ("Root", (0, 0, 0)), "Torso": ("Grow", (0, 0, 12)), "Head": ("Torso", (0, 0, 24)),
         "Arm.L": ("Torso", (6, 0, 22.5)), "Arm.R": ("Torso", (-6, 0, 22.5)),
         "Leg.L": ("Grow", (2, 0, 12)), "Leg.R": ("Grow", (-2, 0, 12)),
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
      "big": [("Grow", "scale", i, float) for i in range(3)],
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
      "browl": [("Brow.L", "scale", i, float) for i in range(3)],
      "mouthw": [("Mouth", "scale", 0, float)], "mouth": [("Mouth", "scale", 1, float)],
      "glasses": [("Glasses", "location", 1, lambda v: v * PX)]}
DEFAULT = {"legw": 1.0, "eyes": 1.0, "browl": 1.0, "mouthw": 1.0, "mouth": 0.35, "sq": 1.0, "head": 1.0, "big": 1.0}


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
    if look.get("long"):
        b += [("Head", (0, 3.6, 26), (8.6, 1.8, 12), hair), ("Head", (0, 0, 32.3), (8.6, 8.6, 1), hair)] + [("Head", (x * 4.15, 1.4, 25), (.7, 4.4, 9), hair) for x in (1, -1)]
    if look.get("band"):
        b += [("Head", (0, 0, 31), (8.5, 8.5, 1.1), look["band"])]
    if look.get("hat"):
        b += [("Head", (0, 0, 32.2), (11.5, 11.5, .9), "1b1d26"), ("Head", (0, 0, 36.4), (7.6, 7.6, 7.6), "1b1d26"), ("Head", (0, 0, 33.6), (7.9, 7.9, 1.4), "ffc62e")]
    if look.get("boots"):                                   # with laces, which will matter
        for bone, x in (("Leg.L", 2.15), ("Leg.R", -2.15)):
            b += [(bone, (x, -1.0, .35), (4.3, 7, .7), "1b1d26"), (bone, (x, -.9, 1.5), (4.1, 6.4, 1.7), shoe), (bone, (x, 0, 3.6), (4.2, 4.3, 3.2), shoe)]
            b += [(bone, (x, -2.25, 2.75 + k * .8), (2.6, .3, .26), "f7f2ea") for k in range(3)] + [(bone, (x + t * .95, -2.3, 2.75 + k * .8), (.3, .3, .5), "14161c") for t in (-1, 1) for k in range(3)]
            b += [(bone, (x + t * .75, -2.45, 5.0), (1.1, .4, .7), "f7f2ea") for t in (-1, 1)] + [(bone, (x + t * .5, -2.45, 4.1), (.26, .3, 1.5), "f7f2ea") for t in (-1, 1)] + [(bone, (x, -2.55, 5.0), (.5, .5, .5), "f7f2ea")]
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
            eb.tail = eb.head + Vector((0, 0, .25 if bn in ("Root", "Grow", "Torso", "Head") else .12))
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
            if not any(f - 3 <= k[0] <= f + 7 for k in ey) and not frozen(f) and not frozen(f + 6):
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
            phase, moving = r.random() * 6, [0, *(b + 1 for _, b in FROZEN)]
            for a, b in zip(moving, [*(a for a, _ in FROZEN), END + 10]):
                m = fc.modifiers.new("FNGENERATOR")
                m.use_additive, m.amplitude = True, D(amp)
                m.phase_multiplier, m.phase_offset = 2 * math.pi / per, phase
                m.use_restricted_range, m.frame_start, m.frame_end = True, a, b - .5


# --------------------------------------------------------------------------------------------------------- cast
MILO = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="5e3519", brow="3f2411", eye="2c6e6a", top="f47a1c",
            trim="c4560d", legs="3b5488", shoe="f0ede4", pocket=1, quiff=1, hood=1, beard=1, frames="1b1d26")
JAX = dict(skin="dba87f", nose="c99168", blush="e88f7a", hair="e3c25a", brow="b08f34", eye="3f6fae", top="4fa36b", trim="3a8053",
           legs="6b5a48", shoe="f0ede4", quiff=1, pocket=1)
BAKER = dict(skin="c98f6b", nose="b67c58", hair="33241c", brow="2a1c15", eye="3a2a1c", top="f3efe6", trim="d8433b", legs="4a4a5a",
             shoe="2a2622", toque=1, tache=1)
GRANDMA = dict(skin="efc6a8", nose="dfae8d", blush="f0a090", hair="a9afc2", brow="8d93a6", eye="5a6f8f", top="a96bb5", trim="8a4f98",
               legs="7a5a88", shoe="4a3048", bun=1, frames="ffc62e")
BOSS = dict(skin="e2ab8c", nose="cf9474", blush="ef9a86", hair="8d8d98", brow="6d6d78", eye="3a4a6a", top="3a4668", trim="eef1f4", legs="2c3346",
            shoe="1a1a20", tie="d8433b", tache=1)
GIRL = dict(skin="c98f6b", nose="b67c58", blush="d9796a", hair="2b1a16", brow="2b1a16", eye="4a7a3c", top="f4d35e", trim="d9b23a", legs="3b5488", shoe="f0ede4", long=1)
SALES = dict(skin="e2ab8c", nose="cf9474", hair="2b2320", brow="2b2320", eye="3a4a6a", top="8a8f9c", trim="eef1f4", legs="6d7280", shoe="1a1a20", tie="d8433b", band="d8433b")
MAYOR = dict(skin="e8b48c", nose="d79f78", blush="ef9a86", hair="b9bcc8", brow="8d8d98", eye="3f6fae", top="2c3346", trim="eef1f4", legs="2c3346", shoe="6b3f24",
             tie="ffc62e", tache=1, hat=1, boots=1)
AWAY = dict(x=0, y=25, z=-60, big=1)                        # under the ground, where nobody can see
FROZEN = []


def frozen(f):
    return False


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("boss", BOSS, 1.04), ("girl", GIRL, .95), ("mayor", MAYOR, 1),
          ("sales0", SALES, 1), ("sales1", dict(SALES, top="b9925c", legs="8a6c44", hair="8a4a2a", brow="8a4a2a", skin="b57a55", nose="a06848"), 1.04))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("6fae7a", "7c2f26"), ("d8c39a", "33241c"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, beard=0, frames=None, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -60), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, boss, girl, mayor, s0, s1 = (c[n] for n in "milo jax baker grandma boss girl mayor sales0 sales1".split())
    t0, dave, t2, t3 = (c[f"t{i}"] for i in range(4))
    everyone = list(c.values())
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0, big=1)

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

    def grow(a, f, size, n=7):
        """The rule of this town: a little squash, then up."""
        a.to(f - 3, f, "SINE", sq=.86)
        a.to(f, f + n, "BACK", big=size)
        a.to(f, f + 3, "SINE", sq=1.12)
        a.to(f + 5, f + 10, sq=1)

    # 1 | 0-72 | "In this town, every time you lie, you get taller."
    cut(0, milo, dave)
    place(milo, 0, 2.0, -2.6, 0, mouth=.9, mouthw=1.4, brow=1.0, eyes=1.3, armL=60, outL=50, armR=20, outR=25)
    talk(milo, 1, 26, 1.2)
    place(dave, 0, 4.1, 1.4, 0, mouth=1.4, mouthw=1.5, brow=.5, armL=70, armR=70, outL=40, outR=40)
    grow(dave, 7, 3.0)
    dave.to(18, 22, mouth=.9, eyes=1.5, brow=1.5, armL=30, armR=30)
    talk(dave, 26, 38, 1.4)                                                      # keeps talking
    grow(dave, 41, 5.2)
    dave.to(44, 48, eyes=1.7, brow=1.7, armL=30, armR=30, outL=75, outR=75, mouth=2.0, nod=14)
    milo.to(9, 13, turn=48, brow=1.6, nod=-16)
    milo.to(26, 30, turn=0, nod=0)
    milo.to(43, 47, turn=56, nod=-26, brow=1.8, eyes=1.7, mouth=1.8, mouthw=.9, armL=40, armR=40, outL=60, outR=60)

    # 2 | 72-132 | "I texted 'on my way.' I was still in bed."
    cut(72, milo)
    place(milo, 72, 40.0, 1.0, 0, z=-.02, legL=86, legR=86, armL=78, armR=70, outL=-26, outR=-26, nod=16, eyes=.8, mouth=.5, mouthw=1.5)
    milo.shake(76, 90, "armR", 6)
    milo.to(92, 96, nod=0, eyes=1.2, brow=.8, mouth=.7, mouthw=1.7)              # sent
    milo.to(102, 105, "SINE", sq=.86)
    milo.to(105, 112, "BACK", big=1.9)
    milo.to(105, 108, "SINE", sq=1.0)
    milo.to(108, 112, tilt=26, eyes=1.8, brow=1.8, mouth=1.8, mouthw=.9, armL=40, armR=40, outL=60, outR=60)

    # 3 | 132-198 | "Dave told a girl he's six foot. Now he is."
    cut(132, dave, girl)
    place(girl, 132, 2.35, -2.3, 34, eyes=1.0, brow=.2, mouth=.3, mouthw=1.3)
    place(dave, 132, 3.85, -2.3, -34, armL=10, outL=30, armR=60, outR=-10, mouth=.8, mouthw=1.5, brow=.8, lean=-6)
    talk(dave, 134, 154, 1.1)
    grow(dave, 160, 1.24, 5)
    dave.to(168, 172, turn=-14, nod=16, eyes=1.5, brow=1.4, mouth=.8, lean=0)
    dave.to(178, 182, nod=0, turn=30, armL=160, armR=160, outL=-28, outR=-28, mouth=2.0, mouthw=1.6, eyes=1.0)          # YES
    wave(dave, 182, 197, "z", 0, .08, 3)
    girl.to(164, 168, nod=-12, eyes=1.3, brow=1.2, mouth=.7)
    girl.to(184, 188, mouth=.9, mouthw=1.7, brow=.7)

    # 4 | 198-252 | "Then he told her he's rich."
    cut(198, dave, girl)
    place(girl, 198, 1.95, -2.4, 40, eyes=1.0, brow=.4, mouth=.5, mouthw=1.5, nod=-10)
    place(dave, 198, 4.0, .6, -22, big=1.24, armL=10, armR=76, outR=20, mouth=.9, mouthw=1.6, brow=.7)
    talk(dave, 200, 216, 1.2)
    grow(dave, 221, 4.1)
    dave.to(226, 230, nod=26, turn=-10, eyes=1.6, brow=1.6, mouth=.4, mouthw=.8, armL=20, armR=20, outL=40, outR=40)
    girl.to(224, 228, nod=-34, eyes=1.6, brow=1.4, mouth=1.2, mouthw=.9)
    girl.to(238, 242, nod=0, turn=-40, eyes=.55, brow=-.2, mouth=.2, mouthw=1.4, armL=66, armR=66, outL=-46, outR=-46)     # of course

    # 5 | 252-318 | "Grandma said she loves my beard. Twelve feet. That one hurt."
    cut(252, grandma, milo)
    place(milo, 252, 2.25, -2.4, 14, eyes=1.1, brow=.8, mouth=.8, mouthw=1.7, armR=128, outR=-22, nod=-6)
    place(grandma, 252, 4.05, -2.0, -24, armL=70, armR=70, outL=-10, outR=-10, mouth=.6, mouthw=1.6, brow=.6)
    talk(grandma, 254, 268, .9)
    grow(grandma, 273, 2.4)
    grandma.to(280, 284, nod=20, turn=-12, eyes=1.4, brow=1.4, mouth=.3, mouthw=1.8, armL=20, armR=20, outL=20, outR=20)
    milo.to(276, 280, turn=36, nod=-28, eyes=1.7, brow=1.5, mouth=.8, mouthw=.8)
    milo.to(294, 300, "SINE", turn=0, yaw=0, nod=14, eyes=.8, brow=1.0, angry=-16, mouth=.3, mouthw=1.1, armR=6)         # ow

    # 6 | 318-372 | "So everybody got honest. Way too honest."
    cut(318, jax, t3, milo)
    place(milo, 318, 3.05, -1.1, 0, eyes=1.3, brow=1.0, mouth=.4)
    place(t3, 318, 2.35, -2.5, 44, armL=88, outL=-10, mouth=.9, brow=.2)
    place(jax, 318, 3.75, -2.5, -34, mouth=.6, mouthw=1.6, brow=.4, armR=20)
    talk(t3, 320, 342, 1.3)
    jax.to(334, 338, armL=150, outL=-22, turn=20, eyes=1.6, brow=1.6, mouth=1.2, mouthw=.8)                              # my HAIR?
    milo.to(336, 340, turn=-24, eyes=1.7, brow=1.6, mouth=1.1, mouthw=.8)
    jax.to(350, 354, nod=20, angry=-18, eyes=.9, mouth=.3)
    t3.to(350, 354, armL=30, outL=50, armR=30, outR=50, turn=-20, mouth=.4, brow=1.0)                                   # just being honest

    # 7 | 372-426 | "The baker told me the bread is from March."
    cut(372, baker, milo)
    place(baker, 372, 3.75, -2.2, -14, armL=78, armR=78, outL=-10, outR=-10, mouth=.9, mouthw=1.8, brow=.6)
    talk(baker, 374, 398, 1.1, .5)
    place(milo, 372, 2.5, -2.3, 16, eyes=1.1, brow=.6, mouth=1.0, armR=112, outR=-6)
    wave(milo, 372, 390, "mouth", .3, 1.0, 3)                                    # chewing
    milo.to(394, 397, mouth=.3, look=.6, eyes=1.7, brow=1.6)                     # stops chewing
    milo.to(404, 408, turn=-20, look=-.2)
    milo.to(412, 415, armR=60, mouth=1.8, mouthw=1.0, nod=16, eyes=.5)

    # 8 | 426-486 | "My boss said he doesn't know what we do here either."
    cut(426, boss, milo)
    place(boss, 426, 40.6, 1.1, -8, armL=70, armR=70, outL=-6, outR=-6, brow=.2, mouth=.4, eyes=1.0)
    talk(boss, 429, 452, 1.0)
    boss.to(456, 460, armL=60, armR=60, outL=70, outR=70, z=.08, brow=1.6, mouth=.3, mouthw=1.7, nod=-8)                # shrug
    place(milo, 426, 39.0, .3, 30, eyes=1.0, brow=.3)
    milo.to(458, 462, turn=-34, eyes=1.7, brow=1.5, mouth=.3, mouthw=1.4)

    # 9 | 486-546 | "And our basketball team? All car salesmen."
    cut(486, s0, s1, milo)
    place(s0, 486, 1.9, -.6, 14, big=1.95, eyes=1.0, brow=.3, mouth=.6, mouthw=1.8, armL=150, outL=10)
    place(s1, 486, 4.5, .1, -10, big=2.1, eyes=.9, brow=.4, mouth=.6, mouthw=1.8, armL=40, armR=40, outL=-30, outR=-30)
    s0.to(500, 505, armL=96)                                                     # does not even jump
    talk(s0, 512, 540, 1.0, .8)
    s1.to(512, 516, armR=80, outR=-10)
    wave(s1, 516, 544, "armR", 70, 90, 5)
    place(milo, 486, 3.15, -2.7, 0, eyes=1.1, brow=.5, mouth=.4, armL=60, armR=60, outL=-24, outR=-24)
    milo.to(504, 508, turn=-30, nod=-24, eyes=1.6, brow=1.5, mouth=1.0)
    milo.to(526, 530, turn=0, nod=6, eyes=.7, brow=-.2, mouth=.3, mouthw=1.5)

    # 10 | 546-618 | "Jax got dumped and said 'I'm fine.' We never found the top of him."
    cut(546, jax, milo)
    place(jax, 546, 4.0, 2.4, 0, big=2.2, mouth=.5, mouthw=1.7, eyes=.9, angry=-18, brow=.6)
    talk(jax, 548, 560, .8)
    jax.to(562, 566, "SINE", sq=.86)
    jax.to(566, 590, "QUAD", big=12.5)
    jax.to(566, 570, "SINE", sq=1)
    place(milo, 546, 2.0, -3.1, 26, nod=-16, eyes=1.2, brow=1.0)
    milo.to(568, 580, "SINE", nod=-46, eyes=1.7, brow=1.7, mouth=1.6, mouthw=.9, armR=130, outR=10)

    # 11 | 618-696 | "Then all our phones updated. And everybody clicked 'I have read the terms.'"
    line = ((milo, 3.05, -2.8), (dave, 4.05, -2.1), (grandma, 2.0, -2.1), (baker, 2.45, -.7), (t3, 3.75, -.7))
    cut(618, *(a for a, *_ in line))
    for i, (a, x, y) in enumerate(line):
        place(a, 618, x, y, 0, eyes=1.0, brow=.3, armL=66, outL=-24, armR=10, nod=2)
        a.to(626 + i, 630 + i, nod=17, eyes=.85, brow=1.0)                       # ding
        a.to(650 + i * 2, 654 + i * 2, armR=64, outR=-30, mouth=.6)
        a.to(672, 675, "SINE", armR=74)                                          # all at once
        a.to(676, 679, armR=62, brow=.3)
        a.to(684, 688, nod=0, eyes=1.8, brow=1.7, mouth=.3, mouthw=1.7)          # oh no

    # 12 | 696-750 | (whoosh) "Nobody read the terms."
    mob = ((milo, 3.6, 1.6, 10.5, 703), (dave, 9.2, -2.6, 6.0, 699), (grandma, -1.9, -2.6, 7.2, 706), (baker, 12.6, 1.4, 11.0, 710), (t3, -5.6, 1.4, 10.6, 713), (jax, 3.6, -7.0, 3.4, 701))
    cut(696, *(a for a, *_ in mob))
    for a, x, y, s, f in mob:
        place(a, 696, x, y, 0, eyes=1.8, brow=1.6, mouth=1.6, armL=60, armR=60, outL=50, outR=50)
        grow(a, f, s, 9)
        a.to(f + 14, f + 18, turn=30 if x < 4 else -30, armL=10, armR=10, outL=24, outR=24, mouth=.8)
        a.to(f + 26, f + 30, turn=0, eyes=1.2, mouth=.3, mouthw=1.6)

    # 13 | 750-816 | "And from up there, I saw two towers I never noticed before."
    cut(750, milo)
    place(milo, 750, 2.75, 2, 0, big=10, eyes=1.2, brow=.6, mouth=.6, mouthw=1.3)
    talk(milo, 752, 770, .9)
    milo.to(772, 778, turn=62, armR=0, eyes=1.0, brow=.2)
    milo.to(796, 800, turn=8, eyes=1.7, brow=1.6, mouth=.3, mouthw=.8)

    # 14 | 816-864 | "They had shoelaces."
    cut(816, mayor)
    place(mayor, 816, 3.55, 2.3, 0, big=17)

    # 15 | 864-930 | "That's not a building. That's the mayor."
    cut(864, mayor, milo)
    place(milo, 864, .7, 2, 22, big=8, eyes=1.7, brow=1.5, mouth=.4, mouthw=.8, nod=-10)
    milo.to(884, 890, nod=-26, mouth=1.8, mouthw=1.0, armL=60, armR=60, outL=50, outR=50)
    place(mayor, 864, 7, 96, 4, z=20, big=100, eyes=.9, brow=.4, mouth=.4, mouthw=1.5, nod=10)
    mayor.to(870, 886, "SINE", z=-88)                                           # bends down to have a look
    mayor.to(890, 894, eyes=1.4, brow=1.4)
    mayor.to(902, 906, mouth=1.1, mouthw=1.7, brow=.7, eyes=1.0)
    mayor.to(906, 912, armL=150, outL=-34)

    # 16 | 930-990 | "He said 'trust me.' And he got even taller."
    cut(930, mayor, milo)
    place(milo, 930, .6, 2, 200, big=8, nod=-16)
    place(mayor, 930, 8, 96, 2, z=-88, big=100, eyes=1.0, brow=.6, mouth=.5, mouthw=1.8, nod=10)
    talk(mayor, 932, 950, 1.3, .7)
    mayor.to(950, 953, eyes=.6, mouthw=1.9)
    mayor.to(962, 965, eyes=1.6, brow=1.6, mouth=.5, mouthw=.8)
    mayor.to(966, 976, "QUAD", big=200)
    milo.to(966, 974, nod=-46, armL=40, armR=40, outL=40, outR=40)

    # 17 | 990-1050 | "But then I told the truth by accident. And I shrank."
    cut(990, milo)
    place(milo, 990, 3.2, 2, 0, big=10, eyes=1.0, brow=.3, mouth=.6)
    talk(milo, 992, 1012, 1.0)
    milo.to(1014, 1017, eyes=1.6, brow=1.5, mouth=.4, mouthw=.7, armR=128, outR=-20)                                     # did I say that out loud
    milo.to(1022, 1029, "BACK", big=6)
    milo.to(1023, 1027, armR=60, armL=60, outL=60, outR=60, mouth=2.0, mouthw=1.0, brow=1.9)

    # 18 | 1050-1110 | "So I told them everything. I ate Grandma's pie."
    cut(1050, milo, grandma)
    place(milo, 1050, 1.3, -2, 16, big=4, eyes=1.0, brow=.9, mouth=.5, angry=-12, armL=60, armR=60, outL=-20, outR=-20)
    talk(milo, 1052, 1086, 1.0)
    place(grandma, 1050, 5.6, -1.6, -20, big=4.6, armL=70, armR=70, outL=-20, outR=-20, eyes=1.1, brow=.4, nod=10)
    grandma.to(1082, 1086, nod=0, angry=20, eyes=1.4, brow=-.6, mouth=1.6, mouthw=1.2, lean=6)
    milo.to(1092, 1098, "BACK", big=3)
    milo.to(1092, 1096, brow=1.7, eyes=1.6)

    # 19 | 1110-1164 | "I've never washed my pillowcase."
    cut(1110, milo, baker)
    place(milo, 1110, 2.3, -2.2, 0, big=3, eyes=1.0, brow=1.0, angry=-10, mouth=.5, armL=82, outL=-4)
    talk(milo, 1112, 1138, 1.1)
    place(baker, 1110, 5.0, -.8, -20, big=3, eyes=1.1, brow=.4)
    baker.to(1126, 1130, eyes=.5, angry=14, nod=-14, armR=130, outR=-24, mouth=1.4, lean=-12)                            # the smell
    milo.to(1146, 1152, "BACK", big=1.9)
    milo.to(1146, 1150, mouth=1.2, mouthw=1.6, brow=1.4)

    # 20 | 1164-1218 | "I cried at a car commercial."
    cut(1164, milo)
    place(milo, 1164, 2.7, -2.4, 0, big=1.9, eyes=.9, brow=1.2, angry=-20, mouth=.8, mouthw=1.2, armL=40, armR=40, outL=30, outR=30)
    talk(milo, 1166, 1186, 1.3)
    milo.shake(1186, 1196, "turn", 5)
    milo.to(1198, 1204, "BACK", big=1)
    milo.to(1204, 1208, eyes=1.4, brow=1.2, angry=0, mouth=1.0, mouthw=1.6, armL=60, armR=60, nod=12)

    # 21 | 1218-1284 | "And it worked. Everybody's back to normal."
    line = ((milo, 3.05, -2.7), (jax, 4.0, -2.0), (grandma, 2.05, -2.0), (dave, 2.5, -.7), (girl, 3.65, -.7))
    cut(1218, *(a for a, *_ in line))
    for i, (a, x, y) in enumerate(line):
        place(a, 1218, x, y, 0, eyes=1.0, brow=.8, mouth=1.0, mouthw=1.7, armL=150, armR=150, outL=-14, outR=-14)
        a.jump(1223 + i * 2, 1233 + i * 2, .3)
        a.jump(1243 + i * 2, 1253 + i * 2, .3)
        a.to(1264, 1268, armL=5, armR=5, outL=5, outR=5, mouth=.5)

    # 22 | 1284-1344 | "And that story is one hundred percent true."
    cut(1284, milo)
    place(milo, 1284, 3.1, -2.4, 0, eyes=1.0, brow=.4, mouth=.5, mouthw=1.6)
    talk(milo, 1286, 1324, 1.0, .4)
    milo.to(1326, 1329, mouthw=1.8, mouth=.35, eyes=1.2)
    milo.to(1332, 1335, look=.5)                                                 # please do not notice
    milo.to(1338, 1341, look=-.5, brow=1.2)

    # 23 | 1344-1386 | (whoosh) "...Okay. Ninety."
    cut(1344, milo)
    place(milo, 1344, 3.3, 1.4, 0, eyes=1.5, brow=1.4, mouth=.35, mouthw=1.8)
    grow(milo, 1348, 5.0)
    milo.to(1352, 1356, armL=60, armR=60, outL=60, outR=60, mouth=1.0, mouthw=.9)
    milo.to(1362, 1366, armL=20, armR=20, outL=30, outR=30, eyes=.9, nod=18)
    talk(milo, 1366, 1380, .9)

    # 24 | 1386-1440 | "What did YOU lie about?" "Coo."
    cut(1386, milo)
    place(milo, 1386, 2.1, 2, 0, big=10, eyes=1.0, brow=.3, mouth=.3, mouthw=1.5)
    milo.to(1392, 1396, turn=54, eyes=1.6, brow=1.5)
    talk(milo, 1398, 1416, 1.0)
    milo.to(1428, 1431, turn=0, eyes=1.7, brow=1.7, mouth=.3, mouthw=.7)
    for a in everyone:
        a.bake()
    return c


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


MESH = {}


def pigeon_boxes(kind):
    """Origin between the feet, face = -Y, about half a metre tall. Returns (body, head); head origin = bottom of the neck."""
    d = {"gray": ("pigeon", "pigeond"), "mama": ("pigeon", "pigeond"), "chick": ("petal", "yellow"), "boss": ("pigeond", "metalb"), "milo": ("pigeon", "pigeond"), "jax": ("pigeon", "pigeond"),
         "grandma": ("pigeon", "pigeond")}[kind]
    coat = {"milo": "hoodie", "jax": "jaxgreen", "grandma": "lilac"}.get(kind)
    b = [((0, .03, .25), (.27, .42, .24), coat or d[0], .04, None), ((0, .30, .27), (.18, .22, .09), d[1], .02, None), ((0, -.135, .32), (.22, .16, .20), coat or d[0], .03, None)]
    b += [((s * .145, .06, .27), (.05, .34, .16), coat or d[1], .02, None) for s in (-1, 1)]
    if not coat:
        b += [((s * .150, y, .26), (.05, .05, .17), "metalb", .005, None) for s in (-1, 1) for y in (.08, .17)]
    b += [((s * .07, 0, .08), (.035, .035, .14), "pinknose", .004, None) for s in (-1, 1)] + [((s * .07, -.04, .012), (.09, .14, .024), "pinknose", .004, None) for s in (-1, 1)]
    h = [((0, 0, .06), (.16, .15, .16), coat or "neck", .02, None), ((0, -.02, .20), (.19, .19, .17), d[0], .03, None), ((0, -.15, .175), (.07, .10, .05), "metalb", .008, None), ((0, -.125, .21), (.07, .05, .03), "white", .006, None)]
    if kind != "boss":
        h += [((s * .062, -.118, .235), (.055, .02, .055), "white" if coat else "carrot", .004, None) for s in (-1, 1)] + [((s * .062, -.13, .235), (.026, .015, .032), "shadow", .002, None) for s in (-1, 1)]
    else:                                                   # sunglasses and a tie: management
        h += [((s * .058, -.125, .235), (.095, .03, .06), "shadow", .005, None) for s in (-1, 1)] + [((0, -.125, .255), (.2, .025, .02), "shadow", .003, None)]
        b += [((0, -.225, .37), (.06, .03, .05), "red", .005, None), ((0, -.225, .29), (.05, .03, .13), "red", .005, None)]
    if kind == "milo":
        h += [((s * .062, -.142, .235 + t * .04), (.085, .012, .014), "shadow", .002, None) for s in (-1, 1) for t in (-1, 1)]
        h += [((s * .062 + t * .038, -.142, .235), (.012, .012, .085), "shadow", .002, None) for s in (-1, 1) for t in (-1, 1)]
        h += [((0, -.09, .115), (.17, .09, .06), "beard", .01, None)] + [((s * .075, -.10, .16), (.05, .06, .07), "beard", .008, None) for s in (-1, 1)] + [((0, 0, .295), (.20, .20, .035), "beard", .008, None), ((.03, -.05, .325), (.10, .08, .035), "beard", .008, None)]
    if kind == "jax":
        h += [((0, 0, .295), (.20, .20, .04), "blond", .008, None), ((.03, -.05, .33), (.10, .08, .04), "blond", .008, None)]
    if kind == "grandma":
        h += [((0, 0, .295), (.20, .20, .04), "stone", .008, None), ((0, .04, .35), (.10, .10, .08), "stone", .01, None)]
        h += [((s * .062, -.142, .235 + t * .04), (.085, .012, .014), "gold", .002, None) for s in (-1, 1) for t in (-1, 1)]
    return b, h


def pigeon(f0, f1, x, y, z=0.0, yaw=0.0, s=1.0, kind="gray", to=None, peck=True, seed=0):
    """One pigeon for one shot. With to=(x, y) it struts there; otherwise it stands and pecks. Pigeons never freeze."""
    r = random.Random(f0 * 31 + int(x * 97) + int(y * 53) + seed)
    if kind not in MESH:
        MESH[kind] = [build_boxes("Pigeon", q) for q in pigeon_boxes(kind)]
        for o in MESH[kind]:
            show(o, END + 9, END + 10)
    body, head = (bpy.data.objects.new("Pigeon", o.data) for o in MESH[kind])
    for o in (body, head):
        bpy.context.scene.collection.objects.link(o)
        show(o, f0, f1)
    head.parent = body
    body.scale = (s, s, s)
    if to:
        yaw = math.degrees(math.atan2(to[0] - x, -(to[1] - y)))
    body.location, body.rotation_euler = (x, y, z), (0, 0, math.radians(yaw))
    step = r.randint(5, 7)
    if to:
        for a in range(2):
            keys(body, "location", a, [(f0, (x, y)[a], "LINEAR"), (f1, to[a], "CONSTANT")])
        keys(body, "rotation_euler", 1, [(f, .10 * (-1) ** i, "SINE") for i, f in enumerate(range(f0, f1 + step, step))])
        keys(head, "location", 1, [p for f in range(f0, f1 + step, step) for p in ((f, -.17, "QUART"), (f + step // 2, -.10, "SINE"))])
        head.location = (0, -.13, .36)
    else:
        head.location = (0, -.13, .36)
        pts, tw, f = [(f0, 0, "CONSTANT")], [(f0, 0, "CONSTANT")], f0 + r.randint(2, 9)
        while f < f1:
            if peck and r.random() < .6:
                for _ in range(r.randint(1, 3)):
                    pts += [(f, 0, "QUAD"), (f + 3, .95, "SINE"), (f + 6, 0, "CONSTANT")]
                    f += 7
            v = r.uniform(-.8, .8)
            tw += [(f, tw[-1][1], "BACK"), (f + 3, v, "CONSTANT")]
            f += r.randint(6, 13)
        keys(head, "rotation_euler", 0, pts)
        keys(head, "rotation_euler", 2, tw)
    return body, head


def hotdog():
    return build_boxes("Hotdog", [((0, 0, 0), (.40, .17, .11), "bread", .03, None), ((0, 0, .06), (.46, .09, .09), "sausage", .03, None)]
                       + [((-.15 + k * .06, .02 * (-1) ** k, .115), (.05, .03, .02), "petal", .004, None) for k in range(6)])


def taxi(col="yellow"):
    """Origin on the ground, front = -Y."""
    b = [((0, 0, .55), (1.55, 3.3, .55), col, .06, None), ((0, .25, 1.05), (1.35, 1.7, .55), col, .06, None), ((0, .25, 1.07), (1.40, 1.45, .36), "glassd", .02, None), ((0, .25, 1.08), (1.2, 1.76, .36), "glassd", .02, None)]
    b += [((s * .72, y, .32), (.26, .64, .64), "black", .08, None) for s in (-1, 1) for y in (-1.05, 1.1)] + [((s * .84, y, .32), (.05, .30, .30), "metal", .02, None) for s in (-1, 1) for y in (-1.05, 1.1)]
    b += [((s * .55, -1.66, .62), (.28, .06, .20), "headlight", .01, None) for s in (-1, 1)] + [((0, -1.68, .36), (1.5, .10, .14), "metal", .02, None), ((0, -1.66, .58), (.6, .05, .16), "metalb", .01, None)]
    b += [((s * .55, 1.66, .62), (.28, .06, .16), "red", .01, None) for s in (-1, 1)]
    if col == "yellow":
        b += [((0, .2, 1.42), (.50, .22, .18), "headlight", .02, None)]
        b += [((s * .785, -1.0 + k * .24, .58 + .07 * (-1) ** k), (.02, .20, .12), "shadow", .002, None) for s in (-1, 1) for k in range(9)]
    return build_boxes("Taxi", b)


def build_light():
    """The traffic light on the corner."""
    x, y, z = 1.35, 1.0, 3.25
    b = [((x, y + .1, 1.2), (.16, .16, 2.4), "metalb", .02, None), ((x, y + .1, .12), (.46, .46, .24), "metalb", .04, None), ((x, y, z), (.86, .46, 2.2), "metalb", .06, None),
         ((x, y + .2, z), (1.04, .10, 2.4), "yellow", .04, None)]
    for k, m in enumerate(("red", "yellow", "litgreen")):
        c = z + .68 - k * .68
        b += [((x, y - .25, c), (.56, .06, .56), "shadow", .02, None), ((x, y - .38, c + .30), (.62, .34, .06), "metalb", .01, None)] + [((x + s * .31, y - .34, c + .12), (.05, .26, .36), "metalb", .01, None) for s in (-1, 1)]
        if k == 2:
            b += [((x, y - .29, c), (.50, .06, .32), m, .02, None), ((x, y - .29, c), (.32, .06, .50), m, .02, None), ((x, y - .29, c), (.42, .062, .42), m, .02, None)]
    show(build_boxes("Trafficlight", b), (0, 546), (618, 696), (1164, 1344), (1386, END + 5))


def phone():
    return build_boxes("Phone", [((0, 0, 0), (.20, .035, .34), "shadow", .012, None), ((0, .02, 0), (.17, .006, .30), "headlight", .003, None), ((-.05, -.02, .11), (.05, .012, .05), "metal", .004, None)])


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    build_light()
    P = pigeon
    milo = cast["milo"]
    ends = [s["f"] for s in SHOTS[1:]] + [END]
    # traffic far down the road: a new trip on every cut
    for i, (col, x, y0, v) in enumerate((("roof_blue", 5.0, 11, .05), ("yellow", 3.05, 22, -.05), ("white", 5.0, 25, .05), ("yellow", 3.05, 33, -.05))):
        o = taxi(col)
        o.rotation_euler[2] = 0 if v < 0 else math.pi
        o.location[0] = x
        keys(o, "location", 1, [p for s, e in zip(SHOTS, ends) for p in ((s["f"], y0, L), (e - 1, y0 + v * (e - 1 - s["f"]), C))])
    # things shake when somebody grows
    for f, p, n, sp in ((8, (4.1, .6, .1), 14, 1.6), (42, (4.1, .2, .1), 20, 2.6), (222, (4.0, -.6, .1), 20, 2.4), (274, (4.05, -2.3, .1), 14, 1.5), (567, (4.0, 1.0, .1), 26, 3.4), (1349, (3.3, .4, .1), 22, 2.8)):
        dust(f, p, n, sp, .18, "concrete")
    # 2 and 8: one cutaway room, two jobs
    X = 40
    b = [((X - 3.5 + i + .5, y + .5, -.1), (1, 1, .2), "oak", .01, None) for i in range(7) for y in range(-3, 2)]
    b += [((X, 2.1, 1.7), (7, .2, 3.4), "teal", .01, None), ((X, 1.35, 3.42), (7, 1.3, .26), "spruce", .03, None), ((X, 1.97, .14), (7, .08, .28), "cream", .01, None)]
    b += [((X - 3.5 + i + .5, 2.1, 3.55 + k + .5), (1, .2, 1), "glass" if i in (2, 4) and k in (1, 2) else "brickred", .02, "fit") for i in range(7) for k in range(7)]
    show(build_boxes("Room", b, jitter=.05), (72, 132), (426, 486))
    b = [((X, .75, .22), (1.7, 2.5, .24), "spruce", .03, None), ((X, 1.95, .75), (1.9, .12, 1.5), "spruce", .04, None), ((X, .75, .42), (1.55, 2.4, .2), "wool2", .06, None), ((X + 1.45, 1.6, .35), (.7, .6, .7), "oak", .03, None),
         ((X + 1.45, 1.6, .86), (.12, .12, .34), "gold", .01, None), ((X + 1.45, 1.6, 1.12), (.42, .42, .3), "lantern", .03, "fit"),
         ((X - 1.5, 1.98, 2.1), (.9, .06, 1.2), "yellow", .01, None), ((X - 1.5, 1.94, 2.2), (.5, .04, .5), "red", .01, None), ((X - 1.5, 1.94, 1.75), (.6, .04, .1), "white", .005, None)]
    b += [((X - 1.7, .2, .05), (.3, .6, .1), "white", .02, None), ((X - 1.35, .0, .10), (.3, .5, .2), "red", .04, None)]
    show(build_boxes("Bed", b), 72, 132)
    blanket = build_boxes("Blanket", [((0, 0, 0), (1.62, 1.7, .34), "roof_blue", .08, None), ((0, .82, .05), (1.64, .3, .32), "wool2", .08, None)])
    keyvec(blanket, "location", [(72, (X, .12, .66), C), (105, (X, .12, .66), "QUART"), (113, (X + .3, -1.3, .30), C)])
    show(blanket, 72, 132)
    dust(107, (X, .9, 3.2), 14, 1.3, .14, "white")
    hold(phone(), milo, "Arm.L", (-.06, -.68, .20), (math.radians(-12), 0, 0), 72, 132)
    b = [((X + .6, .45, .42), (1.9, .7, .84), "oak", .03, None), ((X + .6, .45, .87), (2.1, .85, .08), "spruce", .02, None), ((X + 1.3, .35, 1.0), (.18, .18, .2), "white", .02, None), ((X + .0, .3, .93), (.5, .36, .04), "wool2", .005, None),
         ((X - 1.1, 1.97, 2.15), (1.7, .06, 1.3), "white", .02, None), ((X - 1.1, 1.99, 2.15), (1.84, .06, 1.44), "metal", .02, None)]
    b += [((X - 1.75 + k * .165, 1.92, z), (.17, .04, .10), "red", .005, None) for k, z in enumerate((2.55, 2.5, 2.6, 2.4, 2.3, 2.12, 1.95, 1.72))]      # business is going great
    b += [((X + 1.6, 1.8, .5), (.5, .5, 1.0), "metalb", .03, None), ((X + 1.6, 1.8, 1.25), (.6, .5, .6), "leaves", .05, None)]
    show(build_boxes("Office", b), 426, 486)
    P(426, 486, X + .95, .3, .91, -20, .8)
    # 3-4: a date
    rose = build_boxes("Rose", [((0, 0, .0), (.03, .03, .40), "green", .005, None), ((0, 0, .24), (.14, .14, .14), "red", .03, None), ((.06, 0, .02), (.10, .03, .05), "green", .005, None)])
    hold(rose, cast["t1"], "Arm.R", (0, -.70, .16), (0, 0, 0), 132, 252)
    P(132, 198, 4.7, -3.2, 0, -30), P(198, 252, 1.4, -3.4, to=(2.4, -3.6)), P(0, 72, 2.9, -3.4, 0, 20), P(252, 318, 1.5, -3.3, to=(2.0, -3.5)), P(318, 372, 3.1, -3.5, 0, 10)
    # 7: vintage
    def loaf(bite=False):
        b = [((0, 0, 0), (.62, .28, .24), "bread", .06, None)] + [((-.18 + k * .18, 0, .125), (.05, .22, .02), "carrot", .005, None) for k in range(3)]
        b += [((x, y, z), (s, s * .9, .02 if abs(z) > .1 else s), "green", .006, None) for x, y, z, s in ((-.22, -.13, .04, .10), (.10, -.135, -.03, .12), (.24, -.13, .06, .07), (-.05, .05, .125, .10), (.20, -.04, .125, .12))]
        return build_boxes("Loaf", b)
    o = loaf()
    o.location = (3.52, -2.92, 1.22)
    o.rotation_euler[2] = math.radians(-14)
    o.scale = (1.25,) * 3
    show(o, 372, 426)
    slice_ = build_boxes("Slice", [((0, 0, 0), (.24, .06, .26), "bread", .02, None), ((0, 0, 0), (.19, .065, .20), "cream", .01, None), ((.04, -.01, .03), (.08, .06, .08), "green", .005, None), ((-.05, -.01, -.05), (.05, .06, .05), "green", .005, None)])
    hold(slice_, milo, "Arm.R", (0, -.72, .14), (0, 0, 0), 372, 426)
    r = random.Random(3)
    for k in range(6):                                                           # and it has friends
        o = build_boxes("Dust", [((0, 0, 0), (.035, .035, .03), "shadow", .005, None), ((0, 0, .02), (.07, .02, .008), "steam", .001, None)])
        a = r.uniform(0, 6)
        keyvec(o, "location", [(f, (3.52 + math.cos(a + (f - 372) * .3) * .45, -2.95 + math.sin(a + (f - 372) * .3) * .3, 1.5 + .12 * math.sin(a * 3 + f * .45)), L) for f in range(372, 427, 3)])
        show(o, 372, 426)
    # 9: the hoop
    b = [((3.2, 1.3, 1.9), (.18, .18, 3.8), "metalb", .02, None), ((3.2, 1.15, 3.7), (1.7, .1, 1.15), "white", .02, None), ((3.2, 1.08, 3.55), (.62, .04, .5), "red", .01, None), ((3.2, 1.06, 3.55), (.5, .04, .38), "white", .005, None)]
    b += [((3.2 + math.cos(a * .524) * .36, .62 + math.sin(a * .524) * .36, 3.25), (.17, .17, .06), "carrot", .01, None) for a in range(12)]
    b += [((3.2 + math.cos(a * .785) * (.34 - k * .05), .62 + math.sin(a * .785) * (.34 - k * .05), 3.12 - k * .15), (.04, .04, .15), "white", .005, None) for a in range(8) for k in range(3)]
    show(build_boxes("Hoop", b), 486, 546)
    ball = build_boxes("Ball", [((0, 0, 0), (.42, .42, .42), "carrot", .10, None), ((0, 0, 0), (.43, .43, .03), "shadow", .005, None), ((0, 0, 0), (.03, .43, .43), "shadow", .005, None)])
    keyvec(ball, "location", [(486, (2.45, -.9, 3.95), C), (500, (2.45, -.9, 3.95), "SINE"), (506, (3.2, .62, 3.75), "QUAD"), (516, (3.2, .55, .25), "QUART"), (522, (3.5, .0, 1.1), "QUAD"), (529, (3.8, -.6, .22), "LINEAR"), (546, (4.7, -1.5, .22), C)])
    keys(ball, "rotation_euler", 0, [(486, 0, C), (506, 0, L), (546, 7, C)])
    show(ball, 486, 546)
    # 10: how he is really doing
    b = [((4.0 + x, 2.4 + y, 22.0 + z), s, "cloud", .3, None) for x, y, z, s in ((0, -1.6, -3.0, (9, 5, 3.4)), (-4.6, -1, -2.2, (6, 5, 3)), (4.8, -1, -2.6, (7, 5, 3.2)), (0, -1, -.4, (8, 6, 3.4)), (1.6, -3.4, -3.8, (5, 3, 2)), (-2.4, -3.2, -3.4, (4, 2.6, 1.8)))]
    cl = build_boxes("Cloud_low", b)
    cl.visible_shadow = False
    show(cl, 546, 618)
    for k in range(5):
        f, x = 584 + k * 6, (2.9, 4.4, 3.4, 4.9, 3.1)[k]
        o = build_boxes("Drop", [((0, 0, 0), (.42, .42, .6), "tear", .10, None)])
        keyvec(o, "location", [(546, (x, -.8, 21), C), (f, (x, -.8, 21), "QUAD"), (f + 14, (x, -.8, .2), C)])
        show(o, f, min(618, f + 14))
        if f + 14 < 612:
            dust(f + 14, (x, -.8, .1), 8, 1.2, .16, "tear", k)
    # 11: the update
    for n, x in (("milo", -.06), ("t1", -.06), ("grandma", -.06), ("baker", -.06), ("t3", -.06)):
        hold(phone(), cast[n], "Arm.L", (x, -.68, .20), (math.radians(-12), 0, 0), 618, 696)
    # 13: two towers
    b = [((x, 84, 55), (11, 11, 130), "navy", .3, None) for x in (17, 30)]
    show(build_boxes("Not_towers", b), 750, 816)
    b = [((x, y, z), s, "cloud", .4, None) for x, y, z, s in ((10, 74, 42, (14, 5, 4)), (30, 72, 34, (15, 5, 4)), (24, 73, 37, (10, 5, 5)))]
    show(build_boxes("Cloud_band", b), 750, 816)
    # 14: for scale
    o = taxi()
    o.rotation_euler[2] = math.radians(90)
    keyvec(o, "location", [(816, (.0, -3.2, 0), L), (864, (4.4, -3.2, 0), C)])
    show(o, 816, 864)
    P(816, 864, 4.9, -5.0, to=(4.2, -5.2))
    # 18: the evidence
    b = [((0, 0, 0), (.50, .50, .05), "metal", .01, None)] + [((sx * .25, sy * .25, .05), (.06 if sx else .56, .06 if sy else .56, .10), "metal", .01, None) for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    b += [((-.12, .1, .05), (.12, .10, .05), "bread", .01, None), ((.1, -.08, .045), (.07, .07, .04), "red", .01, None)]
    tin = build_boxes("Tin", b)
    hold(tin, cast["grandma"], "Torso", (0, .30, .70), (math.radians(-52), 0, 0), 1050, 1110)
    for f, p in ((1050, (3.6, -4.6, 0)),):
        o = taxi()
        o.location, o.rotation_euler[2] = p, math.radians(74)
        show(o, 1050, 1110)
    # 19: the pillowcase
    b = [((0, 0, -.30), (.52, .05, .66), "cream", .02, None)] + [((x, -.028, z), (w, .01, h), "bread", .003, None) for x, z, w, h in ((-.1, -.2, .2, .14), (.12, -.42, .16, .18), (-.12, -.5, .12, .08), (.1, -.1, .1, .06))]
    hold(build_boxes("Pillowcase", b), milo, "Arm.L", (0, -.74, .06), (0, 0, 0), 1110, 1164)
    for k in range(5):
        o = build_boxes("Dust", [((0, 0, 0), (.09, .09, .08), "shadow", .012, None), ((0, 0, .05), (.18, .05, .02), "steam", .003, None)])
        a = r.uniform(0, 6)
        keyvec(o, "location", [(f, (3.0 + math.cos(a + (f - 1110) * .3) * .9, -4.7 + math.sin(a + (f - 1110) * .3) * .5, 3.2 + .5 * math.sin(a * 3 + f * .4)), L) for f in range(1110, 1165, 3)])
        show(o, 1110, 1164)
    # 20: a really good commercial
    for k in range(8):
        side, f = (1, -1)[k % 2], 1168 + k * 4
        o = build_boxes("Drop", [((0, 0, 0), (.07, .07, .11), "tear", .015, None)])
        x = 2.7 + side * .22
        keyvec(o, "location", [(1164, (x, -2.86, 2.85), C), (f, (x, -2.86, 2.85), "QUAD"), (f + 9, (x + side * .1, -2.9, .05), C)])
        show(o, f, f + 9)
    o = taxi("red")
    o.location, o.rotation_euler[2] = (4.55, .3, 0), math.radians(-24)
    show(o, 1164, 1218)
    P(1164, 1218, 1.8, -3.2, 0, 20), P(1218, 1284, 4.9, -3.2, to=(4.2, -3.4)), P(618, 696, 1.5, -3.2, 0, 20)
    # 24: everybody has something to hide
    body, _ = P(1386, END + 5, 10.0, .4, 0, -48, 21, peck=False)
    for a in range(3):                                                           # that was a lie too
        keys(body, "scale", a, [(1386, 21, C), (1424, 21, "BACK"), (1431, 27, C)])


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
# start, camera A>B, target A>B, lens, f-stop, focus (actor or point), faces to protect ("name" or "name@first-last"),
# optional stops on the way (frame, camera, target) and (from, to, amount) shakes
SHOTS = [
    dict(f=0, cam=((3.0, -7.6, .9), (3.0, -8.6, .8)), at=((3.0, -1.2, 1.9), (3.0, -1.2, 3.5)), mid=((18, (3.0, -7.7, .9), (3.0, -1.2, 2.2)), (40, (3.0, -8.0, .8), (3.0, -1.2, 2.5)), (50, (3.0, -8.5, .7), (3.0, -1.2, 3.5))), lens=25, fs=8, focus="milo", who=("milo", "t1@0-42", "t1@48-72"), shake=((42, 60, .22),)),
    dict(f=72, cam=((40.0, -5.4, 1.7), (40.0, -4.9, 1.8)), at=((40.0, 1.0, 1.55), (40.0, 1.0, 1.8)), lens=30, fs=5, focus="milo", who=("milo",), shake=((106, 124, .14),)),
    dict(f=132, cam=((3.1, -6.6, 1.5), (3.1, -6.3, 1.5)), at=((3.1, -2.3, 1.55), (3.1, -2.3, 1.6)), lens=29, fs=5, focus="t1", who=("t1", "girl")),
    dict(f=198, cam=((3.0, -7.6, .9), (3.0, -8.4, .8)), at=((3.0, -1.2, 1.9), (3.0, -1.2, 3.0)), mid=((219, (3.0, -7.7, .9), (3.0, -1.2, 2.0)), (229, (3.0, -8.3, .8), (3.0, -1.2, 2.9))), lens=25, fs=8, focus="girl", who=("t1@198-222", "t1@230-252", "girl"), shake=((222, 238, .2),)),
    dict(f=252, cam=((3.1, -7.4, 1.4), (3.1, -7.2, 1.4)), at=((3.15, -2.2, 1.95), (3.15, -2.2, 2.15)), lens=28, fs=5.6, focus="milo", who=("milo", "grandma@252-274", "grandma@280-318"), shake=((274, 288, .12),)),
    dict(f=318, cam=((3.05, -7.1, 1.55), (3.05, -6.7, 1.55)), at=((3.05, -2.3, 1.55), (3.05, -2.3, 1.55)), lens=29, fs=5.6, focus="jax", who=("jax", "t3", "milo")),
    dict(f=372, cam=((3.05, -6.7, 1.6), (3.05, -6.3, 1.6)), at=((3.05, -2.3, 1.55), (3.05, -2.3, 1.55)), lens=29, fs=5, focus="baker", who=("baker", "milo")),
    dict(f=426, cam=((40.0, -5.4, 1.7), (40.0, -4.9, 1.7)), at=((39.95, .8, 1.6), (39.95, .8, 1.6)), lens=30, fs=5, focus="boss", who=("boss", "milo")),
    dict(f=486, cam=((3.15, -8.4, 1.3), (3.15, -7.9, 1.3)), at=((3.15, -.5, 2.3), (3.15, -.5, 2.3)), lens=27, fs=6.3, focus="milo", who=("milo", "sales0", "sales1")),
    dict(f=546, cam=((3.0, -8.2, .9), (3.0, -9.2, .7)), at=((3.0, 0, 2.6), (3.6, 0, 11.5)), mid=((564, (3.0, -8.3, .9), (3.0, 0, 2.7)), (590, (3.0, -9.0, .7), (3.5, 0, 10.6))), lens=24, fs=11, focus="milo", who=("milo@546-566", "jax@546-566"), shake=((567, 594, .3),)),
    dict(f=618, cam=((3.05, -7.4, 1.5), (3.05, -6.7, 1.5)), at=((3.05, -1.9, 1.55), (3.05, -1.9, 1.5)), lens=28, fs=6.3, focus="milo", who=("milo", "t1", "grandma")),
    dict(f=696, cam=((3.6, -33, 10), (3.6, -35, 12)), at=((3.9, 0, 9.5), (3.9, 0, 9.5)), lens=30, fs=16, focus="milo", who=("milo@715-750",), shake=((700, 730, .5),)),
    dict(f=750, cam=((3.4, -13, 16.5), (3.4, -11.6, 16.5)), at=((3.4, 2, 16.6), (3.4, 2, 16.6)), lens=28, fs=11, focus="milo", who=("milo",)),
    dict(f=816, cam=((3.3, -10.0, .8), (3.3, -11.2, .9)), at=((3.3, 0, 2.9), (3.3, 0, 5.5)), lens=25, fs=11, focus=(3.3, -2, 1), who=()),
    dict(f=864, cam=((3.5, -20, 11), (3.5, -19, 11)), at=((3.5, 2, 19), (3.5, 2, 18.8)), lens=26, fs=16, focus="milo", who=("milo", "mayor@890-930"), shake=((880, 896, .3),)),
    dict(f=930, cam=((3.6, -20, 11), (3.6, -19, 11)), at=((3.6, 2, 19.5), (3.6, 2, 19.5)), lens=28, fs=16, focus="mayor", who=("mayor@930-964",), shake=((966, 986, .5),)),
    dict(f=990, cam=((3.4, -11, 16.2), (3.4, -13, 9.8)), at=((3.4, 2, 15.6), (3.4, 2, 9.6)), mid=((1020, (3.4, -10.4, 16.2), (3.4, 2, 15.6)), (1030, (3.4, -12.8, 10.0), (3.4, 2, 9.8))), lens=28, fs=11, focus="milo", who=("milo@990-1024", "milo@1030-1050")),
    dict(f=1050, cam=((3.4, -18.5, 4.2), (3.4, -17.8, 4.2)), at=((3.4, -2, 5.0), (3.4, -2, 4.9)), lens=29, fs=11, focus="milo", who=("milo", "grandma")),
    dict(f=1110, cam=((3.4, -14.2, 3.4), (3.4, -13.0, 3.2)), at=((3.4, -2, 3.9), (3.4, -2, 3.4)), lens=28, fs=8, focus="milo", who=("milo", "baker")),
    dict(f=1164, cam=((3.05, -8.0, 1.6), (3.05, -6.2, 1.5)), at=((3.05, -2.3, 2.2), (3.05, -2.3, 1.55)), mid=((1196, (3.05, -7.7, 1.6), (3.05, -2.3, 2.15)), (1206, (3.05, -6.3, 1.5), (3.05, -2.3, 1.55))), lens=28, fs=5.6, focus="milo", who=("milo",)),
    dict(f=1218, cam=((3.05, -7.4, 1.5), (3.05, -6.9, 1.5)), at=((3.05, -1.9, 1.6), (3.05, -1.9, 1.55)), lens=28, fs=6.3, focus="milo", who=("milo", "jax", "grandma")),
    dict(f=1284, cam=((3.1, -5.3, 1.65), (3.1, -4.3, 1.65)), at=((3.1, -2.4, 1.6), (3.1, -2.4, 1.6)), lens=30, fs=4, focus="milo", who=("milo",)),
    dict(f=1344, cam=((3.0, -7.4, .9), (3.0, -8.6, .8)), at=((3.0, -1.2, 1.7), (3.0, -1.2, 4.0)), mid=((1347, (3.0, -7.4, .9), (3.0, -1.2, 1.7)), (1357, (3.0, -8.4, .8), (3.0, -1.2, 3.9))), lens=25, fs=8, focus="milo", who=("milo@1356-1386",), shake=((1349, 1366, .24),)),
    dict(f=1386, cam=((4.0, -17.5, 16), (4.0, -16.5, 16)), at=((4.0, 2, 15.6), (4.0, 2, 15.6)), lens=28, fs=16, focus="milo", who=("milo@1386-1424",)),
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
        keyvec(cam, "location", [(f0, s["cam"][0], "SINE"), *((f, p, "SINE") for f, p, _ in s.get("mid", ())), (f1, s["cam"][1], "CONSTANT")])
        keyvec(tgt, "location", [(f0, s["at"][0], "SINE"), *((f, p, "SINE") for f, _, p in s.get("mid", ())), (f1, s["at"][1], "CONSTANT")])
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
            who, _, span = spec.partition("@")
            first, _, last = span.partition("-")
            lo, hi, notes = [9, 9], [-9, -9], []
            for f in range(int(first or s["f"]), int(last or f1), 4):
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
                mid = mw @ (Vector((0, 4, 4.4)) * PX)                    # the front of the face
                hit, loc, _, _, ob, _ = sc.ray_cast(dg, eye, (mid - eye).normalized())
                if hit and not ob.hide_render and (loc - mid).length > .5 * rig.pose.bones["Head"].matrix.to_scale()[0] and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Drop")):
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
    mp4_settings(sc, out / "in_this_town_taller.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_taller.mp4"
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
    cast = cast_and_animate()
    build_action_props(cast)
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_taller.blend"))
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
