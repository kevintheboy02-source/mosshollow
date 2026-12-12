"""Mosshollow Town feet v3: one bespoke foot per character, built to the art-director spec
(BRIEF: out/mosshollow_town/FEET_SPEC_v3.md, 2026-12-09).

Every builder takes the same arguments as the v2 archetypes:
    build(mark, side, sign, x, y=0.0, z0=0.0, s=1.0)
Foot-local frame: u = lateral (+ = outward, away from the body midline), v = forward (toes),
z = up from the sole. Sole sits flush on z0. Heel ~v=-0.06, toes reach +v.
Chains: everything below the ankle -> "foot_<side>"; the single leg band -> "leg_<side>".
Colour budget: <= 3 hex colours below the ankle + <= 1 band colour (from the spec table).
"""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import lathe, oval, stroke
from mosshollow_town_feet import clay_mat, cloven_hoof, rain_boot


class Foot:
    def __init__(self, slug, mark, side, sign, x, y, z0, s, turnout_deg=0.0):
        self.slug, self.mark, self.side, self.sign = slug, mark, side, sign
        self.x, self.y, self.z0, self.s = x, y, z0, s
        self.t = math.radians(turnout_deg)
        self.chain, self.leg = "foot_" + side, "leg_" + side

    # ---- frames
    def uv(self, u, v):
        c, sn = math.cos(self.t), math.sin(self.t)
        return u * c + v * sn, -u * sn + v * c

    def P(self, u, v, z):
        uu, vv = self.uv(u, v)
        return Vector((self.x + self.sign * uu * self.s, self.y - vv * self.s, self.z0 + z * self.s))

    def yaw(self, local_deg=0.0):
        """World Z rotation that maps an object's +X axis onto local +u rotated by local_deg (toward +v)."""
        a = math.radians(local_deg)
        d0 = self.P(0, 0, 0)
        d1 = self.P(math.cos(a), math.sin(a), 0)
        return math.atan2(d1.y - d0.y, d1.x - d0.x)

    def m(self, label, hexc):
        return clay_mat(self.slug, label, hexc)

    def _finish(self, obj, mat, band=False):
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        return self.mark(obj, self.leg if band else self.chain)

    # ---- primitives
    def blob(self, name, c, r, mat, yaw_deg=0.0, detail=10, band=False):
        s = self.s
        # Create small so oval() keeps the authored low-poly detail, then scale to size (SUPPORT budget).
        obj = oval(name, self.P(*c), (.01, .01, .01), 0, 0, detail)
        obj.scale = (r[0] * s, r[1] * s, r[2] * s)
        obj.rotation_euler.z = self.yaw(yaw_deg)
        return self._finish(obj, mat, band)

    def tube(self, name, pts, radii, mat, sides=6, samples=2, caps=1, band=False):
        obj = stroke(name, [self.P(*p) for p in pts], [r * self.s for r in radii], 0, sides, samples, caps=caps)
        return self._finish(obj, mat, band)

    def ring(self, name, rings, mat, sides=12, samples=1, band=True, scallop=0.0, lobes=0):
        """rings: (z, ru, rv, cu, cv) in local units. Optional scalloped (lobed) rim."""
        s = self.s
        world = []
        for z, ru, rv, cu, cv in rings:
            p = self.P(cu, cv, z)
            world.append((p.z, ru * s, rv * s, p.x, p.y))
        obj = lathe(name, world, 0, sides, samples)
        if scallop and lobes:
            for vtx in obj.data.vertices:
                cx = sum(w[3] for w in world) / len(world)
                cy = sum(w[4] for w in world) / len(world)
                dx, dy = vtx.co.x - cx, vtx.co.y - cy
                ang = math.atan2(dy, dx)
                k = 1.0 + scallop * math.cos(lobes * ang)
                vtx.co.x, vtx.co.y = cx + dx * k, cy + dy * k
            obj.data.update()
        # Low cuffs ride the foot chain: on the shin chain they shear off the paw as a tilted disc when the foot rolls.
        if band and max(r[0] for r in rings) < .11:
            band = False
        return self._finish(obj, mat, band)

    def slab(self, name, outline, z_bot, z_top, mat):
        """Closed thin membrane (webbing) from a local (u, v) outline polygon."""
        s = self.s
        bm = bmesh.new()
        bot = [bm.verts.new(self.P(u, v, z_bot)) for u, v in outline]
        top = [bm.verts.new(self.P(u, v, z_top)) for u, v in outline]
        n = len(outline)
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        for f in me.polygons:
            f.use_smooth = True
        return self._finish(obj, mat)

    # ---- compound parts
    def toe(self, name, root, ang_deg, length, rad, mat, arch_deg=0.0, curl_deg=0.0, z_root=None, taper=0.8):
        """Capsule toe from root (u, v) along local angle (0 = straight forward, + = outward).
        Returns (tip_point_local, direction_local, tip_z). arch lifts the middle, curl bends the tip down."""
        a = math.radians(ang_deg)
        du, dv = math.sin(a), math.cos(a)
        zr = rad if z_root is None else z_root
        arch = math.radians(arch_deg)
        mid = (root[0] + du * length * .5, root[1] + dv * length * .5, zr + math.tan(arch) * length * .25)
        tip_z = max(rad * taper, zr - math.tan(math.radians(curl_deg)) * length * .35)
        tip = (root[0] + du * length, root[1] + dv * length, tip_z)
        self.tube(name, [(root[0], root[1], zr), mid, tip], [rad, rad * (0.5 + taper * 0.5), rad * taper], mat)
        return (tip[0], tip[1]), (du, dv), tip_z

    def claw(self, name, tip, d, tip_z, length, rad, mat, curve_deg=20.0, inward=0.0, tip_rad=0.35):
        """Rounded tapered claw continuing a toe and curving down by curve_deg."""
        du, dv = d
        cv = math.radians(curve_deg)
        p0 = (tip[0], tip[1], tip_z)
        p1 = (tip[0] + du * length * .55 - inward * length * .2, tip[1] + dv * length * .55,
              tip_z - math.sin(cv) * length * .25)
        p2 = (tip[0] + du * length - inward * length * .4, tip[1] + dv * length * math.cos(cv),
              max(rad * tip_rad * .6, tip_z - math.sin(cv) * length * .8))
        self.tube(name, [p0, p1, p2], [rad, rad * .7, rad * tip_rad], mat, sides=6, samples=2)

    def flat_nail(self, name, tip, d, tip_z, toe_rad, length, mat, width=1.0, height=.45):
        """Flat oval nail sitting on top of the toe tip (raccoon / mouse / goose)."""
        du, dv = d
        c = (tip[0] - du * length * .2, tip[1] - dv * length * .2, tip_z + toe_rad * .55)
        ang = math.degrees(math.atan2(dv, du)) - 90
        self.blob(name, c, (toe_rad * .75 * width, length * .55, toe_rad * height), mat, yaw_deg=ang, detail=6)

    def web(self, name, toes, frac, z_bot, z_top, mat, scallop=0.35):
        """Membrane between consecutive toes. toes: list of (root(u,v), tip(u,v))."""
        outline = []
        for (r, t) in toes:
            outline.append((r[0] + (t[0] - r[0]) * frac, r[1] + (t[1] - r[1]) * frac))
        pts = []
        for i, p in enumerate(outline):
            pts.append(p)
            if i < len(outline) - 1:
                q = outline[i + 1]
                mid = ((p[0] + q[0]) * .5, (p[1] + q[1]) * .5)
                r0 = toes[i][0]
                r1 = toes[i + 1][0]
                rm = ((r0[0] + r1[0]) * .5, (r0[1] + r1[1]) * .5)
                pts.append((mid[0] + (rm[0] - mid[0]) * scallop, mid[1] + (rm[1] - mid[1]) * scallop))
        back = [toes[-1][0], toes[0][0]]
        self.slab(name, pts + back, z_bot, z_top, mat)


