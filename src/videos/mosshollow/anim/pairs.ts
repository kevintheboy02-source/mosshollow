// F. Two-character interaction (clips 80-89).
// Pair convention (same as MotionTest): role a and role b each have their own anchor, facing each other, args.gap apart
// (default 0.9 m). In my anchor frame the partner's anchor sits at z = gap, turned 180 deg.
//  * Contacts (hands meeting, hands on the partner's back / chest / shoulder / armpits) are computed from the PARTNER's
//    evaluated body (same clip, other role) mapped into my anchor frame and then into my chest space, so they stay
//    locked for any pair of characters. args.other = the partner's CharInfo (defaults to mine).
//  * Both roles share one timeline: frames use args.tempo (default P.speed); give both partners the same tempo.
//  * Feet: a footstep planner keeps planted feet fixed in the anchor frame; root motion = the feet's centroid.
// The helpers exported at the top are shared with idles.ts.
import { CharInfo, Clip, Ctx, KeyPose, Layer, LocoCfg, Persona, add3, backOut, clamp, easeIn, easeIO, easeOut, key, lerp, loco, noise, smooth, stance, v3 } from "./core";
import type { V3 } from "../pose";

const CAT = "F. Interaction";
type Side = "L" | "R";
export type C4 = [number, number, number, number];

// ---------------------------------------------------------------- small math
const sub3 = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const rX = (v: V3, a: number): V3 => { const c = Math.cos(a), s = Math.sin(a); return [v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c]; };
const rY = (v: V3, a: number): V3 => { const c = Math.cos(a), s = Math.sin(a); return [v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c]; };
const rZ = (v: V3, a: number): V3 => { const c = Math.cos(a), s = Math.sin(a); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]]; };
/** rig euler (order YXZ: R = Ry Rx Rz), optionally scaled like the rig's partial spine rotations */
export const eulApply = (e: V3 | undefined, v: V3, k = 1): V3 => (e ? rY(rX(rZ(v, e[2] * k), e[0] * k), e[1] * k) : v);
export const eulInv = (e: V3 | undefined, v: V3, k = 1): V3 => (e ? rZ(rX(rY(v, -e[1] * k), -e[0] * k), -e[2] * k) : v);
/** 0 before a, smooth rise to 1 at m, smooth fall back to 0 at b */
export const bump = (u: number, a: number, m: number, b: number) => (u < m ? smooth((u - a) / Math.max(1e-6, m - a)) : 1 - smooth((u - m) / Math.max(1e-6, b - m)));
/** 0 before a, 1 on m0..m1, 0 after b */
export const win = (u: number, a: number, m0: number, m1: number, b: number) => (u < m0 ? smooth((u - a) / Math.max(1e-6, m0 - a)) : 1 - smooth((u - m1) / Math.max(1e-6, b - m1)));
/** periodic smooth noise in [-1, 1] over a loop phase (seamless at ph = 0/1) */
export const pnoise = (ph: number, seed: number) => {
  const h = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return (x - Math.floor(x)) * 2 * Math.PI; };
  const w = 2 * Math.PI * ph;
  return 0.55 * Math.sin(w + h(seed)) + 0.3 * Math.sin(2 * w + h(seed + 1)) + 0.15 * Math.sin(3 * w + h(seed + 2));
};
export const tempo = (P: Persona, a: any): number => a?.tempo ?? P.speed;

// ---------------------------------------------------------------- body geometry from CharInfo
/** belly-front depth from the spine axis (pear torsos, ~0.19 m on testman) */
export const dep = (ci: CharInfo) => ci.sx * 1.1 + 0.01;
/** upper-back surface depth */
export const backD = (ci: CharInfo) => ci.sx * 0.85 + 0.01;
/** head radii and the neck pivot height */
export const headR = (ci: CharInfo) => { const ry = Math.max(0.08, ci.H - ci.headY); return { rx: ry * 0.92, ry, rz: ry * 0.86, nY: ci.shY + 0.035 * (ci.H / 1.75) }; };
/** point on (margin m outside) the head along head-local dir (+z = face), in chest rest space, for head rotation hr */
export const headPt = (ci: CharInfo, hr: V3 | undefined, dir: V3, m = 0.03): V3 => {
  const { rx, ry, rz, nY } = headR(ci);
  const n = Math.hypot(dir[0], dir[1], dir[2]) || 1;
  const p: V3 = [(dir[0] / n) * (rx + m), ci.headY - nY + (dir[1] / n) * (ry + m), (dir[2] / n) * (rz + m)];
  return add3(eulApply(hr, p), [0, nY, 0]);
};
export const headC = (ci: CharInfo, hr: V3 | undefined): V3 => { const nY = headR(ci).nY; return add3(eulApply(hr, [0, ci.headY - nY, 0]), [0, nY, 0]); };

// spine chain: [pivot fraction of hip->shoulder, share of spineRot] for chest, spine2, spine1 (rig: 0.35 / 0.35 / 0.3)
const SPINE: [number, number][] = [[0.834, 0.35], [0.639, 0.35], [0.309, 0.3]];
/** chest-rest-space point -> character space, for a layer's hipOff / hipRot / spineRot (mirrors the rig's FK) */
export const chestToChar = (ci: CharInfo, l: Layer, p: V3): V3 => {
  let q = p; const span = ci.shY - ci.hipY;
  for (const [f, k] of SPINE) { const piv: V3 = [0, ci.hipY + f * span, 0]; q = add3(eulApply(l.spineRot, sub3(q, piv), k), piv); }
  const hp: V3 = [0, ci.hipY, 0];
  q = add3(eulApply(l.hipRot, sub3(q, hp)), hp);
  return add3(q, l.hipOff ?? [0, 0, 0]);
};
export const charToChest = (ci: CharInfo, l: Layer, p: V3): V3 => {
  let q = sub3(p, l.hipOff ?? [0, 0, 0]); const span = ci.shY - ci.hipY;
  const hp: V3 = [0, ci.hipY, 0];
  q = add3(eulInv(l.hipRot, sub3(q, hp)), hp);
  for (let i = SPINE.length - 1; i >= 0; i--) { const [f, k] = SPINE[i]; const piv: V3 = [0, ci.hipY + f * span, 0]; q = add3(eulInv(l.spineRot, sub3(q, piv), k), piv); }
  return q;
};
/** character-space point -> my anchor frame (squash, tumble about tumbleY, root yaw + offset) */
export const charToAnchor = (ci: CharInfo, l: Layer, p: V3): V3 => {
  const s = l.squash ?? 1; let q: V3 = [p[0] / Math.sqrt(s), p[1] * s, p[2] / Math.sqrt(s)];
  if (l.tumble) { const piv: V3 = [0, l.tumbleY ?? ci.hipY, 0]; q = add3(eulApply(l.tumble, sub3(q, piv)), piv); }
  const r = l.root ?? [0, 0, 0, 0];
  return add3(rY(q, r[3]), [r[0], r[1], r[2]]);
};
export const anchorToChar = (ci: CharInfo, l: Layer, p: V3): V3 => {
  const r = l.root ?? [0, 0, 0, 0];
  let q = rY(sub3(p, [r[0], r[1], r[2]]), -r[3]);
  if (l.tumble) { const piv: V3 = [0, l.tumbleY ?? ci.hipY, 0]; q = add3(eulInv(l.tumble, sub3(q, piv)), piv); }
  const s = l.squash ?? 1;
  return [q[0] * Math.sqrt(s), q[1] / s, q[2] * Math.sqrt(s)];
};
/** anchor-frame point -> chest rest space of layer l (where hand targets live) */
export const toChest = (ci: CharInfo, l: Layer, p: V3): V3 => charToChest(ci, l, anchorToChar(ci, l, p));

// ---------------------------------------------------------------- key() with squash
/** core key() treats a squash delta as 1 + d (a key with squash -0.02 renders at ~1.98x). This keys squash as a plain
 *  offset from 1 on its own track (same segment / ease / exag), and everything else through key(). */
export const kq = (base: Layer, keys: KeyPose[], u: number, exag = 1): Layer => {
  const l = key(base, keys.map((k) => { const d = { ...k.d }; delete d.squash; return { ...k, d }; }), u, exag);
  let i = 0; while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  const t = a === b ? 0 : (b.ease ?? easeIO)(clamp((u - a.u) / Math.max(1e-6, b.u - a.u)));
  const sq = lerp(a.d.squash ?? 0, b.d.squash ?? 0, t) * exag;
  return { ...l, squash: (base.squash ?? 1) + sq };
};

// ---------------------------------------------------------------- key tracks for absolute targets
export type TK = { u: number; p: V3; ease?: (t: number) => number };
/** interpolate absolute targets (all keys in the same space); the arriving key's ease shapes each segment */
export const trk = (keys: TK[], u: number): V3 => {
  let i = 0; while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  if (a === b || u <= a.u) return a.p;
  return v3(a.p, b.p, (b.ease ?? easeIO)(clamp((u - a.u) / Math.max(1e-6, b.u - a.u))));
};
export const trkC = (keys: { u: number; v: C4 }[], u: number): C4 => {
  let i = 0; while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  if (a === b || u <= a.u) return a.v;
  const t = easeIO(clamp((u - a.u) / Math.max(1e-6, b.u - a.u)));
  return a.v.map((x, j) => lerp(x, b.v[j], t)) as C4;
};
export const mx = (p: V3): V3 => [-p[0], p[1], p[2]];
/** one-shot drift so held poses never go dead */
export const drift = (l: Layer, t: number, seed: number, a = 1): Layer => ({ ...l,
  spineRot: add3(l.spineRot ?? [0, 0, 0], [noise(t * 0.9, seed) * 0.01 * a, noise(t * 0.7, seed + 2) * 0.016 * a, noise(t * 0.6, seed + 4) * 0.008 * a]),
  headRot: add3(l.headRot ?? [0, 0, 0], [noise(t * 1.1, seed + 5) * 0.018 * a, noise(t * 0.8, seed + 6) * 0.03 * a, noise(t * 0.9, seed + 7) * 0.012 * a]),
});

