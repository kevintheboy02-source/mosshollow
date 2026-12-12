// Mosshollow animation core (copied from src/videos/pebble/anim; only charInfo() changed).
//  * Layer: a partial body pose in CHARACTER space with root motion (root = [x, y, z, yaw] relative to the clip's anchor;
//    +z = forward). All fields blend linearly with weights.
//  * Clip: parameterised, reusable on every rigged character (rest measurements come from CharInfo), personality from Persona.
//  * key(): key-pose interpolation with easing + overshoot settle; loco(): locomotion with planted feet
//    (stride = speed * stanceFraction / cycleRate, so feet never slide during contact).
//  * Perf (mixer): a per-character timeline of clip instances, crossfaded over blendIn/blendOut, root motion chained
//    (each instance's anchor = the blended root where the previous one ended); additive idle layer; secondary follow-through.
import type { BodyPose, Curl, V3 } from "../pose";

export type Persona = {
  speed: number;   // tempo multiplier (cadence, reaction speed)
  weight: number;  // heavier: deeper down pose, longer contact, slower settle
  bounce: number;  // vertical bounce
  posture: number; // -1 slumped .. +1 proud (chest up, head up)
  swing: number;   // arm swing amount
  exag: number;    // overall exaggeration of key poses
};
export const PERSONA0: Persona = { speed: 1, weight: 1, bounce: 1, posture: 0, swing: 1, exag: 1 };

export type CharInfo = {
  H: number; hipY: number; sx: number; shY: number; hx: number; ankle: number; ua: number; fa: number; th: number; sh: number;
  arm: number; leg: number; headY: number;
};
/** Mosshollow: rest measurements are read from the cast skeleton by CastBody (../pose.ts). */
export const charInfo = (c: { info: CharInfo }): CharInfo => c.info;

export type Layer = {
  root?: [number, number, number, number];
  hipOff?: V3; hipRot?: V3; spineRot?: V3; headRot?: V3; squash?: number;
  handL?: V3; handR?: V3; elbowL?: V3; elbowR?: V3; handDirL?: V3; handDirR?: V3; thumbL?: V3; thumbR?: V3;
  curlL?: Curl; curlR?: Curl; spreadL?: number; spreadR?: number;
  footL?: V3; footR?: V3; kneeL?: V3; kneeR?: V3;
  footPitchL?: number; footPitchR?: number; footYawL?: number; footYawR?: number; toeL?: number; toeR?: number;
  breathe?: number;
  /** whole-body tumble (rad) about tumbleY; hands in character space flags (0/1 so they blend) */
  tumble?: V3; tumbleY?: number; handsRootL?: number; handsRootR?: number;
};
type Key = keyof Layer;
const VEC_KEYS: Key[] = ["tumble", "hipOff", "hipRot", "spineRot", "headRot", "handL", "handR", "elbowL", "elbowR", "handDirL", "handDirR", "thumbL", "thumbR", "footL", "footR", "kneeL", "kneeR"];
const NUM_KEYS: Key[] = ["tumbleY", "handsRootL", "handsRootR", "squash", "spreadL", "spreadR", "footPitchL", "footPitchR", "footYawL", "footYawR", "toeL", "toeR", "breathe"];
const ARR4_KEYS: Key[] = ["root", "curlL", "curlR"];
const ALL_KEYS = [...VEC_KEYS, ...NUM_KEYS, ...ARR4_KEYS];

export type Ctx = { ci: CharInfo; P: Persona; t: number; f: number; dur: number; u: number; args: any };
export type Clip = {
  id: number; name: string; cat: string;
  /** length in frames (one-shots) or one cycle (loops) */
  frames: (P: Persona, args: any) => number;
  loop: boolean; blendIn: number; blendOut: number; keys: string[];
  /** personality parameters this clip reads */
  params: (keyof Persona)[];
  eval: (c: Ctx) => Layer;
  /** extra info: travels (root motion) */
  travel?: boolean;
  /** pair clips: role a/b */
  pair?: boolean;
};

