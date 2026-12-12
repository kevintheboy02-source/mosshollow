// Shot-specific clips (STEP 5.4) on top of castClips.ts. Same conventions: handAt() targets in arm-length units,
// x outward, y up from the shoulder, z forward. Willow's oil can is skinned to her LEFT paw (hand_L), so can actions use L.
import { act, handAt } from "../act";
import { Clip, easeIn, easeOut, loco } from "../anim/core";
import type { CastClip } from "../castClips";

/** Dash: long strides, strong lean and arm pump (S10). */
export const RUN: CastClip = {
  id: 601, name: "cast run", cat: "cast", frames: () => 20, loop: true, blendIn: 4, blendOut: 6, keys: ["contact", "down", "passing", "up"], params: [], travel: true,
  eval: (c) => loco(c.ci, c.P, c.t, {
    speed: 1.7, cadence: 3.0, stance: 0.42, lift: 0.2, bob: 0.07, sway: 0.02, lean: 0.3, twist: 0.28,
    armSwing: 0.32, armBend: 0.75, armOut: 0.04, headBob: 0.05, kneeUp: 0.8, toe: 0.9, heel: 0.4,
  }),
  sec: (u) => ({ scarf: [[-0.45, 0, 0.1 * Math.sin(u * Math.PI * 4)], [-0.4, 0, 0.12 * Math.sin(u * Math.PI * 4 - 1)], [-0.35, 0, 0.15 * Math.sin(u * Math.PI * 4 - 2)]], tail: [[0.3, 0.2 * Math.sin(u * Math.PI * 4), 0]] }),
};

/** Walk with a purposeful stride (S05): faster than the cast walk, bigger arm swing on the free paw. */
export const STRIDE: CastClip = {
  id: 602, name: "cast stride", cat: "cast", frames: () => 26, loop: true, blendIn: 6, blendOut: 8, keys: ["contact", "down", "passing", "up"], params: [], travel: true,
  eval: (c) => loco(c.ci, c.P, c.t, {
    speed: 0.85, cadence: 2.4, stance: 0.55, lift: 0.14, bob: 0.06, sway: 0.03, lean: 0.16, twist: 0.22,
    armSwing: 0.28, armBend: 0.4, armOut: 0.02, headBob: 0.06, kneeUp: 0.55, toe: 0.75, heel: 0.35,
  }),
  sec: (u) => ({ tail: [[0.25 * Math.sin(u * Math.PI * 4), 0, 0.2 * Math.sin(u * Math.PI * 2)]], scarf: [[-0.2, 0, 0.1 * Math.sin(u * Math.PI * 4)], [-0.2, 0, 0], [-0.15, 0, 0]] }),
};

/** Pump the oil can with the LEFT paw (the can is skinned to hand_L) up at the lamp; right paw steadies it. Three squeezes. */
export const PUMP_R: Clip = act("pump oil can (R)", 72, [
  { u: 0, d: () => ({}) },
  { u: 0.2, d: (ci) => ({ hipOff: [0, ci.leg * 0.07, 0], footPitchL: 0.15, footPitchR: 0.15, handL: handAt(ci, "L", 0.25, 0.75, 0.85), handR: handAt(ci, "R", -0.15, 0.45, 0.8), headRot: [-0.5, 0.1, 0], spineRot: [-0.14, 0.12, 0] }), ease: easeOut },
  { u: 0.88, d: (ci) => ({ hipOff: [0, ci.leg * 0.07, 0], footPitchL: 0.15, footPitchR: 0.15, handL: handAt(ci, "L", 0.25, 0.75, 0.85), handR: handAt(ci, "R", -0.15, 0.45, 0.8), headRot: [-0.5, 0.1, 0], spineRot: [-0.14, 0.12, 0] }) },
  { u: 1, d: (ci) => ({ handL: handAt(ci, "L", 0.2, 0.3, 0.6), headRot: [-0.3, 0, 0] }) },
], { extra: (c, l) => {
  const k = c.u > 0.25 && c.u < 0.85 ? Math.max(0, Math.sin(((c.u - 0.25) / 0.6) * Math.PI * 6)) : 0;
  const r = l.handL!, h = l.handR!; // r = the pumping (can) paw
  return { ...l, handL: [r[0], r[1] + 0.06 * k, r[2] + 0.05 * k], handR: [h[0], h[1] + 0.03 * k, h[2]], squash: 1 - 0.04 * k };
} });

