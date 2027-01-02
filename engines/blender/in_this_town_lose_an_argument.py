"""In This Town: "If you lose an argument, you shrink" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, 14 places in one city).

One script, two videos: 35 s for YouTube Shorts and 62 s for TikTok (the same story with more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_lose_an_argument.py -- --version tiktok --out renders
    blender -b -P in_this_town_lose_an_argument.py -- --version shorts --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again. Both versions share the frames: the second one is almost free.
OTHER USES
    ... -- --preview 40 500              still frames only (numbers of the timeline in Blender, see TIKTOK below)
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation (scenes in timeline
  order: the Shorts version first, then the extra TikTok scenes).

VOICEOVER, TIKTOK (lines with * are only in this version, CAPITALS = screaming; no music, no captions)
    00.00-02.55  In this town, if you lose an argument, you shrink.
    02.80-05.55  I told my girlfriend to calm down. WHY WOULD I SAY THAT?
    05.80-08.55  Then I argued with a six year old. He said, no, you.
    08.80-12.55  * The self checkout said, unexpected item in the bagging area. THAT'S ME!
    12.80-16.55  * I even lost to my dog, and he didn't say a word. He just looked at me.
    16.80-20.80  * I fought a pigeon for one french fry. LET GO! The pigeon made some good points.
    21.05-25.05  Now I live in a matchbox, and my roommate is an ant. WASH YOUR DISHES, KEVIN!
    25.30-28.80  * So I got a lawyer. He's smaller than me. That's a bad sign.
    29.05-33.05  * The couple next door argues every day. Nobody can find them anymore.
    33.30-36.30  Then somebody asked the whole town, is a hot dog a sandwich?
    36.55-39.55  YES IT IS! NO IT'S NOT! And there went the town.
    39.80-41.80  * By noon, the mayor was swimming in my coffee.
    42.05-45.55  * Rush hour fits on one pizza now. BEEP! BEEP! MOVE!
    45.80-49.30  Only Grandma never argues, so now she's in charge of everybody.
    49.55-52.05  So I argued with myself, and I WON! I'M HUGE!
    52.30-54.30  Then I remembered who I was arguing with.
    54.55-57.05  Make sure to follow to stay up to date.
    57.30-61.30  I said sorry, and I was big again. Then I said, see? I was right.

VOICEOVER, SHORTS
    00.00-02.55  In this town, if you lose an argument, you shrink.
    02.80-05.55  I told my girlfriend to calm down. WHY WOULD I SAY THAT?
    05.80-08.55  Then I argued with a six year old. He said, no, you.
    08.80-12.80  Now I live in a matchbox, and my roommate is an ant. WASH YOUR DISHES, KEVIN!
    13.05-16.05  Then somebody asked the whole town, is a hot dog a sandwich?
    16.30-19.30  YES IT IS! NO IT'S NOT! And there went the town.
    19.55-23.05  Only Grandma never argues, so now she's in charge of everybody.
    23.30-25.80  So I argued with myself, and I WON! I'M HUGE!
    26.05-28.05  Then I remembered who I was arguing with.
    28.30-30.80  Make sure to follow to stay up to date.
    31.05-35.05  I said sorry, and I was big again. Then I said, see? I was right.
  The last shot ends the way the first one starts: he is right, and that is the problem.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 780, 1476         # 0..779 and 1410..1475 (the follow sign) are the Shorts version, the rest are the extra TikTok scenes
TIKTOK = ((0, 210), (780, 1074), (210, 312), (1074, 1266), (312, 468), (1266, 1410), (468, 678), (1410, 1476), (678, 780))     # 62 s
SHORTS = ((0, 678), (1410, 1476), (678, 780))    # 35 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_lose_an_argument.py", description="Build and render the short.")
    p.add_argument("--out", default="renders", help="output folder (default: ./renders)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples per pixel (default 96)")
    p.add_argument("--scale", type=int, default=100, help="resolution in percent of 1080x1920 (default 100)")
    p.add_argument("--preview", type=int, nargs="+", metavar="FRAME", help="render only these stills")
    p.add_argument("--version", choices=("tiktok", "shorts"), default="tiktok", help="62 s for TikTok or 35 s for YouTube Shorts (default tiktok)")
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
    args.end = END - 1 if args.end is None else args.end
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
    for name, c in (("petalr", "ee6f86"), ("ant", "4a2f2a"), ("sausage", "c2462f"), ("rose", "d98a94"), ("wallp", "f3e3cf"), ("horse", "a5652f"), ("horsed", "6f401e"), ("mane", "2e1a12"), ("muzzle", "d8ad84"), ("eleph", "99a2b4"), ("elephd", "7a8398"), ("noodle", "f0d58a"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
PROMENADE, TRUCK, MATCHBOX, FORUM, DOLLS, MIRROR, CITY, SHOP, LOUNGE, BENCH, LAWDESK, HALLWAY, MUG, PIZZA = -840, -720, -600, -480, -360, -240, -120, 0, 120, 240, 360, 480, 600, 720


def disc(x, y, z, w, d, mat, bev=.02):
    """A round plate that faces the camera."""
    return [((x, y, z), (w, d, w * .56), mat, bev, None), ((x, y, z), (w * .80, d * .995, w * .82), mat, bev, None), ((x, y, z), (w * .54, d * .99, w), mat, bev, None)]


def sign(text, x, y, z, px=.1, mat="white"):
    """Pixel letters that face the camera; x, y, z = their middle."""
    w = [len(FONT[ch][0]) + 1 for ch in text]                                                # W is wider than I
    x0, o = -(sum(w) - 1) / 2, []
    for n, ch in enumerate(text):
        o += [((x + (x0 + sum(w[:n]) + i + .5) * px, y, z + (2 - j) * px), (px * 1.02, .05, px * 1.02), mat, .002, None) for j, row in enumerate(FONT[ch]) for i, on in enumerate(row) if on == "1"]
    return o


def tree(p, x, y, r, leaf="leaves", s=1.0):
    p += [((x, y, 1.2 * s), (.5 * s, .5 * s, 2.4 * s), "log", .02, None)] + [((x + i * .9 * s, y + j * .9 * s, (2.9 + k * .9) * s), (.92 * s, .92 * s, .92 * s), leaf, .05, None) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1, 2) if r.random() < (.95, .95, .45)[k]]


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


def build_skyline(places):
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 19, "stone"), (-18, 4, 9, 7, 25, "brickred"), (-8, 0, 8, 7, 21, "creamstone"), (1, 4, 9, 7, 28, "bluestone"),
                                            (11, 0, 9, 7, 18, "brickred"), (21, 4, 9, 7, 24, "stone"), (31, 0, 10, 7, 20, "creamstone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 120)
    ob = build_boxes("Skyline", b, jitter=.07)
    for k, at in enumerate(places):
        o = ob if k == 0 else bpy.data.objects.new("Skyline2", ob.data)
        if k:
            bpy.context.scene.collection.objects.link(o)
        o.location = at


def lamp(x, y):
    return [((x, y, 1.7), (.14, .14, 3.4), "metalb", .03, None), ((x, y, .15), (.40, .40, .3), "metalb", .05, None), ((x, y, 3.55), (.46, .46, .50), "lantern", .06, None), ((x, y, 3.88), (.60, .60, .14), "metalb", .04, None)]


def room(X, wall, floor, y=.6):
    """Two walls' worth of indoors: a floor, a back wall and a white skirting board."""
    return [((X, -5, -.1), (14, 11, .2), floor, .01, None), ((X, y, 6), (14, .4, 12), wall, .01, None), ((X, y - .24, .14), (14, .08, .28), "white", .02, None)]


def window(X, y, z, w=1.7, h=1.9):
    return [((X, y, z), (w, .10, h), "white", .03, None), ((X, y - .04, z), (w - .2, .08, h - .2), "glass", .02, "fit")]


def house(X, y, wall, roof, w=8.0, h=4.6):
    b = [((X, y, h / 2), (w, 4, h), wall, .04, None)] + [((X, y, h + .25 + k * .5), (w + .9 - k * 1.6, 4.6 - k * .3, .52), roof, .05, None) for k in range(4)]
    return b + [((X + .2, y - 2.05, 1.25), (1.3, .12, 2.5), "oak", .03, None)] + window(X - 2.3, y - 2.02, 2.3, 1.6, 1.6) + window(X + 2.6, y - 2.02, 2.3, 1.6, 1.6)


