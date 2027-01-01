"""In This Town: "The pigeons are the cops" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, ten places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with seven more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_pigeon_cops.py -- --version tiktok --out renders
    blender -b -P in_this_town_pigeon_cops.py -- --version shorts --out renders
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
    00.00-02.30  In this town, the pigeons are the cops.
    02.55-04.80  And I just dropped a french fry.
    05.05-07.55  Dave honked at one. He got six months on the wire.
    07.80-11.55  * If you park wrong, you get a ticket. They don't use paper.
    11.80-14.30  Jax tried to bribe them. With gluten-free bread.
    14.55-18.55  * My boss got pulled over. For walking without bobbing his head.
    18.80-21.30  Grandma feeds them every morning. Nobody messes with Grandma.
    21.55-25.30  * The cat's in witness protection. He's a dog now.
    25.55-28.30  I tried to blend in. Then somebody dropped a bagel.
    28.55-32.05  * So I called nine-one-one. They said, "Coo."
    32.30-36.55  * I made a run for it. So they sent the helicopter.
    36.80-40.80  * My cellmate was a chicken. He crossed the road.
    41.05-43.30  They took me to court. The judge was a goose.
    43.55-47.55  * My lawyer was a seagull. He ate the evidence.
    47.80-50.05  He asked how I plead. I said, "Honk?"
    50.30-52.30  Apparently, that's the worst word in goose.
    52.55-54.05  He gave me life. On the wire.
    54.30-57.05  Then the doors opened. It was Grandma. "He's with me."
    57.30-59.80  So I walked free. And dropped a french fry.

VOICEOVER, SHORTS
    00.00-02.30  In this town, the pigeons are the cops.
    02.55-04.80  And I just dropped a french fry.
    05.05-07.55  Dave honked at one. He got six months on the wire.
    07.80-10.30  Jax tried to bribe them. With gluten-free bread.
    10.55-13.05  Grandma feeds them every morning. Nobody messes with Grandma.
    13.30-16.05  I tried to blend in. Then somebody dropped a bagel.
    16.30-18.55  They took me to court. The judge was a goose.
    18.80-21.05  He asked how I plead. I said, "Honk?"
    21.30-23.30  Apparently, that's the worst word in goose.
    23.55-25.05  He gave me life. On the wire.
    25.30-28.05  Then the doors opened. It was Grandma. "He's with me."
    28.30-30.80  So I walked free. And dropped a french fry.
  The shadow in the last frame lands in the first one.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 186), (744, 840), (186, 252), (840, 942), (252, 318), (942, 1038), (318, 390), (1038, 1338), (390, 450), (1338, 1440), (450, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_pigeon_cops.py", description="Build and render the short.")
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
    for name, c in (("copblue", "2f55a4"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
PIER, WIRES, BAKERY, COURT, CELL = 200, 280, 360, 440, 520
PARK, SUBWAY = 800, 1000
LOT, CROSS, FISH, BRIDGE, ROOFS = 1200, 1400, 1600, 1800, 2200


def disc(x, y, z, w, d, mat, bev=.02):
    """A round plate that faces the camera."""
    return [((x, y, z), (w, d, w * .56), mat, bev, None), ((x, y, z), (w * .80, d * .995, w * .82), mat, bev, None), ((x, y, z), (w * .54, d * .99, w), mat, bev, None)]


def sign(text, x, y, z, px=.1, mat="white"):
    """Pixel letters that face the camera; x, y, z = their middle."""
    x0 = -(len(text) * 4 - 1) / 2
    return [((x + (x0 + n * 4 + i + .5) * px, y, z + (2 - j) * px), (px * 1.02, .05, px * 1.02), mat, .002, None) for n, ch in enumerate(text) for j, row in enumerate(FONT[ch]) for i, on in enumerate(row) if on == "1"]


def tree(p, x, y, r, leaf="leaves", s=1.0):
    p += [((x, y, 1.2 * s), (.5 * s, .5 * s, 2.4 * s), "log", .02, None)] + [((x + i * .9 * s, y + j * .9 * s, (2.9 + k * .9) * s), (.92 * s, .92 * s, .92 * s), leaf, .05, None) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1, 2) if r.random() < (.95, .95, .45)[k]]


def awning(x, y, z, w, a, b, n=8, d=1.1):
    return [((x - w / 2 + (k + .5) * w / n, y, z), (w / n, d, .14), a if k % 2 else b, .03, None) for k in range(n)] + [((x - w / 2 + (k + .5) * w / n, y - d / 2, z - .16), (w / n, .08, .30), a if k % 2 else b, .03, None) for k in range(n)]


def shops(X, y, n=3):
    """A row of little shops behind a pavement."""
    b = [((X, y - 1.4, .08), (n * 9.6, 3.0, .16), "concrete", .02, None)]
    for k in range(-n, n + 1):
        x, m, a = X + k * 4.6, ("creamstone", "bluestone", "rose", "brickred")[k % 4], ("roof_green", "yellow", "lilac", "red", "kidtop")[k % 5]
        b += [((x, y + 1.6, 2.9), (4.5, 3, 5.8), m, .03, None), ((x - .7, y + .06, 1.45), (2.4, .1, 1.7), "glass", .02, "fit"), ((x + 1.45, y + .06, 1.2), (1.0, .1, 2.2), a, .03, None), ((x, y - .3, 2.75), (4.2, .9, .16), a, .04, None), ((x, y - .72, 2.6), (4.2, .08, .34), "white", .03, None)]
        b += [((x + q, y + .06, 4.4), (1.1, .1, 1.3), "glass", .02, "fit") for q in (-1.2, 1.2)]
    return b


def car_boxes(m):
    """A little car seen from the front; origin on the ground in the middle."""
    b = [((0, 0, .62), (1.9, 3.4, .60), m, .10, None), ((0, .35, 1.18), (1.62, 1.9, .62), m, .12, None), ((0, -.62, 1.18), (1.42, .10, .46), "glassd", .04, None), ((0, -1.72, .60), (1.0, .08, .22), "metalb", .02, None), ((0, -1.72, .34), (1.9, .16, .18), "metal", .04, None)]
    return b + [((q * .72, -1.72, .68), (.34, .08, .26), "headlight", .04, None) for q in (-1, 1)] + [((q * .86, y, .32), (.30, .70, .64), "black", .12, None) for q in (-1, 1) for y in (-1.0, 1.1)]


def build_skyline():
    b = []
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 20, "bluestone"), (-18, 4, 9, 7, 27, "stone"), (-8, 0, 8, 7, 18, "brickred"), (1, 5, 9, 7, 31, "creamstone"),
                                            (11, 0, 9, 7, 22, "bluestone"), (21, 4, 9, 7, 28, "brickred"), (31, 0, 10, 7, 19, "stone"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 40)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (PARK + 3, 30, 0)
    for x, y, z in ((WIRES - 4, 26, -12), (SUBWAY - 6, 24, 0), (LOT + 4, 28, 0), (CROSS - 2, 22, 0), (FISH + 2, 44, 0), (BRIDGE + 5, 46, 0), (ROOFS, 26, -13), (ROOFS + 60, 26, -13), (ROOFS - 60, 26, -13)):
        o2 = bpy.data.objects.new("Skyline2", ob.data)
        bpy.context.scene.collection.objects.link(o2)
        o2.location = (x, y, z)


def build_sets():
    r = random.Random(3)
    p = []
    # --- the pier: a snack stand, the sea and a big wheel
    X = PIER
    p += [((X, -5 + k * .62 - 1.6, -.1), (40, .60, .2), "oak" if k % 2 else "cream", .02, None) for k in range(13)] + [((X, 40, -1.4), (110, 78, .2), "water", .01, None)]
    p += [((X - 9 + k * 1.5, 1.1, .55), (.16, .16, 1.1), "white", .03, None) for k in range(13)] + [((X, 1.1, z), (19, .10, .10), "white", .03, None) for z in (1.05, .62)]
    p += [((X + 1.05, .1, .60), (3.3, 1.1, 1.2), "red", .04, None), ((X + 1.05, -.02, 1.24), (3.5, 1.3, .12), "white", .03, None), ((X + 1.05, .75, 1.9), (3.3, .14, 2.6), "yellow", .03, None)] + [((X + 1.05 + q * 1.55, -.3, 2.1), (.12, .12, 1.8), "white", .02, None) for q in (-1, 1)] + awning(X + 1.05, .0, 3.02, 3.7, "red", "white", 9, 1.5)
    p += [((X - .25 + k * .30, -.47, .60), (.13, .04, .80), "white", .01, None) for k in range(10)]
    p += [((X + 1.05, .35, 3.75), (1.3, .7, 1.2), "red", .08, None), ((X + 1.05, -.02, 3.75), (.60, .05, .60), "yellow", .04, None)] + [((X + .54 + k * .17, .35 + .12 * (k % 2), 4.45 + .16 * (k * 5 % 4)), (.15, .15, 1.0), "yellow", .03, None) for k in range(7)]
    p += [((X - 2.4 + s * 1.9, 15.2, 2.2), (.4, .4, 8.4), "white", .05, None) for s in (-1, 1)] + [((X - 14, 26, .2), (5.0, 2.2, 1.6), "red", .2, None), ((X - 14, 26, 1.6), (2.6, 1.6, 1.3), "white", .1, None)]
    wheel = []
    for k in range(40):
        a = math.pi * k / 20
        wheel += [((5.0 * math.cos(a), 0, 5.0 * math.sin(a)), (.62, .30, .62), "red" if k % 2 else "white", .05, None)]
        if k % 5 == 0:
            wheel += [((d * math.cos(a), 0, d * math.sin(a)), (.24, .18, .24), "white", .02, None) for d in (.5 + .42 * j for j in range(11))]
            wheel += [((5.6 * math.cos(a), -.2, 5.6 * math.sin(a)), (1.15, .9, 1.15), ("yellow", "kidtop", "lilac", "lime")[k // 5 % 4], .14, None)]
    w = build_boxes("Big_wheel", wheel, jitter=.03)
    w.location = (X - 2.4, 15, 6.4)
    keys(w, "rotation_euler", 1, [(0, 0, "LINEAR"), (END, 7.0, "LINEAR")])
    # --- high up between two poles
    X = WIRES
    for s in (-1, 1):
        p += [((X + s * 4.4, -1.9, -2), (.34, .34, 11), "log", .04, None), ((X + s * 4.4, -1.9, 2.9), (.24, 2.6, .24), "spruce", .03, None)]
    for y, z in ((-1.2, 2.75), (-.4, 3.05)):
        p += [((X - 6 + k * .25, y, z + .012 * (k - 24) ** 2 * .06), (.27, .05, .05), "black", .005, None) for k in range(49)]
    p += [((X, 5, -9.1), (120, 40, .2), "asphalt", .01, None)]
    for k, (x, y, w_, d, z, m) in enumerate(((-6.5, 5, 7, 6, -2.6, "brickred"), (1.4, 6, 7, 7, -1.7, "creamstone"), (8.6, 5, 6, 6, -3.0, "bluestone"), (-3.0, 14, 9, 6, .2, "bluestone"), (6.8, 15, 8, 6, 1.0, "rose"))):
        p += [((X + x, y, z - 4), (w_, d, 8), m, .03, None), ((X + x, y, z + .05), (w_ - .5, d - .5, .1), "concrete", .02, None), ((X + x, y - d / 2 + .1, z + .15), (w_ + .1, .3, .5), "stone", .03, None)] + [((X + x - w_ / 2 + .9 + j * 1.5, y - d / 2 - .02, z - 1.5), (.9, .1, 1.1), "glass", .02, "fit") for j in range(int((w_ - .6) // 1.5))]
        p += [((X + x + r.uniform(-1.6, 1.6), y, z + .5), (1.2, 1.0, .9), "metal", .05, None)]
    p += [((X + 2.9, 7, .4), (1.9, 1.9, 1.9), "spruce", .06, None), ((X + 2.9, 7, 1.5), (1.4, 1.4, .4), "roof_red", .05, None)] + [((X + 2.9 + a * .7, 7 + b * .7, -.9), (.16, .16, 1.2), "log", .02, None) for a in (-1, 1) for b in (-1, 1)]
    # --- the bakery on the corner
    X = BAKERY
    p += [((X, -5, -.1), (16, 11, .2), "stone", .01, None), ((X, .2, 3.8), (16, .4, 7.6), "teal", .02, None), ((X, -.05, 1.75), (5.0, .12, 2.3), "white", .03, None), ((X, -.10, 1.75), (4.7, .08, 2.0), "glassd", .02, None), ((X, -.30, .50), (5.2, .5, .22), "cream", .03, None)] + awning(X, -.35, 3.15, 5.8, "petal", "wool2", 10, 1.1)
    for k in range(9):
        p += [((X - 2.0 + k * .5, -.24, .86 + (k % 2) * .72), (.40, .22, .24), "bread", .07, None), ((X - 2.0 + k * .5, -.36, .92 + (k % 2) * .72), (.22, .03, .04), "cream", .005, None)]
    p += [((X, -.24, 1.40), (4.6, .26, .05), "oak", .01, None)] + disc(X, -.25, 4.25, 1.3, .22, "bread", .08) + disc(X, -.37, 4.25, .52, .06, "teal", .03)
    p += [((X + x, -.02, 5.9), (1.3, .1, 1.5), "glass", .02, "fit") for x in (-3.2, 0, 3.2)] + [((X + s * 3.6, -.9, .35), (.8, .8, .7), "spruce", .04, None) for s in (-1, 1)] + [((X + s * 3.6, -.9, 1.1), (.9, .9, .95), "leaves_pink", .08, None) for s in (-1, 1)]
    # --- the courtroom
    X = COURT
    p += [((X, -5, -.1), (15, 11, .2), "checkb", .01, None), ((X, .3, 4), (15, .4, 8), "spruce", .01, None)] + [((X - 6 + k * 2.4, .02, 4), (.5, .24, 8), "oak", .04, None) for k in range(6)] + [((X, .0, .35), (15, .2, .7), "oak", .03, None)]
    p += disc(X + .62, -.10, 5.35, 1.5, .16, "gold", .04) + disc(X + .62, -.20, 5.35, 1.15, .08, "roof_blue", .03) + [((X + .62, -.27, 5.32), (.14, .05, .62), "gold", .02, None), ((X + .54, -.27, 5.52), (.34, .05, .24), "gold", .03, None), ((X + .36, -.27, 5.52), (.14, .05, .10), "yellow", .01, None), ((X + .80, -.27, 5.18), (.30, .05, .24), "gold", .03, None)]
    p += [((X + .70, -1.75, .95), (2.7, .7, 1.9), "oak", .05, None), ((X + .70, -1.80, 1.93), (3.0, .95, .14), "spruce", .04, None), ((X + .70, -2.13, .95), (2.2, .08, 1.3), "spruce", .03, None), ((X + .70, -2.19, .95), (.5, .05, .5), "gold", .04, None)]
    p += [((X - 1.02, -3.62, .42), (1.15, .12, .84), "oak", .03, None), ((X - 1.02, -3.62, .88), (1.3, .22, .10), "spruce", .03, None)]
    p += [((X - 2.05, -.9, .55), (2.5, .9, 1.1), "oak", .04, None), ((X - 2.05, -.5, 1.35), (2.5, .4, .7), "oak", .04, None)]
    for s in (-1, 1):
        p += [((X + s * 4.0 + .6, -.05, 1.7), (1.5, .14, 3.4), "white", .03, None)]
    # --- a cell for two
    X = CELL
    p += [((X, -5, -.1), (13, 11, .2), "concrete", .01, None), ((X, .3, 4), (13, .4, 8), "bluestone", .01, None), ((X - .1, .06, 3.75), (2.0, .12, 1.3), "glass", .02, None)] + [((X - .95 + k * .34, -.04, 3.75), (.10, .12, 1.4), "black", .02, None) for k in range(6)]
    p += [((X + .15, -1.75, .52), (3.7, 1.4, .16), "metal", .03, None), ((X + .15, -1.75, .68), (3.6, 1.3, .20), "lilac", .06, None)] + [((X + .15 + s * 1.75, -1.2 - q * 1.1, .3), (.14, .14, .6), "metal", .02, None) for s in (-1, 1) for q in (0, 1)]
    p += [((X + s * 2.6, -3.6 + k * .42, 3.0), (.11, .11, 6.2), "metalb", .02, None) for s in (-1, 1) for k in range(8)] + [((X - 1.9 + k * .13, .06, 2.45), (.05, .06, .42), "white", .005, None) for k in range(5)] + [((X + 1.75, .05, 2.4), (.9, .06, 1.1), "white", .02, None)] + disc(X + 1.75, -.0, 2.45, .5, .05, "bread", .02) + disc(X + 1.75, -.04, 2.45, .18, .05, "white", .01)
    build_boxes("Sets_a", p, jitter=.03)
    p = []
    # --- the park with the bandstand
    X = PARK
    p += [((X, 8, -.1), (120, 70, .2), "meadow", .01, None), ((X, -3.4, -.06), (120, 5.4, .16), "path", .01, None), ((X, 5.2, .3), (6.2, 4.4, .6), "white", .06, None), ((X, 5.2, 4.1), (6.8, 5.0, .34), "white", .06, None)]
    p += [((X, 5.2, 4.4 + k * .42), (6.4 - k * 1.35, 4.6 - k * 1.0, .44), "roof_red", .05, None) for k in range(5)] + [((X + x, 3.3, 2.2), (.24, .24, 3.6), "white", .04, None) for x in (-2.8, -1.0, 1.0, 2.8)] + [((X + x, 3.3, 1.05), (1.7, .12, .12), "white", .03, None) for x in (-1.9, 1.9)]
    for x, y, m in ((-6.0, 7, "leaves"), (5.8, 8, "leaves_pink"), (-9, 11, "leaves_pink"), (9, 11, "leaves")):
        tree(p, X + x, y, r, m, 1.1)
    p += [((X + s * (2.6 + k * .7), -.35, .35), (.68, .6, .7), "leaves", .07, None) for s in (-1, 1) for k in range(5)]
    p += [((X + .35, -1.85, .62), (2.5, .8, .14), "red", .04, None), ((X + .35, -1.42, 1.45), (2.5, .16, 1.5), "red", .05, None), ((X + .35, -1.42, 2.26), (2.7, .24, .16), "gold", .05, None)] + [((X + .35 + s * 1.25, -1.8, .78), (.18, .9, 1.5), "gold", .05, None) for s in (-1, 1)] + disc(X + .35, -1.42, 2.62, .60, .16, "gold", .04)
    # --- the way down to the subway
    X = SUBWAY
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 5.5)
    p += [((X + s * 1.9 - .3, 1.6, .55), (.24, 3.4, 1.1), "roof_green", .04, None) for s in (-1, 1)] + [((X - .3, 3.2, .55), (3.8, .24, 1.1), "roof_green", .04, None), ((X - .3, 1.6, .02), (3.5, 3.1, .06), "shadow", .01, None), ((X - .3, 3.25, 2.6), (3.6, .2, .9), "black", .04, None)] + [((X - .3 + s * 1.6, 3.25, 1.6), (.14, .14, 3.2), "roof_green", .02, None) for s in (-1, 1)] + sign("COO", X - .3, 3.12, 2.6, .11, "white")
    p += [((X - .3 + s * 1.9, .0, 1.5), (.12, .12, 3.0), "roof_green", .02, None) for s in (-1, 1)] + [((X - .3 + s * 1.9, .0, 3.15), (.46, .46, .46), "lime", .10, None) for s in (-1, 1)]
    build_boxes("Sets_b", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(8)
    # --- the car park
    X = LOT
    p += [((X, 5, -.1), (120, 60, .2), "asphalt", .01, None), ((X, 4.4, 1.5), (40, .4, 3.0), "brickred", .03, None), ((X, 4.4, 3.05), (40, .6, .2), "stone", .03, None)] + [((X - 7.2 + k * 2.9, -1.2, .012), (.14, 5.0, .02), "white", .004, None) for k in range(6)]
    for x, m in ((-4.35, "kidtop"), (4.35, "yellow")):
        p += [((X + x + q[0], .4 + q[1], q[2]), d, mm, v, u) for q, d, mm, v, u in car_boxes(m)]
    p += [((X - 2.35, -.1, .9), (.10, .10, 1.8), "metal", .02, None), ((X - 2.35, -.1, 1.9), (.62, .10, .62), "roof_blue", .05, None)] + sign("P", X - 2.35, -.17, 1.9, .09)
    tree(p, X - 5.5, 8, r)
    tree(p, X + 5.5, 8.4, r, "leaves_pink")
    # --- the crossing
    X = CROSS
    p += [((X, 5, -.1), (120, 60, .2), "asphalt", .01, None)] + shops(X, 3.6) + [((X - 5.6 + k * 1.1, -2.7, .012), (.62, 3.6, .02), "white", .004, None) for k in range(11)]
    p += [((X - 2.2, .1, 2.0), (.18, .18, 4.0), "metalb", .03, None), ((X - 2.2, .0, 4.0), (.62, .4, 1.5), "metalb", .06, None)] + [((X - 2.2, -.22, 4.45 - k * .45), (.32, .06, .32), m, .05, None) for k, m in enumerate(("red", "yellow", "litgreen"))]
    # --- the fish market
    X = FISH
    p += [((X, -4.4, -.1), (120, 11, .2), "cobble", .01, None), ((X, 40, -.9), (160, 78, .2), "water", .01, None), ((X, 1.2, -.3), (120, .4, .7), "stone", .03, None)]
    p += [((X + .30, -1.9, .55), (3.4, .9, 1.1), "roof_blue", .05, None), ((X + .30, -1.98, 1.14), (3.6, 1.1, .10), "white", .03, None)] + [((X + .30 + s * 1.62, -1.5, 1.9), (.12, .12, 3.8), "white", .02, None) for s in (-1, 1)] + awning(X + .30, -1.7, 3.85, 4.0, "kidtop", "white", 10, 1.4)
    for k in range(7):
        x, m = X - 1.0 + k * .43, ("bluebill", "carrot", "pigeond")[k % 3]
        if k not in (3, 4):
            p += [((x, -2.25, 1.26), (.18, .52, .14), m, .05, None), ((x, -1.93, 1.26), (.26, .10, .10), m, .02, None), ((x + .05, -2.44, 1.32), (.05, .05, .05), "white", .01, None)]
    p += [((X + r.uniform(-1.3, 1.9), r.uniform(-2.4, -1.6), 1.21), (.13, .13, .08), "tear", .02, None) for _ in range(60)]
    for x, y, m in ((-6, 9, "red"), (4.5, 12, "yellow"), (12, 10, "roof_green")):
        p += [((X + x, y, -.2), (4.4, 1.8, 1.2), m, .2, None), ((X + x + .5, y, .9), (1.7, 1.2, 1.2), "white", .1, None), ((X + x - 1.0, y, 2.0), (.14, .14, 3.6), "log", .02, None)]
    p += [((X + x, -.6, .4), (.9, .8, .8), "spruce", .04, None) for x in (-2.6, 3.1)]
    # --- the bridge
    X = BRIDGE
    p += [((X, -4.0, -.1), (120, 10.4, .2), "concrete", .01, None), ((X, 40, -5), (200, 78, .2), "water", .01, None)] + [((X, 1.0, z), (40, .12, .12), "roof_red", .03, None) for z in (.5, 1.05)] + [((X - 12 + k * 1.2, 1.0, .5), (.14, .14, 1.1), "roof_red", .02, None) for k in range(21)]
    for s in (-1, 1):
        p += [((X + s * 7.5, 1.6, 6), (1.0, 1.0, 12), "roof_red", .06, None)]
    p += [((X - 7.5 + k * .3, 1.6, 2.4 + 9.0 * ((k - 25) / 25) ** 2), (.34, .26, .34), "roof_red", .04, None) for k in range(51)] + [((X - 7.5 + k * 1.5, 1.6, 1.0 + (1.4 + 9.0 * ((k * 5 - 25) / 25) ** 2) / 2), (.07, .07, 1.4 + 9.0 * ((k * 5 - 25) / 25) ** 2), "metalb", .01, None) for k in range(11)]
    x = X - .62
    p += [((x, -2.0, .08), (1.5, 1.4, .16), "red", .03, None), ((x, -2.0, 2.68), (1.56, 1.46, .34), "red", .06, None), ((x, -2.0, 2.90), (1.2, 1.1, .16), "red", .05, None), ((x, -2.70, 2.68), (1.1, .06, .20), "white", .02, None)] + [((x + a * .70, -2.0 + b * .64, 1.36), (.12, .12, 2.5), "red", .02, None) for a in (-1, 1) for b in (-1, 1)] + [((x + a * .72, -2.0, z), (.05, 1.2, .06), "red", .01, None) for a in (-1, 1) for z in (.6, 1.1, 1.6, 2.1)] + [((x, -1.36, z), (1.3, .05, .06), "red", .01, None) for z in (.6, 1.1, 1.6, 2.1)] + [((x + .40, -1.50, 1.55), (.40, .18, .60), "metalb", .03, None)]
    # --- over the roofs: only the floor; everything else moves past it
    p += [((ROOFS, -3.2, -.1), (120, 6.0, .2), "concrete", .01, None), ((ROOFS, .2, .12), (120, .5, .7), "brickred", .03, None), ((ROOFS, .2, .52), (120, .7, .14), "stone", .03, None)]
    build_boxes("Sets_tiktok", p, jitter=.04)
    b = []
    for k in range(-8, 9):
        x = k * 3.6
        b += [((x, 7, -1.6 + (k * 5 % 3) * .8), (3.3, 5, 5.0), ("creamstone", "rose", "bluestone", "brickred")[k % 4], .03, None), ((x, 7, .95 + (k * 5 % 3) * .8), (3.5, 5.2, .2), "stone", .03, None)]
        b += [((x, 2.2, .9), (.9, .8, 1.8), "brickred", .04, None), ((x, 2.2, 1.9), (1.1, 1.0, .24), "stone", .04, None)] if k % 2 else [((x, 3.0, 1.9), (1.7, 1.7, 1.8), "spruce", .06, None), ((x, 3.0, 2.95), (1.3, 1.3, .4), "roof_red", .05, None)] + [((x + q * .65, 2.4, .6), (.14, .14, 1.4), "log", .02, None) for q in (-1, 1)]
    build_boxes("Roof_tops", b, jitter=.04)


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
    M = PIER - .98

    # 1 | 0-60 | "In this town, the pigeons are the cops."
    cut(0, milo)
    place(milo, 0, M, -3.0, yaw=10, turn=30, armL=70, armR=40, outL=20, outR=20, eyes=1.8, brow=1.6, mouth=1.0, nod=-10)
    milo.to(3, 7, "BACK", lean=-12, z=.16, armL=80, armR=128, outR=-42, mouth=1.7, eyes=1.9, brow=1.8, nod=0)
    milo.to(7, 11, "QUAD", z=0)
    milo.shake(12, 30, "side", 4)
    milo.to(34, 38, lean=-4, armR=30, outR=16, armL=60, eyes=1.7, brow=1.5, mouth=.4, mouthw=1.5)

    # 2 | 60-120 | "And I just dropped a french fry."
    cut(60, milo)
    place(milo, 60, M, -3.0, yaw=8, turn=20, armL=60, armR=10, eyes=1.7, brow=1.5, mouth=.3, mouthw=1.5)
    milo.to(72, 76, turn=26, nod=26, eyes=1.4)                                                  # we both look at the fry
    milo.to(90, 94, turn=30, nod=-6, eyes=1.9, brow=1.8, mouth=.12, mouthw=1.7)
    milo.to(102, 106, turn=0, nod=0, mouth=.9, mouthw=1.9, brow=1.3, eyes=1.3, armR=60, outR=50)            # a nervous smile

    # 3 | 120-186 | "Dave honked at one. He got six months on the wire."
    cut(120, dave)
    X = WIRES
    sit = dict(legL=74, legR=74)
    place(dave, 120, X - .22, -2.62, .30, 4, turn=-30, armL=10, armR=10, outL=30, outR=30, eyes=.9, brow=.4, mouth=.3, mouthw=1.4, **sit)
    dave.to(132, 136, turn=0, **{**flat, "eyes": .8})
    for j, q in enumerate((-.36, .22, -.16, .10, -.05, 0)):
        dave.to(144 + j * 4, 148 + j * 4, "SINE", z=.30 + q, legL=74 + q * 60, legR=74 - q * 40)
    dave.to(145, 149, armL=100, armR=100, outL=60, outR=60, eyes=1.8, brow=1.7, mouth=1.5, mouthw=1.0)
    dave.to(162, 166, turn=34, armL=30, armR=30, outL=30, outR=30, eyes=1.5, brow=1.3, mouth=.4, mouthw=1.4)
    dave.to(174, 178, turn=0, **flat)

    # 4 | 186-252 | "Jax tried to bribe them. With gluten-free bread."
    cut(186, jax)
    X = BAKERY
    place(jax, 186, X - .98, -3.0, 0, 22, turn=10, armL=96, armR=10, outL=-6, eyes=.8, brow=.8, mouth=.9, mouthw=1.9)
    wave(jax, 190, 202, "brow", .5, 1.6, 4)
    jax.to(218, 222, armL=20, armR=20, eyes=1.0, mouth=.8)
    jax.to(232, 236, "BACK", armL=128, armR=128, outL=-42, outR=-42, eyes=1.9, brow=1.8, mouth=1.6, mouthw=1.0, lean=-12, turn=16)
    jax.shake(236, 250, "side", 4)

    # 5 | 252-318 | "Grandma feeds them every morning. Nobody messes with Grandma."
    cut(252, grandma)
    X = PARK
    place(grandma, 252, X + .35, -2.18, .10, 0, legL=80, legR=80, armL=60, outL=30, armR=50, outR=30, eyes=.8, brow=.7, mouth=.9, mouthw=1.8)
    for f in (256, 266, 276, 284):
        grandma.to(f, f + 3, "SINE", armL=96)
        grandma.to(f + 3, f + 8, "SINE", armL=50)
    grandma.to(292, 298, turn=0, nod=8, eyes=.55, brow=-.1, angry=10, mouth=.7, mouthw=1.7, armL=40, outL=40)
    grandma.to(304, 308, tilt=8)

    # 6 | 318-390 | "I tried to blend in. Then somebody dropped a bagel."
    cut(318, milo)
    X = SUBWAY
    place(milo, 318, X - 1.35, -3.0, 0, 60, turn=-44, armL=-20, armR=-20, outL=26, outR=26, eyes=1.2, brow=.9, mouth=.2, mouthw=1.6)
    milo.to(318, 344, "LINEAR", x=X - .78)
    for i, f in enumerate(range(320, 344, 6)):                                                  # the pigeon walk
        q = 1 if i % 2 else -1
        milo.to(f, f + 5, "SINE", legL=26 * q, legR=-26 * q, nod=(20, -8)[i % 2], lean=(14, 4)[i % 2])
    milo.to(346, 350, yaw=20, turn=20, nod=10, lean=0, legL=0, legR=0, eyes=1.7, brow=1.5, mouth=.5)
    milo.to(357, 361, turn=-10, nod=0, eyes=1.9, brow=1.8, mouth=.3, mouthw=1.8)
    milo.to(372, 377, "BACK", lean=-18, x=X - 1.0, armL=128, armR=128, outL=-42, outR=-42, mouth=1.7, mouthw=1.0)
    milo.shake(377, 389, "side", 5)

    # 7 | 390-450 | "They took me to court. The judge was a goose."
    cut(390, milo)
    X = COURT
    D = (X - 1.02, -3.0)
    place(milo, 390, *D, 0, 6, turn=-20, armL=40, armR=40, outL=-10, outR=-10, eyes=1.1, brow=.7, mouth=.3, mouthw=1.4)
    milo.to(398, 402, turn=30, nod=-12)
    milo.to(412, 416, eyes=1.8, brow=1.6, mouth=.9, mouthw=1.0)
    milo.to(434, 438, turn=0, nod=0, **flat)

    # 8 | 450-510 | "He asked how I plead. I said, 'Honk?'"
    cut(450, milo)
    place(milo, 450, *D, 0, 8, turn=26, nod=-10, armL=40, armR=40, outL=-10, outR=-10, eyes=1.4, brow=1.1, mouth=.3, mouthw=1.5)
    milo.to(468, 472, turn=0, nod=0, brow=1.4, eyes=1.1, tilt=8, armR=110, outR=30)             # let me think
    milo.to(482, 487, "BACK", turn=26, nod=-10, tilt=0, armR=70, outR=60, armL=70, outL=60, mouth=1.6, mouthw=1.1, eyes=1.6, brow=1.6)
    milo.to(498, 502, mouth=.7, mouthw=1.9, eyes=1.7)

    # 9 | 510-564 | "Apparently, that's the worst word in goose."
    cut(510, milo)
    place(milo, 510, *D, 0, 8, turn=22, nod=-8, armL=40, armR=40, eyes=1.9, brow=1.8, mouth=.6, mouthw=1.6)
    milo.to(518, 523, "BACK", lean=-14, armL=60, armR=60, outL=40, outR=40, mouth=1.3, mouthw=1.0)
    milo.shake(524, 542, "side", 3)
    milo.to(546, 550, turn=0, nod=0, lean=0, armL=10, armR=10, outL=8, outR=8, **flat)

    # 10 | 564-606 | "He gave me life. On the wire."
    cut(564, milo)
    place(milo, 564, *D, 0, 8, turn=26, nod=-8, armL=30, armR=30, eyes=1.7, brow=1.5, mouth=.5)
    milo.to(570, 573, z=.12, eyes=1.9, mouth=1.2)
    milo.to(573, 577, "QUAD", z=0)
    milo.to(582, 586, "BACK", sq=.88, turn=0, nod=6, eyes=1.9, brow=1.8, mouth=.5, mouthw=1.7)
    milo.to(588, 593, sq=1, nod=0)

    # 11 | 606-678 | "Then the doors opened. It was Grandma. 'He's with me.'"
    cut(606, milo, grandma)
    place(milo, 606, *D, 0, 8, turn=0, nod=14, armL=10, armR=10, eyes=.8, brow=1.0, mouth=.3, mouthw=1.2)
    milo.to(612, 616, turn=44, nod=0, eyes=1.7, brow=1.5, mouth=.8)
    milo.to(658, 663, "BACK", armL=150, armR=150, outL=-34, outR=-34, mouth=1.4, mouthw=1.9, eyes=1.0, brow=1.2, turn=20)
    place(grandma, 606, X + 2.9, -3.5, 0, -80, eyes=.7, brow=.1, mouth=.2, mouthw=1.6, angry=8)
    grandma.walk(608, 636, X + .48, -3.45, step=7)
    grandma.to(637, 641, yaw=0, turn=-14, eyes=.6, brow=0, mouth=.9, mouthw=1.7, angry=10)
    grandma.to(644, 648, armR=70, outR=60)                                                      # him. he's with me.
    grandma.to(652, 656, turn=0, mouth=.7, mouthw=1.9)

    # 12 | 678-744 | "So I walked free. And dropped a french fry."  (the shadow lands in frame 0)
    cut(678, milo)
    place(milo, 678, PIER - 1.45, -3.1, 0, 50, turn=-30, armL=60, armR=20, eyes=.8, brow=.9, mouth=1.2, mouthw=1.9)
    milo.to(678, 700, "LINEAR", x=M, y=-3.0)
    for i, f in enumerate(range(678, 700, 5)):
        q = 1 if i % 2 else -1
        milo.to(f, f + 5, "SINE", legL=30 * q, legR=-30 * q, z=.10 * (i % 2), armR=-30 * q)
    milo.to(701, 705, legL=0, legR=0, z=0, yaw=10, turn=0, armR=120, outR=30, armL=70, mouth=1.4)
    milo.to(712, 716, armL=60, armR=60, outR=30, mouth=.5, eyes=1.3)
    milo.to(721, 725, turn=26, nod=26, eyes=1.9, brow=1.8, mouth=.15, mouthw=1.6)               # oh no
    milo.to(734, 743, "SINE", turn=30, nod=-10, armL=70, armR=40, outL=20, outR=20, eyes=1.8, brow=1.6, mouth=1.0, mouthw=1.0)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-840 | "If you park wrong, you get a ticket. They don't use paper."
    cut(744, girl)
    X = LOT
    place(girl, 744, X - 1.02, -3.0, 0, 16, turn=16, nod=-14, armL=60, armR=60, outL=40, outR=40, eyes=1.7, brow=1.5, mouth=1.0)
    girl.to(756, 760, armL=62, armR=62, outL=-10, outR=-10, brow=1.4, mouth=.9, mouthw=1.3)     # please
    wave(girl, 760, 784, "nod", -16, -6, 4)
    girl.to(792, 796, armL=30, armR=30, outL=10, outR=10, eyes=1.2, brow=.8, mouth=.3)
    girl.to(805, 809, "BACK", lean=-14, armL=128, armR=128, outL=-42, outR=-42, eyes=1.9, brow=1.8, mouth=1.6, nod=8, mouthw=1.0)
    girl.to(822, 826, lean=0, turn=0, nod=0, armL=6, armR=6, outL=5, outR=5, **flat)
    # 840-942 | "My boss got pulled over. For walking without bobbing his head."
    cut(840, boss)
    X = CROSS
    place(boss, 840, X - 3.0, -2.9, 0, 90, turn=-20, eyes=.7, brow=-.1, angry=8, mouth=.2, mouthw=1.4)
    boss.walk(840, 866, X - .92, -2.9, step=7)
    boss.to(868, 872, "BACK", yaw=24, turn=10, lean=-12, armL=128, armR=128, outL=-42, outR=-42, eyes=1.8, brow=1.7, angry=0, mouth=1.3, mouthw=1.0)
    boss.to(888, 892, lean=0, armL=10, armR=10, outL=10, outR=10, mouth=.3, mouthw=1.4, eyes=1.2, brow=.8)
    boss.to(902, 905, yaw=10, turn=0, **flat)
    for f in range(906, 936, 8):
        boss.to(f, f + 3, "QUART", nod=24, lean=10)
        boss.to(f + 3, f + 8, "SINE", nod=-4, lean=0)
    # 942-1038 | "The cat's in witness protection. He's a dog now."
    cut(942, milo)
    X = FISH
    place(milo, 942, X - 1.04, -3.1, 0, 14, turn=24, nod=-6, armL=10, armR=10, eyes=1.2, brow=.9, mouth=.6, mouthw=1.4)
    milo.to(962, 966, armL=116, outL=20, mouth=.9, mouthw=1.8)                                  # hi, neighbour
    milo.to(990, 994, armL=10, outL=5, turn=36, eyes=1.7, brow=1.5, mouth=.4, mouthw=1.0)
    milo.to(1020, 1024, turn=0, nod=0, **flat)
    # 1038-1128 | "So I called nine-one-one. They said, 'Coo.'"
    cut(1038, milo)
    X = BRIDGE
    place(milo, 1038, X - .66, -2.2, .16, 0, turn=-6, armR=140, outR=-24, armL=30, eyes=1.7, brow=1.5, mouth=1.0)
    wave(milo, 1040, 1064, "mouth", .3, 1.4, 3)
    milo.to(1068, 1072, mouth=.2, eyes=1.4, brow=1.0, armL=0)
    milo.to(1084, 1088, **flat)
    milo.to(1100, 1106, "SINE", turn=52, eyes=1.6, brow=1.4, mouth=.4, mouthw=1.0)
    # 1128-1236 | "I made a run for it. So they sent the helicopter."
    cut(1128, milo)
    X = ROOFS
    place(milo, 1128, X - .95, -2.9, 0, 56, turn=-34, lean=10, eyes=1.7, brow=1.5, mouth=1.2, mouthw=1.3)
    for i, f in enumerate(range(1128, 1204, 4)):
        q = 1 if i % 2 else -1
        milo.to(f, f + 4, "SINE", legL=48 * q, legR=-48 * q, armL=-62 * q, armR=62 * q, z=.12 * (i % 2))
    milo.to(1160, 1164, turn=20, nod=-16, eyes=1.9, brow=1.8, mouth=1.6)
    milo.to(1184, 1188, turn=-34, nod=0)
    milo.to(1206, 1210, "BACK", yaw=10, turn=0, lean=0, armL=140, armR=140, outL=-36, outR=-36, legL=20, legR=-14, eyes=1.9, mouth=1.4, z=.10)
    milo.to(1210, 1234, "SINE", z=1.55)
    # 1236-1338 | "My cellmate was a chicken. He crossed the road."
    cut(1236, milo)
    X = CELL
    place(milo, 1236, X - .82, -2.35, .10, 4, turn=0, legL=80, legR=80, armL=30, armR=30, outL=-6, outR=-6, **flat)
    milo.to(1252, 1256, turn=32, eyes=1.1, brow=.8, mouth=.3, mouthw=1.4)
    milo.to(1300, 1304, eyes=1.9, brow=1.8, mouth=.9, mouthw=1.0)
    milo.to(1310, 1316, "BACK", x=X - 1.05, lean=-8, armL=60, armR=60, outL=20, outR=20)
    milo.to(1324, 1328, turn=0, mouth=.15, mouthw=1.8)
    # 1338-1440 | "My lawyer was a seagull. He ate the evidence."
    cut(1338, milo)
    X = COURT
    place(milo, 1338, *D, 0, 8, turn=24, armL=40, armR=40, outL=-10, outR=-10, eyes=1.0, brow=.9, mouth=.8, mouthw=1.8)
    milo.to(1380, 1384, eyes=1.4, brow=1.2, mouth=.4, mouthw=1.2)
    milo.to(1396, 1400, "BACK", armL=100, outL=0, armR=100, outR=-10, eyes=1.9, brow=1.8, mouth=1.6, mouthw=1.0)
    milo.to(1418, 1422, turn=0, armL=6, armR=6, outL=5, outR=5, **flat)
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


BIRDS = {}
FONT = {"C": ("111", "100", "100", "100", "111"), "O": ("111", "101", "101", "101", "111"), "D": ("110", "101", "101", "101", "110"), "G": ("111", "100", "101", "101", "111"), "F": ("111", "100", "110", "100", "100"), "P": ("111", "101", "111", "100", "100")}
PIVOT = (0, -.15, 1.90)                    # where a bird's neck meets its body


def eyes(y, z, gap, s, iris, mood, lid):
    """Two big eyes on the front at depth y; the mood is in the eyelids."""
    b = []
    for q in (-1, 1):
        x = q * gap
        b += [((x, y, z), (s, .08, s), iris, .03, None), ((x - q * .02, y - .05, z - (.05 if mood == "stern" else 0)), (s * (.32 if mood == "shock" else .50),) * 1 + (.05,) + (s * (.32 if mood == "shock" else .54),), "shadow", .01, None), ((x - q * .02 - .04, y - .08, z + s * .12), (s * .16, .03, s * .16), "white", .005, None)]
        if mood in ("stern", "sleepy"):
            b += [((x, y - .07, z + s * .32), (s * 1.12, .10, s * .42), lid, .02, None)]
        if mood in ("stern", "rage"):
            b += [((x + q * (j - 1.5) * s * .30, y - .13, z + s * .50 + (j - 1.5) * .06), (s * .34, .08, s * .20), "shadow", .01, None) for j in range(4)]
    return b


def bird_parts(kind):
    """Boxes of one big bird. Front = -Y. body: origin on the ground; head: origin at PIVOT; wing: hangs down from its shoulder; leg: hangs down from the hip."""
    who, _, mood = kind.partition(":")
    mood = mood or "stern"
    coat, wingm, neck, beak, leg, skull = {"goose": ("wool2", "shadow", "wool2", "carrot", "carrot", "wool2"), "gull": ("wool2", "pigeon", "wool2", "yellow", "yellow", "wool2"), "hen": ("wool2", "wool2", "wool2", "yellow", "yellow", "wool2"),
                                           "cat": ("fur", "fur", "fur", None, "fur", "fur")}.get(who, ("pigeon", "pigeond", "neck", "metalb", "pinknose", "pigeon"))
    b = [((0, .08, 1.18), (1.20, 1.30, 1.16), coat, .20, None), ((0, -.16, 1.42), (1.10, 1.05, .96), coat, .20, None), ((0, .82, 1.08), (.72, .70, .24), wingm, .06, None), ((0, 1.14, 1.02), (.80, .22, .16), "metalb" if coat == "pigeon" else coat, .04, None)]
    wing = [((0, .06, -.42), (.20, .84, .96), wingm, .08, None), ((0, .16, -.90), (.16, .56, .40), wingm, .06, None)]
    if coat == "pigeon":
        wing += [((0, .06, z), (.22, .80, .10), "metalb", .02, None) for z in (-.52, -.72)]
    legs = [((0, 0, -.26), (.13, .13, .56), leg, .03, None), ((0, -.14, -.54), (.13, .46, .10), leg, .03, None)] + [((q * .13, -.13, -.54), (.11, .38, .09), leg, .03, None) for q in (-1, 1)]
    if who in ("cop", "heli", "op"):
        b += [((0, -.16, 1.40), (1.16, 1.10, .72), "copblue", .12, None), ((0, -.10, .98), (1.24, 1.30, .14), "shadow", .04, None), ((0, -.76, .98), (.26, .06, .20), "gold", .03, None)] + [((0, -.73, z), (.07, .05, .07), "gold", .01, None) for z in (1.25, 1.45, 1.62)]
        b += [((.30, -.74, 1.50), (.24, .06, .24), "gold", .05, None), ((.30, -.75, 1.36), (.12, .06, .12), "gold", .03, None), ((-.32, -.74, 1.50), (.22, .05, .10), "white", .02, None)]
    if who == "suit":
        b += [((0, -.16, 1.34), (1.18, 1.12, .92), "shadow", .12, None), ((0, -.72, 1.56), (.34, .05, .46), "white", .02, None), ((0, -.76, 1.48), (.13, .05, .52), "red", .02, None)]
    if who == "goose":
        b += [((0, -.10, 1.24), (1.32, 1.38, 1.24), "shadow", .18, None), ((0, -.79, 1.62), (.30, .06, .52), "white", .03, None)]
        wing[:] = [((0, .02, -.40), (.34, .70, .86), "shadow", .08, None), ((0, .02, -.92), (.18, .46, .36), "wool2", .06, None)]
    if who == "gull":
        b += [((0, -.70, 1.62), (.52, .06, .12), "white", .02, None), ((0, -.74, 1.36), (.15, .05, .52), "red", .02, None), ((0, -.76, 1.60), (.20, .06, .13), "red", .02, None)]
    if who == "hen":
        b += [((0, -.10, .84 + k * .28), (1.26, 1.32, .15), "shadow", .05, None) for k in range(4)] + [((0, 1.10, 1.45), (.30, .40, .70), coat, .10, None)]
    if who == "cat":
        b = [((0, .0, 1.02), (1.05, .95, 1.10), "fur", .20, None), ((0, -.42, 1.00), (.68, .22, .80), "wool2", .10, None), ((0, -.30, 1.62), (.90, .70, .16), "red", .05, None), ((0, -.70, 1.52), (.30, .08, .30), "gold", .06, None)]
        wing = [((0, 0, -.36), (.26, .28, .74), "fur", .08, None), ((0, -.02, -.76), (.30, .32, .24), "wool2", .08, None)]
        legs = [((0, -.05, -.30), (.32, .36, .60), "fur", .08, None), ((0, -.14, -.52), (.34, .50, .20), "wool2", .07, None)]
        h = [((0, 0, .46), (1.30, 1.05, .98), "fur", .20, None), ((0, -.50, .26), (.62, .18, .36), "wool2", .08, None), ((0, -.62, .40), (.16, .10, .12), "shadow", .03, None), ((0, -.60, .16), (.26, .06, .05), "shadow", .01, None), ((0, -.62, .07), (.16, .06, .18), "pinknose", .04, None)]
        h += [((q * .52, -.02, .86), (.36, .40, .18), "beard", .07, None) for q in (-1, 1)] + [((q * .72, -.05, .50), (.20, .38, .78), "beard", .08, None) for q in (-1, 1)] + [((q * (.52 + j * .02), -.52, .24 + j * .09), (.36, .02, .025), "shadow", .002, None) for q in (-1, 1) for j in (0, 1)]
        h += eyes(-.54, .62, .28, .32, "lime", mood, "fur")
        return b, h, wing, legs, [((q * .28, -.60, .62), (.36, .16, .36), "fur", .03, None) for q in (-1, 1)]
    top = 0.0
    if who == "goose":                                      # a long neck, a long face and a wig
        top = .62
        h = [((0, 0, .42), (.50, .50, 1.20), neck, .12, None), ((0, -.06, 1.24), (.82, .84, .74), "red" if mood == "rage" else skull, .16, None), ((0, -.62, 1.10), (.44, .56, .18), beak, .06, None), ((0, -.58, .96), (.36, .46, .10), beak, .04, None)]
        h += eyes(-.47, 1.38, .23, .30, "white", mood, "pigeon")
        lid = [((q * .23, -.55, 1.38), (.34, .16, .34), skull, .03, None) for q in (-1, 1)]
        return b, h, wing, legs, lid
    h = [((0, 0, .18), (.84, .80, .60), neck, .14, None), ((0, .0, .80), (1.06, .96, .88), skull, .20, None)]
    if coat == "pigeon":
        h += [((0, -.02, .06), (.90, .86, .14), "lilac", .06, None), ((0, -.52, .78), (.34, .16, .15), "white", .05, None)]
    wide = .34 if who == "gull" else .28
    h += [((0, -.68, .64), (wide, .50, .20), beak, .06, None), ((0, -.62, .50), (wide * .8, .38, .10), beak, .03, None)] + ([((0, -.88, .54), (.18, .14, .16), "red", .03, None)] if who == "gull" else [])
    if who == "hen":
        h += [((0, -.30 + k * .26, 1.32 + .08 * (k == 1)), (.18, .24, .30 + .12 * (k == 1)), "red", .06, None) for k in range(3)] + [((0, -.52, .34), (.24, .14, .30), "red", .06, None)]
    if who == "suit":
        h += [((q * .27, -.52, .98), (.46, .10, .32), "shadow", .03, None) for q in (-1, 1)] + [((0, -.52, 1.08), (.96, .07, .09), "shadow", .02, None)]
        return b, h, wing, legs, []
    h += eyes(-.50, .98, .27, .42, "carrot" if coat == "pigeon" else "white" if who == "gull" else "petal", mood, "pigeond" if coat == "pigeon" else skull)
    lid = [((q * .27, -.58, .98), (.46, .20, .46), skull, .03, None) for q in (-1, 1)]
    if who == "cop":
        h += [((0, .04, 1.36), (1.10, 1.00, .20), "shadow", .04, None), ((0, .06, 1.56), (1.36, 1.24, .28), "copblue", .09, None), ((0, -.54, 1.32), (.96, .26, .08), "shadow", .03, None), ((0, -.58, 1.54), (.30, .08, .30), "gold", .06, None), ((0, .04, 1.74), (.62, .30, .10), "metalb", .03, None)]
    if who == "op":
        h += [((0, .0, 1.27), (1.02, .20, .10), "shadow", .03, None)] + [((q * .57, .0, .84), (.16, .40, .46), "shadow", .06, None) for q in (-1, 1)] + [((-.52, -.38, .56), (.07, .60, .07), "shadow", .01, None), ((-.34, -.68, .54), (.22, .14, .14), "red", .04, None)]
    if who == "heli":
        h += [((0, 0, 1.28), (1.08, 1.00, .16), "yellow", .05, None), ((0, 0, 1.42), (.80, .76, .20), "red", .07, None), ((0, 0, 1.62), (.10, .10, .30), "metalb", .02, None)] + [((q * .27, -.62, 1.18), (.48, .14, .20), "shadow", .04, None) for q in (-1, 1)]
    return b, h, wing, legs, lid


def bird(kind, f0, f1, path, s=1.0, yaw=0.0, wings=((0, 8),), wingr=None, fwd=((0, 0),), fwdr=None, nod=(), turn=(), bob=(), walk=(), lean=(), siren=False, legs=True, item=None):
    """One big bird for one shot. path = [(frame, (x, y, z), interpolation)], wings / wingr = [(frame, degrees out)] (r = the one on the right of the picture),
    fwd / fwdr = [(frame, degrees forward)], nod / turn / lean = [(frame, degrees)], bob / walk = [(first, last frame)], item = a prop for the right wing. Returns (root, head)."""
    if kind not in BIRDS:
        BIRDS[kind] = []
        for n, q in zip(("body", "head", "wing", "leg", "lid"), bird_parts(kind)):
            o = build_boxes("Bird_" + n, q) if q else None
            if o:
                show(o, END + 9, END + 10)
            BIRDS[kind].append(o and o.data)
    body_, head_, wing_, leg_, lid_ = BIRDS[kind]
    root = bpy.data.objects.new("Bird", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    if isinstance(yaw, (int, float)):
        root.rotation_euler = (0, 0, math.radians(yaw))
    else:
        keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in yaw])

    def part(k, mesh, parent, loc, *spans):
        o = bpy.data.objects.new("Bird_" + k, mesh)
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = parent, loc
        return show(o, *(spans or (f0, f1)))

    body = part("body", body_, root, (0, 0, 0))
    roll, up = [(f0, 0, "SINE")], [(f0, 0, "SINE")]
    for a, b in walk:
        roll += [(f, math.radians(6) * (-1) ** i, "SINE") for i, f in enumerate(range(a, b, 6))] + [(b, 0, "SINE")]
        up += [(f, .08 * (i % 2), "SINE") for i, f in enumerate(range(a, b, 3))] + [(b, 0, "SINE")]
    keys(body, "rotation_euler", 1, roll)
    keys(body, "location", 2, up)
    if lean:
        keys(body, "rotation_euler", 0, [(f, math.radians(a), "BACK") for f, a in lean])
    head = part("head", head_, body, PIVOT)
    if nod:
        keys(head, "rotation_euler", 0, [(f, math.radians(a), "BACK") for f, a in nod])
    if turn:
        keys(head, "rotation_euler", 2, [(f, math.radians(a), "BACK") for f, a in turn])
    if bob or walk:                                         # the pigeon walk: the head jumps ahead, the body catches up
        keys(head, "location", 1, [p for a, b in (*bob, *walk) for f in range(a, b, 8) for p in ((f, PIVOT[1] + .10, "QUART"), (f + 3, PIVOT[1] - .30, "SINE"))] + [((*bob, *walk)[-1][1] + 3, PIVOT[1], "SINE")])
    if lid_:
        r = random.Random(f0 + len(BIRDS))
        spans, f = [], f0 + r.randint(12, 26)
        while f < f1 - 4:
            spans.append((f, f + 3))
            f += r.randint(26, 52)
        if spans:
            part("lid", lid_, head, (0, 0, 0), *spans)
    if siren:
        for k, m in enumerate(("litred", "litblue")):
            for on in (0, 1):                               # lamp on, lamp off
                o = build_boxes("Bird_siren", [(((k * 2 - 1) * .19, .04, 1.90), (.34, .30, .30), m if on else ("roof_red", "roof_blue")[k], .06, None)])
                o.parent = head
                show(o, *[(f, min(f + 5, f1)) for i, f in enumerate(range(f0, f1, 5)) if (i + k) % 2 == on])
    if legs:
        for i, side in enumerate((-1, 1)):
            leg = part("leg", leg_, root, (side * .30, .05, .60))
            pts = [(f0, 0, "SINE")]
            for a, b in walk:
                pts += [(f, math.radians(30) * (-1) ** (k + i), "SINE") for k, f in enumerate(range(a, b, 6))] + [(b, 0, "SINE")]
            keys(leg, "rotation_euler", 0, pts)
    for side in (-1, 1):
        w = part("wing", wing_, body, (side * .66, .0, 1.72))
        keys(w, "rotation_euler", 1, [(f, -side * math.radians(a), "BACK") for f, a in (wingr if wingr and side == 1 else wings)])
        keys(w, "rotation_euler", 0, [(f, -math.radians(a), "BACK") for f, a in (fwdr if fwdr and side == 1 else fwd)])
        if item and side == 1:
            item.parent, item.location = w, (0, -.16, -1.02)
            show(item, f0, f1)
    return root, head


def grow(root, pts):
    for a in range(3):
        keys(root, "scale", a, pts)
    return root


def fry(name="Fry", s=1.0):
    return build_boxes(name, [((0, 0, 0), (.15 * s, .66 * s, .15 * s), "yellow", .03 * s, None), ((0, -.30 * s, 0), (.152 * s, .08 * s, .152 * s), "bread", .02 * s, None)])


def carton(actor, *spans):
    b = [((0, 0, 0), (.40, .46, .26), "red", .03, None), ((0, .02, .135), (.20, .20, .02), "yellow", .01, None)] + [((-.15 + k * .06, .30 + .05 * (k * 3 % 4), -.06 + .12 * (k % 2)), (.055, .40, .055), "yellow", .01, None) for k in range(6)]
    return hold(build_boxes("Carton", b), actor, "Arm.L", (0, -.78, .14), (math.radians(-60), 0, 0), *spans)


def gavel():
    return build_boxes("Gavel", [((0, -.35, 0), (.10, .90, .10), "oak", .02, None), ((0, -.80, 0), (.30, .30, .56), "spruce", .05, None), ((0, -.80, .20), (.32, .32, .08), "gold", .02, None), ((0, -.80, -.20), (.32, .32, .08), "gold", .02, None)])


def wig(head, *spans):
    b = [((0, .06, 1.66), (1.00, .96, .26), "wool", .10, None), ((0, .50, 1.20), (.94, .20, 1.0), "wool", .08, None)] + [((q * .52, .14 + .1 * (j % 2), 1.50 - j * .24), (.28, .60, .25), "wool", .11, None) for q in (-1, 1) for j in range(5)] + [((q * .22, -.36, 1.74), (.34, .30, .24), "wool", .10, None) for q in (-1, 1)]
    o = build_boxes("Wig", b)
    o.parent = head
    return show(o, *spans)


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


def build_action_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, jax, dave, grandma = (cast[n] for n in ("milo", "jax", "dave", "grandma"))
    r = random.Random(4)
    # 1: the law lands
    X = PIER
    P = (X + .86, -2.05)
    bird("cop:stern", 0, 60, [(0, (*P, 1.0), "QUAD"), (4, (*P, 0), C)], s=.90, yaw=-20, siren=True, wings=((0, 120), (6, 60), (14, 12), (40, 12)), wingr=((0, 120), (6, 50), (14, 10)), fwd=((0, 0), (20, 0), (26, 80), (44, 60)), nod=((0, -14), (5, 16), (14, 0), (26, 6)), turn=((0, 0), (26, -8)), lean=((0, -8), (5, 16), (13, 0), (28, 12)))
    dust(4, (P[0], P[1] - .4, .1), 22, 2.1, .22, "cream")
    drops("pigeond", 12, 3, 1, (P[0], P[1] - .6, 2.4), (P[0], P[1] - 1.0, .3), (.07, .30, .05), (1.5, .4, .2), 1.4, 1, 26)
    for f0, f1, on in ((0, 120, 0), (712, SHORT, 712)):
        o = fry(s=1.0)
        if on:
            keyvec(o, "location", [(712, (X - .62, -3.50, 1.25), "QUAD"), (721, (X - .20, -3.72, .09), "QUAD"), (724, (X - .20, -3.72, .24), "QUAD"), (727, (X - .20, -3.72, .09), C)])
            keys(o, "rotation_euler", 2, [(712, 2.4, "SINE"), (727, .9, C)])
        else:
            o.location, o.rotation_euler = (X - .20, -3.72, .09), (0, 0, .9)
        show(o, f0, f1)
    carton(milo, (0, 120), (678, SHORT))
    # 2: one french fry
    bird("cop:stern", 60, 120, [(60, (*P, 0), C)], s=.90, yaw=-22, siren=True, wings=((60, 12),), fwd=((60, 0), (74, 0), (80, 62), (112, 62)), nod=((60, 0), (72, 26), (90, 26), (97, -4)), turn=((60, -6), (72, -26), (90, -26), (97, 0)), lean=((60, 4), (72, 14), (92, 14), (98, 16)))
    for k in range(3):
        for f in (74 + k * 14,):
            rays = build_boxes("Halo_rays", [((math.cos(a) * d, 0, math.sin(a) * d), (.07, .03, .07), "halo", .01, None) for a in (math.pi * q / 4 for q in range(8)) for d in (.44, .52)])
            rays.location = (X - .20, -3.80, .22)
            grow(rays, [(f, .5, "QUART"), (f + 10, 1.25, C)])
            show(rays, f, f + 10)
    # 3: six months on the wire
    X = WIRES
    wire = build_boxes("Wire", [((-4.4 + k * .2, 0, .014 * (k - 22) ** 2 * .05), (.22, .07, .07), "shadow", .01, None) for k in range(45)])
    keyvec(wire, "location", [(120, (X, -2.6, .95), C)] + [(144 + j * 4, (X, -2.6, .95 + z), "SINE") for j, z in enumerate((0, -.36, .22, -.16, .10, -.05, 0))])
    show(wire, 120, 186)
    hang = lambda dx, dy, z, a: [(a, (X + dx, -2.6 + dy, z), C)] + [(144 + j * 4, (X + dx, -2.6 + dy, z + q), "SINE") for j, q in enumerate((0, -.36, .22, -.16, .10, -.05, 0))]
    for k, dx in enumerate((-1.62, -1.12, .62)):
        body, _ = pigeon(120, 186, X + dx, -2.6, .96, (30, -20, -40)[k], 1.35, seed=k, peck=False)
        keyvec(body, "location", hang(dx, 0, .96, 120))
    bird("cop:stern", 140, 186, [(140, (X + 1.42, -2.5, 4.6), "QUAD"), (144, (X + 1.42, -2.5, .98), "SINE"), *[(148 + j * 4, (X + 1.42, -2.5, .98 + q), "SINE") for j, q in enumerate((-.36, .22, -.16, .10, -.05, 0))]], s=.62, yaw=-30, siren=True, wings=((140, 120), (146, 80), (156, 14)), fwdr=((140, 0), (164, 0), (170, 60)), turn=((140, 0), (160, 0), (166, -30)), nod=((140, 0), (145, 26), (156, 6)))
    for k in range(10):
        pigeon(120, 186, X - 4.0 + k * .82, -1.2, 2.80, r.uniform(-40, 40), 1.1, seed=k + 9)
    drops("pigeond", 8, 144, 1, (X + 1.3, -2.9, 1.6), (X + 1.0, -3.2, -1.5), (.05, .22, .04), (1.0, .3, .3), 1.0, 2, 26)
    # 4: gluten-free
    X = BAKERY
    loaf = [((0, 0, 0), (.40, .86, .36), "bread", .10, None)] + [((0, -.28 + k * .26, .19), (.30, .07, .04), "cream", .01, None) for k in range(3)] + [((.21, 0, 0), (.03, .52, .26), "white", .01, None)]
    hold(build_boxes("Loaf", loaf), jax, "Arm.L", (0, -.80, .16), (math.radians(-70), 0, 0), 186, 218)
    P = (X + .86, -2.1)
    chew = [(212 + j * 3, (6, 14)[j % 2]) for j in range(6)]
    bird("cop:sleepy", 186, 232, [(186, (*P, 0), C)], s=.88, yaw=-26, siren=True, wings=((186, 10),), fwd=((186, 20), (208, 20), (212, 60), (228, 60)), nod=((186, 4), (204, 4), (209, 30), *chew), lean=((186, 0), (204, 0), (209, 18), (214, 4)), turn=((186, -8),))
    bird("cop:rage", 232, 252, [(232, (*P, 0), C)], s=.88, yaw=-26, siren=True, wings=((232, 60), (238, 110), (246, 80)), nod=((232, 30), (236, -12), (240, 8)), lean=((232, 0), (236, -12), (240, 18)), turn=((232, -8),))
    drops(("bread", "cream"), 26, 232, 1, (P[0] - .45, -2.95, 2.55), (X - .7, -3.3, .1), (.11, .11, .11), (.9, .35, .05), .5, 4, 12)
    show(build_boxes("Label", [((X - .98, -.60, 2.28), (1.30, .06, .62), "white", .03, None)] + [((p[0], -.65, p[2]), d, "green", v, u) for p, d, _, v, u in sign("GF", X - .98, 0, 2.28, .085)]), 186, 252)
    # 5: the queen of the park
    X = PARK
    for s in (-1, 1):
        bird("suit", 252, 318, [(252, (X + .35 + s * 1.72 + (.12 if s < 0 else 0), -1.15, 0), C)], s=.68, yaw=-s * 14, wings=((252, 6),), nod=((252, 0), (284 + s * 3, 0), (290 + s * 3, 34), (304, 34), (311, 0)), turn=((252, 0), (268, s * 20), (276, 0)))
    for k in range(13):
        a = math.pi * (k + .5) / 13
        pigeon(252, 318, X + .30 + 1.75 * math.cos(a), -3.35 - .75 * math.sin(a) + .3 * (k % 2), 0, math.degrees(math.atan2(-.0 - 1.75 * math.cos(a), 1.2)) + 180, 1.15, seed=k)
    drops(("petal", "bread"), 34, 258, 1, (X + .72, -2.75, 1.55), (X + .3, -3.7, .04), (.07, .07, .05), (1.2, .4, .01), .5, 5, 12)
    crown = [((0, .57, 0), (.58, .14, .58), "gold", .02, None)] + [((q * .23, .72, t * .23), (.12, .22, .12), "gold", .02, None) for q in (-1, 1) for t in (-1, 1)] + [((0, .72, .25), (.12, .26, .10), "gold", .02, None), ((0, .60, .30), (.10, .10, .04), "red", .02, None)]
    hold(build_boxes("Crown", crown), grandma, "Head", (0, .02, 0), (0, 0, 0), (252, 318))
    # 6: undercover
    X = SUBWAY
    suit = [((0, .52, .0), (.62, .16, .60), "pigeon", .06, None), ((0, .27, -.26), (.62, .58, .10), "pigeon", .04, None), ((0, .58, .36), (.18, .11, .26), "metalb", .03, None), ((0, .66, .30), (.20, .07, .08), "white", .02, None)] + [((q * .285, .26, -.02), (.08, .56, .50), "pigeon", .03, None) for q in (-1, 1)] + [((q * .17, .70, .20), (.17, .17, .17), "carrot", .05, None) for q in (-1, 1)] + [((q * .17, .70, .29), (.08, .09, .03), "shadow", .005, None) for q in (-1, 1)]
    hold(build_boxes("Heart_hood", suit), milo, "Head", (0, 0, 0), (0, 0, 0), 318, 390)
    hold(build_boxes("Heart_belly", [((0, .34, .0), (.60, .66, .48), "pigeon", .10, None), ((0, .20, -.36), (.34, .12, .40), "pigeond", .04, None)]), milo, "Torso", (0, 0, 0), (0, 0, 0), 318, 390)
    for b in ("Arm.L", "Arm.R"):
        hold(build_boxes("Heart_wing", [((0, -.32, 0), (.28, .62, .34), "pigeond", .05, None), ((0, -.56, 0), (.29, .07, .35), "metalb", .01, None)]), milo, b, (0, 0, 0), (0, 0, 0), 318, 390)
    B = (X + .50, -3.4)                                     # where the bagel lands
    flock = ((-1.55, -1.5, .50), (.10, -1.2, .50), (1.55, -1.9, .56), (.85, -2.6, .50))
    for k, (dx, y, s) in enumerate(flock):
        q = (X + dx, y)
        look = math.degrees(math.atan2(B[0] - q[0], -(B[1] - q[1])))
        over = (B[0] + (-.55, -.15, .55, .25)[k], B[1] + (.30, .55, .30, -.05)[k])
        z = (.0, .55, .0, .9)[k]
        bird("cop:stern" if k == 2 else "plain:sleepy", 318, 356, [(318, (q[0] - .55, q[1], 0), L), (344, (*q, 0), C)], s=s, yaw=((318, 34), (344, 34), (350, look)), walk=((318, 344),), siren=k == 2, wings=((318, 6),), turn=((318, -30), (344, -30), (349, 0)))
        bird("cop:shock" if k == 2 else "plain:shock", 356, 390, [(356, (*q, 0), C), (366 + k, (*q, 0), "QUART"), (371 + k, ((q[0] + over[0]) / 2, (q[1] + over[1]) / 2, 1.5), "QUAD"), (376 + k, (*over, z), C)], s=s, yaw=look, siren=k == 2, wings=((356, 6), (366 + k, 6), (371 + k, 120), *((377 + j * 3, (110, 60)[j % 2]) for j in range(5))), nod=((356, 0), (360, -14), (374, 30), *((378 + j * 3, (50, 10)[j % 2]) for j in range(4))))
    bagel = build_boxes("Bagel", [((.27 * math.cos(a), .27 * math.sin(a), 0), (.26, .26, .22), "bread", .08, None) for a in (math.pi * k / 7 for k in range(14))] + [((.27 * math.cos(a), .27 * math.sin(a), .12), (.05, .05, .03), "cream", .005, None) for a in (math.pi * k / 11 for k in range(22))])
    keyvec(bagel, "location", [(341, (X + 1.9, -4.0, 3.4), "QUAD"), (348, (*B, .14), "QUAD"), (352, (*B, .75), "QUAD"), (356, (*B, .14), "QUAD"), (359, (*B, .34), "QUAD"), (362, (*B, .14), C)])
    keys(bagel, "rotation_euler", 0, [(341, -5.2, L), (356, 0, C)])
    show(bagel, 341, 376)
    dust(375, (*B, .3), 26, 1.8, .18, "wool2")
    drops(("pigeond", "pigeon"), 26, 373, 0, (B[0], B[1] - .2, .8), (B[0] - .2, B[1] - .4, .3), (.07, .26, .04), (1.6, .4, .2), 2.4, 6, 24)
    # 7-10: the court
    X = COURT
    G = (X + .70, -1.02, .78)
    for a, b in ((390, 450), (450, 510), (510, 564), (564, 606), (606, 678), (1338, 1440)):
        for k in range(5):
            pigeon(a, b, X - 2.95 + k * .46, -.88, 1.10, 20 + k * 4, 1.45, seed=k, peck=False)
    root, head = bird("goose:sleepy", 390, 450, [(390, G, C)], s=.92, yaw=((390, 180), (398, 180), (412, -16)), item=gavel(), wingr=((390, 10),), fwdr=((390, 20), (416, 20), (422, 118), (427, 50), (432, 100), (436, 50)), nod=((390, 0), (422, -6), (427, 12), (440, 18)), turn=((390, 0), (438, 0), (444, -10)))
    wig(head, 390, 450)
    root, head = bird("goose:sleepy", 450, 498, [(450, G, C)], s=.92, yaw=-20, item=gavel(), fwdr=((450, 50),), nod=((450, 10), (456, 22), (460, 14), (464, 24), (468, 16), (476, 26)), turn=((450, -10),), lean=((450, 0), (474, 8)))
    wig(head, 450, 498)
    root, head = bird("goose:shock", 498, 510, [(498, G, C)], s=.92, yaw=-20, item=gavel(), fwdr=((498, 50),), nod=((498, 26), (502, -8)), turn=((498, -10),))
    wig(head, 498, 510)
    root, head = bird("goose:rage", 510, 564, [(510, G, C)], s=.92, yaw=-18, item=gavel(), wings=((510, 20), (518, 130), *((522 + j * 4, (100, 130)[j % 2]) for j in range(10))), fwdr=((510, 50),), wingr=((510, 10), (518, 120), *((522 + j * 4, (130, 100)[j % 2]) for j in range(10))), nod=((510, 0), (516, -12), (521, 34), *((526 + j * 5, (20, 36)[j % 2]) for j in range(7))), lean=((510, 0), (520, 14)))
    grow(root, [(510, .92, "BACK"), (520, 1.04, C)])
    w = wig(head, 510, 516)
    w = build_boxes("Wig_loose", [((0, 0, 0), (1.0, .96, .5), "wool", .12, None)] + [((q * .50, 0, -.1 - j * .24), (.30, .64, .25), "wool", .11, None) for q in (-1, 1) for j in range(3)])
    keyvec(w, "location", [(516, (G[0], G[1] - .2, 4.1), "QUART"), (524, (G[0] - .5, -2.2, 5.0), "QUAD"), (536, (X - 1.02, -3.0, 2.04), C)])
    keys(w, "rotation_euler", 1, [(516, 0, L), (536, -math.pi * 2 + .14, C)])
    show(w, 516, 564)
    drops("wool2", 24, 516, 1, (G[0], -1.9, 3.6), (G[0] - .2, -3.0, .4), (.06, .24, .05), (1.8, .5, .3), 1.2, 7, 28)
    root, head = bird("goose:stern", 564, 606, [(564, G, C)], s=.92, yaw=-16, item=gavel(), fwdr=((564, 130), (570, 45), (576, 80), (580, 45)), nod=((564, -8), (570, 18), (584, 8)), turn=((564, 0), (586, 0), (590, -14)))
    wig(head, 564, 606)
    dust(570, (X + .95, -2.3, 2.0), 12, 1.2, .13, "spark")
    bird("cop:stern", 576, 606, [(576, (X - .92, -2.35, 5.2), "QUAD"), (582, (X - .92, -2.35, 0), C)], s=.80, yaw=6, siren=True, wings=((576, 120), (584, 70), (590, 26)), fwd=((576, 0), (584, 40), (590, 74)), nod=((576, 0), (583, 26), (590, 14)))
    dust(582, (X - .9, -2.8, .1), 14, 1.6, .18, "wool2")
    # 11: he's with me
    root, head = bird("goose:shock", 606, 678, [(606, G, C)], s=.92, yaw=((606, -16), (618, -16), (624, 14), (650, 4)), item=gavel(), fwdr=((606, 45),), nod=((606, 0), (616, -8), (650, -8), (658, 40), (672, 34)), turn=((606, 0), (616, 16), (652, 0)), wings=((606, 8),))
    wig(head, 606, 678)
    bird("suit", 606, 678, [(606, (X + 3.9, -2.6, 0), L), (636, (X + 1.75, -2.55, 0), C)], s=.68, yaw=((606, -70), (634, -70), (642, -14)), walk=((606, 636),))
    glow = build_boxes("Heart_door", [((0, 0, 0), (.9, 5.4, .012), "halo", .001, None)])
    glow.location, glow.rotation_euler = (X + 1.6, -3.6, .012), (0, 0, .5)
    keys(glow, "scale", 0, [(606, .05, "QUART"), (616, 1.0, C)])
    show(glow, 606, 678)
    # 12: free, and one french fry
    X = PIER
    shade = build_boxes("Shade", [(p, d, "shadow", .004, None) for p, d, *_ in puck_flat()])
    shade.location = (X + .86, -2.35, .012)
    grow(shade, [(724, .15, "QUAD"), (743, 1.0, C)])
    show(shade, 724, SHORT)
    P = (X + .86, -2.05)
    bird("cop:stern", 734, SHORT, [(734, (*P, 5.6), "QUAD"), (743, (*P, 1.3), C)], s=.90, yaw=-20, siren=True, wings=((734, 150), (743, 122)), nod=((734, 10), (743, -8)))
    drops(("yellow", "red", "kidtop", "lime"), 20, 680, 1, (X, -2.6, 4.9), (X, -2.8, .05), (.11, .02, .11), (1.7, .5, 0), .4, 8, 44)


def puck_flat():
    return [((0, 0, 0), (1.9, 1.06, .01)), ((0, 0, 0), (1.52, 1.56, .009)), ((0, 0, 0), (1.03, 1.9, .008))]


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, girl = cast["milo"], cast["girl"]
    # --- the parking ticket
    X = LOT
    car = build_boxes("Car", car_boxes("red"))
    car.location = (X + .62, -1.35, 0)
    keys(car, "location", 2, [(744, 0, C), (748, 0, "SINE"), (750, -.10, "SINE"), (754, .05, "SINE"), (758, 0, C)])
    show(car, 744, 840)
    Q = (X + .62, -1.05)
    pad = build_boxes("Pad", [((0, 0, 0), (.44, .07, .56), "white", .02, None), ((0, 0, .26), (.46, .09, .10), "shadow", .02, None)])
    bird("cop:stern", 744, 818, [(744, (*Q, 2.6), "QUAD"), (748, (*Q, 1.46), C)], s=.70, yaw=((744, -20), (784, -20), (793, 180)), siren=True, wings=((744, 110), (752, 12)), nod=((744, 10), (749, 24), (756, 6), (768, 20), (776, 6)), turn=((744, 0), (756, -14), (784, 0), (800, 0), (806, 60)), lean=((744, 0), (796, 0), (800, 22), (805, 8)), fwdr=((744, 40),), item=pad)
    bird("cop:stern", 818, 840, [(818, (*Q, 1.46), "QUAD"), (830, (X + 1.6, -1.0, 6.5), C)], s=.70, yaw=160, siren=True, wings=[(818 + j * 3, (130, 50)[j % 2]) for j in range(8)])
    white = lambda s: [((0, 0, 0), (.80 * s, .60 * s, .07), "white", .03, None), ((.36 * s, .20 * s, 0), (.40 * s, .30 * s, .06), "white", .03, None), ((-.38 * s, -.14 * s, 0), (.36 * s, .34 * s, .06), "white", .03, None), ((.10 * s, -.38 * s, 0), (.20 * s, .40 * s, .06), "white", .03, None), ((-.05 * s, 0, .03), (.20 * s, .18 * s, .04), "pigeond", .02, None)]
    blob = build_boxes("Drop_blob", [((0, 0, 0), (.30, .30, .44), "white", .12, None)])
    keyvec(blob, "location", [(800, (X + .62, -1.75, 2.1), "QUAD"), (805, (X + .62, -2.55, .95), C)])
    show(blob, 800, 805)
    s1 = build_boxes("Splat", white(1.35))
    s1.location = (X + .60, -2.52, .95)
    grow(s1, [(805, .3, "BACK"), (810, 1.0, C)])
    show(s1, 805, 840)
    s2 = build_boxes("Splat_front", [((p[0], p[2], p[1]), (d[0], d[2], d[1]), m, v, u) for p, d, m, v, u in white(.8)])
    s2.location = (X + .30, -3.10, .72)
    show(s2, 806, 840)
    drops("white", 14, 805, 0, (X + .6, -2.7, 1.0), (X + .2, -3.3, .05), (.10, .10, .10), (1.3, .4, 0), .8, 9, 13)
    # --- walking without bobbing
    X = CROSS
    bird("cop:stern", 866, 942, [(866, (X + .95, -1.95, 5.2), "QUAD"), (871, (X + .95, -1.95, 0), C)], s=.84, yaw=-24, siren=True, wings=((866, 120), (873, 40), (880, 10)), wingr=((866, 120), (873, 40), (880, 10)), fwd=((866, 0), (876, 86), (888, 86), (894, 10)), nod=((866, 0), (872, 26), (880, 4)), bob=((896, 936),), turn=((866, 0), (876, -8)))
    dust(871, (X + .95, -2.4, .1), 16, 1.8, .20, "concrete")
    for k, (x, y, d) in enumerate(((-2.6, -.6, 1), (2.9, .0, -1), (-3.4, .5, 1))):
        pigeon(840, 942, X + x, y, 0, 0, 1.6, to=(X + x + d * 4.2, y), seed=k)
    # --- the cat is a dog now
    X = FISH
    bone = build_boxes("Bone", [((0, 0, 0), (.62, .15, .15), "white", .04, None)] + [((q * .32, 0, t * .10), (.20, .18, .20), "white", .06, None) for q in (-1, 1) for t in (-1, 1)])
    bird("cat:sleepy", 942, 990, [(942, (X + .30, -1.05, .62), C)], s=.92, yaw=-6, legs=False, wings=((942, 14),), wingr=((942, 20), (956, 20), (962, 130), *((966 + j * 4, (110, 140)[j % 2]) for j in range(5))), turn=((942, 0), (952, -24), (960, 0)), nod=((942, 4),))
    bird("cat:shock", 990, 1038, [(990, (X + .30, -1.05, .62), C)], s=.92, yaw=-6, legs=False, wings=((990, 14),), turn=((990, 0), (994, 22), (1010, 22), (1014, -20)), nod=((990, 4), (1012, 4), (1015, -16), (1018, 10), (1022, -16), (1025, 6)))
    bird("cop:stern", 984, 1038, [(984, (X + 3.6, -.55, 0), L), (1008, (X + 1.75, -.55, 0), C)], s=.80, yaw=((984, -90), (1006, -90), (1012, -50)), walk=((984, 1008),), siren=True, nod=((984, 0), (1012, 0), (1018, 16)))
    show(build_boxes("Dog_sign", [((X + .30, -2.56, .56), (1.75, .07, .78), "white", .04, None)] + [((p[0], -2.61, p[2]), d, "red", v, u) for p, d, _, v, u in sign("DOG", X + .30, 0, .56, .105)]), 942, 1038)
    show(at(bone, X + 1.45, -2.2, 1.30, 24, 942, 1038), 942, 1038)
    # --- nine-one-one
    X = BRIDGE
    hold(build_boxes("Handset", [((0, 0, 0), (.13, .46, .12), "shadow", .03, None), ((0, .20, .06), (.17, .15, .18), "shadow", .04, None), ((0, -.20, .06), (.17, .15, .18), "shadow", .04, None)]), milo, "Arm.R", (.02, -.72, .10), (math.radians(20), 0, 0), 1038, 1128)
    bird("op:sleepy", 1038, 1128, [(1038, (X + 1.16, -1.75, 0), C)], s=.86, yaw=((1038, 0), (1090, 0), (1098, -26)), wings=((1038, 8),), nod=((1038, 0), (1066, 0), (1070, -14), (1076, 14), (1082, 0)), turn=((1038, 0), (1064, 0), (1068, -10), (1088, 0), (1096, -8)))
    show(build_boxes("Desk", [((X + 1.16, -2.75, .46), (1.5, .5, .92), "copblue", .05, None), ((X + 1.16, -2.78, .95), (1.6, .62, .08), "white", .03, None), ((X + 1.0, -2.80, 1.06), (.46, .24, .14), "metalb", .03, None)] + [((X + .88 + q * .12, -2.90, 1.15), (.08, .06, .04), ("litred", "litgreen", "yellow")[q], .01, None) for q in range(3)]), 1038, 1128)
    # --- the helicopter
    X = ROOFS
    keyvec(bpy.data.objects["Roof_tops"], "location", [(0, (X, 0, 0), C), (1128, (X + 9, 0, 0), L), (1218, (X - 7, 0, 0), "QUART"), (1236, (X - 8.6, 0, 0), C)])
    z = [(1128 + j * 6, (X + (1.05 if j < 13 else .1), -1.9, 1.50 + .16 * (j % 2) + (0 if j < 13 else .35 * (j - 12))), "SINE") for j in range(19)]
    root, head = bird("heli:stern", 1128, 1236, z, s=.74, yaw=-28, siren=False, wings=((1128, 20), (1200, 20), (1206, 40)), fwd=((1128, 40), (1200, 40), (1206, 76)), nod=((1128, 18), (1206, 24)), turn=((1128, -8), (1160, 6), (1190, -8)), lean=((1128, 10),))
    prop = build_boxes("Bird_prop", [((0, 0, 0), (2.5, .22, .05), "metalb", .02, None), ((0, 0, 0), (.22, 2.5, .05), "metalb", .02, None), ((0, 0, .03), (.20, .20, .10), "red", .03, None)] + [((q * 1.15, 0, .01), (.24, .23, .05), "yellow", .02, None) for q in (-1, 1)] + [((0, q * 1.15, .01), (.23, .24, .05), "yellow", .02, None) for q in (-1, 1)])
    prop.parent, prop.location = head, (0, 0, 1.78)
    keys(prop, "rotation_euler", 2, [(1128, 0, L), (1236, 62.0, C)])
    show(prop, 1128, 1236)
    for f in range(1130, 1204, 9):
        dust(f, (X - 1.1, -2.9, .1), 4, .8, .12, "concrete", f)
    # --- the cellmate
    X = CELL
    bird("hen:sleepy", 1236, 1300, [(1236, (X + .98, -1.98, .12), C)], s=.80, yaw=-18, legs=False, wings=((1236, 8),), turn=((1236, 14), (1252, 14), (1258, -18)), nod=((1236, 0), (1262, 0), (1265, 14), (1268, 0), (1272, 12), (1275, 0)))
    bird("hen:stern", 1300, 1338, [(1300, (X + .98, -1.98, .12), "SINE"), (1312, (X + .62, -2.05, .12), C)], s=.80, yaw=-26, legs=False, wings=((1300, 8),), turn=((1300, -18),), nod=((1300, 0), (1310, 22)), lean=((1300, 0), (1312, 14)))
    hat = lambda actor: hold(build_boxes("Heart_hat", [((0, .50, 0), (.54, .10, .54), "shadow", .02, None), ((0, .58, 0), (.52, .08, .52), "white", .02, None), ((0, .66, 0), (.50, .08, .50), "shadow", .02, None)]), actor, "Head", (0, 0, 0), (0, 0, 0), 1236, 1338)
    hat(milo)
    # --- my lawyer
    X = COURT
    G = (X + .70, -1.02, .78)
    root, head = bird("goose:sleepy", 1338, 1402, [(1338, G, C)], s=.92, yaw=-6, item=gavel(), fwdr=((1338, 50),), nod=((1338, 14), (1360, 20)), turn=((1338, 0), (1356, -10), (1376, 4)))
    wig(head, 1338, 1402)
    root, head = bird("goose:shock", 1402, 1440, [(1402, G, C)], s=.92, yaw=-6, item=gavel(), fwdr=((1402, 50),), nod=((1402, 20), (1407, -6), (1422, 22)), turn=((1402, 4),))
    wig(head, 1402, 1440)
    show(build_boxes("Pedestal", [((X - .02, -3.35, .42), (.46, .46, .84), "white", .04, None), ((X - .02, -3.35, .88), (.60, .60, .09), "stone", .03, None)]), 1338, 1440)
    o = fry(s=.9)
    keyvec(o, "location", [(1338, (X - .02, -3.35, 1.02), C), (1396, (X - .02, -3.35, 1.02), "QUART"), (1401, (X + .40, -3.30, 1.75), C)])
    o.rotation_euler = (0, 0, 1.3)
    show(o, 1338, 1401)
    case = build_boxes("Briefcase", [((0, 0, -.22), (.18, .74, .52), "beard", .05, None), ((0, 0, .08), (.08, .28, .10), "shadow", .02, None), ((0, -.38, -.18), (.06, .04, .10), "gold", .01, None)])
    bird("gull:sleepy", 1338, 1440, [(1338, (X + 1.05, -2.95, 0), C)], s=.62, yaw=((1338, 0), (1352, 0), (1360, -42), (1408, -42), (1416, 0)), item=case, wings=((1338, 10), (1346, 100), (1356, 60), (1368, 90), (1378, 10)), nod=((1338, 0), (1350, -8), (1360, 0), (1388, 0), (1394, 58), (1400, -30), (1404, 10), (1408, -20), (1412, 0)), turn=((1338, 0), (1376, 0), (1382, 40), (1387, -40), (1391, 0)), lean=((1338, 0), (1388, 0), (1394, 26), (1400, -8), (1412, 0)))


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (PIER, WIRES, BAKERY, COURT, CELL, PARK, SUBWAY, LOT, CROSS, FISH, BRIDGE, ROOFS)]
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
    S(0, PIER, -8.4, 2.0, .3, -2.4, 2.05, fs=10, shake=((3, 18, .20),)),
    S(60, PIER, -8.0, 2.0, .5, -2.4, 1.95, fs=10),
    S(120, WIRES, -8.0, 2.0, .4, -2.4, 1.90, fs=10, focus="dave", who=("dave",), shake=((144, 158, .14),)),
    S(186, BAKERY, -8.2, 2.0, .4, -2.4, 1.95, fs=10, focus="jax", who=("jax",)),
    S(252, PARK, -7.5, 2.0, .4, -2.4, 1.75, fs=10, focus="grandma", who=("grandma",)),
    S(318, SUBWAY, -8.2, 1.9, .4, -2.4, 1.75, fs=10, who=("milo@318-372",)),
    S(390, COURT, -8.6, 2.1, .5, -2.4, 2.25, fs=10),
    S(450, COURT, -8.2, 2.1, .5, -2.4, 2.20, fs=10),
    S(510, COURT, -8.2, 2.1, .2, -2.4, 2.20, fs=10, shake=((516, 545, .10),)),
    S(564, COURT, -8.0, 2.1, .3, -2.4, 2.15, fs=10, shake=((570, 580, .16),)),
    S(606, COURT, -8.4, 2.1, .5, -2.4, 2.10, fs=10, who=("milo", "grandma@640-678")),
    S(678, PIER, -8.2, 2.0, -.2, -2.4, 2.00, fs=10),
    # the extra scenes of the TikTok version
    S(744, LOT, -8.2, 2.0, .4, -2.4, 1.85, fs=10, focus="girl", who=("girl",)),
    S(840, CROSS, -8.4, 1.9, .4, -2.4, 1.95, fs=10, focus="boss", who=("boss@864-942",)),
    S(942, FISH, -8.2, 2.1, .5, -2.4, 1.95, fs=10),
    S(1038, BRIDGE, -8.4, 2.0, .4, -2.4, 2.15, fs=10),
    S(1128, ROOFS, -8.6, 1.9, .4, -2.4, 2.10, fs=10),
    S(1236, CELL, -8.0, 2.0, .5, -2.4, 1.85, fs=10),
    S(1338, COURT, -8.2, 2.1, .5, -2.4, 2.05, fs=10),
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
    mp4_settings(sc, out / "in_this_town_pigeon_cops.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_pigeon_cops_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_pigeon_cops.blend"))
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
