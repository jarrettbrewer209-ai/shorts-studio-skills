"""In This Town: "Every mistake makes another you" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, 14 places in one city).

One script, two videos: 34 s for YouTube Shorts and 62 s for TikTok (the same story with more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_every_mistake.py -- --version tiktok --out renders
    blender -b -P in_this_town_every_mistake.py -- --version shorts --out renders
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
    00.00-02.55  In this town, every mistake makes another you.
    02.80-06.05  I spilled my coffee, and now there's two of me. Then he spilled his.
    06.30-09.30  I told them, don't touch anything. I SAID DON'T TOUCH IT!
    09.55-13.05  So I gave everybody a number, but nobody could find number nine.
    13.30-16.05  * Number five cut his own hair. WHAT DID YOU DO TO US?
    16.30-20.55  * Number three got stuck in a baby swing. Number four went to help, and now I have two.
    20.80-23.30  Number six texted my ex. GIVE ME THE PHONE!
    23.55-28.30  * Number seven went to work for me, and he got promoted. I'm so proud. I'M SO MAD!
    28.55-32.05  * Number eight just stands in the corner. We don't talk about number eight.
    32.30-36.05  * Grandma cried, because she only knitted one sweater. So now we share it.
    36.30-39.55  By lunch there were a hundred of me, and one bathroom. HURRY UP!
    39.80-44.80  * The police asked which one is the real me. HIM! IT'S HIM! We all pointed at each other.
    45.05-47.55  * So we had a vote, and the guy in the baby swing won.
    47.80-49.80  Then my phone rang, and it was the real me.
    50.05-53.30  He moved to Ohio last week. He said, good luck, number nine.
    53.55-55.80  So I looked at my back. I'M NUMBER NINE?
    56.05-58.55  Make sure to follow to stay up to date.
    58.80-62.30  It's fine. Nobody panic. And nobody spill anything.

VOICEOVER, SHORTS
    00.00-02.55  In this town, every mistake makes another you.
    02.80-06.05  I spilled my coffee, and now there's two of me. Then he spilled his.
    06.30-09.30  I told them, don't touch anything. I SAID DON'T TOUCH IT!
    09.55-13.05  So I gave everybody a number, but nobody could find number nine.
    13.30-15.80  Number six texted my ex. GIVE ME THE PHONE!
    16.05-19.30  By lunch there were a hundred of me, and one bathroom. HURRY UP!
    19.55-21.55  Then my phone rang, and it was the real me.
    21.80-25.05  He moved to Ohio last week. He said, good luck, number nine.
    25.30-27.55  So I looked at my back. I'M NUMBER NINE?
    27.80-30.30  Make sure to follow to stay up to date.
    30.55-34.05  It's fine. Nobody panic. And nobody spill anything.
  The last shot ends the way the first one starts: with a cup of coffee on its way down. Number nine's sticker is on his back from the first frame.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 756, 1500         # 0..755 and 1434..1499 (the follow sign) are the Shorts version, the rest are the extra TikTok scenes
TIKTOK = ((0, 318), (756, 936), (318, 384), (936, 1242), (384, 468), (1242, 1434), (468, 666), (1434, 1500), (666, 756))     # 62 s
SHORTS = ((0, 666), (1434, 1500), (666, 756))    # 34 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_every_mistake.py", description="Build and render the short.")
    p.add_argument("--out", default="renders", help="output folder (default: ./renders)")
    p.add_argument("--samples", type=int, default=96, help="Cycles samples per pixel (default 96)")
    p.add_argument("--scale", type=int, default=100, help="resolution in percent of 1080x1920 (default 100)")
    p.add_argument("--preview", type=int, nargs="+", metavar="FRAME", help="render only these stills")
    p.add_argument("--version", choices=("tiktok", "shorts"), default="tiktok", help="62 s for TikTok or 34 s for YouTube Shorts (default tiktok)")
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
CANAL, BLOCK, COURT, LAUNDRY, FIELD, ROOF, BARBER, SWINGS, OFFICE, HALL, PARLOR, LINEUP, STEPS, OHIO = -840, -720, -600, -480, -360, -240, -120, 0, 120, 240, 360, 480, 600, 720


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


def holed(X, y, wall, x0, x1, z0, z1, floor):
    """A room whose back wall has a real window in it: you can see what is outside."""
    b = [((X, -5, -.1), (14, 11 + 2 * y, .2), floor, .01, None), ((X - 7 + (x0 + 7) / 2, y, 6), (x0 + 7, .4, 12), wall, .01, None), ((X + 7 - (7 - x1) / 2, y, 6), (7 - x1, .4, 12), wall, .01, None)]
    c, w = X + (x0 + x1) / 2, x1 - x0
    b += [((c, y, z0 / 2), (w, .4, z0), wall, .01, None), ((c, y, (z1 + 12) / 2), (w, .4, 12 - z1), wall, .01, None), ((X, y - .24, .14), (14, .08, .28), "white", .02, None)]
    return b + [((X + q, y - .1, (z0 + z1) / 2), (.20, .5, z1 - z0 + .2), "white", .03, None) for q in (x0, x1)] + [((c, y - .1, z), (w + .3, .5, .20), "white", .03, None) for z in (z0, z1)]


def build_sets():
    r = random.Random(41)
    p = []
    # --- the coffee terrace at the canal
    X = CANAL
    p += [((X, -3, -.1), (80, 18, .2), "creamstone", .01, None), ((X, 10.5, -.9), (120, 9.5, .2), "water", .01, None), ((X, 5.9, -.35), (80, .5, .9), "stone", .03, None), ((X, 20, -.1), (120, 10, .2), "stone", .01, None)] + shops(X, 18, 4, 2)
    p += [((X - 14 + k * 1.1, 5.75, .55), (.12, .12, 1.1), "metalb", .02, None) for k in range(27)] + [((X, 5.75, 1.1), (30, .12, .1), "metalb", .02, None)]
    for q, y, a, b_ in ((-4.3, 2.4, "red", "white"), (4.3, 2.8, "roof_green", "white"), (.9, 4.3, "yellow", "white")):
        p += [((X + q, y, .92), (1.3, 1.3, .10), "white", .04, None), ((X + q, y, 1.6), (.10, .10, 3.2), "metalb", .02, None)] + [((X + q, y, 3.0 + k * .16), (3.0 - k * .9, 3.0 - k * .9, .17), a if k % 2 == 0 else b_, .04, None) for k in range(4)]
        p += [((X + q + s * 1.15, y - .1, .48), (.55, .55, .10), a, .04, None) for s in (-1, 1)] + [((X + q + s * 1.38, y - .1, .85), (.10, .55, .7), a, .04, None) for s in (-1, 1)] + [((X + q + s * 1.15, y - .1, .22), (.1, .1, .44), "metalb", .01, None) for s in (-1, 1)]
    p += [((X - 5.5, 9.4, -.45), (5.2, 2.0, .8), "red", .12, None), ((X - 5.5, 9.4, .1), (5.4, 2.2, .14), "white", .04, None), ((X - 6.2, 9.4, .7), (2.2, 1.5, 1.1), "white", .08, None), ((X - 6.2, 8.62, .75), (1.6, .06, .5), "glass", .02, "fit")]
    p += lamp(X - 2.5, 5.0) + lamp(X + 6.6, 5.0)
    tree(p, X - 8.6, 3.6, r, "leaves_pink", 1.3)
    tree(p, X + 9.2, 3.8, r, "leaves", 1.3)
    # --- a street with a hydrant
    X = BLOCK
    p += [((X, 1.5, .06), (80, 7.4, .2), "concrete", .02, None), ((X, -6.5, -.1), (80, 8.8, .2), "asphalt", .01, None), ((X, -2.25, .02), (80, .3, .28), "stone", .03, None)]
    for k in range(-3, 4):
        x, m = X + k * 5.4, ("brickred", "creamstone", "rose", "bluestone")[k % 4]
        p += [((x, 7.2, 5.2), (5.3, 4, 10.4), m, .03, None), ((x, 5.0, 10.5), (5.5, .6, .5), "white", .05, None), ((x + 1.3, 5.15, 2.2), (1.3, .12, 2.5), ("roof_green", "roof_blue", "red")[k % 3], .03, None)]
        p += [((x + 1.3, 4.9 - j * .42, .85 - j * .26), (1.8, .44, .26 + .02 * j), "stone", .03, None) for j in range(3)] + [q for z in (2.6, 5.6, 8.4) for q in window(x - 1.1, 5.16, z, 1.5, 1.8)] + window(x + 1.3, 5.16, 5.6, 1.2, 1.8) + window(x + 1.3, 5.16, 8.4, 1.2, 1.8)
    tree(p, X - 5.0, 3.2, r, "leaves", 1.25)
    tree(p, X + 7.2, 3.2, r, "leaves_pink", 1.25)
    # --- the basketball court: everybody in a line
    X = COURT
    p += [((X, 2, -.1), (60, 40, .2), "roof_green", .01, None), ((X, -1.2, -.02), (13, 9, .08), "roof_blue", .01, None), ((X, 4.0, 2.0), (26, .25, 4.0), "brickred", .03, None), ((X, 3.9, 4.1), (26, .5, .25), "white", .04, None)]
    p += [((X + q, -1.2, .03), (.12, 9, .02), "white", .003, None) for q in (-6.3, 6.3)] + [((X, y, .03), (12.7, .12, .02), "white", .003, None) for y in (-5.5, 1.2)]
    for k in range(8):
        x = X - 3.85 + k * 1.1
        p += disc(x, 3.80, 3.0, .86, .06, "white" if k < 7 else "spark", .01) + sign(str(k + 2), x, 3.74, 3.0, .095, "navy" if k < 7 else "red")
    p += [((X + 8.4, 2.6, 2.6), (.24, .24, 5.2), "metalb", .03, None), ((X + 8.4, 2.0, 4.6), (2.4, .12, 1.6), "white", .03, None), ((X + 8.4, 1.5, 4.1), (.9, .9, .08), "litred", .02, None)]
    # --- the laundromat
    X = LAUNDRY
    p += room(X, "mint", "checkb", 1.7)
    for k in range(7):
        x = X - 4.2 + k * 1.4
        p += [((x, .95, .8), (1.30, 1.2, 1.6), "white", .06, None), ((x, .33, 1.42), (1.1, .05, .2), "metal", .02, None), ((x + .35, .30, 1.42), (.14, .05, .14), "red", .02, None)] + disc(x, .33, .72, .86, .06, "metalb", .02) + disc(x, .29, .72, .64, .06, "glass2", .02)
        p += [((x, 1.0, 3.2), (1.30, 1.1, 1.5), "petal", .06, None)] + disc(x, .44, 3.2, .92, .06, "white", .02) + disc(x, .40, 3.2, .68, .06, "glassd", .02)
    p += sign("WASH", X + .3, 1.42, 6.4, .17, "litred") + [((X + 3.3, -.9, .45), (1.1, .9, .8), "kidtop", .05, None)] + [((X + 3.3 + (k % 3 - 1) * .3, -.9 + (k % 2) * .25, .95 + (k % 2) * .12), (.42, .4, .26), ("red", "white", "carrot", "lilac")[k % 4], .08, None) for k in range(6)]
    # --- a field with one bathroom
    X = FIELD
    p += [((X, 25, -.1), (160, 120, .2), "meadow", .01, None), ((X - .2, -2.2, -.03), (7.0, 5.0, .08), "sand", .02, None)] + flowers(X, r, 40, -9, 9, 3.0, 9)
    for q, y, s_ in ((-11, 14, 1.7), (12, 13, 1.6), (-16, 26, 2), (17, 27, 2), (-12, 40, 2.2), (13, 42, 2.2)):
        tree(p, X + q, y, r, "leaves_pink" if q == 12 or q == -16 else "leaves", s_)
    # --- the roof
    X = ROOF
    p += [((X, -1, -.1), (16, 13, .2), "concrete", .01, None), ((X, 5.3, .45), (16, .5, .9), "brickred", .03, None), ((X, 5.3, .95), (16.2, .7, .14), "white", .03, None), ((X + 4.2, 2.6, 1.0), (2.4, 1.8, 2.0), "metal", .05, None), ((X + 4.2, 1.66, 1.1), (1.7, .06, 1.3), "metalb", .02, None)] + disc(X + 4.2, 1.62, 1.1, 1.15, .06, "black", .02)
    p += [((X - 4.6, 3.0, .9 + 0), (.16, .16, 1.8), "oak", .02, None), ((X - 3.0, 3.0, .9), (.16, .16, 1.8), "oak", .02, None), ((X - 3.8, 3.0, 3.0), (2.3, 2.3, 2.5), "oak", .06, None), ((X - 3.8, 3.0, 4.5), (2.0, 2.0, .5), "roof_red", .06, None), ((X - 3.8, 3.0, 4.9), (1.1, 1.1, .5), "roof_red", .06, None)]
    # --- the barber
    X = BARBER
    p += room(X, "teal", "checker", 1.6) + [((X + .9, 1.34, 2.95), (2.9, .10, 2.5), "gold", .05, None), ((X + .9, 1.28, 2.95), (2.6, .06, 2.2), "tear", .02, None), ((X + .9, 1.0, 1.3), (3.4, .7, .14), "white", .04, None)]
    p += [((X - .2 + k * .36, .95, 1.52), (.16, .16, .34), ("red", "kidtop", "lime", "lilac", "yellow")[k % 5], .03, None) for k in range(7)] + [((X - 2.6, 1.2, 2.5), (.5, .5, 2.6), "white", .05, None)] + [((X - 2.6, .94, 1.5 + k * .4), (.52, .03, .18), ("red", "roof_blue")[k % 2], .01, None) for k in range(6)] + [((X - 2.6, 1.2, 3.95), (.7, .7, .3), "metal", .05, None), ((X - 2.6, 1.2, 1.1), (.7, .7, .3), "metal", .05, None)]
    # --- the swings by the river
    X = SWINGS
    p += [((X, -3, -.1), (80, 18, .2), "meadow", .01, None), ((X + .6, -1.4, -.02), (8.4, 5.2, .08), "sand", .02, None), ((X, 15, -.5), (160, 18, .2), "water", .01, None), ((X, 29, -.1), (160, 10, .2), "meadow", .01, None)] + flowers(X, r, 40, -8, 8, 3.2, 5.8)
    p += [((X + 1.0 + s * 2.5, -.6 + t * .8, 2.0), (.18, .18, 4.1), "red", .03, None) for s in (-1, 1) for t in (-1, 1)] + [((X + 1.0, -.6, 4.1), (5.5, .22, .22), "red", .04, None)] + [((X + 1.0 + s * 2.5, -.6, 4.1), (.3, 1.9, .24), "yellow", .04, None) for s in (-1, 1)]
    tree(p, X - 7.0, 4.4, r, "leaves", 1.4)
    tree(p, X + 9.0, 4.6, r, "leaves_pink", 1.4)
    # --- the office, high up
    X = OFFICE
    p += holed(X, 2.0, "cream", -1.9, 4.6, 1.3, 5.4, "navy") + [((X + 1.35, 1.9, 3.3), (.16, .4, 4.1), "white", .03, None)] + [((X - 3.1, 1.3, 1.1), (1.1, .9, 2.2), "metal", .04, None)] + [((X - 3.1, .82, .5 + k * .7), (.9, .05, .56), "metalb", .02, None) for k in range(3)] + [((X + 4.3, .9, .5), (.9, .9, 1.0), "white", .06, None)]
    tree(p, X + 4.3, .9, r, "leaves", .75)
    # --- the hallway with the corner
    X = HALL
    p += [((X, -4, -.1), (9, 14, .2), "oak", .01, None), ((X, 2.2, 4), (9, .4, 8), "lilac", .01, None), ((X + 2.6, -2.0, 4), (.4, 8.4, 8), "lilac", .01, None), ((X, 1.96, .18), (9, .1, .36), "white", .02, None), ((X + 2.36, -2.0, .18), (.1, 8.4, .36), "white", .02, None)]
    p += [((X - 1.9, 1.94, 1.7), (1.9, .14, 3.4), "metal", .03, None), ((X - 1.9, 1.86, 1.65), (.05, .06, 3.1), "metalb", .005, None), ((X - .6, 1.94, 1.7), (.26, .08, .5), "white", .02, None), ((X - .6, 1.88, 1.8), (.1, .04, .1), "litred", .01, None), ((X - 1.9, 1.90, 3.75), (.9, .08, .36), "black", .02, None)] + sign("8", X - 1.9, 1.84, 3.75, .055, "litred") + [((X + .6, 1.94, 3.4), (1.1, .08, .9), "gold", .04, None), ((X + .6, 1.89, 3.4), (.9, .04, .7), "bluestone", .01, None)]
    # --- grandma's parlour
    X = PARLOR
    p += room(X, "wallp", "spruce", 1.8) + [((X + .3, -1.8, .02), (5.6, 3.4, .05), "lilac", .01, None), ((X + .3, -1.8, .03), (5.0, 2.8, .05), "cream", .01, None)] + window(X - 2.3, 1.56, 3.7, 1.8, 2.1)
    p += [((X + 2.7, 1.2, 1.5), (2.6, .9, 3.0), "brickred", .03, None), ((X + 2.7, .74, .9), (1.5, .06, 1.5), "black", .02, None), ((X + 2.7, 1.1, 3.1), (3.0, 1.2, .2), "white", .04, None)] + [((X + 2.3 + k * .28, .66, .38 + (k % 2) * .14), (.24, .1, .36 + (k % 2) * .3), ("carrot", "yellow")[k % 2], .03, None) for k in range(4)] + [((X + 1.9 + k * .55, 1.0, 3.42), (.34, .1, .46), ("gold", "white", "gold", "red")[k], .03, None) for k in range(4)]
    # --- the police wants to know
    X = LINEUP
    p += room(X, "tile", "metalb", 1.2) + [((X, .97, .8 + k * .5), (11, .03, .05), "shadow", .003, None) for k in range(8)] + [q for k in range(4) for q in sign(str(4 + k), X - 3.0, .95, 1.3 + k * 1.0, .07, "red")] + [((X + 2.9, .8, 5.0), (1.4, .3, .5), "metalb", .05, None), ((X + 2.9, .62, 5.0), (1.2, .1, .34), "lantern", .03, None)]
    # --- the steps of the town hall
    X = STEPS
    p += [((X, -3, -.1), (80, 22, .2), "stone", .01, None)] + [((X + .4, 2.0 + k * .7, .14 + k * .28), (11, 1.4, .30), "white", .02, None) for k in range(5)] + [((X + .4, 8.6, 1.3), (14, 6.5, .5), "white", .03, None), ((X + .4, 10, 5), (13, 4, 7.4), "creamstone", .03, None), ((X + .4, 7.6, 9.0), (14, 5, .7), "white", .05, None)]
    p += [((X + .4 + k * 2.3, 6.3, 5.0), (.8, .8, 7.0), "white", .08, None) for k in (-2.5, -1.5, -.5, .5, 1.5, 2.5)] + [((X + .4, 7.0, 9.7 + k * .55), (11 - k * 3.2, 3.4, .6), "creamstone", .04, None) for k in range(4)]
    # --- Ohio
    X = OHIO
    p += [((X, 25, -.1), (160, 120, .2), "sand", .01, None), ((X, -2.5, -.02), (6.5, 6.0, .08), "meadow", .02, None)]
    for j in range(7):
        for k in range(26):
            x, y = X - 12.5 + k * 1.0 + r.uniform(-.15, .15), 2.4 + j * 1.3
            h = r.uniform(2.3, 3.0)
            p += [((x, y, h / 2), (.14, .14, h), "green", .01, None), ((x + .1, y - .1, h * .62), (.24, .24, .55), "petal", .05, None)] + [((x + s * .28, y, h * (.45 + .2 * (s > 0))), (.5, .12, .10), "green", .02, None) for s in (-1, 1)]
    p += [((X + 7, 22, 4), (9, 7, 8), "red", .04, None), ((X + 7, 18.4, 2.2), (3, .2, 4.4), "white", .03, None)] + [((X + 7, 22, 8.2 + k * .8), (9.6 - k * 2.2, 7.6, .84), "roof_red", .05, None) for k in range(4)] + [((X - 8, 24, 5), (4, 4, 10), "metal", .2, None), ((X - 8, 24, 10.4), (3.2, 3.2, 1.2), "white", .2, None)]
    build_boxes("Sets", p, jitter=.04)
    build_skyline([(CANAL - 2, 44, 0), (COURT + 3, 40, 0), (ROOF + 1, 40, -12), (SWINGS - 4, 58, 0), (OFFICE + 2, 44, -14), (STEPS + 6, 44, 0)])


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
    SUIT = dict(MILO, top="3a4668", trim="eef1f4", tie="d8433b", hood=0, pocket=0, legs="2c3346", shoe="1a1a20")
    COP = dict(JAX, hair="33241c", brow="2a1c15", top="2b4a7a", trim="16294a", legs="1c2f52", shoe="15161c", tache=1)
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("n2", MILO, 1), ("n3", MILO, 1), ("n4", MILO, 1), ("n5", dict(MILO, quiff=0), 1), ("n6", MILO, 1), ("n7", SUIT, 1), ("n8", MILO, 1), ("real", MILO, 1),
          ("jax", JAX, 1), ("grandma", GRANDMA, .88), ("girl", GIRL, .95), ("boss", BOSS, 1.04), ("cop", COP, 1.02))}
    milo, n2, n3, n4, n5, n6, n7, n8, real, jax, grandma, girl, boss, cop = c.values()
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
    sip = dict(armR=88, outR=-14)

    # 1 | 0-66 | "In this town, every mistake makes another you."
    X = CANAL
    cut(0, milo, n2)
    place(milo, 0, X - .95, -3.0, 0, 8, turn=10, lean=-10, armR=104, outR=40, armL=80, outL=55, **scared)
    hop(milo, 1, .30, lean=-14)
    milo.to(12, 16, "QUART", lean=0, turn=40, armR=86, outR=8, armL=40, outL=30, **{**scared, "mouth": .8})
    place(n2, 0, **AWAY)
    place(n2, 7, X + 1.05, -2.6, .1, -8, sq=.3, **happy)
    n2.to(7, 11, "QUART", sq=1.14, z=1.0, armL=150, armR=150, outL=-10, outR=-10)
    n2.to(11, 16, "QUAD", z=0, sq=1)
    n2.to(18, 22, armR=10, armL=130, outL=10, turn=-10)
    wave(n2, 22, 46, "outL", -14, 34, 4)
    milo.to(36, 40, turn=0, **flat)
    milo.to(52, 56, turn=40, **{**scared, "mouth": .3})
    n2.to(48, 52, turn=-36, armL=10, outL=5)
    # 2 | 66-150 | "I spilled my coffee, and now there's two of me. Then he spilled his."
    cut(66, milo, n2, n3, n4)
    place(milo, 66, X - .85, -3.0, 0, 8, turn=36, **sip, eyes=1.1, brow=.8, mouth=.3)
    place(n2, 66, X + .95, -2.9, 0, -8, turn=-36, armL=88, outL=-14, eyes=1.1, brow=.8, mouth=.3)
    for f, t in ((72, 18), (80, -18), (88, 0)):                                             # a mirror with an opinion
        milo.to(f, f + 4, tilt=t, brow=1.4)
        n2.to(f + 1, f + 5, tilt=-t, brow=1.4)
    milo.to(100, 104, turn=0, tilt=0, **flat)
    n2.to(104, 110, "SINE", turn=0, tilt=-10, armL=116, outL=-26, eyes=.2, mouth=.5)          # he drinks. he misses
    n2.to(113, 116, "QUART", tilt=0, lean=-10, armL=90, outL=50, **scared)
    milo.to(114, 117, turn=36, **scared)
    for a, f, x, y, yw in ((n3, 118, .15, -1.5, 0), (n4, 128, 2.05, -1.7, -12)):
        place(a, f, X + x, y, .1, yw, sq=.3, **happy, armL=88, outL=-10)
        a.to(f, f + 4, "QUART", sq=1.14, z=.9)
        a.to(f + 4, f + 9, "QUAD", z=0, sq=1)
    n3.to(128, 131, "QUART", lean=-8, outL=50, **scared)
    milo.to(138, 142, turn=0, armR=60, **flat)
    # 3 | 150-228 | "I told them, don't touch anything. I SAID DON'T TOUCH IT!"
    X = BLOCK
    cut(150, milo, n2, n3, n4)
    place(milo, 150, X - 1.15, -3.0, .16, 14, turn=20, armL=118, outL=-8, eyes=.7, brow=.2, angry=12, mouth=.8, mouthw=1.6)
    talk(milo, 151, 180)
    wave(milo, 152, 180, "armL", 100, 128, 5)
    for k, (a, x, y) in enumerate(((n2, .35, -1.3), (n4, 1.35, .1), (n3, 1.75, -1.9))):
        place(a, 150, X + x, y, .16, -14, turn=-16, **happy)
        a.to(156 + k * 4, 160 + k * 4, nod=12)
        a.to(162 + k * 4, 166 + k * 4, nod=0)
    n3.to(170, 174, turn=44, nod=14, armL=70, outL=20, eyes=.8)                             # ooh
    n3.to(180, 184, "QUART", armL=100, outL=40)
    n3.to(187, 190, "QUART", turn=0, armL=150, armR=150, outL=30, outR=30, **scared)
    n3.to(188, 200, "QUART", z=3.0)
    for f in range(200, 224, 6):
        n3.to(f, f + 6, "SINE", z=3.25 if (f // 6) % 2 else 2.9, yaw=-14 + (f - 194) * 9)
        n3.to(f, f + 6, "SINE", roll=12 if (f // 6) % 2 else -12)
    scream(milo, 188, 220, turn=24, nod=-12)
    for a in (n2, n4):
        hop(a, 190, .3, armL=140, armR=140, turn=20, nod=-16, mouth=.9, mouthw=2.1)
    # 4 | 228-318 | "So I gave everybody a number, but nobody could find number nine."
    X = COURT
    line = (n2, n3, n4, n5, n6, n7, n8)
    cut(228, milo, *line, jax, girl)
    for k, a in enumerate(line):
        place(a, 228, X - 3.85 + k * 1.1, 1.6, 0, 0, turn=(0, 20, -14, 8, -20, 0, 0)[k], eyes=(1, .8, 1.2, .9, 1.1, .7, .55)[k], brow=(.8, .3, 1.2, 1.4, .5, .9, -.6)[k], mouth=(.3, .6, .3, .9, .2, .4, .08)[k], mouthw=(1, 2, 1, 2.2, 1.4, 1.8, 1.5)[k])
        if k < 6:
            a.to(231 + k * 4, 234 + k * 4, "QUART", lean=-10, nod=8, sq=.92)
            a.to(236 + k * 4, 241 + k * 4, lean=0, sq=1, nod=0)
    place(milo, 228, X - 4.2, .35, 0, 82, turn=24, armL=96, outL=50, **happy)
    for k in range(6):
        milo.to(229 + k * 4, 232 + k * 4, "SINE", x=X - 3.85 + k * 1.1 - .2, armL=100 if k % 2 else 60)
    place(milo, 260, X + 2.4, -.9, 0, 30, turn=34, armR=10, armL=128, outL=-10, eyes=1.1, brow=1.3, mouth=.3)          # one is missing
    milo.to(274, 278, turn=54)
    milo.to(280, 284, turn=-40)
    place(milo, 292, X - .55, -3.2, 0, 6, turn=0, armL=62, armR=62, outL=54, outR=54, tilt=8, **{**flat, "brow": 1.2})
    milo.to(304, 308, tilt=-8)
    for k, (a, x) in enumerate(((jax, 1.1), (girl, 2.0))):                                     # they can see it
        place(a, 292, X + x, -1.6, 0, -34, turn=-20, armR=96, outR=-30, **{**scared, "mouth": .7})
        wave(a, 294, 316, "armR", 86, 104, 4)
    # 5 | 318-384 | "Number six texted my ex. GIVE ME THE PHONE!"
    X = LAUNDRY
    cut(318, milo, n6)
    place(n6, 318, X + 1.15, -.9, .0, -8, armL=92, outL=-16, armR=76, outR=-18, nod=14, eyes=.6, brow=1.0, mouth=.4, mouthw=2.3)
    for f in range(320, 342, 4):
        n6.to(f, f + 2, "SINE", armR=84)
        n6.to(f + 2, f + 4, "SINE", armR=72)
    place(milo, 318, X - 1.15, -2.9, 0, 14, turn=20, armL=92, armR=92, outL=8, outR=8, eyes=.7, brow=.4)
    milo.to(334, 337, turn=40, **scared)
    scream(milo, 346, 378, turn=34)
    milo.to(346, 352, "QUART", x=X - .62, yaw=26)
    n6.to(348, 351, "QUART", armL=168, outL=14, turn=-20, nod=0, lean=-6, eyes=.8, mouth=.9)
    n6.to(352, 382, "LINEAR", x=X + 1.55)
    # 6 | 384-468 | "By lunch there were a hundred of me, and one bathroom. HURRY UP!"
    X = FIELD
    cut(384, milo, n2, n8)
    place(milo, 384, X - .9, -2.9, 0, 10, turn=22, legL=10, legR=-10, **{**scared, "mouth": .3, "mouthw": 1.8})
    place(n2, 384, X - 1.85, -1.6, 0, 14, turn=10, **{**scared, "mouth": .2})
    for a, o in ((milo, 0), (n2, 3)):
        for f in range(386 + o, 430, 6):                                                     # everybody knows this dance
            a.to(f, f + 3, "SINE", side=7, legL=16, legR=-16, sq=.96)
            a.to(f + 3, f + 6, "SINE", side=-7, legL=-16, legR=16, sq=1)
    scream(milo, 432, 456, turn=26, yaw=22, armL=120, outL=-6)
    wave(milo, 434, 456, "armL", 96, 128, 3)
    place(n8, 384, X + 1.35, -.95, .1, -10, turn=0, eyes=.55, brow=-.6, mouth=.08, mouthw=1.5)            # occupied
    milo.to(459, 462, turn=30, armL=20, **{**scared, "mouth": .12})
    # 7 | 468-522 | "Then my phone rang, and it was the real me."
    X = ROOF
    cut(468, milo, n2, n4, n6)
    place(milo, 468, X - .75, -3.0, 0, 8, armR=96, outR=-20, turn=-8, nod=10, eyes=1.0, brow=.9, mouth=.3)
    milo.shake(469, 484, "armR", 5)
    for k, (a, x, y) in enumerate(((n2, .75, -.9), (n4, 1.75, -1.5), (n6, -2.3, -.6))):
        place(a, 468, X + x, y, 0, (-16, -22, 18)[k], turn=(30, 20, -30)[k], eyes=.9, brow=.5)
        a.to(478 + k * 3, 481 + k * 3, "QUART", turn=(-20, -16, 20)[k], **{**scared, "mouth": .3})
    milo.to(492, 495, "QUART", turn=0, nod=0, armR=100, **{**scared, "mouth": .4})
    # 8 | 522-606 | "He moved to Ohio last week. He said, good luck, number nine."
    cut(522, real)
    X = OHIO
    place(real, 522, X + .1, -2.4, .34, 4, lean=-16, legL=82, legR=82, armR=88, outR=-10, armL=20, outL=20, nod=6, eyes=.6, brow=1.1, mouth=.4, mouthw=2.0)
    real.to(534, 540, "SINE", armR=118, outR=-30, nod=-6, mouth=.5, eyes=.15)                    # he does not spill
    real.to(548, 553, "SINE", armR=88, outR=-10, nod=4, eyes=.6, mouth=.8)
    real.to(560, 564, armL=142, outL=-6, **happy)
    talk(real, 562, 584)
    wave(real, 566, 584, "outL", -16, 22, 4)
    X = ROOF
    cut(586, milo, n2, n4, n6)
    place(milo, 586, X - .6, -3.0, 0, 4, armR=128, outR=-30, **{**scared, "mouth": .15, "eyes": 1.3})
    milo.to(594, 604, "LINEAR", eyes=1.95, brow=2.0)
    for k, (a, x, y) in enumerate(((n2, .75, -1.1), (n4, 1.65, -1.6), (n6, -2.2, -.9))):
        place(a, 586, X + x, y, 0, (-16, -22, 18)[k], turn=(-20, -16, 20)[k], eyes=1.5, brow=1.5, mouth=.2)
    # 9 | 606-666 | "So I looked at my back. I'M NUMBER NINE?"
    place(milo, 606, X - .6, -3.0, 0, 20, turn=40, armR=10, **{**scared, "mouth": .3})
    milo.to(607, 613, "QUART", yaw=168, turn=-52)
    milo.to(614, 618, armL=-30, outL=20)
    for a in (n2, n4, n6):
        a.to(614, 617, "QUART", armR=96, outR=-24, **{**scared, "mouth": .9})
    place(milo, 634, X - .6, -3.0, 0, 6)
    scream(milo, 634, 660)
    for a in (n2, n4, n6):
        a.to(638, 641, armR=10, eyes=.5, brow=-.2, mouth=.2)
    # 10 | 666-756 | "It's fine. Nobody panic. And nobody spill anything."
    X = CANAL
    gang = ((n2, 1.05, -2.3, -12), (n3, .15, -.9, 0), (n4, 2.05, -1.2, -16), (n6, -2.0, -1.3, 16), (n5, 1.1, .5, 0), (n7, -.9, .6, 6))
    cut(666, milo, *(g[0] for g in gang))
    place(milo, 666, X - .95, -3.0, 0, 8, turn=0, armR=88, outR=-14, armL=70, outL=40, eyes=1.2, brow=1.0, mouth=.5, mouthw=2.0)
    talk(milo, 667, 706)
    wave(milo, 668, 706, "armL", 60, 84, 5)
    for k, (a, x, y, yw) in enumerate(gang):
        place(a, 666, X + x, y, 0, yw, turn=(-14, -10, -20, 20, 0, 0)[k], armL=88, outL=-12, eyes=1.4, brow=1.5, mouth=.2, mouthw=1.0)
        a.shake(668, 752, "outL", 3)
        a.shake(668, 752, "side", 2)
    milo.to(712, 716, turn=20, armL=118, outL=0, eyes=.7, brow=.1, angry=10)
    talk(milo, 714, 738)
    milo.to(739, 743, "SINE", turn=6, angry=0, armL=14, armR=104, outR=-10, eyes=.7, brow=.9, mouth=.5)
    milo.to(746, 755, "SINE", armR=108, outR=34, lean=-6)                                     # no
    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 756-828 | "Number five cut his own hair. WHAT DID YOU DO TO US?"
    X = BARBER
    cut(756, milo, n5)
    place(n5, 756, X + .95, -2.0, 0, -6, armR=128, outR=14, armL=10, **happy)
    wave(n5, 757, 776, "armR", 118, 138, 3)
    n5.to(778, 782, turn=-24, tilt=10, armR=30, armL=104, outL=-30)
    place(milo, 756, X - 1.15, -2.9, 0, 14, turn=30, eyes=.8, brow=.4)
    milo.to(776, 779, turn=34, **{**scared, "mouth": .2})
    scream(milo, 787, 820, turn=30, yaw=18)
    n5.to(800, 804, tilt=-10, eyes=.6)
    # 828-936 | "Number three got stuck in a baby swing. Number four went to help, and now I have two."
    X = SWINGS
    cut(828, milo, n3, n4)

    def swing(a, x, f0, f1, amp, per, ph, **k):
        place(a, f0, X + x, -.6, 1.0, 0, legL=70, legR=70, **k)
        for f in range(f0, f1 + 1, 3):
            t = math.radians(amp) * math.sin((f - f0) * 2 * math.pi / per + ph)
            a.to(f, min(f + 3, f1), "LINEAR", y=-.6 - 2.9 * math.sin(t), z=4.1 - 2.9 * math.cos(t) - .72, pitch=-math.degrees(t) * .8)
    swing(n3, 1.0, 828, 880, 24, 36, 0, armL=120, armR=120, outL=30, outR=30, **{**scared, "mouth": .6})
    place(milo, 828, X - 1.25, -3.0, 0, 14, turn=26, armL=10, eyes=.8, brow=.2, mouth=.2)
    place(n4, 862, X + 3.0, -2.2, 0, -50, **happy)
    n4.walk(862, 878, X + 1.9, -1.4, step=4)
    n4.to(874, 879, armL=90, armR=90)
    swing(n3, .15, 882, 936, 22, 36, 0, armL=110, armR=110, outL=30, outR=30, **{**scared, "mouth": .6})
    swing(n4, 1.9, 882, 936, 22, 36, 3.14, armL=110, armR=110, outL=30, outR=30, **{**scared, "mouth": .6})
    place(milo, 882, X - 1.25, -3.0, 0, 14, turn=26, eyes=1.0, brow=.8, mouth=.3)
    milo.to(912, 916, turn=0, **flat)
    # 936-1056 | "Number seven went to work for me, and he got promoted. I'm so proud. I'M SO MAD!"
    X = OFFICE
    cut(936, milo, n7, boss)
    place(n7, 936, X + .9, -1.4, .0, -6, armL=72, armR=72, outL=-14, outR=-14, nod=10, eyes=.7, brow=.4, mouth=.2)
    for f in range(938, 962, 4):
        n7.to(f, f + 2, "SINE", armR=82)
        n7.to(f + 2, f + 4, "SINE", armR=70)
    place(milo, 936, X - 1.3, -2.9, 0, 14, turn=26, eyes=.9, brow=.8, mouth=.3)
    place(boss, 936, X + 2.5, -.9, 0, -24, armR=10, **happy)
    boss.to(966, 970, armL=150, armR=150)
    n7.to(970, 974, "QUART", nod=0, armR=150, armL=10, outR=10, **happy)
    n7.to(970, 984, "SINE", z=1.3)                                                             # the chair goes up
    wave(boss, 974, 1010, "armR", 120, 155, 4)
    milo.to(992, 996, turn=10, armL=100, outL=-40, tilt=8, eyes=.5, brow=1.5, mouth=.4, mouthw=2.0)            # so proud
    scream(milo, 1018, 1048, turn=14, tilt=0)
    n7.to(1024, 1028, turn=-24, nod=18, eyes=.6)
    # 1056-1146 | "Number eight just stands in the corner. We don't talk about number eight."
    X = HALL
    cut(1056, milo, n8)
    place(n8, 1056, X + 1.75, 1.2, 0, 150, turn=0, eyes=.55, brow=-.6, mouth=.08, mouthw=1.5)
    place(milo, 1056, X - .75, -3.0, 0, 12, turn=36, eyes=1.1, brow=1.2, mouth=.3)
    milo.to(1080, 1084, turn=0, lean=8, armL=118, outL=-40, eyes=1.0, brow=1.0, mouth=.4)
    talk(milo, 1098, 1124)
    n8.to(1106, 1126, "SINE", turn=-132)                                                          # he heard that
    milo.to(1126, 1130, turn=30, **{**scared, "mouth": .12})
    milo.to(1134, 1145, "SINE", x=X - 2.9)
    # 1146-1242 | "Grandma cried, because she only knitted one sweater. So now we share it."
    X = PARLOR
    cut(1146, milo, grandma, n2)
    place(grandma, 1146, X + 1.0, -2.1, 0, -6, armL=96, armR=96, outL=-20, outR=-20, nod=10, eyes=.3, brow=1.8, angry=-22, mouth=.9, mouthw=1.5)
    wave(grandma, 1148, 1190, "nod", 2, 18, 5)
    place(milo, 1146, X - 1.0, -2.9, 0, 12, turn=30, **{**scared, "mouth": .2, "eyes": 1.2})
    place(n2, 1146, X - 2.1, -1.6, 0, 20, turn=24, eyes=1.1, brow=1.4, mouth=.3)
    cut(1194, milo, n2, n3, n4, grandma)
    for k, a in enumerate((n2, milo, n3, n4)):
        place(a, 1194, X - 1.35 + k * .66, -2.7, 0, 0, turn=(10, 0, -14, 10)[k], armL=4, armR=4, outL=0, outR=0, **(flat if k == 1 else dict(eyes=(1.1, 1, .8, .9)[k], brow=1.0, mouth=.4, mouthw=1.9)))
        for f in range(1198 + k * 2, 1236, 8):
            a.to(f, f + 4, "SINE", side=3, sq=.97)
            a.to(f + 4, f + 8, "SINE", side=-3, sq=1)
    place(grandma, 1194, X + 2.15, -1.6, 0, -20, turn=-10, **happy)
    for f in (1198, 1210, 1222):
        hop(grandma, f, .3, armL=120, armR=120, outL=-20, outR=-20, eyes=.5, mouth=.9, mouthw=2.2)
    # 1242-1368 | "The police asked which one is the real me. HIM! IT'S HIM! We all pointed at each other."
    X = LINEUP
    row = (n2, n3, milo, n4, n6)
    cut(1242, *row, cop)
    place(cop, 1242, X + 1.75, -2.5, 0, 200, turn=0, armL=80, armR=70, outL=-20)
    for k, a in enumerate(row):
        place(a, 1242, X - 1.95 + k * .92, -.2, .2, 0, turn=(10, -10, 0, 12, -12)[k], eyes=1.2, brow=1.2, mouth=.2, mouthw=1.4)
    cop.to(1262, 1266, armR=104)
    wave(cop, 1268, 1284, "outR", -20, 30, 5)
    for k, a in enumerate(row):
        d = (1, 1, -1, -1, -1)[k]
        f = 1292 + k * 2
        a.to(f, f + 3, "QUART", turn=d * 44, **{"armL" if d > 0 else "armR": 90, "outL" if d > 0 else "outR": 74}, head=1.12, **{**scared, "mouth": 1.8, "mouthw": 1.7})
        wave(a, f + 4, 1318, "mouth", 1.0, 1.9, 3)
        a.to(1320 + k, 1323 + k, "QUART", turn=-d * 44, armL=90, armR=90, outL=74, outR=74)
        wave(a, 1326 + k, 1362, "turn", -46, 46, 6)
    cop.put(1318, **AWAY)
    place(cop, 1344, X + .35, -3.0, 0, 6, **flat, armL=20, armR=20)
    cop.to(1354, 1358, nod=10, eyes=.12)
    # 1368-1434 | "So we had a vote, and the guy in the baby swing won."
    X = STEPS
    cut(1368, milo, n3, n8)
    place(n3, 1368, X + 1.0, -.6, .55, -6, legL=70, legR=70, armL=150, armR=150, outL=10, outR=10, **happy)
    for f in range(1370, 1430, 8):
        n3.to(f, f + 4, "SINE", side=6, armR=130)
        n3.to(f + 4, f + 8, "SINE", side=-6, armR=156)
    place(milo, 1368, X - 1.1, -3.0, 0, 12, turn=30, eyes=.9, brow=.8, mouth=.3)
    milo.to(1404, 1408, turn=0, armL=60, armR=60, outL=-30, outR=-30, **flat)
    for f in range(1410, 1430, 6):
        milo.to(f, f + 3, "SINE", outL=-36, outR=-36)
        milo.to(f + 3, f + 6, "SINE", outL=-16, outR=-16)
    # 1434-1500 | "Make sure to follow to stay up to date." (in both versions)
    X = CANAL
    cut(1434, milo, n2, n6, n8, n3)
    place(milo, 1434, X - .35, -3.0, 0, 4, turn=0, armL=60, armR=60, outL=10, outR=10, sq=.86, eyes=1.1, brow=1.0, mouth=.5, mouthw=1.8)
    milo.to(1437, 1440, "QUART", armL=168, armR=168, outL=-4, outR=-4, sq=1.06)
    milo.to(1441, 1445, sq=1)
    talk(milo, 1442, 1478)
    for f in range(1450, 1492, 9):
        milo.to(f, f + 3, "SINE", sq=1.04)
        milo.to(f + 3, f + 8, "SINE", sq=1)
    for k, (a, x, y) in enumerate(((n2, 1.1, -2.1), (n6, -1.95, -1.9), (n3, 1.95, -1.2), (n8, -1.15, -.4))):
        place(a, 1434, X + x, y, 0, (-14, 14, -18, 6)[k], turn=(16, -16, 20, 0)[k], nod=-12 if k < 3 else 0, **(happy if k < 3 else dict(eyes=.55, brow=-.6, mouth=.08, mouthw=1.5)))
        if k < 3:
            a.to(1446 + k * 3, 1449 + k * 3, "QUART", armL=150, armR=150)
            for f in (1452 + k * 4, 1470 + k * 4):
                hop(a, f, .4, turn=0, nod=0, mouth=.9, mouthw=2.0)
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


PETS = {"cat1": ("carrot", "wax"), "cat2": ("navy", "white"), "cat3": ("eleph", "elephd"), "cat4": ("white", "petal"), "dog1": ("cardboard", "horsed"), "dog2": ("wax", "horse")}


ICONS = {"horse": ("....m.h.", "...mhhhh", "..mhhwhh", "hhhhhhh.", "hhhhhh..", "h.h.h.h."), "clock": ("..kkkkk..", "wkgggggkw", "wkggkggkw", "wkggkkgkw", ".kgggggk.", "..kkkkk.."), "roll": ("..bbbb..", ".bbcbcb.", "bbcbcbbb", "bbbbbbbb", ".bbbbbb."),
         "moon": ("..ggg..", ".ggsgg.", "ggggggg", "gsgggsg", ".ggggg.", "..ggg.."), "elephant": (".ssss.sss.", "ssssssspsk", "ssssssspss", "ssssssss.s", "ss.ss.s..s", "ss.ss....s"), "fish": ("t...tt..", "tt.tttt.", "tttttwtt", "tt.tttt.", "t...tt.."),
         "pets": ("o.o.b..b", "ooo.bbbb", "oko.bkkb", "ooo.bbbb", "o.o.b..b"), "home": ("...r...", "..rrr..", ".rrrrr.", ".wwkww.", ".wwkww."), "cup": ("..s.s..", "...s.s.", "wwwww..", "wwwwwww", "wwwww.w", "wwwww.."), "eat": ("f.f.f...", "f.f.f.hh", "fffff.hh", "..f..hhh", "..f..hhh", "..f..h.h")}
INK = {"m": "mane", "h": "horse", "w": "kidtop", "k": "shadow", "b": "bread", "c": "wax", "g": "moon", "s": "elephd", "e": "eleph", "E": "elephd", "t": "carrot", "o": "carrot", "r": "red", "f": "shadow", "p": "petalr"}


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


def doll(name, pose):
    """A still copy of him, for the crowd in the back."""
    a = Actor("Doll_" + name, MILO, (0, 0, 0), 0, 1)
    a.put(0, **{"armL": 0, "armR": 0, "outL": 5, "outR": 5, "eyes": 1.2, "brow": 1, "mouth": .3, "mouthw": 1.4, **pose})
    a.bake()
    bpy.context.scene.frame_set(0)
    me = bpy.data.meshes.new_from_object(a.body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in (a.body, a.rig):
        bpy.data.objects.remove(o)
    return me


def crowd(meshes, spots, f0, f1, hopping=.12, seed=0):
    r = random.Random(seed)
    for k, (x, y, yaw) in enumerate(spots):
        o = bpy.data.objects.new("Passing_doll", meshes[k % len(meshes)])
        bpy.context.scene.collection.objects.link(o)
        a, per = r.randint(0, 5), r.randint(4, 6)
        keyvec(o, "location", [(f, (x, y, hopping if j % 2 else 0), "SINE") for j, f in enumerate(range(f0 - a, f1 + per, per))])
        keys(o, "rotation_euler", 1, [(f, .06 if (j // 2) % 2 else -.06, "SINE") for j, f in enumerate(range(f0 - a, f1 + per, per))])
        o.rotation_euler[2] = math.radians(yaw)
        show(o, f0, f1)


def cup(actor, side, *spans):
    """Coffee, for now."""
    o = build_boxes("Mic_cup", [((0, -.64, .17), (.22, .22, .28), "white", .03, None), ((0, -.64, .16), (.235, .235, .11), "cardboard", .02, None), ((0, -.64, .312), (.17, .17, .02), "horsed", .005, None)])
    hold(o, actor, "Arm." + side, (0, 0, 0), (0, 0, 0), *spans)


def splash(f, f1, x, y, z, seed=0, n=26):
    """Coffee, where it should not be."""
    drops(("horsed", "horse", "mane"), n, f, 0, (x, y, z), (x, y - .5, .04), (.13, .11, .12), (1.3, .7, 0), 1.1, seed, 13, None, f1)
    if f + 6 >= f1:
        return
    o = build_boxes("Puddle", [((0, 0, .02), (.8, .42, .03), "horsed", .01, None), ((.22, -.10, .022), (.46, .52, .03), "horsed", .01, None), ((-.55, -.12, .02), (.16, .14, .03), "horsed", .01, None)])
    o.location = (x, y - .55, 0)
    grow(o, [(f + 6, .05, "QUART"), (f + 16, 1, "CONSTANT")])
    show(o, f + 6, f1)


def pop(f, x, y):
    """Another one."""
    dust(f, (x, y - .3, 1.0), 26, 2.4, .26, "white", 5)
    dust(f, (x, y - .5, 1.2), 14, 2.0, .15, "star", 6)


def number_tags(cast):
    for n in range(2, 9):
        b = [((0, 0, 0), (.30, .03, .32), "white", .02, None)] + sign(str(n), 0, -.02, 0, .044, "red" if n == 8 else "navy")
        o = build_boxes("Tag", held(b))
        hold(o, cast[f"n{n}"], "Torso", (0, .42, .135), (0, 0, 0), (233 + (n - 2) * 4, SHORT), (SHORT, END))
    b = [((0, 0, 0), (.34, .03, .36), "white", .02, None)] + sign("9", 0, -.02, 0, .050, "red")
    hold(build_boxes("Tag_nine", held(b)), cast["milo"], "Torso", (0, .30, -.145), (0, math.pi, 0), 0, END)


def phone(actor, side, *spans):
    o = build_boxes("Mic_phone", [((0, -.70, .12), (.20, .34, .05), "black", .02, None), ((0, -.70, .15), (.17, .30, .02), "screen", .005, None)])
    hold(o, actor, "Arm." + side, (0, 0, 0), (0, 0, 0), *spans)


def bubble(f0, f1, x, y, z, text, px=.07, mat="navy", back="white", s=1.0):
    """A message with words in it."""
    w = sum(len(FONT[ch][0]) + 1 for ch in text) * px
    o = build_boxes("Bubble_text", [((0, .05, 0), (w + .30, .08, px * 5 + .22), back, .04, None), ((-.2, .05, -px * 2.5 - .17), (.16, .08, .13), back, .02, None)] + sign(text, 0, 0, 0, px, mat))
    o.location = (x, y, z)
    grow(o, [(f0, .1, "BACK"), (f0 + 5, s, "CONSTANT")])
    return show(o, f0, f1)


def build_action_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo = cast["milo"]
    number_tags(cast)
    # 1 and 2: coffee
    X = CANAL
    cup(milo, "R", (0, 150), (SHORT - 90, SHORT))
    cup(cast["n2"], "L", (66, 150), (666, SHORT))
    for n in ("n3", "n4"):
        cup(cast[n], "L", (118 if n == "n3" else 128, 150), (666, SHORT))
    for n in ("n5", "n6", "n7"):
        cup(cast[n], "L", 666, SHORT)
    splash(0, 66, X - .7, -3.5, 1.5, 1, 34)
    pop(7, X + 1.05, -2.6)
    splash(113, 150, X + .8, -3.3, 1.5, 2)
    pop(118, X + .15, -1.5)
    splash(128, 150, X + .15, -1.9, 1.6, 3)
    pop(128, X + 2.05, -1.7)
    splash(752, SHORT, X - .6, -3.5, 1.6, 4, 14)
    # 3: he touched it
    X = BLOCK
    hy = [((0, 0, .1), (.60, .60, .2), "red", .04, None), ((0, 0, .5), (.42, .42, .8), "red", .06, None), ((0, 0, .95), (.50, .50, .12), "red", .04, None), ((0, 0, .60), (.74, .22, .22), "yellow", .04, None), ((0, -.24, .60), (.24, .12, .24), "yellow", .04, None)]
    o = build_boxes("Hydrant", hy)
    o.location = (X + 1.75, -2.45, .16)
    show(o, 150, 228)
    cap = build_boxes("Drop_cap", [((0, 0, 0), (.36, .36, .22), "red", .06, None)])
    keyvec(cap, "location", [(150, (X + 1.75, -2.45, 1.28), C), (186, (X + 1.75, -2.45, 1.28), "QUART"), (196, (X + 2.2, -2.2, 7), C)])
    show(cap, 150, 197)
    r = random.Random(5)
    for k in range(5):                                                                       # a column of water
        o = build_boxes("Drop_jet", [((0, 0, .5), (.50 - .05 * k, .50 - .05 * k, 1.0), ("tear", "white", "water")[k % 3], .06, None)])
        o.location = (X + 1.75, -2.35, 1.2 + k * .42)
        keys(o, "scale", 2, [(186 + k, .05, "QUART")] + [(f, v, "SINE") for f, v in beat(192 + k, 230, 4, .9, 1.25)])
        keys(o, "rotation_euler", 2, [(186, 0, L), (228, 9 * (1 if k % 2 else -1), C)])
        show(o, 186 + k, 228)
    for f in range(189, 226, 2):
        drops(("tear", "white", "water"), 7, f, 0, (X + 1.75, -2.4, 3.3), (X + 1.0, -2.9, .1), (.14, .14, .18), (3.2, 1.6, 0), 1.2, f, 16, None, 228)
    dust(187, (X + 1.75, -2.6, 1.0), 26, 2.6, .22, "white", 8)
    yell(191, 220, X - 1.1, -3.0, 1.95, 1.1)
    big_mouth(milo, 189, 221)
    # 4: nobody at nine
    X = COURT
    hold(build_boxes("Mic_roll", [((0, -.66, .1), (.26, .26, .16), "yellow", .06, None)]), milo, "Arm.L", (0, 0, 0), (0, 0, 0), 228, 260)
    for k in range(6):
        dust(233 + k * 4, (X - 3.85 + k * 1.1, 1.2, 1.1), 6, .7, .10, "star", k)
    nine = X - 3.85 + 7 * 1.1
    o = build_boxes("Bubble_arrow", [((0, 0, .55), (.26, .12, .7), "litred", .03, None)] + [((0, 0, .18 - .11 * k), (.72 - .22 * k, .12, .12), "litred", .02, None) for k in range(4)])
    keyvec(o, "location", [(f, (nine, 1.3, v), "SINE") for f, v in beat(260, 294, 5, 1.9, 2.25)])
    show(o, 262, 292)
    o = build_boxes("Spot", [((nine, 1.5, .04), (.9, .9, .02), "spark", .01, None)])
    show(o, 228, 318)
    # 5: my ex
    X = LAUNDRY
    phone(cast["n6"], "L", 318, 384)
    for k, (t, f) in enumerate((("HEY", 320), ("I MISS U", 330), ("LOL", 341))):
        bubble(f, 384, X + .80, -1.3 + .01 * k, 2.55 + k * .62, t, .075, "white" if k % 2 == 0 else "navy", "kidtop" if k % 2 == 0 else "white")
    yell(349, 378, X - .62, -2.9, 1.95, 1.1)
    big_mouth(milo, 347, 379)
    for k in range(3):                                                                       # the machines have their own opinion
        o = build_boxes("Spin", [((a * .17, -.02, b * .17), (.22, .03, .22), ("red", "white", "lilac", "carrot")[(a > 0) + 2 * (b > 0)], .06, None) for a in (-1, 1) for b in (-1, 1)])
        o.location = (X - 2.8 + k * 2.8, .25, .72)
        keys(o, "rotation_euler", 1, [(318, 0, L), (384, 14 + k * 3, C)])
        show(o, 318, 384)
    # 6: one bathroom
    X = FIELD
    wc = [((0, .55, 1.2), (1.5, .1, 2.4), "roof_blue", .03, None), ((-.72, 0, 1.2), (.1, 1.2, 2.4), "kidtop", .03, None), ((.72, 0, 1.2), (.1, 1.2, 2.4), "kidtop", .03, None), ((0, 0, 2.48), (1.7, 1.4, .18), "white", .05, None), ((0, 0, .05), (1.5, 1.2, .1), "white", .02, None), ((0, .25, .4), (.6, .5, .6), "white", .06, None)] + sign("WC", 0, -.72, 2.80, .11, "navy")
    o = build_boxes("Toilet", wc)
    o.location = (X + 1.35, -1.1, 0)
    show(o, 384, 468)
    door = build_boxes("Toilet_door", [((.66, 0, 1.2), (1.32, .09, 2.25), "roof_blue", .03, None), ((.66, -.05, 1.75), (.5, .03, .3), "white", .01, None), ((1.15, -.07, 1.15), (.1, .08, .2), "metal", .02, None)])
    door.location = (X + .69, -1.72, 0)
    keys(door, "rotation_euler", 2, [(384, 0, C)] + [(f, v, L) for f, v in beat(434, 452, 2, 0, -.05)] + [(454, 0, "QUART"), (459, -1.9, C)])
    show(door, 384, 468)
    D1 = [doll("wait", {"eyes": 1.3, "legL": 9, "legR": -9}), doll("hold", {"armL": 34, "armR": 34, "outL": -30, "outR": -30, "brow": 1.6}), doll("look", {"turn": 34, "armL": 110, "outL": -20})]
    spots = []
    for k in range(120):                                                                     # a queue that has to turn around a lot
        row, q = divmod(k, 12)
        spots.append((X - 2.9 + (q if row % 2 else 11 - q) * .95 - 3.2, .6 + row * 1.7, 16 if row % 2 else -16))
    crowd(D1, spots, 384, 468, .10, 3)
    yell(435, 456, X - .9, -2.9, 1.95, 1.1)
    big_mouth(milo, 433, 457)
    # 7, 8 and 9: the real one
    X = ROOF
    for a, b in ((468, 522), (586, 606)):
        phone(milo, "R", a, b)
    for k in range(4):                                                                       # ring ring
        for s_ in (-1, 1):
            o = build_boxes("Drop_ring", [((s_ * (.34 + j * .0), 0, (j - 1) * .16), (.07, .05, .17), "spark", .01, None) for j in range(3)])
            o.location = (X - 1.1, -3.9, 1.72)
            keyvec(o, "location", [(469 + k * 4, (X - 1.02, -3.7, 1.55), L), (475 + k * 4, (X - 1.02 + s_ * .35, -3.7, 1.55), C)])
            show(o, 469 + k * 4, 475 + k * 4)
    call = [((0, .05, 0), (2.1, .08, 1.3), "metalb", .06, None), ((0, .01, .06), (1.95, .06, 1.0), "screen", .02, None)] + sign("REAL ME", 0, -.05, .27, .062, "navy") + [((s_ * .45, -.03, -.20), (.34, .05, .34), m, .08, None) for s_, m in ((-1, "litred"), (1, "lime"))]
    o = build_boxes("Bubble_call", call)
    o.location = (X + .65, -2.5, 3.15)
    grow(o, [(471, .1, "BACK"), (476, 1, C)])
    keys(o, "rotation_euler", 1, [(f, v, "SINE") for f, v in beat(471, 524, 3, -.05, .05)])
    show(o, 471, 522)
    X = OHIO
    ch = [((0, .1, .55), (.9, .9, .10), "red", .03, None), ((0, .62, 1.05), (.9, .12, 1.1), "red", .03, None)] + [((s_ * .52, .05, .78), (.10, .9, .08), "white", .02, None) for s_ in (-1, 1)] + [((s_ * .42, y, .27), (.08, .08, .55), "white", .01, None) for s_ in (-1, 1) for y in (-.3, .5)]
    o = build_boxes("Lawn_chair", ch)
    o.location = (X + .1, -2.3, 0)
    show(o, 522, 586)
    b = [((s_ * 1.4, 0, .9), (.12, .12, 1.9), "oak", .02, None) for s_ in (-1, 1)] + [((0, -.04, 1.75), (3.6, .12, .9), "roof_green", .05, None)] + sign("OHIO", 0, -.14, 1.75, .13, "white")
    o = build_boxes("Town_sign", b)
    o.location = (X - 1.0, 1.0, 1.3)
    show(o, 522, 586)
    cup(cast["real"], "R", 522, 586)
    hold(build_boxes("Shades", held([((s_ * .115, 0, 0), (.20, .05, .13), "black", .02, None) for s_ in (-1, 1)] + [((0, 0, .03), (.3, .04, .04), "black", .005, None)])), cast["real"], "Head", (0, .228, .275), (0, 0, 0), 522, 586)
    X = ROOF
    big_mouth(milo, 635, 661)
    yell(637, 661, X - .6, -3.0, 1.95, 1.1)
    dust(611, (X - .6, -3.2, 1.0), 14, 1.6, .12, "star", 2)
    # 11: nobody spill anything
    build_extra_props(cast)
    follow_sign(1434, 1500, CANAL - .35, -2.85, 3.30)


def build_extra_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo = cast["milo"]
    # the haircut
    X = BARBER
    n5 = cast["n5"]
    cut_ = [((.02, .475, -.02), (.16, .05, .47), "muzzle", .01, None), ((-.17, .52, .10), (.10, .16, .10), "beard", .02, None), ((.17, .58, -.10), (.09, .28, .09), "beard", .02, None), ((.15, .50, .14), (.12, .10, .10), "beard", .02, None), ((-.14, .55, -.13), (.08, .22, .10), "beard", .02, None)]
    hold(build_boxes("Headphones_hair", cut_), n5, "Head", (0, 0, 0), (0, 0, 0), (228, SHORT), (756, 828))
    hold(build_boxes("Mic_scissors", [((s_ * .05, -.86, .12), (.05, .34, .03), "metal", .01, None) for s_ in (-1, 1)] + [((s_ * .08, -.62, .12), (.12, .12, .05), "red", .03, None) for s_ in (-1, 1)]), n5, "Arm.R", (0, 0, 0), (0, 0, 0), 756, 828)
    for f in range(757, 777, 3):
        drops("beard", 4, f, 0, (X + .95, -2.3, 2.2), (X + .95, -2.6, .05), (.12, .05, .07), (.9, .5, 0), .5, f, 14, None, 828)
    ch = [((0, 0, .55), (.9, .9, .2), "red", .05, None), ((0, .5, 1.0), (.9, .16, .9), "red", .05, None), ((0, 0, .25), (.2, .2, .5), "metal", .03, None), ((0, 0, .05), (.8, .8, .1), "metal", .03, None)]
    o = build_boxes("Barber_chair", ch)
    o.location = (X + 2.35, -.6, 0)
    show(o, 756, 828)
    yell(790, 820, X - 1.1, -2.9, 1.95, 1.1)
    big_mouth(milo, 788, 821)
    # stuck
    X = SWINGS

    def seat(x, f0, f1, amp, per, ph):
        b = [((0, 0, -2.75), (.86, .70, .46), "yellow", .08, None), ((0, -.02, -2.50), (.94, .78, .10), "petal", .03, None)] + [((s_ * .44, 0, -1.25), (.05, .05, 2.5), "metalb", .01, None) for s_ in (-1, 1)]
        o = build_boxes("Passing_swing", b)
        o.location = (X + x, -.6, 4.1)
        keys(o, "rotation_euler", 0, [(f, -math.radians(amp) * math.sin((f - f0) * 2 * math.pi / per + ph), L) for f in range(f0, f1 + 3, 3)])
        show(o, f0, f1)
    seat(1.0, 828, 882, 24, 36, 0)
    seat(.15, 882, 936, 22, 36, 0)
    seat(1.9, 882, 936, 22, 36, 3.14)
    dust(880, (X + 1.5, -1.2, 1.4), 22, 2.2, .22, "white", 3)
    # promoted
    X = OFFICE
    o = build_boxes("Desk", [((0, 0, .98), (2.5, .9, .10), "oak", .03, None), ((0, -.35, .5), (2.3, .08, .95), "oak", .02, None), ((-.75, .05, 1.28), (.62, .05, .46), "metalb", .02, None), ((-.75, .05, 1.06), (.2, .2, .08), "metalb", .01, None), ((.8, -.1, 1.09), (.5, .36, .12), "white", .01, None)])
    o.location = (X + 1.0, -2.05, 0)
    show(o, 936, 1056)
    o = build_boxes("Throne", [((0, .1, .45), (1.0, .9, .18), "red", .05, None), ((0, .5, 1.15), (1.0, .18, 1.5), "red", .06, None), ((0, .5, 2.0), (1.1, .22, .2), "gold", .05, None), ((0, .1, -1.6), (.3, .3, 4.0), "gold", .04, None)])
    keys(o, "location", 0, [(936, X + .9, C)])
    keys(o, "location", 1, [(936, -1.2, C)])
    keys(o, "location", 2, [(936, 0, C), (970, 0, "SINE"), (984, 1.3, C)])
    show(o, 936, 1056)
    hold(build_boxes("Mic_cup_gold", [((0, -.72, .16), (.34, .34, .34), "gold", .06, None), ((0, -.72, -.06), (.10, .10, .14), "gold", .02, None), ((0, -.72, -.16), (.26, .26, .08), "metalb", .02, None)] + [((s_ * .24, -.72, .18), (.10, .06, .2), "gold", .02, None) for s_ in (-1, 1)]), cast["n7"], "Arm.R", (0, 0, 0), (0, 0, 0), 972, 1056)
    r = random.Random(3)
    for k in range(70):
        f = 971 + k // 2
        o = build_boxes("Drop_confetti", [((0, 0, 0), (.13, .02, .09), r.choice(("red", "petal", "kidtop", "lime", "lilac")), .003, None)])
        x, y = X + r.uniform(-2.2, 3.4), r.uniform(-3.4, .6)
        keyvec(o, "location", [(f, (x, y, 5.6), L), (f + 56, (x + r.uniform(-.5, .5), y, .04), C)])
        keys(o, "rotation_euler", 0, [(f, 0, L), (f + 56, r.uniform(8, 20), C)])
        show(o, f, 1056)
    b = build_boxes("Bubble_boss", [((0, .05, 0), (1.9, .08, .62), "gold", .05, None)] + sign("BIG BOSS", 0, -.01, 0, .052, "navy"))
    b.location = (X + .95, -2.56, .55)
    grow(b, [(976, .1, "BACK"), (982, 1, C)])
    show(b, 976, 1056)
    drops("tear", 8, 994, 3, (X - 1.15, -3.3, 1.75), (X - 1.15, -3.5, .05), (.08, .08, .12), (.2, .1, 0), .2, 2, 12, None, 1056)
    yell(1021, 1048, X - 1.25, -2.9, 1.95, 1.1)
    big_mouth(milo, 1019, 1049)
    # we do not talk about him
    X = HALL
    d = bpy.data.lights.new("Corner_light", "POINT")
    d.color, d.shadow_soft_size = (1, .35, .3), .3
    o = bpy.data.objects.new("Corner_light", d)
    bpy.context.scene.collection.objects.link(o)
    o.location = (X + 1.5, .6, 3.6)
    keys(d, "energy", 0, [(0, 0, C), (1056, 60, C)] + [(f, v, C) for f, v in ((1068, 8), (1070, 60), (1074, 5), (1077, 60), (1106, 12), (1109, 90), (1116, 20), (1118, 110), (1146, 0))])
    # a family sweater
    X = PARLOR
    for f in range(1148, 1192, 4):
        for s_ in (-1, 1):
            drops("tear", 2, f, 1, (X + 1.0 + s_ * .12, -2.5, 1.55), (X + 1.0 + s_ * .8, -2.9, .05), (.09, .09, .13), (.3, .2, 0), .10, f + s_, 10, None, 1194)
    small = build_boxes("Mic_sweater", [((0, 0, 0), (.62, .12, .56), "lilac", .05, None), ((0, -.01, -.24), (.64, .13, .08), "petal", .02, None)] + [((s_ * .42, 0, .10), (.30, .12, .18), "lilac", .04, None) for s_ in (-1, 1)] + [((q * .18, -.065, .02), (.10, .02, .10), "petal", .01, None) for q in (-1, 0, 1)])
    keyvec(small, "location", [(1146, (X + .98, -2.75, 1.02), C)])
    show(small, 1146, 1194)
    W = 2.95
    big = [((0, 0, 1.02), (W, .46, .80), "lilac", .08, None), ((0, 0, .66), (W + .06, .50, .14), "petal", .04, None)] + [((-.99 + k * .66, 0, 1.43), (.42, .40, .10), "petal", .03, None) for k in range(4)] + [((s_ * (W / 2 + .14), -.02, 1.08), (.30, .34, .62), "lilac", .08, None) for s_ in (-1, 1)]
    big += [((-1.35 + k * .18, -.235, z + (.05 if k % 2 else 0)), (.10, .02, .10), m, .01, None) for k in range(16) for z, m in ((.86, "petal"), (1.18, "white"))]
    o = build_boxes("Bubble_sweater", big)
    keyvec(o, "location", [(f, (X - .36, -2.7, v), "SINE") for f, v in beat(1194, 1246, 4, 0, .03)])
    show(o, 1194, 1242)
    dust(1194, (X - .36, -3.1, 1.2), 24, 2.4, .14, "star", 3)
    # him, him and him
    X = LINEUP
    o = build_boxes("Riser", [((X, -.2, .1), (6.0, 1.3, .2), "metal", .03, None)])
    show(o, 1242, 1368)
    for bone, bx in (("Head", [((0, .50, .0), (.50, .14, .50), "navy", .04, None), ((0, .46, .28), (.44, .05, .20), "black", .02, None), ((0, .52, .255), (.10, .08, .03), "gold", .01, None)]),):
        hold(build_boxes("Headphones_cap", bx), cast["cop"], bone, (0, 0, 0), (0, 0, 0), 1242, 1368)
    hold(build_boxes("Mic_pad", [((0, -.68, .12), (.30, .40, .04), "petal", .01, None)]), cast["cop"], "Arm.L", (0, 0, 0), (0, 0, 0), 1242, 1368)
    for k, n in enumerate(("n2", "n3", "milo", "n4", "n6")):
        big_mouth(cast[n], 1293 + k * 2, 1364)
        yell(1296 + k * 2, 1344, X - 1.95 + k * .92, -.25, 2.15, .7)
    # the mayor
    X = STEPS
    b = [((0, 0, .50), (.86, .74, .46), "yellow", .08, None), ((0, -.02, .75), (.94, .82, .10), "petal", .03, None)] + [((s_ * .44, 0, 1.6), (.05, .05, 1.9), "metalb", .01, None) for s_ in (-1, 1)]
    o = build_boxes("Passing_bucket", b + [((0, 0, .14), (1.5, 1.2, .28), "red", .04, None)])
    o.location = (X + 1.0, -.6, .55)
    show(o, 1368, 1434)
    hold(build_boxes("Headphones_hat", [((0, .50, 0), (.74, .06, .74), "black", .02, None), ((0, .76, 0), (.48, .50, .48), "black", .03, None), ((0, .58, 0), (.50, .10, .50), "gold", .01, None)]), cast["n3"], "Head", (0, 0, 0), (0, 0, 0), 1368, 1434)
    b = [((s_ * 2.5, 0, 0), (.1, .1, 2.6), "oak", .01, None) for s_ in (-1, 1)] + [((0, 0, .8), (5.0, .06, 1.0), "white", .02, None)] + sign("MAYOR 3", 0, -.06, .8, .13, "red")
    o = build_boxes("Banner", b)
    o.location = (X + .4, 2.2, 4.1)
    show(o, 1368, 1434)
    D2 = [doll("yay", {"armL": 155, "armR": 155, "mouth": 1.0, "mouthw": 2.2, "eyes": .7}), doll("yes", {"armL": 150, "outL": 20, "mouth": .9, "mouthw": 2.0, "eyes": .8}), doll("clap", {"armL": 84, "armR": 84, "outL": -24, "outR": -24, "mouth": .6, "mouthw": 2})]
    r = random.Random(8)
    crowd(D2, [(X + .4 + (k % 11 - 5) * 1.0, 1.4 + (k // 11) * 1.25, r.uniform(-16, 16)) for k in range(44) if abs(k % 11 - 5.6) > 1.2 or k > 21], 1368, 1434, .26, 4)
    for k in range(60):
        f = 1368 - 30 + k
        o = build_boxes("Drop_confetti", [((0, 0, 0), (.13, .02, .09), r.choice(("red", "petal", "kidtop", "lime", "lilac")), .003, None)])
        x, y = X + r.uniform(-2.6, 3.4), r.uniform(-2.6, 1.0)
        keyvec(o, "location", [(f, (x, y, 6.5), L), (f + 60, (x + r.uniform(-.5, .5), y, .04), C)])
        keys(o, "rotation_euler", 0, [(f, 0, L), (f + 60, r.uniform(8, 20), C)])
        show(o, max(f, 1368), 1434)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (CANAL, BLOCK, COURT, LAUNDRY, FIELD, ROOF, BARBER, SWINGS, OFFICE, HALL, PARLOR, LINEUP, STEPS, OHIO)]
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
    # 1 two of him / this one waves / him
    V(0, (CANAL - .70, -2.8, 1.62), 4.3, -6, -.1, to=6.0, p1=(CANAL + .10, -2.6, 1.62), snap=(5, 10), who=("milo@12-36",), shake=((5, 18, .26),)),
    V(36, (CANAL - .25, -2.7, 1.72), 5.5, 12, .1, to=5.0, who=("milo@36-64",)),
    # 2 the mirror / he drinks / and more
    V(66, (CANAL + .10, -2.8, 1.72), 5.6, -4, .0, to=4.9, who=("milo", "n2")),
    V(104, (CANAL + .55, -2.7, 1.72), 4.7, -14, .0, to=4.5, focus="n2", who=("n2@104-112",), fs=10),
    V(118, (CANAL + .45, -2.3, 1.80), 7.4, 6, .3, to=6.8, who=("milo",), fs=14, shake=((118, 138, .20),)),
    # 3 listen / ooh / no
    V(150, (BLOCK + .20, -2.3, 1.85), 7.0, -8, .2, to=6.5, who=("milo",), fs=14),
    V(172, (BLOCK + 1.35, -2.3, 1.70), 5.0, 14, .1, to=4.5, focus="n3", who=("n3@172-184",), fs=12),
    V(186, (BLOCK + .20, -2.3, 2.45), 8.4, -4, -1.4, to=7.8, fs=16, shake=((186, 206, .30),)),
    V(203, (BLOCK - .70, -2.6, 1.95), 5.4, 4, -.3, to=4.6, snap=(204, 207), who=("milo",), shake=((205, 222, .14),)),
    # 4 along the line / one is missing / they can see it
    V(228, (0, 0, 0), 1, fs=14, focus=(COURT - 2, 1.6, 1.5), fly=[(228, (COURT - 3.4, 1.4, 1.75), 6.0, -20, .0), (262, (COURT + .9, 1.4, 1.85), 6.6, -12, .2)]),
    V(262, (COURT + 2.3, .9, 2.10), 7.2, 10, .1, to=6.0, p1=(COURT + 2.9, .9, 2.0), fs=14, who=("milo",)),
    V(292, (COURT + .00, -2.9, 1.80), 5.5, -6, .1, to=5.1, who=("milo",), fs=10),
    # 5 what is he doing / no / give it
    V(318, (LAUNDRY + .55, -1.9, 2.05), 6.4, 8, .1, to=6.0, focus="n6", who=("n6",), fs=12),
    V(336, (LAUNDRY + .10, -2.2, 2.15), 7.0, -6, .2, to=6.7, who=("milo@336-344",), fs=14),
    V(346, (LAUNDRY - .15, -2.5, 1.90), 5.8, 4, -.2, to=5.0, snap=(347, 350), who=("milo",), fs=12, shake=((348, 376, .12),)),
    # 6 the queue, from the air / the dance / hurry up / occupied
    V(384, (0, 0, 0), 1, fs=16, focus=(FIELD - 1, 4, 1.0), fly=[(384, (FIELD - 2.0, 6.0, .6), 19.0, 14, 9.5), (408, (FIELD - .6, 1.5, 1.6), 11.5, 6, 2.2)]),
    V(408, (FIELD + .05, -2.4, 1.80), 6.3, -8, .1, to=5.9, who=("milo",), fs=14),
    V(431, (FIELD - .20, -2.6, 1.90), 5.8, 6, -.2, to=5.0, snap=(432, 435), who=("milo",), fs=12, shake=((433, 454, .14),)),
    V(455, (FIELD + .55, -2.0, 1.75), 5.8, -4, .0, to=5.0, focus="n8", who=("n8@460-468",), fs=12),
    # 7 ring ring / the real me
    V(468, (ROOF - .05, -2.7, 2.05), 6.2, 8, .1, to=5.8, who=("milo",), fs=12),
    V(492, (ROOF + .00, -2.7, 2.15), 6.0, -6, .0, to=5.0, who=("milo",), fs=12),
    # 8 Ohio, from the air / good luck / oh
    V(522, (0, 0, 0), 1, fs=16, focus=(OHIO, -2.4, 1.5), fly=[(522, (OHIO + .0, 2.5, 1.2), 14.0, -24, 6.5), (544, (OHIO + .0, -2.2, 1.95), 6.2, -6, .1), (558, (OHIO + .0, -2.2, 1.95), 6.0, -5, .1)], who=("real@546-558",)),
    V(560, (OHIO + .05, -2.4, 1.80), 5.0, 10, .0, to=4.5, focus="real", who=("real",), fs=12),
    V(586, (ROOF - .45, -2.8, 1.78), 4.9, -4, .0, to=3.8, who=("milo",), fs=8),
    # 9 his back / WHAT
    V(606, (ROOF - .30, -2.7, 1.70), 6.0, 2, .1, to=3.5, p1=(ROOF - .50, -2.8, 1.35), snap=(614, 619), fs=12, shake=((616, 626, .10),)),
    V(634, (ROOF - .45, -2.7, 1.90), 5.6, 4, -.3, to=4.4, snap=(635, 638), who=("milo",), fs=12, shake=((636, 660, .16),)),
    # 10 nobody panic / everybody is panicking / nobody spill / no
    V(666, (CANAL - .35, -2.7, 1.72), 5.2, 10, .1, to=4.8, who=("milo",)),
    V(688, (CANAL + .30, -1.6, 1.80), 8.0, -6, .8, to=7.4, who=("milo",), fs=16),
    V(712, (CANAL - .35, -2.7, 1.72), 4.8, -8, .0, to=4.5, who=("milo",)),
    V(738, (CANAL + .10, -2.6, 1.65), 6.6, -4, -.1, to=6.9, who=("milo@738-750",), fs=12),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(756, (BARBER + .55, -2.2, 1.90), 5.2, -10, .0, to=4.8, focus="n5", who=("n5",), fs=12),
    V(776, (BARBER - .05, -2.3, 1.95), 6.4, 8, .1, to=6.0, who=("milo", "n5"), fs=14),
    V(787, (BARBER - .60, -2.6, 1.90), 5.4, 4, -.2, to=4.5, snap=(788, 791), who=("milo",), fs=12, shake=((789, 810, .15),)),
    V(812, (BARBER + .60, -2.2, 1.90), 5.0, -6, .0, to=4.4, focus="n5", who=("n5",), fs=12),
    V(828, (SWINGS + .30, -1.8, 2.30), 8.2, -8, -.2, to=7.8, who=("milo",), fs=16),
    V(852, (SWINGS + 1.0, -1.4, 2.10), 6.4, 12, -.5, to=6.0, focus="n3", fs=14),
    V(866, (SWINGS + .80, -1.6, 2.20), 8.0, -4, .0, to=7.6, fs=16, shake=((878, 884, .2),)),
    V(882, (SWINGS + .25, -1.6, 2.25), 9.0, 6, -.3, to=7.7, who=("milo",), fs=16, shake=((882, 894, .2),)),
    V(910, (SWINGS - .55, -2.6, 1.80), 5.4, 8, .0, to=5.0, who=("milo",), fs=12),
    V(936, (OFFICE + .05, -2.0, 1.90), 7.6, -8, .2, to=7.2, who=("milo", "n7"), fs=14),
    V(962, (OFFICE + .85, -1.8, 1.90), 6.4, 10, .0, to=6.8, p1=(OFFICE + .85, -1.8, 2.75), up1=-.9, focus="n7", fs=14),
    V(990, (OFFICE - .80, -2.6, 1.75), 4.9, -8, .0, to=4.4, who=("milo",)),
    V(1018, (OFFICE - .55, -2.5, 1.95), 6.0, 4, -.3, to=5.0, snap=(1019, 1022), who=("milo",), fs=12, shake=((1020, 1046, .15),)),
    V(1056, (HALL + .50, -1.6, 1.95), 7.4, -4, .2, to=6.9, who=("milo",), fs=14),
    V(1078, (HALL - .35, -2.7, 1.75), 5.0, 6, .0, to=4.6, who=("milo",), fs=5),
    V(1104, (HALL + .70, -1.0, 1.90), 7.0, -6, .1, to=3.7, p1=(HALL + 1.60, .6, 1.72), up1=.0, focus="n8", fs=12),
    V(1130, (HALL + .40, -1.6, 1.90), 7.2, -4, .1, to=7.0, fs=14, who=("milo@1130-1136",)),
    V(1146, (PARLOR + .65, -2.3, 1.75), 5.0, 10, .0, to=4.7, focus="grandma", who=("grandma",), fs=12),
    V(1172, (PARLOR - .10, -2.3, 1.90), 6.8, -8, .2, to=6.4, who=("milo", "grandma"), fs=14),
    V(1194, (PARLOR + .10, -2.4, 1.70), 7.0, 4, .1, to=6.5, snap=(1195, 1199), who=("milo", "n2", "n3", "n4"), fs=14, shake=((1194, 1202, .12),)),
    V(1222, (PARLOR - .30, -2.6, 1.72), 5.4, -6, .0, to=4.9, who=("milo",), fs=12),
    V(1242, (LINEUP + .05, -.8, 1.95), 7.6, -4, .2, to=6.9, fs=16, who=("milo@1244-1290",)),
    V(1291, (LINEUP + .05, -.6, 2.00), 7.6, 4, -.3, to=6.8, snap=(1292, 1296), fs=14, who=("milo",), shake=((1293, 1318, .18),)),
    V(1318, (0, 0, 0), 1, fs=14, fly=[(1318, (LINEUP - 1.5, -.5, 2.05), 4.9, 12, -.1), (1330, (LINEUP - 1.2, -.5, 2.05), 4.9, 8, -.1), (1334, (LINEUP + 1.2, -.5, 2.05), 4.9, -8, -.1), (1344, (LINEUP + 1.4, -.5, 2.05), 4.8, -12, -.1)], shake=((1318, 1344, .10),)),
    V(1344, (LINEUP + .15, -2.2, 1.95), 6.0, -4, .0, to=5.4, focus="cop", who=("cop",), fs=14),
    V(1368, (0, 0, 0), 1, fs=16, focus=(STEPS + .6, -.6, 2), fly=[(1368, (STEPS + .6, 2.0, 2.4), 13.5, 18, 4.5), (1390, (STEPS + .55, -.8, 2.35), 7.4, 6, -.2), (1404, (STEPS + .55, -.8, 2.35), 7.2, 5, -.2)]),
    V(1404, (STEPS - .40, -2.5, 1.85), 5.6, -8, .0, to=5.1, who=("milo",), fs=12),
    # both versions: the sign
    V(1434, (CANAL - .15, -2.6, 2.10), 7.8, -8, .1, to=6.5, snap=(1437, 1444), who=("milo@1440-1464",), fs=14),
    V(1465, (CANAL - .15, -2.6, 2.20), 6.9, 10, -.9, to=6.4, who=("milo",), fs=14),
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
    mp4_settings(sc, out / "in_this_town_every_mistake.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_every_mistake_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_every_mistake.blend"))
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