// ---------------------------------------------------------------- footstep planner (anchor frame)
export type Step = { s: Side; u0: number; u1: number; z: number; x?: number; yaw?: number; lift?: number };
export type FootW = { x: number; z: number; yaw: number; y: number; pitch: number; air: number };
/** world (anchor-frame) feet at u: planted on the last target, or swinging (eased, lifted, toe-off / heel) between two */
export const feetW = (ci: CharInfo, steps: Step[], u: number, init?: Partial<Record<Side, [number, number, number]>>): Record<Side, FootW> => {
  const o = {} as Record<Side, FootW>;
  for (const sd of ["L", "R"] as const) {
    const g = sd === "L" ? 1 : -1;
    let [x, z, yaw] = init?.[sd] ?? [g * (ci.hx + 0.012), 0, 0];
    let y = 0, pitch = 0, air = 0;
    for (const st of steps) {
      if (st.s !== sd) continue;
      const tx = st.x ?? x, ty = st.yaw ?? yaw;
      if (u >= st.u1) { x = tx; z = st.z; yaw = ty; continue; }
      if (u > st.u0) {
        const w = (u - st.u0) / (st.u1 - st.u0), e = easeIO(w), backward = st.z < z - 0.02;
        air = Math.sin(Math.PI * w);
        y = air * (st.lift ?? 0.06) * (ci.leg / 0.6);
        pitch = backward ? 0.3 * air : (w < 0.4 ? 0.4 * Math.sin((w / 0.4) * Math.PI) : 0) - (w > 0.6 ? 0.28 * Math.sin(((w - 0.6) / 0.4) * Math.PI) : 0);
        x = lerp(x, tx, e); z = lerp(z, st.z, e); yaw = lerp(yaw, ty, e);
      }
      break;
    }
    o[sd] = { x, z, yaw, y, pitch, air };
  }
  return o;
};
export const centroid = (F: Record<Side, FootW>): [number, number] => [(F.L.x + F.R.x) / 2, (F.L.z + F.R.z) / 2];
/** write feet (anchor -> character space), knee poles, root, and shift the hips over the planted foot */
export const plant = (l: Layer, ci: CharInfo, F: Record<Side, FootW>, root: [number, number, number, number]): Layer => {
  const o: any = { ...l };
  for (const sd of ["L", "R"] as const) {
    const g = sd === "L" ? 1 : -1, f = F[sd];
    const p = rY([f.x - root[0], 0, f.z - root[2]], -root[3]), fy = f.yaw - root[3];
    o["foot" + sd] = [p[0], ci.ankle + f.y + Math.max(0, f.pitch) * 0.035, p[2]];
    o["footYaw" + sd] = fy;
    o["footPitch" + sd] = (o["footPitch" + sd] ?? 0) + f.pitch;
    o["knee" + sd] = [p[0] + g * 0.05 + Math.sin(fy) * 0.9, ci.hipY * 0.6, p[2] + Math.cos(fy) * 0.9];
  }
  const s = ci.H / 1.75;
  o.hipOff = add3(o.hipOff ?? [0, 0, 0], [(F.R.air - F.L.air) * 0.022 * s, 0.008 * s * Math.max(F.L.air, F.R.air), 0]);
  o.root = root;
  return o;
};

// ---------------------------------------------------------------- pair framework
export type Role = { ci: CharInfo; o: CharInfo; D: number; b: boolean; s: number; k: number; X: number; P: Persona; u: number };
export const roleOf = (c: Ctx): Role => ({ ci: c.ci, o: c.args?.other ?? c.ci, D: c.args?.gap ?? 0.9, b: c.args?.role === "b", s: c.ci.H / 1.75, k: c.ci.leg / 0.6, X: c.P.exag, P: c.P, u: c.u });
const swapCtx = (c: Ctx): Ctx => ({ ...c, ci: c.args?.other ?? c.ci, args: { ...(c.args ?? {}), role: c.args?.role === "b" ? "a" : "b", other: c.ci } });
/** partner chest-space point -> my anchor frame (partner's anchor: z = gap, turned 180 deg) */
export const fromPartner = (R: Role, pl: Layer, p: V3): V3 => { const q = charToAnchor(R.o, pl, chestToChar(R.o, pl, p)); return [-q[0], q[1], R.D - q[2]]; };

type PairDef = { id: number; name: string; n: number; loop?: boolean; blendIn: number; blendOut: number; keys: string[]; params: (keyof Persona)[]; travel?: boolean;
  body: (c: Ctx, R: Role) => Layer; hands?: (c: Ctx, R: Role, l: Layer, partner: () => Layer) => Layer };
const pairClip = (d: PairDef): Clip => ({
  id: d.id, name: d.name, cat: CAT, pair: true, loop: d.loop ?? false, blendIn: d.blendIn, blendOut: d.blendOut, keys: d.keys, params: d.params, travel: d.travel,
  frames: (P, a) => Math.max(1, Math.round(d.n / tempo(P, a))),
  eval: (c) => {
    const R = roleOf(c), l = d.body(c, R);
    if (!d.hands) return l;
    let pl: Layer | null = null;
    const partner = () => { if (!pl) { const pc = swapCtx(c); pl = d.body(pc, roleOf(pc)); } return pl; };
    return d.hands(c, R, l, partner);
  },
});
const hset = (l: Layer, side: Side, p: V3, curl?: C4, elbow?: V3): Layer => {
  const o: any = { ...l }; o["hand" + side] = p; if (curl) o["curl" + side] = curl; if (elbow) o["elbow" + side] = elbow; return o;
};
const OPEN: C4 = [0.05, 0.04, 0.05, 0.08];
const GRIP: C4 = [0.55, 0.6, 0.65, 0.7];
const FIST: C4 = [0.9, 0.95, 0.95, 1];
const POINT: C4 = [0.75, 0.02, 0.9, 0.95];
const P_PAIR: (keyof Persona)[] = ["speed", "exag", "weight", "posture"];

// ================================================================ clips
// 80 handshake: settle, little step in, hand arcs up and meets the partner's at the midline, 3 pumps, release (arc down), step back
const HANDSHAKE = pairClip({ id: 80, name: "handshake", n: 78, blendIn: 8, blendOut: 10, travel: true, params: P_PAIR,
  keys: ["eye contact (settle)", "anticipation (hand back)", "step + reach (arc)", "clasp (overshoot)", "pump x3", "release (arc down)", "step back, settle"],
  body: (c, R) => {
    const { ci, o, D, s, u, X } = R;
    const st = clamp((D - (ci.arm + o.arm) * 0.55) / 2, 0, 0.25 * s);
    const F = feetW(ci, [{ s: "R", u0: 0.12, u1: 0.3, z: 2 * st }, { s: "R", u0: 0.84, u1: 0.97, z: 0 }], u);
    const pw = clamp((u - 0.4) / 0.34), pump = u > 0.4 && u < 0.74 ? Math.sin(pw * Math.PI * 6) * Math.sqrt(Math.sin(pw * Math.PI)) : 0;
    let l = kq(stance(ci, R.P), [
      { u: 0, d: {} },
      { u: 0.1, d: { hipOff: [0, -0.012, -0.015], spineRot: [-0.05, -0.06, 0], headRot: [-0.08, 0.03, 0.05], handL: [0.0, 0.0, -0.03] } },
      { u: 0.3, d: { hipOff: [0, -0.022, 0.02], spineRot: [0.1, 0.12, 0], headRot: [-0.06, -0.06, 0.03], handL: [0.01, 0.02, 0.05] } },
      { u: 0.38, d: { hipOff: [0, -0.03, 0.025], spineRot: [0.14, 0.16, 0], headRot: [-0.1, -0.1, 0.07], handL: [0.02, 0.03, 0.06], squash: -0.02 }, ease: backOut },
      { u: 0.74, d: { hipOff: [0, -0.024, 0.02], spineRot: [0.11, 0.13, 0], headRot: [-0.07, -0.08, 0.09], handL: [0.02, 0.02, 0.05] } },
      { u: 0.86, d: { hipOff: [0, -0.012, 0], spineRot: [0.01, 0.03, 0], headRot: [-0.06, 0, 0.04] } },
      { u: 1, d: {} }], u, X);
    l = { ...l, hipOff: add3(l.hipOff!, [0, pump * 0.008 * s * R.P.weight, 0]), headRot: add3(l.headRot!, [pump * 0.035 * X, 0, 0]) };
    l = drift(l, c.t, R.b ? 21 : 11, 0.7);
    const [x, z] = centroid(F);
    return plant(l, ci, F, [x, 0, z, 0]);
  },
  hands: (c, R, l) => {
    const { ci, o, D, s, u, X } = R;
    const s0 = stance(ci, R.P), sR = s0.handR as V3;
    const pw = clamp((u - 0.4) / 0.34), pump = u > 0.4 && u < 0.74 ? Math.sin(pw * Math.PI * 6) * Math.sqrt(Math.sin(pw * Math.PI)) : 0;
    const yM = (ci.shY - ci.ua + o.shY - o.ua) / 2 + 0.05 * s;
    const W = (p: V3) => toChest(ci, l, p);
    const meet: V3 = [-0.03 * s, yM + pump * 0.06 * s * X, D / 2 - 0.035 * s];
    const hr = trk([
      { u: 0, p: sR },
      { u: 0.12, p: add3(sR, [-0.04, 0.02, -0.07]) },
      { u: 0.29, p: W([-ci.sx * 0.55, yM + 0.12 * s, D * 0.3]) },
      { u: 0.37, p: W(meet), ease: easeOut },
      { u: 0.77, p: W(meet) },
      { u: 0.88, p: [-ci.sx - 0.03, ci.shY - ci.arm * 0.72, 0.16] },
      { u: 1, p: sR }], u);
    const cr = trkC([{ u: 0, v: s0.curlR as C4 }, { u: 0.24, v: OPEN }, { u: 0.36, v: [0.15, 0.12, 0.12, 0.15] }, { u: 0.41, v: GRIP }, { u: 0.78, v: GRIP }, { u: 0.85, v: [0.1, 0.1, 0.15, 0.2] }, { u: 1, v: s0.curlR as C4 }], u);
    return hset(l, "R", hr, cr, [-ci.sx - 0.5, ci.shY - 0.35, -0.3]);
  },
});

