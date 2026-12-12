// The 20 shots of "The Last Lantern of Mosshollow" (SHOTLIST.md), timed by shots/timing.ts.
// Each shot: light state (time 0 dusk .. 1 night), camera path, actor plans and per-frame story state.
// All values are pure functions of the local frame lf (deterministic).
import * as THREE from "three";
import { clip } from "../anim/library";
import { CATCH, CUP_IN_SCARF, LOOK_UP, OFFER_JAR, REACH, SET_DOWN, SHRUG, WALK } from "../castClips";
import type { V3 } from "../pose";
import { HAPPY_BOUNCE, HOLD_CUPPED, PUMP_R, RECOIL_DROOP, RELEASE_UP, RUN, SIGH_LANTERN, SNIFF_TIGHTEN, STRIDE } from "./clips";
import type { CamKey, ShotDef, StageCtx } from "./stage";
import { EVENTS, SHOT_TIMING } from "./timing";

const cl = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (a: number, b: number, x: number) => { const t = cl((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const lv = (a: V3, b: V3, t: number): V3 => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const f0 = (id: string) => SHOT_TIMING.find((s) => s.id === id)!.f0;
/** event frame -> local frame of a shot */
const at = (id: string, ev: number) => ev - f0(id);
/** camera move between two keys over [a, b] local frames (eased) */
const move = (A: CamKey, B: CamKey, a: number, b: number) => (lf: number): CamKey => {
  const t = sm(a, b, lf);
  return { pos: lv(A.pos, B.pos, t), target: lv(A.target, B.target, t), fov: lerp(A.fov, B.fov, t), bokeh: lerp(A.bokeh ?? 1.5, B.bokeh ?? 1.5, t), focus: A.focus !== undefined && B.focus !== undefined ? lerp(A.focus, B.focus, t) : undefined, roll: lerp(A.roll ?? 0, B.roll ?? 0, t) };
};
const yawTo = (from: [number, number], to: [number, number]) => Math.atan2(to[0] - from[0], to[1] - from[1]);
const v = (p: V3) => new THREE.Vector3(...p);
/** camera on a sphere around a target: az = direction from target to camera (like a yaw), elev up, dist metres */
const orbit = (target: V3, dist: number, az: number, elev: number, fov: number, bokeh = 1.8, roll = 0): CamKey => ({
  pos: [target[0] + Math.sin(az) * Math.cos(elev) * dist, target[1] + Math.sin(elev) * dist, target[2] + Math.cos(az) * Math.cos(elev) * dist],
  target, fov, bokeh, roll,
});
const orbitMove = (A: () => CamKey, B: () => CamKey, a: number, b: number) => (lf: number) => move(A(), B(), a, b)(lf);
/** point at height dy above the set surface at (x, z) */
const on = (S: StageCtx, x: number, z: number, dy: number): V3 => [x, S.groundAt(x, z) + dy, z];

// ---- set positions (three.js world)
const LAMP: V3 = [12.8, 10.3, -3.0];          // big lamp centre (shade 9.1-11.5 m, radius ~1.07)
const PIP_IN_LAMP: V3 = [12.8, 10.15, -2.55];
const DECK_Y = 8.5;                            // Lantern Tower top deck
const TB: [number, number] = [12.95, 1.7];     // tower base, in front of the tower door
const LOGDOOR: [number, number] = [3.67, -5.6]; // Bramble's front step (Mark_LogDoor area)
const STUMP_WIN: V3 = [-4.08, 1.16, -1.36];    // the unseen neighbour's round stump window
const STUMP_N = new THREE.Vector3(0.3, 0, 0.95).normalize();
const WIDE: CamKey = { pos: [-34, 4.8, 40], target: [-0.5, 6.7, -3.6], fov: 46, bokeh: 1.0 };
const NaNY = Number.NaN;
const S19_POT: V3 = [-0.49, 1.55, -8.11]; // teapot on the supper table (food group at -0.19, 1.5, -8.13)
// S14 blocking: window right of centre, Willow in front-left of it (camera right = window tangent)
const S14_T = new THREE.Vector3(STUMP_N.z, 0, -STUMP_N.x);
const S14_W: [number, number] = [STUMP_WIN[0] + STUMP_N.x * 0.62 - S14_T.x * 0.62, STUMP_WIN[2] + STUMP_N.z * 0.55 - S14_T.z * 0.62];
/** S14 mushroom resting spot on the sill (world) and where the cupped paws sit in Willow's root space before the reach */
const S14_MUSH: V3 = [STUMP_WIN[0] + 0.02 + STUMP_N.x * 0.17, STUMP_WIN[1] - 0.19, STUMP_WIN[2] + STUMP_N.z * 0.17];
const S14_HAND = (S: StageCtx) => { const g = S.cast.Willow.body.group, d = new THREE.Vector3(...S14_MUSH).sub(g.position).applyAxisAngle(new THREE.Vector3(0, 1, 0), -g.rotation.y); return d.x > 0 ? "hand_L" : "hand_R"; };
const S14_START_L: V3 = [0.12, 0.7, 0.25], S14_START_R: V3 = [-0.12, 0.7, 0.25];
const S14_TGT: V3 = [STUMP_WIN[0] + STUMP_N.x * 0.25 - S14_T.x * 0.3, 1.2, STUMP_WIN[2] + STUMP_N.z * 0.25 - S14_T.z * 0.3];
// S10 blocking: Willow dashes in from the tower's left and catches facing a low 3/4-front camera
const S10_YAW = 1.2;
const S10_CATCH: [number, number] = [12.95, 2.9];
const S10_START: [number, number] = [S10_CATCH[0] - Math.sin(S10_YAW) * 1.4, S10_CATCH[1] - Math.cos(S10_YAW) * 1.4];
const S10_CAM_AZ = S10_YAW - 0.75;
const S10_CUT = 12; // S10 local frame: cut from the lamp to Willow (replaces the whip pan)

/** Fold Pip's wings back along the body (0 open .. 1 folded): same thorax axis the flap uses, swept past it. */
const foldWings = (S: StageCtx, k: number) => {
  const m = S.pip.model;
  m.updateMatrixWorld(true);
  const rootQ = m.getWorldQuaternion(new THREE.Quaternion());
  for (const [side, sign] of [["L", 1], ["R", -1]] as const) for (const w of ["Forewing", "Hindwing"]) {
    const b = m.getObjectByName(`${w}_${side}`);
    if (!b || !b.parent) continue;
    const pq = b.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
    const axis = new THREE.Vector3(0, 1, 0).applyQuaternion(rootQ).applyQuaternion(pq);
    // the flap angle is sign*(.25 + .46 sin); fold sweeps the wing ~1.1 rad further back toward the tail
    b.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axis, -sign * 1.1 * k));
  }
};
/** Pip placement + wings + glow. flap = wing speed (1 normal). */
const pipAt = (S: StageCtx, p: V3, f: number, glow: number, o: { yaw?: number; pitch?: number; roll?: number; flap?: number; scale?: number; shiver?: number; halo?: number; fold?: number; tint?: number } = {}) => {
  const m = S.pip.model;
  m.visible = true;
  const sh = (o.shiver ?? 0) * 0.006;
  m.position.set(p[0] + sh * Math.sin(f * 2.9), p[1] + sh * Math.sin(f * 3.7 + 1), p[2]);
  m.rotation.set(o.pitch ?? 0, o.yaw ?? 0, (o.roll ?? 0) + (o.shiver ?? 0) * 0.05 * Math.sin(f * 2.3), "YXZ");
  m.scale.setScalar(o.scale ?? 1);
  S.pip.rig.pip(f * (o.flap ?? 1), glow);
  if (o.fold) foldWings(S, o.fold);
  // drained Pip reads dull (tint < 1 greys his colours); full colour comes back with the sips
  const tint = o.tint ?? 1;
  m.traverse((n) => {
    const me = n as THREE.Mesh;
    if (!me.isMesh || me.userData.isInk) return;
    for (const mt of (Array.isArray(me.material) ? me.material : [me.material]) as THREE.MeshToonMaterial[]) {
      if (!mt.color) continue;
      mt.userData.c0 ??= mt.color.clone();
      mt.color.copy(mt.userData.c0).multiplyScalar(tint);
    }
  });
  const hk = o.halo ?? 1;
  S.pip.halo.material.opacity = cl(glow * 0.6 * hk);
  S.pip.halo.scale.setScalar((0.12 + 0.3 * glow) * (o.scale ?? 1) * Math.sqrt(hk));
};
/** Pip held between Willow's paws (catch / scarf / gifts). fwd = metres in front of the paws. */
const pipInPaws = (S: StageCtx, f: number, glow: number, lift = 0.03, shiver = 0, fwd = 0.04, haloK = 1, fold = 0, tint = DULL_TINT) => {
  const a = S.bonePos("Willow", "hand_L"), b = S.bonePos("Willow", "hand_R");
  const c = a.add(b).multiplyScalar(0.5);
  const yaw = S.cast.Willow.body.group.rotation.y;
  pipAt(S, [c.x + Math.sin(yaw) * fwd, c.y + lift, c.z + Math.cos(yaw) * fwd], f, glow, { yaw, flap: 0.25, shiver, scale: 1.8, halo: haloK, fold, tint });
};
/** Pip in Willow's scarf fold: in front of the neck, under the chin (S11, S15). rise = metres up/out of the fold. */
const pipAtScarf = (S: StageCtx, f: number, glow: number, shiver: number, rise: number, haloK: number, flap = 0.25, side = 0) => {
  const n = S.bonePos("Willow", "neck");
  const yaw = S.cast.Willow.body.group.rotation.y;
  const fw = 0.34 + 0.5 * rise; // in front of the scarf fold, not inside the neck
  // side > 0 moves Pip to Willow's left (frame right when she faces the camera)
  pipAt(S, [n.x + Math.sin(yaw) * fw + Math.cos(yaw) * side, n.y - 0.1 + rise, n.z + Math.cos(yaw) * fw - Math.sin(yaw) * side], f, glow, { yaw, flap, shiver, scale: 1.8, halo: haloK, fold: rise < 0.05 ? 0.7 : 0.7 * (1 - Math.min(1, rise / 0.15)) });
};
/** warm key light from the camera side, above: keeps night characters readable (G-readability, not a story light) */
const keyFrom = (S: StageCtx, target: V3, az: number, dist: number, up: number, I: number, color?: string) =>
  S.setKey([target[0] + Math.sin(az) * dist, target[1] + up, target[2] + Math.cos(az) * dist], I, color);
/** HUG/CARRY rig (S10 catch -> S11 -> S15): Pip sits in front of the scarf at chest height, below the chin, with a
 *  gap to the body; paws cup him from below and the sides; elbows out so the forearms curve round him; head ~12 deg
 *  down to look at him. All points are in Willow's rest space carried by the chest bone, so Pip and paws move together. */
/** S15 local frame Pip lifts off from her paws (EVENTS.pipRises) */
/** drained Pip (after the flashback, until the sips): dull colours, only a faint spark of glow */
const DULL_TINT = 0.6, DULL_GLOW = 0.07;
/** Pip tucked into the scarf fold (knocks): close to her chest, under the chin */
const SCARF_SEAT: V3 = [0, 1.02, 0.26];
const S15_REL = () => { const s = SHOT_TIMING.find((x) => x.id === "S15"); return s ? EVENTS.pipRises - s.f0 : 90; };
const HOLD_PIP: V3 = [0, 0.915, 0.44];
const HOLD_HL: V3 = [0.09, 0.85, 0.43], HOLD_HR: V3 = [-0.09, 0.85, 0.43];
const HOLD_EL: V3 = [0.5, 0.86, -0.05], HOLD_ER: V3 = [-0.5, 0.86, -0.05];
const holdPose = (pose: any, k: number, lift = 0) => {
  if (k <= 0) return;
  const mixv = (a: V3 | undefined, b: V3): V3 => (a ? [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)] : b);
  pose.handL = mixv(pose.handL, [HOLD_HL[0], HOLD_HL[1] + lift, HOLD_HL[2]]); pose.handR = mixv(pose.handR, [HOLD_HR[0], HOLD_HR[1] + lift, HOLD_HR[2]]);
  pose.elbowL = mixv(pose.elbowL, HOLD_EL); pose.elbowR = mixv(pose.elbowR, HOLD_ER);
  pose.handsRootL = pose.handsRootR = false;
  const h = pose.headRot ?? [0, 0, 0], sp = pose.spineRot ?? [0, 0, 0];
  pose.headRot = [lerp(h[0], 0.21, k), lerp(h[1], 0, k), h[2]]; // ~12 deg down at him, muzzle stays above
  pose.spineRot = [lerp(sp[0], 0.06, k), sp[1], sp[2]];
  pose.curlL = pose.curlR = [0.35, 0.45, 0.5, 0.55];
};
/** world point of a rest-space point carried by Willow's chest */
const chestPt = (S: StageCtx, p: V3) => (S.cast.Willow.body as any).carried("chest", p) as THREE.Vector3;
/** Pip held at the chest: wings folded up/back ~70 deg (narrower than her chest), slow flutter + small bob */
const pipHeld = (S: StageCtx, f: number, glow: number, shiver: number, haloK: number, o: { fold?: number; off?: V3; flap?: number; scale?: number; tint?: number; seat?: V3 } = {}) => {
  const c = chestPt(S, o.seat ?? HOLD_PIP), yaw = S.cast.Willow.body.group.rotation.y, off = o.off ?? [0, 0, 0];
  const bob = 0.008 * Math.sin(f * 0.21);
  pipAt(S, [c.x + off[0], c.y + bob + off[1], c.z + off[2]], f, glow, { yaw, flap: o.flap ?? 0.18, shiver, scale: o.scale ?? 1.2, halo: haloK, fold: o.fold ?? 1.0, tint: o.tint ?? DULL_TINT });
};
/** moth silhouette on the lamp paper (S01/S02 plant: the lamp's light is a moth) */
const mothOnLamp = (S: StageCtx, k: number, f: number) => {
  const m = S.props.mothShadow;
  m.visible = k > 0.01;
  m.position.set(S.lamp.center.x, S.lamp.center.y - 0.1, S.lamp.center.z + S.lamp.radius + 0.05);
  m.rotation.set(0, 0, 0.05 * Math.sin(f * 0.21));
  const flap = 1 + 0.1 * Math.sin(f * 0.41);
  m.scale.set(0.75 * flap, 0.75, 1);
  (m.material as THREE.MeshBasicMaterial).opacity = 0.75 * k;
};
/** lamp level across the death (S01/S02): lit, a stutter at f60, three flickers, out at f140 */
const lampLevelAt = (f: number) => {
  if (f < EVENTS.lampStutter) return 1;
  if (f < EVENTS.lampStutter + 6) return 0.45;
  const d = f - (EVENTS.lampDies - 140); // the flicker pattern was authored for a death at f140
  if (d < 100) return 1;
  if (f >= EVENTS.lampDies) return Math.max(0, 0.12 * (1 - (f - EVENTS.lampDies) / 8));
  const fl = [[104, 110, 0.3], [116, 121, 0.15], [127, 134, 0.08]];
  for (const [a, b, lo] of fl) if (d >= a && d < b) return lo;
  return 1 - (d - 100) / 60;
};
/** local frame of an event in a shot, or a fallback if either is missing */
const ev = (id: string, name: string, def: number) => { const s = SHOT_TIMING.find((x) => x.id === id), e = (EVENTS as Record<string, unknown>)[name]; return s && typeof e === "number" ? e - s.f0 : def; };
/** shot length in frames (fallback for forced tests) */
const dur = (id: string, def: number) => { const s = SHOT_TIMING.find((x) => x.id === id); return s ? s.f1 - s.f0 : def; };

