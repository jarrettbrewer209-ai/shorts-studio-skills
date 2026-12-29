"""In This Town: "If your phone dies, you shut off" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, twelve places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with seven more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_phone_dies.py -- --version tiktok --out renders
    blender -b -P in_this_town_phone_dies.py -- --version shorts --out renders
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
    00.00-02.60  In this town, if your phone dies, YOU shut off.
    02.80-04.80  And mine's at one percent.
    05.05-07.60  Dave hit zero at the mall. Now he's a mannequin.
    07.80-10.30  Jax fell in the pool. So we put him in rice.
    10.55-13.10  Grandma has a flip phone. She's been at a hundred since 2004.
    13.30-16.60  * I bought a cheap charger online. It's a hamster.
    16.80-20.60  * My boss unplugs people who talk too long in meetings.
    20.80-23.30  I tried the airport. One outlet. Everybody.
    23.55-26.80  * The teacher asked a question. The whole class went on airplane mode.
    27.05-29.30  I tried low power mode. A snail passed me.
    29.55-33.30  * Then I needed an update. I stood there for four hours.
    33.55-37.80  * I met a guy at a hundred percent. He goes outside. Nobody trusts him.
    38.05-40.30  Then I found it. A free outlet. At the laundromat.
    40.55-42.30  I plugged in. And my phone woke up.
    42.55-44.30  It said, "Thanks. I was starving."
    44.55-47.05  It wasn't charging me. It was charging FROM me.
    47.30-51.80  * I looked around. Every phone in town was at a hundred. And everybody else was at two.
    52.05-56.50  * So I pulled the plug and ran. But it had my location.
    56.80-59.80  Then it played dead. So I'd plug it in again.

VOICEOVER, SHORTS
    00.00-02.60  In this town, if your phone dies, YOU shut off.
    02.80-04.80  And mine's at one percent.
    05.05-07.60  Dave hit zero at the mall. Now he's a mannequin.
    07.80-10.30  Jax fell in the pool. So we put him in rice.
    10.55-13.10  Grandma has a flip phone. She's been at a hundred since 2004.
    13.30-15.80  I tried the airport. One outlet. Everybody.
    16.05-18.30  I tried low power mode. A snail passed me.
    18.55-20.80  Then I found it. A free outlet. At the laundromat.
    21.05-22.80  I plugged in. And my phone woke up.
    23.05-24.80  It said, "Thanks. I was starving."
    25.05-27.55  It wasn't charging me. It was charging FROM me.
    27.80-30.80  Then it played dead. So I'd plug it in again.
  The phone faints in the last frame, and it is still fainting in the first one.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 318), (744, 924), (318, 384), (924, 1008), (384, 444), (1008, 1212), (444, 666), (1212, 1440), (666, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_phone_dies.py", description="Build and render the short.")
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
    for name, c in (("lid", "3a9fd0"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
WASH, MALL, OFFICE, CLASS = 200, 280, 360, 440
POOL, SKATE, AIRPORT, CANAL = 800, 1000, 1200, 1400
COURT, PLAZA, SQUARE, MEADOW, STREET = 1600, 1800, 1816, 2000, 2200


def room(p, X, wall, floor, up="brickred", w=13.0, h=3.4):
    """A dollhouse room: back wall at y = 0, floor, and the house above it."""
    p += [((X, .15, h / 2), (w, .3, h), wall, .01, None), ((X, -5, -.1), (w, 10.6, .2), floor, .01, None), ((X, -.05, h + .15), (w, .7, .3), "spruce", .03, None), ((X, .15, h + 3.8), (w, .3, 7), up, .01, None), ((X, -.03, .1), (w, .08, .2), "white", .01, None)]
    p += [((X - 5 + k * 2.5, -.02, h + 2.0 + j * 2.6), (1.3, .1, 1.6), "glass", .02, "fit") for k in range(5) for j in range(2)]


def disc(x, y, z, w, d, mat, bev=.02):
    """A round plate that faces the camera."""
    return [((x, y, z), (w, d, w * .56), mat, bev, None), ((x, y, z), (w * .80, d * .995, w * .82), mat, bev, None), ((x, y, z), (w * .54, d * .99, w), mat, bev, None)]


def outlet(x, y, z, s=1.0):
    return [((x, y, z), (.52 * s, .06, .62 * s), "white", .03, None), ((x, y - .03, z), (.42 * s, .03, .50 * s), "wool", .02, None)] + [((x + q * .10 * s, y - .05, z + .06 * s), (.06 * s, .03, .18 * s), "black", .005, None) for q in (-1, 1)] + [((x, y - .05, z - .13 * s), (.10 * s, .03, .10 * s), "black", .01, None)]


def tree(p, x, y, r, leaf="leaves", s=1.0):
    p += [((x, y, 1.2 * s), (.5 * s, .5 * s, 2.4 * s), "log", .02, None)] + [((x + i * .9 * s, y + j * .9 * s, (2.9 + k * .9) * s), (.92 * s, .92 * s, .92 * s), leaf, .05, None) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1, 2) if r.random() < (.95, .95, .45)[k]]


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 31, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (POOL + 3, 30, 0)
    top = bpy.data.objects.new("Skyline3", ob.data)
    bpy.context.scene.collection.objects.link(top)
    top.location = (OFFICE - 3, 30, -14)                                            # seen from the top floor
    for x, y in ((SKATE - 5, 24), (AIRPORT + 4, 46), (CANAL + 1, 30), (COURT - 4, 24), (PLAZA + 5, 27), (MEADOW - 2, 44), (STREET, 26), (STREET + 60, 26), (STREET - 60, 26)):
        o2 = bpy.data.objects.new("Skyline2", ob.data)
        bpy.context.scene.collection.objects.link(o2)
        o2.location = (x, y, 0)


def build_sets():
    p = []
    r = random.Random(3)
    # --- the laundromat
    X = WASH
    room(p, X, "mint", "checkb", up="brickred")
    for k, x in enumerate((-5.0, -3.8, -2.6, -1.4, 2.2, 3.4, 4.6)):
        for j in range(2):
            z = .68 + j * 1.32
            p += [((X + x, -.50, z), (1.14, .95, 1.28), "white", .05, None), ((X + x, -.99, z + .50), (1.0, .05, .18), "wool", .01, None), ((X + x - .34, -1.02, z + .50), (.12, .05, .12), "red" if j else "roof_blue", .02, None), ((X + x + .30, -1.02, z + .50), (.26, .05, .10), "lime", .01, None)]
            p += disc(X + x, -1.00, z - .08, .86, .10, "metal") + disc(X + x, -1.05, z - .08, .66, .06, "glassd")
            p += [((X + x + r.uniform(-.14, .14), -1.08, z - .22 + r.uniform(-.05, .1)), (.22, .04, .16), r.choice(("red", "yellow", "kidtop", "petal", "lilac", "hoodie")), .03, None) for _ in range(3)]
        if k % 2 == 0:
            p += [((X + x - .2, -.55, 2.98), (.34, .30, .56), ("hoodie", "roof_blue", "lime", "lilac")[k // 2], .03, None), ((X + x + .28, -.6, 2.86), (.34, .34, .32), "wool2", .08, None)]
    p += outlet(X + .40, -.03, 1.35, 1.1) + [((X + .40, -.05, 2.75), (1.9, .10, .60), "roof_blue", .04, None)] + disc(X - .15, -.12, 2.75, .40, .05, "white", .01) + disc(X + .40, -.12, 2.75, .40, .05, "kidtop", .01) + disc(X + .95, -.12, 2.75, .40, .05, "white", .01)
    # --- the shop window at the mall
    X = MALL
    room(p, X, "rose", "tile", up="creamstone")
    p += [((X, -2.6, .10), (6.4, 3.4, .20), "oak", .03, None), ((X, -.05, 1.8), (4.6, .10, 2.6), "petal", .03, None)] + [((X + x, -.15, 3.05), (.30, .30, .26), "lantern", .04, None) for x in (-2, -.7, .7, 2)] + [((X + x, -.10, 1.7), (.7, .12, 3.4), "roof_blue", .04, None) for x in (-2.8, 2.8)]
    for x, m in ((-1.95, "kidtop"), (1.80, "lilac")):                                    # the colleagues
        x, y = X + x, -1.9
        p += [((x, y, .28), (.9, .8, .14), "white", .04, None), ((x, y, .85), (.42, .24, 1.0), "wool", .05, None), ((x, y, 1.65), (.52, .28, .70), m, .05, None), ((x, y, 2.10), (.14, .14, .2), "wool", .03, None), ((x, y, 2.40), (.44, .44, .48), "wool", .08, None)] + [((x + s * .36, y, 1.62), (.16, .20, .72), m, .04, None) for s in (-1, 1)]
    p += [((X - .30, -3.0, .30), (1.3, 1.1, .20), "white", .05, None)]
    # --- the meeting room, top floor
    X = OFFICE
    p += [((X, -5, -.1), (13, 10.6, .2), "concrete", .01, None), ((X, .1, .3), (13, .2, .6), "white", .02, None), ((X, .1, 5.0), (13, .3, .5), "white", .03, None)] + [((X - 5.6 + k * 2.0, .1, 2.7), (.14, .2, 4.4), "white", .02, None) for k in range(7)] + [((X, .12, 2.7), (13, .06, .10), "white", .01, None)]
    p += [((X, -2.75, .84), (5.6, 1.3, .12), "oak", .04, None)] + [((X + s * 2.2, -2.75, .4), (.3, 1.0, .8), "metalb", .03, None) for s in (-1, 1)] + [((X + x, -2.85, .93), (.42, .32, .04), "white", .01, None) for x in (-1.0, .15, 1.5)] + [((X + x + .36, -2.95, 1.00), (.14, .14, .18), "red", .03, None) for x in (-1.0, .15)]
    # --- the classroom
    X = CLASS
    room(p, X, "cream", "oak", up="bluestone")
    p += [((X + .1, -.05, 2.15), (5.0, .10, 1.7), "spruce", .03, None), ((X + .1, -.10, 2.15), (4.8, .06, 1.5), "roof_green", .01, None)] + [((X + .1 + x, -.14, z), (w, .02, .06), "white", .003, None) for x, z, w in ((-1.6, 2.6, .9), (-1.5, 2.4, 1.1), (1.5, 2.6, .8))] + [((X - .1 + k * .2, -.14, 2.5 - .12 * abs(k - 2)), (.12, .02, .12), "white", .003, None) for k in range(5)]
    for x, y in ((-.05, -2.9), (1.45, -2.9), (.70, -1.7), (2.25, -1.7)):
        p += [((X + x, y - .35, .62), (.95, .55, .08), "oak", .02, None)] + [((X + x + s * .38, y - .35, .3), (.08, .4, .6), "metal", .01, None) for s in (-1, 1)] + [((X + x - .2, y - .35, .68), (.3, .22, .05), ("red", "kidtop", "yellow", "lilac")[int(x * 2) % 4], .01, None)]
    build_boxes("Sets_rooms", p, jitter=.03)
    p = []
    # --- the pool
    X = POOL
    p += [((X, 5, -.32), (90, 60, .2), "tile", .01, None), ((X, -4.6, -.1), (90, 8.6, .2), "stone", .01, None), ((X, 3.9, -.12), (15, 8.2, .16), "water", .01, None), ((X, 10.5, -.1), (90, 5, .2), "stone", .01, None), ((X, -.30, .04), (15.4, .5, .12), "white", .03, None), ((X, 8.1, .04), (15.4, .5, .12), "white", .03, None)]
    p += [((X - 5 + k * 2.5, 3.9, -.02), (.12, 8, .06), "red" if k % 2 else "white", .02, None) for k in range(5)] + [((X + 2.9, 1.5, 1.2), (.8, 3.4, .12), "kidtop", .03, None), ((X + 2.9, 2.9, .55), (.5, .5, 1.2), "metal", .03, None)]
    for x, m in ((-3.4, "red"), (3.9, "yellow"), (.4, "roof_blue")):
        p += [((X + x, 10.2, 1.6), (.12, .12, 3.2), "white", .02, None)] + [((X + x, 10.2, 3.1 + k * .2), (3.2 - k * .9, 3.2 - k * .9, .2), "white" if k % 2 else m, .04, None) for k in range(4)] + [((X + x + 1.5, 9.8, .35), (.9, 2.2, .3), m, .05, None)]
    # --- the skate park
    X = SKATE
    p += [((X, 5, -.1), (90, 60, .2), "concrete", .01, None)]
    for s in (-1, 1):
        p += [((X + s * (2.7 + k * .34), .8, .5 * (.10 * k * k * .55 + .08)), (.36, 5.4, .10 * k * k * .55 + .08), "bluestone", .01, None) for k in range(8)] + [((X + s * 6.4, .8, 1.35), (2.2, 5.4, 2.7), "bluestone", .03, None), ((X + s * 5.25, .8, 2.74), (.12, 5.4, .12), "metal", .03, None)]
    p += [((X + .2, 3.6, 1.1), (6.8, .4, 2.2), "creamstone", .03, None)] + [((X + .2 + x, 3.36, z), (w, .06, h), m, .06, None) for x, z, w, h, m in ((-2.2, 1.2, 1.4, .9, "lilac"), (-1.1, 1.0, 1.1, 1.1, "yellow"), (.1, 1.25, 1.3, .8, "hoodie"), (1.3, 1.0, 1.2, 1.0, "lime"), (2.4, 1.2, 1.1, .8, "kidtop"))]
    tree(p, X - 4.5, 7.5, r)
    tree(p, X + 5.0, 8.0, r, "leaves_pink")
    # --- the airport
    X = AIRPORT
    p += [((X, -4.6, -.1), (30, 10.4, .2), "tile", .01, None), ((X, 40, -.3), (120, 78, .2), "asphalt", .01, None), ((X, .5, .2), (30, .3, .4), "metal", .03, None), ((X, .5, 5.6), (30, .5, .9), "white", .04, None)] + [((X - 9 + k * 2.6, .5, 2.8), (.16, .3, 5.0), "metal", .02, None) for k in range(8)]
    p += [((X + .55, -1.5, 2.7), (.95, .95, 5.4), "white", .06, None), ((X + .55, -1.5, 2.95), (1.05, 1.05, .16), "yellow", .03, None)] + outlet(X + .55, -2.0, 3.45, 1.15)
    p += [((X - .5, 9, 2.3), (13, 2.1, 2.1), "white", .5, None), ((X - 7.2, 9, 3.9), (1.6, .3, 3.0), "roof_blue", .10, None), ((X + .4, 6.6, 1.7), (2.6, 4.6, .25), "metal", .08, None), ((X + .6, 6.4, 1.1), (1.8, .9, .9), "roof_blue", .18, None), ((X + 5.5, 7.95, 2.75), (.9, .1, .5), "glassd", .04, None), ((X - .5, 7.93, 1.9), (13, .06, .22), "roof_blue", .02, None)] + [((X - 4.6 + k * .9, 7.93, 2.6), (.36, .08, .46), "glassd", .06, None) for k in range(10)] + [((X + x, 8.6, .55), (.5, .5, 1.1), "black", .12, None) for x in (-2.6, 4.2)]
    p += [((X + x, y, .42), (.72, .42, .84), m, .07, None) for x, y, m in ((-2.35, -2.2, "red"), (2.35, -2.9, "roof_blue"), (2.9, -2.0, "lilac"))] + [((X + x, y, 1.0), (.4, .06, .36), "metalb", .02, None) for x, y in ((-2.35, -2.2), (2.35, -2.9), (2.9, -2.0))]
    # --- the canal
    X = CANAL
    p += [((X, -4.0, -.1), (90, 9.2, .2), "cobble", .01, None), ((X, 5.5, -.65), (90, 11, .2), "water", .01, None), ((X, .45, -.4), (90, .3, .9), "stone", .02, None), ((X, 13.5, -.1), (90, 5, .3), "stone", .02, None)]
    p += [((X - 9 + k * 1.5, .2, .5), (.12, .12, 1.0), "black", .02, None) for k in range(13)] + [((X, .2, z), (19, .08, .08), "black", .02, None) for z in (.98, .6)] + [((X - 7.5 + k * 3.0, .05, .98), (1.1, .5, .34), "spruce", .03, None) for k in range(6)] + [((X - 7.9 + k * 3.0 + j * .2, .0, 1.22), (.2, .24, .22), ("red", "yellow", "petal", "lilac", "white")[(j + k) % 5], .05, None) for k in range(6) for j in range(5)]
    for k in range(-5, 6):
        x, h, m = X + k * 2.9, 6.4 + (k * 7 % 4) * .7, ("brickred", "creamstone", "bluestone", "roof_green", "rose")[k % 5]
        p += [((x, 14.5, h / 2), (2.8, 3, h), m, .03, None), ((x, 14.5, h + .3), (1.8, 3, .7), m, .03, None), ((x, 14.5, h + .9), (.9, 3, .6), m, .03, None), ((x, 12.95, .95), (.8, .1, 1.7), "white", .03, None)] + [((x + q * .75, 12.95, z), (.72, .1, 1.1), "glass", .02, "fit") for q in (-1, 1) for z in (2.9, 4.8)]
    p += [((X + 2.2, 4.6, -.25), (4.6, 1.5, .7), "red", .12, None), ((X + 2.0, 4.6, .4), (2.2, 1.2, .8), "white", .06, None), ((X + 2.0, 3.98, .45), (1.6, .05, .4), "glassd", .02, None)]
    build_boxes("Sets_outside", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(8)
    # --- the basketball court
    X = COURT
    p += [((X, 5, -.1), (90, 60, .2), "asphalt", .01, None), ((X, -2.4, -.08), (11, 9, .2), "roof_red", .01, None)] + [((X, y, .025), (11, .12, .02), "white", .004, None) for y in (1.9, -6.6)] + [((X + s * 5.4, -2.4, .025), (.12, 8.6, .02), "white", .004, None) for s in (-1, 1)] + [((X, -1.0, .025), (3.6, .12, .02), "white", .004, None)]
    p += [((X - 1.9, 2.5, 2.2), (.26, .26, 4.4), "metalb", .03, None), ((X - 1.9, 2.1, 4.6), (2.4, .14, 1.6), "white", .03, None), ((X - 1.9, 2.0, 4.4), (.9, .05, .08), "red", .01, None), ((X - 1.9, 1.62, 4.05), (.8, .7, .08), "hoodie", .03, None)] + [((X - 1.9 + q * .28, 1.40, 3.7), (.05, .05, .6), "white", .01, None) for q in (-1, 0, 1)]
    p += [((X - 9 + k * 1.5, 3.4, 1.6), (.10, .10, 3.2), "metal", .02, None) for k in range(13)] + [((X, 3.4, z), (19, .07, .07), "metal", .02, None) for z in (.4, 1.2, 2.0, 2.8, 3.2)]
    tree(p, X + 4.2, 6.5, r)
    tree(p, X - 5.0, 7.0, r)
    # --- the fountain square
    X = PLAZA
    p += [((X, 5, -.1), (120, 60, .2), "creamstone", .01, None)] + [((X, 2.6, .2 + 0 * k), (5.6 - k * .0, 3.2, .5), "stone", .06, None) for k in (0,)] + [((X, 2.6, .30), (4.4, 4.2, .5), "stone", .06, None), ((X, 2.6, .52), (4.6, 2.5, .10), "water", .02, None), ((X, 2.6, 1.0), (.7, .7, 1.4), "stone", .06, None), ((X, 2.6, 1.75), (2.0, 1.6, .26), "stone", .08, None), ((X, 2.6, 1.90), (1.7, 1.3, .08), "water", .02, None), ((X, 2.6, 2.4), (.4, .4, 1.0), "stone", .06, None)]
    p += [((X + s * (.5 + k * .16), 2.3, 2.9 - .16 * k * k), (.13, .13, .30), "tear", .04, None) for s in (-1, 1) for k in range(5)]
    for s in (-1, 1):
        p += [((X + s * 4.6, 1.2, .4), (1.1, 1.1, .8), "stone", .05, None), ((X + s * 4.6, 1.2, 1.2), (1.2, 1.2, 1.0), "leaves", .06, None), ((X + s * 3.4, -.2, 1.8), (.14, .14, 3.6), "black", .02, None), ((X + s * 3.4, -.2, 3.7), (.42, .42, .5), "lantern", .04, None)]
    # --- the meadow in the park
    X = MEADOW
    p += [((X, 8, -.1), (120, 70, .2), "meadow", .01, None), ((X, 9.5, -.04), (120, 3, .16), "path", .01, None)]
    for k in range(230):
        x, y, h = X + r.uniform(-6, 6), r.uniform(-6.4, 7), r.uniform(.12, .34)
        p.append(((x, y, h / 2), (.05, .05, h), "blade", .01, None))
        if k % 3 == 0:
            p.append(((x, y, h), (.16, .16, .12), r.choice(("white", "yellow", "petal", "scoop", "lilac", "red")), .03, None))
    for x, y, m in ((-6.5, 13, "leaves"), (-2.8, 15, "leaves_pink"), (1.6, 13.5, "leaves"), (5.6, 14.5, "leaves"), (9, 13, "leaves_pink")):
        tree(p, X + x, y, r, m, 1.15)
    p += [((X + x, -.55 + (k % 2) * .3, .42 + (k % 3) * .1), (.95, .9, .95), "leaves", .08, None) for k, x in enumerate((-.75, -.05, .55, 1.15, 1.8))]            # a bush to spy from
    # --- the avenue: only the road; the shops move past it
    p += [((STREET, 5, -.1), (120, 60, .2), "asphalt", .01, None)]
    build_boxes("Sets_tiktok", p, jitter=.04)
    b = [((0, .4, .08), (90, 3.6, .16), "concrete", .02, None)]                       # the shops
    for k in range(-9, 10):
        x, m = k * 4.6, ("creamstone", "bluestone", "rose", "brickred")[k % 4]
        a = ("roof_green", "yellow", "lilac", "red", "kidtop")[k % 5]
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
FROZEN = [(1016, 1103)]                                     # an update is being installed


def frozen(f):
    return any(a <= f <= b for a, b in FROZEN)


GUY = dict(skin="d99a6c", nose="c98a5e", blush="ef9a86", hair="f0cf6a", brow="c9a43c", eye="2f8f5f", top="ffffff", trim="49d36a", legs="3fae6a", shoe="f0ede4", quiff=1, band="49d36a")


def cast_and_animate():
    kids = [dict(MILO, beard=0, hood=0, frames=None, top=t, trim=t, hair=h, brow=h, eye=e) for t, h, e in (("6ec3e8", "2b1a16", "4a7a3c"), ("a96bb5", "e3c25a", "3f6fae"), ("d8433b", "5e3519", "2c6e6a"), ("4fa36b", "a5672f", "3a2a1c"))]
    gray = {k: (lambda c: "{0:02x}{0:02x}{0:02x}".format(round(.3 * int(c[:2], 16) + .59 * int(c[2:4], 16) + .11 * int(c[4:], 16))))(v) if isinstance(v, str) else v for k, v in MILO.items()}
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("grandma", GRANDMA, .84), ("boss", BOSS, 1.04), ("girl", GIRL, .95), ("gray", gray, 1), ("guy", GUY, 1.22), *((f"kid{i}", k, .66) for i, k in enumerate(kids)))}
    look = dict(MILO, top="4f86c2", trim="4f86c2", hair="a5672f", brow="a5672f", hood=0, pocket=0, beard=0, frames=None, quiff=1, legs="6b5a48", shoe="2a2622")
    c["dave"] = Actor("Minecraft_Rig_Dave", look, (0, 25, -60), 0, .99)
    milo, jax, grandma, boss, girl, dave, gray, guy = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave", "gray", "guy"))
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

    off = dict(eyes=.12, brow=-.4, mouth=.12, mouthw=1.4)                        # nobody is home
    W = WASH - .92                                                               # where I stand in the laundromat

    # 1 | 0-66 | "In this town, if your phone dies, YOU shut off."
    cut(0, milo)
    place(milo, 0, W, -3.0, yaw=8, turn=40, armL=70, armR=60, outL=40, outR=20, eyes=1.7, brow=1.5, mouth=1.0)
    milo.to(3, 9, "BACK", armL=128, armR=128, outL=-42, outR=-42, mouth=1.8, eyes=1.9, brow=1.8, lean=-8, x=W - .10)        # it is falling on me
    milo.shake(11, 34, "side", 5)
    milo.to(40, 44, turn=0, lean=0, armL=30, armR=30, outL=16, outR=16, eyes=1.7, brow=1.6, mouth=1.2)

    # 2 | 66-120 | "And mine's at one percent."
    cut(66, milo)
    place(milo, 66, W + .10, -3.0, yaw=0, turn=0, nod=-18, armL=20, armR=20, eyes=1.5, brow=1.4, mouth=.5, mouthw=1.2)             # looks up at his battery
    milo.to(80, 84, nod=0, eyes=1.9, brow=1.8, mouth=.25, mouthw=1.8)
    milo.to(92, 97, armL=118, armR=118, outL=-42, outR=-42, mouth=1.7, mouthw=1.0)
    milo.shake(98, 118, "turn", 10)

    # 3 | 120-186 | "Dave hit zero at the mall. Now he's a mannequin."
    cut(120, dave, girl)
    X = MALL
    place(dave, 120, X - .30, -3.0, .40, 0, turn=10, armL=60, outL=10, eyes=1.0, brow=.4, mouth=.6, mouthw=1.4)
    place(girl, 120, X + 2.6, -3.5, .0, -60, eyes=1.0, brow=.6, mouth=.4, mouthw=1.4)
    dave.to(128, 133, "QUAD", nod=34, armL=0, armR=0, lean=12, turn=0, **off)
    girl.walk(134, 154, X + .92, -3.6, step=5)
    dave.to(144, 149, "BACK", nod=-6, lean=0, armR=60, outR=60, armL=30, outL=40, turn=-24, tilt=8, twist=12)                # strike a pose
    girl.to(156, 160, yaw=-42, turn=-10, eyes=1.5, brow=1.2, mouth=.9, mouthw=1.5)
    girl.to(164, 169, armR=120, outR=-20)

    # 4 | 186-252 | "Jax fell in the pool. So we put him in rice."
    cut(186, jax, milo)
    X = POOL
    place(jax, 186, X + .72, -2.55, 1.15, -6, armL=140, armR=140, outL=-10, outR=-10, eyes=1.7, brow=1.5, mouth=1.6, mouthw=1.2)
    jax.to(187, 194, "BOUNCE", z=.42)
    jax.to(196, 200, armL=100, armR=100, outL=40, outR=40, eyes=1.1, brow=.8, mouth=.3, mouthw=1.7, turn=-26)
    wave(jax, 206, 222, "tilt", -12, 12, 4)                                      # water in the ear
    jax.to(232, 236, turn=0, tilt=0, eyes=.65, brow=-.2, mouth=.15, mouthw=1.8)
    place(milo, 186, X - .98, -3.0, 0, 30, armL=110, armR=110, outL=-10, outR=-10, eyes=1.0, brow=.4, mouth=.5, mouthw=1.6)
    wave(milo, 196, 228, "armL", 96, 122, 4)
    milo.to(236, 240, turn=-30, eyes=.8, brow=.8, mouth=.6, mouthw=1.9)

    # 5 | 252-318 | "Grandma has a flip phone. She's been at a hundred since 2004."
    cut(252, grandma, milo, girl)
    X = SKATE
    place(grandma, 252, X + 2.1, -2.2, .55, -70, armL=70, armR=70, outL=40, outR=40, lean=14, eyes=.9, brow=-.1, mouth=1.0, mouthw=1.8, angry=8)
    grandma.to(252, 262, "QUAD", x=X + .75, z=.14)
    grandma.to(262, 275, "QUART", z=1.75, sq=1.0)
    grandma.to(262, 288, "SINE", x=X - .30, yaw=-430)
    grandma.to(275, 288, "QUAD", z=.14)
    grandma.to(288, 291, "SINE", sq=.80)
    grandma.to(291, 298, "BACK", sq=1, lean=0, yaw=-360, armL=150, outL=-10, armR=20, outR=20, eyes=.75, brow=.7, mouth=1.2, mouthw=2.0, angry=0)
    place(milo, 252, X - 1.55, -.9, 0, 24, eyes=1.7, brow=1.6, mouth=1.4, armL=20, armR=20)
    place(girl, 252, X + 1.45, -.8, 0, -24, eyes=1.7, brow=1.6, mouth=1.4, armL=20, armR=20)
    for a in (milo, girl):
        a.to(294, 299, "BACK", armL=150, armR=150, outL=-30, outR=-30, mouthw=1.7)

    # 6 | 318-384 | "I tried the airport. One outlet. Everybody."
    pile = [(jax, .10, -2.75, .05, -20, 1.0), (boss, 1.20, -2.75, .0, 24, 1.0), (dave, .70, -2.40, .95, 0, 1.0), (girl, -.10, -2.15, .70, -30, 1.0), (c["kid1"], 1.30, -2.35, 1.45, 30, 1.0), (c["kid2"], .30, -2.35, 1.70, -12, 1.0)]
    cut(318, milo, *(q[0] for q in pile))
    X = AIRPORT
    for i, (a, dx, y, z, yaw, _) in enumerate(pile):
        place(a, 318, X + dx, y, z, yaw, armL=150, armR=130, outL=-10, outR=-10, eyes=1.4, brow=.2, angry=14, mouth=1.3, mouthw=1.3)
        for j, f in enumerate(range(318 + i, 378, 6)):
            a.to(f, f + 6, "SINE", side=(9, -9)[(i + j) % 2], armL=(150, 118)[j % 2], armR=(118, 150)[j % 2], z=z + (.0, .07)[(i + j) % 2])
    place(milo, 318, X - 1.02, -3.3, 0, 0, turn=36, armL=60, armR=10, outL=-10, eyes=1.0, brow=.5, mouth=.5, mouthw=1.5)
    milo.to(330, 334, eyes=1.7, brow=1.6, mouth=.8, mouthw=1.0, armL=10)
    milo.to(356, 360, turn=0, eyes=.65, brow=-.2, mouth=.15, mouthw=1.8)

    # 7 | 384-444 | "I tried low power mode. A snail passed me."
    cut(384, gray)
    X = CANAL
    place(gray, 384, X - .72, -2.7, 0, 40, turn=-14, eyes=.45, brow=-.3, mouth=.15, mouthw=1.5, lean=10, armL=26, armR=-10)
    gray.to(384, 444, "LINEAR", x=X - .36)
    gray.to(386, 414, "SINE", legL=40, legR=-20, z=.03, armR=30, armL=-16)
    gray.to(414, 440, "SINE", legL=8, legR=0, z=0, armR=6, armL=10)
    gray.to(420, 432, "SINE", turn=6, eyes=.8, brow=.4)

    # 8 | 444-504 | "Then I found it. A free outlet. At the laundromat."
    cut(444, milo)
    place(milo, 444, WASH - 2.6, -3.1, 0, 90, eyes=1.2, brow=.8, mouth=.6, armL=20, armR=20)
    milo.walk(444, 460, W, -3.0, step=5)
    milo.to(461, 465, yaw=24, turn=20, eyes=1.9, brow=1.8, mouth=1.5, mouthw=1.4, armL=60, armR=60, outL=40, outR=40)
    milo.to(472, 478, "BACK", armL=150, armR=150, outL=-20, outR=-20, mouthw=1.9)
    milo.to(488, 492, yaw=10, turn=0, armL=110, armR=110, outL=-40, outR=-40, eyes=1.5, brow=1.5, mouth=1.0)

    # 9 | 504-552 | "I plugged in. And my phone woke up."
    cut(504, milo)
    place(milo, 504, W, -3.0, 0, 12, turn=24, armL=20, armR=20, eyes=.6, brow=.8, mouth=.6, mouthw=1.9)
    milo.to(526, 531, "BACK", lean=-12, eyes=1.9, brow=1.8, mouth=1.5, mouthw=1.0, armL=70, armR=70, outL=30, outR=30, x=W - .12)

    # 10 | 552-600 | "It said, 'Thanks. I was starving.'"
    cut(552, milo)
    place(milo, 552, W, -3.0, 0, 10, turn=34, armL=20, armR=20, eyes=1.7, brow=1.5, mouth=.4, mouthw=1.2, lean=-4)
    milo.to(582, 586, turn=0, eyes=1.1, brow=.7, mouth=.2, mouthw=1.8, lean=0)

    # 11 | 600-666 | "It wasn't charging me. It was charging FROM me."
    cut(600, milo)
    place(milo, 600, W, -3.0, 0, 6, turn=10, armL=60, armR=60, outL=40, outR=40, eyes=1.7, brow=1.5, mouth=1.2)
    milo.shake(600, 632, "side", 4)
    milo.to(633, 660, "SINE", eyes=.5, brow=-.3, mouth=.3, mouthw=1.4, armL=6, armR=6, outL=5, outR=5, nod=16, lean=12, z=-.0)

    # 12 | 666-744 | "Then it played dead. So I'd plug it in again."  (and it is still falling in frame 0)
    cut(666, milo)
    place(milo, 666, W, -3.0, 0, 8, turn=26, nod=8, armL=6, armR=6, eyes=.7, brow=-.1, mouth=.2, mouthw=1.5, lean=8)
    milo.to(690, 695, "BACK", nod=0, lean=0, eyes=1.5, brow=1.3, mouth=.6, mouthw=1.0)
    milo.to(708, 712, turn=0, eyes=.7, brow=-.2, mouth=.15, mouthw=1.8)                         # really?
    milo.to(732, 743, "SINE", turn=40, lean=0, armL=70, armR=60, outL=40, outR=20, eyes=1.7, brow=1.5, mouth=1.0, mouthw=1.0)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-828 | "I bought a cheap charger online. It's a hamster."
    cut(744, milo)
    X = COURT
    place(milo, 744, X - .98, -3.0, 0, 8, turn=30, armL=30, armR=20, eyes=1.3, brow=.9, mouth=.8, mouthw=1.7)
    milo.to(760, 764, armL=130, outL=-20, mouth=1.2)
    milo.to(790, 794, turn=36, armL=10, outL=5, eyes=1.2, brow=.6, mouth=.3, mouthw=1.4)
    milo.to(808, 812, turn=0, eyes=.65, brow=-.2, mouth=.15, mouthw=1.8)
    # 828-924 | "My boss unplugs people who talk too long in meetings."
    cut(828, milo, dave, boss)
    X = OFFICE
    place(milo, 828, X - 1.18, -1.75, 0, 6, turn=24, armL=20, armR=20, eyes=.6, brow=.1, mouth=.2, mouthw=1.5)
    place(dave, 828, X + .12, -1.75, 0, 0, turn=-10, armL=70, armR=40, outL=20, outR=20, eyes=1.1, brow=.8, mouth=1.0, mouthw=1.4)
    place(boss, 828, X + 1.42, -1.70, 0, -14, turn=-20, eyes=.6, brow=-.3, angry=14, mouth=.2, mouthw=1.4, armR=10, armL=60, outL=-20)
    for j, f in enumerate(range(830, 872, 3)):
        dave.to(f, f + 3, "SINE", mouth=(.2, 1.4)[j % 2], armL=(60, 100)[j // 2 % 2], armR=(90, 40)[j // 2 % 2])
    boss.to(862, 866, armL=120, outL=0)
    boss.to(872, 876, "BACK", armL=30, outL=30, lean=-6)                                       # pop
    dave.to(874, 882, "QUAD", nod=38, lean=30, armL=20, armR=20, turn=0, side=0, **off)
    milo.to(880, 884, turn=36, eyes=1.7, brow=1.6, mouth=.6, mouthw=.9)
    boss.to(888, 892, turn=-44, eyes=.8, brow=.6, angry=0, mouth=.4, mouthw=1.9, lean=0)
    milo.to(898, 902, turn=0, eyes=1.5, brow=1.3, mouth=.08, mouthw=1.9)                       # I have no questions
    # 924-1008 | "The teacher asked a question. The whole class went on airplane mode."
    desks = ((-.05, -2.9), (1.45, -2.9), (.70, -1.7), (2.25, -1.7))
    cut(924, girl, *(c[f"kid{i}"] for i in range(4)))
    X = CLASS
    place(girl, 924, X - 1.12, -2.3, 0, 26, turn=10, armL=120, outL=10, armR=10, eyes=1.1, brow=.8, mouth=1.0, mouthw=1.4)
    wave(girl, 926, 946, "mouth", .3, 1.2, 3)
    girl.to(954, 958, armL=30, eyes=1.7, brow=1.5, mouth=.5, mouthw=1.0)
    girl.to(984, 988, yaw=0, turn=0, eyes=.65, brow=-.2, mouth=.15, mouthw=1.8, armL=6)
    for i, (dx, y) in enumerate(desks):
        k = c[f"kid{i}"]
        place(k, 924, X + dx, y + .22, .22, -6, eyes=1.3, brow=1.0, mouth=.2, mouthw=1.2)
        k.to(946 + i * 2, 951 + i * 2, "BACK", armL=0, armR=0, outL=88, outR=88, eyes=.12, brow=.5, mouth=.3, mouthw=2.0)          # wings out
        k.to(954 + i * 2, 966 + i * 2, "SINE", z=.72 + .14 * (i % 2), lean=10)
        for j, f in enumerate(range(966 + i * 2, 1000, 9)):
            k.to(f, f + 9, "SINE", side=(16, -16)[(i + j) % 2], z=(.86, .70)[(i + j) % 2] + .10 * (i > 1), yaw=(14, -14)[(i + j) % 2])
    # 1008-1104 | "Then I needed an update. I stood there for four hours."
    cut(1008, milo, jax)
    X = PLAZA
    place(milo, 1008, X - .55, -2.9, 0, 0, armL=60, outL=10, armR=-20, legL=22, legR=-18, eyes=1.0, brow=.4, mouth=1.1, mouthw=1.0, lean=4)
    milo.put(1016, eyes=.45, brow=-.2)                                                          # frozen in the middle of a word
    place(jax, 1008, X + 2.6, -3.1, 0, -60, eyes=1.0, brow=.5, mouth=.4, mouthw=1.4)
    jax.walk(1046, 1064, X + .45, -3.0, step=5)
    jax.to(1066, 1070, yaw=0, turn=-20, armL=116, outL=26, eyes=.8, brow=.8, mouth=.9, mouthw=2.0, side=-6, armR=60, outR=60)     # selfie
    # 1104-1212 | "I met a guy at a hundred percent. He goes outside. Nobody trusts him."
    cut(1104, milo, guy, boss, girl)
    X = MEADOW
    place(guy, 1104, X + .72, -2.6, 0, -10, armL=140, armR=140, outL=-44, outR=-44, eyes=.8, brow=.8, mouth=1.2, mouthw=2.0)
    guy.to(1108, 1114, "BACK", armL=160, armR=160, outL=-30, outR=-30)
    guy.to(1124, 1130, armL=10, armR=10, outL=30, outR=30, turn=-24)
    guy.to(1138, 1146, "SINE", z=-.30, legL=70, legR=70, lean=34, nod=-20, armL=50, armR=50, turn=-6, mouth=.6)                  # touching grass
    wave(guy, 1148, 1172, "armL", 34, 60, 4)
    guy.to(1174, 1182, "BACK", z=0, legL=0, legR=0, lean=0, nod=0, armL=150, armR=30, outL=-20, outR=40, turn=0, mouth=1.2)
    place(milo, 1104, X - .98, -3.1, 0, 10, turn=34, eyes=1.5, brow=1.3, mouth=.5, mouthw=1.0)
    milo.to(1150, 1154, eyes=.55, brow=-.3, angry=10, mouth=.2, mouthw=1.5)
    milo.to(1190, 1194, turn=0, eyes=.65, mouth=.15, mouthw=1.8, angry=0)
    for a, dx, k in ((boss, -.30, 0), (girl, 1.72, 5)):
        place(a, 1104, X + dx, .35, -1.4, 0, eyes=.6, brow=-.3, angry=14, mouth=.2, mouthw=1.4)
        a.to(1158 + k, 1166 + k, "BACK", z=.12 if a is boss else .24, turn=20 if a is boss else -20)
    # 1212-1326 | "I looked around. Every phone in town was at a hundred. And everybody else was at two."
    crowd = ((jax, .70, -1.1), (girl, 1.95, -.9), (dave, -.30, -.5))
    cut(1212, milo, *(q[0] for q in crowd))
    X = SQUARE
    place(milo, 1212, X - .78, -3.4, 0, 0, turn=30, eyes=1.6, brow=1.4, mouth=.8)
    milo.to(1234, 1240, turn=-34)
    milo.to(1256, 1262, turn=30, mouth=1.4)
    milo.to(1290, 1294, turn=0, eyes=1.9, brow=1.8, mouth=.3, mouthw=1.8)
    for i, (a, dx, y) in enumerate(crowd):
        place(a, 1212, X + dx, y, 0, 0, nod=24, lean=16, armL=16, armR=16, eyes=.35, brow=-.4, mouth=.2, mouthw=1.4)
        wave(a, 1214 + i, 1322, "side", -5, 5, 12)
    # 1326-1440 | "So I pulled the plug and ran. But it had my location."
    cut(1326, milo)
    X = STREET
    place(milo, 1326, X + .1, -2.7, 0, 52, eyes=1.7, brow=1.6, mouth=1.4, mouthw=1.2, lean=10, armL=40, armR=-40, turn=-30)
    milo.to(1352, 1376, "SINE", x=X - .85)
    for i, f in enumerate(range(1326, 1398, 4)):
        q = 1 if i % 2 else -1
        milo.to(f, f + 4, "SINE", legL=46 * q, legR=-46 * q, armL=-60 * q, armR=60 * q, z=.10 * (i % 2))
    milo.to(1398, 1402, legL=0, legR=0, armL=10, armR=10, z=0, yaw=10, lean=-6, turn=34, eyes=1.9, brow=1.8, mouth=.8, mouthw=.9)
    milo.to(1412, 1416, turn=0, nod=-20)                                                       # there is a pin over my head
    milo.to(1426, 1430, nod=0, eyes=.7, brow=-.2, mouth=.15, mouthw=1.8)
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
FONT = {"0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"), "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"), "4": ("101", "101", "111", "001", "001"),
        "5": ("111", "100", "111", "001", "111"), "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"), "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"), "%": ("101", "001", "010", "100", "101")}


def battery(pct, s=1.0, x=0.0, y=0.0, z=0.0):
    """A battery with pixel digits on it, facing the camera; x, y, z = its middle."""
    c = "screenred" if pct <= 10 else "yellow" if pct <= 50 else "lime"
    w = .92 * max(.05, pct / 100)
    b = [((0, 0, 0), (1.06, .10, .54), "black", .05, None), ((.56, 0, 0), (.10, .10, .24), "black", .02, None), ((0, -.04, 0), (.94, .06, .42), "white", .02, None), ((-.46 + w / 2, -.07, 0), (w, .04, .40), c, .008, None)]
    t = f"{pct}%"
    x0 = -(len(t) * 4 - 1) / 2
    for n, ch in enumerate(t):
        for j, row in enumerate(FONT[ch]):
            b += [(((x0 + n * 4 + i + .5) * .056, -.10, (2 - j) * .056), (.058, .04, .058), "black", .001, None) for i, on in enumerate(row) if on == "1"]
    return [((x + p[0] * s, y + p[1] * s, z + p[2] * s), tuple(q * s for q in d), m, v * s, u) for p, d, m, v, u in b]


def charge(actor, pct, *spans, up=2.32, s=.86, yaw=0):
    """How much is left, floating over somebody's head."""
    b = [((p[0], p[2], -p[1]), (d[0], d[2], d[1]), m, v, u) for p, d, m, v, u in battery(pct, s)]
    return hold(build_boxes("Heart_battery", b), actor, "Root", (0, up, 0), (0, -math.radians(yaw), 0), *spans)


