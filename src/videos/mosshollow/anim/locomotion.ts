// A. Locomotion (clips 1-25). Speeds scale with leg length (ci.leg / 0.6) so short characters take more, smaller steps.
import { Clip, CharInfo, Ctx, Layer, Persona, applyDelta, clamp, easeIO, easeOut, key, lerp, loco, noise, smooth, stance, LocoCfg } from "./core";
import type { V3 } from "../pose";

const k = (ci: CharInfo) => ci.leg / 0.6;
const cyc = (cad: number) => (P: Persona) => Math.round(60 / (cad * P.speed));
const L = (id: number, name: string, cad: number, cfg: (c: Ctx) => LocoCfg, extra?: (c: Ctx, l: Layer) => Layer, keys: string[] = ["contact", "down", "passing", "up"], params: (keyof Persona)[] = ["speed", "weight", "bounce", "posture", "swing"]): Clip => ({
  id, name, cat: "A. Locomotion", frames: cyc(cad), loop: true, blendIn: 6, blendOut: 6, keys, params, travel: true,
  eval: (c) => { const l = loco(c.ci, c.P, c.t, cfg(c)); return extra ? extra(c, l) : l; },
});
const hands = (l: Layer, hL: V3, hR: V3, curl?: [number, number, number, number]): Layer => ({ ...l, handL: hL, handR: hR, ...(curl ? { curlL: curl, curlR: curl } : {}) });
const hasArg = (c: Ctx, n: string, d: number) => (c.args?.[n] ?? d);