def build_sets():
    r = random.Random(47)
    p = []
    # --- the promenade with the big wheel
    X = PROMENADE
    p += [((X, 3.6 - k * .7, -.06), (60, .66, .14), "oak", .02, None) for k in range(20)] + [((X, 40, -1.2), (260, 70, .2), "water", .01, None), ((X, 4.2, .9), (60, .12, .12), "white", .03, None), ((X, 4.2, .5), (60, .06, .08), "white", .02, None)] + [((X - 20 + k * 2, 4.2, .45), (.14, .14, 1.0), "white", .02, None) for k in range(21)]
    p += [((X + 7, 17, -.4), (18, 9, 1.4), "sand", .1, None)] + [((X + 7 + s * 1.9 * (1 - k / 9), 15 + t * 1.2, .3 + k * .72), (.34, .34, .8), "red", .03, None) for s in (-1, 1) for t in (-1, 1) for k in range(9)]
    p += lamp(X - 3.2, 3.5) + lamp(X + 5.6, 3.5) + [((X - 5.6, 2.2, .5), (2.4, .7, .14), "roof_blue", .03, None), ((X - 5.6, 2.55, .95), (2.4, .12, .6), "roof_blue", .03, None)]
    # --- the ice cream truck
    X = TRUCK
    p += [((X, -4.6, -.1), (90, 12, .2), "asphalt", .01, None), ((X, 5.6, .02), (90, 8.6, .24), "concrete", .02, None)] + shops(X, 11, 4, 1) + [((X - 20 + k * 2.6, -4.2, .01), (1.3, .18, .02), "white", .003, None) for k in range(17)]
    p += [((X + .9, 1.3, 1.5), (5.0, 2.1, 2.3), "petalr", .10, None), ((X - 2.1, 1.3, 1.1), (1.3, 2.0, 1.5), "white", .10, None), ((X - 2.15, .27, 1.4), (.9, .05, .7), "glassd", .03, None), ((X + 1.2, .22, 1.95), (2.5, .10, 1.0), "white", .03, None), ((X + 1.2, .18, 1.95), (2.3, .06, .84), "glassd", .02, None), ((X + 1.2, -.05, 1.38), (2.7, .5, .10), "white", .03, None)] + awning(X + 1.2, .0, 2.72, 2.9, "kidtop", "white", 8, .8)
    p += [((X + .9, .24, .55), (5.02, .05, .26), "white", .02, None)] + [((X + q, .42, .42), (.84, .5, .84), "black", .16, None) for q in (-1.6, 2.4)] + [((X - .6, 1.0, 3.0), (.6, .6, .7), "bread", .10, None), ((X - .6, 1.0, 3.5), (.9, .9, .6), "petal", .16, None), ((X - .6, 1.0, 3.95), (.7, .7, .5), "white", .16, None), ((X - .6, 1.0, 4.3), (.3, .3, .3), "red", .10, None)]
    tree(p, X - 7.4, 4.4, r, "leaves_pink", 1.4)
    # --- a matchbox with a view of the skirting board
    X = MATCHBOX
    p += [((X, -4, -.1), (22, 16, .2), "oak", .01, None), ((X, 2.4, 3.4), (22, .5, 6.8), "white", .08, None), ((X, 2.3, 10), (22, .4, 8), "mint", .01, None), ((X + 3.9, 2.1, 1.3), (1.9, .12, 2.6), "shadow", .3, None)]
    p += [((X - .9, .7, .36), (4.0, 2.0, .10), "cardboard", .02, None), ((X - .9, -.28, .55), (4.0, .08, .9), "roof_blue", .02, None), ((X - .9, 1.7, .55), (4.0, .08, .9), "roof_blue", .02, None), ((X - 2.9, .7, .55), (.08, 2.0, .9), "roof_blue", .02, None), ((X + 1.1, .7, .55), (.08, 2.0, .9), "roof_blue", .02, None)]
    p += [((X - .9, .7, .62), (3.7, 1.7, .36), "white", .10, None), ((X - 2.2, .7, .92), (.9, 1.3, .30), "kidtop", .10, None), ((X - .2, .6, .86), (2.2, 1.75, .14), "red", .05, None)] + [((X - .9, -.33, .55), (1.5, .03, .5), "petal", .01, None)] + sign("MATCH", X - .9, -.36, .55, .060, "red")
    p += [((X + .9, 2.12, 3.4), (1.5, .05, 1.8), "white", .02, None), ((X + .9, 2.08, 3.4), (1.3, .04, 1.6), "kidtop", .01, None)] + bowlish(X + .9, 2.03, 3.3)
    # --- the forum: one question
    X = FORUM
    p += [((X, 5, -.1), (120, 60, .2), "creamstone", .01, None), ((X + .3, -1.6, -.02), (11, 8, .08), "concrete", .02, None)] + shops(X, 15, 3, 3) + lamp(X - 6.0, 4.0) + lamp(X + 6.8, 4.0)
    p += [((X + .3, 4.2, .7), (5.0, 2.6, 1.4), "stone", .05, None), ((X + .3, 4.2, 1.5), (5.4, 3.0, .22), "white", .04, None), ((X + .3, 4.5, 2.35), (4.6, 1.0, .9), "bread", .30, None), ((X + .3, 3.7, 2.15), (4.6, .8, .6), "bread", .26, None), ((X + .3, 4.1, 2.75), (5.3, .72, .72), "sausage", .30, None)] + [((X - 1.8 + k * .42, 3.85 + (.12 if k % 2 else -.12), 3.14), (.36, .30, .14), "petal", .05, None) for k in range(11)]
    tree(p, X - 9.0, 5.6, r, "leaves", 1.5)
    tree(p, X + 9.6, 5.6, r, "leaves_pink", 1.5)
    # --- grandma's dollhouse
    X = DOLLS
    p += [((X, 2, -.1), (40, 26, .2), "rose", .01, None), ((X, 15, 8), (44, .4, 20), "wallp", .01, None), ((X - 9, 14.6, 9), (6, .2, 7), "white", .05, None), ((X - 9, 14.45, 9), (5.4, .2, 6.4), "glass", .03, "fit")]
    H = X + .3
    p += [((H, .1, .12), (6.4, 2.6, .24), "white", .04, None), ((H, .1, 2.42), (6.2, 2.4, .16), "white", .03, None), ((H, 1.25, 2.4), (6.2, .14, 4.6), "petal", .02, None), ((H, .1, 2.4), (.14, 2.4, 4.5), "white", .03, None)] + [((H + s * 3.1, .1, 2.4), (.16, 2.5, 4.6), "roof_blue", .03, None) for s in (-1, 1)]
    p += [((H - 1.55, 1.16, 1.3), (2.9, .05, 2.1), "kidtop", .01, None), ((H + 1.55, 1.16, 1.3), (2.9, .05, 2.1), "lime", .01, None), ((H - 1.55, 1.16, 3.6), (2.9, .05, 2.1), "lilac", .01, None), ((H + 1.55, 1.16, 3.6), (2.9, .05, 2.1), "petalr", .01, None)] + [((H, .1, 4.85 + k * .26), (6.8 - k * .9, 2.8 - k * .5, .28), "roof_red", .04, None) for k in range(3)]
    # --- the mirror
    X = MIRROR
    p += room(X, "roof_blue", "tile", 2.4) + [((X + 1.15, .55, 1.72), (2.5, .16, 3.5), "gold", .06, None), ((X + 1.15, .46, 1.72), (2.16, .05, 3.16), "tear", .02, None), ((X - 2.9, 1.9, 1.0), (1.6, .9, 2.0), "white", .06, None), ((X - 2.9, 1.5, 2.12), (1.7, 1.1, .16), "gold", .04, None), ((X - 2.9, 1.5, 2.3), (.5, .5, .2), "white", .05, None), ((X + 3.4, 1.9, 2.2), (.8, .4, 1.4), "red", .08, None)]
    # --- the city, seen by somebody who is right
    X = CITY
    p += [((X, 30, -.1), (160, 120, .2), "meadow", .01, None), ((X, 0, -.02), (40, 1.3, .06), "asphalt", .01, None), ((X - .9, 0, -.015), (1.3, 40, .06), "asphalt", .01, None)] + [((X + r.uniform(-9, 9), r.choice((-1.2, 1.1, 3.4)) + r.uniform(-.2, .2), .12), (.16, .16, .24), r.choice(("leaves", "leaves_pink")), .03, None) for _ in range(90)]
    # --- the bagging area
    X = SHOP
    p += [((X, -1.5, -.15), (13, 9, .3), "metal", .05, None), ((X, 9, -3), (60, 12, .2), "tile", .01, None)]
    for k in range(7):
        x = X - 15 + k * 5
        p += [((x, 13, 2), (4.6, 1.4, 10), "white", .05, None)] + [((x - 1.8 + i * .6, 12.2, -2 + j * 1.7), (.5, .5, 1.2), r.choice(("red", "petal", "kidtop", "lime", "lilac", "carrot")), .04, None) for i in range(7) for j in range(6)]
    p += [((X + 2.6, 1.2, 1.9), (1.7, 1.5, 3.8), "white", .05, None), ((X + 2.6, 1.0, 4.1), (1.2, 1.1, .7), "white", .10, None), ((X + 2.6, 1.0, 4.6), (.6, .6, .4), "red", .05, None), ((X + 2.6, .43, 2.0), (1.4, .05, 1.7), "kidtop", .02, None), ((X - 2.8, .9, 1.0), (1.9, 1.8, 2.0), "red", .5, None), ((X - 2.8, .9, 2.1), (.3, .3, .5), "green", .05, None)]
    # --- the lounge, from below
    X = LOUNGE
    p += [((X, 0, -.1), (60, 50, .2), "spruce", .01, None), ((X, 0, .02), (20, 16, .16), "kidtop", .05, None), ((X, 16, 12), (60, .6, 30), "creamstone", .01, None), ((X - 8, 11, 3.4), (17, 5, 4.0), "roof_green", .4, None), ((X - 8, 13, 7), (17, 2.4, 7), "roof_green", .5, None), ((X + 15, 11, 7), (1.0, 1.0, 14), "metalb", .1, None)]
    p += [((X - 2.4, 1.2, .55), (.9, .9, .9), "red", .40, None), ((X - 3.2, 3.2, .4), (2.4, .5, .5), "white", .15, None)] + [((X - 3.2 + s * 1.2, 3.2 + t * .25, .5), (.6, .5, .6), "white", .18, None) for s in (-1, 1) for t in (-1, 1)]
    # --- a bench, if you are small enough
    X = BENCH
    p += [((X, -2.6 + k * 1.9, -.25), (40, 1.75, .5), "oak", .06, None) for k in range(4)] + [((X, 60, -14), (300, 120, .2), "meadow", .01, None)]
    for q, y, s_ in ((-16, 34, 4), (12, 40, 4.4), (26, 32, 4)):
        t = []
        tree(t, 0, 0, r, "leaves_pink" if q == 12 else "leaves", s_)
        p += [((X + q + a[0], y + a[1], a[2] - 14), b_, m, bv, uv) for a, b_, m, bv, uv in t]
    # --- the desk of a lawyer
    X = LAWDESK
    p += [((X, 2, -.15), (30, 18, .3), "spruce", .04, None), ((X, 16, 6), (60, .4, 40), "teal", .01, None)] + [((X + 3.0, 2.0, .35 + k * .7), (4.0 - .3 * (k % 2), 2.8, .62), ("red", "roof_blue", "green", "petal")[k], .05, None) for k in range(4)] + [((X + 3.0, .58, .35 + k * .7), (3.5 - .3 * (k % 2), .05, .40), "white", .01, None) for k in range(4)]
    p += [((X - 2.4, 1.6, .26), (5.2, .42, .42), "petal", .05, None), ((X + .35, 1.6, .26), (.4, .44, .44), "petalr", .06, None), ((X - 3.8, 3.4, 1.5), (1.9, 1.9, 3.0), "metalb", .10, None)] + [((X - 4.2 + k * .42, 3.2 + .3 * (k % 2), 3.8), (.28, .28, 3.2), ("red", "kidtop", "lime")[k], .04, None) for k in range(3)]
    # --- the hallway next door
    X = HALLWAY
    p += room(X, "creamstone", "roof_red", 1.9)
    for s, m in ((-1, "roof_green"), (1, "roof_blue")):
        p += [((X + .3 + s * 1.9, 1.64, 1.5), (1.6, .16, 3.0), m, .04, None), ((X + .3 + s * 1.9 + .55, 1.50, 1.4), (.14, .16, .14), "gold", .03, None), ((X + .3 + s * 1.9, .7, .03), (1.7, .9, .06), "cardboard", .02, None)] + sign("3" if s < 0 else "4", X + .3 + s * 1.9, 1.53, 2.3, .08, "gold")
    p += [((X + .3, 1.62, 3.9), (.5, .3, .5), "lantern", .06, None)]
    # --- a cup of coffee with a mayor in it
    X = MUG
    p += [((X, 1, -.1), (40, 24, .2), "white", .03, None), ((X, 14, 6), (60, .4, 40), "brickred", .01, None), ((X + .6, .2, .10), (8.0, 6.4, .24), "kidtop", .10, None)]
    for k in range(20):
        a = k * math.pi / 10
        p.append(((X + .8 + math.cos(a) * 2.35, .2 + math.sin(a) * 1.9, 1.15), (.86, .74, 1.9), "red" if k % 2 else "white", .10, None))
    p += [((X + .8, .2, 1.72), (4.4, 3.4, .5), "horsed", .05, None), ((X + 3.6, .2, 1.2), (.5, .6, .4), "red", .08, None), ((X + 4.0, .2, 1.2), (.4, .6, 1.3), "red", .08, None), ((X - 3.6, 2.6, .9), (1.5, 1.5, 1.5), "white", .10, None), ((X - 2.9, 3.6, .8), (1.4, 1.4, 1.4), "white", .10, None)]
    # --- rush hour
    X = PIZZA
    p += [((X, 1, -.5), (60, 40, .2), "checker", .01, None), ((X, 22, 6), (80, .4, 50), "green", .01, None)]
    for i in range(-14, 15):
        for j in range(-14, 15):
            d = math.hypot(i, j)
            if d < 14.3:
                p.append(((X + .3 + i * .5, 2.0 + j * .5, -.10 if d < 12.6 else .02), (.52, .52, .5 if d < 12.6 else .8), "petal" if d < 11.9 else "carrot" if d < 12.6 else "bread", .05, None))
    for x, y in ((-2.6, 2.6), (2.4, 4.4), (4.4, .9), (-.4, 5.6), (-4.4, -.4), (.9, 1.3)):
        p += [q for q in ((((X + x, y, .22), (1.3, .74, .16), "sausage", .05, None)), (((X + x, y, .22), (.74, 1.3, .16), "sausage", .05, None)), (((X + x, y, .22), (1.1, 1.1, .165), "sausage", .05, None)))]
    for _ in range(26):
        a, d = r.uniform(0, 6.28), r.uniform(2.6, 5.6)
        p.append(((X + .3 + math.cos(a) * d, 2 + math.sin(a) * d, .22), (.34, .24, .07), "green", .02, None))
    build_boxes("Sets", p, jitter=.04)
    build_skyline([(FORUM - 2, 40, 0), (PROMENADE - 12, 70, 0), (TRUCK + 3, 40, 0), (BENCH - 4, 74, -14), (BENCH + 40, 84, -14)])
    sky = bpy.data.objects["Skyline"]
    for k in range(18):                                                                      # a small city for a big opinion
        o = bpy.data.objects.new("Passing_city", sky.data)
        bpy.context.scene.collection.objects.link(o)
        s_ = .050 if k % 2 else .058
        o.scale = (s_, s_, s_)
        o.location = (CITY + (-4.4, 0, 4.4)[k % 3], (-1.55, .55, 1.7, 2.9, 4.1, 5.4)[k // 3] + (.0 if k % 2 else .15), 0)


def bowlish(x, y, z):
    """A stamp with a flower on it: every wall needs a picture."""
    return [((x, y, z - .3), (.10, .03, .9), "green", .01, None), ((x, y, z + .3), (.30, .04, .30), "petal", .02, None)] + [((x + a * .28, y + .01, z + .3 + b * .28), (.30, .03, .30), "petalr", .03, None) for a, b in ((-1, 0), (1, 0), (0, 1), (0, -1))]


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
    return any(a <= f <= b for a, b in FROZEN)


def cast_and_animate():
    KID = dict(JAX, hair="a5672f", brow="7a4a20", top="d8433b", trim="f4d35e", legs="2f6fb8", shoe="fbf8f1", pocket=0)
    LAW = dict(BOSS, top="2a2c36", legs="2a2c36", hair="33241c", brow="2a1c15", tie="7a3fa0", frames="1b1d26")
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("twin", MILO, 1), ("girl", GIRL, .97), ("jax", JAX, 1), ("grandma", GRANDMA, .88), ("boss", BOSS, 1.04), ("kid", KID, .64), ("law", LAW, 1.02),
          ("baker", BAKER, 1), ("mayor", dict(BOSS, hat=1, top="5a3a5e", legs="3a2c44", tie="ffc62e"), 1))}
    milo, twin, girl, jax, grandma, boss, kid, law, baker, mayor = c.values()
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

    hungry = dict(armR=30, outR=-22, armL=8, eyes=.6, brow=1.0, mouth=.9, mouthw=2.0)
    shut = dict(mouth=.08, mouthw=2.0)                                                       # not a word

    def hop(a, f, h=.38, **k):
        a.to(f, f + 3, "QUART", z=a.value("z") + h, **{**scared, **k})
        a.to(f + 3, f + 7, "QUAD", z=a.value("z") - h)

    def scream(a, f0, f1, **k):
        """AAAAA. The head gets bigger, because it has to."""
        a.to(f0, f0 + 3, "QUART", **{**dict(head=1.24, lean=12, nod=-6, mouth=1.9, mouthw=1.7, eyes=1.9, brow=1.9, angry=16, armL=64, armR=64, outL=62, outR=62), **k})
        a.shake(f0 + 4, f1, "tilt", 5)
        wave(a, f0 + 4, f1, "mouth", 1.3, 2.0, 3)
        a.to(f1, f1 + 4, head=1, lean=0, angry=0, tilt=0)

    happy = dict(eyes=.75, brow=1.2, mouth=.9, mouthw=2.2)
    mad = dict(eyes=.8, brow=-.1, angry=18, mouth=.12, mouthw=1.4)
    crossed = dict(armL=62, armR=62, outL=-44, outR=-44)
    finger = dict(armL=142, outL=-6)

    def shrink(a, f, *steps, per=5):
        """One argument less."""
        for k, s in enumerate(steps):
            b = f + k * per
            a.to(b, b + 2, "SINE", sq=1.16)
            a.to(b + 2, b + 5, "BACK", sq=1, big=s)

    # 1 | 0-66 | "In this town, if you lose an argument, you shrink."
    X = PROMENADE
    cut(0, milo, girl)
    place(milo, 0, X - .9, -3.0, 0, 14, turn=24, **{**finger, "eyes": .8, "brow": .6, "angry": 12, "mouth": 1.3, "mouthw": 2.0})
    place(girl, 0, X + 1.05, -2.6, 0, -18, turn=-16, **mad, **crossed)
    shrink(milo, 5, .74, .52, .34, per=7)
    milo.to(8, 12, armL=70, armR=70, outL=60, outR=60, angry=0, **{**scared, "mouth": 1.0})
    milo.to(30, 34, nod=-34, turn=30)
    girl.to(26, 31, "SINE", nod=26, lean=14, turn=-20)
    milo.to(44, 48, turn=0, nod=-10, armL=8, armR=8, outL=5, outR=5, **flat)
    girl.to(48, 52, angry=18, brow=.3, mouth=.3, mouthw=2.0)
    # 2 | 66-138 | "I told my girlfriend to calm down. WHY WOULD I SAY THAT?"
    place(milo, 66, X - .9, -3.0, 0, 14, turn=26, armL=74, armR=74, outL=10, outR=10, eyes=.6, brow=.9, mouth=.6, mouthw=2.0)
    for f in range(68, 90, 7):
        milo.to(f, f + 3, "SINE", armL=52, armR=52, mouth=1.0)                                  # caaalm
        milo.to(f + 3, f + 7, "SINE", armL=78, armR=78, mouth=.3)
    place(girl, 66, X + 1.05, -2.6, 0, 120, turn=0, eyes=1, brow=.6, mouth=.2)
    girl.to(86, 104, "SINE", yaw=-10, turn=-22)                                                  # she heard that
    girl.to(92, 104, "SINE", eyes=1.5, brow=-.3, angry=22, mouth=.1, mouthw=1.5)
    milo.to(97, 100, "QUART", armL=20, armR=20, **{**scared, "mouth": .2})
    scream(milo, 111, 133, turn=6, yaw=6)
    shrink(milo, 118, .82, .62, per=7)
    # 3 | 138-210 | "Then I argued with a six year old. He said, no, you."
    X = TRUCK
    cut(138, milo, kid)
    place(milo, 138, X - .9, -3.0, 0, 20, turn=18, big=.64, armL=96, outL=-10, eyes=.8, brow=.3, angry=14, mouth=1.0, mouthw=1.8)
    talk(milo, 139, 178)
    wave(milo, 140, 178, "armL", 80, 112, 4)
    milo.to(160, 164, armR=100, outR=40)
    place(kid, 138, X + .85, -2.9, 0, -18, turn=-16, armR=84, outR=-26, eyes=.7, brow=.6, mouth=.15, mouthw=1.4)
    kid.to(170, 174, tilt=8)
    kid.to(186, 189, "QUART", tilt=0, armL=92, outL=10, mouth=.8, mouthw=1.6, eyes=.6, brow=.9)            # no. you
    kid.to(198, 202, mouth=.2, mouthw=2.4, armL=10)
    milo.to(188, 191, "QUART", armL=20, armR=20, outL=5, outR=5, angry=0, **{**scared, "mouth": .3})
    shrink(milo, 194, .44, .24, per=6)
    # 4 | 210-312 | "Now I live in a matchbox, and my roommate is an ant. WASH YOUR DISHES, KEVIN!"
    X = MATCHBOX
    cut(210, milo)
    place(milo, 210, X - 1.3, .35, .52, 0, legL=84, legR=84, armL=10, armR=10, turn=0, **flat)
    milo.to(236, 240, turn=36)
    place(milo, 256, X - 1.1, -3.0, 0, 16, turn=26, armR=10, **{**scared, "mouth": .3})
    milo.to(266, 270, turn=40, nod=4, eyes=.8, brow=-.1, angry=14)
    scream(milo, 283, 308, turn=28, yaw=18, armL=100, outL=10)
    wave(milo, 287, 306, "armL", 84, 116, 3)
    # 5 | 312-390 | "Then somebody asked the whole town, is a hot dog a sandwich?"
    X = FORUM
    left, right = ((jax, -1.55, -1.5), (baker, -2.5, -.4), (girl, -.95, .2)), ((boss, 2.0, -1.5), (mayor, 1.25, .2), (law, 3.0, -.3))
    cut(312, milo, *(a for a, _, _ in left + right))
    place(milo, 312, X + .25, -2.9, 0, 0, big=.34, turn=0, armL=60, armR=60, outL=50, outR=50, eyes=1.1, brow=1.3, mouth=.6, mouthw=1.8)
    for k, (a, x, y) in enumerate(left + right):
        place(a, 312, X + x, y, 0, 24 if k < 3 else -24, turn=(-20, 10, -14, 18, -10, 16)[k], eyes=.9, brow=.9, mouth=.3)
        a.to(348 + k * 2, 353 + k * 2, turn=0, tilt=(12, -10, 10, -12, 10, -10)[k], eyes=1.2, brow=1.4)                # good question
        a.to(376 + k, 380 + k, "QUART", tilt=0, turn=34 if k < 3 else -34, eyes=.8, brow=-.2, angry=18, mouth=.2)
    milo.to(376, 380, **{**scared, "mouth": .2})
    # 6 | 390-468 | "YES IT IS! NO IT'S NOT! And there went the town."
    for k, (a, x, y) in enumerate(left + right):
        f = 390 if k < 3 else 411
        place(a, 390, X + x, y, 0, 34 if k < 3 else -34, turn=20 if k < 3 else -20, **mad)
        a.to(f + k % 3, f + 3 + k % 3, "QUART", head=1.2, lean=14, armL=84, armR=84, outL=46, outR=46, **{**scared, "mouth": 1.9, "mouthw": 1.8, "angry": 20})
        wave(a, f + 4, 430, "mouth", 1.0, 2.0, 3)
        a.to(430, 433, head=1, lean=0, angry=0, **{**scared, "mouth": .2})
        shrink(a, 436 + k * 3, .5, .16, per=5)
    place(milo, 390, X + .25, -2.9, 0, 0, big=.34, turn=0, **{**scared, "mouth": .3})
    milo.to(392, 395, turn=-40)
    milo.to(412, 415, "QUART", turn=40)
    milo.to(452, 456, turn=0, **flat)
    # 7 | 468-558 | "Only Grandma never argues, so now she's in charge of everybody."
    X = DOLLS
    H = X + .3
    cut(468, milo, jax, girl, boss, grandma)
    place(grandma, 468, X + .5, 3.3, 1.2, 0, big=5.0, nod=8, armL=20, armR=20, **{**happy, "mouth": .5})
    grandma.to(486, 494, "SINE", nod=18, tilt=8)
    grandma.to(510, 522, "SINE", armR=78, outR=-4)                                                # a cookie from above
    grandma.to(528, 540, "SINE", tilt=-6, nod=13, mouth=.8)
    for k, (a, x, z) in enumerate(((milo, -1.55, .24), (jax, 1.5, .24), (girl, -1.6, 2.5), (boss, 1.55, 2.5))):
        place(a, 468, H + x, -.45 if k else -.55, z, 0, turn=(0, -20, 14, -12)[k], nod=-10, eyes=1.1, brow=1.1, mouth=.25)
        a.to(488 + k * 2, 492 + k * 2, nod=-30, **{**scared, "mouth": .4})
        if k:
            a.to(530 + k * 2, 534 + k * 2, nod=0, turn=0, armR=140, outR=-10, **happy)
            wave(a, 536 + k * 2, 556, "armR", 120, 146, 4)
    milo.to(534, 538, nod=0, turn=0, armL=92, armR=92, outL=-20, outR=-20, **flat)
    # 8 | 558-624 | "So I argued with myself, and I WON! I'M HUGE!"
    X = MIRROR
    cut(558, milo, twin)
    place(milo, 558, X - .75, -2.6, 0, 40, turn=16, armL=100, outL=0, eyes=.8, brow=-.1, angry=18, mouth=1.0, mouthw=1.8)
    place(twin, 558, X + 1.15, .28, .16, -26, turn=-10, armR=100, outR=0, eyes=.8, brow=-.1, angry=18, mouth=1.0, mouthw=1.8)
    for a, ch in ((milo, "armL"), (twin, "armR")):
        talk(a, 559, 586)
        wave(a, 560, 586, ch, 84, 116, 4)
    twin.to(584, 588, armR=10, angry=0, nod=20, eyes=.6, mouth=.1)                                # he had no answer
    cut(590, milo)
    X = CITY
    place(milo, 590, X - .75, -2.7, 0, 6, big=.10, **happy)
    milo.to(590, 598, "BACK", big=1.0)
    scream(milo, 599, 621, turn=4, angry=0, mouthw=2.0, armL=100, armR=100, outL=54, outR=54)
    # 9 | 624-678 | "Then I remembered who I was arguing with."
    place(milo, 624, X - .75, -2.7, 0, 6, armL=100, armR=100, outL=54, outR=54, **{**happy, "mouth": 1.0})
    milo.to(634, 642, "SINE", armL=10, armR=10, outL=5, outR=5, mouth=.2, mouthw=1.4, eyes=1.1, brow=.6)
    milo.to(648, 651, "QUART", **{**scared, "mouth": .15, "mouthw": .8})
    shrink(milo, 658, .6, .25, .03, per=5)
    # 10 | 678-780 | "I said sorry, and I was big again. Then I said, see? I was right."
    X = PROMENADE
    cut(678, milo, girl)
    place(milo, 678, X - .9, -3.0, 0, 14, big=.34, turn=26, nod=-26, armL=82, armR=82, outL=-16, outR=-16, eyes=1.3, brow=1.8, angry=-18, mouth=.4)
    place(girl, 678, X + 1.05, -2.6, 0, -18, turn=-16, nod=22, **mad, **crossed)
    girl.to(694, 698, angry=0, brow=1.3, mouth=.4, mouthw=2.0, tilt=10)
    shrink(milo, 700, .62, 1.0, per=6)
    milo.to(706, 712, nod=0, angry=0, armL=80, armR=80, outL=50, outR=50, **happy)
    girl.to(706, 711, nod=0, armL=90, armR=90, outL=20, outR=20, **happy)
    milo.to(722, 727, armL=10, armR=10, outL=5, outR=5)
    girl.to(724, 729, "SINE", armL=10, armR=10, outL=5, outR=5, turn=10)
    milo.to(744, 748, "QUART", turn=10, **{**finger, "eyes": .55, "brow": 1.1, "mouth": .7, "mouthw": 2.4})                # see?
    talk(milo, 750, 766)
    girl.to(756, 766, "SINE", turn=-24, eyes=1.4, brow=-.3, angry=22, mouth=.1, mouthw=1.5, **crossed)
    milo.to(770, 774, "QUART", turn=24, eyes=1.5, brow=1.6, mouth=.5)
    milo.to(775, 779, turn=24, eyes=.8, brow=.6, angry=12, mouth=1.3, mouthw=2.0)
    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 780-876 | "The self checkout said, unexpected item in the bagging area. THAT'S ME!"
    X = SHOP
    cut(780, milo)
    place(milo, 780, X - .85, -2.9, 0, 10, turn=30, eyes=.9, brow=.6, mouth=.3)
    milo.to(800, 803, "QUART", turn=36, nod=-20, **{**scared, "mouth": .3})
    milo.to(826, 830, turn=-36, nod=0)
    milo.to(838, 842, turn=0, **flat)
    scream(milo, 857, 873, turn=16)
    # 876-972 | "I even lost to my dog, and he didn't say a word. He just looked at me."
    X = LOUNGE
    cut(876, milo)
    place(milo, 876, X - .95, -3.0, .1, 26, turn=18, nod=-14, **{**finger, "eyes": .8, "brow": .3, "angry": 12, "mouth": 1.0, "mouthw": 1.8})
    talk(milo, 877, 906)
    wave(milo, 878, 906, "armL", 124, 150, 4)
    milo.to(916, 922, "SINE", armL=60, mouth=.3, angry=0, eyes=1.1, brow=1.0)
    milo.to(938, 942, turn=0, nod=0, armL=8, **{**flat, "brow": .9})
    shrink(milo, 952, .7, .46, per=6)
    # 972-1074 | "I fought a pigeon for one french fry. LET GO! The pigeon made some good points."
    X = BENCH
    cut(972, milo)
    place(milo, 972, X - 1.05, -2.8, 0, 34, turn=14, armL=88, armR=88, outL=-12, outR=-12, lean=-16, eyes=.7, brow=-.1, angry=16, mouth=.5, mouthw=1.8)
    for i, f in enumerate(range(974, 1038, 8)):
        milo.to(f, f + 4, "SINE", x=X - 1.22, lean=-26)
        milo.to(f + 4, f + 8, "SINE", x=X - .92, lean=-8)
    scream(milo, 1022, 1040, turn=14, armL=88, armR=88, outL=-12, outR=-12, lean=-20)
    place(milo, 1044, X - 1.0, -2.8, 0, 14, turn=26, nod=-8, armL=100, outL=-50, eyes=.8, brow=1.0, mouth=.2, mouthw=1.5)                # hm
    for f in (1050, 1060):
        milo.to(f, f + 4, "SINE", nod=8)
        milo.to(f + 4, f + 8, "SINE", nod=-8)
    # 1074-1164 | "So I got a lawyer. He's smaller than me. That's a bad sign."
    X = LAWDESK
    cut(1074, milo, law)
    place(milo, 1074, X - .95, -2.9, 0, 14, turn=26, eyes=.9, brow=.7, mouth=.3)
    place(law, 1074, X + .95, -2.5, .44, -16, big=.62, turn=-10, armR=120, outR=-10, **happy)
    talk(law, 1075, 1098)
    milo.to(1096, 1100, nod=18)
    milo.to(1122, 1126, nod=0, turn=0, **flat)
    law.to(1128, 1131, "QUART", armR=20, **{**scared, "mouth": .2})
    shrink(law, 1134, .40, .18, per=7)
    milo.to(1142, 1146, turn=26, nod=24, **{**scared, "mouth": .2})
    milo.to(1154, 1158, turn=0, nod=0, **flat)
    # 1164-1266 | "The couple next door argues every day. Nobody can find them anymore."
    X = HALLWAY
    cut(1164, milo, jax)
    place(jax, 1164, X + .85, -1.9, 0, -14, turn=-10, lean=40, nod=26, armL=70, outL=-16, eyes=1.3, brow=.9, mouth=.4, legL=10)
    jax.to(1184, 1196, "SINE", x=X + 1.35)
    jax.to(1206, 1218, "SINE", x=X + .75)
    jax.to(1234, 1239, lean=0, nod=0, turn=0, armL=60, armR=60, outL=54, outR=54, mouth=.3, brow=1.4)                 # nothing
    place(milo, 1164, X - .9, -3.0, 0, 14, big=.5, turn=30, eyes=1.0, brow=1.0, mouth=.3)
    milo.to(1190, 1194, nod=20)
    milo.to(1210, 1214, nod=0, turn=44)
    milo.to(1240, 1244, turn=0, nod=0, **flat)
    # 1266-1320 | "By noon, the mayor was swimming in my coffee."
    X = MUG
    cut(1266, milo, mayor)
    place(mayor, 1266, X + 1.3, -.4, 1.22, -10, armL=110, armR=110, outL=10, outR=10, **happy)
    for i, f in enumerate(range(1266, 1316, 5)):
        q = 1 if i % 2 else -1
        mayor.to(f, f + 5, "SINE", armL=100 + 44 * q, armR=100 - 44 * q, side=6 * q, z=1.22 + .05 * q, x=X + 1.3 - .05 * i)
    place(milo, 1266, X - 1.15, -2.9, .2, 14, turn=34, **{**scared, "mouth": .3})
    milo.to(1296, 1300, turn=0, **flat)
    # 1320-1410 | "Rush hour fits on one pizza now. BEEP! BEEP! MOVE!"
    X = PIZZA
    cut(1320, milo, jax, boss)
    place(milo, 1320, X - .85, -2.4, .18, 6, armL=70, armR=70, outL=-16, outR=-16, eyes=.9, brow=.2, mouth=.3, turn=10)
    place(jax, 1320, X + 1.45, -1.0, .18, -8, armL=70, armR=70, outL=-16, outR=-16, **flat)
    place(boss, 1320, X - 2.5, .2, .18, 8, armL=70, armR=70, outL=-16, outR=-16, **mad)
    for f in (1369, 1378):
        milo.to(f, f + 2, "QUART", armL=92, nod=10)
        milo.to(f + 2, f + 6, armL=66, nod=0)
    scream(milo, 1386, 1406, turn=16, armR=130, outR=10, armL=130, outL=10)
    # 1410-1476 | "Make sure to follow to stay up to date." (in both versions)
    X = PROMENADE
    cut(1410, milo, girl, jax)
    place(milo, 1410, X - .35, -3.0, 0, 4, turn=0, armL=60, armR=60, outL=10, outR=10, sq=.86, eyes=1.1, brow=1.0, mouth=.5, mouthw=1.8)
    milo.to(1413, 1416, "QUART", armL=168, armR=168, outL=-4, outR=-4, sq=1.06)
    milo.to(1417, 1421, sq=1)
    talk(milo, 1418, 1456)
    for f in range(1426, 1468, 9):
        milo.to(f, f + 3, "SINE", sq=1.04)
        milo.to(f + 3, f + 8, "SINE", sq=1)
    for k, (a, x) in enumerate(((girl, 2.15), (jax, -2.75))):                                    # everybody else is just very tall
        place(a, 1410, X + x, .6, 0, (-16, 16)[k], big=2.1, turn=(-14, 14)[k], nod=30, **{**happy, "mouth": .5})
        a.to(1434 + k * 5, 1440 + k * 5, armL=140, armR=140, outL=-10, outR=-10, nod=16, mouth=1.0)
        wave(a, 1441 + k * 5, 1474, "armL", 128, 150, 4)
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


