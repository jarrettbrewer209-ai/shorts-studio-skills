"""In This Town: "A baby controls the weather" (1080x1920, 24 fps, Blender 4.2 LTS, Cycles, fourteen places in one city).

One script, two videos: 31 s for YouTube Shorts and 60 s for TikTok (the same story with seven more scenes).
No assets: every texture, block, character and light is generated here.

RENDER TO MP4 (needs only Blender)
    blender -b -P in_this_town_baby_weather.py -- --version tiktok --out renders
    blender -b -P in_this_town_baby_weather.py -- --version shorts --out renders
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
    00.00-02.30  In this town, a baby controls the weather.
    02.55-04.80  And he just missed his nap.
    05.05-08.80  * Bath day is a flood. We all own boats.
    09.05-12.80  * He thinks the bus is a toy. I was ON the bus.
    13.05-15.55  He sneezed once. Dave lives in Canada now.
    15.80-19.55  * My boss tried to schedule the rain. He ate the calendar.
    19.80-22.30  He had spaghetti for lunch. So did everybody.
    22.55-25.30  Jax told him no. Once.
    25.55-29.55  * On diaper day, we evacuate.
    29.80-32.05  The weather guy just says, "Good luck."
    32.30-36.30  * He got a spinning top for his birthday. We got a tornado.
    36.55-40.55  * He dropped his ice cream. So now it's winter.
    40.80-44.80  * The mayor made crying illegal. So he cried.
    45.05-47.55  So I tried peekaboo.
    47.80-49.80  Best weather of my life.
    50.05-52.05  Then Grandma got him to sleep.
    52.30-54.30  Nobody. Breathe.
    54.55-57.05  Then Dave came back from Canada. With a drum.
    57.30-59.80  And one eye... opened.

VOICEOVER, SHORTS
    00.00-02.30  In this town, a baby controls the weather.
    02.55-04.80  And he just missed his nap.
    05.05-07.55  He sneezed once. Dave lives in Canada now.
    07.80-10.30  He had spaghetti for lunch. So did everybody.
    10.55-13.30  Jax told him no. Once.
    13.55-15.80  The weather guy just says, "Good luck."
    16.05-18.55  So I tried peekaboo.
    18.80-20.80  Best weather of my life.
    21.05-23.05  Then Grandma got him to sleep.
    23.30-25.30  Nobody. Breathe.
    25.55-28.05  Then Dave came back from Canada. With a drum.
    28.30-30.80  And one eye... opened.
  The breath he takes in the last frame is the scream in the first one.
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
    p = argparse.ArgumentParser(prog="in_this_town_baby_weather.py", description="Build and render the short.")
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
    for name, c in (("babys", "f3c9a5"), ("babyd", "dda47c"), ("suit", "9fd6c9"), ("stormy", "78819a"), ("stormd", "59617a"), ("sauce", "c63a22"), ("noodle", "f0d58a"), ("fog", "a9c04a"), ("meat", "7c4527"), ("litblue", "1456ff"), ("screen", "5cc8f2"), ("screenred", "ff5648"), ("screenoff", "10131c"), ("lime", "4fd46c"), ("spark", "ffe04a"), ("fur", "d9964a"), ("blush", "f4949c"), ("snail", "c9b36a"), ("scoop", "f39ab8"), ("star", "fff6d8"), ("kidtop", "6ec3e8"), ("gold", "ffc62e"), ("navy", "2c3346"), ("black", "14161c"), ("shadow", "07080c"), ("white", "ffffff"),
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
PLAZA, ROOF, MARKET, FIELD, STUDIO, PLAY, LAKE = 200, 320, 440, 560, 680, 800, 920
CANAL, AVENUE, OFFICE, GATE, HILL, ICE, STEPS = 1040, 1160, 1280, 1400, 1520, 1640, 1760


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
    ob.location = (PLAZA - 5, 34, 0)
    for x, y, z in ((ROOF + 4, 30, -10), (MARKET - 3, 30, 0), (FIELD + 6, 38, 0), (PLAY - 6, 34, 0), (LAKE + 4, 60, 0), (CANAL + 6, 30, 0), (AVENUE - 5, 30, 0), (GATE + 6, 40, 0), (HILL - 4, 44, 0), (ICE + 5, 36, 0), (STEPS - 5, 34, 0)):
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


def build_sets():
    r = random.Random(4)
    p = []
    # --- the plaza where he sits
    X = PLAZA
    p += [((X, 8, -.1), (120, 60, .2), "tile", .01, None)] + shops(X, 11.5, 3, 1) + lamp(X - 2.6, .6) + lamp(X + 6.0, 7.5)
    p += [((X - 3.0, 3.6, .30), (1.5, 1.5, .6), "stone", .06, None), ((X - 3.0, 3.6, .62), (1.3, 1.3, .1), "path", .02, None)]
    tree(p, X - 3.0, 3.6, r, "leaves_pink", 1.0)
    # --- a rooftop
    X = ROOF
    p += [((X, -1.5, -.1), (9.5, 9, .2), "concrete", .02, None), ((X, 3.0, .45), (9.5, .4, .9), "brickred", .04, None), ((X, 3.0, .95), (9.7, .6, .14), "stone", .03, None)] + [((X + s * 4.6, -1.5, .45), (.4, 9, .9), "brickred", .04, None) for s in (-1, 1)]
    p += [((X - 2.6, 1.5, .6), (1.5, 1.2, 1.2), "metal", .05, None)] + [((X - 2.6, .86, .3 + k * .2), (1.2, .06, .08), "metalb", .01, None) for k in range(5)]
    # --- the market
    X = MARKET
    p += [((X, 5, -.1), (120, 60, .2), "path", .01, None)] + shops(X, 5.2, 3, 3)
    for x, a, m, q in ((-2.3, "red", "carrot", "lime"), (1.9, "kidtop", "petal", "red")):
        p += [((X + x, .4, .55), (2.6, 1.0, 1.1), "oak", .04, None)] + awning(X + x, .2, 2.95, 3.0, a, "white", 8, 1.6) + [((X + x + s * 1.35, .5, 1.45), (.12, .12, 2.9), "oak", .02, None) for s in (-1, 1)]
        p += [((X + x - 1.0 + i * .34, .10 + j * .32, 1.22 + .05 * (i % 2)), (.28, .28, .26), m if i < 4 else q, .09, None) for i in range(7) for j in range(3)]
    # --- a ball field
    X = FIELD
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None)] + flowers(X, r, 70, -7, 7, 1.5, 9) + [((X, 5.2, .02), (30, .16, .04), "white", .005, None)]
    p += [((X + x, 5.4, 1.3), (.14, .14, 2.6), "white", .03, None) for x in (-4.2, -.6)] + [((X - 2.4, 5.4, 2.6), (3.74, .14, .14), "white", .03, None)] + [((X - 4.2 + k * .4, 5.6, 1.3), (.03, .03, 2.6), "wool2", .002, None) for k in range(1, 9)] + [((X - 2.4, 5.6, .3 + k * .38), (3.6, .03, .03), "wool2", .002, None) for k in range(6)]
    tree(p, X - 7, 9, r, "leaves", 1.2)
    tree(p, X + 5.6, 9, r, "leaves", 1.2)
    # --- the weather studio
    X = STUDIO
    p += [((X, -5, -.1), (14, 11, .2), "roof_blue", .01, None), ((X, .6, 4), (14, .4, 8), "navy", .01, None), ((X + .55, .32, 2.6), (3.9, .12, 3.7), "metalb", .05, None), ((X + .55, .24, 2.6), (3.6, .10, 3.4), "bluebill", .02, None)]
    for x, z, w, h in ((.2, 3.1, 1.6, 1.0), (.8, 2.6, 1.8, 1.0), (.2, 2.0, 1.1, .9), (1.4, 3.3, .8, .7), (1.5, 1.9, .7, .6)):
        p += [((X + x, .18, z), (w, .08, h), "lime" if w > 1 else "jaxgreen", .03, None)]
    for x, z in ((-.3, 3.45), (1.05, 2.95), (.15, 2.15), (1.75, 1.95), (1.75, 3.75)):
        p += [((X + x, .06, z), (.52, .08, .46), "babys", .05, None), ((X + x, .04, z + .27), (.10, .08, .14), "beard", .02, None), ((X + x, .0, z - .10), (.26, .05, .16), "shadow", .02, None)] + [((X + x + s * .13, .0, z + .06), (.13, .05, .05), "shadow", .005, None) for s in (-1, 1)] + [((X + x + s * .17, -.01, z - .08), (.07, .05, .20), "screen", .01, None) for s in (-1, 1)]
    p += [((X + s * 3.0, -.6, 6.0), (.8, .8, .7), "metalb", .06, None) for s in (-1, 1)] + [((X + s * 3.0, -1.02, 5.95), (.6, .08, .5), "headlight", .04, None) for s in (-1, 1)] + [((X, .30, 5.5), (5.6, .10, .8), "red", .05, None)] + sign("WET", X - .0, .20, 5.5, .11, "white")
    # --- the playground
    X = PLAY
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None), ((X, -1.0, .0), (9, 6.4, .06), "sand", .02, None)] + flowers(X, r, 40, -7, 7, 3, 7)
    p += [((X - 2.6 + s * .45, 1.9, 1.2), (.12, .12, 2.4), "red", .03, None) for s in (-1, 1)] + [((X - 2.6, 1.9, .4 + k * .42), (.86, .10, .10), "yellow", .03, None) for k in range(5)] + [((X - 2.6 , 1.2, 2.1), (1.0, 1.3, .12), "kidtop", .03, None)] + [((X - 2.6, .4 - k * .34, 1.95 - k * .32), (.9, .42, .14), "yellow", .04, None) for k in range(6)]
    tree(p, X - 5.4, 6, r, "leaves_pink", 1.2)
    tree(p, X + 6.0, 7, r, "leaves", 1.2)
    # --- the lake
    X = LAKE
    p += [((X, 30, -.1), (200, 90, .2), "water", .01, None), ((X, 40, .1), (200, 8, .8), "meadow", .1, None)]
    for k in range(7):
        tree(p, X - 24 + k * 8, 40, r, ("leaves", "leaves_pink")[k % 2], 1.5)
    build_boxes("Sets", p, jitter=.04)
    build_skyline()
    build_tiktok_sets()


def build_tiktok_sets():
    p = []
    r = random.Random(8)
    # --- the flooded street
    X = CANAL
    p += [((X, 5, .30), (120, 60, .2), "water", .01, None)] + shops(X, 7.5, 3, 0) + lamp(X - 3.2, 3.0)
    # --- the avenue
    X = AVENUE
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None), ((X, -3.6, -.05), (120, 5.0, .16), "asphalt", .01, None)] + [((X - 9 + k * 3, -3.6, .035), (1.3, .16, .02), "paint", .002, None) for k in range(7)] + shops(X, 6.6, 3, 2)
    # --- the office
    X = OFFICE
    p += [((X, -5, -.1), (14, 11, .2), "stone", .01, None), ((X, .6, 4), (14, .4, 8), "wallp", .01, None), ((X, .36, .14), (14, .08, .28), "white", .02, None)]
    p += [((X - 2.3, .34, 3.3), (1.7, .10, 1.9), "white", .03, None), ((X - 2.3, .30, 3.3), (1.5, .08, 1.7), "glass", .02, "fit"), ((X + 2.9, -.3, .9), (.9, .8, 1.8), "metal", .04, None)] + [((X + 2.9, -.74, .35 + k * .55), (.7, .06, .40), "metalb", .02, None) for k in range(3)] + [((X + 2.9, -.3, 2.05), (.4, .4, .5), "roof_red", .05, None), ((X + 2.9, -.3, 2.6), (.8, .8, .7), "leaves", .08, None)]
    # --- the road out of town
    X = GATE
    p += [((X, 8, -.12), (120, 60, .2), "meadow", .01, None), ((X, 2, -.05), (7.5, 60, .14), "asphalt", .01, None)] + [((X, -5 + k * 2.4, .03), (.18, 1.1, .02), "paint", .002, None) for k in range(12)]
    p += [((X + s * 4.2, .8, 2.6), (.24, .24, 5.2), "metalb", .03, None) for s in (-1, 1)] + [((X, .8, 5.1), (6.4, .16, 1.5), "roof_green", .05, None), ((X, .70, 5.1), (6.1, .05, 1.25), "jaxgreen", .02, None)] + sign("RUN", X, .62, 5.1, .17, "white")
    for x, y in ((-7, 8), (7, 9), (-9, 14), (9, 16)):
        tree(p, X + x, y, r, "leaves", 1.2)
    # --- the hill with the lamp post
    X = HILL
    p += [((X, 8, -.1), (120, 60, .2), "meadow", .01, None)] + flowers(X, r, 60, -6, 6, 0, 7)
    # --- main street before and after the ice cream
    X = ICE
    p += [((X, 5, -.1), (120, 60, .2), "concrete", .01, None)] + shops(X, 5.6, 3, 1) + lamp(X - 2.7, 1.6)
    # --- in front of the town hall
    X = STEPS
    p += [((X, 5, -.1), (120, 60, .2), "tile", .01, None)] + [((X, 5.2 + k * .5, .15 + k * .3), (12 - k * .4, 2, .3), "stone", .03, None) for k in range(4)]
    p += [((X, 9.0, 4.2), (11, 4, 6.4), "creamstone", .04, None), ((X, 6.8, 7.2), (12, 2.4, .6), "white", .05, None)] + [((X, 6.6, 7.7 + k * .5), (11 - k * 2.3, 2.0, .52), "white", .04, None) for k in range(5)] + [((X - 4.6 + k * 2.3, 6.4, 4.1), (.62, .62, 5.8), "white", .08, None) for k in range(5)]
    p += [((X - .95, -4.05, .45), (.95, .40, .90), "spruce", .04, None), ((X - .95, -4.05, .92), (1.1, .52, .08), "oak", .02, None)]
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
    look = dict(JAX, skin="3a3634", nose="2c2928", blush="3a3634", hair="1c1a1a", brow="121111", top="33403a", trim="2a332e", legs="2c2a2a", shoe="4a4848")
    c["soot"] = Actor("Minecraft_Rig_Soot", look, (0, 25, -60), 0, 1)              # Jax, one lightning bolt later
    c["mayor"] = Actor("Minecraft_Rig_Mayor", dict(BOSS, hair="d8d4cc", brow="a8a49c", top="7c2f45", trim="ffc62e", legs="33262c", tie="ffc62e"), (0, 25, -60), 0, 1.04)
    milo, jax, grandma, boss, girl, dave, soot, mayor = (c[n] for n in ("milo", "jax", "grandma", "boss", "girl", "dave", "soot", "mayor"))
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

    # 1 | 0-60 | "In this town, a baby controls the weather."
    X = PLAZA
    M = X - 1.0
    scared = dict(eyes=1.8, brow=1.7, mouth=1.2, mouthw=1.0)
    hands_up = dict(armL=128, armR=128, outL=-42, outR=-42)
    cut(0, milo)
    place(milo, 0, M, -3.0, yaw=10, turn=16, lean=-10, **scared, **hands_up)
    milo.shake(2, 24, "side", 4)
    milo.to(27, 31, lean=0, turn=0, armL=70, armR=8, outL=14, outR=5, eyes=.9, brow=.6, mouth=.2, mouthw=1.6)          # and this is my umbrella
    # 2 | 60-120 | "And he just missed his nap."
    cut(60, milo)
    place(milo, 60, M, -3.0, yaw=10, turn=26, armL=70, outL=14, eyes=1.4, brow=1.3, mouth=.4, mouthw=1.3)
    milo.to(68, 71, z=.12, **scared)
    milo.to(71, 74, "QUAD", z=0)
    milo.to(84, 87, z=.12)
    milo.to(87, 90, "QUAD", z=0)
    milo.to(97, 101, turn=0, armL=6, outL=5, **flat)
    # 3 | 120-186 | "He sneezed once. Dave lives in Canada now."
    cut(120, milo, dave)
    X = ROOF
    place(milo, 120, X - 1.05, -3.0, 0, 10, turn=24, eyes=1.1, brow=.8, mouth=.4, mouthw=1.4)
    place(dave, 120, X + .75, -2.5, 0, 4, turn=0, armL=20, armR=150, outR=-10, eyes=.8, brow=.8, mouth=.9, mouthw=1.9)
    wave(dave, 124, 140, "armR", 126, 156, 4)                                                   # hi, everybody
    dave.to(141, 145, turn=-160, armR=20, outR=5, eyes=1.6)
    dave.to(149, 160, "QUAD", x=X + 6.5, z=4.2, y=-4.4, roll=-420, armL=150, armR=150, outL=60, outR=60, legL=40, legR=-40)
    milo.to(148, 152, "BACK", lean=20, side=-12, nod=10, armL=60, armR=60, eyes=.15, brow=.6, mouth=.7, mouthw=1.9)
    milo.to(162, 166, lean=0, side=0, nod=0, armL=8, armR=8, turn=44, eyes=1.7, brow=1.6, mouth=.5, mouthw=1.0)
    milo.to(173, 177, turn=0, **flat)
    # 4 | 186-252 | "He had spaghetti for lunch. So did everybody."
    cut(186, milo, grandma)
    X = MARKET
    place(milo, 186, X - 1.0, -3.0, 0, 10, turn=10, nod=-18, armL=78, armR=78, outL=-14, outR=-14, eyes=1.6, brow=1.5, mouth=.7, mouthw=1.1)
    place(grandma, 186, X + .85, -2.3, 0, -10, turn=0, armL=78, armR=78, outL=-14, outR=-14, eyes=.7, brow=.9, mouth=1.0, mouthw=2.0)
    wave(grandma, 188, 212, "side", -5, 5, 6)
    milo.to(204, 208, nod=0, eyes=1.2)
    milo.to(214, 217, z=.10, turn=26, **scared)
    milo.to(217, 221, "QUAD", z=0)
    grandma.to(214, 218, turn=-10, nod=10, eyes=1.4)
    grandma.to(226, 230, nod=0, turn=0, eyes=.6, brow=1.2)
    milo.to(232, 236, turn=0, **flat)
    # 5 | 252-324 | "Jax told him no. Once."
    cut(252, jax)
    X = FIELD
    place(jax, 252, X - 1.0, -3.0, 0, 16, turn=22, armL=20, armR=92, outR=-6, eyes=.7, brow=-.1, angry=14, mouth=.6, mouthw=1.4)
    wave(jax, 254, 268, "armR", 74, 98, 4)                                                      # no. no. no.
    jax.to(271, 275, turn=0, nod=-18, armR=10, outR=5, angry=0, eyes=1.7, brow=1.6, mouth=.3, mouthw=1.0)
    cut(286, soot)
    place(soot, 286, X - 1.0, -3.0, 0, 8, turn=0, nod=0, lean=-6, eyes=1.9, brow=1.8, mouth=1.2, mouthw=1.0, **hands_up)
    soot.shake(287, 300, "side", 8)
    soot.to(302, 306, lean=0, armL=8, armR=8, outL=5, outR=5, eyes=1.1, brow=.4, mouth=.15, mouthw=1.6)
    # 6 | 324-384 | "The weather guy just says, 'Good luck.'"
    cut(324, boss)
    X = STUDIO
    place(boss, 324, X - 1.05, -3.0, 0, 14, turn=20, armL=20, armR=108, outR=20, eyes=.8, brow=.6, mouth=.5, mouthw=1.6)
    wave(boss, 326, 346, "armR", 92, 122, 5)
    boss.to(349, 353, turn=0, armL=52, armR=52, outL=58, outR=58, tilt=8, eyes=.9, brow=1.3, mouth=.4, mouthw=1.9)
    boss.to(364, 368, tilt=0, armL=8, armR=8, outL=5, outR=5, **flat)
    # 7 | 384-450 | "So I tried peekaboo."
    cut(384, milo)
    X = PLAY
    place(milo, 384, X - 1.0, -3.0, 0, 16, turn=4, armL=134, armR=134, outL=42, outR=42, eyes=.9, brow=.4, mouth=.3, mouthw=1.4)
    milo.shake(388, 398, "side", 3)
    milo.to(406, 410, "BACK", armL=112, armR=112, outL=-60, outR=-60, z=.18, eyes=1.7, brow=1.8, mouth=1.6, mouthw=1.6, tilt=10)
    milo.to(410, 414, "QUAD", z=0)
    milo.to(424, 428, tilt=0, turn=30, armL=128, armR=128, outL=-42, outR=-42, eyes=1.2, brow=1.6, mouth=1.4, mouthw=2.0)
    wave(milo, 428, 449, "z", .22, 0, 4)
    # 8 | 450-504 | "Best weather of my life."
    cut(450, milo, grandma)
    X = LAKE
    for a, x, y in ((milo, -1.0, -2.9), (grandma, .75, -2.3)):
        place(a, 450, X + x, y, -.36, 6 if a is milo else -8, turn=0, legL=78, legR=78, lean=-12, armL=30, armR=30, outL=52, outR=52, eyes=.85, brow=1.0, mouth=1.0, mouthw=2.0)
        wave(a, 450, 504, "z", -.36, -.28, 9)
    milo.to(476, 480, armL=150, outL=-14)
    # 9 | 504-558 | "Then Grandma got him to sleep."
    cut(504, grandma)
    X = PLAZA
    place(grandma, 504, X - 1.0, -3.0, 0, 10, turn=16, nod=10, armL=66, armR=66, outL=-12, outR=-12, eyes=.7, brow=.6, mouth=.8, mouthw=1.4)
    wave(grandma, 506, 534, "side", -5, 5, 7)
    wave(grandma, 506, 530, "mouth", .3, .9, 4)
    grandma.to(537, 541, turn=0, nod=0, eyes=.75, brow=1.0, mouth=.7, mouthw=2.0)                 # easy
    # 10 | 558-612 | "Nobody. Breathe."
    cut(558, milo, jax, girl, boss)
    tip = dict(legL=30, legR=-16, armL=48, armR=48, outL=48, outR=48, lean=8, eyes=1.8, brow=1.6, mouth=.10, mouthw=.9)
    place(milo, 558, M, -3.0, 0, 10, turn=0, **tip)
    place(jax, 558, X + .15, -1.8, 0, 30, turn=-20, **tip)
    place(girl, 558, X + 1.05, -2.2, 0, -20, turn=14, **{**tip, "legL": -16, "legR": 30})
    place(boss, 558, X + 1.9, -.9, 0, -30, turn=20, **tip)
    milo.to(570, 580, "SINE", legL=-14, legR=28)
    milo.to(588, 592, turn=30)
    milo.to(600, 604, turn=0)
    # 11 | 612-678 | "Then Dave came back from Canada. With a drum."
    cut(612, milo, jax, girl, dave)
    place(milo, 612, M, -3.0, 0, 10, turn=0, **tip)
    place(jax, 612, X - .30, -.6, 0, 30, turn=10, **tip)
    place(girl, 612, X + 2.0, -.4, 0, -20, turn=0, **tip)
    place(dave, 612, X + 4.4, -2.4, 0, -80, eyes=.9, brow=.8, mouth=1.0, mouthw=2.0)
    dave.walk(613, 631, X + .75, -2.4, step=6)
    dave.to(632, 636, yaw=-6, turn=0, armL=150, armR=150, outL=-14, outR=-14, eyes=1.0, brow=1.2, mouth=1.3, mouthw=2.0)
    for f in (640, 649, 658):
        dave.to(f, f + 4, "QUART", armL=66, armR=66, outL=-8, outR=-8)
        dave.to(f + 4, f + 8, armL=140, armR=140, outL=-14, outR=-14)
    milo.to(622, 626, turn=36, legL=0, legR=0)
    milo.to(644, 648, "BACK", lean=-8, z=.12, **scared, **hands_up)
    milo.to(648, 652, "QUAD", z=0)
    milo.to(664, 668, turn=10, armL=100, armR=100, outL=0, outR=0)
    for a in (jax, girl):
        a.to(644, 648, **scared, **hands_up)
    # 12 | 678-744 | "And one eye... opened."  (he breathes in, and frame 0 takes over)
    cut(678, milo)
    place(milo, 678, M, -3.0, 0, 10, turn=30, armL=40, armR=40, outL=20, outR=20, eyes=1.7, brow=1.5, mouth=.12, mouthw=1.2)
    milo.to(698, 702, turn=0, eyes=1.8, brow=1.6, mouth=.1, mouthw=1.7)
    milo.to(722, 742, "SINE", turn=16, lean=-8, **{**scared, "mouth": .9}, **hands_up)

    # ---------------------------------------------------------------- the extra scenes of the TikTok version
    # 744-840 | "Bath day is a flood. We all own boats."
    cut(744, milo, jax)
    X = CANAL
    place(milo, 744, X - 1.05, -2.9, -.22, 10, turn=0, legL=78, legR=78, armL=40, armR=40, outL=44, outR=44, eyes=.9, brow=.6, mouth=.3, mouthw=1.6)
    wave(milo, 744, 840, "side", -5, 5, 12)
    milo.to(764, 768, turn=30, eyes=1.2, brow=1.2)
    milo.to(800, 804, turn=0, **flat)
    place(jax, 744, X + 5.0, -.4, 1.62, -50, armL=30, armR=140, outR=-10, eyes=.9, brow=.9, mouth=.9, mouthw=1.9)
    jax.to(745, 836, "SINE", x=X - 2.6)
    # 840-936 | "He thinks the bus is a toy. I was ON the bus."
    cut(840, milo)
    X = AVENUE
    place(milo, 840, X - .95, -1.45, 1.99, 0, turn=0, armL=128, armR=128, outL=-42, outR=-42, **scared)
    for j, f in enumerate(range(840, 930, 9)):
        milo.to(f, f + 9, "SINE", z=1.99 + (.50 if j % 2 == 0 else 0), side=(-8, 8)[j % 2])
    milo.to(894, 898, armL=30, armR=30, outL=30, outR=30, eyes=.8, brow=.2, mouth=.15, mouthw=1.8)
    # 936-1032 | "My boss tried to schedule the rain. He ate the calendar."
    cut(936, boss)
    X = OFFICE
    place(boss, 936, X - 1.05, -3.0, 0, 14, turn=0, armL=20, armR=96, outR=26, eyes=.8, brow=.5, mouth=.6, mouthw=1.6)
    wave(boss, 938, 966, "armR", 80, 108, 5)
    boss.to(972, 976, turn=36, armR=20, outR=10, eyes=1.7, brow=1.6, mouth=.9, mouthw=1.0)
    boss.to(996, 1000, turn=0, armR=6, outR=5, **flat)
    # 1032-1134 | "On diaper day, we evacuate."
    cut(1032, milo, girl, dave, jax)
    X = GATE
    place(milo, 1032, X - 1.0, -3.1, 0, 10, turn=0, armL=8, armR=8, eyes=.8, brow=.2, mouth=.2, mouthw=1.4)
    milo.to(1064, 1068, turn=30, eyes=1.3, brow=1.3)
    milo.to(1096, 1100, turn=0, **flat)
    for a, f, y in ((girl, 1034, -1.5), (jax, 1056, -1.2), (dave, 1080, -1.6)):
        place(a, 1032, X + 5, y, 0, -90, eyes=1.6, brow=1.6, mouth=1.4)
        a.walk(f, f + 40, X - 4.6, y, step=5, swing=56)
    # 1134-1236 | "He got a spinning top for his birthday. We got a tornado."
    cut(1134, jax)
    X = HILL
    place(jax, 1134, X - .45, -3.0, .15, 0, turn=0, armL=20, armR=20, eyes=1.0, brow=.6, mouth=.4, mouthw=1.5)
    jax.to(1160, 1164, turn=30, **scared)
    jax.to(1172, 1178, "BACK", x=X + .42, z=.95, roll=58, turn=0, armL=168, armR=168, outL=-4, outR=-4, legL=14, legR=-14, eyes=1.8, brow=1.7, mouth=1.6, mouthw=1.2)
    for j, f in enumerate(range(1179, 1233, 6)):
        jax.to(f, f + 6, "SINE", roll=(70, 54)[j % 2], legL=(24, -14)[j % 2], legR=(-14, 24)[j % 2])
    # 1236-1338 | "He dropped his ice cream. So now it's winter."
    cut(1236, milo)
    X = ICE
    place(milo, 1236, X - 1.05, -3.0, 0, 10, turn=20, nod=-10, eyes=1.2, brow=1.0, mouth=.5, mouthw=1.4)
    milo.to(1254, 1258, "BACK", nod=0, lean=-14, z=.12, **scared, **hands_up)
    milo.to(1258, 1262, "QUAD", z=0)
    milo.to(1280, 1284, lean=6, turn=0, armL=74, armR=74, outL=-40, outR=-40, eyes=1.1, brow=1.0, mouth=.4, mouthw=1.7)       # brrr
    milo.shake(1286, 1334, "side", 2.5)
    # 1338-1440 | "The mayor made crying illegal. So he cried."
    cut(1338, mayor)
    X = STEPS
    place(mayor, 1338, X - .95, -3.35, 0, 8, turn=0, armL=70, armR=70, outL=-16, outR=-16, eyes=.7, brow=.4, mouth=.8, mouthw=1.5)
    wave(mayor, 1340, 1372, "mouth", .2, .9, 4)
    mayor.to(1376, 1380, turn=30, eyes=1.7, brow=1.6, mouth=.4, mouthw=1.0)
    mayor.to(1388, 1392, lean=-6, turn=20, **scared, armL=100, armR=100, outL=10, outR=10)
    mayor.to(1410, 1414, turn=0, lean=0, armL=8, armR=8, outL=5, outR=5, **flat)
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


BABY = {}
FONT = {"R": ("110", "101", "110", "101", "101"), "U": ("101", "101", "101", "101", "111"), "N": ("110", "101", "101", "101", "101"), "W": ("101", "101", "111", "111", "101"), "E": ("111", "100", "110", "100", "111"),
        "T": ("111", "010", "010", "010", "010"), "A": ("111", "101", "111", "101", "101"), "I": ("111", "010", "010", "010", "111"), "Z": ("111", "001", "010", "100", "111")}
PIVOT = (0, -.05, 1.35)                    # where his neck meets his body


def baby_parts(mood):
    """Boxes of the baby, sitting. Front = -Y. body: origin on the ground; head: origin at PIVOT; arm: hangs down from its shoulder.
    Moods: cry, sad, happy, laugh, sneeze, sleep, peek, eat, grump; "+foam", "+hat" and "+sauce" put something on him."""
    mood, *extra = mood.split("+")
    b = [((0, 0, .82), (1.50, 1.12, 1.16), "suit", .20, None), ((0, .02, .32), (1.70, 1.36, .62), "white", .18, None), ((0, -.02, 1.36), (1.0, .96, .16), "white", .06, None)]
    b += [((s * .56, -.92, .30), (.56, 1.10, .52), "suit", .16, None) for s in (-1, 1)] + [((s * .58, -1.50, .42), (.60, .30, .80), "babys", .12, None) for s in (-1, 1)] + [((s * .58 + (k - 1.5) * .14, -1.64, .80), (.13, .14, .16), "babyd", .04, None) for s in (-1, 1) for k in range(4)]
    b += [((x, y - .57, z), d, m, v, u) for (x, y, z), d, m, v, u in disc(0, 0, .98, .46, .06, "yellow", .02)] + [((.36 * math.cos(a), -.57, .98 + .36 * math.sin(a)), (.09, .05, .09), "yellow", .01, None) for a in (math.pi * k / 4 for k in range(8))]
    arm = [((0, 0, -.20), (.46, .48, .56), "suit", .13, None), ((0, -.01, -.58), (.40, .42, .40), "babys", .11, None), ((0, -.03, -.86), (.46, .48, .36), "babys", .13, None)]
    h = [((0, 0, .76), (1.86, 1.40, 1.40), "babys", .26, None), ((0, -.05, .46), (2.02, 1.36, .74), "babys", .22, None)] + [((s * 1.0, .05, .66), (.22, .40, .44), "babyd", .08, None) for s in (-1, 1)] + [((s * .72, -.72, .40), (.32, .06, .20), "blush", .03, None) for s in (-1, 1)]
    h += [((0, -.10, 1.52), (.20, .46, .18), "beard", .05, None), ((.06, -.36, 1.62), (.18, .20, .22), "beard", .05, None), ((.0, -.40, 1.80), (.30, .18, .16), "beard", .05, None), ((-.14, -.40, 1.70), (.14, .16, .16), "beard", .04, None), ((0, -.75, .60), (.20, .10, .14), "babyd", .04, None)]
    f = -.74
    shut = [((s * .44, f, .84), (.46, .06, .08), "shadow", .01, None) for s in (-1, 1)]                          # what a blink looks like
    lid = [((s * .44, f - .10, .86), (.50, .14, .52), "babyd", .04, None) for s in (-1, 1)]
    if mood in ("cry", "sneeze"):                           # > <
        for s in (-1, 1):
            h += [((s * (.62 - k * .11), f, .88 + q * (.24 - k * .08)), (.15, .08, .11), "shadow", .01, None) for k in range(4) for q in (-1, 1)] + [((s * (.60 - k * .10), f - .02, 1.20 + k * .05), (.14, .08, .10), "beard", .01, None) for k in range(4)]
        if mood == "cry":
            h += [((0, f, .24), (1.04, .08, .60), "shadow", .06, None), ((0, f - .03, .06), (.70, .06, .22), "red", .04, None), ((.12, f - .04, .46), (.22, .06, .16), "white", .02, None)]
        else:
            h += [((0, f, .26), (.42, .08, .40), "shadow", .06, None)]
        lid = []
    elif mood == "laugh":                                   # ^ ^
        for s in (-1, 1):
            h += [((s * .44 + k * .10, f, .96 - abs(k) * .08), (.13, .08, .11), "shadow", .01, None) for k in (-2, -1, 0, 1, 2)]
        h += [((0, f, .26), (.90, .08, .46), "shadow", .06, None), ((0, f, .47), (1.02, .08, .10), "shadow", .02, None), ((0, f - .03, .12), (.58, .06, .18), "red", .04, None), ((.10, f - .04, .43), (.22, .06, .15), "white", .02, None)]
        lid = []
    elif mood == "sleep":
        h += shut + [((s * .44 + k * .20, f, .80), (.08, .06, .08), "shadow", .005, None) for s in (-1, 1) for k in (-1, 1)] + [((0, f, .28), (.20, .06, .12), "shadow", .03, None)]
        lid = []
    else:
        for s in (-1, 1):
            if mood == "peek" and s == 1:
                h += [shut[1]]
                continue
            h += [((s * .44, f, .86), (.46, .07, .50), "white", .03, None), ((s * .42, f - .04, .86 - (.03 if mood == "sad" else 0)), (.30, .06, .38), "bluebill", .03, None), ((s * .42, f - .06, .86), (.20, .05, .28), "shadow", .02, None), ((s * .42 - .06, f - .09, .97), (.10, .04, .11), "white", .01, None)]
            if mood in ("sad", "grump", "peek"):
                t = -1 if mood == "sad" else 1
                h += [((s * (.44 + (k - 1.5) * .13), f - .03, 1.22 + t * (k - 1.5) * .06), (.15, .08, .10), "beard", .01, None) for k in range(4)]
        if mood in ("sad", "peek"):                         # the lip
            h += [((k * .13, f, .30 - .05 * abs(k) ** 1.4), (.15, .06, .09), "shadow", .005, None) for k in (-2, -1, 0, 1, 2)] + [((0, f - .02, .17), (.32, .08, .09), "blush", .03, None)]
        elif mood == "grump":
            h += [((0, f, .28), (.50, .06, .09), "shadow", .005, None)]
        elif mood == "eat":
            h += [((0, f, .28), (.44, .08, .30), "shadow", .05, None)]
        else:
            h += [((0, f, .25), (.60, .07, .24), "shadow", .05, None), ((0, f, .37), (.84, .07, .09), "shadow", .02, None), ((0, f - .03, .18), (.40, .05, .10), "red", .03, None), ((.08, f - .04, .34), (.18, .05, .12), "white", .01, None)]
    if "sauce" in extra:
        h += [((x, f - .01, z), (w, .06, w * .8), "sauce", .02, None) for x, z, w in ((-.42, .22, .22), (.44, .16, .26), (.60, .36, .14), (-.58, .38, .12), (.0, .02, .24))]
    if "foam" in extra:
        q = random.Random(2)
        h += [((q.uniform(-.7, .7), q.uniform(-.4, .4), 1.50 + q.uniform(0, .5)), (.5, .5, .42), "wool2", .16, None) for _ in range(14)]
    if "hat" in extra:
        h += [((.42, 0, 1.56 + k * .20), (.74 - k * .15, .74 - k * .15, .22), ("red", "yellow")[k % 2], .03, None) for k in range(4)] + [((.42, 0, 2.38), (.24, .24, .24), "white", .08, None)]
    return b, h, arm, lid


def baby(mood, f0, f1, path, s=1.0, yaw=0.0, arms=((0, 14),), armr=None, fwd=((0, 0),), fwdr=None, nod=(), turn=(), tilt=(), lean=(), roll=()):
    """The baby for one shot. path = [(frame, (x, y, z), interpolation)], arms / armr = [(frame, degrees out)] (r = the one on the right of the picture),
    fwd / fwdr = [(frame, degrees forward)], nod / turn / tilt / lean / roll = [(frame, degrees)]. Returns (root, head)."""
    if mood not in BABY:
        BABY[mood] = []
        for n, q in zip(("body", "head", "arm", "lid"), baby_parts(mood)):
            o = build_boxes("Baby_" + n, q) if q else None
            if o:
                show(o, END + 9, END + 10)
            BABY[mood].append(o and o.data)
    body_, head_, arm_, lid_ = BABY[mood]
    root = bpy.data.objects.new("Baby", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (s, s, s)
    keyvec(root, "location", path)
    keys(root, "rotation_euler", 2, [(f, math.radians(a), "SINE") for f, a in (((f0, yaw),) if isinstance(yaw, (int, float)) else yaw)])

    def part(k, mesh, parent, loc, *spans):
        o = bpy.data.objects.new("Baby_" + k, mesh)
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
        r = random.Random(f0 + len(BABY))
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


def tears(f0, f1, X, y, z, gap, s=1.0, reach=3.0, y1=None):
    """Two fountains out of his eyes, already running when the shot starts."""
    for q in (-1, 1):
        drops("screen", (f1 - f0 + 14) // 2, f0 - 14, 2, (X + q * gap, y, z), (X + q * (gap + reach), y - .6 * s if y1 is None else y1, .1), (.30 * s, .30 * s, .30 * s), (.5 * s, .6 * s, 0), 1.0 * s, 5 + q, 16, f0, f1)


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


def rain(f0, f1, X, half=4.0, y0=-4.4, y1=5.0, n=130, top=9.0, z0=0.0, period=12, mat="tear"):
    """Sheets of rain: one mesh, twice, that keeps falling."""
    r = random.Random(f0)
    m = build_boxes("Drop_rain", [((r.uniform(-half, half), r.uniform(y0, y1), r.uniform(0, top)), (.035, .035, r.uniform(.35, .75)), mat, .004, None) for _ in range(n)])
    for k in range(2):
        o = m if k == 0 else bpy.data.objects.new("Drop_rain", m.data)
        if k:
            bpy.context.scene.collection.objects.link(o)
        pts = []
        for f in range(f0, f1, period):
            pts += [(f, (X, 0, z0 + k * top), "LINEAR"), (f + period - 1, (X, 0, z0 + k * top - top * (period - 1) / period), "CONSTANT")]
        keyvec(o, "location", pts)
        show(o, f0, f1)


def storm(name, f0, f1, X, y, z, w=5.0, n=16, seed=0, mats=("stormy", "stormd"), s=1.0):
    """A heavy cloud."""
    r = random.Random(seed)
    o = build_boxes(name, [((r.uniform(-w / 2, w / 2), r.uniform(-.8, .8) * s, r.uniform(-.25, .35) * s), (r.uniform(1.0, 1.9) * s, r.uniform(1.0, 1.6) * s, r.uniform(.6, 1.0) * s), r.choice(mats), .16 * s, None) for _ in range(n)])
    keyvec(o, "location", [(f0, (X - .2, y, z), "LINEAR"), (f1, (X + .2, y, z), "CONSTANT")])
    return show(o, f0, f1)


def bolt(f, x, y, z0, z1, s=1.0):
    """Lightning: a pixel zigzag that flashes twice."""
    n = max(4, round((z1 - z0) / (.5 * s)))
    b = []
    for k in range(n):
        q = (k % 4 - 1.5) * .22 * s * (1 if k // 4 % 2 else -1)
        b += [((q, 0, z0 + (k + .5) * (z1 - z0) / n), (.26 * s, .12, (z1 - z0) / n * 1.15), "spark", .01, None)]
    o = build_boxes("Drop_bolt", b)
    o.location = (x, y, 0)
    return show(o, (f, f + 3), (f + 5, f + 7))


def drizzle(f0, f1, X, y, top, n=70):
    """The private rain of one little cloud."""
    falling("Drop_rain", [[((0, 0, 0), (.035, .035, .34), "tear", .004, None)]], n, f0, f1, X, y - .45, y + .45, .55, top, 8, 1, .1, False, 6, False)


def rainbow(f0, f1, X, y, r0, w=.5, z=-1.0, pop=None):
    b = []
    for j, m in enumerate(("lilac", "kidtop", "lime", "yellow", "hoodie", "red")):
        R, n = r0 + j * w, round((r0 + j * w) * 3.3 / w)
        b += [((R * math.cos(math.pi * k / n), 0, R * math.sin(math.pi * k / n)), (w * 1.05, .4, w * 1.05), m, .03, None) for k in range(n + 1)]
    o = build_boxes("Rainbow", b)
    if pop:
        keyvec(o, "location", [(pop, (X, y, z - r0 - 6 * w), "BACK"), (pop + 12, (X, y, z), "CONSTANT")])
    else:
        o.location = (X, y, z)
    return show(o, pop or f0, f1)


def zzz(f0, f1, x, y, z, s=1.0):
    for k, f in enumerate(range(f0, f1 - 6, 16)):
        o = build_boxes("Zzz", sign("Z", 0, 0, 0, .13 * s, "white"))
        keyvec(o, "location", [(f, (x, y, z), "LINEAR"), (min(f + 34, f1), (x + 1.2 * s, y, z + 1.7 * s), "CONSTANT")])
        grow(o, [(f, .5, "LINEAR"), (min(f + 34, f1), 1.5, "CONSTANT")])
        show(o, f, min(f + 34, f1))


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
    milo, jax, grandma, soot, dave = (cast[n] for n in ("milo", "jax", "grandma", "soot", "dave"))
    X = PLAZA
    G = (X + 1.05, 4.6, 0)                                      # where he sits
    big = 2.35
    # 1: he is crying
    baby("cry", 0, 60, [(0, G, C)], s=big, yaw=-6, arms=beat(0, 60, 6, 30, 110), nod=((0, -14), (20, -4), (40, -14), (60, -6)), roll=beat(0, 60, 10, -4, 4), turn=((0, -6), (30, 6), (60, -6)))
    tears(0, 60, G[0], 2.6, 5.2, 1.1, 1.35, 1.9, -.6)
    storm("Storm", 0, 120, X, 5.5, 9.4, 9.0, 26, 1, s=1.4)
    rain(0, 60, X)
    bolt(2, X - 2.4, 8.5, 1, 8.8, 1.3)
    bolt(34, X + 4.0, 9.0, 1, 8.8, 1.3)
    for k, (x, y, w) in enumerate(((-1.7, -3.8, 1.3), (.8, -3.4, 1.7), (2.2, -1.8, 1.4))):
        show(build_boxes("Puddle", [((X + x, y, .012), (w, w * .5, .03), "water", .008, None), ((X + x + .2, y + .1, .012), (w * .7, w * .75, .028), "water", .008, None)]), 0, 120)
    um = [((0, .55, 0), (.05, 1.5, .05), "metalb", .01, None)] + [((0, 1.30 - .05 * k, 0), (w, .11, w), "red" if k % 2 else "white", .03, None) for k, w in enumerate((.5, .9, 1.2, 1.4))]
    hold(build_boxes("Umbrella", um), milo, "Arm.L", (0, -.72, 0), (math.radians(70), 0, 0), 24, 72)
    u2 = build_boxes("Drop_umbrella", [((0, 0, z), d[0:1] + d[2:] + d[1:2], m, v, None) for (a, z, b_), d, m, v, _ in um])
    keyvec(u2, "location", [(72, (X - 1.2, -3.4, 1.6), L), (82, (X - 2.4, -1.0, 4.2), L), (92, (X - 4.4, 2.0, 7.5), C)])
    keys(u2, "rotation_euler", 1, [(72, 0, L), (92, -9, C)])
    show(u2, 72, 92)
    # 2: he stamps, the town jumps
    baby("cry", 60, 120, [(60, G, "QUAD"), (64, (*G[:2], .55), "QUAD"), (68, G, C), (76, G, "QUAD"), (80, (*G[:2], .55), "QUAD"), (84, G, C)], s=big, yaw=-6, arms=((60, 40), (64, 140), (68, 20), (76, 40), (80, 140), (84, 20), *beat(90, 118, 7, 40, 90)), nod=((60, -10), (64, -16), (68, 14), (80, -16), (84, 14), (96, -10), (118, -16)))
    tears(60, 120, G[0], 2.6, 5.2, 1.1, 1.35, 1.9, -.6)
    rain(60, 120, X)
    bolt(68, X - 2.6, 8.5, 1, 8.8, 1.5)
    bolt(84, X + 4.4, 9.0, 1, 8.8, 1.5)
    bolt(104, X - 3.2, 9.0, 1, 8.8, 1.2)
    for f in (68, 84):
        dust(f, (X + .8, .2, .1), 22, 3.0, .28, "tile", f)
    # 3: a sneeze
    X = ROOF
    P = (X + .9, 6.4, -2.0)
    baby("sad", 120, 142, [(120, P, C)], s=2.3, yaw=-4, arms=((120, 10),), nod=((120, 0), (128, -10), (141, -26)), tilt=beat(120, 140, 5, -3, 3))
    baby("sneeze", 142, 160, [(142, P, C)], s=2.3, yaw=-4, arms=((142, 20), (148, 60)), nod=((142, -28), (146, -30), (149, 26), (158, 10)))
    baby("happy", 160, 186, [(160, P, C)], s=2.3, yaw=-4, arms=((160, 14),), nod=((160, 10), (166, 0)), tilt=((160, 0), (170, 9), (184, 6)))
    drops(("lime", "wool2", "tear"), 46, 146, 0, (X + .8, 3.6, 2.7), (X + 1.0, -4.0, .1), (.26, .26, .26), (3.4, 2.4, .1), 1.2, 3, 13)
    for k in range(3):
        ring = build_boxes("Drop_ring", [((1.0 * math.cos(a), 0, 1.0 * math.sin(a)), (.16, .08, .16), "wool2", .03, None) for a in (math.pi * q / 14 for q in range(28))])
        f = 147 + k * 3
        keyvec(ring, "location", [(f, (X + .8, 3.4, 2.7), L), (f + 9, (X + .8, -4.0, 2.2), C)])
        grow(ring, [(f, .4, L), (f + 9, 2.6, C)])
        show(ring, f, f + 9)
    star = build_boxes("Drop_ping", [((0, 0, 0), (.5, .1, .12), "spark", .02, None), ((0, 0, 0), (.12, .1, .5), "spark", .02, None)])
    star.location = (X - 1.7, 28, 11.5)
    grow(star, [(163, .2, "BACK"), (167, 3.4, L), (173, .1, C)])
    show(star, 163, 173)                                                                        # and there he goes
    # 4: lunch for everybody
    X = MARKET
    q = random.Random(4)
    noodles = [[((math.sin(k * 1.1 + a) * .13, k * .13 - .45, .02), (.09, .16, .07), "noodle", .025, None) for k in range(8)] for a in (0, 1.4, 3)]
    balls = [disc(0, 0, .13, .30, .28, "meat", .06), [((0, 0, .03), (.34, .30, .05), "sauce", .02, None)]]
    falling("Drop_noodle", noodles, 90, 186, 250, X, -4.4, -.6, 2.7, 8.0, 18, 1, .04, True, 40)
    falling("Drop_ball", balls, 26, 186, 250, X, -4.2, -.8, 2.6, 8.0, 18, 2, .02, True, 30)
    storm("Storm", 186, 252, X, 1.6, 7.4, 7.0, 20, 3, ("sauce", "red"), 1.0)
    for a, m in ((milo, "kidtop"), (grandma, "lilac")):
        hold(build_boxes("Plate", [((0, 0, 0), (.72, .05, .52), "white", .02, None), ((0, 0, 0), (.52, .05, .72), "white", .02, None), ((0, .05, 0), (.44, .05, .44), m, .02, None)] + [((q.uniform(-.16, .16), .10 + .05 * k, q.uniform(-.16, .16)), (.30, .06, .08), "noodle", .02, None) for k in range(5)]), a, "Torso", (0, .50, .80), (0, 0, 0), 186, 252)
    wig = [((q.uniform(-.24, .24), .50 + q.uniform(0, .12), q.uniform(-.24, .24)), (.34, .09, .09), "noodle", .03, None) for _ in range(12)] + [((x, .40 - .07 * k, .27), (.08, .10, .05), "noodle", .02, None) for x in (-.24, .22) for k in range(3 if x < 0 else 2)]
    hold(build_boxes("Noodle_wig", wig), milo, "Head", (0, 0, 0), (0, 0, 0), 226, 252)
    drops("noodle", 8, 218, 1, (X - 1.0, -3.0, 5.0), (X - 1.0, -3.0, 1.9), (.34, .09, .09), (.2, .2, .1), .1, 4, 8)
    giant = build_boxes("Meatball", disc(0, 0, 0, 1.5, 1.4, "meat", .22) + [((.1, -.70, .3), (.7, .12, .4), "sauce", .05, None), ((-.3, -.70, -.1), (.4, .12, .5), "sauce", .05, None)])
    keyvec(giant, "location", [(206, (X + 2.2, -.6, 9.0), "QUAD"), (214, (X + 2.2, -.6, .72), C)])
    show(giant, 206, 252)
    dust(214, (X + 2.2, -1.2, .2), 26, 2.2, .22, "sauce", 5)
    # 5: no
    X = FIELD
    P = (X + 1.05, -.3, 0)
    baby("happy", 252, 266, [(252, P, C)], s=1.15, yaw=-22, arms=beat(252, 266, 5, 20, 70), nod=((252, 0), (260, 6)))
    baby("sad", 266, 282, [(266, P, C)], s=1.15, yaw=-22, arms=((266, 14),), nod=((266, 6), (272, 12)), tilt=beat(268, 281, 3, -3, 3))
    baby("grump", 282, 302, [(282, P, C)], s=1.15, yaw=-22, arms=((282, 14), (285, 90), (290, 14)), nod=((282, 12), (286, 4)))
    baby("laugh", 302, 324, [(302, P, C)], s=1.15, yaw=-22, arms=beat(302, 322, 4, 20, 100), nod=beat(302, 322, 4, -10, 4))
    cl = storm("Storm", 268, 324, X - 1.0, -2.8, 3.55, 1.0, 9, 5, s=.42)
    grow(cl, [(268, .1, "BACK"), (274, 1.0, C)])
    drizzle(274, 324, X - 1.0, -2.85, 3.3)
    bolt(284, X - 1.0, -2.75, 1.8, 3.5, .75)
    dust(285, (X - 1.0, -3.2, 1.0), 20, 1.4, .16, "stormd", 2)
    for k in range(4):
        puff = build_boxes("Smoke", [((0, 0, 0), (.20, .20, .20), "stormy", .05, None)])
        f = 288 + k * 8
        keyvec(puff, "location", [(f, (X - 1.0 + .14 * (-1) ** k, -2.9, 1.85), L), (f + 14, (X - .8 + .3 * (-1) ** k, -2.8, 2.9), C)])
        show(puff, f, min(f + 14, 324))
    # 6: the forecast
    X = STUDIO
    hold(build_boxes("Pointer", [((0, -.35, 0), (.05, .9, .05), "oak", .01, None), ((0, -.82, 0), (.10, .10, .10), "red", .03, None)]), cast["boss"], "Arm.R", (0, -.68, .06), (0, 0, 0), 324, 349)
    face = build_boxes("Map_alert", [((s * .62, 0, 0), (.10, .05, 1.10), "litred", .02, None) for s in (-1, 1)] + [((0, 0, s * .55), (1.3, .05, .10), "litred", .02, None) for s in (-1, 1)])
    keyvec(face, "location", [(324, (X - .3, -.06, 3.45), C), (332, (X + 1.05, -.06, 2.95), C), (340, (X + .15, -.06, 2.15), C), (348, (X + 1.75, -.06, 3.75), C), (356, (X + 1.75, -.06, 1.95), C), (364, (X - .3, -.06, 3.45), C), (372, (X + 1.05, -.06, 2.95), C)])
    show(face, 324, 384)
    # 7: peekaboo
    X = PLAY
    P = (X + 1.05, -.2, 0)
    baby("sad", 384, 408, [(384, P, C)], s=1.15, yaw=-22, arms=((384, 14),), nod=((384, 10), (400, 0)), tilt=((384, 0), (396, 10)))
    baby("happy", 408, 420, [(408, P, C)], s=1.15, yaw=-22, arms=((408, 20), (412, 70)), nod=((408, 0), (412, -8)), tilt=((408, 10), (413, 0)))
    baby("laugh", 420, 450, [(420, P, "SINE")] + [(424 + j * 4, (*P[:2], (.22, 0)[j % 2]), "SINE") for j in range(7)], s=1.15, yaw=-22, arms=beat(420, 448, 4, 60, 130), nod=beat(420, 448, 4, -10, 6))
    storm("Storm", 384, 410, X, 5.0, 8.2, 9.0, 26, 6, s=1.3)
    rain(384, 410, X)
    rainbow(384, 450, X + .6, 15, 6.6, .62, -.5, 412)
    confetti(26, 418, 450, X, -1.6)
    # 8: the best weather
    X = LAKE
    baby("laugh", 450, 504, [(450, (X + .7, 4.6, -.9), C)], s=1.75, yaw=-6, arms=beat(450, 503, 6, 40, 120), nod=beat(450, 503, 9, -8, 4), roll=beat(450, 503, 9, -4, 4))
    rainbow(450, 504, X + .4, 26, 9.0, .85, -.5)
    for x, y, a, b in ((-1.0, -2.9, "scoop", "white"), (.75, -2.3, "yellow", "red")):
        ring = build_boxes("Ring", [((.62 * math.cos(t), .55 * math.sin(t) - .10, .0), (.38, .38, .30), a if k % 4 < 2 else b, .12, None) for k, t in enumerate(math.pi * j / 8 for j in range(16))])
        keyvec(ring, "location", [(450 + j * 9, (X + x, y, (.16, .24)[j % 2]), "SINE") for j in range(7)])
        show(ring, 450, 504)
    drops("screen", 26, 450, 2, (X + .7, 2.2, .4), (X + .7, .4, .0), (.20, .20, .20), (2.4, .6, 0), 1.4, 7, 14, 450, 504)
    # 9: grandma
    X = PLAZA
    baby("sad", 504, 522, [(504, G, C)], s=big, yaw=-6, arms=((504, 14),), nod=((504, 4), (520, 14)), tilt=((504, -6), (513, 6), (521, 0)))
    baby("sleep", 522, 558, [(522, G, C)], s=big, yaw=-6, arms=((522, 12),), nod=((522, 14), (534, 24), (546, 18), (557, 24)), tilt=((522, 0), (536, 10)))
    zzz(526, 558, G[0] + 1.0, 2.0, 6.0, 1.7)
    book = build_boxes("Book", [((s * .20, 0, 0), (.38, .50, .05), "white", .01, None) for s in (-1, 1)] + [((s * .21, 0, -.03), (.42, .56, .04), "lilac", .01, None) for s in (-1, 1)] + [((.0, 0, -.06), (.24, .24, .03), "yellow", .02, None)])
    hold(book, grandma, "Torso", (0, .52, .72), (math.radians(150), 0, 0), 504, 558)
    # 10 + 11 + 12: do not wake him up
    def nap(f0, f1):
        baby("sleep", f0, f1, [(f0, G, C)], s=big, yaw=-6, arms=((f0, 12),), nod=beat(f0, f1, 18, 24, 18), tilt=((f0, 10),))
    nap(558, 612)
    zzz(558, 612, G[0] + 1.0, 2.0, 6.0, 1.7)
    bub = build_boxes("Drop_snore", disc(0, 0, 0, .8, .7, "tear", .16))
    bub.location = (G[0] - .15, 1.9, 3.8)
    grow(bub, beat(558, 612, 13, .45, 1.5))
    show(bub, 558, 612)
    nap(612, 642)
    baby("sleep", 642, 678, [(642, G, C)], s=big, yaw=-6, arms=((642, 12),), nod=((642, 18), (645, 8), (650, 20), (654, 8), (659, 20), (663, 6), (676, 10)), tilt=((642, 10), (663, 2)))
    zzz(612, 642, G[0] + 1.0, 2.0, 6.0, 1.7)
    drum = build_boxes("Drum", disc(0, 0, 0, 1.05, .46, "red", .05) + disc(0, -.03, 0, .90, .46, "white", .04) + [((q_ * .50, -.02, 0), (.10, .50, .30), "gold", .02, None) for q_ in (-1, 1)])
    hold(drum, dave, "Torso", (0, .16, .50), (math.radians(-90), 0, 0), 612, 678)
    hold(build_boxes("Fur_hat", [((0, .52, 0), (.58, .26, .58), "beard", .06, None), ((0, .50, .24), (.60, .20, .14), "fur", .05, None)] + [((s * .29, .28, 0), (.10, .36, .30), "fur", .04, None) for s in (-1, 1)] + [((0, .67, 0), (.50, .06, .50), "wool2", .02, None)]), dave, "Head", (0, 0, 0), (0, 0, 0), 612, 678)
    for s in ("L", "R"):
        hold(build_boxes("Stick", [((0, 0, .22), (.06, .06, .60), "oak", .01, None), ((0, 0, .54), (.16, .16, .16), "white", .05, None)]), dave, "Arm." + s, (0, -.68, .04), (0, 0, 0), 632, 678)
    for f in (644, 653, 662):
        ring = build_boxes("Drop_boom", [((math.cos(a) * d, 0, math.sin(a) * d), (.10, .05, .10), "lityellow", .01, None) for a in (math.pi * q_ / 8 for q_ in range(16)) for d in (.95, 1.12)])
        ring.location = (X + .75, -2.75, 1.0)
        grow(ring, [(f, .7, L), (f + 5, 1.5, C)])
        show(ring, f, f + 5)
    nap(678, 692)
    baby("peek", 692, 716, [(692, G, C)], s=big, yaw=-6, arms=((692, 12),), nod=((692, 18), (698, 6)), tilt=((692, 10), (700, 4)))
    root, _ = baby("sad", 716, SHORT, [(716, G, C)], s=big, yaw=-6, arms=((716, 12), (730, 20), (743, 30)), nod=((716, 6), (728, 2), (743, -14)), tilt=beat(716, 743, 3, -2, 2))
    st = storm("Storm", 700, SHORT, X, 5.5, 9.4, 9.0, 26, 1, s=1.4)
    keyvec(st, "location", [(700, (X, 5.5, 14.0), "SINE"), (743, (X - .2, 5.5, 9.4), C)])
    rain(730, SHORT, X, n=60)


def build_tiktok_props(cast):
    C, L = "CONSTANT", "LINEAR"
    milo, boss, mayor, dave, girl, jax = (cast[n] for n in ("milo", "boss", "mayor", "dave", "girl", "jax"))
    # --- bath day
    X = CANAL
    W = .40
    baby("laugh+foam", 744, 840, [(744, (X + .9, 4.4, -.6), C)], s=1.9, yaw=-6, arms=beat(744, 838, 8, 20, 110), nod=beat(744, 838, 12, -6, 6), roll=beat(744, 838, 16, -4, 4))
    drops("screen", 46, 744, 2, (X + .9, 1.8, .7), (X + .7, .8, W), (.24, .24, .24), (2.6, .7, 0), 1.6, 1, 14, 744, 840)
    drops("wool2", 20, 744, 5, (X + .9, 2.4, 3.4), (X + .4, 1.0, 3.8), (.30, .30, .30), (2.4, .8, 1.4), .8, 2, 24, 744, 840)
    tub = [((0, -.60, .30), (1.35, .10, .62), "white", .05, None), ((0, .55, .30), (1.35, .10, .62), "white", .05, None), ((-.64, -.02, .30), (.10, 1.2, .62), "white", .05, None), ((.64, -.02, .30), (.10, 1.2, .62), "white", .05, None), ((0, -.66, .60), (1.45, .14, .10), "wool2", .04, None), ((.0, -.02, .10), (1.3, 1.2, .1), "white", .03, None), ((.45, -.72, .75), (.10, .10, .26), "gold", .03, None), ((.45, -.80, .85), (.08, .24, .08), "gold", .02, None)]
    t = build_boxes("Tub", tub)
    t.location = (X - 1.05, -3.05, .24)
    keys(t, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in beat(744, 840, 12, 3, -3)])
    show(t, 744, 840)
    car = build_boxes("Float_car", car_boxes("petal"))
    keyvec(car, "location", [(744, (X + 5.0, -.4, .12), "SINE"), (836, (X - 2.6, -.4, .12), C)])
    keys(car, "rotation_euler", 2, [(744, math.radians(-60), "SINE"), (836, math.radians(-40), C)])
    show(car, 744, 840)
    duck = [((0, 0, .55), (1.5, 1.2, .95), "yellow", .28, None), ((-.62, 0, .80), (.5, .7, .4), "yellow", .14, None), ((.45, 0, 1.45), (.95, .90, .90), "yellow", .24, None), ((1.02, 0, 1.36), (.34, .5, .18), "carrot", .06, None)] + [((.62, s * .46, 1.60), (.16, .05, .18), "shadow", .02, None) for s in (-1, 1)]
    d = build_boxes("Duck", duck)
    keyvec(d, "location", [(744, (X - 4.6, 1.3, .30), L), (840, (X + 1.6, 1.3, .30), C)])
    keys(d, "rotation_euler", 1, [(f, math.radians(a), "SINE") for f, a in beat(744, 840, 12, 6, -6)])
    show(d, 744, 840)
    # --- a toy bus
    X = AVENUE
    baby("laugh", 840, 936, [(840, (X + .45, 1.5, 0), C)], s=1.75, yaw=0, arms=((840, 12),), fwd=[(840 + j * 9, 44 + (18 if j % 2 else 0)) for j in range(11)], nod=beat(840, 930, 9, 6, -8), roll=beat(840, 930, 18, -3, 3))
    bus = [((0, 0, .62), (3.5, 1.05, 1.05), "red", .10, None), ((0, 0, 1.18), (3.5, 1.05, .12), "white", .03, None), ((0, -.53, 1.36), (3.5, .06, .30), "red", .02, None), ((0, .53, 1.36), (3.5, .06, .30), "red", .02, None), ((1.72, 0, 1.36), (.06, 1.05, .30), "red", .02, None), ((-1.72, 0, 1.36), (.06, 1.05, .30), "red", .02, None), ((1.77, 0, .34), (.06, .8, .16), "headlight", .02, None)]
    bus += [((-1.35 + k * .68, -.54, .76), (.56, .06, .46), "glassd", .03, None) for k in range(5)] + [((x, -.50, .12), (.52, .16, .52), "black", .12, None) for x in (-1.1, 1.1)] + [((x, -.59, .12), (.22, .06, .22), "metal", .04, None) for x in (-1.1, 1.1)]
    b = build_boxes("Bus", bus)
    keyvec(b, "location", [(840 + j * 9, (X + .10, -1.45, .75 + (.50 if j % 2 else 0)), "SINE") for j in range(11)])
    show(b, 840, 936)
    for f in (858, 894, 912):
        dust(f, (X + .8, -1.6, .8), 7, 1.2, .12, "white", f)
    # --- the schedule
    X = OFFICE
    P = (X + .95, -1.7, 0)
    baby("happy", 936, 966, [(936, P, C)], s=.95, yaw=-18, arms=((936, 16),), armr=((936, 16),), fwd=((936, 0), (956, 0), (962, 110)), nod=((936, -14), (962, -18)))
    baby("eat", 966, 1012, [(966, P, C)], s=.95, yaw=-18, arms=((966, 0),), fwd=[(966, 110)] + [(970 + j * 5, (124, 112)[j % 2]) for j in range(9)], nod=beat(966, 1011, 5, 4, -4))
    baby("happy", 1012, 1032, [(1012, P, C)], s=.95, yaw=-18, arms=((1012, 16), (1016, 80)), nod=((1012, 0), (1018, -10)), tilt=((1012, 0), (1018, 8)))
    cal = build_boxes("Calendar", [((0, 0, 0), (1.5, .06, 1.3), "white", .02, None), ((0, -.02, .56), (1.54, .08, .26), "red", .02, None)] + [((-.54 + i * .27, -.05, .28 - j * .24), (.20, .03, .17), "kidtop" if (i + j) % 3 else "petal", .01, None) for i in range(5) for j in range(4)])
    keyvec(cal, "location", [(936, (X + .75, .28, 3.5), "SINE"), (958, (X + .75, .28, 3.5), "QUART"), (966, (X + .75, -2.75, 1.75), C)])
    grow(cal, [(958, 1, "SINE"), (966, .62, L), (1008, .20, C)])
    keys(cal, "rotation_euler", 1, [(958, 0, "SINE"), (966, .3, "SINE"), *((970 + j * 5, (.15, .45)[j % 2], "SINE") for j in range(8))])
    show(cal, 936, 1010)
    drops(("white", "red", "kidtop"), 26, 970, 1, (X + .75, -2.9, 1.6), (X + .6, -3.3, .04), (.14, .14, .04), (1.0, .5, 0), .5, 3, 14)
    cl = storm("Storm", 1004, 1032, X - 1.05, -2.8, 3.45, 1.0, 9, 5, s=.42)
    grow(cl, [(1004, .1, "BACK"), (1009, 1.0, C)])
    drizzle(1009, 1032, X - 1.05, -2.85, 3.2, 40)
    # --- diaper day
    X = GATE
    baby("grump", 1032, 1064, [(1032, (X + .9, 5.4, 0), C)], s=1.7, yaw=-6, arms=((1032, 14),), nod=beat(1032, 1062, 4, 6, 9), roll=beat(1032, 1062, 4, -1, 1))
    baby("happy", 1064, 1134, [(1064, (X + .9, 5.4, 0), C)], s=1.7, yaw=-6, arms=((1064, 20), (1070, 90), (1080, 30)), nod=((1064, 6), (1070, -8)), tilt=beat(1064, 1130, 12, -6, 6))
    r = random.Random(5)
    for k in range(46):
        s = r.uniform(.35, .95)
        o = build_boxes("Smoke_fog", [((0, 0, 0), (s, s * .8, s * .7), "fog", s * .16, None)])
        f, x, y, z = r.randint(1032, 1090), X + .9 + r.uniform(-1.2, 1.2), 4.0 + r.uniform(-.8, 1.0), r.uniform(.2, 1.2)
        keyvec(o, "location", [(f, (x, y, z), L), (f + 60, (x + r.uniform(-3.4, 3.0), y - r.uniform(1.0, 4.0), z + r.uniform(.0, 2.2)), C)])
        grow(o, [(f, .2, "SINE"), (f + 16, 1.0, C)])
        show(o, f, min(f + 60, 1134))
    peg = build_boxes("Peg", [((s * .035, .13, .42), (.05, .10, .26), "oak", .01, None) for s in (-1, 1)] + [((0, .13, .44), (.13, .04, .05), "metal", .005, None)])
    hold(peg, milo, "Head", (0, 0, -.04), (0, 0, 0), 1032, 1134)
    case = lambda m: build_boxes("Suitcase", [((0, -.36, 0), (.22, .52, .66), m, .05, None), ((0, -.06, 0), (.08, .10, .24), "metalb", .02, None)] + [((0, -.36, s * .2), (.24, .54, .06), "oak", .02, None) for s in (-1, 1)])
    for a, m in ((milo, "red"), (girl, "kidtop"), (jax, "lilac"), (dave, "yellow")):
        hold(case(m), a, "Arm.L", (0, -.66, 0), (0, 0, 0), 1032, 1134)
    # --- the spinning top
    X = HILL
    P = (X + 1.25, -.7, 0)
    post = build_boxes("Post", lamp(X - 1.35, -3.0))
    show(post, 1134, 1236)
    baby("happy+hat", 1134, 1166, [(1134, P, C)], s=1.0, yaw=-14, arms=((1134, 16),), fwd=((1134, 60), (1146, 60), (1150, 20)), nod=((1134, 14), (1152, 8)))
    baby("laugh+hat", 1166, 1236, [(1166, P, C)], s=1.0, yaw=-14, arms=beat(1166, 1234, 5, 30, 120), nod=beat(1166, 1234, 5, -8, 4))
    top = [((0, 0, .10), (.10, .10, .24), "gold", .03, None)] + [((0, 0, .28 + k * .14), (w, w, .15), m, .04, None) for k, (w, m) in enumerate(((.34, "red"), (.62, "yellow"), (.80, "kidtop"), (.56, "red")))] + [((0, 0, .92), (.10, .10, .34), "gold", .03, None)] + [((.38, 0, .56), (.10, .20, .12), "white", .02, None)]
    tp = build_boxes("Top", top)
    tp.location = (X + .72, -3.0, 0)
    keys(tp, "rotation_euler", 2, [(1134, 0, L), (1148, 1.0, L), (1236, 90, C)])
    show(tp, 1134, 1236)
    q = random.Random(9)
    for k in range(9):                                           # the tornado
        R = .55 + k * .34
        o = build_boxes("Tornado", [((R * math.cos(a) * q.uniform(.9, 1.1), R * math.sin(a), q.uniform(-.2, .2)), (.5 + R * .28, .5 + R * .28, .62), q.choice(("stormy", "stormd", "wool")), .12, None) for a in (2 * math.pi * j / (8 + k) for j in range(8 + k))])
        keyvec(o, "location", [(f, (X + .3 + .35 * math.sin(f * .16 + k * .5) + (1.0 if f < 1158 else 0), 9.0 - .0 * k, .4 + k * .92), "SINE") for f in range(1154, 1240, 6)])
        keys(o, "rotation_euler", 2, [(1154, 0, L), (1236, 34 - k * 1.5, C)])
        grow(o, [(1154, .05, "BACK"), (1168, 1.0, C)])
        show(o, 1154, 1236)
    for k, m in enumerate(("red", "petal", "kidtop")):
        car = build_boxes("Fly_car", car_boxes(m))
        a0, R, z = k * 2.1, 3.3 + .3 * k, 2.2 + k * 1.9
        keyvec(car, "location", [(f, (X + .3 + R * math.cos(a0 + (f - 1164) * .13), 9.0 + R * math.sin(a0 + (f - 1164) * .13), z + .4 * math.sin(f * .2 + k)), L) for f in range(1164, 1238, 3)])
        for ax in (0, 2):
            keys(car, "rotation_euler", ax, [(1164, k, L), (1236, k + 9, C)])
        show(car, 1164, 1236)
    drops(("leaves", "path", "blade"), 60, 1166, 1, (X + 3.5, -1.0, 1.0), (X - 4.0, -1.5, 2.4), (.13, .13, .05), (.5, 2.0, 2.0), .8, 6, 16, 1166, 1236)
    # --- winter
    X = ICE
    baby("happy", 1236, 1250, [(1236, (X + .9, 4.6, -.4), C)], s=2.0, yaw=-6, arms=((1236, 14),), armr=((1236, 14),), fwd=((1236, 80),), nod=((1236, 6),))
    baby("sad", 1250, 1338, [(1250, (X + .9, 4.6, -.4), C)], s=2.0, yaw=-6, arms=((1250, 14),), fwd=((1250, 80), (1262, 10)), nod=((1250, 14), (1290, 22)), tilt=beat(1250, 1334, 4, -2, 2))
    cone = build_boxes("Cone", [((0, 0, .75 + k * .22), (1.55 - k * .17, 1.55 - k * .17, .24), "bread", .03, None) for k in range(8)] + [((0, 0, .45), (1.7, 1.7, .5), "scoop", .20, None)] + [((q.uniform(-.8, .8), q.uniform(-.7, .5), .16), (.8, .7, .34), "scoop", .12, None) for _ in range(6)] + [((q.uniform(-.7, .7), -.86, .3 + q.uniform(0, .3)), (.10, .06, .22), q.choice(("red", "yellow", "kidtop")), .02, None) for _ in range(9)])
    keyvec(cone, "location", [(1236, (X + .2, 1.4, 4.4), "SINE"), (1248, (X + .2, 1.4, 4.6), "QUAD"), (1256, (X + 1.0, -1.1, 0), C)])
    keys(cone, "rotation_euler", 1, [(1236, 3.0, "SINE"), (1248, 2.7, L), (1256, .12, C)])
    show(cone, 1236, 1338)
    dust(1256, (X + 1.0, -1.8, .2), 34, 2.8, .30, "scoop", 3)
    snow = build_boxes("Snow_ground", [((X, 1, 0), (40, 14, .16), "wool2", .02, None)] + [((X + q.uniform(-4, 4), q.uniform(-4.4, 3), .04 + .003 * k_), (q.uniform(.8, 2.0), q.uniform(.6, 1.2), .2), "wool2", .08, None) for k_ in range(20)])
    keys(snow, "location", 2, [(1262, -.32, "SINE"), (1290, .02, C)])
    show(snow, 1262, 1338)
    falling("Drop_snow", [[((0, 0, 0), (w, w, w), "wool2", .02, None)] for w in (.07, .10, .14)], 170, 1262, 1338, X, -4.6, 4.0, 4.0, 8.0, 34, 8, .1, False)
    hold(build_boxes("Scarf", [((0, .03, 0), (.62, .16, .62), "red", .05, None), ((.16, -.18, .30), (.16, .42, .08), "red", .03, None), ((.16, -.36, .30), (.17, .08, .09), "white", .02, None)]), milo, "Head", (0, 0, 0), (0, 0, 0), 1282, 1338)
    hold(build_boxes("Snow_cap", [((0, .60, 0), (.52, .12, .52), "wool2", .05, None)]), milo, "Head", (0, 0, 0), (0, 0, 0), 1306, 1338)
    # --- a new law
    X = STEPS
    P = (X + 1.05, 3.2, 0)
    baby("happy", 1338, 1362, [(1338, P, C)], s=1.9, yaw=-8, arms=((1338, 14),), nod=((1338, 6), (1350, 12)), tilt=((1338, 0), (1352, 8)))
    baby("sad", 1362, 1386, [(1362, P, C)], s=1.9, yaw=-8, arms=((1362, 14),), nod=((1362, 12), (1384, -14)), tilt=beat(1362, 1385, 3, -3, 3))
    baby("cry", 1386, 1440, [(1386, P, C)], s=1.9, yaw=-8, arms=beat(1386, 1438, 5, 30, 110), nod=beat(1386, 1438, 10, -14, -4))
    tears(1400, 1440, P[0], 1.7, 4.2, .85, 1.1, 1.6, -1.0)
    drops("screen", 12, 1386, 1, (P[0], 1.7, 4.2), (X + .6, -1.2, .1), (.30, .30, .30), (1.8, .6, 0), .8, 4, 14)
    storm("Storm", 1388, 1440, X, 4.0, 8.0, 8.0, 24, 9, s=1.2)
    rain(1392, 1440, X)
    bolt(1392, X - 2.6, 5.5, .5, 7.6, 1.2)
    bolt(1420, X + 3.6, 5.5, .5, 7.6, 1.2)
    law = build_boxes("Law", [((0, 0, 0), (.62, .04, .56), "white", .01, None), ((0, 0, .30), (.72, .10, .10), "oak", .03, None), ((0, 0, -.30), (.72, .10, .10), "oak", .03, None)] + [((0, -.03, .16 - k * .11), (.44, .02, .04), "shadow", .002, None) for k in range(4)])
    hold(law, mayor, "Torso", (0, .30, .62), (math.radians(90), 0, 0), 1338, 1388)
    l2 = build_boxes("Drop_law", [((0, 0, 0), (.62, .04, .56), "white", .01, None)])
    keyvec(l2, "location", [(1388, (X - .9, -4.0, 1.6), "SINE"), (1398, (X - .1, -3.9, 1.1), "SINE"), (1408, (X - .5, -4.0, .05), C)])
    keys(l2, "rotation_euler", 0, [(1388, 0, "SINE"), (1408, 1.57, C)])
    show(l2, 1388, 1440)
    hold(build_boxes("Top_hat", [((0, .47, 0), (.74, .06, .74), "shadow", .02, None), ((0, .70, 0), (.48, .44, .48), "shadow", .04, None), ((0, .54, 0), (.50, .10, .50), "gold", .02, None)]), mayor, "Head", (0, 0, 0), (0, 0, 0), 1338, 1440)


def build_particles():
    r = random.Random(11)
    zones = [((X - 5, X + 5, -4, 0, .4, 5), 14) for X in (PLAZA, ROOF, MARKET, FIELD, STUDIO, PLAY, LAKE, CANAL, AVENUE, OFFICE, GATE, HILL, ICE, STEPS)]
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
    S(0, PLAZA, -8.7, 2.0, .3, -2.4, 2.70, fs=10, shake=((0, 40, .12),)),
    S(60, PLAZA, -8.5, 2.0, .4, -2.4, 2.65, fs=10, shake=((68, 80, .16), (84, 96, .16))),
    S(120, ROOF, -8.4, 2.0, .3, -2.4, 2.55, fs=10, shake=((147, 164, .18),)),
    S(186, MARKET, -8.3, 2.0, .4, -2.4, 2.10, fs=10, shake=((213, 223, .16),)),
    S(252, FIELD, -8.4, 2.0, .4, -2.4, 2.25, fs=10, focus="jax", who=("jax@252-284", "soot@288-324"), shake=((285, 298, .16),)),
    S(324, STUDIO, -8.2, 2.0, .4, -2.4, 2.20, fs=10, focus="boss", who=("boss",)),
    S(384, PLAY, -8.2, 2.0, .4, -2.4, 2.20, fs=10),
    S(450, LAKE, -8.6, 2.1, .3, -2.4, 2.45, fs=10),
    S(504, PLAZA, -8.4, 2.0, .4, -2.4, 2.60, fs=10, focus="grandma", who=("grandma",)),
    S(558, PLAZA, -8.0, 2.0, .3, -2.4, 2.30, fs=10),
    S(612, PLAZA, -8.0, 2.0, .3, -2.4, 2.30, fs=10, who=("milo", "dave@632-678"), shake=((644, 650, .16), (653, 659, .16), (662, 668, .16))),
    S(678, PLAZA, -8.6, 2.0, -.1, -2.4, 2.68, fs=10),
    # the extra scenes of the TikTok version
    S(744, CANAL, -8.6, 2.1, .4, -2.4, 2.30, fs=10),
    S(840, AVENUE, -8.8, 2.1, .4, -2.4, 2.70, fs=10),
    S(936, OFFICE, -8.2, 2.0, .4, -2.4, 2.10, fs=10, focus="boss", who=("boss",)),
    S(1032, GATE, -8.4, 2.0, .4, -2.4, 2.20, fs=10),
    S(1134, HILL, -8.6, 2.0, .4, -2.4, 2.40, fs=10, focus="jax", who=("jax",)),
    S(1236, ICE, -8.4, 2.0, .4, -2.4, 2.20, fs=10, shake=((1255, 1268, .18),)),
    S(1338, STEPS, -8.5, 2.0, .4, -2.4, 2.45, fs=10, focus="mayor", who=("mayor",), shake=((1386, 1402, .12),)),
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
    mp4_settings(sc, out / "in_this_town_baby_weather.mp4")       # for Render Animation in the Blender window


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
    mp4 = out / f"in_this_town_baby_weather_{args.version}.mp4"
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
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "in_this_town_baby_weather.blend"))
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
