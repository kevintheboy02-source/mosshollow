import * as THREE from "three";
import library from "./faces/expressions.json";

type Side = "L" | "R";
export type Viseme = "AA" | "EE" | "IH" | "OH" | "OU" | "FV" | "MBP" | "L" | "TH" | "CH";
export type FaceInput = { expression?: string | number; viseme?: Viseme; speech?: number; blink?: number };
const clamp = THREE.MathUtils.clamp;
const expressions = new Map(library.expressions.map(e => [e.name, e]));
const mouthShapes: Record<string, Viseme> = {
  O:"OH", square:"EE", scream:"AA", wobble:"IH", zigzag:"CH", triangle:"AA",
  tongue:"TH", sideways:"FV", cat:"IH", whistle:"OU", chew:"L",
};
const worldPos = (o: THREE.Object3D) => o.getWorldPosition(new THREE.Vector3());
const worldRot = (o: THREE.Object3D) => o.getWorldQuaternion(new THREE.Quaternion());

/** Instance-local controls. Targets and bend poles are points in world coordinates.
 * Call after SkeletonUtils.clone and applyMosshollowLook, once per character instance.
 */
export class CastRig {
  readonly bones = new Map<string, THREE.Bone>();
  private rest = new Map<THREE.Bone,THREE.Quaternion>();
  private targets = new Map<string, Array<{ weights: number[]; index: number }>>();
  private glow = new Set<THREE.MeshToonMaterial>();

  constructor(readonly root: THREE.Object3D) {
    root.traverse(node => {
      if ((node as THREE.Bone).isBone) {
        const bone = node as THREE.Bone;
        this.bones.set(bone.userData.name || bone.name, bone);
        this.rest.set(bone,bone.quaternion.clone());
      }
      const mesh = node as THREE.Mesh;
      if (!mesh.isMesh || mesh.userData.isInk) return;
      for (const [key,index] of Object.entries(mesh.morphTargetDictionary ?? {})) {
        if (!this.targets.has(key)) this.targets.set(key,[]);
        this.targets.get(key)!.push({weights:mesh.morphTargetInfluences!,index});
      }
      for (const mat of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        if (mat.name==="Pip_FFF0BA") this.glow.add(mat as THREE.MeshToonMaterial);
      }
    });
  }

  private bone(name: string) {
    const bone=this.bones.get(name);
    if (!bone) throw new Error("Missing cast bone " + name);
    return bone;
  }

  /** Per-character face tuning, applied at the end of faceParams (defaults change nothing, so face() callers such as
   *  the Cozy sample are unaffected). bias: added to a key's weight (softens a sculpted rest face, e.g. stern brows);
   *  mouthGain: scales jaw and mouth-shape keys so open shapes stay inside a small muzzle. */
  bias: Record<string, number> = {};
  mouthGain = 1;

  /** True when any mesh has this morph target (used by faceMotion to guard contract keys). */
  has(name: string) { return this.targets.has(name); }
  /** True when the skeleton has this bone (bone() throws on a missing one). */
  hasBone(name: string) { return this.bones.has(name); }

  weight(name: string) {
    const t = this.targets.get(name)?.[0];
    return t ? t.weights[t.index] : 0;
  }

  morph(name: string, value: number) {
    for (const t of this.targets.get(name) ?? []) t.weights[t.index]=value;
  }