// 81 high five: crouch + wind up (hand back high), swing over the top, palms SLAP at the midline (squash, toes),
// recoil, follow through down and out, settle
const HIGH_FIVE = pairClip({ id: 81, name: "high five", n: 56, blendIn: 6, blendOut: 10, travel: true, params: ["speed", "exag", "weight", "bounce"],
  keys: ["anticipation (crouch, hand back high)", "swing over the top", "SLAP (squash, on toes)", "recoil", "follow-through (down, out)", "settle"],
  body: (c, R) => {
    const { ci, s, u, X, P, k } = R;
    const F = feetW(ci, [{ s: "L", u0: 0.16, u1: 0.32, z: 0.1 * k }, { s: "L", u0: 0.62, u1: 0.8, z: 0 }], u);
    let l = kq(stance(ci, P), [
      { u: 0, d: {} },
      { u: 0.2, d: { hipOff: [0, -0.05 * P.weight, -0.02], hipRot: [0, -0.06, 0], spineRot: [-0.08, -0.22, 0.04], headRot: [-0.05, 0.18, 0], handL: [0.06, 0.1, 0.16] }, ease: easeOut },
      { u: 0.33, d: { hipOff: [0, 0.0, 0.03], hipRot: [0, 0.05, 0], spineRot: [0.08, 0.2, -0.03], headRot: [-0.12, -0.12, 0.04], handL: [0.04, 0.02, -0.08] }, ease: easeIn },
      { u: 0.36, d: { hipOff: [0, 0.008, 0.035], hipRot: [0, 0.06, 0], spineRot: [0.1, 0.22, -0.04], headRot: [-0.15, -0.14, 0.05], handL: [0.05, 0.04, -0.1], squash: -0.035 }, ease: easeOut },
      { u: 0.44, d: { hipOff: [0, 0.0, 0.02], spineRot: [0.04, 0.14, 0], headRot: [-0.1, -0.08, 0.02], handL: [0.04, 0.02, -0.04], squash: 0.02 } },
      { u: 0.62, d: { hipOff: [0, -0.025, 0], spineRot: [-0.03, 0.02, 0], headRot: [-0.04, 0, 0.06], handL: [0.0, 0.03, 0.04] }, ease: easeOut },
      { u: 0.8, d: { hipOff: [0, -0.006, 0], spineRot: [0.015, 0, 0], headRot: [0.02, 0, -0.02] } },
      { u: 1, d: {} }], u, X);
    const toes = bump(u, 0.27, 0.36, 0.5) * P.bounce;
    l = drift(l, c.t, R.b ? 22 : 12, 0.6);
    const [x, z] = centroid(F);
    const o: any = plant(l, ci, F, [x, 0, z, 0]);
    o.hipOff = add3(o.hipOff, [0, 0.016 * toes * s, 0]);
    for (const sd of ["L", "R"]) { o["footPitch" + sd] += 0.35 * toes; o["foot" + sd] = add3(o["foot" + sd], [0, 0.016 * toes * s, 0]); o["toe" + sd] = -0.3 * toes; }
    return o;
  },
  hands: (c, R, l) => {
    const { ci, o, D, s, u } = R;
    const s0 = stance(ci, R.P), sR = s0.handR as V3;
    const yH = (ci.shY + ci.ua * 0.8 + o.shY + o.ua * 0.8) / 2;
    const W = (p: V3) => toChest(ci, l, p);
    const meet: V3 = [0, yH, D / 2 - 0.03 * s];
    const hr = trk([
      { u: 0, p: sR },
      { u: 0.2, p: [-ci.sx - 0.18 * s, ci.shY + 0.18 * s, -0.1 * s], ease: easeOut },
      { u: 0.3, p: [-ci.sx * 0.75, ci.shY + ci.ua * 0.95, 0.14 * s] },
      { u: 0.36, p: W(meet), ease: easeIn },
      { u: 0.42, p: W(add3(meet, [0, 0.02 * s, -0.06 * s])), ease: easeOut },
      { u: 0.62, p: [-ci.sx - 0.16 * s, ci.shY - 0.12 * s, 0.12 * s] },
      { u: 0.82, p: [-ci.sx - 0.08, ci.shY - ci.arm * 0.85, 0.06] },
      { u: 1, p: sR }], u);
    const cr = trkC([{ u: 0, v: s0.curlR as C4 }, { u: 0.18, v: [0, 0, 0, 0] }, { u: 0.46, v: [0, 0, 0, 0] }, { u: 0.7, v: s0.curlR as C4 }, { u: 1, v: s0.curlR as C4 }], u);
    const o2 = hset(l, "R", hr, cr, [-ci.sx - 0.6, ci.shY - 0.2, -0.2]);
    return { ...o2, spreadR: 0.8 * bump(u, 0.12, 0.3, 0.55) };
  },
});

// 82 hug: open arms wide (anticipation), two steps in, wrap (a high around the shoulders, b low around the waist),
// heads pass cheek to cheek, squeeze + rock together, release, step back a little
const HUG = pairClip({ id: 82, name: "hug", n: 104, blendIn: 8, blendOut: 12, travel: true, params: P_PAIR,
  keys: ["arms open wide (chest up)", "step in x2", "wrap (squeeze, overshoot)", "rock together x2", "release (arms slide off)", "step back, settle"],
  body: (c, R) => {
    const { ci, o, D, s, u, X, b } = R;
    const Dh = dep(ci) + dep(o) + 0.05 * s, st = Math.max(0, (D - Dh) / 2), side = 0.05 * s, fx = ci.hx + 0.012;
    const F = feetW(ci, [
      { s: "L", u0: 0.16, u1: 0.3, z: st * 1.05, x: fx + side },
      { s: "R", u0: 0.27, u1: 0.41, z: st * 0.95, x: -fx + side },
      { s: "R", u0: 0.8, u1: 0.9, z: st * 0.35, x: -fx },
      { s: "L", u0: 0.87, u1: 0.97, z: st * 0.4, x: fx }], u);
    const rk = Math.sin(((u - 0.45) / 0.32) * Math.PI * 4) * win(u, 0.43, 0.48, 0.72, 0.78);
    const sq = Math.sin(((u - 0.45) / 0.32) * Math.PI * 2) ** 2 * win(u, 0.43, 0.48, 0.72, 0.78);
    let l = kq(stance(ci, R.P), [
      { u: 0, d: {} },
      { u: 0.12, d: { hipOff: [0, -0.01, -0.02], spineRot: [-0.1, 0, 0], headRot: [-0.12, 0, 0] }, ease: easeOut },
      { u: 0.3, d: { hipOff: [0, -0.015, 0.02], spineRot: [0.04, 0, 0], headRot: [-0.05, 0.1, -0.05] } },
      { u: 0.43, d: { hipOff: [0.03, -0.03, 0.03], spineRot: [0.12, 0.05, -0.1], headRot: [0.05, 0.4, -0.25], squash: -0.03 }, ease: backOut },
      { u: 0.76, d: { hipOff: [0.03, -0.025, 0.03], spineRot: [0.1, 0.05, -0.1], headRot: [0.08, 0.42, -0.28] } },
      { u: 0.86, d: { hipOff: [0, -0.012, -0.01], spineRot: [-0.03, 0, 0], headRot: [-0.06, 0, 0.04] } },
      { u: 1, d: {} }], u, X);
    l = { ...l, spineRot: add3(l.spineRot!, [0, 0, (b ? -1 : 1) * rk * 0.05 * X]), squash: (l.squash ?? 1) - 0.012 * sq, hipOff: add3(l.hipOff!, [0, 0.006 * sq, 0]) };
    l = drift(l, c.t, b ? 23 : 13, 0.5);
    const [x, z] = centroid(F);
    return plant(l, ci, F, [x, 0, z, 0]);
  },
  hands: (c, R, l, partner) => {
    const { ci, o, s, u, b } = R;
    const pl = partner(), so = o.H / 1.75;
    const s0 = stance(ci, R.P);
    const W = (p: V3) => toChest(ci, l, p);
    let out: Layer = l;
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1;                     // my side; my R hand goes round the partner's LEFT side (partner x > 0)
      const pg = -g;
      const yb = b ? o.hipY + 0.3 * (o.shY - o.hipY) : o.shY - 0.1 * so;
      const onBack = W(fromPartner(R, pl, [pg * 0.12 * so, yb, -(b ? dep(o) * 0.9 : backD(o)) - 0.03]));
      const atSide = W(fromPartner(R, pl, [pg * (o.sx + 0.16 * so), yb + 0.03, 0.02]));
      const open: V3 = b ? [g * (ci.sx + 0.32 * s), ci.shY - 0.2 * s, 0.2 * s] : [g * (ci.sx + 0.4 * s), ci.shY + 0.12 * s, 0.12 * s];
      const sH = (sd === "L" ? s0.handL : s0.handR) as V3;
      const p = trk([
        { u: 0, p: sH },
        { u: 0.12, p: open, ease: easeOut },
        { u: 0.3, p: add3(open, [0, -0.04 * s, 0.1 * s]) },
        { u: 0.39, p: atSide },
        { u: 0.44, p: onBack, ease: easeOut },
        { u: 0.76, p: onBack },
        { u: 0.83, p: atSide },
        { u: 0.9, p: [g * (ci.sx + 0.22 * s), ci.shY - 0.36 * s, 0.16 * s] },
        { u: 1, p: sH }], u);
      const cr = trkC([{ u: 0, v: s0.curlL as C4 }, { u: 0.12, v: OPEN }, { u: 0.38, v: OPEN }, { u: 0.45, v: [0.3, 0.38, 0.42, 0.48] }, { u: 0.76, v: [0.3, 0.38, 0.42, 0.48] }, { u: 0.86, v: OPEN }, { u: 1, v: s0.curlL as C4 }], u);
      const ew = win(u, 0.05, 0.14, 0.86, 0.96);
      const el: V3 = v3((sd === "L" ? s0.elbowL : s0.elbowR) as V3, b ? [g * (ci.sx + 0.6), ci.shY - 0.45, 0.1] : [g * (ci.sx + 0.7), ci.shY + 0.15, 0.0], ew);
      out = hset(out, sd, p, cr, el);
    }
    return out;
  },
});

