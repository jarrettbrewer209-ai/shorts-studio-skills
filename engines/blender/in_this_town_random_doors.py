"""In This Town: "Every door goes somewhere random" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, eleven places in one city, all in daylight).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_random_doors.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 1420             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.05-02.60  In this town, every door goes somewhere random.
    02.85-05.60  I just wanted to brush my teeth. Now I'm on the subway.
    05.85-08.40  Grandma opened her fridge. Now she lives at the beach.
    08.60-10.90  Dave opened his closet. Dave is on the moon.
    11.10-14.10  Monday, I got to work in four seconds. Tuesday, I got a roof.
    14.35-17.10  The baker opened his oven. Fourteen people walked out.
    17.35-19.80  Then Jax figured it out. You have to knock.
    20.10-21.80  One knock, pizza.
    22.10-23.80  Two knocks, the park.
    24.10-26.90  Nine knocks, your ex's house. Don't do nine.
    27.10-29.90  So I stopped paying rent. I live in the cereal aisle now.
    30.10-32.60  But there's one red door nobody can figure out.
    32.85-35.40  I knocked once. And something knocked back.
    35.60-38.20  So I opened it. And I saw a guy in an orange hoodie.
    38.35-40.90  Looking through a red door. At a guy in an orange hoodie.
    41.10-43.40  I waved. He waved. And the guy behind me waved.
    43.60-45.30  So I threw my sandwich at him.
    45.80-46.30  Ow.
    47.10-49.40  And that's when I had the worst idea of my life.
    49.65-50.60  I kicked him.
    51.30-53.40  And I went through every door in town.
    53.90-55.30  ...Hi, Dave.
    55.60-58.00  He said, "There's one more door up here."
    58.35-59.80  My bathroom. Finally.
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
    p = argparse.ArgumentParser(prog="in_this_town_random_doors.py", description="Build and render the short.")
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
    t["sand"] = speckle("sand", ["e6cf96", "ecd7a2", "dfc589", "f0ddb0"])
    t["moon"] = speckle("moon", ["9a9ca4", "a6a8b0", "8d8f98", "b0b2ba"])
    t["water"] = speckle("water", ["2f8fc4", "3a9ccf", "2a84b8", "56b0dc"])
    t["wallp"] = np.tile(hexc("e9dcc0"), (16, 16, 1))
    t["wallp"][:, ::8] = t["wallp"][:, 1::8] = hexc("d9c49c")
    t["tile"] = np.tile(hexc("eef0ea"), (16, 16, 1)) * (.96 + .04 * rng("tile").random((16, 16, 1)))
    t["tile"][::8] = t["tile"][:, ::8] = hexc("c3c9c6")
    t["checker"] = np.array([[hexc(("d8433b", "f4efe4")[(i // 8 + j // 8) % 2]) for j in range(16)] for i in range(16)])
    for name, c in (("space", "030409"), ("star", "fff6d8"), ("litdoor", "c81e1a"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "water": (.05, .12, 0), "star": (3.0, .5, 0), "space": (0, 1, 0), "litdoor": (.22, .5, 0), "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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


# ------------------------------------------------------------------------------------------ the rest of the city
# every place is its own little stage, far away from the others: the number is where its middle is on the x axis
BATH, SUBWAY, BEACH, PARK, DINER, EX, BAKERY, MARKET, HALL, CELLAR, MOON, RED = 200, 280, 400, 520, 640, 700, 760, 820, 880, 940, 2400, 1200
ROOF, ROOFZ = 9.6, 18.9                                     # the top of the corner building
STEP = 5.0                                                  # the red room repeats every 5 m, forever


def room(p, X, wall, floor, hole=None, up="brickred", w=13.0, h=3.4):
    """A dollhouse room: back wall at y = 0 (with an optional doorway), floor, and the house above it."""
    if hole:
        cx, hw, hh = hole
        a, b = X - w / 2, X + w / 2
        p += [(((a + X + cx - hw) / 2, .15, h / 2), (X + cx - hw - a, .3, h), wall, .01, None), (((b + X + cx + hw) / 2, .15, h / 2), (b - X - cx - hw, .3, h), wall, .01, None),
              ((X + cx, .15, (h + hh) / 2), (hw * 2, .3, h - hh), wall, .01, None)]
    else:
        p.append(((X, .15, h / 2), (w, .3, h), wall, .01, None))
    p.append(((X, -5, -.1), (w, 10.6, .2), floor, .01, None))
    p.append(((X, -.05, h + .15), (w, .7, .3), "spruce", .03, None))
    p.append(((X, .15, h + 3.8), (w, .3, 7), up, .01, None))
    p += [((X - 5 + k * 2.5, -.02, h + 2.0 + j * 2.6), (1.3, .1, 1.6), "glass", .02, "fit") for k in range(5) for j in range(2)]
    p.append(((X, -.03, .1), (w, .08, .2) if not hole else (.01, .01, .01), "white", .01, None))


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 31, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (PARK, 34, 0)
    o2 = bpy.data.objects.new("Skyline2", ob.data)
    bpy.context.scene.collection.objects.link(o2)
    o2.location, o2.scale = (BEACH - 4, 120, -1), (1.5, 1.5, 1.5)


def build_sets():
    b, p = [], []
    # --- the bathroom door, and what is behind it
    room(p, BATH, "teal", "oak", (.62, .62, 2.25))
    p += [((BATH - 2.0, -.02, 1.95), (.8, .06, 1.0), "gold", .02, None), ((BATH - 2.0, -.06, 1.95), (.66, .04, .86), "cream", .01, None), ((BATH - 2.0, -.09, 1.9), (.34, .03, .3), "bread", .02, None)]
    p += [((BATH - .55, -1.6, .012), (2.3, 1.5, .03), "red", .01, None), ((BATH - .55, -1.6, .02), (2.0, 1.2, .03), "cream", .01, None)]
    p += [((BATH + 2.2, -.5, .5), (.5, .5, 1.0), "spruce", .03, None), ((BATH + 2.2, -.5, 1.2), (.3, .3, .5), "leaves", .06, None)]
    p += [((BATH, 5.2, 2.5), (16, .3, 6), "tile", .01, None), ((BATH, 3, -.1), (16, 5.2, .2), "concrete", .01, None)]
    # --- subway platform
    X = SUBWAY
    p += [((X, -4, -.1), (26, 10, .2), "concrete", .01, None), ((X, .75, .015), (26, .5, .05), "yellow", .01, None), ((X, 3.2, -1.2), (26, 4.6, .3), "dirt", .01, None), ((X, 6.0, 3.0), (26, .4, 9), "tile", .01, None),
          ((X, 5.75, 3.2), (26, .15, .5), "green", .01, None), ((X, -1, 7.2), (26, .5, .5), "metalb", .03, None), ((X, 3, 6.6), (26, 6.5, .4), "stone", .02, None)]
    p += [((X + s, y, -.95), (26, .1, .14), "metal", .01, None) for s, y in ((0, 2.3), (0, 3.9))]
    for x in (-3.2, 3.2):
        p += [((X + x, .1, 3.3), (.42, .42, 6.6), "roof_green", .03, None), ((X + x, -.13, 2.6), (1.1, .08, .5), "navy", .02, None), ((X + x - .3, -.19, 2.6), (.3, .05, .3), "red", .05, None), ((X + x + .2, -.19, 2.6), (.5, .04, .08), "white", .01, None)]
    p += [((X + k * 3.0, 1.6, 6.3), (1.6, .3, .12), "lantern", .02, None) for k in (-2, -1, 0, 1, 2)]
    p += [((X - 2.4, -.3, .48), (1.5, .5, .1), "oak", .02, None)] + [((X - 2.4 + s * .6, -.3, .22), (.1, .4, .44), "metalb", .01, None) for s in (-1, 1)]
    # --- beach
    X = BEACH
    p += [((X, -6, -.5), (90, 20, 1), "sand", .02, None), ((X, 6.0, -.62), (90, 6, 1), "sand", .02, None), ((X, 104, -.66), (400, 200, 1), "water", .02, [(0, 0, 100, 50)] * 6), ((X, 4.3, -.13), (90, .5, .06), "white", .02, None), ((X, 6.4, -.12), (90, .25, .06), "white", .02, None)]
    p += [((X + 1.95, -.2, 1.5), (.09, .09, 3.0), "white", .01, None)]
    for k in range(4):                                      # parasol
        p.append(((X + 1.95, -.2, 2.9 + k * .16), (2.6 - k * .6, 2.6 - k * .6, .17), ("red", "white")[k % 2], .03, None))
    for x, y, h in ((-4.2, 1.5, 4.2), (4.6, 3.0, 5.0)):     # palms
        p += [((X + x + k * .07, y, .3 + k * .6), (.34 - k * .015, .34 - k * .015, .62), "log", .03, None) for k in range(int(h / .6))]
        t = X + x + int(h / .6) * .07
        p += [((t + dx * q, y + dy * q, h + .25 - .13 * q * q), (.9 if dx else .4, .9 if dy else .4, .12), "leaves", .02, None) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) for q in (.4, 1.1, 1.7)]
    p += [((X - 9, 40, .4), (7, 2.4, 1.4), "red", .1, None), ((X - 9, 40, 1.5), (5, 2.0, 1.2), "white", .08, None), ((X - 9, 40, 4), (.2, .2, 5), "log", .02, None), ((X - 7.6, 40, 4.4), (2.6, .1, 3), "cream", .02, None)]
    p += [((X - 1.9, -3.0, .22), (.44, .44, .44), "white", .12, None), ((X - 1.9, -3.0, .22), (.47, .16, .47), "red", .1, None)]
    p += [((X - 2.4 + i * .28, -.6 + j * .28, .14 + k * .28), (.28, .28, .28), "sand", .02, None) for i in range(4) for j in range(3) for k in range(2 + (i in (0, 3))) ]
    # --- park
    X = PARK
    for x in range(-10, 10):
        for y in range(-10, 14):
            pond = 1 <= y <= 5 and -7 <= x <= -1
            b.append(((X + x + .5, y + .5, -.5 - .25 * pond), (1, 1, 1), "water" if pond else "path" if x in (0, 1) and y < 3 or y in (-3, -2) else "grass_top", .01, "fit"))
    p.append(((X, 60, -.6), (100, 160, 1), "grass_top", .01, None))
    for x, y, m in ((-4.4, 7.5, "leaves"), (3.6, 1.6, "leaves_pink"), (6.5, 5, "leaves"), (-7.5, -.5, "leaves_pink"), (1.5, 9.5, "leaves")):
        r = random.Random(int(x * 9 + y))
        p.append(((X + x, y, 1.3), (.45, .45, 2.8), "log", .03, None))
        b += [((X + x + i, y + j, 3.1 + k), (1.02, 1.02, 1.02), m, .03, "fit") for i in (-1, 0, 1) for j in (-1, 0, 1) for k in range(3) if abs(i) + abs(j) + (k == 2) < 3 and r.random() < .93]
    p += [((X + 1.75, -.4, .5), (1.9, .5, .1), "oak", .02, None), ((X + 1.75, -.15, .9), (1.9, .1, .5), "oak", .02, None)] + [((X + 1.75 + s * .8, -.35, .22), (.1, .45, .44), "metalb", .01, None) for s in (-1, 1)]
    p += [((X - 3.4 + q * .9, 3.0, .02), (.4, .4, .06), "leaves", .02, None) for q in range(3)]
    # --- diner
    X = DINER
    room(p, X, "cream", "checker", up="bluestone")
    p += [((X, -.75, .55), (8, .8, 1.1), "red", .04, None), ((X, -.78, 1.14), (8.2, 1.0, .1), "white", .03, None), ((X, -1.17, .55), (8, .06, .12), "metal", .02, None)]
    p += [((X - 1.6, -.03, 2.35), (2.4, .08, 1.0), "black", .03, None)] + [((X - 2.4 + k * .55, -.09, 2.35 + .16 * (-1) ** k), (.34, .04, .12), ("petal", "white", "red", "green")[k], .01, None) for k in range(4)]
    p += [((X + 1.5, -.04, 2.35), (1.5, .08, 1.1), "red", .04, None), ((X + 1.5, -.10, 2.45), (1.0, .06, .22), "petal", .02, None), ((X + 1.5, -.10, 2.2), (.6, .06, .28), "petal", .02, None), ((X + 1.5, -.10, 2.0), (.24, .06, .2), "petal", .02, None)]
    p += [((X + k * 1.7, -1.6, 3.0), (.5, .5, .3), "red", .06, None) for k in (-1, 0, 1)] + [((X + k * 1.7, -1.6, 2.83), (.34, .34, .1), "lantern", .02, None) for k in (-1, 0, 1)] + [((X + k * 1.7, -1.6, 4.4), (.04, .04, 2.6), "black", .005, None) for k in (-1, 0, 1)]
    # --- the ex
    X = EX
    room(p, X, "rose", "spruce", up="creamstone")
    p += [((X + 1.5, -.03, 2.3), (1.0, .06, 1.0), "gold", .02, None), ((X + 1.5, -.07, 2.3), (.84, .04, .84), "white", .01, None)]
    p += [((X + 1.5 + i * .13, -.10, 2.55 - j * .13), (.13, .03, .13), "red", .005, None) for j, row in enumerate((".#.#.", "#####", "#####", ".###.", "..#..")) for i, q in enumerate(row, -2) if q == "#"]
    p += [((X + 1.5 + (.13 if k % 2 else -.03), -.13, 2.62 - k * .13), (.06, .02, .15), "black", .003, None) for k in range(5)]           # broken
    p += [((X, -2.2, .012), (4.4, 2.6, .03), "lilac", .01, None)]
    p += [((X + 2.35, -.5, .9), (.12, .12, 1.8), "gold", .01, None), ((X + 2.35, -.5, 1.9), (.6, .6, .5), "lantern", .04, None)]
    # --- the bakery kitchen
    X = BAKERY
    room(p, X, "brickred", "stone", (.55, .75, 2.1), up="creamstone")
    p += [((X + .55 + s * .95, -.25, 1.05), (.42, .6, 2.1), "cobble", .04, None) for s in (-1, 1)] + [((X + .55, -.25, 2.35), (2.6, .7, .55), "cobble", .05, None), ((X + .55, -.12, 4.6), (1.5, .5, 4.0), "cobble", .05, None)]
    p += [((X + .55, 2.2, 1.2), (3, .2, 3), "darkbrick", .01, None), ((X + .55, 1.2, 2.4), (3, 2.2, .2), "darkbrick", .01, None), ((X + .55, 1.2, -.05), (3, 2.2, .1), "darkbrick", .01, None)]
    p += [((X + .55 + s * 1.0, 1.2, 1.2), (.2, 2.2, 2.6), "darkbrick", .01, None) for s in (-1, 1)] + [((X + .55 + s * .55, 1.5, .25), (.22, .3, .5), "lityellow", .03, None) for s in (-1, 1)] + [((X + .55 + s * .7, 1.6, .5), (.18, .2, .5), "litred", .03, None) for s in (-1, 1)]
    p += [((X - 2.3, -.3, z), (1.5, .55, .08), "oak", .02, None) for z in (1.1, 1.7, 2.3)] + [((X - 2.8 + k * .33, -.35, z + .14), (.28, .3, .2), "bread", .06, None) for z in (1.1, 1.7, 2.3) for k in range(4)]
    # --- supermarket
    X = MARKET
    room(p, X, "white", "tile", up="bluestone")
    r = random.Random(4)
    cols = ("red", "yellow", "green", "lilac", "kidtop", "hoodie", "petal", "roof_blue", "white")
    for z in (.25, 1.0, 1.75, 2.5):
        p.append(((X, -.45, z - .06), (9.6, .8, .08), "metal", .01, None))
        x = -4.7
        while x < 4.6:
            w, h, c = r.uniform(.28, .42), r.uniform(.46, .6), r.choice(cols)
            n = r.randint(1, 3)
            for _ in range(n):
                p += [((X + x + w / 2, -.62, z + h / 2), (w - .03, .26, h), c, .01, None), ((X + x + w / 2, -.76, z + h * .42), (w * .55, .03, h * .34), "bread" if c != "bread" else "white", .02, None), ((X + x + w / 2, -.76, z + h * .8), (w * .7, .03, h * .12), "white" if c != "white" else "red", .005, None)]
                x += w
    p += [((X, -.3, 3.05), (3.6, .1, .55), "green", .03, None)] + [((X - 1.2 + k * .4, -.38, 3.05 + .06 * (k % 2)), (.26, .05, .24), "white", .02, None) for k in range(7)]
    # --- the hallway with all the doors
    X = HALL
    room(p, X, "roof_green", "oak", up="stone")
    p += [((X, -2.4, .012), (12, 1.7, .03), "rose", .01, None), ((X, -.05, 1.0), (13, .1, .1), "cream", .02, None)]
    p += [((X + x, -.18, 2.75), (.26, .26, .32), "lantern", .03, None) for x in (-2.9, -1.0, 1.0, 2.9)]
    # --- the cellar with the red door
    X = CELLAR
    room(p, X, "cobble", "concrete", up="brickred")
    p += [((X, -.22, 3.05 - k * .3), (13, .16, .16), ("metal", "roof_green")[k], .03, None) for k in range(2)] + [((X + x, -.24, 2.9), (.12, .22, .7), "metalb", .01, None) for x in (-2.4, 1.6, 4)]
    p += [((X - 1.75, -.3, .55), (.7, .55, 1.1), "red", .04, None), ((X - 1.75, -.3, 1.9), (.18, .18, 1.7), "metal", .02, None), ((X - 1.75, -.6, .7), (.3, .06, .3), "gold", .03, None)]
    p += [((X + 2.1, -.45, .32), (.8, .7, .62), "cardboard", .02, None), ((X + 2.1, -.45, .92), (.6, .6, .5), "cardboard", .02, None), ((X + 1.35, -.35, .22), (.5, .5, .42), "cardboard", .02, None)]
    p += [((X + .1, -.3, 2.86), (.3, .3, .24), "lantern", .03, None)]
    # --- the moon
    X = MOON
    p += [((X, 40, 40), (300, 1, 260), "space", .01, None), ((X, 14, -.5), (300, 60, 1), "moon", .02, None)]
    r = random.Random(9)
    for _ in range(150):
        s = r.uniform(.10, .34)
        p.append(((X + r.uniform(-34, 34), 39.2, r.uniform(2, 60)), (s, .05, s), "star", .005, None))
    for x, y, q in ((-3.2, 3, 1.6), (2.9, 5, 2.0), (-1.0, 9, 2.4), (-2.4, -3.6, .8), (6, 10, 2.2)):                    # craters
        p += [((X + x + math.cos(t * .785) * q, y + math.sin(t * .785) * q, .06), (q * .72, q * .5, .3), "moon", .06, None) for t in range(8)] + [((X + x, y, .012), (q * 1.4, q * 1.4, .03), "metalb", .01, None)]
    p += [((X + r.uniform(-9, 9), r.uniform(11, 20), .3), (r.uniform(1, 3), 2, r.uniform(.8, 2.6)), "moon", .1, None) for _ in range(9)]
    earth = []
    for i in range(-5, 6):                                  # home
        for j in range(-5, 6):
            for k in range(-5, 6):
                q = i * i + j * j + k * k
                if 20 < q <= 30 and j < 2:
                    land = math.sin(i * 1.1 + 2) + math.cos(k * .9 + i * .5) > .55
                    earth.append(((X - 3.6 + i * .8, 34 + j * .8, 17 + k * .8), (.8, .8, .8), "cloud" if abs(k) == 5 else "grass_top" if land else "water", .02, "fit"))
    build_boxes("Earth", earth, jitter=.06).visible_shadow = False
    # --- the red rooms, one after the other
    X = RED
    left, right, top = [], [], []
    for n in range(-7, 13):
        y, q = n * STEP, []
        q += [((X + s * 1.75, y + 1.6, 1.8), (1.9, .24, 3.6), "wallp", .01, None) for s in (-1, 1)] + [((X, y + 1.6, 3.0), (1.6, .24, 1.2), "wallp", .01, None)]
        q += [((X + s * .87, y + 1.6, 1.2), (.16, .36, 2.4), "litdoor", .02, None) for s in (-1, 1)] + [((X, y + 1.6, 2.46), (1.9, .36, .16), "litdoor", .02, None)]
        top += [((X, y - .9, 3.68), (5.6, STEP, .12), "white", .01, None), ((X, y - .3, 3.55), (.7, .7, .10), "lantern", .02, None), ((X, y - .9, .012), (1.5, 3.4, .03), "red", .01, None)]
        o = build_boxes("Redroom", q)
        o.visible_shadow = False                            # the sun shines right through these walls
        show(o, *((0, 852), (918, 1044), (1092, END + 9)) if n == -1 else ((0, 918), (1044, 1092), (1188, END + 9)) if n == 0 else ((0, END + 9),))       # out of the way of the camera
        left += [((X - 2.72, y - .9, 1.8), (.16, STEP, 3.6), "wallp", .01, None), ((X - 2.60, y - .9, .12), (.08, STEP, .24), "cream", .01, None)]
        right += [((X + 2.72, y - .9, 1.8), (.16, STEP, 3.6), "wallp", .01, None), ((X + 2.60, y - .9, .12), (.08, STEP, .24), "cream", .01, None), ((X + 2.6, y - .9, 2.0), (.06, .8, 1.0), "gold", .02, None), ((X + 2.56, y - .9, 2.0), (.04, .64, .84), "teal", .01, None)]
    for name, boxes in (("Redroom_top", top), ("Redroom_left", left), ("Redroom_right", right)):
        o = build_boxes(name, boxes)
        o.visible_shadow = False                            # the sun shines right through these walls
        if name == "Redroom_left":
            show(o, (0, 1188), (1230, END + 9))
    p += [((X, 0, -.1), (44, 160, .2), "oak", .01, None)]
    build_boxes("Sets_blocks", b, jitter=.06)
    build_boxes("Sets_props", p, jitter=.04)
    build_skyline()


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
AWAY = dict(x=0, y=25, z=-60, big=1)                        # under the ground, where nobody can see
FROZEN = []
QUEUE = 8.4                                                 # for the kick they stand closer together
KNOCK = (800, 822)                                          # his, and then the other one


def frozen(f):
    return False


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("boss", BOSS, 1.04), ("girl", GIRL, .95),
          ("m1", MILO, 1), ("m2", MILO, 1), ("m3", MILO, 1), ("b1", MILO, 1), ("b2", MILO, 1))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("6fae7a", "7c2f26"), ("d8c39a", "33241c"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, beard=0, frames=None, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -60), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, boss, girl, m1, m2, m3, b1, b2 = (c[n] for n in "milo jax baker grandma boss girl m1 m2 m3 b1 b2".split())
    t0, dave, t2, t3 = (c[f"t{i}"] for i in range(4))
    milos = ((milo, 0), (m1, 1), (m2, 2), (m3, 3), (b1, -1), (b2, -2))           # him, the ones in front, the ones behind
    everyone = list(c.values())
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0, big=1)

    def place(a, f, x, y, z=0, yaw=0, **k):
        a.put(f, **{**rest, "x": x, "y": y, "z": z, "yaw": yaw, **k})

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

    # 1 | 0-66 | "In this town, every door goes somewhere random."
    cut(0, milo)
    place(milo, 0, BATH - .60, -3.1, 0, 14, armL=10, outL=10, armR=84, outR=14, mouth=1.2, eyes=1.6, brow=1.4)      # starts in the middle of the crash
    milo.to(0, 5, "QUAD", z=.55, x=BATH - .68, armL=150, armR=150, outL=40, outR=40, mouth=1.8, eyes=1.9, brow=1.7, lean=10)
    milo.to(5, 10, "QUAD", z=0)
    milo.to(12, 16, turn=48, lean=-10, armL=60, armR=60, outL=50, outR=50)      # that is a train
    milo.shake(17, 38, "side", 5)
    milo.to(42, 46, yaw=6, turn=-6, lean=0, eyes=1.0, brow=.1, mouth=.2, mouthw=1.5, armL=10, armR=84, outL=10, outR=10)    # every morning

    # 2 | 66-138 | "I just wanted to brush my teeth. Now I'm on the subway."
    cut(66, milo, boss, t3, t0)
    place(milo, 66, SUBWAY - .1, -2.3, 0, 0, armR=112, outR=-6, eyes=.9, brow=.2, mouth=.7, mouthw=1.5)
    wave(milo, 67, 91, "outR", -14, 4, 3)
    milo.to(94, 98, eyes=1.6, brow=1.4, mouth=.3, look=.4)
    milo.to(108, 111, look=-.4)
    milo.to(118, 122, look=0, armR=40, eyes=.7, brow=-.1, mouth=.3, mouthw=1.4)
    for a, x, y, yaw in ((boss, 1.05, -1.3, -44), (t3, 1.75, -2.0, -50), (t0, -1.3, -2.4, 40)):
        place(a, 66, SUBWAY + x, y, 0, yaw, eyes=1.1, brow=.6, mouth=.2, armL=70 if a is boss else 10)
        a.to(86, 92, lean=-8, eyes=1.5, brow=1.3)

    # 3 | 138-204 | "Grandma opened her fridge. Now she lives at the beach."
    cut(138, grandma)
    place(grandma, 138, BEACH - .75, -.3, 0, 10, eyes=1.6, brow=1.4, mouth=1.0, mouthw=.8, armL=30, armR=30, outL=40, outR=40)
    grandma.to(146, 150, turn=30)
    grandma.to(156, 160, turn=-20, mouth=.8, mouthw=1.8, eyes=1.0)
    grandma.put(166, x=BEACH + .55, y=-1.8, yaw=-14, z=.08, legL=86, legR=86, lean=-22, armL=70, outL=-12, armR=20, outR=30, turn=0, nod=8, eyes=.8, brow=.3, mouth=.5, mouthw=1.9)
    grandma.to(166, 171, "BACK", z=-.16)
    grandma.to(180, 184, armL=104, mouth=.3, mouthw=.6)                          # sip

    # 4 | 204-264 | "Dave opened his closet. Dave is on the moon."
    cut(204, dave)
    place(dave, 204, MOON - .1, -1.4, 0, 0, armL=30, armR=30, outL=40, outR=40, mouth=.4, mouthw=1.4, brow=.8, eyes=1.3)
    dave.to(210, 214, turn=34, eyes=1.7, brow=1.6)
    dave.to(222, 226, turn=-30)
    dave.to(232, 235, "SINE", turn=0, sq=.84)
    dave.to(235, 238, "SINE", sq=1.1)
    dave.to(235, 250, "QUART", z=1.0, armL=120, armR=120, legL=20, legR=-20, mouth=1.8, mouthw=1.0)                      # one small step
    dave.to(250, 264, "SINE", z=.55, roll=10)

    # 5 | 264-342 | "Monday, I got to work in four seconds. Tuesday, I got a roof."
    cut(264, milo)
    place(milo, 264, ROOF - .75, 8.0, ROOFZ, 0, armR=10, outR=4, mouth=.8, mouthw=1.7, brow=.6)
    milo.walk(265, 297, ROOF - .05, 6.3)
    milo.to(298, 301, yaw=0)
    talk(milo, 300, 312, .8)
    milo.to(313, 318, nod=30, lean=12, eyes=1.7, brow=1.6, mouth=.4, mouthw=.7)       # looks down
    milo.to(324, 328, nod=0, lean=-14, armL=70, armR=70, outL=70, outR=70, mouth=2.0, mouthw=1.0)
    wave(milo, 328, 341, "outL", 40, 80, 3)

    # 6 | 342-414 | "The baker opened his oven. Fourteen people walked out."
    line = (t0, girl, t2, boss, t3, t0, girl)
    cut(342, baker, t0, girl, t2, boss, t3)
    place(baker, 342, BAKERY - .95, -1.7, 0, 26, eyes=1.7, brow=1.6, mouth=1.2, mouthw=.8, armR=80, outR=20, armL=40, outL=30)
    baker.to(362, 366, turn=20, armL=90, armR=90, outL=60, outR=60, mouth=.6)
    baker.to(394, 398, turn=-26, eyes=1.0, brow=.2, mouth=.2, mouthw=1.6, armL=10, armR=10)
    for a in (t2, boss, t3):
        a.put(342, **AWAY)
    for i, a in enumerate(line):
        f = 342 + i * 10
        a.put(f, **{**rest, "x": BAKERY + .55, "y": .9, "yaw": 0, "brow": .5, "eyes": 1.1, "mouth": .5})
        if f + 26 < 414:
            a.walk(f, f + 12, BAKERY + .6, -1.0, step=6)
            a.walk(f + 13, min(f + 38, 412) if i < 5 else 412, BAKERY + 3.2, -1.7, step=6)
            if f + 39 < 402 and i < 2:
                a.put(f + 39, **AWAY)

    # 7 | 414-480 | "Then Jax figured it out. You have to knock."
    cut(414, jax, milo)
    place(jax, 414, HALL + .55, -1.75, 0, -20, armR=30, mouth=.7, mouthw=1.7, brow=.7, armL=150, outL=-10)
    talk(jax, 416, 434, 1.1)
    jax.to(438, 442, yaw=-150, armL=95, outL=-10, armR=5)
    for k in range(3):                                                            # knock knock knock
        jax.to(444 + k * 6, 446 + k * 6, "SINE", armL=78)
        jax.to(446 + k * 6, 449 + k * 6, "SINE", armL=98)
    jax.to(464, 468, yaw=-24, armL=30, outL=50, armR=30, outR=50, mouth=1.0, mouthw=1.8)
    place(milo, 414, HALL - .85, -1.9, 0, 24, eyes=1.1, brow=.4)
    milo.to(446, 450, nod=8, eyes=1.5, brow=1.2)
    milo.to(466, 470, mouth=1.1, mouthw=.8, brow=1.7, eyes=1.8, nod=0)

    # 8 | 480-528 | "One knock, pizza."
    cut(480, jax, milo, baker)
    place(baker, 480, DINER + .1, -.33, .0, 0, mouth=.8, mouthw=1.8, brow=.6, armL=80, armR=80, outL=-6, outR=-6)
    place(milo, 480, DINER - .8, -2.2, 0, 10, armR=118, outR=-4, mouth=1.6, mouthw=1.2, brow=.6, eyes=1.0)
    place(jax, 480, DINER + .95, -2.2, 0, -10, armL=118, outL=-4, mouth=1.4, mouthw=1.2, brow=.6, eyes=.9)
    for a, ph in ((milo, 0), (jax, 2)):
        wave(a, 481 + ph, 527, "mouth", .3, 1.6, 4)

    # 9 | 528-576 | "Two knocks, the park."
    cut(528, jax, milo)
    place(milo, 528, PARK - .85, -2.0, 0, 6, mouth=1.0, mouthw=1.8, brow=.7, armL=30, armR=30, outL=40, outR=40)
    place(jax, 528, PARK + 1.0, -2.2, 0, -10, mouth=1.0, mouthw=1.8, brow=.7, armR=100, outR=10)
    jax.to(534, 538, "QUART", armR=30, outR=40)                                  # throws the bread
    milo.jump(538, 548, .4)
    milo.jump(554, 564, .4)
    wave(jax, 540, 574, "outR", 20, 60, 5)

    # 10 | 576-648 | "Nine knocks, your ex's house. Don't do nine."
    cut(576, jax, girl)
    place(girl, 576, EX + .95, -1.9, 0, -30, angry=22, brow=-.5, eyes=1.0, mouth=.3, mouthw=1.3, armL=66, armR=66, outL=-46, outR=-46)
    place(jax, 576, EX - .8, -1.9, 0, 34, eyes=1.5, brow=1.3, mouth=1.0, mouthw=1.8, armR=140, outR=-10)
    wave(jax, 577, 593, "outR", -30, 0, 4)
    jax.to(597, 601, armR=10, mouth=.3, mouthw=1.8, eyes=1.8, brow=1.7)
    girl.to(606, 610, armR=92, outR=-6, armL=10, outL=10, mouth=1.8, mouthw=1.2, angry=28, lean=10)                      # OUT
    talk(girl, 611, 630, 1.8, 1.0)
    jax.to(612, 616, yaw=8, turn=10, lean=-6)
    jax.to(630, 634, turn=-6, angry=-18, eyes=.8, brow=.9, mouth=.25, mouthw=1.1, nod=8)                                  # do not do nine

    # 11 | 648-720 | "So I stopped paying rent. I live in the cereal aisle now."
    cut(648, milo, t2)
    place(milo, 648, MARKET + .1, -1.55, .42, 0, legL=86, legR=86, armL=70, armR=112, outL=-20, outR=-8, mouth=1.0, mouthw=1.5, brow=.5, eyes=.9)
    wave(milo, 649, 669, "armR", 84, 118, 5)
    milo.to(672, 676, armR=60, armL=50, outL=0, mouth=.6, mouthw=1.8, eyes=1.0)
    talk(milo, 676, 700, .9)
    milo.to(702, 706, turn=30, mouth=.3, mouthw=1.7)
    place(t2, 648, MARKET + 3.6, -1.9, 0, -90)
    t2.walk(664, 688, MARKET + 1.6, -1.7)
    t2.to(690, 694, turn=0, yaw=-60, eyes=1.7, brow=1.5, mouth=.6, mouthw=.7)

    # 12 | 720-786 | "But there's one red door nobody can figure out."
    cut(720, milo, jax)
    place(milo, 720, CELLAR - 1.0, -2.0, 0, 150, eyes=1.2, brow=.7)
    place(jax, 720, CELLAR + 1.0, -2.0, 0, -150, eyes=1.2, brow=.7)
    milo.to(738, 743, yaw=30, eyes=1.4, brow=1.2, mouth=.5)
    talk(milo, 744, 762, .8)
    jax.to(746, 751, yaw=-24, armL=40, armR=40, outL=60, outR=60, mouth=.4, mouthw=1.5, brow=1.4)                        # no idea
    jax.to(770, 774, armL=5, armR=5, outL=5, outR=5)

    # 13 | 786-852 | "I knocked once. And something knocked back."
    cut(786, milo, jax)
    place(milo, 786, CELLAR - .5, -1.2, 0, 42, eyes=1.2, brow=.5, mouth=.3, armL=96, outL=30)
    milo.to(KNOCK[0] - 3, KNOCK[0], "SINE", armL=74)
    milo.to(KNOCK[0], KNOCK[0] + 4, "SINE", armL=96)
    milo.to(810, 814, look=.4)
    milo.to(KNOCK[1] + 2, KNOCK[1] + 6, eyes=1.9, brow=1.8, mouth=.9, mouthw=.7, lean=-14, armL=50, armR=50, outL=50, outR=50, turn=-30)
    place(jax, 786, CELLAR + .72, -1.9, 0, -28, eyes=1.2, brow=.6)
    jax.to(KNOCK[1] + 3, KNOCK[1] + 7, eyes=1.9, brow=1.8, mouth=1.6, mouthw=.9, armL=150, armR=150, outL=-20, outR=-20)
    jax.to(KNOCK[1] + 10, 850, "QUAD", x=CELLAR + 4.5)                            # bye

    # 14-18: the red room. Everybody does exactly what he does
    def all_put(f, dirs=180, **k):
        for a, n in milos:
            place(a, f, RED - .25, n * STEP - .2, 0, dirs, **k)

    def all_to(f0, f1, ease="BACK", **k):
        for a, _ in milos:
            a.to(f0, f1, ease, **k)

    # 14 | 852-918 | "So I opened it. And I saw a guy in an orange hoodie."
    cut(852, *(a for a, n in milos if n >= 0))
    all_put(852, eyes=1.4, brow=1.2, mouth=.5, armL=70, outL=30, armR=20, outR=10)
    all_to(866, 872, "SINE", armL=10, outL=8, lean=5)
    all_to(888, 893, tilt=14)
    # 15 | 918-984 | "Looking through a red door. At a guy in an orange hoodie."
    cut(918, *(a for a, n in milos if n <= 0))
    all_put(918, eyes=1.3, brow=.8, mouth=.4, mouthw=.9, tilt=8, armR=10)
    all_to(934, 938, tilt=-8, eyes=1.0, angry=10, brow=-.1)
    all_to(954, 959, tilt=0, angry=0, eyes=1.9, brow=1.8, mouth=1.0, mouthw=.7, nod=-4)                                  # wait
    # 16 | 984-1044 | "I waved. He waved. And the guy behind me waved."
    cut(984, *(a for a, n in milos if n <= 0))
    all_put(984, eyes=1.2, brow=.8, mouth=.5, mouthw=1.5)
    all_to(988, 992, armL=150, outL=6)
    for a, _ in milos:
        wave(a, 992, 1040, "outL", -8, 34, 5)
    all_to(1018, 1022, look=-.5, eyes=1.7, brow=1.5, mouth=.3, mouthw=.8)
    # 17 | 1044-1092 | "So I threw my sandwich at him."
    cut(1044, *(a for a, n in milos if n >= 0))
    all_put(1044, armR=70, outR=6, lean=4, mouth=.4)
    all_to(1054, 1061, "SINE", armR=-60, twist=26, lean=-10)
    all_to(1064, 1068, "QUART", armR=130, twist=-20, lean=14)
    all_to(1074, 1080, armR=20, twist=0, lean=0)
    # 18 | 1092-1128 | "Ow."
    cut(1092, *(a for a, n in milos if n <= 0))
    all_put(1092, eyes=1.0, brow=.5, mouth=.7, mouthw=1.8)
    all_to(1099, 1102, nod=34, eyes=.1, mouth=1.4, mouthw=1.3, brow=-.3)
    all_to(1106, 1111, nod=0, eyes=.6, angry=20, brow=-.4, mouth=.4, mouthw=1.4, armR=170, outR=-20)
    # 19 | 1128-1188 | "And that's when I had the worst idea of my life."
    cut(1128, *(a for a, n in milos if n <= 0))
    all_put(1128, eyes=.6, angry=18, brow=-.3, mouth=.3, mouthw=1.4)
    all_to(1142, 1146, angry=0, eyes=1.1, brow=1.4, look=.4)                     # hm
    all_to(1156, 1162, "SINE", angry=16, brow=.3, eyes=.75, look=0, nod=6, mouth=.8, mouthw=2.0)                         # oh yes
    all_to(1168, 1172, armL=64, armR=64, outL=-28, outR=-28)
    for a, _ in milos:
        wave(a, 1172, 1187, "outL", -34, -24, 3)
    # 20 | 1188-1230 | "I kicked him."
    cut(1188, *(a for a, _ in milos))
    all_put(1188, armL=20, armR=20, outL=30, outR=30, angry=14, mouth=.6, mouthw=1.7)
    for a, n in milos:
        a.put(1188, x=RED, y=QUEUE + n * 1.45)
    all_to(1199, 1206, "SINE", legR=-60, lean=12, armL=60, armR=-40)
    all_to(1208, 1211, "QUART", legR=96, lean=-18, armL=-40, armR=60)
    for a, n in milos:                                                            # everybody gets it at the same time
        a.to(1212, 1230, "LINEAR", y=QUEUE + n * 1.45 + 6.5)
        a.to(1212, 1219, "QUART", z=.75, legL=60, legR=70, lean=30, armL=120, armR=120, eyes=1.8, angry=0, brow=1.8, mouth=2.2, mouthw=1.0)
        a.to(1219, 1230, "SINE", z=.5, pitch=-34)

    # 21 | 1230-1290 | "And I went through every door in town."
    def fly(f, X, x0, x1, y0, y1, z0, z1, spin, *others):
        cut(f, milo, *others)
        place(milo, f, X + x0, y0, z0, 60 if x1 > x0 else -60, pitch=62, armL=150, armR=150, outL=20, outR=20, legL=24, legR=-24, eyes=1.8, brow=1.8, mouth=2.2)
        milo.to(f, f + 15, "LINEAR", x=X + x1, y=y1, z=z1, roll=spin)

    fly(1230, SUBWAY, -1.5, 1.7, -.6, -2.4, 1.0, 1.3, 70, t3, t0, boss)
    for a, x, y, yaw in ((boss, 1.2, -.7, -44), (t3, -1.3, -2.0, 30), (t0, .2, -.2, -10)):
        place(a, 1230, SUBWAY + x, y, 0, yaw, eyes=1.7, brow=1.5, mouth=.8, turn=20)
    fly(1245, BEACH, -1.3, 1.9, -.5, -.8, 1.2, 1.7, 90, grandma)
    place(grandma, 1245, BEACH + .55, -1.8, -.16, -14, legL=86, legR=86, lean=-22, armL=104, outL=-12, armR=20, outR=30, nod=8, eyes=.8, brow=.3, mouth=.3, mouthw=.6)
    fly(1260, DINER, 1.7, -1.7, -1.3, -1.6, 1.5, 1.2, -90, baker, jax)
    place(baker, 1260, DINER + .1, -.33, 0, 0, eyes=1.7, brow=1.6, mouth=1.4, armL=150, armR=150, outL=-10, outR=-10)
    place(jax, 1260, DINER + .8, -2.6, 0, -10, eyes=1.4, brow=1.2, mouth=.6, armL=118, outL=-4)
    fly(1275, EX, -1.5, 1.9, -.9, -1.2, 1.1, 1.3, 90, girl)
    place(girl, 1275, EX + .3, -2.3, 0, 0, angry=22, brow=-.5, mouth=.3, mouthw=1.3, armL=66, armR=66, outL=-46, outR=-46)
    girl.to(1279, 1283, turn=40, eyes=.6)

    # 22 | 1290-1332 | "...Hi, Dave."
    cut(1290, milo, dave)
    place(milo, 1290, MOON - .85, -.6, 3.0, 20, pitch=70, armL=150, armR=150, eyes=1.8, brow=1.8, mouth=2.2)
    milo.to(1290, 1299, "QUAD", z=.16, y=-1.9)
    milo.to(1299, 1302, "SINE", pitch=88, armL=170, armR=170, eyes=.08, mouth=.3)
    milo.to(1311, 1317, "BACK", pitch=0, z=0, yaw=30, armL=10, armR=10, eyes=1.0, brow=.3, mouth=.3, mouthw=1.4)
    talk(milo, 1318, 1328, .7)
    place(dave, 1290, MOON + 1.0, -1.7, -.02, -24, legL=86, legR=86, armL=20, armR=20, mouth=.4, mouthw=1.7, brow=.6, eyes=1.1)
    dave.to(1300, 1304, brow=1.4, eyes=1.5)
    dave.to(1314, 1318, armL=150, outL=0, mouth=.8, mouthw=1.8, brow=.7, eyes=1)
    wave(dave, 1318, 1331, "outL", -10, 30, 4)

    # 23 | 1332-1398 | "He said, 'There's one more door up here.'"
    cut(1332, milo, dave)
    place(dave, 1332, MOON + 1.0, -2.0, 0, -20, mouth=.5, brow=.5, armR=10)
    talk(dave, 1334, 1356, 1.1)
    dave.to(1350, 1355, armR=94, outR=-20, turn=10)
    place(milo, 1332, MOON - 1.0, -2.1, 0, 30, eyes=1.0, brow=.3)
    milo.to(1360, 1365, yaw=140, eyes=1.7, brow=1.5)
    milo.to(1376, 1381, yaw=20, mouth=1.6, mouthw=1.8, armL=150, armR=150, outL=-16, outR=-16, brow=1.2, eyes=1.2)

    # 24 | 1398-1440 | "My bathroom. Finally."  (and the next frame is frame 0 again)
    cut(1398, milo)
    place(milo, 1398, BATH - .62, -1.35, 0, 10, armL=20, outL=10, armR=84, outR=14, mouth=.6, mouthw=1.8, brow=.7, eyes=.9)
    talk(milo, 1400, 1420, .8, .5)
    milo.to(1424, 1436, "SINE", yaw=24, armL=66, outL=16, mouthw=1.6, brow=.5, eyes=.7)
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


# --- furniture: origin on the ground, front = -Y
def stool():
    return build_boxes("Stool", [((0, 0, .79), (.62, .62, .12), "red", .03, None), ((0, 0, .70), (.52, .52, .08), "spruce", .01, None)]
                       + [((sx * .21, sy * .21, .34), (.09, .09, .68), "oak", .01, None) for sx in (-1, 1) for sy in (-1, 1)]
                       + [((0, s * .21, .36), (.42, .05, .05), "oak", .005, None) for s in (-1, 1)])


def couch(w=2.4, col="teal"):
    b = [((0, 0, .28), (w, 1.0, .40), col, .05, None), ((0, .42, .78), (w, .28, .90), col, .08, None)] + [((s * (w / 2 + .10), 0, .48), (.26, 1.04, .72), col, .07, None) for s in (-1, 1)]
    b += [((s * w / 4, -.06, .53), (w / 2 - .04, .86, .18), "cream", .05, None) for s in (-1, 1)] + [((sx * (w / 2), sy * .4, .05), (.12, .12, .12), "spruce", .01, None) for sx in (-1, 1) for sy in (-1, 1)]
    return build_boxes("Couch", b)


def fridge(h=1.7, col="white"):
    b = [((0, 0, h / 2), (.95, .85, h), col, .05, None), ((0, -.435, h * .64), (.97, .03, .04), "metalb", .003, None)] + [((.34, -.47, h * z), (.06, .07, h * .2), "metal", .01, None) for z in (.42, .80)]
    b += [((-.2, -.435, h * .82), (.16, .02, .12), "yellow", .003, None), ((-.02, -.435, h * .75), (.12, .02, .16), "red", .003, None), ((-.24, -.435, h * .72), (.1, .02, .1), "green", .003, None)]
    return build_boxes("Fridge", b)


def at(ob, x, y, z=0.0, yaw=0.0, *spans):
    ob.location, ob.rotation_euler = (x, y, z), (0, 0, math.radians(yaw))
    return show(ob, *spans)


def door(X, x, y, col, swing, inside=None, z=0.0, yaw=0.0, spans=((0, 9999),), w=1.2, h=2.2, frame="white"):
    """A door: origin on the floor in the middle, front = -Y. swing = keys for how far it is open (degrees).
    inside = what you see when it opens (a shallow box behind the frame), or None if there is a real place behind it."""
    b = [((s * (w / 2 + .07), 0, h / 2), (.14, .36, h), frame, .02, None) for s in (-1, 1)] + [((0, 0, h + .07), (w + .3, .38, .14), frame, .02, None)]
    if inside:
        b += [((0, .62, h / 2), (w, .06, h), inside, .01, None), ((0, .38, .02), (w, .6, .04), inside, .01, None), ((0, .40, h + .04), (w + .3, .62, .1), "metalb", .01, None)] + [((s * (w / 2 + .05), .40, h / 2), (.1, .56, h), "metalb", .01, None) for s in (-1, 1)]
    fr = build_boxes("Doorframe", b)
    leaf = build_boxes("Door", [((w / 2, 0, h / 2), (w - .03, .10, h - .02), col, .02, None)] + [((w / 2, -.06, h * q), (w * .62, .04, h * .32), col, .03, None) for q in (.28, .70)]
                       + [((w - .16, -.11, h * .47), (.10, .12, .10), "gold", .03, None)])
    leaf.parent = fr
    leaf.location = (-w / 2, -.12, 0)
    keys(leaf, "rotation_euler", 2, [(f, math.radians(-a), i) for f, a, i in swing])
    for o in (fr, leaf):
        show(o, *spans)
    fr.location, fr.rotation_euler = (X + x, y, z), (0, 0, math.radians(yaw))
    return fr, leaf


def train(X, y, z, f0, f1, x0, x1, n=5):
    b = []
    for k in range(n):
        c = k * 8.2
        b += [((c, 0, 1.55), (8, 2.4, 2.7), "metal", .08, None), ((c, 0, 1.0), (8.03, 2.44, .34), "red", .02, None), ((c, 0, .2), (7.6, 2.0, .4), "black", .03, None), ((c, 0, 2.95), (7.6, 2.0, .2), "metalb", .05, None)]
        b += [((c - 3.1 + q * 1.24, -1.2, 1.95), (.86, .08, .84), "lantern" if q % 2 == 0 else "glass", .02, None) for q in range(6)]
    o = build_boxes("Train", b)
    o.location = (X, y, z)
    keys(o, "location", 0, [(f0, X + x0, "LINEAR"), (f1, X + x1, "CONSTANT")])
    return show(o, f0, f1)


def train_nose(X, f0, f1):
    """The front of a subway train, much too big for a bathroom door, coming through it anyway. A pigeon is driving."""
    b = [((0, 4, 1.75), (2.5, 8, 2.9), "metal", .12, None), ((0, .02, .55), (2.54, .2, .5), "red", .06, None), ((0, 4, .55), (2.54, 8, .34), "red", .03, None), ((0, .1, .2), (2.2, .5, .3), "black", .04, None)]
    b += [((0, -.04, 2.05), (1.9, .12, 1.15), "metalb", .05, None), ((0, -.09, 2.05), (1.7, .06, .97), "shadow", .03, None), ((0, -.04, 3.0), (1.1, .14, .3), "black", .03, None)]
    b += [((-.36 + k * .18, -.12, 3.0), (.11, .04, .14), "gold", .01, None) for k in range(5)]
    b += [((s * .88, -.10, 1.08), (.44, .16, .40), "metalb", .05, None) for s in (-1, 1)] + [((s * .88, -.19, 1.08), (.32, .06, .28), "lantern", .03, None) for s in (-1, 1)]
    o = build_boxes("Trainnose", b)
    o.location = (X, 0, .05)
    keys(o, "location", 1, [(f0, -.25, "QUART"), (f0 + 8, -2.15, "SINE"), (f0 + 12, -1.95, "SINE"), (f0 + 16, -2.0, "SINE"), (f0 + 44, -2.0, "SINE"), (f1, -2.2, "CONSTANT")])
    keys(o, "rotation_euler", 1, [(f0 + 8 + k * 2, math.radians((2.2, -2, 1.5, -1.2, .8, -.5, 0)[k]), "SINE") for k in range(7)])
    show(o, f0, f1)
    bird = pigeon(f0, f1, .1, -.32, 1.52, 8, s=1.75, kind="boss", peck=False)[0]
    bird.parent = o
    r = random.Random(5)
    for k in range(26):                                     # what used to be the wall
        t = r.uniform(0, math.pi)
        x, z = X + 1.35 * math.cos(t), .5 + 2.6 * math.sin(t)
        s = r.uniform(.16, .42)
        c = build_boxes("Rubble", [((0, 0, 0), (s * 1.5, s, s), "teal" if k % 3 else "cream", .03, None)])
        gx, gy, fall = x + (x - X) * r.uniform(.3, 1.1), r.uniform(-3.2, -.9), f0 + 9 + int(z * 3)
        keys(c, "location", 0, [(f0, x, "LINEAR"), (fall, gx, "CONSTANT")])
        keys(c, "location", 1, [(f0, -.35, "LINEAR"), (fall, gy, "CONSTANT")])
        keys(c, "location", 2, [(f0, z, "QUAD"), (f0 + 3, z + .3, "QUAD"), (fall, s / 2, "CONSTANT")])
        keys(c, "rotation_euler", 1, [(f0, 0, "LINEAR"), (fall, r.choice((-1, 1)) * math.pi, "CONSTANT")])
        show(c, f0, f1)
    leaf = build_boxes("Lostdoor", [((0, 0, 0), (1.17, .10, 2.18), "roof_blue", .02, None)] + [((0, -.06, z), (.74, .04, .7), "roof_blue", .03, None) for z in (-.48, .44)] + [((.42, -.11, -.06), (.10, .12, .10), "gold", .03, None)])
    keys(leaf, "location", 0, [(f0, X + .1, "LINEAR"), (f0 + 15, X + .30, "CONSTANT")])
    keys(leaf, "location", 1, [(f0, -.7, "LINEAR"), (f0 + 15, -3.45, "CONSTANT")])
    keys(leaf, "location", 2, [(f0, 1.3, "QUAD"), (f0 + 5, 2.0, "QUAD"), (f0 + 15, .07, "CONSTANT")])
    keys(leaf, "rotation_euler", 0, [(f0, 0, "LINEAR"), (f0 + 15, math.radians(-450), "CONSTANT")])
    keys(leaf, "rotation_euler", 2, [(f0, 0, "LINEAR"), (f0 + 15, math.radians(16), "CONSTANT")])
    show(leaf, f0, f1)
    dust(f0 + 1, (X, -1.0, .3), 16, 2.4, .26, "white")


def sandwich():
    return build_boxes("Sandwich", [((0, 0, z), (.34, .30, t), m, .02, None) for z, t, m in ((-.08, .08, "bread"), (-.03, .04, "green"), (0, .04, "red"), (.03, .04, "petal"), (.08, .08, "bread"))])


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    P = pigeon
    milo = cast["milo"]
    # 1 + 24: the bathroom door. Not the bathroom.
    door(BATH, .62, .05, "roof_blue", [(1398, 0, C)], frame="cream", spans=((1398, END + 9),))
    train_nose(BATH + .28, 0, 66)
    brush = build_boxes("Toothbrush", [((0, 0, 0), (.06, .06, .44), "kidtop", .01, None), ((0, -.05, .18), (.07, .07, .14), "white", .01, None)])
    hold(brush, milo, "Arm.R", (0, -.72, .10), (math.radians(80), 0, 0), (0, 138), (1398, END + 9))
    # 2: the platform
    train(SUBWAY, 3.1, -.95, 66, 138, -34, 16)
    train(SUBWAY, 3.1, -.95, 1230, 1245, -20, -10)
    door(SUBWAY, -.35, -.35, "roof_blue", [(0, 104, C)], "teal", frame="cream", spans=((66, 138), (1230, 1245)))
    P(66, 138, SUBWAY + .85, -3.2, to=(SUBWAY - .2, -3.4))
    hold(build_boxes("Briefcase", [((0, 0, 0), (.16, .56, .40), "spruce", .03, None), ((0, 0, .24), (.05, .2, .08), "gold", .01, None)]), cast["boss"], "Arm.R", (0, -.86, 0), (math.radians(90), 0, 0), 66, 138)
    # 3: the beach
    fr = at(fridge(1.95), BEACH - .75, .55, 0, 10, (138, 204), (1245, 1260))
    fr.name = "Fridge"
    fd = build_boxes("Fridge_door", [((.46, 0, .95), (.93, .10, 1.85), "white", .03, None), ((.46, .09, .5), (.7, .14, .1), "kidtop", .02, None), ((.46, .09, 1.2), (.7, .14, .1), "kidtop", .02, None), ((.3, .12, 1.36), (.12, .1, .26), "green", .02, None), ((.55, .12, 1.34), (.14, .1, .22), "red", .02, None)])
    at(fd, BEACH - 1.22, .06, 0, -104, (138, 204), (1245, 1260))
    chair = build_boxes("Beachchair", [((0, 0, .32), (.95, 1.3, .08), "petal", .02, None), ((0, .72, .72), (.95, .10, .95), "petal", .02, None)] + [((s * .5, 0, .30), (.07, 1.4, .07), "white", .01, None) for s in (-1, 1)] + [((s * .42, t * .5, .15), (.07, .07, .3), "white", .01, None) for s in (-1, 1) for t in (-1, 1)])
    at(chair, BEACH + .60, -1.55, 0, -14, (138, 204), (1245, 1260))
    drink = build_boxes("Drink", [((0, 0, 0), (.16, .16, .26), "hoodie", .02, None), ((.04, 0, .2), (.03, .03, .22), "white", .005, None), ((-.05, 0, .16), (.12, .03, .12), "petal", .02, None)])
    hold(drink, cast["grandma"], "Arm.L", (0, -.72, .14), (math.radians(90), 0, 0), (166, 204), (1245, 1260))
    shades = build_boxes("Shades", [((s * .12, 0, 0), (.20, .05, .13), "shadow", .01, None) for s in (-1, 1)] + [((0, 0, .05), (.44, .05, .03), "shadow", .005, None)])
    hold(shades, cast["grandma"], "Head", (0, .25, .285), (math.radians(90), 0, 0), (166, 204), (1245, 1260))
    P(138, 204, BEACH - .3, -3.6, to=(BEACH + .5, -3.4))
    # 4, 22, 23: the moon
    moonspans = ((204, 264), (1290, 1398))
    door(MOON, -1.15, 1.1, "spruce", [(0, 108, C), (1290, 0, C)], "oak", yaw=12, spans=((204, 264),))
    flag = build_boxes("Flag", [((0, 0, 1.2), (.06, .06, 2.4), "white", .01, None), ((.5, 0, 2.05), (.95, .04, .62), "red", .01, None), ((.42, -.03, 2.05), (.3, .03, .3), "white", .02, None)])
    at(flag, MOON + 1.45, .4, 0, 0, (1290, 1398))
    seat = build_boxes("Couchmoon", [((0, 0, .16), (.9, .8, .3), "teal", .05, None)])
    at(seat, MOON + 1.0, -1.35, -.12, -24, (1290, 1332))
    door(MOON, .05, .9, "roof_blue", [(0, 0, C)], "teal", spans=((1332, 1398),), frame="cream")
    P(1290, 1332, MOON + .1, -3.2, 0, 20), P(1332, 1398, MOON + .2, -3.3, 0, -10)
    dust(210, (MOON - .1, -1.4, .1), 8, 1.2, .14, "moon"), dust(1299, (MOON - .9, -1.9, .1), 20, 2.2, .18, "moon")
    # 5: the roof
    door(ROOF, -.75, 8.6, "red", [(0, 100, C)], "white", z=ROOFZ, spans=((264, 342),))
    case = build_boxes("Briefcase2", [((0, 0, 0), (.16, .56, .40), "spruce", .03, None), ((0, 0, .24), (.05, .2, .08), "gold", .01, None)])
    hold(case, milo, "Arm.R", (0, -.86, 0), (math.radians(90), 0, 0), 264, 324)
    drop = build_boxes("Briefcase3", [((0, 0, 0), (.16, .56, .40), "spruce", .03, None)])
    keyvec(drop, "location", [(324, (ROOF - .5, 6.0, ROOFZ + .9), "QUAD"), (342, (ROOF - .7, 3.6, ROOFZ - 4), C)])
    keys(drop, "rotation_euler", 0, [(324, 0, L), (342, 5, C)])
    show(drop, 324, 342)
    P(264, 342, ROOF + 1.1, 5.9, ROOFZ, -20)
    # 7: the hallway, 12-13: the red door at the end of it
    for x, col in ((-2.3, "yellow"), (-.75, "roof_blue"), (.85, "green"), (2.4, "lilac")):
        door(HALL, x, -.05, col, [(0, 0, C)], spans=((414, 480),), frame="cream")
    door(CELLAR, .1, -.06, "litdoor", [(0, 0, C)] + [k for f in KNOCK for k in ((f, 0, "SINE"), (f + 2, 2.5 if f == KNOCK[1] else .8, "SINE"), (f + 5, 0, C))], spans=((720, 852),), frame="black", h=2.4, w=1.4)
    dust(KNOCK[1], (CELLAR + .1, -.5, 1.6), 14, 1.1, .10, "red")
    # 8: one knock
    at(build_boxes("Pizza", [((0, 0, .02), (.95, .95, .06), "bread", .02, None), ((0, 0, .055), (.80, .80, .03), "petal", .01, None)] + [((dx * .22, dy * .22, .08), (.14, .14, .02), "sausage", .01, None) for dx, dy in ((0, 0), (1, 1), (-1, 1), (1, -1), (-1, -1))]), DINER + .1, -.95, 1.2, 0, (480, 528), (1260, 1268))
    slice_ = lambda: build_boxes("Slice", [((0, 0, 0), (.22, .30, .05), "petal", .01, None), ((0, .15, .01), (.26, .08, .08), "bread", .02, None), ((0, -.03, .035), (.10, .10, .02), "sausage", .005, None)])
    hold(slice_(), milo, "Arm.R", (0, -.74, .06), (math.radians(70), 0, 0), 480, 528)
    hold(slice_(), cast["jax"], "Arm.L", (0, -.74, .06), (math.radians(70), 0, 0), 480, 528)
    for x in (-1.9, -.1, 1.8):
        at(stool(), DINER + x, -1.62, 0, 0, (480, 528), (1260, 1275))
    # 9: two knocks
    door(PARK, .05, -.6, "green", [(0, 100, C)], "roof_green", spans=((528, 576),))
    for k, (x, y, tx, ty) in enumerate(((-.2, -3.4, .4, -3.2), (1.9, -3.6, 1.0, -3.3), (.3, -4.0, .7, -3.4), (-1.7, -3.2, -.9, -3.5))):
        P(528, 576, PARK + x, y, to=(PARK + tx, ty), seed=k)
    dust(535, (PARK + .5, -2.9, 1.2), 10, .9, .06, "bread")
    # 10: nine
    at(couch(2.0, "roof_blue"), EX + .9, -.75, 0, 0, (576, 648), (1275, 1290))
    door(EX, -1.45, -.05, "roof_blue", [(0, 0, C), (576, 100, C), (1275, 100, C)], "roof_green", spans=((576, 648), (1275, 1290)), w=1.1)
    # 11: aisle 7
    bed = build_boxes("Bed", [((0, 0, .22), (1.7, 2.3, .34), "spruce", .03, None), ((0, -.02, .46), (1.6, 2.2, .20), "wool2", .06, None), ((0, .95, .68), (1.1, .5, .22), "white", .08, None), ((0, 1.18, .75), (1.7, .12, 1.2), "spruce", .03, None)])
    at(bed, MARKET + .1, -2.1, 0, 0, 648, 720)
    at(build_boxes("Blanket", [((0, 0, 0), (1.66, 1.3, .12), "roof_blue", .05, None)]), MARKET + .1, -2.6, .68, 0, 648, 720)
    hold(build_boxes("Bowl", [((0, 0, 0), (.32, .32, .16), "kidtop", .04, None), ((0, 0, .07), (.26, .26, .05), "bread", .01, None)]), milo, "Arm.L", (.10, -.72, .16), (math.radians(70), 0, 0), 648, 720)
    hold(build_boxes("Spoon", [((0, 0, 0), (.05, .04, .34), "metal", .01, None), ((0, 0, .2), (.11, .05, .13), "metal", .02, None)]), milo, "Arm.R", (0, -.74, .12), (math.radians(40), 0, 0), 648, 720)
    at(build_boxes("Lamp", [((0, 0, .3), (.5, .5, .6), "oak", .02, None), ((0, 0, .72), (.08, .08, .25), "gold", .01, None), ((0, 0, .95), (.36, .36, .28), "lantern", .03, None)]), MARKET - 1.25, -1.6, 0, 0, 648, 720)
    cart = build_boxes("Cart", [((0, 0, .62), (.6, .95, .5), "metal", .03, None), ((0, 0, .88), (.5, .85, .1), "red", .02, None), ((-.12, .2, 1.0), (.2, .24, .3), "petal", .02, None), ((.14, -.1, .98), (.2, .24, .24), "green", .02, None)] + [((sx * .24, sy * .36, .1), (.08, .16, .2), "black", .03, None) for sx in (-1, 1) for sy in (-1, 1)])
    show(cart, 648, 720)
    cart.rotation_euler = (0, 0, math.radians(90))
    keyvec(cart, "location", [(648, (MARKET + 2.8, -1.9, 0), C), (664, (MARKET + 2.8, -1.9, 0), L), (688, (MARKET + .95 + .75, -2.3, 0), C)])
    # 14-20: the red doors stand open; sandwiches go round
    for n in range(-3, 6):
        a = {0: "milo", 1: "m1", 2: "m2", 3: "m3", -1: "b1", -2: "b2"}.get(n)
        y = n * STEP - .2
        leaf = build_boxes("Door", [((.75, 0, 1.17), (1.48, .10, 2.32), "litdoor", .02, None)] + [((.75, s * .06, 2.34 * q), (.9, .04, .74), "litdoor", .03, None) for q in (.28, .70) for s in (-1, 1)] + [((1.34, s * .11, 1.1), (.10, .12, .10), "gold", .03, None) for s in (-1, 1)])
        leaf.location = (RED - .78, n * STEP + 1.78, 0)
        keys(leaf, "rotation_euler", 2, [(0, 0, C), (852, 0, C), (862, 0, "SINE"), (874, math.radians(108), C)])
        leaf.visible_shadow = False
        show(leaf, *(((918, 1044), (1092, 1188)) if n == -1 else ((852, 918), (1044, 1092)) if n == 0 else ((852, 1188),)))
        if a:
            hold(sandwich(), cast[a], "Arm.R", (0, -.74, .08), (math.radians(80), 0, 0), (852, 1068))
        s = sandwich()
        y0, y1 = y + .7, y + STEP - .36
        keyvec(s, "location", [(1068, (RED - .05, y0, 1.7), L), (1100, (RED - .25, y1, 1.62), L), (1114, (RED + .35, y1 - .9, .08), C)])
        keys(s, "location", 2, [(1068, 1.7, "SINE"), (1082, 2.15, "SINE"), (1100, 1.62, "QUAD"), (1114, .08, C)])
        keys(s, "rotation_euler", 0, [(1068, 0, L), (1100, 9.4, L), (1114, 12.57, C)])
        show(s, 1068, 1230)
        if n <= 0:
            dust(1100, (RED - .25, y - .36, 1.65), 5, .6, .05, "green", n)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 8, .4, 5), 14) for X in (BATH, SUBWAY, BEACH, PARK, DINER, EX, BAKERY, MARKET, HALL, CELLAR)] + [((ROOF - 5, ROOF + 5, 5, 16, ROOFZ + .5, ROOFZ + 6), 16)]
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
        x, y, per, ph = PARK + r.uniform(-9, 9), r.uniform(-7, 10), r.randint(110, 190), r.randint(0, 150)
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
def S(f, X, y=-7.0, z=1.9, push=.5, ty=-1.8, tz=1.8, lens=28, fs=6.3, focus="milo", who=("milo",), dx=0.0, **k):
    """The usual shot: from the front, slowly closer."""
    return dict(f=f, cam=((X + dx, y, z), (X + dx, y + push, z)), at=((X + dx, ty, tz), (X + dx, ty, tz)), lens=lens, fs=fs, focus=focus, who=who, **k)


SHOTS = [
    S(0, BATH, -7.4, 1.75, .6, -1.5, 1.75, fs=9, who=("milo",), shake=((0, 16, .16),), fill=1.2),
    S(66, SUBWAY, who=("milo", "boss"), ty=-2.0),
    S(138, BEACH, -7.2, 1.7, .5, -1.4, 1.65, fs=9, focus="grandma", who=("grandma",)),
    S(204, MOON, -7.0, 1.6, .5, -1.4, 2.0, fs=11, focus="t1", who=("t1",), lens=26),
    S(264, ROOF, 1.0, ROOFZ + 1.9, .6, 6.3, ROOFZ + 1.75, fs=9, who=("milo",)),
    S(342, BAKERY, who=("baker",), focus="baker", ty=-1.4),
    S(414, HALL, who=("jax@414-438", "milo")),
    S(480, DINER, -7.2, who=("milo", "jax", "baker"), ty=-2.0),
    S(528, PARK, -7.6, who=("milo", "jax"), fs=9),
    S(576, EX, -7.2, who=("jax", "girl")),
    S(648, MARKET, -7.2, 2.1, dx=.42, who=("milo", "t2@690-720"), ty=-1.8, tz=1.65),
    S(720, CELLAR, who=("milo@744-786", "jax@752-786")),
    S(786, CELLAR, -5.8, 1.8, .5, -1.3, 1.75, lens=30, who=("milo", "jax@786-830"), shake=((KNOCK[1], KNOCK[1] + 16, .10),)),
    dict(f=852, cam=((RED + .95, -5.4, 2.0), (RED + .95, -4.7, 2.0)), at=((RED + .15, 3, 1.75), (RED, 3, 1.75)), lens=26, fs=11, focus="m1", who=(), fill=1.0),
    dict(f=918, cam=((RED + 1.15, 4.4, 1.85), (RED + 1.0, 3.7, 1.85)), at=((RED - .10, -.6, 1.75), (RED - .10, -.6, 1.75)), lens=28, fs=9, focus="milo", who=("milo", "b1"), fill=2.0),
    dict(f=984, cam=((RED + 1.25, 4.4, 2.0), (RED + 1.15, 4.0, 2.0)), at=((RED - .10, -.8, 1.8), (RED - .10, -.8, 1.8)), lens=27, fs=13, focus="milo", who=("milo", "b1"), fill=2.0),
    dict(f=1044, cam=((RED + .95, -5.4, 2.2), (RED + .95, -5.0, 2.2)), at=((RED + .15, 3, 1.75), (RED, 3, 1.75)), lens=26, fs=11, focus="milo", who=(), fill=1.0),
    dict(f=1092, cam=((RED + 1.05, 3.9, 1.85), (RED + 1.0, 3.7, 1.85)), at=((RED - .10, -.6, 1.75), (RED - .10, -.6, 1.75)), lens=28, fs=9, focus="milo", who=("milo",), fill=2.0),
    dict(f=1128, cam=((RED + .75, 3.5, 1.8), (RED + .55, 2.6, 1.8)), at=((RED + .02, -.4, 1.7), (RED - .10, -.3, 1.65)), lens=30, fs=6, focus="milo", who=("milo",), fill=2.0),
    dict(f=1188, cam=((RED - 7.6, 8.6, 2.0), (RED - 7.2, 9.7, 2.0)), at=((RED, 8.9, 1.75), (RED, 10.2, 1.75)), lens=27, fs=14, focus="m1", who=(), shake=((1210, 1224, .14),), fill=.8),
    S(1230, SUBWAY, who=(), ty=-2.0),
    S(1245, BEACH, -7.2, 1.7, .3, -1.4, 1.65, fs=9, focus="grandma", who=("grandma",)),
    S(1260, DINER, -7.2, 1.9, .3, who=(), ty=-2.0),
    S(1275, EX, -7.2, 1.9, .3, who=()),
    S(1290, MOON, -7.0, 1.6, .5, -1.6, 1.75, fs=11, who=("t1", "milo@1318-1332"), shake=((1299, 1312, .14),)),
    S(1332, MOON, -7.0, 1.7, .5, -1.8, 1.8, fs=11, focus="t1", who=("t1", "milo")),
    S(1398, BATH, -6.7, 1.8, .3, -1.0, 1.7),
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
                if hit and not ob.hide_render and (loc - mid).length > .5 * rig.pose.bones["Head"].matrix.to_scale()[0] and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Drop", "Bubble", "Smoke", "Heart")):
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
    mp4_settings(sc, out / "in_this_town_random_doors.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_random_doors.mp4"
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
    build_sets()
    cast = cast_and_animate()
    build_action_props(cast)
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_random_doors.blend"))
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