FONT = {"K": ("101", "101", "110", "101", "101"), "F": ("111", "100", "110", "100", "100"), "A": ("111", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"), "D": ("110", "101", "101", "101", "110"), "G": ("111", "100", "101", "101", "111"), "H": ("101", "101", "111", "101", "101"),
        "I": ("111", "010", "010", "010", "111"), "L": ("100", "100", "100", "100", "111"), "M": ("10001", "11011", "10101", "10001", "10001"), "O": ("111", "101", "101", "101", "111"), "P": ("110", "101", "110", "100", "100"),
        "Q": ("111", "101", "101", "111", "001"), "S": ("111", "100", "111", "001", "111"), "T": ("111", "010", "010", "010", "010"), "U": ("101", "101", "101", "101", "111"), "W": ("10001", "10001", "10101", "10101", "01010"),
        "X": ("101", "101", "010", "101", "101"), "Y": ("101", "101", "111", "010", "010"), "C": ("111", "100", "100", "100", "111"), "E": ("111", "100", "110", "100", "111"), "N": ("1001", "1101", "1011", "1001", "1001"), "R": ("110", "101", "110", "101", "101"), "V": ("101", "101", "101", "101", "010"),
        "Z": ("111", "001", "010", "100", "111"), "1": ("010", "110", "010", "010", "111"), "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"), "4": ("101", "101", "111", "001", "001"), "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"), "8": ("111", "101", "111", "101", "111"), "0": ("111", "101", "101", "101", "111"), "J": ("001", "001", "001", "101", "111"), "!": ("1", "1", "1", "0", "1"), "?": ("111", "001", "011", "000", "010"), "-": ("000", "000", "111", "000", "000"), "$": ("01110", "10100", "01110", "00101", "11110"), ".": ("0", "0", "0", "0", "1"), "'": ("1", "1", "0", "0", "0"), ":": ("0", "1", "0", "1", "0"), "%": ("10001", "00010", "00100", "01000", "10001"), "+": ("000", "010", "111", "010", "000"), "5": ("111", "100", "111", "001", "111"), "9": ("111", "101", "111", "001", "001"), " ": ("000",) * 5}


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