def bend(p0, p1, sag, t):
    return tuple(a + (b - a) * t for a, b in zip(p0[:2], p1[:2])) + (max(.04, p0[2] + (p1[2] - p0[2]) * t - sag * 4 * t * (1 - t)),)


def cable(p0, p1, sag, *spans, mat="black", w=.085):
    n = max(8, round((math.dist(p0, p1) + abs(sag) * 1.5) / .055))
    ob = build_boxes("Cable", [(bend(p0, p1, sag, i / n), (w, w, w), mat, w * .3, None) for i in range(n + 1)] + [(p1, (w * 2.4, w * 2.4, w * 2.0), "white", .02, None)])
    return show(ob, *spans)


def drain(p0, p1, sag, f0, f1, every=4, travel=16):
    """Glowing blocks that run along a cable: this is where the charge goes."""
    for k, f in enumerate(range(f0 - travel, f1, every)):
        ob = build_boxes("Drop_charge", [((0, 0, 0), (.20, .20, .20), "spark", .04, None)])
        keyvec(ob, "location", [(f + round(travel * j / 6), bend(p0, p1, sag, j / 6), "LINEAR") for j in range(7)])
        show(ob, max(f0, f), min(f1, f + travel))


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
    if kind == "hamster":
        b = [((0, 0, .62), (1.05, 1.20, 1.05), "fur", .22, None), ((0, .0, 1.18), (1.12, .95, .85), "fur", .20, None), ((0, -.40, .52), (.74, .50, .74), "wool2", .14, None), ((0, -.44, 1.00), (.70, .16, .34), "wool2", .07, None)] + [((q * .42, .05, 1.68), (.30, .18, .30), "fur", .07, None) for q in (-1, 1)] + [((q * .42, -.05, 1.67), (.17, .06, .17), "pinknose", .03, None) for q in (-1, 1)]
        b += [((q * .26, -.50, 1.26), (.20, .07, .24), "black", .04, None) for q in (-1, 1)] + [((q * .26 - .04, -.55, 1.32), (.07, .04, .08), "white", .01, None) for q in (-1, 1)] + [((0, -.55, 1.10), (.13, .07, .10), "pinknose", .02, None), ((0, -.54, .95), (.15, .05, .15), "white", .01, None), ((0, -.53, 1.03), (.30, .04, .04), "black", .005, None)] + [((q * .42, -.42, 1.04), (.22, .16, .22), "blush", .05, None) for q in (-1, 1)]
        return b, .50, .75
    case = kind.partition(":")[2] or "metalb"
    b = [((0, 0, 1.55), (1.86, .44, 3.10), case, .16, None), ((0, -.20, 1.55), (1.66, .08, 2.88), "screenoff", .06, None), ((0, .24, 2.62), (.60, .10, .60), "black", .08, None)]
    b += [((q * .945, .0, 2.0 + j * .4), (.05, .16, .30), "black", .02, None) for q, j in ((1, 0), (-1, 0), (-1, 1))]
    if mood == "asleep":
        return b + battery(1, 1.05, 0, -.25, 1.7) + [((q * .22, -.26, 1.15), (.26, .04, .06), "white", .01, None) for q in (-1, 1)], .98, 1.35
    b += [((0, -.225, 1.55), (1.60, .06, 2.80), "screenred" if mood == "yuck" else "screen", .04, None), ((0, -.27, 2.84), (.46, .04, .12), "black", .03, None)]
    b += battery({"yuck": 1, "happy": 9}.get(mood, 100), .60, .02, -.27, 2.52)
    b += [((-.54 + k * .36, -.27, .42), (.26, .05, .26), m, .05, None) for k, m in enumerate(("lime", "yellow", "white", "lilac"))] + [((-.54 + k * .36, -.30, .42), (.11, .04, .11), "black", .02, None) for k in range(4)]
    face(b, -.27, 1.62, mood, 1.0, gap=.36, mouth=-.56)
    if mood in ("smug", "happy"):
        b += [((q * .66, -.27, 1.24), (.18, .04, .12), "blush", .02, None) for q in (-1, 1)]
    return b, 1.0, 1.35


