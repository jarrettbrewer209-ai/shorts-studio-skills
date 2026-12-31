"""In This Town: "My shadow quit" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, sixteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with eight more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_shadow_quit.py -- --version tiktok --out renders
    blender -b -P in_this_town_shadow_quit.py -- --version shorts --out renders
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
    00.00-01.55  In this town, my shadow quit.
    01.80-04.30  He got tired of following me, so he decided to be me instead.
    04.55-08.30  * I tried going outside without one, but a lady called me a ghost and threw salt at me.
    08.55-11.30  By nine he had my job, because he actually showed up on time.
    11.55-15.05  * He took my desk, my coffee mug, and my parking spot, and I don't even own a car.
    15.30-17.80  And my boss loves him, because he doesn't microwave fish.
    18.05-22.30  * He even uses my gym. I've paid for it for three years, and I've never been inside.
    22.55-25.55  * Then my mom called to say how proud she is, but she was calling him.
    25.80-28.55  Then Grandma put his picture on her fridge, right on top of mine.
    28.80-31.80  * And Jax threw him a surprise party. It was my birthday.
    32.05-35.30  * So I put up lost posters, but it's just a picture of me, colored in.
    35.55-38.05  So I went to buy a new shadow, but all they had was a duck.
    38.30-41.30  * Then I took him to court, and he didn't say one word, and he still won.
    41.55-44.80  * He went on a date with my crush, and she said he's such a good listener.
    45.05-47.80  I chased him with a flashlight, but that just made three of him.
    48.05-50.80  So I waited until noon, because that's when shadows get tiny.
    51.05-52.80  I put him in a jar, and I got my life back.
    53.05-54.55  But then the sun started going down.
    54.80-56.80  Now he's forty feet tall, and he's my boss.
    57.05-59.80  So I follow him around all day. And today, I quit.

VOICEOVER, SHORTS
    00.00-01.55  In this town, my shadow quit.
    01.80-04.30  He got tired of following me, so he decided to be me instead.
    04.55-07.30  By nine he had my job, because he actually showed up on time.
    07.55-10.05  And my boss loves him, because he doesn't microwave fish.
    10.30-13.05  Then Grandma put his picture on her fridge, right on top of mine.
    13.30-15.80  So I went to buy a new shadow, but all they had was a duck.
    16.05-18.80  I chased him with a flashlight, but that just made three of him.
    19.05-21.80  So I waited until noon, because that's when shadows get tiny.
    22.05-23.80  I put him in a jar, and I got my life back.
    24.05-25.55  But then the sun started going down.
    25.80-27.80  Now he's forty feet tall, and he's my boss.
    28.05-30.80  So I follow him around all day. And today, I quit.
  In the last frame he holds the sign that his shadow holds in the first one.
"""
import argparse
import math
import random
import sys
import zlib
from pathlib import Path