MESHES = {}


def mesh(name, boxes):
    """Build a mesh once, use it as often as you like."""
    if name not in MESHES:
        o = build_boxes(name, boxes)
        show(o, END + 9, END + 10)
        MESHES[name] = o.data
    return MESHES[name]


def critter(c, d, dog=False):
    """A cat or a dog in a few blocks, front = -Y."""
    b = [((0, .08, .26), (.34, .56, .30), c, .05, None), ((0, -.26, .50), (.40, .34, .36), c, .05, None), ((0, .44 if dog else .46, .48), (.10, .10, .46), d, .03, None)] + [((s * .11, y, .09), (.11, .12, .18), d, .02, None) for s in (-1, 1) for y in (-.12, .26)]
    b += [((s * .10, -.435, .55), (.10, .03, .13), "white", .01, None) for s in (-1, 1)] + [((s * .09, -.455, .55), (.055, .02, .09), "shadow", .005, None) for s in (-1, 1)]
    if dog:
        return b + [((s * .23, -.24, .50), (.08, .20, .30), d, .03, None) for s in (-1, 1)] + [((0, -.48, .42), (.20, .16, .15), "white", .03, None), ((0, -.57, .47), (.09, .05, .07), "shadow", .01, None), ((0, -.55, .32), (.08, .04, .12), "petalr", .01, None)]
    return b + [((s * .14, -.24, .73), (.12, .10, .14), c, .02, None) for s in (-1, 1)] + [((0, -.45, .44), (.06, .03, .04), "pinknose", .005, None)]