def food(kind, f0, f1, path, mood="smug", s=1.0, yaw=0.0, walk=(), arms=((0, 25),), armr=None, nod=(), hold_right=None, legs=True):
    """One big phone (or hamster) for one shot. path = [(frame, (x, y, z), interpolation)], arms / armr = [(frame, degrees up)], nod = [(frame, degrees)]."""
    key = (kind, mood)
    if key not in FOODS:
        b, w, h = food_boxes(kind, mood)
        parts = {"body": b, "leg": [((0, 0, -.24), (.20, .20, .52), "black", .02, None), ((0, -.10, -.50), (.42, .66, .26), "white", .07, None)],
                 "arm": [((0, 0, -.30), (.14, .14, .62), "black", .02, None), ((0, -.02, -.68), (.34, .34, .34), "white", .08, None)]}
        FOODS[key] = [{}, w, h]
        for k, q in parts.items():
            o = build_boxes("Phone_" + k, q)
            show(o, END + 9, END + 10)
            FOODS[key][0][k] = o.data
    m, w, h = FOODS[key]
    root = bpy.data.objects.new("Phone", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    if isinstance(yaw, (int, float)):
        root.rotation_euler = (0, 0, math.radians(yaw))
    else:
        keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in yaw])

    def part(k, parent, loc):
        o = bpy.data.objects.new("Phone_" + k, m[k])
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