// ---------------------------------------------------------------- math
export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smooth = (t: number) => { t = clamp(t); return t * t * (3 - 2 * t); };
export const easeIn = (t: number) => clamp(t) ** 2;
export const easeOut = (t: number) => 1 - (1 - clamp(t)) ** 2;
export const easeIO = (t: number) => { t = clamp(t); return t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2; };
/** overshoot then settle (spring-ish), for arrivals */
export const overshoot = (t: number, amt = 0.12) => { t = clamp(t); return 1 + Math.sin(t * Math.PI * 1.5) * (1 - t) * amt * 2.2 - (1 - easeOut(t)) * 1; };
export const backOut = (t: number, s = 1.7) => { t = clamp(t) - 1; return t * t * ((s + 1) * t + s) + 1; };
export const v3 = (a: V3, b: V3, t: number): V3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
export const add3 = (a: V3, b: V3, k = 1): V3 => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
export const hash = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
/** smooth value noise in [-1, 1] */
export const noise = (t: number, seed = 0) => {
  const i = Math.floor(t), fr = t - i, a = hash(i + seed * 101) * 2 - 1, b = hash(i + 1 + seed * 101) * 2 - 1;
  return lerp(a, b, smooth(fr));
};

// ---------------------------------------------------------------- stance
/** neutral standing layer for a character (absolute character-space targets) */
export const stance = (ci: CharInfo, P: Persona = PERSONA0): Required<Pick<Layer, "root" | "hipOff" | "hipRot" | "spineRot" | "headRot" | "handL" | "handR" | "elbowL" | "elbowR" | "footL" | "footR" | "kneeL" | "kneeR" | "curlL" | "curlR">> & Layer => ({
  root: [0, 0, 0, 0], hipOff: [0, -0.008, 0], hipRot: [0, 0, 0], spineRot: [-0.06 * P.posture, 0, 0], headRot: [-0.05 * P.posture, 0, 0],
  handL: [ci.sx + 0.06, ci.shY - ci.arm * 0.92, 0.03], handR: [-ci.sx - 0.06, ci.shY - ci.arm * 0.92, 0.03],
  elbowL: [ci.sx + 0.5, ci.shY - 0.25, -0.4], elbowR: [-ci.sx - 0.5, ci.shY - 0.25, -0.4],
  footL: [ci.hx + 0.012, ci.ankle, 0], footR: [-ci.hx - 0.012, ci.ankle, 0],
  kneeL: [ci.hx + 0.05, ci.hipY * 0.6, 0.9], kneeR: [-ci.hx - 0.05, ci.hipY * 0.6, 0.9],
  curlL: [0.25, 0.3, 0.35, 0.4], curlR: [0.25, 0.3, 0.35, 0.4],
});

/** deltas (offsets) added to stance: authoring key poses as offsets keeps clips character-independent */
export type Delta = Layer;
export const applyDelta = (base: Layer, d: Delta, k = 1): Layer => {
  const o: any = { ...base };
  for (const key of ALL_KEYS) {
    const dv = (d as any)[key];
    if (dv === undefined) continue;
    const bv = (base as any)[key];
    if (Array.isArray(dv)) o[key] = (bv ?? dv.map(() => 0)).map((x: number, i: number) => x + dv[i] * k);
    else o[key] = (bv ?? (key === "squash" ? 1 : 0)) + dv * k;
  }
  // curls are absolute targets, not offsets
  if (d.curlL) o.curlL = d.curlL; if (d.curlR) o.curlR = d.curlR;
  return o;
};

/** blend layers: weighted average of every present key */
export const blend = (items: { l: Layer; w: number }[]): Layer => {
  const o: any = {};
  for (const key of ALL_KEYS) {
    let tw = 0, acc: any = null;
    for (const { l, w } of items) {
      const v = (l as any)[key];
      if (v === undefined || w <= 0) continue;
      if (Array.isArray(v)) { acc = acc ?? v.map(() => 0); v.forEach((x: number, i: number) => (acc[i] += x * w)); }
      else acc = (acc ?? 0) + v * w;
      tw += w;
    }
    if (tw > 0) o[key] = Array.isArray(acc) ? acc.map((x: number) => x / tw) : acc / tw;
  }
  return o;
};

