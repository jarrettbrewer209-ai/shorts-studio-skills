"""In This Town: "You can't break your resolution" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, seventeen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with eight more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_resolution_ball.py -- --version tiktok --out renders
    blender -b -P in_this_town_resolution_ball.py -- --version shorts --out renders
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
    00.00-02.55  In this town, you can't break your New Year's resolution.
    02.80-05.30  I said no more donuts, and I lasted about nine minutes.
    05.55-08.05  If you break it, the big ball drops right on your head.
    08.30-11.80  * I tried a donut in the bath, with the door locked, and it came in through the roof.
    12.05-15.05  My boss said he'd be nicer, and he didn't even finish the sentence.
    15.30-18.55  * Jax said he'd read more books, and he really thought a stop sign would count.
    18.80-22.55  * Dave joined a gym. He took one picture outside, and went right back home.
    22.80-25.80  The mayor promised to fix the roads, so now we don't have a city hall.
    26.05-29.80  * Grandma said she'd slow down, but the ball still can't catch her. Nobody can.
    30.05-33.05  * My date said no more weird guys, and it dropped before I even sat down.
    33.30-36.05  Now mine follows me everywhere, because it doesn't trust me.
    36.30-40.05  * So I bought an umbrella. That was it. That was the whole plan.
    40.30-43.05  * Then I ate a bagel, and it had to come all the way down here to check.
    43.30-46.30  So I got smart. I promised I'd get hit by the ball today.
    46.55-49.80  If it drops, I kept my promise. If it doesn't, I broke it.
    50.05-53.30  * The mayor brought it a chalkboard to work it out, and that just made it worse.
    53.55-56.05  It thought about it so long, it was New Year's again.
    56.30-59.80  So we all needed a new one, and I panicked. I said, no more donuts.

VOICEOVER, SHORTS
    00.00-02.55  In this town, you can't break your New Year's resolution.
    02.80-05.30  I said no more donuts, and I lasted about nine minutes.
    05.55-08.05  If you break it, the big ball drops right on your head.
    08.30-11.30  My boss said he'd be nicer, and he didn't even finish the sentence.
    11.55-14.55  The mayor promised to fix the roads, so now we don't have a city hall.
    14.80-17.55  Now mine follows me everywhere, because it doesn't trust me.
    17.80-20.80  So I got smart. I promised I'd get hit by the ball today.
    21.05-24.30  If it drops, I kept my promise. If it doesn't, I broke it.
    24.55-27.05  It thought about it so long, it was New Year's again.
    27.30-30.80  So we all needed a new one, and I panicked. I said, no more donuts.
  The last shot ends the way the first one starts: it is already on its way down.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 198), (744, 834), (198, 276), (834, 1014), (276, 354), (1014, 1188), (354, 426), (1188, 1356), (426, 588), (1356, 1440), (588, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_resolution_ball.py", description="Build and render the short.")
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
PLAZA, KITCH, STREET, OFFICE, CITYH, ELEV, ROOF, BEACH, PARK = -960, -840, -720, -600, -480, -360, -240, -120, 0
BATH, CROSS, GYM, ROAD, CAFE, SUBURB, BAKERY, CLASS = 120, 240, 360, 480, 600, 720, 840, 960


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
    ob.location = (PLAZA - 3, 40, 0)
    for x, y, z in ((KITCH + 3, 34, -6), (STREET + 4, 44, 0), (ROOF + 3, 30, -14), (PARK - 4, 44, 0), (CROSS + 2, 46, 0), (GYM - 5, 46, 0), (ROAD + 2, 70, 0), (CAFE + 4, 40, 0), (SUBURB - 2, 44, 0)):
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


def holed(X, y, wall, x0, x1, z0, z1, floor):
    """A room whose back wall has a real window in it: you can see what is outside."""
    b = [((X, -5, -.1), (14, 11 + 2 * y, .2), floor, .01, None), ((X - 7 + (x0 + 7) / 2, y, 6), (x0 + 7, .4, 12), wall, .01, None), ((X + 7 - (7 - x1) / 2, y, 6), (7 - x1, .4, 12), wall, .01, None)]
    c, w = X + (x0 + x1) / 2, x1 - x0
    b += [((c, y, z0 / 2), (w, .4, z0), wall, .01, None), ((c, y, (z1 + 12) / 2), (w, .4, 12 - z1), wall, .01, None), ((X, y - .24, .14), (14, .08, .28), "white", .02, None)]
    return b + [((X + q, y - .1, (z0 + z1) / 2), (.20, .5, z1 - z0 + .2), "white", .03, None) for q in (x0, x1)] + [((c, y - .1, z), (w + .3, .5, .20), "white", .03, None) for z in (z0, z1)]


def banner(X, y, z, w=7.4):
    """NEW YEAR between two poles."""
    return [((X, y, z), (w, .10, 1.5), "red", .03, None), ((X, y - .02, z + .78), (w + .1, .14, .12), "gold", .03, None), ((X, y - .02, z - .78), (w + .1, .14, .12), "gold", .03, None)] + sign("NEW YEAR", X, y - .10, z, .19, "white") + [((X + s * (w / 2 + .15), y + .05, (z + 1) / 2), (.22, .22, z + 1), "metalb", .04, None) for s in (-1, 1)]


def house(X, y, wall, roof, w=8.0, h=4.6):
    b = [((X, y, h / 2), (w, 4, h), wall, .04, None)] + [((X, y, h + .25 + k * .5), (w + .9 - k * 1.6, 4.6 - k * .3, .52), roof, .05, None) for k in range(4)]
    return b + [((X + .2, y - 2.05, 1.25), (1.3, .12, 2.5), "oak", .03, None)] + window(X - 2.3, y - 2.02, 2.3, 1.6, 1.6) + window(X + 2.6, y - 2.02, 2.3, 1.6, 1.6)


def build_sets():
    r = random.Random(31)
    p = []
    # --- the square: where it happens first, and where it happens again
    X = PLAZA
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None), ((X, -1.5, -.03), (9, 9, .08), "concrete", .02, None)] + shops(X, 13, 3, 0) + banner(X + .6, 4.0, 5.3) + lamp(X - 4.6, 2.0) + lamp(X + 5.6, 2.0)
    tree(p, X - 6.8, 5.4, r, "leaves_pink", 1.4)
    tree(p, X + 7.8, 6.0, r, "leaves", 1.5)
    # --- the kitchen at night. Well, at nine past twelve
    X = KITCH
    p += holed(X, 1.4, "mint", -.35, 3.15, 1.7, 4.9, "checker") + [((X, 12, -.1), (60, 20, .2), "meadow", .01, None)]
    p += [((X - 2.9, .6, 1.5), (1.5, 1.3, 3.0), "white", .08, None), ((X - 2.25, -.1, 1.7), (.08, .08, .9), "metal", .02, None), ((X + 1.5, .6, .6), (4.0, 1.2, 1.2), "teal", .04, None), ((X + 1.5, .55, 1.25), (4.2, 1.35, .12), "white", .03, None)] + disc(X - 1.45, 1.12, 4.3, 1.0, .10, "white", .03) + [((X - 1.45, 1.04, 4.46), (.07, .04, .34), "shadow", .01, None), ((X - 1.32, 1.04, 4.36), (.28, .04, .07), "red", .01, None)]
    p += [((X - .30, -3.75, .82), (1.7, .8, .10), "oak", .03, None)] + [((X - .30 + s * .72, -3.75, .39), (.12, .12, .78), "oak", .02, None) for s in (-1, 1)]
    # --- an ordinary street
    X = STREET
    p += [((X, 5, -.1), (120, 60, .2), "asphalt", .01, None), ((X, 7.2, .02), (60, 8, .16), "concrete", .02, None)] + [((X - 4 + k * 1.3, -1.6, .01), (.7, 6.5, .03), "white", .005, None) for k in range(7)] + shops(X, 12, 3, 2) + lamp(X - 4.2, 4.0) + lamp(X + 5.0, 4.0)
    tree(p, X + 7.0, 5.5, r, "leaves", 1.4)
    # --- the office
    X = OFFICE
    p += room(X, "cream", "roof_blue", 2.0) + window(X - 1.9, 1.74, 4.2, 1.8, 2.0) + [((X + 1.4, 1.72, 4.5), (3.0, .10, 1.9), "white", .04, None)] + [((X + .4 + k * .5, 1.64, 3.85 + k * .13), (.34, .06, .3 + k * .26), ("red", "carrot", "yellow", "lime", "kidtop")[k], .02, None) for k in range(5)]
    p += [((X - 2.9, .9, .5), (1.5, .9, 1.0), "white", .04, None), ((X - 2.9, .9, 1.05), (1.6, 1.0, .08), "oak", .02, None), ((X - 2.9, 1.0, 1.45), (.9, .10, .62), "metalb", .03, None), ((X - 2.9, .94, 1.45), (.78, .04, .50), "screen", .01, None), ((X + 3.8, 1.0, .4), (.6, .6, .8), "carrot", .05, None), ((X + 3.8, 1.0, 1.3), (1.0, .9, 1.1), "leaves", .12, None)]
    # --- in front of the city hall
    X = CITYH
    p += [((X, 8, -.1), (120, 70, .2), "meadow", .01, None), ((X + .6, 4, -.02), (7, 26, .08), "stone", .02, None)] + [((X + .2 + q, y, .03), (w, w * .8, .04), "asphalt", .03, None) for q, y, w in ((-1.6, -1.0, .9), (.4, .6, 1.3), (2.6, -.6, .8), (-.6, 3.0, 1.1))] + [((X + .2 + q, y, .05), (w * .6, w * .5, .03), "shadow", .02, None) for q, y, w in ((-1.6, -1.0, .9), (.4, .6, 1.3), (2.6, -.6, .8), (-.6, 3.0, 1.1))]
    for q in (-7.5, 9.0):
        tree(p, X + q, 9.0, r, "leaves", 1.6)
    # --- going up
    X = ELEV
    p += [((X, -4, -.1), (6, 10, .2), "checker", .01, None), ((X + .4, 0, 3), (6.4, .3, 6), "metal", .02, None), ((X + .4, -.2, 1.25), (5.4, .14, .14), "gold", .04, None), ((X + .4, -.16, .14), (6, .08, .28), "metalb", .02, None)] + [((X - 2.35, -2, 3), (.3, 6, 6), "roof_red", .02, None), ((X + 3.25, -2, 3), (.3, 6, 6), "roof_red", .02, None)] + [((X + .4 + q, -.17, 3.2), (.06, .06, 5.6), "metalb", .01, None) for q in (-1.4, 1.4)]
    p += [((X + .4, -.2, 4.75), (1.9, .10, .72), "black", .04, None)] + [((X - 2.17, -2.6, 1.5 + k * .22), (.06, .13, .13), "lantern", .03, None) for k in range(6)]
    # --- on the roof
    X = ROOF
    p += [((X, -1, -.1), (20, 14, .2), "concrete", .01, None), ((X, 4.6, .5), (20, .4, 1.0), "brickred", .04, None), ((X - 3.6, 2.6, 1.1), (2.0, 1.8, 2.2), "metal", .05, None), ((X - 3.6, 1.66, 1.1), (1.4, .06, 1.4), "metalb", .02, None)] + [((X - 3.6, 1.60, .6 + k * .26), (1.3, .05, .08), "metal", .01, None) for k in range(5)]
    p += [((X + 5.0 + a, 3.4 + b, 1.4), (.18, .18, 2.8), "oak", .02, None) for a in (-.9, .9) for b in (-.9, .9)] + [((X + 5.0, 3.4, 4.0), (2.6, 2.6, 2.4), "spruce", .05, None), ((X + 5.0, 3.4, 5.5), (2.0, 2.0, .6), "roof_red", .05, None)]
    # --- the beach: nothing to do but wait
    X = BEACH
    p += [((X, -2, -.1), (120, 16, .2), "sand", .01, None), ((X, 46, -.16), (200, 80, .2), "water", .01, None), ((X + 3.6, 1.5, .25), (1.3, .9, .5), "sand", .10, None), ((X + 3.6, 1.5, .62), (.7, .6, .4), "sand", .08, None), ((X + 3.6, 1.5, 1.0), (.04, .04, .5), "oak", .005, None), ((X + 3.72, 1.5, 1.16), (.24, .03, .16), "red", .005, None)]
    palm(p, X - 4.4, 3.4, 1.25)
    palm(p, X + 6.4, 4.2, 1.15)
    # --- the park, all year long
    X = PARK
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X + .4, -1.5, -.02), (7.5, 6.5, .08), "stone", .02, None)] + flowers(X, r, 70, -8, 8, 2.0, 7) + banner(X + .5, 5.2, 6.2)
    tree(p, X - 6.2, 6.4, r, "leaves", 1.5)
    tree(p, X + 7.2, 6.8, r, "leaves_pink", 1.5)
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(32)
    # --- the bathroom, door locked
    X = BATH
    p += room(X, "tile", "checkb", 1.6) + [((X, 1.34, 1.1), (14, .12, 2.2), "roof_blue", .02, None), ((X, 1.28, 2.24), (14, .18, .12), "white", .03, None)] + window(X + 1.9, 1.34, 4.3, 1.5, 1.5)
    p += [((X - 1.9, 1.24, 2.0), (1.9, .14, 4.0), "oak", .03, None)] + [((X - 1.9 + s * 1.02, 1.2, 2.05), (.18, .22, 4.1), "white", .03, None) for s in (-1, 1)] + [((X - 1.25, 1.10, 1.3 + k * .55), (.56, .12, .16), "gold", .03, None) for k in range(4)]
    # --- the corner with the book
    X = CROSS
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, 9.5, -.02), (120, 6, .1), "asphalt", .01, None)] + [((X - 20 + k * 2.4, 9.5, .05), (1.3, .16, .03), "yellow", .005, None) for k in range(18)] + shops(X, 15, 3, 3)
    tree(p, X - 5.6, 5.0, r, "leaves", 1.4)
    # --- the gym, from the outside
    X = GYM
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None), ((X + .6, 6.0, 3.6), (11, 4, 7.2), "metalb", .05, None), ((X + .6, 3.9, 5.9), (4.6, .2, 1.9), "red", .05, None)] + sign("GYM", X + .6, 3.74, 5.9, .28, "white") + [((X + .6 + q, 3.94, 2.3), (2.4, .14, 3.4), "glass", .03, "fit") for q in (-3.9, 3.9)] + [((X + .6, 3.94, 1.9), (2.8, .14, 3.8), "glassd", .03, None), ((X + .6, 3.86, 1.9), (.08, .06, 3.8), "metal", .01, None)]
    p += [((X - 2.9, 2.6, .34), (1.6, .10, .10), "metal", .02, None)] + [((X - 2.9 + s * (.6 + k * .14), 2.6, .34), (.12, .68 - k * .16, .68 - k * .16), "black", .06, None) for s in (-1, 1) for k in (0, 1)]
    # --- the road
    X = ROAD
    p += [((X, 30, -.1), (120, 130, .2), "meadow", .01, None), ((X + .3, 25, -.02), (7.4, 90, .08), "asphalt", .02, None)] + [((X + .3 + q * 3.5, 25, .03), (.14, 90, .02), "white", .003, None) for q in (-1, 1)]
    # --- a table for two
    X = CAFE
    p += [((X, 5, -.1), (120, 60, .2), "creamstone", .01, None), ((X + .4, 6.5, 3), (12, 3, 6), "rose", .04, None), ((X + .4, 4.94, 1.7), (1.6, .12, 3.2), "oak", .03, None)] + awning(X + .4, 4.4, 3.9, 9, "red", "white", 12, 1.5) + [((X + .4 + q, 4.94, 2.0), (2.4, .12, 2.0), "glass", .03, "fit") for q in (-3.2, 3.2)] + [((X - 5 + k * .62, 1.8, 5.3 - .25 * math.sin((k % 7) * math.pi / 6)), (.13, .13, .18), "lantern", .04, None) for k in range(18)]
    p += [((X + s * 4.4, 3.0, .45), (.9, .9, .9), "white", .06, None) for s in (-1, 1)] + [((X + s * 4.4, 3.0, 1.35), (1.0, 1.0, 1.1), "leaves_pink", .14, None) for s in (-1, 1)]
    # --- his street
    X = SUBURB
    p += [((X, 5, -.1), (120, 60, .2), "meadow", .01, None), ((X, -1.5, -.02), (60, 6.5, .08), "concrete", .02, None)] + house(X - 5.2, 9, "kidtop", "roof_blue") + house(X + 5.4, 9, "petal", "roof_red") + [((X + k * .5, 3.6, .5), (.34, .12, 1.0), "white", .05, None) for k in range(-16, 17)] + [((X, 3.68, .6), (16.5, .08, .12), "white", .02, None)]
    tree(p, X + .2, 8.0, r, "leaves_pink", 1.3)
    # --- the bakery
    X = BAKERY
    p += room(X, "wallp", "oak", 1.8) + [((X + 1.2, .9, .65), (5.2, .9, 1.3), "spruce", .04, None), ((X + 1.2, .85, 1.34), (5.4, 1.1, .12), "white", .03, None)] + [((X + 1.0, 1.44, z), (5.6, .5, .12), "oak", .03, None) for z in (2.9, 4.1)] + awning(X + 1.0, 1.0, 5.6, 6.0, "scoop", "white", 10, .9)
    for z in (3.06, 4.26):
        for k in range(8):
            p += [((X - 1.35 + k * .66, 1.40, z), (.40, .36, .22), ("bread", "petal", "bread", "scoop")[k % 4], .09, None), ((X - 1.35 + k * .66, 1.40, z + .12), (.24, .22, .08), ("cardboard", "white", "cardboard", "white")[k % 4], .03, None)]
    # --- back to school
    X = CLASS
    p += room(X, "cream", "oak", 1.8) + [((X + .5, 1.52, 3.7), (6.0, .12, 3.2), "oak", .04, None), ((X + .5, 1.45, 3.7), (5.7, .08, 2.9), "metalb", .01, None), ((X + .5, 1.34, 2.10), (5.0, .24, .10), "oak", .02, None)]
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
    c["mayor"] = Actor("Minecraft_Rig_Mayor", dict(BOSS, hat=1, top="5a3a5e", legs="3a2c44", tie="ffc62e"), (0, 25, -60), 0, 1.0)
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
    calm = dict(armL=8, armR=8, outL=5, outR=5, turn=0, nod=0, lean=0)

    def talk(a, f0, f1, per=4):
        wave(a, f0, f1, "mouth", .25, 1.1, per)

    def run(a, f0, f1, per=4, swing=46):
        """Legs and arms going, and nobody getting anywhere."""
        for i, f in enumerate(range(f0, f1 - per + 1, per)):
            q = 1 if i % 2 else -1
            a.to(f, f + per, "SINE", legL=swing * q, legR=-swing * q, armL=-swing * q, armR=swing * q)

    def flatten(a, f):
        """The ball has landed."""
        a.to(f, f + 2, "QUART", sq=.34, turn=0, nod=0, lean=0, side=0, legL=0, legR=0, armL=10, armR=10, outL=40, outR=40, eyes=1.7, brow=1.4, mouth=.5, mouthw=1.2)

    eating = dict(armR=118, outR=46, nod=6)
    chew = lambda a, f0, f1: wave(a, f0, f1, "mouth", .15, .8, 3)

    # 1 | 0-66 | "In this town, you can't break your New Year's resolution."
    X = PLAZA
    cut(0, milo, jax)
    place(milo, 0, X - 1.0, -3.0, 0, 10, turn=16, **eating, eyes=1.2, brow=1.0, mouth=1.0, mouthw=1.2)
    place(jax, 0, X + 1.25, -2.1, 0, -8, nod=-22, **{**scared, "mouth": .9}, **hands_up)
    flatten(jax, 6)
    milo.to(6, 9, "QUART", z=.42, lean=-12, nod=0, turn=30, **{**scared})
    milo.to(9, 14, "QUAD", z=0)
    milo.to(30, 34, lean=0, armR=76, outR=10, eyes=1.5, brow=1.4, mouth=.3, mouthw=.9)
    milo.to(46, 50, turn=0, armR=40, outR=34, **flat)                                    # what donut
    # 2 | 66-132 | "I said no more donuts, and I lasted about nine minutes."
    X = KITCH
    cut(66, milo)
    place(milo, 66, X - .85, -2.95, 0, 4, turn=-30, eyes=.8, brow=.2, mouth=.2, mouthw=1.2, lean=6, armL=12, armR=12)
    milo.to(74, 78, turn=30)
    milo.to(83, 86, "QUART", turn=0, **eating, eyes=.1, brow=1.0, mouth=1.1, mouthw=1.4)
    chew(milo, 88, 112)
    milo.to(113, 117, "QUART", turn=30, nod=0, armR=100, outR=0, eyes=1.9, brow=1.8, mouth=.2, mouthw=.8)
    # 3 | 132-198 | "If you break it, the big ball drops right on your head."
    X = STREET
    cut(132, milo)
    place(milo, 132, X + .8, 1.2, 0, 0, **{**eating, "armL": 0}, eyes=.8, brow=1.0, mouth=.5, mouthw=1.6)
    milo.walk(132, 156, X + .1, -2.6, step=6)
    milo.to(157, 160, yaw=0, side=0, legL=0, legR=0, armL=8, **{**eating, "nod": 0})
    milo.to(160, 164, nod=-26, armR=60, outR=20, **scared)
    flatten(milo, 170)
    milo.to(184, 187, eyes=.7, brow=.2, mouth=.15, mouthw=1.7)
    # 4 | 198-276 | "My boss said he'd be nicer, and he didn't even finish the sentence."
    X = OFFICE
    cut(198, milo, boss)
    place(milo, 198, X - 1.05, -3.0, 0, 12, turn=22, armR=70, outR=-6, eyes=.9, brow=.9, mouth=.3, mouthw=1.5)
    place(boss, 198, X + 1.25, -2.1, 0, -10, armR=60, armL=60, outL=40, outR=40, eyes=.7, brow=1.2, mouth=.9, mouthw=2.0)
    talk(boss, 199, 231)
    boss.to(214, 218, armR=96, outR=-20, tilt=8)
    flatten(boss, 232)
    milo.to(232, 235, "QUART", z=.3, lean=-10, **scared)
    milo.to(235, 239, "QUAD", z=0)
    milo.to(252, 256, turn=0, lean=0, armR=70, **flat)
    # 5 | 276-354 | "The mayor promised to fix the roads, so now we don't have a city hall."
    X = CITYH
    cut(276, milo, mayor)
    place(milo, 276, X - 1.05, -3.0, 0, 12, turn=24, eyes=1.0, brow=.9, mouth=.4, mouthw=1.5)
    place(mayor, 276, X + 1.15, -2.5, 0, -8, armR=100, outR=10, armL=40, outL=30, eyes=.7, brow=1.0, mouth=1.0, mouthw=2.0)
    talk(mayor, 277, 311)
    mayor.to(312, 314, "QUART", z=.35, armL=8, armR=8, **{**scared, "mouth": .5})
    mayor.to(314, 318, "QUAD", z=0)
    milo.to(312, 314, "QUART", z=.35, **scared)
    milo.to(314, 318, "QUAD", z=0)
    mayor.to(324, 330, "SINE", yaw=-34, turn=-46)
    mayor.to(340, 344, yaw=-6, turn=0, eyes=.9, brow=1.4, mouth=.5, mouthw=2.0, armL=70, armR=70, outL=40, outR=40)           # well
    milo.to(334, 338, turn=0, **flat)
    # 6 | 354-426 | "Now mine follows me everywhere, because it doesn't trust me."
    X = ELEV
    cut(354, milo)
    place(milo, 354, X - .95, -2.9, 0, 4, **flat)
    milo.to(366, 369, turn=26, look=.5)
    milo.to(376, 379, turn=0, look=0)
    milo.to(386, 392, "SINE", armR=84, outR=0, eyes=1.0, look=.9, mouthw=1.0)                    # maybe just one
    milo.to(402, 404, "QUART", armR=12, outR=40, turn=0, **{**scared, "mouth": .3, "look": 0})
    milo.to(412, 415, **flat)
    # 7 | 426-504 | "So I got smart. I promised I'd get hit by the ball today."
    X = ROOF
    cut(426, milo)
    place(milo, 426, X - 1.05, -3.0, 0, 10, turn=10, armL=100, outL=-8, armR=20, eyes=.6, brow=.9, mouth=.8, mouthw=2.0)
    talk(milo, 428, 446)
    milo.to(447, 451, armL=112, outL=4, turn=26, mouth=1.1)
    milo.to(478, 482, turn=0, armR=150, outR=-30, eyes=.55, brow=.7, mouth=.5, mouthw=2.2)                 # brain
    # 8 | 504-588 | "If it drops, I kept my promise. If it doesn't, I broke it."
    X = BEACH
    cut(504, milo)
    place(milo, 504, X + .0, -2.45, .30, 0, pitch=-20, legL=72, legR=72, armL=150, armR=150, outL=-34, outR=-34, nod=6, eyes=.5, brow=.6, mouth=.5, mouthw=2.1)
    milo.to(556, 560, nod=-4, eyes=.9, brow=1.2, mouth=.8)
    # 9 | 588-654 | "It thought about it so long, it was New Year's again."
    X = PARK
    cut(588, milo, jax, girl, boss)
    place(milo, 588, X - .95, -3.0, 0, 8, turn=24, nod=-8, eyes=.6, brow=.2, mouth=.2, mouthw=1.2, armL=8, armR=8)
    for a, x, y in ((jax, -2.0, 1.2), (girl, -.4, 1.6), (boss, 2.9, 1.4)):
        place(a, 588, X + x, y, -4)
        a.to(626, 631, z=0, mouth=1.3, mouthw=2.0, eyes=.8, brow=1.2, **hands_up)
        for f in (634, 644):
            a.to(f, f + 4, "SINE", z=.4)
            a.to(f + 4, f + 8, "QUAD", z=0)
    milo.to(606, 610, tilt=10, nod=-14)
    milo.to(626, 630, nod=0, tilt=0, turn=0, **scared, **hands_up)
    # 10 | 654-744 | "So we all needed a new one, and I panicked. I said, no more donuts."
    X = PLAZA
    cut(654, milo, jax, girl, boss)
    place(milo, 654, X - 1.0, -3.0, 0, 10, turn=-20, eyes=1.5, brow=1.3, mouth=.3, mouthw=1.0, armL=12, armR=-34, outR=4)
    place(jax, 654, X + 1.25, -2.1, 0, -8, armR=128, outR=-20, eyes=.8, brow=1.1, mouth=.9, mouthw=2.0)
    place(girl, 654, X + .25, -.3, 0, 0, armL=128, outL=-20, eyes=.8, brow=1.1, mouth=.9, mouthw=2.0)
    place(boss, 654, X + 2.5, -.5, 0, -6, armR=128, outR=-20, eyes=.8, brow=1.1, mouth=.9, mouthw=2.0)
    for a, d in ((jax, 0), (girl, 2), (boss, 4)):
        talk(a, 655 + d, 675 + d)
        a.to(682 + d, 686 + d, turn=-34 if a is not milo else 0, armR=10, armL=10, outR=5, outL=5, mouth=.3, mouthw=1.2, eyes=1.0)
    milo.shake(664, 684, "turn", 16)
    milo.to(692, 695, "QUART", turn=0, armL=128, outL=-20, eyes=1.2, brow=1.5, mouth=1.1, mouthw=1.8)          # the first thing in his head
    talk(milo, 696, 716)
    for a, d in ((jax, 0), (girl, 1), (boss, 2)):
        a.to(718 + d, 722 + d, **{**flat, "mouth": .2})
    milo.to(717, 721, armL=10, outL=5, armR=76, outR=6, nod=14, turn=-12, eyes=1.1, brow=1.5, mouth=.3, mouthw=1.0)               # oh
    milo.to(730, 733, "QUART", turn=12, **{**eating, **scared, "nod": -20, "mouth": 1.0})
    jax.to(731, 734, "QUART", turn=0, nod=-22, **hands_up, **{**scared, "mouth": .9})

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-834 | "I tried a donut in the bath, with the door locked, and it came in through the roof."
    X = BATH
    cut(744, milo)
    place(milo, 744, X - .85, -2.35, .20, 6, turn=0, **eating, armL=40, outL=40, eyes=.1, brow=1.0, mouth=.7, mouthw=1.4)
    chew(milo, 746, 766)
    milo.to(768, 772, turn=-30, nod=0, armR=96, eyes=.7, brow=.9, mouth=.4, mouthw=2.0)                 # locked
    milo.to(786, 790, turn=0, **eating, eyes=.1, mouth=1.0, mouthw=1.4)
    milo.to(801, 804, "QUART", turn=28, nod=0, z=.5, armL=120, armR=120, outL=-30, outR=-30, **scared)
    milo.to(804, 809, "QUAD", z=.20)
    milo.to(820, 824, turn=0, armL=20, armR=60, outL=20, outR=20, **flat)
    # 834-918 | "Jax said he'd read more books, and he really thought a stop sign would count."
    X = CROSS
    cut(834, milo, jax)
    place(milo, 834, X - 1.05, -3.0, 0, 12, turn=24, eyes=.9, brow=.8, mouth=.3, mouthw=1.3)
    place(jax, 834, X + .75, -2.3, 0, 16, turn=18, nod=-12, armR=118, outR=-40, eyes=.9, brow=1.0, mouth=.5, mouthw=1.2)
    talk(jax, 838, 874, 6)
    jax.to(876, 880, yaw=0, turn=0, nod=0, armR=128, outR=-20, eyes=.7, brow=1.2, mouth=1.1, mouthw=2.2)                 # finished it
    flatten(jax, 894)
    milo.to(894, 897, "QUART", z=.3, lean=-8, **scared)
    milo.to(897, 901, "QUAD", z=0, lean=0)
    milo.to(906, 909, turn=0, **flat)
    # 918-1014 | "Dave joined a gym. He took one picture outside, and went right back home."
    X = GYM
    cut(918, milo, dave)
    place(milo, 918, X - 1.1, -3.0, 0, 12, turn=24, eyes=.9, brow=.8, mouth=.3, mouthw=1.3)
    place(dave, 918, X + .85, -2.3, 0, -6, armL=140, outL=-50, armR=128, outR=-42, turn=14, eyes=.7, brow=1.2, mouth=.9, mouthw=2.2, tilt=-8)
    dave.to(938, 941, tilt=10, armL=150, armR=30, outR=40, mouth=.4, mouthw=1.0)
    dave.to(960, 964, armL=10, outL=5, armR=10, outR=5, tilt=0, turn=0, mouth=.5, mouthw=1.8)
    dave.walk(965, 990, X + 1.75, -2.6, step=6)
    dave.to(991, 993, "QUART", nod=-24, yaw=0, **scared)
    flatten(dave, 994)
    milo.to(994, 997, "QUART", z=.3, lean=-8, **scared)
    milo.to(997, 1001, "QUAD", z=0, lean=0)
    milo.to(1005, 1008, turn=0, **flat)
    # 1014-1110 | "Grandma said she'd slow down, but the ball still can't catch her. Nobody can."
    X = ROAD
    cut(1014, milo, grandma)
    place(milo, 1014, X - .68, -2.55, .62, 0, legL=80, legR=80, armL=128, armR=128, outL=-30, outR=-30, **scared)
    place(grandma, 1014, X + .52, -2.55, .72, 0, legL=80, legR=80, armL=84, armR=84, outL=-10, outR=-10, eyes=.7, brow=.6, angry=8, mouth=.8, mouthw=2.2)
    for i, f in enumerate(range(1014, 1106, 5)):
        for a, z in ((milo, .62), (grandma, .72)):
            a.to(f, f + 5, "SINE", z=z + (.07 if i % 2 else 0), side=4 if i % 2 else -4)
    milo.to(1044, 1048, turn=34, nod=-6)
    milo.to(1066, 1070, turn=0, nod=0)
    grandma.to(1074, 1078, turn=-20, armR=128, outR=-20, mouth=1.1)                                  # bye
    wave(grandma, 1079, 1095, "armR", 108, 132, 4)
    milo.to(1092, 1096, **flat)
    # 1110-1188 | "My date said no more weird guys, and it dropped before I even sat down."
    X = CAFE
    cut(1110, milo, girl)
    place(milo, 1110, X - 3.2, -2.6, 0, 60, turn=-20, armL=92, outL=-6, eyes=.8, brow=1.1, mouth=.9, mouthw=2.2)
    place(girl, 1110, X + 1.95, -2.1, 0, -30, turn=-14, armR=120, outR=-20, eyes=.8, brow=1.1, mouth=.7, mouthw=1.9)
    wave(girl, 1111, 1135, "armR", 104, 130, 5)
    milo.walk(1111, 1138, X - 1.15, -3.0, step=6)
    milo.to(1139, 1143, yaw=14, turn=16, side=0, legL=0, legR=0, armL=92, outL=-6)
    milo.to(1148, 1151, "QUART", z=.35, lean=-10, **scared)
    milo.to(1151, 1155, "QUAD", z=0, lean=0)
    girl.to(1148, 1152, armR=20, armL=20, **{**scared, "mouth": .7})
    girl.to(1166, 1170, eyes=.6, brow=.9, mouth=.4, mouthw=2.0, armR=70, armL=70, outL=40, outR=40, tilt=8)            # rules are rules
    milo.to(1168, 1172, turn=0, armL=40, **flat)
    # 1188-1284 | "So I bought an umbrella. That was it. That was the whole plan."
    X = SUBURB
    cut(1188, milo)
    place(milo, 1188, X + .1, -2.7, 0, 0, armR=70, outR=38, eyes=.8, brow=1.0, mouth=.8, mouthw=2.1)
    talk(milo, 1190, 1204)
    milo.to(1212, 1216, turn=-14, eyes=.6, brow=.8, mouth=.4, mouthw=2.2)
    milo.to(1232, 1235, turn=0, **flat)
    milo.to(1246, 1249, nod=-18, eyes=1.1, brow=1.2)
    flatten(milo, 1254)
    milo.to(1266, 1269, eyes=.7, brow=.2, mouth=.15, mouthw=1.7)
    # 1284-1356 | "Then I ate a bagel, and it had to come all the way down here to check."
    X = BAKERY
    cut(1284, milo)
    place(milo, 1284, X - .95, -3.0, 0, 8, turn=0, **eating, eyes=.6, brow=.8, mouth=.9, mouthw=1.4)
    chew(milo, 1286, 1304)
    milo.to(1310, 1314, turn=24, nod=-4, armR=104, outR=-30, eyes=1.3, brow=1.3, mouth=.2, mouthw=1.0)
    milo.to(1328, 1332, turn=0, eyes=1.5, brow=1.5, mouth=.15, mouthw=.8)
    milo.to(1344, 1347, **eating, eyes=.6, brow=.2, mouth=.9, mouthw=1.2)
    chew(milo, 1347, 1356)
    # 1356-1440 | "The mayor brought it a chalkboard to work it out, and that just made it worse."
    X = CLASS
    cut(1356, milo, mayor)
    place(milo, 1356, X - 1.1, -3.0, 0, 12, turn=24, eyes=.8, brow=.8, mouth=.3, mouthw=1.5)
    place(mayor, 1356, X - .30, .2, .30, 20, turn=14, armL=124, outL=-10, eyes=.8, brow=1.0, mouth=.9, mouthw=1.6)
    talk(mayor, 1358, 1396)
    wave(mayor, 1359, 1396, "armL", 104, 134, 9)
    mayor.to(1400, 1404, yaw=6, armL=10, armR=10, **{**scared, "mouth": .6})
    milo.to(1416, 1420, turn=0, **flat)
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


def paper_rain(n, f0, f1, X, y=-2.4, top=5.4, half=2.0, seed=0, first=None):
    """Paper rain."""
    r = random.Random(seed + f0)
    for _ in range(n):
        o = build_boxes("Drop_paper", [((0, 0, 0), (.10, .02, .10), r.choice(("red", "yellow", "kidtop", "lime", "scoop")), .002, None)])
        x, f = X + r.uniform(-half, half), r.randint(f0, max(f0, f1 - 34))
        q = y + r.uniform(-.7, 1.2)
        keyvec(o, "location", [(f, (x, q, top + r.uniform(0, .8)), "LINEAR"), (f + 40, (x + r.uniform(-.7, .7), q, .03), "CONSTANT")])
        for a in (0, 2):
            keys(o, "rotation_euler", a, [(f, r.uniform(0, 6), "LINEAR"), (f + 40, r.uniform(8, 16), "CONSTANT")])
        show(o, max(f, 0 if first is None else first), f1)


BALLS = {}
R0 = 1.25                                                     # radius of the ball


def ball_parts():
    """The New Year's ball, one little lamp per block. Its own middle = (0, 0, 0), front = -Y."""
    r, n, q = random.Random(9), 5, .25
    b = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            for k in range(-n, n + 1):
                d = math.sqrt(i * i + j * j + k * k) * q
                if R0 - .27 < d <= R0 + .03:
                    m = "gold" if k == 0 else ("kidtop", "white", "lilac", "tear", "scoop")[(i + 2 * k + j) % 5]
                    if k and r.random() < .10:
                        m = "spark"
                    b.append(((i * q, j * q, k * q), (q * .97, q * .97, q * .97), m, .035, None))
    return b + [((0, 0, R0 + .14), (.56, .56, .24), "gold", .05, None), ((0, 0, R0 + .34), (.30, .30, .22), "metalb", .05, None)]


