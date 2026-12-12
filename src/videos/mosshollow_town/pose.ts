import * as THREE from "three";

export type V3 = [number, number, number];

export type TownPose = {
  pos: V3;
  facing: number;
  hipOff?: V3;
  hipRot?: V3;
  spineRot?: V3;
  headRot?: V3;
  squash?: number;
  tumble?: V3;
  tumbleY?: number;
  /** Hand targets in chest rest space (absolute or delta added to rest hand). */
  handL?: V3;
  handR?: V3;
  armDeltaL?: V3;
  armDeltaR?: V3;
  elbowL?: V3;
  elbowR?: V3;
  handDirL?: V3;
  handDirR?: V3;
  handRotL?: V3;
  handRotR?: V3;
  handsRootL?: boolean;
  handsRootR?: boolean;
  /** Foot targets in character space (absolute or delta added to rest foot). */
  footL?: V3;
  footR?: V3;
  footDeltaL?: V3;
  footDeltaR?: V3;
  kneeL?: V3;
  kneeR?: V3;
  footPitchL?: number;
  footPitchR?: number;
  footYawL?: number;
  footYawR?: number;
  footRollL?: number;
  footRollR?: number;
  toeL?: number;
  toeR?: number;
  /** Convenience drives for single SUPPORT tail bone or HERO sec_tail chain. */
  tailRot?: V3;
  /** Wing bone rotations (Umber wing_L/R, Xyla wing_top_L/R & wing_bot_L/R). */
  wingRot?: { L?: V3; R?: V3; topL?: V3; topR?: V3; botL?: V3; botR?: V3 };
  /** Exact planted-foot ground scroll speed (m/s) computed by walkPose so feet never slide. */
  trackSpeed?: number;
  /** Optional v3 grip curl [0..1] for thumb + fingers, jaw openness [0..1], and eye aim [yaw, pitch] radians. */
  sec?: Record<string, V3[]>;
};

export type TownCharInfo = {
  H: number;
  hipY: number;
  sx: number;
  shY: number;
  hx: number;
  ankle: number;
  uaL: number;
  faL: number;
  uaR: number;
  faR: number;
  thL: number;
  shL: number;
  thR: number;
  shR: number;
  arm: number;
  leg: number;
  headY: number;
  restHandL: V3;
  restHandR: V3;
  restFootL: V3;
  restFootR: V3;
};

const vec = (a: V3) => new THREE.Vector3(a[0], a[1], a[2]);
const _e = new THREE.Euler();
const eul = (a: V3 | undefined, k = 1) =>
  new THREE.Quaternion().setFromEuler(_e.set((a?.[0] ?? 0) * k, (a?.[1] ?? 0) * k, (a?.[2] ?? 0) * k, "YXZ"));

export const solve2 = (A: THREE.Vector3, C: THREE.Vector3, P: THREE.Vector3, l1: number, l2: number): [THREE.Vector3, THREE.Vector3] => {
  const dir = C.clone().sub(A);
  let d = dir.length();
  if (d < 1e-6) {
    dir.set(0, -1, 0);
    d = 1e-6;
  } else {
    dir.divideScalar(d);
  }
  const dc = Math.min(Math.max(d, Math.abs(l1 - l2) + 1e-3), l1 + l2 - 1e-4);
  const end = A.clone().addScaledVector(dir, dc);
  const a = (l1 * l1 - l2 * l2 + dc * dc) / (2 * dc);
  const h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  const perp = P.clone().sub(A);
  perp.addScaledVector(dir, -perp.dot(dir));
  if (perp.lengthSq() < 1e-9) perp.set(0, 0, 1).addScaledVector(dir, -dir.z);
  perp.normalize();
  return [A.clone().addScaledVector(dir, a).addScaledVector(perp, h), end];
};