/** key-pose interpolation over normalised time u (0..1). keys: [{u, d (delta from stance), ease?}] */
export type KeyPose = { u: number; d: Delta; ease?: (t: number) => number };
export const key = (base: Layer, keys: KeyPose[], u: number, exag = 1): Layer => {
  let i = 0;
  while (i < keys.length - 1 && u > keys[i + 1].u) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)];
  const t = a === b ? 0 : (u - a.u) / Math.max(1e-6, b.u - a.u);
  const e = (b.ease ?? easeIO)(clamp(t));
  const da = applyDelta({}, a.d, exag), db = applyDelta({}, b.d, exag);
  // interpolate deltas (missing keys = 0)
  const d: any = {};
  for (const kk of ALL_KEYS) {
    const va = (da as any)[kk], vb = (db as any)[kk];
    if (va === undefined && vb === undefined) continue;
    if (kk === "curlL" || kk === "curlR") { const c0 = va ?? (base as any)[kk], c1 = vb ?? (base as any)[kk]; d[kk] = c0.map((x: number, ii: number) => lerp(x, c1[ii], e)); continue; }
    const z = Array.isArray(va ?? vb) ? (va ?? vb).map(() => 0) : 0;
    const A = va ?? z, B = vb ?? z;
    d[kk] = Array.isArray(A) ? A.map((x: number, ii: number) => lerp(x, B[ii], e)) : lerp(A, B, e);
  }
  const curls = { curlL: d.curlL, curlR: d.curlR }; delete d.curlL; delete d.curlR;
  const o = applyDelta(base, d);
  if (curls.curlL) o.curlL = curls.curlL; if (curls.curlR) o.curlR = curls.curlR;
  return o;
};