def face_parts(mood):
    """(white of the eyes and brows, pupils), around the middle of the eyes."""
    Y, e, pu = -1.30, [], []
    for s in (-1, 1):
        x = s * .40
        if mood in ("happy", "sleep"):
            u = 1 if mood == "happy" else -1
            e += [((x + d * .15, Y, -u * abs(d) * .08), (.17, .10, .11), "shadow", .01, None) for d in (-1, 0, 1)]
            continue
        h = {"smug": .30, "angry": .44, "big": .64}.get(mood, .52)
        e += [((x, Y, 0), (.50, .12, h), "white", .04, None)]
        pu += [((x, Y - .07, 0), (.22, .06, min(.30, h * .8)), "shadow", .03, None), ((x + .05, Y - .105, .06), (.08, .03, .08), "white", .01, None)]
        if mood == "angry":
            e += [((x + s * d * .17, Y - .06, .27 + d * .09), (.19, .12, .13), "shadow", .01, None) for d in (-1, 0, 1)]
        elif mood == "smug":
            e += [((x, Y - .06, .19), (.56, .12, .11), "shadow", .01, None)]
        elif mood == "think":                                                                # one up, one down
            e += [((x + d * .17, Y - .06, (.50 if s > 0 else .30) + d * .03 * s), (.19, .12, .12), "shadow", .01, None) for d in (-1, 0, 1)]
        else:
            e += [((x + d * .17, Y - .06, .46 - abs(d) * .05), (.19, .12, .11), "shadow", .01, None) for d in (-1, 0, 1)]
    return e, pu


