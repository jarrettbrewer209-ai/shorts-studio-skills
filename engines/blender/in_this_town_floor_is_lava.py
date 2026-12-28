"""In This Town: "At noon, the floor is lava" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, a city at noon).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_floor_is_lava.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 1420             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.40  In this town, at noon, the floor is lava.
    03.10-05.60  Dave thought it was a joke. Dave is shorter now.
    05.90-07.80  So everybody lives on furniture.
    08.10-09.90  Grandma does parkour.
    10.30-12.30  Jax surfs to work on an ironing board.
    12.60-14.50  The bakery fired the oven.
    14.80-17.30  I rent a stool. Eight hundred a month. Utilities not included.
    17.60-19.50  Rich people have bunk beds.
    19.80-22.30  I told my date I own a couch. She proposed.
    22.60-25.00  But then one o'clock came, and the lava didn't leave.
    25.30-27.00  It started going up.
    27.30-29.60  We lost the stools. Then the couch. Then Dave.
    29.90-32.00  So we stacked everything we had.
    32.30-34.50  And at the very top, I heard somebody giggle.
    34.80-37.00  "THE FLOOR IS LAVA!"
    37.30-39.60  This isn't a town. It's a rug.
    39.90-41.80  So I yelled, "Hey! New game!"
    42.20-44.60  He said, "Okay. The floor is... ice cream."
    44.90-47.10  Best day of my life. We even got Dave back.
    47.40-49.40  Then his mom yelled, "Clean up your toys!"
    49.80-51.20  ...What toys?
    52.80-54.00  Oh. WE'RE the toys.
    54.40-56.80  So now we live in a box. Dave's foot is in my ear.
    57.10-59.80  But he's letting us out today! Guess what he wants to play.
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
    p = argparse.ArgumentParser(prog="in_this_town_floor_is_lava.py", description="Build and render the short.")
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
    def blobs(name, cols, n=64):                             # soft patches, cut into flat pixel colours; tiles in both directions
        k = rng(name).random((n, n))
        for _ in range(3):
            k = sum(np.roll(k, (a, b), (0, 1)) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)) / 25
        k = (k.argsort(axis=None).argsort().reshape(n, n) / n / n * len(cols)).astype(int)
        return np.array([hexc(c) for c in cols])[k]
    t["lava"] = blobs("lava", ["6e0c02", "a81a02", "d02c02", "e84402", "f66404", "ff9608"])
    t["lava2"] = speckle("lava2", ["e84402", "f25a04", "fa7a06", "ff9a0c"], 4)
    t["crust"] = speckle("crust", ["3a1d18", "4a2620", "2c1512", "5a3026"])
    ice = blobs("icecream", ["f0a4bd", "f4b2c8", "f8c2d4", "fbd2df"])
    for q, (i, j) in enumerate(rng("sprinkles").integers(0, 63, (46, 2))):
        ice[i, j] = ice[(i + 1, i)[q % 2], (j, j + 1)[q % 2]] = hexc(("5fc3e4", "ffd23f", "ffffff", "7ac74f", "ff5d5d")[q % 5])
    t["icecream"] = ice
    for name, c in (("kidskin", "e8b48c"), ("kidtop", "6ec3e8"), ("kidwall", "9fd0e6"), ("scoopw", "fbf1dc"), ("scoopb", "6b3f2a"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "lava": (.42, .6, 0), "lava2": (.55, .5, 0), "crust": (.05, .9, 0), "icecream": (.03, .5, 0), "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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
    show(c, (0, 894), (954, 1302))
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
KID = dict(skin="e8b48c", nose="d79f78", blush="ef8a7a", hair="a5562a", brow="7c3a1c", eye="3a86b8", top="6ec3e8", trim="eef1f4", legs="6ec3e8", shoe="eef1f4", quiff=1, pocket=1)
AWAY = dict(x=0, y=25, z=-60, big=1)                        # under the ground, where nobody can see
FROZEN = []
STOOL, CRATE, TABLE, COUCH, BUNK, ROOF = .85, .9, .8, .62, 2.35, 1.33          # how high you stand on things
TOP = 19.05                                                 # the top of everything we had


def frozen(f):
    return False


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("boss", BOSS, 1.04), ("girl", GIRL, .95), ("kid", KID, 1))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("6fae7a", "7c2f26"), ("d8c39a", "33241c"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, beard=0, frames=None, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -60), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, boss, girl, kid = (c[n] for n in "milo jax baker grandma boss girl kid".split())
    t0, dave, t2, t3 = (c[f"t{i}"] for i in range(4))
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

    def hop(a, f0, f1, x, y, z, h=.6):
        """From here to there without touching the floor."""
        top, mid = max(a.value("z"), z) + h, (f0 + f1) // 2
        a.to(f0 - 2, f0, "SINE", sq=.84)
        a.to(f0, f0 + 2, "SINE", sq=1.12)
        a.to(f0, f1, "LINEAR", x=x, y=y)
        a.to(f0, mid, "QUART", z=top)
        a.k["z"][-1] = (mid, top, "QUAD")
        a.k["z"].append((f1, z, "CONSTANT"))
        a.cur["z"] = z
        a.to(f1, f1 + 2, "SINE", sq=.84)
        a.to(f1 + 2, f1 + 7, "BACK", sq=1)

    # 1 | 0-72 | "In this town, at noon, the floor is lava."
    cut(0, milo, dave, jax, grandma)
    place(milo, 0, 2.6, -3.3, 0, 0, mouth=1.4, mouthw=1.3, brow=1.5, eyes=1.6, armL=60, armR=60, outL=60, outR=60)
    milo.to(0, 3, "SINE", mouth=1.8)
    hop(milo, 4, 10, 2.5, -2.4, STOOL, .5)
    milo.to(17, 21, armL=20, armR=20, outL=40, outR=40, eyes=1.1, brow=.6)
    talk(milo, 18, 56, 1.1)
    milo.to(58, 62, nod=18, eyes=1.4, brow=1.3)                                 # yep, still there
    place(jax, 0, 5.0, 2.6, 0, 0, mouth=1.8, eyes=1.7, brow=1.6, armL=160, armR=160, outL=-28, outR=-28)
    jax.walk(0, 6, 4.6, 0, turn=False, step=3)
    hop(jax, 7, 13, 4.3, -1.3, CRATE, .7)
    jax.to(16, 20, armL=20, armR=20, mouth=.5, eyes=1.3, outL=30, outR=30)
    place(grandma, 0, 1.0, 1.6, 0, 0, mouth=1.6, eyes=1.7, brow=1.4)
    grandma.walk(0, 5, 1.1, .6, turn=False, step=3)
    hop(grandma, 6, 12, 1.2, -.6, TABLE, .8)
    place(dave, 0, 3.4, .9, 0, 0, mouth=1.6, mouthw=1.6, brow=.4, armL=10, armR=10)                                     # not worried
    hop(dave, 5, 11, 3.35, .5, ROOF, .8)

    # 2 | 72-108 | "Dave thought it was a joke."
    cut(72, dave, milo)
    place(dave, 72, 3.75, -2.2, 0, -10, armL=100, outL=-6, armR=20, mouth=1.0, mouthw=1.8, brow=.6)                      # thumbs up
    talk(dave, 74, 88, 1.0, .8)
    dave.to(88, 107, "LINEAR", z=-.62)
    dave.to(92, 95, nod=22, mouthw=1.0, brow=1.3, eyes=1.4)
    dave.to(99, 102, nod=0, mouth=2.0, mouthw=1.1, eyes=1.8, brow=1.8, armL=150, armR=150, outL=-26, outR=-26)
    place(milo, 72, 2.35, -2.3, STOOL, 20, eyes=1.1, brow=.4, turn=20, nod=8)
    milo.to(94, 97, eyes=1.7, brow=1.6, mouth=1.2, mouthw=.8)

    # 3 | 108-138 | "Dave is shorter now."
    cut(108, dave, milo)
    place(milo, 108, 2.35, -2.3, CRATE, 14, eyes=1.0, brow=.2, turn=16, nod=8, mouth=.3)
    place(dave, 108, 3.75, -2.25, CRATE - .62, -8, eyes=.9, brow=-.2, mouth=.3, mouthw=1.6, armL=6, armR=6)
    milo.to(120, 123, turn=-4, nod=0, brow=1.0, mouthw=1.7)
    dave.to(120, 123, armL=96, outL=-6, mouth=.8, mouthw=1.8, brow=.7)          # still a thumbs up

    # 4 | 138-192 | "So everybody lives on furniture."
    cut(138, milo, grandma, baker, jax, boss)
    place(milo, 138, 3.05, -2.7, COUCH, 0, eyes=.9, brow=.4, mouth=.5, mouthw=1.6, armL=64, outL=-22)
    talk(milo, 140, 180, 1.0)
    place(grandma, 138, 1.95, -1.2, TABLE, 10, brow=.4, mouthw=1.5, armR=70, outR=-10)
    wave(grandma, 138, 190, "armR", 60, 84, 5)
    place(baker, 138, 4.15, -1.0, 1.7, -8, brow=.4, mouthw=1.6, armL=150, outL=-14)
    wave(baker, 140, 190, "outL", -14, 16, 5)
    place(jax, 138, 5.3, .9, ROOF, -10, armL=120, armR=120, outL=20, outR=20, mouth=.9, mouthw=1.5)
    wave(jax, 138, 190, "z", ROOF, ROOF + .06, 3)
    place(boss, 138, 1.3, 1.0, 1.38, 10, armL=76, armR=76, outL=-10, outR=-10)

    # 5 | 192-246 | "Grandma does parkour."
    cut(192, grandma, milo)
    place(milo, 192, 1.9, -1.3, CRATE, 40, turn=20, eyes=1.2, brow=.6, mouth=.4)
    place(grandma, 192, 6.0, .4, ROOF, -40, armL=30, armR=30, outL=60, outR=60, eyes=1.2, brow=-.3, angry=14, mouth=.8, mouthw=1.5)
    hop(grandma, 196, 206, 4.7, -.6, CRATE, 1.0)
    grandma.to(208, 210, yaw=-10)
    hop(grandma, 212, 224, 3.4, -2.1, STOOL, 1.5)
    grandma.to(212, 223, "SINE", pitch=360)                                     # front flip
    grandma.to(226, 230, armL=160, armR=160, outL=-24, outR=-24, mouth=1.2, mouthw=1.7, angry=0, brow=.8, yaw=0)         # nailed it
    milo.to(200, 224, "SINE", turn=-14)
    milo.to(216, 220, mouth=1.8, eyes=1.7, brow=1.6, armL=40, armR=40, outL=50, outR=50)
    milo.to(230, 234, armL=70, armR=70, outL=-22, outR=-22, mouthw=1.6)
    wave(milo, 234, 245, "armL", 60, 78, 3)

    # 6 | 246-300 | "Jax surfs to work on an ironing board."
    cut(246, jax)
    place(jax, 246, .6, -1.6, .62, -22, sq=.95, armL=80, armR=70, outL=76, outR=76, lean=10, eyes=1.0, brow=.3, mouth=1.4, mouthw=1.7, legL=16, legR=-16)
    jax.to(246, 300, "SINE", x=4.4)
    wave(jax, 246, 298, "side", -9, 9, 8)
    wave(jax, 246, 298, "z", .58, .72, 6)
    jax.to(276, 280, armR=128, outR=10, mouth=1.0)

    # 7 | 300-354 | "The bakery fired the oven."
    cut(300, baker, milo)
    place(baker, 300, 2.35, -2.0, CRATE, 28, armL=66, armR=60, outL=-24, outR=-24, mouth=.6, mouthw=1.7, brow=.4)
    talk(baker, 302, 330, 1.0)
    place(milo, 300, 4.25, -1.7, STOOL, -34, eyes=1.0, brow=.4, mouth=.4)
    milo.to(326, 330, eyes=1.5, brow=1.4, mouth=.8, mouthw=1.5, armL=60, armR=60, outL=-16, outR=-16)
    baker.to(334, 338, nod=14, brow=1.4, eyes=1.5, mouth=.4, mouthw=.8)          # a bit crispy

    # 8 | 354-420 | "I rent a stool. Eight hundred a month. Utilities not included."
    cut(354, milo, t3)
    place(milo, 354, 2.4, -2.3, STOOL, 10, eyes=.8, brow=.5, mouth=.4, armL=30, armR=30, outL=30, outR=30)
    talk(milo, 356, 372, .9)
    wave(milo, 356, 412, "side", -7, 7, 6)                                      # one leg is shorter
    place(t3, 354, 3.95, -2.0, CRATE, -30, eyes=.8, brow=.2, mouth=.4, mouthw=1.7, armR=78, outR=-6)                      # rent day
    wave(t3, 376, 400, "armR", 70, 90, 4)
    talk(t3, 376, 400, 1.0)
    milo.to(378, 382, turn=24, eyes=1.7, brow=1.5, mouth=1.4, mouthw=.9)
    milo.to(402, 406, turn=0, nod=8, eyes=.6, brow=-.2, mouth=.3, mouthw=1.5)

    # 9 | 420-474 | "Rich people have bunk beds."
    cut(420, boss, milo)
    place(boss, 420, 3.85, -1.0, BUNK, -14, eyes=.7, brow=.6, mouth=.6, mouthw=1.8, armR=72, outR=-10, nod=10)
    boss.to(436, 440, armL=140, outL=-10)
    wave(boss, 440, 470, "outL", -12, 18, 5)
    talk(boss, 440, 460, .8, .7)
    place(milo, 420, 2.1, -2.9, STOOL, 24, nod=-16, turn=22, eyes=1.3, brow=1.0, mouth=.7, mouthw=.8)
    milo.to(450, 454, turn=-10, nod=6, eyes=.6, brow=-.3, mouth=.3, mouthw=1.4)

    # 10 | 474-540 | "I told my date I own a couch. She proposed."
    cut(474, milo, girl)
    place(milo, 474, 2.35, -2.4, COUCH, 24, eyes=.8, brow=.6, mouth=.7, mouthw=1.6, armR=96, outR=16)
    talk(milo, 476, 498, 1.0)
    place(girl, 474, 3.75, -2.4, COUCH, -26, eyes=1.0, brow=.4, mouth=.4, mouthw=1.4)
    girl.to(492, 495, eyes=1.7, brow=1.5, mouth=.8)
    girl.to(506, 511, sq=.86, armR=84, outR=-20, mouth=1.4, mouthw=1.6, eyes=1.2, nod=-8)                                 # down on one knee
    milo.to(512, 516, eyes=1.8, brow=1.7, mouth=1.6, mouthw=.9, armR=60, armL=60, outL=-40, outR=-40)
    milo.shake(520, 534, "nod", 9)                                              # yes yes yes

    # 11 | 540-606 | "But then one o'clock came, and the lava didn't leave."
    cut(540, milo)
    place(milo, 540, 2.3, -2.3, STOOL, 20, turn=26, nod=-12, eyes=1.0, brow=.4, mouth=.5, armL=112, outL=26)
    talk(milo, 542, 566, 1.0)
    milo.to(570, 574, turn=0, nod=24, eyes=1.5, brow=1.3, mouth=.4, mouthw=.8, armL=10, outL=10)
    milo.to(588, 592, nod=0, turn=0, yaw=0, eyes=1.7, brow=1.5, mouth=.3, mouthw=1.7)

    # 12 | 606-654 | "It started going up."
    cut(606, milo)
    place(milo, 606, 3.05, -2.4, STOOL, 0, nod=20, eyes=1.5, brow=1.4, mouth=.4, armL=20, armR=20, outL=40, outR=40)
    milo.to(620, 624, nod=0, eyes=1.8, brow=1.8, mouth=1.8, mouthw=1.0, armL=60, armR=60, outL=60, outR=60)
    wave(milo, 624, 653, "legL", 0, 40, 4)
    wave(milo, 626, 653, "legR", 0, 40, 4)

    # 13 | 654-714 | "We lost the stools. Then the couch. Then Dave."
    cut(654, dave)
    place(dave, 654, 4.2, -2.2, CRATE - .62, -10, eyes=1.0, brow=.4, mouth=.4, mouthw=1.4)
    dave.to(672, 676, turn=40, eyes=1.5, brow=1.3)
    dave.to(684, 688, turn=0, armL=150, outL=-20, eyes=.9, mouth=.7, mouthw=1.8, brow=.6)                                # thumbs up, forever
    dave.to(690, 713, "LINEAR", z=-1.35)

    # 14 | 714-774 | "So we stacked everything we had."
    cut(714, milo, grandma, jax, baker, boss)
    place(grandma, 714, 4.15, -1.1, 2.42, -8, armL=60, armR=60, outL=40, outR=40, eyes=1.4, brow=1.2, mouth=.8)
    place(boss, 714, 1.75, -1.0, 2.42, 10, armL=60, armR=60, outL=50, outR=50, eyes=1.5, brow=1.4, mouth=1.0)
    place(baker, 714, 4.05, -.9, 5.0, -10, armL=60, armR=60, outL=-10, outR=-10, eyes=1.3, brow=1.0)
    place(jax, 714, 1.95, -.9, 5.0, 12, armL=160, armR=20, outL=-20, outR=40, eyes=1.3, mouth=1.1, mouthw=1.6)
    for a in (grandma, boss, baker, jax):
        wave(a, 714, 773, "side", -4, 4, 9)
    place(milo, 714, 3.0, -1.0, 8.05, 0, armL=70, armR=70, outL=78, outR=78, eyes=1.5, brow=1.3, mouth=.5)
    wave(milo, 714, 773, "side", -6, 6, 9)

    # 15 | 774-834 | "And at the very top, I heard somebody giggle."
    cut(774, milo)
    place(milo, 774, 3.0, -1.0, TOP, 0, armL=30, armR=30, outL=40, outR=40, eyes=1.1, brow=.8, mouth=.5)
    talk(milo, 776, 804, 1.0)
    milo.to(808, 811, look=.6, eyes=1.4)
    milo.to(816, 820, turn=40, nod=-18, brow=1.5, mouth=.7, mouthw=.8)

    # 16 | 834-894 | "THE FLOOR IS LAVA!"
    cut(834, milo, kid)
    place(milo, 834, 3.0, -1.0, TOP, 196, nod=-20, armL=20, armR=20, outL=40, outR=40)
    milo.to(850, 854, armL=60, armR=60, outL=70, outR=70)
    place(kid, 834, 6, 128, -165, 2, big=100, eyes=1.1, brow=1.0, mouth=1.0, mouthw=1.8, nod=10)
    kid.to(836, 846, "BACK", z=-91)                                             # peekaboo
    talk(kid, 848, 878, 2.0, 1.2)
    kid.to(848, 853, armL=150, armR=150, outL=-34, outR=-34)
    kid.to(880, 884, mouthw=1.9, eyes=.8)

    # 17 | 894-954 | "This isn't a town. It's a rug."
    cut(894, kid)
    place(kid, 894, 3.5, 172, -36, 0, big=60, legL=84, legR=84, armL=40, armR=60, outL=20, outR=10, nod=24, mouth=.8, mouthw=1.7, brow=.5)
    talk(kid, 900, 940, .9, .7)
    wave(kid, 896, 950, "armR", 46, 84, 6)

    # 18 | 954-1008 | "So I yelled, 'Hey! New game!'"
    cut(954, milo)
    place(milo, 954, 3.0, -1.0, TOP, 0, nod=-14, eyes=1.2, brow=1.0, mouth=.6, armL=118, armR=118, outL=-30, outR=-30)
    milo.to(964, 967, "SINE", sq=.92)
    milo.to(967, 970, sq=1.05)
    talk(milo, 966, 996, 2.0, .5)
    milo.to(998, 1002, brow=1.5, eyes=1.5, mouthw=1.7, armL=80, armR=80)

    # 19 | 1008-1056 | "He said, 'Okay. The floor is...'"
    cut(1008, kid, milo)
    place(milo, 1008, 3.0, -1.0, TOP, 196, nod=-20)
    place(kid, 1008, 6, 128, -91, 2, big=100, eyes=1.0, brow=1.0, look=.5, mouth=.4, mouthw=.9, armR=126, outR=-34, nod=8, tilt=8)                # thinking very hard
    talk(kid, 1012, 1022, .9, .3)
    kid.to(1026, 1030, look=-.5, tilt=-8)
    kid.to(1042, 1045, look=0, tilt=0, eyes=1.6, brow=1.7, mouth=2.0, mouthw=1.7, armR=150, armL=150, outL=-34, outR=-34)

    # 20 | 1056-1128 | "...ice cream." "Best day of my life. We even got Dave back."
    cut(1056, milo, grandma, jax, dave, baker)
    place(milo, 1056, 2.5, -2.6, 4.2, 0, armL=70, armR=70, outL=70, outR=70, mouth=1.8, eyes=1.5, brow=1.4)
    milo.to(1056, 1061, "QUAD", z=.1)
    milo.to(1061, 1063, "SINE", sq=.8)
    milo.to(1063, 1069, sq=1)
    milo.to(1066, 1070, armL=74, outL=-20, armR=30, outR=20, mouthw=1.8, eyes=.8)                                      # got a cone
    talk(milo, 1072, 1100, 1.1, .8)
    for a, x, y, d in ((grandma, 1.65, -1.2, 3), (jax, 3.1, -.6, 5), (baker, 4.6, -.8, 7)):
        place(a, 1056, x, y, 5 + d * .3, 0, armL=150, armR=150, outL=-20, outR=-20, mouth=1.4, mouthw=1.6, eyes=1.2, brow=1.0)
        a.to(1056 + d, 1062 + d, "QUAD", z=.1)
        a.to(1062 + d, 1064 + d, "SINE", sq=.8)
        a.to(1064 + d, 1070 + d, sq=1)
        a.jump(1082 + d, 1092 + d, .35)
        a.jump(1104 + d, 1114 + d, .35)
    place(dave, 1056, 3.85, -2.5, -2.2, -6, armL=100, outL=-6, mouth=.8, mouthw=1.8, brow=.7)
    dave.to(1092, 1098, "BACK", z=-.62)                                          # the thumb comes first

    # 21 | 1128-1188 | "Then his mom yelled, 'Clean up your toys!'"
    line = ((milo, 2.6, -2.6, .1), (jax, 3.1, -.6, .1), (grandma, 1.65, -1.2, .1), (dave, 3.85, -2.5, -.62), (baker, 4.6, -.8, .1))
    cut(1128, *(a for a, *_ in line))
    for i, (a, x, y, z) in enumerate(line):
        place(a, 1128, x, y, z, 0, eyes=1.0, brow=.8, mouth=1.0, mouthw=1.7, armL=74, outL=-20, armR=30, outR=20)
        a.to(1138 + i, 1141 + i, "BACK", turn=(-34, -30, 20, -30, -40)[i], nod=-16, eyes=1.7, brow=1.6, mouth=.5, mouthw=.8, armR=5, outR=5)

    # 22 | 1188-1236 | "...What toys?"
    cut(1188, milo)
    place(milo, 1188, 3.05, -2.4, .1, 0, armL=74, outL=-24, turn=-26, eyes=1.1, brow=.8, mouth=.3, mouthw=1.3)
    milo.to(1192, 1196, turn=0)
    talk(milo, 1197, 1210, .9)
    milo.to(1216, 1219, look=.55, brow=1.1)
    milo.to(1226, 1229, look=-.55)

    # 23 | 1236-1302 | (the hand) "Oh. WE'RE the toys."
    cut(1236, milo, jax)
    place(milo, 1236, 2.2, -2.5, .1, 0, eyes=1.1, brow=.6, mouth=.3, armL=74, outL=-24)
    place(jax, 1236, 4.0, -1.2, .1, 0, mouth=.8, mouthw=1.6, brow=.4, armL=80, outL=-20)
    jax.to(1246, 1250, nod=-34, eyes=1.8, brow=1.7, mouth=1.8, mouthw=.9)
    jax.to(1257, 1270, "QUAD", z=9)
    wave(jax, 1257, 1270, "legL", 0, 50, 3)
    milo.to(1254, 1258, turn=46, nod=-10, eyes=1.8, brow=1.7, mouth=1.2)
    milo.to(1266, 1270, turn=0, nod=0, eyes=1.5, brow=1.3, mouth=.4, mouthw=1.4, armL=20)
    talk(milo, 1271, 1289, .9)
    milo.to(1293, 1302, "QUAD", z=7)
    milo.to(1293, 1295, armL=70, armR=70, outL=70, outR=70, mouth=2.0, eyes=1.9, brow=1.8)

    # 24 | 1302-1368 | "So now we live in a box. Dave's foot is in my ear."
    pile = ((milo, 80.0, -1.0, .15, 0), (grandma, 81.35, -.2, .9, -14), (baker, 78.55, .1, 1.0, 14), (jax, 80.75, .9, 1.5, -8), (girl, 79.4, 1.0, 1.7, 8))
    cut(1302, *(a for a, *_ in pile), dave)
    for a, x, y, z, yaw in pile:
        place(a, 1302, x, y, z, yaw, eyes=.7, brow=.2, mouth=.3, mouthw=1.4, armL=12, armR=12)
    talk(milo, 1304, 1326, .9)
    place(dave, 1302, 80.95, -.55, 2.35, 0, roll=104, legL=8, legR=-8, eyes=.9, mouth=.6, mouthw=1.8)
    wave(dave, 1306, 1366, "legR", -14, 6, 6)
    milo.to(1330, 1334, look=-.6, eyes=.6, brow=-.2, mouthw=1.5)
    milo.to(1350, 1354, look=0)

    # 25 | 1368-1440 | "But he's letting us out today! Guess what he wants to play."
    cut(1368, *(a for a, *_ in pile), kid, dave)
    place(dave, 1368, 81.05, -1.45, -.62, -8, armL=96, outL=-6, mouth=.8, mouthw=1.8, brow=.7)                          # still short
    for a, x, y, z, yaw in pile:
        place(a, 1368, x, y, z, yaw, eyes=1.1, brow=.8, mouth=.7, mouthw=1.6, armL=12, armR=12)
        a.to(1376, 1380, nod=-12, eyes=1.4, brow=1.2)
    place(kid, 1368, 80.2, 5.6, -8, 0, big=6, nod=20, eyes=1.1, brow=.9, mouth=1.2, mouthw=1.8)
    kid.to(1378, 1386, "BACK", z=-3.3)
    talk(kid, 1418, 1436, 1.8, 1.4)                                              # guess
    talk(milo, 1370, 1410, 1.1)
    milo.to(1380, 1384, nod=0, armL=60, armR=60, outL=50, outR=50, mouthw=1.8)
    milo.to(1420, 1423, armL=10, armR=10, outL=5, outR=5, eyes=1.7, brow=1.5, mouth=.3, mouthw=1.7)                       # oh no
    for a in (grandma, baker, jax, girl):
        a.to(1424, 1427, nod=0, eyes=1.8, brow=1.7, mouth=.5, mouthw=.8)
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
    show(build_boxes("Trafficlight", b), (0, 138), (192, 246), (300, 420), (474, 714), (1056, 1302))


# --- furniture: origin on the ground, front = -Y
def crate():
    b = [((0, 0, .45), (.86, .86, .86), "oak", .02, None)] + [((sx * .42, sy * .42, .45), (.12, .12, .90), "spruce", .015, None) for sx in (-1, 1) for sy in (-1, 1)]
    b += [((0, s * .42, z), (.90, .10, .12), "spruce", .012, None) for s in (-1, 1) for z in (.06, .84)] + [((s * .42, 0, z), (.10, .90, .12), "spruce", .012, None) for s in (-1, 1) for z in (.06, .84)]
    return build_boxes("Crate", b)


def stool():
    return build_boxes("Stool", [((0, 0, .79), (.62, .62, .12), "red", .03, None), ((0, 0, .70), (.52, .52, .08), "spruce", .01, None)]
                       + [((sx * .21, sy * .21, .34), (.09, .09, .68), "oak", .01, None) for sx in (-1, 1) for sy in (-1, 1)]
                       + [((0, s * .21, .36), (.42, .05, .05), "oak", .005, None) for s in (-1, 1)])


def table(w=1.5):
    return build_boxes("Table", [((0, 0, .75), (w, .95, .10), "oak", .02, None), ((0, 0, .66), (w - .15, .8, .10), "spruce", .01, None)]
                       + [((sx * (w / 2 - .12), sy * .36, .33), (.12, .12, .66), "spruce", .01, None) for sx in (-1, 1) for sy in (-1, 1)])


def couch(w=2.4, col="teal"):
    b = [((0, 0, .28), (w, 1.0, .40), col, .05, None), ((0, .42, .78), (w, .28, .90), col, .08, None)] + [((s * (w / 2 + .10), 0, .48), (.26, 1.04, .72), col, .07, None) for s in (-1, 1)]
    b += [((s * w / 4, -.06, .53), (w / 2 - .04, .86, .18), "cream", .05, None) for s in (-1, 1)] + [((sx * (w / 2), sy * .4, .05), (.12, .12, .12), "spruce", .01, None) for sx in (-1, 1) for sy in (-1, 1)]
    return build_boxes("Couch", b)


def fridge(h=1.7, col="white"):
    b = [((0, 0, h / 2), (.95, .85, h), col, .05, None), ((0, -.435, h * .64), (.97, .03, .04), "metalb", .003, None)] + [((.34, -.47, h * z), (.06, .07, h * .2), "metal", .01, None) for z in (.42, .80)]
    b += [((-.2, -.435, h * .82), (.16, .02, .12), "yellow", .003, None), ((-.02, -.435, h * .75), (.12, .02, .16), "red", .003, None), ((-.24, -.435, h * .72), (.1, .02, .1), "green", .003, None)]
    return build_boxes("Fridge", b)


def bunk():
    b = [((sx * 1.05, sy * .55, 1.45), (.14, .14, 2.9), "gold", .02, None) for sx in (-1, 1) for sy in (-1, 1)]
    for z in (.62, 2.1):
        b += [((0, 0, z), (2.2, 1.2, .14), "gold", .02, None), ((0, 0, z + .16), (2.0, 1.04, .18), "wool2", .05, None), ((.70, 0, z + .28), (.5, .8, .12), "white", .04, None), ((-.3, -.02, z + .255), (1.3, 1.1, .03), "red", .02, None)]
    b += [((0, .55, 2.75), (2.1, .06, .10), "gold", .01, None)] + [((-1.30, -.55 + s * .22, 1.3), (.07, .07, 2.4), "gold", .01, None) for s in (-1, 1)] + [((-1.30, -.55, .55 + k * .36), (.05, .44, .06), "gold", .01, None) for k in range(6)]
    return build_boxes("Bunk", b)


def at(ob, x, y, z=0.0, yaw=0.0, *spans):
    ob.location, ob.rotation_euler = (x, y, z), (0, 0, math.radians(yaw))
    return show(ob, *spans)


def flood(name, mat, texm, pts, *spans):
    """One huge slab whose top is the new floor. pts = keys for its height. Returns the empty that carries things floating on it."""
    top = bpy.data.objects.new(name + "_level", None)
    bpy.context.scene.collection.objects.link(top)
    keys(top, "location", 2, pts)
    w, d = 120, 160
    r = [(0, 0, w / texm, d / texm)] * 6
    ob = build_boxes(name, [((3.5, d / 2 - 30, -1.5), (w, d, 3), mat, .01, r)])
    ob.parent = top
    show(ob, *spans)
    return top, ob


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    build_light()
    P, r = pigeon, random.Random(4)
    milo, dave = cast["milo"], cast["t1"]
    # ---- the lava
    hot = (0, 894), (954, 1056)
    top, sea = flood("Lava", "lava", 4, [(0, .2, C), (606, .2, "SINE"), (652, .72, C), (654, .45, C), (714, 1.25, "SINE"), (773, 1.5, C)], *hot)
    keys(sea, "location", 1, [(0, 37, L), (16, 0, L), (END, -7, C)])                 # it comes down the street
    lip = build_boxes("Lava_front", [((x * .9 + r.uniform(-.2, .2), -29.6 + r.uniform(-.7, .9), r.uniform(.2, 1.1)), (1.1, r.uniform(.8, 2.0), r.uniform(1.0, 2.8)), "lava", .08, None) for x in range(-20, 30)])
    lip.parent = sea
    keys(lip, "location", 2, [(0, 0, L), (7, -1.9, C)])
    show(lip, 0, 20)
    for k in range(34):                                                              # crust
        x, y, w = r.uniform(-7, 13), r.uniform(-5.5, 13), r.uniform(.4, 1.1)
        o = build_boxes("Crust", [((0, 0, 0), (w, w * r.uniform(.6, 1), .07), "crust", .02, None), ((w * .5, w * .2, 0), (w * .5, w * .5, .06), "crust", .02, None)])
        o.parent = top
        o.location[2] = .01
        for a, v in ((0, x), (1, y)):
            keys(o, "location", a, [(0, v, L), (END, v + r.uniform(-3, 3), L)])
        show(o, (16, 894), (954, 1056))
    for k in range(46):                                                              # bubbles
        x, y, w = r.uniform(-2.5, 8.5), r.uniform(-3.4, 7), r.uniform(.14, .32)
        o = build_boxes("Bubble", [((0, 0, 0), (w, w, w), "lava2", w * .2, None)])
        o.parent = top
        o.location[0], o.location[1] = x, y
        f, zs, ss = r.randint(16, 50), [], []
        while f < 1056:
            t = r.randint(9, 16)
            zs += [(f, -.2, "SINE"), (f + t, .06, "QUART"), (f + t + 5, .7, "QUAD"), (f + t + 11, -.3, C)]
            ss += [(f, .7, "SINE"), (f + t, 1.0, "SINE"), (f + t + 11, .25, C)]
            f += t + r.randint(20, 60)
        keys(o, "location", 2, zs)
        for a in range(3):
            keys(o, "scale", a, ss)
        show(o, (16, 894), (954, 1056))
    # ---- 1: noon
    def clock(x, y, hour, *spans):
        b = [((x, y + .1, 1.35), (.16, .16, 2.7), "metalb", .02, None), ((x, y, 3.2), (1.30, .22, 1.30), "metalb", .08, None), ((x, y - .10, 3.2), (1.12, .06, 1.12), "white", .03, None)]
        b += [((x + math.sin(a * math.pi / 6) * .46, y - .14, 3.2 + math.cos(a * math.pi / 6) * .46), (.07, .03, .07) if a % 3 else (.12, .03, .12), "shadow", .004, None) for a in range(12)]
        show(build_boxes("Clock", b), *spans)
        for n, h, w, ang, m, dy in (("minute", .40, .07, 0, "shadow", .17), ("hour", .28, .10, hour * 30, "red", .20)):
            o = build_boxes("Clock_" + n, [((0, 0, h / 2), (w, .03, h), m, .005, None)])
            o.location, o.rotation_euler = (x, y - dy, 3.2), (0, math.radians(ang), 0)
            show(o, *spans)
    clock(5.25, .9, 12, 0, 72)
    at(stool(), 2.5, -2.4, 0, 8, 0, 72), at(crate(), 4.3, -1.3, 0, 6, 0, 72), at(table(1.2), 1.2, -.6, 0, 0, 0, 72)
    at(taxi("roof_blue"), 3.35, .1, 0, 0, 0, 72)
    # ---- 2-3: Dave
    at(stool(), 2.35, -2.3, 0, 4, 72, 108)
    dust(74, (3.75, -2.3, .25), 9, .8, .10, "lava2"), dust(99, (3.75, -2.3, .25), 12, 1.0, .12, "lava2", 1)
    for k in range(9):
        o = build_boxes("Smoke", [((0, 0, 0), (.22, .22, .22), "steam", .04, None)])
        f, x = 88 + k * 2, 3.75 + r.uniform(-.4, .4)
        keyvec(o, "location", [(f, (x, -2.0, .3), "QUART"), (f + 18, (x + r.uniform(-.4, .4), -1.7, 2.4), C)])
        for a in range(3):
            keys(o, "scale", a, [(f, 1.2, L), (f + 18, .1, C)])
        show(o, f, min(108, f + 18))
    at(crate(), 2.35, -2.3, 0, 4, 108, 138), at(crate(), 3.75, -2.25, 0, -6, 108, 138)
    # ---- 4: home sweet home
    at(couch(1.5, "rose"), 3.05, -2.62, 0, 0, 138, 192), at(table(1.2), 1.95, -1.2, 0, 6, 138, 192), at(fridge(), 4.15, -.95, 0, -6, 138, 192)
    at(taxi("roof_blue"), 5.3, .5, 0, 8, 138, 192)
    show(build_boxes("Mailbox", [((1.3, 1.0, .69), (1.0, .85, 1.38), "roof_blue", .06, None), ((1.3, .56, 1.0), (.62, .05, .10), "black", .005, None)]), 138, 192)
    mug = build_boxes("Mug", [((0, 0, 0), (.17, .17, .20), "white", .02, None), ((0, 0, .09), (.12, .12, .04), "beard", .005, None), ((.11, 0, 0), (.06, .04, .12), "white", .005, None)])
    hold(mug, milo, "Arm.L", (0, -.70, .12), (math.radians(-64), 0, 0), 138, 192)
    b = [((0, 0, 0), (.42, .02, .34), "white", .004, None)] + [((-.02, -.012, .10 - k * .07), (.32, .01, .03), "metalb", .002, None) for k in range(4)]
    hold(build_boxes("Newspaper", b), cast["boss"], "Arm.L", (-.30, -.62, .22), (math.radians(-70), 0, 0), 138, 192)
    P(138, 192, 4.15 - .25, -1.25, 1.7, 20, .7)
    # ---- 5: parkour
    at(crate(), 1.9, -1.3, 0, 4, 192, 246), at(crate(), 4.7, -.6, 0, -8, 192, 246), at(stool(), 3.4, -2.1, 0, 0, 192, 246), at(taxi("roof_blue"), 6.0, 0, 0, 0, 192, 246)
    # ---- 6: the commute
    b = [((0, 0, -.04), (1.7, .52, .08), "wool2", .03, None), ((.95, 0, -.04), (.30, .36, .08), "wool2", .03, None), ((1.15, 0, -.04), (.16, .20, .08), "wool2", .02, None), ((0, 0, -.10), (1.5, .40, .05), "metal", .01, None)]
    b += [((-.6 + k * .4, 0, .003), (.14, .53, .012), "roof_blue", .002, None) for k in range(5)]
    board = build_boxes("Ironing_board", b)
    keys(board, "location", 0, [(246, .6, "SINE"), (300, 4.4, C)])
    board.location[1] = -1.6
    keys(board, "location", 2, [(246, .60, "SINE"), *((252 + 6 * i, .70 if i % 2 == 0 else .56, "SINE") for i in range(9))])
    keys(board, "rotation_euler", 1, [(246 + 8 * i, math.radians(-7 if i % 2 else 3), "SINE") for i in range(8)])
    show(board, 246, 300)
    body, _ = P(246, 300, 0, 0, 0, 90, .75, peck=False)                              # carpool
    body.parent = board
    body.location = (.92, 0, 0)
    for f in range(248, 298, 4):
        dust(f, (.6 + (f - 246) / 54 * 3.8 - .8, -1.6, .3), 5, 1.1, .16, "lava2", f)
    at(fridge(1.7), 1.2, .9, 0, 10, 246, 300), at(crate(), 6.4, .7, 0, 14, 246, 300), at(couch(1.8, "rose"), 4.2, 1.6, 0, 0, 246, 300)
    # ---- 7: the bakery
    at(crate(), 2.35, -2.0, 0, 10, 300, 354), at(stool(), 4.25, -1.7, 0, 0, 300, 354)
    a, e = Vector((2.62, -2.55, 1.98)), Vector((3.35, -2.75, .62))
    pole = build_boxes("Pole", [((0, 0, 0), (.06, .06, (e - a).length), "oak", .01, None)])
    pole.location, pole.rotation_mode = (a + e) / 2, "QUATERNION"
    pole.rotation_quaternion = (e - a).to_track_quat("Z", "Y")
    show(pole, 300, 354)
    for m, m2, s0, s1 in (("bread", "carrot", 300, 332), ("shadow", "crust", 332, 354)):
        o = build_boxes("Loaf", [((0, 0, 0), (.66, .32, .28), m, .06, None)] + [((-.18 + k * .18, 0, .145), (.05, .24, .02), m2, .005, None) for k in range(3)])
        o.location, o.rotation_euler[2] = (3.35, -2.75, .62), math.radians(-8)
        show(o, s0, s1)
    for k in range(7):
        o = build_boxes("Flame", [((0, 0, .14), (.15, .15, .30), ("lava2", "lityellow")[k % 2], .03, None)])
        o.location = (3.35 + r.uniform(-.26, .26), -2.75 + r.uniform(-.14, .1), .74)
        for q in range(3):
            keys(o, "scale", q, [(f, r.uniform(.5, 1.3), "SINE") for f in range(330, 357, 3)])
        show(o, 332, 354)
    at(table(1.4), .9, .3, 0, 0, 300, 354)
    for k in range(3):
        o = build_boxes("Loaf", [((0, 0, 0), (.40, .24, .22), "bread", .05, None)])
        at(o, .55 + k * .42, .2, .91, 20, 300, 354)
    # ---- 8: rent
    st = at(stool(), 2.4, -2.3, 0, 0, 354, 420)
    keys(st, "rotation_euler", 1, [(354 + 6 * i, math.radians(4 if i % 2 else -4), "SINE") for i in range(12)])
    at(crate(), 3.95, -2.0, 0, 6, 354, 420), at(couch(2.0, "rose"), 4.4, .9, 0, 0, 354, 420)
    # ---- 9: the rich
    at(bunk(), 3.75, -1.0, 0, 0, 420, 474), at(stool(), 2.1, -2.9, 0, 0, 420, 474)
    for k in range(3):
        at(build_boxes("Pillow", [((0, 0, 0), (.5, .34, .16), ("lilac", "gold", "teal")[k], .05, None)]), 3.3 + k * .42, -.75, .95 + k * .05, 20 * k, 420, 474)
    P(420, 474, 3.0, -1.2, .88, 10, .8)
    # ---- 10: a catch
    at(couch(2.5), 3.05, -2.32, 0, 0, 474, 540)
    ring = build_boxes("Ring", [((s * .05, 0, 0), (.025, .03, .12), "gold", .004, None) for s in (-1, 1)] + [((0, 0, z), (.12, .03, .025), "gold", .004, None) for z in (-.06, .06)] + [((0, 0, .12), (.09, .09, .09), "tear", .01, None)])
    ring.scale = (1.7,) * 3
    hold(ring, cast["girl"], "Arm.R", (0, -.74, .10), (math.radians(-84), 0, 0), 508, 540)
    for k in range(9):
        o = build_boxes("Heart", [((s * .055, 0, .05), (.11, .05, .10), "red", .01, None) for s in (-1, 1)] + [((0, 0, -.02), (.16, .05, .09), "red", .01, None), ((0, 0, -.08), (.07, .05, .06), "red", .01, None)])
        f, x = 511 + k * 3, r.uniform(2.3, 3.9)
        o.scale = (r.uniform(1.0, 1.8),) * 3
        keyvec(o, "location", [(474, (x, -1.8, 1.6), C), (f, (x, -1.8, 1.6), "QUART"), (540, (x + r.uniform(-.3, .3), -1.8, r.uniform(2.9, 3.7)), C)])
        show(o, f, 540)
    # ---- 11-12: one o'clock
    clock(4.15, -.9, 1, 540, 606)
    at(stool(), 2.3, -2.3, 0, 0, 540, 606), at(stool(), 3.05, -2.4, 0, 0, 606, 654)
    at(fridge(), 1.1, .2, 0, 8, 540, 654), at(couch(1.8, "rose"), 5.0, .9, 0, 0, 606, 654)
    # ---- 13: losses
    for o, x, y, f, g, z in ((stool(), 1.6, -2.6, 656, 668, -1.1), (couch(1.5, "rose"), 2.8, -1.8, 670, 688, -1.5), (crate(), 4.2, -2.2, 690, 713, -1.63)):
        keyvec(o, "location", [(654, (x, y, 0), C), (f, (x, y, 0), L), (g, (x, y, z), C)])
        keys(o, "rotation_euler", 1, [(654, 0, C), (f, 0, "SINE"), (g, 0 if z == -1.63 else .5, C)])
        show(o, 654, 714)
        dust(f + 4, (x, y, .5), 10, 1.0, .14, "lava2", f)
    # ---- 14-19: everything we had
    o = build_boxes("Base", [((3.0 + (k - 1) * 1.15, -1.0, .45 + j * .9), (1.1, 1.0, .88), "oak" if (k + j) % 2 else "spruce", .03, None) for k in range(3) for j in range(2)])
    show(o, 714, 774)
    for o, x, y, z, yaw in ((couch(3.3), 3.0, -1.0, 1.8, 0), (fridge(1.78, "spruce"), 2.95, -.85, 2.42, 0), (table(3.1), 3.0, -.95, 4.2, 0), (fridge(1.7), 3.02, -.9, 5.0, 0), (stool(), 3.0, -1.0, 7.2, 0)):
        at(o, x, y, z, yaw, 714, 774)
    up = TOP - 8.05                                                                  # and from here on it is even higher
    for o, z in ((fridge(1.7), 5.0), (stool(), 7.2), (fridge(1.78, "spruce"), 3.22), (table(3.1), 2.42)):
        at(o, 3.0, -1.0, z + up, 0, (774, 894), (954, 1056))
    for dz, *spans in ((0, (714, 774)), (up, (774, 894), (954, 1056))):
        d = build_boxes("Drawer", [((3.0, -.95, 6.95), (1.1, .85, .50), "oak", .03, None), ((3.0, -1.39, 6.95), (.9, .03, .34), "spruce", .01, None), ((3.0, -1.42, 6.95), (.16, .05, .06), "gold", .01, None)])
        d.location[2] = dz
        show(d, *spans)
    P(714, 774, 3.55, -1.2, 5.0, -10, .9)
    # ---- 17: what it really looks like
    rug = [((3.5, 30, -.75), (160, 180, .7), "leaves", .1, [(0, 0, 10, 11)] * 6)]
    rug += [((3.5, 30, -.42), (160, 13, .1), "asphalt", .02, None), ((-48, 30, -.41), (13, 180, .1), "asphalt", .02, None), ((56, 30, -.41), (13, 180, .1), "asphalt", .02, None), ((3.5, -30, -.40), (160, 13, .1), "asphalt", .02, None), ((3.5, 95, -.40), (160, 13, .1), "asphalt", .02, None)]
    rug += [((-74 + k * 12, y, -.32), (6, 1, .06), "paint", .01, None) for k in range(14) for y in (-30, 30, 95) if y != 30 or not -16 < -74 + k * 12 < 24] + [((x, -54 + k * 12, -.32), (1, 6, .06), "paint", .01, None) for k in range(15) for x in (-48, 56)]
    rug += [((3.5 + s * 78, 30, -.25), (6, 182, .3), "red", .1, None) for s in (-1, 1)] + [((3.5, 30 + s * 88, -.25), (162, 6, .3), "red", .1, None) for s in (-1, 1)]
    rug += [((3.5 + s * 82, -58 + k * 4, -.7), (6, 1.8, .4), "cream", .1, None) for s in (-1, 1) for k in range(45)]
    rug += [((-24, -44, -.33), (26, 14, .1), "roof_blue", .02, None), ((30, 66, -.33), (24, 18, .1), "roof_blue", .02, None), ((-24, -44, -.27), (20, 9, .05), "tear", .02, None), ((30, 66, -.27), (18, 12, .05), "tear", .02, None)]
    for x, y, m in ((-66, 60, "yellow"), (-66, 0, "red"), (74, 60, "lilac"), (74, -5, "yellow"), (-20, 65, "red"), (30, -48, "lilac")):               # printed houses
        rug += [((x, y, -.33), (10, 10, .1), m, .02, None), ((x, y + 7, -.33), (12, 4, .1), "roof_red", .02, None), ((x, y + 10, -.33), (6, 3, .1), "roof_red", .02, None), ((x, y - 3, -.27), (3, 4, .05), "white", .02, None)]
    fit = [(0, 0, 1, 1)] * 6
    rug += [((3.5 + (i - 12) * 26, -272 + j * 26, -4), (25.8, 25.8, 2), "oak", .2, fit) for i in range(25) for j in range(27)]
    rug += [((3.5, 430, 150), (700, 4, 300), "kidwall", .2, None), ((3.5, 426, 4), (700, 6, 16), "white", .5, None)]
    rug += [((-150, 426, 150), (110, 4, 130), "white", 1, None), ((-150, 424, 150), (98, 4, 118), "glass", .5, fit), ((165, 395, 24), (190, 60, 40), "spruce", 2, None), ((165, 392, 52), (180, 64, 22), "wool2", 5, None), ((170, 388, 58), (150, 70, 20), "red", 5, None)]
    for x, y, z, s, m in ((-78, 150, 9, 24, "red"), (-104, 158, 9, 24, "yellow"), (-90, 154, 33, 24, "roof_blue"), (96, 136, 8, 22, "green"), (112, 20, 8, 22, "yellow"), (-108, 10, 8, 22, "lilac")):
        rug += [((x, y, z), (s, s, s), m, 1.6, None)] + [((x, y - s / 2, z), (s * .7, .6, s * .7), "white", .2, None), ((x, y - s / 2 - .3, z), (s * .4, .6, s * .4), m, .2, None)]
    rug += [((-112, 75, 0), (7, 46, 7), "carrot", 2, None), ((-112, 49, 0), (4.5, 7, 4.5), "carrot", 1, None), ((104, 75, 10), (26, 26, 26), "white", 7, None), ((104, 75, 10), (26.6, 26.6, 7), "red", 2, None)]
    show(build_boxes("Rug", rug), 894, 954)
    car = taxi("red")
    car.scale, car.location, car.rotation_euler[2] = (9, 9, 9), (56, -14, -.3), math.radians(8)
    show(car, 894, 954)
    # ---- 20-23: a much better game
    top2, _ = flood("Icecream", "icecream", 4, [(0, .1, C)], 1056, 1302)
    b = []
    for k in range(26):
        x, y, s = r.uniform(-6, 13), r.uniform(.2, 12), r.uniform(.6, 1.5)
        if 1.5 < y < 14 and 6 < x or y > 4.6 and not 1.6 < x < 5.6:
            continue
        m = ("icecream", "scoopw", "scoopb")[k % 3]
        b += [((x, y, s * .2), (s, s, s * .8), m, s * .2, None), ((x, y, s * .72), (s * .7, s * .7, s * .4), m, s * .15, None), ((x, y, s * 1.0), (s * .2, s * .2, s * .2), "red", s * .06, None)]
    for x, y, s, m in ((5.6, .8, 1.5, "scoopw"), (.2, .4, 1.3, "scoopb")):
        b += [((x, y, s * .2), (s, s, s * .8), m, s * .2, None), ((x, y, s * .72), (s * .7, s * .7, s * .4), m, s * .15, None), ((x, y, s * 1.0), (s * .2, s * .2, s * .2), "red", s * .06, None)]
    b += [((x, -3.55, .10), (.34, .28, .22), "cream", .06, None) for x in (1.1, 5.2)]
    show(build_boxes("Scoops", b), 1056, 1302)
    dust(1061, (2.5, -2.6, .1), 16, 1.6, .16, "icecream")
    dust(1093, (3.85, -2.5, .1), 14, 1.2, .14, "icecream", 2)
    for n, s in (("milo", (1066, 1302)), ("jax", (1128, 1257)), ("grandma", (1128, 1188)), ("baker", (1128, 1188))):
        cone = build_boxes("Cone", [((0, 0, -.10), (.10, .10, .12), "bread", .01, None), ((0, 0, .0), (.16, .16, .12), "bread", .01, None), ((0, 0, .14), (.24, .24, .20), "icecream", .05, None), ((0, 0, .27), (.18, .18, .12), "scoopw", .04, None), ((0, 0, .36), (.07, .07, .07), "red", .02, None)])
        hold(cone, cast[n], "Arm.L", (0, -.70, .16), (math.radians(-74), 0, 0), *s)
    for f0, f1, x, y in ((1056, 1128, 1.75, -3.4), (1128, 1188, 1.75, -3.4), (1236, 1302, 5.0, -3.0)):
        P(f0, f1, x, y, .1, 20, 1, "chick")
    # ---- 23: clean up
    for x, y, f0, f1, g0, g1 in ((4.0, -1.2, 1240, 1254, 1257, 1270), (2.2, -2.5, 1278, 1291, 1293, 1302)):
        b = [((0, 0, 1.55), (1.75, 1.3, 1.2), "kidskin", .16, None), ((0, .1, 3.0), (1.25, 1.1, 1.9), "kidskin", .14, None), ((0, .1, 4.4), (1.75, 1.55, 1.1), "white", .16, None), ((0, .1, 11), (1.6, 1.4, 13), "kidtop", .16, None)]
        b += [((s * .66, q, .35), (.42, .52, 1.7), "kidskin", .12, None) for s in (-1, 1) for q in ((-.33, .27) if s > 0 else (0,))]
        o = build_boxes("Hand", b)
        up = 8.9 if x > 3 else 6.9
        keyvec(o, "location", [(1236, (x, y, 16), C), (f0, (x, y, 16), "QUART"), (f1, (x, y, 1.5), C), (g0, (x, y, 1.5), "QUAD"), (g1, (x, y, 1.5 + up), C)])
        show(o, f0, 1302)
    # ---- 24-25: the toy box
    X = 80
    b = [((X + (i - 2.5) * 1.0, y * 1.0 - 2.5, -.1), (1, 1, .2), "oak", .01, None) for i in range(6) for y in range(6)]
    b += [((X, 3.0, z * .7 + .35), (6.4, .25, .68), "spruce", .04, None) for z in range(6)] + [((X + s * 3.1, .4, z * .7 + .35), (.25, 5.4, .68), "spruce", .04, None) for s in (-1, 1) for z in range(6)]
    b += [((X, 3.0, 4.3), (6.7, .45, .22), "gold", .04, None)] + [((X + s * 3.1, .4, 4.3), (.45, 5.6, .22), "gold", .04, None) for s in (-1, 1)]
    b += [((X + 1.35, -.2, .40), (1.0, 1.0, .98), "red", .06, None), ((X - 1.45, .1, .45), (1.05, 1.0, 1.08), "yellow", .06, None), ((X + .75, .95, .70), (1.1, 1.0, 1.58), "roof_blue", .06, None), ((X - .6, 1.05, .80), (1.1, 1.0, 1.78), "green", .06, None)]
    b += [((X - 2.4, 1.3, .8), (1.0, 1.0, 1.8), "lilac", .06, None), ((X + 2.35, 1.5, 1.0), (1.1, 1.1, 2.2), "carrot", .06, None), ((X + 2.45, -.9, .35), (.7, .7, .7), "teal", .05, None), ((X - 2.45, -1.0, .3), (.6, .6, .7), "roof_blue", .05, None)]
    b += [((X, -1.0, .02), (1.3, 1.0, .26), "cardboard", .04, None), ((X - 1.45, -.95, .32), (.5, .5, .5), "white", .15, None), ((X - 1.45, -.95, .32), (.52, .52, .14), "red", .04, None)]
    b += [((X, 16, 12), (60, .4, 40), "kidwall", .02, None), ((X, 4, -.6), (60, 40, .6), "oak", .02, [(0, 0, 8, 6)] * 6)]
    show(build_boxes("Toybox", b), 1302, END + 5)
    lid = build_boxes("Lid", [((0, -2.9, 0), (6.6, 6.0, .22), "spruce", .05, None), ((0, -2.9, -.12), (6.0, .4, .10), "gold", .02, None)])
    lid.location = (X, 3.0, 4.5)
    keys(lid, "rotation_euler", 0, [(1302, 0, C), (1370, 0, "QUART"), (1382, math.radians(-105), C)])
    show(lid, 1302, 1384)
    dark = build_boxes("Lid_shade", [((X - 7 + k * 2.2, -9, 8), (1.75, .1, 18), "black", .01, None) for k in range(9)])                                  # light through the slats
    dark.visible_camera = False
    show(dark, 1302, 1374)
    P(1302, 1368, X + 2.45, -.9, .70, -20, .9), P(1368, END + 5, X + 2.45, -.9, .70, -20, .9)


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
    dict(f=0, cam=((3.0, -8.2, 1.9), (3.0, -7.0, 1.8)), at=((3.0, -1.6, 1.75), (3.0, -1.6, 2.0)), lens=27, fs=7, focus="milo", who=("milo@0-8", "milo@16-72"), shake=((4, 20, .16),)),
    dict(f=72, cam=((3.05, -6.8, 1.9), (3.05, -6.5, 1.8)), at=((3.05, -2.3, 1.75), (3.05, -2.3, 1.7)), lens=28, fs=5.6, focus="t1", who=("t1", "milo")),
    dict(f=108, cam=((3.05, -6.6, 2.2), (3.05, -6.2, 2.2)), at=((3.05, -2.3, 2.0), (3.05, -2.3, 2.0)), lens=29, fs=5.6, focus="t1", who=("t1", "milo")),
    dict(f=138, cam=((3.05, -7.6, 2.3), (3.05, -7.0, 2.2)), at=((3.05, -1.9, 2.25), (3.05, -1.9, 2.25)), lens=27, fs=8, focus="milo", who=("milo", "grandma", "baker")),
    dict(f=192, cam=((3.3, -8.0, 2.1), (3.1, -7.0, 2.0)), at=((3.5, -1.4, 2.3), (3.0, -1.6, 2.1)), lens=26, fs=8, focus="grandma", who=("grandma@226-246", "milo")),
    dict(f=246, cam=((1.6, -6.4, 1.6), (4.6, -6.2, 1.6)), at=((1.2, -1.6, 1.7), (4.7, -1.6, 1.7)), lens=27, fs=5.6, focus="jax", who=("jax",)),
    dict(f=300, cam=((3.2, -7.2, 2.1), (3.2, -6.7, 2.0)), at=((3.2, -2.0, 1.95), (3.2, -2.0, 1.9)), lens=28, fs=6.3, focus="baker", who=("baker", "milo")),
    dict(f=354, cam=((3.05, -6.9, 2.2), (3.05, -6.4, 2.2)), at=((3.05, -2.3, 2.1), (3.05, -2.3, 2.1)), lens=29, fs=5.6, focus="milo", who=("milo", "t3")),
    dict(f=420, cam=((3.1, -8.2, 1.9), (3.1, -7.8, 2.1)), at=((3.1, -1.6, 2.6), (3.1, -1.6, 2.7)), lens=27, fs=8, focus="boss", who=("boss", "milo")),
    dict(f=474, cam=((3.05, -6.8, 2.0), (3.05, -6.2, 1.95)), at=((3.05, -2.4, 1.95), (3.05, -2.4, 1.9)), lens=28, fs=5.6, focus="milo", who=("milo", "girl")),
    dict(f=540, cam=((3.05, -7.0, 2.1), (3.05, -6.3, 2.1)), at=((3.05, -2.0, 2.2), (3.05, -2.0, 2.2)), lens=28, fs=6.3, focus="milo", who=("milo",)),
    dict(f=606, cam=((3.05, -7.0, 1.7), (3.05, -5.8, 2.1)), at=((3.05, -2.4, 1.6), (3.05, -2.4, 1.9)), lens=28, fs=5, focus="milo", who=("milo",), shake=((622, 654, .07),)),
    dict(f=654, cam=((3.05, -7.6, 1.8), (3.05, -7.0, 1.8)), at=((3.05, -2.0, 1.5), (3.05, -2.0, 1.5)), lens=27, fs=8, focus=(3, -2, 1), who=("t1@654-690",)),
    dict(f=714, cam=((3.0, -9.4, 3.2), (3.0, -7.4, 9.4)), at=((3.0, -1, 3.0), (3.0, -1, 9.2)), mid=((722, (3.0, -9.3, 3.2), (3.0, -1, 3.0)), (762, (3.0, -7.6, 9.4), (3.0, -1, 9.2))), lens=27, fs=9, focus="milo", who=("milo@764-774",)),
    dict(f=774, cam=((3.0, -5.6, 20.6), (3.0, -4.4, 20.6)), at=((3.0, -1, 20.5), (3.0, -1, 20.55)), lens=29, fs=5, focus="milo", who=("milo",)),
    dict(f=834, cam=((3.2, -7.4, 19.9), (3.2, -7.0, 19.9)), at=((3.2, 0, 22.4), (3.2, 0, 22.4)), lens=26, fs=16, focus="kid", who=("kid@850-894",), shake=((836, 890, .03),)),
    dict(f=894, cam=((3.5, -120, 90), (3.5, -215, 150)), at=((3.5, 40, 12), (3.5, 60, 14)), lens=27, fs=22, focus=(3.5, 60, 0), who=("kid@900-954",), fill=0),
    dict(f=954, cam=((3.0, -5.0, 21.3), (3.0, -4.5, 21.3)), at=((3.0, -1, 20.55), (3.0, -1, 20.55)), lens=29, fs=5, focus="milo", who=("milo",)),
    dict(f=1008, cam=((3.2, -7.4, 19.9), (3.2, -7.0, 19.9)), at=((3.2, 0, 22.4), (3.2, 0, 22.4)), lens=26, fs=16, focus="kid", who=("kid",)),
    dict(f=1056, cam=((3.05, -7.4, 1.6), (3.05, -7.0, 1.6)), at=((3.05, -1.9, 1.6), (3.05, -1.9, 1.6)), lens=27, fs=7, focus="milo", who=("milo@1068-1128", "t1@1100-1128"), shake=((1060, 1076, .08),)),
    dict(f=1128, cam=((3.05, -7.6, 1.6), (3.05, -7.0, 1.6)), at=((3.05, -1.9, 1.6), (3.05, -1.9, 1.6)), lens=27, fs=8, focus="milo", who=("milo", "t1", "jax", "grandma"), shake=((1138, 1176, .16),)),
    dict(f=1188, cam=((3.05, -5.4, 1.75), (3.05, -4.3, 1.75)), at=((3.05, -2.4, 1.65), (3.05, -2.4, 1.65)), lens=30, fs=4, focus="milo", who=("milo",)),
    dict(f=1236, cam=((3.05, -7.6, 1.5), (3.05, -7.0, 1.5)), at=((3.05, -1.9, 1.9), (3.05, -1.9, 1.9)), lens=26, fs=8, focus="milo", who=("milo@1236-1294", "jax@1236-1252")),
    dict(f=1302, cam=((80, -6.9, 2.2), (80, -6.3, 2.1)), at=((80, 0, 2.2), (80, 0, 2.1)), lens=27, fs=7, focus="milo", who=("milo", "grandma", "baker"), fill=2.2),
    dict(f=1368, cam=((80, -8.0, 2.3), (80, -7.3, 2.3)), at=((80, 0, 3.0), (80, 0, 3.4)), lens=25, fs=9, focus="milo", who=("milo", "kid@1388-1440", "grandma", "baker")),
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
    mp4_settings(sc, out / "in_this_town_floor_is_lava.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_floor_is_lava.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_floor_is_lava.blend"))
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
