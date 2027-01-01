"""In This Town: "Every time you blink, something disappears" (60 s, 1080x1920, 24 fps, Blender 4.2 LTS, Cycles, a city at noon).

One file, no assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_blink.py -- --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again.
OTHER USES
    ... -- --preview 40 1420             still frames only
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

The picture itself blinks (two eyelids) every time something disappears. That is the twist: it was the viewer all along.

VOICEOVER (fast, like telling a friend; no music, no captions)
    00.10-02.70  In this town, every time you blink, something disappears.
    03.10-06.10  It started small. My hot dog. My mailbox. My left eyebrow.
    06.35-08.60  Jax blinked on his skateboard. No more skateboard.
    08.85-11.40  Grandma blinked, and her whole house was gone. She was on the toilet.
    11.60-14.30  Then Dave sneezed. And you blink when you sneeze.
    14.60-16.60  We lost the whole bank.
    16.90-19.30  So everybody just stopped blinking.
    19.60-21.90  Day one, easy. Day three, not easy.
    22.10-24.60  Jax taped his eyes open. Grandma used clothespins.
    24.85-27.60  Some guy was selling eye drops in an alley. Twenty bucks a drop.
    27.90-30.30  But it worked. Nothing disappeared all day.
    30.60-32.90  Until the bakery did. And nobody blinked.
    33.10-35.40  Then the trees. Then the traffic light. Then Jax.
    35.60-37.90  I checked everybody's eyes. All open.
    38.10-40.10  So if it's not us...
    40.40-42.10  ...then who's blinking?
    42.50-43.90  It's you.
    44.30-46.40  You just did it again! That was my grandma!
    46.60-49.10  No no no, keep them open! That was the whole city!
    49.40-51.80  Okay. It's fine. It's just me and this pigeon now.
    52.90-54.60  ...Okay, it's just me.
    54.80-57.00  Please. Whatever you do, do not bl-
    58.40-59.20  ...Bro.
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
    p = argparse.ArgumentParser(prog="in_this_town_blink.py", description="Build and render the short.")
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
    for name, c in (("gold", "ffc62e"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
    # the bank and the bakery, while we still have them
    p += [((7.75, 4.75, 6.9), (3.0, .3, 2.9), "green", .04, None), ((7.75, 4.8, 6.9), (3.3, .3, 3.2), "metal", .04, None)]
    p += [((6.95 + i * .28, 4.56, 7.74 - j * .28), (.28, .14, .28), "gold", .02, None) for j, row in enumerate(("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#..")) for i, q in enumerate(row) if q == "#"]
    p += [((-1.0, 4.75, 4.15), (3.0, .3, 1.3), "cream", .03, None), ((-1.0, 4.52, 4.10), (1.5, .16, .56), "bread", .10, None), ((-1.0, 4.50, 4.36), (1.2, .14, .20), "bread", .06, None)]
    p += [((-1.45 + k * .45, 4.42, 4.2), (.10, .04, .36), "petal", .01, None) for k in range(3)]
    b += [((x + .5, y + .5, -.55), (1, 1, 1), "dirt", .01, "fit") for x0 in (-9, 7) for x in range(x0, x0 + 10) for y in range(5, 14)]          # the lots under them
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
    # in pieces, because this town is going to lose them one blink at a time
    def piece(c):
        x, y, z = c
        if z < .2:
            return "Ground", GROUND
        if y < 3.84:
            return "Street", TREES
        if y < 14.5 and 5.9 < x < 16.5:
            return "Bank", BANK
        if y < 14.5 and -9.1 < x < 1.3:
            return "Bakery", BAKERY
        return "City", CITY

    for kind, boxes, jitter in (("blocks", b, .07), ("props", p, .05)):
        groups = {}
        for q in boxes:
            groups.setdefault(piece(q[0]), []).append(q)
        for (name, gone), part in groups.items():
            show(build_boxes(f"{name}_{kind}", part, jitter=jitter), 0, gone)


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
    laps = [(f, math.radians(v), i) for f0, f1 in ((488, 500), (506, 518)) for f, v, i in ((f0, -42, "SINE"), (f1, 318, "CONSTANT"), (f1 + 1, -42, "CONSTANT"))]
    keys(ob, "rotation_euler", 2, laps)                                         # day one, day two, day three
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
      "browl": [("Brow.L", "scale", i, float) for i in range(3)],
      "mouthw": [("Mouth", "scale", 0, float)], "mouth": [("Mouth", "scale", 1, float)],
      "glasses": [("Glasses", "location", 1, lambda v: v * PX)]}
DEFAULT = {"legw": 1.0, "eyes": 1.0, "browl": 1.0, "mouthw": 1.0, "mouth": 0.35, "sq": 1.0, "head": 1.0}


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
AWAY = dict(x=0, y=25, z=-60)                               # under the ground, where nobody can see
# The picture blinks at these frames: (first black frame, last black frame). Things vanish while it is black.
BLINKS = [(26, 27), (96, 97), (113, 114), (136, 137), (174, 175), (232, 233), (304, 305), (758, 759), (808, 809), (824, 825), (842, 843),
          (1082, 1083), (1134, 1135), (1188, 1189), (1256, 1257), (1366, 1370)]
TAXI, DOG, MAIL, BROW, BOARD, HOUSE, BANK, BAKERY, TREES, LAMP, JAXGONE, GRANNY, CITY, GROUND, BIRD, ME = (a + 1 for a, _ in BLINKS)
FROZEN = []


def frozen(f):
    """No idle blinking in this one. Every blink costs something."""
    return True


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84), ("boss", BOSS, 1.04))}
    for i, (shirt, hair) in enumerate((("c2574f", "2b2320"), ("4f86c2", "a5672f"), ("6fae7a", "7c2f26"), ("d8c39a", "33241c"))):
        look = dict(MILO, top=shirt, trim=shirt, hair=hair, brow=hair, hood=0, pocket=0, beard=0, frames=None, quiff=i % 2,
                    legs=("4a4a5a", "6b5a48")[i % 2], shoe="2a2622")
        c[f"t{i}"] = Actor(f"Minecraft_Rig_Town{i}", look, (0, 25, -60), 0, .96 + .03 * (i % 3))
    milo, jax, baker, grandma, boss = (c[n] for n in "milo jax baker grandma boss".split())
    t0, t1, t2, t3 = (c[f"t{i}"] for i in range(4))
    everyone = list(c.values())
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0)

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

    def blink(a, f, back=1.0):
        a.to(f - 4, f - 1, "SINE", eyes=.08)
        a.to(f + 3, f + 5, "SINE", eyes=back)

    # 1 | 0-72 | "In this town, every time you blink, something disappears."
    cut(0, milo, t0)
    place(milo, 0, 2.2, -2.6, 0, mouth=.9, mouthw=1.4, brow=1.0, eyes=1.3, armL=60, outL=50, armR=20, outR=25)
    talk(milo, 1, 20, 1.2)
    blink(milo, 26, 1.7)
    milo.to(29, 33, turn=48, brow=1.6, mouth=1.8, mouthw=.9, armL=40, armR=40, outL=60, outR=60)
    milo.to(56, 60, turn=0, eyes=1.4, mouth=.5, mouthw=1.6)
    place(t0, 0, 9, 25, 0)
    t0.put(0, z=-60)
    place(t0, TAXI, 3.95, -.75, 0, z=-.10, legL=86, legR=86, armL=76, armR=76, outL=-14, outR=-14, brow=.1, eyes=1.0, mouth=.5, mouthw=1.5)   # still driving
    t0.to(TAXI, 44, "LINEAR", y=-2.0)
    wave(t0, TAXI + 1, 44, "side", -5, 5, 5)
    t0.to(44, 47, nod=22, eyes=1.7, brow=1.5, mouth=.4, mouthw=.8)               # oh
    t0.to(51, 55, "QUAD", z=-.56)
    t0.to(55, 57, "SINE", sq=.8, mouth=2.0)
    t0.to(57, 63, sq=1, nod=0, armL=130, armR=130)

    # 2 | 72-126 | "It started small. My hot dog. My mailbox."
    cut(72, milo)
    place(milo, 72, 2.75, -2.3, 0, armR=84, outR=2, mouth=.8, mouthw=1.5, brow=.6)
    milo.to(80, 88, "SINE", armR=118, outR=17, mouth=1.8, mouthw=1.1)
    blink(milo, 96, 1.4)
    milo.to(100, 103, mouth=.3, look=-.4, brow=1.2)
    milo.to(105, 109, armR=10, armL=60, outL=50, turn=34, mouth=.7)
    blink(milo, 113, 1.6)
    milo.to(117, 120, mouth=1.4, brow=1.5)

    # 3 | 126-150 | "My left eyebrow."
    cut(126, milo)
    place(milo, 126, 3.1, -2.3, 0, brow=.4, eyes=1.0, mouth=.4)
    blink(milo, 136, 1.2)
    milo.put(BROW, browl=0)
    milo.to(141, 144, look=.5, brow=1.6, mouth=.9, mouthw=.7)

    # 4 | 150-210 | "Jax blinked on his skateboard. No more skateboard."
    cut(150, jax, milo)
    place(milo, 150, 2.0, -1.1, 20, eyes=1.1, brow=.4)
    place(jax, 150, 5.2, -2.5, -64, z=.16, legL=22, legR=-22, armL=80, armR=80, outL=60, outR=60, mouth=1.2, mouthw=1.7, brow=.7)
    jax.to(150, 176, "LINEAR", x=4.3)
    wave(jax, 151, 171, "side", -5, 5, 6)
    blink(jax, 174, 1.7)
    jax.to(176, 180, "SINE", x=4.25, nod=20, mouth=.4, mouthw=.8, brow=1.4)      # hanging in the air for a second
    jax.to(182, 187, "QUAD", pitch=78, z=.18, x=4.15, armL=150, armR=150, mouth=2)
    jax.to(187, 206, "QUART", x=3.85)
    milo.to(184, 188, eyes=1.6, brow=1.5, mouth=1.1, mouthw=.8, nod=14)
    milo.to(186, 190, turn=20)

    # 5 | 210-276 | "Grandma blinked, and her whole house was gone. She was on the toilet."
    cut(210, milo)
    place(milo, 210, 2.05, -2.1, 28, eyes=1.1, brow=.4, armL=120, outL=20)
    wave(milo, 211, 227, "outL", 5, 40, 4)
    blink(milo, 232, 1.8)
    milo.to(236, 239, "SINE", armL=10, mouth=1.4, mouthw=.8, brow=1.6)
    milo.to(256, 260, turn=-70, armL=100, armR=100, outL=-24, outR=-24, eyes=.3)      # did not need to see that
    place(grandma, HOUSE, 3.85, -1.9, -52, z=-.12, legL=84, legR=84, armL=80, armR=80, outL=6, outR=6, eyes=1.0, brow=.2, nod=8, look=-.3)
    grandma.to(243, 248, armL=48, armR=48)
    grandma.to(246, 250, nod=0, turn=38, eyes=1.7, brow=1.5, mouth=.8, mouthw=.7, look=0)
    grandma.to(262, 265, eyes=.6, brow=-.4, angry=16, mouth=.3)

    # 6 | 276-348 | "Then Dave sneezed. And you blink when you sneeze."
    cut(276, t1, milo, baker)
    place(t1, 276, 3.0, -2.5, 0, eyes=.9, brow=1)
    t1.to(280, 298, "SINE", nod=-22, eyes=.5, mouth=1.4, armR=60, brow=1.5)
    t1.to(300, 304, "QUART", nod=6, eyes=.06, mouth=2.6, mouthw=1.4, brow=-.6, angry=14, armR=70, outR=30, armL=50, outL=30, lean=12)
    t1.to(312, 317, nod=0, lean=0, eyes=1.0, mouth=.3, angry=0, brow=.4, armL=0, armR=0)
    t1.to(324, 328, turn=40, eyes=1.7, brow=1.5, mouth=.9, mouthw=.7)
    for a, x, yaw, t in ((milo, 1.9, 34, 10), (baker, 4.15, -34, 70)):
        place(a, 276, x, -1.4, yaw, eyes=1.2)
        a.to(286, 294, "SINE", eyes=1.7, brow=1.5, armL=80, armR=80, outL=30, outR=30, mouth=1.6)                 # do not do it
        a.to(311, 316, armL=20, armR=20, yaw=30 if a is milo else 60, turn=t if a is milo else 60, nod=-14, mouth=1.2, mouthw=.8)

    # 7 | 348-402 | "We lost the whole bank."
    cut(348, boss, milo)
    place(boss, 348, 9.2, 8.6, -8, armL=74, armR=74, outL=-8, outR=-8, eyes=1.6, brow=1.4, mouth=.4, mouthw=.8)
    boss.to(362, 366, turn=-50)
    boss.to(374, 378, turn=40)
    boss.to(388, 392, turn=0, mouth=1.6, mouthw=1.0, armL=150, armR=150, outL=-10, outR=-10)
    place(milo, 348, 7.75, 8.1, 20, eyes=1.5, brow=1.3, mouth=.4)

    # 8 | 402-468 | "So everybody just stopped blinking."
    line = ((milo, 3.05, -2.7), (jax, 4.0, -2.0), (grandma, 2.05, -2.0), (t1, 2.5, -.7), (boss, 3.65, -.7))
    cut(402, *(a for a, *_ in line))
    for i, (a, x, y) in enumerate(line):
        place(a, 402, x, y, 0, eyes=1.0, brow=.3)
        a.to(414 + i * 2, 418 + i * 2, eyes=1.9, brow=1.7, mouth=.25, mouthw=1.8)
        a.shake(444, 466, "head", .012)

    # 9 | 468-528 | "Day one, easy. Day three, not easy."
    cut(468, milo)
    place(milo, 468, 3.1, -2.4, 0, eyes=1.7, brow=1.4, mouth=.6, mouthw=1.7, armL=10, armR=160, outR=-20)
    milo.to(486, 490, armR=5)
    milo.to(498, 502, mouth=.3, mouthw=1.4)
    milo.to(508, 512, mouth=.9, mouthw=1.9, brow=1.6, eyes=1.85, armL=100, armR=100, outL=-22, outR=-22)          # holding it together
    milo.shake(512, 527, "turn", 4)

    # 10 | 528-594 | "Jax taped his eyes open. Grandma used clothespins."
    cut(528, jax, grandma)
    place(jax, 528, 2.7, -2.3, 14, eyes=1.8, brow=1.6, mouth=.9, mouthw=1.8, armL=10, armR=150, outR=-10)
    place(grandma, 528, 3.95, -2.4, -14, eyes=1.7, brow=1.8, mouth=.3, mouthw=1.2)
    jax.to(552, 556, turn=30, mouth=.5, mouthw=1)
    grandma.to(560, 564, armL=60, armR=60, outL=50, outR=50, mouth=1.0, mouthw=1.6)
    grandma.to(578, 582, turn=-30, armL=5, armR=5, mouth=.3)

    # 11 | 594-666 | "Some guy was selling eye drops in an alley. Twenty bucks a drop."
    cut(594, t3, milo)
    place(t3, 594, 3.95, -2.2, -20, armL=30, armR=30, outL=-10, outR=-10, eyes=1.5, brow=.2, angry=8, mouth=.4)
    t3.to(606, 611, outL=66, outR=66, mouth=.8, mouthw=1.6)                      # opens the coat
    t3.to(622, 626, turn=-55)
    t3.to(632, 636, turn=0)
    talk(t3, 636, 652, .7)
    place(milo, 594, 2.2, -2.2, 26, eyes=1.7, brow=1.4, mouth=.5, armL=30, armR=30)
    milo.to(612, 616, armL=84, armR=84, outL=-10, outR=-10, mouth=1.4, mouthw=1.5)                                  # gimme
    wave(milo, 616, 640, "z", 0, .06, 3)
    milo.to(646, 650, mouth=1.1, mouthw=.7, armL=20, armR=20, outL=40, outR=40)

    # 12 | 666-732 | "But it worked. Nothing disappeared all day."
    cut(666, milo, t2, baker, grandma)
    place(milo, 666, 3.0, -2.4, 0, eyes=1.7, brow=1.3, mouth=.9, mouthw=1.7, armL=150, armR=150, outL=-20, outR=-20)
    milo.jump(672, 682, .3)
    milo.jump(688, 698, .3)
    talk(milo, 700, 724, 1)
    for a, x0, x1, y in ((t2, 0, 6, -.7), (baker, 6.2, .2, .2), (grandma, 5.6, 4.1, -1.7)):
        place(a, 666, x0, y, 90 if x1 > x0 else -90, eyes=1.8, brow=1.5)
        a.walk(667, 730, x1, y)

    # 13 | 732-792 | "Until the bakery did. And nobody blinked."
    cut(732, baker, milo)
    place(baker, 732, 1.35, -1.6, 20, eyes=1.7, brow=1.0, mouth=.9, mouthw=1.7, armL=70, armR=70, outL=-10, outR=-10)
    place(milo, 732, 2.95, -1.7, -20, eyes=1.7, brow=1.0, mouth=.8, mouthw=1.6, armR=60)
    milo.to(764, 768, eyes=1.9, brow=1.8, mouth=1.6, mouthw=.9, turn=-10, armR=92, outR=6)
    baker.to(770, 774, yaw=-110, eyes=1.9)
    baker.to(780, 784, yaw=20, mouth=2.0, mouthw=.9, armL=150, armR=150, brow=1.7)

    # 14 | 792-852 | "Then the trees. Then the traffic light. Then Jax."
    cut(792, milo, jax)
    place(milo, 792, 2.5, -2.4, 0, eyes=1.7, brow=1.2, mouth=.7)
    place(jax, 792, 4.0, -2.2, -10, eyes=1.7, brow=1.0, mouth=.9, mouthw=1.7, armL=140, outL=10)
    milo.to(812, 815, turn=60, mouth=1.1)
    milo.to(828, 831, turn=-60, mouth=1.3)
    wave(jax, 826, 842, "outL", 0, 40, 4)
    jax.put(JAXGONE, **AWAY)
    milo.to(847, 850, turn=50, mouth=2.0, eyes=1.9, brow=1.7)

    # 15 | 852-912 | "I checked everybody's eyes. All open."
    cut(852, milo, grandma, boss, t1)
    place(milo, 852, 2.35, -2.3, 54, eyes=1.7, brow=1.0, mouth=.5, armL=86, outL=-4, lean=8)
    for i, a in enumerate((grandma, boss, t1)):
        place(a, 852, 3.65 + (0, .75, -.45)[i], (-2.5, -1.4, -.9)[i], -10, eyes=1.9, brow=1.7, mouth=.25, mouthw=1.5)
        a.to(872 + i * 8, 876 + i * 8, look=-.5)
        a.to(892 + i * 4, 896 + i * 4, look=.4)
    milo.to(882, 886, lean=16, nod=6)
    milo.to(898, 902, lean=0, yaw=6, armL=8, outL=14, mouth=.9, mouthw=.8)

    # 16 | 912-966 | "So if it's not us..."
    cut(912, milo)
    place(milo, 912, 3.1, -2.4, 0, eyes=1.3, brow=.2, mouth=.4, armR=116, outR=-24, turn=-22, look=-.4)
    talk(milo, 914, 934, .7)
    milo.to(940, 943, look=.5, eyes=1.5)
    milo.to(952, 955, look=-.5, eyes=1.6)

    # 17 | 966-1014 | "...then who's blinking?"
    cut(966, milo)
    place(milo, 966, 3.1, -2.4, 0, eyes=1.5, brow=.6, mouth=.3, turn=-64, look=0, armR=60, outR=-10)
    milo.to(976, 1000, "SINE", turn=0, nod=-2, brow=1.2)                         # slowly finds the lens
    milo.to(1002, 1005, eyes=1.9, brow=1.8, mouth=.2, mouthw=.7)

    # 18 | 1014-1062 | "It's you."
    cut(1014, milo)
    place(milo, 1014, 3.1, -2.4, 0, eyes=1.6, brow=1.0, mouth=.2, nod=-2)
    talk(milo, 1020, 1032, 1.0, .2)
    milo.to(1034, 1050, "SINE", lean=14, nod=-14, eyes=1.9, brow=-.2, angry=14)

    # 19 | 1062-1116 | "You just did it again! That was my grandma!"
    cut(1062, milo, grandma)
    place(milo, 1062, 2.5, -2.2, 0, eyes=1.7, brow=.4, angry=10, mouth=1.4, armL=88, outL=-6)
    talk(milo, 1064, 1078, 1.5)
    place(grandma, 1062, 3.95, -2.3, 0, eyes=1.6, brow=1.0, mouth=.7, mouthw=1.7, armL=140, outL=0)
    wave(grandma, 1063, 1083, "outL", 0, 40, 4)
    grandma.put(GRANNY, **AWAY)
    milo.to(1087, 1090, turn=52, eyes=1.9, brow=1.8, angry=0, mouth=1.2, mouthw=.8, armL=40)
    milo.to(1096, 1099, turn=0, angry=18, brow=0, armL=92, outL=-6)
    talk(milo, 1099, 1113, 2.0, 1.2)

    # 20 | 1116-1176 | "No no no, keep them open! That was the whole city!"
    cut(1116, milo)
    place(milo, 1116, 3.05, -2.5, 0, eyes=1.8, brow=1.6, mouth=1.6, armL=88, armR=88, outL=22, outR=22)
    wave(milo, 1117, 1133, "outL", 10, 40, 4)
    wave(milo, 1117, 1133, "outR", 10, 40, 4)
    milo.to(1139, 1143, yaw=150, armL=20, armR=20)
    milo.to(1152, 1157, yaw=360, eyes=1.9, brow=1.8, armL=150, armR=150, outL=-26, outR=-26, mouth=2.2)
    milo.shake(1158, 1174, "turn", 14)

    # 21 | 1176-1272 | "Okay. It's fine. It's just me and this pigeon now."
    cut(1176, milo)
    place(milo, 1176, 3.0, -2.4, 0, eyes=1.7, brow=1.3, mouth=.4, armL=60, armR=60, outL=40, outR=40)
    milo.to(1194, 1198, "SINE", nod=24, armL=80, armR=80, outL=80, outR=80, legL=12, legR=-12, mouth=1.8)      # do not look down
    milo.to(1208, 1212, nod=0, armL=10, armR=10, outL=20, outR=20, legL=0, legR=0, mouth=.4, mouthw=1.7)
    talk(milo, 1212, 1236, .8)
    milo.to(1238, 1242, turn=40, nod=14, mouth=.6, mouthw=1.7)
    milo.to(1262, 1265, eyes=1.9, brow=1.8, mouth=.2, mouthw=.7)

    # 22 | 1272-1314 | "...Okay, it's just me."
    cut(1272, milo)
    place(milo, 1272, 3.05, -2.4, 0, eyes=1.6, brow=1.4, mouth=.2, turn=30, nod=8)
    milo.to(1276, 1282, turn=0, nod=0)
    talk(milo, 1284, 1302, .6)

    # 23 | 1314-1392 | "Please. Whatever you do, do not bl-"
    cut(1314, milo)
    place(milo, 1314, 3.1, -2.4, 0, eyes=1.7, brow=1.5, mouth=.4, armL=84, armR=84, outL=-26, outR=-26, nod=-4)
    talk(milo, 1318, 1364, 1.0, 1.4)
    milo.to(1340, 1356, "SINE", lean=8, nod=-10, brow=1.8)
    milo.put(ME, **AWAY)

    # 24 | 1392-1440 | "...Bro."
    cut(1392)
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
    """The traffic light on the corner. It only has a job until frame LAMP."""
    x, y, z = 1.35, 1.0, 3.25
    b = [((x, y + .1, 1.2), (.16, .16, 2.4), "metalb", .02, None), ((x, y + .1, .12), (.46, .46, .24), "metalb", .04, None), ((x, y, z), (.86, .46, 2.2), "metalb", .06, None),
         ((x, y + .2, z), (1.04, .10, 2.4), "yellow", .04, None)]
    for k, m in enumerate(("red", "yellow", "litgreen")):
        c = z + .68 - k * .68
        b += [((x, y - .25, c), (.56, .06, .56), "shadow", .02, None), ((x, y - .38, c + .30), (.62, .34, .06), "metalb", .01, None)] + [((x + s * .31, y - .34, c + .12), (.05, .26, .36), "metalb", .01, None) for s in (-1, 1)]
        if k == 2:
            b += [((x, y - .29, c), (.50, .06, .32), m, .02, None), ((x, y - .29, c), (.32, .06, .50), m, .02, None), ((x, y - .29, c), (.42, .062, .42), m, .02, None)]
    show(build_boxes("Trafficlight", b), 0, LAMP)


def specs(name="Glasses"):
    """His glasses, about twice as easy to see. Origin at the bridge, front = -Y."""
    b = []
    for x in (.115, -.115):
        b += [((x + dx, 0, dz), (w, .025, h), "shadow", .004, None) for dx, dz, w, h in ((0, .08, .19, .028), (0, -.08, .19, .028), (.085, 0, .028, .17), (-.085, 0, .028, .17))]
        b += [((x * 1.75, .13, .03), (.02, .26, .03), "shadow", .004, None)]
    return build_boxes(name, b)


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    build_light()
    P = pigeon
    ends = [s["f"] for s in SHOTS[1:]] + [END]
    # traffic far down the road: a new trip on every cut
    for i, (col, x, y0, v) in enumerate((("roof_blue", 5.0, 11, .05), ("yellow", 3.05, 22, -.05), ("white", 5.0, 25, .05), ("yellow", 3.05, 33, -.05))):
        o = taxi(col)
        o.rotation_euler[2] = 0 if v < 0 else math.pi
        o.location[0] = x
        keys(o, "location", 1, [p for s, e in zip(SHOTS, ends) for p in ((s["f"], y0, L), (e - 1, y0 + v * (e - 1 - s["f"]), C))])
        show(o, 0, CITY)
    # 1: a taxi, until you blink
    o = taxi()
    o.location = (3.95, 6, 0)
    keys(o, "location", 1, [(0, 4.4, L), (TAXI, -.75, C)])
    show(o, 0, TAXI)
    wheel = build_boxes("Wheel", [((math.cos(k * .785) * .17, 0, math.sin(k * .785) * .17), (.10, .05, .10), "shadow", .01, None) for k in range(8)] + [((0, 0, 0), (.30, .04, .05), "metal", .01, None)])
    hold(wheel, cast["t0"], "Torso", (0, .36, .56), (math.radians(-70), 0, 0), TAXI, 72)
    dust(55, (3.95, -2.1, .1), 14, 1.4, .13, "concrete")
    # 2: small things
    hold(hotdog(), cast["milo"], "Arm.R", (.02, -.68, .10), (math.radians(-60), 0, math.radians(90)), 72, DOG)
    mail = build_boxes("Mailbox", [((0, 0, .5), (.12, .12, 1.0), "spruce", .02, None), ((0, 0, 1.18), (.46, .62, .40), "roof_blue", .05, None), ((0, -.32, 1.18), (.34, .03, .26), "white", .01, None), ((0, -.34, 1.22), (.2, .02, .05), "shadow", .004, None),
                                   ((.26, -.05, 1.36), (.04, .06, .3), "red", .008, None), ((.26, -.14, 1.46), (.04, .16, .10), "red", .008, None)])
    mail.location = (3.95, -2.2, 0)
    show(mail, 72, MAIL)
    # 4: the skateboard
    board = build_boxes("Skateboard", [((0, 0, 0), (.86, .26, .05), "red", .02, None)] + [((s * .28, t * .10, -.06), (.09, .06, .09), "white", .02, None) for s in (-1, 1) for t in (-1, 1)])
    keyvec(board, "location", [(150, (5.2, -2.55, .12), L), (176, (4.3, -2.55, .12), C)])
    show(board, 150, BOARD)
    dust(187, (3.7, -2.7, .1), 14, 1.4, .13, "concrete")
    # 5: grandma's house, and what was in it
    hx, hy = 3.85, -1.9
    b = [((hx, hy, 1.15), (2.1, 1.9, 2.3), "teal", .03, None), ((hx, hy - .97, .85), (.74, .06, 1.6), "spruce", .02, None), ((hx + .22, hy - 1.02, .85), (.08, .06, .08), "gold", .01, None),
         ((hx - .72, hy - .97, 1.3), (.44, .06, .5), "window", .01, "fit"), ((hx + .72, hy - .97, 1.3), (.44, .06, .5), "window", .01, "fit"), ((hx, hy - 1.05, 1.9), (.5, .06, .2), "white", .01, None)]
    b += [((hx, hy, 2.42 + k * .26), (2.5 - k * .5, 2.3 - k * .3, .28), "roof_red", .03, None) for k in range(4)] + [((hx + .6, hy + .3, 3.2), (.34, .34, .9), "brickred", .02, None)]
    show(build_boxes("House", b), 210, HOUSE)
    b = [((hx, hy + .04, .24), (.36, .50, .48), "white", .05, None), ((hx, hy - .04, .50), (.50, .62, .07), "wool2", .03, None), ((hx, hy + .42, .80), (.62, .26, .62), "white", .05, None), ((hx, hy + .42, 1.13), (.68, .32, .07), "wool2", .02, None),
         ((hx + .2, hy + .28, .95), (.12, .06, .05), "gold", .008, None), ((hx, hy, .015), (1.3, 1.3, .03), "lilac", .01, None)]
    b += [((hx + .72, hy + .1, .4), (.07, .07, .8), "metal", .01, None), ((hx + .72, hy - .02, .78), (.22, .2, .2), "white", .03, None)]
    loo = build_boxes("Toilet", [((x - hx, y - hy, z), *q) for (x, y, z), *q in b])
    loo.location, loo.rotation_euler = (hx, hy, 0), (0, 0, math.radians(-52))
    show(loo, HOUSE, 276)
    paper = build_boxes("Paper", [((s * .22, 0, 0), (.43, .02, .56), "wool2", .004, None) for s in (-1, 1)] + [((s * .22, -.014, .19 - k * .10), (.33, .008, .05 if k == 0 else .022), "metalb", .001, None) for s in (-1, 1) for k in range(5)])
    hold(paper, cast["grandma"], "Torso", (0, .84, .50), (math.radians(-90), 0, 0), HOUSE, 276)
    keys(paper, "location", 1, [(0, .84, C), (243, .84, "SINE"), (248, .36, C)])
    P(238, 276, 5.3, -3.0, to=(4.75, -3.2))
    # 6: a sneeze
    r = random.Random(5)
    for k in range(24):
        s, d = r.uniform(.04, .085), r.uniform(.15, 1.0)
        o = build_boxes("Drop", [((0, 0, 0), (s, s, s), "tear", s * .15, None)])
        p = (3.0 + r.uniform(-.9, .9) * d, -2.75 - d, 1.36 - d * .5 + r.uniform(-.55, .45) * d)
        keyvec(o, "location", [(276, (3.0, -2.75, 1.45), C), (302, (3.0, -2.75, 1.45), "QUART"), (310, p, "QUAD"), (320, (p[0], p[1], .03), C)])
        show(o, 303, 324)
    # 7: what is left of the bank
    b = [((9.2, 7.85, .42), (1.5, .7, .84), "oak", .03, None), ((9.2, 7.85, .87), (1.7, .85, .08), "spruce", .02, None), ((8.65, 7.8, .98), (.30, .22, .14), "gold", .01, None), ((8.65, 7.8, 1.10), (.2, .16, .1), "gold", .01, None),
         ((9.75, 7.75, .98), (.22, .16, .14), "red", .02, None)]
    b += [((8.4, 10.9, 1.0), (1.7, 1.3, 1.9), "metal", .08, None), ((8.4, 10.22, 1.0), (1.4, .1, 1.6), "metalb", .04, None), ((8.4, 10.12, 1.1), (.5, .1, .12), "gold", .02, None), ((8.4, 10.12, 1.1), (.12, .1, .5), "gold", .02, None)]
    show(build_boxes("Desk", b), BANK, 402)
    for k in range(34):                                                          # the money noticed too
        o = build_boxes("Drop", [((0, 0, 0), (.26, .13, .012), "green", .003, None), ((0, 0, 0), (.10, .08, .016), "petal", .002, None)])
        x, y, z = r.uniform(6.6, 10.8), r.uniform(7.0, 11.0), r.uniform(.5, 5.5)
        keyvec(o, "location", [(348, (x, y, z), L), (402, (x + r.uniform(-.5, .5), y, max(.2, z - 1.9)), C)])
        for a in range(3):
            keys(o, "rotation_euler", a, [(348, r.uniform(0, 6), L), (402, r.uniform(-6, 10), C)])
        show(o, 348, 402)
    P(348, 402, 9.62, 7.95, .91, -20, 1.1, "boss")
    # 9 on: his eyes have had enough
    for side, s in (("L", 1), ("R", -1)):
        v = [((s * x, 0, z), (w, .008, h), "red", .001, None) for x, z, w, h in
             ((.036, .040, .036, .007), (.030, -.036, .044, .007), (.046, .010, .018, .007), (.044, -.012, .022, .007), (.022, .030, .007, .020), (.020, -.026, .007, .018), (-.045, .034, .018, .007), (-.044, -.030, .016, .007))]
        hold(build_boxes("Veins", v), cast["milo"], "Eye." + side, (0, 0, .013), (math.radians(-90), 0, 0), 500, 1366)
    # 10: engineering
    b = [((s * .1125 + dx, 0, z), (.07, .012, .17), "paint", .003, None) for s in (-1, 1) for z, dx in ((.36, 0), (.09, 0))] + [((s * .1125, -.003, .335), (.20, .012, .05), "paint", .003, None) for s in (-1, 1)]
    hold(build_boxes("Tape", b), cast["jax"], "Head", (0, 0, .262), (math.radians(-90), 0, 0), 528, JAXGONE)
    b = [((s * .1125 + dx, 0, .425), (.026, .09, .15), "bread", .006, None) for s in (-1, 1) for dx in (-.026, .026)] + [((s * .1125, 0, .40), (.09, .05, .025), "metal", .004, None) for s in (-1, 1)]
    hold(build_boxes("Pins", b), cast["grandma"], "Head", (0, 0, .30), (math.radians(-90), 0, 0), 528, GRANNY)
    # 11: a business
    hat = build_boxes("Hat", [((0, 0, 0), (.74, .74, .05), "shadow", .02, None), ((0, 0, .13), (.48, .48, .24), "shadow", .04, None), ((0, 0, .05), (.50, .50, .07), "red", .01, None)])
    hold(hat, cast["t3"], "Head", (0, .47, 0), (math.radians(-90), 0, 0), 594, 666)
    for s, bone in ((1, "Arm.L"), (-1, "Arm.R")):
        b = [((-s * .17, .02, -.30), (.40, .04, .80), "log", .02, None)]
        for i in range(2):
            for j in range(3):
                x, z = -s * (.09 + i * .16), -.09 - j * .22
                b += [((x, -.03, z), (.08, .07, .11), "white", .01, None), ((x, -.03, z + .075), (.04, .04, .05), "tear", .008, None), ((x, -.068, z), (.05, .01, .04), "roof_blue", .002, None)]
        hold(build_boxes("Coat", b), cast["t3"], bone, (0, 0, .13), (math.radians(-90), 0, 0), 594, 666)
    P(594, 666, 5.0, -3.2, 0, -30)
    # 12-14: city life
    P(666, 732, 1.6, -3.1, to=(2.3, -3.4)), P(732, 792, 4.1, -2.9, to=(3.4, -3.2)), P(792, 852, 1.5, -3.0, to=(2.0, -3.3)), P(402, 468, 4.9, -3.2, to=(4.2, -3.4))
    # 15: an investigation
    b = [((math.cos(k * .524) * .20, 0, .50 + math.sin(k * .524) * .20), (.10, .05, .10), "gold", .01, None) for k in range(12)] + [((0, 0, .13), (.07, .07, .36), "spruce", .015, None)]
    hold(build_boxes("Magnifier", b), cast["milo"], "Arm.L", (0, -.70, .10), (0, 0, 0), 852, 912)
    # 21-24: all that is left
    b = [((x + .5, y + .5, -.5), (1, 1, 1), "asphalt", .012, "fit") for x in range(1, 5) for y in range(-4, -1)]
    b += [((x + .5, y + .5, -1.5), (1, 1, 1), "dirt", .02, "fit") for x in range(1, 5) for y in range(-4, -1) if (x, y) != (4, -4)]
    b += [((x + .5, y + .5, -2.5), (1, 1, 1), "cobble", .02, "fit") for x, y in ((2, -4), (2, -3), (3, -3), (1, -3), (3, -2))] + [((2.5, -2.5, -3.5), (1, 1, 1), "cobble", .02, "fit")]
    b += [((-2.9 + k * 1.05, -2.45, .012), (.56, 2.9, .03), "paint", .004, None) for k in range(4, 8)]
    show(build_boxes("Last_piece", b), GROUND, END + 5)
    for k in range(22):                                                          # crumbs of the city
        s = r.uniform(.12, .4)
        o = build_boxes("Crumb", [((0, 0, 0), (s, s, s), ("asphalt", "dirt", "brickred", "creamstone")[k % 4], .02, None)])
        a, d = r.uniform(0, 6.28), r.uniform(4.0, 8.0)
        p = (3.0 + math.cos(a) * d, max(-4.5, -2.5 + math.sin(a) * d), r.uniform(-3.5, 1.5))
        keyvec(o, "location", [(GROUND, p, L), (END, (p[0], p[1], p[2] - r.uniform(.4, 1.4)), L)])
        for a in range(3):
            keys(o, "rotation_euler", a, [(GROUND, r.uniform(0, 6), L), (END, r.uniform(-4, 9), L)])
        show(o, GROUND, END + 5)
    P(1176, BIRD, 4.35, -2.9, 0, -20, 1.4)
    sp = specs()
    keyvec(sp, "location", [(1366, (3.1, -2.66, 1.57), C), (1374, (3.1, -2.66, 1.57), "QUAD"), (1383, (3.1, -2.70, .12), "QUART"), (1387, (3.12, -2.74, .34), "QUAD"), (1391, (3.13, -2.78, .12), C)])
    keys(sp, "rotation_euler", 1, [(1366, 0, C), (1374, 0, "SINE"), (1383, .25, "SINE"), (1391, -.10, "BACK"), (1397, 0, C)])
    sp.scale = (1.3,) * 3
    show(sp, ME, END + 5)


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
    dict(f=0, cam=((3.0, -7.2, 1.45), (3.05, -6.5, 1.45)), at=((3.0, -1.6, 1.75), (3.05, -1.6, 1.6)), lens=27, fs=5, focus="milo", who=("milo", "t0@28")),
    dict(f=72, cam=((3.15, -6.8, 1.5), (3.15, -6.3, 1.5)), at=((3.15, -1.9, 1.5), (3.15, -1.9, 1.5)), lens=28, fs=5, focus="milo", who=("milo",)),
    dict(f=126, cam=((3.1, -4.9, 1.65), (3.1, -4.3, 1.65)), at=((3.1, -2.3, 1.6), (3.1, -2.3, 1.6)), lens=32, fs=4, focus="milo", who=("milo",)),
    dict(f=150, cam=((3.05, -7.2, 1.4), (3.05, -6.8, 1.3)), at=((3.05, -1.9, 1.5), (3.05, -1.9, 1.3)), lens=28, fs=5, focus="jax", who=("milo",)),
    dict(f=210, cam=((3.0, -8.0, 1.5), (3.0, -6.9, 1.4)), at=((3.0, -1.9, 1.7), (3.05, -1.9, 1.35)), lens=28, fs=5.6, focus="milo", who=("milo", "grandma@250")),
    dict(f=276, cam=((3.0, -7.6, 1.5), (3.0, -7.1, 1.5)), at=((3.05, -1.6, 2.0), (3.05, -1.6, 2.0)), lens=27, fs=6.3, focus="t1", who=("t1", "milo", "baker")),
    dict(f=348, cam=((8.55, 3.9, 1.6), (8.55, 4.4, 1.6)), at=((8.55, 8.5, 1.65), (8.55, 8.5, 1.6)), lens=28, fs=5, focus="boss", who=("boss", "milo")),
    dict(f=402, cam=((3.05, -7.4, 1.5), (3.05, -6.9, 1.5)), at=((3.05, -1.9, 1.55), (3.05, -1.9, 1.5)), lens=28, fs=6.3, focus="milo", who=("milo", "jax", "grandma")),
    dict(f=468, cam=((3.1, -5.4, 1.65), (3.1, -4.5, 1.65)), at=((3.1, -2.4, 1.6), (3.1, -2.4, 1.6)), lens=30, fs=4, focus="milo", who=("milo",)),
    dict(f=528, cam=((3.3, -6.6, 1.55), (3.3, -6.3, 1.55)), at=((3.3, -2.4, 1.5), (3.3, -2.4, 1.5)), lens=30, fs=5, focus="jax", who=("jax", "grandma")),
    dict(f=594, cam=((3.1, -6.9, 1.5), (3.1, -6.3, 1.5)), at=((3.1, -1.9, 1.5), (3.1, -1.9, 1.45)), lens=28, fs=5, focus="t3", who=("t3", "milo")),
    dict(f=666, cam=((3.0, -7.2, 1.5), (3.0, -6.7, 1.5)), at=((3.0, -1.6, 1.8), (3.0, -1.6, 1.8)), lens=27, fs=5, focus="milo", who=("milo",)),
    dict(f=732, cam=((2.6, -6.8, 1.6), (2.6, -6.3, 1.6)), at=((1.95, -1.2, 1.9), (1.95, -1.2, 1.9)), lens=26, fs=6.3, focus="baker", who=("baker", "milo")),
    dict(f=792, cam=((3.1, -7.3, 1.5), (3.1, -6.9, 1.5)), at=((3.1, -1.6, 1.85), (3.1, -1.6, 1.8)), lens=26, fs=6.3, focus="milo", who=("milo",)),
    dict(f=852, cam=((3.1, -6.8, 1.5), (3.1, -6.4, 1.5)), at=((3.05, -1.9, 1.5), (3.05, -1.9, 1.5)), lens=28, fs=5.6, focus="milo", who=("milo", "grandma")),
    dict(f=912, cam=((3.1, -5.9, 1.65), (3.1, -5.2, 1.65)), at=((3.1, -2.4, 1.6), (3.1, -2.4, 1.6)), lens=30, fs=4, focus="milo", who=("milo",)),
    dict(f=966, cam=((3.1, -5.0, 1.65), (3.1, -4.6, 1.65)), at=((3.1, -2.4, 1.6), (3.1, -2.4, 1.6)), lens=30, fs=4, focus="milo", who=("milo",)),
    dict(f=1014, cam=((3.1, -4.5, 1.65), (3.1, -4.35, 1.62)), at=((3.1, -2.4, 1.58), (3.1, -2.4, 1.56)), lens=32, fs=4, focus="milo", who=("milo",)),
    dict(f=1062, cam=((3.1, -6.3, 1.5), (3.1, -5.95, 1.5)), at=((3.1, -1.9, 1.5), (3.1, -1.9, 1.5)), lens=28, fs=5, focus="milo", who=("milo",)),
    dict(f=1116, cam=((3.05, -6.4, 1.5), (3.05, -6.9, 1.5)), at=((3.05, -1.9, 1.55), (3.05, -1.9, 1.6)), lens=28, fs=5, focus="milo", who=("milo",), shake=((1136, 1160, .16),)),
    dict(f=1176, cam=((3.1, -9.6, 2.5), (3.1, -11.2, 2.7)), at=((3.1, -2.4, .7), (3.1, -2.4, .35)), lens=30, fs=8, focus="milo", who=("milo",)),
    dict(f=1272, cam=((3.05, -6.2, 1.6), (3.05, -5.8, 1.6)), at=((3.05, -2.4, 1.5), (3.05, -2.4, 1.5)), lens=30, fs=5, focus="milo", who=("milo",)),
    dict(f=1314, cam=((3.1, -5.6, 1.65), (3.1, -4.9, 1.6)), at=((3.1, -2.4, 1.55), (3.1, -2.4, 1.3)), lens=30, fs=5, focus="milo", who=()),
    dict(f=1392, cam=((3.12, -5.0, 1.0), (3.12, -4.6, .9)), at=((3.12, -2.6, .35), (3.12, -2.6, .32)), lens=34, fs=5.6, focus=(3.12, -2.75, .15), who=()),
]


def build_eyelids():
    """The viewer's eyes. Two dark lids slide over the lens; whatever is about to vanish does it behind them."""
    sc = bpy.context.scene
    mat = bpy.data.materials.new("Eyelid")                  # truly black, whatever the light does
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em, mo = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs[1].default_value = 0
    nt.links.new(em.outputs[0], mo.inputs[0])
    marks = sorted(sc.timeline_markers, key=lambda m: -m.frame)
    for a, b in BLINKS:
        cam = next(m.camera for m in marks if m.frame <= a)
        k = 28 / cam.data.lens                              # the lids sit 0.3 m from the lens
        mid = -.029 * k
        for s in (1, -1):
            lid = build_boxes("Eyelid", [((0, 0, 0), (.6, .5, .004), "shadow", .001, None)])
            lid.data.materials.clear()
            lid.data.materials.append(mat)
            lid.parent = cam
            lid.location = (0, 0, -.3)
            shut, wide = mid + s * .249, mid + s * (.25 + .22 * k)
            keys(lid, "location", 1, [(0, wide, "CONSTANT"), (a - 3, wide, "QUAD"), (a, shut, "CONSTANT"), (b, shut, "SINE"), (b + 4, wide, "CONSTANT")])
            show(lid, a - 3, b + 4)
            lid.visible_shadow = lid.visible_diffuse = lid.visible_glossy = False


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
                if hit and not ob.hide_render and (loc - mid).length > .5 and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Drop", "Eyelid")):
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
    mp4_settings(sc, out / "in_this_town_blink.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / "in_this_town_blink.mp4"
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
    build_eyelids()
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_blink.blend"))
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