/** The can coughs: recoil back from the puff, can held out, ears and shoulders droop after (S06). */
export const RECOIL_DROOP: Clip = act("recoil and droop", 75, [
  { u: 0, d: (ci) => ({ handL: handAt(ci, "L", 0.25, 0.6, 0.85), headRot: [-0.4, 0, 0], spineRot: [-0.1, 0, 0] }) },
  { u: 0.42, d: (ci) => ({ handL: handAt(ci, "L", 0.25, 0.6, 0.85), headRot: [-0.4, 0, 0], spineRot: [-0.1, 0, 0] }) },
  { u: 0.5, d: (ci) => ({ handL: handAt(ci, "L", 0.45, 0.5, 0.9), handR: handAt(ci, "R", 0.3, 0.2, 0.3), headRot: [-0.05, 0.25, 0.15], spineRot: [-0.25, -0.15, 0], hipOff: [0, 0, -0.04] }), ease: easeOut },
  { u: 0.75, d: (ci) => ({ handL: handAt(ci, "L", 0.15, -0.3, 0.55), headRot: [0.35, 0, 0.12], spineRot: [0.22, 0, 0.04], hipOff: [0, -ci.leg * 0.06, 0] }), ease: easeIn },
  { u: 1, d: (ci) => ({ handL: handAt(ci, "L", 0.12, -0.4, 0.5), headRot: [0.4, 0, 0.12], spineRot: [0.25, 0, 0.05], hipOff: [0, -ci.leg * 0.07, 0] }) },
]);

/** Look up at the lamp, sniff (two little head jerks), then tighten the scarf with both paws (S08). */
export const SNIFF_TIGHTEN: Clip = act("sniff and tighten scarf", 60, [
  { u: 0, d: () => ({ headRot: [-0.55, 0, 0] }) },
  { u: 0.18, d: () => ({ headRot: [-0.5, 0, 0.05] }) },
  { u: 0.24, d: () => ({ headRot: [-0.62, 0, 0.05], spineRot: [-0.05, 0, 0] }) },
  { u: 0.3, d: () => ({ headRot: [-0.5, 0, 0.05] }) },
  { u: 0.36, d: () => ({ headRot: [-0.6, 0, 0.05] }) },
  { u: 0.6, d: (ci) => ({ headRot: [0.15, 0, 0.1], handL: handAt(ci, "L", -0.45, 0.42, 0.35), handR: handAt(ci, "R", -0.45, 0.42, 0.35), spineRot: [0.1, 0, 0] }), ease: easeOut },
  { u: 0.75, d: (ci) => ({ headRot: [0.22, 0, 0.1], handL: handAt(ci, "L", -0.2, 0.45, 0.35), handR: handAt(ci, "R", -0.2, 0.45, 0.35), spineRot: [0.12, 0, 0] }) },
  { u: 1, d: (ci) => ({ headRot: [0.2, 0, 0.1], handL: handAt(ci, "L", -0.35, 0.4, 0.35), handR: handAt(ci, "R", -0.35, 0.4, 0.35), spineRot: [0.1, 0, 0] }) },
]);

/** Hold cupped paws (Pip) at chest, head bowed over them: a held pose with breathing for long shots. */
export const HOLD_CUPPED: Clip = act("hold cupped", 90, [
  { u: 0, d: (ci) => ({ handL: handAt(ci, "L", -0.42, 0.05, 0.45), handR: handAt(ci, "R", -0.42, 0.05, 0.45), headRot: [0.35, 0, 0.08], spineRot: [0.12, 0, 0] }) },
  { u: 1, d: (ci) => ({ handL: handAt(ci, "L", -0.42, 0.08, 0.45), handR: handAt(ci, "R", -0.42, 0.08, 0.45), headRot: [0.3, 0, 0.1], spineRot: [0.1, 0, 0] }) },
]);

