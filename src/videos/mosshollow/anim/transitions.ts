// B. Transitions (clips 26-37) + the small kinematics kit shared with hands.ts.
// Every distance comes from CharInfo (k = leg scale, S = body scale), timing / P.speed, depth * P.weight, rotations * P.exag.
// Contacts (planted feet, hands on the floor, a seat, a prop) are authored in CHARACTER or GROUND space and converted to
// chest space AFTER the body pose is known (chestXf mirrors the rig's FK chain), so hands stay planted while the torso
// moves and the output never needs handsRoot flags (no pops when blending with chest-space clips).
import { Clip, CharInfo, Ctx, Delta, KeyPose, Layer, LocoCfg, Persona, add3, backOut, clamp, easeIn, easeIO, easeOut, key, lerp, loco, noise, smooth, stance, v3 } from "./core";
import type { V3 } from "../pose";

// ================================================================ kinematics kit (exported for hands.ts)
type M3 = number[];
const mul = (a: M3, b: M3): M3 => {
  const o = [0, 0, 0, 0, 0, 0, 0, 0, 0];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) o[i * 3 + j] = a[i * 3] * b[j] + a[i * 3 + 1] * b[3 + j] + a[i * 3 + 2] * b[6 + j];
  return o;
};
const mv = (m: M3, p: V3): V3 => [m[0] * p[0] + m[1] * p[1] + m[2] * p[2], m[3] * p[0] + m[4] * p[1] + m[5] * p[2], m[6] * p[0] + m[7] * p[1] + m[8] * p[2]];
const tr = (m: M3): M3 => [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]];
/** euler (x, y, z) * k as a matrix, order YXZ like rig.ts (R = Ry Rx Rz) */
export const eulM = (v: V3 | undefined, k = 1): M3 => {
  const x = (v?.[0] ?? 0) * k, y = (v?.[1] ?? 0) * k, z = (v?.[2] ?? 0) * k;
  const cx = Math.cos(x), sx = Math.sin(x), cy = Math.cos(y), sy = Math.sin(y), cz = Math.cos(z), sz = Math.sin(z);
  return mul(mul([cy, 0, sy, 0, 1, 0, -sy, 0, cy], [1, 0, 0, 0, cx, -sx, 0, sx, cx]), [cz, -sz, 0, sz, cz, 0, 0, 0, 1]);
};
export const sub3 = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const len3 = (a: V3) => Math.hypot(a[0], a[1], a[2]);
export const nrm3 = (a: V3): V3 => { const n = len3(a) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
export const sc3 = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
/** core's rotY: local (x, z) rotated by yaw a into the parent frame */
export const rotY = (x: number, z: number, a: number): [number, number] => [x * Math.cos(a) + z * Math.sin(a), -x * Math.sin(a) + z * Math.cos(a)];
/** leg scale (locomotion convention) and body scale */
export const K = (ci: CharInfo) => ci.leg / 0.6;
export const S = (ci: CharInfo) => ci.H / 1.75;

/** spine joint heights (same construction as the character generator) */
const spineYs = (ci: CharInfo) => {
  const top = ci.shY + 0.02, s1 = ci.hipY + (top - ci.hipY) * 0.3, s2 = ci.hipY + (top - ci.hipY) * 0.62;
  return { s1, s2, c: s2 + (top - s2) * 0.5 };
};
/** chest transform of a layer in character space: chest-rest point q -> P + R (q - (0, c, 0)) */
export const chestXf = (ci: CharInfo, l: Layer) => {
  const { s1, s2, c } = spineYs(ci);
  const ho = l.hipOff ?? [0, 0, 0], sp = l.spineRot ?? [0, 0, 0];
  const Dh = eulM(l.hipRot);
  let P: V3 = [ho[0], ci.hipY + ho[1], ho[2]];
  P = add3(P, mv(Dh, [0, s1 - ci.hipY, 0]));
  const D1 = mul(Dh, eulM(sp, 0.3));
  P = add3(P, mv(D1, [0, s2 - s1, 0]));
  const D2 = mul(D1, eulM(sp, 0.35));
  P = add3(P, mv(D2, [0, c - s2, 0]));
  return { P, R: mul(D2, eulM(sp, 0.35)), c };
};
export const charToChest = (ci: CharInfo, l: Layer, p: V3): V3 => { const { P, R, c } = chestXf(ci, l); const q = mv(tr(R), sub3(p, P)); return [q[0], q[1] + c, q[2]]; };
export const chestToChar = (ci: CharInfo, l: Layer, q: V3): V3 => { const { P, R, c } = chestXf(ci, l); return add3(P, mv(R, [q[0], q[1] - c, q[2]])); };
export const dirToChest = (ci: CharInfo, l: Layer, d: V3): V3 => mv(tr(chestXf(ci, l).R), d);
/** shoulder joint (character space) of a layer */
export const shoulderOf = (ci: CharInfo, l: Layer, sgn: number): V3 => chestToChar(ci, l, [sgn * ci.sx, ci.shY, 0]);

/** ground frame (clip anchor: floor y = 0, anchor axes) -> character space of l (undoes root, yaw, tumble, squash) */
export const groundToChar = (ci: CharInfo, l: Layer, g: V3): V3 => {
  const r = l.root ?? [0, 0, 0, 0];
  const [x, z] = rotY(g[0] - r[0], g[2] - r[2], -r[3]);
  let d: V3 = [x, g[1] - r[1], z];
  const tb = l.tumble, p = l.tumbleY ?? ci.hipY;
  if (tb && (tb[0] || tb[1] || tb[2])) d = add3(mv(tr(eulM(tb)), [d[0], d[1] - p, d[2]]), [0, p, 0]);
  const s = l.squash ?? 1;
  return [d[0] * Math.sqrt(s), d[1] / s, d[2] * Math.sqrt(s)];
};
export const charToGround = (ci: CharInfo, l: Layer, c: V3): V3 => {
  const s = l.squash ?? 1;
  let d: V3 = [c[0] / Math.sqrt(s), c[1] * s, c[2] / Math.sqrt(s)];
  const tb = l.tumble, p = l.tumbleY ?? ci.hipY;
  if (tb && (tb[0] || tb[1] || tb[2])) d = add3(mv(eulM(tb), [d[0], d[1] - p, d[2]]), [0, p, 0]);
  const r = l.root ?? [0, 0, 0, 0];
  const [x, z] = rotY(d[0], d[2], r[3]);
  return [x + r[0], d[1] + r[1], z + r[2]];
};

/** analytic 2-bone joint position (same as rig.ts solve2) for placing hands on knees etc. */
export const joint2 = (A: V3, C: V3, pole: V3, l1: number, l2: number): V3 => {
  let dir = sub3(C, A); const d0 = len3(dir); dir = d0 < 1e-6 ? [0, -1, 0] : sc3(dir, 1 / d0);
  const d = Math.min(Math.max(d0, Math.abs(l1 - l2) + 1e-3), l1 + l2 - 1e-4);
  const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  let perp = sub3(pole, A); const pd = perp[0] * dir[0] + perp[1] * dir[1] + perp[2] * dir[2];
  perp = nrm3(sub3(perp, sc3(dir, pd)));
  return add3(add3(A, sc3(dir, a)), sc3(perp, h));
};
/** knee position of a layer's leg (character space) */
export const kneeOf = (ci: CharInfo, l: Layer, sgn: number): V3 => {
  const ho = l.hipOff ?? [0, 0, 0];
  const A = add3([ho[0], ci.hipY + ho[1], ho[2]], mv(eulM(l.hipRot), [sgn * ci.hx, 0, 0]));
  const f = (sgn > 0 ? l.footL : l.footR) ?? [sgn * ci.hx, ci.ankle, 0];
  const kp = (sgn > 0 ? l.kneeL : l.kneeR) ?? [f[0], ci.hipY * 0.6, f[2] + 0.8];
  return joint2(A, f, kp, ci.th, ci.sh);
};

/** lower the hips just enough that both feet stay reachable (planted feet never float) */
export const legFix = (ci: CharInfo, l: Layer, slack = 0.985): Layer => {
  const ho = l.hipOff ?? [0, 0, 0], Dh = eulM(l.hipRot), Lg = ci.leg * slack;
  let drop = 0;
  for (const [f, sg] of [[l.footL, 1], [l.footR, -1]] as [V3 | undefined, number][]) {
    if (!f) continue;
    const t = add3([ho[0], ci.hipY + ho[1], ho[2]], mv(Dh, [sg * ci.hx, 0, 0]));
    const dh = Math.min(Lg * 0.999, Math.hypot(f[0] - t[0], f[2] - t[2]));
    drop = Math.max(drop, t[1] - (f[1] + Math.sqrt(Lg * Lg - dh * dh)));
  }
  return drop > 0 ? { ...l, hipOff: [ho[0], ho[1] - drop, ho[2]] } : l;
};

/** small continuous drift so held poses never go dead */
export const drift = (c: Ctx, l: Layer, a = 1): Layer => {
  if (a <= 0) return l;
  const t = c.t, s = (c.args?.seed ?? 0) + 1.7;
  return { ...l,
    spineRot: add3(l.spineRot ?? [0, 0, 0], [noise(t * 0.9, s) * 0.012 * a, noise(t * 0.7, s + 2) * 0.018 * a, noise(t * 0.6, s + 4) * 0.01 * a]),
    headRot: add3(l.headRot ?? [0, 0, 0], [noise(t * 1.1, s + 5) * 0.02 * a, noise(t * 0.8, s + 6) * 0.03 * a, noise(t * 0.9, s + 7) * 0.015 * a]),
  };
};

// ---------------------------------------------------------------- key poses with absolute targets
/** a key-pose delta that may also carry absolute targets: hl/hr hands (in the clip's hand space), fl/fr feet and ho hips
 *  (character space). squash here is an OFFSET (-0.06 = squash 0.94), interpolated separately. */
export type Spec = Delta & { hl?: V3; hr?: V3; fl?: V3; fr?: V3; ho?: V3 };
export type TK = { u: number; d: Spec; ease?: (t: number) => number };
/** per-hand authoring space: "chest" (default, follows the torso) or "char" (character space, for world contacts) */
export type Sp = { L?: "chest" | "char"; R?: "chest" | "char" };
export const baseOf = (ci: CharInfo, P: Persona, sp: Sp = {}): Layer => {
  const s = stance(ci, P); const b: Layer = { ...s };
  if (sp.L === "char") b.handL = chestToChar(ci, s, s.handL);
  if (sp.R === "char") b.handR = chestToChar(ci, s, s.handR);
  return b;
};
const ABS: [keyof Spec, keyof Layer][] = [["hl", "handL"], ["hr", "handR"], ["fl", "footL"], ["fr", "footR"], ["ho", "hipOff"]];
const toDelta = (b: Layer, d: Spec): Delta => {
  const o: any = { ...d }; delete o.squash;
  for (const [a, k] of ABS) { delete o[a]; const v = d[a] as V3 | undefined; if (v) o[k] = add3(sub3(v, b[k] as V3), (d as any)[k] ?? [0, 0, 0]); }
  return o;
};
/** scalar key track (missing keys = 0) */
export const nkey = (keys: { u: number; v: number; ease?: (t: number) => number }[], u: number) => {
  let i = 0; while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  if (a === b) return a.v;
  return lerp(a.v, b.v, (b.ease ?? easeIO)(clamp((u - a.u) / Math.max(1e-6, b.u - a.u))));
};
/** vector key track */
export const vkey = (keys: { u: number; v: V3; ease?: (t: number) => number }[], u: number): V3 => {
  let i = 0; while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  if (a === b) return a.v;
  return v3(a.v, b.v, (b.ease ?? easeIO)(clamp((u - a.u) / Math.max(1e-6, b.u - a.u))));
};
/** interpolate key poses (absolute targets resolved against stance, hands in their authoring space) */
export const pose = (c: Ctx, keys: TK[], sp: Sp = {}, u = c.u): Layer => {
  const b = baseOf(c.ci, c.P, sp);
  const l = key(b, keys.map((k): KeyPose => ({ u: k.u, ease: k.ease, d: toDelta(b, k.d) })), u, 1);
  const sq = nkey(keys.map((k) => ({ u: k.u, v: k.d.squash ?? 0, ease: k.ease })), u);
  return { ...l, squash: 1 + sq };
};
/** finish a layer: optional leg reach fix, drift, then character-space hands -> chest space */
export const finish = (c: Ctx, l: Layer, sp: Sp = {}, o: { fix?: boolean; drift?: number } = {}): Layer => {
  if (o.fix) l = legFix(c.ci, l);
  l = drift(c, l, o.drift ?? 1);
  const out: Layer = { ...l };
  if (sp.L === "char") out.handL = charToChest(c.ci, l, l.handL!);
  if (sp.R === "char") out.handR = charToChest(c.ci, l, l.handR!);
  return out;
};
/** a ground-frame point to the chest-space hand target of layer l */
export const groundHand = (ci: CharInfo, l: Layer, g: V3): V3 => charToChest(ci, l, groundToChar(ci, l, g));

// ---------------------------------------------------------------- footsteps
const bump = (w: number, a: number, b: number) => { const x = (w - a) / (b - a); return x <= 0 || x >= 1 ? 0 : Math.sin(Math.PI * x); };
export type FootSt = { p: V3; pitch: number; toe: number; w: number };
/** one step of a foot from a to b during [u0, u1]: eased travel, lift arc, toe-off then heel-strike pitch */
export const stepAt = (u: number, u0: number, u1: number, a: V3, b: V3, lift: number, toe = 0.45, heel = 0.3): FootSt => {
  const w = clamp((u - u0) / Math.max(1e-6, u1 - u0)), e = lerp(w, easeIO(w), 0.7);
  const pitch = toe * bump(w, -0.08, 0.5) - heel * bump(w, 0.55, 1.04);
  const p: V3 = [lerp(a[0], b[0], e), lerp(a[1], b[1], e) + Math.sin(Math.PI * w) * lift + Math.max(0, pitch) * 0.03, lerp(a[2], b[2], e)];
  return { p, pitch, toe: -0.5 * Math.max(0, pitch), w };
};
/** a foot through several steps: [{u0, u1, to, lift?}] starting at `start` */
export const footSeq = (u: number, start: V3, steps: { u0: number; u1: number; to: V3; lift?: number }[], lift: number): FootSt => {
  let cur = start;
  for (const s of steps) {
    if (u < s.u0) break;
    if (u <= s.u1) return stepAt(u, s.u0, s.u1, cur, s.to, s.lift ?? lift);
    cur = s.to;
  }
  return { p: cur, pitch: 0, toe: 0, w: -1 };
};
/** ground-frame foot -> layer fields (handles root offset; feet given in the anchor frame) */
const putFeet = (l: Layer, L: FootSt, R: FootSt): Layer => {
  const r = l.root ?? [0, 0, 0, 0];
  const loc = (p: V3): V3 => { const [x, z] = rotY(p[0] - r[0], p[2] - r[2], -r[3]); return [x, p[1], z]; };
  return { ...l, footL: loc(L.p), footR: loc(R.p), footPitchL: (l.footPitchL ?? 0) + L.pitch, footPitchR: (l.footPitchR ?? 0) + R.pitch,
    toeL: (l.toeL ?? 0) + L.toe, toeR: (l.toeR ?? 0) + R.toe };
};

/** the walk (clip 1) configuration, so start/stop hand over to it seamlessly */
const WALK = (ci: CharInfo): LocoCfg => ({ speed: 1.05 * K(ci), cadence: 1.9, stance: 0.6, lift: 0.07, bob: 0.022, sway: 0.016, lean: 0.04, twist: 0.12, armSwing: 0.15 });
const UPPER: (keyof Layer)[] = ["handL", "handR", "elbowL", "elbowR", "curlL", "curlR", "spineRot", "headRot", "hipRot"];
const mixUpper = (a: Layer, b: Layer, w: number): Layer => {
  const o: any = { ...a };
  for (const k of UPPER) { const x = a[k] as number[] | undefined, y = b[k] as number[] | undefined; if (x && y) o[k] = x.map((v, i) => lerp(v, y[i], w)); }
  return o;
};

export const OPEN: [number, number, number, number] = [0, 0, 0.03, 0.06];
export const FIST: [number, number, number, number] = [0.9, 0.95, 0.95, 1];
export const GRIP: [number, number, number, number] = [0.55, 0.62, 0.68, 0.74];
export const RELAX: [number, number, number, number] = [0.25, 0.3, 0.35, 0.4];

const CAT = "B. Transitions";
const PALL: (keyof Persona)[] = ["speed", "weight", "exag", "posture"];
const oneShot = (id: number, name: string, n: number, keys: string[], params: (keyof Persona)[], ev: (c: Ctx) => Layer, o: { blendIn?: number; blendOut?: number; travel?: boolean } = {}): Clip => ({
  id, name, cat: CAT, frames: (P) => Math.round(n / P.speed), loop: false, blendIn: o.blendIn ?? 6, blendOut: o.blendOut ?? 8, keys, params, travel: o.travel, eval: ev,
});

// ---------------------------------------------------------------- seated / kneeling geometry shared by 31-33
/** seat: surface height args.seat (default knee height), hip joint sits 0.07*S above it, args.back = how far behind the feet */
const seatInfo = (c: Ctx) => {
  const ci = c.ci, s = S(ci);
  const seat: number = c.args?.seat ?? ci.ankle + ci.sh * 0.98;
  const hy = seat + 0.07 * s, hz = -(c.args?.back ?? ci.th * 0.42);
  return { seat, hy, hz, ho: [0, hy - ci.hipY, hz] as V3 };
};
/** final seated pose (end of 31 = start of 32) */
const seatedSpec = (c: Ctx): Spec => {
  const ci = c.ci, s = S(ci), { ho } = seatInfo(c);
  const l: Layer = { ...stance(ci, c.P), hipOff: ho };
  const kL = kneeOf(ci, l, 1), kR = kneeOf(ci, l, -1);
  const thighL = v3(add3(ho, [ci.hx, ci.hipY, 0]), kL, 0.62), thighR = v3(add3(ho, [-ci.hx, ci.hipY, 0]), kR, 0.62);
  return { ho, spineRot: [0.06, 0, 0], headRot: [-0.02, 0, 0], hl: add3(thighL, [0.035 * s, 0.075 * s, 0]), hr: add3(thighR, [-0.035 * s, 0.075 * s, 0]),
    elbowL: [0.1, 0.1, 0.1], elbowR: [-0.1, 0.1, 0.1], curlL: [0.2, 0.35, 0.4, 0.45], curlR: [0.2, 0.35, 0.4, 0.45] };
};

// ================================================================ clips
export const TRANSITIONS: Clip[] = [
  // 26 start from standstill: sink back (anticipation), tip forward, a short first step (R) and a full stride (L) that lands
  //    exactly on the walk's contact pose (phase 0, same stride, same speed) with the arms already swinging.
  oneShot(26, "start from standstill", 28, ["stand", "anticipate (sink back, weight on L)", "tip forward (head leads)", "first step R (short)", "full stride L = walk contact"],
    ["speed", "weight", "exag", "swing", "posture"], (c) => {
      const ci = c.ci, P = c.P, u = c.u, X = P.exag, W = P.weight, k = K(ci), hx = ci.hx + 0.012;
      const cfg = WALK(ci), v = cfg.speed * P.speed, cyc = cfg.cadence * P.speed / 2, Lw = v * 0.6 / cyc;
      const ua = 0.2, D = v * (1 - ua) * c.dur / 2, g = clamp((u - ua) / (1 - ua)), rz = D * g * g;
      let l = pose(c, [
        { u: 0, d: {} },
        { u: 0.2, d: { hipOff: [0.025, -0.028 * W, -0.03], spineRot: [-0.07 * X, 0.04 * X, 0.02], headRot: [0.05, 0, 0], handL: [0.01, 0.01, -0.04], handR: [-0.01, 0.01, -0.04], squash: -0.02 } },
        { u: 0.46, d: { hipOff: [-0.01, -0.025 * W, 0.03], spineRot: [0.16 * X, -0.04, 0], headRot: [-0.12 * X, 0, 0] }, ease: easeIn },
        { u: 1, d: { hipOff: [0, -0.02, 0], spineRot: [0.06, 0, 0], headRot: [-0.04, 0, 0] } },
      ]);
      l = mixUpper(l, loco(ci, P, (u - 1) * c.dur, cfg), smooth((u - 0.3) / 0.62));
      l = putFeet({ ...l, root: [0, 0, rz, 0] }, stepAt(u, 0.6, 1.0, [hx, ci.ankle, 0], [hx, ci.ankle, D + Lw / 2], 0.07 * k, 0.5, 0.25),
        stepAt(u, 0.27, 0.6, [-hx, ci.ankle, 0], [-hx, ci.ankle, D - Lw / 3], 0.06 * k, 0.5, 0.2));
      return finish(c, l, {}, { fix: true, drift: 0.4 });
    }, { travel: true, blendOut: 6 }),

  // 27 stop with overshoot and settle: from the walk contact (L planted ahead), decelerate, R closes beside L with a dip,
  //    the upper body keeps going (overshoot forward, arms swing through), rocks back, settles.
  oneShot(27, "stop with overshoot and settle", 32, ["walk contact (L ahead)", "brake (R swings in)", "plant + dip", "overshoot forward", "rock back", "settle"],
    ["speed", "weight", "exag", "swing"], (c) => {
      const ci = c.ci, P = c.P, u = c.u, X = P.exag, W = P.weight, k = K(ci), hx = ci.hx + 0.012;
      const cfg = WALK(ci), v = cfg.speed * P.speed, cyc = cfg.cadence * P.speed / 2, Lw = v * 0.6 / cyc;
      const zF = Lw / 2, T = 2 * zF / v, t = c.t, rz = t < T ? v * t - v * t * t / (2 * T) : zF;
      let l = pose(c, [
        { u: 0, d: {} },
        { u: 0.3, d: { hipOff: [0, -0.02, -0.01], spineRot: [-0.04, 0, 0] } },
        { u: 0.45, d: { hipOff: [0, -0.04 * W, 0.0], spineRot: [0.04, 0, 0], squash: -0.03 * W } },
        { u: 0.6, d: { hipOff: [0, -0.022 * W, 0.035], spineRot: [0.2 * X, 0, 0], headRot: [-0.14 * X, 0, 0], handL: [0.02, 0.06, 0.12], handR: [-0.02, 0.06, 0.12], curlL: [0.3, 0.45, 0.5, 0.55], curlR: [0.3, 0.45, 0.5, 0.55] }, ease: easeOut },
        { u: 0.77, d: { hipOff: [0, -0.006, -0.012], spineRot: [-0.05 * X, 0, 0], headRot: [0.05, 0, 0], handL: [0, 0.01, -0.035], handR: [0, 0.01, -0.035] } },
        { u: 0.9, d: { spineRot: [0.015, 0, 0], handL: [0, 0, 0.008], handR: [0, 0, 0.008] } },
        { u: 1, d: {} },
      ]);
      l = mixUpper(l, loco(ci, P, t, cfg), 1 - smooth(u / 0.42));
      l = putFeet({ ...l, root: [0, 0, rz, 0] }, { p: [hx, ci.ankle, zF], pitch: 0, toe: 0, w: -1 },
        stepAt(u, 0.06, 0.45, [-hx, ci.ankle, -Lw / 3], [-hx, ci.ankle, zF], 0.065 * k, 0.5, 0.3));
      return finish(c, l, {}, { fix: true, drift: 0.6 });
    }, { travel: true, blendIn: 6 }),

  // 28 three-step turn: 180 deg (args.angle, args.right) in three planted steps L-R-L around the spot. Feet travel on arcs,
  //    each foot yaws with its step; head leads, chest follows, hips last; a dip after each contact, overshoot at the end.
  oneShot(28, "three-step turn", 40, ["look (head leads)", "step 1 L opens", "step 2 R crosses round", "step 3 L closes", "overshoot + settle"],
    ["speed", "weight", "exag", "swing"], (c) => {
      const ci = c.ci, u = c.u, X = c.P.exag, W = c.P.weight, k = K(ci);
      const dir = c.args?.right ? -1 : 1, A = (c.args?.angle ?? Math.PI) * dir, hx = ci.hx + 0.022;
      const seg = (u0: number, u1: number, y0: number, y1: number) => { const w = clamp((u - u0) / (u1 - u0)); return { yaw: lerp(y0, y1, easeIO(w)), w }; };
      const footYaw = (side: 0 | 1) => side === 0
        ? (u < 0.4 ? seg(0.1, 0.36, 0, A / 2) : seg(0.64, 0.88, A / 2, A))
        : seg(0.38, 0.66, 0, A);
      const F = (side: 0 | 1) => {
        const { yaw, w } = footYaw(side), lat = side === 0 ? hx : -hx;
        const air = w > 0 && w < 1, [x, z] = rotY(lat, 0, yaw);
        const pitch = air ? 0.35 * bump(w, -0.08, 0.5) - 0.15 * bump(w, 0.55, 1.04) : 0;
        return { p: [x, ci.ankle + (air ? Math.sin(Math.PI * w) * 0.06 * k : 0) + Math.max(0, pitch) * 0.03, z] as V3, yaw, pitch };
      };
      const fl = F(0), fr = F(1), ry = (fl.yaw + fr.yaw) / 2;
      const lead = (A * smooth((u - 0.02) / 0.62) - ry), lead2 = (A * smooth((u + 0.04) / 0.5) - ry);
      const dip = -0.022 * W * (bump(u, 0.35, 0.5) + bump(u, 0.65, 0.8) + bump(u, 0.87, 1));
      const settle = dir * 0.12 * X * bump(u, 0.82, 1.0);
      let l = pose(c, [
        { u: 0, d: {} },
        { u: 0.1, d: { hipOff: [0, -0.02 * W, 0], headRot: [0.06, 0, 0], handL: [0.03, 0.03, 0], handR: [-0.03, 0.03, 0] } },
        { u: 0.5, d: { hipOff: [0, -0.012, 0], spineRot: [0.05, 0, 0], handL: [0.06, 0.06, 0.02], handR: [-0.06, 0.06, 0.02], curlL: [0.15, 0.2, 0.25, 0.3], curlR: [0.15, 0.2, 0.25, 0.3] } },
        { u: 0.88, d: { handL: [0.03, 0.02, 0], handR: [-0.03, 0.02, 0] } },
        { u: 1, d: {} },
      ]);
      const sp = l.spineRot!, hd = l.headRot!;
      l = { ...l, root: [0, 0, 0, ry], hipOff: add3(l.hipOff!, [0, dip, 0]), hipRot: [0, clamp(lead * 0.25, -0.35, 0.35), 0],
        spineRot: [sp[0], sp[1] + clamp(lead * 0.55, -0.6, 0.6) * X - settle, sp[2] - dir * 0.04 * Math.sin(Math.PI * clamp((u - 0.1) / 0.8))],
        headRot: [hd[0], hd[1] + clamp(lead2 * 0.6, -0.7, 0.7) * X + settle * 0.4, hd[2]] };
      const loc = (f: { p: V3; yaw: number; pitch: number }) => { const [x, z] = rotY(f.p[0], f.p[2], -ry); return { p: [x, f.p[1], z] as V3, y: f.yaw - ry }; };
      const L = loc(fl), R = loc(fr);
      l = { ...l, footL: L.p, footR: R.p, footYawL: L.y, footYawR: R.y, footPitchL: fl.pitch, footPitchR: fr.pitch,
        kneeL: [L.p[0] + Math.sin(L.y) * 0.9, ci.hipY * 0.6, L.p[2] + Math.cos(L.y) * 0.9], kneeR: [R.p[0] + Math.sin(R.y) * 0.9, ci.hipY * 0.6, R.p[2] + Math.cos(R.y) * 0.9] };
      return finish(c, l, {}, { fix: true, drift: 0.5 });
    }, { travel: true }),

  // 29 quick spin turn: crouch + wind-up the other way, a small hop that spins 180 deg (args.angle, args.right) with arms
  //    tucked, land in a squash, the upper body overshoots and settles. Feet are only rotated while airborne.
  oneShot(29, "quick spin turn", 24, ["wind-up (crouch, counter-twist)", "hop + spin (arms tucked)", "land (squash)", "overshoot", "settle"],
    ["speed", "weight", "exag", "bounce"], (c) => {
      const ci = c.ci, u = c.u, X = c.P.exag, W = c.P.weight, k = K(ci), s = S(ci);
      const dir = c.args?.right ? -1 : 1, A = (c.args?.angle ?? Math.PI) * dir;
      const u0 = 0.3, u1 = 0.62, w = clamp((u - u0) / (u1 - u0));
      const hop = 0.05 * k * c.P.bounce * Math.sin(Math.PI * w), yaw = A * easeIO(w);
      const tuckL: V3 = [ci.sx * 0.5, ci.shY - 0.32 * s, 0.24 * s], tuckR: V3 = [-ci.sx * 0.5, ci.shY - 0.3 * s, 0.24 * s];
      const l = pose(c, [
        { u: 0, d: {} },
        { u: 0.28, d: { hipOff: [0, -0.07 * k * W, 0], spineRot: [0.12, -0.38 * X * dir, 0], headRot: [0.04, 0.3 * X * dir, 0], squash: -0.04,
          handL: [0.1, 0.12, 0.1], handR: [-0.06, 0.1, -0.12], curlL: [0.4, 0.5, 0.55, 0.6], curlR: [0.4, 0.5, 0.55, 0.6] } },
        { u: 0.36, d: { hipOff: [0, 0.0, 0], spineRot: [-0.04, 0.0, 0], headRot: [-0.04, 0.35 * X * dir, 0], squash: 0.05, hl: tuckL, hr: tuckR,
          fl: [ci.hx + 0.01, ci.ankle + 0.03 * k, -0.02], fr: [-ci.hx - 0.01, ci.ankle + 0.05 * k, -0.04], footPitchL: 0.5, footPitchR: 0.6, curlL: [0.7, 0.8, 0.85, 0.9], curlR: [0.7, 0.8, 0.85, 0.9] }, ease: easeOut },
        { u: 0.5, d: { spineRot: [0, 0.2 * X * dir, 0], headRot: [-0.05, 0.25 * X * dir, 0], squash: 0.03, hl: tuckL, hr: tuckR,
          fl: [ci.hx + 0.01, ci.ankle + 0.06 * k, 0.0], fr: [-ci.hx - 0.01, ci.ankle + 0.08 * k, -0.03], footPitchL: 0.3, footPitchR: 0.4, curlL: [0.7, 0.8, 0.85, 0.9], curlR: [0.7, 0.8, 0.85, 0.9] } },
        { u: 0.62, d: { spineRot: [0.04, 0.22 * X * dir, 0], headRot: [0, 0.12 * X * dir, 0], squash: 0.02, footPitchL: -0.1, footPitchR: -0.1, handL: [0.1, 0.15, 0.06], handR: [-0.1, 0.15, 0.06] }, ease: easeIn },
        { u: 0.7, d: { hipOff: [0, -0.07 * k * W, 0], spineRot: [0.16 * X, 0.16 * X * dir, -0.05 * dir], headRot: [-0.06, -0.05 * dir, 0], squash: -0.08 * W,
          handL: [0.16, 0.22, 0.04], handR: [-0.16, 0.22, 0.04], curlL: OPEN, curlR: OPEN, spreadL: 0.8, spreadR: 0.8 }, ease: easeOut },
        { u: 0.84, d: { hipOff: [0, -0.005, 0], spineRot: [-0.04, -0.06 * X * dir, 0.02 * dir], headRot: [0.02, -0.04 * dir, 0], squash: 0.015, handL: [0.03, 0.02, 0], handR: [-0.03, 0.02, 0] }, ease: easeIO },
        { u: 1, d: {} },
      ]);
      return finish(c, { ...l, root: [0, hop, 0, yaw] }, {}, { drift: 0.4 });
    }),

  // 30 pivot to look back: feet stay planted, a small counter-turn, then hips, chest and head wind round to look back over
  //    the shoulder (args.right for the other side), the far foot pivots on its ball; hold (drifting), then unwind.
  oneShot(30, "pivot to look back", 50, ["counter-turn (dip)", "wind round (head leads, overshoot)", "look back (hold, drift)", "unwind", "front"],
    PALL, (c) => {
      const ci = c.ci, X = c.P.exag, W = c.P.weight, d = c.args?.right ? -1 : 1, s = S(ci);
      const look: Spec = { hipRot: [0, 0.42 * X * d, 0], spineRot: [-0.03, 0.72 * X * d, 0.05 * d], headRot: [-0.1, 0.92 * X * d, -0.06 * d], hipOff: [0.015 * d, -0.022 * W, -0.01],
        handL: d > 0 ? [0.02, 0.02, -0.05] : [-0.12 * s, 0.1, 0.17 * s], handR: d > 0 ? [0.12 * s, 0.1, 0.17 * s] : [-0.02, 0.02, -0.05],
        fr: d > 0 ? [-ci.hx - 0.02, ci.ankle + 0.025, -0.03] : undefined, fl: d < 0 ? [ci.hx + 0.02, ci.ankle + 0.025, -0.03] : undefined,
        footPitchR: d > 0 ? 0.42 : 0, footPitchL: d < 0 ? 0.42 : 0, footYawR: d > 0 ? 0.45 : 0, footYawL: d < 0 ? -0.45 : 0, toeR: d > 0 ? -0.35 : 0, toeL: d < 0 ? -0.35 : 0,
        curlL: [0.2, 0.3, 0.35, 0.4], curlR: [0.2, 0.3, 0.35, 0.4] };
      const l = pose(c, [
        { u: 0, d: {} },
        { u: 0.12, d: { hipRot: [0, -0.05 * d, 0], spineRot: [0.04, -0.1 * X * d, 0], headRot: [0.08, -0.08 * d, 0], hipOff: [0, -0.015 * W, 0] } },
        { u: 0.3, d: { ...look, headRot: [-0.14, 1.02 * X * d, -0.08 * d], spineRot: [-0.04, 0.8 * X * d, 0.06 * d] }, ease: easeOut },
        { u: 0.4, d: look, ease: easeIO },
        { u: 0.68, d: { ...look, headRot: [-0.04, 0.88 * X * d, 0.05 * d] } },
        { u: 0.86, d: { hipRot: [0, -0.03 * d, 0], spineRot: [0.02, -0.06 * X * d, 0], headRot: [0.02, -0.1 * d, 0] }, ease: easeIO },
        { u: 1, d: {} },
      ]);
      return finish(c, l, {}, { drift: 1 });
    }),

  // 31 sit down: glance back at the seat (args.seat = surface height, default knee height; args.back = seat depth),
  //    bend and lower with arms forward as a counterweight, contact (squash), rock back, settle hands on thighs.
  oneShot(31, "sit down", 46, ["glance back at seat", "bend (arms counterweight)", "lower", "contact (squash)", "rock back", "seated (hands on thighs)"],
    PALL, (c) => {
      const ci = c.ci, X = c.P.exag, W = c.P.weight, s = S(ci), { ho } = seatInfo(c), end = seatedSpec(c);
      const l = pose(c, [
        { u: 0, d: {} },
        { u: 0.14, d: { hipOff: [0, 0.006, 0], spineRot: [0.02, 0.18 * X, 0], headRot: [0.28, 0.55 * X, 0.05], hl: [ci.sx + 0.08, ci.shY - ci.arm * 0.9, 0.0], hr: [-ci.sx - 0.08, ci.shY - ci.arm * 0.9, 0.0] } },
        { u: 0.32, d: { ho: [0, -0.07 * W, ho[2] * 0.35], spineRot: [0.24 * X, 0.04, 0], headRot: [-0.05, 0, 0], hl: [ci.sx + 0.06, ci.shY - 0.52 * s, 0.2 * s], hr: [-ci.sx - 0.06, ci.shY - 0.52 * s, 0.2 * s],
          curlL: [0.2, 0.25, 0.3, 0.35], curlR: [0.2, 0.25, 0.3, 0.35] } },
        { u: 0.54, d: { ho: [0, ho[1] + 0.035, ho[2]], spineRot: [0.42 * X, 0, 0], headRot: [-0.28, 0, 0], hl: [ci.sx + 0.02, ci.shY - 0.3 * s, 0.42 * s], hr: [-ci.sx - 0.02, ci.shY - 0.3 * s, 0.42 * s] } },
        { u: 0.63, d: { ho: [0, ho[1] - 0.012 * W, ho[2]], spineRot: [0.3 * X, 0, 0], headRot: [-0.16, 0, 0], squash: -0.05 * W, hl: [ci.sx + 0.02, ci.shY - 0.42 * s, 0.34 * s], hr: [-ci.sx - 0.02, ci.shY - 0.42 * s, 0.34 * s] }, ease: easeIn },
        { u: 0.76, d: { ...end, ho: [0, ho[1] + 0.004, ho[2]], spineRot: [-0.09 * X, 0, 0], headRot: [0.04, 0, 0], squash: 0.012, hl: add3(end.hl!, [0, 0.05, 0.04]), hr: add3(end.hr!, [0, 0.05, 0.04]) }, ease: easeOut },
        { u: 0.88, d: { ...end, spineRot: [0.09, 0, 0], hl: add3(end.hl!, [0, 0.008, 0]), hr: add3(end.hr!, [0, 0.008, 0]) } },
        { u: 1, d: end },
      ], { L: "char", R: "char" });
      return finish(c, l, { L: "char", R: "char" }, { drift: 0.8 });
    }),

  // 32 stand up (from the seated pose of 31, same args.seat): hands leave the thighs, lean forward over the feet, push
  //    off the knees, rise with an overshoot onto the balls of the feet, settle.
  oneShot(32, "stand up", 40, ["seated", "anticipate (sit back, hands lift)", "lean forward (hands on knees)", "push off", "rise (overshoot)", "settle"],
    PALL, (c) => {
      const ci = c.ci, X = c.P.exag, W = c.P.weight, s = S(ci), { ho } = seatInfo(c), st = seatedSpec(c);
      const kL = kneeOf(ci, { ...stance(ci, c.P), hipOff: ho }, 1), kR = kneeOf(ci, { ...stance(ci, c.P), hipOff: ho }, -1);
      const l = pose(c, [
        { u: 0, d: st },
        { u: 0.16, d: { ...st, spineRot: [-0.06 * X, 0, 0], headRot: [-0.08, 0, 0], hl: add3(st.hl!, [0.01, 0.05, 0.02]), hr: add3(st.hr!, [-0.01, 0.05, 0.02]) } },
        { u: 0.38, d: { ho: [0, ho[1] + 0.01, ho[2] * 0.85], spineRot: [0.55 * X, 0, 0], headRot: [-0.4, 0, 0], hl: add3(kL, [0.03, 0.07 * s, 0.03]), hr: add3(kR, [-0.03, 0.07 * s, 0.03]), curlL: [0.3, 0.5, 0.55, 0.6], curlR: [0.3, 0.5, 0.55, 0.6] }, ease: easeIO },
        { u: 0.52, d: { ho: [0, ho[1] + 0.1 * K(ci), ho[2] * 0.4], spineRot: [0.45 * X, 0, 0], headRot: [-0.3, 0, 0], hl: add3(kL, [0.04, 0.12 * s, 0.1 * s]), hr: add3(kR, [-0.04, 0.12 * s, 0.1 * s]) }, ease: easeIn },
        { u: 0.7, d: { ho: [0, 0.014, 0.012], spineRot: [-0.07 * X, 0, 0], headRot: [0.03, 0, 0], footPitchL: 0.14, footPitchR: 0.14, toeL: -0.12, toeR: -0.12, squash: 0.02,
          hl: [ci.sx + 0.1, ci.shY - ci.arm * 0.82, 0.12 * s], hr: [-ci.sx - 0.1, ci.shY - ci.arm * 0.82, 0.12 * s] }, ease: easeOut },
        { u: 0.85, d: { ho: [0, -0.014 * W, 0], spineRot: [0.035, 0, 0], squash: -0.012, hl: [ci.sx + 0.07, ci.shY - ci.arm * 0.92, -0.01], hr: [-ci.sx - 0.07, ci.shY - ci.arm * 0.92, -0.01] } },
        { u: 1, d: {} },
      ], { L: "char", R: "char" });
      return finish(c, l, { L: "char", R: "char" }, { drift: 0.6 });
    }),

  // 33 kneel (right knee down): shift onto L, step L forward, R foot goes back as the hips lower, knee contact (squash),
  //    settle upright with the L hand on the L knee, head slightly bowed.
  oneShot(33, "kneel", 46, ["weight onto L", "L steps forward", "lower (R foot back)", "knee contact (squash)", "settle (hand on knee)"],
    PALL, (c) => {
      const ci = c.ci, u = c.u, X = c.P.exag, W = c.P.weight, k = K(ci), s = S(ci), hx = ci.hx + 0.012;
      const yk = 0.045 * s, kh = yk + ci.th * 0.985, hz = -0.08 * k;
      const zLf = hz + ci.th * 0.95, kz = hz + 0.03 * k, aY = ci.ankle + 0.045 * s, az = kz - Math.sqrt(Math.max(0.001, ci.sh * ci.sh - (aY - yk) ** 2));
      const fin: Layer = { ...stance(ci, c.P), hipOff: [0, kh - ci.hipY, hz], footL: [hx, ci.ankle, zLf], footR: [-hx, aY, az] };
      const kL = kneeOf(ci, fin, 1);
      const handK = add3(kL, [0.04 * s, 0.075 * s, -0.01]);
      const handRz: V3 = [-ci.sx - 0.09 * s, kh + 0.1 * s, hz - 0.02];
      let l = pose(c, [
        { u: 0, d: {} },
        { u: 0.12, d: { hipOff: [0.035, 0.0, 0.0], spineRot: [0.03, 0, -0.04], headRot: [0.2, 0, 0] } },
        { u: 0.3, d: { hipOff: [0.02, -0.04 * W, 0.05 * k], spineRot: [0.12 * X, 0, -0.02], headRot: [0.1, 0, 0], handL: [0.04, 0.05, 0.06], handR: [-0.06, 0.08, 0.02] } },
        { u: 0.52, d: { ho: [0.005, (kh - ci.hipY) * 0.55, hz * 0.3], spineRot: [0.22 * X, 0, 0], headRot: [0.0, 0, 0], handL: [0.06, 0.12, 0.12], handR: [-0.1, 0.12, -0.02] } },
        { u: 0.68, d: { ho: [0, kh - ci.hipY - 0.014 * W, hz], spineRot: [0.16 * X, 0, 0], headRot: [0.05, 0, 0], squash: -0.04 * W, hl: add3(handK, [0.02, 0.08, 0.06]), handR: [-0.08, 0.06, 0] }, ease: easeIn },
        { u: 0.8, d: { ho: [0, kh - ci.hipY + 0.005, hz], spineRot: [-0.05 * X, 0, 0], headRot: [0.05, 0, 0], squash: 0.01, hl: add3(handK, [0, 0.01, 0]), hr: handRz }, ease: easeOut },
        { u: 1, d: { ho: [0, kh - ci.hipY, hz], spineRot: [0.06, 0, 0], headRot: [0.22 * X, 0, 0], hl: handK, hr: handRz, curlL: [0.3, 0.45, 0.5, 0.55], curlR: [0.15, 0.2, 0.25, 0.3] } },
      ], { L: "char", R: "chest" });
      const FL = stepAt(u, 0.12, 0.32, [hx, ci.ankle, 0], [hx, ci.ankle, zLf], 0.06 * k);
      const wr = clamp((u - 0.34) / 0.34), er = easeIO(wr);
      const FR: FootSt = { p: [-hx, lerp(ci.ankle, aY, er) + Math.sin(Math.PI * wr) * 0.07 * k, lerp(0, az, er)], pitch: 1.2 * smooth((u - 0.4) / 0.3), toe: -1.1 * smooth((u - 0.45) / 0.25), w: wr };
      l = putFeet(l, FL, FR);
      l = { ...l, kneeR: [-hx, 0, 1], kneeL: [hx + 0.02, ci.hipY, 1] };
      return finish(c, l, { L: "char", R: "chest" }, { fix: true, drift: 0.8 });
    }),

  // 34 lie down (ends on the back): squat, reach back to the floor, sit down (squash), slide the feet out, roll back onto the
  //    back (tumble), legs stretch out (L knee up), hands settle on the belly, head stays propped.
  oneShot(34, "lie down", 72, ["look down", "squat (arms forward)", "hands back to floor", "sit (squash)", "lean back on hands", "roll back (tumble)", "lying (hands on belly)"],
    ["speed", "weight", "exag"], (c) => {
      const ci = c.ci, X = c.P.exag, W = c.P.weight, k = K(ci), s = S(ci), hx = ci.hx + 0.012;
      const p = 0.15 * s, hSit = 0.07 * s + 0.025 - ci.hipY, TB = -1.52;
      const keys: TK[] = [
        { u: 0, d: { tumbleY: p } },
        { u: 0.1, d: { tumbleY: p, hipOff: [0, -0.02, 0], spineRot: [0.1, 0, 0], headRot: [0.28, 0, 0] } },
        { u: 0.3, d: { tumbleY: p, ho: [0, -0.3 * k * W, -0.03], spineRot: [0.4 * X, 0, 0], headRot: [-0.18, 0, 0] } },
        { u: 0.42, d: { tumbleY: p, ho: [0, hSit + 0.07, -0.06], spineRot: [0.3, 0, 0], headRot: [0.05, 0, 0] } },
        { u: 0.5, d: { tumbleY: p, ho: [0, hSit, -0.04], spineRot: [0.12, 0, 0], headRot: [0.1, 0, 0], squash: -0.05 * W }, ease: easeIn },
        { u: 0.6, d: { tumbleY: p, tumble: [-0.18, 0, 0], ho: [0, hSit, -0.04], spineRot: [-0.1 * X, 0, 0], headRot: [0.12, 0, 0], footPitchL: 0, footPitchR: 0 } },
        { u: 0.84, d: { tumbleY: p, tumble: [TB - 0.06 * X, 0, 0], ho: [0, hSit, -0.04], spineRot: [0.14, 0, 0], headRot: [0.45, 0.1, 0], footPitchL: 1.3, footPitchR: 0.15 }, ease: easeIO },
        { u: 0.92, d: { tumbleY: p, tumble: [TB + 0.02, 0, 0], ho: [0, hSit, -0.04], spineRot: [0.1, 0, 0], headRot: [0.35, 0.2, 0], footPitchL: 1.3, footPitchR: 0.15, squash: -0.02 }, ease: easeOut },
        { u: 1, d: { tumbleY: p, tumble: [TB, 0, 0], ho: [0, hSit, -0.04], spineRot: [0.12, 0, 0], headRot: [0.38, 0.28, 0.04], footPitchL: 1.3, footPitchR: 0.2 } },
      ];
      const body = (uu: number) => pose(c, keys, {}, uu);
      const B84 = body(0.84), B0 = body(0);
      const G = (b: Layer, q: V3) => charToGround(ci, b, chestToChar(ci, b, q));
      const sh0 = B0.handL!, shR0 = B0.handR!;
      const belL = G(B84, [0.07 * s, ci.shY - 0.36 * s, 0.24 * s]), belR = G(B84, [-0.07 * s, ci.shY - 0.42 * s, 0.26 * s]);
      const hip84 = charToGround(ci, B84, [0, ci.hipY + hSit, -0.04]);
      const hands = (sg: number) => vkey([
        { u: 0, v: G(B0, sg > 0 ? sh0 : shR0) },
        { u: 0.12, v: G(body(0.12), sg > 0 ? sh0 : shR0) },
        { u: 0.3, v: [sg * (ci.sx + 0.1), ci.shY * 0.48, 0.32 * s] },
        { u: 0.44, v: [sg * (ci.sx + 0.11), 0.04, -0.3 * s] },
        { u: 0.62, v: [sg * (ci.sx + 0.11), 0.04, -0.3 * s] },
        { u: 0.74, v: [sg * (ci.sx + 0.18), 0.22 * s, -0.16 * s] },
        { u: 0.86, v: sg > 0 ? belL : belR },
        { u: 1, v: add3(sg > 0 ? belL : belR, [0, 0.005, 0]) },
      ], c.u);
      const feet = (sg: number) => vkey([
        { u: 0, v: [sg * hx, ci.ankle, 0] },
        { u: 0.5, v: [sg * hx, ci.ankle, 0] },
        { u: 0.62, v: [sg * (hx + 0.02), ci.ankle, 0.2 * k] },
        { u: 0.86, v: sg > 0 ? [hx + 0.02, ci.ankle, hip84[2] + ci.leg * 0.55] : [-hx - 0.03, ci.ankle + 0.02, hip84[2] + ci.leg * 0.98] },
        { u: 1, v: sg > 0 ? [hx + 0.02, ci.ankle, hip84[2] + ci.leg * 0.55] : [-hx - 0.04, ci.ankle + 0.02, hip84[2] + ci.leg * 0.98] },
      ], c.u);
      let l = body(c.u);
      l = { ...l, footL: groundToChar(ci, l, feet(1)), footR: groundToChar(ci, l, feet(-1)), kneeL: [hx, ci.hipY, 1.2], kneeR: [-hx, ci.hipY, 1.2] };
      const hl = groundToChar(ci, l, hands(1)), hr = groundToChar(ci, l, hands(-1));
      l = drift(c, l, 0.6);
      return { ...l, handL: charToChest(ci, l, hl), handR: charToChest(ci, l, hr), curlL: [0.2, 0.3, 0.35, 0.4], curlR: [0.2, 0.3, 0.35, 0.4],
        elbowL: [ci.sx + 0.6, ci.shY - 0.2, -0.3], elbowR: [-ci.sx - 0.6, ci.shY - 0.2, -0.3] };
    }, { blendOut: 10 }),

  // 35 get up from a fall: starts on the last pose of clip 20 (face down). Head lifts, hands plant by the chest, push up,
  //    knees come under (all fours), L foot forward (half kneel, hand on knee), push up to standing, overshoot, settle.
  //    Hands and feet are planted in the ground frame; root travels to where the feet end up.
  oneShot(35, "get up from a fall", 72, ["face down (end of 20)", "head up, hands plant", "push up", "all fours", "half kneel (hand on knee)", "rise", "overshoot", "settle"],
    ["speed", "weight", "exag"], (c) => {
      const ci = c.ci, X = c.P.exag, W = c.P.weight, k = K(ci), s = S(ci), hx = ci.hx + 0.012, p = 0.02;
      const zH = (ci.shY - p) * Math.sin(1.45) - 0.12 * s, hxH = ci.sx + 0.13 * s;
      const zA = zH - (ci.shY - ci.hipY) * 0.95, hA = ci.th * 0.95 + 0.035 * s;
      const kh = 0.045 * s + ci.th * 0.985, zLf = zA + ci.th * 0.95, Zf = zLf;
      const rootZ = (uu: number) => Zf * smooth((uu - 0.6) / 0.32);
      const keys: TK[] = [
        { u: 0, d: { tumbleY: p, tumble: [1.45, 0, 0], headRot: [-0.5 * X, 0.3 * X, 0] } },
        { u: 0.14, d: { tumbleY: p, tumble: [1.43, 0, 0], headRot: [-0.8, 0.05, 0], spineRot: [-0.04, 0, 0] } },
        { u: 0.34, d: { tumbleY: p, tumble: [1.0, 0, 0], headRot: [-0.6, 0, 0], spineRot: [-0.08, 0, 0], squash: 0.02 }, ease: (t) => easeIO(t) ** (0.8 + 0.4 * W) },
        { u: 0.44, d: { tumbleY: p, tumble: [0.45, 0, 0], ho: [0, -0.16, 0.3], hipRot: [0.3, 0, 0], spineRot: [0.25, 0, 0], headRot: [-0.75, 0, 0], footPitchL: 0.7, footPitchR: 0.7 } },
        { u: 0.52, d: { tumbleY: p, ho: [0, hA - ci.hipY, zA], hipRot: [0.52, 0, 0], spineRot: [0.55, 0, 0], headRot: [-0.85, 0, 0], footPitchL: 1.2, footPitchR: 1.2, toeL: -1.0, toeR: -1.0 } },
        { u: 0.66, d: { tumbleY: p, ho: [0, kh - ci.hipY, zA + 0.02], hipRot: [0.12, 0, 0], spineRot: [0.32, 0, 0], headRot: [-0.3, 0, 0], footPitchR: 1.2, toeR: -1.1, squash: -0.02 } },
        { u: 0.82, d: { tumbleY: p, ho: [0, -0.02 * W, Zf - 0.02], spineRot: [0.3 * X, 0, 0], headRot: [-0.2, 0, 0] }, ease: easeIO },
        { u: 0.9, d: { tumbleY: p, ho: [0, 0.014, Zf + 0.01], spineRot: [-0.07 * X, 0, 0], headRot: [0.04, 0, 0], squash: 0.015 }, ease: easeOut },
        { u: 1, d: { tumbleY: p, ho: [0, 0, Zf] } },
      ];
      const body = (uu: number): Layer => { const l = pose(c, keys, {}, uu), rz = rootZ(uu), h = l.hipOff!; return { ...l, root: [0, 0, rz, 0], hipOff: [h[0], h[1], h[2] - (uu >= 0.5 ? rz : 0)] }; };
      // the ho z keys from 0.52 on are ground z; before that root = 0 so char = ground
      const G = (b: Layer, q: V3) => charToGround(ci, b, chestToChar(ci, b, q));
      const st = stance(ci, c.P), B0 = body(0);
      const h20 = (sg: number): V3 => add3(sg > 0 ? st.handL : st.handR, [sg * 0.25 * X, 0.5 * X, 0.3 * X]);
      const plant = (sg: number): V3 => [sg * hxH, 0.04, zH];
      const fin = (sg: number, uu: number): V3 => G(body(uu), add3(sg > 0 ? st.handL : st.handR, [0, 0, 0]));
      const kL = kneeOf(ci, { ...st, hipOff: [0, kh - ci.hipY, zA + 0.02 - rootZ(0.66)], footL: [hx, ci.ankle, zLf - rootZ(0.66)] }, 1);
      const onKnee: V3 = add3([kL[0], kL[1], kL[2] + rootZ(0.66)], [0.04 * s, 0.075 * s, 0]);
      const hands = (sg: number) => vkey([
        { u: 0, v: G(B0, h20(sg)) },
        { u: 0.07, v: add3(v3(G(B0, h20(sg)), plant(sg), 0.5), [0, 0.12 * s, 0]) },
        { u: 0.15, v: plant(sg), ease: easeOut },
        { u: sg > 0 ? 0.56 : 0.62, v: plant(sg) },
        ...(sg > 0 ? [{ u: 0.66, v: onKnee }, { u: 0.74, v: onKnee }] : [{ u: 0.72, v: [-hxH - 0.05, 0.4 * s, zA + 0.1] as V3 }]),
        { u: 0.86, v: fin(sg, 0.86) },
        { u: 1, v: fin(sg, 1) },
      ], c.u);
      const f0 = (sg: number) => charToGround(ci, B0, [sg * (hx + 0.05 * X), ci.ankle, -0.05 * X]);
      const fA = (sg: number): V3 => [sg * hx, ci.ankle + 0.03 * s, zA - ci.sh * 0.92];
      const u = c.u;
      const FL = u < 0.53 ? { p: vkey([{ u: 0, v: f0(1) }, { u: 0.36, v: f0(1) }, { u: 0.52, v: fA(1) }], u), pitch: 0, toe: 0, w: -1 } : stepAt(u, 0.53, 0.65, fA(1), [hx, ci.ankle, zLf], 0.07 * k, 0.1, 0.2);
      const FR = u < 0.53 ? { p: vkey([{ u: 0, v: f0(-1) }, { u: 0.38, v: f0(-1) }, { u: 0.52, v: fA(-1) }], u), pitch: 0, toe: 0, w: -1 } : stepAt(u, 0.68, 0.84, fA(-1), [-hx, ci.ankle, Zf], 0.08 * k, 0.6, 0.25);
      let l = body(u);
      l = { ...l, footL: groundToChar(ci, l, FL.p), footR: groundToChar(ci, l, FR.p), footPitchL: (l.footPitchL ?? 0) + FL.pitch, footPitchR: (l.footPitchR ?? 0) + FR.pitch,
        kneeL: [hx, u < 0.6 ? 0 : ci.hipY, 1], kneeR: [-hx, u < 0.6 ? 0 : ci.hipY * 0.5, 1] };
      if (u > 0.6) l = legFix(ci, l);
      l = drift(c, l, 0.5);
      return { ...l, handL: charToChest(ci, l, groundToChar(ci, l, hands(1))), handR: charToChest(ci, l, groundToChar(ci, l, hands(-1))),
        curlL: u < 0.6 ? [0.1, 0.1, 0.15, 0.2] : [0.3, 0.45, 0.5, 0.55], curlR: u < 0.64 ? [0.1, 0.1, 0.15, 0.2] : RELAX,
        elbowL: u < 0.6 ? [ci.sx + 0.5, ci.shY, -0.5] : [ci.sx + 0.5, ci.shY - 0.25, -0.4], elbowR: u < 0.64 ? [-ci.sx - 0.5, ci.shY, -0.5] : [-ci.sx - 0.5, ci.shY - 0.25, -0.4] };
    }, { blendIn: 10, travel: true }),

  // 36 jump (in place): crouch with arms back (anticipation), explode up (stretch, arms up, toes), tuck at the apex,
  //    extend for landing, impact squash, rebound overshoot, settle. Air time sets a ballistic height (* P.bounce).
  oneShot(36, "jump", 40, ["crouch (arms back)", "takeoff (stretch)", "apex (tuck)", "extend", "land (squash)", "rebound", "settle"],
    ["speed", "weight", "bounce", "exag"], (c) => {
      const ci = c.ci, u = c.u, X = c.P.exag, W = c.P.weight, k = K(ci), s = S(ci);
      const u0 = 0.36, u1 = 0.7, T = (u1 - u0) * c.dur, Hj = Math.min(0.55 * k, 9.81 * T * T / 8) * c.P.bounce;
      const w = clamp((u - u0) / (u1 - u0)), y = 4 * Hj * w * (1 - w);
      const l = pose(c, [
        { u: 0, d: {} },
        { u: 0.12, d: { hipOff: [0, -0.03 * W, 0], spineRot: [0.08, 0, 0], headRot: [0.05, 0, 0], handL: [0.02, 0.02, 0.04], handR: [-0.02, 0.02, 0.04] } },
        { u: 0.3, d: { hipOff: [0, -0.16 * k * W, -0.02], spineRot: [0.42 * X, 0, 0], headRot: [-0.38, 0, 0], squash: -0.05 * W, handL: [0.05, 0.14 * s, -0.24 * s], handR: [-0.05, 0.14 * s, -0.24 * s],
          curlL: [0.3, 0.4, 0.45, 0.5], curlR: [0.3, 0.4, 0.45, 0.5] }, ease: easeIO },
        { u: 0.37, d: { hipOff: [0, 0.01, 0.01], spineRot: [-0.08 * X, 0, 0], headRot: [-0.2, 0, 0], squash: 0.07, footPitchL: 0.75, footPitchR: 0.75, toeL: -0.5, toeR: -0.5,
          handL: [0.16, 0.6 * s, 0.42 * s], handR: [-0.16, 0.6 * s, 0.42 * s], curlL: OPEN, curlR: OPEN, spreadL: 0.6, spreadR: 0.6 }, ease: easeIn },
        { u: 0.53, d: { hipOff: [0, -0.05 * k, 0.0], spineRot: [0.12, 0, 0], headRot: [-0.1, 0, 0], squash: 0.0, fl: [ci.hx + 0.03, ci.ankle + 0.13 * k, 0.05 * k], fr: [-ci.hx - 0.03, ci.ankle + 0.13 * k, 0.05 * k],
          footPitchL: 0.35, footPitchR: 0.35, handL: [0.22, 0.55 * s, 0.32 * s], handR: [-0.22, 0.55 * s, 0.32 * s], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 }, ease: easeOut },
        { u: 0.68, d: { hipOff: [0, 0.0, 0], spineRot: [0.04, 0, 0], headRot: [0.05, 0, 0], squash: 0.04, fl: [ci.hx + 0.02, ci.ankle + 0.01, 0.02], fr: [-ci.hx - 0.02, ci.ankle + 0.01, 0.02],
          footPitchL: 0.15, footPitchR: 0.15, handL: [0.14, 0.4 * s, 0.14 * s], handR: [-0.14, 0.4 * s, 0.14 * s] }, ease: easeIn },
        { u: 0.71, d: { hipOff: [0, -0.02, 0], spineRot: [0.08, 0, 0], squash: 0.0, fl: [ci.hx + 0.02, ci.ankle, 0.02], fr: [-ci.hx - 0.02, ci.ankle, 0.02], handL: [0.14, 0.3 * s, 0.14 * s], handR: [-0.14, 0.3 * s, 0.14 * s] }, ease: (t) => t },
        { u: 0.77, d: { hipOff: [0, -0.13 * k * W, 0.0], spineRot: [0.32 * X, 0, 0], headRot: [0.12, 0, 0], squash: -0.11 * W, fl: [ci.hx + 0.02, ci.ankle, 0.02], fr: [-ci.hx - 0.02, ci.ankle, 0.02],
          handL: [0.1, 0.18 * s, 0.24 * s], handR: [-0.1, 0.18 * s, 0.24 * s], curlL: [0.2, 0.25, 0.3, 0.35], curlR: [0.2, 0.25, 0.3, 0.35] }, ease: easeOut },
        { u: 0.88, d: { hipOff: [0, 0.008, 0], spineRot: [-0.05, 0, 0], headRot: [-0.03, 0, 0], squash: 0.02, fl: [ci.hx + 0.02, ci.ankle, 0.02], fr: [-ci.hx - 0.02, ci.ankle, 0.02], handL: [0.02, 0.0, 0.03], handR: [-0.02, 0.0, 0.03] }, ease: easeIO },
        { u: 1, d: { fl: [ci.hx + 0.02, ci.ankle, 0.02], fr: [-ci.hx - 0.02, ci.ankle, 0.02] } },
      ]);
      return finish(c, { ...l, root: [0, y, 0, 0] }, {}, { fix: true, drift: 0.4 });
    }),

  // 37 leap across a gap (args.dist, default 1.2 * leg): crouch and lean, swing the arms, push off (hips lead), split leap
  //    in the air (L leg forward, opposite arm), both feet land together, squash, teeter at the edge (windmill), settle.
  oneShot(37, "leap across a gap", 44, ["eye the gap", "crouch (arms back)", "push off", "split leap (airborne)", "land (squash)", "teeter (windmill)", "settle"],
    ["speed", "weight", "bounce", "exag"], (c) => {
      const ci = c.ci, u = c.u, X = c.P.exag, W = c.P.weight, k = K(ci), s = S(ci);
      const D = c.args?.dist ?? 1.2 * ci.leg, u0 = 0.34, u1 = 0.68, T = (u1 - u0) * c.dur;
      const w = clamp((u - u0) / (u1 - u0)), Hj = Math.min(0.4 * k, 9.81 * T * T / 8 * 0.7) * c.P.bounce;
      const y = 4 * Hj * w * (1 - w), rz = D * w;
      const wm = clamp((u - 0.72) / 0.2), mill = Math.sin(wm * Math.PI) * X, ang = wm * Math.PI * 3.2;
      let l = pose(c, [
        { u: 0, d: {} },
        { u: 0.12, d: { spineRot: [0.1, 0, 0], headRot: [0.3, 0, 0], hipOff: [0, -0.02 * W, 0] } },
        { u: 0.28, d: { hipOff: [0, -0.14 * k * W, -0.03], spineRot: [0.5 * X, 0, 0], headRot: [-0.38, 0, 0], squash: -0.04 * W, handL: [0.04, 0.16 * s, -0.27 * s], handR: [-0.04, 0.16 * s, -0.27 * s] } },
        { u: 0.35, d: { hipOff: [0, -0.01, 0.12 * k], spineRot: [0.3 * X, 0, 0], headRot: [-0.3, 0, 0], squash: 0.06, footPitchL: 0.7, footPitchR: 0.8, toeL: -0.5, toeR: -0.6,
          handL: [0.12, 0.42 * s, 0.44 * s], handR: [-0.12, 0.42 * s, 0.44 * s], curlL: OPEN, curlR: OPEN }, ease: easeIn },
        { u: 0.5, d: { hipOff: [0, -0.03, 0.03], spineRot: [0.26 * X, 0.1, 0], headRot: [-0.28, 0, 0], squash: 0.03, fl: [ci.hx + 0.01, ci.ankle + 0.12 * k, 0.24 * k], fr: [-ci.hx - 0.01, ci.ankle + 0.16 * k, -0.24 * k],
          footPitchL: -0.2, footPitchR: 0.9, kneeL: [0, 0, 0], kneeR: [0, 0.2, 0], handL: [0.08, 0.15 * s, -0.2 * s], handR: [-0.12, 0.45 * s, 0.44 * s], spreadL: 0.6, spreadR: 0.8 } },
        { u: 0.66, d: { hipOff: [0, -0.01, -0.06 * k], spineRot: [0.18, 0, 0], headRot: [-0.1, 0, 0], squash: 0.03, fl: [ci.hx + 0.02, ci.ankle + 0.03, 0.12 * k], fr: [-ci.hx - 0.02, ci.ankle + 0.05, 0.08 * k],
          footPitchL: -0.3, footPitchR: -0.1, handL: [0.12, 0.42 * s, 0.24 * s], handR: [-0.12, 0.42 * s, 0.24 * s] }, ease: easeIO },
        { u: 0.69, d: { hipOff: [0, -0.03, -0.05 * k], spineRot: [0.2, 0, 0], footPitchL: -0.15, footPitchR: -0.1, handL: [0.12, 0.36 * s, 0.24 * s], handR: [-0.12, 0.36 * s, 0.24 * s] }, ease: (t) => t },
        { u: 0.76, d: { hipOff: [0, -0.14 * k * W, 0.02], spineRot: [0.42 * X, 0, 0], headRot: [0.1, 0, 0], squash: -0.1 * W, handL: [0.16, 0.28 * s, 0.22 * s], handR: [-0.16, 0.28 * s, 0.22 * s], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 }, ease: easeOut },
        { u: 0.86, d: { hipOff: [0, -0.04, 0.05 * k], spineRot: [0.38 * X, 0, 0.04], headRot: [-0.15, 0, 0], footPitchL: 0.2, footPitchR: 0.2, toeL: -0.2, toeR: -0.2, handL: [0.2, 0.3 * s, 0.1], handR: [-0.2, 0.3 * s, 0.1] } },
        { u: 0.94, d: { hipOff: [0, -0.008, -0.01], spineRot: [-0.05, 0, 0], headRot: [0.02, 0, 0], handL: [0.02, 0.02, 0], handR: [-0.02, 0.02, 0] }, ease: easeOut },
        { u: 1, d: {} },
      ]);
      if (mill > 0) l = { ...l, handL: add3(l.handL!, [0, Math.sin(ang) * 0.2 * s * mill, Math.cos(ang) * 0.2 * s * mill]), handR: add3(l.handR!, [0, Math.sin(ang + 2) * 0.2 * s * mill, Math.cos(ang + 2) * 0.2 * s * mill]) };
      return finish(c, { ...l, root: [0, y, rz, 0] }, {}, { fix: true, drift: 0.4 });
    }, { travel: true }),
];

export const _unusedT = { backOut, smooth };
