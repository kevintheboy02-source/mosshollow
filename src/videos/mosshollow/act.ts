// Copied from src/videos/pebble/act.ts (body acting helpers). Face tracks, blinks and lip sync live in ./faceLib.ts.
// Film acting helpers: key-posed custom clips (character-independent deltas written as functions of CharInfo),
// the three story clips (float asleep / wake and drop / fall asleep standing then float up), sitting, holding,
// face tracks with auto-blinks, and text-driven lip sync.
import type { V3 } from "./pose";
import { CharInfo, Clip, Ctx, Delta, Layer, Persona, applyDelta, clamp, easeIO, easeIn, easeOut, key, lerp, noise, smooth, stance } from "./anim/core";

export type DK = { u: number; d: (ci: CharInfo) => Delta; ease?: (t: number) => number };
let NEXT_ID = 900;
/** key-posed one-shot (or loop) clip; root(u, t, ci) gives [x, y, z, yaw] root motion */
export const act = (name: string, frames: number, ks: DK[], o: { loop?: boolean; blendIn?: number; root?: (u: number, t: number, ci: CharInfo) => [number, number, number, number]; extra?: (c: Ctx, l: Layer) => Layer } = {}): Clip => ({
  id: NEXT_ID++, name, cat: "film", frames: () => frames, loop: o.loop ?? false, blendIn: o.blendIn ?? 6, blendOut: 6, keys: ks.map((k) => `${k.u}`), params: ["exag"],
  eval: (c) => {
    const u = o.loop ? (c.t * 30 / frames) % 1 : c.u;
    let l = ks.length ? key(stance(c.ci, c.P), ks.map((k) => ({ u: k.u, d: k.d(c.ci), ease: k.ease })), u, c.P.exag) : ({ ...stance(c.ci, c.P) } as Layer);
    if (o.root) l.root = o.root(u, c.t, c.ci);
    if (o.extra) l = o.extra(c, l);
    return l;
  },
});
/** a held pose (delta) with a tiny settle */
export const hold = (name: string, frames: number, d: (ci: CharInfo) => Delta, blendIn = 8) => act(name, frames, [{ u: 0, d }, { u: 1, d }], { blendIn });

// ----------------------------------------------------------- reusable deltas (char space: +x = own left, +z = forward)
/** hand target as an offset from the shoulder, in units of arm length */
export const handAt = (ci: CharInfo, side: "L" | "R", x: number, y: number, z: number): V3 => {
  const s = side === "L" ? 1 : -1;
  const st = stance(ci)[side === "L" ? "handL" : "handR"] as V3;
  return [ci.sx * s + x * ci.arm * s - st[0], ci.shY + y * ci.arm - st[1], z * ci.arm - st[2]];
};
export const FIST: [number, number, number, number] = [0.9, 0.95, 0.95, 1];
export const OPEN: [number, number, number, number] = [0.05, 0.05, 0.05, 0.05];
export const POINT: [number, number, number, number] = [0.8, 0, 0.95, 1];
export const GRIP: [number, number, number, number] = [0.6, 0.7, 0.75, 0.8];
export const RELAX: [number, number, number, number] = [0.25, 0.3, 0.35, 0.4];

/** lying-on-back float, limbs drifting (delta) */
export const floatPose = (ci: CharInfo, ph = 0, t = 0): Delta => ({
  tumble: [-1.22 + 0.05 * Math.sin(t * 0.9 + ph), 0.1 * Math.sin(t * 0.5 + ph), 0.08 * Math.sin(t * 0.7 + ph)], tumbleY: ci.hipY,
  handL: handAt(ci, "L", 0.35, -0.45 + 0.06 * Math.sin(t * 1.1 + ph), 0.25), handR: handAt(ci, "R", 0.3, -0.5 + 0.06 * Math.sin(t * 1.2 + ph + 1), 0.3),
  footL: [0.02, ci.leg * 0.18, ci.leg * 0.12], footR: [-0.03, ci.leg * 0.1, ci.leg * 0.2],
  headRot: [-0.25, 0.15 * Math.sin(t * 0.4 + ph), 0], spineRot: [-0.08, 0, 0], curlL: RELAX, curlR: RELAX,
});
const floatY = (t: number, ph: number) => 0.05 * Math.sin(t * 1.3 + ph);