export const LOCOMOTION: Clip[] = [
  L(1, "walk", 1.9, (c) => ({ speed: 1.05 * k(c.ci) * hasArg(c, "speed", 1), cadence: 1.9, stance: 0.6, lift: 0.07, bob: 0.022, sway: 0.016, lean: 0.04, twist: 0.12, armSwing: 0.15 })),
  L(2, "proud strut", 1.6, (c) => ({ speed: 0.85 * k(c.ci), cadence: 1.6, stance: 0.58, lift: 0.1, kneeUp: 0.5, bob: 0.04, sway: 0.03, lean: -0.1, twist: 0.2, armSwing: 0.24, armOut: 0.04, toe: 0.8, headBob: 0.04 }),
    (c, l) => ({ ...l, spineRot: [l.spineRot![0] - 0.08, l.spineRot![1] * 1.4, l.spineRot![2]], headRot: [l.headRot![0] - 0.15, l.headRot![1], l.headRot![2] + 0.06] }), ["contact", "down (deep, proud)", "passing (knee lift)", "up (chin up)"]),
  L(3, "sneak", 1.2, (c) => ({ speed: 0.42 * k(c.ci), cadence: 1.2, stance: 0.62, lift: 0.11, kneeUp: 0.9, crouch: 0.08 * k(c.ci), bob: 0.02, sway: 0.03, lean: 0.28, twist: 0.06, armSwing: 0.03, toe: 0.9, heel: 0.05 }),
    (c, l) => { const s = c.ci; const ph = Math.sin(c.t * Math.PI * 1.2);
      return hands({ ...l, headRot: [l.headRot![0] - 0.2, noise(c.t * 0.8, 3) * 0.35, 0] }, [s.sx + 0.05, s.shY - 0.12 + ph * 0.03, 0.22], [-s.sx - 0.05, s.shY - 0.1 - ph * 0.03, 0.2], [0.2, 0.75, 0.8, 0.85]); },
    ["contact (toe first)", "down (deep crouch)", "passing (high knee)", "up (still crouched)"]),
  L(4, "tiptoe", 2.2, (c) => ({ speed: 0.38 * k(c.ci), cadence: 2.2, stance: 0.62, lift: 0.05, bob: 0.012, sway: 0.01, lean: 0.02, twist: 0.05, armSwing: 0.03, toe: 0.2, heel: -0.2 }),
    (c, l) => { const s = c.ci;
      return hands({ ...l, hipOff: [l.hipOff![0], l.hipOff![1] + 0.035, 0], footPitchL: 0.75, footPitchR: 0.75, toeL: -0.7, toeR: -0.7, footL: [l.footL![0], l.footL![1] + 0.045, l.footL![2]], footR: [l.footR![0], l.footR![1] + 0.045, l.footR![2]] },
        [s.sx + 0.22, s.shY - 0.2, 0.08], [-s.sx - 0.22, s.shY - 0.2, 0.08], [0.1, 0.1, 0.15, 0.2]); }, ["contact (ball of foot)", "down", "passing", "up (on toes)"]),
  L(5, "nervous shuffle", 2.6, (c) => ({ speed: 0.22 * k(c.ci), cadence: 2.6, stance: 0.66, shuffle: 0.9, bob: 0.008, sway: 0.008, lean: 0.12, twist: 0.04, armSwing: 0 }),
    (c, l) => { const s = c.ci;
      return hands({ ...l, spineRot: [0.2, l.spineRot![1], 0], headRot: [0.1, noise(c.t * 3, 5) * 0.45, noise(c.t * 2, 9) * 0.1], hipOff: [l.hipOff![0], l.hipOff![1] - 0.03, 0] },
        [s.sx * 0.15, s.shY - 0.22, 0.17], [-s.sx * 0.15, s.shY - 0.2, 0.18], [0.6, 0.7, 0.7, 0.75]); }, ["contact (flat)", "down", "passing (feet scrape)", "up"]),
  L(6, "jog", 2.6, (c) => ({ speed: 2.0 * k(c.ci), cadence: 2.6, stance: 0.44, lift: 0.1, bob: 0.035, sway: 0.012, lean: 0.12, twist: 0.1, armSwing: 0.13, armBend: 0.7, kneeUp: 0.3 })),
  L(7, "run", 3.0, (c) => ({ speed: 3.3 * k(c.ci), cadence: 3.0, stance: 0.36, lift: 0.16, bob: 0.05, sway: 0.01, lean: 0.22, twist: 0.12, armSwing: 0.2, armBend: 0.9, kneeUp: 0.7, toe: 0.8 }),
    undefined, ["contact", "down (compress)", "push-off", "flight"]),
  L(8, "sprint", 3.6, (c) => ({ speed: 5.0 * k(c.ci), cadence: 3.6, stance: 0.32, lift: 0.22, bob: 0.05, sway: 0.006, lean: 0.38, twist: 0.1, armSwing: 0.3, armBend: 1, kneeUp: 1.1, toe: 1 }),
    undefined, ["contact", "down", "push-off", "flight (stretched)"]),
  L(9, "tired drag", 1.15, (c) => ({ speed: 0.45 * k(c.ci), cadence: 1.15, stance: 0.72, lift: 0.025, bob: 0.03, sway: 0.03, lean: 0.32, twist: 0.06, armSwing: 0.05, toe: 0.1, heel: 0.05 }),
    (c, l) => ({ ...l, headRot: [0.45, l.headRot![1], 0.1 * Math.sin(c.t * 1.2)], spineRot: [0.35, l.spineRot![1], l.spineRot![2]], curlL: [0, 0.05, 0.05, 0.1], curlR: [0, 0.05, 0.05, 0.1],
      handL: [c.ci.sx + 0.02, c.ci.shY - c.ci.arm * 0.98, 0.12], handR: [-c.ci.sx - 0.02, c.ci.shY - c.ci.arm * 0.98, 0.12] }), ["contact (heavy)", "down (slump)", "passing (toe scuff)", "up (barely)"]),
  L(10, "limp", 1.4, (c) => ({ speed: 0.48 * k(c.ci), cadence: 1.4, stance: 0.62, limp: 1, lift: 0.05, bob: 0.02, sway: 0.04, lean: 0.12, twist: 0.08, armSwing: 0.08 }),
    (c, l) => ({ ...l, armOut: 0, handR: [-c.ci.sx - 0.2, c.ci.shY - c.ci.arm * 0.75, 0.0], spineRot: [l.spineRot![0], l.spineRot![1], l.spineRot![2] + 0.08 * Math.sin(c.t * 1.4 * Math.PI)] } as Layer), ["good-leg contact", "bad-leg quick contact", "dip", "recover"]),
  // 11 skip: hop on each step; root bounces, knees lift, arms swing high
  { id: 11, name: "skip", cat: "A. Locomotion", frames: cyc(2.4), loop: true, blendIn: 6, blendOut: 6, keys: ["hop L", "step", "hop R", "step"], params: ["speed", "bounce", "swing"], travel: true,
    eval: (c) => { const l = loco(c.ci, c.P, c.t, { speed: 1.5 * k(c.ci), cadence: 2.4, stance: 0.42, lift: 0.14, kneeUp: 1.2, bob: 0.01, lean: -0.04, armSwing: 0.3, armBend: 0.5, toe: 0.8 });
      const ph = (c.t * 2.4 * c.P.speed) % 1; const hop = Math.max(0, Math.sin(ph * Math.PI)) * 0.07 * c.P.bounce * k(c.ci);
      return { ...l, root: [l.root![0], hop, l.root![2], 0], footL: [l.footL![0], l.footL![1] + (ph > 0.5 ? 0 : 0), l.footL![2]], headRot: [l.headRot![0] - 0.1, l.headRot![1], 0] }; } },
  // 12 hop on one leg (right leg tucked behind)
  { id: 12, name: "hop on one leg", cat: "A. Locomotion", frames: (P) => Math.round(14 / P.speed), loop: true, blendIn: 6, blendOut: 6, keys: ["contact (squash)", "push", "airborne", "land"], params: ["speed", "bounce", "weight"], travel: true,
    eval: (c) => { const s = stance(c.ci, c.P); const T = 14 / 30 / c.P.speed; const n = Math.floor(c.t / T), ph = (c.t % T) / T;
      const air = clamp((ph - 0.3) / 0.7), h = Math.sin(air * Math.PI) * 0.12 * c.P.bounce * k(c.ci);
      const step = 0.22 * k(c.ci); const z = (n + smooth(air)) * step;
      const squash = ph < 0.3 ? 1 - 0.07 * Math.sin((ph / 0.3) * Math.PI) / c.P.weight : 1 + 0.04 * Math.sin(air * Math.PI);
      return { ...s, root: [0, h, z, 0], squash, footL: [c.ci.hx, c.ci.ankle, 0], footR: [-c.ci.hx, c.ci.ankle + 0.25 * k(c.ci), -0.22 * k(c.ci)], footPitchR: 0.6, kneeR: [-c.ci.hx, c.ci.hipY * 0.6, 1],
        hipOff: [0.03, -0.02 - (ph < 0.3 ? 0.04 * Math.sin((ph / 0.3) * Math.PI) : 0), 0], spineRot: [0.08, 0, -0.06],
        handL: [c.ci.sx + 0.3, c.ci.shY - 0.1 + h, 0.05], handR: [-c.ci.sx - 0.3, c.ci.shY - 0.05 + h, 0.05], curlL: [0, 0, 0.1, 0.1], curlR: [0, 0, 0.1, 0.1] }; } },
  L(13, "backpedal", 2.2, (c) => ({ speed: -0.85 * k(c.ci), cadence: 2.2, stance: 0.58, lift: 0.06, bob: 0.02, lean: -0.12, twist: 0.06, armSwing: 0.05, toe: 0.3, heel: 0.1 }),
    (c, l) => hands({ ...l, headRot: [0.05, 0, 0] }, [c.ci.sx + 0.08, c.ci.shY - 0.05, 0.3], [-c.ci.sx - 0.08, c.ci.shY - 0.03, 0.3], [0, 0, 0, 0]), ["contact (toe)", "down", "passing", "up (leaning back)"]),
  L(14, "sidestep", 2.0, (c) => ({ speed: 0.7 * k(c.ci), cadence: 2.0, stance: 0.6, dir: Math.PI / 2 * (c.args?.right ? -1 : 1), lift: 0.05, bob: 0.025, sway: 0.0, lean: 0.03, twist: 0.0, armSwing: 0.0, stepW: 0.04 }),
    (c, l) => hands(l, [c.ci.sx + 0.15, c.ci.shY - c.ci.arm * 0.75, 0.05], [-c.ci.sx - 0.15, c.ci.shY - c.ci.arm * 0.75, 0.05]), ["together", "step out", "weight shift", "close"]),
  // 15 crawl: hands and knees, diagonal gait, hands in character space
  { id: 15, name: "crawl", cat: "A. Locomotion", frames: (P) => Math.round(36 / P.speed), loop: true, blendIn: 8, blendOut: 8, keys: ["L hand + R knee forward", "support", "R hand + L knee forward", "support"], params: ["speed", "weight"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P); const v = 0.35 * k(ci) * c.P.speed, T = 36 / 30 / c.P.speed;
      const ph = (c.t / T) % 1; const strideL = v * T * 0.55;
      const limb = (o: number) => { const p = (ph + o) % 1; return p < 0.55 ? [0.5 - p / 0.55, 0] : [-0.5 + easeIO((p - 0.55) / 0.45), Math.sin(((p - 0.55) / 0.45) * Math.PI)]; };
      const [hl, hlh] = limb(0), [hr, hrh] = limb(0.5), [kl, klh] = limb(0.5), [kr, krh] = limb(0);
      const hipDrop = -(ci.hipY - ci.th * 0.95);
      const hz2 = (ci.shY - ci.hipY) * 0.92;
      return { ...s, root: [0, 0, v * c.t, 0], hipOff: [0, hipDrop, -0.05], hipRot: [0.75, 0, 0], spineRot: [0.72, 0, 0], headRot: [-1.1, 0, 0],
        handsRootL: 1, handsRootR: 1, handL: [ci.sx + 0.04, 0.05 + hlh * 0.06, hz2 + hl * strideL], handR: [-ci.sx - 0.04, 0.05 + hrh * 0.06, hz2 + hr * strideL],
        elbowL: [ci.sx + 0.5, ci.hipY, -0.3], elbowR: [-ci.sx - 0.5, ci.hipY, -0.3], curlL: [0.2, 0.1, 0.1, 0.1], curlR: [0.2, 0.1, 0.1, 0.1],
        footL: [ci.hx + 0.02, ci.ankle + 0.02 + klh * 0.05, -ci.th * 0.95 + kl * strideL], footR: [-ci.hx - 0.02, ci.ankle + 0.02 + krh * 0.05, -ci.th * 0.95 + kr * strideL],
        footPitchL: 1.2, footPitchR: 1.2, kneeL: [ci.hx, 0, 1], kneeR: [-ci.hx, 0, 1] } as Layer; } },
  // 16 climb ladder (ladder in front at z = +0.28, rungs every 0.28 m), root rises
  { id: 16, name: "climb ladder", cat: "A. Locomotion", frames: (P) => Math.round(40 / P.speed), loop: true, blendIn: 8, blendOut: 8, keys: ["L hand reach", "R foot step", "R hand reach", "L foot step"], params: ["speed", "weight"], travel: true,
    eval: (c) => climb(c, 0.28, 0.0) },
  // 17 climb wall: frog-like, wider reach, body close to the wall
  { id: 17, name: "climb wall", cat: "A. Locomotion", frames: (P) => Math.round(48 / P.speed), loop: true, blendIn: 8, blendOut: 8, keys: ["reach", "pull", "foot up", "push"], params: ["speed", "weight", "exag"], travel: true,
    eval: (c) => climb(c, 0.2, 0.22) },
  // 18 slide on a slippery floor: decelerating glide, arms windmill, feet stay apart
  { id: 18, name: "slide on slippery floor", cat: "A. Locomotion", frames: () => 45, loop: false, blendIn: 4, blendOut: 8, keys: ["slip", "glide (windmill)", "wobble", "stop"], params: ["exag", "weight"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P), u = c.u; const v0 = 2.2 * k(ci); const z = v0 * (c.dur * (u - u * u / 2));
      const wm = c.t * 14; const wob = Math.sin(c.t * 9) * (1 - u);
      return { ...s, root: [0, 0, z, 0], hipOff: [wob * 0.03, -0.06, 0], spineRot: [-0.25 + 0.2 * u, wob * 0.2, wob * 0.15], headRot: [-0.1, wob * 0.3, -wob * 0.2],
        footL: [ci.hx + 0.08, ci.ankle, 0.22 * k(ci)], footR: [-ci.hx - 0.06, ci.ankle, -0.12 * k(ci)], footPitchL: -0.4,
        handL: [ci.sx + 0.25 + Math.cos(wm) * 0.12, ci.shY + Math.sin(wm) * 0.25 * (1 - u * 0.7), 0.05], handR: [-ci.sx - 0.25 - Math.cos(wm + 1) * 0.12, ci.shY + Math.sin(wm + 1) * 0.25 * (1 - u * 0.7), 0.05],
        curlL: [0, 0, 0, 0], curlR: [0, 0, 0, 0], spreadL: 1, spreadR: 1 } as Layer; } },
  // 19 stumble and recover
  { id: 19, name: "stumble and recover", cat: "A. Locomotion", frames: (P) => Math.round(36 / P.speed), loop: false, blendIn: 4, blendOut: 8, keys: ["catch toe", "pitch forward (arms fly)", "catch step", "upright"], params: ["speed", "exag"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P); const v = 1.0 * k(ci); const z = v * c.t * (1 - 0.35 * c.u);
      return { ...key(s, [
        { u: 0, d: { footR: [0, 0.03, -0.15], footL: [0, 0, 0.12] } },
        { u: 0.25, d: { spineRot: [0.55, 0, 0.1], headRot: [-0.3, 0, 0], hipOff: [0, -0.05, 0.05], footL: [0, 0.04, 0.2], footR: [0, 0.02, -0.25], handL: [0.2, 0.35, 0.25], handR: [-0.2, 0.35, 0.3] }, ease: easeOut },
        { u: 0.5, d: { spineRot: [0.35, 0, -0.05], hipOff: [0, -0.07, 0], footL: [0, 0, 0.3], footR: [0, 0, -0.1], handL: [0.15, 0.25, 0.2], handR: [-0.2, 0.15, 0.15] } },
        { u: 0.75, d: { spineRot: [0.05, 0, 0], hipOff: [0, -0.02, 0], footR: [0, 0, 0.05], footL: [0, 0, 0.05] } },
        { u: 1, d: {} }], c.u, c.P.exag), root: [0, 0, z, 0] }; } },
  // 20 trip and fall (ends lying face down)
  { id: 20, name: "trip and fall", cat: "A. Locomotion", frames: (P) => Math.round(40 / P.speed), loop: false, blendIn: 4, blendOut: 10, keys: ["catch toe", "dive (arms out)", "impact (squash)", "lying"], params: ["speed", "exag", "weight"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P), u = c.u; const fall = smooth(clamp((u - 0.15) / 0.5));
      const imp = u > 0.65 ? Math.exp(-(u - 0.65) * 12) * Math.sin((u - 0.65) * 50) : 0;
      return { ...key(s, [
        { u: 0, d: {} }, { u: 0.15, d: { footR: [0, 0.05, -0.25], spineRot: [0.3, 0, 0], handL: [0.1, 0.3, 0.2], handR: [-0.1, 0.3, 0.2] } },
        { u: 0.6, d: { handL: [0.1, 0.55, 0.5], handR: [-0.1, 0.55, 0.5], headRot: [-0.6, 0, 0], footL: [0, 0.1, -0.1], footR: [0, 0.15, -0.2] } },
        { u: 1, d: { handL: [0.25, 0.5, 0.3], handR: [-0.25, 0.5, 0.3], headRot: [-0.5, 0.3, 0], footL: [0.05, 0, -0.05], footR: [-0.05, 0, -0.05] } }], u, c.P.exag),
        root: [0, 0, 0.6 * k(ci) * smooth(u), 0], tumble: [fall * 1.45, 0, 0], tumbleY: 0.02, squash: 1 - imp * 0.08 } as Layer; } },
  // 21 forward roll
  { id: 21, name: "forward roll", cat: "A. Locomotion", frames: (P) => Math.round(30 / P.speed), loop: false, blendIn: 4, blendOut: 8, keys: ["crouch", "tuck", "over (upside down)", "come up"], params: ["speed"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P), u = c.u; const r = smooth(clamp((u - 0.15) / 0.7));
      const tuck = Math.sin(clamp((u - 0.05) / 0.9) * Math.PI);
      return { ...s, root: [0, 0, 0.9 * k(ci) * smooth(u), 0], tumble: [r * Math.PI * 2, 0, 0], tumbleY: ci.hipY * 0.45,
        hipOff: [0, -ci.hipY * 0.45 * tuck, 0], spineRot: [0.9 * tuck, 0, 0], headRot: [0.6 * tuck, 0, 0],
        footL: [ci.hx, ci.ankle + 0.12 * tuck, 0.1 * tuck], footR: [-ci.hx, ci.ankle + 0.12 * tuck, 0.1 * tuck],
        handL: [ci.sx * 0.5, ci.shY - 0.3, 0.25 * tuck + 0.03], handR: [-ci.sx * 0.5, ci.shY - 0.3, 0.25 * tuck + 0.03], curlL: [0.8, 0.9, 0.9, 0.9], curlR: [0.8, 0.9, 0.9, 0.9] } as Layer; } },
  // 22 swim / paddle (body horizontal, doggy paddle + flutter kick)
  { id: 22, name: "swim/paddle", cat: "A. Locomotion", frames: (P) => Math.round(24 / P.speed), loop: true, blendIn: 8, blendOut: 8, keys: ["reach L", "pull L", "reach R", "pull R"], params: ["speed"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P), w = c.t * Math.PI * 2 * (30 / 24) * c.P.speed;
      return { ...s, root: [0, Math.sin(w * 2) * 0.01, 0.5 * k(ci) * c.t, 0], tumble: [1.35, 0, Math.sin(w) * 0.08], tumbleY: ci.hipY, headRot: [-1.1, 0, 0],
        handL: [ci.sx + 0.05, ci.shY - 0.05 + Math.sin(w) * 0.12, 0.3 + Math.cos(w) * 0.12], handR: [-ci.sx - 0.05, ci.shY - 0.05 + Math.sin(w + Math.PI) * 0.12, 0.3 + Math.cos(w + Math.PI) * 0.12],
        curlL: [0.1, 0.1, 0.1, 0.1], curlR: [0.1, 0.1, 0.1, 0.1],
        footL: [ci.hx, ci.ankle + Math.sin(w * 2) * 0.08, -0.05], footR: [-ci.hx, ci.ankle + Math.sin(w * 2 + Math.PI) * 0.08, -0.05], footPitchL: 0.9, footPitchR: 0.9 } as Layer; } },
  L(23, "heavy-load walk", 1.3, (c) => ({ speed: 0.5 * k(c.ci), cadence: 1.3, stance: 0.68, lift: 0.04, bob: 0.04, sway: 0.04, lean: -0.12, twist: 0.04, armSwing: 0, stepW: 0.04 }),
    (c, l) => hands({ ...l, hipOff: [l.hipOff![0], l.hipOff![1] - 0.04, 0], headRot: [-0.1, 0, 0.06 * Math.sin(c.t * 1.3 * Math.PI)] },
      [c.ci.sx * 0.9, c.ci.shY - 0.18, 0.3], [-c.ci.sx * 0.9, c.ci.shY - 0.18, 0.3], [0.9, 0.95, 0.95, 0.95]), ["contact (wide)", "down (deep, slow)", "passing", "up (strain)"]),
  L(24, "march in step", 2.0, (c) => ({ speed: 0.9 * k(c.ci), cadence: 2.0, stance: 0.55, lift: 0.16, kneeUp: 1.4, bob: 0.015, sway: 0.0, lean: -0.05, twist: 0.0, armSwing: 0.28, toe: 0.4, heel: 0.0, headBob: 0 }),
    (c, l) => ({ ...l, headRot: [-0.08, 0, 0], spineRot: [-0.06, 0, 0], curlL: [1, 1, 1, 1], curlR: [1, 1, 1, 1] }), ["contact (stomp)", "down", "passing (knee to hip)", "up"]),
  // 25 dash and skid stop: run then skid with overshoot
  { id: 25, name: "dash and skid stop", cat: "A. Locomotion", frames: (P) => Math.round(42 / P.speed), loop: false, blendIn: 4, blendOut: 8, keys: ["run", "plant front foot", "skid (lean back)", "overshoot", "settle"], params: ["speed", "exag", "weight"], travel: true,
    eval: (c) => { const ci = c.ci, s = stance(ci, c.P), t = c.t, ts = c.dur * 0.42;
      if (t < ts) return loco(ci, c.P, t, { speed: 3.3 * k(ci), cadence: 3.0, stance: 0.36, lift: 0.16, bob: 0.05, lean: 0.22, armSwing: 0.2, armBend: 0.9, kneeUp: 0.7 });
      const zr = 3.3 * k(ci) * c.P.speed * ts, u = clamp((t - ts) / (c.dur - ts)), skid = 1.0 * k(ci) * easeOut(u);
      const os = Math.sin(u * Math.PI * 2.2) * Math.exp(-u * 3);
      return { ...key(s, [
        { u: 0, d: { spineRot: [-0.35, 0, 0], hipOff: [0, -0.1, 0], footL: [0, 0, 0.35], footR: [0, 0, -0.2], footPitchL: -0.6, handL: [0.15, 0.4, -0.1], handR: [-0.15, 0.45, -0.1] } },
        { u: 0.55, d: { spineRot: [-0.15, 0, 0], hipOff: [0, -0.05, 0], footL: [0, 0, 0.2], footR: [0, 0, -0.05], handL: [0.15, 0.2, 0], handR: [-0.15, 0.2, 0] } },
        { u: 1, d: {} }], u, c.P.exag), root: [0, 0, zr + skid, 0], spineRot: [-0.3 * (1 - u) + os * 0.25, 0, 0] } as Layer; } },
];