  /** Set an absolute local rotation delta in Blender bone axes (local Y runs along bone). */
  rotate(name: string, x=0, y=0, z=0) {
    const b=this.bone(name);
    b.quaternion.copy(this.rest.get(b)!).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x,y,z)));
  }

  face({expression,viseme,speech=1,blink=0}: FaceInput = {}) {
    if (!this.targets.has("JawOpen")) return;
    const e=typeof expression==="number" ? library.expressions.find(v=>v.id===expression) :
      expression ? expressions.get(expression) : undefined;
    if (expression!==undefined && !e) throw new Error("Unknown expression " + expression);
    this.faceParams({...library.neutral,...e?.params},e?.mouthShape,{viseme,speech,blink});
  }

  /** Drive the 27 face keys from raw expression parameters (faceLib.ts blends / tracks them, as in Pebble).
   *  head=false leaves the head bone alone so a body solver (pose.ts) can add headNod/Turn/Tilt to its own head pose. */
  faceParams(p: typeof library.neutral, mouthShape?: string,
    {viseme,speech=1,blink=0,head=true}: {viseme?: Viseme; speech?: number; blink?: number; head?: boolean} = {}) {
    if (!this.targets.has("JawOpen")) return;
    // Recompute all facial weights from this frame, including when a phoneme ends.
    for (const key of this.targets.keys()) this.morph(key,0);
    let maxBlink = 0;
    const hasSplitBlink = this.targets.has("Blink_L") || this.targets.has("Blink_R");
    for (const side of ["L","R"] as const) {
      const b = clamp(Math.max(blink,1-p[`open${side}`]+.4*p[`low${side}`]),0,1);
      maxBlink = Math.max(maxBlink, b);
      this.morph("Blink_"+side,b);
      if (this.targets.has("Squint_"+side)) this.morph("Squint_"+side,clamp(p[`low${side}`],0,1));
      this.morph("BrowRaise_"+side,clamp(p[`browH${side}`],-1,1));
      this.morph("BrowTilt_"+side,clamp(p[`browOut${side}`]-p[`browIn${side}`]+p.browSqueeze*.4,-1,1));
      this.morph("Corner_"+side,clamp(p[`smile${side}`]+.35*p[`sneer${side}`],-1,1));
    }
    // Avoid doubling blink deformation when split eyelids (Blink_L/Blink_R) are present.
    if (!hasSplitBlink && this.targets.has("Blink")) this.morph("Blink",maxBlink);
    this.morph("GazeX",clamp(p.gazeX,-1,1));
    this.morph("GazeY",clamp(p.gazeY,-1,1));
    this.morph("EyeSize",clamp(p.pupil-1,-1,1));
    const talking=viseme ? clamp(speech,0,1) : 0;
    const mouth=mouthShape ? mouthShapes[mouthShape] : undefined;
    this.morph("Smile",clamp((p.smileL+p.smileR)/2,0,1)*(1-talking));
    this.morph("JawOpen",clamp(p.open,0,1)*(1-talking)*(mouth ? .3 : 1));
    this.morph("CheekPuff",clamp(p.pucker,0,1)*.5);
    this.morph("Width",clamp(p.width-1-p.pucker,-1,1)*(1-talking));
    this.morph("Teeth",Math.max(clamp(p.teethU,0,1)*(1-talking),viseme==="FV" || viseme==="EE" ? talking : 0));
    this.morph("Tongue",Math.max(clamp(p.tongue,0,1)*(1-talking),viseme==="L" || viseme==="TH" ? talking : 0));
    if (mouth) this.morph(mouth,(1-talking)*Math.max(.35,clamp(p.open,0,1)));
    if (viseme) this.morph(viseme,talking+(mouth===viseme ? (1-talking)*Math.max(.35,clamp(p.open,0,1)) : 0));
    if (head) this.rotate("head",p.headNod*.20,p.headTurn*.30,p.headTilt*.22);
    if (this.mouthGain!==1) for (const k of ["JawOpen","AA","EE","IH","OH","OU","CH","L","TH","Tongue","CheekPuff"])
      if (this.targets.has(k)) this.morph(k,this.weight(k)*this.mouthGain);
    for (const [k,v] of Object.entries(this.bias)) if (this.targets.has(k)) this.morph(k,clamp(this.weight(k)+v,-1,1));
  }

  /** Deterministic two-link IK using the reach clamp and bend-plane geometry from Pebble. */
  reach(effector:"hand"|"foot", side:Side, target:THREE.Vector3, pole:THREE.Vector3) {
    const [a,b,c]=(effector==="hand" ? ["upperarm","forearm","hand"] : ["thigh","shin","foot"])
      .map(s=>this.bone(s+"_"+side));
    a.quaternion.copy(this.rest.get(a)!);
    b.quaternion.copy(this.rest.get(b)!);
    this.root.updateWorldMatrix(true,true);
    const start=worldPos(a), mid=worldPos(b), end=worldPos(c);
    const l1=start.distanceTo(mid), l2=mid.distanceTo(end);
    const dir=target.clone().sub(start);
    const distance=dir.length();
    if (distance<1e-8) dir.copy(end).sub(start);
    dir.normalize();
    const d=clamp(distance,Math.abs(l1-l2)+1e-6,l1+l2-1e-6);
    const bend=pole.clone().sub(start);
    bend.addScaledVector(dir,-bend.dot(dir));
    if (bend.lengthSq()<1e-10) {
      bend.set(Math.abs(dir.x)<.9 ? 1 : 0,Math.abs(dir.x)<.9 ? 0 : 1,0);
      bend.addScaledVector(dir,-bend.dot(dir));
    }
    bend.normalize();
    const along=(l1*l1-l2*l2+d*d)/(2*d);
    const elbow=start.clone().addScaledVector(dir,along).addScaledVector(bend,Math.sqrt(Math.max(0,l1*l1-along*along)));
    const desired=start.clone().addScaledVector(dir,d);
    function aim(bone:THREE.Bone, child:THREE.Bone, point:THREE.Vector3) {
      const pos=worldPos(bone);
      const delta=new THREE.Quaternion().setFromUnitVectors(
        worldPos(child).sub(pos).normalize(),point.clone().sub(pos).normalize());
      const q=delta.multiply(worldRot(bone));
      bone.quaternion.copy(worldRot(bone.parent!).invert().multiply(q));
      bone.updateWorldMatrix(false,true);
    }
    aim(a,b,elbow);
    aim(b,c,desired);
    return worldPos(c);
  }

  /** Frame-driven impulse with increasing delay down a scarf, shawl, ear or tail. */
  follow(chain:string, framesSinceImpulse:number, amplitude:number) {
    for (let i=0;this.bones.has(`sec_${chain}_${i}`);i++) {
      const t=Math.max(0,framesSinceImpulse-i*2);
      this.rotate(`sec_${chain}_${i}`,amplitude*Math.exp(-t/10)*Math.sin(t*.34),0,0);
    }
  }

  pip(frame:number, brightness:number) {
    const pulse=clamp(brightness,0,1);
    for (const [side,sign] of [["L",1],["R",-1]] as const) {
      for (const [wing,delay] of [["Forewing",0],["Hindwing",.34]] as const) {
        const bone=this.bone(wing+"_"+side);
        // Flap about the vertical thorax axis, converted into the parent's rest space.
        const axis=new THREE.Vector3(0,1,0).applyQuaternion(worldRot(this.root))
          .applyQuaternion(worldRot(bone.parent!).invert());
        bone.quaternion.setFromAxisAngle(axis,sign*(.25+.46*Math.sin(frame*.41-delay))).multiply(this.rest.get(bone)!);
      }
      this.rotate("sec_antenna_"+side+"_0",.07*Math.sin(frame*.41-.45),0,0);
      this.rotate("sec_antenna_"+side+"_1",.12*Math.sin(frame*.41-.78),0,0);
    }
    this.morph("GlowPulse",pulse);
    for (const mat of this.glow) mat.emissiveIntensity=.35+pulse*7;
  }
}