// 83 shove: a winds up (hands cocked at the chest), lunges and shoves (palms on b's chest, follows through), recovers
// to a fists-on-hips "hmph"; b is hit (chest back, arms fly, head whips), staggers back 4 steps windmilling, catches
// balance (overshoot forward) and glares
const SHOVE = pairClip({ id: 83, name: "shove", n: 66, blendIn: 6, blendOut: 10, travel: true, params: P_PAIR,
  keys: ["a: wind-up (hands cocked) / b: unaware", "SHOVE contact (a lunges, b's chest pushed)", "a follow-through / b arms fly, head whips", "b staggers back x4 (windmill)", "b catches balance (overshoot)", "a: fists on hips, b: glare"],
  body: (c, R) => {
    const { ci, u, X, b, k, s } = R;
    if (!b) {
      const F = feetW(ci, [{ s: "R", u0: 0.14, u1: 0.27, z: 0.22 * k, lift: 0.05 }, { s: "L", u0: 0.52, u1: 0.66, z: 0.22 * k }], u);
      let l = kq(stance(ci, R.P), [
        { u: 0, d: {} },
        { u: 0.15, d: { hipOff: [0, -0.04, -0.04], spineRot: [-0.12, 0.08, 0], headRot: [0.08, -0.05, 0] }, ease: easeOut },
        { u: 0.26, d: { hipOff: [0, -0.05, 0.05], spineRot: [0.2, -0.04, 0], headRot: [-0.12, 0, 0], squash: -0.03 }, ease: easeIn },
        { u: 0.34, d: { hipOff: [0, -0.045, 0.07], spineRot: [0.26, -0.04, 0], headRot: [-0.12, 0, 0] }, ease: easeOut },
        { u: 0.55, d: { hipOff: [0, -0.02, 0.02], spineRot: [0.04, 0, 0], headRot: [-0.06, 0, 0.05] } },
        { u: 0.75, d: { hipOff: [0, -0.005, 0], spineRot: [-0.07, 0, 0], headRot: [-0.14, 0.05, -0.05] }, ease: backOut },
        { u: 1, d: { spineRot: [-0.02, 0, 0], headRot: [-0.05, 0, 0] } }], u, X);
      l = drift(l, c.t, 14, 0.6);
      const [x, z] = centroid(F);
      return plant(l, ci, F, [x, 0, z, 0]);
    }
    const F = feetW(ci, [
      { s: "R", u0: 0.28, u1: 0.38, z: -0.26 * k, lift: 0.05 },
      { s: "L", u0: 0.35, u1: 0.47, z: -0.5 * k, lift: 0.06 },
      { s: "R", u0: 0.45, u1: 0.56, z: -0.64 * k, lift: 0.05 },
      { s: "L", u0: 0.55, u1: 0.64, z: -0.6 * k, lift: 0.03 }], u);
    let l = kq(stance(ci, R.P), [
      { u: 0, d: { headRot: [0.04, 0.14, 0] } },
      { u: 0.2, d: { headRot: [0.02, 0.1, 0] } },
      { u: 0.24, d: { headRot: [-0.08, 0, 0], hipOff: [0, 0.008, 0], squash: 0.015 }, ease: easeOut },
      { u: 0.275, d: { hipOff: [0, -0.02, -0.08 * s], spineRot: [-0.38, 0, 0], headRot: [0.3, 0, 0], squash: -0.04 }, ease: easeOut },
      { u: 0.36, d: { hipOff: [0, -0.04, -0.12 * s], spineRot: [-0.3, 0.1, 0.06], headRot: [-0.18, 0, 0] } },
      { u: 0.5, d: { hipOff: [0, -0.05, -0.06 * s], spineRot: [-0.12, -0.08, -0.06], headRot: [-0.05, 0, 0.05] } },
      { u: 0.63, d: { hipOff: [0, -0.04, 0.03 * s], spineRot: [0.14, 0, 0], headRot: [0.1, 0, 0] }, ease: easeOut },
      { u: 0.75, d: { hipOff: [0, -0.015, 0], spineRot: [0.0, 0, 0.0], headRot: [-0.04, 0, -0.06] }, ease: backOut },
      { u: 0.88, d: { spineRot: [-0.02, 0, 0], headRot: [0.12, 0, 0.04] } },
      { u: 1, d: { headRot: [0.06, 0, 0] } }], u, X);
    l = drift(l, c.t, 24, 0.6);
    const [x, z] = centroid(F);
    return plant(l, ci, F, [x, 0, z, 0]);
  },
  hands: (c, R, l, partner) => {
    const { ci, o, s, u, b } = R;
    const s0 = stance(ci, R.P);
    let out: Layer = l;
    if (!b) {
      const pl = partner(), so = o.H / 1.75;
      const W = (p: V3) => toChest(ci, l, p);
      for (const sd of ["L", "R"] as const) {
        const g = sd === "L" ? 1 : -1, sH = (sd === "L" ? s0.handL : s0.handR) as V3;
        const chest = W(fromPartner(R, pl, [-g * 0.1 * so, o.shY - 0.24 * so, dep(o) + 0.03]));
        const p = trk([
          { u: 0, p: sH },
          { u: 0.15, p: [g * ci.sx * 0.8, ci.shY - 0.16 * s, 0.1 * s], ease: easeOut },
          { u: 0.265, p: chest, ease: easeIn },
          { u: 0.31, p: chest },
          { u: 0.4, p: [g * ci.sx * 0.6, ci.shY - 0.18 * s, ci.arm * 0.78], ease: easeOut },
          { u: 0.58, p: [g * (ci.sx + 0.05), ci.shY - ci.arm * 0.75, 0.1] },
          { u: 0.74, p: [g * (ci.sx + 0.07 * s), ci.hipY + 0.13 * s, 0.04 * s], ease: backOut },
          { u: 0.92, p: [g * (ci.sx + 0.07 * s), ci.hipY + 0.13 * s, 0.04 * s] },
          { u: 1, p: sH }], u);
        const cr = trkC([{ u: 0, v: s0.curlL as C4 }, { u: 0.15, v: OPEN }, { u: 0.34, v: OPEN }, { u: 0.55, v: s0.curlL as C4 }, { u: 0.72, v: FIST }, { u: 0.92, v: FIST }, { u: 1, v: s0.curlL as C4 }], u);
        const el: V3 = v3((sd === "L" ? s0.elbowL : s0.elbowR) as V3, [g * (ci.sx + 0.6), ci.shY - 0.1, -0.5], bump(u, 0.6, 0.74, 1.05));
        out = hset(out, sd, p, cr, el);
      }
      return { ...out, spreadL: 0.6 * bump(u, 0.1, 0.24, 0.4), spreadR: 0.6 * bump(u, 0.1, 0.24, 0.4) };
    }
    // b: arms fly forward on impact, windmill while staggering, out for balance, back down
    const wm = win(u, 0.29, 0.33, 0.58, 0.66);
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1, sH = (sd === "L" ? s0.handL : s0.handR) as V3;
      const base = trk([
        { u: 0, p: sH },
        { u: 0.24, p: add3(sH, [0, 0.03, 0.02]) },
        { u: 0.29, p: [g * (ci.sx + 0.12 * s), ci.shY - 0.05 * s, 0.32 * s], ease: easeOut },
        { u: 0.62, p: [g * (ci.sx + 0.32 * s), ci.shY - 0.1 * s, 0.06 * s] },
        { u: 0.68, p: [g * (ci.sx + 0.36 * s), ci.shY - 0.16 * s, 0.04 * s], ease: easeOut },
        { u: 0.84, p: [g * (ci.sx + 0.08), ci.shY - ci.arm * 0.86, 0.05] },
        { u: 1, p: sH }], u);
      const w = ((u - 0.3) / 0.3) * Math.PI * 2 * 2.2 + (sd === "L" ? 0 : Math.PI * 0.6);
      const mill: V3 = [g * (ci.sx + 0.3 * s), ci.shY + 0.04 * s + Math.sin(w) * 0.17 * s, 0.04 * s + Math.cos(w) * 0.15 * s];
      const cr: C4 = u < 0.26 ? (s0.curlL as C4) : u < 0.7 ? [0.1, 0.1, 0.15, 0.2] : (s0.curlL as C4);
      out = hset(out, sd, v3(base, mill, wm), cr, [g * (ci.sx + 0.5), ci.shY - 0.1, -0.3]);
    }
    return { ...out, spreadL: 0.7 * bump(u, 0.26, 0.32, 0.66), spreadR: 0.7 * bump(u, 0.26, 0.32, 0.66) };
  },
});