FPS, SHORT, END = 24, 744, 1440         # frames 0..743 are the Shorts version (31 s), 744..1439 are the extra TikTok scenes
TIKTOK = ((0, 108), (744, 840), (108, 180), (840, 930), (180, 246), (930, 1116), (246, 318), (1116, 1278), (318, 384), (1278, 1440), (384, 744))     # 60 s
PX = 1.8 / 32                           # one character pixel (a character is 32 px = 1.8 m)
SAFE = (0.04, 0.84, 0.08, 0.75)         # Shorts safe zone: left, right, top, bottom (fractions, from the top left)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:                               # plain "python file.py --help", or Run Script inside Blender (no arguments)
        argv = argv[1:] if argv[0].endswith(".py") else []
    p = argparse.ArgumentParser(prog="in_this_town_shadow_quit.py", description="Build and render the short.")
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
    for name, c in (("shade", "2c2b3f"), ("shade2", "1b1a28"), ("sunset", "ff6a10"), ("jar", "cfe8f4"), ("beam", "fff0a8"), ("petalr", "ee6f86"), ("noodle", "f0d58a"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
           "water": (.05, .12, 0), "star": (3.0, .5, 0), "sunset": (1.1, .5, 0), "jar": (.05, .08, 0), "beam": (.9, .5, 0),  "cloud": (.22, 1, 0), "steam": (.25, 1, 0)}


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
    bsdf.inputs["Alpha"].default_value = {"jar": .13, "beam": .13}.get(name, 1)            # you can look through these two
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
STREET, OFFICE, BREAK, FRIDGE, SHOP, UNDER, PARK, DOWNTOWN = 200, 320, 440, 560, 680, 800, 920, 1040
MARKET, GARAGE, GYM, LOUNGE, PARTY, WALL, COURTROOM, CAFE = 1160, 1280, 1400, 1520, 1640, 1760, 1880, 2000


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
    for i, (x, y, w, d, h, m) in enumerate(((-30, 0, 10, 7, 21, "creamstone"), (-18, 4, 9, 7, 26, "bluestone"), (-8, 0, 8, 7, 17, "stone"), (1, 5, 9, 7, 25, "brickred"),
                                            (11, 0, 9, 7, 20, "creamstone"), (21, 4, 9, 7, 28, "bluestone"), (31, 0, 10, 7, 18, "brickred"))):
        tower(b, x, y, w, d, h, m, "glass" if i % 2 else "glass2", 3 + i % 2, i + 70)
    ob = build_boxes("Skyline", b, jitter=.07)
    ob.location = (STREET + 4, 34, 0)
    for x, y, z in ((SHOP - 4, 32, 0), (PARK + 5, 40, 0), (DOWNTOWN - 2, 30, 0), (MARKET + 4, 32, 0), (GARAGE - 6, 30, -9), (CAFE + 3, 34, 0)):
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


def stoop(X, y, m, door, s=1):
    """A brownstone: steps, a coloured door and tall windows."""
    p = [((X, y + 2, 4.2), (4.7, 4, 8.4), m, .04, None), ((X, y - .15, 8.5), (4.9, .6, .4), "white", .04, None)]
    p += [((X - 1.1 * s, y - .06, 2.3), (1.1, .16, 2.4), door, .04, None), ((X - 1.1 * s, y - .12, 3.7), (1.5, .3, .25), "white", .03, None)] + [((X - 1.1 * s, y - .45 - k * .38, .93 - k * .27), (1.5, .40, .28), "stone", .02, None) for k in range(4)]
    return p + [((X + q, y - .03, z), (1.0, .12, 1.6), "glass", .02, "fit") for q, z in ((1.1 * s, 2.5), (-1.1, 6.0), (1.1, 6.0))] + [((X + q, y - .16, z), (1.3, .34, .14), "white", .02, None) for q, z in ((1.1 * s, 1.62), (-1.1, 5.12), (1.1, 5.12))]


def desk(X, y=-2.35, w=2.6, m="spruce", top="oak"):
    return [((X, y, .50), (w, .80, 1.0), m, .04, None), ((X, y - .03, 1.04), (w + .14, .96, .10), top, .02, None)] + [((X + q * w / 3.2, y - .43, .5), (w / 3.6, .05, .72), top, .03, None) for q in (-1, 0, 1)]


def build_sets():
    r = random.Random(14)
    p = []
    # --- his street
    X = STREET
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -6.0, -.05), (120, 4.0, .16), "asphalt", .01, None), ((X, -3.96, .02), (120, .18, .12), "stone", .02, None)]
    for k, (m, d) in enumerate((("brickred", "kidtop"), ("creamstone", "roof_green"), ("rose", "yellow"), ("bluestone", "red"), ("brickred", "lilac"))):
        p += stoop(X - 9.6 + k * 4.8, 9.0, m, d, (-1) ** k)
    p += [((X - 4.3, 6.2, .3), (1.5, 1.5, .6), "stone", .04, None), ((X + 6.2, 6.2, .3), (1.5, 1.5, .6), "stone", .04, None)] + lamp(X - 2.9, 4.4)
    tree(p, X - 4.3, 6.2, r, "leaves", 1.15)
    tree(p, X + 6.2, 6.2, r, "leaves_pink", 1.2)
    # --- the office
    X = OFFICE
    p += room(X, "bluestone", "concrete") + window(X + 1.4, .34, 4.1, 3.0, 1.9) + desk(X + 1.25)
    p += [((X - 1.35, .32, 3.7), (1.7, .14, .90), "metalb", .06, None), ((X - 1.35, .26, 3.7), (1.5, .10, .70), "shadow", .03, None)] + sign("9AM", X - 1.35, .18, 3.7, .105, "litred")
    p += [((X - 2.6, .0, .9), (.9, .7, 1.8), "metal", .04, None)] + [((X - 2.6, -.36, .45 + k * .58), (.8, .05, .50), "metalb", .02, None) for k in range(3)] + [((X - 2.6, 0, 2.05), (.4, .4, .5), "carrot", .04, None), ((X - 2.6, 0, 2.55), (.7, .6, .6), "leaves", .08, None)]
    # --- the break room
    X = BREAK
    p += room(X, "mint", "checkb") + [((X + .4, -.05, .55), (6.4, .9, 1.1), "white", .04, None), ((X + .4, -.1, 1.14), (6.6, 1.1, .10), "oak", .02, None)] + [((X - 2.4 + k * 1.1, -.52, .55), (.96, .05, .84), "cream", .03, None) for k in range(6)]
    p += [((X - 1.6 + k * 1.6, .1, 3.9), (1.5, .7, 1.2), "roof_blue", .04, None) for k in range(4)] + [((X + 1.9, -.1, 1.62), (.6, .6, .86), "red", .05, None), ((X + 1.9, -.42, 1.45), (.26, .1, .30), "shadow", .02, None), ((X + 2.6, -.1, 1.45), (.5, .5, .5), "metal", .05, None)]
    # --- Grandma's kitchen, with the big fridge
    X = FRIDGE
    p += room(X, "wallp", "oak") + window(X - 1.8, .34, 3.5) + [((X - 2.3, -.05, .55), (2.0, .9, 1.1), "lilac", .04, None), ((X - 2.3, -.1, 1.14), (2.1, 1.1, .10), "white", .02, None), ((X - 2.5, -.1, 1.45), (.5, .5, .5), "red", .10, None)]
    p += [((X + 1.15, -.55, 2.15), (2.7, 1.5, 4.3), "white", .12, None), ((X + 1.15, -1.31, 1.35), (2.5, .10, 2.5), "steam", .06, None), ((X + 1.15, -1.31, 3.45), (2.5, .10, 1.55), "steam", .06, None)] + [((X + .10, -1.42, z), (.10, .12, h), "metal", .03, None) for z, h in ((2.1, .7), (3.2, .5))]
    # --- the shadow shop
    X = SHOP
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 9.0, 3, 1) + lamp(X - 3.0, 3.4)
    p += [((X + 1.1, 1.0, 1.6), (4.0, .3, 3.2), "lilac", .04, None), ((X + 1.1, .2, 3.3), (4.4, 1.9, .16), "white", .03, None)] + awning(X + 1.1, -.2, 3.42, 4.4, "lilac", "white", 9, 1.4) + [((X + 1.1, -.95, 4.1), (3.3, .14, .84), "shadow", .05, None)] + sign("SHADOWS", X + 1.1, -1.05, 4.1, .105, "yellow")
    p += [((X + 1.1 + q * .92, .80, 1.95), (.70, .10, 1.7), "white", .03, None) for q in (-1.5, -.5, .5, 1.5)] + [((X + 1.1 + q * .92, .72, 2.1), (.5, .06, .16), "red", .01, None) for q in (-1.5, -.5, .5, 1.5)]
    # --- the skate park under the bridge
    X = UNDER
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, 4.2, 6.2), (30, 5, 1.0), "stone", .05, None), ((X, 1.7, 6.7), (30, .3, 1.0), "metal", .04, None)] + [((X + q, 4.2, 3), (1.3, 1.3, 6), "stone", .05, None) for q in (-4.4, 5.2)]
    p += [((X, 9, 2.2), (30, .5, 4.4), "brickred", .02, None)] + [((X - 3.6 + k * 1.05, 8.7, 2.3 + (k % 2) * .3), (.95, .06, 1.0 + (k % 3) * .4), m, .02, None) for k, m in enumerate(("kidtop", "lime", "yellow", "petalr", "lilac", "carrot", "bluebill", "red"))]
    p += [((X + 2.4 + k * .4, 3.6, .15 + k * .13), (.42, 3.0, .3 + k * .26), "oak", .02, None) for k in range(5)]
    # --- the park with the clock
    X = PARK
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None), ((X, 1.5, -.02), (40, 2.2, .08), "path", .02, None)] + flowers(X, r, 60, -7, 7, 3.2, 9)
    p += [((X - 1.55, 2.6, 1.7), (.26, .26, 3.4), "metalb", .04, None), ((X - 1.55, 2.6, .2), (.7, .7, .4), "stone", .05, None)] + disc(X - 1.55, 2.5, 4.35, 1.9, .34, "metalb", .04) + disc(X - 1.55, 2.32, 4.35, 1.62, .10, "white", .02)
    p += [((X - 1.55 + math.sin(k * math.pi / 6) * .66, 2.25, 4.35 + math.cos(k * math.pi / 6) * .66), (.09, .04, .09) if k % 3 else (.13, .04, .16), "shadow", .01, None) for k in range(12)]
    tree(p, X - 5.4, 7.0, r, "leaves_pink", 1.4)
    tree(p, X + 5.0, 8.0, r, "leaves", 1.5)
    # --- downtown
    X = DOWNTOWN
    p += [((X, 25, -.1), (120, 100, .2), "concrete", .01, None), ((X, 6, -.05), (9, 60, .16), "asphalt", .01, None)] + [((X, -6 + k * 3, .04), (.18, 1.4, .02), "paint", .002, None) for k in range(12)]
    for s in (-1, 1):
        for k in range(3):
            tower(p, X + (-13.6 if s < 0 else 7.6), 3 + k * 9, 6, 6, (13, 17, 15)[k] - (3 if s > 0 else 0), ("brickred", "creamstone", "bluestone")[(k + (s > 0)) % 3], "glass" if k % 2 else "glass2", 3, k + 5 * s)
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(18)
    # --- the street market
    X = MARKET
    p += [((X, 5, -.1), (120, 60, .2), "stone", .01, None)] + shops(X, 9.0, 3, 2)
    for k, (a, m) in enumerate((("red", "carrot"), ("roof_green", "lime"), ("yellow", "petalr"))):
        x = X - 3.6 + k * 3.9
        p += awning(x, 3.2, 3.1, 3.2, a, "white", 8, 1.6) + [((x + q * 1.45, 3.7, 1.5), (.12, .12, 3.0), "oak", .02, None) for q in (-1, 1)] + [((x, 3.0, .5), (3.0, 1.1, 1.0), "oak", .03, None)]
        p += [((x - 1.2 + (j % 7) * .4, 2.7 + (j // 7) * .4, 1.12 + (j // 7) * .1), (.30, .30, .28), m, .08, None) for j in range(14)]
    # --- the car park on the roof
    X = GARAGE
    p += [((X, 2, -.1), (40, 26, .2), "asphalt", .01, None), ((X, 11, .6), (40, .4, 1.2), "stone", .04, None), ((X - 1.75, 9.6, 2.0), (2.2, .2, 2.2), "bluebill", .05, None), ((X - 1.75, 9.6, .5), (.2, .2, 1.0), "metal", .02, None)] + sign("P", X - 1.75, 9.45, 2.0, .30, "white")
    p += [((X + q, 1.0, .02), (.14, 9, .03), "paint", .003, None) for q in (-3.2, -.55, 3.4, 6.2)]
    for x, m in ((X + 5.0, "teal"), (X - 4.6, "cream")):
        p += [((c[0] + x, c[1] + 2.6, c[2]), s_, mt, b, uv) for c, s_, mt, b, uv in car_boxes(m)]
    # --- the gym
    X = GYM
    p += room(X, "brick", "roof_blue") + [((X - 1.35, .30, 4.0), (2.0, .12, 1.0), "red", .05, None)] + sign("GYM", X - 1.35, .20, 4.0, .14, "white") + [((X + 1.5, .34, 3.2), (3.0, .10, 3.2), "glass", .03, "fit")]
    p += [((X - 2.6, -.2, .75), (1.7, .5, .10), "metal", .02, None), ((X - 2.6, -.2, 1.35), (1.7, .5, .10), "metal", .02, None)] + [((X - 3.2 + (k % 4) * .4, -.25, .95 + (k // 4) * .6), (.16, .40, .30), ("shadow", "red", "kidtop", "lime")[(k * 3) % 4], .04, None) for k in range(8)]
    # --- his living room
    X = LOUNGE
    p += room(X, "rose", "spruce") + window(X - 1.7, .34, 3.5) + [((X, -3, .02), (5.4, 3.4, .04), "cream", .02, None), ((X + 1.3, -.95, .45), (3.0, 1.2, .60), "teal", .12, None), ((X + 1.3, -.40, 1.1), (3.0, .40, 1.3), "teal", .12, None)] + [((X + 1.3 + s * 1.5, -.95, .75), (.36, 1.2, .9), "teal", .10, None) for s in (-1, 1)]
    p += [((X + 1.5, .33, 3.8), (1.5, .08, 1.3), "gold", .04, None), ((X + 1.5, .28, 3.8), (1.3, .06, 1.1), "meadow", .02, None), ((X + 1.5, .24, 4.0), (.5, .05, .3), "yellow", .02, None)]
    # --- the party
    X = PARTY
    p += room(X, "cream", "checker") + window(X - 2.2, .34, 3.3, 1.5, 1.9)
    p += [((X + k * .55 - 2.7, .30, 5.0 - .10 * (4.5 - abs(k - 4.5))), (.42, .05, .50), ("red", "yellow", "kidtop", "lime", "petalr")[k % 5], .02, None) for k in range(11)] + [((X + 1.2, .30, 4.0), (1.9, .10, .86), "petalr", .05, None)] + sign("YAY", X + 1.2, .20, 4.0, .12, "white")
    p += [((X + .35, -2.8, .27), (1.2, .8, .54), "white", .04, None), ((X + .35, -2.8, .68), (.80, .60, .30), "petalr", .05, None), ((X + .35, -2.8, .92), (.54, .42, .22), "white", .05, None)] + [((X + .35 + q * .16, -2.8, 1.10), (.05, .05, .18), "yellow", .01, None) for q in (-1, 0, 1)] + [((X + .35 + q * .16, -2.8, 1.22), (.05, .05, .07), "spark", .01, None) for q in (-1, 0, 1)]
    p += [((X + x, -.2, z), (.46, .46, .56), m, .16, None) for x, z, m in ((2.7, 3.0, "red"), (3.05, 2.5, "kidtop"), (2.55, 2.3, "yellow"), (-.9, 3.1, "lime"), (-1.2, 2.6, "carrot"))]
    # --- the brick wall with the posters
    X = WALL
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, .9, 3.6), (30, .5, 7.2), "brickred", .02, None), ((X, .6, 7.2), (30, .9, .3), "stone", .03, None), ((X - 3.5, .1, .6), (1.1, .9, 1.2), "roof_green", .06, None)]
    for k in range(4):
        x, z = X - .10 + (k % 2) * 1.75, 1.75 + (k // 2) * 2.15
        p += [((x, .60, z), (1.45, .06, 1.95), "white", .02, None), ((x, .56, z - .22), (.62, .05, .70), "shade", .03, None), ((x, .55, z + .28), (.50, .05, .46), "shade", .03, None)] + [((x + s * .11, .52, z + .30), (.08, .04, .10), "white", .01, None) for s in (-1, 1)] + sign("LOST", x, .55, z + .76, .062, "red")
    # --- the court room
    X = COURTROOM
    p += room(X, "oak", "roof_red") + [((X + s * 2.9, .1, 3.2), (.5, .5, 6.4), "white", .08, None) for s in (-1, 1)] + [((X + .1, -.75, 1.15), (2.6, 1.0, 2.3), "spruce", .05, None), ((X + .1, -.8, 2.34), (2.8, 1.2, .14), "oak", .03, None), ((X + .1, -1.28, 1.2), (1.6, .06, 1.4), "oak", .04, None), ((X + .1, -1.33, 1.2), (.6, .06, .6), "gold", .12, None)]
    p += [((X + 1.75, -2.9, .45), (1.3, .5, .90), "oak", .03, None), ((X + 1.75, -2.9, .93), (1.4, .6, .08), "spruce", .02, None)]
    # --- the cafe
    X = CAFE
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 7.0, 3, 0) + lamp(X + 4.6, 3.6)
    p += [((X + 1.15, -1.6, .50), (.12, .12, 1.0), "metalb", .02, None), ((X + 1.15, -1.6, 1.02), (1.1, .9, .08), "white", .03, None), ((X + 1.15, -1.6, .05), (.7, .7, .10), "metalb", .03, None), ((X + 1.15, -1.6, 1.20), (.10, .10, .28), "red", .02, None), ((X + 1.15, -1.6, 1.38), (.06, .06, .08), "spark", .01, None)]
    p += [((X + 1.15, 1.2, 1.9), (.10, .10, 3.8), "oak", .02, None)] + [((X + 1.15, 1.2, 3.9 + k * .16), (w, w, .17), ("red", "white")[k % 2], .04, None) for k, w in enumerate((3.4, 2.6, 1.8, .8))]
    p += [((X - 1.0 + q * .42, -2.15 + (abs(q) % 2) * .1, .42), (.50, .50, .84), "leaves", .06, None) for q in (-2, -1, 0, 1, 2)] + [((X - 1.0 + q * .42, -2.2, .90), (.10, .10, .10), "petalr", .02, None) for q in (-1.6, .1, 1.5)]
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
    for e, late in zip(range(4), ((1, .50, .22), (.98, .40, .30), (.52, .28, .50), (.16, .14, .42))):       # one sunset
        for a in range(3):
            day = cr.elements[e].color[a]
            keys(nt, f'nodes["{ramp.name}"].color_ramp.elements[{e}].color', a, [(0, day, "CONSTANT"), (576, day, "LINEAR"), (612, late[a], "CONSTANT"), (672, day, "CONSTANT")])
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
    for a, (day, late) in enumerate(((1, 1), (.91, .62), (.76, .34))):                      # it gets late once
        keys(d, "color", a, [(0, day, "CONSTANT"), (576, day, "LINEAR"), (610, late, "CONSTANT"), (672, day, "CONSTANT")])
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
SHADE = dict(skin="2c2b3f", nose="222134", hair="1b1a28", brow="b9b4e6", eye="14131c", top="26253a", trim="1b1a28", legs="222134", shoe="1b1a28", pocket=1, quiff=1, hood=1, beard=1)      # his shadow, who has had enough
AWAY = dict(x=0, y=25, z=-60, big=1)                        # under the ground, where nobody can see
FROZEN = []                                                  # nobody freezes in this one


def frozen(f):
    return any(a <= f <= b for a, b in FROZEN)


def cast_and_animate():
    c = {n: Actor("Minecraft_Rig" + ("" if n == "milo" else "_" + n), look, (0, 25, -60), 0, size) for n, look, size in
         (("milo", MILO, 1), ("jax", JAX, 1), ("grandma", GRANDMA, .88), ("boss", BOSS, 1.04), ("girl", GIRL, .95), ("shade", SHADE, 1), ("shade2", SHADE, 1), ("shade3", SHADE, 1))}
    look = dict(MILO, top="4f86c2", trim="4f86c2", hair="a5672f", brow="a5672f", hood=0, pocket=0, beard=0, frames=None, quiff=1, legs="6b5a48", shoe="2a2622")
    c["dave"] = Actor("Minecraft_Rig_Dave", look, (0, 25, -60), 0, .99)
    c["judge"] = Actor("Minecraft_Rig_Judge", dict(BOSS, hair="efeae0", brow="cfc9bd", top="23222c", trim="efeae0", legs="1b1a22", tie=None, long=1), (0, 25, -60), 0, 1.04)
    milo, jax, grandma, boss, girl, dave, judge, shade, shade2, shade3 = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave", "judge", "shade", "shade2", "shade3"))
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
    # 1 | 0-42 | "In this town, my shadow quit."
    X = STREET
    M = X - 1.0
    cut(0, milo, shade)
    place(milo, 0, M, -3.0, yaw=10, turn=20, lean=-10, **scared, **hands_up)
    place(shade, 0, X + 1.75, 2.2, 0, -8, big=2.9, pitch=-16, armL=72, armR=72, outL=0, outR=0, eyes=.9, brow=.2, angry=16, mouth=1.1, mouthw=1.8, turn=-14, nod=4)
    shade.to(1, 6, pitch=0)
    wave(shade, 7, 23, "mouth", .3, 1.3, 4)
    shade.to(23, 26, armL=82, armR=82, lean=12, nod=10)                                    # read the sign
    shade.to(33, 41, "QUAD", turn=34, yaw=24, lean=0, mouth=.2, mouthw=1.4)
    milo.to(26, 29, z=.18)
    milo.to(29, 33, "QUAD", z=0)
    # 2 | 42-108 | "He got tired of following me, so he decided to be me instead."
    cut(42, milo, shade)
    place(milo, 42, M, -3.0, yaw=8, turn=0, legL=18, legR=-18, armL=-22, armR=22, eyes=.9, brow=.8, mouth=.5, mouthw=1.7)
    place(shade, 42, X + .75, -1.9, 0, 8, big=1.25, legL=18, legR=-18, armL=-22, armR=22, eyes=.45, brow=-.4, mouth=.2, mouthw=1.6, nod=10, tilt=8)
    for a in (milo, shade):                                                                  # left, right, left, right
        for i, f in enumerate(range(44, 68, 6)):
            q = 1 if i % 2 else -1
            a.to(f, f + 6, "SINE", legL=18 * q, legR=-18 * q, armL=-22 * q, armR=22 * q)
    shade.to(69, 72, legL=0, legR=0, armL=8, armR=8, tilt=0, nod=0, eyes=.7, angry=14)
    shade.to(76, 80, armL=128, armR=128, outL=-34, outR=-34, lean=-6)
    shade.to(84, 88, armL=8, armR=70, outL=46, outR=26, lean=-8, eyes=.8, brow=.8, angry=0, mouth=.9, mouthw=2.0, tilt=-8)
    milo.to(69, 72, legL=0, legR=0, armL=8, armR=8, turn=32, brow=1.0)
    milo.to(84, 88, lean=-10, **scared, **hands_up)
    milo.to(98, 102, **{**calm, **flat})
    # 3 | 108-180 | "By nine he had my job, because he actually showed up on time."
    X = OFFICE
    cut(108, milo, shade)
    place(shade, 108, X + 1.25, -1.35, .10, -6, big=1.25, armL=72, armR=72, outL=-12, outR=-12, eyes=.8, brow=.4, mouth=.4, mouthw=1.8, nod=14)
    for ch, a, b in (("armL", 60, 84), ("armR", 84, 60)):
        wave(shade, 109, 178, ch, a, b, 3)
    place(milo, 108, X - 3.6, -3.0, 0, 60, turn=0, armR=60, eyes=1.2, brow=1.0, mouth=.9, mouthw=1.4)
    milo.walk(110, 134, X - 1.05, -3.0, step=5)
    milo.to(136, 140, yaw=10, turn=28, side=0, armR=62, armL=8, lean=0, legL=0, legR=0, eyes=1.8, brow=1.7, mouth=.4, mouthw=1.0)
    milo.to(152, 156, turn=-24, nod=-22)                                                       # the clock ...
    milo.to(164, 168, turn=0, nod=0, armR=30, **flat)
    shade.to(162, 166, turn=-26, nod=4, eyes=.6, mouthw=2.0)
    # 4 | 180-246 | "And my boss loves him, because he doesn't microwave fish."
    X = BREAK
    cut(180, milo, boss, shade)
    place(shade, 180, X + 1.70, -2.0, 0, -8, big=1.15, armR=20, armL=84, outL=-6, eyes=.7, brow=.6, mouth=.9, mouthw=2.0, turn=-6)
    place(boss, 180, X + .55, -1.9, 0, 6, turn=24, armL=88, outL=36, eyes=.7, brow=1.0, mouth=1.0, mouthw=2.0)
    wave(boss, 182, 212, "armL", 76, 98, 5)
    place(milo, 180, X - 1.05, -3.0, 0, 10, turn=26, armR=86, armL=86, outL=-14, outR=-14, eyes=1.0, brow=1.1, mouth=.4, mouthw=1.3)
    boss.to(217, 221, turn=-34, armL=20, outL=5, armR=126, outR=-30, eyes=1.3, brow=.1, angry=14, mouth=.4, mouthw=1.0)
    shade.to(217, 221, turn=-26, eyes=.5)
    milo.to(222, 226, turn=0, nod=0, **flat)
    milo.to(236, 240, eyes=1.0, look=1.0)
    # 5 | 246-318 | "Then Grandma put his picture on her fridge, right on top of mine."
    X = FRIDGE
    cut(246, grandma, milo)
    place(grandma, 246, X - .02, -2.6, 0, 24, turn=22, armL=110, outL=16, eyes=.8, brow=1.0, mouth=.9, mouthw=2.0)
    place(milo, 246, X - 1.12, -3.0, 0, 10, turn=26, eyes=1.0, brow=1.0, mouth=.7, mouthw=1.9)
    grandma.to(262, 268, armL=40)
    grandma.to(286, 289, "QUART", armL=132, lean=10)
    grandma.to(296, 300, lean=0, armL=20, armR=20, turn=-10, eyes=.8)
    milo.to(290, 293, lean=-10, **scared, **hands_up)
    milo.to(304, 308, **{**calm, **flat})
    # 6 | 318-384 | "So I went to buy a new shadow, but all they had was a duck."
    X = SHOP
    cut(318, milo)
    place(milo, 318, X - 1.0, -3.0, 0, 10, turn=24, armL=96, outL=0, eyes=.9, brow=1.1, mouth=.8, mouthw=1.9)
    milo.to(334, 338, armL=60, armR=60, outL=26, outR=26)
    milo.to(350, 354, nod=16, armL=20, armR=20, outL=12, outR=12, eyes=1.6, brow=1.5, mouth=.3, mouthw=1.0)
    milo.to(366, 370, **{**calm, **flat})
    # 7 | 384-456 | "I chased him with a flashlight, but that just made three of him."
    X = UNDER
    cut(384, milo, shade)
    place(milo, 384, X - 1.0, -3.0, 0, 14, turn=16, armL=90, outL=-8, eyes=.8, brow=.4, angry=12, mouth=1.0, mouthw=1.9)
    milo.shake(386, 412, "side", 3)
    place(shade, 384, X + 1.2, -.9, 0, -8, big=1.3, turn=-20, eyes=1.5, brow=1.4, mouth=.8, mouthw=1.0, armL=50, armR=50, outL=30, outR=30)
    for i, f in enumerate(range(386, 416, 5)):
        shade.to(f, f + 5, "SINE", x=X + 1.2 + (.45 if i % 2 else -.45), tilt=8 if i % 2 else -8, legL=24 if i % 2 else -24, legR=-24 if i % 2 else 24)
    for a, dx, y in ((shade, 1.2, -1.3), (shade2, .25, .5), (shade3, 2.45, .3)):
        place(a, 422, X + dx, y, 0, -6, big=1.2, turn=-8, eyes=.7, brow=.7, mouth=1.0, mouthw=2.0, armL=30, armR=30, outL=20, outR=20)
        for i, f in enumerate(range(424, 452, 5)):                                             # a dance they clearly practised
            q = 1 if i % 2 else -1
            a.to(f, f + 5, "SINE", armL=70 + 50 * q, armR=70 - 50 * q, side=9 * q, legL=16 * q, legR=-16 * q, z=.12 if i % 2 else 0)
    milo.to(422, 426, lean=-10, turn=26, side=0, **{**scared, "armL": 70, "armR": 128, "outR": -42, "angry": 0})
    milo.to(442, 446, **{**calm, **flat})
    # 8 | 456-528 | "So I waited until noon, because that's when shadows get tiny."
    X = PARK
    cut(456, milo, shade)
    place(milo, 456, X - 1.0, -3.0, 0, 12, turn=-16, nod=-24, armL=60, armR=60, outL=-42, outR=-42, eyes=.9, brow=.4, mouth=.2, mouthw=1.6)
    place(shade, 456, X + 1.35, -2.0, 0, -8, big=1.9, eyes=.8, brow=.2, angry=10, mouth=.3, mouthw=1.8, turn=-16, nod=10, armL=30, armR=30, outL=30, outR=30)
    milo.to(478, 482, turn=24, nod=0, eyes=.6, brow=.6, angry=8, mouth=.7, mouthw=2.0)                      # a plan
    for f, b in ((492, 1.35), (500, .85), (508, .42)):
        shade.to(f, f + 5, big=b)
    shade.to(490, 494, eyes=1.7, brow=1.6, angry=0, mouth=.8, mouthw=1.0, nod=16)
    wave(shade, 512, 526, "armL", 90, 140, 3)
    wave(shade, 512, 526, "armR", 140, 90, 3)
    milo.to(510, 514, nod=14, armL=20, armR=20, outL=16, outR=16, mouth=1.1, mouthw=2.0, eyes=.8)
    # 9 | 528-576 | "I put him in a jar, and I got my life back."
    cut(528, milo, shade)
    place(milo, 528, X - 1.0, -3.0, 0, 10, turn=22, armL=110, outL=10, eyes=.8, brow=1.0, mouth=1.1, mouthw=2.1)
    place(shade, 528, X + .95, -3.0, .80, -6, big=.42, turn=-20, angry=16, eyes=.9, brow=.2, mouth=1.1, mouthw=1.8, armL=90, armR=90, outL=8, outR=8)
    for ch, a, b in (("armL", 70, 116), ("armR", 116, 70)):
        wave(shade, 530, 576, ch, a, b, 3)
    milo.to(548, 552, turn=0, armL=128, armR=128, outL=-42, outR=-42)
    for f in (552, 561):
        milo.to(f, f + 4, z=.26)
        milo.to(f + 4, f + 8, "QUAD", z=0)
    # 10 | 576-618 | "But then the sun started going down."
    cut(576, milo, shade)
    place(milo, 576, X - 1.0, -3.0, 0, 10, turn=8, nod=-10, eyes=.9, brow=1.0, mouth=.7, mouthw=2.0, armL=20, armR=20)
    place(shade, 576, X + .95, -3.0, .80, -6, big=.42, turn=0, eyes=.6, brow=.4, angry=10, mouth=.5, mouthw=2.0, armL=20, armR=20, outL=20, outR=20)
    milo.to(586, 590, turn=26, nod=6, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
    for f, b in ((586, .46), (593, .50), (600, .55)):
        shade.to(f, f + 4, big=b)
    shade.to(607, 612, "QUART", big=1.7, z=.72, armL=128, armR=128, outL=-20, outR=-20, mouth=1.2)
    milo.to(607, 610, lean=-14, **scared, **hands_up)
    # 11 | 618-672 | "Now he's forty feet tall, and he's my boss."
    X = DOWNTOWN
    cut(618, milo, shade)
    place(milo, 618, X - 1.0, -3.0, 0, 8, turn=26, nod=-24, lean=-8, armL=20, armR=20, **scared)
    place(shade, 618, X + 2.6, 15, 0, -8, big=5.6, turn=-6, nod=12, armR=20, armL=74, outL=26, outR=24, eyes=.6, brow=.2, angry=12, mouth=.4, mouthw=2.0)
    shade.to(620, 632, "SINE", legR=36)
    shade.to(632, 636, "QUAD", legR=0)
    shade.to(642, 648, armR=94, outR=-4, nod=16, mouth=1.0)                                     # you there
    milo.to(636, 638, z=.22)
    milo.to(638, 642, "QUAD", z=0)
    milo.to(654, 658, **{**calm, **flat})
    # 12 | 672-744 | "So I follow him around all day. And today, I quit."
    X = STREET
    cut(672, milo, shade)
    place(shade, 672, X + 1.75, 2.2, 0, -8, big=2.9, eyes=.7, brow=.4, mouth=.5, mouthw=2.0)
    place(milo, 672, M, -3.0, yaw=-8, eyes=.5, brow=-.4, mouth=.2, mouthw=1.6, nod=8)
    for i, f in enumerate(range(674, 706, 6)):                                                  # he does it, so I do it
        q = 1 if i % 2 else -1
        for a, late in ((shade, 0), (milo, 2)):
            a.to(f + late, f + late + 6, "SINE", legL=20 * q, legR=-20 * q, armL=38 + 38 * q, armR=38 - 38 * q, tilt=7 * q)
    milo.to(711, 714, legL=0, legR=0, armL=8, armR=8, tilt=0, nod=0, turn=0, eyes=1.0, brow=.6)
    shade.to(711, 714, legL=0, legR=0, armL=8, armR=8, tilt=0)
    milo.to(720, 724, yaw=6, armL=100, armR=100, outL=-10, outR=-10, eyes=.8, brow=1.0, mouth=1.0, mouthw=2.0, lean=-4)
    shade.to(724, 728, turn=-22, nod=14, eyes=1.7, brow=1.6, mouth=.6, mouthw=1.0)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-840 | "I tried going outside without one, but a lady called me a ghost and threw salt at me."
    X = MARKET
    cut(744, milo, girl)
    place(milo, 744, X - 1.0, -3.0, 0, 8, turn=0, eyes=.8, brow=.8, mouth=.7, mouthw=2.0, armR=120, outR=-6)
    wave(milo, 746, 770, "armR", 108, 132, 4)
    place(girl, 744, X + 1.15, -2.4, 0, -16, turn=0, eyes=1.0, brow=.6, armL=30, armR=30)
    girl.to(768, 772, turn=-26, lean=-10, eyes=1.8, brow=1.7, mouth=1.3, mouthw=1.1, armR=96, outR=-10)
    milo.to(774, 778, turn=28, armR=20, outR=5, eyes=1.3, brow=1.3, mouth=.3, mouthw=1.0)
    girl.to(796, 799, lean=8, angry=10, armR=60)
    for f in (800, 808, 816, 824):
        girl.to(f, f + 3, "QUART", armR=112)
        girl.to(f + 3, f + 7, armR=66)
    milo.to(804, 807, turn=10, lean=-6, eyes=.12, brow=-.2, mouth=.9, mouthw=1.6, armL=124, armR=124, outL=-56, outR=-56)
    milo.to(828, 832, **{**calm, **flat})
    # 840-930 | "He took my desk, my coffee mug, and my parking spot, and I don't even own a car."
    X = GARAGE
    cut(840, milo, shade)
    place(shade, 840, X + 1.35, -1.6, .92, -6, big=1.15, legL=84, legR=84, armR=84, outR=0, armL=30, outL=40, eyes=.6, brow=.6, mouth=.7, mouthw=2.0, turn=-10)
    place(milo, 840, X - 1.05, -3.0, 0, 10, turn=26, armL=94, outL=0, eyes=.9, brow=.3, angry=12, mouth=.9, mouthw=1.8)
    wave(milo, 842, 886, "armL", 80, 104, 5)
    shade.to(868, 872, armR=116, outR=-16)
    shade.to(882, 886, armR=84, outR=0)
    milo.to(894, 898, armL=40, armR=40, outL=30, outR=30, angry=0, turn=0, eyes=1.4, brow=1.4, mouth=.4, mouthw=1.4)
    milo.to(914, 918, **{**calm, **flat})
    # 930-1038 | "He even uses my gym. I've paid for it for three years, and I've never been inside."
    X = GYM
    cut(930, milo, shade)
    place(shade, 930, X + 1.35, -1.7, 0, -6, big=1.25, armL=100, armR=100, outL=0, outR=0, eyes=.8, brow=.2, angry=12, mouth=.8, mouthw=1.8)
    for f in range(934, 1030, 16):
        shade.to(f, f + 5, armL=168, armR=168)
        shade.to(f + 8, f + 13, "SINE", armL=100, armR=100)
    place(milo, 930, X - 1.05, -3.0, 0, 10, turn=26, armR=70, outR=-16, eyes=1.1, brow=1.1, mouth=.4, mouthw=1.2)
    milo.to(962, 966, turn=0, brow=.7, eyes=.9)
    wave(milo, 966, 996, "mouth", .3, .9, 4)
    milo.to(1000, 1004, turn=-28, nod=-16, eyes=1.6, brow=1.5, mouth=.4)                          # oh, it is nice in here
    milo.to(1022, 1026, **{**calm, "armR": 70, "outR": -16, **flat})
    # 1038-1116 | "Then my mom called to say how proud she is, but she was calling him."
    X = LOUNGE
    cut(1038, milo, shade)
    place(shade, 1038, X + 1.3, -1.35, .30, -6, big=1.2, legL=84, legR=84, armR=20, armL=20, eyes=.6, brow=.4, mouth=.3, mouthw=1.8, turn=0)
    place(milo, 1038, X - 1.0, -3.0, 0, 10, turn=14, armL=92, outL=-14, nod=8, eyes=1.1, brow=1.4, mouth=.8, mouthw=2.1)
    milo.to(1052, 1056, eyes=.9, tilt=8)
    milo.to(1080, 1084, tilt=0, nod=0, turn=30, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
    shade.to(1080, 1084, armL=132, outL=-34, turn=8, mouth=.9, mouthw=2.0, brow=.9)
    wave(shade, 1086, 1114, "mouth", .3, 1.0, 4)
    milo.to(1100, 1104, **{**calm, **flat, "brow": 1.4})
    # 1116-1194 | "And Jax threw him a surprise party. It was my birthday."
    X = PARTY
    cut(1116, milo, jax, shade)
    place(shade, 1116, X + 1.55, -1.5, 0, -8, big=1.2, armL=30, armR=30, eyes=.7, brow=.9, mouth=1.0, mouthw=2.0, turn=-6)
    place(jax, 1116, X + .45, -.9, 0, 10, turn=18, armL=126, armR=126, outL=-42, outR=-42, eyes=.7, brow=1.0, mouth=1.3, mouthw=2.0)
    for a, d in ((jax, 0), (shade, 4)):
        for f in range(1118 + d, 1180, 12):
            a.to(f, f + 5, z=.20)
            a.to(f + 5, f + 9, "QUAD", z=0)
    shade.to(1122, 1126, armL=126, armR=126, outL=-42, outR=-42)
    place(milo, 1116, X - 1.15, -3.0, 0, 10, turn=24, eyes=1.1, brow=1.4, mouth=.9, mouthw=2.0, armL=40, armR=40, outL=26, outR=26)
    milo.to(1150, 1154, **{**calm, "turn": 26, "mouth": .3, "mouthw": 1.0, "brow": 1.7, "eyes": 1.3})
    milo.to(1172, 1176, **{**calm, **flat, "brow": 1.3})
    # 1194-1278 | "So I put up lost posters, but it's just a picture of me, colored in."
    X = WALL
    cut(1194, milo, shade)
    place(milo, 1194, X - 1.42, -2.7, 0, 16, turn=26, armL=124, outL=6, eyes=.9, brow=1.0, mouth=.7, mouthw=1.9)
    for f in (1206, 1214, 1222):
        milo.to(f, f + 3, "QUART", armL=98)
        milo.to(f + 3, f + 6, armL=126)
    place(shade, 1194, X + 4.4, -1.6, 0, -60, big=1.15, eyes=.8, brow=.6, mouth=.4, mouthw=1.8)
    shade.walk(1222, 1246, X + 1.05, -1.6, step=6)
    shade.to(1246, 1250, yaw=-6, side=0, armL=8, armR=8, legL=0, legR=0, turn=0, eyes=.7, mouth=.9, mouthw=2.0)
    milo.to(1234, 1238, armL=20, outL=5, turn=20, eyes=1.0, brow=.4, mouth=.3, mouthw=1.4)
    milo.to(1254, 1258, **{**calm, **flat})
    # 1278-1356 | "Then I took him to court, and he didn't say one word, and he still won."
    X = COURTROOM
    cut(1278, milo, shade, judge)
    place(judge, 1278, X + .1, -.35, 1.32, 0, nod=12, eyes=.7, brow=-.1, mouth=.2, mouthw=1.4)
    place(shade, 1278, X + 1.8, -2.0, .08, -8, big=1.12, eyes=.8, brow=.5, mouth=.12, mouthw=1.4)
    place(milo, 1278, X - 1.15, -3.0, 0, 14, turn=18, armL=108, outL=-6, eyes=1.0, brow=.2, angry=14, mouth=1.1, mouthw=1.9)
    wave(milo, 1280, 1306, "armL", 90, 122, 4)
    wave(milo, 1281, 1305, "mouth", .3, 1.3, 4)
    milo.to(1308, 1312, armL=20, outL=5, turn=26, angry=0, eyes=.7, brow=.6, mouth=.4, mouthw=2.0)
    judge.to(1308, 1312, turn=26)
    judge.to(1326, 1330, turn=0, armL=126, outL=0)
    judge.to(1332, 1335, "QUART", armL=66, nod=18, mouth=1.0, mouthw=1.6)
    shade.to(1338, 1342, armL=126, armR=126, outL=-42, outR=-42, mouth=1.1, mouthw=2.0, brow=1.0)
    milo.to(1337, 1340, lean=-10, **scared, **hands_up)
    # 1356-1440 | "He went on a date with my crush, and she said he's such a good listener."
    X = CAFE
    cut(1356, milo, shade, girl)
    place(girl, 1356, X + .48, -1.05, 0, 24, turn=26, eyes=.8, brow=1.0, mouth=.8, mouthw=1.8, armL=60, outL=-10)
    wave(girl, 1358, 1436, "mouth", .2, 1.0, 4)
    place(shade, 1356, X + 1.95, -1.15, 0, -26, big=1.1, turn=-22, tilt=8, eyes=.6, brow=.8, mouth=.2, mouthw=2.0, armR=60, outR=-10)
    for f in (1372, 1392, 1412):
        shade.to(f, f + 4, nod=14)
        shade.to(f + 5, f + 9, nod=0)
    place(milo, 1356, X - 1.05, -2.8, -1.0, 10, turn=26, eyes=.9, brow=.2, mouth=.2, mouthw=1.2)
    milo.to(1360, 1366, z=-.12)
    milo.to(1392, 1396, eyes=1.6, brow=1.5, mouth=.6, mouthw=1.0)
    milo.to(1420, 1424, **{**calm, **flat})
    for a in everyone:
        a.bake()
    keys(milo.body, "visible_shadow", 0, [(0, 1, "CONSTANT"), (8, 0, "CONSTANT"), (528, 1, "CONSTANT"), (607, 0, "CONSTANT")])      # look at the ground under him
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
        "Y": ("101", "101", "111", "010", "010"), "9": ("111", "101", "111", "001", "001"), " ": ("000",) * 5}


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
    milo, shade, shade2, shade3 = (cast[n] for n in ("milo", "shade", "shade2", "shade3"))
    # what he wears once he is me: white glasses, and a tie from his first day at work
    specs = lambda who, *sp: hold(build_boxes("Specs", [((s * .1125 + d, .225 + e, .272), (w, h, .03), "white", .006, None) for s in (-1, 1) for d, e, w, h in ((0, .085, .21, .032), (0, -.085, .21, .032), (.09, 0, .032, .18), (-.09, 0, .032, .18))]), who, "Head", (0, 0, 0), (0, 0, 0), *sp)
    tie = lambda who, *sp: hold(build_boxes("Tie", [((0, .60, .135), (.12, .08, .05), "red", .01, None), ((0, .40, .135), (.13, .32, .035), "red", .015, None), ((0, .44, .145), (.135, .04, .03), "yellow", .003, None), ((0, .34, .145), (.135, .04, .03), "yellow", .003, None)]), who, "Torso", (0, 0, 0), (0, 0, 0), *sp)
    specs(shade, (82, SHORT + 1), (SHORT + 1, END))
    tie(shade, (108, 246), (618, SHORT), (840, 930), (1278, 1356))
    for a in (shade2, shade3):
        specs(a, 422, 456)
    quit_ = lambda who, *sp: hold(build_boxes("Quit_sign", held([((0, -.72, .40), (1.06, .03, .46), "white", .01, None)] + sign("I QUIT", 0, -.74, .40, .036, "red"))), who, "Torso", (0, 0, 0), (0, 0, 0), *sp)
    # 1: he quits (keep an eye on the sign)
    X = STREET
    quit_(shade, 0, 42)
    flat_ = build_boxes("Torn", [((0, .45, 0), (.46, .90, .02), "shade2", .005, None), ((0, 1.20, 0), (.90, .60, .02), "shade2", .005, None), ((0, 1.75, 0), (.46, .46, .02), "shade2", .005, None)])        # what is left on the ground
    flat_.location, flat_.rotation_euler = (X - .9, -2.9, .03), (0, 0, -.9)
    grow(flat_, [(0, 1, L), (7, .02, C)])
    show(flat_, 0, 8)
    dust(0, (X + 1.6, 1.0, .2), 22, 3.2, .26, "shade", 1)
    dust(25, (X + 1.6, .4, 2.4), 12, 2.6, .20, "white", 2)
    # 2: and becomes me
    dust(82, (X + .75, -2.4, 2.1), 14, 1.3, .11, "white", 3)
    # 3: nine o'clock
    X = OFFICE
    lap = build_boxes("Laptop", [((0, 0, .03), (.80, .50, .05), "metalb", .02, None), ((0, -.24, .27), (.80, .05, .50), "metalb", .02, None), ((0, -.27, .28), (.16, .02, .16), "white", .03, None)])
    lap.location = (X + 1.15, -2.35, 1.09)
    show(lap, 108, 180)
    for k, (x, h) in enumerate(((.18, 1.0), (2.30, 1.5))):                                     # work, done
        st = build_boxes("Papers", [((math.sin(j * 9.1) * .02, math.cos(j * 5.3) * .02, .04 + j * .08), (.46, .40, .07), ("white", "steam")[j % 2], .005, None) for j in range(round(h * 11))])
        st.location = (X + x, -2.35, 1.09)
        keys(st, "scale", 2, [(108, .12, L), (172, 1, C)])
        show(st, 108, 180)
    drops("white", 26, 110, 2, (X + 1.2, -2.2, 1.6), (X + 1.6, -2.4, 1.6), (.28, .20, .02), (1.1, .1, .4), 1.1, 2, 12, 108, 180)
    hold(build_boxes("Coffee", [((0, 0, .10), (.17, .17, .26), "white", .02, None), ((0, 0, .10), (.18, .18, .10), "beard", .01, None), ((0, 0, .25), (.19, .19, .04), "beard", .01, None)]), milo, "Arm.R", (0, -.70, .10), (math.radians(80), 0, 0), 108, 180)
    # 4: fish
    X = BREAK
    fish = [((0, 0, .02), (.62, .34, .04), "white", .02, None), ((0, 0, .13), (.38, .15, .16), "bluebill", .05, None), ((.25, 0, .13), (.10, .06, .24), "bluebill", .02, None), ((-.14, -.075, .16), (.05, .02, .05), "white", .005, None)]
    f_ = build_boxes("Fish", fish)
    f_.location = (X - 1.0, -3.42, 1.12)
    show(f_, 180, 246)
    r = random.Random(6)
    for k, f in enumerate(range(170, 240, 5)):                                                  # you can see the smell
        o = build_boxes("Drop_smell", [((0, 0, 0), (.13, .13, .13), "lime", .03, None)])
        x = X - 1.0 + r.uniform(-.28, .28)
        keyvec(o, "location", [(f, (x, -3.42, 1.35), L), (f + 14, (x + .16 * (-1) ** k, -3.42, 1.95), L), (f + 28, (x - .10 * (-1) ** k, -3.40, 2.6), C)])
        grow(o, [(f, .4, L), (f + 28, 1.5, C)])
        show(o, max(180, f), min(246, f + 28))
    hold(build_boxes("Trophy", [((0, 0, .06), (.22, .22, .12), "shadow", .02, None), ((0, 0, .20), (.08, .08, .20), "gold", .02, None), ((0, 0, .42), (.32, .26, .30), "gold", .06, None)] + [((s * .20, 0, .44), (.10, .06, .18), "gold", .02, None) for s in (-1, 1)]), shade, "Arm.L", (0, -.66, .10), (math.radians(84), 0, 0), 180, 246)
    hearts(182, 216, X + 1.1, -2.6, 2.3, 7)
    # 5: the fridge
    X = FRIDGE
    face = lambda a, b, hair, glass: [((0, 0, 0), (1.10, .04, 1.30), "white", .01, None), ((0, -.03, -.36), (.62, .03, .46), a, .02, None), ((0, -.04, .12), (.54, .04, .54), b, .02, None), ((0, -.06, .36), (.58, .05, .13), hair, .01, None), ((0, -.06, -.10), (.56, .05, .14), hair, .01, None)] + [((s * .13, -.07, .15), (.17, .03, .15), glass, .01, None) for s in (-1, 1)] + [((s * .13, -.09, .15), (.10, .02, .08), "white", .005, None) for s in (-1, 1)] + [((s * .42, -.05, .52), (.10, .05, .10), "red", .02, None) for s in (-1, 1)]
    me_ = build_boxes("Picture", face("carrot", "bread", "beard", "shadow"))
    me_.location = (X + 1.25, -1.42, 2.75)
    keys(me_, "rotation_euler", 1, [(246, -.06, C)])
    show(me_, 246, 318)
    his = build_boxes("Drop_picture", face("shade2", "shade", "shadow", "steam"))
    keyvec(his, "location", [(262, (X + .42, -3.35, 1.55), L), (285, (X + .42, -3.35, 1.60), "QUART"), (289, (X + 1.22, -1.55, 2.72), C)])
    keys(his, "rotation_euler", 1, [(262, .10, L), (285, .10, "QUART"), (289, .05, C)])
    grow(his, [(262, .45, L), (285, .45, "QUART"), (289, 1.08, C)])
    show(his, 262, 318)
    dust(289, (X + 1.2, -1.8, 2.7), 16, 1.6, .12, "yellow", 4)
    hearts(291, 318, X + .1, -2.8, 2.2, 7)
    # 6: a duck
    X = SHOP
    duck = [((0, .10, .38), (.62, .86, .50), "shade", .14, None), ((0, .56, .58), (.40, .24, .26), "shade", .06, None), ((0, -.26, .86), (.46, .44, .46), "shade", .12, None), ((0, -.54, .80), (.30, .22, .11), "shade2", .03, None), ((0, -.60, .72), (.24, .16, .05), "shade2", .01, None)]
    duck += [((s * .33, .12, .42), (.10, .56, .32), "shade2", .05, None) for s in (-1, 1)] + [((s * .13, -.485, .95), (.13, .03, .15), "white", .01, None) for s in (-1, 1)] + [((s * .12, -.505, .94), (.06, .02, .09), "shadow", .005, None) for s in (-1, 1)] + [((s * .16, -.06, .06), (.18, .30, .10), "shade2", .02, None) for s in (-1, 1)]
    d = build_boxes("Duck", duck)
    way = [(338 + k * 4, (X + 2.6 - 2.05 * min(1, k / 7), -.6 - 2.6 * min(1, k / 7), (0, .10)[k % 2] if k < 8 else 0), "SINE") for k in range(9)]
    keyvec(d, "location", way + [(374, (X + .55, -3.2, 0), "SINE"), (377, (X + .55, -3.2, .25), "SINE"), (381, (X + .55, -3.2, 0), C)])
    keys(d, "rotation_euler", 1, [(338 + k * 4, (-.13, .13)[k % 2] if k < 8 else 0, "SINE") for k in range(9)])
    keys(d, "rotation_euler", 2, [(338, -.7, "SINE"), (364, -.7, "SINE"), (368, -.1, C)])
    d.scale = (1.35, 1.35, 1.35)
    show(d, 338, 384)
    dust(338, (X + 2.4, -.4, .4), 14, 1.2, .16, "shade2", 5)
    # 7: the flashlight
    X = UNDER
    hold(build_boxes("Torch", [((0, 0, .14), (.12, .12, .34), "red", .03, None), ((0, 0, .36), (.19, .19, .12), "metalb", .03, None), ((0, 0, .43), (.15, .15, .03), "spark", .01, None)]), milo, "Arm.L", (0, -.68, .02), (math.radians(0), 0, 0), 384, 456)
    beam = build_boxes("Beam", [((.18 + k * .34, 0, 0), (.33, .14 + k * .13, .14 + k * .13), "beam", .005, None) for k in range(6)])
    beam.visible_shadow = False
    keyvec(beam, "location", [(384, (X - .55, -3.55, 1.26), C)])
    keys(beam, "rotation_euler", 2, [(386 + k * 5, .82 + (.16 if k % 2 else -.16), "SINE") for k in range(7)] + [(422, .82, C)])
    keys(beam, "rotation_euler", 1, [(384, -.12, C)])
    show(beam, 384, 426)
    for x, y in ((1.2, -1.6), (.25, .2), (2.45, .1)):
        dust(422, (X + x, y, 1.0), 14, 1.5, .18, "shade", 6 + int(x * 4))
    # 8 + 9 + 10: noon, the jar, and later that day
    X = PARK
    for n, h, w, pts in (("Hour", .42, .10, ((456, -1.05, "SINE"), (482, 0, C))), ("Minute", .60, .07, ((456, -12.566, "SINE"), (482, 0, C)))):
        o = build_boxes("Clock_" + n, [((0, 0, h / 2), (w, .04, h), "red" if n == "Minute" else "shadow", .01, None)])
        o.location = (X - 1.55, 2.18 if n == "Hour" else 2.12, 4.35)
        keys(o, "rotation_euler", 1, [*pts, (528, 0, C), (576, .3 if n == "Hour" else 0, "SINE"), (614, 3.3 if n == "Hour" else 25.13, C)])
        show(o, 456, 618)
    dust(482, (X - 1.55, 2.0, 4.35), 14, 1.8, .14, "yellow", 7)
    for f in (492, 500, 508):
        dust(f, (X + 1.35, -2.3, .9), 9, 1.5, .15, "shade", f)
    show(build_boxes("Stand", [((X + .95, -3.0, .30), (1.1, 1.1, .60), "stone", .04, None), ((X + .95, -3.0, .66), (1.3, 1.3, .14), "white", .03, None)]), 528, 618)
    jar = [((0, 0, .60), (1.02, 1.02, 1.16), "jar", .10, None), ((0, 0, .03), (1.0, 1.0, .06), "metal", .03, None)]
    jr = build_boxes("Jar", jar)
    jr.location = (X + .95, -3.0, .74)
    lid = build_boxes("Drop_lid", [((0, 0, 0), (1.12, 1.12, .20), "gold", .05, None), ((0, 0, .11), (.80, .80, .05), "gold", .02, None)])
    keyvec(lid, "location", [(528, (X + .95, -3.0, 2.7), "QUAD"), (535, (X + .95, -3.0, 2.0), C), (607, (X + .95, -3.0, 2.0), "QUAD"), (613, (X + 1.5, -3.0, 5.2), "QUAD"), (620, (X + 2.0, -3.0, 6), C)])
    keys(lid, "rotation_euler", 1, [(607, 0, L), (618, 5, C)])
    for o in (jr, lid):
        for a in (0, 1):
            wig = [(f, (.035, -.035)[(f // 2) % 2] if a else 0, L) for f in range(536, 576, 2)] + [(576, 0, L), (584, 0, L)] + [(f, (.06, -.06)[(f // 2) % 2] if a else 0, L) for f in range(586, 607, 2)]
            if o is jr:
                keys(o, "rotation_euler", a, wig)
    show(jr, 528, 607)
    show(lid, 528, 618)
    dust(535, (X + .95, -3.0, 2.0), 8, 1.0, .10, "gold", 8)
    for k in range(3):
        dust(607, (X + .95, -3.2, 1.0 + k * .4), 14, 2.6, .16, ("steam", "white", "glass")[k], 9 + k)
    confetti(30, 546, 576, X - .2, -2.4, 4.2, 2.0, 3)
    sun = build_boxes("Big_sun", disc(0, 0, 0, 7.0, .5, "sunset", .06))
    keyvec(sun, "location", [(576, (X + 5.5, 34, 23.5), "SINE"), (612, (X + 3.5, 34, 9.5), C)])
    sun.visible_shadow = False
    show(sun, 576, 618)
    # 11: forty feet
    X = DOWNTOWN
    hold(build_boxes("Boss_badge", held([((0, -.16, .22), (.50, .03, .20), "gold", .01, None)] + sign("BOSS", 0, -.18, .22, .028, "shadow"))), shade, "Torso", (0, 0, 0), (0, 0, 0), 618, 672)
    hold(build_boxes("Big_mug", [((0, 0, .06), (.24, .24, .30), "white", .03, None), ((.17, 0, .06), (.10, .06, .18), "white", .02, None), ((0, 0, .21), (.18, .18, .03), "beard", .01, None)]), shade, "Arm.L", (0, -.72, .10), (math.radians(84), 0, 0), 618, 672)
    dust(636, (X + 1.2, 12, .4), 26, 7.0, .8, "concrete", 10)
    dust(636, (X + .3, -1.5, .1), 12, 2.0, .14, "stone", 11)
    # 12: my turn
    quit_(milo, 720, SHORT)
    dust(721, (STREET - 1.0, -3.4, 1.2), 12, 1.4, .11, "white", 12)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, girl, shade, jax, judge = (cast[n] for n in ("milo", "girl", "shade", "jax", "judge"))
    # the salt lady
    X = MARKET
    hold(build_boxes("Salt", [((0, 0, .06), (.20, .20, .34), "white", .04, None), ((0, 0, .26), (.18, .18, .08), "metal", .02, None), ((0, .102, .06), (.10, .01, .14), "kidtop", .003, None)]), girl, "Arm.R", (0, -.70, .06), (math.radians(20), 0, 0), 768, 840)
    for f in (802, 810, 818, 826):
        drops("white", 16, f, 0, (X + .75, -2.9, 1.7), (X - .9, -3.4, 1.4), (.07, .07, .07), (.5, .2, .5), .5, f, 8, 744, 840)
        dust(f + 8, (X - .9, -3.5, 1.5), 7, .9, .08, "white", f)
    # his car
    X = GARAGE
    car = build_boxes("His_car", car_boxes("red") + sign("MILO", 0, -1.80, .60, .045, "white") + [((0, -1.77, .60), (1.0, .03, .30), "shadow", .01, None)])
    car.location = (X + 1.45, -.6, 0)
    car.scale = (1.12, 1.12, 1.12)
    keys(car, "rotation_euler", 2, [(840, -.10, C)])
    show(car, 840, 930)
    hold(build_boxes("Mug", [((0, 0, .06), (.22, .22, .28), "carrot", .03, None), ((.16, 0, .06), (.10, .06, .16), "carrot", .02, None), ((0, 0, .20), (.16, .16, .03), "beard", .01, None)]), shade, "Arm.R", (0, -.70, .10), (math.radians(80), 0, 0), 840, 930)
    # three years
    X = GYM
    hold(build_boxes("Barbell", held([((0, 0, 0), (2.3, .06, .06), "metal", .01, None)] + [((s * (.72 + k * .13), 0, 0), (.11, w, w), m, .05, None) for s in (-1, 1) for k, (w, m) in enumerate(((.66, "shadow"), (.56, "red"), (.40, "yellow")))])), shade, "Arm.L", (-.34, -.62, .08), (0, 0, 0), 930, 1038)
    hold(build_boxes("Donut", [((dx * .10, 0, .06 + dz * .10), (.105, .10, .105), "petalr", .03, None) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz]), milo, "Arm.R", (0, -.72, .06), (math.radians(80), 0, 0), 930, 1038)
    for k, f in enumerate(range(936, 1036, 9)):
        drops("screen", 2, f, 2, (X + 1.35, -2.0, 2.2), (X + (.4, 2.4)[k % 2], -2.4, .1), (.07, .07, .10), (.3, .3, 0), .3, k, 14, 930, 1038)
    # mom
    X = LOUNGE
    phone = [((0, 0, .10), (.22, .06, .40), "shadow", .03, None), ((0, -.035, .10), (.18, .02, .32), "screen", .01, None)]
    hold(build_boxes("Phone", phone), milo, "Arm.L", (0, -.70, .08), (math.radians(80), 0, 0), 1038, 1116)
    hold(build_boxes("Phone2", phone), shade, "Arm.L", (0, -.70, .08), (math.radians(80), 0, 0), 1080, 1116)
    hearts(1040, 1078, X - .5, -3.4, 1.7, 8)
    hearts(1084, 1116, X + 1.7, -2.2, 2.4, 6)
    # surprise
    X = PARTY
    hat = lambda who, col, *sp: hold(build_boxes("Party_hat", [((0, .50 + k * .09, 0), (.34 - k * .09, .10, .34 - k * .09), col if k % 2 else "white", .02, None) for k in range(4)] + [((0, .88, 0), (.10, .10, .10), "yellow", .03, None)]), who, "Head", (0, .02, 0), (0, 0, 0), *sp)
    hat(shade, "red", 1116, 1194)
    hat(jax, "kidtop", 1116, 1194)
    hat(milo, "lime", 1116, 1194)
    confetti(70, 1112, 1190, X + .8, -1.8, 4.6, 2.6, 5)
    # posters
    X = WALL
    dust(1246, (X + 1.05, -1.8, .1), 8, 1.0, .12, "shade", 13)
    ham = build_boxes("Hammer", [((0, 0, .16), (.07, .07, .46), "oak", .01, None), ((0, 0, .42), (.28, .13, .14), "metalb", .03, None)])
    hold(ham, milo, "Arm.L", (0, -.68, .04), (math.radians(0), 0, 0), 1194, 1234)
    # the verdict
    X = COURTROOM
    hold(build_boxes("Gavel", [((0, 0, .16), (.07, .07, .44), "oak", .01, None), ((0, 0, .42), (.36, .18, .18), "spruce", .04, None)]), judge, "Arm.L", (0, -.68, .04), (0, 0, 0), 1318, 1356)
    dust(1335, (X + .55, -1.4, 2.5), 10, 1.0, .10, "yellow", 14)
    confetti(44, 1336, 1356, X + 1.4, -2.2, 4.2, 1.4, 6)
    page = build_boxes("Evidence", [((0, 0, 0), (.44, .03, .58), "white", .01, None)] + [((0, -.02, .18 - k * .09), (.32, .01, .03), "shadow", .002, None) for k in range(5)])
    hold(page, milo, "Arm.L", (0, -.72, .22), (math.radians(90), 0, 0), 1278, 1308)
    # such a good listener
    X = CAFE
    hearts(1360, 1440, X + 1.15, -1.9, 2.0, 9)
    for o in bpy.data.objects:                                                               # and what he carries has none either
        if any(k.type == "COPY_TRANSFORMS" and k.target == milo.rig for k in o.constraints):
            o.visible_shadow = False


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (STREET, OFFICE, BREAK, FRIDGE, SHOP, UNDER, PARK, DOWNTOWN, MARKET, GARAGE, GYM, LOUNGE, PARTY, WALL, COURTROOM, CAFE)]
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
    S(0, STREET, -8.7, 1.9, .3, -2.4, 2.60, fs=10, shake=((0, 9, .20), (24, 31, .14))),
    S(42, STREET, -8.3, 2.0, .3, -2.4, 2.10, fs=10, shake=((82, 88, .10),)),
    S(108, OFFICE, -8.3, 2.1, .4, -2.4, 2.15, fs=10, who=("milo@136-180",)),
    S(180, BREAK, -8.3, 2.0, .4, -2.4, 2.10, fs=10),
    S(246, FRIDGE, -8.3, 2.1, .3, -2.4, 2.25, fs=10, who=("milo@246-318", "grandma"), shake=((289, 296, .14),)),
    S(318, SHOP, -8.4, 2.0, .4, -2.4, 2.20, fs=10),
    S(384, UNDER, -8.4, 2.0, .4, -2.4, 2.20, fs=10, shake=((422, 430, .16),)),
    S(456, PARK, -8.6, 2.0, .3, -2.4, 2.40, fs=10, shake=((482, 488, .08),)),
    S(528, PARK, -8.0, 2.0, .3, -2.4, 2.05, fs=10),
    S(576, PARK, -8.4, 1.9, .3, -2.4, 2.35, fs=10, shake=((607, 618, .22),)),
    S(618, DOWNTOWN, -8.4, 1.7, .3, -2.4, 2.75, fs=14, shake=((636, 646, .24),)),
    S(672, STREET, -8.4, 1.9, -.3, -2.4, 2.60, fs=10),
    # the extra scenes of the TikTok version
    S(744, MARKET, -8.4, 2.0, .4, -2.4, 2.15, fs=10),
    S(840, GARAGE, -8.4, 2.0, .4, -2.4, 2.15, fs=10),
    S(930, GYM, -8.4, 2.0, .4, -2.4, 2.25, fs=10),
    S(1038, LOUNGE, -8.3, 2.0, .4, -2.4, 2.10, fs=10),
    S(1116, PARTY, -8.4, 2.0, .4, -2.4, 2.20, fs=10),
    S(1194, WALL, -8.6, 2.0, .4, -2.4, 2.30, fs=10, dx=-.25),
    S(1278, COURTROOM, -8.5, 2.1, .4, -2.4, 2.30, fs=10, shake=((1335, 1341, .12),)),
    S(1356, CAFE, -8.3, 2.0, .4, -2.4, 2.10, fs=10),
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
    mp4_settings(sc, out / "in_this_town_shadow_quit.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_shadow_quit_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_shadow_quit.blend"))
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
