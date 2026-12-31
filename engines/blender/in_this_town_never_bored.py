"""In This Town: "Never say you are bored" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, sixteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with eight more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_never_bored.py -- --version tiktok --out renders
    blender -b -P in_this_town_never_bored.py -- --version shorts --out renders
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
    00.00-01.80  In this town, never say you're bored.
    02.05-04.30  I said it once, and a giant mom handed me a mop.
    04.55-07.05  She said I'm done when I can see my face in the street.
    07.30-10.55  * And it doesn't matter how quiet you say it. Moms hear everything.
    10.80-15.55  * Jax said it in a meeting, so now he's folding laundry. All of it. For the whole city.
    15.80-18.55  The mayor said it on live TV, so now he's vacuuming the beach.
    18.80-22.30  * Dave only yawned, and now he's untangling every Christmas light since nineteen ninety.
    22.55-25.55  * My boss moved to another town just to say it, and she mailed him a broom.
    25.80-28.55  By lunch the whole town was mopping, and she kept finding spots.
    28.80-31.55  * Even the pigeons got chores. That one's on dishes.
    31.80-35.30  * So we took the word out of the dictionary, but then she made us dust the dictionary.
    35.55-38.55  So we pretended to have fun, and she said great, do it twice.
    38.80-41.80  * Grandma told her, you're not my mother, and we all had to leave the room.
    42.05-45.30  * So I hid under my bed, but it was dusty under there, so that was a mistake.
    45.55-49.05  Then I finally saw my face. The town was so clean, it squeaked.
    49.30-52.30  So she sat down and looked around, and there was nothing left to do.
    52.55-54.55  And then she said it. I'm bored.
    54.80-56.55  And that's when her mom showed up.
    56.80-59.80  Now they're both mopping, and honestly, it looks kind of boring.

VOICEOVER, SHORTS
    00.00-01.80  In this town, never say you're bored.
    02.05-04.30  I said it once, and a giant mom handed me a mop.
    04.55-07.05  She said I'm done when I can see my face in the street.
    07.30-10.05  The mayor said it on live TV, so now he's vacuuming the beach.
    10.30-13.05  By lunch the whole town was mopping, and she kept finding spots.
    13.30-16.30  So we pretended to have fun, and she said great, do it twice.
    16.55-20.05  Then I finally saw my face. The town was so clean, it squeaked.
    20.30-23.30  So she sat down and looked around, and there was nothing left to do.
    23.55-25.55  And then she said it. I'm bored.
    25.80-27.55  And that's when her mom showed up.
    27.80-30.80  Now they're both mopping, and honestly, it looks kind of boring.
  He says the word in the last line, and that is why she is standing there in the first one.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 174), (744, 948), (174, 246), (948, 1116), (246, 318), (1116, 1278), (318, 396), (1278, 1440), (396, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_never_bored.py", description="Build and render the short.")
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
    for name, c in (("mirror", "a9cfe0"), ("mud", "5a3f28"), ("foam", "f4fbff"), ("petalr", "ee6f86"), ("noodle", "f0d58a"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "water": (.05, .12, 0), "star": (3.0, .5, 0), "mirror": (0, .03, .85), "foam": (.10, .3, 0),  "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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
PLAZA, CROSS, BEACH, TOWN, SWINGS, SHINE, ROW, LAST = -900, -780, -660, -540, -420, -300, -180, -60
LIBRARY, LAUNDRY, ATTIC, DESERT, DISHES, HALL, KITCHEN, UNDERBED = 60, 180, 300, 420, 540, 660, 780, 900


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
    for i, (x, y, w, d, h, m) in enumerate(((-30, 3, 10, 7, 24, "brickred"), (-18, 0, 9, 7, 18, "creamstone"), (-8, 4, 8, 7, 27, "bluestone"), (1, 0, 9, 7, 20, "stone"),
                                            (11, 4, 9, 7, 25, "creamstone"), (21, 0, 9, 7, 17, "brickred"), (31, 3, 10, 7, 22, "bluestone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 90)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (PLAZA - 3, 36, 0)
    for x, y, z in ((CROSS + 4, 32, 0), (SWINGS - 4, 34, 0), (SHINE + 3, 34, 0), (ROW - 5, 36, 0), (LAST + 4, 34, 0), (DISHES - 2, 32, 0), (HALL + 5, 40, 0)):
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
    return [((X, -5, -.1), (14, 11, .2), floor, .01, None), ((X, y, 4), (14, .4, 8), wall, .01, None), ((X, y - .24, .14), (14, .08, .28), "white", .02, None)]


def window(X, y, z, w=1.7, h=1.9):
    return [((X, y, z), (w, .10, h), "white", .03, None), ((X, y - .04, z), (w - .2, .08, h - .2), "glass", .02, "fit")]


def build_sets():
    r = random.Random(20)
    p = []
    # --- the plaza with the fountain
    X = PLAZA
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 11.0, 3, 2) + lamp(X - 3.0, 4.6)
    p += [((X - 1.5, 6.4, .3), (4.2, 2.6, .6), "stone", .08, None), ((X - 1.5, 6.4, .56), (3.7, 2.1, .12), "water", .02, None), ((X - 1.5, 6.4, 1.1), (.5, .5, 1.2), "stone", .06, None), ((X - 1.5, 6.4, 1.75), (1.7, 1.3, .22), "stone", .06, None), ((X - 1.5, 6.4, 1.9), (1.4, 1.0, .12), "water", .02, None)]
    tree(p, X + 5.6, 7.6, r, "leaves_pink", 1.3)
    # --- the crossing
    X = CROSS
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -1.6, -.05), (120, 7.4, .16), "asphalt", .01, None)] + [((X - 5.6 + k * 1.1, -1.8, .035), (.60, 4.6, .02), "paint", .003, None) for k in range(12)] + shops(X, 7.0, 3, 1)
    p += [((X - 2.6, 2.7, 1.9), (.16, .16, 3.8), "metalb", .03, None), ((X - 2.6, 2.6, 3.7), (.56, .34, 1.4), "metalb", .06, None)] + [((X - 2.6, 2.4, 4.12 - k * .42), (.30, .06, .30), ("red", "yellow", "litgreen")[k], .06, None) for k in range(3)]
    # --- the beach
    X = BEACH
    p += [((X, -1, -.1), (120, 12, .2), "sand", .01, None), ((X, 32, -.12), (160, 54, .2), "water", .01, None)] + [((X - 14 + k * 3.1, 5.0 + (k % 2) * .3, .0), (2.6, .30, .06), "white", .02, None) for k in range(10)]
    palm(p, X - 3.1, 2.6, 1.05)
    palm(p, X + 6.2, 3.2, 1.2)
    p += [((X - 2.5 + k * .34, -1.0, .03), (.34, 1.5, .05), ("red", "white")[k % 2], .01, None) for k in range(4)] + [((X + 3.4, .6, .22), (.6, .6, .44), "yellow", .05, None), ((X + 3.4, .6, .55), (.34, .34, .24), "yellow", .04, None)]
    # --- town square
    X = TOWN
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None), ((X, 13, 4.2), (16, 4, 8.4), "creamstone", .05, None), ((X, 10.7, 8.8), (17, 1.4, .8), "white", .06, None)] + [((X + q, 10.6, 4.2), (.9, .9, 8.4), "white", .12, None) for q in (-7, -4.2, -1.6, 1.6, 4.2, 7)] + [((X + q, 10.95, z), (1.4, .1, 1.9), "glass", .02, "fit") for q in (-5.6, -2.9, 2.9, 5.6) for z in (2.2, 5.8)]
    p += [((X, 10.6, 9.6 + k * .7), (9 - k * 2.1, 1.4, .72), "white", .05, None) for k in range(4)] + [((X, 10.0 - k * .5, .45 - k * .15), (10, .6, .3), "stone", .03, None) for k in range(3)]
    # --- the playground
    X = SWINGS
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, -2, -.02), (9.5, 6.5, .08), "sand", .02, None)] + flowers(X, r, 40, -8, 8, 3.6, 9)
    p += [((X - 2.8, 3.0, 1.4), (1.3, 1.3, 2.8), "red", .05, None), ((X - 2.8, 3.0, 3.0), (1.6, 1.6, .3), "yellow", .05, None)] + [((X - 1.95 + k * .26, 3.0, 2.5 - k * .30), (.34, .9, .30), "kidtop", .05, None) for k in range(8)]
    p += [((X + q, 4.4, 1.9), (.16, .16, 3.8), "yellow", .03, None) for q in (2.6, 6.0)] + [((X + 4.3, 4.4, 3.8), (3.7, .18, .18), "yellow", .03, None)] + [((X + 3.9 + s * .35, 4.4, 2.5), (.04, .04, 2.6), "metal", .005, None) for s in (-1, 1)] + [((X + 3.9, 4.4, 1.2), (.8, .3, .08), "red", .02, None)]
    tree(p, X - 5.6, 6.8, r, "leaves", 1.4)
    # --- the cleanest street in the world
    X = SHINE
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None), ((X, -1.0, -.03), (40, 9.5, .14), "mirror", .01, None)] + shops(X, 6.4, 3, 3) + lamp(X - 3.0, 4.4) + lamp(X + 5.0, 4.4)
    # --- the row of shops that she sits on
    X = ROW
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -5.6, -.05), (120, 3.4, .16), "asphalt", .01, None)]
    for k in range(-3, 4):
        x, m, a = X + 1.6 + k * 3.7, ("rose", "bluestone", "creamstone", "brickred")[k % 4], ("yellow", "red", "roof_green", "lilac", "kidtop")[k % 5]
        p += [((x, 4.6, 1.2), (3.6, 4.0, 2.4), m, .04, None), ((x, 4.6, 2.48), (3.7, 4.2, .20), "white", .04, None), ((x - .7, 2.56, 1.15), (1.5, .1, 1.3), "glass", .02, "fit"), ((x + .9, 2.56, .95), (.9, .1, 1.9), a, .03, None), ((x, 2.3, 2.05), (3.3, .7, .14), a, .04, None)]
    # --- the last street
    X = LAST
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 12.0, 3, 0) + lamp(X - 3.1, 3.6)
    p += [((X + q, 8.6, .35), (2.4, .9, .7), "stone", .05, None) for q in (-5, 6)] + [((X + q + k * .42, 8.6, .85), (.40, .5, .40), ("petalr", "white", "yellow")[k % 3], .08, None) for q in (-5, 6) for k in range(-2, 3)]
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def bookcase(x, y, h=4, w=2.6):
    b = [((x, y, h / 2), (w, .5, h), "spruce", .04, None)]
    for k in range(int(h / .8)):
        z = .10 + k * .8
        b += [((x, y - .24, z + .32), (w - .2, .06, .62), "beard", .01, None)]
        b += [((x - w / 2 + .20 + j * .17, y - .30, z + .28 - (j * 7 + k) % 3 * .03), (.14, .16, .54 - (j * 7 + k) % 3 * .06), ("red", "kidtop", "lime", "yellow", "white", "lilac", "carrot")[(j * 3 + k * 2) % 7], .01, None) for j in range(int((w - .3) / .17))]
    return b


def build_tiktok_sets():
    p = []
    r = random.Random(21)
    # --- the library
    X = LIBRARY
    p += room(X, "wallp", "spruce", 2.6) + bookcase(X - 2.2, 2.0, 4.8, 3.0) + [((X, -3, .02), (5.6, 3.4, .04), "red", .02, None), ((X - 1.0, -.6, .42), (.5, .5, .84), "oak", .04, None)] + [((X - 1.0, -.6, .92 + k * .11), (.46 - k * .04, .40, .10), ("kidtop", "red", "yellow")[k], .01, None) for k in range(3)]
    # --- the laundromat
    X = LAUNDRY
    p += room(X, "kidtop", "checkb") + [((X - 3.0 + k * 1.35, -.1, .75 + j * 1.5), (1.25, .8, 1.42), "white", .06, None) for k in range(5) for j in range(2)]
    for k in range(5):
        for j in range(2):
            p += disc(X - 3.0 + k * 1.35, -.52, .72 + j * 1.5, .86, .08, "metal", .02) + disc(X - 3.0 + k * 1.35, -.57, .72 + j * 1.5, .64, .06, ("bluebill", "scoop", "petal")[(k + j) % 3], .02)
    # --- the attic
    X = ATTIC
    p += room(X, "oak", "spruce") + [((X + s * (3.4 - k * .55), -.6, 4.4 + k * .55), (.6, 2.4, .6), "beard", .03, None) for s in (-1, 1) for k in range(7)] + disc(X + .1, .36, 4.3, 1.5, .10, "white", .02) + disc(X + .1, .28, 4.3, 1.2, .08, "screen", .02)
    p += [((X - 2.6, -.3, .5), (1.3, 1.0, 1.0), "cardboard", .04, None), ((X - 2.5, -.3, 1.35), (1.0, .8, .7), "cardboard", .04, None), ((X - 2.6, -.82, .5), (1.32, .04, .16), "bread", .005, None)]
    # --- another town: there is nothing in it
    X = DESERT
    p += [((X, 10, -.1), (160, 80, .2), "sand", .01, None)]
    for x, y, s in ((-4.0, 8, 1.2), (5.0, 6.5, 1.0), (1.9, 16, 1.5)):
        p += [((X + x, y, 1.5 * s), (.7 * s, .7 * s, 3 * s), "green", .10, None)] + [((X + x + q * .75 * s, y, z * s), (.9 * s, .45 * s, .45 * s), "green", .08, None) for q, z in ((-1, 1.5), (1, 1.9))] + [((X + x + q * 1.05 * s, y, (z + .5) * s), (.45 * s, .45 * s, 1.0 * s), "green", .08, None) for q, z in ((-1, 1.5), (1, 1.9))]
    p += [((X - 16, 40, 4), (22, 10, 8), "brickred", .3, None), ((X - 14, 40, 9), (14, 8, 3), "brickred", .3, None), ((X + 18, 44, 5), (20, 10, 10), "brickred", .3, None), ((X + 19, 44, 11.4), (12, 8, 3), "brickred", .3, None)]
    p += [((X - 1.95 + s * .7, 3.0, 1.1), (.14, .14, 2.2), "oak", .02, None) for s in (-1, 1)] + [((X - 1.95, 2.9, 2.3), (2.1, .14, .9), "oak", .04, None)] + sign("TOWN", X - 1.95, 2.78, 2.3, .11, "white")
    # --- the outdoor sink
    X = DISHES
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None)] + shops(X, 8.0, 3, 1) + lamp(X - 3.0, 3.6)
    p += [((X + 1.0, -1.7, .50), (2.8, 1.1, 1.0), "teal", .05, None), ((X + 1.0, -1.7, 1.05), (2.9, 1.2, .12), "white", .04, None), ((X + 1.1, -1.75, 1.13), (1.3, .75, .06), "water", .02, None), ((X + 1.1, -1.25, 1.45), (.10, .10, .70), "metal", .02, None), ((X + 1.1, -1.45, 1.78), (.10, .46, .10), "metal", .02, None)]
    p += [((X + 2.1 + (k * 7 % 3 - 1) * .03, -1.7, 1.15 + k * .07), (.62, .62, .055), ("white", "kidtop")[k % 5 == 2], .02, None) for k in range(17)]
    # --- in front of the word museum
    X = HALL
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, 0, -.02), (12, 9, .08), "path", .02, None)] + flowers(X, r, 46, -8, 8, 5, 10)
    tree(p, X - 4.6, 7.0, r, "leaves", 1.4)
    tree(p, X + 6.0, 9.0, r, "leaves_pink", 1.4)
    # --- the kitchen where it happened
    X = KITCHEN
    p += room(X, "petal", "checker") + window(X - 1.9, .34, 3.6) + [((X + 1.0, .0, .55), (5.4, .8, 1.1), "roof_green", .04, None), ((X + 1.0, -.05, 1.14), (5.6, 1.0, .10), "white", .02, None), ((X + .3, -.05, 1.5), (.6, .5, .6), "red", .08, None)] + [((X - 1.3 + k * 1.1, -.42, .55), (.96, .05, .84), "mint", .03, None) for k in range(5)]
    # --- under the bed
    X = UNDERBED
    p += room(X, "bluestone", "oak") + window(X + 1.7, .34, 4.2) + [((X - 2.6, .1, 1.0), (1.2, .8, 2.0), "spruce", .04, None), ((X - 2.6, -.05, 2.3), (.5, .4, .6), "lantern", .08, None)]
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
MOM = dict(skin="e8b48c", nose="d79f78", blush="ef8f8f", hair="8a3f2a", brow="6b2f1f", eye="3b6e8c", top="e86f91", trim="fbd3df", legs="e86f91", shoe="6ec3e8", bun=1)
HERMOM = dict(skin="efc6a8", nose="dfae8d", blush="f0a090", hair="dcd8e6", brow="a8a3b8", eye="4a6f5f", top="3f8f8c", trim="bfe3dc", legs="3f8f8c", shoe="f39ab8", bun=1, frames="ffc62e")
AWAY = dict(x=0, y=25, z=-60, big=1)                        # under the ground, where nobody can see
FROZEN = []                                                  # nobody freezes in this one


def frozen(f):
    return any(a <= f <= b for a, b in FROZEN)


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("grandma", GRANDMA, .88), ("boss", BOSS, 1.04), ("girl", GIRL, .95), ("mom", MOM, 1), ("hermom", HERMOM, 1))}
    look = dict(MILO, top="4f86c2", trim="4f86c2", hair="a5672f", brow="a5672f", hood=0, pocket=0, beard=0, frames=None, quiff=1, legs="6b5a48", shoe="2a2622")
    c["dave"] = Actor("Minecraft_Rig_Dave", look, (0, 25, -60), 0, .99)
    c["mayor"] = Actor("Minecraft_Rig_Mayor", dict(BOSS, hat=1, top="5a3a5e", legs="3a2c44", tie="ffc62e"), (0, 25, -60), 0, 1.0)
    milo, jax, grandma, boss, girl, dave, mayor, mom, hermom = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave", "mayor", "mom", "hermom"))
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
    grip = dict(armL=52, armR=52, outL=-22, outR=-22, lean=10)                               # both hands on the mop

    def mop(a, f0, f1, per=6, amp=17):
        """Left, right, left, right. Forever."""
        for i, f in enumerate(range(f0, f1 - per + 1, per)):
            q = 1 if i % 2 else -1
            a.to(f, f + per, "SINE", twist=amp * q, side=-4 * q)

    def talk(a, f0, f1, per=4):
        wave(a, f0, f1, "mouth", .25, 1.1, per)

    # 1 | 0-48 | "In this town, never say you're bored."
    X = PLAZA
    M = X - 1.0
    cut(0, milo, mom)
    place(milo, 0, M, -3.0, yaw=10, turn=22, lean=-6, **scared, armL=90, armR=90, outL=30, outR=30)
    place(mom, 0, X + 1.75, 2.2, 5.0, -8, big=2.9, armL=140, armR=140, outL=16, outR=16, eyes=1.3, brow=.4, angry=16, mouth=1.4, mouthw=1.8, turn=-14, nod=8)
    mom.to(0, 5, "QUAD", z=0)
    mom.to(5, 8, "SINE", sq=.84)
    mom.to(8, 14, sq=1)
    mom.to(9, 13, armL=20, outL=44, armR=96, outR=-6, lean=10, eyes=1.0)                      # you
    talk(mom, 12, 36)
    milo.to(5, 9, "SINE", z=.55, **hands_up)
    milo.to(9, 14, "QUAD", z=0)
    wave(mom, 16, 40, "nod", 6, 16, 4)
    # 2 | 48-108 | "I said it once, and a giant mom handed me a mop."
    cut(48, milo, mom)
    place(milo, 48, M, -3.0, yaw=6, turn=0, armL=30, armR=30, outL=26, outR=26, eyes=1.0, brow=1.1, mouth=.6, mouthw=1.6)
    place(mom, 48, X + 1.6, .2, 0, -10, big=2.0, armR=60, outR=0, armL=20, outL=44, turn=-20, nod=14, eyes=.8, brow=.3, angry=8, mouth=.5, mouthw=1.8)
    milo.to(66, 69, turn=24, nod=-10)
    mom.to(72, 76, "QUART", armR=100, lean=12)
    milo.to(79, 82, "QUART", **grip, nod=8, turn=0, eyes=1.7, brow=1.6, mouth=.4, mouthw=1.0)
    mom.to(84, 88, armR=20, outR=44, lean=0, mouth=.8, mouthw=2.0, brow=.7, angry=0)
    milo.to(94, 98, nod=0, **flat)
    # 3 | 108-174 | "She said I'm done when I can see my face in the street."
    X = CROSS
    cut(108, milo, mom)
    place(milo, 108, X - .90, -3.0, 0, 8, **grip, nod=10, eyes=.8, brow=1.0, mouth=.8, mouthw=1.4)
    mop(milo, 109, 142)
    place(mom, 108, X + 1.6, .4, 0, -8, big=2.0, armL=20, outL=44, armR=60, outR=-10, turn=-16, nod=16, eyes=.8, brow=.3, angry=8, mouth=.5, mouthw=1.8, lean=6)
    talk(mom, 110, 150)
    wave(mom, 116, 152, "armR", 44, 66, 6)
    milo.to(144, 148, twist=0, side=0, lean=20, nod=26, eyes=.5)                              # can I?
    milo.to(158, 162, lean=6, nod=0, **flat)
    mom.to(154, 158, armR=20, outR=44, turn=-10, nod=8, tilt=6)
    # 4 | 174-246 | "The mayor said it on live TV, so now he's vacuuming the beach."
    X = BEACH
    cut(174, milo, mayor, mom)
    place(milo, 174, X - 1.0, -3.0, 0, 8, turn=22, **grip, eyes=1.0, brow=.9, mouth=.3, mouthw=1.3)
    place(mayor, 174, X + 1.0, -1.7, 0, -6, armR=60, outR=20, armL=20, outL=20, eyes=.5, brow=.9, mouth=1.0, mouthw=1.6)
    talk(mayor, 175, 200)
    place(mom, 174, X + 2.3, 8.5, -7, -8, big=2.6, armL=20, armR=20, outL=44, outR=44, eyes=.7, brow=.2, angry=14, mouth=.2, mouthw=1.8, turn=-6, nod=12)
    mom.to(198, 206, "QUART", z=-.6)
    mayor.to(205, 208, z=.35, **scared, armR=128, armL=128, outL=-42, outR=-42)
    mayor.to(208, 212, "QUAD", z=0)
    mayor.to(213, 216, armL=48, armR=48, outL=-16, outR=-16, lean=14, nod=12, eyes=.9, brow=1.2, mouth=.3, mouthw=1.0)
    for i, f in enumerate(range(216, 240, 6)):
        mayor.to(f, f + 6, "SINE", twist=22 if i % 2 else -22, x=X + 1.0 + (.25 if i % 2 else -.25))
    milo.to(222, 226, turn=0, **flat)
    # 5 | 246-318 | "By lunch the whole town was mopping, and she kept finding spots."
    X = TOWN
    cut(246, milo, mom, jax, grandma, girl, boss, dave)
    place(milo, 246, X - 1.0, -3.0, 0, 8, **grip, nod=6, eyes=.7, brow=1.0, mouth=.5, mouthw=1.4)
    mop(milo, 247, 288)
    for k, (a, x, y) in enumerate(((jax, .45, -.9), (girl, 1.9, -.7), (grandma, -.35, 1.6), (boss, 1.1, 1.7), (dave, 2.7, 1.5))):
        place(a, 246, X + x, y, 0, -4, **grip, nod=8, eyes=.8, brow=1.1, mouth=.4, mouthw=1.1)
        mop(a, 247 + k % 2, 316, 6)
    place(mom, 246, X + 1.8, 5.6, 0, -8, big=2.5, armR=70, outR=-10, armL=20, outL=44, nod=20, lean=14, turn=20, eyes=.9, brow=.4, angry=8, mouth=.4, mouthw=1.8)
    mom.to(262, 268, turn=0)
    mom.to(278, 282, "QUART", turn=-24, armR=98, eyes=1.5, mouth=1.2, angry=18)                  # there!
    milo.to(288, 291, twist=0, side=0, nod=26, turn=16, eyes=1.7, brow=1.6)
    milo.to(300, 304, nod=0, turn=0, **flat)
    # 6 | 318-396 | "So we pretended to have fun, and she said great, do it twice."
    X = SWINGS
    cut(318, milo, jax, mom)
    place(milo, 318, X - 1.0, -3.0, 0, 6, **grip, eyes=.8, brow=1.0, mouth=1.2, mouthw=2.1)
    place(jax, 318, X + .45, -2.0, 0, -6, **grip, eyes=.8, brow=1.0, mouth=1.2, mouthw=2.1)
    for a, d in ((milo, 0), (jax, 0)):
        for i, f in enumerate(range(319, 355, 6)):
            q = 1 if i % 2 else -1
            a.to(f, f + 3, "SINE", z=.24, twist=24 * q, tilt=12 * q, legL=26 * q, legR=-26 * q)
            a.to(f + 3, f + 6, "QUAD", z=0)
        a.to(356, 359, twist=0, tilt=0, legL=0, legR=0, turn=20, nod=-12)
    place(mom, 318, X + 2.0, 3.0, 0, -8, big=2.4, armL=20, armR=20, outL=44, outR=44, nod=16, eyes=.6, brow=.2, angry=10, mouth=.2, mouthw=1.8, turn=-10)
    mom.to(350, 354, angry=0, eyes=.8, brow=1.0, mouth=1.1, mouthw=2.2, armL=126, armR=126, outL=-34, outR=-34)
    talk(mom, 354, 372)
    for a in (milo, jax):
        a.to(371, 374, turn=0, nod=20, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
        a.to(382, 386, nod=0, **flat)
    # 7 | 396-486 | "Then I finally saw my face. The town was so clean, it squeaked."
    X = SHINE
    cut(396, milo)
    place(milo, 396, X - .35, -3.0, 0, 0, **grip, nod=26, eyes=1.0, brow=.6, mouth=.3, mouthw=1.2)
    mop(milo, 397, 410)
    milo.to(412, 416, twist=0, side=0, nod=30, eyes=1.7, brow=1.6, mouth=1.0, mouthw=1.8)
    milo.to(434, 438, nod=0, lean=-6, **{**hands_up, "eyes": .8, "brow": 1.2, "mouth": 1.4, "mouthw": 2.2})
    for f in (440, 451, 462, 473):
        milo.to(f, f + 5, z=.42)
        milo.to(f + 5, f + 9, "QUAD", z=0)
    # 8 | 486-564 | "So she sat down and looked around, and there was nothing left to do."
    X = ROW
    cut(486, milo, mom)
    place(milo, 486, X - 1.0, -3.0, 0, 10, turn=22, nod=-14, eyes=.9, brow=.9, mouth=.5, mouthw=2.0, armL=20, armR=20)
    sit = dict(big=2.3, legL=82, legR=82)
    place(mom, 486, X + 1.6, 3.6, 2.4, -6, armL=30, armR=30, outL=14, outR=14, eyes=1.0, brow=.5, mouth=.3, mouthw=1.4, **sit)
    mom.to(486, 494, "QUAD", z=1.05)
    mom.to(494, 497, "SINE", sq=.90)
    mom.to(497, 503, sq=1)
    mom.to(505, 511, "SINE", turn=-34, nod=8)
    mom.to(518, 525, "SINE", turn=30)
    mom.to(533, 539, "SINE", turn=0, nod=18, eyes=.6, brow=.9, mouth=.2)
    wave(mom, 540, 564, "legL", 70, 88, 6)
    wave(mom, 543, 564, "legR", 88, 70, 6)
    milo.to(530, 534, eyes=1.3, brow=1.4, mouth=.3, mouthw=1.0)
    # 9 | 564-618 | "And then she said it. I'm bored."
    cut(564, milo, mom)
    place(milo, 564, X - 1.0, -3.0, 0, 10, turn=22, nod=-14, eyes=1.4, brow=1.4, mouth=.3, mouthw=1.0, armL=20, armR=20)
    place(mom, 564, X + 1.6, 3.6, 1.05, -6, armL=108, outL=-24, armR=20, outR=20, tilt=12, nod=12, eyes=.45, brow=.6, mouth=.2, mouthw=1.4, **sit)       # chin in hand
    talk(mom, 588, 602, 7)
    milo.to(596, 599, lean=-12, **scared, **hands_up)
    mom.to(604, 607, "QUART", armL=132, armR=132, outL=8, outR=8, tilt=0, nod=4, eyes=1.9, brow=1.8, mouth=.2, mouthw=1.0)       # both hands on her mouth
    # 10 | 618-666 | "And that's when her mom showed up."
    cut(618, milo, mom, hermom)
    place(milo, 618, X - 1.0, -3.0, 0, 10, turn=22, nod=-20, **scared, armL=30, armR=30)
    place(mom, 618, X + 1.75, 3.6, 1.05, -6, armL=60, armR=60, outL=20, outR=20, turn=-10, eyes=1.9, brow=1.8, mouth=.5, mouthw=1.0, **sit)
    place(hermom, 618, X + .5, 13, 16, -4, big=6.2, armL=30, armR=30, outL=40, outR=40, eyes=.8, brow=.1, angry=18, mouth=.4, mouthw=1.8, nod=16)
    hermom.to(618, 628, "QUAD", z=0)
    hermom.to(628, 631, "SINE", sq=.90)
    hermom.to(631, 638, sq=1)
    talk(hermom, 640, 664)
    mom.to(628, 631, z=1.45)
    mom.to(631, 635, "QUAD", z=1.05, turn=0, nod=-6)
    milo.to(628, 631, z=.4)
    milo.to(631, 635, "QUAD", z=0)
    # 11 | 666-744 | "Now they're both mopping, and honestly, it looks kind of boring."
    X = LAST
    cut(666, milo, mom, hermom)
    place(mom, 666, X + .75, 1.0, 0, -4, big=2.0, **grip, nod=14, eyes=.7, brow=1.1, mouth=.3, mouthw=1.2)
    place(hermom, 666, X + 3.3, 5.6, 0, -8, big=3.2, **grip, nod=14, eyes=.7, brow=.4, mouth=.3, mouthw=1.4)
    mop(mom, 667, 730, 7)
    mop(hermom, 668, 730, 7)
    place(milo, 666, X - 1.0, -2.75, -.22, 14, legL=80, legR=80, armR=64, outR=-10, armL=20, outL=30, turn=6, eyes=.7, brow=.8, mouth=.7, mouthw=2.1)
    talk(milo, 668, 726)
    milo.to(722, 725, turn=0, eyes=.6, tilt=6)
    milo.to(731, 734, "QUART", armR=132, outR=8, armL=132, outL=8, tilt=0, eyes=2.0, brow=1.9, mouth=.2, mouthw=.8)              # oh no
    for a in (mom, hermom):
        a.to(731, 735, "QUART", twist=0, side=0, turn=-22, nod=16, angry=18, eyes=1.1, brow=.1, mouth=.2, mouthw=2.0)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-828 | "And it doesn't matter how quiet you say it. Moms hear everything."
    X = LIBRARY
    cut(744, milo, mom)
    place(milo, 744, X - 1.0, -3.0, 0, 8, turn=-14, armL=112, outL=-10, eyes=.8, brow=1.0, mouth=.2, mouthw=.8, lean=8)
    talk(milo, 756, 776, 5)
    milo.to(746, 752, turn=14)
    place(mom, 744, X + 1.45, .9, -3.6, -8, big=1.85, armR=122, outR=-40, armL=20, outL=44, turn=-18, eyes=1.7, brow=1.2, mouth=.3, mouthw=1.2, nod=4, tilt=-10)
    mom.to(788, 793, "QUART", z=.95)
    mom.to(804, 808, eyes=.8, brow=.2, angry=16, mouth=.8, mouthw=2.0, tilt=0)
    milo.to(790, 793, lean=-12, turn=22, **scared, **hands_up)
    milo.to(812, 816, **{**calm, **flat})
    # 828-942 | "Jax said it in a meeting, so now he's folding laundry. All of it. For the whole city."
    X = LAUNDRY
    cut(828, milo, jax, mom)
    place(jax, 828, X + .75, -1.6, 0, -4, armL=62, armR=62, outL=-10, outR=-10, nod=14, eyes=.8, brow=1.2, mouth=.4, mouthw=1.2)
    wave(jax, 829, 874, "outL", -24, 20, 5)
    wave(jax, 829, 874, "outR", -24, 20, 5)
    place(milo, 828, X - 1.05, -3.0, 0, 10, turn=22, armL=80, armR=80, outL=-6, outR=-6, eyes=1.0, brow=1.0, mouth=.4, mouthw=1.5)
    jax.to(876, 880, nod=-20, turn=10, eyes=1.8, brow=1.7, mouth=1.0, armL=128, armR=128, outL=-42, outR=-42)
    jax.to(904, 908, nod=0, turn=0, armL=20, armR=20, outL=40, outR=40, **flat)
    milo.to(882, 886, nod=-14, **{**scared, "mouth": .6})
    milo.to(916, 920, nod=0, turn=0, **flat)
    # 942-1038 | "Dave only yawned, and now he's untangling every Christmas light since nineteen ninety."
    X = ATTIC
    cut(942, milo, dave)
    place(dave, 942, X + 1.05, -2.0, 0, -8, armL=20, armR=20, outL=30, outR=30, eyes=.9, brow=1.4, mouth=.6, mouthw=1.4, turn=-10)
    wave(dave, 944, 1030, "yaw", -20, 6, 9)
    wave(dave, 946, 1030, "outL", 20, 46, 5)
    place(milo, 942, X - 1.05, -3.0, 0, 12, turn=20, armL=88, armR=80, outL=-4, outR=-10, eyes=.9, brow=1.0, mouth=.5, mouthw=1.5)
    for f in (952, 968, 984):
        milo.to(f, f + 4, "QUART", lean=-14)
        milo.to(f + 6, f + 11, "SINE", lean=4)
    milo.to(1008, 1012, lean=0, turn=0, **flat)
    # 1038-1122 | "My boss moved to another town just to say it, and she mailed him a broom."
    X = DESERT
    cut(1038, boss, milo)
    place(boss, 1038, X + 1.0, -2.4, 0, -6, armL=20, armR=20, outL=40, outR=40, eyes=.8, brow=1.0, mouth=.8, mouthw=2.0, turn=-6)
    talk(boss, 1050, 1072)
    boss.to(1080, 1083, "QUART", lean=-10, **scared, **hands_up)
    boss.to(1104, 1108, **{**calm, **flat})
    place(milo, 1038, X - 1.0, -3.0, 0, 10, turn=20, armR=110, outR=-10, eyes=.8, brow=.9, mouth=.7, mouthw=2.0)
    wave(milo, 1040, 1072, "armR", 100, 126, 5)
    milo.to(1082, 1086, armR=20, eyes=1.6, brow=1.5, mouth=.4, mouthw=1.0)
    milo.to(1106, 1110, **{**calm, **flat})
    # 1122-1188 | "Even the pigeons got chores. That one's on dishes."
    X = DISHES
    cut(1122, milo)
    place(milo, 1122, X - 1.05, -3.0, 0, 10, turn=20, nod=0, armL=30, armR=30, eyes=1.0, brow=.9, mouth=.6, mouthw=1.6)
    milo.to(1150, 1154, armL=92, outL=-4)
    milo.to(1168, 1172, turn=0, **flat)
    # 1188-1278 | "So we took the word out of the dictionary, but then she made us dust the dictionary."
    X = HALL
    cut(1188, milo, jax, mom)
    place(milo, 1188, X - 1.05, -3.0, 0, 14, turn=16, armL=112, armR=112, outL=-8, outR=-8, eyes=.8, brow=.3, angry=8, mouth=.7, mouthw=1.9)
    place(jax, 1188, X + 2.75, -2.5, 0, -24, turn=-10, armL=112, armR=112, outL=-8, outR=-8, eyes=.8, brow=.3, angry=8, mouth=.7, mouthw=1.9)
    for a in (milo, jax):
        a.to(1204, 1208, "QUART", lean=-14, armL=60, armR=60, mouth=1.2, brow=1.0, angry=0)
        a.to(1212, 1216, lean=0, armL=128, armR=128, outL=-42, outR=-42, mouthw=2.1)
    place(mom, 1188, X + 1.2, 3.2, -7.5, -6, big=2.3, armL=20, armR=20, outL=44, outR=44, nod=20, eyes=.8, brow=.2, angry=16, mouth=.4, mouthw=1.8)
    mom.to(1230, 1237, "QUART", z=1.35)
    for a, t in ((milo, 16), (jax, -10)):
        a.to(1237, 1240, armL=20, armR=20, outL=10, outR=10, turn=t, nod=-16, eyes=1.7, brow=1.6, mouth=.4, mouthw=1.0)
        a.to(1250, 1253, nod=0, armL=112, outL=-10, **flat)
        wave(a, 1254, 1278, "armL", 96, 126, 4)
    # 1278-1356 | "Grandma told her, you're not my mother, and we all had to leave the room."
    X = KITCHEN
    cut(1278, milo, jax, grandma, mom)
    place(mom, 1278, X + 1.75, -1.5, 0, -14, big=1.8, armL=20, armR=20, outL=44, outR=44, nod=20, turn=-14, eyes=.8, brow=.1, angry=18, mouth=.2, mouthw=1.8)
    place(grandma, 1278, X + .25, -2.4, 0, 40, turn=10, nod=-20, armL=110, outL=0, armR=20, outR=44, eyes=.9, brow=.1, angry=18, mouth=1.0, mouthw=1.8)
    talk(grandma, 1280, 1312)
    wave(grandma, 1280, 1312, "armL", 96, 118, 4)
    mom.to(1304, 1308, eyes=1.8, brow=1.7, angry=0, mouth=1.2, mouthw=1.0, lean=-8)
    place(milo, 1278, X - 1.05, -3.0, 0, 10, turn=20, eyes=1.2, brow=1.3, mouth=.3, mouthw=1.0)
    place(jax, 1278, X - .95, -1.5, 0, 10, turn=20, eyes=1.2, brow=1.3, mouth=.3, mouthw=1.0)
    milo.to(1308, 1311, lean=-10, **scared, **hands_up)
    jax.to(1308, 1311, lean=-10, **scared, **hands_up)
    milo.to(1318, 1322, **{**calm, **flat})
    milo.walk(1328, 1352, X - 3.9, -3.0, step=4)
    jax.walk(1322, 1344, X - 4.2, -1.5, step=4)
    # 1356-1440 | "So I hid under my bed, but it was dusty under there, so that was a mistake."
    X = UNDERBED
    cut(1356, milo, mom)
    place(milo, 1356, X - .70, -2.9, -.62, 6, legL=84, legR=84, armL=30, armR=30, nod=0, turn=-16, eyes=1.1, brow=1.1, mouth=.3, mouthw=1.2, tilt=0)
    milo.to(1374, 1380, turn=22, eyes=1.0)
    milo.to(1392, 1396, turn=26, nod=8, eyes=1.7, brow=1.6)
    place(mom, 1356, X + .75, -1.0, -5, -4, big=1.9, armL=150, armR=150, outL=6, outR=6, nod=20, eyes=.8, brow=.2, angry=16, mouth=.7, mouthw=2.0)
    mom.to(1406, 1413, "QUART", z=0)
    milo.to(1409, 1412, turn=14, nod=-20, **{**scared, "mouth": 1.0})
    milo.to(1426, 1430, turn=0, nod=0, **flat)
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
        "Y": ("101", "101", "111", "010", "010"), "C": ("111", "100", "100", "100", "111"), "E": ("111", "100", "110", "100", "111"), "N": ("101", "111", "111", "111", "101"), "R": ("110", "101", "110", "101", "101"), "V": ("101", "101", "101", "101", "010"),
        "9": ("111", "101", "111", "001", "001"), " ": ("000",) * 5}


def held(boxes):
    """Boxes that face the camera, turned into the space of a bone (x side, y up, z front)."""
    return [((x, z, -y), (a, c, b), m, bev, uv) for (x, y, z), (a, b, c), m, bev, uv in boxes]


def beat(f0, f1, step, a, b):
    """Keys that go back and forth between two values."""
    return tuple((f, (a, b)[j % 2]) for j, f in enumerate(range(f0, f1 + 1, step)))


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


CURL = "kidtop"


def mop_boxes(s=1.0, col="kidtop", hair="white"):
    """Origin = the wet end, handle straight up (bone space: y is up)."""
    b = [((0, .56, 0), (.055, 1.00, .055), "oak", .01, None), ((0, .10, 0), (.26, .08, .16), col, .02, None)]
    return b + [((-.16 + k * .064, 0, dz), (.058, .16 - .02 * (k % 2), .09), hair, .015, None) for k in range(6) for dz in (-.06, .05)]


def mop_for(who, *sp, col="kidtop", hair="white"):
    return hold(build_boxes("Mop", mop_boxes(1, col, hair)), who, "Torso", (0, -.60, .60), (-.24, 0, .0), *sp)


def splash(f0, f1, x, y, step=12, n=5, w=.5):
    for k, f in enumerate(range(f0, f1 - 8, step)):
        s = w if k % 2 else -w
        drops("foam", n, f, 0, (x + s * .4, y, .08), (x + s * 1.6, y - .2, .03), (.08, .08, .08), (.4, .3, 0), .35, k, 8, f0, f1)


def bucket(name="Bucket", col="yellow"):
    return build_boxes(name, [((0, 0, .22), (.50, .50, .44), col, .06, None), ((0, 0, .43), (.42, .42, .05), "foam", .02, None), ((-.10, .06, .50), (.16, .16, .14), "foam", .05, None), ((.10, -.05, .49), (.13, .13, .11), "foam", .04, None)])


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, grandma, girl, boss, dave, mayor, mom, hermom = (cast[n] for n in ("milo", "jax", "grandma", "girl", "boss", "dave", "mayor", "mom", "hermom"))
    # what makes a mom: curlers and an apron
    for who, col, ap in ((mom, "kidtop", "white"), (hermom, "petalr", "cream")):
        hold(build_boxes("Curlers", [((x, .56 - abs(z) * .12, z), (.17, .15, .17), col, .05, None) for x in (-.20, .20) for z in (-.16, .05, .20)] + [((s * .27, y, .02), (.13, .17, .20), col, .05, None) for s in (-1, 1) for y in (.20, .38)] + [((0, .55, .20), (.17, .15, .17), col, .05, None)]), who, "Head", (0, 0, 0), (0, 0, 0), 0, END)
        hold(build_boxes("Apron", [((0, .34, .135), (.30, .30, .03), ap, .01, None), ((0, .04, .14), (.44, .34, .035), ap, .01, None), ((0, .06, .165), (.20, .14, .02), col, .01, None)] + [((s * .13, .57, .12), (.05, .20, .04), ap, .005, None) for s in (-1, 1)]), who, "Torso", (0, 0, 0), (0, 0, 0), 0, END)
    # 1: she heard that
    X = PLAZA
    for k, m in enumerate(("stone", "foam", "tile")):
        dust(5, (X + 1.5, .6 - k * .5, .1), 16, 4.2, .28, m, k)
    crack = build_boxes("Crack", [((math.cos(a) * d, math.sin(a) * d * .8, .012), (.55 - d * .1, .13, .02), "metalb", .003, None) for a in (0, .8, 1.7, 2.5, 3.3, 4.1, 5.0, 5.7) for d in (1.0, 1.6, 2.2)])
    crack.location = (X + 1.75, 1.6, 0)
    show(crack, 5, 48)
    # 2: the mop
    big = build_boxes("Drop_mop", mop_boxes())
    keyvec(big, "location", [(48, (X + .55, -2.1, 2.10), L), (72, (X + .55, -2.1, 2.15), "QUART"), (79, (X - .95, -3.55, .15), C)])
    keys(big, "rotation_euler", 0, [(48, math.radians(90), C)])
    keys(big, "rotation_euler", 1, [(48, .5, L), (72, .4, "QUART"), (79, 0, C)])
    show(big, 48, 79)
    mop_for(milo, (79, 174), (174, 396), (396, 434))
    dust(79, (X - 1.0, -3.6, .7), 12, 1.3, .12, "foam", 3)
    b = bucket()
    keyvec(b, "location", [(48, (X + .35, -3.2, 5.0), C), (84, (X + .35, -3.2, 5.0), "QUAD"), (90, (X + .35, -3.2, 0), C)])
    show(b, 84, 108)
    dust(90, (X + .35, -3.4, .4), 14, 1.2, .12, "foam", 4)
    # 3: the street
    X = CROSS
    b = bucket()
    b.location = (X + .45, -3.0, .03)
    show(b, 108, 174)
    splash(110, 144, X - 1.0, -3.7)
    wet = build_boxes("Wet", [((0, 0, .045), (1.7, .8, .012), "mirror", .003, None), ((.2, -.35, .046), (1.0, .5, .012), "mirror", .003, None)])
    wet.location = (X - .95, -3.65, 0)
    grow(wet, [(108, .2, L), (142, 1, C)])
    show(wet, 108, 174)
    # 4: live from the beach
    X = BEACH
    tv = [((0, 0, 1.30 + s * .98), (2.3, .22, .24), "metalb", .05, None) for s in (-1, 1)] + [((s * 1.05, 0, 1.30), (.24, .22, 2.0), "metalb", .05, None) for s in (-1, 1)] + [((s * .7, 0, .16), (.16, .4, .32), "metalb", .03, None) for s in (-1, 1)]
    tv += [((s * .30, 0, 2.66), (.05, .05, .60), "metal", .01, None) for s in (-1, 1)] + [((-.62, -.14, 2.02), (.66, .05, .30), "red", .02, None)] + sign("LIVE", -.62, -.18, 2.02, .036, "white")
    t = build_boxes("Drop_tv", tv)
    keyvec(t, "location", [(174, (X + 1.0, -2.3, 0), C), (204, (X + 1.0, -2.3, 0), "QUAD"), (212, (X + 1.0, -2.3, 6.5), C)])
    show(t, 174, 212)
    hold(build_boxes("Mic", [((0, 0, .10), (.08, .08, .30), "metalb", .02, None), ((0, 0, .30), (.15, .15, .16), "shadow", .05, None)]), mayor, "Arm.R", (0, -.68, .04), (math.radians(20), 0, 0), 174, 205)
    hold(build_boxes("Vacuum", [((0, .55, .0), (.07, 1.15, .07), "metal", .02, None), ((0, .55, .07), (.24, .55, .20), "red", .06, None), ((0, .02, .05), (.52, .14, .30), "red", .04, None), ((0, .04, .21), (.40, .06, .03), "headlight", .01, None)]), mayor, "Torso", (0, -.60, .62), (-.26, 0, 0), 212, 246)
    dust(212, (X + 1.0, -2.6, .2), 12, 1.4, .12, "sand", 5)
    drops("sand", 34, 214, 1, (X + 1.7, -3.6, .05), (X + 1.0, -2.6, .3), (.09, .09, .09), (1.4, .8, 0), .5, 6, 9, 212, 246)
    dust(200, (X + 2.2, 6.6, .3), 26, 5.0, .4, "foam", 6)
    # 5: everybody
    X = TOWN
    for a, col in ((jax, "red"), (girl, "yellow"), (grandma, "lilac"), (boss, "lime"), (dave, "carrot")):
        mop_for(a, 246, 318, col=col)
    splash(247, 288, X - 1.0, -3.7)
    splash(247, 316, X + .45, -1.6)
    splash(249, 316, X + 1.9, -1.4)
    glass = [((math.cos(k * math.pi / 4) * .30, 0, .62 + math.sin(k * math.pi / 4) * .30), (.17, .08, .17), "gold", .03, None) for k in range(8)] + [((0, 0, .62), (.44, .02, .44), "screen", .01, None), ((0, 0, .10), (.09, .09, .48), "oak", .02, None)]
    spot = build_boxes("Spot", [((0, 0, .02), (.44, .30, .03), "mud", .005, None), ((.12, .10, .02), (.26, .24, .034), "mud", .005, None)])
    spot.location = (X - .45, -3.75, 0)
    show(spot, 246, 318)
    ring = build_boxes("Spot_ring", [((math.cos(k * math.pi / 8) * .58, math.sin(k * math.pi / 8) * .44, .03), (.20, .14, .04), "litred", .01, None) for k in range(16)])
    ring.location = (X - .42, -3.72, 0)
    grow(ring, [(282, 2.4, "QUART"), (287, 1, L), (293, 1.2, L), (299, 1, L), (305, 1.2, L), (311, 1, C)])
    show(ring, 282, 318)
    # 6: twice
    X = SWINGS
    mop_for(jax, 318, 396, col="red")
    splash(319, 356, X - 1.0, -3.7)
    splash(319, 356, X + .45, -2.7)
    r = random.Random(4)
    for k in range(34):                                                                    # it was clean for a second
        s = r.uniform(.18, .46)
        x, y = X + r.uniform(-1.9, 2.4), r.uniform(-4.4, -2.9)
        o = build_boxes("Drop_mud", [((0, 0, s * .3), (s, s, s * .6), "mud", .04, None), ((s * .3, .02, s * .2), (s * .7, s * .8, s * .36), "dirt", .03, None)])
        f = 361 + k // 4
        keyvec(o, "location", [(f, (X + 2.0 + (x - X - 2) * .3, 1.0, 5.6), "QUAD"), (f + 9, (x, y, 0), C)])
        show(o, f, 396)
    dust(371, (X, -3.6, .1), 20, 2.4, .20, "mud", 7)
    # 7: look at that
    X = SHINE
    splash(397, 410, X - .35, -3.7)
    r = random.Random(9)
    for k in range(34):                                                                    # squeaky
        x, y, z, f = X + r.uniform(-2.4, 2.9), r.uniform(-4.2, 4), r.uniform(.2, 5.2), r.randint(414, 476)
        q = r.uniform(.7, 1.3)
        o = build_boxes("Drop_star", [((0, 0, 0), (.07, .04, .50), "spark", .01, None), ((0, 0, 0), (.50, .04, .07), "spark", .01, None), ((0, 0, 0), (.17, .05, .17), "white", .02, None)])
        o.location = (x, y, z)
        grow(o, [(f, .01, "BACK"), (f + 4, q, "SINE"), (f + 11, .01, C)])
        show(o, f, f + 11)
    dust(436, (X - .35, -3.4, 1.0), 16, 2.0, .10, "spark", 8)
    down = build_boxes("Drop_mop2", mop_boxes())
    keyvec(down, "location", [(434, (X - .1, -3.4, .2), "QUAD"), (443, (X + .9, -3.2, .10), C)])
    keys(down, "rotation_euler", 0, [(434, math.radians(90), C)])
    keys(down, "rotation_euler", 1, [(434, .3, "QUAD"), (443, 1.55, C)])
    show(down, 434, 486)
    # 8 + 9 + 10: nothing left to do
    X = ROW
    dust(494, (X + 1.6, 2.4, 2.4), 18, 3.0, .20, "cloud", 9)
    lean_ = build_boxes("Mop_rest", mop_boxes())
    lean_.location, lean_.rotation_euler = (X - 2.15, 1.7, .1), (math.radians(82), 0, 0)
    show(lean_, 486, 666)
    q = random.Random(3)
    weed = build_boxes("Tumble", [((q.uniform(-.26, .26), q.uniform(-.26, .26), q.uniform(-.26, .26)), (q.uniform(.1, .5), .05, .05) if k % 3 == 0 else (.05, q.uniform(.1, .5), .05) if k % 3 == 1 else (.05, .05, q.uniform(.1, .5)), "bread", .01, None) for k in range(44)])
    keyvec(weed, "location", [(f, (X + 3.4 - (f - 512) * .11, -2.0, .38 + .34 * abs(math.sin((f - 512) * .21))), L) for f in range(512, 565, 3)])
    keys(weed, "rotation_euler", 1, [(512, 0, L), (564, -13, C)])
    show(weed, 512, 564)
    dust(604, (X + 1.5, 1.6, 4.4), 10, 1.6, .16, "white", 10)
    for k, m in enumerate(("concrete", "stone", "cloud")):
        dust(628, (X + .9, 9.6 - k, 1.6), 18, 7.5, .62, m, 11 + k)
    # 11: at last, a day off
    X = LAST
    mop_for(mom, 666, SHORT, col="red")
    mop_for(hermom, 666, SHORT, col="yellow")
    splash(668, 730, X + .75, -.3, 14, 8, 1.2)
    splash(675, 730, X + 3.3, 3.6, 14, 8, 1.6)
    chair = [((0, -.10, .38), (.86, 1.1, .10), "red", .03, None), ((0, .36, .86), (.86, .12, .95), "red", .03, None)] + [((k * .20, .29, .86), (.09, .04, .90), "white", .01, None) for k in (-1, 1)] + [((s * .38, y, .17), (.09, .09, .34), "oak", .02, None) for s in (-1, 1) for y in (-.5, .3)]
    c = build_boxes("Beach_chair", chair)
    c.location, c.rotation_euler = (X - 1.0, -2.70, 0), (0, 0, math.radians(14))
    show(c, 666, SHORT)
    soda = [((0, 0, .10), (.19, .19, .32), "lime", .03, None), ((.04, 0, .32), (.04, .04, .24), "white", .005, None), ((-.06, 0, .28), (.16, .16, .05), "red", .02, None)]
    hold(build_boxes("Soda", soda), milo, "Arm.R", (0, -.70, .10), (math.radians(72), 0, 0), 666, 733)
    fall = build_boxes("Drop_soda", soda)
    keyvec(fall, "location", [(733, (X - 1.4, -3.4, .75), "QUAD"), (739, (X - 1.45, -3.6, .1), C)])
    keys(fall, "rotation_euler", 1, [(733, 0, L), (739, 1.5, C)])
    show(fall, 733, SHORT)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, grandma, boss, dave, mom = (cast[n] for n in ("milo", "jax", "grandma", "boss", "dave", "mom"))
    # shh
    X = LIBRARY
    shelf = build_boxes("Shelf", [((c_[0], c_[1], c_[2]), s, m, b, uv) for c_, s, m, b, uv in bookcase(0, 0, 3.2, 2.9)])
    shelf.location = (X + 1.45, 0, 0)
    keys(shelf, "rotation_euler", 1, [(786, 0, L), (789, .05, L), (792, -.05, L), (796, .03, L), (800, 0, C)])
    dust(789, (X + 1.45, -.3, 3.3), 16, 2.2, .22, "wax", 20)
    q = random.Random(5)
    for k in range(9):
        o = build_boxes("Drop_book", [((0, 0, 0), (.40, .12, .52), ("red", "kidtop", "lime", "yellow")[k % 4], .02, None), ((.02, 0, 0), (.38, .08, .54), "white", .005, None)])
        x, f = X + 1.45 + q.uniform(-1.3, 1.3), 789 + k // 2
        keyvec(o, "location", [(f, (x, -.3, 3.2), "QUAD"), (f + 5, (x + q.uniform(-.2, .2), -.9, 3.6), "QUAD"), (f + 14, (x + q.uniform(-.4, .4), -1.6 - q.uniform(0, .5), .15), C)])
        keys(o, "rotation_euler", 0, [(f, 0, L), (f + 14, q.uniform(3, 7), C)])
        show(o, f, 828)
    hold(build_boxes("Ear_horn", [((0, 0, k * .12), (.14 + k * .07, .14 + k * .07, .13), "gold", .02, None) for k in range(5)]), mom, "Arm.R", (.05, -.66, .06), (0, 0, 0), 744, 828)
    # all of it
    X = LAUNDRY
    table = build_boxes("Table", [((0, 0, .72), (2.2, .8, .10), "white", .03, None)] + [((s * .95, 0, .34), (.10, .6, .68), "metal", .02, None) for s in (-1, 1)])
    table.location = (X + .85, -2.3, 0)
    show(table, 828, 942)
    q, cols = random.Random(8), ("red", "kidtop", "yellow", "lime", "petalr", "white", "carrot", "lilac")
    for k in range(7):                                                                      # what he has folded so far
        o = build_boxes("Folded", [((0, 0, 0), (.44, .36, .09), cols[k], .03, None)])
        o.location = (X + 1.60, -2.35, .82 + k * .09)
        show(o, 828 + (0 if k < 3 else (k - 2) * 9), 942)
    hold(build_boxes("Shirt", [((0, -.05, .12), (.56, .07, .56), "kidtop", .03, None), ((0, .0, .30), (.78, .07, .20), "kidtop", .03, None)]), jax, "Torso", (0, .10, .56), (math.radians(20), 0, 0), 828, 877)
    hold(build_boxes("Sock", [((0, 0, .02), (.14, .14, .34), "white", .03, None), ((0, -.10, -.12), (.14, .30, .13), "white", .03, None), ((0, 0, .12), (.15, .15, .05), "red", .01, None)]), milo, "Arm.L", (0, -.70, .06), (math.radians(60), 0, 0), 828, 942)
    for k in range(120):                                                                    # and here is the city
        s = q.uniform(.26, .52)
        row = q.random()
        x, z = X + .85 + q.uniform(-1.7, 1.9) * (1 - row * .55), row * 1.75
        y = -1.15 + q.uniform(-.25, .6) if k % 3 else -2.75 - q.uniform(0, .5)
        z = z if k % 3 else row * .45
        o = build_boxes("Drop_clothes", [((0, 0, 0), (s * 1.2, s, s * .34), cols[k % 8], .05, None), ((s * .2, .02, s * .16), (s * .8, s * .8, s * .2), cols[k % 8], .04, None)])
        f = 878 + int(row * 34) + k % 5
        keyvec(o, "location", [(f, (x + q.uniform(-.3, .3), y, 7.5), "QUAD"), (f + 9, (x, y, z + .10), C)])
        keys(o, "rotation_euler", 2, [(f, q.uniform(-4, 4), L), (f + 9, q.uniform(-.7, .7), C)])
        keys(o, "rotation_euler", 1, [(f, q.uniform(-3, 3), L), (f + 9, q.uniform(-.3, .3), C)])
        show(o, f, 942)
    # since nineteen ninety
    X = ATTIC
    lit = ("litred", "litgreen", "lityellow", "litblue", "litpurple")
    wrap = []
    for k in range(120):                                                                    # round and round Dave
        a, h = k * .42, k / 120
        rx, ry = (.50, .30)
        wrap.append(((math.cos(a) * rx, -.55 + h * 1.10, math.sin(a) * ry + .02), (.22, .05, .16) if abs(math.sin(a)) > .7 else (.10, .05, .24), "green", .01, None))
        if k % 4 == 0:
            wrap.append(((math.cos(a) * (rx + .06), -.55 + h * 1.10 + .03, math.sin(a) * (ry + .07) + .02), (.10, .12, .10), lit[(k // 4) % 5], .03, None))
    hold(build_boxes("Wrapped", wrap), dave, "Torso", (0, 0, 0), (0, 0, 0), 942, 1038)
    q = random.Random(12)
    heap = []
    for k in range(230):
        a, d, h = q.uniform(0, 6.28), q.uniform(0, 1) ** .5, q.random()
        w = 1.35 * (1 - h * .72) * d
        c_ = (math.cos(a) * w, math.sin(a) * w * .6, .08 + h * 2.7 * (1 - d * .45))
        heap.append((c_, (q.uniform(.3, .7), .06, .06) if k % 3 else (.06, .06, q.uniform(.3, .6)), "green", .01, None))
        if k % 3 == 0:
            heap.append(((c_[0], c_[1] - .10, c_[2] + .05), (.13, .13, .16), lit[k % 5], .04, None))
    h_ = build_boxes("Heap", heap)
    h_.location = (X + 1.65, -.55, 0)
    show(h_, 942, 1038)
    rope = [((k * .115, 0, -.09 * math.sin(k * math.pi / 13)), (.12, .05, .05), "green", .01, None) for k in range(14)] + [((k * .115, -.04, -.09 * math.sin(k * math.pi / 13) - .09), (.09, .09, .12), lit[k % 5], .03, None) for k in range(1, 14, 2)]
    rp = build_boxes("Rope", rope)
    rp.location = (X - .72, -3.35, 1.12)
    keys(rp, "rotation_euler", 2, [(942, .42, C)])
    keys(rp, "rotation_euler", 1, [z for f in (952, 968, 984) for z in ((f, .05, L), (f + 4, -.06, L), (f + 11, .05, C))])
    show(rp, 942, 1038)
    # special delivery
    X = DESERT
    par = build_boxes("Drop_parcel", [((0, 0, .45), (.84, .70, .90), "cardboard", .03, None), ((0, -.36, .45), (.86, .02, .16), "red", .005, None), ((0, 0, .91), (.86, .16, .02), "red", .005, None), ((0, -.37, .70), (.60, .02, .26), "white", .005, None)] + sign("MOM", 0, -.39, .70, .042, "red"))
    keyvec(par, "location", [(1068, (X - .05, -3.2, 9), "QUAD"), (1078, (X - .05, -3.2, 0), C)])
    show(par, 1068, 1122)
    dust(1078, (X - .05, -3.6, .1), 22, 2.2, .20, "sand", 21)
    br = build_boxes("Drop_broom", [((0, 0, .95), (.07, .07, 1.5), "oak", .01, None), ((0, 0, .16), (.44, .18, .20), "red", .03, None)] + [((-.18 + k * .06, 0, -.02), (.055, .16, .24), "bread", .01, None) for k in range(7)])
    keyvec(br, "location", [(1086, (X - .05, -3.15, -.75), "BACK"), (1093, (X - .05, -3.15, 1.0), C)])
    keys(br, "rotation_euler", 1, [(1086, 3.14, C)] + [(f, 3.14 + (.12 if k % 2 else -.12), "SINE") for k, f in enumerate(range(1093, 1118, 6))])
    show(br, 1086, 1122)
    br.location = (X, -3, 1)
    dust(1086, (X - .05, -3.2, 1.0), 12, 1.4, .12, "yellow", 22)
    hold(build_boxes("Suitcase", [((0, -.86, 0), (.16, .42, .62), "beard", .04, None), ((0, -.62, 0), (.05, .06, .22), "gold", .01, None)]), boss, "Arm.L", (0, 0, 0), (0, 0, 0), 1038, 1080)
    # the dish pigeon
    X = DISHES
    b, h = pigeon(1122, 1188, X + .75, -1.35, 1.10, -8, 2.7, "gray", None, True, 3)
    for o in (b, h):
        o.name = "Dish_pigeon"
    drops("foam", 40, 1122, 1, (X + 1.1, -2.1, 1.2), (X + 1.1, -2.6, 1.0), (.12, .12, .12), (1.5, .4, .3), .8, 23, 16, 1122, 1188)
    suds = build_boxes("Suds", [((q.uniform(-.7, .75), q.uniform(-.35, .30), q.uniform(.02, .16)), (s_, s_, s_), "foam", s_ * .3, None) for s_ in [q.uniform(.12, .28) for _ in range(34)]])
    suds.location = (X + 1.1, -1.85, 1.14)
    show(suds, 1122, 1188)
    for k, (x0, x1, y) in enumerate(((3.2, -.4, -3.6), (-2.6, 2.6, .6), (3.4, 1.0, -3.0))):                 # the rest of the team
        pigeon(1122, 1188, X + x0, y, 0, 0, 1.25, "gray", (X + x1, y - .1), False, k)
        o = build_boxes("Mini_mop", [((c_[0], -c_[2], c_[1]), (s[0], s[2], s[1]), m, .005, None) for c_, s, m, _, _ in mop_boxes(1, ("red", "yellow", "lime")[k])])
        d = 1 if x1 > x0 else -1
        o.scale = (.62, .62, .62)
        o.rotation_euler = (0, -.45 * d, 0)
        keyvec(o, "location", [(1122, (X + x0 + .52 * d, y - .12, .06), L), (1188, (X + x1 + .52 * d, y - .22, .06), C)])
        show(o, 1122, 1188)
    # out of the dictionary
    X = HALL
    book = [((s * .84, 0, 1.75), (1.66, .24, 2.7), "white", .04, None) for s in (-1, 1)] + [((0, .16, 1.75), (3.6, .14, 2.95), "red", .05, None), ((0, .02, 1.75), (.12, .34, 2.75), "bread", .03, None), ((0, .1, .20), (2.6, 1.1, .40), "oak", .04, None)]
    book += [((s * .84, -.14, 2.75 - k * .22), (1.25 - (k % 3) * .2, .02, .07), "steam" if k % 4 else "metal", .003, None) for s in (-1, 1) for k in range(10) if not (3 < k < 7)]
    bk = build_boxes("Dictionary", book)
    bk.location = (X + .85, -1.4, 0)
    bk.rotation_euler = (math.radians(-6), 0, 0)
    show(bk, 1188, 1278)
    word = build_boxes("Drop_word", sign("BORED", 0, 0, 0, .125, "red"))
    keyvec(word, "location", [(1188, (X + .85, -1.72, 1.82), C), (1204, (X + .85, -1.72, 1.82), "QUART"), (1210, (X + .85, -2.9, 1.9), "QUAD"), (1224, (X + 1.4, -3.4, 8), C)])
    keys(word, "rotation_euler", 1, [(1188, 0, C)] + [(f, (.05 if k % 2 else -.05), L) for k, f in enumerate(range(1192, 1206, 2))] + [(1208, 0, L), (1224, 3, C)])
    show(word, 1188, 1224)
    hole = build_boxes("Hole", [((0, 0, 0), (2.4, .05, .72), "shadow", .02, None)])
    hole.location = (X + .85, -1.60, 1.80)
    show(hole, 1206, 1278)
    dust(1206, (X + .85, -2.0, 1.8), 16, 2.0, .15, "white", 24)
    duster = [((0, 0, .10), (.06, .06, .36), "oak", .01, None), ((0, 0, .42), (.26, .26, .36), "petalr", .08, None), ((0, 0, .62), (.17, .17, .16), "petalr", .06, None)]
    for a in (milo, jax):
        hold(build_boxes("Duster", duster), a, "Arm.L", (0, -.68, .04), (math.radians(10), 0, 0), 1250, 1278)
    drops("wax", 26, 1254, 1, (X - .4, -2.4, 1.9), (X - .1, -3.0, .6), (.08, .08, .08), (1.0, .4, .5), .5, 25, 14, 1250, 1278)
    # not my mother
    X = KITCHEN
    spoon = hold(build_boxes("Spoon", [((0, 0, .18), (.06, .06, .50), "oak", .01, None), ((0, 0, .48), (.17, .08, .22), "oak", .04, None)]), grandma, "Arm.L", (0, -.68, .04), (0, 0, 0), 1278, 1356)
    q = random.Random(30)
    for k in range(5):
        zig = [((0, 0, 0), (.09, .04, .30), "spark", .01, None), ((.09, 0, -.24), (.24, .04, .09), "spark", .01, None), ((.17, 0, -.44), (.09, .04, .34), "spark", .01, None)]
        o = build_boxes("Drop_zap", zig)
        o.location = (X + .85 + q.uniform(-.25, .25), -2.7, 2.35 + q.uniform(-.5, .4))
        f = 1282 + k * 9
        show(o, f, f + 4)
    # under the bed
    X = UNDERBED
    bed = [((0, 0, 1.52), (2.5, 2.1, .16), "oak", .03, None), ((0, 0, 1.80), (2.4, 2.0, .42), "white", .08, None), ((.45, -.02, 1.96), (1.55, 2.08, .24), "kidtop", .06, None), ((-.85, 0, 2.10), (.6, 1.4, .26), "wool2", .10, None), ((-1.28, 0, 1.45), (.14, 2.2, 2.4), "oak", .05, None)]
    bed += [((x, y, .72), (.16, .16, 1.46), "oak", .02, None) for x in (-1.2, 1.2) for y in (-.95, .95)]
    bd = build_boxes("Bed", bed)
    keyvec(bd, "location", [(1356, (X + .05, -1.75, 0), C), (1407, (X + .05, -1.75, 0), "QUART"), (1414, (X + .15, -1.75, 2.05), C)])
    keys(bd, "rotation_euler", 1, [(1407, 0, "QUART"), (1414, -.10, C)])
    show(bd, 1356, 1440)
    for k, (x, y, s) in enumerate(((.10, -3.1, .52), (.75, -2.8, .66), (.55, -3.35, .36), (1.15, -3.2, .44))):        # they live here
        bun = [((0, 0, .5), (1, .9, 1), "pigeon", .3, None), ((0, .05, .55), (.8, 1.05, .8), "pigeond", .25, None), ((-.30, 0, 1.0), (.3, .3, .3), "pigeon", .1, None), ((.28, .1, .95), (.35, .3, .25), "pigeond", .1, None)] + [((t * .20, -.47, .58), (.20, .06, .24), "white", .03, None) for t in (-1, 1)] + [((t * .20, -.51, .56), (.10, .03, .14), "shadow", .01, None) for t in (-1, 1)]
        o = build_boxes("Dust_bunny", [(tuple(v * s for v in c_), tuple(v * s for v in d), m, b_ * s, uv) for c_, d, m, b_, uv in bun])
        keyvec(o, "location", [z for j, f in enumerate(range(1356 + k * 2, 1440, 12)) for z in ((f, (X + x, y, 0), "QUAD"), (f + 5, (X + x, y, .16 * (1 + k % 2)), "QUAD"), (f + 10, (X + x, y, 0), C))])
        show(o, 1356, 1440)
    dust(1408, (X + .1, -3.0, .4), 26, 2.4, .16, "pigeon", 26)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (PLAZA, CROSS, BEACH, TOWN, SWINGS, SHINE, ROW, LAST, LIBRARY, LAUNDRY, ATTIC, DESERT, DISHES, HALL, KITCHEN, UNDERBED)]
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
    # 1 she lands
    V(0, (PLAZA + .15, -.8, 2.30), 7.8, -12, -1.7, to=7.2, p1=(PLAZA + .10, -.8, 2.70), snap=(18, 40), fs=11, who=("milo",), shake=((5, 16, .34),)),
    # 2 here is your mop / thanks
    V(48, (PLAZA + .05, -1.8, 2.15), 6.9, 14, -.6, shake=((78, 84, .08),)),
    V(80, (PLAZA - .80, -2.9, 1.80), 4.4, -16, -.2, to=3.6, snap=(82, 87), who=("milo",), shake=((90, 95, .08),)),
    # 3 the drone finds one man with a mop / his face
    V(108, (0, 0, 0), 1, fly=[(108, (CROSS + .3, 0, 2.6), 13.0, 32, 8.0), (134, (CROSS + .10, -2.0, 1.95), 6.4, 12, -.2)]),
    V(140, (CROSS - .60, -2.9, 1.45), 4.5, -14, .3, to=3.9, who=("milo",)),
    # 4 live / her / the beach from above
    V(174, (BEACH + .95, -2.0, 1.85), 3.9, 10, .1, to=4.8, fs=10, focus="mayor", who=("mayor@174-200",)),
    V(200, (BEACH + .02, -1.8, 2.00), 6.4, -12, -.6, who=("milo",), shake=((206, 212, .14),)),
    V(219, (0, 0, 0), 1, who=("milo@219-231",), fly=[(219, (BEACH + .10, -2.2, 1.85), 5.9, -8, .1), (231, (BEACH + .10, -2.0, 1.85), 6.6, -4, .8), (246, (BEACH + .4, 0, 2.2), 12.5, 12, 7.0)]),
    # 5 the whole town / there!
    V(246, (0, 0, 0), 1, fly=[(246, (TOWN + .1, 1.6, 3.2), 13.8, 24, 5.6), (276, (TOWN + .30, -1.4, 2.3), 7.4, 10, .6)]),
    V(278, (TOWN + 1.0, 1.0, 3.05), 6.0, 8, -1.5, to=5.2, focus="mom", shake=((282, 288, .10),)),
    V(290, (TOWN - .55, -2.9, 1.35), 4.7, 16, .7, to=4.1, who=("milo",)),
    # 6 fun / twice
    V(318, (SWINGS - .05, -2.4, 1.85), 5.2, -14, -.9, who=("milo",)),
    V(350, (SWINGS + 1.1, .8, 3.10), 6.6, 10, -1.9, to=5.4, focus="mom"),
    V(370, (SWINGS + .0, -2.2, 1.70), 5.4, -10, .7, who=("milo",), shake=((371, 380, .16),)),
    # 7 the reflection / and up
    V(396, (SHINE - .30, -3.0, 1.15), 4.2, 6, .1, to=3.7),
    V(430, (0, 0, 0), 1, who=("milo@434-458",), fly=[(430, (SHINE - .20, -2.9, 1.65), 4.6, -10, -.7), (458, (SHINE - .1, -2.6, 1.8), 6.0, -2, .5), (486, (SHINE + .2, -1.0, 2.2), 12.0, 14, 7.0)]),
    # 8 she sits down / nothing left
    V(486, (ROW + .35, -.6, 2.35), 7.8, -10, -1.6, to=7.4, shake=((494, 503, .20),)),
    V(526, (0, 0, 0), 1, focus="mom", fly=[(526, (ROW + 1.45, 2.6, 4.0), 5.2, 10, -.4), (564, (ROW + 1.1, 1.8, 3.6), 8.2, 4, .4)]),
    # 9 do not say it
    V(564, (ROW - .70, -2.9, 1.75), 4.0, -10, -.1, to=3.6, who=("milo",)),
    V(582, (ROW + 1.50, 2.6, 4.2), 5.6, 4, -.5, to=3.7, snap=(588, 602), focus="mom", who=("mom",)),
    V(602, (ROW - .05, -.8, 2.55), 7.7, 6, -1.6, to=7.2, who=("milo",)),
    # 10 oh
    V(618, (ROW + .25, .2, 3.6), 9.0, -8, -3.0, to=10.2, p1=(ROW + .35, 1.0, 5.0), snap=(622, 634), fs=16, shake=((628, 642, .36),)),
    V(646, (ROW + .0, -.9, 2.6), 7.6, 6, -1.4, who=("milo",)),
    # 11 the good life / caught
    V(666, (0, 0, 0), 1, who=("milo@690-728",), fly=[(666, (LAST + .8, 1.5, 3.0), 13.5, 30, 7.5), (688, (LAST - .05, -1.8, 2.05), 6.8, 8, .1), (728, (LAST - .05, -1.8, 2.05), 6.6, 4, .1)]),
    V(728, (LAST - .75, -2.8, 1.60), 4.8, -8, 0, to=3.6, snap=(731, 736), who=("milo",)),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(744, (LIBRARY - .75, -2.9, 1.70), 4.0, 12, .1, to=3.5, who=("milo",)),
    V(784, (LIBRARY + .30, -1.8, 2.30), 6.4, -12, -.9, to=5.9, who=("milo",), shake=((789, 798, .18),)),
    V(828, (LAUNDRY + .75, -1.8, 1.65), 4.0, 12, .3, to=4.6, focus="jax", who=("jax",)),
    V(872, (LAUNDRY + .10, -2.2, 1.90), 6.2, -12, -.7, who=("milo",), shake=((886, 910, .08),)),
    V(912, (0, 0, 0), 1, who=("milo@912-920",), fly=[(912, (LAUNDRY - .15, -2.4, 1.75), 5.3, 8, .1), (942, (LAUNDRY + .3, -1.8, 1.9), 7.6, 16, 2.6)]),
    V(942, (ATTIC + .05, -2.4, 1.70), 5.8, 14, .2, who=("milo",)),
    V(972, (ATTIC + 1.05, -2.0, 1.70), 4.4, -12, -.3, to=3.6, focus="dave"),
    V(1006, (0, 0, 0), 1, who=("milo@1006-1016",), fly=[(1006, (ATTIC - .15, -2.6, 1.70), 5.0, -10, .1), (1038, (ATTIC + .2, -2.0, 1.7), 7.0, 6, 2.4)]),
    V(1038, (0, 0, 0), 1, fly=[(1038, (DESERT + .4, .5, 2.6), 15.0, -34, 9.0), (1066, (DESERT + .10, -2.3, 1.80), 5.9, -10, .1), (1076, (DESERT + .10, -2.3, 1.80), 5.8, -8, .1)]),
    V(1076, (DESERT + .60, -2.3, 1.75), 5.4, 14, -.9, to=4.9, focus="boss", who=("boss",), shake=((1078, 1086, .20),)),
    V(1100, (DESERT + .05, -2.4, 1.70), 5.5, -8, .2, who=("milo",)),
    V(1122, (DISHES - .10, -2.3, 1.75), 5.9, 12, .2, who=("milo",)),
    V(1144, (DISHES + 1.05, -1.8, 1.75), 4.6, -10, .2, to=3.4, snap=(1148, 1153), focus=(DISHES + 1.05, -1.8, 1.7)),
    V(1168, (DISHES - .60, -2.8, 1.70), 4.5, 10, .1, who=("milo",)),
    V(1188, (HALL + .05, -2.2, 1.85), 7.2, 12, .6, who=("milo",), shake=((1206, 1211, .10),)),
    V(1226, (HALL + .10, -.8, 2.65), 7.6, -8, -1.9, to=7.4, who=("milo",), shake=((1236, 1244, .16),)),
    V(1252, (HALL + .0, -2.4, 1.80), 5.6, 10, .2, who=("milo",)),
    V(1278, (KITCHEN + .75, -2.1, 2.00), 5.0, -14, -.6, to=4.4, focus="grandma", who=("grandma",)),
    V(1302, (KITCHEN + .05, -2.2, 1.95), 6.0, 10, .3, who=("milo@1302-1326",)),
    V(1356, (UNDERBED + .10, -2.3, 1.30), 5.0, 12, -.4, who=("milo",)),
    V(1390, (UNDERBED - .45, -2.8, 1.20), 4.4, -10, .1, to=3.7, who=("milo",)),
    V(1405, (UNDERBED + .15, -2.0, 1.75), 6.4, 8, -.5, shake=((1407, 1416, .16),)),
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
    mp4_settings(sc, out / "in_this_town_never_bored.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_never_bored_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_never_bored.blend"))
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