// 84 chase (loop, travels): both run the same way (role b's root yaw = pi so it faces away from a), b ahead.
// a leans in and lunges with grabbing hands every cycle; b looks back over its shoulder, arms flailing, and spurts
// away when a lunges. The gap breathes through a time-warp of each run cycle, so feet never slide.
const CHASE = pairClip({ id: 84, name: "chase", n: 60, loop: true, blendIn: 8, blendOut: 8, travel: true, params: ["speed", "exag", "bounce", "swing"],
  keys: ["a: run lean-in / b: run, glance back", "a: lunge + grab (gap closes)", "b: spurt away (gap opens)", "both: run"],
  body: (c, R) => {
    const { ci, k, b, P, X } = R;
    const T = tempo(P, c.args), Pp = { ...P, speed: T };
    const n = Math.max(1, Math.round(60 / T)), ph = (((c.f / n) % 1) + 1) % 1, w = 2 * Math.PI * ph;
    const sp = 3.0 * k;
    const warp = (b ? 0.1 * Math.sin(w - 0.9) : 0.12 * Math.sin(w - 0.3)) * k / (sp * T);
    const cfg: LocoCfg = b
      ? { speed: sp, cadence: 3.0, stance: 0.38, lift: 0.15, bob: 0.05, lean: 0.12, twist: 0.12, armSwing: 0.1, armBend: 0.4, kneeUp: 1.0, toe: 0.8, phase: 0.25 }
      : { speed: sp, cadence: 3.0, stance: 0.36, lift: 0.14, bob: 0.045, lean: 0.3, twist: 0.1, armSwing: 0.18, armBend: 0.85, kneeUp: 0.6, toe: 0.8 };
    const l: any = loco(ci, Pp, c.t + warp, cfg);
    const r = l.root as [number, number, number, number];
    if (!b) {
      const g = bump(ph, 0.22, 0.42, 0.66) * X;
      l.spineRot = add3(l.spineRot, [0.1 * g, 0, 0]);
      l.headRot = add3(l.headRot, [-0.16 * g - 0.08, 0, 0]);
      l.hipOff = add3(l.hipOff, [0, -0.015 * g, 0.02 * g]);
      l.root = r;
      return l;
    }
    // runner: faces away (yaw pi), looks back over its left shoulder in the first half of the cycle
    const lb = win(ph, 0.0, 0.08, 0.42, 0.55);
    l.headRot = add3(l.headRot, [-0.05 - 0.05 * lb, 0.95 * lb * X, -0.1 * lb]);
    l.spineRot = add3(l.spineRot, [-0.06 * lb, 0.28 * lb, 0]);
    l.root = [-r[0], r[1], -r[2], Math.PI];
    return l;
  },
  hands: (c, R, l) => {
    const { ci, s, b, P, X } = R;
    const T = tempo(P, c.args), n = Math.max(1, Math.round(60 / T)), ph = (((c.f / n) % 1) + 1) % 1;
    let out: Layer = l;
    if (!b) {
      const g = bump(ph, 0.22, 0.42, 0.66) * X;
      for (const sd of ["L", "R"] as const) {
        const sg = sd === "L" ? 1 : -1, h = (sd === "L" ? l.handL : l.handR) as V3;
        const grab: V3 = [sg * ci.sx * 0.75, ci.shY - 0.08 * s + (sd === "L" ? 0.04 : -0.02) * s, ci.arm * 0.86];
        const cr: C4 = g > 0.5 ? [0.3, lerp(0.05, 0.55, smooth((ph - 0.36) / 0.12)), lerp(0.05, 0.6, smooth((ph - 0.36) / 0.12)), lerp(0.08, 0.65, smooth((ph - 0.36) / 0.12))] : ((sd === "L" ? l.curlL : l.curlR) as C4);
        out = hset(out, sd, v3(h, grab, Math.min(1, g)), cr);
      }
      return { ...out, spreadL: 0.8 * bump(ph, 0.22, 0.38, 0.5), spreadR: 0.8 * bump(ph, 0.22, 0.38, 0.5) };
    }
    const w = 2 * Math.PI * ph * 6;
    for (const sd of ["L", "R"] as const) {
      const sg = sd === "L" ? 1 : -1, o = sd === "L" ? 0 : Math.PI;
      const fl: V3 = [sg * (ci.sx + 0.16 * s), ci.shY + 0.16 * s + Math.sin(w + o) * 0.09 * s * X, 0.06 * s + Math.cos(w + o) * 0.12 * s * X];
      out = hset(out, sd, fl, [0.05, 0.05, 0.1, 0.15]);
    }
    return { ...out, spreadL: 0.9, spreadR: 0.9 };
  },
});

// 85 tug-of-war (loop): braced side-on, leaning back, arms straight on an imaginary rope along the line between them.
// One signal drives both: when a heaves (leans further back) b is dragged forward and vice versa; the loser's front
// foot skids a step forward and re-plants; strain tremble rises while heaving.
const TUG = pairClip({ id: 85, name: "tug-of-war", n: 64, loop: true, blendIn: 10, blendOut: 10, params: ["speed", "exag", "weight"],
  keys: ["braced lean-back", "a heaves / b dragged (skid step)", "b heaves / a dragged (skid step)", "strain"],
  body: (c, R) => {
    const { ci, s, k, b, P, X } = R;
    const T = tempo(P, c.args), n = Math.max(1, Math.round(64 / T)), ph = (((c.f / n) % 1) + 1) % 1, w = 2 * Math.PI * ph;
    const hv = (b ? -1 : 1) * Math.sin(w);
    const tr = (Math.sin(w * 13) * 0.6 + Math.sin(w * 17 + 1) * 0.4) * (0.5 + 0.5 * Math.max(0, hv)) * P.weight;
    const s0 = stance(ci, P);
    const l: any = {
      ...s0,
      hipOff: [0, -0.08 * k - 0.025 * Math.max(0, hv) * s, -0.12 * s - 0.05 * s * hv * X],
      hipRot: [-0.16 - 0.06 * hv * X, 0.18, 0],
      spineRot: [-0.18 - 0.1 * hv * X + tr * 0.012, 0.1, tr * 0.008],
      headRot: [0.16 - 0.18 * Math.max(0, hv) + 0.1 * Math.max(0, -hv) + tr * 0.01, -0.14, 0.06 * hv],
    };
    // skid: the dragged side's front foot slides a step forward around its weakest moment, re-plants back as it recovers
    const p2 = (ph + (b ? 0.5 : 0)) % 1;
    const fwd = bump(p2, 0.66, 0.8, 1.0) + bump(p2, -0.34, -0.2, 0.0);
    const skidLift = Math.max(0, Math.sin(((p2 - 0.66) / 0.14) * Math.PI)) * (p2 > 0.66 && p2 < 0.8 ? 1 : 0);
    const hx = ci.hx + 0.012;
    l.footL = [hx + 0.03 * s, ci.ankle + skidLift * 0.03 * s, 0.24 * k + 0.07 * k * fwd];
    l.footR = [-hx - 0.05 * s, ci.ankle, -0.14 * k];
    l.footPitchL = -0.35 + 0.25 * fwd; l.toeL = 0.0; l.footPitchR = 0.15; l.toeR = -0.25;
    l.footYawL = 0.15; l.footYawR = 0.35;
    l.kneeL = [hx + 0.2, ci.hipY * 0.6, 0.9]; l.kneeR = [-hx - 0.1, ci.hipY * 0.6, 0.9];
    l.root = [0, 0, 0, 0];
    return l;
  },
  hands: (c, R, l) => {
    const { ci, o, s } = R;
    const shL = chestToChar(ci, l, [ci.sx, ci.shY, 0]), shR = chestToChar(ci, l, [-ci.sx, ci.shY, 0]);
    const yR = (ci.hipY + o.hipY) / 2 + 0.2 * s;
    const reach = (sh: V3, x: number, ext: number) => sh[2] + Math.sqrt(Math.max(0.01, (ext * ci.arm) ** 2 - (sh[1] - yR) ** 2 - (sh[0] - x) ** 2));
    const zF = reach(shL, 0.02 * s, 0.93);
    const zB = Math.min(reach(shR, -0.02 * s, 0.9), zF - 0.14 * s);
    const hL = charToChest(ci, l, [0.02 * s, yR, zF]), hR = charToChest(ci, l, [-0.02 * s, yR + 0.01, zB]);
    let out = hset(l, "L", hL, FIST, [ci.sx + 0.4, ci.shY - 0.5, -0.1]);
    out = hset(out, "R", hR, FIST, [-ci.sx - 0.5, ci.shY - 0.4, -0.2]);
    return out;
  },
});

