// Mosshollow story clips (STEP 5.3 review). The Pebble library is authored for longer-limbed characters, so on the
// cast (arms 0.29-0.34 m, big heads) its walk and reach read barely different from idle. These clips are key-posed with
// the ported act() helper in arm-length units (handAt), with amplitudes chosen for the cast's proportions.
// Hand targets are chest space; x is outward from the body for either side, y up from the shoulder, z forward.
import { act, handAt } from "./act";
import { CharInfo, Clip, Delta, easeIn, easeOut, loco } from "./anim/core";
import type { V3 } from "./pose";

/** Optional follow-through overrides for secondary chains (scarf, shawl, cape, ears, tail), by clip progress u. */
export type CastClip = Clip & { sec?: (u: number, t: number) => Record<string, V3[]> };
const both = (ci: CharInfo, x: number, y: number, z: number): Delta => ({ handL: handAt(ci, "L", x, y, z), handR: handAt(ci, "R", x, y, z) });
const rise = (ci: CharInfo, k: number): Delta => ({ hipOff: [0, k * ci.leg * 0.12, 0], footPitchL: k * 0.25, footPitchR: k * 0.25 });
const crouch = (ci: CharInfo, k: number): Delta => ({ hipOff: [0, -k * ci.leg * 0.22, 0.01] });

/** Visible step cycle: big lift and hip bob, strong arm swing, forward lean (in place in the test, travels in shots). */
export const WALK: CastClip = {
  id: 501, name: "cast walk", cat: "cast", frames: () => 32, loop: true, blendIn: 8, blendOut: 8, keys: ["contact", "down", "passing", "up"], params: ["speed"], travel: true,
  eval: (c) => loco(c.ci, c.P, c.t, {
    speed: 0.62, cadence: 2.1, stance: 0.58, lift: 0.13, bob: 0.05, sway: 0.03, lean: 0.12, twist: 0.2,
    armSwing: 0.24, armBend: 0.35, armOut: 0.02, headBob: 0.06, kneeUp: 0.5, toe: 0.7, heel: 0.35,
  }),
  sec: (u) => ({ tail: [[0.25 * Math.sin(u * Math.PI * 4), 0, 0.2 * Math.sin(u * Math.PI * 2)]], ear_L: [[0.18 * Math.sin(u * Math.PI * 4 - 1), 0, 0]], ear_R: [[0.18 * Math.sin(u * Math.PI * 4 - 1.3), 0, 0]] }),
};

/** Reach forward and up: anticipation dip, rise onto the toes, the right arm fully extended, settle back. */
export const REACH = act("cast reach", 60, [
  { u: 0, d: () => ({}) },
  { u: 0.18, d: (ci) => ({ ...crouch(ci, 0.4), handR: handAt(ci, "R", 0.05, -0.2, 0.25), spineRot: [0.1, 0.1, 0] }) },
  { u: 0.45, d: (ci) => ({ ...rise(ci, 1), handR: handAt(ci, "R", 0.45, 0.8, 0.8), handL: handAt(ci, "L", 0.25, -0.1, 0.2), spineRot: [-0.12, 0.25, -0.08], headRot: [-0.45, 0.1, 0] }), ease: easeOut },
  { u: 0.72, d: (ci) => ({ ...rise(ci, 0.8), handR: handAt(ci, "R", 0.48, 0.85, 0.82), handL: handAt(ci, "L", 0.25, -0.1, 0.2), spineRot: [-0.14, 0.28, -0.08], headRot: [-0.5, 0.1, 0] }) },
  { u: 1, d: () => ({}) },
]);

/** Catch: see it fall (look up), lunge with both paws up and open, clap them together in front, absorb down, hold cupped. */
export const CATCH = act("catch", 60, [
  { u: 0, d: (ci) => ({ headRot: [-0.4, 0, 0], ...both(ci, 0.1, -0.2, 0.2) }) },
  { u: 0.25, d: (ci) => ({ ...crouch(ci, 0.5), headRot: [-0.5, 0, 0], ...both(ci, 0.2, -0.1, 0.1), spineRot: [0.15, 0, 0] }) },
  { u: 0.45, d: (ci) => ({ ...rise(ci, 0.8), headRot: [-0.55, 0, 0], ...both(ci, 0.3, 0.65, 0.85), spineRot: [-0.15, 0, 0] }), ease: easeOut },
  { u: 0.58, d: (ci) => ({ ...both(ci, -0.3, 0.1, 0.85), headRot: [0.05, 0, 0], spineRot: [0.08, 0, 0] }), ease: easeIn },
  { u: 0.72, d: (ci) => ({ ...crouch(ci, 0.35), ...both(ci, -0.35, -0.25, 0.65), headRot: [0.3, 0, 0], spineRot: [0.2, 0, 0] }) },
  { u: 1, d: (ci) => ({ ...both(ci, -0.35, -0.2, 0.6), headRot: [0.25, 0, 0.08], spineRot: [0.1, 0, 0] }) },
]);