/** shared climbing gait: wall/ladder at z = +gap in front, rungs spaced r; hands and feet alternate, root rises */
function climb(c: Ctx, r: number, spread: number): Layer {
  const ci = c.ci, s = stance(ci, c.P); const T = c.dur, ph = (c.t / T) % 1, n = Math.floor(c.t / T);
  const rise = 2 * r * (n + smooth(ph));
  const step = (o: number) => { const p = (ph + o) % 1; return p < 0.5 ? smooth(p / 0.5) : 1; };
  const lift = (o: number) => { const p = (ph + o) % 1; return p < 0.5 ? Math.sin((p / 0.5) * Math.PI) : 0; };
  const base = (o: number) => Math.floor((n * 2 + ((ph + o) % 1 < ph ? 1 : 0)));
  void base;
  const zw = 0.26;
  // targets relative to the rising root: hands above, feet below; each limb holds its rung (moves down in root space) then reaches up 2 rungs
  const hold = (o: number, top: number) => top + 2 * r * (step(o) - smooth(ph)) ;
  return { ...s, root: [0, rise, 0, 0], handsRootL: 1, handsRootR: 1, spineRot: [-0.05, 0, 0], headRot: [-0.35, 0, 0],
    handL: [ci.sx + spread * 0.6, hold(0, ci.shY + 0.22), zw - lift(0) * 0.08], handR: [-ci.sx - spread * 0.6, hold(0.5, ci.shY + 0.08), zw - lift(0.5) * 0.08],
    elbowL: [ci.sx + 0.6, ci.shY, -0.3], elbowR: [-ci.sx - 0.6, ci.shY, -0.3], curlL: [0.7, 0.85, 0.85, 0.85], curlR: [0.7, 0.85, 0.85, 0.85],
    footL: [ci.hx + spread, hold(0.25, ci.ankle + 0.12), zw - 0.1 - lift(0.25) * 0.1], footR: [-ci.hx - spread, hold(0.75, ci.ankle + 0.02), zw - 0.1 - lift(0.75) * 0.1],
    kneeL: [ci.hx + spread * 2, ci.hipY, 1], kneeR: [-ci.hx - spread * 2, ci.hipY, 1], hipOff: [0, -0.04, 0.06] } as Layer;
}

export const _unused = { applyDelta, lerp };