// 86 whisper in ear: a glances around, sidles up (2 steps) to b's left side, leans in with a cupped hand and murmurs
// (head bobs); b turns its ear to a, nods along, then is surprised ("oh!") and turns to look at a; a pulls back, "shh"
const WHISPER = pairClip({ id: 86, name: "whisper in ear", n: 104, blendIn: 8, blendOut: 12, travel: true, params: P_PAIR,
  keys: ["a: glance left/right", "a: sidle in (2 steps)", "a: lean in, cup hand / b: turn ear", "murmur (head bobs) / b: nods", "b: surprise, look at a", "a: pull back, 'shh'"],
  body: (c, R) => {
    const { ci, o, D, s, u, X, b } = R;
    if (!b) {
      const keys: KeyPose[] = [
        { u: 0, d: {} },
        { u: 0.06, d: { spineRot: [0.04, 0.04, 0], headRot: [0.0, 0.32, 0] } },
        { u: 0.14, d: { hipOff: [0, -0.02, 0], spineRot: [0.06, -0.04, 0], headRot: [0.02, -0.32, 0] } },
        { u: 0.28, d: { hipOff: [0, -0.04, 0.02], spineRot: [0.15, 0.08, 0], headRot: [0.0, 0.26, 0.04] } },
        { u: 0.36, d: { hipOff: [0, -0.05, 0.03], spineRot: [0.2, 0.1, -0.03], headRot: [0.05, 0.26, 0.08] }, ease: backOut },
        { u: 0.68, d: { hipOff: [0, -0.05, 0.03], spineRot: [0.21, 0.1, -0.03], headRot: [0.06, 0.26, 0.08] } },
        { u: 0.78, d: { hipOff: [0, -0.01, -0.01], spineRot: [-0.03, 0.06, 0], headRot: [-0.05, 0.22, 0.1] }, ease: easeOut },
        { u: 0.9, d: { hipOff: [0, -0.012, 0], spineRot: [-0.01, 0.05, 0], headRot: [-0.02, 0.2, 0.13] } },
        { u: 1, d: { spineRot: [0, 0.04, 0], headRot: [0, 0.16, 0.06] } }];
      // where must my root be so that, in the whisper pose, my head sits beside b's head (centres hd apart)?
      const pose = kq(stance(ci, R.P), keys, 0.5, X);
      const hc = chestToChar(ci, pose, headC(ci, pose.headRot));
      const hd = headR(ci).rx + headR(o).rx + 0.03 * s;
      const tgt: [number, number] = [-0.35 * hd, D - 0.935 * hd];
      const rt: [number, number] = [tgt[0] - hc[0], tgt[1] - hc[2]];
      const fx = ci.hx + 0.012;
      const F = feetW(ci, [{ s: "R", u0: 0.1, u1: 0.22, x: rt[0] - fx, z: rt[1] + 0.03 * s, lift: 0.05 }, { s: "L", u0: 0.2, u1: 0.32, x: rt[0] + fx, z: rt[1] - 0.03 * s, lift: 0.04 }], u);
      let l = kq(stance(ci, R.P), keys, u, X);
      const talk = win(u, 0.37, 0.4, 0.64, 0.68);
      l = { ...l, headRot: add3(l.headRot!, [0.022 * Math.sin(c.t * 2 * Math.PI * 4.2) * talk + 0.012 * Math.sin(c.t * 2 * Math.PI * 2.3) * talk, 0, 0]) };
      l = drift(l, c.t, 16, 0.6);
      const [x, z] = centroid(F);
      return plant(l, ci, F, [x, 0, z, 0]);
    }
    let l = kq(stance(ci, R.P), [
      { u: 0, d: {} },
      { u: 0.24, d: { headRot: [0.02, 0.12, 0] } },
      { u: 0.36, d: { spineRot: [0.05, -0.3, 0.02], headRot: [0.06, -0.85, 0.08] } },
      { u: 0.68, d: { spineRot: [0.06, -0.3, 0.02], headRot: [0.07, -0.85, 0.1] } },
      { u: 0.74, d: { hipOff: [0, 0.012, -0.02], spineRot: [-0.08, -0.1, 0], headRot: [-0.14, 0.32, 0], squash: 0.03 }, ease: backOut },
      { u: 0.86, d: { hipOff: [0, -0.005, -0.01], spineRot: [-0.02, -0.06, 0], headRot: [0.04, 0.3, -0.06] } },
      { u: 1, d: { headRot: [0, 0.24, -0.02] } }], u, X);
    const nod = win(u, 0.4, 0.44, 0.64, 0.68) * Math.sin(c.t * 2 * Math.PI * 1.6) * 0.045 + bump(u, 0.82, 0.88, 0.97) * Math.sin(((u - 0.82) / 0.15) * Math.PI * 4) * 0.08;
    l = { ...l, headRot: add3(l.headRot!, [nod, 0, 0]) };
    l = drift(l, c.t, 26, 0.6);
    return { ...l, root: [0, 0, 0, 0] };
  },
  hands: (c, R, l) => {
    const { ci, s, u, b } = R;
    const s0 = stance(ci, R.P), sL = s0.handL as V3, sR = s0.handR as V3;
    if (!b) {
      const cup = add3(headPt(ci, l.headRot, [0.75, -0.42, 0.5], 0.05), [0.02 * s, 0, 0]);
      const shh = headPt(ci, l.headRot, [0.05, -0.38, 1], 0.06);
      const hl = trk([{ u: 0, p: sL }, { u: 0.26, p: add3(sL, [0.02, 0.06, 0.06]) }, { u: 0.36, p: cup, ease: easeOut }, { u: 0.68, p: cup }, { u: 0.8, p: [ci.sx + 0.06, ci.shY - ci.arm * 0.8, 0.08] }, { u: 1, p: sL }], u);
      const hr = trk([{ u: 0, p: sR }, { u: 0.7, p: sR }, { u: 0.8, p: shh, ease: easeOut }, { u: 0.9, p: shh }, { u: 1, p: sR }], u);
      let out = hset(l, "L", hl, trkC([{ u: 0, v: s0.curlL as C4 }, { u: 0.34, v: [0.15, 0.3, 0.38, 0.45] }, { u: 0.7, v: [0.15, 0.3, 0.38, 0.45] }, { u: 0.82, v: s0.curlL as C4 }], u), [ci.sx + 0.5, ci.shY - 0.45, 0.1]);
      out = hset(out, "R", hr, trkC([{ u: 0, v: s0.curlR as C4 }, { u: 0.72, v: s0.curlR as C4 }, { u: 0.78, v: POINT }, { u: 0.92, v: POINT }, { u: 1, v: s0.curlR as C4 }], u), [-ci.sx - 0.45, ci.shY - 0.5, 0.05]);
      return out;
    }
    const sur = bump(u, 0.7, 0.76, 0.98);
    let out: Layer = l;
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1, sH = sd === "L" ? sL : sR;
      out = hset(out, sd, v3(sH, [g * (ci.sx * 0.7), ci.shY - 0.3 * s, dep(ci) + 0.06 * s], sur), sur > 0.3 ? [0.05, 0.05, 0.1, 0.12] : (s0.curlL as C4));
    }
    return { ...out, spreadL: 0.5 * sur, spreadR: 0.5 * sur };
  },
});

