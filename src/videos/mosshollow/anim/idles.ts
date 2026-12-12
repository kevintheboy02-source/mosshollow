// G. Idles (clips 90-97). Seamless loops built to be LAYERED: every offset from the stance is small, all periodic
// motion runs on the loop phase (pnoise is periodic too), and each cycle starts and ends on the same pose, so a clip
// can play for any number of cycles, crossfade in/out of anything, or ride under another layer.
// Distances scale with the character (s = H / 1.75, positions from ci); tempo from P.speed, depth from P.weight,
// amplitude from P.exag, chest/head carriage from P.posture.
import { CharInfo, Clip, Ctx, Layer, Persona, add3, backOut, clamp, easeIO, easeOut, lerp, smooth, stance } from "./core";
import type { V3 } from "../pose";
import { C4, bump, dep, headPt, pnoise, trk, trkC, win } from "./pairs";

const CAT = "G. Idles";
type Side = "L" | "R";

/** loop phase 0..1 of a clip with a cycle of N frames at P.speed */
const phase = (c: Ctx, N: number) => { const n = Math.max(1, Math.round(N / c.P.speed)); return (((c.f / n) % 1) + 1) % 1; };
/** periodic scalar key track over a loop phase: keys must start at u = 0 and end at u = 1 with the same value */
const lp = (keys: { u: number; v: number; ease?: (t: number) => number }[], ph: number) => {
  let i = 0; while (i < keys.length - 1 && ph > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  if (a === b) return a.v;
  return lerp(a.v, b.v, (b.ease ?? easeIO)(clamp((ph - a.u) / Math.max(1e-6, b.u - a.u))));
};
const sc = (ci: CharInfo) => ci.H / 1.75;
/** periodic micro drift (seamless) so nothing is ever perfectly still */
const pdrift = (l: Layer, ph: number, seed: number, a = 1): Layer => ({ ...l,
  spineRot: add3(l.spineRot ?? [0, 0, 0], [pnoise(ph, seed) * 0.008 * a, pnoise(ph, seed + 3) * 0.014 * a, pnoise(ph, seed + 6) * 0.007 * a]),
  headRot: add3(l.headRot ?? [0, 0, 0], [pnoise(ph, seed + 9) * 0.014 * a, pnoise(ph, seed + 12) * 0.025 * a, pnoise(ph, seed + 15) * 0.01 * a]),
});
/** breathing component (0..1, inhale slower than exhale, short pause), shared by every idle */
const breath = (ph: number, cycles = 1) => {
  const p = (ph * cycles) % 1;
  return p < 0.42 ? easeIO(p / 0.42) : p < 0.9 ? 1 - easeIO((p - 0.42) / 0.48) : 0;
};
const applyBreath = (l: Layer, ci: CharInfo, b: number, a = 1): Layer => {
  const s = sc(ci);
  return { ...l, breathe: b,
    spineRot: add3(l.spineRot ?? [0, 0, 0], [-0.02 * b * a, 0, 0]),
    headRot: add3(l.headRot ?? [0, 0, 0], [0.01 * b * a, 0, 0]),
    hipOff: add3(l.hipOff ?? [0, 0, 0], [0, 0.003 * b * s * a, 0]),
    handL: l.handL ? add3(l.handL, [0.004 * b * a, 0.01 * b * s * a, 0]) : l.handL,
    handR: l.handR ? add3(l.handR, [-0.004 * b * a, 0.01 * b * s * a, 0]) : l.handR,
  };
};
const hset = (l: Layer, side: Side, p: V3, curl?: C4, elbow?: V3): Layer => {
  const o: any = { ...l }; o["hand" + side] = p; if (curl) o["curl" + side] = curl; if (elbow) o["elbow" + side] = elbow; return o;
};
/** mirror a layer left <-> right (for args.side) */
const mirror = (l: Layer): Layer => {
  const o: any = {};
  const mp = (v?: V3) => (v ? ([-v[0], v[1], v[2]] as V3) : undefined);
  const mr = (v?: V3) => (v ? ([v[0], -v[1], -v[2]] as V3) : undefined);
  for (const [k, v] of Object.entries(l)) if (v !== undefined) o[k] = v;
  for (const k of ["hipOff"]) o[k] = mp((l as any)[k]);
  for (const k of ["hipRot", "spineRot", "headRot", "tumble"]) if ((l as any)[k]) o[k] = mr((l as any)[k]);
  const pairs: [string, (v: any) => any][] = [["hand", mp], ["elbow", mp], ["handDir", mp], ["thumb", mp], ["foot", mp], ["knee", mp],
    ["curl", (v) => v], ["spread", (v) => v], ["footPitch", (v) => v], ["toe", (v) => v], ["footYaw", (v) => (v === undefined ? v : -v)], ["handsRoot", (v) => v]];
  for (const [k, f] of pairs) {
    const a = (l as any)[k + "L"], b = (l as any)[k + "R"];
    delete o[k + "L"]; delete o[k + "R"];
    if (b !== undefined) o[k + "L"] = f(b);
    if (a !== undefined) o[k + "R"] = f(a);
  }
  if (l.root) o.root = [-l.root[0], l.root[1], l.root[2], -l.root[3]];
  return o;
};

type IdleDef = { id: number; name: string; N: number; blendIn: number; blendOut: number; keys: string[]; params: (keyof Persona)[]; ev: (c: Ctx, ph: number) => Layer };
const idle = (d: IdleDef): Clip => ({
  id: d.id, name: d.name, cat: CAT, loop: true, blendIn: d.blendIn, blendOut: d.blendOut, keys: d.keys, params: d.params,
  frames: (P) => Math.max(1, Math.round(d.N / P.speed)),
  eval: (c) => { const l = d.ev(c, phase(c, d.N)); return { ...l, root: [0, 0, 0, 0] }; },
});

// ================================================================ clips
// 90 breathing: a full, slow breath: chest rises and opens, shoulders and arms float up and out a touch, head counters,
// exhale falls a little faster, short pause. The idle layer in Perf breathes too; this one is deeper and readable.
const BREATHING = idle({ id: 90, name: "breathing", N: 112, blendIn: 12, blendOut: 12, params: ["speed", "exag", "posture", "weight"],
  keys: ["rest (exhaled)", "inhale (chest up, arms float)", "top of breath", "exhale (settle)", "pause"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag, b = breath(ph);
    let l: Layer = stance(ci, P);
    l = applyBreath(l, ci, b, 1.5 * X);
    l = { ...l, squash: 1 + 0.006 * b * X, hipOff: add3(l.hipOff!, [0, -0.002 * (1 - b) * s * P.weight, 0]),
      headRot: add3(l.headRot!, [-0.012 * b * X, 0, 0]),
      curlL: [0.25 - 0.05 * b, 0.3 - 0.06 * b, 0.35 - 0.06 * b, 0.4 - 0.06 * b], curlR: [0.25 - 0.05 * b, 0.3 - 0.06 * b, 0.35 - 0.06 * b, 0.4 - 0.06 * b] };
    return pdrift(l, ph, 90, 0.6);
  } });

// 91 weight shift: centre -> settle onto the left leg (hip out, pelvis drops on the free side, free heel lifts, chest
// counters) -> hold with drift -> transfer through centre -> right leg -> back to centre. Feet stay planted.
const WEIGHT_SHIFT = idle({ id: 91, name: "weight shift", N: 210, blendIn: 15, blendOut: 15, params: ["speed", "exag", "weight", "posture"],
  keys: ["centre", "shift onto L (hip out, free knee bends)", "hold L (drift)", "transfer", "hold R", "back to centre"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag;
    const os = (v: number) => (t: number) => backOut(t, v);
    const ws = lp([{ u: 0, v: 0 }, { u: 0.08, v: 0 }, { u: 0.22, v: 1, ease: os(1.2) }, { u: 0.44, v: 0.9 }, { u: 0.62, v: -1, ease: os(1.2) }, { u: 0.84, v: -0.9 }, { u: 1, v: 0 }], ph);
    const a = 0.028 * s * X * Math.sqrt(P.weight);
    const L = Math.max(0, ws), R = Math.max(0, -ws);
    let l: Layer = stance(ci, P);
    l = { ...l,
      hipOff: add3(l.hipOff!, [ws * a, -0.006 * Math.abs(ws) * s * P.weight, 0]),
      hipRot: [0, ws * 0.04 * X, ws * 0.055 * X],
      spineRot: add3(l.spineRot!, [0, -ws * 0.03 * X, -ws * 0.07 * X]),
      headRot: add3(l.headRot!, [0, ws * 0.04 * X, ws * 0.04 * X]),
      // the free leg relaxes: heel peels up, knee drifts in and forward
      footPitchL: 0.16 * R * X, footPitchR: 0.16 * L * X, toeL: -0.12 * R, toeR: -0.12 * L,
      footL: add3(l.footL!, [0, 0.006 * R * s, 0]), footR: add3(l.footR!, [0, 0.006 * L * s, 0]),
      kneeL: add3(l.kneeL!, [-0.2 * R, 0, 0]), kneeR: add3(l.kneeR!, [0.2 * L, 0, 0]),
      // arms hang from the shifting shoulders: a little pendulum lag outwards
      handL: add3(l.handL!, [0.012 * ws * s, 0, 0]), handR: add3(l.handR!, [0.012 * ws * s, 0, 0]),
    };
    l = applyBreath(l, ci, breath(ph, 2), X);
    return pdrift(l, ph, 91, 0.7);
  } });

// 92 look around: head leads, chest follows late; glance left (overshoot, settle, a little look up), sweep through
// centre with a dip of the head (arc), glance right, return. Eyes are the mixer's job; this moves head + chest.
const LOOK_AROUND = idle({ id: 92, name: "look around", N: 180, blendIn: 10, blendOut: 10, params: ["speed", "exag", "posture"],
  keys: ["centre", "glance left (overshoot)", "hold left, look up a bit", "sweep through centre (head dips)", "glance right", "hold right", "back to centre"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, X = P.exag;
    const yawT = (p: number) => lp([{ u: 0, v: 0 }, { u: 0.08, v: 0 }, { u: 0.2, v: 0.62, ease: (t) => backOut(t, 1.6) }, { u: 0.4, v: 0.56 },
      { u: 0.56, v: -0.58, ease: (t) => backOut(t, 1.4) }, { u: 0.76, v: -0.52 }, { u: 0.9, v: 0, ease: (t) => backOut(t, 1.1) }, { u: 1, v: 0 }], ((p % 1) + 1) % 1);
    const yaw = yawT(ph) * X;
    const chestYaw = yawT(ph - 0.035) * 0.28 * X;       // chest follows ~6 frames late
    const pitch = lp([{ u: 0, v: 0 }, { u: 0.2, v: 0 }, { u: 0.3, v: -0.1 }, { u: 0.4, v: -0.08 }, { u: 0.48, v: 0.06 }, { u: 0.56, v: 0 }, { u: 1, v: 0 }], ph) * X
      + 0.05 * bump(ph, 0.08, 0.14, 0.2) + 0.05 * bump(ph, 0.76, 0.83, 0.9);   // small dips through the turns
    let l: Layer = stance(ci, P);
    l = { ...l,
      headRot: add3(l.headRot!, [pitch, yaw * 0.72, -yaw * 0.06]),
      spineRot: add3(l.spineRot!, [0, chestYaw, 0]),
      hipRot: [0, chestYaw * 0.25, 0],
      // weight drifts toward the side being looked at
      hipOff: add3(l.hipOff!, [chestYaw * 0.03 * sc(ci), 0, 0]),
      handL: add3(l.handL!, [0, 0, -chestYaw * 0.05]), handR: add3(l.handR!, [0, 0, chestYaw * 0.05]),
    };
    l = applyBreath(l, ci, breath(ph, 2), X);
    return pdrift(l, ph, 92, 0.5);
  } });

// 93 check an object: left hand held up in front of the chest (a phone / watch / pebble), head tipped down to it; the
// hand turns it, the thumb swipes, the head tilts with interest, once glances up and back down.
const CHECK_OBJECT = idle({ id: 93, name: "check an object", N: 150, blendIn: 12, blendOut: 12, params: ["speed", "exag", "posture"],
  keys: ["hand up, look down at it", "turn it (wrist roll)", "thumb swipe x2", "glance up", "back down, tilt head"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag;
    const turn = pnoise(ph, 931) * 0.6 + 0.4 * Math.sin(2 * Math.PI * ph);
    const up = bump(ph, 0.5, 0.58, 0.7);
    const swipe = (Math.max(0, Math.sin(2 * Math.PI * ph * 4)) ** 2) * win(ph, 0.1, 0.14, 0.4, 0.46);
    let l: Layer = stance(ci, P);
    const hand: V3 = [ci.sx * 0.32 + 0.012 * turn * s, ci.shY - 0.3 * s + 0.01 * turn * s - 0.006 * up * s, dep(ci) + 0.17 * s];
    l = { ...l,
      spineRot: add3(l.spineRot!, [0.05 + 0.02 * up, 0.08, 0]),
      headRot: add3(l.headRot!, [(0.42 - 0.38 * up) * X, 0.16 * X * (1 - 0.5 * up), (0.08 + 0.05 * turn) * X]),
      hipOff: add3(l.hipOff!, [0.008 * s, 0, 0]),
      handDirL: [-0.35 - 0.15 * turn, 0.35, 0.86],
      thumbL: [0, 1, 0.15 * turn],
      handR: add3(l.handR!, [0, 0.01 * s, 0.03 * s]),
    };
    l = hset(l, "L", hand, [0.4 + 0.45 * swipe, 0.55, 0.62, 0.68], [ci.sx + 0.5, ci.shY - 0.55, -0.2]);
    l = applyBreath(l, ci, breath(ph, 2), X);
    return pdrift(l, ph, 93, 0.5);
  } });

// 94 yawn and stretch: a small sink (anticipation), arms sweep up the front in an arc to overhead (fingers spread,
// up on the toes, chest arches, head back, mouth-time), hold and tremble, arms fall out to the sides in a wide arc,
// a little shake-out, settle.
const YAWN = idle({ id: 94, name: "yawn and stretch", N: 190, blendIn: 12, blendOut: 12, params: ["speed", "exag", "weight", "posture"],
  keys: ["rest", "sink (anticipation)", "arms sweep up the front (arc)", "full stretch on toes (arch, head back, tremble)", "arms fall out wide (arc)", "shake-out, settle"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag;
    const s0 = stance(ci, P);
    const str = win(ph, 0.24, 0.42, 0.56, 0.68);                   // stretch envelope
    const sink = bump(ph, 0.08, 0.18, 0.3);
    const trem = Math.sin(2 * Math.PI * ph * 34) * win(ph, 0.42, 0.45, 0.54, 0.58);
    const toes = win(ph, 0.3, 0.42, 0.55, 0.64) * Math.min(1, P.exag);
    let l: Layer = { ...s0,
      hipOff: add3(s0.hipOff!, [0, (-0.025 * sink * P.weight + 0.018 * toes) * s, 0]),
      spineRot: add3(s0.spineRot!, [0.06 * sink - 0.16 * str * X + trem * 0.006, 0, 0.03 * str]),
      headRot: add3(s0.headRot!, [0.1 * sink - 0.3 * str * X, 0, -0.06 * str]),
      squash: 1 - 0.02 * sink + 0.035 * str * X,
      footPitchL: 0.45 * toes, footPitchR: 0.45 * toes, toeL: -0.5 * toes, toeR: -0.5 * toes,
      footL: add3(s0.footL!, [0, 0.018 * toes * s, 0]), footR: add3(s0.footR!, [0, 0.018 * toes * s, 0]),
      breathe: win(ph, 0.2, 0.42, 0.56, 0.75),
    };
    const shake = Math.sin(2 * Math.PI * ph * 12) * win(ph, 0.72, 0.76, 0.84, 0.88);
    for (const sd of ["L", "R"] as const) {
      const g = sd === "L" ? 1 : -1, sH = (sd === "L" ? s0.handL : s0.handR) as V3;
      const p = trk([
        { u: 0, p: sH },
        { u: 0.16, p: add3(sH, [-g * 0.03, 0.03 * s, 0.06 * s]) },
        { u: 0.28, p: [g * ci.sx * 0.6, ci.shY + 0.02 * s, dep(ci) + 0.16 * s] },                    // up the front (arc)
        { u: 0.42, p: [g * (ci.sx * 0.75 + 0.04 * s), ci.shY + ci.arm * 0.92, 0.0], ease: easeOut },   // overhead
        { u: 0.56, p: [g * (ci.sx * 0.85 + 0.05 * s), ci.shY + ci.arm * 0.9, -0.01] },
        { u: 0.66, p: [g * (ci.sx + ci.arm * 0.78), ci.shY + 0.06 * s, 0.0] },                     // falling out wide
        { u: 0.76, p: [g * (ci.sx + 0.16 * s), ci.shY - ci.arm * 0.8, 0.03] , ease: easeOut },
        { u: 0.9, p: add3(sH, [g * 0.01, 0, 0]) },
        { u: 1, p: sH }], ph);
      const cr = trkC([{ u: 0, v: s0.curlL as C4 }, { u: 0.2, v: [0.3, 0.4, 0.45, 0.5] }, { u: 0.34, v: [0, 0, 0.02, 0.04] }, { u: 0.6, v: [0, 0, 0.02, 0.04] }, { u: 0.78, v: [0.15, 0.2, 0.22, 0.26] }, { u: 1, v: s0.curlL as C4 }], ph);
      const el: V3 = [g * (ci.sx + 0.55), ci.shY - 0.2 + 0.4 * str, -0.35 + 0.2 * str];
      l = hset(l, sd, add3(p, [0, shake * 0.012 * s, trem * 0.006 * s]), cr, el);
    }
    const sp = 0.8 * win(ph, 0.3, 0.38, 0.58, 0.66);
    l = { ...l, spreadL: sp, spreadR: sp };
    return pdrift(l, ph, 94, 0.5 * (1 - str));
  } });

// 95 scratch head: right hand rises in an arc out to the side and onto the side/top of the head, scratches (quick
// little circles, fingers clawing), head tilts into it, puzzled; hand drops back in an arc.
const SCRATCH = idle({ id: 95, name: "scratch head", N: 130, blendIn: 10, blendOut: 10, params: ["speed", "exag", "posture"],
  keys: ["rest", "hand rises (arc out to the side)", "scratch x6 (head tilts in)", "hand drops (arc)", "settle"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag;
    const s0 = stance(ci, P);
    const on = win(ph, 0.1, 0.3, 0.66, 0.84);
    const scr = win(ph, 0.27, 0.31, 0.64, 0.68);
    let l: Layer = { ...s0,
      headRot: add3(s0.headRot!, [0.07 * on, -0.1 * on * X, 0.15 * on * X]),
      spineRot: add3(s0.spineRot!, [0.02 * on, -0.04 * on, 0.04 * on * X]),
      hipOff: add3(s0.hipOff!, [-0.01 * on * s, 0, 0]),
    };
    const w = 2 * Math.PI * ph * 26;
    const top = add3(headPt(ci, l.headRot, [-0.62, 0.72, 0.05], 0.025), [Math.cos(w) * 0.012 * s * scr, Math.sin(w) * 0.01 * s * scr, 0]);
    const sR = s0.handR as V3;
    const p = trk([
      { u: 0, p: sR },
      { u: 0.1, p: sR },
      { u: 0.22, p: [-ci.sx - 0.22 * s, ci.shY - 0.04 * s, 0.1 * s] },     // out to the side, rising (arc)
      { u: 0.3, p: top, ease: easeOut },
      { u: 0.66, p: top },
      { u: 0.76, p: [-ci.sx - 0.2 * s, ci.shY - 0.12 * s, 0.08 * s], ease: easeIO },
      { u: 0.88, p: add3(sR, [-0.01, 0.01, 0.0]), ease: (t) => backOut(t, 1.2) },
      { u: 1, p: sR }], ph);
    const claw = 0.5 + 0.2 * Math.sin(w * 0.5);
    const cr = trkC([{ u: 0, v: s0.curlR as C4 }, { u: 0.2, v: [0.2, 0.3, 0.35, 0.4] }, { u: 0.3, v: [0.3, 0.45, 0.5, 0.55] }, { u: 0.66, v: [0.3, 0.45, 0.5, 0.55] }, { u: 0.8, v: s0.curlR as C4 }, { u: 1, v: s0.curlR as C4 }], ph);
    const crS: C4 = [cr[0], lerp(cr[1], claw, scr), lerp(cr[2], claw + 0.05, scr), lerp(cr[3], claw + 0.1, scr)];
    l = hset(l, "R", p, crS, [-ci.sx - 0.6, ci.shY + 0.1 * on, -0.2 * on - 0.4 * (1 - on)]);
    l = applyBreath(l, ci, breath(ph), X);
    return pdrift(l, ph, 95, 0.6);
  } });

// 96 sway while waiting: hands clasped behind the back, a slow side-to-side sway from the ankles (hips lead, head
// counters), one rock up onto the toes and back onto the heels per cycle, a glance off to the side.
const SWAY = idle({ id: 96, name: "sway while waiting", N: 160, blendIn: 12, blendOut: 12, params: ["speed", "exag", "weight", "bounce", "posture"],
  keys: ["hands behind back", "sway left", "rock up onto toes", "sway right", "rock back onto heels", "glance aside"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag;
    const s0 = stance(ci, P);
    const sw = Math.sin(2 * Math.PI * ph);
    const toes = bump(ph, 0.18, 0.3, 0.44) * P.bounce, heels = bump(ph, 0.62, 0.72, 0.84);
    const glance = win(ph, 0.5, 0.58, 0.74, 0.82);
    let l: Layer = { ...s0,
      hipOff: add3(s0.hipOff!, [sw * 0.018 * s * X, (0.016 * toes - 0.004 * heels * P.weight) * s, (0.012 * toes - 0.01 * heels) * s]),
      hipRot: [0, 0, sw * 0.025 * X],
      spineRot: add3(s0.spineRot!, [-0.02 * toes + 0.02 * heels, 0, -sw * 0.045 * X]),
      headRot: add3(s0.headRot!, [-0.04 * toes + 0.03 * heels, 0.32 * glance * X, sw * 0.025 * X]),
      footPitchL: 0.3 * toes - 0.14 * heels, footPitchR: 0.3 * toes - 0.14 * heels, toeL: -0.4 * toes, toeR: -0.4 * toes,
      footL: add3(s0.footL!, [0, (0.012 * toes + 0.006 * heels) * s, 0]), footR: add3(s0.footR!, [0, (0.012 * toes + 0.006 * heels) * s, 0]),
    };
    // hands clasped behind the back (left hand holds the right wrist), riding the sway a little
    const zb = -(dep(ci) * 0.95 + 0.06 * s), yb = ci.hipY + 0.04 * s;
    l = hset(l, "L", [0.035 * s - sw * 0.006, yb + 0.012 * s, zb], [0.5, 0.55, 0.6, 0.65], [ci.sx + 0.5, ci.shY - 0.3, -0.7]);
    l = hset(l, "R", [-0.02 * s - sw * 0.006, yb, zb - 0.01 * s], [0.3, 0.35, 0.4, 0.45], [-ci.sx - 0.5, ci.shY - 0.3, -0.7]);
    l = applyBreath(l, ci, breath(ph), X);
    return pdrift(l, ph, 96, 0.6);
  } });

// 97 lean on wall: the wall is on the character's left (args.side "L", default; "R" mirrors). Hips slide toward the
// wall and the body inclines until the shoulder rests on it, the outside foot crosses over and rests on its toe,
// arms folded; the crossed foot taps once, the head drifts and looks along the wall, breathing.
// The wall plane: x = wallX(ci) in character space on that side (see export below).
export const wallX = (ci: CharInfo) => ci.sx + 0.14 * sc(ci) + 0.17 * sc(ci);
const LEAN = idle({ id: 97, name: "lean on wall", N: 200, blendIn: 16, blendOut: 16, params: ["speed", "exag", "posture", "weight"],
  keys: ["shoulder on wall, legs crossed, arms folded", "settle (breath)", "toe tap x2", "look along the wall", "shift shoulder, settle"],
  ev: (c, ph) => {
    const ci = c.ci, P = c.P, s = sc(ci), X = P.exag;
    const s0 = stance(ci, P);
    const tap = Math.max(0, Math.sin(2 * Math.PI * ph * 8)) * win(ph, 0.25, 0.27, 0.38, 0.4);
    const look = win(ph, 0.48, 0.56, 0.72, 0.8);
    const shift = bump(ph, 0.82, 0.88, 0.97);
    const b = breath(ph, 2);
    const ln = 0.14 * Math.min(1.3, X);                               // incline toward the wall (rad)
    let l: Layer = { ...s0,
      hipOff: add3(s0.hipOff!, [0.11 * s + 0.004 * shift * s, -0.02 * s * P.weight - 0.004 * shift * s, 0]),
      hipRot: [0, -0.05, -ln],
      spineRot: add3(s0.spineRot!, [0.02, -0.06, -0.06 - 0.01 * b + 0.02 * shift]),
      headRot: add3(s0.headRot!, [0.04 - 0.06 * look, (0.08 + 0.55 * look) * X, 0.1 - 0.05 * look]),
      // left (wall-side) foot planted under the hip line, right foot crossed over in front, resting on its toe
      footL: [ci.hx + 0.012, ci.ankle, 0.0],
      footR: [ci.hx * 0.6, ci.ankle + 0.035 * s + 0.02 * s * tap, 0.13 * s],
      footPitchR: 0.75 + 0.15 * tap, toeR: -0.6, footYawR: 0.25, footYawL: 0.1,
      kneeL: [ci.hx + 0.3, ci.hipY * 0.6, 0.9], kneeR: [ci.hx * 0.2, ci.hipY * 0.6, 1],
    };
    // arms folded across the chest: each hand tucks to the opposite upper arm, right forearm on top
    const fy = ci.shY - 0.27 * s, fz = dep(ci) * 0.85 + 0.07 * s;
    l = hset(l, "L", [-ci.sx * 0.72, fy + 0.005 * b, fz], [0.35, 0.4, 0.45, 0.5], [ci.sx + 0.3, ci.shY - 0.45, 0.9]);
    l = hset(l, "R", [ci.sx * 0.72, fy + 0.03 * s + 0.005 * b, fz + 0.04 * s], [0.35, 0.4, 0.45, 0.5], [-ci.sx - 0.3, ci.shY - 0.45, 0.9]);
    l = { ...l, breathe: b };
    l = pdrift(l, ph, 97, 0.6);
    return (c.args?.side ?? "L") === "R" ? mirror(l) : l;
  } });

export const IDLES: Clip[] = [BREATHING, WEIGHT_SHIFT, LOOK_AROUND, CHECK_OBJECT, YAWN, SCRATCH, SWAY, LEAN];
void smooth;