def ball(mood, f0, f1, path, s=1.0, yaw=0.0, turn=(), roll=(), nod=(), look=(), sq=(), mouth=.35, talk=()):
    """One ball for one shot. path = [(frame, where it touches the ground, interpolation)]; yaw or turn / roll / nod in degrees,
    look = [(frame, x, z)] for the pupils (-1 ... 1, x = towards the right of the picture), sq = [(frame, height)]."""
    def mesh(name, boxes):
        if name not in BALLS:
            o = build_boxes(name, boxes)
            show(o, END + 9, END + 10)
            BALLS[name] = o.data
        return BALLS[name]
    root, core = (bpy.data.objects.new(n, None) for n in ("Ball", "Ball_core"))
    for o in (root, core):
        bpy.context.scene.collection.objects.link(o)
    core.parent, core.location = root, (0, 0, R0)
    keyvec(root, "location", path)
    keys(core, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in (turn or [(f0, yaw)])])
    for axis, q in ((1, roll), (0, nod)):
        if q:
            keys(core, "rotation_euler", axis, [(f, math.radians(a), "SINE") for f, a in q])
    q = [(f0, 1)] + list(sq)
    for a in range(3):
        keys(root, "scale", a, [(f, s * (v if a == 2 else v ** -.5), "SINE") for f, v in q])

    def part(name, me, loc):
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent, o.location = core, loc
        return show(o, f0, f1)

    part("Ball_body", mesh("Ball_body", ball_parts()), (0, 0, 0))
    e, pu = face_parts(mood)
    part("Ball_eyes", mesh("Ball_eyes_" + mood, e), (0, 0, .24))
    if pu:
        o = part("Ball_pupils", mesh("Ball_pupils_" + mood, pu), (0, 0, .24))
        pts = [(f0, 0, 0)] + list(look)
        keys(o, "location", 0, [(f, x * .12, "QUART") for f, x, _ in pts])
        keys(o, "location", 2, [(f, .24 + z * (.10 if mood in ("big", "think", "calm") else .03), "QUART") for f, _, z in pts])
        r = random.Random(f0)
        f, pts = f0 + r.randint(16, 28), [(f0, 1, "CONSTANT")]
        while f < f1 - 6:
            pts += [(f, 1, "LINEAR"), (f + 2, .12, "LINEAR"), (f + 4, 1, "CONSTANT")]
            f += r.randint(28, 46)
        keys(o, "scale", 2, pts)
    m = part("Ball_mouth", mesh("Ball_mouth", [((0, -1.30, 0), (.60, .10, .40), "shadow", .05, None), ((0, -1.34, .13), (.44, .06, .10), "white", .02, None)]), (0, 0, -.36))
    pts = [(f0, mouth, "CONSTANT")]
    if talk:
        pts += [(f, 1.0 if k % 2 else .35, "SINE") for k, f in enumerate(range(talk[0], talk[1], 4))] + [(talk[1], mouth, "CONSTANT")]
    keys(m, "scale", 2, pts)
    return root


