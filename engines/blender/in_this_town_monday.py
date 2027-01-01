"""In This Town: "Monday is a real guy" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, fourteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with seven more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_monday.py -- --version tiktok --out renders
    blender -b -P in_this_town_monday.py -- --version shorts --out renders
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
    00.00-02.30  In this town, Monday is a real guy.
    02.55-04.80  And he knows where I live.
    05.05-08.80  * He gets in my elevator. And says, "Working hard? Or hardly working?"
    09.05-12.80  * Dave called in sick. Monday brought him a laptop.
    13.05-15.55  Everybody loves Friday. He shows up late and leaves early.
    15.80-19.55  * Thursday keeps telling people he's basically Friday.
    19.80-22.30  Saturday? I saw him for like four seconds.
    22.55-25.30  Sunday's super sweet. Until about six.
    25.55-29.55  * Wednesday just stands there. In the middle.
    29.80-32.05  And nobody remembers Tuesday.
    32.30-36.30  * Grandma's retired. He can't come within fifty feet.
    36.55-40.55  * One Monday a year, he's on holiday. He waved at me. I cried.
    40.80-44.80  * But my boss made him employee of the month. Every month.
    45.05-47.55  So we took a vote. And we fired Monday.
    47.80-49.80  Best week of my life.
    50.05-52.05  Then Tuesday put on a tie.
    52.30-54.30  Turns out, somebody HAS to be Monday.
    54.55-57.05  So I ran home and locked the door.
    57.30-59.80  But Monday doesn't use doors.

VOICEOVER, SHORTS
    00.00-02.30  In this town, Monday is a real guy.
    02.55-04.80  And he knows where I live.
    05.05-07.55  Everybody loves Friday. He shows up late and leaves early.
    07.80-10.30  Saturday? I saw him for like four seconds.
    10.55-13.30  Sunday's super sweet. Until about six.
    13.55-15.80  And nobody remembers Tuesday.
    16.05-18.55  So we took a vote. And we fired Monday.
    18.80-20.80  Best week of my life.
    21.05-23.05  Then Tuesday put on a tie.
    23.30-25.30  Turns out, somebody HAS to be Monday.
    25.55-28.05  So I ran home and locked the door.
    28.30-30.80  But Monday doesn't use doors.
  The roof that lifts in the last frame is the roof in the first one.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 120), (744, 936), (120, 186), (936, 1032), (186, 324), (1032, 1134), (324, 384), (1134, 1440), (384, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_monday.py", description="Build and render the short.")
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
    t["checkb"] = np.array([[hexc(("7fb8dc", "f4efe4")[(i // 8 + j // 8) % 2]) for j in range(16)] for i in range(16)])
    t["mint"] = np.tile(hexc("a9dcc6"), (16, 16, 1))
    t["mint"][::8] = t["mint"][:, ::8] = hexc("8cc4ac")
    t["meadow"] = speckle("mead", ["6fb24a", "7cbf55", "64a542", "8acb60"])
    t["checker"] = np.array([[hexc(("d8433b", "f4efe4")[(i // 8 + j // 8) % 2]) for j in range(16)] for i in range(16)])
    for name, c in (("mon", "6379a8"), ("mond", "44557f"), ("tan", "d3bd97"), ("tand", "ab9268"), ("sage", "86b58a"), ("saged", "5f8d66"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "screen": (.45, .25, 0), "screenred": (.45, .25, 0), "screenoff": (0, .12, .1), "lime": (.18, .4, 0), "spark": (1.4, .5, 0), "halo": (1.2, .5, 0), "glass": (.04, .12, .1), "glass2": (.04, .12, .1), "glassd": (0, .1, .2), "headlight": (.6, .4, 0), "tear": (.1, .2, 0),
           "litred": (1.0, .4, 0), "litblue": (1.6, .4, 0), "lityellow": (1.0, .4, 0), "litgreen": (.9, .4, 0), "litpurple": (1.0, .4, 0), "metalb": (0, .45, .3), "yellow": (0, .4, 0),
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
HOME, BOWL, BEACH, GARDEN, BUS, HALL, CASTLE = 200, 320, 440, 560, 680, 800, 920
LIFT, WARD, CAFE, ROUND, PORCH, PIER, STAGE = 1040, 1160, 1280, 1400, 1520, 1640, 1760
WALL = .75                                                   # y of the bedroom's back wall


def disc(x, y, z, w, d, mat, bev=.02):
    """A round plate that faces the camera."""
    return [((x, y, z), (w, d, w * .56), mat, bev, None), ((x, y, z), (w * .80, d * .995, w * .82), mat, bev, None), ((x, y, z), (w * .54, d * .99, w), mat, bev, None)]


def sign(text, x, y, z, px=.1, mat="white"):
    """Pixel letters that face the camera; x, y, z = their middle."""
    x0 = -(len(text) * 4 - 1) / 2
    return [((x + (x0 + n * 4 + i + .5) * px, y, z + (2 - j) * px), (px * 1.02, .05, px * 1.02), mat, .002, None) for n, ch in enumerate(text) for j, row in enumerate(FONT[ch]) for i, on in enumerate(row) if on == "1"]


def tree(p, x, y, r, leaf="leaves", s=1.0):
    p += [((x, y, 1.2 * s), (.5 * s, .5 * s, 2.4 * s), "log", .02, None)] + [((x + i * .9 * s, y + j * .9 * s, (2.9 + k * .9) * s), (.92 * s, .92 * s, .92 * s), leaf, .05, None) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1, 2) if r.random() < (.95, .95, .45)[k]]


def palm(p, x, y, s=1.0):
    p += [((x + .025 * k * k * s, y, (.4 + k * .7) * s), (.34 * s, .34 * s, .74 * s), "log", .04, None) for k in range(6)]
    for a in range(8):
        c, q = math.cos(a * math.pi / 4), math.sin(a * math.pi / 4)
        p += [((x + (.62 + c * (.3 + .45 * j)) * s, y + q * (.3 + .45 * j) * s, (4.45 - .10 * j * j) * s), (.52 * s, .52 * s, .16 * s), "leaves", .03, None) for j in range(4)]


def awning(x, y, z, w, a, b, n=8, d=1.1):
    return [((x - w / 2 + (k + .5) * w / n, y, z), (w / n, d, .14), a if k % 2 else b, .03, None) for k in range(n)] + [((x - w / 2 + (k + .5) * w / n, y - d / 2, z - .16), (w / n, .08, .30), a if k % 2 else b, .03, None) for k in range(n)]


def shops(X, y, n=3, shift=0):
    """A row of little shops behind a pavement."""
    b = [((X, y - 1.4, .08), (n * 9.6, 3.0, .16), "concrete", .02, None)]
    for k in range(-n, n + 1):
        x, m, a = X + k * 4.6, ("creamstone", "bluestone", "rose", "brickred")[(k + shift) % 4], ("roof_green", "yellow", "lilac", "red", "kidtop")[(k + shift) % 5]
        b += [((x, y + 1.6, 2.9), (4.5, 3, 5.8), m, .03, None), ((x - .7, y + .06, 1.45), (2.4, .1, 1.7), "glass", .02, "fit"), ((x + 1.45, y + .06, 1.2), (1.0, .1, 2.2), a, .03, None), ((x, y - .3, 2.75), (4.2, .9, .16), a, .04, None), ((x, y - .72, 2.6), (4.2, .08, .34), "white", .03, None)]
        b += [((x + q, y + .06, 4.4), (1.1, .1, 1.3), "glass", .02, "fit") for q in (-1.2, 1.2)]
    return b


def car_boxes(m):
    """A little car seen from the front; origin on the ground in the middle."""
    b = [((0, 0, .62), (1.9, 3.4, .60), m, .10, None), ((0, .35, 1.18), (1.62, 1.9, .62), m, .12, None), ((0, -.62, 1.18), (1.42, .10, .46), "glassd", .04, None), ((0, -1.72, .60), (1.0, .08, .22), "metalb", .02, None), ((0, -1.72, .34), (1.9, .16, .18), "metal", .04, None)]
    b += [((q * .80, .35, 1.20), (.06, 1.5, .40), "glassd", .02, None) for q in (-1, 1)]
    return b + [((q * .72, -1.72, .68), (.34, .08, .26), "headlight", .04, None) for q in (-1, 1)] + [((q * .86, y, .32), (.30, .70, .64), "black", .12, None) for q in (-1, 1) for y in (-1.0, 1.1)]


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 31, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (HOME + 4, 30, -2)
    for x, y, z in ((GARDEN - 5, 34, 0), (BUS + 5, 24, 0), (HALL - 3, 26, 0), (CASTLE + 6, 30, 0), (ROUND - 6, 32, 0), (PORCH + 2, 28, 0), (PIER - 14, 60, 0)):
        o2 = bpy.data.objects.new("Skyline2", ob.data)
        bpy.context.scene.collection.objects.link(o2)
        o2.location = (x, y, z)


def flowers(X, r, n, x0, x1, y0, y1, keep=None):
    b = []
    for _ in range(n):
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        b += [((X + x, y, .12), (.04, .04, .26), "blade", .003, None), ((X + x, y, .28), (.16, .16, .10), r.choice(("petal", "scoop", "white", "lilac", "red")), .02, None), ((X + x, y, .33), (.06, .06, .04), "yellow", .005, None)]
    return b


def build_sets():
    r = random.Random(3)
    p = []
    # --- my bedroom, cut open like a doll's house (its roof is a prop)
    X = HOME
    p += [((X, 8, -.12), (120, 60, .2), "meadow", .01, None), ((X, -4.0, -.04), (120, 7.4, .12), "path", .01, None), ((X, -1.3, .0), (5.9, 4.6, .16), "spruce", .02, None)]
    p += [((X, WALL + .12, 1.45), (5.6, .24, 2.9), ["brickred", "brickred", "mint", "brickred", "white", "white"], .02, None)] + [((X + s * 2.72, -.35, 1.45), (.24, 2.3, 2.9), "brickred", .03, None) for s in (-1, 1)] + [((X, WALL + .05, .16), (5.2, .12, .24), "white", .02, None)]
    p += [((X - .50, WALL - .03, 1.80), (1.40, .06, 1.50), "white", .03, None), ((X - .50, WALL - .06, 2.42), (1.44, .08, .30), "red", .03, None)] + [((X - .50 + s * .42, WALL - .10, 2.56), (.10, .10, .26), "metalb", .03, None) for s in (-1, 1)] + sign("MON", X - .50, WALL - .08, 1.76, .108, "red")
    p += [((X + .86, WALL - .04, 1.15), (1.16, .12, 2.30), "white", .03, None), ((X + .86, WALL - .10, 1.12), (.96, .10, 2.14), "red", .03, None), ((X + .54, WALL - .18, 1.05), (.10, .10, .10), "gold", .03, None)] + [((X + .86, WALL - .16, z), (.62, .04, .62), "roof_red", .02, None) for z in (.62, 1.55)]
    p += [((X - 1.75, -.35, .32), (1.3, 2.0, .34), "oak", .04, None), ((X - 1.75, -.40, .56), (1.2, 1.9, .24), "white", .08, None), ((X - 1.75, -.72, .64), (1.26, 1.3, .22), "roof_blue", .08, None), ((X - 1.75, .34, .74), (.86, .42, .22), "white", .09, None), ((X - 1.75, .62, .85), (1.4, .12, 1.0), "oak", .05, None)]
    p += [((X + 1.98, .30, .45), (.72, .60, .90), "oak", .04, None), ((X + 1.98, -.02, .60), (.60, .05, .26), "spruce", .02, None), ((X + 1.98, .30, 1.10), (.12, .12, .4), "gold", .02, None), ((X + 1.98, .30, 1.42), (.50, .50, .40), "lantern", .06, None), ((X, -1.9, .10), (2.8, 1.5, .05), "lilac", .02, None), ((X, -1.9, .13), (2.3, 1.1, .03), "scoop", .02, None)]
    for x, y, m in ((-7.5, 7, "leaves"), (8.0, 9, "leaves"), (-12, 12, "leaves_pink"), (13, 13, "leaves_pink")):
        tree(p, X + x, y, r, m, 1.2)
    # --- the bowling alley
    X = BOWL
    p += [((X, -5, -.1), (15, 11, .2), "oak", .01, None), ((X, 3.2, 4), (15, .4, 8), "roof_blue", .01, None), ((X, 1.2, -.02), (15, 5, .1), "cream", .01, None)] + [((X - 5.6 + k * 1.6, .6, .06), (.16, 5.6, .10), "metalb", .02, None) for k in range(8)]
    p += [((X, 2.5, 2.7), (15, .8, 1.5), "lilac", .04, None), ((X, 2.06, 2.02), (15, .10, .12), "yellow", .02, None), ((X, 2.06, 3.38), (15, .10, .12), "yellow", .02, None)] + [((X - 5.6 + k * .8, 2.05, 2.7), (.34, .10, .34), ("yellow", "kidtop", "scoop")[k % 3], .05, None) for k in range(15)]
    for k in range(7):
        for i, (a, b) in enumerate(((0, 0), (-.2, .25), (.2, .25), (-.38, .5), (0, .5), (.38, .5))):
            q = (X - 4.8 + k * 1.6 + a, 1.6 + b)
            p += [((*q, .28), (.17, .17, .44), "white", .05, None), ((*q, .60), (.10, .10, .28), "white", .03, None), ((*q, .55), (.11, .11, .05), "red", .01, None)]
    p += [((X - 2.6, -1.7, .32), (1.0, 1.1, .64), "metalb", .06, None)] + [((X - 2.8 + i * .42, -2.0 + j * .5, .80), (.36, .36, .36), ("red", "kidtop", "lime", "yellow")[i + 2 * j], .12, None) for i in (0, 1) for j in (0, 1)]
    # --- the beach
    X = BEACH
    p += [((X, -1, -.1), (120, 14, .2), "sand", .01, None), ((X, 46, -.18), (200, 80, .2), "water", .01, None), ((X, 6.0, -.04), (120, 1.0, .12), "wool2", .03, None)]
    palm(p, X - 3.3, 1.6, .95)
    palm(p, X + 3.4, 3.4, 1.1)
    p += [((X - .2, -.3, 1.35), (.10, .10, 2.7), "white", .02, None), ((X - 1.5, -1.0, .03), (1.0, 2.0, .05), "kidtop", .02, None)] + [((X - .2 + (k - 3) * .46, -.3 , 2.70 - .10 * abs(k - 3)), (.46, 2.4 - .28 * abs(k - 3), .14), "red" if k % 2 else "white", .04, None) for k in range(7)]
    p += [((X + 8, 40, .4), (6, 3, 1.4), "white", .3, None), ((X + 8, 40, 3.6), (.3, .3, 6), "log", .05, None), ((X + 9.4, 40, 3.9), (2.6, .12, 4.4), "petal", .05, None)] + [((X + 2.2 + a * .3, .4 + b * .3, .2 + .28 * c), (.34, .34, .34), "sand", .02, None) for a in range(4) for b in range(2) for c in range(2 if a % 3 else 3)]
    # --- the garden
    X = GARDEN
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None)] + flowers(X, r, 90, -7, 7, -.8, 6) + flowers(X, r, 16, -2.6, 2.6, -4.6, -3.7)
    p += [((X - .3 + i * .6, -2.6 + j * .5, .02), (.60, .50, .04), "red" if (i + j) % 2 else "white", .005, None) for i in range(-2, 3) for j in range(4)]
    p += [((X - 6.6 + k * .55, 4.2, .55), (.34, .10, 1.1), "white", .04, None) for k in range(25)] + [((X, 4.28, z), (14, .06, .12), "white", .02, None) for z in (.35, .85)]
    p += [((X - .10, .3, 1.7), (.26, .26, 3.4), "metalb", .04, None), ((X - .10, .3, .2), (.7, .7, .4), "stone", .05, None)] + disc(X - .10, .2, 4.05, 1.9, .30, "roof_green", .05) + disc(X - .10, .08, 4.05, 1.6, .16, "white", .03) + [((X - .10 + .64 * math.sin(a), -.01, 4.05 + .64 * math.cos(a)), (.10, .05, .10), "shadow", .01, None) for a in (math.pi * k / 6 for k in range(12))]
    tree(p, X - 5.0, 8, r, "leaves_pink", 1.2)
    tree(p, X + 5.4, 7, r, "leaves", 1.2)
    # --- the bus stop
    X = BUS
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -5.4, -.06), (120, 2.6, .16), "asphalt", .01, None), ((X, -4.05, .02), (120, .2, .16), "stone", .03, None)] + shops(X, 4.2, 3, 1)
    p += [((X + .55, -.95, 1.5), (3.0, .06, 2.4), "glass2", .02, None), ((X + .55, -1.35, 2.92), (3.5, 1.5, .16), "roof_green", .05, None), ((X + .55, -1.25, .50), (2.2, .45, .10), "oak", .03, None)] + [((X + .55 + s * 1.55, -.95, 1.45), (.12, .12, 2.9), "metalb", .02, None) for s in (-1, 1)] + [((X + .55 + s * .9, -1.25, .24), (.10, .35, .46), "metalb", .02, None) for s in (-1, 1)]
    p += [((X + .55, -1.70, 3.35), (1.7, .12, .72), "yellow", .05, None)] + sign("BUS", X + .55, -1.78, 3.35, .10, "shadow")
    # --- the town hall
    X = HALL
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + [((X, .55 + k * .45, .11 + k * .22), (9 - k * .3, 1.6, .22), "stone", .03, None) for k in range(4)]
    p += [((X, 4.6, 3.6), (9.5, 4, 5.6), "creamstone", .04, None), ((X, 2.4, 6.1), (10, 2.4, .5), "white", .05, None)] + [((X, 2.2, 6.55 + k * .42), (9.2 - k * 2.0, 2.0, .44), "white", .04, None) for k in range(5)] + [((X - 3.9 + k * 1.95, 2.0, 3.5), (.52, .52, 5.0), "white", .08, None) for k in range(5)] + [((X - 3.9 + k * 1.95, 2.0, z), (.74, .74, .20), "white", .04, None) for k in range(5) for z in (1.05, 5.8)]
    p += [((X, .55, .75), (4.6, 1.0, 1.5), "oak", .05, None), ((X, .02, .78), (4.4, .06, 1.1), "roof_blue", .03, None)]
    p += [((X, 2.55, 2.0), (1.5, .2, 2.6), "spruce", .04, None)] + disc(X, 1.0, 7.2, 1.2, .16, "gold", .04)
    p += [((X, 1.55, 4.55), (4.6, .10, 1.5), "petal", .04, None)] + sign("BYE", X, 1.46, 4.55, .22, "red")
    # --- the bouncy castle
    X = CASTLE
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None)] + flowers(X, r, 40, -8, 8, 3, 7) + [((X - 2.4 + k * .8, -2.0, .36), (.80, 3.8, .72), ("red", "yellow")[k % 2], .22, None) for k in range(7)]
    p += [((X - 2.4 + k * .8, .1, 1.7), (.80, .7, 2.6), ("yellow", "red")[k % 2], .22, None) for k in range(7)] + [((X - 2.4 + k * 1.6, .1, 3.15), (.7, .7, .6), "kidtop", .16, None) for k in range(4)]
    for s in (-1, 1):
        p += [((X + s * 3.0, .0, 1.0 + k * .9), (1.2, 1.2, .95), ("lilac", "scoop")[k % 2], .28, None) for k in range(4)] + [((X + s * 3.0, .0, 4.35 + k * .36), (1.3 - k * .34, 1.3 - k * .34, .40), "red", .10, None) for k in range(4)]
    tree(p, X - 7, 9, r, "leaves", 1.2)
    tree(p, X + 7.5, 8, r, "leaves_pink", 1.2)
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(8)
    # --- the elevator
    X = LIFT
    p += [((X, -3, -.1), (12, 7, .2), "checkb", .01, None), ((X, -.6, 2.4), (5.4, .2, 4.8), "metal", .02, None), ((X, -1.35, 4.75), (12, 1.7, .2), "white", .02, None)] + [((X - 2.4 + k * .8, -.72, 2.3), (.70, .06, 3.9), "stone", .04, None) for k in range(7)] + [((X, -.85, 1.1), (4.6, .10, .12), "gold", .03, None)]
    p += [((X + s * 2.55, -1.9, 2.4), (.2, 2.6, 4.8), "metal", .02, None) for s in (-1, 1)] + [((X, -.80, 4.15), (1.9, .10, .70), "shadow", .05, None)] + [((X + .42 + a * .11, -.87, 4.15 + b * .11), (.105, .04, .105), "litred", .01, None) for a, b in ((0, 2), (-1, 1), (0, 1), (1, 1), (-2, 0), (0, 0), (2, 0), (0, -1), (0, -2))] + [((X - .50 + a * .11, -.87, 4.15 + b * .11), (.105, .04, .105), "litred", .01, None) for a, b in ((-1, 2), (-1, 1), (-1, 0), (0, 0), (1, 0), (1, 1), (1, 2), (1, -1), (1, -2))]
    p += [((X - 2.05, -.74, 1.9), (.44, .06, 1.0), "gold", .03, None)] + [((X - 2.14 + i * .18, -.79, 1.6 + j * .20), (.12, .04, .12), "lantern", .02, None) for i in (0, 1) for j in range(4)]
    # --- the hospital
    X = WARD
    p += [((X, -5, -.1), (13, 11, .2), "tile", .01, None), ((X, .4, 4), (13, .4, 8), "mint", .01, None), ((X, .16, 1.0), (13, .10, .14), "white", .02, None), ((X + 1.6, .14, 3.9), (2.2, .10, 1.8), "white", .03, None), ((X + 1.6, .10, 3.9), (2.0, .08, 1.6), "glass", .02, "fit")]
    p += [((X - .85, -1.3, .42), (1.7, 2.5, .14), "metal", .03, None), ((X - .85, -1.3, .62), (1.6, 2.4, .28), "white", .09, None), ((X - .85, -.02, .95), (1.8, .14, 1.9), "white", .07, None), ((X - .85, -.36, 1.12), (1.0, .34, .80), "wool2", .12, None)] + [((X - .85 + s * .75, -1.3 + q * 1.1, .18), (.12, .12, .36), "metalb", .02, None) for s in (-1, 1) for q in (-1, 1)]
    p += [((X - 1.2, .09, 3.45), (.24, .10, .78), "red", .03, None), ((X - 1.2, .10, 3.45), (.78, .08, .24), "red", .03, None), ((X + .28, .0, 1.1), (.10, .10, 2.2), "metalb", .02, None), ((X + .28, -.05, 2.35), (1.0, .30, .74), "metalb", .06, None), ((X + .28, -.21, 2.35), (.86, .04, .60), "shadow", .02, None)]
    # --- the cafe
    X = CAFE
    p += [((X, -5, -.1), (14, 11, .2), "oak", .01, None), ((X, .5, 4), (14, .4, 8), "rose", .01, None), ((X + .3, -.5, .60), (5.4, .8, 1.2), "teal", .04, None), ((X + .3, -.5, 1.24), (5.6, 1.0, .12), "cream", .03, None), ((X + .3, .22, 4.1), (4.0, .10, 1.7), "shadow", .04, None), ((X + .3, .26, 4.1), (4.2, .10, 1.9), "oak", .04, None)]
    p += [((X - 1.1 + i * .30 + (j % 2) * .1, .15, 4.6 - j * .34), (.22, .04, .08), "wool2", .005, None) for j in range(4) for i in range(5)] + [((X + 1.45, .15, 4.0), (.62, .04, .56), "white", .03, None), ((X + 1.88, .15, 4.02), (.22, .04, .30), "white", .03, None), ((X + 1.88, .13, 4.02), (.10, .04, .16), "shadow", .01, None)]
    p += [((X - 1.6, -.4, 1.62), (.9, .5, .66), "metalb", .06, None), ((X - 1.6, -.67, 1.62), (.6, .06, .16), "metal", .02, None)] + [((X + .5 + k * .36, -.45, 1.40), (.20, .20, .22), ("white", "kidtop", "petal")[k % 3], .04, None) for k in range(6)] + [((X - 2.4 + k * 1.6, -.9, 6.1), (.05, .05, 2.4), "shadow", .005, None) for k in range(4)] + [((X - 2.4 + k * 1.6, -.9, 4.95), (.50, .50, .34), "lantern", .07, None) for k in range(4)]
    # --- the roundabout
    X = ROUND
    p += [((X, 5, -.1), (120, 60, .2), "asphalt", .01, None), ((X, -4.0, -.02), (120, 3.0, .20), "concrete", .02, None), ((X, -2.46, .04), (120, .16, .18), "stone", .03, None)] + shops(X, 9.5, 3, 2)
    for i in range(3):
        w = 1.7 - .22 * i
        p += [((X, 2.0, .10 + .14 * i), (w * 1.12, w * 2, .22), "stone" if i < 1 else "meadow", .04, None), ((X, 2.0, .10 + .14 * i), (w * 2, w * 1.12, .218), "stone" if i < 1 else "meadow", .04, None), ((X, 2.0, .10 + .14 * i), (w * 1.6, w * 1.6, .219), "stone" if i < 1 else "meadow", .04, None)]
    # --- grandma's porch
    X = PORCH
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X - 1.6, 1.6, 2.6), (6.6, 2.6, 5.2), "cream", .03, None), ((X - 1.6, -.9, .10), (3.4, 2.7, .22), "oak", .02, None), ((X - 1.5, -.9, 3.25), (3.8, 3.0, .20), "roof_red", .05, None), ((X - 1.6, .22, 1.35), (1.1, .12, 2.3), "lilac", .04, None), ((X - .15, .24, 1.7), (1.0, .10, 1.1), "glass", .02, "fit"), ((X + 1.0, .24, 1.7), (1.0, .10, 1.1), "glass", .02, "fit")]
    p += [((X + x, -2.1, 1.7), (.16, .16, 3.1), "white", .03, None) for x in (-3.2, .10)] + [((X - 1.6 + k * .9, 1.4, 5.5), (.92, 3.4, .5), "roof_red", .06, None) for k in range(-4, 5)] + flowers(X, r, 34, .5, 5, -1.4, 3)
    p += [((X - .98, -2.42, .56), (.74, .66, .10), "oak", .03, None), ((X - .98, -2.08, 1.05), (.74, .10, 1.1), "oak", .03, None)] + [((X - .98 + s * .36, -2.42, .30), (.08, .70, .50), "spruce", .02, None) for s in (-1, 1)] + [((X + .12, -3.0, .016), (.16, 4.2, .03), "yellow", .005, None)]
    tree(p, X + 5.5, 6, r, "leaves_pink", 1.2)
    # --- the harbour, on a holiday
    X = PIER
    p += [((X, -5 + k * .62 - 1.6, -.1), (60, .60, .2), "cream" if k % 2 else "oak", .02, None) for k in range(12)] + [((X, 50, -1.2), (240, 98, .2), "water", .01, None)] + [((X - 9 + k * 1.5, .5, .5), (.24, .24, 1.0), "log", .04, None) for k in range(13)] + [((X, .5, .85), (19, .08, .08), "wool2", .02, None)]
    for x, y, m, q in ((-5.0, 6, "red", "white"), (3.4, 8, "kidtop", "petal"), (-1.0, 14, "white", "scoop"), (9, 14, "yellow", "white")):
        p += [((X + x, y, -.4), (3.6, 1.6, 1.3), m, .25, None), ((X + x, y, 3.0), (.16, .16, 6.0), "log", .02, None)] + [((X + x + .5 + (1.9 - .3 * k) / 2 - .25, y, .9 + k * .7), (2.1 - .32 * k, .10, .72), q, .03, None) for k in range(6)]
    p += [((X + (-3.4 + k * .8), -.2, 4.7 - .16 * (4 - abs(k - 4))), (.30, .05, .36), ("red", "yellow", "kidtop", "lime")[k % 4], .02, None) for k in range(9)] + [((X + s * 3.6, -.2, 2.4), (.16, .16, 4.8), "white", .02, None) for s in (-1, 1)] + [((X, -.2, 4.9), (7.2, .04, .04), "white", .005, None)]
    # --- the award ceremony: the wall of fame has only one face on it
    X = STAGE
    p += [((X, -5, -.1), (14, 11, .2), "spruce", .01, None), ((X, .5, 4), (14, .4, 8), "creamstone", .01, None), ((X, -1.9, .06), (5.0, 3.6, .12), "red", .02, None)] + [((X + s * 3.0 + s * k * .3, .1, 4), (.34, .4, 8), "roof_red", .10, None) for s in (-1, 1) for k in range(5)]
    for i in range(4):
        for j in range(3):
            x, z = X - 1.95 + i * 1.3, 2.55 + j * 1.35
            p += [((x, .24, z), (1.06, .10, 1.14), "gold", .04, None), ((x, .18, z), (.88, .08, .96), "cream", .02, None), ((x, .12, z - .08), (.58, .08, .54), "mon", .04, None), ((x, .10, z - .38), (.70, .08, .18), "mon", .03, None), ((x, .06, z - .22), (.34, .04, .10), "shadow", .01, None)]
            p += [((x + s * .15, .07, z + .02), (.16, .04, .16), "white", .01, None) for s in (-1, 1)] + [((x + s * .13, .05, z), (.07, .03, .08), "shadow", .005, None) for s in (-1, 1)] + [((x + s * .15, .05, z + .09), (.19, .05, .06), "mond", .01, None) for s in (-1, 1)] + [((x + s * .24, .12, z + .26), (.10, .08, .18), "cream", .02, None) for s in (-1, 1)]
    build_boxes("Sets_tiktok", p, jitter=.03)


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
FROZEN = []                                                  # nobody freezes in this one


def frozen(f):
    return any(a <= f <= b for a, b in FROZEN)


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("grandma", GRANDMA, .88), ("boss", BOSS, 1.04), ("girl", GIRL, .95))}
    look = dict(MILO, top="4f86c2", trim="4f86c2", hair="a5672f", brow="a5672f", hood=0, pocket=0, beard=0, frames=None, quiff=1, legs="6b5a48", shoe="2a2622")
    c["dave"] = Actor("Minecraft_Rig_Dave", look, (0, 25, -60), 0, .99)
    milo, jax, grandma, boss, girl, dave = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave"))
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

    def wave(a, f0, f1, ch, lo, hi, per=4):
        for i, f in enumerate(range(f0, f1 - per + 1, per)):
            a.to(f, f + per, "SINE", **{ch: hi if i % 2 == 0 else lo})

    flat = dict(eyes=.65, brow=-.2, mouth=.15, mouthw=1.8)                        # the look into the camera

    # 1 | 0-60 | "In this town, Monday is a real guy."
    X = HOME
    M = X - .98
    cut(0, milo)
    place(milo, 0, M, -3.0, yaw=8, turn=16, armL=60, armR=60, outL=30, outR=30, eyes=1.8, brow=1.6, mouth=1.0, nod=-16)
    milo.to(3, 7, "BACK", lean=-12, z=.16, armL=128, armR=128, outL=-42, outR=-42, mouth=1.7, eyes=1.9, brow=1.8)
    milo.to(7, 11, "QUAD", z=0)
    milo.shake(12, 30, "side", 4)
    milo.to(34, 38, lean=0, turn=0, nod=0, armR=10, outR=8, armL=10, outL=8, eyes=1.0, brow=1.0, mouth=.2, mouthw=1.6)

    # 2 | 60-120 | "And he knows where I live."
    cut(60, milo)
    place(milo, 60, M, -3.0, yaw=8, turn=20, nod=-14, armL=20, armR=20, eyes=1.6, brow=1.4, mouth=.4, mouthw=1.5)
    milo.to(74, 77, z=.14, eyes=1.9, brow=1.8, mouth=1.4, mouthw=1.0, armL=70, armR=70, outL=40, outR=40, turn=30, nod=0)
    milo.to(77, 81, "QUAD", z=0)
    milo.to(99, 102, z=.14, mouth=1.6)
    milo.to(102, 106, "QUAD", z=0)
    milo.to(107, 111, turn=0, armL=6, armR=6, outL=5, outR=5, **flat)

    # 3 | 120-186 | "Everybody loves Friday. He shows up late and leaves early."
    cut(120, milo)
    X = BOWL
    place(milo, 120, X - 1.0, -3.0, 0, 14, turn=10, armL=30, armR=30, eyes=1.0, brow=.8, mouth=.5, mouthw=1.5)
    milo.to(130, 134, "BACK", armL=128, armR=128, outL=-42, outR=-42, mouth=1.4, mouthw=1.9, brow=1.5, eyes=1.1, turn=20)
    wave(milo, 136, 170, "z", 0, .22, 4)
    wave(milo, 136, 172, "side", -6, 6, 6)
    milo.to(176, 180, turn=34, side=0, z=0, armL=60, armR=20, outL=-10, outR=10, mouth=.5, mouthw=1.2, eyes=1.6, brow=1.5)      # already?

    # 4 | 186-252 | "Saturday? I saw him for like four seconds."
    cut(186, milo)
    X = BEACH
    place(milo, 186, X - 1.0, -3.0, 0, 10, turn=0, armL=96, armR=10, outL=-8, eyes=.8, brow=.8, mouth=.8, mouthw=1.9)
    milo.to(199, 203, turn=28, eyes=1.5, brow=1.5, mouth=1.3)
    milo.to(222, 226, "BACK", turn=46, side=-8, eyes=1.9, brow=1.8, mouth=.9, mouthw=1.0, armL=70)
    milo.to(236, 240, turn=0, side=0, armL=60, outL=-6, armR=6, **flat)

    # 5 | 252-324 | "Sunday's super sweet. Until about six."
    cut(252, milo)
    X = GARDEN
    place(milo, 252, X - 1.0, -3.0, 0, 12, turn=20, armL=20, armR=20, eyes=.8, brow=.9, mouth=.8, mouthw=1.9)
    wave(milo, 256, 286, "side", -4, 4, 8)
    milo.to(290, 293, side=0, turn=10, nod=-14, eyes=1.7, brow=1.6, mouth=.4, mouthw=1.2)       # the clock
    milo.to(297, 301, "BACK", turn=30, nod=0, lean=-16, armL=128, armR=128, outL=-42, outR=-42, eyes=1.9, brow=1.8, mouth=1.7, mouthw=1.0)
    milo.shake(302, 322, "side", 4)

    # 6 | 324-384 | "And nobody remembers Tuesday."
    cut(324, milo, jax, girl)
    X = BUS
    place(milo, 324, X - 1.0, -3.0, 0, 6, turn=0, armL=10, armR=10, eyes=.9, brow=.4, mouth=.2, mouthw=1.4)
    milo.to(338, 342, turn=34, eyes=1.1, brow=1.3)
    milo.to(352, 356, tilt=12, armR=118, outR=30, mouth=.4, mouthw=1.0)                         # do I know you?
    milo.to(368, 372, turn=0, tilt=0, armR=6, outR=5, **flat)
    place(jax, 324, X + 4.2, -1.9, 0, -90, eyes=.8, mouth=.2)
    jax.walk(324, 384, X - 3.6, -1.6, step=7)
    place(girl, 324, X - 4.0, -1.5, 0, 90, eyes=.8, mouth=.2)
    girl.walk(324, 384, X + 3.8, -1.5, step=7)

    # 7 | 384-450 | "So we took a vote. And we fired Monday."
    cut(384, milo, jax, grandma, girl, dave)
    X = HALL
    place(milo, 384, X - 1.0, -3.0, 0, 12, turn=10, armL=6, armR=20, eyes=1.0, brow=.8, mouth=.5, mouthw=1.6)
    milo.to(388, 392, "BACK", armR=150, outR=-10, mouth=1.0, mouthw=1.9)
    milo.to(412, 416, turn=26, armR=20, outR=10)
    wave(milo, 420, 446, "armL", 96, 140, 4)                                                    # bye bye
    for a, x, y, z, f in ((jax, -1.75, .4, 1.5, 386), (dave, -.85, .5, 1.5, 389), (grandma, .0, .4, 1.5, 387), (girl, 1.80, .5, 1.5, 391)):
        place(a, 384, X + x, y, z, 0, eyes=.9, brow=.6, mouth=.4, mouthw=1.7)
        a.to(f, f + 4, "BACK", armR=160, outR=-6, mouth=1.1)
        a.to(414, 418, armL=160, outL=-6)
        wave(a, 420 + f % 4, 448, "z", z, z + .18, 4)

    # 8 | 450-504 | "Best week of my life."
    cut(450, milo, grandma)
    X = CASTLE
    for a, x, y, o, per in ((milo, -1.0, -2.9, 0, 9), (grandma, -.62, -.6, 1, 8)):
        place(a, 450, X + x, y, (.66, 1.5)[o], 10, turn=0, armL=60, armR=60, outL=60, outR=60, eyes=1.0, brow=1.3, mouth=1.4, mouthw=1.9)
        for j, f in enumerate(range(450, 504 - per + 1, per)):
            up = (j + o) % 2 == 0
            a.to(f, f + per, "SINE", z=(1.55, 2.5)[o] if up else .66, legL=50 if up else 0, legR=50 if up else 0, armL=126 if up else 40, armR=126 if up else 40, outL=-40 if up else 40, outR=-40 if up else 40)

    # 9 | 504-558 | "Then Tuesday put on a tie."
    cut(504, milo)
    X = BUS
    place(milo, 504, X - 1.0, -3.0, 0, 10, turn=26, armL=10, armR=10, eyes=.9, brow=.8, mouth=.5, mouthw=1.7)
    milo.to(511, 515, nod=-12, eyes=1.3, brow=1.3)
    milo.to(524, 529, nod=0, turn=32, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
    milo.to(538, 542, "BACK", lean=-10, armL=60, armR=60, outL=30, outR=30, eyes=1.9, brow=1.8, mouth=1.0)

    # 10 | 558-612 | "Turns out, somebody HAS to be Monday."
    cut(558, milo)
    place(milo, 558, X - 1.0, -3.0, 0, 10, turn=30, lean=-8, armL=60, armR=60, outL=30, outR=30, eyes=1.8, brow=1.7, mouth=.9)
    milo.to(571, 575, "BACK", lean=-18, armL=128, armR=128, outL=-42, outR=-42, mouth=1.8, eyes=1.9, brow=1.8, nod=-8)
    milo.shake(576, 594, "side", 4)
    milo.to(596, 600, lean=0, turn=0, nod=0, armL=6, armR=6, outL=5, outR=5, eyes=1.7, brow=1.6, mouth=.2, mouthw=1.8)

    # 11 | 612-678 | "So I ran home and locked the door."
    cut(612, milo)
    X = HOME
    place(milo, 612, X + .86, -.05, 0, -30, turn=0, eyes=1.8, brow=1.7, mouth=1.5)
    milo.walk(614, 634, M, -3.0, step=5, swing=56)
    milo.to(635, 640, "BACK", yaw=8, turn=30, armL=100, outL=0, armR=30, eyes=1.5, brow=.6, angry=8, mouth=.6, mouthw=1.4)      # lock it
    milo.to(656, 661, "SINE", turn=0, angry=0, armL=6, outL=5, eyes=.45, brow=.8, mouth=.9, mouthw=1.8, nod=6)                  # phew
    milo.to(668, 672, eyes=.8, armL=60, armR=60, outL=-14, outR=-14)

    # 12 | 678-744 | "But Monday doesn't use doors."  (the roof lifts, and frame 0 takes over)
    cut(678, milo)
    place(milo, 678, M, -3.0, yaw=8, turn=0, armL=60, armR=60, outL=-14, outR=-14, eyes=.8, brow=.8, mouth=.8, mouthw=1.9)
    milo.to(690, 694, armL=30, armR=30, outL=8, outR=8, eyes=1.5, brow=1.3, mouth=.3, mouthw=1.2)
    milo.to(704, 708, nod=-16, turn=10, eyes=1.8, brow=1.7)
    milo.to(716, 720, nod=0, turn=0, eyes=1.7, brow=1.4, mouth=.12, mouthw=1.7)                 # not again
    milo.to(728, 743, "SINE", turn=16, nod=-16, armL=60, armR=60, outL=30, outR=30, eyes=1.8, brow=1.6, mouth=1.0, mouthw=1.0)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-840 | "He gets in my elevator. And says, 'Working hard? Or hardly working?'"
    cut(744, milo)
    X = LIFT
    place(milo, 744, X - 1.0, -3.0, 0, 4, turn=0, eyes=.9, brow=.5, mouth=.3, mouthw=1.4)
    milo.to(752, 756, turn=34, eyes=1.7, brow=1.5, mouth=.6, mouthw=1.0)
    milo.to(766, 770, turn=0, **flat)
    milo.shake(786, 792, "side", 5)
    milo.shake(794, 800, "side", 5)
    milo.to(806, 810, eyes=1.7, brow=1.5, mouth=.12, mouthw=1.8)
    milo.to(818, 822, turn=-24)                                                                 # is there a hatch?
    milo.to(828, 832, turn=0, **flat)
    # 840-936 | "Dave called in sick. Monday brought him a laptop."
    cut(840, dave)
    X = WARD
    place(dave, 840, X - .85, -1.15, .60, 0, turn=0, legL=84, legR=84, armL=20, armR=20, eyes=.6, brow=1.0, mouth=.3, mouthw=1.2, tilt=10)
    dave.to(846, 850, turn=36, tilt=0, eyes=1.7, brow=1.6, mouth=.8)
    dave.to(880, 884, z=.70, eyes=1.9, brow=1.8, mouth=1.3, armL=50, armR=50, outL=40, outR=40, turn=0, nod=20)
    dave.to(884, 888, "QUAD", z=.60)
    dave.to(902, 906, nod=0, armL=30, armR=30, outL=10, outR=10, **flat)
    dave.to(918, 926, "SINE", tilt=16, nod=10, eyes=.12, mouth=.5, mouthw=.8)
    # 936-1032 | "Thursday keeps telling people he's basically Friday."
    cut(936, jax)
    X = CAFE
    place(jax, 936, X - 1.0, -3.0, 0, 14, turn=24, eyes=.8, brow=.2, mouth=.2, mouthw=1.4)
    jax.to(948, 952, tilt=10, brow=1.2, eyes=.7)
    jax.to(970, 974, tilt=0, turn=0, **flat)
    jax.to(988, 992, turn=30, nod=14, eyes=1.7, brow=1.6, mouth=.8, mouthw=1.0)
    jax.to(1010, 1014, turn=0, nod=0, armR=60, outR=60, armL=60, outL=60, **flat)
    # 1032-1134 | "Wednesday just stands there. In the middle."
    cut(1032, milo)
    X = ROUND
    place(milo, 1032, X - 1.02, -3.1, 0, 10, turn=30, eyes=1.0, brow=.9, mouth=.3, mouthw=1.4)
    milo.to(1050, 1054, armL=126, outL=16, mouth=.9, mouthw=1.8)                                # hello?
    wave(milo, 1054, 1078, "armL", 112, 136, 4)
    milo.to(1084, 1090, "SINE", armL=6, outL=5, mouth=.2, mouthw=1.4, eyes=1.2)
    milo.to(1104, 1108, turn=0, **flat)
    # 1134-1236 | "Grandma's retired. He can't come within fifty feet."
    cut(1134, grandma)
    X = PORCH
    place(grandma, 1134, X - .98, -2.42, .02, 6, turn=0, nod=14, legL=80, legR=80, armL=62, armR=62, outL=-10, outR=-10, eyes=.7, brow=.7, mouth=.5, mouthw=1.8)
    grandma.to(1164, 1168, turn=34, nod=0, eyes=.55, brow=-.1, angry=12, mouth=.2, mouthw=1.5)
    grandma.to(1182, 1187, "BACK", armL=150, outL=-20, mouth=.9, eyes=.9)                       # the slipper
    grandma.to(1197, 1200, "QUAD", armL=70, outL=0, lean=12)
    grandma.to(1210, 1215, lean=0, armL=62, outL=-10, turn=10)
    grandma.to(1220, 1224, turn=0, angry=0, eyes=.7, brow=.7, mouth=.8, mouthw=2.0)
    # 1236-1338 | "One Monday a year, he's on holiday. He waved at me. I cried."
    cut(1236, milo)
    X = PIER
    place(milo, 1236, X - 1.02, -3.0, 0, 10, turn=26, eyes=1.7, brow=1.5, mouth=.5, mouthw=1.0)
    milo.to(1264, 1268, turn=0, eyes=1.8, brow=1.7, mouth=.2, mouthw=1.4)                       # me?
    milo.to(1274, 1278, turn=26, armL=110, outL=10, mouth=.6, mouthw=1.7, brow=1.8, eyes=1.3)
    milo.to(1288, 1294, "SINE", turn=6, armL=6, outL=5, brow=1.9, eyes=1.1, mouth=.9, mouthw=1.5, nod=-6, angry=-14)
    wave(milo, 1296, 1336, "mouth", .5, 1.0, 4)
    # 1338-1440 | "But my boss made him employee of the month. Every month."
    cut(1338, boss)
    X = STAGE
    place(boss, 1338, X - 1.0, -3.0, .12, 16, turn=20, armL=84, outL=-20, armR=30, eyes=.9, brow=.9, mouth=.9, mouthw=1.9)
    boss.to(1360, 1366, armL=100, outL=-4)
    boss.to(1370, 1374, armL=70, armR=70, outL=-20, outR=-20)
    for f in range(1376, 1412, 6):
        boss.to(f, f + 3, "SINE", outL=-34, outR=-34)
        boss.to(f + 3, f + 6, "SINE", outL=-8, outR=-8)
    boss.to(1416, 1421, "BACK", turn=0, armL=128, armR=128, outL=-42, outR=-42, mouth=1.5)
    boss.to(1421, 1425, z=.30)
    boss.to(1425, 1429, "QUAD", z=.12)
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


DAYS = {}
FONT = {"M": ("101", "111", "111", "101", "101"), "O": ("111", "101", "101", "101", "111"), "N": ("110", "101", "101", "101", "101"), "T": ("111", "010", "010", "010", "010"), "U": ("101", "101", "101", "101", "111"),
        "E": ("111", "100", "110", "100", "111"), "W": ("101", "101", "111", "111", "101"), "D": ("110", "101", "101", "101", "110"), "H": ("101", "101", "111", "101", "101"), "F": ("111", "100", "110", "100", "100"),
        "R": ("110", "101", "110", "101", "101"), "I": ("111", "010", "010", "010", "111"), "S": ("111", "100", "111", "001", "111"), "A": ("111", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"), "Y": ("101", "101", "010", "010", "010")}
PIVOT = (0, -.15, 1.90)                    # where a day's neck meets its body
# fur, darker fur, what the sign on the belly says, colour of the letters
COATS = {"mon": ("mon", "mond", "MON", "red"), "hol": ("mon", "mond", "MON", "red"), "tue": ("tan", "tand", "TUE", "shadow"), "wed": ("sage", "saged", "WED", "shadow"), "thu": ("kidtop", "bluebill", "FRI", "red"), "thx": ("kidtop", "bluebill", "THU", "shadow"),
         "fri": ("yellow", "hoodie", "FRI", "red"), "sat": ("hoodie", "carrot", "SAT", "bluebill"), "sun": ("scoop", "blush", "SUN", "lilac")}


def eyes(y, z, gap, s, iris, mood, lid):
    """Two big eyes on the front at depth y; the mood is in the eyelids."""
    b, small = [], mood in ("shock", "rage")
    for q in (-1, 1):
        x = q * gap
        b += [((x, y, z), (s, .08, s), iris, .03, None), ((x - q * .03, y - .05, z - (.05 if mood in ("stern", "grin", "sad") else 0)), (s * (.30 if small else .50), .05, s * (.32 if small else .56)), "shadow", .01, None), ((x - q * .03 - .04, y - .08, z + s * .12), (s * .16, .03, s * .16), "white", .005, None)]
        if mood in ("stern", "sleepy", "grin", "sad"):
            b += [((x, y - .07, z + s * .32), (s * 1.12, .10, s * .42), lid, .02, None)]
        if mood in ("stern", "rage", "grin", "sad"):
            t = -1 if mood == "sad" else 1
            b += [((x + q * (j - 1.5) * s * .30, y - .13, z + s * .52 + t * (j - 1.5) * .06), (s * .34, .08, s * .20), "shadow", .01, None) for j in range(4)]
    return b


def mouth(y, z, mood, w=.16):
    """Pixel mouths: smile, frown, flat, open, teeth."""
    if mood in ("happy", "sweet"):
        return [((k * w, y, z + .05 * abs(k) ** 1.5), (w * 1.05, .06, .09), "shadow", .005, None) for k in range(-2, 3)] + ([((0, y + .01, z - .07), (w * 2.2, .06, .10), "red", .02, None)] if mood == "happy" else [])
    if mood == "sad":
        return [((k * w, y, z - .05 * abs(k) ** 1.5), (w * 1.05, .06, .09), "shadow", .005, None) for k in range(-2, 3)]
    if mood == "shock":
        return [((0, y, z), (.30, .06, .34), "shadow", .05, None), ((0, y - .02, z - .10), (.18, .05, .10), "red", .02, None)]
    if mood in ("grin", "rage"):
        h = .24 if mood == "rage" else .15
        return [((0, y, z), (w * 5.4, .06, h + .07), "shadow", .02, None)] + [((k * w, y - .03, z + t * h * .27), (w * .86, .05, h * .46), "white", .01, None) for k in range(-2, 3) for t in (-1, 1)]
    return [((0, y, z), (w * 3.6, .06, .08), "shadow", .005, None)]


def day_parts(kind):
    """Boxes of one day of the week. Front = -Y. body: origin on the ground; head: origin at PIVOT; arm: hangs down from its shoulder; leg: hangs down from the hip."""
    who, _, mood = kind.partition(":")
    mood = mood or "stern"
    fur, dark, text, ink = COATS[who]
    b = [((0, .05, 1.20), (1.44, 1.10, 1.30), fur, .16, None), ((0, .04, .64), (1.26, 1.0, .34), dark, .10, None)]
    b += [((-.55 + k * .22, -.49, 1.90 - .05 * (k % 2)), (.20, .16, .20), dark, .04, None) for k in range(6)]                           # a ragged collar of fur
    b += [((0, -.56, 1.06), (1.10, .10, .62), "white", .04, None), ((0, -.55, 1.42), (1.14, .12, .13), "red" if who in ("mon", "hol", "tue") else dark, .03, None)] + [((q * .32, -.62, 1.44), (.07, .08, .20), "metalb", .02, None) for q in (-1, 1)] + sign(text, 0, -.62, 1.03, .080, ink)
    arm = [((0, 0, -.36), (.38, .42, .84), fur, .10, None), ((0, -.02, -.92), (.46, .50, .40), dark, .10, None)] + [((q * .15, -.16, -1.16), (.11, .16, .14), "cream" if who in ("mon", "hol") else dark, .03, None) for q in (-1, 0, 1)]
    leg = [((0, 0, -.26), (.46, .48, .60), dark, .08, None), ((0, -.10, -.50), (.52, .66, .20), dark, .07, None)] + [((q * .16, -.42, -.52), (.12, .10, .12), "cream" if who in ("mon", "hol") else fur, .03, None) for q in (-1, 0, 1)]
    h = [((0, 0, .50), (1.36, 1.06, 1.08), fur, .18, None)]
    lid, face = [], -.53
    if who in ("mon", "hol"):
        h += [((0, -.10, .16), (1.46, 1.04, .42), fur, .12, None), ((0, -.55, .70), (1.08, .10, .14), dark, .03, None)]
        if who == "mon":
            h += [((q * (.56 + .06 * j), .0, 1.10 + j * .19), (.28 - .06 * j, .28 - .06 * j, .24), "cream", .05, None) for q in (-1, 1) for j in range(3)] + [((k * .22, .0, 1.06 + .05 * (k % 2)), (.20, .5, .20), dark, .05, None) for k in (-1, 0, 1)]
            b += [((0, -.58, 1.78), (.26, .12, .18), "red", .03, None), ((0, -.60, 1.58), (.20, .10, .30), "red", .02, None)]
        else:                                               # off duty: a straw hat, a flower chain and a loud shirt
            h += [((0, 0, 1.08), (2.0, 1.7, .12), "petal", .05, None), ((0, .02, 1.28), (1.24, 1.0, .40), "petal", .10, None), ((0, .02, 1.17), (1.28, 1.04, .14), "red", .03, None)]
            b[0] = ((0, .05, 1.20), (1.48, 1.14, 1.32), "red", .16, None)
            b = [q for q in b if q[2] not in (dark,)] + [((x, -.535, z), (.17, .05, .17), m, .04, None) for x, z, m in ((-.62, 1.66, "petal"), (.62, 1.66, "white"), (-.64, .70, "white"), (.64, .70, "petal"), (-.65, 1.2, "petal"), (.65, 1.2, "white"))]
            b += [((-.60 + k * .15, -.60, 1.86 - .20 * math.cos((k - 4) * .38)), (.17, .15, .17), ("scoop", "white", "lilac")[k % 3], .05, None) for k in range(9)]
            arm[0] = ((0, 0, -.28), (.44, .48, .66), "red", .10, None)
        h += [((q * .29, -.57, .42), (.36, .05, .09), "lilac", .02, None) for q in (-1, 1)] + mouth(-.66, .17, mood, .17)
        h += eyes(-.58, .68, .29, .40, "white", mood, dark)
        lid = [((q * .29, -.66, .68), (.44, .20, .44), dark, .03, None) for q in (-1, 1)]
        return b, h, arm, leg, lid
    if who == "tue":                                        # the most normal hair in the world
        h += [((0, .02, 1.08), (1.38, 1.08, .20), "oak", .05, None), ((-.30, -.52, .98), (.74, .10, .16), "oak", .03, None)]
    if who == "wed":                                        # a bowl cut, and nothing going on inside
        h += [((0, .02, 1.06), (1.44, 1.14, .26), "saged", .07, None), ((0, -.54, .92), (1.40, .12, .16), "saged", .03, None)]
    if who == "sun":
        h += [((-.44 + .15 * math.cos(a), -.42, 1.10 + .15 * math.sin(a)), (.17, .14, .17), "white", .05, None) for a in (math.pi * k / 3 for k in range(6))] + [((-.44, -.50, 1.10), (.16, .10, .16), "yellow", .04, None)] + [((q * .52, 0, 1.10), (.34, .30, .28), "scoop", .10, None) for q in (-1, 1)]
        h += [((q * .50, -.55, .34), (.20, .04, .12), "red" if mood == "rage" else "pinknose", .02, None) for q in (-1, 1)]
    if who == "sat":
        a_ = [math.pi * k / 8 for k in range(16)]
        b += [((.92 * math.cos(a), .02 + .78 * math.sin(a), .74), (.40, .40, .34), "white" if k % 4 < 2 else "red", .12, None) for k, a in enumerate(a_)]
        h += [((q * .29, -.58, .66), (.50, .12, .44), "bluebill", .04, None) for q in (-1, 1)] + [((q * .29, -.63, .66), (.38, .06, .32), "tear", .03, None) for q in (-1, 1)] + [((.80, -.1, .80), (.13, .13, 1.1), "lime", .03, None), ((.72, -.34, .24), (.13, .50, .13), "lime", .03, None)] + [((q * .30, .1, 1.12), (.26, .5, .20), "petal", .05, None) for q in (-1, 0, 1)]
        return b, h + mouth(-.56, .22, "happy"), arm, leg, []
    if who == "fri":
        h += [((q * .32, -.58, .66), (.56, .12, .36), "shadow", .04, None) for q in (-1, 1)] + [((0, -.58, .78), (1.30, .10, .09), "shadow", .02, None)] + [((q * .32 - .12, -.65, .72), (.16, .03, .07), "white", .01, None) for q in (-1, 1)]
        h += [((0, 0, 1.08 + k * .17), (.62 - k * .13, .62 - k * .13, .19), ("red", "kidtop")[k % 2], .03, None) for k in range(4)] + [((0, 0, 1.78), (.20, .20, .20), "white", .07, None)]
        return b, h + mouth(-.56, .22, "happy", .19), arm, leg, []
    if who == "thu":                                        # cheap sunglasses and a borrowed sign
        h += [((q * .27, -.58, .66), (.40, .08, .24), "shadow", .02, None) for q in (-1, 1)] + [((0, -.58, .74), (.90, .07, .06), "shadow", .02, None), ((0, .0, 1.09), (.26, .26, .20), "red", .03, None), ((0, .0, 1.24), (.16, .16, .16), "white", .03, None)]
        return b, h + mouth(-.56, .22, "happy", .17), arm, leg, []
    h += mouth(-.56, .20, mood) + eyes(-.55, .64, .28, .38, "white", mood, dark)
    lid = [((q * .28, -.63, .64), (.42, .20, .42), dark, .03, None) for q in (-1, 1)]
    return b, h, arm, leg, lid


def day(kind, f0, f1, path, s=1.0, yaw=0.0, arms=((0, 8),), armr=None, fwd=((0, 0),), fwdr=None, nod=(), turn=(), tilt=(), walk=(), lean=(), roll=(), legs=True, item=None, blink=True):
    """One day of the week for one shot. path = [(frame, (x, y, z), interpolation)], arms / armr = [(frame, degrees out)] (r = the one on the right of the picture),
    fwd / fwdr = [(frame, degrees forward)], nod / turn / tilt / lean / roll = [(frame, degrees)], walk = [(first, last frame)], item = a prop for the right hand. Returns (root, head)."""
    if kind not in DAYS:
        DAYS[kind] = []
        for n, q in zip(("body", "head", "arm", "leg", "lid"), day_parts(kind)):
            o = build_boxes("Day_" + n, q) if q else None
            if o:
                show(o, END + 9, END + 10)
            DAYS[kind].append(o and o.data)
    body_, head_, arm_, leg_, lid_ = DAYS[kind]
    root = bpy.data.objects.new("Day", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    if isinstance(yaw, (int, float)):
        root.rotation_euler = (0, 0, math.radians(yaw))
    else:
        keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in yaw])

    def part(k, mesh, parent, loc, *spans):
        o = bpy.data.objects.new("Day_" + k, mesh)
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = parent, loc
        return show(o, *(spans or (f0, f1)))

    body = part("body", body_, root, (0, 0, 0))
    rol, up = [(f0, 0, "SINE")], [(f0, 0, "SINE")]
    for a, b in walk:
        rol += [(f, math.radians(5) * (-1) ** i, "SINE") for i, f in enumerate(range(a, b, 6))] + [(b, 0, "SINE")]
        up += [(f, .09 * (i % 2), "SINE") for i, f in enumerate(range(a, b, 3))] + [(b, 0, "SINE")]
    keys(body, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in roll] or rol)
    keys(body, "location", 2, up)
    if lean:
        keys(body, "rotation_euler", 0, [(f, math.radians(a), "BACK") for f, a in lean])
    head = part("head", head_, body, PIVOT)
    for axis, q in ((0, nod), (2, turn), (1, tilt)):
        if q:
            keys(head, "rotation_euler", axis, [(f, math.radians(a), "BACK") for f, a in q])
    if lid_ and blink:
        r = random.Random(f0 + len(DAYS))
        spans, f = [], f0 + r.randint(12, 26)
        while f < f1 - 4:
            spans.append((f, f + 3))
            f += r.randint(26, 52)
        if spans:
            part("lid", lid_, head, (0, 0, 0), *spans)
    if legs:
        for i, side in enumerate((-1, 1)):
            leg = part("leg", leg_, root, (side * .36, .05, .60))
            pts = [(f0, 0, "SINE")]
            for a, b in walk:
                pts += [(f, math.radians(30) * (-1) ** (k + i), "SINE") for k, f in enumerate(range(a, b, 6))] + [(b, 0, "SINE")]
            keys(leg, "rotation_euler", 0, pts)
    for side in (-1, 1):
        w = part("arm", arm_, body, (side * .86, .0, 1.72))
        keys(w, "rotation_euler", 1, [(f, -side * math.radians(a), "BACK") for f, a in (armr if armr and side == 1 else arms)])
        keys(w, "rotation_euler", 0, [(f, -math.radians(a), "BACK") for f, a in (fwdr if fwdr and side == 1 else fwd)])
        if item and side == 1:
            item.parent, item.location = w, (0, -.20, -1.10)
            show(item, f0, f1)
    return root, head


def grow(root, pts):
    for a in range(3):
        keys(root, "scale", a, pts)
    return root


def drops(mat, n, f0, step, src, dst, size, spread, high, seed=0, fall=14):
    """Little things that fly from one place to another in an arc."""
    r = random.Random(seed + f0)
    for k in range(n):
        o = build_boxes("Drop", [((0, 0, 0), size, mat if isinstance(mat, str) else r.choice(mat), .015, None)])
        f, e = f0 + k * step, [d + r.uniform(-1, 1) * w for d, w in zip(dst, spread)]
        m = [(a + b) / 2 for a, b in zip(src, e)]
        keyvec(o, "location", [(f, src, "QUART"), (f + fall // 2, (m[0], m[1], max(src[2], e[2]) + high * r.uniform(.6, 1.1)), "QUAD"), (f + fall, tuple(e), "CONSTANT")])
        keys(o, "rotation_euler", 0, [(f, 0, "LINEAR"), (f + fall, r.uniform(-9, 9), "CONSTANT")])
        show(o, f, f + fall + 2)


def confetti(n, f0, f1, X, y=-2.4, top=5.4, half=2.0, seed=0):
    """Paper rain."""
    r = random.Random(seed + f0)
    for _ in range(n):
        o = build_boxes("Drop_paper", [((0, 0, 0), (.10, .02, .10), r.choice(("red", "yellow", "kidtop", "lime", "scoop")), .002, None)])
        x, f = X + r.uniform(-half, half), r.randint(f0, max(f0, f1 - 34))
        q = y + r.uniform(-.7, 1.2)
        keyvec(o, "location", [(f, (x, q, top + r.uniform(0, .8)), "LINEAR"), (f + 40, (x + r.uniform(-.7, .7), q, .03), "CONSTANT")])
        for a in (0, 2):
            keys(o, "rotation_euler", a, [(f, r.uniform(0, 6), "LINEAR"), (f + 40, r.uniform(8, 16), "CONSTANT")])
        show(o, f, f1)


def roof_boxes():
    """The roof of my house: steps of tiles with a gable; origin in the middle of its bottom edge."""
    b = [((0, .15, .10), (6.3, 3.0, .24), "white", .04, None)]
    for k in range(6):
        w = 6.0 - k * 1.0
        b += [((0, .15, .40 + k * .42), (w, 2.8 - .06 * k, .44), "roof_red", .05, None), ((0, -1.28 + .03 * k, .40 + k * .42), (w - .7, .10, .42), "cream", .02, None)] if w > .8 else [((0, .15, .40 + k * .42), (w, 2.8 - .06 * k, .44), "roof_red", .05, None)]
    b += [((0, -1.34, 1.15), (.92, .10, .92), "white", .03, None), ((0, -1.39, 1.15), (.72, .08, .72), "glass", .02, "fit"), ((1.75, .4, 1.9), (.60, .60, 1.7), "brickred", .04, None), ((1.75, .4, 2.75), (.76, .76, .20), "stone", .03, None)]
    return b


def tie(name="Tie", s=1.0):
    return build_boxes(name, [((0, 0, 0), (.26 * s, .12 * s, .18 * s), "red", .03 * s, None), ((0, -.01, -.22 * s), (.20 * s, .08 * s, .30 * s), "red", .02 * s, None), ((0, -.01, -.46 * s), (.28 * s, .08 * s, .24 * s), "red", .03 * s, None)])


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo = cast["milo"]
    X = HOME
    giant = dict(s=1.55, legs=False)
    # 1: he takes the roof
    roof = build_boxes("Roof", roof_boxes(), jitter=.05)
    keyvec(roof, "location", [(0, (X, 1.4, 5.7), "QUAD"), (5, (X + .5, 4.2, 8.6), L), (22, (X + 5.0, 20, 12), C), (606, (X, 0, 2.92), C), (690, (X, 0, 2.92), "SINE"), (693, (X, 0, 3.02), "SINE"), (696, (X, 0, 2.92), "SINE"), (704, (X, 0, 2.92), "SINE"), (707, (X, 0, 3.08), "SINE"), (710, (X, 0, 2.92), "SINE"), (722, (X, 0, 2.92), "QUAD"), (732, (X, .35, 3.9), "QUAD"), (743, (X, 1.3, 5.5), C)])
    keys(roof, "rotation_euler", 0, [(0, .20, L), (22, -2.6, C), (606, 0, C), (722, 0, "SINE"), (743, .18, C)])
    keys(roof, "rotation_euler", 1, [(0, 0, L), (22, .8, C), (606, 0, C), (690, 0, L), (693, .03, L), (696, -.02, L), (704, 0, L), (707, -.04, L), (710, 0, C)])
    show(roof, (0, 24), (612, SHORT))
    G = (X + .15, 2.35)
    day("mon:rage", 0, 26, [(0, (*G, .15), "QUAD"), (8, (*G, .45), C)], arms=((0, 146), (4, 150), (13, 14)), fwd=((0, 0), (6, 0), (13, 84)), nod=((0, 10), (9, 24), (17, 16)), lean=((0, -4), (8, 12), (16, 6)), turn=((0, 0), (12, -10)), **giant)
    day("mon:grin", 26, 60, [(26, (*G, .45), C)], arms=((26, 14),), fwd=((26, 84),), nod=((26, 16), (30, 6), (44, 20)), lean=((26, 6), (34, 12)), turn=((26, -10), (44, -14)), **giant)
    dust(1, (X, .8, 3.0), 26, 2.6, .24, "roof_red", 1)
    dust(3, (X - .3, .4, 2.9), 16, 2.2, .18, "wool2", 2)
    dust(12, (X, .6, 2.9), 14, 1.8, .18, "brickred", 3)
    # 2: he brought work
    day("mon:grin", 60, 120, [(60, (*G, .45), C)], arms=((60, 14),), fwd=((60, 84),), fwdr=((60, 150), (71, 150), (75, 104), (84, 104), (90, 150), (98, 150), (102, 112), (112, 84)), nod=((60, 0), (72, 26), (90, 6), (99, 26), (108, 14)), lean=((60, 4), (72, 16), (90, 6), (99, 16)), turn=((60, 0), (72, 10), (104, -14)), **giant)
    for k, (f, z) in enumerate(((66, .10), (92, 1.22))):
        q = random.Random(k)
        heap = build_boxes("Papers", [((q.uniform(-.05, .05), q.uniform(-.05, .05), .07 + j * .14), (.86, .66, .13), "white" if j % 4 else ("petal", "kidtop", "scoop")[j // 4 % 3], .012, None) for j in range(8)])
        keyvec(heap, "location", [(f, (X + .86, -1.8, 5.2), "QUAD"), (f + 8, (X + .86, -1.8, z), C)])
        show(heap, f, 120)
        dust(f + 8, (X + .86, -2.1, z), 12, 1.5, .15, "white", k)
        drops("white", 7, f + 8, 0, (X + .86, -2.1, z + 1.0), (X + .3, -2.9, .2), (.26, .02, .34), (1.4, .5, .05), .9, k, 20)
    # 3: friday
    X = BOWL
    day("fri", 126, 186, [(126, (X + 4.4, -1.9, 0), "QUART"), (136, (X + .84, -1.9, 0), C), (174, (X + .84, -1.9, 0), "QUAD"), (182, (X + 5.0, -1.9, 0), C)], s=.90, yaw=((126, -30), (136, -14), (172, -14), (176, 30)), arms=((126, 40), (136, 150), (142, 30), (148, 150), (154, 30), (160, 150), (166, 20)), armr=((126, 100), (136, 20), (142, 150), (148, 30), (154, 150), (160, 30), (168, 130)), roll=((126, 14), (136, -8), (142, 8), (148, -8), (154, 8), (160, -8), (166, 0), (176, -12)), nod=((126, 0), (136, 8), (148, -4), (160, 8)))
    confetti(46, 132, 186, X, -2.4)
    ball = build_boxes("Disco_ball", [((.52 * math.cos(a) * math.cos(b), .52 * math.sin(a) * math.cos(b), .52 * math.sin(b)), (.19, .19, .17), ("white", "tear", "halo")[(i + j) % 3], .02, None) for j, b in enumerate((-1.2, -.8, -.4, 0, .4, .8, 1.2)) for i, a in enumerate(math.pi * k / 8 for k in range(16))])
    ball.location = (X - .3, -.6, 5.0)
    keys(ball, "rotation_euler", 2, [(120, 0, L), (186, 6, C)])
    show(ball, 120, 186)
    lane = build_boxes("Bowling_ball", disc(0, 0, 0, .5, .46, "red", .10))
    keyvec(lane, "location", [(120, (X - .1, -2.2, .30), L), (146, (X - .1, 1.6, .30), C)])
    keys(lane, "rotation_euler", 0, [(120, 0, L), (146, -9, C)])
    show(lane, 120, 148)
    dust(145, (X - .1, 1.5, .4), 12, 1.4, .18, "white", 4)
    # 4: saturday
    X = BEACH
    day("sat", 192, 230, [(192, (X - 5.2, -1.6, 0), "QUART"), (201, (X + .90, -1.9, 0), C), (221, (X + .90, -1.9, 0), "QUAD"), (228, (X + 7.0, -1.6, 0), C)], s=.86, yaw=((192, 60), (201, -12), (218, -12), (222, 70)), arms=((192, 40), (202, 130), (206, 100), (210, 136), (214, 100), (218, 130), (222, 60)), roll=((192, 18), (201, -10), (207, 6), (213, -6), (219, 0), (223, 18)), nod=((192, 0), (202, 10), (208, -6), (214, 8)))
    dust(200, (X + .9, -2.2, .1), 24, 2.2, .22, "sand", 1)
    dust(222, (X + 1.2, -2.0, .1), 26, 2.4, .24, "sand", 2)
    cone = [((0, 0, -.16 + j * .10), (.10 + .05 * j, .10 + .05 * j, .11), "bread", .01, None) for j in range(4)] + [((0, 0, .26), (.30, .30, .22), "scoop", .08, None), ((.02, 0, .42), (.24, .24, .20), "wool2", .08, None)]
    hold(build_boxes("Cone", cone), milo, "Arm.L", (0, -.80, .12), (math.radians(-80), 0, 0), 186, 223)
    drops(("scoop", "wool2"), 8, 222, 0, (X - .6, -3.4, 1.5), (X - .2, -3.7, .05), (.12, .12, .12), (.6, .2, 0), .5, 3, 14)
    # 5: sunday
    X = GARDEN
    day("sun:sweet", 252, 294, [(252, (X + .90, -1.9, 0), C)], s=.86, yaw=-14, arms=((252, 40), (262, 70), (272, 40), (282, 70)), roll=((252, 5), (262, -5), (272, 5), (282, -5), (292, 0)), nod=((252, 6), (272, -4), (290, 4)), tilt=((252, 8), (266, -8), (280, 8), (290, 0)))
    root, _ = day("sun:rage", 294, 324, [(294, (X + .90, -1.9, 0), "QUART"), (302, (X + .74, -2.05, 0), C)], s=.86, yaw=-16, arms=((294, 40), (300, 130), *((304 + j * 4, (112, 136)[j % 2]) for j in range(5))), nod=((294, -20), (300, 22), (306, 10)), lean=((294, -8), (301, 14)), turn=((294, 0), *((300 + j * 3, (5, -5)[j % 2]) for j in range(8))))
    grow(root, [(294, .86, "BACK"), (302, 1.06, C)])
    hand = build_boxes("Clock_hand", [((0, 0, .26), (.13, .05, .66), "red", .02, None), ((0, 0, .60), (.24, .05, .13), "red", .02, None), ((0, -.02, 0), (.20, .07, .20), "shadow", .04, None)])
    hand.location = (X - .10, -.05, 4.05)
    keys(hand, "rotation_euler", 1, [(252, math.radians(60), "SINE"), (286, math.radians(140), "BACK"), (293, math.radians(180), C)])
    show(hand, 252, 324)
    rays = build_boxes("Clock_rays", [((math.cos(a) * d, 0, math.sin(a) * d), (.11, .04, .11), "lityellow", .02, None) for a in (math.pi * q / 8 for q in range(16)) for d in (1.15, 1.32)])
    rays.location = (X - .10, .1, 4.05)
    grow(rays, [(292, .7, "BACK"), (297, 1.0, C)])
    show(rays, (292, 296), (299, 303), (306, 310))
    drops(("petal", "scoop", "white"), 26, 295, 0, (X + .8, -2.3, .4), (X + .5, -3.1, .1), (.14, .14, .08), (1.8, .6, 0), 2.2, 4, 22)
    # 6 + 9 + 10: tuesday
    X = BUS
    Q = (X + .62, -2.25)
    day("tue:sweet", 324, 360, [(324, (*Q, 0), C)], s=.62, yaw=-10, arms=((324, 10),), armr=((324, 20), (330, 140), *((334 + j * 4, (112, 146)[j % 2]) for j in range(6))), nod=((324, 0), (332, -6)), tilt=((324, 0), (332, 8)))
    day("tue:sad", 360, 384, [(360, (*Q, 0), C)], s=.62, yaw=-10, arms=((360, 10),), armr=((360, 130), (366, 8)), nod=((360, -6), (368, 24)))
    day("tue:sweet", 504, 530, [(504, (*Q, 0), C)], s=.62, yaw=-6, arms=((504, 10), (508, 10)), fwd=((504, 10), (520, 10), (525, 120)), nod=((504, 0), (512, -14), (522, -4), (526, 18)))
    t = tie("Tie_new", .62)
    keyvec(t, "location", [(504, (Q[0], -2.72, 5.4), "SINE"), (524, (Q[0], -2.72, 1.12), C)])
    keys(t, "rotation_euler", 1, [(504 + j * 5, (.5, -.5)[j % 2], "SINE") for j in range(4)] + [(524, 0, C)])
    glow = build_boxes("Tie_glow", [((math.cos(a) * d, .1, -.18 + math.sin(a) * d), (.07, .03, .07), "halo", .01, None) for a in (math.pi * q / 6 for q in range(12)) for d in (.42, .54)])
    glow.parent = t
    show(glow, 504, 524)
    show(t, 504, 564)
    day("tue:shock", 530, 558, [(530, (*Q, 0), C)], s=.62, yaw=-6, arms=((530, 20), (534, 60)), fwd=((530, 100), (534, 40)), nod=((530, 10), (533, -8), (544, 24)), roll=[(530 + j * 2, (4, -4)[j % 2]) for j in range(14)])
    root, _ = day("tue:rage", 558, 572, [(558, (*Q, 0), C)], s=.62, yaw=-6, arms=((558, 60), (566, 110)), nod=((558, 24), (564, -14)), roll=[(558 + j * 2, (6, -6)[j % 2]) for j in range(7)])
    grow(root, [(558, .62, "QUART"), (564, .78, "QUART"), (572, .92, C)])
    root, _ = day("mon:rage", 572, 612, [(572, (Q[0] + .16, -1.95, 0), C)], s=.90, yaw=-14, arms=((572, 60), (578, 140), *((582 + j * 4, (118, 144)[j % 2]) for j in range(4)), (600, 40)), fwd=((572, 0), (596, 0), (601, 50)), nod=((572, 20), (578, -16), (592, 16)), lean=((572, 10), (578, -8), (594, 14)))
    grow(root, [(572, .80, "BACK"), (580, 1.10, C)])
    dust(571, (Q[0], -2.4, .8), 34, 2.2, .24, "wool2", 5)
    dust(572, (Q[0], -2.3, 1.4), 20, 2.0, .20, "mon", 6)
    drops(("tan", "tand"), 18, 571, 0, (Q[0], -2.4, 1.4), (Q[0], -2.9, .1), (.16, .16, .16), (1.6, .5, 0), 1.6, 5, 20)
    # 7: you're fired
    X = HALL
    crate = build_boxes("Crate", [((0, 0, 0), (1.0, .66, .50), "cardboard", .04, None), ((0, -.01, .26), (1.04, .70, .06), "oak", .02, None), ((-.26, .0, .44), (.26, .26, .34), "red", .04, None), ((.22, 0, .42), (.34, .10, .34), "gold", .03, None), ((.22, -.06, .42), (.24, .03, .24), "kidtop", .01, None), ((.0, .12, .62), (.10, .10, .5), "lime", .03, None)])
    crate.parent = None
    root, head = day("mon:sad", 384, 450, [(384, (X + .92, -2.05, 0), C), (424, (X + .92, -2.05, 0), L), (450, (X + 1.7, -2.9, 0), C)], s=.88, yaw=((384, -16), (420, -16), (428, 34)), walk=((424, 450),), arms=((384, -6),), fwd=((384, 66),), nod=((384, 0), (392, 26), (404, 26), (410, 10), (424, 30)), turn=((384, 0), (404, 0), (410, -16), (424, 0)))
    crate.parent, crate.location = root, (0, -1.10, 1.02)
    show(crate, 384, 450)
    confetti(30, 390, 450, X, -1.6)
    # 8: the best week
    X = CASTLE
    hop = [(450 + j * 8, (X + 1.0, -1.7, (.72, 1.75)[j % 2]), "SINE") for j in range(8)]
    day("fri", 450, 504, hop, s=.66, yaw=-12, arms=[(450 + j * 8, (40, 150)[j % 2]) for j in range(8)], roll=[(450 + j * 8, (-8, 8)[j % 2]) for j in range(8)])
    hop = [(450 + j * 9, (X - .05, -.9, (.72, 1.9)[(j + 1) % 2]), "SINE") for j in range(7)]
    day("sun:sweet", 450, 504, hop, s=.60, yaw=0, arms=[(450 + j * 9, (150, 40)[j % 2]) for j in range(7)])
    confetti(44, 450, 504, X, -2.2)
    # 11 + 12: he doesn't use doors
    X = HOME
    lock = build_boxes("Lock", [((0, 0, 0), (.62, .16, .50), "gold", .06, None), ((0, -.09, -.02), (.12, .04, .20), "shadow", .02, None), ((0, .02, .46), (.50, .10, .11), "metal", .03, None)] + [((s * .20, .02, .34), (.10, .10, .28), "metal", .02, None) for s in (-1, 1)])
    lock.location = (X + .86, WALL - .30, 1.20)
    grow(lock, [(638, .2, "BACK"), (645, 1.0, C)])
    show(lock, 638, SHORT)
    for k, z in enumerate((.72, 1.72)):
        bar = build_boxes("Bar", [((0, 0, 0), (1.6, .10, .20), "oak", .03, None)] + [((s * .68, -.06, 0), (.08, .04, .08), "metalb", .01, None) for s in (-1, 1)])
        keyvec(bar, "location", [(646 + k * 5, (X + 2.6, WALL - .5, z + 1.0), "QUART"), (651 + k * 5, (X + .86, WALL - .24, z), C)])
        bar.rotation_euler = (0, (.10, -.12)[k], 0)
        show(bar, 646 + k * 5, SHORT)
    dust(643, (X + .86, .2, 1.2), 10, .9, .12, "spark", 7)
    for k, f in enumerate((690, 704, 722)):
        dust(f, (X, -.6, 2.9), (8, 10, 26)[k], 2.2, (.12, .14, .22)[k], ("wool2", "wool2", "roof_red")[k], k)
    day("mon:rage", 712, SHORT, [(712, (*G, -4.6), "SINE"), (722, (*G, -2.4), "QUAD"), (743, (*G, .1), C)], arms=((712, 146),), nod=((712, 10),), **giant)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, dave, grandma, boss = (cast[n] for n in ("milo", "dave", "grandma", "boss"))
    # --- the elevator
    X = LIFT
    day("mon:grin", 744, 840, [(744, (X + 4.4, -2.0, 0), L), (764, (X + .92, -2.0, 0), C)], s=.84, yaw=((744, -80), (762, -80), (768, -10)), walk=((744, 764),), arms=((744, 6), (782, 6), (786, 54), (790, 20), (794, 54), (798, 6)), nod=((744, 0), (770, 0), (774, 10), (800, 4), (816, -14), (820, 6), (824, -10), (828, 4)), turn=((744, 0), (768, -28), (812, -28)), lean=((744, 0), (782, 0), (786, 8), (800, 0)))
    # --- off sick
    X = WARD
    lap = build_boxes("Laptop", [((0, -.02, 0), (.84, .58, .06), "metal", .02, None), ((0, .27, .28), (.84, .05, .56), "metal", .02, None), ((0, -.02, .035), (.72, .40, .01), "metalb", .003, None)])
    keyvec(lap, "location", [(840, (X + 3.9, -3.05, 1.12), "QUART"), (852, (X + .72, -3.05, 1.12), C), (872, (X + .72, -3.05, 1.12), "QUART"), (879, (X - .85, -2.12, 1.28), "QUAD"), (883, (X - .85, -2.12, 1.02), C)])
    keys(lap, "rotation_euler", 2, [(840, .5, "SINE"), (879, math.pi, C)])
    show(lap, 840, 936)
    day("mon:grin", 840, 936, [(840, (X + 4.2, -2.2, 0), "QUART"), (852, (X + 1.10, -2.1, 0), C)], s=.86, yaw=((840, -70), (850, -70), (858, -26)), walk=((840, 852),), arms=((840, 4),), fwd=((840, 58), (870, 58), (875, 104), (884, 70), (892, 8)), nod=((840, 0), (874, 20), (890, 4)), tilt=((840, 0), (892, 0), (898, 12)))
    pulse = lambda flat: [((X - .14 + k * .055, -.24, 2.35 + (0 if flat else (0, 0, .02, 0, -.06, .22, -.14, .03, 0, 0, .04, 0, 0, 0, 0)[k])), (.06, .03, .045 if flat or k not in (4, 5, 6) else .12), "red" if flat else "litgreen", .002, None) for k in range(15)]
    show(build_boxes("Pulse", pulse(0)), *[(f, min(f + 9, 884)) for f in range(840, 884, 12)])
    show(build_boxes("Pulse_flat", pulse(1)), 884, 936)
    # --- basically friday
    X = CAFE
    P = (X + .90, -2.0, 0)
    day("thu", 936, 988, [(936, P, C)], s=.86, yaw=-16, arms=((936, 10), (944, 120), (950, 20), (956, 120), (962, 20)), armr=((936, 10), (944, 20), (950, 120), (956, 20), (962, 60)), roll=((936, 0), (944, 7), (950, -7), (956, 7), (962, 0)), nod=((936, 0), (944, 8), (956, -4), (966, 4)), turn=((936, 0), (964, -10)))
    day("thx:shock", 988, 1032, [(988, P, C)], s=.86, yaw=-16, arms=((988, 60), (992, 24)), nod=((988, 4), (994, 24), (1008, 0)), turn=((988, -10), (1008, -10), (1014, 24)))
    card = build_boxes("Card", [((0, 0, 0), (.98, .04, .56), "white", .01, None)] + [((p_[0], -.04, p_[2]), d, m, v, u) for p_, d, m, v, u in sign("FRI", 0, 0, 0, .07, "red")])
    keyvec(card, "location", [(986, (X + .76, -2.62, .92), "SINE"), (996, (X + .60, -2.95, .75), "SINE"), (1006, (X + .86, -3.10, .04), C)])
    keys(card, "rotation_euler", 0, [(986, 0, "SINE"), (1006, -1.5, C)])
    show(card, 986, 1032)
    shade = build_boxes("Shades", [((q * .24, 0, 0), (.36, .08, .22), "shadow", .02, None) for q in (-1, 1)] + [((0, 0, .08), (.80, .06, .06), "shadow", .02, None)])
    keyvec(shade, "location", [(986, (X + .72, -2.72, 2.12), "QUAD"), (997, (X + .45, -3.15, .10), "QUAD"), (1001, (X + .40, -3.2, .30), "QUAD"), (1005, (X + .36, -3.25, .08), C)])
    keys(shade, "rotation_euler", 1, [(986, 0, L), (1005, 6.6, C)])
    show(shade, 986, 1032)
    # --- wednesday
    X = ROUND
    day("wed", 1032, 1134, [(1032, (X + .10, 1.9, .5), C)], s=1.12, yaw=0, arms=((1032, 4),), blink=True)
    for k, m in enumerate(("red", "petal", "kidtop", "lime")):
        car = build_boxes("Car", car_boxes(m))
        a0 = math.pi / 2 * k + .5
        pts = [(1032 + j * 6, a0 + j * .32) for j in range(18)]
        keyvec(car, "location", [(f, (X + 4.3 * math.cos(a), 2.0 + 3.0 * math.sin(a), 0), L) for f, a in pts])
        keys(car, "rotation_euler", 2, [(f, math.atan2(3.0 * math.cos(a), -4.3 * math.sin(a)) + math.pi / 2 + 2 * math.pi * round((a - math.atan2(3.0 * math.cos(a), -4.3 * math.sin(a))) / (2 * math.pi)), L) for f, a in pts])
        show(car, 1032, 1134)
    # --- grandma is retired
    X = PORCH
    needle = [((q * .10, 0, .10), (.03, .03, .62), "metalb", .005, None) for q in (-1, 1)] + [((0, .02, -.10), (.44, .06, .40), "red", .03, None), ((0, .02, -.32), (.46, .07, .12), "petal", .03, None)]
    knit = build_boxes("Knitting", needle)
    knit.location = (X - .98, -3.02, 1.0)
    keys(knit, "rotation_euler", 1, [(1134 + j * 3, (.14, -.14)[j % 2], "SINE") for j in range(16)])
    show(knit, 1134, 1182)
    ball = build_boxes("Yarn", disc(0, 0, 0, .40, .36, "red", .10))
    show(at(ball, X - .35, -3.2, .20, 0, 1134, 1236), 1134, 1236)
    slip = lambda n: build_boxes(n, [((0, -.05, 0), (.24, .56, .10), "scoop", .03, None), ((0, -.18, .10), (.25, .26, .16), "lilac", .05, None), ((0, -.20, .20), (.12, .12, .08), "wool2", .03, None)])
    hold(slip("Slipper"), grandma, "Arm.L", (0, -.76, .10), (math.radians(-90), 0, 0), 1182, 1200)
    s2 = slip("Slipper_air")
    keyvec(s2, "location", [(1200, (X - .55, -2.9, 1.75), L), (1206, (X + .98, -2.72, 2.30), "QUAD"), (1216, (X + .75, -3.3, .10), C)])
    keys(s2, "rotation_euler", 1, [(1200, 0, L), (1206, 9, L), (1216, 12.6, C)])
    show(s2, 1200, 1236)
    P = (X + 1.10, -2.0, 0)
    day("mon:grin", 1134, 1176, [(1134, (X + 4.0, -2.0, 0), L), (1156, P, C)], s=.82, yaw=((1134, -80), (1156, -80), (1162, -24)), walk=((1134, 1156),), arms=((1134, 6),), nod=((1134, 0), (1160, 10)), lean=((1134, 0), (1160, 10)))
    day("mon:shock", 1176, 1206, [(1176, P, "QUART"), (1184, (X + 1.22, -1.9, 0), C)], s=.82, yaw=-24, arms=((1176, 20), (1182, 130)), nod=((1176, 10), (1182, -10)), lean=((1176, 10), (1182, -10)))
    day("mon:sad", 1206, 1236, [(1206, (X + 1.22, -1.9, 0), C), (1214, (X + 1.22, -1.9, 0), "QUAD"), (1234, (X + 4.4, -1.8, 0), C)], s=.82, yaw=((1206, -24), (1212, -24), (1217, 70)), walk=((1214, 1234),), arms=((1206, 60), (1216, 120)), nod=((1206, -34), (1212, 8)), lean=((1206, -16), (1213, 4)))
    dust(1206, (X + 1.0, -2.7, 2.3), 14, 1.2, .14, "spark", 8)
    # --- a holiday
    X = PIER
    drink = build_boxes("Drink", [((0, 0, 0), (.34, .34, .40), "bread", .08, None), ((0, 0, .20), (.28, .28, .06), "white", .02, None), ((.06, 0, .40), (.05, .05, .44), "red", .01, None), ((-.10, 0, .36), (.40, .40, .06), "kidtop", .02, None), ((-.10, 0, .24), (.03, .03, .30), "oak", .005, None)])
    drink.rotation_euler = (math.radians(70), 0, 0)
    day("hol:happy", 1236, 1338, [(1236, (X + .92, -2.0, 0), C)], s=.86, yaw=-14, arms=((1236, 14), (1252, 14), (1258, 140), *((1263 + j * 6, (112, 146)[j % 2]) for j in range(7)), (1310, 20)), armr=((1236, 10),), fwdr=((1236, 70),), item=drink, roll=((1236, 4), (1256, -4), (1276, 4), (1296, -4), (1316, 4)), tilt=((1236, 0), (1256, 8), (1282, -6), (1306, 6)), nod=((1236, 4), (1258, -4)))
    for k in range(3):
        drops("tear", 10, 1290 + k, 4, (X - 1.14 + .15 * k, -3.32, 1.55), (X - 1.12 + .12 * k, -3.6, .03), (.07, .07, .10), (.25, .1, 0), .25, 9 + k, 12)
    # --- employee of the month
    X = STAGE
    cup = build_boxes("Cup", [((0, 0, -.22), (.36, .30, .14), "shadow", .03, None), ((0, 0, -.08), (.12, .12, .20), "gold", .02, None), ((0, 0, .16), (.44, .34, .34), "gold", .08, None), ((0, 0, .34), (.50, .40, .08), "gold", .03, None)] + [((s * .30, 0, .18), (.10, .10, .26), "gold", .03, None) for s in (-1, 1)])
    keyvec(cup, "location", [(1338, (X - .28, -3.05, 1.50), "SINE"), (1360, (X - .28, -3.05, 1.50), "SINE"), (1368, (X + .30, -3.0, 1.62), "QUART"), (1378, (X + .90, -2.12, 2.98), C)])
    show(cup, 1338, 1440)
    day("mon:sleepy", 1338, 1372, [(1338, (X + .92, -2.0, 0), C)], s=.86, yaw=-14, arms=((1338, 6),), fwd=((1338, 0), (1358, 0), (1365, 70)), nod=((1338, 0), (1354, 14)), turn=((1338, 0), (1352, -14)))
    day("mon:grin", 1372, 1440, [(1372, (X + .92, -2.0, 0), C)], s=.86, yaw=-14, arms=((1372, 20), (1379, 142), *((1383 + j * 5, (118, 146)[j % 2]) for j in range(11))), nod=((1372, 14), (1378, 0)))
    confetti(50, 1374, 1440, X, -2.4, 6.2)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (HOME, BOWL, BEACH, GARDEN, BUS, HALL, CASTLE, LIFT, WARD, CAFE, ROUND, PORCH, PIER, STAGE)]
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
    S(0, HOME, -8.7, 2.1, .3, -2.4, 2.75, fs=10, shake=((0, 16, .18),)),
    S(60, HOME, -8.5, 2.1, .4, -2.4, 2.65, fs=10, shake=((73, 82, .12), (99, 108, .12))),
    S(120, BOWL, -8.2, 2.0, .4, -2.4, 2.00, fs=10),
    S(186, BEACH, -8.2, 2.0, .4, -2.4, 2.00, fs=10),
    S(252, GARDEN, -8.4, 2.0, .4, -2.4, 2.10, fs=10, shake=((294, 314, .14),)),
    S(324, BUS, -8.2, 1.9, .4, -2.4, 1.80, fs=10),
    S(384, HALL, -8.6, 2.0, .4, -2.4, 2.20, fs=10),
    S(450, CASTLE, -8.6, 2.0, .3, -2.4, 2.30, fs=10),
    S(504, BUS, -8.0, 1.9, .5, -2.4, 1.80, fs=10),
    S(558, BUS, -8.0, 1.9, -.3, -2.4, 1.95, fs=10, shake=((571, 592, .16),)),
    S(612, HOME, -8.4, 2.0, .3, -2.4, 2.30, fs=10, who=("milo@632-678",)),
    S(678, HOME, -8.3, 2.1, -.4, -2.4, 2.70, fs=10, shake=((690, 697, .10), (704, 711, .12), (722, 743, .10))),
    # the extra scenes of the TikTok version
    S(744, LIFT, -8.2, 2.0, .5, -2.4, 2.05, fs=10),
    S(840, WARD, -8.2, 2.0, .5, -2.4, 1.95, fs=10, focus="dave", who=("dave",)),
    S(936, CAFE, -8.2, 2.0, .5, -2.4, 2.05, fs=10, focus="jax", who=("jax",)),
    S(1032, ROUND, -8.6, 2.0, .5, -2.4, 2.10, fs=10),
    S(1134, PORCH, -8.2, 2.0, .4, -2.4, 1.90, fs=10, focus="grandma", who=("grandma",)),
    S(1236, PIER, -8.2, 2.0, .5, -2.4, 2.05, fs=10),
    S(1338, STAGE, -8.4, 2.0, .4, -2.4, 2.25, fs=10, focus="boss", who=("boss",)),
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
    mp4_settings(sc, out / "in_this_town_monday.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_monday_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_monday.blend"))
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