// ---------------------------------------------------------------- locomotion
export type LocoCfg = {
  speed: number;         // m/s forward (negative = backwards, use dir for sideways)
  cadence: number;       // steps per second
  stance?: number;       // fraction of the cycle a foot is planted (walk 0.6, run 0.38)
  lift?: number;         // swing foot lift (m)
  bob?: number;          // hip drop on the down pose (m)
  sway?: number;         // hip side sway (m)
  lean?: number;         // forward lean (rad)
  twist?: number;        // pelvis yaw (rad), shoulders counter-rotate
  armSwing?: number;     // hand fore/aft (m)
  armBend?: number;      // 0 straight .. 1 pumping
  armOut?: number;       // hands away from body (m)
  headBob?: number;      // head pitch nod
  crouch?: number;       // lower hips (m)
  stepW?: number;        // extra foot spacing (m)
  dir?: number;          // travel direction relative to facing (rad; pi/2 = to own left)
  toe?: number;          // toe-off strength
  heel?: number;         // heel strike toe-up
  kneeUp?: number;       // extra knee lift on passing (m)
  phase?: number;        // start phase
  drag?: number;         // arm drag (cycles)
  limp?: number;         // 0..1 right leg short contact + dip
  shuffle?: number;      // 0..1 tiny steps, feet barely leave the floor
};
export const loco = (ci: CharInfo, P: Persona, t: number, cfg: LocoCfg, base: Layer = stance(ci, P)): Layer => {
  const c = cfg.cadence * P.speed / 2;            // cycles per second (one cycle = left + right step)
  const sf = cfg.stance ?? 0.6;
  const sp = cfg.speed * P.speed;
  const L = Math.abs(sp) * sf / c;                 // stride: planted feet move exactly at -speed in char space
  const dir = cfg.dir ?? 0, dx = Math.sin(dir), dz = Math.cos(dir);
  const ph0 = cfg.phase ?? 0;
  const lift = (cfg.lift ?? 0.08) * (1 - 0.8 * (cfg.shuffle ?? 0)) * (ci.leg / 0.6);
  const o: any = { ...base };
  const feet: [V3, V3] = [[0, 0, 0], [0, 0, 0]];
  const pitch = [0, 0], toe = [0, 0];
  for (let i = 0; i < 2; i++) {
    const phi = (((t * c + ph0 + i * 0.5) % 1) + 1) % 1;
    const sfi = i === 1 && cfg.limp ? sf * (1 - 0.35 * cfg.limp) : sf;
    let s: number, y = 0;
    if (phi < sfi) { s = 0.5 - phi / sfi; }        // planted: +L/2 -> -L/2
    else {
      const w = (phi - sfi) / (1 - sfi);
      s = -0.5 + easeIO(w);
      y = Math.sin(Math.PI * w) * lift * (1 + (cfg.kneeUp ?? 0));
      pitch[i] = (w < 0.35 ? (cfg.toe ?? 0.5) * (1 - w / 0.35) : 0) - (w > 0.7 ? (cfg.heel ?? 0.25) * (w - 0.7) / 0.3 : 0);
      toe[i] = w < 0.3 ? -0.4 * (cfg.toe ?? 0.5) : 0;
    }
    // heel-to-toe roll at the start of contact and toe-off at the end
    if (phi < sfi) {
      const q = phi / sfi;
      pitch[i] = q < 0.12 ? -(cfg.heel ?? 0.25) * (1 - q / 0.12) : q > 0.8 ? (cfg.toe ?? 0.5) * 0.6 * (q - 0.8) / 0.2 : 0;
      toe[i] = q > 0.8 ? -0.6 * (cfg.toe ?? 0.5) * (q - 0.8) / 0.2 : 0;
    }
    const sgn = i === 0 ? 1 : -1;
    const fx = sgn * (ci.hx + 0.012 + (cfg.stepW ?? 0)) + dx * s * L * Math.sign(sp || 1);
    const fz = dz * s * L * Math.sign(sp || 1);
    feet[i] = [fx, ci.ankle + y + Math.max(0, pitch[i]) * 0.04, fz];
  }
  o.footL = feet[0]; o.footR = feet[1];
  o.footPitchL = pitch[0]; o.footPitchR = pitch[1]; o.toeL = toe[0]; o.toeR = toe[1];
  const phiL = ((t * c + ph0) % 1 + 1) % 1;
  // hips: down pose just after each contact, up pose at passing
  const bob = (cfg.bob ?? 0.025) * P.bounce * (0.7 + 0.3 * P.weight);
  const crouch = cfg.crouch ?? 0;
  const limpDip = cfg.limp ? -0.03 * cfg.limp * Math.max(0, Math.sin(2 * Math.PI * (phiL - 0.5))) : 0;
  o.hipOff = [Math.sin(2 * Math.PI * phiL) * (cfg.sway ?? 0.018), -0.015 - crouch - bob * 0.5 * (1 + Math.cos(4 * Math.PI * (phiL - 0.1))) + limpDip, 0];
  const tw = cfg.twist ?? 0.12;
  o.hipRot = [0, Math.sin(2 * Math.PI * phiL) * tw, Math.sin(2 * Math.PI * phiL) * 0.03];
  o.spineRot = [(cfg.lean ?? 0.05) - 0.06 * P.posture, -Math.sin(2 * Math.PI * phiL) * tw * 1.5, -Math.sin(2 * Math.PI * phiL) * 0.04];
  o.headRot = [(base.headRot?.[0] ?? 0) - (cfg.lean ?? 0.05) * 0.6 + Math.cos(4 * Math.PI * phiL) * (cfg.headBob ?? 0.02), Math.sin(2 * Math.PI * phiL) * tw * 0.4, 0];
  // arms swing opposite to the legs, dragged a little behind
  const drag = cfg.drag ?? 0.06;
  const aw = (cfg.armSwing ?? 0.16) * P.swing, bend = cfg.armBend ?? 0.2;
  for (const [side, sgn, off] of [["L", 1, 0.5], ["R", -1, 0]] as const) {
    const a = Math.sin(2 * Math.PI * (phiL + off - drag + 0.25));
    const up = bend * ci.arm * 0.45;
    const h: V3 = [sgn * (ci.sx + 0.07 + (cfg.armOut ?? 0) + bend * 0.02), ci.shY - ci.arm * 0.92 + up + Math.max(0, a) * aw * (0.25 + bend * 0.6), 0.03 + a * aw + bend * 0.12];
    o["hand" + side] = h;
    o["elbow" + side] = [sgn * (ci.sx + 0.4), ci.shY - 0.3, -0.6];
    o["curl" + side] = bend > 0.5 ? [0.9, 0.9, 0.95, 1] : [0.3, 0.35, 0.4, 0.45];
  }
  // knee poles follow travel direction
  o.kneeL = [ci.hx + dx * 0.9, ci.hipY * 0.6, dz * 0.9]; o.kneeR = [-ci.hx + dx * 0.9, ci.hipY * 0.6, dz * 0.9];
  o.root = [dx * sp * t, 0, dz * sp * t, 0];
  return o;
};