def _toe_fan(f, n, spread_deg, root_v, root_w, base_ang=0.0):
    """Evenly spaced toe roots/angles across spread_deg (inner -> outer)."""
    out = []
    for i in range(n):
        k = (i / (n - 1) - .5) if n > 1 else 0.0
        out.append(((k * root_w, root_v), base_ang + k * spread_deg))
    return out


# ============================================================================ characters

def yarrow(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # KEEP: v2 cloven hoof, spec colours (hoof 4A3327, fetlock ring 8E6D4E).
    f = Foot("yarrow", mark, side, sign, x, y, z0, s)
    cloven_hoof(mark, side, sign, x, y, z0, s, mat_leg=f.m("fetlock", "8E6D4E"), mat_hoof=f.m("hoof", "4A3327"))


def ottilie_hush(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("ottilie_hush", mark, side, sign, x, y, z0, s, turnout_deg=10)
    toe_m, claw_m, puff_m = f.m("toe", "A98765"), f.m("talon", "3E322B"), f.m("featherpuff", "E8DCC8")
    f.blob("Owl sole cushion", (0, .0, .045), (.075, .080, .045), toe_m, detail=10)
    L, r = .15, .034
    for name, ang in (("Owl front toe", -17.5), ("Owl front toe", 17.5)):
        tip, d, tz = f.toe(name, (0, .02), ang, L, r, toe_m, arch_deg=15, curl_deg=15)
        f.claw("Owl talon", tip, d, tz, L * .4, r * .8, claw_m, curve_deg=30)
    for name, ang in (("Owl rear toe", 165), ("Owl rear toe", 195)):
        tip, d, tz = f.toe(name, (0, -.01), ang, L * .78, r * .92, toe_m, arch_deg=15, curl_deg=15)
        f.claw("Owl talon", tip, d, tz, L * .32, r * .75, claw_m, curve_deg=30)
    # v3.1: rounded, downward-soft feather puff (dome profile) instead of a flat disc; kept below the haunch.
    f.ring("Owl feather puff", [(.006, .07, .066, 0, .0), (.02, .105, .095, 0, .0), (.036, .112, .1, 0, .0),
                                (.052, .095, .086, 0, .0), (.066, .062, .058, 0, .0)],
           puff_m, sides=14, samples=2, scallop=.07, lobes=7)


def rook(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("rook", mark, side, sign, x, y, z0, s, turnout_deg=12)
    toe_m, pad_m, claw_m = f.m("toe", "4D597A"), f.m("pad", "687496"), f.m("talon", "232630")
    f.blob("Crow ankle knuckle", (0, 0, .05), (.048, .054, .05), toe_m, detail=10)
    L, r = .165, .026
    for k, ang in ((-1, -15), (0, 0), (1, 15)):
        tip, d, tz = f.toe("Crow toe", (k * .018, .02), ang, L * (1.08 if k == 0 else .95), r, toe_m, arch_deg=10)
        mu, mv = tip[0] - d[0] * L * .5, tip[1] - d[1] * L * .5
        f.blob("Crow knuckle", (mu, mv, r * 1.05), (r * 1.15, r * 1.25, r * 1.05), toe_m, detail=8)
        f.blob("Crow toe pad", (tip[0] - d[0] * .02, tip[1] - d[1] * .02, r * .55), (r * 1.0, r * 1.2, r * .55), pad_m, detail=8)
        f.claw("Crow talon", tip, d, tz, L * .32, r * .85, claw_m, curve_deg=25)
    tip, d, tz = f.toe("Crow hallux", (0, -.02), 180, L * .6, r * 1.05, toe_m)
    f.claw("Crow hallux talon", tip, d, tz, L * .28, r * .85, claw_m, curve_deg=25)
    # One feathered collar band low on the shank.
    f.ring("Crow feather collar", [(.075, .058, .060, 0, .0), (.098, .066, .068, 0, .0), (.118, .056, .058, 0, .0)],
           toe_m, sides=12, scallop=.06, lobes=8)


def kip(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("kip", mark, side, sign, x, y, z0, s, turnout_deg=8)
    toe_m, nail_m, cuff_m = f.m("toe", "EC7A34"), f.m("dartnail", "6E2C1B"), f.m("cuff", "3288C8")
    f.blob("Kingfisher heel", (0, 0, .04), (.042, .046, .04), toe_m, detail=10)
    L, r = .125, .022
    # Inner + middle toes fused for 70% of their length (a shared bridge), splitting at the tip.
    roots = ((-.012, .02), (.012, .02))
    for (ru, rv), ang in zip(roots, (-4, 4)):
        tip, d, tz = f.toe("Fused toe", (ru, rv), ang, L, r, toe_m)
        f.claw("Dart nail", tip, d, tz, L * .22, r * .8, nail_m, curve_deg=20)
    f.blob("Fused toe bridge", (0, .02 + L * .36, r * .95), (r * 1.55, L * .38, r * .9), toe_m, detail=8)
    tip, d, tz = f.toe("Outer toe", (.02, .015), 25, L * .9, r * .95, toe_m)
    f.claw("Dart nail", tip, d, tz, L * .2, r * .8, nail_m, curve_deg=20)
    tip, d, tz = f.toe("Kingfisher hallux", (0, -.015), 180, L * .42, r * .9, toe_m)
    f.claw("Dart nail", tip, d, tz, L * .18, r * .75, nail_m, curve_deg=20)
    f.ring("Kingfisher feather cuff", [(.055, .048, .050, 0, -.005), (.072, .056, .058, 0, -.005), (.088, .048, .050, 0, -.005)],
           cuff_m, sides=12)


def heron(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("heron", mark, side, sign, x, y, z0, s, turnout_deg=18)
    toe_m, nail_m = f.m("toe", "F3CF74"), f.m("quillnail", "8C6A2E")
    f.blob("Heron sole knot", (0, 0, .035), (.042, .046, .035), toe_m, detail=10)
    L, r = .26, .015
    tips = []
    for k, ang in ((-1, -20), (0, 0), (1, 20)):
        tip, d, tz = f.toe("Wading toe", (k * .012, .015), ang, L * (1.05 if k == 0 else .92), r, toe_m, taper=.85)
        f.claw("Quill nail", tip, d, tz, L * .2, r * .9, nail_m, curve_deg=5, tip_rad=.45)
        tips.append(((k * .012, .015), tip))
    tip, d, tz = f.toe("Rear wading toe", (0, -.015), 180, L * .55, r * .95, toe_m)
    f.claw("Quill nail", tip, d, tz, L * .12, r * .85, nail_m, curve_deg=5, tip_rad=.45)
    f.web("Basal notch web", tips, .15, .004, .014, toe_m, scallop=.2)
    f.ring("Heron ankle joint", [(.05, .036, .036, 0, 0), (.068, .044, .044, 0, 0), (.086, .036, .036, 0, 0)],
           toe_m, sides=10)


def zinnia(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("zinnia", mark, side, sign, x, y, z0, s, turnout_deg=22)
    toe_m, web_m, nail_m, cuff_m = f.m("toe", "F28C28"), f.m("web", "D96B1B"), f.m("paddlenail", "F2D2A9"), f.m("cuff", "D6D1C7")
    f.blob("Goose heel", (0, -.01, .045), (.07, .075, .045), toe_m, detail=12)
    L, r = .21, .034
    toes = []
    for k, ang in ((-1, -24), (0, 0), (1, 24)):
        root = (k * .03, .02)
        tip, d, tz = f.toe("Goose toe", root, ang, L * (1.05 if k == 0 else .95), r, toe_m, taper=.85)
        f.flat_nail("Paddle nail", tip, d, tz, r, L * .2, nail_m, width=1.15, height=.5)
        toes.append((root, tip))
    f.web("Goose web", toes, .9, .006, .022, web_m, scallop=.28)
    tip, d, tz = f.toe("Goose rear nub", (0, -.04), 180, .04, r * .7, toe_m, z_root=.05)
    f.ring("Goose feather cuff", [(.07, .062, .064, 0, -.01), (.092, .072, .074, 0, -.01), (.112, .062, .064, 0, -.01)],
           cuff_m, sides=12, scallop=.05, lobes=8)


def barnaby(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.78x paddle, 28 deg splay, web >= half toe height so it reads as one plush paddle; nails 30% shorter.
    f = Foot("barnaby", mark, side, sign, x, y, z0, s, turnout_deg=25)
    toe_m, web_m, nail_m = f.m("toe", "8C5A3C"), f.m("web", "5C3B29"), f.m("chiselnail", "3B281E")
    f.blob("Beaver heel bolster", (0, -.01, .05), (.072, .072, .05), toe_m, detail=12)
    L, r = .195, .036
    toes = []
    for (root, ang) in _toe_fan(f, 4, 28, .04, .12):
        tip, d, tz = f.toe("Beaver paddle toe", root, ang, L, r, toe_m, taper=.85)
        f.claw("Chisel nail", tip, d, tz, L * .154, r * .9, nail_m, curve_deg=15, tip_rad=.6)
        toes.append((root, tip))
    f.web("Beaver paddle web", toes, .85, .004, r * 1.15, web_m, scallop=.14)
    f.ring("Beaver fur fold", [(.04, .074, .082, 0, -.01), (.056, .082, .09, 0, -.01), (.072, .074, .082, 0, -.01)],
           toe_m, sides=12)


def ivy(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # KEEP: v2 rain boot, spec colours + butter-yellow pull loop at the back of the cuff.
    f = Foot("ivy", mark, side, sign, x, y, z0, s)
    rain_boot(mark, side, sign, x, y, z0, s, mat_boot=f.m("boot", "6BA6E5"), mat_trim=f.m("sole", "F4F1E8"))
    loop = [(-.02, -.105, .25), (-.022, -.13, .30), (0, -.142, .325), (.022, -.13, .30), (.02, -.105, .25)]
    obj = stroke("Boot pull loop", [Vector((x + sign * u * s, y - v * s, z0 + z * s)) for u, v, z in loop],
                 [.011 * s] * 5, 0, 6, 2, caps=1)
    f._finish(obj, f.m("pullloop", "F2CC59"))


def lottie(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: toes 15% shorter + 1.35x thicker, lush thicker web.
    f = Foot("lottie", mark, side, sign, x, y, z0, s, turnout_deg=30)
    toe_m, web_m, pad_m = f.m("toe", "7EA852"), f.m("web", "5E853A"), f.m("suction", "D8E89E")
    f.blob("Frog heel cushion", (0, -.01, .042), (.075, .085, .042), pad_m, detail=12)
    L, r = .23, .028
    toes = []
    fan = [((-.045, .04), -30), ((-.014, .05), -8), ((.018, .05), 12), ((.048, .04), 30)]
    for i, (root, ang) in enumerate(fan):
        ln = L * (.78 if i == 0 else 1.0)
        tip, d, tz = f.toe("Frog toe", root, ang, ln, r, toe_m, taper=.85)
        f.blob("Suction disc", (tip[0] + d[0] * .012, tip[1] + d[1] * .012, .02), (r * 1.4, r * 1.4, .02), pad_m, detail=10)
        toes.append((root, tip))
    f.web("Frog web", toes, .75, .004, .03, web_m, scallop=.42)


def thistle(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: toes 25% shorter, 22 deg splay, sunk deeper into the broad pad (heavy squat stompers).
    f = Foot("thistle", mark, side, sign, x, y, z0, s, turnout_deg=20)
    toe_m, web_m, cap_m = f.m("toe", "8D6F52"), f.m("webwart", "614F38"), f.m("toecap", "B89E6E")
    f.blob("Toad foot pad", (0, .02, .058), (.13, .12, .058), toe_m, detail=12)
    L, r = .075, .044
    toes = []
    for i, (root, ang) in enumerate([((-.055, .085), -11), ((0, .1), 0), ((.055, .085), 11), ((.1, .05), 26)]):
        tip, d, tz = f.toe("Stubby toad toe", root, ang, L * (.8 if i == 3 else 1.0), r * (.85 if i == 3 else 1.0), toe_m, taper=.95)
        f.blob("Callus toe cap", (tip[0] + d[0] * .01, tip[1] + d[1] * .01, r * .8), (r * .95, r * .8, r * .7), cap_m, detail=8)
        toes.append((root, tip))
    f.web("Toad semi web", toes[:3], .45, .004, .024, web_m, scallop=.3)
    f.blob("Digging tubercle", (-.1, .0, .03), (.032, .045, .03), cap_m, detail=8)
    for i, (u, v, z) in enumerate(((-.04, .03, .105), (.05, .0, .108), (.02, .07, .09), (-.07, -.03, .088))):
        f.blob("Toad wart", (u, v, z), (.014, .014, .012), web_m, detail=6)
    f.ring("Toad skin fold", [(.072, .112, .102, 0, .0), (.09, .115, .105, 0, .0), (.104, .098, .09, 0, .0)],
           toe_m, sides=12)


def vesper(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("vesper", mark, side, sign, x, y, z0, s, turnout_deg=28)
    toe_m, sole_m, gold_m = f.m("toe", "7A557A"), f.m("sole", "5C3D5C"), f.m("goldbead", "F2B42C")
    f.blob("Salamander palm", (0, .02, .05), (.10, .11, .05), toe_m, detail=12)
    f.blob("Salamander sole", (0, .02, .012), (.098, .108, .012), sole_m, detail=12)
    L, r = .165, .033
    for root, ang in _toe_fan(f, 4, 55, .09, .1):
        tip, d, tz = f.toe("Salamander toe", root, ang, L, r, toe_m, taper=.85)
        f.blob("Glass bead tip", (tip[0] + d[0] * .01, tip[1] + d[1] * .01, r * 1.05), (r * 1.25, r * 1.25, r * 1.05), gold_m, detail=10)
    for (u, v) in ((.06, .0), (.035, .07)):
        f.blob("Gold spot", (u, v, .095), (.02, .016, .008), gold_m, detail=8)
    f.ring("Salamander ankle ring", [(.06, .075, .08, 0, .0), (.075, .08, .085, 0, .0), (.09, .072, .076, 0, .0)],
           sole_m, sides=12)


def wick(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.65x length, 0.70x width; short soft toes (0.42x), 19 deg splay; slim wax drip collar.
    f = Foot("wick", mark, side, sign, x, y, z0, s, turnout_deg=-10)
    toe_m, web_m, wax_m = f.m("toe", "E58E80"), f.m("web", "D47266"), f.m("wax", "F2DFA8")
    f.blob("Newt foot", (0, .02, .042), (.055, .075, .042), toe_m, detail=12)
    L, r = .085, .024
    toes = []
    for root, ang in _toe_fan(f, 4, 19, .075, .06):
        tip, d, tz = f.toe("Soft newt toe", root, ang, L, r, toe_m, curl_deg=10, taper=.85)
        f.blob("Teardrop wax tip", (tip[0] + d[0] * .01, tip[1] + d[1] * .01, r * .85), (r * .75, r * 1.35, r * .75),
               wax_m, yaw_deg=math.degrees(math.atan2(d[1], d[0])) - 90, detail=8)
        toes.append((root, tip))
    f.web("Newt partial web", toes, .3, .003, .016, web_m, scallop=.4)
    if side == "L":
        f.ring("Melted wax collar", [(.066, .056, .059, 0, .01), (.072, .061, .064, 0, .01), (.078, .055, .058, 0, .01)],
               wax_m, sides=12, scallop=.09, lobes=5)
    else:
        for (u, v) in ((.015, .05), (-.02, .02)):
            f.blob("Wax droplet", (u, v, .08), (.014, .014, .01), wax_m, detail=8)


def juniper(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.75x width, 0.80x length; 4 toes fused side-by-side into one curved shovel pad, spade nails on the rim.
    f = Foot("juniper", mark, side, sign, x, y, z0, s, turnout_deg=35)
    fur_m, spade_m, palm_m = f.m("paw", "8E7F8A"), f.m("spadenail", "C9BEB1"), f.m("palm", "B88E8C")
    f.blob("Mole shovel paw", (0, .02, .06), (.108, .11, .06), fur_m, detail=14)
    f.blob("Mole palm bolster", (-.03, .02, .016), (.09, .095, .016), palm_m, detail=12)
    f.blob("Mole shovel pad", (0, .1, .036), (.1, .045, .036), fur_m, detail=12)
    L, r = .06, .034
    for root, ang in _toe_fan(f, 4, 12, .095, .11):
        tip, d, tz = f.toe("Mole fused toe", root, ang, L, r, fur_m, taper=.95)
        a = math.degrees(math.atan2(d[1], d[0])) - 90
        f.blob("Spade nail", (tip[0] + d[0] * .03, tip[1] + d[1] * .03, .018), (r * .95, .042, .015), spade_m, yaw_deg=a, detail=8)
    f.blob("Digging spur", (-.11, .02, .03), (.026, .04, .026), palm_m, detail=8)
    f.ring("Mole cuff fold", [(.07, .088, .09, 0, .0), (.082, .093, .095, 0, .0), (.094, .082, .084, 0, .0)], fur_m, sides=14)


def nana_clover(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.75x width/length, +20% plump; toes packed tight (12 deg), short steep trench claws; flour dots removed.
    f = Foot("nana_clover", mark, side, sign, x, y, z0, s, turnout_deg=12)
    paw_m, claw_m = f.m("paw", "4E3B30"), f.m("trenchclaw", "DEC7A0")
    f.blob("Badger paw", (0, .015, .075), (.105, .098, .075), paw_m, detail=14)
    L, r = .065, .04
    for root, ang in _toe_fan(f, 4, 12, .075, .12):
        tip, d, tz = f.toe("Badger toe", root, ang, L, r, paw_m, taper=.95)
        f.claw("Trench claw", tip, d, tz, .032, r * .62, claw_m, curve_deg=50, tip_rad=.5)
    f.ring("Badger toe-base band", [(.06, .092, .086, 0, .0), (.074, .097, .091, 0, .0), (.088, .088, .082, 0, .0)], paw_m, sides=14)


def quill(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.78x length; short toes (0.28x) tucked into the cushioned sole.
    f = Foot("quill", mark, side, sign, x, y, z0, s, turnout_deg=0)
    toe_m, sole_m, claw_m = f.m("toe", "9D8D7E"), f.m("sole", "7C7065"), f.m("walnutclaw", "473931")
    f.blob("Porcupine sole", (0, .02, .022), (.098, .117, .022), sole_m, detail=12)
    f.blob("Porcupine paw", (0, .02, .07), (.09, .105, .05), toe_m, detail=12)
    L, r = .062, .034
    for root, ang in _toe_fan(f, 4, 8, .1, .13):
        tip, d, tz = f.toe("Neat porcupine toe", root, ang, L, r, toe_m, arch_deg=15, z_root=.055, taper=.9)
        f.claw("Bark claw", tip, d, tz, .036, r * .72, claw_m, curve_deg=40, tip_rad=.45)
    f.ring("Fur crease ring", [(.062, .088, .094, 0, .0), (.076, .094, .1, 0, .0), (.09, .084, .09, 0, .0)], toe_m, sides=12)


def sorrel(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.70x length, 0.75x width; plump short toes (0.42x, 22 deg); claws 25% shorter, hugging the tips.
    f = Foot("sorrel", mark, side, sign, x, y, z0, s, turnout_deg=20)
    toe_m, pad_m, claw_m = f.m("toe", "E67A35"), f.m("pad", "F4B882"), f.m("cinnamonclaw", "6E3419")
    f.blob("Squirrel long foot", (0, .03, .05), (.06, .12, .05), toe_m, detail=12)
    f.blob("Squirrel heel pad", (0, -.05, .012), (.03, .045, .012), pad_m, detail=8)
    L, r = .085, .028
    for i, (root, ang) in enumerate(_toe_fan(f, 4, 22, .13, .075)):
        ln = L * (1.08 if i in (1, 2) else .92)
        tip, d, tz = f.toe("Springy squirrel toe", root, ang, ln, r, toe_m, arch_deg=20, z_root=.04, taper=.85)
        f.blob("Apricot toe pad", (tip[0], tip[1], r * .6), (r * 1.0, r * 1.15, r * .6), pad_m, detail=8)
        f.claw("Cinnamon claw", tip, d, tz, ln * .22, r * .7, claw_m, curve_deg=45, tip_rad=.4)


def posy(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.70x length, 15 deg splay, 1.2x plumper jellybean toes peeking from the fur cuff.
    f = Foot("posy", mark, side, sign, x, y, z0, s, turnout_deg=-5)
    skin_m, nail_m, puff_m = f.m("pinkskin", "E4A59C"), f.m("blushnail", "F7D7D2"), f.m("furpuff", "C99A6B")
    f.blob("Mouse foot", (0, .03, .038), (.058, .09, .038), skin_m, detail=12)
    L, r = .075, .017
    for root, ang in _toe_fan(f, 3, 15, .1, .05):
        tip, d, tz = f.toe("Jellybean mouse toe", root, ang, L, r, skin_m, curl_deg=10, taper=.9)
        f.blob("Toe bead", (tip[0], tip[1], r * .9), (r * 1.2, r * 1.2, r * .95), skin_m, detail=8)
        f.flat_nail("Nail dome", tip, d, tz, r, L * .18, nail_m, width=1.0, height=.5)
    tip, d, tz = f.toe("Grasping inner toe", (-.04, .05), -40, L * .6, r, skin_m, taper=.9)
    f.flat_nail("Nail dome", tip, d, tz, r, L * .14, nail_m)
    f.ring("Golden fur puff", [(.03, .07, .075, 0, .01), (.05, .085, .09, 0, .01), (.07, .07, .075, 0, .01)],
           puff_m, sides=12, scallop=.08, lobes=7)


def nettle(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("nettle", mark, side, sign, x, y, z0, s, turnout_deg=8)
    paw_m, pad_m, nail_m = f.m("paw", "452E24"), f.m("pad", "8F4F2E"), f.m("sootnail", "2A2629")
    f.blob("Fox paw", (0, .04, .06), (.085, .125, .06), paw_m, detail=12)
    f.blob("Fox heart pad", (0, .0, .01), (.05, .045, .01), pad_m, detail=8)
    L, r = .11, .03
    for i, (root, ang) in enumerate(_toe_fan(f, 4, 15, .13, .12)):
        ln = L * (1.0 if i in (1, 2) else .8)
        rv = root[1] + (.012 if i in (1, 2) else 0)
        tip, d, tz = f.toe("Fox oval toe", (root[0], rv), ang, ln, r, paw_m, arch_deg=10, taper=.95)
        f.blob("Fox toe pad", (tip[0], tip[1] - .005, .008), (r * .8, r * .9, .008), pad_m, detail=8)
        f.claw("Pebble nail", tip, d, tz, ln * .22, r * .6, nail_m, curve_deg=10, tip_rad=.5)
    f.ring("Fox stocking band", [(.05, .082, .12, 0, .02), (.064, .088, .126, 0, .02), (.078, .08, .115, 0, .02)], paw_m, sides=12)


def odo(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: 0.72x length, 0.78x width; short plump fingers (0.38x, 1.25x thick, 20 deg); thumb tucked to 35 deg.
    f = Foot("odo", mark, side, sign, x, y, z0, s, turnout_deg=20)
    dig_m, palm_m, nail_m = f.m("banditfinger", "4B4354"), f.m("palm", "8E869B"), f.m("ovalnail", "B8AFC4")
    f.blob("Raccoon palm", (0, .025, .045), (.078, .086, .045), palm_m, detail=10)
    L, r = .075, .024
    for root, ang in _toe_fan(f, 4, 20, .085, .1, base_ang=4):
        tip, d, tz = f.toe("Raccoon finger", root, ang, L, r, dig_m, arch_deg=12, taper=.88)
        f.flat_nail("Oval fingernail", tip, d, tz, r, L * .22, nail_m)
    tip, d, tz = f.toe("Raccoon thumb toe", (-.058, .045), -35, L * .7, r, dig_m, taper=.88)
    f.flat_nail("Oval fingernail", tip, d, tz, r, L * .18, nail_m)
    f.ring("Bandit cuff band", [(.07, .068, .072, 0, -.01), (.088, .076, .08, 0, -.01), (.106, .068, .072, 0, -.01)], dig_m, sides=12)


def mossback(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("mossback", mark, side, sign, x, y, z0, s, turnout_deg=15)
    skin_m, horn_m, moss_m = f.m("skin", "A3A073"), f.m("hornwedge", "A89968"), f.m("moss", "5A7D43")
    f.ring("Turtle pillar foot", [(.0, .15, .155, 0, .02), (.02, .162, .168, 0, .02), (.09, .145, .15, 0, .02),
                                  (.24, .124, .13, 0, .0)], skin_m, sides=14, samples=1, band=False)
    toes = []
    for root, ang in _toe_fan(f, 4, 35, .13, .17):
        a = math.radians(ang)
        d = (math.sin(a), math.cos(a))
        tip = (root[0] + d[0] * .05, root[1] + d[1] * .05)
        # Short toe embedded in the flared rim, capped by a low horn wedge.
        f.blob("Rim toe", (tip[0], tip[1], .032), (.045, .04, .032), skin_m, yaw_deg=math.degrees(math.atan2(d[1], d[0])) - 90, detail=6)
        f.blob("Horn wedge", (tip[0] + d[0] * .03, tip[1] + d[1] * .03, .018), (.04, .026, .018), horn_m,
               yaw_deg=math.degrees(math.atan2(d[1], d[0])) - 90, detail=6)
        toes.append((root, (tip[0] + d[0] * .02, tip[1] + d[1] * .02)))
    f.web("Pond web", toes, .4, .004, .03, moss_m, scallop=.0)
    # v3.1: soft rounded skin fold: flare pulled in ~30%, ends tucked inside the pillar so no sharp rim.
    f.ring("Wrinkle band", [(.034, .152, .157, 0, .02), (.054, .162, .167, 0, .02), (.07, .16, .165, 0, .02),
                            (.088, .143, .148, 0, .02)],
           skin_m, sides=10, scallop=.03, lobes=2)
    for (u, v, z) in (((.16, .0, .07),) if side == "R" else ((.16, .0, .07), (.15, .05, .055))):
        f.blob("Moss bead", (u, v, z), (.022, .022, .02), moss_m, detail=6)


def umber(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    # v3.1: paw 15% narrower for sleeker hooks.
    f = Foot("umber", mark, side, sign, x, y, z0, s, turnout_deg=22)
    toe_m, hook_m, heel_m = f.m("toe", "7D626E"), f.m("pewterhook", "C9C0D1"), f.m("heelpad", "4A3742")
    f.blob("Bat foot", (0, .0, .07), (.051, .075, .045), toe_m, detail=10)
    f.blob("Bat heel pad", (0, -.05, .05), (.03, .03, .03), heel_m, detail=8)
    L, r = .13, .017
    for root, ang in _toe_fan(f, 4, 10, .05, .072):
        u0, v0 = root
        # 115 deg C-hook: forward then down and back under; the curved knuckle is the ground contact.
        pts, rads = [], []
        for j in range(7):
            th = math.radians(115) * j / 6
            pts.append((u0 + math.sin(math.radians(ang)) * L * .5 * math.sin(th),
                        v0 + L * .5 * math.sin(th), .075 - L * .5 * (1 - math.cos(th)) + r))
            rads.append(r * (1 - .25 * j / 6))
        obj = stroke("Hanging toe", [f.P(*p) for p in pts[:5]], [q * s for q in rads[:5]], 0, 6, 1, caps=1)
        f._finish(obj, toe_m)
        hook = [pts[4], pts[5], pts[6], (pts[6][0], pts[6][1] - .022, pts[6][2] + .018)]
        obj = stroke("Crescent hook", [f.P(*p) for p in hook], [r * .8 * s, r * .65 * s, r * .45 * s, r * .3 * s], 0, 6, 1, caps=1)
        f._finish(obj, hook_m)
    f.ring("Bat ankle cuff", [(.095, .05, .055, 0, -.01), (.108, .054, .059, 0, -.01), (.12, .048, .053, 0, -.01)], heel_m, sides=12)


def xyla(mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    f = Foot("xyla", mark, side, sign, x, y, z0, s, turnout_deg=12)
    leg_m, cleat_m, lime_m = f.m("tarsus", "7F55AD"), f.m("cleat", "291F38"), f.m("lime", "92E03A")
    f.tube("Tarsus segment", [(0, -.01, .13), (0, .0, .1), (0, .01, .075)], [.04, .036, .032], leg_m, sides=8)
    f.blob("Tarsus bead", (0, .015, .062), (.034, .036, .03), leg_m, detail=8)
    L, r = .13, .022
    for ang in (-21, 21):
        tip, d, tz = f.toe("Tarsal prong", (0, .02), ang, L, r, leg_m, z_root=.06, curl_deg=25, taper=.8)
        f.claw("Caliper cleat", tip, d, tz, L * .55, r * .85, cleat_m, curve_deg=65,
               inward=(.4 if ang > 0 else -.4), tip_rad=.45)
    f.blob("Empodium bead", (0, .1, .03), (.018, .018, .016), lime_m, detail=8)
    f.ring("Racing cuff", [(.105, .066, .068, 0, .02), (.12, .076, .078, 0, .02), (.135, .066, .068, 0, .02)], lime_m, sides=12)


BUILDERS = {fn.__name__: fn for fn in (yarrow, ottilie_hush, rook, kip, heron, zinnia, barnaby, ivy, lottie, thistle,
                                       vesper, wick, juniper, nana_clover, quill, sorrel, posy, nettle, odo, mossback,
                                       umber, xyla)}


def build_feet(slug, mark, side, sign, x, y=0.0, z0=0.0, s=1.0):
    return BUILDERS[slug](mark, side, sign, x, y, z0, s)