PETS = {"cat1": ("carrot", "wax"), "cat2": ("navy", "white"), "cat3": ("eleph", "elephd"), "cat4": ("white", "petal"), "dog1": ("cardboard", "horsed"), "dog2": ("wax", "horse")}


ICONS = {"soup": ("..w...w..", "...w...w.", "..w...w..", ".ttttttt.", "rrrrrrrrr", "rrrrrrrrr", ".rrrrrrr."), "horse": ("....m.h.", "...mhhhh", "..mhhwhh", "hhhhhhh.", "hhhhhh..", "h.h.h.h."), "clock": ("..kkkkk..", "wkgggggkw", "wkggkggkw", "wkggkkgkw", ".kgggggk.", "..kkkkk.."), "roll": ("..bbbb..", ".bbcbcb.", "bbcbcbbb", "bbbbbbbb", ".bbbbbb."),
         "moon": ("..ggg..", ".ggsgg.", "ggggggg", "gsgggsg", ".ggggg.", "..ggg.."), "elephant": (".ssss.sss.", "ssssssspsk", "ssssssspss", "ssssssss.s", "ss.ss.s..s", "ss.ss....s"), "fish": ("t...tt..", "tt.tttt.", "tttttwtt", "tt.tttt.", "t...tt.."),
         "pets": ("o.o.b..b", "ooo.bbbb", "oko.bkkb", "ooo.bbbb", "o.o.b..b"), "home": ("...r...", "..rrr..", ".rrrrr.", ".wwkww.", ".wwkww."), "cup": ("..s.s..", "...s.s.", "wwwww..", "wwwwwww", "wwwww.w", "wwwww.."), "eat": ("f.f.f...", "f.f.f.hh", "fffff.hh", "..f..hhh", "..f..hhh", "..f..h.h")}
INK = {"m": "mane", "h": "horse", "w": "kidtop", "k": "shadow", "b": "bread", "c": "wax", "g": "moon", "s": "elephd", "e": "eleph", "E": "elephd", "t": "carrot", "o": "carrot", "r": "red", "f": "shadow", "p": "petalr"}


def say(icon, f0, f1, x, y, z, s=1.0, tail=-1, pop=True):
    """A speech bubble with a picture in it. When it bursts, whatever was in it is real."""
    rows = ICONS[icon]
    w, px = max(map(len, rows)), .105
    b = [((0, .05, 0), (w * px + .34, .08, len(rows) * px + .22), "white", .03, None), ((0, .05, 0), (w * px + .20, .081, len(rows) * px + .36), "white", .03, None)] + [((tail * (.20 + k * .08), .05, -len(rows) * px / 2 - .22 - k * .10), (.18 - k * .05, .08, .13), "white", .02, None) for k in (0, 1)]
    b += [(((i - (w - 1) / 2) * px, 0, ((len(rows) - 1) / 2 - j) * px), (px * 1.02, .05, px * 1.02), INK[c], .003, None) for j, row in enumerate(rows) for i, c in enumerate(row) if c != "."]
    o = build_boxes("Bubble", b)
    o.location = (x, y, z)
    grow(o, [(f0, s * (.1 if f0 else 1), "BACK"), (f0 + 5, s, "SINE"), (f1 - 3, s, "SINE"), (f1, s * 1.3, "CONSTANT")])
    show(o, f0, f1)
    if pop:
        dust(f1, (x, y - .1, z), 12, 1.1, .12, "white", 77)
    return o


def follow_sign(f0, f1, x, y, z):
    """Held up at the end of every video: follow, to stay up to date."""
    b = [((0, .05, 0), (1.86, .08, 1.46), "white", .05, None), ((0, .02, 0), (1.74, .08, 1.34), "roof_blue", .03, None), ((0, .09, -1.05), (.12, .08, .80), "oak", .02, None)]
    for text, h, px, m in (("MAKE SURE TO", .50, .034, "white"), ("FOLLOW", .17, .060, "yellow"), ("TO STAY", -.18, .038, "white"), ("UP TO DATE", -.46, .038, "white")):
        b += sign(text, 0, -.04, h, px, m)
    o = build_boxes("Bubble_sign", b)
    keyvec(o, "location", [(f0, (x, y, z - 1.3), "CONSTANT"), (f0 + 3, (x, y, z - 1.2), "BACK"), (f0 + 9, (x, y, z), "CONSTANT")])
    keys(o, "rotation_euler", 1, [(f0 + 9, 0, "SINE")] + [(f, v, "SINE") for f, v in beat(f0 + 14, f1, 7, -.05, .05)])
    grow(o, [(f0, .3, "BACK"), (f0 + 7, 1, "CONSTANT")])
    show(o, f0, f1)
    dust(f0 + 8, (x, y - .2, z), 22, 2.0, .11, "star", 91)


def land(f):
    """Squash and settle after a landing at frame f."""
    return [(f - 1, 1.08), (f + 2, .72), (f + 6, 1.08), (f + 10, .97), (f + 13, 1)]


def big_mouth(actor, f0, f1):
    """A whole scream does not fit in a small mouth. Half the face opens."""
    o = build_boxes("Smile_scream", [((0, 0, 0), (.30, .26, .04), "shadow", .02, None), ((0, .105, .022), (.24, .05, .03), "white", .01, None), ((0, -.085, .022), (.17, .07, .03), "petalr", .02, None)])
    hold(o, actor, "Head", (0, .045, .275), (0, 0, 0), f0, f1)
    o.delta_scale = (1, 1, 1)
    keys(o, "delta_scale", 1, [(f0, .3, "QUART"), (f0 + 3, 1, "SINE")] + [(f, v, "SINE") for f, v in beat(f0 + 5, f1, 3, .78, 1.1)])


def yell(f0, f1, x, y, z, s=1.0):
    """Lines that fly out of a scream."""
    for k, f in enumerate(range(f0, f1, 3)):
        for j in range(5):
            a = math.radians(-28 + j * 59 + k * 23)
            c, q = math.cos(a), math.sin(a)
            o = build_boxes("Drop_yell", [((0, 0, 0), (.30 * s, .04, .07 * s), ("white", "spark")[j % 2], .015, None)])
            o.rotation_euler = (0, -a, 0)
            keyvec(o, "location", [(f, (x + c * .52 * s, y, z + q * .48 * s), "QUART"), (f + 6, (x + c * 1.0 * s, y, z + q * .90 * s), "CONSTANT")])
            show(o, f, min(f + 6, f1))


def bubble(f0, f1, x, y, z, text, px=.07, mat="navy", back="white", s=1.0):
    """What somebody said, and will regret."""
    w = sum(len(FONT[ch][0]) + 1 for ch in text) * px
    o = build_boxes("Bubble_text", [((0, .05, 0), (w + .30, .08, px * 5 + .22), back, .04, None), ((-.2, .05, -px * 2.5 - .17), (.16, .08, .13), back, .02, None)] + sign(text, 0, 0, 0, px, mat))
    o.location = (x, y, z)
    grow(o, [(f0, s * .1, "BACK"), (f0 + 5, s, "CONSTANT")])
    return show(o, f0, f1)


def poof(f, x, y, z=.6, s=1.0):
    """One argument less."""
    dust(f, (x, y - .2, z), 14, 1.7 * s, .17 * s, "white", 5)
    dust(f, (x, y - .3, z + .1), 7, 1.3 * s, .11 * s, "star", 6)


def wheel(*spans):
    """It has been turning the whole time."""
    b = [((0, 0, 0), (1.3, 1.2, 1.3), "petal", .1, None)]
    for k in range(24):
        a = k * math.pi / 12
        b.append(((math.cos(a) * 6.4, 0, math.sin(a) * 6.4), (.72, .36, .72), ("red", "white")[k % 2], .05, None))
        b += [((math.cos(a) * q * .8, 0, math.sin(a) * q * .8), (.18, .14, .18), "white", .02, None) for q in range(1, 8)] if k % 3 == 0 else []
    o = build_boxes("Wheel", b)
    o.location = (PROMENADE + 7, 15, 7.6)
    w = .030
    keys(o, "rotation_euler", 1, [(f, -w * f, "LINEAR") for f in (0, END)])
    show(o, *spans)
    for k in range(8):
        g = build_boxes("Wheel_cabin", [((0, 0, -.9), (1.25, 1.1, .8), ("petalr", "kidtop", "petal", "lime")[k % 4], .12, None), ((0, 0, -.05), (1.4, 1.2, .16), "white", .05, None)] + [((s * .55, 0, -.4), (.08, .9, .8), "white", .02, None) for s in (-1, 1)])
        keyvec(g, "location", [(f, (PROMENADE + 7 + math.cos(w * f + k * math.pi / 4) * 6.4, 14.5, 7.6 + math.sin(w * f + k * math.pi / 4) * 6.4), "LINEAR") for a, e in spans for f in range(a, e + 5, 5)])
        show(g, *spans)


ANT = [((0, .62, .46), (.52, .66, .46), "ant", .16, None), ((0, .12, .48), (.34, .40, .36), "ant", .10, None), ((0, -.30, .62), (.56, .50, .50), "ant", .14, None)] + [((s * .15, -.565, .70), (.17, .03, .20), "white", .03, None) for s in (-1, 1)] + [((s * .13, -.585, .68), (.08, .03, .11), "shadow", .01, None) for s in (-1, 1)] + [((0, -.56, .48), (.20, .03, .05), "petalr", .01, None)]
ANT += [((s * .34, y, .22), (.10, .10, .44), "ant", .03, None) for s in (-1, 1) for y in (-.06, .20, .46)] + [((s * .24, y, .42), (.24, .09, .09), "ant", .02, None) for s in (-1, 1) for y in (-.06, .20, .46)] + [((0, -.28, .92), (.58, .46, .14), "petal", .06, None), ((0, -.60, .90), (.44, .28, .06), "petal", .03, None)]


def pigeon():
    b = [((0, .10, .78), (.72, 1.05, .74), "eleph", .18, None), ((0, .74, .84), (.44, .55, .16), "elephd", .05, None), ((0, -.40, 1.18), (.40, .38, .50), "roof_green", .10, None), ((0, -.46, 1.52), (.46, .46, .42), "elephd", .12, None), ((0, -.76, 1.47), (.15, .26, .11), "carrot", .03, None)]
    b += [((s * .24, -.50, 1.58), (.03, .15, .15), "white", .03, None) for s in (-1, 1)] + [((s * .257, -.52, 1.58), (.03, .07, .08), "shadow", .01, None) for s in (-1, 1)]
    b += [((s * .15, -.70, 1.60), (.12, .03, .12), "white", .03, None) for s in (-1, 1)] + [((s * .14, -.72, 1.59), (.06, .03, .07), "shadow", .01, None) for s in (-1, 1)]
    return b + [((s * .40, .16, .84), (.10, .84, .50), "elephd", .05, None) for s in (-1, 1)] + [((s * .18, .0, .22), (.08, .08, .44), "carrot", .02, None) for s in (-1, 1)] + [((s * .18, -.08, .03), (.22, .28, .06), "carrot", .02, None) for s in (-1, 1)]