/** floating asleep at height y (root y), gently bobbing and drifting */
export const floatAsleep = (frames: number, y: number, ph = 0, yaw = 0): Clip => ({
  id: NEXT_ID++, name: "float asleep", cat: "film", frames: () => frames, loop: true, blendIn: 10, blendOut: 10, keys: ["float"], params: [],
  eval: (c) => { const l = applyDelta(stance(c.ci, c.P), floatPose(c.ci, ph, c.t)); l.root = [0.04 * Math.sin(c.t * 0.3 + ph), y + floatY(c.t, ph), 0, yaw + 0.05 * Math.sin(c.t * 0.25 + ph)]; return l; },
});
/** asleep -> eyes snap open -> body rights itself -> drops from y0 to the floor (yLand) -> squash -> dazed stand. u-wise timing */
export const wakeDrop = (y0: number, yLand = 0, ph = 0, dazed = 24): Clip => {
  const g = 9.8, fall = Math.sqrt((2 * Math.max(0.01, y0 - yLand)) / g);
  const fF = Math.round(fall * 30), wake = 7, land = 10;
  const n = wake + fF + land + dazed;
  return {
    id: NEXT_ID++, name: "wake and drop", cat: "film", frames: () => n, loop: false, blendIn: 1, blendOut: 6, keys: ["wake", "fall", "land", "dazed"], params: [],
    eval: (c) => {
      const f = c.f, ci = c.ci; const s = stance(ci, c.P);
      if (f < wake) { const k = easeOut(f / wake); const l = applyDelta(s, floatPose(ci, ph, c.t), 1 - k * 0.35);
        l.root = [0, y0 + floatY(c.t, ph) + 0.06 * k, 0, 0]; return l; }
      const tf = (f - wake) / 30;
      if (f < wake + fF) { // falling: snap upright, flail
        const k = easeOut(Math.min(1, (f - wake) / 6));
        const l = applyDelta(s, { ...floatPose(ci, ph, c.t), handL: handAt(ci, "L", 0.7, 0.55, 0.1), handR: handAt(ci, "R", 0.7, 0.5, 0.15), curlL: OPEN, curlR: OPEN, footL: [0.04, ci.leg * 0.12, 0.05], footR: [-0.04, ci.leg * 0.08, -0.04], headRot: [-0.2, 0, 0] }, 1);
        l.tumble = [lerp(-1.22, 0.05, k), 0, 0]; l.tumbleY = ci.hipY;
        l.squash = 1 + 0.12 * k;
        l.root = [0, Math.max(yLand, y0 - 0.5 * g * tf * tf), 0, 0]; return l;
      }
      const fl = f - wake - fF;
      const onMat = yLand > 0.05;
      const sqAmp = onMat ? 0.36 : 0.32;
      const sq = fl < land ? 1 - sqAmp * Math.sin((fl / land) * Math.PI) * (1 - fl / land * 0.4) : 1;
      const reb = onMat && fl >= land && fl < land + 14 ? 0.16 * Math.sin(((fl - land) / 14) * Math.PI) : 0;
      const dz = fl >= land ? smooth((fl - land) / Math.max(1, dazed)) : 0;
      const splay = onMat && fl < land + 12 ? 1 - smooth((fl - land) / 12) : 0;
      const l = applyDelta(s, { hipOff: [0, -0.14 * (fl < land ? Math.sin((fl / land) * Math.PI) : 0), 0],
        handL: handAt(ci, "L", 0.35 + 0.35 * splay, -0.2 * dz - 0.1 + 0.45 * splay, 0.1),
        handR: handAt(ci, "R", 0.35 + 0.35 * splay, -0.25 * dz - 0.05 + 0.45 * splay, 0.1),
        headRot: [0.15 * (1 - dz), 0.25 * Math.sin(c.t * 6) * (1 - dz * 0.6), 0.12 * Math.sin(c.t * 5)], spineRot: [0.12, 0, 0.06 * Math.sin(c.t * 4)] });
      l.squash = sq + (reb > 0 ? 0.05 * Math.sin(((fl - land) / 14) * Math.PI) : 0);
      l.root = [0, yLand + reb, 0, 0]; return l;
    },
  };
};
/** sways, eyelids droop (face), giant yawn with arms up, then hugs (args.hug) and rises to height y1 */
export const fallAsleepRise = (frames: number, riseAt: number, y1: number, hug = true, drift: [number, number] = [0, 0]): Clip => ({
  id: NEXT_ID++, name: "fall asleep standing then float up", cat: "film", frames: () => frames, loop: false, blendIn: 8, blendOut: 8, keys: ["sway", "yawn", "close", "rise"], params: [],
  eval: (c) => {
    const ci = c.ci, f = c.f, s = stance(ci, c.P);
    const yawnK = smooth((f - 6) / 14) * (1 - smooth((f - riseAt + 14) / 12));
    const huggy: Delta = hug ? { handL: handAt(ci, "L", -0.45, -0.38, 0.55), handR: handAt(ci, "R", -0.45, -0.4, 0.55), curlL: GRIP, curlR: GRIP } : {};
    let l = applyDelta(s, { ...huggy, spineRot: [0.05, 0, 0.07 * Math.sin(c.t * 2.2)], headRot: [0.12, 0, 0.12 * Math.sin(c.t * 2.2 + 0.5)], hipOff: [0.02 * Math.sin(c.t * 2.2), 0, 0] });
    if (!hug) l = applyDelta(l, { handL: handAt(ci, "L", 0.4, 0.9, 0.1), handR: handAt(ci, "R", 0.4, 0.9, 0.1), spineRot: [-0.25, 0, 0], headRot: [-0.4, 0, 0] }, yawnK);
    else l = applyDelta(l, { spineRot: [-0.22, 0, 0], headRot: [-0.45, 0, 0] }, yawnK);
    const r = smooth((f - riseAt) / 40);
    const y = easeIn(clamp((f - riseAt) / Math.max(1, frames - riseAt))) * y1;
    l = applyDelta(l, { footL: [0, ci.leg * 0.06, -0.02], footR: [0, ci.leg * 0.1, 0.03], headRot: [0.18, 0, 0.1], tumble: [-0.18, 0, 0.05], tumbleY: ci.hipY }, r);
    l.root = [drift[0] * r, y + (r > 0 ? floatY(c.t, 0) * r : 0), drift[1] * r, 0];
    return l;
  },
});
/** seated on a seat of height seatY (feet planted forward), hands at lap holding something */
export const sitDelta = (ci: CharInfo, seatY: number): Delta => ({
  hipOff: [0, seatY - ci.hipY + 0.02, -0.05], footL: [0.02, 0, ci.leg * 0.42], footR: [-0.02, 0, ci.leg * 0.42],
  kneeL: [0, 0.2, 1], kneeR: [0, 0.2, 1], spineRot: [-0.06, 0, 0],
  handL: handAt(ci, "L", -0.3, -0.62, 0.45), handR: handAt(ci, "R", -0.3, -0.62, 0.45), curlL: GRIP, curlR: GRIP,
});
export const sit = (frames: number, seatY: number, extra?: (c: Ctx, l: Layer) => Layer): Clip => ({
  id: NEXT_ID++, name: "sit", cat: "film", frames: () => frames, loop: true, blendIn: 1, blendOut: 6, keys: ["sit"], params: [],
  eval: (c) => { const l = applyDelta(stance(c.ci, c.P), sitDelta(c.ci, seatY)); return extra ? extra(c, l) : l; },
});
/** in-place turn by angle (rad) with stepping feet */
export const turn = (frames: number, ang: number): Clip => ({
  id: NEXT_ID++, name: "turn", cat: "film", frames: () => frames, loop: false, blendIn: 4, blendOut: 4, keys: ["turn"], params: [],
  eval: (c) => {
    const u = easeIO(c.u); const l = stance(c.ci, c.P);
    const st = Math.sin(c.u * Math.PI * 3);
    l.footL = [l.footL[0], l.footL[1] + Math.max(0, st) * 0.04, l.footL[2]]; l.footR = [l.footR[0], l.footR[1] + Math.max(0, -st) * 0.04, l.footR[2]];
    l.hipOff = [0, -0.015 - Math.abs(st) * 0.01, 0];
    l.root = [0, 0, 0, ang * u]; return l;
  },
});
/** straight-line travel with a locomotion clip: returns frames needed to cover dist at that clip's speed */
export const walkFrames = (dist: number, speed: number) => Math.round((dist / speed) * 30);

export { noise };
export type { Persona };