// ---------------------------------------------------------------- performance (mixer)
export type Inst = { clip: Clip; f0: number; f1: number; args: any; P: Persona; anchor: [number, number, number]; weight: number; speedMul: number };
export type LookKey = { f: number; target?: V3; yaw?: number; pitch?: number };
export type Additive = { f0: number; f1: number; d: Delta; ease?: number };

const rotY = (x: number, z: number, a: number): [number, number] => [x * Math.cos(a) + z * Math.sin(a), -x * Math.sin(a) + z * Math.cos(a)];

export class Perf {
  insts: Inst[] = [];
  looks: LookKey[] = [];
  adds: Additive[] = [];
  cursor = 0;
  anchor: [number, number, number];
  idle = 1;
  seed: number;
  constructor(public ci: CharInfo, public P: Persona, start: { x: number; z: number; yaw: number }, seed = 1) {
    this.anchor = [start.x, start.z, start.yaw]; this.seed = seed;
  }
  /** append a clip at the cursor; its anchor is where the previous clip's root ended */
  play(clip: Clip, o: { frames?: number; args?: any; at?: number; P?: Partial<Persona>; speed?: number } = {}) {
    if (o.at !== undefined) this.cursor = o.at;
    const P = { ...this.P, ...(o.P ?? {}) };
    const args = o.args ?? {};
    const n = o.frames ?? Math.round(clip.frames(P, args) / (o.speed ?? 1));
    const prev = this.insts[this.insts.length - 1];
    if (prev) this.anchor = this.rootOf(prev, this.cursor);
    const inst: Inst = { clip, f0: this.cursor, f1: this.cursor + n, args, P, anchor: [...this.anchor], weight: 1, speedMul: o.speed ?? 1 };
    this.insts.push(inst);
    this.cursor += n;
    return this;
  }
  /** teleport anchor (between shots) */
  place(x: number, z: number, yaw: number, at?: number) { this.anchor = [x, z, yaw]; if (at !== undefined) this.cursor = at; return this; }
  look(f: number, target: V3 | null, yawPitch?: [number, number]) { this.looks.push({ f, target: target ?? undefined, yaw: yawPitch?.[0], pitch: yawPitch?.[1] }); this.looks.sort((a, b) => a.f - b.f); return this; }
  add(f0: number, f1: number, d: Delta, ease = 6) { this.adds.push({ f0, f1, d, ease }); return this; }