/** flashback (S09b): three remembered nights, each cut a little dimmer (1, 0.6, 0.32), then the drain to grey */
const S09B_NIGHTS = () => { const D = dur("S09b", 250); return { a: Math.round(D * 0.28), b: Math.round(D * 0.5), c: D - 45 }; };
const memLevel = (lf: number) => {
  const { a, b, c } = S09B_NIGHTS(), z = ev("S09b", "memSpark", 232);
  if (lf < a) return 1;
  if (lf < b) return 0.6;
  return lerp(lerp(0.32, 0.04, sm(c - 15, z, lf)), 0.02, sm(z, z + 6, lf)); // night 3, then it drains away
};
/** Willow faces the village from the tower base in S11b */
const S11B_YAW = yawTo(TB, [-1, -3]);
/** knock: Pip stays tucked in the scarf (left paw under him); the right paw comes up from her side and raps twice */
const knockTweak = (id: string, name: string, h = 1.05, side = -0.3, fwd = 0.55) => (lf: number, pose: any) => {
  const hl = pose.headRot ?? [0, 0, 0];
  pose.handL = [0.08, 0.93, 0.3]; pose.elbowL = [0.42, 0.88, 0.0]; pose.handsRootL = false; // paw cradles the scarf fold
  pose.curlL = [0.35, 0.45, 0.5, 0.55];
  pose.headRot = [-0.02, 0, hl[2]]; // eyes on the door, not on Pip
  const t = ev(id, name, 15);
  const up = sm(t - 14, t - 5, lf) * (1 - sm(t + 16, t + 26, lf));
  if (up <= 0) return;
  const rap = Math.exp(-(((lf - t) / 1.6) ** 2)) + Math.exp(-(((lf - t - 6) / 1.6) ** 2));
  const base: V3 = pose.handR ?? [-0.25, 0.55, 0.1];
  pose.handR = lv(base, [side, h, fwd + 0.17 * rap], up); // two clear taps on the knock SFX (t, t + 6)
  pose.elbowR = lv(pose.elbowR ?? [-0.3, 0.75, -0.05], [side - 0.2, h - 0.2, 0.02], up);
  pose.handsRootR = true;
};
/** the neighbour's answer: hatch/curtain opens, a paw slides out holding a small glow, offered toward Willow.
 *  base = opening centre, n = out of the opening (unit, horizontal). Returns the spark position. */
