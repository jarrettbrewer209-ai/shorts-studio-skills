"""In This Town: "Your alarm comes to get you" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, twelve places in one city).

One script, two videos: 32.5 s for YouTube Shorts and 60 s for TikTok (the same story with eight more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_snooze.py -- --version tiktok --out renders
    blender -b -P in_this_town_snooze.py -- --version shorts --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again. Both versions share the frames: the second one is almost free.
OTHER USES
    ... -- --preview 40 500              still frames only (numbers of the timeline in Blender, see TIKTOK below)
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation.

VOICEOVER, TIKTOK (lines with * are only in this version; no music, no captions)
    00.00-02.60  In this town, if you hit snooze, your alarm comes to get you.
    02.80-04.80  I hit it once. It followed me to work.
    05.05-07.10  Dave hit it twice. His brought a friend.
    07.30-09.80  Grandma never hits snooze. Her alarm is scared of HER.
    10.05-12.60  Jax hit it nine times. Jax lives on a boat now.
    12.80-15.80  * I tried airplane mode. It got on the plane.
    16.05-19.80  * I went on a date. It told her I wake up at noon.
    20.05-23.20  * I hid in the library. Not my best idea.
    23.55-26.50  * I climbed a mountain. It was already up there.
    26.80-29.30  So I got smart. I took the batteries out.
    29.55-31.30  Best sleep of my life.
    31.55-33.80  But then... the sun didn't come up.
    34.05-37.50  * It was dark for three days. The rooster quit his job.
    37.80-40.80  * At noon, I saw a vampire jogging.
    41.05-43.80  * Dave tried to be the sun. He had a flashlight.
    44.05-46.60  Turns out, the alarms were never for us. They were for HIM.
    46.80-48.80  So the whole town yelled: "WAKE UP!"
    49.05-51.30  And the sun goes, "...Five more minutes."
    51.55-53.30  The sun. Hit. Snooze.
    53.55-56.80  * So every alarm in town started walking.
    57.05-59.80  And you know what happens when you hit snooze.

VOICEOVER, SHORTS
    00.00-02.60  In this town, if you hit snooze, your alarm comes to get you.
    02.80-04.80  I hit it once. It followed me to work.
    05.05-07.10  Dave hit it twice. His brought a friend.
    07.30-09.80  Grandma never hits snooze. Her alarm is scared of HER.
    10.05-12.60  Jax hit it nine times. Jax lives on a boat now.
    12.80-15.30  So I got smart. I took the batteries out.
    15.55-17.30  Best sleep of my life.
    17.55-19.80  But then... the sun didn't come up.
    20.05-22.60  Turns out, the alarms were never for us. They were for HIM.
    22.80-24.80  So the whole town yelled: "WAKE UP!"
    25.05-27.30  And the sun goes, "...Five more minutes."
    27.55-29.30  The sun. Hit. Snooze.
    29.55-32.30  And you know what happens when you hit snooze.
  The last frame leads straight back into the first one.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 780, 1440         # frames 0..779 are the Shorts version (32.5 s), 780..1439 are the extra TikTok scenes
TIKTOK = ((0, 306), (780, 1116), (306, 480), (1116, 1356), (480, 708), (1356, 1440), (708, 780))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_snooze.py", description="Build and render the short.")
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
    for name, c in (("night", "18204a"), ("sunoff", "e0a436"), ("sunon", "ffd23c"), ("sunlid", "c4862a"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "water": (.05, .12, 0), "star": (3.0, .5, 0), "night": (.35, 1, 0), "sunoff": (.22, .6, 0), "sunlid": (.15, .6, 0), "sunon": (.8, .5, 0), "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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
BED, OFFICE, GYM, KITCHEN, HARBOR, NIGHT = 200, 280, 360, 440, 800, 2400
LIBRARY, PLANE, DATE, MOUNTAIN, STREET, ROAD = 120, 520, 600, 1200, 2490, 2310                # only in the TikTok version


def room(p, X, wall, floor, up="brickred", w=13.0, h=3.4):
    """A dollhouse room: back wall at y = 0, floor, and the house above it."""
    p += [((X, .15, h / 2), (w, .3, h), wall, .01, None), ((X, -5, -.1), (w, 10.6, .2), floor, .01, None), ((X, -.05, h + .15), (w, .7, .3), "spruce", .03, None), ((X, .15, h + 3.8), (w, .3, 7), up, .01, None), ((X, -.03, .1), (w, .08, .2), "white", .01, None)]
    p += [((X - 5 + k * 2.5, -.02, h + 2.0 + j * 2.6), (1.3, .1, 1.6), "glass", .02, "fit") for k in range(5) for j in range(2)]


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 31, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location, ob.scale = (HARBOR - 4, 120, -1), (1.5, 1.5, 1.5)
    o2 = bpy.data.objects.new("Skyline2", ob.data)
    bpy.context.scene.collection.objects.link(o2)
    o2.location, o2.scale = (NIGHT + 2, 21, -13), (.62, .62, .62)


def build_sets():
    b, p = [], []
    # --- the bedroom
    X = BED
    room(p, X, "teal", "oak")
    p += [((X - 2.1, -.03, 2.3), (.9, .08, 1.1), "gold", .02, None), ((X - 2.1, -.08, 2.3), (.74, .04, .94), "kidtop", .01, None), ((X - 2.1, -.11, 2.15), (.74, .03, .5), "grass_top", .01, None)]
    p += [((X + .2, -2.6, .012), (4.6, 3.2, .03), "cream", .01, None), ((X + 2.35, -.55, .45), (.8, .7, .9), "spruce", .03, None), ((X + 2.35, -.55, 1.15), (.12, .12, .5), "gold", .01, None), ((X + 2.35, -.55, 1.5), (.5, .5, .4), "lantern", .04, None)]
    x, y = X - .78, -2.0
    p += [((x, y - .55, .22), (1.45, 2.3, .30), "spruce", .03, None), ((x, y - .55, .46), (1.36, 2.2, .24), "white", .06, None), ((x, y + .62, .75), (1.5, .16, 1.3), "spruce", .04, None), ((x, y + .32, .66), (.95, .42, .20), "wool2", .07, None)]
    p += [((x, y - 1.05, .60), (1.46, 1.35, .16), "roof_blue", .05, None), ((x, y - .42, .64), (1.47, .22, .16), "petal", .04, None)]
    # --- the office
    X = OFFICE
    room(p, X, "cream", "concrete", up="bluestone")
    p += [((X + x, -.6, .75), (.10, 1.3, 1.5), "bluestone", .02, None) for x in (-2.6, 2.6)] + [((X, -.04, 2.35), (2.2, .08, 1.1), "white", .02, None), ((X, -.02, 2.35), (2.36, .08, 1.26), "metalb", .02, None)]
    p += [((X - .8 + k * .32, -.10, 1.95 + h / 2), (.22, .04, h), c, .01, None) for k, (h, c) in enumerate(((.7, "green"), (.55, "green"), (.42, "yellow"), (.3, "hoodie"), (.16, "red"), (.08, "red")))]       # the numbers are not good
    p += [((X - .55, -2.75, .72), (2.1, .85, .10), "oak", .02, None)] + [((X - .55 + s * .95, -2.75, .35), (.10, .75, .7), "metalb", .01, None) for s in (-1, 1)]
    p += [((X - 1.2, -2.85, .80), (.34, .26, .04), "black", .01, None), ((X - 1.2, -2.85, .93), (.08, .08, .2), "black", .01, None), ((X - 1.2, -2.88, 1.18), (.74, .08, .48), "black", .02, None), ((X + .28, -2.85, .86), (.2, .2, .22), "red", .03, None), ((X - .5, -2.95, .79), (.5, .2, .04), "white", .01, None)]
    p += [((X + 2.1, -.5, .3), (.5, .5, .6), "cream", .03, None), ((X + 2.1, -.5, .95), (.5, .5, .8), "leaves", .06, None)]
    p += [((X + k * 2.2, -1.8, 3.3), (1.3, .5, .08), "lantern", .01, None) for k in (-1, 0, 1)]
    # --- the gym
    X = GYM
    room(p, X, "brickred", "metalb", up="stone")
    p += [((X, -.03, 1.7), (7, .08, 1.9), "glass2", .02, None), ((X, -.02, 1.7), (7.2, .08, 2.1), "metal", .02, None)]
    p += [((X + x, -.5, .8), (1.7, .5, .1), "metal", .02, None) for x in (-2.6, 2.6)] + [((X + x + k * .5, -.5, .98), (.16, .4, .26), ("red", "roof_blue", "green")[k + 1], .03, None) for x in (-2.6, 2.6) for k in (-1, 0, 1)]
    p += [((X, -2.45, .14), (1.15, 2.3, .28), "metalb", .04, None), ((X, -2.45, .29), (.86, 2.2, .04), "black", .01, None)] + [((X + s * .55, -1.6, .8), (.09, .09, 1.2), "metal", .02, None) for s in (-1, 1)] + [((X + s * .55, -2.0, 1.25), (.09, .9, .09), "red", .02, None) for s in (-1, 1)]
    # --- grandma's kitchen
    X = KITCHEN
    room(p, X, "petal", "checker", up="creamstone")
    p += [((X, -.45, .5), (9, .8, 1.0), "white", .03, None), ((X, -.48, 1.04), (9.1, .9, .1), "oak", .02, None)] + [((X - 3.6 + k * .9, -.87, .5), (.8, .05, .8), "roof_green", .03, None) for k in range(9)] + [((X - 3.6 + k * .9, -.91, .8), (.2, .05, .05), "gold", .01, None) for k in range(9)]
    p += [((X + x, -.22, 2.55), (1.6, .45, .9), "roof_green", .03, None) for x in (-2.0, 2.0)] + [((X, -.03, 2.35), (1.3, .1, 1.1), "glass", .02, "fit")]
    p += [((X - 1.5, -.5, 1.16), (.5, .45, .14), "bread", .05, None), ((X - 1.5, -.5, 1.30), (.42, .38, .14), "petal", .04, None), ((X + .5, -.5, 1.25), (.4, .4, .32), "red", .05, None), ((X + .5, -.5, 1.44), (.12, .12, .08), "black", .02, None), ((X + 1.5, -.5, 1.2), (.7, .4, .24), "metal", .04, None)]
    # --- the harbour
    X = HARBOR
    p += [((X, 40, -.45), (240, 120, .5), "water", .01, None)]
    r = random.Random(8)
    p += [((X + r.uniform(-9, 9), y, -.19), (r.uniform(.5, 1.6), .10, .03), "cloud", .005, None) for y in [r.uniform(-4.5, 26) for _ in range(54)]]
    p += [((X + k * .52 - 5.7, 5.2, .55), (.48, 4.2, .16), "oak", .02, None) for k in range(23)] + [((X + x, y, 0), (.3, .3, 1.5), "log", .03, None) for x in (-5, -2.5, 0, 2.5, 5) for y in (3.3, 6.8)]
    for k in range(7):                                      # the lighthouse
        w = 2.6 - k * .17
        p.append(((X + 4.2, 17, .6 + k * 1.3), (w, w, 1.3), "red" if k % 2 else "white", .04, None))
    p += [((X + 4.2, 17, 9.7), (2.2, 2.2, .2), "black", .03, None), ((X + 4.2, 17, 10.4), (1.2, 1.2, 1.2), "lantern", .04, None), ((X + 4.2, 17, 11.2), (1.7, 1.7, .5), "red", .06, None), ((X + 4.2, 17, -.1), (6, 5, 1.0), "cobble", .1, None)]
    # --- a roof, when it should have been morning
    X = NIGHT
    p += [((X, 62, 40), (300, 1, 260), "night", .01, None), ((X, -5.5, -.1), (24, 19, .2), "concrete", .01, None), ((X, 3.4, .45), (24, .4, .9), "brickred", .03, None), ((X, 3.4, .95), (24.2, .6, .12), "white", .02, None)]
    r = random.Random(9)
    for _ in range(170):
        s = r.uniform(.14, .42)
        p.append(((X + r.uniform(-40, 40), 61, r.uniform(2, 80)), (s, .05, s), "star", .005, None))
    p += [((X - 2.6, 2.2, .5), (1.0, 1.0, 1.0), "metal", .04, None), ((X - 2.6, 1.68, .5), (.7, .05, .7), "black", .02, None), ((X + 2.8, 2.6, 1.1), (.1, .1, 2.2), "metalb", .01, None)] + [((X + 2.8, 2.6, 1.5 + k * .3), (1.1 - k * .25, .06, .06), "metalb", .01, None) for k in range(3)]
    p += [((X + s * 1.9, 3.3, 1.3), (.3, .3, .5), "lantern", .03, None) for s in (-1, 1)]
    build_boxes("Sets_props", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(21)
    # --- the plane
    X = PLANE
    p += [((X, .15, 1.7), (14, .3, 3.4), "white", .01, None), ((X, -5, -.1), (14, 10.6, .2), "navy", .01, None), ((X, -.5, 3.15), (14, 1.4, .9), "cream", .10, None), ((X, .15, 5.5), (14, .3, 5), "white", .01, None), ((X, -1.0, 3.66), (14, .3, .10), "lantern", .02, None), ((X, -.02, .35), (14, .08, .7), "roof_blue", .02, None)]
    p += [((X + k * 1.45, -.04, 1.95), (.74, .10, .98), "metal", .12, None) for k in range(-4, 5)] + [((X + k * 1.45, -.08, 1.95), (.54, .08, .78), "kidtop", .10, None) for k in range(-4, 5)] + [((X + k * 1.45 + .1, -.13, 1.78), (.30, .03, .14), "white", .03, None) for k in range(-4, 5)]
    p += [((X + k * 1.45 - .7, -1.22, 3.15), (.05, .05, .7), "metal", .01, None) for k in range(-4, 5)]
    for k in range(-2, 3):
        x, w = X - .75 + k * 1.62, 1.34
        p += [((x, -2.2, .62), (w, 1.0, .36), "roof_blue", .06, None), ((x, -1.66, 1.35), (w, .28, 1.5), "roof_blue", .10, None), ((x, -1.80, 2.0), (w * .7, .10, .34), "white", .05, None), ((x, -2.2, .22), (w * .7, .6, .44), "metal", .03, None)] + [((x + q * w / 2, -2.2, .95), (.14, .95, .12), "metalb", .03, None) for q in (-1, 1)]
    # --- the date
    X = DATE
    room(p, X, "rose", "spruce", up="creamstone")
    p += [((X + x, -.04, 2.2), (1.5, .08, 1.7), "gold", .02, None) for x in (-2.2, 2.2)] + [((X + x, -.09, 2.2), (1.3, .05, 1.5), "navy", .01, None) for x in (-2.2, 2.2)] + [((X + x + r.uniform(-.55, .55), -.12, 2.2 + r.uniform(-.6, .6)), (.06, .03, .06), "star", .005, None) for x in (-2.2, 2.2) for _ in range(7)]
    p += [((X + q * .23, -.05, 2.75 + (.10 if abs(q) == 1 else 0)), (.24, .08, .34), "red", .02, None) for q in (-1, 0, 1)] + [((X, -.05, 2.50), (.34, .08, .22), "red", .02, None)] + [((X + x, -.3, 3.0), (.3, .3, .4), "lantern", .05, None) for x in (-1.1, 1.1)]
    p += [((X, -2.9, .40), (.24, .24, .8), "spruce", .02, None), ((X, -2.9, .82), (2.5, 1.15, .10), "white", .03, None), ((X, -2.9, .70), (2.54, 1.19, .24), "white", .03, None), ((X, -3.1, .96), (.12, .12, .20), "gold", .02, None), ((X, -3.1, 1.12), (.08, .08, .14), "white", .01, None), ((X, -3.1, 1.24), (.07, .07, .11), "lantern", .02, None)]
    p += [((X + s * .82, -3.0, .89), (.5, .45, .04), "wool2", .01, None) for s in (-1, 1)] + [((X + s * .82, -3.0, .95), (.26, .22, .10), "bread", .04, None) for s in (-1, 1)] + [((X + s * 1.32, -2.35, .45), (.7, .7, .12), "red", .03, None) for s in (-1, 1)]
    # --- the library
    X = LIBRARY
    p += [((X, .15, 4), (14, .3, 8), "spruce", .01, None), ((X, -5, -.1), (14, 10.6, .2), "oak", .01, None), ((X, -2.9, .012), (5.2, 3.4, .03), "roof_green", .01, None)]
    for lv in range(7):
        p += [((X, -.25, .30 + lv * .92), (13.6, .62, .09), "oak", .02, None)]
        x = X - 6.4
        while x < X + 6.4:
            w, h = r.uniform(.12, .26), r.uniform(.46, .74)
            if r.random() < .93:
                p.append(((x + w / 2, -.28, .35 + lv * .92 + h / 2), (w * .92, .44, h), r.choice(("red", "roof_blue", "green", "yellow", "lilac", "petal", "cream", "bluestone", "gold")), .015, None))
            x += w
    p += [((X + x, -.3, 3.2), (.14, .7, 6.4), "oak", .02, None) for x in (-6, -3.6, -1.2, 1.2, 3.6, 6)] + [((X - .45, -3.3, .72), (1.7, .8, .10), "spruce", .02, None)] + [((X - .45 + s * .72, -3.3, .35), (.12, .6, .7), "spruce", .02, None) for s in (-1, 1)]
    # --- the very top of a mountain
    X = MOUNTAIN
    p += [((X, 60, -9), (400, 240, 1), "cloud", .01, None)]
    for x, y, w, h in ((-20, 46, 26, 22), (16, 40, 22, 19), (38, 60, 34, 32), (-44, 66, 36, 30), (0, 78, 30, 27)):
        n = 11
        p += [((X + x + r.uniform(-.4, .4), y, -10 + h * (k + .5) / n), (w * (1 - k / n), w * (1 - k / n), h / n * 1.02), "white" if k > 6 else "stone", .10, None) for k in range(n)]
    for k in range(9):
        w = 5.2 + k * 1.1
        p.append(((X + .3 + r.uniform(-.2, .2), -1.6 + r.uniform(-.2, .2), -.45 - k * .9), (w, w * .8, .92), "wool2" if k < 1 else "stone", .10, None))
        p += [((X + .3 + r.uniform(-.5, .5) * w, -1.6 - w * .4 + r.uniform(-.1, .1), -.10 - k * .9 + r.uniform(-.07, .07)), (r.uniform(.5, 1.2), r.uniform(.4, .6), .3), "wool2", .10, None) for _ in range(4)]
    p += [((X + 1.75, -1.0, 2.1), (.08, .08, 4.4), "metal", .01, None)]
    # --- a street that should be bright by now
    for X in (STREET, ROAD):
        p += [((X, 62, 40), (80, 1, 260), "night", .01, None), ((X, 20, -.1), (80, 80, .2), "asphalt", .01, None)] + [((X + r.uniform(-38, 38), 61, r.uniform(2, 80)), (q, .05, q), "star", .005, None) for q in [r.uniform(.14, .42) for _ in range(150)]]
    X = STREET
    p += [((X, .6, .08), (60, 4.2, .16), "concrete", .02, None)]
    for k in range(-4, 5):
        x, m, d = X + k * 4.6, ("brickred", "bluestone", "creamstone")[k % 3], ("roof_green", "red", "roof_blue", "yellow")[k % 4]
        p += [((x, 3.6, 3.6), (4.5, 3, 7.2), m, .03, None), ((x + 1.3, 2.06, 1.2), (1.05, .1, 2.2), d, .03, None), ((x + 1.3, 1.7, 2.6), (1.5, .8, .12), d, .03, None)] + [((x + q, 2.06, z), (1.1, .1, 1.3), "lantern" if (k * 3 + int(q * 2) + int(z)) % 4 == 0 else "glassd", .02, None) for q, z in ((-1.0, 1.6), (-1.2, 4.2), (1.2, 4.2), (-1.2, 6.2), (1.2, 6.2))]
    p += [((X - 2.05, -.9, 1.6), (.12, .12, 3.2), "black", .02, None), ((X - 2.05, -.9, 3.35), (.40, .40, .50), "lantern", .05, None)]
    p += [((X + .1, 1.4, 1.7), (.16, .16, 3.4), "black", .02, None)] + [((X + .1 + c[0], 1.3 + c[1], 3.7 + c[2]), d, m, v, u) for c, d, m, v, u in disc(.62, .1, 0, .3, "black") + disc(.52, .1, -.14, .08, "white", bev=.004)] + [((X + .1, 1.08, 3.88), (.07, .04, .36), "black", .005, None), ((X + .1, 1.06, 3.82), (.10, .04, .24), "red", .005, None)]                          # twelve o'clock
    X = ROAD
    for s in (-1, 1):
        p += [((X + s * 5.4, 20, .08), (3, 80, .16), "concrete", .02, None)]
        for k in range(7):
            m = ("brickred", "bluestone", "creamstone", "stone")[(k + (s > 0)) % 4]
            h, y = 7 + (k * 5 + (s > 0) * 3) % 7, k * 6.2
            p += [((X + s * 8.6, y, h / 2), (4.4, 6, h), m, .03, None)] + [((X + s * 6.36, y + q, z), (.1, 1.3, 1.4), "lantern" if (k + int(z) + (q > 0)) % 3 == 0 else "glassd", .02, None) for q in (-1.5, 1.5) for z in (1.8, 4.4, 6.6) if z < h - .8]
            p += [((X + s * 4.3, y + 2, 1.7), (.12, .12, 3.4), "black", .02, None), ((X + s * 4.3, y + 2, 3.5), (.4, .4, .5), "lantern", .05, None)]
    p += [((X, -6 + k * 3.4, .012), (.2, 1.6, .02), "white", .005, None) for k in range(15)]
    build_boxes("Sets_tiktok", p, jitter=.04)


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
         (("milo", MILO, 1), ("jax", JAX, 1), ("baker", BAKER, 1.02), ("grandma", GRANDMA, .84))}
    look = dict(MILO, top="4f86c2", trim="4f86c2", hair="a5672f", brow="a5672f", hood=0, pocket=0, beard=0, frames=None, quiff=1, legs="6b5a48", shoe="2a2622")
    c["t1"] = Actor("Minecraft_Rig_Dave", look, (0, 25, -60), 0, .99)
    c["girl"] = Actor("Minecraft_Rig_Girl", GIRL, (0, 25, -60), 0, .95)
    c["vampire"] = Actor("Minecraft_Rig_Vampire", dict(MILO, skin="cfd6de", top="22242c", trim="a8252f", hair="14161c", brow="14161c", hood=0, pocket=0, beard=0, frames=None, legs="2a2d36", shoe="ffffff"), (0, 25, -60), 0, 1)
    milo, jax, baker, grandma, dave, girl, vampire = c.values()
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

    # 1 | 0-66 | "In this town, if you hit snooze, your alarm comes to get you."
    cut(0, milo)
    place(milo, 0, BED - .85, -2.9, .30, 6, legL=86, legR=86, armL=40, armR=40, outL=20, outR=20, eyes=1.8, brow=1.7, mouth=1.4)
    milo.to(0, 6, "QUAD", z=1.35, armL=160, armR=160, outL=-34, outR=-34, mouth=1.8, legL=30, legR=50, x=BED - .95)
    milo.to(6, 12, "QUAD", z=.68, legL=0, legR=0)
    milo.to(13, 17, turn=52, lean=-10, armL=60, armR=60, outL=50, outR=50)      # oh no
    milo.shake(18, 44, "side", 5)
    milo.to(46, 50, turn=0, lean=0, eyes=1.2, brow=1.0, mouth=.25, mouthw=1.6, armL=20, armR=20, outL=10, outR=10)

    # 2 | 66-120 | "I hit it once. It followed me to work."
    cut(66, milo)
    place(milo, 66, OFFICE - .55, -2.0, 0, 0, armL=70, armR=70, outL=-8, outR=-8, eyes=.7, brow=0, mouth=.2, mouthw=1.4, nod=6)
    wave(milo, 67, 83, "armL", 60, 76, 3)
    wave(milo, 68, 84, "armR", 76, 60, 3)
    milo.to(86, 90, turn=44, nod=-8, eyes=1.5, brow=1.5, mouth=.5, mouthw=.8)
    milo.to(100, 104, turn=0, nod=0, eyes=1.7, brow=1.7, mouth=.2, mouthw=1.8)                                          # act normal

    # 3 | 120-174 | "Dave hit it twice. His brought a friend."
    cut(120, dave)
    place(dave, 120, GYM, -2.6, .31, 0, eyes=1.7, brow=1.5, mouth=1.4, lean=8)
    for i, f in enumerate(range(120, 174, 4)):
        s = (-1) ** i
        dave.to(f, f + 4, "SINE", legL=46 * s, legR=-46 * s, armL=-56 * s, armR=56 * s, z=.31 + .07 * (i % 2))
    dave.to(136, 140, turn=40)
    dave.to(148, 152, turn=-40, mouth=1.8)
    dave.to(160, 164, turn=0)

    # 4 | 174-240 | "Grandma never hits snooze. Her alarm is scared of HER."
    cut(174, grandma)
    place(grandma, 174, KITCHEN - .75, -2.6, 0, 26, armL=40, outL=0, eyes=.6, brow=-.2, angry=14, mouth=.2, mouthw=1.6)
    wave(grandma, 178, 194, "armL", 30, 60, 4)
    grandma.to(196, 201, "QUART", armL=124, x=KITCHEN - .55, y=-2.75, lean=10, mouth=1.4, mouthw=1.4, eyes=.9)          # boo
    grandma.to(214, 220, yaw=2, armL=60, lean=0, mouth=.4, mouthw=2.0, angry=0, eyes=.7)

    # 5 | 240-306 | "Jax hit it nine times. Jax lives on a boat now."
    cut(240, jax)
    place(jax, 240, HARBOR - .15, -2.1, -.05, 8, armR=60, outR=20, armL=20, eyes=1.3, brow=1.0, mouth=.6, mouthw=1.5)
    for j in range(7):
        jax.to(240 + j * 11 if j else 241, 240 + (j + 1) * 11 - (j == 6) * 12, "SINE", z=-.05 + .07 * (-1) ** (j + 1), side=3 * (-1) ** j)
    wave(jax, 242, 266, "armR", 40, 74, 8)
    jax.to(268, 272, turn=46, eyes=1.7, brow=1.6, mouth=.9, mouthw=1.0)
    jax.to(284, 288, turn=-4, eyes=1.0, brow=.1, mouth=.2, mouthw=1.5)

    # 6 | 306-372 | "So I got smart. I took the batteries out."
    cut(306, milo)
    place(milo, 306, BED - .30, -4.0, 0, 0, turn=44, armL=70, outL=-26, armR=20, eyes=.7, brow=-.1, angry=10, mouth=.3, mouthw=1.5)
    wave(milo, 307, 323, "outL", -34, -20, 4)
    milo.to(323, 327, "QUART", turn=0, armL=128, armR=128, outL=-40, outR=-40, angry=0, eyes=1.3, brow=1.2, mouth=1.5, mouthw=1.5)                # got them
    milo.to(340, 344, eyes=.7, brow=.5, mouth=.6, mouthw=2.1, tilt=8)

    # 7 | 372-420 | "Best sleep of my life."
    cut(372, milo)
    place(milo, 372, BED - .78, -2.2, .30, 0, legL=88, legR=88, lean=-14, armL=60, armR=60, outL=-22, outR=-22, eyes=.08, brow=.6, mouth=.25, mouthw=2.0, tilt=10)
    milo.to(376, 392, "SINE", mouth=1.0, mouthw=.8, nod=-6)
    milo.to(392, 408, "SINE", mouth=.25, mouthw=2.0, nod=2)

    # 8 | 420-480 | "But then... the sun didn't come up."
    cut(420, milo)
    place(milo, 420, NIGHT - .35, -1.9, 0, 0, armL=150, armR=150, outL=-34, outR=-34, mouth=1.2, mouthw=1.2, eyes=.1, brow=.6)                     # stretching
    milo.to(432, 437, armL=10, armR=10, outL=8, outR=8, mouth=.5, mouthw=1.6, eyes=1.0)
    milo.to(442, 446, nod=-14, turn=30, eyes=1.5, brow=1.4, mouth=.3, mouthw=1.0)
    milo.to(456, 460, turn=-30)
    milo.to(468, 472, turn=0, nod=0, eyes=1.8, brow=1.7, mouth=.8, mouthw=.8)

    # 9 | 480-546 | "Turns out, the alarms were never for us. They were for HIM."
    cut(480, milo)
    place(milo, 480, NIGHT - .3, -3.4, 0, 172, nod=-12)
    milo.to(506, 511, armL=60, armR=60, outL=70, outR=70, lean=-8)

    # 10 | 546-600 | "So the whole town yelled: 'WAKE UP!'"
    crowd = ((milo, -.72, -2.6), (jax, .72, -2.5), (grandma, 0, -3.1), (baker, .02, -1.2), (dave, -1.35, -1.0))
    cut(546, *(a for a, _, _ in crowd))
    for i, (a, x, y) in enumerate(crowd):
        place(a, 546, NIGHT + x, y, 0, -x * 8, armL=100, armR=100, outL=-20, outR=-20, nod=-6, mouth=1.0, eyes=1.2, brow=.8, angry=8)
        wave(a, 548 + i, 562 + i, "z", 0, .12, 4)
        a.to(568, 571, "QUART", lean=12, mouth=2.0, mouthw=1.5, eyes=.5, armL=130, armR=130, outL=-10, outR=-10)
        a.shake(572, 596, "side", 3)

    # 11 | 600-660 | the sun: "...Five more minutes."
    cut(600)

    # 12 | 660-708 | "The sun. Hit. Snooze."
    cut(660, milo, jax, grandma)
    place(jax, 660, NIGHT + .95, -1.1, 0, -8, mouth=1.0, mouthw=.9, eyes=1.6, brow=1.4)
    place(grandma, 660, NIGHT - .98, -.9, 0, 10, mouth=.6, mouthw=.9, eyes=1.5, brow=1.3)
    place(milo, 660, NIGHT - .12, -2.3, 0, 0, eyes=1.4, brow=.8, mouth=.2, mouthw=1.4, armL=100, armR=100, outL=-20, outR=-20)
    milo.to(666, 676, "SINE", armL=5, armR=5, outL=5, outR=5)
    milo.to(682, 686, eyes=.8, brow=0)
    milo.to(692, 696, eyes=1.9, brow=1.8, mouth=.5, mouthw=.7)                                                          # wait

    # 13 | 708-780 | "And you know what happens when you hit snooze."  (and the next frame is frame 0 again)
    cut(708, *(a for a, _, _ in crowd))
    for i, (a, x, y) in enumerate(crowd):
        place(a, 708, NIGHT + x * 1.7, -3.6 + .5 * (i % 3), 0, 180 - x * 10, nod=-10)
        a.to(730 + i, 735 + i, "BACK", armL=150, armR=150, outL=-34, outR=-34, lean=-10)
        a.shake(738 + i, 776, "side", 4)
    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 780-858 | "I tried airplane mode. It got on the plane."
    cut(780, milo)
    X = PLANE
    place(milo, 780, X - .75, -2.5, .22, 0, legL=86, legR=86, armL=30, armR=30, outL=-16, outR=-16, eyes=.15, brow=.6, mouth=.3, mouthw=2.0, lean=-6)
    milo.to(800, 804, turn=44, eyes=1.5, brow=1.4, mouth=.7, mouthw=.9, lean=0)
    milo.to(824, 828, turn=0, eyes=1.9, brow=1.8, mouth=.2, mouthw=1.9)
    milo.to(838, 850, "SINE", z=.02, nod=6)                                      # lower
    # 858-954 | "I went on a date. It told her I wake up at noon."
    cut(858, milo, girl)
    X = DATE
    place(milo, 858, X - 1.10, -2.45, -.14, 16, legL=86, legR=86, armL=50, armR=60, outL=-20, outR=-20, turn=26, eyes=.8, brow=.7, mouth=.5, mouthw=2.0)
    place(girl, 858, X + 1.10, -2.45, -.10, -16, legL=86, legR=86, armL=50, armR=50, outL=-20, outR=-20, turn=-26, eyes=.8, brow=.6, mouth=.5, mouthw=2.0)
    milo.to(878, 883, "BACK", eyes=1.8, brow=1.7, mouth=1.2, mouthw=.9, armL=140, armR=140, outL=-38, outR=-38)
    girl.to(880, 885, "BACK", eyes=1.4, brow=1.2, mouth=.5, mouthw=.9, turn=10)
    girl.to(916, 920, turn=-40, eyes=.6, brow=-.2, angry=14, mouth=.5, mouthw=1.4)                    # noon?!
    milo.to(924, 928, turn=0, eyes=1.0, brow=.3, mouth=.2, mouthw=1.9, armL=30, armR=30, outL=0, outR=0)
    # 954-1038 | "I hid in the library. Not my best idea."
    cut(954, milo, girl)
    X = LIBRARY
    place(milo, 954, X - .45, -2.75, 0, 0, armL=70, armR=70, outL=-12, outR=-12, nod=10, eyes=.8, brow=.4, mouth=.2, mouthw=1.5)
    place(girl, 954, X - 1.35, -1.5, 0, 10, turn=0, eyes=.8, brow=.2, mouth=.2, mouthw=1.4)
    milo.to(975, 979, turn=46, nod=0, eyes=1.9, brow=1.8, mouth=1.2, mouthw=.9, armL=20, armR=20)
    girl.to(980, 984, turn=30, eyes=.6, brow=-.3, angry=18, mouth=.5, mouthw=.5, armR=140, outR=-34)          # shhh
    milo.to(990, 994, "BACK", armL=150, armR=150, outL=-26, outR=-26, mouth=.7, mouthw=1.8, eyes=.3)
    milo.to(1014, 1018, turn=0, eyes=1.0, brow=.2, mouth=.2, mouthw=1.8, armL=20, armR=20, outL=5, outR=5)
    # 1038-1116 | "I climbed a mountain. It was already up there."
    cut(1038, milo)
    X = MOUNTAIN
    place(milo, 1038, X - .80, -3.3, -1.25, 0, armL=150, armR=120, outL=-10, outR=-10, eyes=1.2, brow=.8, mouth=1.2, mouthw=1.0)
    for i, f in enumerate((1039, 1046, 1053)):
        milo.to(f, f + 6, "SINE", z=-1.25 + (i + 1) * .42, armL=(110, 160)[i % 2], armR=(160, 110)[i % 2])
    milo.to(1060, 1066, "BACK", armL=150, armR=150, outL=-36, outR=-36, mouth=1.4, mouthw=1.7, eyes=.8, brow=1.0)      # i made it
    milo.to(1078, 1082, turn=44, eyes=1.7, brow=1.6, mouth=.7, mouthw=.8)
    milo.to(1094, 1098, turn=0, armL=5, armR=5, outL=5, outR=5, eyes=.65, brow=-.2, mouth=.15, mouthw=1.8, lean=6)
    # 1116-1206 | "It was dark for three days. The rooster quit his job."
    cut(1116, milo)
    X = STREET
    place(milo, 1116, X - .72, -2.7, 0, 0, armR=84, outR=-26, nod=14, turn=-6, eyes=.9, brow=.5, mouth=.3, mouthw=1.2)
    milo.to(1134, 1138, turn=42, nod=0, eyes=1.5, brow=1.4, mouth=.7, mouthw=.9)
    milo.to(1174, 1178, armL=60, outL=40, mouth=1.0)
    milo.to(1188, 1192, turn=0, eyes=1.1, brow=.6, mouth=.2, mouthw=1.7, armL=5, outL=5)
    # 1206-1284 | "At noon, I saw a vampire jogging."
    cut(1206, milo, vampire)
    place(milo, 1206, X - .80, -3.0, 0, 0, turn=30, eyes=1.1, brow=.5, mouth=.3, mouthw=1.4)
    place(vampire, 1206, X + 3.2, -2.5, 0, -60, eyes=.8, brow=.6, mouth=.8, mouthw=1.9)
    for i, f in enumerate(range(1206, 1282, 4)):
        q = 1 if i % 2 else -1
        hello = 1234 <= f < 1262
        vampire.to(f, f + 4, "SINE" if f > 1226 else "LINEAR", x=X + max(.72, 3.2 - (i + 1) * .496), yaw=-60 if f < 1226 else -14, legL=46 * q, legR=-46 * q, z=.09 * (i % 2),
                   armL=30 - 50 * q, armR=150 if hello else 30 + 50 * q, outR=(-8, -40)[i % 2] if hello else 5)
    milo.to(1222, 1226, eyes=1.7, brow=1.6, mouth=.8, mouthw=.8)
    milo.to(1254, 1258, turn=0, eyes=1.8, brow=1.7, mouth=.2, mouthw=1.8)
    # 1284-1356 | "Dave tried to be the sun. He had a flashlight."
    cut(1284, milo, dave)
    place(milo, 1284, X - .75, -2.45, .16, 0, legL=88, legR=88, lean=-12, armL=30, armR=30, outL=20, outR=20, eyes=.7, brow=.6, mouth=.5, mouthw=2.1)
    place(dave, 1284, X + .80, -2.1, 1.93, 0, armR=84, outR=0, armL=150, outL=-34, turn=-20, eyes=1.0, brow=.9, mouth=1.2, mouthw=1.8)
    wave(dave, 1286, 1326, "outR", 4, 34, 8)
    dave.to(1334, 1338, armL=20, outL=5, mouth=.4, mouthw=1.5, turn=0, eyes=1.2)
    milo.to(1326, 1330, armR=130, outR=-10)
    milo.to(1340, 1344, turn=20, mouth=.3)
    # 1356-1440 | "So every alarm in town started walking."
    cut(1356)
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


CLOCKS = {}


def disc(R, step, y, d, mat, z0=0.0, bev=.02):
    n = int(2 * R / step)
    return [((0, y, z0 - R + step * (k + .5)), (2 * math.sqrt(max(.01, R * R - (-R + step * (k + .5)) ** 2)), d, step * 1.02), mat, bev, None) for k in range(n)]


def clock_meshes(mood, col, tie):
    """An alarm clock with a face and boots. Body origin = the middle of the dial, front = -Y, 2.4 m wide."""
    key = (mood, col, tie)
    if key not in CLOCKS:
        K, W = "black", "white"
        b = disc(1.2, .2, 0, .8, col, bev=.04) + disc(1.0, .2, -.42, .10, W, bev=.004)
        b += [((.87 * math.sin(k * math.pi / 6), -.49, .87 * math.cos(k * math.pi / 6)), (.13, .05, .13) if k % 3 == 0 else (.07, .05, .07), K, .01, None) for k in range(12)]
        for s in (-1, 1):
            if mood == "asleep":
                b += [((s * .34 + q * .13, -.50, .12 + .05 * abs(q)), (.14, .05, .08), K, .01, None) for q in (-1, 0, 1)]
            else:
                b += [((s * .33, -.48, .16), (.50, .05, .54), K, .02, None), ((s * .33, -.52, .16), (.42, .05, .46), W, .02, None), ((s * .25, -.56, .12), (.18, .05, .24) if mood == "angry" else (.11, .05, .14), K, .02, None)]
                b += [((s * (.13 + j * .13), -.57, (.40 + j * .08) if mood == "angry" else (.68 - j * .07)), (.15, .07, .13), K, .01, None) for j in range(4)]
            b += [((s * .60, 0, 1.12 + j * .13), (w, w, .14), "gold", .04, None) for j, w in enumerate((.80, .74, .60, .36))]
        if mood == "angry":
            b += [((0, -.49, -.42), (.80, .05, .34), K, .02, None)] + [((-.27 + k * .18, -.53, -.42 + z), (.15, .04, .12), W, .02, None) for k in range(4) for z in (-.09, .09)]
        else:
            b += [((0, -.49, -.42), (.34, .05, .34) if mood == "scared" else (.26, .05, .08), K, .03, None)]
        if tie:
            b += [((0, -.56, -.80), (.22, .08, .16), "red", .02, None), ((0, -.56, -1.08), (.26, .06, .46), "red", .03, None)]
        CLOCKS[key] = {"body": b, "hammer": [((0, 0, .22), (.09, .09, .44), "metalb", .01, None), ((0, 0, .44), (.40, .20, .18), "metalb", .04, None)],
                       "leg": [((0, 0, -.28), (.20, .20, .60), "metalb", .02, None), ((0, -.10, -.60), (.42, .66, .28), K, .07, None)],
                       "arm": [((0, 0, -.30), (.14, .14, .62), "metalb", .02, None), ((0, -.02, -.68), (.34, .34, .34), W, .08, None)]}
        for k, q in list(CLOCKS[key].items()):
            o = build_boxes("Clock_" + k, q)
            show(o, END + 9, END + 10)
            CLOCKS[key][k] = o.data
    return CLOCKS[key]


def clock(f0, f1, path, mood="angry", s=1.0, yaw=0.0, walk=(), ring=(), col="red", arms=((0, 25),), pitch=(), kick=None, tie=False):
    """One alarm clock for one shot. path = [(frame, (x, y, z), interpolation)], walk and ring = spans, arms = [(frame, degrees up)]."""
    m = clock_meshes(mood, col, tie)
    root = bpy.data.objects.new("Clock", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    root.rotation_euler = (0, 0, math.radians(yaw))
    if pitch:
        keys(root, "rotation_euler", 0, [(f, math.radians(a), i) for f, a, i in pitch])

    def part(k, parent, loc):
        o = bpy.data.objects.new("Clock_" + k, m[k])
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = parent, loc
        return show(o, f0, f1)

    body = part("body", root, (0, 0, 1.92))
    hammer = part("hammer", body, (0, 0, 1.10))
    roll, up, bang = [(f0, 0, "LINEAR")], [(f0, 1.92, "SINE")], [(f0, 0, "LINEAR")]
    for a, b in ring:
        bang += [(f, math.radians(34) * (-1) ** (f // 2), "LINEAR") for f in range(a, b, 2)] + [(b, 0, "LINEAR")]
        roll += [(f, math.radians(4) * (-1) ** (f // 2), "LINEAR") for f in range(a, b, 2)] + [(b, 0, "LINEAR")]
    for a, b in walk:
        roll += [(f, math.radians(7) * (-1) ** i, "SINE") for i, f in enumerate(range(a, b, 4))] + [(b, 0, "SINE")]
        up += [(f, 1.92 + .10 * (i % 2), "SINE") for i, f in enumerate(range(a, b, 2))] + [(b, 1.92, "SINE")]
    keys(hammer, "rotation_euler", 1, bang)
    keys(body, "rotation_euler", 1, roll)
    keys(body, "location", 2, up)
    for i, side in enumerate((-1, 1)):
        leg = part("leg", root, (side * .5, 0, .76))
        pts = [(f0, 0, "SINE")]
        for a, b in walk:
            pts += [(f, math.radians(34) * (-1) ** (k + i), "SINE") for k, f in enumerate(range(a, b, 4))] + [(b, 0, "SINE")]
        if kick and side == 1:
            pts = [(kick, math.radians(88), "QUART"), (kick + 9, math.radians(70), "SINE"), (kick + 14, 0, "BACK")]
        keys(leg, "rotation_euler", 0, pts)
        arm = part("arm", body, (side * 1.16, -.08, .05))
        keys(arm, "rotation_euler", 1, [(f, -side * math.radians(a), "BACK") for f, a in arms])
    return root


def smash(X, f0, f1, mat="teal"):
    """What used to be the wall."""
    r = random.Random(5)
    for k in range(28):
        t = r.uniform(0, math.pi)
        x, z, s = X + 1.35 * math.cos(t), .5 + 2.6 * math.sin(t), r.uniform(.16, .42)
        c = build_boxes("Rubble", [((0, 0, 0), (s * 1.5, s, s), mat if k % 3 else "cream", .03, None)])
        gx, gy, fall = x + (x - X) * r.uniform(.3, 1.1), r.uniform(-3.6, -.9), f0 + 9 + int(z * 3)
        keys(c, "location", 0, [(f0, x, "LINEAR"), (fall, gx, "CONSTANT")])
        keys(c, "location", 1, [(f0, -.35, "LINEAR"), (fall, gy, "CONSTANT")])
        keys(c, "location", 2, [(f0, z, "QUAD"), (f0 + 3, z + .3, "QUAD"), (fall, s / 2, "CONSTANT")])
        keys(c, "rotation_euler", 1, [(f0, 0, "LINEAR"), (fall, r.choice((-1, 1)) * math.pi, "CONSTANT")])
        show(c, f0, f1)
    dust(f0 + 1, (X, -1.0, .3), 16, 2.4, .26, "white")


def sun(state, *spans):
    """The sun, 18 m wide, in a nightcap. state = asleep, peek (one eye, very annoyed) or scared."""
    K, Y = "black", "sunoff" if state != "scared" else "sunon"
    b = disc(9, 1, 0, 3, Y, bev=.04)
    b += [((11.3 * math.cos(k * math.pi / 6), .6, 11.3 * math.sin(k * math.pi / 6)), (1.7, 1.2, 1.7), Y, .12, None) for k in range(12) if k not in (2, 3, 4)]
    for s in (-1, 1):
        if state == "asleep" or state == "peek" and s == -1:
            b += [((s * 3.3 + q * .8, -1.7, .6 + .4 * abs(q)), (.85, .4, .6), K, .06, None) for q in (-2, -1, 0, 1, 2)]
        else:
            h = 3.6 if state == "scared" else 2.0
            b += [((s * 3.3, -1.6, 1.0), (3.5, .3, h + .5), K, .1, None), ((s * 3.3, -1.8, 1.0), (3.0, .3, h), "white", .1, None), ((s * 3.3 - (0 if state == "scared" else .4), -2.0, .8), (1.0, .3, 1.2), K, .08, None)]
            if state == "peek":
                b.append(((s * 3.3, -2.0, 2.3), (3.7, .5, .8), "sunlid", .08, None))
        b.append(((s * 5.6, -1.6, -1.9), (1.9, .3, 1.1), "pinknose", .1, None))
    b.append(((0, -1.7, -3.2), {"asleep": (1.5, .4, 1.5), "peek": (3.4, .4, .6), "scared": (3.0, .4, 2.8)}[state], K, .1, None))
    b += [((q * .55, -.2, 7.4 + q * 1.25), (11 - q * 1.9, 4.2 - q * .4, 1.35), "roof_blue" if q % 2 == 0 else "kidtop", .15, None) for q in range(5)] + [((0, -.3, 6.5), (12.6, 4.6, 1.2), "wool2", .3, None), ((4.3, -.3, 13.2), (2.2, 2.2, 2.2), "wool2", .4, None)]
    o = build_boxes("Sun_" + state, b)
    o.location = (NIGHT, 34, 13.5)
    o.visible_shadow = False
    return show(o, *spans)


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, dave, jax, grandma = cast["milo"], cast["t1"], cast["jax"], cast["grandma"]
    # 1: good morning
    clock(0, 66, [(0, (BED + .55, -.35, 0), "QUART"), (8, (BED + .55, -2.0, 0), C), (12, (BED + .55, -2.0, 0), "SINE"), (16, (BED + .55, -2.05, .25), "SINE"), (20, (BED + .55, -2.1, 0), "SINE"), (66, (BED + .55, -2.35, 0), C)], ring=((0, 62),), kick=0, arms=((0, 120), (10, 60), (22, 130)))
    smash(BED + .55, 0, 66)
    # 2: at work
    clock(66, 120, [(66, (OFFICE + 2.4, -1.3, 0), L), (80, (OFFICE + .75, -1.3, 0), C)], walk=((66, 80),), ring=((102, 118),), tie=True, arms=((66, 20), (82, 20), (100, 50)))
    # 3: leg day
    for i, x in enumerate((-1.05, 1.05)):
        clock(120, 174, [(120, (GYM + x, -.9 - .1 * i, 0), C)], s=.82, walk=((120, 174),), ring=((120, 172),), col=("red", "roof_blue")[i], arms=((120, 80), (132, 130), (146, 90), (160, 130)))
    keys(at(build_boxes("Towel", [((0, 0, 0), (.4, .06, .5), "white", .02, None)]), GYM + 2.6, -.8, 1.2, 0, (120, 174)), "location", 2, [(120, 1.2, C)])
    # 4: she has seen worse
    clock(174, 240, [(174, (KITCHEN + .72, -1.7, 0), C), (200, (KITCHEN + .72, -1.7, 0), "QUART"), (206, (KITCHEN + 1.0, -1.25, 0), C)], mood="scared", s=.92, ring=((206, 236),), walk=((200, 206),), arms=((174, 30), (198, 30), (202, 150)))
    pin = build_boxes("Rollingpin", [((0, 0, 0), (.20, .20, .62), "oak", .05, None), ((0, 0, .42), (.09, .09, .24), "spruce", .02, None), ((0, 0, -.42), (.09, .09, .24), "spruce", .02, None)])
    hold(pin, grandma, "Arm.L", (0, -.74, .30), (math.radians(10), 0, 0), 174, 240)
    # 5: nine of them
    for k in range(9):
        x, y = HARBOR - 2.7 + (k % 5) * 1.32 + (.66 if k > 4 else 0), 4.0 + 1.7 * (k > 4)
        f = 240 + (k * 5) % 7
        clock(240, 306, [(240, (x, y, .63), "SINE")] + [(f + j * 7, (x, y, .63 + .42 * (j % 2)), "SINE") for j in range(10)], s=.52, ring=((240, 304),), col=("red", "roof_blue", "green", "lilac", "hoodie")[k % 5], arms=((240, 120), (262, 160), (284, 110)))
    boat = build_boxes("Boat", [((0, 0, .02), (1.3, 2.2, .14), "oak", .03, None)] + [((s * .68, 0, .28), (.14, 2.3, .50), "red", .04, None) for s in (-1, 1)] + [((0, s * 1.12, .28), (1.46, .14, .50), "red", .04, None) for s in (-1, 1)] + [((0, .4, .3), (1.3, .35, .08), "spruce", .02, None)])
    keyvec(boat, "location", [(240 + j * 11, (HARBOR - .15 + .06 * j, -2.0, -.16 + .07 * (-1) ** j), "SINE") for j in range(8)])
    keys(boat, "rotation_euler", 1, [(240 + j * 11, math.radians(3.4) * (-1) ** j, "SINE") for j in range(8)])
    show(boat, 240, 306)
    paddle = build_boxes("Paddle", [((0, 0, 0), (.07, .07, 1.5), "spruce", .01, None), ((0, 0, -.85), (.26, .06, .46), "cream", .02, None)])
    hold(paddle, jax, "Arm.R", (0, -.70, .05), (math.radians(80), 0, 0), 240, 306)
    # 6 + 7: the batteries
    clock(306, 326, [(306, (BED + .75, -2.2, 0), C)], ring=((306, 322),), arms=((306, 60),))
    clock(326, 420, [(326, (BED + .75, -2.2, 0), C), (372, (BED + 1.05, -1.3, 0), C)], mood="asleep", arms=((326, 60), (334, 4)), pitch=((326, 0, "QUAD"), (336, 13, "BOUNCE"), (350, 9, C)))
    for k in range(2):
        cell = build_boxes("Battery", [((0, 0, 0), (.24, .24, .50), "black", .04, None), ((0, 0, .17), (.25, .25, .20), "gold", .04, None), ((0, 0, .29), (.10, .10, .09), "metal", .02, None)])
        hold(cell, milo, "Arm.R" if k else "Arm.L", (0, -.76, .08), (math.radians(80), 0, 0), 326, 372)
    # 8-13: outside
    asleep, peek, scared = sun("asleep", (480, 546), (600, 612)), sun("peek", (612, 660)), sun("scared", (708, SHORT))
    keys(asleep, "scale", 2, [(480 + j * 16, 1 + .035 * (j % 2), "SINE") for j in range(10)])
    keys(peek, "rotation_euler", 1, [(612, 0, "SINE"), (620, math.radians(-4), "SINE"), (634, math.radians(3), "SINE"), (646, 0, C)])
    keys(scared, "location", 0, [(708, NIGHT, C)] + [(f, NIGHT + .35 * (-1) ** (f // 2), L) for f in range(724, SHORT, 2)])
    lid = build_boxes("Potlid", [((0, 0, 0), (.62, .62, .08), "metal", .03, None), ((0, 0, .08), (.14, .14, .10), "black", .02, None)])
    hold(lid, cast["baker"], "Arm.L", (0, -.76, .10), (math.radians(10), 0, 0), (546, 600), (708, SHORT))
    big = clock(708, SHORT, [(708, (NIGHT + .5, 50, -34), C), (716, (NIGHT + .5, 50, -34), "QUART"), (742, (NIGHT + .5, 50, 8), "SINE"), (SHORT, (NIGHT + .5, 49, 10), C)], s=13.5, ring=((742, SHORT),), arms=((708, 20), (740, 20), (752, 140)))
    for o in big.children_recursive:
        o.visible_shadow = False


def rooster():
    b = [((0, 0, .80), (.62, .95, .60), "white", .08, None), ((0, -.42, 1.25), (.42, .40, .80), "white", .07, None), ((0, -.46, 1.72), (.46, .46, .44), "white", .06, None), ((0, -.76, 1.68), (.20, .24, .12), "gold", .02, None), ((0, -.70, 1.52), (.14, .10, .20), "red", .03, None)]
    b += [((0, -.62 + k * .15, 2.0 + (.05, .12, .02)[k]), (.12, .15, .26), "red", .03, None) for k in range(3)] + [((s * .24, -.52, 1.78), (.03, .13, .15), "black", .01, None) for s in (-1, 1)] + [((s * .12, -.70, 1.80), (.13, .04, .13), "white", .01, None) for s in (-1, 1)] + [((s * .12, -.73, 1.78), (.07, .03, .08), "black", .005, None) for s in (-1, 1)]
    b += [((x, .55 + k * .10, 1.15 + k * .22), (.12, .22, .50), m, .04, None) for x in (-.14, .14) for k, m in enumerate(("roof_green", "roof_blue", "red"))] + [((s * .36, .02, .85), (.12, .60, .40), "cream", .05, None) for s in (-1, 1)] + [((s * .17, 0, .28), (.08, .08, .46), "gold", .01, None) for s in (-1, 1)] + [((s * .17, -.10, .03), (.22, .36, .07), "gold", .02, None) for s in (-1, 1)]
    b += [((.62, -.10, .38), (.24, .80, .58), "beard" if "beard" in MATS else "spruce", .04, None), ((.62, -.10, .74), (.06, .28, .10), "gold", .01, None)] + [((.62, -.10 + q * .28, .38), (.26, .07, .60), "gold", .01, None) for q in (-1, 1)]
    b += [((0, -.62, 1.28), (.12, .06, .10), "red", .01, None), ((0, -.62, 1.08), (.14, .06, .32), "red", .02, None)]                    # he is going to the office now
    return build_boxes("Rooster", b)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, dave = cast["milo"], cast["t1"]
    # the plane
    X = PLANE
    clock(780, 858, [(780, (X + 3.6, -3.4, 0), L), (796, (X + .90, -3.4, 0), "SINE"), (802, (X + .87, -2.35, .22), C)], s=.80, walk=((780, 800),), ring=((818, 836),), arms=((780, 20), (806, 20), (816, 70), (836, 30)))
    belt = build_boxes("Belt", [((0, 0, 0), (1.95, .06, .16), "black", .01, None), ((0, -.04, 0), (.30, .06, .24), "metal", .02, None)])
    at(belt, X + .87, -2.75, 1.10, 0, (806, 858))
    # the date
    X = DATE
    clock(858, 954, [(858, (X, -1.7, -2.9), C), (872, (X, -1.7, -2.9), "BACK"), (882, (X, -1.7, .10), C)], s=.78, ring=((884, 894),), arms=((858, 20), (884, 90), (898, 60), (908, 100), (918, 60), (928, 100), (940, 30)))
    # the library
    X = LIBRARY
    clock(954, 1038, [(954, (X + 3.4, -1.9, 0), L), (972, (X + 1.05, -1.7, 0), C)], s=.90, walk=((954, 972),), ring=((976, 1034),), arms=((954, 20), (974, 20), (982, 130), (1000, 80), (1016, 130)))
    r = random.Random(14)
    for k in range(24):
        o = build_boxes("Book", [((0, 0, 0), (.34, .12, .46), ("red", "roof_blue", "green", "yellow", "lilac")[k % 5], .02, None)])
        f, x, y, z = 978 + r.randint(0, 44), X + r.uniform(-2.2, 2.2), r.uniform(-1.6, -.9), r.uniform(3.0, 5.4)
        fall = f + int(5 + 2.2 * z)
        keyvec(o, "location", [(f, (x, -.55, z), "QUAD"), (fall, (x + r.uniform(-.3, .3), y, .08), C)])
        keys(o, "rotation_euler", 0, [(f, 0, L), (fall, math.pi / 2 + math.pi * r.randint(0, 2), C)])
        show(o, f, 1038)
    book = build_boxes("Openbook", [((s * .16, 0, 0), (.32, .05, .42), "red", .02, None) for s in (-1, 1)] + [((s * .15, .04, 0), (.28, .04, .37), "white", .01, None) for s in (-1, 1)])
    at(book, X - .45, -3.45, 1.02, 0, (954, 1038))
    # the mountain
    X = MOUNTAIN
    clock(1038, 1116, [(1038, (X + .85, -1.8, 0), C)], s=.88, ring=((1080, 1096),), arms=((1038, 20), (1070, 20), (1078, 140), (1084, 100), (1090, 140), (1100, 40)))
    flag = build_boxes("Flag", [((-.55, 0, 0), (1.1, .05, .7), "red", .02, None), ((-.55, -.03, 0), (.40, .03, .40), "white", .02, None), ((-.55, -.05, .06), (.05, .02, .16), "black", .005, None), ((-.50, -.05, 0), (.12, .02, .05), "black", .005, None)])
    at(flag, X + 1.72, -1.0, 3.95, 0, (1038, 1116))
    keys(flag, "rotation_euler", 2, [(1038 + j * 5, math.radians(14) * (-1) ** j, "SINE") for j in range(17)])
    for k in range(46):
        o = build_boxes("Drop", [((0, 0, 0), (.05, .05, .05), "white", .01, None)])
        x, y, z, f = X + r.uniform(-1, 5), r.uniform(-5, 1), r.uniform(.5, 5), 1038 - r.randint(0, 40)
        keyvec(o, "location", [(f, (x, y, z), L), (f + 120, (x - 7, y, z - 2.5), C)])
        show(o, 1038, 1116)
    # the rooster
    X = STREET
    bird = rooster()
    keyvec(bird, "location", [(1116, (X + .72, -2.3, 0), C), (1172, (X + .72, -2.3, 0), L)] + [(1172 + j * 4, (X + .72 + j * .36, -2.3, .16 * (j % 2)), "SINE") for j in range(1, 9)])
    bird.scale = (1.15, 1.15, 1.15)
    keys(bird, "rotation_euler", 2, [(1116, -.35, C), (1164, -.35, "SINE"), (1172, math.radians(62), C)])
    keys(bird, "rotation_euler", 0, [(1116, 0, C), (1134, 0, "SINE"), (1140, .16, "SINE"), (1147, 0, "SINE"), (1153, .16, "SINE"), (1160, 0, C)])
    show(bird, 1116, 1206)
    note = build_boxes("Note", [((0, 0, 0), (.44, .04, .54), "white", .01, None)] + [((0, -.03, .16 - k * .10), (.30, .02, .035), "black", .003, None) for k in range(4)])
    hold(note, milo, "Arm.R", (.05, -.74, .16), (math.radians(20), 0, 0), 1116, 1206)
    # the vampire
    cape = build_boxes("Cape", [((0, .02, -.20), (.80, 1.04, .05), "black", .02, None), ((0, .02, -.165), (.74, .98, .03), "red", .01, None)] + [((s * .30, .50, -.06), (.14, .26, .30), "red", .02, None) for s in (-1, 1)])
    hold(cape, cast["vampire"], "Torso", (0, 0, 0), (0, 0, 0), 1206, 1284)
    fit = build_boxes("Headband", [((0, .40, 0), (.50, .08, .50), "red", .01, None)] + [((s * .07, .06, .245), (.045, .09, .03), "white", .003, None) for s in (-1, 1)])
    hold(fit, cast["vampire"], "Head", (0, 0, 0), (0, 0, 0), 1206, 1284)
    # the flashlight
    ladder = build_boxes("Ladder", [((s * .42, 0, .95), (.10, .14, 1.9), "yellow", .02, None) for s in (-1, 1)] + [((0, 0, .25 + k * .36), (.80, .12, .08), "yellow", .02, None) for k in range(5)] + [((0, .10, 1.88), (1.0, .60, .10), "yellow", .02, None)] + [((s * .42, .55, .92), (.10, .10, 1.84), "metal", .02, None) for s in (-1, 1)])
    at(ladder, X + .80, -2.2, 0, 0, (1284, 1356))
    torch = build_boxes("Torch", [((0, 0, 0), (.18, .18, .46), "black", .03, None), ((0, 0, -.30), (.32, .32, .18), "red", .04, None), ((0, 0, -.42), (.28, .28, .08), "lantern", .03, None)])
    hold(torch, dave, "Arm.R", (0, -.80, 0), (math.radians(90), 0, 0), 1284, 1356)
    rays = build_boxes("Rays", [((.62 * math.cos(a), 0, .62 * math.sin(a)), (.15, .08, .15), "sunon", .03, None) for a in [k * math.pi / 5 for k in range(10)]] + [((.84 * math.cos(a), 0, .84 * math.sin(a)), (.10, .06, .10), "sunon", .02, None) for a in [k * math.pi / 5 for k in range(10)]])
    hold(rays, dave, "Head", (0, .24, -.30), (math.radians(-90), 0, 0), 1284, 1356)                          # very convincing
    chair = build_boxes("Lounger", [((0, -.35, .74), (.95, 1.7, .10), "roof_blue", .03, None), ((0, .42, 1.15), (.95, .12, .90), "roof_blue", .03, None)] + [((s * .40, y, .35), (.08, .08, .70), "white", .01, None) for s in (-1, 1) for y in (-1.0, .3)])
    at(chair, X - .75, -2.2, 0, 0, (1284, 1356))
    shades = build_boxes("Shades", [((0, .27, .285), (.50, .15, .05), "black", .01, None)])
    hold(shades, milo, "Head", (0, 0, 0), (0, 0, 0), 1284, 1356)
    # everybody
    X = ROAD
    for k in range(17):
        row, col = divmod(k, 3)
        x, y = X + (col - 1) * 2.5 + (.5 if row % 2 else -.3), 1.5 + row * 3.6 + (col == 1) * -1.2
        clock(1356, 1440, [(1356, (x, y + 4.2, 0), L), (1440, (x * 1.0, y - 2.4, 0), C)], s=(.85, 1.0, .72, .95)[k % 4], walk=((1356, 1440),), ring=((1396, 1438),) if k % 2 else ((1404, 1438),), col=("red", "roof_blue", "green", "lilac", "hoodie")[k % 5], arms=((1356, 20), (1390, 20), (1400, 110 + 10 * (k % 4))))


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (BED, OFFICE, GYM, KITCHEN, HARBOR)]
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
    S(0, BED, -7.7, 1.85, .4, -1.8, 1.95, dx=-.12, fs=9, shake=((0, 16, .16), (20, 34, .10)), fill=1.2),
    S(66, OFFICE, -7.0, 1.8, .6, -2.0, 1.75, fs=9),
    S(120, GYM, -7.0, 1.7, .5, -2.0, 1.75, fs=9, focus="t1", who=("t1",)),
    S(174, KITCHEN, -7.0, 1.7, .6, -1.8, 1.65, fs=9, focus="grandma", who=("grandma",), shake=((200, 210, .12),)),
    S(240, HARBOR, -7.4, 1.9, .5, -1.6, 1.85, fs=10, focus="jax", who=("jax",)),
    S(306, BED, -8.4, 1.85, .6, -3.0, 1.75, dx=.1, fs=9),
    S(372, BED, -5.9, 1.75, .5, -2.2, 1.45, dx=-.42, fs=8),
    S(420, NIGHT, -6.4, 1.7, .6, -1.6, 1.85, fs=9),
    dict(f=480, cam=((NIGHT, -11, 1.5), (NIGHT, -9.8, 1.5)), at=((NIGHT, 10, 5.4), (NIGHT, 10, 5.9)), lens=27, fs=18, focus=(NIGHT, 6, 3), who=(), fill=.6),
    S(546, NIGHT, -7.2, 1.8, .7, -1.8, 1.8, who=("milo", "jax", "baker"), fs=9, shake=((556, 596, .06),)),
    dict(f=600, cam=((NIGHT, -4, 5), (NIGHT, -1, 5.4)), at=((NIGHT, 30, 12.6), (NIGHT, 30, 12.8)), lens=28, fs=22, focus=(NIGHT, 32, 12), who=(), fill=0),
    S(660, NIGHT, -5.4, 1.8, .7, -1.6, 1.75, lens=30, who=("milo",), fs=8),
    dict(f=708, cam=((NIGHT, -12, 1.4), (NIGHT, -11, 1.4)), at=((NIGHT, 10, 6.4), (NIGHT, 10, 9.4)), lens=23.5, fs=18, focus=(NIGHT, 6, 3), who=(), fill=.6, shake=((716, SHORT - 1, .16),)),
    # the extra scenes of the TikTok version
    S(780, PLANE, -7.6, 1.8, .5, -2.4, 1.75, fs=9, shake=((780, 857, .06),)),
    S(858, DATE, -7.8, 1.8, .6, -2.2, 1.65, fs=9, who=("milo", "girl")),
    S(954, LIBRARY, -8.0, 1.8, .5, -2.4, 1.8, fs=9, shake=((976, 1036, .06),)),
    S(1038, MOUNTAIN, -8.6, 1.9, .5, -2.4, 1.7, fs=12, who=("milo@1060-1116",)),
    S(1116, STREET, -7.4, 1.7, .5, -2.4, 1.65, fs=9),
    S(1206, STREET, -8.0, 1.8, .5, -2.4, 1.75, fs=9),
    S(1284, STREET, -8.2, 1.9, .5, -2.4, 2.1, fs=9, who=("milo", "t1")),
    dict(f=1356, cam=((ROAD, -9.5, 1.3), (ROAD, -9.0, 1.3)), at=((ROAD, 6, 2.6), (ROAD, 6, 2.9)), lens=26, fs=14, focus=(ROAD, 2, 2), who=(), fill=.6, shake=((1356, 1439, .10),)),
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
    mp4_settings(sc, out / "in_this_town_snooze.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_snooze_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_snooze.blend"))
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
