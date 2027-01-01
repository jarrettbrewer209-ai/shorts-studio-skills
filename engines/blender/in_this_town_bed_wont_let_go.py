"""In This Town: "My bed won't let me leave" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, sixteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with eight more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_bed_wont_let_go.py -- --version tiktok --out renders
    blender -b -P in_this_town_bed_wont_let_go.py -- --version shorts --out renders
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
    00.00-01.80  In this town, my bed won't let me leave.
    02.05-05.05  I got up for work, and it grabbed my leg and said, five more minutes.
    05.30-09.55  * I made it all the way to the driveway, and it tucked me back in. With my shoes on.
    09.80-13.30  So I ran for the bus, but it was already on the bus. It saved me a seat.
    13.55-16.30  * It paid for both of us, with all the coins I ever lost in it.
    16.55-19.30  Then it showed up at my job, and now my boss naps on it every day.
    19.55-22.30  * He says it's the best idea I've ever brought to a meeting.
    22.55-26.05  * I tried to outrun it at the park, but it has four legs, and I only have two.
    26.30-29.80  * So I gave it to Jax, and it was back by dinner. Jax was still in it.
    30.05-33.55  It even came on my date, and it brought candles, and she liked it more than me.
    33.80-36.80  * So I built a fence, but it just jumped over it, like a sheep.
    37.05-40.55  * I tried to take it back to the store, but the other beds got really quiet.
    40.80-44.55  * Grandma said just talk to it, and now they talk every day. About me.
    44.80-47.30  So I waited till it fell asleep, and I climbed out the window.
    47.55-50.05  I got a hotel room, far away, with a brand new bed.
    50.30-52.55  I lay down, and for the first time in weeks, I was free.
    52.80-54.80  Then I heard the hotel bed pick up the phone.
    55.05-56.80  It said, yeah. He's here.
    57.05-59.80  So now there's two of them, and they take turns holding me down.

VOICEOVER, SHORTS
    00.00-01.80  In this town, my bed won't let me leave.
    02.05-05.05  I got up for work, and it grabbed my leg and said, five more minutes.
    05.30-08.80  So I ran for the bus, but it was already on the bus. It saved me a seat.
    09.05-11.80  Then it showed up at my job, and now my boss naps on it every day.
    12.05-15.55  It even came on my date, and it brought candles, and she liked it more than me.
    15.80-18.30  So I waited till it fell asleep, and I climbed out the window.
    18.55-21.05  I got a hotel room, far away, with a brand new bed.
    21.30-23.55  I lay down, and for the first time in weeks, I was free.
    23.80-25.80  Then I heard the hotel bed pick up the phone.
    26.05-27.80  It said, yeah. He's here.
    28.05-30.80  So now there's two of them, and they take turns holding me down.
  The last shot ends the way the first one starts: he pulls, the bed pulls back.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 126), (744, 852), (126, 216), (852, 924), (216, 288), (924, 1176), (288, 378), (1176, 1440), (378, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_bed_wont_let_go.py", description="Build and render the short.")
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
    for name, c in (("petalr", "ee6f86"), ("noodle", "f0d58a"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "water": (.05, .12, 0), "star": (3.0, .5, 0),   "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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
HOME, PORCH, BUS, WORK, DATE, WALLX, HOTEL, ROOMX = -900, -780, -660, -540, -420, -300, -180, -60
DRIVE, FARE, MEET, RUN, DINNER, FENCE, STORE, GRAN = 60, 180, 300, 420, 540, 660, 780, 900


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
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 19, "stone"), (-18, 4, 9, 7, 25, "brickred"), (-8, 0, 8, 7, 21, "creamstone"), (1, 4, 9, 7, 28, "bluestone"),
                                            (11, 0, 9, 7, 18, "brickred"), (21, 4, 9, 7, 24, "stone"), (31, 0, 10, 7, 20, "creamstone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 120)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (PORCH - 3, 40, 0)
    for x, y, z in ((DATE + 3, 34, -12), (DRIVE + 5, 38, 0), (FARE - 4, 34, 0), (RUN + 2, 60, 0), (FENCE - 5, 44, 0), (GRAN + 4, 40, 0)):
        o2 = bpy.data.objects.new("Skyline2", ob.data)
        bpy.context.scene.collection.objects.link(o2)
        o2.location = (x, y, z)


def flowers(X, r, n, x0, x1, y0, y1, keep=None):
    b = []
    for _ in range(n):
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        b += [((X + x, y, .12), (.04, .04, .26), "blade", .003, None), ((X + x, y, .28), (.16, .16, .10), r.choice(("petal", "scoop", "white", "lilac", "red")), .02, None), ((X + x, y, .33), (.06, .06, .04), "yellow", .005, None)]
    return b


def lamp(x, y):
    return [((x, y, 1.7), (.14, .14, 3.4), "metalb", .03, None), ((x, y, .15), (.40, .40, .3), "metalb", .05, None), ((x, y, 3.55), (.46, .46, .50), "lantern", .06, None), ((x, y, 3.88), (.60, .60, .14), "metalb", .04, None)]


def room(X, wall, floor, y=.6):
    """Two walls' worth of indoors: a floor, a back wall and a white skirting board."""
    return [((X, -5, -.1), (14, 11, .2), floor, .01, None), ((X, y, 6), (14, .4, 12), wall, .01, None), ((X, y - .24, .14), (14, .08, .28), "white", .02, None)]


def window(X, y, z, w=1.7, h=1.9):
    return [((X, y, z), (w, .10, h), "white", .03, None), ((X, y - .04, z), (w - .2, .08, h - .2), "glass", .02, "fit")]


def deeper(boxes, d=1.5):
    """Push everything that stands or hangs at the back wall further back, so that a bed fits in front of it."""
    return [(((x, y + d, z) if y > -.45 and z > 0 else (x, y, z)), q, m, b, uv) for (x, y, z), q, m, b, uv in boxes]