/** Cup in scarf: paws cupped close under the chin, the body curls round them, head bows to blow a warm breath. */
export const CUP_IN_SCARF: CastClip = Object.assign(act("cup in scarf", 72, [
  { u: 0, d: (ci) => both(ci, -0.35, -0.2, 0.6) },
  { u: 0.3, d: (ci) => ({ ...both(ci, -0.42, 0.05, 0.42), headRot: [0.45, 0, 0], spineRot: [0.22, 0, 0], ...crouch(ci, 0.2) }) },
  { u: 0.55, d: (ci) => ({ ...both(ci, -0.42, 0.08, 0.4), headRot: [0.55, 0, 0.1], spineRot: [0.26, 0, 0], ...crouch(ci, 0.25) }) },
  { u: 0.75, d: (ci) => ({ ...both(ci, -0.42, 0.05, 0.42), headRot: [0.4, 0, 0.12], spineRot: [0.2, 0, 0], ...crouch(ci, 0.2) }) },
  { u: 1, d: (ci) => ({ ...both(ci, -0.42, 0.05, 0.42), headRot: [0.42, 0, 0.1], spineRot: [0.2, 0, 0], ...crouch(ci, 0.2) }) },
], { extra: (c, l) => {
  // breath: two slow chest heaves while bowed
  const b = Math.sin(c.u * Math.PI * 4) * (c.u > 0.3 ? 1 : 0);
  return { ...l, spineRot: [(l.spineRot?.[0] ?? 0) - 0.04 * b, l.spineRot?.[1] ?? 0, l.spineRot?.[2] ?? 0] };
} }), {
  // the scarf / shawl / cape swing forward round the cupped paws
  sec: (u: number): Record<string, V3[]> => { const k = Math.min(1, u / 0.3); return { scarf: [[0.5 * k, 0, -0.35 * k], [0.45 * k, 0, -0.3 * k], [0.4 * k, 0, -0.2 * k]], shawl: [[0.3 * k, 0, 0], [0.3 * k, 0, 0]], cape: [[0.3 * k, 0, 0], [0.2 * k, 0, 0]] }; },
});

/** Shrug: paws turn out and up to the sides, head tilts, chest lifts, then everything drops with a little shake. */
export const SHRUG = act("shrug", 54, [
  { u: 0, d: () => ({}) },
  { u: 0.3, d: (ci) => ({ handL: handAt(ci, "L", 0.65, -0.25, 0.45), handR: handAt(ci, "R", 0.65, -0.25, 0.45), headRot: [0.05, 0, 0.3], spineRot: [-0.1, 0, 0], hipOff: [0, 0.015, 0] }), ease: easeOut },
  { u: 0.6, d: (ci) => ({ handL: handAt(ci, "L", 0.6, -0.3, 0.42), handR: handAt(ci, "R", 0.6, -0.3, 0.42), headRot: [0.15, 0, 0.32], spineRot: [-0.08, 0, 0] }) },
  { u: 1, d: () => ({ headRot: [0.2, 0, 0.05], spineRot: [0.08, 0, 0] }) },
], { extra: (c, l) => ({ ...l, headRot: [l.headRot![0], (l.headRot![1]) + (c.u > 0.65 ? 0.18 * Math.sin((c.u - 0.65) * 40) * (1 - c.u) * 2.5 : 0), l.headRot![2]] }) });

/** Look up: the whole spine tips back, chin up, paws drift down and back. */
export const LOOK_UP = act("look up", 54, [
  { u: 0, d: () => ({}) },
  { u: 0.35, d: (ci) => ({ headRot: [-0.75, 0, 0.05], spineRot: [-0.22, 0, 0], ...both(ci, 0.1, -0.15, -0.15), hipOff: [0, 0, -0.01] }), ease: easeOut },
  { u: 1, d: (ci) => ({ headRot: [-0.7, 0.08, 0.08], spineRot: [-0.2, 0, 0], ...both(ci, 0.1, -0.15, -0.15) }) },
]);

/** Sigh: big inhale (chest up, paws rise), long exhale that slumps head, chest and hips. */
export const SIGH = act("sigh", 72, [
  { u: 0, d: () => ({}) },
  { u: 0.3, d: (ci) => ({ spineRot: [-0.15, 0, 0], headRot: [-0.25, 0, 0], ...both(ci, 0.12, 0.12, 0.1), hipOff: [0, 0.02, 0] }), ease: easeOut },
  { u: 0.75, d: (ci) => ({ spineRot: [0.3, 0, 0.05], headRot: [0.4, 0, 0.1], ...both(ci, 0.0, -0.15, 0.05), ...crouch(ci, 0.2) }), ease: easeIn },
  { u: 1, d: (ci) => ({ spineRot: [0.28, 0, 0.05], headRot: [0.38, 0, 0.1], ...both(ci, 0.0, -0.15, 0.05), ...crouch(ci, 0.18) }) },
]);

