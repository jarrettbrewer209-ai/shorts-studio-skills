"""In This Town: "You have to watch an ad first" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, 15 places in one city).

One script, two videos: 32 s for YouTube Shorts and 62 s for TikTok (the same story with more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_watch_an_ad.py -- --version tiktok --out renders
    blender -b -P in_this_town_watch_an_ad.py -- --version shorts --out renders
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
    00.00-02.05  In this town, you have to watch an ad first.
    02.30-05.30  My parachute had two of them. SKIP! SKIP THE AD!
    05.55-09.55  * I landed in a wedding, but they were stuck on an ad too. JUST KISS ALREADY!
    09.80-12.80  The ambulance came fast, but first it had to sing a song about soup.
    13.05-16.05  * The doctor said my heart is on the free plan. THE FREE PLAN?
    16.30-19.05  So I went home, and my own front door said thirty more seconds.
    19.30-23.30  * My date said, I love you. Then she said, sponsored by soup. SERIOUSLY?
    23.55-26.55  * Even my dog sat down, rolled over, and told me about the soup.
    26.80-29.05  * I had to sneeze, but it kept loading for an hour.
    29.30-32.55  Jax has premium, so he just walks through walls. I HATE YOU, JAX!
    32.80-35.30  * Grandma never skips, so now she owns nine hundred cans of soup.
    35.55-40.30  * Then the fire truck had a two minute ad. MY HOUSE IS ON FIRE! The firemen sang along.
    40.55-44.30  * Now I live in a cardboard box, and even the box has ads. OH COME ON!
    44.55-47.05  So I climbed up to the big screen, and I pulled the plug.
    47.30-50.30  No more ads. For five whole seconds, it was beautiful.
    50.55-52.80  Then a skip button showed up, right next to my face.
    53.05-55.55  I'm a soup commercial? DON'T YOU DARE SKIP ME!
    55.80-58.30  Make sure to follow to stay up to date.
    58.55-61.55  Okay, back to my day. I bought a new parachute.

VOICEOVER, SHORTS
    00.00-02.05  In this town, you have to watch an ad first.
    02.30-05.30  My parachute had two of them. SKIP! SKIP THE AD!
    05.55-08.55  The ambulance came fast, but first it had to sing a song about soup.
    08.80-11.55  So I went home, and my own front door said thirty more seconds.
    11.80-15.05  Jax has premium, so he just walks through walls. I HATE YOU, JAX!
    15.30-17.80  So I climbed up to the big screen, and I pulled the plug.
    18.05-21.05  No more ads. For five whole seconds, it was beautiful.
    21.30-23.55  Then a skip button showed up, right next to my face.
    23.80-26.30  I'm a soup commercial? DON'T YOU DARE SKIP ME!
    26.55-29.05  Make sure to follow to stay up to date.
    29.30-32.30  Okay, back to my day. I bought a new parachute.
  The last shot ends the way the first one starts: he is falling, and the parachute has something to show him first. The soup is made up.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 714, 1482         # 0..713 and 1416..1481 (the follow sign) are the Shorts version, the rest are the extra TikTok scenes
TIKTOK = ((0, 132), (714, 816), (132, 210), (816, 894), (210, 282), (894, 1134), (282, 366), (1134, 1416), (366, 636), (1416, 1482), (636, 714))     # 62 s
SHORTS = ((0, 636), (1416, 1482), (636, 714))    # 32 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_watch_an_ad.py", description="Build and render the short.")
    p.add_argument("--out", default="renders", help="output folder (default: ./renders)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples per pixel (default 96)")
    p.add_argument("--scale", type=int, default=100, help="resolution in percent of 1080x1920 (default 100)")
    p.add_argument("--preview", type=int, nargs="+", metavar="FRAME", help="render only these stills")
    p.add_argument("--version", choices=("tiktok", "shorts"), default="tiktok", help="62 s for TikTok or 32 s for YouTube Shorts (default tiktok)")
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
    for name, c in (("petalr", "ee6f86"), ("horse", "a5652f"), ("horsed", "6f401e"), ("mane", "2e1a12"), ("muzzle", "d8ad84"), ("eleph", "99a2b4"), ("elephd", "7a8398"), ("noodle", "f0d58a"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
SKY, ALTAR, AVENUE, CLINIC, PORCH, BISTRO, PARK, BOOKS, ALLEY, KITCHEN, BURNING, CORNER, TOWER, SCREENS, PLANE = -840, -720, -600, -480, -360, -240, -120, 0, 120, 240, 360, 480, 600, 720, 840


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


def shops(X, y, n=3, shift=0):
    """A row of little shops behind a pavement."""
    b = [((X, y - 1.4, .08), (n * 9.6, 3.0, .16), "concrete", .02, None)]
    for k in range(-n, n + 1):
        x, m, a = X + k * 4.6, ("creamstone", "bluestone", "rose", "brickred")[(k + shift) % 4], ("roof_green", "yellow", "lilac", "red", "kidtop")[(k + shift) % 5]
        b += [((x, y + 1.6, 2.9), (4.5, 3, 5.8), m, .03, None), ((x - .7, y + .06, 1.45), (2.4, .1, 1.7), "glass", .02, "fit"), ((x + 1.45, y + .06, 1.2), (1.0, .1, 2.2), a, .03, None), ((x, y - .3, 2.75), (4.2, .9, .16), a, .04, None), ((x, y - .72, 2.6), (4.2, .08, .34), "white", .03, None)]
        b += [((x + q, y + .06, 4.4), (1.1, .1, 1.3), "glass", .02, "fit") for q in (-1.2, 1.2)]
    return b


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


def house(X, y, wall, roof, w=8.0, h=4.6):
    b = [((X, y, h / 2), (w, 4, h), wall, .04, None)] + [((X, y, h + .25 + k * .5), (w + .9 - k * 1.6, 4.6 - k * .3, .52), roof, .05, None) for k in range(4)]
    return b + [((X + .2, y - 2.05, 1.25), (1.3, .12, 2.5), "oak", .03, None)] + window(X - 2.3, y - 2.02, 2.3, 1.6, 1.6) + window(X + 2.6, y - 2.02, 2.3, 1.6, 1.6)


def build_sets():
    r = random.Random(43)
    p = []
    # --- a wedding in the park
    X = ALTAR
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X + .6, -1.5, -.02), (2.6, 12, .08), "red", .02, None)] + flowers(X, r, 60, -7, 8, 1.8, 6)
    p += [((X + .9 + s * 1.5, .9, 1.7), (.30, .30, 3.4), "white", .05, None) for s in (-1, 1)] + [((X + .9, .9, 3.4), (3.6, .36, .34), "white", .05, None)] + [((X + .9 + r.uniform(-1.8, 1.8), .78 + r.uniform(-.1, .1), 3.5 + r.uniform(-.25, .25)), (.28, .28, .28), r.choice(("petalr", "white", "leaves_pink", "leaves")), .05, None) for _ in range(34)]
    p += [((X + .9 + s * 1.5 + r.uniform(-.2, .2), .76, r.uniform(.3, 3.3)), (.24, .24, .24), r.choice(("petalr", "white", "leaves")), .05, None) for s in (-1, 1) for _ in range(12)]
    tree(p, X - 6.6, 5.4, r, "leaves_pink", 1.5)
    tree(p, X + 8.4, 5.4, r, "leaves_pink", 1.5)
    tree(p, X - 2.8, 9.0, r, "leaves", 1.4)
    # --- an avenue
    X = AVENUE
    p += [((X, -4.0, -.1), (90, 14, .2), "asphalt", .01, None), ((X, 6.5, .02), (90, 7, .24), "concrete", .02, None)] + shops(X, 11, 4, 3) + [((X - 20 + k * 2.6, -3.4, .01), (1.3, .18, .02), "white", .003, None) for k in range(17)] + lamp(X - 4.4, 3.8) + lamp(X + 7.2, 3.8)
    # --- the clinic
    X = CLINIC
    p += room(X, "tile", "mint", 1.6) + window(X - 2.2, 1.36, 3.7, 1.9, 2.0) + [((X + 2.9, 1.1, 1.1), (1.4, .8, 2.2), "white", .05, None), ((X + 2.9, .68, 1.5), (1.2, .05, 1.1), "glass", .02, "fit"), ((X, 1.34, 1.3), (14, .06, .22), "kidtop", .01, None)]
    # --- his front door
    X = PORCH
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X + .5, -4.2, -.02), (2.4, 9.0, .08), "stone", .02, None), ((X + .6, .4, .10), (5.4, 2.2, .24), "oak", .03, None)] + house(X + .6, 3.2, "bluestone", "roof_red", 9.0, 4.8) + flowers(X, r, 30, -5.5, -2.2, -1.2, .9) + flowers(X, r, 24, 3.4, 6, -1.2, .9)
    p += [((X + .6 + s * 2.5, -.5, 1.7), (.22, .22, 3.3), "white", .03, None) for s in (-1, 1)] + [((X + .6, .2, 3.35), (5.8, 2.0, .22), "white", .05, None)]
    tree(p, X - 6.8, 4.0, r, "leaves", 1.5)
    # --- dinner for two
    X = BISTRO
    p += room(X, "brickred", "oak", 2.0) + window(X - 2.3, 1.76, 3.6, 2.0, 2.3) + window(X + 2.7, 1.76, 3.6, 2.0, 2.3) + [((X + .2, 1.74, 3.9), (1.3, .08, 1.0), "gold", .04, None), ((X + .2, 1.69, 3.9), (1.1, .04, .8), "petalr", .01, None)]
    p += [((X - 4 + k * .9, 1.2, 5.4 - .3 * math.sin((k % 5) * math.pi / 4)), (.16, .16, .2), "lantern", .05, None) for k in range(10)] + [((X - 3.6, .9, .6), (.8, .8, 1.2), "white", .06, None)]
    tree(p, X - 3.6, .9, r, "leaves", .8)
    # --- the dog park
    X = PARK
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X - 1, 2.6, -.03), (60, 2.2, .1), "sand", .02, None)] + flowers(X, r, 50, -8, 9, 4.2, 8)
    p += [((X + 3.6, 1.0, .55), (2.6, .7, .14), "oak", .03, None), ((X + 3.6, 1.35, 1.0), (2.6, .12, .6), "oak", .03, None)] + [((X + 3.6 + s * 1.0, 1.0, .25), (.14, .6, .5), "metalb", .02, None) for s in (-1, 1)] + [((X - 4.4, 1.4, .5), (.6, .6, 1.0), "roof_green", .06, None)]
    tree(p, X - 5.8, 5.4, r, "leaves", 1.6)
    tree(p, X + 6.4, 6.4, r, "leaves_pink", 1.6)
    # --- the library
    X = BOOKS
    p += room(X, "spruce", "roof_green", 2.0)
    for k in range(4):
        x = X - 4.2 + k * 2.8
        p += [((x + s * 1.3, 1.5, 2.6), (.14, .7, 5.2), "oak", .02, None) for s in (-1, 1)]
        for j in range(5):
            p += [((x, 1.5, .1 + j * 1.1), (2.6, .7, .10), "oak", .02, None)] + [((x - 1.05 + i * .24, 1.35, .15 + j * 1.1 + h / 2), (.19, .44, h), r.choice(("red", "roof_blue", "petal", "green", "lilac", "white", "carrot")), .01, None) for i in range(10) for h in (r.uniform(.6, .88),) if r.random() < .93]
    # --- the alley
    X = ALLEY
    p += [((X, 0, -.1), (30, 30, .2), "cobble", .01, None), ((X - 5.4, 3, 6), (.4, 20, 12), "creamstone", .02, None), ((X + 6.4, 3, 6), (.4, 20, 12), "bluestone", .02, None), ((X - 3.9, 1.0, .7), (1.4, 1.0, 1.4), "roof_green", .05, None), ((X - 3.9, .95, 1.46), (1.5, 1.1, .16), "green", .04, None)]
    p += [((X + .3, 1.0, 1.75), (6.4, .5, 3.5), "brickred", .03, None), ((X + .3, 1.0, 3.58), (6.7, .7, .2), "white", .04, None)]
    # --- grandma's kitchen
    X = KITCHEN
    p += room(X, "petal", "checkb", 2.0) + window(X + .3, 1.76, 4.2, 2.2, 1.9)
    # --- the house that is on fire
    X = BURNING
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, -5.2, -.03), (90, 7.6, .12), "asphalt", .02, None), ((X, -1.2, .0), (90, .5, .2), "stone", .03, None)] + house(X - 2.0, 3.6, "bluestone", "roof_red", 6.6, 4.6)
    tree(p, X - 8.6, 4.6, r, "leaves", 1.5)
    tree(p, X + 9.6, 5.0, r, "leaves", 1.5)
    # --- a corner to live on
    X = CORNER
    p += [((X, 0, -.1), (80, 24, .2), "concrete", .02, None), ((X, 3.0, 3.4), (26, .6, 6.8), "rose", .03, None), ((X, 2.66, .4), (26, .14, .8), "stone", .03, None)] + [q for k in range(-3, 4) for q in window(X + k * 3.3 + .6, 2.66, 3.7, 1.7, 2.1)]
    p += [((X + 3.2, 1.6, .7), (.9, .9, 1.4), "metal", .05, None), ((X + 3.2, 1.6, 1.46), (1.0, 1.0, .14), "metalb", .05, None), ((X - 3.4, 1.4, .36), (.9, .8, .72), "black", .2, None), ((X - 2.9, 1.0, .26), (.7, .6, .52), "black", .18, None)] + lamp(X + 4.8, .6)
    # --- the top of the tower with the big screen
    X = TOWER
    p += [((X, .5, -.1), (18, 12, .2), "concrete", .01, None), ((X, 6.2, .5), (18, .5, 1.0), "stone", .03, None)] + [((X + .9 + s * 3.5, 2.6, 3.4), (.3, .5, 7.0), "metalb", .03, None) for s in (-1, 1)] + [((X - 2.9 + s * .3, 2.2, 3.0), (.08, .08, 6.0), "metal", .01, None) for s in (-1, 1)] + [((X - 2.9, 2.2, .4 + k * .5), (.6, .07, .07), "metal", .01, None) for k in range(12)]
    p += [((X + 2.1, -.2, .6), (1.1, .5, 1.2), "metal", .05, None), ((X + 2.1, -.47, .8), (.6, .05, .5), "white", .03, None)]
    # --- the square with all the screens
    X = SCREENS
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None), ((X + .3, -1.8, -.02), (9, 7, .08), "concrete", .02, None)] + lamp(X - 4.6, 3.0) + lamp(X + 5.6, 3.0)
    for k, (x, y, w, h, m) in enumerate(((-7.6, 9, 6, 13, "brickred"), (-.9, 11, 6.4, 15, "creamstone"), (5.8, 9, 6, 12, "bluestone"), (12.6, 11, 6.4, 15, "stone"), (-14.4, 11, 6.4, 14, "rose"))):
        p += [((X + x, y + 2, h / 2), (w, 4, h), m, .03, None), ((X + x, y - .1, h + .2), (w + .4, .6, .4), "white", .05, None), ((X + x, y - .06, 1.3), (w - .8, .12, 2.2), "glass", .02, "fit")]
    for s in (-1, 1):
        p += [((X + .5 + s * 4.9, 1.0, .4), (1.8, 1.8, .8), "white", .06, None)]
        tree(p, X + .5 + s * 4.9, 1.0, r, "leaves_pink" if s > 0 else "leaves", .9)
    # --- the plane
    X = PLANE
    p += [((X, -3, -.1), (12, 8, .2), "metal", .01, None)] + [((X - 4.4, 1.0, 3), (4.4, .3, 6), "white", .03, None), ((X + 4.9, 1.0, 3), (4.4, .3, 6), "white", .03, None), ((X + .25, 1.0, 5.1), (5.0, .3, 2.0), "white", .03, None)] + [((X + .25 + s * 2.4, .84, 2.05), (.22, .2, 4.1), "litred", .03, None) for s in (-1, 1)] + [((X + .25, .84, 4.15), (5.0, .2, .22), "litred", .03, None)]
    p += [((X - 3.6, .6, .6), (1.5, .9, .24), "red", .05, None), ((X - 3.6, .84, 1.2), (1.5, .16, 1.1), "red", .05, None), ((X + 4.0, .6, .6), (1.5, .9, .24), "red", .05, None), ((X + 4.0, .84, 1.2), (1.5, .16, 1.1), "red", .05, None)]
    build_boxes("Sets", p, jitter=.04)
    build_skyline([(AVENUE - 2, 40, 0), (ALTAR + 3, 46, 0), (PORCH - 3, 48, 0), (PARK + 4, 52, 0), (ALLEY + 1, 34, 0), (BURNING + 3, 46, 0), (CORNER + 2, 24, 0), (TOWER - 2, 40, -15), (SCREENS + 4, 46, 2)])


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
    BRIDE = dict(GIRL, hair="a5672f", brow="7a4a20", top="fbf8f1", trim="f2d6dc", legs="fbf8f1", eye="3f6fae")
    GROOM = dict(JAX, hair="1f1a1c", brow="1f1a1c", top="23252f", trim="eef1f4", tie="d8433b", pocket=0, legs="23252f", shoe="111216")
    MEDIC = dict(JAX, hair="a5672f", brow="7a4a20", top="f3efe6", trim="2f9ccf", legs="2f6fb8", shoe="f0ede4")
    DOC = dict(BAKER, toque=0, quiff=1, hair="8d8d98", brow="6d6d78", top="f7f5ef", trim="bcd6e2", frames="1b1d26")
    FIRE = dict(top="d8433b", trim="f2b21c", legs="2f333f", shoe="15161c")
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("grandma", GRANDMA, .88), ("girl", GIRL, .95), ("boss", BOSS, 1.04), ("bride", BRIDE, .95), ("groom", GROOM, 1.02), ("medic", MEDIC, 1), ("doc", DOC, 1.03),
          ("fire1", dict(JAX, **FIRE), 1.02), ("fire2", dict(BOSS, **{**FIRE, "tie": None}), 1.05))}
    milo, jax, grandma, girl, boss, bride, groom, medic, doc, fire1, fire2 = c.values()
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

    def fall(a, f0, f1, x, y, z, **k):
        """Nobody has ever fallen this calmly for this long."""
        place(a, f0, x, y, z, **{**dict(armL=60, armR=60, outL=74, outR=74, legL=24, legR=-24, pitch=14), **scared, **k})
        for i, f in enumerate(range(f0, f1 - 3, 4)):
            q = 1 if i % 2 else -1
            a.to(f, f + 4, "SINE", legL=30 * q, legR=-30 * q, armL=55 + 24 * q, armR=55 - 24 * q, side=8 * q, z=z + .12 * q)

    # 1 | 0-54 | "In this town, you have to watch an ad first."
    X = SKY
    cut(0, milo)
    fall(milo, 0, 54, X - .85, -2.6, 30, yaw=10, turn=26)
    milo.to(30, 33, "QUART", turn=0, **{**flat, "mouth": .3})
    milo.to(44, 47, "QUART", turn=28, **scared)
    # 2 | 54-132 | "My parachute had two of them. SKIP! SKIP THE AD!"
    fall(milo, 54, 132, X - .85, -2.6, 30, yaw=10, turn=30, mouth=.5)
    milo.to(74, 77, "QUART", turn=-34)
    milo.to(84, 87, "QUART", turn=28)
    scream(milo, 96, 127, turn=26)
    # 3 | 132-210 | "The ambulance came fast, but first it had to sing a song about soup."
    X = AVENUE
    cut(132, milo, medic)
    place(milo, 132, X - 1.75, -2.7, .26, 0, roll=-90, armL=20, outL=30, eyes=.5, brow=.9, mouth=.3, mouthw=1.4)
    place(medic, 132, X + .95, -2.3, 0, -8, armR=10, turn=0, **happy)
    medic.to(160, 163, "QUART", armR=112, outR=-34, armL=130, outL=40, lean=-6, nod=-8)
    wave(medic, 164, 208, "mouth", .5, 1.8, 5)
    for i, f in enumerate(range(164, 204, 10)):
        medic.to(f, f + 5, "SINE", side=9, outL=60, tilt=10)
        medic.to(f + 5, f + 10, "SINE", side=-9, outL=20, tilt=-10)
    milo.to(172, 176, eyes=1.5, brow=1.6)
    milo.to(190, 193, **flat)
    # 4 | 210-282 | "So I went home, and my own front door said thirty more seconds."
    X = PORCH
    cut(210, milo)
    place(milo, 210, X - .95, -2.9, 0, 30, turn=20, armL=70, armR=10, eyes=.7, brow=.4, mouth=.2, mouthw=1.6)
    for f in (214, 220, 226):                                                                # knock knock
        milo.to(f, f + 3, "QUART", armL=104)
        milo.to(f + 3, f + 6, armL=76)
    milo.to(238, 241, "QUART", yaw=14, turn=34, armL=10, **{**scared, "mouth": .5})
    milo.to(258, 262, turn=0, armL=6, armR=6, **flat)
    milo.to(272, 276, nod=12, eyes=.1)
    # 5 | 282-366 | "Jax has premium, so he just walks through walls. I HATE YOU, JAX!"
    X = ALLEY
    cut(282, milo, jax)
    place(jax, 282, X + 1.05, 2.4, 0, 0, **happy)
    place(milo, 282, X - 1.1, -2.9, 0, 14, turn=34, eyes=.9, brow=.6)
    jax.walk(284, 308, X + 1.05, -1.9, step=6)
    milo.to(292, 295, "QUART", turn=36, **scared)
    jax.to(310, 314, armR=150, armL=60, outL=40, yaw=-8)
    place(milo, 318, X - .9, -.9, 0, 180, **scared)
    milo.to(318, 325, "QUAD", y=.42)
    milo.to(325, 328, "QUART", lean=-24, y=-.1, armL=120, armR=120, outL=40, outR=40)                   # his plan is free
    jax.to(322, 326, turn=-40, mouth=1.2)
    place(milo, 338, X - 1.0, -2.9, 0, 14, turn=30)
    scream(milo, 338, 362, turn=32, yaw=18)
    jax.to(340, 344, turn=-20, armR=128, outR=-20, eyes=.5)
    # 6 | 366-432 | "So I climbed up to the big screen, and I pulled the plug."
    X = TOWER
    cut(366, milo)
    place(milo, 366, X - 2.9, 1.85, .6, 180, armL=150, armR=120)
    for i, f in enumerate(range(366, 390, 4)):
        q = 1 if i % 2 else -1
        milo.to(f, f + 4, "SINE", z=.6 + (i + 1) * .48, armL=140 + 26 * q, armR=140 - 26 * q, legL=26 * q, legR=-26 * q)
    place(milo, 391, X - .15, -2.2, 0, 22, turn=14, armL=84, armR=84, outL=-22, outR=-22, lean=10, eyes=.7, brow=-.3, angry=16, mouth=.6, mouthw=1.8)
    for f in (393, 399, 405):
        milo.to(f, f + 3, "SINE", lean=-14, x=X - .30)
        milo.to(f + 3, f + 6, "SINE", lean=4, x=X - .15)
    milo.to(411, 415, "QUART", x=X - .95, lean=-22, turn=10, angry=0, **{**scared, "mouth": .9})
    milo.to(418, 423, lean=0, armL=150, armR=70, turn=0, **happy)
    # 7 | 432-510 | "No more ads. For five whole seconds, it was beautiful."
    X = SCREENS
    cut(432, milo, jax, girl, grandma, boss)
    place(milo, 432, X - .9, -3.0, 0, 8, turn=10, nod=-14, eyes=1.1, brow=1.2, mouth=.3, mouthw=2.0)
    milo.to(458, 464, "SINE", armL=82, armR=82, outL=78, outR=78, turn=0, nod=-12, eyes=.1, mouth=.4, mouthw=2.4)            # ahh
    milo.to(478, 498, "LINEAR", yaw=-16)
    for k, (a, x, y) in enumerate(((jax, 1.2, -1.2), (girl, 2.1, -.4), (grandma, .35, .5), (boss, -2.5, -.6))):
        place(a, 432, X + x, y, 0, (-12, -16, 0, 14)[k], nod=-16, eyes=1.2, brow=1.2, mouth=.3)
        a.to(452 + k * 3, 456 + k * 3, nod=0, turn=(30, -24, 20, 24)[k], armR=140, outR=-10, **happy)
        wave(a, 458 + k * 3, 508, "armR", 122, 150, 5)
    # 8 | 510-570 | "Then a skip button showed up, right next to my face."
    cut(510, milo)
    place(milo, 510, X - .9, -3.0, 0, 6, **{**flat, "mouthw": 2.2}, turn=-6)
    milo.to(530, 536, "SINE", look=.5, turn=6)
    milo.to(540, 543, "QUART", turn=38, look=0, **{**scared, "mouth": .25})
    milo.to(556, 559, "QUART", turn=0, **{**scared, "mouth": .2, "eyes": 1.5})
    # 9 | 570-636 | "I'm a soup commercial? DON'T YOU DARE SKIP ME!"
    place(milo, 570, X - .9, -3.0, 0, 6, nod=26, armL=60, armR=60, outL=-20, outR=-20, **{**scared, "mouth": .3})
    milo.to(584, 587, "QUART", nod=0, armL=70, armR=70, outL=50, outR=50, mouth=.9)
    scream(milo, 604, 631, turn=10)
    wave(milo, 608, 631, "armL", 80, 128, 3)
    # 10 | 636-714 | "Okay, back to my day. I bought a new parachute."
    X = PLANE
    cut(636, milo, jax)
    place(milo, 636, X - .7, -2.9, 0, 8, turn=0, armL=72, armR=72, outL=-24, outR=-24, eyes=.8, brow=.7, mouth=.5, mouthw=2.0)
    talk(milo, 637, 662)
    place(jax, 636, X + 1.35, -1.9, 0, -14, turn=-24, armR=10, eyes=1.1, brow=1.0)
    jax.to(652, 656, armR=128, outR=10, mouth=.6, **{k: v for k, v in happy.items() if k != "mouth"})
    milo.to(664, 668, armR=10, armL=142, outL=10)                                            # bye
    cut(676, milo)
    X = SKY
    place(milo, 676, X - .85, -2.6, 34.2, 10, armL=70, armR=70, outL=74, outR=74, **happy)
    milo.to(676, 692, "QUART", z=30)
    fall(milo, 693, 714, X - .85, -2.6, 30, yaw=10, turn=0, **flat)
    milo.to(704, 707, "QUART", turn=26, **scared)
    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 714-816 | "I landed in a wedding, but they were stuck on an ad too. JUST KISS ALREADY!"
    X = ALTAR
    cut(714, milo, bride, groom, grandma)
    place(milo, 714, X - 1.15, -2.7, 6.5, 14, armL=150, armR=150, outL=30, outR=30, **scared)
    milo.to(714, 721, "QUAD", z=.62)
    milo.to(722, 725, sq=.8)
    milo.to(725, 731, sq=1, armL=70, armR=70, outL=50, outR=50, turn=30)
    for a, x, yw in ((groom, .30, 70), (bride, 1.55, -70)):
        place(a, 714, X + x, -1.1, 0, yw, lean=14, eyes=.1, brow=1.0, mouth=.5, mouthw=.5)
        a.to(744, 747, eyes=.9, turn=-20 if yw > 0 else 20)
        a.to(760, 763, turn=0, eyes=.1)
    place(grandma, 714, X + 2.5, -2.3, 0, -24, armL=96, armR=96, outL=-34, outR=-34, eyes=.3, brow=1.8, mouth=.8, mouthw=1.8)
    wave(grandma, 715, 800, "nod", 0, 14, 7)
    milo.to(752, 756, turn=34, eyes=.8, brow=.2, mouth=.2)
    scream(milo, 780, 810, turn=30, yaw=18)
    for a in (bride, groom):
        a.to(786, 789, "QUART", turn=-50 if a is groom else 20, **{**scared, "mouth": .3})
    # 816-894 | "The doctor said my heart is on the free plan. THE FREE PLAN?"
    X = CLINIC
    cut(816, milo, doc)
    place(milo, 816, X - .95, -2.5, .05, 10, legL=84, legR=84, armL=20, armR=20, turn=26, eyes=.9, brow=.9, mouth=.3)
    place(doc, 816, X + 1.25, -2.1, 0, -14, armL=80, armR=20, outL=-20, nod=6, eyes=.7, brow=.9, mouth=.7, mouthw=1.7)
    talk(doc, 817, 866)
    doc.to(850, 854, armR=122, outR=-10)
    milo.to(846, 849, "QUART", turn=10, nod=-18, **{**scared, "mouth": .3})
    scream(milo, 870, 890, turn=24)
    # 894-996 | "My date said, I love you. Then she said, sponsored by soup. SERIOUSLY?"
    X = BISTRO
    cut(894, milo, girl)
    place(milo, 894, X - 1.1, -2.7, 0, 24, turn=18, armL=70, armR=20, outL=-10, **{**happy, "mouth": .4})
    place(girl, 894, X + 1.2, -2.5, 0, -24, turn=-14, armL=92, armR=92, outL=-26, outR=-26, eyes=.6, brow=1.4, mouth=.7, mouthw=1.7)
    talk(girl, 896, 916)
    milo.to(914, 918, tilt=10, armL=100, armR=100, outL=-30, outR=-30, eyes=.5, brow=1.5)                 # he waited his whole life for this
    girl.to(930, 934, "QUART", turn=0, yaw=0, armR=10, armL=112, outL=-10, outR=5, eyes=.8, brow=1.0, mouth=.9, mouthw=2.3)
    talk(girl, 936, 964)
    milo.to(938, 942, tilt=0, **{**scared, "mouth": .15})
    milo.to(956, 959, armL=10, armR=10, turn=0, **flat)
    scream(milo, 975, 992, turn=24)
    # 996-1074 | "Even my dog sat down, rolled over, and told me about the soup."
    X = PARK
    cut(996, milo)
    place(milo, 996, X - 1.15, -2.9, 0, 14, turn=26, nod=16, **{**happy, "mouth": .4})
    milo.to(1016, 1020, armL=70, armR=70, outL=-24, outR=-24)
    milo.to(1042, 1045, "QUART", nod=4, armL=10, armR=10, **{**scared, "mouth": .2})
    milo.to(1058, 1061, turn=0, **flat)
    # 1074-1134 | "I had to sneeze, but it kept loading for an hour."
    X = BOOKS
    cut(1074, milo, girl, boss)
    place(milo, 1074, X - .9, -2.9, 0, 10, turn=10, lean=-6, nod=-10, eyes=.3, brow=1.6, mouth=.8, mouthw=1.2)
    milo.to(1076, 1082, "SINE", nod=-26, lean=-14, eyes=.08, mouth=1.5, mouthw=1.5, armL=40, armR=40, outL=30, outR=30)
    for k, (a, x, y) in enumerate(((girl, 1.15, -2.0), (boss, 2.1, -1.1))):
        place(a, 1074, X + x, y, 0, (-16, -20)[k], turn=-20, **{**scared, "mouth": .3})
        a.to(1082 + k * 3, 1086 + k * 3, lean=-16, armL=120, armR=120, outL=-20, outR=-20, eyes=.9)
        a.to(1104 + k * 3, 1108 + k * 3, lean=0, armL=10, armR=10, turn=0, **flat)
        a.to(1124, 1127, "QUART", lean=-34, armL=150, armR=150, **{**scared, "mouth": 1.6})
    milo.to(1122, 1125, "QUART", nod=24, lean=34, turn=34, mouth=1.9, mouthw=1.8, head=1.16)
    # 1134-1200 | "Grandma never skips, so now she owns nine hundred cans of soup."
    X = KITCHEN
    cut(1134, milo, grandma)
    place(grandma, 1134, X + 1.1, -1.35, .90, -10, legL=80, legR=80, turn=-4, armR=96, outR=-14, armL=30, **happy)
    for f in range(1140, 1196, 10):
        grandma.to(f, f + 5, "SINE", armR=128, outR=-34)
        grandma.to(f + 5, f + 10, "SINE", armR=90, outR=-10)
    place(milo, 1134, X - 1.15, -2.9, 0, 12, turn=30, nod=-10, **{**scared, "mouth": .3})
    milo.to(1164, 1168, turn=-30, nod=-20)
    milo.to(1182, 1185, turn=0, nod=0, **flat)
    # 1200-1320 | "Then the fire truck had a two minute ad. MY HOUSE IS ON FIRE! The firemen sang along."
    X = BURNING
    cut(1200, milo, fire1, fire2)
    place(milo, 1200, X - 1.1, -3.1, 0, 14, turn=34, armL=96, outL=20, **{**scared, "mouth": .5})
    for k, (a, x) in enumerate(((fire1, .95), (fire2, 1.95))):
        place(a, 1200, X + x, -2.5, .1, (-10, -14)[k], turn=(30, 24)[k], eyes=.9, brow=.9, mouth=.3, mouthw=1.8)
    milo.to(1228, 1232, turn=-30)
    wave(milo, 1232, 1252, "armL", 90, 140, 4)
    scream(milo, 1255, 1284, turn=20)
    for k, a in enumerate((fire1, fire2)):
        a.to(1288, 1291, turn=0, **{"armL" if k == 0 else "armR": 92, "outL" if k == 0 else "outR": 74, "armR" if k == 0 else "armL": 130}, **happy)
        wave(a, 1292, 1318, "mouth", .5, 1.8, 5)
        for f in range(1290, 1316, 12):
            a.to(f, f + 6, "SINE", side=10, tilt=10)
            a.to(f + 6, f + 12, "SINE", side=-10, tilt=-10)
    milo.to(1290, 1294, turn=36, armL=10, armR=10, mouth=.2)
    milo.to(1306, 1309, turn=0, **flat)
    # 1320-1416 | "Now I live in a cardboard box, and even the box has ads. OH COME ON!"
    X = CORNER
    cut(1320, milo)
    place(milo, 1320, X - .75, -2.6, -.36, 6, turn=0, armL=4, armR=4, **flat)
    milo.to(1344, 1348, turn=-20, nod=-6, eyes=.9, brow=1.0)
    milo.to(1362, 1365, "QUART", turn=34, **{**scared, "mouth": .2})
    milo.to(1376, 1380, turn=0, **flat)
    scream(milo, 1387, 1411, turn=20, armL=150, armR=150, outL=-10, outR=-10, z=.0)
    # 1416-1482 | "Make sure to follow to stay up to date." (in both versions)
    X = SCREENS
    cut(1416, milo, jax, girl, grandma)
    place(milo, 1416, X - .35, -3.0, 0, 4, turn=0, armL=60, armR=60, outL=10, outR=10, sq=.86, eyes=1.1, brow=1.0, mouth=.5, mouthw=1.8)
    milo.to(1419, 1422, "QUART", armL=168, armR=168, outL=-4, outR=-4, sq=1.06)
    milo.to(1423, 1427, sq=1)
    talk(milo, 1424, 1462)
    for f in range(1432, 1474, 9):
        milo.to(f, f + 3, "SINE", sq=1.04)
        milo.to(f + 3, f + 8, "SINE", sq=1)
    for k, (a, x, y) in enumerate(((jax, 1.15, -2.0), (girl, -1.95, -1.9), (grandma, 2.0, -1.2))):
        place(a, 1416, X + x, y, 0, (-14, 14, -18)[k], turn=(16, -16, 20)[k], nod=-12, **happy)
        for f in (1432 + k * 4, 1452 + k * 4):
            hop(a, f, .4, turn=0, nod=0, armL=150, armR=150, mouth=.9, mouthw=2.0)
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


BOWL = ("..s...s..", "...s...s.", "..s...s..", ".ooooooo.", "rrrrrrrrr", "rwrwrwrwr", ".rrrrrrr.", "..rrrrr..")


def bowl(x, y, z, px):
    """The soup everybody is talking about."""
    ink = {"s": "white", "o": "carrot", "r": "red", "w": "white"}
    return [((x + (i - 4) * px, y, z + (3.5 - j) * px), (px * 1.02, .05, px * 1.02), ink[c], .003, None) for j, row in enumerate(BOWL) for i, c in enumerate(row) if c != "."]


def node(at, *spans):
    """An empty to hang things on."""
    o = bpy.data.objects.new("Ad_root", None)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    return o


def ad(f0, f1, path, s=1.0, top="AD", count=(5,), step=14, back="petal", word="SOUP", label="SKIP IN", wob=3, start=None):
    """A screen nobody asked for. path = where it is: a point, or [(frame, point, interpolation)]. count = what the timer says."""
    root = node((0, 0, 0))
    if isinstance(path, list):
        keyvec(root, "location", path)
    else:
        root.location = path
    grow(root, [(f0, s * (.1 if start is None else start), "BACK"), (f0 + 5, s, "CONSTANT")])
    keys(root, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in beat(f0, f1 + 9, 9, -wob, wob)])
    b = [((0, .05, 0), (2.0, .10, 1.62), "black", .05, None), ((0, .0, .16), (1.86, .06, 1.16), back, .02, None), ((-.60, -.05, .60), (.50, .04, .22), "navy", .02, None)]
    b += sign(top, -.60, -.08, .60, .020 if len(top) > 4 else .032, "white") + bowl(-.44, -.05, .12, .078) + sign(word, .44, -.05, .16, .050, "red") + sign(label, -.24, -.02, -.61, .040, "white")
    o = build_boxes("Bubble_ad", b)
    o.parent = root
    show(o, f0, f1)
    for k, n in enumerate(count):
        a, e = f0 + k * step, f1 if k == len(count) - 1 else f0 + (k + 1) * step
        if a >= f1:
            break
        o = build_boxes("Bubble_count", sign(str(n), .58, -.02, -.61, .052, "spark"))
        o.parent = root
        show(o, a, min(e, f1))
    return root


def can_boxes():
    return [((0, 0, .17), (.26, .26, .34), "red", .05, None), ((0, 0, .17), (.27, .27, .15), "white", .05, None), ((0, 0, .345), (.22, .22, .03), "metal", .02, None), ((0, -.137, .17), (.10, .01, .08), "carrot", .01, None)]


def cans(name, spots, f0, f1, s=1.0):
    for x, y, z in spots:
        o = bpy.data.objects.new(name, mesh("Can", can_boxes()))
        bpy.context.scene.collection.objects.link(o)
        o.location, o.scale = (x, y, z), (s, s, s)
        show(o, f0, f1)


def falling_city(f0, f1, z0, z1):
    """The ground, which is on its way."""
    X = SKY
    root = node((X, 0, 0))
    keys(root, "location", 2, [(f0, z0, "QUAD" if z1 > z0 else "LINEAR"), (f1, z1, "CONSTANT")])
    g = [((0, 60, -.5), (420, 300, 1), "meadow", .01, None)] + [((k * 24 - 96, 60, .05), (6, 300, .2), "asphalt", .01, None) for k in range(9)] + [((0, k * 26 - 30, .06), (420, 6, .2), "asphalt", .01, None) for k in range(9)]
    o = bpy.data.objects.new("Ground", mesh("Ground", g))
    bpy.context.scene.collection.objects.link(o)
    o.parent = root
    show(o, f0, f1)
    for k, (x, y) in enumerate(((-4, 14), (30, 40), (-40, 40), (8, 66), (-6, 96), (62, 70), (-70, 76))):
        o = bpy.data.objects.new("Skyline3", bpy.data.objects["Skyline"].data)
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = root, (x, y, 0)
        show(o, f0, f1)
    r = random.Random(f0)
    for k in range(34):                                                                     # clouds, going the other way
        f = f0 - 20 + int(k * (f1 - f0 + 20) / 34)
        x = r.choice((-1, 1)) * r.uniform(2.6, 9)
        y = r.uniform(1, 14) if abs(x) < 6 else r.uniform(-1, 14)
        w = r.uniform(.8, 2.4)
        o = build_boxes("Passing_cloud", [((0, 0, 0), (w, w * .6, w * .36), "cloud", .1, None), ((w * .4, 0, w * .2), (w * .6, w * .5, w * .34), "cloud", .1, None)])
        keyvec(o, "location", [(f, (X + x, y, 18), "LINEAR"), (f + 22, (X + x, y, 46), "CONSTANT")])
        show(o, max(f, f0), min(f + 22, f1))
    for k in range(40):                                                                     # wind
        f = f0 - 8 + int(k * (f1 - f0 + 8) / 40)
        o = build_boxes("Drop_wind", [((0, 0, 0), (.03, .03, r.uniform(.6, 1.5)), "white", .005, None)])
        x, y = r.uniform(-3, 3), r.uniform(-2.0, 2)
        keyvec(o, "location", [(f, (X + x, y, 26), "LINEAR"), (f + 8, (X + x, y, 36), "CONSTANT")])
        show(o, max(f, f0), min(f + 8, f1))


def backpack(actor, *spans):
    b = [((0, .36, -.26), (.44, .56, .28), "roof_green", .05, None), ((0, .30, -.42), (.34, .30, .10), "green", .04, None)] + [((s * .15, .40, .13), (.07, .64, .04), "green", .01, None) for s in (-1, 1)]
    hold(build_boxes("Mic_pack", b), actor, "Torso", (0, 0, 0), (0, 0, 0), *spans)


def build_action_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo = cast["milo"]
    backpack(milo, (0, 132), (636, 714))
    # 1 and 2: first, a word from our sponsor
    X = SKY
    falling_city(0, 132, -66, -8)
    ad(0, 132, [(0, (X + .95, -2.5, 31.95), "SINE")] + [(f, (X + .95, -2.5, v), "SINE") for f, v in beat(12, 132, 12, 31.85, 32.1)], 1.0, "AD 1", (5, 4, 3, 2, 1, 1, 1), 12, start=1)
    ad(72, 132, [(72, (X - .8, -2.0, 30.9), "BACK"), (80, (X - 1.15, -1.7, 33.35), C)], .92, "AD 2", (30, 29, 28, 27), 14, "kidtop")
    dust(72, (X - .8, -2.1, 31.2), 12, 1.6, .16, "white", 3)
    yell(99, 128, X - .85, -2.6, 31.75, 1.1)
    big_mouth(milo, 97, 128)
    # 3: the song
    X = AVENUE
    van = [((0, 0, 1.35), (4.4, 1.9, 1.9), "white", .08, None), ((-2.7, 0, 1.05), (1.2, 1.86, 1.3), "white", .10, None), ((-2.75, -.94, 1.3), (.8, .05, .6), "glassd", .03, None), ((0, -.96, 1.0), (4.42, .05, .22), "litred", .01, None), ((.3, 0, 2.42), (1.6, 1.0, .2), "metal", .04, None)] + [((q, -.72, .42), (.84, .5, .84), "black", .16, None) for q in (-2.2, 1.4)] + [((q, -.98, .42), (.36, .05, .36), "metal", .05, None) for q in (-2.2, 1.4)]
    van += [(((i - 3) * .13 + 1.2, -.97, 1.72 + (2 - j) * .13), (.135, .04, .135), "petalr", .003, None) for j, row in enumerate((".ooo.oo", "ooooooo", ".ooooo.", "..ooo..", "...o...")) for i, on in enumerate(row) if on == "o"]
    o = build_boxes("Van", van)
    keyvec(o, "location", [(132, (X + 9, .9, 0), "QUART"), (150, (X + .9, .9, 0), C)])
    keys(o, "rotation_euler", 1, [(132, 0, "SINE"), (148, -.03, "SINE"), (153, .035, "SINE"), (158, 0, C)])
    show(o, 132, 210)
    for s_, m in ((-1, "litred"), (1, "litblue")):
        o = build_boxes("Siren", [((0, 0, 0), (.5, .4, .26), m, .05, None)])
        keyvec(o, "location", [(132, (X + 9.3 + s_ * .5, .9, 2.66), "QUART"), (150, (X + 1.2 + s_ * .5, .9, 2.66), C)])
        keys(o, "scale", 2, [(f, v, C) for f, v in beat(132, 212, 4, 1 if s_ > 0 else .4, .4 if s_ > 0 else 1)])
        show(o, 132, 210)
    dust(149, (X - .6, .2, .2), 18, 2.0, .2, "white", 8)
    hold(build_boxes("Mic_hand", [((0, -.70, .16), (.12, .12, .34), "metalb", .02, None), ((0, -.70, .38), (.18, .18, .18), "metal", .05, None)]), cast["medic"], "Arm.R", (0, 0, 0), (0, 0, 0), 160, 210)
    ad(162, 210, (X + .95, .0, 3.95), 1.05, "AD", (60, 59, 58, 57), 13)
    for k in range(9):                                                                       # la la la
        f = 164 + k * 5
        o = build_boxes("Drop_note", [((0, 0, 0), (.16, .05, .13), "navy", .03, None), ((.07, 0, .17), (.04, .05, .32), "navy", .01, None), ((.13, 0, .30), (.14, .05, .07), "navy", .01, None)])
        q = 1 if k % 2 else -1
        keyvec(o, "location", [(f, (X + .95 + q * .4, -2.6, 2.0), "SINE"), (min(f + 20, 210), (X + .95 + q * (1.0 + .1 * k % .3), -2.6, 3.1), C)])
        show(o, f, min(f + 20, 210))
    for k in range(5):                                                                       # he sees stars
        o = build_boxes("Drop_star", [((0, 0, 0), (.14, .05, .14), "spark", .02, None)])
        keyvec(o, "location", [(f, (X - 1.9 + .55 * math.cos(f * .22 + k * 1.257), -2.9 + .2 * math.sin(f * .22 + k * 1.257), 1.15 + .12 * math.sin(f * .22 + k * 1.257)), L) for f in range(132, 212, 3)])
        show(o, 132, 210)
    # 4: thirty more seconds
    X = PORCH
    dr = [((0, 0, 1.25), (1.5, .14, 2.5), "red", .04, None), ((.56, -.12, 1.15), (.12, .14, .12), "gold", .03, None), ((0, -.09, 1.72), (1.14, .06, .90), "black", .03, None), ((0, -.13, 1.72), (1.02, .03, .78), "petal", .01, None)] + bowl(-.20, -.16, 1.80, .050) + sign("AD", .32, -.16, 1.88, .045, "navy")
    o = build_boxes("Front_door", dr)
    o.location = (X + .85, .98, .22)
    keys(o, "rotation_euler", 1, [(210, 0, C)] + [(f, v, L) for f, v in beat(216, 232, 2, 0, .015)])
    show(o, 210, 282)
    bubble = [((0, .05, 0), (2.5, .08, 1.0), "white", .05, None), ((.5, .05, -.56), (.2, .08, .16), "white", .02, None)]
    o = build_boxes("Bubble_door", bubble + sign("MORE", .28, 0, .18, .062, "navy") + sign("SECONDS", .28, 0, -.22, .045, "navy"))
    o.location = (X + 1.05, -1.60, 2.98)
    o.delta_scale = (.8, .8, .8)
    grow(o, [(236, .1, "BACK"), (242, 1, C)])
    show(o, 236, 282)
    for a, b_, n in ((236, 250, 30), (250, 262, 29), (262, 282, 30)):                          # wait
        o = build_boxes("Bubble_number", sign(str(n), 0, 0, 0, .092, "red"))
        o.location = (X + .34, -1.64, 2.98)
        o.delta_scale = (.8, .8, .8)
        grow(o, [(a, .4, "BACK"), (a + 4, 1, C)])
        show(o, a, b_)
    cl = build_boxes("Passing_cloud", [((0, 0, 0), (1.7, .9, .5), "eleph", .1, None), ((.3, 0, .3), (.9, .7, .5), "eleph", .1, None), ((-.4, 0, .22), (.7, .7, .4), "elephd", .1, None)])
    keyvec(cl, "location", [(210, (X - .95, -2.6, 3.6), "SINE"), (246, (X - .85, -2.6, 3.5), "SINE"), (282, (X - .95, -2.6, 3.6), C)])
    show(cl, 210, 282)
    r = random.Random(4)
    for k in range(70):                                                                      # only on him, of course
        f = 206 + int(k * 1.08)
        o = build_boxes("Drop_rain", [((0, 0, 0), (.04, .04, .22), "tear", .01, None)])
        x, y = X - .95 + r.uniform(-.75, .75), -2.7 + r.uniform(-.35, .35)
        keyvec(o, "location", [(f, (x, y, 3.4), L), (f + 8, (x, y, 0), C)])
        show(o, max(210, f), min(282, f + 8))
    # 5: premium
    X = ALLEY
    jax = cast["jax"]
    hold(build_boxes("Headphones_crown", [((0, .53, 0), (.50, .10, .50), "gold", .02, None)] + [((a * .2, .63, b * .2), (.10, .14, .10), "gold", .02, None) for a in (-1, 0, 1) for b in (-1, 1)] + [((0, .55, .26), (.10, .08, .03), "litred", .01, None)]), jax, "Head", (0, 0, 0), (0, 0, 0), 282, 366)
    for f in (299, 303):
        dust(f, (X + 1.05, .6, 1.4), 20, 2.0, .15, "star", f)
    for k in range(4):                                                                       # the wall does not mind
        o = build_boxes("Drop_ripple", [((a * (1.0), 0, 0), (.10, .05, 2.3), "spark", .02, None) for a in (-.55, .55)] + [((0, 0, q), (1.2, .05, .10), "spark", .02, None) for q in (-1.15, 1.15)])
        o.location = (X + 1.05, .70, 1.2)
        grow(o, [(298 + k * 4, .5, L), (309 + k * 4, 1.6, C)])
        show(o, 298 + k * 4, 309 + k * 4)
    b = [((0, .05, 0), (2.2, .08, .56), "gold", .05, None)] + sign("PREMIUM", 0, 0, 0, .062, "navy")
    o = build_boxes("Bubble_premium", b)
    o.location = (X + 1.15, -1.9, 3.0)
    grow(o, [(308, .1, "BACK"), (314, 1, C)])
    show(o, 308, 366)
    dust(325, (X - .9, .4, 1.4), 20, 1.8, .2, "brickred", 4)
    ad(329, 366, (X - 1.25, .3, 3.55), .9, "AD", (90, 89, 88), 13)
    yell(341, 362, X - 1.0, -2.9, 1.95, 1.1)
    big_mouth(milo, 339, 363)
    # 6: the plug
    X = TOWER
    on = [((0, .1, 0), (7.0, .3, 4.4), "black", .06, None), ((0, -.08, 0), (6.6, .06, 4.0), "petal", .02, None)] + bowl(-1.55, -.14, .0, .30) + sign("SOUP", 1.6, -.14, .55, .19, "red") + sign("SO GOOD", 1.6, -.14, -.9, .085, "navy")
    off = [((0, .1, 0), (7.0, .3, 4.4), "black", .06, None), ((0, -.08, 0), (6.6, .06, 4.0), "screenoff", .02, None)]
    for name, b, a, e in (("Screen_on", on, 366, 412), ("Screen_off", off, 412, 432)):
        o = build_boxes(name, b)
        o.location = (X + .9, 2.5, 4.9)
        show(o, a, e)
    pl = [((0, 0, 0), (.62, .46, .46), "litred", .08, None), ((-.38, 0, 0), (.2, .22, .22), "litred", .04, None)] + [((.42, 0, s_ * .12), (.30, .08, .08), "gold", .01, None) for s_ in (-1, 1)]
    o = build_boxes("Mic_plug", pl)
    keyvec(o, "location", [(391, (X + 1.02, -2.25, 1.05), C)] + [(f, (X + 1.02 + v, -2.25, 1.05), "SINE") for f, v in beat(393, 411, 3, 0, -.06)] + [(412, (X + 1.02, -2.25, 1.05), "QUART"), (416, (X + .05, -2.5, 1.25), "SINE"), (424, (X - .05, -2.4, 1.9), C)])
    show(o, 366, 432)
    so = build_boxes("Socket", [((0, 0, .55), (.50, .9, 1.9), "metal", .05, None), ((-.27, 0, .55), (.05, .5, .5), "white", .02, None), ((0, 0, 1.56), (.6, 1.0, .12), "metalb", .03, None)])
    so.location = (X + 1.75, -2.2, .45)
    show(so, 366, 432)
    for f, n in ((411, 26), (415, 14), (421, 10)):
        drops(("spark", "white"), n, f, 0, (X + 1.45, -2.4, 1.05), (X + .9, -2.9, .05), (.09, .05, .09), (1.3, .7, 0), 1.3, f, 13, None, 432)
    dust(412, (X + 1.4, -2.5, 1.1), 12, 1.4, .14, "star", 2)
    # 7, 8 and 9: all the screens
    X = SCREENS
    for k, (x, y, w, z) in enumerate(((-7.6, 8.8, 5.0, 7.4), (-.9, 10.8, 5.6, 8.2), (5.8, 8.8, 5.0, 7.0), (12.6, 10.8, 5.2, 8), (-14.4, 10.8, 5.2, 8))):
        q = 436 + 4 * k
        for name, m, spans in (("on", ("petal", "kidtop", "lime", "lilac", "petalr")[k], ((432, q),)), ("off", "screenoff", ((q, 714), (1416, END)))):
            b = [((0, .05, 0), (w, .2, w * .72), "black", .05, None), ((0, -.07, 0), (w - .4, .05, w * .72 - .4), m, .02, None)]
            o = build_boxes("Screen_" + name, b + (bowl(-w * .22, -.12, 0, w * .045) + sign("SOUP", w * .22, -.12, 0, w * .028, "red") if name == "on" else []))
            o.location = (X + x, y, z)
            show(o, *spans)
        dust(q, (X + x, y - .4, z), 6, 2.0, .2, "star", k)
    r = random.Random(12)
    for k in range(10):                                                                      # so this is what outside looks like
        col = ("petal", "petalr", "kidtop", "white")[k % 4]
        pts = [(f, (X + r.uniform(-2.4, 2.9), r.uniform(-3.0, .5), r.uniform(1.7, 3.9)), "SINE") for f in range(440, 530, 18)]
        for s_ in (-1, 1):
            o = build_boxes("Drop_wing", [((s_ * .08, 0, 0), (.15, .03, .20), col, .02, None)])
            keyvec(o, "location", pts)
            keys(o, "rotation_euler", 2, [(f, a * s_, "SINE") for f, a in beat(440, 512, 3, -.2, 1.2)])
            show(o, 452 + k * 2, 510)
    for k, f in enumerate((450, 460, 470, 480, 490)):                                            # five whole seconds
        o = build_boxes("Bubble_five", sign(str(k + 1), 0, 0, 0, .17, "white"))
        o.location = (X + .85, -1.6, 3.55)
        grow(o, [(f, .3, "BACK"), (f + 4, 1, C)])
        show(o, f, f + 10)
    sk = [((0, .05, 0), (1.86, .10, .74), "white", .05, None), ((0, .0, 0), (1.74, .08, .62), "black", .03, None)] + sign("SKIP", -.22, -.06, 0, .078, "white") + [((.56 + i * .07, -.06, 0), (.072, .05, (.36 - .12 * i)), "white", .005, None) for i in range(3)] + [((.80, -.06, 0), (.06, .05, .36), "white", .005, None)]
    o = build_boxes("Bubble_skip", sk)
    keyvec(o, "location", [(521, (X + .62, -3.0, 1.72), C), (592, (X + .62, -3.0, 1.72), C)] + [(f, (X + .62 + v, -3.0, 1.72), "SINE") for f, v in beat(606, 636, 3, 0, .05)])
    grow(o, [(521, .1, "BACK"), (527, 1, "SINE"), (544, 1, "SINE"), (548, 1.14, "SINE"), (552, 1, "SINE"), (572, 1, "SINE"), (576, 1.1, "SINE"), (580, 1, C)])
    show(o, 521, 636)
    dust(521, (X + .62, -3.1, 1.7), 14, 1.5, .12, "star", 5)
    cur = [(((i - 1) * .11, 0, (3 - j) * .11), (.112, .07, .112), {"w": "white", "k": "black"}[ch], .003, None) for j, row in enumerate(("k....", "kk...", "kwk..", "kwwk.", "kwwwk", "kwwkk", "kkwk.", "..kk.")) for i, ch in enumerate(row) if ch != "."]
    o = build_boxes("Bubble_cursor", cur)
    keyvec(o, "location", [(594, (X + 2.6, -3.3, .5), "SINE"), (609, (X + 1.15, -3.3, 1.05), "QUART"), (612, (X + 1.9, -3.3, .6), "SINE"), (621, (X + 1.05, -3.3, 1.15), "QUART"), (624, (X + 2.0, -3.3, .7), "SINE"), (635, (X + .95, -3.3, 1.30), C)])
    show(o, 594, 636)
    logo = [((0, 0, 0), (.44, .03, .34), "white", .02, None)] + sign("SOUP", 0, -.02, -.0, .026, "red")
    hold(build_boxes("Tag_soup", held(logo)), milo, "Torso", (0, .44, .135), (0, 0, 0), (570, 636), (1416, END))
    hat = [((0, .50, 0), (.60, .08, .60), "metal", .03, None), ((0, .74, 0), (.52, .44, .52), "red", .06, None), ((0, .74, 0), (.535, .18, .535), "white", .05, None), ((0, .97, 0), (.46, .05, .46), "metal", .03, None), ((0, .74, .27), (.16, .10, .02), "carrot", .01, None)]
    hh = build_boxes("Headphones_can", hat)
    hold(hh, milo, "Head", (0, 0, 0), (0, 0, 0), (582, 636), (1416, END))
    hh.delta_location = (0, 0, 0)
    keys(hh, "delta_location", 1, [(582, 1.6, Q), (588, 0, C)])
    dust(588, (X - .9, -3.1, 2.2), 12, 1.3, .12, "star", 6)
    o = build_boxes("Bubble_tag", [((0, .05, 0), (1.5, .08, .46), "petal", .04, None)] + sign("AD 1", -.0, 0, 0, .062, "navy"))
    o.location = (X - 1.05, -2.9, 3.05)
    grow(o, [(574, .1, "BACK"), (579, 1, C)])
    show(o, 574, 636)
    yell(607, 632, X - .9, -3.0, 1.95, 1.1)
    big_mouth(milo, 605, 632)
    # 10: back to the sky
    X = PLANE
    for k in range(26):
        f = 630 + k * 2
        o = build_boxes("Passing_cloud", [((0, 0, 0), (3.0, 1.2, .9), "cloud", .1, None), ((.8, 0, .5), (1.8, 1.0, .8), "cloud", .1, None)])
        y, z = 9 + (k * 7 % 12), -2 + (k * 5 % 9)
        keyvec(o, "location", [(f, (X + 16, y, z), L), (f + 13, (X - 16, y, z), C)])
        show(o, max(636, f), min(f + 13, 676))
    hold(build_boxes("Mic_tag", held([((0, 0, 0), (.44, .03, .26), "petal", .02, None)] + sign("NEW", 0, -.02, 0, .034, "red"))), milo, "Torso", (0, .30, .14), (0, 0, 0), 636, 714)
    o = build_boxes("Bubble_bye", [((0, .05, 0), (1.9, .08, .52), "white", .05, None)] + sign("NO ADS", 0, 0, 0, .066, "green"))
    o.location = (X - .55, -2.7, 2.75)
    grow(o, [(650, .1, "BACK"), (656, 1, C)])
    show(o, 650, 676)
    X = SKY
    falling_city(676, 714, -66, -58)
    body = [((0, 0, 0), (3.2, 12, 3.0), "white", .3, None), ((0, -6.6, -.2), (2.4, 2.0, 2.2), "white", .3, None), ((0, .5, -.4), (17, 2.6, .3), "litred", .06, None), ((0, 5.4, .6), (6, 1.4, .24), "litred", .05, None), ((0, 5.4, 2.2), (.3, 1.6, 2.4), "litred", .05, None)] + [((s_ * 4.2, -.6, -.7), (1.0, 2.0, 1.0), "metal", .15, None) for s_ in (-1, 1)]
    o = build_boxes("Passing_plane", body)
    keyvec(o, "location", [(676, (X + 1.5, 7, 35.6), L), (714, (X + 7, 40, 41), C)])
    o.rotation_euler = (0, 0, math.radians(200))
    show(o, 676, 714)
    ad(699, 714, [(699, (X + .0, -2.3, 31.0), "BACK"), (706, (X + .95, -2.5, 31.95), C)], 1.0, "AD 1", (5,), 12)
    dust(699, (X - .3, -2.4, 31.2), 12, 1.6, .16, "white", 3)
    build_extra_props(cast)
    follow_sign(1416, 1482, SCREENS - .35, -2.85, 3.62)


def build_extra_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo = cast["milo"]
    # the wedding
    X = ALTAR
    cake = [((0, 0, .32), (1.7, 1.3, .64), "white", .08, None), ((0, 0, .78), (1.25, 1.0, .40), "petalr", .08, None)] + [((-.75 + k * .25, -.66, .62), (.18, .10, .18), "petalr", .05, None) for k in range(7)]
    o = build_boxes("Cake", cake)
    o.location = (X - 1.15, -2.7, 0)
    keys(o, "scale", 2, [(714, 1.25, C), (721, 1.25, "QUART"), (724, .7, "SINE"), (729, .9, C)])
    show(o, 714, 816)
    drops(("white", "petalr", "cream"), 46, 721, 0, (X - 1.15, -2.8, 1.0), (X - .9, -3.1, .05), (.20, .14, .18), (2.2, 1.0, 0), 1.8, 3, 15, None, 816)
    dust(721, (X - 1.15, -3.0, .8), 20, 2.2, .26, "white", 2)
    hold(build_boxes("Headphones_veil", [((0, .36, -.24), (.56, .62, .06), "white", .02, None), ((0, .52, 0), (.52, .08, .52), "white", .03, None)] + [((q * .14, .57, .16), (.13, .10, .13), "petalr", .04, None) for q in (-1, 0, 1)]), cast["bride"], "Head", (0, 0, 0), (0, 0, 0), 714, 816)
    sk = build_boxes("Mic_skirt", [((0, 0, .18), (.98, .80, .36), "white", .06, None), ((0, 0, .48), (.76, .60, .30), "white", .06, None)])
    sk.location = (X + 1.62, -1.1, 0)
    show(sk, 714, 816)
    ad(714, 816, (X + .92, -.2, 3.0), .95, "AD", (20, 19, 18, 19, 18, 17, 18), 15, "petalr", start=1)
    for k in range(7):                                                                       # the guests have been here for a while
        who = bpy.data.objects.new("Passing_bench", mesh("Bench", [((0, 0, .5), (2.2, .5, .12), "white", .03, None), ((0, .26, .85), (2.2, .1, .6), "white", .03, None)] + [((s_ * .9, 0, .25), (.12, .45, .5), "white", .02, None) for s_ in (-1, 1)]))
        bpy.context.scene.collection.objects.link(who)
        who.location = (X + (-3.9 if k % 2 else 5.0), 3.2 - k * .9, 0)
        show(who, 714, 816)
    yell(783, 810, X - 1.15, -2.7, 2.5, 1.1)
    big_mouth(milo, 781, 811)
    # the free plan
    X = CLINIC
    o = build_boxes("Bed", [((0, 0, .46), (1.7, 1.5, .26), "white", .06, None), ((0, 0, .26), (1.6, 1.4, .18), "metal", .03, None)] + [((a * .7, b * .6, .12), (.1, .1, .26), "metalb", .02, None) for a in (-1, 1) for b in (-1, 1)])
    o.location = (X - .95, -2.1, 0)
    show(o, 816, 894)
    mon = [((0, .1, 0), (2.9, .2, 1.9), "metalb", .06, None), ((0, -.02, 0), (2.7, .05, 1.7), "screenoff", .02, None)]
    o = build_boxes("Monitor", mon)
    o.location = (X + .55, 1.1, 3.9)
    show(o, 816, 894)
    beatline = [0, 0, 0, 0, 1, -1, 4, -3, 1, 0, 0, 0, 0, 0, 1, -1, 4, -3, 1, 0, 0, 0]
    for k, h in enumerate(beatline):
        o = build_boxes("Pulse", [((0, 0, 0), (.115, .04, .09 + .10 * abs(h)), "litgreen", .003, None)])
        o.location = (X + .55 - 1.2 + k * .114, 1.04, 3.75 + .05 * h)
        show(o, 816 + k, 846)
    hrt = ("01010", "11111", "11111", "01110", "00100")
    o = build_boxes("Bubble_heart", [(((i - 2) * .15, 0, (2 - j) * .15), (.152, .14, .152), "litred", .01, None) for j, row in enumerate(hrt) for i, on in enumerate(row) if on == "1"])
    o.location = (X - .95, -2.4, 2.95)
    grow(o, [(f, v, "SINE") for f, v in beat(816, 846, 5, .8, 1.12)] + [(847, .9, C)])
    show(o, 816, 894)
    o = build_boxes("Bubble_pause", [((s_ * .13, -.12, 0), (.14, .05, .46), "white", .02, None) for s_ in (-1, 1)])
    o.location = (X - .95, -2.42, 2.95)
    show(o, 847, 894)
    free = [((0, 0, 0), (2.5, .05, 1.4), "petal", .02, None)] + sign("FREE", 0, -.05, .30, .11, "red") + sign("PLAN", 0, -.05, -.34, .11, "navy")
    o = build_boxes("Free_plan", free)
    o.location = (X + .55, 1.02, 3.9)
    show(o, 846, 894)
    hold(build_boxes("Mic_chart", [((0, -.66, .14), (.36, .46, .05), "oak", .02, None), ((0, -.66, .17), (.30, .38, .02), "white", .005, None)]), cast["doc"], "Arm.L", (0, 0, 0), (0, 0, 0), 816, 894)
    yell(873, 890, X - .95, -2.5, 1.98, 1.1)
    big_mouth(milo, 871, 891)
    # sponsored by soup
    X = BISTRO
    o = build_boxes("Table_two", [((0, 0, .96), (1.2, 1.0, .10), "white", .03, None), ((0, -.5, .80), (1.2, .04, .30), "white", .01, None), ((0, 0, .5), (.14, .14, .9), "metalb", .02, None), ((0, 0, 1.15), (.10, .10, .30), "white", .02, None), ((0, 0, 1.36), (.06, .06, .12), "lantern", .02, None)] + [((s_ * .38, -.1, 1.03), (.34, .34, .04), "kidtop", .03, None) for s_ in (-1, 1)])
    o.location = (X + .05, -2.3, 0)
    show(o, 894, 996)
    r = random.Random(6)
    hrt_ = [(((i - 2) * .08, 0, (2 - j) * .08), (.082, .07, .082), "petalr", .004, None) for j, row in enumerate(hrt) for i, on in enumerate(row) if on == "1"]
    for k in range(14):
        f = 896 + k * 2
        o = bpy.data.objects.new("Drop_heart", mesh("Heart", hrt_))
        bpy.context.scene.collection.objects.link(o)
        x = X + r.uniform(-1.5, 1.6)
        keyvec(o, "location", [(f, (x, -2.0, 1.9), L), (f + 24, (x + r.uniform(-.4, .4), -2.0, 3.9), C)])
        show(o, f, min(f + 24, 930))
    hold(build_boxes("Mic_can", [((0, -.68, .24), (.32, .32, .44), "red", .05, None), ((0, -.68, .24), (.335, .335, .20), "white", .05, None), ((0, -.68, .47), (.27, .27, .04), "metal", .02, None), ((0, -.86, .24), (.14, .02, .10), "carrot", .01, None)]), cast["girl"], "Arm.L", (0, 0, 0), (0, 0, 0), 931, 996)
    dust(932, (X + .9, -3.1, 2.0), 18, 1.6, .13, "star", 2)
    ad(936, 996, (X + .95, -1.3, 3.45), .95, "AD", (15, 14, 13, 12, 11), 13)
    yell(978, 993, X - 1.1, -2.7, 1.95, 1.1)
    big_mouth(milo, 976, 993)
    # good dog
    X = PARK
    dg = build_boxes("Drop_dog", critter(*PETS["dog1"], dog=True))
    dg.scale = (2.3, 2.3, 2.3)
    D0 = (X + 1.05, -1.9, 0)
    keyvec(dg, "location", [(996, D0, C), (1016, D0, "SINE"), (1020, (D0[0], D0[1], .75), "SINE"), (1027, (D0[0] + .3, D0[1], .75), "SINE"), (1032, D0, C), (1036, D0, "QUART"), (1041, (D0[0], D0[1], .62), C)])
    keys(dg, "rotation_euler", 0, [(996, 0, "SINE"), (1003, -.30, C), (1036, -.30, "BACK"), (1042, -1.15, C)])                     # he stands up for this part
    keys(dg, "rotation_euler", 1, [(996, 0, C), (1014, 0, "SINE"), (1032, 6.283, C)])
    keys(dg, "rotation_euler", 2, [(996, -.25, C)] + [(f, v, "SINE") for f, v in beat(1042, 1074, 5, -.35, -.05)])
    show(dg, 996, 1074)
    say("soup", 1042, 1074, X + 1.15, -1.7, 3.55, 1.3, -1, False)
    dust(1040, (X + 1.05, -2.3, .4), 12, 1.6, .14, "white", 4)
    # loading
    X = BOOKS
    for k in range(8):
        a = k * math.pi / 4
        o = build_boxes("Bubble_dot", [((0, 0, 0), (.17, .06, .17), "white", .04, None)])
        o.location = (X - .9 + math.sin(a) * .46, -2.85, 2.85 + math.cos(a) * .46)
        grow(o, [(1083, .1, "BACK")] + [(f, 1.35 if (f - 1083 - k * 2) % 16 < 4 else .6, "SINE") for f in range(1087, 1124, 4)])
        show(o, 1083, 1122)
    for a, b_, t in ((1083, 1092, "12%"), (1092, 1102, "57%"), (1102, 1122, "99%")):
        o = build_boxes("Bubble_percent", [((0, .04, 0), (1.5, .06, .52), "navy", .04, None)] + sign(t, 0, 0, 0, .070, "white"))
        o.location = (X + .45, -2.85, 2.9)
        show(o, a, b_)
    ck = build_boxes("Wall_clock", disc(0, 0, 0, 1.2, .14, "gold", .03) + disc(0, -.06, 0, 1.0, .06, "white", .01))
    ck.location = (X + 1.4, 1.0, 4.5)
    show(ck, 1074, 1134)
    for w, n in ((.38, 9.42), (.26, 2.1)):
        hnd = build_boxes("Wall_hand", [((0, 0, w / 2), (.07, .03, w), "black", .005, None)])
        hnd.location = (X + 1.4, .86, 4.5)
        keys(hnd, "rotation_euler", 1, [(1083, 0, L), (1122, n * 2, C)])
        show(hnd, 1074, 1134)
    for k in range(3):
        drops(("white", "petal", "red", "roof_blue"), 14, 1124 + k, 0, (X - .5, -3.0, 1.6), (X + 2.4, -1.6, .2), (.30, .05, .22), (1.8, 1.4, .4), 2.4, k, 9, None, 1134)
    dust(1124, (X - .3, -3.1, 1.6), 24, 2.6, .2, "white", 7)
    # nine hundred cans
    X = KITCHEN
    r = random.Random(9)
    spots = []
    for row in range(13):                                                                    # a wall of soup, up to the ceiling
        for k in range(22):
            spots.append((X - 3.9 + k * .37 + (.18 if row % 2 else 0), 1.2 + r.uniform(-.03, .03), row * .46))
    for lv in range(3):
        for k in range(8 - 2 * lv):
            for j in range(4 - lv):
                spots.append((X + 1.1 + (k - (7 - 2 * lv) / 2) * .37, -1.15 + (j - (3 - lv) / 2) * .37, lv * .46))
    for k in range(6):
        for lv in range(6 - k):
            spots.append((X - 2.9 + k * .37, -.6 + .1 * (k % 2), lv * .46))
    cans("Passing_can", spots, 1134, 1200, 1.34)
    for k in range(16):
        f = 1134 + k * 4
        o = bpy.data.objects.new("Drop_can", mesh("Can", can_boxes()))
        bpy.context.scene.collection.objects.link(o)
        x, y = X + r.uniform(-2.3, 2.8), r.uniform(-3.5, -2.2) if k % 2 else r.uniform(-.4, .4)
        o.scale = (1.34,) * 3
        keyvec(o, "location", [(f, (x, y, 7), Q), (f + 10, (x, y, 0), "SINE"), (f + 13, (x, y, .25), "SINE"), (f + 16, (x, y, 0), C)])
        show(o, f, 1200)
    ad(1134, 1200, (X - .55, -.1, 3.55), .95, "AD", (3, 2, 1, 90, 89), 12, start=1)
    hold(build_boxes("Mic_spoon", [((0, -.74, .12), (.06, .50, .05), "metal", .01, None), ((0, -1.02, .13), (.16, .18, .06), "metal", .03, None)]), cast["grandma"], "Arm.R", (0, 0, 0), (0, 0, 0), 1134, 1200)
    # the house
    X = BURNING
    for k in range(34):
        x, z = X - 2.0 + r.uniform(-3.1, 3.1), r.choice((2.2, 3.2, 4.6, 5.4, 6.0))
        y = 1.3 if z < 4 else r.uniform(1.6, 4)
        s_ = r.uniform(.5, 1.15)
        o = bpy.data.objects.new("Passing_flame", mesh("Flame", [((0, 0, .3), (.7, .5, .6), "litred", .08, None), ((0, -.05, .62), (.5, .42, .6), "lityellow", .08, None), ((0, -.08, 1.0), (.28, .3, .5), "spark", .06, None)]))
        bpy.context.scene.collection.objects.link(o)
        o.location = (x, y, z - .3)
        ph = r.randint(0, 4)
        for ax in range(3):
            keys(o, "scale", ax, [(f, s_ * (v if ax == 2 else 1), "SINE") for f, v in beat(1200 - ph, 1324, 3, .7, 1.35)])
        show(o, 1200, 1320)
    for k in range(40):
        f = 1190 + k * 3
        o = build_boxes("Passing_smoke", [((0, 0, 0), (.9, .8, .7), ("shadow", "elephd", "metal")[k % 3], .12, None)])
        x = X - 2.0 + r.uniform(-2.4, 2.4)
        keyvec(o, "location", [(f, (x, 3.4, 6.2), L), (f + 30, (x + 1.5, 3.4, 11), C)])
        grow(o, [(f, .5, L), (f + 30, 1.8, C)])
        show(o, max(f, 1200), min(f + 30, 1320))
    tr = [((0, 0, 1.15), (5.2, 2.0, 1.5), "red", .08, None), ((-3.1, 0, 1.3), (1.5, 2.0, 1.9), "red", .10, None), ((-3.15, -1.0, 1.7), (1.0, .05, .7), "glassd", .03, None), ((0, -1.02, .72), (5.2, .05, .18), "yellow", .01, None), ((.2, .3, 2.25), (5.6, .7, .18), "metal", .04, None)] + [((q, -.78, .45), (.9, .5, .9), "black", .18, None) for q in (-2.6, .2, 1.8)] + [((q, -1.05, .45), (.38, .05, .38), "metal", .05, None) for q in (-2.6, .2, 1.8)]
    o = build_boxes("Truck", tr)
    o.location = (X + 3.6, -.4, 0)
    show(o, 1200, 1320)
    for s_, m in ((-1, "litred"), (1, "litblue")):
        o = build_boxes("Siren", [((0, 0, 0), (.4, .5, .26), m, .05, None)])
        o.location = (X + .5 + s_ * .35, -.4, 2.42)
        keys(o, "scale", 2, [(f, v, C) for f, v in beat(1200, 1322, 4, 1 if s_ > 0 else .4, .4 if s_ > 0 else 1)])
        show(o, 1200, 1320)
    ad(1206, 1320, (X + 1.6, -1.7, 3.75), 1.15, "AD", (120, 119, 118, 117, 116, 115, 114, 113), 15)
    for n in ("fire1", "fire2"):
        hold(build_boxes("Headphones_helmet", [((0, .48, 0), (.64, .07, .70), "red", .03, None), ((0, .56, 0), (.52, .16, .52), "red", .05, None), ((0, .58, .27), (.18, .20, .04), "gold", .02, None)]), cast[n], "Head", (0, 0, 0), (0, 0, 0), 1200, 1320)
    for k in range(7):
        f = 1290 + k * 4
        o = build_boxes("Drop_note", [((0, 0, 0), (.16, .05, .13), "white", .03, None), ((.07, 0, .17), (.04, .05, .32), "white", .01, None), ((.13, 0, .30), (.14, .05, .07), "white", .01, None)])
        keyvec(o, "location", [(f, (X + .8 + (k % 3) * .6, -2.7, 2.2), "SINE"), (min(f + 20, 1320), (X + .5 + (k % 3) * .9, -2.7, 3.2), C)])
        show(o, f, min(f + 20, 1320))
    yell(1258, 1284, X - 1.1, -3.1, 1.95, 1.1)
    big_mouth(milo, 1256, 1285)
    # the box
    X = CORNER
    bx = [((0, -.52, .5), (1.5, .07, 1.0), "cardboard", .01, None), ((0, .52, .5), (1.5, .07, 1.0), "cardboard", .01, None)] + [((s_ * .72, 0, .5), (.07, 1.0, 1.0), "cardboard", .01, None) for s_ in (-1, 1)] + [((0, -.565, .5), (.16, .03, 1.0), "petal", .005, None)]
    o = build_boxes("Mic_box", bx)
    o.location = (X - .75, -2.6, 0)
    show(o, 1320, 1416)
    for s_ in (-1, 1):
        o = build_boxes("Mic_flap", [((s_ * .22, 0, 0), (.46, 1.0, .05), "cardboard", .01, None)])
        o.location = (X - .75 + s_ * .76, -2.6, 1.0)
        keys(o, "rotation_euler", 1, [(f, s_ * v, "SINE") for f, v in beat(1320, 1420, 8, .30, .42)])
        show(o, 1320, 1416)
    o = build_boxes("Sign_home", [((0, 0, 0), (1.06, .05, .42), "white", .02, None)] + sign("HOME", 0, -.04, 0, .050, "navy"))
    o.location = (X - .75, -3.20, .55)
    show(o, 1320, 1416)
    ad(1360, 1416, [(1360, (X + .0, -2.3, 1.2), "BACK"), (1367, (X + 1.05, -2.3, 2.15), C)], .98, "AD", (45, 44, 43, 42), 14)
    ad(1384, 1416, [(1384, (X - .7, -2.0, 1.4), "BACK"), (1391, (X + .9, -1.8, 3.75), C)], .84, "AD", (60, 59, 58), 14, "kidtop")
    ad(1396, 1416, [(1396, (X - .7, -2.0, 1.4), "BACK"), (1403, (X - 1.3, -1.7, 3.95), C)], .84, "AD", (99, 98), 14, "petalr")
    dust(1360, (X + .2, -2.5, 1.4), 12, 1.4, .13, "white", 2)
    yell(1390, 1411, X - .75, -2.6, 1.95, 1.1)
    big_mouth(milo, 1388, 1412)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (SKY, ALTAR, AVENUE, CLINIC, PORCH, BISTRO, PARK, BOOKS, ALLEY, KITCHEN, BURNING, CORNER, TOWER, SCREENS, PLANE)]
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
    # 1 falling / he looks at us
    V(0, (SKY + .10, -2.5, 31.15), 6.4, -10, 1.5, to=5.9, who=("milo",), fs=16),
    V(28, (SKY - .15, -2.6, 31.15), 5.2, 12, .5, to=4.8, who=("milo",), fs=12),
    # 2 another one / skip / skip it
    V(54, (SKY + .05, -2.4, 31.35), 7.0, 8, 2.2, to=6.6, fs=16, who=("milo",)),
    V(94, (SKY - .50, -2.5, 31.25), 5.4, -4, .2, to=4.6, snap=(95, 98), who=("milo",), fs=12, shake=((96, 130, .16),)),
    # 3 it came fast / la la la / really
    V(132, (AVENUE - .10, -1.8, 1.55), 7.4, -8, .4, to=7.0, fs=16, shake=((146, 156, .2),)),
    V(160, (AVENUE + .45, -2.0, 2.10), 6.8, 8, -.1, to=6.3, focus="medic", who=("medic",), fs=14),
    V(188, (AVENUE - .95, -2.6, 1.15), 4.6, -4, .5, to=4.2, fs=10),
    # 4 knock knock / the door has news / him
    V(210, (PORCH - .05, -2.4, 1.95), 6.4, -8, .1, to=6.0, fs=14, who=("milo",)),
    V(234, (PORCH + .10, -1.6, 2.35), 7.4, 6, -.1, to=6.9, fs=16, who=("milo",)),
    V(256, (PORCH - .55, -2.7, 1.80), 5.0, -6, .1, to=4.5, who=("milo",)),
    # 5 through the wall / he tries / I hate you
    V(282, (ALLEY + .15, -1.9, 1.95), 6.9, 8, .2, to=6.6, who=("milo",), fs=16),
    V(308, (ALLEY + .65, -2.0, 1.95), 6.0, -10, -.2, to=5.6, focus="jax", who=("jax",), fs=12),
    V(318, (ALLEY + .10, -1.2, 2.00), 7.6, 4, .2, to=7.0, fs=16, shake=((325, 334, .25),)),
    V(338, (ALLEY - .50, -2.6, 1.95), 5.9, 4, -.3, to=4.9, snap=(339, 342), who=("milo",), fs=12, shake=((340, 362, .15),)),
    # 6 up / pull / oh it worked
    V(366, (0, 0, 0), 1, fs=16, focus=(TOWER - 1, 2, 4), fly=[(366, (TOWER - 1.9, 1.8, 2.2), 7.4, 16, -1.0), (391, (TOWER - .3, 1.8, 4.6), 9.4, 4, .6)]),
    V(391, (TOWER + .30, -2.2, 1.75), 5.9, -10, .1, to=5.3, who=("milo@391-409",), fs=12, shake=((410, 420, .2),)),
    V(413, (TOWER + .10, -1.8, 2.50), 7.6, 6, -.6, to=7.2, fs=16, who=("milo",)),
    # 7 one by one / ahh / everybody
    V(432, (SCREENS + .10, -1.4, 2.90), 8.6, -8, -1.4, to=8.0, fs=18, who=("milo",)),
    V(456, (0, 0, 0), 1, fs=16, who=("milo@456-480",), fly=[(456, (SCREENS - .40, -2.7, 1.95), 5.2, 10, .0), (480, (SCREENS + .0, -2.4, 2.1), 6.4, -4, .2), (509, (SCREENS + .2, -1.4, 2.4), 9.6, -18, 2.4)]),
    # 8 what is that / oh no
    V(510, (SCREENS - .10, -3.0, 1.74), 5.2, 0, .0, to=4.9, who=("milo",)),
    V(540, (SCREENS - .15, -3.0, 1.74), 4.6, 8, .0, to=3.9, who=("milo",), fs=10),
    # 9 oh / no no no
    V(570, (SCREENS - .15, -2.9, 1.95), 5.6, -6, .1, to=5.0, who=("milo@570-580",), fs=12),
    V(602, (SCREENS + .00, -2.9, 1.85), 5.8, 3, -.2, to=4.9, snap=(603, 606), who=("milo",), fs=12, shake=((604, 632, .15),)),
    # 10 on the plane / and down / again
    V(636, (PLANE - .10, -2.6, 1.85), 5.6, 8, .1, to=5.2, who=("milo",), fs=12),
    V(662, (PLANE + .00, -2.0, 2.00), 7.0, -4, .1, to=6.8, fs=16, who=("milo",)),
    V(676, (SKY + .10, -2.5, 31.15), 8.2, -14, 2.4, to=6.4, yaw1=-10, up1=1.5, fs=16, who=("milo@694-714",)),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(714, (ALTAR + .10, -1.8, 2.05), 7.4, -6, .2, to=7.0, fs=16, shake=((720, 734, .28),)),
    V(742, (ALTAR + .90, -1.2, 2.10), 5.6, 10, .0, to=5.1, focus="bride", fs=12),
    V(762, (ALTAR + .15, -1.8, 2.15), 7.4, -4, .2, to=7.1, who=("milo",), fs=16),
    V(779, (ALTAR - .55, -2.5, 2.35), 5.8, 4, -.3, to=4.9, snap=(780, 783), who=("milo",), fs=12, shake=((781, 808, .15),)),
    V(816, (CLINIC + .15, -2.0, 2.0), 6.9, -8, .2, to=6.5, who=("milo", "doc"), fs=14),
    V(846, (CLINIC + .30, -1.2, 2.62), 7.6, 6, -.4, to=7.0, fs=16, who=("milo",)),
    V(868, (CLINIC - .50, -2.4, 1.92), 5.6, -2, -.2, to=4.7, snap=(869, 872), who=("milo",), fs=12, shake=((870, 890, .15),)),
    V(894, (BISTRO + .05, -2.4, 1.85), 6.3, -6, .1, to=5.7, who=("milo", "girl"), fs=12),
    V(930, (BISTRO + .55, -2.3, 2.15), 5.9, 8, -.1, to=5.5, focus="girl", who=("girl",), fs=12),
    V(956, (BISTRO - .55, -2.6, 1.80), 5.2, -6, .0, to=4.8, who=("milo",), fs=10),
    V(974, (BISTRO - .45, -2.5, 1.95), 5.9, 4, -.2, to=4.9, snap=(975, 978), who=("milo",), fs=12, shake=((976, 993, .15),)),
    V(996, (PARK + .15, -2.2, 1.65), 6.6, -8, .2, to=6.2, who=("milo",), fs=14),
    V(1036, (PARK + .55, -2.0, 2.10), 6.4, 8, -.4, to=5.8, focus=(PARK + 1, -2.2, 1.6), fs=14),
    V(1056, (PARK - .35, -2.6, 1.85), 5.6, -6, .0, to=5.2, who=("milo",), fs=12),
    V(1074, (BOOKS + .00, -2.5, 2.05), 6.3, 6, .1, to=5.9, who=("milo",), fs=14),
    V(1100, (BOOKS + .30, -2.1, 2.15), 7.2, -6, .2, to=6.8, fs=16, who=("milo@1100-1118",), shake=((1123, 1134, .3),)),
    V(1134, (0, 0, 0), 1, fs=16, focus="grandma", fly=[(1134, (KITCHEN + .9, -1.4, 2.3), 5.4, 8, .0), (1160, (KITCHEN + .2, -1.4, 2.6), 8.0, -4, .2), (1178, (KITCHEN + .2, -1.4, 2.6), 7.8, -4, .2)]),
    V(1178, (KITCHEN - .50, -2.6, 1.85), 5.4, 6, .0, to=5.0, who=("milo",), fs=12),
    V(1200, (0, 0, 0), 1, fs=16, focus=(BURNING, -2, 2), fly=[(1200, (BURNING + .2, .0, 2.8), 13.0, -16, 4.0), (1222, (BURNING + .15, -2.0, 2.35), 7.4, -6, .0), (1254, (BURNING + .15, -2.0, 2.35), 7.0, -5, .0)], who=("milo@1222-1250",)),
    V(1254, (BURNING - .65, -2.7, 1.95), 5.6, 4, -.3, to=4.7, snap=(1255, 1258), who=("milo",), fs=12, shake=((1256, 1284, .16),)),
    V(1287, (BURNING + .85, -2.3, 2.10), 6.2, -8, -.1, to=5.8, focus="fire1", who=("fire1", "fire2"), fs=12),
    V(1305, (BURNING - .30, -2.6, 2.00), 6.2, 6, .0, to=5.8, who=("milo",), fs=14),
    V(1320, (0, 0, 0), 1, fs=14, fly=[(1320, (CORNER - .65, -2.6, 1.15), 4.2, -8, .1), (1350, (CORNER + .0, -2.2, 1.65), 7.2, 6, .5), (1358, (CORNER + .0, -2.2, 1.65), 7.2, 6, .5)], who=("milo",)),
    V(1358, (CORNER + .15, -2.3, 1.70), 6.0, -6, .1, to=5.6, who=("milo",), fs=12),
    V(1386, (CORNER - .05, -2.3, 2.15), 7.0, 4, -.3, to=6.2, snap=(1387, 1390), who=("milo",), fs=14, shake=((1388, 1412, .15),)),
    # both versions: the sign
    V(1416, (SCREENS - .15, -2.6, 2.25), 8.0, -8, .1, to=6.9, snap=(1419, 1426), who=("milo@1422-1446",), fs=14),
    V(1447, (SCREENS - .15, -2.6, 2.35), 7.2, 10, -.9, to=6.7, who=("milo",), fs=14),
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
    mp4_settings(sc, out / "in_this_town_watch_an_ad.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_watch_an_ad_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_watch_an_ad.blend"))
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
