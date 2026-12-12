import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { Reflector } from "three/examples/jsm/objects/Reflector.js";
import { staticFile } from "../assets";
import { hullGeometry, MH_LOOK } from "./mats";
import { applyTownLook, townInkMat } from "./townMats";

/** Mosshollow Town world (PLAN 3.1). Loads the short's Log Row core GLBs unchanged (public/mosshollow/world, read
 *  only) plus the town GLBs from blender/mosshollow_town_layout.py (public/mosshollow_town/world), all in the short's
 *  diorama frame. Inst_* empties become GPU instances of TownKit protos (near/far LOD per shot); Anchor_* empties
 *  become instances of the short's props. Light presets: golden (0) -> dusk (1) -> night (2). */

/** Blender (x east, y north, z up) -> three.js (x, y up, z = -y). Layout numbers in the .py read the same here. */
export const B = (x: number, y: number, z = 0) => new THREE.Vector3(x, z, -y);
export const WATER_Y = -0.15;
export const WORLD_INK = { refDist: 14, minS: 0.75, maxS: 1.15 };
export const CAST_INK = { refDist: 8, minS: 0.9, maxS: 1.3 };
export const SHOT_BUDGET = 600_000;

const SHORT_PIECES = ["FallenLog", "Burrow", "LanternTower", "NoodleStall", "PostBoat"] as const;
export const TOWN_PIECES = ["TownTerrain", "LogRow", "StarLoft", "TownGreen", "ReedDocks", "LilyMarket", "RootTunnels", "GlassHollow", "OldPond"] as const;
const PROPS = ["Lantern", "Teapot", "Barrel", "OilCan"] as const;
/** The short's Lantern Tower grows x1.5 about its foot so it is the town's landmark (layout.py TOWER_GROW). */
export const TOWER_GROW = 1.5;
const TOWER_FOOT = B(12.8, 3.0);
/** Far LOD switch distance for trees and bushes (m from the camera). */
const LOD_DIST = 48;

/** District centres (Blender x, y) - used for the sightline check and the shot presets. */
export const DISTRICTS: Record<string, [number, number]> = {
  LogRow: [-4, 4], LilyMarket: [-34, -8], ReedDocks: [33, -4], RootTunnels: [-41, 22], StarLoft: [10.7, 8.6],
  GlassHollow: [35, 33], TownGreen: [31, 8], OldPond: [-2, -32],
};

type Look = {
  skyTop: string; horizon: string; glow: string; fog: string; hemiSky: string; hemiGround: string; hemi: number;
  key: string; keyPower: number; fill: string; fillPower: number; lantern: number; emissive: number;
  water: [string, string]; glint: string; stars: number; cloudLit: string; cloudShade: string; cloud: number; moon: number;
  floor: [number, number, number]; rim: number; mist: number; keyDir: THREE.Vector3; glowDir: THREE.Vector3;
};
const dir = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).normalize();
/** Golden hour: low warm sun from the south-west (az ~235, el ~13), peach horizon, violet-blue shade, lamps off. */
const GOLDEN: Look = {
  skyTop: "#5d8fd2", horizon: "#ffd49a", glow: "#ffe2b0", fog: "#f2cfa0",
  hemiSky: "#fff0d6", hemiGround: "#5a4a5e", hemi: 0.95,
  key: "#ffc27c", keyPower: 2.3, fill: "#9ab0ff", fillPower: 0.42,
  lantern: 0.0, emissive: 0.25, water: ["#6a9aa6", "#3d6a80"], glint: "#5a4a30", stars: 0,
  cloudLit: "#fff0d8", cloudShade: "#e3a98f", cloud: 1, moon: 0,
  floor: [0.3, 0.3, 0.3], rim: 0.29, mist: 0.16,
  keyDir: dir(-0.82, 0.23, 0.57), glowDir: dir(-0.8, 0.12, 0.58),
};
/** Dusk and night are the finished short's values (2026-12-07 relight) with the town's sun / moon directions. */
const DUSK: Look = {
  skyTop: "#4d3f86", horizon: "#f0a27a", glow: "#ffd09a", fog: "#b98f9b",
  hemiSky: "#f3c4ad", hemiGround: "#4c3c55", hemi: 0.85,
  key: "#ffb27a", keyPower: 1.55, fill: "#8fa6ff", fillPower: 0.5,
  lantern: 0.35, emissive: 0.85, water: ["#3e6f7d", "#24485e"], glint: "#3a2c30", stars: 0,
  cloudLit: "#ffd6b4", cloudShade: "#b9849c", cloud: 1, moon: 0,
  floor: [0.3, 0.3, 0.3], rim: 0.29, mist: 0.26,
  keyDir: dir(-0.9, 0.12, 0.42), glowDir: dir(-0.88, 0.1, 0.45),
};
const NIGHT: Look = {
  skyTop: "#0f1c4a", horizon: "#3a58a0", glow: "#5274c4", fog: "#2b4278",
  hemiSky: "#4d68c4", hemiGround: "#1b2050", hemi: 0.55,
  key: "#b0c4ff", keyPower: 0.85, fill: "#6f8cf0", fillPower: 0.38,
  lantern: 1.35, emissive: 2.4, water: ["#1f4a6e", "#10264a"], glint: "#2a3c6a", stars: 1,
  cloudLit: "#6a84c4", cloudShade: "#22305e", cloud: 0.85, moon: 1,
  floor: [0.12, 0.14, 0.24], rim: 0.16, mist: 0.2,
  keyDir: dir(-0.3, 0.45, 0.84), glowDir: dir(-0.3, 0.3, 0.9),
};
export const PRESETS = { golden: 0, dusk: 1, night: 2 } as const;