def toy_cars(X, rows, f0, f1, s=.16, seed=1):
    """Traffic."""
    r = random.Random(seed)
    for y0, z, v, n in rows:
        for k in range(n):
            m = ("red", "petal", "kidtop", "lime", "white")[r.randrange(5)]
            o = bpy.data.objects.new("Passing_car", mesh("Car_" + m, car_boxes(m)))
            bpy.context.scene.collection.objects.link(o)
            o.scale, o.rotation_euler = (s, s, s), (0, 0, math.radians(90 if v > 0 else -90))
            x = X - 6 + 12 * (k + r.uniform(-.2, .2)) / n
            keyvec(o, "location", [(f0, (x, y0, z), "LINEAR"), (f1, (x + v * (f1 - f0), y0, z), "CONSTANT")])
            show(o, f0, f1)


def build_action_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo, girl, kid, law, grandma = (cast[n] for n in ("milo", "girl", "kid", "law", "grandma"))
    wheel((0, 138), (678, 780), (1410, END))
    # 1: he is losing this one
    X = PROMENADE
    for f in (5, 12, 19):
        poof(f + 2, X - .9, -3.0)
    # 2: two words
    bubble(70, 112, X - .65, -2.9, 2.55, "CALM DOWN", .050, "navy", "white")
    for k in range(12):                                                                      # steam, from both ears
        f = 96 + k * 3
        s_ = 1 if k % 2 else -1
        o = build_boxes("Drop_steam", [((0, 0, 0), (.16, .12, .14), "white", .04, None)])
        keyvec(o, "location", [(f, (X + 1.05 + s_ * .28, -2.5, 1.72), "QUART"), (f + 11, (X + 1.05 + s_ * 1.0, -2.4, 2.15 + .05 * (k % 4)), C)])
        grow(o, [(f, .5, L), (f + 11, 1.6, C)])
        show(o, f, min(f + 11, 138))
    for f in (118, 125):
        poof(f + 2, X - .9, -3.0)
    yell(113, 133, X - .9, -3.0, 1.75, 1.0)
    big_mouth(milo, 111, 134)
    # 3: no, you
    X = TRUCK
    hold(build_boxes("Mic_cone", [((0, -.72, .10), (.20, .20, .22), "bread", .03, None), ((0, -.72, .27), (.34, .34, .24), "petalr", .09, None), ((0, -.72, .46), (.24, .24, .20), "white", .07, None), ((0, -.72, .59), (.11, .11, .10), "red", .03, None)]), kid, "Arm.R", (0, 0, 0), (0, 0, 0), 138, 210)
    for k, t in enumerate(("WELL", "BUT", "SO", "AND")):
        bubble(140 + k * 9, 149 + k * 9, X - .95 + (.14 if k % 2 else -.14), -2.8, 1.95, t, .052, "navy")
    bubble(186, 210, X + .75, -2.8, 2.05, "NO, YOU".replace(",", ""), .068, "red", "petal")
    for f in (194, 200):
        poof(f + 2, X - .9, -3.0, .45, .8)
    # 4: kevin
    X = MATCHBOX
    o = build_boxes("Ant", ANT)
    keyvec(o, "location", [(210, (X + 1.15, -2.4, 0), C)] + [(f, (X + 1.15, -2.4, v), "SINE") for f, v in beat(212, 312, 5, 0, .05)])
    keys(o, "rotation_euler", 2, [(210, -.7, C), (254, -.7, "SINE"), (262, -.25, "SINE"), (288, -.25, "SINE"), (296, -.9, C)])
    show(o, 210, 312)
    for s_ in (-1, 1):
        a = build_boxes("Ant_feeler", [((0, 0, .18), (.05, .05, .36), "ant", .01, None), ((0, -.07, .36), (.07, .18, .07), "ant", .02, None)])
        a.parent = o
        a.location = (s_ * .17, -.40, .96)
        keys(a, "rotation_euler", 1, [(f, s_ * v, "SINE") for f, v in beat(210, 314, 4, .12, .5)])
        show(a, 210, 312)
    dish = []
    for k in range(9):                                                                       # bottle caps. since tuesday.
        dish += [q for q in ()] + [((2.25 + .07 * math.sin(k * 2.1), -1.75, .09 + k * .16), (.86, .86, .11), ("white", "kidtop", "petalr")[k % 3], .05, None), ((2.25 + .07 * math.sin(k * 2.1), -1.75, .155 + k * .16), (.60, .60, .03), "cardboard", .01, None)]
    o = build_boxes("Dishes", dish)
    o.location = (X, 0, 0)
    keys(o, "rotation_euler", 1, [(f, v, "SINE") for f, v in beat(210, 318, 9, -.02, .02)])
    show(o, 210, 312)
    for k in range(3):                                                                       # and flies
        o = build_boxes("Drop_fly", [((0, 0, 0), (.09, .09, .07), "shadow", .02, None), ((0, 0, .05), (.20, .05, .02), "white", .005, None)])
        keyvec(o, "location", [(f, (X + 2.2 + .7 * math.cos(f * .31 + k * 2), -2.1 + .4 * math.sin(f * .31 + k * 2), 1.5 + .25 * math.sin(f * .47 + k)), L) for f in range(210, 314, 2)])
        show(o, 210, 312)
    bubble(264, 283, X + 1.15, -2.5, 1.75, "HI", .07, "navy")
    bubble(299, 312, X + 1.15, -2.5, 1.75, "NO", .08, "red")
    yell(285, 308, X - 1.1, -3.0, 1.95, 1.1)
    big_mouth(milo, 283, 309)
    # 5 and 6: the question
    X = FORUM
    bubble(344, 390, X + .3, -.8, 3.75, "?", .17, "red", "petal")
    bubble(326, 344, X + .55, -2.7, 1.35, "HEY", .052, "navy")
    for k, (x, y) in enumerate(((-1.55, -1.5), (-2.5, -.4), (-.95, .2), (2.0, -1.5), (1.25, .2), (3.0, -.3))):
        f = (390 if k < 3 else 411) + k % 3
        bubble(f, 434, X + x, y - .4, 2.55 + .25 * (k % 3), "YES" if k < 3 else "NO", .075, "white", "green" if k < 3 else "red", .9)
        poof(438 + k * 3, X + x, y, .8, 1.2)
        poof(444 + k * 3, X + x, y, .4)
    for k in range(40):                                                                      # words were thrown
        f = 393 + k
        q = 1 if (k % 2 if f > 411 else 0) else -1
        o = build_boxes("Drop_word", [((0, 0, 0), (.16, .08, .10), ("red" if q > 0 else "green"), .02, None)])
        z = 1.5 + .12 * (k % 7)
        keyvec(o, "location", [(f, (X + .25 + q * 1.3, -1.7, z), L), (f + 7, (X + .25 - q * 1.3, -1.7, z + .2), C)])
        show(o, f, f + 7)
    for k in range(5):                                                                       # only the hats are left
        o = build_boxes("Drop_leaf", [((0, 0, 0), (.14, .10, .03), "leaves", .01, None)])
        x = X - 2.5 + k * 1.3
        keyvec(o, "location", [(452, (x - 1.5, -1.9, .3 + .1 * k), L), (468, (x + 1, -1.9, .5 - .1 * k % .3), C)])
        show(o, 452, 468)
    # 7: the new mayor
    X = DOLLS
    H = X + .3
    fur = []
    for x, z, m in ((-2.35, .24, "red"), (2.35, .24, "petal"), (-2.35, 2.5, "roof_blue"), (.75, 2.5, "roof_green")):
        fur += [((x, .55, z + .28), (1.0, .7, .36), m, .08, None), ((x, .85, z + .62), (1.0, .2, .66), m, .08, None)]
    fur += [((.65, .7, .24 + .4), (.7, .6, .8), "white", .04, None), ((-.55, .7, .24 + .7), (.6, .5, 1.4), "oak", .04, None), ((-.55, .7, 2.5 + .5), (.7, .5, 1.0), "white", .04, None), ((2.45, .7, 2.5 + .45), (.5, .5, .9), "petal", .1, None)]
    o = build_boxes("Dollhouse_things", fur)
    o.location = (H, 0, 0)
    show(o, 468, 558)
    ck = disc(0, 0, 0, 1.5, .30, "bread", .05) + [((x, -.16, z), (.16, .06, .16), "horsed", .03, None) for x, z in ((-.4, .2), (.1, .45), (.35, -.1), (-.15, -.35), (-.05, .05))]
    o = build_boxes("Cookie", ck)
    keyvec(o, "location", [(514, (H - .1, -1.9, 7.2), Q), (526, (H - .1, -1.9, .78), "SINE"), (530, (H - .1, -1.9, 1.15), "SINE"), (534, (H - .1, -1.9, .78), C)])
    keys(o, "rotation_euler", 1, [(514, -1.2, L), (534, .3, C)])
    show(o, 514, 558)
    dust(526, (H - .1, -2.1, .2), 16, 1.8, .14, "bread", 3)
    for k in range(5):
        bubble_heart(536 + k * 3, 558, H - 1.9 + k * .95, -1.0, 1.9 + .9 * (k % 2), .8)
    # 8 and 9: huge
    X = MIRROR
    for k, t in enumerate(("YES", "NO", "YES")):
        bubble(560 + k * 8, 568 + k * 8, X + (-.75 if k % 2 == 0 else 1.15), -2.4 if k % 2 == 0 else -.1, 2.62 if k % 2 == 0 else 2.75, t, .07, "navy" if k % 2 == 0 else "red")
    dust(584, (X + 1.15, .2, 1.6), 20, 1.8, .14, "star", 3)
    X = CITY
    toy_cars(X, ((-.28, .02, .012, 9), (.26, .02, -.010, 9)), 590, 678, .13, 3)
    for k in range(3):                                                                       # the news is here
        h = node((0, 0, 0))
        body = build_boxes("Passing_heli", [((0, 0, 0), (.50, .24, .24), ("red", "petal", "kidtop")[k], .06, None), ((.40, 0, .05), (.40, .07, .07), ("red", "petal", "kidtop")[k], .02, None), ((-.18, -.02, .03), (.16, .25, .14), "glassd", .03, None)])
        rot = build_boxes("Passing_rotor", [((0, 0, .17), (.90, .07, .02), "white", .005, None), ((0, 0, .175), (.07, .90, .02), "white", .005, None)])
        for o in (body, rot):
            o.parent = h
            show(o, 590, 678)
        keys(rot, "rotation_euler", 2, [(590, 0, L), (678, 90, C)])
        keyvec(h, "location", [(f, (X - .55 + (1.5 + .25 * k) * math.cos(f * .045 + k * 2.1), -2.5 + .9 * math.sin(f * .045 + k * 2.1), 2.0 + .42 * k), L) for f in range(590, 682, 4)])
        keys(h, "rotation_euler", 2, [(f, f * .045 + k * 2.1 - 1.57, L) for f in range(590, 682, 4)])
    for k in range(9):                                                                       # clouds, at knee height
        o = build_boxes("Passing_cloud", [((0, 0, 0), (.70, .34, .16), "cloud", .06, None), ((.1, 0, .1), (.40, .28, .16), "cloud", .06, None)])
        x, y, z = X - 3.4 + k * .95, (.9, -.7, 2.2)[k % 3], .95 + .25 * (k % 4)
        keyvec(o, "location", [(590, (x, y, z), L), (678, (x + .7, y, z), C)])
        show(o, 590, 678)
    for k in range(4):
        dust(596 + k, (X - .75, -2.9, .15), 10, 2.0, .11, ("white", "path")[k % 2], k)
    yell(601, 621, X - .75, -2.7, 1.95, 1.1)
    big_mouth(milo, 599, 622)
    for f in (658, 663, 668):
        poof(f + 2, X - .75, -2.7, .7)
    # 10: sorry
    X = PROMENADE
    bubble(682, 704, X - .55, -2.9, 1.55, "SORRY", .055, "navy")
    for f in (700, 706):
        poof(f + 2, X - .9, -3.0)
    for k in range(7):
        bubble_heart(711 + k * 3, 744, X + .1 + .5 * math.sin(k * 2.2), -2.8, 1.6, .7, 1.6)
    for k in range(7):
        f = 760 + k * 3
        s_ = 1 if k % 2 else -1
        o = build_boxes("Drop_steam", [((0, 0, 0), (.16, .12, .14), "white", .04, None)])
        keyvec(o, "location", [(f, (X + 1.05 + s_ * .28, -2.5, 1.72), "QUART"), (f + 11, (X + 1.05 + s_ * 1.0, -2.4, 2.2), C)])
        show(o, f, min(f + 11, 780))
    build_extra_props(cast)
    follow_sign(1410, END, PROMENADE - .35, -3.05, 3.05)


