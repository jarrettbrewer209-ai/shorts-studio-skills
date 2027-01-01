"""In This Town: "Whatever you say comes back" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, fourteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with eight more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_what_you_say.py -- --version tiktok --out renders
    blender -b -P in_this_town_what_you_say.py -- --version shorts --out renders
  Frames go to <out>/frames_<scale> as PNG first and are then encoded to MP4, so a stopped render continues where it
  left off when you run the same command again. Both versions share the frames: the second one is almost free.
OTHER USES
    ... -- --preview 40 500              still frames only (numbers of the timeline in Blender, see TIKTOK below)
    ... -- --scale 25 --samples 12       fast, rough version of the whole film
    ... -- --vo voice.wav                put your recorded voiceover in the MP4
    ... -- --check                       framing check only (Shorts safe zone + nothing blocking a face)
  In the Blender window: Scripting tab > open this file > Run Script, then Render > Render Animation (scenes in timeline
  order: the Shorts version first, then the extra TikTok scenes).

VOICEOVER, TIKTOK (lines with * are only in this version, CAPITALS = screaming; no music, captions come with the voice)
    00.00-02.30  In this town, whatever you say comes back.
    02.55-05.05  I said I could eat a horse, and the horse heard me.
    05.30-07.55  It ate my house. BRO! MY HOUSE!
    07.80-10.80  * It ate the couch, then my homework. NOT THE HOMEWORK!
    11.05-15.55  * Jax said it's raining cats and dogs. JAX! WHY? Now I own nine cats.
    15.80-18.55  My boss said time flies, and now nobody knows when lunch is.
    18.80-21.55  Dave's on a roll. DAVE! GET OFF THE BREAD!
    21.80-24.80  * Grandma said she was over the moon, so now she sends us postcards.
    25.05-29.05  The mayor said there's an elephant in the room. WHY WOULD YOU SAY THAT?
    29.30-32.80  * My date said there's plenty of fish in the sea, and they all came to dinner.
    33.05-36.05  * The lady on the news said it's a zoo out there, and she was right.
    36.30-39.80  * So I told the horse to go home, and it did. It lives with me now.
    40.05-43.55  So the whole town stopped talking, and it was the nicest day we ever had.
    43.80-47.05  * We just pointed at things, and it took me four hours to get a coffee.
    47.30-50.55  * Even the horse was quiet, but only because it was chewing my garage.
    50.80-53.55  There was just one problem. I'm the narrator.
    53.80-56.55  Talking is my whole job, and I just said all of it again.
    56.80-59.55  Make sure to follow to stay up to date.
    59.80-62.80  Because it's all coming back. Starting with the horse.

VOICEOVER, SHORTS
    00.00-02.30  In this town, whatever you say comes back.
    02.55-05.05  I said I could eat a horse, and the horse heard me.
    05.30-07.55  It ate my house. BRO! MY HOUSE!
    07.80-10.55  My boss said time flies, and now nobody knows when lunch is.
    10.80-13.55  Dave's on a roll. DAVE! GET OFF THE BREAD!
    13.80-17.80  The mayor said there's an elephant in the room. WHY WOULD YOU SAY THAT?
    18.05-21.55  So the whole town stopped talking, and it was the nicest day we ever had.
    21.80-24.55  There was just one problem. I'm the narrator.
    24.80-27.55  Talking is my whole job, and I just said all of it again.
    27.80-30.55  Make sure to follow to stay up to date.
    30.80-33.80  Because it's all coming back. Starting with the horse.
  The last shot ends the way the first one starts: the horse is already on its way down.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1512         # 0..743 and 1440..1511 (the follow sign) are the Shorts version (34 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 186), (744, 936), (186, 330), (936, 1014), (330, 432), (1014, 1272), (432, 522), (1272, 1440), (522, 666), (1440, 1512), (666, 744))     # 63 s
SHORTS = ((0, 666), (1440, 1512), (666, 744))    # 34 s: the follow sign, then the last line
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_what_you_say.py", description="Build and render the short.")
    p.add_argument("--out", default="renders", help="output folder (default: ./renders)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples per pixel (default 96)")
    p.add_argument("--scale", type=int, default=100, help="resolution in percent of 1080x1920 (default 100)")
    p.add_argument("--preview", type=int, nargs="+", metavar="FRAME", help="render only these stills")
    p.add_argument("--version", choices=("tiktok", "shorts"), default="tiktok", help="63 s for TikTok or 34 s for YouTube Shorts (default tiktok)")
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
SQUARE, HOME, STATION, HILL, COUNCIL, MARKET, STUDIO = -840, -720, -600, -480, -360, -240, -120
LIVING, PLAY, MOONY, PIER, NEWSR, COFFEE, GARAGE = 0, 120, 240, 360, 480, 600, 720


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


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 19, "stone"), (-18, 4, 9, 7, 25, "brickred"), (-8, 0, 8, 7, 21, "creamstone"), (1, 4, 9, 7, 28, "bluestone"),
                                            (11, 0, 9, 7, 18, "brickred"), (21, 4, 9, 7, 24, "stone"), (31, 0, 10, 7, 20, "creamstone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 120)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (SQUARE - 3, 40, 0)
    for x, y, z in ((HOME + 3, 44, 0), (HILL + 2, 70, 0), (MARKET - 4, 52, 0), (STUDIO + 3, 34, -4), (PLAY + 3, 44, 0), (MOONY - 6, 60, 0), (PIER + 4, 70, 0), (GARAGE - 4, 46, 0)):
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


def holed(X, y, wall, x0, x1, z0, z1, floor):
    """A room whose back wall has a real window in it: you can see what is outside."""
    b = [((X, -5, -.1), (14, 11 + 2 * y, .2), floor, .01, None), ((X - 7 + (x0 + 7) / 2, y, 6), (x0 + 7, .4, 12), wall, .01, None), ((X + 7 - (7 - x1) / 2, y, 6), (7 - x1, .4, 12), wall, .01, None)]
    c, w = X + (x0 + x1) / 2, x1 - x0
    b += [((c, y, z0 / 2), (w, .4, z0), wall, .01, None), ((c, y, (z1 + 12) / 2), (w, .4, 12 - z1), wall, .01, None), ((X, y - .24, .14), (14, .08, .28), "white", .02, None)]
    return b + [((X + q, y - .1, (z0 + z1) / 2), (.20, .5, z1 - z0 + .2), "white", .03, None) for q in (x0, x1)] + [((c, y - .1, z), (w + .3, .5, .20), "white", .03, None) for z in (z0, z1)]


def house(X, y, wall, roof, w=8.0, h=4.6):
    b = [((X, y, h / 2), (w, 4, h), wall, .04, None)] + [((X, y, h + .25 + k * .5), (w + .9 - k * 1.6, 4.6 - k * .3, .52), roof, .05, None) for k in range(4)]
    return b + [((X + .2, y - 2.05, 1.25), (1.3, .12, 2.5), "oak", .03, None)] + window(X - 2.3, y - 2.02, 2.3, 1.6, 1.6) + window(X + 2.6, y - 2.02, 2.3, 1.6, 1.6)


def build_sets():
    r = random.Random(37)
    p = []
    # --- the square with the hot dog stand: where the horse lands, twice
    X = SQUARE
    p += [((X, 5, -.1), (120, 60, .2), "creamstone", .01, None), ((X, -1.5, -.03), (9, 9, .08), "concrete", .02, None)] + shops(X, 13, 3, 1) + lamp(X - 4.8, 2.4) + lamp(X + 5.4, 2.4)
    p += [((X + 3.4, 5.5, .3), (4.2, 4.2, .6), "stone", .05, None), ((X + 3.4, 5.5, .58), (3.5, 3.5, .1), "water", .01, None), ((X + 3.4, 5.5, 1.2), (.6, .6, 2.0), "stone", .05, None), ((X + 3.4, 5.5, 2.1), (1.8, 1.8, .25), "stone", .05, None), ((X + 3.4, 5.5, 2.7), (.3, .3, 1.0), "tear", .05, None)]
    tree(p, X - 6.4, 5.6, r, "leaves", 1.4)
    tree(p, X + 8.4, 6.4, r, "leaves_pink", 1.5)
    # --- his street
    X = HOME
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X - .4, -2.4, -.02), (2.4, 6.0, .08), "stone", .02, None), ((X, -8.0, -.02), (60, 5, .08), "concrete", .02, None)] + flowers(X, r, 26, -4.5, -1.6, -.6, 2.0) + house(X - 9.5, 7, "kidtop", "roof_blue") + house(X + 13, 7, "petal", "roof_green")
    tree(p, X - 4.6, 4.5, r, "leaves_pink", 1.3)
    # --- the station
    X = STATION
    p += [((X, -3, -.1), (30, 18, .2), "tile", .01, None), ((X, 4.0, 5), (24, .4, 10), "creamstone", .01, None), ((X, 3.7, .6), (24, .2, 1.2), "roof_green", .03, None)] + [((X + q, 3.6, 4.5), (.9, .7, 9), "white", .08, None) for q in (-5.6, 5.8)]
    p += [((X - 2.6, 3.70, 4.9), (3.6, .16, 2.3), "metalb", .04, None)] + [((X - 2.6 + q, 3.60, 5.55 - k * .44), (w, .04, .22), ("spark", "white", "lime", "white")[k], .01, None) for k in range(4) for q, w in ((-1.1, .9), (.3, 1.3))]
    p += [((X + 3.4, 2.2, .5), (2.8, .8, .16), "oak", .03, None), ((X + 3.4, 2.55, .95), (2.8, .12, .7), "oak", .03, None)] + [((X + 3.4 + s * 1.1, 2.2, .24), (.14, .7, .48), "metalb", .02, None) for s in (-1, 1)]
    # --- down the hill
    X = HILL
    p += [((X, 30, -.1), (120, 130, .2), "meadow", .01, None), ((X + .3, 25, -.02), (7.4, 90, .08), "asphalt", .02, None)] + [((X + .3 + q * 3.5, 25, .03), (.14, 90, .02), "white", .003, None) for q in (-1, 1)]
    # --- the meeting room
    X = COUNCIL
    p += [((X, -4, -.1), (16, 13, .2), "roof_red", .01, None), ((X, 2.6, 6), (16, .4, 12), "spruce", .01, None), ((X, 2.34, .5), (16, .12, 1.0), "oak", .03, None)] + window(X - 3.2, 2.36, 4.0, 1.9, 2.8) + window(X + 4.6, 2.36, 4.0, 1.9, 2.8)
    p += [((X - 1.7 + s * 2.6, 2.28, 4.2), (.5, .14, 4.4), "red", .05, None) for s in (-1, 0)] + [((X + .8, 2.36, 4.5), (1.5, .08, 1.9), "gold", .05, None), ((X + .8, 2.31, 4.5), (1.25, .04, 1.65), "bluestone", .01, None), ((X + .8, 2.28, 4.35), (.5, .03, .6), "cardboard", .02, None), ((X + .8, 2.27, 4.95), (.6, .03, .5), "shadow", .02, None)]
    # --- the market, without a sound
    X = MARKET
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None)] + shops(X, 15, 3, 2)
    for k, (q, y, a, m) in enumerate(((-4.6, 3.2, "red", "carrot"), (-1.4, 5.4, "kidtop", "petalr"), (2.2, 5.4, "lime", "yellow"), (5.4, 3.2, "lilac", "lime"))):
        p += [((X + q, y, .5), (2.6, 1.3, 1.0), "oak", .03, None)] + awning(X + q, y, 2.9, 2.9, a, "white", 7, 1.5) + [((X + q + s * 1.25, y - .5, 1.5), (.1, .1, 2.8), "oak", .01, None) for s in (-1, 1)] + [((X + q - .95 + c * .38, y - .35 + d * .34, 1.10), (.27, .27, .27), m, .08, None) for c in range(6) for d in (0, 1)]
    tree(p, X - 8.4, 6.0, r, "leaves_pink", 1.4)
    tree(p, X + 9.0, 6.2, r, "leaves", 1.4)
    # --- the studio of the narrator
    X = STUDIO
    p += holed(X, 1.4, "teal", .55, 3.85, 2.1, 5.0, "oak") + [((X, 14, -.3), (60, 24, .2), "meadow", .01, None)] + [((X - 2.75 + a * .74, 1.14, 2.3 + b * .74), (.62, .10, .62), ("lilac", "roof_blue")[(a + b) % 2], .06, None) for a in range(4) for b in range(5)]
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(38)
    # --- the living room
    X = LIVING
    p += room(X, "mint", "oak", 1.8) + window(X + 2.6, 1.56, 3.6, 1.9, 1.9) + [((X + .4, -1.9, .02), (4.6, 2.8, .05), "red", .01, None), ((X + .4, -1.9, .03), (4.1, 2.3, .05), "cream", .01, None)]
    p += [((X + .35, 1.52, 4.1), (1.2, .08, .95), "oak", .03, None), ((X + .35, 1.47, 4.1), (1.0, .04, .75), "kidtop", .01, None), ((X + .35, 1.44, 3.95), (.3, .03, .42), "horse", .01, None), ((X + 4.2, .9, 1.3), (.1, .1, 2.6), "metalb", .01, None), ((X + 4.2, .9, 2.75), (.8, .8, .6), "petal", .06, None)]
    p += [((X - 2.1, 1.50, 1.75), (1.55, .10, 3.3), "tear", .01, None)] + [((X - 2.1 + s * .86, 1.48, 1.8), (.18, .24, 3.6), "white", .03, None) for s in (-1, 1)] + [((X - 2.1, 1.48, 3.5), (1.9, .24, .2), "white", .03, None)]
    # --- the playground
    X = PLAY
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X + .3, -1.4, -.02), (7.5, 6.0, .08), "sand", .02, None)] + [((X - 4.0 + s * .7, 3.0 + t * .7, 1.3), (.14, .14, 2.6), "red", .03, None) for s in (-1, 1) for t in (-1, 1)] + [((X - 4.0, 3.0, 1.6), (1.6, 1.6, .14), "yellow", .03, None), ((X - 4.0, 3.0, 3.0), (2.0, 2.0, .5), "roof_blue", .08, None)]
    p += [((X - 2.9 + k * .24, 3.0, 1.55 - k * .14), (.27, .9, .12), "kidtop", .02, None) for k in range(10)] + [((X + 4.6 + s * 1.5, 3.4, 1.5), (.14, .14, 3.0), "red", .03, None) for s in (-1, 1)] + [((X + 4.6, 3.4, 3.0), (3.3, .16, .16), "red", .03, None)] + [((X + 4.6 + q, 3.4, .75), (.6, .34, .08), "yellow", .02, None) for q in (-.6, .6)] + [((X + 4.6 + q + s * .26, 3.4, 1.85), (.04, .04, 2.2), "metalb", .005, None) for q in (-.6, .6) for s in (-1, 1)]
    p += flowers(X, r, 40, -8, 8, 4.5, 7)
    tree(p, X - 7.4, 6.4, r, "leaves", 1.4)
    tree(p, X + 9.0, 6.4, r, "leaves_pink", 1.4)
    # --- a garden with a view of the moon
    X = MOONY
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X - .4, -2.6, -.02), (3.0, 7.0, .08), "stone", .02, None)] + [((X + k * .5, 3.2, .5), (.34, .12, 1.0), "white", .05, None) for k in range(-20, 21)] + [((X, 3.28, .6), (21, .08, .12), "white", .02, None)] + flowers(X, r, 46, -7, 7, 1.2, 2.9)
    tree(p, X - 5.6, 5.0, r, "leaves", 1.2)
    # --- dinner at the pier
    X = PIER
    p += [((X, 50, -.9), (260, 100, .2), "water", .01, None)] + [((X, 1.9 - k * .62, -.06), (26, .58, .14), "oak", .02, None) for k in range(22)] + [((X - 8 + k * 2.3, 2.25, .55), (.16, .16, 1.2), "white", .03, None) for k in range(8)] + [((X, 2.25, 1.1), (18, .12, .12), "white", .03, None)]
    p += [((X - 8 + k * .62, 2.25, 3.5 - .25 * math.sin((k % 7) * math.pi / 6)), (.14, .14, .18), ("lantern", "litred", "spark")[k % 3], .04, None) for k in range(28)] + [((X - 8 + k * 4.34, 2.25, 1.8), (.14, .14, 3.5), "white", .02, None) for k in range(5)]
    p += [((X - 9, 26, .6), (4, 9, 3.0), "stone", .2, None), ((X - 9, 26, 4.4), (1.8, 1.8, 5.0), "white", .05, None), ((X - 9, 26, 5.0), (1.84, 1.84, 1.0), "red", .05, None), ((X - 9, 26, 7.2), (1.3, 1.3, .9), "lantern", .05, None), ((X - 9, 26, 7.9), (1.8, 1.8, .5), "red", .05, None)]
    # --- the news
    X = NEWSR
    p += room(X, "navy", "metalb", 2.2) + [((X + .5, 1.86, 3.8), (6.6, .14, 3.7), "metal", .05, None), ((X + .5, 1.79, 3.8), (6.2, .06, 3.3), "screen", .01, None), ((X + .5, 1.74, 2.55), (6.2, .05, .8), "leaves", .01, None)] + [((X - 2.0 + k * 1.0, 1.72, 2.9 + .28 * (k % 3)), (.7, .05, 1.1 + .5 * (k % 3)), ("bluestone", "creamstone", "brickred")[k % 3], .01, None) for k in range(6)]
    p += [((X - 3.1, .4, 4.6 + k * .02), (.12, .12, 1.8), "metalb", .02, None) for k in (0, 1)] + sign("NEWS", X - 2.0, 1.68, 5.05, .12, "litred")
    # --- a small coffee
    X = COFFEE
    p += room(X, "rose", "checkb", 1.9) + [((X + 1.3, -.35, .62), (4.6, .9, 1.24), "teal", .04, None), ((X + 1.3, -.40, 1.28), (4.8, 1.1, .12), "white", .03, None), ((X + 2.9, -.25, 1.72), (1.1, .7, .8), "metal", .06, None), ((X + 2.9, -.62, 1.80), (.8, .06, .2), "metalb", .02, None), ((X + 2.9, -.58, 1.5), (.14, .2, .14), "black", .02, None)]
    p += [((X + 1.2, 1.62, 4.6), (4.6, .10, 2.0), "metalb", .04, None)] + [((X - .5 + k * 1.15, 1.54, 4.75), (.46, .04, .5), ("bread", "white", "cardboard", "scoop")[k], .06, None) for k in range(4)] + [((X - .5 + k * 1.15, 1.54, 4.1), (.7, .04, .12), "yellow", .01, None) for k in range(4)] + [((X - 2.7, 1.5, 1.0), (1.2, .7, 2.0), "oak", .04, None)] + [((X - 3.0 + k * .3, 1.2, 2.2), (.22, .3, .4), ("red", "kidtop", "lime")[k], .04, None) for k in range(3)]
    # --- what used to be a garage
    X = GARAGE
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X + .6, -4, -.02), (6.5, 14, .08), "concrete", .02, None)] + house(X - 7.5, 8, "petal", "roof_red", 7.0) + [((X + 1.0, 5.6, 2.2), (6.4, .3, 4.4), "stone", .02, None)]
    tree(p, X + 7.6, 5.4, r, "leaves", 1.5)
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
    c["baker"] = Actor("Minecraft_Rig_Baker", BAKER, (0, 25, -60), 0, 1.0)
    c["anna"] = Actor("Minecraft_Rig_Anna", dict(GIRL, hair="d8a24a", brow="a87a30", top="2f6fb8", trim="eef1f4", eye="3f6fae"), (0, 25, -60), 0, .95)
    c["mayor"] = Actor("Minecraft_Rig_Mayor", dict(BOSS, hat=1, top="5a3a5e", legs="3a2c44", tie="ffc62e"), (0, 25, -60), 0, 1.0)
    milo, jax, grandma, boss, girl, dave, mayor, baker, anna = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave", "mayor", "baker", "anna"))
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

    # 1 | 0-60 | "In this town, whatever you say comes back."
    X = SQUARE
    cut(0, milo)
    place(milo, 0, X - 1.0, -3.0, 0, 10, turn=10, **hungry)
    hop(milo, 6, .5, lean=-12, turn=30, armR=70, armL=70, outL=50, outR=50)
    milo.to(20, 24, lean=0, armR=20, armL=20, outL=8, outR=8, eyes=1.6, brow=1.5, mouth=.3, mouthw=.9)
    milo.to(38, 42, turn=0, armR=8, armL=8, **flat)
    milo.to(50, 54, "SINE", turn=30)
    # 2 | 60-126 | "I said I could eat a horse, and the horse heard me."
    cut(60, milo)
    place(milo, 60, X - 1.0, -3.0, 0, 10, turn=30, eyes=1.4, brow=1.4, mouth=.2, mouthw=.9)
    milo.to(78, 81, "QUART", armL=128, armR=128, outL=-26, outR=-26, turn=22, tilt=6, eyes=.8, brow=1.5, mouth=.7, mouthw=2.2)            # haha. kidding
    talk(milo, 80, 92)
    milo.to(95, 98, "QUART", armL=20, armR=20, tilt=0, turn=34, nod=-14, **scared)
    milo.to(112, 116, turn=0, nod=0, **flat)
    # 3 | 126-186 | "Now it's hungry too, and it's eating my house."
    X = HOME
    cut(126, milo)
    place(milo, 126, X - 1.05, -3.0, 0, 12, turn=30, nod=-6, **scared)
    hop(milo, 131, .3, turn=34)
    milo.to(150, 154, armL=128, armR=128, outL=-10, outR=-10, mouth=1.2)                          # hands on the head
    scream(milo, 158, 180, turn=26)                                                        # BRO
    milo.to(181, 184, turn=0, mouth=.3, mouthw=1.6, eyes=1.2, brow=1.6)
    # 4 | 186-258 | "My boss said time flies, and now nobody knows when lunch is."
    X = STATION
    cut(186, milo, boss)
    place(milo, 186, X - 1.1, -3.0, 0, 12, turn=24, eyes=.8, brow=.6, mouth=.3, mouthw=1.4)
    place(boss, 186, X + 1.0, -2.3, 0, -10, armL=96, outL=-34, nod=12, turn=10, eyes=.7, brow=1.1, mouth=.9, mouthw=2.0)
    talk(boss, 187, 203)
    boss.to(204, 208, "QUART", nod=-26, armL=128, armR=128, outL=-10, outR=-10, turn=0, **{**scared, "mouth": .8})
    milo.to(206, 210, nod=-26, turn=18, **scared)
    for f in (212, 222):
        boss.to(f, f + 4, "QUART", z=.5)
        boss.to(f + 4, f + 8, "QUAD", z=0)
    boss.to(232, 236, nod=0, armL=70, armR=70, outL=46, outR=46, eyes=1.0, brow=1.4, mouth=.5, mouthw=1.8)
    boss.shake(238, 252, "turn", 12)
    milo.to(232, 236, nod=0, turn=0, **flat)
    # 5 | 258-330 | "Dave said he was on a roll, and he still hasn't stopped."
    X = HILL
    cut(258, milo, dave)
    place(dave, 258, X + .25, -1.9, 2.10, 0, **{**scared, "mouthw": 2.0}, outL=70, outR=70)
    place(milo, 258, X - 1.9, -2.6, 0, 0, turn=20, **scared)
    run(dave, 258, 330, 3, 52)
    run(milo, 258, 330, 4, 40)
    for a, z in ((dave, 2.10), (milo, 0)):
        for i, f in enumerate(range(258, 326, 4)):
            a.to(f, f + 4, "SINE", z=z + (.10 if i % 2 else 0), side=7 if i % 2 else -7)
    dave.to(282, 285, turn=-16, mouth=1.3)
    dave.to(306, 309, turn=28, nod=10)
    scream(milo, 296, 322, turn=34, nod=-20)                                               # DAVE
    dave.to(312, 315, armR=128, outR=-10, mouth=1.5)                                                # he cannot
    # 6 | 330-432 | "The mayor said there's an elephant in the room. There wasn't, until he said it."
    X = COUNCIL
    cut(330, milo, mayor)
    place(milo, 330, X - 1.15, -3.0, 0, 12, turn=24, eyes=.7, brow=.3, mouth=.25, mouthw=1.3)
    place(mayor, 330, X + 1.40, -2.5, 0, -8, armR=104, outR=-10, armL=40, outL=30, eyes=.7, brow=1.0, mouth=1.0, mouthw=2.0)
    talk(mayor, 331, 371)
    milo.to(348, 352, turn=-34)
    milo.to(360, 364, turn=24, tilt=8, eyes=.6, brow=-.2)                                      # there is no elephant
    hop(mayor, 376, .45, armL=8, armR=8, mouth=.7)
    hop(milo, 376, .45, tilt=0, turn=30)
    mayor.to(392, 396, turn=-44, nod=-20)
    scream(milo, 396, 422, turn=24, yaw=16)                                                # WHY
    milo.to(425, 428, turn=0, **flat)
    mayor.to(404, 408, turn=-44, nod=0, sq=.90, armL=70, armR=70, outL=40, outR=40, eyes=1.2, brow=1.6, mouth=.4, mouthw=2.0)          # sorry
    # 7 | 432-522 | "So the whole town stopped talking, and it was the nicest day we ever had."
    X = MARKET
    cut(432, milo, jax, girl, grandma, boss)
    place(milo, 432, X - 3.0, -2.0, 0, 70, eyes=.7, brow=.9, **shut)
    milo.walk(432, 462, X - .95, -3.0, step=8)
    milo.to(464, 468, yaw=8, turn=0, side=0, legL=0, legR=0)
    for k, (a, x, y, yw) in enumerate(((jax, 1.35, -1.9, -14), (girl, .35, .4, 0), (grandma, 2.7, .2, -12), (boss, -2.2, 1.2, 14))):
        place(a, 432, X + x, y, 0, yw, turn=(20, -24, 16, 30)[k], eyes=.6, brow=.9, **shut)
        wave(a, 440 + k * 3, 520, "turn", -20, 24, 14)
        a.to(470 + 2 * k, 474 + 2 * k, armR=140, outR=-16)
        wave(a, 475 + 2 * k, 515, "armR", 120, 146, 5)
    milo.to(470, 474, armL=112, outL=-34, eyes=.55, brow=1.0)                                     # thumbs up
    milo.to(492, 496, armL=10, outL=5, nod=-10, eyes=.12)                                          # so quiet
    milo.to(510, 514, nod=0, eyes=.6)
    # 8 | 522-594 | "There was just one problem. I'm the narrator."
    X = STUDIO
    cut(522, milo)
    place(milo, 522, X - .55, -2.6, 0, 6, turn=10, tilt=6, armR=70, outR=-16, eyes=.6, brow=.8, mouth=.5, mouthw=2.0)
    talk(milo, 523, 545)
    milo.to(547, 551, tilt=0, eyes=1.0, brow=.6, mouth=.2, mouthw=1.0)
    milo.to(560, 563, turn=-24, nod=-12)
    milo.to(572, 575, "QUART", turn=0, nod=0, armR=120, armL=120, outR=-26, outL=-26, **{**scared, "mouth": .2})             # oh no
    # 9 | 594-666 | "Talking is my whole job, and I just said all of it again."
    place(milo, 594, X - .55, -2.6, 0, 6, turn=8, armR=60, armL=60, outL=30, outR=30, eyes=1.3, brow=1.5, mouth=.8, mouthw=1.8)
    talk(milo, 595, 618, 3)
    milo.to(619, 622, "QUART", armR=128, outR=-34, armL=20, **{**scared, "mouth": .1, "mouthw": .5})                              # hand on the mouth
    hop(milo, 628, .4, turn=28, armR=70)
    milo.to(646, 650, turn=0, armR=10, armL=10, **flat)
    # 10 | 666-744 | "Because it's all coming back. Starting with the horse."
    X = SQUARE
    cut(666, milo, jax, girl, boss)
    place(milo, 666, X - 1.0, -3.0, 0, 10, turn=0, eyes=.9, brow=1.2, mouth=.2, mouthw=1.4)
    for k, (a, x, y) in enumerate(((jax, 2.5, -.2), (girl, .5, .2), (boss, -2.6, .4))):
        place(a, 666, X + x, y, 0, (-10, 0, 14)[k], eyes=1.2, brow=1.3, mouth=.2, mouthw=1.0, turn=(-20, -10, 20)[k])
        a.to(688 + k, 692 + k, turn=0, nod=-28, **{**scared, "mouth": .6})
        a.walk(706 + k * 2, 740 + k, X + (7.5, 5.5, -7.5)[k], (-.2, 3.0, 1.0)[k], step=4, swing=52)
    milo.to(676, 680, "SINE", nod=-10, turn=16)
    milo.to(686, 690, nod=-26, turn=26, eyes=1.5, brow=1.5, mouth=.4, mouthw=1.0)
    milo.to(712, 716, nod=0, turn=0, **flat)
    milo.to(734, 739, "SINE", **{**hungry, "turn": 10})                                             # he still says it
    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-822 | "It ate the door, the couch, and my homework from third grade."
    X = LIVING
    cut(744, milo)
    place(milo, 744, X - 1.1, -3.0, 0, 12, turn=-26, armR=100, outR=10, eyes=1.0, brow=1.2, mouth=.6, mouthw=1.4)
    milo.to(762, 766, turn=32, armR=10, **scared)
    milo.to(780, 784, armR=60, armL=60, outL=40, outR=40, mouth=.5)
    milo.to(794, 797, "QUART", armL=92, outL=-10, turn=26)                                        # not the homework
    scream(milo, 798, 818, turn=24)                                                        # NOT THE HOMEWORK
    # 822-936 | "Jax said it was raining cats and dogs. It was sunny. Now I own nine cats."
    X = PLAY
    cut(822, milo, jax)
    place(milo, 822, X - 1.1, -3.0, 0, 12, turn=26, eyes=.8, brow=.5, mouth=.3, mouthw=1.3)
    place(jax, 822, X + 1.15, -2.2, 0, -10, armR=128, outR=-10, eyes=.7, brow=1.1, mouth=.9, mouthw=2.0)
    talk(jax, 823, 847)
    jax.to(856, 860, nod=-26, armR=100, armL=100, outL=40, outR=40, **{**scared, "mouth": .6})
    milo.to(856, 860, nod=-22, **scared)
    jax.walk(872, 890, X + 6.0, 1.5, step=4, swing=52)
    scream(milo, 874, 897, turn=18, yaw=16)                                                # JAX
    place(milo, 902, X - .55, -3.0, 0, 6, armL=92, armR=92, outL=8, outR=8, **flat)
    milo.to(922, 926, nod=4, eyes=.9, brow=1.0, mouth=.4, mouthw=2.0)                              # fine. they are cute
    # 936-1014 | "Grandma said she was over the moon, so now she sends us postcards."
    X = MOONY
    cut(936, milo, grandma)
    place(milo, 936, X - 1.05, -3.0, 0, 12, turn=24, nod=-26, eyes=1.3, brow=1.4, mouth=.7, mouthw=1.4, armL=128, outL=-10)
    place(grandma, 936, X - 2.4, 5.6, 7.0, 10, **hands_up, eyes=.8, brow=1.2, mouth=1.1, mouthw=2.0)
    for f0, f1, x, z in ((936, 950, 1.5, 11.9), (950, 962, 4.9, 7.0)):
        grandma.to(f0, f1, "SINE", x=X + x, z=z, roll=-20 if x < 4 else 30)
    place(grandma, 963, X + 1.5, 9.0, 11.55, -6, armR=140, outR=-20, eyes=.7, brow=1.2, mouth=1.0, mouthw=2.2)
    wave(grandma, 964, 988, "armR", 116, 146, 4)
    for f in (965, 977):
        grandma.to(f, f + 6, "SINE", z=12.5)
        grandma.to(f + 6, f + 12, "SINE", z=11.55)
    milo.to(986, 989, turn=14, nod=8, armL=10, armR=92, outR=-12, eyes=.8, brow=1.0, mouth=.4, mouthw=1.6)
    milo.to(1002, 1005, turn=0, nod=0, **flat)
    # 1014-1104 | "My date said there's plenty of fish in the sea, and they all came to dinner."
    X = PIER
    cut(1014, milo, girl)
    place(milo, 1014, X - 1.15, -2.9, 0, 18, turn=20, eyes=.8, brow=.9, mouth=.3, mouthw=1.6)
    place(girl, 1014, X + 1.25, -2.3, 0, -20, turn=-10, armL=70, outL=46, eyes=.6, brow=.9, mouth=.8, mouthw=1.7)
    talk(girl, 1015, 1044)
    hop(girl, 1055, .35, turn=10, armL=40)
    hop(milo, 1055, .35, turn=30)
    girl.to(1076, 1080, turn=-30, eyes=.7, brow=1.1, mouth=.7, mouthw=2.0, armL=92, outL=10)           # the fish is charming
    milo.to(1080, 1084, turn=0, **flat)
    # 1104-1182 | "The lady on the news said it's a zoo out there, and she was right."
    X = NEWSR
    cut(1104, milo, anna)
    place(anna, 1104, X + .55, -1.65, .36, 0, armL=62, armR=62, outL=-20, outR=-20, eyes=.9, brow=.8, mouth=.9, mouthw=1.7)
    place(milo, 1104, X - 1.5, -3.1, 0, 18, turn=18, armR=96, outR=-20, eyes=.8, brow=.5, mouth=.2, mouthw=1.2)
    talk(anna, 1105, 1128)
    anna.to(1134, 1138, "QUART", turn=40, **{**scared, "mouth": .6})
    anna.to(1150, 1153, turn=0, **flat)
    talk(anna, 1154, 1174, 6)                                                                   # she just keeps going
    milo.to(1136, 1140, turn=40, **scared)
    # 1182-1272 | "So I told the horse to go home, and it did. It lives with me now."
    X = LIVING
    cut(1182, milo)
    place(milo, 1182, X - 1.1, -3.0, 0, 12, turn=30, armR=100, outR=40, eyes=.7, brow=.3, angry=14, mouth=.9, mouthw=1.8)
    talk(milo, 1183, 1200)
    milo.to(1206, 1210, turn=34, armR=10, eyes=.7, brow=.8, angry=0, mouth=.5, mouthw=2.1)               # that was easy
    place(milo, 1230, X - .95, -2.35, .28, 4, legL=84, legR=84, armL=30, armR=30, **flat)
    milo.to(1248, 1252, turn=36, nod=-8)
    milo.to(1260, 1263, turn=0, nod=0)
    # 1272-1356 | "We just pointed at things, and it took me four hours to get a coffee."
    X = COFFEE
    cut(1272, milo, baker)
    place(milo, 1272, X - 1.0, -2.7, 0, 20, turn=24, armL=100, outL=-4, eyes=.8, brow=.8, **shut)
    place(baker, 1272, X + 1.35, .35, .28, -14, turn=-10, eyes=.8, brow=.9, **shut)
    for f in (1276, 1288, 1300):
        milo.to(f, f + 3, "QUART", armL=128, outL=-34)
        milo.to(f + 4, f + 8, armL=96, outL=-4)
        baker.to(f + 4, f + 7, "QUART", armR=110, outR=-10, nod=8)
        baker.to(f + 8, f + 11, armR=20, nod=0)
        milo.shake(f + 7, f + 11, "turn", 14)
    milo.to(1314, 1318, armL=10, armR=10, turn=0, nod=-30, eyes=.1)                                   # four hours
    place(milo, 1332, X - .75, -2.9, 0, 8, armR=100, outR=-26, nod=6, **flat)
    milo.to(1344, 1348, turn=12, nod=10, eyes=.9)
    # 1356-1440 | "Even the horse was quiet, but only because it was chewing my garage."
    X = GARAGE
    cut(1356, milo)
    place(milo, 1356, X - 1.15, -3.0, 0, 12, turn=20, nod=-6, eyes=.6, brow=.9, **shut)
    milo.to(1372, 1376, armL=112, outL=-30)                                                     # good boy
    milo.to(1388, 1392, "SINE", turn=40)
    milo.to(1398, 1401, "QUART", armL=20, armR=20, outL=40, outR=40, **{**scared, "mouth": .1, "mouthw": .6})
    milo.to(1420, 1424, turn=0, **{**flat, **shut})
    # 1440-1512 | "Make sure to follow to stay up to date." (in both versions, before the last line)
    X = SQUARE
    cut(1440, milo, jax, girl)
    place(milo, 1440, X - .35, -3.0, 0, 4, turn=0, armL=60, armR=60, outL=10, outR=10, sq=.86, eyes=1.1, brow=1.0, mouth=.5, mouthw=1.8)
    milo.to(1443, 1446, "QUART", armL=168, armR=168, outL=-4, outR=-4, sq=1.06)
    milo.to(1447, 1451, sq=1)
    talk(milo, 1448, 1490)
    for f in range(1456, 1492, 9):
        milo.to(f, f + 3, "SINE", sq=1.04)
        milo.to(f + 3, f + 8, "SINE", sq=1)
    milo.to(1492, 1496, tilt=10, eyes=.8, brow=1.5, mouth=.3, mouthw=2.2)                              # please
    for k, (a, x) in enumerate(((jax, 1.25), (girl, -2.15))):
        place(a, 1440, X + x, -1.9, 0, (-16, 16)[k], turn=(20, -20)[k], nod=-14, eyes=1.2, brow=1.2, mouth=.5, mouthw=1.6)
        for f in (1462 + k * 5, 1482 + k * 5):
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


MESHES = {}


def mesh(name, boxes):
    """Build a mesh once, use it as often as you like."""
    if name not in MESHES:
        o = build_boxes(name, boxes)
        show(o, END + 9, END + 10)
        MESHES[name] = o.data
    return MESHES[name]


def horse_parts():
    """Front = -Y, hooves on the ground. Everything that moves is drawn around the point it turns on."""
    H, D_, M = "horse", "horsed", "mane"
    leg = [((0, 0, -.42), (.27, .29, .88), H, .03, None), ((0, 0, -.94), (.30, .33, .24), M, .03, None)]
    head = [((0, .04, .18), (.56, .80, .62), H, .06, None), ((0, -.16, .56), (.52, .68, .56), H, .06, None)] + [((0, .50 - .11 * k, .18 + .20 * k), (.20, .20, .28), M, .04, None) for k in range(5)]
    head += [((0, -.38, .86), (.60, .66, .58), H, .05, None), ((0, -.30, 1.20), (.24, .60, .18), M, .04, None), ((0, -.72, 1.13), (.26, .12, .22), M, .03, None), ((0, -.86, .74), (.50, .50, .42), H, .05, None), ((0, -1.20, .70), (.56, .36, .44), "muzzle", .07, None)]
    head += [((s * .22, -.14, 1.26), (.15, .12, .30), H, .03, None) for s in (-1, 1)] + [((s * .15, -1.39, .76), (.09, .03, .10), "shadow", .01, None) for s in (-1, 1)] + [((0, -.98, .965), (.16, .66, .03), "white", .01, None)]
    return dict(body=[((0, .10, 1.42), (.92, 1.72, .86), H, .07, None), ((0, .10, 1.06), (.80, 1.5, .18), D_, .05, None)],
                legs=[((s * .28, y, 1.06), leg) for y in (-.56, .76) for s in (-1, 1)], tail=((0, .98, 1.72), [((0, .10, -.36), (.20, .18, .86), M, .05, None)]),
                head=((0, -.62, 1.66), head), jaw=((0, -.66, .46), [((0, -.38, -.02), (.46, .64, .15), "muzzle", .04, None), ((0, -.64, .08), (.34, .06, .09), "white", .01, None)]),
                eyes=(0, -.73, 1.00), gap=.20, size=.23)


def elephant_parts():
    G, E_ = "eleph", "elephd"
    leg = [((0, 0, -.5), (.56, .58, 1.1), G, .05, None), ((0, -.24, -.98), (.50, .14, .12), "white", .03, None)]
    trunk = [((0, -.50 - .10 * k, -.10 - .24 * k), (.36 - .035 * k, .36 - .03 * k, .30), (G, E_)[k % 2], .05, None) for k in range(5)] + [((0, -1.12, -1.10), (.20, .34, .20), G, .05, None)]
    return dict(body=[((0, .30, 1.85), (1.80, 2.5, 1.55), G, .14, None)], legs=[((s * .55, y, 1.06), leg) for y in (-.55, 1.15) for s in (-1, 1)], tail=((0, 1.55, 2.1), [((0, .08, -.45), (.12, .12, .9), E_, .03, None)]),
                head=((0, -.95, 2.35), [((0, -.10, .10), (1.25, .90, 1.15), G, .10, None)] + [((s * 1.02, .05, .12), (.90, .14, 1.15), E_, .08, None) for s in (-1, 1)] + [((s * 1.02, -.04, .10), (.62, .05, .80), "pinknose", .04, None) for s in (-1, 1)] + [((s * .40, -.66, -.38), (.14, .36, .14), "white", .04, None) for s in (-1, 1)] + trunk),
                jaw=None, eyes=(0, -.56, .28), gap=.32, size=.24)


def fish_parts(c="kidtop", d="roof_blue", tie="red"):
    """Stands on its tail, because it came for dinner."""
    return dict(body=[((0, 0, .95), (.74, .46, 1.10), c, .12, None), ((0, -.02, .72), (.56, .47, .56), "white", .08, None), ((0, .05, 1.62), (.16, .40, .36), d, .05, None), ((0, .02, .26), (.60, .20, .26), d, .05, None), ((0, .02, .10), (.90, .18, .18), d, .05, None)]
                + [((s * .20, -.27, .78), (.22, .08, .20), tie, .03, None) for s in (-1, 1)] + [((0, -.28, .78), (.12, .10, .12), "white", .02, None)] + [((s * .46, -.02, .92), (.22, .12, .40), d, .04, None) for s in (-1, 1)],
                legs=[], tail=None, head=((0, 0, 1.0), [((0, -.25, .06), (.34, .08, .18), "petalr", .03, None)]), jaw=((0, -.27, .0), [((0, 0, 0), (.32, .08, .08), "petalr", .02, None)]), eyes=(0, -.25, .36), gap=.19, size=.20)


KINDS = {}


def beast(kind, f0, f1, path, s=1.0, yaw=0.0, turn=(), pitch=(), sq=(), nod=(), look=(), tilt=(), jaw=(), gait=(), mood="calm", hat=None):
    """One animal for one shot. path = [(frame, (x, y, z), interpolation)]; angles in degrees: nod + = head down, look + = towards the
    right of the picture when it faces us. jaw = [(frame, how far open)], gait = (from, to, frames per step, swing)."""
    if not KINDS:
        KINDS.update(horse=horse_parts(), elephant=elephant_parts(), fish=fish_parts(), fish2=fish_parts("carrot", "red", "navy"), fish3=fish_parts("lime", "green", "lilac"))
    k = KINDS[kind]
    col = bpy.context.scene.collection.objects

    def node(name, parent, loc, me=None):
        o = bpy.data.objects.new(name, me)
        col.link(o)
        o.parent, o.location = parent, loc
        return show(o, f0, f1) if me else o

    root = node("Beast", None, (0, 0, 0))
    core = node("Beast_core", root, (0, 0, 0))
    keyvec(root, "location", path)
    keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in (turn or [(f0, yaw)])])
    for a in range(3):
        keys(root, "scale", a, [(f, s * (v if a == 2 else v ** -.5), "SINE") for f, v in [(f0, 1)] + list(sq)])
    if pitch:
        keys(core, "rotation_euler", 0, [(f, math.radians(a), "SINE") for f, a in pitch])
    node("Beast_body", core, (0, 0, 0), mesh(kind + "_body", k["body"]))
    for i, (at, bx) in enumerate(k["legs"]):
        o = node("Beast_leg", core, at, mesh(kind + "_leg", bx))
        if gait:
            keys(o, "rotation_euler", 0, [(f, math.radians(a if i in (0, 3) else -a), "SINE") for f, a in beat(gait[0], gait[1], gait[2], -gait[3], gait[3])] + [(gait[1] + 3, 0, "CONSTANT")])
    if k["tail"]:
        o = node("Beast_tail", core, k["tail"][0], mesh(kind + "_tail", k["tail"][1]))
        keys(o, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in beat(f0, f1 + 10, 9, -14, 14)])
        o.rotation_euler[0] = math.radians(18)
    at, bx = k["head"]
    head = node("Beast_neck", core, at)
    for axis, q in ((0, nod), (2, look), (1, tilt)):
        if q:
            keys(head, "rotation_euler", axis, [(f, math.radians(a), "SINE") for f, a in q])
    node("Beast_head", head, (0, 0, 0), mesh(kind + "_head", bx))
    if k["jaw"]:
        at, bx = k["jaw"]
        o = node("Beast_jaw", head, at, mesh(kind + "_jaw", bx))
        if jaw:
            keys(o, "rotation_euler", 0, [(f, math.radians(a), "SINE") for f, a in jaw])
    e, q = [], k["size"]
    for x in (-k["gap"], k["gap"]):
        e += [((x, 0, 0), (q * 1.05, .06, q * (1.35 if mood == "wild" else 1.1)), "white", .02, None), ((x * (1.0 if mood == "wild" else .92), -.035, 0), (q * (.34 if mood == "wild" else .5), .03, q * (.42 if mood == "wild" else .7)), "shadow", .01, None)]
        if mood == "calm":                                                                    # not impressed
            e += [((x, -.05, q * .38), (q * 1.15, .07, q * .5), {"horse": "horsed", "elephant": "elephd"}.get(kind, "shadow"), .015, None)]
        elif mood == "angry":
            e += [((x + (1 if x > 0 else -1) * d * q * .35, -.05, q * .62 + d * q * .24), (q * .44, .07, q * .3), "shadow", .01, None) for d in (-1, 0, 1)]
    o = node("Beast_eyes", head, k["eyes"], mesh(f"{kind}_eyes_{mood}", e))
    r, f, pts = random.Random(f0), f0 + 21, [(f0, 1, "CONSTANT")]
    while f < f1 - 6:
        pts += [(f, 1, "LINEAR"), (f + 2, .12, "LINEAR"), (f + 4, 1, "CONSTANT")]
        f += r.randint(28, 46)
    keys(o, "scale", 2, pts)
    return root, head


def chew(f0, f1, big=()):
    """The jaw goes; big = frames of a real bite."""
    return [(f, a) for f, a in beat(f0, f1, 4, 3, 17)] if not big else sorted({**{f: a for f, a in beat(f0, f1, 4, 3, 17)}, **{b - 3: 40 for b in big}, **{b: 0 for b in big}}.items())


def critter(c, d, dog=False):
    """A cat or a dog in a few blocks, front = -Y."""
    b = [((0, .08, .26), (.34, .56, .30), c, .05, None), ((0, -.26, .50), (.40, .34, .36), c, .05, None), ((0, .44 if dog else .46, .48), (.10, .10, .46), d, .03, None)] + [((s * .11, y, .09), (.11, .12, .18), d, .02, None) for s in (-1, 1) for y in (-.12, .26)]
    b += [((s * .10, -.435, .55), (.10, .03, .13), "white", .01, None) for s in (-1, 1)] + [((s * .09, -.455, .55), (.055, .02, .09), "shadow", .005, None) for s in (-1, 1)]
    if dog:
        return b + [((s * .23, -.24, .50), (.08, .20, .30), d, .03, None) for s in (-1, 1)] + [((0, -.48, .42), (.20, .16, .15), "white", .03, None), ((0, -.57, .47), (.09, .05, .07), "shadow", .01, None), ((0, -.55, .32), (.08, .04, .12), "petalr", .01, None)]
    return b + [((s * .14, -.24, .73), (.12, .10, .14), c, .02, None) for s in (-1, 1)] + [((0, -.45, .44), (.06, .03, .04), "pinknose", .005, None)]


PETS = {"cat1": ("carrot", "wax"), "cat2": ("navy", "white"), "cat3": ("eleph", "elephd"), "cat4": ("white", "petal"), "dog1": ("cardboard", "horsed"), "dog2": ("wax", "horse")}


def pet(kind, f0, f1, path, yaw=0.0, s=1.0, spin=0.0, sq=()):
    o = bpy.data.objects.new("Drop_" + kind, mesh(kind, critter(*PETS[kind], dog=kind[0] == "d")))
    bpy.context.scene.collection.objects.link(o)
    keyvec(o, "location", path)
    o.rotation_euler = (0, 0, math.radians(yaw))
    if spin:
        keys(o, "rotation_euler", 0, [(path[0][0], spin, "LINEAR"), (path[1][0], 0, "CONSTANT")])
    for a in range(3):
        keys(o, "scale", a, [(f, s * (v if a == 2 else v ** -.5), "SINE") for f, v in [(f0, 1)] + list(sq)])
    return show(o, f0, f1)


ICONS = {"horse": ("....m.h.", "...mhhhh", "..mhhwhh", "hhhhhhh.", "hhhhhh..", "h.h.h.h."), "clock": ("..kkkkk..", "wkgggggkw", "wkggkggkw", "wkggkkgkw", ".kgggggk.", "..kkkkk.."), "roll": ("..bbbb..", ".bbcbcb.", "bbcbcbbb", "bbbbbbbb", ".bbbbbb."),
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


def crumbs(f, x, y, z, mats, n=14, seed=0, f1=None, spread=1.0):
    """What falls out of a mouth that is too full."""
    drops(mats, n, f, 0, (x, y, z), (x, y - .7, .05), (.15, .13, .13), (spread, .6, 0), .7, seed, 12, None, f1)


def land(f):
    """Squash and settle after a landing at frame f."""
    return [(f - 1, 1.08), (f + 2, .72), (f + 6, 1.08), (f + 10, .97), (f + 13, 1)]


def boom(f, x, y, mat="stone", n=24, seed=0, z=.1):
    dust(f, (x, y - .8, z), n, 3.0, .24, mat, seed)
    dust(f, (x, y - .4, z), n // 2, 2.2, .34, "white", seed + 50)


def clock_boxes(r=.62):
    b = disc(0, 0, 0, r * 2, .22, "gold", .03) + disc(0, -.10, 0, r * 1.7, .08, "white", .01)
    return b + [((math.sin(k * math.pi / 2) * r * .66, -.15, math.cos(k * math.pi / 2) * r * .66), (.08, .03, .08), "shadow", .005, None) for k in range(4)] + [((0, -.16, r * .22), (.07, .03, r * .55), "shadow", .005, None), ((r * .16, -.17, 0), (r * .42, .03, .07), "red", .005, None)]


def flying_clock(f0, f1, path, s=1.0, grow_at=None, per=3):
    """A clock with wings. Where they come from, nobody asked."""
    col = bpy.context.scene.collection.objects
    o = bpy.data.objects.new("Drop_clock", mesh("Clock", clock_boxes()))
    col.link(o)
    keyvec(o, "location", path)
    o.scale = (s, s, s)
    keys(o, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in beat(f0, f1, 9, -10, 10)])
    show(o, f0, f1)
    for side in (-1, 1):
        w = bpy.data.objects.new("Drop_wing", mesh(f"Wing{side}", [((side * (.18 + k * .22), .04, .05 - k * .03), (.24, .07, .44 - k * .07), "white", .03, None) for k in range(4)]))
        col.link(w)
        w.parent, w.location = o, (side * .60, .05, .10)
        keys(w, "rotation_euler", 1, [(f, math.radians(a * side), "SINE") for f, a in beat(f0, f1 + 3, per, -42, 30)])
        if grow_at:
            grow(w, [(f0, .01, "CONSTANT"), (grow_at, .01, "BACK"), (grow_at + 5, 1, "CONSTANT")])
        show(w, f0, f1)
    return o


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


def crash(f, f1, x, y, z, mats=("white", "tile"), seed=0, n=16):
    """Pieces of a ceiling."""
    r = random.Random(seed + f)
    for _ in range(n):
        a, b = r.uniform(.18, .5), r.uniform(.14, .34)
        o = build_boxes("Drop_piece", [((0, 0, 0), (a, b, .10), r.choice(mats), .02, None)])
        px, py = x + r.uniform(-1.9, 1.9), y + r.uniform(-1.5, .9)
        t = r.randint(7, 13)
        keyvec(o, "location", [(f, (x + r.uniform(-.9, .9), y, z), "QUAD"), (f + t, (px, py, .07), "CONSTANT")])
        for ax in (0, 1):
            keys(o, "rotation_euler", ax, [(f, r.uniform(-7, 7), "LINEAR"), (f + t, 0, "CONSTANT")])
        show(o, f, f1)


def car_boxes(m):
    """A little car seen from the front; origin on the ground in the middle."""
    b = [((0, 0, .62), (1.9, 3.4, .60), m, .10, None), ((0, .35, 1.18), (1.62, 1.9, .62), m, .12, None), ((0, -.62, 1.18), (1.42, .10, .46), "glassd", .04, None), ((0, -1.72, .60), (1.0, .08, .22), "metalb", .02, None), ((0, -1.72, .34), (1.9, .16, .18), "metal", .04, None)]
    b += [((q * .80, .35, 1.20), (.06, 1.5, .40), "glassd", .02, None) for q in (-1, 1)]
    return b + [((q * .72, -1.72, .68), (.34, .08, .26), "headlight", .04, None) for q in (-1, 1)] + [((q * .86, y, .32), (.30, .70, .64), "black", .12, None) for q in (-1, 1) for y in (-1.0, 1.1)]


def stand(spans_full, spans_rest):
    """The hot dog stand. spans_full = before the bite."""
    o = (SQUARE - .40, -.55, 0)
    dog_ = [((0, 0, 3.15), (1.5, .34, .30), "bread", .08, None), ((0, -.10, 3.26), (1.8, .24, .24), "sausage", .08, None)] + [((-.66 + k * .19, -.16, 3.40 + (.03 if k % 2 else -.02)), (.20, .12, .07), "petal", .02, None) for k in range(8)]
    low = [((0, 0, .55), (1.9, .9, 1.1), "red", .05, None), ((0, -.05, 1.14), (2.0, 1.05, .10), "white", .03, None), ((0, -.47, .6), (1.3, .04, .5), "petal", .02, None)] + [((s * .85, .30, 1.8), (.09, .09, 1.4), "white", .02, None) for s in (-1, 1)] + [((s * .6, -.5, .18), (.14, .36, .36), "black", .05, None) for s in (-1, 1)]
    low += [((-.6 + k * .18, -.25, 1.28), (.10, .10, .20), ("red", "petal")[k % 2], .03, None) for k in range(2)]
    left = awning(-.60, 0, 2.55, 1.0, "red", "white", 4, 1.3)
    right = awning(.45, 0, 2.55, 1.1, "white", "red", 4, 1.3)
    for name, bx, sp in (("Stand", low + left, spans_rest), ("Stand_top", right + dog_, spans_full)):
        ob = build_boxes(name, bx)
        ob.location = o
        show(ob, *sp)


def eaten_house(X):
    """A house that gets shorter. Every block belongs to the bite that takes it."""
    cuts = ((131, 1.35, 2.75, 1.30), (148, .10, 2.1, 1.55), (167, 1.9, 4.9, 2.5))
    parts = {186: [], **{c[0]: [] for c in cuts}}
    b = []
    for i in range(14):
        for k in range(8):
            x, z = -.75 + i * .5, .25 + k * .5
            w = 9 <= i <= 11 and 3 <= k <= 5
            b.append(((x, 1.25, z), (.5, .5, .5), "glass" if w else "cream", .012, "fit" if w else None))
    for k in range(4):
        for i in range(17 - 2 * k):
            b.append(((-1.5 + (i + k) * .5, 1.55 + k * .30, 4.2 + k * .42), (.5, 1.5, .44), "roof_red", .02, None))
    for q in b:
        f = next((c[0] for c in cuts if (q[0][0] - c[1]) ** 2 + (q[0][2] - c[2]) ** 2 < c[3] ** 2), 186)
        parts[f].append(q)
    for f, bx in parts.items():
        o = build_boxes("House_front", bx, jitter=.05)
        o.location = (X, 0, 0)
        show(o, 126, f)
    o = build_boxes("House_back", [((2.5, 4.6, 2.0), (7.0, .2, 4.0), "wallp", .01, None), ((-1.0, 3.0, 2.0), (.2, 3.2, 4.0), "wallp", .01, None), ((6.0, 3.0, 2.0), (.2, 3.2, 4.0), "cream", .01, None), ((2.5, 3.0, .03), (7, 3.4, .06), "oak", .01, None), ((3.6, 4.4, 2.3), (1.0, .08, .8), "kidtop", .02, None), ((-.2, 4.0, 1.0), (.8, .6, 2.0), "teal", .04, None)])
    o.location = (X, 0, 0)
    show(o, 126, 186)


def build_action_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo, mayor, dave = cast["milo"], cast["mayor"], cast["dave"]
    flat_ = (math.radians(90), 0, 0)
    # 1: he said it
    X = SQUARE
    P = (X + 1.30, -1.55, 0)
    stand([(0, 99), (666, 744), (1440, 1512)], [(0, 126), (666, 744), (1440, 1512)])
    say("eat", 0, 9, X - 1.15, -2.9, 2.62, 1.0, 1)
    beast("horse", 0, 42, [(0, (P[0], P[1], 2.05), Q), (6, P, C)], yaw=-8, sq=[(0, 1.05)] + land(6), nod=[(0, 20), (6, 10), (12, 0)], look=[(26, 0), (32, -34)], jaw=[(0, 34), (8, 0)], mood="wild", gait=(0, 6, 2, 30))
    beast("horse", 42, 94, [(42, P, C)], turn=[(42, -8), (48, -30)], look=[(42, -34), (48, -12), (70, -12), (74, -4)], tilt=[(60, 0), (68, 12), (80, 12), (84, -8)], nod=[(42, 0), (64, 6)], mood="calm")
    boom(6, P[0], P[1], "concrete", 32, 1)
    # 2: and then it looked at the stand
    beast("horse", 94, 126, [(94, P, "QUART"), (99, (X + 1.52, -.98, 0), C)], turn=[(94, -30), (99, -74)], nod=[(94, -26), (99, 22), (104, -4)] + beat(108, 126, 5, -6, 4), look=[(110, 0), (114, 52)], jaw=[(94, 10), (96, 42), (99, 0)] + chew(104, 126), mood="wild")
    for k, m in enumerate((("red", "white"), ("bread", "sausage"))):
        crumbs(99, X + .05, -1.5, 2.6, m, 16, k, 126, 1.3)
    dust(99, (X + .1, -1.2, 2.5), 16, 1.6, .2, "white", 4)
    # 3: a house is mostly crackers
    X = HOME
    eaten_house(X)
    B = (X + 1.45, 2.35)
    beast("horse", 126, 186, [(126, (B[0], B[1] + 1.3, 0), "QUART"), (131, (B[0], B[1], 0), C), (144, (B[0], B[1], 0), "QUART"), (148, (B[0] - .5, B[1] - .1, 0), C), (162, (B[0] - .5, B[1] - .1, 0), "QUART"), (167, (B[0], B[1], 0), C)], yaw=-6,
          nod=[(126, 20), (131, 0), (136, 0), (143, -10), (148, 18), (153, 0), (162, 0), (167, -40), (173, 0)], look=[(138, 0), (147, -40), (154, 0), (176, 0), (179, -30)], jaw=sorted({**dict(chew(133, 186)), 128: 44, 131: 0, 146: 44, 148: 0, 165: 46, 167: 0}.items()), mood="wild")
    for f, dx, z, m in ((131, 0, 2.6, ("cream", "oak")), (148, -1.1, 2.2, ("cream", "glass")), (167, .2, 4.0, ("roof_red", "cream"))):
        crumbs(f, B[0] + dx, .7, z, m, 24, f, 186, 2.0)
        dust(f, (B[0] + dx, .4, z), 14, 2.0, .28, "white", 9)
    yell(161, 180, X - 1.0, -3.0, 1.75, 1.1)
    big_mouth(milo, 159, 181)
    # 4: time flies
    X = STATION
    say("clock", 188, 204, X + 1.55, -2.2, 2.95, 1.0, -1)
    hold(build_boxes("Watch", held([((0, 0, 0), (.16, .05, .16), "gold", .02, None), ((0, -.03, 0), (.11, .02, .11), "white", .005, None)])), cast["boss"], "Arm.L", (0, -.52, .14), flat_, 186, 204)
    W = (X + 1.9, 3.3, 4.9)
    flying_clock(186, 234, [(186, W, C), (207, W, "SINE"), (214, (X + 2.2, .4, 4.3), "SINE"), (224, (X + .2, -1.2, 3.45), "SINE"), (234, (X - 2.9, -1.0, 4.6), C)], 1.35, 204)
    r = random.Random(61)
    for k in range(11):                                                                     # and then all of them
        a = 226 + k * 2
        y, z = r.uniform(-.8, 2.6), r.uniform(2.9, 5.2)
        d = 1 if k % 3 else -1
        flying_clock(a, min(258, a + 22), [(a, (X + .3 - d * 4.6, y, z), L), (a + 11, (X + .3, y, z + r.uniform(-.3, .8)), L), (a + 22, (X + .3 + d * 4.6, y, z + .5), C)], r.uniform(.45, .8), None, 2)
    beast("horse", 230, 258, [(230, (X + 3.4, 1.3, 0), C)], yaw=-40, jaw=chew(230, 258), look=beat(230, 258, 9, -20, 20), nod=beat(230, 258, 7, -14, 2), s=.95, mood="calm")
    # 5: on a roll
    X = HILL
    roll = []
    for j in range(-4, 5):
        for k in range(-4, 5):
            d = math.hypot(j, k)
            if d < 4.5:
                roll.append(((0, j * .25, k * .25), (2.5 - .10 * max(0, d - 2), .255, .255), "wax" if d > 3.4 and (j + 2 * k) % 5 == 0 else "bread", .05, None))
    ro = build_boxes("Big_roll", roll, jitter=.10)
    keyvec(ro, "location", [(f, (X + .25, -1.9, 1.08 + (.08 if k % 2 else 0)), "SINE") for k, f in enumerate(range(258, 334, 4))])
    keys(ro, "rotation_euler", 0, [(258, 0, L), (330, 19, C)])
    show(ro, 258, 330)
    for a, b, m in ((258, 306, "wild"), (306, 330, "angry")):                                   # somebody is hungry
        pts = [(f, (X + (2.35 if f < 300 else 2.15), 2.6 - 2.2 * min(1, max(0, (f - 262) / 50)), .22 if k % 2 else 0), "SINE") for k, f in enumerate(range(258, 334, 4)) if a - 4 <= f <= b + 4]
        beast("horse", a, b, pts, yaw=-10, gait=(a, b, 4, 46), nod=[(a, 12)] + ([(311, 0), (315, 30), (319, 4)] if a == 306 else []), look=[(a, -14)] + ([(311, -50), (319, -20)] if a == 306 else []), jaw=beat(a, b, 5, 6, 34), pitch=beat(a, b, 4, -5, 5), mood=m)
    for f in range(258, 330, 6):
        dust(f, (X + .25, -2.7, .1), 5, 1.6, .16, "bread", f)
    crumbs(315, X + 1.2, -1.9, 1.8, ("bread", "wax"), 16, 3, 330)
    for k in range(18):                                                                     # the town goes by
        for s_ in (-1, 1):
            t = []
            if (k + (s_ > 0)) % 2:
                tree(t, 0, 0, random.Random(k * 2 + s_), "leaves_pink" if k % 3 == 0 else "leaves", 1.3)
            else:
                t += lamp(0, 0)
            o = build_boxes("Passing", t)
            y = -34 + k * 4.4
            keyvec(o, "location", [(258, (X + .3 + s_ * 5.6, y, 0), L), (330, (X + .3 + s_ * 5.6, y + 34, 0), C)])
            show(o, min(329, 258 + max(0, math.ceil((-3.6 - y) / 34 * 72))), 330)
    for k in range(22):
        o = build_boxes("Passing_line", [((0, 0, 0), (.20, 1.7, .02), "white", .003, None)])
        y = -40 + k * 4.0
        keyvec(o, "location", [(258, (X + .3, y, .035), L), (330, (X + .3, y + 34, .035), C)])
        show(o, 258, 330)
    yell(299, 322, X - 1.85, -2.6, 1.75, 1.1)
    big_mouth(milo, 297, 323)
    big_mouth(dave, 312, 330)
    # 6: there wasn't
    X = COUNCIL
    say("elephant", 334, 373, X + 2.1, -2.4, 3.15, .95, -1)
    tb = build_boxes("Table", [((0, 0, .95), (3.0, 1.1, .12), "oak", .03, None), ((0, 0, .45), (1.6, .5, .9), "spruce", .03, None)] + [((q, -.1, 1.06), (.34, .44, .02), "white", .003, None) for q in (-.9, .1, 1.0)])
    tb.location = (X + .35, -.6, 0)
    keys(tb, "scale", 2, [(330, 1, C), (375, 1, "QUART"), (378, .12, C)])
    show(tb, 330, 432)
    E = (X + .25, .25, 0)
    beast("elephant", 373, 404, [(373, E, C)], s=1.12, yaw=-8, sq=[(373, .1), (378, 1.16), (382, .92), (386, 1)], look=[(388, 0), (393, -22)], tilt=beat(378, 404, 8, -4, 4), nod=[(373, 0), (380, -20), (388, 0)], mood="wild")
    beast("elephant", 404, 432, [(404, E, C)], s=1.12, yaw=-8, look=[(404, -22), (408, 0), (424, -18)], nod=[(404, 0), (410, 22), (416, -8), (422, 0)], mood="calm")
    boom(376, E[0], -1.0, "oak", 30, 6)
    for k in range(12):
        drops("white", 1, 376 + k % 3, 0, (X + .9, -.8, 1.2), (X + .6, -2.4, .05), (.34, .02, .44), (2.4, .9, 0), 2.6, 60 + k, 26, None, 432)
    beast("horse", 404, 432, [(404, (X + 3.3, -.3, 0), C)], yaw=-34, s=.95, jaw=chew(404, 432), look=beat(404, 432, 12, -22, 6), mood="calm")            # papers taste fine
    yell(399, 422, X - 1.1, -3.0, 1.75, 1.1)
    big_mouth(milo, 397, 423)
    # 7: shh
    X = MARKET
    beast("horse", 432, 522, [(432, (X + 4.6, 2.4, 0), L), (470, (X + 3.3, 1.0, 0), C)], yaw=-34, gait=(432, 470, 9, 20), nod=beat(470, 522, 14, 0, 8), look=beat(470, 522, 18, -14, 8), jaw=chew(486, 522), mood="calm")
    for k in range(9):                                                                      # you can hear the butterflies
        col = ("petal", "petalr", "kidtop", "white")[k % 4]
        r = random.Random(90 + k)
        pts = [(f, (X + r.uniform(-2.6, 3.2), r.uniform(-3.2, .5), r.uniform(1.6, 3.9)), "SINE") for f in range(426, 540, 18)]
        for s_ in (-1, 1):
            o = build_boxes("Drop_wing", [((s_ * .08, 0, 0), (.15, .03, .20), col, .02, None)])
            keyvec(o, "location", pts)
            keys(o, "rotation_euler", 2, [(f, a * s_, "SINE") for f, a in beat(432, 524, 3, -.2, 1.2)])
            show(o, 432, 522)
    for k, x in enumerate((-.95, 1.35, .35)):
        o = build_boxes("Bubble", [((0, .04, 0), (.62, .06, .46), "white", .04, None)] + [((q, 0, 0), (.09, .05, .09), "shadow", .01, None) for q in (-.16, 0, .16)])
        o.location = (X + x + .35, (-3.0, -1.9, .4)[k] + .1, 2.45)
        grow(o, [(482 + k * 5, .1, "BACK"), (487 + k * 5, 1, C)])
        show(o, 482 + k * 5, 522)
    # 8 and 9: oh no
    X = STUDIO
    desk = [((0, 0, 1.02), (2.3, .9, .10), "oak", .03, None)] + [((s * 1.0, 0, .5), (.12, .7, 1.0), "metalb", .03, None) for s in (-1, 1)] + [((.72, .05, 1.12), (.5, .34, .10), "metalb", .02, None)] + [((.56 + k * .11, -.02, 1.20), (.06, .06, .07), ("litred", "spark", "lime", "litblue")[k], .01, None) for k in range(4)]
    dk = build_boxes("Mic_desk", desk)
    dk.location = (X + .05, -3.45, 0)
    keys(dk, "location", 2, [(594, 0, C)] + [(f, v, "SINE") for f, v in beat(624, 648, 2, 0, .05)])
    show(dk, 522, 666)
    mc = build_boxes("Mic", [((0, 0, 0), (.20, .20, .32), "metal", .06, None), ((0, 0, -.20), (.22, .22, .08), "gold", .03, None), ((.24, .04, -.30), (.44, .05, .05), "metalb", .01, None), ((.44, .04, -.10), (.05, .05, .44), "metalb", .01, None)])
    mc.location = (X + .12, -3.35, 1.52)
    show(mc, 522, 666)
    hold(build_boxes("Headphones", [((0, .50, 0), (.56, .07, .14), "red", .03, None)] + [((s * .27, .24, 0), (.09, .28, .24), "red", .04, None) for s in (-1, 1)] + [((s * .27, .42, 0), (.06, .20, .10), "metalb", .02, None) for s in (-1, 1)]), milo, "Head", (0, 0, 0), (0, 0, 0), 522, 666)
    for on, (a, b) in ((0, (522, 556)), (1, (556, 666))):
        m = "litred" if on else "metal"
        o = build_boxes("On_air", [((0, 0, 0), (2.5, .16, .84), "black", .04, None)] + sign("ON AIR", 0, -.12, 0, .095, m) + [((0, -.10, s * .38), (2.4, .04, .05), m, .01, None) for s in (-1, 1)] + [((s * 1.2, -.10, 0), (.05, .04, .76), m, .01, None) for s in (-1, 1)])
        o.location = (X - 1.60, 1.02, 3.95)
        show(o, a, b)
    for k, ic in enumerate(("horse", "clock", "roll", "elephant", "horse")):                       # all of it. again
        x, z = ((.30, 2.55), (1.15, 2.95), (1.9, 2.3), (1.55, 3.65), (.45, 3.45))[k]
        say(ic, 595 + k * 5, 626, X + x, -2.3 + .05 * k, z, .74, -1)
    beast("elephant", 626, 666, [(626, (X + 2.2, 5.2, .2), "QUART"), (631, (X + 2.2, 3.1, .2), C)], s=1.05, yaw=-8, look=beat(632, 666, 9, -18, 12), nod=[(626, 16), (632, -18), (640, 4)], mood="wild")
    for k in range(8):
        a = 626 + k * 3
        flying_clock(a, min(666, a + 24), [(a, (X + 3.9, .2, 2.4 + k % 3 * .7), L), (a + 24, (X - 3.9, -.9 + .2 * (k % 4), 2.5 + k % 4 * .6), C)], .55 + .1 * (k % 3), None, 2)
    for k in range(7):
        x, y = X + (1.1, 2.1, -1.7, 1.6, .55, 2.6, -2.3)[k], (-2.2, -2.9, -1.0, -3.6, -1.2, -1.5, -2.0)[k]
        f = 628 + k * 3
        pet(("cat1", "dog1", "cat2", "dog2", "cat3", "cat4", "cat1")[k], f - 7, 666, [(f - 7, (x, y, 6.5), Q), (f, (x, y, 0), C)], random.Random(k).uniform(-30, 30), 1.0, 5, land(f))
    crash(626, 666, X + .6, -1.0, 6.0, seed=9, n=16)
    dust(628, (X + 2.2, .9, 2.8), 26, 2.6, .30, "teal", 3)
    # 10: starting with the horse
    X = SQUARE
    sh = build_boxes("Shade", disc(0, 0, 0, 2.6, .012, "shadow", .004))
    sh.rotation_euler = (math.radians(90), 0, 0)
    sh.location = (P[0], P[1] - .1, .035)
    grow(sh, [(676, .08, "SINE"), (744, .95, C)])
    show(sh, 676, 744)
    follow_sign(1440, 1512, X - .35, -2.95, 2.95)
    say("eat", 735, 744, X - 1.15, -2.9, 2.62, 1.0, 1, False)
    beast("horse", 700, 744, [(700, (P[0], P[1], 30), L), (722, (P[0], P[1], 14), L), (744, (P[0], P[1], 2.05), C)], yaw=-8, gait=(700, 744, 3, 34), nod=beat(702, 744, 7, 8, 20), tilt=beat(700, 744, 5, -8, 8), jaw=[(700, 34)], mood="wild")


def build_tiktok_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo, girl, jax = cast["milo"], cast["girl"], cast["jax"]
    flat_ = (math.radians(90), 0, 0)
    # the couch was new
    X = LIVING
    c = "roof_blue"
    left = [((-.95, 0, .38), (.95, .95, .36), c, .08, None), ((-.95, .42, .80), (.95, .26, .78), c, .08, None), ((-1.50, 0, .50), (.28, 1.0, .74), c, .08, None), ((-.95, -.05, .60), (.86, .76, .16), "kidtop", .06, None)]
    right = [((.45, 0, .38), (1.85, .95, .36), c, .08, None), ((.45, .42, .80), (1.85, .26, .78), c, .08, None), ((1.50, 0, .50), (.28, 1.0, .74), c, .08, None), ((0.0, -.05, .60), (.86, .76, .16), "kidtop", .06, None), ((.90, -.05, .60), (.86, .76, .16), "kidtop", .06, None)]
    S = (X + .45, -1.15, 0)
    for bx, sp in ((left, [(744, 822), (1182, 1272)]), (right, [(744, 764)])):
        o = build_boxes("Couch", bx)
        o.location = S
        show(o, *sp)
    foam = build_boxes("Couch_foam", [((0, 0, .42 + k * .16), (.22 + .1 * (k % 2), .6, .17), "white", .06, None) for k in range(4)])
    foam.location = (S[0] - .42, S[1], 0)
    show(foam, (764, 822), (1182, 1272))
    beast("horse", 744, 786, [(744, (X + 2.35, -.55, 0), C)], turn=[(744, -62)], nod=[(744, 0), (756, -14), (764, 62), (769, 64), (776, 4)], jaw=sorted({**dict(chew(770, 786)), 758: 40, 764: 0}.items()), look=[(776, 0), (780, 30)], mood="wild")
    crumbs(764, X + 1.0, -1.7, 1.1, ("roof_blue", "white", "kidtop"), 22, 4, 822, 1.6)
    dust(764, (X + 1.0, -1.6, 1.0), 14, 1.6, .22, "white", 5)
    page = [((0, 0, 0), (.62, .03, .80), "white", .004, None)] + [((-.03, -.022, .20 - k * .10), (.40 - .08 * (k % 2), .01, .035), "roof_blue", .001, None) for k in range(4)] + [((q, -.024, z), (.05 + w, .012, .05), "litred", .001, None) for q, z, w in ((.14, -.20, 0), (.14, -.25, 0), (.14, -.30, 0), (.18, -.155, .08), (.17, -.235, .05))] + [((.14, -.024, -.35), (.05, .012, .05), "litred", .001, None)]
    hold(build_boxes("Donut_page", held(page)), milo, "Arm.L", (0, -.80, .10), flat_, 786, 800)
    beast("horse", 786, 822, [(786, (X + 1.75, -1.5, 0), "QUART"), (799, (X + 1.55, -1.75, 0), C)], yaw=-50, nod=[(786, 0), (792, -16), (800, 26), (806, 0)], jaw=sorted({**dict(chew(804, 822)), 794: 42, 800: 0}.items()), look=[(806, 0), (810, 34)], mood="wild")
    crumbs(800, X - .1, -3.5, 1.6, ("white", "white"), 9, 5, 822, .8)
    yell(801, 818, X - 1.05, -3.0, 1.75, 1.1)
    big_mouth(milo, 799, 819)
    # it was sunny
    X = PLAY
    say("pets", 824, 846, X + 1.75, -2.1, 2.85, 1.0, -1)
    r = random.Random(71)
    kinds = ("cat1", "dog1", "cat2", "dog2", "cat3", "cat4", "dog1", "cat1")
    spots = [(.25, -2.5), (2.35, -2.7), (-2.3, -1.9), (.9, -.9), (3.1, -1.2), (-.3, -1.0), (1.7, -.2), (-1.9, -.3), (.2, .6), (2.7, .8), (-3.2, .5), (1.2, 1.9), (3.9, .3), (-.9, 1.6), (2.0, -3.6), (-.15, -3.9)]
    for k, (x, y) in enumerate(spots):
        f = 856 + int(k * 1.6)
        pet(kinds[k % 8], max(846, f - 9), 902, [(f - 9, (X + x, y, 8.5), Q), (f, (X + x, y, 0), Q)] + [(f + 10 + j * 8, (X + x + (.0 if j < 1 else .12 * j), y, .30 if j % 2 == 0 else 0), Q) for j in range(5)], r.uniform(-50, 50), 1.1, r.choice((-5, 5)), land(f))
    for k in range(16):                                                                     # a proper shower
        f = 870 + k * 2
        x, y = X + r.uniform(-3.5, 4.5), r.uniform(.5, 4.5)
        pet(kinds[(k * 3) % 8], f, 902, [(f, (x, y, 8.0), Q), (f + 9, (x, y, 0), C)], r.uniform(-60, 60), 1.0, 5, land(f + 9))
    yell(877, 897, X - 1.05, -3.0, 1.75, 1.1)
    big_mouth(milo, 875, 898)
    M = (X - .55, -3.0)
    for k, (x, y, z, kd, a) in enumerate(((-.0, .02, 1.94, "cat1", 0), (-.52, -.55, 0, "cat2", 20), (.55, -.45, 0, "cat3", -20), (1.05, .35, 0, "cat4", -30), (-1.0, .3, 0, "cat1", 30), (.50, 1.3, 0, "cat3", -10), (1.70, .0, 0, "cat2", -40), (1.30, 1.5, 0, "cat1", -16))):
        o = pet(kd, 902, 936, [(902, (M[0] + x, M[1] + y, z), C)], a, 1.0, 0, beat(902, 936, 9 + k % 3, 1, 1.05))
    hold(build_boxes("Drop_ninth", [((x, z + .0, -y), (a, c_, b), m, bev, uv) for (x, y, z), (a, b, c_), m, bev, uv in critter(*PETS["cat4"])]), milo, "Torso", (0, .28, .34), (0, 0, 0), 902, 936)
    beast("horse", 902, 936, [(902, (X + 2.9, .9, 0), C)], yaw=-32, jaw=chew(902, 936), look=beat(902, 936, 12, -16, 6), mood="calm")
    # wish you were here
    X = MOONY
    c0 = (X + 1.5, 9.0, 9.0)
    o = build_boxes("Moon", [((i * .5, j * .5, k * .5), (.49, .49, .49), "metal" if (i * 5 + k * 3 + j) % 11 == 0 else "moon", .05, None) for i in range(-5, 6) for j in range(-5, 2) for k in range(-5, 6) if 3.9 < math.sqrt(i * i + j * j + k * k) < 5.3] + [((s * .62, -2.80, .50), (.42, .12, .52), "shadow", .05, None) for s in (-1, 1)] + [((s * .62 + .1, -2.87, .63), (.14, .05, .16), "white", .02, None) for s in (-1, 1)] + [((q * .28, -2.80, -.50 - .14 * (2 - abs(q))), (.30, .12, .18), "shadow", .03, None) for q in range(-2, 3)], jitter=.06)
    o.location = c0
    show(o, 936, 1014)
    hold(build_boxes("Flag", [((0, 0, .5), (.05, .05, 1.5), "metal", .01, None), ((.34, 0, 1.0), (.62, .05, .42), "lilac", .02, None)]), cast["grandma"], "Arm.L", (0, -.66, .06), (math.radians(160), 0, 0), 963, 988)
    mb = build_boxes("Mailbox", [((0, 0, .55), (.12, .12, 1.1), "oak", .02, None), ((0, 0, 1.28), (.46, .70, .46), "red", .08, None), ((0, -.36, 1.26), (.34, .03, .30), "shadow", .03, None), ((.27, 0, 1.55), (.05, .08, .40), "petal", .01, None)])
    mb.location = (X + .55, -2.0, 0)
    show(mb, 936, 1014)
    card = [((0, 0, 0), (.72, .03, .50), "white", .006, None), ((0, -.022, 0), (.64, .01, .42), "roof_blue", .002, None), ((.05, -.03, .02), (.26, .01, .26), "moon", .03, None), ((-.10, -.04, .0), (.10, .01, .16), "lilac", .01, None)]
    hold(build_boxes("Donut_card", held(card)), milo, "Arm.R", (-.05, -.84, .10), flat_, 988, 1014)
    r = random.Random(81)
    for k in range(20):
        f = 986 + int(k * 1.1)
        o = bpy.data.objects.new("Drop_card", mesh("Card", card))
        bpy.context.scene.collection.objects.link(o)
        x, y = X + r.uniform(-.4, 3.2), r.uniform(-3.2, .6)
        keyvec(o, "location", [(f - 12, (x + .6, y, 5.6), L), (f + 12, (x, y, .05), C)])
        for a in (0, 2):
            keys(o, "rotation_euler", a, [(f - 12, r.uniform(-5, 5), L), (f + 12, 1.57 if a == 0 else r.uniform(-1, 1), C)])
        show(o, max(988, f - 12), 1014)
    beast("horse", 988, 1014, [(988, (X + 2.0, -.6, 0), C)], yaw=-42, nod=[(988, -10), (996, 16), (1000, 0)], jaw=sorted({**dict(chew(1000, 1014)), 993: 40, 996: 0}.items()), mood="calm")
    # a table for two, and six more
    X = PIER
    say("fish", 1017, 1044, X + 1.95, -2.2, 2.75, 1.0, -1)
    tab = build_boxes("Dinner", [((0, 0, .92), (1.3, 1.0, .08), "white", .03, None), ((0, 0, .46), (.12, .12, .9), "metalb", .02, None), ((0, 0, .04), (.6, .6, .08), "metalb", .02, None), ((0, .1, 1.12), (.10, .10, .30), "wax", .02, None), ((0, .1, 1.31), (.07, .07, .10), "spark", .02, None)] + [((q, -.1, .98), (.36, .36, .04), "kidtop", .02, None) for q in (-.4, .4)])
    tab.location = (X + .10, -2.2, 0)
    show(tab, 1014, 1104)
    for k, (kd, x, y, yw, f) in enumerate((("fish2", .15, -1.0, 0, 1056), ("fish", 2.35, -1.2, -24, 1060), ("fish3", -2.2, -.9, 24, 1063), ("fish", -.95, .2, 8, 1066), ("fish3", 1.3, .4, -8, 1069), ("fish2", 3.3, .2, -26, 1072), ("fish2", -3.1, .8, 24, 1075))):
        a = f - 12
        m = "calm" if k % 2 else "wild"
        beast(kd, a, 1104, [(a, (X + x * 1.2, 4.6, -1.2), "QUART"), (f - 5, (X + x, (y + 4.6) / 2, 4.0), Q), (f, (X + x, y, 0), C)], s=1.15, yaw=yw, sq=land(f), look=[(a, 0), (1076 + k, 0), (1081 + k, (-20, 20)[k % 2])], tilt=beat(f + 6, 1104, 8 + k % 3, -5, 5), jaw=beat(f, 1104, 5, 0, 24), mood=m)
        dust(f, (X + x, y - .2, .1), 9, 1.2, .16, "tear", k)
    for k in range(3):
        dust(1046 + k * 7, (X + (.2, 2.4, -1.6)[k], 3.6, .2), 16, 2.0, .26, "tear", 30 + k)
    # back to you
    X = NEWSR
    dk = build_boxes("News_desk", [((0, 0, .48), (3.0, .8, .96), "roof_blue", .05, None), ((0, -.05, 1.00), (3.2, 1.0, .10), "white", .03, None), ((0, -.42, .50), (2.2, .04, .50), "white", .02, None)] + sign("NEWS", 0, -.47, .50, .075, "litred") + [((-.8 + k * .1, -.1, 1.08 + k * .01), (.40, .30, .03), "white", .004, None) for k in range(2)])
    dk.location = (X + .65, -2.5, 0)
    show(dk, 1104, 1182)
    say("pets", 1107, 1128, X + 1.35, -1.5, 2.85, .9, -1)
    beast("elephant", 1128, 1182, [(1128, (X + 6.2, .6, 0), L), (1182, (X - 1.6, .6, 0), C)], yaw=-80, s=.92, gait=(1128, 1182, 7, 24), nod=beat(1128, 1182, 7, -10, 10), mood="wild")
    beast("horse", 1136, 1182, [(1136, (X + 5.0, -1.3, 0), L), (1152, (X + 2.9, -1.5, 0), C)], yaw=-64, gait=(1136, 1152, 4, 34), nod=[(1136, 0), (1152, -8), (1158, 46), (1163, 46), (1168, 0)], jaw=sorted({**dict(chew(1164, 1182)), 1154: 40, 1158: 0}.items()), look=[(1166, 0), (1170, 30)], mood="calm")
    crumbs(1158, X + 1.6, -2.9, 1.2, ("roof_blue", "white"), 16, 7, 1182, 1.2)
    for k in range(7):
        f = 1132 + k * 5
        pet(("cat1", "dog1", "cat3", "dog2", "cat4", "cat2", "dog1")[k], f, 1182, [(f + j * 4, (X + 4.5 - j * .62, -3.25 + .12 * (k % 3), .34 if j % 2 else 0), "SINE") for j in range(13)], -80, 1.1)
    # go home
    X = LIVING
    say("home", 1184, 1200, X - .55, -2.9, 2.75, .95, -1)
    beast("horse", 1182, 1206, [(1182, (X + 1.9, -1.3, 0), C), (1200, (X + 1.9, -1.3, 0), C)], yaw=-36, look=[(1182, 0), (1188, -10)], tilt=[(1190, 0), (1196, 12)], mood="calm")
    beast("horse", 1206, 1230, [(1206, (X + 1.2, -.7, 0), L), (1216, (X - 1.3, .9, 0), L), (1222, (X + .6, -.3, 0), C)], turn=[(1206, -100), (1216, -100), (1219, 40), (1224, -20)], gait=(1206, 1222, 3, 36), mood="calm")
    suit = [((0, 0, 0), (.80, .30, .58), "oak", .05, None), ((0, 0, .34), (.26, .08, .10), "metalb", .02, None), ((0, -.16, 0), (.10, .03, .58), "gold", .01, None)]
    so = build_boxes("Suitcase", suit)
    keyvec(so, "location", [(1219, (X + .2, -1.9, 2.6), Q), (1225, (X + .35, -2.5, .30), C), (1230, (X + 2.9, -2.6, .30), C)])
    show(so, 1219, 1272)
    dust(1225, (X + .35, -2.8, .1), 10, 1.2, .18, "white", 2)
    tv = build_boxes("Sofa2", [((0, 0, .26), (3.4, 1.0, .40), "roof_blue", .08, None), ((0, .46, .78), (3.4, .26, .86), "roof_blue", .08, None), ((-1.72, 0, .48), (.28, 1.05, .76), "roof_blue", .08, None), ((1.72, 0, .48), (.28, 1.05, .76), "white", .08, None)])
    tv.location = (X + .35, -1.9, 0)
    show(tv, 1230, 1272)
    beast("horse", 1230, 1272, [(1230, (X + 1.05, -1.35, .25), C)], yaw=-6, s=.98, pitch=[(1230, -24)], nod=[(1230, 26), (1246, 26), (1250, 18)], look=[(1230, 0), (1248, 0), (1253, -34), (1264, -34), (1268, 0)], jaw=chew(1234, 1246), mood="calm")
    for k, f in enumerate(range(1230, 1264, 3)):
        drops("star", 1, f, 0, (X + 1.0, -3.2, 1.6), (X + .9, -2.9, 2.35), (.09, .09, .09), (.3, .1, .1), .5, k, 8, None, 1272)           # popcorn
    bk = build_boxes("Popcorn", [((0, 0, 0), (.50, .50, .50), "red", .03, None), ((0, -.26, 0), (.12, .02, .50), "white", .003, None), ((-.18, -.26, 0), (.08, .02, .50), "white", .003, None), ((.18, -.26, 0), (.08, .02, .50), "white", .003, None), ((0, 0, .28), (.46, .46, .14), "star", .05, None)])
    bk.location = (X + 1.0, -3.2, 1.35)
    show(bk, 1230, 1272)
    # one coffee please
    X = COFFEE
    wrong = ([((0, 0, .22), (.62, .22, .30), "carrot", .06, None), ((.40, 0, .22), (.14, .16, .42), "red", .04, None), ((-.2, -.12, .28), (.08, .02, .08), "shadow", .005, None)],
             [((0, 0, .30), (.24, .30, .60), "spruce", .05, None), ((0, -.20, .10), (.26, .62, .20), "spruce", .05, None), ((0, -.20, .02), (.30, .68, .06), "black", .02, None)],
             [((0, 0, .12), (.34, .34, .24), "roof_red", .04, None), ((0, 0, .50), (.34, .34, .56), "leaves", .08, None), ((.24, 0, .52), (.20, .18, .30), "leaves", .05, None)])
    for k, bx in enumerate(wrong):
        f = 1280 + k * 12
        o = build_boxes("Order", bx)
        x = X + (.15, .80, 1.40)[k]
        keyvec(o, "location", [(f - 4, (X + 1.1, -.2, 1.5), "QUART"), (f, (x, -.55, 2.1), Q), (f + 4, (x, -.62, 1.34), C)])
        show(o, f - 4, 1356)
    wc = build_boxes("Order_clock", disc(0, 0, 0, 1.15, .12, "white", .03) + disc(0, .02, 0, 1.32, .10, "metalb", .03))
    wc.location = (X + 3.9, 1.55, 3.3)
    show(wc, 1272, 1356)
    for n, (w, h, turns) in enumerate(((.07, .44, 4), (.09, .30, .6667))):
        o = build_boxes("Order_hand", [((0, 0, h / 2), (w, .04, h), "red" if n == 0 else "shadow", .005, None)])
        o.location = (X + 3.9, 1.44 - .03 * n, 3.3)
        keys(o, "rotation_euler", 1, [(1272, 0, L), (1332, turns * 2 * math.pi, C)])
        show(o, 1272, 1356)
    cup = [((0, 0, 0), (.15, .15, .17), "white", .03, None), ((.10, 0, 0), (.06, .04, .09), "white", .01, None), ((0, 0, .085), (.11, .11, .02), "horsed", .005, None)]
    hold(build_boxes("Donut_cup", held(cup)), milo, "Arm.R", (0, -.72, .10), flat_, 1332, 1356)
    for f in range(1332, 1356, 4):
        o = build_boxes("Drop_steam", [((0, 0, 0), (.09, .09, .09), "steam", .02, None)])
        keyvec(o, "location", [(f, (X - .78, -3.55, 1.75), L), (f + 14, (X - .70, -3.55, 2.25), C)])
        show(o, f, min(f + 14, 1356))
    beast("horse", 1332, 1356, [(1332, (X + 1.55, -1.75, 0), C)], yaw=-34, nod=[(1332, 0), (1346, 0), (1351, 14)], look=[(1332, -10)], tilt=[(1338, 0), (1344, 12)], mood="wild")
    # it was so quiet
    X = GARAGE
    for bites, sp in (((), (1356, 1386)), ((1,), (1386, 1404)), ((1, 2), (1404, 1440))):
        bx = []
        for i in range(13):
            for k in range(9):
                x, z = -2.0 + i * .5, .25 + k * .5
                if 3 <= i <= 9 and k <= 6:
                    m, q = ("white", "metal")[k % 2], .30
                else:
                    m, q = "brickred", .5
                if 1 in bites and (x - .9) ** 2 + (z - 2.5) ** 2 < 1.15 ** 2 or 2 in bites and (x - 2.4) ** 2 + (z - 3.0) ** 2 < 1.5 ** 2:
                    continue
                bx.append(((x, 1.3, z), (.5, q, .5), m, .012, None))
        if 2 not in bites:
            bx.append(((1.0, 1.9, 4.75), (7.0, 2.2, .35), "roof_blue", .05, None))
        else:
            bx.append(((-.7, 1.9, 4.75), (3.4, 2.2, .35), "roof_blue", .05, None))
        o = build_boxes("Garage_front", bx, jitter=.05)
        o.location = (X, 0, 0)
        show(o, sp)
    car = build_boxes("Car_in_there", car_boxes("lime"))
    car.location = (X + 1.2, 3.6, 0)
    show(car, 1356, 1440)
    G = (X + 2.15, -.55, 0)
    beast("horse", 1356, 1398, [(1356, G, C), (1380, G, "QUART"), (1386, (X + 2.0, -.35, 0), C)], turn=[(1356, -58), (1380, -58), (1385, -120)], look=[(1360, 0), (1380, 0), (1386, -14)], nod=[(1380, -8), (1386, 8), (1392, 0)], jaw=sorted({**dict(chew(1390, 1398)), 1383: 42, 1386: 0}.items()), mood="calm")
    beast("horse", 1398, 1440, [(1398, (X + 2.3, -.45, 0), C)], turn=[(1398, -120), (1408, -120), (1414, -38)], nod=[(1398, 0), (1400, -14), (1404, 10), (1410, 0)], jaw=sorted({**dict(chew(1408, 1440)), 1401: 42, 1404: 0}.items()), mood="calm")
    for f, x, z in ((1386, .9, 2.5), (1404, 2.4, 3.0)):
        crumbs(f, X + x, .6, z, ("white", "brickred", "metal"), 20, f, 1440, 1.6)
        dust(f, (X + x, .5, z), 10, 1.6, .22, "white", 8)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (SQUARE, HOME, STATION, HILL, COUNCIL, MARKET, STUDIO, LIVING, PLAY, MOONY, PIER, NEWSR, COFFEE, GARAGE)]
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
    # 1 it drops / him / that
    V(0, (SQUARE + .20, -2.2, 2.05), 7.0, -6, -1.0, to=6.2, p1=(SQUARE + .15, -2.2, 1.80), up1=-.4, snap=(4, 9), who=("milo@12-36",), shake=((6, 18, .32),)),
    V(36, (SQUARE - .35, -2.5, 1.70), 4.9, 14, .1, to=4.3, who=("milo@36-52",)),
    # 2 it heard / kidding / crunch / he looks at us
    V(60, (SQUARE + 1.05, -2.2, 2.25), 5.2, -14, -.2, to=3.9, focus=(SQUARE + 1.0, -2.6, 2.6), fs=12),
    V(78, (SQUARE - .55, -2.6, 1.72), 4.6, 12, 0, to=4.2, who=("milo",)),
    V(94, (SQUARE + .30, -1.8, 2.05), 7.0, -4, -.5, to=6.2, who=("milo",), fs=14, shake=((99, 111, .28),)),
    # 3 through the wall / one more / and the roof
    V(126, (HOME + .10, -1.6, 2.20), 7.9, 4, -.4, to=6.7, who=("milo",), fs=16, shake=((131, 143, .28),)),
    V(144, (HOME + 1.0, -.4, 2.45), 6.0, -14, -.5, to=5.0, focus=(HOME + 1.0, .8, 2.5), fs=14, shake=((148, 158, .25),)),
    V(158, (HOME - .60, -2.4, 1.85), 5.6, 2, -.3, to=4.6, snap=(160, 163), who=("milo",), fs=12, shake=((161, 180, .16),)),
    # 4 look at the time / hey / all of them
    V(186, (STATION + .60, -2.2, 1.95), 5.4, -12, .1, to=4.9, focus="boss", who=("boss@186-202",)),
    V(206, (STATION + .20, -1.7, 2.55), 7.6, 8, -1.5, to=7.0, fs=16),
    V(230, (STATION + .25, -2.2, 2.05), 7.0, -6, -.3, to=6.2, who=("milo", "boss"), fs=14),
    # 5 from the air / no brakes / it is right behind him
    V(258, (0, 0, 0), 1, fs=16, fly=[(258, (HILL + .4, .6, 1.8), 13.0, 30, 7.0), (276, (HILL + .1, -1.9, 2.2), 7.6, 10, -.3), (282, (HILL + .1, -1.9, 2.2), 7.4, 8, -.5)], shake=((258, 330, .05),)),
    V(282, (HILL + .30, -2.0, 2.75), 6.0, -14, -1.3, to=5.4, focus="dave", who=("dave",), shake=((282, 306, .06),)),
    V(296, (HILL - .74, -2.2, 2.10), 7.4, 6, -.3, to=7.0, snap=(297, 300), who=("milo", "dave"), fs=16, shake=((306, 330, .06),)),
    # 6 a speech / there is nothing there / now there is / it has his eye on the hat
    V(330, (COUNCIL + 1.25, -2.4, 2.10), 5.2, 10, -.1, to=4.8, focus="mayor", who=("mayor",)),
    V(354, (COUNCIL + .10, -2.2, 2.10), 7.0, -8, .2, to=6.8, who=("milo", "mayor@354-370"), fs=14, shake=((376, 392, .36),)),
    V(394, (COUNCIL - .55, -2.5, 1.85), 5.2, 8, -.2, to=4.5, snap=(396, 399), fs=12, who=("milo",), shake=((397, 406, .10),)),
    V(408, (COUNCIL + .10, -2.1, 2.10), 7.2, -4, .1, to=6.6, who=("milo", "mayor@408-432"), fs=14),
    # 7 from the air, without a sound / thumbs up / so nice
    V(432, (0, 0, 0), 1, fs=16, who=("milo@466-474",), fly=[(432, (MARKET + .4, 1.0, 2.0), 14.0, -30, 7.5), (462, (MARKET + .15, -2.0, 1.9), 7.0, -6, .2), (474, (MARKET + .15, -2.0, 1.9), 6.8, -4, .1)]),
    V(474, (MARKET + .70, -1.6, 1.90), 5.4, 14, .0, to=5.0, focus="jax", fs=10, who=("jax",)),
    V(494, (MARKET - .35, -2.5, 1.85), 5.0, -12, .2, to=5.8, who=("milo",)),
    # 8 good evening / on air / oh
    V(522, (STUDIO - .10, -2.6, 1.85), 4.7, 14, .2, to=4.3, who=("milo",)),
    V(546, (STUDIO - .55, -1.2, 2.60), 7.0, 0, .0, to=3.8, p1=(STUDIO - 1.62, .4, 3.75), up1=-.5, snap=(554, 560), focus=(STUDIO - 1.6, .9, 3.9), fs=16),
    V(569, (STUDIO - .30, -2.6, 1.80), 4.6, -8, .1, to=3.7, who=("milo",)),
    # 9 all of it / again / hi
    V(594, (STUDIO + .25, -2.3, 2.25), 6.0, 8, -.1, to=5.4, who=("milo",), fs=12),
    V(622, (STUDIO + .30, -1.8, 2.35), 7.6, -8, -.1, to=7.0, who=("milo@630-642",), fs=16, shake=((626, 644, .34),)),
    V(644, (STUDIO + .10, -2.3, 2.05), 5.8, 10, .1, to=5.1, who=("milo",), fs=14),
    # 10 no / up / run / here we go again
    V(666, (SQUARE - .40, -2.5, 1.75), 4.6, 10, .1, to=4.1, who=("milo@666-684",)),
    V(688, (SQUARE + .30, -1.8, 2.30), 8.0, -10, 2.4, to=7.2, yaw1=4, up1=.6, fs=16),
    V(716, (SQUARE + .20, -2.0, 2.90), 7.6, -4, -2.1, to=7.0, p1=(SQUARE + .20, -2.2, 2.25), up1=-1.3, fs=14, who=("milo@728-744",)),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(744, (LIVING + .30, -2.0, 1.95), 7.0, -8, .3, to=6.8, who=("milo@744-756", "milo@764-784"), fs=14, shake=((764, 774, .2),)),
    V(786, (LIVING + .0, -2.4, 1.85), 6.0, 2, .0, to=5.9, who=("milo",)),
    V(801, (LIVING - .65, -2.6, 1.80), 5.0, 8, -.2, to=4.2, snap=(802, 805), who=("milo",), shake=((803, 818, .16),)),
    V(822, (PLAY + .55, -2.2, 2.05), 5.8, -10, .0, to=5.4, focus="jax", who=("jax@822-846",)),
    V(850, (PLAY + .30, -1.2, 2.50), 8.6, 6, -1.3, to=8.0, fs=16, shake=((856, 890, .12),)),
    V(874, (PLAY - .65, -2.5, 1.85), 5.2, 6, -.3, to=4.4, snap=(875, 878), who=("milo",), fs=12, shake=((876, 888, .16),)),
    V(889, (0, 0, 0), 1, fs=16, fly=[(889, (PLAY + .2, -1.8, 2.0), 7.4, -10, .0), (902, (PLAY + .4, -.6, 2.0), 11.0, -20, 4.0)]),
    V(902, (PLAY - .25, -2.6, 1.70), 5.2, 8, .1, to=5.9, who=("milo",), fs=12),
    V(936, (MOONY + .35, 1.0, 4.60), 12.6, -2, -3.6, to=12.0, fs=16, focus=(MOONY - 1, -3, 1.5)),
    V(963, (MOONY + 1.5, 8.0, 11.7), 7.2, 10, -.3, to=6.2, focus="grandma", fs=12),
    V(988, (MOONY - .05, -2.5, 1.85), 5.4, -10, .1, to=4.8, who=("milo",), fs=12),
    V(1014, (PIER + .95, -2.3, 2.00), 5.4, 12, .0, to=5.0, focus="girl", who=("girl@1014-1042",)),
    V(1044, (PIER + .20, -1.4, 2.40), 7.8, -6, -.8, to=7.4, fs=16, who=("milo@1066-1076",), shake=((1056, 1076, .12),)),
    V(1078, (PIER + .05, -1.9, 1.90), 7.0, 4, .1, to=6.7, who=("milo", "girl"), fs=14),
    V(1104, (NEWSR + .55, -1.9, 2.05), 6.0, 6, .1, to=5.5, focus="anna", who=("anna@1104-1128",), fs=12),
    V(1130, (NEWSR + .10, -1.7, 2.05), 8.4, -4, .3, to=8.1, who=("milo", "anna@1130-1140"), fs=16, shake=((1136, 1160, .10),)),
    V(1158, (NEWSR + .95, -2.0, 1.90), 6.0, 8, .0, to=5.6, focus="anna", fs=14),
    V(1182, (LIVING + .10, -2.2, 2.05), 6.9, 4, .1, to=6.6, who=("milo",), fs=12),
    V(1206, (LIVING + .10, -1.5, 2.00), 7.4, -6, .2, to=7.0, who=("milo@1206-1216",), fs=16),
    V(1230, (LIVING + .35, -2.2, 1.95), 6.6, 4, .1, to=5.6, who=("milo",), fs=14),
    V(1272, (COFFEE + .30, -1.5, 2.00), 6.6, -10, .3, to=6.2, who=("milo",), fs=14),
    V(1290, (COFFEE + .90, -1.0, 2.05), 5.4, 12, .0, to=5.0, focus="baker", who=("baker",), fs=12),
    V(1312, (COFFEE + 1.2, -.8, 2.35), 7.6, -4, .0, to=7.0, fs=16),
    V(1332, (COFFEE - .05, -2.5, 1.85), 5.0, 8, .1, to=4.5, who=("milo",)),
    V(1356, (GARAGE + .28, -1.8, 2.10), 7.6, -8, .2, to=7.4, who=("milo",), fs=16),
    V(1381, (GARAGE + .90, -.9, 2.25), 6.6, 10, -.6, to=6.0, focus=(GARAGE + 1.2, -.4, 2.5), fs=14),
    V(1398, (GARAGE + .05, -1.8, 2.15), 7.7, 2, -.2, to=7.3, who=("milo",), fs=16),
    # both versions: the sign
    V(1440, (SQUARE - .15, -2.6, 2.10), 7.8, -8, .1, to=6.5, snap=(1443, 1450), who=("milo@1444-1470",), fs=14),
    V(1471, (SQUARE - .15, -2.6, 2.20), 6.9, 10, -.9, to=6.4, who=("milo",), fs=14),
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
    mp4_settings(sc, out / "in_this_town_what_you_say.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_what_you_say_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_what_you_say.blend"))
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