const offerGlow = (S: StageCtx, f: number, base: THREE.Vector3, n: THREE.Vector3, out: number, k: number, size = 0.6) => {
  const { paw, spark } = S.props;
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), n);
  paw.visible = out > 0.02;
  paw.position.copy(base).add(new THREE.Vector3(0, -0.06, 0)).addScaledVector(n, 0.02 + 0.2 * out);
  paw.quaternion.copy(q).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(-1.2, 0, 0))); // palm up, reaching out
  paw.scale.setScalar(1.1);
  const sp = base.clone().add(new THREE.Vector3(0, 0.02, 0)).addScaledVector(n, 0.06 + 0.18 * out);
  spark.group.position.copy(sp); spark.set(k, f, size);
  return sp;
};
const knockOpen = (id: string, name: string, lf: number) => { const t = ev(id, name, 15); return { open: sm(t + 10, t + 20, lf), out: sm(t + 18, t + 32, lf), k: sm(t + 16, t + 28, lf) }; };
/** answer to a knock: glow k (0..1) a little after the raps */
const knockGlow = (id: string, name: string, lf: number) => { const t = ev(id, name, 15); return sm(t + 8, t + 22, lf); };
const KNOCK_LIGHT = () => ({ fill: 0.3, cam: 2.0, rim: 1.6, pip: 0.5, pipRange: 1.0 });
/** the log house's upper windows (they must stay well below the tower lantern at 0-9 s) */
const isLogWin = (pos: THREE.Vector3) => pos.x > -3.3 && pos.x < 5.7 && pos.z > -9 && pos.z < -3.8 && pos.y > 2.9;
const LOG_WIN = 0;
const isDoorLamp = (pos: THREE.Vector3) => pos.distanceTo(v([3.82, 1.78, -5.6])) < 0.6;
/** Bramble's round log-house door (centre x,z and outward normal, from the set): knock 1 */
const DOOR_C: [number, number] = [2.54, -6.03], DOOR_N: [number, number] = [0.35, 0.94], DOOR_SWING = 1.5;
const K1_W: [number, number] = [DOOR_C[0] + DOOR_N[0] * 0.8 - DOOR_N[1] * 0.38, DOOR_C[1] + DOOR_N[1] * 0.8 + DOOR_N[0] * 0.38], K1_B: [number, number] = [DOOR_C[0] + DOOR_N[0] * 0.12, DOOR_C[1] + DOOR_N[1] * 0.12];
/** knock 2: Willow on the bank by the bow, Tansy in the boat (moored at K2_DZ), camera aim between them */
const K2_STONE_Y = -0.05;
const K2_W: [number, number] = [-2.45, 3.45], K2_T: [number, number] = [-3.9, 4.35], K2_M: V3 = [-3.25, 0.85, 4.0];
const DOOR_LANTERN: V3 = [3.82, 1.78, -5.6], BOAT_LANTERN: V3 = [-2.75, 0.61, 7.4], K2_DZ = -3.15;
const K3_W: [number, number] = [STUMP_WIN[0] + STUMP_N.x * 0.72 - S14_T.x * 0.5, STUMP_WIN[2] + STUMP_N.z * 0.72 - S14_T.z * 0.5];