def node(at):
    o = bpy.data.objects.new("Root_prop", None)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    return o


def bubble_heart(f, f1, x, y, z, s=1.0, rise=.5):
    if f >= f1:
        return
    hrt = ("oo.oo", "ooooo", "ooooo", ".ooo.", "..o..")
    o = bpy.data.objects.new("Drop_heart", mesh("Heart", [(((i - 2) * .08, 0, (2 - j) * .08), (.082, .07, .082), "petalr", .004, None) for j, row in enumerate(hrt) for i, on in enumerate(row) if on == "o"]))
    bpy.context.scene.collection.objects.link(o)
    keyvec(o, "location", [(f, (x, y, z), "SINE"), (f + 22, (x, y, z + rise), "CONSTANT")])
    grow(o, [(f, .1, "BACK"), (f + 5, s, "CONSTANT")])
    show(o, f, min(f + 22, f1))


def build_extra_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo, jax, law, mayor, boss = (cast[n] for n in ("milo", "jax", "law", "mayor", "boss"))
    # an item
    X = SHOP
    scr = [((0, 0, 0), (1.42, .05, 1.5), "red", .02, None)] + sign("UNEXPECTED", 0, -.05, .42, .030, "white") + sign("ITEM", 0, -.05, -.05, .075, "spark") + sign("HELP", 0, -.05, -.50, .045, "white")
    o = build_boxes("Checkout_screen", scr)
    o.location = (X + 1.45, -.9, 2.55)
    o.scale = (1.35,) * 3
    grow(o, [(800, .1, "BACK"), (806, 1.35, "SINE")] + [(f, v, "SINE") for f, v in beat(812, 876, 6, 1.28, 1.38)])
    show(o, 800, 876)
    o = build_boxes("Beam", [((0, 0, 0), (9, .05, .05), "litred", .01, None)])
    keyvec(o, "location", [(780, (X, -3.9, .05), "SINE"), (790, (X, -1.0, .05), "SINE"), (800, (X, -3.9, .05), C)])
    show(o, 780, 800)
    for f in range(800, 874, 10):                                                            # beep
        o = build_boxes("Siren", [((0, 0, 0), (.66, .66, .46), "litred", .10, None)])
        o.location = (X + 2.6, 1.0, 4.65)
        show(o, f, min(f + 5, 876))
    bar = [((0, 0, 0), (.44, .03, .30), "white", .01, None)] + [((-.17 + k * .045, -.02, .02), (.022 if k % 3 else .034, .02, .20), "black", .002, None) for k in range(8)]
    hold(build_boxes("Tag_price", held(bar)), milo, "Torso", (0, .42, .135), (0, 0, 0), 780, 876)
    o = build_boxes("Loaf", [((0, 0, .55), (1.5, .95, 1.1), "bread", .30, None)])
    keyvec(o, "location", [(824, (X + 1.5, -1.9, 7), Q), (832, (X + 1.5, -1.9, -.1), "SINE"), (835, (X + 1.5, -1.9, .12), "SINE"), (838, (X + 1.5, -1.9, 0), C)])
    show(o, 824, 876)
    dust(832, (X + 1.5, -2.2, .1), 16, 2.0, .18, "white", 2)
    yell(859, 873, X - .85, -2.9, 1.95, 1.1)
    big_mouth(milo, 857, 874)
    # a good listener
    X = LOUNGE
    sc = 6.2
    o = build_boxes("Dog", [q for q in critter(*PETS["dog1"], dog=True)])
    o.scale = (sc,) * 3
    o.location = (X + 1.9, 3.4, 0)
    keys(o, "rotation_euler", 2, [(876, -.22, C)])
    keys(o, "rotation_euler", 1, [(876, 0, C), (908, 0, "BACK"), (918, .16, "SINE"), (940, .16, "BACK"), (950, -.10, C)])
    keys(o, "scale", 2, [(f, v, "SINE") for f, v in beat(876, 974, 12, sc, sc * 1.015)])
    show(o, 876, 972)
    for k, t in enumerate(("FACTS", "LOGIC")):
        bubble(878 + k * 14, 892 + k * 14, X - .75, -2.9, 2.65, t, .055, "navy")
    bubble(922, 944, X + .25, -1.2, 4.0, "...".replace(".", "."), .12, "navy")
    for f in (952, 958):
        poof(f + 2, X - .95, -3.0)
    # two birds, one fry
    X = BENCH
    o = build_boxes("Pigeon", pigeon())
    pts = [(972, (X + 1.5, -2.3, 0), C)]
    for f in range(974, 1038, 8):
        pts += [(f, (X + 1.36, -2.3, 0), "SINE"), (f + 4, (X + 1.06, -2.3, 0), "SINE")]
    keyvec(o, "location", pts + [(1040, (X + 1.2, -2.3, 0), "SINE"), (1046, (X + 1.25, -2.2, 0), C)])
    keys(o, "rotation_euler", 2, [(972, -1.25, C), (1038, -1.25, "SINE"), (1046, -.55, C)])
    keys(o, "rotation_euler", 1, [(1046, 0, "SINE")] + [(f, v, "SINE") for f, v in beat(1048, 1074, 5, -.04, .07)])
    show(o, 972, 1074)
    fry = build_boxes("Fry", [((0, 0, 0), (1.72, .17, .17), "petal", .03, None), ((-.84, 0, 0), (.06, .175, .175), "bread", .02, None), ((.84, 0, 0), (.06, .175, .175), "bread", .02, None)])
    fp = []
    for f in range(974, 1038, 8):
        fp += [(f, (X + .00, -2.95, 1.36), "SINE"), (f + 4, (X - .26, -2.95, 1.36), "SINE")]
    keyvec(fry, "location", [(972, (X + .0, -2.95, 1.36), C)] + fp + [(1040, (X + .05, -2.9, 1.36), "QUAD"), (1046, (X + .15, -2.9, .09), C)])
    show(fry, 972, 1074)
    gl = [((s_ * .17, -.86, 1.60), (.27, .04, .24), "black", .03, None) for s_ in (-1, 1)] + [((s_ * .17, -.875, 1.60), (.19, .04, .16), "tear", .02, None) for s_ in (-1, 1)] + [((0, -.86, 1.62), (.10, .04, .05), "black", .01, None)]
    g = build_boxes("Pigeon_glasses", gl)
    g.parent = o
    keys(g, "location", 2, [(1046, 1.2, "QUART"), (1051, 0, C)])
    show(g, 1046, 1074)
    chart = [((0, .05, 0), (1.7, .08, 1.15), "white", .05, None), ((-.25, .05, -.64), (.18, .08, .16), "white", .02, None)] + [((-.54 + k * .27, 0, -.38 + h / 2), (.19, .05, h), m, .01, None) for k, (h, m) in enumerate(((.18, "kidtop"), (.34, "lime"), (.50, "petal"), (.66, "carrot"), (.82, "red")))]
    b = build_boxes("Bubble_chart", chart)
    b.location = (X + 1.05, -2.2, 2.75)
    grow(b, [(1048, .1, "BACK"), (1054, 1, C)])
    show(b, 1048, 1074)
    for k in range(6):
        drops(("eleph", "white"), 3, 984 + k * 9, 0, (X + 1.2, -2.5, 1.2), (X + 1.3, -2.7, .05), (.12, .04, .20), (.9, .4, 0), .8, k, 12, None, 1074)
    yell(1024, 1040, X - 1.05, -2.8, 1.95, 1.1)
    big_mouth(milo, 1022, 1041)
    # the best lawyer in town, by volume
    X = LAWDESK
    o = build_boxes("Lawyer_eraser", [((0, 0, .22), (1.3, .9, .44), "petalr", .06, None), ((0, -.46, .22), (.9, .02, .28), "white", .01, None)] + sign("LAW", 0, -.49, .22, .042, "navy"))
    o.location = (X + .95, -2.5, 0)
    show(o, 1074, 1164)
    hold(build_boxes("Mic_case", [((0, -.80, .02), (.16, .40, .52), "oak", .04, None), ((0, -.66, .02), (.05, .10, .22), "gold", .01, None)]), law, "Arm.L", (0, 0, 0), (0, 0, 0), 1074, 1164)
    bubble(1080, 1104, X + .85, -2.4, 2.35, "I WIN", .058, "green")
    for f in (1134, 1141):
        poof(f + 2, X + .95, -2.5, .8)
    bubble(1146, 1164, X + .85, -2.4, 1.35, "OOPS", .045, "red")
    # have you seen the neighbours
    X = HALLWAY
    hold(build_boxes("Mic_lens", [((0, -.74, .05), (.08, .40, .08), "oak", .02, None)] + [((math.cos(k * math.pi / 5) * .24, -1.14 + math.sin(k * math.pi / 5) * .24, .05), (.14, .14, .08), "gold", .02, None) for k in range(10)]), jax, "Arm.L", (0, 0, 0), (0, 0, 0), 1164, 1266)
    r = random.Random(8)
    for k in range(13):
        f = 1168 + k * 7
        x = X + .30 + (.26 if k % 2 else -.26) + r.uniform(-.06, .06)
        bubble(f, min(f + 11, 1266), x, -2.75, .36 + .10 * (k % 3), "NO" if k % 2 else "YES", .030, "white", "red" if k % 2 else "green")
    for k, m in enumerate(("petalr", "roof_green")):                                          # there they are
        o = build_boxes("Drop_tiny", [((0, 0, .03), (.045, .035, .06), "roof_blue", .005, None), ((0, 0, .08), (.055, .04, .05), m, .005, None), ((0, 0, .125), (.05, .05, .05), "wax", .005, None), ((0, .004, .155), (.055, .055, .02), "horsed", .004, None)])
        keyvec(o, "location", [(f, (X + .30 + (k * 2 - 1) * .13, -2.75, v), "SINE") for f, v in beat(1164 + k * 2, 1268, 4, 0, .05)])
        show(o, 1164, 1266)
    # a splash of mayor
    X = MUG
    ring = [((math.cos(k * math.pi / 8) * .62, math.sin(k * math.pi / 8) * .56, 0), (.34, .32, .26), ("petalr", "white")[k % 2], .09, None) for k in range(16)]
    o = build_boxes("Mic_ring", ring)
    pts = [(f, (X + 1.3 - .05 * i, -.4, 2.22 + (.05 if i % 2 else -.03)), "SINE") for i, f in enumerate(range(1266, 1322, 5))]
    keyvec(o, "location", pts)
    show(o, 1266, 1320)
    for k in range(7):
        drops(("horsed", "horse", "white"), 7, 1266 + k * 7, 0, (X + 1.1, -.9, 2.1), (X + .9, -1.2, 2.0), (.13, .11, .12), (1.0, .5, 0), .7, k, 10, None, 1320)
    for k in range(12):
        f = 1254 + k * 5
        o = build_boxes("Passing_steam", [((0, 0, 0), (.34, .2, .26), "white", .08, None)])
        x = X - .4 + (k * 7 % 5) * .55
        keyvec(o, "location", [(f, (x, .9, 2.0), L), (f + 26, (x + .2, .9, 4.6), C)])
        grow(o, [(f, 1, L), (f + 26, .2, C)])
        show(o, max(f, 1266), min(f + 26, 1320))
    # extra cheese
    X = PIZZA
    for x, y, m, s_, n in ((-.85, -2.4, "carrot", 1, 0), (1.45, -1.0, "kidtop", 1, 1), (-2.5, .2, "petal", 1, 2)):
        b = [((0, -.62, .36), (1.24, .80, .46), m, .10, None), ((0, .62, .36), (1.24, .70, .46), m, .10, None)] + [((q * .55, 0, .36), (.16, 1.0, .46), m, .05, None) for q in (-1, 1)]
        b += [((q * .40, -1.03, .44), (.26, .06, .20), "headlight", .04, None) for q in (-1, 1)] + [((0, -1.05, .24), (1.2, .10, .12), "metal", .03, None), ((0, -1.04, .42), (.34, .05, .12), "black", .01, None)] + [((q * .58, y_, .20), (.20, .44, .42), "black", .10, None) for q in (-1, 1) for y_ in (-.6, .6)]
        o = build_boxes("Car_small", b)
        o.location = (X + x, y, .16)
        keys(o, "rotation_euler", 1, [(f, v, "SINE") for f, v in beat(1320 + n, 1412, 3, -.012, .012)])
        show(o, 1320, 1410)
    toy_cars(X, ((3.4, .2, .012, 7), (6.6, .2, -.014, 8), (2.0, .2, -.008, 6)), 1320, 1410, .30, 5)
    for f in (1369, 1378):
        bubble(f, f + 8, X - .55 + (.3 if f > 1370 else 0), -2.5, 2.75, "BEEP", .065, "red", "petal")
    for k in range(3):
        bubble(1374 + k * 9, 1383 + k * 9, X + (1.5 if k % 2 == 0 else -2.1), -.6, 2.75, "BEEP", .05, "navy")
    yell(1388, 1406, X - .85, -2.4, 2.15, 1.1)
    big_mouth(milo, 1386, 1407)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (PROMENADE, TRUCK, MATCHBOX, FORUM, DOLLS, MIRROR, CITY, SHOP, LOUNGE, BENCH, LAWDESK, HALLWAY, MUG, PIZZA)]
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
    # 1 down he goes / from down there
    V(0, (PROMENADE + .10, -2.6, 1.75), 6.3, -8, .2, to=5.9, who=("milo@0-4",), fs=16),
    V(30, (PROMENADE - .05, -2.8, 1.25), 5.4, 10, -.55, to=5.0, focus="girl", who=("girl",), fs=14),
    # 2 he said it / she heard it / why
    V(66, (PROMENADE + .05, -2.6, 1.95), 6.5, 6, .1, to=6.2, who=("milo",), fs=14),
    V(88, (PROMENADE + .65, -2.5, 1.85), 5.2, -8, -.1, to=4.5, focus="girl", who=("girl",), fs=10),
    V(109, (PROMENADE - .50, -2.7, 1.60), 5.7, 4, -.2, to=4.8, snap=(110, 113), who=("milo@111-116",), fs=12, shake=((111, 133, .15),)),
    # 3 a debate / no you
    V(138, (TRUCK + .05, -2.4, 1.50), 6.0, -8, .2, to=5.5, who=("milo", "kid"), fs=14),
    V(180, (TRUCK + .02, -2.7, 1.25), 5.3, 8, -.1, to=4.6, focus="kid", who=("kid",), fs=12),
    # 4 home / this is kevin / the dishes
    V(210, (0, 0, 0), 1, fs=14, fly=[(210, (MATCHBOX - .9, .2, 1.5), 4.8, -12, .2), (244, (MATCHBOX - .3, .0, 1.9), 8.2, -2, .9), (256, (MATCHBOX - .3, .0, 1.9), 8.4, -2, .9)], who=("milo",)),
    V(256, (MATCHBOX + .08, -2.3, 1.65), 6.6, 8, .1, to=6.2, who=("milo",), fs=14),
    V(281, (MATCHBOX - .35, -2.6, 1.85), 6.0, 4, -.2, to=5.1, snap=(282, 285), who=("milo",), fs=12, shake=((283, 309, .15),)),
    # 5 a small voice / everybody thinks
    V(312, (FORUM + .25, -2.7, .85), 4.4, 0, .1, to=4.2, who=("milo",), fs=12),
    V(342, (FORUM + .30, -.8, 2.05), 9.0, -8, .1, to=8.2, focus=(FORUM, -1, 1.5), fs=18, who=("jax", "boss")),
    # 6 yes / no / oh
    V(390, (FORUM - .75, -1.3, 1.95), 7.0, 8, -.1, to=6.6, focus="jax", who=("jax",), fs=14, shake=((391, 411, .12),)),
    V(411, (FORUM + 1.15, -1.3, 1.95), 7.0, -8, -.1, to=6.6, focus="boss", who=("boss",), fs=14, shake=((412, 433, .12),)),
    V(434, (FORUM + .30, -1.2, 1.60), 8.4, 2, .6, to=7.6, focus=(FORUM, -1.5, .8), fs=18),
    # 7 a nice house / oh it is that kind of house
    V(468, (0, 0, 0), 1, fs=18, focus=(DOLLS, -.4, 1.2), fly=[(468, (DOLLS - 1.1, -.5, 1.45), 4.6, -6, .1), (480, (DOLLS - 1.0, -.5, 1.5), 4.8, -5, .1), (500, (DOLLS + .25, .6, 5.0), 13.6, 4, .0), (557, (DOLLS + .25, .6, 5.0), 12.8, 8, .2)], who=("milo@468-480",)),
    # 8 me against me / huge
    V(558, (MIRROR + .15, -1.8, 1.95), 6.6, -8, .1, to=6.1, who=("milo", "twin"), fs=16),
    V(590, (CITY - .15, -2.4, 1.50), 6.6, 8, -.5, to=5.7, snap=(597, 601), fs=14, who=("milo@599-622",), shake=((599, 621, .14),)),
    # 9 wait
    V(624, (CITY - .35, -2.6, 1.60), 5.8, -6, -.2, to=4.9, who=("milo@624-656",), fs=12),
    # 10 sorry / back / again
    V(678, (PROMENADE + .10, -2.6, 1.50), 5.6, -8, .2, to=5.3, who=("girl",), fs=14),
    V(706, (PROMENADE + .05, -2.6, 1.85), 6.2, 6, .0, to=5.9, who=("milo@712-740",), fs=14),
    V(742, (PROMENADE - .25, -2.8, 1.80), 5.2, -4, -.1, to=4.8, who=("milo",), fs=12),
    V(762, (PROMENADE + .10, -2.6, 1.75), 6.6, -8, .2, to=6.3, who=("milo",), fs=16),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(780, (SHOP + .20, -1.8, 2.05), 7.8, -8, .5, to=7.3, who=("milo",), fs=16),
    V(824, (SHOP + .20, -2.2, 1.95), 6.6, 8, .0, to=6.2, who=("milo",), fs=14, shake=((832, 840, .2),)),
    V(855, (SHOP - .40, -2.6, 1.95), 5.9, 4, -.3, to=4.9, snap=(856, 859), who=("milo",), fs=12, shake=((857, 873, .15),)),
    V(876, (LOUNGE + .10, -1.5, 2.45), 7.8, -6, -.4, to=7.3, who=("milo",), fs=22),
    V(908, (LOUNGE + .95, .0, 3.15), 7.8, 6, -.3, to=6.9, focus=(LOUNGE + 1.9, .4, 3.2), fs=18),
    V(934, (LOUNGE - .05, -2.0, 2.00), 6.4, -4, -.2, to=6.0, who=("milo@934-952",), fs=18),
    V(972, (BENCH - .02, -2.5, 1.60), 6.6, -8, .0, to=6.3, who=("milo",), fs=14),
    V(1004, (BENCH + .10, -2.5, 1.60), 6.3, 10, .7, to=6.0, who=("milo",), fs=14),
    V(1020, (BENCH - .30, -2.7, 1.85), 5.9, 4, -.3, to=5.2, snap=(1021, 1024), who=("milo",), fs=12, shake=((1022, 1040, .15),)),
    V(1044, (BENCH + .20, -2.3, 1.90), 6.5, -6, .0, to=6.1, who=("milo",), fs=14),
    V(1074, (LAWDESK + .10, -2.3, 1.75), 6.3, 8, .1, to=5.9, who=("milo", "law"), fs=14),
    V(1104, (LAWDESK - .40, -2.6, 1.70), 5.0, -6, .0, to=4.7, who=("milo",), fs=12),
    V(1126, (LAWDESK + .08, -2.5, 1.45), 5.8, 6, .2, to=5.5, who=("milo",), fs=14),
    V(1164, (HALLWAY + .05, -2.0, 1.70), 6.8, -6, .3, to=6.4, who=("milo",), fs=16),
    V(1190, (HALLWAY + .30, -2.72, .42), 2.5, 4, .25, to=2.1, focus=(HALLWAY + .30, -2.75, .2), fs=8),
    V(1218, (HALLWAY + .10, -2.2, 1.60), 6.4, 8, .0, to=5.8, who=("milo",), fs=14),
    V(1266, (0, 0, 0), 1, fs=16, focus=(MUG + .5, -.9, 1.9), who=("milo@1290-1318",), fly=[(1266, (MUG + .9, -.5, 2.35), 5.6, 12, 1.1), (1290, (MUG + .15, -1.2, 2.20), 7.4, -4, 1.3), (1319, (MUG + .05, -1.4, 2.1), 7.0, -6, 1.2)]),
    V(1320, (0, 0, 0), 1, fs=18, focus=(PIZZA, -1.5, 1), who=("milo@1346-1366",), fly=[(1320, (PIZZA + .3, 1.0, .6), 13.5, -14, 8.0), (1346, (PIZZA + .15, -1.4, 1.75), 7.4, -4, .8), (1366, (PIZZA + .10, -1.5, 1.75), 7.0, -3, .6)]),
    V(1367, (PIZZA + .00, -1.8, 1.90), 6.6, 8, .0, to=6.2, who=("milo",), fs=14),
    V(1384, (PIZZA - .40, -2.1, 2.05), 6.0, 2, -.2, to=5.1, snap=(1385, 1388), who=("milo",), fs=12, shake=((1386, 1406, .15),)),
    # both versions: the sign
    V(1410, (PROMENADE - .10, -2.3, 2.25), 8.2, -6, .0, to=7.2, snap=(1413, 1420), who=("milo@1416-1440",), fs=16),
    V(1441, (PROMENADE - .15, -2.4, 2.15), 7.2, 8, -.8, to=6.7, who=("milo",), fs=16),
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
                if hit and not ob.hide_render and (loc - mid).length > .5 * rig.pose.bones["Head"].matrix.to_scale()[0] and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Drop", "Bubble", "Passing", "Donut", "Headphones", "Mic", "Smoke", "Heart")):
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
    mp4_settings(sc, out / "in_this_town_lose_an_argument.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_lose_an_argument_{args.version}.mp4"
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
    build_particles()
    build_cameras(cast)
    setup_render(args, out)
    sc = bpy.context.scene
    sc.frame_set(args.start)
    if args.save_blend:
        out.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_lose_an_argument.blend"))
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
    spans = SHORTS if args.version == "shorts" and not args.part else ((args.start, args.end + 1),)
    for a, b in spans:
        sc.frame_start, sc.frame_end = a, b - 1
        bpy.ops.render.render(animation=True)
    frames = [folder / f"f_{f:04d}.png" for a, b in spans for f in range(a, b)]
    missing = [f.name for f in frames if not f.exists() or not f.stat().st_size]
    if missing:
        print(f"{len(missing)} frames are not finished yet (first: {missing[0]}). Run the same command again.")
        return
    if args.part:
        print("Part rendered. Run without --start and --end to make the MP4.")
        return
    order = SHORTS if args.version == "shorts" else TIKTOK
    encode(args, out, [folder / f"f_{f:04d}.png" for a, b in order for f in range(a, b)])


if __name__ == "__main__":
    main()