const mixC = (a: string, b: string, t: number) => new THREE.Color(a).lerp(new THREE.Color(b), t);
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const rng = (seed: number) => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

const WaterShader = {
  name: "MosshollowTownWater",
  uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
    color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null },
    uShallow: { value: new THREE.Color() }, uDeep: { value: new THREE.Color() }, uReflect: { value: 0.42 },
    uTime: { value: 0 }, uGlint: { value: new THREE.Color() },
  }]),
  vertexShader: /* glsl */ `
    uniform mat4 textureMatrix; varying vec4 vUvProj; varying vec3 vWorld;
    #include <fog_pars_vertex>
    void main() {
      vUvProj = textureMatrix * vec4(position, 1.0);
      vec4 w = modelMatrix * vec4(position, 1.0); vWorld = w.xyz;
      vec4 mvPosition = viewMatrix * w; gl_Position = projectionMatrix * mvPosition;
      #include <fog_vertex>
    }`,
  fragmentShader: /* glsl */ `
    uniform vec3 color; uniform sampler2D tDiffuse; uniform vec3 uShallow; uniform vec3 uDeep; uniform vec3 uGlint;
    uniform float uReflect; uniform float uTime; varying vec4 vUvProj; varying vec3 vWorld;
    #include <fog_pars_fragment>
    float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
      return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }
    void main() {
      float dist = length(vWorld.xz - cameraPosition.xz);
      float fade = 1.0 - smoothstep(14.0, 70.0, dist);
      float n1 = vnoise(vec2(vWorld.x * 0.35, vWorld.z * 1.6) + uTime * 0.05);
      float n2 = vnoise(vec2(vWorld.x * 1.1 + 7.0, vWorld.z * 4.0) - uTime * 0.04);
      vec2 rip = (vec2(n1, n2) - 0.5) * 0.010 * (0.35 + 0.65 * fade);
      vec4 uv = vUvProj; uv.xy += rip * uv.w;
      vec3 refl = texture2DProj(tDiffuse, uv).rgb;
      float l = dot(refl, vec3(0.299, 0.587, 0.114));
      float s4 = l * 4.0; float q = (floor(s4) + smoothstep(0.3, 0.7, fract(s4))) / 4.0;
      refl *= mix(1.0, q / max(l, 1e-3), 0.65);
      float deep = clamp(vWorld.z / 40.0, 0.0, 1.0);
      vec3 c = mix(mix(uShallow, uDeep, deep), refl, uReflect);
      float dash = vnoise(vec2(vWorld.x * 0.5, vWorld.z * 3.4) + vec2(uTime * 0.03, 0.0));
      float gate = vnoise(vec2(vWorld.x * 0.13 + 3.0, vWorld.z * 0.3));
      c += smoothstep(0.80, 0.86, dash) * smoothstep(0.45, 0.72, gate) * fade * uGlint;
      gl_FragColor = vec4(c, 1.0);
      #include <colorspace_fragment>
      #include <fog_fragment>
    }`,
};

