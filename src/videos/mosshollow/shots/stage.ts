// Shot stage for MossHollowShort (STEP 5.4): the approved world, the four cast models on the ported body/face rigs,
// the story props, and per-frame controllers (big lamp, village windows, Pip). Shots (shots/beat*.ts) only describe
// what happens; this file turns a shot + local frame into a deterministic render.
import * as THREE from "three";
import { staticFile } from "../../assets";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "three/examples/jsm/utils/SkeletonUtils.js";
import { DepthOfFieldEffect, EffectComposer, EffectPass, RenderPass, ToneMappingEffect, ToneMappingMode } from "postprocessing";
import { applyMosshollowLook } from "../mats";
import { makeBloom, GradeEffect, GRADE_DEFAULT, type Grade } from "../post";
import { buildWorld, CAST_INK, MossWorld, WORLD_INK } from "../world";
import { CastRig } from "../rig";
import { CastBody, V3 } from "../pose";
import { Perf, PERSONA0, Persona, charInfo, CharInfo } from "../anim/core";
import { applyFace, faceHead, faceTrack, FK, setupCastFace, visemeAt, Word } from "../faceLib";
import { CAST_SEC, CastClip } from "../castClips";
import { halo, makeSpark, makeThread, makeHatch, makeCandle, makeCurtainCard, makeFireflies, makeJar, makeMushroom, makePawCard, makePuffs, glowMat } from "./fx";
import { SHOT_TIMING } from "./timing";

export const SHOT_BUDGET = 600_000;
export type Slug = "Willow" | "Elder_Bramble" | "Tansy";
export const SLUGS: Slug[] = ["Willow", "Elder_Bramble", "Tansy"];
const PERSONA: Record<Slug, Partial<Persona>> = {
  Willow: { bounce: 1.1, swing: 1.05 },
  Elder_Bramble: { speed: 0.8, weight: 1.3, posture: -0.3, swing: 0.7, exag: 0.85 },
  Tansy: { speed: 1.15, bounce: 1.25, exag: 1.1 },
};

/** One character's plan for a shot. Positions are world space; `ground` is the floor height under the anchor. */
export type ActorPlan = {
  at: [number, number, number];
  yaw: number;
  /** add clips with perf.play(...); local shot frames */
  perf?: (p: Perf, ci: CharInfo) => void;
  faces?: FK[];
  words?: Word[];
  /** extra delta on top of the pose (headRot / handL...) as a function of local frame */
  tweak?: (lf: number, pose: any) => void;
};
/** 2026-12-07 relight: the lamp-out stretch (S07-S17) must stay night-blue but never murky */
const GRADE_DARK: Partial<Grade> = { exposure: 1.32, lift: 0.04, gamma: 1.16, sat: 1.2, vib: 0.3 };
/** minimum moon fill for every shot (characters never sink into the background) */
const FILL_FLOOR = 0.45;
export type ShotLight = { fill?: number; fillColor?: string; ground?: string; rim?: number; rimColor?: string; cam?: number; camColor?: string; camUp?: number; pip?: number; pipRange?: number };
export type CamKey = { pos: V3; target: V3; fov: number; bokeh?: number; focus?: number; roll?: number };
export type ShotDef = {
  id: string;
  /** 0 = dusk, 1 = night */
  time: number | ((lf: number) => number);
  lanternKey?: boolean;
  interior?: boolean;
  /** hide yard props in the first `clearFg` fraction of the camera-to-target line (foreground blockers) */
  clearFg?: number;
  /** QA lighting pass: cool moon fill (hemisphere), moon rim from behind the subject, a soft camera-side fill and
   *  Pip's own glow light; characters stay readable when the lamps are out (props are never the only light) */
  light?: (lf: number) => ShotLight;
  /** continuity: the village is dark (no stray emissives / small lanterns) from the lamp's death to the ignition */
  dark?: boolean;
  /** display grade overrides on top of GRADE_DEFAULT (dark shots start from GRADE_DARK) */
  grade?: Partial<Grade>;
  cam: (lf: number, S: StageCtx) => CamKey;
  actors?: Partial<Record<Slug, ActorPlan>>;
  /** lamp, windows, Pip, props */
  update?: (S: StageCtx, lf: number, f: number) => void;
};