def land(f):
    """Squash and settle after a landing at frame f."""
    return [(f - 1, 1.08), (f + 2, .76), (f + 6, 1.07), (f + 10, .97), (f + 13, 1)]


def boom(f, x, y, mat="stone", n=24, seed=0, z=.1):
    dust(f, (x, y - .8, z), n, 3.0, .24, mat, seed)
    dust(f, (x, y - .4, z), n // 2, 2.2, .34, "white", seed + 50)


def donut(kind="donut"):
    """A ring that faces the camera."""
    a, b = ("cardboard", "scoop") if kind == "donut" else ("bread", "cardboard")
    o = []
    for k in range(10):
        c, s = math.cos(k * math.pi / 5), math.sin(k * math.pi / 5)
        o += [((c * .17, 0, s * .17), (.15, .15, .15), a, .04, None), ((c * .17, 0, s * .17), (.135, .20, .135), b, .035, None)]
        if k % 2 == (kind != "donut"):
            o.append(((c * .17, 0, s * .17), (.05, .225, .02), ("white", "kidtop", "lime", "yellow", "white")[k // 2] if kind == "donut" else "wax", .004, None))
    return o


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


def build_action_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo = cast["milo"]
    flat_, up_ = (math.radians(90), 0, 0), (math.radians(150), 0, 0)
    bite = build_boxes("Donut", held(donut()))
    hold(bite, milo, "Arm.R", (0, -.74, .16), up_, (0, 66), (84, 170), (690, 744))
    # 1: somebody broke one
    X = PLAZA
    P = (X + 1.30, -1.35, 0)
    T = (P[0], P[1], .50)
    ball("angry", 0, 66, [(0, (P[0], P[1], 3.5), Q), (6, T, C)], sq=[(0, 1.05)] + land(6), turn=[(0, 0), (26, 0), (32, -30), (66, -30)], nod=[(0, 0), (26, 0), (32, 5)], look=[(20, 0, 0), (25, -1, 0)], mouth=.2)
    boom(6, P[0], P[1], "stone", 30, 1)
    book = build_boxes("Drop_shoe", [((0, 0, .1), (.5, .36, .12), "red", .02, None), ((0, 0, .1), (.46, .34, .08), "white", .01, None)])
    keyvec(book, "location", [(6, (X + .6, -2.6, .8), "QUART"), (13, (X + .1, -3.3, 1.5), Q), (20, (X - .15, -3.9, 0), C)])
    keys(book, "rotation_euler", 0, [(6, 0, L), (20, 6.28, C)])
    show(book, 6, 66)
    paper_rain(22, -30, 66, X + .4, -1.8, 5.4, 2.8, 2)
    # 2: nine minutes past
    X = KITCH
    box = build_boxes("Donut_box", [((0, 0, .04), (.84, .56, .08), "scoop", .02, None), ((0, .30, .30), (.84, .05, .52), "scoop", .02, None), ((0, .265, .32), (.5, .02, .12), "white", .01, None)] + [((s * .41, 0, .12), (.04, .56, .16), "scoop", .01, None) for s in (-1, 1)])
    box.location = (X + .12, -3.72, .88)
    show(box, 66, 132)
    for k in range(3):
        o = build_boxes("Donut_flat", [((x, -z, y * -1), (a, c, b), m, bev, uv) for (x, y, z), (a, b, c), m, bev, uv in donut()])
        o.location = (X - .11 + k * .23, -3.78 + .06 * (k % 2), 1.05)
        o.rotation_euler = (-.5, 0, 0)
        o.scale = (.72, .72, .72)
        show(o, 66, 84 if k == 1 else 132)
    W = (X + 1.45, 3.4, 1.75)
    ball("angry", 66, 132, [(66, (W[0], W[1], -2.6), C), (96, (W[0], W[1], -2.6), "SINE"), (108, W, "SINE"), (120, (W[0], W[1], 1.85), "SINE"), (132, W, C)], s=1.15, look=[(110, 0, 0), (114, -1, -.6)], mouth=.15)
    # 3: on the head
    X = STREET
    P = (X + .1, -1.85, .50)
    sh = build_boxes("Shade", disc(0, 0, 0, 2.3, .012, "shadow", .004))
    sh.rotation_euler = (math.radians(90), 0, 0)
    sh.location = (X + .1, -2.4, .035)
    grow(sh, [(156, .1, "SINE"), (169, 1.0, C)])
    show(sh, 156, 170)
    ball("angry", 132, 176, [(132, (P[0], P[1], 16), C), (161, (P[0], P[1], 16), Q), (170, P, C)], sq=land(170), mouth=.2)
    ball("smug", 176, 198, [(176, P, C)], sq=[(176, .78), (180, 1.06), (184, 1)], look=[(182, 0, 0), (185, .9, -1)], nod=[(182, 0), (187, 8)], turn=[(182, 0), (187, 14)], mouth=.3)
    boom(170, P[0], P[1], "asphalt", 30, 3)
    dn = build_boxes("Drop_donut", donut())
    keyvec(dn, "location", [(170, (X + .1, -3.0, 1.0), "QUART"), (176, (X + .8, -3.3, 1.7), Q), (182, (X + .75, -3.6, .26), L), (192, (X + 1.00, -3.7, .26), C)])
    keys(dn, "rotation_euler", 1, [(170, 0, L), (182, 5, L), (192, 7.6, C)])
    show(dn, 170, 198)
    # 4: nicer
    X = OFFICE
    P = (X + 1.25, -1.35, .50)
    mug = [((0, 0, 0), (.20, .20, .24), "white", .03, None), ((.14, 0, 0), (.09, .05, .14), "white", .02, None), ((0, -.10, 0), (.10, .02, .10), "red", .01, None)]
    hold(build_boxes("Mug", held(mug)), milo, "Arm.R", (0, -.72, .12), flat_, 198, 276)
    ball("angry", 232, 276, [(232, (P[0], P[1], 5.6), Q), (235, P, C)], sq=land(235), look=[(244, 0, 0), (247, -1, 0)], turn=[(232, 0), (246, 0), (251, -22)], mouth=.2)
    crash(232, 276, P[0], P[1], 5.6, seed=4, n=20)
    boom(235, P[0], P[1], "cream", 24, 5)
    # 5: and the city hall
    X = CITYH
    H = (X + .9, 9.5, 0)
    hall = [((0, 0, .25), (9, 6, .5), "white", .04, None), ((0, .6, 2.9), (7.6, 4, 4.8), "creamstone", .04, None), ((0, -.3, 5.5), (8.8, 5.6, .5), "white", .05, None)] + [((-3.4 + k * 1.36, -2.3, 2.9), (.5, .5, 4.8), "white", .10, None) for k in range(6)] + [((0, -2.4, 5.95 + k * .42), (7.6 - k * 1.8, .8, .44), "white", .03, None) for k in range(4)] + [((0, -1.45, 1.8), (1.6, .12, 2.7), "oak", .03, None), ((0, .6, 7.4), (2.2, 2.2, 2.4), "bluestone", .05, None), ((0, .6, 8.8), (1.5, 1.5, .6), "gold", .08, None)]
    hl = build_boxes("City_hall", hall, jitter=.04)
    hl.location = H
    keys(hl, "scale", 2, [(276, 1, C), (311, 1, "QUART"), (314, .07, C)])
    for a in (0, 1):
        keys(hl, "scale", a, [(276, 1, C), (311, 1, "QUART"), (314, 1.18, C)])
    show(hl, 276, 354)
    ball("big", 276, 332, [(276, (H[0], H[1], 34), C), (303, (H[0], H[1], 34), Q), (312, (H[0], H[1], .7), C)], s=3.2, sq=land(312), mouth=.5)
    ball("smug", 332, 354, [(332, (H[0], H[1], .7), C)], s=3.2, turn=[(332, 0), (338, -8)], look=[(338, -.5, -1)], mouth=.3)
    for k in range(4):
        dust(312, (H[0] + (k - 1.5) * 2.6, H[1] - 3.4, .4), 26, 6.0, .55, ("white", "creamstone", "stone", "white")[k], 20 + k)
    mic = build_boxes("Mic", [((0, 0, .52), (1.0, .55, 1.04), "oak", .04, None), ((0, -.29, .72), (.6, .03, .5), "gold", .02, None), ((.36, 0, 1.14), (.05, .05, .34), "metalb", .01, None), ((.36, -.03, 1.34), (.12, .12, .14), "shadow", .04, None)])
    mic.location = (X + 1.15, -3.15, 0)
    show(mic, 276, 354)
    # 6: going up together
    X = ELEV
    P = (X + 1.20, -1.75, 0)
    bump = [(f, (P[0], P[1], P[2] + (.04 if k % 2 else 0)), "SINE") for k, f in enumerate(range(354, 427, 9))]
    ball("smug", 354, 396, [b for b in bump if b[0] <= 396], s=.94, look=[(360, -1, 0), (374, -1, 0), (378, 0, 0), (388, -1, -1)], turn=[(354, -6), (386, -6), (391, -16)], mouth=.2)
    ball("angry", 396, 426, [b for b in bump if b[0] >= 396] + [(396, P, "SINE")], s=.94, look=[(396, -1, -1), (416, -1, 0)], turn=[(396, -16), (400, -28)], mouth=.15)
    for k, a in enumerate((354, 378, 402)):                                                     # the floors go by
        o = build_boxes("Floor_dots", [((-.55 + j * .28, 0, 0), (.20, .05, .20), "litred" if j == k + 1 else "metalb", .03, None) for j in range(5)])
        o.location = (X + .4, -.27, 4.75)
        show(o, a, min(a + 24, 426))
    hold(build_boxes("Donut_b", held(donut())), milo, "Arm.R", (0, -.74, .14), flat_, 388, 404)
    # 7: the fine print
    X = ROOF
    P = (X + 1.30, -1.6, .55)
    hov = lambda f0, f1, p, h=.16, step=14: [(f, (p[0], p[1], p[2] + (h if k % 2 else 0)), "SINE") for k, f in enumerate(range(f0, f1 + step, step))]
    ball("calm", 426, 466, hov(426, 466, P), yaw=-14, look=[(446, 0, 0), (452, -1, .1)], nod=[(450, 0), (458, 8)], mouth=.25)
    ball("big", 466, 504, hov(466, 504, P), yaw=-14, look=[(466, -1, -.2), (482, 1, .6), (490, -1, .6), (498, 0, 1)], nod=[(466, 8), (474, 0)], mouth=.15)
    note = [((0, 0, 0), (.74, .03, .96), "white", .006, None)] + [((-.02 + math.cos(k * math.pi / 4) * .15, -.022, .20 + math.sin(k * math.pi / 4) * .15), (.11, .01, .11), "kidtop", .002, None) for k in range(8)] + [((-.02, -.022, .20), (.22, .01, .22), "kidtop", .002, None)]
    note += [((0, -.022, -.06 - k * .05), (.05 + .09 * (2 - k) if k else .07, .01, .05), "red", .002, None) for k in range(0, 3)] + [((x, -.022, z), (.08, .01, .08), "hoodie", .002, None) for x, z in ((-.06, -.28), (.04, -.28), (-.06, -.36), (.04, -.36))]
    hold(build_boxes("Note", held(note)), milo, "Arm.L", (.40, -.74, .22), flat_, 426, 504)
    # 8: it can't
    X = BEACH
    P = (X + .10, -1.55)
    Z = [(504, 3.4), (516, 3.4), (530, 2.35), (534, 2.45), (545, 3.5), (553, 3.9), (560, 3.9), (566, 2.9), (571, 3.6), (576, 2.9), (580, 3.5), (584, 3.0), (588, 3.3)]
    at = lambda f0, f1: [(f, (P[0], P[1], z), "SINE") for f, z in Z if f0 <= f <= f1]
    ball("angry", 504, 532, at(504, 534), s=1.05, look=[(506, 0, -1)], nod=[(504, 10)], mouth=.2)
    ball("big", 532, 560, at(530, 560), s=1.05, look=[(534, 0, -1), (546, -1, 1), (553, 1, 1)], nod=[(532, 10), (545, 0)], mouth=.3)
    ball("think", 560, 588, at(560, 588), s=1.05, look=[(560, -1, 1), (566, 1, -1), (571, -1, 1), (576, 1, -1), (581, 0, 1)], roll=beat(560, 588, 4, -7, 7), nod=[(560, 0)], mouth=.2)
    chair = [((0, .30, .20), (.95, .95, .10), "red", .03, None), ((0, .72, .74), (.95, .12, 1.15), "red", .04, None), ((0, -.35, .20), (.95, .5, .10), "white", .03, None)] + [((s * .48, .1, .2), (.08, 1.5, .10), "oak", .02, None) for s in (-1, 1)] + [((s * .48, y, .08), (.08, .08, .2), "oak", .01, None) for s in (-1, 1) for y in (-.5, .7)]
    ch = build_boxes("Beach_chair", chair)
    ch.location = (X, -2.5, 0)
    show(ch, 504, 588)
    hold(build_boxes("Shades", [((s * .135, 0, 0), (.20, .05, .13), "shadow", .02, None) for s in (-1, 1)] + [((0, 0, .04), (.47, .04, .04), "shadow", .01, None)]), milo, "Head", (0, .225, .30), (math.radians(90), 0, 0), 504, 556)
    for k, f in enumerate(range(561, 587, 3)):                                                  # smoke
        for s in (-1, 1):
            o = build_boxes("Smoke", [((0, 0, 0), (.26, .26, .26), "steam", .08, None)])
            x = P[0] + s * 1.25
            keyvec(o, "location", [(f, (x, P[1], 5.0), L), (f + 14, (x + s * .7, P[1], 6.3), C)])
            grow(o, [(f, .5, "SINE"), (f + 14, 1.7, C)])
            show(o, f, min(f + 14, 588))
    # 9: a whole year later
    X = PARK
    P = (X + 1.25, -1.5, .75)
    ball("think", 588, 626, hov(588, 626, P, .14, 12), s=1.05, look=[(588, 0, 1), (600, 1, 1), (612, -1, 1)], yaw=-6, mouth=.2)
    ball("happy", 626, 654, [(626, P, "QUART"), (632, (P[0], P[1], 1.7), "SINE"), (642, (P[0], P[1], .9), "SINE"), (654, (P[0], P[1], 1.6), C)], s=1.05, roll=beat(626, 654, 6, -10, 10), mouth=.9)
    cal = build_boxes("Calendar", [((0, 0, .62), (.06, .10, 1.24), "metalb", .01, None), ((0, 0, 1.42), (.86, .12, .94), "red", .03, None), ((0, -.07, 1.34), (.74, .03, .68), "white", .006, None), ((0, -.09, 1.34), (.42, .02, .34), "red", .01, None)])
    cal.location = (X - .05, -3.3, 0)
    show(cal, 588, 626)
    r = random.Random(41)
    for k in range(22):                                                                     # the days
        f = 589 + int(k * 1.5)
        o = build_boxes("Drop_page", [((0, 0, 0), (.66, .02, .60), "white", .004, None), ((0, -.014, 0), (.34, .012, .28), ("red", "kidtop", "lime", "carrot")[k % 4], .004, None)])
        e = (X + r.uniform(-.2, 2.6), -3.6 + r.uniform(-.5, .8), r.uniform(2.6, 5.2))
        keyvec(o, "location", [(f, (X - .05, -3.42, 1.34), "SINE"), (f + 12, e, L), (f + 22, (e[0] + 2.2, e[1], e[2] + 1.0), C)])
        for a in (0, 2):
            keys(o, "rotation_euler", a, [(f, 0, L), (f + 22, r.uniform(-7, 7), C)])
        show(o, f, min(f + 22, 626))
    for k in range(70):                                                                     # four seasons in a second and a half
        part = k * 3 // 70
        f = 588 + part * 12 + r.randint(-4, 8)
        o = build_boxes("Drop_season", [((0, 0, 0), (.13, .05, .13), (("leaves_pink", "petalr"), ("carrot", "yellow", "red"), ("white", "white"))[part][k % 2], .01, None)])
        x, y = X + r.uniform(-2.6, 3.0), r.uniform(-3.4, 1.5)
        keyvec(o, "location", [(f, (x, y, 5.6), L), (f + 16, (x + 1.0, y, .05), C)])
        keys(o, "rotation_euler", 1, [(f, 0, L), (f + 16, r.uniform(-6, 6), C)])
        show(o, max(588, f), min(626, f + 16))
    paper_rain(46, 614, 690, X + .5, -2.2, 5.6, 2.8, 5, 626)
    for k, (x, z, f, m) in enumerate(((-2.2, 7.6, 627, "litred"), (2.6, 8.4, 631, "spark"), (.2, 9.0, 636, "litgreen"), (-1.6, 8.6, 642, "litblue"), (3.4, 7.4, 645, "litpurple"))):
        for j in range(18):
            a, u = j * 2.4, math.acos(1 - 2 * (j + .5) / 18)
            d = (math.sin(u) * math.cos(a), math.sin(u) * math.sin(a) * .4, math.cos(u))
            o = build_boxes("Drop_firework", [((0, 0, 0), (.20, .20, .20), m, .04, None)])
            keyvec(o, "location", [(f, (X + x, 9, z), "QUART"), (f + 14, tuple(c + e * 2.1 for c, e in zip((X + x, 9, z), d)), C)])
            grow(o, [(f, 1.2, "SINE"), (f + 16, .1, C)])
            show(o, f, min(f + 16, 654))
    # 10: oh no
    X = PLAZA
    U = (X + 1.30, -1.75)
    ball("calm", 654, 712, hov(654, 712, (U[0] - .4, -.6, 3.15), .14, 14), s=1.0, look=[(690, 0, 0), (694, -1, -1)], yaw=-6, nod=[(654, 0), (690, 0), (696, 12)], mouth=.3)
    ball("angry", 712, 744, [(712, (U[0] - .4, -.6, 3.15), "SINE"), (728, (U[0], U[1], 3.9), "SINE"), (738, (U[0], U[1], 4.1), Q), (744, (U[0], U[1], 3.5), C)], s=1.0, look=[(712, -1, -1), (736, 0, -1)], nod=[(712, 12), (724, 18), (744, 0)], turn=[(712, -6), (718, -24), (736, 0)], mouth=.2)
    paper_rain(20, 640, 744, X + .4, -1.8, 5.4, 2.8, 6, 654)


def build_tiktok_props(cast):
    C, L, Q = "CONSTANT", "LINEAR", "QUAD"
    milo, dave, mayor, girl, jax = (cast[n] for n in ("milo", "dave", "mayor", "girl", "jax"))
    flat_, up_ = (math.radians(90), 0, 0), (math.radians(150), 0, 0)
    hold(build_boxes("Donut_c", held(donut())), milo, "Arm.R", (0, -.74, .16), up_, 744, 801)
    # the door was locked
    X = BATH
    tub = [((0, 0, .42), (3.9, .16, .84), "white", .07, None), ((0, 1.5, .42), (3.9, .16, .84), "white", .07, None)] + [((s * 1.95, .75, .42), (.16, 1.6, .84), "white", .07, None) for s in (-1, 1)] + [((0, -.06, .86), (4.2, .20, .12), "white", .05, None), ((0, .75, .55), (3.8, 1.4, .30), "tear", .02, None)] + [((s * 1.6, .1, -.0), (.2, .2, .2), "gold", .05, None) for s in (-1, 1)]
    tb = build_boxes("Tub", tub)
    tb.location = (X + .25, -3.05, .08)
    show(tb, 744, 834)
    r = random.Random(51)
    for k in range(34):                                                                     # a lot of bubbles
        q = r.uniform(.22, .42)
        o = build_boxes("Bubble", [((0, 0, 0), (q, q, q), ("foam", "white")[k % 2] if "foam" in MATS else "white", q * .3, None)])
        a = (X + .25 + r.uniform(-1.75, 1.75), -2.35 + r.uniform(-.55, .5), .86 + r.uniform(0, .12))
        hit = 801 + r.randint(0, 2)
        b = (X + .25 + r.uniform(-2.9, 2.9), -3.4 + r.uniform(-.9, 2.2), .12)
        m = [(p + q_) / 2 for p, q_ in zip(a, b)]
        if k % 3:
            keyvec(o, "location", [(744, a, C), (hit, a, "QUART"), (hit + 7, (m[0], m[1], r.uniform(2.2, 3.6)), Q), (hit + 16, b, C)])
        else:
            o.location = a
        show(o, 744, 834)
    duck = build_boxes("Duck", [((0, 0, .10), (.30, .40, .20), "yellow", .07, None), ((0, -.10, .29), (.22, .22, .20), "yellow", .06, None), ((0, -.24, .27), (.12, .10, .06), "carrot", .02, None)] + [((s * .07, -.215, .33), (.04, .02, .05), "shadow", .005, None) for s in (-1, 1)])
    keyvec(duck, "location", [(744, (X + .55, -2.75, .80), "SINE"), (770, (X + .80, -2.75, .80), "SINE"), (800, (X + .60, -2.75, .80), "QUART"), (808, (X + .5, -3.2, 3.0), Q), (816, (X + .1, -3.1, .98), C)])
    show(duck, 744, 834)
    P = (X + 1.35, -2.1, .42)
    ball("angry", 798, 834, [(798, (P[0], P[1], 6.0), Q), (801, P, C)], s=.98, sq=land(801), look=[(810, -1, 0)], turn=[(798, 0), (808, 0), (813, -24)], mouth=.2)
    crash(798, 834, P[0], P[1], 6.0, seed=6, n=18)
    drops("tear", 26, 801, 0, (P[0], P[1] - .6, 1.0), (P[0] - .3, -3.3, .1), (.12, .12, .12), (2.6, .9, 0), 2.6, 7, 16, None, 834)
    for dx, z in ((-.3, 2.72), (.1, 2.80), (.35, 2.70)):
        o = build_boxes("Bubble", [((0, 0, 0), (.42, .42, .34), "white", .12, None)])
        o.location = (P[0] + dx, P[1] - .45, z)
        show(o, 808, 834)
    # four letters
    X = CROSS
    st = [((0, 0, 1.5), (.12, .12, 3.0), "metal", .02, None)]
    w = 1.26
    st += [((0, -.08, 3.05), (w, .08, w * .44), "red", .01, None), ((0, -.08, 3.05), (w * .44, .076, w), "red", .01, None), ((0, -.08, 3.05), (w * .78, .072, w * .78), "red", .01, None)] + sign("STOP", 0, -.14, 3.05, .068, "white")
    so = build_boxes("Stop_sign", st)
    so.location = (X + 1.75, -2.2, 0)
    keys(so, "rotation_euler", 1, [(834, 0, C), (894, 0, "QUART"), (898, .5, C)])
    show(so, 834, 918)
    P = (X + .85, -1.55, .50)
    ball("angry", 889, 918, [(889, (P[0], P[1], 11), Q), (894, P, C)], sq=land(894), look=[(902, 1, .6), (909, 1, .6), (912, 0, 0)], turn=[(889, 0), (900, 0), (904, 16)], mouth=.2)
    boom(894, P[0], P[1], "concrete", 26, 8)
    # one picture
    X = GYM
    ph = build_boxes("Phone", held([((0, 0, 0), (.28, .05, .48), "shadow", .03, None), ((0, .03, 0), (.24, .01, .42), "screen", .01, None)]))
    hold(ph, dave, "Arm.L", (0, -.76, .10), flat_, 918, 962)
    fl = build_boxes("Drop_flash", [((0, 0, 0), (.9, .05, .12), "star", .02, None), ((0, 0, 0), (.12, .05, .9), "star", .02, None), ((0, 0, 0), (.34, .05, .34), "star", .02, None)])
    fl.location = (X + 1.62, -3.05, 2.30)
    grow(fl, [(944, .1, "QUART"), (946, 1.0, "SINE"), (951, .05, C)])
    show(fl, 944, 951)
    P = (X + 1.60, -1.85, .50)
    ball("angry", 988, 1014, [(988, (P[0], P[1], 13), Q), (994, P, C)], sq=land(994), look=[(1002, -1, -1)], turn=[(988, 0), (1001, 0), (1005, -14)], mouth=.2)
    boom(994, P[0], P[1], "stone", 26, 9)
    # nobody can
    X = ROAD
    car = [((0, 0, .52), (2.7, 3.9, .52), "lilac", .12, None), ((0, -1.45, .86), (2.5, 1.2, .30), "lilac", .12, None), ((0, 1.35, .90), (2.5, 1.1, .36), "lilac", .12, None)] + [((s * 1.28, .1, .90), (.14, 2.0, .34), "lilac", .05, None) for s in (-1, 1)] + [((0, .78, 1.1), (2.3, .22, .7), "white", .07, None), ((0, -.98, 1.04), (2.4, .08, .12), "metal", .02, None)]
    car += [((0, -1.98, .62), (1.5, .08, .26), "metalb", .02, None), ((0, -1.99, .32), (2.7, .18, .20), "metal", .05, None)] + [((s * .98, -2.0, .70), (.40, .08, .30), "headlight", .05, None) for s in (-1, 1)] + [((s * 1.22, y, .32), (.34, .72, .64), "black", .12, None) for s in (-1, 1) for y in (-1.25, 1.25)]
    car += [((.52 + math.cos(k * math.pi / 4) * .20, -.80, 1.26 + math.sin(k * math.pi / 4) * .18), (.13, .06, .13), "shadow", .02, None) for k in range(8)]
    co = build_boxes("Car", car)
    keyvec(co, "location", [(f, (X - .05, -2.45, (.05 if k % 2 else 0)), "SINE") for k, f in enumerate(range(1014, 1112, 5))])
    show(co, 1014, 1110)
    roll_y = [(1014, 3.4, "SINE"), (1040, 2.4, "SINE"), (1064, 4.2, "SINE"), (1110, 17.0, L)]
    for m, a, b in (("angry", 1014, 1062), ("big", 1062, 1110)):
        pts = []
        for k, f in enumerate(range(1014, 1111, 4)):
            (fa, ya, _), (fb, yb, _) = next(((p, q) for p, q in zip(roll_y, roll_y[1:]) if p[0] <= f <= q[0]))
            u = (f - fa) / (fb - fa)
            if a - 4 <= f <= b + 4:
                pts.append((f, (X + 1.15, ya + (yb - ya) * u * u * (3 - 2 * u), .30 if k % 2 else 0), "SINE"))
        ball(m, a, b, pts, s=1.15, nod=beat(a, b, 8, 16, -12), roll=beat(a, b, 6, -6, 6), look=[(a, -.6, -.6)], mouth=.9 if m == "big" else .5)
        for f in range(a, b, 8):
            y = min(pts, key=lambda p: abs(p[0] - f))[1][1]
            dust(f, (X + 1.15, y - .8, .1), 6, 1.4, .18, "asphalt", f)
    for k in range(22):                                                                     # the town goes by
        for s_ in (-1, 1):
            t = []
            if (k + (s_ > 0)) % 2:
                tree(t, 0, 0, random.Random(k * 2 + s_), "leaves_pink" if k % 3 == 0 else "leaves", 1.3)
            else:
                t += lamp(0, 0)
            o = build_boxes("Passing", t)
            y = -42 + k * 4.4
            keyvec(o, "location", [(1014, (X + .3 + s_ * 5.6, y, 0), L), (1110, (X + .3 + s_ * 5.6, y + 42, 0), C)])
            seen = 1014 + max(0, math.ceil((-3.6 - y) / 42 * 96))                               # not before it is past the camera
            show(o, min(seen, 1109), 1110)
    for k in range(26):
        o = build_boxes("Passing_line", [((0, 0, 0), (.20, 1.7, .02), "white", .003, None)])
        y = -48 + k * 4.0
        keyvec(o, "location", [(1014, (X + .3, y, .035), L), (1110, (X + .3, y + 42, .035), C)])
        show(o, 1014, 1110)
    # a table for two
    X = CAFE
    hold(build_boxes("Roses", [((0, 0, .10), (.16, .16, .30), "white", .02, None)] + [((x, y, .36), (.15, .15, .15), "red", .05, None) for x, y in ((-.1, 0), (.1, 0), (0, .1), (0, -.1))]), milo, "Arm.L", (0, -.68, .06), (math.radians(20), 0, 0), 1110, 1188)
    T = (X + .62, -1.75)
    tab = build_boxes("Cafe_table", [((0, 0, .92), (1.15, .95, .08), "white", .03, None), ((0, 0, .46), (.12, .12, .9), "metalb", .02, None), ((0, 0, .04), (.6, .6, .08), "metalb", .02, None), ((-.25, -.1, 1.04), (.26, .26, .16), "scoop", .05, None), ((.28, 0, 1.12), (.10, .10, .30), "wax", .02, None), ((.28, 0, 1.31), (.07, .07, .10), "spark", .02, None)])
    tab.location = (T[0], T[1], 0)
    keys(tab, "scale", 2, [(1110, 1, C), (1147, 1, "QUART"), (1149, .10, C)])
    show(tab, 1110, 1188)
    P = (T[0] - .22, T[1] + .25, .12)
    ball("angry", 1143, 1166, [(1143, (P[0], P[1], 11), Q), (1148, P, C)], s=.84, sq=land(1148), mouth=.2, look=[(1156, -1, 0)], turn=[(1143, 0), (1156, 0), (1161, -26)])
    ball("smug", 1166, 1188, [(1166, P, C)], s=.84, mouth=.3, look=[(1166, -1, 0), (1174, 1, 0), (1182, -1, 0)], turn=[(1166, -26)])
    boom(1148, P[0], P[1], "creamstone", 26, 10)
    for k, (bx, x) in enumerate((([((0, 0, .03), (.44, .44, .05), "white", .02, None)], -.9), ([((0, 0, .1), (.24, .24, .18), "scoop", .05, None)], 1.5))):
        o = build_boxes("Drop_dish", bx)
        keyvec(o, "location", [(1148, (T[0], T[1], 1.0), "QUART"), (1155, (X + x * .7, -2.8, 2.3), Q), (1163, (X + x, -3.5, .02), C)])
        keys(o, "rotation_euler", 0, [(1148, 0, L), (1163, 12.57, C)])
        show(o, 1148, 1188)
    # the whole plan
    X = SUBURB
    um = [((0, 0, .55), (.06, .06, 1.5), "oak", .01, None)]
    for k, q in enumerate((1.9, 1.5, 1.0, .5)):
        um += [((x * q / 4 - q * 3 / 8 * 0, y * q / 4, 1.22 + k * .11), (q / 2 * .99, q / 2 * .99, .11), ("red", "white")[(a + b) % 2], .02, None) for a, x in enumerate((-1, 1)) for b, y in enumerate((-1, 1))]
    uo = build_boxes("Umbrella", um + [((0, 0, 1.66), (.08, .08, .14), "gold", .02, None)])
    keyvec(uo, "location", [(1188, (X - .50, -3.32, 1.25), C), (1250, (X - .50, -3.32, 1.25), "QUART"), (1254, (X + .1, -2.05, .62), C)])
    for a in (0, 1):
        keys(uo, "scale", a, [(1188, .16, C), (1204, .16, "BACK"), (1210, 1.0, C), (1251, 1.0, "QUART"), (1254, 1.25, C)])
    keys(uo, "scale", 2, [(1188, 1, C), (1251, 1, "QUART"), (1254, .10, C)])
    show(uo, 1188, 1284)
    P = (X + .1, -1.95, .74)
    ball("angry", 1248, 1268, [(1248, (P[0], P[1], 13), Q), (1254, P, C)], sq=land(1254), mouth=.2)
    ball("happy", 1268, 1284, [(1268, P, C)], roll=beat(1268, 1284, 5, -5, 5), mouth=.5)
    boom(1254, P[0], P[1], "concrete", 28, 11)
    # just checking
    X = BAKERY
    hold(build_boxes("Bagel", held(donut("bagel"))), milo, "Arm.R", (0, -.74, .16), up_, 1284, 1356)
    Z = (X + 1.25, -1.9)
    near = (X + .62, -2.15, .30)
    ball("angry", 1284, 1314, [(1284, (Z[0], Z[1], 4.9), C), (1296, (Z[0], Z[1], 4.9), "SINE"), (1311, (Z[0], Z[1], .55), "SINE"), (1318, (Z[0], Z[1], .5), C)], look=[(1300, -1, -1)], yaw=-16, mouth=.2)
    ball("smug", 1314, 1344, [(1314, (Z[0], Z[1], .5), "SINE"), (1322, near, "SINE"), (1332, (near[0] + .05, near[1], near[2] + .1), "SINE"), (1344, near, C)], look=[(1314, -1, -.5), (1326, -1, .6), (1333, -1, -.6), (1339, -1, 0)], turn=[(1314, -16), (1322, -34)], nod=[(1314, 0), (1322, 8)], mouth=.15)
    ball("calm", 1344, 1356, [(1344, near, "SINE"), (1356, (Z[0], Z[1], 2.2), C)], look=[(1344, -1, 0)], turn=[(1344, -34), (1352, -14)], mouth=.3)
    # it is very simple
    X = CLASS
    ring = lambda x, z, c="kidtop": [((x + math.cos(k * math.pi / 4) * .26, 0, z + math.sin(k * math.pi / 4) * .26), (.15, .04, .15), c, .005, None) for k in range(8)]
    arrow = lambda x, z, d, c: [((x, 0, z + d * (.06 + k * .11)), (.10, .04, .11), c, .004, None) for k in range(3)] + [((x + s * k * .10, 0, z - d * (.10 - k * .10)), (.10, .04, .10), c, .004, None) for k in range(3) for s in (-1, 1)]
    tick = lambda x, z: [((x + a * .09, 0, z + b * .09), (.10, .04, .10), "lime", .004, None) for a, b in ((-2, 0), (-1, -1), (0, -2), (1, -1), (2, 0), (3, 1))]
    cross = lambda x, z: [((x + a * .09, 0, z + b * .09), (.10, .04, .10), "litred", .004, None) for a, b in ((-2, 2), (-1, 1), (0, 0), (1, -1), (2, -2), (2, 2), (1, 1), (-1, -1), (-2, -2))]
    bd = ring(-1.9, 4.5) + arrow(-1.1, 4.5, 1, "white") + tick(-.25, 4.5) + ring(-1.9, 3.3) + arrow(-1.1, 3.3, -1, "white") + cross(-.25, 3.3) + ring(1.5, 4.0, "scoop") + [((.62 + k * .13, 0, 4.0), (.14, .04, .06), "white", .004, None) for k in range(4)] + [((1.5 + dx, 0, 2.95 + dz), (.10, .04, .10), "yellow", .004, None) for dx, dz in ((-.1, .3), (0, .36), (.1, .3), (.14, .2), (.06, .1), (0, 0), (0, -.18))]
    bo = build_boxes("Board_marks", bd)
    bo.location = (X + .5, 1.38, 0)
    show(bo, 1356, 1440)
    step_ = build_boxes("Step", [((0, 0, .15), (1.1, .9, .30), "red", .04, None)])
    step_.location = (X - .30, .2, 0)
    show(step_, 1356, 1440)
    hold(build_boxes("Pointer", [((0, 0, .34), (.05, .05, .90), "oak", .005, None), ((0, 0, .80), (.07, .07, .08), "red", .01, None)]), mayor, "Arm.L", (0, -.68, .04), (0, 0, 0), 1356, 1400)
    P = (X + 1.45, -1.7, .45)
    ball("calm", 1356, 1398, [(f, (P[0], P[1], P[2] + (.12 if k % 2 else 0)), "SINE") for k, f in enumerate(range(1356, 1412, 14))], look=[(1356, -1, 1), (1372, 0, 1), (1384, -1, 1)], turn=[(1356, -30)], roll=[(1356, 0), (1376, 10), (1390, -10)], mouth=.2)
    ball("think", 1398, 1440, [(f, (P[0], P[1], P[2] + (.16 if k % 2 else 0)), "SINE") for k, f in enumerate(range(1398, 1444, 5))], look=[(f, (-1, 1)[k % 2], (1, -1)[k // 2 % 2]) for k, f in enumerate(range(1398, 1440, 6))], turn=[(1398, -30), (1404, -8)], roll=beat(1398, 1440, 4, -9, 9), mouth=.6)
    for k, f in enumerate(range(1400, 1438, 3)):
        for s in (-1, 1):
            o = build_boxes("Smoke", [((0, 0, 0), (.26, .26, .26), "steam", .08, None)])
            x = P[0] + s * .9
            keyvec(o, "location", [(f, (x, P[1], 2.7), L), (f + 14, (x + s * .5, P[1], 4.1), C)])
            grow(o, [(f, .5, "SINE"), (f + 14, 1.7, C)])
            show(o, f, min(f + 14, 1440))
    for k, f in enumerate(range(1400, 1436, 7)):
        o = build_boxes("Drop_what", [((dx, 0, dz), (.11, .06, .11), "yellow", .01, None) for dx, dz in ((-.1, .3), (0, .36), (.1, .3), (.14, .2), (.06, .1), (0, 0), (0, -.18))])
        x = P[0] + (-.7, .5, -.1, .8, -.5, .2)[k % 6]
        keyvec(o, "location", [(f, (x, P[1] - .5, 2.9), L), (f + 16, (x * 1.0 + (.3 if k % 2 else -.3), P[1] - .5, 4.3), C)])
        show(o, f, min(f + 16, 1440))


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (PLAZA, KITCH, STREET, OFFICE, CITYH, ELEV, ROOF, BEACH, PARK, BATH, CROSS, GYM, ROAD, CAFE, SUBURB, BAKERY, CLASS)]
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
    # 1 it drops / what donut
    V(0, (PLAZA + .20, -2.2, 2.10), 6.8, -6, -1.1, to=5.9, p1=(PLAZA + .15, -2.2, 1.70), up1=-.4, snap=(4, 9), who=("milo@12-66",), shake=((6, 18, .30),)),
    V(34, (PLAZA - .35, -2.5, 1.70), 5.0, 12, .1, to=4.5, who=("milo",)),
    # 2 the kitchen / one bite / it was watching
    V(66, (KITCH - .30, -2.6, 1.75), 5.2, -12, .5, to=4.6, who=("milo",)),
    V(99, (KITCH + .25, -.8, 2.20), 6.6, -4, .1, to=6.2, snap=(108, 114), focus=(KITCH + 1.4, 1.5, 2.9), fs=14),
    # 3 from the air / on the head / it sees the donut
    V(132, (0, 0, 0), 1, fly=[(132, (STREET + .2, .6, 2.0), 13.5, 30, 9.0), (158, (STREET + .15, -2.4, 1.6), 5.8, 8, -.2), (166, (STREET + .15, -2.4, 1.9), 6.2, 4, -.6)], shake=((170, 182, .30),)),
    V(178, (STREET + .25, -2.3, 1.35), 5.4, -14, .2, to=4.4, focus=(STREET + .1, -3.1, 1.3)),
    # 4 nice / not nice
    V(198, (OFFICE + 1.00, -2.1, 1.80), 4.2, -12, .1, to=3.9, focus="boss", who=("boss@198-228",)),
    V(224, (OFFICE + .02, -2.2, 1.90), 6.2, 10, -.5, to=5.8, who=("milo@240-250",), shake=((235, 247, .30),)),
    V(250, (OFFICE - .40, -2.5, 1.70), 4.7, -14, .2, to=4.3, who=("milo",)),
    # 5 a speech / the view behind it / well
    V(276, (CITYH + .95, -2.5, 1.85), 4.3, 10, -.1, to=4.0, focus="mayor", who=("mayor",)),
    V(300, (CITYH + .30, -1.0, 3.10), 9.2, -3, .2, to=8.8, fs=16, shake=((312, 330, .40),)),
    V(330, (0, 0, 0), 1, fs=16, who=("milo@330-338",), fly=[(330, (CITYH + .05, -2.3, 1.75), 5.8, 10, .3), (338, (CITYH + .05, -2.2, 1.85), 6.2, 10, .8), (354, (CITYH + .5, 1.0, 2.4), 13.0, 14, 5.5)]),      # a drone, up and away
    # 6 going up / maybe just one / no
    V(354, (ELEV + .10, -2.3, 1.75), 5.7, 0, .1, to=5.3, who=("milo",)),
    V(384, (ELEV - .05, -2.5, 1.60), 4.5, 12, .3, to=4.2, focus=(ELEV + .2, -2.9, 1.5)),
    V(406, (ELEV + .05, -2.3, 1.75), 5.2, -10, .2, to=4.5, who=("milo",)),
    # 7 the plan / it reads / brain
    V(426, (0, 0, 0), 1, who=("milo@444-456",), fly=[(426, (ROOF + .4, .5, 2.6), 12.0, -32, 6.0), (444, (ROOF + .10, -2.2, 1.85), 6.0, -10, -.3), (456, (ROOF + .10, -2.2, 1.85), 5.8, -8, -.3)]),
    V(456, (ROOF + 1.10, -1.7, 2.05), 4.9, 8, -.2, to=4.0, focus=(ROOF + 1.1, -2.7, 2.1)),
    V(479, (ROOF - .45, -2.6, 1.70), 4.5, 12, -.3, to=4.0, who=("milo",)),
    # 8 down / up / it is stuck
    V(504, (BEACH + .10, -2.0, 2.45), 8.0, -4, -.6, to=7.2, fs=14),
    V(530, (0, 0, 0), 1, fs=14, fly=[(530, (BEACH + .10, -2.2, 2.2), 5.8, 16, -.9), (553, (BEACH + .10, -1.9, 2.9), 7.2, 6, -1.6)]),
    V(560, (BEACH + .10, -1.7, 3.55), 6.4, -12, -1.4, to=5.4, focus=(BEACH + .1, -2.8, 4.3), fs=12),
    # 9 a year / happy new one
    V(588, (0, 0, 0), 1, who=("milo@588-624",), fly=[(588, (PARK + .15, -2.3, 2.0), 6.0, -16, .1), (626, (PARK + .15, -2.3, 2.0), 6.0, 16, .5)]),                                   # around them
    V(626, (0, 0, 0), 1, fs=14, fly=[(626, (PARK + .2, -2.0, 2.2), 6.4, 6, -.8), (654, (PARK + .4, 1.0, 3.9), 10.5, 0, -1.6)]),
    # 10 everybody has one / uh / oh
    V(654, (0, 0, 0), 1, fs=14, who=("milo@672-690",), fly=[(654, (PLAZA + .5, .5, 2.8), 12.0, 28, 6.0), (672, (PLAZA + .05, -2.0, 1.95), 6.8, 8, .1), (690, (PLAZA + .05, -2.2, 1.85), 6.0, 4, .1)]),
    V(690, (PLAZA - .50, -2.7, 1.75), 4.2, -8, .1, to=3.7, who=("milo",)),
    V(717, (PLAZA + .20, -2.2, 2.10), 7.2, -6, -.9, to=6.8, p1=(PLAZA + .20, -2.2, 2.35), up1=-1.3),
    # ------------------------------------------------------------ the extra scenes of the TikTok version
    V(744, (0, 0, 0), 1, who=("milo@744-780",), fly=[(744, (BATH - .55, -2.5, 1.45), 3.7, -10, .5), (780, (BATH + .10, -2.2, 1.80), 5.7, 6, .8)]),                            # close, and slowly out
    V(780, (BATH + .15, -2.2, 1.95), 6.4, -8, .4, to=6.0, shake=((801, 813, .30),)),
    V(815, (BATH - .10, -2.3, 1.70), 5.0, 10, .5, to=4.6, who=("milo",)),
    V(834, (CROSS + .10, -2.3, 1.95), 6.3, 12, -.1, to=6.0, who=("milo", "jax")),
    V(860, (CROSS + 1.10, -2.3, 2.15), 4.4, -14, -.4, to=3.9, focus="jax", who=("jax@860-884",)),
    V(885, (CROSS + .15, -2.2, 1.95), 6.6, -4, -.5, to=5.9, shake=((894, 906, .30),)),
    V(918, (GYM + .20, -1.9, 2.60), 7.6, 12, -1.7, to=7.0, who=("dave@918-934",)),
    V(938, (GYM + .75, -2.3, 1.80), 4.3, -14, 0, to=4.0, focus="dave", who=("dave@940-960",)),
    V(964, (GYM + .12, -2.2, 1.95), 6.8, 6, .0, to=6.8, who=("milo", "dave@964-984"), shake=((994, 1006, .30),)),
    V(1014, (0, 0, 0), 1, shake=((1030, 1050, .05),), fly=[(1014, (ROAD + .3, 1.0, 1.6), 13.5, 28, 7.5), (1034, (ROAD + .15, -2.2, 1.85), 6.6, 8, -.2), (1050, (ROAD + .15, -2.2, 1.85), 6.0, 2, -.4)]),   # the chase from the air
    V(1050, (ROAD + .15, -2.4, 2.00), 5.2, -14, -.7, to=4.8, who=("milo", "grandma"), shake=((1050, 1076, .05),)),
    V(1076, (ROAD + .20, -1.8, 2.00), 6.0, 10, .3, to=6.6, who=("milo", "grandma"), shake=((1076, 1110, .05),), fs=14),
    V(1110, (CAFE - .05, -1.9, 2.00), 8.0, 20, 1.2, to=6.8, yaw1=6, up1=.3),
    V(1140, (CAFE + .15, -2.1, 1.90), 7.0, -6, -.5, to=6.3, who=("milo@1152-1164",), shake=((1148, 1160, .30),)),
    V(1164, (CAFE + .05, -2.2, 1.80), 6.4, 4, .2, to=6.2, who=("milo",)),
    V(1188, (SUBURB + .10, -2.6, 1.90), 5.0, -12, -.2, to=4.6, who=("milo@1188-1200",)),
    V(1220, (0, 0, 0), 1, who=("milo@1220-1240",), shake=((1254, 1266, .30),), fly=[(1220, (SUBURB + .10, -2.6, 1.80), 3.9, 6, 0), (1246, (SUBURB + .10, -2.4, 2.10), 6.6, 6, -.6), (1256, (SUBURB + .10, -2.4, 1.90), 6.4, 6, -.4)]),
    V(1262, (SUBURB + .10, -2.4, 1.15), 5.2, -12, .4, to=4.6, focus=(SUBURB + .1, -3.0, 1.2)),
    V(1284, (BAKERY + .05, -2.4, 2.00), 6.0, 10, .1, to=5.8, who=("milo",)),
    V(1317, (BAKERY - .22, -2.6, 1.70), 4.6, -6, .1, to=4.2, focus=(BAKERY - .2, -3.1, 1.6), who=("milo",)),
    V(1341, (BAKERY + .05, -2.4, 1.95), 5.6, 12, .2, to=5.9, who=("milo",)),
    V(1356, (CLASS + .25, -1.0, 2.55), 6.9, -8, .0, to=6.4, who=("mayor@1356-1384",), fs=14),
    V(1386, (CLASS + .95, -1.4, 2.25), 5.8, 10, -.3, to=4.6, snap=(1398, 1403), focus=(CLASS + 1.4, -2.9, 2.0)),
    V(1412, (CLASS + .05, -2.2, 1.95), 5.9, -6, .2, to=5.4, who=("milo",)),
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
                if hit and not ob.hide_render and (loc - mid).length > .5 * rig.pose.bones["Head"].matrix.to_scale()[0] and not ob.name.startswith(("Firefly", "Leaf", "Dust", "Drop", "Bubble", "Passing", "Donut", "Bagel", "Mic", "Smoke", "Heart")):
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
    mp4_settings(sc, out / "in_this_town_resolution_ball.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_resolution_ball_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_resolution_ball.blend"))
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