const SkyShader = {
  uniforms: {
    uTop: { value: new THREE.Color() }, uHorizon: { value: new THREE.Color() }, uGlow: { value: new THREE.Color() },
    uGlowDir: { value: new THREE.Vector3(-0.55, 0.12, -0.83).normalize() }, uCloudLit: { value: new THREE.Color() },
    uCloudShade: { value: new THREE.Color() }, uCloud: { value: 1 }, uMoonDir: { value: new THREE.Vector3() }, uMoon: { value: 0 },
  },
  vertexShader: /* glsl */ `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */ `
    uniform vec3 uTop; uniform vec3 uHorizon; uniform vec3 uGlow; uniform vec3 uGlowDir;
    uniform vec3 uCloudLit; uniform vec3 uCloudShade; uniform float uCloud; uniform vec3 uMoonDir; uniform float uMoon;
    varying vec3 vDir;
    float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
      return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }
    float fbm(vec2 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { s += a * vnoise(p); p = p * 2.03 + vec2(1.7, 9.2); a *= 0.5; } return s; }
    void main() {
      vec3 d = normalize(vDir);
      float h = clamp(d.y, -0.1, 1.0);
      vec3 c = mix(uHorizon, uTop, smoothstep(0.0, 0.55, h));
      c += uGlow * pow(max(dot(d, uGlowDir), 0.0), 6.0) * 0.55;
      if (d.y > 0.0) {
        vec2 uv = d.xz / (d.y + 0.2) * vec2(0.5, 1.5);
        float n = fbm(uv * 1.2 + vec2(3.1, 0.4));
        float band = smoothstep(0.03, 0.10, d.y) * (1.0 - smoothstep(0.30, 0.52, d.y));
        float cov = smoothstep(0.55, 0.585, n) * band;
        float n2 = fbm((uv + vec2(0.05, 0.09)) * 1.2 + vec2(3.1, 0.4));
        float rim = 1.0 - smoothstep(0.55, 0.585, n2);
        vec3 cc = mix(mix(uCloudShade, uCloudLit, 0.3), uCloudLit, rim);
        c = mix(c, cc, cov * uCloud);
      }
      float m = max(dot(d, uMoonDir), 0.0);
      float disc = smoothstep(0.99955, 0.99972, m);
      float halo = pow(m, 300.0) * 0.6 + pow(m, 28.0) * 0.14;
      c = mix(c, vec3(1.0, 0.97, 0.88), disc * uMoon);
      c += vec3(0.55, 0.66, 1.0) * halo * uMoon;
      gl_FragColor = vec4(c, 1.0);
      #include <colorspace_fragment>
    }`,
};

function mistTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 128;
  const g = canvas.getContext("2d")!;
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, "rgba(255,255,255,1)");
  grad.addColorStop(0.55, "rgba(255,255,255,0.45)");
  grad.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

type ProtoPart = { geo: THREE.BufferGeometry; mat: THREE.Material; local: THREE.Matrix4 };
type InstSet = { proto: string; matrices: THREE.Matrix4[]; hi: THREE.InstancedMesh[]; hiInk: THREE.InstancedMesh[];
  lo: THREE.InstancedMesh[]; loInk: THREE.InstancedMesh[]; centers: THREE.Vector3[] };

export type TownWorld = {
  root: THREE.Group;
  /** 0 = golden hour, 1 = dusk, 2 = night (fractions blend). */
  setTime(t: number, seconds?: number): void;
  /** Per-shot camera work: LOD swap, nearest-lantern point lights, fog by framing distance, sky follows the lens. */
  frame(camera: THREE.PerspectiveCamera | THREE.OrthographicCamera, focus: THREE.Vector3): void;
  /** Triangles of non-ink geometry whose bounds intersect the camera frustum (instances counted one by one). */
  viewTriangles(camera: THREE.Camera, breakdown?: Map<string, number>): number;
  /** Staging empty (Mark_* / Anchor_*) world position, or null. */
  mark(name: string): THREE.Vector3 | null;
  /** Clear line from each district centre (eye 1.7 m above ground) to the Lantern Tower lantern. */
  sightlines(): Array<{ district: string; clear: number; of: number; blocker: string }>;
  groundAt(x: number, z: number): number;
  towerLantern: THREE.Vector3;
};

const loader = new GLTFLoader();
const load = (path: string) => loader.loadAsync(staticFile(path));

export async function buildTownWorld(scene: THREE.Scene, inkPx: number): Promise<TownWorld> {
  const ink = { ...WORLD_INK, widthPx: inkPx };
  const [shortPieces, townPieces, kit, props] = await Promise.all([
    Promise.all(SHORT_PIECES.map((p) => load(`mosshollow/world/${p}.glb`))),
    Promise.all(TOWN_PIECES.map((p) => load(`mosshollow_town/world/${p}.glb`))),
    load("mosshollow_town/world/TownKit.glb"),
    Promise.all(PROPS.map((p) => load(`mosshollow/props/${p}.glb`))),
  ]);
  const root = new THREE.Group();
  root.name = "MosshollowTown";
  scene.add(root);

  const pieces: THREE.Object3D[] = [];
  const addPiece = (name: string, obj: THREE.Object3D) => {
    obj.name = name;
    obj.traverse((n) => {
      if (/Town_ground|Pond_shore_ground|Lily_pad_leaf/i.test(n.name)) n.userData.noInk = true;
      if (/^Inst_|^Anchor_/.test(n.name)) n.userData.placeholder = true;
    });
    applyTownLook(obj, ink);
    root.add(obj);
    pieces.push(obj);
  };
  for (const [i, g] of shortPieces.entries()) {
    const name = SHORT_PIECES[i];
    if (name === "LanternTower") {
      const grow = new THREE.Group();
      g.scene.scale.setScalar(TOWER_GROW);
      g.scene.position.set(TOWER_FOOT.x * (1 - TOWER_GROW), 0, TOWER_FOOT.z * (1 - TOWER_GROW));
      grow.add(g.scene);
      addPiece(name, grow);
    } else if (name === "PostBoat") {
      const moor = new THREE.Group();
      g.scene.position.copy(B(-4.5, -7.4).negate());   // boat centre to the origin, then onto the landing mark
      moor.add(g.scene);
      addPiece(name, moor);
    } else addPiece(name, g.scene);
  }
  for (const [i, g] of townPieces.entries()) addPiece(TOWN_PIECES[i], g.scene);
  root.updateMatrixWorld(true);
  const markObj = (name: string) => root.getObjectByName(name) ?? null;
  const pb = markObj("Mark_PostBoat");
  if (pb) {
    const p = pb.getWorldPosition(new THREE.Vector3());
    const moor = root.getObjectByName("PostBoat")!;
    moor.position.set(p.x, 0, p.z);
    moor.rotation.y = p.y;                            // layout.py stores the jetty yaw in the mark's height
    root.updateMatrixWorld(true);
  }

  // Prototypes: TownKit parts (Kit_<Proto>__<kind>) and the short's props (whole scene).
  const protos = new Map<string, ProtoPart[]>();
  const kitInv = new THREE.Matrix4();
  applyTownLook(kit.scene, ink);
  kit.scene.updateMatrixWorld(true);
  kitInv.copy(kit.scene.matrixWorld).invert();
  kit.scene.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk) return;
    let a: THREE.Object3D | null = m;
    while (a && !/^Kit_/.test(a.name)) a = a.parent;
    const k = a?.name.match(/^Kit_(.+?)__/);
    if (!k) return;
    const list = protos.get(k[1]) ?? [];
    list.push({ geo: m.geometry, mat: m.material as THREE.Material, local: kitInv.clone().multiply(m.matrixWorld) });
    protos.set(k[1], list);
  });
  for (const [i, g] of props.entries()) {
    applyTownLook(g.scene, ink);
    g.scene.updateMatrixWorld(true);
    const inv = g.scene.matrixWorld.clone().invert();
    const list: ProtoPart[] = [];
    g.scene.traverse((n) => {
      const m = n as THREE.Mesh;
      if (!m.isMesh || m.userData.isInk) return;
      list.push({ geo: m.geometry, mat: m.material as THREE.Material, local: inv.clone().multiply(m.matrixWorld) });
    });
    protos.set(`Prop${PROPS[i]}`, list);
  }
  // Far LODs of the short's props come from TownKit (Kit_Prop<Name>_lo): fit them to the real prop's bounds.
  const partsBox = (parts: ProtoPart[]) => {
    const box = new THREE.Box3();
    for (const p of parts) {
      if (!p.geo.boundingBox) p.geo.computeBoundingBox();
      box.union(p.geo.boundingBox!.clone().applyMatrix4(p.local));
    }
    return box;
  };
  for (const name of PROPS) {
    const hi = protos.get(`Prop${name}`), lo = protos.get(`Prop${name}_lo`);
    if (!hi || !lo) continue;
    const a = partsBox(hi), b = partsBox(lo);
    const sa = a.getSize(new THREE.Vector3()), sb = b.getSize(new THREE.Vector3());
    const fit = new THREE.Matrix4().makeTranslation(a.min.x, a.min.y, a.min.z)
      .multiply(new THREE.Matrix4().makeScale(sa.x / sb.x, sa.y / sb.y, sa.z / sb.z))
      .multiply(new THREE.Matrix4().makeTranslation(-b.min.x, -b.min.y, -b.min.z));
    for (const p of lo) p.local.premultiply(fit);
  }

  // Placements.
  const placements = new Map<string, THREE.Matrix4[]>();
  const lanternSpots: Array<{ pos: THREE.Vector3; scale: number }> = [];
  root.traverse((n) => {
    let proto: string | null = null;
    const inst = n.name.match(/^Inst_(.+)_\d+$/);
    if (inst) proto = inst[1];
    const anc = n.name.match(/^Anchor_(Lantern|Teapot|Barrel|OilCan)/);
    if (anc) proto = `Prop${anc[1]}`;
    if (!proto) return;
    const list = placements.get(proto) ?? [];
    list.push(n.matrixWorld.clone());
    placements.set(proto, list);
    if (anc && anc[1] === "Lantern") {
      const pos = n.getWorldPosition(new THREE.Vector3());
      const s = n.getWorldScale(new THREE.Vector3()).x;
      pos.y += 0.42 * s;
      lanternSpots.push({ pos, scale: s });
    }
  });
  const instRoot = new THREE.Group();
  instRoot.name = "Instances";
  root.add(instRoot);
  const inkInst = townInkMat(ink);
  let protoName = "";
  const makeSet = (parts: ProtoPart[], n: number) => {
    const meshes: THREE.InstancedMesh[] = [], inks: THREE.InstancedMesh[] = [];
    for (const part of parts) {
      const im = new THREE.InstancedMesh(part.geo, part.mat, n);
      im.name = `Inst:${protoName}`;
      im.frustumCulled = false;
      instRoot.add(im);
      meshes.push(im);
      const hull = new THREE.InstancedMesh(hullGeometry(part.geo), inkInst, n);
      hull.userData.isInk = true;
      hull.frustumCulled = false;
      instRoot.add(hull);
      inks.push(hull);
    }
    return { meshes, inks };
  };
  const sets: InstSet[] = [];
  for (const [proto, matrices] of placements) {
    const parts = protos.get(proto);
    if (!parts) { console.warn(`Town: no prototype for ${proto}`); continue; }
    protoName = proto;
    const hi = makeSet(parts, matrices.length);
    const loParts = protos.get(`${proto}_lo`);
    protoName = `${proto}_lo`;
    const lo = loParts ? makeSet(loParts, matrices.length) : { meshes: [], inks: [] };
    sets.push({ proto, matrices, hi: hi.meshes, hiInk: hi.inks, lo: lo.meshes, loInk: lo.inks,
      centers: matrices.map((m) => new THREE.Vector3().setFromMatrixPosition(m)) });
  }
  const tmp = new THREE.Matrix4();
  const fillSet = (s: InstSet, cam: THREE.Vector3 | null) => {
    const near: number[] = [], far: number[] = [];
    const lodDist = s.proto.startsWith("Prop") ? 22 : LOD_DIST;
    const sc = new THREE.Vector3();
    // Hero props (the Lantern Tower's big lantern, scale > 2) always stay on the full model.
    s.centers.forEach((c, i) => ((!cam || !s.lo.length || c.distanceTo(cam) < lodDist || sc.setFromMatrixScale(s.matrices[i]).x > 2) ? near : far).push(i));
    const write = (meshes: THREE.InstancedMesh[], inks: THREE.InstancedMesh[], idx: number[], parts: ProtoPart[] | undefined) => {
      if (!parts) return;
      meshes.forEach((im, k) => {
        idx.forEach((i, j) => {
          tmp.multiplyMatrices(s.matrices[i], parts[k].local);
          im.setMatrixAt(j, tmp);
          inks[k].setMatrixAt(j, tmp);
        });
        im.count = inks[k].count = idx.length;
        im.instanceMatrix.needsUpdate = inks[k].instanceMatrix.needsUpdate = true;
      });
    };
    write(s.hi, s.hiInk, near, protos.get(s.proto));
    write(s.lo, s.loInk, far, protos.get(`${s.proto}_lo`));
  };
  for (const s of sets) fillSet(s, null);

  // Emissive materials (windows, lanterns, kiln) scale with the time of day.
  const emissive: Array<{ mat: THREE.MeshToonMaterial; base: number }> = [];
  const seen = new Set<THREE.Material>();
  root.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh || m.userData.isInk) return;
    for (const mat of [m.material].flat() as THREE.MeshToonMaterial[]) {
      if (seen.has(mat) || !mat.emissive) continue;
      seen.add(mat);
      if (mat.emissive.getHex() === 0 || !(mat.emissiveIntensity > 0)) continue;
      emissive.push({ mat, base: mat.emissiveIntensity || 1 });
    }
  });

  // Lights: hemisphere + key (sun / moon) + cool fill + a pool of lantern point lights near the focus.
  const hemi = new THREE.HemisphereLight();
  const key = new THREE.DirectionalLight();
  const fill = new THREE.DirectionalLight();
  root.add(hemi, key, fill, key.target, fill.target);
  const big = lanternSpots.filter((l) => l.scale > 2);
  const small = lanternSpots.filter((l) => l.scale <= 2);
  const towerLantern = big[0]?.pos.clone() ?? B(12.8, 3, 20);
  const bigLights = big.map(({ pos }) => {
    const l = new THREE.PointLight("#ffb35c", 1, 32 * TOWER_GROW, 2);
    l.position.copy(pos);
    root.add(l);
    return l;
  });
  const POOL = 10;
  const pool = Array.from({ length: POOL }, () => {
    const l = new THREE.PointLight("#ffb35c", 0, 5.5, 2);
    root.add(l);
    return l;
  });
  let lanternLevel = 0;

  // Sky dome (follows the camera), stars, fog, mist over the pond.
  const sky = new THREE.Mesh(new THREE.SphereGeometry(900, 32, 16), new THREE.ShaderMaterial({
    ...SkyShader, uniforms: THREE.UniformsUtils.clone(SkyShader.uniforms), side: THREE.BackSide, depthWrite: false, fog: false,
  }));
  sky.userData.noCount = true;
  sky.renderOrder = -10;
  root.add(sky);
  const su = (sky.material as THREE.ShaderMaterial).uniforms;
  const rand = rng(7);
  const starSets = [{ n: 1600, size: 1.6 }, { n: 220, size: 2.8 }].map(({ n, size }) => {
    const pos: number[] = [];
    while (pos.length < n * 3) {
      const v = new THREE.Vector3(rand() * 2 - 1, rand() * 0.95 + 0.06, rand() * 2 - 1).normalize();
      if (v.y < 0.07) continue;
      v.multiplyScalar(850);
      pos.push(v.x, v.y, v.z);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    const mat = new THREE.PointsMaterial({ color: "#fff4dc", size, sizeAttenuation: false, transparent: true, fog: false, depthWrite: false });
    const pts = new THREE.Points(geo, mat);
    pts.userData.noCount = true;
    sky.add(pts);
    return { pts, mat };
  });
  scene.fog = new THREE.Fog("#ffffff", 40, 300);
  const mistTex = mistTexture();
  const mists: THREE.Sprite[] = [];
  const mr = rng(11);
  for (let i = 0; i < 40; i++) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: mistTex, transparent: true, depthWrite: false, opacity: 0.2, fog: true }));
    const a = mr() * Math.PI * 2, r = Math.sqrt(mr());
    s.position.copy(B(r * 40 * Math.cos(a), -24 + r * 24 * Math.sin(a), 0.4 + mr() * 1.4));
    s.scale.set(10 + mr() * 10, 1.2 + mr() * 1.4, 1);
    s.userData.noCount = true;
    s.renderOrder = 2;
    mists.push(s);
    root.add(s);
  }

  const water = new Reflector(new THREE.PlaneGeometry(420, 420), {
    textureWidth: 540, textureHeight: 960, clipBias: 0.003, shader: WaterShader, multisample: 4,
  });
  water.name = "Pond_water";
  water.rotation.x = -Math.PI / 2;
  water.position.set(0, WATER_Y, 0);
  water.userData.noCount = true;
  (water.material as THREE.ShaderMaterial).fog = true;
  root.add(water);
  const wu = (water.material as THREE.ShaderMaterial).uniforms;

  // Ground lookup (raycast the terrain mesh) for staging.
  const ground: THREE.Mesh[] = [];
  root.getObjectByName("TownTerrain")?.traverse((n) => { if ((n as THREE.Mesh).isMesh && /Town_ground/.test(n.name) && !n.userData.isInk) ground.push(n as THREE.Mesh); });
  const ray = new THREE.Raycaster();
  const groundAt = (x: number, z: number) => {
    ray.set(new THREE.Vector3(x, 200, z), new THREE.Vector3(0, -1, 0));
    const hit = ray.intersectObjects(ground, false)[0];
    return hit ? hit.point.y : 0;
  };

  let preset: Look = GOLDEN;
  const setTime = (t: number, seconds = 0) => {
    const a = t <= 1 ? GOLDEN : DUSK, b = t <= 1 ? DUSK : NIGHT, f = t <= 1 ? t : t - 1;
    const L = (k: keyof Look) => mixC(a[k] as string, b[k] as string, f);
    const N = (k: keyof Look) => mix(a[k] as number, b[k] as number, f);
    su.uTop.value.copy(L("skyTop")); su.uHorizon.value.copy(L("horizon")); su.uGlow.value.copy(L("glow"));
    su.uCloudLit.value.copy(L("cloudLit")); su.uCloudShade.value.copy(L("cloudShade"));
    su.uCloud.value = N("cloud"); su.uMoon.value = N("moon");
    su.uGlowDir.value.copy(a.glowDir).lerp(b.glowDir, f).normalize();
    su.uMoonDir.value.copy(NIGHT.keyDir);
    for (const { pts, mat } of starSets) { mat.opacity = N("stars"); pts.visible = mat.opacity > 0.01; }
    const fogColor = L("fog");
    (scene.fog as THREE.Fog).color.copy(fogColor);
    const mistColor = fogColor.clone().lerp(new THREE.Color("#ffffff"), 0.22);
    for (const s of mists) { s.material.color.copy(mistColor); s.material.opacity = N("mist"); }
    hemi.color.copy(L("hemiSky")); hemi.groundColor.copy(L("hemiGround")); hemi.intensity = N("hemi");
    key.color.copy(L("key")); key.intensity = N("keyPower");
    key.position.copy(a.keyDir).lerp(b.keyDir, f).normalize().multiplyScalar(60);
    fill.color.copy(L("fill")); fill.intensity = N("fillPower");
    fill.position.copy(key.position).multiply(new THREE.Vector3(-1, 0.4, -1)).normalize().multiplyScalar(60);
    MH_LOOK.floor.value.setRGB(...(a.floor.map((v, i) => mix(v, b.floor[i], f)) as [number, number, number]));
    MH_LOOK.rim.value = N("rim");
    MH_LOOK.band.value = 96 / 255;
    MH_LOOK.rimColor.value.setRGB(1.0, 0.93, 0.79);
    MH_LOOK.rimDir.value.set(0, 0, 0);
    lanternLevel = N("lantern");
    for (const l of bigLights) l.intensity = 90 * TOWER_GROW * TOWER_GROW * lanternLevel;
    for (const e of emissive) e.mat.emissiveIntensity = e.base * N("emissive");
    wu.uShallow.value.copy(mixC(a.water[0], b.water[0], f)); wu.uDeep.value.copy(mixC(a.water[1], b.water[1], f));
    wu.uGlint.value.copy(L("glint")); wu.uTime.value = seconds;
    preset = f < 0.5 ? a : b;
  };

  const frustum = new THREE.Frustum();
  const sphere = new THREE.Sphere();
  return {
    root, groundAt, towerLantern,
    setTime,
    frame(camera, focus) {
      const camPos = camera.position;
      sky.position.copy(camPos);
      for (const s of sets) if (s.lo.length) fillSet(s, camPos);
      // Nearest lanterns to the focus get the light pool (keeps the shader light count fixed).
      const near = small.map((l) => ({ l, d: l.pos.distanceTo(focus) })).sort((p, q) => p.d - q.d).slice(0, POOL);
      pool.forEach((pl, i) => {
        const s = near[i];
        pl.intensity = s ? 7 * lanternLevel : 0;
        if (s) pl.position.copy(s.l.pos);
      });
      const d = camPos.distanceTo(focus);
      const fog = scene.fog as THREE.Fog;
      fog.near = Math.max(30, d * 0.9);
      fog.far = d * 3.2 + 120;
      void preset;
    },
    viewTriangles(camera, breakdown) {
      camera.updateMatrixWorld();
      frustum.setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
      let total = 0;
      root.traverseVisible((n) => {
        const m = n as THREE.Mesh;
        if (!m.isMesh || m.userData.isInk || m.userData.noCount || !m.visible) return;
        const g = m.geometry;
        const tris = (g.index ? g.index.count : g.attributes.position.count) / 3;
        if (!g.boundingSphere) g.computeBoundingSphere();
        let add = 0;
        if ((m as THREE.InstancedMesh).isInstancedMesh) {
          const im = m as THREE.InstancedMesh;
          for (let i = 0; i < im.count; i++) {
            im.getMatrixAt(i, tmp);
            sphere.copy(g.boundingSphere!).applyMatrix4(tmp);
            if (frustum.intersectsSphere(sphere)) add += tris;
          }
        } else {
          sphere.copy(g.boundingSphere!).applyMatrix4(m.matrixWorld);
          if (frustum.intersectsSphere(sphere)) add += tris;
        }
        total += add;
        if (breakdown && add) {
          let a: THREE.Object3D = m;
          while (a.parent && a.parent !== root && a.parent.name !== "Instances") a = a.parent;
          breakdown.set(a.name, (breakdown.get(a.name) ?? 0) + add);
        }
      });
      return total;
    },
    mark(name) {
      const o = markObj(name);
      return o ? o.getWorldPosition(new THREE.Vector3()) : null;
    },
    sightlines() {
      const solids: THREE.Object3D[] = [];
      root.traverse((n) => {
        const m = n as THREE.Mesh;
        if (m.isMesh && !m.userData.isInk && !m.userData.noCount && m.visible) solids.push(m);
      });
      const tower = root.getObjectByName("LanternTower")!;
      const inTower = (o: THREE.Object3D) => { let a: THREE.Object3D | null = o; while (a) { if (a === tower) return true; a = a.parent; } return false; };
      // Eye 1.7 m above five spots per district (centre + 6 m around); a spot sees the tower if any of three points
      // on the lantern / top tier is unobstructed. Hits within 4 m of the eye (own furniture) are ignored.
      const sees = (x: number, y: number) => {
        const p = B(x, y);
        p.y = Math.max(groundAt(p.x, p.z), WATER_Y) + 1.7;
        let hit: THREE.Intersection | undefined;
        for (const dy of [0, -2.5, -5]) {
          const to = towerLantern.clone().add(new THREE.Vector3(0, dy, 0)).sub(p);
          const len = to.length();
          ray.set(p, to.normalize());
          ray.near = 4;
          ray.far = len - 1.5;
          hit = ray.intersectObjects(solids, false).find((h) => !inTower(h.object));
          if (!hit) break;
        }
        ray.near = 0;
        ray.far = Infinity;
        return hit;
      };
      return Object.entries(DISTRICTS).map(([district, [x, y]]) => {
        const spots: Array<[number, number]> = [[x, y], [x + 6, y], [x - 6, y], [x, y + 6], [x, y - 6]];
        let clear = 0, label = "";
        for (const [sx, sy] of spots) {
          const hit = sees(sx, sy);
          if (!hit) { clear++; continue; }
          let a: THREE.Object3D | null = hit.object;
          while (a && a.parent && a.parent !== root && a.parent.name !== "Instances") a = a.parent;
          label ||= a?.name ?? "?";
        }
        return { district, clear, of: spots.length, blocker: label };
      });
    },
  };
}