export type StageCtx = {
  world: MossWorld;
  scene: THREE.Scene;
  cast: Record<Slug, { body: CastBody; rig: CastRig; ci: CharInfo; P: Persona }>;
  pip: { model: THREE.Group; rig: CastRig; halo: THREE.Sprite };
  /** 0 = dead, 1 = lit; flare adds an HDR spike (ignition) */
  setLamp(level: number, flare?: number, gain?: number): void;
  /** scale the remaining village emissives (market bulbs, boat lantern...) this frame; 0 = off */
  setGlow(k: number): void;
  /** per village light (windows + small lanterns), sorted from left to right in the wide */
  villageLights: { pos: THREE.Vector3; set(on: number): void }[];
  setVillage(fn: (i: number, n: number, pos: THREE.Vector3) => number): void;
  props: {
    candle: ReturnType<typeof makeCandle>; jar: ReturnType<typeof makeJar>; mushroom: ReturnType<typeof makeMushroom>;
    puffs: ReturnType<typeof makePuffs>; paw: THREE.Mesh; curtain: THREE.Mesh; windowGlow: THREE.Mesh; sill: THREE.Mesh; slab: THREE.Mesh;
    fireflies: ReturnType<typeof makeFireflies>; mothShadow: THREE.Mesh; food: THREE.Group; glint: THREE.Sprite;
    spark: ReturnType<typeof makeSpark>; threads: ReturnType<typeof makeThread>[]; hatch: ReturnType<typeof makeHatch>;
  };
  /** swing Bramble's round log-house door on its hinge (radians, + = into the house); reset to shut every frame */
  setDoor(angle: number): void;
  /** world centre of Bramble's round door (shut) and its outward normal (horizontal) */
  door: { center: THREE.Vector3; normal: THREE.Vector3; hinge: THREE.Vector3 };
  /** show / hide Willow's oil can (reset to shown every frame) */
  setCan(visible: boolean): void;
  /** re-aim the oil can around the grip so the spout points along dir (world); null = as skinned */
  setCanAim(dir: V3 | null): void;
  /** world position of the oil-can spout tip (after pose) */
  canTip(): THREE.Vector3;
  /** night key/rim light (reset to off every frame) */
  setKey(pos: V3, intensity: number, color?: string): void;
  /** world position of a bone of a cast member (after pose) */
  bonePos(slug: Slug, bone: string): THREE.Vector3;
  hideAll(): void;
  lamp: { center: THREE.Vector3; top: number; bottom: number; radius: number };
  /** first set surface below (x, fromY, z) */
  groundAt(x: number, z: number, fromY?: number): number;
  boat: THREE.Object3D;
  tris: number;
};

const loader = new GLTFLoader();
const loadGlb = (p: string) => loader.loadAsync(staticFile(`mosshollow/${p}`));

export type Stage = { render(frame: number, shots: ShotDef[], force?: { id: string; lf: number }): { tris: number; shot: string }; dispose(): void };

