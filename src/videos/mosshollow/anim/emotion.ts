// E. Emotion in the body (clips 68-79). Same conventions as reactions.ts (whose helpers this file reuses): key poses are
// offsets from stance(), hand targets that touch the body or the head are absolute chest-space points built from CharInfo,
// every distance comes from ci, timing / P.speed, depth * P.weight, amplitude * P.exag, arm amplitude * P.swing.
// Clips with a working side (fist pump, tantrum lead foot, foot tap, knee slap) mirror with args.side = "L".
import { Clip, CharInfo, Ctx, Layer, Persona, add3, backOut, clamp, easeIn, easeIO, easeOut, lerp, smooth, stance, v3 } from "./core";
import type { V3 } from "../pose";
import { FIST, OPEN, RELAX, Spec, crossPose, drift, fp, front, FP, headPt, headR, hipW, keyS, legK, oneShot, phaseOf, tremble } from "./reactions";

const CAT = "E. Emotion in the body";
type Curl4 = [number, number, number, number];

// ---------------------------------------------------------------- local helpers
/** rotate p by a rig euler (order YXZ, like three.js) scaled by k, or its inverse */
const rot = (e: V3, k: number, p: V3, inv = false): V3 => {
  const x = e[0] * k * (inv ? -1 : 1), y = e[1] * k * (inv ? -1 : 1), z = e[2] * k * (inv ? -1 : 1);
  let [px, py, pz] = p;
  const Rz = () => { [px, py] = [px * Math.cos(z) - py * Math.sin(z), px * Math.sin(z) + py * Math.cos(z)]; };
  const Rx = () => { [py, pz] = [py * Math.cos(x) - pz * Math.sin(x), py * Math.sin(x) + pz * Math.cos(x)]; };
  const Ry = () => { [px, pz] = [px * Math.cos(y) + pz * Math.sin(y), -px * Math.sin(y) + pz * Math.cos(y)]; };
  if (inv) { Ry(); Rx(); Rz(); } else { Rz(); Rx(); Ry(); }
  return [px, py, pz];
};
/** character-space point -> chest rest space for a layer's hipOff / hipRot / spineRot (spine joints at the rig's
 *  proportions between hip and shoulder height), so a hand can touch the legs without switching to handsRoot */
export const toChest = (ci: CharInfo, l: Layer, p: V3): V3 => {
  const d = ci.shY - ci.hipY, hr = l.hipRot ?? [0, 0, 0], sr = l.spineRot ?? [0, 0, 0], ho = l.hipOff ?? [0, 0, 0];
  const J = [ci.hipY, ci.hipY + 0.309 * d, ci.hipY + 0.639 * d, ci.hipY + 0.834 * d];
  const R: [V3, number][] = [[hr, 1], [sr, 0.3], [sr, 0.35], [sr, 0.35]];
  const chain = (n: number, v: V3) => { let o = v; for (let i = n - 1; i >= 0; i--) o = rot(R[i][0], R[i][1], o); return o; };
  let jc: V3 = [ho[0], J[0] + ho[1], ho[2]];
  for (let i = 1; i < 4; i++) jc = add3(jc, chain(i, [0, J[i] - J[i - 1], 0]));
  let v: V3 = [p[0] - jc[0], p[1] - jc[1], p[2] - jc[2]];
  for (let i = 0; i < 4; i++) v = rot(R[i][0], R[i][1], v, true);
  return [v[0], v[1] + J[3], v[2]];
};
/** character-space direction -> chest rest space (rotation only) */
export const toChestDir = (l: Layer, v: V3): V3 => {
  const hr = l.hipRot ?? [0, 0, 0], sr = l.spineRot ?? [0, 0, 0];
  let o = v;
  for (const [e, k] of [[hr, 1], [sr, 0.3], [sr, 0.35], [sr, 0.35]] as [V3, number][]) o = rot(e, k, o, true);
  return o;
};
const nrm = (v: V3): V3 => { const n = Math.hypot(...v) || 1; return [v[0] / n, v[1] / n, v[2] / n]; };
/** knee point of a leg (character space) for hip joint -> ankle, bending forward (same two-bone solve as the rig) */
const kneeOf = (ci: CharInfo, hip: V3, ank: V3): V3 => {
  const d0: V3 = [ank[0] - hip[0], ank[1] - hip[1], ank[2] - hip[2]], d = Math.min(Math.hypot(...d0), ci.th + ci.sh - 1e-4), u = nrm(d0);
  const a = (ci.th * ci.th - ci.sh * ci.sh + d * d) / (2 * d), h = Math.sqrt(Math.max(0, ci.th * ci.th - a * a));
  const f = nrm(add3([0, 0, 1], u, -u[2]));
  return add3(add3(hip, u, a), f, h);
};
/** fist/hand overhead in a V, kept clear of a big head (chest space) */
const overhead = (ci: CharInfo, sgn: number, reach = 0.92, z = 0.1, out = 0): V3 => {
  const xo = Math.max(ci.sx + 0.26, headR(ci).rx + 0.22) + out, r = ci.arm * reach, dx = xo - ci.sx;
  return [sgn * xo, ci.shY + Math.sqrt(Math.max(0.01, r * r - dx * dx - z * z)), z];
};
/** ankle offset when the foot pitches by p: p > 0 heel up pivoting on the ball, p < 0 toes up pivoting on the heel */
const pivot = (ci: CharInfo, p: number): V3 => {
  const a = ci.ankle;
  if (p >= 0) { const b = a * 1.5; return [0, a * (Math.cos(p) - 1) + b * Math.sin(p), a * Math.sin(p) + b * (1 - Math.cos(p))]; }
  const h = a * 0.45;
  return [0, a * (Math.cos(p) - 1) - h * Math.sin(p), a * Math.sin(p) + h * (Math.cos(p) - 1)];
};
/** mirror a layer left <-> right */
export const mirror = (l: Layer): Layer => {
  const o: any = { ...l };
  const nx = (v: V3) => [-v[0], v[1], v[2]], ny = (v: V3) => [v[0], -v[1], -v[2]], id = (v: any) => v, neg = (v: number) => -v;
  const sw = (a: string, b: string, f: (v: any) => any = id) => { const va = (l as any)[a], vb = (l as any)[b]; o[a] = vb === undefined ? undefined : f(vb); o[b] = va === undefined ? undefined : f(va); };
  sw("handL", "handR", nx); sw("elbowL", "elbowR", nx); sw("handDirL", "handDirR", nx); sw("thumbL", "thumbR", nx);
  sw("curlL", "curlR"); sw("spreadL", "spreadR"); sw("footL", "footR", nx); sw("kneeL", "kneeR", nx);
  sw("footPitchL", "footPitchR"); sw("footYawL", "footYawR", neg); sw("toeL", "toeR"); sw("handsRootL", "handsRootR");
  for (const k of ["hipRot", "spineRot", "headRot", "tumble"]) if (o[k]) o[k] = ny(o[k]);
  if (o.hipOff) o.hipOff = nx(o.hipOff);
  if (o.root) o.root = [-o.root[0], o.root[1], o.root[2], -o.root[3]];
  for (const k of Object.keys(o)) if (o[k] === undefined) delete o[k];
  return o;
};
const sided = (cl: Clip): Clip => ({ ...cl, eval: (c) => (c.args?.side === "L" ? mirror(cl.eval(c)) : cl.eval(c)) });
/** periodic accent: 0 away from the beat, rising to 1 over `rise` (cycle units) before it, decaying over `fall` after */
const accent = (ph: number, at: number, rise: number, fall: number) => {
  let d = ph - at; d = d - Math.round(d);
  return d < 0 ? (d > -rise ? easeIn(1 + d / rise) : 0) : d < fall ? 1 - easeOut(d / fall) : 0;
};
/** a loop clip with a procedural eval (phase from the clip frame, drift added) */
const loopP = (o: { id: number; name: string; n: number; keys: string[]; params: (keyof Persona)[]; blendIn?: number; travel?: boolean; drift?: number },
  ev: (c: Ctx, ph: number, s: Layer) => Layer): Clip => ({
  id: o.id, name: o.name, cat: CAT, frames: (P) => Math.round(o.n / P.speed), loop: true, blendIn: o.blendIn ?? 8, blendOut: 8, keys: o.keys, params: o.params, travel: o.travel,
  eval: (c) => { const s = stance(c.ci, c.P); return drift(c, ev(c, phaseOf(c, o.n), s), o.drift ?? 0.6); },
});
const arc = (a: V3, b: V3, t: number, bulge: V3): V3 => add3(v3(a, b, t), bulge, Math.sin(Math.PI * clamp(t)));