  private ctxOf(inst: Inst, f: number): Ctx {
    const n = inst.f1 - inst.f0;
    let lf = (f - inst.f0) * inst.speedMul;
    const span = n * inst.speedMul;
    if (!inst.clip.loop) lf = clamp(lf, 0, span);
    return { ci: this.ci, P: inst.P, t: lf / 30, f: lf, dur: span / 30, u: span > 0 ? clamp(lf / span) : 1, args: inst.args };
  }
  private evalInst(inst: Inst, f: number) { return inst.clip.eval(this.ctxOf(inst, f)); }
  /** world root (x, z, yaw) of an instance at frame f */
  rootOf(inst: Inst, f: number): [number, number, number] {
    const l = this.evalInst(inst, f), r = l.root ?? [0, 0, 0, 0];
    const [wx, wz] = rotY(r[0], r[2], inst.anchor[2]);
    return [inst.anchor[0] + wx, inst.anchor[1] + wz, inst.anchor[2] + r[3]];
  }
  weightOf(inst: Inst, f: number) {
    const bi = Math.max(1, inst.clip.blendIn), bo = Math.max(1, inst.clip.blendOut);
    const next = this.insts[this.insts.indexOf(inst) + 1];
    const win = inst === this.insts[0] ? 1 : smooth((f - inst.f0 + 1) / bi);
    // fade out while the next clip fades in (or after the end if nothing follows: hold)
    const wout = next ? 1 - smooth((f - next.f0 + 1) / Math.max(1, next.clip.blendIn)) : 1;
    void bo;
    return f < inst.f0 ? 0 : clamp(win) * clamp(wout);
  }
  /** blended layer + world root at frame f */
  evalLayer(f: number): { l: Layer; root: [number, number, number]; y: number } {
    const items: { l: Layer; w: number; inst: Inst }[] = [];
    for (const inst of this.insts) {
      const w = this.weightOf(inst, f);
      if (w > 1e-4) items.push({ l: this.evalInst(inst, f), w, inst });
    }
    if (!items.length) { const s = stance(this.ci, this.P); return { l: s, root: this.anchor, y: 0 }; }
    const l = blend(items.map((x) => ({ l: x.l, w: x.w })));
    let tw = 0, rx = 0, rz = 0, ry = 0, y = 0;
    for (const it of items) {
      const r = it.l.root ?? [0, 0, 0, 0];
      const [wx, wz] = rotY(r[0], r[2], it.inst.anchor[2]);
      rx += (it.inst.anchor[0] + wx) * it.w; rz += (it.inst.anchor[1] + wz) * it.w; ry += (it.inst.anchor[2] + r[3]) * it.w; y += r[1] * it.w; tw += it.w;
    }
    return { l, root: [rx / tw, rz / tw, ry / tw], y: y / tw };
  }
  /** final BodyPose at frame f (with idle, additive layers, look-at and secondary motion) */
  pose(f: number): BodyPose {
    const { l, root, y } = this.evalLayer(f);
    const o: any = { ...stance(this.ci, this.P), ...l };
    // idle layer: breathing, weight shifts, micro head motion (always on, scaled down while moving)
    const t = f / 30, s = this.seed;
    const moving = Math.min(1, Math.hypot(...this.rootVel(f)) / 0.6);
    const idle = this.idle * (1 - 0.7 * moving);
    const br = Math.sin((2 * Math.PI * t) / (3.4 + 0.4 * hash(s)));
    o.breathe = (o.breathe ?? 0) + (0.5 + 0.5 * br) * idle;
    o.spineRot = add3(o.spineRot, [br * 0.012 * idle, noise(t * 0.35, s) * 0.03 * idle, noise(t * 0.3, s + 3) * 0.015 * idle]);
    o.hipOff = add3(o.hipOff, [noise(t * 0.28, s + 7) * 0.012 * idle, 0, 0]);
    o.headRot = add3(o.headRot, [noise(t * 0.5, s + 11) * 0.03 * idle, noise(t * 0.4, s + 13) * 0.05 * idle, noise(t * 0.33, s + 17) * 0.03 * idle]);
    o.handL = add3(o.handL, [0, br * 0.006 * idle, 0]); o.handR = add3(o.handR, [0, br * 0.006 * idle, 0]);
    // additive layers
    for (const a of this.adds) {
      if (f < a.f0 - (a.ease ?? 6) || f > a.f1 + (a.ease ?? 6)) continue;
      const e = a.ease ?? 6;
      const w = Math.min(smooth((f - a.f0 + e) / Math.max(1, e)), 1 - smooth((f - a.f1) / Math.max(1, e)));
      const r = applyDelta(o, a.d, w); Object.assign(o, r);
      if (a.d.curlL) o.curlL = o.curlL.map((x: number, i: number) => lerp(x, a.d.curlL![i], w));
      if (a.d.curlR) o.curlR = o.curlR.map((x: number, i: number) => lerp(x, a.d.curlR![i], w));
    }
    // look-at: head turns toward target 3 frames after the eyes (gazeOf() leads)
    const lk = this.lookAt(f - 3, root, o);
    if (lk) o.headRot = add3(o.headRot, [lk[1], lk[0], 0]);
    o.pos = [root[0], y, root[1]]; o.facing = root[2];
    o.handsRootL = (o.handsRootL ?? 0) > 0.5; o.handsRootR = (o.handsRootR ?? 0) > 0.5;
    o.sec = this.secondary(f);
    o.morph = { breathe: clamp(o.breathe ?? 0) };
    return o as BodyPose;
  }
  rootVel(f: number): [number, number] {
    const a = this.evalLayer(f - 1).root, b = this.evalLayer(f).root;
    return [(b[0] - a[0]) * 30, (b[1] - a[1]) * 30];
  }
  /** head yaw/pitch offset toward the active look target, eased over 8 frames between keys */
  lookAt(f: number, root: [number, number, number], o: any): [number, number] | null {
    if (!this.looks.length) return null;
    const val = (k: LookKey): [number, number] => {
      if (k.target) {
        const dx = k.target[0] - root[0], dz = k.target[2] - root[1];
        const [lx, lz] = rotY(dx, dz, -root[2]);
        let yaw = Math.atan2(lx, lz); yaw = clamp(yaw, -1.2, 1.2);
        const pitch = clamp(-Math.atan2(k.target[1] - this.ci.headY, Math.hypot(lx, lz)), -0.6, 0.6);
        return [yaw, pitch];
      }
      return [k.yaw ?? 0, k.pitch ?? 0];
    };
    let i = -1;
    for (let k = 0; k < this.looks.length; k++) if (this.looks[k].f <= f) i = k;
    if (i < 0) return null;
    const cur = val(this.looks[i]);
    const prev = i > 0 ? val(this.looks[i - 1]) : [0, 0];
    const e = smooth((f - this.looks[i].f) / 8);
    void o;
    return [lerp(prev[0], cur[0], e), lerp(prev[1], cur[1], e)];
  }
  /** eye gaze leads the head: the look direction 3 frames ahead, minus what the head already turned */
  gazeOf(f: number): [number, number] {
    const r = this.evalLayer(f).root;
    const ahead = this.lookAt(f, r, null), now = this.lookAt(f - 3, r, null);
    if (!ahead) return [0, 0];
    const d = [ahead[0] - (now?.[0] ?? 0), ahead[1] - (now?.[1] ?? 0)];
    return [clamp(d[0] * 2.2, -1, 1), clamp(-d[1] * 2.2, -1, 1)];
  }
  /** follow-through for secondary chains: damped spring driven by the root/hip acceleration (sampled, deterministic) */
  secChains: Record<string, { n: number; stiff?: number; amp?: number }> = {};
  secondary(f: number): Record<string, V3[]> {
    const out: Record<string, V3[]> = {};
    if (!Object.keys(this.secChains).length) return out;
    // anchor point velocity history (character-local) from the blended root + hip offsets
    const N = 16;
    const hist: [number, number, number][] = [];
    for (let k = N + 1; k >= 0; k--) {
      const e = this.evalLayer(f - k), h = e.l.hipOff ?? [0, 0, 0];
      const [lx, lz] = rotY(e.root[0], e.root[1], -e.root[2]);
      hist.push([lx + h[0], e.y + h[1], lz + h[2]]);
    }
    for (const [name, cfg] of Object.entries(this.secChains)) {
      // impulse response of a damped spring to acceleration
      const w = 2 * Math.PI * (cfg.stiff ?? 2.2), z = 0.35;
      let ax = 0, az = 0;
      for (let k = 1; k < hist.length - 1; k++) {
        const acc = [(hist[k + 1][0] - 2 * hist[k][0] + hist[k - 1][0]) * 900, (hist[k + 1][1] - 2 * hist[k][1] + hist[k - 1][1]) * 900, (hist[k + 1][2] - 2 * hist[k][2] + hist[k - 1][2]) * 900];
        const age = (hist.length - 2 - k) / 30;
        const hres = Math.exp(-z * w * age) * Math.sin(w * age) / w;
        ax += acc[2] * hres / 30; az += acc[0] * hres / 30 + acc[1] * hres / 60;
      }
      const amp = cfg.amp ?? 1;
      out[name] = Array.from({ length: cfg.n }, (_, i) => [clamp(-ax * amp * (0.6 + i * 0.3), -0.9, 0.9), 0, clamp(az * amp * (0.6 + i * 0.3), -0.9, 0.9)] as V3);
    }
    return out;
  }
}