def build_sets():
    r = random.Random(21)
    p = []
    # --- his bedroom, and the door that he never reaches
    X = HOME
    q = []
    q += room(X, "wallp", "oak") + window(X + .2, .34, 4.3, 1.7, 1.5) + [((X, -3, .02), (5.6, 3.6, .04), "roof_blue", .02, None)]
    q += [((X - 1.95, -2.6, 1.9), (.16, .8, 3.8), "white", .03, None), ((X - 1.95, -2.6, 3.9), (.24, 1.0, .2), "white", .03, None), ((X + 2.9, -.05, 1.0), (.9, .8, 2.0), "spruce", .04, None), ((X + 2.9, -.2, 2.25), (.5, .4, .5), "lantern", .08, None)]
    q += [((X - 1.55, .33, 3.7), (.95, .08, 1.3), "red", .02, None), ((X - 1.55, .28, 3.7), (.5, .05, .5), "yellow", .04, None)]
    p += deeper(q)
    # --- the front of his house
    X = PORCH
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, -2.4, -.02), (6.0, 7.5, .08), "stone", .02, None)] + flowers(X, r, 60, -9, 9, .8, 3)
    p += [((X + .3, 5.6, 3.0), (9.5, 4, 6), "creamstone", .04, None)] + [((X + .3, 5.6, 6.2 + k * .5), (10.4 - k * 1.7, 4.6 - k * .3, .52), "roof_blue", .05, None) for k in range(5)]
    p += [((X + 1.3, 3.55, 1.75), (2.7, .14, 3.5), "shadow", .02, None)] + [((X + 1.3 + s * 1.45, 3.5, 1.8), (.22, .3, 3.7), "white", .03, None) for s in (-1, 1)] + [((X + 1.3, 3.5, 3.7), (3.3, .3, .24), "white", .03, None)] + window(X - 2.3, 3.55, 2.4, 1.7, 1.8) + window(X - 2.3, 3.55, 4.9, 1.5, 1.3)
    tree(p, X - 6.4, 5.0, r, "leaves_pink", 1.4)
    tree(p, X + 7.6, 6.2, r, "leaves", 1.5)
    # --- on the bus
    X = BUS
    p += [((X, -3, -.1), (14, 14, .2), "metal", .01, None), ((X, .9, 4), (14, .3, 8), "yellow", .02, None), ((X, .72, 1.0), (14, .10, 2.0), "metalb", .02, None), ((X, -2, 6.1), (14, 8, .3), "white", .02, None)] + [((X - 4.4 + k * 2.3, .70, 3.5), (1.9, .10, 1.7), "glass", .05, "fit") for k in range(5)]
    p += [((X + q, -.6, 3.0), (.10, .10, 6.0), "metal", .02, None) for q in (-2.4, 3.2)] + [((X, -.6, 4.9), (14, .10, .10), "metal", .02, None)] + [((X - 3 + k * .9, -.6, 4.55), (.08, .08, .6), "metalb", .01, None) for k in range(8)] + [((X - 3 + k * .9, -.6, 4.2), (.34, .08, .24), "red", .05, None) for k in range(8)]
    p += [((X - 2.6, .0, .55), (1.4, .9, .3), "bluebill", .08, None), ((X - 2.6, .4, 1.2), (1.4, .25, 1.2), "bluebill", .08, None)]
    # --- at work
    X = WORK
    q = []
    q += room(X, "teal", "stone") + [((X + 1.3, .33, 4.35), (5.0, .10, 2.1), "glass2", .03, None)] + [((X - 1.2 + k * 1.25, .27, 4.35), (.12, .08, 2.1), "white", .02, None) for k in range(5)]
    q += [((X - 2.7, -.2, .5), (1.3, .8, 1.0), "white", .04, None), ((X - 2.7, -.2, 1.05), (1.4, .9, .08), "oak", .02, None), ((X - 2.7, -.1, 1.45), (.8, .10, .56), "metalb", .03, None), ((X - 2.7, -.16, 1.45), (.70, .04, .46), "screen", .01, None), ((X + 3.4, .0, .8), (.5, .5, 1.6), "metal", .05, None), ((X + 3.4, .0, 1.95), (.44, .44, .7), "tear", .12, None)]
    p += deeper(q)
    # --- the rooftop restaurant
    X = DATE
    p += [((X, -1, -.1), (20, 14, .2), "oak", .01, None), ((X, 3.6, .55), (20, .3, 1.1), "white", .04, None)] + [((X - 7 + k * 1.0, 3.5, 1.35), (.7, .5, .5), "leaves", .08, None) for k in range(16)]
    p += [((X - 6 + k * .62, 1.6, 4.75 - .25 * math.sin((k % 7) * math.pi / 6)), (.13, .13, .18), "lantern", .04, None) for k in range(20)] + [((X + q, 1.6, 2.4), (.12, .12, 4.8), "metalb", .02, None) for q in (-6, 6)]
    # --- the back of the house: a window, and a long way down
    X = WALLX
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None)] + flowers(X, r, 50, -6, 6, -.6, 1.0)
    p += [((X + s, 2.4, 4.5), (w, 2.2, 9), "rose", .03, None) for s, w in ((-4.4, 6.2), (5.6, 5.0))] + [((X + .9, 2.4, .85), (4.4, 2.2, 1.7), "rose", .03, None), ((X + .9, 2.4, 7.3), (4.4, 2.2, 3.4), "rose", .03, None), ((X + .9, 4.4, 4), (5, .2, 7), "wallp", .02, None), ((X + .9, 2.6, 1.6), (4.6, 2.6, .2), "oak", .02, None)]
    p += [((X + .9 + s * 2.25, 1.25, 3.65), (.24, .3, 4.1), "white", .03, None) for s in (-1, 1)] + [((X + .9, 1.25, z), (4.7, .4, .24), "white", .03, None) for z in (1.62, 5.7)]
    # --- a hotel, far away
    X = HOTEL
    p += [((X, 5, -.1), (120, 60, .2), "sand", .01, None), ((X, -1.2, -.02), (3.4, 11, .08), "red", .02, None)] + [((X, 9.0, 5.5), (12, 5, 11), "white", .06, None), ((X + .3, 6.4, 1.8), (2.8, .3, 3.6), "glassd", .04, None), ((X + .3, 5.6, 3.9), (5.0, 2.4, .3), "gold", .06, None)]
    p += [((X + .3 + s * 2.2, 4.7, 1.9), (.3, .3, 3.8), "gold", .06, None) for s in (-1, 1)] + [((X + .3, 4.6, 5.0), (5.2, .3, 1.5), "roof_red", .06, None)] + sign("HOTEL", X + .3, 4.38, 5.0, .20, "yellow") + [((X + q, 6.44, z), (1.2, .12, 1.4), "glass", .02, "fit") for q in (-4.6, -2.8, 3.3, 5.0) for z in (2.4, 5.0, 7.6)] + [((X + q, 6.44, 7.6), (1.2, .12, 1.4), "glass", .02, "fit") for q in (-.8, 1.3)]
    palm(p, X - 5.0, 5.0, 1.15)
    palm(p, X + 5.6, 4.4, 1.25)
    # --- his room there
    X = ROOMX
    q = []
    q += room(X, "roof_red", "creamstone") + [((X, .33, 1.3), (14, .10, .2), "gold", .02, None), ((X, .33, 6.6), (14, .10, .3), "gold", .02, None)] + [((X + .55, .30, 5.2), (2.0, .10, 1.2), "gold", .05, None), ((X + .55, .24, 5.2), (1.7, .06, .95), "water", .02, None), ((X + .8, .20, 5.3), (.4, .05, .4), "yellow", .06, None)]
    q += [((X + 2.75, -.7, .50), (.9, .8, 1.0), "spruce", .05, None), ((X + 2.75, -.7, 1.04), (1.0, .9, .08), "gold", .02, None)]
    p += deeper(q)
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(22)
    # --- the driveway: so close
    X = DRIVE
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, -1.0, -.02), (6.4, 12, .08), "concrete", .02, None), ((X, 12, 3.2), (15, 4, 6.4), "brickred", .04, None), ((X + .2, 9.95, 1.7), (4.6, .14, 3.2), "white", .03, None)] + [((X + .2, 9.86, .7 + k * .7), (4.3, .06, .08), "metal", .01, None) for k in range(4)] + [((X, 11.6, 6.6 + k * .5), (15.6 - k * 2, 5 - k * .4, .52), "roof_green", .05, None) for k in range(4)]
    p += [((X - 3.0, 1.0, .55), (.14, .14, 1.1), "oak", .02, None), ((X - 3.0, .9, 1.25), (.46, .70, .42), "red", .10, None), ((X + 4.6, 2.2, .5), (1.1, 1.1, 1.0), "roof_green", .08, None)]
    tree(p, X - 5.6, 5.6, r, "leaves", 1.4)
    # --- the bus stop
    X = FARE
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None)] + shops(X, 13, 3, 1) + [((X + .6, 3.4, 2.5), (11, 3.0, 3.9), "yellow", .16, None), ((X + .6, 3.4, .75), (10.6, 2.8, .5), "metalb", .06, None), ((X - 1.3, 1.86, 1.9), (1.7, .10, 3.0), "glassd", .04, None)] + [((X + .9 + k * 1.75, 1.86, 3.0), (1.5, .10, 1.4), "glass", .04, "fit") for k in range(3)] + [((X + q, 1.9, .55), (1.1, .3, 1.1), "black", .16, None) for q in (-3.0, 3.6)]
    p += [((X + .15, -.2, .75), (.6, .5, 1.5), "metalb", .06, None), ((X + .15, -.47, 1.15), (.34, .05, .26), "screen", .01, None), ((X + .15, -.47, .75), (.26, .05, .08), "gold", .01, None)]
    # --- the meeting
    X = MEET
    q = []
    q += room(X, "cream", "roof_blue") + [((X - 1.5, .30, 4.2), (2.4, .10, 1.7), "white", .04, None)] + [((X - 2.35 + k * .42, .22, 3.65 + k * .13), (.30, .06, .3 + k * .26), ("red", "carrot", "yellow", "lime", "kidtop")[k], .02, None) for k in range(5)] + window(X + 2.3, .34, 4.4, 1.7, 1.7) + [((X - 2.9, -.1, .4), (.6, .6, .8), "carrot", .05, None), ((X - 2.9, -.1, 1.2), (.9, .8, .9), "leaves", .12, None)]
    p += deeper(q)
    # --- the running track
    X = RUN
    p += [((X, 25, -.1), (120, 110, .2), "meadow", .01, None), ((X + .3, 20, -.02), (5.4, 70, .08), "sausage", .02, None)] + [((X + .3 + q * 2.6, 20, .03), (.12, 70, .02), "white", .003, None) for q in (-1, 1)]
    # --- dinner
    X = DINNER
    q = []
    q += room(X, "mint", "spruce") + [((X + 1.2 + s * 1.45, .32, 2.0), (.22, .24, 4.0), "white", .03, None) for s in (-1, 1)] + [((X + 1.2, .32, 4.05), (3.1, .24, .22), "white", .03, None), ((X + 1.2, .37, 2.0), (2.7, .10, 3.9), "shadow", .02, None)] + window(X - 2.0, .34, 3.7)
    q += [((X - .75, -3.75, .82), (1.5, .8, .10), "oak", .03, None)] + [((X - .75 + s * .62, -3.75, .39), (.12, .12, .78), "oak", .02, None) for s in (-1, 1)] + [((X - .85, -3.8, .91), (.56, .46, .05), "white", .02, None), ((X - .85, -3.8, .99), (.34, .28, .14), "noodle", .05, None), ((X - .80, -3.85, 1.09), (.14, .14, .12), "sausage", .04, None)]
    p += deeper(q)
    # --- the fence
    X = FENCE
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None)] + flowers(X, r, 70, -9, 9, -1.5, 9) + [((X + .2 + k * .46, -.75, .65), (.32, .12, 1.3), "white", .05, None) for k in range(-9, 11)] + [((X + .4, -.66, z), (9.6, .10, .14), "white", .02, None) for z in (.40, .95)]
    p += [((X + 5.6, 10, 2.2), (6, 4, 4.4), "red", .05, None), ((X + 5.6, 10, 4.8), (5, 4.3, .9), "white", .06, None), ((X + 5.6, 7.95, 1.3), (1.9, .10, 2.4), "white", .03, None)]
    tree(p, X - 5.0, 7.0, r, "leaves", 1.6)
    # --- the bed shop
    X = STORE
    p += room(X, "kidtop", "tile", 1.6) + [((X + .9, 1.30, 5.4), (3.6, .12, 1.2), "red", .06, None)] + sign("BEDS", X + .9, 1.20, 5.4, .17, "white")
    # --- Grandma's garden
    X = GRAN
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, -2, -.02), (7, 5.0, .08), "stone", .02, None)] + flowers(X, r, 90, -8, 8, 1.4, 8) + [((X + q, 9, 2.2), (.3, .3, 4.4), "white", .04, None) for q in (-3, 3.8)] + [((X + .4, 9, 4.5), (7.6, .6, .3), "white", .05, None)] + [((X - 3 + k * .75, 8.9, 4.75), (.6, .6, .4), ("leaves_pink", "leaves")[k % 2], .08, None) for k in range(10)]
    tree(p, X - 6.0, 6.0, r, "leaves", 1.4)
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

    scared = dict(eyes=1.8, brow=1.7, mouth=1.2, mouthw=1.0)
    hands_up = dict(armL=128, armR=128, outL=-42, outR=-42)
    calm = dict(armL=8, armR=8, outL=5, outR=5, turn=0, nod=0, lean=0)

    def talk(a, f0, f1, per=4):
        wave(a, f0, f1, "mouth", .25, 1.1, per)

    def run(a, f0, f1, per=4, swing=46):
        """Legs and arms going, and nobody getting anywhere."""
        for i, f in enumerate(range(f0, f1 - per + 1, per)):
            q = 1 if i % 2 else -1
            a.to(f, f + per, "SINE", legL=swing * q, legR=-swing * q, armL=-swing * q, armR=swing * q)

    # 1 | 0-48 | "In this town, my bed won't let me leave."
    X = HOME
    cut(0, milo)
    place(milo, 0, X - .78, -3.0, .16, yaw=-52, turn=46, side=0, lean=12, eyes=1.7, brow=1.6, mouth=1.2, mouthw=1.5, legL=46, legR=-46)
    run(milo, 0, 28)
    milo.to(29, 34, "QUART", x=X - .62, yaw=-30, turn=30, lean=-10, legL=30, legR=50, **hands_up)
    run(milo, 35, 47, 4, 50)
    # 2 | 48-126 | "I got up for work, and it grabbed my leg and said, five more minutes."
    X = PORCH
    cut(48, milo)
    place(milo, 48, X - .1, -.5, 0, -20, turn=0, armR=20, eyes=.9, brow=.9, mouth=.6, mouthw=2.0)
    milo.walk(48, 74, X - 1.0, -3.0, step=6)
    milo.to(75, 78, yaw=8, side=0, legR=0, legL=0, armL=10, armR=10, lean=0, turn=0)
    milo.to(80, 83, "QUART", lean=26, legL=-40, z=.05, **scared, **hands_up)
    milo.to(92, 96, lean=8, turn=26, nod=-8, armL=20, armR=20, outL=10, outR=10, eyes=1.4, brow=1.4, mouth=.3, mouthw=1.0)
    milo.to(112, 116, turn=0, nod=0, **flat)
    # 3 | 126-216 | "So I ran for the bus, but it was already on the bus. It saved me a seat."
    X = BUS
    cut(126, milo)
    place(milo, 126, X - 2.9, -3.0, 0, 60, turn=-20, eyes=1.2, brow=1.2, mouth=1.2, mouthw=1.4)
    milo.walk(127, 146, X - 1.0, -3.0, step=5)
    milo.to(147, 151, yaw=6, side=0, turn=0, legL=0, legR=0, lean=10, nod=8, armL=20, armR=20, eyes=.7, brow=1.0, mouth=1.0, mouthw=1.8)          # made it
    milo.to(168, 171, turn=28, lean=-10, nod=0, **scared, **hands_up)
    milo.to(192, 196, **{**calm, **flat})
    # 4 | 216-288 | "Then it showed up at my job, and now my boss naps on it every day."
    X = WORK
    cut(216, milo, boss)
    place(milo, 216, X - 1.0, -3.0, 0, 10, turn=24, armL=30, armR=30, outL=26, outR=26, eyes=1.5, brow=1.5, mouth=.6, mouthw=1.2)
    place(boss, 216, X + 1.05, -1.85, 1.02, 0, pitch=-66, eyes=.08, brow=.6, mouth=.5, mouthw=1.6, armL=30, armR=30, outL=-10, outR=-10)
    wave(boss, 217, 286, "mouth", .2, .9, 9)
    milo.to(262, 266, **{**calm, **flat})
    # 5 | 288-378 | "It even came on my date, and it brought candles, and she liked it more than me."
    X = DATE
    cut(288, milo, girl)
    place(milo, 288, X - 1.05, -3.0, 0, 12, turn=20, armR=20, armL=92, outL=-6, eyes=.9, brow=1.0, mouth=.7, mouthw=2.0)
    place(girl, 288, X + .30, -2.3, 0, -24, turn=-16, eyes=.9, brow=1.0, mouth=.7, mouthw=1.9)
    girl.to(310, 314, turn=40, eyes=1.4, brow=1.4, mouth=.4)
    milo.to(312, 316, turn=26, armL=20, **{**scared, "mouth": .6})
    girl.to(326, 330, yaw=20, turn=20, eyes=.7, brow=1.1, mouth=1.1, mouthw=2.0, armL=70, armR=70, outL=-14, outR=-14)
    girl.to(344, 349, "SINE", z=1.7, x=X + .8, y=-1.7)
    girl.to(349, 354, "QUAD", z=.62, x=X + .78, y=-1.75, yaw=-6, turn=-4, legL=84, legR=84, armL=20, armR=20, outL=5, outR=5)
    milo.to(350, 354, **{**calm, **flat, "brow": 1.3})
    # 6 | 378-444 | "So I waited till it fell asleep, and I climbed out the window."
    X = WALLX
    cut(378, milo)
    place(milo, 378, X - 1.05, .05, 2.15, 10, turn=0, armL=150, armR=150, outL=24, outR=24, legL=20, legR=30, eyes=1.4, brow=1.2, mouth=.25, mouthw=.9)
    for i, f in enumerate(range(384, 430, 9)):
        milo.to(f, f + 5, "SINE", z=2.15 - .40 * (i + 1), armL=168 if i % 2 else 130, armR=130 if i % 2 else 168, legL=40 if i % 2 else 10, legR=10 if i % 2 else 40, twist=10 if i % 2 else -10)
    milo.to(400, 404, turn=26, nod=-8)
    milo.to(418, 422, turn=0, nod=0, eyes=.8, brow=1.0, mouth=.6, mouthw=2.0)
    # 7 | 444-510 | "I got a hotel room, far away, with a brand new bed."
    X = HOTEL
    cut(444, milo)
    place(milo, 444, X - 2.2, -3.0, 0, 40, turn=0, armR=10, eyes=.8, brow=1.0, mouth=.8, mouthw=2.0)
    milo.walk(445, 470, X - .95, -3.0, step=6)
    milo.to(471, 475, yaw=0, side=0, turn=0, legL=0, legR=0, mouth=1.3, mouthw=2.2, **hands_up)
    for f in (476, 487, 498):
        milo.to(f, f + 5, z=.32)
        milo.to(f + 5, f + 9, "QUAD", z=0)
    # 8 | 510-570 | "I lay down, and for the first time in weeks, I was free."
    X = ROOMX
    B = X - .36
    cut(510, milo)
    place(milo, 510, X - 1.0, -3.0, 0, 20, turn=0, armL=20, armR=20, eyes=.8, brow=1.0, mouth=.9, mouthw=2.1)
    milo.to(512, 517, "SINE", z=2.3, x=X - .2, y=-2.4)
    milo.to(517, 523, "QUAD", z=.78, x=B, y=-1.5, yaw=0, legL=84, legR=84, armL=126, armR=126, outL=-42, outR=-42)
    milo.to(523, 525, "SINE", sq=.86)
    milo.to(525, 530, sq=1)
    milo.to(536, 542, armL=20, armR=20, outL=34, outR=34, lean=-14, eyes=.1, brow=.8, mouth=.35, mouthw=2.2)
    # 9 | 570-624 | "Then I heard the hotel bed pick up the phone."
    cut(570, milo)
    place(milo, 570, B, -1.5, .78, 0, legL=84, legR=84, armL=20, armR=20, outL=34, outR=34, lean=-14, eyes=.1, brow=.8, mouth=.35, mouthw=2.2)
    milo.to(594, 597, "QUART", lean=0, eyes=1.9, brow=1.8, mouth=.3, mouthw=.9)
    milo.to(606, 616, "SINE", look=1.0, turn=10)
    # 10 | 624-672 | "It said, yeah. He's here."
    cut(624, milo)
    place(milo, 624, B, -1.5, .78, 0, legL=84, legR=84, armL=20, armR=20, outL=20, outR=20, eyes=2.0, brow=1.9, mouth=.25, mouthw=.8)
    milo.shake(650, 670, "side", 2)
    # 11 | 672-744 | "So now there's two of them, and they take turns holding me down."
    X = ROOMX
    cut(672, milo)
    place(milo, 672, X + .15, -3.1, .02, 0, turn=0, legL=0, legR=0, armL=10, armR=10, outL=5, outR=5, **scared)
    run(milo, 684, 712, 4, 40)
    for i, f in enumerate(range(676, 716, 10)):
        milo.to(f, f + 5, "QUART", side=12 if i % 2 else -12, turn=20 if i % 2 else -20)
    milo.to(714, 718, side=0, turn=0, legL=0, legR=0, armL=8, armR=8, **flat)
    milo.to(732, 736, "QUART", yaw=-52, turn=46, lean=16, eyes=1.7, brow=1.6, mouth=1.2, mouthw=1.5)               # one more try
    run(milo, 736, 744, 4)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-852 | "I made it all the way to the driveway, and it tucked me back in. With my shoes on."
    X = DRIVE
    cut(744, milo)
    place(milo, 744, X - .7, .5, 0, -20, turn=0, eyes=.9, brow=1.0, mouth=.8, mouthw=2.0)
    milo.walk(744, 772, X - 1.0, -3.0, step=6)
    milo.to(773, 777, yaw=6, side=0, legL=0, legR=0, armL=128, armR=128, outL=-42, outR=-42, mouth=1.2)
    milo.to(790, 793, turn=26, lean=-8, armL=20, armR=20, outL=20, outR=20, **scared)
    milo.to(799, 805, "SINE", z=2.6, x=X + .3, y=-2.2)
    milo.to(805, 811, "QUAD", z=.46, x=X + 1.05, y=-1.7, yaw=-4, pitch=-22, legL=70, legR=70, armL=8, armR=8, outL=5, outR=5, lean=0, turn=0)
    milo.to(816, 820, **flat)
    # 852-924 | "It paid for both of us, with all the coins I ever lost in it."
    X = FARE
    cut(852, milo)
    place(milo, 852, X - 1.0, -3.0, 0, 10, turn=22, armL=20, armR=20, eyes=1.0, brow=1.1, mouth=.5, mouthw=1.4)
    milo.to(868, 872, nod=14, armL=70, armR=70, outL=20, outR=20, **{**scared, "mouth": .6})
    milo.to(902, 906, **{**calm, **flat})
    # 924-996 | "He says it's the best idea I've ever brought to a meeting."
    X = MEET
    cut(924, milo, boss, jax, girl)
    place(milo, 924, X - 1.05, -3.0, 0, 14, turn=16, armR=20, armL=110, outL=-4, eyes=.9, brow=.9, mouth=.4, mouthw=1.6)
    for a, dx, t in ((jax, -.62, 10), (boss, 0, 0), (girl, .62, -12)):                      # three in a bed
        place(a, 924, X + 1.05 + dx * 1.1, -1.75, .62, 0, pitch=-24, legL=70, legR=70, eyes=.08, brow=.7, mouth=.4, mouthw=1.4, tilt=t)
    boss.to(940, 944, armL=0, armR=128, outR=-12, eyes=.6, mouth=1.0, mouthw=2.0)                       # approved
    wave(boss, 945, 975, "mouth", .3, 1.1, 5)
    boss.to(980, 984, armR=8, eyes=.08, mouth=.3)
    milo.to(972, 976, **{**calm, **flat})
    # 996-1086 | "I tried to outrun it at the park, but it has four legs, and I only have two."
    X = RUN
    cut(996, milo)
    place(milo, 996, X - .95, -3.0, 0, 0, turn=0, lean=14, eyes=.9, brow=.6, angry=10, mouth=.8, mouthw=1.8)
    run(milo, 996, 1086, 4, 52)
    for i, f in enumerate(range(996, 1080, 4)):
        milo.to(f, f + 2, "SINE", z=.12)
        milo.to(f + 2, f + 4, "SINE", z=0)
    milo.to(1036, 1040, turn=30, angry=0, eyes=1.7, brow=1.6, mouth=1.2, mouthw=1.1)
    milo.to(1066, 1070, turn=0, lean=2, **flat)
    # 1086-1176 | "So I gave it to Jax, and it was back by dinner. Jax was still in it."
    X = DINNER
    cut(1086, milo, jax)
    place(milo, 1086, X - .75, -3.0, 0, 6, turn=0, nod=8, armR=80, outR=-14, eyes=.7, brow=.8, mouth=.5, mouthw=1.9)
    wave(milo, 1090, 1118, "armR", 70, 104, 7)
    milo.to(1121, 1124, turn=26, nod=0, lean=-8, armR=20, outR=5, **scared)
    place(jax, 1086, X + 1.2, 3.7, .50, 0, pitch=-24, legL=70, legR=70, eyes=.08, brow=.7, mouth=.4, mouthw=1.4)
    jax.to(1118, 1130, "SINE", y=-1.65, z=.50)
    jax.to(1146, 1150, eyes=.9, brow=1.2, mouth=.6, mouthw=1.8, armR=120, outR=-20, turn=-14)
    wave(jax, 1151, 1174, "armR", 104, 128, 4)
    milo.to(1156, 1160, **{**calm, **flat})
    # 1176-1254 | "So I built a fence, but it just jumped over it, like a sheep."
    X = FENCE
    cut(1176, milo)
    place(milo, 1176, X - 1.0, -3.0, 0, 6, turn=0, armL=20, armR=100, outR=-10, eyes=.7, brow=1.0, mouth=.8, mouthw=2.0)
    milo.to(1192, 1196, turn=24, armR=20, eyes=1.0, mouthw=1.4)
    milo.to(1212, 1216, nod=-14, **{**scared, "mouth": .8})
    milo.to(1232, 1236, turn=0, nod=0, eyes=.35, brow=.6, mouth=.3, mouthw=1.2, tilt=10)              # it does work, though
    # 1254-1344 | "I tried to take it back to the store, but the other beds got really quiet."
    X = STORE
    cut(1254, milo)
    place(milo, 1254, X - 1.05, -3.0, 0, 14, turn=14, armL=108, outL=-6, eyes=.9, brow=.4, angry=10, mouth=.9, mouthw=1.9)
    talk(milo, 1256, 1286)
    milo.to(1292, 1296, turn=24, angry=0, armL=60, **{**scared, "mouth": .4})
    milo.to(1310, 1318, "SINE", turn=-10)
    milo.to(1322, 1326, turn=0, armL=20, outL=5, **flat)
    # 1344-1440 | "Grandma said just talk to it, and now they talk every day. About me."
    X = GRAN
    cut(1344, milo, grandma)
    place(milo, 1344, X - 1.05, -3.0, 0, 10, turn=22, armL=20, armR=20, eyes=1.0, brow=1.0, mouth=.4, mouthw=1.5)
    place(grandma, 1344, X + .42, -1.75, .76, 14, legL=84, legR=84, armR=84, outR=-14, turn=-6, eyes=.8, brow=1.0, mouth=.7, mouthw=2.0)
    talk(grandma, 1348, 1396)
    grandma.to(1376, 1380, turn=22, nod=-14, tilt=8)
    for a in (grandma,):
        a.to(1408, 1411, "QUART", turn=-26, nod=0, tilt=0, eyes=.8, brow=.2, mouth=.15, mouthw=1.6)        # we were not talking about you
    milo.to(1412, 1416, **{**calm, **flat})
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