// ---------------------------------------------------------------- pacing track (stadium loop, turning left at both ends)
const PACE_N = 10, PACE_BEAT = 15;
const paceTrack = (ci: CharInfo) => {
  const s = 0.3 * legK(ci), D = 3 * s, Rc = (2 * s) / Math.PI, Lt = 2 * D + 2 * Math.PI * Rc;
  const at = (lam: number): FP => {
    const n = Math.floor(lam / Lt), l = lam - n * Lt, tw = 2 * Math.PI * n;
    if (l < D) return { x: 0, z: l, yaw: tw };
    if (l < D + Math.PI * Rc) { const th = (l - D) / Rc; return { x: Rc - Rc * Math.cos(th), z: D + Rc * Math.sin(th), yaw: th + tw }; }
    if (l < 2 * D + Math.PI * Rc) return { x: 2 * Rc, z: D - (l - D - Math.PI * Rc), yaw: Math.PI + tw };
    const th = (l - 2 * D - Math.PI * Rc) / Rc; return { x: Rc + Rc * Math.cos(th), z: -Rc * Math.sin(th), yaw: Math.PI + th + tw };
  };
  return { s, at, w: ci.hx + 0.012 };
};

// ---------------------------------------------------------------- clips
const P_BODY: (keyof Persona)[] = ["speed", "weight", "exag", "posture"];

