"""In This Town: "Your cat is your landlord" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, fourteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with seven more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_cat_landlord.py -- --version tiktok --out renders
    blender -b -P in_this_town_cat_landlord.py -- --version shorts --out renders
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
    00.00-02.30  In this town, your cat is your landlord.
    02.55-04.80  And I'm three tunas behind on rent.
    05.05-08.80  * He raised the rent. He said it's because I looked at him.
    09.05-12.80  * At four a.m. there's an inspection. On my face.
    13.05-15.55  Dave paid in dry food. He lives in a box now.
    15.80-19.55  * I can't close doors. Not even the bathroom.
    19.80-22.30  I asked him to fix the sink. He broke my cup.
    22.55-25.30  Grandma pays in head scratches. She owns a mansion.
    25.55-29.55  * My boss sat in his chair. My boss is a scratching post now.
    29.80-32.05  Jax got a dog. We don't talk about Jax.
    32.30-36.30  * The mayor tried to give him a bath. We have a new mayor.
    36.55-40.55  * We got a giant vacuum to scare him. He drives it now.
    40.80-44.80  * I asked for my deposit back. It was a hairball.
    45.05-47.55  So I bought a laser pointer.
    47.80-49.80  And just like that, I was in charge.
    50.05-52.05  Then the battery died.
    52.30-54.30  So he pulled out my lease.
    54.55-57.05  Turns out, I was never the tenant.
    57.30-59.80  I'm the pet.

VOICEOVER, SHORTS
    00.00-02.30  In this town, your cat is your landlord.
    02.55-04.80  And I'm three tunas behind on rent.
    05.05-07.55  Dave paid in dry food. He lives in a box now.
    07.80-10.30  I asked him to fix the sink. He broke my cup.
    10.55-13.30  Grandma pays in head scratches. She owns a mansion.
    13.55-15.80  Jax got a dog. We don't talk about Jax.
    16.05-18.55  So I bought a laser pointer.
    18.80-20.80  And just like that, I was in charge.
    21.05-23.05  Then the battery died.
    23.30-25.30  So he pulled out my lease.
    25.55-28.05  Turns out, I was never the tenant.
    28.30-30.80  I'm the pet.
  The paw goes up in the last frame and comes down in the first one.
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
    p = argparse.ArgumentParser(prog="in_this_town_cat_landlord.py", description="Build and render the short.")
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
    for name, c in (("catg", "8792a8"), ("catd", "58627a"), ("cato", "e79a45"), ("catod", "b96f28"), ("catc", "efdfc0"), ("catcd", "c9ac82"), ("cateye", "c8e052"), ("petalr", "ee6f86"), ("noodle", "f0d58a"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
YARD, ALLEY, KITCHEN, MANSION, STOP, COURT, POOL = 200, 320, 440, 560, 680, 800, 920
BLOCK, BEDROOM, BATH, LOFT, SQUARE, AVENUE, BANK = 1040, 1160, 1280, 1400, 1520, 1640, 1760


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
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 24, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (YARD - 5, 38, 0)
    for x, y, z in ((ALLEY + 4, 32, 0), (MANSION + 5, 44, 0), (STOP - 4, 30, 0), (COURT + 6, 36, 0), (POOL - 5, 30, -12), (BLOCK + 4, 30, 0), (SQUARE - 5, 36, 0), (AVENUE + 5, 30, 0)):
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
    r = random.Random(4)
    p = []
    # --- his front yard
    X = YARD
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None), ((X - 1.0, -3.2, .0), (1.5, 6.4, .05), "stone", .02, None)] + flowers(X, r, 46, -6, 6, 1.0, 8)
    p += [((X + k * .52, 8.6, .55), (.30, .12, 1.1), "white", .05, None) for k in range(-16, 17)] + [((X, 8.7, z), (17, .10, .14), "white", .02, None) for z in (.35, .80)]
    p += [((X - 3.0, .6, .55), (.14, .14, 1.1), "oak", .02, None), ((X - 3.0, .5, 1.25), (.46, .70, .40), "kidtop", .08, None), ((X - 2.74, .4, 1.42), (.05, .10, .34), "red", .01, None)]
    tree(p, X - 4.6, 6.4, r, "leaves_pink", 1.3)
    tree(p, X + 7.4, 9.6, r, "leaves", 1.3)
    # --- the alley
    X = ALLEY
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None)] + [((X + s * 5.2, 3, 4), (4.4, 9, 8), m, .03, None) for s, m in ((-1, "brickred"), (1, "bluestone"))] + shops(X, 9.5, 2, 1)
    p += [((X - 2.4, .4, .75), (1.5, 1.0, 1.3), "roof_green", .06, None), ((X - 2.4, .3, 1.46), (1.6, 1.2, .14), "jaxgreen", .04, None)] + [((X + 2.95, 1.6 + k, 2.6 + k * .5), (.12, .9, .10), "metalb", .02, None) for k in range(4)]
    p += [((X + k * .9 - 2.6, 3.2, 5.6 - .10 * (3 - abs(k - 3))), (.62, .05, .70), m, .02, None) for k, m in enumerate(("red", "white", "kidtop", "yellow", "white", "lilac", "lime"))] + [((X, 3.2, 5.95), (6.4, .03, .03), "white", .005, None)]
    # --- the kitchen
    X = KITCHEN
    p += room(X, "mint", "checkb") + window(X - 1.7, .34, 3.4)
    p += [((X + 1.5, .1, 3.9), (3.2, .7, 1.3), "cream", .04, None)] + [((X + .75 + k * 1.5, -.28, 3.9), (1.3, .08, 1.1), "white", .04, None) for k in range(2)] + [((X + 1.30 + k * .4, -.36, 3.6), (.10, .08, .10), "gold", .03, None) for k in range(2)]
    p += [((X - 2.4, .0, .55), (2.0, .9, 1.1), "cream", .04, None), ((X - 2.4, -.05, 1.14), (2.1, 1.1, .10), "stone", .02, None), ((X - 2.5, .10, 1.50), (.10, .10, .60), "metal", .03, None), ((X - 2.5, -.10, 1.80), (.10, .50, .10), "metal", .03, None)]
    p += [((X + 1.30, -2.35, .50), (2.6, .80, 1.0), "teal", .04, None), ((X + 1.30, -2.38, 1.04), (2.7, .96, .10), "oak", .02, None)] + [((X + .55 + k * .75, -2.78, .5), (.62, .05, .74), "mint", .03, None) for k in range(3)]
    # --- Grandma's place
    X = MANSION
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None), ((X, 1, -.02), (4.2, 18, .08), "stone", .02, None)] + flowers(X, r, 50, 2.4, 7, .5, 8) + flowers(X, r, 40, -7, -2.4, .5, 8)
    p += [((X, 16, 4.4), (17, 5, 8.8), "creamstone", .05, None), ((X, 13.2, 9.1), (18, 6, .6), "white", .06, None), ((X, 13.0, 2.0), (2.2, .5, 4.0), "lilac", .05, None), ((X + .7, 12.7, 1.9), (.2, .2, .2), "gold", .05, None)] + [((X, 13.0, 9.6 + k * .7), (10 - k * 2.2, 2.0, .72), "white", .05, None) for k in range(4)]
    p += [((X + q, 12.4, 4.4), (.9, .9, 8.8), "white", .12, None) for q in (-7.6, -4.6, -1.9, 1.9, 4.6, 7.6)] + [((X + q, 13.4, z), (1.5, .2, 2.0), "glass", .03, "fit") for q in (-6.1, -3.2, 3.2, 6.1) for z in (2.4, 6.2)]
    for q in (-3.4, 3.4):
        p += [((X + q, 5.5, .8), (1.1, 1.1, 1.6), "stone", .05, None), ((X + q, 5.5, 2.1), (.9, .7, 1.0), "gold", .20, None), ((X + q, 5.3, 2.9), (.8, .7, .7), "gold", .16, None)] + [((X + q + s * .25, 5.3, 3.35), (.22, .2, .26), "gold", .04, None) for s in (-1, 1)]
    # --- the bus stop
    X = STOP
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -5.6, -.05), (120, 3.0, .16), "asphalt", .01, None)] + shops(X, 6.0, 3, 2) + lamp(X + 4.2, 3.0)
    p += [((X - 2.7, .6, 1.5), (.10, .10, 3.0), "metal", .02, None), ((X - 2.7, .5, 3.0), (.9, .10, .9), "kidtop", .05, None)] + sign("BUS", X - 2.7, .42, 3.0, .07, "white")
    p += [((X + 1.5, 1.4, .50), (3.2, .60, .12), "oak", .03, None)] + [((X + 1.5 + q, 1.4, .24), (.12, .5, .48), "metalb", .02, None) for q in (-1.3, 1.3)]
    # --- the ball court
    X = COURT
    p += [((X, 5, -.1), (120, 60, .2), "roof_blue", .01, None), ((X, 1.8, .02), (30, .14, .04), "white", .005, None), ((X - 3.6, 0, .02), (.14, 30, .04), "white", .005, None)]
    p += [((X + k * .5, 7.5, 1.6), (.04, .04, 3.2), "metal", .005, None) for k in range(-20, 21)] + [((X, 7.5, z), (20, .08, .08), "metal", .01, None) for z in (.1, 1.6, 3.2)]
    p += [((X - 1.6, 6.4, 1.9), (.2, .2, 3.8), "metalb", .03, None), ((X - 1.6, 6.2, 4.2), (2.4, .12, 1.6), "white", .03, None), ((X - 1.6, 6.10, 4.0), (.8, .06, .6), "red", .02, None), ((X - 1.6, 6.12, 4.0), (.62, .10, .44), "white", .02, None), ((X - 1.6, 5.8, 3.6), (.8, .6, .08), "carrot", .02, None)]
    tree(p, X - 6, 11, r, "leaves", 1.5)
    tree(p, X + 5, 11, r, "leaves_pink", 1.5)
    # --- the rooftop pool
    X = POOL
    p += [((X, -1, -.1), (16, 16, .2), "tile", .02, None), ((X + .6, 2.6, .03), (9, 4.2, .08), "white", .03, None), ((X + .6, 2.6, .05), (8.4, 3.7, .08), "water", .02, None), ((X, 6.4, .5), (16, .3, 1.0), "stone", .04, None)]
    palm(p, X - 3.3, 3.2, .95)
    palm(p, X + 5.4, 5.4, 1.1)
    p += [((X - 1.75, -2.2, 1.6), (.08, .08, 3.2), "metal", .02, None)] + [((X - 1.75, -2.2, 3.2 + k * .14), (w, w, .15), ("yellow", "white")[k % 2], .04, None) for k, w in enumerate((2.4, 1.8, 1.2, .5))]
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(8)
    # --- the apartment block
    X = BLOCK
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None), ((X, 8, 5.5), (15, 5, 11), "rose", .04, None), ((X, 5.3, 1.4), (2.0, .3, 2.8), "oak", .04, None), ((X, 5.0, 3.0), (3.0, 1.2, .2), "red", .04, None)]
    p += [((X + q, 5.44, z), (1.3, .12, 1.5), "glass", .02, "fit") for q in (-5.4, -3.2, 3.2, 5.4) for z in (1.9, 4.6, 7.3)] + [((X + q, 5.1, z - 1.0), (1.7, .8, .16), "white", .03, None) for q in (-5.4, -3.2, 3.2, 5.4) for z in (4.6, 7.3)] + [((X + q, 5.44, z), (1.3, .12, 1.5), "glass", .02, "fit") for q in (-1, 1) for z in (4.6, 7.3)]
    p += [((X - 1.2 + s * .95, .6, 1.5), (.14, .14, 3.0), "oak", .02, None) for s in (-1, 1)] + [((X - 1.2, .5, 3.3), (2.4, .14, 1.9), "white", .05, None), ((X - 1.2, .42, 4.05), (2.4, .06, .42), "red", .02, None)] + sign("RENT", X - 1.2, .36, 4.05, .07, "white")
    # --- the bedroom
    X = BEDROOM
    p += room(X, "wallp", "spruce") + window(X + 1.4, .34, 3.7) + [((X - .95, -1.45, 1.05), (2.0, .16, 1.5), "oak", .06, None), ((X - .95, -2.6, .30), (1.9, 2.3, .40), "white", .06, None), ((X - .95, -1.75, .78), (1.3, .50, .7), "wool2", .14, None)]
    p += [((X - 2.35, -1.6, .45), (.7, .7, .9), "spruce", .04, None), ((X - 2.35, -1.7, 1.12), (.62, .30, .40), "shadow", .05, None)] + [((X - 1.35, .32, 3.8), (1.7, .14, .90), "metalb", .06, None), ((X - 1.35, .26, 3.8), (1.5, .10, .70), "shadow", .03, None)] + sign("4AM", X - 1.35, .18, 3.8, .105, "litred")
    # --- the bathroom, with a hole where the door goes
    X = BATH
    p += [((X, -3, -.1), (14, 14, .2), "checkb", .01, None), ((X - 3.75, .6, 4), (6.9, .4, 8), "mint", .01, None), ((X + 5.75, .6, 4), (6.3, .4, 8), "mint", .01, None), ((X + 1.15, .6, 6.1), (2.95, .4, 3.8), "mint", .01, None), ((X + 1.15, 4.4, 4), (9, .3, 8), "wallp", .01, None)]
    p += [((X + 1.15 + s * 1.50, .42, 2.1), (.20, .22, 4.2), "white", .03, None) for s in (-1, 1)] + [((X + 1.15, .42, 4.25), (3.2, .22, .20), "white", .03, None)]
    p += [((X - 1.9, .1, .55), (.40, .40, 1.1), "white", .06, None), ((X - 1.9, -.05, 1.12), (1.2, .8, .26), "white", .08, None), ((X - 1.9, .20, 1.42), (.10, .10, .36), "metal", .02, None), ((X - 1.9, .36, 2.9), (1.4, .08, 1.6), "gold", .04, None), ((X - 1.9, .32, 2.9), (1.2, .08, 1.4), "glass", .02, "fit")]
    # --- the living room
    X = LOFT
    p += room(X, "bluestone", "oak") + window(X + 1.6, .34, 3.6, 2.4, 2.2) + [((X, -3, .02), (5.2, 3.6, .04), "lilac", .02, None), ((X - 2.9, .0, 1.5), (1.0, .7, 3.0), "spruce", .04, None)]
    p += [((X - 2.9 + (k % 5 - 2) * .16, -.36, .75 + (k // 5) * .85), (.13, .10, .50), ("red", "kidtop", "lime", "yellow", "white")[(k * 3) % 5], .01, None) for k in range(15)]
    # --- the square with the big bath tub
    X = SQUARE
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 10.0, 3, 3) + lamp(X - 2.9, 2.0) + lamp(X + 5.6, 5)
    tree(p, X - 5.2, 5.4, r, "leaves", 1.2)
    # --- the avenue
    X = AVENUE
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -1.5, -.05), (120, 7.0, .16), "asphalt", .01, None)] + [((X - 9 + k * 3, -3.9, .035), (1.3, .16, .02), "paint", .002, None) for k in range(7)] + shops(X, 6.6, 3, 0) + lamp(X - 3.6, 3.0)
    # --- the landlord's office
    X = BANK
    p += room(X, "cream", "roof_red") + [((X + 1.2, .32, 4.75), (1.9, .10, 2.1), "gold", .05, None), ((X + 1.2, .26, 4.75), (1.6, .08, 1.8), "bluebill", .02, None), ((X - 1.9, .1, 1.3), (1.3, .8, 2.6), "spruce", .04, None)]
    p += [((X + 1.2, .20, 4.60), (.8, .06, .7), "catg", .10, None)] + [((X + 1.2 + s * .26, .20, 5.03), (.22, .06, .24), "catg", .03, None) for s in (-1, 1)] + [((X + 1.2 + s * .18, .15, 4.65), (.14, .05, .16), "lime", .02, None) for s in (-1, 1)]
    p += [((X - 1.9, -.34, .5 + k * .62), (1.1, .06, .5), "oak", .03, None) for k in range(4)] + [((X - 1.9, -.40, .5 + k * .62), (.3, .06, .08), "gold", .02, None) for k in range(4)]
    p += [((X + 1.35, -2.35, .48), (2.7, .90, .96), "spruce", .04, None), ((X + 1.35, -2.38, 1.02), (2.9, 1.10, .12), "oak", .03, None)] + [((X + .65 + k * 1.4, -2.83, .5), (1.1, .05, .66), "oak", .03, None) for k in range(2)]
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
    c["mayor"] = Actor("Minecraft_Rig_Mayor", dict(BOSS, hair="d8d4cc", brow="a8a49c", top="7c2f45", trim="ffc62e", legs="33262c", tie="ffc62e"), (0, 25, -60), 0, 1.04)
    milo, jax, grandma, boss, girl, dave, mayor = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave", "mayor"))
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
    # 1 | 0-60 | "In this town, your cat is your landlord."
    X = YARD
    M = X - 1.0
    cut(0, milo)
    place(milo, 0, M, -3.0, yaw=10, turn=18, lean=-10, **scared, **hands_up)
    for f in (5, 23):
        milo.to(f, f + 3, z=.20)
        milo.to(f + 3, f + 7, "QUAD", z=0)
    milo.to(36, 40, lean=0, turn=0, armL=8, armR=8, outL=5, outR=5, **flat)
    # 2 | 60-120 | "And I'm three tunas behind on rent."
    cut(60, milo)
    place(milo, 60, M, -3.0, yaw=10, turn=26, nod=-10, armL=92, outL=-6, eyes=1.0, brow=1.3, mouth=.6, mouthw=1.9)          # here, one can
    milo.to(82, 85, "BACK", armL=128, outL=-42, armR=100, outR=-20, lean=-10, **scared)
    milo.to(98, 102, turn=0, nod=0, lean=0, armL=8, armR=8, outL=5, outR=5, **flat)
    # 3 | 120-186 | "Dave paid in dry food. He lives in a box now."
    cut(120, dave)
    X = ALLEY
    place(dave, 120, X - 1.0, -3.0, 0, 12, turn=16, armL=88, armR=88, outL=-14, outR=-14, eyes=.9, brow=1.1, mouth=.9, mouthw=1.9)
    dave.to(134, 138, turn=26, nod=-12, eyes=1.6, brow=1.5, mouth=.3, mouthw=1.0)
    dave.to(148, 151, armL=20, armR=20, z=-.10, nod=0, turn=0, sq=.92, **scared)
    dave.to(153, 157, sq=1, eyes=1.0, brow=.9, mouth=.15, mouthw=1.6)
    dave.to(168, 172, turn=24, eyes=1.5, brow=1.3)
    dave.to(178, 181, turn=0, **flat)
    # 4 | 186-252 | "I asked him to fix the sink. He broke my cup."
    cut(186, milo)
    X = KITCHEN
    place(milo, 186, X - 1.0, -3.0, 0, 10, turn=26, armR=20, armL=84, outL=20, eyes=.9, brow=.7, mouth=.7, mouthw=1.5)
    wave(milo, 188, 204, "mouth", .3, .8, 4)
    milo.to(208, 212, armL=112, outL=-20, armR=60, eyes=1.6, brow=1.5, mouth=.4, mouthw=1.0)                               # no no no
    wave(milo, 212, 232, "side", -3, 3, 4)
    milo.to(233, 236, "BACK", nod=14, **scared, **hands_up)
    milo.to(242, 246, nod=0, turn=0, armL=8, armR=8, outL=5, outR=5, **flat)
    # 5 | 252-324 | "Grandma pays in head scratches. She owns a mansion."
    cut(252, grandma)
    X = MANSION
    place(grandma, 252, X - .85, -3.0, 0, 14, turn=16, armL=104, outL=6, eyes=.8, brow=1.0, mouth=.9, mouthw=2.0)
    wave(grandma, 254, 290, "armL", 92, 114, 4)
    grandma.to(292, 296, turn=0, armL=20, armR=92, outR=36, eyes=.8, brow=.6, mouth=.8, mouthw=2.0)
    grandma.to(308, 312, tilt=8)
    # 6 | 324-384 | "Jax got a dog. We don't talk about Jax."
    cut(324, jax)
    X = STOP
    place(jax, 324, X - 1.0, -3.0, 0, 6, turn=0, armR=140, outR=-10, armL=20, eyes=.8, brow=1.0, mouth=1.1, mouthw=2.0)
    wave(jax, 326, 340, "armR", 124, 150, 4)
    jax.to(343, 347, turn=32, armR=20, outR=5, eyes=1.7, brow=1.6, mouth=.4, mouthw=1.0)
    jax.to(353, 361, "QUAD", z=7.0, roll=60, x=X - 2.2, armL=150, armR=150, mouth=1.4, legL=30, legR=-30)
    # 7 | 384-450 | "So I bought a laser pointer."
    cut(384, milo)
    X = COURT
    place(milo, 384, X - 1.0, -3.0, 0, 10, turn=0, armL=88, outL=0, eyes=.7, brow=.5, angry=8, mouth=.5, mouthw=1.9)
    milo.to(396, 400, turn=22, angry=0, eyes=1.1, brow=1.0)
    wave(milo, 402, 446, "outL", -26, 30, 8)
    milo.to(424, 428, mouth=1.2, mouthw=2.0, eyes=.9)
    # 8 | 450-504 | "And just like that, I was in charge."
    cut(450, milo)
    X = POOL
    place(milo, 450, X - .95, -2.9, -.02, 8, turn=0, legL=78, legR=78, lean=-14, armL=96, outL=10, armR=40, outR=30, eyes=.65, brow=.5, mouth=.7, mouthw=2.0)
    wave(milo, 450, 498, "outL", -16, 28, 8)
    # 9 | 504-558 | "Then the battery died."
    cut(504, milo)
    place(milo, 504, X - .95, -2.9, -.02, 8, turn=10, legL=78, legR=78, lean=-14, armL=96, outL=10, armR=40, outR=30, eyes=.7, brow=.5, mouth=.7, mouthw=2.0)
    milo.to(517, 520, turn=20, nod=12, lean=-4, eyes=1.4, brow=1.2, mouth=.3, mouthw=1.0)
    wave(milo, 521, 537, "armL", 78, 104, 4)                                                    # click click click
    milo.to(539, 543, turn=0, nod=0, eyes=1.8, brow=1.6, mouth=.12, mouthw=1.7)
    # 10 | 558-612 | "So he pulled out my lease."
    cut(558, milo)
    X = BANK
    place(milo, 558, X - 1.05, -3.0, 0, 10, turn=26, eyes=1.4, brow=1.3, mouth=.3, mouthw=1.2, armL=20, armR=20)
    milo.to(572, 576, lean=-8, armL=70, armR=70, outL=30, outR=30, **scared)
    milo.to(594, 598, turn=0, lean=0, armL=8, armR=8, outL=5, outR=5, **flat)
    # 11 | 612-678 | "Turns out, I was never the tenant."
    cut(612, milo)
    place(milo, 612, X - 1.05, -3.0, 0, 10, turn=26, lean=8, eyes=.75, brow=.2, mouth=.2, mouthw=1.2)                 # reading the small print
    wave(milo, 614, 638, "nod", -6, 6, 6)
    milo.to(646, 650, lean=-10, nod=0, **scared, **hands_up)
    milo.to(664, 668, turn=0, lean=0, armL=20, armR=20, outL=5, outR=5, eyes=1.7, brow=1.5, mouth=.12, mouthw=1.8)
    # 12 | 678-744 | "I'm the pet."  (the paw goes up, and frame 0 brings it down)
    cut(678, milo)
    X = YARD
    place(milo, 678, M, -3.0, 0, 10, turn=0, armL=8, armR=8, **flat)
    for f in (686, 695, 704):                                                                    # pat pat pat
        milo.to(f, f + 3, "QUART", sq=.86, eyes=.15)
        milo.to(f + 3, f + 7, sq=1, eyes=.65)
    milo.to(720, 740, "SINE", turn=16, lean=-8, **{**scared, "mouth": .9}, **hands_up)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-840 | "He raised the rent. He said it's because I looked at him."
    cut(744, milo)
    X = BLOCK
    place(milo, 744, X - 1.05, -3.0, 0, 10, turn=0, eyes=.8, brow=.3, mouth=.4, mouthw=1.4)
    for f in (764, 786):
        milo.to(f, f + 4, turn=34, eyes=1.1, brow=.8, mouth=.3)
        milo.to(f + 9, f + 13, turn=0, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
    milo.to(808, 812, turn=-30, nod=-20, **scared)
    milo.to(822, 826, turn=0, nod=0, armL=112, armR=112, outL=-60, outR=-60, eyes=.15, brow=.6, mouth=.2, mouthw=1.8)            # I am not looking
    # 840-936 | "At four a.m. there's an inspection. On my face."
    cut(840, milo)
    X = BEDROOM
    place(milo, 840, X - .95, -2.35, .12, 0, turn=0, legL=84, legR=84, lean=-10, armL=30, armR=30, eyes=.15, brow=.2, mouth=.5, mouthw=.8)
    wave(milo, 842, 862, "mouth", .2, .7, 6)
    for f in (864, 876, 888):
        milo.to(f, f + 3, "QUART", tilt=-14, eyes=.5, mouth=.3, mouthw=1.4)
        milo.to(f + 4, f + 9, tilt=0)
    milo.to(898, 902, turn=30, eyes=1.7, brow=1.6)
    milo.to(914, 918, turn=0, **flat)
    # 936-1032 | "I can't close doors. Not even the bathroom."
    cut(936, milo)
    X = BATH
    place(milo, 936, X - 1.0, -3.0, 0, 6, turn=0, armR=118, outR=-34, eyes=.8, brow=.6, mouth=.5, mouthw=1.8)
    wave(milo, 938, 958, "outR", -46, -28, 3)
    milo.to(962, 965, "BACK", z=.16, turn=36, armR=60, outR=10, **scared)
    milo.to(965, 969, "QUAD", z=0)
    milo.to(1002, 1006, turn=0, armR=20, outR=5, **flat)
    # 1032-1134 | "My boss sat in his chair. My boss is a scratching post now."
    cut(1032, boss)
    X = LOFT
    place(boss, 1032, X - 1.0, -2.6, .10, 8, turn=0, legL=80, legR=80, lean=-8, armL=40, armR=40, outL=34, outR=34, eyes=.6, brow=.6, mouth=.7, mouthw=2.0)
    boss.to(1054, 1058, turn=34, eyes=1.7, brow=1.6, mouth=.4, mouthw=1.0)
    boss.to(1068, 1072, turn=0, eyes=1.8, brow=1.7, mouth=.12, mouthw=1.8)
    cut(1080, boss)
    place(boss, 1080, X - .55, -2.9, .16, 6, turn=0, armL=0, armR=0, outL=0, outR=0, eyes=1.4, brow=1.4, mouth=.5, mouthw=1.4)
    boss.shake(1084, 1130, "side", 3)
    boss.to(1110, 1114, **flat)
    # 1134-1236 | "The mayor tried to give him a bath. We have a new mayor."
    cut(1134, mayor)
    X = SQUARE
    place(mayor, 1134, X - 1.05, -3.0, 0, 14, turn=20, armL=96, outL=10, eyes=.8, brow=.8, mouth=.9, mouthw=1.9)
    wave(mayor, 1136, 1160, "outL", -6, 26, 4)
    mayor.to(1164, 1168, turn=26, armL=60, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
    cut(1184, mayor)
    place(mayor, 1184, X - 1.05, -3.0, 0, 10, turn=0, armL=8, armR=8, eyes=1.6, brow=1.5, mouth=.4, mouthw=1.0)
    mayor.to(1196, 1200, turn=28)
    mayor.to(1212, 1216, turn=0, **flat)
    # 1236-1338 | "We got a giant vacuum to scare him. He drives it now."
    cut(1236, milo)
    X = AVENUE
    place(milo, 1236, X - 1.05, -3.2, 0, 10, turn=14, armL=100, outL=20, armR=20, eyes=.7, brow=.3, angry=8, mouth=.8, mouthw=1.9)          # get him
    milo.to(1266, 1270, armL=20, outL=5, angry=0, eyes=1.0, brow=.8)
    cut(1284, milo)
    place(milo, 1284, X - 1.05, -3.2, 0, 10, turn=30, **scared, **hands_up)
    for a, b, t in ((1292, 1298, -30), (1308, 1314, 30)):
        milo.to(a, b, "SINE", turn=t)
    milo.to(1322, 1326, turn=0, armL=8, armR=8, outL=5, outR=5, **flat)
    # 1338-1440 | "I asked for my deposit back. It was a hairball."
    cut(1338, milo)
    X = BANK
    place(milo, 1338, X - 1.05, -3.0, 0, 10, turn=22, armL=84, outL=0, eyes=.8, brow=.8, mouth=.8, mouthw=1.7)
    wave(milo, 1340, 1356, "mouth", .3, .9, 4)
    milo.to(1366, 1370, armL=20, outL=5, eyes=1.4, brow=1.3, mouth=.3, mouthw=1.0)
    milo.to(1388, 1392, "BACK", lean=-12, **scared, **hands_up)
    milo.to(1412, 1416, turn=0, lean=0, armL=8, armR=8, outL=5, outR=5, **flat)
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


CATS = {}
FUR = {"boss": ("catg", "catd", "wool2"), "orange": ("cato", "catod", "wool2"), "cream": ("catc", "catcd", "wool2")}
FONT = {"B": ("110", "101", "110", "101", "110"), "U": ("101", "101", "101", "101", "111"), "S": ("111", "100", "111", "001", "111"), "A": ("111", "101", "111", "101", "101"), "R": ("110", "101", "110", "101", "101"), "E": ("111", "100", "110", "100", "111"),
        "N": ("110", "101", "101", "101", "101"), "T": ("111", "010", "010", "010", "010"), "4": ("101", "101", "111", "001", "001"), "P": ("110", "101", "110", "100", "100"),
        "M": ("101", "111", "111", "101", "101"), "I": ("111", "010", "010", "010", "111"), "L": ("100", "100", "100", "100", "111"), "O": ("111", "101", "101", "101", "111"), "Z": ("111", "001", "010", "100", "111")}
PIVOT = (0, -.05, 1.35)                    # where his neck meets his body


def cat_parts(mood, fur="boss"):
    """Boxes of a cat that sits like a person. Front = -Y. body: origin on the ground; head: origin at PIVOT; arm: hangs down from its shoulder; tail: starts at its root.
    Moods: smug, stare, big (huge pupils), angry, yell, happy, sleep; "+tie", "+hat", "+glasses", "+shades", "+foam" put something on him, "+desk" hides his legs."""
    mood, *extra = mood.split("+")
    c, d, w = FUR[fur]
    b = [((0, 0, .86), (1.34, 1.04, 1.22), c, .22, None), ((0, .04, .34), (1.62, 1.30, .64), c, .20, None), ((0, -.46, .94), (.80, .20, .94), w, .09, None)]
    b += [((s * .60, .05, .72 + k * .30), (.18, 1.07, .12), d, .04, None) for s in (-1, 1) for k in range(3)]
    legs = [((s * .56, -.86, .28), (.54, 1.05, .50), c, .16, None) for s in (-1, 1)] + [((s * .58, -1.42, .40), (.60, .30, .76), w, .13, None) for s in (-1, 1)]
    legs += [((s * .58, -1.575, .32), (.30, .06, .24), "pinknose", .03, None) for s in (-1, 1)] + [((s * .58 + (k - 1) * .18, -1.575, .60), (.13, .06, .13), "pinknose", .02, None) for s in (-1, 1) for k in range(3)]
    b += [] if "desk" in extra else legs                    # no feet when he sits behind a desk
    if "tie" in extra:
        b += [((0, -.10, 1.40), (1.02, 1.0, .14), "white", .05, None), ((0, -.60, 1.27), (.26, .12, .18), "red", .03, None), ((0, -.60, .92), (.30, .09, .54), "red", .03, None), ((0, -.61, 1.02), (.31, .09, .08), "yellow", .01, None), ((0, -.61, .82), (.31, .09, .08), "yellow", .01, None)]
    arm = [((0, 0, -.30), (.44, .46, .76), c, .14, None), ((0, 0, -.40), (.46, .48, .12), d, .04, None), ((0, -.03, -.84), (.48, .50, .40), w, .15, None)]
    tail = [((x, 0, z), (.32, .32, .34), d if k % 2 else c, .10, None) for k, (x, z) in enumerate(((.20, .0), (.48, .06), (.72, .22), (.88, .46), (.94, .74), (.90, 1.02), (.78, 1.26)))]
    h = [((0, 0, .72), (1.86, 1.36, 1.26), c, .26, None), ((0, -.04, .44), (2.06, 1.30, .68), c, .22, None)]
    for s in (-1, 1):
        h += [((s * .62, .0, 1.40), (.58, .40, .30), c, .07, None), ((s * .65, .0, 1.62), (.42, .36, .28), c, .06, None), ((s * .68, .0, 1.83), (.24, .30, .24), c, .05, None), ((s * .63, -.19, 1.46), (.30, .06, .34), "pinknose", .02, None)]
        h += [((s * .21, -.72, .28), (.46, .24, .32), w, .09, None)] + [((s * .98, -.60, .22 + k * .13), (.70, .04, .035), w, .005, None) for k in range(3)] + [((s * .90, -.10, .60 + k * .22), (.12, 1.0, .10), d, .03, None) for k in range(2)]
    h += [((k * .25, -.40, 1.24 + (.02 if k else .06)), (.14, .62, .22), d, .04, None) for k in (-1, 0, 1)] + [((0, -.86, .47), (.22, .10, .14), "pinknose", .03, None)]
    f = -.69
    lid = [((s * .46, f - .09, .84), (.54, .14, .54), c, .04, None) for s in (-1, 1)]
    if mood == "yell":
        h += [((0, -.84, .20), (.56, .10, .44), "shadow", .06, None), ((0, -.88, .08), (.34, .06, .14), "red", .03, None)] + [((s * .17, -.90, .34), (.09, .05, .15), "white", .01, None) for s in (-1, 1)]
    else:
        h += [((0, -.85, .35), (.05, .04, .14), "shadow", .005, None)] + [((s * .12, -.85, .27), (.20, .04, .05), "shadow", .005, None) for s in (-1, 1)] + [((s * .23, -.84, .30), (.05, .04, .08), "shadow", .005, None) for s in (-1, 1)]
    if mood == "happy":                                     # ^ ^
        h += [((s * .46 + k * .11, f, .92 - abs(k) * .09), (.13, .08, .11), "shadow", .01, None) for s in (-1, 1) for k in (-2, -1, 0, 1, 2)]
        lid = []
    elif mood == "sleep":
        h += [((s * .46, f, .80), (.46, .06, .08), "shadow", .01, None) for s in (-1, 1)]
        lid = []
    else:
        pupil = {"big": .32, "stare": .12, "smug": .16}.get(mood, .10)
        for s in (-1, 1):
            h += [((s * .46, f, .84), (.54, .06, .54), "shadow", .05, None), ((s * .46, f - .02, .84), (.47, .07, .47), "cateye", .04, None), ((s * .46, f - .05, .84), (pupil, .06, .40), "shadow", .02, None), ((s * .46 - .08, f - .08, .95), (.10, .04, .11), "white", .01, None)]
            if mood == "smug":                              # half closed
                h += [((s * .46, f - .07, 1.03), (.56, .12, .28), c, .03, None), ((s * .46, f - .10, .90), (.54, .08, .05), "shadow", .005, None)]
            if mood in ("angry", "yell"):
                h += [((s * (.46 + (k - 1.5) * .15), f - .07, 1.08 + (k - 1.5) * .09), (.17, .10, .15), "shadow", .02, None) for k in range(4)]
    if "shades" in extra:
        h += [((s * .46, f - .12, .84), (.62, .08, .44), "shadow", .04, None) for s in (-1, 1)] + [((0, f - .12, .92), (.4, .08, .08), "shadow", .01, None)] + [((s * .46 - .12, f - .17, .94), (.16, .02, .08), "white", .005, None) for s in (-1, 1)]
    if "glasses" in extra:
        for s in (-1, 1):
            h += [((s * .46 + q * .31, f - .14, .80), (.06, .06, .60), "gold", .01, None) for q in (-1, 1)] + [((s * .46, f - .14, .80 + q * .29), (.66, .06, .06), "gold", .01, None) for q in (-1, 1)]
        h += [((0, f - .14, .80), (.32, .06, .06), "gold", .01, None)]
    if "foam" in extra:
        q = random.Random(2)
        h += [((q.uniform(-.5, .5), q.uniform(-.4, .3), 1.36 + q.uniform(0, .42)), (.46, .46, .38), "wool2", .14, None) for _ in range(12)]
    if "hat" in extra:
        h += [((0, .05, 1.42), (1.22, 1.0, .10), "shadow", .03, None), ((0, .05, 1.84), (.84, .74, .80), "shadow", .05, None), ((0, .05, 1.54), (.87, .77, .16), "gold", .03, None)]
    return b, h, arm, lid, tail


def cat(mood, f0, f1, path, s=1.0, yaw=0.0, arms=((0, 14),), armr=None, fwd=((0, 0),), fwdr=None, nod=(), turn=(), tilt=(), lean=(), roll=(), fur="boss", tail=None):
    """A cat for one shot. path = [(frame, (x, y, z), interpolation)], arms / armr = [(frame, degrees out)] (r = the one on the right of the picture),
    fwd / fwdr = [(frame, degrees forward)], nod / turn / tilt / lean / roll / tail = [(frame, degrees)]. Returns (root, head)."""
    if (mood, fur) not in CATS:
        CATS[mood, fur] = []
        for n, q in zip(("body", "head", "arm", "lid", "tail"), cat_parts(mood, fur)):
            o = build_boxes("Cat_" + n, q) if q else None
            if o:
                show(o, END + 9, END + 10)
            CATS[mood, fur].append(o and o.data)
    body_, head_, arm_, lid_, tail_ = CATS[mood, fur]
    root = bpy.data.objects.new("Cat", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in (((f0, yaw),) if isinstance(yaw, (int, float)) else yaw)])

    def part(k, mesh, parent, loc, *spans):
        o = bpy.data.objects.new("Cat_" + k, mesh)
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = parent, loc
        return show(o, *(spans or (f0, f1)))

    body = part("body", body_, root, (0, 0, 0))
    for axis, q in ((0, lean), (1, roll)):
        if q:
            keys(body, "rotation_euler", axis, [(f, math.radians(a), "SINE") for f, a in q])
    head = part("head", head_, body, PIVOT)
    for axis, q in ((0, nod), (2, turn), (1, tilt)):
        if q:
            keys(head, "rotation_euler", axis, [(f, math.radians(a), "SINE") for f, a in q])
    if lid_:
        r = random.Random(f0 + len(CATS))
        spans, f = [], f0 + r.randint(14, 26)
        while f < f1 - 4:
            spans.append((f, f + 3))
            f += r.randint(28, 50)
        if spans:
            part("lid", lid_, head, (0, 0, 0), *spans)
    for side in (-1, 1):
        w = part("arm", arm_, body, (side * .84, .0, 1.24))
        keys(w, "rotation_euler", 1, [(f, -side * math.radians(a), "SINE") for f, a in (armr if armr and side == 1 else arms)])
        keys(w, "rotation_euler", 0, [(f, -math.radians(a), "SINE") for f, a in (fwdr if fwdr and side == 1 else fwd)])
    w = part("tail", tail_, body, (.45, .52, .24))
    keys(w, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in (tail or beat(f0, f1, 9, -10, 12))])
    return root, head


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


def tuna(s=1.0):
    """A tuna can, seen from the front."""
    return [((0, 0, 0), (.34 * s, .24 * s, .20 * s), "metal", .03 * s, None), ((0, -.01, 0), (.345 * s, .245 * s, .12 * s), "bluebill", .02 * s, None), ((0, -.125 * s, 0), (.12 * s, .02, .07 * s), "yellow", .005, None)]


def red_dot(pts, f0, f1, size=.26):
    """The laser dot: pts = [(frame, (x, y, z))]."""
    o = build_boxes("Drop_dot", [((0, 0, 0), (size, size, size * .45), "litred", size * .15, None), ((0, 0, 0), (size * .5, size * .5, size * .6), "spark", size * .1, None)])
    keyvec(o, "location", [(f, p, "SINE") for f, p in pts])
    return show(o, f0, f1)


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


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, grandma, dave = (cast[n] for n in ("milo", "jax", "grandma", "dave"))
    r = random.Random(3)
    # --- the tiny house in his front yard (keep an eye on it)
    X = YARD
    G, big = (X + 1.15, 3.5, 0), 2.3                            # where the landlord sits
    hut = [((0, 0, .78), (2.0, 1.5, 1.56), "cream", .04, None), ((0, -.76, .60), (.80, .08, 1.20), "shadow", .02, None), ((0, -.79, 1.24), (.96, .10, .12), "white", .02, None)] + [((s * .44, -.79, .62), (.12, .10, 1.24), "white", .02, None) for s in (-1, 1)]
    hut += [((0, 0, 1.62 + k * .20), (2.5 - k * .56, 1.8, .22), "roof_red", .03, None) for k in range(5)] + [((0, -.86, 1.62), (1.1, .10, .34), "oak", .03, None)] + sign("MILO", 0, -.93, 1.62, .052, "white")
    hut += [((1.25, -.95, .12), (.56, .50, .20), "kidtop", .05, None), ((1.25, -.95, .20), (.42, .36, .10), "bread", .03, None)]
    house = build_boxes("Tiny_house", hut)
    house.location = (X + 1.22, -.9, 0)
    keys(house, "scale", 2, [(0, 1, C)] + [q for f in (4, 22) for q in ((f, 1, "QUART"), (f + 3, .74, "BACK"), (f + 9, 1, C))])
    show(house, (0, 120), (678, SHORT))
    slam = ((0, 150), (4, 66), (12, 72), (18, 150), (22, 66), (34, 72), (60, 70))
    cat("angry+tie", 0, 34, [(0, G, C)], s=big, yaw=-6, fwd=((0, 70),), fwdr=slam, arms=((0, 0),), nod=((0, -6), (4, 14), (12, 6), (18, -4), (22, 14), (33, 6)))
    cat("smug+tie", 34, 60, [(34, G, C)], s=big, yaw=-6, fwd=((34, 70),), fwdr=((34, 70),), arms=((34, 0),), nod=((34, 6), (42, 14)), tilt=((34, 0), (44, 7)))
    for f in (4, 22):
        dust(f, (X + 1.6, -1.2, 1.9), 20, 2.4, .22, "roof_red", f)
        dust(f, (X + 1.2, -1.8, .1), 14, 2.0, .18, "stone", f + 1)
    # 2: three tunas
    cat("smug+tie", 60, 80, [(60, G, C)], s=big, yaw=-6, arms=((60, 8),), nod=((60, 16),), tilt=beat(60, 80, 10, 0, 6), tail=beat(60, 80, 5, -16, 20))
    cat("angry+tie", 80, 120, [(80, G, C)], s=big, yaw=-6, arms=((80, 8),), fwd=((80, 20), (83, 96), (92, 20)), nod=((80, 16), (84, 6), (100, 18)), tail=beat(80, 120, 4, -20, 24))
    hold(build_boxes("Can", [((x, -.66, .22), (d[0], d[2], d[1]), m, b, None) for (x, y, z), d, m, b, _ in tuna(1.0)]), milo, "Arm.L", (0, 0, 0), (0, 0, 0), 60, 83)
    can = build_boxes("Drop_can", tuna(1.1))
    keyvec(can, "location", [(83, (X - .5, -3.7, 1.6), "QUAD"), (90, (X - 1.5, -4.6, 3.0), "QUAD"), (98, (X - 4.2, -4.0, 1.0), C)])
    keys(can, "rotation_euler", 1, [(83, 0, L), (98, -11, C)])
    show(can, 83, 98)
    dust(83, (X - .5, -3.6, 1.6), 9, 1.0, .12, "spark", 2)
    # 3: a box
    X = ALLEY
    P = (X + 1.1, -.5, 0)
    cat("stare+tie", 120, 146, [(120, P, C)], s=1.2, yaw=-20, nod=((120, 6), (134, 14)), arms=((120, 10),))
    cat("smug+tie", 146, 186, [(146, P, C)], s=1.2, yaw=-20, arms=((146, 10),), nod=((146, 14), (152, 4)), tilt=((160, 0), (168, 8)))
    q = random.Random(2)
    hold(build_boxes("Kibble", [((0, .36, .62), (.72, .20, .60), "red", .06, None), ((0, .46, .62), (.60, .10, .48), "white", .03, None)] + [((q.uniform(-.22, .22), .54, .62 + q.uniform(-.17, .17)), (.12, .11, .12), q.choice(("bread", "beard")), .03, None) for _ in range(16)]), dave, "Torso", (0, .10, .10), (0, 0, 0), 120, 148)
    box = [((0, -.62, .46), (1.5, .08, .92), "cardboard", .02, None), ((0, .62, .46), (1.5, .08, .92), "cardboard", .02, None)] + [((s * .72, 0, .46), (.08, 1.2, .92), "cardboard", .02, None) for s in (-1, 1)] + [((s * .98, 0, .84), (.50, 1.1, .05), "cardboard", .01, None) for s in (-1, 1)] + [((0, -.67, .30), (.9, .03, .10), "oak", .01, None), ((.0, -.67, .62), (.30, .03, .30), "red", .02, None)]
    bx = build_boxes("Box", box)
    keyvec(bx, "location", [(138, (X - .95, -3.0, 6.0), "QUAD"), (149, (X - .95, -3.0, 0), C)])
    show(bx, 138, 186)
    dust(149, (X - .95, -3.6, .1), 18, 1.8, .16, "cardboard", 1)
    cat("smug", 162, 186, [(162, (X - .60, -2.72, -.75), "BACK"), (169, (X - .60, -2.72, .36), C)], s=.38, yaw=-4, fur="orange", tilt=((169, 0), (178, 10)))
    # 4: the cup
    X = KITCHEN
    P = (X + 1.45, -.95, .05)
    cat("smug+desk+tie", 186, 206, [(186, P, C)], s=1.15, yaw=-14, arms=((186, 6),), nod=((186, 6),), tilt=beat(186, 206, 10, 0, 5))
    cat("stare+desk+tie", 206, 236, [(206, P, C)], s=1.15, yaw=-14, turn=((206, 0), (211, -18)), arms=((206, 0),), fwd=((206, 20), (213, 80)), roll=((212, 0), (231, -5)), nod=((206, 6),))
    cat("smug+desk+tie", 236, 252, [(236, P, C)], s=1.15, yaw=-14, turn=((236, -18),), arms=((236, 6),), fwd=((236, 76), (242, 10)), nod=((236, 6),), tilt=((236, 0), (243, 9)))
    cup = build_boxes("Cup", [((0, 0, .19), (.30, .30, .38), "white", .04, None), ((0, 0, .20), (.31, .31, .10), "red", .03, None), ((-.20, 0, .20), (.12, .08, .22), "white", .03, None), ((0, 0, .37), (.22, .22, .04), "beard", .01, None)])
    keyvec(cup, "location", [(186, (X + .62, -2.50, 1.07), C), (214, (X + .62, -2.50, 1.07), "SINE"), (221, (X + .42, -2.50, 1.07), C), (225, (X + .42, -2.50, 1.07), "SINE"), (230, (X - .06, -2.52, 1.07), "QUAD"), (236, (X - .16, -2.7, .10), C)])
    keys(cup, "rotation_euler", 1, [(186, 0, C), (228, 0, L), (236, -2.2, C)])
    show(cup, 186, 237)
    dust(236, (X - .16, -2.8, .1), 18, 1.4, .15, "white", 1)
    drops("beard", 12, 236, 0, (X - .16, -2.8, .1), (X - .1, -3.2, .03), (.10, .10, .06), (.8, .5, 0), .5, 1, 10)
    hold(build_boxes("Wrench", [((0, 0, .20), (.08, .07, .54), "metal", .02, None), ((-.08, 0, .52), (.08, .08, .20), "metal", .02, None), ((.08, 0, .52), (.08, .08, .20), "metal", .02, None)]), milo, "Arm.R", (0, -.68, .05), (0, 0, 0), 186, 233)
    dr = build_boxes("Drop_leak", [((0, 0, 0), (.09, .09, .15), "screen", .03, None)])
    keyvec(dr, "location", [z for f in range(186, 252, 8) for z in ((f, (X - 2.5, -.33, 1.7), "QUAD"), (f + 6, (X - 2.5, -.33, 1.2), C))])
    show(dr, 186, 252)
    # 5: grandma knows how
    X = MANSION
    P = (X + .95, -1.9, 0)
    cat("happy+tie", 252, 324, [(252, P, C)], s=.86, yaw=-16, arms=beat(252, 322, 9, 10, 26), nod=beat(252, 322, 6, 8, 15), tilt=beat(252, 322, 5, -13, -7), tail=beat(252, 322, 9, -20, 22))
    hearts(254, 324, X + .7, -2.7, 2.5, 7)
    hold(build_boxes("Shades", [((s * .135, .30, .28), (.22, .15, .05), "shadow", .02, None) for s in (-1, 1)] + [((0, .33, .28), (.12, .04, .05), "gold", .01, None)]), grandma, "Head", (0, 0, .0), (0, 0, 0), 290, 324)
    hold(build_boxes("Crown", [((0, .56, 0), (.50, .10, .50), "gold", .02, None)] + [((x, .67, z), (.10, .16, .10), "gold", .02, None) for x in (-.19, 0, .19) for z in (-.19, .19)]), grandma, "Head", (0, .02, 0), (0, 0, 0), 290, 324)
    dust(290, (X - .85, -3.1, 2.0), 14, 1.2, .10, "gold", 1)
    drops("gold", 22, 292, 1, (X - 2.2, 1.0, 5.5), (X - .6, -2.4, .05), (.20, .06, .20), (2.0, 1.2, 0), .4, 3, 18, 292, 324)
    # 6: the dog
    X = STOP
    for k, (x, y, fur, s) in enumerate(((.20, .9, "orange", .78), (1.45, .7, "boss", 1.0), (2.65, .3, "cream", .66))):
        tie = "+tie" if fur == "boss" else ""
        a = -28 - 6 * k
        cat("smug" + tie, 324, 342, [(324, (X + x, y, .0), C)], s=s, yaw=4, fur=fur, tail=beat(324, 342, 6, -10, 14))
        cat("stare" + tie, 342, 366, [(342, (X + x, y, .0), C)], s=s, yaw=4, turn=((342 + k, 0), (346 + k, a)), fur=fur, tail=((342, 0),))
        cat("smug" + tie, 366, 384, [(366, (X + x, y, .0), C)], s=s, yaw=4, turn=((366, a), (371 + k, 0)), fur=fur, tail=beat(366, 384, 6, -10, 14))
    dog = [((0, .10, .34), (.40, .70, .36), "bread", .09, None), ((0, -.34, .62), (.48, .42, .44), "bread", .10, None), ((0, -.58, .54), (.24, .16, .20), "wool2", .04, None), ((0, -.67, .60), (.12, .05, .09), "shadow", .02, None), ((0, -.60, .41), (.12, .10, .10), "petalr", .02, None), ((0, .50, .56), (.12, .14, .36), "bread", .04, None), ((0, -.20, .46), (.42, .10, .30), "red", .03, None)]
    dog += [((s * .27, -.30, .62), (.10, .26, .34), "beard", .03, None) for s in (-1, 1)] + [((s * .12, -.56, .70), (.08, .05, .11), "shadow", .01, None) for s in (-1, 1)] + [((s * .13, y, .10), (.14, .16, .22), "wool2", .03, None) for s in (-1, 1) for y in (-.14, .34)]
    d = build_boxes("Dog", dog)
    keyvec(d, "location", [(324 + k * 3, (X - .28, -3.3, (0, .10)[k % 2] if k < 8 else 0), "SINE") for k in range(20)])
    keys(d, "rotation_euler", 2, [(324, .1, "SINE"), (362, .1, "SINE"), (367, -.5, "SINE"), (374, .1, C)])
    d.scale = (1.15, 1.15, 1.15)
    show(d, 324, 384)
    dust(353, (X - 1.0, -3.0, .1), 26, 1.8, .22, "wool2", 1)
    ph = build_boxes("Drop_phone", [((0, 0, 0), (.18, .05, .32), "shadow", .02, None), ((0, -.03, 0), (.15, .02, .27), "screen", .005, None)])
    keyvec(ph, "location", [(355, (X - 1.1, -3.1, 4.2), "QUAD"), (366, (X - 1.1, -3.1, .05), C)])
    keys(ph, "rotation_euler", 0, [(355, 4, L), (366, -1.5, C)])
    show(ph, 355, 384)
    # 7: the laser
    X = COURT
    laser = lambda *sp: hold(build_boxes("Laser", [((0, 0, .16), (.10, .10, .40), "metalb", .02, None), ((0, 0, .38), (.08, .08, .06), "litred", .01, None), ((0, -.06, .14), (.05, .04, .08), "litred", .01, None)]), milo, "Arm.L", (0, -.68, .02), (math.radians(90), 0, 0), *sp)
    laser((384, 450), (450, 558))
    path = [(396, (X + .5, -3.6, .06)), (402, (X + 1.2, -3.4, .06)), (410, (X - .1, -4.0, .06)), (418, (X + 1.7, -3.2, .06)), (426, (X - .0, -3.9, .06)), (434, (X + 1.9, -3.5, .06)), (442, (X + .2, -4.0, .06)), (450, (X + 1.8, -3.4, .06))]
    red_dot(path, 396, 450, .30)
    look = [(f, max(-26, min(26, (p[0] - X - 1.0) * 26))) for f, p in path]
    P = (X + 1.15, -.4, 0)
    cat("smug+tie", 384, 398, [(384, P, C)], s=1.2, yaw=-12)
    cat("big+tie", 398, 450, [(398, P, C)] + [(418 + k * 4, (P[0], P[1], (0, .34)[k % 2]), "SINE") for k in range(9)], s=1.2, yaw=-6, turn=look, nod=((398, 0), (402, 18)), roll=beat(404, 416, 3, -4, 4) + ((418, 0),), arms=((398, 8),), fwd=((398, 0), (418, 10), *beat(420, 448, 4, 30, 110)), tail=beat(398, 450, 3, -20, 26))
    for k, (x, y, fur) in enumerate(((-.9, 2.6, "orange"), (3.0, 2.0, "cream"))):
        cat("big", 408, 450, [(408 + j * 4, (X + x * (1 - j * .03), y - .12 * j, (0, .4)[(j + k) % 2]), "SINE") for j in range(11)], s=.85, yaw=0, turn=look[2:], nod=((408, 16),), fwd=beat(408, 448, 4, 30, 110), fur=fur, tail=beat(408, 450, 3, -20, 26))
    # 8 + 9: in charge, until the battery dies
    X = POOL
    ch = [((0, -.30, .30), (.95, 1.7, .12), "kidtop", .04, None), ((0, .60, .85), (.95, .16, 1.2), "kidtop", .04, None)] + [((s * .40, y, .13), (.10, .10, .26), "oak", .02, None) for s in (-1, 1) for y in (-1.0, .4)] + [((k * .22, .50, .85), (.08, .06, 1.1), "white", .01, None) for k in (-1, 0, 1)]
    lounge = build_boxes("Lounge", ch)
    lounge.location = (X - .95, -2.85, 0)
    show(lounge, 450, 558)
    hold(build_boxes("Crown", [((0, .60, 0), (.54, .10, .54), "gold", .02, None)] + [((x, .72, z), (.10, .18, .10), "gold", .02, None) for x in (-.21, 0, .21) for z in (-.21, .21)]), milo, "Head", (0, .02, 0), (0, 0, 0), 450, 558)
    hold(build_boxes("Drink", [((0, 0, .14), (.20, .20, .32), "carrot", .03, None), ((.05, 0, .36), (.04, .04, .24), "white", .005, None), ((-.06, 0, .34), (.16, .16, .05), "red", .02, None)]), milo, "Arm.R", (0, -.70, .10), (math.radians(80), 0, 0), 450, 558)
    way = [(450 + 6 * k, .75 * (-1) ** k) for k in range(10)]                                 # the dot goes left and right, and so does everybody
    red_dot([(f, (X + 1.15 + q * 1.1, -3.4, .06)) for f, q in way], 450, 504, .30)
    for k, (x, y, fur, s) in enumerate(((1.45, -.6, "boss", 1.05), (.10, .9, "orange", .74), (2.75, .8, "cream", .74))):
        cat("big" + ("+tie" if fur == "boss" else ""), 450, 504, [z for f, q in way for z in ((f, (X + x + q * .35, y, 0), "SINE"), (f + 3, (X + x, y, .36), "SINE"))], s=s, yaw=0, turn=[(f, q * 24) for f, q in way], roll=[(f, q * 12) for f, q in way], nod=((450, 14),), fwd=beat(450, 504, 6, 96, 60), fwdr=beat(450, 504, 6, 60, 96), fur=fur, tail=beat(450, 504, 3, -20, 26))
    dot = red_dot([(504, (X + .95, -3.0, .06))], 504, 518, .30)
    grow(dot, [(504, 1, L), (508, .3, L), (510, 1, L), (513, .2, L), (515, .8, L), (518, .01, C)])
    for k, (x, y, fur, s) in enumerate(((1.45, -.6, "boss", 1.05), (.10, .9, "orange", .74), (2.75, .8, "cream", .74))):
        tie = "+tie" if fur == "boss" else ""
        cat("big" + tie, 504, 520, [(504, (X + x, y, 0), C)], s=s, yaw=0, nod=((504, 22),), turn=((504, (-10, 24, -28)[k]),), fur=fur, tail=beat(504, 520, 3, -20, 26))
        cat("stare" + tie, 520, 538, [(520, (X + x, y, 0), C)], s=s, yaw=0, nod=((520, 22), (527 + 2 * k, 4)), turn=((520, (-10, 24, -28)[k]), (527 + 2 * k, (-20, -6, -30)[k])), fur=fur, tail=((520, 0),))
        cat("angry" + tie, 538, 558, [(538, (X + x, y, 0), C)], s=s, yaw=0, nod=((538, 4), (556, 12)), turn=((538, (-20, -6, -30)[k]),), fur=fur, tail=((538, 0),))
    # 10 + 11: the small print
    X = BANK
    P = (X + 1.40, -.75, .10)
    cat("smug+desk+tie+glasses", 558, 612, [(558, P, C)], s=1.2, yaw=-14, turn=((558, -10),), nod=((558, 4), (572, 10)), arms=((558, 4),), fwdr=((558, 10), (566, 84)), fwd=((558, 10),), tail=beat(558, 612, 8, -14, 18))
    text = [((0, -.02, .50 - k * .13), (1.0 - (k % 3) * .16, .02, .05), "shadow", .002, None) for k in range(10)] + [((0, -.25 - k * .20, -.80), (1.0 - (k % 3) * .16, .07, .02), "shadow", .002, None) for k in range(7)]
    roll = build_boxes("Lease", [((0, 0, 0), (1.35, .03, 1.62), "white", .01, None), ((0, -.86, -.82), (1.35, 1.72, .03), "white", .01, None), ((0, -.02, .66), (.8, .02, .10), "red", .002, None)] + text)
    keyvec(roll, "location", [(566, (X + .95, -3.05, .86), C)])
    keys(roll, "scale", 2, [(566, .04, "BACK"), (574, 1.0, C)])
    keys(roll, "scale", 1, [(566, .02, C), (574, .02, "QUAD"), (590, 1.0, C)])
    show(roll, 566, 612)
    rl = build_boxes("Lease_roll", [((0, 0, 0), (1.42, .22, .22), "white", .08, None)])
    keyvec(rl, "location", [(566, (X + .95, -3.1, 1.6), "SINE"), (574, (X + .95, -3.1, .13), "QUAD"), (590, (X + .95, -4.85, .13), C)])
    show(rl, 566, 612)
    cat("smug+desk+tie+glasses", 612, 678, [(612, P, C)], s=1.2, yaw=-14, turn=((612, -10),), nod=((612, 8),), arms=((612, 4),), fwdr=((612, 20), (634, 20), (640, 140), (644, 66), (652, 66), (660, 20)), tail=beat(612, 678, 8, -14, 18))
    page = build_boxes("Page", [((0, 0, 0), (1.35, .04, 1.35), "white", .02, None), ((0, -.03, .52), (.9, .02, .10), "shadow", .002, None)] + [((0, -.03, .34 - k * .13), (1.05 - (k % 2) * .2, .02, .05), "steam", .002, None) for k in range(7)] + [((s * .30, .06, -.86), (.10, .10, .5), "gold", .02, None) for s in (-1, 1)])
    page.location = (X + .85, -3.05, 1.12)
    show(page, 612, 678)
    st = build_boxes("Stamp", sign("PET", 0, 0, 0, .105, "red") + [((0, 0, s * .38), (1.28, .05, .06), "red", .005, None) for s in (-1, 1)] + [((s * .62, 0, 0), (.06, .05, .80), "red", .005, None) for s in (-1, 1)])
    st.location = (X + .85, -3.12, 1.06)
    keys(st, "rotation_euler", 1, [(612, .12, C)])
    grow(st, [(642, 2.2, "QUART"), (645, 1.0, C)])
    show(st, 642, 678)
    dust(645, (X + .85, -3.3, 1.1), 12, 1.1, .10, "red", 1)
    # 12: the pet
    X = YARD
    cat("happy+tie", 678, 714, [(678, (X + .55, 1.6, 0), C)], s=1.75, yaw=-10, fwd=[(678, 95)] + [z for f in (686, 695, 704) for z in ((f, 92), (f + 3, 74), (f + 7, 92))], arms=((678, 0),), fwdr=((678, 8),), nod=beat(678, 714, 9, 10, 16), tilt=((678, 5),))
    cat("smug+tie", 714, 728, [(714, G, C)], s=big, yaw=-6, arms=((714, 0),), fwd=((714, 40), (727, 70)), fwdr=((714, 20), (727, 80)), nod=((714, 14), (726, 4)))
    cat("angry+tie", 728, SHORT, [(728, G, C)], s=big, yaw=-6, arms=((728, 0),), fwd=((728, 70),), fwdr=((728, 80), (743, 150)), nod=((728, 4), (743, -6)))
    hold(build_boxes("Collar", [((0, .02, 0), (.60, .12, .60), "red", .04, None), ((0, -.09, .33), (.17, .17, .10), "gold", .04, None), ((0, -.12, .385), (.05, .05, .02), "shadow", .003, None)]), milo, "Head", (0, 0, 0), (0, 0, 0), 678, SHORT)
    hearts(680, 712, X + .6, -1.8, 4.6, 7)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, boss, mayor = (cast[n] for n in ("milo", "boss", "mayor"))
    # --- the rent
    X = BLOCK
    P = (X + 1.42, 1.0, 0)
    for a, b, m in ((744, 768, "smug"), (768, 777, "stare"), (777, 790, "smug"), (790, 799, "stare"), (799, 840, "smug")):
        cat(m + "+tie", a, b, [(a, P, C)], s=1.32, yaw=-10, turn=((a, -14),), nod=((a, 13),), tilt=((a, 0), (min(a + 8, b - 1), 4 if m == "smug" else 0)), fwd=((a, 0),) if m == "stare" or a == 744 else ((a, 0), (a + 4, 90), (a + 10, 0)), tail=beat(a, b, 6, -14, 18))
    for k in range(12):
        c = build_boxes("Rent_can", tuna(1.5))
        f = 744 if k < 3 else 778 + (k - 3) * 2 if k < 6 else 800 + (k - 6) * 2
        c.location = (X - 1.95 + (k % 4) * .50, .34, 3.66 - (k // 4) * .40)
        if k > 2:
            grow(c, [(f, .1, "BACK"), (f + 5, 1, C)])
        show(c, f, 840)
    # --- the inspection
    X = BEDROOM
    bl = build_boxes("Blanket", [((0, 0, .66), (1.96, 1.75, .44), "kidtop", .14, None), ((0, .80, .84), (1.90, .30, .16), "white", .06, None)] + [((-.6 + (k % 3) * .6, -.45 + (k // 3) * .55, .885), (.22, .22, .02), "white", .004, None) for k in range(6)])
    bl.location = (X - .95, -3.45, 0)
    show(bl, 840, 936)
    P = (X + 1.45, -1.7, .0)
    poke = [z for f in (864, 876, 888) for z in ((f - 6, 50), (f, 88), (f + 5, 50))]
    cat("stare+tie", 840, 900, [(840, P, C)], s=1.25, yaw=-6, turn=((840, -26),), nod=((840, 12),), arms=((840, 12), (854, 40), *poke), armr=((840, 8),), fwd=((840, 0), (854, 34)), tail=beat(840, 900, 8, -14, 18))
    cat("smug+tie", 900, 936, [(900, P, C)], s=1.25, yaw=-6, turn=((900, -26), (906, -10)), nod=((900, 12), (906, 4)), arms=((900, 50), (908, 90)), armr=((900, 8),), fwd=((900, 34), (908, 40)))
    zzz(840, 866, X - .7, -2.5, 2.3, .55)
    # --- no closed doors
    X = BATH
    door = build_boxes("Door", [((1.36, 0, 2.1), (2.72, .14, 4.1), "cream", .04, None), ((1.36, -.08, 3.0), (1.9, .06, 1.4), "white", .03, None), ((1.36, -.08, 1.2), (1.9, .06, 1.6), "white", .03, None), ((2.45, -.14, 2.0), (.18, .16, .18), "gold", .05, None)])
    door.location = (X - .20, .62, 0)
    keys(door, "rotation_euler", 2, [(936, 0, C), (946, 0, "SINE"), (948, .04, "SINE"), (950, 0, "SINE"), (954, .04, "SINE"), (956, 0, C), (958, 0, "BACK"), (963, 1.75, C)])
    show(door, 936, 1032)
    dust(960, (X + 1.1, .2, .3), 24, 2.2, .20, "white", 1)
    cat("stare+tie", 958, 992, [(958, (X + 1.2, 2.6, 0), "BACK"), (965, (X + 1.15, .7, 0), C)], s=1.12, yaw=-8, turn=((958, 0), (972, -14)), nod=((958, 6),))
    cat("smug+tie", 992, 1032, [(992, (X + 1.15, .7, 0), "SINE"), (1004, (X + 1.25, -.5, 0), C)], s=1.12, yaw=-8, turn=((992, -14),), nod=((992, 6),), tilt=((992, 0), (1006, 8)))
    for k, (x, fur) in enumerate(((.35, "orange"), (2.2, "cream"))):
        cat("stare", 976 + k * 6, 1032, [(976 + k * 6, (X + 1.2, 2.2, 0), "SINE"), (990 + k * 6, (X + x, -1.5 - .1 * k, 0), C)], s=.58, yaw=-6, turn=((976, -10),), nod=((976, -6),), fur=fur)
    hold(build_boxes("Toothbrush", [((0, 0, .20), (.06, .06, .54), "kidtop", .01, None), ((0, .05, .44), (.08, .10, .14), "white", .02, None)]), milo, "Arm.R", (0, -.68, .02), (0, 0, 0), 936, 1032)
    hold(build_boxes("Shower_cap", [((0, .50, 0), (.68, .24, .68), "petalr", .10, None), ((0, .38, 0), (.72, .08, .72), "white", .03, None)]), milo, "Head", (0, 0, 0), (0, 0, 0), 936, 1032)
    hold(build_boxes("Toothfoam", [((x, .10 + y, .30), (.13, .11, .10), "wool2", .04, None) for x, y in ((-.10, -.03), (.02, -.06), (.12, -.02))]), milo, "Head", (0, -.02, 0), (0, 0, 0), 936, 1032)
    # --- the chair
    X = LOFT
    chair = build_boxes("Chair", [((0, 0, .32), (1.5, 1.2, .50), "red", .12, None), ((0, .62, 1.0), (1.5, .34, 1.9), "red", .14, None)] + [((s * .78, -.02, .62), (.30, 1.25, .70), "red", .10, None) for s in (-1, 1)] + [((s * .78, -.66, .92), (.32, .10, .12), "gold", .03, None) for s in (-1, 1)] + [((s * .60, y, .06), (.16, .16, .14), "gold", .03, None) for s in (-1, 1) for y in (-.45, .5)] + [((0, .45, 1.98), (.5, .30, .22), "gold", .05, None)])
    chair.location = (X - 1.0, -2.45, 0)
    show(chair, 1032, 1080)
    c2 = bpy.data.objects.new("Chair2", chair.data)
    bpy.context.scene.collection.objects.link(c2)
    c2.location, c2.scale = (X + 2.4, -.35, 0), (1.05, 1.05, 1.05)
    show(c2, 1080, 1134)
    cat("stare+tie", 1032, 1064, [(1032, (X + 5.0, -.8, 0), C), (1040, (X + 5.0, -.8, 0), "SINE"), (1052, (X + 1.35, -.8, 0), C)], s=1.25, yaw=-20, nod=((1032, 6),))
    cat("angry+tie", 1064, 1080, [(1064, (X + 1.35, -.8, 0), C)], s=1.25, yaw=-20, nod=((1064, 6), (1078, 14)), arms=((1064, 8),), fwdr=((1064, 0), (1078, 130)))
    cat("happy+tie", 1080, 1134, [(1080, (X + 1.25, -1.35, 0), C)], s=1.15, yaw=-46, arms=((1080, 4),), fwd=beat(1080, 1134, 4, 60, 116), fwdr=beat(1080, 1134, 4, 116, 60), nod=((1080, 4),), tail=beat(1080, 1134, 5, -20, 24))
    rope = build_boxes("Rope", [((0, 0, .07), (1.7, 1.5, .14), "lilac", .05, None)] + [((0, .02, .26 + k * .115), (.90, .66, .10), "cardboard" if k % 2 else "noodle", .04, None) for k in range(9)])
    rope.location = (X - .55, -2.9, 0)
    show(rope, 1080, 1134)
    hold(build_boxes("Toy", [((0, .52, 0), (.62, .10, .62), "lilac", .04, None), ((.36, .52, .10), (.40, .05, .05), "metal", .01, None), ((.54, .34, .10), (.02, .34, .02), "white", .002, None), ((.54, .12, .10), (.16, .16, .16), "red", .05, None)]), boss, "Head", (0, .02, 0), (0, 0, 0), 1080, 1134)
    drops(("noodle", "cardboard"), 40, 1084, 1, (X + .05, -3.2, 1.1), (X + .2, -3.8, .04), (.12, .05, .05), (1.3, .5, 0), .5, 3, 14, 1084, 1134)
    # --- bath time
    X = SQUARE
    P = (X + 1.25, -.2, .25)
    cat("angry+foam", 1134, 1172, [(1134, P, C)], s=1.35, yaw=-12, turn=((1134, -16),), nod=((1134, 10),), arms=((1134, 10),), tilt=beat(1134, 1172, 3, -1, 1))
    cat("yell+foam", 1172, 1184, [(1172, P, "SINE"), (1178, (P[0], P[1], .8), C)], s=1.35, yaw=-12, turn=((1172, -16),), nod=((1172, 10), (1176, -10)), arms=((1172, 10), (1176, 120)))
    tub = build_boxes("Tub", [((0, -1.55, .62), (3.0, .22, 1.24), "white", .09, None), ((0, .95, .62), (3.0, .22, 1.24), "white", .09, None)] + [((s * 1.45, -.3, .62), (.22, 2.6, 1.24), "white", .09, None) for s in (-1, 1)] + [((0, -.3, 1.02), (2.8, 2.4, .10), "screen", .02, None), ((0, -1.68, .62), (3.02, .05, .16), "kidtop", .02, None)] + [((random.Random(k).uniform(-1.3, 1.3), random.Random(k + 50).uniform(-1.5, -.7), 1.16), (.42, .42, .34), "wool2", .13, None) for k in range(16)])
    tub.location = (X + 1.30, -.5, 0)
    show(tub, 1134, 1184)
    drops(("screen", "wool2"), 60, 1172, 0, (X + 1.2, -1.2, 1.6), (X + .4, -3.2, .1), (.22, .22, .22), (3.4, 1.6, 0), 2.0, 3, 16, 1172, 1184)
    hold(build_boxes("Brush", [((0, 0, .30), (.09, .09, .80), "oak", .02, None), ((0, .06, .66), (.26, .20, .26), "white", .04, None)]), mayor, "Arm.L", (0, -.68, .02), (0, 0, 0), 1134, 1172)
    top = [((0, .47, 0), (.74, .06, .74), "shadow", .02, None), ((0, .70, 0), (.48, .44, .48), "shadow", .04, None), ((0, .54, 0), (.50, .10, .50), "gold", .02, None)]
    hold(build_boxes("Top_hat", top), mayor, "Head", (0, 0, 0), (0, 0, 0), 1134, 1184)
    P = (X + 1.25, .3, .55)
    cat("smug+hat+tie", 1184, 1236, [(1184, P, C)], s=1.3, yaw=-10, turn=((1184, -8),), nod=((1184, 6),), arms=((1184, 10),), armr=((1184, 40), *beat(1190, 1230, 6, 110, 140)), tilt=((1184, 0), (1200, 5)))
    st = build_boxes("Podium", [((0, 0, .27), (3.2, 3.2, .54), "stone", .05, None), ((0, -1.62, .27), (2.4, .06, .30), "red", .02, None)])
    st.location = (X + 1.30, -.2, 0)
    show(st, 1184, 1236)
    confetti(46, 1184, 1236, X + .4, -2.4, 5.8, 2.4)
    hold(build_boxes("Wet_head", [((x, .50, z), (.28, .20, .28), "wool2", .08, None) for x in (-.18, .02, .20) for z in (-.16, .14)]), mayor, "Head", (0, 0, 0), (0, 0, 0), 1184, 1236)
    # --- the vacuum
    X = AVENUE
    disk = [((x, y - .0, z), d, m, b, None) for (x, y, z), d, m, b in (((0, 0, .34), (2.6, 1.5, .50), "white", .10), ((0, 0, .34), (2.1, 2.1, .50), "white", .10), ((0, 0, .34), (1.5, 2.6, .50), "white", .10), ((0, 0, .62), (1.4, 1.4, .10), "metalb", .03), ((0, 0, .16), (2.4, 2.0, .16), "metalb", .04), ((0, -1.30, .36), (.8, .08, .16), "metalb", .02))]
    disk += [((s * .26, -1.345, .37), (.16, .04, .10), "litred", .01, None) for s in (-1, 1)] + [((.55, 0, .69), (.18, .18, .05), "litgreen", .02, None)]
    v = build_boxes("Vacuum", disk)
    v.scale = (1.25, 1.25, 1.25)
    xs = [(1284, 1.4), (1296, -3.6), (1300, -4.6), (1313, 1.6), (1317, 1.25), (1338, 1.25)]
    keyvec(v, "location", [(1236, (X - 1.6, 3.6, 0), "SINE"), (1262, (X + .6, 1.0, 0), C)] + [(f, (X + x, -.6, 0), "SINE") for f, x in xs])
    keys(v, "rotation_euler", 2, [(1236, 0, L), (1262, 3.1, C), (1284, 0, C)])
    show(v, 1236, 1338)
    P = (X + 1.7, 2.6, 0)
    cat("stare+tie", 1236, 1258, [(1236, P, C)], s=1.35, yaw=-10, turn=((1236, -30), (1257, -6)), nod=((1236, 10), (1257, 26)))
    cat("smug+tie", 1258, 1284, [(1258, P, "QUAD"), (1266, (X + 1.2, 1.8, 2.2), "QUAD"), (1273, (X + .6, 1.1, .82), C)], s=1.35, yaw=-10, nod=((1258, 26), (1268, 0)), arms=((1258, 8), (1266, 100), (1274, 8)))
    cat("smug+tie+shades", 1284, 1338, [(f, (X + x, -.5, .80), "SINE") for f, x in xs], s=1.15, yaw=0, tilt=((1284, 8), (1297, 0), (1306, -8), (1318, 0)), roll=((1284, 6), (1298, 0), (1306, -6), (1319, 0)), arms=((1284, 12),), nod=((1284, 6),))
    for f in range(1286, 1332, 7):
        x = [a for a in xs if a[0] <= f][-1][1]
        dust(f, (X + x, -1.6, .1), 7, 1.4, .14, "wool2", f)
    # --- the deposit
    X = BANK
    P = (X + 1.40, -.75, .10)
    cat("smug+desk+tie+glasses", 1338, 1364, [(1338, P, C)], s=1.2, yaw=-14, turn=((1338, -10),), nod=((1338, 6),), arms=((1338, 6),))
    cat("stare+desk+tie+glasses", 1364, 1384, [(1364, P, C)], s=1.2, yaw=-14, turn=((1364, -4),), nod=((1364, 6), (1368, 20), (1371, 4), (1375, 22), (1378, 2), (1383, -12)), lean=((1364, 0), (1368, 8), (1371, 0), (1375, 8), (1378, 0)), arms=((1364, 10),))
    cat("yell+desk+tie+glasses", 1384, 1394, [(1384, P, C)], s=1.2, yaw=-14, turn=((1384, -4),), nod=((1384, -10), (1387, 22)), arms=((1384, 30),))
    cat("smug+desk+tie+glasses", 1394, 1440, [(1394, P, C)], s=1.2, yaw=-14, turn=((1394, -10),), nod=((1394, 14), (1400, 4)), tilt=((1394, 0), (1404, 8)), arms=((1394, 6),))
    q = random.Random(6)
    hb = build_boxes("Hairball", [((q.uniform(-.22, .22), q.uniform(-.2, .2), q.uniform(-.18, .2)), (q.uniform(.22, .5), q.uniform(.2, .46), q.uniform(.18, .4)), q.choice(("catg", "catd", "catg")), .07, None) for _ in range(26)] + [((.16, -.38, .04), (.22, .06, .22), "gold", .05, None)])
    keyvec(hb, "location", [(1386, (X + 1.1, -2.0, 2.1), "QUAD"), (1392, (X + .75, -2.75, 1.42), C)])
    grow(hb, [(1386, .3, L), (1392, 1.0, C)])
    keys(hb, "rotation_euler", 1, [(1386, -2, L), (1392, 0, C)])
    show(hb, 1386, 1440)
    dust(1392, (X + .75, -3.0, 1.2), 22, 1.5, .13, "catg", 2)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (YARD, ALLEY, KITCHEN, MANSION, STOP, COURT, POOL, BLOCK, BEDROOM, BATH, LOFT, SQUARE, AVENUE, BANK)]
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
    S(0, YARD, -8.7, 2.0, .3, -2.4, 2.60, fs=10, shake=((4, 14, .18), (22, 32, .18))),
    S(60, YARD, -8.5, 2.0, .4, -2.4, 2.55, fs=10, shake=((83, 90, .12),)),
    S(120, ALLEY, -8.3, 2.0, .3, -2.4, 2.20, fs=10, focus="dave", who=("dave",), shake=((149, 157, .14),)),
    S(186, KITCHEN, -8.2, 2.0, .4, -2.4, 2.10, fs=10, shake=((236, 243, .10),)),
    S(252, MANSION, -8.2, 2.0, .4, -2.4, 2.25, fs=10, focus="grandma", who=("grandma",)),
    S(324, STOP, -8.4, 2.0, .4, -2.4, 2.15, fs=10, focus=(STOP - .5, -3.0, 1.2), who=("jax@324-352",), shake=((353, 361, .14),)),
    S(384, COURT, -8.3, 2.0, .4, -2.4, 2.10, fs=10),
    S(450, POOL, -8.3, 2.1, .3, -2.4, 1.95, fs=10),
    S(504, POOL, -8.3, 2.1, .5, -2.4, 1.95, fs=10),
    S(558, BANK, -8.3, 2.0, .3, -2.4, 2.15, fs=10),
    S(612, BANK, -8.2, 2.0, .4, -2.4, 2.10, fs=10, shake=((644, 651, .12),)),
    S(678, YARD, -8.6, 2.0, -.1, -2.4, 2.58, fs=10),
    # the extra scenes of the TikTok version
    S(744, BLOCK, -8.5, 2.0, .4, -2.4, 2.35, fs=10),
    S(840, BEDROOM, -8.3, 2.1, .4, -2.4, 2.15, fs=10),
    S(936, BATH, -8.3, 2.0, .4, -2.4, 2.20, fs=10, shake=((960, 968, .14),)),
    S(1032, LOFT, -8.3, 2.0, .4, -2.4, 2.15, fs=10, focus="boss", who=("boss",)),
    S(1134, SQUARE, -8.5, 2.0, .4, -2.4, 2.35, fs=10, focus="mayor", who=("mayor",), shake=((1172, 1184, .12),)),
    S(1236, AVENUE, -8.5, 2.0, .4, -2.4, 2.30, fs=10, shake=((1273, 1280, .12),)),
    S(1338, BANK, -8.3, 2.0, .4, -2.4, 2.15, fs=10, shake=((1392, 1399, .10),)),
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
    mp4_settings(sc, out / "in_this_town_cat_landlord.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_cat_landlord_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_cat_landlord.blend"))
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