const alignFrames = (a0: THREE.Vector3, b0: THREE.Vector3, a1: THREE.Vector3, b1: THREE.Vector3) => {
  const x0 = a0.clone().normalize();
  const y0 = b0.clone().addScaledVector(x0, -b0.dot(x0)).normalize();
  const z0 = new THREE.Vector3().crossVectors(x0, y0);
  const x1 = a1.clone().normalize();
  const y1 = b1.clone().addScaledVector(x1, -b1.dot(x1)).normalize();
  const z1 = new THREE.Vector3().crossVectors(x1, y1);
  const M0 = new THREE.Matrix4().makeBasis(x0, y0, z0);
  const M1 = new THREE.Matrix4().makeBasis(x1, y1, z1);
  return new THREE.Quaternion().setFromRotationMatrix(M1.multiply(M0.transpose()));
};

type Rest = { lq: THREE.Quaternion; lp: THREE.Vector3; cq: THREE.Quaternion; cp: THREE.Vector3; cm: THREE.Matrix4 };
const CORE = [
  "hips", "spine1", "chest", "neck", "head",
  ...["L", "R"].flatMap((s) => ["upperarm", "forearm", "hand", "thigh", "shin", "foot"].map((b) => `${b}_${s}`)),
];

export class TownBody {
  readonly group = new THREE.Group();
  readonly bones: Record<string, THREE.Bone> = {};
  readonly rest: Record<string, Rest> = {};
  readonly restDir: Record<string, THREE.Vector3> = {};
  readonly secChains: Record<string, string[]> = {};
  readonly info: TownCharInfo;
  private shoulderY: number;
  private hipY: number;
  private bendCache = new Map<string, THREE.Vector3>();