/** Pump oil can (held in the left paw): lift it up toward the lamp, squeeze three times, head watching it. */
export const PUMP_OIL_CAN = act("pump oil can", 72, [
  { u: 0, d: () => ({}) },
  { u: 0.25, d: (ci) => ({ ...rise(ci, 0.6), handL: handAt(ci, "L", 0.25, 0.6, 0.85), handR: handAt(ci, "R", -0.1, 0.35, 0.75), headRot: [-0.55, -0.1, 0], spineRot: [-0.12, -0.15, 0] }), ease: easeOut },
  { u: 0.85, d: (ci) => ({ ...rise(ci, 0.6), handL: handAt(ci, "L", 0.25, 0.6, 0.85), handR: handAt(ci, "R", -0.1, 0.35, 0.75), headRot: [-0.55, -0.1, 0], spineRot: [-0.12, -0.15, 0] }) },
  { u: 1, d: () => ({}) },
], { extra: (c, l) => {
  // three squeezes: the paws jab up and in toward the lamp
  const k = c.u > 0.3 && c.u < 0.85 ? Math.max(0, Math.sin(((c.u - 0.3) / 0.55) * Math.PI * 6)) : 0;
  const h = l.handL!, r = l.handR!;
  return { ...l, handL: [h[0], h[1] + 0.05 * k, h[2] + 0.04 * k], handR: [r[0], r[1] + 0.04 * k, r[2] + 0.03 * k], squash: 1 - 0.03 * k };
} });

/** Offer jar: both paws lift a jar up and forward overhead, on the toes, chin up; a proud little bounce. */
export const OFFER_JAR = act("offer jar", 60, [
  { u: 0, d: (ci) => both(ci, -0.3, -0.35, 0.45) },
  { u: 0.2, d: (ci) => ({ ...crouch(ci, 0.35), ...both(ci, -0.3, -0.45, 0.45), spineRot: [0.12, 0, 0] }) },
  { u: 0.5, d: (ci) => ({ ...rise(ci, 1), ...both(ci, -0.05, 0.55, 0.9), headRot: [-0.5, 0, 0], spineRot: [-0.15, 0, 0] }), ease: easeOut },
  { u: 0.75, d: (ci) => ({ ...rise(ci, 0.7), ...both(ci, -0.05, 0.5, 0.92), headRot: [-0.45, 0, 0.1], spineRot: [-0.12, 0, 0] }) },
  { u: 1, d: (ci) => ({ ...rise(ci, 0.6), ...both(ci, -0.05, 0.5, 0.92), headRot: [-0.42, 0, 0.1], spineRot: [-0.12, 0, 0] }) },
]);

/** Set down (Bramble's candle): bend at the hips and knees, the right paw lowers to the ground in front, a pause, back up. */
export const SET_DOWN = act("set down", 66, [
  { u: 0, d: (ci) => ({ handR: handAt(ci, "R", -0.1, -0.35, 0.5) }) },
  { u: 0.4, d: (ci) => ({ ...crouch(ci, 1), spineRot: [0.45, 0, 0], headRot: [0.35, 0, 0], handR: handAt(ci, "R", 0.0, -0.95, 0.8), handL: handAt(ci, "L", 0.3, -0.5, 0.25) }) },
  { u: 0.6, d: (ci) => ({ ...crouch(ci, 1), spineRot: [0.45, 0, 0], headRot: [0.35, 0, 0], handR: handAt(ci, "R", 0.05, -0.92, 0.75), handL: handAt(ci, "L", 0.3, -0.5, 0.25) }) },
  { u: 1, d: () => ({ headRot: [0.15, 0, 0] }) },
]);

export const CAST_CLIPS: CastClip[] = [WALK, REACH, CATCH, CUP_IN_SCARF, SHRUG, LOOK_UP, SIGH, PUMP_OIL_CAN, OFFER_JAR, SET_DOWN];
/** Follow-through chains per character (bone chains sec_<name>_<i>), for Perf.secChains. */
export const CAST_SEC: Record<string, Record<string, { n: number; stiff?: number; amp?: number }>> = {
  Willow: { scarf: { n: 3, stiff: 1.8, amp: 3 }, tail: { n: 3, stiff: 1.6, amp: 3 } },
  Elder_Bramble: { shawl: { n: 2, stiff: 2.0, amp: 2.5 } },
  Tansy: { tail: { n: 1, stiff: 2.4, amp: 3 }, ear_L: { n: 2, stiff: 1.8, amp: 3 }, ear_R: { n: 2, stiff: 1.9, amp: 3 }, cape: { n: 2, stiff: 1.8, amp: 3 } },
};