FONT = {"A": ("111", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"), "D": ("110", "101", "101", "101", "110"), "G": ("111", "100", "101", "101", "111"), "H": ("101", "101", "111", "101", "101"),
        "I": ("111", "010", "010", "010", "111"), "L": ("100", "100", "100", "100", "111"), "M": ("101", "111", "111", "101", "101"), "O": ("111", "101", "101", "101", "111"), "P": ("110", "101", "110", "100", "100"),
        "Q": ("111", "101", "101", "111", "001"), "S": ("111", "100", "111", "001", "111"), "T": ("111", "010", "010", "010", "010"), "U": ("101", "101", "101", "101", "111"), "W": ("101", "101", "111", "111", "101"),
        "X": ("101", "101", "010", "101", "101"), "Y": ("101", "101", "111", "010", "010"), "C": ("111", "100", "100", "100", "111"), "E": ("111", "100", "110", "100", "111"), "N": ("101", "111", "111", "111", "101"), "R": ("110", "101", "110", "101", "101"), "V": ("101", "101", "101", "101", "010"),
        "Z": ("111", "001", "010", "100", "111"), "5": ("111", "100", "111", "001", "111"), "9": ("111", "101", "111", "001", "001"), " ": ("000",) * 5}


def held(boxes):
    """Boxes that face the camera, turned into the space of a bone (x side, y up, z front)."""
    return [((x, z, -y), (a, c, b), m, bev, uv) for (x, y, z), (a, b, c), m, bev, uv in boxes]


def beat(f0, f1, step, a, b):
    """Keys that go back and forth between two values."""
    return [(f, (a, b)[j % 2]) for j, f in enumerate(range(f0, f1 + 1, step))]


def grow(root, pts):
    pts = [(*p, "SINE") if len(p) == 2 else p for p in pts]
    for a in range(3):
        keys(root, "scale", a, pts)
    return root


def drops(mat, n, f0, step, src, dst, size, spread, high, seed=0, fall=14, first=None, f1=None):
    """Little things that fly from one place to another in an arc; first = the frame of the camera cut before which nothing shows."""
    r = random.Random(seed + f0)
    for k in range(n):
        f, e = f0 + k * step, [d + r.uniform(-1, 1) * w for d, w in zip(dst, spread)]
        a, b = max(f, f0 if first is None else first), min(f + fall + 2, f1 or END)
        if b <= a:
            continue
        o = build_boxes("Drop", [((0, 0, 0), size, mat if isinstance(mat, str) else r.choice(mat), .015, None)])
        m = [(p + q) / 2 for p, q in zip(src, e)]
        keyvec(o, "location", [(f, tuple(src), "QUART"), (f + fall // 2, (m[0], m[1], max(src[2], e[2]) + high * r.uniform(.6, 1.1)), "QUAD"), (f + fall, tuple(e), "CONSTANT")])
        keys(o, "rotation_euler", 0, [(f, 0, "LINEAR"), (f + fall, r.uniform(-9, 9), "CONSTANT")])
        show(o, a, b)


def falling(name, meshes, n, f0, f1, X, y0=-3.6, y1=2.0, half=3.2, top=9.0, fall=22, seed=0, rest=.05, stay=True, pre=0, spin=True):
    """Things that rain from the sky; meshes = lists of boxes, they land and stay on the ground."""
    r = random.Random(seed + f0)
    data = []
    for m in meshes:
        o = build_boxes(name, m)
        show(o, END + 9, END + 10)
        data.append(o.data)
    for _ in range(n):
        o = bpy.data.objects.new(name, r.choice(data))
        bpy.context.scene.collection.objects.link(o)
        x, y, f = X + r.uniform(-half, half), r.uniform(y0, y1), r.randint(f0 - pre, max(f0 - pre, f1 - fall))
        keyvec(o, "location", [(f, (x, y, top), "LINEAR"), (f + fall, (x + r.uniform(-.3, .3), y, rest), "CONSTANT")])
        if spin:
            o.rotation_euler = (0, 0, r.uniform(0, 6))
            keys(o, "rotation_euler", 0, [(f, r.uniform(-4, 4), "LINEAR"), (f + fall, 0, "CONSTANT")])
        show(o, max(f, f0), f1 if stay else min(f1, f + fall))


def zzz(f0, f1, x, y, z, s=1.0):
    for k, f in enumerate(range(f0, f1 - 6, 16)):
        o = build_boxes("Zzz", sign("Z", 0, 0, 0, .13 * s, "white"))
        keyvec(o, "location", [(f, (x, y, z), "LINEAR"), (min(f + 34, f1), (x + 1.2 * s, y, z + 1.7 * s), "CONSTANT")])
        grow(o, [(f, .5, "LINEAR"), (min(f + 34, f1), 1.5, "CONSTANT")])
        show(o, f, min(f + 34, f1))


def hearts(f0, f1, x, y, z, step=8, seed=0):
    r = random.Random(seed + f0)
    rows = ("01010", "11111", "11111", "01110", "00100")
    for f in range(f0, f1 - 4, step):
        o = build_boxes("Drop_heart", [(((i - 2) * .07, 0, (2 - j) * .07), (.072, .06, .072), "petalr", .004, None) for j, row in enumerate(rows) for i, on in enumerate(row) if on == "1"])
        a = x + r.uniform(-.5, .5)
        keyvec(o, "location", [(f, (a, y, z), "LINEAR"), (f + 26, (a + r.uniform(-.4, .4), y, z + 1.5), "CONSTANT")])
        grow(o, [(f, .3, "BACK"), (f + 6, 1.1, "LINEAR"), (f + 26, .8, "CONSTANT")])
        show(o, f, min(f + 26, f1))


def zzz(f0, f1, x, y, z, s=1.0):
    for k, f in enumerate(range(f0, f1 - 6, 16)):
        o = build_boxes("Zzz", sign("Z", 0, 0, 0, .13 * s, "white"))
        keyvec(o, "location", [(f, (x, y, z), "LINEAR"), (min(f + 34, f1), (x + 1.2 * s, y, z + 1.7 * s), "CONSTANT")])
        grow(o, [(f, .5, "LINEAR"), (min(f + 34, f1), 1.5, "CONSTANT")])
        show(o, f, min(f + 34, f1))


def paper_rain(n, f0, f1, X, y=-2.4, top=5.4, half=2.0, seed=0):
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


BEDS = {}
STYLE = {"home": ("oak", "kidtop", "white"), "hotel": ("spruce", "red", "gold"), "store1": ("teal", "yellow", "white"), "store2": ("cream", "lilac", "white"), "store3": ("spruce", "lime", "white")}


def bed_parts(mood, style="home"):
    """A bed with feelings. Origin on the floor in the middle, front = -Y. Returns (body, eyes)."""
    wood, sheet, trim = STYLE[style]
    b = [((0, 0, .44), (2.0, 2.4, .26), wood, .03, None), ((0, 0, .70), (1.9, 2.3, .34), "white", .09, None), ((0, -.32, .88), (2.02, 1.76, .22), sheet, .09, None), ((0, -1.22, .66), (2.02, .10, .52), sheet, .04, None), ((0, .46, .97), (2.04, .34, .16), trim, .05, None)]
    b += [((s * 1.0, -.36, .70), (.10, 1.72, .46), sheet, .04, None) for s in (-1, 1)] + [((0, .84, 1.02), (1.35, .50, .28), "wool2", .11, None)]
    b += [((0, 1.22, 1.45), (2.16, .20, 2.5), wood, .05, None), ((0, 1.20, 2.78), (1.60, .20, .34), wood, .05, None), ((0, 1.16, 2.70), (1.90, .24, .12), trim, .03, None)]
    b += [((s * 1.04, 1.18, 1.45), (.20, .30, 2.7), wood, .05, None) for s in (-1, 1)] + [((s * 1.04, 1.18, 2.88), (.28, .34, .24), trim, .08, None) for s in (-1, 1)] + [((s * .86, y, .16), (.22, .22, .32), wood, .04, None) for s in (-1, 1) for y in (-1.0, 1.0)]
    e = []
    if mood == "off":                                                                     # just a bed. Nothing to see here
        return b, None
    Y = 1.08
    for s in (-1, 1):
        x = s * .44
        if mood in ("sleep", "happy"):
            u = 1 if mood == "happy" else -1
            e += [((x + d * .15, Y - .03, 2.12 - u * abs(d) * .07), (.16, .07, .09), "shadow", .01, None) for d in (-1, 0, 1)]
            continue
        h = {"smug": .30, "angry": .40, "big": .60}.get(mood, .50)
        w = .50 if mood == "big" else .44
        e += [((x, Y - .02, 2.12), (w, .08, h), "white", .04, None), ((x - s * .04, Y - .07, 2.12 - (.03 if mood == "smug" else 0)), (.20, .06, min(.28, h * .8)), "shadow", .03, None), ((x - s * .04 + .05, Y - .105, 2.18), (.07, .03, .07), "white", .01, None)]
        if mood == "angry":
            e += [((x + s * d * .15, Y - .06, 2.36 + d * .06), (.17, .08, .10), "beard", .01, None) for d in (-1, 0, 1)]
        elif mood == "smug":
            e += [((x, Y - .06, 2.30), (.48, .08, .08), "beard", .01, None)]
        elif mood in ("sad", "big"):
            e += [((x + s * d * .15, Y - .06, 2.50 - d * .05), (.17, .08, .09), "beard", .01, None) for d in (-1, 0, 1)]
        else:
            e += [((x, Y - .06, 2.48), (.44, .08, .09), "beard", .01, None)]
    e += [((s * .78, Y - .02, 1.78), (.26, .05, .14), "petalr", .03, None) for s in (-1, 1)]
    return b, [((x, y, z - 2.12), d, m, bev, uv) for (x, y, z), d, m, bev, uv in e]            # they blink around their own middle


def aim(root_loc, yaw, s, shoulder, target):
    """Quaternion and length for an arm that points from its shoulder to a point in the world."""
    d = Matrix.Rotation(-math.radians(yaw), 3, "Z") @ ((Vector(target) - Vector(root_loc)) / s) - Vector(shoulder)
    return d.to_track_quat("-Z", "Y"), d.length


def bed(mood, f0, f1, path, s=1.0, yaw=0.0, armL=None, armR=None, roll=(), nod=(), talk=(), mouth=.35, style="home", tie=False):
    """One bed for one shot. path = [(frame, (x, y, z), interpolation)]; armL / armR = [(frame, world point or None)] with L = the left of the picture;
    roll / nod = [(frame, degrees)]; talk = (first, last) of the talking."""
    key = (mood, style)
    if key not in BEDS:
        BEDS[key] = []
        for n, q in zip(("body", "eyes"), bed_parts(mood, style)):
            o = build_boxes("Bed_" + n, q) if q else None
            if o:
                show(o, END + 9, END + 10)
            BEDS[key].append(o and o.data)
        for n, q in (("mouth", [((0, 0, 0), (.62, .07, .40), "shadow", .06, None), ((0, -.02, .13), (.46, .06, .10), "white", .02, None)]),
                     ("arm", [((0, 0, -.13 - k * .26), (.30, .16, .27), STYLE[style][1] if k % 2 else STYLE[style][2] if style == "hotel" else "white", .04, None) for k in range(4)]),
                     ("hand", [((0, 0, -.10), (.40, .24, .36), STYLE[style][1], .10, None), ((.20, -.05, -.02), (.14, .16, .22), STYLE[style][1], .05, None)])):
            o = build_boxes("Bed_" + n, q)
            show(o, END + 9, END + 10)
            BEDS[key].append(o.data)
    body_, eyes_, mouth_, arm_, hand_ = BEDS[key]
    root = bpy.data.objects.new("Bed", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    keys(root, "rotation_euler", 2, [(f0, math.radians(yaw), "CONSTANT")])
    for axis, q in ((1, roll), (0, nod)):
        if q:
            keys(root, "rotation_euler", axis, [(f, math.radians(a), "SINE") for f, a in q])

    def part(k, mesh, parent, loc):
        o = bpy.data.objects.new("Bed_" + k, mesh)
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = parent, loc
        return show(o, f0, f1)

    def where(f):
        p = [(a, v) for a, v, _ in path]
        if f <= p[0][0]:
            return p[0][1]
        for (a, v), (b, w) in zip(p, p[1:]):
            if a <= f <= b:
                u = (f - a) / (b - a)
                return tuple(q + (t - q) * u for q, t in zip(v, w))
        return p[-1][1]

    part("body", body_, root, (0, 0, 0))
    if mood == "off":
        return root
    e = part("eyes", eyes_, root, (0, 0, 2.12))
    if mood in ("smug", "angry", "big", "sad", "calm"):                                      # blink
        r = random.Random(f0)
        f, pts = f0 + r.randint(12, 24), [(f0, 1, "CONSTANT")]
        while f < f1 - 6:
            pts += [(f, 1, "LINEAR"), (f + 2, .12, "LINEAR"), (f + 4, 1, "CONSTANT")]
            f += r.randint(26, 44)
        keys(e, "scale", 2, pts)
    m = part("mouth", mouth_, root, (0, 1.05, 1.62))
    pts = [(f0, mouth, "CONSTANT")]
    if talk:
        pts += [(f, 1.1 if k % 2 else .35, "SINE") for k, f in enumerate(range(talk[0], talk[1], 4))] + [(talk[1], mouth, "CONSTANT")]
    keys(m, "scale", 2, pts)
    for side, q in ((-1, armL), (1, armR)):
        sh = (side * 1.10, .35, 1.25)
        a, h = part("arm", arm_, root, sh), part("hand", hand_, root, sh)
        a.rotation_mode = h.rotation_mode = "QUATERNION"
        prev = None
        for f, t in (q or [(f0, None)]):
            here = where(f)
            if t is None:
                t = tuple(Vector(here) + s * (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Vector((side * 1.45, -.10, .55))))
            rot, n = aim(here, yaw, s, sh, t)
            if prev and prev.dot(rot) < 0:
                rot = -rot
            prev = rot
            for o in (a, h):
                for i in range(4):
                    keys(o, "rotation_quaternion", i, [(f, rot[i], "QUART")])
            keys(a, "scale", 2, [(f, n / 1.04, "QUART")])
            tip = Vector(sh) + rot @ Vector((0, 0, -n))
            keyvec(h, "location", [(f, tuple(tip), "QUART")])
    if tie:
        o = build_boxes("Bow_tie", [((s_ * .16, 0, 0), (.24, .10, .26), "red", .03, None) for s_ in (-1, 1)] + [((0, -.02, 0), (.12, .10, .14), "yellow", .03, None)])
        o.parent, o.location = root, (0, 1.03, 1.28)
        show(o, f0, f1)
    return root


def steps(f0, f1, a, b, per=6, high=.22):
    """A path from a to b in little hops."""
    n = max(1, round((f1 - f0) / per))
    out = []
    for k in range(n):
        u, v = k / n, (k + .5) / n
        out += [(round(f0 + (f1 - f0) * u), tuple(p + (q - p) * u for p, q in zip(a, b)), "QUAD"), (round(f0 + (f1 - f0) * v), tuple(p + (q - p) * v + (high if i == 2 else 0) for i, (p, q) in enumerate(zip(a, b))), "QUAD")]
    return out + [(f1, tuple(b), "CONSTANT")]


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, girl, boss = (cast[n] for n in ("milo", "girl", "boss"))
    # 1: no
    X = HOME
    P = (X + 1.25, -1.0, 0)
    bed("big", 0, 48, [(0, P, C)], s=1.2, yaw=-8, armL=[(0, (X - .70, -2.85, 1.35)), (6, (X - .78, -2.85, 1.35)), (12, (X - .68, -2.85, 1.35)), (18, (X - .80, -2.85, 1.35)), (28, (X - .70, -2.85, 1.35)), (34, (X - .46, -2.8, 1.30))],
        armR=[(0, (X + 2.45, -1.4, 1.2)), (12, (X + 2.4, -1.6, 1.8)), (28, (X + 2.45, -1.4, 1.2)), (34, (X + 2.3, -1.8, 2.2))], nod=beat(0, 28, 6, -2, -9) + [(28, -2), (34, -14), (40, -9)], roll=beat(0, 48, 6, -3, 3), talk=(2, 30))
    r = random.Random(2)
    for k in range(26):                                                                     # feathers
        o = build_boxes("Drop_feather", [((0, 0, 0), (.16, .05, .07), "white", .02, None)])
        f, x, y = r.randint(-20, 34), X + r.uniform(-1.6, 2.6), r.uniform(-3.4, .2)
        keyvec(o, "location", [(f, (x, y, 4.6), L), (f + 34, (x + r.uniform(-.8, .8), y, .1), C)])
        for a in (0, 1):
            keys(o, "rotation_euler", a, [(f, 0, L), (f + 34, r.uniform(-9, 9), C)])
        show(o, max(0, f), max(1, min(48, f + 34)))
    # 2: five more
    X = PORCH
    P = (X + 1.30, -.70, 0)
    bed("calm", 48, 80, steps(52, 78, (X + 1.30, 3.4, 0), P), s=1.05, yaw=-6, roll=beat(52, 80, 5, -7, 7), armL=[(48, None), (72, None), (80, (X - .92, -2.95, .55))])
    bed("big", 80, 126, [(80, P, C)], s=1.05, yaw=-6, armL=[(80, (X - .92, -2.95, .55)), (92, (X - .84, -2.9, .55)), (104, (X - .92, -2.95, .55)), (116, (X - .84, -2.9, .55))], armR=[(80, None), (92, None), (99, (X + 2.05, -1.1, 3.25))], nod=[(80, 0), (84, -8), (96, 4)], roll=beat(98, 126, 7, -4, 4), talk=(94, 120))
    dust(78, (X + 1.3, -2.0, .1), 16, 2.2, .20, "stone", 1)
    more = build_boxes("Drop_sign", [((0, 0, 0), (1.62, .07, .62), "white", .03, None)] + sign("5 MORE", 0, -.06, 0, .058, "red"))
    keyvec(more, "location", [(92, (X + 1.9, -1.0, 1.2), "QUART"), (99, (X + 1.30, -1.25, 3.55), C)])
    keys(more, "rotation_euler", 1, [(f, (.06 if k % 2 else -.06), "SINE") for k, f in enumerate(range(99, 126, 7))])
    show(more, 92, 126)
    case = [((0, -.86, 0), (.16, .44, .56), "beard", .04, None), ((0, -.62, 0), (.05, .06, .22), "gold", .01, None)]
    hold(build_boxes("Briefcase", case), milo, "Arm.R", (0, 0, 0), (0, 0, 0), (48, 80), (126, 169))
    # 3: is this seat taken?
    X = BUS
    P = (X + 1.15, -.95, 0)
    paper = build_boxes("Drop_paper", [((0, 0, 0), (1.75, .05, 1.25), "white", .01, None), ((0, -.03, .42), (1.45, .02, .16), "shadow", .002, None), ((0, -.03, 0), (.03, .02, 1.2), "steam", .002, None)] + [((s * .42, -.03, .16 - k * .14), (.64, .02, .05), "metal", .002, None) for s in (-1, 1) for k in range(5)])
    keyvec(paper, "location", [(126, (X + 1.15, -2.0, 1.95), "SINE"), (140, (X + 1.15, -2.0, 2.0), "SINE"), (158, (X + 1.15, -2.0, 1.95), "QUART"), (165, (X + 1.15, -2.1, .95), "QUAD"), (176, (X + 1.6, -3.0, .1), C)])
    keys(paper, "rotation_euler", 0, [(165, 0, "QUAD"), (176, 1.5, C)])
    show(paper, 126, 216)
    bed("smug", 126, 176, [(126, P, C)], s=1.0, yaw=-6, armL=[(126, (X + .22, -2.0, 1.9)), (158, (X + .22, -2.0, 1.9)), (165, (X + .25, -2.0, 1.0))], armR=[(126, (X + 2.1, -2.0, 1.9)), (158, (X + 2.1, -2.0, 1.9)), (165, (X + 2.1, -2.0, 1.0))], roll=beat(126, 176, 9, -2, 2))
    pat = [(f, (X + .35, -2.0, (1.20, 1.75)[k % 2])) for k, f in enumerate(range(184, 212, 5))]
    bed("happy", 176, 216, [(176, P, C)], s=1.0, yaw=-6, armL=[(176, (X + .25, -2.0, 1.0))] + pat, armR=[(176, (X + 2.1, -2.0, 1.0)), (184, None)], roll=beat(176, 216, 9, -4, 4), talk=(192, 212))
    # 4: his new favourite employee
    X = WORK
    P = (X + 1.05, -.70, 0)
    bed("happy", 216, 288, [(216, P, C)], s=1.05, yaw=0, armL=[(216, (X + .62, -1.35, 1.50))], armR=[(f, (X + 1.35, -1.35, (1.55, 1.75)[k % 2])) for k, f in enumerate(range(216, 288, 8))], roll=beat(216, 288, 12, -4, 4), nod=beat(216, 288, 12, -1, 3))
    q = build_boxes("Quilt", [((0, 0, 0), (1.45, 1.05, .34), "red", .13, None), ((0, .46, .10), (1.48, .20, .22), "white", .07, None)])
    q.location = (X + 1.05, -1.62, 1.22)
    show(q, 216, 288)
    zzz(200, 288, X + 1.3, -1.2, 2.9, .8)
    # 5: candles
    X = DATE
    P = (X + 1.45, -.55, 0)
    bed("smug", 288, 342, steps(303, 316, (X + 8.0, .4, 0), P), s=1.2, yaw=-8, tie=True, roll=beat(296, 314, 4, -6, 6) + [(318, 0)], armL=[(288, None), (314, None), (320, (X + .42, -.9, 2.55))], armR=[(288, None), (314, None), (320, (X + 2.35, -1.5, 1.75))])
    bed("happy", 342, 378, [(342, P, C)], s=1.2, yaw=-8, tie=True, armL=[(342, (X + .42, -.9, 2.55)), (348, (X + .42, -.9, 2.75))], armR=[(342, (X + 2.35, -1.5, 1.75)), (352, (X + 1.15, -1.8, 1.50))], roll=beat(342, 378, 9, -4, 4))
    cand = [((0, 0, .02), (.56, .12, .08), "gold", .02, None), ((0, 0, -.12), (.10, .10, .24), "gold", .02, None)] + [((k * .22, 0, .20), (.10, .10, .30), "wax", .02, None) for k in (-1, 0, 1)] + [((k * .22, 0, .42), (.07, .07, .13), "spark", .02, None) for k in (-1, 0, 1)]
    for n, x, y, z, f in ((0, X + .42, -1.05, 2.85, 378), (1, X + 2.32, -1.7, 2.05, 346)):
        o = build_boxes("Candles", cand)
        o.location = (x, y, z)
        show(o, 320, f)
    hold(build_boxes("Roses", [((0, 0, .10), (.16, .16, .30), "white", .02, None)] + [((x, y, .36), (.15, .15, .15), "red", .05, None) for x, y in ((-.1, 0), (.1, 0), (0, .1), (0, -.1))]), milo, "Arm.L", (0, -.68, .06), (math.radians(20), 0, 0), 288, 352)
    q = build_boxes("Quilt2", [((0, 0, 0), (1.5, 1.0, .30), "kidtop", .12, None), ((0, .44, .10), (1.53, .20, .20), "white", .07, None)])
    q.location = (X + 1.05, -2.0, 1.52)
    show(q, 354, 378)
    hearts(324, 378, X + 1.1, -1.9, 2.9, 7)
    # 6: quietly
    X = WALLX
    bed("sleep", 378, 432, [(378, (X + .95, 3.0, 1.7), C)], s=1.15, yaw=0, nod=beat(378, 432, 10, -1, 3), mouth=.5)
    bed("big", 432, 444, [(432, (X + .95, 3.0, 1.7), C)], s=1.15, yaw=0, mouth=.15)               # uh oh
    zzz(362, 432, X + 1.5, .9, 4.6, .9)
    rope = []
    for k in range(9):
        z = 4.7 - k * .52
        rope += [((math.sin(k * 1.3) * .05, 0, z), (.26, .14, .50), ("white", "kidtop", "petal")[k % 3], .05, None), ((math.sin(k * 1.3) * .05, 0, z - .26), (.36, .22, .14), ("white", "kidtop", "petal")[k % 3], .05, None)]
    rp = build_boxes("Sheet_rope", rope + [((.30, .4, 4.85), (.9, .9, .22), "white", .06, None)])
    rp.location = (X - 1.05, .62, 0)
    keys(rp, "rotation_euler", 1, [(f, (.02, -.02)[k % 2], "SINE") for k, f in enumerate(range(378, 450, 9))])
    show(rp, 378, 444)
    # 7: far away
    hold(build_boxes("Suitcase", case + [((0, -.86, .0), (.18, .10, .58), "yellow", .01, None)]), milo, "Arm.R", (0, 0, 0), (0, 0, 0), 444, 475)
    X = HOTEL
    drop = build_boxes("Drop_case", [((0, 0, .24), (.62, .20, .48), "beard", .04, None), ((0, 0, .24), (.64, .22, .10), "yellow", .01, None)])
    keyvec(drop, "location", [(475, (X - 1.35, -3.1, .4), "QUAD"), (479, (X - 1.45, -3.1, 0), C)])
    show(drop, 475, 510)
    paper_rain(26, 476, 510, X, -2.4, 4.6, 2.0, 4)
    # 8 + 9 + 10: a completely normal bed
    X = ROOMX
    P = (X + .80, -.45, 0)
    kw = dict(s=1.3, yaw=-3, style="hotel")
    bed("off", 510, 580, [(510, P, C), (521, P, "SINE"), (524, (P[0], P[1], -.06), "SINE"), (529, P, C)], **kw)
    zzz(536, 584, X + .05, -2.0, 2.6, .7)
    nap = (X + 2.6, -1.0, 1.3)
    bed("smug", 580, 624, [(580, P, C)], armL=[(580, None)], armR=[(580, None), (588, None), (595, nap), (601, nap), (609, (X + 2.28, -.70, 2.60))], nod=[(580, 0), (600, 3)], **kw)
    bed("smug", 624, 672, [(624, P, C)], armL=[(624, None), (640, None), (646, (X - .92, -1.7, 2.75)), (652, (X - .98, -1.7, 2.55)), (658, (X - .92, -1.7, 2.75))], armR=[(624, (X + 2.28, -.70, 2.60))], talk=(630, 662), roll=beat(624, 672, 12, -2, 2), **kw)
    phone = build_boxes("Phone_base", [((0, 0, .10), (.56, .40, .20), "yellow", .05, None), ((0, -.20, .12), (.24, .04, .14), "white", .02, None)])
    phone.location = (X + 2.68, -.8, 1.08)
    keys(phone, "rotation_euler", 1, [(570, 0, L)] + [(f, (.10, -.10)[k % 2], L) for k, f in enumerate(range(572, 594, 2))] + [(594, 0, C)])
    show(phone, 510, 672)
    hs = build_boxes("Drop_handset", [((0, 0, 0), (.64, .13, .12), "yellow", .04, None), ((-.25, 0, -.08), (.16, .16, .14), "yellow", .04, None), ((.25, 0, -.08), (.16, .16, .14), "yellow", .04, None)])
    rest = (X + 2.68, -.8, 1.40)
    keyvec(hs, "location", [(510, rest, C), (570, rest, L)] + [(f, (rest[0], rest[1], rest[2] + (.10, .02)[k % 2]), L) for k, f in enumerate(range(572, 594, 2))] + [(595, rest, C), (601, rest, "QUART"), (609, (X + 2.02, -1.25, 2.72), C)])
    keys(hs, "rotation_euler", 1, [(601, 0, "QUART"), (609, 1.2, C)])
    hs.scale = (1.45, 1.45, 1.45)
    show(hs, 510, 672)
    # 11: hello again
    H, O = (X + 1.55, -.55, 0), (X - 1.05, -.45, 0)
    bed("angry", 672, 690, [(672, (O[0], O[1], 6), "QUAD"), (680, O, C)], s=1.08, yaw=8, armR=[(672, None), (680, None), (687, (X + .02, -2.85, 1.25))], roll=[(680, 0), (683, 7), (688, 0)])
    grab = lambda side, d: [(f, (X + .15 + side * .16 + (.18 * side if (k % 2) == d else 0), -2.85, 1.25 + .15 * (k % 2))) for k, f in enumerate(range(690, 742, 10))]
    bed("happy", 690, SHORT, [(690, O, C)], s=1.08, yaw=8, armR=grab(-1, 0), roll=beat(690, SHORT, 10, -5, 4), nod=beat(690, SHORT, 10, 0, -6))
    bed("happy", 672, SHORT, [(672, H, C)], s=1.08, yaw=-10, style="hotel", armL=[(672, None), (680, None), (687, (X + .30, -2.85, 1.25))] + grab(1, 1), roll=beat(690, SHORT, 10, 4, -5), nod=beat(690, SHORT, 10, -6, 0))
    dust(680, (O[0], -1.6, .1), 26, 2.6, .24, "stone", 2)
    dust(672, (O[0], -.5, 5.6), 18, 2.0, .30, "roof_red", 3)
    hearts(692, SHORT, X + .2, -2.6, 2.6, 9)


def sheep(f0, f1, path, s=1.0, cap=None):
    b = [((0, 0, .62), (.72, 1.0, .62), "cloud", .20, None), ((0, -.10, .92), (.56, .64, .22), "cloud", .10, None), ((0, -.62, .82), (.36, .34, .38), "shadow", .07, None), ((0, -.56, 1.04), (.42, .30, .16), "cloud", .07, None)] + [((q * .23, -.56, .90), (.14, .10, .10), "shadow", .03, None) for q in (-1, 1)]
    b += [((q * .10, -.80, .88), (.10, .03, .11), "white", .01, None) for q in (-1, 1)] + [((q * .10, -.82, .87), (.05, .02, .07), "shadow", .004, None) for q in (-1, 1)] + [((q * .20, y, .18), (.13, .13, .36), "shadow", .02, None) for q in (-1, 1) for y in (-.32, .32)]
    o = build_boxes("Sheep", b)
    keyvec(o, "location", path)
    o.scale = (s, s, s)
    return show(o, f0, f1)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, grandma, boss = (cast[n] for n in ("milo", "jax", "grandma", "boss"))
    # in broad daylight
    X = DRIVE
    P = (X + 1.10, -.65, 0)
    bed("big", 744, 812, steps(774, 790, (X + 8.5, 1.2, 0), P, 5), s=1.05, yaw=-6, roll=beat(774, 790, 4, -6, 6) + [(794, 0)], armL=[(744, None), (790, None), (798, (X - .75, -2.8, 1.2)), (804, (X + .1, -2.1, 2.9)), (810, (X + .75, -1.8, 1.6))])
    pat = [(f, (X + .62, -1.75, (1.55, 1.85)[k % 2])) for k, f in enumerate(range(816, 852, 6))]
    bed("happy", 812, 852, [(812, P, C)], s=1.05, yaw=-6, armL=[(812, (X + .75, -1.8, 1.6))] + pat, armR=[(812, None), (820, (X + 1.65, -1.75, 1.45))], roll=beat(812, 852, 9, -4, 4), talk=(818, 846))
    q = build_boxes("Drop_quilt", [((0, 0, 0), (1.55, 1.0, .34), "kidtop", .13, None), ((0, .46, .10), (1.58, .20, .22), "white", .07, None)])
    keyvec(q, "location", [(812, (X + 1.05, -1.4, 4.4), "QUAD"), (819, (X + 1.05, -1.52, 1.28), C)])
    show(q, 812, 852)
    # exact change
    X = FARE
    P = (X + 1.55, -.45, 0)
    bed("smug", 852, 924, [(852, P, C)], s=1.05, yaw=-10, armL=[(852, None), (856, None), (862, (X + .45, -.9, 2.35)), (900, (X + .45, -.9, 2.35)), (908, None)], roll=beat(852, 924, 9, -4, 3))
    r = random.Random(7)
    for k in range(84):                                                                     # thirty years of pocket money
        f = 863 + k // 2
        x, y, z = X + .1 + r.gauss(0, .38), -1.35 + r.gauss(0, .28), .04 + max(0, .42 * (k / 84) - r.uniform(0, .25))
        o = build_boxes("Drop_coin", [((0, 0, 0), (.15, .15, .045), "gold", .012, None)])
        keyvec(o, "location", [(f, (X + .42 + r.uniform(-.1, .1), -1.05, 2.2), "QUAD"), (f + 9, (x, y, z), C)])
        keys(o, "rotation_euler", 0, [(f, r.uniform(-6, 6), L), (f + 9, r.uniform(-.4, .4), C)])
        show(o, f, 924)
    for k, (bx, x) in enumerate((([((0, 0, .06), (.16, .50, .09), "shadow", .02, None)] + [((0, j * .10, .11), (.08, .05, .03), "red", .005, None) for j in (-1, 0, 1)], -.35), ([((0, 0, .06), (.14, .34, .12), "white", .03, None), ((.08, -.14, .06), (.26, .13, .12), "red", .03, None)], .55), ([((0, 0, .07), (.30, .30, .14), "carrot", .06, None)], .1))):
        o, f = build_boxes("Drop_find", bx), 874 + k * 9                                    # a remote, a sock and something orange
        keyvec(o, "location", [(f, (X + .42, -1.05, 2.2), "QUAD"), (f + 9, (X + x, -1.95, .02), C)])
        keys(o, "rotation_euler", 1, [(f, 5, L), (f + 9, 0, C)])
        o.scale = (1.3, 1.3, 1.3)
        show(o, f, 924)
    # best idea ever
    X = MEET
    bed("happy", 924, 996, [(924, (X + 1.05, -.45, 0), C)], s=1.24, yaw=0, armL=[(924, (X + .35, -1.0, 1.75))], armR=[(924, (X + 1.75, -1.0, 1.75))], roll=beat(924, 996, 12, -3, 3))
    q = build_boxes("Quilt3", [((0, 0, 0), (2.2, 1.0, .34), "yellow", .13, None), ((0, .46, .10), (2.24, .20, .22), "white", .07, None)])
    q.location = (X + 1.05, -1.72, 1.50)
    show(q, 924, 996)
    zzz(908, 996, X + 1.8, -1.6, 2.7, .7)
    hold(build_boxes("Pointer", [((0, 0, .34), (.05, .05, .90), "oak", .005, None), ((0, 0, .80), (.07, .07, .08), "red", .01, None)]), milo, "Arm.L", (0, -.68, .04), (0, 0, 0), 924, 972)
    # four legs
    X = RUN
    G = lambda f: 13.0 - 13.6 * min(1, (f - 996) / 46)
    gallop = [(f, (X + 1.35, G(f), (0, .42)[k % 2]), "SINE") for k, f in enumerate(range(996, 1087, 4))]
    bed("angry", 996, 1040, [z for z in gallop if z[0] <= 1040], s=1.12, yaw=-5, nod=beat(996, 1040, 8, 12, -8), armL=[(996, None)], mouth=.9)
    grabs = [(1040, None), (1048, (X - .1, -2.5, 1.9)), (1056, (X + .1, -2.4, 1.5)), (1064, (X - .1, -2.5, 1.9)), (1072, (X - .62, -2.8, 1.4))]
    bed("big", 1040, 1086, [z for z in gallop if z[0] >= 1040], s=1.12, yaw=-5, nod=beat(1040, 1086, 8, 10, -6), armL=grabs, mouth=1.0)
    for k in range(17):                                                                     # the park goes by
        for s_ in (-1, 1):
            t = []
            if (k + (s_ > 0)) % 2:
                tree(t, 0, 0, random.Random(k * 2 + s_), "leaves_pink" if k % 3 == 0 else "leaves", 1.3)
            else:
                t += lamp(0, 0)
            o = build_boxes("Passing", t)
            y = -26 + k * 4.4
            keyvec(o, "location", [(996, (X + .3 + s_ * 5.2, y, 0), L), (1086, (X + .3 + s_ * 5.2, y + 24, 0), C)])
            seen = 996 + max(0, math.ceil((-3.6 - y) / 24 * 90))                                # not before it is past the camera
            show(o, min(seen, 1085), 1086)
    for f in range(998, 1086, 8):
        dust(f, (X + 1.3, G(f) - .6, .1), 6, 1.2, .16, "sausage", f)
    # Jax says hi
    X = DINNER
    door = build_boxes("Drop_door", [((0, 0, 1.95), (2.6, .12, 3.8), "oak", .03, None), ((1.0, -.1, 1.9), (.16, .12, .16), "gold", .04, None)])
    keyvec(door, "location", [(1086, (X + 1.2, 1.74, 0), C), (1119, (X + 1.2, 1.74, 0), "QUART"), (1131, (X + 3.6, -2.6, .4), C)])
    keys(door, "rotation_euler", 0, [(1119, 0, "QUART"), (1131, 1.3, C)])
    keys(door, "rotation_euler", 2, [(1119, 0, "QUART"), (1131, -.8, C)])
    show(door, 1086, 1134)
    for k in range(2):
        dust(1119, (X + 1.2, .9 - k * .6, 1.4), 16, 2.6, .24, ("oak", "white")[k], 4 + k)
    bed("smug", 1118, 1176, steps(1118, 1130, (X + 1.2, 4.6, 0), (X + 1.2, -.75, 0), 6), s=1.05, yaw=0, armL=[(1118, None), (1140, None), (1146, (X + .45, -1.4, 1.5))], roll=[(1130, 0), (1133, 5), (1138, 0)] + beat(1140, 1176, 9, -3, 3))
    q = build_boxes("Quilt4", [((0, 0, 0), (1.5, 1.0, .34), "lime", .13, None), ((0, .46, .10), (1.53, .20, .22), "white", .07, None)])
    keyvec(q, "location", [(1118, (X + 1.2, 3.7, 1.30), "SINE"), (1130, (X + 1.2, -1.62, 1.28), C)])
    show(q, 1118, 1176)
    hold(build_boxes("Fork", [((0, 0, .10), (.05, .05, .34), "metal", .01, None), ((0, 0, .30), (.16, .05, .12), "metal", .01, None)]), milo, "Arm.R", (0, -.68, .04), (math.radians(30), 0, 0), 1086, 1122)
    # one, two ...
    X = FENCE
    over = lambda f, x, x2: [(f - 14, (x, 6.5, 0), L), (f, (x, 1.6, 0), "SINE"), (f + 8, (x, -.8, 1.95), "SINE"), (f + 15, (x, -2.7, 0), "SINE"), (f + 18, (x + .3, -2.8, .2), "SINE"), (f + 21, (x + (x2 - x) * .35, -2.9, 0), L), (f + 34, (x2, -3.0, 0), C)]
    sheep(1176, 1212, over(1178, X + 1.0, X + 5.0))
    sheep(1176, 1226, over(1192, X + 1.0, X + 5.0))
    j = 1208
    bed("happy", 1190, 1254, [(1190, (X + 1.15, 7.5, 0), L), (j, (X + 1.15, 2.4, 0), "SINE"), (j + 9, (X + 1.15, .2, 2.0), "SINE"), (j + 18, (X + 1.2, -1.75, 0), C)], s=1.0, yaw=-6, nod=[(j, 0), (j + 4, -14), (j + 12, 12), (j + 19, 0)], roll=[(j + 18, 0), (j + 21, 6), (j + 26, 0)] + beat(1236, 1254, 6, -3, 3), armL=[(1190, None), (j + 2, (X + .1, .6, 3.0)), (j + 16, (X + .1, -2.4, 2.4)), (j + 24, None)], armR=[(1190, None), (j + 2, (X + 2.4, .6, 3.0)), (j + 16, (X + 2.4, -2.4, 2.4)), (j + 24, None)])
    dust(j + 18, (X + 1.2, -2.6, .1), 22, 2.6, .20, "meadow", 6)
    sheep(1226, 1254, [(1226, (X + 3.2, 3.2, 0), L), (1240, (X + 2.6, .6, 0), C)])
    # it went quiet
    X = STORE
    for k, (st, x) in enumerate((("store1", -1.15), ("store2", .95), ("store3", 3.05))):
        P = (X + x, .15, .85)
        bed("calm", 1254, 1288 + k * 3, [(1254, P, C)], s=.88, yaw=0, style=st, talk=(1254, 1284), roll=beat(1254, 1286, 8, -3 + k, 3 - k))
        bed("angry", 1288 + k * 3, 1344, [(1288 + k * 3, P, C)], s=.88, yaw=(8, 0, -8)[k], style=st, mouth=.12, nod=[(1288 + k * 3, 0), (1298 + k * 3, 9)])
    st_ = build_boxes("Stage", [((0, 0, 0), (7.6, 3.2, .84), "white", .05, None), ((0, -1.62, 0), (7.6, .06, .30), "red", .01, None)])
    st_.location = (X + .95, -.05, .42)
    show(st_, 1254, 1344)
    P = (X + 1.45, -2.55, 0)
    bed("sad", 1254, 1344, [(1254, P, C)], s=.62, yaw=-14, armL=[(1254, (X - .55, -3.0, 1.0)), (1270, (X - .62, -3.0, 1.1)), (1290, (X - .55, -3.0, 1.0)), (1320, (X - .62, -3.0, 1.1))], roll=beat(1254, 1344, 11, -4, 4))
    hold(build_boxes("Receipt", [((0, 0, .24), (.26, .02, .66), "white", .004, None)] + [((0, -.014, .46 - k * .08), (.18, .01, .025), "shadow", .001, None) for k in range(6)]), milo, "Arm.L", (0, -.70, .04), (math.radians(80), 0, 0), 1254, 1322)
    # about me
    X = GRAN
    P = (X + 1.15, -.55, 0)
    bed("happy", 1344, 1408, [(1344, P, C)], s=1.25, yaw=-6, talk=(1380, 1406), roll=[(1344, 0), (1374, 0), (1380, -7), (1408, -7)], armL=[(1344, None), (1372, None), (1380, (X + .22, -1.5, 2.75))], armR=[(1344, None), (1360, (X + 2.2, -1.5, 1.9))])
    bed("calm", 1408, 1440, [(1408, P, C)], s=1.25, yaw=-22, mouth=.10, armL=[(1408, None)], armR=[(1408, (X + 2.2, -1.5, 1.9)), (1412, None)], roll=[(1408, -7), (1411, 0)])
    hold(build_boxes("Tea", [((0, 0, .10), (.20, .20, .20), "lilac", .04, None), ((0, 0, .02), (.34, .34, .04), "white", .01, None), ((0, 0, .20), (.15, .15, .03), "beard", .01, None)]), grandma, "Arm.R", (0, -.70, .10), (math.radians(84), 0, 0), 1344, 1440)
    tb = build_boxes("Tea_table", [((0, 0, .62), (.95, .75, .08), "white", .03, None), ((0, 0, .30), (.12, .12, .60), "white", .02, None), ((.05, 0, .82), (.34, .30, .30), "lilac", .09, None), ((.26, 0, .86), (.16, .08, .08), "lilac", .02, None), ((-.28, .05, .72), (.24, .24, .12), "bread", .04, None)])
    tb.location = (X + 1.9, -2.75, 0)
    show(tb, 1344, 1440)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (HOME, PORCH, BUS, WORK, DATE, WALLX, HOTEL, ROOMX, DRIVE, FARE, MEET, RUN, DINNER, FENCE, STORE, GRAN)]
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
def V(f, p, dist, yaw=0, up=.2, lens=28, fs=8, focus="milo", who=(), to=None, p1=None, yaw1=None, up1=None, snap=None, fly=None, **k):
    """A camera on a circle around the point p: closer, further, from the side, from below. snap=(f0, f1): it jumps in instead of gliding.
    fly=[(frame, point, distance, yaw, height)]: a drone or a crane, from one place to the next. zoom=[(frame, lens)]: the lens moves."""
    def eye(q, d, y, u):
        a = math.radians(y)
        return (q[0] + math.sin(a) * d, q[1] - math.cos(a) * d, max(.25, q[2] + u))
    q1 = p1 or p
    c0 = eye(p, dist, yaw, up)
    c1 = eye(q1, to or dist * .93, yaw if yaw1 is None else yaw1, up if up1 is None else up1)
    if snap:
        k["mid"] = ((snap[0], c0, p), (snap[1], c1, q1))
    if fly:
        c0, p = eye(*fly[0][1:]), fly[0][1]
        c1, q1 = eye(*fly[-1][1:]), fly[-1][1]
        k["mid"] = tuple((g[0], eye(*g[1:]), g[1]) for g in fly[1:])
    return dict(f=f, cam=(c0, c1), at=(p, q1), lens=lens, fs=fs, focus=focus, who=who, **k)


SHOTS = [
    # 1 the bed is huge, and then it pulls
    V(0, (HOME + .30, -2.2, 1.85), 5.9, -14, -.9, to=4.9, p1=(HOME + .30, -2.3, 1.80), up1=-.5, snap=(28, 34), who=("milo",), shake=((29, 36, .20),)),
    # 2 out of the door / the leg / five more minutes
    V(48, (0, 0, 0), 1, fly=[(48, (PORCH + .4, .5, 3.2), 13.0, 34, 7.5), (76, (PORCH + .1, -1.8, 1.7), 6.2, 14, -.5)]),                       # a drone comes down over the street
    V(77, (PORCH - .45, -2.7, .95), 4.3, 24, -.2, to=3.6, shake=((78, 86, .12),)),
    V(94, (PORCH + 0.00, -1.9, 2.15), 6.0, -10, -1.0, to=5.2, who=("milo",)),
    # 3 the bus / who is behind the paper / the seat
    V(126, (BUS - .10, -2.2, 1.75), 6.3, 12, -.2, shake=((126, 160, .05),)),
    V(160, (BUS + 1.0, -1.4, 2.10), 5.2, -8, -.2, to=3.6, snap=(168, 173), focus=(BUS + 1.15, -1.0, 2.1), shake=((174, 188, .04),)),      # crash zoom
    V(188, (BUS - 0.10, -2.2, 1.70), 5.7, -16, .1, who=("milo",), shake=((188, 215, .04),)),
    # 4 whose nap is this / his
    V(216, (0, 0, 0), 1, focus="boss", fly=[(216, (WORK + 1.05, -1.5, 1.95), 2.9, 14, .9), (242, (WORK + .85, -1.6, 1.85), 4.4, 6, .9)]),        # close, and slowly out
    V(243, (WORK + .10, -2.2, 1.80), 5.4, -14, .1, who=("milo",)),
    # 5 the date / the third guest / she has decided
    V(288, (0, 0, 0), 1, who=("milo@304-313",), fly=[(288, (DATE - .1, -1.0, 2.6), 11.5, 30, 5.5), (304, (DATE - .25, -2.7, 1.65), 5.0, 10, .1), (313, (DATE - .25, -2.7, 1.65), 4.8, 8, .1)]),
    V(313, (DATE + .45, -1.6, 2.35), 6.3, -16, -1.7, to=5.3, focus="girl", shake=((313, 319, .10),)),
    V(343, (DATE - 0.30, -2.2, 1.75), 5.9, -10, .3, who=("milo",)),
    # 6 quietly / too late
    V(378, (WALLX - .10, 0, 2.95), 6.1, -22, -1.8, p1=(WALLX - .10, 0, 2.55), up1=-1.4),
    V(424, (WALLX + .55, .6, 2.85), 6.2, 10, -.1, to=4.6, p1=(WALLX + .85, 1.2, 3.05), snap=(430, 435), focus=(WALLX + .95, 3.0, 3.2)),
    # 7 freedom
    V(444, (0, 0, 0), 1, fly=[(444, (HOTEL + .2, 2.0, 5.6), 15.0, -36, 8.5), (475, (HOTEL - .25, -2.4, 2.1), 6.6, 8, -1.2)]),                      # the big drone shot
    V(476, (0, 0, 0), 1, who=("milo",), fly=[(476, (HOTEL - .85, -3.0, 1.85), 3.6, -14, -.6), (510, (HOTEL - .45, -2.4, 2.3), 6.0, -24, -.9)]),
    # 8 peace
    V(510, (ROOMX + .25, -1.9, 1.75), 6.0, 14, .5, shake=((522, 530, .10),)),
    V(535, (0, 0, 0), 1, who=("milo",), fly=[(535, (ROOMX - .15, -1.5, 2.00), 3.2, -14, 1.2), (570, (ROOMX + .25, -1.2, 1.9), 5.0, 6, 2.0)]),          # a crane, up and away
    # 9 ring ring
    V(570, (ROOMX + .35, -1.3, 2.05), 5.0, 0, .2, to=4.6, who=("milo",)),
    V(596, (ROOMX + .95, -.9, 2.45), 5.2, 10, -.5, to=3.7, snap=(602, 607), focus=(ROOMX + .9, -.7, 2.5)),
    # 10 he is here
    V(624, (ROOMX + .45, -.9, 2.50), 5.0, -10, -.9, to=3.6, focus=(ROOMX + .8, -.7, 2.6)),
    V(652, (ROOMX - .30, -1.5, 2.05), 4.0, 6, .1, to=2.6, snap=(653, 657), who=("milo",)),
    # 11 two of them
    V(672, (0, 0, 0), 1, who=("milo",), shake=((680, 690, .24),), fly=[(672, (ROOMX + .2, -2.0, 1.9), 6.3, -14, .2), (712, (ROOMX + .2, -2.0, 1.9), 5.8, 16, .8)]),   # around them
    V(712, (ROOMX + .20, -2.5, 1.85), 4.9, -14, -.4, to=4.6, who=("milo@712-736",)),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(744, (0, 0, 0), 1, fly=[(744, (DRIVE + .3, 1.0, 3.4), 13.0, -34, 7.5), (774, (DRIVE - .1, -2.0, 1.75), 5.9, 12, -.6)]),
    V(786, (DRIVE + 0.10, -2.0, 2.10), 6.4, -14, -.8, to=5.7),
    V(814, (DRIVE + 1.05, -1.6, 1.75), 4.1, 12, .9, to=3.4, who=("milo",)),
    V(852, (FARE - 0.25, -2.0, 1.80), 6.2, 14, .2, who=("milo",)),
    V(876, (FARE + .50, -1.4, 1.35), 5.0, 24, .7, to=3.6, focus=(FARE + .1, -1.4, .6)),
    V(900, (FARE - 0.15, -2.2, 1.80), 5.5, -12, .1, who=("milo",)),
    V(924, (MEET - 0.25, -2.1, 1.85), 6.2, 12, .4, who=("milo", "boss")),
    V(944, (MEET + 1.05, -1.6, 1.80), 5.0, -14, .5, to=3.4, snap=(946, 951), focus="boss", who=("boss",)),
    V(976, (MEET - .55, -2.9, 1.75), 4.0, 14, .1, to=3.7, who=("milo",)),
    V(996, (0, 0, 0), 1, who=("milo@1014-1034",), shake=((1012, 1034, .05),), fly=[(996, (RUN + .3, 1.0, 1.6), 13.5, 26, 8.0), (1014, (RUN - .15, -2.4, 1.75), 6.0, 4, -.4), (1034, (RUN - .2, -2.6, 1.75), 5.4, 0, -.6)]),   # the chase from the air
    V(1034, (RUN - 0.20, -2.2, 1.85), 6.5, 14, -1.3, to=5.7, who=("milo",), shake=((1034, 1086, .06),)),
    V(1086, (DINNER - .20, -2.7, 1.60), 4.4, -12, .3, who=("milo",)),
    V(1116, (DINNER + .15, -1.8, 1.85), 6.6, -8, .5, to=6.0, shake=((1119, 1132, .20),)),
    V(1144, (DINNER + 1.10, -1.5, 1.90), 4.2, -10, .3, to=3.6, focus="jax", who=("jax",)),
    V(1176, (FENCE - 0.30, -1.8, 1.85), 6.5, 10, -.3, who=("milo",)),
    V(1206, (FENCE + 0.30, -.8, 2.55), 7.2, -12, -2.1, to=6.6, shake=((1226, 1234, .16),)),
    V(1232, (FENCE - 0.35, -2.4, 1.80), 5.8, 10, 0, who=("milo",)),
    V(1254, (STORE - 0.15, -2.4, 1.70), 5.7, -12, .2, who=("milo",)),
    V(1287, (STORE + .95, -.4, 2.45), 6.2, 0, .1, to=4.4, focus=(STORE + .95, 0, 2.6)),
    V(1318, (STORE - 0.20, -2.8, 1.65), 4.9, 12, .1, to=4.2, who=("milo",)),
    V(1344, (0, 0, 0), 1, who=("milo@1362-1376", "grandma@1362-1376"), fly=[(1344, (GRAN + .4, 0, 3.0), 12.5, 30, 7.0), (1362, (GRAN - .15, -2.1, 1.95), 6.2, 10, .1), (1376, (GRAN - .15, -2.1, 1.95), 6.0, 8, .1)]),
    V(1376, (GRAN + .75, -1.4, 2.35), 4.1, -10, -.1, to=3.7, focus="grandma", who=("grandma",)),
    V(1407, (0, 0, 0), 1, who=("milo@1407-1424",), fly=[(1407, (GRAN - .20, -2.1, 1.95), 5.6, -8, .1), (1420, (GRAN - .20, -2.1, 1.95), 5.8, -8, .1), (1440, (GRAN + .3, 0, 3.0), 12.5, -26, 6.5)]),   # and away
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
    mp4_settings(sc, out / "in_this_town_bed_wont_let_go.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_bed_wont_let_go_{args.version}.mp4"
    mp4_settings(sc, mp4)
    if args.vo:
        seq.new_sound("vo", str(Path(args.vo).resolve()), 2, 0)
        sc.render.ffmpeg.audio_codec, sc.render.ffmpeg.audio_bitrate = "AAC", 192
    bpy.ops.render.render(animation=True, scene=sc.name)
    print("Saved", mp4)


def main():
    args = parse_args()
    global bpy, np, Matrix, Vector, TEMPLATE, MATS
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector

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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_bed_wont_let_go.blend"))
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
