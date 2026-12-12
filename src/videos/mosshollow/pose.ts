// Mosshollow body solver: drives a cast GLB skeleton (mosshollow_rig.py: hips / spine1 / spine2 / chest / neck / head,
// upperarm / forearm / hand, thigh / shin / foot / toe, sec_<chain>_<i>) from a Pebble BodyPose, so every clip in
// ./anim (copied from src/videos/pebble/anim) plays on Willow, Elder Bramble and Tansy unchanged.
// Retargeted from PebbleChar.update (src/videos/pebble/rig.ts). Differences: rest measurements come from the skeleton
// itself (no exported meta), and the cast has mitten paws, so finger curls / spread / thumb are ignored.
// Character space: metres, Y up, +Z = the way the character faces, +X = the character's LEFT.
import * as THREE from "three";
import type { CharInfo } from "./anim/core";

export type V3 = [number, number, number];
export type Curl = [number, number, number, number]; // thumb, f1, f2, f3 (0 open .. 1 fist)
export type BodyPose = {
  pos: V3; facing: number;
  hipOff?: V3; hipRot?: V3; spineRot?: V3; headRot?: V3;
  /** whole-body volume-preserving squash (1 = none, <1 squash, >1 stretch) from the feet */
  squash?: number;
  handL: V3; handR: V3; elbowL?: V3; elbowR?: V3;
  handDirL?: V3; handDirR?: V3; thumbL?: V3; thumbR?: V3;
  curlL?: Curl; curlR?: Curl; spreadL?: number; spreadR?: number;
  footL: V3; footR: V3; kneeL?: V3; kneeR?: V3;
  footPitchL?: number; footPitchR?: number; footYawL?: number; footYawR?: number; toeL?: number; toeR?: number;
  sec?: Record<string, V3[]>;
  morph?: Record<string, number>;
  /** hand targets (and elbow poles) in CHARACTER space instead of chest space */
  handsRootL?: boolean; handsRootR?: boolean;
  /** whole-body rotation (euler x pitch forward, y, z roll) about a pivot at height tumbleY (default hip height) */
  tumble?: V3; tumbleY?: number;
};

const vec = (a: V3) => new THREE.Vector3(a[0], a[1], a[2]);
const _e = new THREE.Euler();
const eul = (a: V3 | undefined, k = 1) => new THREE.Quaternion().setFromEuler(_e.set((a?.[0] ?? 0) * k, (a?.[1] ?? 0) * k, (a?.[2] ?? 0) * k, "YXZ"));

/** analytic two-bone IK: returns [joint, end]; end pulled in when out of reach; pole = point the joint bends toward */
export const solve2 = (A: THREE.Vector3, C: THREE.Vector3, P: THREE.Vector3, l1: number, l2: number): [THREE.Vector3, THREE.Vector3] => {
  const dir = C.clone().sub(A); let d = dir.length();
  if (d < 1e-6) { dir.set(0, -1, 0); d = 1e-6; } else dir.divideScalar(d);
  const dc = Math.min(Math.max(d, Math.abs(l1 - l2) + 1e-3), l1 + l2 - 1e-4);
  const end = A.clone().addScaledVector(dir, dc);
  const a = (l1 * l1 - l2 * l2 + dc * dc) / (2 * dc), h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  const perp = P.clone().sub(A); perp.addScaledVector(dir, -perp.dot(dir));
  if (perp.lengthSq() < 1e-9) perp.set(0, 0, 1).addScaledVector(dir, -dir.z);
  perp.normalize();
  return [A.clone().addScaledVector(dir, a).addScaledVector(perp, h), end];
};

/** rotation taking frame (a0, b0) onto (a1, b1) (a = primary axis, b = secondary, both re-orthogonalised) */
const alignFrames = (a0: THREE.Vector3, b0: THREE.Vector3, a1: THREE.Vector3, b1: THREE.Vector3) => {
  const x0 = a0.clone().normalize(), y0 = b0.clone().addScaledVector(x0, -b0.dot(x0)).normalize(), z0 = new THREE.Vector3().crossVectors(x0, y0);
  const x1 = a1.clone().normalize(), y1 = b1.clone().addScaledVector(x1, -b1.dot(x1)).normalize(), z1 = new THREE.Vector3().crossVectors(x1, y1);
  const M0 = new THREE.Matrix4().makeBasis(x0, y0, z0), M1 = new THREE.Matrix4().makeBasis(x1, y1, z1);
  return new THREE.Quaternion().setFromRotationMatrix(M1.multiply(M0.transpose()));
};