  constructor(readonly model: THREE.Object3D) {
    this.group.add(model);
    model.traverse((o) => {
      if ((o as THREE.Bone).isBone) this.bones[o.userData.name || o.name] = o as THREE.Bone;
      const m = o as THREE.Mesh;
      if (m.isMesh) m.frustumCulled = false;
    });
    for (const n of CORE) if (!this.bones[n]) throw new Error(`TownBody: ${model.name} has no bone ${n}`);
    this.group.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(this.group.matrixWorld).invert();
    for (const [n, b] of Object.entries(this.bones)) {
      const cm = new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld);
      const cp = new THREE.Vector3();
      const cq = new THREE.Quaternion();
      const cs = new THREE.Vector3();
      cm.decompose(cp, cq, cs);
      this.rest[n] = { lq: b.quaternion.clone(), lp: b.position.clone(), cq, cp, cm };
    }
    for (const [n, b] of Object.entries(this.bones)) {
      const ch = b.children.find((c) => (c as THREE.Bone).isBone && !/^sec_/.test(c.name) && !/^socket_/.test(c.name)) as THREE.Bone | undefined;
      const chName = ch ? ch.userData.name || ch.name : null;
      const tip = chName && this.rest[chName]
        ? this.rest[chName].cp
        : this.rest[n].cp.clone().add(new THREE.Vector3(0, 1, 0).applyQuaternion(this.rest[n].cq).multiplyScalar(0.05));
      this.restDir[n] = tip.clone().sub(this.rest[n].cp).normalize();
      const m = /^sec_(.+)_(\d+)$/.exec(n);
      if (m) (this.secChains[m[1]] = this.secChains[m[1]] ?? [])[+m[2]] = n;
    }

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
    const uaL = P("upperarm_L").distanceTo(P("forearm_L"));
    const faL = P("forearm_L").distanceTo(P("hand_L"));
    const uaR = P("upperarm_R").distanceTo(P("forearm_R"));
    const faR = P("forearm_R").distanceTo(P("hand_R"));
    const thL = P("thigh_L").distanceTo(P("shin_L"));
    const shL = P("shin_L").distanceTo(P("foot_L"));
    const thR = P("thigh_R").distanceTo(P("shin_R"));
    const shR = P("shin_R").distanceTo(P("foot_R"));
    this.shoulderY = P("upperarm_L").y;
    this.hipY = P("hips").y;
    const v3 = (v: THREE.Vector3): V3 => [v.x, v.y, v.z];
    this.info = {
      H,
      hipY: this.hipY,
      sx: P("upperarm_L").x,
      shY: this.shoulderY,
      hx: P("thigh_L").x,
      ankle: 0.5 * (P("foot_L").y + P("foot_R").y),
      uaL, faL, uaR, faR, thL, shL, thR, shR,
      arm: 0.5 * (uaL + faL + uaR + faR),
      leg: 0.5 * (thL + shL + thR + shR),
      headY: headBase + (H - headBase) * 0.45,
      restHandL: v3(P("hand_L")),
      restHandR: v3(P("hand_R")),
      restFootL: v3(P("foot_L")),
      restFootR: v3(P("foot_R")),
    };
  }

  private rootQ() { return this.group.getWorldQuaternion(new THREE.Quaternion()); }

  private setWorldQ(name: string, qw: THREE.Quaternion) {
    const b = this.bones[name];
    if (!b) return;
    const pq = b.parent!.getWorldQuaternion(new THREE.Quaternion());
    b.quaternion.copy(pq.invert().multiply(qw));
    b.updateWorldMatrix(false, false);
  }

  private restWorldQ(name: string) {
    const b = this.bones[name];
    return b.parent!.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[name].lq);
  }

  private boneWorldPos(name: string) { return this.bones[name].getWorldPosition(new THREE.Vector3()); }

  carried(name: string, p: V3) {
    const m = new THREE.Matrix4().copy(this.rest[name].cm).invert();
    return vec(p).applyMatrix4(m).applyMatrix4(this.bones[name].matrixWorld);
  }

  charToWorld(p: V3) { return vec(p).applyMatrix4(this.group.matrixWorld); }

  update(p: TownPose) {
    const g = this.group;
    g.position.set(p.pos[0], p.pos[1], p.pos[2]);
    g.rotation.set(0, p.facing, 0);
    if (p.tumble && (p.tumble[0] || p.tumble[1] || p.tumble[2])) {
      const piv = p.tumbleY ?? this.hipY;
      const qf = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), p.facing);
      const q = qf.clone().multiply(eul(p.tumble));
      g.quaternion.copy(q);
      const a = new THREE.Vector3(0, piv, 0).applyQuaternion(qf);
      const b = new THREE.Vector3(0, piv, 0).applyQuaternion(q);
      g.position.add(a.sub(b));
    }
    const s = p.squash ?? 1;
    g.scale.set(1 / Math.sqrt(s), s, 1 / Math.sqrt(s));
    g.updateMatrixWorld(true);
    const RQ = this.rootQ();

    for (const [n, b] of Object.entries(this.bones)) {
      b.quaternion.copy(this.rest[n].lq);
      b.position.copy(this.rest[n].lp);
    }
    this.model.updateMatrixWorld(true);

    // ---- FK trunk (works with or without spine2)
    const D: Record<string, THREE.Quaternion> = {};
    const fk = (n: string, parentD: THREE.Quaternion | null, dl: THREE.Quaternion) => {
      const Dn = parentD ? parentD.clone().multiply(dl) : dl.clone();
      D[n] = Dn;
      this.setWorldQ(n, RQ.clone().multiply(Dn).multiply(this.rest[n].cq));
    };
    if (p.hipOff) {
      const hb = this.bones.hips;
      const c = this.rest.hips.cp;
      const w = this.charToWorld([c.x + p.hipOff[0], c.y + p.hipOff[1], c.z + p.hipOff[2]]);
      hb.parent!.updateWorldMatrix(true, false);
      hb.position.copy(hb.parent!.worldToLocal(w));
      hb.updateWorldMatrix(false, false);
    }
    fk("hips", null, eul(p.hipRot));
    if (this.bones.spine2) {
      fk("spine1", D.hips, eul(p.spineRot, 0.3));
      fk("spine2", D.spine1, eul(p.spineRot, 0.35));
      fk("chest", D.spine2, eul(p.spineRot, 0.35));
    } else {
      fk("spine1", D.hips, eul(p.spineRot, 0.48));
      fk("chest", D.spine1, eul(p.spineRot, 0.52));
    }
    fk("neck", D.chest, eul(p.headRot, 0.35));
    fk("head", D.neck, eul(p.headRot, 0.65));
    this.model.updateMatrixWorld(true);

    const chestQ = this.bones.chest.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest.chest.cq.clone().invert());

    // ---- arms (per-side bone lengths + rest-relative armDelta support)
    for (const side of ["L", "R"] as const) {
      const ua = `upperarm_${side}`, fa = `forearm_${side}`, hd = `hand_${side}`;
      const lUA = side === "L" ? this.info.uaL : this.info.uaR;
      const lFA = side === "L" ? this.info.faL : this.info.faR;
      const restH = side === "L" ? this.info.restHandL : this.info.restHandR;
      const armDelta = side === "L" ? p.armDeltaL : p.armDeltaR;
      const explicit = side === "L" ? p.handL : p.handR;
      const target: V3 = explicit ?? (armDelta ? [restH[0] + armDelta[0], restH[1] + armDelta[1], restH[2] + armDelta[2]] : restH);
      const A = this.boneWorldPos(ua);
      const inRoot = side === "L" ? p.handsRootL : p.handsRootR;
      const C = inRoot ? this.charToWorld(target) : this.carried("chest", target);
      const sgn = side === "L" ? 1 : -1;
      const poleC = (side === "L" ? p.elbowL : p.elbowR) ?? [sgn * (Math.abs(this.info.sx) + 0.35), this.shoulderY - 0.25, -0.45];
      const P = inRoot ? this.charToWorld(poleC) : this.carried("chest", poleC);
      const [J, E] = solve2(A, C, P, lUA, lFA);
      const bend = J.clone().sub(A.clone().lerp(E, 0.5));
      if (bend.lengthSq() < 1e-8) bend.copy(new THREE.Vector3(0, 0, -1).applyQuaternion(chestQ));
      let d0 = this.restDir[ua].clone().applyQuaternion(chestQ);
      let b0 = this.restBend(ua, fa, hd, -1).applyQuaternion(chestQ);
      let R = alignFrames(d0, b0, J.clone().sub(A), bend);
      this.setWorldQ(ua, R.multiply(this.restWorldQ(ua)));
      const upQ = this.bones[ua].getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[ua].cq.clone().invert());
      d0 = this.restDir[fa].clone().applyQuaternion(upQ);
      b0 = this.restBend(ua, fa, hd, -1).applyQuaternion(upQ);
      R = alignFrames(d0, b0, E.clone().sub(J), bend);
      this.setWorldQ(fa, R.multiply(this.restWorldQ(fa)));

      const hdir = side === "L" ? p.handDirL : p.handDirR;
      const hrot = side === "L" ? p.handRotL : p.handRotR;
      if (hdir) {
        const foreQ = this.bones[fa].getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[fa].cq.clone().invert());
        const want = vec(hdir).applyQuaternion(chestQ);
        const cur = this.restDir[hd].clone().applyQuaternion(foreQ);
        const dq = new THREE.Quaternion().setFromUnitVectors(cur.normalize(), want.normalize());
        this.setWorldQ(hd, dq.multiply(this.restWorldQ(hd)));
      } else {
        const held = chestQ.clone().multiply(this.rest[hd].cq);
        const baseQ = held.slerp(this.restWorldQ(hd), 0.3);
        if (hrot) {
          const dq = chestQ.clone().multiply(eul(hrot)).multiply(chestQ.clone().invert());
          this.setWorldQ(hd, dq.multiply(baseQ));
        } else {
          this.setWorldQ(hd, baseQ);
        }
      }
    }

    // ---- legs (per-side bone lengths + rest-relative footDelta support)
    for (const side of ["L", "R"] as const) {
      const tb = `thigh_${side}`, sb = `shin_${side}`, fb = `foot_${side}`, toe = `toe_${side}`;
      const lTH = side === "L" ? this.info.thL : this.info.thR;
      const lSH = side === "L" ? this.info.shL : this.info.shR;
      const restF = side === "L" ? this.info.restFootL : this.info.restFootR;
      const fDelta = side === "L" ? p.footDeltaL : p.footDeltaR;
      const explicit = side === "L" ? p.footL : p.footR;
      const foot: V3 = explicit ?? (fDelta ? [restF[0] + fDelta[0], restF[1] + fDelta[1], restF[2] + fDelta[2]] : restF);
      const A = this.boneWorldPos(tb);
      const C = this.charToWorld(foot);
      const kp = (side === "L" ? p.kneeL : p.kneeR) ?? [foot[0], this.hipY * 0.65, foot[2] + 0.8];
      const [J, E] = solve2(A, C, this.charToWorld(kp), lTH, lSH);
      const bend = J.clone().sub(A.clone().lerp(E, 0.5));
      if (bend.lengthSq() < 1e-8) bend.set(0, 0, 1).applyQuaternion(RQ);
      const hipsQ = this.bones.hips.getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest.hips.cq.clone().invert());
      let d0 = this.restDir[tb].clone().applyQuaternion(hipsQ);
      let b0 = this.restBend(tb, sb, fb, 1).applyQuaternion(hipsQ);
      let R = alignFrames(d0, b0, J.clone().sub(A), bend);
      this.setWorldQ(tb, R.multiply(this.restWorldQ(tb)));
      const thQ = this.bones[tb].getWorldQuaternion(new THREE.Quaternion()).multiply(this.rest[tb].cq.clone().invert());
      d0 = this.restDir[sb].clone().applyQuaternion(thQ);
      b0 = this.restBend(tb, sb, fb, 1).applyQuaternion(thQ);
      R = alignFrames(d0, b0, E.clone().sub(J), bend);
      this.setWorldQ(sb, R.multiply(this.restWorldQ(sb)));

      const pitch = (side === "L" ? p.footPitchL : p.footPitchR) ?? 0;
      const yaw = (side === "L" ? p.footYawL : p.footYawR) ?? 0;
      const roll = (side === "L" ? p.footRollL : p.footRollR) ?? 0;
      this.setWorldQ(fb, RQ.clone().multiply(eul([pitch, yaw, roll])).multiply(this.rest[fb].cq));
      if (this.bones[toe]) {
        const tbend = (side === "L" ? p.toeL : p.toeR) ?? 0;
        this.setWorldQ(toe, RQ.clone().multiply(eul([pitch + tbend, yaw, roll])).multiply(this.rest[toe].cq));
      }
    }

    // ---- tail (single bone on SUPPORT, or chain on HERO when sec.tail isn't set)
    if (p.tailRot) {
      if (this.bones.tail) {
        const dq = RQ.clone().multiply(eul(p.tailRot)).multiply(RQ.clone().invert());
        this.setWorldQ("tail", dq.multiply(this.restWorldQ("tail")));
      } else if (this.secChains.tail && !p.sec?.tail) {
        const n = this.secChains.tail.length;
        this.secChains.tail.forEach((name, i) => {
          const w = (0.72 + 0.28 * i) / Math.max(1, n * 0.72);
          const dq = RQ.clone().multiply(eul(p.tailRot, w)).multiply(RQ.clone().invert());
          this.setWorldQ(name, dq.multiply(this.restWorldQ(name)));
        });
      }
    }

    // ---- wings (Umber wing_L/R, Xyla wing_top_L/R + wing_bot_L/R)
    if (p.wingRot) {
      const map: [keyof NonNullable<TownPose["wingRot"]>, string][] = [
        ["L", "wing_L"],
        ["R", "wing_R"],
        ["topL", "wing_top_L"],
        ["topR", "wing_top_R"],
        ["botL", "wing_bot_L"],
        ["botR", "wing_bot_R"],
      ];
      for (const [k, bname] of map) {
        const ang = p.wingRot[k];
        if (!ang || !this.bones[bname]) continue;
        const dq = chestQ.clone().multiply(eul(ang)).multiply(chestQ.clone().invert());
        this.setWorldQ(bname, dq.multiply(this.restWorldQ(bname)));
      }
    }

    // ---- secondary chains (scarf, shawl, cape, ears, tail)
    if (p.sec) {
      for (const [ch, angs] of Object.entries(p.sec)) {
        const names = this.secChains[ch];
        if (!names) continue;
        names.forEach((n, i) => {
          const a = angs[i] ?? angs[angs.length - 1];
          const dq = RQ.clone().multiply(eul(a)).multiply(RQ.clone().invert());
          this.setWorldQ(n, dq.multiply(this.restWorldQ(n)));
        });
      }
    }
    this.model.updateMatrixWorld(true);
  }

  private restBend(a: string, b: string, c: string, fallbackZ: number) {
    let v = this.bendCache.get(a);
    if (!v) {
      const A = this.rest[a].cp;
      const B = this.rest[b].cp;
      const C = this.rest[c].cp;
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