export const SHOTS: ShotDef[] = [
  // ============ BEAT 1: the lantern dies ============
  { id: "S01", time: 0, cam: move({ ...WIDE, pos: [-34, 4.8, 40], fov: 46 }, { ...WIDE, pos: [-29.5, 5.0, 34.8], fov: 44 }, 0, 120),
    update(S, lf, f) { S.setLamp(lampLevelAt(f)); mothOnLamp(S, 1, f); S.setVillage((i, n, pos) => (isLogWin(pos) ? LOG_WIN : 1)); pipAt(S, PIP_IN_LAMP, f, 0.9, { yaw: 0 }); S.pip.model.visible = false; } },

  { id: "S02", time: (lf) => 0.1 * cl(lf / 90), lanternKey: false,
    cam: (lf) => { const dl = at("S02", EVENTS.lampDies), sh = lf > dl - 20 && lf < dl - 14 ? 0.01 * Math.sin(lf * 5) : 0; return { pos: [12.8 + 1.6 + sh, 10.0, 3.4], target: [12.8, 10.1, -2.0], fov: 30, bokeh: 1.6 }; },
    update(S, lf, f) {
      const k = lampLevelAt(f);
      S.setVillage((i, n, pos) => (isLogWin(pos) ? LOG_WIN : 1));
      S.setLamp(k, 0, 0.24); // v5: read clearly lit, so the death to grey is visible
      mothOnLamp(S, k, f);
      // after it dies, a thin "smoke-curl of silence" rises off the cap
      S.props.puffs.group.visible = f >= EVENTS.lampDies;
      S.props.puffs.group.position.set(12.8, 12.95, -3.0);
      S.props.puffs.set(f - EVENTS.lampDies - 4, 1.4);
    } },

  { id: "S03", time: 0.2, lanternKey: true,
    cam: (lf, S) => move(orbit(on(S, 3.67, -5.87, 1.05), 4.2, 0.75, 0.04, 34, 2), orbit(on(S, 3.67, -5.87, 1.0), 3.7, 0.7, 0.02, 34, 2), 0, 75)(lf),
    actors: { Elder_Bramble: { at: [3.67, NaNY, -5.87], yaw: 0.6, perf: (p) => p.play(SIGH_LANTERN, { frames: 75 }),
      faces: [{ t: 0, e: "sadness_1" }, { t: 0.6, e: "sadness_3", b: 10 }, { t: 1.8, e: "sad_brave_smile", b: 10 }] } },
    update(S, lf, f) {
      S.setLamp(0);
      // the door lantern by Bramble goes dark when he turns it down
      S.setVillage((i, n, pos) => (isDoorLamp(pos) ? 0 : isLogWin(pos) ? LOG_WIN : 1)); // v5: his door lamp is already out (dark before windowsOff)
    } },

  { id: "S04", time: (lf) => 0.2 + 0.1 * (lf / dur("S04", 75)), cam: (lf) => move({ ...WIDE, pos: [-29.5, 5.0, 34.8], fov: 44 }, { ...WIDE, pos: [-35, 5.6, 41.5], fov: 47 }, 0, dur("S04", 75))(lf),
    update(S, lf, f) {
      S.setLamp(0);
      const offs = EVENTS.windowsOff;
      S.setVillage((i, n, pos) => { if (isDoorLamp(pos)) return 0; const e = offs[i % offs.length] + Math.floor(i / offs.length) * 3; return f < e ? (isLogWin(pos) ? LOG_WIN : 1) : 0; }); // Bramble's door lamp stays out (dark since S03)
      S.setGlow(1 - sm(offs[0], offs[offs.length - 1] + 6, f)); // market bulbs, boat lantern... go dark with the windows
    } },

  // ============ BEAT 2: the oil can only coughs ============
  { id: "S05", dark: true, time: 0.35, lanternKey: true,
    cam: move(orbit([12.4, 9.6, -1.7], 7.2, 0.12, -0.1, 40, 1.2), orbit([13.2, 9.8, -1.8], 6.4, 0.7, -0.14, 38, 1.2), 0, 40),
    actors: { Willow: { at: [11.35, DECK_Y, -1.62], yaw: Math.PI / 2,
      perf: (p) => { p.play(STRIDE, { frames: 22 }); p.play(clip(90), { frames: 3 }); p.play(PUMP_R, { frames: 50 }); p.look(22, [12.8, 10.0, -3.0]); },
      faces: [{ t: 0, e: "determination_2" }, { t: 1.2, e: "determination_3", b: 6 }] } },
    update(S, lf) {
      S.setLamp(0); S.setVillage(() => 0);
      // spout forward while she strides, then up at the lamp while pumping (never up into her chin)
      const yaw = S.cast.Willow.body.group.rotation.y, h = S.bonePos("Willow", "hand_L");
      const fwd: V3 = [Math.sin(yaw), 0.15, Math.cos(yaw)], up: V3 = [12.8 - h.x, 10.0 - h.y, -3.0 - h.z];
      const k = sm(18, 28, lf);
      S.setCanAim(lv(fwd, up, k));
    } },

  { id: "S06", dark: true, time: 0.4, lanternKey: true,
    cam: move(orbit([13.6, 9.95, -1.75], 4.0, -1.45, 0.08, 34, 2.0), orbit([13.6, 9.9, -1.75], 3.7, -1.4, 0.07, 32, 2.0), 0, 75),
    actors: { Willow: { at: [13.75, DECK_Y, -1.62], yaw: -2.1, perf: (p) => p.play(RECOIL_DROOP, { frames: 75 }),
      faces: [{ t: 0, e: "determination_2" }, { t: ev("S06", "canCough", 32) / 30 + 0.03, e: "surprise_4", b: 3 }, { t: ev("S06", "canCough", 32) / 30 + 0.66, e: "sadness_2", b: 10 }] } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0);
      // spout at the lamp until the cough, then the can droops forward-down with her
      const yaw = S.cast.Willow.body.group.rotation.y, h = S.bonePos("Willow", "hand_L");
      const atLamp: V3 = [12.8 - h.x, 10.0 - h.y, -3.0 - h.z], droop: V3 = [Math.sin(yaw), -0.7, Math.cos(yaw)];
      S.setCanAim(lv(atLamp, droop, sm(at("S06", EVENTS.canCough) + 6, at("S06", EVENTS.canCough) + 26, lf)));
      // the cough: a small puff from the spout tip, pushed along the spout, away from her head
      const tip = S.canTip(), hl = S.bonePos("Willow", "hand_L");
      const along = tip.clone().sub(hl).normalize();
      S.props.puffs.group.visible = true;
      S.props.puffs.group.position.copy(tip).addScaledVector(along, 0.05);
      S.props.puffs.set(f - EVENTS.canCough, 0.35);
    } },

  { id: "S07", dark: true, time: 0.45, lanternKey: true, light: () => ({ fill: 0.55, cam: 8 }), // door lantern stays the warm key
    cam: (lf, S) => move(orbit(on(S, 3.35, -5.15, 0.95), 5.0, 0.42, 0.3, 36, 1.6), orbit(on(S, 3.4, -5.25, 0.95), 4.5, 0.4, 0.28, 35, 1.6), 0, 90)(lf),
    actors: {
      Elder_Bramble: { at: [3.67, NaNY, -5.87], yaw: 0.1,
        perf: (p) => { p.play(clip(90), { frames: at("S07", EVENTS.shrug) - 12 }); p.play(SHRUG, { frames: 54 }); p.play(clip(60)); },
        faces: [{ t: 0, e: "sadness_1" }, { t: 0.6, e: "sad_brave_smile", b: 8 }] },
      Willow: { at: [2.85, NaNY, -4.35], yaw: Math.PI - 0.5, perf: (p) => p.play(clip(90), { frames: 120 }),
        faces: [{ t: 0, e: "sadness_2" }], tweak: (lf, pose) => { pose.headRot = [(pose.headRot?.[0] ?? 0) + 0.2, pose.headRot?.[1] ?? 0, pose.headRot?.[2] ?? 0]; } },
    },
    clearFg: 0.6,
    // the oil can is put away from here on (set down on the deck off-screen after S06)
    update(S) { S.setLamp(0); S.setVillage(() => 0); S.setCan(false); } },

  { id: "S08", dark: true, time: 0.5, lanternKey: true,
    // leftover dusk light on Willow (no lamp): cool lavender front fill, thin peach rim from behind, shadows lifted by the sky fill
    light: () => ({ fill: 0.6, fillColor: "#b9a8e0", ground: "#4a3a52", cam: 0.5, camColor: "#b9a8e0", camUp: 0.7, rim: 1.2, rimColor: "#f2afa0" }),
    cam: (lf, S) => move(orbit(on(S, TB[0], TB[1], 1.45), 3.4, Math.PI / 2 + 0.25 + 0.6, -0.25, 34, 2.4), orbit(on(S, TB[0], TB[1], 1.45), 3.0, Math.PI / 2 + 0.25 + 0.5, -0.24, 33, 2.4), 0, dur("S08", 60))(lf),
    actors: { Willow: { at: [TB[0], NaNY, TB[1]], yaw: Math.PI / 2 + 0.25, perf: (p) => p.play(SNIFF_TIGHTEN, { frames: 60 }),
      faces: [{ t: 0, e: "sad_brave_smile" }, { t: 0.7, e: "sadness_2", b: 6 }, { t: 1.3, e: "sad_brave_smile", b: 8 }] } },
    update(S) { S.setLamp(0); S.setVillage(() => 0); S.setCan(false); } },

  // ============ BEAT 3: Pip falls and is caught ============
  { id: "S09", dark: true, time: 0.55, cam: (lf) => move(orbit([12.8, 9.42, -3.0], 1.0, 0.3, 0.32, 34, 3.2), orbit([12.8, 9.42, -3.0], 0.85, 0.25, 0.3, 32, 3.6), 0, dur("S09", 90))(lf),
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0);
      const pulse = Math.exp(-(((f - EVENTS.pipShiver - 30) / 8) ** 2));
      // sized and folded to sit inside the glass chamber (wings no wider than the lamp)
      pipAt(S, [12.8, 9.3, -3.0], f, 0.15 + 0.35 * pulse, { yaw: 0.3, flap: 0.12, shiver: 1, pitch: 0.1, scale: 0.85, fold: 0.6 });
    } },

  // S09b (L5): FLASHBACK, memory grade (MossHollowShort MEMORY_SHOTS). Past nights: the lamp lit by Pip over a lit
  // village, then closer each night as the glow drops in clear steps, ending on Pip as a faint spark in the glass.
  { id: "S09b", time: (lf) => { const { a, b } = S09B_NIGHTS(); return lf < a ? 0.72 : lf < b ? 1 : 0.86; }, light: () => ({ fill: 0.9 }), // a different sky each night
    cam: (lf) => {
      const D = dur("S09b", 250), { a, b } = S09B_NIGHTS();
      if (lf < a) return move(orbit(LAMP, 11, 0.25, 0.1, 40, 1.0), orbit(LAMP, 9.8, 0.12, 0.08, 39, 1.0), 0, a)(lf);
      if (lf < b) return move(orbit(LAMP, 6.2, -1.25, -0.12, 38, 1.2), orbit(LAMP, 5.6, -1.15, -0.13, 37, 1.2), a, b)(lf); // night 2: low, from the other side, sky behind
      const c = D - 45; // last night: cut inside the glass, where the light is only Pip
      if (lf < c) return move(orbit(LAMP, 4.6, 1.15, 0.1, 34, 1.4), orbit(LAMP, 3.9, 1.05, 0.08, 33, 1.4), b, c)(lf); // night 3: closer, a third angle
      return move(orbit([12.8, 9.42, -3.0], 1.05, 0.3, 0.32, 34, 3.2), orbit([12.8, 9.42, -3.0], 0.9, 0.25, 0.3, 32, 3.6), c, D)(lf);
    },
    update(S, lf, f) {
      const L = memLevel(lf), { a, b } = S09B_NIGHTS();
      S.setLamp(L, 0, lf < a ? 0.22 : 0.08); // G5: the memory grade lifts near-white paper into clip // close on the glass: low gain so the paper is not a white wall
      mothOnLamp(S, 0.8 * L, f);
      S.setVillage(() => 0.65 * L); // the past: his light kept the village lit
      pipAt(S, [12.8, 9.3, -3.0], f, 0.12 + 0.3 * L, { yaw: 0.3, flap: 0.15, shiver: lf > b ? 0.6 : 0, pitch: 0.1, scale: 0.85, fold: 0.6, halo: 3 }); // the faint spark
      S.pip.model.visible = lf >= dur("S09b", 250) - 45; // inside the glass: the lamp is nearly out and the light is just Pip
    } },

  // S10: low 3/4-front camera that rides with Willow and tilts with Pip: it opens looking up at the lamp,
  // follows Pip's weak flutter down, and lands on Willow's face + paws as she runs in and catches.
  { id: "S10", dark: true, time: 0.55, lanternKey: true, light: () => ({ fill: 0.2, rim: 2.0, pip: 0.8 }),
    cam: (lf, S) => {
      const w = S.cast.Willow.body.group.position, g = S.groundAt(S10_CATCH[0], S10_CATCH[1]);
      const pip = S.pip.model.position;
      const chest: V3 = [w.x, g + 1.25, w.z];
      // aim between Pip and Willow's chest; once Pip is low, settle on the catch
      if (lf < S10_CUT) return { pos: [w.x + Math.sin(S10_CAM_AZ) * 3.4, g + 1.0, w.z + Math.cos(S10_CAM_AZ) * 3.4], target: [12.8, 8.6, -1.6], fov: 42, bokeh: 1.4, focus: 6 };
      // after the cut: Willow framed with room above; ease down onto the catch over ~1 s, both always in frame
      const k = sm(S10_CUT, S10_CUT + 32, lf);
      const tgt = lv([chest[0], chest[1] + 0.9, chest[2]], chest, k);
      return { pos: [w.x + Math.sin(S10_CAM_AZ) * 3.6, g + 1.05, w.z + Math.cos(S10_CAM_AZ) * 3.6], target: tgt, fov: lerp(50, 42, k), bokeh: 1.4, focus: 3.6 };
    },
    actors: { Willow: { at: [S10_START[0], NaNY, S10_START[1]], yaw: S10_YAW,
      perf: (p) => { p.play(clip(90), { frames: 6 }); p.play(RUN, { frames: 26 }); p.play(CATCH, { frames: 60 }); p.look(0, [S10_CATCH[0] + Math.sin(S10_CAM_AZ) * 2.6, 2.7, S10_CATCH[1] + Math.cos(S10_CAM_AZ) * 2.6]); },
      faces: [{ t: 0, e: "surprise_gasp_inhale" }, { t: 1.55, e: "relief_1", b: 6 }],
      // keep her face to the lens through the catch: the clip throws the head back, bring the chin down
      tweak: (lf, pose) => { const k = sm(26, 44, lf); pose.headRot = [(pose.headRot?.[0] ?? 0) + 0.45 * k, pose.headRot?.[1] ?? 0, pose.headRot?.[2] ?? 0]; holdPose(pose, sm(45, 56, lf)); } } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0); S.setCan(false);
      const g = S.groundAt(S10_CATCH[0], S10_CATCH[1]);
      keyFrom(S, [S10_CATCH[0], g + 1.2, S10_CATCH[1]], S10_CAM_AZ - 0.6, 2.4, 1.8, 5);
      const catchLf = at("S10", EVENTS.catch);
      if (lf < catchLf) {
        // weak flutter out of the lamp, drifting out over Willow's head toward the lens, then dropping
        // into her reach from the front (quadratic arc), so she turns and catches facing camera
        const u = lf / catchLf;
        const hands = S.bonePos("Willow", "hand_L").add(S.bonePos("Willow", "hand_R")).multiplyScalar(0.5);
        const g = S.groundAt(S10_CATCH[0], S10_CATCH[1]);
        const P0: V3 = [12.8, 9.0, -1.4];
        // arc control point: in front of her and off to frame-right so Pip never crosses her face
        const P1: V3 = [S10_CATCH[0] + Math.sin(S10_CAM_AZ) * 0.9 + Math.cos(S10_CAM_AZ) * 1.4, g + 4.0, S10_CATCH[1] + Math.cos(S10_CAM_AZ) * 0.9 - Math.sin(S10_CAM_AZ) * 1.4];
        const yawW = S.cast.Willow.body.group.rotation.y;
        const P2: V3 = [hands.x + Math.sin(yawW) * 0.2, hands.y + 0.05, hands.z + Math.cos(yawW) * 0.2]; // lands in front of the paws, not in her snout
        const e = 1 - (1 - u) * (1 - u) * (1 - 0.4 * u);
        const q = lv(lv(P0, P1, e), lv(P1, P2, e), e);
        const zig = 0.3 * Math.sin(u * 9) * (1 - u);
        pipAt(S, [q[0] + zig, q[1], q[2]], f, DULL_GLOW + 0.03 * Math.sin(lf * 0.7), { scale: lerp(1.4, 1.8, sm(0.7, 1, u)), flap: 0.6, roll: 0.5 * Math.sin(u * 9), pitch: 0.4, yaw: S10_CAM_AZ, halo: 0.5, fold: sm(0.72, 1, u) * 0.8, tint: DULL_TINT });
      } else {
        // caught: from the landing point in front of the paws, settle into the chest seat (8-10 f), wings folding
        const k = sm(catchLf, catchLf + 10, lf);
        const hands = S.bonePos("Willow", "hand_L").add(S.bonePos("Willow", "hand_R")).multiplyScalar(0.5), yawW = S.cast.Willow.body.group.rotation.y;
        const land = new THREE.Vector3(hands.x + Math.sin(yawW) * 0.2, hands.y + 0.05, hands.z + Math.cos(yawW) * 0.2);
        const seat = chestPt(S, HOLD_PIP);
        pipHeld(S, f, DULL_GLOW, 0.6, 0.5, { off: [(land.x - seat.x) * (1 - k), (land.y - seat.y) * (1 - k), (land.z - seat.z) * (1 - k)], fold: lerp(0.8, 1.0, k), flap: lerp(0.4, 0.18, k), scale: lerp(1.8, 1.2, k) });
      }
    } },

  // S11: close on the scarf fold under Willow's chin; Pip glows faintly there and stops shivering
  { id: "S11", dark: true, time: 0.6, lanternKey: true, light: () => ({ fill: 0.15, cam: 2.2, camUp: -0.35, pip: 0.6, pipRange: 1.0 }), // low face fill + Pip lights her chin
    // chest-up: both faces (Willow + Pip at her chest) read; slow push-in
    cam: (lf, S) => move(orbit(on(S, TB[0], TB[1], 1.2), 3.3, 0.3, -0.02, 34, 2.6), orbit(on(S, TB[0], TB[1], 1.18), 2.9, 0.26, -0.03, 32, 2.8), 0, dur("S11", 105))(lf),
    actors: { Willow: { at: [TB[0], NaNY, TB[1]], yaw: 0.1, perf: (p) => { p.play(CUP_IN_SCARF, { frames: 72 }); p.play(HOLD_CUPPED, { frames: 60 }); },
      faces: [{ t: 0, e: "love_1" }, { t: 1.4, e: "relief_2", b: 10 }, { t: 2.6, e: "joy_1", b: 10 }],
      // forearms stay in front of the scarf/chest: paws pushed forward and a little apart
      tweak: (lf, pose) => holdPose(pose, 1) } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0); S.setCan(false);
      keyFrom(S, on(S, TB[0], TB[1], 1.4), 0.9, 1.6, 0.9, 1.3);
      const warm = sm(at("S11", EVENTS.scarfWrap), at("S11", EVENTS.scarfWrap) + 30, lf);
      // Pip nests in the scarf fold under her chin, glow creeping up as it warms
      pipHeld(S, f, DULL_GLOW + 0.03 * warm, 1 - warm, 0.4); // warm, but still only a faint spark // seated in front of the scarf at chest height
    } },

  // S11b (L7): Pip's spark stays dim in the scarf; Willow looks out over the dark village and has an idea
  { id: "S11b", dark: true, time: 0.62, lanternKey: true,
    light: (lf) => ({ fill: 0.2, cam: lf < dur("S11b", 210) * 0.42 ? 2.2 : 0.8, camUp: -0.3, rim: 2.2, pip: 0.5, pipRange: 1.0 }),
    cam: (lf, S) => {
      const D = dur("S11b", 210), A = Math.round(D * 0.42), c = on(S, TB[0], TB[1], 1.2);
      if (lf < A) return move(orbit(c, 2.9, S11B_YAW + 0.3, -0.02, 34, 2.6), orbit([c[0], c[1] - 0.04, c[2]], 2.5, S11B_YAW + 0.22, -0.03, 32, 2.8), 0, A)(lf);
      const I = ev("S11b", "idea", 141) - 12;
      if (lf >= I) return move(orbit([c[0], c[1] + 0.12, c[2]], 2.4, S11B_YAW + 0.55, 0.02, 33, 2.6), orbit([c[0], c[1] + 0.14, c[2]], 2.1, S11B_YAW + 0.5, 0.0, 32, 2.8), I, D)(lf); // her face for the idea
      // high over her shoulder, out across the dark village; a slow push
      const fx = Math.sin(S11B_YAW), fz = Math.cos(S11B_YAW), rx = Math.cos(S11B_YAW), rz = -Math.sin(S11B_YAW);
      const h = on(S, TB[0], TB[1], 1.42), back = lerp(2.6, 2.2, sm(A, I, lf));
      return { pos: [h[0] - fx * back - rx * 0.7, h[1] + 1.4, h[2] - fz * back - rz * 0.7], target: [h[0] + fx * 14, h[1] - 1.6, h[2] + fz * 14], fov: 44, bokeh: 1.0, focus: back + 1.0 };
    },
    actors: { Willow: { at: [TB[0], NaNY, TB[1]], yaw: S11B_YAW, perf: (p) => p.play(HOLD_CUPPED, { frames: 260 }),
      faces: [{ t: 0, e: "sadness_2" }, { t: ev("S11b", "idea", 141) / 30, e: "surprise_2", b: 3 }, { t: (ev("S11b", "idea", 141) + 18) / 30, e: "determination_2", b: 8 }],
      tweak: (lf, pose) => {
        holdPose(pose, 1);
        const A = Math.round(dur("S11b", 210) * 0.42), idea = ev("S11b", "idea", 141);
        const out = sm(A - 4, A + 14, lf), lift = Math.exp(-(((lf - idea - 4) / 4) ** 2)), settle = sm(idea, idea + 14, lf);
        pose.headRot = [lerp(0.21, -0.02, out) - 0.16 * lift - 0.06 * settle, 0, pose.headRot?.[2] ?? 0]; // looks out, then the head lifts: an idea
        pose.spineRot = [0.06 - 0.05 * settle, 0, 0];
      } } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0); S.setCan(false);
      // warm, but still only a spark: one weak try at glowing that fades back
      pipHeld(S, f, DULL_GLOW + 0.05 * Math.exp(-(((lf - 45) / 7) ** 2)), 0.3, 0.4);
    } },

  // S11c-e (L8): three quick knocks; a tiny glow answers each (the only lights besides the gifts until ignition)
  // S11c (knock 1): over Willow's shoulder, Bramble's round door centred; she raps, the door swings in, Bramble steps
  // into the doorway holding a small light. Pip stays tucked in her scarf.
  { id: "S11c", dark: true, time: 0.64, lanternKey: false, light: KNOCK_LIGHT, clearFg: 0.7,
    cam: (lf, S) => {
      const c = S.door.center, n = S.door.normal, sd = new THREE.Vector3(n.z, 0, -n.x), g = S.groundAt(K1_W[0], K1_W[1]), D = dur("S11c", 90);
      const at = (d: number, h: number): V3 => [c.x + n.x * d + sd.x * 1.4, g + h, c.z + n.z * d + sd.z * 1.4];
      const tg: V3 = [c.x + sd.x * 0.12, g + 1.3, c.z + sd.z * 0.12];
      return move({ pos: at(5.2, 1.65), target: tg, fov: 44, bokeh: 0.9 }, { pos: at(4.7, 1.6), target: tg, fov: 43, bokeh: 0.9 }, 0, D)(lf);
    },
    actors: {
      Willow: { at: [K1_W[0], NaNY, K1_W[1]], yaw: Math.atan2(-DOOR_N[0], -DOOR_N[1]), perf: (p) => p.play(HOLD_CUPPED, { frames: 120 }),
        faces: [{ t: 0, e: "determination_2" }, { t: (ev("S11c", "knock1", 15) + 30) / 30, e: "joy_1", b: 6 }], tweak: knockTweak("S11c", "knock1", 1.2, -0.72, 0.62) },
      Elder_Bramble: { at: [K1_B[0], NaNY, K1_B[1]], yaw: Math.atan2(DOOR_N[0], DOOR_N[1]), perf: (p) => p.play(clip(90), { frames: 120 }),
        faces: [{ t: 0, e: "surprise_1" }, { t: (ev("S11c", "knock1", 15) + 34) / 30, e: "joy_1", b: 8 }],
        tweak: (lf, pose) => { const k = sm(ev("S11c", "knock1", 15) + 26, ev("S11c", "knock1", 15) + 38, lf); if (k <= 0) return;
          pose.handR = lv(pose.handR ?? [-0.2, 0.5, 0.1], [-0.06, 0.78, 0.42], k); pose.handL = lv(pose.handL ?? [0.2, 0.5, 0.1], [0.06, 0.78, 0.42], k); pose.handsRootL = pose.handsRootR = true; } },
    },
    update(S, lf, f) {
      S.setLamp(0); S.setCan(false); S.setVillage(() => 0);
      const t = ev("S11c", "knock1", 15), open = sm(t + 8, t + 26, lf), step = sm(t + 16, t + 34, lf), k = sm(t + 26, t + 40, lf);
      S.setDoor(DOOR_SWING * open);
      const n = S.door.normal, b = S.cast.Elder_Bramble.body.group;
      b.position.x -= n.x * 0.7 * (1 - step); b.position.z -= n.z * 0.7 * (1 - step); b.visible = open > 0.15;
      b.updateMatrixWorld(true);
      const h = S.bonePos("Elder_Bramble", "hand_L").add(S.bonePos("Elder_Bramble", "hand_R")).multiplyScalar(0.5);
      S.props.spark.group.position.set(h.x + n.x * 0.08, h.y + 0.08, h.z + n.z * 0.08); S.props.spark.set(0.75 * k, f, 0.55);
      keyFrom(S, [K1_W[0], 1.5, K1_W[1]], Math.atan2(n.x, n.z) + 0.5, 2.6, 1.6, 1.2);
      pipHeld(S, f, DULL_GLOW, 0.2, 0.4, { seat: SCARF_SEAT, scale: 1.0 });
    } },

  // S11d (knock 2): over Willow's shoulder at the bank; she raps on the post-boat's bow post, Tansy rises in the boat
  // and holds out a small light. The bow lantern stays dark.
  { id: "S11d", dark: true, time: 0.72, lanternKey: true, light: KNOCK_LIGHT, clearFg: 0.7, // v7: night key grade (no pink haze)
    cam: (lf) => {
      const W: V3 = [K2_W[0], 0, K2_W[1]], d = [K2_M[0] - W[0], K2_M[2] - W[2]], L = Math.hypot(d[0], d[1]), u = [d[0] / L, d[1] / L], sd = [u[1], -u[0]];
      const at = (b: number): V3 => [W[0] - u[0] * b - sd[0] * 1.1, 1.6, W[2] - u[1] * b - sd[1] * 1.1];
      return move({ pos: at(4.4), target: K2_M, fov: 44, bokeh: 0.9 }, { pos: at(4.0), target: K2_M, fov: 43, bokeh: 0.9 }, 0, dur("S11d", 93))(lf);
    },
    actors: {
      Willow: { at: [K2_W[0], K2_STONE_Y, K2_W[1]], yaw: yawTo(K2_W, [BOAT_LANTERN[0], BOAT_LANTERN[2] + K2_DZ]), perf: (p) => p.play(HOLD_CUPPED, { frames: 120 }),
        faces: [{ t: 0, e: "determination_2" }, { t: (ev("S11d", "knock2", 15) + 30) / 30, e: "joy_1", b: 6 }], tweak: knockTweak("S11d", "knock2", 0.75, -0.2, 0.6) },
      Tansy: { at: [K2_T[0], 0.02, K2_T[1]], yaw: yawTo(K2_T, K2_W), perf: (p) => { p.play(clip(90), { frames: ev("S11d", "knock2", 15) + 22 }); p.play(OFFER_JAR, { frames: 46 }); p.play(clip(90), { frames: 60 }); },
        faces: [{ t: 0, e: "surprise_1" }, { t: (ev("S11d", "knock2", 15) + 30) / 30, e: "joy_2", b: 6 }] },
    },
    update(S, lf, f) {
      S.setLamp(0); S.setCan(false); S.setVillage(() => 0);
      S.boat.position.set(0, 0.015 * Math.sin(f * 0.18), K2_DZ);
      const st = S.props.slab; st.visible = true; st.position.set(K2_W[0], K2_STONE_Y - 0.04, K2_W[1]); st.rotation.set(0, 0.4, 0); st.scale.set(0.75, 1, 0.6); // she stands on a flat stepping stone at the water's edge
      S.boat.rotation.set(0, 0, 0.012 * Math.sin(f * 0.15));
      const t = ev("S11d", "knock2", 15), rise = sm(t + 6, t + 22, lf), k = sm(t + 24, t + 38, lf);
      const tb = S.cast.Tansy.body.group; tb.position.y += -0.55 * (1 - rise) + S.boat.position.y; tb.updateMatrixWorld(true); // ducked in the boat, then stands up
      const h = S.bonePos("Tansy", "hand_L").add(S.bonePos("Tansy", "hand_R")).multiplyScalar(0.5), ty = tb.rotation.y;
      S.props.spark.group.position.set(h.x + Math.sin(ty) * 0.12, h.y + 0.02, h.z + Math.cos(ty) * 0.12); S.props.spark.set(0.75 * k, f, 0.6);
      keyFrom(S, K2_M, Math.atan2(K2_W[0] - K2_M[0], K2_W[1] - K2_M[2]) - 0.4, 2.4, 1.4, 1.2);
      pipHeld(S, f, DULL_GLOW, 0.2, 0.4, { seat: SCARF_SEAT, scale: 1.0 });
    } },

  // ============ BEAT 4: three kindnesses ============
  { id: "S12", dark: true, time: 0.65, lanternKey: true, light: () => ({ fill: 0.25 }),
    // two-shot side-on to the pair (camera perpendicular to the Willow-Bramble line), candle set down between them
    // v5: close on the candle as Bramble sets it down (it reads as clearly as the jar and the mushroom)
    cam: (lf, S) => { const r = ev("S12", "giftCandle", 26), k = sm(0, r + 4, lf), h = S.bonePos("Elder_Bramble", "hand_R").add(S.bonePos("Elder_Bramble", "hand_L")).multiplyScalar(0.5), u = sm(r - 10, r, lf), gy = S.groundAt(3.38, -5.33), p = { x: lerp(h.x, 3.38, u), y: lerp(h.y - 0.05, gy, u), z: lerp(h.z, -5.33, u) }; // the candle: in his paw, then set down
      return orbit([p.x, p.y + 0.18, p.z], lerp(2.2, 1.9, k), -0.2, lerp(0.16, 0.3, k), 40, 1.8); }, // v6: candle centred, his paws offering it, face partly in frame
    clearFg: 0.6,
    actors: {
      Elder_Bramble: { at: [3.67, NaNY, -5.87], yaw: yawTo([3.67, -5.87], [3.05, -4.75]), perf: (p) => p.play(SET_DOWN, { frames: 45 }),
        faces: [{ t: 0, e: "politeness_2" }, { t: 0.8, e: "joy_1", b: 8 }],
        // v6: both paws hold the candle out in front of the sweater, then lower it to the ground
        tweak: (lf, pose) => { const r = ev("S12", "giftCandle", 26), dn = sm(r - 12, r, lf), out = 1 - sm(r + 2, r + 10, lf); if (out <= 0) return;
          const y = lerp(0.7, 0.18, dn), z = lerp(0.62, 0.6, dn);
          pose.handR = lv(pose.handR, [-0.05, y, z], out); pose.handL = lv(pose.handL, [0.05, y, z], out); pose.handsRootL = pose.handsRootR = true;
          const hr = pose.headRot ?? [0, 0, 0], sp = pose.spineRot ?? [0, 0, 0]; pose.headRot = [lerp(hr[0], -0.25, out), hr[1], hr[2]]; pose.spineRot = [lerp(sp[0], 0.02, out), sp[1], sp[2]]; } }, // v7: he stays upright, head up, so he never covers the candle
      Willow: { at: [3.05, NaNY, -4.75], yaw: yawTo([3.05, -4.75], [3.67, -5.87]), perf: (p) => p.play(HOLD_CUPPED, { frames: 60 }),
        faces: [{ t: 0, e: "surprise_1" }, { t: 0.6, e: "joy_2", b: 6 }] },
    },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0); S.setCan(false);
      keyFrom(S, on(S, 3.36, -5.3, 1.0), 1.4, 2.2, 1.6, 2.5);
      const rel = at("S12", EVENTS.giftCandle);
      const c = S.props.candle;
      c.group.visible = true;
      const gy = S.groundAt(3.38, -5.33);
      if (lf < rel) { const h = S.bonePos("Elder_Bramble", "hand_R").add(S.bonePos("Elder_Bramble", "hand_L")).multiplyScalar(0.5), u = sm(rel - 10, rel, lf); c.group.position.set(lerp(h.x, 3.38, u), lerp(h.y - 0.05, gy, u), lerp(h.z, -5.33, u)); }
      else c.group.position.set(3.38, gy, -5.33);
      c.set(f, 0.85, 0.4); c.light.distance = 2.6; c.light.intensity *= 0.22; // v5 close-up: smaller, softer pool (G5)
      S.cast.Willow.body.group.visible = false; // v6 close-up from Bramble's front: she stands where the camera looks from
    } },

  { id: "S13", dark: true, time: 0.7, lanternKey: false,
    // v6: aim at the jar itself (runs after update), Tansy readable beside it
    cam: (lf, S) => { const p = S.props.jar.group.position; return orbit([p.x, p.y + 0.15, p.z], lerp(3.4, 3.0, sm(0, dur("S13", 44), lf)), 0.25, 0.08, 38, 1.2); },
    actors: { Tansy: { at: [-4.15, 0.02, 7.55], yaw: 0.25, perf: (p) => { p.play(clip(90), { frames: 6 }); p.play(OFFER_JAR, { frames: 46 }); },
      faces: [{ t: 0, e: "joy_2" }, { t: 1.0, e: "joy_4", b: 6 }] } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0);
      // the post-boat glides in from the right and settles
      const k = 1 - sm(0, Math.max(12, ev("S13", "giftJar", 36) - 4), lf);
      S.boat.position.set(2.6 * k, 0.015 * Math.sin(f * 0.18), 0);
      S.boat.rotation.set(0, 0.04 * k, 0.012 * Math.sin(f * 0.15));
      S.cast.Tansy.body.group.position.x += 2.6 * k;
      S.cast.Tansy.body.group.updateMatrixWorld(true);
      const j = S.props.jar;
      j.group.visible = true;
      const a = S.bonePos("Tansy", "hand_L"), b = S.bonePos("Tansy", "hand_R");
      const c = a.add(b).multiplyScalar(0.5);
      const ty = S.cast.Tansy.body.group.rotation.y;
      j.group.position.set(c.x + Math.sin(ty) * 0.14, c.y - 0.12, c.z + Math.cos(ty) * 0.14); // out in front, off her muzzle
      j.set(f, 0.35 + 0.65 * sm(at("S13", EVENTS.giftJar) - 6, at("S13", EVENTS.giftJar) + 4, lf));
    } },

  { id: "S14", dark: true, time: 0.75, lanternKey: true, grade: { exposure: 1.42, gamma: 1.2 }, light: () => ({ fill: 0.25, cam: 2.2 }),
    // nearly square-on to the window so the paw + mushroom read; Willow side-on at frame left, reaching in
    cam: () => orbit([S14_TGT[0] + S14_T.x * 0.22, S14_TGT[1], S14_TGT[2] + S14_T.z * 0.22], 3.2, Math.atan2(STUMP_N.x, STUMP_N.z) + 0.3, 0.04, 34, 1.6), // v7: the whole round window in frame
    actors: { Willow: { at: [S14_W[0], NaNY, S14_W[1]], yaw: yawTo(S14_W, [STUMP_WIN[0] + STUMP_N.x * 0.7, STUMP_WIN[2] + STUMP_N.z * 0.7]), // parallel to the wall: profile, reach stays outside the bark
      perf: (p) => { p.play(HOLD_CUPPED, { frames: 30 }); p.play(REACH, { frames: 40 }); },
      tweak: (lf, pose) => {
        const k = sm(38, 50, lf);
        if (k <= 0) return;
        const lift = 0.1 * sm(54, 60, lf), arc = Math.sin(Math.PI * k);
        // come in from outside the window frame and over the sill, not along the arch
        const w: V3 = [S14_MUSH[0] + STUMP_N.x * 0.16 * (1 - k), S14_MUSH[1] + 0.12 * arc, S14_MUSH[2] + STUMP_N.z * 0.16 * (1 - k)];
        const dx = w[0] - pose.pos[0], dz = w[2] - pose.pos[2], fa = pose.facing, c = Math.cos(fa), s = Math.sin(fa);
        const loc: V3 = [c * dx - s * dz, w[1] + 0.07 + lift - pose.pos[1], s * dx + c * dz];
        const side = loc[0] > 0 ? "L" : "R"; // the paw on the window side reaches
        const hk = side === "L" ? "handL" : "handR";
        // root-space blend from where the cupped paw sits (measured) to just above the mushroom
        const st = side === "L" ? S14_START_L : S14_START_R;
        pose[hk] = [lerp(st[0], loc[0], k), lerp(st[1], loc[1], k), lerp(st[2], loc[2], k)];
        pose.headRot = [(pose.headRot?.[0] ?? 0) + 0.55 * k, pose.headRot?.[1] ?? 0, pose.headRot?.[2] ?? 0]; // eyes on the mushroom, not the sky
        pose[side === "L" ? "handsRootL" : "handsRootR"] = true;
        pose[side === "L" ? "elbowL" : "elbowR"] = [loc[0] * 0.6 + (side === "L" ? 0.4 : -0.4), loc[1] - 0.35, loc[2] * 0.4 - 0.3];
      },
      faces: [{ t: 0, e: "surprise_2" }, { t: 0.9, e: "joy_3", b: 6 }] } },
    update(S, lf, f) {
      S.setLamp(0); S.setCan(false);
      keyFrom(S, S14_TGT, Math.atan2(STUMP_N.x, STUMP_N.z) - 0.4, 1.8, 1.2, 1.6);
      const on = sm(-3, 2, lf); // window already glowing as the shot opens
      S.setVillage((i, n, pos) => (pos.distanceTo(v(STUMP_WIN)) < 0.5 ? on : 0));
      const n = STUMP_N, q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), n);
      const { curtain, windowGlow, sill, paw } = S.props;
      const o = v(STUMP_WIN);
      windowGlow.visible = curtain.visible = sill.visible = paw.visible = true;
      windowGlow.position.copy(o).addScaledVector(n, 0.012); windowGlow.quaternion.copy(q);
      (windowGlow.material as THREE.MeshBasicMaterial).color.setRGB(1.1 * on, 0.7 * on, 0.35 * on);
      curtain.position.copy(o).addScaledVector(n, 0.02); curtain.quaternion.copy(q); curtain.scale.setScalar(0.92);
      (curtain.material as THREE.MeshBasicMaterial).color.setScalar(0.2 + 0.72 * on);
      sill.position.set(o.x, 0.95, o.z).addScaledVector(n, 0.07); sill.quaternion.copy(q);
      // the paw slides out from under the curtain onto the sill, leaves the mushroom, withdraws
      const out = sm(16, 30, lf) - sm(40, 52, lf);
      // nearly upright and just right of the mushroom so the camera sees its face (toe beans + cuff), leaning out
      paw.position.copy(o).add(new THREE.Vector3(0, -0.1, 0)).addScaledVector(S14_T, 0.1).addScaledVector(n, 0.03 + 0.14 * out);
      paw.quaternion.copy(q).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.45, 0, -0.25)));
      paw.scale.setScalar(1.25);
      paw.visible = out > 0.02;
      const m = S.props.mushroom;
      m.group.visible = lf >= 14;
      const mo = Math.min(1, sm(16, 30, lf));
      m.group.position.copy(o).add(new THREE.Vector3(0.02, -0.19, 0)).addScaledVector(n, 0.04 + 0.13 * mo);
      if (lf >= 50) { // Willow has reached over the sill: it rides up in her paw
        const hp = S.bonePos("Willow", S14_HAND(S));
        m.group.position.lerp(new THREE.Vector3(hp.x, hp.y - 0.06, hp.z), sm(50, 55, lf));
      }
      m.set(f, 0.2 + 0.45 * sm(at("S14", EVENTS.giftMushroom) - 4, at("S14", EVENTS.giftMushroom) + 6, lf));
      // Pip leaves her paws as she reaches and hovers up by her shoulder, clear of her face
      const pg = DULL_GLOW + 0.05 * Math.exp(-(((lf - 34) / 7) ** 2));
      if (lf < 24) pipInPaws(S, f, pg, 0.03, 0, 0.04, 0.6);
      else {
        const nk = S.bonePos("Willow", "neck"), k = sm(24, 36, lf);
        const a = S.bonePos("Willow", "hand_L").add(S.bonePos("Willow", "hand_R")).multiplyScalar(0.5);
        const hov: V3 = [nk.x - S14_T.x * 0.22, nk.y + 0.42 + 0.03 * Math.sin(f * 0.3), nk.z - S14_T.z * 0.22];
        pipAt(S, lv([a.x, a.y + 0.03, a.z], hov, k), f, pg, { flap: lerp(0.25, 1.2, k), scale: 1.8, halo: 0.5, yaw: Math.atan2(STUMP_N.x, STUMP_N.z), tint: DULL_TINT });
      }
    } },

  { id: "S15", dark: true, time: 0.8, lanternKey: true, light: () => ({ fill: 0.2, cam: 2.0, camUp: -0.1, pip: 0.6 }),
    cam: (lf, S) => move(orbit(on(S, TB[0], TB[1] + 0.3, 0.85), 3.8, 0.2, 0.14, 34, 2.4), orbit(on(S, TB[0], TB[1] + 0.3, 0.95), 3.0, 0.15, 0.1, 32, 2.8), 0, dur("S15", 90))(lf),
    actors: { Willow: { at: [TB[0], NaNY, TB[1]], yaw: 0, perf: (p) => p.play(HOLD_CUPPED, { frames: 160 }),
      faces: [{ t: 0, e: "joy_1" }, { t: (ev("S15", "sip3", 66) + 8) / 30, e: "joy_3", b: 10 }],
      // carried at the chest, then the paws lift a little with Pip's hop and open as he goes
      tweak: (lf, pose) => { const R = S15_REL(); const hop = sm(R, R + 5, lf) - sm(R + 5, R + 14, lf); holdPose(pose, 1 - 0.5 * sm(R + 6, R + 24, lf), 0.06 * hop); } } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0); S.setCan(false);
      const { candle, jar, mushroom, threads } = S.props;
      candle.group.visible = jar.group.visible = mushroom.group.visible = true;
      const sips = [ev("S15", "sip1", 20), ev("S15", "sip2", 43), ev("S15", "sip3", 66)];
      // the gifts stand on a flat stepping-stone seated on the highest ground under it (nothing sinks into the moss)
      const sx = TB[0] - 0.03, sz = TB[1] + 0.56, slab = S.props.slab;
      const sy = Math.max(...[[0, 0], [0.55, 0], [-0.55, 0], [0, 0.3], [0, -0.3], [0.4, 0.2], [-0.4, 0.2], [0.4, -0.2], [-0.4, -0.2]].map(([dx, dz]) => S.groundAt(sx + dx, sz + dz, 1.8)));
      slab.visible = true; slab.position.set(sx, sy, sz); slab.rotation.set(0, 0, 0);
      const top = sy + 0.04;
      // each gift gives one sip: it dips a little as its thread leaves (stays soft so Pip is the brightest small thing)
      const giftK = (i: number) => 0.3 - 0.1 * sm(sips[i] - 6, sips[i] + 4, lf);
      candle.group.position.set(TB[0] - 0.46, top, TB[1] + 0.58); candle.set(f, giftK(0));
      jar.group.position.set(TB[0] + 0.4, top, TB[1] + 0.5); jar.set(f, giftK(1));
      mushroom.group.position.set(TB[0] + 0.02, top, TB[1] + 0.62); mushroom.set(f, giftK(2));
      // Pip brightens in three clear steps, one per sip (each lands ~4 f after its chime), with a small flash
      const step = sips.reduce((s, t) => s + sm(t + 1, t + 5, lf), 0);
      const flash = sips.reduce((s, t) => s + Math.exp(-(((lf - t - 3) / 3) ** 2)), 0);
      const R = S15_REL();
      const glow = Math.min(0.92, DULL_GLOW + 0.27 * step + 0.12 * flash + 0.05 * sm(R, R + 20, lf)); // three clear steps; G5: top step stays under clip
      // carried in the chest seat (attached to her chest, flutter + bob), then a take-off eased over ~8 f from where
      // he is: wings open, small hop, then out to her left first (clears the muzzle), then up past her ear
      const k = sm(R, R + 8, lf);
      const yw = S.cast.Willow.body.group.rotation.y;
      const side = 0.62 * sm(R + 4, R + 22, lf), fwd = 0.16 * k, up = 0.08 * k + 0.55 * sm(R + 16, R + 44, lf);
      pipHeld(S, f, glow, 0, 0.3 + 0.25 * step / 3, { off: [Math.cos(yw) * side + Math.sin(yw) * fwd, up, -Math.sin(yw) * side + Math.cos(yw) * fwd], fold: 1.0 * (1 - k), flap: lerp(0.18, 1.1, k), scale: lerp(1.2, 1.5, k), tint: lerp(DULL_TINT, 1, step / 3) });
      // a thread of light from each gift into Pip, arriving on its sip
      const pip = S.pip.model.position.clone();
      const from = [candle.group.position, jar.group.position, mushroom.group.position].map((p) => p.clone().add(new THREE.Vector3(0, 0.14, 0)));
      threads.forEach((th, i) => {
        const t = sips[i], u = sm(t - 12, t + 1, lf) + 0.4 * sm(t + 1, t + 8, lf); // head reaches Pip on the sip, tail follows in
        const kk = sm(t - 14, t - 10, lf) * (1 - sm(t + 4, t + 9, lf));
        th.set(from[i], pip, u, 0.9 * kk, f, 0.22);
      });
    } },

  // ============ BEAT 5: relight, supper, last wide ============
  { id: "S16", dark: true, time: 0.85, lanternKey: true, clearFg: 0.7, light: () => ({ fill: 0.5, rim: 3.0, pip: 2.5, pipRange: 2.5 }), // cool moon rim: Willow never a black cut-out
    cam: (lf, S) => { const D = dur("S16", 90), k = sm(5, D - 5, lf), g = S.groundAt(TB[0], TB[1]); return { pos: [TB[0] + 3.2, lerp(g + 1.4, 8.6, k), TB[1] + lerp(4.6, 7.8, k)], target: [TB[0] - 0.05, lerp(g + 1.2, 9.6, k), lerp(TB[1], -2.2, k)], fov: lerp(36, 42, k), bokeh: 1.2 }; },
    actors: { Willow: { at: [TB[0], NaNY, TB[1]], yaw: Math.PI - 0.2, perf: (p) => { p.play(RELEASE_UP, { frames: 60 }); p.play(LOOK_UP, { frames: 54 }); },
      faces: [{ t: 0, e: "joy_2" }, { t: 1.2, e: "pride_2", b: 10 }] } },
    update(S, lf, f) {
      S.setLamp(0); S.setVillage(() => 0);
      const u = sm(6, dur("S16", 90) - 2, lf);
      const r = 0.55 * (1 - u) + 0.12;
      const ang = u * Math.PI * 3.2;
      // climb on a column in front of the teacup tiers (z ~ TB+0.5, radius <= 0.67) and only cut in over the deck once above it
      const inK = sm(0.78, 1, u);
      const p: V3 = [lerp(TB[0], 12.8, u) + r * Math.sin(ang), lerp(S.groundAt(TB[0], TB[1]) + 1.2, 9.1, u), lerp(TB[1] + 0.5, -1.8, inK) + r * Math.cos(ang) * (1 - inK)];
      S.setCan(false);
      pipAt(S, p, f, 1.0, { flap: 1.6, yaw: ang + Math.PI / 2, pitch: -0.3, scale: 1.6, halo: 0.5 });
    } },

  { id: "S17", time: 0.9, cam: move(orbit([12.8, 10.3, -3], 9.5, 0.15, -0.05, 34, 1.2), orbit([12.8, 10.3, -3], 7.2, 0.12, -0.04, 32, 1.4), 0, 60),
    update(S, lf, f) {
      const ign = at("S17", EVENTS.lampIgnites), peak = at("S17", EVENTS.bloomPeak);
      S.setLamp(sm(ign - 2, ign + 2, lf), 0.42 * Math.exp(-(((lf - peak) / 6) ** 2)), 0.08);
      S.setVillage(() => 0);
      const u = sm(0, ign - 8, lf), m = sm(ign - 10, ign, lf);
      // fly up to the glass front (lamp radius ~1.11 m) and dissolve into light against it
      pipAt(S, [lerp(12.95, 12.8, u), lerp(9.0, 10.15, u), lerp(-1.4, -1.8, u)], f, 0.9 + 0.1 * u, { flap: 1.4, scale: lerp(1.6, 1.1, u) * (1 - 0.85 * m), pitch: -0.2, fold: m, halo: 1 + 4 * m });
      S.pip.model.visible = lf < ign + 1;
    } },

  { id: "S18", time: 1, grade: { exposure: 1.38, gamma: 1.2, lift: 0.04, sat: 1.2 }, light: () => ({ fill: 1.1 }), cam: (lf) => move({ ...WIDE, pos: [-27, 5.0, 33], fov: 42 }, { ...WIDE, pos: [-34, 4.8, 40], fov: 46 }, 0, dur("S18", 90))(lf),
    update(S, lf, f) {
      S.setLamp(1, 0, 0.55);
      mothOnLamp(S, 0.6, f);
      const ons = EVENTS.windowsOn;
      S.setVillage((i) => { const ev = ons[i % ons.length] + Math.floor(i / ons.length) * 2; return sm(ev, ev + 4, f); });
    } },

  { id: "S19", time: 1, interior: true, light: () => ({ fill: 1.5, fillColor: "#ffd2a0", ground: "#8a5c40", cam: 1.1, camColor: "#ffd9b0" }), // warm ambient, lantern glass untouched
    // lead-in: the lantern's warm glint on the teapot (10-14 f), then ease back to the three around the table
    cam: (lf) => {
      const k = sm(0, 90, lf), b = sm(10, 42, lf);
      const wide: CamKey = { pos: [lerp(2.04, 1.7, k), lerp(2.85, 2.75, k), lerp(-3.75, -4.0, k)], target: [lerp(-0.3, -0.12, k), 2.3, -8.45], fov: 47, bokeh: 2.0 };
      const close: CamKey = { pos: wide.pos, target: [S19_POT[0], S19_POT[1] + 0.25, S19_POT[2]], fov: 33, bokeh: 2.2 };
      const foc = lf < 60 ? lerp(5.5, 5.0, b) : lerp(5.0, 5.4, sm(60, 80, lf));
      const c = move(close, wide, 10, 42)(lf);
      return { ...c, focus: foc };
    },
    actors: {
      Tansy: { at: [-1.25, 0.79, -8.3], yaw: yawTo([-1.25, -8.3], [-0.19, -8.13]) - 0.25, perf: (p) => { p.play(clip(90), { frames: 45 }); p.play(HAPPY_BOUNCE, { frames: 40 }); p.play(clip(90), { frames: 30 }); },
        faces: [{ t: 0, e: "politeness_2" }, { t: 1.5, e: "joy_3", b: 6 }] },
      Willow: { at: [-0.85, 0.79, -9.0], yaw: yawTo([-0.85, -9.0], [-0.19, -8.13]) + 0.25, perf: (p) => { p.play(clip(90), { frames: 20 }); p.play(HAPPY_BOUNCE, { frames: 40 }); p.play(clip(90), { frames: 60 }); },
        faces: [{ t: 0, e: "joy_2" }, { t: 0.8, e: "joy_4", b: 6 }, { t: 2.2, e: "joy_2", b: 8 }] },
      Elder_Bramble: { at: [0.62, 0.79, -8.6], yaw: yawTo([0.62, -8.6], [-0.19, -8.13]) + 0.25, perf: (p) => { p.play(clip(90), { frames: 30 }); p.play(clip(61)); p.play(clip(90), { frames: 60 }); },
        faces: [{ t: 0, e: "pride_1" }, { t: 1.4, e: "joy_2", b: 8 }] },
    },
    update(S, lf, f) {
      S.setLamp(1, 0, 0.75); S.setVillage(() => 0.05); S.setCan(false); // G5: hanging lantern + sconces ~0.1 lower
      const food = S.props.food; food.visible = true; food.position.set(-0.19, 1.5, -8.13);
      pipAt(S, [-0.1, 2.05, -8.3], f, 0.75, { flap: 0.9, halo: 0.35 });
      // warm glint of the lantern light on the pot (toward the lead-in camera), fades as we pull back
      const gl = S.props.glint;
      gl.visible = true;
      gl.position.set(S19_POT[0] + 0.07, S19_POT[1] + 0.09, S19_POT[2] + 0.1);
      gl.material.opacity = 0.55 * (1 - 0.8 * sm(14, 40, lf)) * (0.85 + 0.15 * Math.sin(f * 0.6));
      gl.scale.setScalar(0.035 + 0.006 * Math.sin(f * 0.37));
    } },

  { id: "S20", time: 1, grade: { exposure: 1.38, gamma: 1.2, lift: 0.04, sat: 1.2 }, light: () => ({ fill: 1.1 }),
    // slow push-in over the whole 5 s
    cam: move({ ...WIDE, pos: [-36.5, 5.0, 43], fov: 47 }, { ...WIDE, pos: [-32, 4.75, 37.5], fov: 45 }, 0, 150),
    update(S, lf, f) {
      S.setLamp(1, 0, 0.9); mothOnLamp(S, 0.6, f); S.setVillage(() => lerp(0.85, 0.7, sm(40, 130, lf))); // G5: push-in enlarges the lights // G5: village lights 0.9x
      const ff = S.props.fireflies; ff.group.visible = true; ff.set(f, 1);
    } },
];

// QA only: side camera on Willow's chest for the hug/carry shots (keep false)
const SIDE_TEST = false;
if (SIDE_TEST) for (const s of SHOTS) if (["S10", "S11", "S15"].includes(s.id)) {
  s.clearFg = undefined;
  s.cam = (lf, S) => { const c = chestPt(S, [0, 1.02, 0.25]), a = S.cast.Willow.body.group.rotation.y - Math.PI / 2; return { pos: [c.x + Math.sin(a) * 1.7, c.y + 0.05, c.z + Math.cos(a) * 1.7], target: [c.x, c.y, c.z], fov: 40, bokeh: 0.2, focus: 1.7 }; };
}
export const shotDef = (id: string) => SHOTS.find((s) => s.id === id)!;
void WALK; void LOOK_UP; void STRIDE;