// 87 tap on shoulder and turn: b stands with its back to a (root yaw pi), reading. a sneaks up a step, taps b's right
// shoulder twice (index finger, arcs), b startles, looks over its right shoulder, pivot-steps round (4 small steps,
// overshoot), tilts its head "yes?"; a gives a sheepish little wave
const TAP = pairClip({ id: 87, name: "tap on shoulder and turn", n: 100, blendIn: 8, blendOut: 12, travel: true, params: P_PAIR,
  keys: ["b: back turned, reading", "a: sneak a step in", "a: tap, tap (b startles)", "b: look over shoulder", "b: pivot round (overshoot)", "a: sheepish wave / b: 'yes?'"],
  body: (c, R) => {
    const { ci, o, D, s, u, X, b, k } = R;
    if (!b) {
      const za = clamp(D - 0.08 * s - Math.sqrt(Math.max(0.01, (0.8 * ci.arm) ** 2 - 0.06)) - 0.06, 0, D);
      const F = feetW(ci, [{ s: "L", u0: 0.06, u1: 0.2, z: za + 0.02, lift: 0.05 }, { s: "R", u0: 0.16, u1: 0.29, z: za - 0.02, lift: 0.04 }], u);
      let l = kq(stance(ci, R.P), [
        { u: 0, d: {} },
        { u: 0.08, d: { hipOff: [0, -0.03, 0], spineRot: [0.08, 0, 0], headRot: [0.06, 0, 0.04] } },
        { u: 0.3, d: { hipOff: [0, -0.025, 0.02], spineRot: [0.1, 0.12, 0], headRot: [-0.04, -0.08, 0.05] } },
        { u: 0.36, d: { hipOff: [0, -0.025, 0.03], spineRot: [0.12, 0.14, 0], headRot: [-0.04, -0.1, 0.06] } },
        { u: 0.5, d: { hipOff: [0, -0.012, 0], spineRot: [0.05, 0.05, 0], headRot: [-0.03, 0, 0.1] } },
        { u: 0.64, d: { hipOff: [0, 0.0, -0.02], spineRot: [-0.06, 0, 0], headRot: [-0.08, 0, 0.13] }, ease: backOut },
        { u: 0.82, d: { spineRot: [-0.03, -0.04, 0], headRot: [-0.05, 0.03, 0.16] } },
        { u: 1, d: { headRot: [0, 0, 0.05] } }], u, X);
      l = drift(l, c.t, 17, 0.6);
      const [x, z] = centroid(F);
      return plant(l, ci, F, [x, 0, z, 0]);
    }
    // b: root yaw pi -> 0 (turning to its own right = decreasing yaw), feet pivot on a small circle
    const tu = clamp((u - 0.5) / 0.18), th = Math.PI * (1 - backOut(tu, 1.2));
    const fp = (sd: Side, a: number): [number, number, number] => { const p = rY([(sd === "L" ? 1 : -1) * (ci.hx + 0.012), 0, 0], a); return [p[0], p[2], a]; };
    const st = (sd: Side, u0: number, u1: number, a: number): Step => { const [x, z, y] = fp(sd, a); return { s: sd, u0, u1, x, z, yaw: y, lift: 0.035 }; };
    const F = feetW(ci, [st("R", 0.5, 0.57, Math.PI * 0.55), st("L", 0.54, 0.61, Math.PI * 0.5), st("R", 0.58, 0.65, 0), st("L", 0.62, 0.7, 0)], u, { L: fp("L", Math.PI), R: fp("R", Math.PI) });
    let l = kq(stance(ci, R.P), [
      { u: 0, d: { headRot: [0.28, 0, 0], spineRot: [0.06, 0, 0] } },
      { u: 0.34, d: { headRot: [0.3, 0.04, 0], spineRot: [0.06, 0, 0] } },
      { u: 0.37, d: { headRot: [0.0, 0, 0], spineRot: [-0.03, 0, 0], hipOff: [0, 0.012, 0], squash: 0.025 }, ease: easeOut },
      { u: 0.44, d: { headRot: [0.0, -0.3, 0], spineRot: [-0.02, -0.05, 0], squash: 0.01 } },
      { u: 0.52, d: { headRot: [-0.02, -0.9, 0.06], spineRot: [0, -0.25, 0] }, ease: easeOut },
      { u: 0.66, d: { headRot: [-0.05, 0, 0.05], spineRot: [0, 0, 0], hipOff: [0, -0.015, 0] } },
      { u: 0.8, d: { headRot: [-0.04, 0, 0.17], hipOff: [0, -0.01, 0] }, ease: backOut },
      { u: 1, d: { headRot: [0, 0, 0.06] } }], u, X);
    const [x, z] = centroid(F);
    l = drift(l, c.t, 27, 0.6);
    void k; void o;
    return plant(l, ci, F, [x, 0, z, th]);
  },
  hands: (c, R, l, partner) => {
    const { ci, o, s, u, b } = R;
    const s0 = stance(ci, R.P), sL = s0.handL as V3, sR = s0.handR as V3;
    if (!b) {
      const pl = partner(), so = o.H / 1.75;
      const W = (p: V3) => toChest(ci, l, p);
      const tap = fromPartner(R, pl, [-o.sx * 0.9, o.shY + 0.07 * so, -0.04 * so]);
      const up = add3(tap, [0, 0.05 * s, -0.05 * s]);
      const wave = Math.sin(((u - 0.68) / 0.22) * Math.PI * 5) * win(u, 0.66, 0.7, 0.86, 0.9);
      const hr = trk([
        { u: 0, p: sR },
        { u: 0.22, p: [-ci.sx - 0.02, ci.shY - 0.36 * s, 0.22 * s] },
        { u: 0.31, p: W(add3(tap, [0, 0.08 * s, -0.06 * s])) },
        { u: 0.35, p: W(tap), ease: easeIn },
        { u: 0.39, p: W(up), ease: easeOut },
        { u: 0.43, p: W(tap), ease: easeIn },
        { u: 0.5, p: [-ci.sx - 0.04, ci.shY - 0.24 * s, 0.24 * s], ease: easeOut },
        { u: 0.68, p: [-ci.sx - 0.1 * s, ci.shY + 0.1 * s, 0.16 * s], ease: backOut },
        { u: 0.88, p: [-ci.sx - 0.1 * s, ci.shY + 0.1 * s, 0.16 * s] },
        { u: 1, p: sR }], u);
      const cr = trkC([{ u: 0, v: s0.curlR as C4 }, { u: 0.24, v: POINT }, { u: 0.46, v: POINT }, { u: 0.6, v: OPEN }, { u: 0.88, v: OPEN }, { u: 1, v: s0.curlR as C4 }], u);
      const out = hset(l, "R", add3(hr, [wave * 0.05 * s, 0, 0]), cr, [-ci.sx - 0.5, ci.shY - 0.45, -0.1]);
      return { ...out, spreadR: 0.5 * bump(u, 0.56, 0.68, 0.95) };
    }
    // b: hands in front holding something (reading), jump on the tap, drop on the turn, right palm-up "yes?"
    const jump = bump(u, 0.35, 0.37, 0.44) * 0.03 * s;
    let out: Layer = l;
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1, sH = sd === "L" ? sL : sR;
      const read: V3 = [g * 0.09 * s, ci.shY - 0.4 * s + jump, dep(ci) + 0.06 * s];
      const yes: V3 = sd === "R" ? [-ci.sx - 0.1 * s, ci.shY - 0.42 * s, 0.22 * s] : sH;
      const p = trk([{ u: 0, p: read }, { u: 0.5, p: read }, { u: 0.64, p: v3(sH, read, 0.3) }, { u: 0.8, p: yes, ease: backOut }, { u: 0.9, p: yes }, { u: 1, p: sH }], u);
      out = hset(out, sd, p, u < 0.6 ? [0.3, 0.35, 0.4, 0.42] : sd === "R" && u > 0.7 && u < 0.92 ? OPEN : (s0.curlL as C4));
    }
    return out;
  },
});

// 88 lift another character: a steps in, b raises its arms ("uppie"), a squats, grips under b's arms, heaves b up
// (leaning back under the weight, tremble), b dangles and swings (tumble about its armpits) kicking its feet, a sets
// it down (b squashes on landing), lets go
const LIFT = pairClip({ id: 88, name: "lift another character", n: 112, blendIn: 8, blendOut: 12, travel: true, params: ["speed", "exag", "weight", "bounce"],
  keys: ["a: step in / b: arms up", "a: squat + grip under arms (effort squash)", "LIFT (a leans back, b rises, overshoot)", "hold: b dangles + swings, a trembles", "set down (b lands, squash)", "release, settle"],
  body: (c, R) => {
    const { ci, o, D, s, u, X, b, k, P } = R;
    if (!b) {
      const za = Math.max(0, D - (dep(ci) + dep(o) + 0.06 * s));
      const F = feetW(ci, [{ s: "L", u0: 0.05, u1: 0.17, z: za + 0.02 }, { s: "R", u0: 0.13, u1: 0.25, z: za - 0.02 }], u);
      let l = kq(stance(ci, P), [
        { u: 0, d: {} },
        { u: 0.12, d: { spineRot: [0.04, 0, 0] } },
        { u: 0.26, d: { hipOff: [0, -0.03, 0], spineRot: [0.08, 0, 0], headRot: [0.1, 0, 0] } },
        { u: 0.34, d: { hipOff: [0, -0.15 * k * P.weight, -0.04], spineRot: [0.3, 0, 0], headRot: [-0.22, 0, 0] } },
        { u: 0.41, d: { hipOff: [0, -0.17 * k * P.weight, -0.05], spineRot: [0.32, 0, 0], headRot: [-0.24, 0, 0], squash: -0.03 } },
        { u: 0.55, d: { hipOff: [0, -0.02, -0.05], spineRot: [-0.12, 0, 0], headRot: [-0.22, 0, 0] } },
        { u: 0.59, d: { hipOff: [0, -0.035, -0.05], spineRot: [-0.1, 0, 0], headRot: [-0.2, 0, 0], squash: -0.012 }, ease: backOut },
        { u: 0.75, d: { hipOff: [0, -0.04, -0.06], spineRot: [-0.14, 0, 0], headRot: [-0.26, 0, 0] } },
        { u: 0.87, d: { hipOff: [0, -0.12 * k * P.weight, -0.03], spineRot: [0.24, 0, 0], headRot: [-0.1, 0, 0] } },
        { u: 0.93, d: { hipOff: [0, -0.1 * k * P.weight, -0.02], spineRot: [0.2, 0, 0], headRot: [-0.04, 0, 0] } },
        { u: 1, d: { hipOff: [0, -0.01, 0], headRot: [-0.08, 0, 0.06] } }], u, X);
      const tr = win(u, 0.55, 0.6, 0.74, 0.8) * P.weight;
      l = { ...l, spineRot: add3(l.spineRot!, [Math.sin(c.t * 2 * Math.PI * 7) * 0.012 * tr, 0, Math.sin(c.t * 2 * Math.PI * 5.3) * 0.008 * tr]) };
      l = drift(l, c.t, 18, 0.5);
      const [x, z] = centroid(F);
      return plant(l, ci, F, [x, 0, z, 0]);
    }
    // b: lifted (root y) and swinging like a pendulum about its armpits (tumble)
    const Lm = 0.32 * Math.min(s, o.H / 1.75);
    const up = u < 0.42 ? 0 : u < 0.6 ? backOut(clamp((u - 0.42) / 0.16), 1.1) : u < 0.76 ? 1 + 0.03 * Math.sin(((u - 0.6) / 0.16) * Math.PI * 2) : u < 0.88 ? 1 - easeIn((u - 0.76) / 0.12) : 0;
    const air = clamp(up * 4, 0, 1);
    const sw = Math.sin(((u - 0.5) / 0.3) * Math.PI * 2.5) * win(u, 0.48, 0.56, 0.74, 0.82);
    let l = kq(stance(ci, P), [
      { u: 0, d: {} },
      { u: 0.2, d: { headRot: [0.0, 0, 0.08] } },
      { u: 0.3, d: { hipOff: [0, 0.01, 0], spineRot: [-0.06, 0, 0], headRot: [-0.1, 0, -0.04] } },
      { u: 0.41, d: { hipOff: [0, -0.03, 0], spineRot: [-0.02, 0, 0], headRot: [-0.06, 0, 0], squash: -0.02 } },
      { u: 0.56, d: { hipOff: [0, 0.02, 0], spineRot: [-0.05, 0, 0], headRot: [-0.16, 0, 0.05], squash: 0.04 }, ease: easeOut },
      { u: 0.84, d: { hipOff: [0, 0.02, 0], spineRot: [-0.03, 0, 0], headRot: [-0.06, 0, -0.04], squash: 0.03 } },
      { u: 0.89, d: { hipOff: [0, -0.07 * k * P.weight, 0], spineRot: [0.1, 0, 0], headRot: [0.12, 0, 0], squash: -0.06 }, ease: easeIn },
      { u: 0.95, d: { hipOff: [0, -0.015, 0], spineRot: [0.0, 0, 0], squash: 0.01 }, ease: backOut },
      { u: 1, d: {} }], u, X);
    const kick = Math.sin(c.t * 2 * Math.PI * 2.4) * air;
    const o2: any = drift(l, c.t, 28, 0.6);
    o2.footL = [ci.hx + 0.012, ci.ankle + 0.02 * air, 0.07 * s * kick]; o2.footR = [-ci.hx - 0.012, ci.ankle + 0.02 * air, -0.07 * s * kick];
    o2.footPitchL = 0.55 * air; o2.footPitchR = 0.55 * air; o2.toeL = 0.2 * air; o2.toeR = 0.2 * air;
    o2.tumble = [0.12 * sw * X, 0, 0.03 * sw]; o2.tumbleY = ci.shY - 0.15 * s;
    o2.root = [0, Lm * up * P.bounce ** 0.3, 0, 0];
    return o2;
  },
  hands: (c, R, l, partner) => {
    const { ci, o, s, u, b } = R;
    const s0 = stance(ci, R.P), sL = s0.handL as V3, sR = s0.handR as V3;
    let out: Layer = l;
    if (!b) {
      const pl = partner(), so = o.H / 1.75;
      const W = (p: V3) => toChest(ci, l, p);
      for (const sd of ["L", "R"] as const) {
        const g = sd === "L" ? 1 : -1, sH = sd === "L" ? sL : sR;
        const pit = fromPartner(R, pl, [-g * (o.sx + 0.05 * so), o.shY - 0.15 * so, 0.0]);
        const pre = fromPartner(R, pl, [-g * (o.sx + 0.14 * so), o.shY - 0.2 * so, 0.03]);
        const p = trk([{ u: 0, p: sH }, { u: 0.22, p: [g * (ci.sx + 0.05), ci.shY - 0.45 * s, 0.16 * s] }, { u: 0.33, p: W(pre) }, { u: 0.39, p: W(pit), ease: easeOut },
          { u: 0.9, p: W(pit) }, { u: 0.95, p: W(pre), ease: easeOut }, { u: 1, p: sH }], u);
        const cr = trkC([{ u: 0, v: s0.curlL as C4 }, { u: 0.3, v: OPEN }, { u: 0.36, v: OPEN }, { u: 0.4, v: GRIP }, { u: 0.9, v: GRIP }, { u: 0.95, v: OPEN }, { u: 1, v: s0.curlL as C4 }], u);
        out = hset(out, sd, p, cr, [g * (ci.sx + 0.55), ci.shY - 0.5, 0.0]);
      }
      return out;
    }
    const wig = Math.sin(c.t * 2 * Math.PI * 3) * win(u, 0.5, 0.56, 0.78, 0.84) * 0.03 * s;
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1, sH = sd === "L" ? sL : sR;
      const upA: V3 = [g * (ci.sx + 0.2 * s), ci.shY + 0.2 * s + g * wig, 0.1 * s];
      const p = trk([{ u: 0, p: sH }, { u: 0.22, p: sH }, { u: 0.3, p: upA, ease: backOut }, { u: 0.86, p: upA }, { u: 0.92, p: [g * (ci.sx + 0.22 * s), ci.shY - 0.2 * s, 0.08 * s], ease: easeOut }, { u: 1, p: sH }], u);
      out = hset(out, sd, p, u > 0.24 && u < 0.92 ? OPEN : (s0.curlL as C4), [g * (ci.sx + 0.5), ci.shY - 0.1, -0.3]);
    }
    return { ...out, spreadL: 0.6 * win(u, 0.22, 0.3, 0.86, 0.94), spreadR: 0.6 * win(u, 0.22, 0.3, 0.86, 0.94) };
  },
});