export const EMOTION: Clip[] = [
  // 68 victory dance: fists punch the sky alternately on the beat, hips groove side to side (S-curve), the free heel pops,
  // knees bounce on every beat, head nods and looks at the raised fist
  loopP({ id: 68, name: "victory dance", n: 32, keys: ["beat 1: R fist up, hips L, R heel pops", "up-beat (rise)", "beat 2: L fist up, hips R, L heel pops", "up-beat (rise)"],
    params: ["speed", "weight", "bounce", "swing", "exag"] }, (c, ph, s) => {
    const ci = c.ci, P = c.P, X = P.exag, k = legK(ci), a = 2 * Math.PI * ph;
    const sway = Math.cos(a), hit = Math.max(accent(ph, 0, 0.12, 0.3), accent(ph, 0.5, 0.12, 0.3));
    const o: any = { ...s };
    o.hipOff = [0.035 * sway * X, (-0.012 - 0.04 * hit * P.weight * P.bounce) * k, 0];
    o.hipRot = [0, -0.08 * Math.cos(a) * X, 0.06 * sway * X];
    o.spineRot = add3(s.spineRot!, [0.06 * hit - 0.05, 0.13 * Math.cos(a) * X, 0.04 * sway * X]);
    o.headRot = add3(s.headRot!, [-0.1 + 0.12 * hit * X, -0.22 * Math.cos(a) * X, -0.12 * sway * X]);
    o.squash = 1 - 0.035 * hit * X + 0.015;
    for (const [side, sgn, at] of [["R", -1, 0], ["L", 1, 0.5]] as const) {
      // arm: punch up just before the beat, overshoot on it, hold, come down to chest height
      let d = ph - at; d = d - Math.round(d);
      const r = d < -0.2 ? 0 : d < 0 ? easeIn((d + 0.2) / 0.2) : d < 0.14 ? 1 + 0.07 * Math.sin(Math.PI * d / 0.14) : d < 0.36 ? 1 - easeIO((d - 0.14) / 0.22) : 0;
      const lo: V3 = [sgn * (ci.sx + 0.1), ci.shY - 0.3 + 0.04 * hit, 0.2], hi = overhead(ci, sgn, 0.95, 0.12);
      const rr = clamp(r, 0, 1.1) * clamp(0.6 + 0.4 * P.swing, 0.3, 1.2);
      o["hand" + side] = arc(lo, hi, rr, [sgn * 0.1, 0, 0.06]);
      o["elbow" + side] = v3([sgn * (ci.sx + 0.35), ci.shY - 0.6, -0.1], [sgn * (ci.sx + 0.6), ci.shY + 0.1, -0.3], clamp(rr));
      o["curl" + side] = FIST;
      // free foot: heel pops while the hips are over the other foot
      const p = 0.5 * Math.pow(Math.max(0, side === "R" ? sway : -sway), 1.5) * X;
      o["foot" + side] = add3(add3(s["foot" + side as "footL"]!, [sgn * 0.03, 0, 0]), pivot(ci, p));
      o["footPitch" + side] = p; o["toe" + side] = -p;
    }
    return o as Layer;
  }),

  // 69 fist pump: cock the fist low (crouch), PUNCH it at the sky (stretch, up on the toes), yank it down to the hip with the
  // knee up ("yes!"), rebound, a smaller second yank, settle proud
  sided(oneShot({ id: 69, name: "fist pump", cat: CAT, n: 46, keys: ["cock (crouch, fist low)", "punch up (stretch, on toes)", "hold (overshoot)", "yank down + knee up", "rebound", "second yank", "proud settle"],
    params: ["speed", "weight", "exag", "bounce"] },
    (c, s, X, W) => { const ci = c.ci, k = legK(ci), up = overhead(ci, -1, 0.97, 0.18), toes = pivot(ci, 0.3);
      const yankR: V3 = [-(ci.sx + 0.08), ci.shY - 0.44, 0.1], yankE: V3 = [-(ci.sx + 0.25), ci.shY - 0.6, -0.5];
      return [
        { u: 0, d: {} },
        { u: 0.14, d: { hipOff: [0.01, -0.05 * W * k, 0], spineRot: [0.16 * X, 0.12, 0], headRot: [0.12, 0.05, 0], squash: -0.04, hr: [-(ci.sx + 0.1), ci.shY - 0.52, 0.02], er: [-(ci.sx + 0.3), ci.shY - 0.6, -0.4], curlR: FIST, hl: [ci.sx + 0.12, ci.shY - 0.5, 0.12] } },
        { u: 0.27, d: { hipOff: [0, 0.012, 0], spineRot: [-0.14 * X, -0.1, 0.05], headRot: [-0.28 * X, -0.1, 0.05], squash: 0.06, hr: up, er: [-(ci.sx + 0.6), ci.shY + 0.1, -0.3], curlR: FIST,
          hl: [ci.sx + 0.14, ci.shY - 0.6, -0.04], footPitchL: 0.3, footPitchR: 0.3, toeL: -0.3, toeR: -0.3, footL: toes, footR: toes }, ease: easeOut },
        { u: 0.36, d: { hipOff: [0, 0.014, 0], spineRot: [-0.16 * X, -0.1, 0.06], headRot: [-0.3 * X, -0.12, 0.05], squash: 0.05, hr: add3(up, [-0.02, 0.02, -0.03]), er: [-(ci.sx + 0.6), ci.shY + 0.1, -0.3], curlR: FIST,
          hl: [ci.sx + 0.15, ci.shY - 0.58, -0.05], footPitchL: 0.3, footPitchR: 0.3, toeL: -0.3, toeR: -0.3, footL: toes, footR: toes }, ease: easeOut },
        { u: 0.5, d: { hipOff: [0.02, -0.07 * W * k, 0], spineRot: [0.32 * X, 0.15, -0.04], headRot: [0.1, 0.08, -0.05], squash: -0.06, hr: yankR, er: yankE, curlR: FIST,
          hl: [ci.sx + 0.16, ci.shY - 0.45, -0.12], curlL: FIST, footL: [0.02, 0.15 * k * X, 0.1 * k] }, ease: easeIn },
        { u: 0.6, d: { hipOff: [0.015, -0.03 * W * k, 0], spineRot: [0.12 * X, 0.1, 0], headRot: [-0.05, 0.05, 0], squash: 0.01, hr: [-(ci.sx + 0.1), ci.shY - 0.3, 0.18], er: yankE, curlR: FIST,
          hl: [ci.sx + 0.14, ci.shY - 0.5, -0.04], curlL: FIST, footL: [0.02, 0.05 * k, 0.06 * k] }, ease: easeOut },
        { u: 0.72, d: { hipOff: [0.01, -0.045 * W * k, 0], spineRot: [0.22 * X, 0.12, 0], headRot: [0.08, 0.05, 0], squash: -0.035, hr: yankR, er: yankE, curlR: FIST,
          hl: [ci.sx + 0.15, ci.shY - 0.48, -0.08], curlL: FIST, footL: [0.01, 0, 0.04 * k] }, ease: easeIn },
        { u: 0.86, d: { hipOff: [0.005, -0.008, 0], spineRot: [-0.08 * X, 0.04, 0], headRot: [-0.1, 0.03, 0], squash: 0.015, hr: [-(ci.sx + 0.1), ci.shY - 0.36, 0.2], er: yankE, curlR: FIST,
          hl: [ci.sx + 0.1, ci.shY - ci.arm * 0.85, 0.06], footL: [0.01, 0, 0.04 * k] }, ease: backOut },
        { u: 1, d: { spineRot: [-0.05 * X, 0.02, 0], headRot: [-0.07, 0.02, 0], hr: [-(ci.sx + 0.1), ci.shY - 0.42, 0.17], er: yankE, curlR: FIST, footL: [0.01, 0, 0.04 * k] }, ease: easeIO },
      ]; })),

  // 70 stomping tantrum: alternate knee-high stomps slammed into the floor (squash + jolt on impact), fists pound down with
  // the stomping side, body bent forward, head shaking
  sided(loopP({ id: 70, name: "stomping tantrum", n: 24, keys: ["L knee up (fist up)", "L STOMP (squash, fists down)", "R knee up", "R STOMP"], params: ["speed", "weight", "exag", "bounce"], blendIn: 6, drift: 0.3 },
    (c, ph, s) => { const ci = c.ci, P = c.P, X = P.exag, k = legK(ci), o: any = { ...s };
      const lift = (at: number) => { const q = ((ph - at) % 1 + 1) % 1; return q < 0.5 ? 0 : q < 0.84 ? easeOut((q - 0.5) / 0.34) : 1 - easeIn((q - 0.84) / 0.16); };
      const imp = (at: number) => { const q = ((ph - at) % 1 + 1) % 1; return q < 0.35 ? Math.exp(-q * 14) : 0; };
      const lL = lift(0), lR = lift(0.5), hit = Math.max(imp(0), imp(0.5));
      o.footL = add3(s.footL!, [0.03, 0.2 * k * lL * X, 0.07 * k * lL]); o.footR = add3(s.footR!, [-0.03, 0.2 * k * lR * X, 0.07 * k * lR]);
      o.footPitchL = 0.25 * lL; o.footPitchR = 0.25 * lR;
      o.hipOff = [0.035 * (lR - lL), (-0.03 - 0.05 * hit * P.weight) * k, -0.01];
      o.hipRot = [0.05, 0.06 * (lL - lR), 0.05 * (lR - lL)];
      o.spineRot = add3(s.spineRot!, [0.24 + 0.12 * hit * X, 0.08 * (lR - lL), 0.06 * (lL - lR)]);
      o.headRot = add3(s.headRot!, [0.1 + 0.18 * hit * X, 0.22 * Math.sin(4 * Math.PI * ph) * X, 0.08 * Math.sin(4 * Math.PI * ph + 1)]);
      o.squash = 1 - 0.07 * hit * X + 0.02 * Math.max(lL, lR);
      for (const [side, sgn, l] of [["L", 1, lL], ["R", -1, lR]] as const) {
        o["hand" + side] = [sgn * (ci.sx + 0.1 + 0.04 * l), ci.shY - ci.arm * 0.8 + 0.3 * l * X, 0.1 + 0.12 * l];
        o["elbow" + side] = [sgn * (ci.sx + 0.45), ci.shY - 0.3, -0.5];
        o["curl" + side] = FIST;
      }
      return o as Layer;
    })),

  // 71 sulk: "hmph" (chin up), turn the shoulder away with a step back, arms folded low, head down; peek back, snap away
  // again chin up, sink, toe scuffs the floor
  oneShot({ id: 71, name: "sulk", cat: CAT, n: 78, keys: ["hmph (chin up)", "turn away + step back, arms fold", "sulk (head down)", "peek back", "snap away (chin up)", "sink, toe scuff"], params: P_BODY },
    (c, s, X, W) => { const ci = c.ci, k = legK(ci), cp = crossPose(ci);
      const fold: Spec = { ...cp, hl: add3(cp.hl!, [0, -0.07, -0.02]), hr: add3(cp.hr!, [0, -0.07, -0.02]) };
      const sulk = (h: V3, sp: V3, sq: number): Spec => ({ ...fold, hipRot: [0, -0.2 * X, 0], spineRot: sp, headRot: h, hipOff: [-0.015, -0.025 * W, -0.01], squash: sq,
        footR: [0, 0, -0.07 * k], footYawR: -0.35, kneeR: [-0.31, 0, -0.05] });
      const scuff = (yaw: number, p: number): Spec => ({ footL: add3([0.03, 0, 0.03 * k], pivot(ci, p)), footPitchL: p, toeL: -p, footYawL: yaw });
      return [
        { u: 0, d: {} },
        { u: 0.1, d: { spineRot: [-0.08 * X, 0.04, 0], headRot: [-0.22 * X, 0.12, -0.05], squash: 0.03, hipOff: [0, 0.008, 0], hl: [ci.sx + 0.12, ci.shY - 0.5, 0.1], hr: [-(ci.sx + 0.12), ci.shY - 0.5, 0.1] }, ease: easeOut },
        { u: 0.2, d: { hipRot: [0, -0.12 * X, 0], spineRot: [0.05, -0.18 * X, 0.02], headRot: [0.05, -0.3 * X, 0.05], hipOff: [0.01, -0.01, 0], footR: [0, 0.05 * k, -0.04 * k], footYawR: -0.2, kneeR: [-0.2, 0, -0.02],
          hl: [ci.sx * 0.3, ci.shY - 0.45, front(ci) + 0.08], hr: [-ci.sx * 0.3, ci.shY - 0.52, front(ci) + 0.02] } },
        { u: 0.3, d: sulk([0.3 * X, -0.32 * X, 0.14], [0.14, -0.26 * X, 0.05], -0.025), ease: backOut },
        { u: 0.46, d: sulk([0.36 * X, -0.35 * X, 0.16], [0.16, -0.27 * X, 0.05], -0.03) },
        { u: 0.56, d: sulk([0.16, -0.02, 0.06], [0.12, -0.2 * X, 0.04], -0.02), ease: easeOut },
        { u: 0.62, d: sulk([0.18, -0.06, 0.07], [0.12, -0.21 * X, 0.04], -0.02) },
        { u: 0.7, d: sulk([-0.14 * X, -0.52 * X, 0.12], [0.02, -0.3 * X, 0.04], 0.02), ease: backOut },
        { u: 0.8, d: { ...sulk([0.34 * X, -0.36 * X, 0.15], [0.16, -0.27 * X, 0.05], -0.03), ...scuff(-0.15, 0.4) } },
        { u: 0.9, d: { ...sulk([0.36 * X, -0.37 * X, 0.16], [0.16, -0.27 * X, 0.05], -0.03), ...scuff(0.3, 0.4) } },
        { u: 1, d: sulk([0.36 * X, -0.35 * X, 0.16], [0.16, -0.27 * X, 0.05], -0.03) },
      ]; }),

  // 72 pace back and forth: hands clasped behind the back, head down thinking, walks a narrow loop and turns at each end
  // (left both times) on planned footprints, so the planted foot never slides; head leads into the turns
  { id: 72, name: "pace back and forth", cat: CAT, frames: (P) => Math.round(PACE_N * PACE_BEAT / P.speed), loop: true, blendIn: 10, blendOut: 10, travel: true,
    keys: ["step (heel strike)", "passing (head down, hands behind back)", "turn: head leads", "turn: pivot steps", "walk back"], params: ["speed", "weight", "posture", "exag"],
    eval: (c) => {
      const ci = c.ci, P = c.P, s = stance(ci, P), X = P.exag, k = legK(ci), T = paceTrack(ci), N = PACE_N;
      const nf = Math.max(1, Math.round(N * PACE_BEAT / P.speed)), b = (c.f / nf) * N;          // beats since clip start (not wrapped)
      const prints = (i: number) => { const f = T.at((i + 1.3) * T.s); return fp(f.x, f.z, f.yaw, i % 2 === 0 ? T.w : -T.w, 0); };
      const foot = (side: 0 | 1) => {
        let kk = Math.floor(b); if ((((kk - side) % 2) + 2) % 2) kk -= 1;
        const w = b - kk, to = prints(kk);
        if (w >= 0.8) { const q = (w - 0.8) / 1.2, p = q < 0.1 ? -0.22 * (1 - q / 0.1) : q > 0.8 ? 0.32 * (q - 0.8) / 0.2 : 0; return { ...to, y: Math.max(0, p) * 0.04, p }; }
        const from = prints(kk - 2), q = w / 0.8, e = lerp(q, easeIO(q), 0.7);
        const p = q < 0.3 ? 0.32 * (1 - q / 0.3) : q > 0.75 ? -0.22 * (q - 0.75) / 0.25 : 0;
        return { x: lerp(from.x, to.x, e), z: lerp(from.z, to.z, e), yaw: lerp(from.yaw, to.yaw, e), y: Math.sin(Math.PI * q) * 0.06 * k + Math.max(0, p) * 0.04, p };
      };
      const R = T.at(T.s * b), ahead = T.at(T.s * (b + 1));   // root leads the last footprint by 0.3 steps
      const loc = (f: { x: number; z: number; yaw: number; y: number }): V3 => {
        const dx = f.x - R.x, dz = f.z - R.z, cy = Math.cos(-R.yaw), sy = Math.sin(-R.yaw);
        return [dx * cy + dz * sy, ci.ankle + f.y, -dx * sy + dz * cy];
      };
      const FL = foot(0), FR = foot(1), v = ((b % 1) + 1) % 1;
      const turn = clamp((ahead.yaw - R.yaw) * 0.9, -0.5, 0.5);
      const fl = loc(FL), fr = loc(FR), yl = FL.yaw - R.yaw, yr = FR.yaw - R.yaw;
      const back = -(ci.sx + 0.08);
      return drift(c, { ...s, root: [R.x, 0, R.z, R.yaw],
        footL: fl, footR: fr, footYawL: yl, footYawR: yr, footPitchL: FL.p, footPitchR: FR.p, toeL: -Math.max(0, FL.p) * 0.8, toeR: -Math.max(0, FR.p) * 0.8,
        kneeL: [fl[0] + Math.sin(yl) * 0.9, ci.hipY * 0.6, fl[2] + Math.cos(yl) * 0.9], kneeR: [fr[0] + Math.sin(yr) * 0.9, ci.hipY * 0.6, fr[2] + Math.cos(yr) * 0.9],
        hipOff: [-0.02 * Math.sin(Math.PI * b), (-0.014 - 0.022 * P.weight * (0.5 + 0.5 * Math.cos(2 * Math.PI * (v - 0.85)))) * k, 0],
        hipRot: [0, -0.07 * Math.sin(Math.PI * b) + turn * 0.15, 0.025 * Math.sin(Math.PI * b)],
        spineRot: add3(s.spineRot!, [0.12 * X, 0.08 * Math.sin(Math.PI * b) + turn * 0.25, -0.02 * Math.sin(Math.PI * b)]),
        headRot: add3(s.headRot!, [0.28 * X - 0.12 * Math.abs(turn) + 0.03 * Math.cos(2 * Math.PI * v), turn * 0.9, 0.04 * Math.sin(Math.PI * b * 0.5)]),
        handL: [0.05, ci.hipY + 0.14, back], handR: [-0.05, ci.hipY + 0.12, back - 0.015], elbowL: [ci.sx + 0.35, ci.shY - 0.35, -0.6], elbowR: [-ci.sx - 0.35, ci.shY - 0.35, -0.6],
        handDirL: [-0.8, -0.6, -0.1], handDirR: [0.8, -0.6, -0.1], curlL: [0.4, 0.6, 0.65, 0.7], curlR: [0.4, 0.6, 0.65, 0.7] } as Layer, 0.5);
    } },

  // 73 impatient foot tap: arms crossed, weight on one hip, the free foot's toes tap four times while the fingers drum on the
  // arm, then a big exasperated sigh (inhale, eyes up, head rolls) and it starts again
  sided(loopP({ id: 73, name: "impatient foot tap", n: 48, keys: ["tap x4 (fingers drum)", "inhale (eyes up)", "sigh (head rolls)", "back to tapping"], params: ["speed", "exag", "posture", "weight"], drift: 0.5 },
    (c, ph, s) => { const ci = c.ci, X = c.P.exag, k = legK(ci), cp = crossPose(ci);
      const base: Spec = { ...cp, hipOff: [-0.03, -0.014, 0], hipRot: [0, 0.05, -0.05], spineRot: [-0.04, 0.05, 0.04], headRot: [0.02, -0.25 * X, 0.1] };
      const l = keyS(s, [
        { u: 0, d: base },
        { u: 0.25, d: { ...base, headRot: [0.05, -0.3 * X, 0.08] } },
        { u: 0.5, d: { ...base, headRot: [0.04, -0.2 * X, 0.06] } },
        { u: 0.62, d: { ...base, spineRot: [-0.12, 0.05, 0.02], headRot: [-0.2 * X, -0.1, 0], squash: 0.025, hipOff: [-0.025, -0.006, 0] }, ease: easeOut },
        { u: 0.8, d: { ...base, spineRot: [0.05, 0.06, 0.06], headRot: [0.12, -0.35 * X, 0.2 * X], squash: -0.02, hipOff: [-0.032, -0.024, 0] }, ease: easeIO },
        { u: 1, d: base },
      ], ph);
      const tapAt = (i: number) => { const q = (ph - i * 0.125) / 0.125; return q < 0 || q >= 1 ? 0 : q < 0.4 ? easeOut(q / 0.4) : q < 0.75 ? 1 - easeIn((q - 0.4) / 0.35) : 0; };
      const tap = ph < 0.5 ? Math.max(tapAt(0), tapAt(1), tapAt(2), tapAt(3)) : 0.25 * Math.sin(Math.PI * clamp((ph - 0.86) / 0.14)) ** 2;
      const p = -0.5 * tap * X;
      const drum = (o: number) => ph < 0.5 ? Math.max(0, Math.sin(2 * Math.PI * (ph * 8 - o))) : 0;
      return { ...l, footL: add3(add3(s.footL!, [0.025, 0, 0.06 * k]), pivot(ci, p)), footPitchL: p, footYawL: 0.15,
        curlL: [0.3, 0.25 + 0.55 * drum(0.0), 0.3 + 0.55 * drum(0.25), 0.35 + 0.55 * drum(0.5)] as Curl4,
        headRot: add3(l.headRot!, [0.03 * tap, 0, 0]) };
    })),

  // 74 scheming hand rub: hunched, chin down, palms pressed together in front of the chest rubbing in little circles,
  // shoulders rising with each rub, a slow sly sway
  loopP({ id: 74, name: "scheming hand rub", n: 36, keys: ["rub (L hand forward)", "rub (R hand forward)", "sway L", "sway R"], params: ["speed", "exag", "weight", "posture"] },
    (c, ph, s) => { const ci = c.ci, X = c.P.exag, W = c.P.weight, k = legK(ci);
      const w = 4 * Math.PI * ph, sw = Math.sin(2 * Math.PI * ph);
      const cy = ci.shY - 0.24 + 0.012 * Math.sin(w * 2), cz = front(ci) + 0.02;
      return { ...s, hipOff: [0.018 * sw, (-0.03 - 0.008 * Math.cos(2 * w)) * W * k, -0.015], hipRot: [0.04, 0.04 * sw, -0.02 * sw],
        spineRot: add3(s.spineRot!, [0.2 * X + 0.025 * Math.cos(2 * w), -0.06 * sw, 0.03 * sw]),
        headRot: add3(s.headRot!, [0.16 * X, 0.12 * sw + 0.05, 0.12 * Math.sin(2 * Math.PI * ph + 0.6) * X]),
        squash: 1 - 0.01 + 0.012 * Math.cos(2 * w),
        handL: [0.035, cy + 0.015 * Math.cos(w), cz + 0.04 * Math.sin(w)], handR: [-0.035, cy - 0.015 * Math.cos(w), cz - 0.04 * Math.sin(w)],
        elbowL: [ci.sx + 0.35, ci.shY - 0.55, -0.15], elbowR: [-ci.sx - 0.35, ci.shY - 0.55, -0.15],
        handDirL: [-0.25, 0.35 + 0.15 * Math.sin(w), 1], handDirR: [0.25, 0.35 - 0.15 * Math.sin(w), 1], thumbL: [0, 1, -0.2], thumbR: [0, 1, -0.2],
        curlL: [0.15, 0.2 + 0.1 * Math.sin(w), 0.25 + 0.1 * Math.sin(w + 0.5), 0.3 + 0.1 * Math.sin(w + 1)], curlR: [0.15, 0.2, 0.25, 0.3],
        kneeL: [ci.hx + 0.25, ci.hipY * 0.6, 0.9], kneeR: [-ci.hx - 0.25, ci.hipY * 0.6, 0.9] } as Layer;
    }),

  // 75 nervous fidget: hands wring in front of the belly, quick glances both ways, weight shifts, one foot twists on its
  // toe, a hand goes up to scratch the back of the neck (sheepish head tilt) while the other tugs the shirt, then back
  loopP({ id: 75, name: "nervous fidget", n: 84, keys: ["wring hands", "glance R", "glance L", "toe twist, hand to neck", "scratch (tug shirt)", "back to wringing"], params: ["speed", "exag", "weight"], drift: 0.8 },
    (c, ph, s) => { const ci = c.ci, X = c.P.exag, fz = front(ci), cy = ci.hipY + 0.26;
      const wr: Spec = { hl: [0.06, cy, fz], hr: [-0.06, cy - 0.01, fz + 0.01], el: [ci.sx + 0.35, ci.shY - 0.6, -0.1], er: [-ci.sx - 0.35, ci.shY - 0.6, -0.1],
        handDirL: [-0.8, -0.2, 0.5], handDirR: [0.8, -0.2, 0.5], thumbL: [0, 1, 0.2], thumbR: [0, 1, 0.2], curlL: [0.3, 0.5, 0.55, 0.6], curlR: [0.3, 0.5, 0.55, 0.6], spineRot: [0.08, 0, 0], squash: -0.015 };
      const hp = 0.24, hy = 0.12;
      const neck: Spec = { hr: headPt(ci, hp, hy, [-0.62, -0.5, -0.6], 0.03), er: [-ci.sx - 0.5, ci.shY + 0.3, 0.15], curlR: [0.3, 0.45, 0.5, 0.55], handDirR: [0.3, 0.6, -0.4],
        hl: [hipW(ci) * 0.55, ci.hipY + 0.2, fz - 0.03], el: [ci.sx + 0.35, ci.shY - 0.6, -0.1], curlL: [0.6, 0.75, 0.8, 0.85], handDirL: [-0.2, -1, 0.2], spineRot: [0.12, 0.04, -0.03], squash: -0.02 };
      const l = keyS(s, [
        { u: 0, d: { ...wr, hipOff: [0.0, -0.012, 0], headRot: [0.12, 0.08, -0.05] } },
        { u: 0.1, d: { ...wr, hipOff: [0.008, -0.012, 0], headRot: [0.1, 0.05, -0.04] } },
        { u: 0.15, d: { ...wr, hipOff: [0.01, -0.012, 0], headRot: [0.04, -0.42 * X, 0.02] }, ease: easeOut },
        { u: 0.22, d: { ...wr, hipOff: [0.012, -0.012, 0], headRot: [0.14, -0.06, -0.04] } },
        { u: 0.3, d: { ...wr, hipOff: [0.02, -0.014, 0], headRot: [0.05, 0.4 * X, 0.0] }, ease: easeOut },
        { u: 0.37, d: { ...wr, hipOff: [0.025, -0.014, 0], headRot: [0.13, 0.05, -0.05], footPitchR: 0.45, footR: pivot(ci, 0.45), toeR: -0.45 } },
        { u: 0.42, d: { ...wr, hr: [-(ci.sx + 0.15), ci.shY - 0.3, 0.22], er: [-ci.sx - 0.5, ci.shY, 0.1], hipOff: [0.025, -0.014, 0], headRot: [0.18, 0.08, -0.08], footPitchR: 0.5, footR: pivot(ci, 0.5), toeR: -0.5 } },
        { u: 0.5, d: { ...neck, hipOff: [0.025, -0.016, 0], headRot: [hp, hy, -0.12 * X], footPitchR: 0.5, footR: pivot(ci, 0.5), toeR: -0.5 }, ease: easeOut },
        { u: 0.72, d: { ...neck, hipOff: [0.022, -0.016, 0], headRot: [hp + 0.03, hy - 0.03, -0.14 * X], footPitchR: 0.5, footR: pivot(ci, 0.5), toeR: -0.5 } },
        { u: 0.8, d: { ...wr, hr: [-(ci.sx + 0.15), ci.shY - 0.32, 0.22], er: [-ci.sx - 0.5, ci.shY, 0.1], hipOff: [0.01, -0.014, 0], headRot: [0.14, 0.02, -0.06] } },
        { u: 0.9, d: { ...wr, hipOff: [-0.004, -0.012, 0], headRot: [0.12, 0.1, -0.05] }, ease: easeOut },
        { u: 1, d: { ...wr, hipOff: [0.0, -0.012, 0], headRot: [0.12, 0.08, -0.05] } },
      ], ph);
      // procedural: wringing (hands roll over each other), scratching, toe twist
      const wring = 1 - smooth((ph - 0.38) / 0.08) + smooth((ph - 0.8) / 0.1), w = 2 * Math.PI * ph * 7;
      const scr = smooth((ph - 0.5) / 0.04) * (1 - smooth((ph - 0.7) / 0.04));
      const twist = smooth((ph - 0.36) / 0.06) * (1 - smooth((ph - 0.72) / 0.06));
      return { ...l,
        handL: add3(l.handL!, [0, 0.012 * Math.sin(w), 0.012 * Math.cos(w)], clamp(wring)), handR: add3(add3(l.handR!, [0, -0.012 * Math.sin(w), -0.012 * Math.cos(w)], clamp(wring)), [0, 0.012 * Math.sin(ph * 2 * Math.PI * 22), 0], scr),
        handDirL: add3(l.handDirL ?? [-0.8, -0.2, 0.5], [0, 0.35 * Math.sin(w), 0], clamp(wring)), handDirR: add3(l.handDirR ?? [0.8, -0.2, 0.5], [0, -0.35 * Math.sin(w), 0], clamp(wring)),
        curlR: (l.curlR ?? RELAX).map((x, i) => x + (i ? 0.25 * scr * Math.sin(ph * 2 * Math.PI * 22 + i) : 0)) as Curl4,
        footYawR: 0.3 * twist * Math.sin(2 * Math.PI * ph * 6) * X,
        spineRot: add3(l.spineRot!, [0, 0, tremble(c.t, 0.004)]) } as Layer;
    }),

  // 76 celebration jump: deep crouch with the arms swung back, explode up into a V (stretch), heels kick up at the apex,
  // land in a squash, bounce up with fists pumping, settle
  oneShot({ id: 76, name: "celebration jump", cat: CAT, n: 46, keys: ["crouch (arms back)", "take-off (stretch, arms V)", "apex (heels kick)", "fall (reach down)", "land (squash)", "pump up (overshoot)", "settle"],
    params: ["speed", "weight", "bounce", "exag"], blendIn: 5 },
    (c, s, X, W) => { const ci = c.ci, k = legK(ci), vL = overhead(ci, 1, 0.97, 0.15, 0.04), vR = overhead(ci, -1, 0.97, 0.15, 0.04);
      const vArms: Spec = { hl: vL, hr: vR, el: [ci.sx + 0.6, ci.shY + 0.1, -0.3], er: [-ci.sx - 0.6, ci.shY + 0.1, -0.3], curlL: OPEN, curlR: OPEN, spreadL: 1, spreadR: 1 };
      return [
        { u: 0, d: {} },
        { u: 0.16, d: { hipOff: [0, -0.13 * W * k, -0.02], spineRot: [0.38 * X, 0, 0], headRot: [0.05, 0, 0], squash: -0.07, hl: [ci.sx + 0.12, ci.shY - 0.55, -0.24], hr: [-ci.sx - 0.12, ci.shY - 0.55, -0.24],
          el: [ci.sx + 0.3, ci.shY, -0.6], er: [-ci.sx - 0.3, ci.shY, -0.6], curlL: RELAX, curlR: RELAX, kneeL: [0.1, 0, 0], kneeR: [-0.1, 0, 0] }, ease: easeIO },
        // arms swing forward and OUT on the way up (arc wide of the head)
        { u: 0.21, d: { hipOff: [0, -0.05 * W * k, -0.01], spineRot: [0.1 * X, 0, 0], headRot: [-0.12, 0, 0], squash: 0.03, hl: [ci.sx + 0.42, ci.shY - 0.05, 0.22], hr: [-ci.sx - 0.42, ci.shY - 0.05, 0.22],
          el: [ci.sx + 0.5, ci.shY - 0.3, -0.4], er: [-ci.sx - 0.5, ci.shY - 0.3, -0.4], curlL: OPEN, curlR: OPEN, spreadL: 0.6, spreadR: 0.6 }, ease: easeIn },
        { u: 0.235, d: { hipOff: [0, -0.01, 0], spineRot: [-0.04 * X, 0, 0], headRot: [-0.22, 0, 0], squash: 0.08, hl: [ci.sx + ci.arm * 0.72, ci.shY + ci.arm * 0.55, 0.14], hr: [-ci.sx - ci.arm * 0.72, ci.shY + ci.arm * 0.55, 0.14],
          el: [ci.sx + 0.6, ci.shY - 0.1, -0.4], er: [-ci.sx - 0.6, ci.shY - 0.1, -0.4], curlL: OPEN, curlR: OPEN, spreadL: 0.9, spreadR: 0.9, footPitchL: 0.3, footPitchR: 0.3 } },
        { u: 0.26, d: { ...vArms, hipOff: [0, 0.02, 0], spineRot: [-0.16 * X, 0, 0], headRot: [-0.3 * X, 0, 0], squash: 0.12, footPitchL: 0.6, footPitchR: 0.6, footL: [0, 0.02, -0.02], footR: [0, 0.02, -0.02] }, ease: easeOut },
        { u: 0.38, d: { ...vArms, hl: add3(vL, [0.03, 0.03, -0.03]), hr: add3(vR, [-0.03, 0.03, -0.03]), spineRot: [-0.2 * X, 0, 0], headRot: [-0.32 * X, 0, 0], squash: 0.04,
          footL: [0.03, 0.22 * k, -0.14 * k], footR: [-0.03, 0.2 * k, -0.16 * k], footPitchL: 0.9, footPitchR: 0.9, kneeL: [0.05, 0, 0.3], kneeR: [-0.05, 0, 0.3] }, ease: easeOut },
        { u: 0.5, d: { ...vArms, hl: add3(vL, [0.06, -0.05, 0.04]), hr: add3(vR, [-0.06, -0.05, 0.04]), spineRot: [-0.05, 0, 0], headRot: [-0.2, 0, 0], squash: 0.06, footL: [0.02, 0.04, 0.02], footR: [-0.02, 0.04, 0.02], footPitchL: 0.3, footPitchR: 0.3 }, ease: easeIn },
        { u: 0.58, d: { hipOff: [0, -0.11 * W * k, 0], spineRot: [0.26 * X, 0, 0], headRot: [0.04, 0, 0], squash: -0.12, hl: [ci.sx + 0.36, ci.shY - 0.32, 0.12], hr: [-ci.sx - 0.36, ci.shY - 0.32, 0.12],
          curlL: OPEN, curlR: OPEN, spreadL: 0.6, spreadR: 0.6, footL: [0.02, 0, 0.01], footR: [-0.02, 0, 0.01] }, ease: easeIn },
        { u: 0.7, d: { hipOff: [0, -0.005, 0], spineRot: [-0.1 * X, 0, 0], headRot: [-0.14, 0, 0], squash: 0.035, hl: [ci.sx + 0.1, ci.shY - 0.22, 0.2], hr: [-ci.sx - 0.1, ci.shY - 0.22, 0.2],
          el: [ci.sx + 0.35, ci.shY - 0.6, -0.1], er: [-ci.sx - 0.35, ci.shY - 0.6, -0.1], curlL: FIST, curlR: FIST, footL: [0.02, 0, 0.01], footR: [-0.02, 0, 0.01] }, ease: easeOut },
        { u: 0.82, d: { hipOff: [0, -0.035 * W * k, 0], spineRot: [0.06, 0, 0], headRot: [-0.04, 0, 0], squash: -0.025, hl: [ci.sx + 0.1, ci.shY - 0.34, 0.18], hr: [-ci.sx - 0.1, ci.shY - 0.34, 0.18],
          el: [ci.sx + 0.35, ci.shY - 0.6, -0.1], er: [-ci.sx - 0.35, ci.shY - 0.6, -0.1], curlL: FIST, curlR: FIST, footL: [0.02, 0, 0.01], footR: [-0.02, 0, 0.01] } },
        { u: 1, d: { hipOff: [0, -0.01, 0], spineRot: [-0.06, 0, 0], headRot: [-0.1, 0.05, 0], squash: 0.01, hl: [ci.sx + 0.12, ci.shY - 0.4, 0.16], hr: [-ci.sx - 0.12, ci.shY - 0.4, 0.16],
          el: [ci.sx + 0.35, ci.shY - 0.6, -0.1], er: [-ci.sx - 0.35, ci.shY - 0.6, -0.1], curlL: FIST, curlR: FIST, footL: [0.02, 0, 0.01], footR: [-0.02, 0, 0.01] }, ease: backOut },
      ]; },
    (c, l) => { const a = clamp((c.u - 0.24) / 0.34), h = 0.42 * legK(c.ci) * c.P.bounce * 4 * a * (1 - a);
      return { ...l, root: [0, h, 0, 0] }; }),

  // 77 heaving cry: hunched over, both hands pressed over the face (they follow the head), three shuddering sob-inhales then
  // a long wailing exhale that sinks the body, knees soft, toes turned in
  loopP({ id: 77, name: "heaving cry", n: 60, keys: ["sob inhale 1", "sob inhale 2", "sob inhale 3 (shoulders up)", "long wail (sink, head rocks)"], params: ["speed", "weight", "exag"], drift: 0.4 },
    (c, ph, s) => { const ci = c.ci, X = c.P.exag, W = c.P.weight, k = legK(ci);
      // inhale level: three jerky steps up, then a long slow release
      const step = (at: number) => smooth((ph - at) / 0.035) * 0.33 + 0.05 * Math.exp(-Math.max(0, ph - at - 0.035) * 40) * (ph > at ? 1 : 0);
      const I = ph < 0.34 ? step(0) + step(0.1) + step(0.2) : 1 - easeIO((ph - 0.34) / 0.66);
      const wail = smooth((ph - 0.36) / 0.1) * (1 - smooth((ph - 0.9) / 0.1));
      const sp: V3 = [0.36 * X - 0.12 * I, 0.05 * Math.sin(2 * Math.PI * ph), 0.03 * Math.sin(2 * Math.PI * ph + 1)];
      const hd: V3 = [0.36 - 0.1 * I + 0.05 * wail, 0.12 * Math.sin(2 * Math.PI * ph * 3) * wail * X, 0.08 * Math.sin(2 * Math.PI * ph * 1.5) * wail];
      const hpL = headPt(ci, hd[0], hd[1], [0.42, 0.12, 1], 0.055), hpR = headPt(ci, hd[0], hd[1], [-0.42, 0.06, 1], 0.055);
      return { ...s, hipOff: [0.01 * Math.sin(2 * Math.PI * ph), (-0.04 + 0.012 * I) * W * k, -0.01], hipRot: [0.06, 0, 0],
        spineRot: add3(s.spineRot!, sp), headRot: add3(s.headRot!, hd), squash: 1 - 0.015 + 0.03 * I, breathe: I,
        handL: hpL, handR: hpR, elbowL: [ci.sx + 0.2, ci.shY - 0.6, 0.45], elbowR: [-ci.sx - 0.2, ci.shY - 0.6, 0.45],
        handDirL: [-0.2, 1, 0.15], handDirR: [0.2, 1, 0.15], thumbL: [-1, 0, 0], thumbR: [1, 0, 0], curlL: [0.2, 0.1, 0.12, 0.15], curlR: [0.2, 0.1, 0.12, 0.15], spreadL: 0.3, spreadR: 0.3,
        footL: add3(s.footL!, [-0.01, 0, 0.01]), footR: add3(s.footR!, [0.01, 0, 0.01]), footYawL: -0.25, footYawR: 0.25, kneeL: [0.0, ci.hipY * 0.6, 0.9], kneeR: [0.0, ci.hipY * 0.6, 0.9] } as Layer;
    }),

  // 78 doubled-over laugh: folded forward at the waist, one hand clutching the belly, the other slaps the thigh; the torso
  // bounces in "ha-ha-ha" bursts, then rises for breath and folds again with the next slap
  sided(loopP({ id: 78, name: "doubled-over laugh", n: 40, keys: ["slap thigh (fold)", "ha-ha-ha bursts", "rise for breath", "fold again"], params: ["speed", "weight", "exag", "bounce"], drift: 0.3 },
    (c, ph, s) => { const ci = c.ci, X = c.P.exag, W = c.P.weight, k = legK(ci);
      const fold = 1 - 0.45 * smooth((ph - 0.7) / 0.18) + 0.45 * smooth((ph - 0.9) / 0.1);    // rise for breath, fold back
      const burst = ph > 0.08 && ph < 0.72 ? Math.max(0, Math.sin(2 * Math.PI * (ph - 0.08) * 8)) * (1 - 0.5 * (ph - 0.08) / 0.64) : 0;
      const slap = accent(ph, 0.04, 0.06, 0.12);
      const o: any = { ...s };
      o.hipOff = [0.01, (-0.06 * W * fold - 0.015 * burst * c.P.bounce - 0.015 * slap) * k, -0.07 * fold * k];
      o.hipRot = [0.32 * fold * X, 0, 0];
      o.spineRot = add3(s.spineRot!, [0.55 * fold * X + 0.08 * burst * X + 0.06 * slap, 0.06, 0.03]);
      o.headRot = add3(s.headRot!, [-0.42 * fold - 0.12 * burst, 0.05, 0.06 * Math.sin(2 * Math.PI * ph)]);
      o.squash = 1 - 0.025 * burst - 0.03 * slap;
      o.footL = add3(s.footL!, [0.025, 0, 0.02]); o.footR = add3(s.footR!, [-0.025, 0, 0.0]);
      // slapping hand (R): lifts before the beat, palm slaps onto the top of the thigh (knee from the leg IK, then
      // converted to chest space so the hand stays glued to the leg while the torso bounces)
      const hipJ: V3 = [-ci.hx, ci.hipY + o.hipOff[1], o.hipOff[2]], kn = kneeOf(ci, hipJ, o.footR);
      const t = nrm([kn[0] - hipJ[0], kn[1] - hipJ[1], kn[2] - hipJ[2]]), n: V3 = [0, t[2], -t[1]];
      const onThigh = add3(add3(v3(hipJ, kn, 0.6), n, 0.08), t, -0.05);
      const lift = ph >= 0.75 ? smooth((ph - 0.75) / 0.15) : ph < 0.04 ? 1 - easeIn(ph / 0.04) : 0;
      o.handR = toChest(ci, o, add3(onThigh, [-0.03, 0.16, 0.06], lift + 0.12 * burst));
      o.handDirR = toChestDir(o, nrm(add3(t, [0, -0.6, 0], lift))); o.thumbR = toChestDir(o, [1, 0, 0]);
      o.elbowR = [-ci.sx - 0.5, ci.shY - 0.2, -0.3]; o.curlR = [0.1, 0.15, 0.2, 0.25];
      // other hand holds the belly
      // (belly bulges past the chest front on pear bodies: keep the palm on the outside of the bulge, elbow out to the side)
      o.handL = [hipW(ci) * 0.62, ci.hipY + 0.26, front(ci) + 0.07 + 0.01 * burst]; o.elbowL = [ci.sx + 0.6, ci.shY - 0.45, -0.2];
      o.handDirL = [-0.9, -0.2, 0.2]; o.curlL = [0.3, 0.3, 0.35, 0.4];
      return o as Layer;
    })),

  // 79 proud chest puff: little exhale dip, BIG inhale (chest up and out, chin up, rise onto the toes) as the fists arc out
  // to the hips, heels drop with weight, overshoot, settle chest high with a proud look to the side
  oneShot({ id: 79, name: "proud chest puff", cat: CAT, n: 58, keys: ["exhale dip", "big inhale (rise on toes, arms arc out)", "fists on hips", "heels drop", "overshoot", "proud look aside"],
    params: ["speed", "weight", "exag", "posture"] },
    (c, s, X, W) => { const ci = c.ci, k = legK(ci), hw = hipW(ci) + 0.05;
      const hips: Spec = { hl: [hw, ci.hipY + 0.12, 0.0], hr: [-hw, ci.hipY + 0.12, 0.0], el: [ci.sx + 0.6, ci.shY - 0.2, -0.3], er: [-ci.sx - 0.6, ci.shY - 0.2, -0.3],
        curlL: FIST, curlR: FIST, handDirL: [-0.5, -1, 0.1], handDirR: [0.5, -1, 0.1] };
      const toes = (p: number): Spec => ({ footPitchL: p, footPitchR: p, toeL: -p, toeR: -p, footL: pivot(ci, p), footR: pivot(ci, p) });
      return [
        { u: 0, d: {} },
        { u: 0.12, d: { spineRot: [0.1, 0, 0], headRot: [0.1, 0, 0], hipOff: [0, -0.03 * W * k, 0], squash: -0.03, breathe: -0.5, hl: [ci.sx + 0.04, ci.shY - ci.arm * 0.9, 0.08], hr: [-ci.sx - 0.04, ci.shY - ci.arm * 0.9, 0.08] } },
        { u: 0.3, d: { ...toes(0.28), spineRot: [-0.24 * X, 0, 0], headRot: [-0.2 * X, 0, 0], hipOff: [0, 0.015, 0.02], squash: 0.06, breathe: 1,
          hl: [ci.sx + 0.34, ci.shY - 0.42, -0.04], hr: [-ci.sx - 0.34, ci.shY - 0.42, -0.04], el: [ci.sx + 0.6, ci.shY - 0.2, -0.3], er: [-ci.sx - 0.6, ci.shY - 0.2, -0.3], curlL: FIST, curlR: FIST }, ease: easeOut },
        { u: 0.42, d: { ...hips, ...toes(0.3), spineRot: [-0.3 * X, 0, 0], headRot: [-0.25 * X, 0, 0], hipOff: [0, 0.016, 0.025], squash: 0.07, breathe: 1 }, ease: easeOut },
        { u: 0.54, d: { ...hips, spineRot: [-0.22 * X, 0, 0], headRot: [-0.18 * X, 0, 0], hipOff: [0, -0.015 * W * k, 0.02], squash: 0.02, breathe: 0.9 }, ease: easeIn },
        { u: 0.66, d: { ...hips, spineRot: [-0.27 * X, 0, 0], headRot: [-0.22 * X, 0, 0], hipOff: [0, -0.004, 0.022], squash: 0.05, breathe: 0.9 }, ease: easeOut },
        { u: 0.82, d: { ...hips, spineRot: [-0.25 * X, 0.04, 0], headRot: [-0.2 * X, 0.3 * X, -0.05], hipOff: [0, -0.006, 0.02], squash: 0.045, breathe: 0.85 }, ease: easeIO },
        { u: 1, d: { ...hips, spineRot: [-0.24 * X, 0.02, 0], headRot: [-0.2 * X, 0.12 * X, -0.03], hipOff: [0, -0.006, 0.02], squash: 0.045, breathe: 0.8 }, ease: backOut },
      ]; }),
];