def lean(root, pts):
    """Tip a whole phone sideways: (frame, degrees), minus = towards the left."""
    keys(root, "rotation_euler", 1, [(f, math.radians(a), i) for f, a, i in pts])
    return root


def grow(root, pts):
    for a in range(3):
        keys(root, "scale", a, pts)
    return root


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, dave, grandma, girl = (cast[n] for n in ("milo", "jax", "dave", "grandma", "girl"))
    r = random.Random(4)
    X = WASH
    W = X - .92
    P = (X + .98, -1.95, 0)                                  # where my phone stands
    # 1: it faints, on me
    lean(food("phone", 0, 66, [(0, P, C)], mood="yuck", s=.92, arms=((0, 40), (6, 100), (30, 60)), armr=((0, 150), (30, 165)), nod=((0, 0), (8, 8), (40, 2))),
         [(0, -5, "BACK"), (8, -16, "SINE"), (16, -12, "SINE"), (24, -16, "SINE"), (32, -12, "SINE"), (44, -15, "SINE"), (66, -13, C)])
    charge(milo, 1, 0, 66)
    for k in range(10):
        o = build_boxes("Drop", [((0, 0, 0), (.09, .06, .14), "tear", .02, None)])
        f, a = 6 + k * 3, r.uniform(.4, 2.7)
        keyvec(o, "location", [(f, (W, -3.3, 1.8), "QUART"), (f + 7, (W + .7 * math.cos(a), -3.4, 1.8 + .6 * math.sin(a)), "QUAD"), (f + 14, (W + 1.0 * math.cos(a), -3.4, .6), C)])
        show(o, f, f + 14)
    # 2: one percent
    lean(food("phone", 66, 120, [(66, (P[0], -1.5, 0), C)], mood="yuck", s=.92, yaw=-8, arms=((66, 50), (78, 110), (86, 90), (94, 110), (102, 90)), armr=((66, 165),), nod=((66, -6),)), [(66, 6, "SINE"), (84, 12, "SINE"), (102, 7, "SINE"), (120, 12, C)])
    charge(milo, 1, (66, 92), (96, 100), (104, 108), (112, 120), s=1.0)
    # 3: the mannequin
    X = MALL
    charge(dave, 1, 120, 128)
    charge(dave, 0, 128, 146)
    charge(dave, 0, 146, 186, up=2.92)
    hat = [((0, .57, 0), (.78, .05, .78), "black", .02, None), ((0, .74, 0), (.50, .34, .50), "black", .04, None), ((0, .62, 0), (.52, .08, .52), "red", .02, None)]
    hold(build_boxes("Hat", hat), dave, "Head", (0, 0, 0), (0, 0, 0), 146, 186)
    hold(build_boxes("Scarf", [((0, .62, 0), (.56, .16, .40), "red", .05, None), ((.14, .36, .16), (.16, .48, .07), "red", .02, None), ((.14, .15, .165), (.17, .06, .08), "white", .01, None)]), dave, "Torso", (0, 0, 0), (0, 0, 0), 146, 186)
    tag = build_boxes("Tag", [((0, 0, 0), (.40, .56, .04), "white", .03, None), ((0, .20, .02), (.08, .08, .03), "black", .02, None), ((0, -.06, .03), (.24, .05, .02), "red", .005, None), ((0, -.16, .03), (.24, .05, .02), "red", .005, None), ((0, .36, 0), (.02, .24, .02), "black", .002, None)])
    tag.name = "Tag"
    hold(tag, dave, "Arm.R", (0, -1.02, .14), (0, 0, 0), 162, 186)
    dust(145, (X - .3, -3.2, 1.2), 14, 1.6, .20, "wool2")
    # 4: rice
    X = POOL
    x0 = X + .72
    sack = [((x0, -2.55, .62), (1.90, 1.40, 1.24), "wool", .16, None), ((x0, -2.55, 1.20), (2.02, 1.50, .16), "wool", .06, None), ((x0, -3.27, .62), (1.16, .05, .80), "red", .03, None), ((x0, -3.31, .48), (.62, .04, .22), "white", .05, None), ((x0, -3.31, .66), (.50, .04, .18), "wool2", .06, None)] + [((x0 + q * .16, -3.31, .92 + .02 * q), (.05, .03, .18), "white", .01, None) for q in (-1, 0, 1)]
    for _ in range(150):
        x, y = r.uniform(-.88, .88), r.uniform(-.62, .62)
        sack.append(((x0 + x, -2.55 + y, 1.26 + .16 * (1 - x * x) + r.uniform(0, .05)), r.choice(((.22, .10, .10), (.10, .22, .10), (.14, .14, .12))), "wool2", .03, None))
    show(build_boxes("Sack", sack), 186, 252)
    dust(193, (x0, -2.9, 1.4), 22, 1.5, .15, "wool2")
    charge(jax, 3, 186, 252)
    carton = build_boxes("Carton", [((0, 0, 0), (.42, .62, .26), "yellow", .03, None), ((0, 0, .14), (.26, .26, .03), "white", .01, None), ((0, .02, .16), (.14, .10, .03), "red", .01, None)])
    hold(carton, milo, "Arm.L", (0, -.80, .10), (math.radians(-60), 0, 0), 186, 252)
    for k in range(60):
        o = build_boxes("Drop", [((0, 0, 0), (.13, .07, .07), "wool2", .02, None)])
        f, y = 196 + k // 2 + r.randint(0, 2), -2.9 + r.uniform(-.25, .25)
        keyvec(o, "location", [(f, (X - .28, -3.35, 1.85), L), (f + 5, (X + .05, (y - 3.35) / 2, 1.95), "QUAD"), (f + 11, (X + .40 + r.uniform(-.2, .3), y, 1.36), C)])
        show(o, f, f + 13)
    # 5: a hundred percent grandma
    X = SKATE
    board = build_boxes("Board", [((0, -.05, 0), (.36, .05, 1.10), "hoodie", .02, None), ((0, .0, .56), (.36, .05, .18), "hoodie", .02, None), ((0, .0, -.56), (.36, .05, .18), "hoodie", .02, None)] + [((q * .14, -.12, t * .36), (.10, .14, .14), "lime", .03, None) for q in (-1, 1) for t in (-1, 1)])
    hold(board, grandma, "Root", (0, 0, 0), (0, 0, 0), 252, 318)
    flip = build_boxes("Flip_phone", [((0, -.12, 0), (.26, .34, .10), "red", .03, None), ((0, .22, .05), (.26, .34, .07), "red", .03, None), ((0, .23, .09), (.18, .22, .02), "screen", .005, None)] + [((-.07 + i * .07, -.04 - j * .07, .06), (.04, .04, .02), "white", .003, None) for i in range(3) for j in range(3)])
    hold(flip, grandma, "Arm.L", (0, -.92, .10), (0, 0, math.pi), 252, 318)
    charge(grandma, 100, 252, 318, s=1.05)
    dust(288, (X - .3, -2.3, .1), 16, 1.6, .18, "concrete")
    for k in range(26):
        o = build_boxes("Drop", [((0, 0, 0), (.13, .02, .13), r.choice(("yellow", "roof_blue", "lime", "red", "petal")), .005, None)])
        f, x, y = 288 + r.randint(0, 12), X + r.uniform(-1.8, 1.6), r.uniform(-3.2, -.6)
        keyvec(o, "location", [(f, (X - .3, -2.2, 2.2), "QUART"), (f + 9, (x, y, 3.6 + r.uniform(0, .8)), "SINE"), (f + 40, (x, y, .03), C)])
        keys(o, "rotation_euler", 0, [(f, 0, L), (f + 40, 9, C)])
        show(o, f, 318)
    # 6: one outlet
    X = AIRPORT
    Q = (X + .55, -2.12, 3.45)
    for k, p in enumerate(((X + .10, -3.0, 1.9), (X + 1.3, -3.0, 1.9), (X + .75, -2.75, 2.75), (X - .15, -2.4, 2.4), (X + 1.35, -2.55, 2.7), (X + .30, -2.6, 2.9))):
        cable(p, Q, .30 + .08 * k, 318, 384, mat=("white", "black", "red", "roof_blue", "yellow", "lilac")[k], w=.06)
    charge(milo, 1, 318, 384)
    case = build_boxes("Suitcase", [((0, 0, 0), (.62, .34, .80), "yellow", .07, None), ((0, 0, .48), (.3, .06, .2), "metalb", .02, None)])
    keyvec(case, "location", [(340, (X + .7, -2.2, 2.2), "QUART"), (350, (X - .2, -3.3, 4.1), "QUAD"), (362, (X - 2.3, -4.2, .4), C)])
    keys(case, "rotation_euler", 1, [(340, 0, L), (362, -math.pi * 2.0, C)])
    show(case, 340, 384)
    for k in range(5):
        dust(322 + k * 12, (Q[0], -2.9, 3.5), 5, .9, .10, "spark", k)
    # 7: overtaken
    X = CANAL
    charge(cast["gray"], 1, 384, 444, yaw=40)
    b = [((0, 0, .10), (1.10, .34, .20), "snail", .07, None), ((-.10, 0, .52), (.70, .42, .70), "rose", .16, None), ((-.10, 0, .52), (.44, .50, .44), "petal", .10, None), ((-.10, 0, .52), (.20, .56, .20), "rose", .05, None), ((.50, 0, .34), (.28, .30, .44), "snail", .08, None)] + [((.56, q * .10, .72), (.05, .05, .36), "snail", .01, None) for q in (-1, 1)] + [((.58, q * .10, .92), (.14, .13, .14), "white", .03, None) for q in (-1, 1)] + [((.63, q * .10 - .02, .92), (.06, .09, .08), "black", .01, None) for q in (-1, 1)]
    b += [((.52, 0, .58), (.34, .36, .08), "red", .02, None), ((.60, -.155, .28), (.14, .03, .04), "black", .005, None)]
    snail = build_boxes("Snail", b)
    path = [(384, X - 3.6), (394, X - 2.4), (412, X + .52), (424, X + .86), (438, X + 3.4)]
    keyvec(snail, "location", [(f, (x, -3.35, 0), "SINE" if i < 4 else C) for i, (f, x) in enumerate(path)])
    keys(snail, "rotation_euler", 2, [(384, 0, C), (410, 0, "BACK"), (415, math.radians(-62), C), (424, math.radians(-62), "SINE"), (428, 0, C)])
    for q in range(3):
        keys(snail, "scale", q, [(384 + j * 4, (1.12, .92)[j % 2] if q == 0 else (1.05, 1.18)[j % 2], "SINE") for j in range(16)])
    show(snail, 384, 444)
    for f in (400, 405, 430):
        dust(f, (X - .9 if f < 420 else X + 1.0, -3.4, .1), 5, .8, .14, "wool2")
    # 8: the free outlet
    X = WASH
    O = (X + .40, -.12, 1.35)
    for f0, f1 in ((444, 504),):
        rays = build_boxes("Halo_rays", [((math.cos(a) * d, 0, math.sin(a) * d), (.10, .03, .10), "halo", .01, None) for a in (math.pi * k / 4 for k in range(8)) for d in (.56, .66, .76, .92, 1.02)])
        rays.location = O
        keys(rays, "rotation_euler", 1, [(f0, 0, L), (f1, 2.2, C)])
        show(rays, f0, f1)
        cable((X + 1.05, -1.6, .10), O, .55, f0, f1, mat="gold", w=.10)
        plug = build_boxes("Plug", [((0, 0, 0), (.34, .30, .34), "gold", .06, None), ((0, -.18, 0), (.18, .14, .18), "gold", .04, None)])
        at(plug, O[0], O[1] - .16, O[2], 0, (f0, f1), (504, 744))
    charge(milo, 1, 444, 504)
    for k in range(5):
        dust(462 + k * 8, (O[0], -.5, 1.5), 5, 1.1, .10, "spark", k)
    # 9: it wakes up
    cable((P[0] + .2, -1.75, .5), O, .5, 504, 744, mat="gold", w=.09)
    A, B = (W + .20, -2.75, 1.10), (P[0] - .70, -2.25, 1.30)
    food("phone", 504, 525, [(504, P, C)], mood="asleep", s=.52, yaw=-8, arms=((504, 8),), legs=False)
    root = food("phone", 525, 552, [(525, P, "BACK"), (531, P, C)], mood="happy", s=.92, yaw=-14, arms=((525, 20), (533, 150), (544, 120)), armr=((525, 20), (533, 150), (544, 130)), nod=((525, -10), (532, 8), (540, 0)))
    grow(root, [(525, .50, "BACK"), (533, .92, C)])
    dust(526, (P[0], -2.4, .3), 14, 1.5, .16, "spark")
    cable(A, (P[0] - .30, -2.25, .75), .55, 504, 528, mat="white")
    cable(A, B, .45, 528, 600, mat="white")
    for pct, a, b2 in ((5, 504, 510), (22, 510, 516), (41, 516, 522), (60, 522, 600)):
        charge(milo, pct, a, b2)
    # 10: thanks
    food("phone", 552, 600, [(552, P, C)], mood="smug", s=.92, yaw=-20, arms=[(552 + j * 5, (70, 95)[j % 2]) for j in range(7)] + [(590, 30)], armr=((552, 30), (560, 120), (572, 60)), nod=[(552 + j * 4, (0, 7)[j % 2]) for j in range(9)])
    # 11: the other way round
    root = food("phone", 600, 666, [(600, P, C)], mood="smug", s=.92, yaw=-12, arms=((600, 78),), armr=((600, 40), (640, 150)), nod=[(600 + j * 6, (0, -6)[j % 2]) for j in range(11)])
    grow(root, [(600 + j * 6, .92 + .010 * j + .03 * (j % 2), "SINE") for j in range(12)])
    cable(A, B, .45, 600, 698, mat="white")
    drain(A, B, .45, 600, 664)
    for i, (pct, a, b2) in enumerate(((60, 600, 608), (47, 608, 616), (33, 616, 624), (21, 624, 632), (12, 632, 640), (6, 640, 648), (3, 648, 656), (1, 656, 744))):
        charge(milo, pct, a, b2, s=1.0)
    # 12: and it plays dead
    food("phone", 666, 706, [(666, P, C)], mood="smug", s=.96, yaw=-10, arms=((666, 30), (672, 60), (680, 45), (688, 60)), armr=((666, 150), (690, 150), (698, 40)), nod=((666, -4), (694, 0), (700, 8)))
    lean(food("phone", 706, SHORT, [(706, P, C)], mood="yuck", s=.92, arms=((706, 60), (712, 120), (722, 70), (736, 40)), armr=((706, 40), (713, 165), (736, 150)), nod=((706, -10), (716, 0))),
         [(706, 0, "BACK"), (714, 13, "SINE"), (722, 9, "SINE"), (730, 12, "QUAD"), (743, -5, C)])
    dust(706, (P[0], -2.5, 2.2), 8, 1.0, .12, "screenred")


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, dave, boss = cast["milo"], cast["dave"], cast["boss"]
    r = random.Random(12)
    # --- the hamster
    X = COURT
    wx, wy, wz = X + .82, -2.0, 1.42
    ring = [((1.22 * math.cos(a), y, 1.22 * math.sin(a)), (.20, .10, .20), "kidtop", .04, None) for a in (math.pi * k / 18 for k in range(36)) for y in (-.55, .55)] + [((1.18 * math.cos(a), 0, 1.18 * math.sin(a)), (.12, 1.1, .12), "white", .03, None) for a in (math.pi * k / 9 for k in range(18))]
    ring += [((d * math.cos(a), .55, d * math.sin(a)), (.12, .06, .12), "yellow", .02, None) for a in (0, math.pi / 2, math.pi, -math.pi / 2) for d in (.1, .25, .4, .55, .7, .85, 1.0, 1.12)]
    wheel = build_boxes("Wheel", ring)
    wheel.location = (wx, wy, wz)
    keys(wheel, "rotation_euler", 1, [(744, 0, L), (788, 13.0, "QUART"), (806, 15.0, C)])
    show(wheel, 744, 828)
    show(build_boxes("Wheel_stand", [((wx + s * .8, wy + .75, .7), (.16, .16, 1.4), "red", .03, None) for s in (-1, 1)] + [((wx, wy + .75, 1.42), (1.8, .16, .16), "red", .03, None), ((wx, wy, .05), (2.2, 1.7, .10), "red", .03, None)]), 744, 828)
    food("hamster", 744, 828, [(744, (wx, wy, .30), C)], s=.98, yaw=((744, -50), (788, -50), (796, -8)), walk=((744, 788),), legs=False, arms=[(744 + j * 3, (20, 80)[j % 2]) for j in range(15)] + [(796, 15)], armr=[(744 + j * 3, (80, 20)[j % 2]) for j in range(15)] + [(796, 15), (806, 130), (814, 110)], nod=((744, 6), (788, 6), (796, 16), (804, 0)))
    cable((X - .78, -2.7, 1.05), (wx - .95, wy - .6, .18), .30, 744, 828, mat="white")
    drain((wx - .95, wy - .6, .18), (X - .78, -2.7, 1.05), .30, 744, 790, every=6)
    for pct, a, b in ((3, 744, 756), (4, 756, 768), (5, 768, 806), (1, 806, 828)):
        charge(milo, pct, a, b)
    # --- the meeting
    X = OFFICE
    charge(dave, 88, 828, 874)
    charge(dave, 0, 874, 924)
    charge(milo, 9, 828, 924)
    cable((X + .34, -1.50, 1.25), (X + 1.02, -2.0, 1.45), .10, 828, 873, mat="lime", w=.10)
    cable((X + .34, -1.50, 1.15), (X + .62, -3.25, .95), .0, 873, 924, mat="lime", w=.10)
    for k in range(3):
        dust(872 + k * 3, (X + .75, -2.3, 1.6), 7, 1.1, .12, "spark", k)
    show(build_boxes("Chart", [((X - 2.3, -.5, 2.2), (1.3, .08, 1.5), "white", .02, None)] + [((X - 2.7 + k * .26, -.56, 1.75 + k * .10), (.18, .04, .3 + k * .2), ("red", "yellow", "lime", "kidtop")[k], .01, None) for k in range(4)]), 828, 924)
    # --- the update
    X = PLAZA
    mx, my = X - .55, -2.9
    spin = build_boxes("Heart_loading", [((.40 * math.cos(a), 0, .40 * math.sin(a)), (.08 + .016 * k,) * 3, "white" if k > 2 else "stone", .03, None) for k, a in enumerate(-math.pi * q / 4 for q in range(8))])
    spin.location = (mx, my, 3.02)
    keys(spin, "rotation_euler", 1, [(1016 + j * 3, j * math.pi / 4, C) for j in range(30)])
    show(spin, 1016, 1104)
    for f, x, z, yaw in ((1034, 0, 1.93, 20), (1042, .37, 1.40, -30), (1050, -.37, 1.40, 40)):
        body, _ = pigeon(f, 1104, mx + x, my + .02, z, yaw, .85, seed=f)
        keys(body, "location", 2, [(f, z + 2.2, "QUAD"), (f + 6, z, C)])
        dust(f + 6, (mx + x, my, z), 4, .6, .08, "white", f)
    for k, (x, y) in enumerate(((-1.5, -3.6), (-1.7, -2.4), (.4, -4.0), (1.5, -2.2))):
        pigeon(1020 + k * 6, 1104, X + x, y, 0, 40 * (k - 1), .9, seed=k)
    phone = [((0, 0, 0), (.24, .42, .05), "metalb", .02, None), ((0, 0, .03), (.20, .36, .02), "screen", .005, None)]
    hold(build_boxes("Selfie_phone", phone), cast["jax"], "Arm.L", (0, -.86, -.06), (0, math.pi, 0), 1046, 1104)
    sun = bpy.data.objects["Sunlight"]                                                        # four hours go by
    a = sun.rotation_euler[2]
    keys(sun, "rotation_euler", 2, [(0, a, C), (1020, a, "SINE"), (1062, a + math.radians(80), C), (1104, a, C)])
    # --- the outside guy
    X = MEADOW
    charge(cast["guy"], 100, 1104, 1212, s=.95)
    charge(milo, 1, 1104, 1212)
    for k in range(7):
        o = build_boxes("Drop_butterfly", [((q * .07, 0, 0), (.12, .03, .14), ("lilac", "yellow", "hoodie")[k % 3], .02, None) for q in (-1, 1)])
        a, b = r.uniform(0, 6), r.uniform(.7, 1.2)
        keyvec(o, "location", [(f, (X + .72 + b * math.cos(a + f * .05), -2.7 + .4 * math.sin(a + f * .05), 2.0 + .5 * math.sin(f * .11 + k)), L) for f in range(1104, 1213, 6)])
        keys(o, "rotation_euler", 2, [(f, (-.9, .9)[(f // 3) % 2], L) for f in range(1104, 1213, 3)])
        show(o, 1104, 1212)
    # --- every phone in town
    X = SQUARE
    for i, (who, dx, y, m, px, py) in enumerate((("jax", .70, -1.1, "red", .62, .4), ("girl", 1.95, -.9, "yellow", 2.75, 1.3), ("dave", -.30, -.5, "lilac", -1.65, 1.2))):
        f = 1212 + i * 3
        food("phone:" + m, 1212, 1326, [(f + j * 8, (X + px, py, .10 * (j % 2)), "SINE") for j in range(-2, 15)], s=1.32, arms=[(1212 + j * 8, (60, 90)[j % 2]) for j in range(14)], armr=((1212, 30),), nod=((1212, 0), (1240 + i * 6, 0), (1250 + i * 6, 8)))
        charge(cast[who], 2, 1212, 1326)
        p, q = (X + dx + .10, y + .2, 1.1), (X + px + (.5 if i == 2 else 0), py - .35, 1.6)
        cable(p, q, .3, 1212, 1326, mat="white")
        drain(p, q, .3, 1212, 1326, every=8, travel=14)
    charge(milo, 1, 1212, 1326)
    # --- it had my location
    X = STREET
    keyvec(bpy.data.objects["Street_shops"], "location", [(1326, (X + 12, 0, 0), L), (1392, (X - 6, 0, 0), "QUART"), (1400, (X - 7, 0, 0), C)])
    charge(milo, 1, 1326, 1376, yaw=52)
    pin = disc(0, 0, .98, .92, .26, "red", .06) + [((0, 0, .50 - k * .13), (.56 - k * .14, .24 - k * .04, .15), "red", .03, None) for k in range(4)] + disc(0, -.13, .98, .42, .06, "white", .02)
    pin = build_boxes("Heart_pin", pin)
    keyvec(pin, "location", [(1376, (X - .85, -2.7, 5.4), "BOUNCE"), (1386, (X - .85, -2.7, 2.12), C)] + [(1392 + j * 6, (X - .85, -2.7, 2.12 + .16 * (j % 2)), "SINE") for j in range(9)])
    show(pin, 1376, 1440)
    food("phone", 1392, 1440, [(1392, (X + .86, -2.1, 7.0), "QUAD"), (1399, (X + .86, -2.1, 0), C)], mood="smug", s=.92, yaw=-18, arms=((1392, 150), (1400, 60), (1410, 90), (1424, 50)), armr=((1392, 150), (1402, 30), (1412, 150), (1418, 120), (1424, 150), (1430, 120)), nod=((1392, 0), (1400, 14), (1406, 0)))
    dust(1399, (X + .86, -2.3, .1), 18, 2.0, .22, "concrete")


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (WASH, MALL, OFFICE, CLASS, POOL, SKATE, AIRPORT, CANAL, COURT, PLAZA, SQUARE, MEADOW, STREET)]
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
    S(0, WASH, -8.4, 2.0, .3, -2.4, 1.95, fs=10, shake=((0, 14, .14),)),
    S(66, WASH, -8.2, 2.0, .6, -2.4, 1.95, fs=10),
    S(120, MALL, -7.8, 2.0, .4, -2.4, 1.85, fs=10, focus="dave", who=("dave",)),
    S(186, POOL, -8.4, 2.0, .4, -2.4, 1.85, fs=10, focus="jax", who=("jax", "milo")),
    S(252, SKATE, -8.4, 1.8, .4, -2.4, 1.95, fs=10, focus="grandma", who=("grandma@262-318",)),
    S(318, AIRPORT, -8.4, 2.0, .4, -2.4, 1.95, fs=10),
    S(384, CANAL, -8.2, 1.8, .4, -2.4, 1.65, fs=10, focus="gray", who=("gray",)),
    S(444, WASH, -8.0, 1.9, .8, -2.2, 1.80, fs=10, who=("milo@460-504",)),
    S(504, WASH, -8.2, 2.0, .3, -2.4, 1.90, fs=10, shake=((525, 536, .10),)),
    S(552, WASH, -7.7, 2.0, .3, -2.4, 1.95, fs=10),
    S(600, WASH, -8.2, 2.0, .6, -2.4, 1.95, fs=10, shake=((600, 650, .05),)),
    S(666, WASH, -8.4, 2.0, .0, -2.4, 1.95, fs=10),
    # the extra scenes of the TikTok version
    S(744, COURT, -8.2, 1.9, .4, -2.4, 1.80, fs=10),
    S(828, OFFICE, -8.0, 2.1, .4, -2.2, 1.85, fs=10, focus="dave", who=("milo",), dx=.1),
    S(924, CLASS, -8.2, 2.1, .4, -2.2, 1.75, fs=10, focus="girl", who=("girl",), dx=.15),
    S(1008, PLAZA, -8.0, 1.8, .6, -2.4, 1.85, fs=10),
    S(1104, MEADOW, -8.4, 1.9, .4, -2.4, 1.90, fs=10, who=("milo", "guy")),
    S(1212, SQUARE, -8.0, 2.2, -1.0, -2.0, 2.45, fs=14),
    S(1326, STREET, -8.4, 1.8, .4, -2.4, 1.95, fs=10, shake=((1399, 1412, .16),)),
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
    mp4_settings(sc, out / "in_this_town_phone_dies.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_phone_dies_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_phone_dies.blend"))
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