// 89 collide and bounce apart: both walk in looking aside, bellies BUMP (big squash), bounce back in a little hop
// (stretched, arms flung up), land (squash), wobble, shake heads, rub belly, look at each other
const COLLIDE = pairClip({ id: 89, name: "collide and bounce apart", n: 70, blendIn: 6, blendOut: 10, travel: true, params: ["speed", "exag", "weight", "bounce"],
  keys: ["walk in, looking aside (2 steps)", "BUMP (squash)", "bounce back hop (stretch, arms up)", "land (squash), wobble", "head shake, rub belly", "look at each other"],
  body: (c, R) => {
    const { ci, o, D, s, u, X, k, P } = R;
    const Dc = dep(ci) + dep(o) + 0.04 * s, st = Math.max(0, (D - Dc) / 2), hop = 0.3 * k;
    const F = feetW(ci, [
      { s: "L", u0: 0.02, u1: 0.15, z: st * 0.9 },
      { s: "R", u0: 0.14, u1: 0.27, z: st * 1.1 },
      { s: "L", u0: 0.31, u1: 0.48, z: st * 0.9 - hop, lift: 0.02 },
      { s: "R", u0: 0.31, u1: 0.48, z: st * 1.1 - hop - 0.06 * k, lift: 0.03 },
      { s: "R", u0: 0.52, u1: 0.62, z: st * 0.9 - hop - 0.04 * k, lift: 0.04 }], u);
    let l = kq(stance(ci, P), [
      { u: 0, d: { headRot: [0.1, 0.55, 0], spineRot: [0.04, 0.12, 0] } },
      { u: 0.24, d: { hipOff: [0, -0.02, 0.02], headRot: [0.08, 0.6, 0], spineRot: [0.06, 0.15, 0], handL: [0, 0, -0.06], handR: [0, 0, 0.06] } },
      { u: 0.28, d: { hipOff: [0, -0.04, -0.02], spineRot: [-0.2, 0.05, 0], headRot: [-0.2, 0.2, 0], squash: -0.1 }, ease: easeIn },
      { u: 0.36, d: { hipOff: [0, -0.02, -0.06], spineRot: [-0.25, 0, 0], headRot: [-0.25, 0, 0], squash: 0.05 }, ease: easeOut },
      { u: 0.48, d: { hipOff: [0, -0.08 * k * P.weight, -0.02], spineRot: [0.12, 0, 0], headRot: [0.12, 0, 0], squash: -0.07 }, ease: easeIn },
      { u: 0.56, d: { hipOff: [0, -0.02, 0], spineRot: [-0.04, 0, 0.06], headRot: [-0.05, 0, -0.08], squash: 0.02 }, ease: backOut },
      { u: 0.7, d: { spineRot: [0.04, 0, -0.03], headRot: [0.08, 0, 0.06] } },
      { u: 0.86, d: { spineRot: [0.02, 0, 0], headRot: [-0.06, 0, 0] } },
      { u: 1, d: {} }], u, X);
    const shake = Math.sin(((u - 0.6) / 0.2) * Math.PI * 2 * 3) * win(u, 0.58, 0.62, 0.74, 0.8) * 0.2 * X;
    const wob = Math.sin(((u - 0.48) / 0.2) * Math.PI * 3) * win(u, 0.46, 0.5, 0.6, 0.7) * 0.06;
    l = { ...l, headRot: add3(l.headRot!, [0, shake, 0]), spineRot: add3(l.spineRot!, [0, 0, wob]) };
    l = drift(l, c.t, R.b ? 29 : 19, 0.6);
    const [x, z] = centroid(F);
    const ry = Math.max(0, Math.sin(((u - 0.31) / 0.17) * Math.PI)) * (u > 0.31 && u < 0.48 ? 1 : 0) * 0.07 * s * P.bounce;
    const out: any = plant(l, ci, F, [x, ry, z, 0]);
    const tuck = (u > 0.31 && u < 0.48 ? Math.sin(((u - 0.31) / 0.17) * Math.PI) : 0) * 0.05 * s;
    out.footL = add3(out.footL, [0, tuck, 0.03 * tuck / 0.05]); out.footR = add3(out.footR, [0, tuck * 0.7, 0]);
    return out;
  },
  hands: (c, R, l) => {
    const { ci, s, u } = R;
    const s0 = stance(ci, R.P);
    let out: Layer = l;
    const rub = win(u, 0.7, 0.75, 0.9, 0.96), rw = c.t * 2 * Math.PI * 2.2;
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1, sH = (sd === "L" ? l.handL : l.handR) as V3, sS = (sd === "L" ? s0.handL : s0.handR) as V3;
      const p = trk([
        { u: 0, p: sH },
        { u: 0.27, p: sH },
        { u: 0.3, p: [g * (ci.sx + 0.15 * s), ci.shY - 0.25 * s, 0.2 * s], ease: easeOut },
        { u: 0.38, p: [g * (ci.sx + 0.25 * s), ci.shY + 0.06 * s, 0.22 * s] },
        { u: 0.48, p: [g * (ci.sx + 0.35 * s), ci.shY - 0.15 * s, 0.1 * s], ease: easeIn },
        { u: 0.62, p: [g * (ci.sx + 0.12), ci.shY - ci.arm * 0.8, 0.08] },
        { u: 1, p: sS }], u);
      const belly: V3 = [-0.05 * s + Math.cos(rw) * 0.03 * s, ci.hipY + 0.25 * (ci.shY - ci.hipY) + Math.sin(rw) * 0.03 * s, dep(ci) + 0.035];
      const fin = sd === "R" ? v3(p, belly, rub) : p;
      out = hset(out, sd, fin, u > 0.28 && u < 0.56 ? [0.05, 0.05, 0.1, 0.12] : sd === "R" && rub > 0.3 ? [0.15, 0.1, 0.12, 0.15] : (s0.curlL as C4));
    }
    return { ...out, spreadL: 0.7 * bump(u, 0.27, 0.36, 0.56), spreadR: 0.7 * bump(u, 0.27, 0.36, 0.56) };
  },
});

export const PAIRS: Clip[] = [HANDSHAKE, HIGH_FIVE, HUG, SHOVE, CHASE, TUG, WHISPER, TAP, LIFT, COLLIDE];
export const _pairsUnused = { easeIn };