export async function createStage(canvas: HTMLCanvasElement, width: number, height: number): Promise<Stage> {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.NoToneMapping;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, width / height, 0.2, 400);
  const ink = 2.25 * 1920 / height;
  const world = await buildWorld(scene, ink);

  // ---- cast
  // load in parallel, but build in fixed SLUGS order: object/material ids and draw order must not depend on network timing (G1)
  const castGltf = await Promise.all(SLUGS.map((slug) => loadGlb(`chars/${slug}.glb`)));
  const castList = SLUGS.map((slug, si) => {
    const gltf = castGltf[si];
    const model = cloneSkinned(gltf.scene) as THREE.Group;
    applyMosshollowLook(model, ink, CAST_INK);
    const body = new CastBody(model);
    const rig = new CastRig(model);
    setupCastFace(rig, slug);
    world.root.add(body.group);
    model.traverse((n) => { (n as THREE.Mesh).frustumCulled = false; });
    return [slug, { body, rig, ci: charInfo(body), P: { ...PERSONA0, ...PERSONA[slug] } }] as const;
  });
  // Willow's brass oil can is skinned to her paw bone. The skinned copy is always hidden; a rigid copy rides the
  // same bone (handWorld * handInverse * bindMatrix) so shots can re-aim it around the grip or put it away.
  // GLTFLoader turns spaces in names into "_".
  const CAN_RX = /oil[ _]can|pouring[ _]spout|carry[ _]handle|filler[ _]cap/i;
  const canRigid = new THREE.Group(); canRigid.name = "OilCanRigid"; canRigid.matrixAutoUpdate = false;
  let canBone: THREE.Bone | null = null;
  const canOffset = new THREE.Matrix4();
  let spoutLocal = new THREE.Vector3(), canBodyLocal = new THREE.Vector3();
  const willowBody = castList.find(([s]) => s === "Willow")![1].body;
  const hideByName = (root: THREE.Object3D, rx: RegExp) => root.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk || !rx.test(m.name)) return;
    m.visible = false; m.userData.alwaysHidden = true;
    if (m.userData.hull) (m.userData.hull as THREE.Object3D).visible = false;
  });
  willowBody.group.updateMatrixWorld(true);
  willowBody.group.traverse((n) => {
    const m = n as THREE.SkinnedMesh;
    if (!m.isSkinnedMesh || m.userData.isInk || !CAN_RX.test(m.name)) return;
    // dominant bone of the part (first vertex): the paw bone
    const bi = m.geometry.getAttribute("skinIndex").getX(0);
    canBone = m.skeleton.bones[bi];
    canOffset.copy(m.skeleton.boneInverses[bi]).multiply(m.bindMatrix);
    console.log(`MHCAN part ${m.name} bone=${m.skeleton.bones[bi].name} w0=${m.geometry.getAttribute("skinWeight").getX(0).toFixed(2)} bind=${m.bindMatrix.elements.map((x) => x.toFixed(2)).join(",")}`);
    const r = new THREE.Mesh(m.geometry, m.material); r.name = m.name + "_rigid";
    canRigid.add(r);
    m.geometry.computeBoundingBox();
    const bb = m.geometry.boundingBox!;
    if (/spout/i.test(m.name)) spoutLocal = bb.getCenter(new THREE.Vector3());
    else if (/oil[ _]can/i.test(m.name)) canBodyLocal = bb.getCenter(new THREE.Vector3());
  });
  hideByName(willowBody.group, CAN_RX);
  applyMosshollowLook(canRigid, ink, CAST_INK);
  canRigid.traverse((n) => { (n as THREE.Mesh).frustumCulled = false; });
  scene.add(canRigid);
  // spout tip in can space: the spout end farthest from the can body
  const spoutDirLocal = spoutLocal.clone().sub(canBodyLocal);
  const spoutTipLocal = spoutLocal.clone().addScaledVector(spoutDirLocal.clone().normalize(), 0.06);
  let canAim: THREE.Vector3 | null = null;
  const placeCan = () => {
    if (!canBone || !canRigid.visible) return;
    const M = canBone.matrixWorld.clone().multiply(canOffset);
    if (canAim) {
      const grip = new THREE.Vector3().setFromMatrixPosition(canBone.matrixWorld);
      const cur = spoutLocal.clone().applyMatrix4(M).sub(canBodyLocal.clone().applyMatrix4(M)).normalize();
      const q = new THREE.Quaternion().setFromUnitVectors(cur, canAim.clone().normalize());
      const R = new THREE.Matrix4().makeTranslation(grip.x, grip.y, grip.z).multiply(new THREE.Matrix4().makeRotationFromQuaternion(q)).multiply(new THREE.Matrix4().makeTranslation(-grip.x, -grip.y, -grip.z));
      M.premultiply(R);
    }
    canRigid.matrix.copy(M);
    canRigid.updateMatrixWorld(true);
  };
  // props that float or switch sides on the rigs: Bramble's walking stick, Tansy's paddle (she offers the jar two-handed)
  hideByName(castList.find(([s]) => s === "Elder_Bramble")![1].body.group, /root[ _]walking[ _]stick|root[ _]spur/i);
  hideByName(castList.find(([s]) => s === "Tansy")![1].body.group, /paddle|blade[ _]rib/i); // the rib is the paddle's yellow stick
  // a movable key/rim light for character beats at night
  const keyLight = new THREE.PointLight("#ffd9a8", 0, 9, 2);
  world.root.add(keyLight);
  const moonFill = new THREE.HemisphereLight("#8ea4e6", "#2c2238", 0);
  const moonRim = new THREE.DirectionalLight("#b8c9ff", 0);
  const camFill = new THREE.PointLight("#c9d4ff", 0, 12, 2);
  const pipLight = new THREE.PointLight("#ffd286", 0, 1.6, 2);
  world.root.add(moonFill, moonRim, moonRim.target, camFill, pipLight);
  const cast = Object.fromEntries(castList) as StageCtx["cast"];
  const pipG = await loadGlb("chars/Pip.glb");
  const pipModel = cloneSkinned(pipG.scene) as THREE.Group;
  applyMosshollowLook(pipModel, ink * 0.8, CAST_INK);
  pipModel.traverse((n) => { (n as THREE.Mesh).frustumCulled = false; });
  const pipRig = new CastRig(pipModel);
  const pipHalo = halo([1.3, 0.95, 0.45], 0.6);
  pipModel.add(pipHalo);
  world.root.add(pipModel);

  // ---- the big lamp: own copies of its glow materials so only it dies
  const big = world.root.getObjectByName("Anchor_Lantern_Big")!;
  const lampMats: { mat: THREE.MeshToonMaterial; base: number; col: THREE.Color }[] = [];
  big.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk) return;
    const src = m.material as THREE.MeshToonMaterial;
    if (!src.emissiveMap) return;
    const c = src.clone(); c.side = THREE.DoubleSide; m.material = c; lampMats.push({ mat: c, base: src.emissiveIntensity || 1, col: src.color.clone() });
  });
  const lampBox = new THREE.Box3().setFromObject(big);
  const lampCenter = lampBox.getCenter(new THREE.Vector3());
  const lights: THREE.PointLight[] = [];
  world.root.traverse((n) => { if ((n as THREE.PointLight).isPointLight && n.parent === world.root) lights.push(n as THREE.PointLight); });
  const bigLight = lights.find((l) => l.userData.power > 50)!;
  const lampGlow = halo([1.6, 1.05, 0.45], 7);
  lampGlow.position.copy(lampCenter);
  world.root.add(lampGlow);
  let curT = 0, lampLevel = 1, lampFlare = 0, lampGain = 1, glowK = 1;

  // ---- village lights: window glows + the small lanterns, each with its own material and light
  type VL = { pos: THREE.Vector3; mats: { mat: THREE.MeshToonMaterial; base: number; col?: THREE.Color }[]; light?: THREE.PointLight; on: number };
  const vls: VL[] = [];
  world.root.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk || !/window[ _]glow/i.test(m.name)) return; // GLTFLoader turns spaces into _
    const src = m.material as THREE.MeshToonMaterial;
    const c = src.clone(); m.material = c;
    m.geometry.computeBoundingBox();
    vls.push({ pos: m.geometry.boundingBox!.getCenter(new THREE.Vector3()).applyMatrix4(m.matrixWorld), mats: [{ mat: c, base: src.emissiveIntensity || 1, col: src.color.clone() }], on: 1 });
  });
  world.root.traverse((n) => {
    if (!/^Anchor_Lantern/.test(n.name) || n === big) return;
    const mats: VL["mats"] = [];
    n.traverse((k) => {
      const m = k as THREE.Mesh;
      if (!m.isMesh || m.userData.isInk) return;
      const src = m.material as THREE.MeshToonMaterial;
      if (!src.emissiveMap) return;
      const c = src.clone(); m.material = c; mats.push({ mat: c, base: src.emissiveIntensity || 1, col: src.color.clone() });
    });
    const pos = n.getWorldPosition(new THREE.Vector3());
    const light = lights.filter((l) => l !== bigLight).sort((a, b) => a.position.distanceTo(pos) - b.position.distanceTo(pos))[0];
    vls.push({ pos, mats, light, on: 1 });
  });
  vls.sort((a, b) => a.pos.x - b.pos.x);
  const villageLights = vls.map((v) => ({ pos: v.pos, set(on: number) { v.on = on; } }));

  // ---- props
  const candle = makeCandle(ink), jar = makeJar(ink), mushroom = makeMushroom(ink), puffs = makePuffs();
  const paw = makePawCard(), curtain = makeCurtainCard();
  const windowGlow = new THREE.Mesh(new THREE.CircleGeometry(0.2, 32), glowMat([1.8, 1.15, 0.55]));
  windowGlow.userData.noCount = true;
  const sill = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.05, 0.16), new THREE.MeshToonMaterial({ color: "#b98a5e", emissive: "#6a4426", emissiveIntensity: 0.7 }));
  applyMosshollowLook(sill, ink, WORLD_INK);
  // flat stepping-stone the S15 gifts stand on (no sinking into the mossy mound)
  const slab = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.66, 0.08, 28), new THREE.MeshToonMaterial({ color: "#7d7468" }));
  slab.scale.set(1, 1, 0.55);
  applyMosshollowLook(slab, ink, WORLD_INK);
  const fireflies = makeFireflies(14, { x: [-14, 10], y: [0.3, 2.2], z: [4, 14] });
  const mothShadow = (() => {
    const c = document.createElement("canvas"); c.width = c.height = 256;
    const g = c.getContext("2d")!; g.fillStyle = "#3a2216";
    for (const s of [-1, 1]) {
      g.beginPath(); g.ellipse(128 + s * 52, 104, 56, 40, s * -0.5, 0, Math.PI * 2); g.fill();
      g.beginPath(); g.ellipse(128 + s * 40, 160, 38, 30, s * 0.6, 0, Math.PI * 2); g.fill();
      g.lineWidth = 5; g.strokeStyle = "#3a2216"; g.beginPath(); g.moveTo(128 + s * 6, 84); g.quadraticCurveTo(128 + s * 22, 40, 128 + s * 40, 34); g.stroke();
    }
    g.beginPath(); g.ellipse(128, 132, 18, 46, 0, 0, Math.PI * 2); g.fill();
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.6 }));
    m.userData.noCount = true; m.renderOrder = 3;
    return m;
  })();
  // supper table: the Cozy food GLBs, scaled to the round table in the log room
  const food = new THREE.Group(); food.name = "Supper";
  const [bread, butter, milk, teapot] = await Promise.all(["food/Bread.glb", "food/Butter.glb", "food/Milk.glb", "props/Teapot.glb"].map(loadGlb));
  const place = (g: THREE.Object3D, s: number, x: number, z: number, ry = 0) => { const o = g.clone(true); applyMosshollowLook(o, ink, CAST_INK); o.scale.setScalar(s); o.position.set(x, 0, z); o.rotation.y = ry; food.add(o); return o; };
  // spaced so nothing overlaps (bread ~0.17 m, teapot ~0.13 m across at these scales)
  place(bread.scene, 0.3, 0.14, 0.14, 0.3);
  place(butter.scene, 0.3, 0.24, -0.17, -0.4);
  place(milk.scene, 0.45, -0.02, -0.28);
  place(teapot.scene, 0.3, -0.3, 0.02, 0.8);
  const glint = halo([1.6, 1.1, 0.55], 0.12);
  const spark = makeSpark(), threads = [makeThread(), makeThread(), makeThread()], hatch = makeHatch();
  const props = { candle, jar, mushroom, puffs, paw, curtain, windowGlow, sill, slab, fireflies, mothShadow, food, glint, spark, threads, hatch };
  for (const o of [candle.group, jar.group, mushroom.group, puffs.group, paw, curtain, windowGlow, sill, slab, fireflies.group, mothShadow, food, glint, spark.group, hatch.group, ...threads.map((x) => x.group)]) world.root.add(o);

  // ---- post
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: 4 });
  composer.addPass(new RenderPass(scene, camera));
  const dof = new DepthOfFieldEffect(camera, { worldFocusDistance: 10, worldFocusRange: 4, bokehScale: 2 });
  composer.addPass(new EffectPass(camera, dof));
  composer.addPass(new EffectPass(camera, makeBloom()));
  const grade = new GradeEffect();
  composer.addPass(new EffectPass(camera, new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC }), grade));

  const solids: THREE.Object3D[] = [];
  for (const name of ["Terrain", "Burrow", "FallenLog", "LanternTower", "PostBoat"]) world.root.getObjectByName(name)?.traverse((n) => {
    const m = n as THREE.Mesh;
    if (m.isMesh && !m.userData.isInk && !/glow|window|charm|thread|cord/i.test(m.name)) solids.push(m);
  });
  const ray = new THREE.Raycaster();
  const groundCache = new Map<string, number>();
  const groundAt = (x: number, z: number, fromY = 1.8) => {
    const key = `${x.toFixed(3)},${z.toFixed(3)},${fromY}`;
    if (!groundCache.has(key)) {
      world.root.updateMatrixWorld(true);
      ray.set(new THREE.Vector3(x, fromY, z), new THREE.Vector3(0, -1, 0));
      groundCache.set(key, ray.intersectObjects(solids, false)[0]?.point.y ?? 0);
    }
    return groundCache.get(key)!;
  };
  const boat = world.root.getObjectByName("PostBoat")!;

  // ---- Bramble's round door: the plank + its knob, straps and grooves swing together about a vertical hinge
  world.root.updateMatrixWorld(true);
  const doorParts: { o: THREE.Object3D; w0: THREE.Matrix4; p0: THREE.Vector3; q0: THREE.Quaternion; s0: THREE.Vector3 }[] = [];
  world.root.traverse((n) => { if (/^FrontWall_Log_(round_door_plank|door_knob|door_strap|door_groove)/.test(n.name) && !n.userData.isInk) doorParts.push({ o: n, w0: n.matrixWorld.clone(), p0: n.position.clone(), q0: n.quaternion.clone(), s0: n.scale.clone() }); });
  const plank = doorParts.find((d) => /round_door_plank/.test(d.o.name))?.o as THREE.Mesh | undefined;
  const doorBox = plank ? new THREE.Box3().setFromObject(plank) : new THREE.Box3(new THREE.Vector3(1.97, 0.66, -6.44), new THREE.Vector3(3.12, 2.49, -5.63));
  const doorCenter = doorBox.getCenter(new THREE.Vector3());
  const doorHinge = new THREE.Vector3(doorBox.max.x, 0, doorBox.max.z);
  if (plank) { // hinge = the plank vertex furthest along -x (the strapped side)
    const pos = plank.geometry.attributes.position, v = new THREE.Vector3();
    for (let i = 0; i < pos.count; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(plank.matrixWorld); if (v.x < doorHinge.x || i === 0) doorHinge.set(v.x, 0, v.z); }
  }
  const doorT = new THREE.Vector3(doorCenter.x - doorHinge.x, 0, doorCenter.z - doorHinge.z).normalize();
  const doorNormal = new THREE.Vector3(-doorT.z, 0, doorT.x); if (doorNormal.z < 0) doorNormal.negate(); // out toward the street (+z side)
  // The set's door is awkward up close: the plank is a stack of boards whose widths step (a pixel-stepped oval), the whole
  // door leans ~22 deg out at the top, and the log wall around it is curved, with bark blocks poking into the opening up
  // to ~0.17 in front of the plank. In the knock shot (setDoor) the plank is swapped for a smooth oval slab bent to the
  // wall's curve, sitting just in front of the bark and inside the frame; knob, straps and grooves move out onto it.
  // Plank plane from the GLB: normal PLANK_N, half-size 0.6 x 0.988; frame inner edge depth ~0.10 + 0.15 (a / 0.6)^2.
  const PLANK_N = new THREE.Vector3(0.3171, -0.3746, 0.8713).normalize();
  const PLANK_UP = new THREE.Vector3(0, 1, 0).addScaledVector(PLANK_N, -PLANK_N.y).normalize();
  const PLANK_SIDE = new THREE.Vector3().crossVectors(PLANK_UP, PLANK_N);
  const plankBasis = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(PLANK_SIDE, PLANK_UP, PLANK_N));
  const DOOR_HIDE = 0.85, DOOR_PUSH = 0.17, CURVE = 0.15;
  const bentOval = (rx: number, ry: number) => {
    const g = new THREE.CircleGeometry(1, 56), pos = g.attributes.position;
    for (let i = 0; i < pos.count; i++) { const x = pos.getX(i) * rx, y = pos.getY(i) * ry; pos.setXYZ(i, x, y, CURVE * (x / 0.6) ** 2); }
    g.computeVertexNormals(); return g;
  };
  // dark doorway in front of the bark: fills the opening while the slab swings in behind it
  const doorBack = new THREE.Mesh(bentOval(0.62, 1.02), new THREE.MeshBasicMaterial({ color: "#0f0a07" }));
  doorBack.userData.noCount = true; doorBack.visible = false;
  doorBack.position.copy(doorCenter).addScaledVector(PLANK_N, 0.127);
  doorBack.quaternion.copy(plankBasis);
  world.root.add(doorBack);
  const doorFill = new THREE.Mesh(bentOval(0.6, 0.99), plank ? (plank.material as THREE.Material) : new THREE.MeshBasicMaterial({ color: "#8c3b2e" }));
  if (plank?.geometry.attributes.uv) { // the set's colours come from a palette texture: give every vertex the plank's own texel
    const src = plank.geometry.attributes.uv, uv = doorFill.geometry.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, src.getX(0), src.getY(0));
    uv.needsUpdate = true;
  }
  doorFill.userData.noCount = true; doorFill.visible = false;
  doorFill.position.copy(doorCenter).addScaledVector(PLANK_N, 0.15 - DOOR_PUSH); // lands at 0.15 once pushed
  doorFill.quaternion.copy(plankBasis);
  world.root.add(doorFill); doorFill.updateMatrixWorld(true);
  doorParts.push({ o: doorFill, w0: doorFill.matrixWorld.clone(), p0: doorFill.position.clone(), q0: doorFill.quaternion.clone(), s0: doorFill.scale.clone() });
  // hinge: the slab's own edge on the strapped side, turning about the door's leaning "up" axis
  const slabHinge = doorCenter.clone().addScaledVector(PLANK_SIDE, -0.6).addScaledVector(PLANK_N, 0.15 + CURVE);
  let doorAngle = 0, doorGrow = false;
  const applyDoor = () => {
    const push = new THREE.Matrix4().makeTranslation(PLANK_N.x * DOOR_PUSH, PLANK_N.y * DOOR_PUSH, PLANK_N.z * DOOR_PUSH);
    const R = new THREE.Matrix4().makeTranslation(slabHinge.x, slabHinge.y, slabHinge.z).multiply(new THREE.Matrix4().makeRotationAxis(PLANK_UP, doorAngle))
      .multiply(new THREE.Matrix4().makeTranslation(-slabHinge.x, -slabHinge.y, -slabHinge.z)).multiply(push);
    for (const d of doorParts) {
      d.o.visible = d.o === doorFill ? doorGrow && Math.abs(doorAngle) < DOOR_HIDE : d.o === plank ? !doorGrow : Math.abs(doorAngle) < DOOR_HIDE;
      if (!doorGrow) { d.o.position.copy(d.p0); d.o.quaternion.copy(d.q0); d.o.scale.copy(d.s0); continue; }
      const local = new THREE.Matrix4().copy(d.o.parent!.matrixWorld).invert().multiply(R.clone().multiply(d.w0));
      local.decompose(d.o.position, d.o.quaternion, d.o.scale);
    }
  };

  const S: StageCtx = {
    groundAt, boat,
    world, scene, cast, pip: { model: pipModel, rig: pipRig, halo: pipHalo }, villageLights, props,
    lamp: { center: lampCenter, top: lampBox.max.y, bottom: lampBox.min.y, radius: (lampBox.max.x - lampBox.min.x) / 2 },
    tris: 0,
    setLamp(level, flare = 0, gain = 1) { lampLevel = level; lampFlare = flare; lampGain = gain; },
    setGlow(k) { glowK = k; },
    setVillage(fn) { villageLights.forEach((v, i) => v.set(fn(i, villageLights.length, v.pos))); },
    bonePos(slug, bone) { return cast[slug].body.bones[bone].getWorldPosition(new THREE.Vector3()); },
    hideAll() {
      for (const s of SLUGS) cast[s].body.group.visible = false;
      pipModel.visible = false;
      for (const o of [candle.group, jar.group, mushroom.group, puffs.group, paw, curtain, windowGlow, sill, slab, fireflies.group, mothShadow, food, glint, spark.group, hatch.group, ...threads.map((x) => x.group)]) o.visible = false;
      canRigid.visible = true; canAim = null;
      if (doorAngle !== 0 || doorGrow) { doorAngle = 0; doorGrow = false; applyDoor(); }
      doorBack.visible = false;
      keyLight.intensity = 0;
    },
    door: { center: doorCenter, normal: doorNormal, hinge: doorHinge },
    setDoor(angle) { doorAngle = angle; doorGrow = true; doorBack.visible = true; applyDoor(); },
    setCan(visible) { canRigid.visible = visible; },
    setCanAim(dir) { canAim = dir ? new THREE.Vector3(...dir) : null; placeCan(); },
    canTip() { placeCan(); return spoutTipLocal.clone().applyMatrix4(canRigid.matrix); },
    setKey(pos, intensity, color = "#ffd9a8") { keyLight.position.set(...pos); keyLight.intensity = intensity; keyLight.color.set(color); },
  };

  // ---- cheap interpenetration check (logs "MHCHECK" lines; render with --log=verbose to collect them)
  // Pip vs each visible head (sphere), Pip vs the big lamp glass, gift props vs the ground under their footprint.
  const CHECK = true;
  const checkFrame = (id: string, lf: number) => {
    const out: string[] = [];
    const pp = pipModel.position, ps = 0.045 * pipModel.scale.x;
    if (pipModel.visible) {
      for (const slug of SLUGS) {
        const c = cast[slug];
        if (!c.body.group.visible) continue;
        const h = S.bonePos(slug, "head"), r = c.ci.H * 0.12;
        const d = h.distanceTo(pp);
        if (d < r + ps) out.push(`pip-in-${slug}-head d=${d.toFixed(2)}`);
      }
      const dl = new THREE.Vector2(pp.x - lampCenter.x, pp.z - lampCenter.z).length();
      if (pp.y > lampBox.min.y + 0.5 && pp.y < lampBox.max.y - 0.3 && Math.abs(dl - S.lamp.radius) < ps) out.push(`pip-crosses-lamp-glass r=${dl.toFixed(2)}`);
    }
    for (const [name, g] of [["candle", candle.group], ["jar", jar.group], ["mushroom", mushroom.group]] as const) {
      if (!g.visible || g.parent !== world.root) continue;
      const gy = Math.max(...[[0.07, 0], [-0.07, 0], [0, 0.07], [0, -0.07]].map(([dx, dz]) => groundAt(g.position.x + dx, g.position.z + dz, g.position.y + 0.4)));
      if (gy > g.position.y + 0.015) out.push(`${name}-sunk ${(gy - g.position.y).toFixed(3)}m`);
    }
    if (out.length) console.log(`MHCHECK ${id} lf${lf} ${out.join(" | ")}`);
  };

  const perfCache = new Map<string, Perf>();
  const shotOf = (frame: number, shots: ShotDef[], force?: { id: string; lf: number }) => {
    if (force) return { def: shots.find((d) => d.id === force.id)!, lf: force.lf, tm: undefined };
    const i = Math.max(0, SHOT_TIMING.findIndex((s) => frame < s.f1));
    const tm = SHOT_TIMING[i] ?? SHOT_TIMING[SHOT_TIMING.length - 1];
    return { def: shots.find((d) => d.id === tm.id)!, lf: frame - tm.f0, tm };
  };

  return {
    render(frame, shots, force) {
      const { def, lf } = shotOf(frame, shots, force);
      const t = typeof def.time === "number" ? def.time : def.time(lf);
      curT = t;
      world.setTime(t, frame / 30, { lanternKey: def.lanternKey });
      world.setFrontWalls(!def.interior);
      S.hideAll();
      S.setLamp(1, 0);
      S.setVillage(() => 1);
      glowK = def.dark ? 0 : 1;
      boat.position.set(0, 0, 0); boat.rotation.set(0, 0, 0);

      // ---- actors
      for (const slug of SLUGS) {
        const plan = def.actors?.[slug];
        const c = cast[slug];
        if (!plan) continue;
        c.body.group.visible = true;
        const key = def.id + slug;
        let perf = perfCache.get(key);
        if (!perf) {
          perf = new Perf(c.ci, c.P, { x: plan.at[0], z: plan.at[2], yaw: plan.yaw }, SLUGS.indexOf(slug) + 3);
          perf.secChains = CAST_SEC[slug] ?? {};
          plan.perf?.(perf, c.ci);
          perfCache.set(key, perf);

        }
        const pose = perf.pose(lf);
        // clip-authored follow-through (scarf wrap etc.)
        for (const inst of perf.insts) {
          const cc = inst.clip as CastClip;
          if (!cc.sec || lf < inst.f0 || lf > inst.f1 + 8) continue;
          const n = inst.f1 - inst.f0, u = Math.min(1, (lf - inst.f0) / Math.max(1, n));
          const extra = cc.sec(cc.loop ? ((lf - inst.f0) / Math.max(1, cc.frames(c.P, {}))) % 1 : u, lf / 30);
          pose.sec = { ...(pose.sec ?? {}) };
          for (const [k, a] of Object.entries(extra)) pose.sec[k] = a.map((v, j) => { const b = pose.sec![k]?.[j] ?? [0, 0, 0]; return [b[0] + v[0], b[1] + v[1], b[2] + v[2]] as V3; });
        }
        pose.pos[1] += Number.isNaN(plan.at[1]) ? groundAt(plan.at[0], plan.at[2]) : plan.at[1];
        const f = faceTrack(plan.faces ?? [{ t: 0, e: "neutral" }], SLUGS.indexOf(slug) + 1)(lf / 30);
        const h = faceHead(f);
        pose.headRot = [(pose.headRot?.[0] ?? 0) + h[0], (pose.headRot?.[1] ?? 0) + h[1], (pose.headRot?.[2] ?? 0) + h[2]];
        if (slug === "Elder_Bramble") { // keep her paws/forearms out in front of the bulky sweater
          pose.handL = [pose.handL[0] + 0.07, pose.handL[1], pose.handL[2] + 0.06];
          pose.handR = [pose.handR[0] - 0.07, pose.handR[1], pose.handR[2] + 0.06];
        }
        plan.tweak?.(lf, pose);
        c.body.update(pose);
        const v = plan.words ? visemeAt(plan.words, lf / 30) : { speech: 0 };
        applyFace(c.rig, f, v);
      }
      world.root.updateMatrixWorld(true);
      canRigid.visible = canRigid.visible && cast.Willow.body.group.visible;
      placeCan();
      def.update?.(S, lf, frame);
      placeCan();
      if (CHECK) checkFrame(def.id, lf);

      // ---- lamp + village lights after setTime (they override its values)
      world.scaleGlow(glowK);
      const E = THREE.MathUtils.lerp(0.85, 2.4, curT);
      for (const { mat, base, col } of lampMats) { mat.emissiveIntensity = base * lampGain * (E * (0.05 + 0.95 * lampLevel) + 2.2 * lampFlare); mat.color.copy(col).multiplyScalar(0.35 + 0.65 * Math.min(1, lampLevel + lampFlare)); } // a dead lamp reads grey, not cream
      bigLight.intensity *= (lampLevel + 1.2 * lampFlare) * lampGain;
      lampGlow.material.opacity = Math.min(1, lampGain * (0.25 * lampLevel * curT + 0.45 * lampFlare));
      lampGlow.scale.setScalar(7 + 3 * lampFlare);
      lampGlow.visible = lampGlow.material.opacity > 0.01;
      for (const v of vls) {
        for (const { mat, base, col } of v.mats) { mat.emissiveIntensity = base * E * (0.04 + 0.96 * v.on); if (col) mat.color.copy(col).multiplyScalar(v.light ? 0.3 + 0.7 * v.on : 0.1 + 0.9 * v.on); } // unlit lantern paper reads dark
        if (v.light) v.light.intensity *= v.on;
      }

      // ---- camera
      const k = def.cam(lf, S);
      camera.fov = k.fov;
      camera.position.set(...k.pos);
      camera.up.set(0, 1, 0);
      camera.lookAt(...k.target);
      if (k.roll) camera.rotateZ(k.roll);
      camera.updateProjectionMatrix();
      const focus = k.focus ?? camera.position.distanceTo(new THREE.Vector3(...k.target));
      dof.cocMaterial.worldFocusDistance = focus;
      dof.cocMaterial.worldFocusRange = Math.max(0.25, focus * 0.3);
      dof.bokehScale = k.bokeh ?? 1.5;
      world.frameFog(focus);
      if (def.interior) {
        const eye = camera.position, tg = new THREE.Vector3(...k.target);
        world.clearYard({ minX: Math.min(eye.x, tg.x) - 2.8, maxX: Math.max(eye.x, tg.x) + 2.8, minZ: Math.min(eye.z, tg.z) - 0.5, maxZ: Math.max(eye.z, tg.z) + 0.8 });
      } else if (def.clearFg) {
        // drop yard props (stones, cushions, reeds) standing in the near half of the camera-to-subject line
        const eye = camera.position, tg = new THREE.Vector3(...k.target);
        const near = eye.clone().lerp(tg, def.clearFg);
        world.clearYard({ minX: Math.min(eye.x, near.x) - 0.9, maxX: Math.max(eye.x, near.x) + 0.9, minZ: Math.min(eye.z, near.z) - 0.9, maxZ: Math.max(eye.z, near.z) + 0.9 });
      } else world.clearYard(null);

      // ---- QA lighting pass (see ShotDef.light)
      {
        const SL = def.light?.(lf) ?? {};
        moonFill.intensity = Math.max(SL.fill ?? 0, FILL_FLOOR); moonFill.color.set(SL.fillColor ?? "#8ea4e6"); moonFill.groundColor.set(SL.ground ?? "#2c2238");
        const tg = new THREE.Vector3(...k.target), back = tg.clone().sub(camera.position).setY(0).normalize();
        moonRim.position.copy(tg).addScaledVector(back, 6).add(new THREE.Vector3(0, 4, 0));
        moonRim.target.position.copy(tg); moonRim.target.updateMatrixWorld();
        moonRim.intensity = SL.rim ?? 0; moonRim.color.set(SL.rimColor ?? "#b8c9ff");
        // soft fill from just beside/above the lens, 60% of the way to the subject
        camFill.position.copy(camera.position).lerp(tg, 0.4).add(new THREE.Vector3(0, SL.camUp ?? 0.4, 0));
        camFill.intensity = SL.cam ?? 0; camFill.color.set(SL.camColor ?? "#c9d4ff");
        camFill.distance = camera.position.distanceTo(tg) * 2 + 4;
        pipLight.position.copy(pipModel.position);
        pipLight.intensity = pipModel.visible ? (SL.pip ?? 0) * Math.min(1, pipHalo.material.opacity / 0.4) : 0;
        pipLight.distance = SL.pipRange ?? 1.6;
      }
      const tris = world.triangles();
      S.tris = tris;
      if (tris >= SHOT_BUDGET) throw new Error(`Shot ${def.id} has ${tris} triangles (budget ${SHOT_BUDGET})`);
      grade.set({ ...GRADE_DEFAULT, ...(def.dark ? GRADE_DARK : {}), ...(def.grade ?? {}) });
      composer.render(0);
      return { tris, shot: def.id };
    },
    dispose() { composer.dispose(); renderer.dispose(); },
  };
}