type Rest = { lq: THREE.Quaternion; lp: THREE.Vector3; cq: THREE.Quaternion; cp: THREE.Vector3; cm: THREE.Matrix4 };
const BODY = ["hips", "spine1", "spine2", "chest", "neck", "head",
  ...["L", "R"].flatMap((s) => ["upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"].map((b) => `${b}_${s}`))];

export class CastBody {
  /** world placement (pos, facing, squash); the model is its only child */
  readonly group = new THREE.Group();
  readonly bones: Record<string, THREE.Bone> = {};
  readonly rest: Record<string, Rest> = {};
  readonly restDir: Record<string, THREE.Vector3> = {};
  readonly secChains: Record<string, string[]> = {};
  readonly info: CharInfo;
  private shoulderY: number;
  private hipY: number;

  constructor(readonly model: THREE.Object3D) {
    this.group.add(model);
    model.traverse((o) => {
      if ((o as THREE.Bone).isBone) this.bones[o.userData.name || o.name] = o as THREE.Bone;
    });
    for (const n of BODY) if (!this.bones[n]) throw new Error(`CastBody: ${model.name} has no bone ${n}`);
    this.group.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(this.group.matrixWorld).invert();
    for (const [n, b] of Object.entries(this.bones)) {
      const cm = new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld);
      const cp = new THREE.Vector3(), cq = new THREE.Quaternion(), cs = new THREE.Vector3();
      cm.decompose(cp, cq, cs);
      this.rest[n] = { lq: b.quaternion.clone(), lp: b.position.clone(), cq, cp, cm };
    }
    for (const [n, b] of Object.entries(this.bones)) {
      const ch = b.children.find((c) => (c as THREE.Bone).isBone && !/^sec_/.test(c.name)) as THREE.Bone | undefined;
      const chName = ch ? ch.userData.name || ch.name : null;
      const tip = chName && this.rest[chName] ? this.rest[chName].cp : this.rest[n].cp.clone().add(new THREE.Vector3(0, 1, 0).applyQuaternion(this.rest[n].cq).multiplyScalar(0.05));
      this.restDir[n] = tip.clone().sub(this.rest[n].cp).normalize();
      const m = /^sec_(.+)_(\d+)$/.exec(n);
      if (m) (this.secChains[m[1]] = this.secChains[m[1]] ?? [])[+m[2]] = n;
    }
    // Rest measurements (Pebble reads these from exported meta; here they come from the joints and the mesh bounds).
    const P = (n: string) => this.rest[n].cp;
    const box = new THREE.Box3();
    model.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || m.userData.isInk) return;
      m.geometry.computeBoundingBox();
      box.union(m.geometry.boundingBox!.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld)));
    });
    const H = box.max.y;
    const headBase = P("head").y;
    const ua = P("upperarm_L").distanceTo(P("forearm_L")), fa = P("forearm_L").distanceTo(P("hand_L"));
    const th = P("thigh_L").distanceTo(P("shin_L")), sh = P("shin_L").distanceTo(P("foot_L"));
    this.shoulderY = P("upperarm_L").y;
    this.hipY = P("hips").y;
    this.info = {
      H, hipY: this.hipY, sx: P("upperarm_L").x, shY: this.shoulderY, hx: P("thigh_L").x,
      ankle: P("foot_L").y, ua, fa, th, sh, arm: ua + fa, leg: th + sh,
      // head centre: the cast heads are big spheres sitting on the head joint
      headY: headBase + (H - headBase) * 0.45,
    };
  }

  private rootQ() { return this.group.getWorldQuaternion(new THREE.Quaternion()); }
  private setWorldQ(name: string, qw: THREE.Quaternion) {
    const b = this.bones[name];
    const pq = b.parent!.getWorldQuaternion(new THREE.Quaternion());
    b.quaternion.copy(pq.invert().multiply(qw));
    b.updateWorldMatrix(false, false);
  }
  private restWorldQ(name: string) {
    const b = this.bones[name];
    return b.parent!.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[name].lq);
  }
  private boneWorldPos(name: string) { return this.bones[name].getWorldPosition(new THREE.Vector3()); }
  /** character-rest-space point carried by bone `name`'s current transform -> world */
  carried(name: string, p: V3) {
    const m = new THREE.Matrix4().copy(this.rest[name].cm).invert();
    return vec(p).applyMatrix4(m).applyMatrix4(this.bones[name].matrixWorld);
  }
  charToWorld(p: V3) { return vec(p).applyMatrix4(this.group.matrixWorld); }

  update(p: BodyPose) {
    const g = this.group;
    g.position.set(p.pos[0], p.pos[1], p.pos[2]);
    g.rotation.set(0, p.facing, 0);
    if (p.tumble && (p.tumble[0] || p.tumble[1] || p.tumble[2])) {
      const piv = p.tumbleY ?? this.hipY;
      const qf = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), p.facing);
      const q = qf.clone().multiply(eul(p.tumble));
      g.quaternion.copy(q);
      const a = new THREE.Vector3(0, piv, 0).applyQuaternion(qf), b = new THREE.Vector3(0, piv, 0).applyQuaternion(q);
      g.position.add(a.sub(b));
    }
    const s = p.squash ?? 1;
    g.scale.set(1 / Math.sqrt(s), s, 1 / Math.sqrt(s));
    g.updateMatrixWorld(true);
    const RQ = this.rootQ();
    for (const [n, b] of Object.entries(this.bones)) { b.quaternion.copy(this.rest[n].lq); b.position.copy(this.rest[n].lp); }
    this.model.updateMatrixWorld(true);
    // ---- FK trunk (character-space deltas, accumulated down the chain)
    const D: Record<string, THREE.Quaternion> = {};
    const fk = (n: string, parentD: THREE.Quaternion | null, dl: THREE.Quaternion) => {
      const Dn = parentD ? parentD.clone().multiply(dl) : dl.clone();
      D[n] = Dn;
      this.setWorldQ(n, RQ.clone().multiply(Dn).multiply(this.rest[n].cq));
    };
    if (p.hipOff) {
      const hb = this.bones.hips, c = this.rest.hips.cp;
      const w = this.charToWorld([c.x + p.hipOff[0], c.y + p.hipOff[1], c.z + p.hipOff[2]]);
      hb.parent!.updateWorldMatrix(true, false);
      hb.position.copy(hb.parent!.worldToLocal(w)); hb.updateWorldMatrix(false, false);
    }
    fk("hips", null, eul(p.hipRot));
    fk("spine1", D.hips, eul(p.spineRot, 0.3));
    fk("spine2", D.spine1, eul(p.spineRot, 0.35));
    fk("chest", D.spine2, eul(p.spineRot, 0.35));
    fk("neck", D.chest, eul(p.headRot, 0.35));
    fk("head", D.neck, eul(p.headRot, 0.65));
    this.model.updateMatrixWorld(true);
    const { ua: lUA, fa: lFA, th: lTH, sh: lSH } = this.info;
    // ---- arms
    for (const side of ["L", "R"] as const) {
      const ua = `upperarm_${side}`, fa = `forearm_${side}`, hd = `hand_${side}`;
      const A = this.boneWorldPos(ua);
      const inRoot = side === "L" ? p.handsRootL : p.handsRootR;
      const target = side === "L" ? p.handL : p.handR;
      const C = inRoot ? this.charToWorld(target) : this.carried("chest", target);
      const sgn = side === "L" ? 1 : -1;
      const poleC = (side === "L" ? p.elbowL : p.elbowR) ?? [sgn * 0.5, this.shoulderY - 0.2, -0.4];
      const P = inRoot ? this.charToWorld(poleC) : this.carried("chest", poleC);
      const [J, E] = solve2(A, C, P, lUA, lFA);
      const bend = J.clone().sub(A.clone().lerp(E, 0.5));
      const chestQ = this.bones.chest.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest.chest.cq.clone().invert());
      if (bend.lengthSq() < 1e-8) bend.copy(new THREE.Vector3(0, 0, -1).applyQuaternion(chestQ));
      const parentDelta = this.bones[ua].parent!.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest.chest.cq.clone().invert());
      let d0 = this.restDir[ua].clone().applyQuaternion(parentDelta), b0 = this.restBend(ua, fa, hd, -1).applyQuaternion(parentDelta);
      let R = alignFrames(d0, b0, J.clone().sub(A), bend);
      this.setWorldQ(ua, R.multiply(this.restWorldQ(ua)));
      const upQ = this.bones[ua].getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[ua].cq.clone().invert());
      d0 = this.restDir[fa].clone().applyQuaternion(upQ); b0 = this.restBend(ua, fa, hd, -1).applyQuaternion(upQ);
      R = alignFrames(d0, b0, E.clone().sub(J), bend);
      this.setWorldQ(fa, R.multiply(this.restWorldQ(fa)));
      // mitten paws follow the forearm (no finger bones); an explicit handDir aims the paw
      const hdir = side === "L" ? p.handDirL : p.handDirR;
      if (hdir) {
        const foreQ = this.bones[fa].getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[fa].cq.clone().invert());
        const want = vec(hdir).applyQuaternion(chestQ);
        const cur = this.restDir[hd].clone().applyQuaternion(foreQ);
        const dq = new THREE.Quaternion().setFromUnitVectors(cur.normalize(), want.normalize());
        this.setWorldQ(hd, dq.multiply(this.restWorldQ(hd)));
      } else {
        // Mitten paws carry props (Bramble's cane, Tansy's paddle, Willow's oil can): mostly keep the rest orientation
        // relative to the chest so props stay upright instead of swinging up behind like a tail; 30% follows the forearm.
        const held = chestQ.clone().multiply(this.rest[hd].cq);
        this.setWorldQ(hd, held.slerp(this.restWorldQ(hd), 0.3));
      }
    }
    // ---- legs
    for (const side of ["L", "R"] as const) {
      const tb = `thigh_${side}`, sb = `shin_${side}`, fb = `foot_${side}`, toe = `toe_${side}`;
      const A = this.boneWorldPos(tb);
      const foot = side === "L" ? p.footL : p.footR;
      const C = this.charToWorld(foot);
      const kp = (side === "L" ? p.kneeL : p.kneeR) ?? [foot[0], this.hipY * 0.6, foot[2] + 0.8];
      const [J, E] = solve2(A, C, this.charToWorld(kp), lTH, lSH);
      const bend = J.clone().sub(A.clone().lerp(E, 0.5));
      if (bend.lengthSq() < 1e-8) bend.set(0, 0, 1).applyQuaternion(RQ);
      const hipsQ = this.bones.hips.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest.hips.cq.clone().invert());
      let d0 = this.restDir[tb].clone().applyQuaternion(hipsQ), b0 = this.restBend(tb, sb, fb, 1).applyQuaternion(hipsQ);
      let R = alignFrames(d0, b0, J.clone().sub(A), bend);
      this.setWorldQ(tb, R.multiply(this.restWorldQ(tb)));
      const thQ = this.bones[tb].getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[tb].cq.clone().invert());
      d0 = this.restDir[sb].clone().applyQuaternion(thQ); b0 = this.restBend(tb, sb, fb, 1).applyQuaternion(thQ);
      R = alignFrames(d0, b0, E.clone().sub(J), bend);
      this.setWorldQ(sb, R.multiply(this.restWorldQ(sb)));
      const pitch = (side === "L" ? p.footPitchL : p.footPitchR) ?? 0, yaw = (side === "L" ? p.footYawL : p.footYawR) ?? 0;
      this.setWorldQ(fb, RQ.clone().multiply(eul([pitch, yaw, 0])).multiply(this.rest[fb].cq));
      const tbend = (side === "L" ? p.toeL : p.toeR) ?? 0;
      this.setWorldQ(toe, RQ.clone().multiply(eul([pitch + tbend, yaw, 0])).multiply(this.rest[toe].cq));
    }
    // ---- secondary chains (scarf, shawl, cape, tail, ears)
    if (p.sec) for (const [ch, angs] of Object.entries(p.sec)) {
      const names = this.secChains[ch]; if (!names) continue;
      names.forEach((n, i) => {
        const a = angs[i] ?? angs[angs.length - 1];
        const dq = RQ.clone().multiply(eul(a)).multiply(RQ.clone().invert());
        this.setWorldQ(n, dq.multiply(this.restWorldQ(n)));
      });
    }
    this.model.updateMatrixWorld(true);
  }

  /** Rest bend direction of a limb (character space): the side the middle joint sticks out to, perpendicular to the
   *  root->end line. The cast is modelled with bent elbows and knees, so the rest frame is defined by the real bend
   *  (fallback: -z for elbows, +z for knees, as in Pebble). */
  private bendCache = new Map<string, THREE.Vector3>();
  private restBend(a: string, b: string, c: string, fallbackZ: number) {
    let v = this.bendCache.get(a);
    if (!v) {
      const A = this.rest[a].cp, B = this.rest[b].cp, C = this.rest[c].cp;
      const dir = C.clone().sub(A).normalize();
      v = B.clone().sub(A.clone().lerp(C, 0.5));
      v.addScaledVector(dir, -v.dot(dir));
      if (v.length() < 0.01 * A.distanceTo(C)) v.set(0, 0, fallbackZ).addScaledVector(dir, -dir.z * fallbackZ);
      v.normalize();
      this.bendCache.set(a, v);
    }
    return v.clone();
  }
}
