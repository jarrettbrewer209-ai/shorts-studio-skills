"""In This Town: "The food orders you" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, eleven places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with seven more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_food_orders_you.py -- --version tiktok --out renders
    blender -b -P in_this_town_food_orders_you.py -- --version shorts --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again. Both versions share the frames: the second one is almost free.
OTHER USES
    ... -- --preview 40 500              still frames only (numbers of the timeline in Blender, see TIKTOK below)
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation (scenes in timeline
  order: the Shorts version first, then the extra TikTok scenes).

VOICEOVER, TIKTOK (lines with * are only in this version; no music, no captions)
    00.00-02.60  In this town, you don't order food. The food orders YOU.
    02.80-04.80  A burger ordered me. With extra pickles.
    05.05-07.60  Dave went out for sushi. Now he just goes around and around.
    07.80-10.30  Jax went to the drive-thru. He came out in a bag.
    10.55-12.60  Grandma got sent back. Too salty.
    12.80-17.00  * The farmers market is worse. They squeeze you to see if you're ripe.
    17.30-20.00  * Then my doorbell rang. It was a pizza.
    20.30-23.00  * I said, "I didn't order a pizza." He said, "I know."
    23.30-25.80  So I hid at the movies. The popcorn was already there.
    26.05-30.20  * Then the ice cream truck came. I was the flavor of the day.
    30.55-32.60  Then I got smart. I put on an apron.
    32.80-34.80  Best job I ever had. They tip in fries.
    35.05-37.80  * I even got employee of the month. I'm the only employee.
    38.05-40.30  Until HE walked in.
    40.55-42.10  The broccoli I hid under the table when I was six.
    42.30-43.60  He remembered.
    43.80-47.50  * I said, "Sorry, the kitchen is closed." He said, "Then why the apron?"
    47.80-51.70  * So I ran. But he's a vegetable. He does cardio.
    52.05-54.50  * He carried me back. Like leftovers.
    54.80-56.40  He looked at the menu. He looked at me.
    56.60-58.80  And he said... "I'll have HIM."

VOICEOVER, SHORTS
    00.00-02.60  In this town, you don't order food. The food orders YOU.
    02.80-04.80  A burger ordered me. With extra pickles.
    05.05-07.60  Dave went out for sushi. Now he just goes around and around.
    07.80-10.30  Jax went to the drive-thru. He came out in a bag.
    10.55-12.60  Grandma got sent back. Too salty.
    12.80-15.30  So I hid at the movies. The popcorn was already there.
    15.55-17.60  Then I got smart. I put on an apron.
    17.80-19.80  Best job I ever had. They tip in fries.
    20.05-22.30  Until HE walked in.
    22.55-24.10  The broccoli I hid under the table when I was six.
    24.30-25.60  He remembered.
    25.80-27.40  He looked at the menu. He looked at me.
    27.60-29.80  And he said... "I'll have HIM."
  The lid comes down, and lifts again in the first frame.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 306), (744, 996), (306, 372), (996, 1104), (372, 480), (1104, 1176), (480, 618), (1176, 1440), (618, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_food_orders_you.py", description="Build and render the short.")
    p.add_argument("--out", default="renders", help="output folder (default: ./renders)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples per pixel (default 96)")
    p.add_argument("--scale", type=int, default=100, help="resolution in percent of 1080x1920 (default 100)")
    p.add_argument("--preview", type=int, nargs="+", metavar="FRAME", help="render only these stills")
    p.add_argument("--version", choices=("tiktok", "shorts"), default="tiktok", help="60 s for TikTok or 31 s for YouTube Shorts (default tiktok)")
    p.add_argument("--start", type=int, help="render only from this frame on, without making the MP4")
    p.add_argument("--end", type=int, help="render only up to this frame, without making the MP4")
    p.add_argument("--vo", help="voiceover audio file to put in the MP4")
    p.add_argument("--cpu", action="store_true", help="do not use the GPU")
    p.add_argument("--check", action="store_true", help="only check framing, render nothing")
    p.add_argument("--share", action="store_true", help="several Blender processes render into the same folder at once")
    p.add_argument("--save-blend", action="store_true", help="also save the scene as a .blend file")
    args = p.parse_args(argv)
    args.part = args.start is not None or args.end is not None
    args.start = args.start or 0
    args.end = (SHORT if args.version == "shorts" else END) - 1 if args.end is None else args.end
    return args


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
    for name, c in (("bun", "d99a4e"), ("lid", "c98a45"), ("patty", "6a3d26"), ("fry", "f4c64a"), ("salmon", "f58a5c"), ("pickle", "6f9a34"), ("cheese", "f4c451"), ("crust", "b8763a"), ("banana", "f7d944"), ("cone", "c8904f"), ("scoop", "f39ab8"), ("tomato", "d9402f"), ("face", "d9a07a"), ("stalk", "a9cf72"), ("crown", "2f7d3a"), ("crown2", "3f9648"), ("orangeskin", "e07a2a"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "water": (.05, .12, 0), "star": (3.0, .5, 0),  "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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


# ------------------------------------------------------------------------------------------ the city, place by place
# every place is its own little stage, far away from the others: the number is where its middle is on the x axis
REST, SUSHI, CINEMA, DINING, DRIVE, CAFE = 200, 280, 360, 440, 800, 1000
STAFF, MARKET, PORCH, TRUCK, STREET = 520, 1200, 1400, 1600, 1800                   # only in the TikTok version


def room(p, X, wall, floor, up="brickred", w=13.0, h=3.4):
    """A dollhouse room: back wall at y = 0, floor, and the house above it."""
    p += [((X, .15, h / 2), (w, .3, h), wall, .01, None), ((X, -5, -.1), (w, 10.6, .2), floor, .01, None), ((X, -.05, h + .15), (w, .7, .3), "spruce", .03, None), ((X, .15, h + 3.8), (w, .3, 7), up, .01, None), ((X, -.03, .1), (w, .08, .2), "white", .01, None)]
    p += [((X - 5 + k * 2.5, -.02, h + 2.0 + j * 2.6), (1.3, .1, 1.6), "glass", .02, "fit") for k in range(5) for j in range(2)]


def table(p, x, y, w, d, cloth, h=.78):
    p += [((x, y, h - .05), (w, d, .10), cloth, .03, None), ((x, y, h - .22), (w + .03, d + .03, .30), cloth, .03, None), ((x, y, .3), (.22, .22, .6), "spruce", .02, None), ((x, y, .05), (.9, .9, .10), "spruce", .03, None)]


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 31, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (DRIVE + 3, 26, 0)
    o2 = bpy.data.objects.new("Skyline2", ob.data)
    bpy.context.scene.collection.objects.link(o2)
    o2.location = (CAFE - 5, 22, 0)


def build_sets():
    p = []
    r = random.Random(3)
    # --- the restaurant
    X = REST
    room(p, X, "rose", "checker", up="creamstone")
    p += [((X + x, -.04, 2.3), (1.2, .08, 1.0), "gold", .02, None) for x in (-2.4, 2.4)] + [((X + x, -.09, 2.3), (1.02, .04, .82), "white", .01, None) for x in (-2.4, 2.4)]
    p += [((X - 2.4, -.12, 2.3), (.34, .03, .5), "orangeskin", .02, None), ((X - 2.4, -.12, 2.62), (.24, .03, .2), "beard", .01, None), ((X + 2.4, -.12, 2.3), (.34, .03, .5), "lilac", .02, None), ((X + 2.4, -.12, 2.62), (.24, .03, .2), "blond", .01, None)]      # the menu, framed
    p += [((X + x, -.16, 2.9), (.3, .3, .4), "lantern", .03, None) for x in (-1.2, 1.2)] + [((X, -.05, 1.0), (13, .1, .1), "gold", .02, None)]
    p += [((X + x, -.6, .35), (.6, .6, .7), "spruce", .03, None) for x in (-3.2, 3.2)] + [((X + x, -.6, 1.05), (.6, .6, .8), "leaves", .06, None) for x in (-3.2, 3.2)]
    table(p, X - .35, -3.1, 2.7, 1.5, "white")
    # --- the sushi bar
    X = SUSHI
    room(p, X, "cream", "oak", up="bluestone")
    p += [((X, -.05, 2.2), (6.4, .08, 1.7), "roof_blue", .02, None), ((X, -.10, 2.2), (1.2, .04, 1.2), "red", .02, None)] + [((X + x, -.10, 1.75 + .1 * k), (1.0 - .2 * k, .04, .10), "white", .01, None) for x in (-2.1, 2.1) for k in range(3)]
    p += [((X + x, -.5, 3.5), (.55, .55, .7), "red", .08, None) for x in (-2.0, 0, 2.0)] + [((X + x, -.5, 3.5), (.58, .58, .14), "lantern", .03, None) for x in (-2.0, 0, 2.0)]
    p += [((X, -2.7, .42), (11, 1.35, .84), "spruce", .03, None), ((X, -2.7, .88), (11, 1.4, .08), "metalb", .02, None)] + [((X, -2.7 + s * .62, .96), (11, .08, .10), "gold", .01, None) for s in (-1, 1)]
    # --- the cinema
    X = CINEMA
    room(p, X, "navy", "rose", up="brickred")
    p += [((X + x, -.04, 1.7), (.8, .1, 3.3), "red", .04, None) for x in (-3.4, -2.6, 2.6, 3.4)] + [((X + x, -.12, 2.7), (.3, .2, .4), "lantern", .03, None) for x in (-1.6, 1.6)] + [((X, -.05, 2.5), (.9, .06, .5), "black", .02, None), ((X, -.10, 2.5), (.5, .06, .3), "lantern", .02, None)]
    for row in range(3):
        for k in range(-3, 4):
            x, y, z = X + k * 1.25 + (.6 if row == 1 else 0), -3.0 + row * 1.0, row * .38
            p += [((x, y, z + .26), (1.05, .8, .30), "red", .06, None), ((x, y + .38, z + .72), (1.05, .20, 1.0), "red", .08, None)] + [((x + s * .56, y, z + .42), (.14, .8, .5), "spruce", .03, None) for s in (-1, 1)]
        if row:
            p.append(((X, -3.0 + row, row * .19), (13, 1.0, row * .38), "navy", .01, None))
    # --- a dining room, long ago
    X = DINING
    room(p, X, "wallp", "oak", up="bluestone")
    p += [((X - 1.9, -.04, 2.2), (1.2, .1, 1.2), "glass", .02, "fit"), ((X + 1.7, -.04, 2.3), (.9, .08, .9), "gold", .02, None), ((X + 1.7, -.09, 2.3), (.74, .04, .74), "kidtop", .01, None)]
    p += [((X, -2.6, .012), (5, 3.4, .03), "roof_blue", .01, None), ((X + .3, -2.3, 1.02), (2.6, 1.1, .10), "oak", .03, None)] + [((X + .3 + s * 1.15, -2.3 + t * .4, .5), (.14, .14, 1.0), "spruce", .02, None) for s in (-1, 1) for t in (-1, 1)]
    p += [((X + .1, -2.45, 1.10), (.7, .6, .05), "white", .02, None), ((X + .75, -2.45, 1.09), (.06, .4, .03), "metal", .01, None), ((X + 1.1, -2.2, 1.22), (.22, .22, .32), "red", .03, None)]
    # --- the drive-through
    X = DRIVE
    p += [((X, 8, -.1), (100, 60, .2), "asphalt", .01, None), ((X, -1.35, .06), (30, .5, .22), "concrete", .02, None)] + [((X - 12 + k * 3, -5.0, .012), (1.5, .14, .02), "white", .005, None) for k in range(9)]
    p += [((X - 2.6, .9, 2.0), (6.2, 4, 4.0), "creamstone", .03, None), ((X - 2.6, .9, 4.15), (6.5, 4.4, .40), "red", .05, None), ((X - 1.25, -1.12, 1.75), (1.9, .10, 1.4), "black", .02, None), ((X - 1.25, -1.28, 1.02), (2.1, .44, .12), "metal", .02, None)]
    p += [((X - 1.25 - 1.05 + k * .3, -1.45, 2.62 - .0 * k), (.3, .8, .10), "red" if k % 2 else "white", .02, None) for k in range(8)]
    p += [((X + 2.6, 2.5, 2.4), (.24, .24, 4.8), "metal", .03, None), ((X + 2.6, 2.4, 5.4), (2.4, .3, 1.6), "white", .06, None), ((X + 2.6, 2.2, 5.4), (.5, .1, .9), "red", .05, None), ((X + 2.6, 2.2, 5.95), (.36, .1, .3), "red", .05, None)]       # today: people
    # --- the pavement cafe
    X = CAFE
    p += [((X, 5, -.1), (90, 60, .2), "concrete", .01, None), ((X - 3, 1.6, 1.9), (5, 2, 3.8), "brickred", .03, None), ((X - 3, .55, 1.5), (3.4, .08, 1.9), "glass", .02, "fit"), ((X - 3, .5, 3.1), (5.0, .1, .7), "roof_green", .03, None)]
    p += [((X - 5.2 + k * .5, -.05, 2.75), (.5, 1.2, .12), "green" if k % 2 else "white", .02, None) for k in range(10)]
    p += [((X + 2.7, 2.0, .3), (.9, .9, .6), "spruce", .03, None), ((X + 2.7, 2.0, 1.5), (.24, .24, 2.0), "log", .02, None)] + [((X + 2.7 + i * .7, 2.0 + j * .7, 2.9 + k * .7), (.72, .72, .72), "leaves_pink", .05, None) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1) if r.random() < .85]
    p += [((X + .9, -1.2, 1.9), (.10, .10, 3.8), "white", .02, None)] + [((X + .9, -1.2, 3.75 + k * .16), (3.4 - k * 1.0, 3.4 - k * 1.0, .16), "white" if k % 2 else "yellow", .04, None) for k in range(4)]
    table(p, X - .35, -3.0, 2.7, 1.4, "yellow")
    build_boxes("Sets_props", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def portrait(x, y, z, s=1.0):
    """The employee of the month, in a gold frame."""
    return [((x, y, z), (.92 * s, .08, 1.0 * s), "gold", .02, None), ((x, y - .04, z), (.76 * s, .05, .84 * s), "kidtop", .01, None), ((x, y - .07, z - .30 * s), (.62 * s, .04, .22 * s), "orangeskin", .01, None),
            ((x, y - .08, z + .05 * s), (.42 * s, .05, .46 * s), "face", .01, None), ((x, y - .09, z - .10 * s), (.44 * s, .06, .18 * s), "beard", .01, None), ((x, y - .09, z + .27 * s), (.46 * s, .06, .12 * s), "beard", .01, None),
            *[((x + q * .11 * s, y - .11, z + .10 * s), (.17 * s, .04, .13 * s), "black", .005, None) for q in (-1, 1)], *[((x + q * .11 * s, y - .13, z + .10 * s), (.12 * s, .03, .08 * s), "white", .005, None) for q in (-1, 1)], ((x, y - .13, z - .09 * s), (.18 * s, .03, .05 * s), "white", .005, None)]


def build_tiktok_sets():
    p = []
    # --- the farmers market
    X = MARKET
    p += [((X, 5, -.1), (90, 60, .2), "path", .01, None)]
    for dx, m in ((-6.0, "roof_blue"), (0, "red"), (6.0, "roof_green")):
        p += [((X + dx + s * 2.5, y, 1.7), (.16, .16, 3.4), "spruce", .02, None) for s in (-1, 1) for y in (-.6, 1.4)] + [((X + dx - 2.5 + k * .5 + .25, -.0, 3.45), (.5, 2.8, .14), m if k % 2 else "white", .03, None) for k in range(10)]
        p += [((X + dx - 2.5 + k * .5 + .25, -1.42, 3.25), (.5, .08, .42), m if k % 2 else "white", .03, None) for k in range(10)] + [((X + dx, .3, .45), (4.8, 1.3, .9), "oak", .03, None)]
        for k in range(4):
            fruit = ("tomato", "banana", "crown", "orangeskin")[k]
            p += [((X + dx - 1.8 + k * 1.2, .1, 1.05), (1.0, .9, .30), "spruce", .03, None)] + [((X + dx - 2.13 + k * 1.2 + i * .22, -.15 + j * .25, 1.24 + .05 * (i % 2)), (.22, .22, .22), fruit, .07, None) for i in range(4) for j in range(3)]
    p += [((X - .35, -2.9, .25), (3.1, 1.2, .5), "oak", .03, None)]                                                       # the crates in front
    for cx in (X - .78, X - 2.0):
        p += [((cx, -2.9 + s * .42, .72), (1.05, .08, .44), "cardboard", .02, None) for s in (-1, 1)] + [((cx + s * .49, -2.9, .72), (.08, .84, .44), "cardboard", .02, None) for s in (-1, 1)] + [((cx, -3.36, .72), (.5, .03, .26), "white", .01, None), ((cx, -3.38, .72), (.10, .02, .16), "green", .005, None), ((cx + .13, -3.38, .72), (.06, .02, .16), "green", .005, None)]
    # --- my front door
    X = PORCH
    p += [((X, 5, -.1), (90, 60, .2), "concrete", .01, None), ((X - 3.40, .9, 3.6), (3.9, 2.0, 7.2), "brickred", .02, None), ((X + 2.40, .9, 3.6), (4.9, 2.0, 7.2), "brickred", .02, None), ((X - .75, .95, 4.95), (1.6, 2.0, 4.5), "brickred", .02, None)]
    p += [((X - .75, 1.0, 1.35), (1.5, .1, 2.7), "lantern", .01, None), ((X - .75, -.14, 2.76), (1.9, .12, .24), "white", .03, None)] + [((X - .75 + s * .86, -.14, 1.35), (.20, .12, 2.7), "white", .03, None) for s in (-1, 1)]
    p += [((X + x, -.14, z), (1.3, .1, 1.5), "glass", .02, "fit") for x in (-3.3, 1.6, 3.7) for z in (1.75, 4.6)] + [((X + x, -.24, z - .85), (1.5, .30, .14), "white", .03, None) for x in (-3.3, 1.6, 3.7) for z in (1.75, 4.6)] + [((X - .75, -.14, 4.6), (1.3, .1, 1.5), "glass", .02, "fit")]
    p += [((X + 1.6, -.36, .98), (1.3, .34, .22), "spruce", .03, None)] + [((X + 1.1 + k * .25, -.36, 1.16), (.22, .24, .22), ("red", "yellow", "petal")[k % 3], .05, None) for k in range(5)]
    p += [((X - .75, -.9, .08), (2.4, 1.6, .16), "stone", .03, None), ((X - .75, -1.0, .18), (1.3, .7, .04), "spruce", .01, None), ((X + .24, -.17, 1.5), (.16, .10, .22), "gold", .02, None)] + [((X + x, -1.1, .3), (.8, .8, .6), "stone", .04, None) for x in (-2.6, 2.7)] + [((X + x, -1.1, .95), (.95, .95, .9), "leaves", .06, None) for x in (-2.6, 2.7)]
    # --- the park, where the truck stops
    X = TRUCK
    p += [((X, 24, -.1), (100, 40, .2), "leaves", .01, None), ((X, 0, -.1), (100, 9, .2), "asphalt", .01, None), ((X, -8.5, -.1), (100, 8, .2), "path", .01, None), ((X, 3.9, .06), (60, .5, .24), "concrete", .02, None)]
    r = random.Random(8)
    for tx, ty in ((-7, 7), (-3.6, 9), (3.4, 8), (6.8, 6.5), (.2, 11)):
        p += [((X + tx, ty, 1.2), (.5, .5, 2.4), "log", .02, None)] + [((X + tx + i * .9, ty + j * .9, 2.9 + k * .9), (.92, .92, .92), "leaves", .05, None) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1, 2) if r.random() < (.95, .95, .45)[k]]
    # --- the staff wall
    X = STAFF
    room(p, X, "teal", "checker", up="creamstone", h=4.3)
    p += [q for i in range(5) for j in range(2) if i != 2 for q in portrait(X - 2.3 + i * 1.15, -.04, 2.05 + j * 1.15, .95)] + portrait(X, -.06, 2.95, 1.45)
    p += [((X + q * .22, -.12, 3.86 - .05 * abs(q)), (.20, .06, .20), "yellow", .02, None) for q in (-2, -1, 0, 1, 2)]
    p += [((X + s * 4.0, -.5, 1.1), (1.8, .8, 2.2), "roof_blue", .03, None) for s in (-1, 1)]
    # --- the avenue: only the road; the shops move past it
    X = STREET
    p += [((X, 5, -.1), (120, 60, .2), "asphalt", .01, None)]
    build_boxes("Sets_tiktok", p, jitter=.04)
    sky = bpy.data.objects["Skyline"].data
    for x, y in ((MARKET + 2, 22), (PORCH - 3, 26), (TRUCK + 4, 32), (STREET, 26), (STREET + 60, 26), (STREET - 60, 26)):
        ob = bpy.data.objects.new("Skyline_tiktok", sky)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = (x, y, 0)
    b = [((0, .4, .08), (90, 3.6, .16), "concrete", .02, None)]                       # the shops
    for k in range(-9, 10):
        x, m = k * 4.6, ("brickred", "creamstone", "bluestone", "stone")[k % 4]
        a = ("red", "roof_green", "yellow", "roof_blue", "petal")[k % 5]
        b += [((x, 3.6, 2.9), (4.5, 3, 5.8), m, .03, None), ((x - .7, 2.06, 1.45), (2.4, .1, 1.7), "glass", .02, "fit"), ((x + 1.45, 2.06, 1.2), (1.0, .1, 2.2), a, .03, None), ((x, 1.7, 2.75), (4.2, .9, .16), a, .04, None), ((x, 1.28, 2.6), (4.2, .08, .34), "white", .03, None)]
        b += [((x + q, 2.06, 4.4), (1.1, .1, 1.3), "glass", .02, "fit") for q in (-1.2, 1.2)] + [((x + 2.3, -.9, 1.6), (.12, .12, 3.2), "black", .02, None), ((x + 2.3, -.9, 3.3), (.36, .36, .44), "lantern", .04, None), ((x, -4.2, .012), (1.8, .16, .02), "white", .005, None)]
        if k % 2:
            b += [((x + .4, -.6, .45), (.7, .7, .6), "spruce", .03, None), ((x + .4, -.6, 1.15), (.9, .9, .9), "leaves", .06, None)]
    build_boxes("Street_shops", b, jitter=.04)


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
    keys(c, "location", 0, [(0, 0, "LINEAR"), (SHORT, 7, "LINEAR")])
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


def frozen(f):
    return False


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("grandma", GRANDMA, .84), ("boss", BOSS, 1.04), ("girl", GIRL, .95))}
    look = dict(MILO, top="4f86c2", trim="4f86c2", hair="a5672f", brow="a5672f", hood=0, pocket=0, beard=0, frames=None, quiff=1, legs="6b5a48", shoe="2a2622")
    c["t1"] = Actor("Minecraft_Rig_Dave", look, (0, 25, -60), 0, .99)
    c["kid"] = Actor("Minecraft_Rig_Kid", dict(MILO, beard=0), (0, 25, -60), 0, .66)
    milo, jax, grandma, boss, girl, dave, kid = c.values()
    everyone = list(c.values())
    rest = dict(turn=0, nod=0, tilt=0, armL=0, armR=0, outL=5, outR=5, mouth=.35, mouthw=1, eyes=1, brow=.2, look=0, lean=0,
                side=0, legL=0, legR=0, sq=1, z=0, angry=0, twist=0, head=1, pitch=0, roll=0, big=1)
    sit = dict(legL=86, legR=86, z=.30)
    TX = REST - .72

    def place(a, f, x, y, z=0, yaw=0, **k):
        a.put(f, **{**rest, "x": x, "y": y, "z": z, "yaw": yaw, **k})

    def cut(f, *stay):
        """A new shot: everybody who is not in it leaves the set."""
        for a in everyone:
            if a not in stay:
                a.put(f, **AWAY)

    def wave(a, f0, f1, ch, lo, hi, per=4):
        for i, f in enumerate(range(f0, f1 - per + 1, per)):
            a.to(f, f + per, "SINE", **{ch: hi if i % 2 == 0 else lo})

    # 1 | 0-66 | "In this town, you don't order food. The food orders YOU."
    cut(0, milo)
    place(milo, 0, TX, -3.0, yaw=8, **sit, armL=60, armR=60, outL=-10, outR=-10, eyes=1.7, brow=1.5, mouth=.9)
    milo.to(4, 9, "BACK", armL=130, armR=130, outL=-40, outR=-40, mouth=1.8, eyes=1.9, brow=1.8, lean=-8)
    milo.to(18, 22, turn=48, armL=70, armR=50, outL=20, outR=30, lean=-12)      # that is a burger
    milo.shake(23, 42, "side", 4)
    milo.to(46, 50, turn=0, lean=0, armL=20, armR=20, outL=16, outR=16, eyes=1.1, brow=.8, mouth=.25, mouthw=1.7)

    # 2 | 66-120 | "A burger ordered me. With extra pickles."
    cut(66, milo)
    place(milo, 66, TX, -3.0, yaw=8, **sit, turn=34, armL=20, armR=20, outL=16, outR=16, eyes=1.1, brow=.3, mouth=.5, mouthw=1.4)
    milo.to(74, 78, turn=0, nod=-16, eyes=1.5, brow=1.4)
    milo.to(82, 84, "SINE", nod=14, eyes=.2, mouth=.2)                           # pickle
    milo.to(90, 94, nod=0, eyes=.65, brow=-.2, mouth=.15, mouthw=1.7)

    # 3 | 120-186 | "Dave went out for sushi. Now he just goes around and around."
    cut(120, dave, girl, boss)
    for a, x0, k in ((dave, -1.05, 0), (girl, -2.85, 5), (boss, .75, 9)):
        place(a, 120, SUSHI + x0, -2.62, .44, 0, legL=86, legR=86, armL=20, armR=20, outL=16, outR=16, eyes=1.4, brow=1.2, mouth=.6, mouthw=1.0)
        a.to(120, 186, "LINEAR", x=SUSHI + x0 + 1.35)
        a.to(130 + k, 134 + k, turn=40)
        a.to(146 + k, 150 + k, turn=-40)
        a.to(160 + k, 164 + k, turn=0, eyes=.8, brow=.1, mouth=.2, mouthw=1.5)

    # 4 | 186-252 | "Jax went to the drive-thru. He came out in a bag."
    cut(186, jax)
    X = DRIVE
    place(jax, 186, X - .95, -1.45, .66, 10, armL=130, armR=130, outL=-20, outR=-20, eyes=1.3, brow=1.0, mouth=.8, mouthw=1.5)
    wave(jax, 188, 204, "armL", 120, 150, 4)
    jax.to(206, 213, "SINE", x=X - .85, y=-2.2, z=1.31, eyes=1.8, brow=1.7, mouth=1.6)
    jax.to(213, 219, "QUAD", x=X - .60, y=-2.85, z=.51)
    jax.to(222, 226, turn=0, yaw=0, eyes=1.0, brow=.3, mouth=.25, mouthw=1.6, armL=110, armR=110)
    jax.to(234, 252, "QUAD", x=X + 2.9)
    jax.to(236, 240, eyes=1.8, brow=1.7, mouth=1.8, mouthw=1.0)

    # 5 | 252-306 | "Grandma got sent back. Too salty."
    cut(252, grandma)
    place(grandma, 252, CAFE - .35, -2.85, .36, 6, legL=86, legR=86, armL=40, armR=40, outL=-20, outR=-20, turn=30, eyes=1.0, brow=.6, mouth=.4, mouthw=1.6)
    grandma.to(268, 276, "QUART", x=CAFE - .85, y=-3.1, lean=6)
    grandma.to(277, 281, turn=44, angry=18, eyes=.8, brow=-.1, mouth=1.0, mouthw=1.4, armL=100, outL=0, lean=0)          # excuse me?
    wave(grandma, 282, 302, "armL", 80, 116, 4)

    # 6 | 306-372 | "So I hid at the movies. The popcorn was already there."
    cut(306, milo)
    place(milo, 306, CINEMA - .62, -2.95, -.14, 0, legL=86, legR=86, armR=60, outR=-10, eyes=.8, brow=.2, mouth=.3, mouthw=1.8)
    milo.to(312, 318, armR=96, mouth=.4, mouthw=.6)
    milo.to(322, 328, armR=50, mouth=.3, mouthw=1.7)
    milo.to(346, 350, turn=42, eyes=1.2, brow=.8)
    milo.to(356, 360, turn=0, eyes=1.8, brow=1.7, mouth=.2, mouthw=1.8)
    milo.to(361, 371, "SINE", z=-.34, nod=6)                                     # please don't see me

    # 7 | 372-426 | "Then I got smart. I put on an apron."
    cut(372, milo)
    place(milo, 372, REST - .72, -4.35, 0, 0, turn=30, armL=80, outL=-20, armR=70, outR=-30, eyes=.8, brow=.4, mouth=.5, mouthw=1.9)
    wave(milo, 376, 396, "armR", 62, 80, 3)
    milo.to(400, 404, turn=0, eyes=.75, brow=.9, mouth=.6, mouthw=2.1, tilt=8)                                           # nobody knows

    # 8 | 426-480 | "Best job I ever had. They tip in fries."
    cut(426, milo)
    place(milo, 426, REST - .25, -4.35, 0, 0, armL=150, armR=150, outL=-34, outR=-34, eyes=.7, brow=.9, mouth=1.4, mouthw=1.8)
    for j in range(8):
        milo.to(426 + j * 6 + (j == 0), 432 + j * 6, "SINE", side=9 * (-1) ** j, z=.10 * (j % 2), armL=(160, 120)[j % 2], armR=(120, 160)[j % 2])

    # 9 | 480-540 | "Until HE walked in."
    cut(480, milo)
    place(milo, 480, REST - .75, -4.35, 0, 0, armL=150, armR=150, outL=-34, outR=-34, eyes=.8, brow=.9, mouth=1.2, mouthw=1.8)
    milo.to(492, 497, armL=60, armR=60, outL=10, outR=10, turn=44, eyes=1.6, brow=1.5, mouth=.6, mouthw=.9)
    milo.to(520, 526, turn=30, nod=-12, eyes=1.9, brow=1.8, armL=10, armR=10, lean=-6)

    # 10 | 540-582 | "The broccoli I hid under the table when I was six."
    cut(540, kid)
    place(kid, 540, DINING - .62, -2.75, .30, 34, eyes=.8, brow=-.1, mouth=.3, mouthw=1.4, armL=70, outL=-10, angry=8)
    kid.to(544, 548, turn=-40)                                                   # nobody is looking
    kid.to(551, 557, "SINE", turn=0, armL=80, lean=8)
    kid.to(558, 564, "SINE", armL=10, lean=20)
    kid.to(567, 571, lean=0, yaw=6, eyes=.7, brow=.9, mouth=.6, mouthw=2.0, armL=10, angry=0)

    # 11 | 582-618 | "He remembered."
    cut(582)

    # 12 | 618-660 | "He looked at the menu. He looked at me."
    cut(618, milo)
    place(milo, 618, REST - .72, -4.35, 0, 0, turn=36, armL=20, armR=20, outL=14, outR=14, eyes=1.5, brow=1.3, mouth=.3, mouthw=1.4)
    milo.to(646, 650, turn=0, eyes=1.9, brow=1.8, mouth=.2, mouthw=1.8)

    # 13 | 660-744 | "And he said... 'I'll have HIM.'"  (the lid lifts again in frame 0)
    cut(660, milo)
    place(milo, 660, TX, -3.0, yaw=8, **sit, turn=34, armL=20, armR=20, outL=16, outR=16, eyes=1.4, brow=1.2, mouth=.4, mouthw=1.4)
    milo.to(696, 700, turn=0, eyes=1.0, brow=.3, mouth=.2, mouthw=1.7)
    milo.to(712, 716, nod=-14, eyes=1.8, brow=1.7, mouth=1.4, mouthw=1.0)
    milo.to(717, 726, "SINE", nod=0, armL=60, armR=60, outL=-10, outR=-10)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-852 | "The farmers market is worse. They squeeze you to see if you're ripe."
    cut(744, milo, girl)
    X = MARKET
    place(milo, 744, X - .78, -2.9, .42, 0, turn=36, armL=20, armR=20, eyes=1.3, brow=1.1, mouth=.4, mouthw=1.4)
    place(girl, 744, X - 2.0, -2.9, .42, 0, turn=30, eyes=1.2, brow=1.0, mouth=.4, mouthw=1.4)
    milo.to(766, 770, turn=0, eyes=1.7, brow=1.6)
    for f in (786, 798, 810):
        milo.to(f, f + 3, sq=.80, eyes=.15, mouth=1.5, mouthw=.7, brow=-.2, armL=50, armR=50, outL=10, outR=10)
        milo.to(f + 5, f + 9, sq=1, eyes=1.5, mouth=.4, mouthw=1.2, brow=1.0, armL=20, armR=20, outL=5, outR=5)
    milo.to(828, 832, eyes=.7, brow=-.2, mouth=.15, mouthw=1.8, tilt=-6)                       # not ripe
    # 852-924 | "Then my doorbell rang. It was a pizza."
    cut(852, milo)
    X = PORCH
    place(milo, 852, X - .75, .45, .05, 0, eyes=.6, brow=.2, mouth=.3, mouthw=1.4)
    milo.to(864, 874, "SINE", y=-1.35, z=.16)
    milo.to(872, 876, turn=36, eyes=1.0, brow=.6)
    milo.to(888, 892, nod=-14, eyes=1.7, brow=1.6, mouth=.9, mouthw=.8, lean=-6)
    # 924-996 | "I said, 'I didn't order a pizza.' He said, 'I know.'"
    cut(924, milo)
    place(milo, 924, X - .85, -2.4, 0, 0, turn=32, eyes=1.0, brow=.5, mouth=.6, mouthw=1.2, armL=70, outL=20, armR=20)
    wave(milo, 926, 944, "mouth", .2, 1.0, 3)
    milo.to(946, 950, armL=10, outL=5, mouth=.3)
    milo.to(968, 972, nod=12, eyes=1.5, brow=1.3)                                             # that is my size
    milo.to(980, 984, turn=0, nod=0, eyes=1.8, brow=1.7, mouth=.2, mouthw=1.8)
    # 996-1104 | "Then the ice cream truck came. I was the flavor of the day."
    cut(996, milo)
    X = TRUCK
    place(milo, 996, X - .72, -2.9, .52, 0, turn=20, eyes=1.0, brow=.6, mouth=.8, mouthw=1.8, armL=30, armR=30, outL=16, outR=16)
    milo.to(1018, 1022, turn=36, eyes=1.4, brow=1.2, mouth=.4, mouthw=1.2)
    milo.to(1036, 1040, turn=0, nod=-14, eyes=1.6, brow=1.5)
    milo.to(1042, 1044, "SINE", nod=8, eyes=.2, mouth=.2)
    milo.to(1056, 1060, nod=0, eyes=.65, brow=-.2, mouth=.15, mouthw=1.8)
    # 1104-1176 | "I even got employee of the month. I'm the only employee."
    cut(1104, milo)
    X = STAFF
    place(milo, 1104, X - .72, -3.0, 0, 0, armL=150, armR=150, outL=-34, outR=-34, eyes=.7, brow=.9, mouth=1.3, mouthw=1.9)
    wave(milo, 1106, 1134, "z", 0, .12, 4)
    milo.to(1142, 1146, armL=10, armR=10, outL=5, outR=5, mouth=.4, mouthw=1.6, turn=-36, z=0)
    milo.to(1158, 1162, turn=0, eyes=1.0, brow=.3, mouth=.2, mouthw=1.8)
    # 1176-1272 | "I said, 'Sorry, the kitchen is closed.' He said, 'Then why the apron?'"
    cut(1176, milo)
    X = REST
    place(milo, 1176, X - .72, -3.9, 0, 0, turn=34, armL=60, armR=60, outL=20, outR=20, eyes=1.2, brow=1.0, mouth=.7, mouthw=1.5)
    wave(milo, 1178, 1210, "outL", -20, 26, 5)
    wave(milo, 1178, 1210, "outR", -20, 26, 5)
    milo.to(1214, 1218, armL=10, armR=10, outL=6, outR=6, mouth=.3, mouthw=1.9)
    milo.to(1240, 1244, turn=0, nod=26, eyes=1.2)                                             # this apron?
    milo.to(1256, 1260, nod=0, eyes=1.8, brow=1.7, mouth=.2, mouthw=1.8)
    # 1272-1374 | "So I ran. But he's a vegetable. He does cardio."
    cut(1272, milo)
    X = STREET
    place(milo, 1272, X + .1, -2.7, 0, -52, eyes=1.7, brow=1.6, mouth=1.4, mouthw=1.2, lean=10, armL=40, armR=-40)
    milo.to(1298, 1322, "SINE", x=X - .80)
    for i, f in enumerate(range(1272, 1368, 4)):
        q = 1 if i % 2 else -1
        milo.to(f, f + 4, "SINE", legL=46 * q, legR=-46 * q, armL=-60 * q, armR=60 * q, z=.10 * (i % 2))
    milo.to(1316, 1320, turn=52, eyes=1.9, brow=1.8, mouth=1.7)
    milo.to(1342, 1346, turn=20, eyes=1.7)
    # 1374-1440 | "He carried me back. Like leftovers."
    cut(1374, milo)
    place(milo, 1374, X - .78, -2.42, .08, 0, legL=86, legR=86, armL=30, armR=30, outL=-30, outR=-30, eyes=.6, brow=-.2, mouth=.15, mouthw=1.8)
    for i, f in enumerate(range(1374, 1434, 6)):
        milo.to(f, f + 6, "SINE", z=.18 - .10 * (i % 2))
    milo.to(1410, 1414, tilt=-10)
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


def at(ob, x, y, z=0.0, yaw=0.0, *spans):
    ob.location, ob.rotation_euler = (x, y, z), (0, 0, math.radians(yaw))
    return show(ob, *spans)


FOODS = {}


def puck(w, h, z, mat, bev=.05):
    """A roundish slice, w metres wide."""
    return [((0, 0, z), (w, w * .56, h), mat, bev, None), ((0, 0, z), (w * .80, w * .82, h * .995), mat, bev, None), ((0, 0, z), (w * .54, w, h * .99), mat, bev, None)]


def face(b, y, z, mood, s=1.0, gap=.34, mouth=-.52):
    """Eyes, brows and a mouth on the front at depth y."""
    K, W = "black", "white"
    for q in (-1, 1):
        sleepy = mood == "smug"
        b += [((q * gap * s, y, z), (.50 * s, .06, .54 * s), K, .02, None), ((q * gap * s, y - .04, z), (.42 * s, .06, .46 * s), W, .02, None), ((q * (gap - .06) * s, y - .08, z - .04 * s), (.17 * s, .06, .22 * s), K, .02, None)]
        if sleepy:
            b += [((q * gap * s, y - .10, z + .17 * s), (.52 * s, .07, .22 * s), "lid", .02, None)]
        b += [((q * (gap - .20 + j * .13) * s, y - .09, z + ((.24 + j * .08) if mood == "angry" else (.52 - j * .07) if mood == "yuck" else .40 + .04 * (j in (1, 2))) * s), (.15 * s, .08, .12 * s), K, .01, None) for j in range(4)]
    m = z + mouth * s
    if mood == "angry":
        b += [((0, y, m), (.80 * s, .06, .16 * s), K, .02, None)] + [((q * .40 * s, y, m - .10 * s), (.14 * s, .06, .16 * s), K, .02, None) for q in (-1, 1)]
    elif mood == "yuck":
        b += [((0, y, m), (.60 * s, .06, .28 * s), K, .02, None), ((.08 * s, y - .05, m - .16 * s), (.26 * s, .08, .30 * s), "pinknose", .03, None)]
    else:
        b += [((0, y, m), (.78 * s, .06, .30 * s), K, .02, None), ((0, y - .04, m + .08 * s), (.66 * s, .05, .10 * s), W, .02, None), ((0, y - .04, m - .09 * s), (.36 * s, .05, .09 * s), "red", .02, None)] + [((q * .44 * s, y, m + .15 * s), (.13 * s, .06, .14 * s), K, .02, None) for q in (-1, 1)]


def food_boxes(kind, mood):
    """Origin = the bottom of the body, in the middle. Front = -Y. Returns (boxes, half width at the arms, arm height)."""
    r = random.Random(7)
    if kind == "burger":
        b = puck(2.1, .42, .22, "bun") + puck(2.36, .14, .48, "green") + puck(2.24, .34, .70, "patty", .07) + puck(2.3, .08, .91, "yellow") + [((q * .75, -1.0, .78), (.34, .34, .26), "yellow", .02, None) for q in (-1, .2)]
        b += puck(2.2, .16, 1.02, "red") + puck(2.42, .12, 1.15, "green") + puck(2.26, .42, 1.42, "bun", .08) + puck(2.12, .36, 1.78, "bun", .08) + puck(1.80, .28, 2.08, "bun", .08) + puck(1.2, .18, 2.28, "bun", .06)
        b += [((x, y, z), (.12, .08, .06), "wool2", .02, None) for x, y, z in ((-.5, -.5, 2.38), (.1, -.35, 2.39), (.55, -.6, 2.24), (-.2, .3, 2.39), (.3, .4, 2.39), (-.8, -.3, 2.24))]
        face(b, -1.17, 1.72, mood, 1.05, mouth=-.70)
        return b, 1.15, 1.2
    if kind == "sushi":
        b = [((0, 0, .55), (1.9, 1.2, 1.1), "wool2", .16, None), ((0, 0, 1.24), (2.2, 1.35, .34), "salmon", .12, None), ((0, 0, .72), (.42, 1.42, 1.5), "black", .03, None)] + [((q * .75 + .1, 0, 1.42), (.10, 1.30, .04), "wool2", .01, None) for q in (-1, 1)] + [((q * .42 - .1, 0, 1.42), (.08, 1.30, .04), "wool2", .01, None) for q in (-1, 1)]
        face(b, -.74, .82, mood, .95, gap=.40, mouth=-.50)
        return b, 1.0, .7
    if kind == "fries":
        b = [((0, 0, .75), (1.7, 1.0, 1.5), "red", .08, None), ((0, .40, 1.35), (1.7, .2, .9), "red", .06, None), ((0, -.51, .30), (1.0, .04, .18), "yellow", .02, None)]
        b += [((-.72 + (k % 7) * .24, -.30 + (k // 7) * .22, 1.55 + r.uniform(0, .75)), (.20, .20, 1.2), "fry", .03, None) for k in range(21)]
        face(b, -.53, 1.05, mood, .95, gap=.36, mouth=-.52)
        return b, .92, .9
    if kind == "hotdog":
        b = [((q * .52, .1, 1.1), (.60, .95, 2.0), "bun", .18, None) for q in (-1, 1)] + [((0, .3, 1.1), (1.2, .5, 1.9), "bun", .1, None), ((0, -.16, 1.2), (.80, .80, 2.5), "sausage", .20, None)]
        b += [((.20 * (-1) ** k, -.585, .30 + k * .13), (.34, .06, .14), "yellow", .03, None) for k in range(5)]
        face(b, -.60, 1.75, mood, .90, gap=.30, mouth=-.50)
        return b, .84, 1.1
    if kind == "popcorn":
        b = [((-.8 + k * .32, 0, .85), (.33, 1.5, 1.7), "red" if k % 2 == 0 else "white", .02, None) for k in range(6)] + [((0, 0, 1.72), (2.06, 1.62, .12), "white", .03, None)]
        for _ in range(70):
            a, q = r.uniform(0, 6.28), r.uniform(0, 1) ** .5
            s = r.uniform(.24, .38)
            b.append(((.85 * q * math.cos(a), .62 * q * math.sin(a), 1.85 + .50 * (1 - q * q) + r.uniform(0, .1)), (s, s, s), r.choice(("wool2", "wool2", "petal", "cream")), .08, None))
        face(b, -.80, 1.15, mood, 1.0, gap=.36, mouth=-.56)
        return b, 1.05, .9
    if kind == "pizza":
        b = [((0, 0, .12 + k * .22), (.34 + k * .205, .34, .24), "cheese", .05, None) for k in range(10)] + [((0, -.02, 2.36), (2.60, .56, .42), "crust", .14, None)]
        b += [((x, -.17, z), (w, .10, w), "tomato", .05, None) for x, z, w in ((-.86, 2.02, .30), (.88, 1.98, .32), (.02, .66, .34), (0, 2.08, .24))] + [((x, -.17, z - .02), (.07, .16, d), "cheese", .03, None) for x, z, d in ((-.52, .60, .34), (.40, .45, .30))]
        face(b, -.20, 1.55, mood, .92, gap=.32, mouth=-.50)
        return b, .92, 1.5
    if kind == "banana":
        b = [((.55 * ((k - 5.5) / 5.5) ** 2 - .25, 0, .14 + k * .25), (.96 - .05 * max(0, abs(k - 5.5) - 2) ** 2, .86 - .05 * max(0, abs(k - 5.5) - 2) ** 2, .28), "banana", .09, None) for k in range(12)] + [((.40, 0, 3.10), (.24, .24, .34), "crust", .04, None), ((.30, 0, .02), (.34, .34, .10), "black", .03, None)]
        b += [((-.12, -.43, 1.0 - k * .28), (.10, .03, .20), "crust", .01, None) for k in range(3)]
        q = []
        face(q, -.48, 1.95, mood, .92, gap=.27, mouth=-.52)
        return b + [((c[0] - .20, c[1], c[2]), d, m, v, u) for c, d, m, v, u in q], .56, 1.25
    if kind == "icecream":
        b = [z for k in range(6) for z in puck(.50 + k * .22, .26, .13 + k * .25, "cone", .05)] + puck(1.95, .26, 1.60, "scoop", .10) + puck(1.80, .70, 2.00, "scoop", .14) + puck(1.45, .50, 2.50, "scoop", .14) + puck(1.20, .40, 2.85, "wool2", .12) + puck(.7, .26, 3.12, "wool2", .10) + [((0, 0, 3.36), (.32, .32, .32), "red", .10, None)]
        b += [((r.uniform(-.6, .6), -.76 + r.uniform(0, .1), r.uniform(2.42, 2.62)), (.05, .10, .14), r.choice(("yellow", "roof_blue", "green")), .01, None) for _ in range(9)]
        face(b, -.96, 2.10, mood, .92, gap=.33, mouth=-.50)
        return b, .80, 1.35
    b = puck(1.30, 1.9, .95, "stalk", .10) + [((s * .75, 0, 1.55), (.60, .55, .55), "stalk", .10, None) for s in (-1, 1)] + [((s * .95, 0, 1.95), (.5, .5, .6), "stalk", .10, None) for s in (-1, 1)]
    for x, y, z, w in ((0, 0, 2.75, 1.5), (-.95, 0, 2.45, 1.2), (.95, 0, 2.45, 1.2), (-.5, .1, 3.2, 1.1), (.55, .1, 3.2, 1.1), (0, .1, 3.55, 1.0), (0, .8, 2.6, 1.2), (-1.4, .1, 2.3, .7), (1.4, .1, 2.3, .7)):
        b.append(((x, y, z), (w, w * .95, w * .8), "crown", .12, None))
        b += [((x + r.uniform(-.5, .5) * w, y - .47 * w * r.uniform(.6, 1.05), z + r.uniform(-.36, .42) * w), (.24, .24, .24), r.choice(("crown", "crown2")), .06, None) for _ in range(16)]
    face(b, -.68, 1.30, mood, 1.0, gap=.33, mouth=-.56)
    if kind == "broccoli_run":                                                  # a headband, because he does cardio
        b += puck(1.42, .20, 1.98, "red", .04) + puck(1.44, .07, 1.98, "white", .02)
    b += [((.40, -.72, .30), (.44, .05, .16), "petal", .02, None), ((.40, -.73, .30), (.16, .05, .44), "petal", .02, None)]                  # it still hurts
    return b, .75, .95


def food(kind, f0, f1, path, mood="smug", s=1.0, yaw=0.0, walk=(), arms=((0, 25),), armr=None, nod=(), hold_right=None, legs=True):
    """One customer for one shot. path = [(frame, (x, y, z), interpolation)], arms / armr = [(frame, degrees up)], nod = [(frame, degrees)]."""
    key = (kind, mood)
    if key not in FOODS:
        b, w, h = food_boxes(kind, mood)
        parts = {"body": b, "leg": [((0, 0, -.24), (.20, .20, .52), "black", .02, None), ((0, -.10, -.50), (.42, .66, .26), "white", .07, None)],
                 "arm": [((0, 0, -.30), (.14, .14, .62), "black", .02, None), ((0, -.02, -.68), (.34, .34, .34), "white", .08, None)]}
        FOODS[key] = [{}, w, h]
        for k, q in parts.items():
            o = build_boxes("Food_" + k, q)
            show(o, END + 9, END + 10)
            FOODS[key][0][k] = o.data
    m, w, h = FOODS[key]
    root = bpy.data.objects.new("Food", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    if isinstance(yaw, (int, float)):
        root.rotation_euler = (0, 0, math.radians(yaw))
    else:
        keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in yaw])

    def part(k, parent, loc):
        o = bpy.data.objects.new("Food_" + k, m[k])
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = parent, loc
        return show(o, f0, f1)

    base = .62 if legs else 0
    body = part("body", root, (0, 0, base))
    roll, up = [(f0, 0, "SINE")], [(f0, base, "SINE")]
    for a, b in walk:
        roll += [(f, math.radians(6) * (-1) ** i, "SINE") for i, f in enumerate(range(a, b, 5))] + [(b, 0, "SINE")]
        up += [(f, base + .10 * (i % 2), "SINE") for i, f in enumerate(range(a, b, 3))] + [(b, base, "SINE")]
    keys(body, "rotation_euler", 1, roll)
    keys(body, "location", 2, up)
    if nod:
        keys(body, "rotation_euler", 0, [(f, math.radians(a), "BACK") for f, a in nod])
    if legs:
        for i, side in enumerate((-1, 1)):
            leg = part("leg", root, (side * .42, 0, .64))
            pts = [(f0, 0, "SINE")]
            for a, b in walk:
                pts += [(f, math.radians(32) * (-1) ** (k + i), "SINE") for k, f in enumerate(range(a, b, 5))] + [(b, 0, "SINE")]
            keys(leg, "rotation_euler", 0, pts)
    for side in (-1, 1):
        arm = part("arm", body, (side * w, -.12, h))
        keys(arm, "rotation_euler", 1, [(f, -side * math.radians(a), "BACK") for f, a in (armr if armr and side == 1 else arms)])
        if hold_right and side == 1:
            hold_right.parent, hold_right.location = arm, (0, -.22, -.72)
            show(hold_right, f0, f1)
    return root


def fork():
    return build_boxes("Fork", [((0, 0, -.30), (.09, .09, .9), "metal", .02, None), ((0, 0, -.80), (.40, .09, .10), "metal", .02, None)] + [((q * .15, 0, -1.02), (.07, .08, .40), "metal", .01, None) for q in (-1, 0, 1)])


def plate(w=1.7):
    return build_boxes("Plate", puck(w, .05, .03, "white", .02) + puck(w * .7, .03, .06, "wool2", .01))


def lid():
    b = puck(1.95, .16, .08, "metal", .03)
    for z, w in ((.42, 1.84), (.88, 1.78), (1.28, 1.60), (1.58, 1.24), (1.76, .74)):
        b += puck(w, .54, z, "metal", .08)
    return build_boxes("Lid", b + [((0, 0, 2.10), (.12, .12, .22), "gold", .02, None), ((0, 0, 2.26), (.30, .30, .22), "gold", .08, None)])


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, dave, grandma = cast["milo"], cast["jax"], cast["t1"], cast["grandma"]
    TX, TY = REST - .72, -3.1                               # where the plate stands
    # 1: dinner is served
    at(plate(), TX, TY, .78, 0, (0, 120), (660, SHORT))
    cover = lid()
    keyvec(cover, "location", [(0, (TX, TY, 1.35), "QUART"), (6, (TX + .05, TY + .2, 4.2), "LINEAR"), (15, (TX + .2, TY + .4, 9), C), (120, (TX, TY, 9), C), (717, (TX, TY, 6.4), "QUAD"), (728, (TX, TY, .84), "SINE"), (731, (TX, TY, .98), "SINE"), (734, (TX, TY, .84), C)])
    keys(cover, "rotation_euler", 1, [(0, math.radians(-10), "SINE"), (9, math.radians(24), C), (120, 0, C)])
    show(cover, (0, 16), (717, SHORT))
    food("burger", 0, 66, [(0, (REST + .62, -1.75, -.25), "BACK"), (8, (REST + .62, -1.95, 0), C)], arms=((0, 60), (8, 150), (30, 60)), armr=((0, 100), (14, 150), (22, 95), (30, 150), (38, 95), (50, 130)), nod=((0, -8), (8, 10), (20, 0), (44, 12)), hold_right=fork())
    for k in range(9):                                      # steam
        o = build_boxes("Smoke", [((0, 0, 0), (.3, .3, .3), "steam", .08, None)])
        a = k * .7
        keyvec(o, "location", [(0, (TX + .5 * math.cos(a), TY + .4 * math.sin(a), 1.0 + .1 * k), "QUART"), (26 + k, (TX + 1.5 * math.cos(a), TY + .9 * math.sin(a), 2.4 + .16 * k), C)])
        for q in range(3):
            keys(o, "scale", q, [(0, 1.2, L), (26 + k, 0, C)])
        show(o, 0, 27 + k)
    # 2: with extra pickles
    food("burger", 66, 120, [(66, (REST + .75, -1.75, 0), C)], arms=((66, 25), (76, 80), (100, 30)), armr=((66, 120), (74, 165), (82, 110), (90, 165), (98, 110)), nod=((66, 14), (80, 6), (90, 16), (100, 6)))
    for k in range(9):
        o = build_boxes("Pickle", [((0, 0, 0), (.50, .50, .09), "pickle", .04, None), ((0, 0, .02), (.34, .34, .09), "green", .02, None)])
        f, a = 74 + k * 4, k * 2.4
        x, y, z = (TX, TY, 2.16 + .09 * (k // 3)) if k % 3 == 0 else (TX + .62 * math.cos(a), TY - .18 + .40 * math.sin(a), .90)
        keyvec(o, "location", [(f, (x, y, 6), "QUAD"), (f + 8, (x, y, z), C)])
        keys(o, "rotation_euler", 0, [(f, 5, L), (f + 8, .12 * (-1) ** k, C)])
        show(o, f, 120)
    # 3: round and round
    for a, x0 in ((dave, -1.05), (cast["girl"], -2.85), (cast["boss"], .75)):
        o = plate(1.5)
        keyvec(o, "location", [(120, (SUSHI + x0, -2.7, .92), L), (186, (SUSHI + x0 + 1.35, -2.7, .92), C)])
        show(o, 120, 186)
    for k, x in enumerate((-1.7, .55, 2.6)):
        food("sushi", 120, 186, [(120, (SUSHI + x, -1.25, 1.02), C)], s=1.12, yaw=((120, -22), (150, 8), (180, 24)), arms=((120, 30), (140 + k * 6, 100), (150 + k * 6, 40)), nod=((120, 0), (138 + k * 5, 12), (150 + k * 5, 0)))
    # 4: drive through
    X = DRIVE
    car = build_boxes("Car", [((0, 0, .62), (3.9, 1.7, .62), "roof_blue", .12, None), ((-.2, .72, 1.02), (2.1, .16, .34), "roof_blue", .05, None), ((-.2, -.72, 1.02), (2.1, .16, .34), "roof_blue", .05, None), ((-1.25, 0, 1.05), (.2, 1.6, .5), "roof_blue", .06, None), ((.95, 0, 1.20), (.08, 1.4, .60), "glassd", .02, None), ((1.96, 0, .45), (.14, 1.7, .22), "metal", .04, None), ((-1.96, 0, .45), (.14, 1.7, .22), "metal", .04, None)]
                      + [((1.96, s * .6, .75), (.08, .32, .24), "headlight", .03, None) for s in (-1, 1)] + [((q * 1.25, s * .82, .36), (.74, .18, .74), "black", .10, None) for q in (-1, 1) for s in (-1, 1)] + [((q * 1.25, s * .92, .36), (.34, .06, .34), "metal", .04, None) for q in (-1, 1) for s in (-1, 1)])
    ride = [(186, -4.0, "QUART"), (200, 0, C), (234, 0, "QUAD"), (252, 3.5, C)]
    keyvec(car, "location", [(f, (X + .25 + x, -2.9, 0), i) for f, x, i in ride])
    show(car, 186, 252)
    food("fries", 186, 252, [(f, (X + .55 + x, -2.85, .85), i) for f, x, i in ride], s=.88, yaw=-10, legs=False, arms=((186, 40), (206, 95), (222, 50)), armr=((186, 50), (238, 140)), nod=((186, 0), (202, -8), (210, 6)))
    bag = build_boxes("Bag", [((0, s * .36, .55), (1.0, .05, 1.1), "cardboard", .02, None) for s in (-1, 1)] + [((s * .48, 0, .55), (.05, .74, 1.1), "cardboard", .02, None) for s in (-1, 1)] + [((0, 0, .03), (1.0, .74, .06), "cardboard", .02, None), ((0, -.40, .55), (.42, .03, .42), "red", .03, None)])
    keyvec(bag, "location", [(186, (X - .95, -1.45, 1.10), C), (206, (X - .95, -1.45, 1.10), "SINE"), (213, (X - .85, -2.2, 1.75), "QUAD"), (219, (X - .60, -2.85, .95), C), (234, (X - .60, -2.85, .95), "QUAD"), (252, (X + 2.9, -2.85, .95), C)])
    show(bag, 186, 252)
    # 5: sent back
    dish = plate()
    keyvec(dish, "location", [(252, (CAFE - .35, -2.95, .78), C), (268, (CAFE - .35, -2.95, .78), "QUART"), (276, (CAFE - .85, -3.2, .78), C)])
    show(dish, 252, 306)
    food("hotdog", 252, 306, [(252, (CAFE + .72, -1.7, 0), C)], mood="yuck", s=1.05, yaw=((252, -14), (262, -14), (272, 16), (290, 16)), arms=((252, 40), (266, 110), (276, 60)), armr=((252, 30), (276, 150), (284, 120), (292, 150)), nod=((252, 16), (262, -14), (276, -6)))
    # 6: at the movies
    food("popcorn", 306, 372, [(306, (CINEMA + .66, -2.75, .30), C)], s=.90, legs=False, yaw=((306, 0), (336, 0), (342, -34), (372, -30)), arms=((306, 20),), armr=((306, 40), (312, 150), (318, 60), (324, 150), (330, 60)), nod=((306, 0), (342, 0), (350, 8)))
    for k, (kind, x, y, z) in enumerate((("hotdog", -1.2, -1.9, .55), ("fries", 1.3, -1.9, .55), ("burger", 0, -.95, .95), ("sushi", 2.6, -.95, .95), ("sushi", -2.5, -.95, .95))):
        food(kind, 306, 372, [(306, (CINEMA + x, y, z), C)], s=.62, legs=False, yaw=((306, 0), (344 + k, 0), (350 + k, (-x) * 14), (372, (-x) * 14)), arms=((306, 20),))
    cup = build_boxes("Drink", [((0, 0, 0), (.24, .24, .40), "kidtop", .03, None), ((0, 0, .22), (.27, .27, .05), "white", .01, None), ((.04, 0, .36), (.04, .04, .28), "red", .005, None)])
    hold(cup, milo, "Arm.R", (0, -.74, .12), (math.radians(80), 0, 0), 306, 372)
    # 7 + 8 + 9: the new waiter
    apron = build_boxes("Apron", [((0, .28, .15), (.52, .66, .03), "white", .01, None), ((0, -.16, .16), (.56, .34, .03), "white", .01, None), ((0, .06, .18), (.30, .16, .02), "red", .01, None)])
    hold(apron, milo, "Torso", (0, 0, 0), (0, 0, 0), 372, SHORT)
    hat = build_boxes("Hat", [((0, .56, 0), (.50, .16, .50), "white", .03, None), ((0, .76, 0), (.62, .28, .60), "wool2", .10, None)])
    hold(hat, milo, "Head", (0, 0, 0), (0, 0, 0), 372, 727)
    pad = build_boxes("Pad", [((0, 0, 0), (.30, .05, .40), "yellow", .01, None), ((0, -.03, .02), (.22, .02, .28), "white", .005, None)])
    hold(pad, milo, "Arm.L", (0, -.72, .16), (math.radians(20), 0, 0), 372, 426)
    food("burger", 372, 426, [(372, (REST + .80, -1.75, 0), C)], arms=((372, 30), (384, 100), (394, 40)), armr=((372, 60), (400, 140)), nod=((372, 0), (380, 12), (398, 0)))
    for k, (kind, x, y, s) in enumerate((("burger", -1.05, -1.2, .80), ("hotdog", .30, -.95, 1.12), ("popcorn", 1.45, -1.3, .82))):
        food(kind, 426, 480, [(426 + j * 6, (REST + x, y, .30 * (j % 2)), "SINE") for j in range(10)], s=s, arms=[(426 + j * 6 + k, 100 + 50 * (j % 2)) for j in range(9)])
        food(kind, 480, 540, [(480, (REST + x - .35 * (k == 2), y, 0), C), (504, (REST + x - .35 * (k == 2), y, 0), "QUART"), (510, (REST + x * 1.3 - .5, y + .15, 0), C)], mood="yuck", s=s, yaw=((480, 0), (494, 0), (498, 40), (540, 40)), arms=((480, 30), (498, 120)))
    r = random.Random(4)
    for k in range(46):
        o = build_boxes("Drop", [((0, 0, 0), (.10, .10, .62), "fry", .02, None)])
        f, x, y = 426 + r.randint(-8, 40), REST + r.uniform(-2.2, 2.0), r.uniform(-4.0, -1.6)
        keyvec(o, "location", [(f, (x, y, 6.5), "QUAD"), (f + 15, (x, y, .06), C)])
        keys(o, "rotation_euler", 0, [(f, r.uniform(-6, 6), L), (f + 15, math.pi / 2, C)])
        keys(o, "rotation_euler", 2, [(f, r.uniform(0, 3), L), (f + 15, r.uniform(0, 3), C)])
        show(o, 426, 480)
    # 9: him
    food("broccoli", 480, 540, [(480, (REST + 5.4, -1.9, 0), C), (490, (REST + 5.4, -1.9, 0), L), (522, (REST + 1.15, -1.9, 0), C)], mood="angry", s=1.05, walk=((490, 522),), yaw=((480, -50), (518, -50), (526, 0)), arms=((480, 30),))
    # 10: when I was six
    small = food("broccoli", 540, 582, [(540, (DINING - .12, -2.55, 1.12), C), (552, (DINING - .12, -2.55, 1.12), "SINE"), (557, (DINING - .30, -3.0, 1.30), "QUAD"), (564, (DINING + .30, -2.75, .03), C)], mood="yuck", s=.24, arms=((540, 30), (552, 150), (566, 20)))
    small.name = "Small_broccoli"
    food("broccoli", 582, 618, [(582, (REST + .1, -2.0, 0), L), (618, (REST + .1, -2.4, 0), C)], mood="angry", s=1.05, arms=((582, 20),), nod=((582, 0), (600, 10)))
    # 11 + 12: the order
    menu = build_boxes("Menu", [((0, 0, -.10), (.95, .06, 1.15), "red", .02, None), ((0, -.04, -.10), (.80, .03, 1.0), "cream", .01, None)] + [((0, -.06, .28 - k * .16), (.55, .02, .05), "black", .003, None) for k in range(5)])
    food("broccoli", 618, 660, [(618, (REST + .72, -1.9, 0), C)], mood="angry", s=1.02, yaw=((618, 0), (640, 0), (645, -36), (660, -36)), arms=((618, 20),), armr=((618, 60), (640, 60), (646, 25)), nod=((618, 14), (636, 14), (642, 0)), hold_right=menu)
    food("broccoli", 660, SHORT, [(660, (REST + .62, -1.95, 0), C)], mood="angry", s=1.02, yaw=((660, -30), (690, -30), (696, 0)), arms=((660, 20), (672, 105), (700, 95), (712, 165), (726, 40)), armr=((660, 40), (704, 130)), nod=((660, 0), (672, 12), (694, 0)), hold_right=fork())


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo = cast["milo"]
    # the farmers market: squeeze, squeeze
    X = MARKET
    food("banana", 744, 852, [(744, (X + .84, -2.40, 0), C)], s=1.02, yaw=((744, -12), (820, -12), (828, 6)), arms=((744, 30), (762, 30), (770, 88), (784, 80), (789, 92), (796, 80), (801, 92), (808, 80), (813, 92), (822, 40)), armr=((744, 40), (824, 40), (832, 140), (842, 120)), nod=((744, 0), (766, 10), (820, 10), (828, -6)))
    food("burger", 744, 852, [(744, (X + 2.7, -.9, 0), L), (852, (X + 2.2, -.9, 0), C)], s=.8, walk=((744, 850),), yaw=-60)
    # a pizza at the door
    X = PORCH
    door = build_boxes("Door", [((.74, 0, 1.33), (1.46, .10, 2.62), "roof_blue", .03, None), ((.74, -.06, 1.9), (1.0, .04, .8), "kidtop", .02, None), ((.74, -.06, .8), (1.0, .04, .8), "kidtop", .02, None), ((1.30, -.10, 1.25), (.12, .12, .12), "gold", .03, None)])
    door.location = (X - 1.48, -.08, 0)
    keys(door, "rotation_euler", 2, [(852, 0, C), (858, 0, "BACK"), (866, math.radians(105), C)])
    show(door, (852, 996))
    food("pizza", 852, 996, [(852, (X + .86, -1.7, 0), C), (944, (X + .86, -1.7, 0), "SINE"), (956, (X + .86, -2.0, 0), C)], s=.94, yaw=((852, -40), (864, -40), (872, -10), (924, -16), (960, -8)), arms=((852, 130), (858, 95), (864, 130), (870, 20), (886, 110), (892, 150), (898, 110), (906, 30), (930, 20), (962, 62)), armr=((852, 30), (930, 50)), nod=((852, 0), (870, 8), (930, 0), (962, 14)))
    B, Z = (X + .20, -2.85), .92                                             # the box is already cut to size
    box = build_boxes("Pizza_box", [((0, 0, 0), (1.20, .16, 1.30), "cardboard", .02, None), ((0, -.09, 0), (1.16, .03, 1.16), "wool2", .01, None), ((0, -.12, .36), (.30, .03, .30), "beard", .01, None), ((0, -.14, .34), (.22, .03, .10), "white", .005, None), ((0, -.12, .02), (.34, .03, .36), "orangeskin", .01, None), ((0, -.12, -.34), (.30, .03, .36), "roof_blue", .01, None)] + [((s * .27, -.12, .04), (.14, .03, .36), "orangeskin", .01, None) for s in (-1, 1)])
    flap = build_boxes("Pizza_box_lid", [((0, 0, .65), (1.32, .06, 1.32), "cardboard", .02, None), ((0, -.04, .65), (.60, .02, .60), "tomato", .02, None), ((0, -.055, .65), (.30, .02, .30), "cheese", .02, None)])
    for o, dy, dz in ((box, 0, 0), (flap, -.18, -.65)):
        keyvec(o, "location", [(924, (B[0] + .75, B[1], -1.6 + dz), C), (944, (B[0] + .75, B[1] + dy, -1.6 + dz), "BACK"), (955, (B[0], B[1] + dy, Z + dz), C)])
        show(o, 924, 996)
    keys(flap, "rotation_euler", 0, [(924, 0, C), (962, 0, "QUAD"), (970, math.radians(150), C)])
    # the ice cream truck
    X = TRUCK
    van = [((0, 1.0, 1.75), (5.2, 2.2, 2.6), "white", .08, None), ((0, 1.0, .75), (5.24, 2.24, .55), "scoop", .06, None), ((-3.0, 1.0, 1.25), (1.3, 2.1, 1.7), "white", .10, None), ((-3.3, -.07, 1.6), (.7, .06, .7), "glassd", .02, None), ((.55, -.12, 2.15), (2.5, .08, 1.3), "black", .02, None), ((.55, -.35, 1.45), (2.7, .5, .12), "metal", .02, None)]
    van += [((-.85 + k * .35, -.55, 3.0), (.35, .95, .10), "scoop" if k % 2 else "white", .02, None) for k in range(9)] + [((x, -.10, .42), (.84, .24, .84), "black", .12, None) for x in (-2.6, 1.7)] + [((x, -.24, .42), (.40, .08, .40), "metal", .05, None) for x in (-2.6, 1.7)]
    van += [z2 for k in range(4) for z2 in [((0 + c[0], 1.0 + c[1], 3.1 + c[2]), d, m, v, u) for c, d, m, v, u in puck(.5 + k * .28, .26, .13 + k * .25, "cone", .05)]] + [((0, 1.0, 4.35), (1.5, 1.5, .6), "scoop", .16, None), ((0, 1.0, 4.8), (1.0, 1.0, .5), "wool2", .16, None), ((0, 1.0, 5.15), (.3, .3, .3), "red", .08, None)] + portrait(-1.45, -.10, 2.15, 1.05)
    truck = build_boxes("Truck", van)
    keyvec(truck, "location", [(996, (X - 5.5, .4, 0), "QUART"), (1012, (X + .3, .4, 0), C)])
    show(truck, 996, 1104)
    food("icecream", 996, 1104, [(996, (X - 4.95, .75, .55), "QUART"), (1012, (X + .85, .75, .55), C)], s=.62, legs=False, arms=((996, 40),), armr=((996, 130), (1016, 100), (1026, 150), (1036, 100)))
    food("icecream", 996, 1104, [(996, (X + 1.0, -1.9, 0), C)], s=1.0, yaw=((996, 20), (1012, 20), (1024, -14)), arms=((996, 30), (1040, 30), (1050, 80), (1064, 60)), armr=((996, 40), (1008, 140), (1016, 110), (1024, 140), (1034, 40), (1078, 130)), nod=((996, 0), (1046, 0), (1054, 10)))
    food("icecream", 996, 1104, [(996 + j * 8, (X + 2.6, -1.0, .16 * (j % 2)), "SINE") for j in range(13)], s=.82, arms=((996, 60),))
    cone = build_boxes("Cone", [z for k in range(5) for z in puck(.52 + k * .19, .24, .12 + k * .225, "cone", .05)] + puck(1.42, .22, 1.16, "wool2", .10) + puck(1.18, .20, 1.32, "scoop", .10))
    at(cone, X - .72, -2.9, 0, 0, (996, 1104))
    cherry = build_boxes("Cherry", [((0, .62, 0), (.66, .22, .66), "wool2", .10, None), ((0, .80, 0), (.42, .20, .42), "wool2", .08, None), ((0, .98, 0), (.22, .22, .22), "red", .07, None)])
    hold(cherry, milo, "Head", (0, 0, 0), (0, 0, 0), 1042, 1104)
    r = random.Random(12)
    for k in range(40):
        o = build_boxes("Drop", [((0, 0, 0), (.06, .06, .18), r.choice(("yellow", "roof_blue", "green", "red", "petal")), .01, None)])
        f, a, q = 1044 + r.randint(0, 34), r.uniform(0, 6.28), r.uniform(.5, .95)
        x, y = X - .72 + q * math.cos(a), -2.9 + q * math.sin(a)
        keyvec(o, "location", [(f, (x, y, 5.2), "QUAD"), (f + 11, (x, y, 1.28 if q < .6 else .04), C)])
        keys(o, "rotation_euler", 0, [(f, r.uniform(-7, 7), L), (f + 11, math.pi / 2, C)])
        keys(o, "rotation_euler", 2, [(f, 0, L), (f + 11, r.uniform(0, 3), C)])
        show(o, f, 1104)
    # employee of the month
    X = STAFF
    dress = [((0, .28, .15), (.52, .66, .03), "white", .01, None), ((0, -.16, .16), (.56, .34, .03), "white", .01, None), ((0, .06, .18), (.30, .16, .02), "red", .01, None)]
    hold(build_boxes("Apron", dress), milo, "Torso", (0, 0, 0), (0, 0, 0), 1104, 1440)
    chef = [((0, .56, 0), (.50, .16, .50), "white", .03, None), ((0, .76, 0), (.62, .28, .60), "wool2", .10, None)]
    hold(build_boxes("Hat", chef), milo, "Head", (0, 0, 0), (0, 0, 0), 1104, 1440)
    hold(build_boxes("Medal", [((0, .42, .19), (.10, .20, .03), "red", .01, None), ((0, .28, .21), (.22, .22, .04), "gold", .05, None)]), milo, "Torso", (0, 0, 0), (0, 0, 0), 1104, 1176)
    food("burger", 1104, 1176, [(1104, (X + .95, -1.9, 0), C)], s=.80, yaw=-12, arms=[(1104 + j * 5, (40, 95)[j % 2]) for j in range(8)] + [(1146, 20)], armr=[(1104 + j * 5, (40, 95)[j % 2]) for j in range(8)] + [(1146, 20)], nod=((1104, 0), (1144, 0), (1150, 8)))
    for k in range(34):
        o = build_boxes("Drop", [((0, 0, 0), (.13, .02, .13), r.choice(("yellow", "roof_blue", "green", "red", "petal")), .005, None)])
        f, x, y = 1098 + r.randint(0, 30), X + r.uniform(-2, 2), r.uniform(-3.4, -.6)
        keyvec(o, "location", [(f, (x, y, 4.8), L), (f + 46, (x + r.uniform(-.4, .4), y, .03), C)])
        for q in (0, 1):
            keys(o, "rotation_euler", q, [(f, 0, L), (f + 46, math.pi * r.randint(2, 5), C)])
        show(o, 1104, 1176)
    # the kitchen is closed
    X = REST
    food("broccoli", 1176, 1272, [(1176, (X + .72, -1.9, 0), C)], mood="angry", s=1.02, yaw=((1176, -20), (1226, -20), (1262, -30)), arms=((1176, 20), (1226, 20), (1232, 78), (1240, 66), (1246, 78)), nod=((1176, 0), (1228, 0), (1234, 10)))
    # he does cardio
    X = STREET
    shops = bpy.data.objects["Street_shops"]
    keyvec(shops, "location", [(1272, (X - 12, 0, 0), L), (1374, (X + 13, 0, 0), C), (1375, (X + 8, 0, 0), L), (1440, (X + 3, 0, 0), C)])
    food("broccoli_run", 1272, 1374, [(1272, (X + 4.6, -2.0, 0), C), (1298, (X + 4.6, -2.0, 0), "SINE"), (1322, (X + .85, -2.0, 0), C)], mood="angry", s=1.0, walk=((1272, 1374),), yaw=-28, arms=[(1272 + j * 5, (25, 75)[j % 2]) for j in range(21)], armr=[(1272 + j * 5, (75, 25)[j % 2]) for j in range(21)])
    # leftovers
    food("broccoli_run", 1374, 1440, [(1374, (X + .80, -2.0, 0), C)], mood="angry", s=1.0, walk=((1374, 1440),), yaw=8, arms=((1374, 80),), armr=((1374, 20),))
    togo = build_boxes("Takeout", [((0, y, .42), (1.10, .05, .84), "white", .02, None) for y in (-.80, .52)] + [((s * .53, -.14, .42), (.05, 1.32, .84), "white", .02, None) for s in (-1, 1)] + [((0, -.14, .03), (1.1, 1.3, .06), "white", .02, None), ((0, -.84, .42), (.46, .03, .40), "red", .03, None), ((0, -.86, .42), (.22, .02, .18), "white", .02, None)]
                       + [((s * .60, .1, 1.15), (.05, .05, 1.5), "metal", .01, None) for s in (-1, 1)] + [((0, .1, 1.90), (1.25, .06, .06), "metal", .01, None)])
    keyvec(togo, "location", [(f, (X - .78, -2.5, .62 + .10 * (i % 2)), "SINE") for i, f in enumerate(range(1374, 1441, 6))])
    show(togo, 1374, 1440)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (REST, SUSHI, CINEMA, DINING, DRIVE, CAFE, MARKET, PORCH, TRUCK, STAFF, STREET)]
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
                fc = keys(ob, "location", a, [(0, p[a], "LINEAR"), (SHORT, p[a] + r.uniform(-1.5, 1.5) * (.3 if a == 2 else 1), "LINEAR")])
                m = fc.modifiers.new("NOISE")
                m.scale, m.strength, m.phase = r.uniform(26, 48), .7, r.random() * 100


# ------------------------------------------------------------------------------------------------------- cameras
# start, camera A>B, target A>B, lens, f-stop, focus (actor or point), faces to protect ("name" or "name@first-last"),
# optional stops on the way (frame, camera, target) and (from, to, amount) shakes
def S(f, X, y=-7.0, z=1.9, push=.5, ty=-1.8, tz=1.8, lens=28, fs=6.3, focus="milo", who=("milo",), dx=0.0, **k):
    """The usual shot: from the front, slowly closer."""
    return dict(f=f, cam=((X + dx, y, z), (X + dx, y + push, z)), at=((X + dx, ty, tz), (X + dx, ty, tz)), lens=lens, fs=fs, focus=focus, who=who, **k)


SHOTS = [
    S(0, REST, -8.3, 2.0, .4, -2.4, 1.9, fs=10, shake=((0, 12, .14),), fill=1.2),
    S(66, REST, -7.4, 2.0, .4, -2.4, 1.9, dx=-.1, fs=10, fill=1.2),
    S(120, SUSHI, -7.8, 2.0, .3, -2.2, 1.85, fs=10, focus="t1", who=("t1",)),
    S(186, DRIVE, -9.2, 1.9, .3, -2.6, 1.85, fs=11, focus="jax", who=("jax@212-236",)),
    S(252, CAFE, -8.0, 2.0, .5, -2.4, 1.85, fs=10, focus="grandma", who=("grandma",)),
    S(306, CINEMA, -7.2, 1.9, .5, -2.4, 1.7, fs=9),
    S(372, REST, -8.6, 1.9, .5, -2.6, 1.8, fs=9),
    S(426, REST, -8.6, 1.9, .5, -2.4, 1.85, fs=10),
    S(480, REST, -8.6, 1.9, .3, -2.4, 1.9, fs=10, shake=((492, 526, .12),)),
    S(540, DINING, -5.9, 1.4, .3, -2.4, 1.25, fs=8, who=("kid",), focus="kid"),
    dict(f=582, cam=((REST, -7.4, 1.5), (REST, -5.9, 1.5)), at=((REST + .1, -2, 2.1), (REST + .1, -2, 1.9)), lens=28, fs=9, focus=(REST, -2.8, 1.6), who=(), fill=1.0),
    S(618, REST, -8.6, 1.9, .3, -2.6, 1.9, fs=10),
    S(660, REST, -8.3, 2.0, .2, -2.4, 1.9, fs=10, who=("milo@660-712",), shake=((727, 736, .10),), fill=1.2),
    # the extra scenes of the TikTok version
    S(744, MARKET, -8.2, 1.9, .5, -2.4, 1.85, fs=10),
    S(852, PORCH, -7.4, 1.9, .3, -1.4, 1.75, fs=9, who=("milo@880-924",)),
    S(924, PORCH, -7.6, 1.9, .6, -2.0, 1.75, fs=9),
    S(996, TRUCK, -8.8, 1.9, .4, -2.4, 2.0, fs=10),
    S(1104, STAFF, -8.0, 1.9, .5, -2.0, 2.10, fs=10),
    S(1176, REST, -8.0, 1.8, .6, -2.4, 1.85, fs=10),
    S(1272, STREET, -8.4, 1.8, .4, -2.4, 1.85, fs=10, shake=((1300, 1374, .07),)),
    S(1374, STREET, -8.0, 1.9, .3, -2.4, 1.85, fs=10),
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
    mp4_settings(sc, out / "in_this_town_food_orders_you.mp4")       # for Render Animation in the Blender window


def encode(args, out, frames):
    """PNG frames (and the voiceover, if given) to MP4, with Blender's own encoder."""
    sc = bpy.data.scenes.new("Encode")
    sc.render.resolution_x = int(1080 * args.scale / 100) // 2 * 2
    sc.render.resolution_y = int(1920 * args.scale / 100) // 2 * 2
    sc.render.resolution_percentage = 100
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 0, len(frames) - 1
    sc.view_settings.view_transform = "Standard"                # AgX is already in the PNGs
    seq = sc.sequence_editor_create().sequences
    strip = seq.new_image("frames", str(frames[0]), 1, 0, fit_method="FIT")
    for f in frames[1:]:
        strip.elements.append(f.name)
    mp4 = out / f"in_this_town_food_orders_you_{args.version}.mp4"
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
    build_sets()
    cast = cast_and_animate()
    build_action_props(cast)
    build_tiktok_props(cast)
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_food_orders_you.blend"))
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
    if args.part:
        print("Part rendered. Run without --start and --end to make the MP4.")
        return
    order = ((0, SHORT),) if args.version == "shorts" else TIKTOK
    encode(args, out, [folder / f"f_{f:04d}.png" for a, b in order for f in range(a, b)])


if __name__ == "__main__":
    main()