/** Open cupped paws upward to release (S16): lift and spread, chin up, on the toes. */
export const RELEASE_UP: Clip = act("release up", 60, [
  { u: 0, d: (ci) => ({ handL: handAt(ci, "L", -0.42, 0.05, 0.45), handR: handAt(ci, "R", -0.42, 0.05, 0.45), headRot: [0.3, 0, 0] }) },
  { u: 0.35, d: (ci) => ({ handL: handAt(ci, "L", 0.0, 0.7, 0.7), handR: handAt(ci, "R", 0.0, 0.7, 0.7), headRot: [-0.5, 0, 0], spineRot: [-0.12, 0, 0], hipOff: [0, ci.leg * 0.1, 0], footPitchL: 0.25, footPitchR: 0.25 }), ease: easeOut },
  { u: 0.6, d: (ci) => ({ handL: handAt(ci, "L", 0.45, 0.6, 0.5), handR: handAt(ci, "R", 0.45, 0.6, 0.5), headRot: [-0.7, 0, 0], spineRot: [-0.15, 0, 0], hipOff: [0, ci.leg * 0.05, 0] }) },
  { u: 1, d: (ci) => ({ handL: handAt(ci, "L", 0.15, -0.1, 0.4), handR: handAt(ci, "R", 0.15, -0.1, 0.4), headRot: [-0.75, 0, 0.05], spineRot: [-0.18, 0, 0] }) },
]);

/** Little happy bounce in place with paws together (supper, gifts). */
export const HAPPY_BOUNCE: Clip = act("happy bounce", 40, [
  { u: 0, d: (ci) => ({ handL: handAt(ci, "L", -0.3, 0.0, 0.4), handR: handAt(ci, "R", -0.3, 0.0, 0.4) }) },
  { u: 0.25, d: (ci) => ({ handL: handAt(ci, "L", -0.3, 0.1, 0.4), handR: handAt(ci, "R", -0.3, 0.1, 0.4), hipOff: [0, -ci.leg * 0.08, 0] }) },
  { u: 0.5, d: (ci) => ({ handL: handAt(ci, "L", -0.3, 0.2, 0.45), handR: handAt(ci, "R", -0.3, 0.2, 0.45), hipOff: [0, ci.leg * 0.12, 0], headRot: [-0.15, 0, 0.1] }), ease: easeOut },
  { u: 0.75, d: (ci) => ({ handL: handAt(ci, "L", -0.3, 0.1, 0.4), handR: handAt(ci, "R", -0.3, 0.1, 0.4), hipOff: [0, -ci.leg * 0.05, 0] }) },
  { u: 1, d: (ci) => ({ handL: handAt(ci, "L", -0.3, 0.0, 0.4), handR: handAt(ci, "R", -0.3, 0.0, 0.4) }) },
]);

/** Look up, long sigh, then turn the door lantern down with the right paw (S03, Bramble). */
export const SIGH_LANTERN: Clip = act("sigh and dim lantern", 75, [
  { u: 0, d: () => ({ headRot: [-0.5, 0, 0] }) },
  { u: 0.2, d: (ci) => ({ headRot: [-0.55, 0, 0], spineRot: [-0.15, 0, 0], hipOff: [0, ci.leg * 0.03, 0] }), ease: easeOut },
  { u: 0.5, d: (ci) => ({ headRot: [0.35, 0, 0.1], spineRot: [0.28, 0, 0.04], hipOff: [0, -ci.leg * 0.06, 0] }), ease: easeIn },
  { u: 0.68, d: (ci) => ({ headRot: [-0.3, 0.14, 0], spineRot: [0.05, 0.36, 0], handR: handAt(ci, "R", 0.15, 0.95, 0.35) }), ease: easeOut },
  { u: 0.8, d: (ci) => ({ headRot: [-0.3, 0.14, 0], spineRot: [0.05, 0.36, 0], handR: handAt(ci, "R", 0.18, 0.92, 0.35) }) },
  { u: 1, d: (ci) => ({ headRot: [0.3, 0.1, 0.08], spineRot: [0.2, 0.05, 0], hipOff: [0, -ci.leg * 0.05, 0] }) },
]);
